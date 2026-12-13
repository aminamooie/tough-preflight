"""Regression cases for positional assignment, including the serialized CLI contract."""

import json
from itertools import permutations
from pathlib import Path

import pytest
from typer.testing import CliRunner

from tough_preflight.adapter import load_deck
from tough_preflight.cli import app
from tough_preflight.model import Element, InitialCondition
from tough_preflight.validator import validate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
GOOD = (EXAMPLES / "ordered/INFILE").read_text()
BAD = (EXAMPLES / "swapped/INFILE").read_text()
FIRST = "A11 1\n            101300.0                10.3                15.0\n"
SECOND = "A11 2\n            101300.0                10.3                80.0\n"
assert FIRST + SECOND in GOOD and SECOND + FIRST in BAD


def check(tmp_path, text, *, mesh=None, eos="EOS3"):
    p = tmp_path / "INFILE"
    p.write_text(text)
    return validate(load_deck(p, eos=eos, mesh_path=mesh))


def test_cli_points_to_first_bad_line_carries_fix_and_leaves_input_intact(tmp_path):
    p = tmp_path / "INFILE"
    p.write_text(BAD)
    result = CliRunner().invoke(app, ["validate", str(p), "--eos", "EOS3", "--json"])
    assert result.exit_code == 1
    [obj] = json.loads(result.stdout)
    assert (obj["code"], obj["severity"], obj["location"]) == (
        "T037",
        "error",
        "line 24",
    )
    assert "expected 'A11 1', found 'A11 2'" in obj["message"]
    assert "primary variables" in obj["suggestion"]
    assert p.read_text() == BAD


@pytest.mark.parametrize(
    ("conditions", "message"),
    [
        (FIRST, "Missing 'A11 2'"),
        (SECOND, "Missing 'A11 1'"),
        (FIRST + FIRST, "Repeated 'A11 1'"),
        (FIRST + SECOND + SECOND, "end of grid"),
        ("", "end of INCON"),
        (FIRST + SECOND.replace("A11 2", "A1101"), "Repeated 'A11 1'"),
    ],
)
def test_coverage_even_when_every_individual_name_exists(tmp_path, conditions, message):
    report = check(tmp_path, GOOD.replace(FIRST + SECOND, conditions))
    assert not report.ok
    [f] = report.findings
    assert f.code == "T037" and message in f.message


@pytest.mark.parametrize("conditions", [SECOND + FIRST, SECOND, FIRST, ""])
def test_start_permits_partial_or_reordered_entries(tmp_path, conditions):
    text = GOOD.replace(FIRST + SECOND, conditions).replace("\nMULTI", "\nSTART\nMULTI")
    assert check(tmp_path, text).findings == []


def test_late_start_is_its_own_error(tmp_path):
    report = check(tmp_path, BAD.replace("\nENDCY", "\nSTART\nENDCY"))
    assert not report.ok
    assert [f.code for f in report.findings] == ["T021"]


def test_no_inline_incon_may_use_separate_file(tmp_path):
    text = GOOD.split("\nINCON")[0] + "\nENDCY\n"
    assert check(tmp_path, text).findings == []


def test_external_mesh_with_swapped_entries(tmp_path):
    text = BAD.split("\nELEME")[0] + "\nINCON" + BAD.split("\nINCON")[1]
    assert [f.code for f in check(tmp_path, text).findings] == ["T031"]
    report = check(tmp_path, text, mesh=EXAMPLES / "external-mesh/MESH")
    assert [f.code for f in report.findings] == ["T037"]


def test_two_mesh_sources_are_ambiguous(tmp_path):
    report = check(tmp_path, BAD, mesh=EXAMPLES / "external-mesh/MESH")
    assert [f.code for f in report.findings] == ["T038"]


def test_duplicate_raw_element_survives_toughio_deduplication_as_a_note(tmp_path):
    entry = "A11 1          SOIL1       0.1\n"
    assert entry in GOOD
    report = check(tmp_path, GOOD.replace(entry, entry + entry))
    assert [f.code for f in report.findings] == ["T038"]
    assert "multiple records" in report.findings[0].message


def test_zero_volume_is_still_a_grid_position(tmp_path):
    text = GOOD.replace(
        "A11 2          SOIL1       0.1", "A11 2          SOIL1       0.0"
    )
    assert text != GOOD and check(tmp_path, text).ok
    assert [f.code for f in check(tmp_path, text.replace(SECOND, "")).findings] == [
        "T037"
    ]


def test_nseq_uses_parent_line_and_expands_before_comparing(tmp_path):
    text = BAD.replace(SECOND + FIRST, SECOND.replace("A11 2", "A11 2    1   -1"))
    [f] = check(tmp_path, text).findings
    assert (f.code, f.location) == ("T037", "line 24")
    assert "Missing" not in f.message


def test_aliases_same_code_number(tmp_path):
    text = GOOD.replace(FIRST, FIRST.replace("A11 1", "A1101"))
    assert check(tmp_path, text).findings == []


def test_unknown_variable_count_does_not_invent_order(tmp_path):
    text = BAD.split("\nMULTI")[0] + "\nPARAM" + BAD.split("\nPARAM")[1]
    fs = check(tmp_path, text, eos=None).findings
    assert [f.code for f in fs] == ["T036", "T040"]
    assert "T037 was skipped" in fs[0].message


@pytest.mark.parametrize("modes", ["06" + "0" * 25, "0" * 26 + "1"])
def test_extended_or_generated_names_require_review(tmp_path, modes):
    text = BAD.replace("\nMULTI", f"\nMOMOP\n{modes}\nMULTI")
    fs = check(tmp_path, text).findings
    assert [f.code for f in fs] == ["T038"]
    assert "MOMOP" in fs[0].message


def test_permutation_property_and_literal_non_numeric_names(make_deck):
    names = ["AAA01", "AAA02", "CCCab", "DDD00", "EEExy"]
    for perm in permutations(names):
        deck = make_deck(
            elements=[Element(name, "POMED") for name in names],
            initial_conditions=[InitialCondition(name, 1) for name in perm],
        )
        assert validate(deck).ok == (names == list(perm))
        deck.has_start = True
        assert validate(deck).ok


@pytest.mark.parametrize("names", [["A11 1", "A1101"], ["A11101", "A11102"]])
def test_uncertain_or_wide_element_sequence_is_marked(make_deck, names):
    deck = make_deck(
        elements=[Element(name, "POMED") for name in names],
        generators=[],
        connections=[],
        initial_conditions=[InitialCondition(name, 1) for name in reversed(names)],
    )
    [f] = validate(deck).findings
    assert f.code == "T038"


def test_narrow_figure_matches_both_decks():
    source = (EXAMPLES.parent / "docs/assignment-small.svg").read_text()
    for i, y in enumerate([106, 151]):
        for x, deck in [(145, BAD), (263, GOOD)]:
            records = deck.split("INCON----", 1)[1].splitlines()
            temperature = int(float(records[2 + i * 2].split()[-1]))
            assert f'<text x="{x}" y="{y}">{temperature} °C</text>' in source
    assert "T037" in source and "line 24" in source
