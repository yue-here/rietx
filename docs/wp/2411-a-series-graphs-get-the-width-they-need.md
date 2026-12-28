# WP-2411 — a series' graphs get the width they need, watched or not

Milestone: gui-overhaul · Status: ✅ 2026-12-28 — a series opens graphs first, wide enough that nothing in Map is cut, and no Trends title is cut in a narrow window (PR #2664)
Depends on: 2410 soft (the tab strips, whose icons take part of the graphs' width)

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

### The ruling, and what was built

The maintainer, 2026-12-28, on the review page's question: "go with current UI best practice".
**Settled by Claude from that instruction: option (b), graphs first.** The survey above is the
practice: no program found gives a table beside the graphs more width than the graphs. The other
option, a table of 520 px in every window, would hide columns in a wide window that has room for them.

| | Reading | Default | Compact |
|---|---|---|---|
| The graphs, px | 696 | 668 | 640 |
| The table's least, px | 546 | 516 | 487 |
| The table whole, px | 790 | 745 | 701 |
| At 1228 px, graphs / table | 682 / 546 | 668 / 560 | 640 / 588 |
| At 1512 px, graphs / table | 722 / 790 | 767 / 745 | 811 / 701 |

- The widths are `split` in `lib/workflows.ts`, and `panelWidth` reads them. The atom table's need
  no longer reaches a workflow that shows no atom table. The job's floor of 520 px is the measured 516.
- The split follows the window's width and the text size until a person drags it. A dragged width
  wins and is kept with the project, as before.
- A Trends title takes more lines where it was clipped, and its panel keeps the plot it had. The axis
  name takes more lines too. The axis has at least two numbers.
- The Map's title could shrink to one letter, so that no control was cut. Its controls take a second
  row since WP-2368, so the title keeps 8 em. The other graphs' titles
  keep 9, which would fold Map and Waterfall into a menu at the very width the graphs open with. At
  Reading in a 1228 px window they do fold, since the graphs get 682 of the 696 px there.
- The Pattern title still gives way with an ellipsis at 382 px and shows the whole on hover. That is
  the maintainer's rule for a graph's title (`gui/STYLE.md`, 2026-11-09). The pattern's name stays whole.

## Tasks

- [x] Measure: what width each Series graph needs before a key, a title or a tick label is cut, at the
      three densities, and which run table columns are read during a run
- [x] Survey the practice above
- [x] Put the split to the maintainer with pictures, since a visual question is his. One option to
      draw: an opening width of the workflow's own, as Peaks and indexing has. Answered
      2026-12-28 (§ The ruling): [the review page](https://github.com/yue-here/rietx-review/blob/0e3c72cd0d4a2dd9ce880b7127c92571498163af/2411/README.md).
      Today 443 / 785 px at 1228 × 900; (a) a table of 520 px in every window; (b) graphs first, at
      least 668 px, and the table the rest between 520 and 745. The lean is (b)
- [x] The Trends titles, axis name and axis numbers, and Map's controls, hold at the graphs' floor
      (382 px), whatever the split (§ Context, the drawing's own faults)
- [x] Browser tests at 1228, 1512 and 382 px, in the project's own window. The watched window
      takes its widths from the same code, and the measurement found watching moves none

## Non-goals

The narrow, stacked window, which gives the graphs the whole width (WP-2410). A width a person
dragged, which wins as it does now.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_series_browser.py tests/test_gui_watching_series.py tests/test_gui_layout_browser.py
```

## Handover log

- **2026-12-28 (closed)** — The wider graphs are in main, and nothing is left to build here. PR #2664
  merged on 2026-12-28 at 02:02 UTC. This closes the file (PR #PRNUM).

  *Checked.* Every task is ticked and main holds the merge. The one older fault this work met, a 382 px
  window that scrolls sideways by 16 px at Reading, went to [2378](2378-the-gui-swap.md)'s mailbox.

  *Next.* None.
- **2026-12-28** — A series opens with its graphs wide enough to read, and at the narrowest window
  no Trends title or axis name is cut. The work is in PR #2664, which follows #2593 and
  replaces #2552.

  *Done.* Option (b), graphs first, on the maintainer's "go with current UI best practice"
  (§ The ruling). The three faults in the graphs' own drawing.

  *Measured* (`[dev]` venv plus playwright, Windows x86-64, Python 3.12): vitest 1386 passed; `svelte-check` 0 errors; the GUI's Python files
  that open no browser, with the audit, docs, manual and portability files, 1190 passed and 1 skipped;
  ten browser files, 163 passed, 10 skipped for want of Firefox and 2 failed. The 2 were cases that
  held the old split. With them changed, the three files concerned gave 73 passed. The manual built
  with warnings as errors.
  No full suite has run.

  *Gotchas.* A Trends canvas has `contain: size`. Without it the size it was last drawn at becomes the
  least height of its panel. A graph title's `min-width` decides where the choices beside it fold
  (`lib/foldline.ts`), so a change there is checked at the width the graphs open with.

  *Not done.* A watched window has no browser case of its own here. At Reading a 382 px window scrolls
  sideways by 16 px, since the graphs' floor there is 398: an older fault, left as it is.

  *Next.* The merge, after #2593.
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
