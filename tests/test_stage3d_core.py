import numpy as np

from audio_lab.calibration.voltage import VoltageCalibration
from audio_lab.measurements import (
    measure_harmonics,
    estimate_enob,
    measure_band_power,
    measure_cumulative_bands,
    measure_dnr,
    measure_level,
    measure_linearity,
    measure_multitone,
)
from audio_lab.signals.generate import multitone, sine, white_noise


def test_level_measurement_dc_rms_peak_and_calibration():
    fs, n = 48000.0, 48000
    x = sine(n, fs, 1000.0, 0.5, offset=0.1)
    m = measure_level(x, fs, calibration=VoltageCalibration(1.0))
    assert abs(m.dc - 0.1) < 1e-12
    assert abs(m.rms - np.sqrt(0.5**2 / 2.0 + 0.1**2)) < 1e-12
    assert abs(m.peak - 0.6) < 1e-12
    assert m.clipped_samples == 0
    assert m.rms_volts is not None
    assert abs(m.rms_volts - m.rms * np.sqrt(2.0)) < 1e-12


def test_harmonics_h2_to_h20_grid():
    fs, n = 48000.0, 65536
    x = sine(n, fs, 1000.0, 0.5)
    m = measure_harmonics(x, fs, 1000.0, n_harmonics=20, method="fit")
    assert len(m.harmonic_amplitudes) == 19
    assert len(m.harmonic_dbc) == 19


def test_band_power_and_cumulative_bands():
    fs, n = 48000.0, 131072
    x = white_noise(n, 0.01, seed=5)
    band = measure_band_power(x, fs, (20.0, 20000.0), a_weighted=True)
    expected = 0.01 * np.sqrt((20000.0 - 20.0) / (fs / 2.0))
    assert abs(band.rms / expected - 1.0) < 0.02
    assert band.a_weighted_rms is not None and band.a_weighted_rms < band.rms
    bands = measure_cumulative_bands(x, fs, (20.0, 1000.0, 10000.0, 20000.0), a_weighted=False)
    assert len(bands) == 3
    assert bands[0].rms < bands[1].rms < bands[2].rms


def test_dnr_linearity_and_enob():
    fs, n = 48000.0, 65536
    tone = sine(n, fs, 1000.0, 0.01)
    x = tone + white_noise(n, 1e-6, seed=4)
    dnr = measure_dnr(x, fs, 1000.0, notch_hz=250.0)
    assert dnr.dnr_db > 80.0
    assert dnr.noise_dbfs_rms < -80.0

    requested = np.array([-60.0, -50.0, -40.0, -30.0, -20.0])
    measured = requested - 1.25
    linearity = measure_linearity(requested, measured)
    assert abs(linearity.slope - 1.0) < 1e-12
    assert abs(linearity.gain_db) < 1e-12
    assert linearity.max_abs_error_db < 1e-12
    assert abs(estimate_enob(98.0) - (98.0 - 1.76) / 6.02) < 1e-12


def test_multitone_fit_and_collision_flag():
    fs, n = 48000.0, 65536
    freqs = (1000.0, 2000.0, 5000.0)
    x = multitone(n, fs, np.array(freqs), np.array([0.05, 0.04, 0.03]))
    m = measure_multitone(x, fs, freqs)
    assert len(m.amplitudes) == 3
    assert abs(m.amplitudes[0] - 0.05) < 1e-7
    assert m.residual_rms < 1e-9
    assert m.collisions == ()

    close = (1000.0, 1000.0 + fs / n / 2.0)
    m2 = measure_multitone(np.zeros(n), fs, close)
    assert m2.collisions == ((0, 1),)
