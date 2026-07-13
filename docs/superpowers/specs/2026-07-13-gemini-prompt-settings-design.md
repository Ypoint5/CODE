# Gemini Provider and Local Subject Prompt Settings Design

Date: 2026-07-13

## Objective

Extend the existing PC/tablet Python web application with:

- an OpenAI/Google Gemini provider selector;
- secure local Gemini key storage;
- a provider-specific model selector with `gemini-3.5-flash` as the Gemini default;
- a connection check that does not send textbook or student data;
- Gemini support for classroom text turns and textbook metadata/TOC recognition;
- locally editable teaching-strategy prompts for nine named subjects and general courses;
- immutable shared rules for first-principles explanation, plain language, current-information truth boundaries, stage sequencing, machine markers, and reading safety.

Precise student-reading transcription remains OpenAI-only in this scope.

## Architectural Choice

Use native provider adapters behind one local provider factory. Do not emulate Gemini through an OpenAI-compatible endpoint and do not add the Google SDK dependency. Both providers can be implemented through the Python standard-library HTTPS boundary already used by the project.

This preserves provider-specific request formats, response parsing, model checks, and safe error classification while keeping services independent from credentials.

## Provider Configuration

The settings page will expose:

- provider: `openai` or `google_gemini`;
- model: a provider-specific curated dropdown;
- OpenAI key status and replacement field;
- Gemini key status and replacement field;
- a `Check connection` action;
- static explanations for free-tier limits, authentication failures, rate limits, model access, regional availability, and billing requirements.

Gemini defaults to `gemini-3.5-flash`. The dropdown is local and curated so a GET page render never calls an external provider. A connection check verifies the selected model explicitly.

Local settings are stored atomically in the Git-ignored `.env.local` file:

- `STU_LLM_PROVIDER`
- `STU_LLM_MODEL`
- `OPENAI_API_KEY`
- `GOOGLE_AI_API_KEY`

The process environment remains authoritative over local files. The Gemini runtime may also read official environment aliases `GOOGLE_API_KEY` and `GEMINI_API_KEY`, but the settings page writes only the project-owned `GOOGLE_AI_API_KEY` field. Plaintext keys never enter `AppConfig`, HTML, logs, tests, documentation, database rows, or error messages.

The key supplied in chat is already exposed and should be rotated after local configuration. The implementation may save it only because the user explicitly requested that action; it must never be repeated in output.

## Provider Adapter Boundary

Introduce a small shared provider protocol with operations equivalent to:

- generate text from system instructions and bounded lesson input;
- generate structured output with an optional image;
- check authentication and selected-model availability.

The existing OpenAI adapter implements the protocol without changing its external behavior. A native Gemini adapter calls the Gemini API and converts provider-specific responses into the existing local response shape.

The provider factory selects an adapter from server-owned configuration. Classroom tutoring and textbook metadata/TOC reconciliation use the selected provider. Provider failures retain the existing zero-learning-write behavior.

Precise reading transcription bypasses the text provider factory and continues to call the existing OpenAI audio transcription method. Settings must state this explicitly.

## Connection Check

Add a same-origin, size-limited POST endpoint. It reads the stored key for the selected provider and checks model metadata or availability without submitting student messages, textbook excerpts, images, or audio.

The response exposes only stable local statuses:

- `connected`
- `missing_api_key`
- `auth_failed`
- `quota_limited`
- `rate_limited`
- `region_unavailable`
- `model_unavailable`
- `timeout`
- `unavailable`

Raw provider messages and credentials are never returned. The connection check performs no canonical learning-data writes.

## Editable Subject Prompts

The editable subjects are:

- Chinese
- mathematics
- English
- history
- geography
- politics
- physics
- chemistry
- biology
- general courses

Each subject is selected from a fixed server-side allowlist and is saved as one UTF-8 Markdown file:

```text
data/local_prompts/chinese.md
data/local_prompts/math.md
data/local_prompts/english.md
data/local_prompts/history.md
data/local_prompts/geography.md
data/local_prompts/politics.md
data/local_prompts/physics.md
data/local_prompts/chemistry.md
data/local_prompts/biology.md
data/local_prompts/other.md
```

The settings page shows a subject dropdown, an editable text area, the active source (`built-in` or `local file`), and a save button. If no local file exists, the text area begins with the built-in subject strategy. Saving creates or atomically replaces only the selected allowlisted file.

Blank content, NUL bytes, oversized content, unknown subject IDs, path separators, and reserved machine-marker syntax are rejected. There is no implicit delete or reset operation in this slice.

## Prompt Composition and Immutable Rules

The subject file controls the subject teaching strategy only. Runtime prompt composition remains:

1. editable subject strategy;
2. detected school-stage rule;
3. active stage rule;
4. immutable shared teaching-quality and truth rules;
5. immutable machine protocol and safety rules.

The shared teaching-quality rule applies to every subject and general course:

- explain from first principles by identifying the smallest relevant concepts, assumptions, causal relationships, and derivation path;
- use plain, age-appropriate language, concrete examples, and short steps;
- distinguish `Textbook statement`, `Current development`, and `Trend assessment` when an update is pedagogically relevant;
- supplement outdated material only when recent information is explicitly supported by reliable, identifiable evidence available to the turn;
- include the evidence date or as-of date when available;
- label trend statements as interpretations rather than facts;
- when reliable current evidence is absent, state that the update needs verification and do not invent a status, date, source, or trend.

The user cannot replace or remove:

- selected-lesson context bounds;
- teaching and assessment stage order;
- preview-evidence rules;
- completion and page markers;
- provider-availability behavior;
- no-fabrication requirements;
- reading-task validation and content-matching limitations.

## Data and Request Flow

### Save provider settings

1. Browser submits a same-origin form.
2. Server validates provider, model, key length, and single-line key content.
3. Server atomically updates only the approved `.env.local` keys.
4. Browser redirects to settings and displays masked configuration status only.

### Save a subject prompt

1. Browser submits subject ID and UTF-8 prompt text.
2. Server maps the subject ID to a fixed filename.
3. Server validates size, content, and reserved syntax.
4. Server writes an adjacent temporary file and atomically replaces the selected local prompt.
5. Future tutor turns load the local subject strategy; no service restart is required.

### Tutor or textbook model call

1. Server loads provider, model, and configured-key status.
2. Provider factory creates the selected adapter using a secret retrieved outside `AppConfig`.
3. Existing services supply bounded inputs.
4. Adapter returns the normalized response or a safe provider status.
5. Existing persistence rules run only after a successful provider response.

## Error Handling

- Invalid settings or prompt input returns a local validation error without partial writes.
- Atomic file replacement preserves the previous valid file on failure.
- Provider auth, quota, rate, region, model, timeout, and network failures map to stable statuses.
- Provider failure never creates a tutor session, conversation turn, preview evidence, stage progress, or fabricated textbook classification.
- A malformed local prompt file falls back to the built-in subject strategy and exposes a local `needs_review` status on settings; it does not break classroom startup.

## Test Design

Add tests for:

- provider/model allowlists and defaults;
- local key status without plaintext retention in `AppConfig`;
- atomic preservation of unrelated `.env.local` lines;
- Gemini text and structured response parsing;
- Gemini auth, quota, rate, region, model, timeout, and invalid-response mapping;
- connection checks with zero learning-data writes;
- provider factory selection for classroom and textbook recognition;
- OpenAI-only precise transcription after Gemini is selected;
- one-file-per-subject prompt save/load and atomic replacement;
- path traversal, unknown subject, blank, oversized, NUL, and reserved-marker rejection;
- every subject receiving the shared first-principles, plain-language, and current-information truth rules;
- local subject strategy replacement without removing stage or machine-protocol rules;
- settings forms never returning either stored key.

Run targeted provider/config/prompt/service/web tests, then the full test suite, compileall, `run_stu.bat` one-shot startup, and PC/tablet browser checks.

## Documentation and Boundaries

Update README, project state, feature map, module patterns, functions, technical research, secrets, and relevant data/configuration documentation.

Do not modify Android projects, database schema, existing textbook/student/exam data, precise-reading storage, OCR internals, or mobile behavior.

The project has an empty `.git` directory but no valid Git repository, so no design commit can be created. File-level patches and the migration-free local configuration design provide rollback boundaries.
