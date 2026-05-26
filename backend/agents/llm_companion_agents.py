from __future__ import annotations

from backend.llm.agent_llm_runner import AgentLLMRunner
from backend.prompts.prompt_builder import build_step_budget
from backend.schemas.companion_schema import (
    CompanionAgentOutput,
    CompanionState,
    OrchestratorDecision,
)


ORCHESTRATOR_SKILLS = [
    "multi_intent_routing",
    "clarification_threshold",
    "out_of_scope_handling",
    "finalize_and_fallback_judgment",
]

class LLMOrchestratorAgent:
    """Adapter that lets the workflow controller call OrchestratorAgent via LLM."""

    def __init__(
        self,
        runner: AgentLLMRunner | None = None,
        selected_skill_ids: list[str] | None = None,
        output_schema: str | None = None,
    ) -> None:
        self.runner = runner or AgentLLMRunner()
        self.selected_skill_ids = (
            list(selected_skill_ids)
            if selected_skill_ids is not None
            else list(ORCHESTRATOR_SKILLS)
        )
        self.output_schema = output_schema
        self.calls = 0

    def decide(self, state: CompanionState) -> OrchestratorDecision:
        self.calls += 1
        pending_agent_outputs = state.agent_outputs.get("pending_agent_outputs", [])
        result = self.runner.run(
            agent_name="OrchestratorAgent",
            companion_state=state,
            pending_agent_outputs=pending_agent_outputs,
            step_budget=build_step_budget(state),
            selected_skill_ids=self.selected_skill_ids,
            output_schema=self.output_schema,
        )
        if not isinstance(result, OrchestratorDecision):
            raise TypeError("LLMOrchestratorAgent expected OrchestratorDecision.")
        return result


class LLMCompanionAgent:
    """Adapter that lets child Agents run via LLM without changing controller logic."""

    def __init__(
        self,
        agent_name: str,
        runner: AgentLLMRunner | None = None,
        agent_task: str = "",
        selected_skill_ids: list[str] | None = None,
        output_schema: str | None = None,
    ) -> None:
        self.agent_name = agent_name
        self.runner = runner or AgentLLMRunner()
        self.agent_task = agent_task
        self.selected_skill_ids = list(selected_skill_ids or [])
        self.output_schema = output_schema
        self.calls = 0

    def run(self, state: CompanionState) -> CompanionAgentOutput:
        self.calls += 1
        result = self.runner.run(
            agent_name=self.agent_name,
            companion_state=state,
            agent_task=self.agent_task,
            selected_skill_ids=self.selected_skill_ids,
            output_schema=self.output_schema,
        )
        if not isinstance(result, CompanionAgentOutput):
            raise TypeError("LLMCompanionAgent expected CompanionAgentOutput.")
        return result
