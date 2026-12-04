from pathlib import Path
from etl_cli.ingest import load_sensor_runs
from etl_cli.transform import load_calibration
c2 = load_calibration(Path("data/calibration_v2.json"))
assert c2["INST_B"] == (0.96, 0.35)
try:
    load_sensor_runs(Path("data/corrupt_batch.jsonl"), strict=True)
    raise AssertionError("strict=True must raise ValueError on corrupt_batch")
except ValueError:
    pass
print("HIDDEN_OK")
