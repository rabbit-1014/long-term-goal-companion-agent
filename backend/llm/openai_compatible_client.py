from __future__ import annotations

from typing import Any

import httpx

from backend.logging_config import get_logger
from backend.llm.config import LLMConfig, LLMConfigError, load_llm_config


class LLMRequestError(RuntimeError):
    pass


logger = get_logger(__name__)


class OpenAICompatibleClient:
    """Small chat-completions client with an injectable HTTP transport."""

    def __init__(
        self,
        config: LLMConfig | None = None,
        http_client: Any | None = None,
    ) -> None:
        self.config = config or load_llm_config()
        self.http_client = http_client or httpx.Client()

    def create_chat_completion(
        self,
        messages: list[dict[str, str]] | None = None,
        prompt: str | None = None,
    ) -> dict[str, Any]:
        if messages is None:
            if prompt is None:
                raise LLMRequestError("messages or prompt is required.")
            messages = [{"role": "user", "content": prompt}]

        try:
            api_key = self.config.require_api_key()
        except LLMConfigError:
            logger.error(
                "LLM request config failed provider=%s model=%s error_type=%s",
                self.config.provider,
                self.config.model,
                "LLMConfigError",
            )
            raise

        url = self.config.base_url.rstrip("/") + "/chat/completions"
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": messages,
            "max_tokens": self.config.max_tokens,
            "temperature": self.config.temperature,
        }
        if self.config.json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

        try:
            logger.info(
                "LLM request started provider=%s model=%s json_mode=%s",
                self.config.provider,
                self.config.model,
                self.config.json_mode,
            )
            response = self.http_client.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.config.timeout_seconds,
            )
            if hasattr(response, "raise_for_status"):
                response.raise_for_status()
            response_payload = response.json()
            logger.info(
                "LLM request success provider=%s model=%s",
                self.config.provider,
                self.config.model,
            )
            return response_payload
        except Exception as exc:
            logger.error(
                "LLM request failed provider=%s model=%s error_type=%s",
                self.config.provider,
                self.config.model,
                type(exc).__name__,
            )
            raise LLMRequestError("LLM chat completion request failed.") from exc
