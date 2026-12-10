# WP-2353 — A GSAS `ESD` value out of its columns is refused

Milestone: unscheduled · Status: 🔄 2026-12-10 — claimed by @yue-here (ghostshift runner)
Track: The formats a lab still has
Depends on: 2338 soft (the HRPT reader's `_row` rule, PR #2092, is the one to match)
Priority: P3 2026-12-08 — no real file is known to write a value across a column boundary, so no pattern is known to read wrong; the change brings one reader into line with its sibling's refusal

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
*Convention* (a convention found wrong is changed everywhere). Recorded in `docs/rulings.md`
§ Names and stored files.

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
- [ ] `src/rietx/io/CLAUDE.md`'s `gsas` row and `docs/docs/reference/pattern-files.md` say an
      out-of-column value is refused.
- [ ] `python -m tests.reader_output` (no reader output should move on any shipped file).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_readers.py tests/test_readers_robust.py -n auto --dist loadgroup
```

## References

- WP-2338 (the HRPT reader and the ruling); WP-1047 (the `ESD` positional read); Rule 5
  *Convention*.

## Handover log

- **2026-12-08** — filed from the maintainer's ruling on WP-2338's brief (rulings PR, ghostshift
  runner). No open WP owns the GSAS `ESD` reader: WP-1047 and WP-2032 are closed, WP-2328 is a
  time-of-flight fit WP, and WP-2338 is the HRPT reader's own. Checked against `main`
  `1adfa04ab`. Next: the failing test.
