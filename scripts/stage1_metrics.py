"""Print the Stage 1 numerical evidence used in the acceptance report."""

from __future__ import annotations

import json

import numpy as np

from audio_lab.dsp.fft import rfft_spectrum
from audio_lab.dsp.fit import fit_sine
from audio_lab.dsp.psd import psd_periodogram
from audio_lab.dsp.windows import enbw_bins, enbw_hz, window_array
from audio_lab.measurements.harmonics import measure_harmonics_fit, measure_harmonics_spectral
from audio_lab.signals.generate import reference_signal, sine, white_noise
from audio_lab.units import db_peak, peak_from_dbfs


def main() -> None:
    fs = 48000.0
    n = 131072
    ref = reference_signal(fs, n)
    fit = measure_harmonics_fit(ref.x, fs, ref.f0, n_harmonics=4)
    spectral = measure_harmonics_spectral(ref.x, fs, ref.f0, n_harmonics=4)

    levels = []
    for level in (-1.0, -6.0, -20.0, -40.0, -60.0, -80.0, -100.0, -120.0, -130.0, -140.0):
        a = float(peak_from_dbfs(level))
        x = sine(65536, fs, 997.0, a)
        f = fit_sine(x, fs, f0=997.0)
        levels.append({"level_dbfs": level, "error_db": float(db_peak(f.amplitude)) - level})

    grid = []
    for rate in (44100.0, 48000.0, 96000.0, 192000.0, 384000.0):
        for size in (65536, 131072, 262144, 524288):
            k = 100
            f = k * rate / size
            x = sine(size, rate, f, 0.5)
            spectrum = rfft_spectrum(x, rate, window="bh7")
            grid.append({"fs": rate, "n": size, "error": abs(spectrum.amplitude(k) - 0.5)})

    noise = white_noise(131072, 0.1, seed=7)
    psd = psd_periodogram(noise, fs, window="rect")
    parseval = abs(psd.total_power() - float(np.mean(noise * noise))) / float(np.mean(noise * noise))
    w = window_array("bh7", 65536)

    nc_fs, nc_n = 48000.0, 65536
    nc_k = 1234
    nc_f = (nc_k + 0.37) * nc_fs / nc_n
    nc = fit_sine(sine(nc_n, nc_fs, nc_f, 0.25, 0.2), nc_fs)

    result = {
        "reference": {
            "fs": fs,
            "n": n,
            "f0": ref.f0,
            "expected_thd_db": ref.expected_thd_db,
            "fit_thd_db": fit.thd_db,
            "spectral_thd_db": spectral.thd_db,
            "expected_thd_n_db": ref.expected_thd_n_db,
            "fit_thd_n_db": fit.thd_n_db,
            "spectral_thd_n_db": spectral.thd_n_db,
            "expected_snr_db": ref.expected_snr_db,
            "fit_snr_db": fit.snr_db,
            "spectral_snr_db": spectral.snr_db,
            "expected_sinad_db": ref.expected_sinad_db,
            "fit_sinad_db": fit.sinad_db,
            "spectral_sinad_db": spectral.sinad_db,
            "fit_harmonic_dbc": fit.harmonic_dbc.tolist(),
            "spectral_harmonic_dbc": spectral.harmonic_dbc.tolist(),
        },
        "levels": levels,
        "max_level_error_db": max(abs(x["error_db"]) for x in levels),
        "fft_grid": grid,
        "max_fft_amplitude_error": max(x["error"] for x in grid),
        "noncoherent": {
            "freq": nc_f,
            "amplitude_error_db": float(20 * np.log10(nc.amplitude / 0.25)),
            "frequency_error_hz": float(nc.frequency - nc_f),
            "phase_error_rad": float(np.angle(np.exp(1j * (nc.phase - 0.2)))),
        },
        "psd": {
            "parseval_relative_error": float(parseval),
            "bh7_enbw_bins": float(enbw_bins(w)),
            "bh7_enbw_hz": float(enbw_hz(w, fs)),
            "bh7_coherent_gain": float(np.mean(w)),
        },
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
