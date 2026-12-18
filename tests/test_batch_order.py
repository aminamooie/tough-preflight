"""Demonstrate when a batch caller should withhold a run for missing evidence."""

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tough_preflight.cli import app

EXAMPLES = Path(__file__).parents[1] / "examples"
GOOD = (EXAMPLES / "ordered/INFILE").read_text()
BAD = (EXAMPLES / "swapped/INFILE").read_text()
EXTERNAL = (EXAMPLES / "external-mesh/INFILE").read_text()
MESH = str(EXAMPLES / "external-mesh/MESH")
FLAG = "--fail-on-skipped-order"
FIRST = GOOD.splitlines(keepends=True)[23:25]
SECOND = GOOD.splitlines(keepends=True)[25:27]


def run(p, *args):
    return CliRunner().invoke(app, ["validate", str(p), *args])


@pytest.mark.parametrize(
    "body,args,expected,required",
    [
        (GOOD, ["--eos", "EOS3"], 0, ""),
        (BAD, ["--eos", "EOS3"], 1, "T037"),
        (GOOD.replace("".join(FIRST), ""), ["--eos", "EOS3"], 1, "T037"),
        (GOOD.replace("".join(FIRST), "".join(SECOND)), ["--eos", "EOS3"], 1, "T037"),
        (EXTERNAL, ["--eos", "EOS3"], 3, "T031"),
        (EXTERNAL, ["--eos", "EOS3", "--mesh", MESH], 1, "T033"),
        (GOOD, ["--eos", "EOS3", "--mesh", MESH], 3, "T038"),
        (BAD.split("\nMULTI")[0] + "\nPARAM" + BAD.split("\nPARAM")[1], [], 3, "T036"),
        (BAD.replace("\nMULTI", "\nSTART\nMULTI"), ["--eos", "EOS3"], 0, ""),
        (EXTERNAL.replace("\nMULTI", "\nSTART\nMULTI"), ["--eos", "EOS3"], 0, "T031"),
        (EXTERNAL.split("\nINCON")[0] + "\nENDCY\n", ["--eos", "EOS3"], 0, "T031"),
        (EXTERNAL.replace("\nENDCY", "\nSTART\nENDCY"), ["--eos", "EOS3"], 1, "T021"),
        (EXTERNAL.replace("\nENDCY", "\n"), ["--eos", "EOS3"], 1, "T031"),
    ],
)
def test_optional_status_never_rewrites_json_or_input(
    tmp_path, body, args, expected, required
):
    p = tmp_path / "INFILE"
    p.write_text(body)
    original = run(p, *args, "--json")
    checked = run(p, FLAG, *args, "--json")
    assert checked.exit_code == expected, checked.output
    assert original.exit_code == (0 if expected == 3 else expected)
    assert original.stdout == checked.stdout
    findings = json.loads(checked.stdout)
    if required:
        assert any(f["code"] == required for f in findings)
    else:
        assert findings == []
    assert p.read_text() == body


def test_operator_sees_why_progress_stopped():
    response = run(EXAMPLES / "external-mesh/INFILE", "--eos", "EOS3", FLAG)
    assert response.exit_code == 3
    assert (
        "T031" in response.stdout
        and "INCON order remains unverified (exit 3)." in response.stdout
    )


def test_supplied_mesh_without_elements_reports_missing_records(tmp_path):
    mesh = tmp_path / "MESH"
    mesh.write_text("ELEME\n\n")
    deck = EXAMPLES / "external-mesh/INFILE"
    args = ["--eos", "EOS3", "--mesh", str(mesh), "--json"]
    default = run(deck, *args)
    strict = run(deck, *args, FLAG)
    assert (default.exit_code, strict.exit_code) == (0, 3)
    assert default.stdout == strict.stdout
    (warning,) = json.loads(strict.stdout)
    assert warning["code"] == "T031"
    assert "no external grid elements" in warning["message"]
    assert "ELEME records" in warning["suggestion"]


def test_read_failure_still_uses_exit_two(tmp_path):
    assert run(tmp_path / "absent", FLAG, "--json").exit_code == 2
