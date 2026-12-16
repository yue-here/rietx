# WP-2243: the series workflow at `/next`, finished

Review pictures for [WP-2243](../2243-the-series-workflow.md), task 18. The page is `/next` at
1440 × 900, two pixels per CSS pixel. The data are the 17 CuCr₂O₄ patterns of
`tests/data/seqrefine_cucr2o4` (7 to 289 K), the same ramp the prototype draws. Every state was
reached by clicks in chromium on 2026-12-16, on the build of the commit that last changed this
page, after Yue's second look. The earlier pictures and the questions they asked are [the record](record/README.md), and task 8a's
rounds are on [their own page](task8a/README.md).

## What to decide

1. **Is the series workflow finished?** Every task is built. Your look at these screens closes
   the piece, and the new page can then replace the old one as far as series go.
   Lean: yes. The numbers match the prototype's run of the same ramp.

2. **The scan list as a dialog.** (a) As built, a dialog over the page, like New project and
   Export. (b) A list inside the Patterns step, which would push the step's table down.
   Lean: (a), because nothing on the page moves.

3. **A saved Map with no cut set.** (a) As built, the picture leaves out the side profile and the
   map takes its width. (b) The picture matches the screen, with its "Click the map to set a
   cut" hint. Lean: (a), because the hint means nothing in a figure.

4. **Several patterns drawn together.** (a) As built, their observed counts lie on one scale with
   no offset. (b) Each is raised a step above the last. Lean: (a), because a shifted or growing
   peak reads straight off, and the Map's Waterfall is already the raised view.

They are drawn below, under Scans in a file, Saved pictures and Several patterns together.

## What changed after the looks so far

- The pattern no longer reads as two. The chart drew only the highest and lowest point in each
  column of pixels, which left a noisy background hollow. It now fills between them.
- Several files can be selected, and the Pattern graph draws them together.
- The Run table has one column for each number, with decimal points in line. The heading is
  "2nd Rwp (%)", beside "Rwp (%)".
- "Gap (esd)" is now "Largest walk gap (esd)". It says which value the gap is of, with the phase
  by number. A key under the table gives each number's name.
- A long phase name is cut with "…" in Results. Before, it pushed the values out of sight.
- Patterns drawn together take even steps through the Map's colours, however many there are.
- First fit no longer says what it starts from, because the answer is always the project's
  current values. The tables say "starting model" where they said "model".
- First fit names each phase's method where they differ, as "CuCr2O4 (Rietveld) + Al (Pawley)".

## Patterns

Seventeen files added at once. Each temperature came from its file's header. Nothing was typed.

<img src="gui-1-patterns-light.png" width="840">

### Several patterns together

A click on a file draws that file. ⌘-click (Ctrl on Windows and Linux) adds one, and Shift-click
takes every file up to it. Here three are selected and zoomed. The zoom stays as the selection
changes.

<img src="gui-1b-three-light.png" width="840">

All 17, in the same colours.

<img src="gui-1c-all-light.png" width="840">

### The Map before any fit

The Map draws the observed patterns as soon as files are loaded.

<img src="gui-1d-map-before-light.png" width="840">

## First fit

The first pattern fitted alone, before the series.

<img src="gui-2-first-fit-light.png" width="840">

## Run

The page was reloaded after the run. The two walks' Rwp sit side by side. The last column gives the refined value on which the walks differ most at that pattern, and by how many esd.

<img src="gui-3-run-light.png" width="840">

## Results

The summary gives the largest walk gap and the largest step, each with its temperature in K.

<img src="gui-4-results-light.png" width="840">

## Trends

Reached by Plot beside the largest step. From 122.73 K up, b and c are equal within the fit and their esds run off the panel: the orthorhombic model is still fitted where the cell has become tetragonal.

<img src="gui-5-trends-light.png" width="840">

## Map

A cut at 12.779° 2θ, clicked on the map. Show all now sits inside the pane.

<img src="gui-6-map-light.png" width="840">

## Scans in a file

New. Adding a file of 24 scans lists them, all ticked. The file is simulated.

<img src="gui-7-scans-light.png" width="840">

## Saved pictures

New. A right-click on Trends or on Map offers Save image… and Copy image. The picture leaves out
the pointer's marks, the close buttons and the page around it.

| Trends | Map, with no cut set |
|---|---|
| <img src="gui-8-saved-trends-light.png" width="420"> | <img src="gui-8-saved-map-light.png" width="420"> |

<details>
<summary>Dark theme</summary>

| | |
|---|---|
| `gui-1-patterns`<br><img src="gui-1-patterns-dark.png" width="420"> | `gui-2-first-fit`<br><img src="gui-2-first-fit-dark.png" width="420"> |
| `gui-3-run`<br><img src="gui-3-run-dark.png" width="420"> | `gui-4-results`<br><img src="gui-4-results-dark.png" width="420"> |
| `gui-5-trends`<br><img src="gui-5-trends-dark.png" width="420"> | `gui-6-map`<br><img src="gui-6-map-dark.png" width="420"> |
| `gui-7-scans`<br><img src="gui-7-scans-dark.png" width="420"> | `gui-1b-three`<br><img src="gui-1b-three-dark.png" width="420"> |
| `gui-1c-all`<br><img src="gui-1c-all-dark.png" width="420"> | |

</details>
