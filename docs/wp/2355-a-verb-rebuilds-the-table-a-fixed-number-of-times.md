# WP-2355 — a verb rebuilds the table a fixed number of times, whatever is free

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by a ghostshift runner
Track: A large cell
Depends on: —
Priority: P2 2026-12-08 — a wait on every read and edit of a large model, with a user at the wall: `parameters()` takes 2.3 s at 714 free paths and 82 s with three rigid bodies, and the GUI calls it on every refresh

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

### Inherited

(none)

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
- [ ] Part 1, one `set_vary` call in `_prepare_table`, `replay` and
  `MultiParameterTable`. Remove the `xfail`.
- [ ] Part 2, the literal-path lookup.
- [ ] Part 3, the derived reach as one product, with the pattern-equality
  check on a rigid-body table.
- [ ] The ladder for free paths and rigid bodies in the bench, and the
  before and after in the handover entry.
- [ ] Tests: the count row; the equal-free-set and equal-pattern checks; the
  cell-and-λ order case. Quote the fast selection's count move (+N).
- [ ] Skill: none. No call an agent makes changes.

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

- **2026-12-08** — created from WP-2347 task 1. No open WP owns the cost:
  WP-2341 rewrites the same verbs for what a setting means, and carries a
  line in its `### Inherited` pointing here.
