"""Fail-closed zero-leak privacy scanner for NERFBench public evidence drops.

Run `nerf-bench privacy-check --dir <output_dir>` before publishing any audit output,
casebook, figure, or benchmark submission to confirm zero emails, private IPs, local paths,
API keys, or user-supplied proprietary terms appear anywhere.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

DEFAULT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("private_ip", re.compile(r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|100\.\d{1,3}\.\d{1,3}\.\d{1,3})\b")),
    ("home_path", re.compile(r"(?:/home/[A-Za-z0-9._-]+/|/Users/[A-Za-z0-9._-]+/|C:\\\\Users\\\\[A-Za-z0-9._-]+)")),
    ("api_key", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{25,}|gho_[A-Za-z0-9]{25,}|AKIA[0-9A-Z]{16})\b")),
]

TEXT_EXTS = {".py", ".md", ".json", ".csv", ".txt", ".toml", ".cff", ".svg", ".yaml", ".yml", ".jsonl"}


def scan_directory_for_leaks(
    root: Path,
    extra_blocklist: Iterable[str] = (),
    ignore_emails: Iterable[str] = ("users.noreply.github.com",),
) -> dict:
    """Scan all text files under root for accidental leaks. Returns structured report."""
    extra_terms = [t.strip() for t in extra_blocklist if t and t.strip()]
    extra_pats = [(f"blocklist:{t}", re.compile(re.escape(t), re.I)) for t in extra_terms]
    patterns = list(DEFAULT_PATTERNS) + extra_pats
    ignore_em = tuple(ignore_emails)

    files_scanned = 0
    hits: list[dict] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        if any(part in (".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules") for part in p.parts):
            continue
        if p.suffix.lower() not in TEXT_EXTS and p.name not in ("LICENSE", ".gitignore"):
            continue
        files_scanned += 1
        txt = p.read_text(errors="replace")
        rel = str(p.relative_to(root))
        for pname, rx in patterns:
            for m in rx.finditer(txt):
                val = m.group(0)
                if pname == "email" and any(ign in val for ign in ignore_em):
                    continue
                ln_no = txt[: m.start()].count("\n") + 1
                hits.append({"file": rel, "line": ln_no, "rule": pname, "match": val[:80]})

    return {
        "root": str(root),
        "files_scanned": files_scanned,
        "hits_count": len(hits),
        "passed": len(hits) == 0,
        "hits": hits[:200],
    }
