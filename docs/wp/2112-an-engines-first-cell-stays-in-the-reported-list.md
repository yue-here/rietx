# WP-2112 — an engine's first cell stays in the reported list

Milestone: unscheduled · Status: 🔄 2026-12-23 — tasks 3-6 merged (PR #2133); whether task 2's close condition is met is Mike's call
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-11-05 — a ranking defect on one synthetic list, seen before WP-2079 and WP-2082 changed the ranking key and not re-run; a caller's workaround is a larger `max_candidates`

## Goal

A cell that one engine ranks first is not dropped from `IndexingResult.candidates` by the reported
cap of 12, or the measurement says it no longer is. Either way the list a reader inspects when the
gate abstains holds what the engines actually offered.

## Context

**Source.** Issue #1375, carried from #780. Reported there on 2026-10-14 and not re-run since. WP-1924
recorded it and closes without owning it (PR #1373), and WP-2110 (PR #1427) names it a non-goal.

**The report.** The list is devitrite, Na₂Ca₃Si₆O₁₆ (COD 1535730, P-1, 699 Å³, Cu Kα 6-30°, 48 lines),
synthetic from the published cell. svd ranks the true cell first among its own candidates. After
consensus merges all three engines' candidates, that cell is not among the 12 that `max_candidates`
reports. The reporter's simulation called this "built, not reported" at a 300 s ceiling with the
default 30 s slice.

**Why it matters.** A cell with a single finder is floored at `low` by `grade` (`MIN_AGREEMENT`, 2). It
still belongs in the reported list. `indexing/CLAUDE.md` names this shape: a cap applied above the layer
that ranks is a ranking (WP-1046).

**The seam, read at `541f0daf7`.** `consensus.consensus` calls `rank_candidates` with
`max_candidates=reported` and `shortlist=None`, so every merged lattice is scored. `rank_candidates`
(`engines.py`) sorts on `(not corroborated(c), -borda)` and returns `(scored + unscored)[:max_candidates]`.
So every corroborated cell stands above every single-finder cell, whatever its panel score. A list with
12 or more corroborated cells reports no single-finder cell at all. The `INDEX_CANDIDATES_TRUNCATED`
diagnostic says a list was cut. It does not say whose first choice went.

**What moved since the report.** WP-2079 and WP-2082 changed how agreement is counted in the ranking key
and the grade (#1308). So the first task is the re-run. The COD cell is not in the tree, and the list is
built with `tests.test_indexing_engines.synthetic_peaks`.

**Tier.** A reserved seat per engine would be a new rule of rietx's own: tier 3, new judgement, with the
known-cell corpus as its family and each row's truth as its reference. Nothing has measured its cost.

**The cap's neighbours** (inherited 2026-11-16 from [2007](2007-indexing-codes-constants-and-gates.md),
PR #1591; folded here 2026-12-09). WP-2007's clash K5 (`docs/wp/2007-batch/clashes.md`) measured a
default `quick` run on qarr corundum listing 12 candidates and validating and checking only 4.
`consensus.checked_indices` checks the top `CONSENSUS_CHECK_TOP` (3) plus every candidate that every
engine found, so the rest of the twelve are never validated or enumerated. A reserved seat would change what K5 reads.
The proposed tiers of `DEFAULT_MAX_CANDIDATES`, `ENGINE_POOL_MULTIPLE` and `CONSENSUS_CHECK_TOP` are in
that batch's `judgements.json`.

## Non-goals

- How a ceiling shares among units: that question is with the maintainer in issue 1374, which has no WP yet.
- trial_error's memory: WP-2110.
- Raising the default of 12. That moves what every reader sees for one list's sake.

## Tasks

- [x] Re-run devitrite on current main with the published cell, at a 300 s ceiling with the 30 s slice, and record each engine's rank 1 and the reported list. (2026-11-08: reported, rank 1 of 1, but trial_error and dichotomy built no candidate, so the merged list held one cell and the cap of 12 never filled; the re-run could not see the defect. Numbers in the handover entry.)
- [ ] Re-run devitrite with enough budget for all three engines to build their lists: `preset="full"`, or a `total_budget_seconds` well over the first re-run's 271 s wall. Record each engine's rank 1 and the reported list. Close this WP only if the true cell is in the reported list once the cap of 12 is full; a one-cell list proves nothing. (2026-12-08, run twice at `preset="full"`. At the default 30 s per unit nothing changed from task 1. At 240 s per unit trial_error found the true cell too, so it was reported at rank 1 with two finders, but dichotomy still built nothing and only 4 lattices were merged. The cap never filled, so the close condition is unmet. Numbers in the handover entry.)
- [x] If it is still dropped: measure how often an engine's rank 1 falls outside the reported 12 on the known-cell corpus (`tests/test_acceptance_indexing.py`'s lists and `tests.bethanechol_benchmark`'s). (2026-12-09: often, and never the truth. Each engine has one rank 1 per system it searched. Acceptance suite: the cap filled in 9 of 25 final merges, and 11 rank-1 cells went in 5 of them (8 single-finder). Bethanechol: the cap filled in all 20 runs, and 61 rank-1 cells went (50 single-finder). No dropped cell was a published lattice. Numbers in the handover entry.)
- [x] Decide between a seat per engine, and a sentence in `INDEX_CANDIDATES_TRUNCATED` naming the engine whose first choice went. The second changes no answer. (2026-12-09: the sentence, settled by Claude under the 2026-11-22 delegation for diagnostic text, with the blind `decision-check` agreeing (a lean). It names the `engine:system` unit, because an engine has one rank 1 per system. Built in `engines.candidates_truncated_diagnostic` and `consensus.consensus`. The reasons are in the handover entry.)
- [x] Tests: a synthetic list that fills the cap with corroborated cells, with the single finder's rank 1 asserted in the list or named in the diagnostic. *Next (2026-12-08): run before tasks 3-4, which run only if this test shows the drop.* (2026-12-09: it shows the drop. `test_an_engines_first_cell_is_reported_or_named_when_the_cap_fills` in `tests/test_indexing_consensus.py`, a strict xfail with `raises=AssertionError` naming this WP: 19 cubic lattices, the truth to svd alone and ranked first by the panel, 18 to two engines; the 12 reported are all corroborated and the diagnostic does not name svd. So tasks 3-4 apply. Once task 4 landed, the xfail came off and it tests the new clause.)
- [x] Skill: the `INDEX_CANDIDATES_TRUNCATED` row if its text changes, or "none" if the re-run closes this. (2026-12-09: the row names the new clause and `where`; both committed copies re-synced.)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_acceptance_indexing.py
.venv/bin/python -m tests.bethanechol_benchmark        # alone, about an hour, only if the order changes
```

## References

- Issues #1375 and #780 (the reporter's 2026-10-14 table); WP-1046; WP-1924; WP-2079; WP-2082.

## Handover log

- **2026-12-23** — PR #2133 merged as `dcf75c37b`. When the reported list of 12 is full,
  `INDEX_CANDIDATES_TRUNCATED` now names each engine and crystal system whose own first cell was
  left out. No answer changes. Entry from the 2026-12-23 merge round, docs only.
  - *Open, and Mike's to answer:* whether the synthetic list that fills the cap meets task 2's
    close condition of 2026-11-13. Indexing calls are his since 2026-12-15
    ([rulings.md](../rulings.md) § Triggers), so the "maintainer" of the entries below is now
    Mike. Issue #1375 stays open until he answers. The review asked him on the PR.
  - *Checked at the review* (Windows 11, `[dev]`): `tests/test_acceptance_indexing.py` 45 passed.
  - *Follow-up, wording:* the skill row's "the last clause names the second kind" does not say
    whether it means the row or the message. "The sentences that begin 'The first cell' name the
    second kind" does. "The cap cuts cells one engine found alone first" also reads two ways.
  - *Next:* Mike's answer. If yes, tick task 2, close this WP and #1375.

- **2026-12-10** — a CI fix on PR #2133, nothing else changed. CI's lint step "Rulebook size limits" failed on `644c9ed35`: the line this WP added to `src/rietx/indexing/CLAUDE.md` took the file to 25159 B, over the base's budget of 24935 B. The line now keeps only the rule, that a unit's lost rank 1 is named and never seated (WP-2112), and the file is 24933 B. Its reasons moved out: a seat would outrank the corroboration key, and the corpus gave no truth to rescue. Both are in the entry below and in the PR body.
  - *Gates, local `.venv`, CPython 3.12, macOS arm64, against `origin/main` `bf3f21d2d`:* `tests.rulebook_limits`, `skill_caps`, `skill_surface`, `audit_delta`, `code_references --delta` and `reader_output --cap` all exit 0. `tests/test_rulebook_limits.py`: 7 passed. `tests/test_docs_consistency.py`: 64 passed, 1 skipped. ruff and `ruff format --check examples/tutorials`: clean. Vale (CI's lint steps): 0 errors. The suites were not rerun: the change is prose in a rulebook.
  - Next: unchanged from the entry below. It waits on the maintainer's answer on task 2.

- **2026-12-09** — tasks 3 to 6 are done; a ghostshift runner, PR #2133. A list filled by cells two engines found does cut a cell one engine ranked first and found alone. A synthetic list shows it in a second, and on the known-cell corpus it happens often. It never cut a true cell there: none of the 72 first cells that went was a published lattice. So the package keeps its ranking, and the truncation diagnostic now names each engine and crystal system whose own first cell is left out, and says whether that engine was its only finder. No answer changes. Task 2 stays open: devitrite never fills the cap, and whether the synthetic row meets the maintainer's 2026-11-13 close condition is his call.
  - *Done.* Task 5: `test_an_engines_first_cell_is_reported_or_named_when_the_cap_fills` (`tests/test_indexing_consensus.py`). A wide cubic dichotomy pass gives 19 lattices. The truth goes to svd alone and the other 18 to two engines. It landed as a strict xfail (`raises=AssertionError`) showing the drop. A trial edit naming svd in the message turned it `XPASS(strict)`, and it is now a plain test of the new clause. Two positive arms: the panel ranks the truth first at equal agreement, and a cap with room reports it. Task 4: `candidates_truncated_diagnostic(..., unreported_firsts=)` gains the clause, and its labels join `where` after the pool labels. `consensus` maps each unit's first cell to its merged lattice through `_merged_groups` and `_unit_first_cells`. Task 6: the help entry, the skill row (both committed copies) and `indexing/CLAUDE.md` ("named, never seated"). Inherited folded into Context. `CONSENSUS_CHECK_TOP` is 3, and the checked set adds every candidate that every engine found, not every corroborated one (the check below caught my first wording).
  - *Measured, task 3.* Tree `403444d17` plus this branch's test-only commits; worktree `.venv`, CPython 3.12, `[dev]`, macOS arm64. A scratch spy wrapped `consensus` (the merge wrapper repeats `merge_engine_candidates` verbatim; no answer changed). For each final merge it recorded each (engine × system) unit's rank-1 cell and whether its merged lattice was reported.
    - `tests/test_acceptance_indexing.py`: 45 passed, 1242.91 s, alone (load average 4.1-6.0), 09:29Z-09:49Z. 25 final merges; the cap filled in 9. In 5 of them 11 unit first cells went: 8 found by one engine, 3 by all three (a hexagonal cell on a certified cubic pattern, displaced by other corroborated cells). No engine's first-listed cell went. Every cell that went was off the dataset's system.
    - `tests.bethanechol_benchmark`, the whole protocol, alone, 09:49Z-10:50Z, global −5 over 20 runs. The cap filled in all 20 runs (158-521 lattices merged). 61 unit first cells went, 50 found by one engine. Every one of the ten manual runs lost dichotomy's monoclinic first cell, at 800-825 Å³. None of the 61 lies within 3 % of 1, 2, ½ or 4 times the published volume, 1037 Å³.
  - *Decision (task 4), settled by Claude* under the 2026-11-22 delegation for diagnostic text, with a blind check. Options: (A) a seat per engine; (B) name the unit in `INDEX_CANDIDATES_TRUNCATED`; (C, the checker's) do nothing. My pick, written down before the check returned: B. The `decision-check` agent picked B too (a lean): A outranks WP-1046's corroboration key, a seated cell below rank 3 would go unvalidated and unchecked, and no case on hand needed one. C against B is a judgement: the count alone cannot show that a whole tier of cells was cut. Naming the unit rather than "the engine" follows from the scheduler: an engine has one rank 1 per system. Choosing A would have gone to the maintainer (tier 3).
  - *Review.* A read-only Opus pass replaced `/code-review`, which in a runner edits the main checkout. It found nothing that changes an answer, and four findings. A `KeyError` when a hand-built unit's first cell fails reduction: fixed, with a test arm that raises without the fix (checked by a reverted trial). A pinned "19": now `len(found)`. `where`'s two meanings: documented. Joining the last label with "and": declined, since the pool clause joins with commas.
  - *Gates on the merged tree* `33ba82c31` (`origin/main` `88b5628b4` merged in; the canary and a first fast run were on `f4cd20112`, before main moved). They ran on a Linux x86-64 workstation (WSL2), because both Mac test slots were held for hours by another session: a detached tree, a CPython 3.12 `[dev]` venv through PYTHONPATH. Canary at `f4cd20112` (the touched file plus audit_table, help, skill_cli, docs_consistency; `-n 4`): 205 passed, 1 skipped, 34 s, 4 cores, 191 % CPU, 1.63 of 5 GB. Fast suite at `f4cd20112` (`-m "not slow" -n 8`): 17595 passed, 323 skipped, 31 xfailed, 825.78 s. On the merged tree: `tests/test_acceptance_indexing.py` (`-m "" -n 8`) 45 passed in 512.41 s; the fast suite 17598 passed, 323 skipped, 31 xfailed in 375.81 s. The 3 passes over the first run are main's new tests; this branch adds 1. The one added test costs 1.12 s (`tests.added_test_times` on that run's junit). ruff clean. Vale (CI's lint steps, 3.24.0, from the tree's top level): 0 errors.
  - *Not run.* The full suite: the change moves no measured number. `tests.reader_output`: exit 0 against `88b5628b4`, because its fixtures do not reach a truncated list; the new clause is reader output all the same, shown before and after in the PR's "What a reader receives".
  - *Generality.* No judge dispatched: `_audit.py` is untouched, and the clause is a report with no threshold, ordering or action.
  - *Gotchas.* In a runner tree, git verbs that move HEAD or commit pass only as `(cd <tree> && git …)`; `git -C` is refused for them. A strict xfail needs `raises=AssertionError`, or a `NameError` in the test reads as the expected failure. The spy and its logs are in the runner's scratch directory: `wp2112_spy.py` and `spylog/`.
  - Next: the maintainer's answer on task 2. If the synthetic filled-cap row meets his close condition, close the WP and #1375. If he wants a real list that fills the cap, bethanechol fills it in every run and its first cells are named now. If he wants seats after all, that is a tier-3 rule and a new WP.
  - **Design rules**
    - Rule 1 (Decisions): conforms. Indexing stays kind 2, ranked and never picked. The cut cell is named, not seated.
    - Rule 2 (Verification): conforms. The test has positive arms and a reverted-trial check; the corpus count is a measurement, not a pin.
    - Rule 3 (Feedback teaches): conforms. The help entry and the skill row say what the clause means; neither carries a rule drawn from rietx's own runs.
    - Rule 4, new output: conforms. The clause names the unit, and the existing suggestion gives the next call.
    - Rule 5, Convention: conforms. Same `engine:system` labels and `where` field as the pool clause.
    - Rule 5, Intent: conforms. A reader of an abstaining list learns which engine's first choice is missing and where to look.
- **2026-12-08 (second)** — the WP stays open, and task 5's synthetic test comes next. Settled
  by Claude under the maintainer's 2026-11-13 ruling to keep it open, and under
  `src/rietx/indexing/CLAUDE.md`'s WP-1046 rule that a cap applied above the layer that ranks
  is a ranking. Checked blind by the `decision-check` agent, which agreed (a lean). The seam
  still drops a single finder's cell by construction, and a synthetic list of 12 corroborated
  cells shows it in seconds; task 3's corpus count costs the acceptance suite and the
  hour-long benchmark. Tasks 3-4 run only if that test shows the drop. Alternatives weighed:
  close the WP, which reads the maintainer's close condition as unreachable and so goes to
  him; or run task 3 first. Recorded by the rulings PR (ghostshift runner); nothing built.

- **2026-12-08** — task 2 run twice, with the close condition unmet; a ghostshift runner, PR #2098. Devitrite's true cell is now reported first, and two engines found it. At the default 30 s per engine and system nothing changed from task 1: svd found the truth alone, and the other two engines built nothing. At 240 s per unit trial_error found the truth too, so the merged cell has two finders and grades `medium`. Dichotomy still built nothing. Only 4 lattices were merged, so the cap of 12 never filled and the drop the issue describes could not arise. The seam is unchanged: a list with 12 or more cells found by two engines would still report no cell found by one. Nothing in the package changed.
  - *Measured, run 1.* Tree `b4c19b945` (origin/main, plus this WP's claim commit). Worktree `.venv`, CPython 3.12, `[dev]`, macOS arm64, 10 cores. The list as task 1 built it: 57 lines, 8.95-30.01°. `index_pattern(peaks, preset="full")`, so `budget_seconds` 30 s, no ceiling, no validation. Wall 263 s. Load average 12.7 at start, 3.0 at end, with other runners' suites beside it. svd: one candidate, the truth. trial_error and dichotomy: no candidate. Cut by the 30 s slice: dichotomy monoclinic and triclinic; trial_error orthorhombic, monoclinic and triclinic; svd orthorhombic. Reported: the truth alone, `found_by=['svd']`. Budget-limited, so inconclusive.
  - *Measured, run 2.* Same tree and list, `SearchSpec(budget_seconds=240.0)` with `preset="full"`. Wall 1261 s. Load average 2.7 at start, 3.1 at end. svd: one candidate, the truth (V 699.29 Å³). trial_error: 4 candidates. Its rank 1 is a monoclinic P cell of V 5782 Å³, 8.3 times the truth. Its rank 2 is the truth. Its ranks 3 and 4 are triclinic cells of V 1398.6 Å³, twice the truth. dichotomy: no candidate, monoclinic and triclinic cut at 240 s. Merged: 4 lattices, 1 with two finders. Reported, in order: the truth (`svd`, `trial_error`, `medium`), the two doubled cells (`low`), the monoclinic cell (`low`). Each engine's rank 1 is in the reported list. `INDEX_CANDIDATES_TRUNCATED` did not fire.
  - *Gotchas.* `import rietx.indexing.consensus` binds the function, which the package re-exports under the module's name. A spy needs `importlib.import_module("rietx.indexing.consensus")`. The probe was scratch: it wrapped `consensus`, recorded each engine's list, and ran a second consensus with `max_candidates` lifted to read the whole merged order.
  - *Not done.* Tasks 3-6 stay conditional. No engine code changed, so the indexing acceptance suite was not run.
  - *Question for the maintainer.* His 2026-11-13 ruling keeps this WP open for a run with the cap full. Devitrite does not fill it: the most any run merged is 4 lattices, after 21 minutes. Two readings remain. (a) Close: the reported symptom is gone, the true cell now has two finders, and every engine's rank 1 is reported. (b) Keep open for task 3's corpus count, which asks whether any list on hand fills the cap and drops an engine's rank 1. That costs the acceptance suite plus the hour-long bethanechol benchmark. Choosing (a) reads his ruling's "filled-cap run" as unreachable on this list, which is his to say.
  - Next: the maintainer's answer. On (b), run task 3 first, because it decides whether tasks 4-6 are needed at all.

- **2026-11-08** — task 1's re-run recorded, PR #1470; the WP stays open for the filled-cap run (the maintainer's ruling, 2026-11-13). On current main, devitrite's true cell is
  in the reported list: svd builds it and ranks it first, and the merged list reports it at rank 1.
  It is the only candidate, so the cap of 12 never bites, and it grades `low` because one engine
  found it. The symptom is absent on this list, but the case that drops a cell never arose: the drop needs other engines to fill the cap of 12 with cells two engines agree on, and trial_error and dichotomy built nothing before the ceiling. So this run does not show that WP-2079 and WP-2082 changed the outcome. Nothing in the package changed. The seam
  the Context describes is unchanged: a corroborated cell still ranks above every single-finder
  cell (WP-1046's key), so a list with 12 or more corroborated cells would still report no
  single-finder cell. This run built no such list, so it says nothing either way.
  - *Measured.* Tree `63d7c120a` (origin/main; this branch differs only in this file and the WP
    index). `.venv` built in this worktree, CPython 3.12, `[dev]`, macOS arm64, 10 cores, load
    average 4.6 at start. The list is `tests.test_indexing_engines.synthetic_peaks` with
    `sg="P -1"`, the COD 1535730 cell (Ihara 1984: 10.123, 10.569, 7.117 Å, 109.71°, 98.24°,
    78.15°) and `two_theta_max=30.0` at Cu Kα1: **57 lines**, 8.95-30.01°. The issue's list had 48
    lines, and how its author thinned it is not recorded. The call was
    `index_pattern(peaks, spec=SearchSpec(total_budget_seconds=300.0))`, so `budget_seconds` 30 s,
    `max_candidates` 12, preset `custom`, no profile validation. A spy on `consensus` recorded each
    engine's own list. Wall 271 s.
  - *Each engine's rank 1.* svd: the true lattice (V 699.29 Å³), its only candidate; its
    triclinic unit completed and its orthorhombic and monoclinic units were cut by the slice.
    trial_error: no candidate, every system from orthorhombic down cut. dichotomy: no candidate,
    orthorhombic complete, monoclinic and triclinic cut.
  - *The reported list.* One candidate, triclinic P, V 699.29 Å³, `found_by=['svd']`, grade `low`.
    `INDEX_CANDIDATES_TRUNCATED` did not fire, because one lattice was merged. The diagnostics were
    `INDEX_SEARCH_INCOMPLETE` (7), `INDEX_ABSTAINED`, `INDEX_NOT_VALIDATED`,
    `INDEX_SHIFT_FROM_PAIRS`, `INDEX_CELL_SYSTEMATIC_UNQUANTIFIED`, `PEAK_POSITION_PRECISION`.
  - *Gotcha.* `synthetic_peaks` keys its defaults by system, and `CASES` has no `"triclinic"` row.
    Pass `"monoclinic"` with `sg=` and `cell=` overriding both.
  - *Not done.* Tasks 3-5 stay conditional on a filled-cap run showing the drop. No follow-up issue was filed.
  - Next: task 2, re-run devitrite with `preset="full"` or a `total_budget_seconds` well over 271 s so that all three engines build their lists. Close only if the true cell is in the reported list once the cap is full. If it is dropped, tasks 3-5 apply.

- **2026-11-05** — created, from the 2026-11-05 issue triage (issue #1375). Checked against the tree at `541f0daf7`: read the seam above, and did not re-run the list, whose cell is not in the tree; no open WP owns it: WP-1924 closes without it in PR #1373, WP-2110 fences it, and WP-2078 is about lines the host does not own. Next: the re-run, which may close this.
