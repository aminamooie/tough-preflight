from __future__ import annotations

from collections import Counter
from itertools import zip_longest

from ..findings import Finding, Severity
from ..model import Deck
from ..names import name_key


def check_ordering(deck: Deck) -> list[Finding]:
    """Block order and positional assignment, TOUGH3 User's Guide, pp. 45–46."""
    bo = deck.block_order
    out: list[Finding] = []
    if "ELEME" in bo and "CONNE" in bo and bo.index("CONNE") < bo.index("ELEME"):
        out.append(Finding("T020", Severity.ERROR, "CONNE block precedes ELEME"))
    if "START" in bo and "INCON" in bo and bo.index("START") > bo.index("INCON"):
        out.append(
            Finding(
                "T021",
                Severity.ERROR,
                "START follows INCON. Move START before INCON for flexible initialization.",
                location="START",
            )
        )
    elif not deck.has_start and "START" not in bo and "INCON" in bo:
        out.extend(_positional_assignment(deck))
    return out


def _positional_assignment(deck: Deck) -> list[Finding]:
    """The kth record goes to the kth element even if every name resolves.

    Work on expanded names. Report one actionable discrepancy rather than a
    cascade of errors for each position shifted by a single omission.
    """
    actual = deck.initial_conditions
    if not deck.elements and deck.uses_external_mesh:
        return []  # T031 reports the unresolved external grid.
    if not deck.incon_variables_known and actual:
        return []  # T036 reports that we cannot reliably split INCON records.
    expected = [name_key(e.name) for e in deck.elements]
    keys = set(expected)
    limit = deck.position_limit
    if not limit and any(s.block in ("ELEME", "INCON") for s in deck.sequence_issues):
        limit = "a name sequence could not be expanded"
    if not limit and any(len(e.name) != 5 for e in deck.elements):
        limit = "positional checks support five-character element names"
    if not limit and len(expected) != len(keys):
        limit = "multiple elements have the same name after expansion"
    if not limit and not expected:
        limit = "no readable grid elements were found"
    if limit:
        return [
            Finding(
                "T038",
                Severity.INFO,
                f"INCON order was not checked because {limit}.",
                location="INCON",
            )
        ]
    observed = [name_key(ic.element) for ic in actual]
    if any(key not in keys for key in observed):
        return []  # T033 already names each unknown element and blocks the deck.
    if observed == expected:
        return []
    first = next(
        i for i, (a, b) in enumerate(zip_longest(expected, observed)) if a != b
    )
    want = f"'{deck.elements[first].name}'" if first < len(expected) else "end of grid"
    got = f"'{actual[first].element}'" if first < len(actual) else "end of INCON"
    line = actual[first].line if first < len(actual) else None
    where = f"line {line}" if line else "INCON"
    counts = Counter(observed)
    repeated = next(
        (ic.element for ic in actual if counts[name_key(ic.element)] > 1), None
    )
    missing = next(
        (e.name for e in deck.elements if name_key(e.name) not in counts), None
    )
    detail = f" Repeated '{repeated}'." if repeated else ""
    if missing:
        detail += f" Missing '{missing}'."
    return [
        Finding(
            "T037",
            Severity.ERROR,
            f"Without START, INCON must follow grid order. At position {first + 1} "
            f"({where}), expected {want}, found {got}.{detail}",
            location=where,
            suggestion="Check one entry per grid element. Move each name together with its primary variables.",
        )
    ]
