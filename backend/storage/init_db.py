from pathlib import Path

from backend.storage.db import get_db_connection


P0_TABLE_NAMES = {
    "goals",
    "event_records",
    "memories",
    "idempotency_records",
}


P0_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS goals (
    goal_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL UNIQUE,
    current_goal_snapshot_json TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS event_records (
    event_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    goal_id TEXT,
    event_type TEXT NOT NULL,
    content TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    source TEXT,
    source_agent TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_event_records_user_created
    ON event_records(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_event_records_goal_time
    ON event_records(goal_id, created_at);
CREATE INDEX IF NOT EXISTS idx_event_records_type
    ON event_records(event_type);

CREATE TABLE IF NOT EXISTS memories (
    memory_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    goal_id TEXT,
    memory_type TEXT NOT NULL,
    content TEXT NOT NULL,
    evidence_json TEXT NOT NULL,
    condition_text TEXT,
    confidence REAL NOT NULL CHECK(confidence >= 0.0 AND confidence <= 1.0),
    status TEXT NOT NULL CHECK(status IN ('candidate', 'active', 'deprecated', 'rejected')),
    source TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_memories_user_status
    ON memories(user_id, status);
CREATE INDEX IF NOT EXISTS idx_memories_goal_status
    ON memories(goal_id, status);
CREATE INDEX IF NOT EXISTS idx_memories_type_status
    ON memories(memory_type, status);

CREATE TABLE IF NOT EXISTS idempotency_records (
    idempotency_key TEXT PRIMARY KEY,
    request_type TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def init_db(db_path: str | Path | None = None) -> None:
    """Initialize SQLite tables without inserting business data."""
    connection = get_db_connection(db_path)
    try:
        connection.executescript(P0_SCHEMA_SQL)
        connection.commit()
    finally:
        connection.close()
