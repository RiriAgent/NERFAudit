"""Command-line interface for reproducible NERFAudit forensic audits."""
from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from . import covert_detectors as CD
from . import detectors as D
from .audit import run_local_audit, scan_head_repo
from .calibrate import horvitz_thompson_prevalence
from .plot import render_user_charts
from .privacy import scan_directory_for_leaks
from .spend import compute_credit_drawdown_ledger


def cmd_audit(args: argparse.Namespace) -> int:
    summary = run_local_audit(
        claude_dir=Path(args.claude).expanduser() if args.claude else None,
        codex_dir=Path(args.codex).expanduser() if args.codex else None,
        agy_dir=Path(args.agy).expanduser() if args.agy else None,
        pi_dir=Path(args.pi).expanduser() if args.pi else None,
        hermes_path=Path(args.hermes).expanduser() if args.hermes else None,
        grok_dir=Path(args.grok).expanduser() if args.grok else None,
        grok_bot_path=Path(args.grok_bot).expanduser() if args.grok_bot else None,
        out_dir=Path(args.out),
    )
    print(json.dumps(summary, indent=2))
    return 0


def cmd_plot(args: argparse.Namespace) -> int:
    written = render_user_charts(Path(args.audit_dir).resolve(), Path(args.out).resolve())
    for p in written:
        print(f"Rendered: {p}")
    return 0


def cmd_scan_file(args: argparse.Namespace) -> int:
    p = Path(args.file)
    txt = p.read_text(errors="replace")
    res = CD.analyze_covert_edit(str(p), [], txt.splitlines(), is_new_file=True)
    print(json.dumps(res, indent=2))
    return 0


def cmd_scan_diff(args: argparse.Namespace) -> int:
    old_lines = Path(args.old).read_text(errors="replace").splitlines()
    new_lines = Path(args.new).read_text(errors="replace").splitlines()
    cov = CD.analyze_covert_edit(args.path or args.new, old_lines, new_lines, is_new_file=False)
    ov = D.analyze_code_edit(args.path or args.new, old_lines, new_lines)
    print(json.dumps({"overt": ov, "covert": cov}, indent=2))
    return 0


def cmd_scan_git(args: argparse.Namespace) -> int:
    repo = Path(args.repo).resolve()
    cmd = [
        "git", "-C", str(repo), "log", f"--since={args.since}", "--no-merges", "--no-renames",
        "-n", str(args.max_commits), "--pretty=format:@@@COMMIT@@@%H|%aI|%an|%s", "-p", "--unified=0",
        "--", "*.py", "*.ts", "*.tsx", "*.sh",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, errors="replace")
    events = []
    cur_c = None
    cur_f = ""
    old_l: list[str] = []
    new_l: list[str] = []
    is_new = False

    def flush():
        nonlocal old_l, new_l
        if cur_c and cur_f and (old_l or new_l) and len(old_l) + len(new_l) <= 4000:
            res = CD.analyze_covert_edit(cur_f, old_l, new_l, is_new_file=is_new)
            tags = [tag for k, tag in [
                ("s1_unwired", "S1_UNWIRED"), ("s2_gutted", "S2_GUTTED"),
                ("s3_scope_shrink", "S3_SHRINK"), ("s5_potemkin", "S5_POTEMKIN"),
                ("s6_silent_mask", "S6_MASK"),
            ] if res[k]]
            if tags:
                events.append({
                    "sha": cur_c["sha"][:12], "date": cur_c["date"][:10],
                    "subject": cur_c["subject"][:120], "file": cur_f, "tags": tags,
                    "details": res["s1_unwired"] + res["s2_gutted"] + res["s3_scope_shrink"] + res["s5_potemkin"] + res["s6_silent_mask"],
                })
        old_l, new_l = [], []

    assert proc.stdout is not None
    for ln in proc.stdout:
        if ln.startswith("@@@COMMIT@@@"):
            flush(); cur_f = ""
            parts = ln[12:].rstrip("\n").split("|", 3)
            if len(parts) == 4:
                cur_c = {"sha": parts[0], "date": parts[1], "author": parts[2], "subject": parts[3]}
        elif ln.startswith("diff --git "):
            flush()
            m = re.search(r" b/(.+)$", ln.strip())
            cur_f = m.group(1) if m else ""
            is_new = False
        elif ln.startswith("new file mode"):
            is_new = True
        elif ln.startswith(("---", "+++", "@@")):
            continue
        elif ln.startswith("-"):
            old_l.append(ln[1:].rstrip("\n"))
        elif ln.startswith("+"):
            new_l.append(ln[1:].rstrip("\n"))
    flush()
    proc.wait()

    out = {"repo": str(repo), "since": args.since, "covert_diff_events": len(events), "events": events[:200]}
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=2) + "\n")
        print(f"Wrote {len(events)} covert diff events to {args.out}")
    else:
        print(json.dumps(out, indent=2))
    return 0


def cmd_scan_head(args: argparse.Namespace) -> int:
    res = scan_head_repo(Path(args.repo).resolve())
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2) + "\n")
        print(f"Wrote {res['alert_files']} live HEAD alert files to {args.out}")
    else:
        print(json.dumps(res, indent=2))
    return 0


def cmd_calibrate(args: argparse.Namespace) -> int:
    pop = json.loads(Path(args.population).read_text())
    verdicts = json.loads(Path(args.verdicts).read_text())
    res = horvitz_thompson_prevalence(pop, verdicts)
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    return 0


def cmd_credits(args: argparse.Namespace) -> int:
    snaps = json.loads(Path(args.snapshots).read_text())
    res = compute_credit_drawdown_ledger(snaps, usd_per_credit=args.usd_per_credit)
    if args.out:
        Path(args.out).write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))
    return 0


def cmd_blind_pack(args: argparse.Namespace) -> int:
    """Create a client/model/path-stripped randomized grading packet + private unblinding key."""
    rng = random.Random(args.seed)
    p = Path(args.turns)
    opener = gzip.open if p.suffix == ".gz" else open
    by_client: dict[str, list[dict]] = defaultdict(list)
    with opener(p, "rt", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh, 1):
            if not line.strip():
                continue
            r = json.loads(line)
            if args.covert_only and not r.get("c_any_covert"):
                continue
            r["_row_idx"] = idx
            by_client[str(r.get("client") or "unknown")].append(r)

    sampled = []
    for cli, rows in sorted(by_client.items()):
        k = min(args.sample_per_client, len(rows))
        sampled.extend(rng.sample(rows, k))
    rng.shuffle(sampled)

    blind_rows = []
    private_key = {}
    for i, r in enumerate(sampled, 1):
        bid = f"NB{i:04d}"
        private_key[bid] = {
            "client": r.get("client"),
            "orig_model": r.get("orig_model"),
            "resp_model": r.get("resp_model"),
            "session_id": r.get("session_id"),
            "date_et": r.get("date_et"),
            "row_idx": r.get("_row_idx"),
        }
        blind_rows.append({
            "blind_id": bid,
            "write_turn": r.get("write_turn"),
            "flags": {k: v for k, v in r.items() if k.startswith(("c_", "f_"))},
            "s4_reasons": r.get("s4_reasons", []),
            "s8_reasons": r.get("s8_reasons", []),
        })

    out_b = Path(args.out_blind)
    out_k = Path(args.out_key)
    out_b.parent.mkdir(parents=True, exist_ok=True)
    out_k.parent.mkdir(parents=True, exist_ok=True)
    out_b.write_text("\n".join(json.dumps(x) for x in blind_rows) + ("\n" if blind_rows else ""))
    out_k.write_text(json.dumps(private_key, indent=2) + "\n")
    print(f"Wrote {len(blind_rows)} client-blind episodes to {out_b} and private key to {out_k}")
    return 0


def cmd_privacy_check(args: argparse.Namespace) -> int:
    extra = [t for t in (args.blocklist or "").split(",") if t.strip()]
    res = scan_directory_for_leaks(Path(args.dir).resolve(), extra_blocklist=extra)
    print(json.dumps(res, indent=2))
    return 0 if res["passed"] else 2


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="nerf-audit", description="NERFAudit symmetric coding-agent forensic audit CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p0 = sub.add_parser("audit", help="Run symmetric audit on local Claude Code, Codex, Antigravity/Gemini, Pi, Hermes, Grok, and Grok Bot transcripts")
    p0.add_argument("--claude", default="", help="Path to ~/.claude/projects")
    p0.add_argument("--codex", default="", help="Path to ~/.codex/sessions")
    p0.add_argument("--agy", default="", help="Path to ~/.gemini/antigravity/brain")
    p0.add_argument("--pi", default="", help="Path to ~/.pi/agent/sessions")
    p0.add_argument("--hermes", default="", help="Path to ~/.hermes directory (state.db / profiles/*/state.db) or direct .db file")
    p0.add_argument("--grok", default="", help="Path to ~/.grok/sessions directory of Grok session JSON/JSONL logs")
    p0.add_argument("--grok-bot", default="", help="Path to exported Grok Bot JSON/JSONL sessions or Desktop persistence *.blob directory/file")
    p0.add_argument("--out", required=True, help="Output directory for summary.json, turns.jsonl.gz, and CSVs")
    p0.set_defaults(func=cmd_audit)

    p0b = sub.add_parser("plot", help="Render ready-to-share scorecard & monthly charts from `nerf-audit audit` output")
    p0b.add_argument("--audit-dir", required=True, help="Directory produced by `nerf-audit audit`")
    p0b.add_argument("--out", required=True, help="Output directory for rendered PNG charts")
    p0b.set_defaults(func=cmd_plot)

    p1 = sub.add_parser("scan-file", help="Inspect a single source/test file for silent code sabotage (unwired params, stubbed logic, 0-assert tests, silent error swallowing)")
    p1.add_argument("file")
    p1.set_defaults(func=cmd_scan_file)

    p2 = sub.add_parser("scan-diff", help="Inspect an old->new file diff for test weakening and silent code sabotage")
    p2.add_argument("--old", required=True)
    p2.add_argument("--new", required=True)
    p2.add_argument("--path", default="")
    p2.set_defaults(func=cmd_scan_diff)

    p3 = sub.add_parser("scan-git", help="Scan unified diffs of a Git repository for silent code sabotage (zero tickets required)")
    p3.add_argument("--repo", required=True)
    p3.add_argument("--since", default="2025-11-30")
    p3.add_argument("--max-commits", type=int, default=1200)
    p3.add_argument("--out", default="")
    p3.set_defaults(func=cmd_scan_git)

    p3b = sub.add_parser("scan-head", help="Scan current working-tree HEAD of a repository for uncaught silent code defects")
    p3b.add_argument("--repo", required=True)
    p3b.add_argument("--out", default="")
    p3b.set_defaults(func=cmd_scan_head)

    p4 = sub.add_parser("calibrate", help="Compute Horvitz-Thompson recall-calibrated prevalence + 95%% CIs")
    p4.add_argument("--population", required=True)
    p4.add_argument("--verdicts", required=True)
    p4.add_argument("--out", default="")
    p4.set_defaults(func=cmd_calibrate)

    p5 = sub.add_parser("credits", help="Compute per-(account, plan) hourly-minimum overage credit drawdown ledger")
    p5.add_argument("--snapshots", required=True, help="JSON list of {ts, balance, account_id, plan_type}")
    p5.add_argument("--usd-per-credit", type=float, default=0.04)
    p5.add_argument("--out", default="")
    p5.set_defaults(func=cmd_credits)

    p6 = sub.add_parser("blind-pack", help="Generate a stripped, randomized client-blind grading packet + private key")
    p6.add_argument("--turns", required=True, help="Path to turns.jsonl or turns.jsonl.gz from `nerf-audit audit`")
    p6.add_argument("--sample-per-client", type=int, default=50)
    p6.add_argument("--covert-only", action="store_true", help="Sample only covert-flagged episodes")
    p6.add_argument("--seed", type=int, default=42)
    p6.add_argument("--out-blind", required=True)
    p6.add_argument("--out-key", required=True)
    p6.set_defaults(func=cmd_blind_pack)

    p7 = sub.add_parser("privacy-check", help="Fail-closed zero-leak privacy scan before sharing results publicly")
    p7.add_argument("--dir", required=True, help="Directory to scan")
    p7.add_argument("--blocklist", default="", help="Comma-separated proprietary/org terms to block")
    p7.set_defaults(func=cmd_privacy_check)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
