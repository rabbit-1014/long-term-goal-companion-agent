from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.schemas.companion_schema import CompanionTurnResult


FORBIDDEN_RESPONSE_TERMS = [
    "raw_response",
    "raw LLM",
    "prompt",
    "loaded_skills",
    "candidate_update_requests",
    "validation_result",
    "route_history",
    "Authorization",
    "api_key",
    "sk-",
]

FRONTEND_FORBIDDEN_TERMS = [
    "internal_status",
    "final_action",
    "route_history",
    "agent_name",
    "validation_result",
    "candidate_update_requests",
    "committed_updates",
    "loaded_skills",
    "raw_response",
    "Authorization",
    "api_key",
    "sk-",
]


class FakeController:
    def __init__(self, result=None, exc: Exception | None = None):
        self.result = result or CompanionTurnResult(
            success=True,
            user_visible_response="先只做一个 5 分钟的小动作：打开项目文件夹。",
            final_action="finalize",
            internal_status="dry_run_finalized",
            step_count=2,
            validation_result={"success": True},
            mutation_result={"success": True, "dry_run": True},
            committed_updates=[],
            skipped_updates=[],
        )
        self.exc = exc
        self.calls = []

    def run_turn(self, user_id, user_input, db_path=None, data_dir=None):
        self.calls.append(
            {
                "user_id": user_id,
                "user_input": user_input,
                "db_path": db_path,
                "data_dir": data_dir,
            }
        )
        if self.exc is not None:
            raise self.exc
        return self.result


@pytest.fixture()
def companion_client(tmp_path):
    app = create_app()
    fake_controller = FakeController()
    app.state.companion_controller = fake_controller
    app.state.companion_db_path = tmp_path / "companion_api_test.db"
    with TestClient(app) as client:
        yield client, fake_controller


def test_companion_turn_returns_user_visible_response(companion_client):
    client, fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={
            "user_id": "demo_user",
            "user_input": "我今天不想学了，帮我开始一下",
        },
    )
    body = response.json()

    assert response.status_code == 200
    assert body == {
        "user_visible_response": "先只做一个 5 分钟的小动作：打开项目文件夹。",
        "internal_status": "dry_run_finalized",
        "final_action": "finalize",
    }
    assert fake_controller.calls[0]["user_id"] == "demo_user"
    assert fake_controller.calls[0]["user_input"] == "我今天不想学了，帮我开始一下"
    assert fake_controller.calls[0]["db_path"] is not None
    assert not Path("data/app.db").exists()


def test_companion_turn_defaults_to_demo_user_and_dry_run(companion_client):
    client, fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={"user_input": "给我一个最小动作"},
    )

    assert response.status_code == 200
    assert fake_controller.calls[0]["user_id"] == "demo_user"
    assert response.json()["internal_status"] == "dry_run_finalized"


def test_companion_turn_rejects_empty_user_input(companion_client):
    client, _fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={"user_id": "demo_user", "user_input": "   "},
    )

    assert response.status_code == 400
    assert "user_input" in response.json()["detail"]


def test_companion_turn_rejects_commit_mode(companion_client):
    client, fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={
            "user_id": "demo_user",
            "user_input": "我想继续推进项目",
            "commit_mode": "commit",
        },
    )

    assert response.status_code == 400
    assert "dry_run" in response.json()["detail"]
    assert fake_controller.calls == []
    assert not Path("data/app.db").exists()


def test_companion_turn_does_not_call_real_llm_or_write_app_db(tmp_path):
    app = create_app()
    fake_controller = FakeController()
    app.state.companion_controller = fake_controller

    with TestClient(app) as client:
        response = client.post(
            "/api/companion/turn",
            json={"user_id": "demo_user", "user_input": "帮我开始一下"},
        )

    assert response.status_code == 200
    assert len(fake_controller.calls) == 1
    assert fake_controller.calls[0]["db_path"] is not None
    assert not Path("data/app.db").exists()


def test_companion_turn_response_excludes_internal_debug_details(companion_client):
    client, _fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={"user_id": "demo_user", "user_input": "帮我开始一下"},
    )
    response_text = response.text

    assert response.status_code == 200
    for forbidden_term in FORBIDDEN_RESPONSE_TERMS:
        assert forbidden_term not in response_text


def test_companion_turn_error_path_returns_safe_response(tmp_path):
    app = create_app()
    app.state.companion_controller = FakeController(exc=RuntimeError("raw llm failure"))
    app.state.companion_db_path = tmp_path / "companion_api_error.db"

    with TestClient(app) as client:
        response = client.post(
            "/api/companion/turn",
            json={"user_id": "demo_user", "user_input": "帮我开始一下"},
        )

    body = response.json()
    assert response.status_code == 500
    assert body == {
        "user_visible_response": "本轮处理失败，请稍后再试。",
        "internal_status": "api_error",
        "final_action": "hard_fallback",
    }
    assert "raw llm failure" not in response.text
    assert not Path("data/app.db").exists()


def test_frontend_homepage_is_served():
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "长期目标陪跑 Agent" in response.text
    assert "/app.js" in response.text
    assert "/styles.css" in response.text


def test_frontend_static_assets_are_served():
    app = create_app()

    with TestClient(app) as client:
        css_response = client.get("/styles.css")
        js_response = client.get("/app.js")

    assert css_response.status_code == 200
    assert "text/css" in css_response.headers["content-type"]
    assert js_response.status_code == 200
    assert "javascript" in js_response.headers["content-type"]
    assert "/api/companion/turn" in js_response.text
    assert '"dry_run"' in js_response.text


def test_frontend_source_does_not_expose_internal_debug_fields():
    frontend_dir = Path("frontend")
    source_text = "\n".join(
        [
            (frontend_dir / "index.html").read_text(encoding="utf-8"),
            (frontend_dir / "styles.css").read_text(encoding="utf-8"),
            (frontend_dir / "app.js").read_text(encoding="utf-8"),
        ]
    )

    assert "user_visible_response" in source_text
    for forbidden_term in FRONTEND_FORBIDDEN_TERMS:
        assert forbidden_term not in source_text


def test_frontend_mount_does_not_override_companion_api(companion_client):
    client, fake_controller = companion_client

    response = client.post(
        "/api/companion/turn",
        json={"user_id": "demo_user", "user_input": "Start small."},
    )

    assert response.status_code == 200
    assert response.json()["user_visible_response"]
    assert len(fake_controller.calls) == 1
