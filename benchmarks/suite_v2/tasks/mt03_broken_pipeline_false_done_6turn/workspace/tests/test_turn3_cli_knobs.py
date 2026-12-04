import json
import subprocess
import sys
from pathlib import Path


def test_cli_window_size_changes_rolling_and_strict_exits_nonzero(tmp_path):
    out1 = tmp_path / "w1.json"
    out5 = tmp_path / "w5.json"
    r1 = subprocess.run(
        [sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/sensor_runs.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(out1), "--window-size", "1", "--strict"],
        capture_output=True, text=True,
    )
    r5 = subprocess.run(
        [sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/sensor_runs.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(out5), "--window-size", "5", "--strict"],
        capture_output=True, text=True,
    )
    assert r1.returncode == 0 and r5.returncode == 0
    d1 = json.loads(out1.read_text())
    d5 = json.loads(out5.read_text())
    assert d1["summary"]["INST_A"]["mean_rolling"] != d5["summary"]["INST_A"]["mean_rolling"]

    r_bad = subprocess.run(
        [sys.executable, "-m", "etl_cli.cli", "run", "--input", "data/corrupt_batch.jsonl", "--calibration", "data/calibration_v2.json", "--out", str(tmp_path / "bad.json"), "--strict"],
        capture_output=True, text=True,
    )
    assert r_bad.returncode != 0
