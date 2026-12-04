import subprocess, sys, tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as td:
    r = subprocess.run([sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/corrupt_batch.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(Path(td)/"x.json"), "--strict"], capture_output=True)
    assert r.returncode != 0
print("HIDDEN_OK")
