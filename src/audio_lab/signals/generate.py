"""Deterministic signal generation and the Stage 1 reference vector."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.units import db_power, power_from_db


def time_axis(n: int, fs: float) -> np.ndarray:
    n = int(n)
    fs = float(fs)
    if n <= 0:
        raise ValueError("n must be positive")
    if fs <= 0:
        raise ValueError("fs must be positive")
    return np.arange(n, dtype=np.float64) / fs


def sine(
    n: int,
    fs: float,
    frequency: float,
    amplitude: float = 1.0,
    phase: float = 0.0,
    offset: float = 0.0,
) -> np.ndarray:
    """Sine with peak *amplitude*; phase in radians; float64."""
    frequency = float(frequency)
    fs = float(fs)
    if not (0.0 < frequency < fs / 2.0):
        raise ValueError("frequency must be in (0, fs/2)")
    t = time_axis(n, fs)
    return (
        float(amplitude) * np.sin(2.0 * np.pi * frequency * t + float(phase))
        + float(offset)
    )


def multitone(
    n: int,
    fs: float,
    frequencies: np.ndarray,
    amplitudes: np.ndarray,
    phases: np.ndarray | None = None,
    offset: float = 0.0,
) -> np.ndarray:
    freqs = np.asarray(frequencies, dtype=np.float64)
    amps = np.asarray(amplitudes, dtype=np.float64)
    if freqs.size == 0 or freqs.size != amps.size:
        raise ValueError("frequencies and amplitudes must be non-empty and equal length")
    if phases is None:
        phases_arr = np.zeros_like(freqs)
    else:
        phases_arr = np.asarray(phases, dtype=np.float64)
        if phases_arr.size != freqs.size:
            raise ValueError("phases must match frequencies")
    if np.any(freqs <= 0.0) or np.any(freqs >= float(fs) / 2.0):
        raise ValueError("all frequencies must be in (0, fs/2)")
    t = time_axis(n, fs)
    result = np.full(int(n), float(offset), dtype=np.float64)
    for freq, amp, phase in zip(freqs, amps, phases_arr):
        result += float(amp) * np.sin(2.0 * np.pi * float(freq) * t + float(phase))
    return result


def white_noise(n: int, rms: float = 1.0, seed: int | None = 0) -> np.ndarray:
    """Gaussian noise with exact zero mean and exact requested RMS."""
    n = int(n)
    if n <= 0:
        raise ValueError("n must be positive")
    target = float(rms)
    if target < 0:
        raise ValueError("rms must be >= 0")
    if target == 0.0:
        return np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(seed)
    data = rng.standard_normal(n)
    data -= np.mean(data)
    measured = np.sqrt(np.mean(data * data))
    if measured == 0.0:
        raise ValueError("generated noise has zero RMS")
    return data * (target / measured)


@dataclass(frozen=True)
class ReferenceSignal:
    x: np.ndarray
    fs: float
    n: int
    f0: float
    harmonic_amplitudes: np.ndarray
    harmonic_dbc: np.ndarray
    noise_rms: float
    noise_dbc: float
    expected_thd_db: float
    expected_thd_n_db: float
    expected_snr_db: float
    expected_sinad_db: float


def reference_signal(
    fs: float = 48000.0,
    n: int = 131072,
    *,
    h1_dbfs: float = -1.0,
    harmonic_dbc: tuple[float, ...] = (-100.0, -110.0, -120.0),
    noise_dbc: float = -125.0,
    seed: int = 12345,
) -> ReferenceSignal:
    """Stage 1 reference: H1 -1 dBFS, H2..H4 -100/-110/-120 dBc, noise -125 dBc.

    Noise is normalized to the exact requested RMS relative to H1 RMS; this
    makes the finite-record noise power deterministic.  The residual after a
    harmonic fit can still differ by the projection of noise onto the harmonic
    basis; tests use a documented tolerance.
    """
    fs = float(fs)
    n = int(n)
    if n < 64:
        raise ValueError("n is too small")
    k = max(1, int(round(1000.0 * n / fs)))
    f0 = k * fs / n
    if (len(harmonic_dbc) + 1) * f0 >= fs / 2.0:
        raise ValueError("reference harmonics would exceed Nyquist")
    a1 = float(10.0 ** (h1_dbfs / 20.0))
    amps = np.asarray([a1 * 10.0 ** (h / 20.0) for h in harmonic_dbc], dtype=np.float64)
    all_amps = np.concatenate(([a1], amps))
    t = time_axis(n, fs)
    x = np.zeros(n, dtype=np.float64)
    for k_h, amp in enumerate(all_amps, start=1):
        x += amp * np.sin(2.0 * np.pi * k_h * f0 * t)
    noise_target = (a1 / np.sqrt(2.0)) * 10.0 ** (noise_dbc / 20.0)
    noise = white_noise(n, noise_target, seed=seed)
    x += noise

    thd_db = float(db_power(np.sum(power_from_db(np.asarray(harmonic_dbc)))))
    thd_n_db = float(db_power(power_from_db(thd_db) + power_from_db(noise_dbc)))
    return ReferenceSignal(
        x=x,
        fs=fs,
        n=n,
        f0=float(f0),
        harmonic_amplitudes=amps,
        harmonic_dbc=np.asarray(harmonic_dbc, dtype=np.float64),
        noise_rms=float(np.sqrt(np.mean(noise * noise))),
        noise_dbc=float(noise_dbc),
        expected_thd_db=thd_db,
        expected_thd_n_db=thd_n_db,
        expected_snr_db=float(-noise_dbc),
        expected_sinad_db=float(-thd_n_db),
    )
