# WP-2245 task 5: three choices about the key

Review pictures for `../../2245-the-pattern-graph-s-axis-and-gutter.md`, task 5. The key is
the box of curve labels at the top right of the Pattern graph at `/next`: Observed, Last fit,
Background and Difference. Since question 3's build, the phase labels sit in the left margin,
so the key is the only part of the legend left on the plot. Each option below was drawn in the
real GUI from a throwaway build. None of them is built.

## What to decide

1. **The key's blank Preview row.** The key keeps an empty row under Last fit for the Preview
   label. A preview is the Interactive tab's unapplied values drawn over the fit. The row is
   there so that a preview arriving moves no label. Without a preview it reads as a gap.
   - A: keep the blank row (today).
   - B: no row. The Preview label joins at the key's foot when a preview arrives, so no label
     above it moves. The key is one row (20 px) shorter.
   - C: show the Preview label always, greyed and disabled until a preview exists.

   Lean: B. The key loses a row and nothing moves. B's cost: Preview sits under Difference,
   away from Last fit, the curve it is compared with.

2. **The key's ground and shape.** Today the key has no edge and a ground of the plot's own
   colour at 85 % opacity, so a curve under it shows faintly. The pictures are zoomed onto
   13.4-14.6° so that the strong peak at 14.3° runs under the key.
   - A: see-through ground, no edge (today).
   - B: solid ground with a hairline edge, as a framed legend.
   - C: no ground: the labels sit straight on the data.
   - D: one line along the top of the plot. The key is 24 px tall instead of 104 px, and
     355 px wide instead of 112 px.

   Lean: A, a close call against D. D frees the most height, but at a 1000 px window the
   plot is 260 px wide, so D would need a second line there (not drawn). C lets the
   peak's marks run through the words. B hides the data under it and adds an edge.
   All four keep the top-right corner. A top-left corner is dropped because the low-angle
   peaks are the tall ones in most patterns. matplotlib's "best" placement is dropped too,
   because the key would move with every zoom.

3. **Does a wide pane bring the gutter back?** Your ruling of 2026-12-01 put the legend on
   the plot "below some pane width". On 2026-12-02 you said the legend goes on the plot, with
   no width named. The build follows the second.
   - A: the key stays on the plot at every width (today).
   - B: when the graph's pane is 900 px wide or more, the key moves into a 112 px gutter right
     of the plot, as the prototype draws it. The plot loses 112 px (11 % of its width at a 1920 px
     window). At a 1440 px window the pane is 623 px wide, so nothing changes there.

   Lean: A. B adds a second arrangement, and a window resized across 900 px moves the key.
   A tall peak at the right end of a wide pane is the one case B serves.

## 1. The blank Preview row

The nac example at a 1440 × 900 window, after one scale stage, no preview.

| A: blank row (today) | B: no row | C: greyed label |
| --- | --- | --- |
| <img src="q1-a-slot-light.png" width="250"> | <img src="q1-b-none-light.png" width="250"> | <img src="q1-c-muted-light.png" width="250"> |

## 2. The key's ground and shape

Zoomed onto 13.4-14.6°. The marks of the 14.3° peak run under the key.

| A: see-through, no edge (today) | B: solid, hairline edge |
| --- | --- |
| <img src="q2-a-see-light.png" width="390"> | <img src="q2-b-box-light.png" width="390"> |

| C: no ground | D: one line along the top |
| --- | --- |
| <img src="q2-c-bare-light.png" width="390"> | <img src="q2-d-line-light.png" width="390"> |

D is drawn without the blank Preview row (question 1's B), since a blank slot in a line
reads as a hole.

## 3. A wide pane

A 1920 × 1080 window, where the graph's pane is 1103 px wide. The whole plot card.

| A: key on the plot (today) | B: key in a gutter |
| --- | --- |
| <img src="q3-a-onplot-light.png" width="420"> | <img src="q3-b-gutter-light.png" width="420"> |

<details><summary>Dark theme</summary>

| A | B | C |
| --- | --- | --- |
| <img src="q1-a-slot-dark.png" width="250"> | <img src="q1-b-none-dark.png" width="250"> | <img src="q1-c-muted-dark.png" width="250"> |

| A | B |
| --- | --- |
| <img src="q2-a-see-dark.png" width="390"> | <img src="q2-b-box-dark.png" width="390"> |
| <img src="q2-c-bare-dark.png" width="390"> | <img src="q2-d-line-dark.png" width="390"> |

| A | B |
| --- | --- |
| <img src="q3-a-onplot-dark.png" width="420"> | <img src="q3-b-gutter-dark.png" width="420"> |

</details>

<details><summary>Whole windows, light, the key boxed in red</summary>

Question 1, A then B then C:

![](window-q1-a-slot-light.png)

![](window-q1-b-none-light.png)

![](window-q1-c-muted-light.png)

Question 2, A to D:

![](window-q2-a-see-light.png)

![](window-q2-b-box-light.png)

![](window-q2-c-bare-light.png)

![](window-q2-d-line-light.png)

Question 3, A then B:

![](window-q3-a-onplot-light.png)

![](window-q3-b-gutter-light.png)

</details>

## How they were made

Taken 2026-12-03 on macOS (arm64) with the chromium that `tests/test_watch_browser.py`
finds, at two device pixels per CSS pixel, with `RIETX_STATE_DIR` pointed at a temporary
directory. The project is the package's nac example, after one scale stage run through the
server. The options come from a throwaway edit to `gui/src/next/Pattern.svelte` on
`wp2245-labels-in-margin` (`c3a3144df`), switched by URL query, and are not committed.
Crops are at 2x except question 3's, which are at 1x. Whole windows are at 1x. The script
is `probe.py` in the runner's scratch directory.
