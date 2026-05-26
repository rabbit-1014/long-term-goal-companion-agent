import pytest

from backend.agents.companion_agents import FakeCompanionAgent, FakeOrchestratorAgent
from backend.mutation.mutation_node import run_mutation_node
from backend.storage import repositories
from backend.storage.init_db import init_db
from backend.validators.output_validator import validate_companion_agent_output
from backend.workflow.companion_controller import (
    SAFE_USER_VISIBLE_RESPONSE,
    CompanionWorkflowController,
)


NOW_1 = "2026-05-26T00:00:00+00:00"


@pytest.fixture()
def db_path(tmp_path):
    path = tmp_path / "workflow_controller_test.db"
    init_db(path)
    return path


class SpyValidator:
    def __init__(self):
        self.calls = []

    def __call__(self, agent_output):
        self.calls.append(agent_output)
        return validate_companion_agent_output(agent_output)


class SpyMutation:
    def __init__(self, db_path, before_call=None, result=None):
        self.db_path = db_path
        self.before_call = before_call
        self.result = result
        self.calls = []

    def __call__(self, update_requests, db_path=None, data_dir=None):
        self.calls.append(
            {"update_requests": update_requests, "db_path": db_path, "data_dir": data_dir}
        )
        if self.before_call is not None:
            self.before_call()
        if self.result is not None:
            return self.result
        return run_mutation_node(update_requests, db_path=db_path, data_dir=data_dir)


def _noop_agent(agent_name):
    return FakeCompanionAgent(agent_name)


def _controller(
    orchestrator,
    clarification=None,
    intervention=None,
    memory=None,
    validate_fn=None,
    mutation_fn=None,
    commit_mode="commit",
):
    return CompanionWorkflowController(
        orchestrator_agent=orchestrator,
        clarification_agent=clarification or _noop_agent("ClarificationAgent"),
        intervention_agent=intervention or _noop_agent("InterventionAgent"),
        memory_agent=memory or _noop_agent("MemoryAgent"),
        validate_fn=validate_fn,
        mutation_fn=mutation_fn,
        commit_mode=commit_mode,
    )


def _event_output(user_id="user_001", event_id="event_001"):
    return {
        "agent_name": "InterventionAgent",
        "output_type": "fake_intervention",
        "user_visible_response": "Write one low-pressure sentence.",
        "update_requests": [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": event_id,
                    "user_id": user_id,
                    "event_type": "intervention",
                    "content": "Write one low-pressure sentence.",
                    "source_agent": "InterventionAgent",
                    "created_at": NOW_1,
                },
            }
        ],
    }


def _clarification_output(user_id="user_001"):
    return {
        "agent_name": "ClarificationAgent",
        "output_type": "fake_clarification",
        "user_visible_response": "我先把目标收束成当前版本。",
        "update_requests": [
            {
                "request_type": "goal_update",
                "payload": {
                    "user_id": user_id,
                    "current_goal_snapshot": {"target": "write weekly"},
                    "evidence": {"message": "I want to write more"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_1,
                },
            },
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_goal_updated",
                    "user_id": user_id,
                    "event_type": "goal_updated",
                    "content": "Current goal snapshot was updated.",
                    "source_agent": "ClarificationAgent",
                    "created_at": NOW_1,
                },
            },
        ],
    }


def _memory_output(user_id="user_001", memory_id="memory_001"):
    return {
        "agent_name": "MemoryAgent",
        "output_type": "fake_memory",
        "update_requests": [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": memory_id,
                    "user_id": user_id,
                    "memory_type": "interaction_preference",
                    "content": "User prefers short writing practice.",
                    "evidence": {"event_id": "event_001"},
                    "source": "MemoryAgent",
                    "status": "active",
                    "created_at": NOW_1,
                    "updated_at": NOW_1,
                },
            }
        ],
    }


def test_clarify_path_finalizes_and_commits_goal_and_event(db_path):
    controller = _controller(
        FakeOrchestratorAgent(["clarify", "finalize"]),
        clarification=FakeCompanionAgent(
            "ClarificationAgent",
            [_clarification_output()],
        ),
    )

    result = controller.run_turn("user_001", "I want to write more.", db_path=db_path)

    assert result.success is True
    assert result.internal_status == "finalized"
    assert result.committed_updates == ["goal_updated", "event_appended"]
    assert repositories.get_active_goal("user_001", db_path=db_path)[
        "current_goal_snapshot"
    ] == {"target": "write weekly"}
    assert repositories.get_event_record("event_goal_updated", db_path=db_path) is not None


def test_intervene_path_finalizes_and_commits_event(db_path):
    controller = _controller(
        FakeOrchestratorAgent(["intervene", "finalize"]),
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is True
    assert result.user_visible_response == "Write one low-pressure sentence."
    assert result.committed_updates == ["event_appended"]
    event = repositories.get_event_record("event_001", db_path=db_path)
    assert event["source_agent"] == "InterventionAgent"


def test_memory_update_path_finalizes_and_commits_memory(db_path):
    controller = _controller(
        FakeOrchestratorAgent(["memory_update", "finalize"]),
        memory=FakeCompanionAgent("MemoryAgent", [_memory_output()]),
    )

    result = controller.run_turn("user_001", "I like short practice.", db_path=db_path)

    assert result.success is True
    assert result.committed_updates == ["memory_upserted"]
    memory = repositories.get_memory("memory_001", db_path=db_path)
    assert memory["status"] == "active"
    assert memory["source"] == "MemoryAgent"


def test_child_output_does_not_write_before_finalize(db_path):
    def assert_database_empty_before_mutation():
        assert repositories.get_recent_event_records("user_001", db_path=db_path) == []

    mutation_spy = SpyMutation(db_path, before_call=assert_database_empty_before_mutation)
    controller = _controller(
        FakeOrchestratorAgent(["intervene", "finalize"]),
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is True
    assert len(mutation_spy.calls) == 1
    assert repositories.get_event_record("event_001", db_path=db_path) is not None


def test_dry_run_finalizes_without_mutation_or_database_write(db_path):
    mutation_spy = SpyMutation(db_path)
    controller = _controller(
        FakeOrchestratorAgent(["intervene", "finalize"]),
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
        mutation_fn=mutation_spy,
        commit_mode="dry_run",
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is True
    assert result.internal_status == "dry_run_finalized"
    assert result.final_action == "finalize"
    assert result.user_visible_response == "Write one low-pressure sentence."
    assert result.committed_updates == []
    assert result.mutation_result["dry_run"] is True
    assert result.mutation_result["candidate_update_types"] == ["event_append"]
    assert mutation_spy.calls == []
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_pending_agent_outputs_are_visible_before_next_orchestrator_decision(db_path):
    class InspectingOrchestrator:
        def __init__(self):
            self.calls = 0
            self.seen_pending_lengths = []

        def decide(self, state):
            self.calls += 1
            pending_outputs = state.agent_outputs.get("pending_agent_outputs", [])
            self.seen_pending_lengths.append(len(pending_outputs))
            if self.calls == 1:
                return "intervene"
            return "finalize"

    orchestrator = InspectingOrchestrator()
    controller = _controller(
        orchestrator,
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
        commit_mode="dry_run",
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.internal_status == "dry_run_finalized"
    assert orchestrator.seen_pending_lengths == [0, 1]


def test_invalid_commit_mode_is_rejected():
    with pytest.raises(ValueError):
        _controller(FakeOrchestratorAgent(["finalize"]), commit_mode="unknown")


@pytest.mark.parametrize(
    "bad_output",
    [
        {
            "agent_name": "InterventionAgent",
            "output_type": "fake_intervention",
            "user_visible_response": "This should not commit.",
            "update_requests": [
                {
                    "request_type": "goal_update",
                    "payload": {
                        "user_id": "user_001",
                        "current_goal_snapshot": {"target": "bad write"},
                        "evidence": {"message": "bad"},
                        "source": "InterventionAgent",
                    },
                }
            ],
        },
        {
            "agent_name": "MemoryAgent",
            "output_type": "fake_memory",
            "update_requests": [
                {
                    "request_type": "event_append",
                    "payload": {
                        "event_id": "event_forbidden",
                        "user_id": "user_001",
                        "event_type": "memory_log",
                        "content": "MemoryAgent must not write events.",
                    },
                }
            ],
        },
    ],
)
def test_finalize_validation_failure_does_not_call_mutation_or_write_db(
    db_path,
    bad_output,
):
    mutation_spy = SpyMutation(db_path)
    agent_name = bad_output["agent_name"]
    next_action = "intervene" if agent_name == "InterventionAgent" else "memory_update"
    controller = _controller(
        FakeOrchestratorAgent([next_action, "finalize"]),
        intervention=FakeCompanionAgent("InterventionAgent", [bad_output]),
        memory=FakeCompanionAgent("MemoryAgent", [bad_output]),
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Try a forbidden output.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "validation_failed"
    assert result.user_visible_response == SAFE_USER_VISIBLE_RESPONSE
    assert "cannot emit" not in result.user_visible_response
    assert mutation_spy.calls == []
    assert repositories.get_active_goal("user_001", db_path=db_path) is None
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_orchestrator_update_requests_are_blocked_by_light_check(db_path):
    validator_spy = SpyValidator()
    mutation_spy = SpyMutation(db_path)
    controller = _controller(
        FakeOrchestratorAgent(
            [
                {
                    "agent_name": "OrchestratorAgent",
                    "next_action": "intervene",
                    "update_requests": [],
                }
            ]
        ),
        validate_fn=validator_spy,
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Route this.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "safe_fallback"
    assert validator_spy.calls == []
    assert mutation_spy.calls == []
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_safe_fallback_discards_pending_outputs_without_validator_or_mutation(db_path):
    validator_spy = SpyValidator()
    mutation_spy = SpyMutation(db_path)
    controller = _controller(
        FakeOrchestratorAgent(["intervene", "safe_fallback"]),
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
        validate_fn=validator_spy,
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "safe_fallback"
    assert validator_spy.calls == []
    assert mutation_spy.calls == []
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_hard_fallback_catches_agent_exception_without_writing(db_path):
    controller = _controller(
        FakeOrchestratorAgent(["intervene"]),
        intervention=FakeCompanionAgent(
            "InterventionAgent",
            exception=RuntimeError("raw agent failure"),
        ),
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "hard_fallback"
    assert result.user_visible_response == SAFE_USER_VISIBLE_RESPONSE
    assert "raw agent failure" not in result.user_visible_response
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_step_budget_stops_loop_and_discards_pending_outputs(db_path):
    validator_spy = SpyValidator()
    mutation_spy = SpyMutation(db_path)
    orchestrator = FakeOrchestratorAgent(["intervene"] * 10)
    controller = _controller(
        orchestrator,
        intervention=FakeCompanionAgent(
            "InterventionAgent",
            [_event_output(event_id=f"event_{index}") for index in range(10)],
        ),
        validate_fn=validator_spy,
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Keep looping.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "step_budget_exceeded"
    assert result.step_count == 4
    assert orchestrator.calls == 4
    assert validator_spy.calls == []
    assert mutation_spy.calls == []
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_mutation_failure_returns_safe_response_without_raw_error(db_path):
    mutation_spy = SpyMutation(
        db_path,
        result={
            "success": False,
            "committed_updates": [],
            "skipped_updates": [],
            "error_message": "raw sqlite failure",
        },
    )
    controller = _controller(
        FakeOrchestratorAgent(["intervene", "finalize"]),
        intervention=FakeCompanionAgent("InterventionAgent", [_event_output()]),
        mutation_fn=mutation_spy,
    )

    result = controller.run_turn("user_001", "Help me start.", db_path=db_path)

    assert result.success is False
    assert result.internal_status == "mutation_failed"
    assert result.user_visible_response == SAFE_USER_VISIBLE_RESPONSE
    assert "raw sqlite failure" not in result.user_visible_response
    assert len(mutation_spy.calls) == 1
