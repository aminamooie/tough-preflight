"""Read a deck, and a MESH file if one is given, into a Deck.

toughio 1.15 parses the blocks. Around it, all in memory, so the user's file is never changed:

- The first record is the title (TOUGH2 guide, p. 19). toughio reads a first line that begins
  with a block keyword as that block, so it is given a blank first line instead.
- A record shorter than 80 characters is padded with blanks. Input has "up to 80 characters per
  record" and "is in fixed format" (p. 19), so a field past the end of a record is blank, as
  Fortran reads it. toughio cannot read some short records, such as a PARAM.1 record that ends
  before its MOP columns.
- Reading stops at the first ENDCY or ENDFI that starts a block: "Data records beyond ENDCY
  (or ENDFI) will be ignored" (p. 19).
- CONNE, GENER and INCON may end on a +++ record, followed by cross-referencing or restart
  information, instead of the "ordinary" blank record, and "TOUGH2 will accept this type of
  input" (p. 176). toughio reads nothing after such a record in CONNE or GENER, so it is given a
  blank record in place of the one that ends either block, and reads on (_plus_closings). ROCKS
  and ELEME end on a blank record (pp. 162 and 172), so a record in them that starts with +++,
  such as a rock type or an element named +++01, is data.
- A negative NAD in ROCKS is given to toughio as a blank one (p. 160; _nad_defaults).
- toughio reads INDOM without adding its values to ROCKS, so INDOM may come before ROCKS
  (p. 19; _read_toughio).
- When --eos gives the number of primary variables, toughio reads that many in PARAM.4 and
  INDOM.2, and parses only the fields that hold them, as Fortran reads only as many fields as
  it has values for (pp. 167-168; _read_toughio).

A keyword counts only where a block can start. Where each block ends is left to toughio's block
readers: the records that toughio's block loop reads between blocks are noted (_read_toughio),
and only those can start a block, so a rock named CONNE or ENDCY is data.

Element names are taken from the columns of the ELEME, CONNE and GENER records that toughio
parses, blanks and all, and compared by EL and NE, as the format (A3, I2) reads them (pp. 171-173;
names.name_key). toughio strips a name and aligns it right, which would make 'A111 ', EL A11 and
NE 1, into ' A111'. INCON is read here instead of by toughio, with its NSEQ and NADD fields and
the number of records that each element's primary variables take (pp. 168-169). So is the rock
type in each ELEME record, which toughio can read as a number where the guide reads a name
(p. 172; _material).

When toughio cannot parse a line, the file is not read, and LoadError says that the line may be
input that TOUGH accepts but toughio does not read (README, known limit 5).
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path

import toughio
import toughio._io.input.tough._read as _toughio_read  # private: see _read_toughio
from toughio._common import block_to_format  # private: see _NAME_FORMATS
from toughio._helpers import FileIterator as _FileIterator  # private: see _read_toughio

from .blockscan import KNOWN_BLOCKS, TERMINATORS, keyword_at
from .model import Connection, Deck, Element, Generator, InitialCondition, SequenceIssue
from .names import expand, step
from .schema import SCHEMA

try:
    from toughio._exceptions import ReadError as _ToughioReadError
except (
    ImportError
):  # pragma: no cover — guards against toughio moving this private module
    _ToughioReadError = None  # type: ignore[assignment,misc]

_READ_ERRORS = (OSError, ValueError) + (
    (_ToughioReadError,) if _ToughioReadError else ()
)

RECORD_LENGTH = 80
# The widths of NSEQ and NADD in INCON.1, by name length, as toughio 1.15.1 reads them. For
# five-character names this is the guide's format (A3, I2, 2I5, E15.9), p. 168.
_INCON_SEQUENCE_FIELDS = {5: (5, 5), 6: (5, 4), 7: (4, 4), 8: (4, 3), 9: (3, 3)}
# MA1 and MA2 in ELEME.1, format (A3, I2, 2I5, A3, A2, 6E10.4), are columns 16-20 (TOUGH2 guide,
# p. 171). toughio 1.15.1 reads them there for every name length (block_to_format["ELEME"]).
_MATERIAL_COLUMNS = slice(15, 20)
# The formats that toughio 1.15.1 parses ELEME, CONNE and GENER.1 records with, by name length
# (block_to_format; GENER's 0 is the format of its tables). The records parsed with them are
# noted, so that their element names can be read from their own columns (_read_toughio).
_NAME_FORMATS = {
    fmt: (block, length)
    for block in ("ELEME", "CONNE", "GENER")
    for length, fmt in block_to_format[block].items()
    if length
}
# A Fortran integer, and a Fortran real in an E20.14 field, once their blanks are dropped. A
# real is 1.5, 1.5E3, 1.5D3, or 1.5+3 (an exponent without its letter), each with an optional
# sign.
_FORTRAN_INT = re.compile(r"[+-]?[0-9]+")
_FORTRAN_REAL = re.compile(
    r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)([EeDdQq][+-]?[0-9]+|[+-][0-9]+)?"
)
# Added to toughio's "failed to parse line N." (README, known limit 5).
_PARSE_FAILURE_NOTE = (
    "The line may be malformed, or it may be input that TOUGH accepts but "
    "toughio does not read (README, known limit 5)."
)


class LoadError(Exception):
    """A deck or MESH file could not be read. The message names the file and the reason."""


def _fortran_int(field: str) -> int | None:
    """An integer field as Fortran reads it: blanks are skipped, and a blank field is zero."""
    digits = field.replace(" ", "")
    if not digits:
        return 0
    return int(digits) if _FORTRAN_INT.fullmatch(digits) else None


def _variables_record(record: str, fields: int) -> bool:
    """Whether the first `fields` fields of a record read as E20.14 reals, as INCON.2 is read
    (TOUGH2 guide, p. 168). Fortran reads only as many fields as it has values for, so the rest
    of the record is not looked at. A blank field reads as zero, so a blank record reads too.
    """
    for start in range(0, 20 * fields, 20):
        field = record[start : start + 20].replace(" ", "")
        if (
            field
            and not _FORTRAN_REAL.fullmatch(field)
            and field.lstrip("+-").upper() not in ("INF", "INFINITY", "NAN")
        ):
            return False
    return True


def _material(field: str) -> str | int | None:
    """An ELEME record's MA1 and MA2, columns 16-20, as the TOUGH2 guide reads them (p. 172).

    "If the first three characters are blanks and the last two characters are numbers then they
    indicate the sequence number of the domain as entered in ROCKS"; any other field is a name,
    such as '9    ' or '  123'. The MESH file that TOUGH2 writes gives domain 1 as '    1'
    (p. 81, Figure 12), so a blank may stand before the digit; one after it, as in '   1 ', is
    read the same way, a choice of this tool's. A name is returned without its leading and
    trailing blanks, as toughio keeps the names in ROCKS. A blank field is None: TOUGH3 stops
    on it (EOS addenda, p. 89; T032).
    """
    if not field.strip():
        return None
    digits = field[3:].replace(" ", "")
    if field[:3] == "   " and digits.isascii() and digits.isdigit():
        return int(digits)
    return field.strip()


def _nad_defaults(records: list[str], start: int | None) -> list[str]:
    """The records, with each negative NAD in the ROCKS block that starts at index `start` made
    blank.

    ROCKS.1 is format (A5, I5, 7E10.4), and of NAD the guide says "if zero or negative, defaults
    will take effect"; ROCKS.1.1 follows only for NAD >= 1, and ROCKS.1.2 and ROCKS.1.3 only for
    NAD >= 2; "A blank record closes the ROCKS data block" (TOUGH2 guide, pp. 160-162). toughio
    1.15.1 reads ROCKS.1.1 for any NAD other than zero, so it is given a negative NAD as a blank
    one, which reads as zero. The block is walked as toughio walks it, to the first blank
    record; a record that starts with +++, such as one for a rock type named +++01, is data.
    """
    out = list(records)
    i = len(out) if start is None else start
    while i < len(out) and out[i].strip():
        nad = _fortran_int(out[i][5:10])
        if nad is None:
            break  # toughio cannot read this NAD either, and says so
        if nad < 0:
            out[i] = out[i][:5] + " " * 5 + out[i][10:]
        i += 1 + (nad >= 1) + 2 * (nad >= 2)
    return out


def _name_length(record: str) -> int:
    """toughio's rule for how long a name is (toughio 1.15.1, get_label_length): five
    characters, or up to nine while the characters after the fifth are digits."""
    length = 5
    while length < 9 and record[length].isdigit():
        length += 1
    return length


@dataclass
class _Reading:
    parsed: dict | None
    # (line number, record) for each record that toughio's block loop reads between blocks
    between: list[tuple[int, str]]
    # (block, name length, record, toughio's fields) for each ELEME, CONNE and GENER.1 record
    # that toughio parses, in order (_NAME_FORMATS)
    named: list[tuple[str, int, str, list]]
    error: Exception | None


def _read_toughio(
    records: list[str], n_variables: int | None, cut: bool, closings: set[int]
) -> _Reading:
    """Parse with toughio, noting which records its block loop reads between blocks, and which
    records it parses as ELEME, CONNE and GENER.1 records.

    toughio's block loop (toughio 1.15.1, _io/input/tough/_read.py, read_buffer) iterates over a
    FileIterator and starts a block where a record begins with that block's keyword; the block's
    reader then takes the block's records through FileIterator.next(). The subclass below notes
    each record that the loop gets by iterating, outside next(). The block readers parse each
    record with read_record; a record that it parses with one of _NAME_FORMATS is noted, with
    the fields it returns, so that the record's element names can be read from its columns.

    The loop also adds each INDOM entry to the ROCKS entry of the same name, and fails if ROCKS
    has not been read yet. But "The data blocks between the first and last one can be provided
    in arbitrary order, except that block ELEME, if present, must precede block CONNE" (TOUGH2
    guide, p. 19), and no check uses INDOM's values. So toughio's INDOM reader still reads, and
    parses, INDOM's records, but returns no values to add.

    With cut, n_variables is the number of primary variables that --eos gives, and PARAM.4 and
    INDOM.2, format 4E20.14 and 4E20.13 (pp. 167-168), are read as Fortran reads them: as many
    records as that many values take, four to a record, parsing only the fields that hold a
    value. Otherwise toughio's own reader parses all four fields of each record.

    The records at the indexes in closings, the +++ records that end CONNE or GENER, are given
    to toughio as blank ones (_plus_closings).

    The replacements last for this one call, so this function is not safe to run in two
    threads at once.
    """
    between: list[tuple[int, str]] = []
    named: list[tuple[str, int, str, list]] = []
    read_indom = _toughio_read._read_indom
    read_record = _toughio_read.read_record
    read_primary_variables = _toughio_read.read_primary_variables

    class Recorder(_FileIterator):
        inside = 0

        def next(self, *args, **kwargs):
            self.inside += 1
            try:
                return super().next(*args, **kwargs)
            finally:
                self.inside -= 1

        def __next__(self):
            line = super().__next__()
            if not self.inside:
                between.append((self.count, line.rstrip("\n")))
            return line

    def read_indom_without_values(f, n_variables, eos=None):
        return {"rocks": {}}, read_indom(f, n_variables, eos)[1]

    def read_record_noting_names(line, fmt):
        data = read_record(line, fmt)
        if fmt in _NAME_FORMATS:
            named.append((*_NAME_FORMATS[fmt], line.rstrip("\n"), data))
        return data

    def read_used_fields(f, fmt, n_variables):
        if not cut:
            return read_primary_variables(f, fmt, n_variables)
        data: list = []
        for start in range(0, n_variables, 4):
            line = f.next()
            data += read_record(line[: 20 * min(4, n_variables - start)], fmt)
        return data

    replacements = {
        "FileIterator": Recorder,
        "_read_indom": read_indom_without_values,
        "read_record": read_record_noting_names,
        "read_primary_variables": read_used_fields,
    }
    originals = {name: getattr(_toughio_read, name) for name in replacements}
    # INCON is read by _read_incon.
    blocks = sorted(KNOWN_BLOCKS - {"INCON"}) + ["ENDCY"]
    text = "".join(
        ("" if i in closings else record) + "\n" for i, record in enumerate(records)
    )
    for name, replacement in replacements.items():
        setattr(_toughio_read, name, replacement)
    try:
        parsed = dict(
            toughio.read_input(
                io.StringIO(text),
                file_format="tough",
                blocks=blocks,
                n_variables=n_variables,
            )
        )
        error = None
    except _READ_ERRORS as e:
        parsed, error = None, e
    finally:
        for name, original in originals.items():
            setattr(_toughio_read, name, original)
    return _Reading(parsed, between, named, error)


@dataclass
class _Structure:
    starts: dict[str, int]  # block keyword -> line number of the record that starts it
    terminator: (
        int | None
    )  # line number of the first ENDCY or ENDFI that starts a block
    multi: tuple[int, int] | None  # NK and NKIN from MULTI.1


def _structure(reading: _Reading, records: list[str], first: int) -> _Structure:
    starts: dict[str, int] = {}
    terminator = None
    for line_number, record in reading.between:
        if line_number < first:
            continue  # the title
        keyword = keyword_at(record)
        if keyword in TERMINATORS:
            terminator = line_number
            break
        if keyword is not None and keyword not in starts:
            starts[keyword] = line_number  # toughio reads a keyword's first block only
    multi = None
    if starts.get("MULTI", len(records)) < len(records):
        # "The keyword MULTI is followed by a single data record", format (5I5): NK, NEQ, NPH,
        # NB, NKIN (TOUGH2 guide, p. 162).
        record = records[starts["MULTI"]]
        nk, nkin = _fortran_int(record[0:5]), _fortran_int(record[20:25])
        if nk is not None and nkin is not None:
            multi = (nk, nkin)
    return _Structure(starts, terminator, multi)


def _plus_closings(
    records: list[str], reading: _Reading, starts: dict[str, int]
) -> set[int]:
    """The indexes of the +++ records that end CONNE and GENER in this reading (TOUGH2 guide,
    p. 176).

    toughio's CONNE and GENER readers stop at the first blank or +++ record that stands where a
    CONNE.1 or a GENER.1 record could; after a +++ record, toughio reads the rest of the file as
    comments, without parsing it, so its block loop reads no more records, and the reading does
    not fail. After a blank record, the loop reads the next record. So in a reading that did not
    fail, a +++ record after the keyword ends the block if no record between the two was read
    by the loop. A reading that failed stopped at no +++ record before the line it failed on,
    and gives none. (toughio fails on a +++ record where a GENER.1.1, 1.2 or 1.3 record
    belongs, which is not a number.) Any other +++ record is given to toughio as it is: in
    ROCKS and ELEME, which end on a blank record (pp. 162 and 172), it is data, and INCON is
    read by _read_incon.
    """
    if reading.error is not None:
        return set()
    lines = sorted(line for line, _ in reading.between)
    out: set[int] = set()
    for keyword in ("CONNE", "GENER"):
        # The keyword's line number is the index of the record after it.
        start = starts.get(keyword)
        if start is None:
            continue
        stop = next((line - 1 for line in lines if line > start), len(records))
        for i in range(start, stop):
            if records[i].startswith("+++"):
                out.add(i)
                break
    return out


@dataclass
class _File:
    first_line: str
    records: list[str]
    parsed: dict
    structure: _Structure
    named: list[tuple[str, int, str, list]]  # as in _Reading


def _load(path: str | Path, what: str, titled: bool, eos: str | None = None) -> _File:
    """Read one file, deck or MESH. Raises LoadError naming the file, as the caller gave it,
    and the reason."""

    def fail(reason: str) -> LoadError:
        return LoadError(f"could not load {what} '{path}': {reason}")

    def reason(e: Exception) -> str:
        # Some of toughio's errors carry no message; the error's type is then the reason.
        return str(e).strip() or f"{type(e).__name__}, with no message"

    try:
        text = Path(path).read_text()
    except _READ_ERRORS as e:
        raise fail(reason(e)) from e
    if not text.strip():
        raise fail("the file has only blank lines" if text else "the file is empty")
    lines = text.split("\n")  # line ends only, as toughio and Fortran count records
    if lines[-1] == "":
        lines.pop()
    first = 2 if titled else 1
    if not any(keyword_at(line) for line in lines[first - 1 :]):
        raise fail(
            "no line after the title starts with a block keyword such as ROCKS, ELEME "
            "or ENDCY"
            if titled
            else "no line starts with a block keyword such as ROCKS, ELEME or ENDCY"
        )
    records = [line.ljust(RECORD_LENGTH) for line in lines]
    if titled:
        records[0] = " " * RECORD_LENGTH
    multi = None
    n_variables, cut = _toughio_variables(eos, None, None)
    closings: set[int] = set()
    reading = _read_toughio(records, n_variables, cut, closings)
    structure = _structure(reading, records, first)
    # Read again while a reading shows that toughio should be given something else: no records
    # after the terminator; each negative NAD blank (p. 160); the number of primary variables
    # in PARAM.4 and INDOM, once MULTI shows NK and NKIN (pp. 162 and 167-168); and a blank record
    # in place of the +++ record that ends CONNE, and of the one that ends GENER (p. 176). A
    # reading that stops early shows less than the next one, so each of these five changes can
    # come on a later pass, but each comes once (MULTI, once read, is kept): a sixth pass finds
    # nothing left to change.
    for _ in range(6):
        multi = structure.multi or multi
        nk, nkin = multi or (None, None)
        wanted = _toughio_variables(eos, nk, nkin)
        end = structure.terminator or len(records)
        corrected = _nad_defaults(records[:end], structure.starts.get("ROCKS"))
        more = closings | _plus_closings(records, reading, structure.starts)
        if corrected == records and wanted == (n_variables, cut) and more == closings:
            break
        records, (n_variables, cut), closings = corrected, wanted, more
        reading = _read_toughio(records, n_variables, cut, closings)
        structure = _structure(reading, records, first)
    if reading.error is not None:
        why = reason(reading.error)
        nk, nkin = multi or (None, None)
        nkin_note = (
            f"MULTI sets NKIN = {nkin}, so PARAM.4 and INDOM were read with "
            f"NKIN + 1 = {n_variables} primary variables"
            if nkin and nkin != nk and n_variables == nkin + 1
            else ""
        )
        if _ToughioReadError is not None and isinstance(
            reading.error, _ToughioReadError
        ):
            # toughio's message: "failed to parse line N."
            why = " ".join(
                part
                for part in (
                    f"toughio {why}",
                    nkin_note and f"{nkin_note}.",
                    _PARSE_FAILURE_NOTE,
                )
                if part
            )
        elif nkin_note:
            why += f" ({nkin_note})"
        raise fail(why) from reading.error
    return _File(lines[0], records, reading.parsed or {}, structure, reading.named)


def _read_incon(
    records: list[str],
    start: int,
    end: int,
    name_length: int | None,
    n_variables: int | None,
    from_module: bool,
) -> tuple[list[InitialCondition], list[SequenceIssue]]:
    """INCON's elements, from the record after the keyword to the record that ends the block.

    Each element has an INCON.1 record, then its primary variables in format 4E20.14, so four
    to a record (TOUGH2 guide, pp. 168-169). "A blank record closes the INCON data block", as
    does a record starting with +++ (pp. 169 and 176). The first record after INCON.1 is taken
    as INCON.2 even when it is blank, as a blank record reads as zeros. When the number of
    primary variables is known, as many records are taken as they need; when it is not, the
    records whose first field is a number, up to the next INCON.1 or blank record, so that an
    INCON.1 record whose name reads as a number, such as 12345, is taken for one of them (T036).

    Fortran reads as many fields as there are values, and no more, so only those fields must
    read as numbers, and the rest of each record is not looked at. When the EOS module gives the
    number of primary variables (from_module), those are the fields that hold them, the last
    record perhaps only partly used. Otherwise only the first field is checked, which every
    record of primary variables has: MULTI's NK + 1, or NKIN + 1, is then used only to count
    records, as a module can have another number of primary variables (EOS9 has one; EOS
    addenda, Table 10, p. 109).
    """
    needed = -(-n_variables // 4) if n_variables else None
    limit = needed or len(records)
    elements: list[InitialCondition] = []
    issues: list[SequenceIssue] = []
    i = start
    while i < end:
        record = records[i]
        if not record.strip() or record.startswith("+++") or keyword_at(record):
            break
        name_length = name_length or _name_length(record)
        source_line = i + 1
        name = record[:name_length]
        width_1, width_2 = _INCON_SEQUENCE_FIELDS.get(name_length, (5, 5))
        nseq = _fortran_int(record[name_length : name_length + width_1]) or 0
        nadd = (
            _fortran_int(
                record[name_length + width_1 : name_length + width_1 + width_2]
            )
            or 0
        )
        i += 1
        found, blank_last = 0, False
        while i < end and found < limit:
            record = records[i]
            blank = not record.strip()
            fields = (
                min(4, n_variables - 4 * found) if from_module and n_variables else 1
            )
            if (
                (blank and needed is None and found)
                or record.startswith("+++")
                or keyword_at(record)
                or not _variables_record(record, fields)
            ):
                break
            found, blank_last, i = found + 1, blank, i + 1
        if blank_last and (i >= end or keyword_at(records[i])):
            found, i = found - 1, i - 1  # that blank record closed the block
        names, problem = expand(name, nseq, nadd)
        elements.append(InitialCondition(name, found if needed else None, source_line))
        elements += [InitialCondition(other, line=source_line) for other in names[1:]]
        if problem:
            issues.append(SequenceIssue("INCON", name, nseq, problem))
    return elements, issues


def _elements(file: _File, issues: list[SequenceIssue]) -> list[Element]:
    """The elements of the file's ELEME records, each named as its record spells it.

    A name is the record's first columns, as many as toughio's name length (five, the guide's
    EL and NE, p. 171), blanks and all; names are compared by EL and NE (names.name_key). The
    rock type is columns 16-20, read by the guide's rule (_material). A name given in two
    records keeps its last record's fields, as toughio keeps it.
    """
    records: dict[str, tuple[str, list]] = {}
    for block, length, record, data in file.named:
        if block == "ELEME":
            records[record[:length]] = (record, data)
    out: list[Element] = []
    for name, (record, data) in records.items():
        rock = _material(record[_MATERIAL_COLUMNS])
        names, problem = expand(name, data[1], data[2])
        if problem:
            issues.append(SequenceIssue("ELEME", name, data[1] or 0, problem))
        out += [Element(other, rock) for other in names]
    return out


def _connections(file: _File, issues: list[SequenceIssue]) -> list[Connection]:
    """The connections of the file's CONNE records, each name as its record spells it.

    The two names are the record's first two names' worth of columns, at toughio's name length,
    blanks and all (see _elements). NSEQ more connections follow, the first element's code number
    stepping by NAD1 and the second's by NAD2 (TOUGH2 guide, pp. 172-173). Each name is stepped by
    itself, so where one cannot be, past 99, below 0, or for want of a code number, the other's
    names go on, and the names that could not be worked out are None. A record given twice keeps
    its last record's fields, as toughio keeps it.
    """
    records: dict[str, tuple[int, list]] = {}
    for block, length, record, data in file.named:
        if block == "CONNE":
            records[record[: 2 * length]] = (length, data)
    out: list[Connection] = []
    for key, (length, data) in records.items():
        nseq = data[1] or 0
        first, problem_1 = expand(key[:length], nseq, data[2])
        second, problem_2 = expand(key[length:], nseq, data[3])
        out += [Connection(a, b) for a, b in zip_longest(first, second)]
        if problem_1 or problem_2:
            issues.append(SequenceIssue("CONNE", key, nseq, problem_1 or problem_2))
    return out


def _generators(file: _File, issues: list[SequenceIssue]) -> list[Generator]:
    """The sinks and sources of the file's GENER.1 records, each element named as its record
    spells it (see _elements)."""
    out: list[Generator] = []
    for block, length, record, data in file.named:
        if block != "GENER":
            continue
        name, nseq = record[:length], data[2] or 0
        if data[7] == "DELV":
            nseq = 0  # NSEQ is "not applicable for TYPE = DELV" (TOUGH2 guide, p. 174)
        names, problem = expand(name, nseq, data[3])
        # Sink/source names step by NADS (p. 174). One that cannot step keeps its name: no
        # check uses these names.
        source = data[1] or ""
        out += [
            Generator(element, step(source, k * (data[4] or 0)) or source)
            for k, element in enumerate(names)
        ]
        if problem:
            issues.append(SequenceIssue("GENER", name, nseq, problem))
    return out


def _incon_variables(
    eos: str | None, nk: int | None, nkin: int | None
) -> tuple[int | None, bool]:
    """How many primary variables each INCON element has, and whether that is the EOS module's
    number (T043's count) rather than MULTI's NK + 1 or NKIN + 1 alone. None when neither says.
    """
    if eos and SCHEMA.is_known_eos(eos):
        count = SCHEMA.incon_variable_count(eos, nk, nkin)
        if count is not None:
            return count, True
    if nkin or nk:
        return (nkin or nk) + 1, False
    return None, False


def _toughio_variables(
    eos: str | None, nk: int | None, nkin: int | None
) -> tuple[int | None, bool]:
    """How many primary variables toughio is to read in PARAM.4 and INDOM.2, and whether only
    the fields that hold them are parsed (_read_toughio).

    When --eos gives the number (_incon_variables), that number, and only those fields. When it
    does not, toughio's own count, NK + 1 from MULTI, which toughio reads itself, or else as many
    records as read as numbers; but NKIN + 1 when MULTI sets NKIN, the "number of mass
    components in INCON data (default is NKIN = NK)" (TOUGH2 guide, p. 162), as the initial
    conditions then hold NKIN + 1 primary variables (p. 167).
    """
    count, from_module = _incon_variables(eos, nk or None, nkin or None)
    if from_module:
        return count, True
    return (nkin + 1 if nkin and nkin != nk else None), False


def _position_limit(deck: _File, mesh: _File | None) -> str | None:
    """Detect cases where a parsed list does not determine the simulator's grid order."""
    starts = deck.structure.starts
    if mesh and "ELEME" in starts:
        return "both inline ELEME and an external MESH were supplied"
    if "MESHM" in starts:
        return "a generated mesh may change element order"
    if "MOMOP" in starts:
        i = starts["MOMOP"]
        settings = deck.records[i].ljust(27) if i < len(deck.records) else ""
        if not settings or settings[1] not in " 05" or settings[26] not in " 0":
            return "MOMOP may change name width or generate element names"
    names = [
        record[:width]
        for block, width, record, _ in (mesh or deck).named
        if block == "ELEME"
    ]
    if len(names) != len(set(names)):
        return "an ELEME name occurs in multiple records"
    return None


def load_deck(
    path: str | Path, eos: str | None = None, mesh_path: str | Path | None = None
) -> Deck:
    """Read a deck, and a MESH file if one is given. Raises LoadError naming the file."""
    if mesh_path is not None and str(mesh_path) == "":
        raise LoadError("could not load MESH file '': no file name was given")
    deck = _load(path, "deck", titled=True, eos=eos)
    mesh = (
        _load(mesh_path, "MESH file", titled=False) if mesh_path is not None else None
    )
    files = [deck, mesh] if mesh else [deck]
    # INCON's names are as long as the deck's element names, or else the MESH file's; toughio
    # reads all of a file's names at one length (README, known limit 1).
    name_length = next(
        (length for f in files for block, length, _, _ in f.named if block == "ELEME"),
        None,
    )
    issues: list[SequenceIssue] = []
    elements = [e for f in files for e in _elements(f, issues)]
    connections = [c for f in files for c in _connections(f, issues)]
    generators = _generators(deck, issues)
    starts, terminator = deck.structure.starts, deck.structure.terminator
    nk, nkin = deck.structure.multi or (None, None)
    nk, nkin = nk or None, nkin or None
    count, from_module = _incon_variables(eos, nk, nkin)
    initial_conditions: list[InitialCondition] = []
    if "INCON" in starts:
        end = terminator - 1 if terminator else len(deck.records)
        initial_conditions, incon_issues = _read_incon(
            deck.records, starts["INCON"], end, name_length, count, from_module
        )
        issues += incon_issues
    return Deck(
        title_record=deck.first_line,
        block_order=sorted(starts, key=starts.__getitem__),
        has_terminator=terminator is not None,
        has_start="START" in starts,
        eos=eos.upper() if isinstance(eos, str) else None,
        multi_nk=nk,
        multi_nkin=nkin,
        rocks=list((deck.parsed.get("rocks") or {}).keys()),
        elements=elements,
        connections=connections,
        generators=generators,
        initial_conditions=initial_conditions,
        sequence_issues=issues,
        uses_external_mesh="ELEME" not in starts,
        incon_variables_known=count is not None,
        position_limit=_position_limit(deck, mesh) if "INCON" in starts else None,
    )
