# WP-2216 — the refinement window at `/next`

Review pictures for `../2216-the-refinement-window.md`. Each whole-window picture shows the
rebuilt page at 1440 × 900, one device pixel per CSS pixel. The matching prototype pictures
stay outside the repository; the pull request names where they are.

- `next-window-*.png`: the `fap` example after one staged fit, both side panels showing,
  the pointer off the plot. The status bar's right half shows the findings count.
- `next-hover-*.png`: zoomed to 29-35° 2θ by a drag, the pointer on the (3 −1 1) peak at
  31.86°. The status bar's right half shows the reading.
- `next-hover-statusbar-*.png`: that status bar, cropped from the picture above, doubled in
  size and boxed.
- `next-viewmenu-light.png`: the ⋯ menu on the graph's title line.
- `next-contextmenu-light.png`: the plot's right-click menu, off any region.
- `next-armed-light.png`: after choosing "Exclude a region…": the note says what a drag does.
- `next-region-selected-light.png`: a region dragged, then clicked. Its outline is the
  accent colour and its bar floats over the plot with typed bounds and the channel count.
- `next-graphs-hidden-light.png`: the graph column hidden. Rwp and GoF move to the action bar.
- `next-pending-light.png`: one Parameters edit, before Apply.
- `next-applied-light.png`: after Apply. The values are the model's, without esds; the
  graph keeps the last fit until the next run, as today's page does.

The readout follow-up's pictures, as ruled on 2026-11-11 ("try b"):

- `readout-hover-*.png`: the `fap` example after one staged fit, zoomed to 29-35° 2θ by a
  drag, the pointer on the (3 −1 1) peak at 31.86°. The status bar's right half reads
  `2θ 31.860°  d 2.806 Å  Observed 19693  Last fit 20307  Background 175  Difference −4.4σ
  fluorapatite (3 −1 1) +0.012°`. The intensity opens on square root. Parameters shows the
  filter text, the `° 2θ` units and the one-line broadening rows.
- `readout-statusbar-light.png`: that status bar's right half at twice the size. The labels are
  Instrument Sans in the muted colour, the numbers IBM Plex Mono in the ink, and θ and σ come
  from IBM Plex Sans.
- `readout-narrow-880-light.png`: the same hover at 880 px with the model panel hidden. The
  reflection has dropped.
- `readout-narrow-800-light.png`: at 800 px. Background has dropped as well.

Taken 2026-11-11 on macOS (arm64) with the cached chromium, against the dist this branch
commits, with `RIETX_STATE_DIR` pointed at a temporary directory. Every menu, drag, edit and
hover was made by a real click, key press or pointer move.

The menus-and-axes pictures (`r2b-*`), light and dark, the `fap` example after one staged fit:

- `r2b-rest-*.png`: the window at rest. No axis carries a title. A muted hint sits by each
  axis: `√` left of the intensity's top label, `σ` left of the difference's, and `° 2θ` after
  the last 2θ label. The title line holds Rwp, GoF, Show all and ⋯, with no Intensity control.
- `r2b-intensity-axis-*.png`: after a click on the intensity axis. Its menu offers Linear,
  Square root and Log, with Square root ticked; the axis strip takes the hover tint.
- `r2b-difference-axis-*.png`: after a click on the difference axis. Its menu offers
  Difference in esd (Δ/σ), Difference in counts (Δ) and Cumulative χ².
- `r2b-sigma-hint-*.png`: the pointer resting on the difference axis. The tip reads
  `Δ/σ = (observed − calculated)/σ. σ from Poisson counting statistics.`, since this
  example's file carries no esd column.
- `r2b-phase-menu-*.png`: Parameters, after a click on the fluorapatite band's ⋯: Rename…,
  Change space group…, Add atom…, then Replace from CIF….
- `r2b-atom-menu-*.png`: a right-click on the CA2 row: Rename…, Change species…,
  Anisotropic ADPs, then Delete.

Taken 2026-11-11 the same way, by `shots.py` in the runner's scratch directory.

The polish pictures (`polish-*`), light and dark, after Yue's ruling of 2026-11-11 ("Merge,
then polish"): the same six states as `r2b-*` plus the readout hover, so each pairs with the
picture taken before the polish. The `fap` example after one staged fit:

- `polish-rest-*.png` pairs with `r2b-rest-*.png`. Parameters has the filter box, the row of
  links to each band, 44 px bands with a strong rule, 32 px rows, the drawn checkboxes and tinted
  value boxes. The atom table reads Atom, Species, Wyckoff, Position, Occ, Biso Å², Mult. The
  plot is a card. The reflection ticks are lenses at the foot, under a 76 px difference pane,
  and carry the 2θ labels. The intensity labels read 1, 50, 200, 500, 1k, 2k, 5k, 10k, 20k.
  Observed points are crosses, and no gridlines are drawn. The action bar reads
  "Staged plan, 6 stages".
- `polish-phase-menu-*.png`, `polish-atom-menu-*.png`, `polish-intensity-axis-*.png` and
  `polish-difference-axis-*.png` pair with their `r2b-*` namesakes.
- `polish-readout-hover-*.png` pairs with `readout-hover-*.png`: zoomed by a drag across the
  middle tenth of the plot, the pointer resting inside it. The ±3 esd band shows behind the
  difference.

Taken 2026-11-12 the same way, by `shots.py` in the runner's scratch directory.

The pictures after Yue's rulings of 2026-11-13 (`ruled-*`). The `fap` example with a fitted range
of 20-120° 2θ and excluded regions at 50-56° and from 130°, after one staged fit:

- `ruled-rest-*.png` pairs with `polish-rest-*.png`. The excluded region and the two stretches
  outside the fitted range are shaded across all three panes, each edge a dotted line. The
  legend reads Observed, Last fit and Background, with no Excluded entry. The atom table has
  no Mult column and fits its 784 px panel.
- `ruled-observed-hidden-light.png`: the plot after a click on Observed in the legend. The
  excluded points go with the rest of the data, and the shading stays.

Taken 2026-11-13 the same way, by `shots.py` and `probe_obs.py` in the runner's scratch
directory.

## No open question

This page asks nothing. [WP-2216](../2216-the-refinement-window.md) is closed, and its handover log says what the pictures were for.

<details>
<summary>Every picture in this folder</summary>

| Light | Dark |
|---|---|
| `next-applied`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-applied-light.png" width="420"> |  |
| `next-armed`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-armed-light.png" width="420"> |  |
| `next-contextmenu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-contextmenu-light.png" width="420"> |  |
| `next-graphs-hidden`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-graphs-hidden-light.png" width="420"> |  |
| `next-hover`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-hover-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-hover-dark.png" width="420"> |
| `next-hover-statusbar`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-hover-statusbar-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-hover-statusbar-dark.png" width="420"> |
| `next-pending`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-pending-light.png" width="420"> |  |
| `next-region-selected`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-region-selected-light.png" width="420"> |  |
| `next-viewmenu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-viewmenu-light.png" width="420"> |  |
| `next-window`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-window-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/next-window-dark.png" width="420"> |
| `polish-atom-menu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-atom-menu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-atom-menu-dark.png" width="420"> |
| `polish-difference-axis`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-difference-axis-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-difference-axis-dark.png" width="420"> |
| `polish-intensity-axis`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-intensity-axis-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-intensity-axis-dark.png" width="420"> |
| `polish-phase-menu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-phase-menu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-phase-menu-dark.png" width="420"> |
| `polish-readout-hover`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-readout-hover-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-readout-hover-dark.png" width="420"> |
| `polish-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/polish-rest-dark.png" width="420"> |
| `r2b-atom-menu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-atom-menu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-atom-menu-dark.png" width="420"> |
| `r2b-difference-axis`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-difference-axis-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-difference-axis-dark.png" width="420"> |
| `r2b-intensity-axis`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-intensity-axis-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-intensity-axis-dark.png" width="420"> |
| `r2b-phase-menu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-phase-menu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-phase-menu-dark.png" width="420"> |
| `r2b-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-rest-dark.png" width="420"> |
| `r2b-sigma-hint`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-sigma-hint-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/r2b-sigma-hint-dark.png" width="420"> |
| `readout-hover`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/readout-hover-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/readout-hover-dark.png" width="420"> |
| `readout-narrow-800`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/readout-narrow-800-light.png" width="420"> |  |
| `readout-narrow-880`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/readout-narrow-880-light.png" width="420"> |  |
| `readout-statusbar`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/readout-statusbar-light.png" width="420"> |  |
| `ruled-observed-hidden`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/ruled-observed-hidden-light.png" width="420"> |  |
| `ruled-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/ruled-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2216-screenshots/ruled-rest-dark.png" width="420"> |

</details>
