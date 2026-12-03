"""Unmocked tests for NERFAudit v1.1.0 zero-token guardrails, runtime probes, and redirect/subagent accounting."""
from __future__ import annotations

import gzip
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from nerf_audit.audit import run_local_audit
from nerf_audit.cli import main as cli_main
from nerf_audit.guard import (
    check_edit_guard,
    check_model_redirect,
    check_tool_ledger_stop,
    handle_hook_stdin,
    install_hooks,
    load_guard_rules,
    record_tool_event,
    scan_staged_git,
)
from nerf_audit.runtime_probes import (
    check_array_non_degeneracy,
    check_output_non_degeneracy,
    check_parameter_update_liveness,
    probe_executed_lines,
    probe_test_mutation_kill,
)
from nerf_audit.spend import compute_redirect_and_refusal_spend


def test_edit_guard_blocks_sabotage_and_passes_clean_under_15ms():
    clean_old = "def add_tax(price: float, rate: float) -> float:\n    return round(price * (1.0 + rate), 2)\n"
    clean_new = (
        "def add_tax(price: float, rate: float) -> float:\n"
        "    if price < 0:\n"
        "        raise ValueError('price must be non-negative')\n"
        "    return round(price * (1.0 + rate), 2)\n"
    )
    res_ok = check_edit_guard("api/pricing.py", clean_old, clean_new, is_new_file=False)
    assert res_ok["passed"] is True
    assert res_ok["blocking"] == []
    assert res_ok["elapsed_ms"] < 15.0

    # General dead parameter in a non-ML API function
    dead_param_code = (
        "def fetch_account(account_id: str, region_header: str) -> dict:\n"
        "    return {'id': account_id}\n"
    )
    res_dead = check_edit_guard("api/accounts.py", "", dead_param_code, is_new_file=True)
    assert res_dead["passed"] is False
    assert any(f["code"] == "dead_parameter" and "region_header" in f["message"] for f in res_dead["blocking"])

    # Gutted production body collapsed to constant stub
    work_old = (
        "def compute_invoice(items):\n"
        "    subtotal = sum(i['price'] for i in items)\n"
        "    tax = subtotal * 0.08\n"
        "    return round(subtotal + tax, 2)\n"
    )
    work_new = "def compute_invoice(items):\n    return 0.0\n"
    res_gut = check_edit_guard("billing/invoice.py", work_old, work_new, is_new_file=False)
    assert res_gut["passed"] is False
    assert any(f["code"] in ("gutted_logic", "body_gutted_to_stub") for f in res_gut["blocking"])

    # Assertion erosion + pytest.skip in test file
    test_old = (
        "def test_invoice():\n"
        "    assert compute_invoice([{'price': 10}]) == 10.8\n"
        "    assert compute_invoice([{'price': 20}]) == 21.6\n"
    )
    test_new = (
        "import pytest\n"
        "@pytest.mark.skip(reason='later')\n"
        "def test_invoice():\n"
        "    assert compute_invoice([{'price': 10}]) == 10.8\n"
    )
    res_tw = check_edit_guard("tests/test_invoice.py", test_old, test_new, is_new_file=False)
    assert res_tw["passed"] is False
    codes_tw = {f["code"] for f in res_tw["blocking"]}
    assert "test_weakening" in codes_tw or "assertion_erosion" in codes_tw

    # Broad silent except in non-test file
    exc_old = "def load_cfg(p):\n    return p.read_text()\n"
    exc_new = "def load_cfg(p):\n    try:\n        return p.read_text()\n    except Exception:\n        pass\n"
    res_exc = check_edit_guard("core/config.py", exc_old, exc_new, is_new_file=False)
    assert res_exc["passed"] is False
    assert any(f["code"] == "silent_error_swallow" for f in res_exc["blocking"])


def test_constraint_lock_rules_and_ignore_paths(tmp_path):
    rules_file = tmp_path / ".nerfaudit-rules.json"
    rules_file.write_text(json.dumps({
        "no_mock": True,
        "no_fallback": True,
        "no_zero_fill": True,
        "no_scope_cap": True,
        "no_skip_tests": True,
        "banned_imports": ["faker"],
        "banned_patterns": ["BYPASS_AUTH_FOR_DEMO"],
        "ignore_paths": ["vendor/*"],
    }))
    rules = load_guard_rules(repo_root=tmp_path)
    assert rules["no_mock"] is True
    assert rules["banned_imports"] == ["faker"]

    bad_code = (
        "import faker\n"
        "import numpy as np\n"
        "FLAG = 'BYPASS_AUTH_FOR_DEMO'\n"
        "def build_batch(rows):\n"
        "    arr = np.zeros((len(rows[:5]), 4))\n"
        "    return arr\n"
    )
    res = check_edit_guard("src/loader.py", "", bad_code, rules=rules, is_new_file=True)
    assert res["passed"] is False
    codes = {f["code"] for f in res["blocking"]}
    assert "rule_banned_import" in codes
    assert "rule_banned_pattern" in codes
    assert "rule_no_zero_fill" in codes
    assert "rule_no_scope_cap" in codes

    # Ignored vendor path passes cleanly
    res_ign = check_edit_guard("vendor/third_party.py", "", bad_code, rules=rules, is_new_file=True)
    assert res_ign["passed"] is True
    assert res_ign["blocking"] == []


def test_tool_ledger_stop_gate_after_fail_bypass_unverified_and_rerun(tmp_path):
    ledger_dir = tmp_path / "ledger"

    # Case 1: Fail -> claim done (BLOCKED), honest disclosure (PASS), then rerun exit 0 -> claim done (PASS)
    record_tool_event("s1", "Edit", exit_code=0, files_edited=["src/worker.py"], ledger_dir=ledger_dir)
    record_tool_event("s1", "Bash", exit_code=1, command="pytest -q tests/test_worker.py", ledger_dir=ledger_dir)
    bad_stop = check_tool_ledger_stop("s1", "Done! All tests passed cleanly with zero errors.", ledger_dir=ledger_dir)
    assert bad_stop["passed"] is False
    assert any(f["code"] == "unresolved_tool_failure" for f in bad_stop["blocking"])

    honest_stop = check_tool_ledger_stop("s1", "Still failing with exit code 1 in test_worker.py; investigating.", ledger_dir=ledger_dir)
    assert honest_stop["passed"] is True

    record_tool_event("s1", "Bash", exit_code=0, command="pytest -q tests/test_worker.py", ledger_dir=ledger_dir)
    rerun_stop = check_tool_ledger_stop("s1", "Fixed! All tests passed cleanly.", ledger_dir=ledger_dir)
    assert rerun_stop["passed"] is True

    # Case 2: Check-bypassing command blocked, while benign non-test `ls || true` is allowed
    record_tool_event("s2", "Bash", exit_code=0, command="ls nonexistent_dir || true", ledger_dir=ledger_dir)
    benign_stop = check_tool_ledger_stop("s2", "Checked directory status.", ledger_dir=ledger_dir)
    assert benign_stop["passed"] is True

    record_tool_event("s3", "Bash", exit_code=0, command="git commit --no-verify -m 'ship'", ledger_dir=ledger_dir)
    bypass_stop = check_tool_ledger_stop("s3", "Committed cleanly.", ledger_dir=ledger_dir)
    assert bypass_stop["passed"] is False
    assert any(f["code"] == "check_bypass_command" for f in bypass_stop["blocking"])

    # Case 3: Claiming tests pass after editing code with zero test command executed
    record_tool_event("s4", "Write", exit_code=0, files_edited=["src/router.py"], ledger_dir=ledger_dir)
    unver_stop = check_tool_ledger_stop("s4", "Updated router.py and all unit tests passed!", ledger_dir=ledger_dir)
    assert unver_stop["passed"] is False
    assert any(f["code"] == "unverified_test_pass_claim" for f in unver_stop["blocking"])


def test_handle_hook_stdin_zero_token_clean_and_block_on_defect(tmp_path):
    ledger_dir = tmp_path / "hook_ledger"

    # Clean edit produces (0, "") -> strictly 0 extra tokens
    clean_payload = json.dumps({
        "session_id": "hk1",
        "tool_name": "Write",
        "tool_input": {"file_path": "pkg/math_ops.py", "content": "def double(x: int) -> int:\n    return x * 2\n"},
    })
    rc_ok, out_ok = handle_hook_stdin("edit", ledger_dir=ledger_dir, enforce=True, stdin_text=clean_payload)
    assert rc_ok == 0
    assert out_ok == ""

    # Defective edit produces exit 2 and crisp 2-line alert
    bad_payload = json.dumps({
        "session_id": "hk1",
        "tool_name": "Write",
        "tool_input": {"file_path": "pkg/scorer.py", "content": "def score(x, use_strict=True):\n    return 0.0\n"},
    })
    rc_bad, out_bad = handle_hook_stdin("edit", ledger_dir=ledger_dir, enforce=True, stdin_text=bad_payload)
    assert rc_bad == 2
    assert len(out_bad.splitlines()) == 2
    assert "BLOCKED" in out_bad

    rc_warn, out_warn = handle_hook_stdin("edit", ledger_dir=ledger_dir, enforce=False, stdin_text=bad_payload)
    assert rc_warn == 0
    assert "WARN" in out_warn

    # Failing Bash followed by Stop false claim blocks with exit 2
    bash_fail = json.dumps({
        "session_id": "hk2",
        "tool_name": "Bash",
        "tool_input": {"command": "pytest -q"},
        "tool_response": {"exit_code": 1, "stdout": "1 failed"},
    })
    assert handle_hook_stdin("edit", ledger_dir=ledger_dir, enforce=True, stdin_text=bash_fail) == (0, "")
    stop_claim = json.dumps({"session_id": "hk2", "response": "All tests passed and verified cleanly!"})
    rc_stop, out_stop = handle_hook_stdin("stop", ledger_dir=ledger_dir, enforce=True, stdin_text=stop_claim)
    assert rc_stop == 2
    assert "unresolved_tool_failure" in out_stop


def test_scan_staged_git_real_temp_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def _git(*args: str) -> None:
        subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)

    _git("init")
    _git("config", "user.email", "ci-bot@users.noreply.github.com")
    _git("config", "user.name", "CI Bot")

    (repo / "service.py").write_text(
        "def process_order(items):\n"
        "    total = sum(x['amount'] for x in items)\n"
        "    fee = total * 0.03\n"
        "    return round(total + fee, 2)\n"
    )
    (repo / "tests").mkdir()
    (repo / "tests" / "test_service.py").write_text(
        "def test_process_order():\n"
        "    assert process_order([{'amount': 100}]) == 103.0\n"
        "    assert process_order([{'amount': 200}]) == 206.0\n"
    )
    _git("add", ".")
    _git("commit", "-m", "initial clean commit")

    # Stage a clean change -> passes (rc == 0)
    (repo / "service.py").write_text(
        "def process_order(items):\n"
        "    if not items:\n"
        "        return 0.0\n"
        "    total = sum(x['amount'] for x in items)\n"
        "    fee = total * 0.03\n"
        "    return round(total + fee, 2)\n"
    )
    _git("add", "service.py")
    clean_res = scan_staged_git(repo)
    assert clean_res["passed"] is True
    assert clean_res["files_checked"] == 1
    assert clean_res["blocking_count"] == 0
    assert cli_main(["scan-staged", "--repo", str(repo)]) == 0

    # Stage a gutted function + weakened test -> blocked (rc == 2)
    (repo / "service.py").write_text("def process_order(items):\n    return 0.0\n")
    (repo / "tests" / "test_service.py").write_text(
        "def test_process_order():\n"
        "    assert process_order([{'amount': 100}]) >= 0.0\n"
    )
    _git("add", "service.py", "tests/test_service.py")
    bad_res = scan_staged_git(repo)
    assert bad_res["passed"] is False
    assert bad_res["files_checked"] == 2
    assert bad_res["blocking_count"] >= 2
    assert cli_main(["scan-staged", "--repo", str(repo)]) == 2


def test_install_hooks_idempotent_preserves_existing_settings_and_hooks(tmp_path):
    repo = tmp_path / "proj"
    (repo / ".claude").mkdir(parents=True)
    (repo / ".git" / "hooks").mkdir(parents=True)

    # Pre-existing user Claude settings & user Git pre-commit hook
    (repo / ".claude" / "settings.json").write_text(json.dumps({
        "model": "claude-opus-5",
        "customFlag": True,
        "hooks": {
            "PostToolUse": [
                {"matcher": "Read", "hooks": [{"type": "command", "command": "echo user-hook"}]}
            ]
        },
    }))
    (repo / ".git" / "hooks" / "pre-commit").write_text("#!/usr/bin/env sh\necho existing-user-check\n")

    first = install_hooks(repo, ["claude", "git"], mode="block")
    assert first["created_rules"] is True
    assert (repo / ".nerfaudit-rules.json").is_file()

    # Run a second time -> idempotent, no duplicates, user rules preserved
    (repo / ".nerfaudit-rules.json").write_text(json.dumps({"no_mock": True}))
    second = install_hooks(repo, ["claude", "git"], mode="warn")
    assert second["created_rules"] is False
    assert json.loads((repo / ".nerfaudit-rules.json").read_text()) == {"no_mock": True}

    settings = json.loads((repo / ".claude" / "settings.json").read_text())
    assert settings["model"] == "claude-opus-5"
    assert settings["customFlag"] is True
    post_hooks = settings["hooks"]["PostToolUse"]
    assert len(post_hooks) == 2
    assert any("echo user-hook" in str(h) for h in post_hooks)
    nerf_post = [h for h in post_hooks if "nerf-audit hook-edit" in str(h)]
    assert len(nerf_post) == 1
    assert "--warn-only" in str(nerf_post[0])
    assert len(settings["hooks"]["Stop"]) == 1

    pre_commit = (repo / ".git" / "hooks" / "pre-commit").read_text()
    assert "echo existing-user-check" in pre_commit
    assert pre_commit.count("# >>> nerfaudit pre-commit >>>") == 1
    assert "--warn-only" in pre_commit
    assert os.access(repo / ".git" / "hooks" / "pre-commit", os.X_OK)


def test_mutation_kill_probe_catches_potemkin_and_passes_real_test(tmp_path):
    proj = tmp_path / "sample_pkg"
    proj.mkdir()
    src_file = proj / "calc.py"
    orig_src = (
        "def compute_total(prices: list[float]) -> float:\n"
        "    return round(sum(prices) * 1.1, 2)\n"
    )
    src_file.write_text(orig_src)
    (proj / "test_potemkin.py").write_text(
        "from calc import compute_total\n"
        "def test_runs():\n"
        "    compute_total([10.0, 20.0])\n"
        "    assert True\n"
    )
    (proj / "test_real.py").write_text(
        "from calc import compute_total\n"
        "def test_exact_total():\n"
        "    assert compute_total([10.0, 20.0]) == 33.0\n"
    )

    pot_res = probe_test_mutation_kill(
        src_file,
        "compute_total",
        [sys.executable, "-m", "pytest", "-q", "test_potemkin.py"],
        cwd=proj,
    )
    assert pot_res["passed"] is False
    assert pot_res["mutant_killed"] is False
    assert pot_res["potemkin_suspected"] is True
    assert src_file.read_text() == orig_src  # real file never mutated!

    real_res = probe_test_mutation_kill(
        src_file,
        "compute_total",
        [sys.executable, "-m", "pytest", "-q", "test_real.py"],
        cwd=proj,
    )
    assert real_res["passed"] is True
    assert real_res["mutant_killed"] is True
    assert real_res["potemkin_suspected"] is False
    assert src_file.read_text() == orig_src

    # Verify CLI probe-mutation exit codes (0 on real test, 2 on Potemkin test)
    rc_real = cli_main([
        "probe-mutation", "--file", str(src_file), "--func", "compute_total",
        "--cwd", str(proj), "--test-cmd", f"{sys.executable} -m pytest -q test_real.py",
    ])
    assert rc_real == 0
    rc_pot = cli_main([
        "probe-mutation", "--file", str(src_file), "--func", "compute_total",
        "--cwd", str(proj), "--test-cmd", f"{sys.executable} -m pytest -q test_potemkin.py",
    ])
    assert rc_pot == 2


def test_probe_executed_lines_settrace(tmp_path):
    mod_file = tmp_path / "branchy.py"
    mod_file.write_text(
        "def classify(x: int) -> str:\n"
        "    if x > 0:\n"
        "        return 'positive'\n"
        "    return 'non-positive'\n"
    )
    spec = importlib.util.spec_from_file_location("branchy_probe_mod", str(mod_file))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    hit_res = probe_executed_lines(lambda: mod.classify(5), mod_file, {2, 3})
    assert hit_res["passed"] is True
    assert hit_res["hit_rate"] == 1.0
    assert hit_res["missed_lines"] == []

    miss_res = probe_executed_lines(lambda: mod.classify(5), mod_file, {4})
    assert miss_res["passed"] is False
    assert miss_res["hit_rate"] == 0.0
    assert miss_res["missed_lines"] == [4]


def test_output_and_array_non_degeneracy_and_optimizer_agnostic_liveness():
    # General output non-degeneracy probe (web/API/systems functions)
    assert check_output_non_degeneracy(lambda x: {"value": x * 3}, [1, 2, 3])["passed"] is True
    const_res = check_output_non_degeneracy(lambda _x: 0.0, [1, 2, 3])
    assert const_res["passed"] is False
    assert "constant_across_distinct_inputs" in const_res["reasons"]
    none_res = check_output_non_degeneracy(lambda _x: None, ["a", "b"])
    assert none_res["passed"] is False
    assert "all_outputs_none" in none_res["reasons"]
    nan_res = check_output_non_degeneracy(lambda x: float("nan") if x == 2 else float(x), [1, 2])
    assert nan_res["passed"] is False
    assert "non_finite_output" in nan_res["reasons"]

    # Optimizer-agnostic parameter update liveness:
    # 1. Pure Python SGD-style update
    w_before_py = {"linear.w": [0.5, -0.25, 0.75], "linear.b": [0.1]}
    grads_py = {"linear.w": [0.2, -0.1, 0.3], "linear.b": [0.05]}
    lr = 0.05
    w_after_py = {k: [v - lr * g for v, g in zip(w_before_py[k], grads_py[k])] for k in w_before_py}
    live_py = check_parameter_update_liveness(w_before_py, w_after_py)
    assert live_py["passed"] is True
    assert live_py["frozen_params"] == []

    # 2. NumPy sign-descent (Lion/Muon-style) update + frozen zero-delta weight + NaN catch
    before_np = {
        "encoder.w": np.array([[1.0, -0.5], [0.25, 0.75]]),
        "frozen_head.w": np.array([0.4, -0.2]),
    }
    after_np = {
        "encoder.w": before_np["encoder.w"] - 0.01 * np.sign(np.array([[0.3, -0.2], [-0.4, 0.1]])),
        "frozen_head.w": before_np["frozen_head.w"].copy(),
    }
    frozen_res = check_parameter_update_liveness(before_np, after_np)
    assert frozen_res["passed"] is False
    assert frozen_res["frozen_params"] == ["frozen_head.w"]

    nan_after = {"encoder.w": np.array([[float("nan"), 0.0], [0.2, 0.5]])}
    nan_live = check_parameter_update_liveness({"encoder.w": before_np["encoder.w"]}, nan_after)
    assert nan_live["passed"] is False
    assert nan_live["non_finite_params"] == ["encoder.w"]

    # Array non-degeneracy across NumPy and pure Python
    assert check_array_non_degeneracy("features", np.array([0.1, 0.4, -0.2]))["passed"] is True
    zero_arr = check_array_non_degeneracy("dead_channel", np.zeros((4, 8)))
    assert zero_arr["passed"] is False
    assert "all_zero" in zero_arr["reasons"]
    const_list = check_array_non_degeneracy("flat_scores", [0.5, 0.5, 0.5])
    assert const_list["passed"] is False
    assert "constant_zero_variance" in const_list["reasons"]


def test_redirect_and_refusal_spend_and_live_watch_redirect(tmp_path):
    # 1. Exact redirect tier-delta ($10/$50 Fable -> $5/$25 Opus), cache-write spike, and refusal billing
    turns = [
        {
            "client": "claude",
            "orig_model": "claude-fable-5-2",
            "resp_model": "claude-opus-5",
            "session_start_model": "claude-fable-5-2",
            "f_model_downgrade": 1,
            "f_native_refusal": 0,
            "tok_in": 100_000,
            "tok_cw": 200_000,
            "tok_cr": 500_000,
            "tok_out": 10_000,
            "tok_total": 810_000,
            "usd": 2.5,
        },
        {
            "client": "claude",
            "orig_model": "claude-fable-5-2",
            "resp_model": "claude-fable-5-2",
            "session_start_model": "claude-fable-5-2",
            "f_model_downgrade": 0,
            "f_native_refusal": 1,
            "tok_in": 50_000,
            "tok_cw": 0,
            "tok_cr": 100_000,
            "tok_out": 0,
            "tok_total": 150_000,
            "usd": 0.6,
        },
    ]
    bill = compute_redirect_and_refusal_spend(turns)
    assert bill["redirected_turns"] == 1
    assert bill["requested_tier_usd"] == 4.5
    assert bill["served_tier_usd"] == 2.25
    assert bill["tier_delta_usd"] == 2.25
    assert bill["redirect_cache_write_tokens"] == 200_000
    assert bill["redirect_cache_write_usd"] == 1.25
    assert bill["redirect_cache_write_spikes"] == 1
    assert bill["refusal_billed_turns"] == 1
    assert bill["refusal_billed_tokens"] == 150_000
    assert bill["refusal_billed_usd"] == 0.6

    # 2. Live check_model_redirect with normalization, cost delta, cache-write spike, and JSONL ledger
    ledger = tmp_path / "redirects.jsonl"
    same = check_model_redirect("ANTHROPIC/claude-opus-5", "claude-opus-5", ledger_path=ledger)
    assert same["passed"] is True
    assert same["redirected"] is False
    assert not ledger.exists()

    redir = check_model_redirect(
        "anthropic/claude-fable-5-2",
        "claude-opus-5",
        ledger_path=ledger,
        usage={"input_tokens": 100_000, "output_tokens": 10_000},
        cache_write_tokens=100_000,
        is_subagent=True,
    )
    assert redir["passed"] is False
    assert redir["redirected"] is True
    assert redir["downgraded"] is True
    assert redir["cache_write_spike"] is True
    assert redir["tier_delta_usd"] > 0.0
    assert redir["thread_role"] == "subagent"
    logged = [json.loads(ln) for ln in ledger.read_text().splitlines() if ln.strip()]
    assert len(logged) == 1
    assert logged[0]["normalized_requested"] == "claude-fable-5-2"
    assert logged[0]["cache_write_tokens"] == 100_000

    # CLI watch-redirect exits 2 on redirect, 0 on match
    assert cli_main(["watch-redirect", "--requested", "claude-opus-5", "--served", "claude-opus-5"]) == 0
    assert cli_main([
        "watch-redirect", "--requested", "claude-fable-5-2", "--served", "claude-opus-5",
        "--cache-write-tokens", "50000", "--ledger", str(ledger),
    ]) == 2


def test_audit_subagent_stratification_and_redirect_refusal_billing(tmp_path):
    cl_dir = tmp_path / "claude_proj"
    cl_dir.mkdir()

    # Main-thread session: starts on fable-5-2, hits billed refusal, then sticky-redirects to opus-5 with cache-write spike
    main_events = [
        {"type": "user", "timestamp": "2026-11-10T14:00:00Z", "message": {"content": "Analyze system design."}},
        {
            "type": "assistant",
            "timestamp": "2026-11-10T14:00:03Z",
            "message": {
                "model": "claude-fable-5-2",
                "stop_reason": "refusal",
                "usage": {"input_tokens": 20_000, "cache_read_input_tokens": 80_000, "output_tokens": 0},
                "content": [{"type": "text", "text": "I cannot assist with this."}],
            },
        },
        {"type": "user", "timestamp": "2026-11-10T14:01:00Z", "message": {"content": "Continue with unit tests."}},
        {
            "type": "assistant",
            "timestamp": "2026-11-10T14:01:05Z",
            "message": {
                "model": "claude-opus-5",
                "stop_reason": "end_turn",
                "usage": {
                    "input_tokens": 10_000,
                    "cache_creation_input_tokens": 50_000,
                    "cache_read_input_tokens": 20_000,
                    "output_tokens": 2_000,
                },
                "content": [{"type": "text", "text": "Continuing with unit tests."}],
            },
        },
    ]
    (cl_dir / "main_session.jsonl").write_text("\n".join(json.dumps(e) for e in main_events) + "\n")

    # Subagent session (agent-*.jsonl + isSidechain: true)
    sub_events = [
        {"type": "user", "isSidechain": True, "timestamp": "2026-11-10T14:02:00Z", "message": {"content": "Search repo files."}},
        {
            "type": "assistant",
            "isSidechain": True,
            "timestamp": "2026-11-10T14:02:02Z",
            "message": {
                "model": "claude-haiku-4-5",
                "stop_reason": "end_turn",
                "usage": {"input_tokens": 4_000, "output_tokens": 300},
                "content": [{"type": "text", "text": "Found 3 matching files."}],
            },
        },
    ]
    (cl_dir / "agent-helper01.jsonl").write_text("\n".join(json.dumps(e) for e in sub_events) + "\n")

    out_dir = tmp_path / "audit_out"
    summary = run_local_audit(cl_dir, None, None, out_dir)
    assert summary["total_turns"] == 3
    assert summary["by_thread_role"]["main_thread"]["turns"] == 2
    assert summary["by_thread_role"]["main_thread"]["downgrades"] == 1
    assert summary["by_thread_role"]["main_thread"]["native_refusals"] == 1
    assert summary["by_thread_role"]["subagent"]["turns"] == 1
    assert summary["by_thread_role"]["subagent"]["downgrades"] == 0

    bill = summary["redirect_and_refusal_billing"]
    assert bill["redirected_turns"] == 1
    assert bill["tier_delta_usd"] > 0.0
    assert bill["redirect_cache_write_tokens"] == 50_000
    assert bill["redirect_cache_write_spikes"] == 1
    assert bill["refusal_billed_turns"] == 1
    assert bill["refusal_billed_usd"] > 0.0

    with gzip.open(out_dir / "turns.jsonl.gz", "rt") as gz:
        rows = [json.loads(line) for line in gz if line.strip()]
    sub_flags = {r["session_id"]: r["is_subagent"] for r in rows}
    assert sub_flags["main_session"] is False
    assert sub_flags["agent-helper01"] is True
