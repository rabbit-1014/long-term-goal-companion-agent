import os

import pytest

from backend.llm.agent_llm_runner import AgentLLMRunner
from backend.schemas.companion_schema import (
    CompanionAgentOutput,
    CompanionState,
    CompanionUserInput,
    OrchestratorDecision,
)
from backend.storage.db import DEFAULT_DB_PATH
from backend.validators.output_validator import validate_companion_agent_output


SMOKE_TEST_ENABLED = os.environ.get("RUN_LLM_SMOKE_TESTS") == "1" and bool(
    os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
)

INTERVENTION_SMOKE_OUTPUT_SCHEMA = """
只返回一个 JSON 对象，不要返回 markdown 或解释。
必须严格使用下面的结构：
{
  "agent_name": "InterventionAgent",
  "output_type": "intervention",
  "user_visible_response": "中文用户可见回应",
  "update_requests": [],
  "task_status": "done"
}
本测试场景禁止写任何 update_requests；`update_requests` 必须是空列表 []。
禁止输出 `goal_update`。
禁止输出 `memory_upsert`。
禁止输出 `state_patch`。
"""


CLARIFICATION_SMOKE_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "ClarificationAgent",
  "output_type": "clarification",
  "user_visible_response": "one concise Chinese clarification question or an empty string",
  "update_requests": [],
  "task_status": "need_user_input"
}
This smoke test does not require goal persistence. Prefer update_requests: [].
If update_requests is not empty, each item must use the exact shape:
{"request_type": "event_append" or "goal_update", "payload": {...}}.
Do not output memory_upsert.
Do not output state_patch.
"""

MEMORY_SMOKE_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "MemoryAgent",
  "output_type": "memory_update",
  "user_visible_response": "",
  "update_requests": []
}
If you write a memory, use only this exact request shape:
{
  "request_type": "memory_upsert",
  "payload": {
    "user_id": "user_single_agent_smoke",
    "memory_type": "interaction_preference",
    "content": "short stable memory content",
    "evidence": {"message": "evidence from the user input"},
    "source": "MemoryAgent",
    "condition_text": "when discussing projects",
    "confidence": 0.0
  }
}
The confidence value must be a number from 0.0 to 1.0.
Do not output event_append.
Do not output goal_update.
Do not output state_patch.
"""


pytestmark = pytest.mark.skipif(
    not SMOKE_TEST_ENABLED,
    reason="Single-agent LLM smoke tests require RUN_LLM_SMOKE_TESTS=1 and an API key.",
)


def _state() -> CompanionState:
    return CompanionState(
        user_input=CompanionUserInput(
            user_id="user_single_agent_smoke",
            message="我今天不想学了，帮我先做一个能开始的小动作。",
        )
    )


def test_orchestrator_agent_real_llm_single_agent_output():
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before OrchestratorAgent smoke test")

    result = AgentLLMRunner().run(
        agent_name="OrchestratorAgent",
        companion_state=_state(),
        selected_skill_ids=["multi_intent_routing", "clarification_threshold"],
    )

    assert isinstance(result, OrchestratorDecision)
    assert result.agent_name == "OrchestratorAgent"
    assert result.next_action in {
        "clarify",
        "intervene",
        "memory_update",
        "finalize",
        "safe_fallback",
    }
    assert result.reason is None or isinstance(result.reason, str)
    assert isinstance(result.task_status, str)
    assert not hasattr(result, "update_requests")
    assert not hasattr(result, "user_visible_response")
    assert not DEFAULT_DB_PATH.exists()


def test_intervention_agent_real_llm_single_agent_output_validates():
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before InterventionAgent smoke test")

    result = AgentLLMRunner().run(
        agent_name="InterventionAgent",
        companion_state=_state(),
        agent_task=(
            "请给用户一个低压力、可立即开始的小动作。"
            "请返回中文用户可见回应。"
            "本轮只测试用户可见回应，update_requests 必须返回空列表 []。"
            "不要写事件，不要写目标更新，不要写记忆。"
        ),
        selected_skill_ids=["low_motivation_start"],
        output_schema=INTERVENTION_SMOKE_OUTPUT_SCHEMA,
    )

    assert isinstance(result, CompanionAgentOutput)
    assert result.agent_name == "InterventionAgent"
    assert result.output_type == "intervention"
    assert result.user_visible_response.strip()
    assert result.update_requests == []

    validation_result = validate_companion_agent_output(
        result.model_dump(mode="json")
    )

    assert validation_result["success"] is True
    assert validation_result["errors"] == []
    assert not DEFAULT_DB_PATH.exists()


def test_clarification_agent_real_llm_single_agent_output_validates():
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before ClarificationAgent smoke test")

    state = CompanionState(
        user_input=CompanionUserInput(
            user_id="user_single_agent_smoke",
            message="我想准备实习面试，但现在方向有点乱，先帮我理一下该确认什么。",
        )
    )

    result = AgentLLMRunner().run(
        agent_name="ClarificationAgent",
        companion_state=state,
        agent_task=(
            "请判断是否需要澄清当前目标；如果需要，只问一个最关键的问题。"
            "不要提供普通建议，不要写记忆。"
        ),
        selected_skill_ids=[],
        output_schema=CLARIFICATION_SMOKE_OUTPUT_SCHEMA,
    )

    assert isinstance(result, CompanionAgentOutput)
    assert result.agent_name == "ClarificationAgent"
    assert result.output_type == "clarification"
    assert isinstance(result.user_visible_response, str)
    assert all(
        update_request.request_type in {"event_append", "goal_update"}
        for update_request in result.update_requests
    )

    validation_result = validate_companion_agent_output(
        result.model_dump(mode="json")
    )

    assert validation_result["success"] is True
    assert validation_result["errors"] == []
    assert not DEFAULT_DB_PATH.exists()


def test_memory_agent_real_llm_single_agent_output_validates():
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before MemoryAgent smoke test")

    state = CompanionState(
        user_input=CompanionUserInput(
            user_id="user_single_agent_smoke",
            message="以后我们讨论项目时，英文术语都请配中文解释，这样我更容易理解。",
        )
    )

    result = AgentLLMRunner().run(
        agent_name="MemoryAgent",
        companion_state=state,
        agent_task=(
            "请判断本轮是否存在值得写入长期记忆的信息；"
            "如果写入，只能生成 memory_upsert，不要回应用户，不要写目标或事件。"
        ),
        selected_skill_ids=[],
        output_schema=MEMORY_SMOKE_OUTPUT_SCHEMA,
    )

    assert isinstance(result, CompanionAgentOutput)
    assert result.agent_name == "MemoryAgent"
    assert result.output_type == "memory_update"
    assert result.user_visible_response.strip() == ""
    assert all(
        update_request.request_type == "memory_upsert"
        for update_request in result.update_requests
    )
    for update_request in result.update_requests:
        confidence = update_request.payload.confidence
        assert isinstance(confidence, float)
        assert 0.0 <= confidence <= 1.0

    validation_result = validate_companion_agent_output(
        result.model_dump(mode="json")
    )

    assert validation_result["success"] is True
    assert validation_result["errors"] == []
    assert not DEFAULT_DB_PATH.exists()
