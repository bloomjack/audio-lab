"""Window functions.

Standard windows are delegated to :mod:`scipy.signal.windows`.  The 7-term
Blackman-Harris window is built with SciPy's tested ``general_cosine`` generator
from the published Harris (1978) coefficients; SciPy's ``blackmanharris`` is
only the 4-term variant and is therefore not used for ``bh7``.

Coefficients (a0 ... a6), symmetric definition used by ``general_cosine``:
    a0 =  0.27105140069342
    a1 = -0.43329793923448
    a2 =  0.21812299954311
    a3 = -0.06592544638803
    a4 =  0.01081174209837
    a5 = -0.00077658482522
    a6 =  0.00001388721735

Source: F. J. Harris, "On the use of windows for harmonic analysis with the
discrete Fourier transform", Proc. IEEE 66(1), 1978; coefficients as listed in
the standard 7-term Blackman-Harris table.  The sum and spectral metrics are
validated in tests rather than assumed.
"""

from __future__ import annotations

import numpy as np
from scipy.signal import windows as sp_windows

BH7_COEFFS = np.array(
    [
        0.27105140069342,
        -0.43329793923448,
        0.21812299954311,
        -0.06592544638803,
        0.01081174209837,
        -0.00077658482522,
        0.00001388721735,
    ],
    dtype=np.float64,
)
# SciPy's general_cosine applies the alternating sign itself; it therefore
# expects the magnitudes of the signed cosine coefficients.
BH7_MAGNITUDES = np.abs(BH7_COEFFS)

BH7_SOURCE = "Harris 1978, 7-term Blackman-Harris"


def window_array(name: str, n: int, *, sym: bool = False) -> np.ndarray:
    """Return a float64 window of length *n*.

    ``sym=False`` is the periodic (DFT-friendly) variant and is the default for
    spectral analysis.  ``sym=True`` is the symmetric variant.
    """
    n = int(n)
    if n < 1:
        raise ValueError("window length must be >= 1")
    key = str(name).strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    if key in {"rect", "rectangular", "boxcar", "none"}:
        return np.ones(n, dtype=np.float64)
    if key in {"hann", "hanning"}:
        return np.asarray(sp_windows.hann(n, sym=sym), dtype=np.float64)
    if key == "hamming":
        return np.asarray(sp_windows.hamming(n, sym=sym), dtype=np.float64)
    if key in {"blackman", "blackmanharris4", "bh4"}:
        return np.asarray(sp_windows.blackmanharris(n, sym=sym), dtype=np.float64)
    if key in {"blackmanharris7", "bh7", "blackmanharris"}:
        return np.asarray(
            sp_windows.general_cosine(n, BH7_MAGNITUDES, sym=sym),
            dtype=np.float64,
        )
    raise ValueError(f"unknown window {name!r}")


def coherent_gain(window: np.ndarray) -> float:
    """Mean of the window; used for coherent (bin-centred) amplitude scaling."""
    w = np.asarray(window, dtype=np.float64)
    if w.ndim != 1 or w.size == 0:
        raise ValueError("window must be a non-empty 1-D array")
    return float(np.mean(w))


def enbw_bins(window: np.ndarray) -> float:
    """Equivalent noise bandwidth in FFT bins: N*sum(w^2)/sum(w)^2."""
    w = np.asarray(window, dtype=np.float64)
    if w.ndim != 1 or w.size == 0:
        raise ValueError("window must be a non-empty 1-D array")
    total = float(np.sum(w))
    if total == 0:
        raise ValueError("window sum is zero")
    return float(w.size * np.sum(w * w) / (total * total))


def enbw_hz(window: np.ndarray, fs: float) -> float:
    """Equivalent noise bandwidth in Hz."""
    return enbw_bins(window) * float(fs) / float(np.asarray(window).size)


def window_metrics(window: np.ndarray, fs: float) -> dict[str, float]:
    return {
        "coherent_gain": coherent_gain(window),
        "enbw_bins": enbw_bins(window),
        "enbw_hz": enbw_hz(window, fs),
    }
