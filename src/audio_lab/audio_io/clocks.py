"""Clock-drift estimation for independent input/output sample clocks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.fit import fit_sine


@dataclass(frozen=True)
class DriftEstimate:
    nominal_fs: float
    measured_fs: float
    drift_ppm: float
    points: int
    span_s: float
    r_squared: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "nominal_fs": self.nominal_fs,
            "measured_fs": self.measured_fs,
            "drift_ppm": self.drift_ppm,
            "points": self.points,
            "span_s": self.span_s,
            "r_squared": self.r_squared,
        }


@dataclass(frozen=True)
class ToneDriftEstimate:
    nominal_fs: float
    nominal_tone_hz: float
    measured_tone_hz: float
    drift_ppm: float
    residual_rms: float
    snr_db: float
    samples: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "nominal_fs": self.nominal_fs,
            "nominal_tone_hz": self.nominal_tone_hz,
            "measured_tone_hz": self.measured_tone_hz,
            "drift_ppm": self.drift_ppm,
            "residual_rms": self.residual_rms,
            "snr_db": self.snr_db,
            "samples": self.samples,
        }


def estimate_tone_drift(x: np.ndarray, fs: float, f0: float) -> ToneDriftEstimate:
    """Estimate combined DAC/ADC clock offset from a captured tone.

    The tone is generated at ``f0`` relative to the DAC clock and observed in
    samples of the ADC clock.  A free frequency fit gives the observed tone;
    its relative offset is the combined clock drift in ppm.  This does not
    separate which device is fast or slow.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 1024:
        raise ValueError("need a one-dimensional capture of at least 1024 samples")
    fit = fit_sine(data, float(fs))
    nominal = float(f0)
    if nominal <= 0.0:
        raise ValueError("f0 must be positive")
    return ToneDriftEstimate(
        nominal_fs=float(fs),
        nominal_tone_hz=nominal,
        measured_tone_hz=float(fit.frequency),
        drift_ppm=float((fit.frequency / nominal - 1.0) * 1e6),
        residual_rms=float(fit.residual_rms),
        snr_db=float(fit.snr_db),
        samples=int(data.size),
    )


class ClockDriftEstimator:
    """Least-squares estimate of frames/time slope.

    Feed cumulative frame counts with monotonic timestamps. The result is the
    observed sample rate; ``drift_ppm = (measured_fs/nominal_fs - 1)*1e6``.
    No resampling is performed; this is a measurement only.
    """

    def __init__(self) -> None:
        self._frames: list[float] = []
        self._times: list[float] = []

    def reset(self) -> None:
        self._frames.clear()
        self._times.clear()

    def add(self, frames: int, t_monotonic: float) -> None:
        frames = float(int(frames))
        t = float(t_monotonic)
        if not np.isfinite(frames) or not np.isfinite(t):
            raise ValueError("frames and time must be finite")
        if self._times and t <= self._times[-1]:
            raise ValueError("timestamps must be strictly increasing")
        self._frames.append(frames)
        self._times.append(t)

    def estimate(self, nominal_fs: float) -> DriftEstimate:
        if len(self._frames) < 2:
            raise ValueError("need at least two points")
        nominal = float(nominal_fs)
        if nominal <= 0:
            raise ValueError("nominal_fs must be positive")
        t = np.asarray(self._times, dtype=np.float64)
        f = np.asarray(self._frames, dtype=np.float64)
        t = t - t[0]
        slope, intercept = np.polyfit(t, f, 1)
        predicted = slope * t + intercept
        residual = f - predicted
        total = np.sum((f - np.mean(f)) ** 2)
        r2 = 1.0 - float(np.sum(residual ** 2) / total) if total > 0 else 1.0
        span = float(t[-1] - t[0])
        return DriftEstimate(
            nominal_fs=nominal,
            measured_fs=float(slope),
            drift_ppm=float((slope / nominal - 1.0) * 1e6),
            points=len(self._frames),
            span_s=span,
            r_squared=r2,
        )
