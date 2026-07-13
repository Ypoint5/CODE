# Codex Prompts

This file contains reusable prompts.

---

## 1. Plan a new program or major feature

```text
Follow project rules to plan xxx. First research mainstream technical solutions, compare options, record findings in docs/TECH_RESEARCH.md, then propose an implementation plan. Do not edit code before the plan is clear.
```

---

## 2. Create a similar module

```text
Before creating xxx, search for similar modules and identify the existing shared pattern. Reuse the pattern when possible. Update docs/MODULE_PATTERNS.md and docs/FEATURE_MAP.md if needed.
```

---

## 3. Modify a feature

```text
Before modifying xxx, read docs/FEATURE_MAP.md and list all linked logic, rules, UI text, docs, tests, data sources, config, and secrets. Modify only planned files and update linked docs at the end.
```

---

## 4. Fix a bug

```text
Fix this bug: xxx.

Follow project rules:
1. Read AGENTS.md and docs/CODEX_STATE.md first.
2. Identify the cause.
3. Search for similar modules and shared patterns.
4. Propose a change plan.
5. Modify only planned files.
6. Run tests.
7. Update docs/CODEX_STATE.md.
```

---

## 5. Add external data fetching

```text
Add data fetching for xxx.

Requirements:
1. Record all source URLs or API endpoints.
2. Store raw data backup under data/raw/ when practical.
3. Store processed data under data/processed/.
4. Update docs/DATA_SOURCES.md.
5. Append a record to data/source_registry.jsonl when practical.
6. Do not commit private, paid, large, or sensitive raw data unless approved.
```

---

## 6. Add credential or API key support

```text
This feature requires an API key or account credential.

Requirements:
1. Do not hard-code secrets.
2. Use environment variables.
3. Add placeholder names to .env.example only.
4. Update docs/SECRETS.md.
5. Do not print secrets in logs.
6. Mask secrets in debug output.
```

---

## 7. Enforce minimal change

```text
Make the smallest safe fix only. Do not refactor, do not optimize unrelated code, and do not modify files outside the plan.
```

---

## 8. Restore context

```text
Stop. Restore context first by reading:
1. AGENTS.md
2. docs/CODEX_STATE.md
3. docs/ARCHITECTURE.md
4. docs/FUNCTIONS.md
5. docs/FEATURE_MAP.md
6. docs/MODULE_PATTERNS.md
7. docs/DEBUGGING.md

Then summarize the current state before continuing. Do not guess from memory.
```

---

## 9. Check for unrelated edits

```text
Stop. Run git status and git diff first. List all changed files and classify them:
1. planned changes
2. out-of-plan changes
3. files that should be reverted
```

---

## 10. Finish task summary

```text
Finish this task and summarize:
1. Files changed.
2. Why each file changed.
3. How to run.
4. How to test.
5. Test result.
6. Whether there were out-of-plan changes.
7. Whether docs/CODEX_STATE.md was updated.
8. Whether docs/FEATURE_MAP.md or docs/MODULE_PATTERNS.md needed updates.
9. Whether docs/TECH_RESEARCH.md, docs/DATA_SOURCES.md, or docs/SECRETS.md needed updates.
10. Remaining risks.
```

---

## 11. Plan a data collection or analysis program

```text
Follow project rules to plan xxx. First research mainstream technical solutions. Design it as an incremental update pipeline by default. Include sync state, duplicate detection, raw backup, processed output, cache policy, cleanup schedule, and recovery behavior. Record the design in docs/DATA_PIPELINE.md and docs/CACHE_POLICY.md before editing code.
```

---

## 12. Add data fetching

```text
Add data fetching for xxx. Use incremental updates by default. Record source URLs, request parameters, raw backup paths, processed output paths, sync state, and cache cleanup policy. Update docs/DATA_SOURCES.md, docs/DATA_PIPELINE.md, and docs/CACHE_POLICY.md.
```

---

## 13. Add cache cleanup

```text
Add or update cache cleanup for xxx. Use the existing cache policy. Prefer deleting temporary cache files before raw or processed data. Do not delete pipeline state. Update docs/CACHE_POLICY.md and add tests when practical.
```

---

## 14. Build or refactor an env-driven local data system

```text
Build/refactor this project as an env-driven local data system.

Hard requirements:
1. Read all runtime configuration and provider keys from `.env` through config code. Do not hard-code secrets and do not print real secrets.
2. Use the database path from `ACTD_DB_PATH` as the canonical local database.
3. All provider data, manual metrics, macro data, prices, earnings calendar data, derived metrics, scores, alerts, and reports must flow through the canonical database.
4. UI must only call repository/read-model functions or trigger a refresh service. UI must not fetch provider data directly and must not maintain parallel financial data state.
5. Use incremental updates by default: provider/ticker/metric state, TTL, checkpoint, idempotent upsert, duplicate detection, and recovery after failure.
6. Implement provider health and circuit breaker behavior: paid-wall, quota, auth, and repeated 4xx errors disable/cool down that provider for the current run.
7. Treat CSV/JSON/HTML/Markdown files as exports/backups/staging only, not canonical stores.
8. Add tests proving that repeated updates do not duplicate rows, UI can run from a seeded DB without internet, and provider failures do not corrupt existing data.

Before editing, provide a token-efficient plan with files to read, targeted searches, files not to read unless needed, smallest implementation slice, verification, and rollback.
```

## 15. Refactor UI to database-only read models

```text
Refactor the UI so it reads only from the canonical database through repositories/read-models.

Requirements:
1. Search the UI for direct imports of provider adapters, raw data files, `.env`, and duplicated metric calculations.
2. Replace those with read-model functions backed by database views or queries.
3. If a metric is shown in multiple UI locations, make them use the same read model.
4. UI may trigger an update command, but the update service must own external fetches and database writes.
5. Add tests or static checks preventing UI modules from importing provider adapters directly.
6. Update docs/DATABASE_CONTRACT.md, docs/ARCHITECTURE.md, and docs/CODEX_STATE.md.

Use the smallest safe change. Do not rewrite the full UI unless necessary.
```

## 16. Add provider doctor and circuit breaker

```text
Add or improve provider doctor and circuit breaker behavior.

Requirements:
1. Before running a full universe update, check provider availability with a cheap request.
2. If a provider returns paid-wall, auth, quota, rate limit, or repeated 4xx errors, record provider_status and cooldown_until.
3. Do not retry the same failing provider for every company in the same run.
4. Continue with fallback providers when possible.
5. Show provider health in the UI from the database.
6. Mask all secrets in logs and UI.
7. Add a smoke test with 1-3 tickers, then 10, then full universe.
```

## 17. Token-efficient Codex route

```text
Before working, use the most reliable and token-efficient route:
1. Read AGENTS.md and concise docs first.
2. Use targeted `rg` searches before opening files.
3. Inspect only relevant snippets, not full logs or full files unless necessary.
4. Plan the smallest vertical slice.
5. Avoid repeating a known failing provider or command.
6. Run targeted tests first.
7. Update docs/CODEX_STATE.md so future runs need less context.

Include this block in the plan:
- Files to read first
- Targeted searches to run
- Files intentionally not read unless needed
- Smallest implementation slice
- Escalation path if this fails
- Verification
- Rollback
```


---

## 17. Add or use a free plugin, skill, API connector, or package

```text
Use the Tool, Skill, and Dependency Policy.

You may install, configure, and call free plugins, free data connectors, official APIs, available skills, and Python packages when necessary.

Before using a new tool, state:
1. Why the existing project code, canonical database, current `.env` providers, or standard library are insufficient.
2. What the tool will access.
3. How it reduces risk, saves tokens, improves reliability, or unlocks required data.
4. How secrets will be masked.
5. What dependency or documentation files must be updated.

Email, Koyfin, browser login, browser automation, and notification tools are not banned by default. Use them when configured and justified, through explicit adapters/services, with masked secrets and provider/tool status tracking.
```

## 18. Audit tool and provider usage

```text
Audit current tool/provider usage.

Goals:
1. Find provider calls that bypass provider doctor or circuit breaker.
2. Find repeated retries against paid-wall, auth, quota, rate-limit, or repeated 4xx failures.
3. Find UI code that directly invokes provider adapters or login/browser tools.
4. Find dependencies that are installed but undocumented.
5. Propose the smallest safe plan to route tools through adapters/services and database-backed read models.

Do not edit code until the audit report and token-efficient plan are complete.
```


---

## 19. Add or improve parallel incremental updates

```text
Improve xxx so independent update steps run in safe bounded parallel where practical.

Requirements:
1. Identify which steps can safely run in parallel, such as provider checks, ticker fetches, metric fetches, page pulls, validation, normalization, derived metric recalculation, exports, or report generation.
2. Respect provider rate limits, quotas, timeouts, cooldowns, circuit breakers, and login/paid-wall restrictions.
3. Make concurrency configurable with a safe default, such as --workers or environment variables.
4. Keep schema changes, canonical database writes, update_state, provider_status, and update_runs transaction-safe and idempotent.
5. Use stable job keys and upsert keys so retries and parallel runs cannot duplicate rows.
6. Preserve deterministic outputs regardless of job completion order.
7. Add tests proving repeated parallel updates do not duplicate rows or corrupt state.
8. Update docs/DATA_PIPELINE.md, docs/DATABASE_CONTRACT.md, and docs/CODEX_STATE.md.
```

---

## 20. Audit data truth and no-fabrication behavior

```text
Audit xxx for data truth, provenance, and no-fabrication behavior.

Requirements:
1. Do not invent data, dates, source names, URLs, endpoints, company facts, explanations, scores, rankings, or investment conclusions.
2. Trace every provider fact to provider/source, access time, request parameters when practical, raw payload hash or path, unit, period, as-of date, freshness status, and validation status.
3. Trace every derived metric, score, alert, report statement, or investment conclusion to stored inputs and a calculation version.
4. Separate observed facts, manual inputs, calculated values, estimates, assumptions, and interpretations.
5. If data is missing, stale, conflicting, paywalled, failed, or unverifiable, output unknown/not_available/stale/conflict/needs_review with the reason.
6. Add validation gates for type, unit, period, duplicate keys, freshness, source coverage, and reasonable ranges.
7. Add tests proving missing or conflicting data does not create plausible fake values or unsupported explanations.
8. Update docs/DATA_SOURCES.md, docs/DATA_PIPELINE.md, docs/DATABASE_CONTRACT.md, and docs/CODEX_STATE.md as needed.
```


---

## 21. Add UI data/read-model cache for faster dashboard reads

```text
Add or improve a derived UI data/read-model cache for xxx to speed up frontend reads.

Requirements:
1. Keep the canonical local database as the source of truth. UI data is a rebuildable display cache, not a fact store.
2. Identify frontend pages that repeatedly run complex joins, parse raw payloads, recompute chart series, rebuild graph layouts, or regenerate summaries.
3. Create or update UI snapshots such as ui_company_snapshot, ui_ticker_dashboard, ui_earnings_cards, ui_chart_series, ui_capex_map, ui_supply_chain_graph, ui_tech_roadmap, ui_report_summary, ui_provider_status, and ui_data_quality_panel where useful.
4. Preserve source provenance and status fields on every UI record: source_table, source_id, provider/source URL, source timestamp, update_run_id, source hash, calculation method/version, data_status, confidence, and last_verified_at when practical.
5. Never fabricate missing UI values. Show unknown/not_available/stale/conflict/needs_review when inputs are missing, stale, conflicting, failed, or unverifiable.
6. Refresh affected UI snapshots after canonical updates. Use bounded parallelism for independent company, metric, chart, graph, report, and provider-status builds when practical.
7. Make UI builds idempotent and deterministic with stable snapshot keys, build_version, and source_hash.
8. If UI snapshot generation fails, keep the last known good snapshot where practical, mark it stale or needs_review, and allow fallback to canonical read models.
9. Add tests proving UI data rebuilds do not duplicate records, do not fabricate missing data, and preserve provenance/status.
10. Update docs/DATA_PIPELINE.md, docs/DATABASE_CONTRACT.md, docs/UI_DATA_READ_MODEL.md, and docs/CODEX_STATE.md.
```


---

## 22. Debug PowerShell mojibake without changing source encoding first

```text
Debug the garbled Chinese/mojibake shown in PowerShell for xxx.

Requirements:
1. Treat this as a terminal/output encoding issue first, not source-code corruption.
2. Verify whether the relevant files are valid UTF-8 before editing file contents.
3. Check `[Console]::OutputEncoding`, `$OutputEncoding`, `chcp`, terminal profile settings, font/rendering, and Python stdout/stderr encoding.
4. Test a UTF-8 session with `chcp 65001`, UTF-8 OutputEncoding, and `PYTHONIOENCODING=utf-8` when Python is involved.
5. Do not mass-convert files, rewrite source text, remove Chinese UI strings, or change repository encodings unless byte-level inspection proves the file itself is corrupt.
6. Document the root cause and fix in docs/DEBUGGING.md or docs/CODEX_STATE.md.
```

---

## 23. Add safeguards against unauthorized data clearing

```text
Audit xxx and add safeguards so no data can be cleared without explicit permission.

Requirements:
1. Find commands or code paths that can clear, truncate, drop, overwrite, reset, purge, or bulk-delete data.
2. Include raw data, canonical database tables, processed data, UI data/read-model snapshots, cache, state, logs, manual inputs, source registry, provider status, update runs, reports, exports, and backups.
3. Block destructive operations by default.
4. Prefer upsert, versioned snapshot, soft delete, archival table, tombstone, or retention flag over hard deletion.
5. Add dry-run/preview behavior showing target tables/paths, expected row/file counts, and reason.
6. Require explicit confirmation such as `--confirm-delete` or `--confirm-clear` for any approved destructive operation.
7. Create or verify a backup when practical.
8. Add audit logging for timestamp, operation, target scope, counts, reason, backup path, and result.
9. Add tests proving normal refresh, migration, startup, retry, and cache cleanup paths do not clear data silently.
10. Update docs/DATA_RETENTION_AND_DESTRUCTIVE_POLICY.md, docs/DATA_PIPELINE.md, docs/CACHE_POLICY.md, docs/DATABASE_CONTRACT.md, and docs/CODEX_STATE.md.
```

---

## 24. STU subject teacher prompts

- Shared subject/stage source of truth: `src/app/i18n/subject_prompt_profiles.py`, selected from server-owned textbook subject and school-stage metadata.
- Prompt protocol source of truth: `src/app/core/tutor_turn.py`; each request receives only its active-stage strategy.
- Chinese and English preview may request one grade-adaptive, server-validated verbatim reading task after observation and silent browsing. It is optional content matching, not pronunciation scoring or a completion gate.
- Legacy mathematics, Chinese, and English prompt modules remain compatibility references; they are not allowed to override the active subject/stage profile.
- The mathematics prompt intentionally excludes the former rule that requested a new conversation every approximately 50 turns.
- Runtime-only page, result, preview-evidence, reading-task, and completion markers are parsed by `src/app/core/tutor_turn.py` and removed before the child sees the reply.
- Teaching and assessment use separate module-local stage sequences. Assessment may start without preview, while explanation still requires preview and extension practice still requires textbook practice.
