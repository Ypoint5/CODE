# Functions and Key Parameters

This file helps Codex understand important functions without repeatedly searching through the codebase.

Update this file when adding or changing important functions.

---

## Template

```text
## File path

### function_name(param: Type) -> ReturnType

Purpose:
- ...

Parameters:
- param:
  - type:
  - meaning:
  - default:
  - constraints:

Returns:
- ...

Possible errors:
- ...

Side effects:
- reads files?
- writes files?
- calls network?
- operates browser?
- modifies database?

Shared pattern:
- ...

Related feature:
- ...

Related tests:
- ...

Call relationship:
- called by:
- calls:
```

---

## Core function records

### TBD

Purpose:
- TBD.

Parameters:
- TBD.

Returns:
- TBD.

Possible errors:
- TBD.

Shared pattern:
- TBD.

Related feature:
- TBD.

Related tests:
- TBD.

---

## Data pipeline function notes

For functions that collect or analyze data, document whether they:

- read or write raw data
- read or write processed data
- read or write cache
- read or write pipeline state
- update a checkpoint, cursor, watermark, timestamp, page token, version, or hash
- perform duplicate detection
- perform incremental merge

---

## `src/app/core/exam_weighting.py`

### `calculate_recency_weight(exam_year: int, current_year: int | None = None, half_life_years: float = 3.0) -> float`

Purpose:
- Calculate how much an exam signal should count based on recency.

Parameters:
- `exam_year`: exam year.
- `current_year`: override for deterministic tests.
- `half_life_years`: years after which a signal weight halves.

Returns:
- Floating-point recency weight.

Possible errors:
- `ValidationError` if `half_life_years` is not positive.

Side effects:
- none.

Related tests:
- `tests/test_exam_weighting.py`

### `rank_knowledge_points(points: list[KnowledgePoint], signals: list[ExamSignal], current_year: int | None = None) -> list[WeightedKnowledgePoint]`

Purpose:
- Aggregate exam signals and assign normalized star levels to knowledge points.

Parameters:
- `points`: known knowledge points.
- `signals`: exam evidence linked to knowledge points.
- `current_year`: deterministic test override.

Returns:
- Weighted knowledge points sorted by star level, normalized weight, and title.

Possible errors:
- `ValidationError` for unknown knowledge codes or invalid signal values.

Side effects:
- none.

Related feature:
- Exam-weighted knowledge prioritization.

Related tests:
- `tests/test_exam_weighting.py`

---

## `src/app/core/lesson_planner.py`

### `build_lesson_outline(subject: Subject, weighted_points: list[WeightedKnowledgePoint], lesson_title: str, lesson_minutes: int = 45) -> LessonOutline`

Purpose:
- Create a surface-point-line-surface lesson outline from weighted knowledge points.

Returns:
- `LessonOutline` with segment order, pre-class check count, and priority codes.

Possible errors:
- `ValidationError` if lesson duration is too short or no knowledge points are supplied.

Side effects:
- none.

Related tests:
- `tests/test_lesson_and_assessment.py`

---

## `src/app/core/lesson_runtime.py`

### `build_lesson_teaching_plan(...) -> LessonTeachingPlan`

Purpose:
- Create a lesson-scoped classroom runtime plan from one selected lesson PDF page range.
- Split longer lessons into roughly 45-minute sections.
- Map each section to preview guide, content explanation, textbook exercise, AI exercise, and learning report stages.

Returns:
- `LessonTeachingPlan` with `context_scope="lesson_pdf_only"` and stage-level page targets.

Possible errors:
- `ValidationError` for missing lesson metadata, invalid page range, or invalid session sizing.

Side effects:
- none.

Related tests:
- `tests/test_lesson_runtime.py`

### `local_pdf_page(lesson_page_start: int, absolute_page_number: int) -> int`

Purpose:
- Convert an original textbook page number into the corresponding page number inside the split lesson PDF.

Side effects:
- none.

Related tests:
- `tests/test_lesson_runtime.py`

---

## `src/app/core/assessment.py`

### `build_assessment_blueprint(lesson: LessonOutline, min_questions: int = 10, max_questions: int = 20) -> AssessmentBlueprint`

Purpose:
- Build a post-lesson assessment blueprint with 10-20 items and one mental visualization item.

Returns:
- `AssessmentBlueprint`.

Possible errors:
- `ValidationError` for invalid bounds or missing priority knowledge codes.

Side effects:
- none.

Related tests:
- `tests/test_lesson_and_assessment.py`

---

## `src/app/core/mistake_book.py`

### `MistakeBook.record_mistake(...) -> MistakeEntry`

Purpose:
- Add or merge a student's wrong question into the mistake book.

Side effects:
- Updates in-memory mistake entries only in the current slice.

Related tests:
- `tests/test_mistake_book.py`

### `MistakeBook.build_review_queue(student_id: str, limit: int = 10) -> list[MistakeEntry]`

Purpose:
- Return prioritized mistake entries for next-lesson review.

Side effects:
- none.

Related tests:
- `tests/test_mistake_book.py`

---

## `src/app/core/socratic_policy.py`

### `build_socratic_contract(subject: Subject) -> SocraticContract`

Purpose:
- Return subject-aware Socratic teaching guardrails.

Side effects:
- none.

Related tests:
- `tests/test_socratic_and_story.py`

### `violates_direct_answer_policy(tutor_message: str) -> bool`

Purpose:
- Detect obvious direct-answer phrasing in generated tutor text.

Side effects:
- none.

Related tests:
- `tests/test_socratic_and_story.py`

---

## `src/app/core/subject_detection.py`

### `detect_subject_from_upload(filename: str, sample_text: str = "") -> Subject`

Purpose:
- Detect the likely subject for an uploaded textbook, worksheet, or wrong-question image using local filename/text keywords.

Returns:
- `Subject`.

### `detect_textbook_metadata(filename: str, sample_text: str = "") -> TextbookMetadata`

- Combines filename and extracted PDF evidence to identify subject, grade, school stage, publisher, edition, volume, and general teaching mode.
- Returns `waiting_model` instead of guessing an unknown school stage.

### `parse_model_metadata_response(response_text: str) -> TextbookMetadata`

- Validates strict JSON, subject/stage enums, grade-stage consistency, confidence, evidence, and general teaching mode.

### `parse_model_toc_response(response_text: str, page_count: int) -> list[tuple[str, int]]`

- Accepts only unique, monotonic, in-range physical PDF page starts with non-empty titles.

### `apply_model_toc_entries(manifest, entries, output_root) -> TextbookManifest`

- Requires every candidate title to be supported by text on its proposed start page before writing derived lesson PDFs.
- Preserves the source PDF and prior fallback artifact.

Possible errors:
- none.

Side effects:
- none.

Related feature:
- Local dashboard and uploads.

Related tests:
- `tests/test_tutor_service.py`
- `tests/test_web_entry.py`

---

## `src/app/adapters/pdf_page_renderer.py`

### `render_pdf_page(path, page_number, dpi=144) -> RenderedPdfPage`

Purpose:
- Render exactly one selected lesson PDF page as PNG bytes for previous/next navigation.

Validation:
- Requires an existing PDF, DPI from 72 through 216, and an in-range one-based page number.

Related tests:
- `tests/test_pdf_page_renderer.py`

---

## `src/app/adapters/pdf_text.py`

### `extract_pdf_text(path, max_chars, focus_page=None) -> ExtractedPdfText`

Purpose:
- Extract bounded text with `[lesson_page=n]` markers for every page that fits and allocate remaining budget to the visible page and its neighbors.

Related tests:
- `tests/test_pdf_text.py`

---

## `src/app/services/mistake_service.py`

### `record_assessment_mistake(...)` / `list_assessment_mistakes()`

Purpose:
- Keep an initially empty, process-local list of real assessment mistakes for the independent mistake-book page.

Limit:
- Entries do not survive a server restart; database persistence remains future work.

---

## `src/app/adapters/local_uploads.py`

### `store_textbook_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload`

Purpose:
- Store an uploaded textbook file in local staging and append an upload registry record.

Side effects:
- writes to `data/uploads/textbooks/`
- appends to `data/uploads/upload_registry.jsonl`

Related feature:
- Local dashboard and uploads.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/ui/home_page.py`

### `render_page(...)` / `_render_learning_workspace(...)`

Purpose:
- Render the server-side STU shell and lesson workspaces.
- Keep class stages (`preview_guide`, `content_explanation`) on `/classroom` and assessment stages (`textbook_exercise`, `ai_exercise`) on `/assessment`.
- Render course and report progress from the same canonical five-stage read model, grouped as class `2`, assessment `2`, and report `1`.

Browser behavior:
- `lessonStageUrl(...)` keeps transitions inside the current group until the next group is required.
- `fitBookViewer(...)` sizes the page and viewer from image bounds only; the translucent bottom toolbar is an absolute overlay and consumes no layout height.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/repositories/learning_repository.py`

### `LearningRepository`

Purpose:
- Provide the canonical read/write surface for textbooks, exams, jobs, mistakes, reviews, lesson sessions, five-stage progress, turns, and mastery summaries.

Important behavior:
- Initializes the additive SQLite schema and fixed local student.
- Uses transaction-scoped writes and semantic unique keys for idempotency.
- Preserves occurrence events when duplicate mistake text is seen again.
- `mark_lesson_stage_active(...)` idempotently starts one canonical lesson stage without regressing completion.
- `current_lesson_stage(...)` returns the earliest incomplete canonical stage.
- `upsert_preview_evidence(...)` merges only four allowed preview evidence keys and never removes prior evidence.
- `get_preview_evidence(...)` returns the persisted diagnostic summary and completion state.
- `complete_lesson_stage(...)` atomically completes a stage, auto-generates the learning-summary stage after extension practice, and completes the observed session report when all five stages exist.
- `list_lesson_progress()` and `lesson_progress(...)` return the shared course/report read model, including truthful legacy completion without synthetic stage rows.

Related tests:
- `tests/test_learning_repository.py`

## `src/app/services/exam_service.py`

### `analyze_exam(...)`

Purpose:
- Extract pages, split questions, validate explicit scores, map each question to a real textbook section, and rebuild evidence-backed weight snapshots.

Failure behavior:
- Keeps OCR and question rows when the model is unavailable.
- Excludes missing scores, invalid totals, and unvalidated mappings from weights.

Related tests:
- `tests/test_exam_pipeline.py`

## `src/app/services/task_service.py`

### `submit_exam_job(...)` and `submit_wrong_photo_job(...)`

Purpose:
- Run OCR and model work in a bounded background executor while persisting progress and safe failure states.

Recovery:
- `recover_background_jobs(...)` resumes interrupted queued/extracting/mapping jobs on server startup.

### `store_exam_paper_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload`

Purpose:
- Store an uploaded exam paper file in local staging and append an upload registry record.

Side effects:
- writes to `data/uploads/exam_papers/`
- appends to `data/uploads/upload_registry.jsonl`

Related feature:
- Exam-weighted knowledge prioritization.
- Local dashboard and uploads.

Related tests:
- `tests/test_web_entry.py`

### `store_wrong_photo_upload_bytes(filename: str, content: bytes, note: str = "") -> StoredUpload`

Purpose:
- Store a wrong-question photo or PDF in local staging and append an upload registry record.

Side effects:
- writes to `data/uploads/wrong_photos/`
- appends to `data/uploads/upload_registry.jsonl`

Related feature:
- Local dashboard and uploads.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/web.py`

### `run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True, once: bool = False) -> None`

Purpose:
- Run the local HTTP dashboard used by `run_stu.bat`.

Side effects:
- opens a local HTTP server
- optionally opens the system browser

Related feature:
- Local dashboard and uploads.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/adapters/textbook_splitter.py`

### `split_textbook_pdf(record: StoredUpload, output_root: Path = LESSON_OUTPUT_DIR) -> TextbookManifest`

Purpose:
- Split an uploaded textbook PDF into lesson PDFs using validated printed TOC entries or embedded outline/bookmark ranges.
- For supported mathematics, English, and Chinese layouts, validate a logical-to-physical page offset against repeated lesson-title evidence before trusting printed page numbers.

Parameters:
- `record`: stored upload metadata from `local_uploads`.
- `output_root`: processed lesson output root.

Returns:
- `TextbookManifest` with lesson PDF records, status, and `split_method` (`printed_toc`, `outline`, `full_book_fallback`, or `not_applicable`).

Possible errors:
- `ValidationError` if the source PDF is missing or has no pages.
- Weak or unsupported printed TOC evidence does not raise; it falls back to an outline or `needs_manual_toc`.

Side effects:
- writes lesson PDFs under `data/processed/textbook_lessons/<upload_id>/`
- writes `manifest.json` under the same directory

Shared pattern:
- STU provider/file adapter pattern.

Related feature:
- Local dashboard and uploads.

Related tests:
- `tests/test_textbook_splitter.py`
- Real-sample diagnostics under `tmp/pdfs/` are not required for the normal test suite.

### `resolve_lesson_pdf(upload_id: str, lesson_id: str, output_root: Path = LESSON_OUTPUT_DIR) -> Path | None`

Purpose:
- Resolve the selected lesson PDF path for classroom use.

Returns:
- Local PDF path when found, otherwise `None`.

Side effects:
- none.

Related feature:
- Lesson-scoped classroom context.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/config.py`

### `load_config() -> AppConfig`

Purpose:
- Load runtime settings from process environment plus local `.env` and `.env.local` files.
- Report only safe provider status fields, not plaintext secrets.

Returns:
- `AppConfig` with data paths, provider names, model names, context limits, timeout, and `openai_api_key_configured`.

Side effects:
- Reads `.env` and `.env.local` when present.
- Does not print secrets.

Related feature:
- Lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_config.py`

### `get_openai_api_key() -> str | None`

Purpose:
- Return the OpenAI API key for provider adapters without storing it in `AppConfig`.

Side effects:
- Reads process environment and local env files.
- Must never be logged or exposed in UI.

Related feature:
- Lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_config.py`

### `save_local_openai_api_key(api_key: str, base_dir: Path | None = None) -> Path`

Purpose:
- Validate and atomically save one replacement OpenAI API key in `.env.local`.
- Preserve comments and unrelated settings while collapsing duplicate `OPENAI_API_KEY` assignments.

Side effects:
- Writes an adjacent `.env.local.tmp` file and replaces `.env.local` in the same directory.
- Never logs, returns, or places the secret in `AppConfig`.

Validation:
- Rejects empty, multiline, and values longer than 8192 characters.

Related feature:
- Local settings and lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_config.py`

---

## `src/app/core/tutor_turn.py`

### `build_tutor_instructions(subject: str, context_scope: str, lesson_mode: str = "teaching", stage_kind: str = "preview_guide") -> str`

Purpose:
- Build the Socratic system instructions for one tutor turn.
- Enforce selected-lesson context scope and no-final-answer behavior.
- Restrict the turn to one canonical stage and require `[[STAGE_COMPLETE]]` only when that stage goal is actually complete.

Side effects:
- none.

Related feature:
- Lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_tutor_turn.py`

### `build_tutor_input(request: TutorTurnRequest) -> str`

Purpose:
- Convert the selected lesson excerpt, active stage, and student message into one bounded model input.

Side effects:
- none.

Related tests:
- `tests/test_tutor_turn.py`

### `apply_tutor_guardrail(reply: str, request: TutorTurnRequest) -> tuple[str, bool]`

Purpose:
- Replace obvious direct-answer output with a local Socratic fallback prompt.

Side effects:
- none.

Related tests:
- `tests/test_tutor_turn.py`

### `extract_tutor_reply_metadata(reply: str) -> TutorReplyMetadata`

Purpose:
- Strip page, answer-result, stage-completion, and legacy completion markers from visible teacher text.
- Keep legacy lesson/assessment completion markers compatible by treating them as stage completion and letting the repository calculate final lesson completion.

---

## `src/app/adapters/pdf_text.py`

### `extract_pdf_text(path: Path, max_chars: int) -> ExtractedPdfText`

Purpose:
- Extract text from only the selected lesson PDF for LLM context.

Possible errors:
- `ValidationError` if the path is missing or `max_chars` is invalid.

Side effects:
- Reads a PDF file.
- Does not write data.

Related feature:
- Lesson-scoped LLM tutor turns.

---

## `src/app/adapters/openai_llm.py`

### `OpenAIResponsesClient.generate_text(...) -> OpenAITextResponse`

Purpose:
- Call the OpenAI Responses API for one text tutor turn.

Possible errors:
- `ProviderError` with safe statuses such as `auth_failed`, `rate_limited`, `quota_limited`, `network_error`, `timeout`, or `invalid_response`.

Side effects:
- Calls the OpenAI API over HTTPS.
- Does not log or print secrets.

Related feature:
- Lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_openai_llm.py`

---

## `src/app/services/tutor_service.py`

### `answer_tutor_turn(payload: Mapping[str, object], config: AppConfig) -> TutorTurnResponse`

Purpose:
- Select the requested lesson and stage, extract the lesson PDF text excerpt, call the configured LLM provider, and return a safe Socratic response.
- Persist turns and stage activity only after a successful provider response. Provider failures perform zero learning writes.
- Preview completion is calculated from persisted evidence; later stages advance only after validated completion metadata.

Possible errors:
- Converts known provider failures into explicit conversation-unavailable responses instead of simulated teacher messages.

Side effects:
- Reads the selected lesson PDF.
- Calls the OpenAI API only when `STU_LLM_PROVIDER` is `openai` and `OPENAI_API_KEY` is configured.
- Writes canonical lesson sessions, turns, stage progress, and final observed mastery reports.

Related feature:
- Lesson-scoped LLM tutor turns.

Related tests:
- `tests/test_web_entry.py`

---

## `src/app/adapters/textbook_splitter.py`

### `validate_textbook_manifest(manifest: TextbookManifest, source_path: Path, output_root: Path) -> SplitValidationReport`

Purpose:
- Enforce page conservation after a formal textbook split.
- Check source bounds, internal gaps, duplicate coverage, output PDF page counts, and all uncovered source pages.
- Classify uncovered pages conservatively as administrative, teaching, or unknown.

Side effects:
- Reads the source and derived lesson PDFs.
- Does not rewrite or delete source data.

### `revalidate_textbook_manifest(manifest_path: Path, output_root: Path) -> TextbookManifest`

Purpose:
- Re-run the current local validator against saved lesson outputs without splitting again or invoking a provider.
- Save the versioned validation report and fail closed when teaching or unknown pages remain uncovered.

Related tests:
- `tests/test_textbook_splitter.py`

---

## `src/app/core/reading.py`

### `validate_reading_task(...) -> ReadingTask`

Purpose:
- Accept only Chinese or English preview tasks copied verbatim from one active lesson page.
- Enforce the language, mode, page, and length allowlists.

### `match_reading_content(...) -> ReadingMatchResult`

Purpose:
- Compare normalized Chinese characters or English word sequences.
- Return uncertainty for low-confidence transcription instead of fabricating alleged mistakes.

Related tests:
- `tests/test_reading.py`

---

## `src/app/services/reading_service.py`

### `record_browser_reading_attempt(...) -> dict[str, Any]`

Purpose:
- Match a browser transcript against the canonical reading task and persist the reproducible content-match result.

### `record_precise_reading_attempt(...) -> dict[str, Any]`

Purpose:
- Validate audio extension and MIME type, reuse the configured OpenAI key for one explicit short-audio transcription, and persist only the transcript and content-match result.

Side effects:
- Calls the configured OpenAI audio transcription endpoint.
- Keeps raw audio in request memory and never writes it to disk or logs.

---

## `src/app/adapters/openai_llm.py`

### `OpenAIResponsesClient.transcribe_audio(...) -> OpenAIAudioTranscription`

Purpose:
- Submit an in-memory multipart audio transcription request to the configured OpenAI base URL.
- Map provider failures to the same safe status boundary used by text tutoring.

---

## `src/app/services/exam_service.py`

### `detect_exam_metadata(filename: str, page_texts: Sequence[str], current_year: int | None = None) -> ExamMetadata`

Purpose:
- Extract an exam name and actual exam year only when filename or page text provides evidence.
- Keep year null when evidence is absent instead of substituting upload time.

---

## `src/app/repositories/learning_repository.py`

### `current_workspace_stage(textbook_id: str, lesson_id: str, workspace: str) -> str`

Purpose:
- Resolve the first available stage inside teaching or assessment independently.
- Preserve `preview -> explanation` and `textbook practice -> extension practice` without a cross-workspace prerequisite.

### `create_reading_task(...)`, `record_reading_attempt(...)`, and `reading_focus_for_lesson(...)`

Purpose:
- Persist verified task text and content-match evidence under stable canonical IDs.
- Feed unresolved reading content into extension-practice context without creating a formal wrong-book entry or blocking preview completion.

---

## `src/app/adapters/gemini_llm.py`

### `GeminiGenerativeClient.generate_text(...)` and `generate_structured_with_image(...)`

Purpose:
- Call Gemini `generateContent` through the native REST API while matching the existing text-client contract.
- Send the API key only in the `x-goog-api-key` header, validate model path segments, and map provider failures to stable safe statuses.

## `src/app/services/llm_provider.py`

### `build_text_client(config: AppConfig)`

Purpose:
- Build the selected OpenAI or Gemini text client from runtime secret accessors without retaining plaintext in `AppConfig`.

### `check_provider_connection(config: AppConfig) -> ProviderConnectionStatus`

Purpose:
- Read selected-model metadata without sending a prompt, textbook excerpt, image, or student response.
- Return a stable safe status for UI rendering.

## `src/app/services/prompt_settings.py`

### `load_subject_prompt(...) -> SubjectPromptDocument`

Purpose:
- Load one allowlisted UTF-8 local subject strategy or fall back to the built-in strategy with an explicit status.

### `save_subject_prompt(...) -> Path`

Purpose:
- Validate and atomically save one editable subject strategy while rejecting reserved machine protocol syntax.

## `src/app/config.py`

### `get_google_ai_api_key(...) -> str | None`

Purpose:
- Resolve Google AI key aliases with process-environment precedence and without storing the value in `AppConfig`.

### `save_local_llm_settings(...) -> Path`

Purpose:
- Atomically update provider, model, and optional newly entered provider keys while preserving unrelated `.env.local` content.
