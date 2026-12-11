"""Safe, read-only WASAPI capability probe (no streams are opened).

Run:
    python scripts/probe_audio_formats.py
"""

from __future__ import annotations

import json

from audio_lab.audio_io.types import Direction, PcmFormat
from audio_lab.audio_io.wasapi import SoundDeviceBackend


def main() -> None:
    backend = SoundDeviceBackend()
    devices = backend.devices()
    rates = (44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000)
    formats = [PcmFormat(rate, 2, dtype) for rate in rates for dtype in ("int16", "int24", "int32")]
    result = {"devices": [d.as_dict() for d in devices], "probes": []}
    for device in devices:
        if "wasapi" not in device.hostapi.lower():
            continue
        direction = Direction.INPUT if device.max_input_channels else Direction.OUTPUT
        channels = 2 if (direction == Direction.INPUT and device.max_input_channels >= 2) or (
            direction == Direction.OUTPUT and device.max_output_channels >= 2) else 1
        probes = backend.probe_formats(
            device.index,
            direction,
            [PcmFormat(f.sample_rate, channels, f.dtype) for f in formats if
             (f.sample_rate <= 384000)],
        )
        result["probes"].extend(p.as_dict() for p in probes)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
