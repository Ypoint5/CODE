# Debugging Guide

This file helps humans and Codex locate problems quickly.

---

## Basic check order

1. Read the full traceback.
2. Read docs/CODEX_STATE.md.
3. Read docs/ARCHITECTURE.md.
4. Read docs/FUNCTIONS.md.
5. Read docs/FEATURE_MAP.md.
6. Read docs/MODULE_PATTERNS.md.
7. Read logs/latest.log.
8. Check related tests.
9. Use git status and git diff to inspect the change scope.
10. Check docs/DATA_SOURCES.md if external data is involved.
11. Check docs/SECRETS.md if credentials are involved.

---

## Common commands

Run program:

```bash
python -m app.main
```

Run tests:

```bash
python -m pytest -q
```

Check Git changes:

```bash
git status
git diff
```

Windows change check:

```powershell
.\scripts\codex_check_changes.ps1
```

---

## If Codex edits unrelated files

Tell Codex:

```text
Stop. Run git status and git diff first. List all changed files and classify them as planned changes, out-of-plan changes, or files that should be reverted.
```

---

## If Codex forgets context

Tell Codex:

```text
Stop. Restore context first by reading AGENTS.md, docs/CODEX_STATE.md, docs/ARCHITECTURE.md, docs/FUNCTIONS.md, docs/FEATURE_MAP.md, docs/MODULE_PATTERNS.md, and docs/DEBUGGING.md. Then summarize the current state before continuing.
```

---

## If a similar module is inconsistent

Check:

```text
docs/MODULE_PATTERNS.md
existing similar modules
related tests
docs/FEATURE_MAP.md
```

Ask Codex to align the module with the shared pattern before adding new one-off structure.

---

## If secrets are involved

Check:

```text
.env
.env.example
.gitignore
docs/SECRETS.md
logs/
```

Make sure no real secret is committed or logged.

---

## If external data is involved

Check:

```text
docs/DATA_SOURCES.md
data/source_registry.jsonl
data/raw/
data/processed/
```

Make sure source URLs and access times are recorded.

---

## If a data pipeline repeats full downloads

Check:

```text
docs/DATA_PIPELINE.md
data/state/
data/source_registry.jsonl
```

Ask Codex to add an incremental key, checkpoint, cursor, watermark, timestamp, page token, version, or hash when practical.

---

## If cache grows too large

Check:

```text
docs/CACHE_POLICY.md
data/cache/
scripts/cleanup_cache.ps1
```

Ask Codex to apply the documented TTL or size-based cleanup policy.

---

## If PowerShell output shows mojibake or garbled Chinese

Treat this as a PowerShell/terminal output encoding problem first, not as proof that UTF-8 source files are damaged.

Check in this order:

1. Verify whether the file bytes are valid UTF-8 with a targeted inspection command before editing the file.
2. Check PowerShell output settings:

```powershell
[Console]::OutputEncoding
$OutputEncoding
chcp
```

3. For a temporary UTF-8 console session, test:

```powershell
chcp 65001
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$OutputEncoding = [System.Text.UTF8Encoding]::new()
$env:PYTHONIOENCODING = "utf-8"
```

4. When reading or writing text in PowerShell, use explicit UTF-8 options where supported:

```powershell
Get-Content .\pathile.md -Encoding utf8
Set-Content .\pathile.md -Encoding utf8
```

5. Do not mass-convert source files, rewrite comments, remove Chinese UI text, or change repository encoding unless byte-level inspection proves the source file itself is corrupt.
6. If the file is valid UTF-8 but the terminal is garbled, fix the terminal/session encoding and document the root cause as an output encoding issue.

Observed case (2026-07-10):

- A PDF diagnostic command printed Chinese filenames and phonetic symbols through the default Windows PowerShell encoding and raised `UnicodeEncodeError` / displayed mojibake.
- The PDF bytes and extracted Unicode text were valid. Setting `PYTHONIOENCODING=utf-8` for the diagnostic process fixed the output.
- No PDF or source files were re-encoded.

Confirmed again (2026-07-13):

- A textbook revalidation diagnostic initially displayed mojibake and then raised `UnicodeEncodeError` while printing valid Chinese filenames through the default console encoding.
- Re-running only the diagnostic with `$env:PYTHONIOENCODING="utf-8"` displayed the same stored filenames correctly.
- No manifest, PDF, database text, or source file was re-encoded to address the terminal-only issue.

---

## If a command may clear data

Do not run destructive commands without explicit user permission for the exact target scope.

Destructive operations include:

```text
DROP TABLE
TRUNCATE
broad DELETE
rm -rf or Remove-Item -Recurse on data paths
database reset
state reset
cache purge
UI snapshot purge
raw data cleanup
backup deletion
export overwrite when old output is not backed up
```

Required checks:

1. Run or design a dry-run first.
2. Show target tables/paths and expected row/file counts.
3. Confirm the operation is explicitly approved by the user or by a documented, opt-in retention policy.
4. Create or verify a backup when practical.
5. Log the action, reason, timestamp, target scope, counts, and backup path.
6. If permission is ambiguous, stop and ask. Do not clear data.

---

## OpenAI classroom returns a local fallback

Observed case (2026-07-10):

- The configured key authenticated successfully and could list models.
- The former default `gpt-5.6` returned `model_not_found`; the supported default was corrected to `gpt-5.5`.
- Text generation then returned HTTP 429. A minimal starter-model diagnostic returned `billing_not_active`, proving this was not a missing-key problem.
- `openai_llm.py` now distinguishes `billing_not_active` / `insufficient_quota` from ordinary `rate_limit_exceeded` without exposing the provider body or key.
- The UI shows a controlled local one-question fallback while billing/quota is unavailable.

Next action:
- Enable API billing/quota for the project that owns the reused key, then retry the classroom. Do not create, print, or rotate a key merely to fix inactive billing.
