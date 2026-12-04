from parcelflow.domain.hashing import composite_key, deterministic_hash


def test_hash_is_independent_of_mapping_order() -> None:
    assert deterministic_hash({"b": 2, "a": 1}) == deterministic_hash({"a": 1, "b": 2})


def test_composite_key_is_stable() -> None:
    row = {"provider_id": "P1", "delivery_id": "D1", "line_id": "1"}
    fields = ("provider_id", "delivery_id", "line_id")
    assert composite_key(row, fields) == composite_key(row.copy(), fields)

