import numpy as np
import pytest

from audio_lab.dsp.fit import fit_sine
from audio_lab.measurements.harmonics import measure_harmonics, measure_harmonics_notch
from audio_lab.signals.generate import sine, white_noise


def test_nonfinite_samples_are_rejected():
    x = sine(4096, 48000.0, 1000.0, 0.5)
    x[10] = np.nan
    with pytest.raises(ValueError, match="finite"):
        fit_sine(x, 48000.0)
    with pytest.raises(ValueError, match="finite"):
        measure_harmonics(x, 48000.0, 1000.0)


def test_zero_signal_is_rejected_by_harmonic_measurement():
    with pytest.raises(ValueError, match="fundamental"):
        measure_harmonics(np.zeros(4096), 48000.0, 1000.0)


def test_odd_fft_size_noncoherent_tone():
    fs, n = 48000.0, 32769
    f = 997.3
    m = measure_harmonics(sine(n, fs, f, 0.25), fs, f, n_harmonics=1, method="fit")
    assert abs(m.fundamental_dbfs_peak - 20.0 * np.log10(0.25)) < 0.01


def test_notch_thdn_is_not_just_thd_plus_snr():
    fs, n = 48000.0, 65536
    x = (
        sine(n, fs, 997.3, 0.25)
        + sine(n, fs, 2 * 997.3, 1e-4)
        + white_noise(n, 1e-5, seed=21)
    )
    m = measure_harmonics_notch(x, fs, 997.3, n_harmonics=4, band=(20.0, 20000.0), notch_hz=200.0)
    combined = 10.0 * np.log10(10.0 ** (m.thd_db / 10.0) + 10.0 ** (-m.snr_db / 10.0))
    # THD+N includes noise inside the harmonic-exclusion bands and H5+;
    # THD(H2..H4)+SNR excludes those components.
    assert m.thd_n_db > combined
    assert m.thd_n_db - combined < 1.0
