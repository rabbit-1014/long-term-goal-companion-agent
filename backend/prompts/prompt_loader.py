from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROMPTS_DIR = PROJECT_ROOT / "docs" / "prompts"


AGENT_PROMPT_FILES = {
    "OrchestratorAgent": "orchestrator_base_prompt.md",
    "ClarificationAgent": "clarification_base_prompt.md",
    "InterventionAgent": "intervention_base_prompt.md",
    "MemoryAgent": "memory_base_prompt.md",
}


class PromptLoaderError(ValueError):
    pass


def get_prompt_path(
    agent_name: str,
    prompts_dir: str | Path | None = None,
) -> Path:
    try:
        file_name = AGENT_PROMPT_FILES[agent_name]
    except KeyError as exc:
        raise PromptLoaderError(f"Unknown agent_name: {agent_name}") from exc
    return Path(prompts_dir or DEFAULT_PROMPTS_DIR) / file_name


def load_base_prompt(
    agent_name: str,
    prompts_dir: str | Path | None = None,
) -> str:
    prompt_path = get_prompt_path(agent_name, prompts_dir=prompts_dir)
    if not prompt_path.exists():
        raise PromptLoaderError(f"Base prompt file does not exist: {prompt_path}")
    return prompt_path.read_text(encoding="utf-8")

