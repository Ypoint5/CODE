# STU

STU is the foundation for an exam-aware one-on-one Socratic tutoring system for K-12 textbook learning and Chinese entrance-exam preparation.

The project is planned around these capabilities:

- textbook knowledge base with source citations
- recent-exam weighted knowledge-point analysis
- subject-specific teaching strategy
- Socratic one-on-one tutoring that avoids direct answers
- pre-class checks, lesson planning, post-class assessment, and mistake-book review
- TTS-ready voice classroom boundary
- simple geometry/line diagrams for visual reasoning
- one philosophy or psychology mini-story after each lesson

## Current Slice

This implementation is local-first. It uses one canonical SQLite database for three workspaces: exam weight analysis, persistent mistake review, and lesson-scoped AI tutoring. RAG indexing, pronunciation scoring, and Realtime voice sessions remain later modules; optional short-audio transcription is implemented only as content matching.

## Run

Windows one-click launcher:

```bat
run_stu.bat
```

Or run from a terminal:

```bash
python -m pip install -e .
python -m app.web
```

The local page opens at:

```text
http://127.0.0.1:8765
```

Keep the launcher window open while using the page. Close that window or press `Ctrl+C` in it to stop the local server.

The page currently supports:

- a responsive three-module index with a desktop left sidebar; landscape tablets use a compact sidebar, portrait tablets use a context bar, and phone-sized screens show a clear tablet-or-computer requirement instead of a shrunken classroom
- an intelligent-learning workflow for textbook upload, course directory, classroom, assessment, and observed-data mastery reports
- an exam-paper workspace with local text/OCR extraction, background jobs, structured chapter matching, retry states, score-only recency weighting, and evidence drill-down
- local textbook upload with subject detection from filename and readable text
- a keyboard-accessible drag-and-drop textbook selector with explicit confirmation before the existing multipart upload
- independently expandable textbook accordions with the most recently studied book open by default
- observed five-stage lesson progress grouped as class (preview guide and content explanation), assessment (textbook and extension practice), and report (learning summary)
- PDF textbook splitting by validated bookmarks or extractable printed tables of contents, followed by page-conservation checks for gaps, duplicates, output page counts, and uncovered teaching pages
- course directory links and separate classroom/assessment/report pages locked to the selected lesson PDF; legacy preview URLs redirect into the classroom preview stage
- a single-page textbook viewer whose stage matches the scaled page exactly and uses the available classroom height, with translucent bottom-overlay page controls and model-directed page navigation
- a ChatGPT-style teacher/student thread where the teacher starts, asks one question per turn, and is read aloud with browser speech synthesis
- grade-adaptive, stage-isolated prompt profiles for Chinese, mathematics, English, history, geography, politics, physics, chemistry, biology, and general courses
- multi-evidence textbook metadata detection for subject, grade, school stage, publisher, edition, volume, and general-course teaching mode, with strict model review only for uncertain local results
- module-local stage access: preview evidence must be complete before explanation, while assessment can start independently at textbook practice and keeps its own textbook-to-extension order
- persistent classroom sessions and assessment flow for textbook exercises followed by 3-5 deeper questions
- persistent mistake ingestion from assessment and photos, subject/time filters, deduplication, correction details, and 1/3/7/14/30-day review scheduling
- mistake-book navigation ordered as today's review, all mistakes, and photo entry; photo matching displays a token-cost notice without a consent checkbox
- exam-paper navigation ordered as paper library, focus map, and chapter weights; upload time is displayed while paper name and evidence-backed year are extracted automatically
- grade-adaptive Chinese and English preview reading tasks with browser transcription or explicit paid precise transcription, verbatim-PDF validation, and content matching only
- a settings page that switches OpenAI/Google Gemini text providers, stores replacement keys without echoing them, checks model connectivity without sending lesson content, edits local subject strategies, and saves the auto-read preference plus browser speech speed from `0.75x` to `1.25x`
- mastery reports that contain observed completion and practice data only, without prescriptive next-step cards
- an optional classroom LLM turn endpoint that sends bounded page-marked lesson text plus recent conversation history
- local wrong-question photo/PDF OCR with conservative textbook classification
- no production demo rows or fixed mastery scores

Uploaded files are staged under `data/uploads/`; canonical records are stored in `data/stu.sqlite3`. Both are ignored by Git.

## Test

```bash
python -m pytest -q
```

## Notes

- Runtime configuration is environment-driven. Start from `.env.example`.
- Real provider keys must stay in `.env.local`, `.env`, or a secret manager.
- The settings page atomically updates `STU_LLM_PROVIDER`, `STU_LLM_MODEL`, and only newly entered provider keys in `.env.local`; keys are never shown in the UI, and operating-system environment variables still take precedence.
- OpenAI and Gemini text generation share one provider boundary for classroom and uncertain textbook analysis. Gemini defaults to `gemini-3.5-flash`; precise reading transcription intentionally remains OpenAI-only.
- Editable subject strategies are stored under `data/local_prompts/`. Server-owned stage order, textbook scope, API truthfulness, completion markers, anti-fabrication rules, and reading safety cannot be overridden by those files.
- A configured key still requires active API billing/quota. When the provider is unavailable, classroom conversation is disabled and no session, turn, preview evidence, or stage progress is written.
- Uploaded textbooks, exam papers, student responses, and generated read models must be traceable through the canonical local database design before production use.
