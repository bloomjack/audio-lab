import numpy as np
import pytest

from audio_lab.dsp.power import (
    ac_rms,
    clipping_count,
    crest_factor_db,
    dc,
    peak,
    rms,
    rms_dbfs,
)
from audio_lab.signals.generate import sine


def test_rms_and_dc_of_sine():
    fs, n, a = 48000.0, 48000, 0.5
    x = sine(n, fs, 1000.0, a, offset=0.2)
    assert abs(rms(x) - np.sqrt(a * a / 2 + 0.2 * 0.2)) < 1e-12
    assert abs(ac_rms(x) - a / np.sqrt(2)) < 1e-12
    assert abs(dc(x) - 0.2) < 1e-12
    assert abs(peak(x) - 0.7) < 1e-12


def test_crest_factor_and_clipping_count():
    x = np.array([0.0, 0.5, -0.5, 0.0])
    assert abs(crest_factor_db(x) - 20 * np.log10(0.5 / np.sqrt(0.125))) < 1e-12
    assert clipping_count(np.array([1.0, -1.0, 0.5]), 1.0) == 2
    assert clipping_count(np.array([1.1, -1.2]), 1.0) == 2


def test_rms_dbfs_matches_reference():
    fs, n = 48000.0, 4800
    x = sine(n, fs, 1000.0, 1.0)
    assert abs(rms_dbfs(x)) < 1e-12


def test_empty_signal_is_rejected():
    with pytest.raises(ValueError):
        rms(np.array([]))
    with pytest.raises(ValueError):
        peak(np.array([]))
