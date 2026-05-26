from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping
import os


DEFAULT_LLM_PROVIDER = "deepseek"
DEFAULT_LLM_BASE_URL = "https://api.deepseek.com"
DEFAULT_LLM_MODEL = "deepseek-v4-flash"
DEFAULT_LLM_TIMEOUT_SECONDS = 60.0
DEFAULT_LLM_MAX_TOKENS = 2048
DEFAULT_LLM_TEMPERATURE = 0.2
DEFAULT_LLM_JSON_MODE = True
DEFAULT_LLM_THINKING = "disabled"


class LLMConfigError(ValueError):
    pass


@dataclass(frozen=True)
class LLMConfig:
    provider: str = DEFAULT_LLM_PROVIDER
    base_url: str = DEFAULT_LLM_BASE_URL
    model: str = DEFAULT_LLM_MODEL
    api_key: str | None = None
    timeout_seconds: float = DEFAULT_LLM_TIMEOUT_SECONDS
    max_tokens: int = DEFAULT_LLM_MAX_TOKENS
    temperature: float = DEFAULT_LLM_TEMPERATURE
    json_mode: bool = DEFAULT_LLM_JSON_MODE
    thinking: str = DEFAULT_LLM_THINKING

    def require_api_key(self) -> str:
        if not self.api_key:
            raise LLMConfigError(
                "LLM API key is required. Set LLM_API_KEY or DEEPSEEK_API_KEY."
            )
        return self.api_key

    def redacted(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "base_url": self.base_url,
            "model": self.model,
            "api_key": "***" if self.api_key else None,
            "timeout_seconds": self.timeout_seconds,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "json_mode": self.json_mode,
            "thinking": self.thinking,
        }


def load_llm_config(env: Mapping[str, str] | None = None) -> LLMConfig:
    env = env if env is not None else os.environ
    return LLMConfig(
        provider=env.get("LLM_PROVIDER", DEFAULT_LLM_PROVIDER),
        base_url=env.get("LLM_BASE_URL", DEFAULT_LLM_BASE_URL),
        model=env.get("LLM_MODEL", DEFAULT_LLM_MODEL),
        api_key=env.get("LLM_API_KEY") or env.get("DEEPSEEK_API_KEY"),
        timeout_seconds=_parse_float(
            env.get("LLM_TIMEOUT_SECONDS"),
            DEFAULT_LLM_TIMEOUT_SECONDS,
            "LLM_TIMEOUT_SECONDS",
        ),
        max_tokens=_parse_int(
            env.get("LLM_MAX_TOKENS"),
            DEFAULT_LLM_MAX_TOKENS,
            "LLM_MAX_TOKENS",
        ),
        temperature=_parse_float(
            env.get("LLM_TEMPERATURE"),
            DEFAULT_LLM_TEMPERATURE,
            "LLM_TEMPERATURE",
        ),
        json_mode=_parse_bool(env.get("LLM_JSON_MODE"), DEFAULT_LLM_JSON_MODE),
        thinking=env.get("LLM_THINKING", DEFAULT_LLM_THINKING),
    )


def _parse_int(raw_value: str | None, default: int, name: str) -> int:
    if raw_value in (None, ""):
        return default
    try:
        return int(raw_value)
    except ValueError as exc:
        raise LLMConfigError(f"{name} must be an integer.") from exc


def _parse_float(raw_value: str | None, default: float, name: str) -> float:
    if raw_value in (None, ""):
        return default
    try:
        return float(raw_value)
    except ValueError as exc:
        raise LLMConfigError(f"{name} must be a number.") from exc


def _parse_bool(raw_value: str | None, default: bool) -> bool:
    if raw_value in (None, ""):
        return default
    normalized = raw_value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise LLMConfigError("LLM_JSON_MODE must be true or false.")

