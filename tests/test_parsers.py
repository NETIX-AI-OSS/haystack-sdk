"""Wire-format parser tests: Zinc, Trio, Haystack 4 JSON, and dispatch."""

from __future__ import annotations

import pytest

from haystack_sdk import ParseError, iter_entities, parse_grid, parse_json, parse_trio, parse_zinc


class TestZincParser:
    def test_grid_types_empty_cells_and_blank_lines(self) -> None:
        text = 'ver:"3.0"\nid,site,active,note,extra\n@1,M,T,N,\n\n@2,M,F,"hi"\n'
        grid = parse_zinc(text)
        assert grid["meta"] == {"ver": "3.0"}
        assert [c["name"] for c in grid["cols"]] == ["id", "site", "active", "note", "extra"]
        assert grid["rows"] == [
            {"id": "r:1", "site": "m:", "active": True, "note": None, "extra": None},
            {"id": "r:2", "site": "m:", "active": False, "note": "hi", "extra": None},
        ]

    def test_numeric_with_unit_and_quoted_edge_cases(self) -> None:
        text = 'ver:"3.0"\nid,area,temp,dis,raw\n@1,1500 m2,21.5 °C,"Hello, \\"world\\"","bad\\qescape"\n'
        row = parse_zinc(text)["rows"][0]
        assert row == {"id": "r:1", "area": 1500, "temp": 21.5, "dis": 'Hello, "world"', "raw": r"bad\qescape"}

    @pytest.mark.parametrize("bad", ["", "   ", 'ver:"3.0"'])
    def test_invalid_body_raises(self, bad: str) -> None:
        with pytest.raises(ValueError):
            parse_zinc(bad)


class TestTrioParser:
    def test_blocks_comments_and_empty_marker_value(self) -> None:
        text = "// leading comment\nid: @1\ndis: Pump-1\npoint\nsensor:\n---\nid: @2\nequip\nnote: N\n"
        grid = parse_trio(text)
        assert grid["rows"] == [
            {"id": "r:1", "dis": "Pump-1", "point": "m:", "sensor": "m:"},
            {"id": "r:2", "equip": "m:", "note": None},
        ]

    def test_empty_body_raises(self) -> None:
        with pytest.raises(ValueError):
            parse_trio("   ")


class TestJsonParser:
    def test_valid_and_defaults(self) -> None:
        grid = parse_json('{"meta":{"ver":"3.0"},"cols":[{"name":"id"}],"rows":[{"id":"r:1"}]}')
        assert grid["meta"] == {"ver": "3.0"}
        assert grid["rows"] == [{"id": "r:1"}]
        assert parse_json("{}") == {"meta": {"ver": "3.0"}, "cols": [], "rows": []}

    @pytest.mark.parametrize(
        "bad",
        ["", "not json", "[]", '{"meta": [1]}', '{"cols": {"a": 1}}', '{"rows": "bad"}'],
    )
    def test_invalid_inputs_raise(self, bad: str) -> None:
        with pytest.raises(ValueError):
            parse_json(bad)


@pytest.mark.parametrize(
    ("fmt", "text"),
    [
        ("zinc", 'ver:"3.0"\nid,dis\n@1,"A"\n@2,"B"\n'),
        ("trio", "id: @1\ndis: A\n---\nid: @2\ndis: B\n"),
        (
            "json",
            '{"meta":{"ver":"3.0"},"cols":[{"name":"id"}],"rows":[{"id":"r:1","dis":"A"},{"id":"r:2","dis":"B"}]}',
        ),
    ],
)
def test_parse_grid_and_iter_entities_dispatch(fmt: str, text: str) -> None:
    expected = [{"id": "r:1", "dis": "A"}, {"id": "r:2", "dis": "B"}]
    assert parse_grid(text, format=fmt)["rows"] == expected
    assert list(iter_entities(text, format=fmt)) == expected


def test_unknown_format_raises_parse_error() -> None:
    with pytest.raises(ParseError):
        parse_grid("...", format="yaml")
    with pytest.raises(ParseError):
        list(iter_entities("...", format="csv"))
