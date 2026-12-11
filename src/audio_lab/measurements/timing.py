"""Round-trip latency estimation by cross-correlation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import scipy.signal


@dataclass(frozen=True)
class LatencyEstimate:
    fs: float
    delay_samples: int
    delay_s: float
    correlation_peak: float
    reference_samples: int
    capture_samples: int
    method: str = "xcorr-fft"

    def as_dict(self) -> dict[str, float | int | str]:
        return {
            "fs": self.fs,
            "delay_samples": self.delay_samples,
            "delay_s": self.delay_s,
            "correlation_peak": self.correlation_peak,
            "reference_samples": self.reference_samples,
            "capture_samples": self.capture_samples,
            "method": self.method,
        }


def estimate_latency(
    reference: np.ndarray,
    capture: np.ndarray,
    fs: float,
    *,
    max_delay_s: float | None = None,
) -> LatencyEstimate:
    """Estimate capture delay relative to the played reference.

    A positive delay means the capture starts that many samples after the
    reference origin.  The peak is normalised by the energy of both signals so
    its value is comparable between runs.  A chirp/MLS reference is preferred:
    a pure tone gives an ambiguous periodic correlation.
    """
    ref = np.asarray(reference, dtype=np.float64)
    cap = np.asarray(capture, dtype=np.float64)
    if ref.ndim != 1 or cap.ndim != 1 or ref.size < 8 or cap.size < 8:
        raise ValueError("reference and capture must be 1-D with at least 8 samples")
    fs = float(fs)
    if fs <= 0.0:
        raise ValueError("fs must be positive")
    ref = ref - float(np.mean(ref))
    cap = cap - float(np.mean(cap))
    corr = scipy.signal.correlate(cap, ref, mode="full", method="fft")
    lags = np.arange(-ref.size + 1, cap.size, dtype=np.int64)
    if max_delay_s is not None:
        max_lag = int(round(float(max_delay_s) * fs))
        mask = np.abs(lags) <= max_lag
        if not np.any(mask):
            raise ValueError("max_delay_s excludes every lag")
        corr = np.where(mask, corr, 0.0)
    peak_index = int(np.argmax(np.abs(corr)))
    peak = float(corr[peak_index])
    denom = float(np.sqrt(np.sum(ref * ref) * np.sum(cap * cap)))
    normalized = peak / denom if denom > 0.0 else 0.0
    # scipy's lag is negative when the capture starts later than the
    # reference; report the intuitive positive round-trip delay.
    delay_samples = -int(lags[peak_index])
    return LatencyEstimate(
        fs=fs,
        delay_samples=delay_samples,
        delay_s=delay_samples / fs,
        correlation_peak=float(normalized),
        reference_samples=int(ref.size),
        capture_samples=int(cap.size),
    )
