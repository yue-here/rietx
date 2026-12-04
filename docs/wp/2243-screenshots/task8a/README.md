# WP-2243: the scrubber strip, Q11, and the rulings applied

Review pictures for `../../2243-the-series-workflow.md`: task 8a, open question Q11, and the
three rulings of 2026-12-03 (Q5, Q6, Q8) as built. Every picture is the rebuilt page at
`/next`, driven by clicks in Chromium, 1440 × 900, on synthetic data. The strip is a
prototype drawn into the real page from the run's own record. Nothing of it ships until a
variant is chosen (task 8).

## What to decide

1. **Task 8a. Which strip goes under the Pattern, Trends and Map graphs?** Three variants
   follow, each on one 40-pattern series run through the page. Lean: **Tracks**, since it is
   the only one that draws all four of the strip's marks (S1 to S4 below). It costs the
   full 120 px. Cells is the choice if the coordinate written on the axis is enough. It
   saves 36 px.
2. **Q11. Does a header temperature fill the coordinate when it barely varies?** Options A,
   B and C below, on six files a controller held at 573 K. A piles the series onto four x
   positions. B, GSAS-II's rule, keeps the index axis only where every header states the
   same number. On readings that jitter by 0.1 K, as here, GSAS-II's test counts them as
   varying, so B looks like A. Lean: **B**, a close call. It matches GSAS-II and fixes a
   header that states a setpoint. Fixing the jitter case too would need a tolerance nothing
   has measured. C adds a "from file" mark to B.
3. **Q7, the rest.** A blank frame (background only) still gets no verdict, since that
   would need a threshold nothing has measured. Lean: leave it to the Map. No picture, since
   nothing changes on screen.

## Task 8a: the strip, three ways

The series is 40 synthetic patterns cooling from 900 K. Four events are planted in it: a
background step at pattern 9, a blank frame at 15, a second phase from 21 and a transition
at 31. Pattern 31's file also reads zero counts, so no fit can use it. Pattern 15 is
selected and the pointer rests on pattern 31.

What every variant draws, in the milestone's numbering:

- **S1**, the series coordinate against the pattern index.
- **S2**, a mark for a failed, unrecovered or reseeded fit. Here only pattern 31 failed, a red bar.
- **S3**, how many findings each pattern's own fit raised.
- **S4**, the largest step of the plotted quantity (here cell a), hatched between its two
  patterns with its size in esd.
- S5 to S9 (drag, keys, hover tip, key, screen-reader slider) work the same in all three.
  The tip and the key are drawn. The strip is a slider to a screen reader in each.

| Variant | Light |
|---|---|
| **Tracks** (120 px). Three lanes share one pattern axis. The top lane draws the coordinate as a dotted curve, so a gap or an out-of-order temperature shows. The middle lane, Fits, holds the failure marks. The bottom lane, Findings, holds a bar per pattern whose height counts its findings. Most of the time the Fits lane is empty. | <img src="t8a-tracks-light.png" width="655"> |
| **Chart** (120 px). The top lane draws Rwp per pattern in place of the coordinate. A failed fit is a red bar where its point would be. Findings shrink to a row of squares. The coordinate is left to the axis labels. Rwp repeats what Trends can show, but here it sits under every graph. | <img src="t8a-chart-light.png" width="655"> |
| **Cells** (84 px). One cell per pattern, shaded by how many findings its fit raised. A failure mark sits inside its cell, and the selected cell is outlined. The largest step is a small hatched flag above. It is the shortest strip and carries the least: no coordinate curve and no Rwp, and a count only as a shade. | <img src="t8a-cells-light.png" width="655"> |

What the pictures show about the data: the findings cluster from pattern 32 onward, after
the failed pattern 31. The chain restarts from pattern 30's answer, and the planted
transition leaves every later fit at an Rwp near 26 %. The hatched band at 836 K is cell
a's largest step, 19.9 esd.

<details><summary>Dark, and the whole windows</summary>

| Variant | Dark |
|---|---|
| Tracks | <img src="t8a-tracks-dark.png" width="655"> |
| Chart | <img src="t8a-chart-dark.png" width="655"> |
| Cells | <img src="t8a-cells-dark.png" width="655"> |

![Tracks, whole window, light](t8a-tracks-window-light.png)
![Tracks, whole window, dark](t8a-tracks-window-dark.png)
![Chart, whole window, light](t8a-chart-window-light.png)
![Chart, whole window, dark](t8a-chart-window-dark.png)
![Cells, whole window, light](t8a-cells-window-light.png)
![Cells, whole window, dark](t8a-cells-window-dark.png)

</details>

## Q11: a header temperature on an isothermal series

Six files, each with a `TEMP` line between 572.9 and 573.2 K, added with Add files. The
region in question is boxed.

| Option | What the person sees | Patterns step | Trends after the run |
|---|---|---|---|
| **A**, as built | Every file takes its header's temperature, and the axis is named "Temperature (K)". Trends plots against temperature, so six patterns land on four x positions and two pairs sit on top of each other. | <img src="q11-a-patterns-light.png" width="400"> | <img src="q11-a-trends-light.png" width="400"> |
| **B**, GSAS-II's rule | Where every header states the same temperature, no file takes one. The axis stays the pattern index, and Trends spreads the six patterns evenly. GSAS-II shows a sample parameter's column only where some value differs from the first (`GSASIIseqGUI.py`, `GetSampleParms`, 5.8.4), so these jittered readings would still fill, as in A. | <img src="q11-b-patterns-light.png" width="400"> | <img src="q11-b-trends-light.png" width="400"> |
| **C**, B plus a mark | Where the temperatures do vary (drawn on a 300-550 K ramp), each cell read from a file carries a small "from file" mark. A typed value carries none. | <img src="q11-c-patterns-light.png" width="400"> | (as B) |

B is drawn from files without a `TEMP` line, which looks the same as B on files that all
state one temperature. C's mark is drawn into the page by the driver. Neither is built.

<details><summary>Dark</summary>

| Option | Patterns step | Trends after the run |
|---|---|---|
| A | <img src="q11-a-patterns-dark.png" width="400"> | <img src="q11-a-trends-dark.png" width="400"> |
| B | <img src="q11-b-patterns-dark.png" width="400"> | <img src="q11-b-trends-dark.png" width="400"> |
| C | <img src="q11-c-patterns-dark.png" width="400"> | |

</details>

## Rulings applied (no decision needed)

**Q5. The Trends inks are the page's own plot colours.** Before, cell a, b and c took three
new inks, purple and magenta. Now b and c take the blue and green the page already draws
peaks and candidates in. The after picture is plotted against the pattern index, the before
against temperature; only the inks changed.

| Before | After |
|---|---|
| <img src="q5-before-light.png" width="400"> | <img src="q5-after-light.png" width="400"> |

**Q6. Lines stop short of the markers.** With Lines on, each segment ends 3 px short of the
marker at either end. The first walk is solid and the second dashed, as before.

| Before | After |
|---|---|
| <img src="q6-before-light.png" width="400"> | <img src="q6-lines-light.png" width="400"> |

**Q8 (B), and Q7's warning.** More settings quotes the project's 2θ range and excluded
regions, read-only, with "Edit in Refinement" beneath. The link opens the Refinement
workflow on its Pattern graph, where the range and regions are set. Above the walk
settings, the Patterns step names a file the fit cannot use: here pattern 13 reads zero
counts.

| Patterns step | After the link |
|---|---|
| <img src="q78-patterns-light.png" width="400"> | <img src="q78-refinement-light.png" width="400"> |

<details><summary>Dark</summary>

| Q5 before | Q5 after | Q6 before | Q6 after | Q8 and Q7 |
|---|---|---|---|---|
| <img src="q5-before-dark.png" width="200"> | <img src="q5-after-dark.png" width="200"> | <img src="q6-before-dark.png" width="200"> | <img src="q6-lines-dark.png" width="200"> | <img src="q78-patterns-dark.png" width="200"> |

</details>
