# WP-2422 — a limit on a parameter is shown in a guide, and a missing row says why it is missing

Milestone: unscheduled · Status: ✅ 2026-12-24 — the guide on limits, and the reason a row is missing
Track: What fires, and what stays silent
Depends on: —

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

### 2026-12-24 (2nd session) — closed: the guide and the message (PR #2620)

A person who wants a cell edge kept under a value now finds a guide that does it, and sees from the
result whether the limit acted. A person who asks a result for a parameter the fit did not refine is
told why there is no number, where the error used to repeat the name and stop. Reading a whole
series for such a parameter used to give an empty curve in silence, and now it says so. No fitted
number moves.

*Done.*
- `guides/limit.md` (anchor `guide-limit`; sub-anchors `guide-limit-series`, `guide-limit-equation`)
  runs from `examples/guides/limit.py`, which asserts every number it quotes.
- `src/rietx/_norow.py` words `RefinementResult.parameter`'s `KeyError` from the stages, the
  diagnostics and the mode a result stores. A stored result gives the same message.
- Siblings: `SeriesResult.trajectory` and `resolve_trajectory` warn on an empty curve and raise
  `KeyError` for a name that is no parameter. `to_table`'s refusal gives the cause.
  `RefinementTree.resolve` and `parametric_value` offer a near match.
- A defect found on the way: `parametric_value` refused every equation that reads another equation.
  It passes the definitions now, and they may come in any order.
- `next(p for p in ...)` became `.parameter()` in `reference/parametric.md` and
  `examples/guides/magnetic.py`.
- Skill: none, as the WP expected.

*Measured* (Windows, Python 3.12, `[dev]` venv). LaB6 at 300 K, true edge 4.1566 Å: a limit of
4.1580 Å changes nothing. A limit of 4.1560 Å ends on it, and Rwp goes from 4.1 % to 10.7 %. In a
joint fit a linear equation holds the limit and an expression passes it. A linear equation whose
starting line crosses the limit loses it too, ending at 4.16284 Å over 4.1615 Å. WP-1995 found that
(PR #2610), and it is confirmed here. Fast suite before the last merge of main: 22648 passed, 633
skipped, 45 xfailed, 1 failed. The failure was the length cap of `reference/parametric.md`, since
trimmed. The manual, example, audit and result-row files were run again on the merged tree, 628 passed and 1 skipped.
The five added tests cost 2.7 s. `tests.reader_output` is unchanged.

*Review.* `/code-review high --fix` found seven defects, all fixed. The worst were a warning that
offered another phase's cell for a correctly spelled path, and `tree[None]` raising
`AttributeError`.

*Generality.* `NOT_WALKED["_norow.py"]`: **holds**. "Would change the verdict: a module-level number
there, or a real parameter path that `help_key_for` (the name registry) misses, so a series refuses
it." Its suggested reason was adopted.

*Settled by Claude*, each checked blind by `decision-check`:
- A series path that names no parameter raises, and a real one with no row warns. Grounds: Rule 4 on
  a literal the call cannot honour. The first build only warned, and the checker's option replaced
  it. The alternative was a warning for both.
- A path no stage touched gets "fixed, or no such parameter", because a result does not list its
  model's fixed parameters. The alternative stores them, a format change for one message.
- The guide is a page of its own. The checker would cut its equation section as WP-2156's. It stays,
  because the task asked for the form that works today. WP-2156 § Inherited carries the pointer.
- `parametric_value("a", T=300)` stays a `TypeError`, and the docstring shows the dict. Accepting
  keywords would let a coordinate named `row` collide. A second agent failing on it reopens this.

*Left.* `qpa_`, `agreement_` and `magnetic_trajectory` still return empty curves, which their
docstrings give as an answer. `SeriesEntry.value` and `.stderr` return `None` by contract. A
one-pattern view of a joint result keeps no pattern index, so its message cannot name one.

*Next.* Nothing here. PR #2610 cuts its restraint guide's limit section to a link to
`guide-limit`. WP-2156 decides whether an expression should hold its target's limit.

- **2026-12-24** — Filed from the trial. No open WP owns either half: WP-1999 and WP-2302 are closed,
  and WP-2341's hold guide is about fixing a parameter. The two are one WP because one worked example
  shows both. *Next:* the message, which is the smaller half.
