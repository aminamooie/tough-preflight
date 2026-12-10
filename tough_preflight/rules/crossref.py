from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck


def check_crossref(deck: Deck) -> list[Finding]:
    out: list[Finding] = []
    defined = {e.name for e in deck.elements}
    if deck.uses_external_mesh and not defined:
        return [Finding("T031", Severity.WARNING,
                        "external MESH not loaded; cross-references unresolved",
                        suggestion="pass --mesh to validate element references")]
    refs: list[tuple[str, str]] = []
    for c in deck.connections:
        refs += [(c.element_1, "CONNE"), (c.element_2, "CONNE")]
    for g in deck.generators:
        refs.append((g.element, "GENER"))
    for ic in deck.initial_conditions:
        refs.append((ic.element, "INCON"))
    seen: set[tuple[str,str]] = set()
    for name, blk in refs:
        if name not in defined and (name,blk) not in seen:
            seen.add((name,blk))
            out.append(Finding("T030", Severity.ERROR,
                               f"{blk} references element '{name}' not in ELEME/MESH",
                               location=name))
    rockset = set(deck.rocks)
    for e in deck.elements:
        if e.rock is None:
            # toughio reads blank MA1/MA2 as None. TOUGH3: "If no material information is
            # provided, an error message will be printed out (see Figure 3), and the simulation
            # will stop running" (EOS addenda, p. 89). The TOUGH2 guide v2.0 instead assigned
            # such an element to the first ROCKS domain (p. 172); this tool checks TOUGH3 decks.
            out.append(Finding("T032", Severity.ERROR,
                               f"element '{e.name}' has a blank rock type, which stops TOUGH3 "
                               f"(EOS addenda, p. 89); TOUGH2 v2.0 gave it the first ROCKS "
                               f"entry (TOUGH2 guide, p. 172)",
                               suggestion="give the element a rock type from ROCKS",
                               location=e.name))
        elif isinstance(e.rock, int):
            # A material given as a number is the sequence number of a ROCKS entry
            # (TOUGH2 User's Guide v2.0, LBNL-43134, p. 172). toughio reads it as an int.
            if not 1 <= e.rock <= len(deck.rocks):
                out.append(Finding("T032", Severity.ERROR,
                                   f"element '{e.name}' uses rock type number {e.rock}; "
                                   f"ROCKS has {len(deck.rocks)}",
                                   location=e.name))
        elif e.rock not in rockset:
            out.append(Finding("T032", Severity.ERROR,
                               f"element '{e.name}' uses material '{e.rock}' not in ROCKS",
                               location=e.name))
    return out
