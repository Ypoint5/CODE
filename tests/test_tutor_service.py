from dataclasses import replace
from pathlib import Path

from app.adapters.openai_llm import OpenAITextResponse
from app.config import AppConfig
from app.core.tutor_turn import TutorTurnRequest
from app.db.connection import connect_database
from app.repositories.learning_repository import LearningRepository
from app.services import tutor_service


def _config(db_path: str = "data/test.sqlite3") -> AppConfig:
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


def _seed_lesson(repository: LearningRepository, tmp_path: Path) -> None:
    source = tmp_path / "seed-book.pdf"
    source.write_bytes(b"book")
    repository.upsert_textbook(
        textbook_id="book-1",
        title="Math",
        subject="math",
        source_path=str(source),
        content_hash="book-hash",
        status="ready",
        uploaded_at="2026-07-01T00:00:00+00:00",
        sections=[
            {
                "section_id": "book-1:lesson-1",
                "lesson_id": "lesson-1",
                "title": "Linear equations",
                "page_start": 1,
                "page_end": 4,
                "display_order": 1,
                "pdf_path": str(source),
                "content_excerpt": "",
                "content_hash": "section-hash",
            }
        ],
    )


def test_incorrect_assessment_records_the_teacher_question(monkeypatch) -> None:
    request = TutorTurnRequest(
        lesson_title="Geometry",
        subject="math",
        context_scope="lesson_pdf_only",
        stage_id="s1-textbook-practice",
        stage_title="Textbook exercises",
        stage_goal="Guide one exercise.",
        learner_action="Try one answer.",
        question_source="textbook",
        page_label="lesson page 4",
        lesson_excerpt="[lesson_page=4] Exercise one",
        student_message="My attempt",
        lesson_mode="assessment",
        page_number=4,
        page_count=8,
        conversation_history=("teacher: Which solid has six square faces?", "student: My attempt"),
        question_id="assessment-2",
        lesson_id="lesson-001",
    )
    recorded = {}

    class _Client:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate_text(self, **_kwargs) -> OpenAITextResponse:
            return OpenAITextResponse(
                text="Look at the faces again. [[PAGE:4]][[RESULT:incorrect]]",
                model="gpt-test",
                response_id="response-1",
            )

    monkeypatch.setattr(tutor_service, "_build_request", lambda payload, config: (request, ""))
    monkeypatch.setattr(tutor_service, "build_text_client", lambda _config: _Client())
    monkeypatch.setattr(
        tutor_service,
        "record_assessment_mistake",
        lambda **kwargs: recorded.update(kwargs),
    )

    response = tutor_service.answer_tutor_turn({}, _config())

    assert response.answer_status == "incorrect"
    assert response.mistake_recorded is True
    assert recorded["lesson_id"] == "lesson-001"
    assert recorded["question_id"] == "assessment-2"
    assert recorded["error_reason"] == "Which solid has six square faces?"


def test_stage_completion_advances_to_next_persisted_stage(monkeypatch, tmp_path: Path) -> None:
    config = _config(str(tmp_path / "stu.sqlite3"))
    repository = LearningRepository(config.db_path)
    source = tmp_path / "book.pdf"
    source.write_bytes(b"book")
    repository.upsert_textbook(
        textbook_id="book-1",
        title="Math",
        subject="math",
        source_path=str(source),
        content_hash="book-hash",
        status="ready",
        uploaded_at="2026-07-01T00:00:00+00:00",
        sections=[
            {
                "section_id": "book-1:lesson-1",
                "lesson_id": "lesson-1",
                "title": "Linear equations",
                "page_start": 1,
                "page_end": 4,
                "display_order": 1,
                "pdf_path": str(source),
                "content_excerpt": "",
                "content_hash": "section-hash",
            }
        ],
    )
    request = TutorTurnRequest(
        lesson_title="Linear equations",
        subject="math",
        context_scope="lesson_pdf_only",
        stage_id="s1-preview",
        stage_title="Preview guide",
        stage_goal="Ask what the learner notices.",
        learner_action="State one observation.",
        question_source="teacher_prompt",
        page_label="lesson page 1",
        lesson_excerpt="A linear equation.",
        student_message="I notice one unknown.",
        stage_kind="preview_guide",
        page_number=1,
        page_count=4,
        question_id="preview-1",
        lesson_id="lesson-1",
        book_id="book-1",
    )

    class _Client:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate_text(self, **_kwargs) -> OpenAITextResponse:
            return OpenAITextResponse(
                text=(
                    "预习观察已经完成。[[PAGE:1]][[RESULT:correct]][[STAGE_COMPLETE]]"
                    "[[PREVIEW_EVIDENCE:material_engaged,prior_knowledge,initial_understanding,uncertainty]]"
                ),
                model="gpt-test",
                response_id="response-stage",
            )

    monkeypatch.setattr(tutor_service, "_build_request", lambda payload, current_config: (request, ""))
    monkeypatch.setattr(tutor_service, "build_text_client", lambda _config: _Client())

    response = tutor_service.answer_tutor_turn({}, config)
    progress = repository.lesson_progress("book-1", "lesson-1")

    assert response.stage_complete is True
    assert response.next_stage_kind == "content_explanation"
    assert response.lesson_complete is False
    assert response.session_id
    assert progress is not None
    assert progress["completed_count"] == 1
    assert set(response.preview_evidence) == {
        "material_engaged", "prior_knowledge", "initial_understanding", "uncertainty"
    }


def test_unavailable_provider_disables_conversation_without_writes(monkeypatch, tmp_path: Path) -> None:
    config = replace(
        _config(str(tmp_path / "fallback.sqlite3")),
        llm_provider="none",
        openai_api_key_configured=False,
    )
    repository = LearningRepository(config.db_path)
    _seed_lesson(repository, tmp_path)
    request = TutorTurnRequest(
        lesson_title="Linear equations",
        subject="math",
        context_scope="lesson_pdf_only",
        stage_id="s1-preview",
        stage_title="Preview guide",
        stage_goal="Ask what the learner notices.",
        learner_action="State one observation.",
        question_source="teacher_prompt",
        page_label="lesson page 1",
        lesson_excerpt="A linear equation.",
        student_message="",
        stage_kind="preview_guide",
        page_number=1,
        page_count=4,
        question_id="preview-start",
        lesson_id="lesson-1",
        book_id="book-1",
    )
    monkeypatch.setattr(tutor_service, "_build_request", lambda payload, current_config: (request, ""))

    response = tutor_service.answer_tutor_turn({}, config)
    progress = repository.lesson_progress("book-1", "lesson-1")
    with connect_database(repository.db_path) as connection:
        session_count = connection.execute("SELECT COUNT(*) FROM stu_lesson_sessions").fetchone()[0]
        turn_count = connection.execute("SELECT COUNT(*) FROM stu_conversation_turns").fetchone()[0]
        stage_count = connection.execute("SELECT COUNT(*) FROM stu_lesson_stage_progress").fetchone()[0]

    assert response.fallback_used is True
    assert response.conversation_available is False
    assert response.status == "llm_disabled"
    assert response.stage_complete is False
    assert response.lesson_complete is False
    assert progress is not None
    assert progress["overall_status"] == "not_started"
    assert progress["completed_count"] == 0
    assert session_count == turn_count == stage_count == 0


def test_successful_preview_persists_only_validated_verbatim_reading_task(monkeypatch, tmp_path: Path) -> None:
    config = _config(str(tmp_path / "reading.sqlite3"))
    repository = LearningRepository(config.db_path)
    _seed_lesson(repository, tmp_path)
    request = TutorTurnRequest(
        lesson_title="Spring",
        subject="chinese",
        context_scope="lesson_pdf_only",
        stage_id="s1-preview",
        stage_title="Preview guide",
        stage_goal="Observe and form an initial question.",
        learner_action="Read the selected sentence.",
        question_source="teacher_prompt",
        page_label="lesson page 1",
        lesson_excerpt="[lesson_page=1]\n春天来了，小草绿了。",
        student_message="",
        stage_kind="preview_guide",
        page_number=1,
        page_count=4,
        question_id="preview-reading",
        lesson_id="lesson-1",
        book_id="book-1",
        school_stage="primary",
    )

    class _Client:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate_text(self, **_kwargs) -> OpenAITextResponse:
            return OpenAITextResponse(
                text=(
                    "请先看一看这句话，再试着读出来。"
                    '[[READING_TASK:{"page_number":1,"mode":"listen_follow",'
                    '"language":"zh-CN","text":"春天来了，小草绿了。"}]]'
                    "[[PAGE:1]][[RESULT:unknown]]"
                ),
                model="gpt-test",
                response_id="response-reading",
            )

    monkeypatch.setattr(tutor_service, "_build_request", lambda payload, current_config: (request, ""))
    monkeypatch.setattr(tutor_service, "build_text_client", lambda _config: _Client())

    response = tutor_service.answer_tutor_turn({}, config)

    assert response.reading_task is not None
    stored = repository.get_reading_task(str(response.reading_task["reading_task_id"]))
    assert stored is not None
    assert stored["target_text"] == "春天来了，小草绿了。"
    assert "READING_TASK" not in response.reply


def test_selected_gemini_provider_is_used_for_tutor_text(monkeypatch) -> None:
    request = TutorTurnRequest(
        lesson_title="Maps",
        subject="geography",
        context_scope="lesson_pdf_only",
        stage_id="s1-preview",
        stage_title="Preview guide",
        stage_goal="Observe the map.",
        learner_action="Describe one pattern.",
        question_source="teacher_prompt",
        page_label="lesson page 1",
        lesson_excerpt="A map legend.",
        student_message="",
        stage_kind="preview_guide",
        page_number=1,
        page_count=2,
    )
    captured = {}

    class _GeminiClient:
        def generate_text(self, **kwargs) -> OpenAITextResponse:
            captured.update(kwargs)
            return OpenAITextResponse(
                text="先观察图例。[[PAGE:1]][[RESULT:unknown]]",
                model="gemini-3.5-flash",
                response_id="gemini-turn",
            )

    config = replace(
        _config(),
        llm_provider="gemini",
        llm_model="gemini-3.5-flash",
        openai_api_key_configured=False,
        google_ai_api_key_configured=True,
    )
    monkeypatch.setattr(tutor_service, "_build_request", lambda payload, current_config: (request, ""))
    monkeypatch.setattr(tutor_service, "build_text_client", lambda current_config: _GeminiClient())

    response = tutor_service.answer_tutor_turn({}, config)

    assert response.provider == "gemini"
    assert response.model == "gemini-3.5-flash"
    assert captured["model"] == "gemini-3.5-flash"
