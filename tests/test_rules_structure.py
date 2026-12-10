from __future__ import annotations
import pytest
from tough_preflight.findings import Severity
from tough_preflight.rules.structure import check_structure


def test_clean(make_deck):
    assert check_structure(make_deck()) == []


def test_all_three(make_deck):
    d = make_deck(
        title_record="ELEME----1----*",
        has_terminator=False,
        block_order=["ELEME", "CONNE"],
    )
    severities = {f.code: f.severity for f in check_structure(d)}
    assert severities == {
        "T010": Severity.WARNING,
        "T011": Severity.WARNING,
        "T012": Severity.ERROR,
    }


@pytest.mark.parametrize(
    ("record", "keyword"),
    [
        ("ROCKS----1----*----2", "ROCKS"),
        ("ROCKS", "ROCKS"),
        ("FOFT ----1", "FOFT"),
        ("START OF A TEST", "START"),
        ("ROCKS AND SOIL", "ROCKS"),
    ],
)
def test_title_that_begins_with_a_block_keyword(make_deck, record, keyword):
    """The first record is the title (TOUGH2 guide, p. 19), so this is only a possibility."""
    [f] = check_structure(make_deck(title_record=record))
    assert (f.code, f.severity) == ("T010", Severity.WARNING)
    assert f.message == (
        f"the title begins with the block keyword {keyword}; if this deck has "
        f"no title line, TOUGH reads this line as the title and skips the "
        f"{keyword} block"
    )


def test_title_that_begins_with_a_terminator(make_deck):
    [f] = check_structure(make_deck(title_record="ENDCY"))
    assert (f.code, f.severity) == ("T010", Severity.WARNING)
    assert "not as the end of the deck" in f.message


@pytest.mark.parametrize(
    "record",
    [
        "",
        " " * 80,
        "two cells",
        "Multiphase flow in a soil column",
        "rocks of the valley",
        "Endcycle test",
        " ROCKS",
    ],
)
def test_first_record_that_is_a_title(make_deck, record):
    """TOUGH2 guide, p. 160: "If no title is desired, leave this record blank." """
    assert check_structure(make_deck(title_record=record)) == []


def test_deck_not_read_from_a_file_is_not_judged(make_deck):
    assert check_structure(make_deck(title_record=None)) == []


def test_missing_rocks_is_a_judgment_call(make_deck):
    [f] = check_structure(make_deck(block_order=["ELEME", "CONNE"]))
    assert (f.code, f.severity) == ("T011", Severity.WARNING)
    assert "the guide does not say" in f.message
