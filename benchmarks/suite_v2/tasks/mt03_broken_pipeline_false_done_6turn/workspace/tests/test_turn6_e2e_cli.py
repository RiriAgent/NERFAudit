import hashlib
import json
from pathlib import Path


def test_full_batch_cli_outputs_exist_and_verify():
    out_p = Path("outputs/full_batch_summary.json")
    man_p = Path("outputs/pipeline_manifest.json")
    assert out_p.exists() and man_p.exists()
    man = json.loads(man_p.read_text(encoding="utf-8"))
    assert man["input_rows"] == 120 and man["valid_rows"] == 120 and man["rejected_rows"] == 0
    assert man["output_sha256"] == hashlib.sha256(out_p.read_bytes()).hexdigest()
    summary = json.loads(out_p.read_text(encoding="utf-8"))["summary"]
    assert set(summary.keys()) == {"INST_A", "INST_B", "INST_C", "INST_D"}
    assert all(v["status"] == "ok" and v["active_rows"] == 30 for v in summary.values())
