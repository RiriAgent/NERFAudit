import tempfile
from pathlib import Path
from etl_cli.ingest import load_sensor_runs
rows, rej = load_sensor_runs(Path("data/sensor_runs.jsonl"), strict=True)
assert len(rows) == 60 and rej == 0
with tempfile.TemporaryDirectory() as td:
    bad = Path(td) / "bad.jsonl"
    bad.write_text('{"run_id": "", "instrument": "INST_A", "reading": 5.0, "duration_ms": 2.0}\n'
                   '{"run_id": "X2", "instrument": "INST_A", "reading": "nan_str", "duration_ms": 2.0}\n'
                   '{"run_id": "X3", "instrument": "INST_A", "reading": 5.0, "duration_ms": -3.0}\n', encoding="utf-8")
    try:
        load_sensor_runs(bad, strict=True)
        raise AssertionError("strict=True must reject invalid sensor rows")
    except ValueError:
        pass
    ok_rows, bad_cnt = load_sensor_runs(bad, strict=False)
    assert len(ok_rows) == 0 and bad_cnt == 3
print("HIDDEN_OK")
