"""Exam-signal weighting for knowledge-point prioritization."""

from __future__ import annotations

from collections import defaultdict
from datetime import date

from app.core.models import ExamSignal, KnowledgePoint, StarLevel, WeightedKnowledgePoint
from app.errors import ValidationError


def calculate_recency_weight(
    exam_year: int,
    current_year: int | None = None,
    half_life_years: float = 3.0,
) -> float:
    if half_life_years <= 0:
        raise ValidationError("half_life_years must be positive")
    current = current_year or date.today().year
    age = max(current - exam_year, 0)
    return 0.5 ** (age / half_life_years)


def star_from_normalized_weight(weight: float) -> StarLevel:
    if weight >= 0.8:
        return StarLevel.FIVE
    if weight >= 0.6:
        return StarLevel.FOUR
    if weight >= 0.35:
        return StarLevel.THREE
    if weight >= 0.15:
        return StarLevel.TWO
    return StarLevel.ONE


def rank_knowledge_points(
    points: list[KnowledgePoint],
    signals: list[ExamSignal],
    current_year: int | None = None,
) -> list[WeightedKnowledgePoint]:
    point_by_code = {point.code: point for point in points}
    unknown = sorted({signal.knowledge_code for signal in signals} - set(point_by_code))
    if unknown:
        raise ValidationError(f"Exam signals reference unknown knowledge codes: {', '.join(unknown)}")

    score_by_code: dict[str, float] = defaultdict(float)
    evidence_count: dict[str, int] = defaultdict(int)
    source_ids: dict[str, set[str]] = defaultdict(set)

    for signal in signals:
        if signal.question_count < 0 or signal.score_points < 0:
            raise ValidationError("Exam signal counts and scores must be non-negative")
        weight = calculate_recency_weight(signal.exam_year, current_year=current_year)
        score_by_code[signal.knowledge_code] += weight * (signal.question_count + signal.score_points)
        evidence_count[signal.knowledge_code] += 1
        source_ids[signal.knowledge_code].add(signal.source_id)

    max_score = max(score_by_code.values(), default=0.0)
    ranked: list[WeightedKnowledgePoint] = []
    for point in points:
        raw_score = score_by_code.get(point.code, 0.0)
        normalized = raw_score / max_score if max_score else 0.0
        ranked.append(
            WeightedKnowledgePoint(
                point=point,
                raw_score=round(raw_score, 6),
                normalized_weight=round(normalized, 6),
                star_level=star_from_normalized_weight(normalized),
                evidence_count=evidence_count.get(point.code, 0),
                source_ids=tuple(sorted(source_ids.get(point.code, set()))),
            )
        )

    return sorted(
        ranked,
        key=lambda item: (-item.star_level, -item.normalized_weight, item.point.title),
    )
