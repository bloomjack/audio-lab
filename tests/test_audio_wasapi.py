import os

import pytest

from audio_lab.audio_io.types import Direction, PcmFormat
from audio_lab.audio_io.wasapi import SoundDeviceBackend

pytestmark = pytest.mark.hardware
HARDWARE = os.environ.get("AUDIO_LAB_HARDWARE") == "1"


@pytest.mark.skipif(not HARDWARE, reason="set AUDIO_LAB_HARDWARE=1 and confirm wiring/ranges")
def test_wasapi_capability_probe_is_read_only():
    backend = SoundDeviceBackend()
    devices = backend.devices()
    assert devices
    candidates = [d for d in devices if "wasapi" in d.hostapi.lower()]
    assert candidates
    fmt = PcmFormat(48000, 2, "int32")
    any_ok = False
    for device in candidates:
        direction = Direction.INPUT if device.max_input_channels else Direction.OUTPUT
        channels = 2 if (direction == Direction.INPUT and device.max_input_channels >= 2) or (
            direction == Direction.OUTPUT and device.max_output_channels >= 2) else 1
        probes = backend.probe_formats(device.index, direction,
                                       [PcmFormat(48000, channels, "int32")])
        any_ok = any_ok or any(p.supported for p in probes)
    assert any_ok
