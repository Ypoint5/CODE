from pathlib import Path
from types import SimpleNamespace

from app.adapters.openai_llm import OpenAITextResponse
from app.adapters.textbook_splitter import TextbookManifest
from app.config import AppConfig
from app.services import textbook_service
from app.repositories.learning_repository import LearningRepository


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


def test_low_confidence_manifest_uses_strict_model_metadata(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "scan.pdf"
    source.write_bytes(b"pdf")
    manifest = TextbookManifest(
        upload_id="book-1",
        original_filename="scan.pdf",
        subject="other",
        source_pdf_path=str(source),
        output_dir=str(tmp_path),
        status="needs_manual_toc",
        created_at="2026-07-12T00:00:00+00:00",
        lessons=[],
        metadata_status="waiting_model",
    )

    class _Client:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate_text(self, **_kwargs) -> OpenAITextResponse:
            return OpenAITextResponse(
                text=(
                    '{"subject":"geography","grade_level":"7","school_stage":"junior_high",'
                    '"publisher":"人民教育出版社","edition":"人教版","volume":"上册",'
                    '"general_teaching_mode":"","confidence":0.92,'
                    '"evidence":["目录包含地图和地球章节"]}'
                ),
                model="gpt-test",
                response_id="metadata-1",
            )

    monkeypatch.setattr(textbook_service, "build_text_client", lambda _config: _Client())
    monkeypatch.setattr(
        textbook_service,
        "extract_pdf_text",
        lambda *_args, **_kwargs: SimpleNamespace(text="目录 地图 地球 七年级"),
    )

    resolved = textbook_service.resolve_textbook_manifest_metadata(
        manifest,
        _config(str(tmp_path / "stu.sqlite3")),
    )

    assert resolved.subject == "geography"
    assert resolved.grade_level == "7"
    assert resolved.school_stage == "junior_high"
    assert resolved.metadata_status == "confirmed"


def test_gemini_provider_can_resolve_textbook_metadata(monkeypatch, tmp_path: Path) -> None:
    source = tmp_path / "physics.pdf"
    source.write_bytes(b"pdf")
    manifest = TextbookManifest(
        upload_id="book-gemini",
        original_filename="physics.pdf",
        subject="other",
        source_pdf_path=str(source),
        output_dir=str(tmp_path),
        status="needs_manual_toc",
        created_at="2026-07-13T00:00:00+00:00",
        lessons=[],
        metadata_status="waiting_model",
    )
    captured = {}

    class _GeminiClient:
        def generate_text(self, **kwargs) -> OpenAITextResponse:
            captured.update(kwargs)
            return OpenAITextResponse(
                text=(
                    '{"subject":"physics","grade_level":"8","school_stage":"junior_high",'
                    '"publisher":"unknown","edition":"unknown","volume":"unknown",'
                    '"general_teaching_mode":"","confidence":0.9,'
                    '"evidence":["filename and contents identify physics"]}'
                ),
                model="gemini-3.5-flash",
                response_id="gemini-metadata",
            )

    config = _config(str(tmp_path / "gemini.sqlite3"))
    config = config.__class__(
        **{
            **config.__dict__,
            "llm_provider": "gemini",
            "llm_model": "gemini-3.5-flash",
            "openai_api_key_configured": False,
            "google_ai_api_key_configured": True,
        }
    )
    monkeypatch.setattr(textbook_service, "build_text_client", lambda _config: _GeminiClient())
    monkeypatch.setattr(
        textbook_service,
        "extract_pdf_text",
        lambda *_args, **_kwargs: SimpleNamespace(text="八年级物理"),
    )

    resolved = textbook_service.resolve_textbook_manifest_metadata(manifest, config)

    assert resolved.subject == "physics"
    assert resolved.school_stage == "junior_high"
    assert captured["model"] == "gemini-3.5-flash"


def test_existing_textbook_status_is_updated_after_strict_revalidation(tmp_path: Path) -> None:
    source = tmp_path / "book.pdf"
    source.write_bytes(b"book")
    repository = LearningRepository(str(tmp_path / "stu.sqlite3"))
    ready = TextbookManifest(
        upload_id="book-1",
        original_filename="book.pdf",
        subject="math",
        source_pdf_path=str(source),
        output_dir=str(tmp_path),
        status="ready",
        created_at="2026-07-13T00:00:00+00:00",
        lessons=[],
    )
    blocked = TextbookManifest(**{**ready.__dict__, "status": "needs_page_review"})

    textbook_service.sync_textbook_manifests(repository, [ready])
    textbook_service.sync_textbook_manifests(repository, [blocked])

    stored = repository.get_textbook("book-1")
    assert stored is not None
    assert stored["status"] == "needs_page_review"
