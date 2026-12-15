from __future__ import annotations
from tough_preflight.model import InitialCondition
from tough_preflight.findings import Severity
from tough_preflight.rules.eos import check_eos, check_geothermal_eos


def _c(fs):
    return sorted(f.code for f in fs)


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


def _incon(*records):
    return [InitialCondition(f"AAA0{i}", n) for i, n in enumerate(records, start=1)]


def test_missing_record_of_primary_variables(make_deck):
    fs = check_eos(make_deck(eos="EOS1", initial_conditions=_incon(1, 0)))
    assert [(f.code, f.severity, f.location) for f in fs] == [
        ("T043", Severity.ERROR, "AAA02")
    ]
    assert fs[0].message == (
        "INCON for 'AAA02' gives no record of primary variables; EOS 'EOS1' "
        "has 2, which take 1 record of four values (TOUGH2 guide, p. 168)"
    )


def test_eos7_and_eos8_take_one_record_without_multi(make_deck):
    # Default NK = 3 for both, isothermal by default; temperature is still the 4th variable.
    for name in ("EOS7", "EOS8"):
        assert check_eos(make_deck(eos=name, initial_conditions=_incon(1, 1))) == [], (
            name
        )
        fs = check_eos(make_deck(eos=name, initial_conditions=_incon(1, 0)))
        assert [f.code for f in fs] == ["T043"] and fs[0].location == "AAA02", name
        assert "has 4, which take 1 record" in fs[0].message


def test_more_than_four_variables_take_two_records(make_deck):
    """PARAM.4: "When more than four primary variables are used more than one line (record)
    must be provided" (TOUGH2 guide, p. 167). EOS7R has NK = 5, so six."""
    assert check_eos(make_deck(eos="EOS7R", initial_conditions=_incon(2, 2))) == []
    fs = check_eos(make_deck(eos="EOS7R", initial_conditions=_incon(2, 1)))
    assert [f.code for f in fs] == ["T043"]
    assert (
        "gives 1 record of primary variables; EOS 'EOS7R' has 6, which take 2 records"
        in fs[0].message
    )


def test_multi_nk_sets_the_count(make_deck):
    d = make_deck(eos="EOS7R", multi_nk=3, initial_conditions=_incon(1))  # 4 variables
    assert check_eos(d) == []
    fs = check_eos(make_deck(eos="EOS7R", multi_nk=3, initial_conditions=_incon(0)))
    assert "EOS 'EOS7R' with NK = 3 has 4" in fs[0].message


def test_nkin_sets_the_count(make_deck):
    """NKIN is the "number of mass components in INCON data" (TOUGH2 guide, p. 162); EOS7R
    started from EOS7 data uses NKIN = NK - 2 (EOS addenda, Table 9, p. 80)."""
    d = make_deck(eos="EOS7R", multi_nk=5, multi_nkin=3, initial_conditions=_incon(1))
    assert check_eos(d) == []
    fs = check_eos(
        make_deck(eos="EOS7R", multi_nk=5, multi_nkin=3, initial_conditions=_incon(0))
    )
    assert [f.code for f in fs] == ["T043"]
    assert "EOS 'EOS7R' with NKIN = 3 has 4" in fs[0].message


def test_eos9_has_one_variable(make_deck):
    assert check_eos(make_deck(eos="EOS9", initial_conditions=_incon(1))) == []
    assert _c(check_eos(make_deck(eos="EOS9", initial_conditions=_incon(0)))) == [
        "T043"
    ]


def test_names_added_by_nseq_are_not_counted(make_deck):
    d = make_deck(
        eos="EOS1",
        initial_conditions=[InitialCondition("AAA01", 1), InitialCondition("AAA02")],
    )
    assert check_eos(d) == []


def test_tmvoc_is_known_but_its_records_are_not_checked(make_deck):
    fs = check_eos(make_deck(eos="TMVOC", initial_conditions=_incon(1, 0)))
    assert [f.code for f in fs] == ["T044"] and fs[0].severity is Severity.INFO
    assert check_eos(make_deck(eos="TMVOC", initial_conditions=[])) == []


def test_toughio_only_module_name_is_known_but_not_checked(make_deck):
    fs = check_eos(make_deck(eos="ECO2N_V2", initial_conditions=_incon(1)))
    assert [f.code for f in fs] == ["T044"] and "ECO2N_V2" in fs[0].message
    assert check_eos(make_deck(eos="ECO2N_V2", initial_conditions=[])) == []
