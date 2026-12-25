# WP-2367 — A value out of its sub-field columns is refused

Milestone: unscheduled · Status: ✅ 2026-12-25 — no real file holds one, so both readers keep their reading and state the blind spot
Track: The formats a lab still has
Depends on: 2353 (the uniform-width rule, `base.out_of_columns`)

## Goal

The GSAS `STD` record and the GSAS project records (`.EXP`, `.prm`) refuse a value written
across a field boundary, as the `ESD` record, the `TIME_MAP` table and the PSI HRPT reader
do, or each records with evidence why it cannot.

## Context

WP-2353 moved the HRPT reader's column rule to `io/formats/base.py` `out_of_columns(text,
width)`: a whitespace token that crosses a field boundary must end on one. A token ending on a
boundary is two full-width values fused. A token ending inside a later field is a value out of
its columns, read by column as two numbers (`1234.5678` is 1234.56 and 78) and refused. That
function assumes every field has one width. Two readers have fields of different widths, and
both still read such a value silently:

- **`STD`** (`io/formats/gsas.py` `_std_fields`), `(10(I2,F6.0))`: each 8-character field is a
  2-character counter number then a 6-character value. A 2-digit counter legitimately fuses
  with the full-width value before it, so the width-8 test does not apply. Found by WP-2353's
  code review: a field `' 1234567'` (an `F8.0` value under an `STD` flag) reads as counter 1
  and value 234567, with nothing reported. The test would have to run at the sub-field
  boundaries (2 and 8 within each field).
- **GSAS project records** (`io/projects/gsas.py` `_num`, called with each record's own
  column map; flag columns sit between fields). Its docstring states the blind spot: "a
  number that spills across a field boundary and leaves two readable halves". Practice
  (FORTRAN reads blanks in a numeric field as null) makes mixed alignment legal input, so a
  stricter gate could refuse real files.
- **`io/instrument_tof.py`** already has its own per-boundary gate (§ Column overrun in its
  docstring) and is the model to reuse: a boundary is judged by whether the right span holds
  a blank.

Ambiguity kind (Rule 1): an input that leaves a choice open. A refusal of a file `main` reads
today goes to Yue (`docs/rulings.md` § Triggers, 2026-12-22), and both cases here are read
today. A time-of-flight `.prm` part goes to Mike (2026-12-09). No `_audit` row: the rule is the format's arithmetic.

## Non-goals

- `FXYE`/`FXY`, which are free-format.
- Any change to a full-width fused value's reading.

## Tasks

- [x] Measure first: run a per-boundary gate over every vendored `.EXP`, `.prm` and `STD` bank
      (`tests/data/`) and the local corpus, and record what it would refuse.
- [x] `STD`: no refusal; the blind spot is in `_std_fields`' docstring and the manual.
- [x] Project records: no refusal; `_num`'s docstring already states the blind spot.
- [x] `python -m tests.reader_output`. `src/rietx/io/CLAUDE.md`'s `gsas` row still says "not yet `STD`,
      WP-2367"; the wording is left to the reviewer.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_readers_robust.py tests/test_projects_gsas.py tests/test_gsas_prm.py -n auto --dist loadgroup
```

## References

- WP-2353 (the uniform-width rule and its blind check); WP-2338 (the HRPT rule); WP-2146
  (`instrument_tof`'s overrun gate); Rule 5 *Convention*.

## Handover log

- **2026-12-10** — filed by WP-2353's handover (ghostshift runner). No open WP owns either
  reader's column rule (grep over `docs/wp/` for `_num`, `STD record`, `(I2,F6.0)` and "out
  of its columns" found only WP-2353). The blind decision check on WP-2353 picked a separate
  WP over a stated limit: Rule 5 *Convention* rules out leaving it, and a different grammar
  with a refusal that could hit real project files needs its own measurement. Checked against
  `origin/main` `9b4230466`. Next: the measurement task.
- **2026-12-25** — Measured, and closed with no change to what either reader accepts (ghostshift runner).
  - *Count.* A per-boundary gate (`instrument_tof`'s rule, run on the columns each reader takes) over every
    distinct GSAS file in `tests/data/`, `src/rietx/data/` and the local data root: 1 `.EXP`, 10 instrument
    files and 2 `STD` banks, with 485 record fields and 8155 `STD` fields. The local data root on this
    machine holds no GSAS record file. Then 17 more distinct files from GSAS-II's tutorial repository
    (commit `a92182063`): 4 `.EXP`, 9 instrument files, 4 `STD` banks. **No value crosses a boundary in any
    field read by column.** One real `.prm` (`11BM_LaB6_cBN_mg2044.prm`) writes its profile coefficients with
    labels across the 15-column fields. The reader takes those by token and reads them right, so a gate on
    that record would refuse a good file. Not measured: the maintainer's Mac, and any other corpus.
  - *What happens today*, on `FAP.EXP`'s cell record. One column right: the next field holds `4 9.371724`,
    refused naming the record, the columns and the text. One column left: read correctly. Too wide by two:
    read as b = 129.37 with nothing said. The two numbers fuse up to a boundary, so the gate would pass it
    too. On `STD`: ` 1234567` reads as 234567 with nothing said, and the gate passes it, because it is a
    legal `(I2,F6.0)` field. A digit of 2 to 9 spilling into the next counter number is reported by
    `PATTERN_INTENSITY_SCALED`; a 0 or a 1 is silent.
  - *Practice.* GSAS-II slices the same columns and checks nothing (`GSASII/imports/G2pwd_fxye.py`
    `GetSTDdata`, `G2phase.py` `ReadEXPPhase`, commit `ecf29b9f3`).
  - *Settled by Claude* under Rule 5 *Direction* (nothing is built before a case needs it) and *Convention*'s
    own exit (a departure names its reason in the WP): the readers stay as they are. The refusal would leave
    the worst case, a value too wide for its field, as silent as now. The blind check picked the same, as a
    lean, over refusing in both readers. One real file with a crossing value reopens it, and the refusal is
    then Yue's call (`docs/rulings.md` § Triggers, 2026-12-22).
  - *Corrected.* `reference/pattern-files.md` said a value across a boundary is refused without excepting
    `STD`. It now says what an `STD` record does.
