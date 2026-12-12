"""Renderer and scalar-encoding tests: Zinc, Trio, JSON, Turtle, and JSON-LD."""

from __future__ import annotations

import json
from typing import Any

import pytest

from haystack_sdk import (
    parse_trio,
    parse_zinc,
    render_grid,
    render_json,
    render_jsonld,
    render_trio,
    render_turtle,
    render_zinc,
    tags_to_json_grid,
    tags_to_trio,
    tags_to_zinc,
)
from haystack_sdk.formats import encode_scalar_json, trio_encode_scalar, zinc_encode_scalar

SAMPLE_GRID = {
    "meta": {"ver": "3.0"},
    "cols": [{"name": "id"}, {"name": "site"}, {"name": "dis"}],
    "rows": [
        {"id": "r:1", "site": "m:", "dis": "Main"},
        {"id": "r:2", "site": "m:", "dis": "Annex"},
    ],
}

SITE = {"id": "r:@site-1 HQ", "site": "m:", "dis": "HQ"}
AHU = {"id": "@equip-7", "equip": "m:", "ahu": "m:", "air": "m:", "siteRef": "@site-1", "dis": "AHU-7"}
POINT_A = {"id": "r:41", "point": "m:", "sensor": "m:", "air": "m:", "temp": "m:", "his": "m:", "equipRef": "@equip-7"}
POINT_B = {"id": "r:42", "point": "m:", "sensor": "m:", "air": "m:", "temp": "m:", "equipRef": "@equip-7"}


class _CustomObj:
    def __init__(self, text: str) -> None:
        self._text = text

    def __str__(self) -> str:
        return self._text


def _exact(markers: Any) -> tuple[str, float]:
    return ("brick:Air_Temperature_Sensor", 1.0) if "point" in markers else ("brick:AHU", 1.0)


def _fuzzy(markers: Any) -> tuple[str, float]:
    return ("brick:Air_Temperature_Sensor", 0.83)


class TestGridAndTagRenderers:
    @pytest.mark.parametrize("fmt", ["zinc", "trio", "json"])
    def test_render_grid_dispatch(self, fmt: str) -> None:
        out = render_grid(SAMPLE_GRID, format=fmt)
        assert "Main" in out and "Annex" in out

    def test_render_grid_unknown_format_raises(self) -> None:
        with pytest.raises(ValueError):
            render_grid(SAMPLE_GRID, format="yaml")

    def test_zinc_rendering_meta_and_empty(self) -> None:
        assert parse_zinc(render_zinc(SAMPLE_GRID))["rows"] == SAMPLE_GRID["rows"]
        assert "empty" in render_zinc({"meta": {"ver": "3.0"}, "cols": [], "rows": []})
        assert "empty" in tags_to_zinc([])

        out = tags_to_zinc([{"id": "r:1", "site": "m:", "dis": "Main"}, {"id": "r:2", "equip": "m:"}], meta={"his": 1})
        assert "his:1" in out.splitlines()[0]
        parsed = parse_zinc(out)
        assert len(parsed["rows"]) == 2
        assert parsed["rows"][0]["dis"] == "Main"

    def test_trio_rendering_and_empty(self) -> None:
        out = render_trio(SAMPLE_GRID)
        assert "site\n" in out
        assert 'dis: "Main"' in out

        multi = tags_to_trio([{"id": "r:1", "site": "m:"}, {"id": "r:2", "equip": "m:"}])
        assert "---" in multi
        assert parse_trio(multi)["rows"] == [{"id": "r:1", "site": "m:"}, {"id": "r:2", "equip": "m:"}]
        assert tags_to_trio([]) == "\n"

    def test_json_rendering_and_tags_to_json_grid(self) -> None:
        payload = json.loads(render_json(SAMPLE_GRID))
        assert payload["meta"]["ver"] == "3.0"
        assert len(payload["rows"]) == 2

        grid = tags_to_json_grid([{"id": "r:1", "site": "m:", "area": 42}], meta={"custom": "x"})
        assert grid["meta"] == {"ver": "3.0", "custom": "x"}
        assert any(c["name"] == "id" for c in grid["cols"])
        assert grid["rows"][0]["area"] == "n:42"
        assert tags_to_json_grid([]) == {"meta": {"ver": "3.0"}, "cols": [], "rows": []}


class TestTurtleRenderer:
    def test_points_sharing_an_equip_are_distinct_nodes_of_it(self) -> None:
        out = render_turtle([SITE, AHU, POINT_A, POINT_B], _exact)
        assert "bldg:41\n    a brick:Air_Temperature_Sensor ;\n    brick:isPointOf bldg:equip-7 ." in out
        assert "bldg:42\n    a brick:Air_Temperature_Sensor ;\n    brick:isPointOf bldg:equip-7 ." in out
        assert 'bldg:equip-7\n    a brick:AHU ;\n    rdfs:label "AHU-7" ;\n    brick:hasLocation bldg:site-1 .' in out
        assert 'bldg:site-1\n    a rec:Site, brick:Site ;\n    rdfs:label "HQ" .' in out

    def test_self_ref_and_forbidden_relation_targets(self) -> None:
        assert "isPointOf" not in render_turtle([{**POINT_A, "id": "@7", "equipRef": "@7"}], _exact)
        # equipRef naming another point: isPointOf falls through to the point's location instead.
        point = {**POINT_A, "equipRef": "r:42", "siteRef": "@site-1"}
        out = render_turtle([SITE, POINT_B, point], _exact)
        assert "bldg:41\n    a brick:Air_Temperature_Sensor ;\n    brick:isPointOf bldg:site-1 ." in out

    def test_declared_classes_and_fallbacks(self) -> None:
        assert "a brick:Air_Handler_Unit ;" in render_turtle([{**AHU, "brickClass": "brick:Air_Handler_Unit"}], _exact)
        assert "a brick:Equipment ;" in render_turtle(
            [{**AHU, "brickClass": "brick:Not_A_Brick_Class"}], lambda m: (None, 0.0)
        )
        # A declared System class stays plain brick:Equipment.
        plant = {"id": "@equip-8", "equip": "m:", "chiller": "m:", "brickClass": "brick:Chilled_Water_System"}
        assert "a brick:Equipment ." in render_turtle([plant], lambda m: ("brick:Chiller", 1.0))
        # A point with a declared point Brick class uses it directly.
        pinned = {**POINT_A, "brickClass": "brick:Zone_Air_Temperature_Sensor"}
        assert "a brick:Zone_Air_Temperature_Sensor ;" in render_turtle([pinned], _fuzzy)
        # An entity with no kind markers infers its kind from its declared Brick class.
        inferred = {"id": "@equip-9", "brickClass": "brick:Chiller"}
        assert "bldg:equip-9\n    a brick:Chiller ." in render_turtle([inferred], lambda m: (None, 0.0))

    def test_unconfident_unmapped_duplicates_and_escaping(self) -> None:
        fuzzy_out = render_turtle([POINT_A], _fuzzy)
        assert "a brick:Sensor ;" in fuzzy_out
        assert "netix:suggestedClass brick:Air_Temperature_Sensor ;" in fuzzy_out
        assert 'netix:matchConfidence "0.83"^^xsd:decimal .' in fuzzy_out

        unmapped = render_turtle([{"id": "r:9", "point": "m:", "equipRef": "@equip-7"}], lambda m: (None, 0.0))
        assert "bldg:9\n    a brick:Point ;\n    brick:isPointOf bldg:equip-7 ." in unmapped

        # Duplicate ids keep the first entity; missing id or unknown kind are skipped.
        dedup = render_turtle([AHU, {**AHU, "dis": "Second"}, {"equip": "m:"}, {"id": "r:5", "dis": "loose"}], _exact)
        assert 'rdfs:label "AHU-7"' in dedup
        assert "Second" not in dedup
        assert "bldg:5" not in dedup

        escaped = render_turtle(
            [{**SITE, "id": "@p:demo/site HQ", "dis": 'Say "hi"\n'}],
            _exact,
            extra_prefixes={"ex": "https://example.org/#"},
        )
        assert "@prefix ex: <https://example.org/#> ." in escaped
        assert "<https://netix.ai/entity#p%3Ademo%2Fsite>" in escaped
        assert 'rdfs:label "Say \\"hi\\"\\n" .' in escaped


class TestJsonLdRenderer:
    def test_emits_typed_graph_and_extra_context(self) -> None:
        out = render_jsonld([SITE, AHU, POINT_A], _exact, extra_context={"ex": "https://example.org/#"})
        assert out["@context"]["brick"] and out["@context"]["ex"] == "https://example.org/#"
        nodes = {node["@id"]: node for node in out["@graph"]}
        assert nodes["bldg:41"]["@type"] == "brick:Air_Temperature_Sensor"
        assert nodes["bldg:41"]["brick:isPointOf"] == {"@id": "bldg:equip-7"}
        assert "netix:matchConfidence" not in nodes["bldg:41"]
        assert nodes["bldg:equip-7"]["brick:hasLocation"] == {"@id": "bldg:site-1"}
        assert nodes["bldg:site-1"]["@type"] == ["rec:Site", "brick:Site"]

    def test_unconfident_point_carries_suggestion(self) -> None:
        node = render_jsonld([POINT_A], _fuzzy)["@graph"][0]
        assert node["@type"] == "brick:Sensor"
        assert node["netix:suggestedClass"] == {"@id": "brick:Air_Temperature_Sensor"}
        assert node["netix:matchConfidence"] == {"@value": "0.83", "@type": "xsd:decimal"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        (True, True),
        (False, False),
        (42, "n:42"),
        (3.14, "n:3.14"),
        ("m:", "m:"),
        ("r:abc", "r:abc"),
        ("hello", "hello"),
        (_CustomObj("custom"), "custom"),
    ],
)
def test_encode_scalar_json(value: Any, expected: Any) -> None:
    assert encode_scalar_json(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "N"),
        (True, "T"),
        (False, "F"),
        (42, "42"),
        (3.14, "3.14"),
        ("m:", "M"),
        ("n:42", "42"),
        ("c:37.5,-77.4", "C(37.5,-77.4)"),
        ("r:abc", "@abc"),
        ("r:abc Pump 1", '@abc "Pump 1"'),
        ('a "b"\nc', '"a \\"b\\"\\nc"'),
        (_CustomObj("x\t1"), '"x\\t1"'),
    ],
)
def test_zinc_encode_scalar(value: Any, expected: str) -> None:
    assert zinc_encode_scalar(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "N"),
        (True, "T"),
        (False, "F"),
        (42, "42"),
        (3.14, "3.14"),
        ("m:", ""),
        ("n:42", "42"),
        ("r:abc", "@abc"),
        ("r:abc Pump 1", "@abc"),
        ('a "b"', '"a \\"b\\""'),
        (_CustomObj("x\n1"), '"x\\n1"'),
    ],
)
def test_trio_encode_scalar(value: Any, expected: str) -> None:
    assert trio_encode_scalar(value) == expected
