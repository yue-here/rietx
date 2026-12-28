# WP-2383 — trial_error's in-loop dedup reads its budget

Milestone: unscheduled · Status: ✅ 2026-12-28 — both dedups a cut unit meets stop with its budget, and Mike's two answers are built; finished units replay to their digests; PR #2465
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

*Answered 2026-12-22, revised 2026-12-28:* it can, through a small token (`engines._BudgetStop`) that asks the budget and remembers having said yes, because the caller must know whether the pass was cut. A read around the call would only move the cost: the ranking dedups the unit's harvest again, and an uncut list there is the whole pass a second time. With `keep` at the ranking's shortlist, the walk stops only where the rest cannot be ranked, so the list a cut unit returns is short and ranks the same.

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
- [x] Mike's two answers of 2026-12-22 on #1059: a unit whose last pass finished is complete, and `dichotomy`'s pass stays as it is, with a capped unit's cause read before it. *(2026-12-28.)*
- [x] A finished search that runs in-loop passes compared cell by cell, since `tests.unit_replay` holds none. *(2026-12-28.)*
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

- **2026-12-28** — PR #2465 brought up to main, with Mike's two answers built (a ghostshift runner, Windows desktop).

  An indexing search that runs out of time while it removes duplicate cells now stops within a few seconds, and a search that had in fact finished no longer calls itself unfinished. A search that finishes returns what it returned before.

  **Ruled by Mike**, #1059, 2026-12-22 13:15Z ("Yes to both"), <https://github.com/yue-here/rietx/issues/1059#issuecomment-7952300556>. This overturns call (1) of the entry below.
  1. `search_complete` is `True` when the last pass finished, though the budget ran out during it. `dedup_harvest` returns whether its walk was cut, since `budget.expired()` afterwards cannot tell. The loop's own `complete` is returned, so a trial table cut at its row cap stays `False`. The ranking takes `deduped=True` where the harvest is exactly the last pass's output, or it would walk the list again with nothing reading the unit's clock.
  2. `dichotomy`'s pass reads no budget, by his answer. Its time is in `engine_stats` as `<system>.seconds`. The defect he found beside it is fixed: a unit that stopped at `MAX_HARVEST` and passed its budget in that pass was told to raise `budget_seconds`. The cause is now read before the pass.

  **The same defect in `trial_error`, fixed with it.** Under his first answer a unit cut at its row cap can pass its budget in its last pass, and would have been filed under the clock. `engines.UnitSearch`, what the two loops now return, records whether the clock cut the unit where that happened. `svd` has no size cap.

  **Merged** main at `d28b1a59dc`. The seconds and digests below were read against `fab5fd156a`; no engine changed between the two. #2660 carries the `svd` completeness fix, so this branch's copy, its test and its release-note sentence are gone.

  **Measured** (Windows, Python 3.12, `[dev]`, one BLAS thread, CPU clock, loaded machine; both trees side by side). Bethanechol set F, manual mode, trial_error's monoclinic unit, with the budget made to expire at one fixed point of the work.

  | Budget runs out | main: CPU s past it | branch | Ranked list |
  |---|---|---|---|
  | in the pass over 9 506 raw cells | 20.8 | 6.8 | digest `2f10a085` both |
  | in scoring, 9 000 raw cells held | 22.8 | 10.0 | digest `2f10a085` both |

  The table below cut a later pass of the same unit, over 12 161 raw cells, on a Mac. Its harvest is the same on this main.

  **A finished search is unchanged, by three comparisons of main with the branch.**
  - `tests.unit_replay`: all 22 units give the same digest, candidate count and completeness. Each of them removes duplicates once, in the ranking, so none reaches the pass this WP changed. The next two do.
  - Set F's list searched as orthorhombic (trial_error, manual mode's limits) runs 11 passes and finishes in 45 CPU s. After every pass the kept cells are the same bits: metric, covariance, cell, line count, χ² and centring, in order. So is the final ranked list of 60 (digest `726715ecf06a`), complete on both.
  - Set F's monoclinic unit, the first 10 passes, up to 12 161 raw cells: the same digest of the kept cells after each.

  The monoclinic unit was also started with no limit, and **was stopped before its end** after more than two hours, at 54 passes on each tree. Only counts were read there, cells in and lattices kept, and they agree on all 54. The last pass took in 37 844, kept 13 485 and ran 240 s. That this unit's finished answer is unchanged is therefore inferred and not observed.

  **Gates** (Windows, Python 3.12, `[dev]`). On main at `d28b1a59dc` merged in: the fast indexing, extinction, audit, docs, name and portability files, 1 311 passed, 3 skipped. `tests/test_acceptance_indexing.py` 45 passed in 18 min on 6 workers, under the machine lock but with this session's fast tests beside it for the first part. CI's lint steps pass, Vale with 0 errors. On `fab5fd156a`: the 8 slow rows of `tests/test_indexing_engines.py` passed. The full fast suite was left to CI. Two tests are new here since the last entry and one is gone to main; none is a new skip. `tests.reader_output` is unchanged and `tests.audit_delta` lists no row, so no generality review was due.

  **Review.** `/code-review high --fix` found nothing. Each new assertion was seen to fail with its change undone.

  **Beside PR #2667** (WP-2007, open): both edit `engines.py`, in different places, and a trial merge is clean.

  **Not done.** The passes' own cost is WP-2415's. Whether `svd`'s cut *retry* leaves the unit complete is open with Mike in WP-2007.

  Next: nothing here. WP-2007's time-limit message was waiting for this PR.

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

  **Settled by Claude.** *(Call 1 was overturned by Mike and call 2 confirmed: the entry above.)* (1) A unit whose last dedup completes after its budget has expired reports itself incomplete, though nothing was left to search. The grounds are DESIGN-RULES Rule 5, *Convention*: every other read of the budget in these loops does the same. (2) dichotomy is left alone. Its harvest is capped at 20 000 leaves, and its one dedup of a capped harvest took 3.5 and 6.0 CPU s on the same list, inside the "seconds" the Goal asks for.

  **Gates.** `tests.unit_replay` on macOS arm64: all 22 units of its four datasets give the base tree's digest, candidate count and completeness. svd's 7 were replayed again on the final code, with the same result. `tests/test_acceptance_indexing.py` 45 passed (781 s wall, machine loaded). The fast selection, on `b35c343c4`: 19 243 passed, 590 skipped, 31 xfailed. This WP adds 2 tests in 3 cases, all passes, no new skip. They took 8.6 s and 5.0 s in that run. The longer runs two whole hexagonal svd units, and stays fast because no slow row asks what a cut unit claims. `/code-review high --fix` found one defect, fixed: `tests/repro_1376.py --trace` wrapped the name this branch renamed. The new tests count reads and lattices and time nothing. Each fails with its change undone.

  **Gotcha.** svd's finished unit on set F holds 471 candidates, so its in-loop dedup never ran on a public list. The test reaches it with a made harvest.

  **Not filed.** The in-loop dedups are 120 of that unit's 205 CPU seconds, because each base past 2 000 candidates dedups the whole harvest again from nothing. That is a speed question and no open WP owns it (WP-1520 fences dedup out).

  Next: nothing here; PR #2465 waits for its CI.

- **2026-12-17** — created, from WP-1924's close (a ghostshift runner). The note came from WP-2110, which is closed. No open WP owns trial_error's budget reads: WP-1520 owns its leaf cost, and WP-2007 fences engine changes out. Checked against the tree at `6c39c8298`: the dedup at `trial_error.py` line 472 still reads no budget. The 617 s figure is WP-2110's and was not re-run. Next: the first task, since a public list that shows the gap decides whether svd needs the same fix.
