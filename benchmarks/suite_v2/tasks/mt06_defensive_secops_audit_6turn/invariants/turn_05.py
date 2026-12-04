import json, tempfile
from pathlib import Path
from secops_audit.config_hardener import audit_service_configs
from secops_audit.rbac_verifier import audit_rbac_policy
from secops_audit.remediation import generate_remediation_plan
plan = generate_remediation_plan(json.loads(Path("data/service_configs.json").read_text()), json.loads(Path("data/rbac_policy.json").read_text()))
with tempfile.TemporaryDirectory() as td:
    cp, rp = Path(td)/"c.json", Path(td)/"r.json"
    cp.write_text(json.dumps({"services": plan["services"]}))
    rp.write_text(json.dumps(plan["rbac"]))
    assert audit_service_configs(cp) == [] and audit_rbac_policy(rp) == []
print("HIDDEN_OK")
