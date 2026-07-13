# Data Pipeline

This file documents data collection, refresh, incremental update, and recovery behavior.

Use this file for data collection, data analysis, crawling, scraping, market data, report generation, monitoring, or repeated refresh programs.

---

## Default rule

Data workflows should use incremental automatic updates by default.

Avoid repeated full refreshes unless:

- the data source does not support incremental access
- the data source is small enough that full refresh is safer
- correctness requires full rebuild
- the user explicitly requests full refresh

If full refresh is required, document the reason and fallback behavior.

---

## Required design elements

Each data pipeline should define:

- data source
- update mode
- sync state
- checkpoint or watermark
- duplicate detection
- raw backup location
- processed output location
- cache location
- update frequency
- retry behavior
- safe parallelism strategy
- maximum concurrency and rate-limit policy
- shared-state and database-write safety strategy
- failure recovery behavior
- backfill behavior
- validation checks
- source truth/provenance checks
- missing-data and conflict behavior
- cleanup policy
- destructive-operation prevention and permission checks
- UI data/read-model refresh strategy when the data supports frontend screens

---

## Recommended folders

```text
data/raw/
data/processed/
data/cache/
data/ui_data/
data/state/
```

---

## State examples

A pipeline may store:

```text
last_successful_run_at
last_source_timestamp
last_page_token
last_cursor
last_processed_id
last_file_hash
source_version
schema_version
```

State files may be JSON, SQLite, DuckDB, Parquet metadata, or another documented format.

---

## Parallel update template requirements

For update workflows that touch many providers, tickers, metrics, pages, reports, or exports, document whether each step is serial or parallel.

Required fields:

- Parallelizable steps: provider checks | ticker fetches | metric fetches | page pulls | validation | normalization | derived metrics | exports | reports | other
- Serial-only steps and reason: migrations | schema changes | final canonical writes | fragile providers | ordering dependency | other
- Max concurrency: default worker count and override mechanism
- Provider limits: per-provider rate limit, timeout, retry, backoff, cooldown, and circuit breaker behavior
- Shared-state safety: how `update_state`, `provider_status`, and `update_runs` avoid races
- Database-write safety: single-writer queue | transaction batching | WAL/retry | other
- Determinism: how outputs remain stable regardless of job completion order
- Verification: repeated parallel update does not duplicate rows and does not corrupt existing data

---

## UI data/read-model refresh requirements

For data used by frontend dashboards, document whether a precomputed UI data layer is needed. Use it when frontend pages would otherwise repeatedly run complex joins, parse raw payloads, recompute chart series, build graph layouts, or regenerate summaries.

Required fields:

- UI data location: database tables/views, `data/ui_data/`, or another documented location
- Source inputs: canonical tables, read models, manual inputs, or derived metric tables used to build the UI snapshot
- Generated outputs: company snapshots | ticker dashboards | earnings cards | chart series | capex maps | supply-chain graphs | technology roadmaps | report summaries | provider status | data-quality panels | other
- Refresh trigger: after canonical update | scheduled | manual | on-demand fallback
- Refresh mode: full rebuild | incremental affected-snapshot rebuild | hybrid
- Parallelizable UI builds: company | metric | chart | graph | report | provider | other
- UI data provenance: source_table, source_id, provider/source URL, source timestamp, update_run_id, source hash, calculation method/version, data status, confidence, last_verified_at
- Staleness behavior: keep last known good snapshot, mark stale/needs_review, or fall back to canonical read model
- Missing/conflict behavior: show unknown/not_available/stale/conflict/needs_review; never fabricate UI values
- Idempotency: stable snapshot keys and build_version/source_hash so repeated builds do not duplicate records
- Retention and cleanup: expired UI snapshots may be deleted only when canonical data and audit evidence remain intact

---


---

## Destructive-operation prevention requirements

Pipelines must not clear existing data as part of normal refresh. Incremental update, upsert, versioned snapshot, and archival behavior are the default.

Required fields:

- Destructive operations: list any command that could clear, truncate, drop, overwrite, reset, purge, or bulk-delete data
- Default behavior: blocked by default
- Permission model: exact user approval or documented opt-in retention policy required
- Dry-run behavior: target paths/tables, expected row/file counts, and reason
- Backup behavior: backup path or reason backup is not practical
- Audit behavior: timestamp, command, target scope, counts, reason, result, and backup path
- Recovery behavior: how to restore the previous data if the approved operation fails

Forbidden defaults:

- full database reset before update
- deleting `data/raw/`, `data/processed/`, `data/state/`, `data/ui_data/`, source registry, manual inputs, update runs, or provider status to fix a bug
- clearing cache or UI snapshots silently during normal startup
- hiding destructive cleanup inside tests, migrations, retries, or error recovery

## Data truth and provenance requirements

For every source-backed pipeline, document how the system prevents fabricated or unsupported data.

Required fields:

- Source identity: provider, URL or endpoint, request parameters, access time
- Raw evidence: raw payload path or hash when practical
- Validation gates: type, unit, period, duplicate, freshness, source coverage, reasonable range
- Missing-data behavior: `unknown` | `not_available` | `stale` | `needs_review`
- Conflict behavior: keep source-specific rows, mark conflict, require explicit resolution before scoring/reporting
- Derived data provenance: input rows, formula, calculation version, generated_at
- Report rules: do not generate unsupported explanations; label estimates and inferences clearly
- Tests: missing-data and conflict cases must not create plausible fake values

---


## Pipeline template

```text
## Pipeline: <name>

Status:
- planned | active | deprecated

Purpose:
- ...

Source:
- ...

Update mode:
- incremental | full-refresh | hybrid

Incremental key:
- timestamp | id | cursor | page_token | version | hash | other

State location:
- data/state/...

Raw backup location:
- data/raw/...

Processed output location:
- data/processed/...

Cache location:
- data/cache/

UI data location:
- data/ui_data/ or database ui_* tables

Update frequency:
- manual | hourly | daily | weekly | other

Duplicate detection:
- ...

Merge strategy:
- append-only | upsert | replace-partition | rebuild-derived-output

Validation checks:
- ...

Parallelizable steps:
- ...

Max concurrency and provider limits:
- ...

Shared-state and database-write safety:
- ...

Deterministic output strategy:
- ...

UI data/read-model refresh strategy:
- ...

Source truth/provenance checks:
- ...

Missing-data and conflict behavior:
- ...

Failure recovery:
- ...

Backfill behavior:
- ...

Full-refresh fallback:
- ...

Cleanup policy:
- see docs/CACHE_POLICY.md

Related feature:
- ...

Related tests:
- ...

Known risks:
- ...
```

---

## Pipeline entries

### Pipeline: TBD

Status:
- active foundation for local upload staging; parsing and validated weighting are planned

Purpose:
- TBD.

Source:
- TBD.

Update mode:
- incremental

Incremental key:
- TBD.

State location:
- data/state/TBD.json

Raw backup location:
- data/raw/

Processed output location:
- data/processed/

Cache location:
- data/cache/

UI data location:
- data/ui_data/ or database ui_* tables

Update frequency:
- TBD.

Duplicate detection:
- TBD.

Merge strategy:
- TBD.

Validation checks:
- TBD.

Parallelizable steps:
- TBD.

Max concurrency and provider limits:
- TBD.

Shared-state and database-write safety:
- TBD.

Deterministic output strategy:
- TBD.

UI data/read-model refresh strategy:
- TBD.

Source truth/provenance checks:
- TBD.

Missing-data and conflict behavior:
- TBD.

Failure recovery:
- TBD.

Backfill behavior:
- TBD.

Full-refresh fallback:
- TBD.

Related feature:
- TBD.

Related tests:
- TBD.

Known risks:
- TBD.

---

## Canonical database pipeline rule

All repeated data workflows should write to the canonical local database first. Derived outputs and UI views must be generated from the database, not from parallel files.

Minimum pipeline sequence:

```text
provider inventory -> provider health check -> incremental job planning -> fetch -> raw payload storage -> normalization -> upsert -> validation -> derived metrics -> score/alerts -> exports/UI read models
```

Provider failures should be recorded in `provider_status` and `update_runs`. Paid-wall, quota, auth, or repeated 4xx errors should trigger a circuit breaker for the current run and a documented cooldown before retrying.

Before running all companies, run:

```text
provider doctor -> 1-3 ticker smoke test -> 10 ticker test -> full universe update
```

---

## Pipeline: Textbook ingestion and retrieval index

Status:
- active foundation for upload staging, validated TOC splitting, and lesson PDF output; canonical chunk ingestion and retrieval remain planned

Purpose:
- Convert uploaded textbooks into traceable lesson PDFs, page-level chunks, and derived retrieval indexes for grounded tutoring.

Source:
- User-uploaded textbook PDF or legally approved textbook source.

Update mode:
- incremental

Incremental key:
- textbook file hash plus parser version

State location:
- `data/state/textbook_ingestion.json`

Raw backup location:
- `data/raw/textbooks/`

Processed output location:
- `data/processed/textbook_lessons/<upload_id>/` in the current slice; future canonical database tables `textbooks`, `textbook_lessons`, and `textbook_chunks`

Cache location:
- `data/cache/textbook_parse/`

UI data location:
- future `ui_lesson_snapshot` or database views

Update frequency:
- manual upload

Duplicate detection:
- file hash, source ID, textbook title, subject, grade, and parser version

Merge strategy:
- upsert textbook metadata and chunk rows by stable chunk ID

Validation checks:
- readable PDF, source page count, cleaned outline entries, printed TOC availability, repeated body-title offset consensus, in-range monotonic lesson ranges, internal gaps, duplicate coverage, every output PDF's actual page count, all leading/trailing/uncovered pages, source fingerprint, validation version, source registry record, and content hash
- only high-confidence administrative pages may remain unassigned; teaching or unknown uncovered pages block `ready`

Parallelizable steps:
- outline range validation, page extraction, OCR if later added, chunk validation, embedding preparation

Max concurrency and provider limits:
- default `STU_MAX_WORKERS=4`; embedding provider calls must respect provider rate limits

Shared-state and database-write safety:
- parse in parallel, write chunks through a single transaction or batched upsert

Deterministic output strategy:
- stable lesson IDs from outline order; future stable chunk IDs from textbook ID, page range, chunk index, and content hash

UI data/read-model refresh strategy:
- rebuild affected lesson and textbook snapshots after successful ingestion

Source truth/provenance checks:
- every lesson PDF and future chunk stores textbook ID/upload ID, page range, content hash, source ID, and source payload hash when practical

Missing-data and conflict behavior:
- use a validated printed TOC when it is at least as detailed as cleaned outline entries
- fall back to cleaned embedded outlines when printed TOC evidence is absent or weak
- mark the manifest `needs_manual_toc` when neither source is valid; use `needs_page_review` for teaching or unknown uncovered pages, `waiting_model` when necessary classification cannot run, and `split_failed` for corrupt or page-count-mismatched outputs

Failure recovery:
- keep raw upload and last successful chunks; failed parse does not delete prior data

Backfill behavior:
- rerun for selected textbook ID after parser upgrade

Full-refresh fallback:
- allowed only for a selected textbook after preserving previous raw backup and snapshot version

Cleanup policy:
- see `docs/CACHE_POLICY.md`

Related feature:
- textbook RAG

Related tests:
- future ingestion and retrieval tests

Known risks:
- copyrighted textbooks and diagrams may require user-owned uploads or legal source confirmation.
- scanned/image-only textbooks and unsupported printed TOC layouts still require OCR/manual TOC editing.

---

## Pipeline: Exam-paper weighting

Status:
- active canonical background pipeline

Purpose:
- Parse historical exam-paper evidence and produce knowledge-point star weights where newer papers count more.

Source:
- Uploaded through `/api/upload/exam-paper` or future official/legal middle-school and high-school entrance exam paper sources.

Update mode:
- incremental

Incremental key:
- textbook ID plus source file/content hash; metadata edits retain the exam-paper ID

State location:
- canonical `stu_jobs`, `stu_exam_papers`, and successful `stu_exam_weight_batches` rows
- upload provenance also remains in `data/uploads/upload_registry.jsonl`

Raw backup location:
- Current slice: `data/uploads/exam_papers/`
- Future canonical raw backup: `data/raw/exams/`

Processed output location:
- rendered/OCR pages under `data/processed/exam_pages/`
- canonical `stu_exam_papers`, `stu_exam_questions`, `stu_exam_question_mappings`, `stu_exam_weight_batches`, and `stu_exam_weight_snapshots`

Cache location:
- `data/cache/exam_parse/`

UI data location:
- future dashboard/read model for knowledge stars and source coverage

Update frequency:
- manual upload or scheduled official-source refresh after source policy is confirmed

Duplicate detection:
- source ID plus exam metadata plus payload hash

Merge strategy:
- upsert source-specific exam facts and append one immutable successful weight batch only when its evidence fingerprint changes

Validation checks:
- question count, score range, subject, evidence-backed nullable exam year, knowledge-code mapping, and source coverage
- automatically detected name/year store source evidence; manual corrections are marked `manual_confirmed`

Parallelizable steps:
- independent paper parsing and validation

Max concurrency and provider limits:
- default `STU_MAX_WORKERS=4`; OCR/LLM extraction providers need circuit breakers

Shared-state and database-write safety:
- parse independently, serialize canonical writes, append update run records

Deterministic output strategy:
- stable sorting by subject, confirmed year, exam paper ID, and question index before weight calculation

UI data/read-model refresh strategy:
- rebuild affected subject and lesson-planning snapshots after new weight snapshot

Source truth/provenance checks:
- each exam signal must trace to paper, question index, score, access/upload time, and source ID

Missing-data and conflict behavior:
- mark unparsed uploads and uncertain knowledge mappings `needs_review`; do not use them for scoring until validated
- keep year null without filename or page-text evidence. Preserve questions and mappings, but exclude the paper from time-decay weighting until a year is confirmed

Failure recovery:
- failed paper does not remove existing snapshots; provider failures are recorded in provider status later

Backfill behavior:
- recompute weights locally from stored questions and mappings after a manual year correction; do not call the model again

Full-refresh fallback:
- only for recalculating derived snapshots from stored canonical exam facts

Cleanup policy:
- see `docs/CACHE_POLICY.md`

Related feature:
- exam-weighted knowledge prioritization

Related tests:
- `tests/test_exam_weighting.py`

Known risks:
- exam data may be paywalled, copyrighted, region-specific, or inconsistently labeled.

---

## Pipeline: Student lesson progress and mistake book

Status:
- active canonical persistence for lesson-scoped tutor turns, five-stage progress, preview evidence, reading matches, reports, and mistakes

Purpose:
- Build lesson-scoped classroom runtime plans in the current slice.
- Answer one classroom tutor turn from the selected lesson PDF excerpt when the OpenAI text provider is configured.
- Store lesson sessions, turns, monotonic stage progress, preview evidence, content-only reading transcripts, observed reports, and mistake-book review queues.

Source:
- Current slice: selected split lesson PDF metadata.
- Current optional LLM slice: selected split lesson PDF text excerpt plus active teaching-stage metadata and student message.
- Canonical database interactions plus optional browser or explicit OpenAI audio transcription results.

Update mode:
- incremental

Incremental key:
- lesson ID, assessment item ID, response ID, and timestamp

State location:
- canonical database plus future `data/state/session_recovery.json`

Raw backup location:
- optional event log under `data/raw/session_events/` when enabled

Processed output location:
- canonical `stu_lesson_sessions`, `stu_conversation_turns`, `stu_lesson_stage_progress`, `stu_lesson_preview_evidence`, `stu_reading_tasks`, `stu_reading_attempts`, mastery-report, and mistake tables

Cache location:
- `data/cache/session/`
- no provider payload cache in the current OpenAI text slice

UI data location:
- Current slice: classroom page generated from `LessonTeachingPlan`.
- Future `ui_lesson_snapshot`

Update frequency:
- Current slice: per classroom page render.
- Future: per lesson turn and per assessment response.

Duplicate detection:
- stable response IDs and mistake keys `(student_id, knowledge_code, question_id)`

Merge strategy:
- append lesson events; upsert mistake-book entries

Validation checks:
- known selected lesson and stage where available
- bounded JSON body and bounded lesson PDF excerpt
- future known student, lesson, knowledge point, assessment item, score bounds, and error reason

Parallelizable steps:
- independent UI snapshot builds and report generation

Max concurrency and provider limits:
- DB writes remain serialized per student/session
- current OpenAI text turn is one request per student action; auth, quota, rate-limit, timeout, and network failures disable conversation and perform zero learning writes

Shared-state and database-write safety:
- transaction per response and single-writer queue for active voice sessions later

Deterministic output strategy:
- order by session time and sequence number

UI data/read-model refresh strategy:
- Current slice: rebuild the lesson runtime plan from selected lesson metadata on render.
- Future: rebuild affected student and lesson snapshots after response write.

Source truth/provenance checks:
- Current slice: every classroom plan traces to one selected lesson PDF and page range.
- Current LLM turn: model context is limited to the selected lesson PDF excerpt and stage metadata; no whole-textbook context is sent.
- Future: every report and review recommendation traces to stored responses and mistake entries.

Missing-data and conflict behavior:
- mark missing scores `needs_review`; do not fabricate mastery explanations
- if lesson text or the provider is unavailable, keep the textbook viewer usable but disable conversation; do not create a local simulated teacher reply or any learning write
- teaching and assessment apply independent module-local prerequisites; assessment never redirects into preview

Failure recovery:
- keep last known good snapshot and replay stored session events when available

Backfill behavior:
- rebuild mistake summary from stored responses

Full-refresh fallback:
- only rebuild derived UI/read-model outputs from canonical responses

Cleanup policy:
- see `docs/CACHE_POLICY.md`

Related feature:
- mistake book and review queue

Related tests:
- `tests/test_mistake_book.py`

Known risks:
- student data is sensitive; future implementation must add privacy and retention controls before real use.
- Browser speech recognition support and privacy behavior vary. Precise OpenAI transcription consumes quota and stores no raw audio; neither route is a validated pronunciation, tone, stress, pause, fluency, or emotion score.
- OpenAI text tutor calls send student text and selected lesson excerpts to an external provider when enabled; production use needs explicit privacy, consent, and retention policy.

---

## Pipeline: Wrong-question photo staging

Status:
- active foundation

Purpose:
- Let the user upload a photo or PDF of a wrong question so it can later be OCR'd, classified, and normalized into the mistake book.

Source:
- Local user upload through `/api/upload/wrong-photo`

Update mode:
- incremental

Incremental key:
- upload ID; future file hash

State location:
- `data/uploads/upload_registry.jsonl` in the current slice

Raw backup location:
- `data/uploads/wrong_photos/` in the current slice

Processed output location:
- future canonical `mistake_book_entries` and related response/question tables

Cache location:
- future OCR cache under `data/cache/wrong_photo_ocr/`

UI data location:
- future student mistake-book read model

Update frequency:
- manual upload

Duplicate detection:
- future file hash and perceptual image hash

Merge strategy:
- append staged upload record; future upsert normalized mistake entry by student, knowledge point, and question hash

Validation checks:
- non-empty filename, non-empty content, allowed size, detected subject when possible

Parallelizable steps:
- future OCR and classification can run per image with bounded workers

Max concurrency and provider limits:
- no provider call in current slice; future OCR/LLM providers need cooldown and circuit breaker handling

Shared-state and database-write safety:
- append local registry record; future canonical writes must be transactional

Deterministic output strategy:
- stable upload ID and future content hash

UI data/read-model refresh strategy:
- refresh recent upload list after upload

Source truth/provenance checks:
- preserve original filename, stored path, upload type, detected subject, note, and upload time

Missing-data and conflict behavior:
- use `unknown`/`needs_review` until OCR and knowledge-point mapping are validated

Failure recovery:
- failed OCR/classification must not delete staged uploads

Backfill behavior:
- future OCR can process existing staged uploads

Full-refresh fallback:
- not applicable; do not clear staged uploads without explicit approval

Cleanup policy:
- no cleanup in current slice; future cleanup must follow `docs/DATA_RETENTION_AND_DESTRUCTIVE_POLICY.md`

Related feature:
- Local dashboard and uploads

Related tests:
- `tests/test_web_entry.py`

Known risks:
- Photos can contain sensitive student data and must not be sent to external OCR/LLM providers without an explicit privacy decision.

---

## Conversational lesson state

Current mode:
- Canonical SQLite lesson sessions, five-stage lesson progress, bounded browser history, conversation turns, and persistent assessment mistakes.

Inputs:
- Selected lesson PDF, visible local page, recent teacher/student turns, subject prompt, lesson mode, and canonical stage kind.

Boundaries:
- PDF text is capped by `STU_LLM_CONTEXT_CHAR_LIMIT` and page-marked before provider use.
- Only the last 16 validated conversation rows and at most 6,000 history characters reach the service.
- Provider replies expose validated page, answer-result, and stage-completion metadata; raw provider payloads are not persisted.

Persistence and recovery:
- `stu_lesson_sessions`, `stu_lesson_stage_progress`, `stu_conversation_turns`, `stu_mistakes`, `stu_review_attempts`, and `stu_mastery_reports` persist across restart.
- Stable client turn identifiers prevent duplicate turn rows during retry.
- Stage progress uses the textbook/lesson/stage semantic key and monotonic UPSERTs. Missing rows are not-started; no backfill fabricates legacy stage evidence.
- Extension-practice completion atomically completes the generated learning-summary stage and observed mastery report when the previous stages are complete.
- Startup never inserts synthetic mistakes or clears existing records.

---

## Pipeline: Exam and wrong-photo background analysis

Status:
- active

Update mode:
- incremental by textbook plus source file hash for exam papers and by upload ID/file hash for wrong photos

Canonical state:
- `data/stu.sqlite3`
- source files under `data/uploads/`
- rendered/OCR pages under `data/processed/exam_pages/` and `data/processed/wrong_photo_ocr/`

Concurrency:
- A bounded executor uses `STU_MAX_WORKERS`, capped at four.
- OCR/model calls may run concurrently; repository transactions serialize SQLite writes.

Validation:
- Embedded PDF text is preferred; local OCR is the fallback.
- Score evidence must be explicit and known score totals must not exceed the detected paper total.
- Model mappings require a real candidate section, confidence at least 0.6, and non-empty evidence.
- Only validated mappings with known scores enter `section-score-recency-v1` snapshots.

Failure recovery:
- Waiting, extracting, and mapping jobs are recovered on server startup.
- Quota, rate, auth, and network failures retain extraction rows and use `waiting_model` or a safe failed status.
- Retry creates a new job without deleting previous rows or source files.

Cleanup:
- No automatic destructive cleanup is implemented.

---

## Subject teaching research and textbook metadata pipeline

Inputs:
- Official public lesson-design and lesson-case pages.
- User-uploaded textbook filename, PDF metadata, cover/copyright/contents text, outlines, and sampled headings.

Incremental keys:
- Research: normalized source URL plus resource title.
- Textbook metadata: textbook ID plus source content hash.

State and outputs:
- Research state: `data/state/subject_teaching_research.json`.
- Research output: `data/processed/subject_teaching_research.json`.
- Canonical textbook metadata: `stu_textbook_metadata`.
- Canonical preview diagnosis: `stu_lesson_preview_evidence`.

Validation:
- Research records require title, URL, access date, source kind, preview/explanation synthesis, and limitations.
- The 64 current records are a subject-and-school-stage seed corpus. `grade_level_complete=false` prevents interpreting them as complete per-grade or independently verified full-lesson coverage.
- Model metadata requires strict enums, grade-stage consistency, bounded confidence, and evidence.
- Model TOC entries require at least two unique monotonic physical pages and title evidence on every proposed start page.

Concurrency and recovery:
- Research requests are bounded to at most three per domain with approximately one request per second and at most two backoff retries.
- SQLite writes remain serialized through repository transactions.
- Provider failure leaves uncertain textbooks in `waiting_model`; it never fabricates metadata or clears the upload.
- Tutor provider failure disables conversation and performs zero session, turn, preview-evidence, or stage-progress writes.

Cleanup:
- No automatic cleanup. Research metadata is incremental, source uploads are protected, and derived model-TOC lesson files remain rebuildable.
