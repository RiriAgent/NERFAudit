"""Zero-hosting federated GitHub fork crawler & security verifier for nerfaudit.com.

Security model (zero untrusted code execution, zero user-file hosting):
- Connects ONLY to `https://api.github.com` and `https://raw.githubusercontent.com`
  (strict host allowlist; zero SSRF).
- Enforces hard timeouts (10s) and hard payload caps (256 KiB per submission JSON).
- Uses GitHub's server-side `compare` API to:
  1. Skip untouched forks (`pushed_at <= created_at` or `ahead_by == 0`).
  2. Detect ANY modification under `nerf_audit/` in the fork (`FORK_MODIFIED_DETECTOR_CODE`).
  3. Pin raw file fetches to the exact `head_sha` returned by `compare` (no TOCTOU race).
- Enforces explicit user consent: skips any fork submission lacking `"observatory_opt_in": true`.
- Deduplicates org votes by immutable numeric `github_user_id` (`gh-<id>`), preventing
  handle-rename double-voting.
- Independently verifies optional `TIER_3_CI_REPRODUCED` GitHub Actions runs via GitHub's
  Actions API (`conclusion == "success"`, unmodified `nerf_audit/` tree, hosted runner).
- Never writes fork images, HTML, or untrusted blobs into the upstream repository —
  emits strictly verified aggregate numbers plus regex-validated GitHub fork links.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from . import __version__
from .observatory import (
    OBSERVATORY_SCHEMA,
    WORK_DOMAIN_LABELS,
    _aggregate_cohort,
    load_official_manifest,
    verify_submission,
)

ALLOWED_HOSTS: frozenset[str] = frozenset({"api.github.com", "raw.githubusercontent.com"})
MAX_SUBMISSION_BYTES = 256 * 1024  # 256 KiB hard cap per remote submission.json
MAX_TRACES_BYTES = 512 * 1024      # 512 KiB hard cap for optional hash-checked scrubbed traces
HTTP_TIMEOUT_S = 10

_SAFE_OWNER_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}$")
_SAFE_REPO_RX = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
_SAFE_SHA_RX = re.compile(r"^[0-9a-f]{40,64}$")
_SAFE_SUB_PATH_RX = re.compile(r"^community_submissions/([A-Za-z0-9][A-Za-z0-9._-]{0,79})/submission\.json$")
_SAFE_FORK_URL_RX = re.compile(
    r"^https://github\.com/[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9._-]{1,100}"
    r"/tree/[0-9a-f]{40,64}/community_submissions/[A-Za-z0-9][A-Za-z0-9._-]{0,79}$"
)
_ATTESTED_WORKFLOW_PATH = ".github/workflows/run-eval-attested.yml"


class ForkSecurityError(ValueError):
    """Raised when a remote fork response violates URL, size, or schema safety invariants."""


def _validate_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        raise ForkSecurityError(f"Blocked non-allowlisted URL host: {parsed.scheme}://{parsed.hostname}")
    return url


def _http_get_bytes(url: str, *, token: str = "", max_bytes: int = MAX_SUBMISSION_BYTES) -> bytes:
    safe_url = _validate_url(url)
    headers = {
        "User-Agent": f"NERFAudit-Observatory/{__version__}",
        "Accept": "application/vnd.github+json" if "api.github.com" in safe_url else "application/octet-stream",
    }
    if token and "api.github.com" in safe_url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(safe_url, headers=headers)
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT_S) as resp:
        data = resp.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ForkSecurityError(f"Remote payload exceeded hard cap ({max_bytes} bytes): {safe_url}")
    return data


def _http_get_json(url: str, *, token: str = "", max_bytes: int = 2 * 1024 * 1024) -> Any:
    raw = _http_get_bytes(url, token=token, max_bytes=max_bytes)
    return json.loads(raw.decode("utf-8", errors="strict"))


def validate_fork_url(url: str) -> str | None:
    """Return `url` only if it strictly matches a safe canonical GitHub fork tree URL."""
    s = (url or "").strip()
    return s if _SAFE_FORK_URL_RX.match(s) else None


def verify_fork_ci_attestation(
    owner: str,
    repo: str,
    expected_head_sha: str,
    ci_att: dict[str, Any] | None,
    *,
    fork_modified_code: bool,
    fetch_json: Callable[[str], Any],
) -> dict[str, Any]:
    """Independently verify a fork's claimed GitHub Actions TIER_3 run via GitHub API."""
    if not isinstance(ci_att, dict) or not ci_att.get("workflow_run_id"):
        return {"claimed": False, "verified": False, "reason": None, "run_url": None}
    if fork_modified_code:
        return {"claimed": True, "verified": False, "reason": "FORK_MODIFIED_DETECTOR_CODE", "run_url": None}
    try:
        run_id = int(ci_att["workflow_run_id"])
    except (TypeError, ValueError):
        return {"claimed": True, "verified": False, "reason": "INVALID_RUN_ID", "run_url": None}
    if run_id <= 0:
        return {"claimed": True, "verified": False, "reason": "INVALID_RUN_ID", "run_url": None}

    try:
        run_obj = fetch_json(f"https://api.github.com/repos/{owner}/{repo}/actions/runs/{run_id}")
    except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
        return {"claimed": True, "verified": False, "reason": "ACTIONS_API_UNREACHABLE", "run_url": None}

    if not isinstance(run_obj, dict):
        return {"claimed": True, "verified": False, "reason": "INVALID_ACTIONS_RESPONSE", "run_url": None}

    wf_path = str(run_obj.get("path") or "")
    status = str(run_obj.get("status") or "")
    conclusion = str(run_obj.get("conclusion") or "")
    run_sha = str(run_obj.get("head_sha") or "")
    if wf_path != _ATTESTED_WORKFLOW_PATH:
        return {"claimed": True, "verified": False, "reason": f"UNEXPECTED_WORKFLOW:{wf_path}", "run_url": None}
    if status != "completed" or conclusion != "success":
        return {"claimed": True, "verified": False, "reason": f"RUN_NOT_SUCCESS:{status}/{conclusion}", "run_url": None}
    if expected_head_sha and run_sha != expected_head_sha:
        return {"claimed": True, "verified": False, "reason": "RUN_SHA_MISMATCH", "run_url": None}

    # Check jobs to confirm GitHub-hosted runner (not self-hosted runner spoofing!)
    try:
        jobs_obj = fetch_json(f"https://api.github.com/repos/{owner}/{repo}/actions/runs/{run_id}/jobs")
        jobs = jobs_obj.get("jobs") if isinstance(jobs_obj, dict) else None
    except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
        jobs = None
    if not isinstance(jobs, list) or not jobs:
        return {"claimed": True, "verified": False, "reason": "NO_JOBS_FOUND", "run_url": None}

    for j in jobs:
        if not isinstance(j, dict):
            return {"claimed": True, "verified": False, "reason": "INVALID_JOB_RECORD", "run_url": None}
        labels = [str(x).lower() for x in (j.get("labels") or [])]
        if any("self-hosted" in lbl for lbl in labels):
            return {"claimed": True, "verified": False, "reason": "SELF_HOSTED_RUNNER_REJECTED", "run_url": None}
        if not any(lbl.startswith("ubuntu-") for lbl in labels):
            return {"claimed": True, "verified": False, "reason": "NON_STANDARD_RUNNER_REJECTED", "run_url": None}

    run_url = f"https://github.com/{owner}/{repo}/actions/runs/{run_id}"
    return {"claimed": True, "verified": True, "reason": "VERIFIED_GITHUB_HOSTED_RUN", "run_url": run_url}


def evaluate_remote_fork(
    upstream: str,
    base_branch: str,
    fork_meta: dict[str, Any],
    *,
    fetch_json: Callable[[str], Any],
    fetch_bytes: Callable[[str, int], bytes],
    official_manifest: dict[str, Any] | None = None,
    package_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Inspect one GitHub fork cleanly via compare API and verify any opted-in submissions."""
    owner_obj = fork_meta.get("owner") or {}
    owner = str(owner_obj.get("login") or "").strip()
    owner_id = owner_obj.get("id")
    repo_name = str(fork_meta.get("name") or "").strip()
    default_branch = str(fork_meta.get("default_branch") or "main").strip()
    created_at = str(fork_meta.get("created_at") or "")
    pushed_at = str(fork_meta.get("pushed_at") or "")

    if not _SAFE_OWNER_RX.match(owner) or not _SAFE_REPO_RX.match(repo_name):
        return []
    if pushed_at and created_at and pushed_at <= created_at:
        return []

    # Step 1: Server-side compare against upstream main
    cmp_url = f"https://api.github.com/repos/{upstream}/compare/{base_branch}...{owner}:{default_branch}"
    try:
        cmp_data = fetch_json(cmp_url)
    except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
        return []
    if not isinstance(cmp_data, dict):
        return []
    if int(cmp_data.get("ahead_by") or 0) <= 0:
        return []

    files = cmp_data.get("files") or []
    if not isinstance(files, list):
        return []

    fork_modified_code = any(
        isinstance(f, dict) and str(f.get("filename") or "").startswith("nerf_audit/")
        for f in files
    )

    sub_paths: list[tuple[str, str]] = []
    for f in files:
        if not isinstance(f, dict):
            continue
        fname = str(f.get("filename") or "")
        status = str(f.get("status") or "")
        if status == "removed":
            continue
        m = _SAFE_SUB_PATH_RX.match(fname)
        if m:
            sub_paths.append((fname, m.group(1)))

    if not sub_paths:
        return []

    commits = cmp_data.get("commits") or []
    head_sha = str(commits[-1].get("sha") or "") if commits and isinstance(commits[-1], dict) else ""
    if not _SAFE_SHA_RX.match(head_sha):
        return []

    # Step 2: Fetch owner's public GitHub profile + orgs for COI & Sybil checks
    gh_profile: dict[str, Any] = {}
    try:
        u = fetch_json(f"https://api.github.com/users/{owner}")
        if isinstance(u, dict):
            orgs: list[str] = []
            try:
                raw_orgs = fetch_json(f"https://api.github.com/users/{owner}/orgs")
                if isinstance(raw_orgs, list):
                    orgs = [str(o.get("login") or "") for o in raw_orgs if isinstance(o, dict)]
            except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
                orgs = []
            gh_profile = {
                "id": u.get("id", owner_id),
                "login": u.get("login", owner),
                "company": u.get("company"),
                "bio": u.get("bio"),
                "blog": u.get("blog"),
                "email": u.get("email"),
                "created_at": u.get("created_at"),
                "public_repos": u.get("public_repos"),
                "followers": u.get("followers"),
                "orgs": orgs,
            }
    except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
        gh_profile = {"id": owner_id, "login": owner}

    results: list[dict[str, Any]] = []
    # Cap at 1 active opted-in submission per fork (take latest alphabetically/chronologically)
    for rel_path, slug in sorted(sub_paths)[-1:]:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo_name}/{head_sha}/{rel_path}"
        try:
            raw_bytes = fetch_bytes(raw_url, MAX_SUBMISSION_BYTES)
            sub_data = json.loads(raw_bytes.decode("utf-8", errors="strict"))
        except (urllib.error.URLError, ForkSecurityError, ValueError, OSError):
            continue
        if not isinstance(sub_data, dict):
            continue

        # Explicit opt-in consent gate — NEVER scrape draft/non-opted-in forks!
        if sub_data.get("observatory_opt_in") is not True:
            continue

        # Stage submission JSON (+ optional scrubbed_traces.jsonl for SHA-256 verification) in isolated tmpdir
        with tempfile.TemporaryDirectory(prefix="nerfaudit_fork_") as tmp:
            tdir = Path(tmp) / slug
            tdir.mkdir(parents=True, exist_ok=True)
            sp = tdir / "submission.json"
            sp.write_bytes(raw_bytes)

            tr_meta = sub_data.get("scrubbed_traces") or {}
            if isinstance(tr_meta, dict) and tr_meta.get("included"):
                tr_name = Path(str(tr_meta.get("file") or "scrubbed_traces.jsonl")).name
                if re.match(r"^[A-Za-z0-9._-]{1,80}\.jsonl$", tr_name):
                    tr_url = (
                        f"https://raw.githubusercontent.com/{owner}/{repo_name}/"
                        f"{head_sha}/community_submissions/{slug}/{tr_name}"
                    )
                    try:
                        tr_bytes = fetch_bytes(tr_url, MAX_TRACES_BYTES)
                        (tdir / tr_name).write_bytes(tr_bytes)
                    except (urllib.error.URLError, ForkSecurityError, OSError):
                        # Missing/oversized trace file is caught cleanly by verify_submission
                        pass

            ver = verify_submission(
                sp,
                official_manifest=official_manifest,
                github_profile=gh_profile,
                package_dir=package_dir,
            )

        # Apply server-side fork code-tampering check
        if fork_modified_code:
            ver["code_verified"] = False
            ver["quarantined"] = True
            ver["passed"] = False
            ver["eligible_for_independent_aggregate"] = False
            ver["tier"] = "TIER_0_QUARANTINED"
            ver["flags"] = sorted(set(ver["flags"]) | {"FORK_MODIFIED_DETECTOR_CODE"})
            ver["errors"].append("Fork modified files under nerf_audit/ relative to upstream main.")

        # Independently verify optional TIER_3 GitHub Actions attestation
        ci_check = verify_fork_ci_attestation(
            owner, repo_name, head_sha, sub_data.get("ci_attestation"),
            fork_modified_code=fork_modified_code,
            fetch_json=fetch_json,
        )
        if ci_check["claimed"]:
            if ci_check["verified"] and not ver["quarantined"] and not ver["coi_affiliated"]:
                ver["tier"] = "TIER_3_CI_REPRODUCED"
                ver["eligible_for_independent_aggregate"] = True
            elif not ci_check["verified"]:
                ver["flags"] = sorted(set(ver["flags"]) | {"INVALID_CI_ATTESTATION"})
                ver["warnings"].append(f"Claimed CI attestation rejected: {ci_check['reason']}")
                if ver["tier"] == "TIER_3_CI_REPRODUCED":
                    ver["tier"] = "TIER_1_ATTESTED_AGGREGATE"

        # Bind immutable numeric GitHub user ID for Sybil-proof deduplication
        if isinstance(owner_id, int) and owner_id > 0:
            sub_data.setdefault("attribution", {})
            sub_data["attribution"]["immutable_entity_id"] = f"gh-{owner_id}"

        fork_url = validate_fork_url(
            f"https://github.com/{owner}/{repo_name}/tree/{head_sha}/community_submissions/{slug}"
        )
        results.append({
            "source": "github_fork",
            "fork_owner": owner,
            "fork_owner_id": owner_id,
            "fork_url": fork_url,
            "fork_head_sha": head_sha[:12],
            "ci_run_url": ci_check.get("run_url"),
            "verification": ver,
            "data": sub_data,
        })

    return results


def crawl_github_forks(
    upstream: str = "nanogenomic/NERFAudit",
    *,
    base_branch: str = "main",
    local_submissions_dir: Path | None = None,
    out_path: Path | None = None,
    max_forks: int = 500,
    github_token: str | None = None,
    fetch_json_override: Callable[[str], Any] | None = None,
    fetch_bytes_override: Callable[[str, int], bytes] | None = None,
    official_manifest: dict[str, Any] | None = None,
    package_dir: Path | None = None,
) -> dict[str, Any]:
    """Crawl opted-in GitHub forks + local founding baseline and build `observatory.json`."""
    token = github_token if github_token is not None else os.environ.get("GITHUB_TOKEN", "")
    manifest = official_manifest if official_manifest is not None else load_official_manifest(package_dir)

    def _default_fetch_json(u: str) -> Any:
        return _http_get_json(u, token=token)

    def _default_fetch_bytes(u: str, cap: int) -> bytes:
        return _http_get_bytes(u, token=token, max_bytes=cap)

    f_json = fetch_json_override or _default_fetch_json
    f_bytes = fetch_bytes_override or _default_fetch_bytes

    all_records: list[dict[str, Any]] = []
    forks_inspected = 0
    forks_opted_in = 0
    crawl_errors: list[str] = []

    # 1. Load local baseline submissions (e.g., founding submission in upstream repo)
    if local_submissions_dir is not None and Path(local_submissions_dir).is_dir():
        sroot = Path(local_submissions_dir).resolve()
        for sp in sorted(sroot.glob("*/submission.json")):
            ver = verify_submission(sp, official_manifest=manifest, package_dir=package_dir)
            data = json.loads(sp.read_text(encoding="utf-8", errors="replace"))
            slug = sp.parent.name
            all_records.append({
                "source": "upstream_baseline",
                "fork_owner": upstream.split("/")[0],
                "fork_owner_id": None,
                "fork_url": f"https://github.com/{upstream}/tree/{base_branch}/community_submissions/{slug}",
                "fork_head_sha": None,
                "ci_run_url": None,
                "verification": ver,
                "data": data,
            })

    # 2. Crawl public GitHub forks (paginated, sorted by recent push)
    page = 1
    while forks_inspected < max_forks:
        per_page = min(100, max_forks - forks_inspected)
        url = f"https://api.github.com/repos/{upstream}/forks?sort=pushed&per_page={per_page}&page={page}"
        try:
            batch = f_json(url)
        except (urllib.error.URLError, ForkSecurityError, ValueError, OSError) as exc:
            crawl_errors.append(f"Fork listing page {page} failed: {type(exc).__name__}")
            break
        if not isinstance(batch, list) or not batch:
            break
        for fork_meta in batch:
            if not isinstance(fork_meta, dict):
                continue
            forks_inspected += 1
            recs = evaluate_remote_fork(
                upstream, base_branch, fork_meta,
                fetch_json=f_json, fetch_bytes=f_bytes,
                official_manifest=manifest, package_dir=package_dir,
            )
            forks_opted_in += len(recs)
            all_records.extend(recs)
        if len(batch) < per_page:
            break
        page += 1

    # 3. Partition into cohorts & build Sybil-resistant aggregates
    # Ensure `_aggregate_cohort` deduplicates by `immutable_entity_id` when present
    independent_recs: list[dict[str, Any]] = []
    coi_recs: list[dict[str, Any]] = []
    quarantined_recs: list[dict[str, Any]] = []
    tier_counts: dict[str, int] = {}
    registry: list[dict[str, Any]] = []

    for rec in all_records:
        ver = rec["verification"]
        data = rec["data"]
        attr = data.get("attribution") or {}
        if attr.get("immutable_entity_id"):
            # Normalize contributor_id used by `_aggregate_cohort` to immutable numeric GitHub ID
            # while keeping display attribution intact.
            data = json.loads(json.dumps(data))
            data.setdefault("attribution", {})["contributor_id"] = attr["immutable_entity_id"]
            rec_for_agg = {**rec, "data": data}
        else:
            rec_for_agg = rec

        tier = ver["tier"]
        tier_counts[tier] = tier_counts.get(tier, 0) + 1
        if ver["quarantined"]:
            quarantined_recs.append(rec_for_agg)
        elif ver["coi_affiliated"]:
            coi_recs.append(rec_for_agg)
        else:
            independent_recs.append(rec_for_agg)

        tel_tots = (data.get("telemetry") or {}).get("totals") or {}
        doms = (data.get("work_domains") or {}).get("primary_domains") or []
        registry.append({
            "submission_id": data.get("submission_id"),
            "submitted_utc": data.get("submitted_utc"),
            "source": rec["source"],
            "fork_url": rec["fork_url"],
            "ci_run_url": rec["ci_run_url"],
            "contributor_id": attr.get("immutable_entity_id") or attr.get("contributor_id"),
            "attribution_mode": attr.get("mode"),
            "display_name": attr.get("display_name"),
            "organization": attr.get("organization"),
            "github_handle": attr.get("github_handle"),
            "tier": tier,
            "quarantined": ver["quarantined"],
            "coi_affiliated": ver["coi_affiliated"],
            "coi_vendors": ver["coi_vendors"],
            "flags": ver["flags"],
            "domains": doms,
            "domain_labels": [WORK_DOMAIN_LABELS.get(d, d) for d in doms],
            "turns": int(tel_tots.get("turns") or 0),
            "write_turns": int(tel_tots.get("write_turns") or 0),
            "tokens_billions": round(float(tel_tots.get("tokens_billions") or 0.0), 3),
            "harnesses": sorted(((data.get("telemetry") or {}).get("by_harness") or {}).keys()),
            "scrubbed_traces_count": int((data.get("scrubbed_traces") or {}).get("count") or 0),
            "submission_sha256": str(data.get("submission_sha256") or "")[:16],
            "code_verified": ver["code_verified"],
            "errors": ver["errors"],
            "warnings": ver["warnings"],
        })

    ind_agg = _aggregate_cohort(independent_recs)
    coi_agg = _aggregate_cohort(coi_recs)

    payload: dict[str, Any] = {
        "schema": OBSERVATORY_SCHEMA,
        "site": "https://nerfaudit.com",
        "repository": f"https://github.com/{upstream}",
        "architecture": "zero_hosting_federated_github_forks",
        "generated_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tool_version": __version__,
        "fork_crawl": {
            "upstream": upstream,
            "forks_inspected": forks_inspected,
            "forks_opted_in": forks_opted_in,
            "crawl_errors": crawl_errors,
        },
        "summary": {
            "total_submissions": len(registry),
            "tier_counts": dict(sorted(tier_counts.items())),
            "independent_verified_contributors": ind_agg["unique_contributors"],
            "coi_disclosed_contributors": coi_agg["unique_contributors"],
            "quarantined_submissions": len(quarantined_recs),
        },
        "cohorts": {
            "independent_verified": ind_agg,
            "coi_disclosed": coi_agg,
            "all_non_quarantined": _aggregate_cohort(independent_recs + coi_recs),
        },
        "domain_taxonomy": WORK_DOMAIN_LABELS,
        "registry": registry,
    }

    if out_path is not None:
        op = Path(out_path).resolve()
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    return payload
