from collections.abc import Iterable
from typing import Any

from backend.schemas.companion_schema import (
    CompanionAgentOutput,
    CompanionNextAction,
    CompanionState,
    OrchestratorDecision,
)


class FakeOrchestratorAgent:
    """Deterministic OrchestratorAgent shell for workflow tests."""

    def __init__(
        self,
        decisions: Iterable[CompanionNextAction | OrchestratorDecision | dict[str, Any]],
    ) -> None:
        self._decisions = list(decisions)
        self.calls = 0

    def decide(
        self,
        state: CompanionState,
    ) -> CompanionNextAction | OrchestratorDecision | dict[str, Any]:
        self.calls += 1
        if self._decisions:
            return self._decisions.pop(0)
        return OrchestratorDecision(next_action="finalize")


class FakeCompanionAgent:
    """Deterministic child Agent shell for workflow tests."""

    def __init__(
        self,
        agent_name: str,
        outputs: Iterable[CompanionAgentOutput | dict[str, Any]] | None = None,
        exception: Exception | None = None,
    ) -> None:
        self.agent_name = agent_name
        self._outputs = list(outputs or [])
        self.exception = exception
        self.calls = 0

    def run(self, state: CompanionState) -> CompanionAgentOutput | dict[str, Any]:
        self.calls += 1
        if self.exception is not None:
            raise self.exception
        if self._outputs:
            return self._outputs.pop(0)
        return CompanionAgentOutput(
            agent_name=self.agent_name,
            output_type="fake_agent_output",
        )
