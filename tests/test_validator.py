from __future__ import annotations
import pytest
from tough_preflight.validator import validate


def test_clean(make_deck):
    r = validate(make_deck())
    assert r.ok and r.findings == []


def test_aggregates(make_deck):
    d = make_deck(title_record="ROCKS----1----*", eos="EOSZ", has_terminator=False)
    r = validate(d)
    assert not r.ok
    assert {"T010", "T012", "T041"} <= {f.code for f in r.findings}


def test_warnings_alone_pass(make_deck):
    r = validate(make_deck(title_record="START OF A TEST"))
    assert r.ok and [f.code for f in r.findings] == ["T010"]


def test_t042_is_not_a_default_rule(make_deck):
    assert (
        validate(make_deck(eos="ECO2N", initial_conditions=[], has_start=True)).findings
        == []
    )


def test_geothermal_profile_adds_t042(make_deck):
    d = make_deck(eos="ECO2N", initial_conditions=[], has_start=True)
    for profiles in (["geothermal"], "geothermal", ["geothermal", "geothermal"]):
        assert [f.code for f in validate(d, profiles=profiles).findings] == ["T042"]


def test_unknown_profile_raises(make_deck):
    with pytest.raises(ValueError, match="unknown profile 'nope'"):
        validate(make_deck(), profiles=["nope"])
