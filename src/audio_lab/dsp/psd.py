"""One-sided power spectral density and band integration."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.signal

from audio_lab.dsp.windows import enbw_hz, window_array


@dataclass(frozen=True)
class PowerSpectralDensity:
    fs: float
    n: int
    freqs: np.ndarray
    psd: np.ndarray
    window: np.ndarray
    enbw_hz: float

    @property
    def df(self) -> float:
        return float(self.fs) / float(self.n)

    def band_power(self, f1: float, f2: float, *, include_dc: bool = False) -> float:
        """Integrate PSD over the bins whose centres lie in [f1, f2].

        Every one-sided bin is weighted by the full bin width ``df``; this keeps
        Parseval exact for a rectangular window.  Band edges are therefore
        quantised to the bin grid (``df``); use a longer record for finer bands.
        DC is excluded by default.
        """
        f1 = float(f1)
        f2 = float(f2)
        if not (0.0 <= f1 < f2 <= float(self.fs) / 2.0 + 1e-12):
            raise ValueError("band must satisfy 0 <= f1 < f2 <= fs/2")
        mask = (self.freqs >= f1) & (self.freqs <= f2)
        if not include_dc and self.freqs.size > 0 and self.freqs[0] == 0.0:
            mask[0] = False
        return float(np.sum(self.psd[mask]) * self.df)

    def band_rms(self, f1: float, f2: float, *, include_dc: bool = False) -> float:
        return float(np.sqrt(self.band_power(f1, f2, include_dc=include_dc)))

    def total_power(self) -> float:
        return self.band_power(0.0, self.fs / 2.0, include_dc=True)


def psd_periodogram(
    x: np.ndarray,
    fs: float,
    *,
    window: str | np.ndarray = "blackmanharris7",
    detrend: str | bool | None = False,
) -> PowerSpectralDensity:
    """One-sided PSD in unit^2/Hz via SciPy's tested periodogram."""
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 2:
        raise ValueError("x must be a 1-D signal with at least 2 samples")
    if float(fs) <= 0:
        raise ValueError("fs must be positive")
    n = int(data.size)
    w = np.asarray(window, dtype=np.float64) if not isinstance(window, str) else window_array(window, n)
    if w.size != n:
        raise ValueError("window length must equal signal length")
    detrend_arg = False if detrend is None or detrend is False else detrend
    freqs, psd = scipy.signal.periodogram(
        data,
        fs=float(fs),
        window=w,
        detrend=detrend_arg,
        scaling="density",
        return_onesided=True,
    )
    return PowerSpectralDensity(
        fs=float(fs),
        n=n,
        freqs=np.asarray(freqs, dtype=np.float64),
        psd=np.asarray(psd, dtype=np.float64),
        window=w,
        enbw_hz=enbw_hz(w, fs),
    )
