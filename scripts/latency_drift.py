"""Measure round-trip latency and combined clock drift at the current Fs.

Latency uses a wideband chirp and cross-correlation. Drift uses a long 1 kHz
tone and a free-frequency fit. Both are low-level WDM-KS loopbacks.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from audio_lab.audio_io.clocks import estimate_tone_drift
from audio_lab.audio_io.pcm import block_from_codes
from audio_lab.audio_io.types import Direction, PcmFormat
from audio_lab.audio_io.wdmks import WdmKsBackend
from audio_lab.measurements.timing import estimate_latency
from audio_lab.signals.generate import sine, white_noise


def _codes(samples: np.ndarray, channels: int) -> np.ndarray:
    full = 1 << 31
    mono = np.clip(np.asarray(samples, dtype=np.float64), -1.0, 1.0)
    codes = np.rint(mono * (full - 1)).astype(np.int32)
    return np.repeat(codes.reshape(-1, 1), channels, axis=1)


def _block(mono: np.ndarray, channels: int, fmt: PcmFormat):
    return block_from_codes(_codes(mono, channels), fmt)


def _loop(backend: WdmKsBackend, out_dev: int, in_dev: int, fmt: PcmFormat, mono: np.ndarray, capture_s: float):
    capture_frames = int(round(capture_s * fmt.sample_rate))
    block = _block(mono, fmt.channels, fmt)
    capture, stats = backend.loopback(in_dev, fmt, capture_frames, out_dev, block)
    x = capture.codes().astype(np.float64) / float(1 << (fmt.container_bits - 1))
    return x, stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allow-hardware", action="store_true", required=True)
    parser.add_argument("--fs", type=int, default=384000)
    parser.add_argument("--latency-s", type=float, default=0.5)
    parser.add_argument("--drift-s", type=float, default=10.0)
    parser.add_argument("--level-dbfs", type=float, default=-26.0)
    parser.add_argument("--json-out", default=None)
    args = parser.parse_args()
    if args.level_dbfs > -20.0:
        raise SystemExit("refusing above -20 dBFS")
    fs = int(args.fs)
    fmt = PcmFormat(fs, 2, "int32")
    backend = WdmKsBackend()
    out_dev = backend.find_device("Sonata", Direction.OUTPUT).index
    in_dev = backend.find_device("Cosmos", Direction.INPUT).index
    amp = 10 ** (args.level_dbfs / 20.0)

    # Wideband noise for latency; its autocorrelation has a sharp peak.
    n_lat = int(round((args.latency_s + 0.5) * fs))
    noise = white_noise(n_lat, 0.02, seed=17)
    lat_capture, lat_stats = _loop(backend, out_dev, in_dev, fmt, noise, args.latency_s)
    latency = estimate_latency(noise, lat_capture[:, 0], fs, max_delay_s=0.6)

    # Long tone for combined clock drift.
    n_drift = int(round((args.drift_s + 0.5) * fs))
    tone = sine(n_drift, fs, 1000.0, amp)
    drift_capture, drift_stats = _loop(backend, out_dev, in_dev, fmt, tone, args.drift_s)
    analysis = drift_capture[int(0.5 * fs):, 0]
    drift = estimate_tone_drift(analysis, fs, 1000.0)

    result = {
        "fs": fs,
        "level_dbfs": args.level_dbfs,
        "latency": latency.as_dict(),
        "drift": drift.as_dict(),
        "latency_stats": lat_stats.as_dict(),
        "drift_stats": drift_stats.as_dict(),
    }
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
