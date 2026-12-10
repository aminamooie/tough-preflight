from __future__ import annotations
from pathlib import Path
import toughio
from tough_preflight.adapter import load_deck
from tough_preflight.validator import validate


def _write_minimal(path: Path):
    params = {
        "title": "corpus",
        "rocks": {"POMED": {"density":2650.0,"porosity":0.1,
                            "permeability":1e-13,"conductivity":2.1,"specific_heat":1000.0}},
        "options": {"n_cycle":10,"t_max":1e9,"gravity":9.81},
        "elements": {"AAA 1": {"material":"POMED","volume":1.0},
                     "AAA 2": {"material":"POMED","volume":1.0}},
        "connections": {"AAA 1AAA 2": {"interface_area":1.0,
                        "nodal_distances":[0.5,0.5],"permeability_direction":1,
                        "gravity_cosine_angle":0.0}},
        "initial_conditions": {"AAA 1": {"values":[1e5,10.0]},
                               "AAA 2": {"values":[1e5,10.0]}},
    }
    toughio.write_input(str(path), params)


def test_roundtrip_deck_has_no_errors(tmp_path: Path):
    p = tmp_path/"corpus.dat"
    _write_minimal(p)
    # ensure a terminator (write_input emits ENDCY); load and validate with the matching EOS
    deck = load_deck(p, eos="EOS1")
    report = validate(deck)
    errors = [f for f in report.findings if f.severity.value == "error"]
    assert errors == [], f"unexpected errors on a valid deck: {errors}"
