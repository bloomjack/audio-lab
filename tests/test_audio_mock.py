import numpy as np
import pytest

from audio_lab.audio_io.clocks import ClockDriftEstimator
from audio_lab.audio_io.mock import MockBackend
from audio_lab.audio_io.pcm import block_from_codes
from audio_lab.audio_io.types import ChannelMode, Direction, PcmFormat


def test_mock_devices_and_probe():
    backend = MockBackend()
    devices = backend.devices()
    assert {d.index for d in devices} == {0, 1}
    fmt = PcmFormat(48000, 2, "int24")
    probes = backend.probe_formats(0, Direction.INPUT, [fmt])
    assert probes[0].supported is True
    assert backend.probe_formats(0, Direction.OUTPUT, [fmt])[0].supported is False


def test_mock_capture_and_stats():
    backend = MockBackend(latency_s=0.002)
    fmt = PcmFormat(48000, 2, "int24")
    result = backend.capture(0, fmt, 1024, overrun=True)
    assert result.frames == 1024
    assert result.block.format == fmt
    assert result.stats.overruns == 1
    assert result.stats.latency_s == pytest.approx(0.002)
    assert abs(float(np.max(np.abs(result.codes()))) - 0.25 * (1 << 23)) <= 1


def test_mock_loopback_is_be_exact():
    backend = MockBackend()
    fmt = PcmFormat(48000, 2, "int16")
    codes = np.arange(200, dtype=np.int32).reshape(100, 2) - 100
    out_block = block_from_codes(codes, fmt)
    stats = backend.play(1, out_block)
    assert stats.underruns == 0
    result = backend.capture(0, fmt, 100)
    assert np.array_equal(result.codes(), codes)
    assert result.stats.overruns == 0


def test_mock_play_underrun_and_channel_mode():
    backend = MockBackend()
    fmt = PcmFormat(48000, 2, "int24")
    block = block_from_codes(np.array([[10, 20], [30, 40]], dtype=np.int32), fmt)
    stats = backend.play(1, block, underrun=True)
    assert stats.underruns == 1
    assert backend.state.last_playback is block
    assert np.array_equal(block.channel(ChannelMode.LEFT), [10, 30])
    assert np.array_equal(block.channel(ChannelMode.RIGHT), [20, 40])


def test_clock_drift_estimator():
    fs = 48000.0
    ppm = 25.0
    est = ClockDriftEstimator()
    for i in range(6000):
        t = i * 0.01
        frames = int(round(fs * (1.0 + ppm * 1e-6) * t))
        est.add(frames, t)
    result = est.estimate(fs)
    assert abs(result.drift_ppm - ppm) < 0.5
    assert result.points == 6000
    assert result.r_squared > 0.999


def test_clock_drift_rejects_bad_samples():
    est = ClockDriftEstimator()
    est.add(0, 1.0)
    with pytest.raises(ValueError):
        est.add(1, 1.0)
    with pytest.raises(ValueError):
        ClockDriftEstimator().estimate(48000.0)
