from pathlib import Path
from typing import Any

from backend.logging_config import get_logger
from backend.schemas.mutation_schema import MutationResult
from backend.storage import repositories


SUPPORTED_MINIMAL_REQUEST_TYPES = {
    "event_append",
    "goal_update",
    "memory_upsert",
}


logger = get_logger(__name__)


def _as_dict(update_request: Any) -> dict[str, Any]:
    if hasattr(update_request, "model_dump"):
        return update_request.model_dump()
    return dict(update_request)


def _request_types(update_requests: list[Any]) -> list[str]:
    request_types = []
    for update_request in update_requests:
        try:
            request_types.append(str(_as_dict(update_request).get("request_type")))
        except Exception:
            request_types.append("unreadable")
    return request_types


def _require_payload_fields(payload: dict[str, Any], required_fields: list[str]) -> None:
    missing_fields = [
        field
        for field in required_fields
        if field not in payload or payload[field] is None
    ]
    if missing_fields:
        raise ValueError(f"Missing required payload fields: {', '.join(missing_fields)}")


def _reject_payload_fields(payload: dict[str, Any], rejected_fields: list[str]) -> None:
    found_fields = [field for field in rejected_fields if field in payload]
    if found_fields:
        raise ValueError(f"Unsupported payload fields: {', '.join(found_fields)}")


def _reject_unknown_payload_fields(
    payload: dict[str, Any], allowed_fields: set[str]
) -> None:
    unknown_fields = sorted(set(payload) - allowed_fields)
    if unknown_fields:
        raise ValueError(f"Unsupported payload fields: {', '.join(unknown_fields)}")


def run_mutation(update_requests: list[dict]) -> dict:
    """Skeleton compatibility entrypoint without direct SQLite writes."""
    return {
        "success": True,
        "committed_updates": [
            update_request["request_type"] for update_request in update_requests
        ],
        "skipped_updates": [],
    }


def run_mutation_node(
    update_requests: list[dict[str, Any]],
    db_path: str | Path | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run the minimal Mutation Node for supported structured update requests."""
    committed_updates: list[str] = []
    skipped_updates: list[str] = []
    logger.info("mutation started request_types=%s", _request_types(update_requests))

    for update_request in update_requests:
        try:
            result = dispatch_update_request(
                update_request,
                db_path=db_path,
                data_dir=data_dir,
            )
            committed_updates.extend(result["committed_updates"])
            skipped_updates.extend(result["skipped_updates"])
        except Exception as exc:
            logger.error(
                "mutation failed request_type=%s error_type=%s committed_count=%s",
                _as_dict(update_request).get("request_type"),
                type(exc).__name__,
                len(committed_updates),
            )
            return MutationResult(
                success=False,
                committed_updates=committed_updates,
                skipped_updates=skipped_updates,
                error_message=str(exc),
            ).model_dump()

    logger.info(
        "mutation success committed_updates=%s skipped_updates=%s",
        committed_updates,
        skipped_updates,
    )
    return MutationResult(
        success=True,
        committed_updates=committed_updates,
        skipped_updates=skipped_updates,
        error_message=None,
    ).model_dump()


def dispatch_update_request(
    update_request: dict[str, Any],
    db_path: str | Path | None = None,
    data_dir: str | Path | None = None,
) -> dict[str, list[str]]:
    """Dispatch UpdateRequest to the minimal supported handler."""
    update_request = _as_dict(update_request)
    request_type = update_request.get("request_type")
    payload = update_request.get("payload", {})

    if request_type == "event_append":
        return handle_event_append(payload, db_path=db_path)

    if request_type == "memory_upsert":
        return handle_memory_upsert(payload, db_path=db_path)

    if request_type == "goal_update":
        return handle_goal_update(payload, db_path=db_path)

    return {
        "committed_updates": [],
        "skipped_updates": [f"unsupported_request_type:{request_type}"],
    }


def handle_event_append(
    payload: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, list[str]]:
    """Handle event_append by writing an event_records row."""
    _reject_payload_fields(payload, ["summary", "metadata"])
    _require_payload_fields(payload, ["user_id", "event_type", "content"])

    repositories.append_event_record(
        event_id=payload.get("event_id"),
        user_id=payload["user_id"],
        goal_id=payload.get("goal_id"),
        event_type=payload["event_type"],
        content=payload["content"],
        payload=payload.get("payload", {}),
        source=payload.get("source"),
        source_agent=payload.get("source_agent"),
        created_at=payload.get("created_at"),
        db_path=db_path,
    )
    return {"committed_updates": ["event_appended"], "skipped_updates": []}


def handle_memory_upsert(
    payload: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, list[str]]:
    """Handle memory_upsert by writing a candidate or active memory row."""
    _reject_payload_fields(payload, ["conditions"])
    _require_payload_fields(
        payload,
        ["user_id", "memory_type", "content", "evidence", "source"],
    )

    repositories.upsert_memory(
        user_id=payload["user_id"],
        memory_type=payload["memory_type"],
        content=payload["content"],
        evidence=payload["evidence"],
        source=payload["source"],
        memory_id=payload.get("memory_id"),
        goal_id=payload.get("goal_id"),
        condition_text=payload.get("condition_text"),
        confidence=payload.get("confidence", 0.5),
        status=payload.get("status", "candidate"),
        created_at=payload.get("created_at"),
        updated_at=payload.get("updated_at"),
        db_path=db_path,
    )
    return {"committed_updates": ["memory_upserted"], "skipped_updates": []}


def handle_goal_update(
    payload: dict[str, Any],
    db_path: str | Path | None = None,
) -> dict[str, list[str]]:
    """Handle goal_update by replacing the user's current goal snapshot."""
    _reject_unknown_payload_fields(
        payload,
        {
            "user_id",
            "current_goal_snapshot",
            "evidence",
            "source",
            "goal_id",
            "updated_at",
        },
    )
    _require_payload_fields(
        payload,
        ["user_id", "current_goal_snapshot", "evidence", "source"],
    )
    if not isinstance(payload["current_goal_snapshot"], dict):
        raise ValueError("goal_update payload current_goal_snapshot must be a dict")
    if not isinstance(payload["evidence"], (dict, list)):
        raise ValueError("goal_update payload evidence must be a dict or list")

    repositories.replace_current_goal_snapshot(
        user_id=payload["user_id"],
        current_goal_snapshot=payload["current_goal_snapshot"],
        evidence=payload["evidence"],
        source=payload["source"],
        goal_id=payload.get("goal_id"),
        updated_at=payload.get("updated_at"),
        db_path=db_path,
    )
    return {"committed_updates": ["goal_updated"], "skipped_updates": []}
