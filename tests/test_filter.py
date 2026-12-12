"""Filter parser and evaluator tests."""

from __future__ import annotations

from typing import Any

import pytest

from haystack_sdk import (
    AndNode,
    CmpNode,
    FilterNode,
    MarkerNode,
    NotNode,
    OrNode,
    evaluate_filter,
    parse_filter,
)


def test_parse_empty_and_compat_extraction() -> None:
    for raw in ("", "   ", "!!!"):
        ast = parse_filter(raw)
        assert ast.is_empty
        assert ast.evaluate({}) is True

    ast = parse_filter("point and his and equipRef==@42")
    assert isinstance(ast.node, AndNode)
    assert ast.markers == ["point", "his"]
    assert ast.refs == {"equipRef": "@42"}


def test_parse_precedence_and_literals() -> None:
    ast = parse_filter("(site and area > 1000) or equip")
    assert isinstance(ast.node, OrNode)
    assert isinstance(ast.node.children[0], AndNode)
    assert isinstance(parse_filter("not point").node, NotNode)

    assert parse_filter('dis == "Main"').node == CmpNode(["dis"], "==", "Main")
    assert parse_filter("active == true").node == CmpNode(["active"], "==", True)
    assert parse_filter("active == false").node == CmpNode(["active"], "==", False)
    assert parse_filter("temp <= -3.5").node == CmpNode(["temp"], "<=", -3.5)


@pytest.mark.parametrize(
    ("expr", "entity", "expected"),
    [
        ("site", {"site": "m:"}, True),
        ("site", {"point": "m:"}, False),
        ("point and his", {"point": "m:", "his": "m:"}, True),
        ("point and his", {"point": "m:"}, False),
        ("site or equip", {"site": "m:"}, True),
        ("site or equip", {"point": "m:"}, False),
        ("not point", {"site": "m:"}, True),
        ("not point", {"point": "m:"}, False),
        # Numeric comparisons handle typed JSON ("n:..."), units, raw numbers, and reject bad values cleanly.
        ("area > 1000", {"area": "n:1500"}, True),
        ("area > 1000", {"area": "n:1500 ft2"}, True),
        ("area > 1000", {"area": "n:500"}, False),
        ("area >= 1000", {"area": 1000}, True),
        ("area < 1000", {"area": "n:bad"}, False),
        ("area <= 1000", {"area": "not-a-number"}, False),
        ("area > 1000", {}, False),
        # String, ref, and boolean equality / inequality.
        ('dis == "Main"', {"dis": "s:Main"}, True),
        ('dis != "Main"', {"dis": "s:Annex"}, True),
        ('dis != "Main"', {"dis": "s:Main"}, False),
        ('siteRef == "site1"', {"siteRef": "r:site1 Main"}, True),
        ("active == true", {"active": True}, True),
        ("active == false", {"active": True}, False),
    ],
)
def test_evaluate_filter_expressions(expr: str, entity: dict[str, Any], expected: bool) -> None:
    assert parse_filter(expr).evaluate(entity) is expected


def test_ref_path_resolution_and_edge_cases() -> None:
    graph = {
        "@equip1": {"id": "r:equip1", "equip": "m:", "siteRef": "@site1"},
        "@site1": {"id": "r:site1", "site": "m:", "dis": "Main"},
    }
    ast = parse_filter("equipRef->siteRef==@site1")
    point = {"id": "r:p1", "point": "m:", "equipRef": "@equip1"}

    assert ast.evaluate(point, resolver=graph.get) is True
    assert ast.evaluate(point) is False
    assert ast.evaluate({"equipRef": 123}, resolver=graph.get) is False
    assert ast.evaluate({"equipRef": "@missing"}, resolver=graph.get) is False

    # Defensive evaluation paths: empty comparison path and unknown FilterNode subclass.
    assert evaluate_filter({"site": "m:"}, CmpNode(path=[], op="==", value=1)) is False
    assert evaluate_filter({"site": "m:"}, MarkerNode("site")) is True
    assert evaluate_filter({"site": "m:"}, FilterNode()) is False


@pytest.mark.parametrize("bad", ["(unbalanced", "not", "site and", "area >", "area > badtoken"])
def test_invalid_filter_raises(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_filter(bad)
