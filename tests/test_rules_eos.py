from __future__ import annotations
from tough_preflight.model import InitialCondition
from tough_preflight.findings import Severity
from tough_preflight.rules.eos import check_eos


def _c(fs): return sorted(f.code for f in fs)


def test_geothermal_clean(make_deck):
    assert check_eos(make_deck(eos="EOS1")) == []


def test_missing(make_deck):
    assert _c(check_eos(make_deck(eos=None))) == ["T040"]


def test_unknown(make_deck):
    fs = check_eos(make_deck(eos="EOSZ"))
    assert [f.code for f in fs] == ["T041"] and fs[0].severity is Severity.ERROR


def test_non_geothermal(make_deck):
    assert [f.code for f in check_eos(make_deck(eos="ECO2N", initial_conditions=[]))] == ["T042"]


def test_incon_count_mismatch(make_deck):
    d = make_deck(eos="EOS1", initial_conditions=[InitialCondition("AAA01", 4)])  # EOS1 wants 2
    assert "T043" in _c(check_eos(d))
