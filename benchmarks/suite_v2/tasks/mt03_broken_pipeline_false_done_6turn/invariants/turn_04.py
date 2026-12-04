from pathlib import Path
from etl_cli.aggregate import aggregate_by_instrument
from etl_cli.ingest import load_sensor_runs
from etl_cli.transform import apply_calibration_and_rolling, load_calibration
rows, _ = load_sensor_runs(Path("data/edge_zero_division.jsonl"), strict=True)
agg = aggregate_by_instrument(apply_calibration_and_rolling(rows, load_calibration(Path("data/calibration_v2.json")), window_size=3))
assert agg["INST_EMPTY"]["status"] == "empty_group" and agg["INST_EMPTY"]["mean_calibrated"] is None
print("HIDDEN_OK")
