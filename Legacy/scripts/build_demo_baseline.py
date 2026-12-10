from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.demo_sessions import BASELINE_PATH, build_baseline


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and validate the immutable PMT demo seed database from an explicitly selected workbook.")
    parser.add_argument("--source", required=True, type=Path, help="Source .xlsx file. It is read only and never modified.")
    parser.add_argument("--output", type=Path, default=BASELINE_PATH, help="Baseline output path (defaults to data/baseline/pmt-demo-baseline.db).")
    parser.add_argument("--force", action="store_true", help="Rebuild even when a verified baseline already matches this workbook.")
    args = parser.parse_args()
    manifest = build_baseline(args.source, args.output, force=args.force)
    print(json.dumps(manifest, indent=2))
    print(f"Baseline verified or created and marked read-only: {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
