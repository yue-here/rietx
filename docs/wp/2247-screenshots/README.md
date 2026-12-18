# WP-2247 — the Report tab: pictures for review

The rebuilt page at `/next`, Report tab of the bottom panel. The project is the shipped `nac`
example (a public pattern) fitted with its own staged plan, so the report has suggestions,
worst regions and unpartnered peaks. Crops are the tab at twice the size; whole windows are
1440 × 900 or 1000 × 900 at one device pixel per CSS pixel. "Before" is the code the
maintainer looked at on 2026-12-02; "After" is the head of PR #1967. The pictures for
questions 1 and 2 are the earlier ones: the browser tests' synthetic LaB6 pattern, with each
option B drawn by editing the built page in the screenshot script.

## What to decide

1. **Where the head line sits.** Ruled 2026-12-02: A, under the summary (as built). Kept here
   as the record.
2. **How the worst regions and unpartnered peaks are drawn.** Ruled 2026-12-02: A, tables
   ("Tables for the worst regions."). Kept here as the record.
3. **The tab's type, made to match the History tab's.** Every text was already at one size
   (14 px). The change is to the faces and the emphasis. A diagnostic's code, a suggestion's
   kind, a refused gate's code and a trend's template name move from mono to the text face,
   since they are names; numbers and dot-paths stay mono. Column heads drop from medium weight
   to the words' weight and keep the muted ink. Options: keep the change (lean), or keep codes
   in mono as before. The pick is the History tab's own (WP-2211 question 1), so the two tabs
   should move together.
4. **The 2θ in a table row.** Each row of the worst regions and the unpartnered peaks frames
   the pattern when clicked. Before, its 2θ cell was a link: bold, mono and in the accent's ink.
   After, it is a plain mono number, and the row's hover ground and pointer say it is a target,
   as a History row does. A suggestion's 2θ, alone at the right of its line, stays a link.
   Options: plain number (lean), or the link as before.

### Q1

| A | B |
|---|---|
| ![Head line under the summary, option A, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-A-light-crop.png) | ![Head line in the tab strip, option B, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-B-light-crop.png) |

<details><summary>Dark, and whole windows</summary>

![Head line, option A, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-A-dark-crop.png)

![Head line, option B, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-B-dark-crop.png)

![Head line, option A, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-A-light-window.png)

![Head line, option A, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-A-dark-window.png)

![Head line, option B, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-B-light-window.png)

![Head line, option B, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q1-head-line-B-dark-window.png)

</details>

### Q2

| A | B |
|---|---|
| ![Region lists as tables, option A, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-A-light-crop.png) | ![Region lists as rows, option B, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-B-light-crop.png) |

<details><summary>Dark, and whole windows</summary>

![Region lists, option A, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-A-dark-crop.png)

![Region lists, option B, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-B-dark-crop.png)

![Region lists, option A, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-A-light-window.png)

![Region lists, option A, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-A-dark-window.png)

![Region lists, option B, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-B-light-window.png)

![Region lists, option B, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q2-region-lists-B-dark-window.png)

</details>

### Q3

The head line and the fit diagnostics, at 1440 px:

| Before | After |
|---|---|
| ![Head line and diagnostics, before, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-before-light.png) | ![Head line and diagnostics, after, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-after-light.png) |

<details><summary>Dark, and whole windows</summary>

![Head line and diagnostics, before, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-before-dark.png)

![Head line and diagnostics, after, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-after-dark.png)

![Head line and diagnostics, before, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-before-light-window.png)

![Head line and diagnostics, before, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-before-dark-window.png)

![Head line and diagnostics, after, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-after-light-window.png)

![Head line and diagnostics, after, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-head-after-dark-window.png)

</details>

The suggestions, at 1000 px:

| Before | After |
|---|---|
| ![Suggestions, before, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-before-light.png) | ![Suggestions, after, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-after-light.png) |

<details><summary>Dark, and whole windows</summary>

![Suggestions, before, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-before-dark.png)

![Suggestions, after, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-after-dark.png)

![Suggestions, before, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-before-light-window.png)

![Suggestions, before, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-before-dark-window.png)

![Suggestions, after, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-after-light-window.png)

![Suggestions, after, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-suggestions-after-dark-window.png)

</details>

The Advanced section, open, at 1440 px:

| Before | After |
|---|---|
| ![Advanced section, before, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-before-light.png) | ![Advanced section, after, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-after-light.png) |

<details><summary>Dark, and whole windows</summary>

![Advanced section, before, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-before-dark.png)

![Advanced section, after, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-after-dark.png)

![Advanced section, before, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-before-light-window.png)

![Advanced section, before, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-before-dark-window.png)

![Advanced section, after, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-after-light-window.png)

![Advanced section, after, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q3-type-advanced-after-dark-window.png)

</details>

### Q4

| Before | After |
|---|---|
| ![Worst regions table, before, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-before-light.png) | ![Worst regions table, after, light](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-after-light.png) |

<details><summary>Dark, and whole windows</summary>

![Worst regions table, before, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-before-dark.png)

![Worst regions table, after, dark](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-after-dark.png)

![Worst regions table, before, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-before-light-window.png)

![Worst regions table, before, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-before-dark-window.png)

![Worst regions table, after, light, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-after-light-window.png)

![Worst regions table, after, dark, whole window](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2247-screenshots/q4-table-rows-after-dark-window.png)

</details>
