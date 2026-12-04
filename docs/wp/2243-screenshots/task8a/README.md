# WP-2243: the scrubber strip, round 2, and Q11 as built

Review pictures for `../../2243-the-series-workflow.md`. They answer Yue's two rulings of
2026-12-04 (task 8a and Q11, recorded verbatim in the WP's § Rulings). Every picture is the
rebuilt page at `/next`, driven by clicks in Chromium, 1440 × 900, on synthetic data. The
strip is a prototype drawn into the real page from the run's own record. Nothing of it
ships until a variant is chosen. Q11's machinery is built and tested.

## What to decide

1. **Which strip goes under the Pattern, Trends and Map graphs: A or B?** Both keep a
   coordinate lane, switch it to the plotted value or Rwp, and open to every per-pattern
   number. They differ in where the open view goes. A opens in place and pushes the graph
   up. B opens a drawer over the bottom of the graph and keeps the strip short. Lean:
   **A**, a lean rather than a clear call. A keeps every lane on one axis with the
   coordinate, so a failure or a warning lines up with its temperature by eye. B saves
   24 px closed, and it hides part of the graph while open.
2. **What do we call the count of a fit's problems: "Warnings" or "Findings"?** Lean:
   **Warnings**, counting warning and error only. Every fit in rietx returns a list of
   coded messages, each at a level of info, warning or error. An example is `BOUND_HIT`,
   a parameter held at its limit. Round 1's "Findings" lane counted all of them, info
   included. The Results table's "Warnings" column counts warning and error only. So
   round 1 put two different numbers on one page under two names. The pictures below
   already draw "Warnings" and count what the Results column counts. "Findings" is a word
   the page uses nowhere else.
3. **Where does the switch between coordinate and pattern number live?** Q11 asked for it
   wherever the series is plotted. It is built on Trends today. The Map follows the choice
   made on Trends, because the Map's title line has no room for a control: with one it
   carries 891 px of text in 655 px. The strip's own axis menu ("Temperature ▾", bottom
   left of each strip below) can serve all three graphs at once. Lean: **move the switch
   to the strip's axis** once the strip ships, and drop the one on Trends then. Until then
   Trends keeps it.
4. **Lines on a long series (Q6's ruling, found in review).** With Lines on, each segment
   stops 3 px short of both markers, and a segment too short for both gaps is not drawn.
   Two neighbouring dots therefore need 11.6 px between centres (a 2.8 px radius plus
   the 3 px gap, at each end). On a flat stretch of a 1000 px-wide plot that fails past
   about 85 patterns, and Lines then draws nothing there.
   Lean: shrink the gap to what fits before dropping the segment, so a line shows until
   the markers themselves touch. No picture yet; nothing is changed until you say.
5. **Q7, the rest**, unchanged from round 1. A blank frame (background only) still gets no
   verdict, since that would need a threshold nothing has measured. Lean: leave it to the
   Map.

## The strip, two ways

The series is 40 synthetic patterns cooling from 900 K. Four events are planted in it: a
background step at pattern 9, a blank frame at 15, a second phase from 21 and a transition
at 31. Pattern 31's file also reads zero counts, so no fit can use it. Pattern 15 is
selected (the orange band) and the pointer rests on pattern 31 where a tip is drawn.

Each strip has three parts:

- **The lead lane** (top). It plots one number per pattern against the pattern number. The
  menu on its label switches it between the coordinate, the plotted value (here cell a)
  and Rwp. The coordinate is the default, so a gap or a reversed ramp shows at once.
- **The marks**. Failed fits (red) and a bar per pattern whose height counts its warnings.
- **The axis**. It reads in the coordinate or in pattern numbers, from its own menu
  (decision 3).

The hatched band is the plotted value's largest step between neighbours, with its size in
esd. Here cell a jumps 19.9 esd at 836 K.

### A: lanes that open in place (collapsed 120 px)

| What | Light |
|---|---|
| **Closed, coordinate in the lead lane.** The temperature falls in a straight line, so the ramp ran as planned. Pattern 31 failed. Every fit after it raised warnings. | <img src="s2-a-x-light.png" width="655"> |
| **Lead lane switched to cell a.** The two breaks at patterns 15 and 31 show as gaps. | <img src="s2-a-value-light.png" width="655"> |
| **Lead lane switched to Rwp.** Rwp climbs from pattern 21, where the second phase enters, and steps up after the transition. | <img src="s2-a-rwp-light.png" width="655"> |
| **Axis switched to pattern number.** The same strip, read along the pattern number. | <img src="s2-a-index-light.png" width="655"> |
| **Opened (the ⌃ at top right).** Every per-pattern number the run records gets a lane: the coordinate, cell a, Rwp, GoF, evaluations, a mark where the fit started cold, warnings and failures. The graph above gives up the height. | <img src="s2-a-open-light.png" width="655"> |

### B: one lane and a rug, a drawer over the graph (collapsed 96 px)

| What | Light |
|---|---|
| **Closed.** The lead lane carries the failure as a red line through it. Warnings shrink to a row of squares beneath. | <img src="s2-b-x-light.png" width="655"> |
| **Opened.** The other lanes open in a drawer above the strip, covering the bottom of the graph. Closing it restores the graph. | <img src="s2-b-open-light.png" width="655"> |

<details><summary>Dark, and the whole windows</summary>

| What | Dark |
|---|---|
| A, closed | <img src="s2-a-x-dark.png" width="655"> |
| A, cell a | <img src="s2-a-value-dark.png" width="655"> |
| A, Rwp | <img src="s2-a-rwp-dark.png" width="655"> |
| A, pattern number | <img src="s2-a-index-dark.png" width="655"> |
| A, opened | <img src="s2-a-open-dark.png" width="655"> |
| B, closed | <img src="s2-b-x-dark.png" width="655"> |
| B, opened | <img src="s2-b-open-dark.png" width="655"> |

![A closed, whole window, light](s2-a-x-window-light.png)
![A closed, whole window, dark](s2-a-x-window-dark.png)
![A opened, whole window, light](s2-a-open-window-light.png)
![A opened, whole window, dark](s2-a-open-window-dark.png)
![B closed, whole window, light](s2-b-x-window-light.png)
![B closed, whole window, dark](s2-b-x-window-dark.png)
![B opened, whole window, light](s2-b-open-window-light.png)
![B opened, whole window, dark](s2-b-open-window-dark.png)

</details>

## A dense series: 2000 and 10 000 patterns

A synthetic battery-cycling series: eight charge and discharge cycles between 3.0 and
4.03 V, with the cell parameter following the voltage and warnings bunched at each top of
charge. The strip is 655 px wide, so 2000 patterns put 3.7 patterns on each pixel and
10 000 put 18.3.

Drawing one dot per pattern turns each lane into a solid band at this density. So a line
lane draws, for each pixel column, a vertical stroke from the lowest to the highest value
of the patterns in it (a min-max envelope). A mark lane draws a mark in a pixel column if
any pattern in it carries one. A count lane draws the largest count in the column. A
single failure among 18 patterns in a pixel therefore stays visible. The axis reads in
voltage. It is not monotonic, so its labels repeat (3, 4.03, 4.02, 3, …), and the lead
lane shows the cycling plainly.

| What | Light |
|---|---|
| 2000 patterns, A closed | <img src="s2-d2000-light.png" width="655"> |
| 2000 patterns, A opened | <img src="s2-d2000-open-light.png" width="655"> |
| 2000 patterns, B closed | <img src="s2-d2000-b-light.png" width="655"> |
| 10 000 patterns, A closed | <img src="s2-d10000-light.png" width="655"> |
| 10 000 patterns, A opened | <img src="s2-d10000-open-light.png" width="655"> |
| 10 000 patterns, B closed | <img src="s2-d10000-b-light.png" width="655"> |
| 10 000 patterns, A opened, one dot per pattern (for comparison). The lanes blur into thick bands. | <img src="s2-d10000-naive-light.png" width="655"> |

How long a redraw takes, the median and the largest of 30 redraws with the pointer moving,
script time in Chromium on this Mac. A frame at 60 Hz has 16.7 ms, so every case fits in a
frame with room to spare. The envelope also makes the dense case faster, since it draws
655 strokes in place of 10 000 dots.

| Case | Median | Largest |
|---|---|---|
| 2000, A closed | 0.6 ms | 3.6 ms |
| 2000, A opened | 1.0 ms | 1.7 ms |
| 2000, B closed | 0.4 ms | 0.9 ms |
| 10 000, A closed | 1.2 ms | 1.9 ms |
| 10 000, A opened | 3.1 ms | 4.1 ms |
| 10 000, B closed | 0.9 ms | 1.9 ms |
| 10 000, A opened, one dot per pattern | 8.3 ms | 15 ms |

<details><summary>Dark</summary>

| What | Dark |
|---|---|
| 2000, A closed | <img src="s2-d2000-dark.png" width="655"> |
| 2000, A opened | <img src="s2-d2000-open-dark.png" width="655"> |
| 10 000, A closed | <img src="s2-d10000-dark.png" width="655"> |
| 10 000, A opened | <img src="s2-d10000-open-dark.png" width="655"> |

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
  (decision 3).

Six files whose headers all state 573 K, added with Add files. The line under the table is
new.

| Light | Dark |
|---|---|
| <img src="q11-withheld-light.png" width="400"> | <img src="q11-withheld-dark.png" width="400"> |

<details><summary>Whole windows</summary>

![Q11, whole window, light](q11-withheld-window-light.png)
![Q11, whole window, dark](q11-withheld-window-dark.png)

</details>

## Rulings applied (no decision needed)

From round 1, kept for the record.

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
