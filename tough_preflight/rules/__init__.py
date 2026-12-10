from __future__ import annotations
from collections.abc import Callable
from ..findings import Finding
from ..model import Deck
from .structure import check_structure
from .ordering import check_ordering
from .crossref import check_crossref
from .eos import check_eos

RULES: list[Callable[[Deck], list[Finding]]] = [
    check_structure, check_ordering, check_crossref, check_eos]
