from typing import Any

from pydantic import BaseModel, Field


class SkeletonRunRequest(BaseModel):
    user_id: str
    input_type: str
    message: str


class ApiError(BaseModel):
    """ApiError（接口错误）is the shared error payload for future API（接口） responses."""

    error_code: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


class UnifiedApiResponse(BaseModel):
    """UnifiedApiResponse（统一接口响应）keeps future API（接口） output stable."""

    success: bool
    status: str
    data: dict[str, Any] = Field(default_factory=dict)
    ui_log: list[str] = Field(default_factory=list)
    error: ApiError | None = None
