import pytest

from backend.mutation.mutation_node import run_mutation_node
from backend.storage import repositories
from backend.storage.db import get_db_connection
from backend.storage.init_db import init_db
from backend.validators.output_validator import validate_companion_agent_output


NOW_1 = "2026-05-25T00:00:00+00:00"
NOW_2 = "2026-05-25T01:00:00+00:00"


@pytest.fixture()
def companion_db(tmp_path):
    db_path = tmp_path / "companion_contract_pipeline.db"
    data_dir = tmp_path / "data"
    init_db(db_path)
    return db_path, data_dir


def _companion_output(agent_name: str, update_requests: list[dict] | None = None) -> dict:
    return {
        "agent_name": agent_name,
        "output_type": "contract_pipeline_test",
        "user_visible_response": "A small step is enough today.",
        "update_requests": update_requests or [],
    }


def _validate_success(agent_output: dict) -> list[dict]:
    result = validate_companion_agent_output(agent_output)
    assert result["success"] is True, result
    assert result["errors"] == []
    return agent_output["update_requests"]


def _validate_failure(agent_output: dict) -> dict:
    result = validate_companion_agent_output(agent_output)
    assert result["success"] is False
    assert result["errors"]
    return result


def _goal_count(db_path) -> int:
    connection = get_db_connection(db_path)
    try:
        row = connection.execute("SELECT COUNT(*) AS count FROM goals").fetchone()
        return row["count"]
    finally:
        connection.close()


def test_intervention_agent_event_append_pipeline_writes_event_record(companion_db):
    db_path, data_dir = companion_db
    agent_output = _companion_output(
        "InterventionAgent",
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_pipeline_001",
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "content": "Write one low-pressure sentence today.",
                    "payload": {"interaction_type": "low_pressure_step"},
                    "source": "contract_pipeline_test",
                    "source_agent": "InterventionAgent",
                    "created_at": NOW_1,
                },
            }
        ],
    )

    update_requests = _validate_success(agent_output)
    mutation_result = run_mutation_node(
        update_requests,
        db_path=db_path,
        data_dir=data_dir,
    )

    event = repositories.get_event_record("event_pipeline_001", db_path=db_path)
    assert mutation_result["success"] is True
    assert mutation_result["committed_updates"] == ["event_appended"]
    assert mutation_result["skipped_updates"] == []
    assert event["user_id"] == "user_001"
    assert event["event_type"] == "intervention"
    assert event["content"] == "Write one low-pressure sentence today."
    assert event["payload"] == {"interaction_type": "low_pressure_step"}
    assert event["source_agent"] == "InterventionAgent"


def test_memory_agent_memory_upsert_pipeline_writes_memory(companion_db):
    db_path, data_dir = companion_db
    agent_output = _companion_output(
        "MemoryAgent",
        [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_pipeline_001",
                    "user_id": "user_001",
                    "goal_id": "goal_001",
                    "memory_type": "interaction_preference",
                    "content": "User prefers short writing practice.",
                    "evidence": {
                        "event_id": "event_pipeline_001",
                        "quote": "one sentence is enough",
                    },
                    "source": "MemoryAgent",
                    "condition_text": "writing practice suggestions",
                    "confidence": 0.82,
                    "status": "active",
                    "created_at": NOW_1,
                    "updated_at": NOW_1,
                },
            }
        ],
    )

    update_requests = _validate_success(agent_output)
    mutation_result = run_mutation_node(
        update_requests,
        db_path=db_path,
        data_dir=data_dir,
    )

    memory = repositories.get_memory("memory_pipeline_001", db_path=db_path)
    assert mutation_result["success"] is True
    assert mutation_result["committed_updates"] == ["memory_upserted"]
    assert mutation_result["skipped_updates"] == []
    assert memory["memory_type"] == "interaction_preference"
    assert memory["content"] == "User prefers short writing practice."
    assert memory["evidence"] == {
        "event_id": "event_pipeline_001",
        "quote": "one sentence is enough",
    }
    assert memory["source"] == "MemoryAgent"
    assert memory["status"] == "active"
    assert memory["confidence"] == 0.82
    assert memory["condition_text"] == "writing practice suggestions"


def test_clarification_agent_goal_update_pipeline_replaces_current_goal_snapshot(companion_db):
    db_path, data_dir = companion_db
    first_output = _companion_output(
        "ClarificationAgent",
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "user_id": "user_001",
                    "current_goal_snapshot": {
                        "target": "write one essay per week",
                        "time_budget_minutes": 30,
                    },
                    "evidence": {"message_id": "msg_001"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_1,
                },
            }
        ],
    )

    first_result = run_mutation_node(
        _validate_success(first_output),
        db_path=db_path,
        data_dir=data_dir,
    )
    first_goal = repositories.get_active_goal("user_001", db_path=db_path)
    before_count = _goal_count(db_path)

    second_output = _companion_output(
        "ClarificationAgent",
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "goal_id": first_goal["goal_id"],
                    "user_id": "user_001",
                    "current_goal_snapshot": {
                        "target": "write two focused paragraphs per week",
                        "time_budget_minutes": 20,
                    },
                    "evidence": {"message_id": "msg_002"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_2,
                },
            }
        ],
    )

    second_result = run_mutation_node(
        _validate_success(second_output),
        db_path=db_path,
        data_dir=data_dir,
    )
    updated_goal = repositories.get_active_goal("user_001", db_path=db_path)

    assert first_result["success"] is True
    assert second_result["success"] is True
    assert first_result["committed_updates"] == ["goal_updated"]
    assert second_result["committed_updates"] == ["goal_updated"]
    assert _goal_count(db_path) == before_count == 1
    assert updated_goal["goal_id"] == first_goal["goal_id"]
    assert updated_goal["current_goal_snapshot"] == {
        "target": "write two focused paragraphs per week",
        "time_budget_minutes": 20,
    }
    assert updated_goal["evidence"] == {"message_id": "msg_002"}
    assert updated_goal["source"] == "ClarificationAgent"
    assert updated_goal["updated_at"] == NOW_2


def test_goal_change_history_is_only_written_by_explicit_event_append(companion_db):
    db_path, data_dir = companion_db
    agent_output = _companion_output(
        "ClarificationAgent",
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target": "write weekly"},
                    "evidence": {"message_id": "msg_001"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_1,
                },
            },
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_goal_change_001",
                    "user_id": "user_001",
                    "event_type": "goal_updated",
                    "content": "Current goal snapshot was updated.",
                    "payload": {
                        "old_goal_snapshot": None,
                        "new_goal_snapshot": {"target": "write weekly"},
                    },
                    "source": "contract_pipeline_test",
                    "source_agent": "ClarificationAgent",
                    "created_at": NOW_1,
                },
            },
        ],
    )

    mutation_result = run_mutation_node(
        _validate_success(agent_output),
        db_path=db_path,
        data_dir=data_dir,
    )

    events = repositories.get_recent_event_records(
        "user_001",
        limit=5,
        db_path=db_path,
    )
    assert mutation_result["success"] is True
    assert mutation_result["committed_updates"] == ["goal_updated", "event_appended"]
    assert [event["event_id"] for event in events] == ["event_goal_change_001"]


def test_non_memory_agent_memory_upsert_fails_before_mutation(companion_db):
    db_path, _data_dir = companion_db
    agent_output = _companion_output(
        "InterventionAgent",
        [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_forbidden_001",
                    "user_id": "user_001",
                    "memory_type": "interaction_preference",
                    "content": "This must not be written.",
                    "evidence": {"event_id": "event_001"},
                    "source": "InterventionAgent",
                },
            }
        ],
    )

    result = _validate_failure(agent_output)

    assert "InterventionAgent cannot emit request_type memory_upsert" in result["message"]
    assert repositories.get_memories("user_001", db_path=db_path) == []


@pytest.mark.parametrize(
    ("agent_output", "expected_message"),
    [
        (
            _companion_output(
                "InterventionAgent",
                [
                    {
                        "request_type": "event_append",
                        "payload": {
                            "event_id": "event_bad_summary",
                            "user_id": "user_001",
                            "event_type": "intervention",
                            "summary": "This must not replace content.",
                        },
                    }
                ],
            ),
            "summary",
        ),
        (
            _companion_output(
                "InterventionAgent",
                [
                    {
                        "request_type": "event_append",
                        "payload": {
                            "event_id": "event_bad_metadata",
                            "user_id": "user_001",
                            "event_type": "intervention",
                            "content": "This has fixed content.",
                            "metadata": {"interaction_type": "low_pressure_step"},
                        },
                    }
                ],
            ),
            "metadata",
        ),
        (
            _companion_output(
                "MemoryAgent",
                [
                    {
                        "request_type": "memory_upsert",
                        "payload": {
                            "memory_id": "memory_bad_conditions",
                            "user_id": "user_001",
                            "memory_type": "interaction_preference",
                            "content": "This must not be written.",
                            "evidence": {"event_id": "event_001"},
                            "source": "MemoryAgent",
                            "conditions": {"surface": "user_visible_response"},
                        },
                    }
                ],
            ),
            "conditions",
        ),
    ],
)
def test_payload_field_alias_errors_fail_before_mutation(
    companion_db,
    agent_output,
    expected_message,
):
    db_path, _data_dir = companion_db

    result = _validate_failure(agent_output)

    assert expected_message in result["message"]
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []
    assert repositories.get_memories("user_001", db_path=db_path) == []


def test_empty_update_requests_validate_and_mutation_is_noop(companion_db):
    db_path, data_dir = companion_db
    agent_output = _companion_output("MemoryAgent", [])

    update_requests = _validate_success(agent_output)
    mutation_result = run_mutation_node(
        update_requests,
        db_path=db_path,
        data_dir=data_dir,
    )

    assert mutation_result["success"] is True
    assert mutation_result["committed_updates"] == []
    assert mutation_result["skipped_updates"] == []
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []
    assert repositories.get_memories("user_001", db_path=db_path) == []


def test_many_update_requests_validate_and_write_all_events(companion_db):
    db_path, data_dir = companion_db
    agent_output = _companion_output(
        "InterventionAgent",
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_many_001",
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "content": "First small step.",
                    "created_at": NOW_1,
                },
            },
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_many_002",
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "content": "Second small step.",
                    "created_at": NOW_2,
                },
            },
        ],
    )

    update_requests = _validate_success(agent_output)
    mutation_result = run_mutation_node(
        update_requests,
        db_path=db_path,
        data_dir=data_dir,
    )

    recent_events = repositories.get_recent_event_records(
        "user_001",
        limit=2,
        db_path=db_path,
    )
    assert mutation_result["success"] is True
    assert mutation_result["committed_updates"] == [
        "event_appended",
        "event_appended",
    ]
    assert [event["event_id"] for event in recent_events] == [
        "event_many_002",
        "event_many_001",
    ]
