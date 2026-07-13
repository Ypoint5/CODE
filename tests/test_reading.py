from pathlib import Path

import pytest

from app.config import AppConfig
from app.core.reading import (
    build_reading_script,
    match_reading_content,
    pronunciation_stars,
    reading_strategy,
    validate_reading_task,
)
from app.errors import ValidationError
from app.repositories.learning_repository import LearningRepository
from app.services import reading_service


def _config(db_path: str) -> AppConfig:
    return AppConfig(
        db_path=db_path,
        raw_data_dir="data/raw",
        processed_data_dir="data/processed",
        cache_dir="data/cache",
        state_dir="data/state",
        upload_dir="data/uploads",
        vector_store_dir="data/vector_store",
        llm_provider="openai",
        llm_model="gpt-test",
        llm_context_char_limit=2000,
        stt_provider="none",
        tts_provider="none",
        max_workers=1,
        timeout_seconds=3,
        openai_api_key_configured=True,
        openai_base_url="https://api.openai.test",
    )


def test_reading_task_must_be_verbatim_current_lesson_text() -> None:
    excerpt = "[lesson_page=2]\n春天来了，小草从土里探出头来。\n[lesson_page=3]\n下一段。"

    task = validate_reading_task(
        {
            "page_number": 2,
            "mode": "listen_follow",
            "language": "zh-CN",
            "text": "春天来了，小草从土里探出头来。",
        },
        subject="chinese",
        school_stage="primary",
        lesson_excerpt=excerpt,
        page_count=4,
    )

    assert task.page_number == 2
    assert task.text == "春天来了，小草从土里探出头来。"
    with pytest.raises(ValueError, match="verbatim"):
        validate_reading_task(
            {**task.__dict__, "text": "模型自己编造的朗读内容"},
            subject="chinese",
            school_stage="primary",
            lesson_excerpt=excerpt,
            page_count=4,
        )


def test_reading_strategy_is_subject_and_school_stage_specific() -> None:
    assert "示范" in reading_strategy("chinese", "primary")
    assert "古诗文" in reading_strategy("chinese", "senior_high")
    assert "跟读" in reading_strategy("english", "primary")
    assert "分角色" in reading_strategy("english", "junior_high")
    assert reading_strategy("math", "primary") == ""


def test_reading_script_uses_verbatim_body_sentences_with_page_evidence() -> None:
    excerpt = (
        "[lesson_page=1]\nUnit 1\nMy school\n"
        "This is my school. It is big!\nWords and expressions\nclassroom library\n"
        "[lesson_page=2]\nRead and answer.\nWhere is the library?\n"
        "The library is next to the classroom.\n"
    )

    sentences = build_reading_script(excerpt, subject="english")

    assert [(row.page_number, row.text) for row in sentences] == [
        (1, "This is my school."),
        (1, "It is big!"),
        (2, "The library is next to the classroom."),
    ]
    normalized_source = "".join(excerpt.split())
    assert all("".join(row.text.split()) in normalized_source for row in sentences)


@pytest.mark.parametrize(
    ("score", "stars"),
    ((69.99, 1), (70.0, 2), (90.0, 2), (90.01, 3)),
)
def test_pronunciation_star_boundaries(score: float, stars: int) -> None:
    assert pronunciation_stars(score) == stars


def test_chinese_and_english_content_matching_never_claims_pronunciation_scoring() -> None:
    chinese = match_reading_content(
        "春天来了，小草绿了。",
        "春天来了，小草了。",
        language="zh-CN",
        transcript_confidence=0.92,
    )
    english = match_reading_content(
        "The little bird can fly.",
        "The bird can fly.",
        language="en-US",
        transcript_confidence=0.9,
    )

    assert chinese.status == "needs_practice"
    assert chinese.match_ratio < 1
    assert chinese.differences
    assert english.status == "needs_practice"
    assert any("little" in item for item in english.differences)
    assert "pronunciation" not in chinese.__dict__


def test_low_confidence_recognition_does_not_report_misread_fragments() -> None:
    result = match_reading_content(
        "春天来了",
        "听不清楚",
        language="zh-CN",
        transcript_confidence=0.2,
    )

    assert result.status == "low_confidence"
    assert result.differences == ()


def test_reading_attempt_records_focus_without_creating_wrong_book_entry(tmp_path: Path) -> None:
    repository = LearningRepository(str(tmp_path / "stu.sqlite3"))
    source = tmp_path / "book.pdf"
    source.write_bytes(b"book")
    repository.upsert_textbook(
        textbook_id="book-1",
        title="Chinese",
        subject="chinese",
        source_path=str(source),
        content_hash="book",
        status="ready",
        uploaded_at="2026-07-13T00:00:00+00:00",
        sections=[
            {
                "section_id": "section-1",
                "lesson_id": "lesson-1",
                "title": "Spring",
                "page_start": 1,
                "page_end": 2,
                "display_order": 1,
                "pdf_path": str(source),
            }
        ],
    )
    task = repository.create_reading_task(
        textbook_id="book-1",
        lesson_id="lesson-1",
        page_number=1,
        reading_mode="independent",
        language="zh-CN",
        target_text="春天来了，小草绿了。",
        prompt_version="test",
    )
    repository.record_reading_attempt(
        reading_task_id=task["reading_task_id"],
        transcript="春天来了，小草了。",
        transcript_confidence=0.9,
        match_ratio=0.8,
        match_status="needs_practice",
        differences=("漏读：绿",),
        recognition_source="browser",
        matcher_version="test",
    )

    assert repository.reading_focus_for_lesson("book-1", "lesson-1") == ("漏读：绿",)
    assert repository.list_mistakes({}) == []
    preview = repository.get_preview_evidence("book-1", "lesson-1")
    assert preview is not None
    assert "reading_attempted" in preview["evidence_keys"]
    assert preview["complete"] is False


def test_precise_reading_rejects_mime_type_even_when_suffix_is_allowed(tmp_path: Path) -> None:
    repository = LearningRepository(str(tmp_path / "stu.sqlite3"))

    with pytest.raises(ValidationError, match="format"):
        reading_service.record_precise_reading_attempt(
            repository,
            _config(repository.db_path),
            reading_task_id="missing",
            audio_bytes=b"not-audio",
            filename="reading.webm",
            mime_type="text/plain",
        )
    with pytest.raises(ValidationError, match="format"):
        reading_service.record_precise_reading_attempt(
            repository,
            _config(repository.db_path),
            reading_task_id="missing",
            audio_bytes=b"not-audio",
            filename="reading.webm",
            mime_type="audio/mp4",
        )


def test_precise_reading_uses_existing_key_without_persisting_audio(monkeypatch, tmp_path: Path) -> None:
    repository = LearningRepository(str(tmp_path / "stu.sqlite3"))
    source = tmp_path / "book.pdf"
    source.write_bytes(b"book")
    repository.upsert_textbook(
        textbook_id="book-1",
        title="Chinese",
        subject="chinese",
        source_path=str(source),
        content_hash="book",
        status="ready",
        uploaded_at="2026-07-13T00:00:00+00:00",
        sections=[
            {
                "section_id": "section-1",
                "lesson_id": "lesson-1",
                "title": "Spring",
                "page_start": 1,
                "page_end": 2,
                "display_order": 1,
                "pdf_path": str(source),
            }
        ],
    )
    task = repository.create_reading_task(
        textbook_id="book-1",
        lesson_id="lesson-1",
        page_number=1,
        reading_mode="independent",
        language="zh-CN",
        target_text="春天来了。",
        prompt_version="test",
    )
    captured = {}

    class _Client:
        def __init__(self, **kwargs) -> None:
            captured["api_key"] = kwargs["api_key"]

        def transcribe_audio(self, **kwargs):
            captured["audio"] = kwargs["audio_bytes"]
            return type("Transcription", (), {"text": "春天来了。"})()

    monkeypatch.setattr(reading_service, "OpenAIResponsesClient", _Client)
    monkeypatch.setattr(reading_service, "get_openai_api_key", lambda: "configured-test-key")

    result = reading_service.record_precise_reading_attempt(
        repository,
        _config(repository.db_path),
        reading_task_id=task["reading_task_id"],
        audio_bytes=b"short-audio",
        filename="reading.webm",
        mime_type="audio/webm",
    )

    assert result["match_status"] == "matched"
    assert captured == {"api_key": "configured-test-key", "audio": b"short-audio"}
    assert not list(tmp_path.rglob("*.webm"))
