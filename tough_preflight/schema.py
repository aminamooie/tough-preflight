"""What tough-preflight knows about TOUGH3's EOS modules, and where each fact comes from.

Sources, all published by Lawrence Berkeley National Laboratory (page numbers are the
printed ones):
- TOUGH3 page: https://tough.lbl.gov/software/tough3/, the "Equation-of-State Modules" table.
- TOUGH2 guide: TOUGH2 User's Guide, Version 2.0, LBNL-43134 (1999, revised September 2012).
- EOS addenda: "Some Equation of State Modules for TOUGH3" (TOUGH3_EOS.pdf, listed as the
  TOUGH3 Addenda on the TOUGH3 page).
- ECO2N guide: LBNL-57952 (2005). ECO2M guide: LBNL-4590E (2011, updated 2013).
"""

from __future__ import annotations

# T041. The modules in the TOUGH3 page's table, plus the three that the page says are
# licensed separately: EOS7C-ECBM, T2Well-ECO2N and EOS9nT.
LBNL_EOS = frozenset(
    {
        "eos1",
        "eos2",
        "eos3",
        "eos4",
        "eos5",
        "eos7",
        "eos7r",
        "eos7c",
        "eos7ca",
        "eos8",
        "eos9",
        "ewasg",
        "eco2n",
        "eco2m",
        "tmvoc",
        "eos7c-ecbm",
        "t2well-eco2n",
        "eos9nt",
    }
)

# T041 also accepts the names in toughio's table of EOS modules that are not in LBNL_EOS
# (toughio 1.15.1, toughio/_io/input/tough/_common.py, the `eos` dict, lines 304-318).
# Only "eco2n_v2" (line 315). No guide for it was read here, so T043 does not judge it.
TOUGHIO_ONLY_EOS = frozenset({"eco2n_v2"})

KNOWN_EOS = LBNL_EOS | TOUGHIO_ONLY_EOS

# T043. The default number of mass components, NK, of each module whose summary table
# lists its primary variables. INCON gives NK + 1 primary variables per element
# (TOUGH2 guide, Eq. 4, p. 11), four to a record (format 4E20.14, p. 168). NEQ = NK, which
# turns the energy balance off, does not change that: the last primary variable must then be
# temperature, and it is still given (TOUGH2 guide, pp. 15-16; EOS addenda, p. 33). A MULTI
# block replaces the default NK, and its NKIN the number in INCON (TOUGH2 guide, p. 162).
DEFAULT_NK: dict[str, int] = {
    "eos1": 1,  # EOS addenda, Table 1, p. 3
    "eos2": 2,  # EOS addenda, Table 5, p. 26
    "eos3": 2,  # EOS addenda, Table 6, p. 34
    "eos4": 2,  # EOS addenda, Table 7, p. 48
    "eos5": 2,  # EOS addenda, Table 2, p. 61 (the table is titled "Summary of EOS3")
    "eos7": 3,  # EOS addenda, Table 8, p. 69
    "eos7r": 5,  # EOS addenda, Table 9, p. 80
    "eos8": 3,  # EOS addenda, Table 1, p. 99
    "ewasg": 3,  # EOS addenda, Table 1, p. 127
    "eco2n": 3,  # ECO2N guide, Table 1, p. 6
    "eco2m": 3,  # ECO2M guide, p. 6, and Table 2, p. 7
}

# EOS9 has a single primary variable, water pressure or water saturation, and no other
# parameter choices (EOS addenda, Table 10, p. 109).
FIXED_INCON_COUNT: dict[str, int] = {"eos9": 1}

GEOTHERMAL_EOS = frozenset({"eos1", "eos2", "ewasg"})


class ToughSchema:
    def is_known_eos(self, name: str) -> bool:
        return name.lower() in KNOWN_EOS

    def is_geothermal_eos(self, name: str) -> bool:
        return name.lower() in GEOTHERMAL_EOS

    def incon_variable_count(
        self, name: str, nk: int | None = None, nkin: int | None = None
    ) -> int | None:
        """How many primary variables INCON gives each element, or None if not known here.

        nk and nkin are NK and NKIN from the deck's MULTI block, when it has one. NKIN is the
        "number of mass components in INCON data (default is NKIN = NK)" (TOUGH2 guide, p. 162),
        and the initial conditions then hold NKIN + 1 primary variables (PARAM.4, p. 167). The
        EOS addenda give one use: EOS7R (NK = 5) with NKIN = NK - 2 initializes "from only four
        EOS7-style variables" (Table 9, p. 80).
        """
        key = name.lower()
        if key in FIXED_INCON_COUNT:
            return FIXED_INCON_COUNT[key]
        if key not in DEFAULT_NK:
            return None
        if nkin:
            return nkin + 1
        return (nk or DEFAULT_NK[key]) + 1


SCHEMA = ToughSchema()
