"""Frequency-response summaries for DAC reconstruction and anti-alias filters."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class FrequencyResponseSummary:
    reference_frequency: float
    reference_level_db: float
    passband: tuple[float, float]
    passband_ripple_db: float
    minus3db_low: float | None
    minus3db_high: float | None
    stopband: tuple[float, float] | None
    stopband_attenuation_db: float | None

    def as_dict(self) -> dict[str, object]:
        return {
            "reference_frequency": self.reference_frequency,
            "reference_level_db": self.reference_level_db,
            "passband": list(self.passband),
            "passband_ripple_db": self.passband_ripple_db,
            "minus3db_low": self.minus3db_low,
            "minus3db_high": self.minus3db_high,
            "stopband": None if self.stopband is None else list(self.stopband),
            "stopband_attenuation_db": self.stopband_attenuation_db,
        }


def _crossing(
    freqs: np.ndarray,
    levels: np.ndarray,
    threshold: float,
    lo: float,
    hi: float,
) -> float | None:
    mask = (freqs >= lo) & (freqs <= hi)
    f = freqs[mask]
    y = levels[mask]
    if f.size < 2:
        return None
    d = y - threshold
    for i in range(f.size - 1):
        if d[i] == 0.0:
            return float(f[i])
        if d[i] * d[i + 1] < 0.0:
            # Linear interpolation between the two measured points.
            return float(f[i] + (f[i + 1] - f[i]) * (-d[i]) / (d[i + 1] - d[i]))
    return None


def summarize_frequency_response(
    frequencies: np.ndarray,
    levels_db: np.ndarray,
    *,
    passband: tuple[float, float] = (20.0, 20000.0),
    stopband: tuple[float, float] | None = None,
    reference_frequency: float = 1000.0,
) -> FrequencyResponseSummary:
    """Summarise a swept sine response.

    ``levels_db`` is the measured fundamental level in dBFS peak (or any
    consistent relative dB).  Only relative shape is used.  The reference point
    is the measured point nearest ``reference_frequency``; the -3 dB points are
    relative to that reference.  Stopband attenuation is the reference level
    minus the highest level inside the stopband.
    """
    f = np.asarray(frequencies, dtype=np.float64)
    y = np.asarray(levels_db, dtype=np.float64)
    if f.ndim != 1 or y.ndim != 1 or f.size != y.size:
        raise ValueError("frequencies and levels_db must be 1-D and equal length")
    if f.size < 3:
        raise ValueError("at least three response points are required")
    if np.any(~np.isfinite(f)) or np.any(np.diff(f) <= 0.0):
        raise ValueError("frequencies must be finite and strictly increasing")
    if np.any(~np.isfinite(y)):
        raise ValueError("levels_db must be finite")
    f_lo, f_hi = float(passband[0]), float(passband[1])
    if not (f[0] <= f_lo < f_hi <= f[-1]):
        raise ValueError("passband must lie inside the measured frequency range")

    ref_idx = int(np.argmin(np.abs(f - float(reference_frequency))))
    ref_level = float(y[ref_idx])
    pass_mask = (f >= f_lo) & (f <= f_hi)
    if not np.any(pass_mask):
        raise ValueError("passband contains no measured points")
    ripple = float(np.max(y[pass_mask]) - np.min(y[pass_mask]))
    threshold = ref_level - 3.0
    low = _crossing(f, y, threshold, f[0], float(reference_frequency))
    high = _crossing(f, y, threshold, float(reference_frequency), f[-1])

    stop_atten: float | None = None
    stop_band: tuple[float, float] | None = None
    if stopband is not None:
        s_lo, s_hi = float(stopband[0]), float(stopband[1])
        if not (f[0] <= s_lo < s_hi <= f[-1]):
            raise ValueError("stopband must lie inside the measured frequency range")
        stop_mask = (f >= s_lo) & (f <= s_hi)
        if not np.any(stop_mask):
            raise ValueError("stopband contains no measured points")
        stop_atten = float(ref_level - np.max(y[stop_mask]))
        stop_band = (s_lo, s_hi)

    return FrequencyResponseSummary(
        reference_frequency=float(f[ref_idx]),
        reference_level_db=ref_level,
        passband=(f_lo, f_hi),
        passband_ripple_db=ripple,
        minus3db_low=low,
        minus3db_high=high,
        stopband=stop_band,
        stopband_attenuation_db=stop_atten,
    )
