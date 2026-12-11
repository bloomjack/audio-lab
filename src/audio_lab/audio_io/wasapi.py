"""WASAPI/PortAudio backend via python-sounddevice.

Exclusive mode is requested with ``explicit_sample_format=True`` so PortAudio
does not silently select a working sample format.  A 32-bit container is still
not proof of 32 valid bits: ``PcmFormat.valid_bits`` is None for int32.

Real streaming is intentionally not exercised by the default test suite; see
docs/stage2-plan.md for the operator-gated hardware checklist.
"""

from __future__ import annotations

import threading
import time
from typing import Iterable

import numpy as np

from audio_lab.audio_io.pcm import clipping_report
from audio_lab.audio_io.types import (
    CaptureResult,
    DeviceInfo,
    Direction,
    FormatProbe,
    PcmBlock,
    PcmFormat,
    StreamStats,
)

try:
    import sounddevice as sd
except Exception as exc:  # pragma: no cover - depends on installation
    sd = None
    _IMPORT_ERROR = str(exc)
else:
    _IMPORT_ERROR = None


class AudioIOError(RuntimeError):
    pass


def _require_sounddevice() -> None:
    if sd is None:
        raise AudioIOError(f"sounddevice is not available: {_IMPORT_ERROR}")


def _wasapi_extra(exclusive: bool = True):
    _require_sounddevice()
    return sd.WasapiSettings(exclusive=exclusive, auto_convert=False, explicit_sample_format=True)


def _latency_value(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (tuple, list)):
        return float(max(value)) if value else None
    return float(value)


class SoundDeviceBackend:
    name = "wasapi-portaudio"
    hostapi_key = "wasapi"

    def _extra_settings(self, exclusive: bool = True):
        """Host-API specific stream settings.

        WASAPI must be opened exclusively with an explicit sample format;
        WDM-KS is opened without a WASAPI extra-settings object.
        """
        if self.hostapi_key == "wasapi":
            return _wasapi_extra(bool(exclusive))
        return None

    def _hostapi_matches(self, hostapi: str) -> bool:
        key = self.hostapi_key.lower().replace("_", "-")
        return key in str(hostapi).lower().replace("_", "-")

    def devices(self, direction: Direction | None = None) -> list[DeviceInfo]:
        _require_sounddevice()
        result: list[DeviceInfo] = []
        for index, device in enumerate(sd.query_devices()):
            host = sd.query_hostapis(device["hostapi"])["name"]
            if direction == Direction.INPUT and device["max_input_channels"] < 1:
                continue
            if direction == Direction.OUTPUT and device["max_output_channels"] < 1:
                continue
            result.append(
                DeviceInfo(
                    index=index,
                    name=device["name"],
                    hostapi=host,
                    max_input_channels=int(device["max_input_channels"]),
                    max_output_channels=int(device["max_output_channels"]),
                    default_samplerate=float(device["default_samplerate"]),
                    default_low_input_latency=float(device.get("default_low_input_latency", 0.0)),
                    default_low_output_latency=float(device.get("default_low_output_latency", 0.0)),
                )
            )
        return result

    def device(self, index: int) -> DeviceInfo:
        for device in self.devices():
            if device.index == index:
                return device
        raise AudioIOError(f"unknown device index {index}")

    def find_device(
        self,
        name: str,
        direction: Direction,
        *,
        hostapi_only: bool = True,
    ) -> DeviceInfo:
        """Find a device by a case-insensitive name substring.

        Useful for WDM-KS, whose indices change when the ADC re-enumerates.
        """
        needle = str(name).lower()
        for device in self.devices(direction):
            if needle not in device.name.lower():
                continue
            if hostapi_only and not self._hostapi_matches(device.hostapi):
                continue
            return device
        raise AudioIOError(
            f"no {direction.value} device matching {name!r} on {self.hostapi_key}"
        )

    def probe_formats(
        self,
        device_index: int,
        direction: Direction,
        formats: Iterable[PcmFormat],
        *,
        exclusive: bool = True,
    ) -> list[FormatProbe]:
        _require_sounddevice()
        device = self.device(device_index)
        if not self._hostapi_matches(device.hostapi):
            return [
                FormatProbe(device_index, direction, fmt, False, exclusive,
                            f"host API {device.hostapi!r} does not match {self.hostapi_key!r}")
                for fmt in formats
            ]
        extra = self._extra_settings(exclusive)
        result = []
        for fmt in formats:
            try:
                if direction == Direction.INPUT:
                    sd.check_input_settings(
                        device=device_index,
                        samplerate=fmt.sample_rate,
                        channels=fmt.channels,
                        dtype=fmt.dtype,
                        extra_settings=extra,
                    )
                else:
                    sd.check_output_settings(
                        device=device_index,
                        samplerate=fmt.sample_rate,
                        channels=fmt.channels,
                        dtype=fmt.dtype,
                        extra_settings=extra,
                    )
                result.append(FormatProbe(device_index, direction, fmt, True, exclusive))
            except Exception as exc:
                result.append(FormatProbe(device_index, direction, fmt, False, exclusive, str(exc)))
        return result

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
        """Open input and output callback streams in the CALLER thread.

        PortAudio/WASAPI on this host rejects a RawOutputStream opened in a
        secondary Python thread ("Invalid device"), so simultaneous loopback
        must create/start both streams in the main thread. The callbacks run
        on PortAudio threads as usual.
        """
        _require_sounddevice()
        frames = int(frames)
        if frames <= 0:
            raise ValueError("frames must be positive")
        in_extra = self._extra_settings(True)
        out_extra = self._extra_settings(True)
        try:
            sd.check_input_settings(device=input_device, samplerate=input_fmt.sample_rate,
                                    channels=input_fmt.channels, dtype=input_fmt.dtype,
                                    extra_settings=in_extra)
            sd.check_output_settings(device=output_device, samplerate=output_block.format.sample_rate,
                                     channels=output_block.format.channels,
                                     dtype=output_block.format.dtype, extra_settings=out_extra)
        except Exception as exc:
            raise AudioIOError(f"loopback format not supported: {exc}") from exc

        in_frames = frames * input_fmt.block_align
        capture_data = bytearray()
        capture_lock = threading.Lock()
        capture_done = threading.Event()
        capture_stats = {"overruns": 0, "status_events": 0}

        def input_callback(indata, cb_frames, time_info, status):
            if status:
                with capture_lock:
                    capture_stats["status_events"] += 1
                    if getattr(status, "input_overflow", False):
                        capture_stats["overruns"] += 1
            with capture_lock:
                remaining = in_frames - len(capture_data)
                if remaining > 0:
                    capture_data.extend(bytes(indata)[:remaining])
                if len(capture_data) >= in_frames:
                    capture_done.set()
                    raise sd.CallbackStop

        payload = output_block.raw
        total = len(payload)
        out_align = output_block.format.block_align
        out_state = {"pos": 0, "underruns": 0, "status_events": 0}
        out_lock = threading.Lock()
        out_done = threading.Event()

        def output_callback(outdata, cb_frames, time_info, status):
            if status:
                with out_lock:
                    out_state["status_events"] += 1
                    if getattr(status, "output_underflow", False):
                        out_state["underruns"] += 1
            need = cb_frames * out_align
            with out_lock:
                pos = out_state["pos"]
                chunk = payload[pos:pos + need]
                out_state["pos"] = pos + len(chunk)
                finished = out_state["pos"] >= total
            if len(chunk) < need:
                chunk += bytes(need - len(chunk))
            try:
                outdata[:] = chunk
            except Exception:
                np.frombuffer(outdata, dtype=np.uint8)[:] = np.frombuffer(chunk, dtype=np.uint8)
            if finished:
                out_done.set()
                raise sd.CallbackStop

        in_stream = None
        out_stream = None
        capture_latency = None
        output_latency = None
        started = time.monotonic()
        try:
            out_stream = sd.RawOutputStream(
                device=output_device,
                samplerate=output_block.format.sample_rate,
                channels=output_block.format.channels,
                dtype=output_block.format.dtype,
                blocksize=int(blocksize),
                latency="low",
                extra_settings=out_extra,
                callback=output_callback,
            )
            out_stream.start()
            output_latency = _latency_value(out_stream.latency)
            in_stream = sd.RawInputStream(
                device=input_device,
                samplerate=input_fmt.sample_rate,
                channels=input_fmt.channels,
                dtype=input_fmt.dtype,
                blocksize=int(blocksize),
                latency="low",
                extra_settings=in_extra,
                callback=input_callback,
            )
            in_stream.start()
            capture_latency = _latency_value(in_stream.latency)
            wait = timeout if timeout is not None else frames / float(input_fmt.sample_rate) + 2.0
            if not capture_done.wait(wait):
                raise AudioIOError("loopback capture timeout")
            out_done.wait(2.0)
        except AudioIOError:
            raise
        except Exception as exc:
            raise AudioIOError(f"loopback failed: {exc}") from exc
        finally:
            for stream in (in_stream, out_stream):
                if stream is not None:
                    try:
                        stream.stop()
                        stream.close()
                    except Exception:
                        pass
        elapsed = time.monotonic() - started
        with capture_lock:
            raw = bytes(capture_data)
            in_overruns = capture_stats["overruns"]
            in_status = capture_stats["status_events"]
        if len(raw) != in_frames:
            raise AudioIOError(f"loopback returned {len(raw) // input_fmt.block_align} input frames")
        capture_block = PcmBlock(raw=raw, format=input_fmt)
        in_clip = clipping_report(capture_block.codes(), input_fmt)
        input_result = CaptureResult(
            block=capture_block,
            stats=StreamStats(
                direction=Direction.INPUT,
                frames=frames,
                elapsed_s=elapsed,
                sample_rate=input_fmt.sample_rate,
                channels=input_fmt.channels,
                container_bits=input_fmt.container_bits,
                valid_bits=input_fmt.valid_bits,
                overruns=in_overruns,
                status_events=in_status,
                clipped_frames=in_clip.count,
                clipping_verified=in_clip.verified,
                latency_s=capture_latency,
                notes=("loopback",),
            ),
        )
        with out_lock:
            underruns = out_state["underruns"]
            out_status = out_state["status_events"]
        out_clip = clipping_report(output_block.codes(), output_block.format)
        output_stats = StreamStats(
            direction=Direction.OUTPUT,
            frames=output_block.frames,
            elapsed_s=elapsed,
            sample_rate=output_block.format.sample_rate,
            channels=output_block.format.channels,
            container_bits=output_block.format.container_bits,
            valid_bits=output_block.format.valid_bits,
            underruns=underruns,
            status_events=out_status,
            clipped_frames=out_clip.count,
            clipping_verified=out_clip.verified,
            latency_s=output_latency,
            notes=("loopback",),
        )
        return input_result, output_stats

    def capture(
        self,
        device_index: int,
        fmt: PcmFormat,
        frames: int,
        *,
        timeout: float | None = None,
        blocksize: int = 0,
    ) -> CaptureResult:
        _require_sounddevice()
        frames = int(frames)
        if frames <= 0:
            raise ValueError("frames must be positive")
        extra = self._extra_settings(True)
        try:
            sd.check_input_settings(device=device_index, samplerate=fmt.sample_rate,
                                    channels=fmt.channels, dtype=fmt.dtype,
                                    extra_settings=extra)
        except Exception as exc:
            raise AudioIOError(f"input format not supported: {exc}") from exc
        needed = frames * fmt.block_align
        data = bytearray()
        lock = threading.Lock()
        done = threading.Event()
        stats = {"overruns": 0, "status_events": 0}

        def callback(indata, callback_frames, time_info, status):
            if status:
                with lock:
                    stats["status_events"] += 1
                    if getattr(status, "input_overflow", False):
                        stats["overruns"] += 1
            with lock:
                remaining = needed - len(data)
                if remaining > 0:
                    chunk = bytes(indata)
                    data.extend(chunk[:remaining])
                if len(data) >= needed:
                    done.set()
                    raise sd.CallbackStop

        stream = None
        latency_s = None
        started = time.monotonic()
        try:
            stream = sd.RawInputStream(
                device=device_index,
                samplerate=fmt.sample_rate,
                channels=fmt.channels,
                dtype=fmt.dtype,
                blocksize=int(blocksize),
                latency="low",
                extra_settings=extra,
                callback=callback,
            )
            stream.start()
            latency_s = _latency_value(stream.latency)
            wait = timeout if timeout is not None else frames / float(fmt.sample_rate) + 2.0
            if not done.wait(wait):
                raise AudioIOError("input timeout")
        except AudioIOError:
            raise
        except Exception as exc:
            raise AudioIOError(f"capture failed: {exc}") from exc
        finally:
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
        elapsed = time.monotonic() - started
        with lock:
            raw = bytes(data)
            overruns = stats["overruns"]
            status_events = stats["status_events"]
        actual_frames = len(raw) // fmt.block_align
        if actual_frames != frames:
            raise AudioIOError(f"capture returned {actual_frames} frames, expected {frames}")
        block = PcmBlock(raw=raw, format=fmt)
        clip = clipping_report(block.codes(), fmt)
        stream_stats = StreamStats(
            direction=Direction.INPUT,
            frames=actual_frames,
            elapsed_s=elapsed,
            sample_rate=fmt.sample_rate,
            channels=fmt.channels,
            container_bits=fmt.container_bits,
            valid_bits=fmt.valid_bits,
            overruns=overruns,
            status_events=status_events,
            clipped_frames=clip.count,
            clipping_verified=clip.verified,
            latency_s=latency_s,
        )
        return CaptureResult(block=block, stats=stream_stats)

    def play(
        self,
        device_index: int,
        block: PcmBlock,
        *,
        timeout: float | None = None,
        blocksize: int = 0,
    ) -> StreamStats:
        _require_sounddevice()
        fmt = block.format
        extra = self._extra_settings(True)
        try:
            sd.check_output_settings(device=device_index, samplerate=fmt.sample_rate,
                                     channels=fmt.channels, dtype=fmt.dtype,
                                     extra_settings=extra)
        except Exception as exc:
            raise AudioIOError(f"output format not supported: {exc}") from exc
        payload = block.raw
        total = len(payload)
        align = fmt.block_align
        state = {"pos": 0, "underruns": 0, "status_events": 0}
        lock = threading.Lock()
        done = threading.Event()

        def callback(outdata, frames, time_info, status):
            if status:
                with lock:
                    state["status_events"] += 1
                    if getattr(status, "output_underflow", False):
                        state["underruns"] += 1
            need = frames * align
            with lock:
                pos = state["pos"]
                chunk = payload[pos:pos + need]
                state["pos"] = pos + len(chunk)
                finished = state["pos"] >= total
            if len(chunk) < need:
                chunk = chunk + bytes(need - len(chunk))
            try:
                outdata[:] = chunk
            except Exception:
                np.frombuffer(outdata, dtype=np.uint8)[:] = np.frombuffer(chunk, dtype=np.uint8)
            if finished:
                done.set()
                raise sd.CallbackStop

        stream = None
        latency_s = None
        started = time.monotonic()
        try:
            stream = sd.RawOutputStream(
                device=device_index,
                samplerate=fmt.sample_rate,
                channels=fmt.channels,
                dtype=fmt.dtype,
                blocksize=int(blocksize),
                latency="low",
                extra_settings=extra,
                callback=callback,
            )
            stream.start()
            latency_s = _latency_value(stream.latency)
            wait = timeout if timeout is not None else block.frames / float(fmt.sample_rate) + 2.0
            if not done.wait(wait):
                raise AudioIOError("output timeout")
        except AudioIOError:
            raise
        except Exception as exc:
            raise AudioIOError(f"playback failed: {exc}") from exc
        finally:
            if stream is not None:
                try:
                    stream.stop()
                    stream.close()
                except Exception:
                    pass
        elapsed = time.monotonic() - started
        with lock:
            underruns = state["underruns"]
            status_events = state["status_events"]
        clip = clipping_report(block.codes(), fmt)
        return StreamStats(
            direction=Direction.OUTPUT,
            frames=block.frames,
            elapsed_s=elapsed,
            sample_rate=fmt.sample_rate,
            channels=fmt.channels,
            container_bits=fmt.container_bits,
            valid_bits=fmt.valid_bits,
            underruns=underruns,
            status_events=status_events,
            clipped_frames=clip.count,
            clipping_verified=clip.verified,
            latency_s=latency_s,
        )
