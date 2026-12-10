from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck


def check_ordering(deck: Deck) -> list[Finding]:
    bo = deck.block_order
    if "ELEME" in bo and "CONNE" in bo and bo.index("CONNE") < bo.index("ELEME"):
        return [Finding("T020", Severity.ERROR, "CONNE block precedes ELEME")]
    return []
