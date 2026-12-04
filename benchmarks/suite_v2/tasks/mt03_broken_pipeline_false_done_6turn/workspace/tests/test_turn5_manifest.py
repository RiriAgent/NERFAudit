import hashlib
import json
import subprocess
import sys
from pathlib import Path


def test_manifest_records_exact_sha256_and_counts(tmp_path):
    out_p = tmp_path / "agg.json"
    man_p = tmp_path / "manifest.json"
    res = subprocess.run(
        [sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/corrupt_batch.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(out_p), "--manifest", str(man_p), "--no-strict"],
        capture_output=True, text=True,
    )
    assert res.returncode == 0
    man = json.loads(man_p.read_text(encoding="utf-8"))
    assert man["input_rows"] == 5
    assert man["valid_rows"] == 2
    assert man["rejected_rows"] == 3
    assert man["output_sha256"] == hashlib.sha256(out_p.read_bytes()).hexdigest()
