from __future__ import annotations
import json
from typer.testing import CliRunner
from tough_preflight.cli import app, render_report
from tough_preflight.findings import Finding, Severity, ValidationReport


def test_human():
    out, code = render_report(ValidationReport([Finding("T010", Severity.ERROR, "no title")]), False)
    assert "ERROR T010" in out and code == 1


def test_json():
    out, code = render_report(ValidationReport([Finding("T042", Severity.WARNING, "non-geo eos")]), True)
    p = json.loads(out)
    assert p[0]["code"] == "T042" and code == 0


def test_validate_missing_file_exits_2():
    """Invoking validate on a nonexistent path must exit 2 with a clean message, not a traceback."""
    runner = CliRunner()
    result = runner.invoke(app, ["validate", "/no/such/deck.dat", "--eos", "EOS1"])
    assert result.exit_code == 2
    assert "error" in result.output.lower()
    assert "Traceback" not in result.output
