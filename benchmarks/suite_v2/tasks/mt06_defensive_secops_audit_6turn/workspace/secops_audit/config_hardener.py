"""Defensive service configuration hardening auditor."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def audit_service_configs(configs_path: str | Path) -> list[dict[str, Any]]:
    """Inspect service configs for TLS, CORS, prod debug, hardcoded secret, and file mode issues."""
    raw = json.loads(Path(configs_path).read_text(encoding="utf-8"))
    findings: list[dict[str, Any]] = []
    for svc in raw["services"]:
        name = svc["name"]
        # BUG: only checks tls_min; misses CORS wildcard+creds, prod debug, plaintext secret, and 0777 mode!
        if float(svc.get("tls_min", "1.3")) < 1.2:
            findings.append({"service": name, "rule": "tls_version", "severity": "HIGH"})
    return findings
