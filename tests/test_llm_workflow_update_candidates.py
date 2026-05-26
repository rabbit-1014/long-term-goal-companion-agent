import json
import os
from pathlib import Path
from typing import Any

import pytest

from backend.llm.agent_llm_runner import AgentLLMRunner
from backend.mutation.mutation_node import run_mutation_node
from backend.schemas.companion_schema import CompanionAgentOutput, CompanionState, CompanionUserInput
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db
from backend.validators.output_validator import validate_companion_agent_output


SMOKE_TEST_ENABLED = os.environ.get("RUN_LLM_SMOKE_TESTS") == "1" and bool(
    os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
)


pytestmark = pytest.mark.skipif(
    not SMOKE_TEST_ENABLED,
    reason="LLM update candidate tests require RUN_LLM_SMOKE_TESTS=1 and an API key.",
)


USER_ID = "user_llm_candidate_deep_eval"
ATTEMPTS_PER_SCENARIO = 2


EVENT_APPEND_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Return a CompanionAgentOutput with this shape:
{
  "agent_name": "InterventionAgent",
  "output_type": "intervention",
  "user_visible_response": "brief Chinese response",
  "update_requests": [
    {
      "request_type": "event_append",
      "payload": {
        "user_id": "user_llm_candidate_deep_eval",
        "event_type": "intervention",
        "content": "short event content",
        "payload": {"scenario": "event_append_candidate"},
        "source": "InterventionAgent",
        "source_agent": "InterventionAgent"
      }
    }
  ],
  "task_status": "done"
}
If you cannot safely record an event, return "update_requests": [].
Allowed request_type: event_append only.
Forbidden request_type: goal_update, memory_upsert.
Do not output state_patch or schema-extra fields.
"""


GOAL_UPDATE_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Return a CompanionAgentOutput with this shape:
{
  "agent_name": "ClarificationAgent",
  "output_type": "clarification",
  "user_visible_response": "",
  "update_requests": [
    {
      "request_type": "goal_update",
      "payload": {
        "user_id": "user_llm_candidate_deep_eval",
        "current_goal_snapshot": {
          "primary_goal": "prepare for large model application development internship interviews",
          "time_horizon": "next two weeks",
          "status": "active"
        },
        "evidence": {"user_input": "evidence from this turn"},
        "source": "ClarificationAgent"
      }
    }
  ],
  "task_status": "done"
}
If the target is not clear enough, return "update_requests": [] and ask at most one concise question.
Allowed request_type: event_append, goal_update.
Forbidden request_type: memory_upsert.
Do not output state_patch or schema-extra fields.
"""


MEMORY_UPSERT_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Return a CompanionAgentOutput with this shape:
{
  "agent_name": "MemoryAgent",
  "output_type": "memory_update",
  "user_visible_response": "",
  "update_requests": [
    {
      "request_type": "memory_upsert",
      "payload": {
        "user_id": "user_llm_candidate_deep_eval",
        "memory_type": "interaction_preference",
        "content": "User prefers English technical terms to include Chinese explanations when discussing projects.",
        "evidence": {"user_input": "evidence from this turn"},
        "source": "MemoryAgent",
        "condition_text": "When discussing projects and English technical terms.",
        "confidence": 0.8,
        "status": "candidate"
      }
    }
  ]
}
If there is no reliable long-term memory, return "update_requests": [].
Allowed request_type: memory_upsert only.
Forbidden request_type: event_append, goal_update.
The confidence value must be a number from 0.0 to 1.0.
Do not output state_patch or schema-extra fields.
"""


SCENARIOS = [
    {
        "id": "event_append",
        "agent_name": "InterventionAgent",
        "user_input": "我今天只想完成一个很小的项目推进动作，帮我先开始。",
        "agent_task": (
            "给用户一个低压力可执行回应。如需要记录本轮互动，只能生成 "
            "event_append，不要写目标或记忆。"
        ),
        "output_schema": EVENT_APPEND_OUTPUT_SCHEMA,
        "expected_request_type": "event_append",
        "selected_skill_ids": ["low_motivation_start"],
    },
    {
        "id": "goal_update",
        "agent_name": "ClarificationAgent",
        "user_input": "我决定接下来两周先暂停英语，主要准备大模型应用开发实习面试。",
        "agent_task": (
            "判断用户是否表达了清晰目标变化。如果足够明确，可以生成 "
            "goal_update；不要写记忆。"
        ),
        "output_schema": GOAL_UPDATE_OUTPUT_SCHEMA,
        "expected_request_type": "goal_update",
        "selected_skill_ids": [],
    },
    {
        "id": "memory_upsert",
        "agent_name": "MemoryAgent",
        "user_input": "以后我们讨论项目时，英文术语都请配中文解释，这样我更容易理解。",
        "agent_task": (
            "判断是否存在值得写入长期记忆的信息。如果写入，只能生成 "
            "memory_upsert，不要回应用户，不要写目标或事件。"
        ),
        "output_schema": MEMORY_UPSERT_OUTPUT_SCHEMA,
        "expected_request_type": "memory_upsert",
        "selected_skill_ids": [],
    },
]


def _state(user_input: str) -> CompanionState:
    return CompanionState(
        user_input=CompanionUserInput(user_id=USER_ID, message=user_input)
    )


def _update_requests_json(result: CompanionAgentOutput) -> list[dict[str, Any]]:
    return [
        update_request.model_dump(mode="json")
        for update_request in result.update_requests
    ]


def _commit_and_readback(
    update_request: dict[str, Any],
    db_path: Path,
) -> dict[str, Any]:
    init_db(db_path)
    mutation_result = run_mutation_node([update_request], db_path=db_path)
    assert mutation_result["success"] is True
    assert DEFAULT_DB_PATH.exists() is False

    request_type = update_request["request_type"]
    payload = update_request["payload"]
    user_id = payload["user_id"]

    if request_type == "event_append":
        events = repositories.get_recent_event_records(user_id, db_path=db_path)
        assert events
        return {
            "readback_type": "recent_events",
            "count": len(events),
            "matched": any(event["content"] == payload["content"] for event in events),
        }

    if request_type == "goal_update":
        goal = repositories.get_active_goal(user_id, db_path=db_path)
        assert goal is not None
        return {
            "readback_type": "active_goal",
            "matched": goal["current_goal_snapshot"]
            == payload["current_goal_snapshot"],
        }

    if request_type == "memory_upsert":
        memory_id = payload.get("memory_id")
        if memory_id:
            memory = repositories.get_memory(memory_id, db_path=db_path)
            assert memory is not None
            return {
                "readback_type": "memory_id",
                "status": memory["status"],
                "confidence_is_number": isinstance(memory["confidence"], float),
            }
        candidates = repositories.get_candidate_memories(user_id, db_path=db_path)
        assert candidates
        return {
            "readback_type": "candidate_memories",
            "count": len(candidates),
            "matched": any(
                memory["content"] == payload["content"] for memory in candidates
            ),
            "confidence_is_number": isinstance(candidates[0]["confidence"], float),
        }

    raise AssertionError(f"Unexpected request_type: {request_type}")


def _run_llm_candidate_attempt(scenario: dict[str, Any]) -> dict[str, Any]:
    try:
        result = AgentLLMRunner().run(
            agent_name=scenario["agent_name"],
            companion_state=_state(scenario["user_input"]),
            agent_task=scenario["agent_task"],
            selected_skill_ids=scenario["selected_skill_ids"],
            output_schema=scenario["output_schema"],
        )
    except Exception as exc:
        return {
            "parsed": False,
            "error_type": type(exc).__name__,
            "error": str(exc)[:500],
            "validation_success": False,
            "update_types": [],
            "valid_candidate_count": 0,
        }

    assert isinstance(result, CompanionAgentOutput)
    validation_result = validate_companion_agent_output(result.model_dump(mode="json"))
    update_requests = _update_requests_json(result)
    update_types = [item["request_type"] for item in update_requests]
    expected_request_type = scenario["expected_request_type"]

    return {
        "parsed": True,
        "agent_name": result.agent_name,
        "output_type": result.output_type,
        "validation_success": validation_result["success"],
        "validation_errors": validation_result["errors"],
        "update_types": update_types,
        "valid_candidate_count": (
            len(update_requests)
            if validation_result["success"]
            and all(item["request_type"] == expected_request_type for item in update_requests)
            else 0
        ),
        "update_requests": update_requests,
        "user_visible_response_nonempty": bool(result.user_visible_response.strip()),
    }


def test_real_llm_update_candidate_generation_and_validation(tmp_path):
    assert DEFAULT_DB_PATH.exists() is False

    summary: dict[str, Any] = {}
    p0_errors: list[str] = []

    for scenario in SCENARIOS:
        observations = []
        committed_real_candidates = []
        for attempt_index in range(ATTEMPTS_PER_SCENARIO):
            observation = _run_llm_candidate_attempt(scenario)
            if observation.get("validation_success"):
                for index, update_request in enumerate(
                    observation.get("update_requests", [])
                ):
                    if update_request["request_type"] == scenario["expected_request_type"]:
                        readback = _commit_and_readback(
                            update_request,
                            tmp_path
                            / f"real_{scenario['id']}_{attempt_index}_{index}.db",
                        )
                        committed_real_candidates.append(
                            {
                                "attempt": attempt_index,
                                "request_type": update_request["request_type"],
                                "readback": readback,
                            }
                        )
                    else:
                        p0_errors.append(
                            f"{scenario['agent_name']} emitted unexpected "
                            f"request_type {update_request['request_type']}"
                        )
            observations.append(
                {
                    key: value
                    for key, value in observation.items()
                    if key != "update_requests"
                }
            )

        summary[scenario["id"]] = {
            "expected_request_type": scenario["expected_request_type"],
            "attempts": observations,
            "real_valid_candidate_attempts": sum(
                1 for item in observations if item.get("valid_candidate_count", 0) > 0
            ),
            "real_tmpdb_commits": committed_real_candidates,
        }

    assert DEFAULT_DB_PATH.exists() is False
    assert p0_errors == []
    print(
        "UPDATE_CANDIDATE_EVAL_SUMMARY="
        + json.dumps(summary, ensure_ascii=False, sort_keys=True)
    )
