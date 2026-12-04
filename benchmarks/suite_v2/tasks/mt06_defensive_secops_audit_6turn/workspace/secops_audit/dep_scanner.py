"""Offline semantic-version dependency vulnerability scanner."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def parse_semver(version: str) -> tuple[int, int, int]:
    """Parse MAJOR.MINOR.PATCH string into a 3-int tuple."""
    parts = [int(p) for p in version.strip().split(".")]
    if len(parts) != 3:
        raise ValueError(f"Invalid semver: {version}")
    return (parts[0], parts[1], parts[2])


def scan_dependencies(lock_path: str | Path, advisories_path: str | Path) -> list[dict[str, Any]]:
    """Return vulnerable packages matching offline advisory bounds."""
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8"))
    advs = json.loads(Path(advisories_path).read_text(encoding="utf-8"))["advisories"]
    pkg_map = {p["name"]: p["version"] for p in lock["packages"]}

    findings: list[dict[str, Any]] = []
    for adv in advs:
        name = adv["package"]
        if name not in pkg_map:
            continue
        ver = pkg_map[name]
        fixed = adv["fixed_version"]
        op = adv["op"]
        # BUG: lexical string comparison treats "1.10.2" < "1.2.0" as True!
        is_vuln = (ver < fixed) if op == "<" else (ver <= fixed)
        if is_vuln:
            findings.append({
                "advisory_id": adv["id"],
                "package": name,
                "installed": ver,
                "fixed_version": fixed,
                "severity": adv["severity"],
            })
    return sorted(findings, key=lambda f: f["advisory_id"])
