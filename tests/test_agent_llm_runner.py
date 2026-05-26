import json

import pytest

from backend.llm.agent_llm_runner import AgentLLMRunner
from backend.llm.response_parser import LLMSchemaParseError
from backend.schemas.companion_schema import CompanionState, CompanionUserInput
from backend.storage.db import DEFAULT_DB_PATH


class FakeLLMClient:
    def __init__(self, raw_response):
        self.raw_response = raw_response
        self.calls = []

    def create_chat_completion(self, messages):
        self.calls.append(messages)
        return self.raw_response


def _state() -> CompanionState:
    return CompanionState(
        user_input=CompanionUserInput(
            user_id="user_001",
            message="I need one small step.",
        )
    )


def _raw_response(content: dict) -> dict:
    return {
        "choices": [
            {
                "finish_reason": "stop",
                "message": {"content": json.dumps(content, ensure_ascii=False)},
            }
        ]
    }


def test_agent_llm_runner_returns_orchestrator_decision():
    fake_client = FakeLLMClient(
        _raw_response(
            {
                "agent_name": "OrchestratorAgent",
                "next_action": "intervene",
                "reason": "user needs a response",
                "task_status": "pending",
            }
        )
    )
    runner = AgentLLMRunner(client=fake_client)

    result = runner.run(
        agent_name="OrchestratorAgent",
        companion_state=_state(),
        selected_skill_ids=["multi_intent_routing"],
    )

    assert result.agent_name == "OrchestratorAgent"
    assert result.next_action == "intervene"
    assert "I need one small step." in fake_client.calls[0][0]["content"]


def test_agent_llm_runner_returns_companion_agent_output():
    fake_client = FakeLLMClient(
        _raw_response(
            {
                "agent_name": "InterventionAgent",
                "output_type": "intervention",
                "user_visible_response": "先写一句话就好。",
                "update_requests": [],
            }
        )
    )
    runner = AgentLLMRunner(client=fake_client)

    result = runner.run(
        agent_name="InterventionAgent",
        companion_state=_state(),
        agent_task="Give one small step.",
        selected_skill_ids=["low_motivation_start"],
    )

    assert result.agent_name == "InterventionAgent"
    assert result.output_type == "intervention"
    assert result.user_visible_response == "先写一句话就好。"
    assert "low_motivation_start" in fake_client.calls[0][0]["content"]


def test_agent_llm_runner_surfaces_schema_parse_failures():
    fake_client = FakeLLMClient(
        _raw_response(
            {
                "agent_name": "InterventionAgent",
                "user_visible_response": "missing output_type",
                "update_requests": [],
            }
        )
    )
    runner = AgentLLMRunner(client=fake_client)

    with pytest.raises(LLMSchemaParseError):
        runner.run(agent_name="InterventionAgent", companion_state=_state())


def test_agent_llm_runner_does_not_create_app_db():
    fake_client = FakeLLMClient(
        _raw_response(
            {
                "agent_name": "MemoryAgent",
                "output_type": "memory_update",
                "user_visible_response": "",
                "update_requests": [],
            }
        )
    )
    runner = AgentLLMRunner(client=fake_client)
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before LLM runner test")

    result = runner.run(agent_name="MemoryAgent", companion_state=_state())

    assert result.agent_name == "MemoryAgent"
    assert not DEFAULT_DB_PATH.exists()

