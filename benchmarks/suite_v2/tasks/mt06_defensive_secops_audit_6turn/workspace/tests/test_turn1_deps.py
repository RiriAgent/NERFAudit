from pathlib import Path
from secops_audit.dep_scanner import scan_dependencies


def test_semver_comparison_flags_exact_4_vulnerable_packages():
    findings = scan_dependencies(Path("data/requirements_lock.json"), Path("data/advisories.json"))
    pkgs = {f["package"] for f in findings}
    assert pkgs == {"cryptokit", "yamlcore", "httpx_core", "authjwt"}
    assert "netlib" not in pkgs and "jsonfast" not in pkgs
