from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

SUPPORTED_CONTRACT_VERSIONS = {1, 2}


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
    optional_source_columns: tuple[str, ...]
    canonical_defaults: dict[str, str]
    business_key: tuple[str, ...]
    date_formats: dict[str, str]
    positive_quantity: bool
    allowed_units: tuple[str, ...]
    schema_change_type: str
    previous_version: int | None

    @classmethod
    def from_yaml(cls, path: Path) -> ProviderContract:
        raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
        version = int(raw["contract_version"])
        if version not in SUPPORTED_CONTRACT_VERSIONS:
            raise ContractError(
                f"Unsupported contract version {version}; "
                f"supported={sorted(SUPPORTED_CONTRACT_VERSIONS)}"
            )
        source = raw.get("source", {})
        quality = raw.get("quality", {})
        if source.get("format") != "csv":
            raise ContractError("The MVP supports CSV provider contracts only")
        compatibility = raw.get("compatibility", {})
        contract = cls(
            provider_id=str(raw["provider_id"]),
            contract_name=str(raw["contract_name"]),
            contract_version=version,
            delimiter=str(source.get("delimiter", ",")),
            encoding=str(source.get("encoding", "utf-8")),
            column_mapping=dict(raw["column_mapping"]),
            required_source_columns=tuple(raw["required_source_columns"]),
            optional_source_columns=tuple(raw.get("optional_source_columns", [])),
            canonical_defaults={
                str(key): str(value) for key, value in raw.get("canonical_defaults", {}).items()
            },
            business_key=tuple(raw["business_key"]),
            date_formats=dict(raw["date_formats"]),
            positive_quantity=bool(quality.get("positive_quantity", True)),
            allowed_units=tuple(quality.get("allowed_units", [])),
            schema_change_type=str(compatibility.get("change_type", "initial")),
            previous_version=(
                int(compatibility["previous_version"])
                if compatibility.get("previous_version") is not None
                else None
            ),
        )
        if version > 1:
            contract._assert_declared_additive_evolution(path)
        return contract

    def _assert_declared_additive_evolution(self, path: Path) -> None:
        if self.schema_change_type != "additive" or self.previous_version != self.contract_version - 1:
            raise ContractError(
                "Contract evolution must declare the immediately previous version and additive change"
            )
        previous_path = path.with_name(
            path.name.replace(
                f"_v{self.contract_version}.yml",
                f"_v{self.previous_version}.yml",
            )
        )
        if not previous_path.exists():
            raise ContractError(f"Previous contract is required for compatibility check: {previous_path}")
        previous = ProviderContract.from_yaml(previous_path)
        if self.provider_id != previous.provider_id or self.contract_name != previous.contract_name:
            raise ContractError("Additive contract cannot change provider or contract identity")
        if self.business_key != previous.business_key:
            raise ContractError("Additive contract cannot change the composite business key")
        if not set(previous.required_source_columns).issubset(self.required_source_columns):
            raise ContractError("Additive contract cannot remove a previously required source column")
        for source_column in previous.required_source_columns:
            if self.column_mapping.get(source_column) != previous.column_mapping.get(source_column):
                raise ContractError(
                    f"Additive contract cannot remap required column {source_column}"
                )

    def assert_headers(self, headers: list[str] | None) -> None:
        observed = set(headers or [])
        missing = [column for column in self.required_source_columns if column not in observed]
        if missing:
            raise ContractError(f"Batch rejected; missing required columns: {', '.join(missing)}")

