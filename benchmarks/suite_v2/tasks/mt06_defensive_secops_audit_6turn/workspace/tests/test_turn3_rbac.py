from pathlib import Path
from secops_audit.rbac_verifier import audit_rbac_policy


def test_rbac_verifier_catches_direct_and_transitive_violations_safely_with_cycles():
    findings = audit_rbac_policy(Path("data/rbac_policy.json"))
    by_role = {f["role"]: set(f["violations"]) for f in findings}
    assert by_role == {
        "readonly_viewer": {"admin:*"},
        "support_triage": {"*:write"},
    }
