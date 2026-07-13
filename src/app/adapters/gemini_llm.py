"""Google Gemini text generation adapter using the native REST API."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.adapters.openai_llm import OpenAITextResponse
from app.errors import ProviderError


_SAFE_MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


class GeminiGenerativeClient:
    """Generate text with Gemini while matching the existing text-client contract."""

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://generativelanguage.googleapis.com",
        timeout_seconds: int = 30,
    ) -> None:
        if not api_key:
            raise ProviderError("gemini", "missing_api_key", "Google AI API key is not configured")
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds

    def generate_text(
        self,
        *,
        model: str,
        instructions: str,
        input_text: str,
        max_output_tokens: int = 700,
    ) -> OpenAITextResponse:
        return self._generate(
            model=model,
            instructions=instructions,
            parts=[{"text": input_text}],
            max_output_tokens=max_output_tokens,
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
        parts: list[dict[str, Any]] = [{"text": input_text}]
        if image_path:
            path = Path(image_path)
            if path.exists() and path.is_file():
                mime_type = "image/png" if path.suffix.casefold() == ".png" else "image/jpeg"
                parts.append(
                    {
                        "inlineData": {
                            "mimeType": mime_type,
                            "data": base64.b64encode(path.read_bytes()).decode("ascii"),
                        }
                    }
                )
        return self._generate(
            model=model,
            instructions=instructions,
            parts=parts,
            max_output_tokens=max_output_tokens,
        )

    def _generate(
        self,
        *,
        model: str,
        instructions: str,
        parts: list[dict[str, Any]],
        max_output_tokens: int,
    ) -> OpenAITextResponse:
        _validate_model(model)
        endpoint = f"{self._base_url}/v1beta/models/{model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": instructions}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"maxOutputTokens": max_output_tokens},
        }
        request = Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "x-goog-api-key": self._api_key,
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self._timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            error_message = _extract_error_message(exc)
            raise ProviderError(
                "gemini",
                status_from_http(exc.code, error_message),
                f"Gemini request failed with HTTP {exc.code}",
            ) from exc
        except URLError as exc:
            raise ProviderError(
                "gemini",
                "unavailable",
                "Gemini request failed because the network was unavailable",
            ) from exc
        except TimeoutError as exc:
            raise ProviderError("gemini", "timeout", "Gemini request timed out") from exc
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ProviderError("gemini", "invalid_response", "Gemini returned invalid JSON") from exc

        text = _extract_output_text(body)
        if not text:
            raise ProviderError("gemini", "empty_response", "Gemini returned an empty response")
        return OpenAITextResponse(
            text=text,
            model=model,
            response_id=str(body.get("responseId") or ""),
        )


def status_from_http(status_code: int, error_message: str = "") -> str:
    """Map Gemini HTTP failures to stable, provider-neutral status codes."""

    message = error_message.casefold()
    if status_code in {401, 403}:
        if any(token in message for token in ("location", "region", "country", "not supported")):
            return "region_unavailable"
        return "auth_failed"
    if status_code == 404:
        return "model_unavailable"
    if status_code in {402, 429}:
        if any(token in message for token in ("quota", "billing", "free tier", "resource exhausted")):
            return "quota_limited"
        return "rate_limited"
    if status_code == 408:
        return "timeout"
    if 400 <= status_code < 500:
        return "provider_rejected"
    return "unavailable"


def _validate_model(model: str) -> None:
    if not _SAFE_MODEL_NAME.fullmatch(model):
        raise ProviderError("gemini", "model_unavailable", "Gemini model name is invalid")


def _extract_error_message(error: HTTPError) -> str:
    try:
        payload = json.loads(error.read().decode("utf-8"))
    except (AttributeError, json.JSONDecodeError, UnicodeDecodeError):
        return ""
    details = payload.get("error")
    if not isinstance(details, dict):
        return ""
    return str(details.get("message") or details.get("status") or "")


def _extract_output_text(body: dict[str, Any]) -> str:
    parts: list[str] = []
    for candidate in body.get("candidates", []):
        if not isinstance(candidate, dict):
            continue
        content = candidate.get("content")
        if not isinstance(content, dict):
            continue
        for part in content.get("parts", []):
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"].strip())
        if parts:
            break
    return "\n".join(part for part in parts if part).strip()
