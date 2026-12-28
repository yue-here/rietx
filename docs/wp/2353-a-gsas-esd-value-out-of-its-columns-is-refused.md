# WP-2353 — A GSAS `ESD` value out of its columns is refused

Milestone: unscheduled · Status: ✅ 2026-12-22 — a GSAS `ESD` or `TIME_MAP` value written across its field boundary is refused, naming both readings
Track: The formats a lab still has
Depends on: 2338 soft (the HRPT reader's `_row` rule, PR #2092, is the one to match)

## Goal

A GSAS `ESD` record whose value crosses an 8-character column boundary without ending on one
is refused, naming the file, the line and the characters, as the PSI HRPT reader refuses the
same shape. A value that fills its field and fuses with its neighbour still reads.

## Context

`io/formats/gsas.py` `_esd_fields` reads an `ESD` record positionally: ten fields of
`ESD_FIELD_CHARS` = 8 characters. That is right for a value that fills its field, such as
`298.5101641.3` in `11BM_LaB6.raw` (two values, each 8 characters, no space). It is silently
wrong for a value written out of its columns: `1234.5678` straddling a boundary reads as two
numbers, `1234.56` and `78`, and nothing fires.

The maintainer ruled on 2026-12-08, on WP-2338's three HRPT shapes: "Go with your lean". So
the HRPT reader keeps its refusal of a value out of its columns, and the brief's follow-up is
this WP: the `ESD` reader's column read becomes a refusal in the same shape, under Rule 5
*Convention* (a convention found wrong is changed everywhere).

The HRPT reader's test (`fullprof_ins8._row` on branch `wp2338-the-psi-hrpt-pattern-reads`):
a whitespace token that crosses a column boundary must end on one. A token that ends on a
boundary is two values filling their fields and fused. A token that ends inside a later column
is a value out of its columns, and the row is refused. Reuse that rule rather than writing a
second one; if both readers need it, it moves to `io/formats/base.py`.

Ambiguity kind (Rule 1): an input that leaves a choice open, placed by the maintainer as a
refusal. No `_audit` row: the rule is the format's arithmetic, with no threshold.

## Non-goals

- `STD` records (`(10(I2,F6.0))`) and FXYE/FXY, which are free-format.
- Any change to how a full-width fused value reads.

## Tasks

- [x] A failing test first: an `ESD` bank with `1234.5678` across a boundary is refused naming
      the file, the line and the characters; `test_an_esd_intensity_that_fills_its_field_keeps_its_own_number`
      still passes.
- [x] The refusal in `_esd_fields`, sharing the HRPT reader's rule once PR #2092 has merged.
      The rule moved to `base.out_of_columns`; the `TIME_MAP` step table, `(10I8)` at the
      same width in the same module, takes it too.
- [x] `src/rietx/io/CLAUDE.md`'s `gsas` row and `docs/docs/reference/pattern-files.md` say an
      out-of-column value is refused.
- [x] `python -m tests.reader_output` (no reader output should move on any shipped file).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_readers_robust.py -n auto --dist loadgroup
```

## References

- WP-2338 (the HRPT reader and the ruling); WP-1047 (the `ESD` positional read); Rule 5
  *Convention*.

## Handover log

- **2026-12-22** — PR #2165 taken over from a closed shift (ghostshift runner) and brought up
  to date with `main`. A GSAS `ESD` record with one value written across two of its fields is
  now refused, where it used to give two wrong data points without a word. Nothing else that
  opened before stops opening. The WP closes with this PR.
  - *Still needed.* The defect reproduces on `main` `bd170509d`. A bank at (100, σ 10) whose
    second record starts `     1.5 1234.5678` reads its sixth point as intensity 1.5 with
    σ 1234.56 and its seventh as intensity 78 with σ 100. The PR's `ESD` test, run on that
    tree, fails because nothing is raised.
  - *Rulings.* Yue, 2026-12-08: "Go with your lean", recorded that day in `docs/rulings.md`
    (`dc48b2265`) as "The GSAS `ESD` reader's silent read of a value out of its columns
    becomes a refusal in the same shape (Rule 5, *Convention*)". The register dropped the
    entry on 2026-12-22 (`d84440181`) because this WP holds it. So the 2026-12-22 trigger,
    which keeps a refusal of a file `main` reads today with Yue, is answered. Mike,
    2026-12-10, on the PR: "confirm. Keep the `TIME_MAP` half".
  - *Corrected.* A `TIME_MAP` value out of its columns was never misread. Mike shifted every
    pair of tokens in a two-triple map (1332 records) and `main` refused each of the 696 that
    crossed a boundary, 593 as "not a number" and 103 under the count check. The 103 now get
    the message that names the characters. So that half changes a message and not what loads.
  - *Conflicts.* The two import blocks take both sides. The `gsas` row of
    `src/rietx/io/CLAUDE.md` keeps `main`'s rewrite. The new rule is one sentence there, paid
    for by dropping what the five refused bintypes hold, which `_NON_ANGLE_BINTYPES` states.
  - *Siblings.* No fixed-width pattern reader has landed since. `STD` and the GSAS project
    records stay with WP-2367.
  - *Measured.* Fast suite on `732724c9e` (this branch merged with `main` `bd170509d`), `[dev]` venv,
    darwin arm64, Python 3.12.10: 19623 passed, 590 skipped, 31 xfailed. `test_readers.py`,
    `test_readers_robust.py` and `test_tof_axis.py`, slow rows included: 695 passed, 1 skipped.
    Both new tests fail on `main`. `tests.reader_output` exits 0. CI's lint steps are clean.
    `/code-review` was not run again: the merge changed two import blocks and a rulebook line.
  - Next: WP-2367's measurement.

- **2026-12-10** — PR #2165 (ghostshift runner). A GSAS `ESD` record holding a value written
  across one of its 8-character field boundaries is now refused. Before, it was read silently
  as two wrong numbers. The refusal names the file, the record, the characters and both
  readings. A value that fills its field and touches its neighbour still reads, as real APS
  11-BM files need. The same rule now guards the `TIME_MAP` step table, the flight-time axis of
  a time-of-flight bank, which has the same field width. No shipped file reads differently.
  - *Done.* The HRPT reader's test moved to `io/formats/base.py` `out_of_columns(text, width)`,
    returning the token, its span, the first boundary it crosses and its characters in each
    field. `fullprof_ins8._row`, `gsas._esd_fields` and `gsas._time_map_axis` call it; the two
    GSAS callers raise through `gsas._refuse_out_of_columns`, **after** the record's fields
    parse, so a record that is not numbers keeps its "not a number" message. The HRPT message
    is unchanged. Tests: `test_an_esd_value_out_of_its_columns_is_refused_by_name`
    (`test_readers.py`), `test_a_time_map_value_out_of_its_columns_is_refused_by_name`
    (`test_tof_axis.py`).
  - *Siblings.* `instrument_tof.py` has its own per-boundary gate (WP-2146), so nothing changed
    there. `STD` (`(I2,F6.0)`, a non-goal here) and the GSAS project records
    (`projects/gsas._num`, a stated blind spot) have fields of different widths, which
    `out_of_columns` cannot test. They are filed as WP-2367 on the blind check's pick. The
    code review found the `STD` case: `' 1234567'` reads as counter 1 and value 234567.
  - *Settled, blind-checked* (`decision-check`, given evidence and options without the picks).
    1. The message names both readings ("Read by column it is 1234.56 and 78. Read by
       whitespace it is 1234.5678."). Checker: the same, clear, on Rule 1's "naming what each
       setting implies". Settled by Claude under the 2026-11-22 delegation of reader-output
       changes. 2. The record is located as "data record N of the ESD bank", as the sibling
       non-number refusal does, rather than as a file line number. Checker: the same, lean;
       a file line number would mean changing three messages at once (Rule 5 *Convention*).
       3. The `TIME_MAP` table takes the rule (Rule 5 *Convention*; a reported defect's
       siblings are fixed). Checker: the same on substance, but the 2026-12-09 trigger holds
       (time-of-flight calls go to Mike), a fact the author missed, so the pick is the
       checker's: included, **for Mike to confirm on #1075**. Dropping it is one revert of the
       call and its test. 4. `_num` and `STD`: author's pick was a stated limit; the checker
       picked a separate WP (Rule 5 rules out leaving it), a fact-based difference, so
       WP-2367 is filed.
  - *Measured.* `.venv/bin/python -m tests.reader_output`: exit 0, unchanged against the
    merge-base `9b4230466`. The review scanned 25 GSAS-like files under `tests/data` and
    `~/rietx-local-data` (the ISIS HRPD `.gss` included): the check refuses none.
    Fast suite (`-m "not slow"`, `[dev]` venv, darwin arm64, Python 3.12.10): 17596 passed, 497 skipped, 31 xfailed; the two added tests cost under 0.01 s each. Acceptance (`test_readers.py`, `test_readers_robust.py`, plus `test_tof_axis.py`): 661 passed, 1 skipped. Vale as CI runs it: 0 errors, none of its warnings on a changed line.
  - *Generality.* No `_audit` row and no heuristic the table cannot see: the rule is the
    format's arithmetic, with no threshold. The judge was not dispatched.
  - *Review.* `/code-review high --fix` found three. Fixed: the column check ran before the
    field parse, so a non-numeric record (a `BANK` line read as a table row) got the wrong
    message; the column reading printed whole fields instead of the token's characters.
    Filed: the `STD` case, as WP-2367.
  - Next: Mike confirms or drops the `TIME_MAP` half; then merge. WP-2367 is the follow-up.

- **2026-12-08** — filed from the maintainer's ruling on WP-2338's brief (rulings PR, ghostshift
  runner). No open WP owns the GSAS `ESD` reader: WP-1047 and WP-2032 are closed, WP-2328 is a
  time-of-flight fit WP, and WP-2338 is the HRPT reader's own. Checked against `main`
  `1adfa04ab`. Next: the failing test.
