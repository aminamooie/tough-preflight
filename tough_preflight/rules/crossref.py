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
        if e.rock is not None and e.rock not in rockset:
            out.append(Finding("T032", Severity.ERROR,
                               f"element '{e.name}' uses material '{e.rock}' not in ROCKS",
                               location=e.name))
    return out
