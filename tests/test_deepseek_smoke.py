import json
import os

import pytest

from backend.llm.config import load_llm_config
from backend.llm.openai_compatible_client import OpenAICompatibleClient
from backend.llm.response_parser import extract_message_content
from backend.storage.db import DEFAULT_DB_PATH


@pytest.mark.skipif(
    os.environ.get("RUN_LLM_SMOKE_TESTS") != "1"
    or not (os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")),
    reason="DeepSeek smoke test requires RUN_LLM_SMOKE_TESTS=1 and an API key.",
)
def test_deepseek_flash_smoke_json_response():
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before DeepSeek smoke test")

    config = load_llm_config()
    client = OpenAICompatibleClient(config=config)
    raw_response = client.create_chat_completion(
        messages=[
            {
                "role": "user",
                "content": 'Return only valid JSON like {"ok": true}.',
            }
        ]
    )
    content = extract_message_content(raw_response)
    parsed = json.loads(content)

    assert isinstance(parsed, dict)
    assert content.strip()
    assert not DEFAULT_DB_PATH.exists()
