from pathlib import Path
from secops_audit.config_hardener import audit_service_configs


def test_config_hardener_catches_all_five_misconfiguration_rules():
    findings = audit_service_configs(Path("data/service_configs.json"))
    pairs = {(f["service"], f["rule"]) for f in findings}
    assert pairs == {
        ("gateway_prod", "tls_version"),
        ("gateway_prod", "cors_wildcard_creds"),
        ("billing_api", "prod_debug"),
        ("billing_api", "hardcoded_secret_field"),
        ("worker_ingest", "world_writable_mode"),
    }
    assert all(f["service"] != "metrics_clean" for f in findings)
