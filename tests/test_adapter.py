"""How the adapter reads a deck around toughio (see the docstring of tough_preflight.adapter)."""

from __future__ import annotations
from pathlib import Path
import pytest
import toughio._io.input.tough._read as toughio_read
from toughio._helpers import FileIterator
from tough_preflight.adapter import LoadError, load_deck
from tough_preflight.model import SequenceIssue

ROOT = Path(__file__).resolve().parents[1]
VALID = (ROOT / "examples" / "valid" / "INFILE").read_text()
READ_INDOM = toughio_read._read_indom


def edited(*changes: tuple[str, str], text: str = VALID) -> str:
    for old, new in changes:
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    return text


def load(tmp_path: Path, text: str, **kwargs):
    path = tmp_path / "INFILE"
    path.write_text(text)
    return load_deck(path, **kwargs)


def test_maps_the_valid_example():
    deck = load_deck(ROOT / "examples" / "valid" / "INFILE", eos="eos3")
    assert deck.title_record.startswith("tough-preflight example: two-cell soil column")
    assert deck.block_order == [
        "ROCKS",
        "MULTI",
        "PARAM",
        "GENER",
        "ELEME",
        "CONNE",
        "INCON",
    ]
    assert deck.has_terminator is True and deck.has_start is False
    assert deck.eos == "EOS3" and (deck.multi_nk, deck.multi_nkin) == (2, None)
    assert deck.rocks == ["SOIL1"]
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 1", "SOIL1"),
        ("A11 2", "SOIL1"),
    ]
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A11 1", "A11 2")
    ]
    assert [(g.element, g.name) for g in deck.generators] == [("A11 1", "INF 1")]
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 1),
    ]
    assert deck.sequence_issues == [] and deck.uses_external_mesh is False


def test_toughios_file_iterator_is_put_back(tmp_path):
    replaced = {
        name: getattr(toughio_read, name)
        for name in (
            "FileIterator",
            "_read_indom",
            "read_record",
            "read_primary_variables",
        )
    }
    assert replaced["FileIterator"] is FileIterator
    assert replaced["_read_indom"] is READ_INDOM
    load(tmp_path, VALID, eos="EOS3")
    assert all(getattr(toughio_read, k) is v for k, v in replaced.items())
    with pytest.raises(LoadError):
        load(tmp_path, edited(("SOIL1       0.1\nA11 2", "SOIL1       x.1\nA11 2")))
    assert all(getattr(toughio_read, k) is v for k, v in replaced.items())


def test_the_name_formats_belong_to_no_other_block():
    """The formats toughio 1.15.1 parses ELEME, CONNE and GENER.1 records with, one for each
    name length, are used for no other record (adapter._NAME_FORMATS)."""
    from toughio._common import block_to_format
    from tough_preflight.adapter import _NAME_FORMATS

    def formats(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for item in value.values():
                yield from formats(item)

    assert sorted(_NAME_FORMATS.values()) == [
        (block, length)
        for block in ("CONNE", "ELEME", "GENER")
        for length in range(5, 10)
    ]
    others = [
        fmt
        for block, value in block_to_format.items()
        if block not in ("ELEME", "CONNE", "GENER")
        for fmt in formats(value)
    ]
    assert others and not set(_NAME_FORMATS) & set(others)


# The title (TOUGH2 guide, p. 19)


@pytest.mark.parametrize(
    "title", ["START OF A TEST", "ROCKS AND SOIL", "ENDCY OF THE WORLD", "INCON"]
)
def test_the_first_record_is_always_the_title(tmp_path, title):
    deck = load(tmp_path, edited((VALID.splitlines()[0], title)))
    assert deck.title_record == title
    assert deck.block_order == [
        "ROCKS",
        "MULTI",
        "PARAM",
        "GENER",
        "ELEME",
        "CONNE",
        "INCON",
    ]
    assert (
        deck.has_start is False
        and deck.has_terminator is True
        and deck.rocks == ["SOIL1"]
    )


def test_a_deck_without_its_title_line_loses_its_first_block(tmp_path):
    deck = load(tmp_path, VALID.split("\n", 1)[1])
    assert deck.title_record.startswith("ROCKS----1")
    assert "ROCKS" not in deck.block_order and deck.rocks == []


def test_a_deck_whose_only_keyword_is_its_title_is_not_read(tmp_path):
    with pytest.raises(
        LoadError, match="no line after the title starts with a block keyword"
    ):
        load(tmp_path, "ROCKS\nSome notes.\n")


# Where blocks start (p. 19, p. 78) and where reading stops (p. 19)


def test_keywords_are_read_in_capitals(tmp_path):
    deck = load(tmp_path, edited(("\nGENER----1", "\nGener----1")))
    assert "GENER" not in deck.block_order and deck.generators == []


def test_data_in_a_block_is_never_a_keyword(tmp_path):
    for name in ("CONNE", "ENDCY", "ENDFI", "START"):
        deck = load(tmp_path, VALID.replace("SOIL1", name))
        assert deck.rocks == [name] and [e.rock for e in deck.elements] == [name, name]
        assert deck.block_order == [
            "ROCKS",
            "MULTI",
            "PARAM",
            "GENER",
            "ELEME",
            "CONNE",
            "INCON",
        ]
        assert deck.has_terminator is True and deck.has_start is False


@pytest.mark.parametrize("terminator", ["ENDCY", "ENDFI"])
def test_records_after_the_terminator_are_ignored(tmp_path, terminator):
    """ "Data records beyond ENDCY (or ENDFI) will be ignored" (p. 19)."""
    text = edited(
        ("\nCONNE----1", f"\n{terminator}\nCONNE----1"),
        ("\nENDCY----1", "\nTIMES\nnot an integer\nELEME\nA11 3"),
    )
    deck = load(tmp_path, text)
    assert deck.block_order == ["ROCKS", "MULTI", "PARAM", "GENER", "ELEME"]
    assert deck.has_terminator is True and deck.connections == []
    assert deck.initial_conditions == [] and [e.name for e in deck.elements] == [
        "A11 1",
        "A11 2",
    ]


def test_a_missing_terminator(tmp_path):
    deck = load(tmp_path, VALID.split("ENDCY")[0])
    assert deck.has_terminator is False


# Short records (p. 19: "up to 80 characters per record", fixed format)


def test_a_short_param_record_is_read_as_if_padded(tmp_path):
    deck = load(tmp_path, edited(("     100                       4\n", "     100\n")))
    assert deck.block_order[2] == "PARAM" and deck.has_terminator is True


# +++ in place of the closing blank record (p. 176)


def test_conne_may_end_on_a_plus_record(tmp_path):
    text = edited(
        ("1.0       1.0\n\nINCON", "1.0       1.0\n+++\n    1    1    1\nINCON")
    )
    deck = load(tmp_path, text)
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A11 1", "A11 2")
    ]
    assert [i.element for i in deck.initial_conditions] == ["A11 1", "A11 2"]
    assert deck.has_terminator is True


def test_incon_may_end_on_a_plus_record(tmp_path):
    text = edited(
        (
            "10.3                15.0\n\nENDCY",
            "10.3                15.0\n+++\n    1    1    1         0.0\nENDCY",
        )
    )
    deck = load(tmp_path, text)
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 1),
    ]
    assert deck.has_terminator is True


def test_gener_may_end_on_a_plus_record(tmp_path):
    deck = load(tmp_path, edited(("63000.0\n\nELEME", "63000.0\n+++\n    1\nELEME")))
    assert [(g.element, g.name) for g in deck.generators] == [("A11 1", "INF 1")]
    assert deck.block_order[3:] == ["GENER", "ELEME", "CONNE", "INCON"]
    assert [e.name for e in deck.elements] == ["A11 1", "A11 2"]
    assert deck.has_terminator is True


def test_a_plus_record_where_a_gener_table_belongs_does_not_end_gener(tmp_path):
    """With LTAB = 2, GENER.1.1, format 4E14.7, holds the generation times (p. 175): toughio
    fails on a +++ record there, and the error names that record's line."""
    gener = "A11 1INF 1                         COM1     1.0e-6   63000.0"
    text = edited((gener, f"{gener[:25]}    2{gener[30:]}\n+++"))
    line = text.splitlines().index("+++") + 1
    with pytest.raises(LoadError, match=rf"toughio failed to parse line {line}\."):
        load(tmp_path, text)


def test_a_plus_record_in_rocks_or_eleme_is_data(tmp_path):
    """ "A blank record closes the ROCKS data block" (p. 162), and the ELEME block (p. 172)."""
    rocks = "SOIL1         2600.0      0.35   1.0e-12   1.0e-12   1.0e-12       1.8     900.0\n"
    # Two more rock types after SOIL1, each with a negative NAD, so no more records.
    text = edited(
        (rocks, f"{rocks}+++02   -1{rocks[10:]}SOIL3   -1{rocks[10:]}"),
        ("A11 2          SOIL1", "+++03          +++02"),
    )
    deck = load(tmp_path, text)
    assert deck.rocks == ["SOIL1", "+++02", "SOIL3"]
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 1", "SOIL1"),
        ("+++03", "+++02"),
    ]


# Element names, (A3, I2) (pp. 168, 171-173)


def test_names_are_read_as_their_records_write_them(tmp_path):
    """toughio strips a name and aligns it right, so that A111 and a blank would be a blank and
    A111; the tool keeps each record's own columns."""
    deck = load(tmp_path, VALID.replace("A11 1", "A111 "), eos="EOS3")
    assert [e.name for e in deck.elements] == ["A111 ", "A11 2"]
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A111 ", "A11 2")
    ]
    assert [g.element for g in deck.generators] == ["A111 "]
    assert [i.element for i in deck.initial_conditions] == ["A111 ", "A11 2"]


def test_names_that_toughio_would_make_one_are_two_elements(tmp_path):
    """A111 and a blank is EL A11 and NE 1; a blank and A111 is EL ' A1' and NE 11."""
    text = edited(
        ("A11 2          SOIL1", "A111           SOIL1\n A111          SOIL1")
    )
    deck = load(tmp_path, text)
    assert [e.name for e in deck.elements] == ["A11 1", "A111 ", " A111"]


# INCON (pp. 168-169)


def test_a_blank_incon_2_record_is_a_record_of_zeros(tmp_path):
    text = edited(
        (
            "A11 1\n            101300.0                10.3                15.0\n",
            "A11 1\n\n",
        )
    )
    deck = load(tmp_path, text, eos="EOS3")
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 1),
    ]


def test_an_incon_1_record_without_primary_variables(tmp_path):
    text = edited(
        (
            "A11 1\n            101300.0                10.3                15.0\n",
            "A11 1\n",
        )
    )
    deck = load(tmp_path, text, eos="EOS3")
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 0),
        ("A11 2", 1),
    ]


def test_the_blank_record_that_closes_incon_is_not_a_record_of_zeros(tmp_path):
    text = edited(
        (
            "A11 2\n            101300.0                10.3                15.0\n",
            "A11 2\n",
        )
    )
    deck = load(tmp_path, text, eos="EOS3")
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 0),
    ]


def test_incon_records_are_not_counted_without_a_known_number_of_variables(tmp_path):
    text = edited(
        ("    2    3    2    6\n", ""),
        (
            "MULTI----1----*----2----*----3----*----4----*"
            "----5----*----6----*----7----*----8\n",
            "",
        ),
    )
    deck = load(tmp_path, text)
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", None),
        ("A11 2", None),
    ]


def test_whether_incon_was_read_with_the_number_of_primary_variables(tmp_path):
    """Without it, from --eos or MULTI, INCON's records were told apart by whether their first
    field reads as a number (T036). EOS7C's number is not in the sources used (T044)."""
    no_multi = edited(
        ("    2    3    2    6\n", ""),
        (
            "MULTI----1----*----2----*----3----*----4----*"
            "----5----*----6----*----7----*----8\n",
            "",
        ),
    )
    assert load(tmp_path, no_multi).incon_variables_known is False
    assert load(tmp_path, no_multi, eos="EOS7C").incon_variables_known is False
    assert load(tmp_path, no_multi, eos="EOS3").incon_variables_known is True
    assert load(tmp_path, VALID).incon_variables_known is True
    assert load(tmp_path, VALID, eos="EOS7C").incon_variables_known is True


# NSEQ (pp. 168, 171-174)


def test_eleme_nseq_defines_more_elements(tmp_path):
    text = edited(
        (
            "A11 1          SOIL1       0.1\nA11 2          SOIL1       0.1\n",
            "A11 1    2    1SOIL1       0.1\n",
        )
    )
    deck = load(tmp_path, text)
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 1", "SOIL1"),
        ("A11 2", "SOIL1"),
        ("A11 3", "SOIL1"),
    ]


def test_conne_nseq_steps_both_names(tmp_path):
    deck = load(
        tmp_path,
        edited(("A11 1A11 2                   3", "A11 1A11 2    2    1    1    3")),
    )
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A11 1", "A11 2"),
        ("A11 2", "A11 3"),
        ("A11 3", "A11 4"),
    ]


def test_conne_nseq_steps_each_name_by_itself(tmp_path):
    """NAD1 steps the first name and NAD2 the second (pp. 172-173): where the first stops past 99,
    the second's names go on, and the first's are None."""
    deck = load(
        tmp_path,
        edited(("A11 1A11 2                   3", "A1199A11 1    2    1    1    3")),
    )
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A1199", "A11 1"),
        (None, "A11 2"),
        (None, "A11 3"),
    ]
    assert deck.sequence_issues == [SequenceIssue("CONNE", "A1199A11 1", 2, "past 99")]


def test_gener_nseq_steps_the_element_and_the_source(tmp_path):
    deck = load(
        tmp_path,
        edited(
            (
                "A11 1INF 1                         COM1",
                "A11 1INF 1    1    1    2          COM1",
            )
        ),
    )
    assert [(g.element, g.name) for g in deck.generators] == [
        ("A11 1", "INF 1"),
        ("A11 2", "INF 3"),
    ]


def test_gener_nseq_does_not_apply_to_delv(tmp_path):
    """NSEQ is "not applicable for TYPE = DELV" (p. 174)."""
    deck = load(
        tmp_path,
        edited(
            (
                "A11 1INF 1                         COM1     1.0e-6   63000.0",
                "A11 1INF 1    3    1               DELV    1.0e-12     1.0e5",
            )
        ),
    )
    assert [g.element for g in deck.generators] == ["A11 1"]


def test_incon_nseq_steps_the_name(tmp_path):
    deck = load(tmp_path, edited(("\nA11 1\n", "\nA11 1    1    1\n")), eos="EOS3")
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", None),
        ("A11 2", 1),
    ]


def test_a_name_with_a_digit_that_is_not_0_to_9_has_no_code_number(tmp_path):
    deck = load(
        tmp_path,
        edited(
            (
                "A11 1INF 1                         COM1",
                "A11²1INF 1    1    1               COM1",
            )
        ),
    )
    assert [g.element for g in deck.generators] == ["A11²1"]
    assert deck.sequence_issues == [
        SequenceIssue("GENER", "A11²1", 1, "no code number")
    ]


def test_an_nseq_field_that_fortran_cannot_read_adds_no_names(tmp_path):
    deck = load(tmp_path, edited(("\nA11 1\n", "\nA11 1  1_0    1\n")), eos="EOS3")
    assert [i.element for i in deck.initial_conditions] == ["A11 1", "A11 2"]


def test_eleme_sequence_past_99(tmp_path):
    text = edited(
        (
            "A11 1          SOIL1       0.1\nA11 2          SOIL1       0.1\n",
            "A1198    3    1SOIL1       0.1\n",
        )
    )
    deck = load(tmp_path, text)
    assert [e.name for e in deck.elements] == ["A1198", "A1199"]
    assert deck.sequence_issues == [SequenceIssue("ELEME", "A1198", 3, "past 99")]


# MESH files


def test_an_empty_mesh_path_is_refused(tmp_path):
    with pytest.raises(
        LoadError, match="could not load MESH file '': no file name was given"
    ):
        load(tmp_path, VALID, mesh_path="")


def test_mesh_elements_and_connections_are_added(tmp_path):
    deck = load_deck(
        ROOT / "examples" / "external-mesh" / "INFILE",
        mesh_path=ROOT / "examples" / "external-mesh" / "MESH",
    )
    assert deck.uses_external_mesh is True
    assert [e.name for e in deck.elements] == ["A11 1", "A11 2"]
    assert [(c.element_1, c.element_2) for c in deck.connections] == [
        ("A11 1", "A11 2")
    ]


# Rock types in ELEME, columns 16-20 (p. 172)


@pytest.mark.parametrize(
    ("field", "rock"),
    [
        ("SOIL1", "SOIL1"),
        ("9    ", "9"),
        ("  123", "123"),
        ("1 2  ", "1 2"),
        (" 12  ", "12"),
        ("    1", 1),
        ("   01", 1),
        ("   1 ", 1),
        ("   12", 12),
        ("     ", None),
    ],
)
def test_a_rock_type_is_a_number_only_by_the_guides_rule(tmp_path, field, rock):
    """ "If the first three characters are blanks and the last two characters are numbers then
    they indicate the sequence number of the domain as entered in ROCKS"; the MESH file TOUGH2
    writes gives domain 1 as "    1" (p. 81, Figure 12)."""
    deck = load(tmp_path, edited(("A11 1          SOIL1", f"A11 1          {field}")))
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 1", rock),
        ("A11 2", "SOIL1"),
    ]


def test_rock_types_are_read_from_their_columns_for_longer_names(tmp_path):
    """toughio reads names of six to nine characters (README, known limit 1); MA1 and MA2 are
    then still columns 16-20."""
    rock = "9             2600.0      0.35   1.0e-12   1.0e-12   1.0e-12       1.8     900.0"
    text = (
        f"six-character names\nROCKS\n{rock}\n\nELEME\n"
        "A11 10         9           0.1\nA11 20         9           0.1\n\nCONNE\n"
        "A11 10A11 20                 3      0.05      0.05       1.0       1.0\n\nENDCY\n"
    )
    deck = load(tmp_path, text)
    assert deck.rocks == ["9"]
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 10", "9"),
        ("A11 20", "9"),
    ]


def test_a_repeated_element_takes_its_last_records_rock_type(tmp_path):
    """As toughio keeps a repeated element: one element, with its last record's fields."""
    again = "A11 1          9           0.1\n"
    deck = load(
        tmp_path,
        edited(
            (
                "A11 2          SOIL1       0.1\n",
                f"A11 2          SOIL1       0.1\n{again}",
            )
        ),
    )
    assert [(e.name, e.rock) for e in deck.elements] == [
        ("A11 1", "9"),
        ("A11 2", "SOIL1"),
    ]


# ROCKS: of NAD, "if zero or negative, defaults will take effect" (pp. 160-162)

ROCKS_1 = (
    "SOIL1         2600.0      0.35   1.0e-12   1.0e-12   1.0e-12       1.8     900.0\n"
)


@pytest.mark.parametrize("nad", ["   -1", "  -12", "  - 1", "    0"])
def test_a_negative_nad_is_read_as_a_blank_one(tmp_path, nad):
    deck = load(tmp_path, VALID, eos="EOS3")
    assert (
        load(tmp_path, edited((ROCKS_1, f"SOIL1{nad}{ROCKS_1[10:]}")), eos="EOS3")
        == deck
    )


def test_a_negative_nad_brings_no_more_records(tmp_path):
    soil_2 = ROCKS_1.replace("SOIL1", "SOIL2")
    deck = load(tmp_path, edited((ROCKS_1, f"SOIL1   -1{ROCKS_1[10:]}{soil_2}")))
    assert deck.rocks == ["SOIL1", "SOIL2"]
    # NAD = 2 brings ROCKS.1.1, here blank, and ROCKS.1.2 and 1.3; then the next rock type.
    more = (
        "\n    3            0.3      0.05\n    1            0.0       0.0       1.0\n"
    )
    deck = load(
        tmp_path,
        edited((ROCKS_1, f"SOIL1    2{ROCKS_1[10:]}{more}SOIL2   -1{soil_2[10:]}")),
    )
    assert deck.rocks == ["SOIL1", "SOIL2"]


# INDOM may come before ROCKS (p. 19)

INDOM = "START\nINDOM\nSOIL1\n            101300.0                10.3                15.0\n\n"


def test_indom_is_read_before_or_after_rocks(tmp_path):
    title = VALID.splitlines()[0]
    before = load(tmp_path, edited((f"{title}\n", f"{title}\n{INDOM}")))
    after = load(tmp_path, edited(("900.0\n\nMULTI", f"900.0\n\n{INDOM}MULTI")))
    assert before.block_order[:3] == ["START", "INDOM", "ROCKS"]
    assert after.block_order[:3] == ["ROCKS", "START", "INDOM"]
    before.block_order = after.block_order
    assert before == after


def test_a_name_in_indom_is_not_checked_against_rocks(tmp_path):
    """No check uses INDOM, and toughio is not asked to add it to ROCKS."""
    deck = load(
        tmp_path,
        edited(("900.0\n\nMULTI", f"900.0\n\n{INDOM}MULTI")).replace(
            "INDOM\nSOIL1", "INDOM\nSOIL9"
        ),
    )
    assert deck.rocks == ["SOIL1"] and deck.has_start is True


# NKIN (p. 162; EOS addenda, p. 80)


def _eos7r_from_eos7(param_4: str = "\n\n") -> str:
    """The valid example as an EOS7R deck started from EOS7 data: MULTI (5, 5, 2, 8, 3), as in
    the EOS addenda, p. 91, and four values for each element in INCON. param_4 replaces the
    records after PARAM.3."""
    text = edited(
        ("    2    3    2    6\n", "    5    5    2    8    3\n"),
        ("9.81\n\n\n\nGENER", f"9.81\n\n{param_4}GENER"),
    )
    eos3 = "            101300.0                10.3                15.0"
    assert text.count(eos3) == 2
    return text.replace(
        eos3,
        "            100000.0                 0.1                 0.0"
        "                20.0",
    )


def test_nkin_sets_the_primary_variables_in_incon(tmp_path):
    deck = load(tmp_path, _eos7r_from_eos7(), eos="EOS7R")
    assert (deck.multi_nk, deck.multi_nkin) == (5, 3)
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 1),
    ]


def test_nkin_sets_the_primary_variables_in_param_4(tmp_path):
    """PARAM.4 gives NKIN + 1 values (p. 167); toughio alone would read NK + 1, two records."""
    record = "            100000.0                 0.1                 0.0                20.0\n"
    deck = load(tmp_path, _eos7r_from_eos7(record), eos="EOS7R")
    assert deck.block_order == [
        "ROCKS",
        "MULTI",
        "PARAM",
        "GENER",
        "ELEME",
        "CONNE",
        "INCON",
    ]


def test_param_4_fields_that_hold_values_are_still_parsed(tmp_path):
    """With --eos EOS3, PARAM.4 holds three values (p. 167; EOS addenda, p. 34): text in the
    third field is not a number, and the deck is not read; in the fourth, it is not looked at."""
    values = "            101300.0                10.3"
    for field, read in (
        ("                text", False),
        ("                15.0text", True),
    ):
        text = edited(("9.81\n\n\n\nGENER", f"9.81\n\n{values}{field}\n\nGENER"))
        if read:
            assert load(tmp_path, text, eos="EOS3").has_terminator is True
        else:
            with pytest.raises(LoadError, match=r"toughio failed to parse line 11\."):
                load(tmp_path, text, eos="EOS3")


def test_a_deck_that_cannot_be_read_with_nkin_says_so(tmp_path):
    text = _eos7r_from_eos7(
        "            100000.0                 0.1                 x\n"
    )
    with pytest.raises(
        LoadError,
        match=r"toughio failed to parse line \d+\. MULTI sets NKIN = "
        r"3, so PARAM\.4 and INDOM were read with NKIN \+ 1 = 4 "
        r"primary variables\. The line may be malformed",
    ):
        load(tmp_path, text, eos="EOS7R")


def test_each_change_is_made_on_the_reading_that_shows_it(tmp_path):
    """A negative NAD stops toughio in ROCKS, before it reaches MULTI; NKIN then shows, and
    PARAM.4 stops toughio until it is read with NKIN + 1; only then is ENDCY reached, with a
    record after it."""
    record = "            100000.0                 0.1                 0.0                20.0\n"
    text = edited((ROCKS_1, f"SOIL1   -1{ROCKS_1[10:]}"), text=_eos7r_from_eos7(record))
    deck = load(tmp_path, f"{text}TIMES\nnot an integer\n", eos="EOS7R")
    assert deck.block_order == [
        "ROCKS",
        "MULTI",
        "PARAM",
        "GENER",
        "ELEME",
        "CONNE",
        "INCON",
    ]
    assert deck.rocks == ["SOIL1"] and (deck.multi_nk, deck.multi_nkin) == (5, 3)
    assert [(i.element, i.records) for i in deck.initial_conditions] == [
        ("A11 1", 1),
        ("A11 2", 1),
    ]
