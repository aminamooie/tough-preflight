# tough-preflight

tough-preflight checks a TOUGH3 input deck for structural mistakes before a run. It reads the
deck with [toughio](https://github.com/keurfonluu/toughio) and reports, each under a check ID:

- a block keyword where the title record should be, a missing ROCKS block or ENDCY/ENDFI
  record, and a CONNE block placed before ELEME;
- element names used in CONNE, GENER or INCON that are not defined in ELEME or in a separate
  MESH file, and rock types in ELEME that are blank or not defined in ROCKS;
- an EOS module name that is neither on LBNL's list of TOUGH3 modules nor in toughio's table of
  modules, and INCON records that do not have the number of values the module's guide gives.

Record formats are checked as the *TOUGH2 User's Guide, Version 2.0* (LBNL, 1999) and toughio
1.15 define them, except where LBNL's TOUGH3 documentation says otherwise: a blank rock type
(see T032). The TOUGH3 User's Guide could not be downloaded when this release was
prepared, so no check was compared with it. There are 12 checks; one of them runs only when
asked for. The [Checks](#checks) table gives the basis of each: the LBNL document it follows,
with pages, or a judgment call made by this tool. The tool does not check values against
physical ranges, and it does not run TOUGH3.

TOUGH3 is developed by Lawrence Berkeley National Laboratory. This project is independent and is not affiliated with or endorsed by LBNL.

## Quick start

You need Python 3.11 or newer and a clone of this repository. From the root of the clone:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
tough-preflight validate examples/dangling-references/INFILE --eos EOS3
```

On Windows, the first two lines are `py -m venv .venv` and `.venv\Scripts\activate`.

The `tough-preflight` command prints the following and exits with status 1, because the deck
has errors:

```text
ERROR T030: CONNE references element 'A11 3' not in ELEME/MESH
ERROR T030: GENER references element 'A11 3' not in ELEME/MESH
ERROR T032: element 'A11 2' uses material 'CLAY1' not in ROCKS

3 finding(s): 3 error(s), 0 warning(s)
```

`pip install .` installs toughio 1.15.x: `pyproject.toml` pins `toughio>=1.15,<1.16`, because
the checks rely on how toughio 1.15 reads a deck, and some tests import its internals. The
tests were run with toughio 1.15.1; newer toughio releases have not been tested.

## Usage

```text
tough-preflight validate DECK [--eos NAME] [--mesh FILE] [--profile geothermal] [--json]
tough-preflight --version
```

- `--eos NAME`: the EOS module the deck is written for, such as EOS1, EOS3 or ECO2N; letter case
  does not matter. The tool does not work out the EOS from the deck. Without `--eos`, T041,
  T043 and T044 do not run, and T040 says so.
- `--mesh FILE`: a MESH file with ELEME and CONNE blocks, for decks that keep the grid in a
  separate file. Its elements and connections are added to the deck's before the
  cross-reference checks run.
- `--profile geothermal`: also run T042 (see Checks).
- `--json`: print the findings as a JSON list, with `code`, `severity`, `message`, `location`
  and `suggestion` for each.

Exit status: 0 if there are no errors (warnings and notes do not count), 1 if there is at least
one error, 2 if the deck or the MESH file cannot be read or an option is wrong. When a file
cannot be read, the message names that file and says why.

## Checks

The last column gives the basis of each check: "Format" with the pages of the guide that define
what it checks (printed page numbers; the guides are listed under [Sources](#sources)), or
"Judgment call" for a choice made by this tool.

| ID | Severity | What it catches | Basis |
| --- | --- | --- | --- |
| T010 | ERROR | The deck's first record is a block keyword in capitals, such as `ROCKS----1----*`, where the title record should be. A blank first record is a title and is not reported. See known limit 2. | Format: TOUGH2 guide, pp. 19 and 160 |
| T011 | ERROR | The deck has no ROCKS block. | Judgment call |
| T012 | ERROR | The deck has no ENDCY or ENDFI record. | Format: TOUGH2 guide, pp. 19, 20 and 176 |
| T020 | ERROR | The CONNE block comes before the ELEME block. | Format: TOUGH2 guide, p. 19 |
| T030 | ERROR | A CONNE, GENER or INCON record names an element that is in neither ELEME nor the `--mesh` file. Reported once per name and block. | Judgment call: the TOUGH2 guide (pp. 168, 173-174) does not say what TOUGH does with such a record. Format for INCON records in a deck without START (pp. 19, 21, 162) |
| T031 | WARNING | The deck has no ELEME block and no `--mesh` was given, so T030 and T032 did not run. | Judgment call |
| T032 | ERROR | An ELEME record names a rock type that is not in ROCKS, gives a rock type number that is not a position in ROCKS (numbers count from 1, the first entry in ROCKS), or leaves the rock type blank, which stops TOUGH3. See known limit 5. | Format: TOUGH2 guide, p. 172; for a blank rock type, EOS addenda, p. 89 |
| T040 | WARNING | No `--eos` was given, so T041, T043 and T044 did not run. | Judgment call |
| T041 | ERROR | The `--eos` name is not one of the modules on LBNL's TOUGH3 page: EOS1, EOS2, EOS3, EOS4, EOS5, EOS7, EOS7R, EOS7C, EOS7CA, EOS8, EOS9, EWASG, ECO2N, ECO2M and TMVOC, or EOS7C-ECBM, T2Well-ECO2N and EOS9nT, which the page names as licensed separately. ECO2N_V2, a module name in toughio 1.15.1's table, is accepted too. | Format: TOUGH3 page; toughio's table |
| T042 | WARNING | Opt-in, only with `--profile geothermal`: the `--eos` name is not EOS1, EOS2 or EWASG. | Judgment call |
| T043 | ERROR | An INCON record does not have NK + 1 values, NK being the number of mass components: from the deck's MULTI block if it has one, otherwise the module's default (1 for EOS1; 2 for EOS2, EOS3, EOS4 and EOS5; 3 for EOS7, EOS8, EWASG, ECO2N and ECO2M; 5 for EOS7R). EOS9 records have 1 value. | Format: TOUGH2 guide, Eq. 4, p. 11, and the EOS guides (see "How T043 counts") |
| T044 | INFO | T043 did not run, because the EOS module has no INCON count in the sources used here (EOS7C, EOS7CA, TMVOC, EOS7C-ECBM, T2Well-ECO2N, EOS9nT, ECO2N_V2), or because MULTI sets NKIN to a number other than NK. Reported once, and only for decks with INCON records. | Judgment call |

What the guides say for T010, T012, T020 and T032:

- **T010.** "The first record must be a problem title of up to 80 characters" (p. 19), and "If
  no title is desired, leave this record blank" (p. 160). A deck whose first record is a block
  keyword has no title record.
- **T012.** "The last record usually is ENDCY; alternatively, ENDFI may be used if no flow
  simulation is to be carried out" (p. 19). Table 5 lists ENDCY as the "last record" (p. 20),
  and ENDCY "closes the TOUGH2 input file and initiates the simulation" (p. 176). The guide
  does not say what TOUGH does with a deck that has neither.
- **T020.** "The data blocks between the first and last one can be provided in arbitrary order,
  except that block ELEME, if present, must precede block CONNE" (p. 19). T020 checks only
  that exception; no other order is checked.
- **T032.** A rock type is "a five-character material identifier corresponding to one of the
  reservoir domains as specified in block ROCKS"; three blanks and two digits "indicate the
  sequence number of the domain as entered in ROCKS" (TOUGH2 guide, p. 172). For a blank rock
  type the guides differ, and T032 follows TOUGH3: "If no material information is provided, an
  error message will be printed out (see Figure 3), and the simulation will stop running" (EOS
  addenda, p. 89). Figure 3 shows the message
  `Material '    0' not found in TOUGH input file, block ROCKS.1!`. TOUGH2 v2.0 did otherwise:
  "If both MA1 and MA2 are left blank the element is by default assigned to the first domain in
  block ROCKS" (p. 172). A TOUGH2 deck that relied on that default needs its rock types filled
  in for TOUGH3.

The judgment calls:

- **T011.** ROCKS defines the rock types that ELEME refers to. Treating a deck without ROCKS as
  an error is this tool's choice. Such a deck also gets one T032 for each element.
- **T030.** The guide describes each of these fields as an element's code name: "code name of
  the first element" in CONNE (p. 173), "code name of the element containing the sink/source"
  in GENER (p. 174), "code name of element" in INCON (p. 168). It does not say what TOUGH does
  with a name that is not in the grid: whether it stops, or skips the record and runs. This
  tool reports an error because such a record cannot apply to the grid as the deck defines it;
  if TOUGH skips it, the run goes ahead without that connection, sink or source, or initial
  condition. INCON records in a deck without START are the exception, where the format decides.
  With START, INCON "can be incomplete, with elements in arbitrary order" (p. 19); without it,
  "INCON must contain information for all elements, in exactly the same order as they are listed
  in block ELEME" (p. 21), and "there must be a one-to-one correspondence between the data in
  blocks ELEME and INCON" (p. 162). T030 checks only the names, not that every element is there
  in order.
- **T031, T040 and T044** report a check that did not run, not a fault in the deck.
- **T042** carries a geothermal assumption: it treats EOS1, EOS2 and EWASG as the expected
  modules. TOUGH3 is also used for CO2 storage, vadose-zone and waste studies, where other
  modules are the right choice, so T042 is off unless you pass `--profile geothermal`.

T041 also accepts the three modules that the TOUGH3 page names as licensed separately, outside
its module table, and ECO2N_V2, which toughio 1.15.1's table of EOS modules lists but the page
does not. No guide for ECO2N_V2 was checked for this release, so T043 does not judge its INCON
records, and T044 says so.

How T043 counts: an INCON record gives the primary variables of one element, and there are
NK + 1 of them (TOUGH2 guide, Eq. 4, p. 11). Setting NEQ = NK in MULTI, which leaves out the
energy balance, does not change the count: the last primary variable must then be temperature,
and it is still given (TOUGH2 guide, pp. 15-16; EOS addenda, p. 33). A deck without MULTI runs
with the module's defaults (TOUGH2 guide, p. 162), so T043 then uses the default NK from the
module's summary table. EOS9 has a single primary variable, water pressure or water saturation
(EOS addenda, Table 10, p. 109).

## What it does not do

- No value-range checks: porosity, permeability, volumes, rates and times are not compared with
  any range.
- No EOS-dependent meaning of initial conditions: T043 counts the values in each INCON record
  but does not interpret them for the EOS.
- No simulator run: a deck with no findings can still fail, or give wrong results, in TOUGH3.
- No checks of the blocks and fields that the checks above do not use: GENER rates, TIMES and
  SOLVR, for example. toughio still parses every block it knows, so a record that it cannot
  parse, in any block, stops the tool with exit status 2 and toughio's message; a malformed
  TIMES record does that.

## Known limits

The first two were noted in the code of the private prototype this tool was extracted from, at
its commit 6f5426e, which is not in this repository. The others were found while preparing this
release.

1. **Connection names are split by width.** toughio keys each CONNE record by its two element
   names written together. The tool splits that key at the length of the first element name,
   which assumes that all element names in a deck have the same width. If a deck and its
   `--mesh` file use names of different widths, connections can be split wrongly, and T030
   then reports names that appear in neither file.
2. **Titles that start with a block keyword in capitals.** The first record of a deck is its
   title (TOUGH2 guide, p. 19), but toughio reads a first line that starts with a block keyword
   in capitals as that block. For a title such as "START OF A TEST", the tool then reports
   T010; with "ROCKS AND SOIL" above the ROCKS block, toughio cannot read the deck, and the tool
   exits 2. Titles in other letter cases, such as "Multiphase flow in a soil column", are not
   affected.
3. **Short PARAM.1 records.** toughio 1.15.1 cannot read a PARAM.1 record that ends before the
   MOP columns (column 17 onward), for example `     100` after an editor trims trailing
   blanks. The tool then exits 2. The example decks set MOP(16), so their PARAM.1 records reach
   those columns.
4. **MULTI with NKIN.** When a deck has a MULTI block, toughio 1.15.1 reads NK + 1 values for
   each INCON record, even when MULTI sets NKIN, the number of components in the INCON data.
   If those values would take more lines than the deck gives, as when an EOS7R run (NK = 5)
   starts from EOS7 data (NKIN = 3), toughio cannot read the deck and the tool exits 2. When
   toughio can read it, T044 says that the counts were not checked.
5. **Rock type numbers.** The TOUGH2 guide describes a rock type number as three blanks
   followed by two digits (p. 172). toughio reads any material field that holds one whole
   number with blanks around it, such as `1    ` or `  123`, as a number, and T032 treats it as
   a position in ROCKS.

## Sources

The TOUGH3 facts behind the checks come from these documents, all published by Lawrence
Berkeley National Laboratory. Page numbers are the printed ones.

- **TOUGH3 page**: <https://tough.lbl.gov/software/tough3/>, the table under
  "Equation-of-State Modules", and the sentence after it that names EOS7C-ECBM, T2Well-ECO2N
  and EOS9nT as licensed separately. T041's list.
- **TOUGH2 guide**: K. Pruess, C. Oldenburg and G. Moridis, *TOUGH2 User's Guide, Version 2.0*,
  LBNL-43134, 1999. NK + 1 primary variables: Eq. 4, p. 11. NEQ = NK: pp. 15-16. Title
  record, ENDCY and ENDFI, block order: p. 19, Table 5 on p. 20, and pp. 160 and 176. START
  and INCON: pp. 19, 21, 162 and 168-169. MULTI and NKIN: p. 162. ELEME rock types: p. 172.
  CONNE and GENER element names: pp. 173-174.
- **EOS addenda**: *Some Equation of State Modules for TOUGH3*, listed as the TOUGH3 Addenda on
  the TOUGH3 page. Summary tables: EOS1 p. 3, EOS2 p. 26, EOS3 p. 34, EOS4 p. 48, EOS5 p. 61
  (its table is titled "Summary of EOS3"), EOS7 p. 69, EOS7R p. 80, EOS8 p. 99, EOS9 p. 109,
  EWASG p. 127. Temperature in runs with NEQ = NK: p. 33. A blank rock type stops TOUGH3: p. 89
  and its Figure 3.
- **ECO2N guide**: K. Pruess, *ECO2N: A TOUGH2 Fluid Property Module for Mixtures of Water,
  NaCl, and CO2*, LBNL-57952, 2005. Table 1, p. 6.
- **ECO2M guide**: K. Pruess, *ECO2M: A TOUGH2 Fluid Property Module for Mixtures of Water,
  NaCl, and CO2, Including Super- and Sub-Critical Conditions, and Phase Change Between Liquid
  and Gaseous CO2*, LBNL-4590E, 2011, updated 2013. Default parameters: p. 6. Primary
  variables: Table 2, p. 7.

The TOUGH3 User's Guide (LBNL-2001093) could not be downloaded when these sources were
collected in December 2026, so the record formats cited from the TOUGH2 guide were not checked
against it.

## Examples

`examples/` holds one deck that passes every check and five decks with mistakes, each in its
own folder as `INFILE`; `external-mesh/` also has a `MESH` file. They are short on purpose and
have not been run in TOUGH3.

- `valid/`: a two-cell soil column for EOS3 (water and air), with one rock type, a water source
  in cell A11 1 and initial conditions for both cells.
- `missing-terminator/`: the same deck without its ENDCY record.
- `conne-before-eleme/`: the CONNE block placed above ELEME.
- `dangling-references/`: CONNE and GENER name cell A11 3, which is not defined, and A11 2 uses
  rock type CLAY1, which is not in ROCKS.
- `incon-count/`: the INCON record for A11 2 has two values; EOS3 expects three.
- `external-mesh/`: ELEME and CONNE are in `MESH`; INCON also names A11 3, which is not in
  `MESH`.

`tests/test_examples.py` runs every command in this table, and the Quick start command, and
fails if the exit status or the findings differ from what this file says.

| Command | Exit | Findings |
| --- | --- | --- |
| `tough-preflight validate examples/valid/INFILE --eos EOS3` | 0 | none |
| `tough-preflight validate examples/valid/INFILE` | 0 | T040 |
| `tough-preflight validate examples/valid/INFILE --eos EOS3 --profile geothermal` | 0 | T042 |
| `tough-preflight validate examples/missing-terminator/INFILE --eos EOS3` | 1 | T012 |
| `tough-preflight validate examples/conne-before-eleme/INFILE --eos EOS3` | 1 | T020 |
| `tough-preflight validate examples/dangling-references/INFILE --eos EOS3` | 1 | T030, T030, T032 |
| `tough-preflight validate examples/incon-count/INFILE --eos EOS3` | 1 | T043 |
| `tough-preflight validate examples/external-mesh/INFILE --eos EOS3` | 0 | T031 |
| `tough-preflight validate examples/external-mesh/INFILE --eos EOS3 --mesh examples/external-mesh/MESH` | 1 | T030 |

## Adding a missing terminator

`tough_preflight.repair.repair_terminator(in_path, out_path)` writes a copy of a deck with an
ENDCY record appended when the deck has neither ENDCY nor ENDFI, and returns `True`. Otherwise
it writes an unchanged copy and returns `False`. It never changes the input file. It is a
Python function only; the command line does not expose it.

```python
from tough_preflight.repair import repair_terminator

repair_terminator("examples/missing-terminator/INFILE", "INFILE.fixed")  # returns True
```

## Development

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
ruff check .
pytest
```

The CI workflow (`.github/workflows/ci.yml`) runs `ruff check` and `pytest` on Python 3.11,
3.12, 3.13 and 3.14.

## Where it came from

Extracted in December 2026 from a private prototype, at its commit 6f5426e, which is not in
this repository. The history of this repository starts at the extraction.

The example decks were written for this repository with `toughio.write_input` (toughio
1.15.1), and their trailing blanks were trimmed; in `conne-before-eleme/` the CONNE block was
then moved above ELEME. None of them is copied from the TOUGH3 distribution.

## How it was built

Written with AI coding agents working under the author's rules, and reviewed by a second model.

## License

BSD 3-Clause; see [LICENSE](LICENSE). tough-preflight is an independent project, not affiliated
with the developers of TOUGH3 or toughio.
