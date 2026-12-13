from __future__ import annotations
import pytest
from tough_preflight.model import Deck, Element, Connection, Generator, InitialCondition


@pytest.fixture
def make_deck():
    def _make(**ov):
        base = dict(
            title_record="t",
            block_order=["ROCKS", "ELEME", "CONNE", "GENER", "INCON"],
            has_terminator=True,
            eos="EOS1",
            rocks=["POMED"],
            elements=[Element("AAA01", "POMED"), Element("AAA02", "POMED")],
            connections=[Connection("AAA01", "AAA02")],
            generators=[Generator("AAA01", "WEL01")],
            initial_conditions=[
                InitialCondition("AAA01", 1),
                InitialCondition("AAA02", 1),
            ],
            uses_external_mesh=False,
        )
        base.update(ov)
        return Deck(**base)

    return _make
