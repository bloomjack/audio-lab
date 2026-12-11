import numpy as np
import pytest

from audio_lab.dsp.fit import fit_sine
from audio_lab.signals.generate import (
    multitone,
    reference_signal,
    sine,
    time_axis,
    white_noise,
)
from audio_lab.signals.quantize import quantize, tpdf_dither


def test_sine_matches_formula():
    fs, n, f, a, phase, offset = 48000.0, 4096, 997.0, 0.25, 0.3, 0.1
    x = sine(n, fs, f, a, phase, offset)
    t = time_axis(n, fs)
    expected = a * np.sin(2 * np.pi * f * t + phase) + offset
    assert np.allclose(x, expected, atol=0, rtol=0)


def test_time_axis_and_multitone():
    fs = 48000.0
    t = time_axis(100, fs)
    assert t[0] == 0.0 and abs(t[-1] - 99.0 / fs) < 1e-15
    x = multitone(128, fs, [1000.0, 3000.0], [0.1, 0.02], [0.0, np.pi / 2])
    expected = sine(128, fs, 1000.0, 0.1) + sine(128, fs, 3000.0, 0.02, np.pi / 2)
    assert np.allclose(x, expected, atol=1e-15, rtol=0)


def test_white_noise_is_reproducible_and_exact_rms():
    a = white_noise(100000, 0.1, seed=7)
    b = white_noise(100000, 0.1, seed=7)
    c = white_noise(100000, 0.1, seed=8)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    assert abs(float(np.sqrt(np.mean(a * a))) - 0.1) < 1e-12
    assert abs(float(np.mean(a))) < 1e-12


def test_reference_vector_expected_metrics():
    ref = reference_signal(48000.0, 65536)
    assert ref.f0 > 0 and 4 * ref.f0 < 24000
    assert ref.harmonic_amplitudes.size == 3
    expected_thd = 10 * np.log10(np.sum(10 ** (np.asarray(ref.harmonic_dbc) / 10)))
    assert abs(ref.expected_thd_db - expected_thd) < 1e-12
    expected_thd_n = 10 * np.log10(10 ** (ref.expected_thd_db / 10) + 10 ** (ref.noise_dbc / 10))
    assert abs(ref.expected_thd_n_db - expected_thd_n) < 1e-12
    assert ref.expected_snr_db == 125.0
    assert abs(ref.expected_sinad_db + ref.expected_thd_n_db) < 1e-12


def test_tpdf_mean_and_variance():
    d = tpdf_dither(200000, seed=3)
    assert abs(float(np.mean(d))) < 0.005
    assert abs(float(np.var(d)) - 1.0 / 6.0) < 0.005
    assert float(np.min(d)) >= -1.0 and float(np.max(d)) <= 1.0


def test_quantization_step_range_and_clipping():
    bits = 16
    q = quantize(np.array([0.0, 0.5, -0.5]), bits)
    assert q.step == 2.0 / (1 << bits)
    assert q.clipped == 0
    assert int(q.codes[0]) == 0
    high = quantize(np.array([1.0]), bits)
    assert int(high.codes[0]) == (1 << (bits - 1)) - 1
    over = quantize(np.array([1.2, -1.2]), bits)
    assert over.clipped == 2
    assert int(over.codes[0]) == (1 << (bits - 1)) - 1
    assert int(over.codes[1]) == -(1 << (bits - 1))


def test_quantized_float_roundtrip():
    x = sine(4096, 48000.0, 997.0, 0.5)
    q = quantize(x, 24)
    y = q.to_float()
    assert np.max(np.abs(y - x)) <= q.step / 2 + 1e-15


def test_fit_known_sine_parameters():
    fs, n, f, a, phase, offset = 48000.0, 8192, 997.0, 0.25, 0.7, 0.05
    x = sine(n, fs, f, a, phase, offset)
    fit = fit_sine(x, fs, f0=f)
    assert abs(fit.amplitude - a) < 1e-12
    assert abs(fit.phase - phase) < 1e-12
    assert abs(fit.offset - offset) < 1e-12
    assert abs(fit.frequency - f) < 1e-12


def test_bad_signal_lengths_are_rejected():
    with pytest.raises(ValueError):
        sine(0, 48000, 1000)
    with pytest.raises(ValueError):
        quantize(np.array([]), 24)
