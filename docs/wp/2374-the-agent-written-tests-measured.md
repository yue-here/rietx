# WP-2374 — The agent-written tests, measured: can each fail, and whose number does it hold

Milestone: unscheduled · Status: 🔄 2026-12-16 — stage 1 approved by the maintainer; the cost check on one pull request is running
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
at least 30 code lines under `src/rietx` and at least one new test function
(`2374-measure/select_prs.py`). Every one is measured on a single evaluation tree,
`4e4e190eb`, through the lines `git blame` still gives to that pull request's commits. So one
coverage map serves all 30.

| Measurement | Read-out |
|---|---|
| Classify each new test by where its expected value comes from: `outside` (a paper, a certificate, another program, a measured file), `identity` (an exact identity, an analytic derivative against a difference, a round trip, a symmetry), `own_output` (pinned or stored from the code), `contract` (behaviour the specification states: a raise, a name, a refusal; no number the physics fixes) | The share of new tests in each class |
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
- [ ] The cost check: the whole of stage 1 on one pull request, with the measured machine time and agent tokens reported (approved 2026-12-16)
- [ ] The maintainer sets the two thresholds and approves the other 29 against the measured cost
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

- **2026-12-16** — in flight, written before a long background run so a lost session loses
  nothing. The 30 pull requests are chosen and kept in `2374-measure/prs.json` (merged
  2026-12-13 to 12-15, 6 922 owned lines, 1 526 fault sites: 594 arithmetic, 559 negations,
  249 comparisons, 124 small). The cost check runs on #2286, the most recent. Its 13 new
  tests, classified by the lead with no second judge: 0 `outside`, 0 `own_output`, 6
  `identity`, 7 `contract`. It edits one existing test, and the edit strengthens it. It pins
  no number the physics fixes, so the blind derivation has nothing to derive there. The
  coverage map (the fast suite with per-test recording, kernels off) was at 8 % after 8
  minutes, so about 100 minutes; it writes to the session scratchpad and is copied to
  `~/rietx-local-data/wp2374/` when it ends. `inject.py` is written and not yet run.
  Next: run it on #2286 and report the cost.
- **2026-12-16** — created. No open WP owns a measurement of the test suite itself: 2010 and
  its children validate features against outside measurements, and 2001's audit table covers
  heuristics in the source.
