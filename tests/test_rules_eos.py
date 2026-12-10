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


def _incon(*counts):
    return [InitialCondition(f"AAA0{i}", n) for i, n in enumerate(counts, start=1)]


def test_eos7_and_eos8_carry_four_values_without_multi(make_deck):
    # Default NK = 3 for both, isothermal by default; temperature is still the 4th variable.
    for name in ("EOS7", "EOS8"):
        assert check_eos(make_deck(eos=name, initial_conditions=_incon(4, 4))) == [], name
        fs = check_eos(make_deck(eos=name, initial_conditions=_incon(4, 3)))
        assert [f.code for f in fs] == ["T043"] and fs[0].location == "AAA02", name
        assert "expects 4" in fs[0].message


def test_multi_nk_sets_the_count(make_deck):
    d = make_deck(eos="EOS4", multi_nk=1, initial_conditions=_incon(2))   # water only
    assert check_eos(d) == []
    d = make_deck(eos="EOS4", multi_nk=1, initial_conditions=_incon(3))
    assert _c(check_eos(d)) == ["T043"]


def test_isothermal_multi_keeps_the_count(make_deck):
    # EOS3 with MULTI (2, 2, 2, 6): NEQ = NK, but INCON still gives (P, X, T).
    d = make_deck(eos="EOS3", multi_nk=2, initial_conditions=_incon(3, 3))
    assert check_eos(d) == []


def test_eos9_carries_one_value(make_deck):
    assert check_eos(make_deck(eos="EOS9", initial_conditions=_incon(1))) == []
    assert _c(check_eos(make_deck(eos="EOS9", initial_conditions=_incon(2)))) == ["T043"]


def test_tmvoc_is_known_but_its_counts_are_not_checked(make_deck):
    fs = check_eos(make_deck(eos="TMVOC", initial_conditions=_incon(2, 7)))
    assert [f.code for f in fs] == ["T044"] and fs[0].severity is Severity.INFO
    assert check_eos(make_deck(eos="TMVOC", initial_conditions=[])) == []


def test_nkin_other_than_nk_is_not_checked(make_deck):
    # EOS7R started from EOS7 data: MULTI (5, 5, 2, 8, 3).
    d = make_deck(eos="EOS7R", multi_nk=5, multi_nkin=3, initial_conditions=_incon(4))
    fs = check_eos(d)
    assert [f.code for f in fs] == ["T044"] and "NKIN = 3" in fs[0].message
    d = make_deck(eos="EOS7R", multi_nk=5, multi_nkin=5, initial_conditions=_incon(6))
    assert check_eos(d) == []


def test_toughio_only_module_name_is_known_but_not_counted(make_deck):
    fs = check_eos(make_deck(eos="ECO2N_V2", initial_conditions=_incon(4)))
    assert [f.code for f in fs] == ["T044"] and "ECO2N_V2" in fs[0].message
    assert check_eos(make_deck(eos="ECO2N_V2", initial_conditions=[])) == []
