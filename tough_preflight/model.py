from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class Element:
    name: str
    rock: str | None = None


@dataclass
class Connection:
    element_1: str
    element_2: str


@dataclass
class Generator:
    element: str
    name: str


@dataclass
class InitialCondition:
    element: str
    n_values: int


@dataclass
class Deck:
    title: str | None = None
    block_order: list[str] = field(default_factory=list)
    has_terminator: bool = False
    eos: str | None = None
    rocks: list[str] = field(default_factory=list)
    elements: list[Element] = field(default_factory=list)
    connections: list[Connection] = field(default_factory=list)
    generators: list[Generator] = field(default_factory=list)
    initial_conditions: list[InitialCondition] = field(default_factory=list)
    uses_external_mesh: bool = False
