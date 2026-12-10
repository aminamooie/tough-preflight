from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck
from ..schema import SCHEMA


def check_eos(deck: Deck) -> list[Finding]:
    if deck.eos is None:
        return [Finding("T040", Severity.WARNING, "no EOS specified",
                        suggestion="pass --eos (e.g. EOS1)")]
    if not SCHEMA.is_known_eos(deck.eos):
        return [Finding("T041", Severity.ERROR, f"unknown EOS module '{deck.eos}'")]
    out: list[Finding] = []
    expected = SCHEMA.primary_variable_count(deck.eos)
    for ic in deck.initial_conditions:
        if ic.n_values and expected and ic.n_values != expected:
            out.append(Finding("T043", Severity.ERROR,
                f"INCON for '{ic.element}' has {ic.n_values} values; "
                f"EOS '{deck.eos}' expects {expected}", location=ic.element))
    return out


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
    return [Finding("T042", Severity.WARNING,
                    f"EOS '{deck.eos}' is not a geothermal default (EOS1/EOS2/EWASG)")]
