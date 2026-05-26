from pathlib import Path

from backend.schemas.companion_schema import (
    CompanionState,
    CompanionUserInput,
    LoadedContext,
)
from backend.storage import repositories


DEFAULT_RECENT_EVENTS_LIMIT = 10


def load_companion_state(
    user_id: str,
    user_input: str,
    recent_events_limit: int = DEFAULT_RECENT_EVENTS_LIMIT,
    db_path: str | Path | None = None,
) -> CompanionState:
    """Build the minimal CompanionState for Agent execution."""
    active_goal = repositories.get_active_goal(user_id, db_path=db_path)
    active_memories = repositories.get_active_memories(user_id, db_path=db_path)
    recent_events = repositories.get_recent_event_records(
        user_id,
        limit=recent_events_limit,
        db_path=db_path,
    )

    return CompanionState(
        user_input=CompanionUserInput(user_id=user_id, message=user_input),
        loaded_context=LoadedContext(
            active_goal=active_goal,
            relevant_memories=active_memories,
            recent_events=recent_events,
        ),
    )
