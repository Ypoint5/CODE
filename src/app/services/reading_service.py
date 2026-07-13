"""Reading-task transcription and content-only matching orchestration."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.adapters.openai_llm import OpenAIResponsesClient
from app.config import AppConfig, get_openai_api_key
from app.core.reading import match_reading_content
from app.errors import ProviderError, ValidationError
from app.repositories.learning_repository import LearningRepository


ALLOWED_AUDIO_SUFFIXES = {".webm", ".wav", ".mp3", ".m4a", ".ogg"}
ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp4",
    "audio/ogg",
    "application/ogg",
}
AUDIO_MIME_SUFFIXES = {
    "audio/webm": {".webm"},
    "audio/wav": {".wav"},
    "audio/x-wav": {".wav"},
    "audio/mpeg": {".mp3"},
    "audio/mp4": {".m4a"},
    "audio/ogg": {".ogg"},
    "application/ogg": {".ogg"},
}
MAX_TRANSCRIPT_CHARS = 6000


def record_browser_reading_attempt(
    repository: LearningRepository,
    *,
    reading_task_id: str,
    transcript: str,
    transcript_confidence: float | None,
) -> dict[str, Any]:
    return _match_and_record(
        repository,
        reading_task_id=reading_task_id,
        transcript=transcript,
        transcript_confidence=transcript_confidence,
        recognition_source="browser",
    )


def record_precise_reading_attempt(
    repository: LearningRepository,
    config: AppConfig,
    *,
    reading_task_id: str,
    audio_bytes: bytes,
    filename: str,
    mime_type: str,
) -> dict[str, Any]:
    suffix = Path(filename).suffix.casefold()
    normalized_mime = mime_type.partition(";")[0].strip().casefold()
    if (
        suffix not in ALLOWED_AUDIO_SUFFIXES
        or normalized_mime not in ALLOWED_AUDIO_MIME_TYPES
        or suffix not in AUDIO_MIME_SUFFIXES.get(normalized_mime, set())
    ):
        raise ValidationError("Unsupported reading audio format")
    if not config.openai_api_key_configured:
        raise ProviderError("openai", "missing_api_key", "OpenAI API key is not configured")
    task = repository.get_reading_task(reading_task_id)
    if task is None:
        raise ValidationError("Reading task was not found")
    client = OpenAIResponsesClient(
        api_key=get_openai_api_key() or "",
        base_url=config.openai_base_url,
        timeout_seconds=config.timeout_seconds,
    )
    language = "zh" if str(task["language"]).casefold().startswith("zh") else "en"
    transcription = client.transcribe_audio(
        audio_bytes=audio_bytes,
        filename=filename,
        language=language,
    )
    return _match_and_record(
        repository,
        reading_task_id=reading_task_id,
        transcript=transcription.text,
        transcript_confidence=None,
        recognition_source="openai_transcription",
    )


def _match_and_record(
    repository: LearningRepository,
    *,
    reading_task_id: str,
    transcript: str,
    transcript_confidence: float | None,
    recognition_source: str,
) -> dict[str, Any]:
    task = repository.get_reading_task(reading_task_id)
    if task is None:
        raise ValidationError("Reading task was not found")
    cleaned_transcript = " ".join(transcript.split()).strip()
    if not cleaned_transcript or len(cleaned_transcript) > MAX_TRANSCRIPT_CHARS:
        raise ValidationError("Reading transcript is empty or too long")
    match = match_reading_content(
        str(task["target_text"]),
        cleaned_transcript,
        language=str(task["language"]),
        transcript_confidence=transcript_confidence,
    )
    attempt = repository.record_reading_attempt(
        reading_task_id=reading_task_id,
        transcript=match.transcript,
        transcript_confidence=transcript_confidence,
        match_ratio=match.match_ratio,
        match_status=match.status,
        differences=match.differences,
        recognition_source=recognition_source,
        matcher_version=match.matcher_version,
    )
    return {
        **attempt,
        "target_text": str(task["target_text"]),
        "language": str(task["language"]),
    }
