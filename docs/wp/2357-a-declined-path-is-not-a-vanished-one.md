# WP-2357 — A restored path the model still has is declined, not vanished

Milestone: unscheduled · Status: ✅ 2026-12-09 — PR #2130
Track: What fires, and what stays silent
Depends on: —

## Goal

When a verb restores the recorded free set and a path cannot be freed, the
warning says why from the row's own `held_because`. "No longer exist(s)" is
kept for a path the model has lost.

## Context

**The defect.** `Refinement._prepare_table(restore=True)` frees the recorded
free set (`_free_paths`) in one `ParameterTable.set_vary` call, then warns
about every asked path that came back unfreed: "N restored parameter path(s)
no longer exist and were dropped". `set_vary` returns no hit for two different
things. A path the model has lost (a phase removed, a background shortened) has
vanished. A path the model still has can be *declined*:

- λ beside a free cell. `set_vary` skips a wavelength while any cell length is
  free (`ParameterTable._cell_is_free`). Freeing λ while the cell is held and
  then freeing the cell records both, so every later read (`parameters()`,
  `set_vary`, `run_stage`) warned that λ "no longer exist(s)". WP-2355's
  handover (PR #2125) named it and left it, as older than that change.
- A path freed under one space group and tied by symmetry after an `edit`
  (`b` free under P 1, then the phase respaced to P -3 m 1).
- A path a later edit locks (`gamma` free under P 1, fixed at 120° by the
  trigonal group).

All three reproduced on `main` at `403444d17`. A caller reading the warning
would look for a missing phase or a renamed path that does not exist.

**The fix.** Split the unfreed paths by whether the table has them. A vanished
path keeps its message. A declined one is said with the row's own reason, read
from the same rows `parameters()` lists (`Refinement._table_rows`, extracted
from `parameters()`), so the warning and `held_because` cannot disagree.

**Tier.** No heuristic is added: the split is a membership test, and the reason
is the existing `ParameterRow.held_because`.

**Related.** WP-2148 (PR #1575, open) replaces `_cell_is_free` with a pin
predicate (`wavelength_pin`) read in `parameters()`. This WP moves that line
into `_table_rows` unchanged, so #1575 rebases onto one place, and the restore's
reason follows whatever predicate the listing uses.

## Non-goals

- Whether freeing the cell while λ is free should refuse, warn, or record the
  decline (WP-2148's task "a λ the fence declines in a stage is recorded").
- Pruning a declined path from the recorded free set at a read. The next
  committing verb re-records the set from the table, which drops it.

## Tasks

- [x] The restore splits vanished from declined, and says each declined path
      with its `held_because`.
- [x] Tests: λ beside a free cell, a symmetry-tied path and a locked path each
      warn with their reason and never "no longer exist"; the vanished case
      keeps its message (`test_restoring_dropped_paths_warns`).
- [x] Skill: none. The warning names its reason itself, and no skill row quotes
      the old wording.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_history.py tests/test_parameter_table_cost.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2355 handover, *Gotchas* (PR #2125).

## Handover log

- **2026-12-10** — the decision funnel's pass over PR #2130 (a ghostshift runner, no code).
  The new warning for a restored path that the model still has but cannot free is settled by
  Claude under the reader-output delegation (`docs/rulings.md` § Delegations, 2026-11-22),
  over silence. It fires only where a restore departs from its record, and it follows the
  sibling message that names each restored tie's reason (`refine.py`, "now tied by
  symmetry"). A blind `decision-check` agreed (clear call). Nothing else waits: the PR merges
  on green once rebased.

### 2026-12-09 — closed: a declined path is said with its reason (PR #2130)

When a verb restores the recorded free set and a parameter cannot be freed, the warning now
gives the true reason. A wavelength beside a free cell, or a path a later edit tied or locked,
used to be reported as "no longer exist(s)". A reader would then go looking for a removed
phase or a renamed path that was never gone. The old message stays for a path the model has
really lost. The reason in the warning is the one `parameters()` lists for that row.

*Done.* `Refinement._prepare_table` splits the unfreed paths by membership in the table.
Vanished paths keep the old warning, and declined paths get a second warning naming each
path with its `held_because`. `Refinement._table_rows` is extracted from `parameters()` and
read by both, so `parameters()` and the restore build their rows the same way. Tests in
`tests/test_history.py`: one parametrized row (λ beside a free cell, symmetry-tied, locked),
and one restore holding both kinds that must say each once. They fail on `main`'s
`refine.py` (4 FAILED) and pass here. `test_a_free_cell_still_declines_lambda_in_one_call`
now matches the declined wording. Release fragment `wp2357.changed.md`.

*Measured.* Fast selection, worktree `.venv` `[dev]`, darwin/arm64, run through the
ghostshift serial queue with other sessions' suites on the machine: 17412 passed, 497
skipped, 31 xfailed in 9 min. This session added 4 test cases, all passing. Added tests'
cost (`tests.added_test_times`, local junit): 0.03 s over the 4 cases. `tests.reader_output`
exits 0, because its corpus has no restore case, so the reader-visible change is the warning
text alone.

*Review* (`/code-review high --fix`). It found no correctness bug. Taken: the
`_table_rows` docstring now says the restore answers under the carried `_mode` (a
`parameters(mode=...)` listing can differ only where `mode_fixed` outranks a reason, on a
rigid body's rows), two ordering comments say "declined", and the mixed-case test was added.
Declined: the `; ` separator, which some `held_because` texts also contain (wording only),
and building the rows a second time on the warning path (it runs only until the next
committing verb records the free set again; it needs a measurement before any change).

*Not generalised.* Two other callers were swept and left alone. `replay` restores a node's
free set silently, so it makes no claim. The GUI symmetry preview
(`gui/symmetry._free_path_notes`) names only paths that really vanish. Tie and hold restores
(`_apply_ties`, `_apply_holds`) test membership in the table already.

*Forward reference, deliberately not written.* WP-2148 (PR #1575, Mike) changes the
`blocked` line that now lives in `_table_rows`. That PR also edits WP-2148's file, so a note
there would add a conflict on a contributor's branch. The moved line shows up as a plain
conflict on #1575's rebase, and the restore then follows whatever predicate the listing uses.

Next: none here. Whether freeing the cell while λ is free should say something at that
call belongs to WP-2148.

- **2026-12-09** — created. No open WP owns the restore's warning. WP-2148
  owns the wavelength fence and is held by PR #1575, which does not touch the
  restore; WP-2335 and WP-2341 concern a vary flag a plan overrides; WP-2355,
  which named the defect, is closed.
