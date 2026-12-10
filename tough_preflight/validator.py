from __future__ import annotations
from collections.abc import Iterable
from .findings import ValidationReport
from .model import Deck
from .rules import PROFILES, RULES


def validate(deck: Deck, profiles: Iterable[str] = ()) -> ValidationReport:
    """Run the default rules, then the rules of each named opt-in profile."""
    if isinstance(profiles, str):
        profiles = (profiles,)
    rules = list(RULES)
    for name in dict.fromkeys(profiles):
        if name not in PROFILES:
            known = ", ".join(sorted(PROFILES))
            raise ValueError(f"unknown profile '{name}' (known: {known})")
        rules.extend(PROFILES[name])
    findings = []
    for rule in rules:
        findings.extend(rule(deck))
    return ValidationReport(findings=findings)
