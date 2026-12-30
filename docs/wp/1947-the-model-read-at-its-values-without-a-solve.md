# WP-1947 — the model read at its values, without a solve

Milestone: unscheduled · Status: ✅ 2026-12-19 — `Refinement.evaluate`, `reflection_table(data)` and `background` read the model at its values without a fit or a write, and a new stage refuses `max_iter < 1`; merged in PR #1640 (2026-12-15), closed in PR #2380; two follow-ups in issue #1652
Track: Render what the fit already knows
Depends on: —

## Goal

A caller can evaluate a refinement at its current values, read its
reflection list and read its background, all before any fit and without
changing the refinement's state. Each is a documented call with a test
that says what it returns.

## Context

**The reports (issues #890, #891, #894).** One application developer
embeds rietx in a desktop app and needs three things before a fit:
- #890: the statistics (and for Pawley the extracted intensities) at the
  starting values. They pass `RefinementPlan(stages=[Stage("evaluate", [])])`
  and ask whether that is meant to stay, or for `evaluate(pattern)` or
  `max_iter=0`.
- #891: a reflection list (hkl, d, 2θ, multiplicity, line) to draw ticks.
  `reflection_table()` refuses before a fit, so they run their own gemmi
  extinction code, which could disagree with rietx's.
- #894: the background alone. They set `phases.0.scale` to 0, call
  `predict`, and restore it in a `finally`.

All three read the compiled model at fixed values:
`compile_model` → `ParameterTable.decode(x0())` →
`CompiledModel.{evaluate, background, phase_peaks}`
(`model/forward.py:1955`, `:815`, `:1518`). Today the only public way to fill
`Refinement._model` and `result_` without a solve is the empty stage.

**What the tree does, checked at `d80ca5f4`** (scripts in the 2026-10-11
triage's scratchpad; numbers from a synthetic LaB6 pattern):
- **The empty stage works and nothing documents it.** `fit(plan=
  RefinementPlan(stages=[Stage("evaluate", [])]))` returns `status=
  "converged"`, `n_free_parameters=0`, stage `n_iterations=0`, values
  unchanged, and no esds. It writes two history nodes, and a run directory
  unless `telemetry=False`. The package itself uses it: `io/recipe.py:1363`
  builds `Stage("recipe", [])` and says so with `RECIPE_NOTHING_REFINED`.
  `tests/test_qpa_multimodal.py:141` runs it and the skill's `judging.md`
  uses it. No manual page documents it, and no test asserts what the result
  holds.
- **Under Pawley or Le Bail the empty stage is not "nothing fitted".** Pawley
  ran 10 iterations on the intensity block and Le Bail runs its update
  cycles. That is the extraction #890 asks for at the start values, so
  `max_iter=0` cannot serve those modes.
- **`max_iter=0` is refused by scipy, not by rietx.** A stage that frees
  anything with `max_iter=0` raises `` `max_nfev` must be None or positive
  integer. `` (`optimize/least_squares.py:1716`, `max_nfev = max_iter *
  NFEV_PER_ITERATION`). The message does not name `max_iter`.
  `schemas/plan.py` and `strategy/staged.py` put no lower bound on it. An
  empty stage with `max_iter=0` is accepted, through the `len(x0) == 0` early
  return. Under `solver="lm"` it is accepted as one evaluation with status
  `max_iter`. WP-1938 makes LM the default, so the refusal would turn into
  a quiet `max_iter` result. Its Inherited has a note.
- **A zero-stage plan is refused**, and its message sends the caller to
  `ref.predict(pattern)`.
- **`predict` returns only an ndarray** (`refine.py:4954`). It has no
  `components=`, and it refuses Le Bail and Pawley before a fit
  (`refine.py:5002`), since their intensities come from a fit.
- **Reflections.** `Refinement.reflection_table()` raises `call fit()
  first` (`refine.py:5327`), as do `report`, `summary` and `write_cif`. The
  exported `rx.reflection_table(model, values, structure)` gives the same
  rows from a `CompiledModel`, which only `compile_model` builds, and neither
  is exported. With one, the rows (hkl, line, 2θ) match an empty-stage fit's
  `reflection_table()` exactly. `crystallography/symmetry.py:1320
  generate_reflections` uses the same gemmi absence test and is not
  exported. For drawing, `PatternData.plot(model=ref)` already draws ticks
  with no fit, from `viz/snapshot.py stage_ticks`, which applies
  `zero_shift` and not the displacement. That defect is WP-1908's, so a new
  rows function builds on `phase_peaks`, as `reflection_table` does.
- **Background.** `Refinement(Structure(phases=[]), instrument).predict(data)`
  equals the scale-zero workaround to 0.0 and touches nothing. The manual
  mentions it in passing (`using/files.md`, § the NO_PHASES block). After a
  fit, `result.y_background` matches too. On a fitted refinement the
  workaround's `set_values` writes two `set_value` nodes and clears
  `result_` (`refine.py:2452-2459`).

**Two neighbours decide part of what this returns.** WP-1512 (⬜) decides
what belongs in `y_background`, so a background accessor over
`CompiledModel.background` inherits that. WP-1421 (⬜) owns which compile
an evaluation reports, which matters if an evaluate verb and `predict`
differ.

**The rule this meets.** The python API is the one integration surface
(root CLAUDE.md, WP-1303). These are methods on it, so no second surface
is in question. A verb that reports must not write: no history node and no
run directory unless asked, because an evaluation is not a fit.

**Superseded in part, 2026-11-17 (checked at `6f704aaa5`).** The four call
sites above moved; what changed: `predict` is now `predict(two_theta=None)`, a
grid or a `PatternData` (`refine.py:6749`), and still refuses Le Bail and
Pawley before a fit (`:6823`). `reflection_table()` is at `:7233` and reads the
answer frozen with the result (WP-1421, ✅). The empty stage now runs the
plan's appended closing stage too: on the synthetic LaB6 it returns
`converged`, stages `evaluate` and `closing` at 0 iterations, nothing moved,
no esds, and three history nodes. Under Pawley each of the two stages ran 2
iterations on the intensity block (19 intensities), not 10. LM is the default
driver (WP-1938 landed): a freeing stage with `max_iter=0` raises scipy's
`max_nfev` wording on both drivers, and an empty one with `max_iter=0` is
still accepted. `cherry_pick` now passes `max_iter` and `lebail_cycles`
through unchanged, an explicit 0 included (`refine.py:4895`). The
displacement tick defect is fixed (WP-1908, ✅).

## Non-goals

- A public objective and gradient for an outside optimiser (issue #899):
  WP-1948, which builds on this one.
- Tick positions with the displacement shift (WP-1908).
- What `y_background` contains (WP-1512).

## Tasks

- [x] Decide the spelling, and record it here as `Decided YYYY-MM-DD:`. One
      option is a named verb, `Refinement.evaluate(data, mode=...)`,
      returning a `RefinementResult` with no esds, no history node and no
      run directory, and keeping the Le Bail and Pawley extraction. The
      other documents the empty stage as the spelling, with a test pinning
      what its result holds. Read the four call sites above before choosing.
      **Decided 2026-11-17: the named verb.** The empty stage writes three
      history nodes and a run directory unless told not to, which the rule
      above refuses for a verb that reports, and the acceptance asks for none.
      `Refinement.evaluate(data, *, mode="rietveld", two_theta_limits=None)`
      runs exactly the empty stage, on the private history-free working tree
      `Refinement._trial(record=False)` already builds for the package's own
      discarded fits, with `telemetry=False`. So it returns the object the
      empty-stage fit returns, by construction rather than by a second
      implementation, keeps the Le Bail and Pawley extraction, and leaves the
      caller's values, history, `result_` and compiled model untouched.
      `reflection_table(data)` takes the same route, so its rows are the
      empty-stage fit's in every mode. `background(two_theta)` is
      `predict`'s twin over `CompiledModel.background`: one compile, no fit,
      no extraction, so it serves Le Bail and Pawley before a fit too.
- [x] `max_iter=0`: a refusal rietx owns, naming `max_iter` and the
      evaluation spelling, on both drivers (`ge=1` on the field, or a check
      in the runner). Coordinate with WP-1938 if its LM default has landed.
      (It has. `Stage.max_iter` still has no lower bound, so a plan holding
      0 is built and fails only mid-fit, after compile.) **Landed
      2026-11-17:** `Stage.__post_init__` refuses `max_iter < 1` where the
      stage is built, naming `max_iter` and `ref.evaluate(data)`, so a stored
      `StageSpec` holding 0 is refused when `fit` or `refine_joint` converts
      it, before any compile or history write, on either driver. The empty
      stage with 0 is refused too, since it has the verb now. `rietx.help`'s
      `max_iter` entry says so. `StageSpec.max_iter` carries `ge=1` too (the
      review's finding 1): without it the GUI stored a plan holding 0 and
      then answered 500 on every read of it, and the mirror accepted what
      the dataclass refuses. Now the plan route answers 4xx at
      `plan.stages.0.max_iter` (probed on the `fap` example).
      **Superseded in part 2026-11-24 (review of #1640):** `StageSpec` does
      not carry `ge=1` after all. A stored plan or history header holding 0
      must still open (every old file opens), so the refusal sits where new
      input enters: `Stage.__post_init__`, and the plan route, which answers
      4xx at `plan.stages.N.max_iter`. The plan read serves the stored spec,
      so the editor shows a 0 it can correct.
- [x] Reflections before a fit: `Refinement.reflection_table(data)` (or the
      verb's result) built on `phase_peaks`, the same rows as after a fit.
      Test: the rows before a fit equal the rows of an empty-stage fit.
      **Landed 2026-11-17:** `reflection_table(data, *, mode=None,
      two_theta_limits=None)`; with no pattern it is the last fit's rows as
      before, and the refusal now names the pattern form. Rows equal the
      empty-stage fit's in all three modes
      (`test_reflections_before_a_fit_are_the_empty_stage_rows`).
- [x] Background without mutation: an accessor over
      `CompiledModel.background` (`predict(data, component="background")`
      or `Refinement.background(data)`). Test: it equals the scale-zero
      `predict`, and the history and values are unchanged.
      **Landed 2026-11-17:** `Refinement.background(two_theta=None)`, with
      `predict`'s two forms; bit-equal to the scale-zero `predict`, the
      phase-free twin's `predict` and, after a fit in each mode,
      `result.y_background` (`test_background_without_mutation`). The
      no-phase refusal now names it.
- [x] Manual (`using/refining.md` or `using/exports.md`) and the generated
      skill API index: the three calls, with the phase-free `predict` named
      as the workaround it replaces. **Landed 2026-11-17:** the manual tree
      moved (WP-1986), so `docs/docs/reference/exports.md` § Evaluating the
      model gains "The result at the current values" and "The background
      alone", and § The reflection list the pattern form;
      `reference/history.md` says the stage line now carries the two
      partition settings. `make_api_index.py` lists the three methods.
- [x] Tests + obs/calc/diff PNGs to `tests/output/` for the evaluated
      pattern. **Landed 2026-11-17:** five tests (nine cases) in
      `tests/test_refine_synthetic.py` § the model read at its values;
      `tests/output/evaluate_before_any_fit.png` (looked at: the perturbed
      start, peaks offset in the difference curve, as expected).
- [x] Skill: the `api.md` row "a reflection table without a fit", written
      new for the documented call (WP-1532 dropped it, issue #1381; nothing
      under `docs/skill/rietx/` teaches the `run_stage` spelling). Nothing
      else expected. **Landed 2026-11-17:** generated rows for
      `Refinement.evaluate`, `.reflection_table` (its first docstring line
      now says "after a fit or from a pattern") and `.background`, and one
      sentence in the Refinement section's prose; `api.md` 35 780 → 36 558 B
      of the 39 000 B ceiling; both committed copies re-synced.
- [x] `NodeAction.api_call` renders `lebail_cycles` and `lebail_tol` when
      they differ from the `Stage` default (from WP-1986): today a stage run
      with a non-default value renders a call that runs a different stage
      (`schemas/history.py`, the `extras` tuple). **Landed 2026-11-17:**
      compared with `StageSpec`'s field defaults, never `NodeAction`'s 3 and
      0.0 (an old node's, which now render, since they are what it ran).
      `report.apply.api_call` passes the stage's two values, so an Apply
      tooltip and the node's line still agree
      (`test_a_stage_call_carries_its_partition_settings`).

## Acceptance

Before any fit, on a synthetic pattern, the evaluation's statistics, the
reflection rows and the background are each one call. None writes a history
node or a run directory, and a test asserts each equals what an empty-stage
fit reports.

```sh
.venv/bin/python -m pytest tests/test_refine_synthetic.py tests/test_manual_api.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #890, #891, #894.

## Handover log

- **2026-12-25** — `evaluate` still gives no finding for a phase too weak to see, and the manual now
  says where its number is. By a ghostshift runner, branch `leftovers-1225`.
  - *Settled by Claude, with a blind check agreeing* (the 2026-10-23 ruling on attention). The
    finding `PHASE_UNCONSTRAINED` says what a run held or refined without signal, and `evaluate`
    does neither. `PhaseQuantity.support_sigma` carries the reading. The alternatives were to fire
    it always, only after a fit, or as a note.
  - *Measured.* From a start with LaB₆'s scale 1.8 times too high beside an absent phase at a third
    of that value, both phases read 0σ. A fit then reads 1538σ and 0. So before a fit the finding
    would tell a user to take out a phase that is there.
  - A phase with no line in the range already had the finding from `evaluate`, and keeps it.
  - *Next.* Nothing here.

- **2026-12-19** — closed (a ghostshift runner, close-only batch, PR #2380). The work merged
  on 2026-12-15 as PR #1640, so the WP closes. Two things stood between it and the close.
  The log stopped at 2026-11-17, while three commits landed on the branch after it: the two
  reconstructed entries below record them. And WP-2374 had filed one missing test here:
  nothing checked that `background()` with no grid reads the last completed fit, not the
  live models, and the two differ only after a later fit is cancelled past a completed stage.
  That test now exists and fails when the planted error is put back. No code changed.

  *Done.* `test_background_after_a_cancelled_refit_is_the_last_answer` in
  `tests/test_refine_synthetic.py`: a fit that frees only the scale, then a two-stage refit
  whose first stage frees the background and is cancelled when it ends. It asserts that the
  live background moved, that `result_` is still the first fit's, and that `background()`
  equals that fit's `y_background`. Negating `self._answer is not None` in `background`
  (WP-2374's fault 1640-02) fails it, and the restored line passes. `predict()`'s twin of the
  same branch already has this test, in `tests/test_run_control.py`, so it was not repeated.
  The `### Inherited` section is consumed and removed, with the `Priority:` line. The
  narrative is already in the v1.14 record (§ The model read at its values), moved there on
  2026-12-06, and 1.14.0 shipped the work, so nothing moved to the v1.15 record.

  *Measured* (Windows 11 AMD64, `[dev]`, this worktree's venv): the new test passes in about
  7 s serial, and costs
  0.24 s inside the fast run (`tests.added_test_times` on its junit file). The fast
  selection on this branch at `8da9bc261` (current `main` merged, nothing to merge):
  18805 passed, 607 skipped, 31 xfailed, 0 failed, about 15 min under `-n auto` through
  ghostshift's serial queue, no other suite running. The +1 is the one added test; `main`
  was not re-run here for an exact baseline. `tests.reader_output`: exit 0, unchanged.
  Vale over the manual: 0 errors. No full suite: no fitted number can move.

  *Next:* none here. WP-1948 builds on the verb; issue #1652 holds the two follow-ups.

- **2026-12-06** — (reconstructed post hoc, from `git log --stat` of `18f28d3d6`; dated by the
  commit.) The milestone section moved from the v1.13 record to the v1.14 record, and the
  release note was staged as a fragment, `docs/releases/unreleased/1640.new.md`. The commit
  does not say why.

- **2026-11-24** — (reconstructed post hoc, from `git log --stat` of `352367a4f` and
  `ad6bf1547`; dated by the commits.) The review of PR #1640 reversed one change of
  2026-11-17. `StageSpec.max_iter` no longer carries `ge=1`, so a `project.json` or history
  header holding a budget of 0 opens as it did. The refusal sits where new input enters:
  `Stage.__post_init__`, and the GUI's `PUT /api/plan`, which answers 400 at
  `plan.stages.N.max_iter`. `GET /api/plan` serves the stored spec, so the editor shows a 0
  it can correct. `evaluate`'s docstring says why it records no run directory. Tests:
  `tests/test_gui_server.py` and `tests/test_project.py` gained cases, and
  `tests/test_lm_solver.py` changed; the second commit gave the new project test an explicit
  text encoding for `test_portability`. The WP kept 🔄 until the PR merged. Task 2 carries a
  dated *Superseded in part* note for this.

- **2026-11-17** — closed (ghostshift runner, PR #1640). An application
  can now ask rietx three things before any fit, each in one documented call
  that changes nothing: what a fit would report at the values as they stand
  (`Refinement.evaluate`), which reflections the model draws
  (`reflection_table(data)`), and the background alone (`background`). The
  undocumented empty stage still works, but it writes history and a run
  directory; the new verb runs that same stage on a private copy, so its
  answer is the empty stage's by construction rather than by a second
  implementation, Le Bail and Pawley extraction included. A stage asked for
  zero iterations is refused where it is built, naming the verb, instead of
  failing mid-fit in scipy's words. Nothing in a fit's numbers moved.

  *Done.* All seven tasks plus the inherited `api_call` slip (see each
  task's *Landed* note). On arrival the `### Inherited` entries were pruned:
  #1381's skill row and the `max_iter` lower bound folded into Tasks; of
  WP-1986's two `lebail_cycles` slips the help text and `cherry_pick` had
  already been fixed on `main`, and `api_call`'s became a task; WP-1938's
  `max_iter or 100` replay was already fixed. Context's stale call sites are
  superseded in part, dated, in place. Review (a read-only subagent in this
  worktree; `/code-review` is not run by runners) found one bug and three
  smaller points, all taken: (1) a GUI plan holding `max_iter` 0 was stored
  and then every plan read answered 500, so `StageSpec.max_iter` gained
  `ge=1` and the plan route now answers 4xx at `plan.stages.0.max_iter`
  (probed on the `fap` example); (2) a node recorded before this change from
  an empty stage with `max_iter=0` now renders a line that raises, and
  `cherry_pick` of it raises, which is the intended refusal; (3) `evaluate`
  and `reflection_table(data)` now default to the refinement's own mode, so
  a Le Bail refinement is read in Le Bail and, on an unrestricted fit, the
  two `reflection_table` forms agree (corrected 2026-11-17, PR #1640's
  second review: after `fit(..., two_theta_limits=(9, 21))` they listed 12
  and 19 rows, because only the mode was inherited; `evaluate` and
  `reflection_table(data)` now also default to the last fit's
  `two_theta_limits`, as `run_stage` and `suggest` do, and both list 12;
  `background(data)` equals `y_background` only on the fitted grid, which
  `exports.md` now says; phase-free refusals name the verb called); (4) one test comment overclaimed what an assertion could see,
  reworded. Follow-ups filed as issue #1652: the Plan panel's iteration
  field has no `min` (needs a dist rebuild), and
  `docs/docs/reference/exports.md` says `predict()` and `predict(grid)`
  differ on 36 of 4200 channels where `predict`'s docstring (WP-1421) says
  they agree bit for bit.

  *Measured* (macOS arm64, `[dev]`, this worktree's venv, unless marked).
  On the synthetic LaB6 with a non-zero background: `evaluate` equals the
  empty-stage fit on statistics, `y_calc`, `y_background`, ticks and codes
  in all three modes (Pawley: 19 intensities free, 2 iterations each in the
  evaluate and closing stages); 18-45 ms an evaluation against 18-31 ms for
  the empty-stage fit. `background` is bit-equal to the scale-zero
  `predict`, the phase-free twin's `predict` and, after a fit in each mode,
  `y_background`. With recording forced on and an empty working directory,
  `evaluate` wrote no `.rietx` (the positive arm, a plain fit there, did).
  Tests added: nine cases in `tests/test_refine_synthetic.py`, one in
  `tests/test_history.py`; `tests/test_lm_solver.py`'s two `max_iter=0`
  tests rewritten (the single-fit one now parametrised over 0 and -4), and
  two expectations each in `test_report_apply.py` and
  `test_history.py` updated for the partition settings. Workstation runs
  (Linux, the shared py3.12 venv + PYTHONPATH to the tree): canary
  `wp1947c` on `e01bf80df`, 213 passed in 40 s; fast `wp1947f` on the
  main-merged `7b458d0da`, 14871 passed, 280 skipped, 32 xfailed, 0 failed in 698 s on 8 cores beside another job (one memory pause), 6.6 GB peak; the added cases cost 1.45 s in that run. `python -m tests.reader_output`:
  exit 0, unchanged against the merge-base. Vale (the CI step): 0 errors.
  Manual `sphinx -W`: exit 0. Full suite not run: nothing here moves a
  fitted number.

  *Generality.* No row in `rietx._audit` changed and no threshold, default
  action or diagnostic was added, so the judge was not dispatched. The
  `max_iter >= 1` refusal is arithmetic (a budget under one evaluation runs
  nothing), and `mode=None` reading the refinement's own mode decides
  nothing for the user. Two module-level copies of `StageSpec`'s partition
  defaults tripped `test_audit_table` and were inlined instead.

  *Gotchas.* `evaluate` is a whole fit's machinery on a copy, so it is not a
  per-evaluation objective (WP-1948 inherits that). A stage mutated past its
  constructor (`plan.stages[0].max_iter = 0`) still reaches the driver's own
  `max_nfev` refusal; `test_lm_solver.py` keeps that backstop.

  *Next:* none here. WP-1948 (its Priority back to P3) builds the outside
  optimiser's objective; issue #1652 holds the two follow-ups.

- **2026-10-11** — created, from the 2026-10-11 issue triage (issues #890,
  #891, #894). Checked against the tree at `d80ca5f4`: `max_iter=0` raises
  scipy's `max_nfev` message, the empty stage evaluates without moving
  anything, `reflection_table()` refuses before a fit, and a phase-free
  `Refinement` predicts the background alone. No open WP owns it: WP-1444
  (the pattern drawn before a model) is closed, WP-1532 only carries a skill
  row, WP-1512 and WP-1908 own what the background and the ticks contain,
  and nothing names an evaluate verb. *Next:* task 1.
