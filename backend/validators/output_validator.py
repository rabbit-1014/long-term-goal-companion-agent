from typing import Any

from pydantic import ValidationError

from backend.schemas.companion_schema import CompanionAgentOutput


DIRECT_WRITE_MARKERS = {
    "database_write",
    "direct_database_write",
    "direct_write",
    "sql",
    "write_db",
}

COMPANION_ALLOWED_REQUEST_TYPES: set[str] = {
    "event_append",
    "memory_upsert",
    "goal_update",
}

COMPANION_ALLOWED_REQUEST_TYPES_BY_AGENT: dict[str, set[str]] = {
    "MemoryAgent": {"memory_upsert"},
    "InterventionAgent": {"event_append"},
    "ClarificationAgent": {"event_append", "goal_update"},
    "OrchestratorAgent": set(),
}

COMPANION_FORBIDDEN_MEMORY_MARKERS = {
    "memory_signal",
    "memory_candidate",
    "memory_suggestion",
}


def _new_result() -> dict[str, Any]:
    return {
        "success": True,
        "errors": [],
        "warnings": [],
        "skipped_checks": [],
        "requires_memory_upsert": False,
        "message": "Agent output validation passed.",
    }


def _finalize_result(result: dict[str, Any]) -> dict[str, Any]:
    result["success"] = not result["errors"]
    if result["success"]:
        result["message"] = "Agent output validation passed."
    else:
        result["message"] = "; ".join(result["errors"])
    return result


def _get_state_value(state: dict[str, Any] | None, section: str, key: str) -> Any:
    if not state:
        return None
    section_value = state.get(section, {})
    if not isinstance(section_value, dict):
        return None
    return section_value.get(key)


def _get_selected_agent(state: dict[str, Any] | None) -> str | None:
    route_decision = _get_state_value(state, "orchestration_context", "route_decision")
    if not isinstance(route_decision, dict):
        return None
    selected_agent = route_decision.get("selected_agent")
    if isinstance(selected_agent, str):
        return selected_agent
    return None


def _collect_direct_write_markers(value: Any, path: str = "agent_output") -> list[str]:
    if isinstance(value, dict):
        markers = []
        for key, nested_value in value.items():
            key_text = str(key).lower()
            key_path = f"{path}.{key}"
            if key_text in DIRECT_WRITE_MARKERS:
                markers.append(key_path)
            if "write_db" in key_text or "direct_write" in key_text:
                markers.append(key_path)
            markers.extend(_collect_direct_write_markers(nested_value, key_path))
        return markers

    if isinstance(value, list):
        markers = []
        for index, nested_value in enumerate(value):
            markers.extend(
                _collect_direct_write_markers(nested_value, f"{path}[{index}]")
            )
        return markers

    return []


def _collect_forbidden_memory_markers(
    value: Any, path: str = "agent_output"
) -> list[str]:
    if isinstance(value, dict):
        markers = []
        for key, nested_value in value.items():
            key_text = str(key).lower()
            key_path = f"{path}.{key}"
            if key_text in COMPANION_FORBIDDEN_MEMORY_MARKERS:
                markers.append(key_path)
            markers.extend(_collect_forbidden_memory_markers(nested_value, key_path))
        return markers

    if isinstance(value, list):
        markers = []
        for index, nested_value in enumerate(value):
            markers.extend(
                _collect_forbidden_memory_markers(
                    nested_value, f"{path}[{index}]"
                )
            )
        return markers

    return []


def validate_companion_agent_output(
    agent_output: dict[str, Any], state: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Validate Companion AgentOutput as the only current UpdateRequest gate."""
    result = _new_result()

    try:
        parsed_output = CompanionAgentOutput.model_validate(agent_output)
    except ValidationError as exc:
        result["errors"].append(
            "CompanionAgentOutput schema validation failed: " + str(exc)
        )
        return _finalize_result(result)

    for update_request in parsed_output.update_requests:
        if update_request.request_type not in COMPANION_ALLOWED_REQUEST_TYPES:
            result["errors"].append(
                f"Unknown companion request_type: {update_request.request_type}."
            )

    allowed_request_types = COMPANION_ALLOWED_REQUEST_TYPES_BY_AGENT.get(
        parsed_output.agent_name
    )
    if allowed_request_types is None:
        result["errors"].append(
            f"Unknown companion agent for request permission: {parsed_output.agent_name}."
        )
    else:
        for update_request in parsed_output.update_requests:
            if update_request.request_type not in allowed_request_types:
                result["errors"].append(
                    f"{parsed_output.agent_name} cannot emit request_type "
                    f"{update_request.request_type}."
                )

    selected_agent = _get_selected_agent(state)
    if selected_agent and selected_agent != parsed_output.agent_name:
        result["errors"].append(
            f"selected_agent {selected_agent} does not match agent_name "
            f"{parsed_output.agent_name}."
        )

    parsed_dump = parsed_output.model_dump()
    direct_write_markers = _collect_direct_write_markers(
        parsed_dump,
        path="companion_agent_output",
    )
    if direct_write_markers:
        result["errors"].append(
            "Possible direct database write markers found: "
            + ", ".join(direct_write_markers)
        )

    forbidden_memory_markers = _collect_forbidden_memory_markers(
        parsed_dump,
        path="companion_agent_output",
    )
    if forbidden_memory_markers:
        result["errors"].append(
            "Memory suggestion markers are not allowed in companion agent output: "
            + ", ".join(forbidden_memory_markers)
        )

    return _finalize_result(result)
