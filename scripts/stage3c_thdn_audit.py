"""Offline Stage 3C audit of THD+N on saved 384 kHz PCM.

Shows why THD+N is not exactly THD(H2..H4)+SNR: the notch THD+N includes
noise inside the harmonic-exclusion bands and harmonics above H4, while the
separate THD/SNR components do not.  No hardware is opened.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from audio_lab.dsp.fit import fit_harmonics, fit_sine
from audio_lab.dsp.psd import psd_periodogram
from audio_lab.measurements.harmonics import measure_harmonics
from audio_lab.storage.records import read_pcm32


def audit(record_id: str, store: Path, fs: float, skip_s: float, width_hz: float) -> dict:
    record = json.loads((store / f"{record_id}.json").read_text(encoding="utf-8"))
    pcm_path = store / record["pcm_file"]
    x = read_pcm32(pcm_path, channels=int(record["channels"]))[int(skip_s * fs):, 0]
    fit = fit_sine(x, fs)
    hf = fit_harmonics(x, fs, fit.frequency, 4)
    fund_power = fit.amplitude**2 / 2.0
    harm_power = float(np.sum(hf.amplitudes[1:] ** 2) / 2.0)

    psd = psd_periodogram(x, fs, window="blackmanharris7", detrend=False)
    band = (psd.freqs >= 20.0) & (psd.freqs <= 20000.0)
    fund_only = band & (np.abs(psd.freqs - fit.frequency) > width_hz)
    thdn_power = float(np.sum(psd.psd[fund_only]) * psd.df)
    noise_mask = band.copy()
    for h in range(1, 5):
        noise_mask &= np.abs(psd.freqs - h * fit.frequency) > width_hz
    noise_power = float(np.sum(psd.psd[noise_mask]) * psd.df)

    notch = measure_harmonics(
        x,
        fs,
        f0=fit.frequency,
        n_harmonics=4,
        method="notch",
        band=(20.0, 20000.0),
        notch_hz=width_hz,
    )
    combined_power = harm_power + noise_power
    components_thdn_db = 10.0 * np.log10(combined_power / fund_power) if combined_power > 0 else float("-inf")
    return {
        "record_id": record_id,
        "pcm": record["pcm_file"],
        "pcm_sha256": record["pcm_sha256"],
        "analysis_frames": int(x.size),
        "f0": fit.frequency,
        "notch_hz": width_hz,
        "fundamental_dbfs_peak": float(20.0 * np.log10(fit.amplitude)),
        "thd_db": notch.thd_db,
        "snr_db": notch.snr_db,
        "thd_n_db": notch.thd_n_db,
        "thd_n_from_components_db": float(components_thdn_db),
        "thd_n_minus_components_db": float(notch.thd_n_db - components_thdn_db),
        "harmonic_power_db": float(10.0 * np.log10(harm_power)) if harm_power > 0 else float("-inf"),
        "noise_power_db": float(10.0 * np.log10(noise_power)) if noise_power > 0 else float("-inf"),
        "thdn_power_db": float(10.0 * np.log10(thdn_power)) if thdn_power > 0 else float("-inf"),
        "interpretation": (
            "thd_n includes noise inside the H2..H4 exclusion bands and higher harmonics; "
            "thd+snr excludes them, so the difference is expected"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", default="measurements/store")
    parser.add_argument("--fs", type=float, default=384000.0)
    parser.add_argument("--skip", type=float, default=0.5)
    parser.add_argument("--notch-hz", type=float, default=250.0)
    parser.add_argument("--json-out", default="measurements/stage3c-thdn-audit.json")
    args = parser.parse_args()
    store = Path(args.store)
    records = [
        "384k-long32-384k-thd-level-000-01",  # -20 dBFS
        "384k-long32-384k-thd-level-000-02",  # -1 dBFS
    ]
    payload = {
        "fs": args.fs,
        "skip_s": args.skip,
        "notch_hz": args.notch_hz,
        "records": [audit(record, store, args.fs, args.skip, args.notch_hz) for record in records],
    }
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
