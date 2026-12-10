from __future__ import annotations
from .findings import ValidationReport
from .model import Deck
from .rules import RULES


def validate(deck: Deck) -> ValidationReport:
    findings = []
    for rule in RULES:
        findings.extend(rule(deck))
    return ValidationReport(findings=findings)
