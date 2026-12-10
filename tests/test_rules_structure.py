from __future__ import annotations
import pytest
from tough_preflight.findings import Severity
from tough_preflight.rules.structure import check_structure


def test_clean(make_deck):
    assert check_structure(make_deck()) == []


def test_all_three(make_deck):
    d = make_deck(title_record="ELEME----1----*", has_terminator=False,
                  block_order=["ELEME", "CONNE"])
    codes = {f.code for f in check_structure(d)}
    assert codes == {"T010", "T011", "T012"}
    assert all(f.severity is Severity.ERROR for f in check_structure(d))


@pytest.mark.parametrize("record", ["ROCKS----1----*----2", "ROCKS", "FOFT ----1", "ENDCY"])
def test_first_record_that_is_a_keyword(make_deck, record):
    [f] = check_structure(make_deck(title_record=record))
    assert f.code == "T010" and f"the {record[:5].rstrip()} keyword" in f.message


@pytest.mark.parametrize("record", ["", " " * 80, "two cells", "Multiphase flow in a soil column",
                                    "rocks of the valley"])
def test_first_record_that_is_a_title(make_deck, record):
    """TOUGH2 guide, p. 160: "If no title is desired, leave this record blank." """
    assert check_structure(make_deck(title_record=record)) == []


def test_deck_not_read_from_a_file_is_not_judged(make_deck):
    assert check_structure(make_deck(title_record=None)) == []
