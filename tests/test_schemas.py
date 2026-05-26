import importlib

from backend.schemas.common_schema import ApiError, UnifiedApiResponse
from backend.schemas.mutation_schema import MutationResult


def test_unified_api_response_success_can_be_created():
    response = UnifiedApiResponse(
        success=True,
        status="ok",
        data={"goal_id": "goal_001"},
        ui_log=["created"],
    )

    assert response.success is True
    assert response.data["goal_id"] == "goal_001"
    assert response.error is None


def test_unified_api_response_failure_can_carry_api_error():
    response = UnifiedApiResponse(
        success=False,
        status="failed",
        error=ApiError(
            error_code="bad_request",
            message="Invalid request",
            details={"field": "goal_id"},
        ),
    )

    assert response.success is False
    assert response.error is not None
    assert response.error.details["field"] == "goal_id"


def test_mutation_result_can_be_created():
    result = MutationResult(
        success=True,
        committed_updates=["goal_updated"],
        skipped_updates=[],
    )

    assert result.success is True
    assert result.committed_updates == ["goal_updated"]
    assert result.error_message is None


def test_all_current_schema_modules_can_import():
    schema_modules = [
        "backend.schemas.common_schema",
        "backend.schemas.companion_schema",
        "backend.schemas.mutation_schema",
        "backend.schemas.eval_schema",
    ]

    for module_name in schema_modules:
        assert importlib.import_module(module_name)
