# WP-2335 — A vary flag set before a fit says what the plan did with it

Milestone: unscheduled · Status: ⬜
Depends on: —
Priority: P4 2026-12-08 — was P3: ruled to close into WP-2341 (D7, 2026-12-07), whose task C5 closes it; no work starts here

## Goal

Measure which calls still read a vary flag a caller set before a fit, then decide how the
single fit answers `Refinement.set_vary(path, False)` followed by `fit()`, which today
refines the path again without a word.

## Context

From the API review of 2026-11-23 (WP-2302's batch, `2302-batch/plans.md`), carried by
WP-2300 and moved here at its close. On the NAC example (`f9adf0e57`),
`Refinement.set_vary("instrument.zero_shift", False)` and then `fit()` refines zero shift
again, with no warning and no diagnostic, because a plan starts every fit from nothing free
(WP-1208). DESIGN Rule 4 says a literal the call cannot honour raises before any work, and
Rule 5 that a convention letting the likeliest mistake pass in silence is found wrong.

Three fixes were weighed in WP-2302 and none taken: a diagnostic when a plan re-frees a
path the caller fixed (withdrawn: it needs state outside the models, and no `set_vary` node
is recorded before the first fit); making `set_vary(..., False)` a hold (changes the verb
for every user, a trigger for the maintainer); splitting the verb into two named verbs
(renames the top-level surface, also his). WP-2300 built the series' and the joint fit's
answer, `declare=rx.Declaration(held=[...])`, which is a hold, so a fit over several
patterns no longer needs `vary=False` at all. The single fit's verb is still the trap.

### Inherited

- **2026-12-08, from WP-2341** (a parameter is refined, fixed or left to the plan). Yue
  ruled on 2026-12-07 that this WP closes into WP-2341 (its § Rulings, D7). A three-valued
  refine setting stored on the model replaces the hold-based fix of PR #2041, which was
  closed without merging. WP-2341 carries this WP's trap, its NAC measurement (§ Measurements
  there) and #2041's tests, and its task C5 closes this WP. Do this WP's tasks there.

## Tasks

- [ ] Measure: list the calls that read a vary flag a caller set before a fit (a plan's
      `turn_on`, `refit`, `fit(plan=None)`, `run_stage`), and on which a flag survives.
- [ ] Bring the decision to the maintainer with the measurement, under his trigger "changes
      what a default does for every user", unless the measurement shows a fix that changes
      no default.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_params_surface.py
```

## Handover log

- **2026-12-04** — filed at WP-2300's close (a ghostshift runner). No open WP owns the
  single fit's `set_vary` trap: WP-2302, which found it, is closed, and WP-2300 answered only
  the fits over several patterns.
