# WP-2387 — the bottom panel and the status bar under it

Milestone: gui-overhaul · Status: ✅ 2026-12-19 — the panel stays off the status bar and can be maximised; PR #2377, screens approved by the maintainer
Depends on: —

## Goal

The bottom panel never draws over the status bar. One button maximises it and restores it. The
status bar's buttons are easy to hit. A compared History node is named by its number.

## Context

The maintainer, 2026-12-19, verbatim:

> "jank on the console—see attached. the bottom bar also seems narrower than it should (hard to
> click the console button)"

> "There needs to be a button to maximize the console."

> "for the compare button, the label on the legend should give the node number as well."

His picture shows the tab row `Console / History 105 / Report` drawn over the top of the status bar.

**The overlap's cause.** The first GUI saved a shut Console as a height of 26 px, under the same
project key (`console_height`) the new page reads. `Frame.svelte`'s `readLayout` took any height
above zero. The panel was then 26 px tall and its tab row 36 px, so the row hung 11 px over the
status bar and took its clicks. Every project whose Console was shut in the first GUI carries the
value. Dragging the sash cannot produce it, since the drag stops at 90 px.

**The sibling.** In a window narrow enough to stack the graphs over the model (700 px) and no taller
than 360 px, the action bar was drawn over the bottom panel, by 11 to 71 px.

**The bar.** It measured 24 px with its 1 px rule, and the Console button 20 px. Those are the
prototype's values. WCAG 2.2's minimum target is 24 by 24 px.

### Practice (surveyed 2026-12-19; the table is in `docs/practice.md`)

- **VS Code, maximise** (`panelActions.ts`, `layout.ts`, microsoft/vscode main; the custom-layout
  page of its docs). One button at the right of the panel's title toggles "Maximize Panel" and
  "Restore Panel". It is in the command palette and has no default key. Opening an editor
  restores the panel. Hiding the panel and showing it again keeps it maximised
  (`workbench.panel.opensMaximized`, default `preserve`), and the state is stored per workspace.
  No double-click handler was found in `panelPart.ts` or `paneCompositePart.ts`.
- **JetBrains, maximise** (`ToolWindowHeader.kt`, intellij-community master; the help page
  "Manipulating the tool windows"). Maximize Tool Window stretches and restores. It has a key,
  Ctrl+Shift+Quote, and a double click on the header does the same.
- **VS Code, status bar** (its status bar stylesheet). The bar is 22 px tall. Each item takes the
  bar's whole height, so the last pixel row of the window is a hit.
- **WCAG 2.2, 2.5.8 Target Size (Minimum)**: 24 by 24 CSS px, with an exception for spacing.

### Choices made here

The maintainer approved the screens on 2026-12-19: "go with your leans" (relayed by the shift
lead). The review page put five to him, and all five stand as built: the bar's height, the icon,
the bar with Refine under a maximised panel, Compare restoring the panel, and the legend's width.
The other rows were not put to him.

| Choice | Alternative |
|---|---|
| The status bar is 28 px, 32 at reading density and 24 at compact | Keep 24, 28 and 22 and rely on the full-height hit area |
| A button with four corners, VS Code's icon | A chevron up and down, which its docs still describe |
| A double click on the tab row's empty part maximises, as in JetBrains | The button alone, as in VS Code |
| No key, as in VS Code | Ctrl+Shift+J opens the browser's developer tools |
| Maximised is not kept with the project, like every other hidden or shown panel here | Kept per project, as VS Code does |
| The bar with Refine stays at the foot under a maximised panel | The panel covers it, and the status bar's Stop is left |
| The legend keeps its width and cuts a long step name after its number | The legend widens to the name and covers more of the plot |
| Compare from a maximised History restores the panel, so the curve shows | Stay maximised |

## Non-goals

The run controls' own design (WP-2389), the parameters panel (WP-2388) and the start screen
(WP-2386).

## Tasks

- [x] A stored height under the panel's floor reads as the default, and the stacked panels keep floors
- [x] The status bar's height, and its buttons' hit areas
- [x] Maximise and restore
- [x] The compared node's number in the legend, and where the History panes name a node
- [x] Tests: vitest, and `tests/test_gui_bottom_panel_browser.py`
- [x] `gui/STYLE.md` and the manual's GUI guide
- [x] Skill: none. An agent driving rietx calls Python and meets none of this
- [x] The maintainer has seen the screens

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_bottom_panel_browser.py tests/test_gui_layout_browser.py tests/test_gui_settings_browser.py
```

## References

- https://github.com/microsoft/vscode/blob/main/src/vs/workbench/browser/parts/panel/panelActions.ts
- https://code.visualstudio.com/docs/configure/custom-layout
- https://github.com/JetBrains/intellij-community (`ToolWindowHeader.kt`)
- https://www.jetbrains.com/help/idea/manipulating-the-tool-windows.html
- https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html

## Handover log

- **2026-12-19, follow-up** — The status bar's words sit on one line. The maintainer wrote, on a
  picture of the bar during a fit: "The misalignment of console starting the stop button and the
  icon is a little janky." Console and Stop were painted 1 px above the stage word, and the icon
  1 px below the middle of "Console". Now every word in the bar shares one baseline and the icon's
  middle is the capitals' middle. The same change lines up the rows above the graphs, the Plan
  tab's "+ Add" and the Refine row. The work is in PR #PRNUM.

  *Cause.* `app.css` gave a button a line height of 1.4 and the page's words take 1.35. Centred in
  one row, 19.6 px and 18.9 px lines round to baselines a whole pixel apart in chromium. A button
  and a `.file` label now inherit the line height. The hover readout is set a size smaller than the
  bar, so its items now carry a line of the bar's own size (`Frame.svelte`, `.ro`).

  *Measured* from the painted picture at device scale 2, every word set to a capital H. A baseline
  is in px from the bar's top, and the icon's offset is its middle less the middle of "Console".

  | Density, bar | Console, Stop, findings | Stage word or last line | Readout | Icon | After, all words | Icon after |
  |---|---|---|---|---|---|---|
  | compact, 24 px | 17 | 16 | not read | −0.25 | 16 | 0.75 |
  | default, 28 px | 18 | 19 | 18 | 1 | 19 | 0 |
  | reading, 32 px | 22 | 21 | not read | −0.5 | 21 | 0.5 |

  At rest, running, running with a count, after a run, after a failed run, with the bottom panel
  open, and in dark, the baselines are the same. In chromium they also agree at eight device scales
  from 1 to 3, with the icon within 0.9 px. WebKit rounds to a screen pixel, half that here. It drew one
  baseline before, but for Stop at compact, 0.5 px low, and draws one now. The readout at the other
  two densities is held by the browser test.

  *Siblings, fixed by the same line* (words' spread before, then after, at the worst density).
  Pattern, Peaks and Background headers, 1 to 0. Structure header, its Balls and Ellipsoids against
  its title, 1 to 0. Refine row, 1 to 0 at reading and compact. Plan tab's Free row against
  "+ Add", 1 to 0. Top bar's workflow name against the project name, 1 to 0 at reading.

  *Siblings left, each with another cause.* A tab's 2 px underline lifts its word, so the row's `?`,
  Graph and Table sit 1 px lower and the maximise button's icon 1.75 to 2.5 px lower. At reading that
  icon went from 1.5 to 2.5, since the tabs' words moved up a pixel. The top bar's 1 px rule leaves
  its contents on a half pixel, and its icons sit 0.75 to 1.75 px low, as before. Structure's a, b
  and c sit 1 to 2 px above the row. A step's ringed number sits 2.5 px below its name, and a plan
  stage's number up to 1 px above its row. An atom's label and species are painted 2 px higher
  during a run than at rest, because the fixed cell does not centre its word as the editable one does.

  *Gates* (macOS arm64, Python 3.12, `[dev]` with playwright 1.66). Vitest 1188 passed, svelte-check
  0 errors, the other `test_gui_*` files with the docs, manual and portability tests 685 passed and
  1 skipped, and the `test_gui_*_browser.py` files 150 passed. On main's build 8 of the 9 new browser
  cases fail. The ninth is the Refine row at the default density, which was already right. CI runs
  none of them, and the full suite is left to CI.

  Next: nothing here. PR #2381's Stop is the same button, so it lines up once that branch merges
  main. No rulebook line, no audit-table row and no name in the Python API.

- **2026-12-19** — The Console's tab row no longer lies over the status bar. It did so in every
  project whose Console was shut in the first GUI, because that GUI saved the shut height and the
  new page drew it. The bottom panel now has a button that fills the window with it, and Refine
  stays in reach while it does. The status bar is a little taller, and its buttons take a click
  anywhere in its height. A compared History node is named by its number and then its step. The
  maintainer approved the screens the same day. The work is in PR #2377.

  *Done.* `Frame.svelte` (`BOTTOM_MIN`, `maxed`, `filled`, `openGraphs`, `openModel`), `next.css`
  (`--status-h` and the buttons' `::after`), `history.ts` (`nodeName`), `gui/STYLE.md`, the GUI
  guide. No open WP owned this; number 2387 was assigned by the shift.

  *Measured* (macOS arm64, Python 3.12, `[dev]` with playwright). With `origin/main`
  merged in at c48a3b386: vitest 1159 passed, svelte-check 0 errors, the `test_gui_*_browser.py`
  files 130 passed and 1 failed (below), and the other `test_gui_*` files with the docs, manual
  and portability tests 613 passed and 1 skipped. The manual's 22 build tests timed out in that
  run on a loaded machine. The build run by itself passes
  with `-W`, and all of them passed before the merge. No full suite ran here: CI's run on the pushed
  head is the full one.
  On main's build ten of the eleven browser tests first written fail. The eleventh drags the sash,
  which never produced the fault. CI runs none of them.

  *Review* (`/code-review high --fix`). Five findings, all accepted, in the second commit. A
  maximised panel covers the graphs and the model and leaves them mounted, which hiding the
  graphs never did. So Delete removed an excluded region nobody could see, and the palette
  offered to save a picture of a plot with no size. A new window key handler on a graph has to
  read `onscreen` for the same reason. Structure's and Interactive's handlers take Esc alone and
  were left.

  *Gotchas.* `npm run build` needs `python3` at 3.10 or later, so put the venv first on PATH.
  Two browser tests race on a loaded machine, and both do it on unmodified main.
  One is `test_undo_steps_back_across_an_applied_edit_and_a_run`. The other is the `keys` section
  of `test_gui_inventory_browser.py`, at rows 235, 243 and 244. Run twelve times each side by side,
  that section failed 5 times on main and 3 times here. Row 243 picked a help mark that stayed
  invisible while the page looked normal. Neither test was changed.

  *Audit.* No rulebook line, no audit-table row, no name in the Python API. The skill has nothing
  to gain.

  Next: nothing here. WP-2388 and WP-2389 merge after PR #2377 and touch the same
  window. A new graph or panel under `.app` is hidden and stays mounted while the bottom panel is
  maximised. Code that brings one forward calls `openGraphs` or `openModel`.
