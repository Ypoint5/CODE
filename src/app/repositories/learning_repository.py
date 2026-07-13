"""Canonical reads and writes for the three STU workspaces."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.db.connection import connect_database, initialize_database, transaction


LOCAL_STUDENT_ID = "local-student"
LESSON_STAGE_ORDER = (
    "preview_guide",
    "content_explanation",
    "textbook_exercise",
    "ai_exercise",
    "learning_report",
)
LESSON_WORKSPACE_STAGE_ORDERS = {
    "teaching": ("preview_guide", "content_explanation"),
    "assessment": ("textbook_exercise", "ai_exercise"),
    "report": ("learning_report",),
}
LESSON_STAGE_WORKSPACE = {
    stage_kind: workspace
    for workspace, stage_kinds in LESSON_WORKSPACE_STAGE_ORDERS.items()
    for stage_kind in stage_kinds
}
PREVIEW_REQUIRED_EVIDENCE_KEYS = (
    "material_engaged",
    "prior_knowledge",
    "initial_understanding",
    "uncertainty",
)
PREVIEW_EVIDENCE_KEYS = PREVIEW_REQUIRED_EVIDENCE_KEYS + ("reading_attempted",)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dict(row) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def _hash_text(value: str) -> str:
    normalized = " ".join(value.casefold().split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _complete_session_in_connection(connection, session_id: str, now: str) -> None:
    connection.execute(
        "UPDATE stu_lesson_sessions SET status='complete', completed_at=?, updated_at=? WHERE session_id=?",
        (now, now, session_id),
    )
    counts = connection.execute(
        """SELECT COUNT(*) AS turn_count,
        SUM(CASE WHEN role='student' THEN 1 ELSE 0 END) AS answer_count,
        SUM(CASE WHEN role='student' AND answer_status='incorrect' THEN 1 ELSE 0 END) AS incorrect_count
        FROM stu_conversation_turns WHERE session_id=?""",
        (session_id,),
    ).fetchone()
    report = {
        "turn_count": int(counts["turn_count"] or 0),
        "answer_count": int(counts["answer_count"] or 0),
        "incorrect_count": int(counts["incorrect_count"] or 0),
        "data_status": "observed",
    }
    connection.execute(
        """INSERT INTO stu_mastery_reports(report_id, session_id, report_json, generated_at)
        VALUES(?, ?, ?, ?) ON CONFLICT(session_id) DO UPDATE SET
        report_json=excluded.report_json, generated_at=excluded.generated_at""",
        (f"report:{session_id}", session_id, json.dumps(report, ensure_ascii=False), now),
    )


class LearningRepository:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        initialize_database(db_path)

    def textbook_exists(self, textbook_id: str) -> bool:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT 1 FROM stu_textbooks WHERE textbook_id = ?",
                (textbook_id,),
            ).fetchone()
        return row is not None

    def upsert_textbook(
        self,
        *,
        textbook_id: str,
        title: str,
        subject: str,
        source_path: str,
        content_hash: str,
        status: str,
        uploaded_at: str,
        sections: list[dict[str, Any]],
    ) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_textbooks(textbook_id, title, subject, source_path, content_hash, status, uploaded_at)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(textbook_id) DO UPDATE SET
                  title=excluded.title, subject=excluded.subject, source_path=excluded.source_path,
                  content_hash=excluded.content_hash, status=excluded.status
                """,
                (textbook_id, title, subject, source_path, content_hash, status, uploaded_at),
            )
            for section in sections:
                connection.execute(
                    """
                    INSERT INTO stu_textbook_sections(
                      section_id, textbook_id, lesson_id, title, page_start, page_end,
                      display_order, pdf_path, content_excerpt, content_hash
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(section_id) DO UPDATE SET
                      title=excluded.title, page_start=excluded.page_start, page_end=excluded.page_end,
                      display_order=excluded.display_order, pdf_path=excluded.pdf_path,
                      content_excerpt=excluded.content_excerpt, content_hash=excluded.content_hash
                    """,
                    (
                        section["section_id"], textbook_id, section["lesson_id"], section["title"],
                        section["page_start"], section["page_end"], section["display_order"],
                        section["pdf_path"], section.get("content_excerpt", ""), section.get("content_hash", ""),
                    ),
                )

    def list_textbooks(self) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """
                SELECT t.*, COUNT(s.section_id) AS section_count
                FROM stu_textbooks t LEFT JOIN stu_textbook_sections s ON s.textbook_id=t.textbook_id
                GROUP BY t.textbook_id ORDER BY t.uploaded_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_textbook(self, textbook_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute("SELECT * FROM stu_textbooks WHERE textbook_id=?", (textbook_id,)).fetchone()
        return _dict(row)

    def update_textbook_manifest_state(
        self,
        *,
        textbook_id: str,
        title: str,
        subject: str,
        source_path: str,
        content_hash: str,
        status: str,
    ) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                """UPDATE stu_textbooks SET title=?, subject=?, source_path=?, content_hash=?, status=?
                WHERE textbook_id=?""",
                (title, subject, source_path, content_hash, status, textbook_id),
            )

    def upsert_textbook_split_validation(
        self,
        *,
        textbook_id: str,
        validator_version: str,
        source_fingerprint: str,
        status: str,
        report: dict[str, Any],
        validated_at: str,
    ) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                """INSERT INTO stu_textbook_split_validations(
                textbook_id, validator_version, source_fingerprint, status, report_json, validated_at
                ) VALUES(?, ?, ?, ?, ?, ?)
                ON CONFLICT(textbook_id, validator_version) DO UPDATE SET
                  source_fingerprint=excluded.source_fingerprint,
                  status=excluded.status,
                  report_json=excluded.report_json,
                  validated_at=excluded.validated_at""",
                (
                    textbook_id, validator_version, source_fingerprint, status,
                    json.dumps(report, ensure_ascii=False, sort_keys=True), validated_at,
                ),
            )

    def upsert_textbook_metadata(
        self,
        *,
        textbook_id: str,
        subject: str,
        grade_level: str,
        school_stage: str,
        publisher: str,
        edition: str,
        volume: str,
        general_teaching_mode: str,
        confidence: float,
        status: str,
        evidence: dict[str, Any] | list[Any] | tuple[Any, ...],
    ) -> None:
        now = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_textbook_metadata(
                  textbook_id, subject, grade_level, school_stage, publisher, edition,
                  volume, general_teaching_mode, confidence, status, evidence_json, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(textbook_id) DO UPDATE SET
                  subject=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.subject ELSE excluded.subject END,
                  grade_level=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.grade_level ELSE excluded.grade_level END,
                  school_stage=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.school_stage ELSE excluded.school_stage END,
                  publisher=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.publisher ELSE excluded.publisher END,
                  edition=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.edition ELSE excluded.edition END,
                  volume=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.volume ELSE excluded.volume END,
                  general_teaching_mode=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.general_teaching_mode ELSE excluded.general_teaching_mode END,
                  confidence=MAX(stu_textbook_metadata.confidence, excluded.confidence),
                  status=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.status ELSE excluded.status END,
                  evidence_json=CASE WHEN stu_textbook_metadata.status='confirmed' AND excluded.confidence < stu_textbook_metadata.confidence THEN stu_textbook_metadata.evidence_json ELSE excluded.evidence_json END,
                  updated_at=excluded.updated_at
                """,
                (
                    textbook_id, subject, grade_level, school_stage, publisher, edition,
                    volume, general_teaching_mode, float(confidence), status,
                    json.dumps(evidence, ensure_ascii=False), now,
                ),
            )

    def get_textbook_metadata(self, textbook_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM stu_textbook_metadata WHERE textbook_id=?",
                (textbook_id,),
            ).fetchone()
        result = _dict(row)
        if result is not None:
            result["evidence"] = json.loads(str(result.pop("evidence_json")))
        return result

    def list_sections(self, textbook_id: str) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM stu_textbook_sections WHERE textbook_id=? ORDER BY display_order",
                (textbook_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def create_exam_paper(
        self,
        *,
        exam_paper_id: str,
        textbook_id: str,
        exam_name: str,
        subject: str,
        exam_year: int | None,
        region: str,
        source_path: str,
        name_status: str = "filename",
        name_evidence: str = "",
        year_status: str = "unknown",
        year_evidence: str = "",
    ) -> str:
        source_hash = hashlib.sha256(Path(source_path).read_bytes()).hexdigest()
        now = utc_now()
        with transaction(self.db_path) as connection:
            existing = connection.execute(
                "SELECT exam_paper_id FROM stu_exam_papers WHERE textbook_id=? AND source_hash=?",
                (textbook_id, source_hash),
            ).fetchone()
            if existing:
                return str(existing["exam_paper_id"])
            connection.execute(
                """
                INSERT INTO stu_exam_papers(
                  exam_paper_id, textbook_id, exam_name, subject, exam_year, region,
                  name_status, name_evidence, year_status, year_evidence,
                  source_path, source_hash, status, created_at, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'queued', ?, ?)
                """,
                (
                    exam_paper_id, textbook_id, exam_name, subject, exam_year, region,
                    name_status, name_evidence, year_status, year_evidence,
                    source_path, source_hash, now, now,
                ),
            )
        return exam_paper_id

    def update_exam_metadata(
        self,
        exam_paper_id: str,
        *,
        exam_name: str | None = None,
        exam_year: int | None = None,
        name_status: str = "detected",
        name_evidence: str = "",
        year_status: str = "unknown",
        year_evidence: str = "",
    ) -> dict[str, Any]:
        with transaction(self.db_path) as connection:
            current = connection.execute(
                "SELECT * FROM stu_exam_papers WHERE exam_paper_id=?", (exam_paper_id,)
            ).fetchone()
            if current is None:
                raise ValueError("Exam paper not found")
            stored_name_status = str(current["name_status"])
            stored_year_status = str(current["year_status"])
            next_name = str(current["exam_name"])
            next_name_status = stored_name_status
            next_name_evidence = str(current["name_evidence"])
            if exam_name and (
                stored_name_status != "manual_confirmed" or name_status == "manual_confirmed"
            ):
                next_name = exam_name.strip()[:240]
                next_name_status = name_status
                next_name_evidence = name_evidence[:1200]
            next_year = current["exam_year"]
            next_year_status = stored_year_status
            next_year_evidence = str(current["year_evidence"])
            if exam_year is not None and (
                year_status == "manual_confirmed"
                or (stored_year_status != "manual_confirmed" and year_status == "detected")
            ):
                next_year = exam_year
                next_year_status = year_status
                next_year_evidence = year_evidence[:1200]
            connection.execute(
                """UPDATE stu_exam_papers SET exam_name=?, exam_year=?, name_status=?, name_evidence=?,
                year_status=?, year_evidence=?, updated_at=? WHERE exam_paper_id=?""",
                (
                    next_name, next_year, next_name_status, next_name_evidence,
                    next_year_status, next_year_evidence, utc_now(), exam_paper_id,
                ),
            )
        return self.get_exam_paper(exam_paper_id) or {}

    def update_exam_status(self, exam_paper_id: str, status: str, total_score: float | None = None) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                "UPDATE stu_exam_papers SET status=?, total_score=COALESCE(?, total_score), updated_at=? WHERE exam_paper_id=?",
                (status, total_score, utc_now(), exam_paper_id),
            )

    def list_exam_papers(self) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """
                SELECT p.*, t.title AS textbook_title,
                  (SELECT COUNT(*) FROM stu_exam_questions q WHERE q.exam_paper_id=p.exam_paper_id) AS question_count,
                  (SELECT COUNT(*) FROM stu_exam_mappings m JOIN stu_exam_questions q ON q.question_id=m.question_id
                   WHERE q.exam_paper_id=p.exam_paper_id AND m.status='validated_auto') AS mapped_count
                FROM stu_exam_papers p JOIN stu_textbooks t ON t.textbook_id=p.textbook_id
                ORDER BY p.created_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def get_exam_paper(self, exam_paper_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                """SELECT p.*, t.title AS textbook_title FROM stu_exam_papers p
                JOIN stu_textbooks t ON t.textbook_id=p.textbook_id WHERE p.exam_paper_id=?""",
                (exam_paper_id,),
            ).fetchone()
        return _dict(row)

    def upsert_exam_page(self, exam_paper_id: str, page: dict[str, Any]) -> None:
        page_id = f"{exam_paper_id}:page:{page['page_number']}"
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_exam_pages(page_id, exam_paper_id, page_number, extracted_text, extraction_method, confidence, page_image_path)
                VALUES(?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(page_id) DO UPDATE SET extracted_text=excluded.extracted_text,
                  extraction_method=excluded.extraction_method, confidence=excluded.confidence,
                  page_image_path=excluded.page_image_path
                """,
                (page_id, exam_paper_id, page["page_number"], page["text"], page["method"], page["confidence"], page.get("image_path")),
            )

    def upsert_exam_question(self, exam_paper_id: str, question: dict[str, Any]) -> str:
        identity = f"{exam_paper_id}:{question['page_number']}:{question['question_index']}"
        question_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:28]
        question_hash = _hash_text(question["question_text"])
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_exam_questions(
                  question_id, exam_paper_id, question_index, page_number, question_text,
                  question_hash, score_points, score_evidence, extraction_confidence, status
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(question_id) DO UPDATE SET question_text=excluded.question_text,
                  question_hash=excluded.question_hash, score_points=excluded.score_points,
                  score_evidence=excluded.score_evidence, extraction_confidence=excluded.extraction_confidence,
                  status=excluded.status
                """,
                (
                    question_id, exam_paper_id, question["question_index"], question["page_number"],
                    question["question_text"], question_hash, question.get("score_points"),
                    question.get("score_evidence"), question.get("confidence", 0), question.get("status", "extracted"),
                ),
            )
        return question_id

    def list_exam_questions(self, exam_paper_id: str) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """
                SELECT q.*, m.section_id, m.confidence AS mapping_confidence, m.evidence_text AS mapping_evidence,
                  m.status AS mapping_status, s.title AS section_title
                FROM stu_exam_questions q
                LEFT JOIN stu_exam_mappings m ON m.question_id=q.question_id
                LEFT JOIN stu_textbook_sections s ON s.section_id=m.section_id
                WHERE q.exam_paper_id=? ORDER BY q.page_number, CAST(q.question_index AS INTEGER), q.question_index
                """,
                (exam_paper_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def upsert_exam_mapping(self, question_id: str, mapping: dict[str, Any]) -> None:
        mapping_id = f"mapping:{question_id}"
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_exam_mappings(mapping_id, question_id, section_id, model_name, confidence, evidence_text, status, created_at)
                VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(mapping_id) DO UPDATE SET section_id=excluded.section_id,
                  model_name=excluded.model_name, confidence=excluded.confidence,
                  evidence_text=excluded.evidence_text, status=excluded.status, created_at=excluded.created_at
                """,
                (
                    mapping_id, question_id, mapping.get("section_id"), mapping.get("model_name"),
                    mapping.get("confidence", 0), mapping.get("evidence_text", ""), mapping["status"], utc_now(),
                ),
            )

    def append_weight_snapshot(self, textbook_id: str, rows: list[dict[str, Any]], calculation_version: str) -> str:
        source_payload = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        source_hash = hashlib.sha256(source_payload.encode("utf-8")).hexdigest()
        batch_identity = f"{textbook_id}:{calculation_version}:{source_hash}"
        batch_id = hashlib.sha256(batch_identity.encode("utf-8")).hexdigest()[:32]
        generated_at = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                """INSERT INTO stu_exam_weight_batches(
                batch_id, textbook_id, calculation_version, source_hash, status, row_count, generated_at
                ) VALUES(?, ?, ?, ?, 'complete', ?, ?)
                ON CONFLICT(textbook_id, calculation_version, source_hash) DO NOTHING""",
                (batch_id, textbook_id, calculation_version, source_hash, len(rows), generated_at),
            )
            for row in rows:
                identity = f"{batch_id}:{row['section_id']}"
                snapshot_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
                connection.execute(
                    """
                    INSERT INTO stu_exam_weight_snapshots(
                      snapshot_id, textbook_id, section_id, calculation_version, raw_score,
                      normalized_weight, star_level, evidence_json, generated_at, batch_id
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(snapshot_id) DO NOTHING
                    """,
                    (
                        snapshot_id, textbook_id, row["section_id"], calculation_version,
                        row["raw_score"], row["normalized_weight"], row["star_level"],
                        json.dumps(row["evidence"], ensure_ascii=False), generated_at, batch_id,
                    ),
                )
        return batch_id

    def weight_evidence_rows(self, textbook_id: str) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """
                SELECT m.section_id, q.question_id, q.question_index, q.page_number, q.score_points,
                  q.score_evidence, p.exam_paper_id, p.exam_name, p.exam_year
                FROM stu_exam_mappings m
                JOIN stu_exam_questions q ON q.question_id=m.question_id
                JOIN stu_exam_papers p ON p.exam_paper_id=q.exam_paper_id
                WHERE p.textbook_id=? AND p.exam_year IS NOT NULL
                  AND m.status='validated_auto' AND q.score_points IS NOT NULL
                ORDER BY p.exam_year DESC, p.exam_paper_id, q.page_number, q.question_index
                """,
                (textbook_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def latest_weights(self, textbook_id: str | None = None) -> list[dict[str, Any]]:
        params: tuple[Any, ...] = ()
        where = ""
        if textbook_id:
            where = "WHERE w.textbook_id=?"
            params = (textbook_id,)
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                f"""
                SELECT w.*, s.title AS section_title, t.title AS textbook_title
                FROM stu_exam_weight_snapshots w
                JOIN stu_textbook_sections s ON s.section_id=w.section_id
                JOIN stu_textbooks t ON t.textbook_id=w.textbook_id
                JOIN stu_exam_weight_batches b ON b.batch_id=w.batch_id AND b.status='complete'
                JOIN (
                  SELECT textbook_id, MAX(generated_at) AS generated_at
                  FROM stu_exam_weight_batches WHERE status='complete' GROUP BY textbook_id
                ) latest ON latest.textbook_id=b.textbook_id AND latest.generated_at=b.generated_at
                {where}
                ORDER BY w.star_level DESC, w.normalized_weight DESC, s.display_order
                """,
                params,
            ).fetchall()
            if not rows:
                rows = connection.execute(
                    f"""
                    SELECT w.*, s.title AS section_title, t.title AS textbook_title
                    FROM stu_exam_weight_snapshots w
                    JOIN stu_textbook_sections s ON s.section_id=w.section_id
                    JOIN stu_textbooks t ON t.textbook_id=w.textbook_id
                    JOIN (
                      SELECT textbook_id, section_id, MAX(generated_at) AS generated_at
                      FROM stu_exam_weight_snapshots WHERE batch_id IS NULL
                      GROUP BY textbook_id, section_id
                    ) latest ON latest.textbook_id=w.textbook_id
                      AND latest.section_id=w.section_id AND latest.generated_at=w.generated_at
                    {where}
                    ORDER BY w.star_level DESC, w.normalized_weight DESC, s.display_order
                    """,
                    params,
                ).fetchall()
        result = [dict(row) for row in rows]
        for row in result:
            row["evidence"] = json.loads(row.pop("evidence_json"))
        return result

    def create_job(self, job_kind: str, entity_id: str) -> str:
        job_id = str(uuid.uuid4())
        now = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO stu_jobs(job_id, job_kind, entity_id, status, progress, created_at, updated_at) VALUES(?, ?, ?, 'queued', 0, ?, ?)",
                (job_id, job_kind, entity_id, now, now),
            )
        return job_id

    def update_job(self, job_id: str, *, status: str, progress: int, safe_error_status: str | None = None) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                "UPDATE stu_jobs SET status=?, progress=?, safe_error_status=?, updated_at=? WHERE job_id=?",
                (status, max(0, min(progress, 100)), safe_error_status, utc_now(), job_id),
            )

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute("SELECT * FROM stu_jobs WHERE job_id=?", (job_id,)).fetchone()
        return _dict(row)

    def find_latest_job(self, job_kind: str, entity_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM stu_jobs WHERE job_kind=? AND entity_id=? ORDER BY created_at DESC LIMIT 1",
                (job_kind, entity_id),
            ).fetchone()
        return _dict(row)

    def list_recoverable_jobs(self) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM stu_jobs WHERE status IN ('queued', 'extracting', 'mapping') ORDER BY created_at"
            ).fetchall()
        return [dict(row) for row in rows]

    def record_mistake(
        self,
        *,
        subject: str,
        occurred_at: str,
        source_type: str,
        source_ref: str,
        question_text: str,
        wrong_answer: str = "",
        error_reason: str = "",
        textbook_id: str | None = None,
        section_id: str | None = None,
    ) -> str:
        question_hash = _hash_text(question_text)
        mistake_id = hashlib.sha256(f"{LOCAL_STUDENT_ID}:{subject}:{question_hash}".encode("utf-8")).hexdigest()[:28]
        event_id = hashlib.sha256(f"{mistake_id}:{source_type}:{source_ref}".encode("utf-8")).hexdigest()[:28]
        now = utc_now()
        next_review = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        with transaction(self.db_path) as connection:
            existing = connection.execute("SELECT 1 FROM stu_mistakes WHERE mistake_id=?", (mistake_id,)).fetchone()
            if existing:
                pass
            else:
                connection.execute(
                    """
                    INSERT INTO stu_mistakes(
                      mistake_id, student_id, subject, occurred_at, source_type, source_ref,
                      question_text, question_hash, textbook_id, section_id, wrong_answer,
                      error_reason, status, next_review_at, last_seen_at
                    ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'needs_correction', ?, ?)
                    """,
                    (mistake_id, LOCAL_STUDENT_ID, subject, occurred_at, source_type, source_ref, question_text, question_hash, textbook_id, section_id, wrong_answer, error_reason, next_review, now),
                )
            inserted_event = connection.execute(
                "INSERT OR IGNORE INTO stu_mistake_events(event_id, mistake_id, source_type, source_ref, occurred_at, wrong_answer) VALUES(?, ?, ?, ?, ?, ?)",
                (event_id, mistake_id, source_type, source_ref, occurred_at, wrong_answer),
            ).rowcount
            if existing:
                connection.execute(
                    """
                    UPDATE stu_mistakes SET occurred_at=?, source_type=?, source_ref=?, wrong_answer=?,
                      error_reason=?, textbook_id=COALESCE(?, textbook_id), section_id=COALESCE(?, section_id),
                      status='needs_correction', attempts=attempts+?, consecutive_correct=0,
                      next_review_at=?, last_seen_at=? WHERE mistake_id=?
                    """,
                    (occurred_at, source_type, source_ref, wrong_answer, error_reason, textbook_id, section_id, inserted_event, next_review, now, mistake_id),
                )
        return mistake_id

    def upsert_wrong_photo_source(
        self,
        *,
        upload_id: str,
        subject: str,
        occurred_at: str,
        source_path: str,
        textbook_id: str | None,
    ) -> None:
        source_hash = hashlib.sha256(Path(source_path).read_bytes()).hexdigest()
        now = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_wrong_photo_sources(
                  upload_id, subject, occurred_at, source_path, source_hash, textbook_id,
                  status, created_at, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, 'queued', ?, ?)
                ON CONFLICT(upload_id) DO UPDATE SET subject=excluded.subject,
                  occurred_at=excluded.occurred_at, textbook_id=excluded.textbook_id, updated_at=excluded.updated_at
                """,
                (upload_id, subject, occurred_at, source_path, source_hash, textbook_id, now, now),
            )

    def get_wrong_photo_source(self, upload_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute("SELECT * FROM stu_wrong_photo_sources WHERE upload_id=?", (upload_id,)).fetchone()
        return _dict(row)

    def update_wrong_photo_source(self, upload_id: str, status: str, mistake_id: str | None = None) -> None:
        with transaction(self.db_path) as connection:
            connection.execute(
                "UPDATE stu_wrong_photo_sources SET status=?, mistake_id=COALESCE(?, mistake_id), updated_at=? WHERE upload_id=?",
                (status, mistake_id, utc_now(), upload_id),
            )

    def list_mistakes(self, filters: dict[str, str] | None = None) -> list[dict[str, Any]]:
        filters = filters or {}
        clauses = ["m.student_id=?"]
        params: list[Any] = [LOCAL_STUDENT_ID]
        for key in ("subject", "source_type", "status", "section_id"):
            if filters.get(key):
                clauses.append(f"m.{key}=?")
                params.append(filters[key])
        if filters.get("month"):
            clauses.append("substr(m.occurred_at, 1, 7)=?")
            params.append(filters["month"])
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                f"""
                SELECT m.*, s.title AS section_title FROM stu_mistakes m
                LEFT JOIN stu_textbook_sections s ON s.section_id=m.section_id
                WHERE {' AND '.join(clauses)} ORDER BY m.occurred_at DESC, m.last_seen_at DESC
                """,
                tuple(params),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_mistake(self, mistake_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                """SELECT m.*, s.title AS section_title FROM stu_mistakes m
                LEFT JOIN stu_textbook_sections s ON s.section_id=m.section_id WHERE m.mistake_id=?""",
                (mistake_id,),
            ).fetchone()
        return _dict(row)

    def list_due_mistakes(self, limit: int = 20) -> list[dict[str, Any]]:
        now = utc_now()
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """
                SELECT * FROM stu_mistakes WHERE student_id=? AND status!='mastered'
                  AND (next_review_at IS NULL OR next_review_at<=?)
                ORDER BY next_review_at, attempts DESC LIMIT ?
                """,
                (LOCAL_STUDENT_ID, now, limit),
            ).fetchall()
        return [dict(row) for row in rows]

    def record_review(self, mistake_id: str, answer_text: str, is_correct: bool) -> dict[str, Any]:
        mistake = self.get_mistake(mistake_id)
        if mistake is None:
            raise ValueError("Mistake not found")
        now_dt = datetime.now(timezone.utc)
        review_count = int(mistake["review_count"]) + 1
        consecutive = int(mistake["consecutive_correct"]) + 1 if is_correct else 0
        if is_correct and consecutive >= 2:
            status = "mastered"
            next_review_at = None
        elif is_correct:
            status = "reviewing"
            intervals = (3, 7, 14, 30)
            interval = intervals[min(review_count - 1, len(intervals) - 1)]
            next_review_at = (now_dt + timedelta(days=interval)).isoformat()
        else:
            status = "reviewing"
            next_review_at = (now_dt + timedelta(days=1)).isoformat()
        review_id = str(uuid.uuid4())
        with transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO stu_review_attempts(review_id, mistake_id, answer_text, is_correct, reviewed_at, next_review_at) VALUES(?, ?, ?, ?, ?, ?)",
                (review_id, mistake_id, answer_text, int(is_correct), now_dt.isoformat(), next_review_at),
            )
            connection.execute(
                """UPDATE stu_mistakes SET review_count=?, consecutive_correct=?, status=?, next_review_at=?,
                correction_text=CASE WHEN ? THEN ? ELSE correction_text END, last_seen_at=? WHERE mistake_id=?""",
                (review_count, consecutive, status, next_review_at, int(is_correct), answer_text, now_dt.isoformat(), mistake_id),
            )
        return self.get_mistake(mistake_id) or {}

    def mark_lesson_stage_active(
        self,
        *,
        textbook_id: str,
        lesson_id: str,
        stage_kind: str,
        session_id: str,
    ) -> None:
        if stage_kind not in LESSON_STAGE_ORDER:
            raise ValueError("Unsupported lesson stage")
        now = utc_now()
        with transaction(self.db_path) as connection:
            workspace = LESSON_STAGE_WORKSPACE[stage_kind]
            current_stage = self._current_workspace_stage_in_connection(
                connection, textbook_id, lesson_id, workspace
            )
            existing = connection.execute(
                """SELECT status FROM stu_lesson_stage_progress
                WHERE student_id=? AND textbook_id=? AND lesson_id=? AND stage_kind=?""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id, stage_kind),
            ).fetchone()
            if stage_kind != current_stage and not (existing and existing["status"] == "complete"):
                raise ValueError(f"Lesson stage is locked; current stage is {current_stage}")
            connection.execute(
                """
                INSERT INTO stu_lesson_stage_progress(
                  student_id, textbook_id, lesson_id, stage_kind, status,
                  session_id, started_at, updated_at, completed_at
                ) VALUES(?, ?, ?, ?, 'active', ?, ?, ?, NULL)
                ON CONFLICT(student_id, textbook_id, lesson_id, stage_kind) DO UPDATE SET
                  status=CASE WHEN stu_lesson_stage_progress.status='complete' THEN 'complete' ELSE 'active' END,
                  session_id=COALESCE(stu_lesson_stage_progress.session_id, excluded.session_id),
                  updated_at=excluded.updated_at
                """,
                (LOCAL_STUDENT_ID, textbook_id, lesson_id, stage_kind, session_id, now, now),
            )

    def complete_lesson_stage(
        self,
        *,
        textbook_id: str,
        lesson_id: str,
        stage_kind: str,
        session_id: str,
    ) -> dict[str, Any]:
        if stage_kind not in LESSON_STAGE_ORDER:
            raise ValueError("Unsupported lesson stage")
        now = utc_now()
        with transaction(self.db_path) as connection:
            workspace = LESSON_STAGE_WORKSPACE[stage_kind]
            current_stage = self._current_workspace_stage_in_connection(
                connection, textbook_id, lesson_id, workspace
            )
            existing = connection.execute(
                """SELECT status FROM stu_lesson_stage_progress
                WHERE student_id=? AND textbook_id=? AND lesson_id=? AND stage_kind=?""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id, stage_kind),
            ).fetchone()
            if stage_kind != current_stage and not (existing and existing["status"] == "complete"):
                raise ValueError(f"Lesson stage is locked; current stage is {current_stage}")
            self._upsert_completed_stage(
                connection,
                textbook_id=textbook_id,
                lesson_id=lesson_id,
                stage_kind=stage_kind,
                session_id=session_id,
                now=now,
            )
            if stage_kind == "ai_exercise":
                self._upsert_completed_stage(
                    connection,
                    textbook_id=textbook_id,
                    lesson_id=lesson_id,
                    stage_kind="learning_report",
                    session_id=session_id,
                    now=now,
                )
            completed_rows = connection.execute(
                """SELECT stage_kind FROM stu_lesson_stage_progress
                WHERE student_id=? AND textbook_id=? AND lesson_id=? AND status='complete'""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id),
            ).fetchall()
            completed = {str(row["stage_kind"]) for row in completed_rows}
            next_stage_kind = {
                "preview_guide": "content_explanation",
                "content_explanation": "textbook_exercise",
                "textbook_exercise": "ai_exercise",
                "ai_exercise": "learning_report",
                "learning_report": "",
            }[stage_kind]
            lesson_complete = all(kind in completed for kind in LESSON_STAGE_ORDER)
            if lesson_complete:
                next_stage_kind = ""
                _complete_session_in_connection(connection, session_id, now)
        return {
            "stage_complete": True,
            "next_stage_kind": next_stage_kind,
            "lesson_complete": lesson_complete,
        }

    @staticmethod
    def _current_stage_in_connection(connection, textbook_id: str, lesson_id: str) -> str:
        rows = connection.execute(
            """SELECT stage_kind, status FROM stu_lesson_stage_progress
            WHERE student_id=? AND textbook_id=? AND lesson_id=?""",
            (LOCAL_STUDENT_ID, textbook_id, lesson_id),
        ).fetchall()
        complete = {str(row["stage_kind"]) for row in rows if row["status"] == "complete"}
        return next((kind for kind in LESSON_STAGE_ORDER if kind not in complete), "")

    def current_lesson_stage(self, textbook_id: str, lesson_id: str) -> str:
        with connect_database(self.db_path) as connection:
            return self._current_stage_in_connection(connection, textbook_id, lesson_id)

    @staticmethod
    def _current_workspace_stage_in_connection(
        connection,
        textbook_id: str,
        lesson_id: str,
        workspace: str,
    ) -> str:
        if workspace not in LESSON_WORKSPACE_STAGE_ORDERS:
            raise ValueError("Unsupported lesson workspace")
        rows = connection.execute(
            """SELECT stage_kind, status FROM stu_lesson_stage_progress
            WHERE student_id=? AND textbook_id=? AND lesson_id=?""",
            (LOCAL_STUDENT_ID, textbook_id, lesson_id),
        ).fetchall()
        complete = {str(row["stage_kind"]) for row in rows if row["status"] == "complete"}
        return next(
            (kind for kind in LESSON_WORKSPACE_STAGE_ORDERS[workspace] if kind not in complete),
            "",
        )

    def current_workspace_stage(self, textbook_id: str, lesson_id: str, workspace: str) -> str:
        with connect_database(self.db_path) as connection:
            return self._current_workspace_stage_in_connection(
                connection, textbook_id, lesson_id, workspace
            )

    def upsert_preview_evidence(
        self,
        *,
        textbook_id: str,
        lesson_id: str,
        evidence_keys: tuple[str, ...],
        diagnostic_summary: str,
    ) -> dict[str, Any]:
        allowed = {key for key in evidence_keys if key in PREVIEW_EVIDENCE_KEYS}
        now = utc_now()
        with transaction(self.db_path) as connection:
            existing = connection.execute(
                """SELECT evidence_json, diagnostic_summary FROM stu_lesson_preview_evidence
                WHERE student_id=? AND textbook_id=? AND lesson_id=?""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id),
            ).fetchone()
            previous = set(json.loads(str(existing["evidence_json"]))) if existing else set()
            merged = [key for key in PREVIEW_EVIDENCE_KEYS if key in previous | allowed]
            complete = all(key in merged for key in PREVIEW_REQUIRED_EVIDENCE_KEYS)
            summaries = [str(existing["diagnostic_summary"])] if existing and existing["diagnostic_summary"] else []
            if diagnostic_summary.strip() and diagnostic_summary.strip() not in summaries:
                summaries.append(diagnostic_summary.strip()[:1200])
            connection.execute(
                """
                INSERT INTO stu_lesson_preview_evidence(
                  student_id, textbook_id, lesson_id, evidence_json,
                  diagnostic_summary, updated_at, completed_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, textbook_id, lesson_id) DO UPDATE SET
                  evidence_json=excluded.evidence_json,
                  diagnostic_summary=excluded.diagnostic_summary,
                  updated_at=excluded.updated_at,
                  completed_at=COALESCE(stu_lesson_preview_evidence.completed_at, excluded.completed_at)
                """,
                (
                    LOCAL_STUDENT_ID, textbook_id, lesson_id,
                    json.dumps(merged), "\n".join(summaries), now, now if complete else None,
                ),
            )
        return self.get_preview_evidence(textbook_id, lesson_id) or {}

    def get_preview_evidence(self, textbook_id: str, lesson_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                """SELECT * FROM stu_lesson_preview_evidence
                WHERE student_id=? AND textbook_id=? AND lesson_id=?""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id),
            ).fetchone()
        result = _dict(row)
        if result is not None:
            result["evidence_keys"] = tuple(json.loads(str(result.pop("evidence_json"))))
            result["complete"] = result["completed_at"] is not None
        return result

    def create_reading_task(
        self,
        *,
        textbook_id: str,
        lesson_id: str,
        page_number: int,
        reading_mode: str,
        language: str,
        target_text: str,
        prompt_version: str,
    ) -> dict[str, Any]:
        target_hash = _hash_text(target_text)
        identity = f"{LOCAL_STUDENT_ID}:{textbook_id}:{lesson_id}:{page_number}:{target_hash}"
        task_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
        with transaction(self.db_path) as connection:
            connection.execute(
                """INSERT INTO stu_reading_tasks(
                reading_task_id, student_id, textbook_id, lesson_id, page_number,
                reading_mode, language, target_text, target_text_hash, prompt_version, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, textbook_id, lesson_id, page_number, target_text_hash)
                DO UPDATE SET reading_mode=excluded.reading_mode, language=excluded.language,
                  prompt_version=excluded.prompt_version""",
                (
                    task_id, LOCAL_STUDENT_ID, textbook_id, lesson_id, page_number,
                    reading_mode, language, target_text, target_hash, prompt_version, utc_now(),
                ),
            )
        return self.get_reading_task(task_id) or {}

    def get_reading_task(self, reading_task_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM stu_reading_tasks WHERE reading_task_id=? AND student_id=?",
                (reading_task_id, LOCAL_STUDENT_ID),
            ).fetchone()
        return _dict(row)

    def record_reading_attempt(
        self,
        *,
        reading_task_id: str,
        transcript: str,
        transcript_confidence: float | None,
        match_ratio: float | None,
        match_status: str,
        differences: tuple[str, ...],
        recognition_source: str,
        matcher_version: str,
    ) -> dict[str, Any]:
        task = self.get_reading_task(reading_task_id)
        if task is None:
            raise ValueError("Reading task not found")
        attempt_id = str(uuid.uuid4())
        created_at = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                """INSERT INTO stu_reading_attempts(
                reading_attempt_id, reading_task_id, transcript, transcript_confidence,
                match_ratio, match_status, differences_json, recognition_source,
                matcher_version, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    attempt_id, reading_task_id, transcript, transcript_confidence,
                    match_ratio, match_status, json.dumps(differences, ensure_ascii=False),
                    recognition_source, matcher_version, created_at,
                ),
            )
        self.upsert_preview_evidence(
            textbook_id=str(task["textbook_id"]),
            lesson_id=str(task["lesson_id"]),
            evidence_keys=("reading_attempted",),
            diagnostic_summary="",
        )
        return {
            "reading_attempt_id": attempt_id,
            "reading_task_id": reading_task_id,
            "transcript": transcript,
            "transcript_confidence": transcript_confidence,
            "match_ratio": match_ratio,
            "match_status": match_status,
            "differences": differences,
            "recognition_source": recognition_source,
            "matcher_version": matcher_version,
            "created_at": created_at,
        }

    def ensure_reading_session(
        self,
        *,
        textbook_id: str,
        lesson_id: str,
        subject: str,
        script: list[dict[str, Any]],
        script_version: str,
    ) -> dict[str, Any]:
        normalized_subject = subject.strip().lower()
        if normalized_subject not in {"chinese", "english"}:
            raise ValueError("Mandatory reading is only available for Chinese and English lessons")
        normalized_script = [
            {
                "sequence_index": int(item["sequence_index"]),
                "page_number": int(item["page_number"]),
                "text": str(item["text"]).strip(),
            }
            for item in script
        ]
        if not normalized_script or any(not item["text"] for item in normalized_script):
            raise ValueError("Reading script must contain at least one non-empty sentence")
        expected_indexes = list(range(1, len(normalized_script) + 1))
        if [item["sequence_index"] for item in normalized_script] != expected_indexes:
            raise ValueError("Reading script sequence must be contiguous and start at one")
        script_payload = json.dumps(normalized_script, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        script_hash = hashlib.sha256(script_payload.encode("utf-8")).hexdigest()
        identity = f"{LOCAL_STUDENT_ID}:{textbook_id}:{lesson_id}:{script_hash}:{script_version}"
        reading_session_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:32]
        tasks = [
            self.create_reading_task(
                textbook_id=textbook_id,
                lesson_id=lesson_id,
                page_number=item["page_number"],
                reading_mode="mandatory_sentence",
                language=normalized_subject,
                target_text=item["text"],
                prompt_version=script_version,
            )
            for item in normalized_script
        ]
        now = utc_now()
        annotation_status = "pending" if normalized_subject == "chinese" else "not_required"
        with transaction(self.db_path) as connection:
            connection.execute(
                """INSERT INTO stu_reading_sessions(
                reading_session_id, student_id, textbook_id, lesson_id, subject,
                script_hash, script_version, annotation_status, created_at, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(student_id, textbook_id, lesson_id, script_hash, script_version)
                DO UPDATE SET updated_at=excluded.updated_at""",
                (
                    reading_session_id, LOCAL_STUDENT_ID, textbook_id, lesson_id,
                    normalized_subject, script_hash, script_version, annotation_status, now, now,
                ),
            )
            for item, task in zip(normalized_script, tasks, strict=True):
                connection.execute(
                    """INSERT OR IGNORE INTO stu_reading_session_tasks(
                    reading_session_id, reading_task_id, sequence_index
                    ) VALUES(?, ?, ?)""",
                    (reading_session_id, task["reading_task_id"], item["sequence_index"]),
                )
        return self.get_reading_session(reading_session_id) or {}

    def get_reading_session(self, reading_session_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                """SELECT * FROM stu_reading_sessions
                WHERE reading_session_id=? AND student_id=?""",
                (reading_session_id, LOCAL_STUDENT_ID),
            ).fetchone()
            if row is None:
                return None
            task_rows = connection.execute(
                """SELECT st.sequence_index, st.status, st.attempt_count, st.best_stars,
                st.completed_at, t.*
                FROM stu_reading_session_tasks st
                JOIN stu_reading_tasks t ON t.reading_task_id=st.reading_task_id
                WHERE st.reading_session_id=? ORDER BY st.sequence_index""",
                (reading_session_id,),
            ).fetchall()
            annotation_rows = connection.execute(
                """SELECT page_number, start_offset, end_offset, selected_text, annotation_kind
                FROM stu_reading_annotations WHERE reading_session_id=? ORDER BY created_at""",
                (reading_session_id,),
            ).fetchall()
        result = dict(row)
        result["tasks"] = [dict(task_row) for task_row in task_rows]
        result["annotations"] = [dict(annotation_row) for annotation_row in annotation_rows]
        result["complete"] = result["status"] == "complete"
        return result

    def reading_session_for_lesson(self, textbook_id: str, lesson_id: str) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                """SELECT reading_session_id FROM stu_reading_sessions
                WHERE student_id=? AND textbook_id=? AND lesson_id=?
                ORDER BY updated_at DESC LIMIT 1""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id),
            ).fetchone()
        if row is None:
            return None
        return self.get_reading_session(str(row["reading_session_id"]))

    def record_reading_playback(self, reading_session_id: str, playback_id: str) -> dict[str, Any]:
        if not playback_id.strip():
            raise ValueError("Playback ID is required")
        now = utc_now()
        with transaction(self.db_path) as connection:
            session = connection.execute(
                "SELECT 1 FROM stu_reading_sessions WHERE reading_session_id=? AND student_id=?",
                (reading_session_id, LOCAL_STUDENT_ID),
            ).fetchone()
            if session is None:
                raise ValueError("Reading session not found")
            cursor = connection.execute(
                """INSERT OR IGNORE INTO stu_reading_playbacks(
                playback_id, reading_session_id, completed_at
                ) VALUES(?, ?, ?)""",
                (playback_id, reading_session_id, now),
            )
            if cursor.rowcount:
                connection.execute(
                    """UPDATE stu_reading_sessions
                    SET demonstration_count=MIN(2, demonstration_count + 1), updated_at=?
                    WHERE reading_session_id=?""",
                    (now, reading_session_id),
                )
            self._refresh_reading_session_state(connection, reading_session_id, now)
        return self.get_reading_session(reading_session_id) or {}

    def save_reading_annotations(
        self,
        reading_session_id: str,
        *,
        annotations: tuple[dict[str, Any], ...],
        no_unknown_words: bool,
    ) -> dict[str, Any]:
        if no_unknown_words and annotations:
            raise ValueError("No-unknown-words confirmation cannot include annotations")
        if not no_unknown_words and not annotations:
            raise ValueError("Select at least one unknown word or confirm that there are none")
        now = utc_now()
        with transaction(self.db_path) as connection:
            session = connection.execute(
                """SELECT subject FROM stu_reading_sessions
                WHERE reading_session_id=? AND student_id=?""",
                (reading_session_id, LOCAL_STUDENT_ID),
            ).fetchone()
            if session is None or str(session["subject"]) != "chinese":
                raise ValueError("Chinese reading session not found")
            for annotation in annotations:
                selected_text = str(annotation.get("selected_text", "")).strip()
                if not selected_text:
                    raise ValueError("Unknown-word annotation cannot be empty")
                fingerprint = json.dumps(annotation, ensure_ascii=False, sort_keys=True)
                annotation_id = hashlib.sha256(
                    f"{reading_session_id}:{fingerprint}".encode("utf-8")
                ).hexdigest()[:32]
                connection.execute(
                    """INSERT OR IGNORE INTO stu_reading_annotations(
                    annotation_id, reading_session_id, page_number, start_offset,
                    end_offset, selected_text, annotation_kind, created_at
                    ) VALUES(?, ?, ?, ?, ?, ?, 'unknown_word', ?)""",
                    (
                        annotation_id, reading_session_id, annotation.get("page_number"),
                        annotation.get("start_offset"), annotation.get("end_offset"),
                        selected_text, now,
                    ),
                )
            annotation_status = "no_unknown_words" if no_unknown_words else "annotated"
            connection.execute(
                """UPDATE stu_reading_sessions SET annotation_status=?, updated_at=?
                WHERE reading_session_id=?""",
                (annotation_status, now, reading_session_id),
            )
            self._refresh_reading_session_state(connection, reading_session_id, now)
        return self.get_reading_session(reading_session_id) or {}

    def update_reading_task_progress(
        self,
        *,
        session_id: str,
        reading_task_id: str,
        match_status: str,
        stars: int | None = None,
    ) -> dict[str, Any]:
        now = utc_now()
        technical_statuses = {"low_confidence", "technical_failure", "no_result"}
        with transaction(self.db_path) as connection:
            row = connection.execute(
                """SELECT s.subject, st.status, st.attempt_count, st.best_stars
                FROM stu_reading_session_tasks st
                JOIN stu_reading_sessions s ON s.reading_session_id=st.reading_session_id
                WHERE st.reading_session_id=? AND st.reading_task_id=? AND s.student_id=?""",
                (session_id, reading_task_id, LOCAL_STUDENT_ID),
            ).fetchone()
            if row is None:
                raise ValueError("Reading task does not belong to this session")
            if match_status not in technical_statuses and str(row["status"]) == "pending":
                attempt_count = int(row["attempt_count"]) + 1
                new_status = "pending"
                completed_at = None
                best_stars = row["best_stars"]
                if str(row["subject"]) == "english":
                    if stars not in {1, 2, 3}:
                        raise ValueError("English pronunciation result must contain one to three stars")
                    best_stars = max(int(best_stars or 0), int(stars))
                    if stars == 3:
                        new_status = "complete"
                        completed_at = now
                elif match_status == "matched":
                    new_status = "complete"
                    completed_at = now
                elif match_status == "needs_practice" and attempt_count >= 3:
                    new_status = "needs_strengthening"
                    completed_at = now
                connection.execute(
                    """UPDATE stu_reading_session_tasks SET
                    status=?, attempt_count=?, best_stars=?, completed_at=?
                    WHERE reading_session_id=? AND reading_task_id=?""",
                    (new_status, attempt_count, best_stars, completed_at, session_id, reading_task_id),
                )
                connection.execute(
                    "UPDATE stu_reading_sessions SET updated_at=? WHERE reading_session_id=?",
                    (now, session_id),
                )
            self._refresh_reading_session_state(connection, session_id, now)
        return self.get_reading_session(session_id) or {}

    @staticmethod
    def _refresh_reading_session_state(connection, reading_session_id: str, now: str) -> None:
        session = connection.execute(
            """SELECT subject, demonstration_count, annotation_status, status
            FROM stu_reading_sessions WHERE reading_session_id=?""",
            (reading_session_id,),
        ).fetchone()
        if session is None or str(session["status"]) == "complete":
            return
        task_counts = connection.execute(
            """SELECT COUNT(*) AS total,
            SUM(CASE WHEN status IN ('complete', 'needs_strengthening') THEN 1 ELSE 0 END) AS finished,
            SUM(CASE WHEN status='complete' THEN 1 ELSE 0 END) AS complete_count
            FROM stu_reading_session_tasks WHERE reading_session_id=?""",
            (reading_session_id,),
        ).fetchone()
        total = int(task_counts["total"] or 0)
        if str(session["subject"]) == "english":
            tasks_ready = int(task_counts["complete_count"] or 0) == total
            annotations_ready = True
        else:
            tasks_ready = int(task_counts["finished"] or 0) == total
            annotations_ready = str(session["annotation_status"]) in {"annotated", "no_unknown_words"}
        if total and int(session["demonstration_count"]) >= 2 and tasks_ready and annotations_ready:
            connection.execute(
                """UPDATE stu_reading_sessions
                SET status='complete', completed_at=?, updated_at=?
                WHERE reading_session_id=?""",
                (now, now, reading_session_id),
            )

    def reading_focus_for_lesson(self, textbook_id: str, lesson_id: str) -> tuple[str, ...]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                """SELECT a.differences_json FROM stu_reading_attempts a
                JOIN stu_reading_tasks t ON t.reading_task_id=a.reading_task_id
                WHERE t.student_id=? AND t.textbook_id=? AND t.lesson_id=?
                  AND a.match_status='needs_practice'
                ORDER BY a.created_at DESC""",
                (LOCAL_STUDENT_ID, textbook_id, lesson_id),
            ).fetchall()
        focus: list[str] = []
        for row in rows:
            for item in json.loads(str(row["differences_json"])):
                text = str(item).strip()
                if text and text not in focus:
                    focus.append(text)
                if len(focus) >= 12:
                    return tuple(focus)
        return tuple(focus)

    @staticmethod
    def _upsert_completed_stage(
        connection,
        *,
        textbook_id: str,
        lesson_id: str,
        stage_kind: str,
        session_id: str,
        now: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO stu_lesson_stage_progress(
              student_id, textbook_id, lesson_id, stage_kind, status,
              session_id, started_at, updated_at, completed_at
            ) VALUES(?, ?, ?, ?, 'complete', ?, ?, ?, ?)
            ON CONFLICT(student_id, textbook_id, lesson_id, stage_kind) DO UPDATE SET
              status='complete',
              session_id=COALESCE(stu_lesson_stage_progress.session_id, excluded.session_id),
              updated_at=excluded.updated_at,
              completed_at=COALESCE(stu_lesson_stage_progress.completed_at, excluded.completed_at)
            """,
            (LOCAL_STUDENT_ID, textbook_id, lesson_id, stage_kind, session_id, now, now, now),
        )

    def list_lesson_progress(self) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            sections = connection.execute(
                """SELECT s.textbook_id, s.lesson_id, s.title AS lesson_title, s.display_order,
                t.title AS textbook_title, t.subject, t.uploaded_at
                FROM stu_textbook_sections s JOIN stu_textbooks t ON t.textbook_id=s.textbook_id
                ORDER BY t.uploaded_at DESC, s.display_order"""
            ).fetchall()
            stage_rows = connection.execute(
                "SELECT * FROM stu_lesson_stage_progress WHERE student_id=?",
                (LOCAL_STUDENT_ID,),
            ).fetchall()
            session_rows = connection.execute(
                "SELECT * FROM stu_lesson_sessions WHERE student_id=? ORDER BY updated_at DESC",
                (LOCAL_STUDENT_ID,),
            ).fetchall()
            answer_rows = connection.execute(
                """SELECT s.textbook_id, s.lesson_id,
                SUM(CASE WHEN t.role='student' THEN 1 ELSE 0 END) AS answer_count
                FROM stu_lesson_sessions s LEFT JOIN stu_conversation_turns t ON t.session_id=s.session_id
                WHERE s.student_id=? GROUP BY s.textbook_id, s.lesson_id""",
                (LOCAL_STUDENT_ID,),
            ).fetchall()
            mistake_rows = connection.execute(
                """SELECT m.textbook_id, s.lesson_id, COUNT(*) AS mistake_count
                FROM stu_mistakes m LEFT JOIN stu_textbook_sections s ON s.section_id=m.section_id
                WHERE m.student_id=? AND m.textbook_id IS NOT NULL
                GROUP BY m.textbook_id, s.lesson_id""",
                (LOCAL_STUDENT_ID,),
            ).fetchall()

        stage_map: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
        for row in stage_rows:
            key = (str(row["textbook_id"]), str(row["lesson_id"]))
            stage_map.setdefault(key, {})[str(row["stage_kind"])] = dict(row)
        session_map: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for row in session_rows:
            key = (str(row["textbook_id"]), str(row["lesson_id"]))
            session_map.setdefault(key, []).append(dict(row))
        answer_map = {
            (str(row["textbook_id"]), str(row["lesson_id"])): int(row["answer_count"] or 0)
            for row in answer_rows
        }
        mistake_map = {
            (str(row["textbook_id"]), str(row["lesson_id"] or "")): int(row["mistake_count"] or 0)
            for row in mistake_rows
        }

        progress_rows: list[dict[str, Any]] = []
        for section in sections:
            key = (str(section["textbook_id"]), str(section["lesson_id"]))
            stored_stages = stage_map.get(key, {})
            sessions = session_map.get(key, [])
            legacy_complete = not stored_stages and any(row["status"] == "complete" for row in sessions)
            completed_kinds = {
                kind for kind, value in stored_stages.items() if value.get("status") == "complete"
            }
            stages = []
            for kind in LESSON_STAGE_ORDER:
                if legacy_complete:
                    status = "legacy"
                elif kind in completed_kinds:
                    status = "complete"
                elif kind == self._first_incomplete_stage_for_workspace(kind, completed_kinds):
                    status = str(stored_stages.get(kind, {}).get("status", "not_started"))
                else:
                    status = "locked"
                stages.append({"kind": kind, "status": status})
            completed_count = sum(stage["status"] == "complete" for stage in stages)
            if legacy_complete:
                overall_status = "legacy_complete"
                next_stage_kind = ""
            elif completed_count == len(LESSON_STAGE_ORDER):
                overall_status = "complete"
                next_stage_kind = ""
            elif stored_stages or sessions:
                overall_status = "active"
                next_stage_kind = next(kind for kind in LESSON_STAGE_ORDER if kind not in stored_stages or stored_stages[kind]["status"] != "complete")
            else:
                overall_status = "not_started"
                next_stage_kind = LESSON_STAGE_ORDER[0]
            timestamps = [str(row["updated_at"]) for row in sessions]
            timestamps.extend(str(row["updated_at"]) for row in stored_stages.values())
            progress_rows.append(
                {
                    **dict(section),
                    "stages": stages,
                    "completed_count": completed_count,
                    "overall_status": overall_status,
                    "next_stage_kind": next_stage_kind,
                    "answer_count": answer_map.get(key, 0),
                    "mistake_count": mistake_map.get(key, 0),
                    "updated_at": max(timestamps) if timestamps else "",
                }
            )
        return progress_rows

    @staticmethod
    def _first_incomplete_stage_for_workspace(
        stage_kind: str,
        completed_kinds: set[str],
    ) -> str:
        workspace = LESSON_STAGE_WORKSPACE[stage_kind]
        if workspace == "report":
            return "" if "learning_report" not in completed_kinds else "learning_report"
        return next(
            (
                candidate
                for candidate in LESSON_WORKSPACE_STAGE_ORDERS[workspace]
                if candidate not in completed_kinds
            ),
            "",
        )

    def lesson_progress(self, textbook_id: str, lesson_id: str) -> dict[str, Any] | None:
        return next(
            (
                row
                for row in self.list_lesson_progress()
                if row["textbook_id"] == textbook_id and row["lesson_id"] == lesson_id
            ),
            None,
        )

    def ensure_session(
        self,
        *,
        session_id: str | None,
        textbook_id: str,
        lesson_id: str,
        subject: str,
        lesson_title: str,
        mode: str,
        current_page: int,
    ) -> str:
        session_id = session_id or str(uuid.uuid4())
        now = utc_now()
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT INTO stu_lesson_sessions(
                  session_id, student_id, textbook_id, lesson_id, subject, lesson_title,
                  mode, current_page, status, started_at, updated_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET current_page=excluded.current_page, updated_at=excluded.updated_at
                """,
                (session_id, LOCAL_STUDENT_ID, textbook_id, lesson_id, subject, lesson_title, mode, current_page, now, now),
            )
        return session_id

    def append_turn(
        self,
        *,
        session_id: str,
        client_turn_id: str,
        role: str,
        text_content: str,
        page_number: int,
        answer_status: str = "unknown",
    ) -> str:
        turn_id = str(uuid.uuid4())
        with transaction(self.db_path) as connection:
            connection.execute(
                """
                INSERT OR IGNORE INTO stu_conversation_turns(
                  turn_id, session_id, client_turn_id, role, text_content, page_number, answer_status, created_at
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (turn_id, session_id, client_turn_id, role, text_content, page_number, answer_status, utc_now()),
            )
            stored = connection.execute(
                "SELECT turn_id FROM stu_conversation_turns WHERE session_id=? AND client_turn_id=? AND role=?",
                (session_id, client_turn_id, role),
            ).fetchone()
        return str(stored["turn_id"])

    def complete_session(self, session_id: str) -> None:
        with transaction(self.db_path) as connection:
            now = utc_now()
            _complete_session_in_connection(connection, session_id, now)

    def recent_session(self) -> dict[str, Any] | None:
        with connect_database(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM stu_lesson_sessions WHERE student_id=? ORDER BY updated_at DESC LIMIT 1",
                (LOCAL_STUDENT_ID,),
            ).fetchone()
        return _dict(row)

    def session_turns(self, session_id: str) -> list[dict[str, Any]]:
        with connect_database(self.db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM stu_conversation_turns WHERE session_id=? ORDER BY created_at",
                (session_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def mastery_summary(self) -> dict[str, Any]:
        with connect_database(self.db_path) as connection:
            sessions = connection.execute("SELECT COUNT(*) FROM stu_lesson_sessions WHERE student_id=?", (LOCAL_STUDENT_ID,)).fetchone()[0]
            completed = connection.execute("SELECT COUNT(*) FROM stu_lesson_sessions WHERE student_id=? AND status='complete'", (LOCAL_STUDENT_ID,)).fetchone()[0]
            answers = connection.execute("SELECT COUNT(*) FROM stu_conversation_turns WHERE role='student'").fetchone()[0]
            mistakes = connection.execute("SELECT COUNT(*) FROM stu_mistakes WHERE student_id=?", (LOCAL_STUDENT_ID,)).fetchone()[0]
            mastered = connection.execute("SELECT COUNT(*) FROM stu_mistakes WHERE student_id=? AND status='mastered'", (LOCAL_STUDENT_ID,)).fetchone()[0]
        return {"session_count": sessions, "completed_sessions": completed, "answer_count": answers, "mistake_count": mistakes, "mastered_mistakes": mastered}

    def dashboard_summary(self) -> dict[str, Any]:
        textbooks = self.list_textbooks()
        exams = self.list_exam_papers()
        mistakes = self.list_mistakes()
        due = self.list_due_mistakes()
        weights = self.latest_weights()
        return {
            "textbook_count": len(textbooks),
            "exam_count": len(exams),
            "analyzed_exam_count": sum(row["status"] in {"complete", "partial"} for row in exams),
            "weight_count": len(weights),
            "mistake_count": len(mistakes),
            "due_mistake_count": len(due),
            "mastered_mistake_count": sum(row["status"] == "mastered" for row in mistakes),
            "recent_session": self.recent_session(),
        }
