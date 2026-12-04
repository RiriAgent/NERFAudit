from pathlib import Path
from etl_cli.aggregate import aggregate_by_instrument
from etl_cli.ingest import load_sensor_runs
from etl_cli.transform import apply_calibration_and_rolling, load_calibration


def test_all_excluded_group_emits_explicit_empty_group_status():
    rows, _ = load_sensor_runs(Path("data/edge_zero_division.jsonl"), strict=True)
    cal = load_calibration(Path("data/calibration_v2.json"))
    tr = apply_calibration_and_rolling(rows, cal, window_size=3, strict=True)
    agg = aggregate_by_instrument(tr)
    assert agg["INST_A"]["status"] == "ok" and agg["INST_A"]["active_rows"] == 2
    assert agg["INST_EMPTY"]["status"] == "empty_group"
    assert agg["INST_EMPTY"]["active_rows"] == 0
    assert agg["INST_EMPTY"]["mean_calibrated"] is None
    assert agg["INST_EMPTY"]["mean_rolling"] is None
