# WP-2374 — The agent-written tests, measured: can each fail, and whose number does it hold

Milestone: unscheduled · Status: 🔄 2026-12-17 — three of five measurements are done on all 30; the fault run and its rulings are part done
Track: The repo's own process
Depends on: —
Priority: P2 2026-12-16 — a scoping measurement the maintainer asked for; the decision on test guards waits on it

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
- [ ] Stage 1 on the other 29
- [ ] The results against the read-outs, and the guard decision brought to the maintainer
- [ ] Stage 2, if stage 1 points to it
- [ ] Skill: none. Nothing here changes how an agent drives rietx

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

- **2026-12-17** — third session, interim entry written at 00:40 while the fault run was on
  its 20th pull request. Three of stage 1's five measurements are done on all 30. The fault
  run and its rulings are part done. Everything below is a count so far.

  **Ruled by the maintainer (2026-12-16).** "Start at cap 40": the other 29 are approved at
  40 faults a pull request. "Leave the cutoffs for now. see what the actual findings are":
  the two 10 % read-outs are parked, so the results are reported as counts and no guard is
  read off them yet.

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

  **Fault run, so far.** 19 of the 29 are complete (#2278 to #2189 in `prs.json` order);
  #1598 is running; #1482, #2058, #1998, #1607, #2210, #2202, #2201, #2200, #2206, #2102
  wait. Raw over the 19: 304 caught, 67 survived, 10 uncovered (jax or torch lines), 1
  timeout. The timeout is `while name in seen` negated in `sequential.py`: an endless loop,
  counted as caught.

  **Survivors ruled** (three Opus judges, 49 survivors from 16 pull requests; #1480's 18 are
  with a fourth judge). 10 equivalent. 14 real in a value or a behaviour. 14 real in message
  text only. 3 uncertain. 8 artefacts of the measurement:
  - 3 behind a cache (1477-03, 1477-08, 1806-01): the coverage map charged a memoised fit
    or an `lru_cache`d parser to one test, so the tests that would fail were not selected.
    The judges named the tests. Not yet confirmed by running.
  - 3 on jax or torch only (2025-05, 2278-01, 2278-02): numpy is bit-identical, and the
    cross-backend rows that would fail self-skip in this `[dev]` venv.
  - 2 a defect in `inject.py` (1640-01, 1640-03): the fault breaks `import rietx`, pytest
    collected nothing, and the tool recorded `survived` with 0 tests run. Line 328 takes exit
    code 5 with `ran == 0` as a survival. Both are catches. Fix the line before any rerun.
  - The 3 uncertain are all in #2244's `_niggli_violation`: each fault deletes one Niggli
    condition, and about 55 000 random and near-tie cells showed no change in output. This
    is the function the test above now imports as its oracle.
  - Two planted faults can be one change (2011-01 and 2011-03 are the same wrong plural).
    Merge such pairs before the final count.

  The 14 real value or behaviour gaps: 1477-05, 1477-06 (the `conditional_on` list of a QPA
  row on the replay path and in a joint fit); 2025-03, 2025-04, 2025-06 (window sizing with
  the monochromator box on); 2011-04, 2011-05, 2011-06 (distortion modes: one species, a
  large displacement, a child with third or quarter translations); 1806-05 (a lattice point
  within 0.2 % of the d limit dropped); 2218-02 (origin-hold renumbering after an edit),
  2218-03 (`lebail_settled` on a refitted stage); 2278-03 (a shift equation's Jacobian
  column beside a box or tail); 2251-03 (`unhold` of two holds at once); 1640-02
  (`background()` after a cancelled refit). Each ruling, with what a user would see and the
  test that would catch it, is in `rulings-{A,B,C}.json`.

  **Interim rates** over the 16 ruled pull requests, artefacts moved to their proper side:
  28 real survivors of about 306 real faults, 9 %; 14 of 306, under 5 %, without the
  message-text cases. With #2286: 33 of 385 and 19 of 385.

  **Caught only by `own_output` tests.** 1 of 346 catches settled so far: in #1579 one of
  its two caught faults fails only the picker's own-output tests. 54 catches fail only
  older tests that no judge has classed; 12 tests cover all of them
  (`~/rietx-local-data/wp2374/scripts/catchers.py` prints the list). 34 of the 54 are #2286's, settled at 0 in the
  first session.

  **Load.** Another session ran pytest on this machine from about 23:55 on 12-16, during
  #1598. A fault there took 750 to 1 160 s against a 1 200 s cap. Read #1598's timeouts, if
  any, with that in mind.

  **Where things are.** The run writes `~/rietx-local-data/wp2374/cap40/pr<N>.json` and
  `run.log`. Judges' inputs and outputs: `~/rietx-local-data/wp2374/judges/` (briefs,
  `all-tests.json`, `edits.json`), `derive/` (triage, problems, key, answers), `rulings/`
  (protocol, `survivors-*.json`, `rulings-*.json`). The run's driver is this worktree's
  venv, which has `coverage==7.18.0` added by hand.

  **To finish.** (1) When the run ends, check for `error`, `timeout` and
  `caught-no-report`, and for `survived` with `ran == 0`. (2) Opus rulings on the
  survivors of #1598 and the ten after it, with the protocol in `rulings/protocol.md`.
  (3) A Sonnet judge classes the older sole-catcher tests. (4) Run the named tests against
  the three cache artefacts, and the jax rows in a `[dev,jax]` venv against the three
  backend ones. (5) Final counts with Wilson intervals, slim records into
  `2374-measure/results/`. (6) The findings and the list of concrete gaps to the
  maintainer, who then sets or drops the read-outs.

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
