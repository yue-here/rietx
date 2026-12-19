# WP-2243: the series strip as built (B), Lines on a long series, and Q11

Review pictures for `../../2243-the-series-workflow.md`. On 2026-12-04 Yue picked strip B
("I like B for 2002."), and the strip is now built in the page. Every picture is the
rebuilt page at `/next`, driven by clicks in Chromium, 1440 × 900, on synthetic data. The
round-2 prototypes of A and B are in this folder's history at commit `3823e5b95`, and
round 3's two drawn options for Lines at commit `edd349e5b`.

## No open question

This page asks nothing. The questions these pictures raised were ruled, and [WP-2243](../../2243-the-series-workflow.md)'s handover log records each.

## Round 3, built (2026-12-04)

Yue's words: "2002: 1. shrink. 2. your call." Nothing on this page waits on a decision.

1. **Lines on a long series (Q6): shrink.** With Lines on, Trends joins neighbouring
   points with a segment that stops short of each marker. The gap is 3 px, shrunk to a
   third of the room between the two markers' edges where that is less. A segment drops
   only where the markers touch. At 200 patterns on a 1296 px panel, neighbouring markers
   sit 5.9 px apart and are 5.6 px across. Lines now draws 397 of the 398 segments, where
   the 3 px gap drew 176. On the flat stretches the shrunk segments are under a pixel
   long.
2. **The switch between coordinate and pattern number: on the strip's axis.** Yue
   delegated this call, and it is settled on the page's lean. The axis label at the
   strip's bottom left is now a menu, "Against", with the coordinate's name and Pattern.
   One choice sets the strip, Trends and the Map alike, and the control sits under all
   three. Trends' title line no longer carries it. The alternative was keeping it on
   Trends, where the Map and the strip followed a control on another tab.

### Lines at 200 patterns, as built (the left third of the panel, at 2×)

| Light | Dark |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-200-built-light.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-200-built-dark.png" width="400"> |

<details><summary>The whole windows</summary>

![Lines at 200 patterns, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-200-built-window-light.png)
![Lines at 200 patterns, whole window, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-200-built-window-dark.png)

</details>

### The Against menu on the strip's axis

| Light | Dark |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-against-light.png" width="655"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-against-dark.png" width="655"> |

## Settled by Claude (no decision needed)

- The count of a fit's problems is labelled **Warnings** and counts the warning and error
  levels. Grounds: convention. The Results table's Warnings column counts exactly those.
- A blank frame (background only) still gets **no verdict**. Grounds: Rule 1. No measured
  threshold says what a blank frame is, so the Map stays the check.
- The pattern under the pointer is read in the **status bar**, where round 2's prototype
  drew a floating tip. Grounds: `gui/CLAUDE.md` § Plot, "the hover readout is a strip,
  never a box".
- The hatch marking a value's largest step is drawn in the chrome line colour
  (`--line-strong`). It was the recessive `--muted` until the code review. Grounds:
  `gui/CLAUDE.md` § House style, "A mark that is not data never borrows the recessive
  `--muted`" (dotted `--muted` is the excluded-region edge).

## Strip B as built

The series is 40 synthetic patterns cooling from 900 K. Four events are planted in it: a
background step at pattern 9, a blank frame at 15, a second phase from 21 and a transition
at 31. Pattern 31's file reads zero counts, so its fit fails. Pattern 15 is selected (the
orange band and the thumb above it).

Closed, the strip is three rows under the graph:

- **The lead lane.** It plots one number per pattern against the pattern's place in the
  series. The menu on its label switches it between the coordinate, each value Trends
  plots and Rwp. The coordinate is the default, so a gap or a reversed ramp shows at once.
  A pattern the run flagged draws a line through it: solid red where the fit failed,
  dashed red where it diverged and seeded nothing, dotted where it restarted from the
  model.
- **The warnings rug.** A bar per pattern, as tall as its count of warnings.
- **The axis.** It reads in the coordinate, or in pattern numbers. Its label is the
  Against menu that switches the strip, Trends and the Map together.

A drag along the strip moves the selected pattern, and the graph above follows it. So do a
click, ← and →, Page Up and Page Down (a tenth of the series), Home and End. The status bar
names the pattern under the pointer, with its coordinate, Rwp, warnings and any flag. A
screen reader reads the strip as a slider.

The ⌃ at the right opens the drawer over the bottom of the graph. Every other number the
run records per pattern gets a lane there: the coordinate or the lead it replaced, each
value Trends plots, Rwp, GoF, iterations, where a fit started from the model, warnings and
the flags. A line above the lanes names the flags this run raised. A value lane hatches
its largest step between neighbours, with the size in esd. Here cell a jumps 19.9 esd at
836 K.

| What | Light |
|---|---|
| **Closed, the coordinate in the lead lane.** The pointer rests on pattern 31, and the status bar reads "T030 · 31 of 40 … Flagged failed". | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-x-light.png" width="655"> |
| **Lead lane on cell a.** The failed pattern leaves a gap, and the hatched band marks the largest step. | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-value-light.png" width="655"> |
| **Lead lane on Rwp.** Rwp climbs from pattern 21 and steps up after the transition. | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-rwp-light.png" width="655"> |
| **Under Trends, Against set to Pattern** from the strip's axis menu. Trends and the strip read pattern numbers. | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-index-light.png" width="655"> |
| **The drawer open.** The graph keeps its height, and the drawer covers its bottom. | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-open-light.png" width="655"> |

<details><summary>Dark, and the whole windows</summary>

| What | Dark |
|---|---|
| Closed | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-x-dark.png" width="655"> |
| The drawer open | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-open-dark.png" width="655"> |

![Closed, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-x-window-light.png)
![Closed, whole window, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-x-window-dark.png)
![Open, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-open-window-light.png)
![Open, whole window, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-open-window-dark.png)
![Under Trends, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-trends-index-window-light.png)
![Under the Map, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-b-map-window-light.png)

</details>

## A dense series: 2000 and 10 000 patterns

A synthetic battery-cycling series: eight charge and discharge cycles between 3.0 and
4.03 V, with the cell parameter following the voltage and warnings bunched at each top of
charge. The strip's plot is about 510 px wide here, so 2000 patterns put about 4 patterns
on each pixel and 10 000 put about 20. The record is served to the page in place of a run's.

Past two px a pattern the strip draws per pixel column. A line lane draws each column's
lowest to highest value. A mark lane marks a column if any pattern in it carries a mark. A
count lane draws the column's largest count. A single failure among 20 patterns in a pixel
therefore stays visible.

| What | Light |
|---|---|
| 2000 patterns, closed | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d2000-light.png" width="655"> |
| 2000 patterns, the drawer open | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d2000-open-light.png" width="655"> |
| 10 000 patterns, closed | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d10000-light.png" width="655"> |
| 10 000 patterns, the drawer open | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d10000-open-light.png" width="655"> |

How long one pointer move takes, from the move until the strip and the status bar have
redrawn. Script time in Chromium on this Mac, the median and the largest of 30 moves, as
the range over three runs. A frame at 60 Hz has 16.7 ms, so every case fits in one frame.

| Case | Median | Largest |
|---|---|---|
| 2000, closed | 0.4-2.0 ms | 1.9-2.8 ms |
| 2000, open | 0.9-1.7 ms | 1.5-3.0 ms |
| 10 000, closed | 0.8-2.5 ms | 2.3-3.6 ms |
| 10 000, open | 1.8-3.4 ms | 2.5-7.4 ms |

<details><summary>Dark, and the whole windows</summary>

| What | Dark |
|---|---|
| 2000, closed | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d2000-dark.png" width="655"> |
| 2000, open | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d2000-open-dark.png" width="655"> |
| 10 000, closed | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d10000-dark.png" width="655"> |
| 10 000, open | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d10000-open-dark.png" width="655"> |

![2000, open, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d2000-open-window-light.png)
![10 000, open, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/s3-d10000-open-window-light.png)

</details>

## Q11 as built (no decision needed)

The coordinate is any quantity. Its name is typed on the Patterns step ("Cell voltage
(V)", "Pressure (GPa)"), and every label on the page takes the words before the unit.
Three changes landed:

- **A header fills the coordinate only where it varies.** This is GSAS-II's test: a
  sample parameter's column shows only where some file's value differs from the first
  (`GSASIIseqGUI.py`, `GetSampleParms`, 5.8.4). Where every header states one
  temperature, no file takes it, and a line says why, naming the rows where not every
  file is among them. Readings that jitter by 0.1 K still fill, as GSAS-II's do. Once
  the axis runs along temperature, a file added later fills even at a shared value. An
  axis named for another quantity takes no header value. Settled by Claude under GSAS-II practice (option B of round 1).
- **A pasted column fills the coordinate.** Paste a column of numbers into any row's
  coordinate cell and it fills that row and the ones below in one step. A paste longer
  than the rows left, or holding a word that is not a number, is refused whole with a
  line saying which. Nothing is half-filled.
- **Trends and Map share one switch** between the coordinate and the pattern number
  (decision 2).

Six files whose headers all state 573 K, added with Add files. The line under the table is
new.

| Light | Dark |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q11-withheld-light.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q11-withheld-dark.png" width="400"> |

<details><summary>Whole windows</summary>

![Q11, whole window, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q11-withheld-window-light.png)
![Q11, whole window, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q11-withheld-window-dark.png)

</details>

## Rulings applied (no decision needed)

From round 1, kept for the record.

**Q5. The Trends inks are the page's own plot colours.** Before, cell a, b and c took three
new inks, purple and magenta. Now b and c take the blue and green the page already draws
peaks and candidates in. The after picture is plotted against the pattern index, the before
against temperature; only the inks changed.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q5-before-light.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q5-after-light.png" width="400"> |

**Q6. Lines stop short of the markers.** With Lines on, each segment ends 3 px short of the
marker at either end. The first walk is solid and the second dashed, as before.

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-before-light.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-lines-light.png" width="400"> |

**Q8 (B), and Q7's warning.** More settings quotes the project's 2θ range and excluded
regions, read-only, with "Edit in Refinement" beneath. The link opens the Refinement
workflow on its Pattern graph, where the range and regions are set. Above the walk
settings, the Patterns step names a file the fit cannot use: here pattern 13 reads zero
counts.

| Patterns step | After the link |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q78-patterns-light.png" width="400"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q78-refinement-light.png" width="400"> |

<details><summary>Dark</summary>

| Q5 before | Q5 after | Q6 before | Q6 after | Q8 and Q7 |
|---|---|---|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q5-before-dark.png" width="200"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q5-after-dark.png" width="200"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-before-dark.png" width="200"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q6-lines-dark.png" width="200"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2243-screenshots/task8a/q78-patterns-dark.png" width="200"> |

</details>
