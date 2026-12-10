from __future__ import annotations
from tough_preflight.model import InitialCondition
from tough_preflight.findings import Severity
from tough_preflight.rules.eos import check_eos, check_geothermal_eos


def _c(fs): return sorted(f.code for f in fs)


def test_known_eos_clean(make_deck):
    assert check_eos(make_deck(eos="EOS1")) == []


def test_missing(make_deck):
    assert _c(check_eos(make_deck(eos=None))) == ["T040"]


def test_unknown(make_deck):
    fs = check_eos(make_deck(eos="EOSZ"))
    assert [f.code for f in fs] == ["T041"] and fs[0].severity is Severity.ERROR


def test_other_eos_not_flagged_by_default(make_deck):
    assert check_eos(make_deck(eos="ECO2N", initial_conditions=[])) == []


def test_geothermal_profile_flags_other_eos(make_deck):
    fs = check_geothermal_eos(make_deck(eos="ECO2N", initial_conditions=[]))
    assert [f.code for f in fs] == ["T042"] and fs[0].severity is Severity.WARNING


def test_geothermal_profile_accepts_its_defaults(make_deck):
    for name in ("EOS1", "EOS2", "EWASG"):
        assert check_geothermal_eos(make_deck(eos=name)) == []


def test_geothermal_profile_leaves_missing_and_unknown_eos_to_t040_t041(make_deck):
    assert check_geothermal_eos(make_deck(eos=None)) == []
    assert check_geothermal_eos(make_deck(eos="EOSZ")) == []


def test_incon_count_mismatch(make_deck):
    d = make_deck(eos="EOS1", initial_conditions=[InitialCondition("AAA01", 4)])  # EOS1 wants 2
    assert "T043" in _c(check_eos(d))
