# WP-2413 — the merge path at agent volume

Milestone: unscheduled · Status: 🔄 2026-12-28 — a ready PR can no longer pass on its draft's CI run; the stack trial waits on a shift
Depends on: —
Priority: P2 2026-12-22 — the merge path now limits how fast finished work reaches `main`

## Goal

A finished PR reaches `main` in the time its checks need, and no check runs twice for one
answer. Each gate on the merge path is kept where it catches defects and changed where it only
costs time.

## Context

**Source.** A session of 2026-12-19 to 12-22 on the efficiency of the agent workflow, at the
maintainer's request ("record the practice and start testing your ideas, best first").

**Practice.** `docs/practice.md` § Merging and testing at agent volume. Teams merging
thousands of agent PRs test a change against what it can affect, run the whole suite after
merging, merge in batches, and treat a flaky test as a defect.

**What was measured** (the same section, 2026-12-17 to 12-22). A code PR's CI is 9 jobs,
about 100 runner-minutes and 20 min of wall time, and a branch is tested 3 times at the
median. A shift merges one PR per CI run. Before each code merge `/pr-review` step 9 runs the
whole `-m slow` suite on the merged tree, 27-53 min a run on the Mac under load, and a moved
`main` voids it. Task 2's first pass: no reviewer slow gate caught a defect, and the slow
tier did catch defects in authors' own runs and, after merging, in the nightly.

**The ideas, in the order tested.**

1. Merge in batches: one slow suite and one CI run for every PR ready at once. `/pr-review`
   step 9 already allows a stack, and the 2026-11-01 shift merged one.
2. Fix the tests that fail under load and pass alone.
3. A gate stays valid when `main` moved only outside the files the tests read. Narrows step 9's
   "a gate main has moved under is void", so it goes to the maintainer.
4. Run the whole slow suite after merging, with selected slow tests before. Changes what is
   proven before a merge, so it goes to the maintainer, with task 2's numbers.
5. Scale the checking agents to the risk of the change. The blind check is part of the
   decision funnel, so it goes to the maintainer.

### Inherited

- **2026-12-24, from the issue triage in PR #2595: #2588, a pointer.**
  `test_a_proposal_waits_for_a_running_fit_and_then_asks[auto]` (`tests/test_gui_agent_modes.py`)
  fails when the proposal arrives after 0.3 s. Reproduced at `0b6208092` with the issue's 0.5 s
  delay. Another shift is fixing it (its claim is `browser-flakes-and-nightly-dist`), and the issue
  holds a suggested fix. Nothing to do here once that merges.

## Tasks

- [x] Record the practice (`docs/practice.md` § Merging and testing at agent volume)
- [x] Measure the slow gate: every slow-suite run in the shift logs and handover entries since
      2026-11-01, each failure classed as a defect the fast suite and CI missed, a timeout
      under load, or a red already on `main`; how often a moved `main` voided a gate; and the
      cause of each red nightly. (Done 2026-12-22, both entries)
- [ ] Batch merges as the default when two or more PRs are ready, with bisection on a red.
      `/pr-review` step 9 already stacks; the gap is the ghostshift skill, which merges one
      PR at a time. A trial "stack path" for that skill was sent to a claude-config session
      on 2026-12-22 (see the entry); then judge the trial on the next shifts' numbers
- [x] The tests that fail under load: each one, its count, and its cause fixed or its timing
      taken out of the assertion. (Done 2026-12-22, second entry; one cause inferred)
- [x] A ready PR whose tests never ran reads as mergeable (#2672, 2026-12-28): fixed in `ci.yml`
      and `kernels.yml`, PR #2675
- [x] Ideas 3 to 5 to the maintainer, with task 2's numbers (brought 2026-12-22, § Decisions)

## Decisions for the maintainer (brought and answered 2026-12-22)

The numbers are in `docs/practice.md` § Merging and testing at agent volume.

- **D1, idea 4: the slow suite a reviewer runs before each merge.** Options: (a) keep it; (b)
  have the reviewer run only the slow tests of what the PR changes, run the whole slow suite
  on `main` every 6 h on GitHub, and make a release wait for a green one; (c) run no slow test in review; (d) every author runs it whenever `src/`
  changed. Recommended: (b), since the one slow failure
  a review did stop, #1108's, came from such a targeted run. Crux: whether `main` may hold a slow-suite failure for up to
  about 10 h, as it already did four times, given that users install releases.
- **D2, idea 3: a gate stays valid when `main` moved only in planning files.** Matters only if
  D1 keeps the gate. The planning files are the `PLANNING` list in `ci.yml`. It would have saved
  about one voided run in six (66 % of 40-minute windows voided, against 54 %). Recommended
  if D1 is (a).
- **D3, idea 5: checks scaled to risk.** Options: (a) keep both as they are; (b) stop the blind
  check on docs, process and filing calls, bar edits to the rules, and run the code review at
  `medium` where only tests or tooling changed; (c) stop it for internal code and tests too.
  Recommended: (b).
- **D4: does a stack's gate finish each PR's verdict when `main` moved after the review?** The
  ghostshift skill now says yes. Recommended: yes, since the stack's tests run on the tree
  that lands and the reviewed diff has not moved.

**Answers, 2026-12-22, Yue.**

- **D4: "yes".** A stack's gate finishes each PR's verdict when `main` moved after the review.
- **D3: "I lean to a."** Both checks stay as they are. He asked what (b) saves, and added "We
  should also check this on model updates". Priced from token counts, (b) would save roughly
  $50-150 a month. One logged shift spent $330.
- **D1: (b) with the branch run, "granted".** He first asked what (b) saves, and "can we pair it with more effort in development to
  reduce failure rates even further?" The proposal in answer: a session that changed package
  code starts `nightly.yml` on its own branch at the handover, and the merge does not wait for
  it. That run holds the jobs that caught all 15 change-caused red nights. It needs no local
  machine time. Of 439 PRs merged 2026-12-01 to 12-21, the maintainer's package PRs (121) waited
  a median 2.4 h between ready and merge, and a full job takes 1.3-4 h.
- **D2** is moot: no whole-suite gate is left for a moved `main` to void.

## Non-goals

Cutting the CI matrix: CI is free on a public repository and its jobs run in parallel.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## Handover log

### 2026-12-28 — a ready PR cannot pass on its draft's run

A pull request could be merged without its tests having run, and GitHub showed nothing wrong. It
happened when the author pushed and marked the PR ready within a few seconds, which is how a
handover normally ends. Of the last 260 merged PRs, 13 were left in that state. Seven of them
were merged with no test run on their tree. Two of the seven changed code. Both were covered by a
green run on `main` within half an hour. Now such a PR runs its tests, and if a run is ever lost the
merge stays blocked.

*Cause.* `ci.yml` skipped the tests, and `ci-ok` with them, when the event said the PR was a
draft. The event holds the state from the moment it was made. The push and the `gh pr ready` start
two runs in one concurrency group, and GitHub does not guarantee their order ("Control workflow
concurrency"). The push's run then cancelled the ready one, or was the only run made, as on #2672.
Why GitHub made one run there is not known. A job skipped by an `if` reports success to branch
protection ("Troubleshooting required status checks").

*Done.* PR #2675.

- In `ci.yml`, `changes` always runs. Where the event says draft, it asks the API whether the PR
  still is one, and the tests follow that answer.
- On a draft the closing job reports as "draft, tests not run". The required `ci-ok` is then
  unreported, which GitHub documents as blocking the merge. Branch protection did not change.
- `kernels.yml` skipped its wheel builds the same way, and now asks the API too. `gui.yml` has no
  draft guard and runs on every push, so it never had the fault.
- One test in `tests/test_workflow_hooks.py` refuses a job condition that reads the event's draft
  flag, in any workflow. A sentence in `tests/CLAUDE.md` was replaced.

*Measured.*

- **The count**, over PRs merged 2026-12-17 to 12-28: the newest pull-request run on the merged
  head was a draft's, on a PR that had been marked ready. #2672, #2617, #2613, #2586, #2580,
  #2555, #2516, #2430, #2429, #2424, #2420, #2362, #2360. No suite before the merge: #2360 and
  #2362 (code), #2613, #2430, #2429, #2424 and #2420 (planning files only). The other six had a
  green run by hand, by a stack or by the planning tests. The scripts are `count.py` and
  `classify.py` in `~/.cache/ghostshift/rietx/wp-2413/` (outside the repo, the Windows machine).
- **On this PR.** The draft's run 52262978479 ran `lint` and two jobs of 14 s and 3 s. Push and
  ready 2 s apart, twice: run 52263280907 was the push's, its event said draft, the API said not,
  and all nine fast jobs started. Run 52263962657 was the ready one, and Kernels 52263962676
  started its builds. A re-run of a push's stale run (52263959698) started the tests too. Each was
  cancelled once the tests had started. The third try is the push that carries this entry.
- The `scope` step's own script, run in Git Bash with a stub `gh`, gave the expected scope in
  eight cases, a failed API call among them (it runs the tests).
- *Tests* (Windows 11, `[dev]`, Python 3.12, merged with `origin/main` at `def28f0b0`): nine
  files that read the workflows, hooks and planning set, `-m "not slow"`, 355 passed and 2
  skipped. One test was added. Reader output unchanged.
  No full suite: only workflows, one test and one rulebook line changed.

*Settled by Claude* under GitHub's documentation and the sibling rule in `docs/rulings.md`: both
halves in `ci.yml`, and the API read in `kernels.yml`. The alternatives were the draft flag in the
concurrency group's key, a red `ci-ok` on every draft, and no draft guard. The `decision-check`
agent picked the same two. Its searches had shown it part of the change, so the check was not
fully blind. It asked that a ready event never be overruled by a lagging API answer, and that was
adopted.

*Review.* `/code-review high --fix` found nothing. It ran before the lagging-answer change, which
the eight cases cover.

*Gotchas.* A PR marked ready before this merges can still carry a draft's skipped `ci-ok` as
passed until its next run. Read its jobs, or re-run it.

*Next.* The stack trial still waits on a shift.

### 2026-12-22 (3rd session) — the slow suite moves behind the merge

Reviewers no longer run the whole slow suite before a merge. GitHub runs it on `main` within
hours of one, a release waits for it, and a session that changed the package runs it on its
own branch at the handover. `main` may now hold a slow-suite failure for about ten hours, which
it had already done four times.

*Done.* `slow-due.yml` starts the slow job after a merge, at most once in six hours.
`nightly.yml` takes a `scope`. `wp_claim.py status` says whether the slow suite is green on
`main`. The rule is in `/pr-review` steps 5 and 9, `/wp-handover` step 11, the steward skill
and `docs/RELEASING.md` step 4.

*The failure modes looked for, before building.*

- **A six-hour cron would not run every six hours.** The nightly's 06:00 UTC began between 11:10
  and 01:41 the next day over 14 days. So a merge starts the run, and the nightly is the
  backstop.
- **The runners are shared.** A CI job waited a median 3 min, 34 min at the 90th percentile,
  over the 120 successful CI runs before 14:00 UTC on 12-22. 2026-12-17 used 13 300 job-minutes. The new runs
  add about 2 200 (four slow runs, eight branch runs, an estimate). So a branch run is two jobs
  and not eight.
- **Nobody would see a red run.** GitHub mails nobody about a run a workflow started, and a
  dispatched run is not in its PR's check list (measured on #2464's commit `7de210a3`). So the
  status command prints it, and the PR body links it. That also means it cannot block a merge.
- **The release gate could hang on noise.** 17 of 22 slow reds were noise. Step 4 says what to
  re-run, and the maintainer may let a named test through.
- **A run that tested nothing could read as green.** So the six-hour check is its own workflow,
  and `nightly.yml` lists only runs that tested something.
- **A hanging test could read as green.** `/code-review high --fix` found this one: GitHub
  cancels a job at its time limit, and the status line skipped cancelled runs. It now names
  them under the older verdict.
- **The trigger was tried on the four slow failures** (#1356, #1391, #1707, #2161): each PR
  changed `src/rietx` outside the GUI, so each would have started a run.

*Tried.* `gh workflow run nightly.yml -f scope=branch` on this branch queued `full` and
`windows` and skipped the rest (run 51093729819, then cancelled). The six-hour query, run by
hand, counted the day's nightly.

*Not covered.* The reviewer's run was on a Mac or on Windows, and GitHub's is on Linux. A slow
row that fails on macOS alone now shows only in an author's own full run, or in the nightly's
`full_macos` option, which nothing starts. The Windows faults that came from repository scripts
start no branch run, and the nightly finds those as before.

*Next.* The first merge after this lands should start a run titled `nightly (slow)`. The stack
trial still waits on a shift.

### 2026-12-22 (2nd session) — what the nightly catches, and the load-sensitive tests

The nightly run is a working safety net, though a noisy one. Of its 34 red nights since
1 November, four were slow-suite failures that a merged change had caused, and each was found
by the next nightly. All four came from the maintainer's own PRs, which the reviewer's slow
gate never covers, so that gate would have stopped none of them. Five tests that failed on a
busy machine no longer read the machine's speed. The questions about dropping gates and checks
are now with the maintainer, with counts behind them.

*Done.*

- **Task 2, part C.** All 59 nightly runs from 2026-11-01 to 12-21, by their primary cause:

  | class | runs | causes |
  |---|---|---|
  | (i) a per-PR slow gate would have caught it | 4 | 11-03 `test_eval_skill` (#1356), 11-05 neutron widths (#1391), 11-20 alarm pin (#1707), 12-10 NAC termination golden (`46fbb4693`, landed with #2161) |
  | (ii) real, and nothing before a merge runs it | 11 | 11-01 a Le Bail NaN on Linux (fixed by #1292). The Windows fast suite on ten: a case-only rename (11-10, 11-11), path separators (11-22), line endings (11-28, 11-29 twice, 12-02, 12-03), the worktree remove hook (12-20, 12-21) |
  | (iii) infrastructure, or rounding another platform decides | 19 | no macOS runner 5, a lost or shut-down runner 4, the old 150 min cap 1, xdist 3.9.0 1, runner speed 5 (#1374's row 3, `test_report_cost`, the LM cancel row, whose cause is not recorded), rounding 3 (#1424's two-site row 2, fluorite's alarm pin 1) |

  A run with two causes sits in its more serious class. The full job, the only one that runs
  the slow suite, failed or was cancelled on 22 of 59 nights: 4 in (i), 1 real on Linux alone,
  and 17 noise. The noise includes two rounding rows inside (ii) runs, Cr₂WO₆ after #1890 and
  corundum's seed. On 7 nights it gave no verdict on the tests. The four in (i) were found 4-21 h after their merges
  and repaired 15-22 h after them. A fifth, #1046's si640c row, was fixed by #1334 before a
  nightly completed.
- **None of the five PRs had a slow gate to skip.** `/pr-review` step 9 covers outside PRs.
  These were WP branches. Where their entries say what ran, it was the fast selection or a few
  slow files.
- **Task 4.** (1) `count_site_assignments` summed every prefix from the start, cubic in the
  atoms. It now keeps a running sum: 3.9 s to 0.64 s, same integers, against the test's 15 s
  guard. (2) The two-runs event test reads a clock that ticks once per read and asserts exact
  durations. (3) `test_report_cost`'s listing row, red on two nightlies' macOS job, counts
  lines run. (4) The structure viewer's rows start once the canvas shows a drawing, under a 30 s
  guard. (5) The manual build's guard is 1800 s, where 300 s was 2.2 times its cost.
- **The indexing rows needed nothing.** `test_truth_rank_on_main[a-0]` was narrowed on 11-13
  (WP-2078) and #1374's row on 12-05 (#2047, #2049). The monoclinic recovery rows take under
  150 s of a 900 s budget on the Linux nightly. The acceptance budget guard skips, by design.
- **Task 3.** No shift has run a stack: no `stack/*` branch on origin, none in the logs to
  12-22. Nothing to judge yet.
- **Task 5.** The brief is with the maintainer (§ Decisions above).

*Measured.*

- Every other fast row asserting on elapsed time was timed serially (Windows, `[dev]`). The
  tightest is `test_a_six_decimal_approximation_of_thirds…`, 3.9 s against 30 s.
- How often a check changed anything: `docs/practice.md`, same section. The row-by-row tables
  are `blind_table.md` and `review_table.md` in `~/.cache/ghostshift/rietx/wp2413/checks/`
  (outside the repo, the Windows machine only). Two Sonnet agents counted them, and a dozen of
  their pointers were opened and held.

- *Tests* (Windows 11, `[dev]` plus playwright, Python 3.12, merged with `origin/main` at
  `f209fbdf8`, beside another session's full suite). `test_site_classes`, `test_audit_table`,
  `test_solve_engine` and `test_solve_entry`, `-m "not slow"`: 187 passed.
  `test_events_aggregator`, `test_report_cost`, `test_docs_consistency` and `test_portability`:
  123 passed, 1 skipped. `test_structure3d_browser` and `test_manual`: 74 passed. ruff clean,
  the reader output unchanged, no audit row changed. No test was added or removed. **The whole
  fast selection did not run here**, because of that other suite; CI runs it. The first run of
  the four site-class files under `-n 5` ended "no tests ran" with no reason printed; the same
  files split three ways gave the counts above.
- *Review.* `/code-review high --fix` found one fault and fixed it: #1108's slow failure was
  caught by a reviewer's targeted run and was credited to an author. D1's option (b) changed
  with it.

*Gotchas.*

- **The viewer's blank canvas was not reproduced.** Eight opens under 40 busy processes all
  drew. The cause is inferred: the first row looked four frames after opening. Hiding the
  canvas for 3 s showed the wait works, and a canvas that never draws still fails. If the row
  goes red again it is a page defect.
- The 11-20 and 11-21 reds share a test and not a cause: #1707, then fluorite's rounding.
- This worktree was deleted under the session at 01:05, probably by the previous session's
  exit. Nothing was lost, and `EnterWorktree` rebuilt it.

*Next.* (1) The maintainer's answer to D1 (D3 and D4 were ruled the same day, § Decisions). D1 decides whether D2 matters and what a stack's
gate runs. (2) The first shift that runs a stack logs its three numbers against the 2026-12-19
e9cebc baseline. It needs `gh workflow run` allowed on `stack/*` branches in `grant.py`, which
only the maintainer can change.

- **2026-12-22** — How teams that merge thousands of agent PRs test and merge is now on
  record, beside rietx's own numbers. The first measurement refutes half of the obvious fix.
  The whole slow test suite does catch real defects, so it should not simply move after
  merging. But the copy a reviewer runs before each merge has caught none in about 70 runs,
  while a moved `main` threw away at least 19 of them. A trial that merges ready PRs as one
  tested batch is now in the shift skill, and no shift has run it yet. Paused here at the
  maintainer's request. The WP was filed with the practice in `edab12bb0`, and working files
  are kept in `~/.cache/ghostshift/rietx/wp2413/` (outside the repo, this machine only).
  - **Task 2, the slow gate** (an Opus agent over every shift log and `git grep -i slow --
    docs/wp`; full tables in `wp2413-slow/report.md` there). About 70 reviewer slow gates are
    logged. Failures by class: a defect the change brought in, 0; a red already on `main`,
    about 25 (most the Mac two-site row of #1424); environment, about 13 (Windows
    covariance[16], a stale Jupyter kernel spec); a timeout under load, 8 or 9. Authors' own
    full runs did catch change-caused slow failures before their PRs were ready: #1881 (WP-2317
    R7, two rows fast missed), WP-2219's W hold (13 failures, reverted). A reviewer's targeted
    slow run, not a whole-suite gate, caught a third on an open outside PR: #1108 (a slow pin).
    At least four slow-tier reds reached `main` from PRs that skipped the slow tier (#1046,
    #1391, #1707, WP-2350's summary PR), found by the nightly or a later gate. A moved `main`
    voided at least 19 gates (25-53 min each on the Mac, 42-49 on Windows); #2264 with #2372
    took 6 runs for one valid gate. Part C is unfinished: the failed nightlies' job logs from
    11-22 to 12-21 are fetched to `wp2413-slow/logs/` and unread, and 11-01 to 11-21 were
    never fetched (`nightly_jobs.py` there resumes it).
  - **What it means for idea 4.** The slow tier earns its place, and the per-PR reviewer gate
    is not where it has earned it. The catches were two authors' runs before a PR was ready
    and one targeted run in review, and the misses were PRs that never ran it. The case
    to bring is "the author's slow run before opening, the nightly after merging, and the
    reviewer gate dropped or selected". Finish part C first, since it says how much the nightly catches alone.
  - **Load-sensitive tests, for task 4.** `test_site_classes.py::test_an_unplaceable_species_does_not_enumerate_the_others`
    (fast; 15 s budget read 18-24 s, 6 trips); `test_events_aggregator.py::test_a_rerun_into_one_path_is_two_runs_with_their_own_durations`
    (fast; wall-clock, 5 or more trips, in CI too); the indexing budget rows
    (`test_truth_rank_on_main[a-0]`, `test_1374_cases_monoclinic…`, the acceptance budget guard);
    `test_structure3d_browser`'s blank WebGL readback (10 or more); the manual build's 300 s
    fixture timeout. `test_watch_app`'s boot timeout was fixed by #1565 and has not tripped since.
  - **Task 3, stacks.** `/pr-review` step 9 already defines the stack. The gap is
    `claude-config/skills/ghostshift/SKILL.md` § 4, whose contributor runners each run the slow
    gate and whose lead merges one PR per CI run. A headless claude-config session was
    started on the brief kept at `~/.cache/ghostshift/rietx/wp2413/cc-brief-2.md`: a trial
    stack path (one slow gate and one CI run on the stacked tree, pushed as `stack/<date>-<n>`
    and dispatched with `gh workflow run ci.yml`, then `claim.py merge-pr N1 N2 ...` under one
    merge turn) and a multi-PR `merge-pr` with tests. It landed as claude-config `3f44751`
    (ghostshift tests 49 passed, 3 skipped; 5 new). No stack has run yet. Two gaps it
    reported: `grant.py` allows `gh workflow run` only in release shifts, so auto mode may
    refuse a stack's CI start (a permission rule, which only the maintainer can change), and
    nothing deletes `stack/*` branches after a merge. It also settled that a stack's gate
    completes each PR's verdict when `main` moved between review and stack, where § 4 said
    review again; that reading goes to the maintainer with the trial.
  - Next: finish part C; check the stack trial landed and arm it on the next shift; task 4
    starting with the two fast-tier wall-clock tests; then the brief for ideas 3 to 5.
