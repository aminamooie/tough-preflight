from __future__ import annotations

from pathlib import Path

from .blockscan import scan_blocks


def repair_terminator(in_path: str | Path, out_path: str | Path) -> bool:
    text = Path(in_path).read_text()
    _, has_term = scan_blocks(text)
    if has_term:
        Path(out_path).write_text(text)
        return False
    fixed = text if text.endswith("\n") else text + "\n"
    Path(out_path).write_text(fixed + "ENDCY\n")
    return True
