from backend.mutation.mutation_node import run_mutation_node
from backend.schemas.companion_schema import CompanionUpdateRequest
from backend.storage import repositories
from backend.storage.init_db import init_db


NOW_1 = "2026-05-22T00:00:00+00:00"
NOW_2 = "2026-05-22T01:00:00+00:00"


def test_event_append_writes_event_record_from_companion_update_request(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    update_request = CompanionUpdateRequest(
        request_type="event_append",
        payload={
            "event_id": "event_001",
            "user_id": "user_001",
            "event_type": "intervention",
            "content": "先做一个低压力的 5 分钟复盘。",
            "payload": {"interaction_type": "low_pressure_step"},
            "source": "orchestrator",
            "source_agent": "intervention_agent",
            "created_at": NOW_1,
        },
    ).model_dump()

    result = run_mutation_node([update_request], db_path=db_path, data_dir=data_dir)

    event = repositories.get_event_record("event_001", db_path=db_path)
    assert result["success"] is True
    assert result["committed_updates"] == ["event_appended"]
    assert result["skipped_updates"] == []
    assert event["goal_id"] is None
    assert event["content"] == "先做一个低压力的 5 分钟复盘。"
    assert event["payload"] == {"interaction_type": "low_pressure_step"}
    assert event["source_agent"] == "intervention_agent"


def test_event_append_rejects_summary_as_content_alias(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_summary_alias",
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "summary": "This must not be accepted as content.",
                    "created_at": NOW_1,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is False
    assert "Unsupported payload fields: summary" in result["error_message"]
    assert repositories.get_event_record("event_summary_alias", db_path=db_path) is None


def test_event_append_rejects_metadata_as_payload_alias(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_metadata_alias",
                    "user_id": "user_001",
                    "event_type": "intervention",
                    "content": "This has fixed content.",
                    "metadata": {"interaction_type": "low_pressure_step"},
                    "created_at": NOW_1,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is False
    assert "Unsupported payload fields: metadata" in result["error_message"]
    assert repositories.get_event_record("event_metadata_alias", db_path=db_path) is None


def test_memory_upsert_writes_candidate_active_and_updates_existing_memory(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_001",
                    "user_id": "user_001",
                    "memory_type": "interaction_preference",
                    "content": "用户可能不喜欢表格。",
                    "evidence": {"event_id": "event_001"},
                    "source": "memory_agent",
                    "confidence": 0.4,
                    "status": "candidate",
                    "created_at": NOW_1,
                    "updated_at": NOW_1,
                },
            },
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_002",
                    "user_id": "user_001",
                    "goal_id": "goal_001",
                    "memory_type": "preferred_intervention",
                    "content": "用户偏好短作文练习。",
                    "evidence": {"event_id": "event_002"},
                    "source": "memory_agent",
                    "condition_text": "英语练习安排",
                    "confidence": 0.8,
                    "status": "active",
                    "created_at": NOW_1,
                    "updated_at": NOW_1,
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is True
    assert result["committed_updates"] == ["memory_upserted", "memory_upserted"]
    assert [item["memory_id"] for item in repositories.get_candidate_memories("user_001", db_path=db_path)] == [
        "memory_001"
    ]
    assert [item["memory_id"] for item in repositories.get_active_memories("user_001", db_path=db_path)] == [
        "memory_002"
    ]

    update_result = run_mutation_node(
        [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_001",
                    "user_id": "user_001",
                    "goal_id": "goal_001",
                    "memory_type": "interaction_preference",
                    "content": "用户明确不喜欢表格式回应。",
                    "evidence": {"event_id": "event_003", "relationship": "reinforce"},
                    "source": "memory_agent",
                    "condition_text": "生成用户可见回应时",
                    "confidence": 0.85,
                    "status": "active",
                    "updated_at": NOW_2,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    memory = repositories.get_memory("memory_001", db_path=db_path)
    assert update_result["success"] is True
    assert update_result["committed_updates"] == ["memory_upserted"]
    assert memory["goal_id"] == "goal_001"
    assert memory["status"] == "active"
    assert memory["confidence"] == 0.85
    assert memory["evidence"] == {"event_id": "event_003", "relationship": "reinforce"}
    assert memory["condition_text"] == "生成用户可见回应时"


def test_memory_upsert_rejects_conditions_as_condition_text_alias(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    result = run_mutation_node(
        [
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_conditions_alias",
                    "user_id": "user_001",
                    "memory_type": "interaction_preference",
                    "content": "User prefers non-table responses.",
                    "evidence": {"event_id": "event_001"},
                    "source": "memory_agent",
                    "conditions": {"surface": "user_visible_response"},
                    "confidence": 0.85,
                    "status": "active",
                    "updated_at": NOW_2,
                },
            }
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert result["success"] is False
    assert "Unsupported payload fields: conditions" in result["error_message"]
    assert repositories.get_memory("memory_conditions_alias", db_path=db_path) is None


def test_goal_update_replaces_current_goal_snapshot(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)
    goal_id = repositories.replace_current_goal_snapshot(
        user_id="user_001",
        current_goal_snapshot={"target_exam": "cet6", "daily_time_budget": 30},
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
                        "target_exam": "cet6",
                        "daily_time_budget": 20,
                        "weak_area": "writing",
                    },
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
    assert result["success"] is True
    assert result["committed_updates"] == ["goal_updated"]
    assert goal["goal_id"] == goal_id
    assert goal["current_goal_snapshot"] == {
        "target_exam": "cet6",
        "daily_time_budget": 20,
        "weak_area": "writing",
    }
    assert goal["evidence"] == {"message_id": "msg_002"}
    assert goal["updated_at"] == NOW_2


def test_goal_update_first_write_and_goal_id_mismatch_failure(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    first_result = run_mutation_node(
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target_exam": "cet6"},
                    "evidence": {"message_id": "msg_001"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_1,
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )
    goal = repositories.get_active_goal("user_001", db_path=db_path)

    mismatch_result = run_mutation_node(
        [
            {
                "request_type": "goal_update",
                "payload": {
                    "goal_id": "goal_wrong",
                    "user_id": "user_001",
                    "current_goal_snapshot": {"target_exam": "ielts"},
                    "evidence": {"message_id": "msg_002"},
                    "source": "ClarificationAgent",
                    "updated_at": NOW_2,
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert first_result["success"] is True
    assert first_result["committed_updates"] == ["goal_updated"]
    assert goal["current_goal_snapshot"] == {"target_exam": "cet6"}
    assert mismatch_result["success"] is False
    assert "goal_id does not match current active goal" in mismatch_result["error_message"]
    assert repositories.get_active_goal("user_001", db_path=db_path)[
        "current_goal_snapshot"
    ] == {"target_exam": "cet6"}


def test_companion_mutation_node_handles_zero_many_unsupported_and_failure_cases(tmp_path):
    db_path = tmp_path / "companion_mutation_test.db"
    data_dir = tmp_path / "data"
    init_db(db_path)

    empty_result = run_mutation_node([], db_path=db_path, data_dir=data_dir)
    assert empty_result["success"] is True
    assert empty_result["committed_updates"] == []
    assert empty_result["skipped_updates"] == []

    many_result = run_mutation_node(
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_001",
                    "user_id": "user_001",
                    "event_type": "user_message",
                    "content": "今天状态不好，但不想断。",
                    "payload": {"mood": "low"},
                    "created_at": NOW_1,
                },
            },
            {
                "request_type": "task_pack_status_update",
                "payload": {"task_pack_id": "pack_001"},
            },
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_001",
                    "user_id": "user_001",
                    "memory_type": "current_pattern",
                    "content": "用户在状态不好时仍希望保连续性。",
                    "evidence": {"event_id": "event_001"},
                    "source": "memory_agent",
                    "created_at": NOW_1,
                    "updated_at": NOW_1,
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )
    assert many_result["success"] is True
    assert many_result["committed_updates"] == ["event_appended", "memory_upserted"]
    assert many_result["skipped_updates"] == [
        "unsupported_request_type:task_pack_status_update"
    ]

    failure_result = run_mutation_node(
        [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": "event_002",
                    "user_id": "user_001",
                    "event_type": "user_message",
                    "content": "以后别用表格。",
                    "created_at": NOW_2,
                },
            },
            {
                "request_type": "memory_upsert",
                "payload": {
                    "memory_id": "memory_missing_source",
                    "user_id": "user_001",
                    "memory_type": "interaction_preference",
                    "content": "用户不喜欢表格。",
                    "evidence": {"event_id": "event_002"},
                },
            },
        ],
        db_path=db_path,
        data_dir=data_dir,
    )

    assert failure_result["success"] is False
    assert failure_result["committed_updates"] == ["event_appended"]
    assert failure_result["skipped_updates"] == []
    assert "Missing required payload fields: source" in failure_result["error_message"]
    assert repositories.get_event_record("event_002", db_path=db_path) is not None
    assert repositories.get_memory("memory_missing_source", db_path=db_path) is None
