# WP-2412 — a parameter whose column is exactly zero takes no step

Milestone: unscheduled · Status: ✅ 2026-12-23 — a column of exact zeros takes no step (PR #2529)
Track: What fires, and what stays silent
Depends on: —

## Goal

A free parameter that the residual does not depend on at the current point stays where it is
until it matters. The answer a fit reaches then no longer turns on rounding through that
parameter.

## Context

**Source.** WP-2018's repair of the 2026-12-21 nightly (handover entry of 2026-12-22), by a
ghostshift runner. The strict xfail in `tests/test_seed_invariance.py` held on macOS and
passed on Linux.

**What was measured** (macOS arm64, `[dev]`, 1.15.0.dev0; the CPD corundum pattern under
`qpa_plan()` with a `RoughnessPitschke` block). With the roughness strength c at 0, R ≡ 1 and
the column of its partner τ is exactly zero. `optimize/lm.py::_solve_step` gives that column
a scale of 1 and keeps it in the matrix. The fit has a second nearly singular direction, whose
eigenvalue (about 2e-12 of the largest) sits at the eigenvalue cut (`_EIGEN_CUT_PER_ROW`).
When rounding keeps that direction, its eigenvector carries about 1e-6 of τ. The bounded solve
then moves τ onto 0 or 0.3. In one captured call the τ step was 0.25, and it was 1e-17 with
τ's column of the reduced factor set to zero. `_solve_step`'s docstring says the step in a discarded
direction is zero, which holds only where the two directions do not mix.

**What it did.** Rounding-level changes of one start sent the fit to either of two answers,
0.8 plain esd apart in Al Biso: 37 times to one and 36 to the other. With exactly-zero columns
taken out of the solve (a monkeypatch), 15 of 15 reached one answer.

**The tier of each rule this WP adds.** Tier 1, first kind: a column of exact zeros carries no
information about its parameter, so no step along it is supported. No threshold is involved.

**Not covered here.** A column that is small and not zero, which WP-1955 and WP-1953 treated (both
closed).

## Tasks

- [x] Measure the reach: on the acceptance protocols, which stages meet an exactly-zero free
      column, and which answers move when it takes no step. No default fit moves by more than
      0.007 plain esd. The 2026-12-23 entry has the table
- [x] Take exactly-zero columns out of `_solve_step`, and read `_solve_constrained_step`,
      `_block_step` and the projected CG for the same case. The first covers the projected CG,
      which it calls. The other two needed the same rule, with one exception: a parameter that a
      row of the inequalities reaches moves as far as the row asks
- [x] The curvature rescue (`_measured_curvature`, WP-1955) still sees such a coordinate at a
      would-be stop, where its curvature is held. One never held is no longer measured, and loses
      nothing: the entry says why
- [x] A test at the step solve: a zero column beside a direction at the cut takes a zero step
- [x] Read `ROUGHNESS_SEED`'s comment and its two `_audit` rows again. They quote CPD zincite's
      turned-over landing from c = 0 (WP-2002), which today is reached from τ = 0.3 alone

## Non-goals

Retuning the eigenvalue cut. A verdict or warning on a zero column.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_lm_solver.py tests/test_seed_invariance.py
```

## Handover log

### 2026-12-23 — A column of exact zeros takes no step, and no default fit moves

The solver no longer moves a parameter that the pattern does not depend on at the current point.
Before, rounding could move it, and in one fit that chose between two answers. No fit that rietx
runs by default changes by an amount a user could see. This entry is a ghostshift runner's.

*Built.* `optimize/lm.py`. `_solve_step` takes such a column out, solves the rest and returns
exactly zero for it, whatever λ is and on either side of the BVLS cut. `_solve_constrained_step`
does the same, unless a row of the inequalities reaches the parameter. Then the row is what the
parameter matters to: held still, it would stop a live parameter at the face they share, and the
fit would end there. So it moves as far as the row asks, and `_eigh_apart` keeps its axis out of
the other eigenvectors. `_block_step` leaves an unreached one out of both its blocks. Left in, it
made the free block singular at λ = 0, and each such step fell to the slower dense route.

*Practice.* MINPACK's pivoted QR puts a zero column last and sets its component to zero (read in
scipy's `src/minpack.c`). On 200 random problems with a nearly degenerate pair, scipy's `lm` left
the parameter exactly where it was every time. scipy's `trf` moved it in 108. GSAS-II drops such a
parameter from the solve and names it (`docs/practice.md`). `solver="trf"` in rietx is unchanged.

*The case is wider than this WP said.* At the step solve the old code moved the parameter by up to
0.25 with the weak direction's eigenvalue anywhere from 4e-12 to 1e-9 of the largest, on 59 or 60
of 60 random problems. The direction need not sit at the cut. It has to be kept, and its step has to
be long.

*Measured* (Windows x86-64, `[dev]`, compiled tier on, rietx 1.15.0.dev0 at `94414e223`,
whose solver arithmetic is the final one, three to four workers beside other sessions). Every solve in the acceptance files (indexing apart), the seed, start and
window invariance files, `test_held_phase.py` and `test_planted_series.py` was recorded under both
step solvers, and so was every fast-suite test that met one. A solve that meets no such column runs the same arithmetic as before.

| Where a stage met one | Columns | Largest old step | Largest move in the answer |
|---|---|---|---|
| Acridine, first stage | a hump's position and width while its height is 0 | 8e-16 | none, to every digit |
| Synthetic ramps with a phase that vanishes | that phase's cell | 2e-7 | 5e-5 plain esd |
| Synthetic series with a phase that gives no gradient | that phase's scale | 2e-6 | 0.006 (width U) |
| The fast suite's other 22 files (humps, rigid bodies, blank frames, moments) | several | 6e-11 | at most 0.005 |
| Planted series, blank frame | zero shift and widths while the scale is 0 | 5e-14 | 6e-7 |
| Roughness on LaB₆ | c, τ | 1e-8 | 2e-6 |
| Roughness on CPD corundum, shipped start | c, τ | c by 4, τ by 0.3 | 0.013 (scale) |
| Roughness on CPD zincite, shipped start | c, τ | c by 4 | 0.061 (zero shift); cell a 3.248707 to 3.248712 Å, 0.059 |
| Roughness on CPD corundum and zincite, Suortti's form | a or b | b by 5 | 0.007 (axial divergence) |
| Roughness on CPD corundum, c started at 0 | τ | 0.25 | the other answer: Al Biso 0.2178 to 0.2271 Å², 0.8 of the seeded fit's esd |
| cpd-1b's provoked runaway | a phase's widths | 4e-14 | cost +4e-6 and +2 % |

The roughness rows declare a roughness block, which is opt-in. Neither pattern has a certified cell or
an independent Biso, so those moves have no reference value to be judged against. NIST SRM 660c, the
certified cell, and the weighed round-robin mixtures meet no such column in their own protocols, so
their cells and compositions are unchanged. The runaway test restores an old schedule on purpose to
make the fit diverge. It ends elsewhere, and its assertions hold.

*Fits can stop earlier.* The shift test (every shift under a set fraction of its esd) reads any
movement along a zero column as infinite, so rounding used to block that stop. Corundum's roughness
stage now ends on it after 8 iterations, where it ended on χ² after 14. Zincite's χ² reads 2.6082
for 2.6080. That is the test working as WP-2317 ruled it.

*One answer in place of two.* Over 15 rounding-level changes of the start on corundum, c started at 0
reaches the no-roughness answer 15 times. The old solver did so 7 times. The seeded and unseeded
starts now agree on all five patterns, 0.039 plain esd apart at most. So corundum joins
`test_the_pitschke_seed_does_not_change_the_answer`, and the two-answer test keeps the start of τ.

*The curvature rescue.* A held curvature is the column's diagonal, so the column counts as live and
the re-check at a stop still reads it. A zero column with none held never moves, so
`_furthest_moved` never picks it. A measurement there would change nothing: a positive curvature leaves the
step at zero, and the rescue discards a negative one. A parameter that starts exactly on a maximum
stays there, as MINPACK's does. Moment angles and distortion amplitudes have their own guards for that. #2516
says why main's width column stays as it is, and nothing here touches it.

*Settled by Claude.* (1) A row moves a zero column (grounds: the exact minimiser of the same model;
the alternative, holding it, ends a fit at a face the data does not support). (2) `ROUGHNESS_SEED`
stays 0.3 (grounds: Yue's ruling of 2026-10-21 names the value, and no measurement favours another).
Its audit rows and comment say that the reason given then no longer holds. (3) No record says that
a parameter took no step, as this WP's non-goals state.

*Generality* (the `generality-review` agent). The rule **holds**. `ROUGHNESS_SEED` and
`StageResult.seeded` **hold** with a wording fix, made: WP-2002's zincite landing was recorded once and
its cause is not known. It asked for the scope (`trf`), the GSAS-II citation, the earlier stops and
the rescue task's wording, all above.

*Review.* `/code-review high --fix` found nothing and changed nothing.

*Gates.* Windows x86-64, `[dev]`, on the tree merged with `87bb88cb1` unless marked.
Fast suite with a recorder plugin loaded: 1 failed, 19635 passed, 619 skipped, 31 xfailed. The failure is
the plugin's wrapper, which `test_api_choices.py` reads as a new signature. That file alone, without the
plugin: 59 passed. Acceptance files except indexing, with the seed, staged-start and window files (before
the merge): 229 passed, 12 xfailed under each solver. The other slow rows (before the merge; indexing
acceptance and tutorials not run): 1 failed, 803 passed, 35 skipped, 6 xfailed, 1 xpassed. The old solver
gives the same failure and the same xpass, so neither is this change. The failure is
`test_after_a_restart_each_row_reads_the_restarted_fits_covariance[16]`: Windows reads 0.99068, the pin is
0.98350 ± 0.003 from macOS, and Linux reads 0.98522. The xpass is corundum in
`test_qarr_pure_phases_cannot_constrain_roughness`, a non-strict row. `tests.reader_output` exits 0.
Tests: +25 in `test_lm_solver.py`, +1 in `test_seed_invariance.py`. Vale stops on generated pages, and
none it reads changed here. Branch nightly: left to the shift lead, after the sync.
Not fixed here: that Windows pin.

- **2026-12-22** — Filed from WP-2018's nightly repair (PR #2459), and nothing is built. No open WP
  owns it: WP-1955 has its last task in PR #2397 and leaves the general case to WP-1953, which is
  closed. The `decision-check` agent, asked blind, picked filing over a fix in that repair.
  Next: the first task, because it says whether any default fit's numbers move.
