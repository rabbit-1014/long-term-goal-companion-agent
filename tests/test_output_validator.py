import backend.validators.output_validator as output_validator
from backend.validators.output_validator import validate_companion_agent_output


def _companion_output(
    agent_name: str = "ClarificationAgent",
    request_type: str = "goal_update",
    payload: dict | None = None,
) -> dict:
    return {
        "agent_name": agent_name,
        "output_type": "validator_test_output",
        "user_visible_response": "Let's make the goal clearer.",
        "update_requests": [
            {
                "request_type": request_type,
                "payload": payload
                or {
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target": "write weekly"},
                    "evidence": {"message_id": "msg_001"},
                    "source": "ClarificationAgent",
                },
            }
        ],
    }


def test_legacy_validate_agent_output_entrypoint_is_removed():
    assert not hasattr(output_validator, "validate_agent_output")


def test_clarification_agent_goal_update_passes_companion_validation():
    result = validate_companion_agent_output(_companion_output())

    assert result["success"] is True


def test_goal_interpreter_no_longer_passes_as_companion_agent():
    result = validate_companion_agent_output(
        _companion_output(agent_name="GoalInterpreter")
    )

    assert result["success"] is False
    assert "GoalInterpreter" in result["message"]


def test_old_goal_request_types_fail_validation():
    for request_type in ["goal_create", "goal_draft_update"]:
        result = validate_companion_agent_output(
            _companion_output(
                request_type=request_type,
                payload={"user_id": "user_001"},
            )
        )

        assert result["success"] is False
        assert request_type in result["message"]


def test_removed_state_patch_field_fails_validation():
    output = _companion_output()
    output["state_patch"] = {"write_db": {"table": "goals"}}

    result = validate_companion_agent_output(output)

    assert result["success"] is False
    assert "schema validation failed" in result["message"]
    assert "state_patch" in result["message"]


def test_memory_marker_in_non_memory_agent_output_fails_validation():
    output = _companion_output()
    output["memory_signal"] = {"candidate": "This belongs to MemoryAgent."}

    result = validate_companion_agent_output(output)

    assert result["success"] is False
    assert "memory_signal" in result["message"]
