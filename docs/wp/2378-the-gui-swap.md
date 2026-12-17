# WP-2378 — the swap: `/` serves the rebuilt GUI, today's shell goes, and the manual is rewritten for it

Milestone: gui-overhaul · Status: 🔄 2026-12-17 — preconditions 1 and 2 measured; 19 inventory gaps listed as tasks; the manual, the review page and the swap remain
Depends on: 2214 (the rebuild's plan, its inventory and § The swap); 2243 (R7, the last piece)
Priority: P2 2026-12-16 — the step the open milestone was opened for; all seven rebuild pieces are closed

## Goal

`rietx gui` opens the rebuilt page at `/`. Today's page, its shell and every panel nothing else
imports are deleted, and `--new` goes. The manual's GUI chapters describe the rebuilt page, with
screenshots retaken from it. The milestone's acceptance rows 2 and 13 hold on that tree.

## Context

### What the swap is

The maintainer ruled on 2026-11-11 to rebuild the GUI's front end from the prototype beside
today's, and to replace today's page once the new one reaches parity. WP-2214 § The swap names
four conditions, all on one tree:

1. every inventory row whose home is not "removed" can be reached on the new page, checked by a
   browser pass that walks the inventory and is recorded in the swap's PR;
2. the layout-shift browser test (acceptance row 1) passes on the new page for every control;
3. the manual's GUI chapters are rewritten for the new page, and their screenshots retaken;
4. the maintainer has looked at every screen.

The swap deletes today's shell and its panels, so its PR waits on the maintainer's approval
(WP-2214 § The swap). A deletion is one of the maintainer's own triggers too.

The inventory is WP-2214 § The inventory: 254 rows, one per feature a person could see or use in
today's GUI on `origin/main` at 68fd06973, each with its home in the new design. WP-2243 later
removed rows 189 and 190 and parts of 178 and 181 (Yue, 2026-12-16, its Q13).

### Where the two pages live today

- **Pages.** `gui/index.html` and `gui/src/main.ts` mount today's `gui/src/App.svelte`.
  `gui/next.html` and `gui/src/next/main.ts` mount the rebuilt `gui/src/next/Frame.svelte`.
  `gui/vite.config.ts` builds them in two passes; the second (`--mode next`) writes `next.html`,
  `assets/next.js` and `assets/next.css` beside the first's output.
- **Server.** `src/rietx/gui/server.py` serves today's page at `/` and the rebuilt one at
  `NEXT_PAGES` (`/next`, `/next/`). `rietx gui --new` (`server.py`'s `--new`, the `new`
  argument of the launcher, and its line in `src/rietx/cli.py`'s usage text) opens `/next`.
- **What `/next` imports from today's tree.** Six panels: `panels/Browse.svelte`,
  `panels/FileMenu.svelte`, `panels/NewProject.svelte`, `panels/Palette.svelte`,
  `panels/Recovery.svelte`, `panels/Splitter.svelte`. Six root components: `Facts.svelte`,
  `HeldMark.svelte`, `Help.svelte`, `HelpPopover.svelte`, `Padlock.svelte`,
  `SpaceGroup.svelte`. These stay. Measured with
  `grep -rhoE "from ['\"][^'\"]+\.svelte['\"]" gui/src/next` and the same over each kept panel,
  2026-12-16.

### What the swap deletes

Re-measure the import graph on the tree the deletion lands on, since a piece merged after this
list may import one more panel.

- `gui/index.html`, `gui/src/main.ts`, `gui/src/App.svelte`, `gui/src/App.test.ts`.
- Every panel under `gui/src/panels/` but the six above: `ActionBar`, `Background`,
  `Checklist`, `Console`, `Exports` (with `Exports.test.ts`), `History`, `Interactive`, `Model`,
  `Params`, `Peaks`, `PeakWindows`, `Plan`, `Plot`, `Report`, `Series`, `Start`,
  `Structure3D`, `Stubs`, `Text`.
- Each `gui/src/lib` module only those panels import, found by the same grep after the panels
  go. Three lib tests read a deleted panel's source and lose that case:
  `lib/history.test.ts` (reads `panels/History.svelte`), `lib/resize.test.ts`
  (`panels/Model.svelte`), `lib/help.test.ts` (its list of `panels/*` help keys).
- The first build pass in `gui/vite.config.ts`, so one pass builds the page served at `/`.
- `NEXT_PAGES` and `--new`. Decide whether `/next` redirects to `/` for a while or simply goes.
  Nobody outside the project bookmarks it, since rietx has few users, all in direct contact.
- The recovery copy's Model arm (`src/rietx/gui/recovery.py`), which WP-2213 added for today's
  Model panel. The milestone record says it goes with that panel.
- `gui/CLAUDE.md`'s sections on deleted panels (WP-2214 § Tests and the manual: "Its sections on
  deleted panels are pruned at the swap"). Another runner may be editing that file; merge, never
  overwrite.

### The tests that move from `/` to the new page

CI installs no playwright, so every `tests/*_browser.py` skips there. Each PR of this WP runs them
all locally, by glob, and quotes the counts.

- `tests/test_gui_layout_browser.py`. Its first twenty tests (to `test_the_file_menu_moves_nothing`)
  and `test_today_s_terms_box_leaves_no_stale_hold` drive `/`. The rest drive `/next`. At the
  swap the `/` cases go and every `url + "next"` becomes `url`.
- `tests/test_gui_browser.py` (four tests, the inks the pattern panel paints) drives `/`. Port it
  to the new Pattern graph, since what it checks is the chart's ink and the chart module stays.
- `tests/test_gui_peaks_browser.py` (two tests: the coverage said beside the candidates, Adopt on
  every row) drives `/`. Both behaviours live in the Index and Judge steps now; port or fold into
  the steps' cases in `test_gui_layout_browser.py`.
- `tests/test_structure3d_browser.py` opens the viewer through today's Model tab. Point `_open`
  at the Structure graph tab instead. Its viewer and renderer cases stay.
- `tests/test_gui_recovery_browser.py` waits for `.actions button.refine` on `/`, and its last case
  types into today's Model form. Move the first four to the new page; the Model case goes with
  the Model arm.
- `tests/test_gui_switch_browser.py` has one case per page. Today's goes.
- `tests/test_gui_inventory_browser.py` (this WP) walks the inventory on `/next`. At the swap its
  URL becomes `/`.
- `tests/test_gui_dist.py`, `tests/test_gui_server.py`, `tests/test_gui_manual.py` name `/next`
  or the two-pass dist. Each follows the server.

### The manual

WP-2214 § Tests and the manual holds this, restated here. `docs/docs/reference/gui-guide.md`,
`docs/docs/reference/gui-power.md` and `docs/docs/start/gui-quickstart.md` are rewritten for the
new page. `docs/docs/make_screenshots.py` drives `/`, and every GUI screenshot under
`docs/docs/screenshots/` is retaken. The manual's figures and screenshots stay in the repository
(WP-2377 § Non-goals), unlike review pictures, which never land in it.

Two things the rewrite must say, each placed at the swap by an earlier WP:

- `reference/gui-guide.md` § History: the History tab's plain menu words and its Graph and Table
  views (WP-2211 ruling 5; the maintainer placed it at the swap, 2026-11-22).
- How a Refine ran (WP-2227): the words beside Rwp on the Pattern graph's title line, the
  one-stage row in the Plan tab, the Console's plan line, and that Refine re-fits a converged
  model in one stage.

`tests/test_gui_manual.py` partitions the routes and the tab strip against the chapters. The
new page's tab names join `tests/data/gui/panels.json` at the swap, and the `/next` route leaves
its exclusions.

### File › Export gains the structure image

Inventory row 79 puts the structure's picture under the canvas's context menu *and* File ›
Export. R3 built the context menu only, since the File menu was today's panel then (milestone
record, Swap row). Issue #1667 item 1 asks for the structure image among the exports, with the
POV-Ray, glTF and SVG writers as they land. The File menu is `panels/FileMenu.svelte`, which the
new page already imports, so this lands before or with the swap.

### The tier of what this WP adds

No flag, threshold or automatic action. The inventory walk is a test.

## Non-goals

- Named themes (Solarized and the rest): after the swap, by the milestone record.
- The desktop app and the browser build: later milestones.
- Any redesign. A row the walk finds unbuilt is built to its written home; a home that needs a
  design call goes to the maintainer as a whole screen, never as a single value.

## Tasks

- [x] **File the WP** and fill the milestone's Swap row with it.
- [x] **The inventory walk** (precondition 1, acceptance row 13): `tests/test_gui_inventory_browser.py`
      walks WP-2214's inventory on `/next` with real clicks and records each row reachable or not.
      Each row it cannot reach becomes a task below. Of 254 rows, 21 are removed by ruling, 193
      are reached, 19 are gaps (the tasks below), and 21 need a state the walk's projects do not
      produce (its `STATES` table names each).
- [x] **The layout-shift sweep covers every control** (precondition 2, acceptance row 1):
      `tests/test_gui_layout_browser.py`'s `/next` tests covered named controls only, so
      `test_no_control_on_the_rebuilt_page_moves_the_layout` presses every visible control in
      twelve starting states on a fresh page each, at 1440 and 700 px. Its skips are named in
      `SWEEP_SKIP`: the panel toggles, which ask for the move, and the run and checkout verbs,
      which have their own tests.
- [ ] **File › Export › Pattern plot and Structure image** (inventory rows 36 and 79; row 225's
      Pattern plot half is row 36;
      issue #1667 item 1): the File menu's Export lists both pictures, through the writers the
      Pattern and Structure graphs' context menus use (`gui/src/next/graphimage.ts`). Today
      Export lists only the server's kinds (`gui/src/lib/filemenu.ts` `EXPORT_KINDS`).

The walk's gaps, each a row of WP-2214's inventory that `/next` does not reach. The walk's
`GAPS` table quotes these, so a fix turns its row red until the table moves it to reached.

- [x] **Row 6, the project name's tooltip names the data file and its point count.** Today it
      holds the project path (`gui/src/panels/FileMenu.svelte`, the `fm-name` button's `title`).
- [x] **Row 13, every `?` box names ⌘K at its foot.** The foot has the manual link alone
      (`gui/src/next/HelpBox.svelte`, `.foot`). The palette lost its button on that promise.
- [ ] **Row 38, a chosen indexing candidate gets a legend entry, `#n`.** The Pattern graph's key
      lists curves and the comparison only (`gui/src/next/Pattern.svelte`, `layout`'s `key`).
- [ ] **Row 49, ‹ › pan the Pattern graph while it is zoomed.** The graph's controls carry View
      and Show all (`gui/src/next/Pattern.svelte`, `.gctl`).
- [ ] **Row 54, the Pattern graph's empty state offers Refine.** The `{#if empty}` branch of
      `gui/src/next/Pattern.svelte` has words and no button. The walk could not draw it on a
      project with a pattern, so the row is read from the source.
- [ ] **Row 56, hovering a candidate draws its lines on the Pattern graph.** The walk's hover
      changed no pixel of the plot (`gui/src/next/Candidates.svelte`, the `cands` rows).
- [ ] **Row 94, the value popover's `=` button.** It waits on a route serving `add_variable` and
      an expression tie, which the milestone lists as owed. Blocked, not this WP's to build.
- [ ] **Row 97, a Parameters group shows which plan stage frees it** (the stage badge in place of
      the box, in plan mode; `gui/src/next/Params.svelte`, the `.band` head).
- [ ] **Row 104, the plan menu's Save as new plan….** The menu holds Plan settings and Revert
      (`gui/src/next/Plan.svelte`, `menuItems`).
- [ ] **Row 110, the Fix row has its own + Add.** Only the Free row has one; the picker's Free |
      Fix switch reaches Fix (`gui/src/next/Plan.svelte`, the stage's Fix line).
- [x] **Rows 117 and 236, ⌘Z and ⇧⌘Z undo every edit in the window.** They undo the plan's and
      the peaks' edits only (`gui/src/next/Frame.svelte`, the `plan-undo` and `peaks-undo`
      commands).
- [ ] **Row 130, the U^ij rows open under the atom** when Anisotropic ADPs is ticked
      (`gui/src/next/Params.svelte`, the Atom menu's `aniso`).
- [ ] **Row 131, the Delete key on a selected atom row deletes the atom**
      (`gui/src/next/Params.svelte`, the atom rows).
- [x] **Row 178, the Series Patterns table shows each file's 2θ range and σ source.** Its columns
      are #, File, the axis and Points (`gui/src/next/Series.svelte`, `table.rows`). The
      2026-12-16 ruling removed the label box and reorder only.
- [x] **Row 242, the palette holds every command.** It lacks run indexing, history, text,
      instrument, space group, one cycle, open, save, and the view and context menus' entries
      (`gui/src/next/Frame.svelte`, `commands`; the walk's `PALETTE` list).
- [x] **Row 251, the layout kept with the project** (the model width and the console height).
      They are session state (`gui/src/next/Frame.svelte`, `modelWidth` and `bottomHeight`).
      `gui/CLAUDE.md` § Shell and layout keeps a splitter's size in `ProjectDoc.ui` on the verb
      (WP-1029); only the panels' collapsed state is session-local (WP-2123).
- [ ] **The manual rewritten** (precondition 3): `start/gui-quickstart.md`,
      `reference/gui-guide.md`, `reference/gui-power.md` for the new page, including History's
      Graph and Table views (WP-2211 ruling 5) and how a Refine ran (WP-2227);
      `make_screenshots.py` driving `/`; every GUI screenshot retaken; the new tab names in
      `tests/data/gui/panels.json`.
- [ ] **The maintainer looks at every screen** (precondition 4): one review page in
      `yue-here/rietx-review` (`docs/wp/TEMPLATE-screenshots.md`), whole windows at 1440 × 900,
      light and dark, each screen of the new page beside the prototype. No PNG lands in rietx.
- [ ] **The swap and the deletion**, after the four conditions hold and the maintainer approves:
      `/` serves the new page; the deletion list above goes; the tests above move; `--new` goes;
      `gui/CLAUDE.md` pruned; the dist rebuilt.
- [ ] Skill: none expected. The agent skill drives the Python API, and the GUI's pages are not in
      it. Check `docs/skill/rietx/` for `--new` or `/next` before closing.

## Acceptance

Milestone rows 2 and 13, and row 1 on the page served at `/`:

| # | Row | How it is measured |
|---|---|---|
| 1 | No click moves the layout unless it asks to | the layout-shift browser test clicks every control on a fresh page in each starting state |
| 2 | Every panel and route of the GUI before the milestone stays reachable | `tests/test_gui_manual.py`'s partitions, plus a browser pass that opens every tab |
| 13 | Every inventory row whose home is not "removed" can be reached on the new page | the inventory walk, recorded in the swap's PR |

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_gui_inventory_browser.py tests/test_gui_layout_browser.py
.venv/bin/python -m pytest -n auto --dist loadgroup tests/ -k browser
.venv/bin/python -m pytest tests/test_gui_manual.py tests/test_gui_dist.py tests/test_docs_consistency.py
npm --prefix gui test && npm --prefix gui run check
```

## References

- [WP-2214](2214-the-gui-rebuild-plan-and-inventory.md) § The inventory, § The swap, § Tests and
  the manual, piece by piece; the milestone record [gui-overhaul](../milestones/gui-overhaul.md)
  § Acceptance.
- [WP-2211](2211-the-history-table.md) ruling 5; [WP-2227](2227-the-gui-shows-how-a-refine-ran.md);
  [WP-2243](2243-the-series-workflow.md) Q13; [WP-2377](2377-no-screenshots-in-the-repository.md).
- Issue #1667 item 1.

## Handover log

- **2026-12-17** — G3, the frame and app-wide behaviour. Seven of the walk's gap rows are closed on
  the rebuilt page: 6, 13, 117, 178, 236, 242 and 251. ⌘Z now takes back the newest edit in the
  window, whichever panel made it: a pending parameter value, a slider, the fitted range or an
  excluded region, a plan edit or a peak edit. ⇧⌘Z makes it again. An edit that has been applied
  is a history node and leaves this undo; History's Restore takes it back, as before. The palette
  now holds the first GUI's commands that had no home, a command per tab, and the File menu's and
  the shown graph's menu rows. The model width and the console height are kept with the project,
  the project name's tooltip names its data file and point count, every `?` box names ⌘K at its
  foot, and the Series Patterns table shows each file's 2θ range and σ source. One question is
  left for the maintainer, below. PR #PRNUM carries this work.
  *Done*: `gui/src/next/undo.ts` (one time-ordered history; pending-edit panels watched through
  the recovery copy's `draft()`, the Plan tab and the peak list telling it of each step through
  `onedit`, the fitted range and regions recorded by their verb); Plan's and Indexing's own ⌘Z
  handlers removed, the window's keydown in `Frame.svelte` taking both keys outside a text field,
  the Text editor and a dialog; `lib/palette.ts:menuCommands` and the `menuRows`/`runMenuRow`
  exports on FileMenu, Pattern and Structure; `Params.svelte` exports for the space-group and
  instrument commands; `Candidates.svelte:index`; `readLayout` and the two splitters' saves in
  `Frame.svelte`; `lib/filemenu.ts:projectTip`; the `HelpBox` foot; two Series columns. Two
  standing rules went into `gui/CLAUDE.md` § Shell and layout.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12):
  the walk's gap list went from 19 rows to 12; eight browser files (the walk, layout, recovery,
  series, peaks, apply, switch, console) 109 passed in one run, three workers, about 12 min,
  before the review's fixes; after them the walk's keys, plan and frame sections and the layout
  file 72 passed in one run (three workers, about 12 min); vitest 1234 passed in 81 files on the
  tree merged with main (one earlier run timed out two tests at a load average of 35; alone they pass); svelte-check 0 errors; ruff clean; the reader
  output unchanged. Browser tests do not run in CI, so these are local counts. The fast Python
  suite did not run locally: the branch adds Python lines only in a browser file, which skips
  without playwright, so CI's fast matrix is its run.
  *Review*: `/code-review high --fix` found seven faults and fixed six. A letter key acted
  under ⌘, Ctrl or Alt, so ⌘R started a refinement instead of reloading. A plan preset pick did
  not reach ⌘Z. ⌘Z did nothing with focus on a checkbox or slider. A Parameters step that came
  back short (an edit on a path the rows no longer have) recorded itself again, so ⌘Z stuck.
  A project with no stored width opened at 785 px, not the workflow's width. The palette's
  Open recent rows were empty until the File menu had opened. Declined: a peak edit applied
  from the Text tab is still undone out of order, since the fix needs the text-apply response
  to say it touched the peaks. Only the stuck-step fix has its own test (`undo.test.ts`); the
  others rest on the walk and the existing Frame tests.
  *Gotchas*: with two phases the space-group command is one per phase ("Change space group of
  second…"), so the walk's `PALETTE` entry is the prefix "Change space group". The phase names
  arrive after the page draws, so the walk waits for the parameter table before reading the
  palette. The peak list's stack is the server's and outlives a reload, so with no step in the
  window's history ⌘Z in the indexing workflow still reaches it.
  *Settled by Claude* (from the prototype, `gui/STYLE.md` or the first GUI; listed for review):
  the tooltip is the path, then "file, N points" on a second line; the ? box foot reads "Show
  all commands ⌘K" in the muted colour, reusing the palette command's own label; the layout
  keys are the first GUI's `side_width` and `console_height`, saved when a drag ends and dropped
  by a double-click reset; the Series columns are "2θ" ("5.0–49.9°", the existing `rangeText`)
  and "σ" ("file" or "Poisson", the first GUI's words); palette labels follow VS Code's
  "File: Open…" prefix form, and a graph's commands are listed only while that graph is shown;
  there is no Save command, since `gui/STYLE.md` has no Save (settings persist on the verb);
  one Undo and one Redo command replace the four plan and peak ones; drag steps on one key
  within a second merge into one undo step, and a Revert across panels is one step.
  *Question for the maintainer* (not built): should ⌘Z also take back an edit already committed
  as a history node (a structure-menu edit, Apply, a Refine or stage run, a background change, a
  report action) by checking out its parent node, as the report's toast Undo does? Options: (a)
  stop at pending edits, as built; (b) check out the parent node, ⇧⌘Z checking the child out
  again; (c) as (b) but never across a run. The WP and `gui/STYLE.md` do not settle it, and (b)
  or (c) would make ⌘Z move the history head.
  *Not covered*: the Series list's edits (another runner's files); object-level context-menu
  entries (atom, history node, peak line, plan stage, Trends and Map menus) are not in the
  palette, since each needs a target the palette cannot name.
  Next: the remaining gap tasks (G1's and G2's), then the manual and the review page.

- **2026-12-17** — The rebuilt page can now be measured against the old one, row by row. A
  browser walk clicks through WP-2214's inventory on `/next` and finds 193 of its 233 live rows
  reachable. Nineteen are missing, and each is now a task above with the file that holds it.
  Twenty-one need a project state the walk cannot build, such as a Le Bail fit that stops
  alternating; the walk records them, unreached. A second test presses every visible control in
  twelve starting states and found no click that moves the layout. The walk found four missing
  keys (`r`, `/`, `f`, `x`), now built, and four tooltips whose shortcut line had collapsed into
  the first, now fixed. Next: build the gap tasks, then the manual, then the review page; the
  swap waits on all three and on the maintainer. PR #2309 carries this work.
  *Done*: the walk (`tests/test_gui_inventory_browser.py`, 15 sections plus a test that every
  row 1-254 is removed or walked exactly once); the sweep
  (`test_no_control_on_the_rebuilt_page_moves_the_layout`); the keys and their palette entries
  (`gui/src/next/Frame.svelte`, `Params.filtered`); the tooltip fix; the dist rebuilt.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12):
  the walk 16 passed (two workers, 5 min); the sweep 2 passed, 176 controls pressed at each
  width (12 min); vitest 1217 passed in 79 files; svelte-check 0 errors. Browser tests do not run
  in CI, so these are local counts. The fast suite did not run locally: the machine's
  suite lock was held by another runner's suite for over 35 minutes, so CI's fast matrix is its
  only run. The branch adds Python tests only in browser files, which skip without playwright.
  *Review*: `/code-review high --fix` found three faults in the new keys and fixed each: a
  letter key acted under an open menu or dialog; `f` or `x` acted with the model hidden; and
  either committed an empty history node when no filtered row would change.
  *Gotchas*: the sweep finds each control by a signature on every fresh page, because a panel
  fills in after its fetch and an index read on one page names another control on the next.
  A press that edits the model (a background family, a vary box) is checked out and refitted,
  or every later state starts from a different model. The walk refits its shared project where
  an earlier section left it without a result. Both tests skip without playwright, so the
  coverage test does not run in CI.
  *Settled by Claude*: `r`, `/`, `f` and `x` act in the Refinement workflow only and never from a
  text field, and `f` and `x` need a typed filter (`gui/CLAUDE.md` § Parameters: the filter box
  is the selection). The Keys dialog still lists ⌘⏎ for Refine, not `r`. Rows 159 (an empty
  History) and 214 (Back to the project from Start) are states the rebuilt page cannot reach by
  construction, recorded as such rather than as gaps.
- **2026-12-16** — created by a ghostshift runner. No open WP owned the swap: the milestone's
  Swap row read "WP —", and WP-2214 holds the plan but closed when R1 was filed.
