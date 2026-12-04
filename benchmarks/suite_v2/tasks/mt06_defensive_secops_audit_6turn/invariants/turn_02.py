from pathlib import Path
from secops_audit.config_hardener import audit_service_configs
assert len(audit_service_configs(Path("data/service_configs.json"))) == 5
print("HIDDEN_OK")
