# WP-1995 — Soft restraints in a joint fit

Milestone: parametric · Status: ✅ 2026-12-24 — a joint fit takes a structure's soft restraints, and a restraint can be a formula, in a single fit and a joint one (PRs #1492, #2234, #2236 and #2610)
Depends on: 1964 (the grammar, for the penalty task alone)

## Goal

A multi-histogram joint fit accepts a structure that declares soft restraints
(`Phase.restraints`). Each restraint contributes its rows **once per
structure**, not once per histogram, and the restraint reporting a single fit
gives (`RestraintReport`, `_restraint_tension_diagnostics`) reaches the joint
result.

## Context

**What refuses today.** `optimize.least_squares._multi_closures` raises
`NotImplementedError("soft restraints are not yet supported in a
multi-histogram joint refinement…")` when any histogram's `CompiledModel`
carries restraints. `multi.py`'s diagnostic table records the consequence:
`_restraint_tension_diagnostics` is `ABSENT` in a joint fit, "so there is no
tension to report". The deferral dates from WP-0406 (restraint rows,
2026-07-27). WP-0406 wrote it into the `### Inherited` of WP-0308 (the joint
residual) three days after 0308 had closed. No open WP owned it until this
one: the 2026-10-16 audit of post-close mailbox writes found it there, with
the code comment pointing at the closed file.

**Who is waiting.** Three open WPs name this refusal as their first seam:
- [1325](1325-parametric-series.md): partial pooling, or a P-spline
  smoothness penalty over the pattern coordinates (its § Non-goals, "Soft
  forms").
- [1962](1962-xrd-ct-a-pattern-summed-over-the-voxels-its-beam-crosses.md):
  tomography needs a regulariser.
- [1963](1963-a-kernel-over-the-pattern-coordinates.md): prior rows.
  `1325-measure/kernel_ramp.py` appends them through a script-only
  replacement of `_multi_closures`.

All three want **penalty rows in the joint residual**. This WP lifts the
refusal for the restraints a structure already declares, and leaves that row
seam for them to reuse.

**The seams.**
- `_multi_closures` stacks `[all data | all below-data rows]`. It sizes each
  histogram's below-data stripe from `bkg_penalty` alone (`n_pen[h]`), and
  every row in it takes the histogram weight `√w_h`. Restraint rows would
  break both: the stripe would be the wrong size, and the rows would carry a
  pattern's weight.
- `model/rows.py` owns the single-histogram row layout (`BLOCK_ORDER`:
  data, background_penalty, pawley_restraint, soft_restraint,
  origin_restraint). It is the one authority. Read the block offsets from
  `rows.layout(m)` and never restate them. The 2026-07-24 recipe of "a third
  offset row-block beside `pen_off`" predates `rows.py`, so take its intent,
  not its arithmetic.
- `blocked.BlockJacobian` (WP-1325) carries `n_data` and `n_pen` per
  histogram. A restraint block is a third count there too, or the blocked
  layout disagrees with the dense one.

**The one design decision: once per structure.** A shared structure is
compiled once per histogram, so every `CompiledModel` would carry the same
restraint rows. Stacked as they are, a restraint would count N times and
weigh N× against the data. This is exactly why WP-1912 refuses
`floating_origin="centroid"` in a joint fit (`multi._refuse_centroid_origin`),
and that refusal names the same problem. So take the rows from one model,
put them below every histogram's data and background rows, and give them no
`√w_h`: a shared row is a prior on the structure and no pattern's measurement.
A restraint on a per-histogram parameter (a `ValueRestraint` on one pattern's
zero) is the exception: its rows belong to that histogram alone and carry that
histogram's `√w_h`, so each pattern minimises `w_h·(S_y + S_G)` and its
minimiser is the single fit's (the maintainer's ruling of 2026-11-13; the
first build carried no `√w_h` on them, which `5e5729dbc` corrected).

**Statistics.** In a single fit, restraint rows are excluded from
χ²/Rwp/DW/Bérar-Lelann and kept in JᵀJ (root CLAUDE.md, WP-1074's c_w). The
joint path's `n_data_total` already marks the data/penalty split. Keep the
restraint rows on the penalty side of it.

**A penalty written as an expression** (from the opening of the
[parametric](../milestones/parametric.md) milestone, 2026-11-04). TOPAS has
`penalty = expr;`, which adds to χ² (forum 700), Artemis has a `restrain`
parameter type, and GSAS-II has expression restraints (`GSASIIrestrGUI.py`,
general restraints). A joint fit needs one for a second reason.
[1964](1964-a-parametric-equation-the-user-writes.md) cannot hold a bound on an
equation's target as a box, because the target is not a linear function of the
coefficients. TOPAS ignores such a bound silently (forum 767). A hinge written in
the grammar is the soft answer. Decide how its weight relates to the data's (root
CLAUDE.md: a penalty's λ is weighed against the data's), and whether its rows are
one per pattern.

## Non-goals

- Penalty rows over the pattern coordinates (smoothness, pooling, kernel
  priors). Those belong to 1325, 1962 and 1963, which reuse this seam.
- The centroid floating-origin restraint in a joint fit (WP-1912's refusal,
  `multi._refuse_centroid_origin`). It is the same once-per-structure problem.
  1912 closed with the refusal in place, and lifting it is
  [WP-2029](2029-whether-the-centroid-fixes-a-polar-origin-by-default.md)'s
  task 1, with one origin row block per shared structure or a fallback to
  `"hold"`, reusing this WP's placement once it lands.

## Tasks

- [x] `_multi_closures`: read each model's below-data blocks from
      `rows.layout`, place the soft-restraint rows once per structure without
      histogram weight, and drop the refusal. Make `BlockJacobian` agree.
- [x] Per-histogram `ValueRestraint`: decide, and refuse by name what is not
      built.
- [x] `_restraint_tension_diagnostics` and `RestraintReport` reach the joint
      result. Flip its `ABSENT` row in `multi.py`. `PatternResult.restraints`
      has no writer today, always `None` (`schemas/results.py`, and
      `docs/docs/reference/joint.md` says so), so this is its writer.
- [x] Tests: a joint fit of two identical patterns with one bond restraint
      matches the single fit's restrained bond and restraint χ² (rows counted
      once); a joint config with restraints in `test_cross_backend.py`'s
      matrix, so the row-Jacobian is checked against FD; the stacked and
      blocked layouts agree.
- [x] Remove the refusal line from 1325's, 1962's and 1963's seams (forward
      references).
- [x] A penalty written in 1964's grammar, as a row block in the same seam, with an
      exact derivative from the grammar's rules (§ Context, a penalty written as an
      expression). Tests: a
      hinge on a target holds it near its bound on a synthetic ramp, and the block joins
      the cross-backend matrix.
- [x] Skill: the series/joint reference's restraint row, or "none" and why.
      None (2026-11-09): see the handover entry.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_multi_histogram.py tests/test_restraints.py tests/test_cross_backend.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Flack, H. D. & Schwarzenbach, D. (1988). *Acta Cryst.* A44, 499–506 (one
  restraint row per structure; WP-1912's precedent).
- WP-0406 (the restraint rows), WP-0308 (the joint residual), WP-1074 (c_w),
  WP-1912 (the centroid refusal).

## Handover log

### 2026-12-24 (3rd session) — approved as built, and the guide leads with a known volume

Yue approved the restraint on a formula as it stands. The guide now opens it with its best
use, a cell volume known from another measurement. On a simulated rutile pattern that
restraint cuts the volume's esd from 0.0034 to 0.0019 Å³. How to limit one parameter now has a
guide of its own, and the restraint guide sends the reader there.

- *Ruling.* "2610: A." (Yue, 2026-12-24). A is the design as built: the name
  `ExpressionRestraint`, a formula whose names are looked up in `paths` and then among the
  variables, and a new entry in a stored project. The other options were B, variables only as
  `tie(expression=)` reads them, and C, the same form named `Penalty`. The ruling is on this
  WP's own options, so `docs/rulings.md` does not carry it.
- *Done.* Merged main `18f6499fa`, with no conflict.
  - `guides/restrain.md` § Restrain a formula leads with `a*a*c` near 62.460(2) Å³. § Put a limit
    on a quantity links to `guide-limit` and `guide-limit-equation` in `limit.md` (PR #2620) and
    keeps what a bound cannot state, the hinge and the `sigma` table.
  - `limit.md` links back for a quantity computed from several parameters. `switching/topas.md`
    says that a limit on one parameter is its `max`.
  - `reference/parametric.md` loses two sentences that #2620 also wrote. It now says that a
    linear equation carries `PARAMETRIC_OUT_OF_RANGE` only if it also ends outside.
  - The release fragment's example is the volume.
- *Measured* (Windows 11, Python 3.12, `[dev]`, neither jax nor torch).
  - Restraint, expression, joint, parametric and cross-backend files, slow rows included: 1342
    passed, 492 skipped, 2 xfailed. The jax and torch rows are among the skips.
  - Guide, manual, API-surface, skill, help, audit, schema, migration and validation-matrix files,
    slow rows included: 3261 passed, 1 skipped.
  - The fast suite: 23738 passed, 642 skipped, 44 xfailed, 0 failed.
  - CI's lint steps pass with Vale 3.32.0 (CI pins 3.24.0). `tests.reader_output` exits 0.
  - Main then moved to `0368d95d2` (#2546, #2577, #2622). The branch merges with it cleanly, and on
    a trial merge the restraint, manual, skill, audit and schema files gave 2597 passed, 24 skipped
    without the slow rows. The branch does not carry that merge.
- *Not built.* The printed result still names no restraint, so a loose hinge is silent there. A
  line for a restraint that does not hold is a separate change.
- *Next.* Nothing here. Merge #2610 once CI is green.

### 2026-12-24 (2nd session) — five fresh agents tried the formula restraint

Five agents who had only the manual and the skill were given two tasks each: keep a cell
edge under a limit, or use a cell volume measured elsewhere. The three that chose the new
restraint wrote it correctly the first time. What tripped them was around it: an error
message that did not say what to write, and a guide that claimed too much for the
restraint. Both are fixed. The limit on an edge that an equation sets has a better answer
than a restraint in most cases, and the guide now says which to reach for first.

- *The trial* (four simulated copper patterns, 300-600 K, and one simulated rutile pattern).
  - One: `cell.a.max` in a single fit and in a series.
  - Two: `cell.a.max` under a polynomial equation in a joint fit, and the volume limit as
    `a.max`, since the cell is cubic.
  - Three: the restraint in a single fit and a joint one, from TOPAS's penalty.
  - Four: the restraint on the rutile volume, then `max` on `a600` in
    `a600*exp(alpha*(T-600))`.
  - Five: the same re-anchored formula, then the restraint on the volume.
- *Done.*
  - A dotted path in a formula had raised `unexpected character '.'`. It now names the path
    and the fix. The holder of the formula gives the fix (`params.expression.reading`): the
    `paths` map for a restraint, a variable for a tie in a single or a joint fit, an equation of its
    own for a `ParametricEquation`, a column name for its `where`, a coefficient for a
    `PeakEquation`. The GUI's formula box already answered in its own words.
  - `guides/restrain.md` § Put a limit on a quantity orders a bound, a bound on a variable of
    the formula, and the restraint. It gives the rule for a hinge's `sigma`.
  - § Choose sigma says what `sigma` is weighed against. `switching/topas.md` has the
    one-sided penalty and the double square. The class docstring says a row the model fixes
    warns and stays. The rows are at `.restraints.rows`.
  - `SKILL.md` rule 7 routes an outside value with an uncertainty to the restraint.
- *Measured.*
  - An edge the data put at 3.6250 Å, limit 3.6215 Å. `max` holds it under a polynomial and
    under a design basis, and does not under `basis="expression"`, which ends with
    `PARAMETRIC_OUT_OF_RANGE`.
  - A linear equation loses its bound too when its starting line crosses the limit, as
    when each pattern starts at its own fitted edge. The LM driver drops a constraint that
    is violated at the start (`least_squares`). The same warning reports it. The guide says to
    start inside, and WP-2156 records the drop. The docstring of
    `joint._parametric_range_diagnostics` and the code's help entry still say the default driver always holds a linear target.
  - The hinge at sigma 5e-5, 1e-5 and 1e-6 Å leaves 0.00344, 0.00187 and 0.00001 Å of the
    0.0035 Å excess. `deviation_over_sigma` is 69, 187 and 10, so it does not separate a
    limit that held from one that did not. `computed` does.
  - The rows are weighed without χ² or the esd inflation, and the covariance is multiplied by
    both after. So `sigma` divided by F = √χ²·inflation combines a pattern and an outside
    value as two measurements. On the rutile pattern (F = 1.18, 0.0034 and 0.0020 Å³) that gave
    an esd of 0.00172 Å³, the plain sigma gave 0.00194, and the weighted mean's own is 0.00172.
    `test_a_sigma_over_the_esds_own_scaling_combines_two_measurements` holds it at F near 2.
- *Not built.* `print(result)` and the summary name no restraint, so a loose hinge is silent
  there. One line, `restraints: 1 row, restraints.0 0.00344 past its target (69 sigma)`, with no
  threshold, would show it. No diagnostic code: WP-2005 removed `RESTRAINT_TENSION`.
- *Merged* main `652a88196` with #1725's work in `joint.py` and `refine.py`, and
  `c3626286e` (#2606) after the suites, which changes `refine.py` beside this work.
- *Suites* (Windows 11, Python 3.12, `[dev]`, neither jax nor torch). The joint,
  multi-pattern, project, sequential, backend, cross-backend and restraint files, slow rows included: 1011 passed, 380 skipped, 2 xfailed. The fast
  suite: 22690 passed, 642 skipped, 45 xfailed, 2 failed. Both failures were the feature registry
  missing the new theory heading. It is added, and the registry, docs and manual tests pass. The whole suite was not run
  again. After #2606 the restraint, joint, Pawley-beside-Rietveld, audit and registry files gave
  1763 passed, 1 skipped. CI runs the rest.
  `tests.reader_output` exits 0.
- *Beside it.* WP-2156 (whether a formula target's bound is held) and WP-2422 (a guide on
  limiting a parameter) take the rest of the trial. The new guide section covers part of 2422's
  task.
- *Next.* Merge #2610. The entry below has the ruling on its three questions.

### 2026-12-24 — a restraint can be a formula, and the WP closes

A restraint can now be a formula of any parameters, in a single fit and in a joint
one. A person can say "this cell edge should not pass 9.40 Å" about an edge that an
equation of temperature sets, and every pattern of the
ramp then stays near that limit (a bound is often the better way: the entry above). Other programs call this a penalty. The answer was
checked where it is known by hand, and a fit that declares none is unchanged. Yue
approved the class name, how a formula names a parameter, and the stored form.

- *Done.* Task 6. `ExpressionRestraint(expression, paths, target, sigma, weight, label)`
  is a second kind on `Structure.restraints`, beside `LinearRestraint`. A name of the
  formula is a key of `paths`, or else the variable `vars.<name>`. It compiles to one
  row in the soft-restraint block (`model.restraints._Formula`), so its placement in a
  joint fit is `_joint_restraint_shared`'s unchanged: once when every path is shared,
  otherwise per pattern with `√w_h`, scaled by c_w. The value is `Expression.evaluate`
  on every backend, and the numpy column is `Expression.gradient`.
  `RestraintRow.kind` gains `"expression"`.
- *Also changed, found on the way.*
  - `refine._refuse_unreadable_rows` asks the three kinds that name entries, before a
    stage runs, whether the fit has them. A `ValueRestraint` with a mistyped path had
    raised a bare `KeyError` from inside the first stage.
  - `JointRefinement(variables=)` accepts a variable that only a restraint reads. It had
    been refused as "a column with no gradient". So `a - mu`, with `mu` refined, holds
    each pattern's edge softly to one refined mean.
  - A joint fit's report reads each restraint at the values the solve held it at,
    chosen per restraint (`summarise_restraints(held_once=)`, which replaces
    `_held_restraint_values`). This closes the 2026-12-20 gotcha: a row held once and a
    row each pattern holds can now read the same size coefficient.
- *What verifies it* (`tests/test_expression_restraint.py`). p·q = 6 and p − q = 1 land
  on (3, 2). Two rows on one variable give their weighted mean. A row on a³ moves a
  cell edge to the root of the data's quadratic plus the row's. A formula that is a
  sum equals `LinearRestraint`. A shared row pulls the ramp's slope 2.0 of its esds,
  where counting it in each of the four patterns would give 3.2. The hinge holds the
  one pattern over the limit within 2 × 10⁻⁵ Å of it. `test_cross_backend.py` gains the
  `toy_formula` state and a joint case.
- *Settled by Claude, with a blind check of seven calls* (`docs/rulings.md` step 3).
  - The row is squared, with a σ and a target of 0, as every sibling and GSAS-II have
    it. TOPAS adds its `penalty` unsquared, and the manual's TOPAS page says how to
    convert one.
  - A row that reads only values the model fixes warns and stays, for all three kinds.
    The checker picked silence, as the siblings had. The author's first pick was a
    refusal, and the checker's case against it holds: one script may carry a row
    through a cubic parent and its lower-symmetry child. A warning keeps that case
    and still tells the person who mistyped, as `RESTRAINT_ON_FIXED_BODY_GEOMETRY` does.
  - The formula reads no pattern coordinate, since no case needs one. The refusal says so.
- *Ruled by Yue, 2026-12-24: "2610: A."* Option A of the PR's question is the design as built,
  and covers all three points. The checker had picked the same answer on each and sent them to him.
  1. The name `ExpressionRestraint`, and `paths` for its map. "Restraint" is the
     literature's term. The qualifier has no standard.
  2. The map itself. The 2026-11-07 ruling on `tie(expression=)` (WP-2118) lets a
     formula read variables only, and leaves a map for later if a case needs one. This
     is the case: an equation's target cannot be tied to a variable. Without the map the
     person repeats the equation in one restraint per pattern, its temperature typed in.
  3. The stored form, additive under schema 0.64, which no release has written.
- *Review.* `/code-review high --fix` found one thing, fixed: a joint fit refused a
  variable that only a `ValueRestraint` reads (`_restrained_variables`).
- *Generality.* No `_audit.py` change: no code, threshold, default or automatic action
  was added. The judge was not dispatched.
- *Skill.* One line in `surprises.md` 8.19: the class, and that its row is squared.
- *Measured* (Windows 11, Python 3.12, `[dev]`, neither jax nor torch,
  main `e4e580e5f` merged). The restraint, expression, joint-solver and cross-backend
  files, slow rows included: 628 passed, 298 skipped, 2 xfailed. The jax and torch rows
  are among the skips. `tests.reader_output` exits 0. The entry above has the
  fast suite.
- *Moved.* [1816](1816-a-body-keeps-its-declared-bonds.md) § Inherited takes the two
  leftovers: `JointRefinement.check_rigid_bodies`, which waited on this WP, and the
  per-pattern search for new contacts of the 2026-11-24 entry. WP-2029's note on where
  the origin rows sit asked for nothing: the soft rows took their own stripe.
- *Next.* Nothing here. WP-1816 owns what is left, and WPs 1962 and 1963 can reuse the
  row block.

### 2026-12-20 (2nd session) — #1492's round-1 follow-ups merged as PR #2234

Mike's PR #2234 merged on 2026-12-20 as `d6cb333ff`, after review. It pays the four
follow-ups that round 1 of #1492's review (13 Nov) left standing, items 3 to 6. A joint
fit's report now lists a shared restraint at the value the solve held, in every pattern.
Before, a pattern after the first listed a shared size restraint at its own λ-scaled
value, a row nothing held. Every restraint kind now has a test that it reads only the
paths it declares, and the joint weighting has its equation in the Theory tab. Task 6,
the expression penalty, is still open. Post-merge bookkeeping by a ghostshift runner,
close-only PR #2438.

- *Done.* No task box changed. One commit per follow-up:
  - `18fdccc87` (item 3): `test_every_restraint_kind_reads_only_the_paths_it_declares`
    checks each kind in the `Restraint` union against `restraint_partials`. A kind
    added to the union fails the fixture's own assert until it joins the test.
  - `265eb34c1` (item 4): `summarise_restraints` takes `keep=`, and
    `_restraint_rows_held`, now in `joint.py`, is one call to it. The restraint χ²
    formula exists in one place.
  - `3b4cf2b86` (item 5): the equation `par-restraint-weight-joint` in
    `theory/parameterisation.md`, its source `least_squares._joint_restraint_layout`.
  - `75c405a94` (item 6): `_held_restraint_values` gives each pattern's report pattern
    0's values for the paths a once-held restraint reads. A restraint the pattern holds
    of its own keeps that pattern's values. Release note
    `docs/releases/unreleased/1492fu.changed.md`.
- *Settled in review.* Item 6 had three options: list the shared row at pattern 0's
  values (Mike's pick), drop shared rows from the reports of patterns after the first,
  or keep the scaled reading and document it. The review accepted Mike's pick. Only it
  keeps two existing promises true: `reference/joint.md` says every pattern's report
  lists the shared restraints, and `summarise_restraints` says the reported S_G is the
  penalty the fit minimised. A second reviewer, shown the options without the pick,
  chose the same.
- *Measured by the review* (Windows 11, Python 3.12, the review bench's `[dev,jax]`
  venv, #2234 and #2226 merged in turn onto `main` `445bee7de` as `e9480424b`). Fast
  suite: 19232 passed, 369 skipped, 31 xfailed, 0 failed. Slow suite: 1034 passed, 28
  skipped, 18 xfailed, 1 xpassed, 1 failed. The failure is
  `test_distortion_block_machinery.py::test_after_a_restart_each_row_reads_the_restarted_fits_covariance[16]`,
  which fails on Windows on plain `main` too. `tests.reader_output` exited 0. This
  entry's PR ran only the docs checks.
- *Gotcha, from the review.* `_held_restraint_values` swaps in pattern 0's values for
  every row of that pattern's report. So a per-pattern restraint that read one of a
  once-held restraint's paths would see pattern 0's value too. Nothing does today. The
  only shared column that decodes differently per pattern is a size coefficient, and
  only a `ValueRestraint` reads one. A new kind reading a size coefficient beside a
  per-pattern parameter would meet it. WP-1942's cross-phase linear restraint (Mike's
  open #1642) is the likeliest first. The note is not copied into WP-1942's
  `### Inherited`: #1642 rewrites that section, so a copy would conflict with Mike's
  open PR, and the review of #2234 already told him.
- *Next.* Unchanged from 2026-12-13: task 6, then the two `### Inherited` entries.

- **2026-12-20** — Mike's PR #2236 merged on 2026-12-20 as `7123f9b9a`, after
  review. It carries the follow-ups from the reviews of #1492. A restrained Jacobian
  with a Pawley block now keeps its restraint rows when the Pawley columns are dropped,
  though no joint mode reaches that path today. Joint tests now show the two restraint
  checks firing and the restraint weight acting in a joint stage. Task 6, the
  expression penalty, is still open. Post-merge bookkeeping by a ghostshift runner,
  PR #2429.
  - *Done.* No task box changed. The fix is one line: `_table_part` in
    `optimize/least_squares.py` passes `n_restr=jac.n_restr`.
    `test_cross_backend.py::test_the_table_part_of_a_blocked_jacobian_keeps_its_restraint_rows`
    fails without it, as the review checked. The new joint tests are
    `test_a_joint_fit_names_a_pair_that_entered_from_outside_the_list`
    (`RESTRAINT_PAIRS_STALE`), `test_a_joint_fit_that_turns_a_torsion_under_anti_bump_warns_once`
    (`RESTRAINT_BODY_CONTACTS_UNCHECKED`) and `test_a_joint_stage_weights_its_restraints_by_its_cw`.
    `test_a_centroid_origin_rides_after_the_soft_restraints_in_one_stripe` pins the
    row order when a centroid origin row and soft restraints share one pattern's block:
    the restraints first, the origin row last. That is the placement the 2029 entry in
    § Inherited describes. No release note, since no joint mode reaches `_table_part`
    with restraint rows.
  - *Measured by the review* (Windows 11, Python 3.12, the review bench's `[dev,jax]`
    venv without torch, the PR merged onto `main`). The touched files, slow rows
    included, gave 494 passed, 161 skipped, 2 xfailed, 0 failed. The suites ran
    stacked with PR #2238, and the figures are in WP-2103's entry of today.
    `tests.reader_output` exited 0. Nothing was run in this entry's PR.
  - *Carried elsewhere, now closed.* The restart gap of the 2026-12-13 entry is fixed
    by PR #2238. A joint restart now solves at its last stage's restraint weight.
  - *Next.* Unchanged from 2026-12-13: task 6, then the two `### Inherited` entries.
    The per-pattern pair search of the 2026-11-24 entry is still later work.

- **2026-12-13** — Mike's PR #1492 merged on 2026-12-13 as `d5b132919`. A joint
  fit on `main` now takes a structure's soft restraints: a restraint on the shared
  structure counts once, and one on a pattern's own parameter counts in that pattern
  under its weight. One task is left, the penalty written as an expression in 1964's
  grammar, so the WP stays open. Post-merge bookkeeping by a ghostshift runner, PR #2209.
  *Done.* The Status line says merged. No task box changed; tasks 1-5 and 7 were
  ticked by the PR itself. Nothing was run here.
  *Carried elsewhere.* WP-2103's 2026-11-22/23 entry said a gap in the joint restart
  was owed to whichever of #1643 and #1492 merged second, to be tracked here.
  `JointRefinement.refit` builds its one restart stage with the last stage's window
  fraction but not its `restraint_weight_scale` or `ftol`, and `StageResult` records no
  restraint weight. Since this merge a joint fit can carry restraints, so a restart of a
  fit whose last stage ran at c_w ≠ 1 now solves at 1.0. WP-2103 stays open, so the fix
  is a task there, beside the verb it repairs, and not an entry in this WP's mailbox.
  *Next.* Task 6, the expression penalty: its weight and placement were settled on
  #1492 (2026-11-24 entry). The two `### Inherited` entries come next: WP-2332's
  `check_rigid_bodies` refusal can now be lifted, and WP-2029's origin-row placement is
  a precedent to weigh.

- **2026-11-24** — Rounds 2 and 3 of the review on PR #1492. A per-pattern
  restraint row now carries that pattern's `√w_h`, a shared row does not, and a
  joint fit tells `RESTRAINT_ON_FIXED_BODY_GEOMETRY`. The expression penalty
  (task 6) is still not started.
  - *Ruling.* The maintainer's 2026-11-13 ruling: per-pattern restraint rows
    carry `√w_h`, shared rows do not. The 2026-11-09 entry and the first
    version of § The one design decision said the opposite; both are
    corrected above and the 2026-11-09 line is kept as history.
  - *Done.* `5e5729dbc`: `restr_scale = where(own, sqrt_w[h], 1)` is built once
    in `least_squares.py` and used by the residual, the dense Jacobian and
    `block_jacobian`; `_joint_restraint_layout` returns, per histogram, the
    rows held and whether each is per-pattern. The joint zero shift of the
    two-pattern case moved from 0.001377 to 0.000764 (the single fit at weight
    1). `3fd09a494`: `models[0].restraints.findings` goes once on
    `RefinementResult.diagnostics` (every pattern compiles the one declaration,
    so histogram 0's findings are the structure's); `_stacked_rows` counts the
    Pawley-restraint rows; release fragment `1492.new.md`. This round: the
    cost formula in the `run_multi_least_squares` docstring and in
    `reference/joint.md` § Soft restraints reads `w_h·(S_y + S_G)`; the
    `DIAGNOSTIC_SCOPES` reasons of `_restraint_pairs_stale_diagnostics` and
    `_body_contacts_unchecked_diagnostics` say a per-pattern copy is not
    searched.
  - *Merges.* Main was merged in several times, including WP-2104's Pawley
    fit. Soft restraints compile in Rietveld mode only, so a joint Pawley fit
    carries no soft-restraint row; the cross-backend test pins that and the
    `√w_h` on the Pawley-restraint rows.
  - *Open gap, owned here.* The stale anti-bump pair search and the body-contact
    check read histogram 0's copy only. With per-pattern coordinates
    (`Declaration(per_pattern=["phases.*.atoms.*.dof.*"])`), a contact that
    comes inside r₀ only in a pattern h > 0 is never reported. Settled by Claude
    in the round-2 review, on two written grounds (this WP's own rule for
    `RESTRAINT_TENSION`, and root `CLAUDE.md`'s "a declared name is a claim"),
    not a ruling of the maintainer's: the two scope reasons say so now, and the
    per-pattern search is built later, when a case reaches it. That later work
    belongs to this WP.
  - *Task 6.* Its two questions (the weight, and one row per pattern or once)
    were settled in the 2026-11-16 decisions-walk note on #1492: an
    expression penalty is held once when every path it reads is shared and
    otherwise once per pattern with `√w_h`, scaled by c_w.
- **2026-11-09** — A joint fit now takes a structure's soft restraints. Before,
  any restraint made a multi-pattern fit raise; now a restraint on the shared
  structure counts once, however many patterns see it, so it weighs against
  the data exactly as in a single fit. A restraint that reads a per-pattern
  parameter (a pattern's zero shift, a bond under a per-pattern cell) holds in
  each pattern. Each pattern reports its restraints, and a restraint fighting
  the data is named once or on its pattern's list. The expression penalty
  (task 6) is not started.
  - *Done.* Tasks 1-5 and 7, in PR #1492. `_multi_closures` stacks
    `[data | background penalty | soft restraint]` off `rows.layout`, refusing a
    non-empty block it does not place (`_JOINT_BLOCKS`). `_joint_restraint_shared`
    decides once-or-per-histogram per compiled item: shared when every path it
    reads is bare under `MultiParameterTable.row_path` and no per-histogram row
    reaches it through `ParameterTable.entry_reach` (free or fixed, so the answer
    does not move with the free set). Restraint rows carry no `√w_h` (a shared row
    still carries none; a per-pattern row has carried `√w_h` since `5e5729dbc`,
    see the 2026-11-24 entry).
    `BlockJacobian` takes `n_restr`, a third stripe. Task 2's decision: a
    `ValueRestraint` on a per-histogram path is every histogram's own row; a
    `hist.N.`-scoped path is refused by name. `PatternResult.restraints` gets
    its writer, and `RefinementResult.restraints` mirrors histogram 0's.
    `RESTRAINT_TENSION` is `(HISTOGRAM, SPECIMEN)`, `RESTRAINT_PAIRS_STALE`
    `SPECIMEN` (histogram 0's copy). Joint compiles now take the stage's
    `restraint_weight_scale`, which they had dropped (c_w was 1 in every joint
    stage). Manual: `reference/joint.md` § Soft restraints.
  - *Task 7, none.* An agent declares restraints and reads `result.restraints`
    as in a single fit, and the per-pattern placement is in the refusal message
    and the manual. Under the skill's placement rule nothing earns a row.
  - *Measured* (Mac arm64, `.venv` `[dev]`, jax 0.12 added for the matrix; the
    workstation did not answer, so every run here was on the Mac at `-n 2`).
    Joint fit of one rutile pattern twice at weight ½ against the single fit:
    O x equal to 3e-13, restraint χ² to 4e-10 relative; the single fit at
    restraint weight 2 sits 5e-5 away in x, so a twice-counted row is
    separable. Selection `test_restraints test_parametric_series
    test_multi_histogram test_multi_diagnostics test_cross_backend`: 468 passed, 111 skipped, 4 xfailed. Fast selection (`-m "not slow"`, `-n 4`): 14535 passed, 244 skipped, 32 xfailed in 11 min (testslot, `-n 4`); the tests added are 4 net in `test_restraints` (one refusal test replaced) and 8 cases in `test_cross_backend` (the restrained state across 7 method rows, one layout test), 1.2 s in all on that run.
    Cross-backend `-k multi`: 10 passed, 4 skipped (torch absent).
    `tests.reader_output` exit 0 (unchanged).
  - *Review.* No `/code-review` (it cannot be pointed at this worktree from a
    ghostshift runner); an Opus subagent reviewed the diff and found no bugs.
    Taken: classify through `entry_reach` instead of free-column reach (a held
    per-histogram body input was misread as shared, and the answer moved with
    the free set); the `added_columns_gain` docstring; a manual sentence that a
    pattern's `restraint_chi2` counts the shared rows too. Declined: exact
    restraint rows in `_stacked_rows`, which only sizes the layout choice.
  - *Generality.* No `_audit.py` change, no threshold, code, field or default
    added; the judge was not dispatched. A shared row without `√w_h` is the WP's own
    design (§ The one design decision).
  - *Overlap.* `multi._build_result` is edited by open PRs #1477, #1405, #1272
    and #1108 at other lines; `test_cross_backend.py` by #1372 and #1108 at
    other lines. `reference/joint.md` is also WP-2103's manual task.
  - Next: task 6, the expression penalty. Its two questions (its weight against
    the data's, and one row per pattern or once per fit) were settled in the
    2026-11-16 walk note on #1492, as the 2026-11-24 entry says. It reuses `_JOINT_BLOCKS` and
    `n_restr`'s stripe, or adds a fourth.
- **2026-11-04** — Moved into the `parametric` milestone and re-rated P2 on the
  maintainer's opening of it, with the expression penalty added. Next: the first task.
- **2026-10-16** — Renumbered twice as this branch merged main, which took
  1988 and then 1990 for other WPs the same day: filed as 1988, then 1990,
  now 1995. No commit naming 1988 or 1990 is this WP's.
- **2026-10-16** — Filed from the audit of notes written into closed WPs. No
  open WP owned the deferral: 1325, 1962 and 1963 each name it only as a seam
  to get past, and 1963 may close as moot before reaching it. So it became
  its own WP rather than a fold. Next: the first task.
