"""Isolate a sample-rate-dependent filter with mixed output/input Fs.

This is an operator-gated WDM-KS diagnostic.  It plays a low-level tone at one
sample rate and captures it at another; the analog tone frequency does not
change, so a level drop at 20 kHz identifies the device that filters it.

Example:
    python scripts/rate_path_isolation.py --allow-hardware \
        --out-fs 44100 --in-fs 48000 --freq 20000

Safety: default -20 dBFS; refuses louder than -20 dBFS without --allow-loud.
"""

from __future__ import annotations

import argparse
import json
import sys
import threading
from pathlib import Path

import numpy as np
import sounddevice as sd

from audio_lab.dsp.fit import fit_sine


def _run(
    out_fs: int,
    in_fs: int,
    freq: float,
    *,
    output_device: int,
    input_device: int,
    channels: int,
    dbfs: float,
    duration: float,
    tail: float,
    skip: float,
) -> dict:
    if not (0.0 < freq < out_fs / 2.0 and 0.0 < freq < in_fs / 2.0):
        raise ValueError("frequency must be below both Nyquist limits")
    out_frames = int(round((duration + tail) * out_fs))
    in_frames = int(round(duration * in_fs))
    n = np.arange(out_frames, dtype=np.float64)
    amp = 10.0 ** (dbfs / 20.0)
    wave = amp * np.sin(2.0 * np.pi * freq * n / out_fs)
    full = 1 << 31
    codes = np.floor(wave * (full - 1) + 0.5).astype(np.int32)
    payload = np.repeat(codes.reshape(-1, 1), channels, axis=1).astype("<i4").tobytes()

    need_bytes = in_frames * channels * 4
    data = bytearray()
    lock = threading.Lock()
    done = threading.Event()
    stats = {"overruns": 0, "status_events": 0}

    def input_callback(indata, frames, time_info, status):
        if status:
            with lock:
                stats["status_events"] += 1
                if getattr(status, "input_overflow", False):
                    stats["overruns"] += 1
        with lock:
            remaining = need_bytes - len(data)
            if remaining > 0:
                data.extend(bytes(indata)[:remaining])
            if len(data) >= need_bytes:
                done.set()
                raise sd.CallbackStop

    out_state = {"pos": 0}
    out_done = threading.Event()

    def output_callback(outdata, frames, time_info, status):
        del status
        need = frames * channels * 4
        with lock:
            pos = out_state["pos"]
            chunk = payload[pos:pos + need]
            out_state["pos"] = pos + len(chunk)
            finished = out_state["pos"] >= len(payload)
        if len(chunk) < need:
            chunk += bytes(need - len(chunk))
        outdata[:] = chunk
        if finished:
            out_done.set()
            raise sd.CallbackStop

    out_stream = in_stream = None
    try:
        out_stream = sd.RawOutputStream(
            device=output_device,
            samplerate=out_fs,
            channels=channels,
            dtype="int32",
            latency="low",
            callback=output_callback,
        )
        out_stream.start()
        in_stream = sd.RawInputStream(
            device=input_device,
            samplerate=in_fs,
            channels=channels,
            dtype="int32",
            latency="low",
            callback=input_callback,
        )
        in_stream.start()
        if not done.wait(duration + 3.0):
            raise RuntimeError("capture timeout")
        out_done.wait(2.0)
    finally:
        for stream in (in_stream, out_stream):
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass

    raw = bytes(data)
    if len(raw) != need_bytes:
        raise RuntimeError(f"captured {len(raw)} bytes, expected {need_bytes}")
    samples = np.frombuffer(raw, dtype="<i4").reshape(-1, channels).astype(np.float64) / full
    analysis = samples[int(round(skip * in_fs)):, 0]
    fit = fit_sine(analysis, in_fs, f0=freq)
    return {
        "out_fs": out_fs,
        "in_fs": in_fs,
        "freq": freq,
        "dbfs_requested": dbfs,
        "fit_amplitude_dbfs": float(20.0 * np.log10(max(fit.amplitude, 1e-30))),
        "fit_frequency": fit.frequency,
        "residual_rms": fit.residual_rms,
        "snr_db": fit.snr_db,
        "analysis_frames": int(analysis.size),
        "overruns": stats["overruns"],
        "status_events": stats["status_events"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-hardware", action="store_true", required=True)
    parser.add_argument("--allow-loud", action="store_true")
    parser.add_argument("--output-device", type=int, default=16)
    parser.add_argument("--input-device", type=int, default=25)
    parser.add_argument("--out-fs", type=int, default=44100)
    parser.add_argument("--in-fs", type=int, default=48000)
    parser.add_argument("--freq", type=float, default=20000.0)
    parser.add_argument("--dbfs", type=float, default=-20.0)
    parser.add_argument("--duration", type=float, default=0.5)
    parser.add_argument("--tail", type=float, default=0.5)
    parser.add_argument("--skip", type=float, default=0.3)
    parser.add_argument("--channels", type=int, default=2)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args()
    if args.dbfs > -20.0 and not args.allow_loud:
        raise SystemExit("refusing louder than -20 dBFS without --allow-loud")
    if not (0.0 <= args.skip < args.duration):
        raise SystemExit("need 0 <= skip < duration")
    if args.channels < 1:
        raise SystemExit("channels must be >= 1")
    result = _run(
        args.out_fs,
        args.in_fs,
        args.freq,
        output_device=args.output_device,
        input_device=args.input_device,
        channels=args.channels,
        dbfs=args.dbfs,
        duration=args.duration,
        tail=args.tail,
        skip=args.skip,
    )
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
