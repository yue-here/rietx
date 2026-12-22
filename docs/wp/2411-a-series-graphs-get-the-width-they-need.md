# WP-2411 — a series' graphs get the width they need, watched or not

Milestone: gui-overhaul · Status: ⬜
Depends on: 2410 soft (the tab strips, whose icons take part of the graphs' width)
Priority: P3 2026-12-21 — a drag fixes it for one window, and no number is at stake

## Goal

The Series workflow opens with its graphs wide enough to read, in a person's window and under
`rietx gui --watch`. The run table keeps the columns a person needs to follow the run. No graph's
key covers a title, and no title is cut.

## Context

**Source.** The trial of the live viewer, 2026-12-20 (WP-2409 item 2). The maintainer, 2026-12-21:
"File the series graphs as another piece of work in the GUI track." It was not covered by the
2026-12-21 ruling on WP-2409's other items.

**What was seen.** Under `rietx gui --watch` on a series, in a 1228×900 px window with nothing
stored in the page's settings, the Pattern, Trends and Map graphs got about 440 px and the run table
about 780 px. The Trends key covered the Rwp plot's title. The phase plot's title was cut to
"LaB6 …". The split is the model panel's default of 785 px (`MODEL_DEFAULT`, `next/Frame.svelte`),
which the Parameters table asked for (WP-2388) and the Series workflow inherits. The Peaks and
indexing workflow already has a width of its own, 952 px, through `panelWidth` in `lib/resize.ts`.

**Practice.** Not yet surveyed. The practice to read is what a program shows beside a running series:
TOPAS's launch mode, GSAS-II's sequential results, FullProf's and MAUD's batch views, and the
split a data-browsing tool such as DAWN opens with. Record it in `docs/practice.md`.

## Tasks

- [ ] Measure: what width each Series graph needs before a key, a title or a tick label is cut, at the
      three densities, and which run table columns are read during a run
- [ ] Survey the practice above
- [ ] Put the split to the maintainer with pictures, since a visual question is his. One option to
      draw: an opening width of the workflow's own, as Peaks and indexing has
- [ ] The Trends key and titles hold at the graphs' floor (382 px), whatever the split
- [ ] Browser tests at 1228×900, watched and not

## Non-goals

The narrow, stacked window, which gives the graphs the whole width (WP-2410). A width a person
dragged, which wins as it does now.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_series_browser.py tests/test_gui_watching_series.py tests/test_gui_layout_browser.py
```

## Handover log

- **2026-12-21** — Filed from WP-2409 item 2 at the maintainer's request, and nothing is built. No
  open WP owns it: WP-2409 closes with this filing, and the Series workflow's own WP-2243 is closed.
  Next: the measurement, because it says whether the split or the graphs' own drawing is at fault.
