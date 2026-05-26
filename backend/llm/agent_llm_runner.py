from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.logging_config import get_logger
from backend.llm.openai_compatible_client import OpenAICompatibleClient
from backend.llm.response_parser import parse_llm_chat_completion_response
from backend.prompts.prompt_builder import build_prompt
from backend.schemas.companion_schema import CompanionAgentOutput, OrchestratorDecision


logger = get_logger(__name__)


class AgentLLMRunner:
    """Build a prompt, call an injected LLM client, and parse structured output."""

    def __init__(self, client: Any | None = None) -> None:
        self.client = client or OpenAICompatibleClient()

    def run(
        self,
        agent_name: str,
        companion_state: Any,
        agent_task: str | None = "",
        pending_agent_outputs: Any | None = None,
        step_budget: dict[str, Any] | None = None,
        selected_skill_ids: list[str] | tuple[str, ...] | None = None,
        output_schema: str | None = None,
        prompts_dir: str | Path | None = None,
        skill_paths: dict[str, str | Path] | None = None,
    ) -> OrchestratorDecision | CompanionAgentOutput:
        logger.info(
            "agent run started agent_name=%s selected_skill_count=%s",
            agent_name,
            len(selected_skill_ids or []),
        )
        try:
            prompt = build_prompt(
                agent_name=agent_name,
                companion_state=companion_state,
                agent_task=agent_task,
                pending_agent_outputs=pending_agent_outputs,
                step_budget=step_budget,
                selected_skill_ids=selected_skill_ids,
                output_schema=output_schema,
                prompts_dir=prompts_dir,
                skill_paths=skill_paths,
            )
            raw_response = self.client.create_chat_completion(
                messages=[{"role": "user", "content": prompt}]
            )
            result = parse_llm_chat_completion_response(
                raw_response,
                agent_name=agent_name,
            )
        except Exception as exc:
            logger.error(
                "agent run failed agent_name=%s error_type=%s",
                agent_name,
                type(exc).__name__,
            )
            raise
        logger.info(
            "agent run parsed agent_name=%s result_type=%s",
            agent_name,
            type(result).__name__,
        )
        return result
