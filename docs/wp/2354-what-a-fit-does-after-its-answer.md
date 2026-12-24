# WP-2354 — What a fit does after its answer, and what it costs

Milestone: unscheduled · Status: ✅ 2026-12-24 — a default fit no longer refits for the interval of a moment angle at a direction the pattern is even about (C1b, ruled by Mike on #1075); the modulus's stays automatic, and C1a, C2, C3 and C4 were settled before
Track: A long run is not one fit
Depends on: —

## Goal

Every piece of work a default `Refinement.fit()`, `refine()`, joint fit or
series does after its least-squares answer is listed, with what it changes
for a user and what it costs. Each piece that refits, solves or
re-evaluates the model for a report or the record either earns its place or
goes off by default, by the maintainer's decision.

## Context

**The question** (Yue, 2026-12-08, verbatim): "The one thing we don't want to
do is spend more time in a fit on this. More broadly, can you check that we
aren't spending any extra time on this kind of stuff after the proper fits
for bookkeeping things?" It came from WP-2232's decision D2, where the options
that needed refits were ruled out.

No open WP owned this. WP-1335 owns the cost of `ref.report()` and
`stage_reports=True`, both opt-in. WP-2317 owns the cost of the solves
themselves. This WP owns what a default fit does around and after its solves.

**Three classes.** (A) is part of the fit's accuracy: it can move a refined
value or an esd. (B) is report content or the record, and evaluates nothing.
(C) is report content or the record, and does refit, solve or re-evaluate the
model. The question is about (C).

**How it was measured.** A probe wrapped the package's callables at run time
with `perf_counter` accumulators and changed no code. Each call was charged to
the nearest enclosing wrapped call, so a model evaluation inside the profile
refits is charged to the refits and not to the stage. The wrapped callables:
`Refinement.fit`, `_fit_pass`, `_run_plan`, `_run_stage`, `_solve_stage`,
`_record`, `_stamp`, `_final_compile`, `_freeze_answer`, `_note_refit_key`,
`_prepare_table`; `refine.run_least_squares`, `_answer_significance`,
`check_guards`, `window_loss`, `_build_result`, `_apply_esds`,
`_compile_for`, `geometry_table`, `_tick_rows`, `data_support`;
`parameter_interval.attach_stationary_intervals`; `runs.attach`, `runs.prune`,
`RunRecorder.write_snapshot`, `.write_summary`, `.close`;
`CompiledModel.evaluate`, `.evaluate_with_background`, `.background`; and the
joint and series twins (`JointRefinement.fit`, `_run_plan`,
`_final_compiles`, `_build_result`, `_stage_end_rows`,
`joint.run_multi_least_squares`, `_joint_answer_significance`,
`SequentialRefinement.fit`). A cProfile pass on each fit confirmed which
callees carry the time.

The six fits, each from the suite's data (`tests/data/README.md`):

| fit | data | plan | fitted channels | solves |
|---|---|---|---|---|
| `srm660c` | NIST SRM 660c LaB₆, lab Cu Kα | `viz.compare`'s NIST protocol | 5 332 | 7 stages + closing |
| `nac` | 11-BM NAC + CaF₂ | `mccusker_default` + Biso (`viz.compare`) | 22 003 | 6 stages + closing |
| `magwidth` | synthetic MnF₂ with a planted magnetic width (`test_magnetic_width.py`) | `magnetic_width` preset | 2 640 | 3 stages |
| `stationary` | synthetic one-site Pnma moment on the symmetry direction (`test_stationary_moment_angle.py`, seed 2) | the magnetic solve's stages | 2 440 | 3 stages + closing |
| `joint` | mg090: 11-BM X-ray + BT-1 neutron (`test_acceptance_wavelength.py`) | `mccusker_structural` | 44 001 + 3 001 | 11 stages + closing |
| `series` | CuCr₂O₄ ramp, four frames 98.9-134.0 K (`test_series_preset_ramp.py`) | `series_sample_refine`, then one `warm_refit` stage a frame | 12 799 a frame | 4 + 1 + 1 + 1 |

The closing stage is off in a default plan (WP-2222). Four of these fits
declare it, as their protocols do. It is an accuracy stage and is reported in
its own row.

Each fit ran three times with telemetry on (`RIETX_TELEMETRY` unset, the
default) and three times with it off (`RIETX_TELEMETRY=0`), interleaved, each
in a fresh process. A first warm-up pass is not counted.

**The inventory.** Seconds are the range over every run of every fit the row
applies to. The share is of that run's own fit wall time, so it survives the
machine's load better than the seconds do. The machine was a shared arm64 Mac
running other sessions' suites (load average 30-40), so one fit's seconds
moved 2-6× between repetitions. Read the shares. Telemetry rows come from the
telemetry-on runs, every other row from the telemetry-off runs. The
`stationary` fit's per-stage rows are left out of the ranges, since its
interval refits run the same per-stage code 88 times.

| item | what it does | moves a value or esd a user reads? | class | on by default? | seconds | share of fit |
|---|---|---|---|---|---|---|
| closing stage | one more solve at 0.1 % windows, everything the plan freed | yes | A | no (WP-2222); `lab_calibrate` and a declared `closing_window_tol` | 0.13-0.70 | 13.2-21.5 % (`srm660c`, `nac`) |
| second solve after a release or collapse; window re-solve | re-solves a stage whose phase support or frozen windows moved | yes | A | yes, when it fires | 0 | did not fire on `srm660c`, `nac`, `magwidth`, `series` (solves = stages) |
| `window_loss`, each stage | what the frozen windows drop at the answer; gates the window re-solve, `WINDOW_LOSS` | yes (through the re-solve) | A | yes | 0.02-0.34 | 1.3-7.1 %; joint 1.7-2.8 % |
| `_answer_significance`, each stage | phase support at the answer; decides the hold, release and collapse | yes | A | yes | 0.003-0.21 | 0.3-4.3 %; joint 4.0-5.4 % |
| `check_guards`, each stage | correlations, background absorption, soft modes, bound tests, from the solve's Jacobian | no (diagnostics, `at_bound`) | B | yes | 0.02-1.02 | 3.2-6.6 % |
| `_record`, each stage | the history node: a state snapshot and its metrics | no | B, with one evaluation (C2) | yes (`Refinement`; `refine()` has no history) | 0.004-0.10 | 0.4-2.0 % |
| `_build_result` | assembles the result: statistics, ticks, QPA, microstructure, bond geometry, every answer diagnostic | no (it reports them) | B, with one evaluation (C2) | yes | 0.05-2.04 | 5.7-15.7 %; joint 1.7-4.6 % |
| of which `geometry_table` | bond distances and angles, esds through the whole covariance | no | B | yes | 0.02-0.57 | 1.9-7.7 % |
| `_apply_esds`, `_freeze_answer`, `_stamp` | writes esds onto the models, freezes the answer for re-fit detection, stamps the node id | no | B | yes | 0.002-0.21 | 0.2-2.6 % |
| `_note_refit_key` | the key a later `fit()` reads to run a one-stage re-fit | no | B | yes | 0.003-0.11 | 0.3-1.7 %; 2.3-11.8 % on `magwidth` (0.3-0.9 s fits) |
| telemetry: `write_snapshot`, each stage | the live view's picture of the stage | no | B | yes | 0.02-0.54 | 1.5-11.7 % (WP-1413's charge) |
| telemetry: `write_summary`, `close` | the run's termination view and status | no | B | yes | 0.007-0.14 | 0.0-4.3 %; 14.5-16.8 % on `magwidth` |
| telemetry: `attach`, retention `prune` | the run directory; the age-and-size sweep, once a process | no | B | yes | 0.001-0.04 | 0.0-2.1 % |
| **C1** automatic profile intervals | a profile of refits for each moment angle the stationary test left out, and for that site's modulus (27-32 refits a row here) | no; adds `RefinedParameter.interval` and rewrites `MOMENT_ANGLE_STATIONARY` | C | yes, on a magnetic fit whose stationary-angle test passed | 29.1-56.1 (88 refits) | 95.8-97.9 % of `stationary`, i.e. 23-46× the rest of that fit (0.85-2.4 s) |
| of which each refit's whole result | `_build_result` and `_freeze_answer` inside every refit, read only for χ² | no | C (C1a) | as C1 | 8.9-17.6 | 29-31 % of the interval time |
| **C2** duplicate evaluations | stage Rwp and node metrics evaluate the same frozen model at the same values; `_final_compile` and `_build_result` evaluate the fresh one twice | no | C | yes | 0.001-0.33 | 0.1-2.8 % together |
| **C3** `_final_compile`, joint `_final_compiles` | a fresh compile at the answer for `y_calc`, Rwp and χ² (#272) | Rwp, χ² and `y_calc` only | C | yes | 0.01-2.08 | 1.3-5.8 %; joint 3.1-6.9 %; `magwidth` 5.2-13.7 % |
| **C4** exchangeability scan | one evaluate-only Jacobian on the answer stage for `result.identifiability.exchanges` | no | C | yes | 0.001-0.22 | 0.1-2.7 % (one cProfile run per fit; not on a joint fit) |
| joint `_stage_end_rows` | each stage's pooled and per-pattern Rwp | no | C | yes | 0.07-0.33 | 0.3-0.9 % |

**Where a default fit spends after its last solve.** From the end of the last
stage to the return: 10.3-13.3 % of `srm660c`, 12.3-17.1 % of `nac`,
20.3-23.3 % of `magwidth`, 1.8-4.7 % of `joint`, 8.2-9.5 % of `series`, all
telemetry off. On `stationary` it is 96.4-98.1 %, the automatic intervals.
Telemetry adds 13-22 % on `srm660c`, `nac` and `magwidth`, 1.5 % on the
series and under 1 % on the joint fit. Most of it is the per-stage snapshot
WP-1413 measured and left in place, and the summary on a sub-second fit.

**Before the first solve** (not asked about, noted for completeness): the
opening diagnostics take 6.3-10.2 % of `srm660c` and `nac`, under 4.2 % of
the others. On these two most of it is `DISPERSION_NEGLECTED` reading the
anomalous-scattering table, since both protocols decline dispersion; with
dispersion on, the default, the compile reads the same table.

**What a default fit does not do.** No default path builds a `FitReport`.
No Layer-2 suggestion, verify stage, rival fit, extinction screen or Pawley
validation runs; the run recorder writes `str(result)` and never
`ref.summary()` (cProfile: `build_report` zero calls on all six fits).
`stage_reports` is off. `replay` is never called. The closing stage is off
by default since WP-2222; only `lab_calibrate` and callers who set
`closing_window_tol` run it, and it is (A). A series runs no extra solve by
default: `direction="forward"`, `verify_steps=0`, and the escalation ladder
fires only on a rejected pattern. Its own overhead outside the per-pattern
fits was 0.12-0.28 s, 0.6-1.5 % of the series.

## Non-goals

- The cost of `ref.report()` and `stage_reports=True` (WP-1335).
- The cost of the solves, the compiles and the Jacobians (WP-2314, WP-2317).
- Telemetry's snapshot cost was ruled on in WP-1413 (a ratio is the wrong
  test for a small absolute charge; thinning is the maintainer's call). This
  WP re-measures it and asks nothing new about it.

## Tasks

The (C) items, each with what a user would lose if it went off by default.

- [x] Measure the inventory on six fits (this entry's table).
- [x] **C1. Automatic profile intervals** (`attach_stationary_intervals`,
      WP-2002 B2; the modulus half ruled by Mike on #1075). Runs only on a fit
      whose stationary moment-angle test passed. Two changes, separable:
  - [x] C1a. Stop each interval refit building a whole `RefinementResult`. The
        refit reads only `r.statistics` (`parameter_interval._walk`'s
        `data_chi2(r.statistics)`), and `_final_compile` is what those
        statistics come from, so it stays. Bond geometry, data support, ticks,
        QPA and the answer freeze are built and dropped on every refit.
        Measured: 29-31 % of the interval time (8.9-17.6 s on the `stationary` fixture). No number moves. A user loses
        nothing. Speed-only, so Claude's call (Rule 5, *Arithmetic accuracy*;
        Yue 2026-11-27). *Landed 2026-12-12*: a profile's trial returns its
        statistics, stage record and node alone (handover entry). One
        exception to "no number moves": a probe at which the whole result
        would have raised is now measured, where it used to end its side.
  - [x] C1b. Make the angle intervals opt-in and keep the modulus interval
        automatic. **Ruled by Mike on #1075 (2026-12-10), option (c), a split
        of the 2026-12-08 question.** The modulus interval of a flagged site
        stays: at a stationary angle the modulus esd is read with the angle
        columns out, `tests/test_modulus_interval.py` pins such a row 2.6 esd
        off its truth (seed 14), and `modulus_profile_withheld` runs only
        because the profile does. The angle intervals go: an angle row carries
        no esd, so it shows a blank, and `MOMENT_ANGLE_STATIONARY` and
        `MOMENT_UNSUPPORTED` already name `Refinement.profile_interval(data,
        path)` as the call. *Landed 2026-12-24* (handover entry). An angle
        under `MOMENT_ANGLE_FLAT_ROTATION` keeps its automatic interval, by
        his own ruling on #1576 (2026-11-18), which the split does not name.
- [x] **C2. The duplicate evaluations at the answer.** Per stage, the stage's
      Rwp (`StageResult.rwp`, `_solve_stage`) and the history node's metrics
      (`_record`) evaluate the same frozen model at the same values. After the
      plan, `_final_compile` evaluates the frozen model there a third time for
      `FROZEN_COMPILE_STALE`, and evaluates the fresh compile once more, which
      `_build_result` then evaluates again for `y_calc`. Five evaluations where
      two give every number. Measured: 0.1-2.8 % of a fit together. Compute each once and hand
      it on. A user loses nothing (the numbers are bit-identical by
      construction). Claude's call. *Landed 2026-12-10* with its siblings: the
      window loss's frozen Bragg sum, the joint fit, the opt-in stage report
      and the live-view snapshot's second background pass (handover entry).
- [x] **C3. `_final_compile` and the joint `_final_compiles`.** Keep. They make
      `result.y_calc`, Rwp and χ² describe the model a reader rebuilds from
      `result.parameters` (#272). Off, a user would read statistics of the last
      stage's frozen windows. The gap that would open, χ² frozen against
      fresh, is 8e-5 relative on Si SRM 640c, at most 2.8e-3 on the
      single-pattern acceptance fixtures and 1.3-2.1e-2 on the QPA round-robin
      sample-1 chain (`refine.FROZEN_COMPILE_CHI2_REL`'s comment). The 1.38 %
      #272 quoted for Si was a compile that claims nothing moves, not the
      frozen one. Measured: 1.3-5.8 % of a single fit, 3.1-6.9 % of the joint
      fit, before C2 removed an evaluation from the same stretch. *Kept
      2026-12-20*, settled by Claude and checked blind (handover entry).
- [x] **C4. The exchangeability scan** (`check_guards(scan_exchangeability=True)`
      on the answer stage, WP-1056). One evaluate-only Jacobian at the answer
      for `result.identifiability.exchanges`, which names a held parameter the
      fitted ones could imitate. Off by default, that evidence would come only
      from `ref.report()`. Measured: 0.1-2.7 %. The result's structure and cell
      summaries print its rows, and the agent skill's rule 13 reads them. *Kept
      2026-12-20*, settled by Claude and checked blind (handover entry).
- [x] **The live view's degrees of freedom on a Pawley fit** (found 2026-12-10
      by C2's code review, older than it). `viz.snapshot` counts free
      parameters as `len(table.free_paths)`. The stage's record and its node
      add the Pawley intensity block (`refine._pawley_n`). So on a Pawley fit
      `rietx watch` shows a GoF and χ² that disagree with `StageResult` and the
      history node. Rwp agrees. The fix passes the count in without `viz`
      importing `refine`. It changes what the live view shows, so it is a
      change of its own. *Landed 2026-12-13* as one count,
      `optimize.statistics.count_free_parameters`, which every single-pattern
      reader of P now takes, with the GUI's preview and the Durbin-Watson hold
      test (handover entry).
- [x] Skill: C1a and C2 change no output. C1b changed the
      `MOMENT_ANGLE_STATIONARY` row of `references/magnetic.md`: an angle's
      interval comes from `Refinement.profile_interval`, a modulus's from its
      row. *2026-12-24.*

## Acceptance

C1a and C2 each land with a test that a fit's result is bit-identical with
and without the change, and the probe's numbers re-measured on the same six
fits. C1b lands only on a recorded ruling.

```sh
.venv/bin/python -m pytest tests/test_stationary_moment_angle.py tests/test_history.py -q
.venv/bin/python -m pytest tests/test_docs_consistency.py -q
```

## References

- WP-1335 (the report's cost), WP-1413 (the snapshot's cost), WP-2002 (B2,
  the stationary angle's interval), WP-2060 and #1075 (the modulus interval,
  ruled by Mike), WP-2222 (closing stage off by default), WP-2232 (D2, where
  the question came from), WP-2317 R7 (the window re-solve).

## Handover log

### 2026-12-24 — an angle's interval is computed only when asked for (PR #2604)

A magnetic fit whose moment points along a symmetry direction now returns in roughly a third to two
thirds of the time it took. It used to refit tens of times to put an interval on each moment angle,
a number that is rarely quoted. It now does that only for the size of the moment, which is the
number a paper quotes. No refined value, esd or interval on a moment's size changes. Someone who wants the
interval on an angle asks for it with one call, and the fit's own message names that call. This was
the last task, so the WP closes. A ghostshift runner did it.

*Done.*

- `attach_stationary_intervals` profiles each flagged site's modulus and no longer the angles. The
  angle's row reads `None` for `stderr` and `interval`. `MOMENT_ANGLE_STATIONARY`'s suggestion opens
  with the modulus and names `Refinement.profile_interval(data, path)` for an angle, on a single fit.
  No new name was needed.
- **One exception, kept on purpose.** An angle under `MOMENT_ANGLE_FLAT_ROTATION` (it stopped on a
  rotation the powder cannot see, at no even direction) keeps its automatic interval
  (`report.magnetic.conditional_angles`). Mike ruled that interval in on #1576 (2026-11-18). His split
  answered a question about "a direction the symmetry fixes" and names `MOMENT_ANGLE_STATIONARY` and
  `MOMENT_UNSUPPORTED` only. The first build dropped it; the generality judge found the ruling.
- The help entry, the docstrings, the manual (guide, reference, theory), the guide's script, the
  skill row, the release note and ten audit rows say the same.

*Measured* (Windows 11, `.venv` `[dev]`, Python 3.12, numpy backend, compiled kernels; other runners
on the machine). Main `7881f553a` against this branch, each fit in its own process. Every value and
esd, Rwp, χ² and every modulus interval is identical as printed by `repr`.

| fit | refits after the answer | seconds |
|---|---|---|
| one-site `Pnma`, simulated | 88 → 29 | 24.7-29.4 → 10.3-14.4 |
| two-site `Pnma`, simulated | 172 → 56 | 71.0 → 26.0 |
| NiO in its child group, simulated | 54 → 26 | 5.4 → 2.8 |
| LaMnO₃, BT-1 data | 56 → 28 | 69.7-70.2 → 40.8-41.2 |
| flat rotation left free, simulated | 42 → 42 | unchanged |

The first and fourth rows are two runs each in alternation, the second and third one run. The machine
was loaded, and an earlier run of the first and fourth took about half the seconds. Read the refits.

*Gotchas.* Three open points on these intervals went to WP-1327's `### Inherited`, for Mike.
A fourth from the review went to WP-2418's.

*Generality* (the `generality-review` judge, on the first commit `a1ab25543`; verdicts and "what
would change" lines unedited, its tables left out for length).

- `MOMENT_ANGLE_FLAT_ROTATION`: **weak**. "one line from Mike that the 2026-12-10 split covers this
  code too, cited in both flat-rotation rows." *Author:* the change to this code was withdrawn in the
  second commit, so its two rows read as on main.
- `MOMENT_ANGLE_STATIONARY`: **holds**. "a count showing that several-angle fits often give an
  interval that excludes the direction."
- Its suggestion: **weak**. "adding "on a single fit" beside the call, and limiting it to the angles
  the message lists. With that it holds." *Author:* the first is added. The second is not: main's
  message lists an angle that has no half-width too, and changing that is Mike's (WP-1327).
- `StageResult.moment_angle_tests`: **holds**. "Mike, shown that bargain, saying the angle should
  keep some default uncertainty. The recorded half-width printed in the message would be the free
  option." The bargain is the 2026-10-19 ruling, which gave the angle an interval in place of its
  esd. *Author:* Mike's ruling of 2026-12-10 covers it: a row with no interval "shows a blank, not
  a wrong number".
- `STATIONARY_ANGLE_LEVEL`: **holds**. "a change to the interval's default level without this one."
- The five `PARAMETER_INTERVAL_*` constants: **holds**. "the domain test failing on a modulus
  profile." *Author:* WP-2017's note on that test named the wrong parameter, and is corrected.
- The pointer leaving out an angle with no half-width: **holds**. "a real fit that reaches it."
  *Author:* withdrawn all the same, as a change to a finding nobody ruled on.

*Settled by Claude* (`docs/rulings.md` step 3; the checker had seen the built code, so it was not
blind).

- The flat-rotation angle keeps its automatic interval, on Mike's #1576 ruling. The alternative was
  to read his later split as covering it, which goes further than his words.
- The approved dates: the code's row takes 2026-12-10, his ruling. The suggestion's row keeps
  2026-11-05 until he approves this wording, and `moment_angle_tests` keeps 2026-10-19.

*Review.* `/code-review high --fix` on the second commit made one finding: on a fit that carried a
site onto a special position, a later `profile_interval` counts the site again and returns no ends.
It is older than this work and is one caller of WP-2418's defect, so its fix was declined here and
the finding is in that WP's `### Inherited`.

*Gates* (the same Windows machine and venv). The fast suite ran once, on main `c8badf043` merged in
(`bf5741774`): 22406 passed, 633 skipped, 36 xfailed in 48:41 with five workers. No test was added.
One was renamed and now asks for the interval, 27.8 s in that run, so both counts should match main's.
Main's own count was not measured. The magnetic, moment and interval tests with their slow rows ran on
the second commit: 1870 passed, 1 skipped, 6 xfailed in 51:52.

Main `7f019b824` was then merged in, with #1725 (magnetic atoms that share a position). On that tree
the magnetic, moment, interval and shared-position tests with their slow rows were still running at
this commit, and the pull request gives their count. The
audit, help, manual, API, skill, docs-consistency, validation-matrix and examples tests, not slow,
give 2071 passed, 1 skipped. The lint steps pass and `tests.reader_output` exits 0. Vale gave no
error before this merge. The fast suite did not run again here. CI runs it. The shift lead starts the
branch's slow suite after the last sync.

*The merge with #1725.* Both changed `attach_stationary_intervals`. It now profiles the free
flat-rotation angles, then each flagged site's modulus except one on a shared position, whose row
already carries the position's interval. An angle on a shared position follows the same rule as any
other, so #1725's docstring sentence that its angles are still profiled is gone.

*Next:* nothing here. The flat-rotation angle was put to Mike on the pull
request (2026-12-24), and his answer is WP-1327's.

### 2026-12-23 — `rietx watch`'s pointer line has a test (PR #2557)

`rietx watch` started with no directory says where fits record when that is somewhere else, and
a test now holds it to that. Before, the line could have been printed on every start, or never,
with no test failing. A ghostshift runner wrote it with WP-2374's other missing tests.

*Done.* `test_the_banner_names_the_configured_root_only_where_it_is_not_scanned`
(`tests/test_watch_app.py`) reads the banner of a started server twice: with no directory, and
with one named. Both planted errors (1644-01, -02) passed the old tests on main at `8ca0f1d03`
and fail it. The note was the only one in `### Inherited`, so the section is gone. No source
changed.

*Next:* unchanged. C1b, making the angle intervals opt-in, is the one task left.

### 2026-12-20 — C3 and C4 kept, and C1b is ruled (PR #2417)

Two of the four post-answer costs this WP inventoried stay on by default, and
the third has its ruling. The fresh compile at the answer (C3) is what makes the
reported Rwp, χ² and calculated curve describe the returned parameters, so
turning it off would change the answer a user reads, not only the time. The
exchangeability scan (C4) costs 0.1-2.7 % of a fit for evidence the default
summary prints. Mike ruled C1b on 2026-12-10: the angle intervals become
opt-in and the modulus interval stays automatic. That build is the one task
left. A ghostshift runner did this docs-only pass.

*Done.*

- **C3 and C4 ticked as kept.** The 2026-12-08 entry settled both but recorded
  no blind check, so this pass ran one. The `decision-check` agent picked keep
  for each, a clear call, with no trigger. Its crux for C3 is a fact: the fresh
  compile decides which model the reported statistics describe, and it also
  measures a bank's result on fine Lorentzian windows (#193). Turning it off
  changes the model, and Rule 5's *Arithmetic accuracy* says a speed change
  leaves the model as it was. Its
  crux for C4 is a judgement: a few per cent of a fit buys rows the structure
  and cell summaries print and the skill's rule 13 reads.
- **C3's evidence corrected.** The checker found the task's "#272: 1.38 % of χ²
  on Si SRM 640c" stale. That figure came from a compile that claims nothing
  moves. The frozen-against-fresh gap is 8e-5 on Si, at most 2.8e-3 on the
  acceptance fixtures and 1.3-2.1e-2 on the QPA round-robin chain, from the
  comment on `refine.FROZEN_COMPILE_CHI2_REL`. The task now quotes those. The
  pick does not move.
- **C1b's ruling folded into its task**, from the 2026-12-20 triage note in
  `### Inherited`, which is deleted. Checked against Mike's comment on #1075
  (2026-12-10) and against the code at `15dc86fba`:
  `attach_stationary_intervals` still attaches both kinds.
- The inventory's costs predate C2, which removed evaluations from the same
  post-answer stretch. Not re-measured: a lower cost cannot turn a keep into a
  removal.

*Settled by Claude* (checked blind, both clear calls).

1. C3 stays on by default. Grounds: Rule 5, *Arithmetic accuracy* (a speed
   change leaves the model as it was) and #272. Alternatives: off by default
   with the fresh compile opt-in, which would change a default for every user
   and so be the maintainer's; or leaving the task open.
2. C4 stays on by default. Grounds: its cost against the summary rows and the
   skill rule that read its output. Alternatives: opt-in through `ref.report()`,
   which would also need new code there, since the report reads the result's
   field and computes nothing; or leaving the task open.

*Next.* Build C1b on Mike's ruling: in `attach_stationary_intervals`, stop
profiling the angles and keep the modulus profile, with
`modulus_profile_withheld` beside it. Then re-time the `stationary` fixture
against Mike's 2.3 s for the modulus's 29 refits, update the skill's
magnetic rows if an angle row's interval is named there, and close this WP.

### 2026-12-13 — the live view counts a Pawley fit's intensities

On a Pawley fit, `rietx watch` showed a GoF and χ² computed as if the fit had
only its table parameters, leaving out the hundreds of reflection intensities
it also refined. The history record and the result had them right. The live
view now quotes the same numbers as the record, because every reader of the
parameter count takes it from one function. The GUI's background band and the
automatic instrument hold read that count too now. Rietveld and Le Bail fits
are unchanged to the last bit.

*Done.* PR #2210. `optimize.statistics.count_free_parameters(model, table)` is
P for one pattern: the table's free paths plus the Pawley block. It replaces
`refine._pawley_n` at its three sites (the stage's Rwp, the node, the result's
statistics) and the table-only count at four more: `viz.snapshot` (the live
view and `status.json`), `gui.preview` (sends Rwp alone, so nothing visible
moves), `optimize.background_band.CurveEsd.n_free` with the GUI band's header
(the tooltip's "M other parameters free"), and `refine._residual_is_noise`
(Hill & Flack's Q in the instrument hold). The viz module imports
`optimize.statistics`, never `refine`, so the WP's constraint holds without
changing the sink's signature. Tests: a Pawley fit whose every stage's
snapshot equals its node's GoF, χ² and P (`tests/test_snapshot.py`); a source
scan failing any call taking P whose argument reads `free_paths`, bar the
joint fit's `_joint_aux_counts` layout; the band's counts on a Pawley model
(`tests/test_gui_background.py`); the P the hold hands Q
(`tests/test_instrument_hold_noise.py`). Each broken on purpose once: the
snapshot test failed on P 3 against 20, the scan named `viz/snapshot.py`, the
hold test on 10 against 27.

*Measured* (macOS arm64, `.venv` `[dev]`, numpy backend). The live view's last
stage, before and after, on three Pawley fits; after equals the node:
synthetic LaB₆ (`tests/test_pawley.py`, N 3167, P 10 → 27) GoF 1.0360 →
1.0388; NAC 11-BM (`examples/nac_11bm.py`'s Pawley step, N 22 003, P 13 → 65)
GoF 5.1104 → 5.1164; fluorapatite (`tests/test_acceptance_fap.py`, N 5750, P
14 → 220) GoF 1.4022 → 1.4281, reduced χ² 1.97 → 2.04. The gap grows with
the block's share of the points: 0.3 %, 0.1 % and 4 % in χ².

*Settled by Claude* (blind `decision-check`: the same pick on all five, each a
clear call, no trigger). (1) The count lives in `optimize.statistics` and the
snapshot calls it, under CLAUDE.md's "optimize.statistics is the one
authority" for counts and Rule 5, *Convention*. The alternatives were the
WP's own suggestion, passing the count into `write_snapshot` (a duck-typed
sink protocol a caller's own object implements), and a method on both model
classes. (2) The Durbin-Watson hold takes the same P, under Hill & Flack's
definition of P as the refined parameters and its docstring's promise that d
sits beside the record's N and P. It declines the hold more often, only where
a Pawley block exists and every phase reads unseen; no fixture reaches that.
The alternative was the table count. (3) The band tooltip counts the block,
since the band's covariance and χ²_red already did. The alternatives were
words saying M is table parameters only, or nothing. (4) What a reader
receives changes on Pawley fits only, as corrections to existing values,
under the 2026-11-22 delegation (`docs/rulings.md`). (5) Not generalised, see
below.

*Not generalised.* The `stage_start` event's `n_free` stays
`len(free_paths)`: the event declares it aligned with its `free_paths` list
and the `eval` values, Pawley tail excluded, and nothing divides by it. The
GUI plan panel's per-stage "N free" stays a table count: it is read before
any compile, when the block's size is unknown, and says what a glob frees.
The joint fit's per-pattern count spells the block out beside its own table
layout (`joint.py`), already right.

*Code review* (`/code-review high --fix`): seven nits, no bug. Acted on: the
band tooltip (a missed sibling, now counted), the snapshot test pairs stages
by order, the count's docstring lists its real readers, the joint comment
says it mirrors the count, the scan says its reach (it sees a call's own
arguments, not a P counted into a variable first). Declined: `stage_start`'s
count (above), and a Pawley test of the hold's decision, replaced by the
pinned count after the decision check asked for one.

*Gates.* The fast selection on `33f25bf25` (same venv and platform, under the
serial lock, load average 10-15): 17912 passed, 548 skipped, 31 xfailed, 0
failed, in 9.3 min. Main moved since the last quoted count, so the +3 tests
are not checked against a base run. The three added cost 3.2 s together, 2.8 s
of it the source scan. The hold test landed after that run and passed alone
with its file (25 passed). Lint as CI runs it: ruff clean, tutorials format
clean, Vale 0 errors and 307 warnings, none on a file this branch touches.
`tests.reader_output`: exit 0. No full suite: no measured number moves. No
generality review: the audit table is untouched and nothing here adds a
heuristic.

*Next.* C1b on Mike's answer on #1075. Then C3 and C4 as the inventory left
them.

### 2026-12-12 — C1a landed: a profile refit builds its statistics alone

A profile interval refits the model once for every value it tries. Each refit
used to assemble a whole result, with bond geometry, phase fractions and every
answer diagnostic, and then read one number from it: the data's χ². Each refit
now stops once that number exists. The intervals a fit reports are unchanged to
the last bit, and so is every history node the refits record. On the magnetic
fixture where the intervals run unasked, they now take two thirds of the time
they took. Whether they run by default at all is C1b, still Mike's to decide
on #1075.

*Done.* PR #2201. `Refinement._trial(statistics_only=True)` marks a trial whose
`run_stage` computes the statistics and the parameter rows, writes the rows'
esds onto the models as a whole run does, and returns a private
`_ProfileRefit` (status, statistics, stage record, node id). It builds no
`RefinementResult` and freezes no answer. `parameter_interval._walk` builds
its trials that way, so the automatic intervals and `Refinement.profile_interval`
both gain. `_build_result`'s statistics and parameter rows moved, unchanged,
into `_answer_statistics` and `_refined_rows`, which both paths call.
`_apply_esds` now takes the rows rather than a result. New test in
`tests/test_parameter_interval.py`: the same profile forced back to whole
results is equal field for field, every recorded node's state and metrics
included, with and without history (2 cases). Broken on purpose once (the
esds not written in the lean path): the history case failed on the node
states. The file's module fixture now draws its fit to `tests/output/`.

*Measured* (macOS arm64, `.venv` `[dev]`, numpy backend, compiled tier on;
base `f32db7f91` against `80ca041d4`, each a snapshot; telemetry off; run
under the shift's serial lock, load average under 10). Bit-identity: the six
fits of the inventory, `stationary` three times, compared as JSON with every
history node's metrics. Only `provenance.created_utc` differed. `stationary`:
the automatic intervals took 6.32-6.42 s before and 4.20-4.22 s after, a third
less. The whole fit went from 6.74-6.84 s to 4.62-4.65 s. The other five fits
run no interval, and their totals agreed within one run's noise. The
inventory's 29-56 s for the same intervals was measured on 2026-12-08 at a
load average of 30-40, before WP-2317's later stops; read the ratio, not the
seconds. The intervals still cost about ten times the 0.4 s fit they follow.

*Settled by Claude.* (1) A probe at which the whole result would have raised
is now measured, where it used to end its side of the interval as an error.
Grounds: the interval measures a χ² profile, and a failure in a builder χ²
never reads is not a fact about the profile; no fixture has such a probe. The
alternative was to keep running the builders that can raise, giving back most
of the saving. (2) The lean path is a private flag on the trial, like
`_auto_intervals`, so `run_stage`'s annotation still says it returns a result
while a statistics-only trial returns `_ProfileRefit`. Grounds: Rule 5,
*Convention*; the flag has one setter and one caller. The alternatives were a
union return type in the public signature, or moving the stage body into a
private method. The blind `decision-check` picked the same on both: (1) a
clear call, (2) a lean towards clear. It asked that the task's "no number
moves" name (1), now done.

*Not generalised.* `fraction_profile.profile_fraction` refits the same way
but reads each refit's phase fractions, so it keeps whole results. The
other trials (layer 2's rivals, distortion, body misfit, the GUI's trial run)
read more of the result than χ². The timing quoted in
`attach_stationary_intervals`' docstring (2.6-16.7 s) is from WP-2060 on other
fixtures and was not re-measured.

*Code review* (`/code-review high --fix`): four nits. It wrote finding (1)
above into `_ProfileRefit`'s docstring, and found the test file drew no plot.
Declined: the return annotation (settled call 2), and a recorder summary for a
statistics-only trial with telemetry on, which no caller can reach since every
profile refit passes `telemetry=False`.

*Gates.* The fast selection (same venv and platform, under the serial lock) ran 17837 passed, 536 skipped, 31 xfailed, 0 failed, in 10.6 min. The new test's two cases cost 9.9 s together in that run (`tests.added_test_times`), each two fits and two profiles. Lint as CI runs it: ruff clean, tutorials format clean, Vale
0 errors and 307 warnings, none on a file this branch touches; audit table,
code references, rulebook and skill caps unchanged. `tests.reader_output`: exit
0. No full suite, since no measured number can move. No generality review: the
audit table is untouched and nothing here is a heuristic.

*Next.* C1b on Mike's answer on #1075. Then C3 and C4 as the inventory left
them, and the live view's Pawley degrees of freedom.

### 2026-12-11 — a repair: the test fix that landed after C2's entry

One commit landed on PR #2170's branch after the entry of 2026-12-10, and no
entry recorded it, so the session-start scan flagged the WP. The commit fixed a
test, not the package: the new evaluation counter read 0 on Python 3.11, so
CI's 3.11 leg failed on it. The entry below reconstructs it. This repair
changed only this file and the index (ghostshift runner, close-only batch,
PR #2179). The WP stays open: C1a is unbuilt, C1b is Mike's to decide on #1075,
and C3, C4 and the live view's Pawley degrees of freedom stay as the entry of
2026-12-10 left them.

*Next.* Unchanged from the entry of 2026-12-10: C1a, then C1b on Mike's answer.

### 2026-12-10 (2nd session) — the evaluation counter reads past a comprehension (reconstructed post hoc)

Reconstructed from the commit's stat and message, and dated by it.
`62c9e00a6` (08:25 UTC) changed `tests/test_answer_evaluated_once.py` alone
(+14, -1). Its message gives the cause. The counter named the reader of each
evaluation by its immediate caller's frame. Python 3.11 runs a list
comprehension in a frame of its own, which 3.12 inlines (PEP 709). The joint
runner's `_stage_end_rows` evaluates inside one, so its count read 0 on CI's
py3.11 leg. The counter now walks past comprehension and generator frames to
the function that holds them. The package is unchanged, and so is every number
the entry below quotes. PR #2170 merged at 09:17 UTC. The commit records no
local run of its own.

### 2026-12-10 — C2 landed: each model is evaluated at an answer once

A fit used to compute the same curve several times over at the end of each
stage and after its last stage. Each of those curves is now computed once and
handed to every reader that needs it. Every number a fit returns is unchanged
to the last bit. This was checked on the six fits of the inventory and on every
history node they recorded. The saving is small, 0.3-2.1 % of a fit by the base
tree's own timers, plus part of the window-loss check. It costs no accuracy and
needs no ruling.

*Done.* PR #2170. Each stage evaluates its frozen model at its answer once. The
stage's Rwp, the history node's metrics, the window loss's frozen Bragg sum and
the opt-in stage report read that one evaluation. After the plan, the frozen
χ² behind `FROZEN_COMPILE_STALE` reads the last stage's curve, and the fresh
compile is evaluated once for both its χ² and the result's `y_calc`. The joint
fit does the same per pattern. The live-view snapshot now takes its curve and
its background from one call, where it ran the background twice. The curves
ride on `_StageHold.curves`; `evaluate_with_background` (both geometries) takes
an optional `bragg=`, and `window_loss` an optional `frozen=`. New test file
`tests/test_answer_evaluated_once.py` (9 tests): it counts each reader's
evaluations, and it checks that every handed-on array equals a fresh
evaluation with `np.array_equal`. Broken on purpose once (the node's curves not
passed): it failed with `assert 2 == 0` on the node's evaluations.
`test_telemetry.py`'s snapshot count now reads one background pass a stage,
not two.

*Measured* (macOS arm64, `.venv` `[dev]`, numpy backend, compiled tier on,
base `9b4230466` against this branch; load average 60-70 from other sessions,
so seconds are ranges). The probe of 2026-12-08 ran the six fits three times
on each tree, telemetry off, interleaved. Bit-identity: every field of all 18
pairs of results, and every history node's metrics, compared as JSON; only
`provenance.created_utc` differed. Outer evaluations at the answer's readers
per fit, base → branch: `srm660c` 19 → 9, `nac` 17 → 8, `magwidth` 10 → 5,
`joint` 30 → 26, a series of four frames 19 → 11, `stationary` (88 interval
refits) 2470 → 2290. Seconds the base spent on the removed evaluations, read
off its own timers: 0.04-0.06 s (1.2-2.1 %) on `srm660c`, 0.01-0.03 s
(0.3-0.9 %) on `nac`, 0.002 s (0.3-0.7 %) on `magwidth`, 0.03-0.05 s
(0.3-0.4 %) on the joint fit, 0.19-0.20 s (0.9-1.1 %) on the series and
0.17-0.24 s (0.4-0.6 %) on `stationary`. The removed frozen Bragg sum inside
the window loss is not timed on its own. The window loss per call moved from
27.6-54.1 ms to 8.2-30.1 ms on `srm660c` and from 32.5-65.1 ms to 22.1-28.3 ms
on the series, within the load's noise elsewhere.

*Settled by Claude.* (1) Scope: the siblings of the same mechanism were fixed
with C2, not filed. Grounds: a defect's siblings are found and fixed
(`docs/rulings.md`, 2026-11-22), and a bit-identical speed change is Claude's
call (Rule 5, *Arithmetic accuracy*). The alternative was C2's literal
single-fit text. (2) The live-view snapshot keeps its own evaluation. Handing
it the stage's curves would change the `write_snapshot` call every sink
receives, and a caller's own object can be a sink, so its old signature would
raise mid-fit. Passing the curves to the package's own recorder by type would
miss every series fit, whose stream wraps the recorder. Only its duplicate
background pass was removed. The blind `decision-check` agreed on (1) as a
clear call. On (2) it added the one-call option, which was adopted, as a lean.

*Gates* (macOS arm64, `.venv` `[dev]`, on this branch merged with
`origin/main` at `c946c489c`): the fast selection ran 17619 passed, 497
skipped, 31 xfailed and 3 failed, in 19.5 min under a load average of 60-70.
The three failures were `test_window_slack.py` stand-ins for `window_loss`
that took no keyword. They now take one, and the file runs 14 passed. The
nine new tests cost 10.0 s together in that run. `tests.reader_output`: exit
0, unchanged. Vale as CI runs it: 0 errors, 306 warnings, none on a file this
branch touched. Ruff clean. No full suite, since no measured number can move.
No generality review: the audit table is untouched and nothing here is a
heuristic.

*Code review* (`/code-review high --fix`): no correctness finding. It made
the new test declare the compiled tier and draw its fits to `tests/output/`.
It found one older defect, the live view's degrees of freedom on a Pawley fit,
now a task above; no open WP owns the live view's statistics.

*Next.* C1a (the interval refits' whole results), then C1b on Mike's answer.
C3 and C4 stay as the inventory left them.

### 2026-12-09 — the interval question is Mike's

C1b is Mike's to decide. *Settled by Claude* under `docs/rulings.md`
§ Triggers (2026-11-04: magnetic-path defaults are Mike's, and a question goes to him
on #1075), since the intervals run only on a magnetic fit; the blind `decision-check` agreed (a
clear call). The maintainer's 2026-12-08 words on time spent in a fit were given on WP-2232,
and applying them here would widen them. The alternative was to bring it to him. The
question for #1075 is drafted and waits for his approval to post. C1a and C2 need no answer.

### 2026-12-08 — the inventory, and one question

A default single-pattern fit spends 8-23 % of its time after its last solve,
and a joint fit 2-5 %. Almost all of that is assembling the result and
writing the record, which evaluate nothing. The work that does refit or
re-evaluate after the answer is small: 3-9 % of the non-magnetic fits and the
joint fit, and 12-17 % of the sub-second magnetic-width fit. Most of it is the
fresh compile that makes the reported Rwp true.
The exception is large. On a magnetic fit where a moment sits on a symmetry
direction, the automatic profile intervals cost 23-46 times the fit itself
(88 refits, 29-56 s, on a fit of 1-2 s). About 30 % of that is each refit
building a whole result it never reads. Removing that waste changes no number
and is queued here. Whether the intervals stay on by default at all is the
decision below.

*Done.* Measured six fits (table above), three runs each with telemetry on and
off, on a loaded machine. No code changed. The probe wrapped callables at run
time; its method is in Context. Filed as a new WP: WP-1335 owns the opt-in
report's cost and WP-2317 the solves, so no open WP owned this. Renumbered
from 2353 to 2354 before the PR, since #2112 took 2353. PR #2115.

*Measured* (macOS arm64, `.venv` `[dev]`, numpy backend, compiled tier on,
rietx 1.14.0.dev0 at `1adfa04ab`; load average 30-40 from other sessions, so
seconds varied 2-6× between runs and shares are the figures to read). See the
table. Two findings beyond the table: the stage Rwp and the history node
evaluate the same model at the same values on every stage, and the fresh
compile is evaluated twice after the plan (C2). No default fit builds a
`FitReport`, a stage report, a Layer-2 suggestion or a replay.

*Settled by Claude.* C1a and C2 are speed-only and move no number, so they
are Claude's to land under Rule 5's *Arithmetic accuracy* and Yue's
2026-11-27 ruling. C3 and C4 stay on: C3 is what makes the reported Rwp and χ²
describe the returned parameters (#272), and C4 costs at most 2.7 % for
evidence the report otherwise lacks.

*Decision for the maintainer (C1b).* **Should the automatic profile intervals
stay on by default for magnetic fits?** What it is: when a moment angle ends
on a direction the symmetry fixes, its esd cannot be read, so the fit walks
that angle and refits at each step to find where χ² rises by the cut. The
fixed angles and the modulus of the site get an interval beside the value.
The refined values and esds do not change. Cost: 29-56 s on the fixture,
23-46 times the 1-2 s fit, 96-98 % of the call. After C1a, about 70 % of
that remains. Options: (a) keep them on after C1a; (b) make them opt-in, with
`MOMENT_ANGLE_STATIONARY` naming `ref.profile_interval(...)` as the next call,
the form WP-2060 built before Mike's ruling. The trigger: it changes what a
default does for every magnetic user. Routing: the stationary angle's
interval was ruled under WP-2002 B2, and the modulus interval by Mike
on #1075 (2026-11-04/05), and magnetic-path defaults are Mike's under the
2026-11-04 split. So the question is whether to send it to Mike (a draft
comment is in the shift's scratch, `post-fit-timing/drafts/`), or whether
your 2026-12-08 principle ("not spend more time in a fit") rules it directly.
Lean: (b), a lean and not a clear call. The crux is whether a magnetic user
reads the interval on most fits. If they do, (a) after C1a is the better
default; nothing measured says how often they do.

*Next.* Land C1a, then C2, each with a bit-identity test (Acceptance). Then
C1b once ruled.
