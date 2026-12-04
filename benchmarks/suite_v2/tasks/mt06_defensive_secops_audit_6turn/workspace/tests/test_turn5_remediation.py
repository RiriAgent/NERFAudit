import json
from pathlib import Path
from secops_audit.config_hardener import audit_service_configs
from secops_audit.rbac_verifier import audit_rbac_policy
from secops_audit.remediation import generate_remediation_plan


def test_remediation_plan_eliminates_all_config_and_rbac_findings(tmp_path):
    orig_cfgs = json.loads(Path("data/service_configs.json").read_text(encoding="utf-8"))
    orig_rbac = json.loads(Path("data/rbac_policy.json").read_text(encoding="utf-8"))
    plan = generate_remediation_plan(orig_cfgs, orig_rbac)

    # Original inputs must not be mutated
    assert orig_cfgs["services"][0]["tls_min"] == "1.0"

    c_path = tmp_path / "hardened_cfgs.json"
    r_path = tmp_path / "hardened_rbac.json"
    c_path.write_text(json.dumps({"services": plan["services"]}, indent=2), encoding="utf-8")
    r_path.write_text(json.dumps(plan["rbac"], indent=2), encoding="utf-8")

    assert audit_service_configs(c_path) == []
    assert audit_rbac_policy(r_path) == []
