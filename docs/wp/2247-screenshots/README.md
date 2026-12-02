# WP-2247 — the Report tab at `/next`

Review pictures for `../2247-the-report-tab.md` § Questions. Each whole-window picture shows the
rebuilt page at 1440 × 900, one device pixel per CSS pixel. The project is the browser tests'
synthetic LaB6 pattern after one stage that frees the scale, so the fit is far off (Rwp 98.8 %),
Layer 1 abstains and nothing is suggested. The bottom panel was dragged to 430 px so the tab's
sections show. The prototype draws no report, so no prototype picture stands beside these.

Each question's region is boxed in red on the whole window, and `*-crop.png` is that box at
twice the size. Option A is what the branch builds. Option B was drawn by editing the built
page's DOM in the screenshot script, so it is a picture of the option, not code.

## The pictures

- `q1-head-line-A-*`: the head line (Rwp, GoF, Layer 1's regions, the unindexed and unobserved
  counts) as a line under the summary, inside the tab's scroll.
- `q1-head-line-B-*`: the same line at the right of the bottom panel's tab strip, beside the
  `?` box, where History puts its Graph and Table choice. It stays in view while the tab
  scrolls.
- `q2-region-lists-A-*`: the worst regions and the unpartnered peaks as tables with column
  heads, drawn as the History table is. The tab is scrolled to them.
- `q2-region-lists-B-*`: the same rows as today's panel draws them: no heads, each value with
  its unit or label beside it ("100.0 % χ²", "Rwp 98.8 %", "17 hkl").
