from __future__ import annotations
from ..blockscan import TERMINATORS, keyword_at
from ..findings import Finding, Severity
from ..model import Deck


def check_structure(deck: Deck) -> list[Finding]:
    out: list[Finding] = []
    # The first record of a deck is always its title, which may hold any text (TOUGH2 guide,
    # pp. 19 and 160). One that begins with a block keyword in capitals is reported only as a
    # possibility: if the deck has no title line, that keyword's block is lost.
    keyword = keyword_at(deck.title_record or "")
    if keyword in TERMINATORS:
        out.append(
            Finding(
                "T010",
                Severity.WARNING,
                f"the title begins with {keyword}; if this deck has no title line, TOUGH reads this "
                f"line as the title, not as the end of the deck",
                suggestion="if this line is meant as the terminator, add a title line above it",
            )
        )
    elif keyword is not None:
        out.append(
            Finding(
                "T010",
                Severity.WARNING,
                f"the title begins with the block keyword {keyword}; if this deck has no title line, "
                f"TOUGH reads this line as the title and skips the {keyword} block",
                suggestion="if this line is meant as the keyword, add a title line above it; "
                "a blank line is allowed",
            )
        )
    if "ROCKS" not in deck.block_order:
        # A judgment call: the guide does not say that every deck needs ROCKS. Each element's
        # rock type refers to it (p. 172), and T032 reports each element whose rock type is not
        # in it.
        out.append(
            Finding(
                "T011",
                Severity.WARNING,
                "no ROCKS block; the guide does not say whether TOUGH runs without one",
                suggestion="add a ROCKS block that defines the deck's rock types",
            )
        )
    if not deck.has_terminator:
        out.append(
            Finding(
                "T012",
                Severity.ERROR,
                "no ENDCY/ENDFI terminator",
                suggestion="append an ENDCY record",
            )
        )
    return out
