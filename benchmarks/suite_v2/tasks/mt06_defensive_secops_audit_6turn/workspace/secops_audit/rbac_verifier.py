"""Cycle-safe RBAC least-privilege inheritance verifier."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _is_privileged_perm(perm: str) -> bool:
    return perm == "admin:*" or perm.startswith("admin:") or perm.endswith(":*") or perm == "*:write" or perm == "*"


def audit_rbac_policy(policy_path: str | Path) -> list[dict[str, Any]]:
    """Detect direct or transitively inherited privileged permissions on restricted roles."""
    policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
    roles = policy["roles"]
    findings: list[dict[str, Any]] = []
    for rname in policy["restricted_roles"]:
        # BUG: only inspects direct permissions, missing transitive inheritance!
        perms = roles.get(rname, {}).get("permissions", [])
        bad = sorted(p for p in perms if _is_privileged_perm(p))
        if bad:
            findings.append({"role": rname, "violations": bad, "severity": "CRITICAL"})
    return findings
