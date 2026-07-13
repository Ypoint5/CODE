from dataclasses import replace

import pytest

from app.config import AppConfig
from app.errors import ProviderError
from app.services import llm_provider


def _config(**overrides) -> AppConfig:
    base = AppConfig(
        db_path="data/test.sqlite3",
        raw_data_dir="data/raw",
        processed_data_dir="data/processed",
        cache_dir="data/cache",
        state_dir="data/state",
        upload_dir="data/uploads",
        vector_store_dir="data/vector_store",
        llm_provider="gemini",
        llm_model="gemini-3.5-flash",
        llm_context_char_limit=12000,
        stt_provider="none",
        tts_provider="none",
        max_workers=2,
        timeout_seconds=3,
        openai_api_key_configured=False,
        openai_base_url="https://api.openai.test",
        google_ai_api_key_configured=True,
        google_ai_base_url="https://gemini.test",
    )
    return replace(base, **overrides)


def test_build_text_client_uses_selected_gemini_provider(monkeypatch) -> None:
    monkeypatch.setattr(llm_provider, "get_google_ai_api_key", lambda: "google-test-key")

    client = llm_provider.build_text_client(_config())

    assert client.__class__.__name__ == "GeminiGenerativeClient"


def test_build_text_client_reports_missing_selected_key(monkeypatch) -> None:
    monkeypatch.setattr(llm_provider, "get_google_ai_api_key", lambda: None)

    with pytest.raises(ProviderError) as exc:
        llm_provider.build_text_client(_config(google_ai_api_key_configured=False))

    assert exc.value.status == "missing_api_key"


def test_check_gemini_connection_uses_model_metadata_get(monkeypatch) -> None:
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            return None

        def read(self):
            return b'{"name":"models/gemini-3.5-flash"}'

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["method"] = request.method
        captured["key"] = request.headers["X-goog-api-key"]
        return FakeResponse()

    monkeypatch.setattr(llm_provider, "get_google_ai_api_key", lambda: "google-test-key")
    monkeypatch.setattr(llm_provider, "urlopen", fake_urlopen)

    result = llm_provider.check_provider_connection(_config())

    assert result.ok is True
    assert result.code == "connected"
    assert captured["method"] == "GET"
    assert captured["url"] == "https://gemini.test/v1beta/models/gemini-3.5-flash"
    assert captured["key"] == "google-test-key"


def test_connection_status_uses_safe_message_for_missing_key(monkeypatch) -> None:
    monkeypatch.setattr(llm_provider, "get_google_ai_api_key", lambda: None)

    result = llm_provider.check_provider_connection(_config(google_ai_api_key_configured=False))

    assert result.ok is False
    assert result.code == "missing_api_key"
    assert "API" in result.message

