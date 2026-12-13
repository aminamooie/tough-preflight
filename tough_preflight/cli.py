from __future__ import annotations
import json
import sys
from enum import Enum
import typer
from . import __version__
from .findings import ValidationReport, Severity
from .model import Deck
from .validator import validate
from .adapter import LoadError, load_deck


class Profile(str, Enum):
    """Opt-in rule sets (see PROFILES in tough_preflight.rules)."""

    geothermal = "geothermal"


app = typer.Typer(help="Static checks for TOUGH3 input decks.")


def _print_version(value: bool) -> None:
    if value:
        typer.echo(f"tough-preflight {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        callback=_print_version,
        is_eager=True,
        help="Print the version and exit.",
    ),
) -> None:
    """Static checks for TOUGH3 input decks."""


def render_report(report: ValidationReport, as_json: bool) -> tuple[str, int]:
    code = 0 if report.ok else 1
    if as_json:
        return json.dumps(
            [
                {
                    "code": f.code,
                    "severity": f.severity.value,
                    "message": f.message,
                    "location": f.location,
                    "suggestion": f.suggestion,
                }
                for f in report.findings
            ],
            indent=2,
        ), code
    lines = [
        f"{f.severity.value.upper()} {f.code}: {f.message}" for f in report.findings
    ]
    e = len(report.by_severity(Severity.ERROR))
    w = len(report.by_severity(Severity.WARNING))
    n = len(report.by_severity(Severity.INFO))
    notes = f", {n} note(s)" if n else ""
    lines.append(
        f"\n{len(report.findings)} finding(s): {e} error(s), {w} warning(s){notes}"
    )
    return "\n".join(lines), code


def positional_check_skipped(deck: Deck, report: ValidationReport) -> bool:
    """An inline INCON without START needs a positional comparison.

    Only use a report from validate(deck). The checker flags an unavailable
    external grid (T031), uncertain record boundaries (T036), or an ambiguous
    ordering (T038). This tells a caller why a clean exit could be inconclusive.
    """
    if deck.has_start or "START" in deck.block_order or "INCON" not in deck.block_order:
        return False
    return any(f.code in {"T031", "T036", "T038"} for f in report.findings)


@app.command("validate")
def validate_deck(
    path: str = typer.Argument(
        ..., metavar="DECK", help="The TOUGH3 input deck to check."
    ),
    eos: str = typer.Option(
        None, "--eos", help="EOS module the deck is written for, e.g. EOS1."
    ),
    mesh: str = typer.Option(
        None,
        "--mesh",
        help="MESH file with ELEME and CONNE blocks to check references against.",
    ),
    json_out: bool = typer.Option(False, "--json", help="Print findings as JSON."),
    fail_on_skipped_order: bool = typer.Option(
        False,
        "--fail-on-skipped-order",
        help="Exit 3 if an inline INCON without START needed an order check and it could not be completed. Errors still exit 1.",
    ),
    profile: Profile = typer.Option(
        None,
        "--profile",
        help="Also run an opt-in rule set. 'geothermal' adds T042, a judgment "
        "call that warns when --eos is not EOS1, EOS2 or EWASG.",
    ),
):
    """Validate a TOUGH deck."""
    try:
        deck = load_deck(path, eos=eos, mesh_path=mesh)
    except (
        LoadError
    ) as e:  # the message names the deck or the MESH file, and the reason
        print(f"error: {e}", file=sys.stderr)
        raise typer.Exit(2)
    profiles = [profile.value] if profile is not None else []
    report = validate(deck, profiles=profiles)
    out, code = render_report(report, json_out)
    if fail_on_skipped_order and code == 0 and positional_check_skipped(deck, report):
        code = 3
        if not json_out:
            out += "\nINCON order remains unverified (exit 3)."
    typer.echo(out)
    raise typer.Exit(code)
