from pathlib import Path

from parcelflow.ingestion.archive import archive_source
from parcelflow.ingestion.contracts import ProviderContract
from parcelflow.ingestion.normalizer import normalize_receipt_file


ROOT = Path(__file__).resolve().parents[2]


def test_flagship_receipt_is_partially_quarantined(tmp_path: Path) -> None:
    source = ROOT / "data" / "input" / "warehouse_receipts_flagship.csv"
    archive = archive_source(source, tmp_path / "archive")
    contract = ProviderContract.from_yaml(
        ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml"
    )
    result = normalize_receipt_file(
        source,
        contract,
        source_file_hash=archive.source_file_hash,
        ingestion_run_id="TEST-RUN",
    )
    assert result.received_units == 500
    assert result.accepted_units == 450
    assert result.quarantined_units == 50
    assert len(result.accepted) == 1
    assert len(result.quarantined) == 1
    assert result.quarantined[0].reason_code == "MISSING_BEST_BEFORE_DATE"


def test_archiving_same_bytes_is_idempotent(tmp_path: Path) -> None:
    source = ROOT / "data" / "input" / "warehouse_receipts_flagship.csv"
    first = archive_source(source, tmp_path / "archive")
    second = archive_source(source, tmp_path / "archive")
    assert first.source_file_hash == second.source_file_hash
    assert first.archive_path == second.archive_path
    assert first.already_existed is False
    assert second.already_existed is True
    assert len(list((tmp_path / "archive").glob("*.csv"))) == 1

