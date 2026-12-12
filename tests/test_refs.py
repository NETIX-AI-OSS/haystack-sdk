"""Ref parsing, validation, normalization, and encoding tests."""

from __future__ import annotations

import pytest

from haystack_sdk import Ref, is_ref, normalize_ref, parse_ref


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("@abc", Ref(id="abc")),
        ("  @abc  ", Ref(id="abc")),
        ("@abc Pump-1", Ref(id="abc", dis="Pump-1")),
        ('@abc "Pump 1"', Ref(id="abc", dis="Pump 1")),
        ("r:abc", Ref(id="abc")),
        ("r:abc Pump 1", Ref(id="abc", dis="Pump 1")),
    ],
)
def test_parse_ref_formats(raw: str, expected: Ref) -> None:
    assert parse_ref(raw) == expected


@pytest.mark.parametrize("raw", ["not-a-ref", "", "@", "r:", "@bad!id"])
def test_parse_ref_invalid_raises(raw: str) -> None:
    with pytest.raises(ValueError):
        parse_ref(raw)


@pytest.mark.parametrize("bad_id", ["", "bad chars!"])
def test_ref_invalid_id_raises(bad_id: str) -> None:
    with pytest.raises(ValueError):
        Ref(id=bad_id)


@pytest.mark.parametrize(
    ("value", "expected"),
    [("@abc", True), ("r:abc", True), ("plain", False), (42, False), (None, False)],
)
def test_is_ref(value: object, expected: bool) -> None:
    assert is_ref(value) is expected


def test_normalize_and_wire_encodings() -> None:
    assert normalize_ref("@abc") == "r:abc"
    assert normalize_ref("r:abc") == "r:abc"
    assert normalize_ref("@abc Pump") == "r:abc Pump"

    bare = Ref("abc")
    labeled = Ref("abc", "Pump")
    assert bare.to_zinc() == "@abc"
    assert labeled.to_zinc() == '@abc "Pump"'
    assert bare.to_json() == "r:abc"
    assert labeled.to_json() == "r:abc Pump"
    # Trio refs are bare; dis comes from a separate `dis` line.
    assert labeled.to_trio() == "@abc"
