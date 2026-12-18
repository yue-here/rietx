# WP-2218 — hand fitting and the other graphs at `/next`

Review pictures for `../2218-hand-fitting-and-the-other-graphs.md`. Each whole-window picture
shows the rebuilt page at 1440 × 900, one device pixel per CSS pixel. The matching prototype
pictures stay outside the repository; the pull request names where they are.

The first PR's pictures, the Interactive tab and the preview on the Pattern graph:

- `interactive-rest-*.png`: the `fap` example after one staged fit, on the Interactive tab.
  Each slider sits at the last fit, on its mark. The legend keeps a blank slot for Preview.
- `interactive-preview-*.png`: Lattice parameter a dragged 0.3 of its track by the mouse, so
  the preview and the last fit separate (§ Rulings 4). The title reads "Preview, not refined"
  with the preview's Rwp beside the last fit's. The legend shows Preview. The value box turns
  the accent colour and its ↺ shows. The action bar counts one pending edit. Re-shot by the
  second PR, which also visited the Peaks graph first.
- `interactive-preview-zoom-*.png`: the same preview zoomed to 30.6-35.3° 2θ by a drag on the
  plot.
- `interactive-preview-zoom-crop-*.png`: part of that zoom at twice the size. The last fit is
  the thin line beside the preview, in `#849499` (light) and `#7f8f94` (dark, § Rulings 5).
- `interactive-rangepop-*.png`: the range pop-up, opened by a click on Caglioti U's name. From
  and To read 0.2772×10⁻³ and 4.4362×10⁻³, in the value box's digits (§ Rulings 7).
- Every `interactive-*.png` was re-shot on 2026-11-19, after the rulings of that day.

The second PR's pictures, the Peaks and Background graphs:

- `peaks-rest-*.png`: the Peaks graph after the fit. Six windows, two columns of three, each
  titled with its 2θ, hkl and phase, draw the data, the last fit and the residual strip. The
  overview strip above them draws the whole pattern and shades each window's range
  (§ Rulings 7).
- `peaks-stepped-*.png`: the preview below, with the second window stepped up by its ›. Its
  band on the overview moves from 49.5° to 56.1°.
- `peaks-preview-*.png`: the same graph under the 0.3 drag above. The last fit stays solid in
  its own ink and the preview takes the calculated curve's colour (§ Rulings 1).
- `peaks-shape-*.png`: Show set to "Peak shape alone": the model minus its background, last
  fit and preview.
- `background-rest-*.png`: the Background graph at the current values, the band at ×1.
- `background-hold-*.png`: the band at ×5 with terms 4 and 5 held by their chips. The title
  reads "Background preview" and the action bar counts two pending edits.

The third PR's pictures, the Structure graph, on the fluorapatite example after one fit:

- `structure-rest-*.png`: the graph at the current values, balls, with the colour key under
  the title line. The CaO₅ and CaO₆F polyhedra start off, so their entries are struck through.
- `structure-ellipsoids-*.png`: Ellipsoids, looking down c. The title states the probability.
- `structure-selected-*.png`: an atom clicked after a drag. The ring and its bar name it, and
  the status bar names what is under the pointer.
- `structure-coordination-*.png`: Show coordination on that atom.
- `structure-drawing-*.png`: the view menu's Drawing… popover.
- `structure-preview-*.png`: Lattice parameter a dragged 0.3 of its track in the Interactive
  tab. The title reads "Preview, not refined". On the default range that drag moves the
  frame by about one pixel.
- `structure-rest-wide-*.png` and `structure-preview-wide-*.png`: the same drag after the
  range pop-up was typed to 6-14 Å, at rest and then 0.3 of the track along. Lattice
  parameter a goes from 9.373 Å to 11.776 Å. The cell frame and the atoms stretch along a
  and b, which are tied in this hexagonal cell. Taken 2026-11-19.

The fourth PR's pictures, the Instrument dialog, on the fluorapatite example after one fit:

- `instrument-menu-*.png`: the Instrument band's ⋯ in the Parameters tab, opened by a click.
  It holds one entry, Source and geometry….
- `instrument-dialog-*.png`: that entry's dialog at rest. The anode is named from the
  project's wavelengths, quoted to four places. The number boxes share one width, with each
  unit after its box. The third row is Peak shape: S/L, H/L and a closed Advanced
  (§ Rulings 6).
- `instrument-edited-*.png`: S/L typed equal to H/L and the geometry switched to a
  capillary. The warning stands under the pair. The capillary's fields replace the flat
  plate's, and the edited boxes take the accent tint. Esc then closed the dialog and nothing
  was written.
- `instrument-advanced-*.png`: the dialog reopened and the Peak shape row's Advanced opened
  by a click. Shape reads TCHZ pseudo-Voigt; its other choice is Voigt.
- Every `instrument-*.png` was re-shot on 2026-11-19, after § Rulings 6.

Taken 2026-11-18 and 2026-11-19 on macOS (arm64) with the cached chromium, against the dist this branch
commits, with `RIETX_STATE_DIR` pointed at a temporary directory. Every drag and click was made
by a real pointer move or click.

## No open question

This page asks nothing. [WP-2218](../2218-hand-fitting-and-the-other-graphs.md) is closed, and its handover log says what the pictures were for.

<details>
<summary>Every picture in this folder</summary>

| Light | Dark |
|---|---|
| `background-hold`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/background-hold-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/background-hold-dark.png" width="420"> |
| `background-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/background-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/background-rest-dark.png" width="420"> |
| `instrument-advanced`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-advanced-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-advanced-dark.png" width="420"> |
| `instrument-dialog`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-dialog-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-dialog-dark.png" width="420"> |
| `instrument-edited`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-edited-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-edited-dark.png" width="420"> |
| `instrument-menu`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-menu-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/instrument-menu-dark.png" width="420"> |
| `interactive-preview`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-dark.png" width="420"> |
| `interactive-preview-zoom`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-zoom-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-zoom-dark.png" width="420"> |
| `interactive-preview-zoom-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-zoom-crop-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-preview-zoom-crop-dark.png" width="420"> |
| `interactive-rangepop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-rangepop-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-rangepop-dark.png" width="420"> |
| `interactive-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/interactive-rest-dark.png" width="420"> |
| `peaks-preview`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-preview-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-preview-dark.png" width="420"> |
| `peaks-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-rest-dark.png" width="420"> |
| `peaks-shape`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-shape-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-shape-dark.png" width="420"> |
| `peaks-stepped`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-stepped-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/peaks-stepped-dark.png" width="420"> |
| `structure-coordination`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-coordination-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-coordination-dark.png" width="420"> |
| `structure-drawing`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-drawing-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-drawing-dark.png" width="420"> |
| `structure-ellipsoids`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-ellipsoids-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-ellipsoids-dark.png" width="420"> |
| `structure-preview`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-preview-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-preview-dark.png" width="420"> |
| `structure-preview-wide`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-preview-wide-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-preview-wide-dark.png" width="420"> |
| `structure-rest`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-rest-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-rest-dark.png" width="420"> |
| `structure-rest-wide`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-rest-wide-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-rest-wide-dark.png" width="420"> |
| `structure-selected`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-selected-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2218-screenshots/structure-selected-dark.png" width="420"> |

</details>
