"""OpenAI text generation adapter using the Responses API."""

from __future__ import annotations

import json
import base64
import mimetypes
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.errors import ProviderError


@dataclass(frozen=True)
class OpenAITextResponse:
    text: str
    model: str
    response_id: str


@dataclass(frozen=True)
class OpenAIAudioTranscription:
    text: str
    model: str


class OpenAIResponsesClient:
    def __init__(self, api_key: str, base_url: str = "https://api.openai.com", timeout_seconds: int = 30) -> None:
        if not api_key:
            raise ProviderError("openai", "missing_api_key", "OpenAI API key is not configured")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._endpoint = f"{self._base_url}/v1/responses"
        self._audio_endpoint = f"{self._base_url}/v1/audio/transcriptions"
        self._timeout_seconds = timeout_seconds

    def generate_text(
        self,
        *,
        model: str,
        instructions: str,
        input_text: str,
        max_output_tokens: int = 700,
    ) -> OpenAITextResponse:
        payload = {
            "model": model,
            "instructions": instructions,
            "input": input_text,
            "max_output_tokens": max_output_tokens,
        }
        request = Request(
            self._endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            error_code = _extract_error_code(exc)
            raise ProviderError(
                "openai",
                _status_from_http(exc.code, error_code),
                f"OpenAI request failed with HTTP {exc.code}",
            ) from exc
        except URLError as exc:
            raise ProviderError("openai", "network_error", "OpenAI request failed because the network was unavailable") from exc
        except TimeoutError as exc:
            raise ProviderError("openai", "timeout", "OpenAI request timed out") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError("openai", "invalid_response", "OpenAI returned an invalid JSON response") from exc

        text = _extract_output_text(body)
        if not text:
            raise ProviderError("openai", "empty_response", "OpenAI returned an empty response")
        return OpenAITextResponse(
            text=text,
            model=str(body.get("model") or model),
            response_id=str(body.get("id") or ""),
        )

    def generate_structured_with_image(
        self,
        *,
        model: str,
        instructions: str,
        input_text: str,
        image_path: str | None = None,
        max_output_tokens: int = 700,
    ) -> OpenAITextResponse:
        content: list[dict[str, str]] = [{"type": "input_text", "text": input_text}]
        if image_path:
            path = Path(image_path)
            if path.exists() and path.is_file():
                mime = "image/png" if path.suffix.casefold() == ".png" else "image/jpeg"
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                content.append({"type": "input_image", "image_url": f"data:{mime};base64,{encoded}"})
        payload = {
            "model": model,
            "instructions": instructions,
            "input": [{"role": "user", "content": content}],
            "max_output_tokens": max_output_tokens,
        }
        request = Request(
            self._endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            error_code = _extract_error_code(exc)
            raise ProviderError("openai", _status_from_http(exc.code, error_code), f"OpenAI request failed with HTTP {exc.code}") from exc
        except URLError as exc:
            raise ProviderError("openai", "network_error", "OpenAI request failed because the network was unavailable") from exc
        except TimeoutError as exc:
            raise ProviderError("openai", "timeout", "OpenAI request timed out") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError("openai", "invalid_response", "OpenAI returned an invalid JSON response") from exc
        text = _extract_output_text(body)
        if not text:
            raise ProviderError("openai", "empty_response", "OpenAI returned an empty response")
        return OpenAITextResponse(text=text, model=str(body.get("model") or model), response_id=str(body.get("id") or ""))

    def transcribe_audio(
        self,
        *,
        audio_bytes: bytes,
        filename: str,
        model: str = "gpt-4o-mini-transcribe",
        language: str | None = None,
    ) -> OpenAIAudioTranscription:
        if not audio_bytes:
            raise ProviderError("openai", "invalid_audio", "Audio content is empty")
        boundary = f"----stu-reading-{uuid.uuid4().hex}"
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        fields = [("model", model)]
        if language:
            fields.append(("language", language))
        parts: list[bytes] = []
        for name, value in fields:
            parts.extend(
                [
                    f"--{boundary}\r\n".encode("ascii"),
                    f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("ascii"),
                    value.encode("utf-8"),
                    b"\r\n",
                ]
            )
        safe_filename = Path(filename).name.replace('"', "") or "reading.webm"
        parts.extend(
            [
                f"--{boundary}\r\n".encode("ascii"),
                (
                    f'Content-Disposition: form-data; name="file"; filename="{safe_filename}"\r\n'
                    f"Content-Type: {mime_type}\r\n\r\n"
                ).encode("utf-8"),
                audio_bytes,
                b"\r\n",
                f"--{boundary}--\r\n".encode("ascii"),
            ]
        )
        request = Request(
            self._audio_endpoint,
            data=b"".join(parts),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": f"multipart/form-data; boundary={boundary}",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            error_code = _extract_error_code(exc)
            raise ProviderError(
                "openai",
                _status_from_http(exc.code, error_code),
                f"OpenAI audio request failed with HTTP {exc.code}",
            ) from exc
        except URLError as exc:
            raise ProviderError("openai", "network_error", "OpenAI audio request failed because the network was unavailable") from exc
        except TimeoutError as exc:
            raise ProviderError("openai", "timeout", "OpenAI audio request timed out") from exc
        except json.JSONDecodeError as exc:
            raise ProviderError("openai", "invalid_response", "OpenAI returned an invalid audio response") from exc
        text = str(body.get("text") or "").strip()
        if not text:
            raise ProviderError("openai", "empty_response", "OpenAI returned an empty transcription")
        return OpenAIAudioTranscription(text=text, model=str(body.get("model") or model))


def _status_from_http(status_code: int, error_code: str = "") -> str:
    if status_code in {401, 403}:
        return "auth_failed"
    if status_code == 429:
        if error_code in {"billing_not_active", "billing_hard_limit_reached", "insufficient_quota"}:
            return "quota_limited"
        return "rate_limited"
    if status_code == 402:
        return "quota_limited"
    if 400 <= status_code < 500:
        return "provider_rejected"
    return "unavailable"


def _extract_error_code(error: HTTPError) -> str:
    try:
        payload = json.loads(error.read().decode("utf-8"))
    except (AttributeError, json.JSONDecodeError, UnicodeDecodeError):
        return ""
    details = payload.get("error")
    if not isinstance(details, dict):
        return ""
    return str(details.get("code") or "")


def _extract_output_text(body: dict[str, Any]) -> str:
    output_text = body.get("output_text")
    if isinstance(output_text, str):
        return output_text.strip()

    parts: list[str] = []
    for item in body.get("output", []):
        if not isinstance(item, dict):
            continue
        for content in item.get("content", []):
            if isinstance(content, dict) and isinstance(content.get("text"), str):
                parts.append(content["text"])
    return "\n".join(part.strip() for part in parts if part.strip()).strip()
