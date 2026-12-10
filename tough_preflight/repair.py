from __future__ import annotations

import os
from pathlib import Path

from .adapter import load_deck


def repair_terminator(in_path: str | Path, out_path: str | Path) -> bool:
    """Write a copy of a deck to out_path, with an ENDCY record appended if it has none.

    Returns True if ENDCY was appended, and False if the deck already has an ENDCY or ENDFI
    record, when the copy is unchanged, byte for byte. Raises adapter.LoadError if the deck
    cannot be read, and ValueError if out_path is in_path, a link to it, or another name for
    it: the input file is never written to.
    """
    deck = load_deck(in_path)
    if Path(out_path).exists() and os.path.samefile(in_path, out_path):
        raise ValueError(
            f"'{out_path}' is the input file '{in_path}'; give another output path"
        )
    data = Path(in_path).read_bytes()
    if deck.has_terminator:
        Path(out_path).write_bytes(data)
        return False
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    if data and not data.endswith((b"\n", b"\r")):
        data += newline
    Path(out_path).write_bytes(data + b"ENDCY" + newline)
    return True
