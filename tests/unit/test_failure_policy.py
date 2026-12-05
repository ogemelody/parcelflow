import pytest

from parcelflow.ingestion.contracts import ContractError
from parcelflow.orchestration.failure_policy import (
    FailureDisposition,
    TransientPipelineError,
    classify_failure,
    execute_with_retry,
)


def test_transient_failure_recovers_on_retry() -> None:
    attempts = 0

    def flaky_operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise TransientPipelineError("warehouse temporarily unavailable")
        return "recovered"

    assert execute_with_retry(flaky_operation, max_attempts=3) == "recovered"
    assert attempts == 2


def test_contract_failure_is_fail_fast() -> None:
    attempts = 0

    def invalid_contract() -> None:
        nonlocal attempts
        attempts += 1
        raise ContractError("missing required column")

    with pytest.raises(ContractError):
        execute_with_retry(invalid_contract, max_attempts=3)
    assert attempts == 1
    assert classify_failure(ContractError("bad schema")) is FailureDisposition.FAIL_FAST

