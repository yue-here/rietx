# WP-2383 — trial_error's in-loop dedup reads its budget

Milestone: unscheduled · Status: ✅ 2026-12-22 — both dedups a cut unit meets stop with its budget; finished units replay to their digests; PR #2465
Track: A long run is not one fit
Depends on: —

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

- **2026-12-22** — closed, PR #2465 (a ghostshift runner). It was built on PR #2242, which has since merged.

  An indexing unit with a time budget now ends within a few seconds of it. Before, the removal of duplicate cells inside the search read no clock. On a public list it ran 14 seconds past a 173-second budget, and on a longer list it would run further. Stopping it early costs nothing in the answer: the ranked cells are the same ones the full pass gives. A finished search is unchanged.

  **Measured** (macOS arm64, Python 3.12, `[dev]`, one BLAS thread, CPU clock, machine loaded). The case is bethanechol set F, manual mode, trial_error's monoclinic unit (`tests/data/bethanechol_indexing.json`, a published list).

  | Budget falls | Before | After | Ranked list |
  |---|---|---|---|
  | in the in-loop dedup (173 s) | unit 186.7 s, total 190.0 s | unit 173.0 s, total 173.9 s | digest `1f0b3401` both |
  | in scoring, 12 047 raw candidates held | 14.7 s in the ranking after the cut | 2.5 s | digest `1f0b3401` both |

  The longest gap between two budget reads was 24.6 s, one dedup of 12 161 raw candidates to 2 309 lattices. After the change it was 4.4 s. It is what the walk owes before it may stop: every candidate's reduction, then the leading line count, which breaks its ties on volume. On the saved 12 161-candidate harvest a budget already expired still costs 2.1 s of 25.3 s.

  **Done.** `engines.dedup_harvest` is the in-loop call for trial_error and svd: `dedup_candidates` with the unit's `Budget` as its token and the ranking's shortlist as `keep`. `Budget` answers `bool()`, moved up from `Deadline`. Each loop reads the budget again after the call and returns incomplete. `rank_candidates` gets the stop where the unit's own clock cut it. Without that the cost moved from the loop to the ranking, the table's second row.

  **Found on the way, fixed here.** svd read `search_complete = True` when its budget expired before the last volume step's second round: 450 of 460 trials on a synthetic hexagonal list. `_search_system`'s docstring says a ladder the budget cut reports False. It broke out of the round where every other read returns.

  **Settled by Claude.** (1) A unit whose last dedup completes after its budget has expired reports itself incomplete, though nothing was left to search. The grounds are DESIGN-RULES Rule 5, *Convention*: every other read of the budget in these loops does the same. (2) dichotomy is left alone. Its harvest is capped at 20 000 leaves, and its one dedup of a capped harvest took 3.5 and 6.0 CPU s on the same list, inside the "seconds" the Goal asks for.

  **Gates.** `tests.unit_replay` on macOS arm64: all 22 units of its four datasets give the base tree's digest, candidate count and completeness. svd's 7 were replayed again on the final code, with the same result. `tests/test_acceptance_indexing.py` 45 passed (781 s wall, machine loaded). The fast selection, on `b35c343c4`: 19 243 passed, 590 skipped, 31 xfailed. This WP adds 2 tests in 3 cases, all passes, no new skip. They took 8.6 s and 5.0 s in that run. The longer runs two whole hexagonal svd units, and stays fast because no slow row asks what a cut unit claims. `/code-review high --fix` found one defect, fixed: `tests/repro_1376.py --trace` wrapped the name this branch renamed. The new tests count reads and lattices and time nothing. Each fails with its change undone.

  **Gotcha.** svd's finished unit on set F holds 471 candidates, so its in-loop dedup never ran on a public list. The test reaches it with a made harvest.

  **Not filed.** The in-loop dedups are 120 of that unit's 205 CPU seconds, because each base past 2 000 candidates dedups the whole harvest again from nothing. That is a speed question and no open WP owns it (WP-1520 fences dedup out).

  Next: nothing here; PR #2465 waits for its CI.

- **2026-12-17** — created, from WP-1924's close (a ghostshift runner). The note came from WP-2110, which is closed. No open WP owns trial_error's budget reads: WP-1520 owns its leaf cost, and WP-2007 fences engine changes out. Checked against the tree at `6c39c8298`: the dedup at `trial_error.py` line 472 still reads no budget. The 617 s figure is WP-2110's and was not re-run. Next: the first task, since a public list that shows the gap decides whether svd needs the same fix.
