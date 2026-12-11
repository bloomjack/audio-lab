"""Broadband level, DC, peak and crest-factor measurement."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.calibration.voltage import VoltageCalibration
from audio_lab.dsp.power import clipping_count, crest_factor_db, dc, peak, rms
from audio_lab.units import db_peak, db_rms


@dataclass(frozen=True)
class LevelMeasurement:
    fs: float
    samples: int
    rms: float
    rms_dbfs: float
    peak: float
    peak_dbfs: float
    peak_to_peak: float
    crest_db: float
    dc: float
    dc_dbfs: float
    clipped_samples: int
    rms_volts: float | None = None

    def as_dict(self) -> dict[str, float | int | None]:
        return {
            "fs": self.fs,
            "samples": self.samples,
            "rms": self.rms,
            "rms_dbfs": self.rms_dbfs,
            "peak": self.peak,
            "peak_dbfs": self.peak_dbfs,
            "peak_to_peak": self.peak_to_peak,
            "crest_db": self.crest_db,
            "dc": self.dc,
            "dc_dbfs": self.dc_dbfs,
            "clipped_samples": self.clipped_samples,
            "rms_volts": self.rms_volts,
        }


def measure_level(
    x: np.ndarray,
    fs: float,
    *,
    calibration: VoltageCalibration | None = None,
    clip_limit: float = 1.0,
) -> LevelMeasurement:
    """Measure RMS, peak, peak-to-peak, crest factor and DC.

    ``rms_dbfs`` uses the project convention that a full-scale sine is 0 dBFS.
    ``dc_dbfs`` is the DC magnitude relative to full-scale peak.  Absolute volts
    are reported only when a calibration anchor is supplied.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size == 0:
        raise ValueError("x must be a non-empty 1-D signal")
    if not np.all(np.isfinite(data)):
        raise ValueError("x must contain only finite samples")
    fs = float(fs)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    rms_value = rms(data)
    peak_value = peak(data)
    dc_value = dc(data)
    calibration = calibration
    return LevelMeasurement(
        fs=fs,
        samples=int(data.size),
        rms=rms_value,
        rms_dbfs=float(db_rms(rms_value)),
        peak=peak_value,
        peak_dbfs=float(db_peak(peak_value)),
        peak_to_peak=float(np.max(data) - np.min(data)),
        crest_db=float(crest_factor_db(data)),
        dc=dc_value,
        dc_dbfs=float(db_peak(abs(dc_value))) if dc_value != 0.0 else float("-inf"),
        clipped_samples=clipping_count(data, clip_limit),
        rms_volts=None if calibration is None else float(calibration.rms_volts_from_dbfs_rms(float(db_rms(rms_value)))),
    )
