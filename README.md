# tough-preflight

**Two valid temperatures. Two valid cells. The temperatures can still be assigned to the wrong cells.**

tough-preflight runs 19 static checks on TOUGH3 simulation inputs before you start a job.
It is a Python command-line tool for engineers modeling subsurface flow and heat in geothermal,
CO₂ storage and nuclear-waste applications.

[Try the swapped records](#quick-start) · [Check a batch](#use-in-ci) · [See all 19 checks](#checks)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/checks-small-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/checks-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/checks-dark.svg">
  <img src="docs/checks.svg" alt="tough-preflight has 19 checks in five groups: structure, order, cross-references, name sequences and the EOS module. Nine are errors, which make the command exit 1; seven are warnings and three are notes. One warning, T042, runs only with --profile geothermal.">
</picture>

## Why it exists

TOUGH3, from Lawrence Berkeley National Laboratory, reads fixed-format text. A misplaced
record can be hard to spot in a file with thousands of cells. I built this independent checker
using [public manuals](#sources) and [synthetic examples](#examples). It can flag a mismatch
before you commit compute time to a run.

## What you can do with it

- **Check** an input file before a run, offline, without TOUGH3 or its license.
- **Stop** a batch job on a bad file: exit status 1 means errors, 2 an unreadable file and, with
  `--fail-on-skipped-order`, 3 an order check that could not run.
- **Find** the first INCON entry (initial conditions) out of grid order, with its line number
  (check T037). When [toughio](https://github.com/keurfonluu/toughio), the parser underneath,
  cannot parse a line, the error names that line too; other findings give no line number.

## What's new

INCON can hold two valid entries in the wrong order. Unless the file opts out with a START
record, the TOUGH3 user's guide requires INCON to list every cell "in exactly the same order as
they are listed in block ELEME", the grid's cell list; initial conditions "will be assigned to
elements according to their order, not the element name" (p. 46). tough-preflight checks that
order and reports the first entry out of place.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/assignment-small-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/assignment-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assignment-dark.svg">
  <img src="docs/assignment.svg" alt="In examples/swapped/INFILE the grid lists A11 1 then A11 2, but INCON lists A11 2 at 80 °C first and A11 1 at 15 °C second, so tough-preflight reports T037 at line 24. examples/ordered/INFILE holds the same two entries in grid order and has no findings.">
</picture>

The fix moves each whole entry, as in the [corrected example](examples/ordered/INFILE#L23-L27).
Changing only the names would pass the check but leave the temperatures in the wrong places.
What TOUGH3 does with the [swapped example](examples/swapped/INFILE#L23-L27) was not tested.

In several places where toughio 1.15.1 alone reads a file differently from the TOUGH2 guide,
such as a title that starts with START, the tool follows the guide
([How it reads a deck](#how-it-reads-a-deck)).

## What we found

- **On its eight example decks**, two that pass and six with deliberate mistakes, all 11 commands
  in the [Examples](#examples) table and the four under [Use in CI](#use-in-ci) give the exit
  statuses and findings listed. The tests run each one
  ([test_examples.py](tests/test_examples.py), [test_batch_order.py](tests/test_batch_order.py)).
- **Not tested:** no deck comes from the TOUGH3 distribution or was run in TOUGH3, and there
  are no results on real project files, so there is no detection rate.

## Quick start

You need Python 3.11 or newer and a clone of this repository. From its root:

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
tough-preflight validate examples/swapped/INFILE --eos EOS3
```

Installing needs the network, or a pip cache, once; the check runs offline. On Windows, the
first two lines are `py -m venv .venv` and `.venv\Scripts\activate`. The check prints this and
exits 1:

```text
ERROR T037: Without START, INCON must follow grid order. At position 1 (line 24), expected 'A11 1', found 'A11 2'.

1 finding(s): 1 error(s), 0 warning(s)
```

## Limits

- **No value or unit checks.** It checks structure, order, names and record counts, so a file
  with no findings can still fail in TOUGH3.
- **Mostly from the TOUGH2 guide.** Six of the seven checks on documented format, and the way
  the tool reads a file, cite the guide for TOUGH2, TOUGH3's predecessor; not all were re-checked
  against the TOUGH3 guide.
- **Tied to toughio 1.15.** The checks rely on how toughio 1.15 reads a deck, and the tool swaps
  four objects in a private toughio module while reading; newer releases were not tested. A
  line toughio cannot parse stops the check ([known limit 5](#known-limits)).

## Go deeper

- [Checks](#checks): all 19 checks and the basis of each.
- [How it reads a deck](#how-it-reads-a-deck), [Usage](#usage), [Known limits](#known-limits)
  and [Sources](#sources).
- [scripts/make_figures.py](scripts/make_figures.py) draws both figures.

## Full documentation

The rest of this page is the full reference.

## Use in CI

```sh
tough-preflight validate examples/ordered/INFILE --eos EOS3 --fail-on-skipped-order --json > findings.json
```

**Do you want to stop a batch when the tool cannot check the assignment?** With
`--fail-on-skipped-order` an unresolved positional check exits **3**. A demonstrated
input error still exits **1**. The JSON contains exactly the same findings with
or without the flag, so a caller can distinguish missing evidence from a bad deck.

| Try `tough-preflight validate` with `--eos EOS3 --fail-on-skipped-order` | Exit | Explanation |
|---|---:|---|
| `examples/ordered/INFILE` | 0 | Both complete records match grid order. |
| `examples/swapped/INFILE` | 1 | T037 identifies the first mismatch on line 24. |
| `examples/external-mesh/INFILE` | 3 | T031 says the grid is unavailable. The order is unknown. |
| `examples/external-mesh/INFILE --mesh examples/external-mesh/MESH` | 1 | With the grid, T033 identifies a missing element. |

The flag applies only to an inline `INCON` without `START`. A missing external grid
(T031), uncertain record boundaries (T036) or ambiguous element order (T038)
can prevent this comparison. Flexible ordering with `START` and inputs without
inline initial conditions are outside this check. Other warnings keep their
usual status. No files are changed.

Archive `findings.json` even when the step fails. Check warnings and notes before submitting
a run. If you see T031, supply the external grid with `--mesh`. If you already did, check
that the file contains readable ELEME records. A clean check cannot establish physical
validity, convergence or the contents of an external restart file.

For a different failure, [this deck](examples/dangling-references/INFILE) references
cell `A11 3` twice and assigns `CLAY1` to `A11 2` without defining it. The CLI reports
two T030 warnings and a T032 error. [Compare the references and material](examples/valid/INFILE)
in a consistent version.

## Usage

```text
tough-preflight validate DECK [--eos NAME] [--mesh FILE] [--profile geothermal] [--fail-on-skipped-order] [--json]
tough-preflight --version
```

- `--eos NAME`: the EOS module the deck is written for, such as EOS1, EOS3 or ECO2N; letter case
  does not matter. The tool does not work out the EOS from the deck. Without `--eos`, T041,
  T043 and T044 do not run, and T040 says so. In a deck without MULTI, T030 and T033 may then
  also miss INCON names that read as numbers, and T036 says so.
- `--mesh FILE`: a MESH file with ELEME and CONNE blocks, for decks that keep the grid in a
  separate file. Its elements and connections are added to the deck's before the
  cross-reference checks run. An empty file name is refused.
- `--profile geothermal`: also run T042 (see Checks).
- `--fail-on-skipped-order` exits 3 for an [unresolved positional check](#use-in-ci) when no error takes precedence.
- `--json`: print the findings as a JSON list, with `code`, `severity`, `message`, `location`
  and `suggestion` for each.

By default the status is 0 if there are no errors (warnings and notes do not count), 1 if there is at least
one error, 2 if the deck or the MESH file cannot be read or an option is wrong. When a file
cannot be read, the message names that file and says why. A file that toughio cannot parse
counts as one that cannot be read, even where TOUGH may read it (known limit 5).

## How it reads a deck

The checks see a deck as the TOUGH2 guide says TOUGH reads it, once toughio has parsed it: when
toughio 1.15.1 cannot parse a line, the tool stops with exit status 2 and reports no findings,
even where TOUGH may read the line (known limit 5). toughio parses the blocks; around it, in
memory only, so the file is never changed, the tool applies these rules (printed page numbers
of the TOUGH2 guide):

- The first record is always the title: "The first record must be a problem title of up to 80
  characters" (p. 19). A title that begins with a block keyword is still the title (see T010).
- A block starts where a record between blocks begins with its keyword, "typed in columns 1-5"
  (p. 19); of a keyword record, "only the first 5 characters are read" (p. 78). Records inside
  a block are data, so a rock named CONNE or ENDCY neither starts a block nor ends the deck.
  The guide prints the keywords in capitals and does not say whether TOUGH reads them in other
  letter cases; toughio 1.15 does not, and neither does this tool.
- "Data records beyond ENDCY (or ENDFI) will be ignored" (p. 19), so nothing after the first
  ENDCY or ENDFI is read.
- A record shorter than 80 columns is read as if padded with blanks: input has "up to 80
  characters per record", and "All TOUGH2 input is in fixed format" (p. 19). A blank numeric
  field reads as zero, as Fortran reads it.
- CONNE, GENER and INCON may end on a record with "+++" in columns 1-3, followed by other data,
  in place of the "ordinary" blank record: "TOUGH2 will accept this type of input" (p. 176).
  Only those three blocks end that way: "A blank record closes the ROCKS data block" (p. 162),
  and the ELEME data block (p. 172), so a record in ROCKS or ELEME that starts with +++, such
  as a rock type or an element named `+++01`, is data.
- An element's code name is EL and NE in format (A3, I2): "The first three characters are
  arbitrary, the last two characters must be numbers" (ELEME.1, p. 171; also CONNE.1, p. 172,
  GENER.1, p. 173, and INCON.1, p. 168). NE is read as Fortran reads an I2 field, with its
  blanks skipped, so `A11 1`, `A111 ` and `A1101` all have EL `A11` and NE 1. The tool reads
  each name from its record's own columns, in the deck and in the `--mesh` file: toughio
  1.15.1 strips the blanks from a name, which would make `A111 ` a different name. A name whose
  last two characters are not a number is compared as it is written. For names longer than
  five characters, see known limit 1.
- A record whose NSEQ field is above zero stands for NSEQ more: elements in ELEME (p. 171),
  connections in CONNE (p. 172), sinks and sources in GENER (p. 174; not for TYPE = DELV), and
  initial conditions in INCON (p. 168). The code number in the last two characters of each
  element name steps by NADD, or in CONNE by NAD1 for the first name and NAD2 for the second,
  each name by itself. Every element name that a record stands for is checked, except the ones
  that T035 says were not.
- INCON gives each element's primary variables in format 4E20.14, four to a record
  (pp. 168-169), and Fortran reads only as many fields as there are values. So only those
  fields must hold numbers: with three primary variables, columns 61-80 are not read, and text
  there does not count. The same holds for the default initial conditions in PARAM.4 and
  INDOM.2, both format 4E20.13 (pp. 167-168), when `--eos` gives the number of primary
  variables; without it, toughio 1.15.1 reads all four fields of their records (known limit
  5). Where `--eos` does not give the number of primary variables (see T043 and T044), MULTI's
  NK + 1, or NKIN + 1, gives the number of records in INCON, and only the first field of each
  record must be a number, because a module can have another number of primary variables (EOS9
  has one). Without MULTI either, an element's records run until one whose first field is not
  a number, so an INCON name that reads as a number, such as `12345`, is taken for primary
  variables; T036 says so (known limit 6).
- When MULTI sets NKIN, the "number of mass components in INCON data (default is NKIN = NK)"
  (p. 162), the initial conditions in PARAM, INDOM and INCON hold NKIN + 1 primary variables
  (pp. 162 and 167). toughio 1.15.1 reads NK + 1 there, so the tool reads INCON itself and has
  toughio read PARAM and INDOM with NKIN + 1.
- A rock type in ELEME, MA1 and MA2 in columns 16-20, is "the sequence number of the domain as
  entered in ROCKS" when "the first three characters are blanks and the last two characters
  are numbers", and otherwise a name (p. 172). The MESH file that TOUGH2 writes gives domain 1
  as `    1`, with a blank before the digit (p. 81, Figure 12); the tool reads a blank after the
  digit, as in `   1 `, the same way. So `    1` and `   01` are number 1, while `9    ` and
  `  123` are names. toughio 1.15.1 reads all four as numbers, so the tool reads the field
  itself (known limit 3).
- A negative NAD in ROCKS reads as zero: "if zero or negative, defaults will take effect", and
  only NAD ≥ 1 brings more records for that rock type (pp. 160-162). toughio 1.15.1 reads
  another record for any NAD but zero, so it is given a blank NAD instead.
- INDOM may come before ROCKS: "The data blocks between the first and last one can be provided
  in arbitrary order, except that block ELEME, if present, must precede block CONNE" (p. 19).
  toughio 1.15.1 adds each INDOM entry to the ROCKS entry of the same name, and fails when
  ROCKS comes later. No check uses INDOM's values, so toughio reads INDOM without adding them,
  and a name in INDOM that is not in ROCKS is not reported.

## Checks

There are 19 checks; one runs only on request. The table separates documented format
rules from the tool’s judgments. Rules cite the edition checked. The TOUGH3 review
covered the topics below, without revalidating every legacy format against that edition.

The last column gives the basis of each check: "Format" with the pages of the guide that define
what it checks (printed page numbers; the guides are listed under [Sources](#sources)), or
"Judgment call" for a choice made by this tool.

| ID | Severity | What it catches | Basis |
| --- | --- | --- | --- |
| T010 | WARNING | The title, the deck's first record, begins with a block keyword in capitals, such as `START OF A TEST` or `ROCKS----1----*`. TOUGH reads that line as the title; if the deck has no title line, the block it was meant to start is lost. See known limit 2. | Judgment call: the first record is always the title (TOUGH2 guide, pp. 19 and 160) |
| T011 | WARNING | The deck has no ROCKS block. | Judgment call |
| T012 | ERROR | The deck has no ENDCY or ENDFI record. | Format: TOUGH2 guide, pp. 19, 20 and 176 |
| T020 | ERROR | The CONNE block comes before the ELEME block. | Format: TOUGH2 guide, p. 19 |
| T021 | ERROR | START follows INCON. | TOUGH3 guide, pp. 45–46 |
| T030 | WARNING | A CONNE or GENER record, or an INCON record in a deck with START, names an element that is in neither ELEME nor the `--mesh` file. Reported once per name and block. | Judgment call: the TOUGH2 guide (pp. 168, 172-173) does not say what TOUGH does with such a record |
| T031 | WARNING | The deck has no ELEME block and no external elements are available, so T030, T032 and T033 did not run. | Judgment call |
| T032 | ERROR | An ELEME record names a rock type that is not in ROCKS, gives a rock type number that is not a position in ROCKS (numbers count from 1, the first entry in ROCKS), or leaves the rock type blank. See known limit 3. | Format: TOUGH2 guide, p. 172; for a blank rock type, TOUGH3 change notes, p. 163 and EOS addenda, p. 89 |
| T033 | ERROR | An INCON record in a deck without START names an element that is in neither ELEME nor the `--mesh` file. Reported once per name. When neither `--eos` nor MULTI gives the number of primary variables, an INCON name that reads as a number can go unchecked, and T036 says so (known limit 6). | Format: TOUGH2 guide, pp. 20 and 162 |
| T034 | ERROR | An ELEME record's NSEQ and NADD take its code numbers past 99. | Format: TOUGH2 guide, p. 171 |
| T035 | WARNING | A record with NSEQ above zero has a name that is not three characters and a two-digit code number, or its code numbers go below 0, or, outside ELEME, past 99. The tool checks the record's own name and, if the name has a code number, the names it stands for up to code number 99, or down to 0; it does not check the others. A CONNE record's two names are stepped each by itself, so where one stops, the other's names are still checked. | Judgment call |
| T036 | INFO | The deck has INCON records, and neither `--eos` (see T043 and T044) nor a MULTI block gives the number of primary variables, so INCON's records were told apart by whether their first field reads as a number. An INCON name that reads as a number, such as `12345`, is then taken for primary variables, and T030 and T033 do not check it. T037 skips positional comparison. Reported once. See known limit 6. | Judgment call |
| T037 | ERROR | Without START, inline INCON must list each element in grid order. Reports the first mismatch after expansion. Unknown names already fail T033. | TOUGH3 guide, pp. 45–46, 55 |
| T038 | INFO | Grid order cannot be established, for example with repeated element names or unsupported name generation. The message states why. | Scope limit |
| T040 | WARNING | No `--eos` was given, so T041, T043 and T044 did not run. | Judgment call |
| T041 | ERROR | The `--eos` name is not one of the modules on LBNL's TOUGH3 page: EOS1, EOS2, EOS3, EOS4, EOS5, EOS7, EOS7R, EOS7C, EOS7CA, EOS8, EOS9, EWASG, ECO2N, ECO2M and TMVOC, or EOS7C-ECBM, T2Well-ECO2N and EOS9nT, which the page names as licensed separately. ECO2N_V2, a module name in toughio 1.15.1's table, is accepted too. | Format: TOUGH3 page; toughio's table |
| T042 | WARNING | Opt-in, only with `--profile geothermal`: the `--eos` name is not EOS1, EOS2 or EWASG. | Judgment call |
| T043 | ERROR | An element in INCON is followed by fewer records of primary variables than they take at four to a record. There are NK + 1 of them, NK being the number of mass components: from the deck's MULTI block if it has one, otherwise the module's default (1 for EOS1; 2 for EOS2, EOS3, EOS4 and EOS5; 3 for EOS7, EOS8, EWASG, ECO2N and ECO2M; 5 for EOS7R); NKIN + 1 when MULTI sets NKIN. EOS9 has 1. | Format: TOUGH2 guide, Eq. 4, p. 11, and pp. 162 and 168-169, and the EOS guides (see "How T043 counts") |
| T044 | INFO | T043 did not run, because the EOS module has no documented number of primary variables in the sources used here (EOS7C, EOS7CA, TMVOC, EOS7C-ECBM, T2Well-ECO2N, EOS9nT, ECO2N_V2). Reported once, and only for decks with INCON records. | Judgment call |

What the guides say for T012, T020, T032, T033 and T034:

- **T012.** "The last record usually is ENDCY; alternatively, ENDFI may be used if no flow
  simulation is to be carried out" (p. 19). Table 5 lists ENDCY as the "last record" (p. 20),
  and ENDCY "closes the TOUGH2 input file and initiates the simulation" (p. 176). The guide
  does not say what TOUGH does with a deck that has neither.
- **T020.** "The data blocks between the first and last one can be provided in arbitrary order,
  except that block ELEME, if present, must precede block CONNE" (p. 19). T020 checks only
  that exception; no other order is checked.
- **T032.** A rock type is "a five-character material identifier corresponding to one of the
  reservoir domains as specified in block ROCKS", and "If the first three characters are
  blanks and the last two characters are numbers then they indicate the sequence number of the
  domain as entered in ROCKS" (TOUGH2 guide, p. 172; see How it reads a deck). For a blank rock
  type the [TOUGH3 ELEME description, p. 72](https://tough.lbl.gov/assets/files/Tough3/TOUGH3_Users_Guide_v2.pdf#page=79)
  still gives a first-domain default. Its [change notes, p. 163](https://tough.lbl.gov/assets/files/Tough3/TOUGH3_Users_Guide_v2.pdf#page=170)
  require an explicit material. The [EOS addenda, p. 89](https://tough.lbl.gov/assets/files/Tough3/TOUGH3_EOS.pdf#page=90)
  also describe a stop. T032 follows the stricter rule. No simulator version was run here.
- **T021, T033 and T037.** START must precede INCON. Without START, T033 checks
  membership and T037 compares the expanded list in order, including zero-volume
  elements. The first discrepancy carries the INCON.1 source line when available.
  A missing tail has no such line. A late START gets its own error. With START,
  unknown names still trigger T030.
- **Scope of the order check.** Only an inline INCON block and a single readable
  grid (inline or `--mesh`) are compared. An explicit empty block cannot cover
  a nonempty grid without START. A deck with no inline INCON may rely on external
  data, so T037 does not run. T031 flags an unavailable external grid and T036
  flags uncertain record boundaries. T038 covers ambiguous grids, incomplete
  expansions, MESHM, and unsupported MOMOP name settings. This tool handles the
  five-character convention, compares numeric suffixes as I2 and otherwise uses
  exact spelling. Automatic name generation and wider names need manual review
  ([TOUGH3 guide, §8.3](https://tough.lbl.gov/assets/files/Tough3/TOUGH3_Users_Guide_v2.pdf#page=95)).
  The same parsing limitations apply to all name-based checks.
- **T034.** For ELEME, "the maximum permissible code number NE + NSEQ *NADD is ≤ 99" (p. 171).

The judgment calls:

- **T010.** "The first record must be a problem title of up to 80 characters" (p. 19), and "If
  no title is desired, leave this record blank" (p. 160). A title may begin with any text, so
  one such as "START OF A TEST" is valid, and TOUGH reads that line as the title. A deck that
  has lost its title line looks the same; in it, TOUGH reads the keyword line as the title and
  skips the block that line was meant to start. T010 warns of that possibility.
- **T011.** ROCKS defines the rock types that ELEME refers to, but the guide does not say that
  every deck needs a ROCKS block. Table 5 (p. 20) does not mark ROCKS optional, but neither does
  it mark SELEC optional, which is "used with certain EOS-modules", and a deck that ends with
  ENDFI skips the flow simulation (p. 20). A deck with elements and no ROCKS also gets one T032,
  an error, for each element.
- **T030.** The guide describes each of these fields as an element's code name: "code name of
  the first element" in CONNE (p. 172), "code name of the element containing the sink/source"
  in GENER (p. 173), "code name of element" in INCON (p. 168). It does not say what TOUGH does
  with a name that is not in the grid: whether it stops, or skips the record and runs. If TOUGH
  skips it, the run goes ahead without that connection, sink or source, or initial condition,
  so the tool warns. INCON records in a deck without START are T033, where the format decides.
  Names are compared by their first three characters and the number in the last two, as the
  format (A3, I2) reads them (p. 171), so `A1101`, `A11 1` and `A111 ` are the same element;
  the guide does not say how TOUGH compares names.
- **T035.** The guide limits code numbers to 99 for ELEME only (p. 171), and gives no rule for
  stepping a name that is not three characters and a two-digit code number, such as the longer
  names toughio reads. Such a record draws a warning. The tool checks the names it can work
  out: the record's own, and, when its name has a code number, those whose code numbers stay
  within 0 to 99, so a sequence that runs past 99 is checked up to 99. It does not check the
  rest. In CONNE, NAD1 steps the first element's code number and NAD2 the second's (pp. 172-173),
  so each of the two names is stepped by itself: when the first runs past 99, the second's
  names are still checked, all of them if they stay within 0 to 99. A blank NADD is read as
  zero, as Fortran reads a blank field, so the record's names repeat.
- **T036.** How many records of primary variables follow an INCON.1 record depends on the
  number of primary variables (pp. 168-169), which the tool takes from `--eos` or MULTI. Without
  it, the guide gives no other way to tell where one element's records end, so the tool takes
  them to run until a record whose first field is not a number, and says that a name may have
  been missed.
- **T031, T036, T038, T040 and T044** report a check that did not run, or did not run in full, not a
  fault in the deck.
- **T042** carries a geothermal assumption: it treats EOS1, EOS2 and EWASG as the expected
  modules. TOUGH3 is also used for CO2 storage, vadose-zone and waste studies, where other
  modules are the right choice, so T042 is off unless you pass `--profile geothermal`.

T041 also accepts the three modules that the TOUGH3 page names as licensed separately, outside
its module table, and ECO2N_V2, which toughio 1.15.1's table of EOS modules lists but the page
does not. No guide for ECO2N_V2 was checked for this release, so T043 does not judge its INCON
records, and T044 says so.

How T043 counts: each element in INCON has an INCON.1 record, then its primary variables in
format 4E20.14, four to a record (TOUGH2 guide, pp. 168-169); "When more than four primary
variables are used more than one line (record) must be provided" (p. 167). There are NK + 1 of
them (Eq. 4, p. 11), or NKIN + 1 when MULTI sets NKIN (pp. 162 and 167). The EOS addenda give
one use of NKIN: an EOS7R run (NK = 5) started from EOS7 data, with NKIN = NK - 2, where
"initialization will be made from only four EOS7-style variables" (Table 9, p. 80). A blank
field reads as zero, so a record that shows fewer numbers than there are variables still gives
them all: T043 counts records, not values. The record after INCON.1 is always one of them, even
when blank, except that the tool takes a blank record followed by a block keyword, or by the
end of the deck, as the one that closes the block (p. 169). Setting NEQ = NK in MULTI, which
leaves out the energy balance, does not change the count: the last primary variable must then
be temperature, and it is still given (TOUGH2 guide, pp. 15-16; EOS addenda, p. 33). A deck
without MULTI runs with the module's defaults (TOUGH2 guide, p. 162), so T043 then uses the
default NK from the module's summary table. EOS9 has a single primary variable, water pressure
or water saturation (EOS addenda, Table 10, p. 109).

## What it does not do

- No value-range checks: porosity, permeability, volumes, rates and times are not compared with
  any range.
- No EOS-dependent meaning of initial conditions: T043 counts the records of primary variables
  but does not interpret them for the EOS.
- No simulator run: a deck with no findings can still fail, or give wrong results, in TOUGH3.
- No checks of the blocks and fields that the checks above do not use: GENER rates, TIMES and
  SOLVR, for example. toughio still parses every block it knows other than INCON, which the
  tool reads itself. A record that toughio cannot parse, in any of those blocks, stops the tool
  with exit status 2: one that is malformed, such as a TIMES record with text where a number
  belongs, and also one that TOUGH may accept but toughio does not read (known limit 5).

## Known limits

The first two were noted in the code of the private prototype this tool was extracted from, at
its commit 6f5426e, which is not in this repository. The others were found while preparing this
release.

1. **Names of more than five characters.** The guide's element names are five characters,
   (A3, I2) (p. 171). toughio 1.15.1 also reads names of six to nine characters: it takes the
   length from the first name it reads in a file, five characters, or more while the ones after
   the fifth are digits, and reads every name in that file at that length. The tool reads names
   at that length, file by file, and INCON's names at the length of the deck's ELEME names, or
   else the `--mesh` file's. A name of any length but five is compared as it is written, so
   names of different lengths never match: if a deck and its `--mesh` file use names of
   different lengths, T030 and T033 report the deck's names as not in the grid.
2. **Titles that start with a block keyword in capitals.** The first record of a deck is its
   title (TOUGH2 guide, p. 19), but toughio 1.15.1 reads a first line that starts with a block
   keyword in capitals as that block. The tool therefore gives toughio a blank line in its place
   and keeps the title itself. It cannot tell a title such as "START OF A TEST" from a START
   record in a deck whose title line is missing, so it reports T010, a warning, for both.
3. **Rock types.** A rock type in ELEME is a number only by the guide's rule (p. 172): three
   blanks, then two digits, or one digit and one blank in either order (see How it reads a
   deck). toughio 1.15.1 reads any field that holds one whole number, such as `9    ` or
   `  123`, as a number, so the tool reads columns 16-20 itself, in the deck and in the
   `--mesh` file. A name is compared with the names in ROCKS without its leading and trailing
   blanks, as toughio keeps those names, so ` SOIL` and `SOIL ` count as the same; the guide
   does not say how TOUGH compares them.
4. **Repeated blocks.** toughio 1.15.1 reads only the first block of each keyword, and so does
   the tool. If a deck has two GENER blocks, for example, the second is not checked, and a
   record in it that begins with a block keyword is taken for one.
5. **Input that toughio cannot read.** toughio 1.15.1 fails on some input that the guide's
   formats allow. The tool then stops with exit status 2, names the line that toughio could not
   parse, and reports no findings. Known cases, in the numeric fields of every block but INCON,
   which the tool reads itself: a number whose exponent is written with a capital D, such as
   `1.0D-12`, or with a sign and no letter, such as `1.0-12`, and a number with blanks inside
   it, such as `0. 1`. The guide gives these fields Fortran formats, such as 7E10.4 in ROCKS.1
   (p. 160) and 6E10.4 in ELEME.1 (p. 171), and a Fortran program reading with those formats
   accepts such numbers by default, so TOUGH may too; the guide does not say. Reading them here
   would mean reading every numeric field by its format, which the tool does not do. Another
   known case: text in the fields of PARAM.4 or INDOM.2 that hold no value, such as columns
   61-80 when there are three primary variables, when `--eos` does not give that number. Those
   records hold one value for each primary variable, four to a record (pp. 167-168), and Fortran
   reads only the fields that hold them, but toughio parses all four fields of each record and
   can fail on such text; with `--eos`, the tool has it read only the fields that hold values
   (see How it reads a deck). Two other cases that toughio cannot read, a negative NAD and
   INDOM before ROCKS, are read (see How it reads a deck).
6. **INCON names that read as numbers.** An INCON.1 record names an element, and the records
   after it give its primary variables, four to a record (pp. 168-169), so how many records
   follow depends on the number of primary variables. When neither `--eos` (see T043 and T044)
   nor MULTI gives that number, the tool takes an element's records to run until one whose
   first field is not a number. A record for an element whose name reads as a number, such as
   `12345`, which is EL `123` and NE 45, is then taken for primary variables, and T030 and T033
   do not check its name. T036 says so for each deck read this way that has INCON records; the
   guide gives no other way to tell such records apart.

## Sources

The TOUGH3 facts behind the checks come from these documents, all published by Lawrence
Berkeley National Laboratory. Page numbers are the printed ones.

- [**TOUGH3 User’s Guide**](https://tough.lbl.gov/assets/files/Tough3/TOUGH3_Users_Guide_v2.pdf),
  Version 1.0, LBNL-2001093, January 2018. Block order and assignment on pp. 45–46 and 55,
  ELEME on p. 72, name conventions in §8.3, material change on p. 163.
- **TOUGH3 page**: <https://tough.lbl.gov/software/tough3/>, the table under
  "Equation-of-State Modules", and the sentence after it that names EOS7C-ECBM, T2Well-ECO2N
  and EOS9nT as licensed separately. T041's list.
- **TOUGH2 guide**: K. Pruess, C. Oldenburg and G. Moridis,
  [*TOUGH2 User's Guide, Version 2.0*](https://tough.lbl.gov/assets/files/02/documentation/TOUGH2_V2_Users_Guide.pdf),
  LBNL-43134, 1999, revised September 2012. NK + 1 primary variables: Eq. 4, p. 11. NEQ = NK:
  pp. 15-16. Title record, keywords, records of up to 80 characters in fixed format, ENDCY and
  ENDFI, block order: p. 19, Table 5 on p. 20, and pp. 78, 160 and 176. ROCKS and NAD:
  pp. 160-162. START and INCON: pp. 19-21, 162 and 168-169. MULTI and NKIN: pp. 162 and 167.
  PARAM.4 and INDOM: pp. 167-168. ELEME names, sequences and rock types: pp. 171-172, and the
  MESH file of Figure 12, p. 81. CONNE and GENER names and sequences: pp. 172-174. Element code
  names in format (A3, I2): pp. 168 and 171-173. Blocks that end on "+++": pp. 169, 173 and
  176; ROCKS and ELEME end on a blank record: pp. 162 and 172.
- **EOS addenda**: *Some Equation of State Modules for TOUGH3*, listed as the TOUGH3 Addenda on
  the TOUGH3 page. Summary tables: EOS1 p. 3, EOS2 p. 26, EOS3 p. 34, EOS4 p. 48, EOS5 p. 61
  (its table is titled "Summary of EOS3"), EOS7 p. 69, EOS7R p. 80, EOS8 p. 99, EOS9 p. 109,
  EWASG p. 127. NKIN for EOS7R: Table 9, p. 80. Temperature in runs with NEQ = NK: p. 33. A
  blank rock type example in p. 89 and its Figure 3.
- **ECO2N guide**: K. Pruess, *ECO2N: A TOUGH2 Fluid Property Module for Mixtures of Water,
  NaCl, and CO2*, LBNL-57952, 2005. Table 1, p. 6.
- **ECO2M guide**: K. Pruess, *ECO2M: A TOUGH2 Fluid Property Module for Mixtures of Water,
  NaCl, and CO2, Including Super- and Sub-Critical Conditions, and Phase Change Between Liquid
  and Gaseous CO2*, LBNL-4590E, 2011, updated 2013. Default parameters: p. 6. Primary
  variables: Table 2, p. 7.

## Examples

`examples/` holds two passing decks and six decks with mistakes, each in its
own folder as `INFILE`; `external-mesh/` also has a `MESH` file. They are short on purpose and
have not been run in TOUGH3.

- `ordered/` and `swapped/` show the same two temperatures in the right and wrong order.
- `valid/`: a two-cell soil column for EOS3 (water and air), with one rock type, a water source
  in cell A11 1 and initial conditions for both cells.
- `missing-terminator/`: the same deck without its ENDCY record.
- `conne-before-eleme/`: the CONNE block placed above ELEME.
- `dangling-references/`: CONNE and GENER name cell A11 3, which is not defined, and A11 2 uses
  rock type CLAY1, which is not in ROCKS.
- `incon-count/`: in INCON, A11 1 is followed directly by A11 2, with no record of primary
  variables; EOS3 takes one.
- `external-mesh/`: ELEME and CONNE are in `MESH`; INCON also names A11 3, which is not in
  `MESH`, and the deck has no START.

`tests/test_examples.py` runs every command in this table, and the Quick start command, and
fails if the exit status or the findings differ from what this file says.

| Command | Exit | Findings |
| --- | --- | --- |
| `tough-preflight validate examples/valid/INFILE --eos EOS3` | 0 | none |
| `tough-preflight validate examples/valid/INFILE` | 0 | T040 |
| `tough-preflight validate examples/valid/INFILE --eos EOS3 --profile geothermal` | 0 | T042 |
| `tough-preflight validate examples/missing-terminator/INFILE --eos EOS3` | 1 | T012 |
| `tough-preflight validate examples/swapped/INFILE --eos EOS3` | 1 | T037 |
| `tough-preflight validate examples/ordered/INFILE --eos EOS3` | 0 | none |
| `tough-preflight validate examples/conne-before-eleme/INFILE --eos EOS3` | 1 | T020 |
| `tough-preflight validate examples/dangling-references/INFILE --eos EOS3` | 1 | T030, T030, T032 |
| `tough-preflight validate examples/incon-count/INFILE --eos EOS3` | 1 | T043 |
| `tough-preflight validate examples/external-mesh/INFILE --eos EOS3` | 0 | T031 |
| `tough-preflight validate examples/external-mesh/INFILE --eos EOS3 --mesh examples/external-mesh/MESH` | 1 | T033 |

## Adding a missing terminator

`tough_preflight.repair.repair_terminator(in_path, out_path)` writes a copy of a deck with an
ENDCY record appended when the deck has neither ENDCY nor ENDFI, and returns `True`. Otherwise
it writes an unchanged copy, byte for byte, and returns `False`. It reads the deck as `validate`
does, so a title or a rock named ENDCY does not count as one. It never changes the input file:
it raises `ValueError` if `out_path` is the input file, through a symbolic or hard link too, and
`tough_preflight.adapter.LoadError` if the deck cannot be read. It is a Python function only;
the command line does not expose it.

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
ruff format --check .
pytest
```

The CI workflow (`.github/workflows/ci.yml`) runs `ruff check`, `ruff format --check` and
`pytest` on Python 3.11, 3.12, 3.13 and 3.14.

## Where it came from

Extracted in December 2026 from a private prototype, at its commit 6f5426e, which is not in
this repository. The history of this repository starts at the extraction.

We generated the original example decks with `toughio.write_input` (toughio 1.15.1)
and trimmed the trailing blanks. In `conne-before-eleme/` we then moved CONNE above ELEME.
In `incon-count/` we removed the record of primary variables for A11 1. The ordered and
swapped examples use distinct temperatures and differ in the order of the two complete
initial-condition entries. No example comes from the TOUGH3 distribution.

## How it was built

AI coding agents implemented the author's rules, and a second model reviewed the work.
The checker uses toughio for parsing. The diagnostics include a second pass over
the original fixed-width records. That pass preserves details such as duplicate
entries and source line numbers. The [checks](#checks) identify which decisions
come from the manual and which are engineering judgments.

## License

TOUGH3 is developed by Lawrence Berkeley National Laboratory. This independent project has no LBNL affiliation or endorsement.

BSD 3-Clause; see [LICENSE](LICENSE). tough-preflight is an independent project, not affiliated
with the developers of TOUGH3 or toughio.
