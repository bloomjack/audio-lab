import numpy as np
import pytest

from audio_lab.dsp.fit import fit_sine
from audio_lab.measurements.harmonics import (
    measure_harmonics,
    measure_harmonics_fit,
    measure_harmonics_spectral,
)
from audio_lab.signals.generate import reference_signal, sine
from audio_lab.signals.quantize import quantize


def test_reference_fit_metrics_match_analytic_reference():
    ref = reference_signal(48000.0, 131072)
    m = measure_harmonics_fit(ref.x, ref.fs, ref.f0, n_harmonics=4)
    assert abs(m.thd_db - ref.expected_thd_db) < 0.01
    assert abs(m.thd_n_db - ref.expected_thd_n_db) < 0.02
    assert abs(m.snr_db - ref.expected_snr_db) < 0.05
    assert abs(m.sinad_db - ref.expected_sinad_db) < 0.02
    assert np.allclose(m.harmonic_dbc, ref.harmonic_dbc, atol=0.1, rtol=0)


def test_reference_spectral_metrics_match_fit():
    ref = reference_signal(48000.0, 131072)
    fit = measure_harmonics_fit(ref.x, ref.fs, ref.f0, n_harmonics=4)
    spectral = measure_harmonics_spectral(ref.x, ref.fs, ref.f0, n_harmonics=4)
    assert abs(fit.thd_db - spectral.thd_db) < 0.01
    assert abs(fit.thd_n_db - spectral.thd_n_db) < 0.02
    assert abs(fit.snr_db - spectral.snr_db) < 0.05
    assert abs(fit.sinad_db - spectral.sinad_db) < 0.02


@pytest.mark.parametrize("level_dbfs", [-1.0, -20.0, -40.0, -60.0, -80.0,
                                        -100.0, -120.0, -140.0])
def test_fundamental_level_sweep_to_minus_140(level_dbfs):
    fs, n, f = 48000.0, 32768, 1000.0
    a = 10 ** (level_dbfs / 20.0)
    x = sine(n, fs, f, a)
    m = measure_harmonics_fit(x, fs, f0=f, n_harmonics=1)
    assert abs(m.fundamental_dbfs_peak - level_dbfs) < 0.01


@pytest.mark.parametrize("fs", [44100.0, 48000.0, 96000.0, 192000.0, 384000.0])
def test_reference_thd_across_sample_rates(fs):
    ref = reference_signal(fs, 65536)
    m = measure_harmonics_fit(ref.x, ref.fs, ref.f0, n_harmonics=4)
    assert abs(m.thd_db - ref.expected_thd_db) < 0.02
    assert abs(m.snr_db - ref.expected_snr_db) < 0.05


@pytest.mark.parametrize("n", [65536, 131072, 262144, 524288])
def test_reference_thd_across_fft_sizes(n):
    ref = reference_signal(48000.0, n)
    m = measure_harmonics_fit(ref.x, ref.fs, ref.f0, n_harmonics=4)
    assert abs(m.thd_db - ref.expected_thd_db) < 0.02
    assert abs(m.thd_n_db - ref.expected_thd_n_db) < 0.03


def test_dc_offset_is_separated_from_fundamental():
    fs, n, f = 48000.0, 32768, 997.0
    x = sine(n, fs, f, 0.25, offset=0.2)
    fit = fit_sine(x, fs, f0=f)
    assert abs(fit.offset - 0.2) < 1e-12
    assert abs(fit.amplitude - 0.25) < 1e-12
    m = measure_harmonics_fit(x, fs, f0=f, n_harmonics=1)
    assert abs(m.fundamental_dbfs_peak - 20 * np.log10(0.25)) < 0.01


def test_noncoherent_measurement_fit_path():
    fs, n = 48000.0, 65536
    f = 997.3
    x = sine(n, fs, f, 0.1)
    m = measure_harmonics(x, fs, f, n_harmonics=1, method="fit")
    assert abs(m.fundamental_amplitude - 0.1) < 1e-6
    assert m.method == "fit"


def test_clipping_is_detected_in_quantized_data():
    x = np.ones(1000) * 1.2
    q = quantize(x, 24)
    assert q.clipped > 0
    assert np.max(q.codes) == (1 << 23) - 1
