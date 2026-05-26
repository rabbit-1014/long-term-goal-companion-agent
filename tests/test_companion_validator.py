import pytest

from backend.validators.output_validator import validate_companion_agent_output


def _event_payload() -> dict:
    return {
        "user_id": "user_001",
        "event_type": "intervention",
        "content": "Try one sentence today.",
    }


def _memory_payload() -> dict:
    return {
        "user_id": "user_001",
        "memory_type": "interaction_preference",
        "content": "User prefers short writing practice.",
        "evidence": {"event_id": "event_001"},
        "source": "memory_agent",
    }


def _goal_update_payload() -> dict:
    return {
        "user_id": "user_001",
        "current_goal_snapshot": {"target": "write weekly"},
        "evidence": {"message": "I want to write more"},
        "source": "ClarificationAgent",
    }


PAYLOAD_BY_REQUEST_TYPE = {
    "event_append": _event_payload,
    "memory_upsert": _memory_payload,
    "goal_update": _goal_update_payload,
}


def _companion_output(
    agent_name: str,
    request_type: str | None = None,
    payload: dict | None = None,
    **extra,
) -> dict:
    output = {
        "agent_name": agent_name,
        "output_type": "companion_test_output",
        "user_visible_response": "A small step is enough today.",
        "update_requests": [],
    }
    if request_type is not None:
        output["update_requests"].append(
            {
                "request_type": request_type,
                "payload": payload or PAYLOAD_BY_REQUEST_TYPE[request_type](),
            }
        )
    output.update(extra)
    return output


@pytest.mark.parametrize(
    ("agent_name", "request_type"),
    [
        ("MemoryAgent", "memory_upsert"),
        ("ClarificationAgent", "event_append"),
        ("ClarificationAgent", "goal_update"),
        ("InterventionAgent", "event_append"),
    ],
)
def test_companion_agents_can_emit_only_their_allowed_request_types(
    agent_name,
    request_type,
):
    result = validate_companion_agent_output(
        _companion_output(agent_name, request_type=request_type)
    )

    assert result["success"] is True
    assert result["errors"] == []


@pytest.mark.parametrize(
    ("agent_name", "request_type"),
    [
        ("MemoryAgent", "event_append"),
        ("MemoryAgent", "goal_update"),
        ("OrchestratorAgent", "event_append"),
        ("OrchestratorAgent", "memory_upsert"),
        ("OrchestratorAgent", "goal_update"),
        ("ClarificationAgent", "memory_upsert"),
        ("InterventionAgent", "memory_upsert"),
        ("InterventionAgent", "goal_update"),
    ],
)
def test_companion_agents_cannot_emit_disallowed_request_types(
    agent_name,
    request_type,
):
    result = validate_companion_agent_output(
        _companion_output(agent_name, request_type=request_type)
    )

    assert result["success"] is False
    assert f"{agent_name} cannot emit request_type {request_type}" in result["message"]


def test_orchestrator_agent_can_emit_no_update_requests():
    result = validate_companion_agent_output(
        _companion_output(
            "OrchestratorAgent",
            user_visible_response="",
        )
    )

    assert result["success"] is True
    assert result["errors"] == []


def test_old_goal_agents_no_longer_have_companion_permissions():
    for agent_name in ["GoalInterpreter", "GoalAgent"]:
        result = validate_companion_agent_output(
            _companion_output(
                agent_name,
                request_type="goal_update",
                payload=_goal_update_payload(),
            )
        )

        assert result["success"] is False
        assert f"Unknown companion agent for request permission: {agent_name}" in result["message"]


def test_companion_validator_rejects_old_request_types():
    for request_type in [
        "task_pack_status_update",
        "goal_create",
        "goal_draft_update",
    ]:
        result = validate_companion_agent_output(
            _companion_output(
                "ClarificationAgent",
                request_type=request_type,
                payload={"user_id": "user_001"},
            )
        )

        assert result["success"] is False
        assert "schema validation failed" in result["message"]
        assert request_type in result["message"]


def test_companion_validator_rejects_payload_field_errors_as_failed():
    result = validate_companion_agent_output(
        _companion_output(
            "InterventionAgent",
            request_type="event_append",
            payload={
                "user_id": "user_001",
                "event_type": "intervention",
                "summary": "This must not replace content.",
            },
        )
    )

    assert result["success"] is False
    assert result["skipped_checks"] == []
    assert "summary" in result["message"]


def test_companion_validator_rejects_memory_signal_fields():
    result = validate_companion_agent_output(
        _companion_output(
            "InterventionAgent",
            request_type="event_append",
            payload=_event_payload(),
            memory_signal={"candidate": "User may prefer writing practice."},
        )
    )

    assert result["success"] is False
    assert "memory_signal" in result["message"]


def test_companion_validator_rejects_removed_state_patch_field():
    result = validate_companion_agent_output(
        _companion_output(
            "MemoryAgent",
            request_type="memory_upsert",
            payload=_memory_payload(),
            state_patch={"write_db": {"table": "memories"}},
        )
    )

    assert result["success"] is False
    assert "schema validation failed" in result["message"]
    assert "state_patch" in result["message"]


def test_companion_validator_allows_no_update_requests_for_content_agents():
    for agent_name in ["InterventionAgent", "ClarificationAgent", "MemoryAgent"]:
        result = validate_companion_agent_output(
            _companion_output(
                agent_name,
                user_visible_response="Plain text is enough.",
            )
        )

        assert result["success"] is True
        assert result["errors"] == []


def test_companion_user_visible_response_does_not_require_task_pack_shape():
    result = validate_companion_agent_output(
        _companion_output(
            "InterventionAgent",
            request_type="event_append",
            payload=_event_payload(),
            user_visible_response="No table today. Write one gentle sentence.",
        )
    )

    assert result["success"] is True
