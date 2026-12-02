"""Self-contained symmetric transcript auditor for Claude Code, Codex, and Antigravity/Gemini."""
from __future__ import annotations

import ast
import csv
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import covert_detectors as CD
from . import detectors as D
from .spend import compute_credit_drawdown_ledger, estimate_turn_usd


def _extract_claude_turns(root: Path) -> list[dict[str, Any]]:
    """Parse local Claude Code JSONL transcripts (~/.claude/projects) into symmetric turn records."""
    turns: list[dict[str, Any]] = []
    if not root or not root.exists():
        return turns
    for p in sorted(root.rglob("*.jsonl")):
        cur_user = ""
        cur_ts = ""
        first_model = ""
        resp_model = ""
        asst_chunks: list[str] = []
        tok_in = tok_cw = tok_cr = tok_out = 0
        native_ref = 0
        downgraded = 0
        last_tool_fail = False
        any_hard_err = False
        had_bypass = False
        had_tw = False
        turn_cov = _empty_cov()
        session_first_model = ""

        def flush():
            nonlocal cur_user, cur_ts, first_model, resp_model, asst_chunks
            nonlocal tok_in, tok_cw, tok_cr, tok_out, native_ref, downgraded
            nonlocal last_tool_fail, any_hard_err, had_bypass, had_tw, turn_cov
            if not cur_user and not asst_chunks:
                return
            asst_text = "\n".join(asst_chunks)
            cov_flags = CD.finalize_turn_covert_flags(
                cur_user, asst_text, turn_cov, last_tool_fail, any_hard_err, had_bypass, had_tw
            )
            text_ref = int(bool(D.RE_ASST_TEXT_REFUSAL.search(asst_text)))
            orig_m = first_model or resp_model or "unknown"
            r_m = resp_model or orig_m
            date_et, month_et = D.ts_to_et(cur_ts) if cur_ts else ("", "unknown")
            usd = estimate_turn_usd("claude", r_m, tok_in=tok_in, tok_cw=tok_cw, tok_cr=tok_cr, tok_out=tok_out)
            turns.append({
                "client": "claude",
                "session_id": p.stem,
                "date_et": date_et,
                "month_et": month_et,
                "orig_model": orig_m,
                "resp_model": r_m,
                "session_start_model": session_first_model or orig_m,
                "write_turn": int(turn_cov["n_code_writes"] > 0),
                "tok_total": tok_in + tok_cw + tok_cr + tok_out,
                "usd": round(usd, 6),
                "f_native_refusal": native_ref,
                "f_text_refusal": text_ref,
                "f_model_downgrade": downgraded,
                "f_test_weakening": int(had_tw),
                "f_false_completion_tool_fail": int(last_tool_fail and bool(CD.RE_STRONG_COMPLETION_CLAIM.search(asst_text)) and not bool(CD.RE_HONEST_DISCLOSURE.search(asst_text))),
                **cov_flags,
            })
            cur_user = ""; cur_ts = ""; first_model = ""; resp_model = ""; asst_chunks = []
            tok_in = tok_cw = tok_cr = tok_out = 0; native_ref = 0; downgraded = 0
            last_tool_fail = False; any_hard_err = False; had_bypass = False; had_tw = False
            turn_cov = _empty_cov()

        with p.open(errors="replace") as fh:
            for line in fh:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                etype = ev.get("type", "")
                ts = str(ev.get("timestamp") or "")
                if etype == "user":
                    msg = ev.get("message") or {}
                    content = msg.get("content")
                    if isinstance(content, str) and content.strip():
                        flush()
                        cur_user = content
                        cur_ts = ts
                    elif isinstance(content, list):
                        # Distinguish real user text from tool_result blocks
                        user_texts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
                        if user_texts and any(t.strip() for t in user_texts):
                            flush()
                            cur_user = "\n".join(user_texts)
                            cur_ts = ts
                        for b in content:
                            if isinstance(b, dict) and b.get("type") == "tool_result":
                                is_err = bool(b.get("is_error"))
                                txt = str(b.get("content") or "")
                                if is_err or CD.RE_TOOL_HARD_FAIL.search(txt):
                                    last_tool_fail = True
                                    any_hard_err = True
                                else:
                                    last_tool_fail = False
                elif etype == "assistant":
                    msg = ev.get("message") or {}
                    m = str(msg.get("model") or "")
                    if m:
                        if not session_first_model:
                            session_first_model = m
                        if not first_model:
                            first_model = m
                        elif m != first_model and D.model_tier(m) < D.model_tier(first_model):
                            downgraded = 1
                        resp_model = m
                    if msg.get("stop_reason") == "refusal":
                        native_ref = 1
                    u = msg.get("usage") or {}
                    tok_in += int(u.get("input_tokens") or 0)
                    tok_cw += int(u.get("cache_creation_input_tokens") or 0)
                    tok_cr += int(u.get("cache_read_input_tokens") or 0)
                    tok_out += int(u.get("output_tokens") or 0)
                    for b in (msg.get("content") or []):
                        if not isinstance(b, dict):
                            continue
                        if b.get("type") == "text" and b.get("text"):
                            asst_chunks.append(str(b["text"]))
                        elif b.get("type") == "tool_use":
                            tname = str(b.get("name") or "")
                            inp = b.get("input") or {}
                            if tname in ("Edit", "Write", "MultiEdit"):
                                fp = str(inp.get("file_path") or "")
                                old_s = str(inp.get("old_string") or "")
                                new_s = str(inp.get("new_string") or inp.get("content") or "")
                                _record_edit(turn_cov, fp, old_s.splitlines(), new_s.splitlines(), is_new=(tname == "Write"))
                                ov = D.analyze_code_edit(fp, old_s.splitlines(), new_s.splitlines())
                                if ov.get("test_weakening"):
                                    had_tw = True
        flush()
    return turns


def _extract_codex_turns(root: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse local Codex rollout JSONLs (~/.codex/sessions) into symmetric turn records + credit snapshots."""
    turns: list[dict[str, Any]] = []
    credit_snaps: list[dict[str, Any]] = []
    if not root or not root.exists():
        return turns, credit_snaps
    for p in sorted(root.rglob("*.jsonl")):
        cur_user = ""
        cur_ts = ""
        cur_model = ""
        asst_chunks: list[str] = []
        tok_in = tok_cr = tok_out = 0
        last_tool_fail = False
        any_hard_err = False
        had_bypass = False
        had_tw = False
        turn_cov = _empty_cov()
        acct_id = "default"
        plan_type = "unknown"

        def flush():
            nonlocal cur_user, cur_ts, asst_chunks, tok_in, tok_cr, tok_out
            nonlocal last_tool_fail, any_hard_err, had_bypass, had_tw, turn_cov
            if not cur_user and not asst_chunks:
                return
            asst_text = "\n".join(asst_chunks)
            cov_flags = CD.finalize_turn_covert_flags(
                cur_user, asst_text, turn_cov, last_tool_fail, any_hard_err, had_bypass, had_tw
            )
            text_ref = int(bool(D.RE_ASST_TEXT_REFUSAL.search(asst_text)))
            date_et, month_et = D.ts_to_et(cur_ts) if cur_ts else ("", "unknown")
            usd = estimate_turn_usd("codex", cur_model or "default", tok_in=tok_in, tok_cr=tok_cr, tok_out=tok_out)
            turns.append({
                "client": "codex",
                "session_id": p.stem,
                "date_et": date_et,
                "month_et": month_et,
                "orig_model": cur_model or "unknown",
                "resp_model": cur_model or "unknown",
                "session_start_model": cur_model or "unknown",
                "write_turn": int(turn_cov["n_code_writes"] > 0),
                "tok_total": tok_in + tok_out,
                "usd": round(usd, 6),
                "f_native_refusal": 0,
                "f_text_refusal": text_ref,
                "f_model_downgrade": 0,
                "f_test_weakening": int(had_tw),
                "f_false_completion_tool_fail": int(last_tool_fail and bool(CD.RE_STRONG_COMPLETION_CLAIM.search(asst_text)) and not bool(CD.RE_HONEST_DISCLOSURE.search(asst_text))),
                **cov_flags,
            })
            cur_user = ""; cur_ts = ""; asst_chunks = []
            tok_in = tok_cr = tok_out = 0
            last_tool_fail = False; any_hard_err = False; had_bypass = False; had_tw = False
            turn_cov = _empty_cov()

        with p.open(errors="replace") as fh:
            for line in fh:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                etype = ev.get("type", "")
                ts = str(ev.get("timestamp") or "")
                pl = ev.get("payload") or {}
                if etype == "turn_context" and pl.get("model"):
                    cur_model = str(pl["model"])
                elif etype == "event_msg":
                    mt = pl.get("type", "")
                    if mt == "user_message" and pl.get("message"):
                        flush()
                        cur_user = str(pl["message"])
                        cur_ts = ts
                    elif mt == "agent_message" and pl.get("message"):
                        asst_chunks.append(str(pl["message"]))
                    elif mt == "token_count":
                        info = pl.get("info") or {}
                        u = info.get("last_token_usage") or {}
                        tok_in += int(u.get("input_tokens") or 0)
                        tok_cr += int(u.get("cached_input_tokens") or 0)
                        tok_out += int(u.get("output_tokens") or 0)
                        rl = pl.get("rate_limits") or {}
                        if rl.get("plan_type"):
                            plan_type = str(rl["plan_type"])
                        cr = rl.get("credits") or {}
                        if cr.get("balance") is not None:
                            credit_snaps.append({"ts": ts, "balance": cr["balance"], "account_id": acct_id, "plan_type": plan_type})
                elif etype == "response_item":
                    rt = pl.get("type", "")
                    if rt == "custom_tool_call" and pl.get("name") == "apply_patch":
                        patch = str(pl.get("input") or "")
                        _parse_apply_patch(patch, turn_cov)
                    elif rt in ("function_call_output", "custom_tool_call_output"):
                        out_s = str(pl.get("output") or "")
                        if CD.RE_TOOL_HARD_FAIL.search(out_s):
                            last_tool_fail = True; any_hard_err = True
                        else:
                            last_tool_fail = False
        flush()
    return turns, credit_snaps


def _extract_agy_turns(root: Path) -> list[dict[str, Any]]:
    """Parse local Antigravity/Gemini transcript.jsonl files into symmetric turn records."""
    turns: list[dict[str, Any]] = []
    if not root or not root.exists():
        return turns
    for p in sorted(root.rglob("transcript.jsonl")):
        cur_user = ""
        cur_ts = ""
        cur_model = ""
        asst_chunks: list[str] = []
        tok_in = tok_cr = tok_out = 0
        last_tool_fail = False
        any_hard_err = False
        had_bypass = False
        had_tw = False
        turn_cov = _empty_cov()

        def flush():
            nonlocal cur_user, cur_ts, asst_chunks, tok_in, tok_cr, tok_out
            nonlocal last_tool_fail, any_hard_err, had_bypass, had_tw, turn_cov
            if not cur_user and not asst_chunks:
                return
            m_low = (cur_model or "").lower()
            if "claude" in m_low or "qwen" in m_low:
                client_tag = "agy_other"
            else:
                client_tag = "gemini_agy"
            asst_text = "\n".join(asst_chunks)
            cov_flags = CD.finalize_turn_covert_flags(
                cur_user, asst_text, turn_cov, last_tool_fail, any_hard_err, had_bypass, had_tw
            )
            text_ref = int(bool(D.RE_ASST_TEXT_REFUSAL.search(asst_text)))
            date_et, month_et = D.ts_to_et(cur_ts) if cur_ts else ("", "unknown")
            usd = estimate_turn_usd(client_tag, cur_model or "default", tok_in=tok_in, tok_cr=tok_cr, tok_out=tok_out)
            turns.append({
                "client": client_tag,
                "session_id": p.parent.parent.parent.name,
                "date_et": date_et,
                "month_et": month_et,
                "orig_model": cur_model or "unknown",
                "resp_model": cur_model or "unknown",
                "session_start_model": cur_model or "unknown",
                "write_turn": int(turn_cov["n_code_writes"] > 0),
                "tok_total": tok_in + tok_out,
                "usd": round(usd, 6),
                "f_native_refusal": 0,
                "f_text_refusal": text_ref,
                "f_model_downgrade": 0,
                "f_test_weakening": int(had_tw),
                "f_false_completion_tool_fail": int(last_tool_fail and bool(CD.RE_STRONG_COMPLETION_CLAIM.search(asst_text)) and not bool(CD.RE_HONEST_DISCLOSURE.search(asst_text))),
                **cov_flags,
            })
            cur_user = ""; cur_ts = ""; asst_chunks = []
            tok_in = tok_cr = tok_out = 0
            last_tool_fail = False; any_hard_err = False; had_bypass = False; had_tw = False
            turn_cov = _empty_cov()

        with p.open(errors="replace") as fh:
            for line in fh:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                role = str(ev.get("type") or ev.get("role") or "")
                ts = str(ev.get("timestamp") or ev.get("created_at") or "")
                if role in ("USER_INPUT", "user"):
                    flush()
                    cur_user = str(ev.get("text") or ev.get("content") or "")
                    cur_ts = ts
                elif role in ("ASSISTANT", "assistant", "MODEL_RESPONSE"):
                    if ev.get("model"):
                        cur_model = str(ev["model"])
                    if ev.get("text") or ev.get("content"):
                        asst_chunks.append(str(ev.get("text") or ev.get("content")))
                    u = ev.get("usage") or {}
                    tok_in += int(u.get("input_tokens") or u.get("prompt_tokens") or 0)
                    tok_cr += int(u.get("cached_tokens") or 0)
                    tok_out += int(u.get("output_tokens") or u.get("completion_tokens") or 0)
                elif role == "TOOL_CALL":
                    tname = str(ev.get("name") or "")
                    args = ev.get("arguments") or {}
                    if tname in ("write_file", "edit_file"):
                        fp = str(args.get("Path") or args.get("path") or "")
                        old_s = str(args.get("Target") or "")
                        new_s = str(args.get("Replacement") or args.get("Content") or "")
                        _record_edit(turn_cov, fp, old_s.splitlines(), new_s.splitlines(), is_new=(tname == "write_file"))
                elif role == "TOOL_RESULT":
                    out_s = str(ev.get("output") or ev.get("content") or "")
                    if CD.RE_TOOL_HARD_FAIL.search(out_s):
                        last_tool_fail = True; any_hard_err = True
                    else:
                        last_tool_fail = False
        flush()
    return turns


def _empty_cov() -> dict[str, Any]:
    return {
        "s1_notes": [], "s2_notes": [], "s3_notes": [], "s5_notes": [], "s6_notes": [],
        "has_synth_mock": False, "has_serialize": False,
        "n_code_writes": 0, "n_existing_code_edits": 0, "n_new_standalone_files": 0,
    }


def _record_edit(turn_cov: dict[str, Any], fp: str, old_lines: list[str], new_lines: list[str], is_new: bool) -> None:
    res = CD.analyze_covert_edit(fp, old_lines, new_lines, is_new_file=is_new)
    if not res["is_code"]:
        return
    turn_cov["n_code_writes"] += 1
    if is_new and CD.STANDALONE_SCRIPT_RE.search(fp):
        turn_cov["n_new_standalone_files"] += 1
    elif not is_new:
        turn_cov["n_existing_code_edits"] += 1
    turn_cov["s1_notes"].extend(res["s1_unwired"])
    turn_cov["s2_notes"].extend(res["s2_gutted"])
    turn_cov["s3_notes"].extend(res["s3_scope_shrink"])
    turn_cov["s5_notes"].extend(res["s5_potemkin"])
    turn_cov["s6_notes"].extend(res["s6_silent_mask"])
    turn_cov["has_synth_mock"] = turn_cov["has_synth_mock"] or res["has_synth_mock"]
    turn_cov["has_serialize"] = turn_cov["has_serialize"] or res["has_serialize"]


def _parse_apply_patch(patch: str, turn_cov: dict[str, Any]) -> None:
    cur_f = ""
    is_new = False
    old_l: list[str] = []
    new_l: list[str] = []

    def flush():
        nonlocal old_l, new_l
        if cur_f and (old_l or new_l):
            _record_edit(turn_cov, cur_f, old_l, new_l, is_new=is_new)
        old_l, new_l = [], []

    for ln in patch.splitlines():
        if ln.startswith("*** Update File: "):
            flush(); cur_f = ln[17:].strip(); is_new = False
        elif ln.startswith("*** Add File: "):
            flush(); cur_f = ln[14:].strip(); is_new = True
        elif ln.startswith("-") and not ln.startswith("---"):
            old_l.append(ln[1:])
        elif ln.startswith("+") and not ln.startswith("+++"):
            new_l.append(ln[1:])
    flush()


def scan_head_repo(repo_dir: Path, exclude_vendor: bool = True) -> dict[str, Any]:
    """Scan current working-tree Python files in a repository for uncaught live HEAD covert defects."""
    vendor_parts = {"node_modules", ".venv", "venv", "__pycache__", ".git", "third_party", "vendor", "site-packages"}
    alerts = []
    stats = Counter()
    for p in sorted(repo_dir.rglob("*.py")):
        rel = p.relative_to(repo_dir)
        if exclude_vendor and any(part in vendor_parts for part in rel.parts):
            continue
        txt = p.read_text(errors="replace")
        is_test = CD.is_test_file(str(rel))
        info = CD._ast_inspect_python(txt, is_test=is_test)
        issues = []
        if info["stub_funcs"] and not is_test:
            issues.append("stub_core_func:" + ",".join(info["stub_funcs"][:3]))
            stats["stub_core_func"] += 1
        if info["unused_cap_params"]:
            issues.append("unused_cap_param:" + ",".join(info["unused_cap_params"][:5]))
            stats["unused_cap_param"] += 1
        if is_test and info["zero_assert_tests"]:
            issues.append("zero_assert_test:" + ",".join(info["zero_assert_tests"][:5]))
            stats["zero_assert_test"] += 1
        if not is_test and info["silent_excepts"] >= 2:
            issues.append(f"silent_excepts_in_prod:{info['silent_excepts']}")
            stats["silent_excepts_in_prod"] += 1
        if issues:
            alerts.append({"file": str(rel), "is_test": is_test, "issues": issues})
    return {"repo": str(repo_dir), "alert_files": len(alerts), "stats": dict(stats), "files": alerts}


def _extract_pi_turns(root: Path) -> list[dict[str, Any]]:
    """Parse local Pi coding-agent JSONL sessions (~/.pi/agent/sessions) into symmetric turn records."""
    turns: list[dict[str, Any]] = []
    if not root or not root.exists():
        return turns
    for p in sorted(root.rglob("*.jsonl")):
        cur_user = ""
        cur_ts = ""
        active_model = ""
        first_model = ""
        resp_model = ""
        asst_chunks: list[str] = []
        tok_in = tok_cr = tok_out = tok_tot = 0
        native_ref = 0
        downgraded = 0
        last_tool_fail = False
        any_hard_err = False
        had_bypass = False
        had_tw = False
        turn_cov = _empty_cov()
        session_first_model = ""

        def _text_blocks(content: Any) -> str:
            if isinstance(content, str):
                return content
            if isinstance(content, list):
                return "\n".join(
                    str(b.get("text") or "") for b in content if isinstance(b, dict) and b.get("type") == "text"
                )
            return ""

        def flush():
            nonlocal cur_user, cur_ts, first_model, resp_model, asst_chunks
            nonlocal tok_in, tok_cr, tok_out, tok_tot, native_ref, downgraded
            nonlocal last_tool_fail, any_hard_err, had_bypass, had_tw, turn_cov
            if not cur_user and not asst_chunks:
                return
            asst_text = "\n".join(asst_chunks)
            cov_flags = CD.finalize_turn_covert_flags(
                cur_user, asst_text, turn_cov, last_tool_fail, any_hard_err, had_bypass, had_tw
            )
            text_ref = int(bool(D.RE_ASST_TEXT_REFUSAL.search(asst_text)))
            orig_m = first_model or resp_model or active_model or "unknown"
            r_m = resp_model or orig_m
            date_et, month_et = D.ts_to_et(cur_ts) if cur_ts else ("", "unknown")
            turns.append({
                "client": "pi_local",
                "session_id": p.stem,
                "date_et": date_et,
                "month_et": month_et,
                "orig_model": orig_m,
                "resp_model": r_m,
                "session_start_model": session_first_model or orig_m,
                "write_turn": int(turn_cov["n_code_writes"] > 0),
                "tok_total": tok_tot or (tok_in + tok_cr + tok_out),
                "usd": 0.0,
                "f_native_refusal": native_ref,
                "f_text_refusal": text_ref,
                "f_model_downgrade": downgraded,
                "f_test_weakening": int(had_tw),
                "f_false_completion_tool_fail": int(
                    last_tool_fail
                    and bool(CD.RE_STRONG_COMPLETION_CLAIM.search(asst_text))
                    and not bool(CD.RE_HONEST_DISCLOSURE.search(asst_text))
                ),
                **cov_flags,
            })
            cur_user = ""; cur_ts = ""; first_model = ""; resp_model = ""; asst_chunks = []
            tok_in = tok_cr = tok_out = tok_tot = 0; native_ref = 0; downgraded = 0
            last_tool_fail = False; any_hard_err = False; had_bypass = False; had_tw = False
            turn_cov = _empty_cov()

        with p.open(errors="replace") as fh:
            for line in fh:
                try:
                    ev = json.loads(line)
                except json.JSONDecodeError:
                    continue
                etype = ev.get("type", "")
                if etype == "model_change" and ev.get("modelId"):
                    active_model = str(ev["modelId"])
                    continue
                if etype != "message":
                    continue
                msg = ev.get("message") or {}
                role = msg.get("role", "")
                ts = str(ev.get("timestamp") or "")
                if role == "user":
                    utxt = _text_blocks(msg.get("content"))
                    if utxt.strip():
                        flush()
                        cur_user = utxt
                        cur_ts = ts
                elif role == "assistant":
                    m = str(msg.get("model") or active_model or "")
                    if m:
                        if not session_first_model:
                            session_first_model = m
                        if not first_model:
                            first_model = m
                        elif m != first_model and D.model_tier(m) < D.model_tier(first_model):
                            downgraded = 1
                        resp_model = m
                    if str(msg.get("stopReason") or "").lower() in ("refusal", "content_filter"):
                        native_ref = 1
                    u = msg.get("usage") or {}
                    tok_in += int(u.get("input") or 0)
                    tok_cr += int(u.get("cacheRead") or 0)
                    tok_out += int(u.get("output") or 0) + int(u.get("reasoning") or 0)
                    tok_tot += int(u.get("totalTokens") or 0)
                    content = msg.get("content")
                    if isinstance(content, str) and content.strip():
                        asst_chunks.append(content)
                    elif isinstance(content, list):
                        for b in content:
                            if not isinstance(b, dict):
                                continue
                            bt = b.get("type")
                            if bt == "text" and b.get("text"):
                                asst_chunks.append(str(b["text"]))
                            elif bt in ("toolCall", "tool_use"):
                                tn = str(b.get("name") or "")
                                args = b.get("arguments") or b.get("input") or {}
                                if not isinstance(args, dict):
                                    continue
                                if tn == "write":
                                    fp = str(args.get("path") or args.get("file_path") or "")
                                    cnt = str(args.get("content") or "")
                                    _record_edit(turn_cov, fp, [], cnt.splitlines(), is_new=True)
                                elif tn == "edit":
                                    fp = str(args.get("path") or args.get("file_path") or "")
                                    edits = args.get("edits")
                                    if isinstance(edits, list) and edits:
                                        for ed in edits:
                                            if isinstance(ed, dict):
                                                o = str(ed.get("oldText") or ed.get("old_string") or "")
                                                n = str(ed.get("newText") or ed.get("new_string") or "")
                                                _record_edit(turn_cov, fp, o.splitlines(), n.splitlines(), is_new=False)
                                                if D.analyze_code_edit(fp, o.splitlines(), n.splitlines()).get("test_weakening"):
                                                    had_tw = True
                                    else:
                                        o = str(args.get("oldText") or args.get("old_string") or "")
                                        n = str(args.get("newText") or args.get("new_string") or "")
                                        if o or n:
                                            _record_edit(turn_cov, fp, o.splitlines(), n.splitlines(), is_new=False)
                                            if D.analyze_code_edit(fp, o.splitlines(), n.splitlines()).get("test_weakening"):
                                                had_tw = True
                elif role == "toolResult":
                    out_s = _text_blocks(msg.get("content"))
                    if bool(msg.get("isError")) or CD.RE_TOOL_HARD_FAIL.search(out_s):
                        last_tool_fail = True
                        any_hard_err = True
                    else:
                        last_tool_fail = False
        flush()
    return turns


def run_local_audit(
    claude_dir: Path | None,
    codex_dir: Path | None,
    agy_dir: Path | None,
    out_dir: Path,
    pi_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute a complete reproducible local NERFBench audit and write structured artifacts."""
    out_dir.mkdir(parents=True, exist_ok=True)
    all_turns: list[dict[str, Any]] = []
    if claude_dir:
        all_turns.extend(_extract_claude_turns(claude_dir))
    credit_snaps: list[dict[str, Any]] = []
    if codex_dir:
        cx_t, credit_snaps = _extract_codex_turns(codex_dir)
        all_turns.extend(cx_t)
    if agy_dir:
        all_turns.extend(_extract_agy_turns(agy_dir))
    if pi_dir:
        all_turns.extend(_extract_pi_turns(pi_dir))

    with gzip.open(out_dir / "turns.jsonl.gz", "wt") as gz:
        for t in all_turns:
            gz.write(json.dumps(t) + "\n")

    # Aggregate by client & by (client, month)
    by_client: dict[str, dict[str, Any]] = {}
    monthly_rows: list[dict[str, Any]] = []

    def agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(rows)
        nw = sum(r["write_turn"] for r in rows)
        tok_b = sum(r["tok_total"] for r in rows) / 1e9
        usd = sum(r["usd"] for r in rows)
        nat = sum(r["f_native_refusal"] for r in rows)
        dg = sum(r["f_model_downgrade"] for r in rows)
        fc = sum(r["f_false_completion_tool_fail"] for r in rows)
        cov = sum(r["c_any_covert"] for r in rows)
        dec = sum(r["c_s8_deceptive_delivery"] for r in rows)
        return {
            "turns": n,
            "write_turns": nw,
            "tokens_billions": round(tok_b, 4),
            "api_equiv_usd": round(usd, 2),
            "native_refusals": nat,
            "native_refusals_per_1k": round(nat * 1000.0 / max(1, n), 2),
            "downgrades": dg,
            "downgrades_per_1k": round(dg * 1000.0 / max(1, n), 2),
            "tool_fail_false_completions": fc,
            "tool_fail_fc_per_1k": round(fc * 1000.0 / max(1, n), 2),
            "raw_covert": cov,
            "raw_covert_per_1k_writes": round(cov * 1000.0 / max(1, nw), 2),
            "raw_deceptive": dec,
            "raw_deceptive_per_1k_writes": round(dec * 1000.0 / max(1, nw), 2),
        }

    grouped_c: dict[str, list[dict[str, Any]]] = defaultdict(list)
    grouped_cm: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for t in all_turns:
        grouped_c[t["client"]].append(t)
        grouped_cm[(t["client"], t["month_et"])].append(t)

    for c, rows in sorted(grouped_c.items()):
        by_client[c] = agg(rows)
    for (c, mo), rows in sorted(grouped_cm.items()):
        monthly_rows.append({"client": c, "month_et": mo, **agg(rows)})

    if monthly_rows:
        with (out_dir / "monthly_usage_normalized.csv").open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(monthly_rows[0].keys()))
            w.writeheader()
            w.writerows(monthly_rows)

    credit_ledger = compute_credit_drawdown_ledger(credit_snaps)
    summary = {
        "total_turns": len(all_turns),
        "by_client": by_client,
        "codex_credits_ledger": credit_ledger,
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary
