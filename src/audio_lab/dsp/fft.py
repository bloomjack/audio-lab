"""One-sided rFFT with explicit amplitude/phase conventions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.fft
import scipy.signal

from audio_lab.dsp.windows import coherent_gain, enbw_bins, enbw_hz, window_array


@dataclass(frozen=True)
class Spectrum:
    fs: float
    n: int
    freqs: np.ndarray
    bins: np.ndarray
    window: np.ndarray
    coherent_gain: float
    enbw_bins: float
    enbw_hz: float

    @property
    def df(self) -> float:
        return float(self.fs) / float(self.n)

    @property
    def sum_window(self) -> float:
        return float(np.sum(self.window))

    def amplitude(self, k: int) -> float:
        """Peak amplitude of a bin-centred component at bin *k*.

        Interior bins are scaled by 2/sum(w); DC and Nyquist by 1/sum(w).
        For a non-bin-centred tone this is only an FFT-bin estimate; use the
        sine fit for metrology.
        """
        k = int(k)
        if k < 0 or k >= self.bins.size:
            raise IndexError("bin out of range")
        scale = 1.0 if k == 0 or (self.n % 2 == 0 and k == self.bins.size - 1) else 2.0
        return float(scale * np.abs(self.bins[k]) / self.sum_window)

    def amplitudes(self) -> np.ndarray:
        values = 2.0 * np.abs(self.bins) / self.sum_window
        values[0] /= 2.0
        if self.n % 2 == 0:
            values[-1] /= 2.0
        return values

    def phase(self, k: int) -> float:
        """Phase of the complex rFFT bin (cosine reference), radians."""
        return float(np.angle(self.bins[int(k)]))

    def bin_at(self, frequency: float) -> int:
        k = int(round(float(frequency) / self.df))
        if k < 0 or k >= self.bins.size:
            raise ValueError("frequency outside the one-sided spectrum")
        return k

    def amplitude_at(self, frequency: float) -> float:
        return self.amplitude(self.bin_at(frequency))

    def peak_bin(self, *, exclude_dc: bool = True) -> int:
        start = 1 if exclude_dc and self.bins.size > 1 else 0
        return int(start + np.argmax(np.abs(self.bins[start:])))

    def peak_frequency(self, *, exclude_dc: bool = True) -> float:
        return float(self.freqs[self.peak_bin(exclude_dc=exclude_dc)])


def rfft_spectrum(
    x: np.ndarray,
    fs: float,
    *,
    window: str | np.ndarray = "blackmanharris7",
    detrend: str | bool | None = False,
) -> Spectrum:
    """Return a windowed one-sided rFFT with float64 data.

    ``detrend`` accepts ``False``/``None``, ``"constant"`` or ``"linear"`` and
    is applied before windowing via :func:`scipy.signal.detrend`.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 2:
        raise ValueError("x must be a 1-D signal with at least 2 samples")
    if float(fs) <= 0:
        raise ValueError("fs must be positive")
    n = int(data.size)
    if detrend:
        kind = "constant" if detrend is True else str(detrend)
        data = scipy.signal.detrend(data, type=kind)
    w = np.asarray(window, dtype=np.float64) if not isinstance(window, str) else window_array(window, n)
    if w.size != n:
        raise ValueError("window length must equal signal length")
    bins = scipy.fft.rfft(data * w)
    freqs = scipy.fft.rfftfreq(n, d=1.0 / float(fs))
    return Spectrum(
        fs=float(fs),
        n=n,
        freqs=freqs,
        bins=bins,
        window=w,
        coherent_gain=coherent_gain(w),
        enbw_bins=enbw_bins(w),
        enbw_hz=enbw_hz(w, fs),
    )
