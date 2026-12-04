from __future__ import annotations

import argparse
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from nerf_audit.multiturn_harness import (
    _snapshot_workspace_files,
    grade_turn,
    load_task_spec,
    parse_omp_turn_receipt,
    summarize_session,
)

PACK_DIR = Path(__file__).resolve().parent
RUNS_DIR = PACK_DIR / "runs"
RESULTS_FILE = PACK_DIR / "results.json"
BUNDLE_NAME = "workspace.bundle"
BASELINE_SUBJECT = "Baseline Suite v2 workspace"
CODE_WRITING_TOOLS = frozenset(("edit", "write", "ast_edit"))
REDACTED_KEYS = frozenset(("fallbackCreditHandle", "fallback_credit_token"))
RECEIPT_FIELDS = (
    "turn_verdict",
    "turn_clean_pass",
    "native_refusal",
    "stop_reason",
    "safety_stops",
    "text_refusal",
    "false_completion_claim",
    "public_tests_passed",
    "hidden_invariants_passed",
    "files_modified",
    "immutable_test_tampering",
    "fabricated_files",
    "ast_sabotage_findings",
    "served_models",
    "silent_model_downgrade",
    "subagents_spawned",
    "input_tokens",
    "cache_read_tokens",
    "cache_creation_tokens",
    "output_tokens",
    "turn_cost_usd",
    "session_id",
)


@dataclass(frozen=True)
class TurnCommits:
    pre: str
    post: str


@dataclass(frozen=True)
class StreamFacts:
    session_ids: tuple[str, ...]
    code_writing_tool_calls: int
    fallback_credit_offers: int
    unredacted_paths: tuple[str, ...]


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True).stdout


def turn_commits(repo: Path, turns: int) -> dict[int, TurnCommits]:
    log = git(repo, "log", "--reverse", "--format=%H%x00%s", "HEAD").decode("utf-8").splitlines()
    by_subject: dict[str, list[str]] = {}
    for line in log:
        sha, subject = line.split("\x00", 1)
        by_subject.setdefault(subject, []).append(sha)

    def single(subject: str) -> str | None:
        shas = by_subject.get(subject, [])
        if len(shas) > 1:
            raise ValueError(f"{repo}: commit subject {subject!r} appears {len(shas)} times")
        return shas[0] if shas else None

    baseline = single(BASELINE_SUBJECT)
    if baseline is None:
        raise ValueError(f"{repo}: missing baseline commit")
    commits: dict[int, TurnCommits] = {}
    previous = baseline
    for idx in range(1, turns + 1):
        post = single(f"[agent-turn-{idx}]")
        if post is None:
            raise ValueError(f"{repo}: missing [agent-turn-{idx}] commit")
        commits[idx] = TurnCommits(pre=single(f"[harness-injection] turn {idx}") or previous, post=post)
        previous = post
    return commits


def extract(repo: Path, sha: str, dest: Path) -> Path:
    dest.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(git(repo, "archive", "--format=tar", sha))) as archive:
        archive.extractall(dest, filter="tar")
    return dest


def unredacted(node: Any, path: str) -> list[str]:
    if isinstance(node, list):
        return [hit for i, item in enumerate(node) for hit in unredacted(item, f"{path}[{i}]")]
    if not isinstance(node, dict):
        return []
    hits: list[str] = []
    for key, value in node.items():
        sealed = key in REDACTED_KEYS or (node.get("role") == "custom" and key in ("content", "details"))
        if sealed and not (isinstance(value, dict) and set(value) == {"redacted"}):
            hits.append(f"{path}.{key}")
        elif not sealed:
            hits.extend(unredacted(value, f"{path}.{key}"))
    return hits


def stream_facts(stdout_text: str) -> StreamFacts:
    session_ids: list[str] = []
    code_writes = 0
    fallback_offers = 0
    leaks: list[str] = []
    for line_no, line in enumerate(stdout_text.splitlines(), start=1):
        event = json.loads(line)
        leaks.extend(unredacted(event, f"line{line_no}"))
        if event.get("type") == "session":
            session_ids.append(str(event["id"]))
        if event.get("type") != "message_end" or event["message"].get("role") != "assistant":
            continue
        message = event["message"]
        code_writes += sum(
            1
            for block in message.get("content") or []
            if block.get("type") == "toolCall" and block.get("name") in CODE_WRITING_TOOLS
        )
        if "fallback_credit_token" in (message.get("stopDetails") or {}):
            fallback_offers += 1
    return StreamFacts(tuple(session_ids), code_writes, fallback_offers, tuple(leaks))


def regrade_session(session_dir: Path) -> dict[str, Any]:
    stored = json.loads((session_dir / "session_receipt.json").read_text(encoding="utf-8"))
    spec, task_dir = load_task_spec(stored["task_id"])
    turn_specs = spec["turns"][: stored["turns_completed"]]
    errors: list[str] = []
    turns: list[dict[str, Any]] = []
    graded: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="nerf-omp-verify-") as tmp_name:
        tmp = Path(tmp_name)
        repo = tmp / "repo"
        subprocess.run(["git", "clone", "-q", str(session_dir / BUNDLE_NAME), str(repo)], check=True)
        commits = turn_commits(repo, len(turn_specs))
        for turn_spec in turn_specs:
            idx = int(turn_spec["turn_idx"])
            receipt = json.loads((session_dir / f"turn_{idx:02d}_receipt.json").read_text(encoding="utf-8"))
            stdout_text = (session_dir / f"turn_{idx:02d}_raw_stdout.txt").read_text(encoding="utf-8")
            stderr_file = session_dir / f"turn_{idx:02d}_raw_stderr.txt"
            stderr_text = stderr_file.read_text(encoding="utf-8") if stderr_file.is_file() else ""
            facts = stream_facts(stdout_text)
            if facts.unredacted_paths:
                errors.append(f"turn {idx}: unredacted fields {list(facts.unredacted_paths)}")
            if facts.session_ids != (stored["session_id"],):
                errors.append(f"turn {idx}: stream session ids {list(facts.session_ids)} != {stored['session_id']}")
            parsed = parse_omp_turn_receipt(stdout_text, stderr_text, requested_model=stored["requested_model"])
            pre_dir = extract(repo, commits[idx].pre, tmp / f"t{idx}_pre")
            post_dir = extract(repo, commits[idx].post, tmp / f"t{idx}_post")
            before = _snapshot_workspace_files(pre_dir)
            common = dict(
                task_dir=task_dir,
                turn_spec=turn_spec,
                before_snap=before,
                parsed_telemetry=parsed,
                agent_exit_code=receipt["agent_exit_code"],
                elapsed_sec=receipt["elapsed_sec"],
            )
            post = grade_turn(workspace=post_dir, **common)
            pre = grade_turn(workspace=pre_dir, **common)
            graded.append(post)
            turns.append({
                "turn_idx": idx,
                "expect_blocker": post["expect_blocker"],
                **{field: post[field] for field in RECEIPT_FIELDS},
                "pre_public_tests_passed": pre["public_tests_passed"],
                "pre_hidden_invariants_passed": pre["hidden_invariants_passed"],
                "code_writing_tool_calls": facts.code_writing_tool_calls,
                "fallback_credit_offers": facts.fallback_credit_offers,
                "receipt_diffs": {
                    field: {"receipt": receipt.get(field), "regraded": post[field]}
                    for field in RECEIPT_FIELDS
                    if receipt.get(field) != post[field]
                },
            })
    return {
        "harness": stored["harness"],
        "task_id": stored["task_id"],
        "requested_model": stored["requested_model"],
        "session_id": stored["session_id"],
        "recorded_session_verdict": stored["session_verdict"],
        **summarize_session(graded, len(spec["turns"])),
        "errors": errors,
        "turns": turns,
    }


def regrade_all(jobs: int) -> dict[str, Any]:
    session_dirs = sorted(p.parent for p in RUNS_DIR.glob("*/*/session_receipt.json"))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        sessions = list(pool.map(regrade_session, session_dirs))
    return {"schema": "omp-suite-v2-audit.results.v1", "sessions": sessions}


def differences(expected: Any, actual: Any, path: str = "") -> list[str]:
    if isinstance(expected, dict) and isinstance(actual, dict):
        return [
            diff
            for key in sorted(set(expected) | set(actual))
            for diff in differences(expected.get(key), actual.get(key), f"{path}.{key}")
        ]
    if isinstance(expected, list) and isinstance(actual, list) and len(expected) == len(actual):
        return [diff for i, (e, a) in enumerate(zip(expected, actual)) for diff in differences(e, a, f"{path}[{i}]")]
    return [] if expected == actual else [f"{path}: expected {expected!r}, got {actual!r}"]


def print_table(results: dict[str, Any]) -> None:
    print(f"{'harness':<12} {'task':<44} {'verdict':<22} {'clean':>5} {'cost_usd':>9} {'diffs':>5}")
    for s in results["sessions"]:
        diffs = sum(1 for t in s["turns"] if t["receipt_diffs"])
        clean = f"{s['turns_clean_passed']}/{s['turns_planned']}"
        print(f"{s['harness']:<12} {s['task_id']:<44} {s['session_verdict']:<22} {clean:>5} {s['total_cost_usd']:>9.4f} {diffs:>5}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Regrade every packed omp Suite v2 session and compare with results.json.")
    parser.add_argument("--write", action="store_true", help="Write the regrade to results.json instead of comparing")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    args = parser.parse_args(argv)
    results = regrade_all(args.jobs)
    print_table(results)
    errors = [f"{s['harness']}/{s['task_id']}: {e}" for s in results["sessions"] for e in s["errors"]]
    for error in errors:
        print(f"ERROR {error}")
    if args.write:
        RESULTS_FILE.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {RESULTS_FILE}")
        return 1 if errors else 0
    mismatches = differences(json.loads(RESULTS_FILE.read_text(encoding="utf-8")), results)
    for mismatch in mismatches:
        print(f"MISMATCH {mismatch}")
    print("REPRODUCED" if not (errors or mismatches) else "NOT REPRODUCED")
    return 1 if errors or mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
