# Data Retention and Destructive Operation Policy

This file defines how the project prevents accidental or unauthorized data clearing.

## Default rule

Any data clear is forbidden unless the user explicitly approves the exact target scope, or an opt-in retention policy explicitly covers a narrow rebuildable cache target.

Do not clear, truncate, drop, overwrite, reset, purge, or bulk-delete data by default.

## Protected data

The rule applies to all project data, including:

- canonical database tables
- raw provider payloads
- processed data
- UI data/read-model snapshots
- cache
- state and checkpoints
- source registry
- manual inputs
- update runs
- provider status
- logs
- reports and exports
- backups
- audit evidence

## Required safeguards

Before any approved destructive operation:

1. Identify the exact target scope.
2. Prefer non-destructive alternatives such as upsert, versioned snapshot, soft delete, archival table, tombstone, or retention flag.
3. Run a dry-run or preview when practical.
4. Report target tables/paths, expected row/file counts, and reason.
5. Require an explicit confirmation flag or exact user approval.
6. Create or verify a backup when practical.
7. Record an audit entry with timestamp, command, target scope, counts, reason, backup path, and result.

## Forbidden defaults

- resetting the database to fix a bug
- clearing state to make an update pass
- deleting raw payloads during cleanup
- deleting UI data without a scoped rebuild plan
- removing logs or backups to hide errors
- broad `DELETE`, `DROP TABLE`, `TRUNCATE`, `rm -rf`, or `Remove-Item -Recurse` in normal refresh paths
- silent cleanup during startup, tests, migrations, retries, or error recovery

## If permission is ambiguous

Stop and ask for explicit approval. Do not clear data.
