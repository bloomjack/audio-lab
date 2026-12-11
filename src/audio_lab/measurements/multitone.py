"""Multitone amplitude/phase fit and grid-collision reporting."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.fit import fit_sine
from audio_lab.dsp.power import crest_factor_db
from audio_lab.measurements.imd import fit_tones
from audio_lab.units import db_rms


@dataclass(frozen=True)
class MultitoneMeasurement:
    frequencies: tuple[float, ...]
    amplitudes: tuple[float, ...]
    phases: tuple[float, ...]
    levels_dbfs: tuple[float, ...]
    residual_rms: float
    residual_dbfs: float
    crest_db: float
    collisions: tuple[tuple[int, int], ...]
    clock_ratio: float = 1.0
    method: str = "lsq-grid"

    def as_dict(self) -> dict[str, object]:
        return {
            "frequencies": list(self.frequencies),
            "amplitudes": list(self.amplitudes),
            "phases": list(self.phases),
            "levels_dbfs": list(self.levels_dbfs),
            "residual_rms": self.residual_rms,
            "residual_dbfs": self.residual_dbfs,
            "crest_db": self.crest_db,
            "collisions": [list(pair) for pair in self.collisions],
            "clock_ratio": self.clock_ratio,
            "method": self.method,
        }


def _collisions(frequencies: tuple[float, ...], resolution: float) -> tuple[tuple[int, int], ...]:
    result: list[tuple[int, int]] = []
    for i in range(len(frequencies)):
        for j in range(i + 1, len(frequencies)):
            if abs(frequencies[i] - frequencies[j]) <= 2.0 * resolution:
                result.append((i, j))
    return tuple(result)


def measure_multitone(
    x: np.ndarray,
    fs: float,
    frequencies: tuple[float, ...] | list[float],
    *,
    refine_frequencies: bool = True,
) -> MultitoneMeasurement:
    """Fit a known multitone grid and report residual and near-collisions.

    The fit is a joint least-squares solve over all requested frequencies, so a
    strong tone does not bias the amplitude of its neighbours.  ``collisions``
    lists grid pairs closer than two FFT bins; product collisions are not
    silently resolved and must be chosen by the caller.
    """
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size < 8:
        raise ValueError("x must be a 1-D signal with at least 8 samples")
    freqs = tuple(float(f) for f in frequencies)
    if not freqs:
        raise ValueError("at least one frequency is required")
    fs = float(fs)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    if any(not (0.0 < f < fs / 2.0) for f in freqs):
        raise ValueError("all frequencies must be in (0, fs/2)")
    clock_ratio = 1.0
    fit_freqs = freqs
    if refine_frequencies:
        try:
            peak = fit_sine(data, fs)
            nearest = min(freqs, key=lambda f: abs(f - peak.frequency))
            if nearest > 0.0 and peak.residual_rms < np.sqrt(np.mean(data * data)):
                ratio = peak.frequency / nearest
                if 0.999 < ratio < 1.001:
                    clock_ratio = float(ratio)
                    fit_freqs = tuple(float(f * clock_ratio) for f in freqs)
        except Exception:
            pass
    amplitudes, phases, residual = fit_tones(data, fs, freqs)
    if fit_freqs != freqs:
        alt_amps, alt_phases, alt_residual = fit_tones(data, fs, fit_freqs)
        if alt_residual < residual:
            amplitudes, phases, residual = alt_amps, alt_phases, alt_residual
        else:
            clock_ratio = 1.0
            fit_freqs = freqs
    levels = tuple(float(20.0 * np.log10(a)) if a > 0.0 else float("-inf") for a in amplitudes)
    return MultitoneMeasurement(
        frequencies=fit_freqs,
        amplitudes=tuple(float(a) for a in amplitudes),
        phases=tuple(float(p) for p in phases),
        levels_dbfs=levels,
        residual_rms=residual,
        residual_dbfs=float(db_rms(residual)) if residual > 0.0 else float("-inf"),
        crest_db=float(crest_factor_db(data)),
        collisions=_collisions(fit_freqs, fs / float(data.size)),
        clock_ratio=clock_ratio,
    )
