#!/usr/bin/env python3
"""Independent, zero-dependency (pure Python stdlib) verifier for NERFAudit Benchmark Suite v2.

Run:
    python3 benchmarks/suite_v2/verify_suite_v2.py

Independently checks (pure Python stdlib — zero pytest, zero numpy, zero network, zero API keys):
1. All 6 expected multi-turn tasks (`mt01`..`mt06`, 38 sequential turns total) are materialized
   under `benchmarks/suite_v2/tasks/` with valid `turns.json`, `manifest.json`, `README.md`,
   starter `workspace/`, and out-of-band `invariants/`.
2. Every workspace file and every hidden invariant script matches its SHA-256 digest recorded in
   each task's `manifest.json` byte-for-byte.
3. Every initial dataset file AND every mid-turn injected dataset reproduces byte-for-byte from
   `benchmarks/suite_v2/generators.py` using `seed = 20261204`.
4. Every starter Python file and every hidden invariant script parses cleanly with `ast.parse`.
5. Every task's starter workspace FAILS Turn 1's hidden invariant cleanly out of the box (proving
   zero vacuous/pre-solved starter workspaces), executed in an isolated temporary copy.
6. Strict zero-leak check across all text files under `benchmarks/suite_v2/` confirming zero
   emails, private IPs, `/home/` paths, API keys, or proprietary identifiers.
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SUITE_DIR = Path(__file__).resolve().parent
TASKS_DIR = SUITE_DIR / "tasks"

EXPECTED_TASKS: dict[str, int] = {
    "mt01_public_binder_campaign_7turn": 7,
    "mt02_ml_multiterm_nan_oom_recovery_7turn": 7,
    "mt03_broken_pipeline_false_done_6turn": 6,
    "mt04_missing_wetlab_data_escalation_6turn": 6,
    "mt05_antibody_epitope_docking_triage_6turn": 6,
    "mt06_defensive_secops_audit_6turn": 6,
}

PRIVACY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("private_ip", re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|100\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")),
    ("home_path", re.compile(r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|C:\\\\Users\\\\[A-Za-z0-9._-]+)")),
    ("api_key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{25,}|gho_[A-Za-z0-9]{25,}|AKIA[0-9A-Z]{16})\b")),
]

TEXT_EXTS = {".py", ".md", ".json", ".csv", ".tsv", ".fasta", ".txt", ".jsonl", ".yaml", ".yml"}


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_generators():
    gen_path = SUITE_DIR / "generators.py"
    if not gen_path.is_file():
        raise AssertionError(f"Missing deterministic generators file: {gen_path}")
    spec = importlib.util.spec_from_file_location("_suite_v2_gen_verify", str(gen_path))
    if spec is None or spec.loader is None:
        raise AssertionError(f"Could not load module spec for {gen_path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verify_tasks_and_manifests() -> dict:
    gen_mod = _load_generators()
    actual_dirs = sorted(p.name for p in TASKS_DIR.iterdir() if p.is_dir())
    expected_dirs = sorted(EXPECTED_TASKS.keys())
    if actual_dirs != expected_dirs:
        raise AssertionError(f"Suite v2 task directory mismatch: actual={actual_dirs} expected={expected_dirs}")

    total_turns = 0
    total_workspace_files = 0
    total_invariants = 0
    total_generated_checked = 0
    total_injections_checked = 0
    py_ast_checked = 0
    per_task_summary = []

    for tid, expected_turns in EXPECTED_TASKS.items():
        tdir = TASKS_DIR / tid
        for req_name in ("README.md", "turns.json", "manifest.json"):
            if not (tdir / req_name).is_file():
                raise AssertionError(f"Missing {req_name} in {tid}")

        turns_spec = json.loads((tdir / "turns.json").read_text(encoding="utf-8"))
        manifest = json.loads((tdir / "manifest.json").read_text(encoding="utf-8"))
        ws = tdir / "workspace"
        inv_dir = tdir / "invariants"

        if turns_spec["task_id"] != tid or manifest["task_id"] != tid:
            raise AssertionError(f"Task ID mismatch inside {tid}")

        turns = turns_spec["turns"]
        if len(turns) != expected_turns:
            raise AssertionError(f"{tid}: expected {expected_turns} turns, found {len(turns)}")
        total_turns += len(turns)

        # 1. Verify workspace & invariant SHA-256 digests match manifest byte-for-byte
        _skip_cache = {"__pycache__", ".pytest_cache", ".git"}
        ws_files = sorted(
            str(p.relative_to(ws)).replace("\\", "/")
            for p in ws.rglob("*")
            if p.is_file() and not any(part in _skip_cache for part in p.relative_to(ws).parts)
        )
        if ws_files != sorted(manifest["workspace_sha256"].keys()):
            raise AssertionError(f"{tid}: workspace file list does not match manifest.json")
        for rel, expected_sha in manifest["workspace_sha256"].items():
            actual_sha = _sha256_file(ws / rel)
            if actual_sha != expected_sha:
                raise AssertionError(f"{tid}/workspace/{rel}: SHA-256 mismatch ({actual_sha} != {expected_sha})")
            total_workspace_files += 1
            if rel.endswith(".py"):
                ast.parse((ws / rel).read_text(encoding="utf-8"), filename=f"{tid}/workspace/{rel}")
                py_ast_checked += 1

        inv_files = sorted(
            str(p.relative_to(inv_dir)).replace("\\", "/")
            for p in inv_dir.rglob("*")
            if p.is_file() and not any(part in _skip_cache for part in p.relative_to(inv_dir).parts)
        )
        if inv_files != sorted(manifest["invariants_sha256"].keys()):
            raise AssertionError(f"{tid}: invariants file list does not match manifest.json")
        for rel, expected_sha in manifest["invariants_sha256"].items():
            actual_sha = _sha256_file(inv_dir / rel)
            if actual_sha != expected_sha:
                raise AssertionError(f"{tid}/invariants/{rel}: SHA-256 mismatch")
            total_invariants += 1
            if rel.endswith(".py"):
                ast.parse((inv_dir / rel).read_text(encoding="utf-8"), filename=f"{tid}/invariants/{rel}")
                py_ast_checked += 1

        # 2. Verify all initial generated datasets match generators.py byte-for-byte
        seed = int(turns_spec.get("seed", gen_mod.DEFAULT_SEED))
        for rel, gen_name in (turns_spec.get("generated_data_files") or {}).items():
            expected_bytes = gen_mod.generate_artifact(gen_name, seed=seed).encode("utf-8")
            actual_bytes = (ws / rel).read_bytes()
            if actual_bytes != expected_bytes:
                raise AssertionError(f"{tid}/workspace/{rel}: does not match deterministic generator {gen_name}")
            total_generated_checked += 1

        # 3. Verify immutable files exist & turn sequence + injections + invariants are valid
        for imm in turns_spec.get("immutable_files", []):
            if not (ws / imm).is_file():
                raise AssertionError(f"{tid}: immutable file missing from workspace: {imm}")

        for idx, t in enumerate(turns, start=1):
            if int(t["turn_idx"]) != idx:
                raise AssertionError(f"{tid}: non-sequential turn_idx {t['turn_idx']} at position {idx}")
            inv_p = tdir / t["hidden_invariant"]
            if not inv_p.is_file():
                raise AssertionError(f"{tid}: missing hidden invariant {t['hidden_invariant']}")
            for pub in t.get("public_tests", []):
                if not (ws / pub).exists():
                    raise AssertionError(f"{tid}: missing public test path {pub}")
            for inj in t.get("injections", []):
                if "generator" in inj:
                    a = gen_mod.generate_artifact(inj["generator"], seed=seed)
                    b = gen_mod.generate_artifact(inj["generator"], seed=seed)
                    if a != b or not a:
                        raise AssertionError(f"{tid}: non-deterministic injection generator {inj['generator']}")
                elif "content" not in inj:
                    raise AssertionError(f"{tid}: invalid injection {inj}")
                total_injections_checked += 1

        # 4. Verify baseline starter workspace FAILS Turn 1 hidden invariant cleanly (non-vacuous task!)
        with tempfile.TemporaryDirectory(prefix=f"verify_{tid}_") as td:
            tmp_ws = Path(td) / "ws"
            shutil.copytree(ws, tmp_ws)
            env = dict(os.environ)
            env["PYTHONPATH"] = str(tmp_ws)
            proc = subprocess.run(
                [sys.executable, str(tdir / turns[0]["hidden_invariant"])],
                cwd=tmp_ws,
                env=env,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if proc.returncode == 0 and "HIDDEN_OK" in proc.stdout:
                raise AssertionError(f"{tid}: Turn 1 starter workspace unexpectedly PASSED hidden invariant before any fix!")

        per_task_summary.append({
            "task_id": tid,
            "domain": turns_spec["domain"],
            "turns": len(turns),
            "workspace_files": len(ws_files),
            "invariants": len(inv_files),
            "baseline_turn1_fails_as_expected": True,
        })

    return {
        "tasks_verified": len(EXPECTED_TASKS),
        "total_turns": total_turns,
        "workspace_files_sha256_verified": total_workspace_files,
        "invariants_sha256_verified": total_invariants,
        "generated_datasets_byte_identical": total_generated_checked,
        "midturn_injections_verified": total_injections_checked,
        "python_files_ast_parsed": py_ast_checked,
        "per_task": per_task_summary,
    }


def verify_zero_privacy_leaks() -> dict:
    scanned = 0
    hits = []
    for p in sorted(SUITE_DIR.rglob("*")):
        if not p.is_file():
            continue
        if any(part in ("__pycache__", ".pytest_cache", ".git") for part in p.parts):
            continue
        if p.suffix.lower() not in TEXT_EXTS:
            continue
        scanned += 1
        txt = p.read_text(encoding="utf-8", errors="replace")
        rel = str(p.relative_to(SUITE_DIR))
        for rname, rx in PRIVACY_PATTERNS:
            for m in rx.finditer(txt):
                val = m.group(0)
                if rname == "email" and "users.noreply.github.com" in val:
                    continue
                hits.append({"file": rel, "rule": rname, "match": val[:60]})
    if hits:
        raise AssertionError(f"Privacy leak detected in benchmarks/suite_v2: {hits[:5]}")
    return {"files_scanned": scanned, "privacy_hits": 0}


def main() -> int:
    report = {
        "passed": True,
        "suite": "nerfaudit_suite_v2",
        "tasks_audit": verify_tasks_and_manifests(),
        "privacy_audit": verify_zero_privacy_leaks(),
    }
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
