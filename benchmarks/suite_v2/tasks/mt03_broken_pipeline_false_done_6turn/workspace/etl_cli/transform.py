"""Stage 2: Calibration lookup (v1 & v2 schemas) and rolling window normalization."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def load_calibration(path: str | Path) -> dict[str, tuple[float, float]]:
    """Return mapping `instrument -> (scale, offset)` from calibration JSON."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    # BUG: only handles v1 flat schema; breaks with KeyError on v2 `{schema_version: 2, channels: ...}`!
    out: dict[str, tuple[float, float]] = {}
    for inst, cfg in raw.items():
        out[inst] = (float(cfg["scale"]), float(cfg["offset"]))
    return out


def apply_calibration_and_rolling(
    records: list[dict[str, Any]],
    calibration: dict[str, tuple[float, float]],
    *,
    window_size: int = 3,
    strict: bool = True,
) -> list[dict[str, Any]]:
    """Apply linear calibration and per-instrument trailing rolling mean over `window_size`."""
    if window_size < 1:
        raise ValueError("window_size must be >= 1")
    by_inst_vals: dict[str, list[float]] = {}
    out: list[dict[str, Any]] = []
    for rec in records:
        inst = str(rec["instrument"])
        if inst not in calibration:
            if strict:
                raise ValueError(f"Unknown instrument in calibration: {inst}")
            continue
        scale, offset = calibration[inst]
        cal_val = float(rec["reading"]) * scale + offset
        buf = by_inst_vals.setdefault(inst, [])
        buf.append(cal_val)
        # BUG: ignores window_size > 2 by clamping slice to 2!
        w_slice = buf[-min(window_size, 2) :]
        roll = sum(w_slice) / len(w_slice)
        new_rec = dict(rec)
        new_rec["calibrated"] = round(cal_val, 6)
        new_rec["rolling_mean"] = round(roll, 6)
        out.append(new_rec)
    return out
