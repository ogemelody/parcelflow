from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from parcelflow.domain.planning import create_production_plan
from parcelflow.ingestion.archive import archive_source
from parcelflow.ingestion.contracts import ProviderContract
from parcelflow.ingestion.normalizer import normalize_receipt_file


ROOT = Path(__file__).resolve().parents[1]


def run_core_demo() -> dict[str, object]:
    source = ROOT / "data" / "input" / "warehouse_receipts_flagship.csv"
    archive = archive_source(source, ROOT / "data" / "raw" / "archive")
    contract = ProviderContract.from_yaml(
        ROOT / "config" / "providers" / "spring_gds_receipts_v1.yml"
    )
    receipt = normalize_receipt_file(
        source,
        contract,
        source_file_hash=archive.source_file_hash,
        ingestion_run_id="CORE-DEMO",
    )
    plan = create_production_plan(
        request_id="REQ-2026-1203",
        parcel_type_id="BISCUIT-RESCUE-PARCEL",
        requested_parcels=400,
        available_component_units=receipt.accepted_units,
        units_per_parcel=2,
        production_capacity=500,
    )
    return {
        "source_preserved": True,
        "replay_detected": archive.already_existed,
        "source_file_hash": archive.source_file_hash,
        "receipt": {
            "expected_units": 800,
            "confirmed_units": receipt.received_units,
            "validated_units": receipt.accepted_units,
            "quarantined_units": receipt.quarantined_units,
            "quarantine_reasons": [row.reason_code for row in receipt.quarantined],
        },
        "plan": asdict(plan),
    }


def _json_default(value: object) -> str:
    if isinstance(value, (datetime, date, Path)):
        return str(value)
    raise TypeError(f"Cannot serialize {type(value).__name__}")


if __name__ == "__main__":
    print(json.dumps(run_core_demo(), indent=2, default=_json_default))

