# WP-2430 — a series started from a single fit keeps what the fit was told

Milestone: gui-overhaul · Status: 🔄 2026-12-28
Depends on: 1441 (the `constrain` hook a series re-declares ties with), 2243 (the workflow)
Priority: P1 2026-12-28 — a tie set in a single fit was dropped by the series with no word, so the phase scales a user quotes were wrong

## Goal

A series run in the window fits every pattern under the ties, the named variables and the
fixed values of the project's own fit. The Series page says what the series starts from, it
lists what the run frees, and the graph shows the last finished fit while the run goes on.

## Context

Yue tested the window on 2026-12-28 and wrote two notes:

> Interaction between single fits and series is unclear (confirmation that single fit is brought into series?)

> The fit pattern should persist on screen during series fitting—at the moment only the raw data can be seen and it immediately shifts to the next data after the fit is done

The first note led to a defect. `GuiSession.run` built the series and the First fit from the
project's `Structure` and `Instrument` alone. A tie lives on `Refinement._ties` and a named
variable on `Refinement._variables`, and neither is in the models. On `seqrefine_cucr2o4`, a
CuO scale tied to 0.1 of the CuCr₂O₄ scale came back at 0.156, 0.168 and 0.170 of it on the
first three patterns, with no diagnostic.

Seams: `gui/session.py` (`run`, kinds `series_first` and `series`; `series`), `gui/series.py`
(`refined_groups`), `gui/src/next/Series.svelte`, `seriespattern.ts`, `seriesrun.ts`. The
library's half is `SequentialRefinement.fit(constrain=(index, ref))` (WP-1441): it is called
once per fit, ladder rungs and `verify_steps` refits included, before a variable's value is
carried.

No threshold, default or automatic action is added, so nothing enters `rietx._audit`.

### What a series takes from the project's fit

Every fact on a `Refinement` or a `RefinementState` that is not in the two models:

| Fact | Before | Now |
|---|---|---|
| Ties, formulas included (`_ties`) | dropped, no word | declared on every pattern and on the First fit |
| Named variables, their limits and their fixed or refined setting (`_variables`) | dropped, no word | declared before the ties, then carried by value under `carry` |
| Fixed values (`Parameter.vary`, WP-2341) | on the models, so carried | the same; verified on every pattern |
| Restraints, a manual background, a phase's held intensities | on the models, so carried | the same |
| Plan, mode, 2θ limits, excluded regions | read from `project.json` | the same |
| The site count of a split pair that has collapsed onto its special position (`_answer_split`, WP-2418) | dropped: the atom counted at half | declared where the start still stands on that site |
| The wavelength the file stated (`_declared_wavelengths`), which `WAVELENGTH_CALIBRATION` measures from | the refined one | the project's |
| Le Bail and Pawley intensities of the last fit (`reflections`) | not taken | not taken: pattern 1 extracts its own, as a first fit of it does. A starting value only |
| `free_paths` | not taken | not taken: a plan replaces them, as in a single fit |

**The Python call has the same loss.** `SequentialRefinement(ref.structure, ref.instrument)`
and `refine_sequential` take two models and cannot see the `Refinement` they came from. A
script that ties two scales, fits, and then starts a series from the fitted models loses the
tie unless it passes `constrain=`. Nothing tells the caller. This WP reports it and does not
redesign it: see § Open.

## Non-goals

- No change to the Python series call (§ Open).
- The scrubber and trace annotations are WP-1317's.

## Tasks

- [x] 1. Ties and variables reach the First fit and every pattern of a series, with the siblings above.
- [x] 2. "Refined in each pattern" lists what the run frees, and a tied group says what it follows.
- [x] 3. The graph keeps the last finished fit while following a run.
- [x] 4. Patterns and First fit say what the series starts from.
- [x] Tests, with each new one failing on the code before.
- [x] Skill: none. The loss was in the window; the skill's series file already teaches `constrain`.

## Rulings

- **What the graph shows while a run goes on. Settled by Claude under Yue's note of
  2026-12-28** (the second note above). The graph keeps the last finished fit, its data, its
  curve and its difference under its own pattern's name, until the next fit lands. The table
  still marks the pattern being fitted. The alternative was the next pattern's data under the
  old curve, which draws one pattern's fit over another's counts.

## Open

- **Yue's: the words and the place of "Starts from".** Built as a first version; pictures were
  taken for review.
- **Yue's: the longer "Refined in each pattern" list.** The old list knew scales, cells,
  background, zero, displacement and profile. It now shows whatever the plan frees, so a plan
  that refines atoms, size, strain or texture adds one row for each such group.
- **Trends still draws nothing until the run ends.** It reads the finished `SeriesResult`.
  Drawing each fit as it lands needs the server to answer with a partial record, and the
  page to hold a record that grows. That was judged too large for this WP. A watched series
  already reads its landed fits (`readLanded`, WP-2391), which is the shape to copy.
- **A Python series started from a `Refinement`.** Whether `refine_sequential` should take the
  `Refinement` itself, or say that a tie is not coming along, is a question about a top-level
  API and belongs to Yue.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_series_browser.py -n 6 --dist loadgroup
npm --prefix gui test && npm --prefix gui run check
```

A tie of two scales holds its ratio in the First fit and on both patterns of a two-pattern
series. In a three-pattern run watched in a browser, the graph holds a calculated curve from
the first landing to the end.

## References

WP-1441 (issue #376), WP-2243 task 9 and 10, WP-2341, WP-2418.

## Handover log

- **2026-12-28** — created. No open WP owned it: 2411, 2243, 2376 and 1441 are closed, and
  1317 (open) covers the trace and its annotations alone.
