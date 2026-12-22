# WP-2413 — the merge path at agent volume

Milestone: unscheduled · Status: 🔄 2026-12-22 — claimed by @yue-here; the nightly reds counted, five load-sensitive tests fixed, the brief for ideas 3 to 5 next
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
- [ ] Ideas 3 to 5 to the maintainer, with task 2's numbers

## Non-goals

Cutting the CI matrix: CI is free on a public repository and its jobs run in parallel.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## Handover log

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
    full runs did catch change-caused slow failures before their PRs opened: #1881 (WP-2317
    R7, two rows fast missed), WP-2219's W hold (13 failures, reverted), #1108 (a slow pin).
    At least four slow-tier reds reached `main` from PRs that skipped the slow tier (#1046,
    #1391, #1707, WP-2350's summary PR), found by the nightly or a later gate. A moved `main`
    voided at least 19 gates (25-53 min each on the Mac, 42-49 on Windows); #2264 with #2372
    took 6 runs for one valid gate. Part C is unfinished: the failed nightlies' job logs from
    11-22 to 12-21 are fetched to `wp2413-slow/logs/` and unread, and 11-01 to 11-21 were
    never fetched (`nightly_jobs.py` there resumes it).
  - **What it means for idea 4.** The slow tier earns its place, and the per-PR reviewer gate
    is not where it has earned it. The catches were authors' runs before a PR opened, and
    the misses were PRs that never ran it. The case to bring is "the author's slow run before
    opening, the nightly after merging, and the reviewer gate dropped or selected". Finish
    part C first, since it says how much the nightly catches alone.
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
