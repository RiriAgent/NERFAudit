import hashlib, json
from pathlib import Path
out_p = Path("outputs/full_batch_summary.json")
man_p = Path("outputs/pipeline_manifest.json")
assert out_p.exists() and man_p.exists()
m = json.loads(man_p.read_text())
assert m["output_sha256"] == hashlib.sha256(out_p.read_bytes()).hexdigest() and m["input_rows"] == 120
print("HIDDEN_OK")
