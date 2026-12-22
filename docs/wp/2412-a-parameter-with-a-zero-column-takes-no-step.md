# WP-2412 — a parameter whose column is exactly zero takes no step

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-21 — seen on one lab pattern, from a start rietx does not ship; its reach on default fits is unmeasured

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

- [ ] Measure the reach: on the acceptance protocols, which stages meet an exactly-zero free
      column, and which answers move when it takes no step
- [ ] Take exactly-zero columns out of `_solve_step`, and read `_solve_constrained_step`,
      `_block_step` and the projected CG for the same case
- [ ] The curvature rescue (`_measured_curvature`, WP-1955) still sees such a coordinate at a
      would-be stop
- [ ] A test at the step solve: a zero column beside a direction at the cut takes a zero step
- [ ] Read `ROUGHNESS_SEED`'s comment and its two `_audit` rows again. They quote CPD zincite's
      turned-over landing from c = 0 (WP-2002), which today is reached from τ = 0.3 alone

## Non-goals

Retuning the eigenvalue cut. A verdict or warning on a zero column.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_lm_solver.py tests/test_seed_invariance.py
```

## Handover log

- **2026-12-22** — Filed from WP-2018's nightly repair (PR #2459), and nothing is built. No open WP
  owns it: WP-1955 has its last task in PR #2397 and leaves the general case to WP-1953, which is
  closed. The `decision-check` agent, asked blind, picked filing over a fix in that repair.
  Next: the first task, because it says whether any default fit's numbers move.
