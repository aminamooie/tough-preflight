from __future__ import annotations

import os
from pathlib import Path

import pytest

from tough_preflight.adapter import LoadError
from tough_preflight.repair import repair_terminator

DECK = "title\nROCKS\nSOIL1\n\n"


def test_appends_terminator(tmp_path: Path):
    src = tmp_path / "a.dat"
    src.write_text(DECK)
    out = tmp_path / "a.fixed.dat"
    changed = repair_terminator(src, out)
    assert changed is True
    assert out.read_text() == DECK + "ENDCY\n"
    assert src.read_text() == DECK


def test_appends_terminator_after_a_last_line_without_a_line_end(tmp_path: Path):
    src = tmp_path / "a.dat"
    src.write_bytes(b"title\r\nROCKS\r\nSOIL1\r\n\r\na note")
    out = tmp_path / "a.fixed.dat"
    assert repair_terminator(src, out) is True
    assert out.read_bytes() == b"title\r\nROCKS\r\nSOIL1\r\n\r\na note\r\nENDCY\r\n"


@pytest.mark.parametrize("terminator", ["ENDCY", "ENDFI"])
def test_noop_when_terminated(tmp_path: Path, terminator):
    src = tmp_path / "b.dat"
    src.write_bytes(f"title\r\nROCKS\r\nSOIL1\r\n\r\n{terminator}\r\n".encode())
    out = tmp_path / "b.fixed.dat"
    assert repair_terminator(src, out) is False
    assert out.read_bytes() == src.read_bytes()


def test_a_title_or_rock_that_begins_with_endcy_is_not_a_terminator(tmp_path: Path):
    src = tmp_path / "c.dat"
    src.write_text("ENDCY of a test\nROCKS\nENDCY\n\n")
    out = tmp_path / "c.fixed.dat"
    assert repair_terminator(src, out) is True
    assert out.read_text().endswith("\n\nENDCY\n")


def _refused(src: Path, out: Path):
    before = src.read_bytes()
    with pytest.raises(ValueError, match="is the input file"):
        repair_terminator(src, out)
    assert src.read_bytes() == before


def test_refuses_to_write_over_its_input(tmp_path: Path):
    src = tmp_path / "d.dat"
    src.write_text(DECK)
    _refused(src, src)
    _refused(src, tmp_path / "." / "d.dat")


def test_refuses_a_symlink_to_its_input(tmp_path: Path):
    src = tmp_path / "e.dat"
    src.write_text(DECK)
    link = tmp_path / "e.link"
    os.symlink(src, link)
    _refused(src, link)
    _refused(link, src)


def test_refuses_a_hard_link_to_its_input(tmp_path: Path):
    src = tmp_path / "f.dat"
    src.write_text(DECK)
    link = tmp_path / "f.link"
    os.link(src, link)
    _refused(src, link)


def test_a_file_that_is_not_a_deck_is_not_changed(tmp_path: Path):
    src = tmp_path / "notes.txt"
    src.write_text("Some notes about a run.\n")
    out = tmp_path / "notes.fixed"
    with pytest.raises(
        LoadError, match="no line after the title starts with a block keyword"
    ):
        repair_terminator(src, out)
    assert not out.exists()


def test_a_missing_input_raises_load_error(tmp_path: Path):
    out = tmp_path / "missing.fixed"
    with pytest.raises(LoadError, match="could not load deck"):
        repair_terminator(tmp_path / "missing.dat", out)
    assert not out.exists()
