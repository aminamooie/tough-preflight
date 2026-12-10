from __future__ import annotations
from tough_preflight.validator import validate


def test_clean(make_deck):
    r = validate(make_deck())
    assert r.ok and r.findings == []


def test_aggregates(make_deck):
    d = make_deck(title=None, eos="EOSZ", has_terminator=False)
    r = validate(d)
    assert not r.ok
    assert {"T010", "T012", "T041"} <= {f.code for f in r.findings}
