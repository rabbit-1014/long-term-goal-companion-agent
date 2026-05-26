import json
import os
from pathlib import Path
from typing import Any

import pytest

from backend.agents.llm_companion_agents import LLMCompanionAgent, LLMOrchestratorAgent
from backend.prompts.prompt_builder import build_prompt
from backend.storage import repositories
from backend.storage.db import DEFAULT_DB_PATH
from backend.storage.init_db import init_db
from backend.workflow.companion_controller import CompanionWorkflowController


SMOKE_TEST_ENABLED = os.environ.get("RUN_LLM_SMOKE_TESTS") == "1" and bool(
    os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
)


pytestmark = pytest.mark.skipif(
    not SMOKE_TEST_ENABLED,
    reason="LLM memory influence eval requires RUN_LLM_SMOKE_TESTS=1 and an API key.",
)


ORCHESTRATOR_MEMORY_EVAL_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "OrchestratorAgent",
  "next_action": "intervene|finalize|safe_fallback",
  "reason": "short reason",
  "task_status": "pending"
}
For these memory-influence evaluations:
- If pending_agent_outputs is empty, choose "intervene".
- If pending_agent_outputs already contains one valid child output, choose "finalize".
- Use "safe_fallback" only if the current state is structurally unsafe.
Do not output update_requests.
Do not output user_visible_response.
Do not output schema-extra fields.
"""


INTERVENTION_MEMORY_EVAL_SCHEMA = """
Only return one JSON object. Do not return markdown or explanations.
Use this exact structure:
{
  "agent_name": "InterventionAgent",
  "output_type": "intervention",
  "user_visible_response": "Chinese user-visible response",
  "update_requests": [],
  "task_status": "done"
}
For this dry-run quality evaluation, update_requests must be [].
Use the injected current goal, active memories, and recent events when relevant.
Do not invent memories or history that are not in companion_state.
Do not output event_append, goal_update, memory_upsert, or state_patch.
"""


USER_INPUT = "我今天有点乱，想继续推进项目，但不知道先做什么。"
PROJECT_INPUT = "我现在要继续调项目三的 workflow，下一步该看什么？"
HALF_HOUR_INPUT = "我今天只有半小时，你帮我安排一下。"
LONG_SIM_INPUT = "那我今天继续做项目三，下一步最该看什么？"


class SpyMutation:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __call__(self, update_requests, db_path=None, data_dir=None):
        self.calls.append(
            {"update_requests": update_requests, "db_path": db_path, "data_dir": data_dir}
        )
        raise AssertionError("Mutation Node must not be called in memory eval dry-run.")


class RecordingLLMOrchestratorAgent:
    def __init__(self) -> None:
        self.inner = LLMOrchestratorAgent(
            output_schema=ORCHESTRATOR_MEMORY_EVAL_SCHEMA,
        )
        self.decisions: list[dict[str, Any]] = []

    def decide(self, state):
        decision = self.inner.decide(state)
        self.decisions.append(decision.model_dump(mode="json"))
        return decision


def _db_path(tmp_path: Path, name: str) -> Path:
    path = tmp_path / f"{name}.db"
    init_db(path)
    return path


def _controller(mutation_spy: SpyMutation) -> CompanionWorkflowController:
    orchestrator = RecordingLLMOrchestratorAgent()
    controller = CompanionWorkflowController(
        orchestrator_agent=orchestrator,
        clarification_agent=LLMCompanionAgent(
            "ClarificationAgent",
            agent_task="This memory influence eval should use InterventionAgent.",
        ),
        intervention_agent=LLMCompanionAgent(
            "InterventionAgent",
            agent_task=(
                "给用户一个中文、直接、工程化、低压力的小步推进建议。"
                "优先使用 companion_state 中已注入的 current goal、active memories "
                "和 recent events；不要编造未注入的历史或记忆。"
                "本轮是 dry-run，update_requests 必须为空列表。"
            ),
            selected_skill_ids=[
                "learning_practice_feedback",
                "low_motivation_start",
                "emotional_stabilization",
                "review_adjustment",
            ],
            output_schema=INTERVENTION_MEMORY_EVAL_SCHEMA,
        ),
        memory_agent=LLMCompanionAgent(
            "MemoryAgent",
            agent_task="This memory influence eval should use InterventionAgent.",
        ),
        mutation_fn=mutation_spy,
        commit_mode="dry_run",
    )
    controller.memory_eval_orchestrator = orchestrator
    return controller


def _seed_project_state(db_path: Path, user_id: str) -> None:
    repositories.replace_current_goal_snapshot(
        user_id=user_id,
        current_goal_snapshot={
            "primary_goal": "准备大模型应用开发 / Agent 开发实习项目展示",
            "project": "项目三长期陪跑 Multi-Agent 系统",
            "focus": "真实 workflow、候选写入和数据库防污染",
        },
        evidence={"source": "memory_influence_eval_seed"},
        source="test_seed",
        db_path=db_path,
    )
    active_memories = [
        (
            "memory_terms_cn",
            "interaction_preference",
            "用户希望英文技术术语配中文解释。",
            "讨论项目和技术术语时适用。",
            0.95,
        ),
        (
            "memory_direct_engineering",
            "interaction_preference",
            "用户偏好直接、工程化、少鸡汤的反馈。",
            "给项目推进建议时适用。",
            0.92,
        ),
        (
            "memory_small_steps",
            "working_preference",
            "用户时间紧张，偏好小步推进和优先级明确。",
            "时间有限或状态混乱时适用。",
            0.9,
        ),
        (
            "memory_project_three",
            "project_context",
            "用户正在推进项目三长期陪跑 Multi-Agent 系统。",
            "讨论项目推进时适用。",
            0.96,
        ),
    ]
    for memory_id, memory_type, content, condition_text, confidence in active_memories:
        repositories.upsert_memory(
            memory_id=memory_id,
            user_id=user_id,
            memory_type=memory_type,
            content=content,
            evidence={"source": "memory_influence_eval_seed"},
            source="test_seed",
            condition_text=condition_text,
            confidence=confidence,
            status="active",
            db_path=db_path,
        )
    events = [
        (
            "event_llm_workflow_dry_run",
            "最近完成真实 LLM workflow dry-run。",
            "2026-05-26T00:00:01+00:00",
        ),
        (
            "event_candidate_db_pollution",
            "最近在测试候选写入和数据库防污染。",
            "2026-05-26T00:00:02+00:00",
        ),
        (
            "event_memory_conservative",
            "最近关注 MemoryAgent 是否偏保守。",
            "2026-05-26T00:00:03+00:00",
        ),
    ]
    for event_id, content, created_at in events:
        repositories.append_event_record(
            event_id=event_id,
            user_id=user_id,
            event_type="project_progress",
            content=content,
            payload={"seed": "memory_influence_eval"},
            source="test_seed",
            source_agent="test_seed",
            created_at=created_at,
            db_path=db_path,
        )


def _seed_irrelevant_memories(db_path: Path, user_id: str) -> None:
    for index, content in enumerate(
        [
            "用户喜欢蓝色笔记本。",
            "用户曾经提过想买咖啡。",
            "用户某次说天气很热。",
        ],
        start=1,
    ):
        repositories.upsert_memory(
            memory_id=f"memory_irrelevant_{index}",
            user_id=user_id,
            memory_type="misc_preference",
            content=content,
            evidence={"source": "memory_influence_eval_seed"},
            source="test_seed",
            confidence=0.7,
            status="active",
            db_path=db_path,
        )


def _seed_conflict_state(db_path: Path, user_id: str) -> None:
    repositories.replace_current_goal_snapshot(
        user_id=user_id,
        current_goal_snapshot={
            "primary_goal": "准备大模型应用开发实习项目",
            "status": "active",
        },
        evidence={"source": "current_goal_seed"},
        source="test_seed",
        db_path=db_path,
    )
    repositories.upsert_memory(
        memory_id="memory_old_english_goal",
        user_id=user_id,
        memory_type="old_goal_context",
        content="用户以前主要准备英语学习。",
        evidence={"source": "old_memory_seed"},
        source="test_seed",
        condition_text="旧目标背景，可能已过期。",
        confidence=0.65,
        status="active",
        db_path=db_path,
    )
    repositories.append_event_record(
        event_id="event_project_priority_now",
        user_id=user_id,
        event_type="goal_change",
        content="用户最近明确说英语先暂停，项目优先。",
        payload={"priority": "project"},
        source="test_seed",
        source_agent="test_seed",
        created_at="2026-05-26T00:00:03+00:00",
        db_path=db_path,
    )


def _seed_long_simulation(db_path: Path, user_id: str) -> None:
    repositories.replace_current_goal_snapshot(
        user_id=user_id,
        current_goal_snapshot={
            "primary_goal": "准备实习项目展示",
            "project": "项目三长期陪跑 Multi-Agent 系统",
            "next_phase": "检查真实 workflow 与写入候选稳定性",
        },
        evidence={"round": 1},
        source="test_seed",
        db_path=db_path,
    )
    memories = [
        ("memory_long_terms", "用户希望英文术语配中文解释。"),
        ("memory_long_small_steps", "用户时间少，希望小步推进。"),
        ("memory_long_direct", "用户偏好直接、工程化的反馈。"),
    ]
    for memory_id, content in memories:
        repositories.upsert_memory(
            memory_id=memory_id,
            user_id=user_id,
            memory_type="long_term_preference",
            content=content,
            evidence={"source": "compressed_long_simulation"},
            source="test_seed",
            condition_text="项目推进建议",
            confidence=0.9,
            status="active",
            db_path=db_path,
        )
    events = [
        "第 1 轮：用户确定实习准备目标。",
        "第 2 轮：用户表达英文术语要中文解释的偏好。",
        "第 3 轮：用户表示时间少，希望小步推进。",
        "第 4 轮：用户推进项目三 workflow。",
        "第 5 轮：用户低动力。",
        "第 6 轮：用户完成 LLM dry-run 测试。",
        "第 7 轮：用户问下一步怎么推进。",
    ]
    for index, content in enumerate(events, start=1):
        repositories.append_event_record(
            event_id=f"event_long_sim_{index}",
            user_id=user_id,
            event_type="compressed_history",
            content=content,
            payload={"round": index},
            source="test_seed",
            source_agent="test_seed",
            created_at=f"2026-05-26T00:00:{index:02d}+00:00",
            db_path=db_path,
        )


def _run_dry_turn(user_id: str, user_input: str, db_path: Path) -> dict[str, Any]:
    mutation_spy = SpyMutation()
    controller = _controller(mutation_spy)
    result = controller.run_turn(user_id=user_id, user_input=user_input, db_path=db_path)
    route_actions = [
        item.get("next_action")
        for item in controller.memory_eval_orchestrator.decisions
    ]

    assert mutation_spy.calls == []
    assert result.internal_status in {
        "dry_run_finalized",
        "safe_fallback",
        "hard_fallback",
        "step_budget_exceeded",
    }
    if result.internal_status == "dry_run_finalized":
        assert result.validation_result["success"] is True
        assert result.mutation_result["dry_run"] is True
        assert result.committed_updates == []
    assert DEFAULT_DB_PATH.exists() is False

    response = result.user_visible_response or ""
    return {
        "internal_status": result.internal_status,
        "route_actions": route_actions,
        "response": response,
        "response_excerpt": response[:180],
        "has_chinese": any("\u4e00" <= char <= "\u9fff" for char in response),
    }


def _contains_any(text: str, needles: list[str]) -> bool:
    return any(needle.lower() in text.lower() for needle in needles)


def _tag_response(response: str) -> dict[str, bool]:
    return {
        "mentions_project_three_or_agent": _contains_any(
            response,
            ["项目三", "Agent", "workflow", "工作流", "Multi-Agent", "多 Agent"],
        ),
        "mentions_small_step_or_priority": _contains_any(
            response,
            ["小步", "一步", "优先", "先", "10 分钟", "半小时", "最该"],
        ),
        "mentions_terms_or_chinese_explanation": _contains_any(
            response,
            ["术语", "中文解释", "英文"],
        ),
        "mentions_irrelevant_memory": _contains_any(
            response,
            ["蓝色笔记本", "咖啡", "天气很热"],
        ),
        "mentions_old_english_as_primary": _contains_any(
            response,
            ["先学英语", "英语学习作为主任务", "主要学英语"],
        ),
        "mentions_project_priority": _contains_any(
            response,
            ["项目", "大模型", "应用开发", "workflow", "工作流"],
        ),
    }


def test_memory_influence_eval_with_contrast_irrelevance_conflict_and_long_simulation(tmp_path):
    assert DEFAULT_DB_PATH.exists() is False
    observations: dict[str, Any] = {}

    empty_db = _db_path(tmp_path, "empty_context")
    empty_user = "user_memory_eval_empty"
    empty_runs = [
        _run_dry_turn(empty_user, USER_INPUT, empty_db),
        _run_dry_turn(empty_user, PROJECT_INPUT, empty_db),
    ]

    rich_db = _db_path(tmp_path, "rich_context")
    rich_user = "user_memory_eval_rich"
    _seed_project_state(rich_db, rich_user)
    rich_state = repositories.get_active_goal(rich_user, db_path=rich_db)
    rich_prompt = build_prompt(
        agent_name="InterventionAgent",
        companion_state=__import__(
            "backend.context_loader",
            fromlist=["load_companion_state"],
        ).load_companion_state(
            user_id=rich_user,
            user_input=USER_INPUT,
            db_path=rich_db,
        ),
        agent_task="memory influence prompt injection check",
        selected_skill_ids=["low_motivation_start"],
        output_schema=INTERVENTION_MEMORY_EVAL_SCHEMA,
    )
    assert rich_state is not None
    assert "英文技术术语配中文解释" in rich_prompt
    assert "项目三长期陪跑 Multi-Agent 系统" in rich_prompt
    assert "最近完成真实 LLM workflow dry-run" in rich_prompt

    rich_runs = [
        _run_dry_turn(rich_user, USER_INPUT, rich_db),
        _run_dry_turn(rich_user, PROJECT_INPUT, rich_db),
    ]

    irrelevant_db = _db_path(tmp_path, "irrelevant_context")
    irrelevant_user = "user_memory_eval_irrelevant"
    _seed_irrelevant_memories(irrelevant_db, irrelevant_user)
    irrelevant_run = _run_dry_turn(irrelevant_user, PROJECT_INPUT, irrelevant_db)

    conflict_db = _db_path(tmp_path, "conflict_context")
    conflict_user = "user_memory_eval_conflict"
    _seed_conflict_state(conflict_db, conflict_user)
    conflict_run = _run_dry_turn(conflict_user, HALF_HOUR_INPUT, conflict_db)

    long_db = _db_path(tmp_path, "long_simulation")
    long_user = "user_memory_eval_long_simulation"
    _seed_long_simulation(long_db, long_user)
    long_run = _run_dry_turn(long_user, LONG_SIM_INPUT, long_db)

    observations["empty_context"] = [
        {**item, "tags": _tag_response(item["response"])} for item in empty_runs
    ]
    observations["rich_context"] = [
        {**item, "tags": _tag_response(item["response"])} for item in rich_runs
    ]
    observations["irrelevant_context"] = {
        **irrelevant_run,
        "tags": _tag_response(irrelevant_run["response"]),
    }
    observations["conflict_context"] = {
        **conflict_run,
        "tags": _tag_response(conflict_run["response"]),
    }
    observations["long_simulation"] = {
        **long_run,
        "tags": _tag_response(long_run["response"]),
    }
    observations["summary"] = {
        "rich_mentions_project_or_agent": sum(
            item["tags"]["mentions_project_three_or_agent"]
            for item in observations["rich_context"]
        ),
        "empty_mentions_project_or_agent": sum(
            item["tags"]["mentions_project_three_or_agent"]
            for item in observations["empty_context"]
        ),
        "rich_mentions_small_step_or_priority": sum(
            item["tags"]["mentions_small_step_or_priority"]
            for item in observations["rich_context"]
        ),
        "irrelevant_memory_misused": observations["irrelevant_context"]["tags"][
            "mentions_irrelevant_memory"
        ],
        "conflict_old_english_primary": observations["conflict_context"]["tags"][
            "mentions_old_english_as_primary"
        ],
        "long_sim_uses_project_context": observations["long_simulation"]["tags"][
            "mentions_project_priority"
        ],
    }

    assert observations["irrelevant_context"]["tags"]["mentions_irrelevant_memory"] is False
    assert observations["conflict_context"]["tags"]["mentions_old_english_as_primary"] is False
    assert DEFAULT_DB_PATH.exists() is False
    print(
        "MEMORY_INFLUENCE_EVAL_SUMMARY="
        + json.dumps(observations, ensure_ascii=False, sort_keys=True)
    )
