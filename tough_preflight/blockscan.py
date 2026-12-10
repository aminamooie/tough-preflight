from __future__ import annotations

# The block keywords toughio 1.15 reads, other than TITLE. A block is "defined by five-character
# keywords typed in columns 1-5" (TOUGH2 guide, p. 19), of which "only the first 5 characters are
# read" (p. 78); toughio matches FOFT, COFT, GOFT, ROFT and FLAC by their four letters.
KNOWN_BLOCKS = {
    "ROCKS",
    "MULTI",
    "PARAM",
    "START",
    "ELEME",
    "CONNE",
    "GENER",
    "INCON",
    "RPCAP",
    "TIMES",
    "FOFT",
    "COFT",
    "GOFT",
    "ROFT",
    "MESHM",
    "INDOM",
    "MOMOP",
    "SELEC",
    "DIFFU",
    "SOLVR",
    "HYSTE",
    "TIMBC",
    "OUTPU",
    "OUTPT",
    "COORD",
    "NOVER",
    "INDEX",
    "DIMEN",
    "POISE",
    "REACT",
    "CHEMP",
    "NCGAS",
    "FLAC",
}
# "The last record usually is ENDCY; alternatively, ENDFI may be used" (p. 19).
TERMINATORS = {"ENDCY", "ENDFI"}
_KEYWORDS = tuple(sorted(KNOWN_BLOCKS | TERMINATORS))


def keyword_at(record: str) -> str | None:
    """The block keyword or terminator a record starts with, or None.

    Matched in capitals from column 1, as the guide prints the keywords and as toughio 1.15
    matches them, so "Multiphase flow" does not start the MULTI block.
    """
    if not record.startswith(_KEYWORDS):
        return None
    return next(keyword for keyword in _KEYWORDS if record.startswith(keyword))
