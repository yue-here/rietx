# WP-2240 — the four steps beside the prototype

Review pictures for `../2240-the-peaks-and-indexing-workflow.md`, task 9. Each pair shows
the rebuilt page at `/next` and the workshop prototype at the same step and the same window,
1440 × 900 at one device pixel per CSS pixel, light and dark.

- `gui-1-pick-*.png` beside `prototype-1-pick-*.png`: the Pick step after Pick peaks.
  `gui-1-pick-full-*.png` shows the same step at the pattern's full range.
- `gui-2-fit-*.png` beside `prototype-2-fit-*.png`: the Fit step with its third group
  chosen, the Peaks graph showing the windows from that group on. The GUI shows All groups.
  The prototype shows To look at.
- `gui-3-index-*.png` beside `prototype-3-index-*.png`: the Index step after a search, its
  first candidate chosen and drawn on the Pattern graph. `gui-3-index-running-light.png`
  shows the search under way.
- `gui-4-judge-*.png` beside `prototype-4-judge-*.png`: the Judge step after Screen
  extinctions, scrolled to the space-group table. `gui-4-judge-top-*.png` shows the top of
  the same step.

The GUI ran the `fap` example project (the GSAS-II fluorapatite tutorial pattern) through
`rietx.gui.GuiSession`, and every step was reached by clicks in chromium. The prototype is
`rietx-gui-workshop/prototype/app.html?wf=index`, with its own fluorapatite export. Taken
2026-11-23 on macOS (arm64) with the chromium that `tests/test_watch_browser.py` finds,
against the dist this branch commits, with `RIETX_STATE_DIR` pointed at a temporary
directory. The script is `p3_shots.py` in the runner's scratch directory.

Every `gui-*` picture with the Pattern graph in it shows 20-40° 2θ, zoomed by a real drag
(Yue's request at the R6 look, 2026-11-23). The prototype pictures keep their full range.
The `gui-*` pictures were retaken on 2026-11-23 after the R6 look's rulings, by `r6l_probe.py`
in the runner's scratch directory.

The pictures are a review aid, not a pixel test. The two searches ran separately and under a
two-minute limit, so their candidate lists differ. Compare the layout, the words and the
colours.

## No open question

This page asks nothing. [WP-2240](../2240-the-peaks-and-indexing-workflow.md) is closed, and its handover log says what the pictures were for.

<details>
<summary>Every picture in this folder</summary>

| Light | Dark |
|---|---|
| `gui-1-pick`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-1-pick-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-1-pick-dark.png" width="420"> |
| `gui-1-pick-full`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-1-pick-full-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-1-pick-full-dark.png" width="420"> |
| `gui-2-fit`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-2-fit-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-2-fit-dark.png" width="420"> |
| `gui-3-index`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-3-index-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-3-index-dark.png" width="420"> |
| `gui-3-index-running`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-3-index-running-light.png" width="420"> |  |
| `gui-4-judge`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-4-judge-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-4-judge-dark.png" width="420"> |
| `gui-4-judge-top`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-4-judge-top-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/gui-4-judge-top-dark.png" width="420"> |
| `prototype-1-pick`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-1-pick-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-1-pick-dark.png" width="420"> |
| `prototype-2-fit`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-2-fit-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-2-fit-dark.png" width="420"> |
| `prototype-3-index`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-3-index-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-3-index-dark.png" width="420"> |
| `prototype-4-judge`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-4-judge-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2240-screenshots/prototype-4-judge-dark.png" width="420"> |

</details>
