from __future__ import annotations

from typing import Any
import json

from pydantic import ValidationError

from backend.logging_config import get_logger
from backend.schemas.companion_schema import CompanionAgentOutput, OrchestratorDecision


class LLMResponseParseError(ValueError):
    pass


class LLMEmptyContentError(LLMResponseParseError):
    pass


class LLMTruncatedResponseError(LLMResponseParseError):
    pass


class LLMJSONParseError(LLMResponseParseError):
    pass


class LLMSchemaParseError(LLMResponseParseError):
    pass


logger = get_logger(__name__)


def parse_llm_chat_completion_response(
    raw_response: dict[str, Any],
    agent_name: str,
) -> OrchestratorDecision | CompanionAgentOutput:
    content = extract_message_content(raw_response)
    try:
        parsed_json = json.loads(content)
    except json.JSONDecodeError as exc:
        logger.warning(
            "LLM response JSON parse failed agent_name=%s error_type=%s",
            agent_name,
            type(exc).__name__,
        )
        raise LLMJSONParseError("LLM response content is not valid JSON.") from exc

    try:
        if agent_name == "OrchestratorAgent":
            result = OrchestratorDecision.model_validate(parsed_json)
            logger.info(
                "LLM response parse success agent_name=%s output_type=%s",
                agent_name,
                "OrchestratorDecision",
            )
            return result
        output = CompanionAgentOutput.model_validate(parsed_json)
    except ValidationError as exc:
        logger.warning(
            "LLM response schema parse failed agent_name=%s error_type=%s",
            agent_name,
            type(exc).__name__,
        )
        raise LLMSchemaParseError(
            f"LLM response content does not match {agent_name} output schema."
        ) from exc

    if output.agent_name != agent_name:
        logger.warning(
            "LLM response schema parse failed agent_name=%s error_type=%s",
            agent_name,
            "agent_name_mismatch",
        )
        raise LLMSchemaParseError(
            f"LLM response agent_name {output.agent_name} does not match {agent_name}."
        )
    logger.info(
        "LLM response parse success agent_name=%s output_type=%s",
        agent_name,
        output.output_type,
    )
    return output


def extract_message_content(raw_response: dict[str, Any]) -> str:
    choices = raw_response.get("choices")
    if not isinstance(choices, list) or not choices:
        logger.warning("LLM response content empty reason=%s", "missing_choices")
        raise LLMEmptyContentError("LLM response has no choices.")

    first_choice = choices[0]
    finish_reason = first_choice.get("finish_reason")
    if finish_reason == "length":
        logger.warning("LLM response truncated finish_reason=%s", finish_reason)
        raise LLMTruncatedResponseError("LLM response was truncated.")

    message = first_choice.get("message")
    if not isinstance(message, dict):
        logger.warning("LLM response content empty reason=%s", "missing_message")
        raise LLMEmptyContentError("LLM response choice has no message.")

    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        logger.warning("LLM response content empty reason=%s", "empty_content")
        raise LLMEmptyContentError("LLM response content is empty.")
    return content
