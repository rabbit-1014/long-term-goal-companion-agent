import pytest

from backend.prompts.prompt_builder import (
    PromptBuilderError,
    build_prompt,
    render_prompt_template,
    serialize_runtime_value,
)
from backend.schemas.companion_schema import (
    CompanionAgentOutput,
    CompanionState,
    CompanionUserInput,
)


def _state() -> CompanionState:
    return CompanionState(
        user_input=CompanionUserInput(
            user_id="user_001",
            message="I want a tiny next step.",
        )
    )


def test_build_orchestrator_prompt_injects_runtime_blocks_and_selected_skill():
    prompt = build_prompt(
        agent_name="OrchestratorAgent",
        companion_state=_state(),
        pending_agent_outputs=[
            CompanionAgentOutput(
                agent_name="InterventionAgent",
                output_type="fake_intervention",
                user_visible_response="Try one sentence.",
            )
        ],
        step_budget={"step_count": 1, "max_step_budget": 4, "remaining_steps": 3},
        selected_skill_ids=["multi_intent_routing"],
    )

    assert "{{" not in prompt
    assert "}}" not in prompt
    assert '"user_id": "user_001"' in prompt
    assert '"remaining_steps": 3' in prompt
    assert "Try one sentence." in prompt
    assert "skill_id: multi_intent_routing" in prompt
    assert "===== skill_id: multi_intent_routing =====" in prompt
    assert "===== skill_id: clarification_threshold =====" not in prompt
    assert "只返回一个符合 OrchestratorDecision 的 JSON object。" in prompt
    assert "CompanionState(" not in prompt


def test_build_clarification_prompt_without_skills_is_valid():
    prompt = build_prompt(
        agent_name="ClarificationAgent",
        companion_state=_state(),
        agent_task="Clarify the current goal if needed.",
    )

    assert "{{" not in prompt
    assert "Clarify the current goal if needed." in prompt
    assert "(no available skills)" in prompt
    assert "(no loaded skills)" in prompt
    assert '`agent_name` 必须是 `"ClarificationAgent"`。' in prompt
    assert '`output_type` 必须是 `"clarification"`。' in prompt


def test_build_intervention_prompt_uses_intervention_directory_and_selected_skill():
    prompt = build_prompt(
        agent_name="InterventionAgent",
        companion_state=_state(),
        agent_task="Help the user start gently.",
        selected_skill_ids=["low_motivation_start"],
    )

    assert "{{" not in prompt
    assert "skill_id: low_motivation_start" in prompt
    assert "===== skill_id: low_motivation_start =====" in prompt
    assert "multi_intent_routing" not in prompt
    assert "===== skill_id: learning_practice_feedback =====" not in prompt
    assert '`agent_name` 必须是 `"InterventionAgent"`。' in prompt
    assert '`output_type` 必须是 `"intervention"`。' in prompt


def test_build_memory_prompt_without_skills_is_valid():
    prompt = build_prompt(
        agent_name="MemoryAgent",
        companion_state=_state(),
        agent_task=None,
    )

    assert "{{" not in prompt
    assert "(empty)" in prompt
    assert "(no available skills)" in prompt
    assert "(no loaded skills)" in prompt
    assert '`agent_name` 必须是 `"MemoryAgent"`。' in prompt
    assert '`output_type` 必须是 `"memory_update"`。' in prompt


def test_prompt_builder_rejects_non_whitelisted_skill():
    with pytest.raises(ValueError):
        build_prompt(
            agent_name="MemoryAgent",
            companion_state=_state(),
            selected_skill_ids=["multi_intent_routing"],
        )


def test_output_schema_can_be_overridden():
    prompt = build_prompt(
        agent_name="InterventionAgent",
        companion_state=_state(),
        output_schema="CUSTOM OUTPUT SCHEMA",
    )

    assert "CUSTOM OUTPUT SCHEMA" in prompt


def test_runtime_serialization_uses_stable_json_not_python_repr():
    serialized = serialize_runtime_value(_state())

    assert '"message": "I want a tiny next step."' in serialized
    assert '"user_id": "user_001"' in serialized
    assert "CompanionState(" not in serialized
    assert serialized.index('"loaded_context"') < serialized.index('"user_input"')


def test_render_prompt_template_rejects_unreplaced_placeholders():
    with pytest.raises(PromptBuilderError):
        render_prompt_template("hello {{missing}}", {})
