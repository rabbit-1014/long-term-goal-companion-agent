from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from backend.agents.llm_companion_agents import LLMCompanionAgent, LLMOrchestratorAgent
from backend.logging_config import get_logger
from backend.storage.init_db import init_db
from backend.workflow.companion_controller import CompanionWorkflowController


router = APIRouter(tags=["companion"])
logger = get_logger(__name__)

SAFE_API_ERROR_RESPONSE = "本轮处理失败，请稍后再试。"
INTERVENTION_SKILLS = [
    "learning_practice_feedback",
    "low_motivation_start",
    "emotional_stabilization",
    "review_adjustment",
]


class CompanionTurnApiRequest(BaseModel):
    user_id: str = "demo_user"
    user_input: str = Field(..., min_length=1)
    commit_mode: str = "dry_run"


class CompanionTurnApiResponse(BaseModel):
    user_visible_response: str
    internal_status: str
    final_action: str


def create_default_companion_controller() -> CompanionWorkflowController:
    """Create the real LLM-backed workflow controller for API dry-run calls."""
    return CompanionWorkflowController(
        orchestrator_agent=LLMOrchestratorAgent(),
        clarification_agent=LLMCompanionAgent(
            "ClarificationAgent",
            agent_task=(
                "请只处理必要澄清或目标结构化；不要回应普通建议，不要写记忆。"
            ),
        ),
        intervention_agent=LLMCompanionAgent(
            "InterventionAgent",
            agent_task=(
                "请根据当前用户输入和上下文，给出中文、低风险、可执行的用户可见回应。"
                "不要生成目标更新或记忆。"
            ),
            selected_skill_ids=INTERVENTION_SKILLS,
        ),
        memory_agent=LLMCompanionAgent(
            "MemoryAgent",
            agent_task=(
                "请只判断是否存在长期记忆候选；不要回应用户，不要写目标或事件。"
            ),
        ),
        commit_mode="dry_run",
    )


def _get_controller(request: Request) -> CompanionWorkflowController:
    controller = getattr(request.app.state, "companion_controller", None)
    if controller is not None:
        return controller
    return create_default_companion_controller()


def _get_configured_db_path(request: Request) -> str | Path | None:
    return getattr(request.app.state, "companion_db_path", None)


def _response_from_turn_result(turn_result: Any) -> CompanionTurnApiResponse:
    return CompanionTurnApiResponse(
        user_visible_response=turn_result.user_visible_response or "",
        internal_status=turn_result.internal_status,
        final_action=turn_result.final_action,
    )


def _run_turn_with_db(
    controller: CompanionWorkflowController,
    api_request: CompanionTurnApiRequest,
    db_path: str | Path,
) -> CompanionTurnApiResponse:
    init_db(db_path)
    turn_result = controller.run_turn(
        user_id=api_request.user_id.strip() or "demo_user",
        user_input=api_request.user_input.strip(),
        db_path=db_path,
    )
    return _response_from_turn_result(turn_result)


@router.post("/companion/turn", response_model=CompanionTurnApiResponse)
def run_companion_turn(
    api_request: CompanionTurnApiRequest,
    request: Request,
) -> CompanionTurnApiResponse | JSONResponse:
    if not api_request.user_input.strip():
        raise HTTPException(status_code=400, detail="user_input is required.")
    if api_request.commit_mode != "dry_run":
        raise HTTPException(
            status_code=400,
            detail="Only commit_mode='dry_run' is currently supported.",
        )

    controller = _get_controller(request)
    configured_db_path = _get_configured_db_path(request)

    try:
        if configured_db_path is not None:
            return _run_turn_with_db(controller, api_request, configured_db_path)

        with TemporaryDirectory() as temp_dir:
            return _run_turn_with_db(
                controller,
                api_request,
                Path(temp_dir) / "companion_api_dry_run.db",
            )
    except Exception as exc:
        logger.error("companion API turn failed error_type=%s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content=CompanionTurnApiResponse(
                user_visible_response=SAFE_API_ERROR_RESPONSE,
                internal_status="api_error",
                final_action="hard_fallback",
            ).model_dump(),
        )
