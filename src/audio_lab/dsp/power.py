"""Time-domain power and level helpers (float64)."""

from __future__ import annotations

import numpy as np

from audio_lab.units import db_rms


def rms(x: np.ndarray) -> float:
    data = np.asarray(x, dtype=np.float64)
    if data.size == 0:
        raise ValueError("empty signal")
    return float(np.sqrt(np.mean(data * data)))


def ac_rms(x: np.ndarray) -> float:
    data = np.asarray(x, dtype=np.float64)
    if data.size == 0:
        raise ValueError("empty signal")
    centered = data - np.mean(data)
    return rms(centered)


def dc(x: np.ndarray) -> float:
    return float(np.mean(np.asarray(x, dtype=np.float64)))


def peak(x: np.ndarray) -> float:
    data = np.asarray(x, dtype=np.float64)
    if data.size == 0:
        raise ValueError("empty signal")
    return float(np.max(np.abs(data)))


def crest_factor_db(x: np.ndarray) -> float:
    value = peak(x)
    level = rms(x)
    if level == 0.0:
        return float("-inf") if value == 0.0 else float("inf")
    return 20.0 * np.log10(value / level)


def clipping_count(x: np.ndarray, limit: float = 1.0) -> int:
    data = np.asarray(x, dtype=np.float64)
    return int(np.count_nonzero(np.abs(data) >= float(limit)))


def clipping_mask(x: np.ndarray, limit: float = 1.0) -> np.ndarray:
    data = np.asarray(x, dtype=np.float64)
    return np.abs(data) >= float(limit)


def rms_dbfs(x: np.ndarray) -> float:
    return float(db_rms(rms(x)))
