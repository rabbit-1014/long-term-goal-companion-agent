import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import app
from backend.storage import repositories


FORBIDDEN_RESPONSE_TERMS = [
    "new_items",
    "practice_items",
    "feedback_options",
    "task_pack_id",
    "daily_feedback",
    "generate_daily_task",
]


@pytest.fixture()
def skeleton_client(tmp_path):
    db_path = tmp_path / "skeleton_smoke.db"
    data_dir = tmp_path / "data"
    app.state.skeleton_db_path = db_path
    app.state.skeleton_data_dir = data_dir
    with TestClient(app) as client:
        yield client, db_path, data_dir
    del app.state.skeleton_db_path
    del app.state.skeleton_data_dir


def _post_skeleton(client: TestClient, input_type: str = "smoke_check"):
    return client.post(
        "/api/skeleton/run",
        json={
            "user_id": "user_001",
            "input_type": input_type,
            "message": "Run the companion smoke check.",
        },
    )


def test_skeleton_run_returns_companion_smoke_response(skeleton_client):
    client, _db_path, _data_dir = skeleton_client

    response = _post_skeleton(client)
    body = response.json()
    data = body["data"]

    assert response.status_code == 200
    assert body["success"] is True
    assert body["status"] == "companion_smoke_success"
    assert isinstance(data["user_visible_response"], str)
    assert data["validation_result"]["success"] is True
    assert data["mutation_result"]["success"] is True
    assert data["mutation_result"]["committed_updates"] == ["event_appended"]
    assert data["committed_updates"] == ["event_appended"]
    assert data["event_id"].startswith("skeleton_smoke_")


def test_skeleton_run_does_not_return_old_task_pack_fields(skeleton_client):
    client, _db_path, _data_dir = skeleton_client

    response = _post_skeleton(client, input_type="generate_daily_task")
    response_text = json.dumps(response.json(), ensure_ascii=False)

    assert response.status_code == 200
    for forbidden_term in FORBIDDEN_RESPONSE_TERMS:
        assert forbidden_term not in response_text


def test_skeleton_run_writes_event_record_to_temp_database(skeleton_client):
    client, db_path, _data_dir = skeleton_client

    response = _post_skeleton(client)
    body = response.json()
    event_id = body["data"]["event_id"]
    event = repositories.get_event_record(event_id, db_path=db_path)

    assert event is not None
    assert event["event_id"] == event_id
    assert event["user_id"] == "user_001"
    assert event["event_type"] == "skeleton_smoke"
    assert event["content"] == "Companion smoke endpoint completed."
    assert event["payload"] == {"smoke": True}
    assert event["source"] == "skeleton_smoke_endpoint"
    assert event["source_agent"] == "InterventionAgent"
    assert not Path("data/app.db").exists()
