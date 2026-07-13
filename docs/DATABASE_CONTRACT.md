# Database Contract

This project uses one canonical local database as the single source of truth for provider data, manual metrics, derived metrics, scores, alerts, reports, and UI read models. A derived UI data/read-model cache may be used for faster frontend reads, but it is rebuildable display data and not a separate source of truth.

## Canonical database

- Path must be loaded from environment configuration, usually `ACTD_DB_PATH`.
- SQLite is the default for local use unless another local database is explicitly chosen and documented.
- The UI and report layer must read from database views or repository/read-model functions.
- External provider adapters must never be imported directly by UI modules.
- CSV/JSON/HTML/Markdown/Parquet/Excel outputs are exports or backups, not canonical stores.
- Manual metric files are staging inputs and must be ingested into the database before use.

## Required schema domains

```text
companies
provider_status
update_runs
update_state
source_registry
raw_provider_payloads
financial_facts
prices
macro_series
earnings_calendar
manual_metric_inputs
derived_metrics
score_snapshots
alerts
ui_company_snapshot
ui_ticker_dashboard
ui_earnings_cards
ui_chart_series
ui_capex_map
ui_supply_chain_graph
ui_tech_roadmap
ui_report_summary
ui_provider_status
ui_data_quality_panel
```

## Required provenance fields

Each stored metric should preserve enough metadata to reproduce and audit it:

```text
company_id / ticker
metric_name
metric_value
unit
currency
period_type
fiscal_year
fiscal_quarter
period_start
period_end
as_of_date
provider
source_url_or_endpoint
source_accessed_at
source_payload_hash
confidence
freshness_status
calculation_version, for derived metrics
```


## Data truth and no-fabrication contract

No canonical table, read model, export, report, alert, or score may contain fabricated values or unsupported explanations. If source evidence is unavailable, stale, conflicting, paywalled, failed, or unverifiable, store and expose an explicit status such as `unknown`, `not_available`, `stale`, `conflict`, or `needs_review` rather than filling the gap with plausible data.

Every derived metric, score, alert, report statement, or investment conclusion must be traceable to stored inputs and a reproducible calculation version. Observed facts, manual inputs, calculated values, estimates, assumptions, and interpretations must remain distinguishable in schema, code, UI, and reports.

## Parallel update contract

Parallel updates are allowed and encouraged for independent fetch, validation, normalization, derived metric, export, and report tasks, but final database writes and shared state updates must remain transaction-safe, idempotent, and deterministic. Protect `update_state`, `provider_status`, and `update_runs` from races with transactions, locks, or single-writer patterns.

## UI data/read-model cache contract

The project may create `ui_*` tables, read-model tables, materialized views, or files under `data/ui_data/` to speed up frontend reads. These structures are derived display caches. They must be rebuildable from canonical tables, validated manual inputs, stored raw evidence, and reproducible calculations.

Recommended UI data objects:

```text
ui_company_snapshot
ui_ticker_dashboard
ui_earnings_cards
ui_chart_series
ui_capex_map
ui_supply_chain_graph
ui_tech_roadmap
ui_report_summary
ui_provider_status
ui_data_quality_panel
```

Recommended provenance/status fields:

```text
ui_record_id
snapshot_key
company_id / ticker / page_key
build_version
build_time
source_table
source_id
source_url_or_endpoint
provider
source_timestamp
update_run_id
source_payload_hash
source_hash
data_status
confidence
last_verified_at
calculation_method
calculation_version
is_estimate
staleness_status
error_reason
```

Rules:

- UI data must not be edited by the frontend as canonical data.
- UI data must not invent values, explanations, chart points, graph edges, rankings, or summaries.
- Missing or uncertain values must remain explicit as `unknown`, `not_available`, `stale`, `conflict`, or `needs_review`.
- UI data builds must be idempotent, deterministic, and keyed by stable snapshot keys plus build/source versioning.
- Independent UI snapshot builds may run in bounded parallel, but writes must remain transaction-safe.
- If a build fails, keep the last known good snapshot when practical and mark the snapshot stale or needs_review.
- Cache cleanup may remove expired UI snapshots only when canonical data, raw evidence, update state, source registry, and manual inputs remain intact.


## Destructive data operation contract

No process may clear, truncate, drop, overwrite, reset, purge, or bulk-delete data without explicit user permission for the exact target scope. This applies to canonical tables, raw payload references, processed outputs, UI data/read-model snapshots, cache, state, logs, exports, backups, source registry, provider status, and update run records.

Rules:

- Use incremental upserts and versioned snapshots by default.
- Use soft deletes, archival tables, tombstones, validity windows, or retention flags before hard deletion.
- Destructive operations must be unavailable by default in normal refresh, migration, cache cleanup, and UI actions.
- Any approved destructive command must support dry-run or preview when practical, show target tables/paths and expected row/file counts, and require explicit confirmation such as `--confirm-delete` or `--confirm-clear`.
- Create or verify a backup before approved destructive operations when practical.
- Record approved destructive operations in `destructive_action_audit` or an equivalent audit log with timestamp, actor/request source, command, reason, target scope, counts, backup path, and result.
- If approval is ambiguous, do not perform the operation.

Recommended audit table:

```text
destructive_action_audit
  action_id
  requested_by
  requested_at
  command_or_operation
  target_type
  target_scope
  dry_run_result
  expected_count
  actual_count
  backup_path
  reason
  result_status
  error_reason
```

## Idempotency and uniqueness

Use stable uniqueness rules such as:

```text
provider + company_id + metric_name + period_end + period_type + as_of_date
```

or a more specific key when the provider requires it. Updates should use upsert semantics and should not duplicate rows when the same run is repeated.

## Read models

Recommended read models or views:

```text
v_company_latest_metrics
v_company_metric_history
v_provider_health
v_dashboard_summary
v_alerts_latest
v_data_freshness
v_earnings_calendar_latest
```

The same number shown in multiple places must come from the same read model or view.

## UI restrictions

UI modules may:

- Read dashboard views, repository/read-model functions, and prebuilt UI snapshots.
- Show provider health and freshness.
- Trigger a CLI/service refresh command.
- Export database-derived views.

UI modules must not:

- Fetch provider data directly.
- Read secrets directly.
- Join raw CSV and database values for the same metric.
- Compute canonical business metrics independently from core services.
- Maintain separate financial metric state.
- Treat UI cache values as canonical facts when their source canonical records are missing or invalid.

## Acceptance tests

1. Seeded database can power the UI without internet.
2. Running the update twice does not create duplicate facts.
3. A provider 402/quota/auth failure sets provider_status and prevents repeated calls in the same run.
4. Missing, stale, or conflicting source data produces explicit status values instead of fabricated facts.
5. Repeated parallel updates do not duplicate rows, corrupt state, or produce nondeterministic outputs.
6. UI data snapshots rebuild from canonical inputs, preserve provenance/status fields, and do not fabricate missing values.
7. Exports regenerate from database views.
8. Logs and UI mask all secrets.

---

## STU education-domain schema

The STU product uses the same one-database rule, adapted for tutoring data.

Canonical schema draft:

- `source_registry`: source name, URL or endpoint, access/upload time, request parameters, usage restrictions, data status
- `raw_provider_payloads`: raw payload path or hash for non-sensitive source evidence
- `textbooks`: uploaded or legally sourced textbook metadata
- `textbook_chunks`: page-level content chunks with content hash and source references
- `exam_papers`: exam metadata by subject and source, with evidence-backed nullable exam year and retained legacy region compatibility
- `exam_questions`: source-backed mapping from exam questions to knowledge points
- `knowledge_points`: normalized curriculum concepts and prerequisites
- `exam_weight_snapshots`: derived star weights with calculation version and source IDs
- `students`: local student profile identifiers
- `lesson_sessions`: planned and completed lesson records
- `stu_lesson_stage_progress`: canonical per-student, per-textbook, per-lesson progress for the five stable stage kinds; a missing row means not started
- `stu_textbook_split_validations`: versioned source-page conservation reports for each textbook manifest
- `stu_exam_weight_batches`: immutable successful weight-calculation batch metadata; UI reads the latest successful batch
- `stu_reading_tasks`: server-validated verbatim lesson-page reading targets
- `stu_reading_attempts`: transcription and content-match evidence only; raw audio is never stored
- `stu_migration_audit`: schema migration status and backup path
- `assessment_items`: generated or planned question specs
- `student_responses`: student answers, scores, and validation status
- `mistake_book_entries`: accumulated wrong questions and review metadata
- `provider_status`: health and cooldown state for LLM, STT, TTS, and RAG providers
- `update_runs`: one row per ingestion, weighting, or read-model build run
- `update_state`: incremental checkpoints
- `ui_lesson_snapshot`: derived UI/read-model payloads

Schema file:

- `src/app/db/schema.sql`

Required provenance for education facts:

```text
source_id
source_url_or_endpoint
accessed_at or uploaded_at
payload_hash or content_hash
subject
grade_level when available
exam year and original evidence when available
page range or question index when available
validation_status
data_status
calculation_version for derived weights and reports
```

Rules:

- The UI must not parse uploaded PDFs, call exam sources, or call LLM/STT/TTS providers directly.
- Textbook chunks and exam facts must be persisted before they are used for retrieval, lesson planning, scoring, reports, or UI.
- Vector indexes and UI snapshots are derived assets. They must be rebuildable from canonical tables and source evidence.
- Missing or uncertain mappings must remain `unknown`, `not_available`, `stale`, `conflict`, or `needs_review`.
- Student voice/audio data is sensitive. Do not persist raw audio unless explicit privacy and retention controls are added.
- Stage progress is observed workflow state, not a mastery score. Only real tutor activity may create `active`; only validated stage-completion metadata may create `complete`.
- Stage writes use the composite semantic key `(student_id, textbook_id, lesson_id, stage_kind)`. Repeated starts and completions are idempotent, and completion is monotonic.
- Schema version 4 preserves version-3 rows, creates a pre-migration SQLite backup, makes exam year nullable, and adds split validation, weight-batch, reading, and migration-audit tables. Migration runs transactionally and verifies foreign keys before completion.
- `stu_textbook_metadata` stores evidence-backed subject/stage/edition classification and `stu_lesson_preview_evidence` stores monotonic diagnostic evidence. Existing sessions and stage rows are never deleted or guessed.
- Confirmed textbook metadata cannot be overwritten by a lower-confidence waiting result.
- Stage ordering is workspace-local: teaching requires preview before explanation; assessment may start independently but requires textbook practice before extension practice. Legacy out-of-order rows remain stored and completion never regresses.
- Exam year remains null without original filename or page-text evidence. Null-year papers retain questions and mappings but do not enter time-decay weight calculations.
- Raw reading audio must not enter the database, upload directory, logs, or backups. Only task metadata, transcript, match result, source, and calculation version are canonical.

Acceptance tests to add in future slices:

1. Running textbook ingestion or revalidation twice does not duplicate chunks or validation records.
2. Running exam weighting twice does not duplicate canonical exam facts or successful batch outputs.
3. Missing or uncertain exam mappings do not produce fabricated star weights.
4. UI/read-model tests can run from a seeded local database without internet.
5. Provider auth/quota/rate-limit failures set provider status and cooldown.
6. Mistake-book summaries can be regenerated from stored student responses.
