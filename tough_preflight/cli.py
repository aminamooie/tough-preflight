from __future__ import annotations
import json
import sys
from enum import Enum
import typer
from .findings import ValidationReport, Severity
from .validator import validate
from .adapter import load_deck

try:
    from toughio._exceptions import ReadError as _ToughioReadError
except ImportError:  # pragma: no cover — guards against toughio moving this private module
    _ToughioReadError = None  # type: ignore[assignment,misc]


class Profile(str, Enum):
    """Opt-in rule sets (see PROFILES in tough_preflight.rules)."""

    geothermal = "geothermal"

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
    n = len(report.by_severity(Severity.INFO))
    notes = f", {n} note(s)" if n else ""
    lines.append(f"\n{len(report.findings)} finding(s): {e} error(s), {w} warning(s){notes}")
    return "\n".join(lines), code


@app.command("validate")
def validate_deck(path: str,
                  eos: str = typer.Option(
                      None, "--eos", help="EOS module the deck is written for, e.g. EOS1."),
                  mesh: str = typer.Option(
                      None, "--mesh",
                      help="MESH file with ELEME and CONNE blocks to check references against."),
                  json_out: bool = typer.Option(False, "--json", help="Print findings as JSON."),
                  profile: Profile = typer.Option(
                      None, "--profile",
                      help="Also run an opt-in rule set. 'geothermal' adds T042, a judgment "
                           "call that warns when --eos is not EOS1, EOS2 or EWASG.")):
    """Validate a TOUGH deck."""
    _load_errors = (OSError, ValueError) + ((_ToughioReadError,) if _ToughioReadError else ())
    try:
        deck = load_deck(path, eos=eos, mesh_path=mesh)
    except _load_errors as e:
        print(f"error: could not load deck '{path}': {e}", file=sys.stderr)
        raise typer.Exit(2)
    profiles = [profile.value] if profile is not None else []
    out, code = render_report(validate(deck, profiles=profiles), json_out)
    typer.echo(out)
    raise typer.Exit(code)
