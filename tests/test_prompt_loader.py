import pytest

from backend.prompts.prompt_loader import PromptLoaderError, load_base_prompt


@pytest.mark.parametrize(
    ("agent_name", "expected_title"),
    [
        ("OrchestratorAgent", "# OrchestratorAgent Base Prompt"),
        ("ClarificationAgent", "# ClarificationAgent Base Prompt"),
        ("InterventionAgent", "# InterventionAgent Base Prompt"),
        ("MemoryAgent", "# MemoryAgent Base Prompt"),
    ],
)
def test_load_base_prompt_reads_expected_agent_prompt(agent_name, expected_title):
    prompt = load_base_prompt(agent_name)

    assert expected_title in prompt
    assert agent_name in prompt


def test_load_base_prompt_rejects_unknown_agent():
    with pytest.raises(PromptLoaderError):
        load_base_prompt("UnknownAgent")


def test_load_base_prompt_rejects_missing_prompt_file(tmp_path):
    with pytest.raises(PromptLoaderError):
        load_base_prompt("OrchestratorAgent", prompts_dir=tmp_path)

