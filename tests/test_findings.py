from __future__ import annotations
from tough_preflight.findings import Severity, Finding, ValidationReport


def test_ok_false_with_error():
    r = ValidationReport([Finding("T001", Severity.ERROR, "x"),
                          Finding("T002", Severity.WARNING, "y")])
    assert r.ok is False
    assert r.by_severity(Severity.WARNING) == [Finding("T002", Severity.WARNING, "y")]


def test_ok_true_warnings_only():
    assert ValidationReport([Finding("T002", Severity.WARNING, "y")]).ok is True
