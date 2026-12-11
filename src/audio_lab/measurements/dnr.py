"""DNR, low-level linearity and ENOB helpers."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.measurements.harmonics import measure_harmonics_notch


@dataclass(frozen=True)
class DnrMeasurement:
    f0: float
    band: tuple[float, float]
    signal_dbfs_peak: float
    noise_dbfs_rms: float
    dnr_db: float
    notch_hz: float
    method: str = "notch-bh7"

    def as_dict(self) -> dict[str, object]:
        return {
            "f0": self.f0,
            "band": list(self.band),
            "signal_dbfs_peak": self.signal_dbfs_peak,
            "noise_dbfs_rms": self.noise_dbfs_rms,
            "dnr_db": self.dnr_db,
            "notch_hz": self.notch_hz,
            "method": self.method,
        }


def measure_dnr(
    x: np.ndarray,
    fs: float,
    f0: float,
    *,
    band: tuple[float, float] = (20.0, 20000.0),
    notch_hz: float | None = None,
) -> DnrMeasurement:
    """DNR from a low-level tone with AES17-like notch noise.

    ``DNR = -noise_dbfs_rms`` because the project's dBFS RMS reference is a
    full-scale sine.  The tone level is returned explicitly; do not compare
    DNR values taken at different signal levels without recording it.
    """
    m = measure_harmonics_notch(x, fs, f0=f0, n_harmonics=4, band=band, notch_hz=notch_hz)
    noise_dbfs = float(m.fundamental_dbfs_peak - m.snr_db)
    width = float(0.25 * m.f0 if notch_hz is None else notch_hz)
    return DnrMeasurement(
        f0=float(m.f0),
        band=(float(band[0]), float(band[1])),
        signal_dbfs_peak=float(m.fundamental_dbfs_peak),
        noise_dbfs_rms=noise_dbfs,
        dnr_db=float(-noise_dbfs),
        notch_hz=width,
    )


@dataclass(frozen=True)
class LinearityPoint:
    requested_dbfs: float
    measured_dbfs: float
    error_db: float

    def as_dict(self) -> dict[str, float]:
        return {
            "requested_dbfs": self.requested_dbfs,
            "measured_dbfs": self.measured_dbfs,
            "error_db": self.error_db,
        }


@dataclass(frozen=True)
class LinearityMeasurement:
    points: tuple[LinearityPoint, ...]
    slope: float
    intercept_db: float
    gain_db: float
    max_abs_error_db: float
    rms_error_db: float
    r2: float

    def as_dict(self) -> dict[str, object]:
        return {
            "points": [point.as_dict() for point in self.points],
            "slope": self.slope,
            "intercept_db": self.intercept_db,
            "gain_db": self.gain_db,
            "max_abs_error_db": self.max_abs_error_db,
            "rms_error_db": self.rms_error_db,
            "r2": self.r2,
        }


def measure_linearity(
    requested_dbfs: np.ndarray | list[float],
    measured_dbfs: np.ndarray | list[float],
) -> LinearityMeasurement:
    """Fit measured vs requested dBFS and report residual linearity error."""
    requested = np.asarray(requested_dbfs, dtype=np.float64)
    measured = np.asarray(measured_dbfs, dtype=np.float64)
    if requested.ndim != 1 or measured.ndim != 1 or requested.size != measured.size:
        raise ValueError("requested and measured must be 1-D arrays of equal length")
    if requested.size < 2:
        raise ValueError("at least two linearity points are required")
    if not np.all(np.isfinite(requested)) or not np.all(np.isfinite(measured)):
        raise ValueError("linearity points must be finite")
    slope, intercept = np.polyfit(requested, measured, 1)
    predicted = slope * requested + intercept
    error = measured - predicted
    ss_res = float(np.sum(error * error))
    ss_tot = float(np.sum((measured - np.mean(measured)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0.0 else 1.0
    points = tuple(
        LinearityPoint(float(r), float(m), float(e))
        for r, m, e in zip(requested, measured, error)
    )
    return LinearityMeasurement(
        points=points,
        slope=float(slope),
        intercept_db=float(intercept),
        gain_db=float(20.0 * np.log10(slope)) if slope > 0 else float("-inf"),
        max_abs_error_db=float(np.max(np.abs(error))),
        rms_error_db=float(np.sqrt(np.mean(error * error))),
        r2=float(r2),
    )


def estimate_enob(sinad_db: float) -> float:
    """ENOB from SINAD using the conventional sine reference (1.76 dB)."""
    value = float(sinad_db)
    if not np.isfinite(value):
        raise ValueError("sinad_db must be finite")
    return (value - 1.76) / 6.02
