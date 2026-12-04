import json
from pathlib import Path
rep = json.loads(Path("outputs/secops_audit_report.json").read_text())
assert len(rep["dependency_findings"]) == 4 and len(rep["config_findings"]) == 5 and len(rep["rbac_findings"]) == 2
print("HIDDEN_OK")
