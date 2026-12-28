# WP-2415 — Removing duplicate cells takes more than half of a monoclinic trial-and-error unit

Milestone: unscheduled · Status: ⬜ — built and checked on branch `wp2415-dedup-screen` (`b1e5424257`), not landed: 4 to 8 % of an ordinary run
Track: A long run is not one fit
Depends on: 2383 soft (PR #2465 edits the same call and the function under it)
Priority: P4 2026-12-28 — was P3: the code exists, and a run at the default budget gains 4 to 8 %; it waits for a use of longer budgets

## Goal

The duplicate-removal passes inside `trial_error`'s search cost a small part of the unit, and a
finished search returns the same bits as before. Or the count shows they cannot, and this closes
with the numbers.

## Context

**Source.** WP-2383's session (2026-12-22, a ghostshift runner; PR #2465, "Not done"). That WP
makes the passes stop with the unit's time budget, and leaves their cost.

**The seam.** `src/rietx/indexing/trial_error.py`, the end of the base loop. After each base set
of lines, `if len(found) > 2000: found = dedup_candidates(found)`. After PR #2465 the call is
`engines.dedup_harvest`. The work is in `engines._dedup_groups` and `reduce.equal_reduced_many`.

**Measured by WP-2383** (macOS arm64, Python 3.12, `[dev]`, one BLAS thread, CPU clock).
Bethanechol set F (`tests/data/bethanechol_indexing.json`), manual mode, the monoclinic unit on a
200 s budget: 204.5 CPU s, of which 10 passes took 120.6 s. A second run read 119.9 of 201.3 s.
The four longest:

| raw cells in | lattices kept | CPU s |
|---|---|---|
| 12 161 | 2 309 | 24.6 |
| 10 334 | 2 047 | 17.4 |
| 10 718 | 1 864 | 16.7 |
| 9 777 | 1 616 | 13.8 |

**Where the time goes** (this triage, 2026-12-22, the saved harvest of the longest pass, at
`d3ee6cddd`, same setup, machine loaded):

- *Repeated work on earlier survivors is the smaller part.* PR #2465 gives the reason as each pass
  starting again from nothing. The longest pass took in the 2 047 lattices the pass before it had
  kept, 17 % of its input. All 2 309 survivors passed through alone take 4.1 s, against 27.5 s
  for the full pass.
- *The rest is new cells, and they are not exact copies.* One base added about 10 100 cells, for
  262 more lattices. Of the 12 161 cells, 12 071 have distinct metrics, so the exact-copy cache of
  WP-1519 answers almost nothing here.
- *Reducing the cells is cheap*: 1.6 s for all of them. Under the profiler,
  `reduce.equal_reduced_many`, the χ² test of whether two reduced cells agree, holds 47 of 69 s,
  and `_equal_across_boundaries` 23 of those 47.

**A second cost, read off the code and not measured.** Once a pass keeps more than 2 000 lattices,
the condition holds after every later base, one that added no cell included. This unit ended on
the base that would have started that.

**What a fix must keep.** Finished units replay to their digests (`python -m tests.unit_replay`,
digests per platform). Cell equality within the esds is not transitive, so running fewer passes,
or in another order, can move a group. Treat that as a change of answer until the replay says
otherwise. A unit cut by its budget reaches more bases when it runs faster, so its list moves.
WP-1520 met the same question and asked Mike.

**Who decides.** Indexing calls are Mike's (`docs/rulings.md`). Any fix that moves a digest goes
to him with both lists. Tiers: none expected; the literal 2 000 is a cost setting, and a new value
for it needs its row in `rietx._audit` if the table walks it.

**Checked at the start** (2026-12-28, main at `38a14247cb`, Windows). Both costs were still there. Set F's
first ten passes take in and keep the counts of the table. Set F stands with Bb, below. `tests.unit_replay` holds no unit
with a pass inside its loop, so set F searched as orthorhombic (11 of them, finishes) is the finished unit to compare.
`trial_error` and `svd` now hold `n_deduped`, the count the last pass left.

**What would make the branch worth landing.** A search whose units run for minutes. The default `budget_seconds` is 30 a unit, in
both presets, and the gain grows with it:

| run | main | branch | saved |
|---|---|---|---|
| default `quick` on set F | 122.6 CPU s | 122.5 | nothing: its 120 s ceiling ends the search inside the tetragonal system, so it never reaches monoclinic |
| monoclinic declared, 30 s units, the `trial_error` unit: F, to its 2nd pass | 25.4-25.5 | 21.2-21.4 | 16 % |
| the same, Bb, to its 1st pass | 31.2-31.5 | 24.1-24.9 | 20-23 % |
| that whole `index_pattern` run, three engines, about 95 CPU s | | | 4 % (F), 7-8 % (Bb) |
| 200 s units, the `trial_error` unit: F, 10 passes | 174-181 | 107-120 | 34-39 % |
| the same, Bb, 5 passes | 201-225 | 106-128 | 43-50 % |

So it is worth landing when somebody runs monoclinic units of about a minute or more: a caller who raises `budget_seconds`, as
`INDEX_SEARCH_INCOMPLETE` suggests, or a larger default, which is Mike's to choose. To land it, merge `main` into the branch, run
its gates again (the fast suite never finished there) and use its own copy of this file, which holds the full record.

## Non-goals

- The budget read inside a pass (WP-2383).
- Refining one line assignment twice (WP-1520, which fences duplicate removal out).
- The search's memory (WP-2110).

## Tasks

- [x] Count on more than one list: the share of the unit and the passes per unit for set F, one
      other public monoclinic list and `tests/repro_780.py`'s case, and the same for `svd`. Close
      if set F stands alone. *(It does not: Bb spends as much. #780's case and `svd` spend about 1 %.)*
- [x] Say why about 10 100 near-equal cells of one base each reach the χ² test, and whether a
      cheaper test settles most of them with the same verdict. *(Each asks every lattice within 1 % of its volume, 53 on average.
      One axis settles 97 % of the tests: `reduce.surely_distinct`, on the branch.)*
- [ ] Skip a pass when the base added no cell. Check that this alone is bit-identical. *(Built on the branch, in all three engines.)*
- [ ] The fix, if the first two tasks support one. Every finished unit replays to its digest, or
      the difference goes to Mike. *(Built on the branch, digests kept.)*
- [ ] Tests: the fast and plain passes agree on a harvest shaped like set F's (many distinct
      metrics, few lattices). Assert counts of χ² tests, never seconds. *(On the branch.)*
- [x] Skill: none expected, since no call an agent makes changes. *(None.)*

## Acceptance

The passes' share of set F's monoclinic unit before and after, CPU-clocked at one BLAS thread, and
the digests unchanged.

```sh
.venv/bin/python -m tests.unit_replay
.venv/bin/python -m pytest tests/test_indexing_engines.py tests/test_indexing_kernels.py -n auto --dist loadgroup
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

WP-1509 and WP-1519 (the pass's caches and stacked tests), WP-1518 (the covariance carried into the
reduced frame), WP-1924 (its stop), WP-2383 (the measurement).

## Handover log

- **2026-12-28** — built, measured and not landed; the record is PR #@@PR@@ (a ghostshift runner, Windows desktop).

  Finding out which trial cells are the same lattice can be made two to three times cheaper with every finished answer
  unchanged, and the code for it exists. It matters little in the searches people run today. At the default 30 s a unit, a
  monoclinic run saves 4 to 8 % of its CPU, and the default quick search on set F runs out of time before it
  reaches monoclinic. The shift's bar was 10 % of an ordinary run, so the code stays on a branch. A search given minutes a unit
  would save a third to a half of its trial-and-error time.

  *Built*, on `wp2415-dedup-screen` at `b1e5424257` (pushed, no PR). Three changes, none of which moves a verdict.
  1. `reduce.surely_distinct` reads the six differences and their variances of a whole volume band at once. With
     Σ the sum of the two covariances, χ² ≥ Δ_k²/Σ_kk on every axis k, so one axis past twice the threshold settles a pair,
     provided the Selling gate has already ruled out its other descriptions. Set F's pass over 10 718 cells asked
     570 676 χ² tests for 8 996 matches, and now asks 16 337.
  2. `reduce._options` keeps each reduced vector's descriptions across the boundaries. They used to be rebuilt for every pair.
  3. A pass over a harvest that did not grow is skipped, in `trial_error`, `svd` and `dichotomy`. No run measured
     reaches it in the last two.

  *Share per unit* (main, 200 CPU s, manual mode): set F monoclinic 123 of 201 s in 10 passes, Bb monoclinic 121 of 208 in 5,
  F orthorhombic 19 of 42 in 12 (finishes). #780's case 1.3 of 202. `svd`: F 0.4 of 41, #780 0.2 of 84.

  *Measured* (Windows x86-64, Python 3.12, `[dev]`, one BLAS thread, CPU seconds, old and new side by side, each stopped
  after the same pass). These units ran on 200 s or more. Rounds 1-3 ran before the review's fix, and 7-9 on the branch's final code. The
  machine filled up during 8 and 9, which nearly doubled both columns, so read the ratio.

  | unit | rounds 1-3: main | branch | rounds 7-9: main | branch | ratio, all rounds |
  |---|---|---|---|---|---|
  | F monoclinic, 10 passes | 174-181 | 107-120 | 210-332 | 142-211 | 0.61-0.68 |
  | Bb monoclinic, 5 passes | 201-225 | 106-128 | 253-417 | 128-227 | 0.50-0.57 |
  | F orthorhombic, whole | 33-36 | 26-28 | 32-58 | 29-46 | 0.78-0.92 |

  (The orthorhombic row's first pair is rounds 4-6, both trees started together.) The passes alone went from 110-114 to
  45-50 s on F, and from 132-152 to 41-51 on Bb, in rounds 1-3 (F 133-215 to 60-90 and Bb 169-281 to 54-94 in 7-9).

  *The same bits.* After every pass the kept cells are equal in metric, covariance, cell, line count, χ², centring and order, in all
  rounds, and so is each ranked list. All 22 units of `tests.unit_replay` and its three pools give main's
  digests. Corundum's tetragonal `dichotomy` unit spent 13.1 s of 179 in its one pass and spends 3.1. The other
  high-symmetry units spend nothing there, so they gain nothing.

  *At the default budget*, three rounds on the final code, each stopped after the passes a 30 s unit makes (two on F, one on Bb): the
  second table in § Context. A whole run on F took 98.1 CPU s on main and 96.0 on the branch, with the same top cell and confidence.
  Default `quick` runs on F and on 20 calculated lines of corundum gave the same cell and the same finished systems on both, in 121-123 CPU s.

  *What a cut unit reaches.* On 200 CPU s, F gets through 14 passes where it got through 10, and Bb 7 where it got 5. At the
  default 30 s a unit (whole `index_pattern` runs, F and Bb, manual mode) the published cell stays first on both, with the same
  cell on top and the same confidence.

  *Review* (`/code-review high --fix`): one real defect, fixed. The bound needs each A..F to lie in the range of its own covariance.
  A fit whose lines tie two free terms (l = 2h throughout) keeps a finite covariance with a direction missing, and the
  first version then split a pair the χ² test joins. `reduce.spans_metric` now sends such a fit to the test. The blind
  check and the generality judge each found the same hole. The reviewer found 606 of 2 778 such fits in a short monoclinic search of
  a five-line tetragonal list, and none is in the F, Bb or #780 harvests.

  *Settled by Claude*, checked blind.
  - Margin 2, a named constant with an audit row. Its options were 1 (19 % fewer tests), 4 and an inline literal.
  - The covariance's rank is checked per candidate (about 8 µs), the checker's pick. The first version only stated the condition.
  - The skip goes to all three engines, although only `trial_error` was seen to need it.
  - A unit whose budget runs out after its last base, with nothing new to remove, is `search_complete=True`. Ground: Mike's answer of
    2026-12-22 on #1059, and a unit holding under 2 000 cells already does this. The checker agreed, and asked
    that Mike be told.
  - Not landed. Ground: the shift's bar, under 10 % of an ordinary run's CPU. The blind checker leaned towards landing it, before the 30 s runs were
    measured, and asked for them. The alternative reads "ordinary run" as the `trial_error` unit alone, which saves 16 to 23 %. The shift lead confirmed.

  *Generality* (`generality-review`, twice). The first pass called `SCREEN_MARGIN` **weak**: no test asserted the margin, and the docstring's
  premise was too broad. Its second pass, on the changed diff, abridged only of its preamble:

  - **`rietx.indexing.reduce.SCREEN_MARGIN` = 2.0** (tier `invariant`): **holds.** "The case for acting is stronger, and both faults from the
    first pass are fixed." (1, 2) It decides which pairs skip the χ² test. Kind 1, arithmetic. (3) No dissenting refiner found.
    `spans_metric` now sends the rank-deficient fits to the χ² test. (4) 570 676 tests to 16 337. (5) The row's test asserts exactly
    its claim, over six systems that cover every distinct metric. (6) Digests on development data, enough for an invariance claim. (7)
    Nothing owed; an `invariant` row carries no approval date. *Would change the verdict:* a pair the χ² test joins and the screen splits.
  - **Inline 1e-12 variance floor in `surely_distinct`**: **holds.** It would be tier 1, a numerical floor like `_SETTING_TIE`. Set too
    high, it only asks more tests. *Would change the verdict:* a symmetry-fixed term that comes out of the reduction
    above the floor and more than 5.8 of its own esd apart for one lattice.
  - **Inline 1e-9 eigenvalue floor in `spans_metric`**: **holds.** Only a wrong `True` could hurt, and that needs a missing direction to show
    above 1e-9, about a million times rounding. One remote limit: a direction can fail to survive in the sum of two covariances if one
    fit's esds are over about 1000 times the other's and the two reduce to different settings. "I know of no such pair."
    *Would change the verdict:* a fit with a missing direction that still returns `True`.

  *Answer:* its one correction is made (9.5e-6, not 1e-5). The smallest ratio per harvest, counted over 11 saved passes: #780 9.5e-6
  (`trial_error`) and 1.6e-5 (`svd`), F monoclinic 2.1e-5, Bb 3.0e-5, F orthorhombic 2.4e-3. None is under 1e-9.

  *Gates on the branch.* `tests/test_acceptance_indexing.py` in full: 45 passed. The engine, reduction, boundary, threshold, audit and portability
  files, fast selection: 351 passed. `python -m tests.reader_output` exits 0. The fast suite was stopped once the 30 s figures
  settled the question. The graded benchmark (`tests.bethanechol_benchmark`) did not run, and would be owed on landing: it grades searches
  cut at 30 s, so its board can move. This PR changes no code.

  *Not done.* What is left of a pass is flat, about 0.5 ms a cell: reducing it, its Selling form, and
  one stacked test. A compiled kernel would be the next step, and nobody has asked for it. The literal 2000 stays.

  *Next actions.* None until longer units are in use. Then: two questions for Mike on #1059, which are whether a cut unit may list
  different cells because it got further, and whether a unit whose budget ends after its last base with nothing new to remove may read as complete.
  After that, land the branch as § Context says.

- **2026-12-22** — created, from the 2026-12-22 issue triage (PR #2493). The finding was in PR #2465's "Not
  done" and had no issue. Checked against the tree at `d3ee6cddd`: the call is unchanged there, and
  the saved harvest gives the split above. No open WP owns it: WP-2383 closes in PR #2465, WP-1520
  fences duplicate removal out, and WP-2007 and WP-2112 are about codes and the reported list.
  Next: the first task, since the share is known on one list only.
