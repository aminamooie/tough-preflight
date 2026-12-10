from __future__ import annotations

KNOWN_BLOCKS = {
    "ROCKS", "MULTI", "PARAM", "START", "ELEME", "CONNE", "GENER", "INCON",
    "RPCAP", "TIMES", "FOFT", "COFT", "GOFT", "ROFT", "MESHM", "INDOM", "MOMOP", "SELEC",
    "DIFFU", "SOLVR", "HYSTE", "TIMBC", "OUTPU", "OUTPT", "COORD", "NOVER", "INDEX",
    "DIMEN", "POISE", "REACT", "CHEMP", "NCGAS", "FLAC",
}
TERMINATORS = {"ENDCY", "ENDFI"}


def scan_blocks(text: str) -> tuple[list[str], bool]:
    blocks: list[str] = []
    has_term = False
    for line in text.splitlines():
        kw = line[:5].strip().upper()
        if kw in TERMINATORS:
            has_term = True
        elif kw in KNOWN_BLOCKS:
            blocks.append(kw)
    return blocks, has_term
