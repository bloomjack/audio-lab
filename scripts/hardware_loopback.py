"""Operator-gated low-level hardware loopback (Sonata out -> Cosmos in).

Safety: default -60 dBFS; refuses > -20 dBFS without --allow-loud.
Both WASAPI streams are opened/started in the caller thread (PortAudio on this
host rejects an output stream opened in a secondary Python thread).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from audio_lab.audio_io.pcm import block_from_codes
from audio_lab.audio_io.types import ChannelMode, PcmFormat
from audio_lab.audio_io.wasapi import SoundDeviceBackend
from audio_lab.dsp.fit import fit_sine
from audio_lab.dsp.power import rms
from audio_lab.units import db_rms


def find_device(backend: SoundDeviceBackend, name: str, direction: str):
    needle = name.lower()
    for device in backend.devices():
        if needle not in device.name.lower() or "wasapi" not in device.hostapi.lower():
            continue
        if direction == "output" and device.max_output_channels >= 2:
            return device
        if direction == "input" and device.max_input_channels >= 2:
            return device
    raise SystemExit(f"no WASAPI {direction} device matching {name!r}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-name", default="Cosmos")
    parser.add_argument("--output-name", default="Sonata")
    parser.add_argument("--fs", type=int, default=48000)
    parser.add_argument("--dtype", choices=("int16", "int24", "int32"), default="int24")
    parser.add_argument("--dbfs", type=float, default=-60.0)
    parser.add_argument("--freq", type=float, default=1000.0)
    parser.add_argument("--duration", type=float, default=0.5)
    parser.add_argument("--capture-out", default="hardware_capture.raw")
    parser.add_argument("--json", default=None)
    parser.add_argument("--skip", type=float, default=0.3, help="skip DAC/ADC startup before analysis")
    parser.add_argument("--allow-loud", action="store_true")
    args = parser.parse_args()
    if args.dbfs > -20.0 and not args.allow_loud:
        raise SystemExit("refusing level above -20 dBFS without --allow-loud")
    if args.duration <= 0 or args.skip < 0 or args.skip >= args.duration:
        raise SystemExit("need 0 <= skip < duration")

    backend = SoundDeviceBackend()
    out_dev = find_device(backend, args.output_name, "output")
    in_dev = find_device(backend, args.input_name, "input")
    fmt = PcmFormat(args.fs, 2, args.dtype)
    capture_frames = int(round(args.duration * args.fs))
    play_frames = capture_frames + int(0.5 * args.fs)
    n = np.arange(play_frames, dtype=np.float64)
    amp = 10.0 ** (args.dbfs / 20.0)
    full = 1 << (fmt.container_bits - 1)
    wave = amp * np.sin(2.0 * np.pi * args.freq * n / args.fs)
    codes = np.floor(wave * (full - 1) + 0.5).astype(np.int32)
    output_block = block_from_codes(np.repeat(codes.reshape(-1, 1), 2, axis=1), fmt)
    capture, out_stats = backend.loopback(
        in_dev.index, fmt, capture_frames, out_dev.index, output_block
    )
    data = capture.channel(ChannelMode.LEFT).astype(np.float64)
    analysis = data[int(args.skip * args.fs):]
    result = {
        "output_device": out_dev.as_dict(),
        "input_device": in_dev.as_dict(),
        "format": fmt.as_dict(),
        "requested_dbfs": args.dbfs,
        "freq": args.freq,
        "output_stats": out_stats.as_dict(),
        "capture_stats": capture.stats.as_dict(),
        "analysis_start_s": args.skip,
        "analysis_frames": len(analysis),
        "captured_peak_dbfs": float(20.0 * np.log10(max(np.max(np.abs(analysis)) / full, 1e-30))),
        "captured_rms_dbfs": float(db_rms(rms(analysis) / full)),
    }
    try:
        fit = fit_sine(analysis / full, float(args.fs), f0=args.freq)
        result["fit"] = {
            "frequency": fit.frequency,
            "amplitude_dbfs": float(20.0 * np.log10(max(fit.amplitude, 1e-30))),
            "phase": fit.phase,
            "residual_rms": fit.residual_rms,
            "snr_db": fit.snr_db,
        }
    except Exception as exc:
        result["fit_error"] = str(exc)
    out_path = Path(args.capture_out)
    out_path.write_bytes(capture.block.raw)
    result["capture_file"] = str(out_path.resolve())
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.json:
        Path(args.json).write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
