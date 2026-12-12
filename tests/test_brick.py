"""Brick class registry and resolution tests."""

from __future__ import annotations

import pytest

from haystack_sdk import (
    BRICK_VERSION,
    BrickClass,
    brick_class_kind,
    find_brick_class,
    normalize_brick_class,
    validate_brick_class,
)
from haystack_sdk.brick import iter_brick_classes, jaccard_similarity


@pytest.mark.parametrize(
    ("markers", "expected_qname", "expected_conf"),
    [
        (["air", "point", "sensor", "temp"], "brick:Air_Temperature_Sensor", 1.0),
        # his/cur/writable say how a point is read, not what it is; they must not block an exact match.
        (["air", "cur", "his", "point", "sensor", "temp", "writable"], "brick:Air_Temperature_Sensor", 1.0),
        # Most specific covering mapping wins over a narrower subset.
        (["air", "discharge", "his", "point", "sensor", "temp"], "brick:Discharge_Air_Temperature_Sensor", 1.0),
        # Inherited equipment markers from a parent asset must not turn a point into equipment.
        (["ahu", "air", "equip", "fan", "point", "run", "sensor"], "brick:Fan_On_Off_Status", 1.0),
        (["ahu", "air", "equip"], "brick:AHU", 1.0),
        (["totally", "unknown", "tags"], None, 0.0),
        (["temp"], None, 0.0),
    ],
)
def test_find_brick_class_exact_covering_and_miss(
    markers: list[str], expected_qname: str | None, expected_conf: float
) -> None:
    assert find_brick_class(markers) == (expected_qname, expected_conf)


def test_fuzzy_fallback_and_threshold() -> None:
    # Ambiguous covering mappings fall back to fuzzy scoring.
    qname, conf = find_brick_class(["air", "point", "sensor", "sp", "temp", "zone"])
    assert qname in {"brick:Zone_Air_Temperature_Sensor", "brick:Zone_Air_Temperature_Setpoint"}
    assert 0.5 <= conf < 1.0

    # No covering mapping falls back to fuzzy scoring and honors min_confidence.
    water_qname, water_conf = find_brick_class(["his", "point", "sensor", "temp", "water"])
    assert water_qname is not None and 0.5 <= water_conf < 1.0
    assert find_brick_class(["his", "point", "sensor", "temp", "water"], min_confidence=0.95) == (None, 0.0)


def test_extra_classes_injected() -> None:
    extra = (
        BrickClass(
            name="custom-thing",
            display_name="Custom",
            haystack_tags=("custom", "marker"),
            brick_class="brick:Custom_Thing",
        ),
    )
    assert find_brick_class(["custom", "marker"], extra=extra) == ("brick:Custom_Thing", 1.0)


def test_jaccard_similarity() -> None:
    assert jaccard_similarity(["a", "b"], ["a", "b"]) == 1.0
    assert jaccard_similarity(["a", "b"], ["a", "c"]) == pytest.approx(1 / 3)
    assert jaccard_similarity([], []) == 0.0


def test_registry_classes_exist_in_bundled_brick() -> None:
    entries = list(iter_brick_classes())
    assert entries
    for entry in entries:
        kind = brick_class_kind(entry.brick_class)
        assert kind is not None, entry.brick_class
        assert (kind == "point") == ("point" in entry.haystack_tags), entry


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("brick:AHU", "brick:AHU"),
        ("Chiller", "brick:Chiller"),
        ("https://brickschema.org/schema/Brick#Pump", "brick:Pump"),
        # Any class of the bundled ontology, not only the registry's.
        ("brick:Chilled_Water_Valve", "brick:Chilled_Water_Valve"),
        ("brick:UPS", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_and_validate_brick_class(raw: str | None, expected: str | None) -> None:
    assert normalize_brick_class(raw) == expected
    if isinstance(raw, str):
        assert validate_brick_class(raw) is (expected is not None)


@pytest.mark.parametrize(
    ("qname", "expected_kind"),
    [
        ("brick:Air_Handler_Unit", "equipment"),
        ("brick:Supply_Air_Temperature_Sensor", "point"),
        ("brick:Site", "location"),
        ("brick:Chilled_Water_System", "system"),
        ("brick:Made_Up_Thing", None),
    ],
)
def test_brick_class_kind_and_version(qname: str, expected_kind: str | None) -> None:
    assert brick_class_kind(qname) == expected_kind
    assert BRICK_VERSION.startswith("1.4")
