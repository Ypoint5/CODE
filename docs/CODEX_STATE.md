# Codex State

This file prevents long-context memory loss. Update it at the end of every task.

---

## Current goal

Maintain the implemented STU local application with page-safe textbook lessons, independent teaching/assessment sequencing, frequency-ordered mistake/exam workspaces, content-only student reading, safe OpenAI/Gemini text-provider selection, and locally editable subject strategies.

---

## Completed work

- Read project rules and required docs.
- Researched `education-tutor-agent`, EduRAG-like textbook RAG projects, AI Math Tutor, Chroma, FastAPI WebSockets, and LangGraph persistence.
- Decided to use `education-tutor-agent` roles as the conceptual spine while implementing local STU architecture under `src/app`.
- Added deterministic core modules for exam weighting, subject strategy, lesson planning, assessment blueprint, mistake book, Socratic policy, and post-lesson story selection.
- Added initial SQLite schema draft in `src/app/db/schema.sql`.
- Added the canonical `data/stu.sqlite3` repository layer, additive schema versioning, transactions, background jobs, and the fixed `local-student` record.
- Rebuilt the UI as three primary workspaces with real database-backed empty and populated states.
- Added local PyMuPDF/RapidOCR exam and wrong-photo extraction, validated model mapping, score-only recency weighting, evidence drill-down, retryable waiting states, and no inferred scores.
- Added persistent mistake deduplication, event history, subject/time filtering, and 1/3/7/14/30-day review scheduling.
- Added persistent classroom sessions, conversation turns, current page recovery, assessment mistake ingestion, and observed-data mastery reports.
- Added tests for the implemented core rules.
- Added editable packaging configuration so `python -m app.main` works after `python -m pip install -e .`.
- Updated `.gitignore` to keep local databases, uploaded textbooks, and vector indexes out of Git.
- Added `run_stu.bat` as the Windows one-click launcher.
- Added local dashboard server with browser page, textbook upload, exam-paper upload, wrong-question photo upload, and deterministic subject detection.
- Split the local dashboard into independent feature pages and added PDF outline-based textbook splitting into lesson PDFs with classroom links.
- Reordered the local dashboard into the actual learning workflow: upload textbook, confirm course directory, pre-class check, class, assessment, mistake book, report. Exam-paper weighting is maintained as an independent module.
- Added a lesson-scoped classroom runtime plan with roughly 45-minute sections, stage-level PDF page targets, browser TTS/STT controls, and a left-PDF/right-tutor classroom layout.
- Added a settings page, local `.env.local` loading, and an optional OpenAI text tutor adapter scoped to the selected lesson PDF excerpt.
- Established the child-learning brand shell, shared page surfaces, richer lesson cards, and responsive navigation.
- Replaced the earlier workflow bar, quick actions, mission progress, and numbered steps with one frequency-ordered workspace index and one stable teaching sub-navigation.
- Added `pypdf` as the local PDF splitting dependency.
- Added validated printed-TOC splitting for supported mathematics, English, and Chinese textbooks while preserving outline and full-book fallbacks.
- Verified three real textbook samples through eight test/analyze/fix rounds: 17 mathematics lessons, 9 English units, and 25 Chinese lessons; all 51 outputs were readable, deterministic, and visually checked at key boundaries.
- Updated documentation for research, architecture, features, module patterns, data pipeline, cache policy, data sources, secrets, database contract, decisions, and function index.
- Rebuilt the primary index in the order teaching, mistake book, exam analysis; added locally bundled Phosphor Duotone feature icons while retaining Lucide for small utility actions.
- Fixed textbook-page fitting so loaded images remain fully inside the bounded classroom stage.
- Added browser-persisted `0.75x`-`1.25x` speech speed shared by preview, automatic reading, and replay.
- Added a same-origin, size-limited local settings endpoint that atomically updates only `OPENAI_API_KEY` in `.env.local` without echoing the secret.
- Replaced the two-row top navigation with a `176px` desktop sidebar and module-scoped navigation that omits unrelated workspace links.
- Added deterministic parent navigation, tablet-specific landscape and portrait layouts, and a dashboard-only tablet navigation dock; phone widths show an unsupported-device notice.
- Expanded the classroom to the full viewport height and made the textbook stage match the scaled page dimensions exactly.
- Moved the default-enabled automatic-reading preference to settings under `localStorage["stu.autoRead"]`; classroom and assessment retain manual replay only.
- Modernized textbook upload with an input-backed drag-and-drop surface, confirmed submission, and card-based recent uploads.
- Rebuilt the course directory as independently expandable textbook accordions with five persisted lesson stages and a truthful legacy-completion state.
- Added schema version 2 and `stu_lesson_stage_progress`; stage completion is idempotent, monotonic, and driven only by teacher protocol markers.
- Reworked mastery reports to show observed practice and per-lesson completion records without next-step recommendations.
- Grouped the five canonical stages into class (`preview_guide`, `content_explanation`), assessment (`textbook_exercise`, `ai_exercise`), and report (`learning_report`) surfaces without changing persistence.
- Moved textbook identity and paging controls into a translucent in-page bottom overlay so the scaled page can use the toolbar's former vertical space.
- Added schema version 3 with canonical textbook metadata and structured preview-evidence tables.
- Split physics, chemistry, biology, history, geography, and politics into independent subjects while retaining legacy science compatibility and routing all other courses through five general teaching modes.
- Added local-first textbook grade/stage/edition detection, strict model metadata reconciliation, generic printed-TOC parsing, and validated model-TOC fallback.
- Replaced monolithic subject prompts with stage-isolated prompt profile v4 selected by server-owned textbook metadata.
- Enforced evidence-based preview completion and module-local ordering: preview precedes explanation, textbook practice precedes extension practice, and assessment may start independently of teaching.
- Disabled conversation with zero canonical writes when the LLM provider is missing, unauthenticated, quota-limited, rate-limited, timed out, or unavailable.
- Added a 64-record, source-backed lesson-design research seed corpus under `data/processed/` with incremental state and source-registry provenance; it is explicitly not complete per-grade coverage.
- Added schema version 4 with pre-migration SQLite backup/rollback, nullable evidence-backed exam years, immutable weight batches, textbook split-validation records, reading tasks/attempts, and migration audit.
- Added strict page-conservation validation for every formal textbook split, including gaps, duplicates, output page counts, and conservative uncovered-page classification. Teaching or unknown uncovered pages block `ready`.
- Reordered mistake-book navigation to today's review, all mistakes, and photo entry; reordered exam analysis to paper library, focus map, and chapter weights. Removed confirmation checkboxes in favor of API-token notices.
- Added automatic exam-name/year evidence extraction, upload-time display, manual metadata correction, and local weight recomputation without repeated provider calls.
- Added grade-adaptive Chinese/English preview reading tasks, verbatim-PDF validation, browser content matching, optional explicit OpenAI transcription using the existing configured key, and a raw-audio no-retention boundary.
- Added native Gemini REST text generation plus a shared provider factory for classroom and uncertain textbook metadata/TOC analysis. Connection checks use model metadata and never send lesson or student content.
- Added atomic provider/model/key settings for OpenAI and Gemini. Runtime environment variables remain authoritative; `AppConfig` stores configured-state booleans but never plaintext keys.
- Added allowlisted local subject strategy files for Chinese, mathematics, English, history, geography, politics, physics, chemistry, biology, and general courses. Runtime composition always appends server-owned stage, evidence, first-principles, current-development, anti-fabrication, machine-marker, and reading-safety rules.
- Added a local Chinese strategy override with evidence-based reading, text-type-specific instruction, textbook exercises, reading comprehension, read-write transfer, and observed-data review/report guidance. The override remains grade-adaptive and cannot change system stage or completion protocols.

---

## Unresolved issues

- Exact `DroNa/EduRAG` repository URL is not confirmed.
- No live vector retrieval, pronunciation scoring, server TTS, or WebSocket voice is implemented. Optional server transcription measures text-content correspondence only.
- Textbook upload supports the three validated readable layouts. Unsupported textbook directory layouts still need manual TOC input.
- Classroom context is lesson-PDF scoped in the UI and has a deterministic local runtime plan; the optional OpenAI text adapter reads only the selected lesson PDF text excerpt plus active stage metadata.
- Direct-answer policy currently uses simple markers and needs a stronger evaluator before live LLM use.
- The reused OpenAI project authenticates but currently reports inactive API billing/quota. OCR results remain persisted in `waiting_model` and can be retried after billing is enabled.
- Browser speech support, recognition routing, and voice quality vary by browser. Precise transcription consumes API quota and still is not pronunciation scoring.

---

## Current key files

- `README.md`
- `run_stu.bat`
- `.env.example`
- `.gitignore`
- `pyproject.toml`
- `src/app/core/exam_weighting.py`
- `src/app/core/subject_detection.py`
- `src/app/core/subject_strategy.py`
- `src/app/core/lesson_planner.py`
- `src/app/core/lesson_runtime.py`
- `src/app/core/tutor_turn.py`
- `src/app/adapters/openai_llm.py`
- `src/app/adapters/pdf_text.py`
- `src/app/services/tutor_service.py`
- `src/app/core/assessment.py`
- `src/app/core/mistake_book.py`
- `src/app/core/socratic_policy.py`
- `src/app/core/philosophy_story.py`
- `src/app/db/schema.sql`
- `src/app/web.py`
- `src/app/ui/home_page.py`
- `src/app/adapters/local_uploads.py`
- `src/app/adapters/textbook_splitter.py`
- `tests/`

---

## Last change

- 2026-07-13: Added schema v4, page-conservation split validation, independent assessment sequencing, revised mistake/exam entry flows, evidence-backed exam metadata, and content-only student reading using the existing configured key.
- Design handoff: `STU UI Logic Refresh` was created at `https://www.figma.com/design/BcF39Un2u363QtLKR0bztE`; the Starter-plan connector limit prevented assembling the screens in that file during this task.

---

## Next recommended step

Use `run_stu.bat` or `python -m app.web --no-browser` for the local browser entrypoint. Review the full-height classroom with real local data. A future slice may add original scene illustrations, a manual TOC editor, and server-side voice.

### 2026-07-12 implementation verification

- Targeted feature suite: 68 passed.
- Full suite: 104 passed.
- `python -m compileall -q src tests`: passed.
- Browser at `1440x900` and `1024x768`: no horizontal overflow; textbook image and stage bounds matched with zero-pixel delta.
- Direct explanation requests normalized to `preview_guide`; assessment remained locked before preview completion.
- Live provider quota failure disabled text, voice, and send controls, showed settings/retry actions, and left zero teacher message rows.
- No Android, Gradle, Kotlin, or Java project files were changed; this workspace contains only the PC Python web application.

### 2026-07-13 v4 implementation verification

- Full suite: 126 tests passed with `python -m pytest -q`.
- `python -m compileall -q src tests`: passed.
- `run_stu.bat` completed successfully in no-browser one-shot mode; the normal launch command remains unchanged.
- Canonical database migrated from v3 to v4 with backup `data/backups/stu-before-v4-20260713T092919600596Z.sqlite3`; textbook, section, exam, session, and stage row counts matched the backup and `PRAGMA foreign_key_check` returned no errors.
- All three existing textbook manifests were revalidated locally without model calls. Their lesson outputs have correct page counts with no internal gaps or duplicates, but uncovered teaching or unknown pages caused the truthful `needs_page_review` status. Original PDFs, 51 lesson files, and learning records remain intact.
- Browser checks passed at `1440x900`, `1024x768`, `820x1180`, and `390x844`. PC/tablet pages had no horizontal overflow; textbook image/stage deltas were zero; the in-page toolbar stayed inside the image; phone behavior remained the existing device notice.
- A mocked unavailable tutor response caused zero paid API calls and disabled text, send, and voice controls. Browser console errors were zero after fixing one generated-JavaScript newline escape and the network-error voice-disable path.
- No live OpenAI request was made during verification. Runtime transcription and tutor calls reuse the existing configured key only when the user invokes those features.
- 2026-07-13 Gemini/settings verification: 175 tests passed before final documentation edits. Provider/model were saved as `gemini` and `gemini-3.5-flash`; no Gemini key was available through a non-echoing clipboard or environment source, so live diagnostics correctly returned `missing_api_key` and no external request was made.
- No Android, Gradle, Kotlin, or Java files were changed.

---

## Forbidden areas

- Do not modify `PROJECT_FILES/**` unless updating the reusable rule template is explicitly requested.
- Do not delete or clear files under `data/raw/`, `data/processed/`, `data/cache/`, `data/state/`, or future canonical databases without exact explicit approval.
- Do not add real secrets to docs, examples, tests, logs, or source code.

---

## Current task plan

### Task description

Modernize textbook upload, course discovery, five-stage lesson progress, and mastery reporting while preserving local-first data and the existing provider boundary.

### Existing similar modules or patterns found

- Existing server-rendered warm learning shell and local Phosphor/Lucide icon subsets.
- Existing canonical lesson sessions, turns, and mastery reports in SQLite.
- Existing five-stage deterministic teaching plan and machine-only tutor reply markers.

### Allowed files to modify

- UI, icon, schema, connection, repository, tutor protocol/service, and local HTTP response files listed in the approved implementation plan.
- Linked repository, tutor, page, and documentation tests.

### Files explicitly not to modify

- `PROJECT_FILES/**`
- `install_project_rules.*`
- `README_PROJECT_USAGE.md`
- existing data contents under `data/`
- provider, OCR, textbook-splitting, configuration, and subject-prompt modules

### Linked feature parts that may be affected

- Textbook upload interaction and course information architecture
- Canonical lesson-stage progress and tutor response metadata
- Lesson continuation routing and observed mastery reports

### Verification method

- `python -m pytest -q tests/test_learning_repository.py tests/test_tutor_turn.py tests/test_tutor_service.py tests/test_web_entry.py`
- `python -m pytest -q`
- `python -m compileall src tests`
- Desktop `1440x900`, landscape-tablet `1024x768`, portrait-tablet `820x1180`, and phone-width notice checks, including exact viewer fit and accordion state.

### Risk level

Medium-high. The slice changes an additive schema, tutor metadata, continuation routing, and three linked UI surfaces; completion remains unavailable while the provider cannot emit a validated stage marker.

### Implementation verification

- `python -m pytest -q tests/test_web_entry.py tests/test_learning_repository.py`: 34 passed.
- `python -m pytest -q`: 86 passed.
- `python -m compileall src tests`: passed.
- Browser checks passed at `1440x900`, `1024x768`, `820x1180`, and `390x844`. The page and stage bounds matched exactly, the translucent toolbar stayed inside the page, class and assessment exposed only their two stages, report remained read-only, and no viewport had horizontal overflow.

---

## 2026-07-10 Conversational classroom and assessment update

Status: implemented and locally verified.

Delivered:
- Separate classroom, assessment, mistake-book, and mastery-report pages.
- Shared two-pane classroom/assessment workspace: exact single-page textbook PNG on the left and long teacher/student conversation on the right.
- Previous/next page controls plus validated model-directed page changes.
- Mathematics and Grade 7 English prompt resources; the removed 50-turn restart sentence is absent.
- Teacher-first, one-question-per-turn conversation with automatic browser speech playback and optional voice input.
- Assessment mode for textbook exercises followed by 3-5 deeper questions and direct mastery-report navigation.
- Initially empty mistake book; only real incorrect assessment answers are recorded, using the preceding teacher question.
- Provider failure classification for auth, rate, billing/quota, model, network, timeout, and invalid response paths.

Verification:
- Six iterative rounds covered three real PDFs, exact-page rendering, bounded all-page markers, targeted regressions, live HTTP routes, real provider diagnostics, and desktop/mobile Playwright screenshots.
- Mathematics PDF: 201 pages, 199 readable text pages.
- English PDF: 136 pages, 132 readable text pages.
- Chinese PDF: 147 pages, 146 readable text pages.
- `python -m pytest -q`: 51 passed.
- Earlier Playwright work verified the former 390x844 compact layout; that layout is superseded by the current phone-width device notice and tablet-specific breakpoints.

Current external blocker:
- The reused OpenAI key authenticates, but its API project reports inactive billing/quota. The app therefore displays and reads aloud a local guided question until billing is enabled.

Remaining risks:
- Conversation and assessment mistakes are process-local and do not survive server restart.
- Browser speech recognition/synthesis support varies by browser.
- Page selection quality depends on extracted PDF text; image-only lesson pages still require OCR.

### Chinese language teacher prompt

- Added `src/app/i18n/chinese_teacher_prompt.py` as the complete Chinese-language teaching prompt supplied by the user.
- `subject=chinese` now selects the dedicated prompt instead of the generic one-on-one teacher fallback.
- The prompt enforces original-text reading first, evidence-based follow-up, 8-12 varied reading questions, four-step answer training, textbook exercise completion, character and sentence practice, read-write transfer, five end-check items, a final Chinese summary, and a continuation summary.
