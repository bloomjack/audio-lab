"""WDM-KS host-API backend for the 44.1 kHz diagnostic path.

This backend uses the same sounddevice raw-stream implementation as
:class:`SoundDeviceBackend`, but opens streams without WASAPI extra settings.
It is intended for the case where the WASAPI 44.1 kHz path is not transparent
(measured as a strong level/frequency-response error), while WDM-KS at the same
nominal rate is clean.  It is not a claim that WDM-KS is universally
bit-transparent: record its use with the measurement metadata.
"""

from __future__ import annotations

from audio_lab.audio_io.wasapi import SoundDeviceBackend


class WdmKsBackend(SoundDeviceBackend):
    name = "wdm-ks-portaudio"
    hostapi_key = "wdm-ks"
