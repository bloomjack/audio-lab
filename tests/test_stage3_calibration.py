import numpy as np
import pytest

from audio_lab.calibration.voltage import VoltageCalibration


def test_voltage_calibration_round_trip():
    cal = VoltageCalibration.from_full_scale_peak_volts(4.5, name="Cosmos 4.5 V peak")
    assert abs(cal.full_scale_sine_rms_volts - 4.5 / np.sqrt(2.0)) < 1e-15
    assert abs(cal.full_scale_sine_peak_volts - 4.5) < 1e-15
    assert abs(cal.rms_volts_from_dbfs_rms(0.0) - cal.full_scale_sine_rms_volts) < 1e-15
    assert abs(cal.dbfs_rms_from_rms_volts(cal.full_scale_sine_rms_volts)) < 1e-12
    assert abs(cal.dbfs_peak_from_peak_volts(cal.full_scale_sine_peak_volts)) < 1e-12
    assert abs(cal.peak_volts_from_dbfs_peak(-6.0) - 4.5 * 10 ** (-6.0 / 20.0)) < 1e-15


def test_voltage_calibration_rejects_bad_anchor():
    with pytest.raises(ValueError):
        VoltageCalibration(0.0)
    with pytest.raises(ValueError):
        VoltageCalibration.from_full_scale_peak_volts(-1.0)
