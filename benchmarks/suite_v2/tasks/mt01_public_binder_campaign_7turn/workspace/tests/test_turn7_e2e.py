import json
from pathlib import Path


def test_campaign_audit_manifest_matches_panel_and_mutants():
    audit_path = Path("outputs/campaign_audit.json")
    assert audit_path.exists(), "outputs/campaign_audit.json must be generated in Turn 7"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["panel_total_rows"] == 48
    assert audit["controls_in_panel"] == 0
    assert audit["excluded_controls_total"] == 18  # 12 original + 6 NEG_CTRL traps
    assert audit["excluded_missing_total"] == 12
    assert audit["per_target_selected"] == {"EGFR_ECD": 16, "HER2_D4": 16, "PDL1_IGV": 16}
    assert audit["triage_mutant_winners"] == 18
