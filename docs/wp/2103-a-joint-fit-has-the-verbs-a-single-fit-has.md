# WP-2103 — a joint fit has the verbs a single fit has

Milestone: parametric · Status: ✅ 2026-12-23 — a joint fit holds, ties, sets, frees and restarts as a single fit does, `refine_joint` passes on `staged=` (#2562), and the scan recipe runs (PRs #1643, #2238, #2454, #2464, #2578; follow-ups #1649)
Depends on: 2102 soft; 2081 soft (how a series holds what the setup fixes)

## Goal

A user steers a joint fit the way they steer a single fit. They can hold a parameter,
tie one, set a value, refit from where the last fit ended, and ask for a profile
interval, on the object they already have.

## Context

`MultiHistogramRefinement` has seven public members: `fit`, `fitted_instruments`,
`fitted_structures`, `n_histograms`, `parameters`, `parametric` and `report`. `Refinement`
adds `set_vary`, `set_values`, `add_variable`, `tie`, `tie_equal`, `untie`, `hold`,
`unhold`, `run_stage` and `profile_interval`, and a history. So on a joint fit the only
steering is the `sharing=` map and `parametric=` at construction, and a plan.

The maintainer's ruling of 2026-11-03 bears directly: a series calibrates the setup and
holds it through the series. On a joint fit today that hold has no verb.

The tie has a named customer. WP-1325 had to hold WO₃'s one B per pattern at the chain's
value because a joint fit has no tie verb (`1325-measure/wo3_ramp.py`), where the chain
writes `tie_equal(...biso, "vars.B")`. The milestone's WO₃ row needs that B refined.
`SharingMap.is_shared` treats a `vars.` path as shared, so that line would give one B
across every pattern. WO₃ wants one per pattern. So its tie takes one atom's biso as the
source in each pattern, or 1964's variable per pattern once that lands.

An expert's habits set the bar. In TOPAS they edit a `prm` flag and reruns from the stored
values. `load_save_locals` (v8 onwards, formerly `use_stored_values`) writes each
pattern's local values to a file and reads them back on a restart (Durham tutorial 9.4).
A 100-pattern refinement is rarely right on the first run, so a restart that loses the
per-pattern values costs a whole fit.

The seams:

- `params/multi.py`, `MultiParameterTable`: the shared table. `_canonical` already
  maps a per-histogram path to its shared column.
- `refine.py`'s verbs auto-commit history nodes. A joint fit has no history, so a verb
  here records nothing of that kind. Say what stands in for it, or nothing does.
- A hold is read by `ParameterTable.set_vary` from `Entry.held`, in the table and never
  at the call site (root CLAUDE.md § A hold). Keep that.
- A user tie survives a rebuild through `Refinement._ties`. The joint table needs the
  same authority.

[WP-2081](2081-how-a-series-holds-what-the-setup-fixes.md) is a design discussion about
the chain, and its answer on what "held" means should govern here. Read it first.

**Owed to WP-2101 (2026-11-19), done 2026-11-20: a joint fit's hold silences `VARIABLE_NOT_FREED`.**
The code names each parametric equation whose coefficients no plan stage freed. In a
single fit, a coefficient the caller holds is left out, read off the table with
`ParameterTable.held_by` (maintainer's ruling 2026-11-19, option (a)). This PR added the
joint fit's `hold`, so `joint._parametric_not_freed_diagnostics` now leaves out a held
coefficient the same way, read off every table the row lives in through
`MultiParameterTable.held_by`; a coefficient at `vary=False` that nobody holds still
warns. `test_joint_verbs.py::test_a_held_coefficient_is_not_named_as_one_no_stage_freed`
goes red with the filter removed.

## Non-goals

- A history DAG for a joint fit.
- `run_stage` on a joint fit, unless the restart task shows it is the cheaper shape.
- Variables at construction: `variables=` is [1964](1964-a-parametric-equation-the-user-writes.md)'s.

## Tasks

- [x] Survey which verbs an expert reaches for, from the two Durham inputs and the
  TOPAS and GSAS-II sequential docs. Write the keep and decline list here, each decline
  with its reason. (§ The survey below.)
- [x] `hold`/`unhold`, reported through `blocked_by_hold` as a single fit is.
- [x] `tie`/`tie_equal`/`untie` across patterns, or a refusal naming `declare=`. A
  source atom in each pattern works, as WO₃'s protocol needs.
- [x] `add_variable` on a joint fit, or a refusal naming `variables=`.
- [x] `set_values` by canonical path.
- [x] A restart: refit from the last answer, per-pattern values and coefficients both,
  in process and from a saved result. The bar: a converged fit restarted stops in one
  stage and moves nothing by more than 0.01 esd.
- [x] Manual: `reference/joint.md`, and the partition in `tests/api_surface.py`.
- [x] Skill: the series reference's joint row.
- [x] `run_stage`, `profile_interval`, `remove_variable` and `checkout` are refused by
  name with the reason, as the parametric milestone's row for this WP asks
  (`docs/milestones/parametric.md` § Acceptance). A test calls each. WP-2332's
  `check_rigid_bodies` refusal is the shape copied. (Added 2026-12-13, split 2026-12-21.)
- [x] `set_vary` gets the same answer, a refusal or a verb. *(A verb. WP-2341 built it in
  PR #2464, merged 2026-12-23; its tests are the joint ones in `test_fit_from_flags.py`.)*
  (Split from the task above, 2026-12-21.)
- [x] `refit`'s restart stage runs at the last stage's `restraint_weight_scale` and
  `ftol`, as a single fit's warm refit does (`strategy/refit.py`). `StageResult`
  records neither weight, so the object keeps what it needs from the fit. A test
  restarts a converged restrained fit at c_w ≠ 1 and moves nothing past 0.01 esd.
  Live since PR #1492 merged (2026-12-13). (Added 2026-12-13.)
- [x] *(On WP-2341's branch, PR #2464, 2026-12-22; lands with it.)* A stage whose glob reaches a held coefficient's target reports the hold
  (`blocked_by_hold`, `HOLD_BLOCKED_PLAN`). Found 2026-11-20 and not re-measured since:
  reproduce it first, and check whether a single fit shares it. (Added 2026-12-13.)
  **Waits on WP-2341 / PR #2129.** Reproduced 2026-12-21; the measurement is in that
  session's handover entry (2026-12-22).
- [x] `reference/joint.md` § Profile scan said `JointRefinement` "keeps no history and
  has no `set_values` or `hold` verb", false since PR #1643. The sentence now says only
  that it keeps no history. Mike flagged it in PR #2238. (Added 2026-12-20.)
- [x] Rewrite the joint scan recipe around the verb that keeps a row fixed, and run it.
  The recipe is `guides/scan.md`, run by `examples/guides/scan.py`, and
  `reference/joint.md` § Profile scan links it. (Split from the task above, 2026-12-21.)
- [x] Issue #1649 item 1: `profile_interval` on a joint fit, behind the single fit's
  search. (Added and done 2026-12-25.)
- [x] Issue #2562: `refine_joint` takes `staged=` and drops it. Pass it on, find any other
  public argument that is dropped, and add the test that sees one. (Added 2026-12-23.)

### The survey (2026-11-17)

Sources: `docs/practice.md` (GSAS-II's sequential run, its Hold constraint, "Copy flags",
`Copy2Next`, checked in source there), this WP's Context on TOPAS (`prm` flags edited and
rerun from stored values, `load_save_locals`), and the WO₃ protocol of
`docs/wp/1964-measure/wo3_formula.py`. No web source was read in this session.

**Kept**, each built on `JointRefinement`:

- `hold`/`unhold`: GSAS-II's Hold constraint ("will not be varied, even if vary flag is
  set") and the calibrate-then-hold practice the 2026-11-03 ruling names.
- `tie`/`tie_equal`/`untie`, linear and `expression=`: GSAS-II's equivalences and TOPAS's
  `prm` equations; WO₃'s one B per pattern tied across the sites.
- `add_variable`: TOPAS's `prm`, which a tie names.
- `set_values`: editing a stored value before a rerun, as an expert edits an `.inp`.
- `refit` (the restart): TOPAS's rerun from stored values (`load_save_locals`) and
  GSAS-II's start from an earlier run's results.

**Declined**, each with its reason:

- `set_vary` (*superseded 2026-12-23: WP-2341 gave a joint fit the verb*): a plan replaces the vary flags (WP-1208), so a joint fit frees through its
  plan's globs and keeps a row fixed through `hold` (#1205's ruling stays for this verb).
- `run_stage`: `refit` is the cheaper shape for the restart task (one stage at the
  answer's window fraction) and a plan stage covers the rest (Non-goals).
- A history (`checkout`, nodes): a Non-goal; `parameters()` carries `held` and `user`
  ties, and the stages carry `blocked_by_hold`, in its place.
- `profile_interval` (*superseded 2026-12-25: built, #1649 item 1*): the Goal names it, but no task does, and a joint profile refits the
  whole stack per point. Filed as a follow-up issue.
- `remove_variable` (*superseded 2026-12-25: built, with `untie` of a formula, #1649
  item 2*): a variable lives in every pattern's table, which cannot drop a row
  without a rebuild; no task asks for it. The same limit makes `untie` refuse a formula
  tie (the follow-up issue covers both).
- GSAS-II's "Copy flags" across patterns: a bare glob already reaches every pattern's
  row, so it is the default spelling here.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_multi_histogram.py tests/test_parametric_series.py tests/test_manual_api.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1325 (the joint path), WP-1435 (the hold), WP-1070 (user ties), WP-2081.

## Handover log

- **2026-12-25 (a saved result's ranges)** — A joint fit restarted from a saved result now fits
  each scan over the range that result records. It stopped and asked for the range before. By a
  ghostshift runner, branch `leftovers-1225`.
  - *Settled by Claude under the weights' own convention* (Rule 5, Convention): the restart already
    reads the weights from the result, and `PatternResult.fit_range` has held the range since
    schema 0.63. A bank's range is in no result, so a cut bank still asks. The caller's own
    range wins, for the patterns of the axis it names.
  - *Siblings.* Passing `tof_limits` alone to a mixed fit's restart dropped the scans' ranges, in
    process too. A scan read again without its excluded regions was asked for a range the fit never
    had, and the refusal now names the regions. A single fit restarts from its history, whose
    state holds the range, and a series has no restart from a saved result.
  - *Next.* Nothing here.

- **2026-12-25 (the interval)** — A joint fit can now give the refined range of one parameter,
  shared or a pattern's own. Issue #1649 item 1, by a ghostshift runner, on branch
  `joint-interval-1225`, stacked on `joint-untie-1225` with `refit-scatter-1225` merged in.
  - *Done.* One search serves both fits. `strategy/parameter_interval.py` asks the fit for its
    tables, a trial, a refit and the statistics its threshold is scaled from, and
    `JointRefinement` answers. A refit runs on the fit's own peak windows, σ and weights.
    `profile_interval` takes `cancel=` on both fits.
  - *Settled by Claude, with a blind check agreeing on all six.* The threshold is scaled by
    χ²_red·f² of the weighted sum the solve minimises, as the joint esd is (Rule 5,
    Convention). Since 2026-12-25 f is read on Δ/σ, without the weights, in both. The esd keeps its one scale. No diagnostic for unequal patterns, since each
    pattern's χ²_red is on the result. A refit holds what the fit held (WP-2018 Q8). `node_id`
    is `None`.
  - *Measured* (Windows, Python 3.12, `[dev]`; `2103-measure/interval_coverage.py`, 100 seeds a
    case). The 95 % interval held the truth for 97 % of interior rows with right σ, 99 % with the
    X-ray σ halved, 97 % with that balanced by weights, and 94 % at weights (1, 4), where the
    oxygen x fell to 87 %. With f read on Δ/σ (2026-12-25) the two weighted cases read 98 % and
    92 %, the oxygen x 86 %. A width with its truth on the floor of 0: 99-100 %, and 99 % with
    the truth one esd above it. Predicted by the sandwich and found, sd of (value − truth)/esd
    for the oxygen x: 0.60 and 0.55 with the X-ray σ halved, 1.17 and 1.24 at weights (1, 4).
    20 refits and 1.0-1.1 s for a two-sided interval, 14 parameters and 4000 points. A single
    fit's two intervals are bit-identical to the base's.
  - *Not built.* A joint fit computes no interval unasked beside a moment angle. That is Mike's.
  - *Gates.* Joint, multi, comparison, interval, window, limits, bounds and example files with slow
    rows: 1059 passed, 9 xfailed, 2 failed. Tree-wide, manual, audit, skill, QPA, moment and
    rigid files, fast rows: 2783 passed, 69 skipped, 5 failed. All seven were fixed and passed on
    a rerun. One was not this change's: `_lebail_at_cap` (`refit-scatter-1225`) had no row
    in `joint.DIAGNOSTIC_SCOPES`, added here. Not run: the full suite. The printout is unchanged
    against the base. Sphinx `-W -E`, ruff, Vale and CI's delta checks are clean.
  - *Next.* Nothing here. Whether the joint esd should take a scale per parameter is written up
    for Yue, with a pick of no change.

- **2026-12-25** — A joint fit can now take back a formula tie and a named variable, as a
  single fit can. Before, the caller had to build the fit again. Issue #1649 item 2, by a
  ghostshift runner, on branch `joint-untie-1225`. Item 1, a joint profile interval, is open.
  - *Done.* No table is rebuilt. `ParameterTable.remove_expression` drops the formula's block
    and gives each follower (a cubic `b` and `c`) the tie it had, and `remove_parameter` drops
    the variable's row. A fit after both equals, bit for bit, the fit of an object built
    afresh at the same values
    (`test_untie_releases_a_formula_and_the_symmetry_ties_come_back`).
  - *Done.* An `untie` the column build refuses now puts every table back. A row set
    `vary=False`, given a formula and released, can be freed again: the formula had left a
    second hold on it that nothing cleared.
  - *The joint fit's own refusal.* A variable that a parametric equation reads stays, since
    the equation lasts as long as the fit.
  - *Gates* (Windows, Python 3.12, `[dev]`, no jax or torch; the whole branch): joint, multi, tie,
    variable, suggest, solver-bound and GSAS reader files with slow rows, 2766 passed, 195 skipped,
    2 xfailed. Tree-wide, report, solver and Pawley files, fast rows: 4645 passed, 8 skipped, 1 xfailed
    and 1 failed, the joint page 15 characters over its size cap. It was cut, and the manual, docs and
    skill files then gave 381 passed, 1 skipped. The printout is unchanged against the stack.

- **2026-12-23** — This WP is closed. Asking the one-call joint fit to refine everything at
  once now does that. Before, it accepted the request and refined in stages without a word.
  A test now fails if any public call takes an argument and never uses it, and this was the
  only one. The manual has a guide to scanning one parameter of a joint fit: it shows how χ²
  rises on each side of the answer, and so whether the quoted esd can be trusted. The old
  recipe told the reader to stop at a rise of the wrong size. PR #2578, by a ghostshift
  runner. It merged on 2026-12-24 through #2598.
  - *Done.* `refine_joint` passes `staged=` to `fit` (issue #2562). Two tests failed on the
    parent for the reason the issue gives: `test_staged_reaches_the_fit_through_every_one_call_form`
    and `test_every_public_argument_is_read`. A value `staged` cannot take is now refused by
    each one-call form before a model is compiled (`test_a_bad_staged_is_refused_before_any_work`).
    The default `staged=None` is unchanged, so no call that left it out moves.
  - *Done.* `set_vary` needed only a check. `JointRefinement.set_vary` came with PR #2464 and
    its joint tests pass. `reference/joint.md` still said a joint fit has none. That sentence
    is gone. The two faults the 2026-12-22 entry left (a hold on an equation's target, the
    1σ rise) are closed too, the first by WP-2341 and the second here.
  - *Done.* The scan is `guides/scan.md` with the script `examples/guides/scan.py`. It fixes
    the row with `set_vary(path, False)`, then calls `set_values` and `refit(result=best)` at
    each grid value. It is a guide because the reference page passed the manual's
    50 000-character page cap with it. `JointRefinement.profile_interval`'s refusal names the
    guide.
  - *Measured* (Windows 11, worktree `.venv`, `[dev]`, Python 3.12). On the guide's X-ray and
    neutron corundum pair, B(O) scanned at -2, -1, 0, 1 and 2 esd gives rises of 3.86, 1.00,
    0, 0.97 and 3.99 in the unit χ²_red·f², f being `esd_inflation`. A parabola gives 4, 1,
    0, 1, 4, so the scan and the esd agree.
  - *Measured.* A restart moves a fit whose last stage moved its peaks. In that pair the
    wavelength stage shifts the neutron peaks by 300 ppm inside frozen windows, and `refit`
    then moves `pattern.1.instrument.profile.y` by 0.28 esd. A second wavelength stage, or a
    correctly declared wavelength, brings the move to 0. So the 0.01 esd bar holds for a fit
    whose windows stand where its peaks ended, and the guide starts its scan from a `refit`.
  - *Not generalised.* The new test reads public functions, methods and constructors. It sees
    an argument the body never names. It does not see one that is read and then not passed
    on, or one in a private helper. `ruff --select ARG` lists 56 unread arguments in `src`,
    and `staged` was the only one on a public call. An option a wrapper lacks altogether
    (`refine_joint` has no `leave_one_out=`) raises `TypeError`, so it is no silent miss.
  - *Settled by Claude.* The 1σ rise is χ²_red·f² and not 1, under Rule 5, *Convention*:
    `Refinement.profile_interval` and the reported esds use it. The recipe is a guide and not
    a reference section, under the manual's page cap.
  - *Review.* `/code-review high --fix` found nothing in `src` and six points in the page, the
    script and the tests, all taken. The page gained the reading for a fit with `weights`, the
    row to scan when a row follows another, and the way back after a scan.
  - *Checks.* The fast suite, on the branch with `main` `a3cef7741` merged: 21294 passed, 632
    skipped, 36 xfailed, 0 failed. After it, `test_api_choices.py` began to derive the public
    surface once for its three readers (the file went from 60 s to 19 s, 62 passed) and a later
    `main` was merged, which touches only the HDF5 reader outside `docs/`. The suite was not
    repeated. The five added cases cost 2.6 s with the surface derived.
    The joint tests, slow rows included, with the acceptance command's files: 500 passed. The
    manual, guide-script and docs tests with the touched files: 372 passed, 1 skipped. Ruff
    and Vale report no error, and `tests.reader_output` exits 0. The full suite was not run
    here. The shift lead starts the branch nightly.
  - *Generality.* No heuristic added; `tests.audit_delta` shows no change.
  - *Next.* Nothing here. Issue #1649 holds what is left: a joint profile interval, taking a
    formula or a variable back, and the mirrored WO₃ run. PR #1622 documents `staged` on
    `refine_joint` as "accepted and not passed on", which this makes false, so its owner
    drops that text.

- **2026-12-22** — A person who calls a single fit's verb that a joint fit does not have now
  reads what to do instead, for four of the five verbs. The manual no longer says a joint
  fit has no `set_values` or `hold`. Everything about holding or freeing a parameter was
  taken out of this session's scope: another session (WP-2341, PR #2129) is replacing holds
  with a refine setting per parameter, and the joint fit comes after it. PR #2454, by a
  ghostshift runner.
  - *Done.* `JointRefinement.run_stage`, `profile_interval`, `remove_variable` and
    `checkout` raise `NotImplementedError` with the reason and the route, in
    `check_rigid_bodies`' shape. Tests:
    `test_a_verb_the_joint_fit_declines_is_refused_by_name` and
    `test_the_routes_the_refusals_name_run`. The false sentence in `reference/joint.md`
    § Profile scan is corrected.
  - *Not done, waiting on WP-2341 / PR #2129.* `set_vary`, the held coefficient's report,
    and the scan recipe. Each has its own unticked task. They were built and tested here
    before the scope cut and never committed.
  - *Measured* (macOS arm64, worktree `.venv`, `[dev]`, Python 3.12). The held-coefficient
    finding reproduces on `main` `0a8093768`. The case is the LaB6 pair of
    `test_joint_verbs.py`, atom 0's Biso on a polynomial of T, `vars.b_0` held and a stage
    freeing `phases.*.atoms.*.biso`. `freed` lists `vars.b_1`, `blocked_by_hold` is empty and
    no `HOLD_BLOCKED_PLAN` is raised. An expression equation's held variable, and a held
    variable under a tied row, are as silent. A single fit does not share it, since a glob
    on a tied row there never frees the variable. The cause: `MultiParameterTable.set_vary`
    matches a glob through `_parametric_reached`, and `blocked_by_hold` does not.
  - *Found, not fixed.* `JointRefinement.hold` on an equation's **target** marks the row
    held, and the next fit still moves it (0.5 to 0.50037) with nothing reported.
    `Declaration(held=)` refuses the same row. A blind `decision-check` picked a refusal
    naming the coefficients for this, and the coefficient as the name `blocked_by_hold`
    reports. Whoever takes the joint fit under WP-2341 decides both.
  - *Found, not fixed.* § Profile scan reads its 1σ range where "χ² rises by 1", from
    `RefinementResult.statistics`. `Statistics.chi2` is the reduced χ², so that rise is the
    wrong size by the degrees of freedom (12185 on the LaB6 pair). The curve to read is
    `chi2 * (n_points - n_free_parameters)`. Scanned that way over ±2 esd, a rise of reduced
    χ² times `esd_inflation` squared gave a half-width of 0.02752 against the free fit's esd
    of 0.02749. It belongs to the recipe task.
  - *Review.* `/code-review high --fix` found two faults in the refusals' text, both fixed.
    A plan of one stage frees that stage's rows alone, where a single fit's `run_stage`
    keeps the earlier ones free. `refit(result=)` brings a kept result back whole only on an
    object built again.
  - *Checks.* The fast suite before `main` was merged in gave 19238 passed, 590 skipped, 31
    xfailed and 1 failed. The failure was this branch's: `test_api_choices.py` wants a `path`
    argument to say it is a dot-path. It is fixed, and that suite was not run again whole.
    On the fixed tree with `main` `f209fbdf8` merged, twelve files that read this surface gave
    752 passed, the acceptance command's three among them. CI runs the rest. The 5 added
    tests cost 2.3 s. CI's lint steps passed and `tests.reader_output` exited 0. The full
    suite was not run: only refusals and prose changed.
  - *Generality.* No heuristic added; `tests.audit_delta` shows no change.
  - *Next.* Nothing here until PR #2129 merges and WP-2341 reaches the joint fit. Then the
    three waiting tasks, re-read against the setting that replaces the hold. #1649's items
    stay on the issue.

- **2026-12-20** — Mike's PR #2238 merged on 2026-12-20 as `f65958f25`, after
  review. A restarted joint fit now solves at the restraint weight and tolerance its
  last stage ran at, so a restrained fit at a weight other than 1 restarts in place.
  An edit since the fit now clears the old esds, as in a single fit. A restart leaves
  out a row the caller holds, so it no longer reports a hold about a stage the caller
  never wrote. Two of the 2026-12-13 tasks are still open, and the review added a third.
  Post-merge bookkeeping by a ghostshift runner, PR #2429.
  - *Done.* The restart task is ticked. Its tests are
    `test_refit_solves_at_the_closing_stages_tolerance` and
    `test_refit_restarts_at_the_fits_restraint_weight` in `test_joint_verbs.py`, each
    in process and from a saved result. The PR also closed two items carried in the
    2026-11-22/23 entry. Round 1's point 4 is done: every editing verb calls
    `_invalidate_fit()`, and `refit()` restarts from a private handle the fit sets
    (`test_an_edit_since_the_fit_clears_its_esds_and_refit_still_restarts`). The
    restart drops held rows from its `free` list
    (`test_a_restart_after_a_hold_leaves_the_held_row_out_of_its_stage`). That is a
    different case from the held-coefficient task, which stays open.
  - *Measured by the review* (Windows 11, Python 3.12, the review bench's `[dev,jax]`
    venv, the PR merged onto `main`). The touched files gave 537 passed, 1 skipped,
    0 failed. Stacked with PR #2236, the fast suite gave 19229 passed, 369 skipped,
    31 xfailed, 0 failed. The slow suite gave 1034 passed, 28 skipped, 18 xfailed,
    1 xpassed and 1 failed. The failure is the known
    Windows-only `test_distortion_block_machinery.py` row, which fails on plain
    `main` too. `tests.reader_output` exited 0. Nothing was run in this entry's PR.
  - *Follow-up from the review.* `reference/joint.md` line 299 still says the joint
    fit has no `set_values` or `hold` verb. It is a task now (§ Tasks, dated), since
    this WP owns it and stays open.
  - *Next.* The named refusals first, then the held-coefficient report after
    reproducing it, then the scan recipe. #1649's three items stay on the issue.

- **2026-12-13** — **Kept open, settled by Claude** (a ghostshift runner, PR #2209).
  The 2026-12-07 Status line sent the close to the maintainer. A Claude session wrote
  that line, so under the maintainer's rule of 2026-11-22 a clear answer is settled
  here. Measured, the answer is that the WP is not done. Its row in the parametric
  milestone's acceptance asks that each declined verb be refused by name with its
  reason, and on `main` none is. A joint-fit user who calls `set_vary` or
  `profile_interval` gets Python's bare `AttributeError`, which names no route. Two
  other gaps had no owner, so they join the tasks too.
  - *The call.* Close now, or stay open? Settled by Claude under a written acceptance
    row (`docs/milestones/parametric.md` § Acceptance, the 2103 row) and the fold-first
    rule (`docs/wp/TEMPLATE.md`: fold into the open owner, never into a closed WP).
    Options weighed: close and file the gaps in a new WP; keep open with the gaps as
    tasks; leave the call to the maintainer; close and loosen the milestone row so the
    manual's prose counts as the refusal. No trigger sends it to him: no default,
    release, deletion, stored format or rule reading. A blind `decision-check` agent,
    given the evidence and options without the pick, chose keep-open, "a lean close to
    clear". Its reason: the open owner of the gap is this WP, and closing it to file
    a new WP for five stub refusals is churn. Loosening the row lost on Rule 4 (*A
    new API* names its likeliest misuse) and on convention, since WP-2332 already
    refuses a verb the joint class lacks by name. It also asked that the held-coefficient
    finding become a task, since no WP or issue held it. Taken.
  - *Measured* (Mac arm64, worktree `.venv`, `main` `42599302e`): `JointRefinement`
    has no `set_vary`, `run_stage`, `profile_interval`, `remove_variable` or `checkout`
    attribute and no `__getattr__`.
  - *Done.* Three tasks added (§ Tasks, dated). The restart gap was carried in the
    2026-11-22/23 entry as "owed to whichever of this PR and #1492 merges second,
    tracked in WP-1995's `### Inherited`". #1492 merged second, today, without
    touching `refit`, so the gap is live. It is a task here rather than a WP-1995
    mailbox entry, since this WP owns `refit` and stays open. WP-1995's 2026-12-13
    entry says so. Nothing else was run.
  - *Next.* The named refusals first: they are small, they meet the milestone row, and
    a test fixes each. Then the restart's c_w and `ftol`, then the held-coefficient
    report after reproducing it. #1649's three items stay on the issue.

- **2026-12-07** — PR #1643 merged from outside (a ghostshift runner, close-only PR
  #2068). A joint fit now has `hold`, `tie`, `add_variable`, `set_values` and `refit` on
  `main`. Every task is ticked. The status stays 🔄 because closing this WP is the
  maintainer's call.
  *Done.* Merged on 2026-12-07 as `7b8a20cfe`. The status line now says merged. No task
  box changed. Not run here.
  *Next.* The maintainer closes the WP. The follow-ups live on issue #1649 (open): the
  mirrored WO₃ run, a joint profile interval, and taking a formula or variable back.

- **2026-11-22/23 (review rounds on #1643)** — Round 1 (d338b5147): a tie whose source is
  a scaled size row is refused in `MultiParameterTable.tie` with `apply_value_scale`'s
  sentence (the coefficient it wrote decoded short by the source's scale in every pattern
  after the first); `refit(result=)` leaves a value the caller set and held; it refuses a
  refined row with no place on the object; `user_variables` removed. Round 2 (fced1628a):
  `refit(result=)` refuses a result of another pattern count; `refit` restarts under the
  fit's own `PatternResult.weight` and `two_theta_limits`; `RIGID_BODY_PARTIAL_TURN`'s
  joint remedy names `hold`, `tie_equal` and `tie`; `reference/joint.md` lost a stale
  `HOLD_BLOCKED_PLAN` row; the release fragment `1643.new.md` added. Round 3, Yue's two
  answers: (1) a held row the caller never set takes the saved value under
  `refit(result=)`; the value the caller set wins. `MultiParameterTable.set_values` records
  the rows it wrote in `user_set`, and the restart writes through `write_values(record=False)`
  so its own writes never count. Test `test_refit_writes_the_saved_value_into_a_row_held_but_never_set`.
  (2) A scoped name of a row tied onto per-pattern sources (`Declaration(per_pattern=[
  "phases.0.cell.a"])` on cubic LaB6, where `parameters()` prints `pattern.1.phases.0.cell.b`)
  resolves through `row_path` in `places()` and `hold`, so `set_values` and `tie` give
  that row's own reasons instead of "one column every pattern shares", and `hold` holds
  pattern 1's row alone. `hold` of a literal that names no row raises. Tests
  `test_a_scoped_name_of_a_row_tied_onto_per_pattern_sources_is_that_patterns_row` and
  `test_hold_of_an_unknown_literal_raises` (the second already held on the parent: a guard).
  Carried, not built here: the restart stage copies the last stage's window fraction but
  not its `restraint_weight_scale` or `ftol`, harmless while a joint fit refuses restraints;
  it is owed to whichever of this PR and #1492 merges second, tracked in WP-1995's
  `### Inherited` or #1492's description. Round 1's point 4 (a stale esd beside a
  `set_values` value) stays the follow-up, needing a private restart handle.

- **2026-11-20 (post-close, WP-2101's owed item)** — A coefficient the caller holds in a
  joint fit is no longer named by `VARIABLE_NOT_FREED`, as in a single fit; one nobody
  freed or held still is. `joint._parametric_not_freed_diagnostics` reads
  `MultiParameterTable.held_by` (new: each table's `held_by` over the row's places). When
  some of an equation's coefficients are held, the message counts over the rest. Test
  `test_a_held_coefficient_is_not_named_as_one_no_stage_freed`, red with the filter
  removed. Reader output unchanged (`tests.reader_output`, exit 0). Found, not changed:
  a stage whose glob reaches a held coefficient's *target* records no `blocked_by_hold`,
  so a held equation coefficient raises no `HOLD_BLOCKED_PLAN`.

- **2026-11-17** — A joint fit can now be steered by hand the way a single fit is. A
  person can hold a calibrated setup through every pattern, tie each pattern's sites to one
  B (WO₃'s protocol) or to a variable of their own, set values, and rerun a converged fit
  from its answer in one stage, in process or from a result saved to JSON. Nothing a joint
  fit already did moves: the reader output is unchanged, and the new hold report fires only
  on a caller's hold. Left for #1649: a joint profile interval, taking a formula tie or a
  variable back, and the mirrored WO₃ run.

  *Done.* `JointRefinement.hold`/`unhold`/`tie`/`tie_equal`/`untie`/`add_variable`/
  `set_values`/`refit`, each a thin call onto `MultiParameterTable`, which holds the
  registers (`user_holds`, `user_ties`), the authority every stage reads.
  Rows are named as `parameters()` prints them. A bare tie target is tied in every pattern,
  each to its own source; a source in another pattern, a bare target onto one pattern's row,
  and a shared target onto a per-pattern source are refused naming `declare=`. A stage glob
  reaching a row tied onto a variable frees the variable, as a parametric expression's are
  freed (`_parametric_reached`), unless it is declared `vary=False`. `_hold_diagnostics`
  moved from ABSENT to FIT in `joint.py`'s placement table: a joint result now says
  `HOLD_BLOCKED_PLAN`. `parameters()` marks a caller's tie `user=True`. `refit` runs one
  stage, `"restart"`, through a private `_RestartPlan` whose stage compiles at the window
  fraction the answer's last stage ran at, with no closing stage. The WP-1964 inherited case
  is `test_a_tie_onto_an_expression_variable_drops_that_pattern_from_the_form_test`. The
  survey is in § Tasks.

  *Measured* (macOS arm64, worktree venv `[dev]`, Python 3.12). The restart bar: 1 iteration,
  0.0 esd moved, in process and from saved JSON, on the cheap LaB6 pair; a one-stage restart
  at the default window fraction moved 2.9 esd, which is why `_RestartPlan` exists. Positive
  arm: `cell.a` set 50 esd off comes back within 3e-5 esd in 4 iterations. Form test on the
  five-pattern line: 5 patterns, 3 dof untied; 4 and 2 with pattern 4's background tied onto
  `vars.c0`. `tests/test_joint_verbs.py` is 19 tests, about 6.5 s serial. Related files
  (multi_pattern, parametric_series, manual_api, multi_diagnostics, audit_table,
  parametric_expression, joint_report) 410 passed serially before the review fixes. On the
  workstation (venv rietx-py312, Linux): canary gs2103c 113 passed in 36 s on d60b979bc.
  Its fast suite was paused for memory beside other jobs and not re-admitted for 20 min, so
  it ran on the Mac instead (`-n 4`, behind the shared suite lock): 14706 passed, 432 skipped,
  32 xfailed, 0 failed, on d60b979bc plus this entry. Added tests: 3.5 s in all. ruff clean; Vale 0 errors; `python -m tests.reader_output` exit 0.

  *Review.* A read-only reviewer found three bugs, each fixed with a test that fails on the
  parent (d60b979bc): a tie on a shared size row ignored the WP-1131 value scales (it is now
  written in each pattern's units, and a formula on such a row is refused); `unhold` missed
  per-pattern rows a bare `hold` had held; and a refused formula could stay installed in an
  earlier pattern's table (every table's refusal is now asked of a copy first).

  *Decisions.* Inherited from WP-2101: the mirrored WO₃ run moves out of this WP to #1649,
  and which spelling of one B per pattern the milestone row judges (this WP's tie, or
  WP-2101's formula). Decided 2026-12-01: the WO₃ row judges the tie spelling (the input's
  own protocol; root CLAUDE.md, Conventions). `add_variable` defaults
  to `vary=True`, unlike `Refinement.add_variable`, matching the constructor's `variables=`
  rule that a stage frees a variable through the rows it drives.

  *Gotchas.* A joint fit's per-pattern tables are never rebuilt, so the registers stand in
  for `Refinement._ties` only as the list `untie`/`unhold` read; a formula or a variable
  cannot be taken back (#1649). `tie_equal` with `pattern.*.` raises a plain int-conversion
  error rather than a worded refusal.

  Next: #1649's three items, the WO₃ decision first, since it sets what the milestone row
  judges.

- **2026-11-04** — Filed on the opening of the milestone. No open WP owned it: 2081
  discusses the chain, whose surface differs, and 1325's task "Ties and variables reach
  the joint table" is closed and shipped no verb. Member lists read from the tree that
  day. Next: the survey.
