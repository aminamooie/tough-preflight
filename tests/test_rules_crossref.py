from __future__ import annotations
from tough_preflight.findings import Severity
from tough_preflight.model import (
    Element,
    Connection,
    Generator,
    InitialCondition,
    SequenceIssue,
)
from tough_preflight.rules.crossref import check_crossref, check_sequences


def _c(fs):
    return sorted(f.code for f in fs)


def test_clean(make_deck):
    assert check_crossref(make_deck()) == []


def test_dangling_and_material(make_deck):
    d = make_deck(
        rocks=["POMED"],
        elements=[Element("AAA01", "POMED")],
        connections=[Connection("AAA01", "GHOST")],
        generators=[Generator("AAA01", "W")],
        initial_conditions=[InitialCondition("AAA01", 1)],
    )
    d.elements.append(Element("AAA02", "NOPE"))  # bad material
    codes = _c(check_crossref(d))
    assert "T030" in codes  # GHOST not in elements
    assert "T032" in codes  # NOPE not in rocks


def test_unknown_names_in_conne_and_gener_are_a_judgment_call(make_deck):
    d = make_deck(
        connections=[Connection("AAA01", "AAA03")], generators=[Generator("AAA04", "W")]
    )
    fs = check_crossref(d)
    assert [(f.code, f.severity, f.location) for f in fs] == [
        ("T030", Severity.WARNING, "AAA03"),
        ("T030", Severity.WARNING, "AAA04"),
    ]
    assert all("the guide does not say what TOUGH does" in f.message for f in fs)


def test_an_unknown_name_is_reported_once_per_block_however_it_is_written(make_deck):
    d = make_deck(
        connections=[Connection("AAA01", "AAA03"), Connection("AAA01", "AAA 3")]
    )
    assert [(f.code, f.location) for f in check_crossref(d)] == [("T030", "AAA03")]


def test_incon_without_start_must_match_eleme(make_deck):
    """TOUGH2 guide, p. 162: "Without START, there must be a one-to-one correspondence between
    the data in blocks ELEME and INCON." """
    d = make_deck(
        initial_conditions=[InitialCondition("AAA01", 1), InitialCondition("AAA03", 1)]
    )
    [f] = check_crossref(d)
    assert (f.code, f.severity, f.location) == ("T033", Severity.ERROR, "AAA03")


def test_incon_with_start_may_name_any_element(make_deck):
    """With START, INCON "can be incomplete, with elements in arbitrary order" (p. 19); what
    TOUGH does with an unknown name is not said."""
    d = make_deck(
        has_start=True,
        initial_conditions=[InitialCondition("AAA01", 1), InitialCondition("AAA03", 1)],
    )
    [f] = check_crossref(d)
    assert (f.code, f.severity, f.location) == ("T030", Severity.WARNING, "AAA03")


def test_names_compare_by_code_number(make_deck):
    """ "A1101" and "A11 1" are the same EL and NE in format (A3, I2) (TOUGH2 guide, p. 171)."""
    d = make_deck(
        elements=[Element("A11 1", "POMED"), Element("A11 2", "POMED")],
        connections=[Connection("A1101", "A1102")],
        generators=[Generator("A11 1", "W")],
        initial_conditions=[InitialCondition("A1101", 1)],
    )
    assert check_crossref(d) == []


def test_numbered_rock_types_resolve_by_position(make_deck):
    d = make_deck(
        rocks=["POMED", "CLAY1"], elements=[Element("AAA01", 1), Element("AAA02", 2)]
    )
    assert check_crossref(d) == []


def test_numbered_rock_types_out_of_range(make_deck):
    d = make_deck(
        rocks=["POMED", "CLAY1"], elements=[Element("AAA01", 3), Element("AAA02", 0)]
    )
    fs = check_crossref(d)
    assert [(f.code, f.location) for f in fs] == [("T032", "AAA01"), ("T032", "AAA02")]
    assert "number 3" in fs[0].message


def test_blank_rock_type_is_an_error(make_deck):
    """EOS addenda p. 89: with no material information, TOUGH3 stops."""
    d = make_deck(elements=[Element("AAA01", "POMED"), Element("AAA02", None)])
    [f] = check_crossref(d)
    assert (f.code, f.severity, f.location) == ("T032", Severity.ERROR, "AAA02")
    assert "blank rock type. Specify a material" in f.message
    assert "TOUGH3 change notes, p. 163 and EOS addenda, p. 89" in f.message


def test_unresolved_external_mesh_warns(make_deck):
    d = make_deck(
        uses_external_mesh=True,
        elements=[],
        connections=[Connection("AAA01", "AAA02")],
        generators=[],
        initial_conditions=[],
    )
    assert _c(check_crossref(d)) == ["T031"]


def test_a_conne_name_that_could_not_be_worked_out_is_not_a_reference(make_deck):
    """None stands for a name that could not be worked out, whose record T035 reports
    (adapter._connections)."""
    d = make_deck(connections=[Connection("AAA01", "AAA02"), Connection(None, "AAA03")])
    assert [(f.code, f.location) for f in check_crossref(d)] == [("T030", "AAA03")]


def test_incon_read_without_the_number_of_primary_variables(make_deck):
    """INCON's records were told apart by whether their first field reads as a number
    (adapter._read_incon): T036 says that T030 and T033 may have missed a name."""
    fs = check_crossref(make_deck(incon_variables_known=False))
    assert [(f.code, f.severity, f.location) for f in fs] == [
        ("T036", Severity.INFO, None)
    ]
    assert "may have missed INCON names that read as numbers" in fs[0].message
    no_incon = make_deck(incon_variables_known=False, initial_conditions=[])
    assert check_crossref(no_incon) == check_crossref(make_deck()) == []


def test_eleme_sequence_past_99_is_an_error(make_deck):
    """TOUGH2 guide, p. 171: "the maximum permissible code number NE + NSEQ*NADD is <= 99"."""
    d = make_deck(sequence_issues=[SequenceIssue("ELEME", "A1198", 3, "past 99")])
    [f] = check_sequences(d)
    assert (f.code, f.severity, f.location) == ("T034", Severity.ERROR, "A1198")


def test_other_sequence_problems_are_a_judgment_call(make_deck):
    d = make_deck(
        sequence_issues=[
            SequenceIssue("GENER", "A1198", 3, "past 99"),
            SequenceIssue("ELEME", "A11 1", 2, "below 0"),
            SequenceIssue("CONNE", "A11ABA11 2", 1, "no code number"),
        ]
    )
    fs = check_sequences(d)
    assert [(f.code, f.severity) for f in fs] == [("T035", Severity.WARNING)] * 3
    assert "past 99" in fs[0].message and "below 0" in fs[1].message
    assert "is not three characters and a two-digit code number" in fs[2].message
    assert all("the guide does not say" in f.message for f in fs)


def test_no_sequence_problems(make_deck):
    assert check_sequences(make_deck()) == []
