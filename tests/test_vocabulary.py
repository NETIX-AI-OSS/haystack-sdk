"""Vocabulary tests: pack contents, lookup, and marker validation."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from haystack_sdk import (
    ALL_PACKS,
    CORE,
    DISTRICT_COOLING,
    FDD,
    HEALTHCARE,
    NETIX_CUSTOM,
    RESIDENTIAL,
    RETAIL_MALL,
    WATER_TREATMENT,
    TagDef,
    Vocabulary,
    get_tag_def,
    validate_markers,
)
from scripts import generate_vocabulary


def test_all_packs_present_and_populated() -> None:
    expected = {CORE, FDD, NETIX_CUSTOM, RETAIL_MALL, RESIDENTIAL, HEALTHCARE, WATER_TREATMENT, DISTRICT_COOLING}
    assert set(ALL_PACKS) == expected
    for pack in ALL_PACKS:
        assert isinstance(pack, Vocabulary)
        assert pack.name and pack.version
        tags = list(pack)
        assert len(tags) == len(pack) > 0
        assert len({t.name for t in tags}) == len(tags)


def test_core_has_expected_markers() -> None:
    names = CORE.names()
    for required in ("site", "building", "floor", "space", "equip", "device", "point", "ahu", "vav", "his"):
        assert required in names, f"missing core tag: {required}"


def test_get_tag_def_and_pack_membership() -> None:
    ahu = get_tag_def("ahu")
    assert ahu is not None and ahu.is_marker and ahu.namespace == "phIoT"

    clarifier = get_tag_def("clarifier")
    assert clarifier is not None and clarifier.name in WATER_TREATMENT
    assert get_tag_def("nonexistent_tag_xyz") is None

    assert "site" in CORE
    assert "site" not in WATER_TREATMENT
    assert 123 not in CORE
    assert None not in CORE


def test_supertypes_are_kept_and_resolve() -> None:
    room = get_tag_def("negPressureRoom")
    assert room is not None and room.supertype == "isolationRoom"

    unresolved = {t.name: t.supertype for p in ALL_PACKS for t in p if t.supertype and get_tag_def(t.supertype) is None}
    assert unresolved == {}


def test_every_source_supertype_reaches_its_pack() -> None:
    packs = {pack.name: pack for pack in ALL_PACKS}
    assert {vocab_name for *_, vocab_name in generate_vocabulary.PACKS} == set(packs)
    for json_stem, _, _, vocab_name in generate_vocabulary.PACKS:
        source = json.loads((generate_vocabulary.DATA_DIR / f"{json_stem}.json").read_text())
        expected = {row["name"]: row.get("supertype_name") for row in source}
        assert {tag.name: tag.supertype for tag in packs[vocab_name]} == expected, vocab_name


def test_generator_check_raises_when_ruff_is_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="ruff"):
        generate_vocabulary.main(check_only=True)


def test_generator_check_raises_when_ruff_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ruff = tmp_path / "ruff"
    ruff.write_text("#!/bin/sh\nexit 2\n")
    ruff.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(subprocess.CalledProcessError) as error:
        generate_vocabulary.main(check_only=True)
    assert error.value.returncode == 2


@pytest.mark.parametrize(
    ("kind", "expected_name", "expected_marker"),
    [(0, "Marker", True), (2, "Number", False), (4, "Ref", False), (99, "Unknown", False)],
)
def test_tagdef_kind_name(kind: int, expected_name: str, expected_marker: bool) -> None:
    tag = TagDef(name="sample", display_name="Sample", kind=kind)
    assert tag.kind_name() == expected_name
    assert tag.is_marker is expected_marker


def test_validate_markers_partitions_and_accepts_extra() -> None:
    result = validate_markers({"site", "ahu", "definitely_unknown"})
    assert result.known == frozenset({"site", "ahu"})
    assert result.unknown == frozenset({"definitely_unknown"})
    assert not result.is_valid

    with_extra = validate_markers({"my_custom", "site"}, extra={"my_custom"})
    assert with_extra.is_valid
    assert with_extra.known == frozenset({"my_custom", "site"})
