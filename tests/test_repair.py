from __future__ import annotations

from pathlib import Path

from tough_preflight.repair import repair_terminator


def test_appends_terminator(tmp_path: Path):
    src = tmp_path / "a.dat"
    src.write_text("title\nROCKS\nELEME\n")
    out = tmp_path / "a.fixed.dat"
    changed = repair_terminator(src, out)
    assert changed is True
    assert out.read_text().rstrip().endswith("ENDCY")


def test_noop_when_terminated(tmp_path: Path):
    src = tmp_path / "b.dat"
    src.write_text("title\nROCKS\nENDCY\n")
    out = tmp_path / "b.fixed.dat"
    assert repair_terminator(src, out) is False
    assert out.read_text() == src.read_text()
