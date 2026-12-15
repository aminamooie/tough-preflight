"""Keep the README's figures in step with the code, the example decks and the script that draws
them (scripts/make_figures.py).

- Every SVG in docs/ is what the script draws now, byte for byte. A change to a rule, to an
  example deck or to the script fails here until the figures are drawn again.
- The groups of the "what it checks" figure hold every rule function in the rule table once,
  in the order RULES runs them, and every check in the code once, with its severity.
- The README shows every figure.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

from tough_preflight.rules import PROFILES, RULES

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "make_figures", ROOT / "scripts" / "make_figures.py"
)
figures = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(figures)
DRAWN = figures.render_all()


def test_every_figure_in_docs_is_drawn_by_the_script():
    assert {p.name for p in (ROOT / "docs").glob("*.svg")} == set(DRAWN)


@pytest.mark.parametrize("name", sorted(DRAWN))
def test_committed_figure_matches_the_script(name):
    committed = (ROOT / "docs" / name).read_text(encoding="utf-8")
    assert committed == DRAWN[name], "draw them again: python scripts/make_figures.py"


def test_each_rule_function_is_in_one_group_in_the_order_rules_run():
    grouped = [name for _, _, names in figures.GROUPS for name in names]
    default = [rule.__name__ for rule in RULES]
    opt_in = [rule.__name__ for rules in PROFILES.values() for rule in rules]
    assert sorted(grouped) == sorted(default + opt_in)
    assert [names[0] for _, _, names in figures.GROUPS] == default


def test_the_groups_hold_every_check_once_with_its_severity():
    source = "\n".join(
        p.read_text(encoding="utf-8")
        for p in sorted((ROOT / "tough_preflight").rglob("*.py"))
    )
    in_code = dict(
        re.findall(r'Finding\(\s*"(T\d{3})",\s*Severity\.(ERROR|WARNING|INFO)', source)
    )
    drawn = [
        (code, severity)
        for _, _, checks in figures.groups()
        for code, (severity, _) in checks.items()
    ]
    assert len(drawn) == len(in_code) == 19
    assert dict(drawn) == in_code


def test_only_the_geothermal_profile_check_is_marked_opt_in():
    marked = [
        code
        for _, _, checks in figures.groups()
        for code, (_, opt_in) in checks.items()
        if opt_in
    ]
    assert marked == ["T042"]


def test_the_readme_shows_every_figure():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in DRAWN:
        assert f'"docs/{name}"' in readme, name
