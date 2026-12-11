"""Sine and harmonic least-squares fits (SciPy/NumPy primitives only)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.fft
import scipy.optimize


@dataclass(frozen=True)
class SineFit:
    amplitude: float
    frequency: float
    phase: float
    offset: float
    residual_rms: float
    signal_rms: float

    @property
    def amplitude_dbfs_peak(self) -> float:
        return 20.0 * np.log10(self.amplitude) if self.amplitude > 0 else float("-inf")

    @property
    def snr_db(self) -> float:
        signal_power = 0.5 * self.amplitude * self.amplitude
        noise_power = self.residual_rms * self.residual_rms
        if noise_power == 0.0:
            return float("inf")
        return 10.0 * np.log10(signal_power / noise_power)


@dataclass(frozen=True)
class HarmonicFit:
    f0: float
    frequencies: np.ndarray
    amplitudes: np.ndarray
    phases: np.ndarray
    offset: float
    residual_rms: float

    @property
    def fundamental_amplitude(self) -> float:
        return float(self.amplitudes[0])

    @property
    def fundamental_rms(self) -> float:
        return self.fundamental_amplitude / np.sqrt(2.0)


def _linear_sine_fit(x: np.ndarray, t: np.ndarray, frequency: float) -> tuple[float, float, float, float]:
    omega = 2.0 * np.pi * float(frequency)
    matrix = np.column_stack(
        [np.sin(omega * t), np.cos(omega * t), np.ones_like(t)]
    )
    coeff, *_ = np.linalg.lstsq(matrix, x, rcond=None)
    a, b, offset = (float(coeff[0]), float(coeff[1]), float(coeff[2]))
    fitted = matrix @ coeff
    residual = x - fitted
    return a, b, offset, float(np.sqrt(np.mean(residual * residual)))


def fit_sine(
    x: np.ndarray,
    fs: float,
    f0: float | None = None,
    *,
    search_bins: float = 2.0,
) -> SineFit:
    """Fit ``A*sin(2*pi*f*t + phase) + offset``.

    With ``f0`` the frequency is fixed and the fit is a linear least-squares
    solve.  Without ``f0`` the FFT peak is used as a starting point and the
    frequency is refined with SciPy's bounded Brent minimizer; amplitude,
    phase and offset are solved linearly at every trial frequency.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 4:
        raise ValueError("x must be a 1-D signal with at least 4 samples")
    if not np.all(np.isfinite(data)):
        raise ValueError("x must contain only finite samples")
    fs = float(fs)
    if fs <= 0:
        raise ValueError("fs must be positive")
    n = int(data.size)
    t = np.arange(n, dtype=np.float64) / fs

    if f0 is None:
        centered = data - np.mean(data)
        spectrum = np.abs(scipy.fft.rfft(centered))
        if spectrum.size <= 1:
            raise ValueError("signal too short for a frequency search")
        k = int(np.argmax(spectrum[1:]) + 1)
        peak = k * fs / n
        df = fs / n
        lo = max(1e-9, peak - float(search_bins) * df)
        hi = min(fs / 2.0 - 1e-12, peak + float(search_bins) * df)
        if hi <= lo:
            frequency = peak
        else:
            def objective(freq: float) -> float:
                _, _, _, residual = _linear_sine_fit(data, t, freq)
                return residual * residual

            result = scipy.optimize.minimize_scalar(
                objective,
                bounds=(lo, hi),
                method="bounded",
                options={"xatol": 1e-12, "maxiter": 300},
            )
            frequency = float(result.x) if result.success else peak
    else:
        frequency = float(f0)
        if not (0.0 < frequency < fs / 2.0):
            raise ValueError("f0 must be in (0, fs/2)")

    a, b, offset, residual_rms = _linear_sine_fit(data, t, frequency)
    amplitude = float(np.hypot(a, b))
    phase = float(np.arctan2(b, a))
    signal_rms = float(amplitude / np.sqrt(2.0))
    return SineFit(
        amplitude=amplitude,
        frequency=frequency,
        phase=phase,
        offset=offset,
        residual_rms=residual_rms,
        signal_rms=signal_rms,
    )


def fit_harmonics(
    x: np.ndarray,
    fs: float,
    f0: float,
    n_harmonics: int,
) -> HarmonicFit:
    """Least-squares fit of a DC term and harmonics 1..n of *f0*.

    The residual is the part not explained by the harmonic model (noise and
    non-harmonic distortion).  Harmonic frequencies must stay below fs/2.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 4:
        raise ValueError("x must be a 1-D signal with at least 4 samples")
    if not np.all(np.isfinite(data)):
        raise ValueError("x must contain only finite samples")
    fs = float(fs)
    f0 = float(f0)
    n_harmonics = int(n_harmonics)
    if n_harmonics < 1:
        raise ValueError("n_harmonics must be >= 1")
    if not (0.0 < f0 < fs / 2.0):
        raise ValueError("f0 must be in (0, fs/2)")
    if n_harmonics * f0 >= fs / 2.0:
        raise ValueError("highest harmonic must be below fs/2")
    n = int(data.size)
    t = np.arange(n, dtype=np.float64) / fs
    columns = []
    for k in range(1, n_harmonics + 1):
        omega = 2.0 * np.pi * k * f0
        columns.append(np.sin(omega * t))
        columns.append(np.cos(omega * t))
    columns.append(np.ones_like(t))
    matrix = np.column_stack(columns)
    coeff, *_ = np.linalg.lstsq(matrix, data, rcond=None)
    residual = data - matrix @ coeff
    residual_rms = float(np.sqrt(np.mean(residual * residual)))
    amplitudes = []
    phases = []
    for k in range(n_harmonics):
        a = float(coeff[2 * k])
        b = float(coeff[2 * k + 1])
        amplitudes.append(float(np.hypot(a, b)))
        phases.append(float(np.arctan2(b, a)))
    return HarmonicFit(
        f0=f0,
        frequencies=np.arange(1, n_harmonics + 1, dtype=np.float64) * f0,
        amplitudes=np.asarray(amplitudes, dtype=np.float64),
        phases=np.asarray(phases, dtype=np.float64),
        offset=float(coeff[-1]),
        residual_rms=residual_rms,
    )
