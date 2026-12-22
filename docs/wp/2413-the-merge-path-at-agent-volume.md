# WP-2413 — the merge path at agent volume

Milestone: unscheduled · Status: 🔄 2026-12-22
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
`main` voids it. In the shift logs, every slow-suite failure found by keyword was a timeout
under load or a red already on `main`.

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
- [ ] Measure the slow gate: every slow-suite run in the shift logs and handover entries since
      2026-11-01, each failure classed as a defect the fast suite and CI missed, a timeout
      under load, or a red already on `main`; and how often a moved `main` voided a gate
- [ ] Batch merges as the default when two or more PRs are ready, with bisection on a red
      (`/pr-review` step 9; the ghostshift skill's merge section, as paste text)
- [ ] The tests that fail under load: each one, its count, and its cause fixed or its timing
      taken out of the assertion
- [ ] Ideas 3 to 5 to the maintainer, with task 2's numbers

## Non-goals

Cutting the CI matrix: CI is free on a public repository and its jobs run in parallel.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## Handover log

- **2026-12-22** — Filed with the practice recorded. Next: task 2, which decides how much of
  the slow gate ideas 3 and 4 may move.
