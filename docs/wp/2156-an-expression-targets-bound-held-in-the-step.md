# WP-2156 — an expression target's bound, held inside the step or not

Milestone: parametric · Status: ⬜
Depends on: 1995 (soft: its penalty is the soft form of the same limit)
Priority: P3 2026-12-24 — the fit warns, and two spellings of the same model hold the limit today

## Goal

A limit set on a parameter that an equation drives means the same thing however the equation is
written. Today it depends on the spelling. This WP decides how far the default solver goes in
holding it, and builds that much.

## Context

**Source.** A trial of 2026-12-24 (a ghostshift session): fresh agents, given the manual and the
skill, were asked to limit a cell edge. Each number below was measured again on `main` at
`652a88196` on synthetic copper: four patterns at 300 to 600 K, true edges 3.6100, 3.6150, 3.6200
and 3.6250 Å, `phases.0.cell.a.max = 3.6215`, a joint fit with the edge linear in temperature.

| How the line is written | Edge at 600 K | Rwp | What the fit says |
|---|---|---|---|
| `basis="polynomial"`, terms 1 and T | 3.6215 | 0.310 | `BOUND_HIT`, `CONSTRAINT_ACTIVE` |
| `basis="expression"`, `a0 + a1*(T-450)/100` | 3.6250 | 0.129 | `PARAMETRIC_OUT_OF_RANGE` |
| `basis="expression"`, `hot + a1*(T-600)/100`, with `max` on the variable `hot` | 3.6215 | 0.310 | `BOUND_HIT` on `vars.hot` |

The first two rows are one model. The third is the second with the limit moved to a variable. It
works where the largest value falls at a known pattern.

**A single fit does something else again.** `ref.tie("phases.0.cell.a", expression="3.621*(1+e)")`
with the same limit raises after the stage: `ValueError: writing phases.0.cell.a=3.625 back to the
model breaks its own bounds [-inf, 3.6215]`. The joint fit clamps the model and finishes with the
warning (WP-1325, 2026-11-09).

**Why the solver does not hold it.** `optimize.least_squares.tied_bound_inequalities` builds one
row of the LM step per finite bound of a tied value, and skips every path in
`ParameterTable.derived_paths()`. An expression is evaluated after the linear map from the free
parameters, so its value is in general not linear in them. `lm.LinearInequality.T` is frozen for
the whole least-squares run. This is documented in `reference/parametric.md`.

**What holding it would take.** These are the options, after WP-2153, which met the same choice
for a peak equation's width.

- **A. Leave it.** The fit reports, and the caller moves the limit to a variable or adds a hinge
  restraint (WP-1995).
- **B. Exact rows where the expression is affine in its free variables.** The row is its gradient,
  with c = f₀ − T·θ₀. The test is structural, as in `model.peak_equations.is_affine`, which reads
  a compiled peak equation and would need a twin for a parametric one. It holds the second row of
  the table and not an Einstein or an order-parameter equation.
- **C. Rows linearised at the stage's start.** They are approximate. A step can cross the true
  bound, or a feasible step can be refused. WP-2153 did not build this.
- **D. Rows linearised again at every accepted step.** The gradient exists, since the Jacobian
  uses it. The driver would need four things: a T that changes between steps, a check that a step
  did not cross the true bound by curvature, a shorter step where it did, and the active-set and
  esd code reading the rows at the answer. The number of rows stays fixed, so nothing discrete
  moves inside a run. Constrained optimisers work this way (sequential quadratic programming,
  recall, not checked).

Under every option `solver="trf"` takes no rows, and a start outside the bound gets no row,
because the step keeps feasibility and cannot restore it.

**Practice.** TOPAS ignores `min` and `max` on a parameter defined by an equation, with no message
(`docs/practice.md` § A parameter set by an equation the user writes). The other programs are not
checked for this question.

**Kind of ambiguity** (Rule 1). The caller stated the limit, so holding it is no guess. What is
open is how much solver machinery the case is worth. B follows from Rule 5 *Convention*, since the
polynomial spelling already holds. C and D need a measurement.

### Inherited

- **2026-12-24, from WP-2422.** `docs/docs/guides/limit.md` § Limit a parameter that an equation sets
  (anchor `guide-limit-equation`) now tells the reader that an expression target's limit is not held,
  and shows the limit on a variable of the formula. `examples/guides/limit.py` asserts that the
  expression fit passes the limit with `PARAMETRIC_OUT_OF_RANGE`. Both change if B or D is built.
  The guide also says that a linear equation loses the limit when its starting line crosses it, and
  the script asserts that too (first measured by WP-1995, PR #2610).

## Non-goals

- The soft form. WP-1995 owns it.
- The wording of `BOUND_HIT`'s suggestion. WP-2005 owns it.
- A bound on a combination no equation declares.

## Tasks

- [ ] Decide between A and B, and whether D is worth its cost. Measure on one affine and one
      nonlinear equation (an Einstein edge) whose limit binds: the edges, Rwp and the step count
      against the reparameterised form.
- [ ] Decide what a single fit does when an expression leaves its bound: raise as now, or finish
      with the warning as the joint fit does.
- [ ] Build the choice, with the joint and the single path reading one builder.
- [ ] Tests: the three rows of the table above, and a fit whose bound does not bind, bit-identical.
- [ ] Manual: `reference/parametric.md` § the bounds paragraph, with the reparameterised form shown.
- [ ] Skill: the `PARAMETRIC_OUT_OF_RANGE` row, if its advice changes.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_tied_bound_rows.py tests/test_parametric_expression.py tests/test_manual_api.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1325 (the rows for a linear target, and what a joint fit does past a bound), WP-1964 (the
  grammar and its derivatives), WP-2153 (the options, and B built for widths).

## Handover log

- **2026-12-24** — Filed from the trial. The hold was found missing, and it was already documented,
  so this is an open question and not a defect report. No open WP owns it: 1325, 1964 and 2153 are
  closed, and 1995 owns the soft form alone. The single fit's `ValueError` and the affine case were
  found while checking the report. *Next:* the first task, since it decides the rest.
