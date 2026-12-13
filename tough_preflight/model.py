from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Element:
    name: str
    rock: str | int | None = None  # an int is a position in ROCKS, counting from 1


@dataclass
class Connection:
    # None for a name that a record with NSEQ > 0 stands for but that could not be worked out,
    # past code number 99, below 0, or from a name without a code number, while the record's
    # other name could (adapter._connections).
    element_1: str | None
    element_2: str | None


@dataclass
class Generator:
    element: str
    name: str


@dataclass
class InitialCondition:
    element: str
    # How many records of primary variables follow the element's INCON.1 record, counted up to
    # the number its variables need. None when that number is not known, and for the names an
    # NSEQ sequence adds, which share the first name's records.
    records: int | None = None
    # One-based line of the parent INCON.1 record, also for expanded names.
    line: int | None = field(default=None, compare=False)


@dataclass
class SequenceIssue:
    """A record with NSEQ > 0 whose names could not all be worked out (see names.expand)."""

    block: str  # ELEME, CONNE, GENER or INCON
    name: str  # the record's name, or its two names for CONNE
    nseq: int
    problem: str  # "no code number", "past 99" or "below 0"


@dataclass
class Deck:
    # The deck's first line. The first record of a deck is its title, and a blank title is
    # allowed (TOUGH2 guide, pp. 19 and 160). None when the deck was not read from a file.
    title_record: str | None = None
    # The blocks in the order they start, up to the first ENDCY or ENDFI.
    block_order: list[str] = field(default_factory=list)
    has_terminator: bool = False
    has_start: bool = False
    eos: str | None = None
    multi_nk: int | None = None  # NK from the MULTI block, if the deck has one
    multi_nkin: int | None = None  # NKIN from the MULTI block, if given
    rocks: list[str] = field(default_factory=list)
    elements: list[Element] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)
    generators: list[Generator] = field(default_factory=list)
    initial_conditions: list[InitialCondition] = field(default_factory=list)
    sequence_issues: list[SequenceIssue] = field(default_factory=list)
    uses_external_mesh: bool = False
    # False when INCON was read without the number of primary variables, from --eos or MULTI,
    # so that its records were told apart by whether their first field reads as a number (T036).
    incon_variables_known: bool = True
    # Why positional assignment cannot be inferred from the supplied files, if known.
    position_limit: str | None = None
