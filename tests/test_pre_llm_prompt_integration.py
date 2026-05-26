import pytest

from backend.context_loader import load_companion_state
from backend.prompts.prompt_builder import build_prompt
from backend.prompts.prompt_loader import load_base_prompt
from backend.prompts.skill_loader import SkillLoaderError, load_selected_skills
from backend.prompts.skill_registry import (
    get_agent_skill_whitelist,
    get_skill_directory,
    get_skill_directory_entries,
)
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db


AGENT_NAMES = [
    "OrchestratorAgent",
    "ClarificationAgent",
    "InterventionAgent",
    "MemoryAgent",
]


def _db_path(tmp_path):
    db_path = tmp_path / "pre_llm_integration_test.db"
    init_db(db_path)
    return db_path


def _assert_no_unreplaced_placeholders(prompt: str) -> None:
    assert "{{" not in prompt
    assert "}}" not in prompt


def test_prompt_assets_are_ready_for_pre_llm_prompt_building():
    prompts = {agent_name: load_base_prompt(agent_name) for agent_name in AGENT_NAMES}

    for prompt in prompts.values():
        assert prompt.strip()
        assert "state_patch" not in prompt

    assert '`output_type` 必须是 `"clarification"`' in prompts["ClarificationAgent"]
    assert '`output_type` 必须是 `"intervention"`' in prompts["InterventionAgent"]
    assert '`output_type` 必须是 `"memory_update"`' in prompts["MemoryAgent"]

    memory_prompt = prompts["MemoryAgent"]
    assert "`confidence` 必须是 0.0 到 1.0 之间的数字。" in memory_prompt
    assert "用户目前主要目标是准备实习面试" not in memory_prompt
    for legacy_confidence_token in ["`high`", "`medium`", "`low`"]:
        assert legacy_confidence_token not in memory_prompt


def test_skill_assets_and_whitelists_are_ready_for_pre_llm_prompt_building():
    assert get_agent_skill_whitelist("OrchestratorAgent") == (
        "multi_intent_routing",
        "clarification_threshold",
        "out_of_scope_handling",
        "finalize_and_fallback_judgment",
    )
    assert get_agent_skill_whitelist("InterventionAgent") == (
        "learning_practice_feedback",
        "low_motivation_start",
        "emotional_stabilization",
        "review_adjustment",
    )
    assert get_skill_directory("ClarificationAgent") == "(no available skills)"
    assert get_skill_directory("MemoryAgent") == "(no available skills)"

    orchestrator_directory = get_skill_directory("OrchestratorAgent")
    assert "skill_id: multi_intent_routing" in orchestrator_directory
    assert "skill_id: learning_practice_feedback" not in orchestrator_directory
    assert "README" not in orchestrator_directory

    intervention_directory = get_skill_directory("InterventionAgent")
    assert "skill_id: learning_practice_feedback" in intervention_directory
    assert "skill_id: multi_intent_routing" not in intervention_directory

    for agent_name in ["OrchestratorAgent", "InterventionAgent"]:
        for entry in get_skill_directory_entries(agent_name):
            assert entry["skill_id"]
            assert entry["for_agent"].startswith(agent_name)
            assert entry["summary"]

    with pytest.raises(SkillLoaderError):
        load_selected_skills("OrchestratorAgent", ["learning_practice_feedback"])

    assert load_selected_skills("InterventionAgent", []) == "(no loaded skills)"
    loaded_skill = load_selected_skills("InterventionAgent", ["low_motivation_start"])
    assert "===== skill_id: low_motivation_start =====" in loaded_skill
    assert "===== skill_id: learning_practice_feedback =====" not in loaded_skill


def test_prompt_builder_constructs_all_agent_prompts_without_model_calls(tmp_path):
    db_path = _db_path(tmp_path)
    state = load_companion_state(
        user_id="user_prompt",
        user_input="I want one gentle next step.",
        db_path=db_path,
    )

    orchestrator_prompt = build_prompt(
        agent_name="OrchestratorAgent",
        companion_state=state,
        pending_agent_outputs=[],
        step_budget={"step_count": 1, "max_step_budget": 4, "remaining_steps": 3},
        selected_skill_ids=["multi_intent_routing"],
    )
    clarification_prompt = build_prompt(
        agent_name="ClarificationAgent",
        companion_state=state,
        agent_task=None,
    )
    intervention_prompt = build_prompt(
        agent_name="InterventionAgent",
        companion_state=state,
        agent_task="Give a low-pressure next step.",
        selected_skill_ids=["low_motivation_start"],
    )
    memory_prompt = build_prompt(
        agent_name="MemoryAgent",
        companion_state=state,
        agent_task="",
    )

    for prompt in [
        orchestrator_prompt,
        clarification_prompt,
        intervention_prompt,
        memory_prompt,
    ]:
        _assert_no_unreplaced_placeholders(prompt)
        assert "只返回一个" in prompt
        assert "`agent_name`" in prompt
        assert '"user_id": "user_prompt"' in prompt
        assert "CompanionState(" not in prompt

    assert "<pending_agent_outputs>\n[]\n</pending_agent_outputs>" in orchestrator_prompt
    assert '"remaining_steps": 3' in orchestrator_prompt
    assert "skill_id: multi_intent_routing" in orchestrator_prompt
    assert "===== skill_id: multi_intent_routing =====" in orchestrator_prompt
    assert "learning_practice_feedback" not in orchestrator_prompt

    assert "<agent_task>\n(empty)\n</agent_task>" in clarification_prompt
    assert "(no available skills)" in clarification_prompt
    assert "(no loaded skills)" in clarification_prompt
    assert '`output_type` 必须是 `"clarification"`' in clarification_prompt

    assert "Give a low-pressure next step." in intervention_prompt
    assert "skill_id: low_motivation_start" in intervention_prompt
    assert "===== skill_id: low_motivation_start =====" in intervention_prompt
    assert "multi_intent_routing" not in intervention_prompt
    assert '`output_type` 必须是 `"intervention"`' in intervention_prompt

    assert "<agent_task>\n(empty)\n</agent_task>" in memory_prompt
    assert "(no available skills)" in memory_prompt
    assert "(no loaded skills)" in memory_prompt
    assert '`output_type` 必须是 `"memory_update"`' in memory_prompt


def test_context_loader_and_prompt_builder_dry_run_is_read_only(tmp_path):
    db_path = _db_path(tmp_path)
    if DEFAULT_DB_PATH.exists():
        raise AssertionError("data/app.db exists before pre-LLM dry run")

    repositories.replace_current_goal_snapshot(
        user_id="user_dry_run",
        current_goal_snapshot={"target": "write one calm paragraph weekly"},
        evidence={"message_id": "msg_goal"},
        source="ClarificationAgent",
        updated_at="2026-05-26T00:00:00+00:00",
        db_path=db_path,
    )
    repositories.upsert_memory(
        user_id="user_dry_run",
        memory_type="interaction_preference",
        content="User prefers concise next actions.",
        evidence={"event_id": "event_memory"},
        source="MemoryAgent",
        status="active",
        confidence=0.8,
        db_path=db_path,
    )
    repositories.append_event_record(
        user_id="user_dry_run",
        event_id="event_recent",
        event_type="user_message",
        content="I want one gentle next step.",
        db_path=db_path,
    )

    before_goal = repositories.get_active_goal("user_dry_run", db_path=db_path)
    before_memories = repositories.get_active_memories("user_dry_run", db_path=db_path)
    before_events = repositories.get_recent_event_records("user_dry_run", db_path=db_path)

    state = load_companion_state(
        user_id="user_dry_run",
        user_input="I want one gentle next step.",
        db_path=db_path,
    )
    orchestrator_prompt = build_prompt(
        agent_name="OrchestratorAgent",
        companion_state=state,
        pending_agent_outputs=[],
        selected_skill_ids=["multi_intent_routing"],
    )
    intervention_prompt = build_prompt(
        agent_name="InterventionAgent",
        companion_state=state,
        agent_task="Help the user start gently.",
        selected_skill_ids=["low_motivation_start"],
    )

    assert "I want one gentle next step." in orchestrator_prompt
    assert "write one calm paragraph weekly" in orchestrator_prompt
    assert "User prefers concise next actions." in orchestrator_prompt
    assert "Help the user start gently." in intervention_prompt
    assert "===== skill_id: low_motivation_start =====" in intervention_prompt

    assert repositories.get_active_goal("user_dry_run", db_path=db_path) == before_goal
    assert (
        repositories.get_active_memories("user_dry_run", db_path=db_path)
        == before_memories
    )
    assert (
        repositories.get_recent_event_records("user_dry_run", db_path=db_path)
        == before_events
    )
    assert not DEFAULT_DB_PATH.exists()
