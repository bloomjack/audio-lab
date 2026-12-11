import numpy as np
import pytest

from audio_lab.dsp.weighting import a_weighting_db, apply_a_weighting_power
from audio_lab.measurements.crosstalk import measure_crosstalk, measure_crosstalk_channels
from audio_lab.measurements.filters import summarize_frequency_response
from audio_lab.measurements.harmonics import measure_harmonics
from audio_lab.measurements.imd import measure_imd_ccif, measure_imd_smpte
from audio_lab.measurements.noise import measure_noise
from audio_lab.measurements.spurs import measure_sfdr
from audio_lab.signals.generate import multitone, sine, white_noise

FS = 48000.0
N = 65536
F0 = 1365 * FS / N  # bin-centred ~999.756 Hz


def test_sfdr_finds_the_strongest_non_harmonic_spur():
    fundamental = 0.5
    spur_amp = fundamental * 10 ** (-80.0 / 20.0)
    x = sine(N, FS, F0, fundamental) + sine(N, FS, 5000.0, spur_amp)
    m = measure_sfdr(x, FS, F0, n_harmonics=4, exclude_harmonics=True)
    assert 78.0 < m.sfdr_db < 82.0
    assert m.worst_spur is not None
    assert abs(m.worst_spur.frequency - 5000.0) < 1.0


def test_sfdr_can_include_harmonics():
    fundamental = 0.5
    h2 = fundamental * 10 ** (-70.0 / 20.0)
    spur = fundamental * 10 ** (-85.0 / 20.0)
    x = sine(N, FS, F0, fundamental) + sine(N, FS, 2 * F0, h2) + sine(N, FS, 5000.0, spur)
    excluded = measure_sfdr(x, FS, F0, n_harmonics=2, exclude_harmonics=True)
    included = measure_sfdr(x, FS, F0, n_harmonics=2, exclude_harmonics=False)
    assert excluded.sfdr_db > 80.0
    assert 68.0 < included.sfdr_db < 72.0


def test_ccif_imd_product_amplitude_and_ratio():
    product_amp = 1e-3
    x = multitone(
        N,
        FS,
        np.array([19000.0, 20000.0, 18000.0]),
        np.array([0.1, 0.1, product_amp]),
    )
    m = measure_imd_ccif(x, FS)
    assert m.product_frequencies == (18000.0, 21000.0)
    assert abs(m.product_amplitudes[0] - product_amp) < 2e-6
    tone_power = 2 * (0.1**2 / 2.0)
    expected_db = 10.0 * np.log10((product_amp**2 / 2.0) / tone_power)
    assert abs(m.imd_db - expected_db) < 0.05
    assert m.imd_percent > 0.0


def test_smpte_sidebands_are_measured():
    sideband = 2e-3
    x = multitone(
        N,
        FS,
        np.array([60.0, 7000.0, 6940.0]),
        np.array([0.4, 0.1, sideband]),
    )
    m = measure_imd_smpte(x, FS)
    assert 6940.0 in m.product_frequencies
    idx = m.product_frequencies.index(6940.0)
    assert abs(m.product_amplitudes[idx] - sideband) < 5e-6


def test_crosstalk_is_negative_for_separation():
    driven = sine(N, FS, 1000.0, 0.5)
    leak = sine(N, FS, 1000.0, 5e-4)
    m = measure_crosstalk(driven, leak, FS, 1000.0)
    assert abs(m.crosstalk_db - (-60.0)) < 0.05
    stereo = np.column_stack([driven, leak])
    m2 = measure_crosstalk_channels(stereo, FS, 1000.0, driven_channel=0)
    assert abs(m2.crosstalk_db - m.crosstalk_db) < 1e-12


def test_notch_harmonics_snr_matches_known_noise():
    noise_rms = 1e-4
    x = sine(N, FS, F0, 0.5) + white_noise(N, noise_rms, seed=11)
    m = measure_harmonics(
        x,
        FS,
        f0=F0,
        n_harmonics=4,
        method="notch",
        band=(20.0, 20000.0),
        notch_hz=250.0,
    )
    expected_snr = 20.0 * np.log10((0.5 / np.sqrt(2.0)) / noise_rms)
    assert abs(m.snr_db - expected_snr) < 1.5
    assert m.method == "notch"
    assert m.thd_n_db < 0.0


def test_noise_band_rms_and_a_weighting():
    rms_target = 0.01
    x = white_noise(N, rms_target, seed=7)
    m = measure_noise(x, FS, band=(20.0, 20000.0), a_weighted=True)
    expected = rms_target * np.sqrt((20000.0 - 20.0) / (FS / 2.0))
    assert abs(m.rms / expected - 1.0) < 0.02
    assert m.a_weighted_rms is not None
    assert m.a_weighted_rms < m.rms
    assert np.isfinite(m.psd_median_dbfs_per_hz)


def test_a_weighting_reference_and_power_application():
    assert abs(float(a_weighting_db(1000.0))) < 0.01
    assert float(a_weighting_db(0.0)) == float("-inf")
    psd = np.ones(4, dtype=np.float64)
    freqs = np.array([0.0, 100.0, 1000.0, 10000.0])
    weighted = apply_a_weighting_power(psd, freqs)
    assert weighted[0] == 0.0
    assert weighted[2] > weighted[0]
    assert weighted[3] < weighted[2]


def test_frequency_response_summary():
    freqs = np.array([10.0, 20.0, 100.0, 1000.0, 10000.0, 20000.0, 22000.0, 24000.0])
    levels = np.array([-3.0, 0.0, 0.0, 0.0, 0.0, -3.0, -30.0, -80.0])
    s = summarize_frequency_response(
        freqs,
        levels,
        passband=(20.0, 20000.0),
        stopband=(22000.0, 24000.0),
    )
    assert abs(s.passband_ripple_db - 3.0) < 1e-12
    assert s.minus3db_low is not None and abs(s.minus3db_low - 10.0) < 1e-9
    assert s.minus3db_high is not None and abs(s.minus3db_high - 20000.0) < 1e-9
    assert s.stopband_attenuation_db is not None
    assert abs(s.stopband_attenuation_db - 30.0) < 1e-12


def test_invalid_bands_are_rejected():
    x = white_noise(1024, 0.01, seed=1)
    with pytest.raises(ValueError):
        measure_noise(x, FS, band=(20000.0, 20.0))
    with pytest.raises(ValueError):
        measure_sfdr(sine(1024, FS, 1000.0), FS, 1000.0, band=(20.0, 30000.0))
