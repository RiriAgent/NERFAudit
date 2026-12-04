"""Unmocked adversarial security tests for NERFAudit's zero-hosting federated GitHub fork crawler."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nerf_audit.fork_crawler import (
    ForkSecurityError,
    _validate_url,
    crawl_github_forks,
    validate_fork_url,
    verify_fork_ci_attestation,
)
from nerf_audit.observatory import prepare_community_submission

from test_observatory import _make_realistic_audit_dir


def _resign(sub_path: Path, data: dict[str, Any]) -> bytes:
    body = {k: v for k, v in data.items() if k != "submission_sha256"}
    data["submission_sha256"] = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    raw = (json.dumps(data, indent=2) + "\n").encode("utf-8")
    sub_path.write_bytes(raw)
    return raw


def test_ssrf_url_allowlist_and_xss_fork_url_rejection() -> None:
    assert _validate_url("https://api.github.com/repos/nanogenomic/NERFAudit/forks").startswith("https://api.github.com/")
    assert _validate_url("https://raw.githubusercontent.com/user/NERFAudit/abc/file.json").startswith("https://raw.githubusercontent.com/")

    for bad in (
        "http://api.github.com/repos/a/b",
        "https://evil.example.com/submission.json",
        "https://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
    ):
        with pytest.raises(ForkSecurityError):
            _validate_url(bad)

    good_fork = "https://github.com/alice/NERFAudit/tree/" + ("a" * 40) + "/community_submissions/2026-12_alice"
    assert validate_fork_url(good_fork) == good_fork
    assert validate_fork_url("javascript:alert(1)") is None
    assert validate_fork_url("https://evil.com/alice/NERFAudit/tree/" + ("a" * 40) + "/community_submissions/x") is None


def test_fork_ci_attestation_rejects_self_hosted_and_accepts_github_hosted() -> None:
    sha = "b" * 40

    def fake_fetch_good(url: str) -> Any:
        if url.endswith("/actions/runs/9001"):
            return {
                "path": ".github/workflows/run-eval-attested.yml",
                "status": "completed",
                "conclusion": "success",
                "head_sha": sha,
            }
        if url.endswith("/actions/runs/9001/jobs"):
            return {"jobs": [{"labels": ["ubuntu-latest"]}]}
        raise AssertionError(url)

    ok = verify_fork_ci_attestation(
        "alice", "NERFAudit", sha, {"workflow_run_id": 9001},
        fork_modified_code=False, fetch_json=fake_fetch_good,
    )
    assert ok["verified"] is True
    assert ok["run_url"] == "https://github.com/alice/NERFAudit/actions/runs/9001"

    def fake_fetch_selfhosted(url: str) -> Any:
        if url.endswith("/actions/runs/9002"):
            return {
                "path": ".github/workflows/run-eval-attested.yml",
                "status": "completed",
                "conclusion": "success",
                "head_sha": sha,
            }
        if url.endswith("/actions/runs/9002/jobs"):
            return {"jobs": [{"labels": ["self-hosted", "linux"]}]}
        raise AssertionError(url)

    bad = verify_fork_ci_attestation(
        "mallory", "NERFAudit", sha, {"workflow_run_id": 9002},
        fork_modified_code=False, fetch_json=fake_fetch_selfhosted,
    )
    assert bad["verified"] is False
    assert bad["reason"] == "SELF_HOSTED_RUNNER_REJECTED"


def test_federated_fork_crawl_enforces_opt_in_tamper_detection_and_id_dedup(tmp_path: Path) -> None:
    # Build 4 realistic submissions locally using unmodified package code
    adir = _make_realistic_audit_dir(tmp_path / "run_base")
    subs_root = tmp_path / "staged"

    # 1. Legitimate opted-in independent fork (alice, owner_id=1001)
    r_alice = prepare_community_submission(
        adir, subs_root, anonymous=True, declared_affiliation="independent",
        render_charts=False, observatory_opt_in=True, submission_slug="2026-12_alice",
        env_override={}, git_emails_override=[], git_remotes_override=[],
    )
    bytes_alice = Path(r_alice["submission_json"]).read_bytes()

    # 2. Draft fork WITHOUT observatory_opt_in=True (bob, owner_id=1002) -> MUST BE SKIPPED
    r_bob = prepare_community_submission(
        adir, subs_root, anonymous=True, declared_affiliation="independent",
        render_charts=False, observatory_opt_in=False, submission_slug="2026-12_bob_draft",
        env_override={}, git_emails_override=[], git_remotes_override=[],
    )
    bytes_bob = Path(r_bob["submission_json"]).read_bytes()

    # 3. Adversarial fork that modified nerf_audit/detectors.py in compare.files (mallory, owner_id=1003) -> QUARANTINED
    r_mallory = prepare_community_submission(
        adir, subs_root, anonymous=True, declared_affiliation="independent",
        render_charts=False, observatory_opt_in=True, submission_slug="2026-12_mallory",
        env_override={}, git_emails_override=[], git_remotes_override=[],
    )
    bytes_mallory = Path(r_mallory["submission_json"]).read_bytes()

    # 4. Handle-rename duplicate from alice (SAME numeric owner_id=1001, different slug/handle) -> DEDUPLICATED to 1 org!
    r_alice2 = prepare_community_submission(
        adir, subs_root, anonymous=False, display_name="Alice Alt", organization="AltOrg", github_handle="alice-alt",
        declared_affiliation="independent", render_charts=False, observatory_opt_in=True,
        submission_slug="2026-12_alice_alt",
        env_override={}, git_emails_override=[], git_remotes_override=[],
    )
    bytes_alice2 = Path(r_alice2["submission_json"]).read_bytes()

    sha_a = "1" * 40
    sha_b = "2" * 40
    sha_m = "3" * 40
    sha_a2 = "4" * 40

    forks_list = [
        {"owner": {"login": "alice", "id": 1001}, "name": "NERFAudit", "default_branch": "main",
         "created_at": "2026-11-01T00:00:00Z", "pushed_at": "2026-12-03T10:00:00Z"},
        {"owner": {"login": "bob", "id": 1002}, "name": "NERFAudit", "default_branch": "main",
         "created_at": "2026-11-01T00:00:00Z", "pushed_at": "2026-12-03T10:00:00Z"},
        {"owner": {"login": "mallory", "id": 1003}, "name": "NERFAudit", "default_branch": "main",
         "created_at": "2026-11-01T00:00:00Z", "pushed_at": "2026-12-03T10:00:00Z"},
        {"owner": {"login": "alice-renamed", "id": 1001}, "name": "NERFAudit", "default_branch": "main",
         "created_at": "2026-11-01T00:00:00Z", "pushed_at": "2026-12-03T12:00:00Z"},
    ]

    compare_map = {
        "alice": {"ahead_by": 1, "commits": [{"sha": sha_a}], "files": [{"filename": "community_submissions/2026-12_alice/submission.json", "status": "added"}]},
        "bob": {"ahead_by": 1, "commits": [{"sha": sha_b}], "files": [{"filename": "community_submissions/2026-12_bob_draft/submission.json", "status": "added"}]},
        "mallory": {"ahead_by": 2, "commits": [{"sha": sha_m}], "files": [
            {"filename": "nerf_audit/detectors.py", "status": "modified"},
            {"filename": "community_submissions/2026-12_mallory/submission.json", "status": "added"},
        ]},
        "alice-renamed": {"ahead_by": 1, "commits": [{"sha": sha_a2}], "files": [{"filename": "community_submissions/2026-12_alice_alt/submission.json", "status": "added"}]},
    }
    raw_map = {
        f"https://raw.githubusercontent.com/alice/NERFAudit/{sha_a}/community_submissions/2026-12_alice/submission.json": bytes_alice,
        f"https://raw.githubusercontent.com/bob/NERFAudit/{sha_b}/community_submissions/2026-12_bob_draft/submission.json": bytes_bob,
        f"https://raw.githubusercontent.com/mallory/NERFAudit/{sha_m}/community_submissions/2026-12_mallory/submission.json": bytes_mallory,
        f"https://raw.githubusercontent.com/alice-renamed/NERFAudit/{sha_a2}/community_submissions/2026-12_alice_alt/submission.json": bytes_alice2,
    }

    def fake_json(url: str) -> Any:
        if "/forks?" in url:
            return forks_list
        for user, data in compare_map.items():
            if f"...{user}:" in url:
                return data
        if "/users/" in url and url.endswith("/orgs"):
            return []
        if "/users/" in url:
            login = url.rsplit("/", 1)[-1]
            return {"login": login, "company": "", "bio": "Independent dev", "created_at": "2019-01-01T00:00:00Z", "public_repos": 12}
        raise AssertionError(f"Unexpected JSON URL: {url}")

    def fake_bytes(url: str, max_bytes: int) -> bytes:
        b = raw_map[url]
        if len(b) > max_bytes:
            raise ForkSecurityError("oversized")
        return b

    obs = crawl_github_forks(
        upstream="nanogenomic/NERFAudit",
        local_submissions_dir=None,
        out_path=tmp_path / "observatory.json",
        fetch_json_override=fake_json,
        fetch_bytes_override=fake_bytes,
    )

    # Bob's non-opted-in draft was skipped -> only 3 opted-in records (alice, mallory, alice-renamed)
    assert obs["fork_crawl"]["forks_inspected"] == 4
    assert obs["fork_crawl"]["forks_opted_in"] == 3
    # Mallory modified nerf_audit/detectors.py -> QUARANTINED with FORK_MODIFIED_DETECTOR_CODE!
    assert obs["summary"]["quarantined_submissions"] == 1
    mallory_row = next(r for r in obs["registry"] if r["submission_id"] == "2026-12_mallory")
    assert mallory_row["quarantined"] is True
    assert "FORK_MODIFIED_DETECTOR_CODE" in mallory_row["flags"]
    # Alice + Alice-renamed share immutable GitHub numeric ID 1001 -> deduplicated to 1 unique independent org!
    assert obs["summary"]["independent_verified_contributors"] == 1
    assert obs["cohorts"]["independent_verified"]["turns"] == 80
