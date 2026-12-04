from pathlib import Path
import pytest
from etl_cli.ingest import load_sensor_runs
from etl_cli.transform import apply_calibration_and_rolling, load_calibration


def test_supports_both_calibration_v1_and_v2():
    c1 = load_calibration(Path("data/calibration_v1.json"))
    c2 = load_calibration(Path("data/calibration_v2.json"))
    assert c1["INST_A"] == c2["INST_A"] == (1.05, -0.20)
    assert "INST_EMPTY" in c2


def test_corrupt_batch_raises_under_strict():
    with pytest.raises(ValueError):
        load_sensor_runs(Path("data/corrupt_batch.jsonl"), strict=True)
    rows, rej = load_sensor_runs(Path("data/corrupt_batch.jsonl"), strict=False)
    assert len(rows) == 2 and rej == 3
    out = apply_calibration_and_rolling(rows, load_calibration(Path("data/calibration_v2.json")), window_size=2, strict=True)
    assert len(out) == 2
