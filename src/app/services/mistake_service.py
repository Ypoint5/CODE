"""Persistent mistake collection and review workflow."""

from __future__ import annotations

from datetime import datetime, timezone

from app.config import load_config
from app.repositories.learning_repository import LearningRepository


def record_assessment_mistake(
    *,
    subject: str,
    lesson_id: str,
    question_id: str,
    error_reason: str,
    wrong_answer: str = "",
    textbook_id: str | None = None,
    db_path: str | None = None,
) -> str:
    repository = LearningRepository(db_path or load_config().db_path)
    return repository.record_mistake(
        subject=subject,
        occurred_at=datetime.now(timezone.utc).isoformat(),
        source_type="assessment",
        source_ref=question_id,
        question_text=error_reason[:4000] or wrong_answer or "Question needs review",
        wrong_answer=wrong_answer,
        error_reason="Assessment answer was marked incorrect",
        textbook_id=textbook_id,
        section_id=f"{textbook_id}:{lesson_id}" if textbook_id else None,
    )


def record_photo_mistake(
    *,
    upload_id: str,
    subject: str,
    occurred_at: str,
    question_text: str,
    textbook_id: str | None = None,
    section_id: str | None = None,
    db_path: str | None = None,
) -> str:
    repository = LearningRepository(db_path or load_config().db_path)
    return repository.record_mistake(
        subject=subject,
        occurred_at=occurred_at,
        source_type="photo",
        source_ref=upload_id,
        question_text=question_text or "Unrecognized photo question",
        textbook_id=textbook_id,
        section_id=section_id,
    )


def list_assessment_mistakes(db_path: str | None = None) -> list[dict[str, object]]:
    repository = LearningRepository(db_path or load_config().db_path)
    return repository.list_mistakes()
