from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from parcelflow.ingestion.dlt_pipeline import IngestionSummary


class QualityGateError(RuntimeError):
    """A deterministic data-quality failure that must block publication."""


@dataclass(frozen=True)
class QualityGateResult:
    status: str
    received_units: int
    accepted_units: int
    quarantined_units: int
    quarantine_rate: float
    freshness_minutes: float | None
    correction_records: int
    reasons: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return self.status == "PASS"


def load_thresholds(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def evaluate_ingestion_quality(
    summary: IngestionSummary,
    thresholds: dict[str, Any],
    *,
    evaluated_at: datetime | None = None,
) -> QualityGateResult:
    evaluated_at = evaluated_at or datetime.now(UTC)
    received = summary.received_units
    quarantine_rate = summary.quarantined_units / received if received else 0.0
    source_time = summary.source_max_received_at
    if source_time is not None and source_time.tzinfo is None:
        source_time = source_time.replace(tzinfo=UTC)
    freshness_minutes = (
        max(0.0, (evaluated_at - source_time).total_seconds() / 60)
        if source_time is not None
        else None
    )
    reasons: list[str] = []
    if received < int(thresholds["volume"]["min_received_units"]):
        reasons.append("VOLUME_BELOW_MINIMUM")
    if received > int(thresholds["volume"]["max_received_units"]):
        reasons.append("VOLUME_ABOVE_MAXIMUM")
    if quarantine_rate > float(thresholds["quality"]["max_quarantine_rate"]):
        reasons.append("QUARANTINE_RATE_EXCEEDED")
    if freshness_minutes is None:
        reasons.append("SOURCE_FRESHNESS_UNKNOWN")
    elif freshness_minutes > float(thresholds["freshness"]["max_minutes"]):
        reasons.append("SOURCE_DATA_STALE")
    if (
        thresholds["reconciliation"].get("require_balanced_receipts", True)
        and summary.accepted_units + summary.quarantined_units != received
    ):
        reasons.append("RECEIPT_RECONCILIATION_FAILED")
    return QualityGateResult(
        status="PASS" if not reasons else "FAIL",
        received_units=received,
        accepted_units=summary.accepted_units,
        quarantined_units=summary.quarantined_units,
        quarantine_rate=quarantine_rate,
        freshness_minutes=freshness_minutes,
        correction_records=summary.correction_records,
        reasons=tuple(reasons),
    )


def assert_quality_gate(result: QualityGateResult) -> None:
    if not result.passed:
        raise QualityGateError(f"Publication blocked: {', '.join(result.reasons)}")

