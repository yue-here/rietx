# WP-2334 — a pattern with no counts in its fitted channels is refused by name

Milestone: unscheduled · Status: ✅ 2026-12-04 — every fitting door refuses a pattern with no counts in its fitted channels, by name (PR #2013)
Track: What fires, and what stays silent
Depends on: —

## Goal

A fit, stage, suggestion, joint fit, replay or GUI preview on a pattern whose
fitted channels all hold zero counts raises a `ValueError` before any work.
The message names the door, says which channels were asked about, and, where
the pattern does hold counts elsewhere, where they are and which setting left
them out.

## Context

**Found** by another ghostshift runner on 2026-12-03: `Refinement.fit` on a
pattern whose counts are all zero raised a bare `ZeroDivisionError` from
`rietx.optimize.statistics.compute_statistics`, at
`rwp = sqrt(Σw·d² / Σw·y²)`. Smallest call:

```python
tt = np.arange(3.0, 24.0, 0.01)
pat = PatternData(two_theta=tt.tolist(), intensity=[0.0] * len(tt))
Refinement(make_lab6(), Instrument.debye_scherrer(wavelength=0.4), history=False).fit(pat)
```

It raised after the first stage had solved, from `_solve_stage`'s stage Rwp.

**The class.** Rwp and the expected R divide by Σw·y², Rp by Σ|y|
(McCusker et al. 1999 eqs 1-5). On the fitted channels both are zero exactly
when every fitted count is zero, since every fitted channel has a positive
weight: σ ≤ 0 leaves the fit under `nonpositive_sigma="exclude"` and is
Poisson-weighted under `"poisson"` (WP-1952). Three ways reach it:

1. an all-zero pattern (a blank export, a dark frame, a reader given the
   wrong column);
2. counts only outside `two_theta_limits` or inside the excluded regions;
3. counts only on channels the σ rule left out.

A fitted range with *no* channels (every channel excluded or σ ≤ 0) is
already refused by `compile_model` as "fewer than 10 points remain in the
fit range", which names the σ rule when that was the cause. χ² normalises by
`max(N − P, 1)` and never divides by zero.

**Probed** with an all-zero pattern at every public entry
(`~/.cache/ghostshift/rietx/zero-pattern/probe.py`, on the tree at 5060786a6):

| Entry | Before | After |
|---|---|---|
| `Refinement.fit`, rietveld / lebail / pawley | ZeroDivisionError | ValueError, named |
| `Refinement.run_stage` (and `cherry_pick`, which calls it) | ZeroDivisionError | ValueError, named |
| `Project.fit` | ZeroDivisionError | ValueError, named |
| `MultiHistogramRefinement.fit` | ZeroDivisionError | ValueError naming the histogram |
| `refine_sequential` | ZeroDivisionError | each zero pattern's fit raises; the `on_error` policy decides |
| `Refinement.suggest` | returned gains of ~1e17 | ValueError, named |
| GUI `POST /api/preview` (`gui.preview.evaluate`) | ZeroDivisionError (a 500) | `GuiError` 400 in the fit's words |
| `replay` | not probed; reaches the same `compute_statistics` | ValueError, named |
| `Refinement.predict` | evaluates | evaluates (compiles on zeros by design) |
| `background.diagnose`, `select_chebyshev_order`, `select_arpls_lambda`, `auto_background`, `detect_peaks`, `pick_peaks`, `index_pattern`, `plot_pattern` | return | unchanged |

**Where the check sits.** Not in `compile_model`: `Refinement.predict`
compiles on a grid of zeros by design, and so does the tests' `synthesize`.
So `schemas.pattern.require_counts(pattern, where, two_theta_limits=)` sits
at each door beside `require_intensity_basis`, and asks
`project.fitted_mask`, the one authority for which channels a run fits
(WP-1033). `compute_statistics` keeps a backstop `ValueError` for a caller
that reached it another way.

**A series** is not refused up front. Each pattern's `Refinement.fit` raises
before any work, so a zero frame mid-series (a beam dump) goes to the
caller's `on_error` policy: under the default `"carry"` it lands on
`SeriesResult.failures` with the message, and the chain goes on (probed:
`[good, zero, good]` → two entries, one failure at index 1).

The tier of each rule this WP adds: none is a heuristic. The refusal tests
an exact zero, and the arithmetic settles it (DESIGN-RULES Rule 1, first
kind: no competent refiner fits an empty pattern). It adds no diagnostic
code, threshold or default, so `_audit` gains no row.

## Non-goals

- `report.layer0`'s `Region.local_rwp` reads `0.0` for a region whose
  channels all hold zero counts inside an otherwise valid pattern. That
  statistic is unmeasurable there and should be `None`. Making it so changes
  a schema field's type (a `SCHEMA_VERSION` note) and two GUI panels that
  format it (`gui/src/next/Report.svelte`, `gui/src/panels/Report.svelte`,
  and a rebuilt dist), so it went to WP-2004's `### Inherited` (the open WP
  over `report/`), not into this one.
- `layer0.lebail_gap`'s `rwp_lebail = 0.0` when Σw·y² = 0 is now
  unreachable: the doors refuse that pattern first. Left as it is.
- `Region.chi2_share` reads `0.0` on a fit with zero residual. That is a
  division by the misfit, not by the counts, so it is another class.
- The peak-picking, indexing and background entries return on an all-zero
  pattern without dividing by zero. Whether they should refuse it too is a
  separate question; they build no agreement index.

## Tasks

- [x] `schemas.pattern.require_counts` and the `compute_statistics` backstop
- [x] The doors: `Refinement.fit`, `run_stage`, `suggest`, `replay`,
      `MultiHistogramRefinement.fit` per histogram, GUI preview
- [x] Tests: `tests/test_zero_counts.py` (the misuse call, each lever, the
      joint fit, predict unchanged, the backstop, the GUI preview)
- [x] Skill: none. The refusal names its fix in the package's own output,
      the cheapest place that holds it (WP-1338).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_zero_counts.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
.venv/bin/python -m tests.reader_output
```

## References

- McCusker, Von Dreele, Cox, Louër & Scardi (1999), *J. Appl. Cryst.* **32**,
  36-50, eqs 1-5 (Rp, Rwp, Rexp).

## Handover log

- **2026-12-04** — closed (ghostshift runner, PR #2013). A pattern whose fitted
  channels hold no counts can no longer be fitted by mistake. Every door that
  fits against data refuses it before any work and says why, and when the
  counts lie outside the fitted channels it says where and which setting to
  change. Before, the same call solved a stage and raised a bare
  ZeroDivisionError, and `suggest` returned gains near 1e17 as if they meant
  something. No pinned number, golden or default moved: the check fires only
  on a pattern that used to raise.
  - *Done.* `schemas.pattern.require_counts` (asks `project.fitted_mask`), at
    `fit` (top of the method, before the refit state is dropped), `run_stage`,
    `cherry_pick`, `suggest`, `replay`, `MultiHistogramRefinement.fit` per
    histogram and `gui.preview.evaluate` (as a 400 `GuiError`).
    `compute_statistics` raises a `ValueError` backstop, worded apart for a
    NaN Σw·y². `tests/test_zero_counts.py`, 12 tests.
  - *Review* (`/code-review high --fix`): five findings, all taken. The fit's
    check moved from `_fit_pass` to the top of `fit()`, because a refusal there
    had already cleared the converged-refit key and, under the Le Bail
    alternation, attached a run recorder. `cherry_pick` names itself. The
    lever list says "and" when no one setting alone reaches a count. A NaN
    gets its own wording. The docstring lists the n ≤ 2 `None`s.
  - *Measured.* Fast selection, `[dev]` venv, macOS arm64: 16722 passed,
    480 skipped, 31 xfailed before the review fixes; on the final tree with
    origin/main merged, 16723 passed, 480 skipped, 31 xfailed. The +1 is the
    review's added test. The 12 added test cases cost 0.10 s together (local junit).
    `python -m tests.reader_output`: exit 0, unchanged against the merge-base.
    Vale: 0 errors. A series `[good, zero, good]` under the default
    `on_error="carry"` returned two entries and one failure at index 1 carrying
    the refusal.
  - *Settled.* A series is not refused up front; each zero pattern goes
    through `on_error` (Rule 5 *Convention*: that policy already governs a
    pattern whose fit raises). The check is at the doors, not in
    `compile_model`, because `predict` compiles on zeros.
  - *Not generalised.* `Region.local_rwp = 0.0` on a zero-count region went to
    WP-2004's `### Inherited`. `chi2_share` on a zero residual and the
    peak-picking, indexing and background entries are out of the class
    (Non-goals).
  - *Next:* none here. WP-2004 owns the Layer-0 follow-up.

- **2026-12-04** — created. No open WP owns this: the index's open rows and
  the open issues and PRs carry nothing on zero counts or ZeroDivisionError
  (searched `zero`, `ZeroDivisionError`, `empty pattern`).
