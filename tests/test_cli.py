from __future__ import annotations
import json
import re
from pathlib import Path
import toughio
from typer.testing import CliRunner
from tough_preflight import __version__
from tough_preflight.cli import app, render_report
from tough_preflight.findings import Finding, Severity, ValidationReport

VALID = str(Path(__file__).resolve().parents[1] / "examples" / "valid" / "INFILE")

# typer forces a terminal when GITHUB_ACTIONS, FORCE_COLOR or PY_COLORS is set, as on
# GitHub's runners: its help and usage errors then carry ANSI escape sequences. The
# terminal's width decides where their lines wrap. Tests that read them use _plain.
ANSI_ESCAPE = re.compile(
    r"\x1b\[[0-?]*[ -/]*[@-~]"  # CSI, such as a style
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # OSC, such as a link
)


def _plain(output: str) -> str:
    """The output as words: no ANSI escape sequences, and each run of whitespace, line
    breaks included, as one space, so that neither styles nor wrapping matter."""
    text = " ".join(ANSI_ESCAPE.sub("", output).split())
    assert "\x1b" not in text, text  # an escape sequence that ANSI_ESCAPE misses
    return text


def test_human():
    out, code = render_report(
        ValidationReport([Finding("T010", Severity.ERROR, "no title")]), False
    )
    assert "ERROR T010" in out and code == 1


def test_human_counts_notes_only_when_there_are_some():
    note = Finding("T044", Severity.INFO, "INCON records not checked")
    out, code = render_report(ValidationReport([note]), False)
    assert (
        out.endswith("1 finding(s): 0 error(s), 0 warning(s), 1 note(s)") and code == 0
    )
    out, _ = render_report(ValidationReport([]), False)
    assert out.endswith("0 finding(s): 0 error(s), 0 warning(s)")


def test_json():
    out, code = render_report(
        ValidationReport([Finding("T042", Severity.WARNING, "non-geo eos")]), True
    )
    p = json.loads(out)
    assert p[0]["code"] == "T042" and code == 0


def test_validate_missing_file_exits_2():
    """Invoking validate on a nonexistent path must exit 2 with a clean message, not a traceback."""
    runner = CliRunner()
    result = runner.invoke(app, ["validate", "/no/such/deck.dat", "--eos", "EOS1"])
    assert result.exit_code == 2
    assert "error" in result.output.lower()
    assert "Traceback" not in result.output


def test_validate_rejects_unknown_profile():
    """--profile accepts only the names in PROFILES; anything else is a usage error."""
    result = CliRunner().invoke(
        app, ["validate", "/no/such/deck.dat", "--profile", "nope"]
    )
    assert result.exit_code == 2
    text = _plain(result.output)
    assert "--profile" in text and "nope" in text
    assert "could not load deck" not in text  # rejected before the deck is read
    assert "Traceback" not in text


def _load_error(*args: str) -> str:
    """Run the CLI on a file that cannot be read; return its one-line message."""
    result = CliRunner().invoke(app, ["validate", *args])
    assert result.exit_code == 2, result.output
    assert "Traceback" not in result.output
    return result.output.strip()


def test_missing_mesh_names_the_mesh_file(tmp_path):
    mesh = tmp_path / "nope" / "MESH"
    message = _load_error(VALID, "--mesh", str(mesh))
    assert message.startswith(f"error: could not load MESH file '{mesh}': ")
    assert "No such file or directory" in message


PARSE_FAILURE = (
    "The line may be malformed, or it may be input that TOUGH accepts but toughio "
    "does not read (README, known limit 5)."
)


def test_unparseable_mesh_names_the_mesh_file_and_the_reason(tmp_path):
    mesh = tmp_path / "MESH"
    mesh.write_text("ELEME\nA11 1          SOIL1       not-a-volume\n\n")
    assert _load_error(VALID, "--mesh", str(mesh)) == (
        f"error: could not load MESH file '{mesh}': toughio failed to parse line 2. "
        f"{PARSE_FAILURE}"
    )


def test_input_that_toughio_does_not_read_exits_2_without_findings(tmp_path):
    """README, known limit 5: numbers in Fortran forms that toughio 1.15.1 does not read, in
    fields that the guide gives E formats (ROCKS.1, 7E10.4, p. 160; ELEME.1, 6E10.4, p. 172)."""
    text = Path(VALID).read_text()
    for name, old, new, line in [
        ("capital-d", "1.0e-12   1.0e-12   1.0e-12", "1.0D-12   1.0D-12   1.0D-12", 3),
        ("no-letter", "1.0e-12   1.0e-12   1.0e-12", " 1.0-12    1.0-12    1.0-12", 3),
        (
            "blank-inside",
            "A11 2          SOIL1       0.1",
            "A11 2          SOIL1      0. 1",
            18,
        ),
    ]:
        assert text.count(old) == 1
        deck = tmp_path / name
        deck.write_text(text.replace(old, new))
        assert _load_error(str(deck), "--eos", "EOS3") == (
            f"error: could not load deck '{deck}': toughio failed to parse line {line}. "
            f"{PARSE_FAILURE}"
        )


def test_mesh_without_block_keywords_names_the_mesh_file(tmp_path):
    mesh = tmp_path / "MESH"
    mesh.write_text("This is not a MESH file.\n")
    assert _load_error(VALID, "--mesh", str(mesh)) == (
        f"error: could not load MESH file '{mesh}': no line starts with a block keyword "
        "such as ROCKS, ELEME or ENDCY"
    )


def test_empty_deck_gives_a_reason(tmp_path):
    deck = tmp_path / "INFILE"
    deck.write_text("")
    assert (
        _load_error(str(deck))
        == f"error: could not load deck '{deck}': the file is empty"
    )
    deck.write_text("\n  \n")
    assert _load_error(str(deck)).endswith("': the file has only blank lines")


def test_file_that_is_not_a_deck_gives_a_reason(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("Some notes about a run.\n")
    assert _load_error(str(notes)).endswith(
        "': no line after the title starts with a block keyword such as ROCKS, ELEME or ENDCY"
    )


def test_empty_mesh_option_is_refused():
    assert _load_error(VALID, "--mesh", "") == (
        "error: could not load MESH file '': no file name was given"
    )


def test_error_without_a_message_is_reported_by_type(monkeypatch):
    def read_input(*args, **kwargs):
        raise ValueError()

    monkeypatch.setattr(toughio, "read_input", read_input)
    assert (
        _load_error(VALID)
        == f"error: could not load deck '{VALID}': ValueError, with no message"
    )


def test_version():
    result = CliRunner().invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output == f"tough-preflight {__version__}\n"


def test_help_names_the_argument_as_the_readme_does():
    result = CliRunner().invoke(app, ["validate", "--help"])
    assert result.exit_code == 0
    text = _plain(result.output)
    # typer 0.29 writes a required argument in braces on the usage line: {DECK}
    assert re.search(r"Usage: \S+ validate \[OPTIONS\] \{?DECK\}?\s", text)
    assert "path" not in text
