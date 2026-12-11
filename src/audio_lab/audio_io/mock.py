"""Deterministic mock audio backend for tests and agent dry-runs."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.audio_io.pcm import block_from_codes, clipping_report
from audio_lab.audio_io.types import (
    CaptureResult,
    ChannelMode,
    DeviceInfo,
    Direction,
    FormatProbe,
    PcmBlock,
    PcmFormat,
    StreamStats,
)


@dataclass
class MockState:
    last_playback: PcmBlock | None = None
    last_output_device: int | None = None


class MockBackend:
    name = "mock"

    def __init__(self, *, latency_s: float = 0.0) -> None:
        self.latency_s = float(latency_s)
        self.state = MockState()
        self._devices = [
            DeviceInfo(0, "Mock ADC", "Mock", 2, 0, 48000.0, latency_s, 0.0),
            DeviceInfo(1, "Mock DAC", "Mock", 0, 2, 48000.0, 0.0, latency_s),
        ]

    def devices(self) -> list[DeviceInfo]:
        return list(self._devices)

    def probe_formats(
        self,
        device_index: int,
        direction: Direction,
        formats: list[PcmFormat],
        *,
        exclusive: bool = True,
    ) -> list[FormatProbe]:
        device = self._device(device_index)
        if direction == Direction.INPUT and device.max_input_channels < 1:
            return [FormatProbe(device_index, direction, f, False, exclusive, "not an input") for f in formats]
        if direction == Direction.OUTPUT and device.max_output_channels < 1:
            return [FormatProbe(device_index, direction, f, False, exclusive, "not an output") for f in formats]
        return [FormatProbe(device_index, direction, f, True, exclusive) for f in formats]

    def capture(
        self,
        device_index: int,
        fmt: PcmFormat,
        frames: int,
        *,
        channel_mode: ChannelMode = ChannelMode.LEFT,
        overrun: bool = False,
        loopback: bool = True,
        timeout: float | None = None,
    ) -> CaptureResult:
        """Return a block and stats; loopback returns the last played block."""
        _ = channel_mode, timeout
        frames = int(frames)
        if frames <= 0:
            raise ValueError("frames must be positive")
        device = self._device(device_index)
        if device.max_input_channels < fmt.channels:
            raise ValueError("mock input has fewer channels than requested")
        if loopback and self.state.last_playback is not None and self.state.last_playback.format == fmt:
            source = self.state.last_playback.codes()
            codes = self._fit_frames(source, frames)
        else:
            codes = self._stimulus(fmt, frames)
        block = block_from_codes(codes, fmt)
        clip = clipping_report(codes, fmt)
        stats = StreamStats(
            direction=Direction.INPUT,
            frames=frames,
            elapsed_s=frames / float(fmt.sample_rate),
            sample_rate=fmt.sample_rate,
            channels=fmt.channels,
            container_bits=fmt.container_bits,
            valid_bits=fmt.valid_bits,
            overruns=1 if overrun else 0,
            status_events=1 if overrun else 0,
            clipped_frames=clip.count,
            clipping_verified=clip.verified,
            latency_s=self.latency_s,
            notes=("mock",),
        )
        return CaptureResult(block=block, stats=stats)

    def loopback(
        self,
        input_device: int,
        input_fmt: PcmFormat,
        frames: int,
        output_device: int,
        output_block: PcmBlock,
        *,
        blocksize: int = 0,
        timeout: float | None = None,
    ) -> tuple[CaptureResult, StreamStats]:
        """Mock loopback: play, then capture the same block (bit-exact)."""
        _ = blocksize
        if output_block.format != input_fmt:
            raise ValueError("mock loopback requires identical input/output formats")
        out_stats = self.play(output_device, output_block, timeout=timeout)
        capture = self.capture(input_device, input_fmt, frames, loopback=True, timeout=timeout)
        return capture, out_stats

    def play(
        self,
        device_index: int,
        block: PcmBlock,
        *,
        underrun: bool = False,
        timeout: float | None = None,
    ) -> StreamStats:
        _ = timeout
        device = self._device(device_index)
        if device.max_output_channels < block.format.channels:
            raise ValueError("mock output has fewer channels than requested")
        self.state.last_playback = block
        self.state.last_output_device = device_index
        clip = clipping_report(block.codes(), block.format)
        return StreamStats(
            direction=Direction.OUTPUT,
            frames=block.frames,
            elapsed_s=block.frames / float(block.format.sample_rate),
            sample_rate=block.format.sample_rate,
            channels=block.format.channels,
            container_bits=block.format.container_bits,
            valid_bits=block.format.valid_bits,
            underruns=1 if underrun else 0,
            status_events=1 if underrun else 0,
            clipped_frames=clip.count,
            clipping_verified=clip.verified,
            latency_s=self.latency_s,
            notes=("mock",),
        )

    def reset_loopback(self) -> None:
        self.state.last_playback = None

    def _device(self, index: int) -> DeviceInfo:
        for device in self._devices:
            if device.index == index:
                return device
        raise ValueError(f"unknown mock device index {index}")

    @staticmethod
    def _fit_frames(codes: np.ndarray, frames: int) -> np.ndarray:
        if codes.shape[0] >= frames:
            return codes[:frames]
        pad = np.zeros((frames - codes.shape[0], codes.shape[1]), dtype=codes.dtype)
        return np.vstack([codes, pad])

    @staticmethod
    def _stimulus(fmt: PcmFormat, frames: int) -> np.ndarray:
        n = np.arange(frames, dtype=np.float64)
        amplitude = 0.25 * float(1 << (fmt.container_bits - 1))
        wave = np.sin(2 * np.pi * 1000.0 * n / fmt.sample_rate) * amplitude
        codes = np.floor(wave + 0.5).astype(np.int32)
        return np.repeat(codes.reshape(-1, 1), fmt.channels, axis=1)
