# WP-2378 — the swap: `/` serves the rebuilt GUI, today's shell goes, and the manual is rewritten for it

Milestone: gui-overhaul · Status: 🔄 2026-12-16 — claimed by a ghostshift runner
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
- [ ] **The inventory walk** (precondition 1, acceptance row 13): `tests/test_gui_inventory_browser.py`
      walks WP-2214's inventory on `/next` with real clicks and records each row reachable or not.
      Each row it cannot reach becomes a task below.
- [ ] **The layout-shift sweep covers every control** (precondition 2, acceptance row 1): confirm
      `tests/test_gui_layout_browser.py` clicks every control on `/next`, extend it where it does
      not, and run it.
- [ ] **File › Export › Structure image** (inventory row 79, issue #1667 item 1): the File menu's
      Export lists the structure's picture beside Pattern plot, through the same writer the
      Structure graph's context menu uses.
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

- **2026-12-16** — created by a ghostshift runner. No open WP owned the swap: the milestone's
  Swap row read "WP —", and WP-2214 holds the plan but closed when R1 was filed.
