from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from backend.storage.db import get_db_connection


MEMORY_STATUSES = {"candidate", "active", "deprecated", "rejected"}


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _dumps_json(data: dict[str, Any] | list[Any]) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True)


def _loads_json(value: str | None) -> Any:
    if value is None:
        return None
    return json.loads(value)


def _row_to_dict(row: Any | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


def _fetch_one(
    query: str, params: tuple[Any, ...], db_path: str | Path | None = None
) -> dict[str, Any] | None:
    connection = get_db_connection(db_path)
    try:
        row = connection.execute(query, params).fetchone()
        return _row_to_dict(row)
    finally:
        connection.close()


def _fetch_all(
    query: str, params: tuple[Any, ...], db_path: str | Path | None = None
) -> list[dict[str, Any]]:
    connection = get_db_connection(db_path)
    try:
        rows = connection.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _normalize_goal(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    row["current_goal_snapshot"] = _loads_json(
        row.pop("current_goal_snapshot_json")
    )
    row["evidence"] = _loads_json(row.pop("evidence_json"))
    return row


def _normalize_event_record(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    row["payload"] = _loads_json(row.pop("payload_json"))
    return row


def _normalize_memory(row: dict[str, Any] | None) -> dict[str, Any] | None:
    if row is None:
        return None
    row["evidence"] = _loads_json(row.pop("evidence_json"))
    return row


def _validate_memory_status(status: str) -> None:
    if status not in MEMORY_STATUSES:
        allowed = ", ".join(sorted(MEMORY_STATUSES))
        raise ValueError(f"memory status must be one of: {allowed}")


def _validate_confidence(confidence: float) -> None:
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("memory confidence must be between 0.0 and 1.0")


# Goals
def get_goal(goal_id: str, db_path: str | Path | None = None) -> dict[str, Any] | None:
    return _normalize_goal(
        _fetch_one("SELECT * FROM goals WHERE goal_id = ?", (goal_id,), db_path)
    )


def get_active_goal(
    user_id: str, db_path: str | Path | None = None
) -> dict[str, Any] | None:
    return _normalize_goal(
        _fetch_one(
            "SELECT * FROM goals WHERE user_id = ?",
            (user_id,),
            db_path,
        )
    )


def replace_current_goal_snapshot(
    user_id: str,
    current_goal_snapshot: dict[str, Any],
    evidence: dict[str, Any] | list[Any],
    source: str,
    goal_id: str | None = None,
    updated_at: str | None = None,
    db_path: str | Path | None = None,
) -> str:
    existing_goal = get_active_goal(user_id, db_path=db_path)
    timestamp = updated_at or utc_now_iso()

    if existing_goal is not None:
        actual_goal_id = existing_goal["goal_id"]
        if goal_id is not None and goal_id != actual_goal_id:
            raise ValueError("goal_update goal_id does not match current active goal.")

        connection = get_db_connection(db_path)
        try:
            connection.execute(
                """
                UPDATE goals
                SET current_goal_snapshot_json = ?,
                    evidence_json = ?,
                    source = ?,
                    updated_at = ?
                WHERE goal_id = ? AND user_id = ?
                """,
                (
                    _dumps_json(current_goal_snapshot),
                    _dumps_json(evidence),
                    source,
                    timestamp,
                    actual_goal_id,
                    user_id,
                ),
            )
            connection.commit()
            return actual_goal_id
        finally:
            connection.close()

    actual_goal_id = goal_id or f"goal_{uuid4().hex[:12]}"
    connection = get_db_connection(db_path)
    try:
        connection.execute(
            """
            INSERT INTO goals (
                goal_id,
                user_id,
                current_goal_snapshot_json,
                evidence_json,
                source,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actual_goal_id,
                user_id,
                _dumps_json(current_goal_snapshot),
                _dumps_json(evidence),
                source,
                timestamp,
                timestamp,
            ),
        )
        connection.commit()
        return actual_goal_id
    finally:
        connection.close()


# Event Records
def append_event_record(
    user_id: str,
    event_type: str,
    content: str,
    event_id: str | None = None,
    goal_id: str | None = None,
    payload: dict[str, Any] | list[Any] | None = None,
    source: str | None = None,
    source_agent: str | None = None,
    created_at: str | None = None,
    db_path: str | Path | None = None,
) -> str:
    record_id = event_id or f"event_{uuid4().hex[:12]}"
    timestamp = created_at or utc_now_iso()
    connection = get_db_connection(db_path)
    try:
        connection.execute(
            """
            INSERT INTO event_records (
                event_id,
                user_id,
                goal_id,
                event_type,
                content,
                payload_json,
                source,
                source_agent,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                user_id,
                goal_id,
                event_type,
                content,
                _dumps_json(payload if payload is not None else {}),
                source,
                source_agent,
                timestamp,
            ),
        )
        connection.commit()
        return record_id
    finally:
        connection.close()


def get_event_record(
    event_id: str, db_path: str | Path | None = None
) -> dict[str, Any] | None:
    return _normalize_event_record(
        _fetch_one(
            "SELECT * FROM event_records WHERE event_id = ?",
            (event_id,),
            db_path,
        )
    )


def get_recent_event_records(
    user_id: str, limit: int = 20, db_path: str | Path | None = None
) -> list[dict[str, Any]]:
    rows = _fetch_all(
        """
        SELECT * FROM event_records
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (user_id, limit),
        db_path,
    )
    return [_normalize_event_record(row) for row in rows if row is not None]


def get_event_records_by_goal(
    goal_id: str, limit: int = 20, db_path: str | Path | None = None
) -> list[dict[str, Any]]:
    rows = _fetch_all(
        """
        SELECT * FROM event_records
        WHERE goal_id = ?
        ORDER BY created_at DESC
        LIMIT ?
        """,
        (goal_id, limit),
        db_path,
    )
    return [_normalize_event_record(row) for row in rows if row is not None]


# Memories
def upsert_memory(
    user_id: str,
    memory_type: str,
    content: str,
    evidence: dict[str, Any] | list[Any],
    source: str = "memory_agent",
    memory_id: str | None = None,
    goal_id: str | None = None,
    condition_text: str | None = None,
    confidence: float = 0.5,
    status: str = "candidate",
    created_at: str | None = None,
    updated_at: str | None = None,
    db_path: str | Path | None = None,
) -> str:
    _validate_memory_status(status)
    _validate_confidence(confidence)

    record_id = memory_id or f"memory_{uuid4().hex[:12]}"
    timestamp = created_at or utc_now_iso()
    update_timestamp = updated_at or timestamp
    connection = get_db_connection(db_path)
    try:
        connection.execute(
            """
            INSERT INTO memories (
                memory_id,
                user_id,
                goal_id,
                memory_type,
                content,
                evidence_json,
                condition_text,
                confidence,
                status,
                source,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(memory_id) DO UPDATE SET
                user_id = excluded.user_id,
                goal_id = excluded.goal_id,
                memory_type = excluded.memory_type,
                content = excluded.content,
                evidence_json = excluded.evidence_json,
                condition_text = excluded.condition_text,
                confidence = excluded.confidence,
                status = excluded.status,
                source = excluded.source,
                updated_at = excluded.updated_at
            """,
            (
                record_id,
                user_id,
                goal_id,
                memory_type,
                content,
                _dumps_json(evidence),
                condition_text,
                confidence,
                status,
                source,
                timestamp,
                update_timestamp,
            ),
        )
        connection.commit()
        return record_id
    finally:
        connection.close()


def get_memory(
    memory_id: str, db_path: str | Path | None = None
) -> dict[str, Any] | None:
    return _normalize_memory(
        _fetch_one(
            "SELECT * FROM memories WHERE memory_id = ?",
            (memory_id,),
            db_path,
        )
    )


def get_memories(
    user_id: str,
    goal_id: str | None = None,
    memory_type: str | None = None,
    status: str | None = None,
    limit: int = 50,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if status is not None:
        _validate_memory_status(status)

    query = "SELECT * FROM memories WHERE user_id = ?"
    params: list[Any] = [user_id]
    if goal_id is not None:
        query += " AND goal_id = ?"
        params.append(goal_id)
    if memory_type is not None:
        query += " AND memory_type = ?"
        params.append(memory_type)
    if status is not None:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY updated_at DESC, created_at DESC LIMIT ?"
    params.append(limit)

    rows = _fetch_all(query, tuple(params), db_path)
    return [_normalize_memory(row) for row in rows if row is not None]


def get_active_memories(
    user_id: str,
    goal_id: str | None = None,
    memory_type: str | None = None,
    limit: int = 50,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    return get_memories(
        user_id=user_id,
        goal_id=goal_id,
        memory_type=memory_type,
        status="active",
        limit=limit,
        db_path=db_path,
    )


def get_candidate_memories(
    user_id: str,
    goal_id: str | None = None,
    memory_type: str | None = None,
    limit: int = 50,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    return get_memories(
        user_id=user_id,
        goal_id=goal_id,
        memory_type=memory_type,
        status="candidate",
        limit=limit,
        db_path=db_path,
    )


# Idempotency
def insert_idempotency_record(
    idempotency_key: str,
    request_type: str,
    request_hash: str,
    response: dict[str, Any],
    created_at: str | None = None,
    db_path: str | Path | None = None,
) -> None:
    connection = get_db_connection(db_path)
    try:
        connection.execute(
            """
            INSERT INTO idempotency_records (
                idempotency_key,
                request_type,
                request_hash,
                response_json,
                created_at
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                idempotency_key,
                request_type,
                request_hash,
                _dumps_json(response),
                created_at or utc_now_iso(),
            ),
        )
        connection.commit()
    finally:
        connection.close()


def get_idempotency_record(
    idempotency_key: str, db_path: str | Path | None = None
) -> dict[str, Any] | None:
    row = _fetch_one(
        "SELECT * FROM idempotency_records WHERE idempotency_key = ?",
        (idempotency_key,),
        db_path,
    )
    if row is None:
        return None
    row["response"] = _loads_json(row.pop("response_json"))
    return row
