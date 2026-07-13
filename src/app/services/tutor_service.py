"""Tutor turn service for lesson-scoped LLM responses."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, replace

from app.adapters.pdf_text import extract_pdf_text
from app.adapters.textbook_splitter import LessonPdf, TextbookManifest, list_textbook_manifests, resolve_lesson_pdf
from app.config import AppConfig
from app.core.lesson_runtime import build_lesson_teaching_plan
from app.core.reading import validate_reading_task
from app.core.models import TeachingStage
from app.core.tutor_turn import (
    TutorTurnRequest,
    TutorTurnResponse,
    apply_tutor_guardrail,
    build_local_fallback_reply,
    build_tutor_input,
    build_tutor_instructions,
    extract_tutor_reply_metadata,
)
from app.errors import ProviderError, ValidationError
from app.services.mistake_service import record_assessment_mistake
from app.services.llm_provider import build_text_client
from app.repositories.learning_repository import LESSON_STAGE_ORDER, LearningRepository


def answer_tutor_turn(payload: Mapping[str, object], config: AppConfig) -> TutorTurnResponse:
    request, status = _build_request(payload, config)
    if status:
        return _finish_response(payload, request, _fallback_response(request, config, status), config)
    if config.llm_provider == "none":
        return _finish_response(payload, request, _fallback_response(request, config, "llm_disabled"), config)

    try:
        client = build_text_client(config)
        provider_response = client.generate_text(
            model=config.llm_model,
            instructions=build_tutor_instructions(
                request.subject,
                request.context_scope,
                request.lesson_mode,
                request.stage_kind,
                request.school_stage,
                request.general_teaching_mode,
            ),
            input_text=build_tutor_input(request),
        )
        metadata = extract_tutor_reply_metadata(provider_response.text)
        metadata_reply = metadata.reply or build_local_fallback_reply(request, reason="empty_provider_reply")
        reply, replaced = apply_tutor_guardrail(metadata_reply, request)
        replaced = replaced or not bool(metadata.reply)
        page_number = _validated_page_number(metadata.page_number, request)
        answer_status = "unknown" if replaced else metadata.answer_status
        mistake_recorded = False
        if request.lesson_mode == "assessment" and answer_status == "incorrect" and request.student_message.strip():
            record_assessment_mistake(
                subject=request.subject,
                lesson_id=request.lesson_id or request.lesson_title,
                question_id=request.question_id or f"{request.stage_id}:{len(request.conversation_history)}",
                error_reason=_latest_teacher_question(request) or request.student_message,
                wrong_answer=request.student_message,
                textbook_id=request.book_id or None,
                db_path=config.db_path,
            )
            mistake_recorded = True
        response = TutorTurnResponse(
            reply=reply,
            provider=config.llm_provider,
            model=provider_response.model,
            status="guardrail_replaced" if replaced else "ok",
            fallback_used=replaced,
            page_number=page_number,
            answer_status=answer_status,
            stage_complete=False if replaced else metadata.stage_complete,
            lesson_complete=False if replaced else metadata.lesson_complete,
            mistake_recorded=mistake_recorded,
            preview_evidence=metadata.preview_evidence,
            reading_task=_validated_reading_task(metadata.reading_task, request),
            metadata_status=request.metadata_status,
        )
        return _finish_response(payload, request, response, config)
    except ProviderError as exc:
        return _finish_response(payload, request, _fallback_response(request, config, exc.status), config)


def _build_request(payload: Mapping[str, object], config: AppConfig) -> tuple[TutorTurnRequest, str]:
    book_id = _payload_text(payload, "book_id")
    lesson_id = _payload_text(payload, "lesson_id")
    student_message = _payload_text(payload, "student_message")
    stage_id = _payload_text(payload, "stage_id")
    requested_stage_kind = _payload_text(payload, "stage_kind")
    lesson_mode = _payload_text(payload, "lesson_mode") or "teaching"
    if lesson_mode not in {"teaching", "assessment"}:
        lesson_mode = "teaching"

    selected = _select_lesson(book_id, lesson_id)
    if selected is None:
        return _request_from_payload(payload, student_message, ""), "missing_lesson"

    manifest, lesson = selected
    repository = LearningRepository(config.db_path)
    metadata = repository.get_textbook_metadata(book_id)
    current_stage_kind = repository.current_workspace_stage(book_id, lesson_id, lesson_mode)
    if current_stage_kind:
        if requested_stage_kind != current_stage_kind:
            stage_id = ""
        requested_stage_kind = current_stage_kind
    plan = build_lesson_teaching_plan(
        lesson_id=lesson.lesson_id,
        lesson_title=lesson.title,
        subject=manifest.subject,
        source_pdf_url=f"/lesson-pdf/{book_id}/{lesson_id}",
        page_start=lesson.page_start,
        page_end=lesson.page_end,
    )
    stage = _select_stage(plan.sessions[0].stages, stage_id, requested_stage_kind, lesson_mode)
    for session in plan.sessions:
        found = _select_stage(session.stages, stage_id, requested_stage_kind, lesson_mode)
        if found.stage_id == stage_id:
            stage = found
            break

    page_count = lesson.page_end - lesson.page_start + 1
    visible_page = _payload_int(payload, "visible_local_page", default=1)
    visible_page = min(max(visible_page, 1), page_count)
    lesson_excerpt = ""
    status = ""
    try:
        pdf_path = resolve_lesson_pdf(book_id, lesson_id)
        if pdf_path is None:
            status = "missing_lesson_pdf"
        else:
            extracted = extract_pdf_text(
                pdf_path,
                max_chars=config.llm_context_char_limit,
                focus_page=visible_page,
            )
            lesson_excerpt = extracted.text
            if extracted.readable_page_count == 0:
                status = "pdf_text_unavailable"
    except (ValidationError, OSError):
        status = "pdf_text_unavailable"

    return (
        TutorTurnRequest(
            lesson_title=lesson.title,
            subject=manifest.subject,
            context_scope=plan.context_scope,
            stage_id=stage.stage_id,
            stage_title=stage.title,
            stage_goal=stage.tutor_goal,
            learner_action=stage.learner_action,
            question_source=stage.question_source,
            page_label=_page_label(visible_page, lesson.page_start),
            lesson_excerpt=lesson_excerpt,
            student_message=student_message,
            stage_kind=stage.kind.value,
            lesson_mode=lesson_mode,
            page_number=visible_page,
            page_count=page_count,
            conversation_history=_conversation_history(payload),
            question_id=_payload_text(payload, "question_id"),
            lesson_id=lesson.lesson_id,
            book_id=book_id,
            session_id=_payload_text(payload, "session_id"),
            grade_level=str((metadata or {}).get("grade_level", manifest.grade_level)),
            school_stage=str((metadata or {}).get("school_stage", manifest.school_stage)),
            publisher=str((metadata or {}).get("publisher", manifest.publisher)),
            edition=str((metadata or {}).get("edition", manifest.edition)),
            general_teaching_mode=str(
                (metadata or {}).get("general_teaching_mode", manifest.general_teaching_mode)
            ),
            preview_diagnostic_summary=str(
                (repository.get_preview_evidence(book_id, lesson_id) or {}).get("diagnostic_summary", "")
            ),
            reading_focus=repository.reading_focus_for_lesson(book_id, lesson_id),
            metadata_status=str((metadata or {}).get("status", manifest.metadata_status)),
        ),
        (
            "metadata_waiting_model"
            if str((metadata or {}).get("status", manifest.metadata_status)) == "waiting_model"
            and str((metadata or {}).get("school_stage", manifest.school_stage)) == "unknown"
            else status
        ),
    )


def _fallback_response(request: TutorTurnRequest, config: AppConfig, status: str) -> TutorTurnResponse:
    return TutorTurnResponse(
        reply="",
        provider=config.llm_provider,
        model=config.llm_model,
        status=status,
        fallback_used=True,
        conversation_available=False,
        metadata_status=request.metadata_status,
        page_number=request.page_number,
        answer_status="unknown",
    )


def _request_from_payload(payload: Mapping[str, object], student_message: str, lesson_excerpt: str) -> TutorTurnRequest:
    return TutorTurnRequest(
        lesson_title=_payload_text(payload, "lesson_title") or "unknown",
        subject=_payload_text(payload, "subject") or "unknown",
        context_scope="lesson_pdf_only",
        stage_id=_payload_text(payload, "stage_id") or "unknown",
        stage_title=_payload_text(payload, "stage_title") or "unknown",
        stage_goal=_payload_text(payload, "stage_goal") or "Ask the learner to describe the visible page.",
        learner_action=_payload_text(payload, "learner_action") or "Explain what they notice.",
        question_source=_payload_text(payload, "question_source") or "lesson_pdf",
        page_label=_payload_text(payload, "page_label") or "unknown",
        lesson_excerpt=lesson_excerpt,
        student_message=student_message,
        stage_kind=_normalized_stage_kind(
            _payload_text(payload, "stage_kind"),
            _payload_text(payload, "stage_id"),
            _payload_text(payload, "lesson_mode") or "teaching",
        ),
        lesson_mode=_payload_text(payload, "lesson_mode") or "teaching",
        page_number=max(1, _payload_int(payload, "visible_local_page", default=1)),
        page_count=max(1, _payload_int(payload, "page_count", default=1)),
        conversation_history=_conversation_history(payload),
        question_id=_payload_text(payload, "question_id"),
        lesson_id=_payload_text(payload, "lesson_id"),
        book_id=_payload_text(payload, "book_id"),
        session_id=_payload_text(payload, "session_id"),
    )


def _select_lesson(book_id: str, lesson_id: str) -> tuple[TextbookManifest, LessonPdf] | None:
    if not book_id or not lesson_id:
        return None
    for manifest in list_textbook_manifests():
        if manifest.upload_id != book_id:
            continue
        for lesson in manifest.lessons:
            if lesson.lesson_id == lesson_id:
                return manifest, lesson
    return None


def _select_stage(
    stages: tuple[TeachingStage, ...],
    stage_id: str,
    stage_kind: str,
    lesson_mode: str,
) -> TeachingStage:
    normalized_kind = _normalized_stage_kind(stage_kind, stage_id, lesson_mode)
    for stage in stages:
        if stage.stage_id == stage_id:
            return stage
    for stage in stages:
        if stage.kind.value == normalized_kind:
            return stage
    return stages[0]


def _normalized_stage_kind(stage_kind: str, stage_id: str, lesson_mode: str) -> str:
    if stage_kind in LESSON_STAGE_ORDER:
        return stage_kind
    for candidate in LESSON_STAGE_ORDER:
        if candidate.replace("_", "-") in stage_id:
            return candidate
    aliases = {
        "preview": "preview_guide",
        "explain": "content_explanation",
        "textbook-practice": "textbook_exercise",
        "ai-practice": "ai_exercise",
        "report": "learning_report",
    }
    for suffix, candidate in aliases.items():
        if stage_id.endswith(suffix):
            return candidate
    return "textbook_exercise" if lesson_mode == "assessment" else "preview_guide"


def _page_label(local_page: int, lesson_page_start: int) -> str:
    return f"original page {lesson_page_start + local_page - 1}; lesson page {local_page}"


def _payload_text(payload: Mapping[str, object], key: str) -> str:
    value = payload.get(key)
    if value is None:
        return ""
    return str(value).strip()


def _payload_int(payload: Mapping[str, object], key: str, default: int) -> int:
    try:
        return int(payload.get(key, default))
    except (TypeError, ValueError):
        return default


def _conversation_history(payload: Mapping[str, object]) -> tuple[str, ...]:
    raw_history = payload.get("conversation_history")
    if not isinstance(raw_history, list):
        return ()
    rows: list[str] = []
    total_chars = 0
    for raw_item in raw_history[-16:]:
        if not isinstance(raw_item, Mapping):
            continue
        role = str(raw_item.get("role", "")).casefold()
        text = str(raw_item.get("text", "")).strip()
        if role not in {"teacher", "student"} or not text:
            continue
        row = f"{role}: {text[:800]}"
        if total_chars + len(row) > 6000:
            break
        rows.append(row)
        total_chars += len(row)
    return tuple(rows)


def _validated_page_number(page_number: int | None, request: TutorTurnRequest) -> int:
    if page_number is None or page_number < 1 or page_number > request.page_count:
        return request.page_number
    return page_number


def _finish_response(
    payload: Mapping[str, object],
    request: TutorTurnRequest,
    response: TutorTurnResponse,
    config: AppConfig,
) -> TutorTurnResponse:
    if not response.conversation_available:
        return response
    if not request.book_id or not request.lesson_id:
        return response
    repository = LearningRepository(config.db_path)
    session_id = repository.ensure_session(
        session_id=request.session_id or None,
        textbook_id=request.book_id,
        lesson_id=request.lesson_id,
        subject=request.subject,
        lesson_title=request.lesson_title,
        mode=request.lesson_mode,
        current_page=response.page_number,
    )
    repository.mark_lesson_stage_active(
        textbook_id=request.book_id,
        lesson_id=request.lesson_id,
        stage_kind=request.stage_kind,
        session_id=session_id,
    )
    client_turn_id = request.question_id or f"turn-{len(request.conversation_history) + 1}"
    if request.student_message.strip():
        repository.append_turn(
            session_id=session_id,
            client_turn_id=client_turn_id,
            role="student",
            text_content=request.student_message,
            page_number=request.page_number,
            answer_status=response.answer_status,
        )
    turn_id = repository.append_turn(
        session_id=session_id,
        client_turn_id=client_turn_id,
        role="teacher",
        text_content=response.reply,
        page_number=response.page_number,
        answer_status=response.answer_status,
    )
    persisted_reading_task = None
    if response.reading_task and request.stage_kind == "preview_guide":
        persisted_reading_task = repository.create_reading_task(
            textbook_id=request.book_id,
            lesson_id=request.lesson_id,
            page_number=int(response.reading_task["page_number"]),
            reading_mode=str(response.reading_task["mode"]),
            language=str(response.reading_task["language"]),
            target_text=str(response.reading_task["text"]),
            prompt_version=response.prompt_version,
        )
    stage_result = {
        "stage_complete": False,
        "next_stage_kind": "",
        "lesson_complete": False,
    }
    should_complete = response.stage_complete or response.lesson_complete
    if request.stage_kind == "preview_guide":
        evidence = repository.upsert_preview_evidence(
            textbook_id=request.book_id,
            lesson_id=request.lesson_id,
            evidence_keys=response.preview_evidence,
            diagnostic_summary=request.student_message,
        )
        should_complete = bool(evidence.get("complete"))
    if should_complete:
        stage_result = repository.complete_lesson_stage(
            textbook_id=request.book_id,
            lesson_id=request.lesson_id,
            stage_kind=request.stage_kind,
            session_id=session_id,
        )
    return replace(
        response,
        session_id=session_id,
        turn_id=turn_id,
        stage_complete=bool(stage_result["stage_complete"]),
        next_stage_kind=str(stage_result["next_stage_kind"]),
        lesson_complete=bool(stage_result["lesson_complete"]),
        reading_task=persisted_reading_task,
    )


def _latest_teacher_question(request: TutorTurnRequest) -> str:
    for row in reversed(request.conversation_history):
        if row.startswith("teacher: "):
            return row.removeprefix("teacher: ").strip()
    return ""


def _validated_reading_task(
    payload: dict[str, object] | None,
    request: TutorTurnRequest,
) -> dict[str, object] | None:
    if payload is None or request.stage_kind != "preview_guide":
        return None
    try:
        task = validate_reading_task(
            payload,
            subject=request.subject,
            school_stage=request.school_stage,
            lesson_excerpt=request.lesson_excerpt,
            page_count=request.page_count,
        )
    except ValueError:
        return None
    return asdict(task)
