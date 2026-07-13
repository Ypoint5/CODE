# Tool, Skill, and Dependency Policy

This project may use free plugins, free data connectors, official APIs, available skills, and Python packages when they are necessary for the task.

## Core rule

New tools are permitted only when they improve reliability, reduce token usage, reduce implementation risk, or unlock a required data source.

## Allowed when necessary

The following are not categorically banned:

- email-based tools
- Koyfin or similar configured data tools
- browser login
- browser automation
- notification tools
- free plugins and skills
- free or official API connectors
- Python packages

They may be used when configured, justified, stable enough for the workflow, and consistent with the token-efficient route.

## Guardrails

1. Prefer existing project code, the canonical database, current `.env` providers, and Python standard libraries before adding anything new.
2. Do not expose secrets in logs, UI, screenshots, prompts, docs, tests, generated files, or error messages.
3. Route login-based and browser-based workflows through explicit adapters/services.
4. Record provider/tool status and failures in the database or provider status layer.
5. If a provider returns auth errors, quota errors, paid-wall errors, rate limits, or repeated 4xx errors, stop retrying it across the full universe and use fallback providers where practical.
6. Add new dependencies to `requirements.txt` or `pyproject.toml`, with pinned or bounded versions where appropriate.
7. Update `docs/CODEX_STATE.md` with what was added, why, and how to test it.

## Required pre-use note

Before installing or invoking a new tool, write a brief note:

```text
Tool needed:
- ...

Why existing code/providers are insufficient:
- ...

What it will access:
- ...

How it reduces risk, saves tokens, or unlocks data:
- ...

Secret handling:
- ...
```
