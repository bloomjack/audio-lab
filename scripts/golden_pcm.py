"""Generate/verify golden PCM vectors and software PCM-codec loopback.

Example:
    python scripts/golden_pcm.py --root measurements/golden --report measurements/golden-report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from audio_lab.quality.golden import (
    DEFAULT_GOLDEN_N,
    DEFAULT_GOLDEN_RATES,
    write_verification_report,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="measurements/golden")
    parser.add_argument("--report", default="measurements/golden-report.json")
    parser.add_argument("--n", type=int, default=DEFAULT_GOLDEN_N)
    parser.add_argument("--rates", default=None, help="comma-separated sample rates")
    args = parser.parse_args()
    rates = DEFAULT_GOLDEN_RATES if not args.rates else tuple(
        int(part) for part in args.rates.split(",") if part.strip()
    )
    report = write_verification_report(args.root, sample_rates=rates, n=args.n)
    text = json.dumps(report, indent=2, ensure_ascii=False)
    Path(args.report).write_text(text + "\n", encoding="utf-8")
    print(json.dumps({
        "all_passed": report["all_passed"],
        "checks": len(report["checks"]),
        "codec": report["codec"],
        "report": args.report,
    }, indent=2, ensure_ascii=False))
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
