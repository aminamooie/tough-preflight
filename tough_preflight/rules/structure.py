from __future__ import annotations
from ..blockscan import KNOWN_BLOCKS, TERMINATORS
from ..findings import Finding, Severity
from ..model import Deck


def check_structure(deck: Deck) -> list[Finding]:
    out: list[Finding] = []
    # The first record of a deck is its title, and a blank title is allowed (TOUGH2 guide,
    # pp. 19 and 160). A block keyword there means the title line is missing. Keywords are
    # matched as the guide prints them, in capitals, so that a title such as "Multiphase flow"
    # is not taken for MULTI.
    keyword = (deck.title_record or "")[:5].rstrip()
    if keyword in KNOWN_BLOCKS or keyword in TERMINATORS:
        out.append(Finding("T010", Severity.ERROR,
                           f"the first record is the {keyword} keyword, not a title",
                           suggestion="add a title line above it; a blank line is allowed"))
    if "ROCKS" not in deck.block_order:
        out.append(Finding("T011", Severity.ERROR, "missing required ROCKS block"))
    if not deck.has_terminator:
        out.append(Finding("T012", Severity.ERROR, "no ENDCY/ENDFI terminator",
                           suggestion="append an ENDCY record"))
    return out
