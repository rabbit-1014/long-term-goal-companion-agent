import json

import pytest

from backend.llm.response_parser import (
    LLMEmptyContentError,
    LLMJSONParseError,
    LLMSchemaParseError,
    LLMTruncatedResponseError,
    parse_llm_chat_completion_response,
)
from backend.validators.output_validator import validate_companion_agent_output


def _raw_response(content: str, finish_reason: str = "stop") -> dict:
    return {
        "choices": [
            {
                "finish_reason": finish_reason,
                "message": {
                    "content": content,
                    "reasoning_content": "this must be ignored",
                },
            }
        ]
    }


def test_parse_orchestrator_decision():
    parsed = parse_llm_chat_completion_response(
        _raw_response(
            json.dumps(
                {
                    "agent_name": "OrchestratorAgent",
                    "next_action": "intervene",
                    "reason": "user needs support",
                    "task_status": "pending",
                }
            )
        ),
        agent_name="OrchestratorAgent",
    )

    assert parsed.agent_name == "OrchestratorAgent"
    assert parsed.next_action == "intervene"


def test_parse_companion_agent_output():
    parsed = parse_llm_chat_completion_response(
        _raw_response(
            json.dumps(
                {
                    "agent_name": "InterventionAgent",
                    "output_type": "intervention",
                    "user_visible_response": "先做一句话就好。",
                    "update_requests": [],
                },
                ensure_ascii=False,
            )
        ),
        agent_name="InterventionAgent",
    )

    assert parsed.agent_name == "InterventionAgent"
    assert parsed.output_type == "intervention"


def test_missing_output_type_fails_schema_parse():
    with pytest.raises(LLMSchemaParseError):
        parse_llm_chat_completion_response(
            _raw_response(
                json.dumps(
                    {
                        "agent_name": "InterventionAgent",
                        "user_visible_response": "先做一句话就好。",
                        "update_requests": [],
                    },
                    ensure_ascii=False,
                )
            ),
            agent_name="InterventionAgent",
        )


def test_empty_content_fails():
    with pytest.raises(LLMEmptyContentError):
        parse_llm_chat_completion_response(
            _raw_response(""),
            agent_name="OrchestratorAgent",
        )


def test_invalid_json_fails():
    with pytest.raises(LLMJSONParseError):
        parse_llm_chat_completion_response(
            _raw_response("not-json"),
            agent_name="OrchestratorAgent",
        )


def test_length_finish_reason_fails_as_truncated():
    with pytest.raises(LLMTruncatedResponseError):
        parse_llm_chat_completion_response(
            _raw_response('{"agent_name": "OrchestratorAgent"', finish_reason="length"),
            agent_name="OrchestratorAgent",
        )


def test_wrong_agent_name_fails():
    with pytest.raises(LLMSchemaParseError):
        parse_llm_chat_completion_response(
            _raw_response(
                json.dumps(
                    {
                        "agent_name": "MemoryAgent",
                        "output_type": "memory_update",
                        "user_visible_response": "",
                        "update_requests": [],
                    }
                )
            ),
            agent_name="InterventionAgent",
        )


def test_parser_boundary_does_not_replace_validator_permissions():
    parsed = parse_llm_chat_completion_response(
        _raw_response(
            json.dumps(
                {
                    "agent_name": "InterventionAgent",
                    "output_type": "intervention",
                    "user_visible_response": "我先回应当前问题。",
                    "update_requests": [
                        {
                            "request_type": "goal_update",
                            "payload": {
                                "user_id": "user_001",
                                "current_goal_snapshot": {"target": "write weekly"},
                                "evidence": {"message": "I want to write more"},
                                "source": "InterventionAgent",
                            },
                        }
                    ],
                },
                ensure_ascii=False,
            )
        ),
        agent_name="InterventionAgent",
    )

    validation = validate_companion_agent_output(parsed.model_dump())

    assert parsed.agent_name == "InterventionAgent"
    assert validation["success"] is False
    assert "InterventionAgent cannot emit request_type goal_update" in validation["message"]

