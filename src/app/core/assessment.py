"""Assessment blueprint generation."""

from __future__ import annotations

from itertools import cycle

from app.core.models import AssessmentBlueprint, AssessmentItemSpec, LessonOutline, QuestionType
from app.errors import ValidationError


def build_assessment_blueprint(
    lesson: LessonOutline,
    min_questions: int = 10,
    max_questions: int = 20,
) -> AssessmentBlueprint:
    if min_questions < 1 or max_questions < min_questions:
        raise ValidationError("Invalid assessment question bounds")
    if not lesson.priority_codes:
        raise ValidationError("Lesson needs priority knowledge codes before assessment")

    target_count = min(max(len(lesson.priority_codes) * 3, min_questions), max_questions)
    codes = cycle(lesson.priority_codes)
    items: list[AssessmentItemSpec] = []

    for index in range(1, target_count + 1):
        if index == target_count:
            item_type = QuestionType.MENTAL_VISUALIZATION
            goal = "Solve by imagining the structure before writing symbols."
            mental = True
            difficulty = 3
        elif index <= max(2, target_count // 4):
            item_type = QuestionType.FOUNDATIONAL
            goal = "Check core definition and prerequisite recall."
            mental = False
            difficulty = 1
        elif index <= max(4, target_count // 2):
            item_type = QuestionType.PRACTICE
            goal = "Apply the method to a direct exercise."
            mental = False
            difficulty = 2
        else:
            item_type = QuestionType.EXTENSION
            goal = "Transfer the idea to a slightly deeper or mixed situation."
            mental = False
            difficulty = 3

        items.append(
            AssessmentItemSpec(
                sequence=index,
                question_type=item_type,
                knowledge_code=next(codes),
                difficulty=difficulty,
                cognitive_goal=goal,
                requires_mental_image=mental,
            )
        )

    return AssessmentBlueprint(lesson_title=lesson.title, items=tuple(items))


def count_mental_visualization_items(blueprint: AssessmentBlueprint) -> int:
    return sum(1 for item in blueprint.items if item.requires_mental_image)
