import numpy as np
import pytest

from audio_lab.dsp.fft import rfft_spectrum
from audio_lab.dsp.fit import fit_sine
from audio_lab.signals.generate import sine, time_axis
from audio_lab.units import db_peak, peak_from_dbfs


@pytest.mark.parametrize("fs", [44100.0, 48000.0, 96000.0, 192000.0, 384000.0])
@pytest.mark.parametrize("n", [65536, 131072, 262144, 524288])
def test_coherent_amplitude_across_fs_and_fft_size(fs, n):
    k = 100
    f = k * fs / n
    a = 0.5
    x = sine(n, fs, f, a)
    spectrum = rfft_spectrum(x, fs, window="bh7")
    assert spectrum.bin_at(f) == k
    assert abs(spectrum.amplitude(k) - a) < 1e-9


def test_sine_fft_phase_is_cosine_referenced():
    fs, n, k = 48000.0, 8192, 64
    f = k * fs / n
    phase = 0.37
    x = sine(n, fs, f, 0.25, phase)
    spectrum = rfft_spectrum(x, fs, window="rect")
    expected = np.angle(np.exp(1j * (phase - np.pi / 2.0)))
    assert abs(np.angle(np.exp(1j * (spectrum.phase(k) - expected)))) < 1e-10


def test_dc_and_nyquist_bins_are_not_doubled():
    fs, n = 48000.0, 1024
    x = 0.3 + 0.2 * np.cos(np.pi * np.arange(n))
    spectrum = rfft_spectrum(x, fs, window="rect")
    assert abs(spectrum.amplitude(0) - 0.3) < 1e-12
    assert abs(spectrum.amplitude(spectrum.bins.size - 1) - 0.2) < 1e-12


@pytest.mark.parametrize("level_dbfs", [-1.0, -6.0, -20.0, -40.0, -60.0, -80.0,
                                        -100.0, -120.0, -130.0, -140.0])
def test_fit_recovers_levels_to_minus_140_dbfs(level_dbfs):
    fs, n, f = 48000.0, 65536, 997.0
    a = peak_from_dbfs(level_dbfs)
    x = sine(n, fs, f, a)
    fit = fit_sine(x, fs, f0=f)
    error = float(db_peak(fit.amplitude)) - float(level_dbfs)
    assert abs(error) < 0.01


def test_noncoherent_tone_fit():
    fs, n = 48000.0, 65536
    k = 1234
    f = (k + 0.37) * fs / n
    x = sine(n, fs, f, 0.25, 0.2)
    fit = fit_sine(x, fs)
    assert abs(20 * np.log10(fit.amplitude / 0.25)) < 0.01
    assert abs(fit.frequency - f) < 0.01
    assert abs(np.angle(np.exp(1j * (fit.phase - 0.2)))) < 1e-4


def test_unknown_frequency_search_uses_fft_peak():
    fs, n, f = 44100.0, 32768, 1003.4
    x = sine(n, fs, f, 0.1)
    fit = fit_sine(x, fs)
    assert abs(fit.frequency - f) < 0.01


def test_time_axis_phase_reference():
    fs = 192000.0
    t = time_axis(16, fs)
    x = sine(16, fs, 1000.0, 1.0, np.pi / 2)
    assert np.allclose(x, np.cos(2 * np.pi * 1000.0 * t), atol=1e-15)
