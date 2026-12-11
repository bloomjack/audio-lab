import numpy as np
import pytest

from audio_lab.audio_io.pcm import (
    block_from_codes,
    bytes_to_codes,
    channel_select,
    clipping_report,
    codes_to_bytes,
    make_output_codes,
)
from audio_lab.audio_io.types import ChannelMode, PcmBlock, PcmFormat


@pytest.mark.parametrize("bits,dtype", [(16, "int16"), (24, "int24"), (32, "int32")])
def test_pcm_roundtrip(bits, dtype):
    fmt = PcmFormat(48000, 2, dtype)
    limit = 1 << (bits - 1)
    codes = np.array([-limit, -1, 0, 1, limit - 1], dtype=np.int64)
    raw = codes_to_bytes(codes, bits)
    assert len(raw) == codes.size * (bits // 8)
    back = bytes_to_codes(raw, bits)
    assert np.array_equal(back, codes.astype(np.int32))


def test_int32_valid_bits_are_not_assumed():
    fmt = PcmFormat(48000, 2, "int32")
    assert fmt.container_bits == 32
    assert fmt.valid_bits is None
    assert fmt.valid_bits_verified is False
    assert PcmFormat(48000, 2, "int24").valid_bits == 24


def test_channel_routing():
    codes = np.array([[10, -10], [20, -20], [30, -30]], dtype=np.int32)
    assert np.array_equal(channel_select(codes, ChannelMode.LEFT), [10, 20, 30])
    assert np.array_equal(channel_select(codes, ChannelMode.RIGHT), [-10, -20, -30])
    assert np.array_equal(channel_select(codes, ChannelMode.SUM), [0, 0, 0])
    assert np.allclose(channel_select(codes, ChannelMode.AVERAGE), [0, 0, 0])


def test_make_output_codes_and_clipping():
    source = np.array([[100, -100], [200, -200]], dtype=np.int32)
    out = make_output_codes(source, 2, ChannelMode.LEFT)
    assert out.shape == (2, 2)
    assert np.array_equal(out[:, 0], out[:, 1])
    fmt = PcmFormat(48000, 2, "int16")
    over = make_output_codes(np.array([[32767, 32767]]), 2, ChannelMode.SUM)
    report = clipping_report(over, fmt)
    assert report.verified is True
    assert report.count >= 1
    block = block_from_codes(over, fmt)
    assert block.frames == 1


def test_pcm_block_codes_and_channel():
    fmt = PcmFormat(44100, 2, "int24")
    codes = np.array([[1, -1], [2, -2]], dtype=np.int32)
    block = block_from_codes(codes, fmt)
    assert block.frames == 2
    assert np.array_equal(block.codes(), codes)
    assert np.array_equal(block.channel(ChannelMode.RIGHT), [-1, -2])


def test_invalid_pcm_inputs():
    with pytest.raises(ValueError):
        PcmFormat(0, 2, "int24")
    with pytest.raises(ValueError):
        PcmFormat(48000, 0, "int24")
    with pytest.raises(ValueError):
        PcmFormat(48000, 2, "float32")
    with pytest.raises(ValueError):
        PcmBlock(b"\x00", PcmFormat(48000, 2, "int16"))
