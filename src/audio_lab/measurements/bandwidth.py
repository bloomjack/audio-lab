"""Arbitrary-band and cumulative PSD power measurements."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.psd import psd_periodogram
from audio_lab.dsp.weighting import apply_a_weighting_power
from audio_lab.units import db_rms


@dataclass(frozen=True)
class BandPower:
    band: tuple[float, float]
    rms: float
    dbfs_rms: float
    power: float
    a_weighted_rms: float | None
    a_weighted_dbfs_rms: float | None
    total_fraction: float
    method: str = "psd-bh7"

    def as_dict(self) -> dict[str, object]:
        return {
            "band": list(self.band),
            "rms": self.rms,
            "dbfs_rms": self.dbfs_rms,
            "power": self.power,
            "a_weighted_rms": self.a_weighted_rms,
            "a_weighted_dbfs_rms": self.a_weighted_dbfs_rms,
            "total_fraction": self.total_fraction,
            "method": self.method,
        }


def _validate_band(band: tuple[float, float], fs: float) -> tuple[float, float]:
    lo, hi = float(band[0]), float(band[1])
    if not (0.0 <= lo < hi <= fs / 2.0 + 1e-12):
        raise ValueError("band must satisfy 0 <= f1 < f2 <= fs/2")
    return lo, hi


def measure_band_power(
    x: np.ndarray,
    fs: float,
    band: tuple[float, float],
    *,
    a_weighted: bool = True,
    window: str = "blackmanharris7",
) -> BandPower:
    """Integrate PSD power in an arbitrary band.

    ``total_fraction`` is relative to the total non-DC one-sided power up to
    Nyquist; it is not a THD or SNR metric.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 8:
        raise ValueError("x must be a 1-D signal with at least 8 samples")
    fs = float(fs)
    lo, hi = _validate_band(band, fs)
    psd = psd_periodogram(data, fs, window=window, detrend=False)
    mask = (psd.freqs >= lo) & (psd.freqs <= hi)
    if psd.freqs.size and psd.freqs[0] == 0.0:
        mask[0] = False
    if not np.any(mask):
        raise ValueError("band contains no PSD bins")
    power = float(np.sum(psd.psd[mask]) * psd.df)
    total_mask = np.ones(psd.freqs.size, dtype=bool)
    if psd.freqs.size and psd.freqs[0] == 0.0:
        total_mask[0] = False
    total_power = float(np.sum(psd.psd[total_mask]) * psd.df)
    a_rms: float | None = None
    a_dbfs: float | None = None
    if a_weighted:
        weighted = apply_a_weighting_power(psd.psd, psd.freqs)
        a_power = float(np.sum(weighted[mask]) * psd.df)
        a_rms = float(np.sqrt(max(a_power, 0.0)))
        a_dbfs = float(db_rms(a_rms)) if a_rms > 0.0 else float("-inf")
    rms_value = float(np.sqrt(max(power, 0.0)))
    return BandPower(
        band=(lo, hi),
        rms=rms_value,
        dbfs_rms=float(db_rms(rms_value)) if rms_value > 0.0 else float("-inf"),
        power=power,
        a_weighted_rms=a_rms,
        a_weighted_dbfs_rms=a_dbfs,
        total_fraction=float(power / total_power) if total_power > 0.0 else 0.0,
        method=f"psd-{window}",
    )


def measure_cumulative_bands(
    x: np.ndarray,
    fs: float,
    edges: tuple[float, ...] | list[float],
    *,
    a_weighted: bool = True,
) -> tuple[BandPower, ...]:
    """Measure contiguous bands from sorted *edges* (at least two)."""
    values = tuple(float(v) for v in edges)
    if len(values) < 2 or any(b <= a for a, b in zip(values, values[1:])):
        raise ValueError("edges must be strictly increasing with at least two entries")
    return tuple(
        measure_band_power(x, fs, (a, b), a_weighted=a_weighted)
        for a, b in zip(values, values[1:])
    )
