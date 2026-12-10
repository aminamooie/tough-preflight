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
- toughio is given a blank record for each record that starts with +++. CONNE, GENER and INCON
  may end on a +++ record, followed by cross-referencing or restart information, instead of the
  "ordinary" blank record, and "TOUGH2 will accept this type of input" (p. 176). toughio reads
  nothing after such a record in CONNE or GENER; with a blank record it reads on.
- A negative NAD in ROCKS is given to toughio as a blank one (p. 160; _nad_defaults).
- toughio reads INDOM without adding its values to ROCKS, so INDOM may come before ROCKS
  (p. 19; _read_toughio).

A keyword counts only where a block can start. Where each block ends is left to toughio's block
readers: the records that toughio's block loop reads between blocks are noted (_read_toughio),
and only those can start a block, so a rock named CONNE or ENDCY is data. INCON is read here
instead of by toughio, with its NSEQ and NADD fields and the number of records that each
element's primary variables take (pp. 168-169). So is the rock type in each ELEME record, which
toughio can read as a number where the guide reads a name (p. 172; _material).

When toughio cannot parse a line, the file is not read, and LoadError says that the line may be
input that TOUGH accepts but toughio does not read (README, known limit 5).
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

import toughio
import toughio._io.input.tough._read as _toughio_read  # private: see _read_toughio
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
# p. 172). toughio 1.15.1 reads them there for every name length (block_to_format["ELEME"]).
_MATERIAL_COLUMNS = slice(15, 20)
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
    (TOUGH2 guide, p. 169). Fortran reads only as many fields as it has values for, so the rest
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
    one, which reads as zero. The block is walked as toughio walks it, to the first blank record
    (a +++ record is given to toughio as a blank one).
    """
    out = list(records)
    i = len(out) if start is None else start
    while i < len(out) and out[i].strip() and not out[i].startswith("+++"):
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
    between: list[
        tuple[int, str]
    ]  # (line number, record) for each record read between blocks
    error: Exception | None


def _read_toughio(records: list[str], n_variables: int | None) -> _Reading:
    """Parse with toughio, noting which records its block loop reads between blocks.

    toughio's block loop (toughio 1.15.1, _io/input/tough/_read.py, read_buffer) iterates over a
    FileIterator and starts a block where a record begins with that block's keyword; the block's
    reader then takes the block's records through FileIterator.next(). The subclass below notes
    each record that the loop gets by iterating, outside next().

    The loop also adds each INDOM entry to the ROCKS entry of the same name, and fails if ROCKS
    has not been read yet. But "The data blocks between the first and last one can be provided
    in arbitrary order, except that block ELEME, if present, must precede block CONNE" (TOUGH2
    guide, p. 19), and no check uses INDOM's values. So toughio's INDOM reader still reads, and
    parses, INDOM's records, but returns no values to add.

    Both replacements last for this one call, so this function is not safe to run in two
    threads at once.
    """
    between: list[tuple[int, str]] = []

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

    read_indom = _toughio_read._read_indom

    def read_indom_without_values(f, n_variables, eos=None):
        return {"rocks": {}}, read_indom(f, n_variables, eos)[1]

    blocks = sorted(KNOWN_BLOCKS - {"INCON"}) + [
        "ENDCY"
    ]  # INCON is read by _read_incon
    text = "".join(
        ("" if record.startswith("+++") else record) + "\n" for record in records
    )
    original = _toughio_read.FileIterator
    _toughio_read.FileIterator = Recorder
    _toughio_read._read_indom = read_indom_without_values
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
        _toughio_read.FileIterator = original
        _toughio_read._read_indom = read_indom
    return _Reading(parsed, between, error)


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


@dataclass
class _File:
    first_line: str
    records: list[str]
    parsed: dict
    structure: _Structure


def _load(path: str | Path, what: str, titled: bool) -> _File:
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
    n_variables = None
    reading = _read_toughio(records, n_variables)
    structure = _structure(reading, records, first)
    # Read again while a reading shows that toughio should be given something else: no records
    # after the terminator; each negative NAD blank (p. 160); and, when MULTI sets NKIN, NKIN + 1
    # primary variables in PARAM.4 and INDOM, where toughio would take NK + 1 (pp. 162 and 168).
    # A reading that stops early shows less than the next one, so each of these three changes
    # can come on a later pass, but each comes once: a fourth pass finds nothing left to change.
    for _ in range(4):
        nk, nkin = structure.multi or (None, None)
        wanted = nkin + 1 if nkin and nkin != nk else None
        end = structure.terminator or len(records)
        corrected = _nad_defaults(records[:end], structure.starts.get("ROCKS"))
        if corrected == records and wanted == n_variables:
            break
        records, n_variables = corrected, wanted
        reading = _read_toughio(records, n_variables)
        structure = _structure(reading, records, first)
    if reading.error is not None:
        why = reason(reading.error)
        nkin_note = (
            f"MULTI sets NKIN = {n_variables - 1}, so PARAM.4 and INDOM were read with "
            f"NKIN + 1 = {n_variables} primary variables"
            if n_variables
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
    return _File(lines[0], records, reading.parsed or {}, structure)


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
    records whose first field is a number, up to the next INCON.1 or blank record.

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
        elements.append(InitialCondition(name, found if needed else None))
        elements += [InitialCondition(other) for other in names[1:]]
        if problem:
            issues.append(SequenceIssue("INCON", name, nseq, problem))
    return elements, issues


def _materials(file: _File) -> dict[str, str]:
    """Columns 16-20 of each record in the file's ELEME block, by element name.

    The block's records run to the first blank record, or +++ record, which toughio is given as
    a blank one: where toughio's ELEME reader stops. Each name is made as that reader makes it
    (toughio 1.15.1, _read_eleme: the name field without its blanks, aligned right to the name
    length, then without its leading blanks if it is all letters), so that it is the name of
    toughio's element; a later record of the same name replaces an earlier one, as in toughio's
    dict. The name length is that of toughio's longest name, which is its name length unless
    every name is all letters; an element whose name is not found here keeps toughio's reading
    of the field (_elements).
    """
    elements = file.parsed.get("elements") or {}
    start = file.structure.starts.get("ELEME")
    if not elements or start is None:
        return {}
    length = max(len(name) for name in elements)
    fields: dict[str, str] = {}
    for record in file.records[start:]:
        if not record.strip() or record.startswith("+++"):
            break
        name = f"{record[:length].strip():>{length}}"
        fields[name.lstrip() if name.lstrip().isalpha() else name] = record[
            _MATERIAL_COLUMNS
        ]
    return fields


def _elements(
    parsed: dict, materials: dict[str, str], issues: list[SequenceIssue]
) -> list[Element]:
    out: list[Element] = []
    for name, props in (parsed.get("elements") or {}).items():
        props = props or {}
        rock = (
            _material(materials[name]) if name in materials else props.get("material")
        )
        names, problem = expand(name, props.get("nseq"), props.get("nadd"))
        if problem:
            issues.append(SequenceIssue("ELEME", name, props.get("nseq") or 0, problem))
        out += [Element(other, rock) for other in names]
    return out


def _connections(
    parsed: dict, name_length: int, issues: list[SequenceIssue]
) -> list[Connection]:
    # toughio keys each CONNE record by its two names written together (README, known limit 1).
    out: list[Connection] = []
    for key, props in (parsed.get("connections") or {}).items():
        props = props or {}
        nseq = props.get("nseq") or 0
        nad1, nad2 = (list(props.get("nadd") or []) + [0, 0])[:2]
        first, problem_1 = expand(key[:name_length], nseq, nad1)
        second, problem_2 = expand(key[name_length:], nseq, nad2)
        out += [Connection(a, b) for a, b in zip(first, second)]
        if problem_1 or problem_2:
            issues.append(SequenceIssue("CONNE", key, nseq, problem_1 or problem_2))
    return out


def _generators(parsed: dict, issues: list[SequenceIssue]) -> list[Generator]:
    out: list[Generator] = []
    for g in parsed.get("generators") or []:
        nseq = g.get("nseq") or 0
        if g.get("type") == "DELV":
            nseq = 0  # NSEQ is "not applicable for TYPE = DELV" (TOUGH2 guide, p. 174)
        names, problem = expand(g["label"], nseq, g.get("nadd"))
        # Sink/source names step by NADS (p. 174). One that cannot step keeps its name: no
        # check uses these names.
        source = g.get("name") or ""
        out += [
            Generator(name, step(source, k * (g.get("nads") or 0)) or source)
            for k, name in enumerate(names)
        ]
        if problem:
            issues.append(SequenceIssue("GENER", g["label"], nseq, problem))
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


def load_deck(
    path: str | Path, eos: str | None = None, mesh_path: str | Path | None = None
) -> Deck:
    """Read a deck, and a MESH file if one is given. Raises LoadError naming the file."""
    if mesh_path is not None and str(mesh_path) == "":
        raise LoadError("could not load MESH file '': no file name was given")
    deck = _load(path, "deck", titled=True)
    mesh = (
        _load(mesh_path, "MESH file", titled=False) if mesh_path is not None else None
    )
    mesh_parsed = mesh.parsed if mesh else {}
    # Names are as long as the first element's, in the deck or else in the MESH file; toughio
    # reads all of a file's names at one length (README, known limit 1).
    first_names = [
        *(deck.parsed.get("elements") or {}),
        *(mesh_parsed.get("elements") or {}),
    ]
    name_length = len(first_names[0]) if first_names else None
    issues: list[SequenceIssue] = []
    elements = _elements(deck.parsed, _materials(deck), issues)
    if mesh:
        elements += _elements(mesh.parsed, _materials(mesh), issues)
    connections = _connections(deck.parsed, name_length or 5, issues) + _connections(
        mesh_parsed, name_length or 5, issues
    )
    generators = _generators(deck.parsed, issues)
    starts, terminator = deck.structure.starts, deck.structure.terminator
    nk, nkin = deck.structure.multi or (None, None)
    nk, nkin = nk or None, nkin or None
    initial_conditions: list[InitialCondition] = []
    if "INCON" in starts:
        end = terminator - 1 if terminator else len(deck.records)
        count, from_module = _incon_variables(eos, nk, nkin)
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
    )
