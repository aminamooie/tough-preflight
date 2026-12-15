"""Decks made from examples/valid/INFILE by small edits, each for one rule of how TOUGH reads a
deck. Before these rules were followed, each deck drew a false finding or missed one."""

from __future__ import annotations

from pathlib import Path

import pytest

from tough_preflight.adapter import LoadError, load_deck
from tough_preflight.validator import validate

ROOT = Path(__file__).resolve().parents[1]
VALID = (ROOT / "examples" / "valid" / "INFILE").read_text()
MESH = ROOT / "examples" / "external-mesh" / "MESH"
TITLE = VALID.splitlines()[0]
ENDCY = next(line for line in VALID.splitlines() if line.startswith("ENDCY")) + "\n"
ELEME_RECORDS = "A11 1          SOIL1       0.1\nA11 2          SOIL1       0.1\n"
GENER_RECORD = "A11 1INF 1                         COM1"
CONNE_RECORD = "A11 1A11 2                   3"


def edited(*changes: tuple[str, str], text: str = VALID) -> str:
    for old, new in changes:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def findings(tmp_path: Path, text: str, eos: str = "EOS3", mesh: Path | None = None):
    path = tmp_path / "INFILE"
    path.write_text(text)
    report = validate(load_deck(path, eos=eos, mesh_path=mesh))
    return [(f.code, f.severity.value, f.location) for f in report.findings], report.ok


def test_the_valid_example(tmp_path):
    assert findings(tmp_path, VALID) == ([], True)


# NSEQ: a record stands for NSEQ more, whose code numbers step by NADD (TOUGH2 guide, p. 171 for
# ELEME, pp. 172-173 for CONNE, p. 174 for GENER, p. 168 for INCON).


def test_eleme_sequence_defines_the_next_element(tmp_path):
    text = edited((ELEME_RECORDS, "A11 1    1    1SOIL1       0.1\n"))
    assert findings(tmp_path, text) == ([], True)


def test_eleme_sequence_does_not_hide_an_undefined_element(tmp_path):
    text = edited(
        (ELEME_RECORDS, "A11 1    1    1SOIL1       0.1\n"),
        (CONNE_RECORD, "A11 1A11 3                   3"),
    )
    assert findings(tmp_path, text) == ([("T030", "warning", "A11 3")], True)


def test_eleme_sequence_past_99(tmp_path):
    """ "the maximum permissible code number NE + NSEQ*NADD is <= 99" (p. 171)."""
    text = edited(
        (
            ELEME_RECORDS,
            "A11 1    1    1SOIL1       0.1\nA1199    1    1SOIL1       0.1\n",
        )
    )
    found, ok = findings(tmp_path, text)
    assert found == [("T038", "info", "INCON"), ("T034", "error", "A1199")] and not ok


@pytest.mark.parametrize(
    ("nseq", "expected"), [(1, []), (2, [("T030", "warning", "A11 3")])]
)
def test_gener_sequence(tmp_path, nseq, expected):
    text = edited((GENER_RECORD, f"A11 1INF 1    {nseq}    1    1          COM1"))
    assert findings(tmp_path, text) == (expected, True)


@pytest.mark.parametrize(
    ("nad2", "expected"), [(-1, []), (1, [("T030", "warning", "A11 3")])]
)
def test_conne_sequence(tmp_path, nad2, expected):
    text = edited((CONNE_RECORD, f"A11 1A11 2    1    1{nad2:5d}    3"))
    assert findings(tmp_path, text) == (expected, True)


def test_incon_sequence_without_start(tmp_path):
    """Without START, INCON and ELEME correspond one to one (TOUGH2 guide, p. 162)."""
    # The expansion already includes cell 2. Keeping its explicit entry duplicates it.
    expanded = edited(("\nA11 1\n", "\nA11 1    1    1\n"))
    assert findings(tmp_path, expanded) == ([("T037", "error", "line 26")], False)
    assert findings(tmp_path, edited((f"A11 2\n{VALUES}\n", ""), text=expanded)) == (
        [],
        True,
    )
    found, ok = findings(tmp_path, edited(("\nA11 1\n", "\nA11 1    2    1\n")))
    assert found == [("T033", "error", "A11 3")] and not ok


def test_incon_sequence_with_start(tmp_path):
    text = edited(("\nA11 1\n", "\nA11 1    2    1\n"), ("\nMULTI", "\nSTART\nMULTI"))
    assert findings(tmp_path, text) == ([("T030", "warning", "A11 3")], True)


# A blank numeric field reads as zero (Fortran; INCON.2 is format 4E20.14, p. 168).


def test_blank_and_explicit_zero_give_the_same_result(tmp_path):
    values = "            101300.0                10.3                15.0"
    blank = VALID.replace(values, "            101300.0                20.0")
    zero = VALID.replace(
        values, "            101300.0                20.0                 0.0"
    )
    assert (
        findings(tmp_path, blank, "EOS1")
        == findings(tmp_path, zero, "EOS1")
        == ([], True)
    )


def test_a_blank_incon_2_record_is_a_record_of_zeros(tmp_path):
    values = "            101300.0                10.3                15.0\n"
    text = edited((f"A11 1\n{values}", "A11 1\n\n"))
    assert findings(tmp_path, text) == ([], True)


def test_a_missing_incon_2_record(tmp_path):
    values = "            101300.0                10.3                15.0\n"
    found, ok = findings(tmp_path, edited((f"A11 1\n{values}", "A11 1\n")))
    assert found == [("T043", "error", "A11 1")] and not ok


# Keywords: the first record is the title (p. 19); a keyword starts a block only between
# blocks, in capitals; nothing after the first ENDCY or ENDFI is read (p. 19).


def test_title_in_mixed_case(tmp_path):
    assert findings(tmp_path, edited((TITLE, "Connections in a soil column"))) == (
        [],
        True,
    )


def test_rock_named_like_a_keyword(tmp_path):
    assert findings(tmp_path, VALID.replace("SOIL1", "CONNE")) == ([], True)


def test_title_like_a_terminator_does_not_hide_a_missing_one(tmp_path):
    text = edited((TITLE, "Endcycle test"), (ENDCY, ""))
    found, ok = findings(tmp_path, text)
    assert found == [("T012", "error", None)] and not ok


def test_rock_named_like_a_terminator_does_not_hide_a_missing_one(tmp_path):
    text = edited((ENDCY, "")).replace("SOIL1", "ENDCY")
    found, ok = findings(tmp_path, text)
    assert found == [("T012", "error", None)] and not ok


def test_records_after_endfi_are_ignored(tmp_path):
    text = edited(
        ("\nMULTI", "\nSTART\nMULTI"),
        ("\nINCON----1", "\nENDFI\nINCON----1"),
        ("\nA11 1\n", "\nA11 3\n"),
    )
    assert findings(tmp_path, text) == ([], True)
    text = edited(("\nENDCY----1", "\nENDFI\nTIMES\nnot an integer\nENDCY----1"))
    assert findings(tmp_path, text) == ([], True)


def test_records_after_endcy_are_ignored(tmp_path):
    grid = "ELEME----1" + VALID.split("ELEME----1")[1].split("INCON----1")[0]
    without_grid = VALID.replace(grid, "")
    assert findings(tmp_path, without_grid + "CONNE\n\nELEME\n\n", mesh=MESH) == (
        [],
        True,
    )
    found, _ = findings(
        tmp_path, without_grid + "ELEME\nA11 1          SOIL1       0.1\n\n"
    )
    assert found == [("T031", "warning", None)]


def test_title_that_begins_with_a_keyword(tmp_path):
    found, ok = findings(tmp_path, edited((TITLE, "START OF A TEST")))
    assert found == [("T010", "warning", None)] and ok


# Records shorter than 80 columns read as if padded with blanks (p. 19).


def test_short_param_1_record(tmp_path):
    text = edited(("     100                       4\n", "     100\n"))
    assert findings(tmp_path, text) == ([], True)


# NKIN (p. 162; EOS addenda, p. 80).


def test_eos7r_deck_started_from_eos7_data(tmp_path):
    values = "            101300.0                10.3                15.0"
    eos7 = "            100000.0                 0.1                 0.0                20.0"
    text = edited(("    2    3    2    6\n", "    5    5    2    8    3\n")).replace(
        values, eos7
    )
    assert findings(tmp_path, text, "EOS7R") == ([], True)
    found, ok = findings(
        tmp_path, text.replace(f"\nA11 2\n{eos7}\n", "\nA11 2\n"), "EOS7R"
    )
    assert found == [("T043", "error", "A11 2")] and not ok


# Fortran reads only the fields that hold values: INCON.2 is format 4E20.14, with as many values
# as there are primary variables (p. 168).

VALUES = "            101300.0                10.3                15.0"
MULTI = (
    "MULTI----1----*----2----*----3----*----4----*----5----*----6----*----7----*----8\n"
    "    2    3    2    6\n"
)


def test_text_in_unused_incon_columns(tmp_path):
    """Text from column 61 of each record that holds EOS3's three values."""
    text = VALID.replace(f"{VALUES}\n", f"{VALUES}unused columns\n")
    assert text.count("unused columns") == 2
    assert findings(tmp_path, text) == ([], True)
    # Without --eos, MULTI's NK + 1 = 3 counts the records, and each record's first field is
    # checked; without MULTI too, records are taken while their first field is a number, and
    # T036 says so.
    assert findings(tmp_path, text, None) == ([("T040", "warning", None)], True)
    no_multi = edited((MULTI, ""), text=text)
    assert findings(tmp_path, no_multi, None) == (
        [("T036", "info", None), ("T040", "warning", None)],
        True,
    )


def test_text_in_the_unused_part_of_a_last_record(tmp_path):
    """EOS7R with NK = 5 has six primary variables (EOS addenda, p. 80): two records, the second
    holding two values, so its columns 41-80 are not read."""
    first = "            100000.0                 0.1                 0.0                 0.0"
    second = "                 0.0                20.0"
    text = edited(("    2    3    2    6\n", "    5    6    2    8\n"))
    text = text.replace(f"{VALUES}\n", f"{first}\n{second}not read by TOUGH\n")
    assert findings(tmp_path, text, "EOS7R") == ([], True)
    found, ok = findings(tmp_path, text.replace("not read by TOUGH", ""), "EOS7R")
    assert (found, ok) == ([], True)


def test_text_in_a_field_that_holds_a_value(tmp_path):
    text = VALID.replace(VALUES, f"{VALUES[:40]}                text", 1)
    found, ok = findings(tmp_path, text)
    assert ("T043", "error", "A11 1") in found and not ok


def test_a_count_from_multi_alone_checks_only_the_first_field(tmp_path):
    """MULTI's NK + 1 is two here, but EOS9 has one primary variable (EOS addenda, Table 10,
    p. 109): without --eos, only the first field of each record is checked."""
    text = edited(("    2    3    2    6\n", "    1    1    1    6\n"))
    text = text.replace(VALUES, "            101300.0a note in columns 21-40")
    assert findings(tmp_path, text, None) == ([("T040", "warning", None)], True)
    assert findings(tmp_path, text, "EOS9") == ([], True)


# A rock type is a number only when "the first three characters are blanks and the last two
# characters are numbers" (p. 172); TOUGH2's own MESH file writes domain 1 as "    1" (p. 81).


@pytest.mark.parametrize("name", ["9    ", "  123", "12345", " 12  "])
def test_a_rock_name_that_looks_like_a_number(tmp_path, name):
    """Every SOIL1 replaced by a name such as 9 and four blanks."""
    assert findings(tmp_path, VALID.replace("SOIL1", name)) == ([], True)


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("    1", []),
        ("   01", []),
        ("   1 ", []),
        ("    2", [("T032", "error", "A11 1"), ("T032", "error", "A11 2")]),
    ],
)
def test_a_rock_type_number(tmp_path, field, expected):
    text = edited(
        (
            ELEME_RECORDS,
            f"A11 1          {field}       0.1\nA11 2          {field}       0.1\n",
        )
    )
    assert findings(tmp_path, text) == (expected, not expected)


def test_a_rock_name_that_looks_like_a_number_in_a_mesh_file(tmp_path):
    mesh = tmp_path / "MESH"
    mesh.write_text(MESH.read_text().replace("SOIL1", "9    "))
    deck = (
        (ROOT / "examples" / "external-mesh" / "INFILE")
        .read_text()
        .replace("SOIL1", "9    ")
    )
    assert findings(tmp_path, deck, mesh=mesh) == ([("T033", "error", "A11 3")], False)


# ROCKS: of NAD, "if zero or negative, defaults will take effect" (p. 160).


def test_a_negative_nad(tmp_path):
    """NAD = -1 in columns 6-10 of ROCKS.1."""
    text = edited(("SOIL1         2600.0", "SOIL1   -1    2600.0"))
    assert findings(tmp_path, text) == ([], True)


# Block order is free but for ELEME before CONNE (p. 19).


def test_indom_before_rocks(tmp_path):
    """START and an INDOM block, before ROCKS and after it."""
    indom = f"START\nINDOM\nSOIL1\n{VALUES}\n\n"
    before = edited((f"{TITLE}\n", f"{TITLE}\n{indom}"))
    after = edited(("900.0\n\nMULTI", f"900.0\n\n{indom}MULTI"))
    assert findings(tmp_path, before) == findings(tmp_path, after) == ([], True)


# An element's code name is EL and NE, format (A3, I2): "The first three characters are
# arbitrary, the last two characters must be numbers" (ELEME.1, p. 171; also CONNE.1, p. 172,
# GENER.1, p. 173, and INCON.1, p. 168). NE is an I2 field, read with its blanks skipped, so
# A111 and a blank is EL A11 and NE 1, as is A11 1.


def test_a_name_with_a_blank_after_its_number(tmp_path):
    """Every A11 1 written as A111 and a blank."""
    assert findings(tmp_path, VALID.replace("A11 1", "A111 ")) == ([], True)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("A11 1          SOIL1", "A111           SOIL1"),  # ELEME
        (CONNE_RECORD, "A111 A11 2                   3"),  # CONNE, first name
        (CONNE_RECORD, "A11 1A112                    3"),  # CONNE, second name
        (GENER_RECORD, "A111 INF 1                         COM1"),  # GENER
        ("\nA11 1\n", "\nA111 \n"),  # INCON
    ],
)
def test_one_block_puts_the_blank_after_the_number(tmp_path, old, new):
    assert findings(tmp_path, edited((old, new))) == ([], True)


# Every A11 1 and A11 2 written as ' AB 1' and ' AB 2'.
LEADING = VALID.replace("A11 ", " AB ")


def test_names_that_begin_with_a_blank(tmp_path):
    assert findings(tmp_path, LEADING) == ([], True)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (" AB 1          SOIL1", " AB1           SOIL1"),  # ELEME
        (" AB 1 AB 2", " AB1  AB 2"),  # CONNE, first name
        (" AB 1 AB 2", " AB 1 AB2 "),  # CONNE, second name
        (" AB 1INF 1", " AB1 INF 1"),  # GENER
        ("\n AB 1\n", "\n AB1 \n"),  # INCON
    ],
)
def test_one_block_writes_a_name_with_a_blank_before_and_after(tmp_path, old, new):
    """' AB1 ' is EL ' AB' and NE 1, as is ' AB 1'."""
    assert findings(tmp_path, edited((old, new), text=LEADING)) == ([], True)


def test_a_name_that_is_not_in_the_grid_is_reported_as_it_is_written(tmp_path):
    """A113 and a blank is A11 3, which ELEME does not define."""
    text = edited(
        (CONNE_RECORD, "A11 1A113                    3"), ("\nA11 2\n", "\nA113 \n")
    )
    found, ok = findings(tmp_path, text)
    assert found == [("T030", "warning", "A113 "), ("T033", "error", "A113 ")]
    assert not ok


def test_names_in_a_mesh_file_are_read_the_same_way(tmp_path):
    mesh = tmp_path / "MESH"
    mesh.write_text(MESH.read_text().replace("A11 1", "A111 "))
    deck = (ROOT / "examples" / "external-mesh" / "INFILE").read_text()
    assert findings(tmp_path, deck, mesh=mesh) == ([("T033", "error", "A11 3")], False)


# Only CONNE, GENER and INCON may end on a record with +++ in columns 1-3 (pp. 169, 173 and
# 176); "A blank record closes the ROCKS data block" (p. 162), and the ELEME block (p. 172).


def test_a_rock_type_whose_name_begins_with_plus_signs(tmp_path):
    """Every SOIL1 replaced by +++01."""
    assert findings(tmp_path, VALID.replace("SOIL1", "+++01")) == ([], True)


def test_an_element_whose_name_begins_with_plus_signs(tmp_path):
    """A11 2 renamed +++02 in ELEME and in CONNE, where it is the second name; INCON, which a
    +++ record would end, gives A11 1 only."""
    text = edited(
        ("A11 2          SOIL1", "+++02          SOIL1"),
        (CONNE_RECORD, "A11 1+++02                   3"),
        (f"A11 2\n{VALUES}\n", ""),
    )
    # A partial INCON is only allowed with START. The name in ELEME
    # itself must still resolve, even though it begins with +++.
    assert findings(tmp_path, text) == ([("T037", "error", "INCON")], False)
    assert findings(tmp_path, edited(("\nMULTI", "\nSTART\nMULTI"), text=text)) == (
        [],
        True,
    )


def test_an_element_whose_name_begins_with_plus_signs_in_a_mesh_file(tmp_path):
    """The MESH file's A11 2 renamed +++02: CONNE's +++02 is defined, INCON's A11 2 is not."""
    mesh = tmp_path / "MESH"
    mesh.write_text(MESH.read_text().replace("A11 2", "+++02"))
    deck = (ROOT / "examples" / "external-mesh" / "INFILE").read_text()
    assert findings(tmp_path, deck, mesh=mesh) == (
        [("T033", "error", "A11 2"), ("T033", "error", "A11 3")],
        False,
    )


def test_gener_may_end_on_a_plus_record(tmp_path):
    text = edited(("63000.0\n\nELEME", "63000.0\n+++\n    1\nELEME"))
    assert findings(tmp_path, text) == ([], True)


def test_a_mesh_file_whose_conne_ends_on_a_plus_record(tmp_path):
    """As TOUGH2 writes file MESH: CONNE ends on +++, followed by element cross-referencing
    information (pp. 173 and 176)."""
    mesh = tmp_path / "MESH"
    text = MESH.read_text()
    assert text.endswith("1.0       1.0\n\n")
    mesh.write_text(f"{text[:-1]}+++\n    1    2\n")
    deck = (ROOT / "examples" / "external-mesh" / "INFILE").read_text()
    assert findings(tmp_path, deck, mesh=mesh) == ([("T033", "error", "A11 3")], False)


# INCON.1 is followed by as many records as the element's primary variables take, four to a
# record (pp. 168-169). Without that number, from --eos or MULTI, the records are told apart by
# whether their first field reads as a number, and T036 says that names may have been missed.


def test_an_incon_name_that_reads_as_a_number(tmp_path):
    """MULTI removed, and INCON's A11 2 renamed 12345, which is EL 123 and NE 45."""
    text = edited((MULTI, ""), ("\nA11 2\n", "\n12345\n"))
    assert findings(tmp_path, text, None) == (
        [("T036", "info", None), ("T040", "warning", None)],
        True,
    )
    found, ok = findings(tmp_path, text)
    assert found == [("T033", "error", "12345")] and not ok
    found, ok = findings(tmp_path, text, "EOS7C")
    assert found == [("T036", "info", None), ("T044", "info", None)] and ok
    # With MULTI, its NK + 1 counts the records.
    found, ok = findings(tmp_path, edited(("\nA11 2\n", "\n12345\n")), None)
    assert found == [("T033", "error", "12345"), ("T040", "warning", None)]


# PARAM.4 is format 4E20.14 and INDOM.2 4E20.13 (pp. 167-168), each with as many values as there are
# primary variables, and Fortran reads only the fields that hold them.

PARAM_4 = "9.81\n\n\n\nGENER"  # PARAM.2's last field, PARAM.3, PARAM.4, a blank record


def _with_param_4(record: str) -> str:
    return edited((PARAM_4, f"9.81\n\n{record}\n\nGENER"))


def _with_indom(record: str) -> str:
    return edited((MULTI, f"{MULTI}START\nINDOM\nSOIL1\n{record}\n\n"))


@pytest.mark.parametrize("deck", [_with_param_4, _with_indom])
def test_text_in_unused_param_4_and_indom_2_columns(tmp_path, deck):
    """EOS3 has three primary variables (EOS addenda, Table 6, p. 34): columns 61-80 hold no
    value."""
    assert findings(tmp_path, deck(f"{VALUES}unused columns")) == ([], True)
    assert findings(tmp_path, deck(VALUES)) == ([], True)
    # Without --eos, toughio parses all four fields (README, known limit 5).
    with pytest.raises(LoadError, match=r"failed to parse line 1[01]\..*known limit 5"):
        findings(tmp_path, deck(f"{VALUES}unused columns"), None)
    assert findings(tmp_path, deck(VALUES), None) == ([("T040", "warning", None)], True)


def test_text_in_the_unused_part_of_a_last_param_4_record(tmp_path):
    """EOS7R with NK = 5 has six primary variables (EOS addenda, p. 80): two records, the second
    holding two values, so its columns 41-80 are not read."""
    first = "            100000.0                 0.1                 0.0                 0.0"
    second = "                 0.0                20.0"
    text = edited(("    2    3    2    6\n", "    5    6    2    8\n"))
    text = edited(
        (PARAM_4, f"9.81\n\n{first}\n{second}not read by TOUGH\n\nGENER"), text=text
    )
    text = text.replace(f"{VALUES}\n", f"{first}\n{second}\n")
    assert findings(tmp_path, text, "EOS7R") == ([], True)


# CONNE: NAD1 and NAD2 step the code numbers of the first and the second element (pp. 172-173), each
# by itself.


@pytest.mark.parametrize(
    "record", ["A1199A11 1    2    1    1    3", "A11 1A1199    2    1    1    3"]
)
def test_one_conne_name_runs_past_99_and_the_other_does_not(tmp_path, record):
    """A11 2 renamed A1199. Code number 99 is the last that the tool steps a name to (T035),
    and the other name's sequence, A11 1 to A11 3, is still checked."""
    text = edited(
        ("A11 2          SOIL1", "A1199          SOIL1"),
        (CONNE_RECORD, record),
        ("\nA11 2\n", "\nA1199\n"),
    )
    found, ok = findings(tmp_path, text)
    assert found == [
        ("T030", "warning", "A11 2"),
        ("T030", "warning", "A11 3"),
        ("T035", "warning", record[:10]),
    ]
    assert ok
