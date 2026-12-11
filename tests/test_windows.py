import numpy as np
import pytest
from scipy.signal import windows as sp_windows

from audio_lab.dsp.windows import (
    BH7_COEFFS,
    coherent_gain,
    enbw_bins,
    enbw_hz,
    window_array,
)


def test_standard_windows_match_scipy():
    n = 257
    assert np.array_equal(window_array("hann", n), sp_windows.hann(n, sym=False))
    assert np.array_equal(window_array("hamming", n), sp_windows.hamming(n, sym=False))
    assert np.array_equal(window_array("blackmanharris4", n), sp_windows.blackmanharris(n, sym=False))
    assert np.array_equal(window_array("rect", n), np.ones(n))


def test_bh7_coefficients_are_the_published_set():
    assert BH7_COEFFS.size == 7
    assert np.allclose(np.abs(BH7_COEFFS), [0.27105140069342, 0.43329793923448,
                                            0.21812299954311, 0.06592544638803,
                                            0.01081174209837, 0.00077658482522,
                                            0.00001388721735], rtol=0, atol=0)


def test_bh7_is_symmetric_and_has_unit_peak():
    n = 4097
    w = window_array("bh7", n, sym=True)
    assert np.allclose(w, w[::-1], atol=1e-15)
    assert abs(float(w[n // 2]) - 1.0) < 1e-6
    assert abs(float(w[0])) < 1e-6


def test_window_metrics_follow_the_formulas():
    n = 4096
    w = window_array("bh7", n)
    cg = coherent_gain(w)
    assert abs(cg - float(np.mean(w))) < 1e-15
    expected_enbw = n * np.sum(w * w) / np.sum(w) ** 2
    assert abs(enbw_bins(w) - expected_enbw) < 1e-12
    assert abs(enbw_hz(w, 48000.0) - expected_enbw * 48000.0 / n) < 1e-9


def test_unknown_window_is_rejected():
    with pytest.raises(ValueError):
        window_array("no-such-window", 64)
