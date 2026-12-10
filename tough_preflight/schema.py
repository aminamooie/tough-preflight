from __future__ import annotations

# Snapshot of NEQ (primary variables per element) from toughio's `eos` table
# (toughio 1.15.1). Verified by test_counts_match_toughio_source.
EOS_PRIMARY_VARS: dict[str, int] = {
    "eos1": 2,
    "eos2": 3,
    "eos3": 3,
    "eos4": 3,
    "eos5": 3,
    "eos7": 3,
    "eos8": 3,
    "eos9": 1,
    "ewasg": 4,
    "eco2n": 4,
    "eco2n_v2": 4,
    "eco2m": 4,
    # tmvoc omitted: toughio's eos['tmvoc'] is None (no fixed NEQ). Verified 2026-06-22.
}

GEOTHERMAL_EOS = frozenset({"eos1", "eos2", "ewasg"})

class ToughSchema:
    def is_known_eos(self, name: str) -> bool:
        return name.lower() in EOS_PRIMARY_VARS

    def is_geothermal_eos(self, name: str) -> bool:
        return name.lower() in GEOTHERMAL_EOS

    def primary_variable_count(self, name: str) -> int | None:
        return EOS_PRIMARY_VARS.get(name.lower())


SCHEMA = ToughSchema()
