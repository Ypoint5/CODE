# Architecture

This file helps humans and Codex quickly understand the project structure.

---

## Recommended Python architecture

```text
project/
|-- AGENTS.md
|-- README.md
|-- .env.example
|-- requirements.txt or pyproject.toml
|-- docs/
|   |-- CODEX_STATE.md
|   |-- ARCHITECTURE.md
|   |-- FUNCTIONS.md
|   |-- DEBUGGING.md
|   |-- CODEX_PROMPTS.md
|   |-- FEATURE_MAP.md
|   |-- MODULE_PATTERNS.md
|   |-- TECH_RESEARCH.md
|   |-- DATA_SOURCES.md
|   |-- SECRETS.md
|   |-- CHANGELOG.md
|   |-- DECISIONS.md
|-- src/
|   |-- app/
|       |-- main.py
|       |-- config.py
|       |-- logging_config.py
|       |-- errors.py
|       |-- core/
|       |-- adapters/
|       |-- utils/
|       |-- ui/
|       |-- i18n/
|-- tests/
|-- scripts/
|-- logs/
|-- data/
    |-- raw/
    |-- processed/
    |-- source_registry.jsonl
```

---

## Module responsibilities

### main.py

Allowed:

- load config
- initialize logging
- call the main workflow
- print or return the result

Not allowed:

- business decisions
- browser details
- API request details
- storage details

### config.py

Allowed:

- read environment variables
- build config objects
- validate basic configuration
- mask secrets in debug output

### core/

Business logic only.

Not allowed:

- browser automation
- direct external API calls
- direct database operations
- complex file-system operations

### adapters/

External systems:

- browser
- API
- files
- database
- third-party services

### ui/ and i18n/

User-facing UI strings. Chinese UI text is allowed only here or in an equivalent UI text location.

### data/

Data reproducibility:

- data/raw/: raw source backups
- data/processed/: processed output
- data/source_registry.jsonl: machine-readable source records

---

## Shared pattern policy

Similar modules should share architecture, naming, logging, error handling, tests, and documentation style.

Before adding a similar module, check:

```text
docs/MODULE_PATTERNS.md
```

Before modifying a feature, check:

```text
docs/FEATURE_MAP.md
```

---

## Debug map

Config issue:

```text
src/app/config.py
.env.example
docs/SECRETS.md
```

Business logic issue:

```text
src/app/core/
tests/
```

External interaction issue:

```text
src/app/adapters/
logs/latest.log
```

Data source issue:

```text
docs/DATA_SOURCES.md
data/source_registry.jsonl
data/raw/
```

Research or framework decision issue:

```text
docs/TECH_RESEARCH.md
docs/DECISIONS.md
```

Feature linkage issue:

```text
docs/FEATURE_MAP.md
```

Shared pattern issue:

```text
docs/MODULE_PATTERNS.md
```

Long-context issue:

```text
docs/CODEX_STATE.md
```

---

## Data pipeline and cache architecture

Data collection and analysis workflows should separate:

```text
data/raw/          raw source backups
data/processed/    processed outputs
data/cache/        temporary cache
data/ui_data/      derived UI snapshots/read-model cache
data/state/        sync state, checkpoints, cursors, watermarks, hashes
data/source_registry.jsonl
```

Before changing data refresh behavior, check:

```text
docs/DATA_PIPELINE.md
docs/CACHE_POLICY.md
```

---

## Unified local database architecture

For data-heavy local systems, the architecture must route all canonical business data through the local database configured by environment variables.

```text
.env / config.py
  -> provider doctor and capability registry
  -> incremental update planner
  -> provider adapters
  -> normalizers and validators
  -> canonical local database
  -> derived metrics and scoring
  -> read models / database views
  -> ui_data / read-model cache / UI snapshots
  -> UI, reports, alerts, exports
```

## UI data/read-model cache architecture

Frontend screens may use a derived UI data layer to speed up reads. This layer should contain prebuilt display payloads for company dashboards, ticker cards, earnings cards, chart series, AI supply-chain graphs, capex maps, technology roadmap views, report summaries, provider health panels, and data-quality panels.

Rules:

- Generate UI data from canonical database tables, validated manual inputs, stored evidence, or reproducible calculations.
- Store provenance/status fields so every displayed value can be traced back to a source or calculation.
- Refresh affected UI snapshots after canonical updates; parallelize independent snapshot builds when safe.
- Do not use UI snapshots as the source of truth. They are rebuildable read models.
- If a UI snapshot is missing or stale, fall back to canonical read models and surface the data status in the UI.

---

The UI must not bypass the canonical database. If UI needs data, create or reuse a repository/read-model function instead of reading provider responses or CSV files directly.

---

## STU product architecture

STU is an exam-aware Socratic tutoring system. The architecture follows the role layout of `education-tutor-agent`, but uses this project's canonical database and provenance rules.

```text
uploaded textbook / exam paper
  -> source registry and raw backup
  -> parsing, validation, chunking, and metadata
  -> PDF outline split into lesson-scoped PDFs when available
  -> canonical SQLite database
  -> vector / hybrid retrieval indexes as derived read assets
  -> exam weighting and knowledge-star snapshots
  -> subject strategy and lesson planner
  -> Socratic tutor session policy
  -> assessment blueprint and response evaluation
  -> mistake-book entries and next-lesson review queue
  -> UI/read-model snapshots and optional voice classroom
```

### Runtime layers

```text
src/app/main.py
src/app/config.py
src/app/errors.py
src/app/web.py
src/app/db/schema.sql
src/app/core/
  exam_weighting.py
  subject_detection.py
  subject_strategy.py
  lesson_planner.py
  lesson_runtime.py
  tutor_turn.py
  assessment.py
  mistake_book.py
  socratic_policy.py
  philosophy_story.py
src/app/adapters/       # local uploads plus provider, RAG, STT, TTS, and file adapters
src/app/services/       # orchestration across core rules and adapters
src/app/repositories/   # canonical SQLite reads and writes
src/app/read_models/    # optional future materialized UI snapshots
src/app/ui/             # local dashboard rendering
src/app/i18n/           # user-facing Chinese strings only
tests/
```

### Design constraints

- `education-tutor-agent` supplies the conceptual modules: Socratic tutor, quiz generator, learning path planner, progress tracker, and curriculum loader.
- EduRAG-style logic belongs behind a textbook RAG adapter: PDF page extraction, chunking, metadata, retrieval, citation, and strict context gates.
- AI Math Tutor-style voice logic belongs behind a voice-session adapter: WebSocket session, STT, LLM, streamed TTS, cancellation, and latency logging.
- OpenAI text tutoring belongs behind `src/app/services/tutor_service.py` and `src/app/adapters/openai_llm.py`; UI code must only call the local HTTP endpoint.
- Core tutoring and weighting rules must remain testable without live provider credentials.
- Chinese UI text is allowed only under `src/app/i18n/`, UI, or prompt-content resources.
- The local dashboard supports textbook upload, independent exam-paper upload, and wrong-question photo upload. These files are staged under `data/uploads/` and must later be normalized into the canonical database before production scoring or reports use them.
- The local dashboard is routed by feature page: dashboard, independent exam-paper weighting, textbooks, courses, classroom, wrong book, assessment, and reports. The classroom page references only the selected lesson PDF.

### Conversational lesson runtime

```text
classroom or assessment page
  -> GET /lesson-page/<book>/<lesson>/<page>.png
  -> PyMuPDF renders exactly one lesson PDF page
  -> browser keeps a bounded teacher/student history
  -> POST /api/tutor/respond
  -> tutor service extracts page-marked lesson text with visible-page priority
  -> subject prompt + mode prompt + machine markers
  -> visible reply, target page, answer result, and completion state
```

- `src/app/i18n/math_teacher_prompt.py` and `english_teacher_prompt.py` own the subject prompts.
- `src/app/core/tutor_turn.py` owns the one-turn protocol and strips machine-only page/result/completion markers.
- `src/app/adapters/pdf_page_renderer.py` renders an exact page; the browser never embeds a vertically scrolling PDF viewer.
- `src/app/services/mistake_service.py` starts empty and writes only real incorrect assessment answers or OCR photo records to canonical SQLite.
- Assessment completion points directly to the mastery report; the mistake book remains an independent page.

### Three-workspace runtime

```text
browser routes
  -> UI renderer
  -> LearningRepository read models
  -> data/stu.sqlite3

exam/photo upload
  -> immutable local upload
  -> bounded task executor
  -> PyMuPDF text or RapidOCR fallback
  -> optional OpenAI structured mapping
  -> transactional canonical writes
  -> retryable job state
```

- Exam, photo, and classroom business records are canonical in `data/stu.sqlite3`.
- Background workers perform extraction and model calls; SQLite writes remain serialized by the repository transaction lock.
- The UI never reads raw OCR or provider payloads directly.
