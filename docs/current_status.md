# Project 3 Current Status

Current date: 2026-05-27

## Current Position

Project 3 is now a Long-term Goal Companion Agent system. The old daily `task_pack` route is deprecated and is not the product direction.

The current main chain is:

```text
CompanionAgentOutput
-> validate_companion_agent_output
-> run_mutation_node
-> Repository
-> SQLite
```

Allowed system-side update request types remain:

```text
event_append
goal_update
memory_upsert
```

No new request type is open.

## Completed Phases

Phase 5 completed:

```text
5A Definition document / main workflow lock
5B Context Loader + CompanionState
5C Agent shell + workflow controller + finalize/fallback
5D Base prompts
5E Prompt Builder + Skill Loader + Skill Registry
5E.5 Pre-LLM integration check
5F LLM adapter and real single-agent / workflow dry-run tests
5G Real workflow health, candidate write stability, temporary DB commit/readback, and memory influence evaluation
```

Phase 6 completed:

```text
Minimal API layer
POST /api/companion/turn
Default commit_mode = dry_run
Real business commit is not exposed by the API
```

Phase 7 completed:

```text
Minimal native HTML/CSS/JavaScript frontend demo
Served by FastAPI
Calls POST /api/companion/turn
Displays only user_visible_response
```

## Current Runtime Surface

API endpoints:

```text
GET /api/health
POST /api/skeleton/run
POST /api/companion/turn
GET /
```

Frontend:

```text
http://127.0.0.1:8000/
```

The frontend does not display internal workflow fields, route history, agent names, prompts, skills, raw LLM responses, validator internals, or candidate update payloads.

## Current Architecture

Core agents:

```text
OrchestratorAgent
ClarificationAgent
InterventionAgent
MemoryAgent
```

Supporting layers:

```text
Context Loader
CompanionState / LoadedContext / OrchestrationState
Prompt Loader
Skill Registry
Skill Loader
Prompt Builder
OpenAI-compatible LLM client
AgentLLMRunner
Workflow Controller
Validator
Mutation Node
Repository
SQLite
Lightweight logging
```

## Important Boundaries

Current API default:

```text
commit_mode = dry_run
```

The API rejects real `commit` mode for now.

The frontend is intentionally small:

```text
user input
loading state
safe error message
user_visible_response
```

The frontend must not:

```text
choose an Agent
build update_requests
decide commit
handle memory / goal / event logic
display debug internals
```

## Testing Baseline

Recent verified baseline after Phase 7:

```text
tests/test_companion_api.py: passed
full pytest tests: passed
data/app.db: not generated
unexpected .db/.sqlite/.sqlite3 files: none
```

Final closeout should rerun the API test, full test suite, database pollution check, log check, and sensitive information scan before committing.

## GitHub-ready Notes

Expected commit candidates:

```text
backend/
frontend/
tests/
docs/
AGENTS.md
README.md
.gitignore
.env.example
pytest.ini
requirements.txt
data/.gitkeep
logs/.gitkeep
```

Do not commit:

```text
.env
logs/app.log
data/app.db
*.db
*.sqlite
*.sqlite3
__pycache__/
.pytest_cache/
```

