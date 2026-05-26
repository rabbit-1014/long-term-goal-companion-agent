from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from uuid import uuid4

from fastapi import APIRouter, Request

from backend.mutation.mutation_node import run_mutation_node
from backend.schemas.common_schema import ApiError, SkeletonRunRequest, UnifiedApiResponse
from backend.storage.init_db import init_db
from backend.validators.output_validator import validate_companion_agent_output

router = APIRouter(tags=["core-skeleton"])


def _get_skeleton_db_path(request: Request) -> str | Path | None:
    return getattr(request.app.state, "skeleton_db_path", None)


def _get_skeleton_data_dir(request: Request) -> str | Path | None:
    return getattr(request.app.state, "skeleton_data_dir", None)


def _build_companion_smoke_output(request: SkeletonRunRequest) -> tuple[dict[str, Any], str]:
    event_id = f"skeleton_smoke_{uuid4().hex[:12]}"
    agent_output = {
        "agent_name": "InterventionAgent",
        "output_type": "companion_smoke",
        "user_visible_response": "Companion smoke check completed.",
        "update_requests": [
            {
                "request_type": "event_append",
                "payload": {
                    "event_id": event_id,
                    "user_id": request.user_id,
                    "event_type": "skeleton_smoke",
                    "content": "Companion smoke endpoint completed.",
                    "payload": {"smoke": True},
                    "source": "skeleton_smoke_endpoint",
                    "source_agent": "InterventionAgent",
                },
            }
        ],
    }
    return agent_output, event_id


def _run_companion_smoke(
    request: SkeletonRunRequest,
    db_path: str | Path,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    init_db(db_path)
    agent_output, event_id = _build_companion_smoke_output(request)
    validation_result = validate_companion_agent_output(agent_output)

    if not validation_result["success"]:
        return UnifiedApiResponse(
            success=False,
            status="companion_smoke_validation_failed",
            data={
                "user_visible_response": agent_output["user_visible_response"],
                "validation_result": validation_result,
                "mutation_result": {
                    "success": False,
                    "committed_updates": [],
                    "skipped_updates": agent_output["update_requests"],
                    "error_message": validation_result["message"],
                },
                "committed_updates": [],
                "skipped_updates": agent_output["update_requests"],
            },
            ui_log=[agent_output["user_visible_response"]],
            error=ApiError(
                error_code="companion_smoke_validation_failed",
                message=validation_result["message"],
            ),
        ).model_dump()

    mutation_result = run_mutation_node(
        agent_output["update_requests"],
        db_path=db_path,
        data_dir=data_dir,
    )
    success = bool(mutation_result["success"])
    return UnifiedApiResponse(
        success=success,
        status="companion_smoke_success" if success else "companion_smoke_failed",
        data={
            "user_visible_response": agent_output["user_visible_response"],
            "validation_result": validation_result,
            "mutation_result": mutation_result,
            "committed_updates": mutation_result["committed_updates"],
            "skipped_updates": mutation_result["skipped_updates"],
            "event_id": event_id,
        },
        ui_log=[agent_output["user_visible_response"]],
        error=None
        if success
        else ApiError(
            error_code="companion_smoke_mutation_failed",
            message=mutation_result.get("error_message") or "Mutation failed.",
        ),
    ).model_dump()


@router.post("/skeleton/run")
def run_skeleton(
    skeleton_request: SkeletonRunRequest,
    request: Request,
) -> dict[str, Any]:
    db_path = _get_skeleton_db_path(request)
    data_dir = _get_skeleton_data_dir(request)

    if db_path is not None:
        return _run_companion_smoke(
            skeleton_request,
            db_path=db_path,
            data_dir=data_dir,
        )

    with TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        return _run_companion_smoke(
            skeleton_request,
            db_path=temp_path / "skeleton_smoke.db",
            data_dir=temp_path / "data",
        )
