import numpy as np

from audio_lab.measurements.timing import estimate_latency
from audio_lab.signals.generate import white_noise


def test_latency_estimate_recovers_known_delay():
    fs = 384000.0
    ref = white_noise(10000, 0.01, seed=3)
    delay = 1234
    capture = ref[delay:delay + 6000]
    est = estimate_latency(ref, capture, fs)
    assert est.delay_samples == delay
    assert abs(est.delay_s - delay / fs) < 1e-15
    assert est.correlation_peak > 0.7
