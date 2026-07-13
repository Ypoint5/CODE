"""Lesson-scoped classroom runtime planning."""

from __future__ import annotations

from math import ceil

from app.core.models import LessonTeachingPlan, TeachingSessionPlan, TeachingStage, TeachingStageKind
from app.errors import ValidationError


DEFAULT_SESSION_MINUTES = 45
PAGES_PER_SESSION = 8


def build_lesson_teaching_plan(
    lesson_id: str,
    lesson_title: str,
    subject: str,
    source_pdf_url: str,
    page_start: int,
    page_end: int,
    session_minutes: int = DEFAULT_SESSION_MINUTES,
    pages_per_session: int = PAGES_PER_SESSION,
) -> LessonTeachingPlan:
    """Build a deterministic runtime plan scoped to one selected lesson PDF."""
    if not lesson_id:
        raise ValidationError("lesson_id is required")
    if not lesson_title:
        raise ValidationError("lesson_title is required")
    if not source_pdf_url:
        raise ValidationError("source_pdf_url is required")
    if page_start < 1 or page_end < page_start:
        raise ValidationError("lesson page range is invalid")
    if session_minutes < 20:
        raise ValidationError("session_minutes must be at least 20")
    if pages_per_session < 1:
        raise ValidationError("pages_per_session must be positive")

    page_count = page_end - page_start + 1
    session_count = max(1, ceil(page_count / pages_per_session))
    sessions: list[TeachingSessionPlan] = []

    for index in range(session_count):
        start = page_start + index * pages_per_session
        end = min(page_end, start + pages_per_session - 1)
        sessions.append(
            TeachingSessionPlan(
                session_index=index + 1,
                title=_session_title(lesson_title, index + 1, session_count),
                page_start=start,
                page_end=end,
                estimated_minutes=session_minutes,
                stages=_build_stages(start, end, session_minutes, index + 1),
            )
        )

    return LessonTeachingPlan(
        lesson_id=lesson_id,
        lesson_title=lesson_title,
        subject=subject,
        source_pdf_url=source_pdf_url,
        page_start=page_start,
        page_end=page_end,
        context_scope="lesson_pdf_only",
        sessions=tuple(sessions),
    )


def local_pdf_page(lesson_page_start: int, absolute_page_number: int) -> int:
    """Convert original textbook page number into the split lesson PDF page number."""
    if lesson_page_start < 1 or absolute_page_number < lesson_page_start:
        return 1
    return absolute_page_number - lesson_page_start + 1


def _build_stages(page_start: int, page_end: int, session_minutes: int, session_index: int) -> tuple[TeachingStage, ...]:
    midpoint = page_start + max((page_end - page_start) // 2, 0)
    minutes = _stage_minutes(session_minutes)
    return (
        TeachingStage(
            stage_id=f"s{session_index}-preview",
            kind=TeachingStageKind.PREVIEW_GUIDE,
            title="Preview guide",
            minutes=minutes[0],
            page_number=page_start,
            tutor_goal="Ask what the learner already notices and activate prerequisite ideas.",
            learner_action="Say what looks familiar, confusing, or important before the explanation starts.",
            question_source="teacher_prompt",
        ),
        TeachingStage(
            stage_id=f"s{session_index}-explain",
            kind=TeachingStageKind.CONTENT_EXPLANATION,
            title="Content explanation",
            minutes=minutes[1],
            page_number=page_start,
            tutor_goal="Explain only the selected lesson pages with Socratic checks after each small idea.",
            learner_action="Answer short why/how questions before seeing the next hint.",
            question_source="lesson_pdf",
        ),
        TeachingStage(
            stage_id=f"s{session_index}-textbook-practice",
            kind=TeachingStageKind.TEXTBOOK_EXERCISE,
            title="Textbook exercises",
            minutes=minutes[2],
            page_number=midpoint,
            tutor_goal="Use the textbook's own examples or exercises before adding new generated questions.",
            learner_action="Try the textbook task and explain each step aloud.",
            question_source="textbook",
        ),
        TeachingStage(
            stage_id=f"s{session_index}-ai-practice",
            kind=TeachingStageKind.AI_EXERCISE,
            title="AI extension exercises",
            minutes=minutes[3],
            page_number=page_end,
            tutor_goal="Add one or two slightly deeper questions after the textbook exercise is understood.",
            learner_action="Solve a near-transfer problem and compare it with the textbook task.",
            question_source="ai_generated",
        ),
        TeachingStage(
            stage_id=f"s{session_index}-report",
            kind=TeachingStageKind.LEARNING_REPORT,
            title="Learning report",
            minutes=minutes[4],
            page_number=page_end,
            tutor_goal="Summarize mastery, mistakes, and the next review target without inventing scores.",
            learner_action="Restate the key idea and one remaining question.",
            question_source="session_result",
        ),
    )


def _stage_minutes(session_minutes: int) -> tuple[int, int, int, int, int]:
    preview = max(5, round(session_minutes * 0.12))
    explanation = max(14, round(session_minutes * 0.4))
    textbook = max(9, round(session_minutes * 0.22))
    ai_practice = max(8, round(session_minutes * 0.18))
    report = max(4, session_minutes - preview - explanation - textbook - ai_practice)
    total = preview + explanation + textbook + ai_practice + report
    if total != session_minutes:
        report += session_minutes - total
    return preview, explanation, textbook, ai_practice, report


def _session_title(lesson_title: str, session_index: int, session_count: int) -> str:
    if session_count == 1:
        return lesson_title
    return f"{lesson_title} - section {session_index}"
