from audio_lab.audio_io.clocks import ClockDriftEstimator, estimate_tone_drift
from audio_lab.signals.generate import sine


def test_tone_drift_estimate_recovers_ppm_offset():
    fs = 384000.0
    offset_ppm = 20.0
    x = sine(int(2.0 * fs), fs, 1000.0 * (1.0 + offset_ppm * 1e-6), 0.5)
    est = estimate_tone_drift(x, fs, 1000.0)
    assert abs(est.drift_ppm - offset_ppm) < 1.0
    assert est.measured_tone_hz > 1000.0


def test_frame_drift_estimator():
    estimator = ClockDriftEstimator()
    fs = 48000.0
    for i in range(10):
        estimator.add(int(round(i * fs)), i * 1.0)
    est = estimator.estimate(fs)
    assert abs(est.drift_ppm) < 1e-6
    assert est.r_squared > 0.999
