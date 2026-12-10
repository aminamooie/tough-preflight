from __future__ import annotations
from tough_preflight.findings import Severity
from tough_preflight.model import Element, Connection, Generator, InitialCondition
from tough_preflight.rules.crossref import check_crossref


def _c(fs): return sorted(f.code for f in fs)


def test_clean(make_deck):
    assert check_crossref(make_deck()) == []


def test_dangling_and_material(make_deck):
    d = make_deck(
        rocks=["POMED"],
        elements=[Element("AAA01","POMED")],
        connections=[Connection("AAA01","GHOST")],
        generators=[Generator("AAA01","W")],
        initial_conditions=[InitialCondition("AAA01", 2)])
    d.elements.append(Element("AAA02","NOPE"))   # bad material
    codes = _c(check_crossref(d))
    assert "T030" in codes        # GHOST not in elements
    assert "T032" in codes        # NOPE not in rocks


def test_numbered_rock_types_resolve_by_position(make_deck):
    d = make_deck(rocks=["POMED", "CLAY1"],
                  elements=[Element("AAA01", 1), Element("AAA02", 2)])
    assert check_crossref(d) == []


def test_numbered_rock_types_out_of_range(make_deck):
    d = make_deck(rocks=["POMED", "CLAY1"],
                  elements=[Element("AAA01", 3), Element("AAA02", 0)])
    fs = check_crossref(d)
    assert [(f.code, f.location) for f in fs] == [("T032", "AAA01"), ("T032", "AAA02")]
    assert "number 3" in fs[0].message


def test_blank_rock_type_is_an_error(make_deck):
    """EOS addenda p. 89: with no material information, TOUGH3 stops."""
    d = make_deck(elements=[Element("AAA01", "POMED"), Element("AAA02", None)])
    [f] = check_crossref(d)
    assert (f.code, f.severity, f.location) == ("T032", Severity.ERROR, "AAA02")
    assert "blank rock type, which stops TOUGH3" in f.message
    assert "TOUGH2 v2.0 gave it the first ROCKS entry" in f.message


def test_unresolved_external_mesh_warns(make_deck):
    d = make_deck(uses_external_mesh=True, elements=[],
                  connections=[Connection("AAA01","AAA02")],
                  generators=[], initial_conditions=[])
    assert _c(check_crossref(d)) == ["T031"]
