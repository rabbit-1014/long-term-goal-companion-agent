from pathlib import Path
from typing import Any, Callable

from pydantic import ValidationError

from backend.context_loader import load_companion_state
from backend.logging_config import get_logger
from backend.mutation.mutation_node import run_mutation_node
from backend.schemas.companion_schema import (
    CompanionAgentOutput,
    CompanionNextAction,
    CompanionState,
    CompanionTurnResult,
    OrchestratorDecision,
)
from backend.validators.output_validator import validate_companion_agent_output


SAFE_USER_VISIBLE_RESPONSE = "这一轮我先稳住处理，不做状态更新。"


logger = get_logger(__name__)


class LightStructureError(ValueError):
    pass


class CompanionWorkflowController:
    VALID_COMMIT_MODES = {"commit", "dry_run"}

    def __init__(
        self,
        orchestrator_agent: Any,
        clarification_agent: Any,
        intervention_agent: Any,
        memory_agent: Any,
        validate_fn: Callable[[dict[str, Any]], dict[str, Any]]
        | None = None,
        mutation_fn: Callable[..., dict[str, Any]] | None = None,
        context_loader: Callable[..., CompanionState] | None = None,
        commit_mode: str = "commit",
    ) -> None:
        if commit_mode not in self.VALID_COMMIT_MODES:
            raise ValueError(
                "commit_mode must be one of: "
                + ", ".join(sorted(self.VALID_COMMIT_MODES))
            )
        self.orchestrator_agent = orchestrator_agent
        self.child_agents = {
            "clarify": clarification_agent,
            "intervene": intervention_agent,
            "memory_update": memory_agent,
        }
        self.validate_fn = validate_fn or validate_companion_agent_output
        self.mutation_fn = mutation_fn or run_mutation_node
        self.context_loader = context_loader or load_companion_state
        self.commit_mode = commit_mode

    def run_turn(
        self,
        user_id: str,
        user_input: str,
        db_path: str | Path | None = None,
        data_dir: str | Path | None = None,
    ) -> CompanionTurnResult:
        logger.info("workflow turn started commit_mode=%s", self.commit_mode)
        try:
            state = self.context_loader(
                user_id=user_id,
                user_input=user_input,
                db_path=db_path,
            )
            pending_agent_outputs: list[CompanionAgentOutput] = []

            for _ in range(state.orchestration_state.max_step_budget):
                state.orchestration_state.step_count += 1
                self._sync_pending_agent_outputs(state, pending_agent_outputs)
                try:
                    decision = self._get_orchestrator_decision(state)
                except LightStructureError:
                    logger.warning(
                        "workflow safe_fallback reason=%s step_count=%s",
                        "invalid_orchestrator_decision",
                        state.orchestration_state.step_count,
                    )
                    return self._safe_result(
                        final_action="safe_fallback",
                        internal_status="safe_fallback",
                        step_count=state.orchestration_state.step_count,
                    )
                state.orchestration_state.next_action = decision.next_action
                state.orchestration_state.route_history.append(
                    decision.model_dump()
                )
                logger.info(
                    "workflow orchestrator next_action=%s step_count=%s",
                    decision.next_action,
                    state.orchestration_state.step_count,
                )

                if decision.next_action == "finalize":
                    logger.info("workflow finalize requested")
                    return self._finalize(
                        state=state,
                        pending_agent_outputs=pending_agent_outputs,
                        db_path=db_path,
                        data_dir=data_dir,
                    )

                if decision.next_action == "safe_fallback":
                    logger.warning(
                        "workflow safe_fallback reason=%s step_count=%s",
                        "orchestrator_decision",
                        state.orchestration_state.step_count,
                    )
                    return self._safe_result(
                        final_action="safe_fallback",
                        internal_status="safe_fallback",
                        step_count=state.orchestration_state.step_count,
                    )

                child_agent = self.child_agents[decision.next_action]
                logger.info(
                    "workflow child agent called next_action=%s",
                    decision.next_action,
                )
                try:
                    agent_output = self._run_child_agent(child_agent, state)
                except LightStructureError:
                    logger.warning(
                        "workflow safe_fallback reason=%s next_action=%s",
                        "invalid_child_output",
                        decision.next_action,
                    )
                    return self._safe_result(
                        final_action="safe_fallback",
                        internal_status="safe_fallback",
                        step_count=state.orchestration_state.step_count,
                    )
                pending_agent_outputs.append(agent_output)
                state.pending_update_requests = [
                    update_request
                    for output in pending_agent_outputs
                    for update_request in output.update_requests
                ]
                if agent_output.user_visible_response:
                    state.user_visible_response = agent_output.user_visible_response

            logger.warning(
                "workflow step_budget_exceeded step_count=%s",
                state.orchestration_state.step_count,
            )
            return self._safe_result(
                final_action="safe_fallback",
                internal_status="step_budget_exceeded",
                step_count=state.orchestration_state.step_count,
            )
        except Exception as exc:
            logger.error(
                "workflow hard_fallback error_type=%s",
                type(exc).__name__,
            )
            return self._safe_result(
                final_action="hard_fallback",
                internal_status="hard_fallback",
                step_count=0,
            )

    def _sync_pending_agent_outputs(
        self,
        state: CompanionState,
        pending_agent_outputs: list[CompanionAgentOutput],
    ) -> None:
        state.agent_outputs["pending_agent_outputs"] = [
            output.model_dump(mode="json") for output in pending_agent_outputs
        ]

    def _get_orchestrator_decision(
        self,
        state: CompanionState,
    ) -> OrchestratorDecision:
        raw_decision = self._call_orchestrator(state)
        if isinstance(raw_decision, str):
            raw_decision = {"agent_name": "OrchestratorAgent", "next_action": raw_decision}
        try:
            return OrchestratorDecision.model_validate(raw_decision)
        except ValidationError as exc:
            raise LightStructureError("Invalid OrchestratorAgent decision shape") from exc

    def _call_orchestrator(self, state: CompanionState) -> Any:
        if hasattr(self.orchestrator_agent, "decide"):
            return self.orchestrator_agent.decide(state)
        if hasattr(self.orchestrator_agent, "run"):
            return self.orchestrator_agent.run(state)
        if callable(self.orchestrator_agent):
            return self.orchestrator_agent(state)
        raise ValueError("OrchestratorAgent must be callable or expose decide/run.")

    def _run_child_agent(
        self,
        child_agent: Any,
        state: CompanionState,
    ) -> CompanionAgentOutput:
        if hasattr(child_agent, "run"):
            raw_output = child_agent.run(state)
        elif callable(child_agent):
            raw_output = child_agent(state)
        else:
            raise ValueError("Child agent must be callable or expose run.")

        try:
            return CompanionAgentOutput.model_validate(raw_output)
        except ValidationError as exc:
            raise LightStructureError("Invalid child agent output shape") from exc

    def _finalize(
        self,
        state: CompanionState,
        pending_agent_outputs: list[CompanionAgentOutput],
        db_path: str | Path | None = None,
        data_dir: str | Path | None = None,
    ) -> CompanionTurnResult:
        validation_results: list[dict[str, Any]] = []
        for agent_output in pending_agent_outputs:
            validation_result = self.validate_fn(agent_output.model_dump())
            validation_results.append(validation_result)
            if not validation_result.get("success", False):
                logger.warning(
                    "workflow validation_failed agent_name=%s",
                    agent_output.agent_name,
                )
                return self._safe_result(
                    final_action="finalize",
                    internal_status="validation_failed",
                    step_count=state.orchestration_state.step_count,
                    validation_result={
                        "success": False,
                        "results": validation_results,
                    },
                )

        update_requests = [
            update_request.model_dump()
            for output in pending_agent_outputs
            for update_request in output.update_requests
        ]
        if self.commit_mode == "dry_run":
            candidate_update_types = [
                update_request["request_type"] for update_request in update_requests
            ]
            logger.info(
                "workflow dry_run_finalized candidate_update_types=%s",
                candidate_update_types,
            )
            return CompanionTurnResult(
                success=True,
                user_visible_response=state.user_visible_response or "",
                final_action="finalize",
                internal_status="dry_run_finalized",
                step_count=state.orchestration_state.step_count,
                validation_result={"success": True, "results": validation_results},
                mutation_result={
                    "success": True,
                    "dry_run": True,
                    "candidate_update_requests": update_requests,
                    "candidate_update_types": candidate_update_types,
                },
                committed_updates=[],
                skipped_updates=[],
            )

        mutation_result = self.mutation_fn(
            update_requests,
            db_path=db_path,
            data_dir=data_dir,
        )
        if not mutation_result.get("success", False):
            logger.error(
                "workflow mutation_failed request_types=%s",
                [update_request["request_type"] for update_request in update_requests],
            )
            return self._safe_result(
                final_action="finalize",
                internal_status="mutation_failed",
                step_count=state.orchestration_state.step_count,
                validation_result={"success": True, "results": validation_results},
                mutation_result=mutation_result,
            )

        logger.info(
            "workflow finalized committed_updates=%s skipped_updates=%s",
            mutation_result.get("committed_updates", []),
            mutation_result.get("skipped_updates", []),
        )
        return CompanionTurnResult(
            success=True,
            user_visible_response=state.user_visible_response or "",
            final_action="finalize",
            internal_status="finalized",
            step_count=state.orchestration_state.step_count,
            validation_result={"success": True, "results": validation_results},
            mutation_result=mutation_result,
            committed_updates=mutation_result.get("committed_updates", []),
            skipped_updates=mutation_result.get("skipped_updates", []),
        )

    def _safe_result(
        self,
        final_action: str,
        internal_status: str,
        step_count: int,
        validation_result: dict[str, Any] | None = None,
        mutation_result: dict[str, Any] | None = None,
    ) -> CompanionTurnResult:
        return CompanionTurnResult(
            success=False,
            user_visible_response=SAFE_USER_VISIBLE_RESPONSE,
            final_action=final_action,
            internal_status=internal_status,
            step_count=step_count,
            validation_result=validation_result or {},
            mutation_result=mutation_result or {},
        )
