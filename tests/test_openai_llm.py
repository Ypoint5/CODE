from urllib.error import HTTPError
from io import BytesIO

import pytest

from app.adapters import openai_llm
from app.adapters.openai_llm import OpenAIResponsesClient
from app.errors import ProviderError


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def test_openai_client_extracts_output_text(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        return _FakeResponse(b'{"id":"resp_1","model":"gpt-test","output_text":"Ask one more question."}')

    monkeypatch.setattr(openai_llm, "urlopen", fake_urlopen)
    client = OpenAIResponsesClient(api_key="sk-test", timeout_seconds=3)

    response = client.generate_text(model="gpt-test", instructions="rules", input_text="hello")

    assert response.text == "Ask one more question."
    assert response.model == "gpt-test"
    assert response.response_id == "resp_1"


def test_openai_client_transcribes_in_memory_audio_with_configured_endpoint(monkeypatch) -> None:
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["content_type"] = request.headers["Content-type"]
        captured["authorization"] = request.headers["Authorization"]
        captured["body"] = request.data
        captured["timeout"] = timeout
        return _FakeResponse(b'{"text":"spring is here","model":"audio-test"}')

    monkeypatch.setattr(openai_llm, "urlopen", fake_urlopen)
    client = OpenAIResponsesClient(
        api_key="configured-test-key",
        base_url="https://api.openai.test",
        timeout_seconds=3,
    )

    response = client.transcribe_audio(
        audio_bytes=b"short-audio-bytes",
        filename="reading.webm",
        language="en",
    )

    assert response.text == "spring is here"
    assert response.model == "audio-test"
    assert captured["url"] == "https://api.openai.test/v1/audio/transcriptions"
    assert captured["authorization"] == "Bearer configured-test-key"
    assert captured["content_type"].startswith("multipart/form-data; boundary=")
    assert b"short-audio-bytes" in captured["body"]
    assert b'gpt-4o-mini-transcribe' in captured["body"]
    assert captured["timeout"] == 3


def test_openai_client_maps_auth_failure(monkeypatch) -> None:
    def fake_urlopen(request, timeout):
        raise HTTPError(request.full_url, 401, "unauthorized", hdrs=None, fp=None)

    monkeypatch.setattr(openai_llm, "urlopen", fake_urlopen)
    client = OpenAIResponsesClient(api_key="sk-test", timeout_seconds=3)

    with pytest.raises(ProviderError) as exc:
        client.generate_text(model="gpt-test", instructions="rules", input_text="hello")

    assert exc.value.provider == "openai"
    assert exc.value.status == "auth_failed"


@pytest.mark.parametrize(
    ("error_code", "expected_status"),
    [
        ("insufficient_quota", "quota_limited"),
        ("billing_not_active", "quota_limited"),
        ("rate_limit_exceeded", "rate_limited"),
    ],
)
def test_openai_client_distinguishes_quota_from_rate_limit(monkeypatch, error_code, expected_status) -> None:
    def fake_urlopen(request, timeout):
        body = ('{"error":{"code":"' + error_code + '"}}').encode("utf-8")
        raise HTTPError(request.full_url, 429, "limited", hdrs=None, fp=BytesIO(body))

    monkeypatch.setattr(openai_llm, "urlopen", fake_urlopen)
    client = OpenAIResponsesClient(api_key="sk-test", timeout_seconds=3)

    with pytest.raises(ProviderError) as exc:
        client.generate_text(model="gpt-test", instructions="rules", input_text="hello")

    assert exc.value.status == expected_status
