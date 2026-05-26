import pytest

from backend.prompts.skill_loader import SkillLoaderError, load_selected_skills
from backend.prompts.skill_registry import (
    DEFAULT_SKILL_PATHS,
    SkillRegistryError,
    get_agent_skill_whitelist,
    get_skill_directory,
    parse_skill_directory_entry,
)


def test_orchestrator_whitelist_contains_only_orchestrator_skills():
    assert get_agent_skill_whitelist("OrchestratorAgent") == (
        "multi_intent_routing",
        "clarification_threshold",
        "out_of_scope_handling",
        "finalize_and_fallback_judgment",
    )
    assert "README" not in get_agent_skill_whitelist("OrchestratorAgent")
    assert "learning_practice_feedback" not in get_agent_skill_whitelist(
        "OrchestratorAgent"
    )


def test_intervention_whitelist_contains_only_intervention_skills():
    assert get_agent_skill_whitelist("InterventionAgent") == (
        "learning_practice_feedback",
        "low_motivation_start",
        "emotional_stabilization",
        "review_adjustment",
    )
    assert "multi_intent_routing" not in get_agent_skill_whitelist(
        "InterventionAgent"
    )


@pytest.mark.parametrize("agent_name", ["ClarificationAgent", "MemoryAgent"])
def test_agents_without_skills_have_empty_whitelist_and_directory(agent_name):
    assert get_agent_skill_whitelist(agent_name) == ()
    assert get_skill_directory(agent_name) == "(no available skills)"


def test_skill_directory_contains_required_entry_fields():
    directory = get_skill_directory("OrchestratorAgent")

    assert "skill_id: multi_intent_routing" in directory
    assert "for_agent: OrchestratorAgent" in directory
    assert "summary:" in directory
    assert "learning_practice_feedback" not in directory


def test_missing_directory_entry_field_is_rejected():
    malformed_markdown = """
```text
skill_id: broken_skill
summary:
This file is missing for_agent.
```
"""

    with pytest.raises(SkillRegistryError):
        parse_skill_directory_entry(malformed_markdown, source="broken.md")


def test_skill_directory_rejects_for_agent_mismatch(tmp_path):
    mismatched_skill = tmp_path / "multi_intent_routing.md"
    mismatched_skill.write_text(
        """
```text
skill_id: multi_intent_routing
for_agent: InterventionAgent（干预智能体）
summary:
This skill declares the wrong agent.
```
""",
        encoding="utf-8",
    )

    with pytest.raises(SkillRegistryError):
        get_skill_directory(
            "OrchestratorAgent",
            skill_paths={"multi_intent_routing": mismatched_skill},
        )


def test_non_whitelisted_skill_is_rejected():
    with pytest.raises(SkillLoaderError):
        load_selected_skills("OrchestratorAgent", ["learning_practice_feedback"])


def test_missing_skill_file_is_rejected(tmp_path):
    skill_paths = dict(DEFAULT_SKILL_PATHS)
    skill_paths["multi_intent_routing"] = tmp_path / "missing_skill.md"

    with pytest.raises(SkillLoaderError):
        load_selected_skills(
            "OrchestratorAgent",
            ["multi_intent_routing"],
            skill_paths=skill_paths,
        )


def test_empty_selected_skill_ids_returns_empty_loaded_skills():
    assert load_selected_skills("OrchestratorAgent", []) == "(no loaded skills)"


def test_loaded_skills_include_only_selected_skills():
    loaded_skills = load_selected_skills(
        "OrchestratorAgent",
        ["multi_intent_routing"],
    )

    assert "===== skill_id: multi_intent_routing =====" in loaded_skills
    assert "Skill：multi_intent_routing" in loaded_skills
    assert "===== skill_id: clarification_threshold =====" not in loaded_skills


def test_multiple_loaded_skills_keep_input_order():
    loaded_skills = load_selected_skills(
        "OrchestratorAgent",
        ["out_of_scope_handling", "multi_intent_routing"],
    )

    assert loaded_skills.index("===== skill_id: out_of_scope_handling =====") < (
        loaded_skills.index("===== skill_id: multi_intent_routing =====")
    )
