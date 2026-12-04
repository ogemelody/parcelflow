from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum

from parcelflow.ingestion.contracts import ContractError
from parcelflow.monitoring.quality_gate import QualityGateError


class FailureDisposition(StrEnum):
    RETRY = "RETRY"
    FAIL_FAST = "FAIL_FAST"


class TransientPipelineError(RuntimeError):
    """Retryable dependency or infrastructure failure."""


def classify_failure(error: BaseException) -> FailureDisposition:
    if isinstance(error, (ContractError, QualityGateError, ValueError)):
        return FailureDisposition.FAIL_FAST
    if isinstance(error, (TransientPipelineError, TimeoutError, ConnectionError, OSError)):
        return FailureDisposition.RETRY
    return FailureDisposition.FAIL_FAST


def execute_with_retry[T](operation: Callable[[], T], *, max_attempts: int = 3) -> T:
    """Small deterministic harness used to prove the Airflow retry policy."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least one")
    for attempt in range(1, max_attempts + 1):
        try:
            return operation()
        except Exception as error:
            if classify_failure(error) is FailureDisposition.FAIL_FAST or attempt == max_attempts:
                raise
    raise AssertionError("unreachable")

