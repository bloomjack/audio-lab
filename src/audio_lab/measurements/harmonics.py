"""Harmonic, THD, THD+N, SNR and SINAD measurements.

Two intentionally independent paths are provided:

* ``method="fit"``: fundamental-only least-squares residual gives THD+N; a
  harmonic least-squares model gives the individual harmonics and the residual
  noise (SNR).  This is the preferred metrology path for non-coherent tones.
* ``method="spectral"``: coherent-bin PSD integration, intended for bin-centred
  records and cross-checks.

Both return the same dataclass and use the project's dBFS/dBc conventions.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.fit import HarmonicFit, fit_harmonics, fit_sine
from audio_lab.dsp.psd import psd_periodogram


@dataclass(frozen=True)
class HarmonicMeasurement:
    method: str
    f0: float
    fundamental_amplitude: float
    fundamental_dbfs_peak: float
    harmonic_amplitudes: np.ndarray
    harmonic_dbc: np.ndarray
    thd_db: float
    thd_percent: float
    thd_n_db: float
    thd_n_percent: float
    snr_db: float
    sinad_db: float
    residual_rms: float
    fit: HarmonicFit | None = None


def _power_ratio_to_db(ratio: float) -> float:
    if ratio <= 0.0:
        return float("-inf")
    return 10.0 * np.log10(ratio)


def _from_harmonic_fit(
    fit: HarmonicFit,
    residual_all_rms: float,
    *,
    method: str,
) -> HarmonicMeasurement:
    amplitudes = np.asarray(fit.amplitudes, dtype=np.float64)
    fundamental = float(amplitudes[0])
    if fundamental <= 0.0:
        raise ValueError("fundamental amplitude must be positive")
    harmonics = amplitudes[1:]
    harmonic_power_ratio = float(np.sum(harmonics * harmonics) / (fundamental * fundamental))
    thd_db = _power_ratio_to_db(harmonic_power_ratio)
    thd_percent = 100.0 * np.sqrt(harmonic_power_ratio)
    fund_rms = fundamental / np.sqrt(2.0)
    residual_all_power = float(residual_all_rms * residual_all_rms)
    fund_power = float(fund_rms * fund_rms)
    thd_n_db = _power_ratio_to_db(residual_all_power / fund_power)
    thd_n_percent = 100.0 * np.sqrt(residual_all_power / fund_power)
    noise_power = float(fit.residual_rms * fit.residual_rms)
    snr_db = _power_ratio_to_db(fund_power / noise_power) if noise_power > 0 else float("inf")
    harmonic_dbc = np.asarray(
        [20.0 * np.log10(h / fundamental) if h > 0 else float("-inf") for h in harmonics],
        dtype=np.float64,
    )
    return HarmonicMeasurement(
        method=method,
        f0=float(fit.f0),
        fundamental_amplitude=fundamental,
        fundamental_dbfs_peak=float(20.0 * np.log10(fundamental)),
        harmonic_amplitudes=harmonics,
        harmonic_dbc=harmonic_dbc,
        thd_db=float(thd_db),
        thd_percent=float(thd_percent),
        thd_n_db=float(thd_n_db),
        thd_n_percent=float(thd_n_percent),
        snr_db=float(snr_db),
        sinad_db=float(-thd_n_db),
        residual_rms=float(residual_all_rms),
        fit=fit,
    )


def measure_harmonics_fit(
    x: np.ndarray,
    fs: float,
    f0: float | None = None,
    n_harmonics: int = 4,
) -> HarmonicMeasurement:
    data = np.asarray(x, dtype=np.float64)
    fundamental_fit = fit_sine(data, fs, f0=f0)
    harmonic_fit = fit_harmonics(data, fs, fundamental_fit.frequency, n_harmonics)
    return _from_harmonic_fit(harmonic_fit, fundamental_fit.residual_rms, method="fit")


def measure_harmonics_spectral(
    x: np.ndarray,
    fs: float,
    f0: float,
    n_harmonics: int = 4,
    *,
    band: tuple[float, float | None] = (0.0, None),
) -> HarmonicMeasurement:
    data = np.asarray(x, dtype=np.float64)
    fs = float(fs)
    f0 = float(f0)
    n_harmonics = int(n_harmonics)
    psd = psd_periodogram(data, fs, window="rect", detrend=False)
    df = psd.df
    f_lo = float(band[0])
    f_hi = float(fs) / 2.0 if band[1] is None else min(float(band[1]), fs / 2.0)
    if f_hi <= f_lo:
        raise ValueError("invalid analysis band")
    total_power = psd.band_power(f_lo, f_hi, include_dc=False)

    def bin_power(freq: float) -> float:
        k = int(round(freq / df))
        if k <= 0 or k >= psd.freqs.size:
            raise ValueError("harmonic bin outside the spectrum")
        if not (f_lo <= freq <= f_hi):
            raise ValueError("harmonic outside the analysis band")
        return float(psd.psd[k] * df)

    fundamental_power = bin_power(f0)
    harmonic_powers = np.asarray(
        [bin_power(k * f0) for k in range(2, n_harmonics + 1)], dtype=np.float64
    )
    harmonic_power = float(np.sum(harmonic_powers))
    noise_power = float(max(total_power - fundamental_power - harmonic_power, 0.0))
    thd_db = _power_ratio_to_db(harmonic_power / fundamental_power)
    thd_percent = 100.0 * np.sqrt(harmonic_power / fundamental_power)
    thd_n_db = _power_ratio_to_db((harmonic_power + noise_power) / fundamental_power)
    thd_n_percent = 100.0 * np.sqrt((harmonic_power + noise_power) / fundamental_power)
    snr_db = _power_ratio_to_db(fundamental_power / noise_power) if noise_power > 0 else float("inf")
    fundamental_amp = float(np.sqrt(2.0 * fundamental_power))
    harmonic_amps = np.sqrt(2.0 * harmonic_powers)
    harmonic_dbc = np.asarray(
        [20.0 * np.log10(a / fundamental_amp) if a > 0 else float("-inf") for a in harmonic_amps],
        dtype=np.float64,
    )
    return HarmonicMeasurement(
        method="spectral",
        f0=f0,
        fundamental_amplitude=fundamental_amp,
        fundamental_dbfs_peak=float(20.0 * np.log10(fundamental_amp)) if fundamental_amp > 0 else float("-inf"),
        harmonic_amplitudes=harmonic_amps,
        harmonic_dbc=harmonic_dbc,
        thd_db=float(thd_db),
        thd_percent=float(thd_percent),
        thd_n_db=float(thd_n_db),
        thd_n_percent=float(thd_n_percent),
        snr_db=float(snr_db),
        sinad_db=float(-thd_n_db),
        residual_rms=float(np.sqrt(noise_power)),
        fit=None,
    )


def measure_harmonics_notch(
    x: np.ndarray,
    fs: float,
    f0: float | None = None,
    n_harmonics: int = 4,
    *,
    band: tuple[float, float | None] = (20.0, None),
    notch_hz: float | None = None,
) -> HarmonicMeasurement:
    """AES17-like notch SNR/THD+N (methodology not certified).

    The fundamental (and, for SNR, harmonics) are excluded as **frequency
    bands**, not just single bins.  This is AES17-like, not a certified
    implementation of the standard; it matches Multitone's close-in-noise
    treatment much better than a time-domain residual.  The default notch
    half-width is 25 % of f0; it is deliberately explicit and can be changed
    for a different analyser's notch.
    """
    data = np.asarray(x, dtype=np.float64)
    fs = float(fs)
    f0 = float(fit_sine(data, fs, f0=f0).frequency)
    n_harmonics = int(n_harmonics)
    if n_harmonics < 1:
        raise ValueError("n_harmonics must be >= 1")
    width = float(0.25 * f0 if notch_hz is None else notch_hz)
    if width <= 0.0:
        raise ValueError("notch_hz must be positive")
    f_lo = float(band[0])
    f_hi = fs / 2.0 if band[1] is None else min(float(band[1]), fs / 2.0)
    if not (0.0 <= f_lo < f_hi <= fs / 2.0 + 1e-12):
        raise ValueError("invalid analysis band")

    fit = fit_sine(data, fs, f0=f0)
    harmonic_fit = fit_harmonics(data, fs, fit.frequency, n_harmonics)
    harmonic_amps = np.asarray(harmonic_fit.amplitudes[1:], dtype=np.float64)
    fundamental = float(harmonic_fit.amplitudes[0])
    if fundamental <= 0.0:
        raise ValueError("fundamental amplitude must be positive")
    fund_power = 0.5 * fundamental * fundamental
    harmonic_power = float(np.sum(harmonic_amps * harmonic_amps) / 2.0)
    harmonic_ratio = harmonic_power / fund_power
    thd_db = _power_ratio_to_db(harmonic_ratio)
    thd_percent = 100.0 * np.sqrt(harmonic_ratio)

    psd = psd_periodogram(data, fs, window="blackmanharris7", detrend=False)
    in_band = (psd.freqs >= f_lo) & (psd.freqs <= f_hi)
    if psd.freqs.size and psd.freqs[0] == 0.0:
        in_band[0] = False
    fundamental_band = in_band & (np.abs(psd.freqs - fit.frequency) > width)
    thdn_power = float(np.sum(psd.psd[fundamental_band]) * psd.df)
    noise_mask = fundamental_band.copy()
    for h in range(2, n_harmonics + 1):
        freq = h * fit.frequency
        if freq >= fs / 2.0:
            break
        noise_mask &= np.abs(psd.freqs - freq) > width
    noise_power = float(np.sum(psd.psd[noise_mask]) * psd.df)
    thd_n_db = _power_ratio_to_db(max(thdn_power, 0.0) / fund_power)
    thd_n_percent = 100.0 * np.sqrt(max(thdn_power, 0.0) / fund_power)
    snr_db = _power_ratio_to_db(fund_power / noise_power) if noise_power > 0 else float("inf")
    harmonic_dbc = np.asarray(
        [20.0 * np.log10(a / fundamental) if a > 0 else float("-inf") for a in harmonic_amps],
        dtype=np.float64,
    )
    return HarmonicMeasurement(
        method="notch",
        f0=float(fit.frequency),
        fundamental_amplitude=fundamental,
        fundamental_dbfs_peak=float(20.0 * np.log10(fundamental)),
        harmonic_amplitudes=harmonic_amps,
        harmonic_dbc=harmonic_dbc,
        thd_db=float(thd_db),
        thd_percent=float(thd_percent),
        thd_n_db=float(thd_n_db),
        thd_n_percent=float(thd_n_percent),
        snr_db=float(snr_db),
        sinad_db=float(-thd_n_db),
        residual_rms=float(np.sqrt(max(thdn_power, 0.0))),
        fit=harmonic_fit,
    )


def measure_harmonics(
    x: np.ndarray,
    fs: float,
    f0: float | None = None,
    n_harmonics: int = 4,
    *,
    method: str = "fit",
    band: tuple[float, float | None] = (0.0, None),
    notch_hz: float | None = None,
) -> HarmonicMeasurement:
    key = method.strip().lower()
    if key == "fit":
        return measure_harmonics_fit(x, fs, f0=f0, n_harmonics=n_harmonics)
    if key == "spectral":
        if f0 is None:
            f0 = fit_sine(np.asarray(x, dtype=np.float64), fs).frequency
        return measure_harmonics_spectral(x, fs, f0, n_harmonics=n_harmonics, band=band)
    if key == "notch":
        return measure_harmonics_notch(x, fs, f0=f0, n_harmonics=n_harmonics, band=band, notch_hz=notch_hz)
    raise ValueError("method must be 'fit', 'spectral' or 'notch'")
