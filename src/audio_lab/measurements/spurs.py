"""Spurious-free dynamic range (SFDR) and discrete-spur search.

The measurement is spectral and uses the project's BH7 window by default.  A
sine-fit supplies the fundamental amplitude, so the spur levels are dBc even
when the tone is not bin-centred.  Spurious components are grouped by a
window-main-lobe-sized neighbourhood and the strongest component outside the
fundamental (and, optionally, the harmonic family) defines SFDR.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.fft import rfft_spectrum
from audio_lab.dsp.fit import fit_sine


@dataclass(frozen=True)
class Spur:
    frequency: float
    amplitude: float
    dbfs_peak: float
    dbc: float
    bin: int

    def as_dict(self) -> dict[str, float | int]:
        return {
            "frequency": self.frequency,
            "amplitude": self.amplitude,
            "dbfs_peak": self.dbfs_peak,
            "dbc": self.dbc,
            "bin": self.bin,
        }


@dataclass(frozen=True)
class SpuriousMeasurement:
    f0: float
    fundamental_amplitude: float
    fundamental_dbfs_peak: float
    sfdr_db: float
    worst_spur: Spur | None
    spurs: tuple[Spur, ...]
    method: str = "spectral-bh7"
    main_lobe_bins: float = 8.0

    def as_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "f0": self.f0,
            "fundamental_amplitude": self.fundamental_amplitude,
            "fundamental_dbfs_peak": self.fundamental_dbfs_peak,
            "sfdr_db": self.sfdr_db,
            "worst_spur": None if self.worst_spur is None else self.worst_spur.as_dict(),
            "spurs": [spur.as_dict() for spur in self.spurs],
            "main_lobe_bins": self.main_lobe_bins,
        }


def _amplitude_dbfs(amplitude: float) -> float:
    if amplitude <= 0.0:
        return float("-inf")
    return float(20.0 * np.log10(amplitude))


def _select_spurs(
    amplitudes: np.ndarray,
    freqs: np.ndarray,
    *,
    fundamental_amplitude: float,
    f0: float,
    df: float,
    band: tuple[float, float | None],
    n_harmonics: int,
    exclude_harmonics: bool,
    main_lobe_bins: float,
    max_spurs: int,
) -> tuple[Spur, ...]:
    f_lo = float(band[0])
    f_hi = float(freqs[-1]) if band[1] is None else min(float(band[1]), float(freqs[-1]))
    if f_hi <= f_lo:
        raise ValueError("invalid analysis band")

    mask = (freqs >= f_lo) & (freqs <= f_hi) & (np.arange(freqs.size) > 0)
    if exclude_harmonics:
        for h in range(1, int(n_harmonics) + 1):
            mask &= np.abs(freqs - h * f0) > float(main_lobe_bins) * df
    else:
        mask &= np.abs(freqs - f0) > float(main_lobe_bins) * df

    candidates = np.flatnonzero(mask)
    if candidates.size == 0:
        return ()

    # Strongest bin first; suppress every bin inside the same main-lobe-sized
    # neighbourhood so one window leakage skirt produces one spur.
    ordered = candidates[np.argsort(amplitudes[candidates])[::-1]]
    accepted: list[int] = []
    suppression = float(main_lobe_bins) * df
    for k in ordered:
        if all(abs(float(freqs[k]) - float(freqs[j])) > suppression for j in accepted):
            accepted.append(int(k))
            if len(accepted) >= int(max_spurs):
                break

    spurs: list[Spur] = []
    for k in accepted:
        amp = float(amplitudes[k])
        if amp <= 0.0:
            continue
        dbc = 20.0 * np.log10(amp / fundamental_amplitude) if fundamental_amplitude > 0 else float("-inf")
        spurs.append(
            Spur(
                frequency=float(freqs[k]),
                amplitude=amp,
                dbfs_peak=_amplitude_dbfs(amp),
                dbc=float(dbc),
                bin=int(k),
            )
        )
    return tuple(spurs)


def measure_sfdr(
    x: np.ndarray,
    fs: float,
    f0: float,
    *,
    n_harmonics: int = 1,
    band: tuple[float, float | None] = (20.0, None),
    exclude_harmonics: bool = True,
    max_spurs: int = 10,
    window: str = "blackmanharris7",
    main_lobe_bins: float = 8.0,
) -> SpuriousMeasurement:
    """Measure SFDR and the strongest discrete spurs.

    Parameters
    ----------
    x:
        Captured signal, float64 (or convertible).
    fs:
        Sample rate in Hz.
    f0:
        Fundamental frequency for sine-fit and harmonic exclusion.
    n_harmonics:
        Number of harmonics including the fundamental.  Harmonics 2..N are
        excluded from the spur search when ``exclude_harmonics`` is true.
    band:
        Search band; ``None`` upper bound means Nyquist.
    exclude_harmonics:
        If true, harmonics are not reported as spurs (SFDR excluding
        harmonics).  If false, harmonics participate in the spur search.
    max_spurs:
        Maximum number of spurs returned (strongest first).
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 8:
        raise ValueError("x must be a 1-D signal with at least 8 samples")
    fs = float(fs)
    f0 = float(f0)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    if not (0.0 < f0 < fs / 2.0):
        raise ValueError("f0 must be in (0, fs/2)")
    if int(n_harmonics) < 1:
        raise ValueError("n_harmonics must be >= 1")
    if float(main_lobe_bins) <= 0.0:
        raise ValueError("main_lobe_bins must be positive")
    if int(max_spurs) < 1:
        raise ValueError("max_spurs must be >= 1")
    band_lo = float(band[0])
    band_hi = fs / 2.0 if band[1] is None else float(band[1])
    if not (0.0 <= band_lo < band_hi <= fs / 2.0 + 1e-12):
        raise ValueError("band must satisfy 0 <= f1 < f2 <= fs/2")

    spectrum = rfft_spectrum(data, fs, window=window, detrend=False)
    amplitudes = spectrum.amplitudes()
    fundamental_fit = fit_sine(data, fs, f0=f0)
    fundamental = float(fundamental_fit.amplitude)
    if fundamental <= 0.0:
        raise ValueError("fundamental amplitude must be positive")

    _ = spectrum.bin_at(f0)  # validates that f0 is inside the one-sided grid
    spurs = _select_spurs(
        amplitudes,
        spectrum.freqs,
        fundamental_amplitude=fundamental,
        f0=f0,
        df=spectrum.df,
        band=band,
        n_harmonics=int(n_harmonics),
        exclude_harmonics=bool(exclude_harmonics),
        main_lobe_bins=float(main_lobe_bins),
        max_spurs=int(max_spurs),
    )
    if spurs:
        worst = max(spurs, key=lambda item: item.amplitude)
        sfdr = -worst.dbc
    else:
        worst = None
        sfdr = float("inf")
    return SpuriousMeasurement(
        f0=f0,
        fundamental_amplitude=fundamental,
        fundamental_dbfs_peak=_amplitude_dbfs(fundamental),
        sfdr_db=float(sfdr),
        worst_spur=worst,
        spurs=spurs,
        method=f"spectral-{window}",
        main_lobe_bins=float(main_lobe_bins),
    )
