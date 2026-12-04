from pathlib import Path
from secops_audit.rbac_verifier import audit_rbac_policy
res = audit_rbac_policy(Path("data/rbac_policy.json"))
assert {f["role"] for f in res} == {"readonly_viewer", "support_triage"}
print("HIDDEN_OK")
