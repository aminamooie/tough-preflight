from __future__ import annotations


def test_make_deck(make_deck):
    d = make_deck()
    assert d.eos == "EOS1" and [e.name for e in d.elements] == ["AAA01","AAA02"]
    assert d.initial_conditions[0].n_values == 2
