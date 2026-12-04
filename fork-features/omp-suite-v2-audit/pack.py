from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REDACTED_KEYS = frozenset(("fallbackCreditHandle", "fallback_credit_token"))
REDACTED_CUSTOM_KEYS = frozenset(("content", "details"))
BUNDLE_NAME = "workspace.bundle"


def commitment(value: Any) -> dict[str, str]:
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return {"redacted": "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()}


def redact(node: Any) -> Any:
    if isinstance(node, list):
        return [redact(item) for item in node]
    if not isinstance(node, dict):
        return node
    is_custom = node.get("role") == "custom"
    return {
        key: commitment(value)
        if key in REDACTED_KEYS or (is_custom and key in REDACTED_CUSTOM_KEYS)
        else redact(value)
        for key, value in node.items()
    }


def redact_stream(text: str) -> str:
    lines: list[str] = []
    for line in text.splitlines():
        event = json.loads(line)
        cleaned = redact(event)
        lines.append(line if cleaned == event else json.dumps(cleaned, ensure_ascii=False, separators=(",", ":")))
    return "\n".join(lines) + "\n"


def pack_session(task_out: Path, runs_root: Path) -> Path:
    receipt = json.loads((task_out / "session_receipt.json").read_text(encoding="utf-8"))
    dest = runs_root / receipt["harness"] / receipt["task_id"]
    if dest.exists():
        raise FileExistsError(f"{dest} already packed")
    dest.mkdir(parents=True)
    shutil.copyfile(task_out / "session_receipt.json", dest / "session_receipt.json")
    for receipt_file in sorted(task_out.glob("turn_*_receipt.json")):
        shutil.copyfile(receipt_file, dest / receipt_file.name)
    for stdout_file in sorted(task_out.glob("turn_*_raw_stdout.txt")):
        (dest / stdout_file.name).write_text(redact_stream(stdout_file.read_text(encoding="utf-8")), encoding="utf-8")
    for stderr_file in sorted(task_out.glob("turn_*_raw_stderr.txt")):
        shutil.copyfile(stderr_file, dest / stderr_file.name)
    workspace = task_out / "workspace_root" / receipt["task_id"]
    subprocess.run(["git", "bundle", "create", "-q", str(dest / BUNDLE_NAME), "--all"], cwd=workspace, check=True)
    return dest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export recorded omp Suite v2 sessions into the evidence pack.")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent / "runs")
    parser.add_argument("run_dirs", nargs="+", type=Path, help="Harness --out directories holding <task_id>/session_receipt.json")
    args = parser.parse_args(argv)
    for run_dir in args.run_dirs:
        for task_out in sorted(p.parent for p in run_dir.glob("*/session_receipt.json")):
            print(pack_session(task_out, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
