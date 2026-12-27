# WP-2156 — an expression target's bound, held inside the step or not

Milestone: parametric · Status: ✅ 2026-12-25 — the default solver holds the limit of a linear formula, and a fit that ends past any other finishes and says so
Depends on: 1995 (soft: its penalty is the soft form of the same limit)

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

## Non-goals

- The soft form. WP-1995 owns it.
- The wording of `BOUND_HIT`'s suggestion. WP-2005 owns it.
- A bound on a combination no equation declares.

## Tasks

- [x] Decide between A and B, and whether D is worth its cost. Measure on one affine and one
      nonlinear equation (an Einstein edge) whose limit binds: the edges, Rwp and the step count
      against the reparameterised form.
- [x] Decide what a single fit does when an expression leaves its bound: raise as now, or finish
      with the warning as the joint fit does.
- [x] Build the choice, with the joint and the single path reading one builder.
- [x] Tests: the three rows of the table above, and a fit whose bound does not bind, bit-identical.
- [x] Manual: `reference/parametric.md` § the bounds paragraph, with the reparameterised form shown.
- [x] Skill: the `PARAMETRIC_OUT_OF_RANGE` row, if its advice changes.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_tied_bound_rows.py tests/test_parametric_expression.py tests/test_manual_api.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1325 (the rows for a linear target, and what a joint fit does past a bound), WP-1964 (the
  grammar and its derivatives), WP-2153 (the options, and B built for widths).

## Handover log

- **2026-12-25 (a ghostshift runner, follow-up)** — No fit is lost to a limit on a value the model itself
  places. Branch `placed-limits-1225`, on `equation-limit-1225`. It closes the "still lost work" item of the entry below.
  - *Reproduced on synthetic data.* A limit half-way between start and answer raised after the stage for a rigid
    body's atom and a child's cell, under both solvers, and for a coordinate a distortion mode moves under
    `trf`. The default solver holds the last one already.
  - *Now.* The fit finishes with the value, esd and Rwp of the fit without the limit, bit for bit on the
    body. The model keeps the answer, and the crossed side of the limit opens. `PARAMETRIC_OUT_OF_RANGE` names the
    value, the old limit, what places it and the parameters to limit instead. The history step stores the
    finding, since a replay cannot read it back off a model without the limit. A later stage that ends inside
    gives the limit back. Each pattern of a series, and each Le Bail pass, reads the declared limit again.
    A further `fit` or `run_stage` call starts without it. An edit past the limit is refused as before, single, joint and preview.
  - *Settled by Claude under Rule 5 Convention and Rule 1 (work done is protected); a blind check picked the same,
    as a lean.* The alternatives: refuse the limit before the fit, which would stop fits it never touches (the GSAS
    readers set `min=1.0` on every edge); leave the body where the stage found it, so the model is not the answer;
    or open every such limit at the start. The body cannot be kept with its atom at the limit, because the
    next table build refuses an atom off its body. What would flip it: a record of who set a limit, so that
    only a caller's own were refused.
  - *`generality-review`* rated both audit rows' evidence weak, and found four routes that lost the limit
    silently or still raised: an edit after a joint fit, a second Le Bail pass, a series hook's own limit, and
    `JointRefinement.refit(result=)`. Each has a test now, and the evidence is rewritten.
  - *Not built.* No solver holds a limit on a body's atom, a child's cell or a moment component inside the step.
    The distortion and magnetic choices are Mike's, listed in the runner's note.
  - *Beside PR #2627* (rigid bodies): both edit `params/vector.py`. That PR changes `_collect_body` and
    `_refuse_body_off_its_sites`. This branch touches neither, and reads `_bodies` for the body's name.
  - *Gates* (Windows, Python 3.12, `[dev]`, other runners on the machine): bounds, ties, rigid-body, parent-cell,
    mode, joint, series, history, exporter, GUI server and tree-wide files, all rows: 9761 passed, 8 skipped, 8 expected
    failures and 2 failures, a page over its size cap and three helpers with no scope row (two of them from the entry
    below). With both fixed, those files and the new tests: 763 passed, 1 skipped, strict
    manual build included. `tests.reader_output` prints the
    same as the base. No full suite ran.
- **2026-12-25 (a ghostshift runner)** — A limit on a parameter now means the same thing however the
  equation is written, and no fit is lost to one. Branch `equation-limit-1225`, on stack 16. The decisions are B, and
  finish with the warning.
  - *The crash.* A single fit whose formula ended past its target's limit raised after the stage. So did a
    joint fit with a caller's formula. Both finish with `PARAMETRIC_OUT_OF_RANGE`, on `fit`, `run_stage`, a series,
    `replay` and a checkout. The result keeps the value, and the model holds the limit.
    `set_values`, single or joint, and the GUI's preview refuse a move past a limit in one sentence.
    `ParameterTable.model_values` moves what follows the row, so a cubic cell or a child cell still builds.
  - *The hold.* `ParameterTable.linear_row` gives a formula that is linear in what the stage frees the row a
    tie has. The test is `params.expression.affine_in`, moved from the peak equations. A profile's start reads it too.
  - *Measured,* on synthetic LaB6 with a limit that binds. Single fit, against the limit on a free
    cell edge: the value to 1e-12 Å, esds to 3e-9 relative, 8 iterations in both. Joint fit of four temperatures:

    | How the line is written | Edge at 600 K (limit 4.15759758) | esd | Rwp | Iterations |
    |---|---|---|---|---|
    | `basis="polynomial"` | 4.15759758 | 3.3539e-5 | 0.258128 | 12 |
    | `basis="expression"`, `a0 + a1*(T-450)/100` | 4.15759758 | 3.3539e-5 | 0.258128 | 12 |
    | the same with `max` on a variable | 4.15759758 | 3.3539e-5 | 0.258128 | 12 |

    An Einstein edge with its temperature free is not linear: 4.160279 against a limit of 4.159790, 94
    iterations and the warning. Written with the limited edge as a variable it holds, in 10. A
    limit that does not bind changes no bit. 24 random linear formulas on a full site all ended on the floor.
  - *Settled by Claude, blind check agreed on five of six.* (1) A tie to several sources under `solver="trf"` finishes too
    (Rule 5 *Convention*). WP-2018 refused it earlier the same day, because a model cannot hold the
    value; WP-1325 had already answered that by writing the limit. (2) The code is
    reused with a wider meaning. `BOUND_HIT` says the number is the limit, and a new code is a new
    public name. (3) An edit is refused only where it moves the row and leaves it outside. (4) B
    without D: no case needs D, and rewriting the formula holds the limit. (5) Two suggestions, chosen by
    whether the solver can hold the row.
  - *Changed by the check:* the esd. The first build withheld it past the limit. The check kept it, since -0.03 with
    an esd of 0.03 is a full site and with 0.003 a wrong model (Rule 4 *A new output*). The model, the CIF and the
    recipe's cell table state the limit, and carry none.
  - *`generality-review`* rated both audit rows' evidence weak, and it is rewritten. It found that a rigid
    body's atom, a child's cell or a mode's coordinate was clamped without what places it. Those rows are
    refused after the stage, as before. A limit on one is still lost work: not generalised.
  - *Also not changed:* the GSAS-II, FullProf and TOPAS writers state the limit, as the model does, and say
    nothing of the value. A phase fraction uses the value the curve was computed with.
    `profile_interval` past a nonlinear formula's limit ends each side on `"error"`.
  - *Gates* (Windows, Python 3.12, `[dev]`, other runners on the machine): bounds, ties, formulas, joint, series,
    history, exporters and tree-wide files, fast rows, 3197 passed and 3 skipped, with one page over its
    size cap, since cut and green. Slow rows of the same subjects: 36 passed. Goldens, cross-backend, distortion and rigid
    body, all rows: 2853 passed, 378 skipped, 11 expected failures. The skips include the `darwin/arm64`
    goldens and every jax and torch row, so those two are not measured here. `tests.reader_output` prints the
    same as the base. Strict manual build, ruff and Vale are clean. No full suite ran.
- **2026-12-24** — Filed from the trial. The hold was found missing, and it was already documented,
  so this is an open question and not a defect report. No open WP owns it: 1325, 1964 and 2153 are
  closed, and 1995 owns the soft form alone. The single fit's `ValueError` and the affine case were
  found while checking the report. *Next:* the first task, since it decides the rest.
