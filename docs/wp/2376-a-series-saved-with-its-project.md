# WP-2376 — a series saved with its project

Milestone: gui-overhaul · Status: 🔄 2026-12-16 — claimed by @yue-here (ghostshift runner)
Depends on: 2243 soft (the workflow that stages and shows a series)
Priority: P2 2026-12-16 — a run of minutes to half an hour is lost on closing the project, and every program surveyed keeps it

## Goal

A series survives closing the project. Reopening a project brings back the list of patterns
with their coordinates, the walk's settings and the numerical results. The curves are not
stored: they are recomputed when a pattern or the Map is shown.

## Context

Yue ruled on 2026-12-16, in chat: "save without curves", since "the computational cost of
recomputing the codes is actually not that high and will save a lot of storage for the
users." WP-2243 Q10 carries the question's history. The swap of the new page for the old does
not wait for this: today's GUI loses a series the same way.

**What is lost now.** A GUI series lives in session memory. Measured 2026-12-03: after a run, a
closed and reopened project stages no patterns and serves `NO_SERIES_RESULT`, and the run's
only trace in the `.rex` directory is its telemetry record.

**What the ruling rests on.** Measured 2026-12-16 on three patterns of the CuCr₂O₄ ramp
(`tests/data/seqrefine_cucr2o4`, 12 799 points, two phases; arm64 macOS, `[dev]`, load 11):

| | per pattern |
|---|---|
| a warm fit, both walks' cost | 5.7 s |
| `refine.replay` of the pattern's last node | 0.10 s |
| the replayed curve against the fit's, largest difference | 0 exactly, Rwp too |
| a full result as JSON, curves included | 0.92 MB |
| the numerical answer (`SeriesResult`, both walks) | 0.026 MB |
| the pattern file | 0.42 MB |

So 200 such patterns store about 90 MB, nearly all of it the data files, and the Map's first
draw of all 200 costs about 20 s of recomputing on one thread. That first draw needs a progress
state or a cache, and is this WP's to design.

**Practice.** GSAS-II 5.8.4 stores the curves: each histogram in the `.gpx` holds x, observed,
weight, calculated, background and difference (`GSASIIstrIO.py`, `data[0][1][1] =
histogram['Data']`, checked (source)). FullProf writes a `.prf` of them per pattern and makes
it optional on the sequential command line (`docs/practice.md`, checked (docs)). rietx already
departs from that for a single fit, where a history node stores state and never curves
(root CLAUDE.md § Conventions), so this follows the package's own convention (Rule 5).

**What the format must hold.**
- The pattern files, copied byte for byte with their reader call, as `DataRef` does for the
  project's own pattern. A file of several scans is stored once and named by several members
  (WP-2243 Q12).
- Each member's coordinate and label, the axis name, the order, the carried globs and the held
  groups.
- The `SeriesResult`, and per pattern the state a replay needs. `SequentialRefinement` keeps
  per-pattern trees only under `history=True`. A Le Bail or Pawley member also needs its
  extracted intensities (`ReflectionState`), since they are path-dependent and cannot be
  recomputed from the parameters.
- Whether the saved answer is stale against the list, which the page shows as "Changed since
  this run".

**The tier of each rule this WP adds** (WP-2014): no threshold or automatic action is planned.

## Questions for the maintainer

- The layout inside the `.rex` directory and its version, with the write-up of what an older
  rietx does on opening such a project. A stored-format change is Yue's
  (`docs/rulings.md`), and his ruling above settles only what is stored.

## Tasks

- [ ] 1. The format, proposed with one written example, to Yue.
- [ ] 2. Write and read it; the series staged and answered again after a reopen.
- [ ] 3. Curves recomputed on demand for Pattern, and for the Map with a visible wait.
- [ ] 4. A round trip on a Rietveld, a Le Bail and a Pawley series, each replayed curve against
  the fit's own.
- [ ] 5. The manual's GUI chapter and the compatibility page.
- [ ] Skill: none expected; re-check if the Python API gains a verb for it.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_series_trace.py tests/test_project.py
.venv/bin/python -m pytest tests/test_gui_series_browser.py   # local: CI runs no browser test
```

## Handover log

- **2026-12-16** — filed from WP-2243's session on Yue's ruling. No open WP owns it: WP-2243
  listed saving as a non-goal, and the milestone's record defers external annotations until it
  lands. Curves and sizes measured on the tree at `2e2ceb3a7`.
