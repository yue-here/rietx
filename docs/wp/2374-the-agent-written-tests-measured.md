# WP-2374 — The agent-written tests, measured: can each fail, and whose number does it hold

Milestone: unscheduled · Status: ✅ 2026-12-17 — measured on 30 pull requests and ruled (no guard, no stage 2); the gaps it found are filed in the 14 open work packages that own the code
Track: The repo's own process
Depends on: —

## Goal

The maintainer knows, from numbers, whether rietx's agent-written tests can be trusted as
evidence: whether a test fails when its code is wrong, and whether its expected value came
from somewhere other than the code. Each number is tied in advance to the guard it would
adopt or reject, so the WP ends in a decision about guards and builds none.

## Context

**Where it came from.** The maintainer raised it in a session on 2026-12-16: rietx is written
wholly by agents and has 20 212 tests, so can pathological tests be detected, and are guards
needed? Two pathologies have names here. **Gaming**: an agent edits, deletes or loosens a
test, or special-cases source, to get a pass. **Enshrining**: an agent writes a test whose
expected value is what the code returned, so the test records the code and cannot show it
wrong. The literature and its numbers are `docs/practice.md` § Tests an agent writes for its
own code, with the pilot measurements at its foot.

**Why the first plan was dropped.** A plan of whole-suite fault injection, a replay of fix
commits and a judged audit of pinned numbers was reviewed by the lead and, blind, by an Opus
agent on 2026-12-16. What the review found shapes everything below:

- A fault-injection score cannot see enshrining. A test pinned to the code's own output
  catches an injected fault as well as a correct test does.
- Fix commits are the wrong population. A fix test is written knowing the bug. Enshrining
  happens where a test lands with new feature code.
- 1 000 faults over 265 000 lines says nothing about one test. It gives a rate per module.
- A surviving fault needs a judgement: 2 of the pilot's 12 left the result unchanged.
- Selecting tests by the module's name in the test file misses tests, and stopping at the
  first failure hides which other tests would have caught the fault.
- A pinned-number count from assert lines misses module-level constants, small integers and
  stored output files.
- A commit message is the author's own account. A test edit is checked against an outside
  anchor: a maintainer's ruling, a cited source, or the WP's acceptance text.

**Stage 1: the design.** The population is the 30 most recent merged pull requests that add
at least 30 lines under `src/rietx` and at least one new test function
(`2374-measure/select_prs.py`). A line counts when it is neither blank nor a comment, so a
docstring line counts. Only merge commits on main's first-parent line are seen, so a
squash-merged pull request is not. Every one is measured on a single evaluation tree,
`4e4e190eb`, through the lines `git blame` still gives to that pull request's commits. So one
coverage map serves all 30.

| Measurement | Read-out |
|---|---|
| Classify each new test by where its expected value comes from: `outside` (a paper, a certificate, another program, a measured file), `identity` (an exact identity, an analytic derivative against a difference, a round trip, a symmetry), `own_output` (pinned or stored from the code), `contract` (behaviour the specification states: a raise, a name, a refusal; no number the physics fixes), `wiring` (the expected value is recomputed by the same rietx function the feature calls, so two places agree and a wrong function passes; added 2026-12-16 from the first pull request) | The share of new tests in each class |
| Inject faults into the owned lines only. Tests come from the coverage map, every failure is recorded, and the compiled kernels are off (`RIETX_COMPILED=0`) so the Python line runs | The share of real faults caught; of those, the share caught only by `own_output` tests |
| Small faults: a numeric expression or constant scaled by 1.01 | The smallest relative error the tests notice |
| A fresh agent derives each new number the physics fixes from the written specification and its cited source, without the implementation | Disagreements, counted, with the interval the count allows |
| Each edit to an existing test in the pull request is checked against an outside anchor | Unanchored weakenings, counted |

A fault that leaves every result unchanged (an equivalent fault) is no evidence either way.
Each survivor is ruled equivalent or real by reading the code, and the ruling is recorded.

**Read-outs fixed before the run.** Each maps to one candidate guard. The two 10 % figures
are the lead's proposal with no outside source. The maintainer has not set them
(2026-12-16), and they are his to set before the results are read.

| Result | Guard it would adopt |
|---|---|
| More than 10 % of real faults on owned lines go uncaught | Fault injection on the diff at handover |
| More than 10 % of caught faults are caught only by `own_output` tests | A required reference-source field on each new pinned number |
| A blind derivation disagrees and the test is the one in error | Tests written from the specification by an agent that has not seen the code |
| An unanchored weakening of an existing test | Read-only tests during implementation, or a check on the diff |

**Rules for running it.**

- A fault is never written into a worktree. Faults go into a scratch copy made by
  `git archive`, run with `PYTHONPATH` on the copy's `src`, and `rietx.__file__` is checked.
- A scratch copy is no git clone, so tests that need one fail there. They are found by a
  baseline run and left out.
- A fault counts as caught only by a test that passes on the unmodified copy under the same
  load. A timing-sensitive test that fails under load would otherwise count as a catch.
- The machine is shared (`tests/CLAUDE.md` § Running). Check `ps` before a long run and
  quote whether another session was running.
- The measurement changes no source and no test.

**What stage 1 cannot see.** Thirty pull requests is a small sample of recent work, and the
older tests were written by older models. The judges of the first, fourth and fifth rows are
Claude models, which share the authors' blind spots (Ron, Baudry & Monperrus 2026 in the
survey). No published norm exists for the absolute score, so the reading rests on contrasts
within rietx. The Rust crate in `kernels/` is not reached by a Python fault.

## Non-goals

- Building a guard. The WP ends at the decision.
- The GUI's JavaScript tests, the Rust kernels and the four agent-evaluation protocols.
- Tuning of defaults to the development datasets, which Rule 2's sealed families cover.
- Stage 2 until stage 1 reports: a sample of the whole suite, the 112 closed bug reports, the
  filtered history, and the maintainer's session transcripts. The transcripts need his
  explicit yes (asked 2026-12-16, not answered).

## Tasks

- [x] Survey the literature into `docs/practice.md`, with the pilot measurements
- [x] Critical review of the first plan; the revised stage 1 above
- [x] The cost check: the whole of stage 1 on one pull request, with the measured machine time and agent tokens reported (approved 2026-12-16; #2286, handover log)
- [x] The maintainer approves the other 29 against the measured cost (2026-12-16, at 40 faults a pull request; the two thresholds are parked by his word the same day)
- [x] Stage 1 on the other 29 (2026-12-17; 698 faults, counts in the handover log)
- [x] The results against the read-outs, and the guard decision brought to the maintainer (ruled 2026-12-17: no guard)
- [x] Stage 2, if stage 1 points to it (not run; ruled 2026-12-17: "no transcripts")
- [x] The gaps stage 1 found, filed into the open work packages that own the code (2026-12-17, fourth session: 14 owners, no new work package)
- [x] Skill: none. Nothing here changes how an agent drives rietx

## Acceptance

Every read-out in the table above has a number, its sample size and its interval, in this
file's handover log, and the maintainer has ruled on each candidate guard. The scripts in
`2374-measure/` reproduce the numbers from the evaluation commit:

```sh
python3 docs/wp/2374-measure/select_prs.py 4e4e190eb 30 /tmp/prs.json
```

## References

`docs/practice.md` § Tests an agent writes for its own code holds every source. The three the
design rests on: Charoosaei, Richter & Papadakis (2026) arXiv:2610.11835 for the four classes
of a test run on faulty and correct code; Huang, Zhang, Du, Harman & Cui (2024)
arXiv:2409.09464 for a test written without the code; Ron, Baudry & Monperrus (2026)
arXiv:2606.20158 for shared failures between independent agents.

## Handover log

- **2026-12-17** — fourth session, the gaps filed, and the WP closes. Every test gap the
  measurement found is now written where the next session working on that code will read
  it: in the mailbox (`### Inherited`) of the open work package that owns the code. 14 work
  packages took a note and no new one was needed. Each gap was checked against today's tree
  first, and none has been covered since. No source and no test changed here. Writing each
  missing test is its owner's work.

  **Checked against the tree first.** Main at `28b7054f2` is `4e4e190eb` plus 293 commits.
  - *The lines.* All 70 faulted lines (the 64 distinct real faults, the second member of
    the three pairs, and the 3 uncertain) are in the tree with the same text. 7 moved, by 1
    to 21 lines, in `model/forward.py` and `model/profiles/tail.py`.
  - *The tests.* 24 test files changed or were added since. 7 drive a browser, and 6 test
    the docs, the hooks, the packaging and the built GUI (their changed lines call no
    package code). The other 11 are fast: `test_analytics`,
    `test_calibration_writer_refusals`, `test_compare_ui`, `test_exponential_tail`, `test_gui_named_plans`, `test_gui_series_store`,
    `test_gui_series_trace`, `test_gui_server`, `test_gui_slider_ranges`,
    `test_lab_instrument` and `test_readers`. They ran once under `coverage`, kernels off,
    on a scratch copy made by `git archive`: 892 tests, and 24 of the 70 lines are executed
    by them. Each of the 24 was planted again and the 11 files run against it, 892 tests a
    fault: **24 of 24 survived**. One test fails on the unfaulted copy and was set aside
    (`test_the_pages_files_reach_a_fresh_clone` asks git about a tree that is not a
    repository).
  - *The other 46* are executed by none of the 11 files. Their source files are unchanged
    since `4e4e190eb`, bar lines elsewhere in `forward.py` and `refine.py`, and so are the
    tests that covered them, so the first run's result stands for each.
  - *The tail.* `refine.py`'s width census has read `tailed_fwhm` since PR #2287, so an
    unchanged test that draws a tail now reaches it. The five `tail.py` faults were also run
    against `test_cross_backend.py` and `test_peak_equations.py`, 254 passed and 259
    skipped a fault: 5 of 5 survived.
  - *Not checked:* the slow tests, the browser tests, the jax and torch rows (this `[dev]`
    venv, arm64 macOS, has neither), and open pull requests.

  **Where each gap went.** One dated entry in each owner's `### Inherited`, with one line
  for each function and one for its message text.

  | Gap (faults) | Owner | Why this owner |
  |---|---|---|
  | `_pv_cdf` and three more in `report/fit_range.py` (1480-01 to -18, 14 faults), text 1480-16 | WP-2075 | PR #1480 is its own |
  | QPA `conditional_on` on replay and in a joint fit (1477-05, -06), text 1477-01, -02, -04, -07 | WP-2073 | PR #1477 is its own |
  | `partial_occupancy_sites` (1598-01) | WP-2073 | WP-1340 is closed; this is the open QPA work package |
  | The `.gpx` reader and `excluded_runs` (1482-03 to -07), text 1482-01 | WP-2325 (⬜) | WP-1943 is closed; this one extends the reader |
  | The HDF5 reader's `_span` (1607-04, -05), text 1607-02, -03 | WP-1316 | PR #1607 is its own |
  | `background()` after a cancelled refit (1640-02) | WP-1947 | PR #1640 is its own |
  | `rietx watch`'s pointer line, text 1644-01, -02 | WP-2354 | WP-1950 is closed; this is the open one in the recorder and viewer |
  | magCIF `read_parent` (2102-01), `lattice_two_theta` (1806-05), text 1806-02 | WP-1918 | PR #2102 is its own, and PR #1806 landed under it |
  | Distortion modes: `_nearest_other`, `fitted_reading`, `_record_cell`, `distortion_totals` (1998-02, -05, 2011-04 to -06, 2058-01), text 2011-01, -03, -07 | WP-1419 | the three PRs name no work package; it owns the code |
  | Box windows (2025-03, -04, -06), a shift equation's column (2278-03), `_illinois` and `tailed_fwhm` (2286-01, -05, -11, -12, -16) | WP-2324 | PR #2025 is its own; WP-2351 is closed and its other tail note is already here |
  | The stationary-angle finding, text 2188-01, -02 | WP-1327 | PR #2188 names none; it owns the magnetic report |
  | Pawley `overlap_groups` (2200-02), text 2200-01 | WP-2062 | PR #2200 is its own |
  | `structure_factors_squared_columns` on empty sites (2202-01, -02) | WP-1945 | PR #2202 is its own |
  | Origin hold: `_origin_held_now`, `lebail_settled`, `unhold` (2218-02, -03, 2251-03), text 2251-01, -02 | WP-2029 | both PRs are its own |
  | `_niggli_violation`: 3 uncertain faults and the test's lost check (2244-01 to -03) | WP-1921 (⬜) | no open owner of `indexing/reduce.py`; its task 1b calls it |

  That is 46 value-or-behaviour faults in 11 work packages and 18 message-text faults as
  one line in each of 10. The 3 uncertain Niggli faults are outside the 64 and were filed
  because the test that would settle them lost its independent check.

  **Settled by Claude under `wp/TEMPLATE.md`'s fold-first rule**, each a call a reviewer
  could make the other way:
  - *The `rietx watch` text goes to WP-2354, with no new work package.* The alternative was
    a new one for two assertions on one printed line. WP-2354 works in `runs.py` and the
    viewer, and its note says why it holds this.
  - *The Niggli note goes to WP-1921*, a ⬜ work package about a structure database. It is
    the only open one whose tasks call `indexing/reduce.py`. WP-1452 (spglib to moyo)
    touches the same file and was the alternative.
  - *The tail and the shift-equation gaps go to WP-2324*, whose subject is the box. It
    already holds WP-2351's other tail note.
  - *`lebail_settled` goes to WP-2029* because PR #2218 wrote the line. The flag is closed
    WP-1542's, and no open work package owns the Le Bail refit.
  - *The `.gpx` gaps go to a ⬜ work package* (WP-2325), which gains its first
    `### Inherited`. So do 🔄 WP-1947 and WP-2354.
  - *No owner's `Priority:` moved.* A missing test with no defect recorded is not evidence
    for the rubric's rows.

  **Four of the notes sit in a contributor's areas**: WP-1918 and WP-1327 (magnetic),
  WP-1419 (distortion modes) and WP-1921 (cell reduction, PR #2244). The tests are his to
  write or to decline.

  **Not filed, and why.** The 19 faults on lines only jax or torch run have no verdict, so
  there is no gap to name. Two softer cases in the entry below are test weaknesses the
  fault run did not produce, and stay there: #1640's pinned reflection counts 12 and 19,
  and #1806's `test_the_report_names_the_approximation_per_ion`.

  **Review.** `/code-review` skipped: this session's commits touch only markdown under
  `docs/`. The branch is cut from PR #2291's, whose scripts were reviewed in the entry
  below. `closed_wp_writes.py` reports no line added to a closed work package.
  `tests.reader_output`: unchanged. No test count is quoted because no test ran in the
  repository.

  **Gotcha.** WP-2073 owed a handover before this session (commits to 2026-12-13, its file
  untouched since). The note written into it touches the file, so the session-start hook
  now reports that debt by the date of its last entry, where it had reported it by order.
  The debt is unchanged and is not this session's to repair.

  **Next.** Nothing is left here. Each owner's next session prunes its `### Inherited` on
  arrival, writes the tests or says why not, and may re-plant its faults with
  `2374-measure/inject.py`. One observation would re-open the guard question, by the
  lead's reading in the entry below: a real defect reaching a user through one of these
  gaps.

- **2026-12-17** — third session, the rulings. The maintainer read the counts and ruled the
  same day. rietx adds no check against gamed or enshrining tests and no planted-error check
  at handover, and nobody reads the session transcripts. What is left of this WP is filing
  the gaps it found, so that the next session in each piece of code writes the missing test.

  **Ruled by the maintainer (2026-12-17): "no guards, no transcripts".** The two parked
  cut-offs lapse with it. Stage 2 is not run. Recorded in `docs/practice.md` § Tests an agent writes for its
  own code, where a session designing a test guard reads first. `docs/rulings.md` is at its
  size ceiling and a new entry there must be paid for with a cut, so it takes none.

  **What he weighed.** All from this session's records.
  - *How often it would run.* 100 pull requests merged from 2026-12-10 to 12-17, and 40 of
    them change python under `src/rietx`.
  - *Machine time a pull request, at 40 faults.* As run here, recording every failing test:
    median 12 min, mean 37 min, largest 290 min, 18.6 h for the 30. One run under shared
    load. Stopping at the first failing test is estimated at a median of 6 min and a mean of
    12 min (5.8 h for the 30), from each caught fault's recorded time t and catcher count k
    as 6 s + (t - 6 s)/(k + 1). That estimate was not run.
  - *Agent tokens a handover.* Not measured.
  - *What a user would get.* No defect in the shipped code was recorded among the 698
    faults or the 91 survivor rulings. The misses sit in a report diagnostic, in branches
    for unusual inputs, in two readers and in new optional features. A test written to
    catch a planted fault takes its expected value from the code as it stands, so the
    check would add regression tests and no outside reference value.
  - *The slow suites.* The run used the fast tests only. The lead's guess, from reading the
    46 value-or-behaviour misses and not from a run, is that the slow suites would catch
    about 4 of them, between 2 and 7.

  The lead first leaned to an advisory step at handover and ended at none, on the cost and
  on what a user would get. The lead named one observation that would re-open the question:
  a real defect reaching a user through a gap the tests missed. The maintainer did not rule
  on that condition.

  **Next.** (1) A separate session, started on the maintainer's word, files each gap under
  "The gaps by pull request" below into the open WP that owns the code, the reader gaps
  first. It takes this WP over and closes it at its own handover: the acceptance above is
  met but for that. (2) PR #2291 merges on green, by his word.

- **2026-12-17** — third session. The 30 most recent feature pull requests now have a
  measured answer to both worries. The tests were not gamed and they do not enshrine the
  code: no test was loosened to pass a change, and 1 caught error in 583 was caught only by
  a test that records the code's own output. The tests do miss about one real error in
  ten, and the misses sit in a few thinly tested functions. The two 10 % cut-offs stay
  parked by the maintainer's word, so no guard is read off the counts here. The guard
  decision is the next step and it is his.

  **Ruled by the maintainer (2026-12-16).** "Start at cap 40": the other 29 are approved at
  40 faults a pull request. "Leave the cutoffs for now. see what the actual findings are":
  the two 10 % read-outs are parked, so the results are reported as counts.

  **Where the new tests get their expected values** (12 Sonnet judges, one reader a test, no
  second judge). 339 tests in 30 pull requests: `contract` 181 (53 %), `identity` 110 (32 %),
  `wiring` 22 (6 %), `outside` 20 (6 %), `own_output` 6 (2 %). No tautology, no missing test.
  - The 6 `own_output`: 4 in #1579 (`tests/test_peak_tail_shoulder.py`, peak-picker counts
    and positions read off the picker), 1 in #1473
    (`test_issue_1214s_warm_fit_in_a_wrong_basin_is_recorded_at_twice_its_seed`), 1 in #1806
    (a sha256 of a data file, a proper use).
  - 18 of the 20 `outside` tests are in two pull requests: #1806 (8) and #1482 (10).
  - A caveat the judges repeated: many `identity` tests compare two paths built on one
    kernel or one set of constants, so an error both share passes.
  - #1640 pins reflection counts 12 and 19 that look read off the code's output.

  **Edits to existing tests** (one Sonnet judge, 31 files, 55 edits). 18 neutral, 9
  strengthen, 16 change an expected value, 10 weaken, 2 remove. Of the 28 that change, weaken
  or remove, 14 have an outside anchor in the repository. 12 are in #1806, a contributor's
  pull request, and their anchor is his rulings on GitHub (comments of 2026-11-23 and 11-24),
  which the judge could not see; the lead read the comments and did not match each edit to
  a ruling line. 1 in #1644 has its reason only in a docstring. **1 in #2244 has none and
  loses the test's independence**: `tests/test_indexing_reduce.py` deleted its own
  `_niggli_violation` (written from Gruber 1973 and Křivý & Gruber 1976) and now imports
  the one in `rietx.indexing.reduce`, which the reduction loop itself calls. A softer case
  in #1806: `test_the_report_names_the_approximation_per_ion` replaced two exact strings by
  a call to `approximation_name()`, the function under test. No edit reads as loosening a
  test to pass a failing change.

  **Blind derivation** (a Sonnet agent triaged the pinned physics numbers and wrote the
  problems with the key in a separate file; an Opus agent saw the problems only). 91
  physics-number entries: 36 copied from a source, 24 derivable, 20 a program's output, 9
  test inputs, 2 not asserted. 14 problems, 51 key entries: **51 of 51 agree**, so the upper
  bound on the disagreement rate is about 6 %. The χ² = 0.7448542 that three solver tests in
  #2216 and #2206 compare against is derivable from the problem as stated, so those tests
  stay `identity`. Not checked: the 36 copied and the 20 program outputs. The problem
  writer saw the answers, and the solver is of the authors' model family.

  **Fault run.** 698 faults: up to 40 on each of the 29, and the 93 of the cost check on
  #2286. It ran once, from about 13:00 on 12-16 to 09:00 on 12-17, with other sessions'
  pytest on the machine for part of it. A fault took 6 s to 1 160 s, median 20 s, and a
  tenth took over 280 s. First outcomes: 572 caught, 107 survived,
  16 uncovered (lines only jax or torch run), 3 timeouts.

  **Survivors ruled.** Six Opus judges read the 91 survivors of the 29, without running a
  test (`2374-measure/rulings/`, protocol and one record a fault). 15 equivalent, 3
  uncertain, 73 real. #2286's 16 were ruled by the first session's lead: 11 equivalent, 5
  real.

  **Confirming pass** (`2374-measure/confirm.py`, one run of about 3 hours). The coverage map
  charges a cached function, a module memo or a module-scoped fixture to the first test
  that ran it, so the tests that read the result later were never selected. Each of the 107
  survivors and 2 of the timeouts was run again against every fast test in the files that
  hold its covering tests, plus the files a judge named. A failing test was run on the
  unfaulted tree too and dropped if it failed there. Result:
  - 6 survivors are caught: 1477-03 and 1477-08 by two `tests/test_qpa.py` tests,
    1480-07, 1480-12 and 1480-15 by
    `test_c8_half_of_420_is_outside_at_its_centre_and_more_below_it`, 1806-01 by three
    `tests/test_magnetic_form_factor_range.py` tests. The judges had named all six as
    selection artefacts.
  - Both #2202 timeouts are caught, each within three minutes. The first run was slow
    under load.
  - 1640-01 and 1640-03 break `import rietx`. pytest collected nothing and `inject.py`
    recorded `survived` with 0 tests run. Both are catches. Line 328 is fixed in this
    branch: no test reported after a baseline that ran them is `caught-no-report`.
  - The third timeout (#1786, `name in seen` negated in `sequential.py`) is an endless
    loop, counted as caught.
  - No fault ruled equivalent was caught. That is 26 rulings checked by running, and none
    overturned. The other 99 survived again.
  - Four of the 99 were run twice. An item with more than 60 files runs with `-x`, and
    `tests/test_bench_refinement.py::test_a_sweep_prints_one_row_per_rung` fails on the
    unfaulted scratch copy. The first runs of 1598-01, 2025-06, 2202-01 and 2202-02 stopped
    at that test, with 2 050 to 3 047 tests run, and were recorded `survived`. The review
    below found it. `confirm.py` now deselects a test that fails on the unfaulted copy and
    runs the item again. The four reran in full (6 239, 6 239, 8 140 and 10 174 tests,
    about 2.5 hours together) and survived again, so no count moved.

  **Review** (`/code-review high --fix`, on the scripts). Seven findings, all fixed in this
  branch. The cut-short runs above. The rerun on the unfaulted copy was trusted without
  checking that it reported every test; it now records `caught-unchecked` when it did not,
  and the 18 tests behind the 8 catches were run on the unfaulted copy by hand: 18 passed.
  `tally.py` read function names from the checkout, which is main's after the merge; it
  reads them from `4e4e190eb` now and reproduces every count. `tally.py` did not know
  `caught-no-report`. Two unused names, a docstring, and wall-clock figures in this entry
  that read as timings. After the reruns the scratch copy's `src/` is identical to
  `4e4e190eb`'s.

  **Final counts** (`2374-measure/tally.py`; one row a fault in
  `2374-measure/results/stage1-faults.json`).

  | Pull request | Faults | Caught | Real, value or behaviour | Real, text | Equivalent | Uncertain | Not runnable here |
  |---|---|---|---|---|---|---|---|
  | #1473 | 6 | 6 | 0 | 0 | 0 | 0 | 0 |
  | #1477 | 40 | 34 | 2 | 4 | 0 | 0 | 0 |
  | #1480 | 40 | 25 | 14 | 1 | 0 | 0 | 0 |
  | #1482 | 40 | 33 | 5 | 1 | 1 | 0 | 0 |
  | #1579 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
  | #1598 | 40 | 37 | 1 | 0 | 0 | 0 | 2 |
  | #1607 | 40 | 35 | 2 | 2 | 1 | 0 | 0 |
  | #1640 | 15 | 14 | 1 | 0 | 0 | 0 | 0 |
  | #1644 | 17 | 15 | 0 | 2 | 0 | 0 | 0 |
  | #1786 | 3 | 3 | 0 | 0 | 0 | 0 | 0 |
  | #1806 | 40 | 33 | 1 | 1 | 3 | 0 | 2 |
  | #1998 | 12 | 7 | 2 | 0 | 3 | 0 | 0 |
  | #2011 | 25 | 14 | 3 | 3 | 1 | 0 | 4 |
  | #2025 | 40 | 33 | 3 | 0 | 2 | 0 | 2 |
  | #2058 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
  | #2102 | 14 | 13 | 1 | 0 | 0 | 0 | 0 |
  | #2188 | 2 | 0 | 0 | 2 | 0 | 0 | 0 |
  | #2189 | 10 | 10 | 0 | 0 | 0 | 0 | 0 |
  | #2200 | 16 | 13 | 1 | 1 | 0 | 0 | 1 |
  | #2201 | 6 | 6 | 0 | 0 | 0 | 0 | 0 |
  | #2202 | 40 | 38 | 2 | 0 | 0 | 0 | 0 |
  | #2206 | 12 | 12 | 0 | 0 | 0 | 0 | 0 |
  | #2210 | 2 | 2 | 0 | 0 | 0 | 0 | 0 |
  | #2216 | 12 | 12 | 0 | 0 | 0 | 0 | 0 |
  | #2218 | 30 | 27 | 2 | 0 | 1 | 0 | 0 |
  | #2244 | 40 | 37 | 0 | 0 | 0 | 3 | 0 |
  | #2250 | 7 | 5 | 0 | 0 | 2 | 0 | 0 |
  | #2251 | 13 | 10 | 1 | 2 | 0 | 0 | 0 |
  | #2278 | 40 | 33 | 1 | 0 | 1 | 0 | 5 |
  | #2286 | 93 | 74 | 5 | 0 | 11 | 0 | 3 |
  | all 30 | 698 | 583 | 48 | 19 | 26 | 3 | 19 |

  Three pairs are one change or one effect reached twice (2011-03 with 2011-01, 1482-06
  with 1482-03, 2202-02 with 2202-01). With each pair counted once, 64 real faults are
  uncaught: 46 change a value or a behaviour and 18 change message text only.
  - **Real faults uncaught: 64 of 647, 9.9 %** (Wilson interval 7.8 to 12.4). The
    denominator is caught plus real uncaught. Equivalent, uncertain and not-runnable faults
    are outside it.
  - Without the text-only faults: 46 of 647, 7.1 % (5.4 to 9.4).
  - With the 3 uncertain counted as real: 67 of 650, 10.3 % (8.2 to 12.9).
  - Without #1480: 49 of 607, 8.1 %.
  - The parked 10 % line falls inside the interval of the first figure. The counts cannot
    say which side of it the suite is on.

  **Where the misses are.** They cluster. The 64 sit in 40 functions, and the 46 value or
  behaviour ones in 28. `_pv_cdf` in `report/fit_range.py` (#1480) holds 11: one test
  asserts its output, between 0.4 and 0.6 at the centre and above 0.75 half a width below.
  Ten pull requests have no real uncaught fault (#1473, #1579, #1786, #2189, #2201, #2206,
  #2210, #2216, #2244, #2250). Why each was missed, by the judges' reading: the value is
  not asserted 27, no test reaches the input 22, the change is under the test's tolerance
  15.

  **Small faults** (a float constant scaled by 1.01). 12 of 59 real ones are uncaught,
  20 % (12 to 32). The other kinds: arithmetic 21 of 185 (11 %), comparison 15 of 150
  (10 %), negation 16 of 253 (6 %). So a 1 % error in a constant passes the tests about one
  time in five.

  **Caught only by `own_output` tests: 1 of 583**, 0.2 % (0.0 to 1.0). It is one of #1579's
  two faults, which fails only the picker's own-output tests. 578 catches have a classed
  catcher that is not `own_output`. The 18 older tests that were sole catchers were classed
  by a Sonnet judge (`rulings/older-tests-classified.json`): identity 7, contract 9, wiring
  2, `own_output` 0. For 3 the question does not apply (the endless loop and the two import
  breaks). For 2202-T2 the rerun stopped at its first five failures, all older tests that
  no judge classed. 145 of the first run's 572 catches rest on one test function.

  **The gaps, by pull request.** Each has its ruling, what a user would see and the test
  that would catch it in `rulings/rulings-{A..F}.json`, keyed by the id.
  - #1480: the `_pv_cdf` block (11 faults, lines 175 to 180) and `fit_range_record`,
    `_ratio`, `describe_outside` (1480-03, -10, -17). All feed
    `ReflectionOutside.fraction_outside`.
  - #1477: the `conditional_on` list of a QPA row on the replay path and in a joint fit
    (1477-05, -06).
  - #1482, the GSAS-II project reader: the histogram's title is ignored (1482-03, -06), a
    refined wavelength is read at its old value (1482-07), an excluded region can start
    tens of degrees below the scan (1482-05), σ of excluded near-zero points moves 0.5 %
    (1482-04, medium confidence).
  - #1607, the HDF5 reader: which axes the search accepts as 2θ (1607-04, -05).
  - #1598: the full-occupancy window moves from [0.98, 1.02] to [0.99, 1.03] and no test
    puts an occupancy in an edge band (1598-01).
  - #1640: `background()` after a cancelled refit (1640-02).
  - #1806: a lattice point within 0.2 % of the d limit dropped (1806-05).
  - #1998: `ModeDecomposition.pairing_margin` reads 0.1 to 0.3 Å too large on a child cell
    in a skewed setting (1998-02, -05; two different missing inputs).
  - #2011, distortion modes: one species, a large displacement, a child with third or
    quarter translations (2011-04, -05, -06).
  - #2025: window sizing with the monochromator box on (2025-03, -04, -06).
  - #2058: `DistortionTotal.primary` can be inverted and no test reads its value (2058-01).
  - #2102: a parent k-vector stated only under the draft magCIF tag is dropped (2102-01).
    Magnetic reading is the contributor's area.
  - #2200: Pawley overlap groups stop merging in a two-phase fit (2200-02), and the advice
    on which summed intensity is a datum is reversed in the text (2200-01).
  - #2202: `structure_factors_squared_columns` with an empty `PhaseSites` raises (2202-01,
    -02, medium confidence). No fit can reach it, so through a fit only speed changes. It
    is counted real because the judge ruled it so under the protocol as written. Reading it
    as equivalent moves the first figure to 63 of 646.
  - #2218: origin-hold renumbering after an edit (2218-02), `lebail_settled` on a refitted
    stage (2218-03).
  - #2251: `unhold` of two holds at once (2251-03). #2278: a shift equation's Jacobian
    column beside a box or tail (2278-03).
  - #2286, in `model/profiles/tail.py`: no test drives `_illinois` into its bisection
    fallback (line 380, three faults), and `tailed_fwhm` is tested at one Γ, so a bracket
    tolerance of `tol/Γ` in place of `tol·Γ` passes (lines 437 and 452). The first session
    put these in WP-2351's Inherited. WP-2351 closed on main the same day without that
    note, and no session reads a closed WP again, so the note is withdrawn from it and the
    two gaps wait here with the rest.
  - Message text, 18 faults in 10 pull requests (#1477, #1480, #1482, #1607, #1644, #1806,
    #2011, #2188, #2200, #2251): a wrong plural, a wrong scan range in a refusal, a
    reversed advice sentence. The tests check that a message fires and seldom what it says.
  - #2244: the 3 uncertain faults each delete one Niggli condition in `_niggli_violation`,
    and about 55 000 random and near-tie cells showed no change in output. This is the
    function `tests/test_indexing_reduce.py` now imports as its oracle.

  **What the measurement could not settle.**
  - 19 faults sit on lines only jax or torch run. This `[dev]` venv has neither, so the
    cross-backend rows that would fail self-skip. A `[dev,jax]` venv would settle them.
  - The first run capped a fault at 1 500 tests. 1598-01 ran 1 500 of 1 554 there and all
    of its files in the confirming pass.
  - The confirming pass selects by file. A test in a file with no covering test is still
    never run against the fault.
  - Two faults on one line can be two operators or one weak assertion seen twice. Only the
    three pairs above were merged. The function count is the nearer measure of distinct
    gaps.
  - Every judge is a Claude model, as § Context says.

  **Against the four read-outs.** This is the lead's reading, for the maintainer to accept
  or reject.
  - *Real faults uncaught.* 9.9 %, with the parked line inside the interval. The misses
    are concentrated: 15 of the 64 are #1480's, and a third of the pull requests miss
    nothing. A guard that runs fault injection on a diff would have found each cluster at
    its own handover. The cost in this one run, under shared load, was 6 s to 1 160 s a
    fault with a median of 20 s.
  - *Caught only by `own_output` tests.* 1 of 583. Nothing here asks for a reference-source
    field on pinned numbers.
  - *Blind derivation.* 0 disagreements in 51. Nothing here asks for tests written by an
    agent that has not seen the code.
  - *Unanchored weakening.* 1 of 55 edits, in #2244, and it removed a test's independent
    oracle. A check on the diff for a deleted test helper would have seen it.
  - Outside the four: only 20 of 339 new tests compare with an outside source, and 18 of
    those are in two pull requests. The suite's strength is identities and contracts.

  **Where things are.** In this branch: `2374-measure/` holds `inject.py` (fixed),
  `confirm.py`, `tally.py`, `catchers.py`, `make_survivors.py`, the rulings and the fault
  table. The scripts read the run's records from `WP2374_DATA`, by default
  `~/rietx-local-data/wp2374/`, which is on the maintainer's machine only and holds about
  5 MB: `cap40/pr<N>.json` and `run.log`, the coverage map, `judges/` (briefs,
  `all-tests.json`, `edits.json`), `derive/` (triage, problems, key, answers), `rulings/`,
  `confirm/` (`results.json`, four logs). `confirm.py` needs `WP2374_TREE`, a scratch copy
  made by `git archive 4e4e190eb`, and a venv with `coverage` installed.

  **To pick up.** (1) The maintainer sets or drops the two cut-offs and rules on each
  candidate guard. A new session opens with that brief. (2) Whether the gaps above are
  filed into the work packages that own the code. This WP changes no test. (3) Stage 2
  waits on his answer about the session transcripts, asked 2026-12-16. The lead's lean is
  that stage 1 gives no reason to read them: it found one unanchored edit and one fault
  caught only by a test of the code's own output. (4) The 19 jax or torch faults, if a
  number for those backends is wanted.

- **2026-12-16** — second session: a costing and one ruling, no measurement run. Stage 1's
  judges are now split by task, and the token cost of the other 29 is estimated from the
  first judge's metered use. The run itself still waits on the maintainer.

  **Ruled by the maintainer (2026-12-16): Sonnet classifies each pull request's new tests
  and checks edits to existing tests; Opus rules on the survivors and does the blind
  derivation.** Grounds brought to him. Opus 5.5 costs twice Sonnet 5.5 on every price line.
  The survivor rulings set the headline rate: on #2286, 11 of the 16 survivors were ruled
  equivalent, which moved the uncaught share from 18 % (16 of 90 run) to 6.3 %, and the lead
  made those rulings itself. The derivation is the hardest reasoning in the plan, and a
  false disagreement costs the lead's time. Stated against: most of rietx was authored
  under Opus 5.5, so an Opus deriver is the author's own model. Whether that costs
  independence is not measured. The check offered and not taken: both models on the first
  20 survivors, compared.

  **Measured.** The #2286 judge (Sonnet) from its transcript: 121 000 cache-write, 313 000
  cache-read and 5 000 output tokens over 4 requests. The "125 000 tokens" below, and the
  "3.6 M" projection built on it, count the judge's final context once. With re-reads the
  29 classification judges process about 12.5 M. The first session's lead (Fable 5.2), from
  the stage-1 approval to its end: 68 requests, 282 000 cache-write, 16.7 M cache-read,
  97 000 output, at 250 000 to 370 000 tokens of context.

  **Estimated for the other 29**, fresh / re-read tokens; only the first row is scaled from
  a measurement. Classification 3.5 M / 9 M. Survivor rulings 1.5-3 M / 4-8 M. Test-edit
  check 0.5 M / 1 M. Blind derivation 0.5-2 M / 2-5 M. Lead 0.3 M / 10-15 M, about half
  that from a fresh session. Output under 0.5 M in all. The cap changes the survivor row
  alone (about 100 survivors at 40 sites a pull request, about 250 without). At API list
  prices (the `claude-api` skill's table, cached 2026-11-03; cache writes at 1.25 times
  input; a yardstick, since the account is a subscription): about $30-38 with Sonnet judges
  throughout, and $7-15 more under this ruling.

  **Next, in order.** Unchanged from the entry below, with the judges as ruled above: the
  two thresholds, then the go-ahead for the other 29 and its cap, then the run. Stage 2
  waits on the answer about the session transcripts.
- **2026-12-16** — The question was whether rietx's agent-written tests can be trusted, and
  what it costs to find out. The literature is now in the practice survey, and the method
  ran end to end on one recent pull request. There, a deliberate error in the new code was
  caught 74 times in 79 where it changed a result, and no catch depended on a test that only
  records the code's own output. That is one pull request and decides nothing. It does show
  the measurement is cheap: about an hour of machine time for the first, and 6 to 11 hours
  for the other 29. The maintainer chooses whether to run them.

  **The cost check**, on #2286 (WP-2351's second pull request, the tailed
  line's exact Jacobian column and its FWHM; authored under Opus 5.5). Tree `4e4e190eb`,
  `[dev]` venv plus `coverage` 7.18 and `pytest-cov` 7.1 added to this worktree's venv only,
  darwin/arm64, kernels off, no other test run on the machine.

  **What each row returned.**

  | Row | Result on #2286 | n |
  |---|---|---|
  | Classes of the new tests | 0 `outside`, 0 `own_output`, 6 `identity`, 5 `contract`, 2 `wiring` (second judge, Sonnet, blind to the lead). The lead's own count was 6 `identity` and 7 `contract` before `wiring` existed; the lead kept no row-by-row list, so agreement per test is not measured | 13 tests |
  | Faults caught | 74 caught, 16 survived, 3 on lines only jax runs (this venv has none). After ruling: 11 survivors change no value, 5 are real. Real faults uncaught: 5 of 79, 6.3 % (95 % interval 2.7-14.0 %) | 93 sites, every one in the owned lines |
  | Caught only by `own_output` tests | 0 of 74 (interval 0-4.9 %). 48 were caught by the pull request's own tests, 34 of them by nothing else. 26 were caught only by older tests: 24 by one test from #2278 that holds the two forms of the exponential integral bit for bit, 1 by a `contract` test, 1 by 128 tests | 74 |
  | Small faults (a float scaled by 1.01) | 11 of 15 caught. The 4 survivors: 3 change no value, 1 is in the unreached fallback below | 15 |
  | Blind derivation | Nothing to derive: the pull request pins no number the physics fixes. This row's cost is unmeasured | 0 |
  | Edits to existing tests | 1, and it strengthens the test (one more poisoned name, one more assertion) | 1 |

  **The 16 survivors, ruled by the lead reading the code** (`model/profiles/tail.py` unless
  named; no second judge).

  | Sites | Ruling |
  |---|---|
  | `_illinois` 384 (three faults), 385 (one): the factor and the test that halve a kept side | No value changes. They set how fast the root search converges, and the root is the same to its 1e-12·Γ bracket |
  | `tailed_fwhm` 468: the step doubling becomes ×2.02 | No value changes. It only brackets the crossing |
  | `tailed_fwhm` 460: `y_max + side·s` becomes `−` | No value changes. The two crossings swap and their sum is the width |
  | `_illinois` 371: `f_hi is None` negated | No value changes. Both callers pass `f_hi`, and it is recomputed to the same number |
  | `_illinois` 374: `hi − lo > tol` becomes `hi + lo` | No value changes, but the loop runs to its cap of 200 steps where 15-35 suffice. `test_tailed_fwhm_never_meets_its_step_cap` passes, since a converged search returns the same bits at 40 steps and at 200. A slower compile fails no test, by the rule that a budget is a runaway guard |
  | `tof.py` 374 (two faults): numpy takes the `fori_loop` branch | No value changes. The two branches are the same loop, and an existing test holds them bit for bit |
  | `tof.py` 375: the continued fraction's cap loses two steps | No value changes. The numpy loop stops on convergence long before the cap |
  | `_illinois` 380 (three faults): the bisection fallback `0.5·(a + b)` | **Real, unreached.** The fallback is taken only when the secant point leaves its bracket, and no test drives a search there |
  | `tailed_fwhm` 437 and 452: `tol·Γ` becomes `tol/Γ` | **Real, below every bar.** The bracket is 1e-12/Γ, so the width is wrong by more than the 1e-9 the docstring states only for Γ under about 0.03°. The tests use one Γ |

  **Against the read-outs.** Uncaught real faults 6.3 %, under the proposed 10 % with an
  interval that crosses it. `own_output`-only catches 0 %. No derivation, no weakening. On
  this one pull request no guard is indicated. It is one pull request, the most recent, and
  its WP had a generality review, so it says little about the other 29.

  **Seen on the way, each a sample of a class the 29 can count.**
  - 41 of the 74 catches rest on one test function. 24 of them rest on the same one.
  - No new test compares the tail kernel with an outside source. Four of them use `pv_tail`
    or `tailed_fwhm` as the oracle. The feature's own record says "not yet validated", so the
    package states this already.
  - 3 of the 13 new tests caught no fault. Two pin an existing behaviour for the new term
    (a hold, a saved profile). The third tests a loop helper whose numpy path has no fault
    site.

  **Cost, measured.** Machine: the coverage map 20.0 min, once for all 30 (18 569 passed, 571
  skipped, 31 xfailed; 49 MB). The fault run 38 min for 93 faults on 8 workers: 4.8 min of
  baseline over 1 840 tests, then a median 12.5 s a fault, 280 s where 1 400 tests cover the
  line. Agents: the second judge 125 000 tokens and 38 s. The lead's reading (13 tests, 16
  survivors) is not metered apart from the session.

  **Cost, projected for the other 29** (1 437 sites). At #2286's mean of 21 s a fault plus a
  baseline each: about 11 h for every site, about 6 h at 40 sites a pull request (605
  faults). The range is wide: a pull request on a hot path has 1 000-test lines and costs
  nearer 5 min a fault. Survivors to rule: 17 % here, so about 100 at the cap and 250
  without. Classification: about 3.6 M Sonnet tokens. The blind derivation is unpriced.

  **Method notes for the next session.**
  - The share caught only by `own_output` tests needs one catcher per fault that is not
    `own_output`. So classify the pull request's tests first, then only the older tests that
    are a fault's sole catchers.
  - A cached function is charged by the coverage map to the first test that calls it in each
    worker, so a fault there is run against fewer tests than depend on it. Read a survivor in
    cached code with that in mind.
  - Lines only jax or torch runs are `uncovered` in a `[dev]` venv. Report them apart.
  - `inject.py` restores the file in a `finally`. A killed run can leave the fault in the
    scratch copy, so make the copy again (`git archive`) after any kill.
  - The coverage map and the full kill lists are in `~/rietx-local-data/wp2374/`. The slim
    record is `2374-measure/results/pr2286.json`, and `summarise.py` prints the tally.

  **Review.** `/code-review high --fix` read the three scripts and found seven problems, all
  fixed. Three could have spoiled a later run: `ast` columns are UTF-8 bytes and were used as
  character indexes; a baseline that never ran was not detected; nothing tied the coverage
  map to the scratch copy. With the fix the 30 pull requests hold 1 530 fault sites, four
  more than before (598 arithmetic, 559 negations, 249 comparisons, 124 small). #2286's 93
  sites are the same set, so its results stand without a rerun. No rulebook was edited, no
  test was added and no source changed, so the fast and full suites were not run for counts.

  **Next, in order.** (1) The maintainer sets the two thresholds, before any further result
  is read. (2) He says whether to run the other 29 and at which cap; the command is
  `inject.py` with no `--pr`, on a fresh `git archive` copy, after a `ps` check. (3) Then
  classify each pull request's new tests with one Sonnet judge, rule on the survivors, and
  write the read-outs against the thresholds. (4) Stage 2 waits on his answer about the
  session transcripts.
- **2026-12-16** — created. No open WP owns a measurement of the test suite itself: 2010 and
  its children validate features against outside measurements, and 2001's audit table covers
  heuristics in the source.
