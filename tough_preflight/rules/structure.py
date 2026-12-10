from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck


def check_structure(deck: Deck) -> list[Finding]:
    out: list[Finding] = []
    # toughio drops the title when line 1's first 5 chars collide with a block keyword,
    # so T010 can false-positive on such titles — known v1 limitation.
    if not deck.title:
        out.append(Finding("T010", Severity.ERROR, "deck has no title record"))
    if "ROCKS" not in deck.block_order:
        out.append(Finding("T011", Severity.ERROR, "missing required ROCKS block"))
    if not deck.has_terminator:
        out.append(Finding("T012", Severity.ERROR, "no ENDCY/ENDFI terminator",
                           suggestion="append an ENDCY record"))
    return out
