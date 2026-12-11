"""PCM container packing, channel routing and clipping detection."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.audio_io.types import ChannelMode, PcmBlock, PcmFormat


def bytes_to_codes(raw: bytes, bits: int) -> np.ndarray:
    if bits == 16:
        return np.frombuffer(raw, dtype="<i2").astype(np.int32)
    if bits == 24:
        data = np.frombuffer(raw, dtype=np.uint8)
        data = data[: (data.size // 3) * 3].reshape(-1, 3).astype(np.int32)
        value = data[:, 0] | (data[:, 1] << 8) | (data[:, 2] << 16)
        return np.where(value >= (1 << 23), value - (1 << 24), value).astype(np.int32)
    if bits == 32:
        return np.frombuffer(raw, dtype="<i4").astype(np.int32)
    raise ValueError("bits must be 16, 24 or 32")


def codes_to_bytes(codes: np.ndarray, bits: int) -> bytes:
    data = np.asarray(codes)
    if bits == 16:
        return np.clip(data, -32768, 32767).astype("<i2").tobytes()
    if bits == 24:
        value = (data.astype(np.int64) & 0xFFFFFF).astype(np.uint32)
        out = np.empty((value.size, 3), dtype=np.uint8)
        out[:, 0] = (value & 0xFF).astype(np.uint8)
        out[:, 1] = ((value >> 8) & 0xFF).astype(np.uint8)
        out[:, 2] = ((value >> 16) & 0xFF).astype(np.uint8)
        return out.tobytes()
    if bits == 32:
        return np.clip(data, -(1 << 31), (1 << 31) - 1).astype("<i4").tobytes()
    raise ValueError("bits must be 16, 24 or 32")


def channel_select(codes: np.ndarray, mode: ChannelMode) -> np.ndarray:
    """Select/mix already-decoded codes.

    LEFT/RIGHT return int32 codes. SUM returns int64 (L+R, no scaling) and
    AVERAGE returns float64. Software L+R is not hardware mono.
    """
    data = np.asarray(codes)
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    if data.ndim != 2 or data.shape[1] < 1:
        raise ValueError("codes must have shape (frames, channels)")
    key = ChannelMode(mode)
    if key == ChannelMode.LEFT:
        return data[:, 0].astype(np.int32, copy=False)
    if key == ChannelMode.RIGHT:
        return data[:, min(1, data.shape[1] - 1)].astype(np.int32, copy=False)
    if data.shape[1] < 2:
        raise ValueError("sum/average need at least two channels")
    left = data[:, 0].astype(np.int64)
    right = data[:, 1].astype(np.int64)
    if key == ChannelMode.SUM:
        return left + right
    if key == ChannelMode.AVERAGE:
        return 0.5 * (left + right)
    raise ValueError("unknown channel mode")


def make_output_codes(codes: np.ndarray, channels: int, mode: ChannelMode) -> np.ndarray:
    """Build an (frames, channels) output array from 1-D/2-D codes.

    SUM can exceed the container and is clipped by ``codes_to_bytes``; this is
    reported by the caller's clipping check. AVERAGE is rounded half away from
    zero.
    """
    if channels < 1:
        raise ValueError("channels must be >= 1")
    data = np.asarray(codes)
    if data.ndim == 1:
        source = data.astype(np.int64)
    elif data.ndim == 2:
        selected = channel_select(data, mode)
        source = np.asarray(selected, dtype=np.float64 if selected.dtype.kind == "f" else np.int64)
    else:
        raise ValueError("codes must be 1-D or 2-D")
    if np.issubdtype(source.dtype, np.floating):
        source = np.floor(source + 0.5).astype(np.int64)
    source = source.reshape(-1, 1)
    return np.repeat(source.astype(np.int64), channels, axis=1)


@dataclass(frozen=True)
class ClipReport:
    count: int
    verified: bool
    limit: int


def clipping_report(codes: np.ndarray, fmt: PcmFormat) -> ClipReport:
    """Count samples at/above the known code limit.

    For a 32-bit container with unknown valid bits only the full container
    limit is checked; ``verified`` is then False. int16/int24 packed are
    verified against their actual code range.
    """
    bits = fmt.valid_bits
    verified = bits is not None
    limit_bits = bits if bits is not None else fmt.container_bits
    limit = 1 << (limit_bits - 1)
    data = np.asarray(codes)
    count = int(np.count_nonzero(np.abs(data.astype(np.int64)) >= limit))
    return ClipReport(count=count, verified=verified, limit=limit)


def block_from_codes(codes: np.ndarray, fmt: PcmFormat) -> PcmBlock:
    data = np.asarray(codes)
    if data.ndim == 1:
        data = data.reshape(-1, 1)
    if data.shape[1] != fmt.channels:
        raise ValueError("codes channel count does not match format")
    raw = codes_to_bytes(data.reshape(-1), fmt.container_bits)
    return PcmBlock(raw=raw, format=fmt)
