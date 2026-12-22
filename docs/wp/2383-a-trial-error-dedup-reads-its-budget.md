# WP-2383 — trial_error's in-loop dedup reads its budget

Milestone: unscheduled · Status: 🔄 2026-12-22 — claimed by @yue-here
Track: A long run is not one fit
Depends on: —
Priority: P3 2026-12-17 — a unit overruns its own budget by one dedup (17 s on 600 s, 3 %), inside the run's slice; cost only, with no wrong answer and no user at the wall

## Goal

A trial_error unit stops within seconds of its budget even when one base's dedup is long, and a finished search returns the same bits as before.

## Context

**Source.** WP-1924's close (2026-12-17), from a note WP-2110 left there on 2026-11-16. WP-2110 closed on 2026-12-05, and no open WP owns trial_error's budget reads.

**The measurement** (WP-2110, Linux x86-64 workstation, `--cpu-clock`). On bethanechol set F in manual mode, a trial_error unit on a 600 s CPU budget read 617 s. Its in-loop dedup ran on every base, on up to 17 000 raw candidates, and kept 4 980 distinct ones. That step reads no budget, so one base's dedup is a stretch the per-solution read cannot cut. WP-2110's `MAX_SEEN` bounds `seen`, the set of solution keys, and does not bound `found`.

**The seam** (checked at `6c39c8298`). `src/rietx/indexing/trial_error.py`, the base loop near line 433:

- `budget.expired()` is read once per base and once per solution, before each `_score` (WP-1924, 2026-10-31).
- After each base, `if len(found) > 2000: found = dedup_candidates(found)` runs with no budget read and no token.
- `engines.dedup_groups(cands, *, cancel=None, keep=0)` already ends its walk once `cancel` is set and `keep` candidates are walked (WP-1924). `dedup_candidates` is its first column. WP-1924 passed the token to dichotomy's between-system dedup and to every engine's final `rank_candidates`, and left the in-loop dedups of svd and trial_error alone because they hold a unit `Budget`, not the token.

**What a fix must keep.** A finished search replays to its digests (`python -m tests.unit_replay`, WP-1519's harness, digests per platform). A dedup cut short must return a list the caller can still rank, and the unit must report itself incomplete, as the other cut returns do (`return found, _unit_stats(...), False`). Whether `Budget` can stand in for `cancel` in `dedup_groups`, or the loop reads the budget around the call, is this WP's first question.

*Answered 2026-12-22:* it can, and it should. `Budget` gained the `__bool__` only its subclass `Deadline` had, which every `cancel=` reader asks. A read around the call would only move the cost: the ranking dedups the unit's harvest again, and an uncut list there is the whole pass a second time. With `keep` at the ranking's shortlist, the walk stops only where the rest cannot be ranked, so the list a cut unit returns is short and ranks the same.

**Siblings.** svd's in-loop dedup is the same shape. Check it with the same probe before deciding the fix covers trial_error alone.

## Non-goals

- trial_error's memory (WP-2110, closed: `MAX_SEEN`).
- The leaf cost of `_score` (WP-1520).
- The per-unit share of a declared ceiling (#1374, built in #1700).

## Tasks

- [x] Reproduce the overrun on a public list: a unit whose `found` passes 2000 within one base, on a budget short enough that the dedup crosses it. Record the longest gap between budget reads, CPU-clocked. *(2026-12-22: 24.6 CPU s on bethanechol set F.)*
- [x] Read the budget inside or around the in-loop dedup; a cut dedup returns a rankable list and the unit reports incomplete. Finished units replay to their digests. *(2026-12-22: inside it, `engines.dedup_harvest`.)*
- [x] The same check on svd's in-loop dedup; fix it in the same change if it shows the gap. *(2026-12-22: set F's finished svd unit holds 471 candidates, so the pass never ran there; fixed all the same, since the code is the same.)*
- [x] Tests: a unit cut inside its dedup stops within one dedup step of its budget, with the margin stated (a pass margin under 10× is a load sensor, `tests/CLAUDE.md` § Budgets in tests). *(2026-12-22: counted, not timed, 54 lattices against 2 010.)*
- [x] The ranking's own dedup, met by a unit cut while scoring, takes the same stop (found here).
- [x] Skill: none expected, since the change only makes a stop arrive sooner. *(None added.)*

## Acceptance

```sh
.venv/bin/python -m tests.unit_replay
.venv/bin/python -m pytest tests/test_indexing_engines.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1924 (the budget reads and `dedup_groups(cancel=, keep=)`), WP-2110 (the measurement, `MAX_SEEN`), WP-1519 (the replay harness).

## Handover log

- **2026-12-17** — created, from WP-1924's close (a ghostshift runner). The note came from WP-2110, which is closed. No open WP owns trial_error's budget reads: WP-1520 owns its leaf cost, and WP-2007 fences engine changes out. Checked against the tree at `6c39c8298`: the dedup at `trial_error.py` line 472 still reads no budget. The 617 s figure is WP-2110's and was not re-run. Next: the first task, since a public list that shows the gap decides whether svd needs the same fix.
