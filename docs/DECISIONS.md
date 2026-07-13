# Decision Records

This file records important architecture decisions so Codex does not forget why the project is designed this way.

---

## 0001 - Use Codex project rules

Reason:

- Long context can be forgotten.
- Multi-step debugging can become hard to locate.
- AI agents may edit unrelated files.
- Project state and edit boundaries need to be explicit.

Decision:

- Use AGENTS.md for project rules.
- Use docs/CODEX_STATE.md for current state.
- Use docs/ARCHITECTURE.md for structure.
- Use docs/FUNCTIONS.md for function and parameter notes.
- Use docs/DEBUGGING.md for troubleshooting.
- Use Git to detect unrelated changes.

---

## 0002 - Research before major implementation

Reason:

- Early technical choices affect long-term maintainability.
- Similar programs often have mature mainstream solutions.
- Comparing approaches reduces blind trial-and-error.

Decision:

- Research mainstream solutions before new programs, major features, external integrations, and framework choices.
- Record findings in docs/TECH_RESEARCH.md.

---

## 0003 - English-only internal project content

Reason:

- English code, docs, logs, and tests improve consistency with libraries, tooling, error messages, and AI coding agents.
- Non-English internal files can cause encoding issues on some Windows tools.
- User-facing Chinese UI may still be required.

Decision:

- Internal project content is English by default.
- All markdown files in this template are English.
- Chinese is allowed only for user-facing UI strings.
- UI strings should be isolated in UI, i18n, locale, or constants files.

---

## 0004 - Traceable external data

Reason:

- Network data can change or disappear.
- Debugging requires knowing exact source, access time, and raw response.

Decision:

- Record external data sources in docs/DATA_SOURCES.md.
- Keep raw backups under data/raw/ when practical.
- Keep processed outputs under data/processed/.

---

## 0005 - Safe secrets handling

Reason:

- Credentials are needed for real programs.
- Plaintext secrets in code, docs, logs, or Git create high risk.

Decision:

- Use .env or secret managers.
- Keep .env ignored by Git.
- Put placeholders only in .env.example.
- Never log or commit secrets.

---

## 0006 - Shared architecture for similar modules

Reason:

- Similar modules with different structures are hard to debug and maintain.
- Consistent patterns make future changes safer.
- Codex can locate and update related modules more reliably when patterns are documented.

Decision:

- Similar modules must reuse existing patterns when possible.
- Shared patterns are recorded in docs/MODULE_PATTERNS.md.
- Pattern changes must trigger review of dependent modules.

---

## 0007 - Feature linkage and change-impact tracking

Reason:

- A feature may include logic, rules, UI text, tests, docs, data, config, and secrets.
- Changing only one part can leave the rest inconsistent.

Decision:

- Feature relationships are recorded in docs/FEATURE_MAP.md.
- Feature changes must check and update linked parts.

---

## 0008 - Incremental data pipelines and cache cleanup

Reason:

- Repeated full downloads waste time, bandwidth, and API quota.
- Incremental state improves reliability and reproducibility.
- Cache can grow silently and cause stale or inconsistent results.
- Scheduled cleanup prevents disk bloat and reduces debugging noise.

Decision:

- Data collection and analysis workflows should use incremental updates by default.
- Pipelines should store state under data/state/ or another documented state location.
- Cache should live under data/cache/ and have a documented cleanup policy.
- docs/DATA_PIPELINE.md and docs/CACHE_POLICY.md must be updated when refresh or cache behavior changes.

---

## 0009 - Use tutor-agent roles with local STU architecture

Reason:

- The requested base framework, `education-tutor-agent`, matches the desired role layout for Socratic tutoring, quiz generation, learning paths, progress tracking, and curriculum retrieval.
- The upstream repository is small and does not yet satisfy this project's canonical database, provenance, Chinese exam-weighting, mistake-book, or TTS requirements.
- The current workspace already contains project rules and should not be replaced by a root clone.

Decision:

- Use `education-tutor-agent` as the conceptual role framework.
- Implement STU modules under `src/app` using local service, adapter, repository, and documentation patterns.
- Keep external RAG and voice systems behind future adapters.
- Do not import a `DroNa/EduRAG` repository until the exact URL is confirmed.

---

## 0010 - Start with provider-free deterministic domain logic

Reason:

- The complete product needs LLM, RAG, STT, and TTS providers, but those integrations require credentials, privacy review, and exact repository/source confirmation.
- Exam weighting, lesson planning, assessment blueprint rules, mistake-book behavior, and Socratic guardrails can be tested without live providers.

Decision:

- First slice implements pure core modules and tests.
- Live provider calls, PDF parsing, vector indexes, WebSocket voice sessions, and UI are postponed until the domain and data contracts are stable.
- `.env.example` records placeholders only.
