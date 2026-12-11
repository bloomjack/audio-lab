import numpy as np
import scipy.signal

from audio_lab.dsp.fit import fit_harmonics, fit_sine
from audio_lab.signals.generate import sine, time_axis, white_noise


def test_known_sine_fit_amplitude_phase_offset():
    fs, n, f = 96000.0, 16384, 1234.5
    x = sine(n, fs, f, 0.123, -0.4, 0.05)
    fit = fit_sine(x, fs, f0=f)
    assert abs(fit.amplitude - 0.123) < 1e-12
    assert abs(np.angle(np.exp(1j * (fit.phase + 0.4)))) < 1e-12
    assert abs(fit.offset - 0.05) < 1e-12
    assert fit.residual_rms < 1e-12


def test_noisy_sine_fit_is_close():
    fs, n, f = 48000.0, 65536, 997.0
    x = sine(n, fs, f, 0.1, 0.3) + white_noise(n, 0.001, seed=9)
    fit = fit_sine(x, fs, f0=f)
    assert abs(20 * np.log10(fit.amplitude / 0.1)) < 0.001
    assert abs(fit.frequency - f) < 1e-12


def test_harmonic_fit_recovers_components_and_noise():
    fs, n = 48000.0, 65536
    f0 = 1365 * fs / n
    t = time_axis(n, fs)
    x = (0.5 * np.sin(2 * np.pi * f0 * t)
         + 0.5e-3 * np.sin(2 * np.pi * 2 * f0 * t + 0.2)
         + 0.1e-3 * np.sin(2 * np.pi * 3 * f0 * t - 0.4)
         + 1e-4 * np.sin(2 * np.pi * 5 * f0 * t))
    fit = fit_harmonics(x, fs, f0, 4)
    expected = np.array([0.5, 0.5e-3, 0.1e-3, 0.0])
    assert np.allclose(fit.amplitudes, expected, rtol=0, atol=1e-9)
    assert fit.residual_rms < 2e-4


def test_linear_frequency_drift_is_visible_in_phase():
    fs, n = 48000.0, 48000
    f0, f1 = 1000.0, 1010.0
    t = time_axis(n, fs)
    x = scipy.signal.chirp(t, f0=f0, f1=f1, t1=t[-1], method="linear")
    analytic = scipy.signal.hilbert(x)
    phase = np.unwrap(np.angle(analytic))
    inst = np.diff(phase) * fs / (2 * np.pi)
    trim = slice(n // 10, -n // 10)
    slope, intercept = np.polyfit(t[trim][:-1], inst[trim], 1)
    expected_slope = (f1 - f0) / (t[-1] - t[0])
    assert abs(slope - expected_slope) / expected_slope < 0.01
    assert abs(intercept - f0) < 2.0
