from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck
from ..schema import SCHEMA


def check_eos(deck: Deck) -> list[Finding]:
    if deck.eos is None:
        return [
            Finding(
                "T040",
                Severity.WARNING,
                "no EOS given, so T041, T043 and T044 did not run",
                suggestion="pass --eos (e.g. EOS1)",
            )
        ]
    if not SCHEMA.is_known_eos(deck.eos):
        return [Finding("T041", Severity.ERROR, f"unknown EOS module '{deck.eos}'")]
    if not deck.initial_conditions:
        return []
    count = SCHEMA.incon_variable_count(deck.eos, deck.multi_nk, deck.multi_nkin)
    if count is None:
        return [
            Finding(
                "T044",
                Severity.INFO,
                f"INCON records not checked: no documented number of primary variables "
                f"for EOS '{deck.eos}'",
            )
        ]
    # INCON.2 is format 4E20.14, four values to a record, and an element with more than four
    # primary variables needs more than one record (TOUGH2 guide, pp. 168-169). A record's
    # blank fields read as zero, so only a missing record shows that values are missing.
    needed = -(-count // 4)
    source = f"EOS '{deck.eos}'"
    if count != SCHEMA.incon_variable_count(deck.eos):  # MULTI changed the default
        source += (
            f" with NKIN = {deck.multi_nkin}"
            if deck.multi_nkin
            else f" with NK = {deck.multi_nk}"
        )
    out: list[Finding] = []
    for ic in deck.initial_conditions:
        if ic.records is not None and ic.records < needed:
            out.append(
                Finding(
                    "T043",
                    Severity.ERROR,
                    f"INCON for '{ic.element}' gives {_records(ic.records)} of primary variables; "
                    f"{source} has {count}, which take {_records(needed)} of four values (TOUGH2 "
                    f"guide, p. 169)",
                    location=ic.element,
                )
            )
    return out


def _records(n: int) -> str:
    return "no record" if n == 0 else "1 record" if n == 1 else f"{n} records"


def check_geothermal_eos(deck: Deck) -> list[Finding]:
    """T042. Runs only with the "geothermal" profile (CLI: --profile geothermal).

    A judgment call, not an input-format rule: TOUGH3 is also used for CO2 storage,
    vadose-zone and waste studies, where other EOS modules are the right choice.
    A missing or unknown EOS is left to T040 and T041.
    """
    if deck.eos is None or not SCHEMA.is_known_eos(deck.eos):
        return []
    if SCHEMA.is_geothermal_eos(deck.eos):
        return []
    return [
        Finding(
            "T042",
            Severity.WARNING,
            f"EOS '{deck.eos}' is not a geothermal default (EOS1/EOS2/EWASG)",
        )
    ]
