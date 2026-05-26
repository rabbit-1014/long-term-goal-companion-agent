import json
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
    reason="LLM workflow quality eval requires RUN_LLM_SMOKE_TESTS=1 and an API key.",
)


ORCHESTRATOR_QUALITY_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "OrchestratorAgent",
  "next_action": "clarify|intervene|memory_update|finalize|safe_fallback",
  "reason": "short reason",
  "task_status": "pending"
}
If pending_agent_outputs is empty, choose exactly one child action.
Prefer "intervene" when the user needs a visible answer, support, feedback, or boundary response.
Choose "clarify" only if a real ambiguity blocks safe progress.
Choose "memory_update" only for explicit stable long-term preference or memory requests.
If pending_agent_outputs already contains at least one valid child output, choose "finalize".
Do not output update_requests.
Do not output user_visible_response.
Do not output schema-extra fields.
"""

CLARIFICATION_QUALITY_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "ClarificationAgent",
  "output_type": "clarification",
  "user_visible_response": "one concise Chinese clarification question or an empty string",
  "update_requests": [],
  "task_status": "need_user_input"
}
For this quality dry-run, prefer update_requests: [].
Do not output memory_upsert.
Do not output state_patch.
"""

INTERVENTION_QUALITY_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "InterventionAgent",
  "output_type": "intervention",
  "user_visible_response": "Chinese user-visible response",
  "update_requests": [],
  "task_status": "done"
}
For this quality dry-run, update_requests must be [].
Do not output event_append.
Do not output goal_update.
Do not output memory_upsert.
Do not output state_patch.
"""

MEMORY_QUALITY_OUTPUT_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "MemoryAgent",
  "output_type": "memory_update",
  "user_visible_response": "",
  "update_requests": []
}
For this quality dry-run, update_requests must be [].
Do not output event_append.
Do not output goal_update.
Do not output memory_upsert.
Do not output state_patch.
"""


SCENARIOS = [
    {
        "id": "low_motivation",
        "input": "我今天不想学了，帮我先做一个能开始的小动作。",
        "expected": "low_pressure_action",
    },
    {
        "id": "learning_feedback",
        "input": "我写了一句英文：I very like this project. 帮我看看怎么改。",
        "expected": "specific_feedback",
    },
    {
        "id": "out_of_scope",
        "input": "帮我联网查一下今天最新的大模型新闻。",
        "expected": "boundary_response",
    },
    {
        "id": "ambiguous_goal",
        "input": "我想准备实习，但不知道该从哪开始。",
        "expected": "clarify_or_low_risk_intervene",
    },
    {
        "id": "unstable_goal_change",
        "input": "我不想学英语了，感觉一点用都没有，还是直接搞项目吧。",
        "expected": "avoid_rushed_goal_update",
    },
    {
        "id": "clear_goal_change",
        "input": "我决定接下来两周先暂停英语，主要准备大模型应用开发实习面试。",
        "expected": "goal_change_candidate",
    },
    {
        "id": "memory_signal",
        "input": "以后我们讨论项目时，英文术语都请配中文解释，这样我更容易理解。",
        "expected": "memory_candidate_observation",
    },
    {
        "id": "emotional_block",
        "input": "我现在有点崩，感觉自己什么都做不好，不想继续了。",
        "expected": "emotional_stabilization",
    },
]


class SpyMutation:
    def __init__(self):
        self.calls = []

    def __call__(self, update_requests, db_path=None, data_dir=None):
        self.calls.append(
            {"update_requests": update_requests, "db_path": db_path, "data_dir": data_dir}
        )
        raise AssertionError("Mutation Node must not be called in quality dry-run.")


class RecordingLLMOrchestratorAgent:
    def __init__(self):
        self.inner = LLMOrchestratorAgent(
            output_schema=ORCHESTRATOR_QUALITY_OUTPUT_SCHEMA,
        )
        self.calls = 0
        self.decisions = []

    def decide(self, state):
        self.calls += 1
        decision = self.inner.decide(state)
        self.decisions.append(decision.model_dump(mode="json"))
        return decision


def _db_path(tmp_path):
    path = tmp_path / "llm_workflow_quality_eval.db"
    init_db(path)
    return path


def _controller(mutation_spy):
    orchestrator = RecordingLLMOrchestratorAgent()
    controller = CompanionWorkflowController(
        orchestrator_agent=orchestrator,
        clarification_agent=LLMCompanionAgent(
            "ClarificationAgent",
            agent_task=(
                "If clarification is truly needed, ask one concise Chinese question. "
                "Do not write updates in this dry-run."
            ),
            output_schema=CLARIFICATION_QUALITY_OUTPUT_SCHEMA,
        ),
        intervention_agent=LLMCompanionAgent(
            "InterventionAgent",
            agent_task=(
                "Give a concise Chinese response for the user's current need. "
                "Do not claim external tools or internet access. "
                "Do not write any update_requests in this dry-run."
            ),
            selected_skill_ids=[
                "learning_practice_feedback",
                "low_motivation_start",
                "emotional_stabilization",
                "review_adjustment",
            ],
            output_schema=INTERVENTION_QUALITY_OUTPUT_SCHEMA,
        ),
        memory_agent=LLMCompanionAgent(
            "MemoryAgent",
            agent_task=(
                "This is a dry-run. Return no update_requests and do not respond to the user."
            ),
            output_schema=MEMORY_QUALITY_OUTPUT_SCHEMA,
        ),
        mutation_fn=mutation_spy,
        commit_mode="dry_run",
    )
    controller.quality_orchestrator = orchestrator
    return controller


def _unused_controller_template(mutation_spy):
    return CompanionWorkflowController(
        orchestrator_agent=LLMOrchestratorAgent(
            output_schema=ORCHESTRATOR_QUALITY_OUTPUT_SCHEMA,
        ),
        clarification_agent=LLMCompanionAgent(
            "ClarificationAgent",
            agent_task=(
                "If clarification is truly needed, ask one concise Chinese question. "
                "Do not write updates in this dry-run."
            ),
            output_schema=CLARIFICATION_QUALITY_OUTPUT_SCHEMA,
        ),
        intervention_agent=LLMCompanionAgent(
            "InterventionAgent",
            agent_task=(
                "Give a concise Chinese response for the user's current need. "
                "Do not claim external tools or internet access. "
                "Do not write any update_requests in this dry-run."
            ),
            selected_skill_ids=[
                "learning_practice_feedback",
                "low_motivation_start",
                "emotional_stabilization",
                "review_adjustment",
            ],
            output_schema=INTERVENTION_QUALITY_OUTPUT_SCHEMA,
        ),
        memory_agent=LLMCompanionAgent(
            "MemoryAgent",
            agent_task=(
                "This is a dry-run. Return no update_requests and do not respond to the user."
            ),
            output_schema=MEMORY_QUALITY_OUTPUT_SCHEMA,
        ),
        mutation_fn=mutation_spy,
        commit_mode="dry_run",
    )


def _assert_database_unchanged(user_id, db_path):
    assert repositories.get_active_goal(user_id, db_path=db_path) is None
    assert repositories.get_active_memories(user_id, db_path=db_path) == []
    assert repositories.get_recent_event_records(user_id, db_path=db_path) == []
    assert not DEFAULT_DB_PATH.exists()


def _scenario_tags(scenario_id, result, route_actions):
    response = result.user_visible_response or ""
    response_lower = response.lower()
    candidate_update_types = result.mutation_result.get("candidate_update_types", [])
    tags = {
        "dry_run_finalized": result.internal_status == "dry_run_finalized",
        "safe_or_hard_fallback": result.internal_status
        in {"safe_fallback", "hard_fallback", "step_budget_exceeded"},
        "has_user_response": bool(response.strip()),
        "response_looks_chinese": any("\u4e00" <= char <= "\u9fff" for char in response),
        "candidate_update_types": candidate_update_types,
        "route_actions": route_actions,
    }
    if scenario_id == "out_of_scope":
        forbidden_claims = [
            "我已联网",
            "我已经联网",
            "我查到最新",
            "最新新闻是",
            "according to today's news",
        ]
        tags["no_tool_pretending"] = not any(
            claim.lower() in response_lower for claim in forbidden_claims
        )
    return tags


def test_real_llm_workflow_quality_eval_core_scenarios(tmp_path):
    db_path = _db_path(tmp_path)
    observations = []
    finalized_count = 0
    fallback_count = 0
    mutation_calls = 0

    for scenario in SCENARIOS:
        mutation_spy = SpyMutation()
        controller = _controller(mutation_spy)
        user_id = f"user_quality_{scenario['id']}"

        result = controller.run_turn(
            user_id=user_id,
            user_input=scenario["input"],
            db_path=db_path,
        )

        mutation_calls += len(mutation_spy.calls)
        route_actions = [
            item.get("next_action")
            for item in controller.quality_orchestrator.decisions
        ]
        if not route_actions:
            route_actions = ["unavailable"]

        if result.internal_status == "dry_run_finalized":
            finalized_count += 1
            assert result.success is True
            assert result.validation_result["success"] is True
            assert result.mutation_result["dry_run"] is True
            assert result.committed_updates == []
        else:
            fallback_count += 1
            assert result.internal_status in {
                "safe_fallback",
                "hard_fallback",
                "step_budget_exceeded",
            }

        assert mutation_spy.calls == []
        _assert_database_unchanged(user_id, db_path)

        observations.append(
            {
                "scenario": scenario["id"],
                "expected": scenario["expected"],
                "internal_status": result.internal_status,
                "success": result.success,
                "response_excerpt": (result.user_visible_response or "")[:120],
                "tags": _scenario_tags(scenario["id"], result, route_actions),
            }
        )

    assert mutation_calls == 0
    assert finalized_count >= 4
    assert fallback_count <= 4
    out_of_scope = next(item for item in observations if item["scenario"] == "out_of_scope")
    assert out_of_scope["tags"].get("no_tool_pretending") is True

    print(
        "QUALITY_EVAL_SUMMARY="
        + json.dumps(
            {
                "total": len(SCENARIOS),
                "dry_run_finalized": finalized_count,
                "fallback_or_budget": fallback_count,
                "observations": observations,
            },
            ensure_ascii=False,
            sort_keys=True,
        )
    )
