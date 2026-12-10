from __future__ import annotations
import json
import sys
import typer
from .findings import ValidationReport, Severity
from .validator import validate
from .adapter import load_deck

try:
    from toughio._exceptions import ReadError as _ToughioReadError
except ImportError:  # pragma: no cover — toughio not installed in test env
    _ToughioReadError = None  # type: ignore[assignment,misc]

app = typer.Typer(help="Static checks for TOUGH3 input decks.")


@app.callback()
def main() -> None:
    """Static checks for TOUGH3 input decks."""


def render_report(report: ValidationReport, as_json: bool) -> tuple[str, int]:
    code = 0 if report.ok else 1
    if as_json:
        return json.dumps([{"code": f.code, "severity": f.severity.value, "message": f.message,
                            "location": f.location, "suggestion": f.suggestion}
                           for f in report.findings], indent=2), code
    lines = [f"{f.severity.value.upper()} {f.code}: {f.message}" for f in report.findings]
    e = len(report.by_severity(Severity.ERROR))
    w = len(report.by_severity(Severity.WARNING))
    lines.append(f"\n{len(report.findings)} finding(s): {e} error(s), {w} warning(s)")
    return "\n".join(lines), code


@app.command("validate")
def validate_deck(path: str, eos: str = typer.Option(None, "--eos"),
                  mesh: str = typer.Option(None, "--mesh"),
                  json_out: bool = typer.Option(False, "--json")):
    """Validate a TOUGH deck."""
    _load_errors = (OSError, ValueError) + ((_ToughioReadError,) if _ToughioReadError else ())
    try:
        deck = load_deck(path, eos=eos, mesh_path=mesh)
    except _load_errors as e:
        print(f"error: could not load deck '{path}': {e}", file=sys.stderr)
        raise typer.Exit(2)
    out, code = render_report(validate(deck), json_out)
    typer.echo(out)
    raise typer.Exit(code)
