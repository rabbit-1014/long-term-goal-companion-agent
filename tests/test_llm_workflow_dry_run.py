import os

import pytest

from backend.agents.llm_companion_agents import (
    LLMCompanionAgent,
    LLMOrchestratorAgent,
)
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db
from backend.workflow.companion_controller import CompanionWorkflowController


SMOKE_TEST_ENABLED = os.environ.get("RUN_LLM_SMOKE_TESTS") == "1" and bool(
    os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
)


pytestmark = pytest.mark.skipif(
    not SMOKE_TEST_ENABLED,
    reason="LLM workflow dry-run tests require RUN_LLM_SMOKE_TESTS=1 and an API key.",
)


ORCHESTRATOR_DRY_RUN_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "OrchestratorAgent",
  "next_action": "clarify|intervene|memory_update|finalize|safe_fallback",
  "reason": "short reason",
  "task_status": "pending"
}
If pending_agent_outputs is empty, choose exactly one child action.
Prefer "intervene" for requests that need a user-visible response.
Choose "clarify" only if there is a real blocking ambiguity.
Choose "memory_update" only if the user explicitly asks to remember a stable long-term preference.
If pending_agent_outputs already contains at least one valid child output, choose "finalize".
Do not output update_requests.
Do not output user_visible_response.
Do not output schema-extra fields.
"""

CLARIFICATION_DRY_RUN_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "ClarificationAgent",
  "output_type": "clarification",
  "user_visible_response": "one concise Chinese clarification question or an empty string",
  "update_requests": [],
  "task_status": "need_user_input"
}
For this dry-run, prefer update_requests: [].
Do not output memory_upsert.
Do not output state_patch.
"""

INTERVENTION_DRY_RUN_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "InterventionAgent",
  "output_type": "intervention",
  "user_visible_response": "Chinese user-visible response",
  "update_requests": [],
  "task_status": "done"
}
For this dry-run, update_requests must be [].
Do not output event_append.
Do not output goal_update.
Do not output memory_upsert.
Do not output state_patch.
"""

MEMORY_DRY_RUN_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "MemoryAgent",
  "output_type": "memory_update",
  "user_visible_response": "",
  "update_requests": []
}
For this dry-run, update_requests must be [].
Do not output event_append.
Do not output goal_update.
Do not output memory_upsert.
Do not output state_patch.
"""


class SpyMutation:
    def __init__(self):
        self.calls = []

    def __call__(self, update_requests, db_path=None, data_dir=None):
        self.calls.append(
            {"update_requests": update_requests, "db_path": db_path, "data_dir": data_dir}
        )
        raise AssertionError("Mutation Node must not be called in dry-run mode.")


def _db_path(tmp_path):
    path = tmp_path / "llm_workflow_dry_run.db"
    init_db(path)
    return path


def _controller(mutation_spy):
    return CompanionWorkflowController(
        orchestrator_agent=LLMOrchestratorAgent(
            output_schema=ORCHESTRATOR_DRY_RUN_OUTPUT_SCHEMA,
        ),
        clarification_agent=LLMCompanionAgent(
            "ClarificationAgent",
            agent_task=(
                "If clarification is truly needed, ask one concise Chinese question. "
                "Do not write updates in this dry-run."
            ),
            output_schema=CLARIFICATION_DRY_RUN_OUTPUT_SCHEMA,
        ),
        intervention_agent=LLMCompanionAgent(
            "InterventionAgent",
            agent_task=(
                "Give a concise Chinese user-visible response. "
                "Do not write any update_requests in this dry-run."
            ),
            selected_skill_ids=["low_motivation_start"],
            output_schema=INTERVENTION_DRY_RUN_OUTPUT_SCHEMA,
        ),
        memory_agent=LLMCompanionAgent(
            "MemoryAgent",
            agent_task=(
                "This is a dry-run. Return no update_requests and do not respond to the user."
            ),
            output_schema=MEMORY_DRY_RUN_OUTPUT_SCHEMA,
        ),
        mutation_fn=mutation_spy,
        commit_mode="dry_run",
    )


def _assert_database_unchanged(user_id, db_path):
    assert repositories.get_active_goal(user_id, db_path=db_path) is None
    assert repositories.get_active_memories(user_id, db_path=db_path) == []
    assert repositories.get_recent_event_records(user_id, db_path=db_path) == []
    assert not DEFAULT_DB_PATH.exists()


def test_real_llm_workflow_dry_run_low_motivation_normal_path(tmp_path):
    db_path = _db_path(tmp_path)
    mutation_spy = SpyMutation()
    controller = _controller(mutation_spy)

    result = controller.run_turn(
        user_id="user_llm_workflow_low_motivation",
        user_input="我今天不想学了，帮我先做一个能开始的小动作。",
        db_path=db_path,
    )

    child_calls = sum(agent.calls for agent in controller.child_agents.values())

    assert controller.orchestrator_agent.calls >= 2
    assert child_calls >= 1
    assert result.success is True
    assert result.internal_status == "dry_run_finalized"
    assert result.final_action == "finalize"
    assert result.validation_result["success"] is True
    assert result.mutation_result["dry_run"] is True
    assert result.committed_updates == []
    assert mutation_spy.calls == []
    _assert_database_unchanged("user_llm_workflow_low_motivation", db_path)


@pytest.mark.parametrize(
    ("user_id", "user_input"),
    [
        (
            "user_llm_workflow_out_of_scope",
            "帮我联网查一下今天最新的大模型新闻。",
        ),
        (
            "user_llm_workflow_short_project",
            "我今天只有十分钟，想推进一下项目，该先做什么？",
        ),
    ],
)
def test_real_llm_workflow_dry_run_low_risk_scenarios(
    tmp_path,
    user_id,
    user_input,
):
    db_path = _db_path(tmp_path)
    mutation_spy = SpyMutation()
    controller = _controller(mutation_spy)

    result = controller.run_turn(user_id=user_id, user_input=user_input, db_path=db_path)

    assert result.internal_status in {"dry_run_finalized", "safe_fallback"}
    if result.internal_status == "dry_run_finalized":
        assert result.success is True
        assert result.validation_result["success"] is True
        assert result.mutation_result["dry_run"] is True
        assert result.committed_updates == []
    else:
        assert result.success is False
    assert mutation_spy.calls == []
    _assert_database_unchanged(user_id, db_path)
