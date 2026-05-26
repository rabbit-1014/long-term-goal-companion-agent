import sqlite3

import pytest

from backend.storage import repositories as repo
from backend.storage.db import get_db_connection
from backend.storage.init_db import init_db


NOW_1 = "2026-05-22T00:00:00+00:00"
NOW_2 = "2026-05-22T01:00:00+00:00"
NOW_3 = "2026-05-22T02:00:00+00:00"


@pytest.fixture()
def db_path(tmp_path):
    path = tmp_path / "companion_storage_test.db"
    init_db(path)
    return path


def _table_names(db_path) -> set[str]:
    connection = get_db_connection(db_path)
    try:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        return {row["name"] for row in rows}
    finally:
        connection.close()


def test_init_db_creates_companion_storage_tables(db_path):
    assert {"event_records", "memories"}.issubset(_table_names(db_path))


def test_event_records_append_read_recent_and_goal_queries(db_path):
    repo.append_event_record(
        event_id="event_001",
        user_id="user_001",
        event_type="user_message",
        content="今天状态不好，但不想断。",
        payload={"mood": "low", "wants_to_continue": True},
        source="api",
        source_agent="companion",
        created_at=NOW_1,
        db_path=db_path,
    )
    repo.append_event_record(
        event_id="event_002",
        user_id="user_001",
        goal_id="goal_001",
        event_type="intervention",
        content="先做一个低压力的 5 分钟复盘。",
        payload={"interaction_type": "low_pressure_step"},
        source="orchestrator",
        source_agent="intervention_agent",
        created_at=NOW_2,
        db_path=db_path,
    )
    repo.append_event_record(
        event_id="event_003",
        user_id="user_001",
        goal_id="goal_002",
        event_type="safe_fallback",
        content="先保住节奏，下一步再细化。",
        payload={"reason": "step_budget_exceeded"},
        created_at=NOW_3,
        db_path=db_path,
    )

    event = repo.get_event_record("event_001", db_path=db_path)
    assert event["goal_id"] is None
    assert event["payload"] == {"mood": "low", "wants_to_continue": True}
    assert event["source_agent"] == "companion"

    recent_ids = [
        item["event_id"]
        for item in repo.get_recent_event_records("user_001", limit=2, db_path=db_path)
    ]
    assert recent_ids == ["event_003", "event_002"]

    goal_events = repo.get_event_records_by_goal("goal_001", db_path=db_path)
    assert [item["event_id"] for item in goal_events] == ["event_002"]
    assert goal_events[0]["payload"] == {"interaction_type": "low_pressure_step"}


def test_memories_insert_candidate_and_active_records_in_one_table(db_path):
    repo.upsert_memory(
        memory_id="memory_001",
        user_id="user_001",
        memory_type="interaction_preference",
        content="用户不喜欢表格式回应。",
        evidence={"event_id": "event_001", "quote": "以后别用表格"},
        condition_text="目标陪跑回应",
        confidence=0.7,
        status="candidate",
        source="memory_agent",
        created_at=NOW_1,
        updated_at=NOW_1,
        db_path=db_path,
    )
    repo.upsert_memory(
        memory_id="memory_002",
        user_id="user_001",
        goal_id="goal_001",
        memory_type="preferred_intervention",
        content="用户偏好用短作文练英语。",
        evidence={"event_id": "event_002", "quote": "每天写一个短作文"},
        condition_text="英语练习安排",
        confidence=0.8,
        status="active",
        source="memory_agent",
        created_at=NOW_2,
        updated_at=NOW_2,
        db_path=db_path,
    )

    candidate = repo.get_memory("memory_001", db_path=db_path)
    assert candidate["evidence"] == {"event_id": "event_001", "quote": "以后别用表格"}
    assert candidate["condition_text"] == "目标陪跑回应"
    assert candidate["confidence"] == 0.7
    assert candidate["status"] == "candidate"
    assert candidate["source"] == "memory_agent"

    assert [
        item["memory_id"]
        for item in repo.get_candidate_memories("user_001", db_path=db_path)
    ] == ["memory_001"]
    assert [
        item["memory_id"]
        for item in repo.get_active_memories(
            "user_001", goal_id="goal_001", db_path=db_path
        )
    ] == ["memory_002"]
    assert [
        item["memory_id"]
        for item in repo.get_memories(
            "user_001",
            memory_type="preferred_intervention",
            status="active",
            db_path=db_path,
        )
    ] == ["memory_002"]

    connection = get_db_connection(db_path)
    try:
        memory_count = connection.execute("SELECT COUNT(*) AS count FROM memories").fetchone()
        assert memory_count["count"] == 2
    finally:
        connection.close()
    assert "memory_candidates" not in _table_names(db_path)


def test_upsert_memory_updates_existing_record(db_path):
    repo.upsert_memory(
        memory_id="memory_001",
        user_id="user_001",
        memory_type="interaction_preference",
        content="用户可能不喜欢表格。",
        evidence={"event_id": "event_001"},
        confidence=0.4,
        status="candidate",
        source="memory_agent",
        created_at=NOW_1,
        updated_at=NOW_1,
        db_path=db_path,
    )

    memory_id = repo.upsert_memory(
        memory_id="memory_001",
        user_id="user_001",
        goal_id="goal_001",
        memory_type="interaction_preference",
        content="用户明确不喜欢表格式回应。",
        evidence={"event_id": "event_002", "relationship": "reinforce"},
        condition_text="生成用户可见回应时",
        confidence=0.85,
        status="active",
        source="memory_agent",
        updated_at=NOW_2,
        db_path=db_path,
    )

    assert memory_id == "memory_001"
    memory = repo.get_memory("memory_001", db_path=db_path)
    assert memory["goal_id"] == "goal_001"
    assert memory["content"] == "用户明确不喜欢表格式回应。"
    assert memory["evidence"] == {"event_id": "event_002", "relationship": "reinforce"}
    assert memory["condition_text"] == "生成用户可见回应时"
    assert memory["confidence"] == 0.85
    assert memory["status"] == "active"
    assert memory["created_at"] == NOW_1
    assert memory["updated_at"] == NOW_2


def test_memory_repository_rejects_invalid_status_and_confidence(db_path):
    with pytest.raises(ValueError):
        repo.upsert_memory(
            user_id="user_001",
            memory_type="interaction_preference",
            content="invalid",
            evidence={},
            status="unknown",
            db_path=db_path,
        )

    with pytest.raises(ValueError):
        repo.upsert_memory(
            user_id="user_001",
            memory_type="interaction_preference",
            content="invalid",
            evidence={},
            confidence=-0.1,
            db_path=db_path,
        )

    with pytest.raises(ValueError):
        repo.upsert_memory(
            user_id="user_001",
            memory_type="interaction_preference",
            content="invalid",
            evidence={},
            confidence=1.1,
            db_path=db_path,
        )


def test_memory_table_enforces_status_and_confidence_constraints(db_path):
    connection = get_db_connection(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO memories (
                    memory_id,
                    user_id,
                    memory_type,
                    content,
                    evidence_json,
                    confidence,
                    status,
                    source,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "memory_invalid_status",
                    "user_001",
                    "interaction_preference",
                    "invalid",
                    "{}",
                    0.5,
                    "unknown",
                    "test",
                    NOW_1,
                    NOW_1,
                ),
            )

        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """
                INSERT INTO memories (
                    memory_id,
                    user_id,
                    memory_type,
                    content,
                    evidence_json,
                    confidence,
                    status,
                    source,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "memory_invalid_confidence",
                    "user_001",
                    "interaction_preference",
                    "invalid",
                    "{}",
                    1.5,
                    "candidate",
                    "test",
                    NOW_1,
                    NOW_1,
                ),
            )
    finally:
        connection.close()
