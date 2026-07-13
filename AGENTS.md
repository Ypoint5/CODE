# Project Codex Rules

This file contains project-specific rules. It complements the global Codex rules.

---

## 1. Project goals

This project must be:

- clear
- modular
- debuggable
- testable
- reversible
- easy for Codex to inspect
- protected against unrelated edits
- independent from long chat memory
- consistent across similar modules
- English-only internally except user-facing UI text

---

## 2. Files to read before coding

Before editing this project, read:

1. docs/CODEX_STATE.md
2. docs/ARCHITECTURE.md
3. docs/FUNCTIONS.md
4. docs/DEBUGGING.md
5. docs/CODEX_PROMPTS.md
6. docs/FEATURE_MAP.md
7. docs/MODULE_PATTERNS.md
8. docs/TECH_RESEARCH.md
9. docs/DATA_SOURCES.md
10. docs/DATA_PIPELINE.md
11. docs/CACHE_POLICY.md
12. docs/DATA_RETENTION_AND_DESTRUCTIVE_POLICY.md
13. docs/SECRETS.md
14. README.md

If a file is missing, report it. Do not guess from memory.

---

## 3. Planning and research before implementation

For any new program, major feature, framework decision, external integration, data pipeline, scraping task, API integration, or unfamiliar technical area:

1. Research mainstream technical solutions first when internet access is available.
2. Prefer official documentation and mature ecosystem choices.
3. Compare at least two possible approaches when possible.
4. List similarities, differences, trade-offs, risks, and the recommended option.
5. Record the result in docs/TECH_RESEARCH.md.
6. Only after that, propose an implementation plan.
7. Do not write production code before the plan is clear.

If internet access is unavailable, explicitly state that the research could not be verified online.

---

## 4. English-only internal content rule

Unless explicitly requested otherwise:

- Source code must be in English.
- File names and directory names must be in English.
- Function names, class names, variables, comments, docstrings, logs, tests, internal documentation, and commit messages must be in English.
- All project markdown files must be written in English.
- UI text may be Chinese only when it is user-facing UI content.
- Chinese UI strings must be isolated in a UI, i18n, locale, or constants location.
- Do not scatter Chinese strings through business logic.
- Prefer UTF-8 for all text files.
- Avoid non-ASCII characters in scripts, shell files, batch files, and PowerShell files unless required.

---

## 5. Shared module pattern rule

When creating or modifying modules that are the same, similar, parallel, or repeated in purpose, use a shared architecture and consistent style.

Before creating a new similar module:

1. Search the existing codebase for similar modules.
2. Identify the existing pattern.
3. Reuse or extend the pattern instead of inventing a new one.
4. If the existing pattern is weak, propose a shared pattern first.
5. Record the chosen pattern in docs/MODULE_PATTERNS.md.
6. Update docs/FEATURE_MAP.md if the module belongs to a feature.

When changing a shared pattern, inspect and update all modules that depend on that pattern.

---

## 6. Feature linkage and change-impact rule

When building or modifying any feature, keep its implementation, business rules, validation rules, UI text, documentation, tests, data sources, configuration, and secrets linked.

Before changing one part of a feature:

1. Check docs/FEATURE_MAP.md.
2. Identify all linked parts.
3. Include affected linked files in the change plan.
4. Update all affected parts together when needed.
5. Update docs/FEATURE_MAP.md after the change.

Do not modify only one part of a linked feature if the change also affects UI, rules, docs, tests, data, or configuration.

---

## 7. Data source and backup rule

For any feature that fetches data from the internet, APIs, websites, cloud services, or external data providers:

1. Record the source URL or API endpoint.
2. Record access time.
3. Record request parameters when relevant.
4. Store raw source backup under data/raw/ when practical.
5. Store processed output under data/processed/.
6. Update docs/DATA_SOURCES.md.
7. Append a machine-readable entry to data/source_registry.jsonl when practical.
8. Do not commit large, private, paid, or sensitive raw data unless explicitly approved.

---

## 8. Secrets and credentials rule

Accounts, passwords, API keys, tokens, cookies, and other secrets may be used for local runtime configuration, but must be handled safely.

Allowed:

- Use .env or .env.local for local development secrets.
- Use OS secret managers, cloud secret managers, CI secrets, or password managers for production secrets.
- Use .env.example for placeholder names only.
- Load secrets through config.py or environment variables.

Forbidden:

- Do not hard-code secrets in source code.
- Do not commit secrets to Git.
- Do not store real secrets in docs.
- Do not print secrets in logs.
- Do not expose secrets in exceptions or test output.
- Do not use real secrets in tests.
- Do not paste real secrets into examples.

If a secret may have been committed, report the risk and recommend rotation.

---

## 9. Required change plan before editing

Before changing code, provide:

```text
Problem understanding:
- ...

Suspected cause:
- ...

Existing similar modules or patterns found:
- ...

Planned files to modify:
- ...

Files explicitly not to modify:
- ...

Linked feature parts that may be affected:
- ...

Verification method:
- ...

Risk level:
- ...
```

Do not modify files outside the plan.

If an out-of-plan file must be changed, stop and explain why first.

---

## 10. Anti-drift rules

- Do not perform unrelated cleanup.
- Do not do broad refactors unless explicitly requested.
- Do not rename public functions unless requested.
- Do not change business meaning unless requested.
- Do not delete tests.
- Do not delete assertions just to make tests pass.
- Do not comment out core logic just to bypass errors.
- Do not silently swallow exceptions.
- Every deletion must be explained.

---

## 11. Completion standard

At the end of each task, report:

1. Files changed.
2. Why each file changed.
3. How to run.
4. How to test.
5. Whether tests passed.
6. Whether docs/CODEX_STATE.md was updated.
7. Whether docs/FEATURE_MAP.md was updated if feature links changed.
8. Whether docs/MODULE_PATTERNS.md was updated if shared patterns changed.
9. Whether docs/TECH_RESEARCH.md was updated if research was relevant.
10. Whether docs/DATA_SOURCES.md was updated if data fetching was relevant.
11. Whether docs/SECRETS.md or .env.example was updated if credentials were relevant.
12. Whether there were out-of-plan changes.
13. Remaining risks.

---

## 12. Incremental data pipeline and cache rule

For data collection, data analysis, crawling, scraping, market data, report generation, monitoring, or repeated refresh programs, the default design should be incremental and automatically updateable.

Default requirements:

1. Avoid repeated full refreshes unless the data source requires it or the user explicitly requests it.
2. Keep a sync state, checkpoint, cursor, watermark, timestamp, page token, version, or hash so the next run can continue from the last successful update.
3. Store pipeline state under data/state/ or another documented state location.
4. Make update operations idempotent when practical.
5. Separate raw data, processed data, cache, and state.
6. Record source URLs, endpoints, request parameters, and access times.
7. Keep raw backups when practical.
8. Detect duplicates and merge incrementally.
9. Record update frequency and cleanup policy in docs/DATA_PIPELINE.md and docs/CACHE_POLICY.md.
10. Add a cache cleanup strategy by default.
11. Cache should have a TTL, max size, or clear retention rule.
12. Do not clear, truncate, reset, overwrite, purge, or bulk-delete any data without explicit user permission.
13. Do not delete raw source backups unless the user explicitly approved the specific deletion scope.
14. Cleanup should prefer cache and temporary files before raw or processed data, but even cache cleanup must follow the documented policy, support dry-run where practical, and avoid blanket deletion.
15. Any approved destructive cleanup must be scoped, logged, and reversible with a backup when practical.
14. If scheduled execution is added, document the schedule and recovery behavior.
15. If incremental update is unsafe or impossible, explain why and document the full-refresh fallback.

Change plans for data workflows must include:

- whether the workflow is incremental or full refresh
- the incremental key
- the state file location
- duplicate detection strategy
- cache location
- cache cleanup policy
- recovery behavior

---

## Unified local database rule for data-heavy projects

For market data, financial statements, earnings calendars, macro data, prices, scores, alerts, reports, dashboards, or repeated data refresh workflows, the project must use one canonical local database as the single source of truth.

Default rule:

1. Read the canonical database path from environment configuration, for example `ACTD_DB_PATH`.
2. All provider data must be normalized and written into this database before it is used by the UI, reports, alerts, scoring, or exports.
3. The UI layer must be read-only with respect to business data. It may trigger a refresh command, but it must not fetch external provider data directly.
4. The UI must not compute core financial metrics from raw CSV, JSON, Excel, or provider responses. It must query database views or repository/read-model functions.
5. CSV, HTML, Markdown, Parquet, Excel, or JSON files are exports, backups, or manual input staging files only. They are not canonical data stores.
6. Manual inputs, such as `manual_metrics.csv`, must be ingested into the database with source metadata before the UI displays or scores them.
7. The same metric shown in two UI locations must come from the same database view, repository method, or read model.
8. Do not create parallel state files for data already represented in the database unless they are documented as temporary cache or migration artifacts.
9. Every metric row should include source/provider, source URL or endpoint when available, access time, period/fiscal date, as-of timestamp, unit, currency, confidence, and freshness status.
10. Derived metrics and scores must be reproducible from stored inputs and must record their calculation version.

Recommended database layers:

```text
raw_provider_payloads      raw JSON/text/blob or raw payload path plus hash
source_registry            endpoint, provider, request parameters, fetched_at
companies                  company identity, ticker, exchange, CIK, sector, group
provider_status            provider health, quota, paid-wall, cooldown, last error
update_runs                one row per run, start/end/status/debug flags
update_state               per provider/ticker/metric checkpoint and TTL state
financial_facts            normalized statement and XBRL facts
prices                     OHLCV, adjusted prices, provider, date
macro_series               macro indicators from FRED/BEA/BLS/EIA/etc.
earnings_calendar          earnings dates, source, confidence, history
manual_metric_inputs       manually maintained AI-specific metrics after ingest
derived_metrics            calculated margins, growth, ratios, freshness flags
score_snapshots            score outputs and calculation versions
alerts                     generated alerts, severity, reasons, source links
```

Recommended UI/read layer:

```text
src/app/db/connection.py        database connection and migrations only
src/app/db/schema.sql           canonical schema or migrations
src/app/repositories/           database reads/writes by domain
src/app/services/update_plan.py incremental job planner
src/app/services/scoring.py     derived metrics and scoring
src/app/read_models/            read-only dashboard views
src/app/ui/                     UI only, calls read_models or CLI refresh command
```

Forbidden UI patterns:

- UI imports provider adapters directly.
- UI reads `.env` secrets directly except harmless display of masked config status.
- UI reads raw provider responses directly.
- UI merges data from CSV and database in parallel for the same metric.
- UI maintains its own independent copy of financial metrics.
- UI silently rewrites canonical data.

Required tests for this rule:

1. Running the same update twice does not create duplicate canonical rows.
2. UI/read-model tests can run from a seeded local database without internet access.
3. Provider failures do not corrupt existing database rows.
4. A failing paid-wall provider is marked unavailable/cooldown and is not hammered across all tickers.
5. Secrets are masked in logs and UI.
6. Exports can be regenerated from the database.
```



---


## No unauthorized data clearing rule

Any operation that clears, truncates, drops, resets, overwrites, purges, or bulk-deletes data is destructive and is forbidden unless the user explicitly approved that exact operation and target scope.

This applies to:

- canonical database tables
- raw provider payloads
- processed data
- UI data/read-model snapshots
- cache
- state and checkpoints
- source registry
- manual inputs
- update runs and provider status
- logs, exports, and backups

Required behavior:

1. Prefer incremental upserts, versioned snapshots, archival tables, tombstones, or soft-delete flags over destructive deletion.
2. Before an approved destructive operation, run a dry-run or preview that reports target paths/tables, row/file counts, and the reason.
3. Require an explicit confirmation mechanism such as `--confirm-delete`, `--confirm-clear`, or an exact user instruction naming the target scope.
4. Create or verify a backup before the operation when practical.
5. Log the action to an audit record with timestamp, target scope, counts, command, reason, backup path, and request source.
6. Never hide a data clear inside a normal refresh, migration, cache cleanup, test fix, or error recovery path.
7. If permission is ambiguous, stop and ask. Do not clear data.

---

## PowerShell output encoding and mojibake debugging rule

When Windows PowerShell or terminal output shows garbled Chinese/mojibake, treat it as a console output encoding issue first, not as proof that UTF-8 source files are damaged.

Debug order:

1. Inspect the file bytes or read the file through a UTF-8-aware tool before changing file contents.
2. Check `[Console]::OutputEncoding`, `$OutputEncoding`, `chcp`, terminal profile settings, and font/rendering.
3. For Python output, test `PYTHONIOENCODING=utf-8` and ensure stdout/stderr are UTF-8.
4. For PowerShell reads/writes, use explicit UTF-8 options such as `-Encoding utf8` where supported.
5. Do not mass-convert files, rewrite source text, remove Chinese UI strings, or change repository encodings unless byte-level inspection proves actual source corruption.
6. Document whether the root cause was terminal encoding or source encoding in docs/DEBUGGING.md or docs/CODEX_STATE.md when relevant.

---

## Parallel execution and safe concurrency rule

For data collection, data analysis, crawling, scraping, market data, report generation, monitoring, repeated refresh programs, or batch updates, use safe parallel execution wherever it can materially improve speed without sacrificing correctness or source reliability.

Default rule:

1. Identify independent units before coding: providers, tickers, metrics, pages, raw payload validation, normalization, derived metric calculation, exports, and report sections.
2. Prefer bounded concurrency for independent I/O work, such as `asyncio`, worker pools, queues, or provider batch APIs.
3. Make worker count and provider limits configurable through environment variables or CLI flags when practical.
4. Respect provider rate limits, quotas, robots/login boundaries, paid-wall restrictions, cooldowns, and circuit breakers.
5. Do not parallelize a known failing provider across all companies. Run provider doctor and smoke tests first.
6. Keep migrations, schema creation, state transitions, and canonical database writes transaction-safe. If the database cannot safely handle concurrent writes, parallelize fetch/validation and use serialized or safely batched writes.
7. Use idempotent upserts, stable unique keys, and per-job identifiers so retries or parallel runs cannot create duplicate canonical rows.
8. Protect shared state such as `update_state`, `provider_status`, and `update_runs` from race conditions with transactions, locks, or a single-writer pattern.
9. Preserve deterministic outputs regardless of execution order.
10. Log worker count, timing, retries, skipped jobs, provider cooldowns, and failed jobs.
11. If a step remains serial, document the reason in the plan or relevant docs.

Change plans for batch or update workflows must include:

- which steps can run in parallel
- maximum concurrency and rate-limit policy
- shared-state and database-write safety strategy
- retry/backoff behavior
- deterministic output strategy
- verification that parallel execution does not duplicate or corrupt data

---

## Data truth, provenance, and no-fabrication rule

All data must be real, verifiable, and traceable. Missing data must remain missing rather than being replaced with plausible guesses.

Default rule:

1. Never invent numeric values, dates, source names, URLs, endpoints, company facts, provider responses, explanations, rankings, labels, earnings events, AI-chain relationships, or investment conclusions.
2. Do not treat model memory, assumptions, examples, test fixtures, or placeholder text as real data.
3. Every provider fact written to the canonical database should include provider, source URL or endpoint when available, request parameters when practical, access time, raw payload hash or path, unit, currency, period, as-of date, confidence, freshness status, and validation status.
4. Every derived metric, score, alert, report statement, or investment conclusion must be traceable to stored inputs and a reproducible calculation version.
5. Separate observed facts, manual inputs, calculated values, estimates, assumptions, and interpretations in schema, code, UI, and reports.
6. If source data is missing, stale, conflicting, paywalled, failed, or unverifiable, store and display `unknown`, `not_available`, `stale`, `conflict`, or `needs_review` with the reason.
7. If sources conflict, keep source-specific records when practical, mark the conflict, and avoid using the value in scoring until an explicit resolution rule exists.
8. Run validation before committing facts: type checks, unit checks, period checks, duplicate checks, source coverage checks, freshness checks, and reasonable range checks.
9. Reports must include source coverage, freshness, and known gaps. They must not explain market moves, earnings changes, capex trends, or company positioning unless supported by source data or explicitly labeled as an inference.
10. Tests must include missing-data and conflicting-source cases proving the system does not fabricate values or explanations.

---

## UI data layer / read-model cache rule

For dashboard-heavy workflows, create a dedicated `ui_data`, `read_model`, or `ui_cache` layer when it improves UI speed without weakening data truth. Treat it as a derived display cache, not as a canonical fact store.

Required behavior:

1. Generate UI data only from canonical database tables, validated manual inputs, stored source evidence, or reproducible calculations.
2. Use UI data for high-frequency frontend reads and expensive display transformations such as dashboard snapshots, chart series, company cards, earnings cards, capex maps, AI supply-chain graphs, technology roadmap views, report summaries, provider health panels, and data-quality panels.
3. Do not let UI code repeatedly parse raw payloads, call providers, recompute heavy joins, rebuild graph layouts, or regenerate summaries at page-load time when a prebuilt read model can serve the same data.
4. Preserve provenance on UI records where practical: `source_table`, `source_id`, `source_url_or_endpoint`, `provider`, `source_timestamp`, `update_run_id`, `source_payload_hash`, `data_status`, `confidence`, `last_verified_at`, `calculation_method`, `calculation_version`, `is_estimate`, `build_version`, and `source_hash`.
5. Never fabricate missing UI values. Surface unavailable or uncertain inputs as `unknown`, `not_available`, `stale`, `conflict`, or `needs_review`.
6. Rebuild or incrementally refresh affected UI snapshots after canonical updates. Parallelize independent UI snapshot builds with bounded concurrency where practical.
7. Keep UI data builds idempotent and deterministic. Repeated builds must not duplicate rows or produce order-dependent results.
8. If a UI data build fails, keep the last known good snapshot when practical, mark it stale or needs_review, and let UI fall back to canonical read models with a visible status.
9. Cleanup may remove expired UI snapshots according to retention policy, but must not remove canonical data, raw payloads, update state, source registry, manual inputs, or audit evidence.

## Tool, skill, and dependency policy

Free plugins, free data connectors, official APIs, available skills, and Python packages may be installed, configured, and called autonomously when they are necessary for the task.

Rules:

1. Prefer existing project code, the canonical local database, current `.env` providers, and Python standard libraries before adding anything new.
2. Add a new tool only if it materially reduces risk, reduces token usage, improves data reliability, or unlocks a required data source.
3. Prefer official, stable, documented, lightweight, and local-first compatible tools.
4. Email, Koyfin, browser login, browser automation, and notification tools are allowed when the task needs them or the project configuration enables them. They are not banned by default.
5. Login-based or browser-based tools must be routed through explicit adapters/services, must preserve auditability, and must mask secrets in logs, UI, errors, tests, and screenshots.
6. Before installing or invoking a new tool, briefly state why it is needed, what it will access, and how it fits the token-efficient route.
7. Any new dependency must be added to `requirements.txt` or `pyproject.toml`, pinned or version-bounded where appropriate, and documented in `docs/CODEX_STATE.md`.
8. If a tool/provider fails with auth, quota, paid-wall, rate-limit, or repeated 4xx errors, record it in provider status, cool it down, and do not retry it across all companies in the same run.
9. Never expose real secrets in prompts, docs, generated files, logs, UI, screenshots, test output, or error messages.

---

## Token-efficient planning and execution rule

For every Codex task, choose the most reliable route that uses the least context and avoids repeated, wasteful investigation.

Default workflow:

1. Restate the objective and constraints in 3-6 bullets.
2. Identify the smallest set of files that can answer the question.
3. Read project memory first, not large logs or full source dumps:
   - `AGENTS.md`
   - `docs/CODEX_STATE.md`
   - `docs/ARCHITECTURE.md`
   - `docs/FEATURE_MAP.md`
   - `docs/MODULE_PATTERNS.md`
   - `docs/DATA_PIPELINE.md` for data work
   - `docs/DATABASE_CONTRACT.md` if it exists
   - `docs/TOOL_SKILL_DEPENDENCY_POLICY.md` if it exists
4. Use targeted search (`rg`, file names, symbols, errors) before opening files.
5. Inspect only the smallest relevant snippets. Do not paste or reread entire large files unless necessary.
6. Before editing, produce a plan with the expected files to modify, verification commands, and rollback approach.
7. Prefer a small vertical slice over broad refactors.
8. Use existing docs and state files to preserve context; do not rely on long chat history.
9. After implementation, update `docs/CODEX_STATE.md` with a concise summary so future tasks need fewer tokens.
10. If uncertainty remains, ask one focused question or state the assumption. Do not explore many speculative paths.

Cost-control and loop-prevention rules:

- Do not repeatedly run a known failing provider across all tickers. Use a doctor/check step first.
- If a provider returns paid-wall, auth, quota, or repeated 4xx errors, mark it in provider status and skip/cool down it for the run.
- For data pipelines, test with 1-3 tickers first, then 10, then all companies.
- For logs, inspect `tail`, grep specific errors, or use row counts. Do not reread full logs.
- For tests, run targeted tests first, then the broader suite if needed.
- Do not perform unrelated cleanup, formatting, dependency changes, or architecture rewrites unless the plan requires them.
- Stop after one failed broad approach and redesign the plan; do not keep retrying the same expensive route.

Required plan fields:

```text
Goal:
- ...

Constraints:
- ...

Token-efficient route:
- Files to read first:
- Targeted searches to run:
- Files intentionally not read unless needed:
- Smallest implementation slice:
- Escalation path if this fails:

Planned files to modify:
- ...

Verification:
- ...

Rollback:
- ...
```
