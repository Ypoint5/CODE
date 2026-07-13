# Changelog

## Unreleased

- Installed Codex project rules.
- Added technical research rule.
- Added English-only internal content rule.
- Added shared module pattern rule.
- Added feature linkage and change-impact rule.
- Added data source tracking and backup rule.
- Added safe secrets handling rule.

- Added incremental data pipeline rule.
- Added cache cleanup policy.
- Added data/cache/ and data/state/ folders.
- Added scripts/cleanup_cache.ps1.




## v7.3 - PowerShell encoding and no unauthorized data clearing

- Added a debugging rule that PowerShell terminal mojibake is usually an output encoding issue, not proof of UTF-8 source corruption.
- Required checking console/session encoding before changing source files or converting encodings.
- Added a hard rule that no data may be cleared, truncated, dropped, overwritten, reset, purged, or bulk-deleted without explicit user permission for the exact scope.
- Added dry-run, explicit confirmation, backup, and audit requirements for approved destructive operations.
- Added `docs/DATA_RETENTION_AND_DESTRUCTIVE_POLICY.md`.

## v7.2 - UI data/read-model cache policy

- Added a derived `ui_data` / read-model cache policy for faster frontend reads.
- Added recommended UI snapshot objects for company dashboards, ticker cards, earnings cards, chart series, capex maps, AI supply-chain graphs, technology roadmaps, report summaries, provider status, and data-quality panels.
- Required UI data to preserve provenance/status fields and remain rebuildable from canonical inputs.
- Required missing, stale, conflicting, failed, paywalled, or unverifiable UI values to remain explicit rather than fabricated.
- Added parallel, idempotent, deterministic UI snapshot build rules.
- Added `docs/UI_DATA_READ_MODEL.md` and `data/ui_data/`.

## v7.1 - Parallel updates and data truth policy

- Added safe bounded parallel execution rules for independent provider, ticker, metric, validation, export, and report jobs.
- Required configurable concurrency, provider rate-limit compliance, circuit breakers, and deterministic outputs.
- Required transaction-safe, idempotent database writes and shared-state updates during parallel runs.
- Added strict no-fabrication rules for data, explanations, scores, reports, and investment conclusions.
- Required explicit unknown/not_available/stale/conflict/needs_review status for missing, stale, conflicting, failed, paywalled, or unverifiable data.
- Added reusable Codex prompts for parallel incremental updates and data-truth audits.

## v7 - AI earnings tool and skill policy

- Added `docs/TOOL_SKILL_DEPENDENCY_POLICY.md`.
- Added explicit permission for necessary free plugins, free connectors, official APIs, available skills, and Python packages.
- Clarified that email, Koyfin, browser login, browser automation, and notification tools are not categorically banned.
- Required new tools to be justified by risk reduction, token savings, reliability improvement, or required data access.
- Required login/browser/notification tools to use adapters/services, masked secrets, and provider/tool status tracking.
- Preserved unified database, incremental update, provider doctor, circuit breaker, and token-efficient planning requirements.
