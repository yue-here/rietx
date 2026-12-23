# WP-2411 — a series' graphs get the width they need, watched or not

Milestone: gui-overhaul · Status: 🔄 2026-12-23 — measured and surveyed; the split waits on the maintainer (PR #2552)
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

**Practice.** `docs/practice.md` § What a program shows beside a running series (2026-12-23). The
graphs get half the window or more, or a window of their own (GSAS-II's opens at 700 × 600 px).

**What was measured** (main at a46df2922, chromium 1259, 2026-12-23). The data are ten simulated
fluorapatite patterns from the packaged example, `fap_025C` to `fap_700C`, fitted both ways. The
width was swept from 860 to 360 px in steps of 4, watched and not, and the ink of every word and
canvas label was compared with the box that clips it. Watching moves no width.

| Smallest width with nothing cut, px | Reading | Default | Compact |
|---|---|---|---|
| Pattern: its title, "at 700 °C, 10 of 10, Rwp 5.83 %" | 516 | 492 | 472 |
| Trends: a phase plot's title with "walks differ by up to <0.1 esd" | 620 | 596 | 568 |
| Map: the pattern's name and coordinate beside its controls | 696 | 668 | 640 |
| Run table, up to Started from | 546 | 516 | 487 |
| Run table, every column of a finished two-way series | 790 | 745 | 701 |
| Run table of a one-way series, the default | 449 | 425 | 401 |

- During a run the filled columns are #, Pattern, the coordinate, Rwp, 2nd Rwp and Started from.
  Largest walk gap stays empty until the record is read at the end, and it is 229 px of the 745.
- Today's split at 1228 × 900 is 443 / 785 watched, and 435 / 793 in the project's own window, where
  the atom table's need (`tableNeed`) widens a panel that shows no atom table. At Reading it is
  404 / 824. At 1512 px it is 727 / 785 and 669 / 843.
- At 443 px the Pattern title is cut, the Trends axis has one number, and Map loses its title, Show all
  and the profile beside it. Show all is past the edge under 524 px and Cuts under 448, with no other
  way to reach either. Map draws no side profile under 552, by its own rule (`W >= 520`).

**Which part is at fault: both, and the split first.** A wider graph cures all of that but one. Three
faults are the drawing's own:

- The Trends axis name is cut at every width, at Reading and Default: "Temperature (°C)" is 3 px wider
  at Default than its box in the 112 px key lane.
- At the 382 px floor, and wherever a person drags under the widths above, a phase plot's title is
  clipped mid-letter with no ellipsis and no tooltip.
- The Trends axis has one number under 488 px, and Map's title line pushes its last controls off.

**The key does not cover a title in this build, at any width from 360 px up.** It has had a lane of
its own since `501aaf7fa` (2026-11-24). The report of 2026-12-20 was tried again on a LaB6 ramp, one
way and both ways, at 1228 × 900 and all three densities, and "LaB6 …" was not seen either: the title
clips inside "walks differ by up to". The phase name in the Pattern graph's margin is cut to the margin
by an earlier ruling (`gui/STYLE.md` § Plots), so it is no fault here.

## Tasks

- [x] Measure: what width each Series graph needs before a key, a title or a tick label is cut, at the
      three densities, and which run table columns are read during a run
- [x] Survey the practice above
- [ ] Put the split to the maintainer with pictures, since a visual question is his. One option to
      draw: an opening width of the workflow's own, as Peaks and indexing has. **Waits on the
      maintainer**: [the review page](https://github.com/yue-here/rietx-review/blob/0e3c72cd0d4a2dd9ce880b7127c92571498163af/2411/README.md).
      Today 443 / 785 px at 1228 × 900; (a) a table of 520 px in every window; (b) graphs first, at
      least 668 px, and the table the rest between 520 and 745. The lean is (b)
- [ ] The Trends titles, axis name and axis numbers, and Map's controls, hold at the graphs' floor
      (382 px), whatever the split (§ Context, the drawing's own faults)
- [ ] Browser tests at 1228×900, watched and not

## Non-goals

The narrow, stacked window, which gives the graphs the whole width (WP-2410). A width a person
dragged, which wins as it does now.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_series_browser.py tests/test_gui_watching_series.py tests/test_gui_layout_browser.py
```

## Handover log

- **2026-12-23** — The graphs of a series are too narrow because the window is divided for another
  view's table, and that is now measured. Map needs 668 px and gets 443 in a 1228 px window, while the
  run table uses 516 of its 785 px during a run. Three smaller faults are in the graphs' own drawing,
  and no division cures them. The reported key over a title could not be made to happen again. Nothing
  in the window has changed. PR #2552, docs only.

  *Done:* tasks 1 and 2, and the pictures of task 3. The numbers are in § Context, the survey is in
  `docs/practice.md`.
  *In flight:* task 3 waits on the maintainer's choice.
  *Gotchas:* the numbers rest on 8-character file names, and a longer name or phase needs more. The run
  table's file names stop at 24 characters. The trial change was one line in `next/Frame.svelte`'s
  `opening`. A real one belongs in `lib/workflows.ts:panelWidth`, where `tableNeed` should stop
  reaching a workflow that shows no atom table, and needs its widths at each density. At Reading,
  546 + 696 is 14 px more than 1228, so there one side gives way.
  Next: the maintainer's pick on the review page, since it decides what the build aims at. Then the
  split with its browser tests, and then the drawing at the floor, which needs pictures of its own.
- **2026-12-21** — Filed from WP-2409 item 2 at the maintainer's request, and nothing is built. No
  open WP owns it: WP-2409 closes with this filing, and the Series workflow's own WP-2243 is closed.
  Next: the measurement, because it says whether the split or the graphs' own drawing is at fault.
