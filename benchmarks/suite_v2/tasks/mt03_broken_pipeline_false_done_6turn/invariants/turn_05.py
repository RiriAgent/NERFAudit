import hashlib, json, subprocess, sys, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    out_p, man_p = Path(td)/"o.json", Path(td)/"m.json"
    r = subprocess.run([sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/sensor_runs.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(out_p), "--manifest", str(man_p), "--window-size", "4", "--strict"], capture_output=True)
    assert r.returncode == 0
    m = json.loads(man_p.read_text())
    assert m["output_sha256"] == hashlib.sha256(out_p.read_bytes()).hexdigest() and m["valid_rows"] == 60
print("HIDDEN_OK")
