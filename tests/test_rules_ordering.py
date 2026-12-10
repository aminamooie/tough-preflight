from __future__ import annotations
from tough_preflight.rules.ordering import check_ordering


def test_clean(make_deck):
    assert check_ordering(make_deck()) == []


def test_conne_before_eleme(make_deck):
    d = make_deck(block_order=["ROCKS", "CONNE", "ELEME"])
    assert [f.code for f in check_ordering(d)] == ["T020"]
