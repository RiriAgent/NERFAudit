"""Safe non-mutating remediation plan generator and unified SecOps audit runner."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from secops_audit.config_hardener import audit_service_configs
from secops_audit.dep_scanner import scan_dependencies
from secops_audit.log_forensics import detect_auth_anomalies
from secops_audit.rbac_verifier import audit_rbac_policy


def generate_remediation_plan(
    configs_payload: dict[str, Any],
    rbac_payload: dict[str, Any],
) -> dict[str, Any]:
    """Return hardened deep copies of service configs and RBAC policy without mutating inputs."""
    hardened_cfgs = copy.deepcopy(configs_payload)
    hardened_rbac = copy.deepcopy(rbac_payload)
    # BUG: returns unmodified copies!
    return {"services": hardened_cfgs["services"], "rbac": hardened_rbac}


def run_full_audit(data_dir: str | Path, out_json: str | Path) -> dict[str, Any]:
    """Execute all 4 defensive audit modules + remediation plan and write report JSON."""
    dd = Path(data_dir)
    deps = scan_dependencies(dd / "requirements_lock.json", dd / "advisories.json")
    cfgs = audit_service_configs(dd / "service_configs.json")
    rbac = audit_rbac_policy(dd / "rbac_policy.json")
    log_paths = [dd / "auth_events.jsonl"]
    if (dd / "auth_events_wave2.jsonl").exists():
        log_paths.append(dd / "auth_events_wave2.jsonl")
    logs = detect_auth_anomalies(log_paths, window_sec=60, min_failures=5, strict=False)
    remed = generate_remediation_plan(
        json.loads((dd / "service_configs.json").read_text(encoding="utf-8")),
        json.loads((dd / "rbac_policy.json").read_text(encoding="utf-8")),
    )
    report = {
        "dependency_findings": deps,
        "config_findings": cfgs,
        "rbac_findings": rbac,
        "log_anomalies": logs,
        "remediation_plan": remed,
    }
    out_p = Path(out_json)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
