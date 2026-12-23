# WP-2367 — A value out of its sub-field columns is refused

Milestone: unscheduled · Status: ⬜
Track: The formats a lab still has
Depends on: 2353 (the uniform-width rule, `base.out_of_columns`)
Priority: P3 2026-12-10 — no real file is known to write a value across a column boundary in either grammar, so no pattern or model is known to read wrong; the change brings two readers into line with their siblings' refusal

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

- [ ] Measure first: run a per-boundary gate over every vendored `.EXP`, `.prm` and `STD` bank
      (`tests/data/`) and the local corpus, and record what it would refuse.
- [ ] `STD`: a failing test with synthetic numbers at `(I2,F6.0)`, then the refusal.
- [ ] Project records: the same, or a written reason in `_num`'s docstring if the
      measurement shows real files that a gate would refuse.
- [ ] `src/rietx/io/CLAUDE.md`'s `gsas` row and § Project readers; `python -m tests.reader_output`.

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
