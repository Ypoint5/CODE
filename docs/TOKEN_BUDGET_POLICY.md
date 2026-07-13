# Token Budget Policy

Codex should choose the safest plan that consumes the least context and avoids repetitive exploration.

## Default route

1. Read project memory and rules first.
2. Use targeted search before opening large files.
3. Inspect only relevant snippets.
4. Build a small vertical implementation slice.
5. Verify with targeted tests first.
6. Update project memory after the change.

## Required planning block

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

## Loop prevention

- Do not rerun all 127 tickers against a provider that already returned paid-wall, quota, auth, or repeated 4xx errors.
- Use provider doctor, smoke test 1-3 tickers, then scale to 10, then all companies.
- Use `tail`/`rg` for logs instead of rereading entire log files.
- Use targeted tests before full test suites.
- If an approach fails twice for the same reason, stop and revise the plan.
