from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.db.connection import connect_database, initialize_database, transaction
from app.repositories.learning_repository import LearningRepository


def _repository(tmp_path: Path) -> LearningRepository:
    return LearningRepository(str(tmp_path / "stu.sqlite3"))


def _seed_textbook(repository: LearningRepository, tmp_path: Path) -> tuple[str, str]:
    source = tmp_path / "book.pdf"
    source.write_bytes(b"book")
    textbook_id = "book-1"
    section_id = "book-1:lesson-1"
    repository.upsert_textbook(
        textbook_id=textbook_id,
        title="Grade 7 Math",
        subject="math",
        source_path=str(source),
        content_hash="book-hash",
        status="ready",
        uploaded_at="2026-07-01T00:00:00+00:00",
        sections=[
            {
                "section_id": section_id,
                "lesson_id": "lesson-1",
                "title": "Linear equations",
                "page_start": 1,
                "page_end": 8,
                "display_order": 1,
                "pdf_path": str(source),
                "content_excerpt": "Solve a linear equation.",
                "content_hash": "section-hash",
            }
        ],
    )
    return textbook_id, section_id


def test_database_initializes_fixed_student_and_schema_version(tmp_path: Path) -> None:
    repository = _repository(tmp_path)

    with connect_database(repository.db_path) as connection:
        student = connection.execute("SELECT student_id FROM students").fetchone()
        version = connection.execute("SELECT version FROM stu_schema_versions").fetchone()

    assert student["student_id"] == "local-student"
    assert version["version"] == 5


def test_version_one_database_is_upgraded_additively(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    with transaction(repository.db_path) as connection:
        connection.execute("DROP TABLE stu_lesson_stage_progress")
        connection.execute("DELETE FROM stu_schema_versions")
        connection.execute("INSERT INTO stu_schema_versions(version, applied_at) VALUES(1, 'now')")

    reopened = LearningRepository(repository.db_path)

    with connect_database(reopened.db_path) as connection:
        versions = [row["version"] for row in connection.execute("SELECT version FROM stu_schema_versions ORDER BY version")]
        progress_table = connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='stu_lesson_stage_progress'"
        ).fetchone()
    assert versions == [1, 5]
    assert progress_table is not None
    assert reopened.get_textbook(textbook_id) is not None


def test_reading_session_resumes_and_tracks_chinese_three_attempt_policy(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    script = [
        {"sequence_index": 1, "page_number": 1, "text": "春天来了。"},
        {"sequence_index": 2, "page_number": 1, "text": "小草绿了。"},
    ]

    first = repository.ensure_reading_session(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="chinese",
        script=script,
        script_version="test-v1",
    )
    resumed = repository.ensure_reading_session(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="chinese",
        script=script,
        script_version="test-v1",
    )

    assert resumed["reading_session_id"] == first["reading_session_id"]
    session_id = str(first["reading_session_id"])
    task_id = str(first["tasks"][0]["reading_task_id"])
    assert repository.record_reading_playback(session_id, "play-1") ["demonstration_count"] == 1
    assert repository.record_reading_playback(session_id, "play-1") ["demonstration_count"] == 1
    assert repository.record_reading_playback(session_id, "play-2") ["demonstration_count"] == 2
    repository.save_reading_annotations(session_id, annotations=(), no_unknown_words=True)

    technical = repository.update_reading_task_progress(
        session_id=session_id,
        reading_task_id=task_id,
        match_status="low_confidence",
    )
    assert technical["tasks"][0]["attempt_count"] == 0
    for expected in (1, 2, 3):
        state = repository.update_reading_task_progress(
            session_id=session_id,
            reading_task_id=task_id,
            match_status="needs_practice",
        )
        assert state["tasks"][0]["attempt_count"] == expected
    assert state["tasks"][0]["status"] == "needs_strengthening"
    assert state["tasks"][1]["status"] == "pending"


def test_english_reading_task_requires_three_stars(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session = repository.ensure_reading_session(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="english",
        script=[{"sequence_index": 1, "page_number": 1, "text": "This is my school."}],
        script_version="test-v1",
    )
    task_id = str(session["tasks"][0]["reading_task_id"])

    two_star = repository.update_reading_task_progress(
        session_id=str(session["reading_session_id"]),
        reading_task_id=task_id,
        match_status="assessed",
        stars=2,
    )
    assert two_star["tasks"][0]["status"] == "pending"
    three_star = repository.update_reading_task_progress(
        session_id=str(session["reading_session_id"]),
        reading_task_id=task_id,
        match_status="assessed",
        stars=3,
    )
    assert three_star["tasks"][0]["status"] == "complete"


def test_textbook_metadata_upsert_preserves_confirmed_result(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    repository.upsert_textbook_metadata(
        textbook_id=textbook_id,
        subject="math",
        grade_level="7",
        school_stage="junior_high",
        publisher="People's Education Press",
        edition="PEP",
        volume="first",
        general_teaching_mode="",
        confidence=0.95,
        status="confirmed",
        evidence={"filename": "Grade 7 Math"},
    )
    repository.upsert_textbook_metadata(
        textbook_id=textbook_id,
        subject="other",
        grade_level="unknown",
        school_stage="unknown",
        publisher="",
        edition="",
        volume="",
        general_teaching_mode="knowledge_understanding",
        confidence=0.2,
        status="waiting_model",
        evidence={"sample": "weak"},
    )

    metadata = repository.get_textbook_metadata(textbook_id)
    assert metadata is not None
    assert metadata["subject"] == "math"
    assert metadata["school_stage"] == "junior_high"
    assert metadata["status"] == "confirmed"


def test_transaction_rolls_back_failed_write(tmp_path: Path) -> None:
    repository = _repository(tmp_path)

    with pytest.raises(RuntimeError):
        with transaction(repository.db_path) as connection:
            connection.execute(
                "INSERT INTO stu_jobs(job_id, job_kind, entity_id, status, progress, created_at, updated_at) VALUES('j1', 'exam', 'e1', 'queued', 0, 'now', 'now')"
            )
            raise RuntimeError("stop")

    assert repository.get_job("j1") is None


def test_exam_import_is_idempotent_by_textbook_and_file_hash(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"same paper")

    first = repository.create_exam_paper(
        exam_paper_id="paper-1",
        textbook_id=textbook_id,
        exam_name="Final exam",
        subject="math",
        exam_year=2026,
        region="Local",
        source_path=str(paper),
    )
    second = repository.create_exam_paper(
        exam_paper_id="paper-2",
        textbook_id=textbook_id,
        exam_name="Duplicate",
        subject="math",
        exam_year=2026,
        region="Local",
        source_path=str(paper),
    )

    assert first == second == "paper-1"
    assert len(repository.list_exam_papers()) == 1


def test_exam_year_can_remain_unknown_without_fabrication(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    paper = tmp_path / "paper.pdf"
    paper.write_bytes(b"paper without a year")

    repository.create_exam_paper(
        exam_paper_id="paper-unknown",
        textbook_id=textbook_id,
        exam_name="期末测试",
        subject="math",
        exam_year=None,
        region="",
        source_path=str(paper),
        name_status="detected",
        name_evidence="filename: 期末测试",
        year_status="unknown",
        year_evidence="",
    )

    stored = repository.get_exam_paper("paper-unknown")
    assert stored is not None
    assert stored["exam_year"] is None
    assert stored["year_status"] == "unknown"


def test_v3_exam_table_migrates_with_backup_and_nullable_year(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(db_path)
    connection.executescript(
        """
        CREATE TABLE stu_schema_versions(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL);
        INSERT INTO stu_schema_versions VALUES(3, 'legacy');
        CREATE TABLE stu_textbooks(
          textbook_id TEXT PRIMARY KEY, title TEXT NOT NULL, subject TEXT NOT NULL,
          source_path TEXT NOT NULL, content_hash TEXT NOT NULL, status TEXT NOT NULL,
          uploaded_at TEXT NOT NULL
        );
        INSERT INTO stu_textbooks VALUES(
          'legacy-book', 'Legacy book', 'math', 'book.pdf', 'book-hash', 'ready', 'created'
        );
        CREATE TABLE stu_exam_papers(
          exam_paper_id TEXT PRIMARY KEY, textbook_id TEXT NOT NULL, exam_name TEXT NOT NULL,
          subject TEXT NOT NULL, exam_year INTEGER NOT NULL, region TEXT, source_path TEXT NOT NULL,
          source_hash TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', total_score REAL,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
          UNIQUE(textbook_id, source_hash)
        );
        INSERT INTO stu_exam_papers VALUES(
          'legacy-paper', 'legacy-book', 'Legacy exam', 'math', 2024, 'Legacy region',
          'legacy.pdf', 'legacy-hash', 'complete', 100, 'created', 'updated'
        );
        CREATE TABLE stu_exam_weight_snapshots(
          snapshot_id TEXT PRIMARY KEY, textbook_id TEXT NOT NULL, section_id TEXT NOT NULL,
          calculation_version TEXT NOT NULL, raw_score REAL NOT NULL,
          normalized_weight REAL NOT NULL, star_level INTEGER NOT NULL,
          evidence_json TEXT NOT NULL, generated_at TEXT NOT NULL
        );
        """
    )
    connection.commit()
    connection.close()

    initialize_database(str(db_path))

    with connect_database(str(db_path)) as migrated:
        exam_year = next(row for row in migrated.execute("PRAGMA table_info(stu_exam_papers)") if row["name"] == "exam_year")
        paper = migrated.execute("SELECT * FROM stu_exam_papers WHERE exam_paper_id='legacy-paper'").fetchone()
        versions = [row["version"] for row in migrated.execute("SELECT version FROM stu_schema_versions ORDER BY version")]
        foreign_key_errors = migrated.execute("PRAGMA foreign_key_check").fetchall()
    backups = list((tmp_path / "backups").glob("stu-before-v5-*.sqlite3"))

    assert exam_year["notnull"] == 0
    assert paper["exam_year"] == 2024
    assert paper["year_status"] == "legacy"
    assert versions == [3, 5]
    assert foreign_key_errors == []
    assert len(backups) == 1


def test_mistakes_dedupe_by_subject_and_text_and_keep_events(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    first = repository.record_mistake(
        subject="math",
        occurred_at="2026-07-01T00:00:00+00:00",
        source_type="assessment",
        source_ref="q1",
        question_text="Solve x + 2 = 5",
        wrong_answer="x = 2",
    )
    second = repository.record_mistake(
        subject="math",
        occurred_at="2026-07-02T00:00:00+00:00",
        source_type="photo",
        source_ref="photo-1",
        question_text="  solve   x + 2 = 5  ",
        wrong_answer="x = 4",
    )

    with connect_database(repository.db_path) as connection:
        event_count = connection.execute("SELECT COUNT(*) FROM stu_mistake_events").fetchone()[0]

    mistake = repository.get_mistake(first)
    assert first == second
    assert event_count == 2
    assert mistake is not None
    assert mistake["attempts"] == 2


def test_review_schedule_marks_mastered_after_two_correct_reviews(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    mistake_id = repository.record_mistake(
        subject="chinese",
        occurred_at="2026-07-01T00:00:00+00:00",
        source_type="assessment",
        source_ref="q1",
        question_text="Explain the sentence.",
    )

    first = repository.record_review(mistake_id, "First correction", True)
    second = repository.record_review(mistake_id, "Second correction", True)
    wrong_again = repository.record_review(mistake_id, "Forgot", False)

    assert first["status"] == "reviewing"
    assert first["next_review_at"] is not None
    assert second["status"] == "mastered"
    assert second["next_review_at"] is None
    assert wrong_again["status"] == "reviewing"
    assert wrong_again["consecutive_correct"] == 0


def test_lesson_session_and_turns_survive_repository_reopen(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="teaching",
        current_page=2,
    )
    repository.append_turn(
        session_id=session_id,
        client_turn_id="turn-1",
        role="teacher",
        text_content="What condition is important?",
        page_number=2,
    )

    reopened = LearningRepository(repository.db_path)
    assert reopened.recent_session()["session_id"] == session_id
    assert reopened.session_turns(session_id)[0]["text_content"] == "What condition is important?"


def test_lesson_stage_progress_is_idempotent_and_does_not_regress(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="teaching",
        current_page=1,
    )

    for _ in range(2):
        repository.mark_lesson_stage_active(
            textbook_id=textbook_id,
            lesson_id="lesson-1",
            stage_kind="preview_guide",
            session_id=session_id,
        )
    repository.complete_lesson_stage(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="preview_guide",
        session_id=session_id,
    )
    repository.mark_lesson_stage_active(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="preview_guide",
        session_id=session_id,
    )

    progress = repository.lesson_progress(textbook_id, "lesson-1")
    with connect_database(repository.db_path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM stu_lesson_stage_progress").fetchone()[0]
    assert count == 1
    assert progress is not None
    assert progress["completed_count"] == 1
    assert progress["stages"][0]["status"] == "complete"
    assert progress["next_stage_kind"] == "content_explanation"


def test_each_learning_workspace_enforces_only_its_internal_order(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="teaching",
        current_page=1,
    )

    with pytest.raises(ValueError, match="locked"):
        repository.mark_lesson_stage_active(
            textbook_id=textbook_id,
            lesson_id="lesson-1",
            stage_kind="content_explanation",
            session_id=session_id,
        )

    repository.mark_lesson_stage_active(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="textbook_exercise",
        session_id=session_id,
    )
    with pytest.raises(ValueError, match="locked"):
        repository.mark_lesson_stage_active(
            textbook_id=textbook_id,
            lesson_id="lesson-1",
            stage_kind="ai_exercise",
            session_id=session_id,
        )

    progress = repository.lesson_progress(textbook_id, "lesson-1")
    assert progress is not None
    assert [stage["status"] for stage in progress["stages"][:4]] == [
        "not_started", "locked", "active", "locked"
    ]
    assert repository.current_workspace_stage(textbook_id, "lesson-1", "teaching") == "preview_guide"
    assert repository.current_workspace_stage(textbook_id, "lesson-1", "assessment") == "textbook_exercise"


def test_assessment_can_complete_before_teaching_without_fabricating_full_completion(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="assessment",
        current_page=1,
    )

    first = repository.complete_lesson_stage(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="textbook_exercise",
        session_id=session_id,
    )
    final = repository.complete_lesson_stage(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="ai_exercise",
        session_id=session_id,
    )
    progress = repository.lesson_progress(textbook_id, "lesson-1")

    assert first["next_stage_kind"] == "ai_exercise"
    assert final == {
        "stage_complete": True,
        "next_stage_kind": "learning_report",
        "lesson_complete": False,
    }
    assert progress is not None
    assert progress["completed_count"] == 3
    assert progress["overall_status"] == "active"
    assert progress["next_stage_kind"] == "preview_guide"


def test_preview_evidence_is_monotonic_and_structured(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)

    repository.upsert_preview_evidence(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        evidence_keys=("material_engaged", "prior_knowledge"),
        diagnostic_summary="Observed the equation and recalled inverse operations.",
    )
    repository.upsert_preview_evidence(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        evidence_keys=("initial_understanding", "uncertainty"),
        diagnostic_summary="Predicted the method and asked about signs.",
    )

    evidence = repository.get_preview_evidence(textbook_id, "lesson-1")
    assert evidence is not None
    assert set(evidence["evidence_keys"]) == {
        "material_engaged", "prior_knowledge", "initial_understanding", "uncertainty"
    }
    assert evidence["complete"] is True


def test_final_exercise_completes_summary_and_lesson_report(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="teaching",
        current_page=1,
    )
    for stage_kind in ("preview_guide", "content_explanation", "textbook_exercise"):
        result = repository.complete_lesson_stage(
            textbook_id=textbook_id,
            lesson_id="lesson-1",
            stage_kind=stage_kind,
            session_id=session_id,
        )
        assert result["lesson_complete"] is False

    final = repository.complete_lesson_stage(
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        stage_kind="ai_exercise",
        session_id=session_id,
    )
    progress = repository.lesson_progress(textbook_id, "lesson-1")
    with connect_database(repository.db_path) as connection:
        session = connection.execute("SELECT status FROM stu_lesson_sessions WHERE session_id=?", (session_id,)).fetchone()
        report = connection.execute("SELECT report_id FROM stu_mastery_reports WHERE session_id=?", (session_id,)).fetchone()

    assert final == {"stage_complete": True, "next_stage_kind": "", "lesson_complete": True}
    assert progress is not None
    assert progress["overall_status"] == "complete"
    assert progress["completed_count"] == 5
    assert session["status"] == "complete"
    assert report is not None


def test_legacy_completed_session_is_not_backfilled_as_five_stages(tmp_path: Path) -> None:
    repository = _repository(tmp_path)
    textbook_id, _ = _seed_textbook(repository, tmp_path)
    session_id = repository.ensure_session(
        session_id=None,
        textbook_id=textbook_id,
        lesson_id="lesson-1",
        subject="math",
        lesson_title="Linear equations",
        mode="teaching",
        current_page=1,
    )
    repository.complete_session(session_id)

    progress = repository.lesson_progress(textbook_id, "lesson-1")
    with connect_database(repository.db_path) as connection:
        stage_count = connection.execute("SELECT COUNT(*) FROM stu_lesson_stage_progress").fetchone()[0]

    assert stage_count == 0
    assert progress is not None
    assert progress["overall_status"] == "legacy_complete"
    assert {stage["status"] for stage in progress["stages"]} == {"legacy"}


def test_foreign_key_failure_does_not_leave_partial_mistake(tmp_path: Path) -> None:
    repository = _repository(tmp_path)

    with pytest.raises(sqlite3.IntegrityError):
        repository.record_mistake(
            subject="math",
            occurred_at="2026-07-01T00:00:00+00:00",
            source_type="assessment",
            source_ref="q1",
            question_text="Question",
            textbook_id="missing-book",
        )

    assert repository.list_mistakes() == []
