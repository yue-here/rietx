# WP-2245: the phase labels in the left margin

Review pictures for `../2245-the-pattern-graph-s-axis-and-gutter.md`, task 7. It builds
question 3 as Yue ruled it on 2026-12-02: each phase's label leaves the plot for the left
margin, beside its own row of reflection ticks, cut to the margin's width, with the whole
name on hover and on keyboard focus.

## What to decide

Nothing new is open. Each item below is a small choice the build made, with what was
chosen and the alternative. Say if any should go the other way.

1. **How a long name is shortened.** Chosen: cut at the end with an ellipsis, at the
   margin's measured width ("Lanthanum hexaboride (SRM 660c)" reads "Lantha…"). A phase has
   no short name in the model, so the other way would be a short name the user types, which
   the ruling did not ask for.
2. **No symbol before the name.** Chosen: the label is text alone, so the 60 px the margin
   gives it holds six characters and the ellipsis. With the tick symbol, 22 px of it went to the symbol and its gap. The row
   beside it is the phase's own coloured ticks.
3. **Right-aligned against the plot.** Chosen: a short name such as "CaF2" sits next to its
   ticks, 4 px from the plot, as the y-axis labels above it sit against their axis.
4. **The tip.** Chosen: the whole name, and under it "Click to hide its reflection ticks"
   (or show), above the label. It appears at once on keyboard focus and after 0.45 s of
   hover, the same delay as the axis hints' tips.

## Three phases with long names

Before, each label lay on the plot and covered its row's first ticks. After, the labels sit
in the margin and no tick is covered.

| Before | After |
| --- | --- |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-before-light.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-after-light.png) |

Hovering the first label, then reaching the second with Tab:

| Hover | Keyboard focus |
| --- | --- |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-hover-light.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-focus-light.png) |

## One phase with a long name

| Before | After |
| --- | --- |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/one-before-light.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/one-after-light.png) |

## The nac example, two short names

Both names fit, so neither is cut.

| Before | After |
| --- | --- |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/nac-before-light.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/nac-after-light.png) |

<details><summary>Dark theme and whole windows</summary>

| Before | After |
| --- | --- |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/three-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/one-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/one-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/nac-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/nac-after-dark.png) |

Whole window, three phases at 1000 × 700, before then after (the red box marks the labels):

![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/window-three-before-light.png)

![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/window-three-after-light.png)

The nac example at 1440 × 900, after, light then dark:

![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/window-nac-after-light.png)

![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/window-nac-after-dark.png)

</details>

## How they were made

Taken 2026-12-03 on macOS (arm64) with the chromium that `tests/test_watch_browser.py`
finds, at two device pixels per CSS pixel, with `RIETX_STATE_DIR` pointed at a temporary
directory. "Before" is `origin/main` at `b31bda1ee`; "after" is this branch's committed
dist. Each project ran one scale stage through the server first. The one- and three-phase
projects are simulated LaB6 patterns (`tests/test_refine_synthetic.py`), the extra two
phases being LaB6 at a = 4.33 and 4.52 Å under other names. The nac example is the
package's own. The hover and the focus were real pointer moves and Tab presses. The crops
are of the tick band's left part at a 1000 px window. The script is `probe.py` in the
runner's scratch directory.
