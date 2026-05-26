from typing import Any

from pydantic import BaseModel, Field


class P0EvalCase(BaseModel):
    """P0EvalCase（P0 评估用例）defines a future eval（评估） input shape."""

    case_id: str
    description: str
    input_payload: dict[str, Any] = Field(default_factory=dict)
    expected: dict[str, Any] = Field(default_factory=dict)


class P0EvalResult(BaseModel):
    """P0EvalResult（P0 评估结果）keeps eval（评估） output consistent."""

    success: bool
    case_id: str
    actual: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)
