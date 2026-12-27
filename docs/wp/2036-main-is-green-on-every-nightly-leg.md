# WP-2036 — main is green on every nightly leg: a full suite that finishes, two Windows tooling tests, and answers that move with the platform

Milestone: unscheduled · Status: ✅ 2026-11-24 — the nightly of 11-23 passed all six jobs and the Mac full suite passes; the comparison standards declare their suites' closing stage (PR #1816)
Track: The repo's own process
Depends on: 2045 (the `full` job cannot finish before it); 2048, 2049 and 2050 (three slow rows red by rounding until each lands); 2002 soft, the closing stage that moved most of these; 2012 soft, the LaB6 axial mirror

## Goal

Every job of `nightly.yml` passes on `main`, and the full suite passes on an arm64 Mac.
Each answer a guide page or an acceptance test quotes is either the same on every
platform or quoted only to the precision the platforms share.

## Context

`nightly.yml` runs six jobs at 06:00 UTC. It has been red every night from 2026-10-16
to 2026-10-23, the last run checked (run 39940543791, `3e0dc6f7`). The failures have
four separate causes. They share this WP because they share its acceptance: one green
nightly.

**1. The Linux full suite no longer finishes.** On 2026-10-22 (`d01ae735`) the job
`full suite (Linux, incl. slow acceptance)` ran the whole suite in 1 h 37 min. On
2026-10-23 it reached 32 % at its 150-minute `timeout-minutes` and was cancelled, so it
printed no `--durations` table. Two stretches account for most of it: 7 % → 11 % took
48 min and 11 % → 15 % took 52 min. The four fast jobs took the same time on both days
(Linux 3.12: 15 and 18 min). PR #1085 merged between the two runs, at 23:30 on
2026-10-22. It is WP-2002's single-fit actions, which end every plan in a closing stage
at tight windows. So the full suite has not completed on Linux since the closing stage
landed. The slow tests that #1085 added or moved have therefore never run on Linux on
`main`. On an arm64 Mac the slow selection takes 18-19 min. The job's comment records
an earlier budget: 77 min of the old runtime was indexing-acceptance fixture setup on
the 2-core runner. Cause not measured. `workflow_dispatch` is on, so a run can be
started by hand.

**2. Two Windows-only tooling failures.** Both appear only in `fast suite (Windows)`.
- `tests/test_closed_wp_writes.py`, 5 tests, red every night since 2026-10-17. WP-1994
  shipped `.claude/hooks/closed_wp_writes.py` on 2026-10-16. Each test gets `[]` where
  it expects a closed WP (`assert [] == ['0001-closed.md']`). *Hypothesis, not run*:
  `_git` calls `subprocess.run(..., text=True)` with no `encoding=`, so Windows decodes
  git's UTF-8 output as cp1252. Every byte of ✅ (E2 9C 85) decodes in cp1252, so
  nothing raises. The status then reads `âœ…`, `wp_index.STATUS_RE` never matches, and
  no WP looks closed. Seven more hooks call `subprocess.run(text=True)` without
  `encoding=` (`handover_owed.py`, `session_start.py` ×3, `session_usage.py`,
  `worktree_remove.py`, `worktree_only.py`, `worktree_create.py` ×2).
  `tests/test_portability.py::test_every_text_io_call_names_its_encoding` exists for this
  class and does not see `subprocess.run(text=True)`.
- `tests/test_manual.py::test_the_page_contract_fails_what_it_should`, 2 errors, red
  since at least 2026-10-16: `ValueError: the environment variable is longer than 32767
  characters`, at setup and at teardown. *Hypothesis, not run*: pytest writes each
  test's node id into `PYTEST_CURRENT_TEST`, and this test's parametrize id is the
  page text itself, which runs past Windows' 32 767-character limit. An `ids=` would
  fix it.

**3. Two guide scripts print different numbers on different platforms.**
`tests/test_examples.py::test_every_guide_script_prints_what_its_page_quotes` runs each
`examples/guides/*.py` and checks that its page quotes only lines the script printed.
Linux passes both cases below. macOS CI failed `moment` on 2026-10-22 and `qpa` on
2026-10-23. Windows failed `moment` on 2026-10-23. An arm64 Mac (`[dev,jax]`, Python
3.12) fails both on `882644c1`.
- `qpa`. `docs/docs/guides/qpa.md` quotes `NAC 96.92 ± 2.24 wt%` and `CaF2 3.08 ±
  2.24 wt%`. On the Mac the script prints the same fractions at **± 0.21 wt %**. This is
  not rounding: one esd is ten times the other. The same run prints `HIGH_CORRELATION`
  on `phases.1.scale ~ phases.1.extinction` (ρ = +0.996) and `FLOOR_HIT` on two CaF₂
  Biso values. A near-singular block like that is where an esd depends on how the
  covariance is cut, so the platforms' LAPACK builds are a suspect. On the Mac SciPy
  and numpy link Accelerate, and on Linux OpenBLAS (WP-2002, 2026-10-21: Accelerate's
  `gesdd` failed where OpenBLAS's decomposed). Not measured. Which esd is honest is the
  question, and a user quoting either one is told nothing.
- `moment`. WP-2002 found on 2026-10-22 that the guide's two refinement rounds stop at
  one of two nearby points under a 1e-14 nudge to the start (0.41 or 0.47 esd of scale
  shift; Linux takes one, the Mac the other). It changed the page to quote only what
  both share (`6f1d131d`). The page still fails. On Windows it quotes `|m| = 2.04 ±
  0.05 μB` where the script printed `2.03 ± 0.05`. On the Mac the script stops at
  `examples/guides/moment.py:112`, `assert steps[1][0] < 0.001` (round 2's move in
  |m|).

**4. Four slow tests fail on an arm64 Mac.** They fail on `main` `12f459e5`, which
contains #1085 (darwin/arm64, `[dev,jax]`, nothing else running; full `-m slow`
selection 4 failed, 404 passed, 12 skipped, 14 xfailed in 18 min 23 s). Whether they
fail on Linux is unknown until item 1 is fixed.
- `test_staged_start_invariance.py::test_the_biso_start_does_not_change_the_answer[cpd1a]`:
  Biso starts 0.5 and 1.5 Å² land 0.175 plain esd apart on `instrument.profile.x`
  (bar 0.1; plain esd is the esd without the Bérar-Lelann inflation). WP-2012's
  Inherited notes the cause: cpd-1a's QPA protocol frees the instrument Lorentzian `x`
  and each phase's `lor_size` together. Both go as 1/cosθ, so only their sum is
  determined.
- `…::test_the_axial_sizing_floor_does_not_change_the_answer[lab6]`: `AXIAL_SIZING_FLOOR`
  0.02 against 0.05 lands 8.82 plain esd apart on `instrument.geometry.axial_hl`. This is
  WP-2012's S/L ↔ H/L mirror. The test's lab6 Biso row is already a strict xfail citing
  WP-2012, and this row is not.
- `…::test_the_axial_sizing_floor_does_not_change_the_answer[cpd1a]`: a strict xfail
  that passes (XPASS(strict)). Its reason expects 0.138 plain esd on corundum's cell c
  behind the closing stage, and here it comes in under the bar.
- `test_acceptance_magnetic.py::test_the_150k_null_finds_no_moment`: the null's Rwp is
  0.0991227 against the nuclear-only fit's 0.0992423, 1.2e-3 relative against a bar of
  1e-3. The moment is still reported unsupported. The Rwp assertion is the only one
  that fails.

Items 3 and 4 are one class: a fit with two nearby stopping points, where the platform
picks the point. The local reproduction is a relative nudge of 1e-14 to one start value,
which reproduced Linux's answer on a Mac in WP-1930. A test or page that quotes one
stopping point's digits fails on the other platform whatever the code does.

The full Linux job failed once before in this window, on 2026-10-17:
`test_lebail_alternation.py::test_the_state_the_loop_keeps_is_the_state_a_hand_loop_would_continue_from`.
It passed on every later night, so it is out of scope unless it recurs.

**Since 2026-10-24** (folded from the Inherited notes of WP-2003, 2037, 2043
and 2045 on 2026-10-25):
- **The `full` job's hang was one closing stage, and #1161 cut it.** The
  hostile series' (`test_acceptance_sequential.py`, `chained_all`) cpd-1b warm
  fit stopped at `axial_sl` 557.8 and its closing stage ran to its cap, over
  50 CPU-minutes (WP-2043). WP-2045 made the last declared stage converge, and
  the module now runs whole in 92 s on an arm64 Mac. The Linux before is the
  `c9dde14` run (40116626316), which completed in 1:55:14 with 6252 s of that
  series' fixture setup. A lead WP-2003 measured on a 4-core Linux container
  may still cost Linux time: FCJ node counts that climb to the 512 cap miss
  the `leggauss` cache, and with default BLAS threading one
  `leggauss(444)` took 5.4-6.0 s against 0.014 s on one thread
  (`model/profiles/fcj.py:88-92`; `docs/wp/2003-batch/reseed.md`).
- **The same `c9dde14` run was red on three slow rows**: the Le Bail NaN raise
  (task below, now WP-2048), `test_the_intermediate_tolerance_does_not_change_the_answer[lab6]`
  as XPASS(strict), and the lab6 axial-floor row at 8.820 plain esd.
- **`moment` failed on Linux x86-64 at `1174cbf`** (WP-2037's container,
  `[dev]`): round 1's move in |m| was 0.1034 against the script's `< 0.10`.
- **An extra-peaks assertion holds by 0.3 ppm against an esd of about 51**
  (WP-2043): `tests/test_acceptance_extra_peaks.py:230` asserts that declaring
  the intruder recovers the clean cell more closely than ignoring it, −0.1
  against −0.4 ppm on 1.10.0. A rounding change can reverse it with no physics
  change. What the data supports is that ignoring costs the cell its
  precision (esd ×9.9). Which to assert is the maintainer's call, and the
  docstring's "ignored must not recover" is stale.
- **An indexing answer's axis order moves with the platform** (WP-2043):
  notebook 03's orthorhombic P cell printed a and c swapped on Linux. No prose
  quotes the order, so nothing fails.

## Non-goals

- Removing the S/L ↔ H/L mirror or the `x`/`lor_size` degeneracy. Those are WP-2012's.
  This WP marks the rows that fail because of them, citing WP-2012, as the lab6 Biso row
  already does.
- WP-2002's open rulings (the evaluation windows, its sixth round).
- Raising `timeout-minutes` without the durations table that says why. The job's
  timeout is a runaway guard (root CLAUDE.md § Testing headlines).

## Tasks

- [x] Linux full suite: start `nightly.yml` by hand on `main` with `--durations=50`
      reachable (a temporary branch workflow if needed), find what slowed after #1085,
      and fix the cause. Rebudget only if the cost is the closing stage's own and the
      durations table says so. *Cause found by WP-2043: the hostile series' closing
      stage at a runaway answer, which WP-2045 owns. What remains here is the re-run
      and its durations table once 2045 lands.* *Done 2026-10-25 by the
      scheduled nightly on `deff4c301` (run 40184228951): the job completed in
      2:05:47, 4 failed / 12 157 passed / 218 skipped / 41 xfailed. The hostile
      series left the 25 slowest rows. Against 2026-10-22 (1:36:13, 11 586 tests)
      the suite gained 830 tests and 30 min spread across it, with no row the
      closing stage's own, so the limit was not rebudgeted. Its margin is now
      1.19×; the next session reading a timeout reads this table first.*
- [x] Windows `test_manual`: give the page-contract cases `ids=`, and confirm on the
      Windows leg. *Done by WP-2043 (#1146): the long page is `id="over-the-cap"`;
      the Windows suite passed every test on `ac1ee1e`.*
- [x] Windows `closed_wp_writes`: confirm the cp1252 hypothesis on a Mac (run `_git`'s
      decode as `cp1252`), name `encoding="utf-8"` on every `subprocess.run(text=True)`
      in `.claude/hooks/`, and extend `test_every_text_io_call_names_its_encoding` to see
      `subprocess.run(text=True)` and to walk `.claude/hooks/`. *Done by WP-2043
      (#1146): `tests/test_portability.py` walks `.claude/hooks/` and `.claude/skills/`
      and sees text-mode `subprocess` calls.*
- [x] `qpa` guide: find why the esd differs tenfold between Linux and the Mac, decide
      which is honest, and fix the package if the covariance depends on the LAPACK
      build. Change the page only if both values are honest readings of one fit.
      *Done by WP-2044 before 1.10.0. The cause was not LAPACK but GSAS-II's step in
      the Sabine Laue factor at x = 1, which a forward-difference column straddled on
      one platform. E_L is now continuous and the page quotes CaF₂ 3.58 ± 3.53 wt %
      on both.*
- [x] Windows fast job's `timeout-minutes: 45`, before the next cut: `RELEASING.md`
      step 4 reads this job as a gate, and on 1.10.0's release commit it read
      cancelled after the suite had passed (44:29 against 24:23 two hours earlier).
      Rebudget it from the measured range so that it stays a runaway guard.
      `tests/CLAUDE.md` § Budgets in tests says a budget that is not several times
      the cost is a load sensor. *Done 2026-10-25: 120 min, from the last 30
      nightlies' job times (handover entry).*
- [x] The Le Bail NaN raise: reproduce `test_cell_runaway_safety.py::
      test_a_wrong_triclinic_le_bail_fit_raises_no_degenerate_cell_error` (red on
      `c9dde14`'s `full` job, read off the log). If it reproduces it is a raise in a
      shipped path, and it goes to a WP of its own rather than staying here.
      *Reproduced 2026-10-25 at four of six 1e-14 starts on an arm64 Mac; filed
      as [WP-2048](2048-a-non-finite-step-ends-a-stage-rather-than-the-fit.md).
      The row stays red on whichever platform rounds into it until 2048 lands.*
- [x] `moment` guide: make the page and the script's own asserts hold at both stopping
      points, or make the rounds land on one point. *No longer reproduces
      (2026-10-25): every assert held at ten 1e-14 starts on an arm64 Mac (round
      1's move 0.0859-0.0873 μB, scale shift 0.47 esd), the Linux fast legs pass
      it on #1161's CI, and Windows passed every test on `ac1ee1e`. Confirmed or
      reopened by the next green nightly.*
- [x] The four slow tests: re-run on Linux once task 1 lands. Mark the lab6 and cpd1a
      start rows that fail through WP-2012's degeneracies as strict xfails citing it.
      Resolve the cpd1a XPASS. Find whether the closing stage moved the 150 K null's Rwp
      ratio, and fix the fit or the bar on that evidence. *On an arm64 Mac all
      four now hold (2026-10-25, `deff4c301`, `[dev]`): the 150 K null and both
      axial-floor rows pass, and the three start rows that fail carry strict
      xfails citing WP-2002 or WP-2012 (lab6's intermediate-tolerance one since
      made not strict, below). What remains is the Linux reading.*
      *Linux, 2026-10-25 (run 40184228951, `deff4c301`): four rows red, each
      reproduced on the Mac by a 1e-14 start nudge (probes in
      `docs/wp/2049-batch/`, `docs/wp/2050-batch/`). (1) lab6's
      intermediate-tolerance row passed under a strict xfail. The two minima
      are an exact S/L ↔ H/L swap at equal Rwp, and of 49 nudged arm pairs 23
      crossed (8.82 esd) and 26 agreed (7.4e-6), so the mark is now not strict.
      (2) The 150 K null was fitted with a closing stage and compared with a
      reference fitted without one; the 1.2e-3 gap was the closing stage. Both
      are now fitted without one, 1.1e-5 at all 12 nudged starts. (3) The
      planted series' blank frame refines zero shift and U..Y against noise
      when its warm rung is accepted: filed as WP-2049. (4) Brucite's
      `HIGH_CORRELATION` count moves 35-42 by rounding, its partners being a
      flat triple: filed as WP-2050. The Le Bail row passed on Linux this time
      (WP-2048).*
- [x] The extra-peaks ordering (Context, "Since 2026-10-24"). *Ruled by the
      maintainer 2026-10-25: assert the inflated esd, not the ordering. The test
      now asserts the declared cell within 20 ppm of clean and the ignored arm's
      esd over 5× the clean one's (9.9× measured); the validation-matrix row says
      the esd reports the worse fit and measures no bias (McCusker 1999 §10,
      surveyed in `docs/practice.md`).*
- [x] Tests: each fix has a test that fails before it, and the 1e-14 nudge is the
      local check for every platform split. *Each change here is to a test, and
      each was checked at the nudged starts that failed it: the null at 12, the
      lab6 row at 49 pairs, `moment` at 10. The Windows limit has no test; its
      evidence is the job-time table in the handover entry.*
- [x] Skill: none expected, since these fix tests, CI and one esd. If the `qpa` esd
      changes, check `references/` for a quoted QPA esd. *None: no package
      behaviour changed here. WP-2049 and WP-2050 each carry their skill row.*
- [x] The `moment` guide's round-2 bar, red on CI's py3.14 shard 2 in 10 of 19 runs
      on main and branches after #1161 (found stewarding #1165). *The page and the
      script quote the loop's own rule, round 2 under its esd, in place of "under
      0.002 μB": that bar sat between two converged fits with no measured
      cross-platform spread (`tests/CLAUDE.md` § Budgets in tests). The crawl
      behind it went to WP-1334's Inherited.*

**Added 2026-11-02** (the ghostshift main-health runner), from the 2026-11-01
nightly (run 41305369905, `f4db7763`): 3 failed, 14 146 passed, in 1:35:05.

- [x] The Le Bail NaN raise, red again on 11-01. *Nothing to do: WP-2048's
      PR #1292 merged at 16:12 UTC, four hours after that nightly started.*
- [x] `test_the_axial_sizing_floor_does_not_change_the_answer[lab6]` at 8.820
      plain esd, red on five of the seven Linux nightlies that ran it since
      2026-10-24. *The two arms report one answer under swapped S/L and H/L
      labels, which the Finger-Cox-Jephcoat profile cannot tell apart, so the
      comparison now orders the pair first, as `test_seed_invariance._answer`
      already did. Same fix for the intermediate-tolerance row, whose
      non-strict xfail is removed. Both rows pass at all 49 nudged start
      pairs.*
- [x] `test_magnetic_solve_acceptance.py::test_the_150k_pattern_has_nothing_to_solve`:
      class 3's trial stopped on `max_iter` on Linux after
      `SOLVE_MAX_CONTINUATIONS` (10) continuations. *Reproduced on the Mac at
      one of six 1e-14 nudges; the others took 3-10. The last stage crawls,
      each 400-evaluation continuation lowering χ² by 0.0002-0.008 of about
      2177, and forward-difference moment columns crawl too (6), so #1206's
      analytic column is not the cause. The test no longer asserts that the
      trial converges. It still asserts the caveat a stopped trial carries and
      the pair bands, which hold either way (0.519 ± 0.247 μB stopped after 2,
      0.518 ± 0.250 converged). The crawl went to WP-1334's Inherited.*
- [x] The two cancelled nights (10-30, 10-31): read the job-time table and
      decide the `full` job's `timeout-minutes`. *Both hit the 150-min cap at
      90 % of the suite, about 1.55× slower than 11-01 at every 10 % mark. Two
      causes stacked: slow runners, and #1189's 10-13 min P −1 subgroup case,
      which #1239 made fast before 11-01. Every job that completed from 10-16
      to 11-01 took 84-131 min, so 150 was 1.15× the slowest pass, a load
      sensor by `tests/CLAUDE.md` § Budgets in tests. Raised to 300, 2.3× the
      slowest pass, on the Windows job's precedent above.*
- [x] The suite alarm pin red on main since #1707: bisect, explain each moved code,
      re-pin. *Done 2026-11-20 (PR #1723); the reasons are in the handover entry.*
- [x] The comparison standards' plans run no closing stage since #1708, while all seven
      acceptance suites they mirror declare `closing_window_tol = 1e-3`.
      `test_compare_ui.py` compares stage lists only, so nothing caught it. Waits on the
      maintainer: declare it in `viz.compare` (moves the example projects and every
      test that builds on the standards), or record that the standards follow
      the package default. *Done 2026-11-23 (PR #1816). Every standard declares
      `CLOSING_WINDOW_TOL`, and the protocol tests compare whole plans. The example
      projects keep the package default for that one field, so a first fit, a guide
      and the GUI are unchanged. Settled by Claude; the grounds are in the handover
      entry. The alarm pin lost brucite's `CONSTRAINT_ACTIVE` info, and zincite's case of
      the triple row is an xfail (WP-1460's Inherited).*

**Added 2026-11-21** (ghostshift runner), from the 2026-11-20 and 2026-11-21 nightlies
(runs 44754238414 and 44910841692), each red on the alarm pin's row alone.

- [x] Fluorite's alarm row, which rounding decides (WP-2225 closed under option 3, so the
      split stays). *The pin leaves out the findings a 1e-14 start nudge turns on or off:
      fluorite's `COVARIANCE_DIRECTION_DISCARDED` and `FLOOR_HIT`, and zincite's
      `FLOOR_HIT`, each only where it names members of the flat width triple
      (`tests.suite_alarms.ROUNDING`). Settled by Claude under WP-2225's option 3, the
      maintainer's memory rule that a spread under perturbation is carried by the bar or
      removed from the minimum, and this WP's goal of quoting only what the platforms
      share.*
- [x] The Le Bail wander row's cost (issue #1733's fold): the `full` job's longest row,
      5586 s on 11-21 and 8230 s on 11-20, in a job at 4:00:43 of its 5 h guard. *Both
      halves of the test declare `closing_window_tol = 1e-3`, as its `worse` fixture
      declares its own setting. The loop then keeps pass 1 of 2, and the hand fit
      continues to the loop's pass 2. The row pins no number, so its question is
      unchanged.*

## Acceptance

One `nightly.yml` run on `main` with all six jobs `success`, and the full suite green on
an arm64 Mac.

```sh
gh run list --workflow nightly.yml --branch main --limit 1
.venv/bin/python -m pytest -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Nightly runs 39940543791 (2026-10-23, `3e0dc6f7`) and 39765617812 (2026-10-22,
  `d01ae735`); the Windows job's red nights 2026-10-16 to 2026-10-23.
- PR #1085 (WP-2002, merged `425334ad`); WP-1994 (`closed_wp_writes.py`); WP-2012
  (the two degeneracies); WP-1930 (the 1e-14 nudge).

## Handover log

- **2026-12-26** — The nightly's Linux job lost its machine three times at 47 % of the
  progress bar. One test took the memory, and the package change it exposed is fixed.
  The status stays ✅ (ghostshift runner, branch `suite-memory-1226` on stack 22).

  *Cause.* The job has two workers and 16 GB. In all three runs the bar stopped at the
  same collected case, whatever the stack. One worker was in
  `test_the_state_the_loop_keeps_is_the_state_a_hand_loop_would_continue_from`, the Le Bail
  alternation from a +2 % cell at 5.1-50°. The other was in the `F m -3 m` magnetic row,
  which peaks at 358 MB. #2648 (stack 18) extracts a Le Bail result's intensities again at
  its answer. Since then this start no longer stops at pass 2. Its widths run away until
  every window is the whole pattern (44 895 points), and its cells grow by about a tenth a
  stage, so the reflection list grows. Where it stops is decided by the last bits: the
  three lost runs were on AVX-512 machines, and the two that passed since stack 18 were
  not. On this AVX2 machine the list went from 124 to 904 reflections in 4 passes. That
  the AVX-512 path went further is inferred, since no machine here has it.

  *Fix.* A Le Bail partition with a stop built flat lists of every window point, then a
  matrix from them, 92 bytes a point beside the model. It now writes the matrix straight
  off the forward model's planes, and its plain cycles are two products with it, 32 bytes
  a point (`CompiledModel._settle_partition`, `_partition_system`). A fixed count of cycles
  keeps its lists and its order of additions. WP-2316 had listed this form and declined it
  for the time it saved, on narrow windows. The test asks its question from the start
  whose pass 2 comes back worse at once (`WORSE_START`, 5.1-25°): 4 s, and it is fast now.

  *Measured* (WSL2 Ubuntu on a Ryzen 3900X, `[dev,jax,smiles]`, one BLAS thread, other
  suites running). The old test on the old code, alone in its process, reached 11.0 GB and
  was stopped after 49 min without an end. At about 550 whole-pattern
  windows a partition's peak was 3.8 GB on the old code and 1.7 GB on the new. The test's
  first fit on the new code ended in 13 min at 904 reflections, with a peak of 3.2 GB. The
  same fit from a start moved by 1e-14 took another path and stopped growing at 512. The
  loss of a 16 GB machine was not itself reproduced. 11.0 GB beside another worker's
  1.7-2.7 GB comes close to it.
  A monoclinic lab pattern, 2 709 reflections, Cu Kα doublet, Lorentzian width 0.15°,
  5-120°: peak 3268 → 1386 MB and 29.0 → 4.1 s for 30 cycles, the curves equal to
  1.3e-13 σ. At 5-70° (800 reflections, 291 cycles to the stop) 741 → 381 MB.

  *What a long session keeps.* In CI's order at `-n 2`, stopped at
  12 %, the two workers' RSS rose to 1.5 and 1.7 GB by 8 % and then stayed level, with
  peaks of 1.8 and 2.7 GB. Most of it is freed memory glibc has not returned:
  `malloc_trim` after each of six files took 0.5-1.0 GB back to 0.25-0.57 GB, and a
  garbage collection freed nothing. A user's session does not grow: 40 Le Bail fits on
  one `Refinement` read 179 → 184 MB, and 60 fits in the GUI server, each with its result,
  report and curves fetched, 224 → 232 MB. A series grows by about 2 MB a pattern on 11-BM
  data (60 patterns, 301 → 439 MB). `SequentialRefinement.results_` holds 0.8 MB of it, by
  design. What holds the rest was not traced.

  *Settled by Claude* (Rule 5, *Arithmetic accuracy*: a change that only regroups arithmetic is
  verified at fixed parameters). The settled cycle changes its summation order, and the
  bit-pinned fixed count does not. Alternative: fewer nightly workers, which hides a cost
  a user of a broad pattern pays.

  *Not changed.* (1) The alternation has no limit on how far a cell walks over its passes:
  each stage's 15 % fence starts where the last stage ended. `CELL_RUNAWAY` reports it.
  (2) At a fixed count of cycles (`lebail_tol = 0`) the loop's pass 2 starts from pass 1's
  intensities and a second `fit` does not (13.927 % against 13.935 % at one cycle). At the
  default tolerance the two agree.

  *Gates* (Windows, `[dev]`). The 83 test files that reach a Le Bail fit, fast rows: 4553
  passed, 306 skipped, 1 xfailed. The slow rows of the partition, alternation, Pawley,
  window and compiled-kernel files: 42 passed, 9 xfailed. Docs, portability, audit table
  and manual API: 128 passed, 1 skipped. CI's lints pass. The bit-pinned goldens skip off
  darwin/arm64 and wait for a Mac. The full suite was not run here: the nightly on this
  branch runs it.

  *Next*: read the `full` job of run 51907807719. It runs on this entry's parent commit.

- **2026-12-05** — The post-close commits are logged (close-only bundle, PR #2039). On
  2026-12-01 PR #1816's branch merged main a third time (`953924d74`) and re-pinned the alarm
  table on the merged tree (`1f87ae9bd`), and the PR merged the same day (`38f192b97`). The
  11-24 entry's *Third merge of main* paragraph already says what each did and why. This line
  gives them a dated entry. The status stays ✅, and nothing is next.

- **2026-11-24** — The WP closes. Its acceptance is met: the nightly of 2026-11-23 passed all
  six jobs, and the full suite passed on an arm64 Mac. The last task is done too.
  `rietx compare` and the diagnostics pin run each standard under its acceptance suite's
  protocol again, closing stage included. Since 2026-11-19 they had run without it, because
  the package default changed and the protocol test looked at the stage lists only. The
  example projects keep the default, so nothing a first-time user, a guide or the GUI runs
  has changed.

  *Done* (ghostshift runner, PR #1816). Every standard in `viz/compare.py` declares
  `closing_window_tol = CLOSING_WINDOW_TOL`, `nac` too. `test_compare_ui.py` compares each
  standard's whole plan (the `PlanSpec` dump: every plan field and every stage field)
  against its suite's builder. A new test checks that every standard, `nac` included,
  declares the closing stage. `PlanSpec.from_plan` carries every `RefinementPlan` field, so
  the comparison has no blind field left. `examples.build_example` resets that one field to
  the package default (`_first_fit_plan`), and `test_example_projects.py` asserts every
  other plan field equals the standard's. The alarm pin is re-pinned. Zincite's case of
  `test_the_closing_stage_names_the_flat_width_triple_unresolved` is a non-strict xfail,
  and the finding behind it went to WP-1460's Inherited. Inherited pruned: the 11-23 note
  is this close's nightly, and the 11-22 note was consumed by PR #1756 and WP-2241.

  *Settled by Claude* (a blind Opus reviewer saw the rules and the measurements, not the
  picks; it agreed on five calls and differed on one).
  1. The standards declare the closing stage. Grounds: the root CLAUDE.md rule that the
     standards are the suites' protocols, field by field, and `compare.py`'s docstring.
     WP-2222's ruling 2 also keeps the closing stage where one objective is compared, which
     is what `rietx compare` does. Alternative: record that the standards follow the
     default, which would have made the rule false.
  2. The example projects keep the package default for that field. Grounds: WP-2222's
     ruling of 2026-11-19 turned the stage off because of its time, ruling 2 names the
     three guides that opt in, and ruling 3 accepted the GUI preview measured from the
     fluorapatite example's default fit. Alternative: examples take the standard's plan
     whole, as `examples.py` said ("quoted, never restated"). Then every example fit in the
     GUI runs 1.2-1.9× longer, and the guides that fit an example project quote numbers a
     user's default fit would not reproduce. The reviewer called this a lean, close to
     clear. A ruling that an example must reproduce its suite's numbers would flip it.
  3. Zincite's triple case is a non-strict xfail. The reviewer preferred a strict xfail, so
     the case keeps running and an unexpected pass is seen. A strict one would turn the
     nightly red if Linux reads the eigenvalue under the cut, and no Linux run has read
     this protocol, so the mark is not strict. My first pick was dropping the case.
  4. `ROUNDING` stays. One platform agreeing cannot retire a guard against two platforms
     disagreeing. It can go once a Linux nightly under this protocol shows one set.

  *Measured* (macOS arm64, worktree `[dev]` venv, compiled tier on, branch at `d6d9423dd`
  to `f435e5099`). Under the closing stage the alarm pin moved by one finding: brucite's
  `CONSTRAINT_ACTIVE` info (the LM driver held 4 steps on the profile cone in stage `biso`;
  in the closing stage it held none), so that code fires on 2 standards, not 3. No warning
  row moved. Seven 1e-14 nudges to the start W (k = 0, ±1, ±3, 7, 20) gave one finding set
  per standard on fluorite, zincite, brucite and corundum. Without the closing stage
  fluorite gave three sets and zincite two (the 11-21 entry). The width triple's smallest
  eigenvalue against `resolved_correlation`'s cut, at the closing stage: zincite 105×,
  fluorite 0.14×, corundum 0.37×, brucite 0.0012×. Zincite's declared stages read
  0.07-0.14×. All 8 standards fit in 35 s for the re-pin. The five test files built on the
  standards: 130 passed, 26.6 s on 4 workers. Fast selection on the tree with main merged
  in (`e67101f17`): 15217 passed, 450 skipped, 32 xfailed, in 9:19 after a 51-min wait for the suite lock. Full suite on the same tree: 16176 passed, 461 skipped, 53 xfailed, in 35:17. Each run's one failure was `test_the_wp_index_is_the_generators_output`, the index left stale by this close's header edit and regenerated after. The branch adds one fast test, which took 0.89 s (local junit), and one slow xfail case, zincite's, which was a pass before. Main then moved by 11 code
  files (profiles, texture, magCIF), so it was merged again (`ae501e922`). On that tree the
  six files built on the standards or on the WP index gave 187 passed and 1 xfailed; the
  full suite was not re-run. CI's lint steps:
  ruff and the tutorial format clean, Vale 0 errors, skill caps, audit delta, code
  references and rulebook limits all quiet. `tests.reader_output`: exit 0. Probes in
  `~/.cache/ghostshift/rietx/wp-2036/` (`probe_planfields.py`, `probe_nudge.py`,
  `read_nudge_1123.py`, `probe_triple.py`, `probe_constraint.py`), outside the tree.

  *Third merge of main* (steward runner, 2026-12-01, PR #1816). The branch was 759 commits
  behind and conflicting, so main was merged in (`953924d74`). 1.13.0 is cut, so this
  close's narrative moved from `v1.13.md` to `v1.14.md`. WP-1460 had folded its Inherited
  items into its Context, so its file regained an Inherited heading for the zincite item,
  beside the #1704 one. `suite_alarms.py` keeps both comments: WP-2314's zincite member of
  `ROUNDING` and this WP's closing-stage note. The alarm pin moved by one row. Brucite's
  `FLOOR_HIT` on `gauss_size` no longer fires, so the mean warning rows per result fell
  from 9.5 to 9.375 under calibration and from 9.375 to 9.25 under microstructure. It is
  absent at all seven 1e-14 nudges to the start W, and each of fluorite, zincite, brucite
  and corundum again gave one finding set at all seven. So main's changes moved it, not
  rounding, and the table was re-pinned (macOS arm64, worktree `[dev]` venv).

  *Review* (`/code-review high --fix`, 5 findings, 4 fixed in `f435e5099`). The xfail
  expects only an `AssertionError`. The test's docstring quotes the range measured under
  the closing stage. `_first_fit_plan` reads the default from a live `RefinementPlan`. A
  docstring line reflowed. The fifth asked for this entry. Generality judge not run: the
  branch touches no `_audit.py` row and adds no heuristic. No rulebook was edited.

  Next: none in this WP. If a Linux nightly under the closing-stage protocol reads one
  finding set on fluorite and zincite, `tests/suite_alarms.py`'s `ROUNDING` can go. If it
  reads zincite's triple as unresolved, the xfail shows XPASS, and WP-1460 should read that
  first.

- **2026-11-21** — The nightly `full` job was red on 11-20 and 11-21 on one row, and that row
  was rounding's, not anyone's change. A 1e-14 nudge to the start turns two of fluorite's
  findings on or off, and one of zincite's. Linux's 11-21 reading is exactly one of the
  nudged sets. The alarm pin now leaves out those findings and pins everything else, so it
  should hold on both platforms. The job's longest row, the Le Bail wander test, had grown to
  5586-8230 s since the closing stage went off by default. It now declares the closing stage
  and ran in 358 s on a loaded Mac. Nothing in the package changed.

  *Done* (ghostshift runner, PR #1756). Two items, ticked above. (1) `tests/suite_alarms.py`
  gains `FLAT_TRIPLE` (moved from the test file), `ROUNDING` and `decided_by_rounding`.
  `firing_table` drops a listed code on a listed standard only where every path it names is a
  triple member, before counting. The pin is re-written, and a fast test holds which findings
  leave (`test_only_the_findings_rounding_decides_leave_the_table`). (2)
  `test_the_state_the_loop_keeps_is_the_state_a_hand_loop_would_continue_from` declares
  `closing_window_tol = 1e-3` in both halves, and its docstring says why. The hand half needs
  it too: without it, the next fit would not continue to the loop's pass 2. Inherited pruned:
  the 11-21 note (issue #1733) is consumed by item 2, the 11-06 note was already task 1's
  record, and the 11-05 wavelength pin was re-pinned by PR #1429 on 2026-11-05.

  *Settled by Claude* under three grounds, as the shift lead relayed: WP-2225's option 3 (the
  split stays, report only), the maintainer's memory rule that a spread under perturbation
  is carried by the bar or removed from the minimum, and this WP's goal of quoting only what
  the platforms share. The pin may accept either outcome, narrowed to what the probe shows.
  The lead's brief said fluorite only. Zincite is added because the probe shows the same
  mechanism there, and Linux's 11-21 diff needs it (below). The alternative was a pin listing
  each standard's alternative code sets. It was not taken: it pins which sets were seen,
  and a new nudge set would need another re-pin. Second call: the wander row declares the
  closing stage rather than taking a lighter start. The issue-triage fold handed this WP that
  call and named the declaration. The row pins no number, and its assertions held in both
  arms.

  *Measured* (macOS arm64, worktree `[dev]` venv, compiled tier on, main at `05409a7b9`).
  1e-14 nudges to the start W, k = 0, ±1, ±3, 7, 20, findings compared with their paths.
  Fluorite gave three sets: `COVARIANCE_DIRECTION_DISCARDED` on the triple at k = 0,
  `FLOOR_HIT` on `gauss_size` or `gauss_strain` at five starts, and neither at k = 20.
  Zincite added a `FLOOR_HIT` row on `gauss_strain` at k = −1, ±3 and 7. Its code set did not
  change, but its warning rows went 14 → 15. Corundum and brucite gave identical findings at
  all seven starts. Linux's 11-21 diff decomposes exactly into these two. Fluorite read
  "neither", which costs one warning under every purpose. Zincite read the extra row, a
  warning under microstructure and calibration only. That is why Linux's list moved five
  purposes by −0.125 and left those two alone. After the filter, Linux's reading and this
  Mac's give the new pin. Slow pin row: 1 passed, 21 s. The wander row: 1 passed, 358 s.
  A timing probe: the loop 196 s keeping pass 1 of 2 (103.09 %, 434.03 %), the hand fit
  144 s at 434.03 %. All three ran under a load average of 26-29 from other runners. The
  same row took 1604 s alone at `8112e3b09` before this change (issue #1733's fold). Probes
  in `~/.cache/ghostshift/rietx/wp-2036/` (`probe_nudge.py`, `read_nudge.py`,
  `probe_wander.py`), outside the tree. `tests.reader_output`: exit 0, unchanged.
  Fast selection on the tree with main merged in (`e792720ab`): 15058 passed, 442 skipped, 32 xfailed, 0 failed, in 11:19 beside another session's pytest. The branch adds one fast test and no skip; the added test took 0.01 s (local junit).

  *Review* (`/code-review high --fix 7eb3dd838..HEAD`, 7 findings, 5 fixed in `570aee6af`).
  The printed summary of `python -m tests.suite_alarms` now drops what the pin drops
  (`shared`). The wander docstring no longer names a pass 4. The mark's comment credits the
  worse-pass rule, not the closing stage, for the stop. Both halves use `CLOSING_WINDOW_TOL`.
  The alias sits by the imports. Declined: moving the exclusion into the guard, as WP-2050
  did for correlations, since that changes package output and WP-2225 ruled report-only.
  Also declined: a Linux reading of the wander row before merge. The row's `kept < ran` was
  as unmeasured on Linux before this change, and the next nightly reads it.

  *Not done.* The full suite was not run: the branch changes tests only (`tests/CLAUDE.md`
  § Running, rung 3). The acceptance needs a green nightly after this merges. It also needs
  a full suite on an arm64 Mac. PR #1425 recorded one Mac-only row there, which stays with
  issue #1424.

  Next: read the first nightly after the merge. If it is green, write the closing entry against
  that day's nightlies and the Mac full suite, as #1425's closing comment asks. The one open task
  above, the standards' closing stage, still waits on the maintainer and can close separately.
  If a standard's findings move by rounding again, extend `ROUNDING` only after the same
  nudge sweep shows it.

- **2026-11-20** — The suite alarm pin went red on main the moment #1707 merged. #1707 is
  the QPA plan's stage reorder, which the maintainer ruled for on 2026-11-19. Its own
  session missed the pin because the row is in the slow tier. Each moved code is the
  reordered plan's honest reading of its fit, so the table is re-pinned. One row is
  not stable: fluorite's two extra codes now depend on rounding, so Linux may read it the
  other way and the nightly could stay red on that row alone. That and zincite's newly
  negative instrument width went to WP-2225, which owns the width hold behind both.

  *Done* (ghostshift main-health runner, PR #1723). Bisected the nine first-parent merges
  since the last green nightly (6bcd9a161) with the one slow row on a source snapshot of
  each. Every merge up to 8aaaf54c3 passes (#1708 among them, so the closing stage's new
  default moved nothing in this table). dccc45bdb (#1707) fails with exactly main's
  16-line diff. `tests/data/suite_alarms.json` re-pinned with `python -m tests.suite_alarms
  --write`. Per standard, read against 8aaaf54c3: zincite's U goes +0.0021 → −0.00097, the
  Gaussian instrument variance is negative on 658 of 7251 points, and
  `RESOLUTION_NOT_POSITIVE` (warning) plus `CONSTRAINT_ACTIVE` (info, 12 cone steps) appear.
  Brucite's U goes +0.00057 → −0.0074 and `CONSTRAINT_ACTIVE` (info, 4 steps) appears.
  Fluorite's `gauss_size` and `gauss_strain` leave their floor, so `FLOOR_HIT` gives way to
  `COVARIANCE_DIRECTION_DISCARDED` on the same flat combination with W.

  *Measured* (macOS arm64, worktree `[dev]` venv, compiled tier on). The pin row ran in
  27-38 s per snapshot. `tests/test_suite_alarms.py` on the branch: 8 passed. Fluorite
  under 1e-14 nudges to the start W at k = 0, ±1, ±3, 7, 20: three code sets
  (`COVARIANCE_DIRECTION_DISCARDED` at k = 0 only, `FLOOR_HIT` at five, neither at 20),
  with Rwp equal to 7 digits. Before #1707 the same seven starts gave one set. Zincite and
  brucite give one set after it. `tests.reader_output`: unchanged against the merge-base.
  Probes in `~/.cache/ghostshift/rietx/main-suite-alarms/` (`probe_codes.py`,
  `probe_nudge.py`, `probe_fluorite.py`), outside the tree.

  *Found, not fixed.* Since #1708 every comparison standard's plan runs without the
  closing stage, while the seven acceptance suites it mirrors declare it at 1e-3.
  `test_compare_ui.py` compares stage lists, never the plan's own fields, so nothing went
  red. It is an unticked task above because the fix moves the example projects.

  Next: the maintainer decides whether to merge the re-pin before Linux has read fluorite.
  Then read the first nightly after the merge. If its only red row is fluorite's, the row
  waits on WP-2225's design rather than on another re-pin.

- **2026-11-02** — The Linux full suite was red or cancelled every night from
  10-24 to 11-01, and none of what was left is a defect this WP owns. One red
  row was already fixed on `main` by WP-2048 a few hours after the last
  nightly. Two were tests asking a question rounding answers: a LaB6 fit
  reports its two axial ratios either way round, and a magnetic trial crawls
  for a number of steps that rounding picks. Both tests now ask what the data
  decides, and both failures were reproduced on a Mac by 1e-14 start nudges
  before and checked after. The two cancelled nights were the job's own
  150-minute limit cutting off a suite that was 90 % done, so the limit is now
  300. The crawl itself is a real package weakness, and it went to WP-1334.

  *Done* (ghostshift main-health runner, PR #1309). The triage of the 11-01
  nightly (run 41305369905, `f4db7763`) and the four tasks added above. The
  start rows order the axial pair (`_axial_pair_ordered`) and the lab6
  intermediate-tolerance xfail is gone. The 150 K solve test drops its
  `fit_status == "converged"` assertion on class 3, keeps the pair bands and
  the stopped-trial caveat. `nightly.yml`'s `full` limit 150 → 300. Inherited
  pruned: WP-2048's note is consumed, its PR #1292 merged 11-01 16:12. Folded
  into this WP rather than filed, since its goal is exactly a green nightly.
  Forward references: WP-2012 (the ordered comparison, the Biso row's strict
  mark), WP-1334 (the continuation guard binding on a crawl). Probes committed
  to `docs/wp/2036-batch/`.

  *Measured* (macOS arm64, worktree venv `[dev]`, load 37-77 from other
  runners, so no timing is quotable).
  - Red rows per night, read off the job logs: Le Bail NaN on 10-24, 26, 28,
    29, 11-01; lab6 axial floor at 8.820 on 10-24, 26, 28, 29, 11-01 (passed
    10-25, 27); `test_suite_alarms` on 10-26 to 10-29 (WP-2050's); the 150 K
    solve row on 11-01 only. 10-28 also had eight unrelated rows that did not
    recur.
  - Full-job wall time, last 30 nightlies: 84-131 min for every completed job
    since 10-16; cancelled at 150 on 10-23, 10-24 (×3; the hostile-series
    hang, WP-2045), 10-30 and 10-31. One test ran 490 s on 11-01 and 933 s on
    10-29 (`test_the_fm3m_set_splits_s8_and_s9...`), so runner speed alone
    spans 1.9×.
  - LaB6, 7 nudges per arm, 49 pairs: axial-floor row 24 crossed unordered
    (max 8.822 esd), ordered max 0.0068; intermediate-tolerance row 23 crossed
    (max 8.824), ordered 0.0000. The two labellings sit at one Rwp to seven
    digits (0.0874289). The Biso row ordered: 1.156 esd on `u`, still failing.
  - 150 K class 3, continuations at nudges k = 0, 1, −1, 3, −3, 7: 5, 4, 4, 10,
    3, and at k = 7 out at 10 on `max_iter` (the Linux failure, reproduced).
    Forward-difference moment columns at k = 0: 6. Per continuation the cost
    falls 2176.37, 2177.53, 2177.527, 2177.522, 2177.521 (each refit
    recompiles and starts about 1.2 higher than the last ended). With the cap
    at 2: pair 0.5187 ± 0.2473 μB (k = 0) and 0.5191 ± 0.2458 (k = 3), against
    0.518 ± 0.250 converged, and the test passes (1 passed, 116 s).

  *Not generalised.* `test_magnetic_solve_acceptance`'s LaMnO₃ row also
  asserts every trial converged. It passed every Linux nightly read here and
  no crawl was measured on it, so it was left. `test_window_domain`'s lab6
  rows compare two polishes from one answer, so they cannot cross labellings.

  *Review.* `/code-review high --fix` found no correctness bug and fixed
  three stale texts (`4f22e8a83`): the Biso row's xfail reason, the 150 K
  docstring's opening "both converged", the probe's printed label. Declined:
  sharing one ordering helper with `test_seed_invariance._answer` (they take
  different inputs, and that file is outside this diff); ordering the pair
  inside the package (WP-2012's scope); the macOS job's 90-min limit on a
  hand-dispatched `full_macos` run (no macOS full-suite time was measured).

  *Gotchas.* The Biso row's strict xfail may XPASS once WP-2012 holds H/L.

  *Resumed* (a second runner, same day, after the first filled its
  context). WP-2050's #1306 merged at 00:34, and `origin/main` (`ca06c8c86`)
  merged in cleanly. The Le Bail row's fix (#1292) was already in this
  branch's base, nudged case included, so nothing about it is new here.
  Ordering the axial pair agrees with the 2026-11-01 WP-2012 ruling to free
  S/L alone with H/L held: with H/L held the pair cannot swap, and the ordered
  difference is never larger than the unordered one. Merged tree, macOS
  arm64, worktree venv `[dev]`: fast selection 13 278 passed, 310 skipped, 32 xfailed, 0 failed (main moved, so no delta is claimed); the three red
  rows' files plus the lab6 start rows 52 passed, 2 xfailed;
  `python -m tests.reader_output` exit 0, unchanged.

  *Approved* (Yue, 2026-11-02): option A, merge PR #1309 as is. The approval
  covers both test changes and the 300-minute limit. A ghostshift steward
  runner then merged `origin/main` (`1a648d3a9`) in without a conflict
  needing a hand. WP-2012's build task, added on `main` by #1317, still asked
  for "the two start-invariance xfails" to be made strict or dropped. Only the
  Biso row's strict mark is left, so the task now names that row. Four rows
  in `src/rietx/_audit.py` still describe the lab6 intermediate-tolerance row
  as a non-strict xfail in their evidence (`StageResult.ftol` at line 1408,
  and lines 3467, 3897 and 3957). Since this PR the row carries no mark and
  passes. They were left as they are, because an evidence edit goes through
  the `generality-review` judge. The next change to those rows should correct
  the sentence.

  Next: merge #1309; the first nightly after it is this WP's acceptance. If
  the 150 K row or the axial rows go red again, the probes in
  `docs/wp/2036-batch/` reproduce the split on a Mac.

- **2026-10-25** — The Linux full suite finishes again: the first nightly after
  #1161 ran it in about two hours, and none of the hostile series' old hang is
  left in its slowest tests. It is still red on four slow rows, each a fit with
  two nearby stopping points that rounding picks between. Two of the four were
  the tests' own fault and are fixed here. The other two, and the Le Bail raise
  the WP was asked to reproduce, are defects in the package. Each is now its own
  WP, so this one closes only when those land and a nightly comes back green.
  The Windows job's limit was raising false alarms on slow runners and is raised.

  *Done.* Windows `timeout-minutes` 45 → 120. The extra-peaks test asserts the
  ignored arm's inflated esd instead of an ordering 0.3 ppm wide (the
  maintainer's ruling, after a survey of McCusker 1999 §10 and §12.6 and
  GSAS-II's background peaks, saved to `docs/practice.md`). The 150 K null is
  fitted with no closing stage, like its reference. lab6's
  intermediate-tolerance xfail is not strict. Filed: WP-2048 (a non-finite
  residual raises out of `fit`), WP-2049 (a frame with no seen phase refines
  the instrument's peak terms against noise), WP-2050 (`HIGH_CORRELATION`
  against a flat triple). `moment` no longer reproduces anywhere. Inherited
  folded into Context; forward references to WP-2045 and WP-2012.

  *Measured.*
  - Windows fast job, last 30 nightlies: 11-28 min through 2026-10-15, then
    17-45 min, with two runs on 2026-10-24 two hours apart at 24.9 and 45.1. The 2026-10-22 run was
    2.2× the 2026-10-21 one at every 5 % mark of its progress, so runner speed,
    not one test. 120 is 2.7× the slowest complete pass. On 2026-10-25 it took
    34.6 min.
  - Nightly run 40184228951 (`deff4c301`, Linux 3.13, `[dev,jax]`): five jobs
    green; `full` 4 failed / 12 157 passed / 218 skipped / 41 xfailed in
    2:05:47. On 2026-10-22: 11 443 / 140 / 3 in 1:36:13. The 30 minutes are
    spread across 830 more tests; the Le Bail fit (86 → 331 s) and two guide
    scripts moved most. `full`'s margin under its 150 min is 1.19×.
  - The four rows, reproduced on an arm64 Mac (`[dev]`) by 1e-14 nudges, numbers
    in the task notes and in WP-2049 and WP-2050. The null fix: 1.1e-5 relative
    at 12 nudged starts, against 1.2e-3 at some starts before.
  - Le Bail: 4 of 6 nudged starts raise (WP-2048); `moment` round 1 moves
    0.0859-0.0873 μB at 10 starts against its `< 0.10`.
  - Extra peaks, `deff4c301`: declare −0.131 ppm, ignore −0.422 ppm, exclude
    +0.329 ppm; esds 5.15 (clean), 5.05, 50.80, 4.88 ppm.
  - Fast selection on main `4cfd45984` merged (`[dev]`, macOS arm64):
    11 758 passed, 272 skipped, 28 xfailed in 6:58, nothing else running.
    This WP added no test, so the total is main's; main moved under the branch
    (#1006, #1073, #1111), so no delta against an earlier count is claimed. The
    full selection was not run: every change here is to a test, CI or a doc.
  - One lane (`linux-rows`, estimated 30 requests, ran 61): lane $3.51, saved
    $3.29 against keeping it, +10 % of the session. Session trial row:
    `| 2026-10-24 | de49de8e | 1 | 2 | 0K | 2 | 6K | 0.80 | 1 / 0 | +3.29 | +10% |`
    (the session started on 10-24 with WP-2045; its two kept items are that
    WP's). Selective policy over the replay: −23 %.

  *Review.* `/code-review high` found nine issues. Fixed: the extra-peaks
  module docstring still saying ignoring does not recover, a missing-esd guard,
  a probe's usage text, the null row's history sentence, a stale task note.
  Declined, each with its reason: the two unmarked lab6 siblings (not
  re-measured; to WP-2012's Inherited); the 4 K moment comparison's protocol
  mismatch (bar 35 %, a mismatch of 0.1 %); the `full` limit at 1.19× (the
  WP's non-goal: no raise without a durations table that says why, and this
  one does not); the trial row's date (the tool's, the session's start).

  *Generality.* Not dispatched: `_audit.py` untouched, and the only new numbers
  are test bars and a CI limit, none a package heuristic.

  *Gotchas.* A strict xfail on a row that rounding decides fails on the
  platform that rounds the other way, so it must be not strict. The alarm pin
  cannot hold on both platforms until WP-2050 lands; do not re-pin it from
  either.

  Next: WP-2049 first, since a blank frame's zero shift reported at 4.8σ is a
  wrong number a user can quote; then WP-2050, after which the alarm pin is
  re-written once; then WP-2048. After all three, the next green nightly
  closes this WP. If `full` times out first, read its durations table before
  touching the limit.

  *CI on #1165 (same day).* `tests/test_examples.py::…[moment]` failed on the
  py3.14 shard 2, and on main at `4cfd45984` and seven branches, 10 of 19 runs
  since #1161 merged, 0 of 8 before, on numpy 2.5.4 / scipy 1.18.1 throughout.
  The guide's round 1 now starts with m_y = −1.0191e-6 μB (−0.074 before), and
  from that exact start its one stage crawls 800 evaluations to `STAGE_MAX_ITER`
  at cost 1990.3. From −1.0e-6, 0, ±1e-6, −1e-4 or −1e-3 it converges in 21-45
  to 1983.6 (arm64 Mac, `[dev]`). Every route ends at Rwp 0.104747 and |m|
  2.12546 μB after the closing stage, so round 2's step is where round 1
  stopped: under 1e-5 μB here at 28 nudged starts, under Accelerate and
  OpenBLAS SciPy alike, and 0.002 or more on some Linux runners. The page now
  says round 2 moves less than its esd. Main merged in, `process.md` and
  `practice.md` kept from both sides.

- **2026-10-24** — re-rated P1 → P2 by the maintainer's session after the 1.10.0 cut,
  with no code changed. The P1 reason was the `qpa` esd split, and WP-2044 fixed it
  before the tag. #1146 fixed the two Windows failures, so three tasks are ticked with
  pointers. WP-2045 is now a hard dependency, because the `full` job cannot finish
  until it lands. The same session later ruled 2045's design: the stage before the
  closing stage converges at the solver's tolerance. Two tasks were added from the
  Inherited entries: the Windows job's 45-minute limit, which threatens the next
  release gate, and the Le Bail NaN raise. Next: the Windows limit before the next
  cut. The `full` leg re-run waits on 2045.
- **2026-10-23** — created by the maintainer's `/pr-review` session, which found these
  failures while gating #1122. No open WP owns them as a set. WP-2002 is in flight and
  caused items 1, 3 and 4, but its file is waiting on rulings, and item 2 comes from
  WP-1994, which is closed. WP-2012 owns two of the degeneracies and none of the
  failing rows. Next: task 1, since items 3 and 4 cannot be read on Linux until the full
  job finishes.
