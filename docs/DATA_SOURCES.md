# Data Sources

Use this file for every feature that fetches data from the internet, APIs, websites, cloud services, or external data providers.

---

## Rules

For each source, record:

- source name
- source URL or API endpoint
- access time
- request parameters
- authentication type, without secrets
- raw backup path
- processed output path
- update frequency
- license or usage restrictions if known
- notes and risks

Do not store real secrets here.

---

## Source registry

Machine-readable records can be appended to:

```text
data/source_registry.jsonl
```

Suggested JSONL format:

```json
{"source_name":"Example","url":"https://example.com/data","accessed_at":"2026-01-01T00:00:00Z","raw_backup":"data/raw/example.json","processed_output":"data/processed/example.csv","notes":"example only"}
```

---

## Sources

### TBD

Source name:

- TBD

Source URL or endpoint:

- TBD

Access time:

- TBD

Request parameters:

- TBD

Authentication type:

- TBD

Raw backup path:

- TBD

Processed output path:

- TBD

Update frequency:

- TBD

Usage restrictions:

- TBD

Notes:

- TBD

---

## Incremental update fields

For sources used by repeated data workflows, also record:

- update mode
- incremental key
- state file
- duplicate detection strategy
- merge strategy
- cache policy
- full-refresh fallback

---

## Sources for STU

### User-uploaded exam papers

Source URL or endpoint:
- `POST /api/upload/exam-paper`

Request parameters:
- textbook ID, file, and optional note. Exam name and actual year are extracted from filename/page evidence; region is not collected by the current UI.

Raw backup path:
- `data/uploads/exam_papers/`

Processed output path:
- `data/processed/exam_pages/<exam_paper_id>/`
- canonical `stu_exam_*` tables in `data/stu.sqlite3`

Update mode:
- incremental by textbook ID and SHA-256 source hash

Missing-data behavior:
- Unknown scores and unrecognized chapters remain unknown and are excluded from weights.
- An exam year without filename or page-text evidence remains null. The paper and mappings are retained, but it does not enter time-decay weighting until the year is confirmed.

### OpenAI Responses API

Source URL or endpoint:
- configured `OPENAI_BASE_URL`, Responses endpoint

Authentication type:
- local environment key; never stored in canonical tables or UI

Request scope:
- Classroom: selected lesson excerpt, current question, and bounded recent history.
- Exam/photo mapping: one question image, OCR text, and candidate textbook sections.
- Precise reading: one explicitly recorded short audio clip plus task language. It reuses the configured key and consumes API quota.

Retention and failure behavior:
- Raw provider payloads are not stored.
- Raw reading audio remains in request memory only and is never written to disk or logs.
- Safe status and model name may be persisted.
- Billing/quota failure retains local OCR and enables retry.

### User-uploaded textbooks

Source name:

- User-uploaded textbook file

Source URL or endpoint:

- Local upload endpoint `/api/upload/textbook`

Access time:

- Per upload event

Request parameters:

- textbook file and optional note; subject, grade, stage, edition, and title are evidence-backed derived metadata

Authentication type:

- local same-origin application request

Raw backup path:

- `data/raw/textbooks/`

Processed output path:

- `data/processed/textbook_lessons/<upload_id>/` plus canonical `stu_textbooks`, sections, metadata, and split-validation rows

Update frequency:

- manual upload

Usage restrictions:

- User must have the right to upload and use the material. Do not assume copyrighted textbooks can be redistributed.

Notes:

- Store source metadata, page references, content hashes, and extraction status. Formal splits must conserve all source teaching pages and verify every output PDF page count. Teaching or unknown uncovered pages produce `needs_page_review`; invalid output produces `split_failed`.

Incremental update fields:

- update mode: incremental by file hash
- incremental key: textbook ID plus file hash plus parser version
- state file: `data/state/textbook_ingestion.json`
- duplicate detection strategy: source ID plus file hash
- merge strategy: upsert metadata and chunks
- cache policy: `data/cache/textbook_parse/`
- full-refresh fallback: selected textbook only, preserving raw backup

### User-uploaded wrong-question photos

Source name:

- User-uploaded wrong-question photo or PDF

Source URL or endpoint:

- Local upload endpoint `/api/upload/wrong-photo`

Access time:

- Per upload event

Request parameters:

- original filename, optional note, detected subject

Authentication type:

- local user/session, future implementation

Raw backup path:

- `data/uploads/wrong_photos/` in the current foundation slice; future production flow should promote validated source evidence into `data/raw/` or the canonical database according to privacy rules

Processed output path:

- local OCR under `data/processed/wrong_photo_ocr/` and canonical wrong-photo/mistake records in `data/stu.sqlite3`

Update frequency:

- manual upload

Usage restrictions:

- Photos may contain sensitive student data. Do not upload other students' private information without permission.

Notes:

- Current slice stores the file and registry record only. OCR, knowledge-point extraction, answer evaluation, and mistake-book normalization are future work.

Incremental update fields:

- update mode: incremental
- incremental key: upload ID plus file hash in future
- state file: `data/uploads/upload_registry.jsonl` in current slice
- duplicate detection strategy: future file hash
- merge strategy: append staged upload record
- cache policy: no cache in current slice
- full-refresh fallback: not applicable; do not clear staged uploads without explicit approval

### Uploaded or official exam papers

Source name:

- Entrance exam paper source

Source URL or endpoint:

- Current local upload endpoint `/api/upload/exam-paper`
- Future official/legal public source, not configured yet

Access time:

- Per upload or fetch event

Request parameters:

- subject, region, exam year, exam name, source URL when available

Authentication type:

- none for public sources, local user/session for upload, or provider-specific if later approved

Raw backup path:

- Current foundation slice: `data/uploads/exam_papers/`
- Future canonical raw backup: `data/raw/exams/`

Processed output path:

- Current foundation slice: `data/uploads/upload_registry.jsonl`
- Future canonical database tables `exam_papers`, `exam_questions`, and `exam_weight_snapshots`

Update frequency:

- manual upload until official source policy is confirmed

Usage restrictions:

- Exam-paper copyright and regional publication rules must be checked per source.

Notes:

- Knowledge-point labels must be validated. Uncertain mappings and unparsed staged uploads stay `needs_review` and must not drive scoring.

Incremental update fields:

- update mode: incremental
- incremental key: source ID plus year, subject, region, and payload hash
- state file: `data/state/exam_weighting.json`
- duplicate detection strategy: source metadata plus payload hash
- merge strategy: upsert source facts and append derived weight snapshots
- cache policy: `data/cache/exam_parse/`
- full-refresh fallback: rebuild derived snapshots only from stored canonical facts

### AI providers for LLM, STT, and TTS

Source name:

- Configured AI provider

Source URL or endpoint:

- OpenAI Responses API endpoint `https://api.openai.com/v1/responses`
- Future provider-specific API endpoints through adapters

Access time:

- Per request log entry

Request parameters:

- provider name, model name, request type, prompt/template version, selected lesson ID, active stage ID, and bounded lesson PDF excerpt
- never raw secrets

Authentication type:

- API key in `.env` or secret manager

Raw backup path:

- no raw provider backup by default for sensitive student data

Processed output path:

- canonical session, assessment, and provider-status tables after validation

Update frequency:

- per lesson turn

Usage restrictions:

- Provider terms, privacy policy, student-data handling, and cost limits must be reviewed before real use.

Notes:

- Use provider status and cooldown for auth, quota, paid-wall, rate-limit, or repeated 4xx failures. Do not hammer failing providers across all sessions.
- Current slice sends only the selected split lesson PDF excerpt and active stage metadata to the text model.
- Raw provider request/response payloads are not persisted in the current slice because student messages and textbook excerpts may be sensitive.

---

## Subject teaching research corpus

- Source families: Ministry of Education curriculum standards, National Smart Education Platform requirements, People’s Education Press lesson cases, micro-lessons, teaching-design articles, and subject training resources.
- Access date: 2026-07-12.
- Processed output: `data/processed/subject_teaching_research.json`.
- Incremental state: `data/state/subject_teaching_research.json`.
- Registry entry: `data/source_registry.jsonl`.
- Incremental key: normalized source URL plus resource title.
- Coverage: six records for each of nine named subjects and ten general-course records, totaling 64 subject-and-school-stage seed records.
- Coverage boundary: `grade_level_complete=false`; the corpus does not claim complete per-grade coverage or independently verified full lesson plans.
- Copyright boundary: store source metadata and original synthesis only; do not copy complete lesson plans, videos, or attachments.
- Failure behavior: retain the last validated corpus and mark inaccessible sources for later review; do not replace missing evidence with invented content.
