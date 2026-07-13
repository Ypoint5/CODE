from app.core.assessment import build_assessment_blueprint, count_mental_visualization_items
from app.core.exam_weighting import rank_knowledge_points
from app.core.lesson_planner import build_lesson_outline
from app.core.models import ExamSignal, LessonPhase, KnowledgePoint, QuestionType, Subject


def _weighted_points():
    points = [
        KnowledgePoint(
            code="math.geometry.similarity",
            title="Triangle Similarity",
            subject=Subject.MATH,
            prerequisites=("math.geometry.angle",),
        ),
        KnowledgePoint(
            code="math.geometry.angle",
            title="Angle Relations",
            subject=Subject.MATH,
        ),
        KnowledgePoint(
            code="math.algebra.ratio",
            title="Ratios",
            subject=Subject.MATH,
        ),
    ]
    signals = [
        ExamSignal("math.geometry.similarity", 2025, "exam-2025", question_count=2, score_points=8),
        ExamSignal("math.geometry.angle", 2024, "exam-2024", question_count=1, score_points=4),
        ExamSignal("math.algebra.ratio", 2020, "exam-2020", question_count=1, score_points=2),
    ]
    return rank_knowledge_points(points, signals, current_year=2026)


def test_lesson_outline_uses_surface_point_line_surface_order() -> None:
    outline = build_lesson_outline(
        subject=Subject.MATH,
        weighted_points=_weighted_points(),
        lesson_title="Similarity Basics",
    )

    assert [segment.phase for segment in outline.segments] == [
        LessonPhase.SURFACE_START,
        LessonPhase.POINT,
        LessonPhase.LINE,
        LessonPhase.SURFACE_END,
    ]
    assert outline.pre_class_check_count >= 3
    assert "math.geometry.similarity" in outline.priority_codes


def test_assessment_blueprint_has_10_to_20_items_and_one_mental_visualization() -> None:
    outline = build_lesson_outline(
        subject=Subject.MATH,
        weighted_points=_weighted_points(),
        lesson_title="Similarity Basics",
    )

    blueprint = build_assessment_blueprint(outline)

    assert 10 <= len(blueprint.items) <= 20
    assert count_mental_visualization_items(blueprint) == 1
    assert blueprint.items[-1].question_type == QuestionType.MENTAL_VISUALIZATION
