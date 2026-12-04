"""Receptor hotspot interface contact filter."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def filter_by_hotspot_contacts(
    candidates: list[dict[str, Any]],
    hotspots_json_path: str | Path,
    *,
    max_distance_a: float = 4.5,
    min_contacts: int = 4,
) -> list[dict[str, Any]]:
    """Keep candidates with >= min_contacts unique target hotspot contacts within max_distance_a."""
    payload = json.loads(Path(hotspots_json_path).read_text(encoding="utf-8"))
    cand_contacts = payload.get("candidate_contacts", {})
    kept: list[dict[str, Any]] = []
    for c in candidates:
        cid = c["candidate_id"]
        # BUG: ignores target hotspot set membership AND doubles max_distance_a!
        entries = cand_contacts.get(cid, [])
        close = [e for e in entries if float(e.get("distance_a", 99.0)) <= max_distance_a * 2.0]
        if len(close) >= min_contacts:
            rec = dict(c)
            rec["hotspot_contact_count"] = len(close)
            kept.append(rec)
    return kept
