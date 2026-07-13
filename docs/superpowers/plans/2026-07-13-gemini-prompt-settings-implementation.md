# Gemini Provider and Local Subject Prompt Settings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` to execute this plan task by task. This workspace does not have a valid Git repository, so use patch checkpoints instead of commits.

**Goal:** Add secure OpenAI/Gemini provider selection and diagnostics, allow local editing of ten subject teaching prompts, and preserve non-editable teaching, safety, and machine-protocol rules.

**Architecture:** Keep secrets and selected provider/model in `.env.local`, expose them through `AppConfig`, normalize OpenAI and Gemini behind one provider factory, and let classroom and textbook analysis consume that factory. Store only editable subject strategy text under `data/local_prompts/`; compose it at runtime with server-owned school-stage, current-stage, evidence, safety, and protocol rules. Keep precise reading transcription on the existing OpenAI audio path.

**Tech Stack:** Python 3.11+, standard-library `urllib`, atomic local file replacement, server-rendered HTML/CSS/JavaScript, pytest.

## Global constraints

- Never place a real API key in source, tests, documentation, logs, command arguments, screenshots, or error messages.
- Preserve environment-variable precedence over `.env.local`.
- Do not modify Android, Gradle, Kotlin, Java, small-screen restrictions, the database schema, existing learning data, OCR, exam analysis behavior, or the OpenAI-only precise-reading path.
- Do not allow subject prompt files to alter stage order, textbook scope, API availability, completion markers, anti-fabrication rules, or reading safety rules.
- Keep the existing `run_stu.bat` launch path.
- Use only additive or atomic updates; do not clear existing local data.

## Task 1: Extend local configuration safely

**Files:**

- Modify: `src/app/config.py`
- Modify: `tests/test_config.py`

**Step 1: Write failing configuration tests**

Add tests covering:

- `GOOGLE_AI_API_KEY` configured status without retaining plaintext in `AppConfig`.
- Runtime key precedence: `GOOGLE_AI_API_KEY`, then compatibility aliases `GOOGLE_API_KEY` and `GEMINI_API_KEY`, before `.env.local`.
- Atomic multi-setting update preserving unrelated lines.
- Provider/model validation and provider-specific model defaults.
- Existing `save_local_openai_api_key` compatibility.

Expected public interfaces:

```python
def get_google_ai_api_key(base_dir: Path | None = None) -> str: ...

def save_local_llm_settings(
    *,
    provider: str,
    model: str,
    openai_api_key: str | None = None,
    google_ai_api_key: str | None = None,
    base_dir: Path | None = None,
) -> Path: ...
```

`AppConfig` adds only safe metadata such as `google_ai_api_key_configured`; it must not hold secret values.

**Step 2: Run the targeted tests and confirm failure**

```powershell
python -m pytest -q tests/test_config.py
```

**Step 3: Implement validation and atomic persistence**

- Add provider constants (`openai`, `gemini`, `none`) and curated model choices.
- Default Gemini model to `gemini-3.5-flash`.
- Preserve unknown `.env.local` lines while atomically replacing only owned settings.
- Reject blank, multiline, NUL-containing, oversized, or unsupported provider/model values.
- Keep OS environment variables authoritative at runtime.

**Step 4: Run the targeted tests**

```powershell
python -m pytest -q tests/test_config.py
```

**Step 5: Record a patch checkpoint**

No commit is created because the workspace lacks a valid Git repository.

## Task 2: Add a native Gemini adapter and shared provider factory

**Files:**

- Add: `src/app/adapters/gemini_llm.py`
- Add: `src/app/services/llm_provider.py`
- Add: `tests/test_gemini_llm.py`
- Add: `tests/test_llm_provider.py`
- Modify only if required for a shared response type: `src/app/adapters/openai_llm.py`

**Step 1: Write failing adapter tests**

Use fake HTTP openers to verify:

- Gemini `generateContent` request shape, system instruction, text, optional inline image, model path, and `x-goog-api-key` header.
- Text extraction and empty/malformed response handling.
- No key appears in exception messages.
- Connection diagnostics call model metadata instead of text generation.
- HTTP status mapping for missing key, authentication, quota/rate limit, unavailable region, unavailable model, timeout, and generic service failure.

Expected normalized interfaces:

```python
@dataclass(frozen=True)
class LLMTextResponse:
    text: str
    request_id: str | None = None

class GeminiGenerativeClient:
    def generate_text(self, *, system_prompt: str, user_prompt: str) -> LLMTextResponse: ...
    def generate_structured_with_image(
        self, *, system_prompt: str, user_prompt: str,
        image_bytes: bytes, image_mime_type: str
    ) -> LLMTextResponse: ...

@dataclass(frozen=True)
class ProviderConnectionStatus:
    ok: bool
    code: str
    message: str

def build_text_client(config: AppConfig): ...
def check_provider_connection(config: AppConfig) -> ProviderConnectionStatus: ...
```

**Step 2: Run and confirm failure**

```powershell
python -m pytest -q tests/test_gemini_llm.py tests/test_llm_provider.py
```

**Step 3: Implement the adapter and factory**

- Use official Gemini REST endpoints and the Python standard library.
- Treat the model as a validated path segment.
- Redact key-bearing URLs/headers from all surfaced errors.
- Keep OpenAI behavior backward-compatible.
- Return stable internal status codes and safe Chinese UI messages.

**Step 4: Run targeted tests**

```powershell
python -m pytest -q tests/test_gemini_llm.py tests/test_llm_provider.py tests/test_openai_llm.py
```

## Task 3: Integrate the selected provider into classroom and textbook intelligence

**Files:**

- Modify: `src/app/services/tutor_service.py`
- Modify: `src/app/services/textbook_service.py`
- Modify: `tests/test_tutor_service.py`
- Modify: `tests/test_textbook_service.py`
- Inspect but do not modify unless a regression requires it: `src/app/services/reading_service.py`

**Step 1: Write failing service tests**

Add tests proving:

- Tutor requests use Gemini when selected and OpenAI when selected.
- Provider failures create no session, message, preview-evidence, or progress writes.
- Textbook metadata and TOC resolution use the selected provider.
- `waiting_model` behavior remains truthful when the selected provider is unavailable.
- Precise reading remains wired to OpenAI even when Gemini is selected for text tasks.

**Step 2: Run and confirm failure**

```powershell
python -m pytest -q tests/test_tutor_service.py tests/test_textbook_service.py
```

**Step 3: Replace hard-coded OpenAI text client construction**

- Inject or call the shared provider factory at the existing service boundary.
- Preserve existing fake-client injection patterns.
- Normalize provider errors before any repository mutation.
- Do not route audio transcription through Gemini.

**Step 4: Run targeted tests**

```powershell
python -m pytest -q tests/test_tutor_service.py tests/test_textbook_service.py tests/test_reading_service.py
```

## Task 4: Add safe local subject prompt overrides

**Files:**

- Add: `src/app/services/prompt_settings.py`
- Add: `tests/test_prompt_settings.py`
- Modify: `src/app/i18n/subject_prompt_profiles.py`
- Modify: `tests/test_tutor_turn.py`

**Step 1: Write failing prompt storage and composition tests**

Cover the exact allowlist:

```python
SUBJECT_PROMPT_KEYS = (
    "chinese", "math", "english", "history", "geography",
    "politics", "physics", "chemistry", "biology", "other",
)
```

Verify:

- UTF-8 atomic save under `data/local_prompts/<subject>.md`.
- Path traversal, unknown subject, blank, NUL, oversized text, and reserved machine marker syntax are rejected.
- Missing or invalid override falls back to the built-in subject strategy with a safe status.
- Every subject prompt includes first-principles explanation and plain-language requirements.
- Current-development supplementation requires verifiable evidence and the labels `教材原述`, `当前进展`, and `趋势判断`; otherwise it says the point needs verification.
- Editable overrides cannot remove stage isolation, textbook-only scope, API truthfulness, completion-marker validation, anti-fabrication, or reading safety rules.
- Preview prompts do not leak full explanation-stage behavior.

Expected interfaces:

```python
@dataclass(frozen=True)
class SubjectPromptDocument:
    subject: str
    text: str
    source: str
    status: str

def load_subject_prompt(subject: str, *, built_in: str, base_dir: Path | None = None) -> SubjectPromptDocument: ...
def save_subject_prompt(subject: str, text: str, *, base_dir: Path | None = None) -> Path: ...
```

**Step 2: Run and confirm failure**

```powershell
python -m pytest -q tests/test_prompt_settings.py tests/test_tutor_turn.py
```

**Step 3: Implement storage and immutable runtime composition**

Prompt order:

1. Editable subject teaching strategy.
2. Detected school-stage adjustment.
3. Active learning-stage responsibilities.
4. Immutable first-principles/current-development evidence policy.
5. Immutable textbook scope, API, completion, anti-fabrication, reading, and machine-marker protocol.

Keep server-owned rules in code; never persist them into editable files as the authoritative copy.

**Step 4: Run targeted tests**

```powershell
python -m pytest -q tests/test_prompt_settings.py tests/test_tutor_turn.py
```

## Task 5: Build settings routes and UI

**Files:**

- Modify: `src/app/web.py`
- Modify: `src/app/ui/home_page.py`
- Modify: `tests/test_web_entry.py`

**Step 1: Write failing route and HTML tests**

Verify:

- Provider selector includes OpenAI and Google Gemini.
- Gemini password input is never prefilled and rendered HTML contains no key.
- Model dropdown defaults to `gemini-3.5-flash` for Gemini.
- Save route rejects invalid same-origin requests, provider/model combinations, malformed keys, and oversized bodies.
- Connection-check route does not write learning data and returns stable messages for free-tier/quota, auth, rate, region, model, timeout, and generic unavailability.
- Prompt editor lists the ten allowed subjects, loads only safe strategy text, saves atomically, and rejects reserved protocol text.
- UI explains that classroom and textbook recognition use the selected provider while precise reading remains OpenAI-only.
- Existing OpenAI key save route remains compatible.
- Mobile/small-screen behavior remains unchanged.

**Step 2: Run and confirm failure**

```powershell
python -m pytest -q tests/test_web_entry.py
```

**Step 3: Implement routes and settings UI**

Add or preserve these POST endpoints:

```text
POST /api/settings/provider
POST /api/settings/check-connection
POST /api/settings/subject-prompt
POST /api/settings/openai-key   # compatibility
```

Use redirect status messages without reflecting secret/provider error details. The connection check must call model metadata only and must not send textbook or student content.

**Step 4: Run targeted tests**

```powershell
python -m pytest -q tests/test_web_entry.py tests/test_config.py tests/test_prompt_settings.py
```

## Task 6: Save and diagnose the user-provided Gemini key safely

**Files:**

- Local runtime only: `.env.local` (secret file; never display or include in documentation)

**Step 1: Attempt secure local capture**

- Read the key from a non-echoing local source such as the current clipboard or the settings password field.
- Validate only its shape and length before saving.
- Pass it through standard input or an in-process call; never put it in a command argument.
- If the non-echoing source no longer contains the key, do not reconstruct it from chat or paste it into a command. Leave the UI ready and tell the user to enter it there.

**Step 2: Atomically save selected settings**

Persist:

```text
STU_LLM_PROVIDER=gemini
STU_LLM_MODEL=gemini-3.5-flash
GOOGLE_AI_API_KEY=<local secret>
```

Preserve all unrelated `.env.local` lines.

**Step 3: Run one model-metadata connection check**

- Do not send student or textbook content.
- Record only the safe status code and masked configured state.
- Do not retry broadly on auth, quota, rate, region, or model errors.

**Step 4: Security handoff**

Because the key appeared in chat, recommend rotating it in Google AI Studio after local configuration is confirmed.

## Task 7: Update linked project memory and verification

**Files:**

- Modify: `README.md`
- Modify: `docs/CODEX_STATE.md`
- Modify: `docs/FEATURE_MAP.md`
- Modify: `docs/MODULE_PATTERNS.md`
- Modify: `docs/FUNCTIONS.md`
- Modify: `docs/TECH_RESEARCH.md`
- Modify: `docs/SECRETS.md`

**Step 1: Update documentation in English**

Document:

- Provider factory and service scope.
- Gemini REST/API-key/model diagnostics and official source URLs/access date.
- Local prompt storage and immutable composition boundary.
- OpenAI-only precise-reading limitation.
- Safe secret precedence and rotation guidance.
- No database or Android changes.

**Step 2: Run targeted tests**

```powershell
python -m pytest -q tests/test_config.py tests/test_gemini_llm.py tests/test_llm_provider.py tests/test_prompt_settings.py tests/test_tutor_turn.py tests/test_tutor_service.py tests/test_textbook_service.py tests/test_web_entry.py
```

**Step 3: Run the full suite and compilation**

```powershell
python -m pytest -q
python -m compileall src tests
```

**Step 4: Launch smoke test**

Use `run_stu.bat`, then verify settings, connection status, classroom, textbook recognition, and prompt editing at desktop/tablet widths. Confirm the existing small-screen notice is unchanged.

**Step 5: Inspect final scope**

- List changed files and confirm there are no out-of-plan edits.
- Confirm no real secret appears in tracked/project text, test output, or logs.
- Record remaining risks: exposed key rotation, Gemini model availability by account/region, free-tier quota variability, and provider-response format drift.

## Rollback

- Reverse code/test/document patches file by file.
- Restore prior provider/model values in `.env.local` through the same atomic settings writer.
- Leave local prompt files in place or stop reading them; do not delete user prompt content without explicit permission.
- No database rollback is required because this feature does not change the schema or learning data.
