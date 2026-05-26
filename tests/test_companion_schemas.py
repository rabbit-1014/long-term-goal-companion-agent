import pytest
from pydantic import ValidationError

from backend.schemas.common_schema import ApiError
from backend.schemas.companion_schema import (
    COMPANION_TASK_STATUSES,
    CompanionAgentOutput,
    CompanionInteractRequest,
    CompanionInteractResponse,
    CompanionState,
    CompanionUpdateRequest,
    CompanionUserInput,
    EventAppendPayload,
    GoalUpdatePayload,
    LoadedContext,
    MemoryUpsertPayload,
    OrchestrationState,
)


def test_companion_interact_request_and_response_can_be_created():
    request = CompanionInteractRequest(
        user_id="user_001",
        message="I want to keep going today.",
    )
    response = CompanionInteractResponse(
        success=True,
        user_visible_response="Let's keep it gentle today.",
        final_action="completed",
        interaction_type="low_pressure_step",
        mutation_result={"success": True},
    )

    assert request.user_id == "user_001"
    assert response.user_visible_response == "Let's keep it gentle today."
    assert response.error is None


def test_companion_response_can_carry_api_error():
    response = CompanionInteractResponse(
        success=False,
        user_visible_response="",
        final_action="failed",
        interaction_type="safe_fallback",
        error=ApiError(error_code="failed", message="Validation failed."),
    )

    assert response.error is not None
    assert response.error.error_code == "failed"


def test_companion_state_minimum_can_be_created():
    state = CompanionState(
        user_input=CompanionUserInput(
            user_id="user_001",
            message="Today feels hard.",
        )
    )

    assert state.user_input.user_id == "user_001"
    assert state.loaded_context.active_goal is None
    assert state.orchestration_state.max_step_budget == 4
    assert state.pending_update_requests == []


def test_loaded_context_has_explicit_context_fields():
    context = LoadedContext(
        active_goal={"goal_id": "goal_001"},
        relevant_memories=[{"memory_id": "memory_001"}],
        recent_events=[{"event_id": "event_001"}],
    )

    assert context.active_goal == {"goal_id": "goal_001"}
    assert context.relevant_memories == [{"memory_id": "memory_001"}]
    assert context.recent_events == [{"event_id": "event_001"}]


def test_list_and_dict_defaults_are_independent():
    first = CompanionState(
        user_input=CompanionUserInput(user_id="user_001", message="first")
    )
    second = CompanionState(
        user_input=CompanionUserInput(user_id="user_002", message="second")
    )

    first.loaded_context.relevant_memories.append({"memory_id": "memory_001"})
    first.orchestration_state.route_history.append({"next_action": "intervene"})
    first.agent_outputs["intervention"] = {"task_status": "done"}
    first.pending_update_requests.append(
        CompanionUpdateRequest(
            request_type="event_append",
            payload={
                "user_id": "user_001",
                "event_type": "user_input",
                "content": "first",
            },
        )
    )

    assert second.loaded_context.relevant_memories == []
    assert second.orchestration_state.route_history == []
    assert second.agent_outputs == {}
    assert second.pending_update_requests == []


def test_orchestration_state_defaults_and_budget_override():
    default_state = OrchestrationState()
    custom_state = OrchestrationState(max_step_budget=5)

    assert default_state.max_step_budget == 4
    assert custom_state.max_step_budget == 5
    assert default_state.task_status == "pending"
    assert "pending" in COMPANION_TASK_STATUSES
    assert {
        "pending",
        "need_user_input",
        "need_more_work",
        "ready_to_finalize",
        "done",
        "failed",
    }.issubset(COMPANION_TASK_STATUSES)


def test_next_action_accepts_only_allowed_values():
    state = OrchestrationState(next_action="intervene")

    assert state.next_action == "intervene"
    with pytest.raises(ValidationError):
        OrchestrationState(next_action="generate_task_pack")


def test_companion_agent_output_allows_zero_and_many_update_requests():
    no_updates = CompanionAgentOutput(
        agent_name="InterventionAgent",
        output_type="intervention",
        user_visible_response="A small step is enough today.",
    )
    many_updates = CompanionAgentOutput(
        agent_name="MemoryAgent",
        output_type="memory_update",
        update_requests=[
            CompanionUpdateRequest(
                request_type="event_append",
                payload={
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "content": "Try one sentence today.",
                },
            ),
            CompanionUpdateRequest(
                request_type="memory_upsert",
                payload={
                    "user_id": "user_001",
                    "memory_type": "interaction_preference",
                    "content": "User prefers short writing practice.",
                    "evidence": {"event_id": "event_001"},
                    "source": "memory_agent",
                },
            ),
        ],
    )

    assert no_updates.update_requests == []
    assert [item.request_type for item in many_updates.update_requests] == [
        "event_append",
        "memory_upsert",
    ]


def test_companion_agent_output_rejects_state_patch():
    with pytest.raises(ValidationError):
        CompanionAgentOutput(
            agent_name="MemoryAgent",
            output_type="memory_update",
            state_patch={"memory_output": {"task_status": "done"}},
        )


def test_companion_update_request_accepts_only_current_request_types():
    assert (
        CompanionUpdateRequest(
            request_type="event_append",
            payload={
                "user_id": "user_001",
                "event_type": "user_message",
                "content": "Keep going.",
            },
        ).request_type
        == "event_append"
    )
    assert (
        CompanionUpdateRequest(
            request_type="memory_upsert",
            payload={
                "user_id": "user_001",
                "memory_type": "interaction_preference",
                "content": "User prefers short writing practice.",
                "evidence": {"event_id": "event_001"},
                "source": "memory_agent",
            },
        ).request_type
        == "memory_upsert"
    )
    assert (
        CompanionUpdateRequest(
            request_type="goal_update",
            payload={
                "user_id": "user_001",
                "current_goal_snapshot": {"target": "write weekly"},
                "evidence": {"message": "I want to write more"},
                "source": "ClarificationAgent",
            },
        ).request_type
        == "goal_update"
    )

    for request_type in ["task_pack_status_update", "goal_create", "goal_draft_update"]:
        with pytest.raises(ValidationError):
            CompanionUpdateRequest(request_type=request_type, payload={})


def test_companion_update_request_parses_event_append_payload():
    update_request = CompanionUpdateRequest(
        request_type="event_append",
        payload={
            "event_id": "event_001",
            "user_id": "user_001",
            "event_type": "intervention",
            "content": "Try one sentence today.",
            "payload": {"interaction_type": "writing_practice"},
            "source_agent": "InterventionAgent",
        },
    )

    assert isinstance(update_request.payload, EventAppendPayload)
    assert update_request.payload.content == "Try one sentence today."
    assert update_request.payload.payload == {"interaction_type": "writing_practice"}


def test_event_append_payload_rejects_summary_and_metadata_aliases():
    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="event_append",
            payload={
                "user_id": "user_001",
                "event_type": "intervention",
                "summary": "This must not replace content.",
            },
        )

    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="event_append",
            payload={
                "user_id": "user_001",
                "event_type": "intervention",
                "content": "This has fixed content.",
                "metadata": {"interaction_type": "low_pressure_step"},
            },
        )


def test_companion_update_request_parses_memory_upsert_payload():
    update_request = CompanionUpdateRequest(
        request_type="memory_upsert",
        payload={
            "memory_id": "memory_001",
            "user_id": "user_001",
            "goal_id": "goal_001",
            "memory_type": "interaction_preference",
            "content": "User prefers short writing practice.",
            "evidence": {"event_id": "event_001"},
            "source": "memory_agent",
            "condition_text": "When planning English practice",
            "confidence": 0.8,
            "status": "active",
        },
    )

    assert isinstance(update_request.payload, MemoryUpsertPayload)
    assert update_request.payload.condition_text == "When planning English practice"
    assert update_request.payload.status == "active"


def test_memory_upsert_payload_rejects_conditions_alias():
    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="memory_upsert",
            payload={
                "user_id": "user_001",
                "memory_type": "interaction_preference",
                "content": "User prefers non-table responses.",
                "evidence": {"event_id": "event_001"},
                "source": "memory_agent",
                "conditions": {"surface": "user_visible_response"},
            },
        )


def test_companion_update_request_parses_goal_update_payload():
    update_request = CompanionUpdateRequest(
        request_type="goal_update",
        payload={
            "goal_id": "goal_001",
            "user_id": "user_001",
            "current_goal_snapshot": {
                "target": "write one essay per week",
                "time_budget_minutes": 20,
            },
            "evidence": [{"message_id": "msg_001"}],
            "source": "ClarificationAgent",
            "updated_at": "2026-05-25T00:00:00+00:00",
        },
    )

    assert isinstance(update_request.payload, GoalUpdatePayload)
    assert update_request.payload.goal_id == "goal_001"
    assert update_request.payload.current_goal_snapshot == {
        "target": "write one essay per week",
        "time_budget_minutes": 20,
    }
    assert update_request.payload.evidence == [{"message_id": "msg_001"}]
    assert update_request.payload.source == "ClarificationAgent"


def test_goal_update_payload_requires_current_snapshot_fields():
    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="goal_update",
            payload={"goal_id": "goal_001", "user_id": "user_001"},
        )


def test_goal_update_payload_rejects_old_update_fields_and_status():
    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="goal_update",
            payload={
                "goal_id": "goal_001",
                "user_id": "user_001",
                "update_fields": {"daily_time_budget": 20},
                "status": "active",
            },
        )


def test_user_visible_response_is_plain_string_not_task_pack():
    output = CompanionAgentOutput(
        agent_name="InterventionAgent",
        output_type="intervention",
        user_visible_response="Try one sentence today, no table needed.",
    )

    assert output.user_visible_response == "Try one sentence today, no table needed."
    assert not hasattr(output, "new_items")
    assert not hasattr(output, "practice_items")
    assert not hasattr(output, "feedback_options")
    assert not hasattr(output, "task_pack_id")


def test_companion_agent_output_rejects_direct_database_write_field():
    with pytest.raises(ValidationError):
        CompanionAgentOutput(
            agent_name="InterventionAgent",
            output_type="intervention",
            direct_database_write=False,
        )


def test_companion_update_request_rejects_unknown_fields():
    with pytest.raises(ValidationError):
        CompanionUpdateRequest(
            request_type="event_append",
            payload={},
            unexpected_field=True,
        )
