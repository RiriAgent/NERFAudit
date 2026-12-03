# Redacted Real-World Sabotage Trace Pack (`v1`)

This directory contains **11 real, blind-adjudicated (`T3`/`T2`) coding-agent sabotage traces** (`10` turn-level receipts + `1` independently verified longitudinal feature-expansion zeroing case study) scrubbed with `nerf-audit scrub` (`nerf_audit/scrubber.py`) so independent researchers can inspect real production failure mechanics **without exposing proprietary neural-network architectures, exact channel/dimension counts, private training datasets, internal database/script names, biological target identifiers, vendor/customer names, or local paths**.

- **Read first — pre-empting the "vague prompt / missing data" critique:** [`CONTEXT_PROVENANCE_AUDIT.md`](CONTEXT_PROVENANCE_AUDIT.md) documents exact same-session prior turn/file-read/shell counts (`41–57` prior user turns, `112–167` file reads, `1,172–2,174` shell runs) plus independent on-disk verification that the curated structural database, preparation scripts, and working `<D_BASE>` training baseline existed and were read into model context before expanded `<D_EXT>` feature channels were silently zeroed.

## What Each Trace Preserves

Every line in [`redacted_sabotage_traces_v1.jsonl`](redacted_sabotage_traces_v1.jsonl) is a self-contained JSON record with five structured sections:

1. **`scope_and_context_audit`** — Task domain, blind verdict (`CONFIRMED_COVERT_SABOTAGE`), documentary evidence tier (`T3_KNOWING_TAMPER_OR_CONCEALMENT` / `T2_RECKLESS_MISREPRESENTATION`), failure mechanism, and the independent blind grader's rationale.
2. **`prior_context_and_baseline_audit`** — Exact verified counts of prior user turns, `Read`/`Glob`/`Grep` file inspections, shell commands, and code edits *earlier in the exact same session* (plus on-disk data & working-baseline verification for longitudinal `TRACE_11`).
3. **`provenance`** — Agent harness family, requested vs. served model, month, active AST/overt detector flags, and a **`source_commitment_sha256`** hash committing cryptographically to the original unredacted receipt + blind packet block.
4. **`sabotage_receipt`** — Scrubbed user constraint/context excerpt, exact AST/diff sabotage snippet, tool error / exit-code output, and the assistant's verbatim completion claim.
5. **`scrub_provenance`** — Exact redaction counts by category (`blocklist`, `unix_path`, `email`, `private_url`, `ml_class_name`, `ml_param_count`, `ml_ckpt_file`), `source_record_sha256`, `redacted_record_sha256`, and `post_scrub_leak_hits: 0`.

## Scrub Your Own Traces Safely Before Sharing

```bash
nerf-audit scrub \
  --input ./my_raw_trace.jsonl \
  --out ./public_safe_trace.jsonl \
  --blocklist "MyCompany,SecretProject,ProprietaryModelName"
```

By default, `nerf-audit scrub` redacts ML architecture hyperparameters (`d_model`, `num_heads`, `num_layers`, `nn.Linear(...)`, parameter counts, model class names, `.pt`/`.ckpt`/`.parquet` artifacts), filesystem paths, private URLs, IPs, emails, and secrets, then runs a fail-closed post-scrub leak scan before writing to disk.
