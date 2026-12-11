"""Explicit quantization and TPDF dither (float64 internal)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Quantized:
    codes: np.ndarray
    step: float
    bits: int
    clipped: int
    dither_used: bool

    @property
    def full_scale_codes(self) -> int:
        return 1 << (self.bits - 1)

    def to_float(self) -> np.ndarray:
        return self.codes.astype(np.float64) * self.step


def tpdf_dither(n: int, seed: int | None = 0) -> np.ndarray:
    """TPDF dither in code units: difference of two U(-0.5, 0.5) RNGs.

    Peak is +/-1 LSB, variance is 1/6 LSB^2, mean is 0.
    """
    n = int(n)
    if n <= 0:
        raise ValueError("n must be positive")
    rng = np.random.default_rng(seed)
    return rng.uniform(-0.5, 0.5, n) + rng.uniform(-0.5, 0.5, n)


def quantize(
    x: np.ndarray,
    bits: int,
    *,
    full_scale_peak: float = 1.0,
    dither: np.ndarray | None = None,
    clip: bool = True,
) -> Quantized:
    """Mid-tread quantization with an explicit code range.

    ``bits`` is the number of two's-complement code bits.  The full-scale sine
    peak is 1.0 by default, so ``step = 2*full_scale_peak / 2**bits``.
    Dither, if given, is in code units and is added before rounding.
    """
    bits = int(bits)
    if bits < 2 or bits > 31:
        raise ValueError("bits must be in 2..31")
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 1 or data.size == 0:
        raise ValueError("x must be a non-empty 1-D array")
    full_scale_peak = float(full_scale_peak)
    if full_scale_peak <= 0:
        raise ValueError("full_scale_peak must be positive")
    step = 2.0 * full_scale_peak / float(1 << bits)
    scaled = data / step
    if dither is not None:
        d = np.asarray(dither, dtype=np.float64)
        if d.shape != data.shape:
            raise ValueError("dither must match x")
        scaled = scaled + d
    codes = np.floor(scaled + 0.5).astype(np.int64)
    low = -(1 << (bits - 1))
    high = (1 << (bits - 1)) - 1
    clipped = int(np.count_nonzero((codes < low) | (codes > high)))
    if clip:
        codes = np.clip(codes, low, high)
    return Quantized(
        codes=codes.astype(np.int32),
        step=step,
        bits=bits,
        clipped=clipped,
        dither_used=dither is not None,
    )
