import pytest

from app.config import (
    get_azure_speech_key,
    get_google_ai_api_key,
    get_openai_api_key,
    load_config,
    save_local_azure_speech_settings,
    save_local_llm_settings,
    save_local_openai_api_key,
)


def _clear_llm_environment(monkeypatch) -> None:
    for name in (
        "OPENAI_API_KEY",
        "GOOGLE_AI_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "STU_LLM_PROVIDER",
        "STU_LLM_MODEL",
        "AZURE_SPEECH_KEY",
        "AZURE_SPEECH_REGION",
        "STU_AZURE_SPEECH_LOCALE",
        "STU_AZURE_SPEECH_VOICE",
    ):
        monkeypatch.delenv(name, raising=False)


def test_load_config_reads_env_local_and_does_not_store_secret(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    (tmp_path / ".env.local").write_text(
        "OPENAI_API_KEY=sk-test-local-only\nSTU_LLM_MODEL=test-model\n",
        encoding="utf-8",
    )

    config = load_config()

    assert config.openai_api_key_configured is True
    assert config.llm_provider == "openai"
    assert config.llm_model == "test-model"
    assert not hasattr(config, "openai_api_key")
    assert get_openai_api_key() == "sk-test-local-only"


def test_explicit_none_provider_overrides_key_presence(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    (tmp_path / ".env.local").write_text(
        "OPENAI_API_KEY=sk-test-local-only\nSTU_LLM_PROVIDER=none\n",
        encoding="utf-8",
    )

    config = load_config()

    assert config.openai_api_key_configured is True
    assert config.llm_provider == "none"


def test_save_local_openai_api_key_preserves_other_settings(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    env_path = tmp_path / ".env.local"
    env_path.write_text(
        "# Local settings\nSTU_LLM_MODEL=test-model\nOPENAI_API_KEY=old-value\nOPENAI_API_KEY=duplicate\n",
        encoding="utf-8",
    )

    saved_path = save_local_openai_api_key("new-local-value", base_dir=tmp_path)
    saved_text = env_path.read_text(encoding="utf-8")
    config = load_config()

    assert saved_path == env_path
    assert "# Local settings" in saved_text
    assert "STU_LLM_MODEL=test-model" in saved_text
    assert saved_text.count("OPENAI_API_KEY=") == 1
    assert get_openai_api_key() == "new-local-value"
    assert config.openai_api_key_configured is True
    assert not hasattr(config, "openai_api_key")


@pytest.mark.parametrize("api_key", ["", "   ", "line-one\nline-two", "line-one\rline-two", "x" * 8193])
def test_save_local_openai_api_key_rejects_invalid_values(tmp_path, api_key) -> None:
    with pytest.raises(ValueError):
        save_local_openai_api_key(api_key, base_dir=tmp_path)

    assert not (tmp_path / ".env.local").exists()


def test_load_config_supports_google_key_without_retaining_plaintext(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    (tmp_path / ".env.local").write_text(
        "GOOGLE_AI_API_KEY=google-local-value\n",
        encoding="utf-8",
    )

    config = load_config()

    assert config.google_ai_api_key_configured is True
    assert config.llm_provider == "gemini"
    assert config.llm_model == "gemini-3.5-flash"
    assert not hasattr(config, "google_ai_api_key")
    assert get_google_ai_api_key() == "google-local-value"


@pytest.mark.parametrize("alias", ["GOOGLE_AI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"])
def test_google_runtime_key_aliases_override_env_local(tmp_path, monkeypatch, alias) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    (tmp_path / ".env.local").write_text(
        "GOOGLE_AI_API_KEY=file-value\n",
        encoding="utf-8",
    )
    monkeypatch.setenv(alias, "process-value")

    assert get_google_ai_api_key() == "process-value"


def test_save_local_llm_settings_updates_owned_values_atomically(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    env_path = tmp_path / ".env.local"
    env_path.write_text(
        "# Keep this comment\nCUSTOM_SETTING=kept\nSTU_LLM_PROVIDER=openai\n"
        "STU_LLM_MODEL=old-model\nGOOGLE_AI_API_KEY=old-one\nGOOGLE_AI_API_KEY=duplicate\n",
        encoding="utf-8",
    )

    saved_path = save_local_llm_settings(
        provider="gemini",
        model="gemini-3.5-flash",
        google_ai_api_key="new-google-value",
        base_dir=tmp_path,
    )
    saved_text = saved_path.read_text(encoding="utf-8")

    assert saved_path == env_path
    assert "# Keep this comment" in saved_text
    assert "CUSTOM_SETTING=kept" in saved_text
    assert "STU_LLM_PROVIDER=gemini" in saved_text
    assert "STU_LLM_MODEL=gemini-3.5-flash" in saved_text
    assert saved_text.count("GOOGLE_AI_API_KEY=") == 1
    assert get_google_ai_api_key() == "new-google-value"


@pytest.mark.parametrize(
    ("provider", "model"),
    [
        ("unknown", "gemini-3.5-flash"),
        ("gemini", "gpt-5.5"),
        ("openai", "gemini-3.5-flash"),
        ("gemini", "model/with/path"),
        ("gemini", ""),
    ],
)
def test_save_local_llm_settings_rejects_invalid_provider_model(tmp_path, provider, model) -> None:
    with pytest.raises(ValueError):
        save_local_llm_settings(provider=provider, model=model, base_dir=tmp_path)

    assert not (tmp_path / ".env.local").exists()


def test_azure_speech_settings_are_saved_without_retaining_plaintext(tmp_path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    _clear_llm_environment(monkeypatch)
    env_path = tmp_path / ".env.local"
    env_path.write_text("CUSTOM_SETTING=kept\nAZURE_SPEECH_KEY=old-key\n", encoding="utf-8")

    save_local_azure_speech_settings(
        region="eastus",
        locale="en-GB",
        voice="en-GB-SoniaNeural",
        speech_key="new-azure-key",
        base_dir=tmp_path,
    )
    config = load_config()
    saved_text = env_path.read_text(encoding="utf-8")

    assert "CUSTOM_SETTING=kept" in saved_text
    assert saved_text.count("AZURE_SPEECH_KEY=") == 1
    assert config.azure_speech_key_configured is True
    assert config.azure_speech_region == "eastus"
    assert config.azure_speech_locale == "en-GB"
    assert config.azure_speech_voice == "en-GB-SoniaNeural"
    assert not hasattr(config, "azure_speech_key")
    assert get_azure_speech_key() == "new-azure-key"


@pytest.mark.parametrize(
    ("region", "locale", "voice"),
    [
        ("", "en-US", "en-US-JennyNeural"),
        ("eastus\ninvalid", "en-US", "en-US-JennyNeural"),
        ("eastus", "fr-FR", "fr-FR-DeniseNeural"),
        ("eastus", "en-US", "en-GB-SoniaNeural"),
    ],
)
def test_save_local_azure_speech_settings_rejects_invalid_values(
    tmp_path, region, locale, voice
) -> None:
    with pytest.raises(ValueError):
        save_local_azure_speech_settings(
            region=region,
            locale=locale,
            voice=voice,
            speech_key="azure-key",
            base_dir=tmp_path,
        )

    assert not (tmp_path / ".env.local").exists()
