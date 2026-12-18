# WP-2227 — how a Refine ran: the options, drawn

Pictures for the three questions in `../2227-the-gui-shows-how-a-refine-ran.md`. Each
whole-window picture is the rebuilt page at `/next`, 1440 × 900, one device pixel per CSS pixel,
on the `fap` example. The page is the R4 branch's build (WP-2231, `49bacf929`). Each option is
drawn over the real page by editing its DOM in a scratch probe; nothing in `gui/src` changed.
A dashed magenta box marks the part an option changes. The box is not part of any design.
Every whole-window picture comes in light and dark. A `-crop-light` file zooms on the boxed
part.

The numbers are real fits of `fap`, except one. A one-stage re-fit lands at Rwp 9.25 %, the same
as the staged fit. The staged run that frees atom positions ends at 9.23 %. The fallback's
discarded Rwp of 45.21 % is illustrative, since no real fit has triggered the fallback.

## No open question

This page asks nothing. [WP-2227](../2227-the-gui-shows-how-a-refine-ran.md) is closed, and its handover log says what the pictures were for.

## The three states

- **one**: Refine on a converged model ran one stage.
- **released**: the plan gained a seventh stage freeing atom positions, which the last fit held,
  so Refine ran in stages.
- **fallback**: the one-stage re-fit was rejected, so the plan ran in stages from the same start.

## The pictures

Today's behaviour, for reference:

- `ladder-blank-one-*.png`: what the Plan tab shows today after a one-stage re-fit. Every
  stage's Rwp is blank. This is why today's GUI always runs in stages.
- `status-today-*.png`: the status bar during a real one-stage re-fit. It reads
  `warm_refit (1/1)`, the internal stage name.

Question 1 (where) with question 2 (the ladder after one stage), in the Plan tab:

- `ladder-row-one-*.png`: one row stands in for the plan. A block after the stages, drawn
  like the closing stage, reads "One stage", "Free Everything above, at once", 20 free and
  Rwp 9.25 %. The stage rows keep their counts and leave Rwp blank.
- `ladder-span-one-*.png`: the plan's rows with one Rwp spanning them. A bracket joins the six
  stages' Rwp slots, with Rwp 9.25 % and "all six at once" at its middle.
- `ladder-row-released-*.png`: a staged run, with the chip of what the last fit held marked by
  an accent ring and dot. Its tooltip names it. This is question 3's "mark it" option.
- `ladder-row-fallback-*.png`: a staged run, with the discarded one-stage try as a greyed block
  above stage 1: "One stage, discarded", its Rwp struck through, and "Diverged, so the plan ran
  in stages from the same start".

Question 1, beside Rwp on the Pattern graph's title line (the Parameters tab is in front, to
show the feedback needs no Plan tab):

- `title-one-*.png`: "One stage: the model had converged".
- `title-released-named-*.png`: "In stages: Atom position shift was held". Question 3's "name
  it" option.
- `title-released-unnamed-*.png`: "In stages". Question 3's "do not name it" option.
- `title-fallback-*.png`: "In stages: the one-stage re-fit diverged".

Question 1, in the Console:

- `console-all-*.png`: the Console after three Refines, one per state. After each
  `ref.fit(...)` line, a comment carries the plan line that `Refinement.summary()` prints. The
  first two are the real lines from these fits; the third is WP-2224's fallback text.

## As built (2026-11-22)

The rulings of 2026-11-22, built at `/next` (WP-2227 § Rulings). Each picture is a real fit of
`fap` driven over the GUI server, 1440 × 900, with nothing drawn over the page. The fallback is
a real staged run after a one-stage fit the probe made the library reject, as the server test
does, so its words are "was discarded"; a one stage that diverged reads "diverged".

- `built-title-one-*.png`: after a one-stage re-fit, "One stage: the model had converged"
  beside Rwp.
- `built-plan-one-*.png`: the Plan tab after it. One row stands in for the stages, drawn like
  the closing stage, with 20 free and Rwp 9.25 %. The stage rows keep their counts.
- `built-title-released-*.png`: the plan gained a seventh stage freeing atom positions, so the
  Refine ran in stages: "In stages: Atom position shift was held".
- `built-title-fallback-*.png`: "In stages: the one-stage re-fit was discarded".
- `built-console-*.png`: the Console of a page that watched the re-fits, one comment per fit.
- `built-status-one-light.png`: the status bar while a one-stage re-fit runs, in the title
  line's words.

Where the Show choice sits, with a preview up after a one-stage re-fit, at 1440 × 900 and
1000 × 640. With the choice on the title line, the line had 311 px at 1440 and the words need
437-497 px, so they were cut. With the choice in the legend, the line has 494 px and nothing is
cut at 1440. At 1000 the graph panel is about 215 px wide beside the Interactive tab, and the
line is cut in both layouts, as it was before this WP. The legend layout shipped.

- `layout-title-{preview,last}-{1440,1000}-light.png`: the choice on the title line.
- `layout-legend-{preview,last}-{1440,1000}-light.png`: the choice in the legend, under the
  curves it chooses between.

<details>
<summary>Every picture in this folder</summary>

| Light | Dark |
|---|---|
| `built-console`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-console-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-console-dark.png" width="420"> |
| `built-plan-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-plan-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-plan-one-dark.png" width="420"> |
| `built-status-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-status-one-light.png" width="420"> |  |
| `built-title-fallback`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-fallback-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-fallback-dark.png" width="420"> |
| `built-title-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-one-dark.png" width="420"> |
| `built-title-released`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-released-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/built-title-released-dark.png" width="420"> |
| `console-all`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/console-all-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/console-all-dark.png" width="420"> |
| `console-all-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/console-all-crop-light.png" width="420"> |  |
| `ladder-blank-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-blank-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-blank-one-dark.png" width="420"> |
| `ladder-blank-one-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-blank-one-crop-light.png" width="420"> |  |
| `ladder-row-fallback`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-fallback-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-fallback-dark.png" width="420"> |
| `ladder-row-fallback-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-fallback-crop-light.png" width="420"> |  |
| `ladder-row-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-one-dark.png" width="420"> |
| `ladder-row-one-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-one-crop-light.png" width="420"> |  |
| `ladder-row-released`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-released-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-released-dark.png" width="420"> |
| `ladder-row-released-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-row-released-crop-light.png" width="420"> |  |
| `ladder-span-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-span-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-span-one-dark.png" width="420"> |
| `ladder-span-one-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/ladder-span-one-crop-light.png" width="420"> |  |
| `layout-legend-last-1000`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-legend-last-1000-light.png" width="420"> |  |
| `layout-legend-last-1440`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-legend-last-1440-light.png" width="420"> |  |
| `layout-legend-preview-1000`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-legend-preview-1000-light.png" width="420"> |  |
| `layout-legend-preview-1440`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-legend-preview-1440-light.png" width="420"> |  |
| `layout-title-last-1000`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-title-last-1000-light.png" width="420"> |  |
| `layout-title-last-1440`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-title-last-1440-light.png" width="420"> |  |
| `layout-title-preview-1000`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-title-preview-1000-light.png" width="420"> |  |
| `layout-title-preview-1440`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/layout-title-preview-1440-light.png" width="420"> |  |
| `status-today`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/status-today-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/status-today-dark.png" width="420"> |
| `status-today-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/status-today-crop-light.png" width="420"> |  |
| `title-fallback`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-fallback-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-fallback-dark.png" width="420"> |
| `title-fallback-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-fallback-crop-light.png" width="420"> |  |
| `title-one`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-one-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-one-dark.png" width="420"> |
| `title-one-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-one-crop-light.png" width="420"> |  |
| `title-released-named`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-named-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-named-dark.png" width="420"> |
| `title-released-named-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-named-crop-light.png" width="420"> |  |
| `title-released-unnamed`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-unnamed-light.png" width="420"> | <img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-unnamed-dark.png" width="420"> |
| `title-released-unnamed-crop`<br><img src="https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2227-screenshots/title-released-unnamed-crop-light.png" width="420"> |  |

</details>
