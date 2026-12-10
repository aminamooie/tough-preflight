from __future__ import annotations
import pytest
from tough_preflight.blockscan import keyword_at


@pytest.mark.parametrize(
    ("record", "keyword"),
    [
        ("ROCKS----1----*----2", "ROCKS"),
        ("ROCKS", "ROCKS"),
        ("ENDCY", "ENDCY"),
        ("ENDFI----1", "ENDFI"),
        ("FOFT ----1", "FOFT"),
        ("START OF A TEST", "START"),
    ],
)
def test_keyword_in_columns_1_to_5(record, keyword):
    assert keyword_at(record) == keyword


@pytest.mark.parametrize(
    "record",
    [
        "",
        " ROCKS",
        "rocks",
        "Multiphase flow",
        "Endcycle test",
        "A11 1          SOIL1       0.1",
        "+++",
    ],
)
def test_no_keyword(record):
    """Matched in capitals from column 1, as the guide prints the keywords and toughio reads
    them."""
    assert keyword_at(record) is None
