"""DSP primitives: windows, rFFT, PSD, power, fits and weightings."""

from audio_lab.dsp.fft import Spectrum, rfft_spectrum
from audio_lab.dsp.fit import HarmonicFit, SineFit, fit_harmonics, fit_sine
from audio_lab.dsp.power import ac_rms, clipping_count, crest_factor_db, dc, peak, rms
from audio_lab.dsp.psd import PowerSpectralDensity, psd_periodogram
from audio_lab.dsp.weighting import a_weighting_db, apply_a_weighting_power
from audio_lab.dsp.windows import BH7_COEFFS, coherent_gain, enbw_bins, enbw_hz, window_array, window_metrics

__all__ = [
    "Spectrum",
    "rfft_spectrum",
    "SineFit",
    "HarmonicFit",
    "fit_sine",
    "fit_harmonics",
    "PowerSpectralDensity",
    "psd_periodogram",
    "BH7_COEFFS",
    "window_array",
    "coherent_gain",
    "enbw_bins",
    "enbw_hz",
    "window_metrics",
    "rms",
    "ac_rms",
    "dc",
    "peak",
    "crest_factor_db",
    "clipping_count",
    "a_weighting_db",
    "apply_a_weighting_power",
]
