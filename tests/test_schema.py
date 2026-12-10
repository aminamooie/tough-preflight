from __future__ import annotations

import pytest

from tough_preflight.schema import SCHEMA


def test_known_and_geothermal():
    assert SCHEMA.is_known_eos("EOS1") and SCHEMA.is_known_eos("ewasg")
    assert not SCHEMA.is_known_eos("EOSZ")
    assert SCHEMA.is_geothermal_eos("EOS1") and SCHEMA.is_geothermal_eos("EWASG")
    assert not SCHEMA.is_geothermal_eos("ECO2N")


def test_primary_variable_count():
    assert SCHEMA.primary_variable_count("EOS1") == 2
    assert SCHEMA.primary_variable_count("EOSZ") is None


def test_counts_match_toughio_source():
    eos = pytest.importorskip("toughio._io.input.tough._common").eos
    from tough_preflight.schema import EOS_PRIMARY_VARS

    for name, count in EOS_PRIMARY_VARS.items():
        row = eos.get(name)
        assert row is not None, f"{name} missing/None in toughio eos table"
        assert count == row[1], f"{name}: snapshot {count} != toughio {row[1]}"
