from pathlib import Path

import pytest

from parcelflow.ingestion.archive import archive_source
from parcelflow.ingestion.contracts import ContractError, ProviderContract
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
    assert result.quarantined[0].quarantine_record_key
    assert result.quarantined[0].quarantine_record_key != result.quarantined[0].source_record_hash


def test_archiving_same_bytes_is_idempotent(tmp_path: Path) -> None:
    source = ROOT / "data" / "input" / "warehouse_receipts_flagship.csv"
    first = archive_source(source, tmp_path / "archive")
    second = archive_source(source, tmp_path / "archive")
    assert first.source_file_hash == second.source_file_hash
    assert first.archive_path == second.archive_path
    assert first.already_existed is False
    assert second.already_existed is True
    assert len(list((tmp_path / "archive").glob("*.csv"))) == 1


def test_second_provider_uses_same_normalizer_with_different_schema(tmp_path: Path) -> None:
    source = ROOT / "data" / "input" / "northstar_receipts.csv"
    archive = archive_source(source, tmp_path / "archive")
    contract = ProviderContract.from_yaml(
        ROOT / "config" / "providers" / "northstar_receipts_v1.yml"
    )
    result = normalize_receipt_file(
        source,
        contract,
        source_file_hash=archive.source_file_hash,
        ingestion_run_id="TEST-NORTHSTAR",
    )
    assert len(result.accepted) == 2
    assert result.quarantined_units == 0
    assert result.accepted[0].provider_id == "NORTHSTAR_SYNTHETIC"
    assert result.accepted[0].batch_id == "LOT-NS-EARLY"
    assert result.accepted[0].unit_of_measure == "CASE"
    assert result.accepted[0].best_before_date.isoformat() == "2027-01-15"


def test_additive_v2_contract_accepts_correction_fields(tmp_path: Path) -> None:
    source = ROOT / "data" / "input" / "warehouse_receipts_correction_v2.csv"
    archive = archive_source(source, tmp_path / "archive")
    contract = ProviderContract.from_yaml(
        ROOT / "config" / "providers" / "spring_gds_receipts_v2.yml"
    )
    result = normalize_receipt_file(
        source,
        contract,
        source_file_hash=archive.source_file_hash,
        ingestion_run_id="TEST-V2",
    )
    assert result.accepted_units == 460
    assert result.accepted[0].contract_version == 2
    assert result.accepted[0].schema_change_type == "additive"
    assert result.accepted[0].country_of_origin == "DE"


def test_unsupported_contract_version_fails_before_normalization(tmp_path: Path) -> None:
    source = ROOT / "config" / "providers" / "spring_gds_receipts_v2.yml"
    invalid_contract = tmp_path / "unsupported.yml"
    invalid_contract.write_text(
        source.read_text(encoding="utf-8").replace("contract_version: 2", "contract_version: 99"),
        encoding="utf-8",
    )
    with pytest.raises(ContractError, match="Unsupported contract version 99"):
        ProviderContract.from_yaml(invalid_contract)
