"""Audio I/O layer: typed contracts, PCM helpers, mock and WASAPI backends."""

from audio_lab.audio_io.clocks import ClockDriftEstimator, DriftEstimate, ToneDriftEstimate, estimate_tone_drift
from audio_lab.audio_io.mock import MockBackend
from audio_lab.audio_io.pcm import (
    ClipReport,
    block_from_codes,
    bytes_to_codes,
    channel_select,
    clipping_report,
    codes_to_bytes,
    make_output_codes,
)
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

try:
    from audio_lab.audio_io.wasapi import AudioIOError, SoundDeviceBackend
    from audio_lab.audio_io.wdmks import WdmKsBackend
except Exception:  # sounddevice is optional for file-only/DSP use
    SoundDeviceBackend = None  # type: ignore[assignment]
    WdmKsBackend = None  # type: ignore[assignment]
    AudioIOError = RuntimeError  # type: ignore[assignment]

__all__ = [
    "AudioIOError",
    "CaptureResult",
    "ChannelMode",
    "ClockDriftEstimator",
    "estimate_tone_drift",
    "ClipReport",
    "DeviceInfo",
    "Direction",
    "DriftEstimate",
    "ToneDriftEstimate",
    "FormatProbe",
    "MockBackend",
    "PcmBlock",
    "PcmFormat",
    "SoundDeviceBackend",
    "WdmKsBackend",
    "StreamStats",
    "block_from_codes",
    "bytes_to_codes",
    "channel_select",
    "clipping_report",
    "codes_to_bytes",
    "make_output_codes",
]
