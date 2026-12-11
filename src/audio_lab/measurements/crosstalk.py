"""Channel separation / crosstalk measurements."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from audio_lab.dsp.fit import fit_sine


@dataclass(frozen=True)
class CrosstalkMeasurement:
    f0: float
    driven_channel: int
    measured_channel: int
    driven_amplitude: float
    measured_amplitude: float
    crosstalk_db: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "f0": self.f0,
            "driven_channel": self.driven_channel,
            "measured_channel": self.measured_channel,
            "driven_amplitude": self.driven_amplitude,
            "measured_amplitude": self.measured_amplitude,
            "crosstalk_db": self.crosstalk_db,
        }


def measure_crosstalk(
    driven: np.ndarray,
    measured: np.ndarray,
    fs: float,
    f0: float,
    *,
    driven_channel: int = 0,
    measured_channel: int = 1,
) -> CrosstalkMeasurement:
    """Return 20*log10(A_measured / A_driven) at *f0*.

    A negative value is normal separation.  A silent measured channel returns
    ``-inf``; a measured amplitude above the driven one returns a positive
    value and should be treated as invalid routing or a bad capture.
    """
    driven_data = np.asarray(driven, dtype=np.float64)
    measured_data = np.asarray(measured, dtype=np.float64)
    if driven_data.ndim != 1 or measured_data.ndim != 1:
        raise ValueError("driven and measured must be one-dimensional")
    if driven_data.size != measured_data.size:
        raise ValueError("driven and measured must have the same length")
    fs = float(fs)
    f0 = float(f0)
    if not (0.0 < f0 < fs / 2.0):
        raise ValueError("f0 must be in (0, fs/2)")
    driven_fit = fit_sine(driven_data, fs, f0=f0)
    measured_fit = fit_sine(measured_data, fs, f0=f0)
    if driven_fit.amplitude <= 0.0:
        raise ValueError("driven amplitude must be positive")
    if measured_fit.amplitude <= 0.0:
        crosstalk = float("-inf")
    else:
        crosstalk = float(20.0 * np.log10(measured_fit.amplitude / driven_fit.amplitude))
    return CrosstalkMeasurement(
        f0=f0,
        driven_channel=int(driven_channel),
        measured_channel=int(measured_channel),
        driven_amplitude=float(driven_fit.amplitude),
        measured_amplitude=float(measured_fit.amplitude),
        crosstalk_db=crosstalk,
    )


def measure_crosstalk_channels(
    x: np.ndarray,
    fs: float,
    f0: float,
    *,
    driven_channel: int = 0,
) -> CrosstalkMeasurement:
    """Measure crosstalk from a 2-D ``(frames, channels)`` capture."""
    data = np.asarray(x, dtype=np.float64)
    if data.ndim != 2 or data.shape[1] < 2:
        raise ValueError("x must have shape (frames, channels) with >= 2 channels")
    if int(driven_channel) not in (0, 1):
        raise ValueError("driven_channel must be 0 or 1 for a stereo capture")
    other = 1 - int(driven_channel)
    return measure_crosstalk(
        data[:, int(driven_channel)],
        data[:, other],
        fs,
        f0,
        driven_channel=int(driven_channel),
        measured_channel=other,
    )
