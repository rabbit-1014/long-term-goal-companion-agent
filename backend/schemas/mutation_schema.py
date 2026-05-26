from pydantic import BaseModel, Field


class MutationResult(BaseModel):
    """MutationResult describes committed or skipped state updates."""

    success: bool
    committed_updates: list[str] = Field(default_factory=list)
    skipped_updates: list[str] = Field(default_factory=list)
    error_message: str | None = None
