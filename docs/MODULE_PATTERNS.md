# Module Patterns

This file records shared module patterns so similar modules stay consistent and easy to maintain.

Update this file when adding a new repeated module type or changing a shared architecture pattern.

---

## Purpose

Similar modules should not each invent their own structure.

Consistent modules are easier to:

- read
- debug
- test
- extend
- refactor
- document
- maintain with Codex

---

## General rule

Before creating a module that is similar to an existing one:

1. Search for similar modules.
2. Identify the existing pattern.
3. Reuse the same structure, naming, errors, logging, tests, and docs.
4. If no good pattern exists, propose one before implementation.
5. Record the pattern in this file.
6. Update all affected modules when a shared pattern changes.

---

## Common shared patterns

### API client pattern

Expected structure:

```text
adapters/<provider>_client.py
```

Should include:

- typed request function
- typed response model or parser
- explicit timeout
- retry strategy if needed
- clear error type
- source URL or endpoint recorded if data is fetched
- tests or mock tests

Related docs:

- docs/DATA_SOURCES.md
- docs/SECRETS.md if credentials are required

---

### Data fetcher pattern

Expected structure:

```text
adapters/<source>_fetcher.py
core/<feature>_service.py
data/raw/
data/processed/
```

Should include:

- source URL or endpoint
- request parameters
- raw backup path
- processed output path
- validation rules
- source registry update
- tests

Related docs:

- docs/DATA_SOURCES.md
- data/source_registry.jsonl

---

### Service pattern

Expected structure:

```text
core/<feature>_service.py
core/<feature>_rules.py
core/models.py or core/<feature>_models.py
```

Should include:

- orchestration in service
- pure rules in rules module
- typed models
- explicit errors
- logging at workflow boundaries
- tests

Related docs:

- docs/FUNCTIONS.md
- docs/FEATURE_MAP.md

---

### UI text pattern

Expected structure:

```text
ui/
i18n/
locales/
constants/
```

Should include:

- user-facing strings separated from business logic
- Chinese UI text only in UI or i18n locations
- stable keys for tests if needed
- no business decisions inside UI text files

Related docs:

- docs/FEATURE_MAP.md

---

### Error handling pattern

Expected structure:

```text
errors.py
```

Should include:

- base project error
- domain-specific errors
- no silent failure
- safe secret masking
- clear log messages

Related docs:

- docs/DEBUGGING.md

---

## Project-specific patterns

### Canonical learning repository pattern

Applies to:
- Textbooks and sections, exam analysis, mistakes and reviews, lesson sessions, stage progress, turns, and mastery reports.

Structure:
- `src/app/db/connection.py` owns connection settings, schema initialization, and rollback-safe transactions.
- `src/app/repositories/learning_repository.py` owns canonical reads and writes.
- Services orchestrate adapters and repository operations; UI renderers consume repository read models only.

Rules:
- Use stable file hashes and semantic unique keys for idempotency.
- Represent lesson stages with the fixed canonical order `preview_guide`, `content_explanation`, `textbook_exercise`, `ai_exercise`, and `learning_report`.
- Treat a missing stage row as not started. Upsert real activity as `active`, allow only `active -> complete`, and never regress a completed stage.
- Apply ordering within each workspace: teaching is `preview_guide -> content_explanation`, assessment is `textbook_exercise -> ai_exercise`, and report is read-only. Assessment may start without teaching completion; existing completed rows stay monotonic.
- Complete preview only when all four validated preview-evidence keys are stored; other stages use validated tutor protocol metadata.
- Provider-unavailable responses never activate a stage or create a session/turn.
- Keep legacy session completion visible without synthesizing stage rows.
- Preserve unresolved OCR and model results with explicit statuses.
- Keep provider work concurrent and canonical writes transaction-safe.
- Never add production demo rows; tests use temporary SQLite files.

Tests:
- `tests/test_learning_repository.py`
- `tests/test_exam_pipeline.py`

### Bounded background job pattern

Applies to:
- Exam analysis and wrong-photo OCR.

Structure:
- `src/app/services/task_service.py` submits at most four workers.
- `stu_jobs` records queued, extracting, mapping, complete, partial, waiting-model, and failed states.
- Startup recovers interrupted queued/extracting/mapping jobs.

Failure behavior:
- Provider quota, rate, or network errors retain OCR data and expose a safe retry status.
- Jobs never clear source uploads or prior canonical rows.

### Pattern: TBD

Applies to:
- TBD.

Structure:
- TBD.

Naming:
- TBD.

Errors:
- TBD.

Logging:
- TBD.

Tests:
- TBD.

Documentation:
- TBD.

Notes:
- TBD.

---

### Incremental data pipeline pattern

Expected structure:

```text
adapters/<source>_fetcher.py
core/<feature>_service.py
data/raw/
data/processed/
data/cache/
data/state/
```

Should include:

- source URL or endpoint
- request parameters
- incremental key
- checkpoint, cursor, watermark, timestamp, page token, version, or hash
- raw backup path
- processed output path
- cache path
- state path
- duplicate detection
- merge strategy
- validation rules
- source registry update
- cache cleanup policy
- tests

Related docs:

- docs/DATA_SOURCES.md
- docs/DATA_PIPELINE.md
- docs/CACHE_POLICY.md
- data/source_registry.jsonl

---

### STU domain service pattern

Applies to:
- Exam weighting
- Subject strategy
- Lesson planning
- Lesson runtime planning
- Assessment blueprint generation
- Mistake-book review planning
- Socratic policy
- Philosophy/psychology story selection

Structure:
- `src/app/core/<feature>.py`
- shared immutable or simple dataclass models in `src/app/core/models.py`
- tests in `tests/test_<feature>.py`

Naming:
- Use action-oriented functions for pure calculations.
- Use small service classes only when state is required.

Errors:
- Raise `ValidationError` for invalid user/source inputs.
- Do not silently ignore missing source provenance.

Logging:
- Pure core modules do not log by default.
- Adapters and repositories should log workflow boundaries later.

Tests:
- Every business rule should have a deterministic unit test.
- Tests must not call live LLM, STT, TTS, or RAG providers.

Documentation:
- Update `docs/FEATURE_MAP.md` when a domain feature changes.
- Update `docs/FUNCTIONS.md` for key public functions.

Notes:
- Core modules must not import provider adapters, UI, environment variables, or database clients.
- Lesson runtime planning must keep model context scoped to one selected lesson source and expose page targets for UI sync instead of letting UI infer business rules.

---

### STU textbook split adapter pattern

Applies to:
- Embedded PDF outline splitting
- Extractable printed textbook table-of-contents splitting
- Future manual TOC and OCR fallbacks

Structure:
- `src/app/adapters/textbook_splitter.py` owns PDF inspection, validated boundary selection, lesson file writes, and manifest serialization.
- Subject-specific TOC parsing remains behind one shared resolver and one `TextbookManifest` contract.
- UI reads manifests and never parses PDF pages directly.

Validation:
- Prefer the more detailed source only when it yields at least two valid lesson entries.
- Printed logical page numbers require repeated title matches that agree on one unambiguous physical-page offset.
- Lesson starts must be unique, monotonic, after the TOC, and within the source PDF.
- Weak evidence returns `needs_manual_toc`; it must not fabricate titles or page ranges.

Determinism:
- Stable lesson IDs follow resolved lesson order.
- The same input and parser version must produce the same titles, ranges, and lesson PDF bytes.
- Independent source files may be parsed in bounded parallel; each upload writes only its own output directory.

Fallbacks:
- Prefer validated printed TOC entries when they are at least as detailed as cleaned outline entries.
- Otherwise use cleaned outline entries.
- Otherwise preserve the source as one `needs_review` full-book lesson and mark `split_method=full_book_fallback`.
- OCR and manual TOC support are later adapters and must preserve the same manifest contract.

Tests:
- Keep pure parser tests for each supported subject layout.
- Keep offset-consensus tests with misleading early title matches.
- Use real textbooks as local diagnostics without making large copyrighted files mandatory test fixtures.

---

### STU provider adapter pattern

Applies to:
- Textbook RAG
- LLM generation
- STT
- TTS
- Avatar or voice-session providers

Structure:
- `src/app/adapters/<provider>_<capability>.py`
- future interface models in `src/app/core/` or `src/app/adapters/contracts.py`
- provider status persisted in the canonical database

Naming:
- Adapter names include provider and capability, for example `cartesia_tts.py` or `textbook_rag.py`.

Errors:
- Mask secrets in exceptions and logs.
- Convert provider failures into explicit status values such as `auth_failed`, `quota_limited`, `cooldown`, or `unavailable`.

Logging:
- Log provider, request kind, timing, retry count, cooldown decisions, and source IDs.
- Never log raw secrets, full cookies, or sensitive student data.

Tests:
- Use fixtures and fakes for provider responses.
- Include auth/quota/rate-limit failure cases.

Documentation:
- Update `docs/SECRETS.md` for provider credentials.
- Update `docs/DATA_SOURCES.md` when an adapter fetches or stores source-backed data.

Notes:
- UI must not import provider adapters directly.

---

### STU navigation and feature-icon pattern

Applies to:
- primary workspace navigation
- teaching secondary navigation
- dashboard and tablet entry points

Structure:
- Keep the primary order stable: teaching, mistake book, exam analysis, settings.
- Render global workspace links only on the dashboard. Inside a workspace, render only its current context, deterministic parent link, secondary routes, and settings; do not merely hide unrelated links with CSS.
- Use one teaching secondary index: teaching home, textbooks, courses, class, assessment, reports.
- Use local Phosphor Duotone paths for large feature illustrations and existing Lucide paths for small utility actions.
- Keep every icon paired with a visible text label; size primary illustrations at roughly `88-96px`, secondary illustrations at `56-64px`, and navigation icons at `20-24px`.
- Keep the four-item tablet dock on the dashboard only. Landscape tablets retain a compact left sidebar and two-column classroom; portrait tablets transform the sidebar into a top context bar and stack the classroom. Phone widths show a device requirement and do not expose a shrunken workspace.
- Use a label-backed file input for textbook drag-and-drop so click and keyboard selection remain available; dropping selects one file and never bypasses confirmation.
- Render books as independent native disclosures. Open the most recently studied book by default without forcing other books closed.
- Keep one five-stage read model, but present it as class `2`, assessment `2`, and report `1`. Course and report cards show all three groups; each conversational workspace renders only its own group.
- Size lesson-viewer stages from the image's natural dimensions and available layout bounds. The stage and rendered image must share the same width and height; recompute through one scheduled resize path. In-page overlays are absolutely positioned and must not be added to or subtracted from viewer height.
- Store automatic speech under `stu.autoRead` with a default of `true`; settings owns the switch, while classroom and assessment own manual replay only.
- For Chinese or English preview reading, require one server-validated verbatim task from the current lesson page. Treat browser or provider transcription as content matching only, keep raw audio in request memory, and store only the transcript and reproducible match metadata.

Tests:
- Assert stable route order, module-scoped DOM output, deterministic parent links, speech-setting ownership, and durable viewer sizing hooks in `tests/test_web_entry.py`.

---

### Local secret-setting pattern

Applies to:
- browser-submitted local development credentials

Structure:
- Render an empty password field and only a configured/unconfigured status.
- Require same-origin POST requests and a strict request-size limit.
- Validate the secret before writing and reject empty, multiline, or oversized values.
- Update only the named key while preserving unrelated `.env.local` lines.
- Write an adjacent temporary file and use atomic replacement.
- Keep operating-system environment variables higher priority than local files.

Tests:
- Use temporary directories and placeholder values only.
- Verify preservation, duplicate-key collapse, invalid-input rejection, and that `AppConfig` never owns plaintext secrets.

---

### STU LLM turn adapter pattern

Applies to:
- OpenAI text tutor turns
- future text-capable LLM providers

Structure:
- `src/app/core/tutor_turn.py` for pure prompt construction, fallback text, and guardrail repair
- `src/app/adapters/<provider>_llm.py` for provider HTTP/API calls
- `src/app/services/tutor_service.py` for selecting lesson context, calling adapters, and returning safe UI responses
- `src/app/web.py` for HTTP endpoint routing
- `src/app/ui/home_page.py` for UI controls only

Naming:
- Provider adapters include the provider and capability, for example `openai_llm.py`.
- Service responses use explicit `provider`, `model`, `status`, and `fallback_used` fields.

Errors:
- Provider adapters raise `ProviderError` with safe status values.
- Services convert provider failures into explicit conversation-unavailable responses with zero canonical learning writes.

Logging:
- Do not log prompts, raw student responses, PDF excerpts, or API keys in this first slice.
- Future production logging should record provider status and timing without sensitive payloads.

Tests:
- Adapter tests mock network calls.
- Core tests verify context-scope and direct-answer guardrails.
- UI tests assert stable DOM markers and do not call live providers.

Documentation:
- Update `docs/SECRETS.md` when adding provider credentials.
- Update `docs/DATA_SOURCES.md` and `docs/DATA_PIPELINE.md` when provider payload persistence or session storage is added.

Notes:
- The current implementation sends bounded page-marked selected-lesson text, visible-page priority, active mode metadata, and at most 16 recent conversation turns.
- Realtime voice must use backend-issued ephemeral credentials rather than a frontend API key.

### Grade-adaptive subject prompt profile pattern

- Keep shared profile composition in `src/app/i18n/subject_prompt_profiles.py`.
- Compose one discipline rule, one school-stage rule, one current-stage rule, and one general-mode rule when applicable.
- Never load a full multi-stage subject prompt into a single turn.
- Prompt metadata comes from the canonical textbook metadata repository, not the browser.
- New subject profiles require prompt-isolation tests and a traceable research source record.

---

### Shared learning-workspace pattern

Applies to:
- main classroom
- after-class assessment

Structure:
- One `_render_learning_workspace(...)` renderer owns the common two-pane layout.
- Mode-specific copy, allowed stages, and tutor rules are selected by `workspace_mode`: teaching owns preview and explanation, while assessment owns textbook and extension practice.
- Resolve prerequisites within `workspace_mode`; never redirect an assessment request into preview merely because teaching is incomplete.
- The left pane renders one PNG page with fixed previous/next controls in a translucent bottom overlay.
- The right pane owns a scrollable conversation thread and fixed composer.
- The browser sends recent structured history; provider adapters remain server-side only.
- Model page changes are validated against the selected lesson page count before the image changes.

Do not:
- Reintroduce an iframe or vertically scrolling PDF into this workspace.
- Create separate classroom and assessment DOM protocols.
- Put the mistake book back into the required lesson workflow.

---

### Text-provider factory pattern

- Provider adapters expose the existing `generate_text(...)` and `generate_structured_with_image(...)` contract and raise `ProviderError` with stable statuses.
- Services obtain text clients only through `src/app/services/llm_provider.py`; they do not branch on provider-specific HTTP details.
- Connection checks use model metadata endpoints, never generation endpoints, and return safe status codes without provider error bodies or secrets.
- Precise audio transcription is a separate capability and remains explicitly bound to the OpenAI audio adapter.

### Editable prompt plus immutable protocol pattern

- Store only subject teaching strategy in `data/local_prompts/<allowlisted-subject>.md` using atomic replacement.
- Load invalid or unavailable local files as `needs_review` and use the built-in strategy without deleting user content.
- Compose editable strategy, detected school stage, and exactly one active stage before appending server-owned truth, evidence, safety, and machine-marker rules.
- Reject path traversal, unknown subjects, blank/NUL/oversized content, and reserved machine-marker syntax at the save boundary.
