from pathlib import Path
import re


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SKILLS_DIR = PROJECT_ROOT / "docs" / "skills"


AGENT_SKILL_WHITELIST = {
    "OrchestratorAgent": (
        "multi_intent_routing",
        "clarification_threshold",
        "out_of_scope_handling",
        "finalize_and_fallback_judgment",
    ),
    "InterventionAgent": (
        "learning_practice_feedback",
        "low_motivation_start",
        "emotional_stabilization",
        "review_adjustment",
    ),
    "ClarificationAgent": (),
    "MemoryAgent": (),
}


DEFAULT_SKILL_PATHS = {
    "multi_intent_routing": DEFAULT_SKILLS_DIR
    / "orchestrator"
    / "multi_intent_routing.md",
    "clarification_threshold": DEFAULT_SKILLS_DIR
    / "orchestrator"
    / "clarification_threshold.md",
    "out_of_scope_handling": DEFAULT_SKILLS_DIR
    / "orchestrator"
    / "out_of_scope_handling.md",
    "finalize_and_fallback_judgment": DEFAULT_SKILLS_DIR
    / "orchestrator"
    / "finalize_and_fallback_judgment.md",
    "learning_practice_feedback": DEFAULT_SKILLS_DIR
    / "intervention"
    / "learning_practice_feedback.md",
    "low_motivation_start": DEFAULT_SKILLS_DIR
    / "intervention"
    / "low_motivation_start.md",
    "emotional_stabilization": DEFAULT_SKILLS_DIR
    / "intervention"
    / "emotional_stabilization.md",
    "review_adjustment": DEFAULT_SKILLS_DIR
    / "intervention"
    / "review_adjustment.md",
}


class SkillRegistryError(ValueError):
    pass


def get_agent_skill_whitelist(agent_name: str) -> tuple[str, ...]:
    try:
        return AGENT_SKILL_WHITELIST[agent_name]
    except KeyError as exc:
        raise SkillRegistryError(f"Unknown agent_name: {agent_name}") from exc


def get_skill_path(
    skill_id: str,
    skill_paths: dict[str, str | Path] | None = None,
) -> Path:
    paths = skill_paths or DEFAULT_SKILL_PATHS
    try:
        return Path(paths[skill_id])
    except KeyError as exc:
        raise SkillRegistryError(f"Unknown skill_id: {skill_id}") from exc


def parse_skill_directory_entry(markdown_text: str, source: str = "") -> dict[str, str]:
    lines = markdown_text.splitlines()
    entry = {
        "skill_id": _extract_scalar_field(lines, "skill_id"),
        "for_agent": _extract_scalar_field(lines, "for_agent"),
        "summary": _extract_block_field(lines, "summary"),
    }
    missing = [field for field, value in entry.items() if not value]
    if missing:
        source_text = f" in {source}" if source else ""
        raise SkillRegistryError(
            f"Missing skill directory field(s){source_text}: {', '.join(missing)}"
        )
    return entry


def get_skill_directory_entries(
    agent_name: str,
    skill_paths: dict[str, str | Path] | None = None,
) -> list[dict[str, str]]:
    entries = []
    for skill_id in get_agent_skill_whitelist(agent_name):
        skill_path = get_skill_path(skill_id, skill_paths=skill_paths)
        if not skill_path.exists():
            raise SkillRegistryError(f"Skill file does not exist: {skill_path}")
        entry = parse_skill_directory_entry(
            skill_path.read_text(encoding="utf-8"),
            source=str(skill_path),
        )
        if entry["skill_id"] != skill_id:
            raise SkillRegistryError(
                f"Skill file {skill_path} declares skill_id={entry['skill_id']}, "
                f"expected {skill_id}."
            )
        if not entry["for_agent"].startswith(agent_name):
            raise SkillRegistryError(
                f"Skill file {skill_path} declares for_agent={entry['for_agent']}, "
                f"expected it to start with {agent_name}."
            )
        entries.append(entry)
    return entries


def get_skill_directory(
    agent_name: str,
    skill_paths: dict[str, str | Path] | None = None,
) -> str:
    entries = get_skill_directory_entries(agent_name, skill_paths=skill_paths)
    if not entries:
        return "(no available skills)"
    return "\n\n".join(_format_skill_directory_entry(entry) for entry in entries)


def _format_skill_directory_entry(entry: dict[str, str]) -> str:
    return (
        "```text\n"
        f"skill_id: {entry['skill_id']}\n"
        f"for_agent: {entry['for_agent']}\n"
        "summary:\n"
        f"{entry['summary']}\n"
        "```"
    )


def _extract_scalar_field(lines: list[str], field_name: str) -> str:
    prefix = f"{field_name}:"
    for line in lines:
        stripped = line.strip()
        if stripped.startswith(prefix):
            return stripped.removeprefix(prefix).strip()
    return ""


def _extract_block_field(lines: list[str], field_name: str) -> str:
    prefix = f"{field_name}:"
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped.startswith(prefix):
            continue
        inline_value = stripped.removeprefix(prefix).strip()
        if inline_value:
            return inline_value
        collected = []
        for next_line in lines[index + 1 :]:
            next_stripped = next_line.strip()
            if not next_stripped:
                break
            if next_stripped == "```":
                break
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*:", next_stripped):
                break
            collected.append(next_stripped)
        return " ".join(collected).strip()
    return ""
