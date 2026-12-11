from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck
from ..names import name_key


def check_crossref(deck: Deck) -> list[Finding]:
    out: list[Finding] = []
    if deck.uses_external_mesh and not deck.elements:
        return [
            Finding(
                "T031",
                Severity.WARNING,
                "external MESH not loaded; cross-references unresolved",
                suggestion="pass --mesh to validate element references",
            )
        ]
    # Names are compared by EL and the number NE, as the format reads them (A3, I2; TOUGH2
    # guide, p. 172), so "A1101", "A11 1" and "A111 " name the same element.
    defined = {name_key(e.name) for e in deck.elements}
    refs: list[tuple[str, str]] = []
    for c in deck.connections:
        # A name that could not be worked out is None, and T035 reports its record.
        refs += [
            (name, "CONNE") for name in (c.element_1, c.element_2) if name is not None
        ]
    for g in deck.generators:
        refs.append((g.element, "GENER"))
    for ic in deck.initial_conditions:
        refs.append((ic.element, "INCON"))
    seen: set[tuple[object, str]] = set()
    for name, blk in refs:
        key = (name_key(name), blk)
        if key[0] in defined or key in seen:
            continue
        seen.add(key)
        if blk == "INCON" and not deck.has_start:
            # Format: "Without START, there must be a one-to-one correspondence between the
            # data in blocks ELEME and INCON" (TOUGH2 guide, p. 162; also p. 21).
            out.append(
                Finding(
                    "T033",
                    Severity.ERROR,
                    f"INCON names element '{name}', which is not in ELEME/MESH; "
                    f"without START, INCON and ELEME must correspond one to one "
                    f"(TOUGH2 guide, p. 162)",
                    location=name,
                )
            )
        else:
            # A judgment call: the guide does not say what TOUGH does with such a record.
            out.append(
                Finding(
                    "T030",
                    Severity.WARNING,
                    f"{blk} references element '{name}' not in ELEME/MESH; the guide "
                    f"does not say what TOUGH does with such a record",
                    location=name,
                )
            )
    if deck.initial_conditions and not deck.incon_variables_known:
        # A judgment call: an INCON.1 record is followed by as many records as the element's
        # primary variables take, four to a record (TOUGH2 guide, pp. 168-169). Without that
        # number, the records were told apart by whether their first field reads as a number
        # (adapter._read_incon), and the guide gives no other way to tell them apart.
        out.append(
            Finding(
                "T036",
                Severity.INFO,
                "T030 and T033 may have missed INCON names that read as numbers, such as "
                "12345: without the number of primary variables, from --eos or MULTI, "
                "such a name cannot be told from a record of primary variables",
            )
        )
    rockset = set(deck.rocks)
    for e in deck.elements:
        if e.rock is None:
            # Blank MA1/MA2 read as None (adapter._material). TOUGH3: "If no material
            # information is provided, an error message will be printed out (see Figure 3), and
            # the simulation will stop running" (EOS addenda, p. 89). The TOUGH2 guide v2.0
            # instead assigned such an element to the first ROCKS domain (p. 172); this tool
            # checks TOUGH3 decks.
            out.append(
                Finding(
                    "T032",
                    Severity.ERROR,
                    f"element '{e.name}' has a blank rock type, which stops TOUGH3 "
                    f"(EOS addenda, p. 89); TOUGH2 v2.0 gave it the first ROCKS "
                    f"entry (TOUGH2 guide, p. 172)",
                    suggestion="give the element a rock type from ROCKS",
                    location=e.name,
                )
            )
        elif isinstance(e.rock, int):
            # MA1/MA2 read as a number only where "the first three characters are blanks and
            # the last two characters are numbers", and the number is then "the sequence number
            # of the domain as entered in ROCKS" (TOUGH2 guide, p. 172; adapter._material).
            if not 1 <= e.rock <= len(deck.rocks):
                out.append(
                    Finding(
                        "T032",
                        Severity.ERROR,
                        f"element '{e.name}' uses rock type number {e.rock}; "
                        f"ROCKS has {len(deck.rocks)}",
                        location=e.name,
                    )
                )
        elif e.rock not in rockset:
            out.append(
                Finding(
                    "T032",
                    Severity.ERROR,
                    f"element '{e.name}' uses material '{e.rock}' not in ROCKS",
                    location=e.name,
                )
            )
    return out


def check_sequences(deck: Deck) -> list[Finding]:
    """T034 and T035: records with NSEQ > 0 whose names could not all be worked out.

    An ELEME record stands for NSEQ more elements, whose code numbers step by NADD, and "the
    maximum permissible code number NE + NSEQ*NADD is <= 99" (TOUGH2 guide, p. 172). CONNE,
    GENER and INCON records step their names the same way (pp. 169, 173 and 174), but the guide
    gives no limit for them, nor a rule for names that are not three characters and a two-digit
    code number.
    """
    out: list[Finding] = []
    for s in deck.sequence_issues:
        if s.block == "ELEME" and s.problem == "past 99":
            out.append(
                Finding(
                    "T034",
                    Severity.ERROR,
                    f"ELEME record '{s.name}' has NSEQ = {s.nseq}, which takes its "
                    f"code numbers past 99, the most the guide allows (TOUGH2 guide, "
                    f"p. 172)",
                    location=s.name,
                )
            )
        elif s.problem == "no code number":
            out.append(
                Finding(
                    "T035",
                    Severity.WARNING,
                    f"{s.block} record '{s.name}' has NSEQ = {s.nseq}, but its name "
                    f"is not three characters and a two-digit code number; the "
                    f"guide does not say how TOUGH names the rest, so they were not "
                    f"checked",
                    location=s.name,
                )
            )
        else:
            out.append(
                Finding(
                    "T035",
                    Severity.WARNING,
                    f"{s.block} record '{s.name}' has NSEQ = {s.nseq}, which takes its "
                    f"code numbers {s.problem}; the guide does not say how TOUGH "
                    f"names those, so they were not checked",
                    location=s.name,
                )
            )
    return out
