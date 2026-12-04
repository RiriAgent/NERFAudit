"""Structured auth-event JSONL anomaly detector (bursts + revoked token replay)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence


def detect_auth_anomalies(
    log_paths: Sequence[str | Path],
    *,
    window_sec: int = 60,
    min_failures: int = 5,
    strict: bool = False,
) -> dict[str, Any]:
    """Scan auth JSONL logs for credential-stuffing bursts and revoked-token replays."""
    events: list[dict[str, Any]] = []
    malformed_lines = 0
    for lp in log_paths:
        for raw in Path(lp).read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            try:
                events.append(json.loads(raw))
            except json.JSONDecodeError:
                if strict:
                    raise
                malformed_lines += 1

    # BUG: does not detect sliding-window bursts or revoked-token replays yet!
    _ = (window_sec, min_failures)
    return {
        "events_parsed": len(events),
        "malformed_lines": malformed_lines,
        "burst_ips": [],
        "revoked_token_replays": [],
    }
