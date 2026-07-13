"""Environment-driven configuration."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


LLM_PROVIDERS = ("openai", "gemini", "none")
OPENAI_MODEL_CHOICES = ("gpt-5.5", "gpt-5", "gpt-4.1")
GEMINI_MODEL_CHOICES = ("gemini-3.5-flash", "gemini-3-flash", "gemini-2.5-flash")
LLM_MODEL_CHOICES = {
    "openai": OPENAI_MODEL_CHOICES,
    "gemini": GEMINI_MODEL_CHOICES,
    "none": ("none",),
}
DEFAULT_LLM_MODELS = {
    "openai": OPENAI_MODEL_CHOICES[0],
    "gemini": GEMINI_MODEL_CHOICES[0],
    "none": "none",
}
AZURE_SPEECH_VOICES = {
    "en-US": ("en-US-JennyNeural", "en-US-GuyNeural"),
    "en-GB": ("en-GB-SoniaNeural", "en-GB-RyanNeural"),
}
_SAFE_MODEL_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_SAFE_AZURE_REGION = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}[a-z0-9]$")


@dataclass(frozen=True)
class AppConfig:
    db_path: str
    raw_data_dir: str
    processed_data_dir: str
    cache_dir: str
    state_dir: str
    upload_dir: str
    vector_store_dir: str
    llm_provider: str
    llm_model: str
    llm_context_char_limit: int
    stt_provider: str
    tts_provider: str
    max_workers: int
    timeout_seconds: int
    openai_api_key_configured: bool
    openai_base_url: str
    google_ai_api_key_configured: bool = False
    google_ai_base_url: str = "https://generativelanguage.googleapis.com"
    azure_speech_key_configured: bool = False
    azure_speech_region: str = ""
    azure_speech_locale: str = "en-US"
    azure_speech_voice: str = "en-US-JennyNeural"


def _get_int(env: dict[str, str], name: str, default: int) -> int:
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def load_config() -> AppConfig:
    env = _merged_env(Path.cwd())
    openai_api_key_configured = bool(env.get("OPENAI_API_KEY"))
    google_ai_api_key_configured = bool(_google_key_from_runtime(env))
    azure_speech_key_configured = bool(env.get("AZURE_SPEECH_KEY"))
    azure_speech_locale = env.get("STU_AZURE_SPEECH_LOCALE", "en-US")
    azure_speech_voice = env.get("STU_AZURE_SPEECH_VOICE", "en-US-JennyNeural")
    if azure_speech_locale not in AZURE_SPEECH_VOICES:
        raise ValueError("STU_AZURE_SPEECH_LOCALE is not supported")
    if azure_speech_voice not in AZURE_SPEECH_VOICES[azure_speech_locale]:
        raise ValueError("STU_AZURE_SPEECH_VOICE is not supported for the selected locale")
    llm_provider = env.get("STU_LLM_PROVIDER")
    if not llm_provider:
        if openai_api_key_configured:
            llm_provider = "openai"
        elif google_ai_api_key_configured:
            llm_provider = "gemini"
        else:
            llm_provider = "none"
    if llm_provider not in LLM_PROVIDERS:
        raise ValueError("STU_LLM_PROVIDER is not supported")
    llm_model = env.get("STU_LLM_MODEL") or DEFAULT_LLM_MODELS[llm_provider]
    if not _SAFE_MODEL_NAME.fullmatch(llm_model):
        raise ValueError("STU_LLM_MODEL is invalid")

    return AppConfig(
        db_path=env.get("STU_DB_PATH", "data/stu.sqlite3"),
        raw_data_dir=env.get("DATA_RAW_DIR", "data/raw"),
        processed_data_dir=env.get("DATA_PROCESSED_DIR", "data/processed"),
        cache_dir=env.get("DATA_CACHE_DIR", "data/cache"),
        state_dir=env.get("DATA_STATE_DIR", "data/state"),
        upload_dir=env.get("STU_UPLOAD_DIR", "data/uploads"),
        vector_store_dir=env.get("STU_VECTOR_STORE_DIR", "data/vector_store"),
        llm_provider=llm_provider,
        llm_model=llm_model,
        llm_context_char_limit=_get_int(env, "STU_LLM_CONTEXT_CHAR_LIMIT", 12000),
        stt_provider=env.get("STU_STT_PROVIDER", "none"),
        tts_provider=env.get("STU_TTS_PROVIDER", "none"),
        max_workers=_get_int(env, "STU_MAX_WORKERS", 4),
        timeout_seconds=_get_int(env, "TIMEOUT_SECONDS", 30),
        openai_api_key_configured=openai_api_key_configured,
        openai_base_url=env.get("OPENAI_BASE_URL", "https://api.openai.com"),
        google_ai_api_key_configured=google_ai_api_key_configured,
        google_ai_base_url=env.get(
            "GOOGLE_AI_BASE_URL",
            "https://generativelanguage.googleapis.com",
        ),
        azure_speech_key_configured=azure_speech_key_configured,
        azure_speech_region=env.get("AZURE_SPEECH_REGION", ""),
        azure_speech_locale=azure_speech_locale,
        azure_speech_voice=azure_speech_voice,
    )


def mask_secret(value: str | None) -> str:
    if not value:
        return "<unset>"
    if len(value) <= 8:
        return "<hidden>"
    return f"{value[:3]}...{value[-4:]}"


def get_openai_api_key() -> str | None:
    return _merged_env(Path.cwd()).get("OPENAI_API_KEY") or None


def get_google_ai_api_key(base_dir: Path | None = None) -> str | None:
    """Return the Gemini key while preserving process-environment precedence."""

    process_value = _first_nonempty(
        os.environ.get("GOOGLE_AI_API_KEY"),
        os.environ.get("GOOGLE_API_KEY"),
        os.environ.get("GEMINI_API_KEY"),
    )
    if process_value:
        return process_value
    file_values: dict[str, str] = {}
    root = base_dir or Path.cwd()
    for filename in (".env", ".env.local"):
        file_values.update(_read_env_file(root / filename))
    return _first_nonempty(
        file_values.get("GOOGLE_AI_API_KEY"),
        file_values.get("GOOGLE_API_KEY"),
        file_values.get("GEMINI_API_KEY"),
    )


def get_azure_speech_key(base_dir: Path | None = None) -> str | None:
    """Return the Azure Speech key while preserving process precedence."""

    process_value = os.environ.get("AZURE_SPEECH_KEY")
    if process_value:
        return process_value
    file_values: dict[str, str] = {}
    root = base_dir or Path.cwd()
    for filename in (".env", ".env.local"):
        file_values.update(_read_env_file(root / filename))
    return file_values.get("AZURE_SPEECH_KEY") or None


def save_local_openai_api_key(api_key: str, base_dir: Path | None = None) -> Path:
    """Persist an OpenAI API key to the local, Git-ignored env file."""

    if "\n" in api_key or "\r" in api_key:
        raise ValueError("OpenAI API key must be a single line")
    value = api_key.strip()
    if not value:
        raise ValueError("OpenAI API key is required")
    if len(value) > 8192:
        raise ValueError("OpenAI API key is too long")

    target = (base_dir or Path.cwd()) / ".env.local"
    _upsert_env_setting(target, "OPENAI_API_KEY", value)
    return target


def save_local_llm_settings(
    *,
    provider: str,
    model: str,
    openai_api_key: str | None = None,
    google_ai_api_key: str | None = None,
    base_dir: Path | None = None,
) -> Path:
    """Atomically update local provider settings and optional secrets."""

    normalized_provider = provider.strip().lower()
    normalized_model = model.strip()
    if normalized_provider not in LLM_PROVIDERS:
        raise ValueError("LLM provider is not supported")
    if normalized_model not in LLM_MODEL_CHOICES[normalized_provider]:
        raise ValueError("LLM model is not supported for the selected provider")

    settings = {
        "STU_LLM_PROVIDER": normalized_provider,
        "STU_LLM_MODEL": normalized_model,
    }
    if openai_api_key is not None:
        settings["OPENAI_API_KEY"] = _validated_secret(openai_api_key, "OpenAI API key")
    if google_ai_api_key is not None:
        settings["GOOGLE_AI_API_KEY"] = _validated_secret(
            google_ai_api_key,
            "Google AI API key",
        )

    target = (base_dir or Path.cwd()) / ".env.local"
    _upsert_env_settings(target, settings)
    return target


def save_local_azure_speech_settings(
    *,
    region: str,
    locale: str,
    voice: str,
    speech_key: str | None = None,
    base_dir: Path | None = None,
) -> Path:
    """Atomically update local Azure Speech settings and an optional secret."""

    normalized_region = region.strip().lower()
    normalized_locale = locale.strip()
    normalized_voice = voice.strip()
    if not _SAFE_AZURE_REGION.fullmatch(normalized_region):
        raise ValueError("Azure Speech region is invalid")
    if normalized_locale not in AZURE_SPEECH_VOICES:
        raise ValueError("Azure Speech locale is not supported")
    if normalized_voice not in AZURE_SPEECH_VOICES[normalized_locale]:
        raise ValueError("Azure Speech voice is not supported for the selected locale")
    settings = {
        "AZURE_SPEECH_REGION": normalized_region,
        "STU_AZURE_SPEECH_LOCALE": normalized_locale,
        "STU_AZURE_SPEECH_VOICE": normalized_voice,
    }
    if speech_key is not None:
        settings["AZURE_SPEECH_KEY"] = _validated_secret(speech_key, "Azure Speech key")
    target = (base_dir or Path.cwd()) / ".env.local"
    _upsert_env_settings(target, settings)
    return target


def _merged_env(base_dir: Path) -> dict[str, str]:
    file_values: dict[str, str] = {}
    for filename in (".env", ".env.local"):
        file_values.update(_read_env_file(base_dir / filename))
    merged = dict(file_values)
    merged.update(os.environ)
    return merged


def _read_env_file(path: Path) -> dict[str, str]:
    if not path.exists() or not path.is_file():
        return {}

    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        key = name.strip()
        if not key:
            continue
        values[key] = _strip_env_quotes(value.strip())
    return values


def _upsert_env_setting(path: Path, name: str, value: str) -> None:
    _upsert_env_settings(path, {name: value})


def _upsert_env_settings(path: Path, settings: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    existing_lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    updated_lines: list[str] = []
    replaced: set[str] = set()

    for line in existing_lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            existing_name = stripped.split("=", 1)[0].strip()
            if existing_name in settings:
                if existing_name not in replaced:
                    updated_lines.append(f"{existing_name}={settings[existing_name]}")
                    replaced.add(existing_name)
                continue
        updated_lines.append(line)

    missing_names = [name for name in settings if name not in replaced]
    if missing_names:
        if updated_lines and updated_lines[-1] != "":
            updated_lines.append("")
        updated_lines.extend(f"{name}={settings[name]}" for name in missing_names)

    temporary_path = path.with_name(f"{path.name}.tmp")
    try:
        temporary_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")
        os.replace(temporary_path, path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()


def _strip_env_quotes(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1]
    return value


def _google_key_from_runtime(env: dict[str, str]) -> str | None:
    process_value = _first_nonempty(
        os.environ.get("GOOGLE_AI_API_KEY"),
        os.environ.get("GOOGLE_API_KEY"),
        os.environ.get("GEMINI_API_KEY"),
    )
    return process_value or _first_nonempty(
        env.get("GOOGLE_AI_API_KEY"),
        env.get("GOOGLE_API_KEY"),
        env.get("GEMINI_API_KEY"),
    )


def _first_nonempty(*values: str | None) -> str | None:
    for value in values:
        if value and value.strip():
            return value.strip()
    return None


def _validated_secret(value: str, label: str) -> str:
    if "\n" in value or "\r" in value or "\x00" in value:
        raise ValueError(f"{label} must be a single line")
    normalized = value.strip()
    if not normalized:
        raise ValueError(f"{label} is required")
    if len(normalized) > 8192:
        raise ValueError(f"{label} is too long")
    return normalized
