from app.core.mistake_book import MistakeBook


def test_mistake_book_merges_repeated_mistake() -> None:
    book = MistakeBook()

    first = book.record_mistake(
        student_id="student-1",
        knowledge_code="math.geometry.angle",
        question_id="q1",
        lesson_id="lesson-1",
        error_reason="confused supplementary and complementary angles",
        tags={"angle"},
        occurred_at="2026-07-05T00:00:00+00:00",
    )
    second = book.record_mistake(
        student_id="student-1",
        knowledge_code="math.geometry.angle",
        question_id="q1",
        lesson_id="lesson-1",
        error_reason="still mixed up angle relation",
        tags={"review"},
        occurred_at="2026-07-06T00:00:00+00:00",
    )

    assert first is second
    assert second.attempts == 2
    assert second.tags == {"angle", "review"}


def test_review_queue_prioritizes_unreviewed_repeated_mistakes() -> None:
    book = MistakeBook()
    book.record_mistake("student-1", "kp-a", "q1", "lesson-1", "reason", occurred_at="2026-07-05T00:00:00+00:00")
    book.record_mistake("student-1", "kp-b", "q2", "lesson-1", "reason", occurred_at="2026-07-06T00:00:00+00:00")
    book.record_mistake("student-1", "kp-b", "q2", "lesson-1", "reason", occurred_at="2026-07-06T00:00:00+00:00")
    book.mark_reviewed("student-1", "kp-a", "q1")

    queue = book.build_review_queue("student-1")

    assert queue[0].knowledge_code == "kp-b"
    assert queue[0].attempts == 2
