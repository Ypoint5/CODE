# Secrets and Credentials

This file documents how secrets should be handled in this project.

Do not put real secrets in this file.

---

## Allowed secret storage

Local development:

```text
.env
.env.local
```

Production or shared environments:

```text
OS secret manager
cloud secret manager
CI/CD secret store
password manager
```

---

## Forbidden

Do not store real secrets in:

```text
source code
README files
AGENTS.md
docs/
tests/
logs/
Git history
example files
```

Do not print secrets in logs, exceptions, test output, or debug output.

---

## Environment variable placeholders

Add placeholder names to .env.example, but never real values.

Example:

```text
API_BASE_URL=https://api.example.com
API_KEY=replace_with_local_secret_only
ACCOUNT_USERNAME=replace_with_local_username_only
ACCOUNT_PASSWORD=replace_with_local_password_only
```

---

## Masking rule

When displaying secrets, show only a safe masked form.

Examples:

```text
API_KEY=sk-...abcd
PASSWORD=<hidden>
COOKIE=<hidden>
```

---

## If a secret is exposed

1. Stop using the exposed secret.
2. Rotate it in the provider console.
3. Remove it from files.
4. Remove it from Git history if committed.
5. Check logs and artifacts.
6. Update this file if secret handling rules changed.

---

## Secrets in data workflows

Do not store secrets in:

```text
data/raw/
data/processed/
data/cache/
data/state/
logs/
```

If raw responses may contain secrets, tokens, cookies, or account identifiers, mask or exclude them before backup when possible.

---

## STU provider settings

The following variables may be used by future provider adapters. Real values must only be stored in `.env`, `.env.local`, an OS secret manager, a cloud secret manager, CI secrets, or a password manager.

```text
STU_LLM_PROVIDER
STU_LLM_MODEL
STU_LLM_CONTEXT_CHAR_LIMIT
STU_STT_PROVIDER
STU_TTS_PROVIDER
STU_AVATAR_PROVIDER
OPENAI_API_KEY
OPENAI_BASE_URL
ANTHROPIC_API_KEY
GOOGLE_AI_API_KEY
DEEPGRAM_API_KEY
CARTESIA_API_KEY
MINIMAX_API_KEY
GROQ_API_KEY
```

Provider adapters must:

- read keys through configuration or environment variables
- mask keys in logs, UI, errors, tests, and screenshots
- record provider health without storing secrets
- treat auth, quota, paid-wall, rate-limit, and repeated 4xx failures as cooldown events
- avoid storing raw voice or student-response provider payloads unless a privacy policy and explicit retention rule exist

Current implementation status:

- OpenAI and Google Gemini text calls are implemented behind provider adapters selected by `src/app/services/llm_provider.py` for classroom and uncertain textbook analysis.
- Browser speech synthesis reads every teacher reply aloud when enabled; browser speech recognition supplies optional local voice input. Production STT/TTS and Realtime voice are not implemented yet.
- The settings page accepts optional replacement OpenAI or Gemini keys through a same-origin, size-limited POST, but it never fills, returns, logs, or embeds either key.
- The server atomically updates `STU_LLM_PROVIDER`, `STU_LLM_MODEL`, and only keys explicitly entered in the form. It preserves unrelated `.env.local` settings and collapses duplicate owned entries.
- Gemini runtime lookup accepts `GOOGLE_AI_API_KEY`, `GOOGLE_API_KEY`, or `GEMINI_API_KEY`; the settings writer uses only canonical `GOOGLE_AI_API_KEY`.
- Operating-system environment variables take precedence over `.env.local`; therefore saving a local replacement does not override a key already defined by the process environment.
- Connection diagnostics request model metadata without sending prompts or student/textbook data. Only stable configured/connection status is shown.
- Precise reading transcription remains OpenAI-only even when Gemini is selected for text tasks.
- Google keys exposed in chat, screenshots, or support channels must be rotated in Google AI Studio; local configuration does not undo prior exposure.
- `.env.example` contains placeholder names only.
- `.env.local` is the recommended local destination for real keys and must not be committed or printed.
