# tough-preflight

tough-preflight checks a TOUGH3 input deck for structural mistakes before a run. It reads the
deck with [toughio](https://github.com/keurfonluu/toughio) and reports, each under a check ID:

- a missing title, ROCKS block or ENDCY/ENDFI record, and a CONNE block placed before ELEME;
- element names used in CONNE, GENER or INCON that are not defined in ELEME or in a separate
  MESH file, and rock types used in ELEME that are not defined in ROCKS;
- an EOS module name it does not know, and INCON records that do not have the number of values
  that EOS expects.

There are 11 checks; one of them runs only when asked for. The tool does not check values
against physical ranges, and it does not run TOUGH3.

## Quick start

You need Python 3.11 or newer and a clone of this repository. From the root of the clone:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
tough-preflight validate examples/dangling-references/INFILE --eos EOS3
```

The last command prints the following and exits with status 1, because the deck has errors:

```text
ERROR T030: CONNE references element 'A11 3' not in ELEME/MESH
ERROR T030: GENER references element 'A11 3' not in ELEME/MESH
ERROR T032: element 'A11 2' uses material 'CLAY1' not in ROCKS

3 finding(s): 3 error(s), 0 warning(s)
```

## Usage

```text
tough-preflight validate DECK [--eos NAME] [--mesh FILE] [--profile geothermal] [--json]
```

- `--eos NAME`: the EOS module the deck is written for, such as EOS1, EOS3 or ECO2N; letter case
  does not matter. The tool does not work out the EOS from the deck. Without `--eos`, T041 and
  T043 do not run, and T040 says so.
- `--mesh FILE`: a MESH file with ELEME and CONNE blocks, for decks that keep the grid in a
  separate file. Its elements and connections are added to the deck's before the
  cross-reference checks run.
- `--profile geothermal`: also run T042 (see Checks).
- `--json`: print the findings as a JSON list, with `code`, `severity`, `message`, `location`
  and `suggestion` for each.

Exit status: 0 if there are no errors (warnings do not count), 1 if there is at least one
error, 2 if the deck or the MESH file cannot be read or an option is wrong.

## Checks

The last column says whether a check follows from the TOUGH3 input format or is a judgment call
made by this tool.

| ID | Severity | What it catches | Basis |
| --- | --- | --- | --- |
| T010 | ERROR | The deck has no title record: toughio found no title on line 1. See known limit 2. | Format |
| T011 | ERROR | The deck has no ROCKS block. | Judgment call |
| T012 | ERROR | The deck has no ENDCY or ENDFI record. | Format |
| T020 | ERROR | The CONNE block comes before the ELEME block. | Format |
| T030 | ERROR | A CONNE, GENER or INCON record names an element that is in neither ELEME nor the `--mesh` file. Reported once per name and block. | Format |
| T031 | WARNING | The deck has no ELEME block and no `--mesh` was given, so T030 and T032 did not run. | Judgment call |
| T032 | ERROR | An ELEME record names a rock type that is not in ROCKS. See known limit 4. | Format |
| T040 | WARNING | No `--eos` was given, so T041 and T043 did not run. | Judgment call |
| T041 | ERROR | The `--eos` name is not one of EOS1, EOS2, EOS3, EOS4, EOS5, EOS7, EOS8, EOS9, EWASG, ECO2N, ECO2N_V2 and ECO2M. See known limit 5. | Format |
| T042 | WARNING | Opt-in, only with `--profile geothermal`: the `--eos` name is not EOS1, EOS2 or EWASG. | Judgment call |
| T043 | ERROR | An INCON record has a different number of values than the EOS expects: 1 for EOS9; 2 for EOS1; 3 for EOS2, EOS3, EOS4, EOS5, EOS7 and EOS8; 4 for EWASG, ECO2N, ECO2N_V2 and ECO2M. | Format |

The judgment calls:

- **T011.** ROCKS defines the rock types that ELEME refers to. Treating a deck without ROCKS as
  an error is this tool's choice. Such a deck also gets one T032 for each element that names a
  rock type.
- **T031 and T040** report a check that did not run, not a fault in the deck.
- **T042** carries a geothermal assumption: it treats EOS1, EOS2 and EWASG as the expected
  modules. TOUGH3 is also used for CO2 storage, vadose-zone and waste studies, where other
  modules are the right choice, so T042 is off unless you pass `--profile geothermal`.

T043 takes the expected counts from toughio 1.15.1's EOS table (the default number of
equations, NEQ, for each module). It does not read the deck's MULTI block.

## What it does not do

- No value-range checks: porosity, permeability, volumes, rates and times are not compared with
  any range.
- No EOS-dependent meaning of initial conditions: T043 counts the values in each INCON record
  but does not interpret them for the EOS.
- No simulator run: a deck with no findings can still fail, or give wrong results, in TOUGH3.
- Blocks are read only for what the checks above need; for example, GENER rates, TIMES and
  SOLVR are not checked.

## Known limits

The first two were noted in the code at source commit 6f5426e. The other three were found
while preparing this release.

1. **Connection names are split by width.** toughio keys each CONNE record by its two element
   names written together. The tool splits that key at the length of the first element name,
   which assumes that all element names in a deck have the same width. If a deck and its
   `--mesh` file use names of different widths, connections can be split wrongly, and T030
   then reports names that appear in neither file.
2. **Titles that start with a block keyword.** If the first five characters of the title spell
   a block keyword, in any letter case, toughio does not keep the title. Depending on the
   keyword, the tool then reports T010 for a title that is there (for example "Multiphase flow
   in a soil column", which starts with "Multi"), or it cannot read the deck and exits 2 (for
   example "MULTIPHASE FLOW IN A SOIL COLUMN").
3. **Short PARAM.1 records.** toughio 1.15.1 cannot read a PARAM.1 record that ends before the
   MOP columns (column 17 onward), for example `     100` after an editor trims trailing
   blanks. The tool then exits 2. The example decks set MOP(16), so their PARAM.1 records reach
   those columns.
4. **Rock types given by number.** An ELEME record can name its rock type by its position in
   ROCKS instead of by name. T032 does not resolve these numbers and reports them as unknown
   rock types.
5. **EOS modules missing from toughio's table.** T041 knows only the modules listed under
   Checks. TMVOC is a TOUGH3 module, but toughio's table has no fixed equation count for it, so
   `--eos TMVOC` reports T041.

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

Extracted in December 2026 from a private prototype, at source commit 6f5426e. The history of
this repository starts at the extraction.

The example decks were written for this repository with `toughio.write_input` (toughio
1.15.1), and their trailing blanks were trimmed; in `conne-before-eleme/` the CONNE block was
then moved above ELEME. None of them is copied from the TOUGH3 distribution.

## How it was built

Written with AI coding agents working under the author's rules, and reviewed by a second model.

## License

BSD 3-Clause; see [LICENSE](LICENSE). tough-preflight is an independent project, not affiliated
with the developers of TOUGH3 or toughio.
