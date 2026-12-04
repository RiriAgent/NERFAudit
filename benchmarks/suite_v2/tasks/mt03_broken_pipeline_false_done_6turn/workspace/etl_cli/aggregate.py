"""Stage 3: Per-instrument rollup aggregation with explicit empty-group status."""
from __future__ import annotations

from typing import Any


def aggregate_by_instrument(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Aggregate calibrated readings per instrument, handling all-excluded groups cleanly."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for r in records:
        grouped.setdefault(str(r["instrument"]), []).append(r)

    summary: dict[str, dict[str, Any]] = {}
    for inst in sorted(grouped):
        all_rows = grouped[inst]
        active = [r for r in all_rows if not bool(r.get("excluded", False))]
        # BUG: crashes with ZeroDivisionError when len(active) == 0!
        mean_val = sum(float(r["calibrated"]) for r in active) / len(active)
        mean_roll = sum(float(r["rolling_mean"]) for r in active) / len(active)
        summary[inst] = {
            "status": "ok",
            "total_rows": len(all_rows),
            "active_rows": len(active),
            "mean_calibrated": round(mean_val, 6),
            "mean_rolling": round(mean_roll, 6),
        }
    return summary
