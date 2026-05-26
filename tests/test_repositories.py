import sqlite3

import pytest

from backend.storage import repositories as repo
from backend.storage.init_db import init_db


NOW_1 = "2026-05-22T00:00:00+00:00"
NOW_2 = "2026-05-22T01:00:00+00:00"


@pytest.fixture()
def db_path(tmp_path):
    path = tmp_path / "repo_test.db"
    init_db(path)
    return path


def test_replace_current_goal_snapshot_first_write_and_readback(db_path):
    goal_id = repo.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={
            "target": "write one essay per week",
            "time_budget_minutes": 30,
        },
        evidence={"message_id": "msg_001"},
        source="ClarificationAgent",
        updated_at=NOW_1,
        db_path=db_path,
    )

    goal = repo.get_goal(goal_id, db_path=db_path)
    active_goal = repo.get_active_goal("user_001", db_path=db_path)
    assert goal_id.startswith("goal_")
    assert goal == active_goal
    assert goal["user_id"] == "user_001"
    assert goal["current_goal_snapshot"] == {
        "target": "write one essay per week",
        "time_budget_minutes": 30,
    }
    assert goal["evidence"] == {"message_id": "msg_001"}
    assert goal["source"] == "ClarificationAgent"
    assert goal["created_at"] == NOW_1
    assert goal["updated_at"] == NOW_1


def test_replace_current_goal_snapshot_overwrites_one_row_per_user(db_path):
    goal_id = repo.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target": "write weekly"},
        evidence={"message_id": "msg_001"},
        source="ClarificationAgent",
        updated_at=NOW_1,
        db_path=db_path,
    )

    returned_goal_id = repo.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target": "write two paragraphs weekly"},
        evidence=[{"message_id": "msg_002"}],
        source="ClarificationAgent",
        updated_at=NOW_2,
        db_path=db_path,
    )

    active_goal = repo.get_active_goal("user_001", db_path=db_path)
    assert returned_goal_id == goal_id
    assert active_goal["goal_id"] == goal_id
    assert active_goal["current_goal_snapshot"] == {
        "target": "write two paragraphs weekly"
    }
    assert active_goal["evidence"] == [{"message_id": "msg_002"}]
    assert active_goal["created_at"] == NOW_1
    assert active_goal["updated_at"] == NOW_2


def test_replace_current_goal_snapshot_rejects_mismatched_goal_id(db_path):
    goal_id = repo.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target": "write weekly"},
        evidence={"message_id": "msg_001"},
        source="ClarificationAgent",
        updated_at=NOW_1,
        db_path=db_path,
    )

    with pytest.raises(ValueError, match="goal_id does not match"):
        repo.replace_current_goal_snapshot(
            user_id="user_001",
            goal_id="goal_wrong",
            current_goal_snapshot={"target": "write daily"},
            evidence={"message_id": "msg_002"},
            source="ClarificationAgent",
            updated_at=NOW_2,
            db_path=db_path,
        )

    assert repo.get_active_goal("user_001", db_path=db_path)["goal_id"] == goal_id


def test_idempotency_record_create_read_and_unique_constraint(db_path):
    repo.insert_idempotency_record(
        idempotency_key="idem_001",
        request_type="feedback",
        request_hash="hash_001",
        response={"success": True},
        created_at=NOW_1,
        db_path=db_path,
    )

    record = repo.get_idempotency_record("idem_001", db_path=db_path)
    assert record["response"] == {"success": True}

    with pytest.raises(sqlite3.IntegrityError):
        repo.insert_idempotency_record(
            idempotency_key="idem_001",
            request_type="feedback",
            request_hash="hash_001",
            response={"success": True},
            created_at=NOW_1,
            db_path=db_path,
        )
