# Feature Map

This file links each feature to its logic, rules, UI text, documentation, tests, data sources, configuration, and secrets.

Update this file whenever a feature is added, removed, or structurally changed.

---

## Purpose

A feature is not only code. A feature may include:

- business logic
- validation rules
- UI text
- i18n strings
- documentation
- tests
- configuration
- external data sources
- secrets
- logs
- error handling
- user workflows

When one part changes, all linked parts must be checked.

---

## Feature entry template

```text
## Feature: <feature name>

Status:
- planned | active | deprecated

Purpose:
- ...

Entry points:
- ...

Core logic:
- ...

Business rules:
- ...

Validation rules:
- ...

UI or i18n text:
- ...

Configuration:
- ...

External data sources:
- ...

Secrets or credentials:
- ...

Adapters:
- ...

Models:
- ...

Tests:
- ...

Documentation:
- ...

Logs and errors:
- ...

Shared patterns:
- ...

Known risks:
- ...

When changing this feature, also check:
- ...
```

---

## Feature entries

### Feature: TBD

Status:
- planned

Purpose:
- TBD.

Entry points:
- TBD.

Core logic:
- TBD.

Business rules:
- TBD.

Validation rules:
- TBD.

UI or i18n text:
- TBD.

Configuration:
- TBD.

External data sources:
- TBD.

Secrets or credentials:
- TBD.

Adapters:
- TBD.

Models:
- TBD.

Tests:
- TBD.

Documentation:
- TBD.

Logs and errors:
- TBD.

Shared patterns:
- TBD.

Known risks:
- TBD.

When changing this feature, also check:
- TBD.

---

## Data workflow linkage

When a feature collects or analyzes data, link it to:

- docs/DATA_SOURCES.md
- docs/DATA_PIPELINE.md
- docs/CACHE_POLICY.md
- data/raw/
- data/processed/
- data/cache/
- data/state/

Changing the data refresh logic may also require updating cache policy, source records, tests, and recovery behavior.

---

## Feature: Three-workspace local application

Status:
- active

Purpose:
- Present exam analysis, mistake review, and AI-assisted study as three independent, database-backed workspaces.

Entry points:
- `/dashboard`
- `/exam-analysis`, `/exam-papers`, `/exam-paper`, `/exam-weights`
- `/wrong-book`, `/mistakes`, `/mistake`, `/review`
- `/learning`, `/textbooks`, `/courses`, `/classroom`, `/assessment`, `/reports`

Core logic:
- `src/app/repositories/learning_repository.py`
- `src/app/services/exam_service.py`
- `src/app/services/task_service.py`
- `src/app/services/mistake_service.py`
- `src/app/services/tutor_service.py`

Business rules:
- Production pages contain no demo records or fixed mastery scores.
- Unknown scores and unvalidated section mappings are excluded from weight calculations.
- Mistakes are deduplicated by subject and normalized question-text hash while retaining occurrence events.
- Reviews use one question at a time and 1/3/7/14/30-day scheduling.
- Lesson and assessment turns persist with current textbook page and can resume after restart.

Validation rules:
- Textbook sections must exist before exam or mistake mapping is accepted.
- Uploaded source files remain immutable and imports are idempotent by content hash where applicable.
- Provider failures keep local extraction results and expose retryable safe statuses.

UI or i18n text:
- `src/app/ui/home_page.py`
- `src/app/ui/icons.py`
- `src/app/i18n/*_teacher_prompt.py`

Configuration:
- `STU_DB_PATH`, `STU_MAX_WORKERS`, `STU_LLM_PROVIDER`, `STU_LLM_MODEL`, `OPENAI_API_KEY`

Tests:
- `tests/test_learning_repository.py`
- `tests/test_exam_pipeline.py`
- `tests/test_web_entry.py`
- `tests/test_tutor_service.py`

Known risks:
- Live OpenAI generation remains blocked until the reused API project has active billing/quota.
- Browser speech behavior varies by browser and operating system.

When changing this feature, also check:
- `src/app/db/schema.sql`
- `docs/DATA_PIPELINE.md`
- `docs/SECRETS.md`
- all three subject prompts

---

## Feature: Exam-weighted knowledge prioritization

Status:
- active foundation

Purpose:
- Weight textbook knowledge points by historical entrance-exam evidence, with recent papers counting more.

Entry points:
- `src/app/core/exam_weighting.py`
- `src/app/adapters/local_uploads.py`
- `src/app/web.py`
- `src/app/ui/home_page.py` route `/exam-analysis`

Core logic:
- `calculate_recency_weight`
- `rank_knowledge_points`

Business rules:
- Recent exam signals carry higher weight through exponential decay.
- Unknown knowledge codes are rejected instead of silently accepted.
- Star levels are derived from normalized evidence, not model guesses.
- Exam-paper upload and weighting are an independent module, not a required step inside a student's lesson workflow.
- Uploaded but unparsed exam papers are staged as source evidence and must not change real scoring until question splitting and knowledge-point mapping are validated.

Validation rules:
- Signal counts and score points must be non-negative.
- Signals must reference known knowledge points.

UI or i18n text:
- Independent exam-paper weighting page and upload form in `src/app/ui/home_page.py`.

Configuration:
- Future calculation version and half-life should be persisted with snapshots.

External data sources:
- Uploaded or official exam papers. See `docs/DATA_SOURCES.md`.

Secrets or credentials:
- None for pure weighting.

Adapters:
- `store_exam_paper_upload_bytes` in `src/app/adapters/local_uploads.py`
- Future exam-paper parsing/OCR ingestion adapter.

Models:
- `KnowledgePoint`, `ExamSignal`, `WeightedKnowledgePoint`

Tests:
- `tests/test_exam_weighting.py`
- `tests/test_web_entry.py`

Documentation:
- `docs/TECH_RESEARCH.md`
- `docs/DATA_PIPELINE.md`
- `docs/DATABASE_CONTRACT.md`

Known risks:
- Exam-paper labels require human or validated extraction review.
- Current exam-paper upload slice stages files only; OCR, question splitting, and canonical weight snapshots remain future work.

When changing this feature, also check:
- `docs/DATA_SOURCES.md`
- `docs/DATA_PIPELINE.md`
- `src/app/db/schema.sql`

---

## Feature: Lesson planning and assessment

Status:
- active foundation

Purpose:
- Build a lesson in surface-point-line-surface order and generate a 10-20 item assessment blueprint with one mental visualization item.

Entry points:
- `src/app/core/lesson_planner.py`
- `src/app/core/lesson_runtime.py`
- `src/app/core/assessment.py`

Core logic:
- `build_lesson_outline`
- `build_lesson_teaching_plan`
- `local_pdf_page`
- `build_assessment_blueprint`

Business rules:
- Start with the chapter map, focus on high-star points, link prerequisites, then synthesize.
- A selected classroom lesson must keep future model context scoped to one split lesson PDF, not the whole textbook.
- Classroom runtime plans split longer lessons into roughly 45-minute sections.
- Each classroom section includes preview guide, content explanation, textbook exercises, AI extension exercises, and learning report stages.
- Stage-level page targets drive the classroom PDF view so the student does not manually flip pages.
- Every post-lesson assessment must include exactly one mental visualization item.
- Question count stays between 10 and 20.

Validation rules:
- Lessons need at least one weighted knowledge point.
- Assessment bounds must be valid.

UI or i18n text:
- Future lesson display strings under `src/app/i18n/`.

Configuration:
- Lesson duration and assessment bounds.

External data sources:
- Textbook chunks and exam-weight snapshots after repository integration.

Secrets or credentials:
- None for pure planning.

Adapters:
- Future LLM question-generation adapter.

Models:
- `LessonOutline`, `LessonSegment`, `LessonTeachingPlan`, `TeachingSessionPlan`, `TeachingStage`, `AssessmentBlueprint`, `AssessmentItemSpec`

Tests:
- `tests/test_lesson_and_assessment.py`
- `tests/test_lesson_runtime.py`

Documentation:
- `docs/ARCHITECTURE.md`
- `docs/MODULE_PATTERNS.md`

Known risks:
- Current slice creates blueprints, not final natural-language questions.
- Current classroom runtime creates deterministic stage plans and browser controls, not live LLM/STT/TTS teaching.

When changing this feature, also check:
- `src/app/core/subject_strategy.py`
- `src/app/core/socratic_policy.py`

---

## Feature: Mistake book and review queue

Status:
- active foundation

Purpose:
- Accumulate wrong questions and knowledge gaps, then prepare a next-lesson review queue and future exam-review material.

Entry points:
- `src/app/core/mistake_book.py`

Core logic:
- `MistakeBook.record_mistake`
- `MistakeBook.build_review_queue`
- `MistakeBook.export_student_summary`

Business rules:
- Repeated mistakes merge into one entry and increase attempts.
- Unreviewed and repeated mistakes are prioritized for review.

Validation rules:
- Student ID, knowledge code, and question ID are required.

UI or i18n text:
- Future mistake-book labels under `src/app/i18n/`.

Configuration:
- Future spaced-review policy.

External data sources:
- Student responses from canonical database.

Secrets or credentials:
- None.

Adapters:
- Future repository adapter.

Models:
- `MistakeEntry`

Tests:
- `tests/test_mistake_book.py`

Documentation:
- `docs/DATABASE_CONTRACT.md`
- `docs/DATA_PIPELINE.md`

Known risks:
- Current implementation is in-memory only; persistence is a required next slice.

When changing this feature, also check:
- `src/app/db/schema.sql`
- future repository tests

---

## Feature: Socratic tutor policy and post-lesson story

Status:
- active foundation

Purpose:
- Prevent direct answers during guided teaching and add one philosophy or psychology mini-story after each lesson.

Entry points:
- `src/app/core/socratic_policy.py`
- `src/app/core/philosophy_story.py`
- `src/app/i18n/zh_cn.py`

Core logic:
- `build_socratic_contract`
- `violates_direct_answer_policy`
- `select_story_spec`

Business rules:
- During guided practice, the tutor asks questions, comparisons, and hints instead of giving final answers.
- Only one mini-story is selected after each lesson.
- Story content is user-facing and localized separately.

Validation rules:
- Direct-answer markers are treated as policy violations.
- Story selection requires a non-negative lesson count.

UI or i18n text:
- `src/app/i18n/zh_cn.py`

Configuration:
- Future age/grade safety and tone policy.

External data sources:
- None in current slice.

Secrets or credentials:
- None.

Adapters:
- Future LLM generation adapter for final story wording.

Models:
- `SocraticContract`, `PhilosophyStorySpec`

Tests:
- `tests/test_socratic_and_story.py`

Known risks:
- Marker-based direct-answer detection is only a guardrail; LLM output needs a stricter evaluator later.

When changing this feature, also check:
- prompt templates
- UI/i18n strings
- future safety tests

---

## Feature: Lesson-scoped LLM tutor turns

Status:
- active foundation

Purpose:
- Let the classroom request a Socratic tutor turn from an LLM while keeping context limited to the selected split lesson PDF.

Entry points:
- `src/app/web.py` route `/api/tutor/respond`
- `src/app/services/tutor_service.py`
- `src/app/ui/home_page.py` classroom controls
- `src/app/ui/home_page.py` route `/settings`

Core logic:
- `src/app/core/tutor_turn.py`
- `build_tutor_instructions`
- `build_tutor_input`
- `build_local_fallback_reply`
- `apply_tutor_guardrail`

Business rules:
- Only the selected lesson PDF excerpt and active teaching-stage metadata may be sent to the text model.
- The tutor must respond in Socratic style and avoid direct final answers.
- Missing lesson/PDF context returns a controlled unavailable state. Provider, auth, quota, rate, timeout, and network failures disable conversation and must not create sessions, turns, preview evidence, or stage progress.
- Browser TTS/STT remain local controls; Realtime voice is a later backend-token flow.

Validation rules:
- JSON request bodies must be bounded and object-shaped.
- PDF context extraction must use `STU_LLM_CONTEXT_CHAR_LIMIT`.
- Provider output is checked for obvious direct-answer markers before being returned.

UI or i18n text:
- `src/app/ui/home_page.py`

Configuration:
- `.env.local` or environment variables
- `.env.example`
- `STU_LLM_PROVIDER`
- `STU_LLM_MODEL`
- `STU_LLM_CONTEXT_CHAR_LIMIT`
- `OPENAI_API_KEY`
- `OPENAI_BASE_URL`

External data sources:
- OpenAI Responses API
- Local selected lesson PDF

Secrets or credentials:
- `OPENAI_API_KEY`, stored only in `.env.local`, `.env`, environment variables, or a secret manager.

Adapters:
- `src/app/adapters/openai_llm.py`
- `src/app/adapters/pdf_text.py`

Models:
- `TutorTurnRequest`
- `TutorTurnResponse`

Tests:
- `tests/test_config.py`
- `tests/test_tutor_turn.py`
- `tests/test_openai_llm.py`
- `tests/test_web_entry.py`

Documentation:
- `README.md`
- `docs/TECH_RESEARCH.md`
- `docs/MODULE_PATTERNS.md`
- `docs/DATA_SOURCES.md`
- `docs/DATA_PIPELINE.md`
- `docs/SECRETS.md`

Known risks:
- Scanned PDFs may not yield text, so future OCR/manual extraction is needed.
- Provider status is returned to the UI but not yet persisted in the canonical database.
- Student text and selected PDF excerpts are sent to OpenAI when the provider is enabled, so production use needs privacy/consent policy.

When changing this feature, also check:
- `src/app/core/socratic_policy.py`
- `src/app/adapters/textbook_splitter.py`
- `docs/DATABASE_CONTRACT.md`
- future provider-status repository

---

## Feature: Local dashboard and uploads

Status:
- active foundation

Purpose:
- Open a browser page from `run_stu.bat`, provide independent pages for each major feature, allow local textbook upload with automatic subject detection, split PDF textbooks by validated bookmarks or extractable printed tables of contents, allow independent exam-paper upload for weight analysis, and allow wrong-question photo upload for the mistake-book workflow.
- Provide a settings button and settings page for local provider status, safe API-key replacement, and browser speech speed.

Entry points:
- `run_stu.bat`
- `src/app/web.py`
- `src/app/ui/home_page.py`
- `src/app/ui/home_page.py` route `/settings`
- `POST /api/settings/openai-key`
- `src/app/config.py`
- `src/app/adapters/local_uploads.py`
- `src/app/adapters/textbook_splitter.py`
- `src/app/core/subject_detection.py`

Core logic:
- `detect_subject_from_upload`
- `store_textbook_upload_bytes`
- `store_exam_paper_upload_bytes`
- `store_wrong_photo_upload_bytes`
- `split_textbook_pdf`
- `resolve_lesson_pdf`
- `render_home_page`
- `save_local_openai_api_key`

Business rules:
- The dashboard left sidebar is ordered by use frequency: teaching, mistake book, exam analysis, and settings.
- After entering a workspace, the rendered sidebar contains only the current workspace, its secondary routes, settings, and one deterministic parent link; unrelated workspace links are absent from the DOM.
- Teaching uses one stable secondary index: teaching home, textbooks, courses, class, assessment, and reports. The four-item tablet dock renders only on the dashboard in the portrait-tablet layout.
- The local UI uses a child-learning app shell with a dominant teaching card, rounded duotone feature icons, readable labels, a compact landscape-tablet sidebar, and a portrait-tablet context layout. Phone widths show a tablet-or-computer requirement instead of a reduced workspace.
- Textbook selection uses a label-backed file input that supports click, keyboard focus, and one-file drag-and-drop; selection never submits until the user confirms the existing upload form.
- Recent textbook uploads render as learning cards instead of an administration table. The removed usage explainer and wrong-book cross-link are not rendered.
- Each textbook is an independent native disclosure. The most recently studied textbook opens by default, while additional books may remain open at the same time.
- Every lesson exposes five canonical stages: `preview_guide`, `content_explanation`, `textbook_exercise`, `ai_exercise`, and `learning_report`.
- Present those stages as three stable user-facing groups: class owns preview and explanation, assessment owns textbook and extension practice, and the read-only report owns the generated learning summary.
- Stage rows are absent until real activity starts, move monotonically from `active` to `complete`, and never derive completion from page position or conversation length.
- A validated `[[STAGE_COMPLETE]]` tutor marker completes the active stage. The learning-summary stage and mastery report are created from observed data after extension practice completes.
- Legacy completed sessions remain visible as historical completion without fabricated five-stage details.
- Legacy workflow bars, duplicate quick actions, mission boards, and numbered step badges are not rendered.
- Uploaded textbooks are staged under `data/uploads/textbooks/`.
- Uploaded exam papers are staged under `data/uploads/exam_papers/`.
- Uploaded PDF textbooks are split under `data/processed/textbook_lessons/<upload_id>/` from the more detailed validated source: supported printed TOC entries or embedded outlines.
- Printed TOC page numbers are accepted only after at least two body titles support one unambiguous logical-to-physical page offset.
- Mathematics chapter introductions and Chinese unit introductions are attached to the first lesson in that chapter or unit when validated boundary evidence is available.
- Every formal split records a versioned page-conservation report. Ranges, internal gaps, duplicate pages, output PDF page counts, and uncovered source pages are checked before a manifest can be `ready`.
- Only covers, copyright/CIP, contents, publication notes, blank pages, and back covers may be classified as administrative with high-confidence local evidence. Teaching or unknown uncovered pages produce `needs_page_review`; damaged output produces `split_failed`.
- Manifests record `split_method`; unreadable or unvalidated layouts keep the full-book `needs_manual_toc` fallback. A local revalidation route updates only unresolved validation state and never reparses on GET.
- Course directory links point to individual lesson PDFs.
- Course actions route to the first incomplete stage. `/classroom` starts at preview and keeps explanation in the same workspace; `/assessment` starts at textbook practice and keeps extension practice in the same workspace; legacy `/preview` requests redirect to the classroom preview stage.
- Classroom pages lock teaching context to the selected lesson PDF, use the full available viewport height, size the left viewing stage to the scaled image bounds without letterboxing, render the conversation on the right, and recompute page dimensions after image load or viewport resize. Textbook identity and paging controls float inside the bottom of the page stage and do not participate in viewer height calculation.
- Browser TTS remains local. Settings stores automatic reading under `localStorage["stu.autoRead"]` with a default of `true`, and speech speed under `localStorage["stu.speechRate"]`; the classroom keeps manual replay but no longer renders the auto-read checkbox.
- Chinese and English preview may include one server-validated reading task copied verbatim from the active lesson page. Browser recognition is content matching; precise recognition sends a user-selected short recording to the configured OpenAI transcription endpoint and consumes API quota. Raw audio is never persisted.
- The settings page never fills or echoes the existing key. Its same-origin, size-limited POST route updates only `.env.local` through an adjacent temporary file and atomic replacement; operating-system environment variables retain precedence.
- Wrong-question photos are staged under `data/uploads/wrong_photos/`.
- Upload records are appended to `data/uploads/upload_registry.jsonl`.
- Subject and school-stage detection combines filename, PDF metadata, cover/copyright/contents text, outlines, and sampled headings. A strict model JSON review is used only for uncertain or conflicting local evidence.
- Named subjects are Chinese, mathematics, English, history, geography, politics, physics, chemistry, and biology. Other uploads use a general-course teaching mode; legacy `science` rows remain readable.

Validation rules:
- Upload filename and content are required.
- Uploads above the local server limit are rejected.
- Client-side textbook selection accepts one supported file up to 25 MiB; server validation remains authoritative.
- API-key settings requests require a same-origin `Origin` or `Referer`, remain below 16 KiB, and contain a non-empty single-line value of at most 8192 characters.
- Printed TOC lesson starts must be in range, monotonic, unique, and supported by repeated body-title evidence for one page offset.

UI or i18n text:
- `src/app/ui/home_page.py`
- The scoped sidebar, confirmed drop zone, textbook disclosures, five-stage progress, exact-fit lesson viewer, tablet layouts, report-only mastery output, speech controls, and settings text are rendered in `src/app/ui/home_page.py`; reusable icon paths live in `src/app/ui/icons.py`.

Configuration:
- `STU_UPLOAD_DIR` is reserved for later centralization.

External data sources:
- Local user uploads only.

Secrets or credentials:
- `OPENAI_API_KEY` may be replaced locally through the settings page but is never returned to the browser.

Adapters:
- `src/app/adapters/local_uploads.py`
- `src/app/adapters/textbook_splitter.py`

Models:
- `StoredUpload`

Tests:
- `tests/test_web_entry.py`
- `tests/test_config.py`
- `tests/test_textbook_splitter.py`

Documentation:
- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/DATA_SOURCES.md`
- `docs/CODEX_STATE.md`

Known risks:
- Textbook subject/stage detection combines local filename, metadata, outline, cover/contents, and sampled-text evidence. Low-confidence conflicts still require a configured model or remain `waiting_model`/`needs_review`.
- Exam papers are extracted and mapped by background jobs. Name and year carry evidence status, unknown years remain null and stay out of time-decay weights, and the UI reads the latest successful canonical weight batch.
- Printed TOC parsing currently supports tested mathematics, English, and Chinese layouts with readable text layers; image-only, unsupported-subject, or unvalidated layouts still need OCR or a manual TOC editor.
- Wrong-question photos retain local OCR and unresolved mappings when the provider is unavailable; the upload is not discarded.
- A new Figma file was created for the refresh, but the Starter-plan connector call limit prevented screen assembly; production HTML/CSS remains the completed source of truth for this slice.
- The UI is benchmarked against public Zebra-style child-learning app patterns, but it does not reuse Zebra-owned brand assets, screenshots, or character art.

When changing this feature, also check:
- `.gitignore`
- `docs/DATA_PIPELINE.md`
- `docs/SECRETS.md` if any OCR or AI provider is added

---

## Conversational classroom and assessment

Entry points:
- `/classroom?book=<upload_id>&lesson=<lesson_id>`
- `/assessment?book=<upload_id>&lesson=<lesson_id>`
- `/wrong-book`
- `/reports`

Implementation:
- `src/app/ui/home_page.py`
- `src/app/web.py`
- `src/app/services/tutor_service.py`
- `src/app/services/mistake_service.py`
- `src/app/core/tutor_turn.py`
- `src/app/adapters/openai_llm.py`
- `src/app/adapters/pdf_text.py`
- `src/app/adapters/pdf_page_renderer.py`
- `src/app/i18n/math_teacher_prompt.py`
- `src/app/i18n/chinese_teacher_prompt.py`
- `src/app/i18n/english_teacher_prompt.py`

Contracts:
- Teacher speaks first and advances exactly one main question per turn.
- Non-English visible teacher replies contain no English words.
- Chinese and English preview may use a short grade-adaptive reading task after observation and silent browsing. Reading attempts are optional diagnostic evidence and never a completion gate.
- Every provider turn returns machine-only page and answer-result markers that are stripped before display.
- Tutor protocol v4 adds stage completion, preview evidence, and optional validated reading-task metadata. The API exposes `stage_complete`, `next_stage_kind`, final `lesson_complete`, conversation availability, and optional reading-task data after canonical persistence.
- Classroom renders only preview and explanation progress; assessment renders only textbook and extension progress; course and report records retain the grouped five-stage read model.
- Assessment is independent of teaching completion. It guides textbook exercises first, keeps extension practice locked until textbook practice completes, and routes completion to the read-only mastery report.
- Only incorrect assessment answers enter the independent mistake book; no demo mistakes are created.

Tests:
- `tests/test_tutor_turn.py`
- `tests/test_tutor_service.py`
- `tests/test_pdf_text.py`
- `tests/test_pdf_page_renderer.py`
- `tests/test_web_entry.py`

Known risks:
- Mistakes, conversation turns, stage progress, and mastery reports persist in the canonical local database.
- Browser speech synthesis and recognition availability vary by browser and operating system.
- Live OpenAI generation requires active API billing/quota. Without it, the PC classroom keeps the textbook viewer available but disables all dialogue controls.
- Preview completion requires all four canonical evidence keys before explanation. Assessment does not require preview; only extension practice requires textbook practice.

## Grade-adaptive subject prompting and preview evidence

Implementation:
- `src/app/core/subject_detection.py`
- `src/app/i18n/subject_prompt_profiles.py`
- `src/app/core/tutor_turn.py`
- `src/app/services/tutor_service.py`
- `src/app/repositories/learning_repository.py`

Contracts:
- Server-owned textbook metadata selects subject, school stage, and general teaching mode; browser-supplied subject metadata is not authoritative.
- Each tutor call contains exactly one active-stage strategy. Preview and explanation strategies are never injected together.
- Preview evidence is limited to `material_engaged`, `prior_knowledge`, `initial_understanding`, and `uncertainty` and is monotonic.
- The research basis is versioned as `subject-teaching-research-v1` with 64 source records and is explicitly labeled a subject-and-school-stage seed corpus. It does not claim complete per-grade or independently verified full-lesson coverage.

## Student reading content matching

Implementation:
- `src/app/core/reading.py`
- `src/app/services/reading_service.py`
- `src/app/adapters/openai_llm.py`
- `src/app/repositories/learning_repository.py`
- `src/app/ui/home_page.py`
- `POST /api/reading/attempt`

Contracts:
- Reading tasks are regular only for Chinese and English preview. Other subjects use ordinary voice input only when terminology, units, formula wording, or problem restatement benefits from it.
- The target must be a verbatim excerpt from one active lesson page and remain below 300 Chinese characters or 100 English words.
- Browser recognition may use browser-vendor services. Precise recognition is an explicit action that reuses the configured OpenAI key and API quota.

## Configurable text provider and subject strategies

Implementation:

- `src/app/config.py`
- `src/app/adapters/openai_llm.py`
- `src/app/adapters/gemini_llm.py`
- `src/app/services/llm_provider.py`
- `src/app/services/prompt_settings.py`
- `src/app/i18n/subject_prompt_profiles.py`
- `src/app/services/tutor_service.py`
- `src/app/services/textbook_service.py`
- `src/app/web.py`
- `src/app/ui/home_page.py`

Rules:

- OpenAI and Gemini are selectable text providers. Classroom and uncertain textbook metadata/TOC analysis use the selected provider; precise reading transcription remains OpenAI-only.
- Provider/model and optional replacement keys are atomically stored in `.env.local`, while process environment variables keep precedence. The rendered page exposes only configured-state booleans.
- Connection diagnostics request provider model metadata only. Stable UI statuses distinguish missing key, authentication, quota, rate limit, region, model, timeout, and general availability failures.
- Ten allowlisted subject strategies may be stored under `data/local_prompts/`. Prompt files cannot contain reserved machine markers and cannot override the active stage, textbook scope, evidence contract, completion rules, anti-fabrication policy, or reading safety.
- All subjects receive the immutable first-principles/plain-language rule. Possible textbook staleness may be supplemented only with verifiable evidence and must distinguish textbook wording, current progress, and trend inference.

Tests:

- `tests/test_config.py`
- `tests/test_gemini_llm.py`
- `tests/test_llm_provider.py`
- `tests/test_prompt_settings.py`
- `tests/test_tutor_turn.py`
- `tests/test_tutor_service.py`
- `tests/test_textbook_service.py`
- `tests/test_web_entry.py`
- Matching compares normalized Chinese characters or English words. Low-confidence recognition reports uncertainty rather than alleged omissions.
- Raw child audio exists only in request memory. Canonical rows store task metadata, transcript, match ratio/status, differences, source, and matcher version.
- Results are labeled content matching and never pronunciation, tone, stress, fluency, pause, or emotion scoring.
