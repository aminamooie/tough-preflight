"""Element code names, and the records that stand for several (NSEQ).

TOUGH2 guide, p. 171: an element's code name is EL, NE in format (A3, I2): "The first three
characters are arbitrary, the last two characters must be numbers." An ELEME record with NSEQ > 0
stands for NSEQ more elements, whose code numbers step by NADD, and "the maximum permissible code
number NE + NSEQ*NADD is <= 99". CONNE (pp. 172-173), GENER (p. 174) and INCON (p. 168) records step
their element names the same way, by NAD1 and NAD2, NADD, and NADD.
"""

from __future__ import annotations

NAME_LENGTH = 5  # A3, I2


def code_number(name: str) -> int | None:
    """The code number NE of a five-character name, read as Fortran reads an I2 field.

    Fortran skips blanks in a numeric field and reads an all-blank one as zero, so "A11 1" and
    "A1101" both have code number 1. None if the name is not five characters long or its last
    two characters are not a number.
    """
    if len(name) != NAME_LENGTH:
        return None
    field = name[3:].replace(" ", "")
    if not field:
        return 0
    digits = field[1:] if field[0] in "+-" else field
    return int(field) if digits.isascii() and digits.isdigit() else None


def name_key(name: str) -> str | tuple[str, int]:
    """What two names share when they name the same element: EL and NE, or the name itself."""
    number = code_number(name)
    return name if number is None else (name[:3], number)


def step(name: str, increment: int) -> str | None:
    """The name whose code number is `increment` past this one's, written as I2 writes it.

    None if the name has no code number, or the new number is outside 0 to 99.
    """
    number = code_number(name)
    if number is None or not 0 <= number + increment <= 99:
        return None
    return f"{name[:3]}{number + increment:2d}"


def expand(
    name: str, nseq: int | None, nadd: int | None
) -> tuple[list[str], str | None]:
    """The names a record stands for: its own, then NSEQ more, each NADD past the one before.

    Returns the names and a problem: None; "no code number" when NSEQ > 0 but the name cannot
    be stepped (only five-character names can); or "past 99" or "below 0" when a code number
    would leave 0 to 99, where the names stop. A blank or negative NSEQ, like a blank NADD,
    counts as zero, as Fortran reads a blank field.
    """
    nseq = nseq or 0
    if nseq <= 0:
        return [name], None
    number = code_number(name)
    if number is None:
        return [name], "no code number"
    names = [name]
    for k in range(1, nseq + 1):
        nxt = step(name, k * (nadd or 0))
        if nxt is None:
            return names, "past 99" if number + k * (nadd or 0) > 99 else "below 0"
        names.append(nxt)
    return names, None
