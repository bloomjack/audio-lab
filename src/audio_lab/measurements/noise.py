"""Noise floor, integrated band noise and A-weighted noise."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.psd import PowerSpectralDensity, psd_periodogram
from audio_lab.dsp.weighting import apply_a_weighting_power
from audio_lab.units import psd_dbfs_per_hz


@dataclass(frozen=True)
class NoiseMeasurement:
    band: tuple[float, float]
    rms: float
    dbfs_rms: float
    psd_median_dbfs_per_hz: float
    peak_frequency: float
    peak_psd_dbfs_per_hz: float
    a_weighted_rms: float | None
    a_weighted_dbfs_rms: float | None
    method: str = "psd"

    def as_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "band": list(self.band),
            "rms": self.rms,
            "dbfs_rms": self.dbfs_rms,
            "psd_median_dbfs_per_hz": self.psd_median_dbfs_per_hz,
            "peak_frequency": self.peak_frequency,
            "peak_psd_dbfs_per_hz": self.peak_psd_dbfs_per_hz,
            "a_weighted_rms": self.a_weighted_rms,
            "a_weighted_dbfs_rms": self.a_weighted_dbfs_rms,
        }


def _band_power_from_psd(
    psd: PowerSpectralDensity,
    band: tuple[float, float],
) -> float:
    f_lo, f_hi = float(band[0]), float(band[1])
    if not (0.0 <= f_lo < f_hi <= psd.fs / 2.0 + 1e-12):
        raise ValueError("band must satisfy 0 <= f1 < f2 <= fs/2")
    mask = (psd.freqs >= f_lo) & (psd.freqs <= f_hi)
    if psd.freqs.size and psd.freqs[0] == 0.0:
        mask[0] = False
    return float(np.sum(psd.psd[mask]) * psd.df)


def _rms_from_power(power: float) -> float:
    return float(np.sqrt(max(power, 0.0)))


def _dbfs_rms(rms_value: float) -> float:
    if rms_value <= 0.0:
        return float("-inf")
    return float(20.0 * np.log10(rms_value * np.sqrt(2.0)))


def measure_noise(
    x: np.ndarray,
    fs: float,
    *,
    band: tuple[float, float] = (20.0, 20000.0),
    window: str = "blackmanharris7",
    a_weighted: bool = False,
) -> NoiseMeasurement:
    """Measure integrated RMS noise and median PSD in *band*.

    The PSD is one-sided and in unit^2/Hz.  The RMS is the square root of the
    integrated PSD, not a sum of FFT-bin amplitudes.  A-weighting is applied as
    a power-domain spectral weight and is reported separately.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 8:
        raise ValueError("x must be a 1-D signal with at least 8 samples")
    fs = float(fs)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    f_lo, f_hi = float(band[0]), float(band[1])
    if not (0.0 <= f_lo < f_hi <= fs / 2.0 + 1e-12):
        raise ValueError("band must satisfy 0 <= f1 < f2 <= fs/2")

    psd = psd_periodogram(data, fs, window=window, detrend=False)
    mask = (psd.freqs >= f_lo) & (psd.freqs <= f_hi)
    if psd.freqs.size and psd.freqs[0] == 0.0:
        mask[0] = False
    if not np.any(mask):
        raise ValueError("analysis band contains no PSD bins")

    power = _band_power_from_psd(psd, (f_lo, f_hi))
    rms_value = _rms_from_power(power)
    psd_db = np.asarray(psd_dbfs_per_hz(psd.psd[mask]), dtype=np.float64)
    peak_index = int(np.argmax(psd.psd[mask]))
    peak_freqs = psd.freqs[mask]

    a_rms: float | None = None
    a_dbfs: float | None = None
    if a_weighted:
        weighted = apply_a_weighting_power(psd.psd, psd.freqs)
        a_power = float(np.sum(weighted[mask]) * psd.df)
        a_rms = _rms_from_power(a_power)
        a_dbfs = _dbfs_rms(a_rms)

    return NoiseMeasurement(
        band=(f_lo, f_hi),
        rms=rms_value,
        dbfs_rms=_dbfs_rms(rms_value),
        psd_median_dbfs_per_hz=float(np.median(psd_db)),
        peak_frequency=float(peak_freqs[peak_index]),
        peak_psd_dbfs_per_hz=float(np.max(psd_db)),
        a_weighted_rms=a_rms,
        a_weighted_dbfs_rms=a_dbfs,
        method=f"psd-{window}",
    )
