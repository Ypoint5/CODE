"""Lesson planning from weighted knowledge points."""

from __future__ import annotations

from app.core.models import LessonOutline, LessonPhase, LessonSegment, Subject, WeightedKnowledgePoint
from app.core.subject_strategy import get_subject_strategy
from app.errors import ValidationError


def _clamp(value: int, lower: int, upper: int) -> int:
    return max(lower, min(value, upper))


def build_lesson_outline(
    subject: Subject,
    weighted_points: list[WeightedKnowledgePoint],
    lesson_title: str,
    lesson_minutes: int = 45,
) -> LessonOutline:
    if lesson_minutes < 20:
        raise ValidationError("lesson_minutes must be at least 20")
    if not weighted_points:
        raise ValidationError("weighted_points cannot be empty")

    strategy = get_subject_strategy(subject)
    priority = tuple(item.point.code for item in weighted_points if item.star_level >= 3)
    if not priority:
        priority = tuple(item.point.code for item in weighted_points[:3])

    high_star_count = sum(1 for item in weighted_points if item.star_level >= 4)
    practice_count = _clamp(len(weighted_points) + high_star_count * 2, 4, 12)
    pre_class_count = _clamp(len(priority), 3, 8)

    segments = (
        LessonSegment(
            phase=LessonPhase.SURFACE_START,
            title="Big-picture map",
            knowledge_codes=priority,
            minutes=max(5, lesson_minutes // 9),
            rationale="Start from the whole chapter map before zooming into high-weight points.",
            question_count=pre_class_count,
        ),
        LessonSegment(
            phase=LessonPhase.POINT,
            title="High-weight knowledge points",
            knowledge_codes=priority,
            minutes=max(12, lesson_minutes // 3),
            rationale="Spend the deepest time on recent-exam-weighted content.",
            question_count=practice_count,
        ),
        LessonSegment(
            phase=LessonPhase.LINE,
            title="Prerequisite and transfer links",
            knowledge_codes=tuple(
                code
                for item in weighted_points
                for code in item.point.prerequisites
                if code not in priority
            ),
            minutes=max(8, lesson_minutes // 5),
            rationale="Connect prerequisites, common traps, and near-transfer exercises.",
            question_count=max(2, high_star_count),
        ),
        LessonSegment(
            phase=LessonPhase.SURFACE_END,
            title="Synthesis and exit check",
            knowledge_codes=priority,
            minutes=max(5, lesson_minutes // 9),
            rationale=f"Close with a concise synthesis using the subject focus: {', '.join(strategy.primary_focus)}.",
            question_count=3,
        ),
    )

    return LessonOutline(
        subject=subject,
        title=lesson_title,
        segments=segments,
        priority_codes=priority,
        pre_class_check_count=pre_class_count,
        estimated_minutes=sum(segment.minutes for segment in segments),
    )
