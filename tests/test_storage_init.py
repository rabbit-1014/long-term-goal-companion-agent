import sqlite3

import pytest

from backend.storage.db import get_db_connection
from backend.storage.init_db import P0_TABLE_NAMES, init_db


def _table_names(db_path) -> set[str]:
    connection = get_db_connection(db_path)
    try:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        return {row["name"] for row in rows}
    finally:
        connection.close()


def test_init_db_creates_sqlite_database_at_temporary_path(tmp_path):
    db_path = tmp_path / "app_test.db"

    init_db(db_path)

    assert db_path.exists()


def test_init_db_creates_all_current_tables(tmp_path):
    db_path = tmp_path / "app_test.db"

    init_db(db_path)

    assert P0_TABLE_NAMES.issubset(_table_names(db_path))
    assert "goal_draft" not in _table_names(db_path)


def test_init_db_is_idempotent(tmp_path):
    db_path = tmp_path / "app_test.db"

    init_db(db_path)
    init_db(db_path)

    assert P0_TABLE_NAMES.issubset(_table_names(db_path))
    assert "goal_draft" not in _table_names(db_path)


def test_goals_table_uses_one_current_snapshot_per_user(tmp_path):
    db_path = tmp_path / "app_test.db"
    init_db(db_path)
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
                "goal_001",
                "user_001",
                "{}",
                "{}",
                "ClarificationAgent",
                "2026-05-22T00:00:00Z",
                "2026-05-22T00:00:00Z",
            ),
        )
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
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
                    "goal_002",
                    "user_001",
                    "{}",
                    "{}",
                    "ClarificationAgent",
                    "2026-05-22T00:00:00Z",
                    "2026-05-22T00:00:00Z",
                ),
            )
    finally:
        connection.close()


def test_idempotency_records_uses_key_as_primary_key(tmp_path):
    db_path = tmp_path / "app_test.db"
    init_db(db_path)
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
                "idem_001",
                "feedback",
                "hash_001",
                "{}",
                "2026-05-22T00:00:00Z",
            ),
        )
        connection.commit()

        with pytest.raises(sqlite3.IntegrityError):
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
                    "idem_001",
                    "feedback",
                    "hash_001",
                    "{}",
                    "2026-05-22T00:00:00Z",
                ),
            )
    finally:
        connection.close()
