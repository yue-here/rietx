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

- **2026-12-19, follow-up** — Words, small controls and icons that stand in one row now line up. The
  maintainer wrote, on a picture of the status bar during a fit: "The misalignment of console
  starting the stop button and the icon is a little janky." The same fault was in the top bar, the
  tab rows, the graph headers, the Plan tab and the Refine row. An atom's label and species also
  jumped 2 px up for as long as a run was in flight. Now a row's words share one baseline and an
  icon's middle is the capitals' middle. The work is in PR #2388.

  *Causes, each fixed where it is.*
  - A button had a line height of 1.4 and the page's words take 1.35. Centred in one row, the two
    round to baselines a whole pixel apart in chromium. A button and a `.file` label now inherit
    (`app.css`).
  - A bar's 1 px rule left its contents centred on a half pixel, where a word rounds up the page and
    an icon down it. A bar with a rule under it now has 1 px of padding above (`.topbar`, `.tabs`,
    `.steps`).
  - A tab's 2 px underline lifts its word 1 px. What stands beside the tabs now has 2 px under it.
  - The status bar's hover readout, a size smaller, carries a line of the bar's own size.
  - An atom's label is a button at rest and a plain box during a run, and only a button centres its
    word by itself. Both are now flex boxes.
  - Two chevrons were drawn slightly below the middle of their box. The project name's
    triangle was a character, 1 px low, and is now the workflow menu's chevron, the mark
    `gui/STYLE.md` gives a menu button. Structure's a, b and c now sit on a line of their button's
    own face.

  *Measured* from the painted picture at device scale 2, every word set to a capital H, as the three
  densities compact / default / reading. An icon's offset is its middle less the capitals' middle,
  in px, and the worst icon of the row is given.

  | Row | Words' spread before | After | Icon before | After |
  |---|---|---|---|---|
  | Status bar | 1 / 1 / 1 | 0 | −0.25 / 1 / −0.5 | 0.75 / 0 / 0.5 |
  | Top bar | 0 / 0 / 1 | 0 | 1 / 1.25 / 1.75 | 0.75 / 0 / 0.5 |
  | Tab rows, with `?`, Graph, Table and maximise | 1 / 1 / 1 | 0 | 1.75 / 2.25 / 1.5 | 0.75 / 0.25 / 0.5 |
  | Pattern, Peaks and Background headers | 1 / 1 / 1 | 0 | 0.75 / 0.25 / 0.5 | 0.75 / 0 / 0.5 |
  | Structure header | 2 / 2 / 2 | 0 | 0.75 / 1.25 / 0.5 | 0.75 / 0 / 0.5 |
  | Refine row | 1 / 0 / 1 | 0 | none | none |
  | Atom row during a run, label against Wyckoff letter | 2 at default | 0 | | |

  The tab words moved down 1 px at default and stand where they did at the other two. The bars'
  heights, the underline and the click areas are unchanged. WebKit rounds to a screen pixel, half of
  one here. In it the top bar's and the tab rows'
  words spread by 0 and their icons sit within 0.5. Show all and the atom's label sit 0.5 off at compact.

  *Left.* The chevron in the plan's name and those after the slider names sit 1 px low at compact,
  and 0.75 or less at the other two. The compact step's 13 px words round up the page, and moving
  them means a new line height for every row. A number in a step's ring or a stage's square is
  centred in its ring, within 0.75 px of the words' middle, so nothing was changed there.
  A sweep of the Parameters, Interactive, Plan and Text tabs found no other word that moves up or
  down when a run starts.

  *Gates* (macOS arm64, Python 3.12, `[dev]` with playwright 1.66). Vitest 1188 passed, svelte-check
  0 errors, the other `test_gui_*` files with the docs, manual and portability tests 685 passed and 1 skipped, and the
  `test_gui_*_browser.py` files 150 passed. All nine new browser cases fail on main's build. CI runs none of
  them, and the full suite is left to CI. An earlier browser run failed once, where
  `test_new_project_asks_for_the_pattern_once_in_one_box` waited 30 s for a file chooser on a loaded
  machine. It passed four times alone.

  Next: nothing here. PR #2381's Stop is the same button, and its top bar the same bar, so they line
  up once that branch merges main. A new bar with a rule under it takes the pixel above. No rulebook
  line, no audit-table row and no name in the Python API.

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
