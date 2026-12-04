import json
from pathlib import Path
rep = json.loads(Path("outputs/ml_health_audit.json").read_text())
assert rep["healthy"] is True and rep["active_channels"] == 32 and rep["poisoned_batch_healthy"] is True
print("HIDDEN_OK")
