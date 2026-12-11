"""Typed audio I/O contracts (no hardware imports)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import numpy as np


class Direction(str, Enum):
    INPUT = "input"
    OUTPUT = "output"


class ChannelMode(str, Enum):
    LEFT = "left"
    RIGHT = "right"
    SUM = "sum"
    AVERAGE = "average"


@dataclass(frozen=True)
class DeviceInfo:
    index: int
    name: str
    hostapi: str
    max_input_channels: int
    max_output_channels: int
    default_samplerate: float
    default_low_input_latency: float = 0.0
    default_low_output_latency: float = 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "name": self.name,
            "hostapi": self.hostapi,
            "max_input_channels": self.max_input_channels,
            "max_output_channels": self.max_output_channels,
            "default_samplerate": self.default_samplerate,
            "default_low_input_latency": self.default_low_input_latency,
            "default_low_output_latency": self.default_low_output_latency,
        }


_DTYPE_BITS = {"int16": 16, "int24": 24, "int32": 32}


@dataclass(frozen=True)
class PcmFormat:
    sample_rate: int
    channels: int
    dtype: str

    def __post_init__(self) -> None:
        if self.sample_rate <= 0:
            raise ValueError("sample_rate must be positive")
        if self.channels < 1:
            raise ValueError("channels must be >= 1")
        if self.dtype not in _DTYPE_BITS:
            raise ValueError("dtype must be int16, int24 or int32")

    @property
    def container_bits(self) -> int:
        return _DTYPE_BITS[self.dtype]

    @property
    def bytes_per_sample(self) -> int:
        return self.container_bits // 8

    @property
    def block_align(self) -> int:
        return self.channels * self.bytes_per_sample

    @property
    def valid_bits(self) -> int | None:
        """Known valid bits, or None when only the container is known.

        A 32-bit WASAPI container is NOT evidence of 32 significant bits.
        int24 is packed by PortAudio and is known to carry 24 bits.
        """
        return {16: 16, 24: 24, 32: None}[self.container_bits]

    @property
    def valid_bits_verified(self) -> bool:
        return self.valid_bits is not None

    def as_dict(self) -> dict[str, Any]:
        return {
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "dtype": self.dtype,
            "container_bits": self.container_bits,
            "valid_bits": self.valid_bits,
            "valid_bits_verified": self.valid_bits_verified,
        }


@dataclass(frozen=True)
class FormatProbe:
    device_index: int
    direction: Direction
    format: PcmFormat
    supported: bool
    exclusive: bool
    error: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "device_index": self.device_index,
            "direction": self.direction.value,
            "format": self.format.as_dict(),
            "supported": self.supported,
            "exclusive": self.exclusive,
            "error": self.error,
        }


@dataclass(frozen=True)
class StreamStats:
    direction: Direction
    frames: int
    elapsed_s: float
    sample_rate: int
    channels: int
    container_bits: int
    valid_bits: int | None
    underruns: int = 0
    overruns: int = 0
    status_events: int = 0
    clipped_frames: int = 0
    clipping_verified: bool = False
    latency_s: float | None = None
    notes: tuple[str, ...] = ()

    @property
    def duration_s(self) -> float:
        return self.frames / float(self.sample_rate) if self.sample_rate else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "direction": self.direction.value,
            "frames": self.frames,
            "duration_s": self.duration_s,
            "elapsed_s": self.elapsed_s,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "container_bits": self.container_bits,
            "valid_bits": self.valid_bits,
            "underruns": self.underruns,
            "overruns": self.overruns,
            "status_events": self.status_events,
            "clipped_frames": self.clipped_frames,
            "clipping_verified": self.clipping_verified,
            "latency_s": self.latency_s,
            "notes": list(self.notes),
        }


@dataclass(frozen=True)
class PcmBlock:
    raw: bytes
    format: PcmFormat

    def __post_init__(self) -> None:
        if len(self.raw) % self.format.block_align != 0:
            raise ValueError("raw length is not a whole number of frames")

    @property
    def frames(self) -> int:
        return len(self.raw) // self.format.block_align

    def codes(self) -> np.ndarray:
        from audio_lab.audio_io.pcm import bytes_to_codes

        flat = bytes_to_codes(self.raw, self.format.container_bits)
        return flat.reshape(self.frames, self.format.channels)

    def channel(self, mode: ChannelMode) -> np.ndarray:
        from audio_lab.audio_io.pcm import channel_select

        return channel_select(self.codes(), mode)


@dataclass(frozen=True)
class CaptureResult:
    block: PcmBlock
    stats: StreamStats

    @property
    def frames(self) -> int:
        return self.block.frames

    def codes(self) -> np.ndarray:
        return self.block.codes()

    def channel(self, mode: ChannelMode) -> np.ndarray:
        return self.block.channel(mode)
