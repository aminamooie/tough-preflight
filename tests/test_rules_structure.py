from __future__ import annotations
from tough_preflight.findings import Severity
from tough_preflight.rules.structure import check_structure


def test_clean(make_deck):
    assert check_structure(make_deck()) == []


def test_all_three(make_deck):
    d = make_deck(title=None, has_terminator=False, block_order=["ELEME", "CONNE"])
    codes = {f.code for f in check_structure(d)}
    assert codes == {"T010", "T011", "T012"}
    assert all(f.severity is Severity.ERROR for f in check_structure(d))
