"""Keep README.md in step with the code by running what it shows.

- Every command in the Examples table goes through the CLI; its exit status and
  finding IDs must match the table, and every file under examples/ must be in it.
- The Quick start command must print exactly the output shown there.
- The Checks table must list the same IDs and severities as the code.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tough_preflight.adapter import load_deck
from tough_preflight.cli import app
from tough_preflight.repair import repair_terminator
from tough_preflight.validator import validate

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")


def section(title: str) -> str:
    match = re.search(
        rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", README, re.MULTILINE | re.DOTALL
    )
    assert match, f"README.md has no '## {title}' section"
    return match.group(1)


EXAMPLE_ROWS = re.findall(
    r"^\| `(tough-preflight [^`]+)` \| (\d) \| ([^|]+?) \|$",
    section("Examples"),
    re.MULTILINE,
)


def run_cli(command: str, monkeypatch) -> tuple[int, str]:
    argv = shlex.split(command)
    assert argv[0] == "tough-preflight", command
    monkeypatch.chdir(ROOT)  # README paths are relative to the repository root
    result = CliRunner().invoke(app, argv[1:])
    return result.exit_code, result.output


def finding_ids(output: str) -> list[str]:
    return re.findall(r"^(?:ERROR|WARNING|INFO) (T\d{3}):", output, re.MULTILINE)


def test_examples_table_was_found():
    assert len(EXAMPLE_ROWS) >= 6


@pytest.mark.parametrize(("command", "exit_status", "findings"), EXAMPLE_ROWS)
def test_example_command(command, exit_status, findings, monkeypatch):
    code, output = run_cli(command, monkeypatch)
    expected = (
        [] if findings.strip() == "none" else [x.strip() for x in findings.split(",")]
    )
    assert finding_ids(output) == expected, output
    assert code == int(exit_status), output


def test_every_example_file_is_in_the_table():
    used = {
        arg
        for command, _, _ in EXAMPLE_ROWS
        for arg in shlex.split(command)
        if arg.startswith("examples/")
    }
    present = {
        p.relative_to(ROOT).as_posix()
        for p in (ROOT / "examples").rglob("*")
        if p.is_file()
    }
    assert present == used


def test_quick_start_output(monkeypatch):
    blocks = re.findall(r"```(\w+)\n(.*?)```", section("Quick start"), re.DOTALL)
    commands = [
        line
        for lang, body in blocks
        if lang == "sh"
        for line in body.splitlines()
        if line.startswith("tough-preflight ")
    ]
    outputs = [body for lang, body in blocks if lang == "text"]
    assert len(commands) == 1 and len(outputs) == 1
    assert commands[0] in [command for command, _, _ in EXAMPLE_ROWS]
    _, output = run_cli(commands[0], monkeypatch)
    assert output.rstrip("\n") == outputs[0].rstrip("\n")


def test_checks_table_matches_the_code():
    documented = dict(
        re.findall(
            r"^\| (T\d{3}) \| (ERROR|WARNING|INFO) \|", section("Checks"), re.MULTILINE
        )
    )
    source = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "tough_preflight").rglob("*.py"))
    )
    in_code = dict(
        re.findall(r'Finding\(\s*"(T\d{3})",\s*Severity\.(ERROR|WARNING|INFO)', source)
    )
    assert len(in_code) == 16
    assert documented == in_code
    assert f"There are {len(in_code)} checks;" in README


def test_the_known_limit_that_the_parse_failure_message_names():
    """LoadError names "README, known limit 5" when toughio cannot parse a line."""
    from tough_preflight.adapter import _PARSE_FAILURE_NOTE

    number = re.search(r"README, known limit (\d+)", _PARSE_FAILURE_NOTE).group(1)
    limits = dict(
        re.findall(r"^(\d+)\. \*\*(.+?)\*\*", section("Known limits"), re.MULTILINE)
    )
    assert limits[number] == "Input that toughio cannot read."


def test_repair_example(tmp_path):
    fixed = tmp_path / "INFILE"
    assert repair_terminator(ROOT / "examples/missing-terminator/INFILE", fixed) is True
    assert validate(load_deck(fixed, eos="EOS3")).findings == []


def test_console_script():
    """The installed entry point runs; CliRunner above calls the app directly."""
    script = Path(sys.executable).with_name("tough-preflight")
    assert script.exists(), "install the package first: pip install -e '.[dev]'"
    proc = subprocess.run(
        [str(script), "validate", "examples/valid/INFILE", "--eos", "EOS3"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "0 finding(s): 0 error(s), 0 warning(s)"
