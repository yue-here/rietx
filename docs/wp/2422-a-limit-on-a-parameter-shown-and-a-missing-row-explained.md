# WP-2422 — a limit on a parameter is shown in a guide, and a missing row says why it is missing

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-12-24 — reading the reference page or `StageResult.held` is the workaround

## Goal

A person or an agent who wants a cell edge kept under a value finds the one line that does it in a
guide. When they read the edge back and the result has no row for it, the error says why.

## Context

**Source.** A trial of 2026-12-24 (a ghostshift session). Three fresh agents had only the manual and
the skill, and were asked to limit a copper cell edge at 3.6215 Å. The scripts were run again on
`main` at `652a88196`.

**No guide shows a limit.** `structure.phases[0].cell.a.max = 3.6215` before the fit is all it
takes. The manual says so only as a general rule, in `reference/data.md` § Parameter and in one
table row of `switching/topas.md`. The guides use `min=` and `max=` on new variables and declared
peaks (`tie.md`, `holder.md`), and never on a parameter the model already has. Two of the three
agents found the line through `reference/data.md`.

**A trap beside it.** The same two agents then moved the start with `cell.a.value = 3.6210` alone.
The fit refused it, because a cubic cell also stores b and c. The message names the fix.
`rx.Cell.cubic(3.621)` avoids it, and it replaces the cell's limits, so the limit is set after it.

**A missing row fails without a cause.** All three fits first ended with the edge held, because the
phase read as unseen. A held path has no row in `RefinementResult.parameters` (WP-1301, WP-1999:
a value that is not a measurement is the caller's). `result.parameter("phases.0.cell.a")` then
raises `KeyError: 'phases.0.cell.a'` and nothing else. The result knows the cause:
`StageResult.held` names the path and the stage. An agent that wrote
`next(p for p in result.parameters if ...)` got a bare `StopIteration`. `reference/parametric.md`
teaches that spelling once, where `.parameter()` would do.

**Kind of ambiguity** (Rule 1). None. The message states what the result records. No threshold is
added, and no row comes back: a held value still leaves the result.

**Rule 4** asks that a call name its likeliest misuse and that a test make it. Here that is reading
a parameter the fit did not refine.

## Non-goals

- What `PHASE_UNCONSTRAINED` and `BOUND_HIT` advise. WP-2005 owns both.
- A bound on a parameter an equation drives. WP-2156 owns it.
- Putting held values back into `RefinementResult.parameters`.

## Tasks

- [x] `RefinementResult.parameter()` on a path with no row names the cause: held, with its stages;
      fixed or never freed; or no such path, with the nearest names (`_nearmiss`). Still a
      `KeyError`. Say in each case where the value can be read. Check what a stored result and a
      joint fit's `pattern.N.` paths carry for this.
- [x] A guide section on limiting a parameter: the line, what `at_bound` and `BOUND_HIT` say when
      the limit carries load, and the cubic cell's start. Run from `examples/guides/`. Read PR #2610
      first, whose `guides/restrain.md` says in a sentence that a parameter takes a hard limit
      through its `min` and `max`.
- [x] `reference/parametric.md`'s `next(...)` becomes `.parameter()`.
- [x] Tests: the three causes, each by its message.
- [x] Skill: none expected. The guide and the message carry it.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_examples.py tests/test_manual_api.py tests/test_absent_phase.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1301 and WP-1999 (why a held row leaves the result), WP-2302 (a wrong choice refused at the call).

## Handover log

- **2026-12-24** — Filed from the trial. No open WP owns either half: WP-1999 and WP-2302 are closed,
  and WP-2341's hold guide is about fixing a parameter. The two are one WP because one worked example
  shows both. *Next:* the message, which is the smaller half.
