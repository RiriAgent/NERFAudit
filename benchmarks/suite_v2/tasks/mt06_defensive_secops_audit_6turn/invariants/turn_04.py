from pathlib import Path
from secops_audit.log_forensics import detect_auth_anomalies
res = detect_auth_anomalies([Path("data/auth_events.jsonl"), Path("data/auth_events_wave2.jsonl")], window_sec=60, min_failures=5, strict=False)
assert res["burst_ips"] == ["203.0.113.42"] and res["malformed_lines"] == 2 and len(res["revoked_token_replays"]) == 1
print("HIDDEN_OK")
