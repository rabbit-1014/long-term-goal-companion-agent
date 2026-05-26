# Long-term Goal Companion Agent

Long-term Goal Companion Agent is a multi-agent backend and minimal web demo for long-term goal companionship. It is designed to help a user continue a long-running goal through context loading, controlled orchestration, user-facing intervention, memory, and strictly validated state updates.

This project is not a daily task-pack generator. The current architecture centers on a Companion Agent workflow with clear agent boundaries and controlled persistence.

## What It Does

- Loads a user's current goal snapshot, active memories, recent events, and current input into `CompanionState`.
- Uses `OrchestratorAgent` to decide the next action.
- Calls specialized child agents:
  - `ClarificationAgent`
  - `InterventionAgent`
  - `MemoryAgent`
- Stores child-agent outputs temporarily during orchestration.
- Validates all update requests before persistence.
- Supports the three allowed update types:
  - `event_append`
  - `goal_update`
  - `memory_upsert`
- Provides a safe `dry_run` workflow mode for real LLM testing without writing business data.
- Exposes a minimal API and a small frontend demo that displays only `user_visible_response`.

## Architecture

```text
User input
-> Context Loader
-> CompanionState
-> OrchestratorAgent
-> ClarificationAgent / InterventionAgent / MemoryAgent
-> pending_agent_outputs
-> finalize / safe_fallback
-> validate_companion_agent_output
-> run_mutation_node
-> Repository
-> SQLite
```

In the public demo API, `commit_mode` defaults to `dry_run`, so the workflow validates candidate updates but does not write them into the project database.

## Core Components

### Agents

- `OrchestratorAgent`: routes the turn and chooses `clarify`, `intervene`, `memory_update`, `finalize`, or `safe_fallback`.
- `ClarificationAgent`: handles necessary clarification and goal structure.
- `InterventionAgent`: generates the user-visible response.
- `MemoryAgent`: evaluates whether long-term memory should be written.

### Validator And Mutation Boundary

Agents never write directly to SQLite. Structured outputs go through:

```text
CompanionAgentOutput
-> validate_companion_agent_output
-> run_mutation_node
-> Repository
-> SQLite
```

The validator enforces request type validity and agent permissions. The Mutation Node executes validated updates only; it does not guess field aliases or repair malformed payloads.

### Prompt And Interaction Skill Design

Interaction Skill is a modular prompt strategy layer. Base prompts define each agent's identity, permissions, boundaries, and output shape. Skills define reusable interaction strategies such as low-motivation starts, learning feedback, emotional stabilization, review adjustment, multi-intent routing, and fallback judgment.

This keeps prompt design manageable:

- Avoids making base prompts too large.
- Reduces interference between unrelated strategies.
- Allows selected skills to be injected only when relevant.

The Skill Registry controls which skills each agent is allowed to use, and the Prompt Builder injects only selected skill text into the final prompt.

## Current Capabilities

- Real LLM integration through an OpenAI-compatible client.
- DeepSeek flash smoke and single-agent tests.
- Real workflow `dry_run` tests.
- Candidate generation tests for `event_append`, `goal_update`, and `memory_upsert`.
- Temporary SQLite commit/readback tests.
- Long-term memory influence evaluation.
- Minimal FastAPI API.
- Minimal native HTML/CSS/JavaScript frontend demo.
- Lightweight file logging.
- Database pollution checks.

## Current Limits

- The public API only supports `commit_mode="dry_run"`.
- Real business commit is intentionally not open in the demo API.
- The frontend displays only `user_visible_response`.
- Login, registration, permissions, and multi-user product features are not implemented.
- No RAG, browser, MCP, external search, or file-question-answering tools are connected.

## Requirements

- Python 3.11+
- Dependencies in `requirements.txt`
- Optional real LLM API key for smoke and real LLM tests

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

If you use the bundled Codex runtime in this workspace, set:

```powershell
$env:PYTHONPATH = Join-Path (Get-Location) ".python_deps"
```

## Environment Variables

Copy `.env.example` to your local environment manager or set variables in your shell. Do not commit real secrets.

```text
LLM_PROVIDER=deepseek
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-v4-flash
LLM_API_KEY=
DEEPSEEK_API_KEY=
LLM_TIMEOUT_SECONDS=60
LLM_MAX_TOKENS=2048
LLM_TEMPERATURE=0.2
LLM_JSON_MODE=true
LLM_THINKING=disabled
RUN_LLM_SMOKE_TESTS=0
```

`LLM_API_KEY` is preferred. `DEEPSEEK_API_KEY` is supported as a fallback.

## Run The Backend And Frontend Demo

Start FastAPI:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open the frontend:

```text
http://127.0.0.1:8000/
```

The frontend sends:

```json
{
  "user_id": "demo_user",
  "user_input": "我今天不想学了，帮我开始一下",
  "commit_mode": "dry_run"
}
```

to:

```text
POST /api/companion/turn
```

and displays only:

```json
{
  "user_visible_response": "..."
}
```

## API Example

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri "http://127.0.0.1:8000/api/companion/turn" `
  -ContentType "application/json" `
  -Body '{"user_id":"demo_user","user_input":"我今天不想学了，帮我开始一下","commit_mode":"dry_run"}'
```

## Tests

Run the normal test suite without real LLM calls:

```powershell
$env:RUN_LLM_SMOKE_TESTS = $null
python -m pytest tests
```

Run only API tests:

```powershell
$env:RUN_LLM_SMOKE_TESTS = $null
python -m pytest tests/test_companion_api.py -q
```

Real LLM tests are skipped by default. To run them intentionally:

```powershell
$env:RUN_LLM_SMOKE_TESTS = "1"
$env:LLM_API_KEY = "<your API key>"
python -m pytest tests/test_deepseek_smoke.py tests/test_llm_single_agent_smoke.py -q
```

Do not print or commit real API keys.

## Safety Notes

The following files should not be committed:

- `.env`
- `logs/app.log`
- `data/app.db`
- `*.db`
- `*.sqlite`
- `*.sqlite3`
- `__pycache__/`
- `.pytest_cache/`

The repository keeps `logs/.gitkeep` and `data/.gitkeep` so the directories exist without committing runtime data.

