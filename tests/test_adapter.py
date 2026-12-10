from __future__ import annotations
from tough_preflight.adapter import deck_from_toughio


def test_maps_verified_shapes():
    parsed = {
        "title": "demo",
        "rocks": {"POMED": {"density": 2650.0}},
        "elements": {"AAA01": {"material": "POMED"}, "AAA02": {"material": "POMED"}},
        "connections": {"AAA01AAA02": {"interface_area": 1.0}},
        "generators": [{"label": "AAA01", "name": "WEL01", "type": "COM1"}],
        "initial_conditions": {"AAA01": {"values": [1e5, 10.0]}},
    }
    deck = deck_from_toughio(parsed, block_order=["ROCKS","ELEME","CONNE","GENER","INCON"],
                             has_terminator=True, eos="eos1", title_record="demo")
    assert deck.title_record == "demo"
    assert deck.eos == "EOS1"
    assert deck.rocks == ["POMED"]
    assert [e.name for e in deck.elements] == ["AAA01", "AAA02"]
    assert deck.elements[0].rock == "POMED"
    assert deck.connections[0].element_1 == "AAA01"   # split "AAA01AAA02" at len 5
    assert deck.connections[0].element_2 == "AAA02"
    assert deck.generators[0].element == "AAA01" and deck.generators[0].name == "WEL01"
    assert deck.initial_conditions[0].element == "AAA01"
    assert deck.initial_conditions[0].n_values == 2
