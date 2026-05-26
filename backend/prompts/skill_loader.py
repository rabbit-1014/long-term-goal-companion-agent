from pathlib import Path

from backend.prompts.skill_registry import (
    SkillRegistryError,
    get_agent_skill_whitelist,
    get_skill_path,
)


NO_LOADED_SKILLS = "(no loaded skills)"


class SkillLoaderError(ValueError):
    pass


def load_selected_skills(
    agent_name: str,
    selected_skill_ids: list[str] | tuple[str, ...] | None = None,
    skill_paths: dict[str, str | Path] | None = None,
) -> str:
    selected_skill_ids = list(selected_skill_ids or [])
    if not selected_skill_ids:
        get_agent_skill_whitelist(agent_name)
        return NO_LOADED_SKILLS

    whitelist = set(get_agent_skill_whitelist(agent_name))
    sections = []
    for skill_id in selected_skill_ids:
        if skill_id not in whitelist:
            raise SkillLoaderError(
                f"Skill {skill_id} is not whitelisted for {agent_name}."
            )
        try:
            skill_path = get_skill_path(skill_id, skill_paths=skill_paths)
        except SkillRegistryError as exc:
            raise SkillLoaderError(str(exc)) from exc
        if not skill_path.exists():
            raise SkillLoaderError(f"Skill file does not exist: {skill_path}")
        skill_text = skill_path.read_text(encoding="utf-8")
        sections.append(f"===== skill_id: {skill_id} =====\n{skill_text}")
    return "\n\n".join(sections)

