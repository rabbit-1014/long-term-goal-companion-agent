import pytest

from backend.llm.config import LLMConfig, LLMConfigError
from backend.llm.openai_compatible_client import (
    LLMRequestError,
    OpenAICompatibleClient,
)


class FakeResponse:
    def __init__(self, payload=None, exception=None):
        self.payload = payload or {"choices": [{"message": {"content": "{}"}}]}
        self.exception = exception

    def raise_for_status(self):
        if self.exception is not None:
            raise self.exception

    def json(self):
        return self.payload


class FakeHTTPClient:
    def __init__(self, response=None):
        self.response = response or FakeResponse()
        self.calls = []

    def post(self, url, headers, json, timeout):
        self.calls.append(
            {
                "url": url,
                "headers": headers,
                "json": json,
                "timeout": timeout,
            }
        )
        return self.response


def test_openai_compatible_client_builds_json_chat_completion_request():
    http_client = FakeHTTPClient()
    config = LLMConfig(
        base_url="https://example.test/v1",
        model="deepseek-v4-flash",
        api_key="secret-key",
        timeout_seconds=12,
        max_tokens=99,
        temperature=0.1,
        json_mode=True,
    )
    client = OpenAICompatibleClient(config=config, http_client=http_client)

    response = client.create_chat_completion(
        messages=[{"role": "user", "content": "Return JSON."}]
    )

    call = http_client.calls[0]
    assert response == {"choices": [{"message": {"content": "{}"}}]}
    assert call["url"] == "https://example.test/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer secret-key"
    assert call["json"]["model"] == "deepseek-v4-flash"
    assert call["json"]["messages"] == [{"role": "user", "content": "Return JSON."}]
    assert call["json"]["max_tokens"] == 99
    assert call["json"]["temperature"] == 0.1
    assert call["json"]["response_format"] == {"type": "json_object"}
    assert "tools" not in call["json"]
    assert "stream" not in call["json"]
    assert call["timeout"] == 12


def test_client_requires_api_key_before_request():
    http_client = FakeHTTPClient()
    client = OpenAICompatibleClient(
        config=LLMConfig(api_key=None),
        http_client=http_client,
    )

    with pytest.raises(LLMConfigError):
        client.create_chat_completion(messages=[{"role": "user", "content": "hi"}])

    assert http_client.calls == []


def test_client_wraps_request_errors_without_api_key_leak():
    http_client = FakeHTTPClient(response=FakeResponse(exception=RuntimeError("boom")))
    client = OpenAICompatibleClient(
        config=LLMConfig(api_key="super-secret-key"),
        http_client=http_client,
    )

    with pytest.raises(LLMRequestError) as exc_info:
        client.create_chat_completion(prompt="Return JSON.")

    assert "super-secret-key" not in str(exc_info.value)

