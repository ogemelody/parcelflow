from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


SUPPORTED_CONTRACT_VERSION = 1


class ContractError(ValueError):
    """Raised when a provider contract cannot safely govern ingestion."""


@dataclass(frozen=True)
class ProviderContract:
    provider_id: str
    contract_name: str
    contract_version: int
    delimiter: str
    encoding: str
    column_mapping: dict[str, str]
    required_source_columns: tuple[str, ...]
    business_key: tuple[str, ...]
    date_formats: dict[str, str]
    positive_quantity: bool
    allowed_units: tuple[str, ...]

    @classmethod
    def from_yaml(cls, path: Path) -> "ProviderContract":
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        version = int(raw["contract_version"])
        if version != SUPPORTED_CONTRACT_VERSION:
            raise ContractError(
                f"Unsupported contract version {version}; supported={SUPPORTED_CONTRACT_VERSION}"
            )
        source = raw.get("source", {})
        quality = raw.get("quality", {})
        if source.get("format") != "csv":
            raise ContractError("The MVP supports CSV provider contracts only")
        return cls(
            provider_id=str(raw["provider_id"]),
            contract_name=str(raw["contract_name"]),
            contract_version=version,
            delimiter=str(source.get("delimiter", ",")),
            encoding=str(source.get("encoding", "utf-8")),
            column_mapping=dict(raw["column_mapping"]),
            required_source_columns=tuple(raw["required_source_columns"]),
            business_key=tuple(raw["business_key"]),
            date_formats=dict(raw["date_formats"]),
            positive_quantity=bool(quality.get("positive_quantity", True)),
            allowed_units=tuple(quality.get("allowed_units", [])),
        )

    def assert_headers(self, headers: list[str] | None) -> None:
        observed = set(headers or [])
        missing = [column for column in self.required_source_columns if column not in observed]
        if missing:
            raise ContractError(f"Batch rejected; missing required columns: {', '.join(missing)}")

