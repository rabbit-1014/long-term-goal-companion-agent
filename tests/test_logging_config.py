import logging

from backend.llm.config import LLMConfig
from backend.llm.openai_compatible_client import OpenAICompatibleClient
from backend.logging_config import LOGGER_ROOT_NAME, get_logger, setup_logging


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}]}


class FakeHTTPClient:
    def post(self, url, headers, json, timeout):
        return FakeResponse()


def _companion_file_handlers():
    logger = logging.getLogger(LOGGER_ROOT_NAME)
    return [
        handler
        for handler in logger.handlers
        if getattr(handler, "_companion_file_handler", False)
    ]


def test_setup_logging_creates_file_and_writes_log(tmp_path):
    log_file = tmp_path / "app.log"
    setup_logging(log_file)

    logger = get_logger("tests.logging_config")
    logger.info("logging smoke status=%s", "ok")

    content = log_file.read_text(encoding="utf-8")
    assert log_file.exists()
    assert "INFO" in content
    assert "companion.tests.logging_config" in content
    assert "logging smoke status=ok" in content


def test_setup_logging_repeated_calls_keep_single_file_handler(tmp_path):
    log_file = tmp_path / "repeat.log"

    setup_logging(log_file)
    setup_logging(log_file)
    setup_logging(log_file)

    handlers = _companion_file_handlers()
    assert len(handlers) == 1

    logger = get_logger("tests.repeat")
    logger.info("single handler check")
    content = log_file.read_text(encoding="utf-8")
    assert content.count("single handler check") == 1


def test_llm_logging_does_not_include_api_key(tmp_path):
    log_file = tmp_path / "llm.log"
    fake_api_key = "fake-secret-api-key-for-log-test"
    setup_logging(log_file)

    client = OpenAICompatibleClient(
        config=LLMConfig(
            provider="deepseek",
            base_url="https://example.test",
            model="deepseek-v4-flash",
            api_key=fake_api_key,
        ),
        http_client=FakeHTTPClient(),
    )

    client.create_chat_completion(messages=[{"role": "user", "content": "Return JSON."}])

    content = log_file.read_text(encoding="utf-8")
    assert "LLM request started" in content
    assert "LLM request success" in content
    assert fake_api_key not in content
    assert "Authorization" not in content
    assert "Return JSON." not in content
