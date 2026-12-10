from __future__ import annotations
from collections.abc import Callable
from ..findings import Finding
from ..model import Deck
from .structure import check_structure
from .ordering import check_ordering
from .crossref import check_crossref, check_sequences
from .eos import check_eos, check_geothermal_eos

Rule = Callable[[Deck], list[Finding]]

# Run on every deck.
RULES: list[Rule] = [
    check_structure,
    check_ordering,
    check_crossref,
    check_sequences,
    check_eos,
]

# Opt-in rule sets, chosen by name (CLI: --profile NAME). Each holds judgment calls
# that suit some studies and not others, so none of them runs by default.
PROFILES: dict[str, list[Rule]] = {
    "geothermal": [check_geothermal_eos],
}
