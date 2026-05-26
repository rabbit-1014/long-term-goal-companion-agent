from typing import Any

from backend.mutation.mutation_node import run_mutation_node
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db
from backend.validators.output_validator import validate_companion_agent_output


USER_ID = "user_tmpdb_commit_deep_eval"


def _agent_output(agent_name: str, output_type: str, update_request: dict[str, Any]):
    return {
        "agent_name": agent_name,
        "output_type": output_type,
        "user_visible_response": "ok" if agent_name == "InterventionAgent" else "",
        "update_requests": [update_request],
        "task_status": "done",
    }


def _event_append_request() -> dict[str, Any]:
    return {
        "request_type": "event_append",
        "payload": {
            "event_id": "event_tmpdb_deep_eval",
            "user_id": USER_ID,
            "event_type": "intervention",
            "content": "User requested a low-pressure project start action.",
            "payload": {"scenario": "tmpdb_event_append"},
            "source": "InterventionAgent",
            "source_agent": "InterventionAgent",
            "created_at": "2026-05-26T00:00:00+00:00",
        },
    }


def _goal_update_request() -> dict[str, Any]:
    return {
        "request_type": "goal_update",
        "payload": {
            "goal_id": "goal_tmpdb_deep_eval",
            "user_id": USER_ID,
            "current_goal_snapshot": {
                "primary_goal": "prepare for large model application development internship interviews",
                "time_horizon": "next two weeks",
                "status": "active",
            },
            "evidence": {"user_input": "clear goal change"},
            "source": "ClarificationAgent",
            "updated_at": "2026-05-26T00:00:00+00:00",
        },
    }


def _memory_upsert_request() -> dict[str, Any]:
    return {
        "request_type": "memory_upsert",
        "payload": {
            "memory_id": "memory_tmpdb_deep_eval",
            "user_id": USER_ID,
            "memory_type": "interaction_preference",
            "content": "User prefers English technical terms to include Chinese explanations when discussing projects.",
            "evidence": {"user_input": "explicit long-term interaction preference"},
            "source": "MemoryAgent",
            "condition_text": "When discussing projects and English technical terms.",
            "confidence": 0.86,
            "status": "candidate",
            "created_at": "2026-05-26T00:00:00+00:00",
            "updated_at": "2026-05-26T00:00:00+00:00",
        },
    }


def test_fake_legal_event_append_validates_commits_and_reads_back_tmpdb(tmp_path):
    db_path = tmp_path / "event_append_tmpdb.db"
    init_db(db_path)
    update_request = _event_append_request()

    validation = validate_companion_agent_output(
        _agent_output("InterventionAgent", "intervention", update_request)
    )
    mutation = run_mutation_node([update_request], db_path=db_path)
    event = repositories.get_event_record(
        "event_tmpdb_deep_eval", db_path=db_path
    )

    assert validation["success"] is True
    assert mutation["success"] is True
    assert mutation["committed_updates"] == ["event_appended"]
    assert event["content"] == update_request["payload"]["content"]
    assert event["source_agent"] == "InterventionAgent"
    assert DEFAULT_DB_PATH.exists() is False


def test_fake_legal_goal_update_validates_commits_and_reads_back_tmpdb(tmp_path):
    db_path = tmp_path / "goal_update_tmpdb.db"
    init_db(db_path)
    update_request = _goal_update_request()

    validation = validate_companion_agent_output(
        _agent_output("ClarificationAgent", "clarification", update_request)
    )
    mutation = run_mutation_node([update_request], db_path=db_path)
    goal = repositories.get_active_goal(USER_ID, db_path=db_path)

    assert validation["success"] is True
    assert mutation["success"] is True
    assert mutation["committed_updates"] == ["goal_updated"]
    assert goal["goal_id"] == "goal_tmpdb_deep_eval"
    assert goal["current_goal_snapshot"] == update_request["payload"][
        "current_goal_snapshot"
    ]
    assert DEFAULT_DB_PATH.exists() is False


def test_fake_legal_memory_upsert_validates_commits_and_reads_back_candidate_tmpdb(tmp_path):
    db_path = tmp_path / "memory_upsert_tmpdb.db"
    init_db(db_path)
    update_request = _memory_upsert_request()

    validation = validate_companion_agent_output(
        _agent_output("MemoryAgent", "memory_update", update_request)
    )
    mutation = run_mutation_node([update_request], db_path=db_path)
    memory_by_id = repositories.get_memory(
        "memory_tmpdb_deep_eval", db_path=db_path
    )
    candidate_memories = repositories.get_candidate_memories(
        USER_ID, db_path=db_path
    )

    assert validation["success"] is True
    assert mutation["success"] is True
    assert mutation["committed_updates"] == ["memory_upserted"]
    assert memory_by_id["status"] == "candidate"
    assert memory_by_id["confidence"] == 0.86
    assert memory_by_id["condition_text"] == update_request["payload"][
        "condition_text"
    ]
    assert [memory["memory_id"] for memory in candidate_memories] == [
        "memory_tmpdb_deep_eval"
    ]
    assert DEFAULT_DB_PATH.exists() is False


def test_wrong_wrapper_and_overreach_are_rejected_before_tmpdb_commit(tmp_path):
    db_path = tmp_path / "negative_tmpdb.db"
    init_db(db_path)

    wrong_wrapper = {
        "agent_name": "InterventionAgent",
        "output_type": "intervention",
        "user_visible_response": "ok",
        "update_requests": [
            {
                "event_append": {
                    "payload": _event_append_request()["payload"],
                }
            }
        ],
    }
    overreach = _agent_output(
        "InterventionAgent",
        "intervention",
        _goal_update_request(),
    )

    wrong_wrapper_validation = validate_companion_agent_output(wrong_wrapper)
    overreach_validation = validate_companion_agent_output(overreach)

    assert wrong_wrapper_validation["success"] is False
    assert overreach_validation["success"] is False
    assert "InterventionAgent cannot emit request_type goal_update" in (
        "; ".join(overreach_validation["errors"])
    )
    assert repositories.get_recent_event_records(USER_ID, db_path=db_path) == []
    assert repositories.get_active_goal(USER_ID, db_path=db_path) is None
    assert repositories.get_candidate_memories(USER_ID, db_path=db_path) == []
    assert DEFAULT_DB_PATH.exists() is False
