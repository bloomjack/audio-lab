"""Level and spectral-density conventions.

Definitions used across the project (all DSP in float64):

* Full scale is a sine with peak amplitude ``FULL_SCALE_PEAK = 1.0``.
* ``dBFS_peak = 20*log10(peak / 1.0)``.
* ``dBFS_rms = 20*log10(rms / (1/sqrt(2)))``; a full-scale sine is 0 dBFS.
* ``dBc`` is a power ratio relative to the fundamental: ``10*log10(P/P_fund)``.
  For already-logarithmic levels simply subtract the fundamental level.
* ``dBV = 20*log10(V_rms / 1 V)``.
* One-sided PSD is in unit^2/Hz. ``dBFS/Hz`` uses the full-scale sine power
  ``0.5`` as reference: ``10*log10(PSD / 0.5)``.

These choices are normative for the project and are exercised by tests.  Do not
silently change the reference; add a new explicitly named function instead.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

FULL_SCALE_PEAK = 1.0
FULL_SCALE_SINE_RMS = 1.0 / math.sqrt(2.0)
FULL_SCALE_SINE_POWER = 0.5


def _as_float_array(value: Any) -> np.ndarray:
    return np.asarray(value, dtype=np.float64)


def _safe_log10(value: np.ndarray | float) -> np.ndarray | float:
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.log10(value)


def db_peak(amplitude: Any, reference: float = FULL_SCALE_PEAK) -> Any:
    """20*log10(|amplitude| / reference). Zero maps to -inf."""
    if reference <= 0:
        raise ValueError("reference must be positive")
    return 20.0 * _safe_log10(np.abs(_as_float_array(amplitude)) / reference)


def db_rms(rms_value: Any, reference: float = FULL_SCALE_SINE_RMS) -> Any:
    """20*log10(rms / reference); default reference is a full-scale sine RMS."""
    if reference <= 0:
        raise ValueError("reference must be positive")
    return 20.0 * _safe_log10(_as_float_array(rms_value) / reference)


def peak_from_dbfs(db: Any, reference: float = FULL_SCALE_PEAK) -> Any:
    return reference * np.power(10.0, _as_float_array(db) / 20.0)


def rms_from_dbfs(db: Any, reference: float = FULL_SCALE_SINE_RMS) -> Any:
    return reference * np.power(10.0, _as_float_array(db) / 20.0)


def db_power(ratio: Any) -> Any:
    """10*log10(ratio) for a power ratio; zero maps to -inf."""
    return 10.0 * _safe_log10(_as_float_array(ratio))


def power_from_db(db: Any) -> Any:
    return np.power(10.0, _as_float_array(db) / 10.0)


def amplitude_ratio_db(numerator: Any, denominator: Any) -> Any:
    if np.any(_as_float_array(denominator) <= 0):
        raise ValueError("denominator must be positive")
    return 20.0 * _safe_log10(_as_float_array(numerator) / _as_float_array(denominator))


def dbc(level_db: Any, fundamental_db: float) -> Any:
    """dBc for levels already expressed in dB (e.g. dBFS peak)."""
    return _as_float_array(level_db) - float(fundamental_db)


def dbv(rms_volts: Any, reference_volts: float = 1.0) -> Any:
    if reference_volts <= 0:
        raise ValueError("reference_volts must be positive")
    return 20.0 * _safe_log10(_as_float_array(rms_volts) / reference_volts)


def psd_dbfs_per_hz(psd: Any, reference_power: float = FULL_SCALE_SINE_POWER) -> Any:
    """10*log10(PSD / reference_power), reference = full-scale sine power."""
    if reference_power <= 0:
        raise ValueError("reference_power must be positive")
    return 10.0 * _safe_log10(_as_float_array(psd) / reference_power)


def psd_from_dbfs_per_hz(db: Any, reference_power: float = FULL_SCALE_SINE_POWER) -> Any:
    return reference_power * np.power(10.0, _as_float_array(db) / 10.0)
