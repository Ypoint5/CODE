"""Shared provider selection and safe connection diagnostics for text generation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.adapters.gemini_llm import GeminiGenerativeClient, status_from_http as gemini_status_from_http
from app.adapters.openai_llm import OpenAIResponsesClient, _status_from_http as openai_status_from_http
from app.config import AppConfig, get_google_ai_api_key, get_openai_api_key
from app.errors import ProviderError


_SAFE_MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


@dataclass(frozen=True)
class ProviderConnectionStatus:
    ok: bool
    code: str
    message: str


def build_text_client(config: AppConfig):
    """Build the selected text client without exposing its credential."""

    if config.llm_provider == "openai":
        key = get_openai_api_key()
        if not key:
            raise ProviderError("openai", "missing_api_key", "OpenAI API key is not configured")
        return OpenAIResponsesClient(
            api_key=key,
            base_url=config.openai_base_url,
            timeout_seconds=config.timeout_seconds,
        )
    if config.llm_provider == "gemini":
        key = get_google_ai_api_key()
        if not key:
            raise ProviderError("gemini", "missing_api_key", "Google AI API key is not configured")
        return GeminiGenerativeClient(
            api_key=key,
            base_url=config.google_ai_base_url,
            timeout_seconds=config.timeout_seconds,
        )
    raise ProviderError("none", "missing_api_key", "No text provider is configured")


def check_provider_connection(config: AppConfig) -> ProviderConnectionStatus:
    """Check model metadata without sending textbook or student content."""

    try:
        if config.llm_provider == "gemini":
            key = get_google_ai_api_key()
            if not key:
                raise ProviderError("gemini", "missing_api_key", "Google AI API key is not configured")
            _validate_model(config.llm_model, "gemini")
            request = Request(
                f"{config.google_ai_base_url.rstrip('/')}/v1beta/models/{config.llm_model}",
                headers={"x-goog-api-key": key},
                method="GET",
            )
            _read_metadata(request, config.timeout_seconds, "gemini")
        elif config.llm_provider == "openai":
            key = get_openai_api_key()
            if not key:
                raise ProviderError("openai", "missing_api_key", "OpenAI API key is not configured")
            _validate_model(config.llm_model, "openai")
            request = Request(
                f"{config.openai_base_url.rstrip('/')}/v1/models/{config.llm_model}",
                headers={"Authorization": f"Bearer {key}"},
                method="GET",
            )
            _read_metadata(request, config.timeout_seconds, "openai")
        else:
            raise ProviderError("none", "missing_api_key", "No text provider is configured")
    except ProviderError as exc:
        code = _public_status(exc.status)
        return ProviderConnectionStatus(ok=False, code=code, message=_STATUS_MESSAGES[code])
    return ProviderConnectionStatus(ok=True, code="connected", message=_STATUS_MESSAGES["connected"])


def _read_metadata(request: Request, timeout_seconds: int, provider: str) -> None:
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        message = _http_error_message(exc)
        if provider == "gemini":
            status = gemini_status_from_http(exc.code, message)
        else:
            status = openai_status_from_http(exc.code, _http_error_code(message))
        raise ProviderError(provider, status, f"{provider} metadata request failed") from exc
    except (URLError, OSError) as exc:
        raise ProviderError(provider, "unavailable", f"{provider} metadata request unavailable") from exc
    except TimeoutError as exc:
        raise ProviderError(provider, "timeout", f"{provider} metadata request timed out") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ProviderError(provider, "invalid_response", f"{provider} metadata response invalid") from exc


def _validate_model(model: str, provider: str) -> None:
    if not _SAFE_MODEL_NAME.fullmatch(model):
        raise ProviderError(provider, "model_unavailable", "Configured model name is invalid")


def _http_error_message(error: HTTPError) -> str:
    try:
        return error.read().decode("utf-8")
    except (AttributeError, UnicodeDecodeError):
        return ""


def _http_error_code(body: str) -> str:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return ""
    details = payload.get("error")
    if not isinstance(details, dict):
        return ""
    return str(details.get("code") or "")


def _public_status(status: str) -> str:
    if status in _STATUS_MESSAGES:
        return status
    return "unavailable"


_STATUS_MESSAGES = {
    "connected": "连接成功，可以使用所选模型。",
    "missing_api_key": "API Key 未配置，请先保存后再检测。",
    "auth_failed": "API Key 无效或没有访问所选服务的权限。",
    "quota_limited": "免费额度或付费额度可能已用完，请检查额度和结算状态。",
    "rate_limited": "请求过于频繁，服务正在限流，请稍后再试。",
    "region_unavailable": "当前账号或地区暂不支持该服务。",
    "model_unavailable": "所选模型不存在或当前账号无权使用。",
    "timeout": "连接检测超时，请检查网络后重试。",
    "unavailable": "服务暂不可用，请稍后重试并检查网络。",
}
