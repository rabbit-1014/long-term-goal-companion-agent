from backend.mutation.mutation_node import run_mutation_node
from backend.storage.init_db import init_db
from backend.storage import repositories


NOW_1 = "2026-05-22T00:00:00+00:00"
NOW_2 = "2026-05-22T01:00:00+00:00"


def test_goal_update_first_write_creates_current_goal_snapshot(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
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
        db_path=db_path,
        data_dir=data_dir,
    )

    goal = repositories.get_active_goal("user_001", db_path=db_path)
    assert result["success"] is True
    assert result["committed_updates"] == ["goal_updated"]
    assert result["skipped_updates"] == []
    assert goal["goal_id"].startswith("goal_")
    assert goal["current_goal_snapshot"] == {
        "target": "write one essay per week",
        "time_budget_minutes": 30,
    }
    assert goal["evidence"] == {"message_id": "msg_001"}
    assert goal["source"] == "ClarificationAgent"


def test_goal_update_replaces_existing_current_goal_snapshot(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)
    goal_id = repositories.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target": "write one essay per week"},
        evidence={"message_id": "msg_001"},
        source="ClarificationAgent",
        updated_at=NOW_1,
        db_path=db_path,
    )

    result = run_mutation_node(
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "goal_id": goal_id,
                    "user_id": "user_001",
                    "current_goal_snapshot": {
                        "target": "write two focused paragraphs per week",
                        "time_budget_minutes": 20,
                    },
                    "evidence": [{"message_id": "msg_002"}],
                    "source": "ClarificationAgent",
                    "updated_at": NOW_2,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    goal = repositories.get_active_goal("user_001", db_path=db_path)
    assert result["success"] is True
    assert result["committed_updates"] == ["goal_updated"]
    assert goal["goal_id"] == goal_id
    assert goal["current_goal_snapshot"] == {
        "target": "write two focused paragraphs per week",
        "time_budget_minutes": 20,
    }
    assert goal["evidence"] == [{"message_id": "msg_002"}]
    assert goal["updated_at"] == NOW_2


def test_goal_update_rejects_mismatched_goal_id(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)
    goal_id = repositories.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target": "write one essay per week"},
        evidence={"message_id": "msg_001"},
        source="ClarificationAgent",
        updated_at=NOW_1,
        db_path=db_path,
    )

    result = run_mutation_node(
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "goal_id": "goal_wrong",
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target": "write daily"},
                    "evidence": {"message_id": "msg_002"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_2,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    goal = repositories.get_active_goal("user_001", db_path=db_path)
    assert result["success"] is False
    assert result["committed_updates"] == []
    assert "goal_id does not match current active goal" in result["error_message"]
    assert goal["goal_id"] == goal_id
    assert goal["current_goal_snapshot"] == {"target": "write one essay per week"}


def test_goal_update_does_not_auto_append_goal_history_event(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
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
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is True
    assert repositories.get_recent_event_records("user_001", db_path=db_path) == []


def test_unsupported_request_type_is_skipped_without_crashing(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "unsupported_test_request",
                "payload": {"learning_session_id": "session_001"},
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is True
    assert result["committed_updates"] == []
    assert result["skipped_updates"] == [
        "unsupported_request_type:unsupported_test_request"
    ]
    assert result["error_message"] is None


def test_mutation_result_records_committed_and_skipped_updates(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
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
                "request_type": "unsupported_test_request",
                "payload": {"goal_id": "goal_001"},
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is True
    assert result["committed_updates"] == ["goal_updated"]
    assert result["skipped_updates"] == [
        "unsupported_request_type:unsupported_test_request"
    ]


def test_supported_request_failure_returns_error_with_prior_commits(tmp_path):
    db_path = tmp_path / "mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_001",
                    "user_id": "user_001",
                    "event_type": "goal_updated",
                    "content": "Goal history event was explicit.",
                    "created_at": NOW_1,
                },
            },
            {
                "request_type": "goal_update",
                "payload": {
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target": "write weekly"},
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is False
    assert result["committed_updates"] == ["event_appended"]
    assert result["skipped_updates"] == []
    assert "Missing required payload fields: evidence, source" in result["error_message"]
