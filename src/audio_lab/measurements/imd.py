"""Intermodulation-distortion measurements.

All methods fit a linear model containing the driving tones and the requested
intermodulation products.  The reported IMD is the total RMS product power
relative to the total RMS power of the driving tones; the exact frequencies and
the denominator are part of the result.  Standard-compliant naming is kept,
but the numerical convention is explicit because SMPTE/DIN/CCIF documents use
more than one normalisation.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class ToneComponent:
    frequency: float
    amplitude: float
    phase: float
    dbc: float

    def as_dict(self) -> dict[str, float]:
        return {
            "frequency": self.frequency,
            "amplitude": self.amplitude,
            "phase": self.phase,
            "dbc": self.dbc,
        }


@dataclass(frozen=True)
class ImdMeasurement:
    method: str
    tones: tuple[float, ...]
    tone_amplitudes: tuple[float, ...]
    tone_phases: tuple[float, ...]
    product_frequencies: tuple[float, ...]
    product_amplitudes: tuple[float, ...]
    product_phases: tuple[float, ...]
    imd_db: float
    imd_percent: float
    residual_rms: float
    denominator: str = "total_tone_power"

    @property
    def tone_components(self) -> tuple[ToneComponent, ...]:
        total = np.sqrt(sum(a * a for a in self.tone_amplitudes))
        return tuple(
            ToneComponent(
                frequency=float(f),
                amplitude=float(a),
                phase=float(phase),
                dbc=float(20.0 * np.log10(a / total)) if total > 0 and a > 0 else float("-inf"),
            )
            for f, a, phase in zip(self.tones, self.tone_amplitudes, self.tone_phases)
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "tones": list(self.tones),
            "tone_amplitudes": list(self.tone_amplitudes),
            "tone_phases": list(self.tone_phases),
            "product_frequencies": list(self.product_frequencies),
            "product_amplitudes": list(self.product_amplitudes),
            "product_phases": list(self.product_phases),
            "imd_db": self.imd_db,
            "imd_percent": self.imd_percent,
            "residual_rms": self.residual_rms,
            "denominator": self.denominator,
        }


def fit_tones(
    x: np.ndarray,
    fs: float,
    frequencies: tuple[float, ...],
) -> tuple[np.ndarray, np.ndarray, float]:
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 8:
        raise ValueError("x must be a 1-D signal with at least 8 samples")
    fs = float(fs)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    freqs = tuple(float(f) for f in frequencies)
    if not freqs:
        raise ValueError("at least one frequency is required")
    if any(not (0.0 < f < fs / 2.0) for f in freqs):
        raise ValueError("all frequencies must be in (0, fs/2)")
    t = np.arange(data.size, dtype=np.float64) / fs
    columns: list[np.ndarray] = []
    for f in freqs:
        omega = 2.0 * np.pi * f
        columns.append(np.sin(omega * t))
        columns.append(np.cos(omega * t))
    columns.append(np.ones_like(t))
    matrix = np.column_stack(columns)
    coeff, *_ = np.linalg.lstsq(matrix, data, rcond=None)
    residual = data - matrix @ coeff
    amplitudes = []
    phases = []
    for k in range(len(freqs)):
        a = float(coeff[2 * k])
        b = float(coeff[2 * k + 1])
        amplitudes.append(float(np.hypot(a, b)))
        phases.append(float(np.arctan2(b, a)))
    return np.asarray(amplitudes), np.asarray(phases), float(np.sqrt(np.mean(residual * residual)))


def measure_imd(
    x: np.ndarray,
    fs: float,
    tones: tuple[float, ...],
    products: tuple[float, ...],
    *,
    method: str = "custom",
) -> ImdMeasurement:
    """Fit *tones* and *products* and report total product power relative to tones."""
    tone_freqs = tuple(float(f) for f in tones)
    product_freqs = tuple(float(f) for f in products if 0.0 < float(f) < float(fs) / 2.0)
    all_freqs = tone_freqs + product_freqs
    amplitudes, phases, residual = fit_tones(x, fs, all_freqs)
    tone_amps = amplitudes[: len(tone_freqs)]
    tone_phases = phases[: len(tone_freqs)]
    product_amps = amplitudes[len(tone_freqs) :]
    product_phases = phases[len(tone_freqs) :]
    tone_power = float(np.sum(tone_amps * tone_amps) / 2.0)
    product_power = float(np.sum(product_amps * product_amps) / 2.0)
    if tone_power <= 0.0:
        raise ValueError("tone amplitudes must be positive")
    ratio = product_power / tone_power
    imd_db = float(10.0 * np.log10(ratio)) if ratio > 0.0 else float("-inf")
    return ImdMeasurement(
        method=str(method),
        tones=tone_freqs,
        tone_amplitudes=tuple(float(a) for a in tone_amps),
        tone_phases=tuple(float(p) for p in tone_phases),
        product_frequencies=product_freqs,
        product_amplitudes=tuple(float(a) for a in product_amps),
        product_phases=tuple(float(p) for p in product_phases),
        imd_db=imd_db,
        imd_percent=float(100.0 * np.sqrt(max(ratio, 0.0))),
        residual_rms=residual,
    )


def measure_imd_ccif(
    x: np.ndarray,
    fs: float,
    f1: float = 19000.0,
    f2: float = 20000.0,
) -> ImdMeasurement:
    """CCIF/ITU-R two-tone test: products 2f1-f2 and 2f2-f1."""
    f1 = float(f1)
    f2 = float(f2)
    if f1 >= f2:
        raise ValueError("f1 must be below f2")
    products = (2.0 * f1 - f2, 2.0 * f2 - f1)
    return measure_imd(x, fs, (f1, f2), products, method="ccif")


def measure_imd_smpte(
    x: np.ndarray,
    fs: float,
    low: float = 60.0,
    high: float = 7000.0,
    *,
    sidebands: int = 3,
) -> ImdMeasurement:
    """SMPTE-style test: sidebands of the high tone spaced by the low tone."""
    low = float(low)
    high = float(high)
    if low <= 0.0 or high <= low:
        raise ValueError("low and high must satisfy 0 < low < high")
    if int(sidebands) < 1:
        raise ValueError("sidebands must be >= 1")
    products = tuple(
        freq
        for k in range(1, int(sidebands) + 1)
        for freq in (high - k * low, high + k * low)
    )
    return measure_imd(x, fs, (low, high), products, method="smpte")


def measure_imd_din(
    x: np.ndarray,
    fs: float,
    low: float = 250.0,
    high: float = 8000.0,
    *,
    sidebands: int = 3,
) -> ImdMeasurement:
    """DIN-style test: sidebands of the high tone spaced by the low tone."""
    low = float(low)
    high = float(high)
    if low <= 0.0 or high <= low:
        raise ValueError("low and high must satisfy 0 < low < high")
    if int(sidebands) < 1:
        raise ValueError("sidebands must be >= 1")
    products = tuple(
        freq
        for k in range(1, int(sidebands) + 1)
        for freq in (high - k * low, high + k * low)
    )
    return measure_imd(x, fs, (low, high), products, method="din")
