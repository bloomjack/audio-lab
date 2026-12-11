"""Frequency weightings used by noise and dynamic-range measurements.

The A-weighting curve is the analytic IEC 61672-1 magnitude response.  It is
applied as a power weighting to a one-sided PSD; this is a spectral weighting,
not an IIR filter, and the method is recorded by callers.
"""

from __future__ import annotations

import numpy as np


def a_weighting_db(frequency: np.ndarray | float) -> np.ndarray | float:
    """A-weighting gain in dB at *frequency* (Hz).

    The expression is the standard IEC 61672-1 A-weighting transfer function
    normalised to 0 dB at 1 kHz.  Values below 0 Hz are rejected.
    """
    f = np.asarray(frequency, dtype=np.float64)
    if np.any(f < 0.0) or np.any(~np.isfinite(f)):
        raise ValueError("frequency must be finite and non-negative")
    f2 = f * f
    with np.errstate(divide="ignore", invalid="ignore"):
        numerator = (12194.0**2) * (f2**2)
        denominator = (
            (f2 + 20.6**2)
            * np.sqrt((f2 + 107.7**2) * (f2 + 737.9**2))
            * (f2 + 12194.0**2)
        )
        gain = 20.0 * np.log10(numerator / denominator) + 2.0
    # 0 Hz is a mathematical limit; the response is -inf and the caller
    # normally excludes DC from noise bands.
    gain = np.where(f == 0.0, -np.inf, gain)
    if gain.ndim == 0:
        return float(gain)
    return gain


def apply_a_weighting_power(
    psd: np.ndarray,
    frequencies: np.ndarray,
) -> np.ndarray:
    """Apply A-weighting to a one-sided power spectral density.

    `psd` is in unit^2/Hz and `frequencies` in Hz.  The returned array keeps
    the same units after weighting.
    """
    values = np.asarray(psd, dtype=np.float64)
    freqs = np.asarray(frequencies, dtype=np.float64)
    if values.shape != freqs.shape:
        raise ValueError("psd and frequencies must have the same shape")
    if values.ndim != 1:
        raise ValueError("psd must be one-dimensional")
    gain_db = np.asarray(a_weighting_db(freqs), dtype=np.float64)
    return values * np.power(10.0, gain_db / 10.0)
