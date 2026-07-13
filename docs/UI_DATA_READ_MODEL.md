# UI Data / Read-Model Cache

This document defines the derived UI data layer used to speed up dashboard reads.

## Purpose

Use `ui_data`, read-model tables, materialized views, or files under `data/ui_data/` for frontend display payloads that are expensive to build on every page load.

The UI data layer is not the source of truth. It must be rebuildable from canonical database tables, validated manual inputs, stored source evidence, and reproducible calculations.

## Recommended objects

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

## Recommended fields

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

## Build rules

1. Build UI data only from canonical tables, validated manual inputs, stored evidence, or reproducible calculations.
2. Rebuild affected snapshots after canonical updates.
3. Use incremental rebuilds when possible.
4. Parallelize independent company, metric, chart, graph, report-summary, and provider-status builds with bounded concurrency.
5. Keep writes transaction-safe and idempotent.
6. Use stable snapshot keys, source hashes, and build versions.
7. Preserve deterministic output for the same inputs and build version.

## Missing-data rules

UI data must not fill gaps with plausible values. If inputs are unavailable, stale, conflicting, paywalled, failed, or unverifiable, the UI snapshot must show one of:

```text
unknown
not_available
stale
conflict
needs_review
```

## Failure and fallback

If a build fails:

- preserve the last known good snapshot when practical
- mark the snapshot `stale` or `needs_review`
- record the build failure and error reason
- allow the frontend to fall back to canonical read models
- surface the stale or fallback status in the UI

## Cleanup

Expired UI snapshots may be cleaned only when canonical data, raw payloads, update state, source registry, manual inputs, and audit evidence remain intact.
