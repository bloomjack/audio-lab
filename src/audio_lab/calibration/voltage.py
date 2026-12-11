"""Voltage calibration for ADC captures.

The project's normalized full scale is a sine with peak amplitude 1.0.  A
calibration therefore needs one explicit physical anchor: the RMS voltage of a
full-scale sine at the ADC input.  For a range specified as a peak voltage,
use :meth:`VoltageCalibration.from_full_scale_peak_volts`; do not silently
assume whether a datasheet's "4.5 V" is RMS or peak.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class VoltageCalibration:
    full_scale_sine_rms_volts: float
    name: str = ""
    source: str = ""

    def __post_init__(self) -> None:
        if not math.isfinite(float(self.full_scale_sine_rms_volts)) or self.full_scale_sine_rms_volts <= 0:
            raise ValueError("full_scale_sine_rms_volts must be positive and finite")

    @classmethod
    def from_full_scale_peak_volts(
        cls,
        peak_volts: float,
        *,
        name: str = "",
        source: str = "",
    ) -> "VoltageCalibration":
        if float(peak_volts) <= 0.0:
            raise ValueError("peak_volts must be positive")
        return cls(
            full_scale_sine_rms_volts=float(peak_volts) / math.sqrt(2.0),
            name=name,
            source=source,
        )

    @property
    def full_scale_sine_peak_volts(self) -> float:
        return self.full_scale_sine_rms_volts * math.sqrt(2.0)

    def rms_volts_from_dbfs_rms(self, dbfs_rms: float | np.ndarray) -> float | np.ndarray:
        value = np.asarray(dbfs_rms, dtype=np.float64)
        result = self.full_scale_sine_rms_volts * np.power(10.0, value / 20.0)
        return float(result) if result.ndim == 0 else result

    def peak_volts_from_dbfs_peak(self, dbfs_peak: float | np.ndarray) -> float | np.ndarray:
        value = np.asarray(dbfs_peak, dtype=np.float64)
        result = self.full_scale_sine_peak_volts * np.power(10.0, value / 20.0)
        return float(result) if result.ndim == 0 else result

    def dbfs_rms_from_rms_volts(self, rms_volts: float | np.ndarray) -> float | np.ndarray:
        value = np.asarray(rms_volts, dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            result = 20.0 * np.log10(value / self.full_scale_sine_rms_volts)
        return float(result) if result.ndim == 0 else result

    def dbfs_peak_from_peak_volts(self, peak_volts: float | np.ndarray) -> float | np.ndarray:
        value = np.asarray(peak_volts, dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            result = 20.0 * np.log10(value / self.full_scale_sine_peak_volts)
        return float(result) if result.ndim == 0 else result

    def as_dict(self) -> dict[str, float | str]:
        return {
            "name": self.name,
            "source": self.source,
            "full_scale_sine_rms_volts": self.full_scale_sine_rms_volts,
            "full_scale_sine_peak_volts": self.full_scale_sine_peak_volts,
        }
