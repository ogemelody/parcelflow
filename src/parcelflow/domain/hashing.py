from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def deterministic_hash(values: Mapping[str, Any]) -> str:
    return sha256_bytes(canonical_json(values).encode("utf-8"))


def composite_key(values: Mapping[str, Any], key_fields: Sequence[str]) -> str:
    missing = [field for field in key_fields if values.get(field) in (None, "")]
    if missing:
        raise ValueError(f"Business key fields cannot be empty: {', '.join(missing)}")
    key_payload = {field: str(values[field]).strip() for field in key_fields}
    return deterministic_hash(key_payload)

