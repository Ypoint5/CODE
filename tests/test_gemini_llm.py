import json
from io import BytesIO
from urllib.error import HTTPError

import pytest

from app.adapters import gemini_llm
from app.adapters.gemini_llm import GeminiGenerativeClient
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


def test_gemini_client_builds_generate_content_request(monkeypatch) -> None:
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["key"] = request.headers["X-goog-api-key"]
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return _FakeResponse(
            b'{"responseId":"gemini-response","candidates":[{"content":{"parts":[{"text":"Clear answer."}]}}]}'
        )

    monkeypatch.setattr(gemini_llm, "urlopen", fake_urlopen)
    client = GeminiGenerativeClient(
        api_key="configured-google-key",
        base_url="https://gemini.test",
        timeout_seconds=4,
    )

    response = client.generate_text(
        model="gemini-3.5-flash",
        instructions="system rules",
        input_text="student text",
        max_output_tokens=321,
    )

    assert captured["url"] == "https://gemini.test/v1beta/models/gemini-3.5-flash:generateContent"
    assert captured["key"] == "configured-google-key"
    assert captured["payload"]["systemInstruction"]["parts"][0]["text"] == "system rules"
    assert captured["payload"]["contents"][0]["parts"][0]["text"] == "student text"
    assert captured["payload"]["generationConfig"]["maxOutputTokens"] == 321
    assert captured["timeout"] == 4
    assert response.text == "Clear answer."
    assert response.model == "gemini-3.5-flash"
    assert response.response_id == "gemini-response"


def test_gemini_client_sends_optional_image_inline(monkeypatch, tmp_path) -> None:
    captured = {}
    image_path = tmp_path / "page.png"
    image_path.write_bytes(b"image-bytes")

    def fake_urlopen(request, timeout):
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return _FakeResponse(b'{"candidates":[{"content":{"parts":[{"text":"{}"}]}}]}')

    monkeypatch.setattr(gemini_llm, "urlopen", fake_urlopen)
    client = GeminiGenerativeClient(api_key="test-key")

    client.generate_structured_with_image(
        model="gemini-3.5-flash",
        instructions="return JSON",
        input_text="inspect",
        image_path=str(image_path),
    )

    image_part = captured["payload"]["contents"][0]["parts"][1]["inlineData"]
    assert image_part["mimeType"] == "image/png"
    assert image_part["data"] == "aW1hZ2UtYnl0ZXM="


@pytest.mark.parametrize(
    ("status_code", "body", "expected_status"),
    [
        (401, b'{"error":{"message":"invalid key"}}', "auth_failed"),
        (403, b'{"error":{"message":"User location is not supported"}}', "region_unavailable"),
        (404, b'{"error":{"message":"model not found"}}', "model_unavailable"),
        (429, b'{"error":{"message":"free tier quota exhausted"}}', "quota_limited"),
        (429, b'{"error":{"message":"rate limit exceeded"}}', "rate_limited"),
        (503, b'{"error":{"message":"unavailable"}}', "unavailable"),
    ],
)
def test_gemini_client_maps_safe_provider_errors(
    monkeypatch,
    status_code,
    body,
    expected_status,
) -> None:
    def fake_urlopen(request, timeout):
        raise HTTPError(request.full_url, status_code, "failed", hdrs=None, fp=BytesIO(body))

    monkeypatch.setattr(gemini_llm, "urlopen", fake_urlopen)
    client = GeminiGenerativeClient(api_key="secret-that-must-not-leak")

    with pytest.raises(ProviderError) as exc:
        client.generate_text(
            model="gemini-3.5-flash",
            instructions="rules",
            input_text="hello",
        )

    assert exc.value.provider == "gemini"
    assert exc.value.status == expected_status
    assert "secret-that-must-not-leak" not in str(exc.value)


def test_gemini_client_rejects_unsafe_model_name() -> None:
    client = GeminiGenerativeClient(api_key="test-key")

    with pytest.raises(ProviderError) as exc:
        client.generate_text(model="../secret", instructions="rules", input_text="hello")

    assert exc.value.status == "model_unavailable"

