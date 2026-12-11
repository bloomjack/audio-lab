import math

import numpy as np

from audio_lab import units


def test_db_peak_roundtrip():
    peak = units.peak_from_dbfs(-6.0)
    assert units.db_peak(peak) == np.float64(-6.0) or abs(float(units.db_peak(peak)) + 6.0) < 1e-12


def test_db_rms_roundtrip():
    rms = units.rms_from_dbfs(-6.0)
    assert abs(float(units.db_rms(rms)) + 6.0) < 1e-12


def test_full_scale_sine_is_zero_dbfs():
    assert abs(units.FULL_SCALE_SINE_RMS - 1.0 / math.sqrt(2.0)) < 1e-15
    assert abs(float(units.db_rms(units.FULL_SCALE_SINE_RMS))) < 1e-12


def test_dbc_is_power_ratio_in_db():
    assert abs(float(units.dbc(-100.0, -1.0)) - (-99.0)) < 1e-12


def test_dbv_and_psd_conversions():
    assert abs(float(units.dbv(1.0))) < 1e-12
    assert abs(float(units.psd_dbfs_per_hz(units.FULL_SCALE_SINE_POWER))) < 1e-12
    value = units.psd_from_dbfs_per_hz(-120.0)
    assert abs(float(units.psd_dbfs_per_hz(value)) + 120.0) < 1e-12


def test_zero_maps_to_minus_infinity():
    assert float(units.db_peak(0.0)) == float("-inf")
    assert float(units.db_power(0.0)) == float("-inf")
