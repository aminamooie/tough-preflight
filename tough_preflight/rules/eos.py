from __future__ import annotations
from ..findings import Finding, Severity
from ..model import Deck
from ..schema import SCHEMA


def check_eos(deck: Deck) -> list[Finding]:
    if deck.eos is None:
        return [Finding("T040", Severity.WARNING,
                        "no EOS given, so T041, T043 and T044 did not run",
                        suggestion="pass --eos (e.g. EOS1)")]
    if not SCHEMA.is_known_eos(deck.eos):
        return [Finding("T041", Severity.ERROR, f"unknown EOS module '{deck.eos}'")]
    if not deck.initial_conditions:
        return []
    if deck.multi_nkin and deck.multi_nkin != deck.multi_nk:
        # NKIN is the number of components the INCON data describe (TOUGH2 guide, p. 162).
        # The guides do not give the number of INCON values for that case in general.
        return [Finding("T044", Severity.INFO,
                        f"INCON value counts not checked: MULTI sets NKIN = {deck.multi_nkin} "
                        f"(NK = {deck.multi_nk})")]
    expected = SCHEMA.incon_value_count(deck.eos, deck.multi_nk)
    if expected is None:
        return [Finding("T044", Severity.INFO,
                        f"INCON value counts not checked: no documented count for "
                        f"EOS '{deck.eos}'")]
    out: list[Finding] = []
    for ic in deck.initial_conditions:
        if ic.n_values and ic.n_values != expected:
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
