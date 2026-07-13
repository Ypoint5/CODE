from app.core.lesson_runtime import build_lesson_teaching_plan, local_pdf_page
from app.core.models import TeachingStageKind


def test_lesson_teaching_plan_splits_long_lesson_into_45_minute_sections() -> None:
    plan = build_lesson_teaching_plan(
        lesson_id="lesson-001",
        lesson_title="Similarity",
        subject="math",
        source_pdf_url="/lesson-pdf/book/lesson-001",
        page_start=1,
        page_end=18,
    )

    assert plan.context_scope == "lesson_pdf_only"
    assert len(plan.sessions) == 3
    assert [session.estimated_minutes for session in plan.sessions] == [45, 45, 45]
    assert [(session.page_start, session.page_end) for session in plan.sessions] == [(1, 8), (9, 16), (17, 18)]


def test_lesson_teaching_plan_contains_required_classroom_stages() -> None:
    plan = build_lesson_teaching_plan(
        lesson_id="lesson-001",
        lesson_title="Similarity",
        subject="math",
        source_pdf_url="/lesson-pdf/book/lesson-001",
        page_start=3,
        page_end=5,
    )

    stages = plan.sessions[0].stages

    assert [stage.kind for stage in stages] == [
        TeachingStageKind.PREVIEW_GUIDE,
        TeachingStageKind.CONTENT_EXPLANATION,
        TeachingStageKind.TEXTBOOK_EXERCISE,
        TeachingStageKind.AI_EXERCISE,
        TeachingStageKind.LEARNING_REPORT,
    ]
    assert sum(stage.minutes for stage in stages) == 45
    assert {stage.question_source for stage in stages} >= {"textbook", "ai_generated", "session_result"}


def test_local_pdf_page_converts_original_page_to_split_pdf_page() -> None:
    assert local_pdf_page(lesson_page_start=10, absolute_page_number=10) == 1
    assert local_pdf_page(lesson_page_start=10, absolute_page_number=12) == 3
