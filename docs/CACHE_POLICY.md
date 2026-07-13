# Cache Policy

This file documents cache behavior and cleanup rules.

Cache should speed up repeated work without becoming a hidden source of stale or incorrect results.

---

## Default rule

Programs that collect or analyze data should define cache cleanup by default.

Cache cleanup should be safe, documented, repeatable, and blocked from clearing any data unless the user explicitly approves the exact scope or the project has a documented opt-in retention policy.

---

## Cache principles

1. Cache is derived and usually rebuildable, but it still must not be cleared without explicit permission or a documented opt-in retention policy.
2. Raw source backups are not cache.
3. Processed outputs are not cache unless explicitly marked as derived and rebuildable.
4. Cleanup should target temporary cache before any other data, but broad or silent deletion is not allowed.
5. Cache should have a TTL, max size, or clear retention rule.
6. Cache cleanup should be runnable manually, support dry-run where practical, and be safe to schedule only after retention rules are explicit.
7. Cache deletion should not break incremental state.
8. Secrets must never be stored in cache.
9. Cache paths must be documented.
10. Cache cleanup must never delete raw data, processed data, state, source registry, manual inputs, canonical database rows, audit evidence, or backups.
11. If cleanup is not explicitly approved or documented as opt-in retention, do not delete.

---

## Recommended folders

```text
data/cache/
data/ui_data/
data/state/
logs/
```

---

## Default cleanup policy

Suggested defaults:

```text
cache_ttl_hours: 168
cache_max_size_mb: 1024
cleanup_frequency: weekly
delete_order:
  1. temporary files explicitly covered by retention policy
  2. expired cache files explicitly covered by retention policy
  3. oversized cache files explicitly covered by retention policy
  4. old logs only if explicitly configured and approved
never_delete_by_default:
  - data/raw/
  - data/processed/
  - data/state/
  - data/ui_data/ unless the exact snapshot scope is approved
  - canonical database tables
  - source_registry
  - manual inputs
  - update_runs and provider_status
  - backups and audit evidence
```

---


---

## No unauthorized clearing

Any cache cleanup command must treat deletion as destructive unless it is explicitly covered by an opt-in retention policy and scoped to rebuildable temporary cache.

Required behavior:

1. Default to dry-run or preview when practical.
2. Show target paths, file counts, estimated size, and reason before deletion.
3. Require explicit confirmation for broad cleanup, UI data purge, state reset, log purge, backup deletion, or any operation outside temporary cache.
4. Never clear raw data, processed data, canonical database tables, source registry, manual inputs, update state, provider status, update runs, or audit evidence as part of cache cleanup.
5. If permission is ambiguous, do not clear.

---

## Cleanup command

Windows helper script:

```powershell
.\scripts\cleanup_cache.ps1
```

---

## Cache entry template

```text
## Cache: <name>

Path:
- data/cache/...

Purpose:
- ...

Producer:
- ...

Consumer:
- ...

TTL:
- ...

Max size:
- ...

Cleanup frequency:
- ...

Safe to delete:
- yes | no | conditional

Regeneration method:
- ...

Related pipeline:
- ...

Risks:
- ...
```

---

## Cache entries

### Cache: TBD

Path:
- data/cache/

Purpose:
- TBD.

Producer:
- TBD.

Consumer:
- TBD.

TTL:
- 168 hours

Max size:
- 1024 MB

Cleanup frequency:
- weekly

Safe to delete:
- yes

Regeneration method:
- rerun the related pipeline

Related pipeline:
- TBD.

Risks:
- TBD.

---

## UI data and cache distinction

`ui_data`, read-model tables, materialized views, or files under `data/ui_data/` are derived display data. They can be rebuilt and may have retention/cleanup rules, but they are more structured than temporary HTTP or parsing cache.

Rules:

- UI data cleanup must never delete canonical tables, source registry, update state, raw payloads, manual inputs, or audit evidence.
- Expired UI snapshots may be removed only when the system can rebuild them from canonical inputs.
- If a UI snapshot expires or fails to rebuild, keep the last known good snapshot when practical and mark it `stale` or `needs_review`.
- UI snapshots must preserve provenance/status fields and must not fabricate display values.

---

## Database versus cache

The canonical local database is not disposable cache. Do not delete it through cache cleanup scripts.

Cache cleanup must never delete:

```text
configured canonical database path
schema migrations
manual metric staging files unless explicitly marked temporary
provider update state
source registry
current last-known-good UI snapshots unless retention allows deletion
raw source backups unless retention policy allows it
```

Cache can include temporary HTTP responses, temporary downloads, intermediate parsing files, and old debug logs when configured.

---

## Cache: Textbook parsing cache

Path:
- `data/cache/textbook_parse/`

Purpose:
- Temporary page extraction, OCR, and parser intermediates for uploaded textbooks.

Producer:
- future textbook ingestion adapter

Consumer:
- future textbook ingestion pipeline

TTL:
- 168 hours by default

Max size:
- 1024 MB by default unless configured

Cleanup frequency:
- weekly only after dry-run review or documented opt-in retention

Safe to delete:
- conditional

Regeneration method:
- rerun ingestion from preserved raw textbook backup and canonical source registry

Related pipeline:
- Textbook ingestion and retrieval index

Risks:
- Must not delete raw textbooks, canonical chunks, source registry records, or vector-store state.

---

## Cache: Exam parsing cache

Path:
- `data/cache/exam_parse/`

Purpose:
- Temporary parsed page text, OCR intermediates, and extraction scratch files for exam papers.

Producer:
- future exam-paper ingestion adapter

Consumer:
- exam-paper weighting pipeline

TTL:
- 168 hours by default

Max size:
- 1024 MB by default unless configured

Cleanup frequency:
- weekly only after dry-run review or documented opt-in retention

Safe to delete:
- conditional

Regeneration method:
- rerun parse from preserved raw exam-paper backup

Related pipeline:
- Exam-paper weighting

Risks:
- Must not delete validated exam facts, weight snapshots, or raw papers.

---

## Cache: Voice session cache

Path:
- `data/cache/session/`

Purpose:
- Temporary audio chunks, transcript fragments, and playback coordination files when realtime voice mode is implemented.

Producer:
- future voice-session adapter

Consumer:
- future voice classroom runtime

TTL:
- 24 hours unless privacy policy requires shorter retention

Max size:
- 512 MB by default

Cleanup frequency:
- daily only for expired temporary chunks covered by opt-in retention

Safe to delete:
- conditional

Regeneration method:
- not always regenerable; canonical lesson transcript and assessment data must be stored separately before cleanup

Related pipeline:
- Student lesson progress and mistake book

Risks:
- Audio may contain sensitive student data. Do not cache voice data by default until privacy policy and consent controls are implemented.
