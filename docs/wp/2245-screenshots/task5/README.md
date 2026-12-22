# WP-2245 task 5 as ruled — the key without its blank Preview row

The Pattern graph at `/next`, 1440 × 900, on the package's nac example after one scale stage
run through the server. Crops are at 2× and whole windows at 1×, the key boxed in red. Before
is `wp2245-labels-in-margin` at `09b8ca706` (PR #1976); after is `wp2245-task5` as built. The
choices you ruled on 2026-12-03 from the
[options page](https://github.com/yue-here/rietx/blob/8eeb600940268c6f87a9a1ef9eef847f8bc47592/docs/wp/2245-screenshots/task5/README.md)
are built: no blank Preview row, the see-through ground kept, and the key on the plot
at every width, which needed no change.

## What to decide

1. **Does the key read right without its blank row?** With no preview the key lists Observed,
   Last fit, Background and Difference, one row (20 px) shorter than before. When a slider
   drag makes a preview, the Preview label joins at the key's foot, under Difference, with the
   Show choice under it, and no label above it moves. While Show is set to Last fit, the
   Preview row stays as a blank slot, so the Show choice does not move under the pointer.
   Accept as built, or say what should change. Lean: accept, since it is the option you left
   to the lean.

   | Before: no preview | After: no preview |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-none-before-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-none-after-light.png" width="300"> |

   | Before: a preview | After: a preview |
   |---|---|
   | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-preview-before-light.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-preview-after-light.png" width="300"> |

2. **The key's ground under the pointer.** You asked whether practice turns a see-through
   panel opaque on hover. It does not, for a legend. matplotlib draws its legend at 0.8
   opacity and Bokeh at 0.95, and Plotly's is opaque; none of them changes on hover. Web
   maps draw their controls at 0.5 to 0.8, and OpenLayers' controls were the one overlay found
   that grew more opaque under the pointer (0.4 to 0.6), a rule it dropped by version 7. So
   the key keeps its 85 % ground, unchanged on hover. The survey is in `docs/practice.md`
   § A key drawn over the data, and hover. Nothing to look at; say if you want hover tried
   anyway.

<details>
<summary>Dark theme and whole windows</summary>

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-none-before-dark.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-none-after-dark.png" width="300"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-preview-before-dark.png" width="300"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/q1-preview-after-dark.png" width="300"> |

Whole windows, light, no preview then a preview:

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-none-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-none-after-light.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-preview-before-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-preview-after-light.png" width="420"> |

Whole windows, dark:

| Before | After |
|---|---|
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-none-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-none-after-dark.png" width="420"> |
| <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-preview-before-dark.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2245-screenshots/task5/window-q1-preview-after-dark.png" width="420"> |

</details>

## How they were made

Taken 2026-12-03 on macOS (arm64) with the chromium that `tests/test_watch_browser.py`
finds, at two device pixels per CSS pixel, with `RIETX_STATE_DIR` pointed at a temporary
directory. The preview is a real mouse drag on the Interactive tab's first slider, 30 % of
its track. The script is `t5/probe.py` in the runner's scratch directory.
