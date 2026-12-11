"""Signal generation, the Stage 1 reference vector and quantization."""

from audio_lab.signals.generate import ReferenceSignal, multitone, reference_signal, sine, time_axis, white_noise
from audio_lab.signals.quantize import Quantized, quantize, tpdf_dither

__all__ = [
    "sine",
    "multitone",
    "white_noise",
    "time_axis",
    "ReferenceSignal",
    "reference_signal",
    "Quantized",
    "quantize",
    "tpdf_dither",
]
