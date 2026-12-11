import numpy as np

from audio_lab.dsp.psd import psd_periodogram
from audio_lab.dsp.windows import window_array
from audio_lab.signals.generate import sine


def test_rectangular_psd_parseval_exact():
    x = np.random.default_rng(1).standard_normal(65536)
    psd = psd_periodogram(x, 48000.0, window="rect")
    assert abs(psd.total_power() - float(np.mean(x * x))) < 1e-12


def test_windowed_psd_parseval_formula():
    x = np.random.default_rng(2).standard_normal(16384)
    fs = 48000.0
    w = window_array("bh7", x.size)
    psd = psd_periodogram(x, fs, window="bh7")
    expected = float(np.mean((x * w) ** 2) / np.mean(w * w))
    assert abs(psd.total_power() - expected) < 1e-12


def test_sine_band_power_and_dc_exclusion():
    fs, n = 48000.0, 48000
    a = 0.5
    f = 1000.0
    x = 0.3 + sine(n, fs, f, a)
    psd = psd_periodogram(x, fs, window="rect")
    df = psd.df
    power = psd.band_power(f - 2 * df, f + 2 * df, include_dc=False)
    assert abs(power - a * a / 2.0) < 1e-9
    dc_power = psd.band_power(0.0, df, include_dc=True)
    assert abs(dc_power - 0.3 * 0.3) < 1e-9
    assert psd.band_power(0.0, df, include_dc=False) < 1e-30


def test_white_noise_psd_is_flat_in_band():
    fs, n = 48000.0, 131072
    x = np.random.default_rng(5).standard_normal(n)
    psd = psd_periodogram(x, fs, window="rect")
    full = psd.total_power()
    band = psd.band_power(20.0, 20000.0, include_dc=False)
    expected_fraction = (20000.0 - 20.0) / (fs / 2.0)
    assert abs(band / full - expected_fraction) < 0.01
    assert np.all(psd.psd >= 0.0)


def test_psd_bin_value_is_power_density():
    fs, n, k = 48000.0, 32768, 50
    f = k * fs / n
    x = sine(n, fs, f, 0.25)
    psd = psd_periodogram(x, fs, window="rect")
    assert abs(psd.psd[k] * psd.df - 0.25 ** 2 / 2.0) < 1e-9
