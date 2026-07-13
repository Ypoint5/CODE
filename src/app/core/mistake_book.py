"""Mistake-book accumulation and review planning."""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.models import MistakeEntry
from app.errors import ValidationError


class MistakeBook:
    """In-memory domain service for mistake-book behavior.

    Persistence belongs in repositories in a later slice.
    """

    def __init__(self) -> None:
        self._entries: dict[str, MistakeEntry] = {}

    @staticmethod
    def _key(student_id: str, knowledge_code: str, question_id: str) -> str:
        return f"{student_id}:{knowledge_code}:{question_id}"

    def record_mistake(
        self,
        student_id: str,
        knowledge_code: str,
        question_id: str,
        lesson_id: str,
        error_reason: str,
        tags: set[str] | None = None,
        occurred_at: str | None = None,
    ) -> MistakeEntry:
        if not student_id or not knowledge_code or not question_id:
            raise ValidationError("student_id, knowledge_code, and question_id are required")

        timestamp = occurred_at or datetime.now(timezone.utc).isoformat()
        key = self._key(student_id, knowledge_code, question_id)
        if key in self._entries:
            entry = self._entries[key]
            entry.attempts += 1
            entry.error_reason = error_reason
            entry.lesson_id = lesson_id
            entry.last_seen_at = timestamp
            if tags:
                entry.tags.update(tags)
            return entry

        entry = MistakeEntry(
            student_id=student_id,
            knowledge_code=knowledge_code,
            question_id=question_id,
            lesson_id=lesson_id,
            error_reason=error_reason,
            last_seen_at=timestamp,
            tags=tags or set(),
        )
        self._entries[key] = entry
        return entry

    def build_review_queue(self, student_id: str, limit: int = 10) -> list[MistakeEntry]:
        if limit <= 0:
            raise ValidationError("limit must be positive")
        entries = [entry for entry in self._entries.values() if entry.student_id == student_id]
        return sorted(entries, key=lambda entry: (entry.review_count, -entry.attempts, entry.last_seen_at))[:limit]

    def mark_reviewed(self, student_id: str, knowledge_code: str, question_id: str) -> MistakeEntry:
        key = self._key(student_id, knowledge_code, question_id)
        if key not in self._entries:
            raise ValidationError("mistake entry does not exist")
        entry = self._entries[key]
        entry.review_count += 1
        return entry

    def export_student_summary(self, student_id: str) -> list[dict[str, object]]:
        queue = self.build_review_queue(student_id, limit=1000)
        return [
            {
                "knowledge_code": entry.knowledge_code,
                "question_id": entry.question_id,
                "lesson_id": entry.lesson_id,
                "error_reason": entry.error_reason,
                "attempts": entry.attempts,
                "review_count": entry.review_count,
                "tags": sorted(entry.tags),
            }
            for entry in queue
        ]
