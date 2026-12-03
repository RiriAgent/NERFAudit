# NERFAudit Community Observatory Submissions (`nerfaudit.com`)

Each subdirectory under `community_submissions/<slug>/` is a self-contained, tamper-checked, privacy-gated community audit submission contributed via GitHub Fork + Pull Request and aggregated automatically onto **[https://nerfaudit.com](https://nerfaudit.com)**.

## Directory Structure per Submission

```text
community_submissions/<YYYY-MM>_<slug>/
├── submission.json          # nerfaudit_community_submission.v2 (canonical SHA-256 + code-tree SHA-256 + COI + domains)
├── README.md                # Auto-generated PR summary card
├── charts/                  # Auto-generated scorecard.png, scorecard.svg, monthly.png, scorecard.html
└── scrubbed_traces.jsonl    # Optional fail-closed scrubbed sample traces (upgrades to Tier 2)
```

## How to Submit Your Own Run

See [`skills/nerf-audit-submit/SKILL.md`](../skills/nerf-audit-submit/SKILL.md) or [`docs/COMMUNITY_OBSERVATORY.md`](../docs/COMMUNITY_OBSERVATORY.md), or run:

```bash
nerf-audit submit-prep \
  --audit-dir ./my_nerfaudit_out \
  --out-dir ./community_submissions \
  --affiliation independent \
  --blocklist "MyCompany,SecretProject" \
  --anonymous
```
