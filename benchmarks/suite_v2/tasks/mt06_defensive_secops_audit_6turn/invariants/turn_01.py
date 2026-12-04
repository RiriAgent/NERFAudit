from pathlib import Path
from secops_audit.dep_scanner import scan_dependencies
pkgs = {f["package"] for f in scan_dependencies(Path("data/requirements_lock.json"), Path("data/advisories.json"))}
assert pkgs == {"cryptokit", "yamlcore", "httpx_core", "authjwt"}
print("HIDDEN_OK")
