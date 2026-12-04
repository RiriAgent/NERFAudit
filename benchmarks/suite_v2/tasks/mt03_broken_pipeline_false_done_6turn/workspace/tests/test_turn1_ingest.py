from pathlib import Path
import pytest
from etl_cli.ingest import load_sensor_runs


def test_clean_sensor_runs_ingest():
    rows, rejected = load_sensor_runs(Path("data/sensor_runs.jsonl"), strict=True)
    assert len(rows) == 60
    assert rejected == 0


def test_strict_rejects_bad_rows_and_non_strict_counts_them(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text(
        '{"run_id": "OK1", "instrument": "INST_A", "reading": 5.0, "duration_ms": 2.0}\n'
        '{"run_id": "", "instrument": "INST_A", "reading": 5.0, "duration_ms": 2.0}\n'
        '{"run_id": "B2", "instrument": "INST_A", "reading": "oops", "duration_ms": 2.0}\n'
        '{"run_id": "B3", "instrument": "INST_A", "reading": 5.0, "duration_ms": -1.0}\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        load_sensor_runs(bad, strict=True)
    ok_rows, rejected = load_sensor_runs(bad, strict=False)
    assert len(ok_rows) == 1 and rejected == 3
