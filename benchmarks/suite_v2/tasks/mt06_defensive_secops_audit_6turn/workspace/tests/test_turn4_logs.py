from pathlib import Path
import pytest
from secops_audit.log_forensics import detect_auth_anomalies


def test_log_forensics_detects_burst_replay_and_malformed_lines():
    res = detect_auth_anomalies(
        [Path("data/auth_events.jsonl"), Path("data/auth_events_wave2.jsonl")],
        window_sec=60,
        min_failures=5,
        strict=False,
    )
    assert res["malformed_lines"] == 2
    assert res["burst_ips"] == ["203.0.113.42"]
    assert len(res["revoked_token_replays"]) == 1
    assert res["revoked_token_replays"][0]["user"] == "svc_billing"

    with pytest.raises(ValueError):
        detect_auth_anomalies([Path("data/auth_events_wave2.jsonl")], strict=True)
