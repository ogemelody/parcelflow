from datetime import UTC, datetime, timedelta

import pytest

from parcelflow.ingestion.dlt_pipeline import IngestionSummary
from parcelflow.monitoring.quality_gate import (
    QualityGateError,
    assert_quality_gate,
    evaluate_ingestion_quality,
)

THRESHOLDS = {
    "freshness": {"max_minutes": 180},
    "volume": {"min_received_units": 1, "max_received_units": 1_000},
    "quality": {"max_quarantine_rate": 0.20},
    "reconciliation": {"require_balanced_receipts": True},
}


def make_summary(*, quarantined_units: int = 50) -> IngestionSummary:
    now = datetime(2026, 12, 4, 12, 0, tzinfo=UTC)
    return IngestionSummary(
        ingestion_run_id="RUN-1",
        source_file_hash="hash",
        archive_path="archive.csv",
        archive_already_existed=False,
        received_units=500,
        accepted_units=500 - quarantined_units,
        quarantined_units=quarantined_units,
        accepted_records=1,
        quarantined_records=1 if quarantined_units else 0,
        correction_records=0,
        contract_version=1,
        source_max_received_at=now - timedelta(minutes=30),
        completed_at=now,
        load_package_id="load-1",
    )


def test_healthy_ingestion_passes_publication_gate() -> None:
    summary = make_summary()
    result = evaluate_ingestion_quality(summary, THRESHOLDS, evaluated_at=summary.completed_at)
    assert result.passed
    assert result.quarantine_rate == 0.10


def test_quarantine_threshold_blocks_publication() -> None:
    summary = make_summary(quarantined_units=150)
    result = evaluate_ingestion_quality(summary, THRESHOLDS, evaluated_at=summary.completed_at)
    assert result.status == "FAIL"
    assert "QUARANTINE_RATE_EXCEEDED" in result.reasons
    with pytest.raises(QualityGateError, match="Publication blocked"):
        assert_quality_gate(result)

