from __future__ import annotations

from pathlib import Path
from typing import Any
import json
import re

from backend.prompts.prompt_loader import load_base_prompt
from backend.prompts.skill_loader import load_selected_skills
from backend.prompts.skill_registry import get_skill_directory


EMPTY_AGENT_TASK = "(empty)"
EMPTY_PENDING_AGENT_OUTPUTS = "[]"


class PromptBuilderError(ValueError):
    pass


def build_prompt(
    agent_name: str,
    companion_state: Any,
    agent_task: str | None = "",
    pending_agent_outputs: Any | None = None,
    step_budget: dict[str, Any] | None = None,
    selected_skill_ids: list[str] | tuple[str, ...] | None = None,
    output_schema: str | None = None,
    prompts_dir: str | Path | None = None,
    skill_paths: dict[str, str | Path] | None = None,
) -> str:
    base_prompt = load_base_prompt(agent_name, prompts_dir=prompts_dir)
    skill_directory = get_skill_directory(agent_name, skill_paths=skill_paths)
    loaded_skills = load_selected_skills(
        agent_name,
        selected_skill_ids=selected_skill_ids,
        skill_paths=skill_paths,
    )
    if step_budget is None:
        step_budget = build_step_budget(companion_state)

    replacements = {
        "{{companion_state}}": serialize_runtime_value(companion_state),
        "{{agent_task}}": agent_task.strip() if agent_task else EMPTY_AGENT_TASK,
        "{{skill_directory}}": skill_directory,
        "{{loaded_skills}}": loaded_skills,
        "{{output_schema}}": output_schema or get_output_schema_instruction(agent_name),
        "{{pending_agent_outputs}}": serialize_runtime_value(
            pending_agent_outputs or [],
            empty_text=EMPTY_PENDING_AGENT_OUTPUTS,
        ),
        "{{step_budget}}": serialize_runtime_value(step_budget),
    }
    return render_prompt_template(base_prompt, replacements)


def render_prompt_template(template: str, replacements: dict[str, str]) -> str:
    rendered = template
    for placeholder, value in replacements.items():
        rendered = rendered.replace(placeholder, value)
    remaining = sorted(set(re.findall(r"\{\{[^{}]+\}\}", rendered)))
    if remaining:
        raise PromptBuilderError(
            f"Prompt has unreplaced placeholder(s): {', '.join(remaining)}"
        )
    return rendered


def serialize_runtime_value(value: Any, empty_text: str | None = None) -> str:
    if value is None:
        return empty_text if empty_text is not None else "null"
    if value == "" and empty_text is not None:
        return empty_text
    if value == [] and empty_text is not None:
        return empty_text
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    elif isinstance(value, tuple):
        value = list(value)
    elif isinstance(value, list):
        value = [
            item.model_dump(mode="json") if hasattr(item, "model_dump") else item
            for item in value
        ]
    elif isinstance(value, dict):
        value = {
            key: item.model_dump(mode="json") if hasattr(item, "model_dump") else item
            for key, item in value.items()
        }
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)


def build_step_budget(companion_state: Any) -> dict[str, int]:
    orchestration_state = getattr(companion_state, "orchestration_state", None)
    step_count = getattr(orchestration_state, "step_count", 0)
    max_step_budget = getattr(orchestration_state, "max_step_budget", 4)
    return {
        "step_count": step_count,
        "max_step_budget": max_step_budget,
        "remaining_steps": max(max_step_budget - step_count, 0),
    }


def get_output_schema_instruction(agent_name: str) -> str:
    instructions = {
        "OrchestratorAgent": (
            "只返回一个符合 OrchestratorDecision 的 JSON object。\n"
            '`agent_name` 必须是 `"OrchestratorAgent"`。\n'
            '`next_action` 必须是 ["clarify", "intervene", '
            '"memory_update", "finalize", "safe_fallback"] 之一。\n'
            "`reason` 是简短系统原因，可以是 string 或 null。\n"
            "`task_status` 是简短状态标签。\n"
            "不得包含 `update_requests`。\n"
            "不得包含 `user_visible_response`。"
        ),
        "ClarificationAgent": (
            "只返回一个符合 CompanionAgentOutput 的 JSON object。\n"
            '`agent_name` 必须是 `"ClarificationAgent"`。\n'
            '`output_type` 必须是 `"clarification"`。\n'
            "`user_visible_response` 必须是 string，面向用户时应尽可能使用中文。\n"
            "`update_requests` 必须是 list。\n"
            "`update_requests` 只能包含 `event_append` 或 `goal_update`。\n"
            "禁止输出 `memory_upsert`。"
        ),
        "InterventionAgent": (
            "只返回一个符合 CompanionAgentOutput 的 JSON object。\n"
            '`agent_name` 必须是 `"InterventionAgent"`。\n'
            '`output_type` 必须是 `"intervention"`。\n'
            "`user_visible_response` 必须是给用户看的 string，应尽可能使用中文。\n"
            "`update_requests` 必须是 list。\n"
            "`update_requests` 只能包含 `event_append`。\n"
            "禁止输出 `goal_update` 和 `memory_upsert`。"
        ),
        "MemoryAgent": (
            "只返回一个符合 CompanionAgentOutput 的 JSON object。\n"
            '`agent_name` 必须是 `"MemoryAgent"`。\n'
            '`output_type` 必须是 `"memory_update"`。\n'
            "`user_visible_response` 必须是空字符串或最小空回应。\n"
            "`update_requests` 必须是 list。\n"
            "`update_requests` 只能包含 `memory_upsert`。\n"
            "禁止输出 `event_append` 和 `goal_update`。"
        ),
    }
    try:
        return instructions[agent_name]
    except KeyError as exc:
        raise PromptBuilderError(f"Unknown agent_name: {agent_name}") from exc
