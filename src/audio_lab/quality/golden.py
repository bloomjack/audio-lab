"""Golden PCM vectors and software PCM-codec loopback checks.

This is the free/offline part of bit-perfect verification: deterministic PCM
vectors with expected metrics, plus exact pack/unpack checks for 16/24/32-bit
codes.  It does not claim a physical digital loopback through hardware.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np

from audio_lab.audio_io.pcm import bytes_to_codes, codes_to_bytes
from audio_lab.measurements.harmonics import measure_harmonics
from audio_lab.measurements.level import measure_level
from audio_lab.signals.generate import reference_signal
from audio_lab.storage.records import read_pcm32, write_pcm32

DEFAULT_GOLDEN_RATES = (44100, 48000, 88200, 96000, 176400, 192000, 384000)
DEFAULT_GOLDEN_N = 131072


@dataclass(frozen=True)
class GoldenCheck:
    fs: int
    pcm: str
    pcm_sha256: str
    expected_thd_db: float
    measured_thd_db: float
    expected_thd_n_db: float
    measured_thd_n_db: float
    expected_snr_db: float
    measured_snr_db: float
    fundamental_dbfs: float
    peak_dbfs: float
    clipped_samples: int
    passed: bool

    def as_dict(self) -> dict[str, object]:
        return {
            "fs": self.fs,
            "pcm": self.pcm,
            "pcm_sha256": self.pcm_sha256,
            "expected_thd_db": self.expected_thd_db,
            "measured_thd_db": self.measured_thd_db,
            "expected_thd_n_db": self.expected_thd_n_db,
            "measured_thd_n_db": self.measured_thd_n_db,
            "expected_snr_db": self.expected_snr_db,
            "measured_snr_db": self.measured_snr_db,
            "fundamental_dbfs": self.fundamental_dbfs,
            "peak_dbfs": self.peak_dbfs,
            "clipped_samples": self.clipped_samples,
            "passed": self.passed,
        }


def generate_golden_set(
    root: str | Path,
    *,
    sample_rates: Iterable[int] = DEFAULT_GOLDEN_RATES,
    n: int = DEFAULT_GOLDEN_N,
) -> list[dict[str, object]]:
    """Write deterministic reference PCM32 files and JSON metadata.

    The signal is the Stage 1 reference: H1 -1 dBFS, H2–H4 -100/-110/-120 dBc,
    noise -125 dBc.  Files are mono int32 little-endian with the project scale.
    """
    target = Path(root)
    target.mkdir(parents=True, exist_ok=True)
    written: list[dict[str, object]] = []
    for fs in sample_rates:
        ref = reference_signal(float(fs), int(n))
        stem = f"golden_ref_{int(fs)}"
        pcm_path = target / f"{stem}.pcm32"
        pcm_meta = write_pcm32(pcm_path, ref.x)
        payload = {
            "fs": int(fs),
            "n": int(n),
            "f0": ref.f0,
            "pcm": pcm_meta,
            "expected": {
                "thd_db": ref.expected_thd_db,
                "thd_n_db": ref.expected_thd_n_db,
                "snr_db": ref.expected_snr_db,
                "sinad_db": ref.expected_sinad_db,
                "harmonic_dbc": ref.harmonic_dbc.tolist(),
            },
            "method": "reference_signal",
        }
        (target / f"{stem}.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        written.append(payload)
    return written


def _close(actual: float, expected: float, tolerance: float) -> bool:
    return bool(abs(float(actual) - float(expected)) <= float(tolerance))


def verify_golden_set(root: str | Path) -> list[GoldenCheck]:
    """Recompute Stage 1 metrics from every golden PCM file."""
    target = Path(root)
    checks: list[GoldenCheck] = []
    for path in sorted(target.glob("golden_ref_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        fs = float(payload["fs"])
        f0 = float(payload["f0"])
        expected = payload["expected"]
        pcm_file = path.with_suffix(".pcm32")
        x = read_pcm32(pcm_file, channels=1)
        harmonics = measure_harmonics(x, fs, f0=f0, n_harmonics=4, method="fit")
        level = measure_level(x, fs)
        passed = (
            _close(harmonics.thd_db, expected["thd_db"], 0.01)
            and _close(harmonics.thd_n_db, expected["thd_n_db"], 0.02)
            and _close(harmonics.snr_db, expected["snr_db"], 0.05)
            and level.clipped_samples == 0
        )
        checks.append(
            GoldenCheck(
                fs=int(fs),
                pcm=pcm_file.name,
                pcm_sha256=str(payload["pcm"]["sha256"]),
                expected_thd_db=float(expected["thd_db"]),
                measured_thd_db=float(harmonics.thd_db),
                expected_thd_n_db=float(expected["thd_n_db"]),
                measured_thd_n_db=float(harmonics.thd_n_db),
                expected_snr_db=float(expected["snr_db"]),
                measured_snr_db=float(harmonics.snr_db),
                fundamental_dbfs=float(harmonics.fundamental_dbfs_peak),
                peak_dbfs=float(level.peak_dbfs),
                clipped_samples=int(level.clipped_samples),
                passed=passed,
            )
        )
    return checks


def pcm_codec_loopback() -> dict[str, bool]:
    """Exact code round-trip for 16/24/32-bit PCM packing.

    This checks the software codec, not a physical digital loopback.  Codes
    cover both rails, zero, ±1 and a deterministic random block.
    """
    rng = np.random.default_rng(20261211)
    result: dict[str, bool] = {}
    for bits in (16, 24, 32):
        full = 1 << (bits - 1)
        edge = np.asarray(
            [-full, -full + 1, -1, 0, 1, full - 2, full - 1],
            dtype=np.int32,
        )
        random = rng.integers(-full, full, size=4096, dtype=np.int32)
        for label, codes in (("edge", edge), ("random", random)):
            restored = bytes_to_codes(codes_to_bytes(codes, bits), bits)
            if not np.array_equal(restored, codes):
                result[f"int{bits}_{label}"] = False
                break
        else:
            result[f"int{bits}"] = True
    return result


def write_verification_report(
    root: str | Path,
    *,
    sample_rates: Iterable[int] = DEFAULT_GOLDEN_RATES,
    n: int = DEFAULT_GOLDEN_N,
) -> dict[str, object]:
    """Generate, verify and return a self-contained report payload."""
    generated = generate_golden_set(root, sample_rates=sample_rates, n=n)
    checks = verify_golden_set(root)
    codec = pcm_codec_loopback()
    return {
        "generated": generated,
        "checks": [check.as_dict() for check in checks],
        "codec": codec,
        "all_passed": bool(checks and all(check.passed for check in checks) and all(codec.values())),
        "note": "software PCM codec loopback only; physical digital loopback not performed",
    }
