import pytest

from backend.llm.config import (
    DEFAULT_LLM_BASE_URL,
    DEFAULT_LLM_MODEL,
    DEFAULT_LLM_PROVIDER,
    LLMConfig,
    LLMConfigError,
    load_llm_config,
)


def test_load_llm_config_uses_defaults_without_api_key():
    config = load_llm_config(env={})

    assert config.provider == DEFAULT_LLM_PROVIDER
    assert config.base_url == DEFAULT_LLM_BASE_URL
    assert config.model == DEFAULT_LLM_MODEL
    assert config.api_key is None
    assert config.timeout_seconds == 60.0
    assert config.max_tokens == 2048
    assert config.temperature == 0.2
    assert config.json_mode is True
    assert config.thinking == "disabled"


def test_require_api_key_fails_clearly_without_key():
    config = LLMConfig(api_key=None)

    with pytest.raises(LLMConfigError) as exc_info:
        config.require_api_key()

    assert "LLM_API_KEY" in str(exc_info.value)
    assert "DEEPSEEK_API_KEY" in str(exc_info.value)


def test_llm_api_key_takes_priority_over_deepseek_api_key():
    config = load_llm_config(
        env={
            "LLM_API_KEY": "llm-key",
            "DEEPSEEK_API_KEY": "deepseek-key",
        }
    )

    assert config.api_key == "llm-key"


def test_deepseek_api_key_is_fallback():
    config = load_llm_config(env={"DEEPSEEK_API_KEY": "deepseek-key"})

    assert config.api_key == "deepseek-key"


def test_config_redaction_does_not_leak_api_key():
    config = LLMConfig(api_key="super-secret-api-key")

    redacted = config.redacted()

    assert redacted["api_key"] == "***"
    assert "super-secret-api-key" not in str(redacted)


def test_invalid_numeric_or_bool_config_fails_without_key_leak():
    with pytest.raises(LLMConfigError):
        load_llm_config(env={"LLM_TIMEOUT_SECONDS": "slow"})

    with pytest.raises(LLMConfigError):
        load_llm_config(env={"LLM_JSON_MODE": "maybe"})

