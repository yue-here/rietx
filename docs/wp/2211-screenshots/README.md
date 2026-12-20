# WP-2211 — the History tab: pictures for review

Review pictures for `../2211-the-history-table.md`. Each picture is the rebuilt page at `/next` on
the `fap` example, GSAS's fluorapatite tutorial pattern, a public teaching dataset that ships
with rietx. The example ran
its staged plan (nodes n0001 to n0006, the last named `plan`). It was made current at `cell`
(n0003) and ran one more stage, `biso` (n0007), so the tree has a fork. `sample_lor` (n0004)
carries the note "size and strain freed". The console was dragged 120 px taller so all eight rows
show. Every click was a real pointer event. "Before" is PR #1964 as you saw it on 2026-12-02.
"After" is this commit.

## What to decide

1. **The details pane's type.** Before, the pane mixed four type styles in its first two lines: a
   mono node id at medium weight, the step name at medium weight, "current" in the accent's ink,
   and the call in mono. After, the step name is the heading at the page's heading weight. The
   node id and "current" join the muted line of facts under it. Only the call stays in mono,
   because a person copies it. Everything is at the words' size, 14 px, where it was 13 px. The
   pane draws 4 styles, where it drew 5. Lean: after.
2. **The list's rows.** Before, the node id and a tag were mono. Compare and Restore were 13 px
   beside 14 px names. "current" was in the accent's ink. After, ids and tags are words, in the
   text face. The buttons take the words' size. The tag, the note and "current" share the muted
   ink, and the row's tint still marks the current node. Rwp, GoF, Free and the time stay mono,
   so the digits line up. The Table view's column heads lose their medium weight and keep the
   muted ink. The Graph view draws 4 styles, where it drew 6. The Table view draws 5, where it
   drew 8. Lean: after.
3. **The value diff's type.** Before, the header's node id, the picker and the filter were mono,
   and the picker's text was black on both themes' light ground. After, the header is words at
   14 px in the page's ink. The paths and the numbers stay mono. The column heads match the
   list's. The pane draws 4 styles, where it drew 6. Lean: after.
4. **A narrow window.** Before, at 1000 px the list kept 360 px beside the diff and cut off its
   own Rwp column. After, the list never gets narrower than its rows: 593 px in the Graph view and
   684 px in the Table view, measured off the rows drawn. Where the diff cannot sit beside that,
   it takes the list's place, and × brings the list back, as you ruled on 2026-12-01. Where the
   details pane cannot sit beside it, the pane folds away and leaves nothing on screen. So the
   details show from a window 1033 px wide in the Graph view (1124 px in the Table view), and the
   diff sits beside the list from 1233 px (1324 px). Lean: after. The open part is what the folded
   details leave. Nothing is built, so a narrow window shows a node's details only after it
   widens. The alternative is a control that brings the pane back over the list, which would be
   the tab's first new control.

### Q1

| Before | After |
|---|---|
| ![The details pane before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-before-light.png) | ![The details pane after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-after-light.png) |

<details><summary>Dark, and whole windows</summary>

| Before | After |
|---|---|
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q1-details-after-dark-window.png) |

</details>

### Q2

| Before | After |
|---|---|
| ![The Graph view's rows before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-before-light.png) | ![The Graph view's rows after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-after-light.png) |
| ![The Table view's rows before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-before-light.png) | ![The Table view's rows after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-after-light.png) |

<details><summary>Dark, and whole windows</summary>

| Before | After |
|---|---|
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-rows-after-dark-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q2-table-after-dark-window.png) |

</details>

### Q3

| Before | After |
|---|---|
| ![The value diff before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-before-light.png) | ![The value diff after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-after-light.png) |

<details><summary>Dark, and whole windows</summary>

| Before | After |
|---|---|
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q3-diff-after-dark-window.png) |

</details>

### Q4

The bottom panel of a 1000 px window. The first row is Compare values… on `sample_lor`. The
second row is a click on `sample_lor`.

| Before | After |
|---|---|
| ![The diff at 1000 px before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-before-light.png) | ![The diff at 1000 px after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-after-light.png) |
| ![The details at 1000 px before](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-before-light.png) | ![The details at 1000 px after](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-after-light.png) |

<details><summary>Dark, and whole windows</summary>

| Before | After |
|---|---|
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-before-dark.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-after-dark.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-diff-after-dark-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-before-light-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-after-light-window.png) |
| ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-before-dark-window.png) | ![](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q4-narrow-details-after-dark-window.png) |

</details>

## Earlier pictures

### The pictures

- `history-graph-*.png`: the tab at rest, in the Graph view it opens in. The console was dragged
  120 px taller so all eight rows show. The fork leaves the trunk at `cell` with a rounded
  corner in the second lane's colour. The head's row is tinted and carries "current"; the node
  named `plan` shows its name after its step. Since the maintainer's look, every column is as
  wide as its widest cell, so Rwp, Compare and Restore follow the step name: from the step's
  first letter to the end of Rwp is 292 px, where it was 1170 px. The head's Restore is
  disabled.
- `history-graph-1000-*.png`: the same at 1000 × 900. The rows keep the same widths, since
  nothing in them depends on the window's width.
- `alt-graph-capped-*.png`: the candidate not taken. The old layout with each row capped at
  760 px, so the step name still takes the spare width up to the cap and Rwp sits 503 px from
  it. The tint stops at the cap.
- `history-table-*.png`: Table pressed in the Graph | Table choice at the strip's right. The
  columns are Node, Step, Rwp, GoF, Free and When, with the row actions last.
- `history-compare-*.png`: in the Graph view, Compare pressed on `sample_lor` (n0004). Its curve
  is drawn dashed on the Pattern graph and its step name joins the legend last, so no other
  label moves. The row takes the third surface tint and its Compare reads as pressed.
- `history-restore-*.png`: in the Graph view, Restore pressed on the same row. The node's
  differing values wait as pending edits, drawn in the Parameters panel as any typed edit is.
  The action bar counts them and offers Revert, Apply and "Apply and refine". Nothing is
  written yet.
- `history-menu-*.png`: a right-click on the head's row. The menu reads Make current, Branch
  from here…, Name… and Note…. Each tooltip's second line is the Python call. The row sits at
  the window's foot, so the menu opens above the pointer.
- `history-help-*.png`: the strip's `?` box. It opens above its button, since the strip is at
  the window's foot, and its link goes to the GUI chapter's History section.
- `alt-compare-prototype-ink-dark.png`: the alternative to `history-compare-dark.png`, with the
  compared curve in the prototype's dark ink, `#d2c9bd`. That ink is the observed points' own
  colour, which is why the shipped dark value differs (open item 1 below).

The `history-table`, `history-menu`, `history-help` and `alt-compare` pictures predate the
maintainer's look and show the Table view. Taken 2026-11-22 on macOS (arm64) with the cached chromium, against the dist this branch
commits, with `RIETX_STATE_DIR` pointed at a temporary directory. Every click and drag was a
real pointer event. The pointer was then moved to the status bar, so no tooltip shows.

### The maintainer's look, 2026-11-22

Recorded in `../2211-the-history-table.md` § Rulings. The compared curve's dark ink, the
switch's place and the stage's own step names are kept. The Graph view was tightened (above).
The manual stays as it is until the swap.

### Placement options for rows 155 and 158 (2026-11-23)

The briefs are `../2211-the-history-table.md` § Questions 6 and 7. The same tree as above, with
a note added to `sample_lor` (n0004). Each picture shows one option after real clicks, at
1440 × 900 unless the name says 1000. The options were drawn by a patch to the page that was
never committed, built in a scratch copy of the tree. The dashed box was drawn afterwards to mark
the region that changes.

- `q155-a-disclosure-*.png`: the chevron on `sample_lor` clicked. Its details open under the
  row, 114 px tall, and three rows leave the tab.
- `q155-b-pane-*.png`: `sample_lor` clicked. A 440 px pane at the tab's right shows its details.
  `q155-b-pane-1000-*.png` is the same at 1000 wide.
- `q155-c-popover-*.png`: `sample_lor` clicked. A floating box beside the row shows its details.
- `q158-a-pane-*.png`: Compare values… on `sample_lor`'s menu. A 640 px pane at the tab's right
  shows the 20 values that differ from the current node. `q158-a-pane-1000-*.png` is the same at
  1000 wide, where the list scrolls sideways.
- `q158-b-replace-*.png`: the same diff in place of the list, with ← All nodes to return.
- `q158-c-dialog-*.png`: the same diff in a 720 × 460 px window over the page.

### Rows 155 and 158 as built (2026-12-02)

The same tree as the options above, at 1440 × 900, light and dark, after real clicks.

- `history-details-*.png`: `sample_lor` clicked. The 440 px pane shows its call, how it ended,
  its note and "No diagnostics".
- `history-diff-*.png`: Compare values… on `sample_lor`'s menu. The 640 px pane shows the 20
  values that differ from the current node, with the picker for the other node in its header.

### Where each of today's features lives

Rows are WP-2214's inventory rows 152-160 (the bottom panel's History).

| Row | Today's feature | Where it lives at `/next` | Picture |
|---|---|---|---|
| 152 | The history graph with lanes | the Graph view, the default; the Table view on request; the node count on the tab | `history-graph`, `history-table` |
| 153 | Select a node; its API call | the call in the row's tooltip | not pictured (a tooltip) |
| 154 | ⇄ compare | Compare on the row overlays its fit on the pattern | `history-compare` |
| 155 | The selected node's details | a 440 px pane at the tab's right, for the clicked row (question 6, ruled 2026-12-01) | `history-details`; the options `q155-*` |
| 156 | Checkout, Tag, Branch, Label | the row's context menu in plain words; Restore loads a node as pending edits | `history-menu`, `history-restore` |
| 157 | The checkout warning | removed; Restore is undone by Revert | `history-restore` |
| 158 | The diff panel | Compare values… on the menu opens it in a 640 px pane, against the current node or one picked (question 7, ruled 2026-12-01) | `history-diff`; the options `q158-*` |
| 159 | "No history yet" | unreachable: a project always has its root node | — |
| 160 | `h` opens History | dropped (rows 238-240) | — |

### Every earlier picture

`alt-compare-prototype-ink-dark.png`

![alt-compare-prototype-ink-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/alt-compare-prototype-ink-dark.png)

`alt-graph-capped-dark.png`

![alt-graph-capped-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/alt-graph-capped-dark.png)

`alt-graph-capped-light.png`

![alt-graph-capped-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/alt-graph-capped-light.png)

`history-compare-dark.png`

![history-compare-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-compare-dark.png)

`history-compare-light.png`

![history-compare-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-compare-light.png)

`history-details-dark.png`

![history-details-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-details-dark.png)

`history-details-light.png`

![history-details-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-details-light.png)

`history-diff-dark.png`

![history-diff-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-diff-dark.png)

`history-diff-light.png`

![history-diff-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-diff-light.png)

`history-graph-1000-dark.png`

![history-graph-1000-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-graph-1000-dark.png)

`history-graph-1000-light.png`

![history-graph-1000-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-graph-1000-light.png)

`history-graph-dark.png`

![history-graph-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-graph-dark.png)

`history-graph-light.png`

![history-graph-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-graph-light.png)

`history-help-dark.png`

![history-help-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-help-dark.png)

`history-help-light.png`

![history-help-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-help-light.png)

`history-menu-dark.png`

![history-menu-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-menu-dark.png)

`history-menu-light.png`

![history-menu-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-menu-light.png)

`history-restore-dark.png`

![history-restore-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-restore-dark.png)

`history-restore-light.png`

![history-restore-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-restore-light.png)

`history-table-dark.png`

![history-table-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-table-dark.png)

`history-table-light.png`

![history-table-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/history-table-light.png)

`q155-a-disclosure-dark.png`

![q155-a-disclosure-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-a-disclosure-dark.png)

`q155-a-disclosure-light.png`

![q155-a-disclosure-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-a-disclosure-light.png)

`q155-b-pane-1000-dark.png`

![q155-b-pane-1000-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-b-pane-1000-dark.png)

`q155-b-pane-1000-light.png`

![q155-b-pane-1000-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-b-pane-1000-light.png)

`q155-b-pane-dark.png`

![q155-b-pane-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-b-pane-dark.png)

`q155-b-pane-light.png`

![q155-b-pane-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-b-pane-light.png)

`q155-c-popover-dark.png`

![q155-c-popover-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-c-popover-dark.png)

`q155-c-popover-light.png`

![q155-c-popover-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q155-c-popover-light.png)

`q158-a-pane-1000-dark.png`

![q158-a-pane-1000-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-a-pane-1000-dark.png)

`q158-a-pane-1000-light.png`

![q158-a-pane-1000-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-a-pane-1000-light.png)

`q158-a-pane-dark.png`

![q158-a-pane-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-a-pane-dark.png)

`q158-a-pane-light.png`

![q158-a-pane-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-a-pane-light.png)

`q158-b-replace-dark.png`

![q158-b-replace-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-b-replace-dark.png)

`q158-b-replace-light.png`

![q158-b-replace-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-b-replace-light.png)

`q158-c-dialog-dark.png`

![q158-c-dialog-dark.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-c-dialog-dark.png)

`q158-c-dialog-light.png`

![q158-c-dialog-light.png](https://github.com/yue-here/rietx/raw/e642fc5b2d017fb11ed651e361d1af78e08c3506/docs/wp/2211-screenshots/q158-c-dialog-light.png)
