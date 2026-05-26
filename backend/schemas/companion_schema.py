from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas.common_schema import ApiError


CompanionNextAction = Literal[
    "clarify",
    "intervene",
    "memory_update",
    "finalize",
    "safe_fallback",
]
CompanionRequestType = Literal[
    "event_append",
    "memory_upsert",
    "goal_update",
]

COMPANION_TASK_STATUSES = {
    "pending",
    "need_user_input",
    "need_more_work",
    "ready_to_finalize",
    "done",
    "failed",
}


class CompanionBaseModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CompanionInteractRequest(CompanionBaseModel):
    user_id: str
    message: str


class CompanionInteractResponse(CompanionBaseModel):
    success: bool
    user_visible_response: str
    final_action: str
    interaction_type: str
    mutation_result: dict[str, Any] = Field(default_factory=dict)
    error: ApiError | None = None


class CompanionUserInput(CompanionBaseModel):
    user_id: str
    message: str


class LoadedContext(CompanionBaseModel):
    active_goal: dict[str, Any] | None = None
    relevant_memories: list[dict[str, Any]] = Field(default_factory=list)
    recent_events: list[dict[str, Any]] = Field(default_factory=list)


class OrchestrationState(CompanionBaseModel):
    step_count: int = 0
    max_step_budget: int = 4
    next_action: CompanionNextAction | None = None
    task_status: str = "pending"
    route_history: list[dict[str, Any]] = Field(default_factory=list)


class EventAppendPayload(CompanionBaseModel):
    user_id: str
    event_type: str
    content: str
    event_id: str | None = None
    goal_id: str | None = None
    payload: dict[str, Any] | list[Any] = Field(default_factory=dict)
    source: str | None = None
    source_agent: str | None = None
    created_at: str | None = None


class MemoryUpsertPayload(CompanionBaseModel):
    user_id: str
    memory_type: str
    content: str
    evidence: dict[str, Any] | list[Any]
    source: str
    memory_id: str | None = None
    goal_id: str | None = None
    condition_text: str | None = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    status: Literal["candidate", "active", "deprecated", "rejected"] = "candidate"
    created_at: str | None = None
    updated_at: str | None = None


class GoalUpdatePayload(CompanionBaseModel):
    user_id: str
    current_goal_snapshot: dict[str, Any]
    evidence: dict[str, Any] | list[Any]
    source: str
    goal_id: str | None = None
    updated_at: str | None = None


CompanionPayload = EventAppendPayload | MemoryUpsertPayload | GoalUpdatePayload


class CompanionUpdateRequest(CompanionBaseModel):
    request_type: CompanionRequestType
    payload: CompanionPayload | dict[str, Any]

    @model_validator(mode="after")
    def parse_payload_by_request_type(self) -> "CompanionUpdateRequest":
        payload_schema_by_type = {
            "event_append": EventAppendPayload,
            "memory_upsert": MemoryUpsertPayload,
            "goal_update": GoalUpdatePayload,
        }
        payload_schema = payload_schema_by_type[self.request_type]
        if isinstance(self.payload, payload_schema):
            return self
        if isinstance(self.payload, CompanionBaseModel):
            payload_data = self.payload.model_dump()
        elif isinstance(self.payload, dict):
            payload_data = self.payload
        else:
            raise ValueError("CompanionUpdateRequest payload must be an object.")
        self.payload = payload_schema(**payload_data)
        return self


class CompanionAgentOutput(CompanionBaseModel):
    agent_name: str
    output_type: str
    user_visible_response: str = ""
    update_requests: list[CompanionUpdateRequest] = Field(default_factory=list)
    task_status: str = "pending"
    next_suggestion: str | None = None


class OrchestratorDecision(CompanionBaseModel):
    agent_name: Literal["OrchestratorAgent"] = "OrchestratorAgent"
    next_action: CompanionNextAction
    reason: str | None = None
    task_status: str = "pending"


class CompanionTurnResult(CompanionBaseModel):
    success: bool
    user_visible_response: str
    final_action: str
    internal_status: str
    step_count: int = 0
    validation_result: dict[str, Any] = Field(default_factory=dict)
    mutation_result: dict[str, Any] = Field(default_factory=dict)
    committed_updates: list[str] = Field(default_factory=list)
    skipped_updates: list[str] = Field(default_factory=list)


class CompanionState(CompanionBaseModel):
    user_input: CompanionUserInput
    loaded_context: LoadedContext = Field(default_factory=LoadedContext)
    orchestration_state: OrchestrationState = Field(
        default_factory=OrchestrationState
    )
    agent_outputs: dict[str, Any] = Field(default_factory=dict)
    pending_update_requests: list[CompanionUpdateRequest] = Field(
        default_factory=list
    )
    user_visible_response: str | None = None
