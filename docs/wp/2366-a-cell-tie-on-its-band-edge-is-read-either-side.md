# WP-2366 — A tied cell value on its band's edge is read alike on either side of its source

Milestone: unscheduled · Status: ✅ 2026-12-11 — a tied cell value exactly on its band's edge is read as its source on either side, compared in decimal on the printed numbers (PR #2166)
Track: What fires, and what stays silent
Depends on: —

## Goal

The CIF reader reads a symmetry-tied cell value exactly on the edge of its band the same way
whichever side of its source it lies. A value one printed unit below its source is read as the
source and reported, as one unit above already was.

## Context

Issue #2132 (mustachefeeling). `_correct_cell_ties` (`src/rietx/crystallography/cif.py`,
WP-2150) reads a tied entry as its source where the two printed numbers lie within half a last
digit of each, or within the parameter table's tolerance where that is wider. It compared in
binary floats. `abs(4.1575 - 4.1576)` is 1.0000000000065e-4, past the 1e-4 band, and
`abs(4.1577 - 4.1576)` is 9.99999999998e-5, inside it. So under `P m -3 m` with a = 4.1576, c
printed 4.1575 was left as written, with no diagnostic, and `ParameterTable` refused the phase.
c printed 4.1577 was read as 4.1576 with `CIF_CELL_TIE_CORRECTED`.

The coordinate counterpart, `_within_printed_rounding`, already compares in `Decimal`, and
`CIF_PRINTED_ROUNDING` counts the rounding tie as inside.

**The class, measured on `main` `643cc59fe`** (probe scripts in ghostshift scratch, not
committed). Every comparison at a band edge in the reader's correction paths:

| Edge | What it decides | Pairs read differently on the two sides |
|---|---|---|
| printed band, half a digit of each number | read as source, or left for the table to refuse | 5 575 of 20 000 random pairs one printed unit apart (28 %) |
| table band, 1e-5 relative | the same, where the table's band is wider | 9 776 of 20 000 pairs exactly 1e-5·a apart (49 %) |
| own rounding, half a digit of the entry | reported, or read quietly | 1 564 of 5 000 pairs exactly 5e-5 apart were reported (31 %) |
| the table's float test against the reader's | a value the reader leaves that the table builds | 1 of 200 000 random float pairs; one printable CIF pair found |
| fixed angle, `CIF_ANGLE_CORRECT_MAX_DEG` = 0.1° | snapped, or left for the table to refuse | none: 90 ± 0.1 and 120 ± 0.1 all snapped |
| fixed angle, `SYMMETRY_ANGLE_TOL_DEG` = 1e-3° | snapped and reported, or held quietly | none, and the reader uses the table's own test |
| U^ij print box (`_adp_within_print`) | projected, or left | none in 3 000 pairs at the edge; the solver allows 1e-9 of slack |

## Non-goals

- The parameter table's own float test (`symmetry.check_cell_ties`). It receives floats from
  project files and the API, which carry no printed digits.
- A bare integer's ±0.5 box in the cell (#1797's cell-tie paragraph), a different question.
- The magCIF print-box tolerances, which are WP-1918's and Mike's.

## Tasks

- [x] Compare the printed band, the table band and the own-rounding edge in decimal, on the
      printed numbers, and keep the table's own float test beside it so no value the table
      would build is left unsaid.
- [x] Tests that fail on `main`: the issue's case, a hexagonal b, a rhombohedral β, the table
      band, the own-rounding edge, the float-parity pair. Pin the fixed-angle limit, unchanged.
- [x] Settle the reader-output change with one blind `decision-check`.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_cell_ties.py
.venv/bin/python -m tests.reader_output
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2132; WP-2150 (the tie repair, issue #1669); WP-2037 (`CIF_PRINTED_ROUNDING`).

## Handover log

- **2026-12-11** — PR #2166 merged on 2026-12-10, and the WP closes. Every task was done
  in that PR, and nothing landed after it. This entry only closes the record (ghostshift
  runner, close-only batch, PR #NNNN).

- **2026-12-10** — A CIF whose symmetry-tied cell value sits exactly on the edge of the band
  the reader repairs within is now read the same way whichever side of its source it lies.
  Before, a cell edge printed one unit below its source was left as written and the fit could
  not start, while one unit above was repaired with a warning. The cause was a comparison in
  binary floats, and it had three siblings in the same function, all now compared in decimal
  on the printed numbers. The fixed-angle repair and the U^ij print box were measured and need
  no change.

  *Done.* `_correct_cell_ties` compares the printed band, the table's relative band, the
  own-rounding edge (reported or quiet) and the message's wording choice in `Decimal`, on the
  numbers as printed (`_token_of` keeps a printed number only where it parses to the value
  gemmi read). The table's own float test (`cell_tie_deviation`) stays beside the decimal
  one, so a value the table would build is never left unsaid. Tests in
  `tests/test_cell_ties.py`: 7 fail on `main` and pass here (the issue's case, a hexagonal b,
  a rhombohedral β, the table band, two own-rounding cases, the float-parity pair); 8
  fixed-angle cases pin both edges of that repair, passing on both trees.

  *Measured* on `main` `643cc59fe` (§ Context's table; probes in ghostshift scratch). After
  the fix: 0 of 20 000 printed-band pairs, 0 of 20 000 table-band pairs and 0 of 5 000
  own-rounding pairs split by side. The code review (`/code-review high --fix`) found
  nothing; it compared old and new decisions on 200 000 random printed pairs and they differ
  on 68, every one exactly on a band edge, and gemmi's parse never disagreed with `float()`
  on 200 000 cell strings.

  *Reader output.* `tests.reader_output` exits 0: the standard fit's text is unchanged. The
  same `CIF_CELL_TIE_CORRECTED` text now fires on a file at a band edge where it did not,
  and stops firing on a file exactly its own rounding away. Settled under the 2026-11-22
  delegation with one blind `decision-check`: it picked as the author did on all four calls
  (read the edge as the source and report it; read the own-rounding edge quietly; keep the
  table's float test beside the decimal one; leave the fixed-angle comparison in floats and
  pin it), called nothing junk and found no trigger. Its C4 pick added the inner 1e-3° edge
  to the pin, since a decimal test there would leave 90.001 for the table to refuse.

  *Generality.* Not dispatched: the branch does not touch `_audit.py`, and the only new
  condition is the table's existing tolerance, read through its own function. The
  `CIF_CELL_TIE_CORRECTED` row's evidence still describes the behaviour.

  *Gates* ([dev], darwin/arm64, this worktree's venv): the fast selection, 17 611 passed, 497 skipped, 31 xfailed in one run (this branch adds 17 cases, 0.15 s); `tests/test_cell_ties.py` 51 passed; ruff clean. The full suite was not run: the change moves no measured number of a standard fit.

  Filed by this runner: no open WP owns the reader's cell-tie repair. WP-2150 is closed,
  WP-1918 holds the magCIF print box, and WP-2006's open rulings do not touch it.

  Next: review and merge PR #2166; this WP closes on merge.
