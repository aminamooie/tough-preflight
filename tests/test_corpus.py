from __future__ import annotations
from pathlib import Path
import pytest
import toughio
from toughio._exceptions import ReadError
from tough_preflight.adapter import load_deck
from tough_preflight.validator import validate


def _write_minimal(path: Path):
    params = {
        "title": "corpus",
        "rocks": {
            "POMED": {
                "density": 2650.0,
                "porosity": 0.1,
                "permeability": 1e-13,
                "conductivity": 2.1,
                "specific_heat": 1000.0,
            }
        },
        "options": {"n_cycle": 10, "t_max": 1e9, "gravity": 9.81},
        "elements": {
            "AAA 1": {"material": "POMED", "volume": 1.0},
            "AAA 2": {"material": "POMED", "volume": 1.0},
        },
        "connections": {
            "AAA 1AAA 2": {
                "interface_area": 1.0,
                "nodal_distances": [0.5, 0.5],
                "permeability_direction": 1,
                "gravity_cosine_angle": 0.0,
            }
        },
        "initial_conditions": {
            "AAA 1": {"values": [1e5, 10.0]},
            "AAA 2": {"values": [1e5, 10.0]},
        },
    }
    toughio.write_input(str(path), params)


def test_roundtrip_deck_has_no_errors(tmp_path: Path):
    p = tmp_path / "corpus.dat"
    _write_minimal(p)
    # ensure a terminator (write_input emits ENDCY); load and validate with the matching EOS
    deck = load_deck(p, eos="EOS1")
    report = validate(deck)
    errors = [f for f in report.findings if f.severity.value == "error"]
    assert errors == [], f"unexpected errors on a valid deck: {errors}"


# The decks below go through toughio's writer and reader, as a user's deck would.


def _write_deck(path: Path, **changes) -> Path:
    params = {
        "title": "two cells",
        "rocks": {
            "POMED": {
                "density": 2650.0,
                "porosity": 0.1,
                "permeability": 1e-13,
                "conductivity": 2.1,
                "specific_heat": 1000.0,
            }
        },
        "options": {"n_cycle": 10, "t_max": 1e9, "gravity": 9.81},
        "elements": {
            "AAA 1": {"material": "POMED", "volume": 1.0},
            "AAA 2": {"material": "POMED", "volume": 1.0},
        },
        "connections": {
            "AAA 1AAA 2": {
                "interface_area": 1.0,
                "nodal_distances": [0.5, 0.5],
                "permeability_direction": 1,
                "gravity_cosine_angle": 0.0,
            }
        },
    }
    params.update(changes)
    toughio.write_input(str(path), params)
    return path


def _codes(path: Path, eos: str) -> list[str]:
    return [f.code for f in validate(load_deck(path, eos=eos)).findings]


def test_eos7_deck_without_multi_takes_four_incon_values(tmp_path: Path):
    values = {"values": [1.0e5, 0.1, 0.0, 20.0]}  # P, Xb, X, T
    p = _write_deck(
        tmp_path / "eos7", initial_conditions={"AAA 1": values, "AAA 2": values}
    )
    assert "MULTI" not in p.read_text()
    assert _codes(p, "EOS7") == []


def test_multi_block_sets_nk(tmp_path: Path):
    values = {"values": [1.0e5, 20.0]}  # EOS4 water only: P, T
    p = _write_deck(
        tmp_path / "eos4",
        eos="eos4",
        n_component=1,
        initial_conditions={"AAA 1": values, "AAA 2": values},
    )
    deck = load_deck(p, eos="EOS4")
    assert (deck.multi_nk, deck.multi_nkin) == (1, None)
    assert _codes(p, "EOS4") == []


def test_multi_block_nkin_is_read(tmp_path: Path):
    values = {
        "values": [1.0e5, 0.1, 20.0]
    }  # P, Xb, T: data from an EOS7 run without air
    p = _write_deck(
        tmp_path / "eos7",
        eos="eos7",
        n_component_incon=2,
        initial_conditions={"AAA 1": values, "AAA 2": values},
    )
    deck = load_deck(p, eos="EOS7")
    assert (deck.multi_nk, deck.multi_nkin) == (3, 2)
    assert _codes(p, "EOS7") == []


def test_nkin_deck_for_eos7r_started_from_eos7_data(tmp_path: Path):
    """EOS addenda, Table 9, p. 80: NKIN = NK - 2 initializes EOS7R "from only four EOS7-style
    variables". toughio 1.15.1 alone reads NK + 1 = 6 values for each element and fails."""
    values = {"values": [1.0e5, 0.1, 0.0, 20.0]}  # EOS7 data for an EOS7R run
    # toughio cannot write for EOS7R, so MULTI (5, 5, 2, 6, 3) is built from its EOS7 defaults.
    p = _write_deck(
        tmp_path / "eos7r",
        eos="eos7",
        n_component=5,
        isothermal=True,
        n_component_incon=3,
        initial_conditions={"AAA 1": values, "AAA 2": values},
    )
    assert "    5    5    2    6    3" in p.read_text()
    with pytest.raises(ReadError):
        toughio.read_input(str(p))
    deck = load_deck(p, eos="EOS7R")
    assert (deck.multi_nk, deck.multi_nkin) == (5, 3)
    assert [i.records for i in deck.initial_conditions] == [1, 1]
    assert _codes(p, "EOS7R") == []


def test_deck_written_without_a_title_draws_no_t010(tmp_path: Path):
    """toughio writes a blank first record when there is no title; TOUGH2 guide p. 160:
    "If no title is desired, leave this record blank." """
    p = _write_deck(tmp_path / "untitled", title="")
    assert p.read_text().splitlines()[0].strip() == ""
    assert _codes(p, "EOS1") == []


def test_title_in_mixed_case_that_starts_like_a_keyword(tmp_path: Path):
    p = _write_deck(tmp_path / "multiphase", title="Multiphase flow in a soil column")
    assert _codes(p, "EOS1") == []


def test_deck_whose_first_record_is_a_block(tmp_path: Path):
    """The first record is the title (TOUGH2 guide, p. 19), so ROCKS is not read, and its rock
    types are not defined."""
    lines = _write_deck(tmp_path / "titled").read_text().splitlines()
    q = tmp_path / "headless"
    q.write_text("\n".join(lines[1:]) + "\n")  # the title line removed
    assert q.read_text().startswith("ROCKS")
    assert _codes(q, "EOS1") == ["T010", "T011", "T032", "T032"]


def test_title_that_starts_with_a_keyword_in_capitals(tmp_path: Path):
    """README, known limit 2: toughio alone reads such a title as the block it starts with; the
    tool reads it as the title and warns."""
    p = _write_deck(tmp_path / "start", title="START OF A TEST")
    assert toughio.read_input(str(p))["start"] is True
    assert load_deck(p, eos="EOS1").has_start is False
    assert _codes(p, "EOS1") == ["T010"]
    q = _write_deck(tmp_path / "rocks", title="ROCKS AND SOIL")
    with pytest.raises(ReadError, match="failed to parse line 2"):
        toughio.read_input(str(q))
    assert load_deck(q, eos="EOS1").rocks == ["POMED"]
    assert _codes(q, "EOS1") == ["T010"]


def test_numbered_rock_types(tmp_path: Path):
    p = _write_deck(
        tmp_path / "numbered",
        elements={
            "AAA 1": {"material": 1, "volume": 1.0},  # the first ROCKS entry
            "AAA 2": {"material": 2, "volume": 1.0},  # ROCKS has only one entry
            "AAA 3": {"volume": 1.0},  # blank: TOUGH3 stops (EOS addenda, p. 89)
        },
    )
    deck = load_deck(p, eos="EOS1")
    assert [e.rock for e in deck.elements] == [1, 2, None]
    assert [(f.code, f.location) for f in validate(deck).findings] == [
        ("T032", "AAA 2"),
        ("T032", "AAA 3"),
    ]


def _eleme_rows(path: Path) -> list[str]:
    lines = path.read_text().splitlines()
    start = next(i for i, x in enumerate(lines) if x.startswith("ELEME")) + 1
    rows: list[str] = []
    for line in lines[start:]:
        if not line.strip():
            break
        rows.append(line)
    return rows


def test_blank_rock_type_draws_t032(tmp_path: Path):
    """EOS addenda p. 89: "If no material information is provided, an error message will be
    printed out (see Figure 3), and the simulation will stop running." The TOUGH2 guide, p. 172,
    gave such an element the first ROCKS entry; TOUGH3's rule applies."""
    p = _write_deck(
        tmp_path / "one-blank",
        elements={
            "AAA 1": {"material": "POMED", "volume": 1.0},
            "AAA 2": {"volume": 1.0},
        },
    )
    assert [row[15:20] for row in _eleme_rows(p)] == ["POMED", "     "]
    assert [e.rock for e in load_deck(p, eos="EOS1").elements] == ["POMED", None]
    [f] = validate(load_deck(p, eos="EOS1")).findings
    assert (f.code, f.location) == ("T032", "AAA 2")
    assert "Specify a material" in f.message


def test_deck_whose_rock_types_are_all_blank_draws_t032_for_each(tmp_path: Path):
    p = _write_deck(
        tmp_path / "all-blank",
        elements={
            "AAA 1": {"volume": 1.0},
            "AAA 2": {"volume": 1.0},
        },
    )
    assert [row[15:20] for row in _eleme_rows(p)] == ["     ", "     "]
    assert [e.rock for e in load_deck(p, eos="EOS1").elements] == [None, None]
    assert _codes(p, "EOS1") == ["T032", "T032"]


def test_known_limit_material_fields_read_as_numbers(tmp_path: Path):
    """README, known limit 3: toughio reads a whole number with blanks around it as a number,
    so the tool reads the field itself, by the guide's rule (p. 172)."""
    lines = _write_deck(tmp_path / "fields").read_text().splitlines()
    row = (
        lines.index(next(x for x in lines if x.startswith("ELEME"))) + 1
    )  # record AAA 1
    assert lines[row].startswith("AAA 1")
    for field, by_toughio, by_the_tool in [
        ("1    ", 1, "1"),
        ("  123", 123, "123"),
        ("1 2  ", "1 2", "1 2"),
        ("    1", 1, 1),
    ]:
        edited = (
            lines[:row] + [lines[row][:15] + field + lines[row][20:]] + lines[row + 1 :]
        )
        q = tmp_path / "edited"
        q.write_text("\n".join(edited) + "\n")
        assert (
            toughio.read_input(str(q))["elements"]["AAA 1"]["material"] == by_toughio
        ), field
        assert load_deck(q).elements[0].rock == by_the_tool, field
