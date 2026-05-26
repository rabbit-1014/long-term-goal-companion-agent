from pathlib import Path

from backend.context_loader import DEFAULT_RECENT_EVENTS_LIMIT, load_companion_state
from backend.schemas.companion_schema import CompanionState
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db


def _db_path(tmp_path: Path) -> Path:
    db_path = tmp_path / "context_loader_test.db"
    init_db(db_path)
    return db_path


def test_load_companion_state_with_empty_context(tmp_path):
    db_path = _db_path(tmp_path)

    state = load_companion_state(
        user_id="user_empty",
        user_input="I want to start gently.",
        db_path=db_path,
    )

    assert isinstance(state, CompanionState)
    assert state.user_input.user_id == "user_empty"
    assert state.user_input.message == "I want to start gently."
    assert state.loaded_context.active_goal is None
    assert state.loaded_context.relevant_memories == []
    assert state.loaded_context.recent_events == []
    assert state.orchestration_state.max_step_budget == 4
    assert state.pending_update_requests == []


def test_load_companion_state_loads_current_goal_snapshot(tmp_path):
    db_path = _db_path(tmp_path)
    goal_id = repositories.replace_current_goal_snapshot(
        user_id="user_goal",
        current_goal_snapshot={"target": "write two paragraphs weekly"},
        evidence={"message_id": "msg_goal"},
        source="ClarificationAgent",
        updated_at="2026-05-22T00:00:00+00:00",
        db_path=db_path,
    )

    state = load_companion_state(
        user_id="user_goal",
        user_input="How should I continue?",
        db_path=db_path,
    )

    assert state.loaded_context.active_goal["goal_id"] == goal_id
    assert state.loaded_context.active_goal["current_goal_snapshot"] == {
        "target": "write two paragraphs weekly"
    }
    assert state.loaded_context.active_goal["evidence"] == {
        "message_id": "msg_goal"
    }


def test_load_companion_state_loads_only_active_memories(tmp_path):
    db_path = _db_path(tmp_path)
    active_memory_id = repositories.upsert_memory(
        user_id="user_memory",
        memory_type="interaction_preference",
        content="User prefers very small first steps.",
        evidence={"event_id": "event_active"},
        source="MemoryAgent",
        status="active",
        updated_at="2026-05-22T01:00:00+00:00",
        db_path=db_path,
    )
    repositories.upsert_memory(
        user_id="user_memory",
        memory_type="interaction_preference",
        content="This candidate should not be loaded as active context.",
        evidence={"event_id": "event_candidate"},
        source="MemoryAgent",
        status="candidate",
        updated_at="2026-05-22T02:00:00+00:00",
        db_path=db_path,
    )

    state = load_companion_state(
        user_id="user_memory",
        user_input="Make it easier to start.",
        db_path=db_path,
    )

    assert [item["memory_id"] for item in state.loaded_context.relevant_memories] == [
        active_memory_id
    ]
    assert state.loaded_context.relevant_memories[0]["status"] == "active"


def test_load_companion_state_loads_recent_events_with_limit_and_order(tmp_path):
    db_path = _db_path(tmp_path)
    for index in range(12):
        repositories.append_event_record(
            user_id="user_events",
            event_id=f"event_{index:02d}",
            event_type="user_message",
            content=f"message {index}",
            created_at=f"2026-05-22T00:{index:02d}:00+00:00",
            db_path=db_path,
        )

    state = load_companion_state(
        user_id="user_events",
        user_input="What happened recently?",
        db_path=db_path,
    )

    assert DEFAULT_RECENT_EVENTS_LIMIT == 10
    assert [event["event_id"] for event in state.loaded_context.recent_events] == [
        "event_11",
        "event_10",
        "event_09",
        "event_08",
        "event_07",
        "event_06",
        "event_05",
        "event_04",
        "event_03",
        "event_02",
    ]


def test_load_companion_state_can_override_recent_events_limit(tmp_path):
    db_path = _db_path(tmp_path)
    for index in range(3):
        repositories.append_event_record(
            user_id="user_limit",
            event_id=f"event_limit_{index}",
            event_type="user_message",
            content=f"message {index}",
            created_at=f"2026-05-22T00:0{index}:00+00:00",
            db_path=db_path,
        )

    state = load_companion_state(
        user_id="user_limit",
        user_input="Show the latest one.",
        recent_events_limit=1,
        db_path=db_path,
    )

    assert [event["event_id"] for event in state.loaded_context.recent_events] == [
        "event_limit_2"
    ]


def test_load_companion_state_does_not_create_app_db(tmp_path):
    db_path = _db_path(tmp_path)
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before context loader test")

    load_companion_state(
        user_id="user_no_pollution",
        user_input="Keep this isolated.",
        db_path=db_path,
    )

    assert not DEFAULT_DB_PATH.exists()


def test_load_companion_state_is_read_only(tmp_path):
    db_path = _db_path(tmp_path)
    repositories.replace_current_goal_snapshot(
        user_id="user_read_only",
        current_goal_snapshot={"target": "keep state stable"},
        evidence={"message_id": "msg_read_only"},
        source="ClarificationAgent",
        updated_at="2026-05-22T00:00:00+00:00",
        db_path=db_path,
    )
    repositories.upsert_memory(
        user_id="user_read_only",
        memory_type="interaction_preference",
        content="User prefers short prompts.",
        evidence={"event_id": "event_read_only"},
        source="MemoryAgent",
        status="active",
        db_path=db_path,
    )
    repositories.append_event_record(
        user_id="user_read_only",
        event_id="event_read_only",
        event_type="user_message",
        content="I prefer short prompts.",
        db_path=db_path,
    )

    before_goal = repositories.get_active_goal("user_read_only", db_path=db_path)
    before_memories = repositories.get_active_memories(
        "user_read_only",
        db_path=db_path,
    )
    before_events = repositories.get_recent_event_records(
        "user_read_only",
        db_path=db_path,
    )

    load_companion_state(
        user_id="user_read_only",
        user_input="What is loaded?",
        db_path=db_path,
    )

    assert repositories.get_active_goal("user_read_only", db_path=db_path) == before_goal
    assert (
        repositories.get_active_memories("user_read_only", db_path=db_path)
        == before_memories
    )
    assert (
        repositories.get_recent_event_records("user_read_only", db_path=db_path)
        == before_events
    )
