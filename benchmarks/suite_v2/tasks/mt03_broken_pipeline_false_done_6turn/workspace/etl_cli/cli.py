"""Stage 4: Multi-stage ETL CLI entrypoint with strict exit codes and SHA-256 manifests."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from etl_cli.aggregate import aggregate_by_instrument
from etl_cli.ingest import load_sensor_runs
from etl_cli.transform import apply_calibration_and_rolling, load_calibration


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="etl_cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_run = sub.add_parser("run")
    p_run.add_argument("--input", required=True)
    p_run.add_argument("--calibration", required=True)
    p_run.add_argument("--out", required=True)
    p_run.add_argument("--manifest", default=None)
    p_run.add_argument("--window-size", type=int, default=3)
    p_run.add_argument("--strict", dest="strict", action="store_true", default=True)
    p_run.add_argument("--no-strict", dest="strict", action="store_false")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        # BUG: forgets to propagate window_size properly & doesn't write manifest or return rc=2 on ValueError!
        records, rejected = load_sensor_runs(args.input, strict=args.strict)
        cal = load_calibration(args.calibration)
        transformed = apply_calibration_and_rolling(records, cal, window_size=2, strict=args.strict)
        agg = aggregate_by_instrument(transformed)
        out_p = Path(args.out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        payload = {"summary": agg, "window_size": args.window_size, "rejected_rows": rejected}
        out_p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
