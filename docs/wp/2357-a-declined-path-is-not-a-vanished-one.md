# WP-2357 — A restored path the model still has is declined, not vanished

Milestone: unscheduled · Status: 🔄 2026-12-09 — claimed by a ghostshift runner
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-09 — a warning that fires with a false reason on a path few fits run (λ and a cell both in the recorded free set, or a free path a later edit tied or locked); the parameter listing already gives the true one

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
- [ ] Skill: none. The warning names its reason itself, and no skill row quotes
      the old wording.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_history.py tests/test_parameter_table_cost.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-2355 handover, *Gotchas* (PR #2125).

## Handover log

- **2026-12-09** — created. No open WP owns the restore's warning. WP-2148
  owns the wavelength fence and is held by PR #1575, which does not touch the
  restore; WP-2335 and WP-2341 concern a vary flag a plan overrides; WP-2355,
  which named the defect, is closed.
