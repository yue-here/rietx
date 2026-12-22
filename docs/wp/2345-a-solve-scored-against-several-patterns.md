# WP-2345 — a solve scored against several patterns at once, X-ray and neutron

Milestone: unscheduled · Status: 🔄 2026-12-22 — claimed by @yue-here
Track: Data and metadata in, a structure out
Depends on: — (1997 soft: the solver on main, whose entry point this widens)
Priority: P3 2026-12-08 — a workaround covers it (solve against the pattern that sees the atoms best, then refine both patterns with `JointRefinement`), and the solver is not yet exported

## Goal

`solve_structure` scores one search space against several (cost, instrument)
terms, each at its own radiation, on its own reflection list and with its own
closed-form scale. One term gives today's single-pattern answer bit for bit.

## Context

From issue #2085 (mustachefeeling, 2026-12-08), a proposal with a measurement
and no code in the repo (the reporter ran a script outside it).

**Why.** X-rays and neutrons see different atoms: O beside Pb, H, Li, and
cations of near-null scattering length or neighbouring Z are seen well by one
probe and poorly by the other. Refinement already fits several patterns at
once; the solve does not.

**Checked against the tree at `9b9880b64`** (the issue measured
`be05e4760`): `solve_structure` (`solve/workflow.py`) takes one `cost` and one
`instrument=`; `JointRefinement` (`joint.py`) is the refinement's joint fit,
and its `fit()` takes `weights=`, one positive number per pattern, default 1.
No open WP owns a multi-pattern solve: WP-1997 builds the single-pattern
solver, WP-2342 the fragment slots, WP-2343 a pore term in the cost.

**The reporter's options for weighting the terms**, status quo first:
status quo (one pattern per search); (a) a plain σ-weighted sum,
J_data = Σ χ²_k with floor Σ floor_k, as `JointRefinement` weighs its
patterns; (b) a floor-normalised sum, Σ χ²_k / floor_k times the mean floor;
(c) declared per-pattern `weights=`, default 1. **His measurement**: PbSO₄,
X-ray (Cu Kα₁,₂) and CW neutron (1.909 Å) from `tests/data/gsas2_pbso4.gpx`,
each cost from a rietx Pawley fit, Pb and S held, O3-O5 searched (7
coordinates), 8 seeds per arm. Both (a) and (b) placed every O within 0.1 Å
of the file's refined O in 8 of 8 seeds (largest distance 0.006 Å and
0.005 Å), so this case does not separate them. One pattern through the joint
path gave today's J bit for bit, at 64 random structures and through a whole
tempering seed.

**Settled 2026-12-08 by Claude under Rule 5 *Convention*: (a), with (c)'s
`weights=` hook at default 1.** The weighting job already has a shape in
rietx, `JointRefinement`'s σ-weighted sum with per-pattern weights of 1, and
the measurement does not separate (a) from (b), so no number argues for
departing from it. A weight other than 1 needs its own evidence, never an Rwp
comparison (Rule 4, *a new default*). Each term's χ²/floor is reported beside
the total, which is what shows a high-count pattern with profile misfit
dominating the search. Reopen if a case is found where (a) fails and (b)
succeeds; the reporter names its shape (a high-count pattern that misfits, or
a light atom one probe barely sees).

**Prior art.** FOX solved PbSO₄ by a multi-pattern global optimisation,
X-ray plus neutron, its cost combining each pattern's own cost
(Favre-Nicolin & Černý 2002, *J. Appl. Cryst.* 35, 734, § 5.1 and Table 1).
FOX is GPL: concepts only. Surveyed 2026-12-22, `docs/practice.md` § Several
patterns in one structure-solution search: FOX and TOPAS both add one cost per
pattern and ship no balancing rule, and TOPAS's own tutorial leans on one
pattern by a factor the user types after reading each pattern's Rwp. That is
the shape settled above. The 2002 paper itself is not held and was not read.

### Inherited

## Non-goals

- A time-of-flight bank as a term. No `SolveCost` can be built from a bank,
  since it needs the derivative bases the bank model refuses, and the solve
  reads a bank's source as X-ray (#2075, folded into WP-1997).
- Terms over different cells or phases. Another space group and another setting
  are refused by name. Two cells of one group and setting are reported, one per
  pattern, and not judged (settled 2026-12-22, § Handover log).

## Tasks

- [x] Practice survey: how FOX, TOPAS and the literature weigh several
      patterns in a global search; into `docs/practice.md`
- [x] The joint search problem: several (cost, instrument) terms on one
      search space, J_data the σ-weighted sum, `weights=` default 1, each
      term's χ²/floor reported beside the total; costs of different space
      groups or settings refused by name, each pattern's cell reported
- [x] Tests: one term gives today's J and candidates bit for bit; the sum
      equals the single costs evaluated apart, at random structures; PbSO₄
      X-ray plus CW neutron from `tests/data` places every O within 0.1 Å in
      8 of 8 seeds; a seeded simulated case where one probe's Δχ² for a
      light-atom move is below a stated bound and the joint search places the
      atom, with the other probe alone as the positive arm; the refusal
- [ ] Skill: none while `solve_structure` is unexported; then a row in the
      solver's reference naming the joint terms

## Acceptance

The issue's acceptance arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_solve_engine.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #2085; #562 (the solver's scope); #2075 (a bank's source).
- Favre-Nicolin, V. & Černý, R. (2002). *J. Appl. Cryst.* 35, 734-743.
- WP-1997 (the solver on main).

## Handover log

- **2026-12-08** — created, from the 2026-12-08 second issue triage (issue
  #2085). Checked against the tree at `9b9880b64`: `solve_structure` takes one
  cost and one instrument; `JointRefinement.fit` weighs patterns at 1 by
  default. No open WP owns it: WP-1997 builds the single-pattern solver and
  fences nothing joint in or out, WP-2342 is fragments and WP-2343 a pore
  term. The weighting was settled by Claude under Rule 5 *Convention*
  (Context). Next: the survey.
