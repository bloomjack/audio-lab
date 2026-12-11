"""Command-line interface for file-based DAC/ADC analysis and plans.

The CLI never opens audio hardware.  Hardware execution remains an explicit
operator action through the audio_io layer.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from audio_lab.audio_io.types import Direction
from audio_lab.experiments.profiles import PROFILES
from audio_lab.experiments.runner import DacMeasurementRunner, RunnerConfig
from audio_lab.experiments.scenario import DacScenario, build_dac_scenario
from audio_lab.measurements.harmonics import measure_harmonics
from audio_lab.measurements.noise import measure_noise
from audio_lab.measurements.spurs import measure_sfdr
from audio_lab.signals.generate import reference_signal
from audio_lab.storage.records import MeasurementStore, read_pcm32


def _json_default(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _json_dump(payload: dict[str, Any], *, out: str | None = None) -> None:
    text = json.dumps(
        payload,
        ensure_ascii=False,
        indent=2,
        allow_nan=True,
        default=_json_default,
    )
    if out:
        Path(out).write_text(text, encoding="utf-8")
    else:
        print(text)


def _parse_rates(value: str | None) -> tuple[int, ...] | None:
    if value is None or not value.strip():
        return None
    return tuple(int(part.strip()) for part in value.split(",") if part.strip())


def run_analyze(args: argparse.Namespace) -> dict[str, Any]:
    data = read_pcm32(args.pcm, channels=int(args.channels))
    if int(args.channels) > 1:
        if not (0 <= int(args.channel) < int(args.channels)):
            raise ValueError("channel is outside the PCM channel count")
        data = data[:, int(args.channel)]
    f0 = args.f0
    if f0 is None:
        from audio_lab.dsp.fit import fit_sine

        f0 = fit_sine(data, float(args.fs)).frequency

    harmonics = measure_harmonics(
        data,
        float(args.fs),
        f0=float(f0),
        n_harmonics=int(args.n_harmonics),
        method=args.method,
        band=(float(args.band_lo), None if args.band_hi is None else float(args.band_hi)),
    )
    sfdr = measure_sfdr(
        data,
        float(args.fs),
        float(f0),
        n_harmonics=int(args.n_harmonics),
        band=(float(args.band_lo), args.band_hi),
        exclude_harmonics=not args.sfdr_include_harmonics,
    )
    noise = measure_noise(
        data,
        float(args.fs),
        band=(float(args.band_lo), float(args.band_hi or args.fs / 2.0)),
        a_weighted=bool(args.a_weighted),
    )
    return {
        "kind": "analysis",
        "pcm": str(args.pcm),
        "fs": float(args.fs),
        "f0": float(harmonics.f0),
        "measurement": {
            "harmonics": {
                "method": harmonics.method,
                "thd_db": harmonics.thd_db,
                "thd_percent": harmonics.thd_percent,
                "thd_n_db": harmonics.thd_n_db,
                "thd_n_percent": harmonics.thd_n_percent,
                "snr_db": harmonics.snr_db,
                "sinad_db": harmonics.sinad_db,
                "fundamental_dbfs_peak": harmonics.fundamental_dbfs_peak,
                "harmonic_dbc": harmonics.harmonic_dbc,
            },
            "sfdr": sfdr.as_dict(),
            "noise": noise.as_dict(),
        },
        "parameters": {
            "n_harmonics": int(args.n_harmonics),
            "band": [float(args.band_lo), args.band_hi],
            "a_weighted": bool(args.a_weighted),
        },
    }


def run_plan(args: argparse.Namespace) -> dict[str, Any]:
    if args.profile not in PROFILES:
        raise ValueError(f"unknown profile {args.profile!r}")
    scenario = build_dac_scenario(
        PROFILES[args.profile],
        sample_rates=_parse_rates(args.sample_rates),
        name=args.name,
    )
    scenario.validate(allow_loud=bool(args.allow_loud))
    return scenario.as_dict()


def run_measurement(args: argparse.Namespace) -> dict[str, Any]:
    if args.scenario:
        payload = json.loads(Path(args.scenario).read_text(encoding="utf-8"))
        scenario = DacScenario.from_dict(payload)
    else:
        if not args.profile:
            raise ValueError("--scenario or --profile is required")
        scenario = build_dac_scenario(
            PROFILES[args.profile],
            sample_rates=_parse_rates(args.sample_rates),
            name=args.name,
        )

    if args.backend == "mock":
        from audio_lab.audio_io.mock import MockBackend

        backend = MockBackend()
        default_output, default_input = 1, 0
    elif args.backend == "wasapi":
        if not args.allow_hardware:
            raise ValueError("WASAPI execution requires --allow-hardware")
        from audio_lab.audio_io.wasapi import SoundDeviceBackend

        backend = SoundDeviceBackend()
        default_output = (
            None
            if args.output_device is not None
            else backend.find_device("Sonata", Direction.OUTPUT).index
        )
        default_input = (
            None
            if args.input_device is not None
            else backend.find_device("Cosmos", Direction.INPUT).index
        )
    elif args.backend == "wdmks":
        if not args.allow_hardware:
            raise ValueError("WDM-KS execution requires --allow-hardware")
        from audio_lab.audio_io.wdmks import WdmKsBackend

        backend = WdmKsBackend()
        # WDM-KS indices change after ADC re-enumeration.  Resolve by name
        # unless the operator explicitly overrides the indices.
        default_output = (
            None
            if args.output_device is not None
            else backend.find_device("Sonata", Direction.OUTPUT).index
        )
        default_input = (
            None
            if args.input_device is not None
            else backend.find_device("Cosmos", Direction.INPUT).index
        )
    else:
        raise ValueError(f"unknown backend {args.backend!r}")

    output_device = args.output_device if args.output_device is not None else default_output
    input_device = args.input_device if args.input_device is not None else default_input
    store = MeasurementStore(args.store)
    runner = DacMeasurementRunner(
        backend,
        store,
        RunnerConfig(
            output_device=output_device,
            input_device=input_device,
            dtype=args.dtype,
            duration_s=args.duration,
            settle_s=args.settle,
            play_tail_s=args.play_tail,
            blocksize=args.blocksize,
            allow_loud=args.allow_loud,
            run_label=args.run_label,
            overwrite=args.overwrite,
        ),
    )
    return runner.run(scenario).as_dict()


def run_selftest(_: argparse.Namespace) -> dict[str, Any]:
    ref = reference_signal(48000.0, 131072)
    m = measure_harmonics(ref.x, ref.fs, ref.f0, n_harmonics=4, method="fit")
    checks = {
        "thd": abs(m.thd_db - ref.expected_thd_db) < 0.01,
        "thd_n": abs(m.thd_n_db - ref.expected_thd_n_db) < 0.02,
        "snr": abs(m.snr_db - ref.expected_snr_db) < 0.05,
    }
    return {
        "kind": "selftest",
        "ok": all(checks.values()),
        "checks": checks,
        "expected": {
            "thd_db": ref.expected_thd_db,
            "thd_n_db": ref.expected_thd_n_db,
            "snr_db": ref.expected_snr_db,
        },
        "measured": {
            "thd_db": m.thd_db,
            "thd_n_db": m.thd_n_db,
            "snr_db": m.snr_db,
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="audio-lab", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    analyze = sub.add_parser("analyze", help="analyze a raw int32 PCM file")
    analyze.add_argument("--pcm", required=True, help="interleaved little-endian int32 PCM")
    analyze.add_argument("--fs", type=float, required=True)
    analyze.add_argument("--channels", type=int, default=1)
    analyze.add_argument("--channel", type=int, default=0)
    analyze.add_argument("--f0", type=float, default=None)
    analyze.add_argument("--n-harmonics", type=int, default=4)
    analyze.add_argument("--method", choices=("fit", "spectral"), default="fit")
    analyze.add_argument("--band-lo", type=float, default=20.0)
    analyze.add_argument("--band-hi", type=float, default=None)
    analyze.add_argument("--a-weighted", action="store_true")
    analyze.add_argument("--sfdr-include-harmonics", action="store_true")
    analyze.add_argument("--json-out", default=None)
    analyze.set_defaults(handler=run_analyze)

    plan = sub.add_parser("plan", help="write a declarative DAC measurement scenario")
    plan.add_argument("--profile", choices=tuple(PROFILES), default="ak4499ex")
    plan.add_argument("--sample-rates", default=None, help="comma-separated, e.g. 48000,96000")
    plan.add_argument("--name", default=None)
    plan.add_argument("--allow-loud", action="store_true")
    plan.add_argument("--json-out", default=None)
    plan.set_defaults(handler=run_plan)

    run = sub.add_parser("run", help="execute a scenario through mock or WASAPI")
    run.add_argument("--scenario", default=None, help="JSON produced by the plan command")
    run.add_argument("--profile", choices=tuple(PROFILES), default=None)
    run.add_argument("--sample-rates", default=None, help="comma-separated, e.g. 48000,96000")
    run.add_argument("--name", default=None)
    run.add_argument("--backend", choices=("mock", "wasapi", "wdmks"), default="mock")
    run.add_argument("--store", required=True, help="measurement store directory")
    run.add_argument("--run-label", default=None)
    run.add_argument("--duration", type=float, default=0.5)
    run.add_argument("--settle", type=float, default=0.3)
    run.add_argument("--play-tail", type=float, default=0.5)
    run.add_argument("--blocksize", type=int, default=0)
    run.add_argument("--output-device", type=int, default=None)
    run.add_argument("--input-device", type=int, default=None)
    run.add_argument("--dtype", choices=("int16", "int24", "int32"), default="int32")
    run.add_argument("--allow-loud", action="store_true")
    run.add_argument("--allow-hardware", action="store_true")
    run.add_argument("--overwrite", action="store_true")
    run.add_argument("--json-out", default=None)
    run.set_defaults(handler=run_measurement)

    selftest = sub.add_parser("selftest", help="run the Stage 1 synthetic reference check")
    selftest.add_argument("--json-out", default=None)
    selftest.set_defaults(handler=run_selftest)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        payload = args.handler(args)
    except Exception as exc:  # CLI boundary: structured error, non-zero exit
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    _json_dump(payload, out=args.json_out)
    return 0 if payload.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
