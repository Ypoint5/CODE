from app.core.exam_weighting import calculate_recency_weight, rank_knowledge_points
from app.core.models import ExamSignal, KnowledgePoint, Subject
from app.errors import ValidationError


def test_recent_exam_signal_weights_more_than_old_signal() -> None:
    recent = calculate_recency_weight(2025, current_year=2026)
    old = calculate_recency_weight(2018, current_year=2026)

    assert recent > old


def test_rank_knowledge_points_assigns_higher_stars_to_recent_frequent_points() -> None:
    points = [
        KnowledgePoint(code="math.geometry.angle", title="Angles", subject=Subject.MATH),
        KnowledgePoint(code="math.algebra.linear", title="Linear Equations", subject=Subject.MATH),
    ]
    signals = [
        ExamSignal(
            knowledge_code="math.geometry.angle",
            exam_year=2025,
            source_id="exam-2025",
            question_count=3,
            score_points=10,
        ),
        ExamSignal(
            knowledge_code="math.algebra.linear",
            exam_year=2018,
            source_id="exam-2018",
            question_count=1,
            score_points=3,
        ),
    ]

    ranked = rank_knowledge_points(points, signals, current_year=2026)

    assert ranked[0].point.code == "math.geometry.angle"
    assert ranked[0].star_level > ranked[1].star_level
    assert ranked[0].source_ids == ("exam-2025",)


def test_rank_knowledge_points_rejects_unknown_signal_code() -> None:
    points = [KnowledgePoint(code="known", title="Known", subject=Subject.MATH)]
    signals = [ExamSignal(knowledge_code="missing", exam_year=2025, source_id="exam")]

    try:
        rank_knowledge_points(points, signals, current_year=2026)
    except ValidationError as exc:
        assert "unknown knowledge codes" in str(exc)
    else:
        raise AssertionError("Expected ValidationError")
