# WP-2355 — a verb rebuilds the table a fixed number of times, whatever is free

Milestone: unscheduled · Status: ✅ 2026-12-09 — a verb rebuilds the table a fixed number of times, and a rigid body's rebuild is one sparse product a block; `parameters()` on acridine ×3 bodies 28 s → 0.1 s (PR #2125)
Track: A large cell
Depends on: —

## Goal

`Refinement.parameters()` and every verb that builds a working table rebuild
it a number of times that does not depend on how many paths are free, and a
rebuild with a rigid body costs one sparse product for its derived rows. A
count test holds the first, shown failing on today's tree.

## Context

**The defect** (WP-2347's audit, site A3, measured 2026-12-08).
`Refinement._prepare_table(restore=True)` (`src/rietx/refine.py`, the
`missing = [...]` comprehension) restores the free set by calling
`table.set_vary([p], True)` once per free path. Each call does three things:

- it tests every entry against the one-path glob list with `fnmatch`
  (`ParameterTable._glob_reaches`, `src/rietx/params/vector.py`), so the
  restore is O(p·E) matches for p free paths and E entries;
- it ends in `self._rebuild()`, which recompiles C and d from every entry;
- with a rigid body or another derived block, `_rebuild` calls
  `_rebuild_derived`, which builds the reach pattern by adding sparse rows
  one at a time (`row = row + reach[...].tocsr()` in a double loop).

Who pays: every `parameters()`, `set_vary`, `set_values`, `tie`, `tie_equal`,
`untie`, `hold`, `unhold`, `add_parameter`, `run_stage` and GUI read, since
each builds a working table through this path. `replay` restores the same
way, and `MultiParameterTable.set_vary` does it per pattern.

**Measured** (repo `.venv` `[dev]`, Python 3.12, Linux x86_64, 4 cores, one
run each).

- cod_1567181 duplicated k times: `parameters()` took 0.25, 0.79 and 2.25 s
  at 182, 351 and 689 free paths. cProfile put 6.15 of 6.56 s in 690
  `set_vary` calls.
- Nb₁₈W₁₆O₉₃ with four phases (714 free): 2.3 s.
- Acridine with one rigid body (77 free): 13.2 s. With three (199 free):
  82 s. One rebuild takes 154 and 352 ms there, against 0.3 to 1.75 ms
  without a body.
- One `set_vary(paths, True)` call gave the same free set as the loop at 182
  paths, in 30 ms against 127 ms.

**The fix, in three parts, each landable alone.**

1. *One call.* The restore makes one `set_vary(paths, True)` call and reads
   the missing paths off its return (`requested − hits`). Two things to keep:
   - *The order.* `_record_free_paths`' docstring says the one-at-a-time
     replay makes the cell-before-λ order load-bearing. `set_vary` already
     asks `_cell_is_free()` per row from the live entries, and the build
     order puts every phase entry before every instrument entry, so one call
     frees the cell before it tests λ. Confirm it with a table whose free set
     holds a cell and a wavelength, and keep
     `test_a_glob_skips_it_while_the_cell_is_free_but_not_when_held` green.
   - *The filter.* Today a tied path, a user-held path and a path
     `table.held_by` names are left out before the call. Keep that filter,
     or the warning reports them as vanished.
2. *A literal path is a lookup.* Where a glob has no `*`, `?` or `[`,
   `set_vary` finds its entry through `self._paths` and skips the `fnmatch`
   sweep. `_glob_reaches` stays the one matching rule (`would_free` reads it,
   WP-1343): the lookup is an early exit inside it or beside it, never a
   second copy of the tie, lock and hold tests.
3. *The derived reach in one product.* `_rebuild_derived` builds each
   block's rows as `pattern @ reach[ins]` (a sparse product, then `> 0`),
   and assigns them once. The result is the same boolean pattern.

**The guard** (WP-2347 § The guard, site by site; restated).

- *What a test counts.* Calls to `ParameterTable._rebuild` during one
  `Refinement.parameters()`, read by wrapping the method on the class for the
  call.
- *The bound.* No term in the number of free paths: the count is the same on
  a model with 20 free paths and one with 200, built from the same structure
  duplicated. Today it is p + c. Write the bound as the formula the fixed
  code gives (the constructor, the flag reset, one per tie and hold, the
  restore), and say in the row which term is which.
- *Shown failing.* Run the row once on the unfixed tree, where it fails, and
  say so in the handover entry (`tests/CLAUDE.md` § Guards that go quiet).
- *What it cannot see.* A rebuild's own seconds with a rigid body. Part 3 is
  read on the bench, before and after, and no test holds it. If a count is
  wanted there, the number of sparse row additions in `_rebuild_derived` is
  one; decide it when part 3 is written.
- No test times anything (`tests/CLAUDE.md` § Budgets in tests).

**The before and after.** WP-2347 task 2 gives `examples/bench_refinement.py`
a `--session` mode and a `--sweep` over a ladder of sizes. This WP adds the
ladder its axis needs: free paths (k phases of a real structure) and rigid
bodies (one to three, on a real molecule), each a real structure as the bench
requires. If that mode has not landed, time `parameters()` by hand on the
same cases, alone on an idle machine, and say so.

**Rule tiers.** A speed change under DESIGN-RULES Rule 5 *Arithmetic
accuracy*. It moves no number: the free set, C, d and the reach pattern are
the same arrays. Verify that at fixed parameters (the free set equal, `C`
and `_reach` equal as sparse patterns) on a plain model, a tied one and a
rigid-body one.

## Non-goals

- What a setting means. WP-2341 replaces `hold` and `unhold` with one
  three-valued refine setting and rewrites the verbs. This WP changes how
  often the table is rebuilt and nothing about which rows are free.
- A cache of the working table across verbs. It would answer a bar in
  seconds, and WP-2347 § Decisions, 1 set none.
- `set_tie`'s one rebuild per tie (WP-2347 Tier C). It is a term in the
  bound, not in the number of free paths.

## Tasks

- [x] The count row, failing: a `tests/test_parameter_table_cost.py` (or a
  row in the table's own test file) that counts `_rebuild` calls per
  `parameters()` at two sizes. Commit it marked `xfail(strict=True)` with
  the measured counts in its reason.
- [x] Part 1, one `set_vary` call in `_prepare_table`, `replay` and
  `MultiParameterTable`. Remove the `xfail`.
- [x] Part 2, the literal-path lookup.
- [x] Part 3, the derived reach as one product, with the pattern-equality
  check on a rigid-body table.
- [x] The ladder for free paths and rigid bodies in the bench, and the
  before and after in the handover entry.
- [x] Tests: the count row; the equal-free-set and equal-pattern checks; the
  cell-and-λ order case. Quote the fast selection's count move (+N).
- [x] Skill: none. No call an agent makes changes.

## Acceptance

- The count row passes, and its handover entry says it failed on the unfixed
  tree with the counts it read there.
- `parameters()` on the 714-free and three-body cases, before and after, is
  in the handover entry with its platform and venv.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_cross_backend.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2347 (the audit, the guard's form, § Decisions) and its first handover
  entry (the measurements above).
- WP-1343 (`_glob_reaches` is the one matching rule), WP-1435 (a hold),
  WP-1804 (derived blocks), WP-2341 (the refine setting).
- `tests/test_report_cost.py::_counting_lstsq` (the pattern for a count row).

## Handover log

### 2026-12-09 — every verb rebuilds the table a fixed number of times, and a rigid body's rebuild is a sparse product; the WP closes

Reading or editing a large model no longer waits on the parameter table. Before
this change, every verb restored the free set one parameter at a time and rebuilt
the whole table after each, and a rigid body made each rebuild slow on its own.
After it, `parameters()` on six copies of the Nb₁₈W₁₆O₉₃ cell (768 free paths)
takes about a tenth of a second instead of 3 s, and on acridine as three rigid
bodies it takes 0.1 s instead of 28 s. The free set, the constraint matrix and
the reach pattern are the same arrays as before, checked at fixed parameters
against the old code kept as an oracle in the tests. The report and `summary()`
still grow with the cell: those are WP-2349's and WP-2356's sites.

*Done.*

- The count row, `tests/test_parameter_table_cost.py`: `_rebuild` calls in one
  `parameters()` equal `b0 + 1 + T + H + 1` (the constructor's own, the flag
  reset, one a tie, one for the whole hold register, the restore), the same at
  25 and 253 free paths; `set_vary`, `set_values` and `hold` are flat across
  the two sizes. **On the unfixed tree it failed** (committed as a strict xfail
  in `62dc8611b`): 27 rebuilds at 25 free and 255 at 253 (b0 = 1);
  `set_vary`/`set_values`/`hold` 28/29/28 against 256/257/256.
- Part 1: `_prepare_table` and `replay` free the set in one `set_vary` call,
  reading the missing paths off its return. The tied, held and `held_by` filter
  stays before the call. Siblings batched the same way: `suggest`'s probe,
  `run_stage`'s mode-fixed drop and the GUI background table each dropped
  mode-fixed paths one call per path. `MultiParameterTable.set_vary` already
  made one call a pattern; its cost was the fnmatch sweep, which part 2 removes.
- Part 2: `set_vary` and `would_free` split their globs once
  (`_split_globs`); when every glob is a literal, the rows come from `_paths` in
  entry order (`_reachable_rows`), and `_glob_reaches` stays the one matching
  rule. An index the entries have outgrown falls back to the sweep.
- Part 3: `_rebuild_derived` forms `pattern @ reach[ins]` once a block, in
  declaration order, and places the rows with one product. One rebuild of
  acridine ×3 fell from 206-261 ms to 1.5-1.6 ms (five calls, darwin/arm64).
- The bench: `bigcell-phases` (1, 2, 4, 6 phases) and `acridine-bodies` (1, 2,
  3 bodies), each fitted by one stage of two iterations, with their ladders.
- Tests: the order case (λ freed while the cell was held, then the cell: one
  call still frees the cell and declines λ, with the same "no longer exist"
  warning); one call equal to the call-per-path oracle on a plain, a tied and a
  rigid-body model; literals equal to an fnmatch sweep; the derived reach equal
  to the row-by-row oracle on a chained pair of blocks, one and two bodies, a
  parent cell and a formula tie, at two free sets. The chained case failed when
  the chain was broken on purpose (each block read the bare C).

*Measured.* `examples/bench_refinement.py --sweep --cases
bigcell-phases,acridine-bodies --repeats 2`, before on a `git archive` of
`62dc8611b` (the unfixed package) through `PYTHONPATH`, after on `728e70e5c`,
one after the other, repo `.venv` `[dev]`, Python 3.12.10, darwin/arm64. The
machine was not idle: other sessions held the load average between 18 and 52,
so read the ranges as ratios, not records. Seconds, min-max of two:

| case | size | free | `parameters` before | after | `set_vary` before | after | `summary` before | after |
|---|---|---|---|---|---|---|---|---|
| bigcell-phases | 1 | 133 | 0.13 | 0.02-0.03 | 0.10 | 0.01 | 9.48-9.71 | 8.31-9.09 |
| bigcell-phases | 2 | 260 | 0.41-0.42 | 0.04-0.05 | 0.37 | 0.03 | 19.6-20.9 | 15.8-20.4 |
| bigcell-phases | 4 | 514 | 1.38-1.43 | 0.08-0.11 | 1.34-1.35 | 0.06 | 39.7-46.2 | 33.7-35.6 |
| bigcell-phases | 6 | 768 | 2.94-3.23 | 0.11-0.25 | 3.22-3.76 | 0.06-0.10 | 64.9-68.7 | 37.3-50.8 |
| acridine-bodies | 1 | 38 | 3.09-3.69 | 0.03 | 3.16-3.73 | 0.02 | 10.7-11.6 | 0.23-0.25 |
| acridine-bodies | 2 | 72 | 12.5-13.9 | 0.06 | 13.3-18.3 | 0.04 | 38.7-39.1 | 0.50-0.51 |
| acridine-bodies | 3 | 106 | 28.0-28.4 | 0.10-0.11 | 26.3-27.2 | 0.05-0.06 | 80.5-86.0 | 0.78-0.79 |

The fit column moved too, on the bodies (3.64-3.78 s → 0.67-0.68 s at three),
since a stage builds its tables the same way. The `free` column is the paths the
one stage freed, so at four phases it reads 514, not WP-2347's 714: these globs
free no instrument profile terms, and no Nb/W pair is tied. The bigcell report
(29-37 s at four phases) is WP-2349's and WP-2356's.

*Gates* (repo `.venv` `[dev]`, Python 3.12.10, darwin/arm64, on this branch
with `origin/main` merged at `f37f68775`): the fast selection 17 392 passed,
497 skipped, 31 xfailed; this branch adds 21 tests (20 in
`test_parameter_table_cost.py`, 1 in `test_plan_turn_off.py`), all passing, none
skipped, so passed+skipped should read +21 against `main`. No baseline was run
on `main` (CI's job).
`tests/test_cross_backend.py` 152 passed, 229 skipped (no jax or torch here).
ruff clean; Vale 0 errors; `tests.reader_output` exit 0 (unchanged). The added
tests cost 1.42 s in all on this machine (`tests.added_test_times`), none in the
slow tail. The full selection did not run: the change moves no number by
construction, checked at fixed parameters by the oracle rows, and the nightly
runs it.

*Settled by Claude* (checked blind by the `decision-check` agent, which picked
the same on all three, no trigger):

1. Part 3 carries no count row, under WP-2347's guard table, which names a
   rigid-body rebuild's seconds as what the count cannot see. A count over
   scipy's sparse operators would be the unstable kind that table warns
   against, and part 1's row already removes the free-path multiplier. The
   alternative was a count of sparse operations per block.
2. The three mode-fixed drops were batched in this WP, under "fix the class"
   and Rule 5 *Convention*. `vary=False` has no order-dependent skip, and each
   site read its reach once before its loop, so the answer is the same. The
   alternative was to leave them, or file them elsewhere.
3. The before and after went through two new bench cases and their ladders,
   under the `Ladder` docstring and WP-2347 § Decisions, 4, against timing by
   hand.

*Gotchas.* One call now frees in entry order whatever order the list is in. A
recorded free set is in entry order (`_record_free_paths`), so nothing changes
for one, but a list out of order used to free λ before the cell where the loop
met λ first. A refinement whose free set holds both a cell and λ warns on every
read that λ "no longer exist(s)", which reads wrong: λ exists and was declined.
That was true before this change and is unchanged by it.

*Review* (`/code-review high --fix`). One real bug, fixed in `145fde678`: the
batched force-fix in `_run_stage` rebound the name `fixed`, which
`StageResult.fixed` reads as the turn_off record, so under Le Bail or Pawley a
stage's `turn_off` came back empty. The set is now `forced`, and
`test_a_structure_free_mode_keeps_the_turn_off_record` holds the record under Le
Bail (the existing row checked Rietveld only). Also taken: `fnmatch` imported
once, and the bench docstring's "share the scale" corrected. Declined: the λ
warning wording (pre-existing, above); the reach rebuild's per-block product
growing with the number of bodies (20 acridine bodies, 2 719 entries, rebuild
8.3-8.6 ms, so not worth a redesign); a stale-index rename the package never
performs.

Next: none in this WP. WP-2341 (#2122) rewrites the same verbs for what a
setting means; its rebase meets `_prepare_table`'s one-call restore.

- **2026-12-08** — created from WP-2347 task 1. No open WP owns the cost:
  WP-2341 rewrites the same verbs for what a setting means, and carries a
  line in its `### Inherited` pointing here.
