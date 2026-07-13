-- Canonical local database schema draft for STU.
-- This schema uses additive CREATE TABLE statements only.

CREATE TABLE IF NOT EXISTS source_registry (
  source_id TEXT PRIMARY KEY,
  source_name TEXT NOT NULL,
  source_url_or_endpoint TEXT,
  request_parameters_json TEXT,
  accessed_at TEXT NOT NULL,
  authentication_type TEXT NOT NULL DEFAULT 'none',
  usage_restrictions TEXT,
  raw_backup_path TEXT,
  processed_output_path TEXT,
  data_status TEXT NOT NULL DEFAULT 'unknown'
);

CREATE TABLE IF NOT EXISTS raw_provider_payloads (
  payload_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  payload_path TEXT NOT NULL,
  payload_hash TEXT NOT NULL,
  fetched_at TEXT NOT NULL,
  FOREIGN KEY (source_id) REFERENCES source_registry(source_id)
);

CREATE TABLE IF NOT EXISTS textbooks (
  textbook_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  subject TEXT NOT NULL,
  grade_level TEXT NOT NULL,
  source_id TEXT NOT NULL,
  uploaded_at TEXT NOT NULL,
  data_status TEXT NOT NULL DEFAULT 'needs_review',
  FOREIGN KEY (source_id) REFERENCES source_registry(source_id)
);

CREATE TABLE IF NOT EXISTS textbook_chunks (
  chunk_id TEXT PRIMARY KEY,
  textbook_id TEXT NOT NULL,
  page_start INTEGER,
  page_end INTEGER,
  heading TEXT,
  content_hash TEXT NOT NULL,
  content_text TEXT NOT NULL,
  embedding_ref TEXT,
  source_payload_hash TEXT,
  FOREIGN KEY (textbook_id) REFERENCES textbooks(textbook_id)
);

CREATE TABLE IF NOT EXISTS exam_papers (
  exam_paper_id TEXT PRIMARY KEY,
  source_id TEXT NOT NULL,
  exam_name TEXT NOT NULL,
  subject TEXT NOT NULL,
  exam_year INTEGER NOT NULL,
  region TEXT,
  fetched_or_uploaded_at TEXT NOT NULL,
  data_status TEXT NOT NULL DEFAULT 'needs_review',
  FOREIGN KEY (source_id) REFERENCES source_registry(source_id)
);

CREATE TABLE IF NOT EXISTS knowledge_points (
  knowledge_code TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  subject TEXT NOT NULL,
  prerequisites_json TEXT NOT NULL DEFAULT '[]',
  tags_json TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS exam_questions (
  exam_question_id TEXT PRIMARY KEY,
  exam_paper_id TEXT NOT NULL,
  knowledge_code TEXT NOT NULL,
  score_points REAL NOT NULL,
  question_index TEXT,
  evidence_text TEXT,
  validation_status TEXT NOT NULL DEFAULT 'needs_review',
  FOREIGN KEY (exam_paper_id) REFERENCES exam_papers(exam_paper_id),
  FOREIGN KEY (knowledge_code) REFERENCES knowledge_points(knowledge_code)
);

CREATE TABLE IF NOT EXISTS exam_weight_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  knowledge_code TEXT NOT NULL,
  calculation_version TEXT NOT NULL,
  raw_score REAL NOT NULL,
  normalized_weight REAL NOT NULL,
  star_level INTEGER NOT NULL,
  source_ids_json TEXT NOT NULL,
  generated_at TEXT NOT NULL,
  FOREIGN KEY (knowledge_code) REFERENCES knowledge_points(knowledge_code)
);

CREATE TABLE IF NOT EXISTS students (
  student_id TEXT PRIMARY KEY,
  display_name TEXT,
  grade_level TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lesson_sessions (
  lesson_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  subject TEXT NOT NULL,
  lesson_title TEXT NOT NULL,
  priority_codes_json TEXT NOT NULL,
  started_at TEXT,
  completed_at TEXT,
  data_status TEXT NOT NULL DEFAULT 'active',
  FOREIGN KEY (student_id) REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS assessment_items (
  assessment_item_id TEXT PRIMARY KEY,
  lesson_id TEXT NOT NULL,
  sequence INTEGER NOT NULL,
  question_type TEXT NOT NULL,
  knowledge_code TEXT NOT NULL,
  difficulty INTEGER NOT NULL,
  cognitive_goal TEXT NOT NULL,
  requires_mental_image INTEGER NOT NULL DEFAULT 0,
  FOREIGN KEY (lesson_id) REFERENCES lesson_sessions(lesson_id),
  FOREIGN KEY (knowledge_code) REFERENCES knowledge_points(knowledge_code)
);

CREATE TABLE IF NOT EXISTS student_responses (
  response_id TEXT PRIMARY KEY,
  assessment_item_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  response_text TEXT,
  score REAL,
  error_reason TEXT,
  answered_at TEXT NOT NULL,
  validation_status TEXT NOT NULL DEFAULT 'needs_review',
  FOREIGN KEY (assessment_item_id) REFERENCES assessment_items(assessment_item_id),
  FOREIGN KEY (student_id) REFERENCES students(student_id)
);

CREATE TABLE IF NOT EXISTS mistake_book_entries (
  mistake_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  knowledge_code TEXT NOT NULL,
  question_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  error_reason TEXT NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 1,
  review_count INTEGER NOT NULL DEFAULT 0,
  last_seen_at TEXT NOT NULL,
  tags_json TEXT NOT NULL DEFAULT '[]',
  FOREIGN KEY (student_id) REFERENCES students(student_id),
  FOREIGN KEY (knowledge_code) REFERENCES knowledge_points(knowledge_code),
  FOREIGN KEY (lesson_id) REFERENCES lesson_sessions(lesson_id)
);

CREATE TABLE IF NOT EXISTS provider_status (
  provider_name TEXT PRIMARY KEY,
  provider_type TEXT NOT NULL,
  status TEXT NOT NULL,
  cooldown_until TEXT,
  last_error TEXT,
  checked_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS update_runs (
  update_run_id TEXT PRIMARY KEY,
  pipeline_name TEXT NOT NULL,
  started_at TEXT NOT NULL,
  ended_at TEXT,
  status TEXT NOT NULL,
  debug_flags_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS update_state (
  state_key TEXT PRIMARY KEY,
  state_json TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ui_lesson_snapshot (
  snapshot_key TEXT PRIMARY KEY,
  lesson_id TEXT NOT NULL,
  build_version TEXT NOT NULL,
  build_time TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  data_status TEXT NOT NULL,
  snapshot_json TEXT NOT NULL,
  FOREIGN KEY (lesson_id) REFERENCES lesson_sessions(lesson_id)
);

-- Production tables for the three-workspace local application. The `stu_`
-- prefix keeps this additive to the earlier architecture draft.
CREATE TABLE IF NOT EXISTS stu_schema_versions (
  version INTEGER PRIMARY KEY,
  applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stu_textbooks (
  textbook_id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  subject TEXT NOT NULL,
  source_path TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  uploaded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stu_textbook_metadata (
  textbook_id TEXT PRIMARY KEY,
  subject TEXT NOT NULL,
  grade_level TEXT NOT NULL DEFAULT 'unknown',
  school_stage TEXT NOT NULL DEFAULT 'unknown',
  publisher TEXT NOT NULL DEFAULT '',
  edition TEXT NOT NULL DEFAULT '',
  volume TEXT NOT NULL DEFAULT '',
  general_teaching_mode TEXT NOT NULL DEFAULT '',
  confidence REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'waiting_model',
  evidence_json TEXT NOT NULL DEFAULT '{}',
  updated_at TEXT NOT NULL,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id)
);

CREATE TABLE IF NOT EXISTS stu_textbook_sections (
  section_id TEXT PRIMARY KEY,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  title TEXT NOT NULL,
  page_start INTEGER NOT NULL,
  page_end INTEGER NOT NULL,
  display_order INTEGER NOT NULL,
  pdf_path TEXT NOT NULL,
  content_excerpt TEXT NOT NULL DEFAULT '',
  content_hash TEXT NOT NULL DEFAULT '',
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  UNIQUE (textbook_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS stu_exam_papers (
  exam_paper_id TEXT PRIMARY KEY,
  textbook_id TEXT NOT NULL,
  exam_name TEXT NOT NULL,
  subject TEXT NOT NULL,
  exam_year INTEGER,
  region TEXT,
  name_status TEXT NOT NULL DEFAULT 'filename',
  name_evidence TEXT NOT NULL DEFAULT '',
  year_status TEXT NOT NULL DEFAULT 'unknown',
  year_evidence TEXT NOT NULL DEFAULT '',
  source_path TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'queued',
  total_score REAL,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  UNIQUE (textbook_id, source_hash)
);

CREATE TABLE IF NOT EXISTS stu_exam_pages (
  page_id TEXT PRIMARY KEY,
  exam_paper_id TEXT NOT NULL,
  page_number INTEGER NOT NULL,
  extracted_text TEXT NOT NULL DEFAULT '',
  extraction_method TEXT NOT NULL,
  confidence REAL NOT NULL DEFAULT 0,
  page_image_path TEXT,
  FOREIGN KEY (exam_paper_id) REFERENCES stu_exam_papers(exam_paper_id),
  UNIQUE (exam_paper_id, page_number)
);

CREATE TABLE IF NOT EXISTS stu_exam_questions (
  question_id TEXT PRIMARY KEY,
  exam_paper_id TEXT NOT NULL,
  question_index TEXT NOT NULL,
  page_number INTEGER NOT NULL,
  question_text TEXT NOT NULL,
  question_hash TEXT NOT NULL,
  score_points REAL,
  score_evidence TEXT,
  extraction_confidence REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'extracted',
  FOREIGN KEY (exam_paper_id) REFERENCES stu_exam_papers(exam_paper_id),
  UNIQUE (exam_paper_id, question_index, page_number)
);

CREATE TABLE IF NOT EXISTS stu_exam_mappings (
  mapping_id TEXT PRIMARY KEY,
  question_id TEXT NOT NULL,
  section_id TEXT,
  model_name TEXT,
  confidence REAL NOT NULL DEFAULT 0,
  evidence_text TEXT,
  status TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (question_id) REFERENCES stu_exam_questions(question_id),
  FOREIGN KEY (section_id) REFERENCES stu_textbook_sections(section_id)
);

CREATE TABLE IF NOT EXISTS stu_exam_weight_snapshots (
  snapshot_id TEXT PRIMARY KEY,
  textbook_id TEXT NOT NULL,
  section_id TEXT NOT NULL,
  calculation_version TEXT NOT NULL,
  raw_score REAL NOT NULL,
  normalized_weight REAL NOT NULL,
  star_level INTEGER NOT NULL,
  evidence_json TEXT NOT NULL,
  generated_at TEXT NOT NULL,
  batch_id TEXT,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  FOREIGN KEY (section_id) REFERENCES stu_textbook_sections(section_id)
);

CREATE TABLE IF NOT EXISTS stu_exam_weight_batches (
  batch_id TEXT PRIMARY KEY,
  textbook_id TEXT NOT NULL,
  calculation_version TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  row_count INTEGER NOT NULL,
  generated_at TEXT NOT NULL,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  UNIQUE (textbook_id, calculation_version, source_hash)
);

CREATE TABLE IF NOT EXISTS stu_textbook_split_validations (
  textbook_id TEXT NOT NULL,
  validator_version TEXT NOT NULL,
  source_fingerprint TEXT NOT NULL,
  status TEXT NOT NULL,
  report_json TEXT NOT NULL,
  validated_at TEXT NOT NULL,
  PRIMARY KEY (textbook_id, validator_version),
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id)
);

CREATE TABLE IF NOT EXISTS stu_reading_tasks (
  reading_task_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  page_number INTEGER NOT NULL,
  reading_mode TEXT NOT NULL,
  language TEXT NOT NULL,
  target_text TEXT NOT NULL,
  target_text_hash TEXT NOT NULL,
  prompt_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (student_id) REFERENCES students(student_id),
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  UNIQUE (student_id, textbook_id, lesson_id, page_number, target_text_hash)
);

CREATE TABLE IF NOT EXISTS stu_reading_attempts (
  reading_attempt_id TEXT PRIMARY KEY,
  reading_task_id TEXT NOT NULL,
  transcript TEXT NOT NULL,
  transcript_confidence REAL,
  match_ratio REAL,
  match_status TEXT NOT NULL,
  differences_json TEXT NOT NULL DEFAULT '[]',
  recognition_source TEXT NOT NULL,
  matcher_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (reading_task_id) REFERENCES stu_reading_tasks(reading_task_id)
);

CREATE TABLE IF NOT EXISTS stu_reading_sessions (
  reading_session_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  subject TEXT NOT NULL,
  script_hash TEXT NOT NULL,
  script_version TEXT NOT NULL,
  demonstration_count INTEGER NOT NULL DEFAULT 0,
  annotation_status TEXT NOT NULL DEFAULT 'not_required',
  status TEXT NOT NULL DEFAULT 'active',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT,
  FOREIGN KEY (student_id) REFERENCES students(student_id),
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  UNIQUE (student_id, textbook_id, lesson_id, script_hash, script_version)
);

CREATE TABLE IF NOT EXISTS stu_reading_session_tasks (
  reading_session_id TEXT NOT NULL,
  reading_task_id TEXT NOT NULL,
  sequence_index INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  attempt_count INTEGER NOT NULL DEFAULT 0,
  best_stars INTEGER,
  completed_at TEXT,
  PRIMARY KEY (reading_session_id, reading_task_id),
  FOREIGN KEY (reading_session_id) REFERENCES stu_reading_sessions(reading_session_id),
  FOREIGN KEY (reading_task_id) REFERENCES stu_reading_tasks(reading_task_id),
  UNIQUE (reading_session_id, sequence_index)
);

CREATE TABLE IF NOT EXISTS stu_reading_playbacks (
  playback_id TEXT PRIMARY KEY,
  reading_session_id TEXT NOT NULL,
  completed_at TEXT NOT NULL,
  FOREIGN KEY (reading_session_id) REFERENCES stu_reading_sessions(reading_session_id)
);

CREATE TABLE IF NOT EXISTS stu_reading_annotations (
  annotation_id TEXT PRIMARY KEY,
  reading_session_id TEXT NOT NULL,
  page_number INTEGER,
  start_offset INTEGER,
  end_offset INTEGER,
  selected_text TEXT NOT NULL,
  annotation_kind TEXT NOT NULL DEFAULT 'unknown_word',
  created_at TEXT NOT NULL,
  FOREIGN KEY (reading_session_id) REFERENCES stu_reading_sessions(reading_session_id),
  UNIQUE (reading_session_id, page_number, start_offset, end_offset, selected_text)
);

CREATE TABLE IF NOT EXISTS stu_pronunciation_assessments (
  assessment_id TEXT PRIMARY KEY,
  reading_session_id TEXT NOT NULL,
  reading_task_id TEXT NOT NULL,
  accuracy_score REAL NOT NULL,
  fluency_score REAL,
  completeness_score REAL,
  pronunciation_score REAL,
  stars INTEGER NOT NULL,
  recognized_text TEXT NOT NULL,
  detail_json TEXT NOT NULL DEFAULT '{}',
  provider TEXT NOT NULL DEFAULT 'azure',
  provider_version TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (reading_session_id) REFERENCES stu_reading_sessions(reading_session_id),
  FOREIGN KEY (reading_task_id) REFERENCES stu_reading_tasks(reading_task_id)
);

CREATE TABLE IF NOT EXISTS stu_reading_request_keys (
  request_key TEXT PRIMARY KEY,
  operation TEXT NOT NULL,
  reading_session_id TEXT NOT NULL,
  response_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (reading_session_id) REFERENCES stu_reading_sessions(reading_session_id)
);

CREATE TABLE IF NOT EXISTS stu_migration_audit (
  migration_id TEXT PRIMARY KEY,
  from_version INTEGER NOT NULL,
  to_version INTEGER NOT NULL,
  status TEXT NOT NULL,
  backup_path TEXT,
  detail_json TEXT NOT NULL DEFAULT '{}',
  applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stu_jobs (
  job_id TEXT PRIMARY KEY,
  job_kind TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  status TEXT NOT NULL,
  progress INTEGER NOT NULL DEFAULT 0,
  safe_error_status TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS stu_mistakes (
  mistake_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  subject TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_ref TEXT NOT NULL,
  question_text TEXT NOT NULL,
  question_hash TEXT NOT NULL,
  textbook_id TEXT,
  section_id TEXT,
  wrong_answer TEXT,
  error_reason TEXT,
  correction_text TEXT,
  status TEXT NOT NULL DEFAULT 'needs_correction',
  attempts INTEGER NOT NULL DEFAULT 1,
  review_count INTEGER NOT NULL DEFAULT 0,
  consecutive_correct INTEGER NOT NULL DEFAULT 0,
  next_review_at TEXT,
  last_seen_at TEXT NOT NULL,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  FOREIGN KEY (section_id) REFERENCES stu_textbook_sections(section_id),
  UNIQUE (student_id, subject, question_hash)
);

CREATE TABLE IF NOT EXISTS stu_wrong_photo_sources (
  upload_id TEXT PRIMARY KEY,
  subject TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  source_path TEXT NOT NULL,
  source_hash TEXT NOT NULL,
  textbook_id TEXT,
  status TEXT NOT NULL DEFAULT 'queued',
  mistake_id TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (textbook_id) REFERENCES stu_textbooks(textbook_id),
  FOREIGN KEY (mistake_id) REFERENCES stu_mistakes(mistake_id)
);

CREATE TABLE IF NOT EXISTS stu_mistake_events (
  event_id TEXT PRIMARY KEY,
  mistake_id TEXT NOT NULL,
  source_type TEXT NOT NULL,
  source_ref TEXT NOT NULL,
  occurred_at TEXT NOT NULL,
  wrong_answer TEXT,
  FOREIGN KEY (mistake_id) REFERENCES stu_mistakes(mistake_id)
);

CREATE TABLE IF NOT EXISTS stu_review_attempts (
  review_id TEXT PRIMARY KEY,
  mistake_id TEXT NOT NULL,
  answer_text TEXT,
  is_correct INTEGER NOT NULL,
  reviewed_at TEXT NOT NULL,
  next_review_at TEXT,
  FOREIGN KEY (mistake_id) REFERENCES stu_mistakes(mistake_id)
);

CREATE TABLE IF NOT EXISTS stu_lesson_sessions (
  session_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  subject TEXT NOT NULL,
  lesson_title TEXT NOT NULL,
  mode TEXT NOT NULL,
  current_page INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'active',
  started_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT
);

CREATE TABLE IF NOT EXISTS stu_lesson_stage_progress (
  student_id TEXT NOT NULL,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  stage_kind TEXT NOT NULL CHECK(stage_kind IN (
    'preview_guide', 'content_explanation', 'textbook_exercise',
    'ai_exercise', 'learning_report'
  )),
  status TEXT NOT NULL CHECK(status IN ('active', 'complete')),
  session_id TEXT,
  started_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT,
  PRIMARY KEY (student_id, textbook_id, lesson_id, stage_kind),
  FOREIGN KEY (student_id) REFERENCES students(student_id),
  FOREIGN KEY (textbook_id, lesson_id) REFERENCES stu_textbook_sections(textbook_id, lesson_id),
  FOREIGN KEY (session_id) REFERENCES stu_lesson_sessions(session_id)
);

CREATE TABLE IF NOT EXISTS stu_lesson_preview_evidence (
  student_id TEXT NOT NULL,
  textbook_id TEXT NOT NULL,
  lesson_id TEXT NOT NULL,
  evidence_json TEXT NOT NULL DEFAULT '[]',
  diagnostic_summary TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL,
  completed_at TEXT,
  PRIMARY KEY (student_id, textbook_id, lesson_id),
  FOREIGN KEY (student_id) REFERENCES students(student_id),
  FOREIGN KEY (textbook_id, lesson_id) REFERENCES stu_textbook_sections(textbook_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS stu_conversation_turns (
  turn_id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL,
  client_turn_id TEXT NOT NULL,
  role TEXT NOT NULL,
  text_content TEXT NOT NULL,
  page_number INTEGER,
  answer_status TEXT NOT NULL DEFAULT 'unknown',
  created_at TEXT NOT NULL,
  FOREIGN KEY (session_id) REFERENCES stu_lesson_sessions(session_id),
  UNIQUE (session_id, client_turn_id, role)
);

CREATE TABLE IF NOT EXISTS stu_mastery_reports (
  report_id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL UNIQUE,
  report_json TEXT NOT NULL,
  generated_at TEXT NOT NULL,
  FOREIGN KEY (session_id) REFERENCES stu_lesson_sessions(session_id)
);
