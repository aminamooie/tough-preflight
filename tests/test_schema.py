from __future__ import annotations

from tough_preflight.schema import LBNL_EOS, SCHEMA, TOUGHIO_ONLY_EOS

# The module names in the table on https://tough.lbl.gov/software/tough3/, and the three
# that page says are licensed separately.
LBNL_MODULES = [
    "EOS1",
    "EOS2",
    "EOS3",
    "EOS4",
    "EOS5",
    "EOS7",
    "EOS7R",
    "EOS7C",
    "EOS7CA",
    "EOS8",
    "EOS9",
    "EWASG",
    "ECO2N",
    "ECO2M",
    "TMVOC",
    "EOS7C-ECBM",
    "T2Well-ECO2N",
    "EOS9nT",
]


def test_known_modules_follow_lbnl_table():
    for name in LBNL_MODULES:
        assert SCHEMA.is_known_eos(name), name
        assert SCHEMA.is_known_eos(name.lower()), name
    assert not SCHEMA.is_known_eos("EOSZ")


def test_every_name_in_toughios_table_is_known():
    from toughio._io.input.tough._common import eos  # toughio's table of EOS modules

    for name in eos:
        assert SCHEMA.is_known_eos(name), name
    assert (
        {name for name in eos if name not in LBNL_EOS}
        == TOUGHIO_ONLY_EOS
        == {"eco2n_v2"}
    )


def test_geothermal():
    assert SCHEMA.is_geothermal_eos("EOS1") and SCHEMA.is_geothermal_eos("EWASG")
    assert not SCHEMA.is_geothermal_eos("ECO2N")


def test_incon_variable_count_without_multi_is_default_nk_plus_one():
    expected = {
        "EOS1": 2,
        "EOS2": 3,
        "EOS3": 3,
        "EOS4": 3,
        "EOS5": 3,
        "EOS7": 4,
        "EOS7R": 6,
        "EOS8": 4,
        "EOS9": 1,
        "EWASG": 4,
        "ECO2N": 4,
        "ECO2M": 4,
    }
    for name, count in expected.items():
        assert SCHEMA.incon_variable_count(name) == count, name


def test_incon_variable_count_follows_nk_from_multi():
    assert SCHEMA.incon_variable_count("EOS1", 2) == 3  # two waters: (P, T, X)
    assert SCHEMA.incon_variable_count("EOS4", 1) == 2  # water only
    assert SCHEMA.incon_variable_count("EOS7", 2) == 3  # no air
    assert SCHEMA.incon_variable_count("EOS8", 2) == 3  # no oil
    assert (
        SCHEMA.incon_variable_count("EOS9", 1) == 1
    )  # one primary variable whatever NK says


def test_incon_variable_count_follows_nkin_from_multi():
    """EOS addenda, Table 9, p. 80: EOS7R may be started "from only four EOS7-style variables"
    with NKIN = NK - 2."""
    assert SCHEMA.incon_variable_count("EOS7R", 5, 3) == 4
    assert SCHEMA.incon_variable_count("EOS7R", None, 3) == 4
    assert SCHEMA.incon_variable_count("EOS9", 1, 3) == 1


def test_incon_variable_count_unknown_where_no_source_was_checked():
    for name in (
        "TMVOC",
        "EOS7C",
        "EOS7CA",
        "EOS7C-ECBM",
        "T2Well-ECO2N",
        "EOS9nT",
        "ECO2N_V2",
        "EOSZ",
    ):
        assert SCHEMA.incon_variable_count(name) is None, name
