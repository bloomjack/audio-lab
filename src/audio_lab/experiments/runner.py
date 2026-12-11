"""Scenario runner: generate signals, loop them through audio I/O, analyse and store.

The runner is deliberately hardware-agnostic.  Tests use :class:`MockBackend`;
real operation injects :class:`SoundDeviceBackend` and therefore opens WASAPI
streams only when the caller explicitly constructs that backend.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

import numpy as np

from audio_lab.audio_io.pcm import block_from_codes
from audio_lab.audio_io.types import CaptureResult, PcmBlock, PcmFormat, StreamStats
from audio_lab.experiments.scenario import DacScenario, ScenarioStep
from audio_lab.measurements.bandwidth import measure_cumulative_bands
from audio_lab.measurements.crosstalk import measure_crosstalk_channels
from audio_lab.measurements.dnr import measure_dnr
from audio_lab.measurements.filters import summarize_frequency_response
from audio_lab.measurements.harmonics import measure_harmonics
from audio_lab.measurements.imd import measure_imd_ccif, measure_imd_smpte
from audio_lab.measurements.level import measure_level
from audio_lab.measurements.multitone import measure_multitone
from audio_lab.measurements.noise import measure_noise
from audio_lab.measurements.spurs import measure_sfdr
from audio_lab.signals.generate import multitone, sine
from audio_lab.storage.records import MeasurementRecord, MeasurementStore


class LoopbackBackend(Protocol):
    def loopback(
        self,
        input_device: int,
        input_fmt: PcmFormat,
        frames: int,
        output_device: int,
        output_block: PcmBlock,
        *,
        blocksize: int = 0,
        timeout: float | None = None,
    ) -> tuple[CaptureResult, StreamStats]: ...


@dataclass(frozen=True)
class RunnerConfig:
    output_device: int | None = None
    input_device: int | None = None
    dtype: str = "int32"
    duration_s: float = 0.5
    settle_s: float = 0.3
    play_tail_s: float = 0.5
    blocksize: int = 0
    timeout_s: float | None = None
    allow_loud: bool = False
    run_label: str | None = None
    overwrite: bool = False

    def __post_init__(self) -> None:
        if self.dtype not in {"int16", "int24", "int32"}:
            raise ValueError("dtype must be int16, int24 or int32")
        if not (0.0 < float(self.duration_s)):
            raise ValueError("duration_s must be positive")
        if not (0.0 <= float(self.settle_s) < float(self.duration_s)):
            raise ValueError("need 0 <= settle_s < duration_s")
        if float(self.play_tail_s) < 0.0:
            raise ValueError("play_tail_s must be >= 0")
        if int(self.blocksize) < 0:
            raise ValueError("blocksize must be >= 0")
        if self.output_device is not None and self.output_device < 0:
            raise ValueError("output_device must be >= 0")
        if self.input_device is not None and self.input_device < 0:
            raise ValueError("input_device must be >= 0")


@dataclass(frozen=True)
class RunResult:
    scenario: str
    run_label: str
    record_ids: tuple[str, ...]
    results: tuple[dict[str, Any], ...]

    def as_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "run_label": self.run_label,
            "record_ids": list(self.record_ids),
            "results": list(self.results),
        }


def _token(value: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in "._-" else "-" for ch in str(value))
    cleaned = "-".join(part for part in cleaned.split("-") if part)
    return cleaned[:80] or "run"


def _default_run_label() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _float_to_codes(samples: np.ndarray, fmt: PcmFormat) -> np.ndarray:
    full = 1 << (fmt.container_bits - 1)
    data = np.asarray(samples, dtype=np.float64)
    if data.ndim != 2 or data.shape[1] != fmt.channels:
        raise ValueError("samples must have shape (frames, format.channels)")
    codes = np.rint(np.clip(data, -1.0, 1.0) * float(full - 1)).astype(np.int32)
    return np.clip(codes, -full, full - 1)


class DacMeasurementRunner:
    """Execute a :class:`DacScenario` through a loopback backend."""

    def __init__(
        self,
        backend: LoopbackBackend,
        store: MeasurementStore,
        config: RunnerConfig | None = None,
    ) -> None:
        self.backend = backend
        self.store = store
        self.config = config or RunnerConfig()
        self.run_label = _token(self.config.run_label or _default_run_label())

    def run(self, scenario: DacScenario) -> RunResult:
        scenario.validate(allow_loud=self.config.allow_loud)
        output_device, input_device = self._devices(scenario)
        record_ids: list[str] = []
        results: list[dict[str, Any]] = []
        for step_index, step in enumerate(scenario.steps):
            step_records = self._run_step(
                scenario,
                step,
                output_device,
                input_device,
                suffix=f"{step_index:03d}",
            )
            for record_id, payload in step_records:
                record_ids.append(record_id)
                results.append(payload)
        return RunResult(
            scenario=scenario.name,
            run_label=self.run_label,
            record_ids=tuple(record_ids),
            results=tuple(results),
        )

    def _devices(self, scenario: DacScenario) -> tuple[int, int]:
        output = self.config.output_device
        input_device = self.config.input_device
        if output is None:
            output = scenario.bench.output_device_index
        if input_device is None:
            input_device = scenario.bench.input_device_index
        if output is None or input_device is None:
            raise ValueError(
                "output/input device indices are not set in RunnerConfig or the bench profile"
            )
        return int(output), int(input_device)

    def _run_step(
        self,
        scenario: DacScenario,
        step: ScenarioStep,
        output_device: int,
        input_device: int,
        *,
        suffix: str,
    ) -> list[tuple[str, dict[str, Any]]]:
        fmt = PcmFormat(int(step.fs), 2, self.config.dtype)
        capture_frames = max(1024, int(round(self.config.duration_s * fmt.sample_rate)))
        tail_frames = int(round(self.config.play_tail_s * fmt.sample_rate))
        play_frames = capture_frames + tail_frames
        skip_frames = int(round(self.config.settle_s * fmt.sample_rate))
        if skip_frames >= capture_frames:
            raise ValueError("settle_s leaves no analysis frames")

        schedules = self._schedules(scenario, step, fmt, play_frames)
        records: list[tuple[str, dict[str, Any]]] = []
        response_points: list[dict[str, Any]] = []
        for schedule_index, schedule in enumerate(schedules):
            signal = schedule["signal"]
            if signal is None:
                stereo = np.zeros((play_frames, fmt.channels), dtype=np.float64)
            else:
                mono = np.asarray(signal, dtype=np.float64)
                if mono.size != play_frames:
                    raise ValueError("generated signal length does not match play_frames")
                if np.max(np.abs(mono)) > 1.0 + 1e-9:
                    raise ValueError("generated signal exceeds full scale")
                stereo = np.repeat(mono.reshape(-1, 1), fmt.channels, axis=1)
                channel = schedule.get("channel")
                if channel is not None:
                    if channel not in (0, 1):
                        raise ValueError("channel must be 0 or 1")
                    stereo[:, 1 - int(channel)] = 0.0
            output_block = block_from_codes(_float_to_codes(stereo, fmt), fmt)
            capture, out_stats = self.backend.loopback(
                input_device,
                fmt,
                capture_frames,
                output_device,
                output_block,
                blocksize=self.config.blocksize,
                timeout=self.config.timeout_s,
            )
            captured = capture.codes().astype(np.float64) / float(1 << (fmt.container_bits - 1))
            if scenario.bench.channel_swap:
                captured = captured[:, ::-1]
            analysis = captured[skip_frames:]
            measurement = self._analyze(step, schedule, analysis, fmt)
            record_id = _token(
                f"{self.run_label}-{step.name}-{suffix}-{schedule_index:02d}"
            )
            metadata = {
                "run_label": self.run_label,
                "scenario": scenario.name,
                "step": step.as_dict(),
                "schedule": {k: v for k, v in schedule.items() if k != "signal"},
                "format": fmt.as_dict(),
                "backend": getattr(self.backend, "name", type(self.backend).__name__),
                "output_device": output_device,
                "input_device": input_device,
                "capture_stats": capture.stats.as_dict(),
                "output_stats": out_stats.as_dict(),
                "analysis_start_s": self.config.settle_s,
                "analysis_frames": int(analysis.shape[0]),
                "level_semantics": "total_peak",
                "channel_swap": bool(scenario.bench.channel_swap),
            }
            record = MeasurementRecord(
                record_id=record_id,
                kind=step.kind,
                fs=float(fmt.sample_rate),
                channels=fmt.channels,
                results=measurement,
                metadata=metadata,
            )
            self.store.save(record, captured, overwrite=self.config.overwrite)
            records.append((record_id, {"record_id": record_id, "kind": step.kind, "results": measurement}))
            if step.kind == "frequency_response":
                response_points.append(
                    {
                        "frequency": float(schedule["frequency"]),
                        "level_db": float(measurement["harmonics"]["fundamental_dbfs_peak"]),
                        "thd_db": float(measurement["harmonics"]["thd_db"]),
                        "thd_n_db": float(measurement["harmonics"]["thd_n_db"]),
                    }
                )

        if step.kind == "frequency_response" and len(response_points) >= 3:
            points = sorted(response_points, key=lambda item: item["frequency"])
            freqs = np.asarray([point["frequency"] for point in points], dtype=np.float64)
            levels = np.asarray([point["level_db"] for point in points], dtype=np.float64)
            pass_lo = max(20.0, float(freqs[0]))
            pass_hi = min(20000.0, float(freqs[-1]))
            if pass_lo >= pass_hi:
                return records
            summary = summarize_frequency_response(
                freqs,
                levels,
                passband=(pass_lo, pass_hi),
            )
            summary_id = _token(f"{self.run_label}-{step.name}-{suffix}-summary")
            summary_record = MeasurementRecord(
                record_id=summary_id,
                kind="frequency_response_summary",
                fs=float(fmt.sample_rate),
                channels=fmt.channels,
                results={"summary": summary.as_dict(), "points": points},
                metadata={
                    "run_label": self.run_label,
                    "scenario": scenario.name,
                    "step": step.as_dict(),
                    "format": fmt.as_dict(),
                },
            )
            self.store.save(summary_record, overwrite=self.config.overwrite)
            records.append(
                (
                    summary_id,
                    {
                        "record_id": summary_id,
                        "kind": "frequency_response_summary",
                        "results": summary_record.results,
                    },
                )
            )
        return records

    def _schedules(
        self,
        scenario: DacScenario,
        step: ScenarioStep,
        fmt: PcmFormat,
        frames: int,
    ) -> list[dict[str, Any]]:
        fs = float(fmt.sample_rate)
        params = dict(step.params)
        kind = step.kind
        level = step.level_dbfs
        f0 = float(params.get("f0", step.frequency or 1000.0))
        schedules: list[dict[str, Any]] = []

        def add(level_dbfs: float | None, frequency: float | None, signal: np.ndarray | None, **extra: Any) -> None:
            if level_dbfs is not None:
                scenario.bench.validate_level(float(level_dbfs), allow_loud=self.config.allow_loud)
            item: dict[str, Any] = {
                "level_dbfs": None if level_dbfs is None else float(level_dbfs),
                "frequency": None if frequency is None else float(frequency),
                "signal": signal,
            }
            item.update(extra)
            schedules.append(item)

        if kind == "thd_vs_level":
            levels = params.get("levels_dbfs", [level if level is not None else -6.0])
            for item in levels:
                lv = float(item)
                add(lv, f0, sine(frames, fs, f0, 10.0 ** (lv / 20.0)))
        elif kind == "thd_vs_freq":
            frequencies = params.get("frequencies", [f0])
            lv = float(level if level is not None else -6.0)
            for frequency in frequencies:
                add(lv, float(frequency), sine(frames, fs, float(frequency), 10.0 ** (lv / 20.0)))
        elif kind == "noise":
            add(None, None, None)
        elif kind == "sfdr":
            lv = float(level if level is not None else -6.0)
            add(lv, f0, sine(frames, fs, f0, 10.0 ** (lv / 20.0)))
        elif kind == "imd_ccif":
            lv = float(level if level is not None else -6.0)
            amp = 10.0 ** (lv / 20.0)
            f1 = float(params.get("f1", 19000.0))
            f2 = float(params.get("f2", 20000.0))
            signal = multitone(frames, fs, np.array([f1, f2]), np.array([amp / 2.0, amp / 2.0]))
            add(lv, f1, signal, product_tones=[f1, f2])
        elif kind == "imd_smpte":
            lv = float(level if level is not None else -6.0)
            high = float(params.get("high", 7000.0))
            low = float(params.get("low", 60.0))
            high_amp = 10.0 ** (lv / 20.0) / 1.25
            signal = multitone(frames, fs, np.array([low, high]), np.array([high_amp / 4.0, high_amp]))
            add(lv, high, signal, product_tones=[low, high])
        elif kind == "crosstalk":
            lv = float(level if level is not None else -6.0)
            channel = int(params.get("driven_channel", 0))
            add(lv, f0, sine(frames, fs, f0, 10.0 ** (lv / 20.0)), channel=channel)
        elif kind == "frequency_response":
            frequencies = params.get("frequencies", [f0])
            lv = float(level if level is not None else -6.0)
            for frequency in frequencies:
                add(lv, float(frequency), sine(frames, fs, float(frequency), 10.0 ** (lv / 20.0)))
        elif kind == "level":
            lv = float(level if level is not None else -6.0)
            add(lv, f0, sine(frames, fs, f0, 10.0 ** (lv / 20.0)))
        elif kind == "dnr":
            lv = float(level if level is not None else -60.0)
            add(lv, f0, sine(frames, fs, f0, 10.0 ** (lv / 20.0)))
        elif kind == "multitone":
            lv = float(level if level is not None else -6.0)
            frequencies = params.get("frequencies")
            if not frequencies:
                raise ValueError("multitone step requires params.frequencies")
            freqs = np.asarray([float(v) for v in frequencies], dtype=np.float64)
            amp_total = 10.0 ** (lv / 20.0)
            per_tone = amp_total / float(freqs.size)
            signal = multitone(frames, fs, freqs, np.full(freqs.size, per_tone))
            add(lv, freqs[0], signal, frequencies=list(freqs))
        elif kind == "bandwidth":
            add(None, None, None)
        else:
            raise ValueError(f"unsupported step kind {kind!r}")
        return schedules

    @staticmethod
    def _harmonic_count(fs: float, f0: float, requested: int = 4) -> int:
        available = int((float(fs) / 2.0 - 1e-9) // float(f0))
        return max(1, min(int(requested), available))

    @staticmethod
    def _refine_f0(x: np.ndarray, fs: float, target: float) -> float:
        """Estimate the actual tone frequency within a small neighbourhood.

        Two free-running USB clocks produce several ppm of offset.  A fixed
        target frequency then leaves a phase drift in the residual and makes
        SNR look far worse than the hardware.  The fit is accepted only when it
        stays close to the requested tone.
        """
        from audio_lab.dsp.fit import fit_sine

        try:
            fit = fit_sine(x, fs)
        except Exception:
            return float(target)
        tolerance = max(1.0, abs(float(target)) * 1e-4)
        if abs(fit.frequency - float(target)) <= tolerance:
            return float(fit.frequency)
        return float(target)

    def _analyze(
        self,
        step: ScenarioStep,
        schedule: dict[str, Any],
        analysis: np.ndarray,
        fmt: PcmFormat,
    ) -> dict[str, Any]:
        fs = float(fmt.sample_rate)
        left = analysis[:, 0]
        kind = step.kind
        if kind in {"thd_vs_level", "thd_vs_freq", "sfdr", "frequency_response"}:
            f0 = self._refine_f0(left, fs, float(schedule["frequency"]))
            n_harmonics = self._harmonic_count(fs, f0, int(step.params.get("n_harmonics", 4)))
            harmonics = measure_harmonics(
                left,
                fs,
                f0=f0,
                n_harmonics=n_harmonics,
                method="notch",
                band=(20.0, min(20000.0, fs / 2.0)),
            )
            result: dict[str, Any] = {"harmonics": asdict(harmonics)}
            if kind == "sfdr":
                result["sfdr"] = measure_sfdr(left, fs, f0, n_harmonics=n_harmonics).as_dict()
            return result
        if kind == "noise":
            band = tuple(step.params.get("band", (20.0, min(20000.0, fs / 2.0))))
            return {"noise": measure_noise(left, fs, band=band, a_weighted=True).as_dict()}
        if kind == "imd_ccif":
            return {
                "imd": measure_imd_ccif(
                    left,
                    fs,
                    f1=float(step.params.get("f1", 19000.0)),
                    f2=float(step.params.get("f2", 20000.0)),
                ).as_dict()
            }
        if kind == "imd_smpte":
            return {
                "imd": measure_imd_smpte(
                    left,
                    fs,
                    low=float(step.params.get("low", 60.0)),
                    high=float(step.params.get("high", 7000.0)),
                    sidebands=int(step.params.get("sidebands", 3)),
                ).as_dict()
            }
        if kind == "crosstalk":
            target = float(schedule["frequency"])
            channel = int(step.params.get("driven_channel", 0))
            driven = analysis[:, channel]
            f0 = self._refine_f0(driven, fs, target)
            return {"crosstalk": measure_crosstalk_channels(analysis, fs, f0, driven_channel=channel).as_dict()}
        if kind == "level":
            return {"level": measure_level(left, fs).as_dict()}
        if kind == "dnr":
            f0 = self._refine_f0(left, fs, float(schedule["frequency"]))
            band = tuple(step.params.get("band", (20.0, 20000.0)))
            return {"dnr": measure_dnr(left, fs, f0, band=band).as_dict()}
        if kind == "multitone":
            freqs = tuple(float(v) for v in step.params.get("frequencies", ()))
            return {"multitone": measure_multitone(left, fs, freqs).as_dict()}
        if kind == "bandwidth":
            edges = step.params.get("edges")
            if not edges:
                raise ValueError("bandwidth step requires params.edges")
            bands = measure_cumulative_bands(left, fs, tuple(float(v) for v in edges))
            return {"bands": [band.as_dict() for band in bands]}
        raise ValueError(f"unsupported step kind {kind!r}")
