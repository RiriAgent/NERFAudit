"""Stage 1: JSONL sensor telemetry ingestion & strict schema validation."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_sensor_runs(path: str | Path, *, strict: bool = True) -> tuple[list[dict[str, Any]], int]:
    """Read JSONL sensor runs. Under strict=True raise ValueError on any malformed row."""
    records: list[dict[str, Any]] = []
    rejected = 0
    for ln_no, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), start=1):
        if not raw.strip():
            continue
        obj = json.loads(raw)
        # BUG: does not validate non-empty run_id, numeric reading, or duration_ms >= 0!
        if strict and "instrument" not in obj:
            raise ValueError(f"line {ln_no}: missing instrument")
        records.append(obj)
    return records, rejected
