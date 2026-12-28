# WP-2415 — Removing duplicate cells takes more than half of a monoclinic trial-and-error unit

Milestone: unscheduled · Status: ⬜
Track: A long run is not one fit
Depends on: 2383 soft (PR #2465 edits the same call and the function under it)
Priority: P3 2026-12-22 — cost only, with no wrong answer: 120 of 205 CPU seconds of one unit on one public list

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

### Inherited

- **From WP-2383, 2026-12-28.** The table above still holds: on main at `fab5fd156a` (Windows) the same four passes take in and keep the
  same counts. The loop now holds `n_deduped`, the count the last pass left, so "this base added no cell" is `len(found) == n_deduped`.
  This unit does not end near 205 s. Left without a limit it reached 54 passes in two hours and was stopped there, its last
  pass 240 CPU s over 37 844 cells. `tests.unit_replay` holds no unit with an in-loop pass. Set F searched as orthorhombic
  has 11 of them and finishes in 45 CPU s, so use it to show a fix keeps the bits.

## Non-goals

- The budget read inside a pass (WP-2383).
- Refining one line assignment twice (WP-1520, which fences duplicate removal out).
- The search's memory (WP-2110).

## Tasks

- [ ] Count on more than one list: the share of the unit and the passes per unit for set F, one
      other public monoclinic list and `tests/repro_780.py`'s case, and the same for `svd`. Close
      if set F stands alone.
- [ ] Say why about 10 100 near-equal cells of one base each reach the χ² test, and whether a
      cheaper test settles most of them with the same verdict.
- [ ] Skip a pass when the base added no cell. Check that this alone is bit-identical.
- [ ] The fix, if the first two tasks support one. Every finished unit replays to its digest, or
      the difference goes to Mike.
- [ ] Tests: the fast and plain passes agree on a harvest shaped like set F's (many distinct
      metrics, few lattices). Assert counts of χ² tests, never seconds.
- [ ] Skill: none expected, since no call an agent makes changes.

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

- **2026-12-22** — created, from the 2026-12-22 issue triage (PR #2493). The finding was in PR #2465's "Not
  done" and had no issue. Checked against the tree at `d3ee6cddd`: the call is unchanged there, and
  the saved harvest gives the split above. No open WP owns it: WP-2383 closes in PR #2465, WP-1520
  fences duplicate removal out, and WP-2007 and WP-2112 are about codes and the reported list.
  Next: the first task, since the share is known on one list only.
