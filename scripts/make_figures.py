"""Draw the README's figures as SVG files in docs/, from this repository's own files.

- checks.svg: what tough-preflight checks. The checks are grouped by the rule function that
  reports them, in the order RULES runs them (tough_preflight/rules/__init__.py). Each check's
  code and severity are read from the Finding(...) calls in the rule modules.
- assignment.svg: the grid order and the INCON entries of examples/swapped/INFILE and
  examples/ordered/INFILE, as tough-preflight reads them, and the finding it reports.

Each figure is drawn in a light and a dark version (-dark), and in a wide and a narrow one
(-small, for screens up to 600 px wide), so eight files in all. Run it from the root of a clone
with the package installed:

    python scripts/make_figures.py

tests/test_figures.py fails while a committed figure differs from what this script draws.
"""

from __future__ import annotations

import ast
import inspect
from collections import Counter
from pathlib import Path

from tough_preflight.adapter import load_deck
from tough_preflight.rules import PROFILES, RULES
from tough_preflight.validator import validate

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"

SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'Liberation Mono', monospace"
# Text is laid out with Helvetica's advance widths, and every line must still fit if the font a
# viewer gets is this much wider.
SLACK = 1.12

# Surfaces and inks for each mode. The status colors (error, warning, good) are the same in both
# modes, and each always comes with its own icon shape and a label, never with color alone.
THEMES = {
    "light": {
        "surface": "#ffffff",
        "border": "#e7e7e7",
        "ink": "#191919",
        "ink2": "#666666",
        "wash": "0.07",
        "error": "#dc3c3d",
        "warning": "#fbb315",
        "good": "#0aac23",
    },
    "dark": {
        "surface": "#191919",
        "border": "#303030",
        "ink": "#efefef",
        "ink2": "#9c9c9c",
        "wash": "0.12",
        "error": "#dc3c3d",
        "warning": "#fbb315",
        "good": "#0aac23",
    },
}
ON_STATUS = "#ffffff"  # the mark inside an error or a good icon
ON_WARNING = "#0b0b0b"  # the mark inside a warning icon

# One group per rule function, in the order RULES runs them. The rule of the opt-in geothermal
# profile joins check_eos, the other rule of its module. Each description fits one line of the
# wide figure.
GROUPS = [
    (
        "Structure",
        "The title line, a ROCKS block, and an ENDCY or ENDFI at the end",
        ("check_structure",),
    ),
    (
        "Order",
        "Block order, and the order of INCON entries against the grid",
        ("check_ordering",),
    ),
    (
        "Cross-references",
        "Every named cell is in the grid; every rock type is in ROCKS",
        ("check_crossref",),
    ),
    (
        "Name sequences",
        "Records that stand for several cells (NSEQ) expand to valid names",
        ("check_sequences",),
    ),
    (
        "EOS module",
        "--eos names a known module; INCON has enough records for it",
        ("check_eos", "check_geothermal_eos"),
    ),
]
GLOSSARY = [
    "ELEME grid cells",
    "CONNE connections",
    "GENER sources and sinks",
    "INCON initial conditions",
    "ROCKS rock types",
]


def reported(rule) -> dict[str, str]:
    """The checks a rule function reports, as {code: severity}: each Finding("T0xx",
    Severity.X, ...) in the function, or in a function of the same module that it calls."""
    tree = ast.parse(inspect.getsource(inspect.getmodule(rule)))
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    found: dict[str, str] = {}
    todo, seen = [rule.__name__], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for node in ast.walk(functions[name]):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id == "Finding":
                    found[node.args[0].value] = node.args[1].attr
                elif node.func.id in functions:
                    todo.append(node.func.id)
    return dict(sorted(found.items()))


def rule_functions() -> dict[str, object]:
    """Every rule function, default and opt-in, by name."""
    rules = [*RULES, *(rule for rules in PROFILES.values() for rule in rules)]
    return {rule.__name__: rule for rule in rules}


def groups() -> list[tuple[str, str, dict[str, tuple[str, bool]]]]:
    """(title, description, {code: (severity, opt_in)}) for each group in GROUPS."""
    rules = rule_functions()
    opt_in = {rule.__name__ for rules in PROFILES.values() for rule in rules}
    out = []
    for title, description, names in GROUPS:
        checks = {
            code: (severity, name in opt_in)
            for name in names
            for code, severity in reported(rules[name]).items()
        }
        out.append((title, description, dict(sorted(checks.items()))))
    return out


# --- drawing helpers ---------------------------------------------------------------------------


def num(x: float) -> str:
    s = f"{x:.1f}"
    return s[:-2] if s.endswith(".0") else s


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# Helvetica's advance widths, in thousandths of an em; any other character counts as 556.
WIDTHS = {
    **dict.fromkeys("'", 191),
    **dict.fromkeys("ijl", 222),
    **dict.fromkeys(" ftI,.;:/!·", 278),
    **dict.fromkeys("r()-", 333),
    **dict.fromkeys("*", 389),
    **dict.fromkeys("°", 400),
    **dict.fromkeys("cksvxyzJ", 500),
    **dict.fromkeys("FTZ", 611),
    **dict.fromkeys("ABEKPSVXY", 667),
    **dict.fromkeys("wCDHNRU", 722),
    **dict.fromkeys("GOQ", 778),
    **dict.fromkeys("mM", 833),
    **dict.fromkeys("W", 944),
}


def sans_width(text: str, size: float) -> float:
    """The width of a line of sans text, with room for a wider font (SLACK)."""
    return SLACK * size * sum(WIDTHS.get(c, 556) for c in text) / 1000


def wrap(words: list[str], size: float, width: float, joint: str = " ") -> list[str]:
    """Fill lines of at most `width` px with the words, in order, joined by `joint`. Text that
    takes two lines is split where the longer line is shortest, so no word is left alone."""
    lines: list[str] = []
    for word in words:
        if lines and sans_width(lines[-1] + joint + word, size) <= width:
            lines[-1] += joint + word
        else:
            lines.append(word)
    if len(lines) == 2:
        splits = [
            [joint.join(words[:i]), joint.join(words[i:])] for i in range(1, len(words))
        ]
        lines = min(splits, key=lambda pair: max(sans_width(s, size) for s in pair))
    assert all(sans_width(line, size) <= width for line in lines), lines
    return lines


def document(width: int, height: int, title: str, desc: str, body: list[str], t) -> str:
    return "\n".join(
        [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{esc(title)}</title>',
            f'<desc id="desc">{esc(desc)}</desc>',
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="12" '
            f'fill="{t["surface"]}" stroke="{t["border"]}"/>',
            *body,
            "</svg>",
            "",
        ]
    )


def text(x: float, y: float, s: str, **style: str) -> str:
    attrs = "".join(f' {k.replace("_", "-")}="{v}"' for k, v in style.items())
    return f'<text x="{num(x)}" y="{num(y)}"{attrs}>{esc(s)}</text>'


def icon(kind: str, cx: float, cy: float, t) -> str:
    """A status icon: an error is a red disc with a cross, a warning an amber triangle with an
    exclamation mark, a note (INFO) a gray ring with an i, and good a green disc with a tick."""
    x, y = num(cx), num(cy)
    if kind == "ERROR":
        return (
            f'<circle cx="{x}" cy="{y}" r="6.5" fill="{t["error"]}"/>'
            f'<path d="M{num(cx - 2.4)} {num(cy - 2.4)}l4.8 4.8m0-4.8l-4.8 4.8" '
            f'stroke="{ON_STATUS}" stroke-width="1.6" stroke-linecap="round"/>'
        )
    if kind == "WARNING":
        return (
            f'<path d="M{x} {num(cy - 6.6)}L{num(cx + 7.2)} {num(cy + 5.9)}H{num(cx - 7.2)}Z" '
            f'fill="{t["warning"]}" stroke="{t["warning"]}" stroke-width="1.4" '
            f'stroke-linejoin="round"/>'
            f'<path d="M{x} {num(cy - 2.4)}v3.6" stroke="{ON_WARNING}" stroke-width="1.6" '
            f'stroke-linecap="round"/>'
            f'<circle cx="{x}" cy="{num(cy + 3.7)}" r="0.95" fill="{ON_WARNING}"/>'
        )
    if kind == "INFO":
        return (
            f'<circle cx="{x}" cy="{y}" r="5.9" fill="none" stroke="{t["ink2"]}" '
            f'stroke-width="1.3"/>'
            f'<path d="M{x} {num(cy - 0.4)}v3.4" stroke="{t["ink2"]}" stroke-width="1.5" '
            f'stroke-linecap="round"/>'
            f'<circle cx="{x}" cy="{num(cy - 2.9)}" r="0.95" fill="{t["ink2"]}"/>'
        )
    assert kind == "GOOD", kind
    return (
        f'<circle cx="{x}" cy="{y}" r="6.5" fill="{t["good"]}"/>'
        f'<path d="M{num(cx - 3)} {num(cy + 0.2)}l2 2.1 4-4.4" fill="none" '
        f'stroke="{ON_STATUS}" stroke-width="1.6" stroke-linecap="round" '
        f'stroke-linejoin="round"/>'
    )


CHIP_TEXT = 13  # px, monospace: every character is 0.6 em wide


def chip_width(label: str) -> float:
    return 23 + 0.6 * CHIP_TEXT * len(label) + 8


def chip(x: float, y: float, code: str, severity: str, opt_in: bool, t) -> str:
    label = code + ("*" if opt_in else "")
    cy = y + 13
    return (
        f'<rect x="{num(x + 0.5)}" y="{num(y + 0.5)}" width="{num(chip_width(label) - 1)}" '
        f'height="25" rx="6" fill="none" stroke="{t["border"]}"/>'
        + icon(severity, x + 12, cy, t)
        + text(x + 23, cy + 4.5, label)
    )


# --- what it checks ----------------------------------------------------------------------------

SEVERITY_LABELS = {
    "ERROR": "error, exit status 1",
    "WARNING": "warning",
    "INFO": "note: a check could not run in full",
}


def checks_figure(theme: str, narrow: bool) -> str:
    t = THEMES[theme]
    data = groups()
    total = sum(len(checks) for _, _, checks in data)
    counts = Counter(sev for _, _, checks in data for sev, _ in checks.values())
    width, pad = (400, 18) if narrow else (880, 28)
    inner = width - 2 * pad
    sub_size, desc_size = (13, 13) if narrow else (14, 13.5)
    title = "What tough-preflight checks"
    subtitle = [
        f"{total} checks in {len(data)} groups, in the order the code runs them.",
        "They read the input files and never run TOUGH3.",
    ]
    if not narrow:
        subtitle = [" ".join(subtitle)]
    assert all(sans_width(line, sub_size) <= inner for line in subtitle), subtitle
    head = [
        text(
            pad,
            32 if narrow else 40,
            title,
            font_size="18" if narrow else "20",
            font_weight="650",
            fill=t["ink"],
        ),
    ]
    y = 54 if narrow else 63
    for line in subtitle:
        head.append(text(pad, y, line, font_size=str(sub_size), fill=t["ink2"]))
        y += 18
    y += 6 if narrow else 4
    rules, names, descriptions, chips = [], [], [], []
    for group_title, description, checks in data:
        labels = [code + ("*" if opt else "") for code, (_, opt) in checks.items()]
        row = sum(chip_width(label) for label in labels) + 6 * (len(labels) - 1)
        if narrow:  # name, description, then the checks below them
            lines = wrap(description.split(), desc_size, inner)
            x, top = pad, y + 44 + 18 * (len(lines) - 1) + 12
            bottom = top + 26 + 14
            assert row <= inner, group_title
        else:  # name and description on the left, the checks on the right
            lines = [description]
            x, top = width - pad - row, y + 19
            bottom = y + 64
            assert pad + sans_width(description, desc_size) + 16 <= x, group_title
        rules.append(f'<path d="M{pad} {num(y)}H{width - pad}"/>')
        names.append(text(pad, y + (24 if narrow else 26), group_title))
        for i, line in enumerate(lines):
            descriptions.append(text(pad, y + (44 if narrow else 46) + 18 * i, line))
        for (code, (severity, opt_in)), label in zip(checks.items(), labels):
            chips.append(chip(x, top, code, severity, opt_in, t))
            x += chip_width(label) + 6
        y = bottom
    rules.append(f'<path d="M{pad} {num(y)}H{width - pad}"/>')
    # The legend: each severity with its count, the opt-in note, and what the block names mean.
    items = [
        (sev, f"{SEVERITY_LABELS[sev]} ({counts[sev]})") for sev in SEVERITY_LABELS
    ]
    opt_codes = [code for _, _, c in data for code, (_, opt) in c.items() if opt]
    opt_note = f"* {', '.join(opt_codes)} runs only with --profile geothermal"
    legend = []
    y += 28
    x = pad
    for severity, label in items:
        legend.append(icon(severity, x + 7, y - 4.5, t) + text(x + 19, y, label))
        if narrow:
            y += 22
        else:
            x += 19 + sans_width(label, 13) + 24
    if not narrow:
        assert x - 24 <= width - pad
        y += 22
    legend.append(text(pad, y, opt_note))
    y += 24
    glossary = []
    for line in wrap(GLOSSARY, 12.5, inner, joint=" · "):
        glossary.append(text(pad, y, line))
        y += 18
    height = round(y + (6 if narrow else 4))
    desc = (
        f"{total} checks in {len(data)} groups. "
        + " ".join(
            f"{group_title}: {', '.join(checks)}." for group_title, _, checks in data
        )
        + f" {counts['ERROR']} are errors, {counts['WARNING']} warnings and "
        f"{counts['INFO']} notes; only an error makes the command exit 1. "
        + opt_note[2:]
        + "."
    )
    body = [
        f'<g font-family="{SANS}">',
        *head,
        "</g>",
        f'<g stroke="{t["border"]}">',
        *rules,
        "</g>",
        f'<g font-family="{SANS}" font-size="15" font-weight="650" fill="{t["ink"]}">',
        *names,
        "</g>",
        f'<g font-family="{SANS}" font-size="{13 if narrow else 13.5}" fill="{t["ink2"]}">',
        *descriptions,
        "</g>",
        f'<g font-family="{MONO}" font-size="{CHIP_TEXT}" font-weight="600" fill="{t["ink"]}">',
        *chips,
        "</g>",
        f'<g font-family="{SANS}" font-size="13" fill="{t["ink"]}">',
        *legend,
        "</g>",
        f'<g font-family="{SANS}" font-size="12.5" fill="{t["ink2"]}">',
        *glossary,
        "</g>",
    ]
    return document(width, height, title, desc, body, t)


# --- the two-cell example ----------------------------------------------------------------------


def example(name: str):
    """The grid order, the INCON entries as (element, temperature, line) and the findings of
    examples/<name>/INFILE, read with --eos EOS3 as in the README."""
    path = ROOT / "examples" / name / "INFILE"
    deck = load_deck(path, eos="EOS3")
    records = path.read_text(encoding="utf-8").splitlines()
    # INCON.2, format 4E20.14: EOS3's third primary variable, temperature in deg C, is in
    # columns 41-60 of the record after each element's INCON.1 record, which is on line ic.line.
    entries = [
        (ic.element, float(records[ic.line][40:60]), ic.line)
        for ic in deck.initial_conditions
    ]
    return [e.name for e in deck.elements], entries, validate(deck).findings


def assignment_figure(theme: str, narrow: bool) -> str:
    t = THEMES[theme]
    grid, swapped, swapped_findings = example("swapped")
    grid_ordered, ordered, ordered_findings = example("ordered")
    [finding] = swapped_findings
    assert grid == grid_ordered and not ordered_findings
    assert finding.code == "T037" and finding.location is not None
    title = (
        "Grid order without START" if narrow else "Two valid entries in the wrong order"
    )
    desc = (
        f"The grid lists {grid[0]}, then {grid[1]}. Without START, INCON must follow grid "
        f"order. examples/swapped/INFILE lists {swapped[0][0]} at {swapped[0][1]:g} °C first, "
        f"so tough-preflight reports {finding.code} at {finding.location}. "
        "examples/ordered/INFILE lists the same two entries in grid order and has no findings."
    )

    def deg(value: float) -> str:
        return f"{value:g} °C"

    # Only the swapped entries, the point of the figure, are tinted. Red and green cannot be told
    # apart by readers with deuteranopia, so the corrected entries stay neutral, and each column
    # is marked by its icon's shape and its label as well as by color.
    if narrow:
        width, height = 380, 226
        body = [
            f'<g fill="{t["error"]}" fill-opacity="{t["wash"]}">'
            '<rect x="139" y="70" width="112" height="93"/></g>',
            f'<g stroke="{t["border"]}"><path d="M18 70H362M18 118H362M18 163H362"/></g>',
            f'<g font-family="{SANS}" fill="{t["ink"]}">',
            text(18, 31, title, font_size="17", font_weight="650"),
            text(
                18,
                190,
                f"{finding.code} flags the first mismatch at {finding.location}.",
                font_size="14",
            ),
            text(
                18,
                210,
                "Move each name with its values.",
                font_size="13",
                fill=t["ink2"],
            ),
            "</g>",
            f'<g font-family="{SANS}" font-size="13" font-weight="600" fill="{t["ink2"]}">',
            text(18, 60, "Grid cell"),
            icon("ERROR", 151, 55.5, t) + text(162, 60, "Swapped"),
            icon("GOOD", 269, 55.5, t) + text(280, 60, "Corrected"),
            "</g>",
            f'<g font-family="{MONO}" font-size="17" font-weight="600" fill="{t["ink"]}">',
            *(text(18, 106 + 45 * i, cell) for i, cell in enumerate(grid)),
            "</g>",
            f'<g font-family="{MONO}" font-size="12.5" fill="{t["ink2"]}">',
            *(text(145, 88 + 45 * i, e[0]) for i, e in enumerate(swapped)),
            *(text(263, 88 + 45 * i, e[0]) for i, e in enumerate(ordered)),
            "</g>",
            f'<g font-family="{SANS}" font-size="19" font-weight="650" fill="{t["ink"]}">',
            *(text(145, 106 + 45 * i, deg(e[1])) for i, e in enumerate(swapped)),
            *(text(263, 106 + 45 * i, deg(e[1])) for i, e in enumerate(ordered)),
            "</g>",
        ]
        return document(width, height, title, desc, body, t)

    width, height = 880, 298
    columns = [(310, 262, swapped, "ERROR"), (596, 256, ordered, "GOOD")]
    # The positions and the line numbers go in `notes`, in the secondary ink.
    boxes, names, values, notes = [], [], [], []
    for i, cell in enumerate(grid):
        top = 112 + 60 * i
        boxes.append(
            f'<rect x="120.5" y="{top + 0.5}" width="167" height="47" rx="8" fill="none" '
            f'stroke="{t["border"]}"/>'
        )
        names.append(text(138, top + 31, cell))
        notes.append(
            text(66, top + 30, str(i + 1), text_anchor="middle", font_size="16")
        )
        for x, w, entries, kind in columns:
            if kind == "ERROR":
                boxes.append(
                    f'<rect x="{x + 0.75}" y="{top + 0.75}" width="{w - 1.5}" height="46.5" '
                    f'rx="8" fill="{t["error"]}" fill-opacity="{t["wash"]}" '
                    f'stroke="{t["error"]}" stroke-width="1.5"/>'
                )
            else:
                boxes.append(
                    f'<rect x="{x + 0.5}" y="{top + 0.5}" width="{w - 1}" height="47" rx="8" '
                    f'fill="none" stroke="{t["border"]}"/>'
                )
            element, value, line = entries[i]
            names.append(text(x + 18, top + 31, element))
            values.append(text(x + 136, top + 31, deg(value)))
            notes.append(text(x + w - 16, top + 30, f"line {line}", text_anchor="end"))
    subtitle = (
        "Without START, INCON must list the cells in grid order. "
        "Both decks hold the same two entries."
    )
    report = (
        f"tough-preflight reports {finding.code} at {finding.location}: "
        "the first entry that is out of grid order."
    )
    fix = (
        "Moving each whole entry, the name with its values, gives the corrected deck, "
        "which has no findings."
    )
    headers = [
        (317, "ERROR", "Swapped: examples/swapped"),
        (603, "GOOD", "Corrected: examples/ordered"),
    ]
    assert (
        sans_width(subtitle, 13.5) <= width - 56 and sans_width(fix, 13.5) <= width - 56
    )
    assert sans_width(report, 14) <= width - 56
    # A header in semibold text, here taken as 8 % wider, must end within its column.
    assert all(
        x + 13 + 1.08 * sans_width(s, 13) <= x - 7 + w
        for (x, _, s), (_, w, _, _) in zip(headers, columns)
    )
    body = [
        f'<g font-family="{SANS}" fill="{t["ink"]}">',
        text(28, 38, title, font_size="18", font_weight="650"),
        text(28, 61, subtitle, font_size="13.5", fill=t["ink2"]),
        text(28, 256, report, font_size="14"),
        text(28, 278, fix, font_size="13.5", fill=t["ink2"]),
        "</g>",
        f'<g font-family="{SANS}" font-size="13" font-weight="600" fill="{t["ink2"]}">',
        text(28, 98, "Position"),
        text(120, 98, "Grid (ELEME)"),
        *(icon(kind, x, 93.5, t) + text(x + 13, 98, s) for x, kind, s in headers),
        "</g>",
        *boxes,
        f'<g font-family="{SANS}" font-size="12.5" fill="{t["ink2"]}">',
        *notes,
        "</g>",
        f'<g font-family="{MONO}" font-size="19" font-weight="600" fill="{t["ink"]}">',
        *names,
        "</g>",
        f'<g font-family="{SANS}" font-size="19" font-weight="650" fill="{t["ink"]}">',
        *values,
        "</g>",
    ]
    return document(width, height, title, desc, body, t)


# --- all figures -------------------------------------------------------------------------------


def render_all() -> dict[str, str]:
    """{file name in docs/: SVG text} for every figure."""
    out = {}
    for stem, draw in (("checks", checks_figure), ("assignment", assignment_figure)):
        for narrow in (False, True):
            for theme in ("light", "dark"):
                name = (
                    stem
                    + ("-small" if narrow else "")
                    + ("-dark" if theme == "dark" else "")
                )
                out[f"{name}.svg"] = draw(theme, narrow)
    return out


def main() -> None:
    for name, svg in render_all().items():
        (DOCS / name).write_text(svg, encoding="utf-8")
        print(f"docs/{name}")


if __name__ == "__main__":
    main()
