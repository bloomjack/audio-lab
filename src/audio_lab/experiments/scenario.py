"""Declarative DAC measurement scenarios.

A scenario is a source-independent plan: it names the bench, the sample rates,
the measurement kinds and the parameters.  Execution (opening streams, playing
signals) is intentionally separate so the same plan can run on Sonata now and
on AK4499EX later, or on a mock/file backend.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from audio_lab.experiments.profiles import PROFILES, BenchProfile

_ALLOWED_KINDS = {
    "thd_vs_level",
    "thd_vs_freq",
    "noise",
    "sfdr",
    "imd_ccif",
    "imd_smpte",
    "crosstalk",
    "frequency_response",
    "level",
    "dnr",
    "multitone",
    "bandwidth",
}


@dataclass(frozen=True)
class ScenarioStep:
    name: str
    kind: str
    fs: int
    level_dbfs: float | None = None
    frequency: float | None = None
    params: dict[str, Any] = field(default_factory=dict)
    notes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("step name must be non-empty")
        if self.kind not in _ALLOWED_KINDS:
            raise ValueError(f"unknown step kind {self.kind!r}")
        if int(self.fs) <= 0:
            raise ValueError("fs must be positive")

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "kind": self.kind,
            "fs": self.fs,
            "level_dbfs": self.level_dbfs,
            "frequency": self.frequency,
            "params": dict(self.params),
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class DacScenario:
    name: str
    bench: BenchProfile
    steps: tuple[ScenarioStep, ...]
    notes: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "bench": self.bench.as_dict(),
            "steps": [step.as_dict() for step in self.steps],
            "notes": list(self.notes),
        }

    @classmethod
    def from_dict(
        cls,
        payload: dict[str, Any],
        *,
        bench: BenchProfile | None = None,
    ) -> "DacScenario":
        if bench is None:
            bench_name = str(payload.get("bench", {}).get("name", ""))
            for candidate in PROFILES.values():
                if candidate.name == bench_name:
                    bench = candidate
                    break
            if bench is None:
                raise ValueError(f"unknown bench profile {bench_name!r}")
        steps = []
        for item in payload.get("steps", []):
            steps.append(
                ScenarioStep(
                    name=str(item["name"]),
                    kind=str(item["kind"]),
                    fs=int(item["fs"]),
                    level_dbfs=item.get("level_dbfs"),
                    frequency=item.get("frequency"),
                    params=dict(item.get("params", {})),
                    notes=tuple(item.get("notes", ())),
                )
            )
        return cls(
            name=str(payload["name"]),
            bench=bench,
            steps=tuple(steps),
            notes=tuple(payload.get("notes", ())),
        )

    def validate(self, *, allow_loud: bool = False) -> None:
        if not self.steps:
            raise ValueError("scenario has no steps")
        for step in self.steps:
            if step.kind == "crosstalk" and not self.bench.stereo:
                raise ValueError(
                    f"{step.name}: crosstalk requires independent L/R channels; "
                    "the bench profile is marked parallel/mono"
                )
            self.bench.validate_fs(step.fs)
            nyquist = float(step.fs) / 2.0
            if step.frequency is not None and not (0.0 < float(step.frequency) < nyquist):
                raise ValueError(f"{step.name}: frequency is outside Nyquist")
            if step.level_dbfs is not None:
                self.bench.validate_level(float(step.level_dbfs), allow_loud=allow_loud)
            levels = step.params.get("levels_dbfs", ())
            for level in levels:
                self.bench.validate_level(float(level), allow_loud=allow_loud)
            for key in ("f1", "f2", "low", "high"):
                if key in step.params and not (0.0 < float(step.params[key]) < nyquist):
                    raise ValueError(f"{step.name}: {key} is outside Nyquist")
            for freq in step.params.get("frequencies", ()):
                if not (0.0 < float(freq) < nyquist):
                    raise ValueError(f"{step.name}: frequency {freq} is outside Nyquist")
            edges = step.params.get("edges")
            if edges is not None:
                values = [float(v) for v in edges]
                if len(values) < 2 or any(b <= a for a, b in zip(values, values[1:])):
                    raise ValueError(f"{step.name}: edges must be strictly increasing")
                if values[-1] > nyquist + 1e-9:
                    raise ValueError(f"{step.name}: edge is outside Nyquist")
            band = step.params.get("band")
            if band is not None:
                lo, hi = float(band[0]), float(band[1])
                if not (0.0 <= lo < hi <= nyquist + 1e-9):
                    raise ValueError(f"{step.name}: band is outside Nyquist")


def _default_sample_rates(bench: BenchProfile) -> tuple[int, ...]:
    if bench.allowed_sample_rates is not None:
        return tuple(bench.allowed_sample_rates)
    if "Sonata" in bench.dac.name:
        return (48000, 96000, 192000)
    return (44100, 48000, 96000, 192000, 384000)


def build_dac_scenario(
    bench: BenchProfile,
    *,
    sample_rates: tuple[int, ...] | None = None,
    levels_dbfs: tuple[float, ...] = (-60.0, -20.0, -6.0, -1.0),
    frequencies: tuple[float, ...] = (20.0, 100.0, 1000.0, 10000.0, 20000.0),
    name: str | None = None,
) -> DacScenario:
    """Build a standard DAC characterization plan for *bench*.

    The generated steps are analysis plans, not hardware actions.  Call
    :meth:`DacScenario.validate` before execution; loud levels require the
    caller's explicit ``allow_loud=True``.
    """
    rates = tuple(_default_sample_rates(bench) if sample_rates is None else sample_rates)
    if not rates:
        raise ValueError("sample_rates must be non-empty")
    steps: list[ScenarioStep] = []
    for fs in rates:
        fs = int(fs)
        nyquist = fs / 2.0
        usable_freqs = tuple(float(f) for f in frequencies if 0.0 < float(f) < nyquist)
        if not usable_freqs:
            raise ValueError(f"no test frequencies fit below Nyquist for fs={fs}")
        band_hi = min(20000.0, 0.45 * fs)
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-thd-vs-level",
                kind="thd_vs_level",
                fs=fs,
                frequency=1000.0,
                params={"levels_dbfs": list(levels_dbfs), "f0": 1000.0},
            )
        )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-thd-vs-frequency",
                kind="thd_vs_freq",
                fs=fs,
                level_dbfs=-6.0,
                params={"levels_dbfs": [-6.0], "frequencies": list(usable_freqs)},
            )
        )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-noise",
                kind="noise",
                fs=fs,
                params={"band": [20.0, band_hi]},
            )
        )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-sfdr",
                kind="sfdr",
                fs=fs,
                frequency=1000.0,
                params={"f0": 1000.0, "n_harmonics": 4},
            )
        )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-imd-ccif",
                kind="imd_ccif",
                fs=fs,
                level_dbfs=-6.0,
                params={"f1": 19000.0, "f2": 20000.0},
            )
        )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-imd-smpte",
                kind="imd_smpte",
                fs=fs,
                level_dbfs=-6.0,
                params={"low": 60.0, "high": 7000.0, "sidebands": 3},
            )
        )
        if bench.stereo:
            steps.append(
                ScenarioStep(
                    name=f"{fs // 1000}k-crosstalk",
                    kind="crosstalk",
                    fs=fs,
                    level_dbfs=-6.0,
                    frequency=1000.0,
                    params={"f0": 1000.0},
                )
            )
        steps.append(
            ScenarioStep(
                name=f"{fs // 1000}k-frequency-response",
                kind="frequency_response",
                fs=fs,
                level_dbfs=-6.0,
                params={"frequencies": list(usable_freqs)},
            )
        )
    notes = [
        "44.1-family is included only when the bench profile supports it; Sonata uses 48-family by default.",
        "Every step must be replayed with its stored PCM and parameters.",
        "ADC calibration and absolute volts are optional; uncalibrated results are relative.",
    ]
    return DacScenario(
        name=name or f"dac-characterization-{bench.name}",
        bench=bench,
        steps=tuple(steps),
        notes=tuple(notes),
    )
