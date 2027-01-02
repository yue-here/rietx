# WP-2378 — the swap: `/` serves the rebuilt GUI, today's shell goes, and the manual is rewritten for it

Milestone: gui-overhaul · Status: 🔄 2026-12-23 — every task but one has landed: the swap merged (PR #2369, 2026-12-19; `/` serves the rebuilt page, the old one is deleted, the manual's screenshots are retaken as WebP) after the round-3 review fixes (PRs #2370 and #2371, 2026-12-18); the TOPAS transparency line waits on Mike's run in TOPAS (asked on PR #2347)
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

### Inherited

- **A stage that frees nothing made the Text tab's document unreadable (2026-12-23). Built
  2026-12-25** (branch `silent-reads-1225`): `free` may have nothing after it. A second cause was
  found: the Plan tab names a stage `stage 6`, and a name with a space did not read back whether
  or not the stage freed anything, so such a name is now double-quoted. No document that parsed
  parses differently, so `rxt 1` stands. Settled by Claude, checked blind.
- **Where the browser tests run, proposed 2026-12-23 and not built.** No CI job installs a
  browser, so all 27 files skip there. The proposal and its cost are in the handover entry of
  2026-12-23. The maintainer's word starts it.
- **A library block can still lose an edit's warning (2027-01-01).** Scipy warns of a pick with no width
  or prominence. `indexing/peaks.py:_census`, `background/diagnostics.py:_median_steps_per_fwhm`
  and two places in `report/layer0.py` hide that with `warnings.catch_warnings()`, which changes
  the whole process. Where one of them overlaps an edit on another thread, the filters are left
  changed. The handover entry of 2027-01-01 has the rate. Python 3.14 can keep the filters to one thread
  (`-X context_aware_warnings`). Before that, the four calls would have to avoid the warning itself.
- **An agent's running fit lay over the last fit on the Peaks graph (2027-01-01). Built the same
  day** (branch `live-fit-under-0101`): it is drawn first, as on the Pattern graph.
- **The instrument menu is built (2026-12-30, PR #2746).** The instrument band's `⋯` gives surface
  roughness, a broad background peak and an extra peak. The handover entry of that day has where it
  differs from the drawing.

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
- [x] **File › Export › Pattern plot and Structure image** (inventory rows 36 and 79; row 225's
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
- [x] **Row 38, a chosen indexing candidate gets a legend entry, `#n`.** The Pattern graph's key
      lists curves and the comparison only (`gui/src/next/Pattern.svelte`, `layout`'s `key`).
- [x] **Row 49, ‹ › pan the Pattern graph while it is zoomed.** The graph's controls carry View
      and Show all (`gui/src/next/Pattern.svelte`, `.gctl`).
- [x] **Row 54, the Pattern graph's empty state offers Refine.** The `{#if empty}` branch of
      `gui/src/next/Pattern.svelte` has words and no button. The walk could not draw it on a
      project with a pattern, so the row is read from the source.
- [x] **Row 56, hovering a candidate draws its lines on the Pattern graph.** The walk's hover
      changed no pixel of the plot (`gui/src/next/Candidates.svelte`, the `cands` rows).
- [x] **Row 94, the value popover's `=` button.** It waits on a route serving `add_variable` and
      an expression tie, which the milestone lists as owed. Blocked, not this WP's to build.
      Asked for 2026-12-17 and built: the item on the `=` button below.
- [x] **Row 97, a Parameters group shows which plan stage frees it** (the stage badge in place of
      the box, in plan mode; `gui/src/next/Params.svelte`, the `.band` head).
- [x] **Row 104, the plan menu's Save as new plan….** The menu holds Plan settings and Revert
      (`gui/src/next/Plan.svelte`, `menuItems`). Waits on the maintainer: rietx keeps one plan
      per project and has no store for named plans (WP-2127 § Non-goals, WP-2231 settled call
      3), so the item needs a new stored file first. The G2 entry below sets out the choice.
      Ruled 2026-12-17 and built: the item on named plans below.
- [x] **Row 110, the Fix row has its own + Add.** Only the Free row has one; the picker's Free |
      Fix switch reaches Fix (`gui/src/next/Plan.svelte`, the stage's Fix line).
- [x] **Rows 117 and 236, ⌘Z and ⇧⌘Z undo every edit in the window.** They undo the plan's and
      the peaks' edits only (`gui/src/next/Frame.svelte`, the `plan-undo` and `peaks-undo`
      commands).
- [x] **Row 130, the U^ij rows open under the atom** when Anisotropic ADPs is ticked
      (`gui/src/next/Params.svelte`, the Atom menu's `aniso`).
- [x] **Row 131, the Delete key on a selected atom row deletes the atom**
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
- [x] **File › Show in Finder** (the maintainer's note of 2026-12-17, review page screen 16: "We
      should have show in Finder. Or show location, I guess, for Windows or Linux."). A File
      menu row named for the platform and `POST /api/project/reveal`, which runs the platform's
      own command on the open project's folder and takes no path from the request. It was absent
      because WP-2133 (its decision 13) held that a page cannot reveal a folder; the server can.
- [x] **File › Export for other programs** (the maintainer's note of 2026-12-17, screen 16: "In
      export, we should also have other code. For example, Topaz GSAS for prof."). Rows for
      TOPAS, FullProf, GSAS-II and GSAS, through the package's own writers, each row's tooltip
      saying what its file leaves out.
- [x] **The manual rewritten** (precondition 3): `start/gui-quickstart.md`,
      `reference/gui-guide.md`, `reference/gui-power.md` for the new page, including History's
      Graph and Table views (WP-2211 ruling 5) and how a Refine ran (WP-2227);
      `make_screenshots.py` driving `/`; every GUI screenshot retaken; the new tab names in
      `tests/data/gui/panels.json`.
      *State on 2026-12-17 (manual runner, round 2):* the chapters describe the built page,
      checked by a browser walk; `make_screenshots.py` drives the new page at `PAGE = "next"`;
      `panels.json` holds the new tab names. Left: the swap's PR sets `PAGE = ""`, and the
      screenshots wait on the maintainer's question below. Five of the fifteen committed shots
      no longer match the page.
      *Done 2026-12-18 (the swap):* `PAGE = ""`, and all fifteen shots retaken at `/`, light
      and dark, as lossless WebP (the screenshot item below).
- [x] **The maintainer looks at every screen** (precondition 4): one review page in
      `yue-here/rietx-review` (`docs/wp/TEMPLATE-screenshots.md`), whole windows at 1440 × 900,
      light and dark, each screen of the new page beside the prototype. No PNG lands in rietx.
      *State 2026-12-18:* the third page shows the page served at `/` on the swap's branch:
      https://github.com/yue-here/rietx-review/blob/adfa4d9249cff8e96eff3f58cb7f1cffb0bf995b/2378/round-3/README.md.
      The fourth showed the screens changed since. *Done 2026-12-18:* Yue answered the
      round-4 page's questions with "go on all": the screens clear the swap once the round-4
      fixes below are in.
- [x] **Question 2 of the review page, the stage badges** (Yue, 2026-12-17: "Question 2. A").
      Under Staged plan the stage number replaces the groups' boxes only, as built in PR #2318:
      the group heads and the atom table's Position, Occ and Biso heads. Every row and atom cell
      keeps its box. Inventory row 97 stands as built.
- [x] **Question 3, an anisotropic atom's U^ij as a matrix** (Yue, 2026-12-17: "the correct
      representation should be arranged in the 3x3 matrix, but with identical elements grayed out
      with just the name of the equivalent element instead of the value"). The upper triangle
      sits under the atom in the x, y and z columns. A free element shows its value and box; a
      tied one is greyed and reads `= U₁₁`, `= ½U₁₁` or `0`, read off the site's live
      `wyckoff.adp_basis` (`lib/paramtree.ts:atomAdp`). This replaces the G2 rows and their fold
      line.
- [x] **Where an atom is made anisotropic** (Yue, 2026-12-17: "I don't see where the anisotropic
      parameter tick box is. This is relatively rare, I think, in powder diffraction, so it
      shouldn't be too salient"). It stays a tick in the atom menu, now reached from the row's ⋯
      (next item); the ⋯'s tooltip names it.
- [x] **The atom menu's affordance** (Yue, 2026-12-17, screen 24: "Is there any contextual clue
      that this exists? What about Mac users, for example?"). An atom row shows a ⋯ in its name's
      gutter while hovered or selected, and it opens the same menu. On a Mac, Control-click opens
      it on any cell, and no longer adds a value to the selection.
- [x] **The space-group dialog searches** (Yue, 2026-12-17, screen 29: "We should also have a
      selector of some sort that can look through for a space group number or symbol. This should
      probably also note the crystal system next to it"). `GET /api/spacegroups` serves gemmi's
      table, every setting. Typing a number or a symbol fragment narrows the list, and each row
      gives the number, the symbol, any origin or axes choice, and the crystal system.
- [x] **The ‹ › pan buttons sit in line with the x tick labels, at the plot's left and right
      edges.** Yue, 2026-12-17: "I think the arrows should be in line with the tick labels and
      sit at the left and right edge of the plot. … I think that it shouldn't sit outside the
      plot. We don't want to shrink any plots to make room for this element." A tick label under
      a shown button gives way (`gui/src/next/Pattern.svelte`, `pattern.ts:panCovered`).
      Amends G1's placement, about 60 px in from the corner. The rule is in `gui/STYLE.md`
      § Plots.
- [x] **The Background graph's title says what the graph shows.** Yue, 2026-12-17: "The title
      says background at the current v ... This isn't very informative." Now `Background and its
      esd band`, whole at 1440 px (`gui/src/next/Background.svelte`, `TITLE`).
- [x] **The Interactive tab's sliders open on ranges that visibly change the peaks.** Yue,
      2026-12-17: "some of the ranges we've chosen don't really change the peak shape by very
      much." Under a laboratory source each family opens on help.py's typical range
      (`gui/src/lib/interactive.ts:TYPICAL`, `CELL_SHIFT`), held to help.py by
      `tests/test_gui_slider_ranges.py`.
- [x] **Peak picking's tickboxes match the rest of the interface.** Yue, 2026-12-17: "For peak
      picking, it seems that some of the ticks are different from the ticks used in other parts
      of the interface. Is there a reason for this?" No rule made them differ. Every tickbox on
      the rebuilt page now takes the Parameters panel's drawing (`gui/src/next/next.css`).
- [x] **Named plans live in rietx's settings folder** (row 104). The maintainer, 2026-12-17:
      "named plans: settings". One file, `plans.json` in the state directory
      (`src/rietx/gui/named_plans.py`), holds each plan as `PlanSpec` serialises it, under
      its own `format_version` "1"; another major version is refused and left on disk, as
      WP-2376's `series.json` is. Routes `GET`/`POST /api/plans/saved`,
      `POST /api/plans/saved/delete`, and `PUT /api/plan {saved}` to load one. The Plan menu
      lists saved plans above the presets, with Save as new plan… (a taken name is refused)
      and Delete this plan. This lifts WP-2127 § Non-goals' named-plan line and WP-2231
      settled call 3.
- [x] **⌘Z reaches past applied edits, never across a run** (rows 117 and 236).
      *Replaced by ruling (b), 2026-12-17: see the item "⌘Z steps back across a run and a
      merge too".* The maintainer chose option (c) of the G3 question, 2026-12-17: "c sounds good (this seems
      to be the expected behaviour in normal software right?)". After the pending edits,
      ⌘Z checks out the parent of an applied edit, ⇧⌘Z the child again, and at a run the
      status bar says "Use History to undo past a refinement run." Built on the one list in
      `gui/src/next/undo.ts` (`HEAD`, `editChain`, `stepBack`); recorded in `gui/STYLE.md`
      interaction rule 10.
- [x] **A background through points the user places, filed for a decision.** Yue, 2026-12-17,
      on the Background graph: "We should also offer a manual point-based backgrounding
      option." rietx has no such background, and a new kind is a stored-format change, so the
      choice is the maintainer's. [WP-2382](2382-a-background-drawn-through-points-the-user-places.md)
      carries the practice survey, a measurement and the decision brief. Building it is that
      WP's, after the ruling, and it does not block the swap.
- [x] **The start screen's lockup and version** (inventory row 213, amended). Yue, 2026-12-17:
      "Why did we drop the word mark … I think it's okay to have the lockup and the version
      number on the start screen." The 2026-11-10 ruling ("drop the wordmark and other random
      infoslop") was given on the header; WP-2214 row 213 extended it to the start screen under
      the 2026-11-11 audit ruling ("work it out as you go"). Row 213 is marked amended there. The
      site's mark and the `rietx` wordmark head the left column, the version under them, as the
      prototype draws them (`gui/src/next/Lockup.svelte`, its mark held to
      `docs/landing/src/favicon.svg` by `tests/test_manual.py`). The version stays in Settings.
- [x] **Settings' Density and Numbers.** Yue, 2026-12-17: "Can you look into the density and
      the number format?" No ruling dropped them. The maintainer ruled the dialog holds theme,
      density and number format (2026-11-07), and density's three stops (2026-11-06). WP-2215
      built the theme alone and deferred the other two "with the first piece that draws what
      they change" (its settled call). No later piece took them up. Both are built as the
      prototype defines them, each defaulting to today's look. Density stamps `data-density`
      on the root, and `gui/src/next/next.css` moves the type steps, `--row-h`, the bars and
      the tab strips. Numbers is read by `gui/src/lib/numslot.ts`, the Parameters panel's
      formatter. Both are `ui` keys in `state_dir/settings.json` through `/api/settings`
      (`gui/src/lib/prefs.svelte.ts`), beside the theme. They need no `viz/theme.py` function,
      because no Python page reads them.
- [x] **A placeholder in the words' face.** Yue, 2026-12-17: "the placeholder text in the text
      fields is in monospace font. Why is that?" A number box sets its value in IBM Plex Mono,
      as numbers are (`gui/STYLE.md` § Type). A placeholder takes its box's face unless told
      otherwise, so `default` or `none` in a number box came out mono. A placeholder is always
      a word (§ Numbers and words on screen), so one rule in `gui/src/next/next.css` sets every
      placeholder in the words' face, `--sans-family`.
- [x] **The value popover's `=` button and the user variables' Add line** (row 94). The
      maintainer, 2026-12-17, on the review page's value popover: "What happened to the
      equals button?" It makes a value follow a formula, as a spreadsheet cell does. Numbers
      alone set the value; a straight sum is a linear tie (`= 1 - La.occ`); any other formula
      reads user variables only (the 2026-11-07 ruling). A user tie opens as its formula, with
      Untie beside the `=`. User variables get their own section (the 2026-11-08 ruling): an
      Add user variable line under the last band, shown before the first variable too, and
      Delete variable in a variable's popover. All of it is pending until Apply. Server:
      `PATCH /api/params` arms `variables` and `ties`, `POST /api/params/formula` (a check on
      a copy), `src/rietx/gui/formula.py` reading the text.
- [x] **The rest of the formula editor and the variables section** (row 94's prototype, round
      10 and 10b; about a day of one runner's work, most of it in `gui/src/next/Params.svelte`).
      Built: the name list while typing (arrows, Tab or Enter inserts, Esc puts it away);
      clicking a value to insert its name, the pane scrolling under an open formula; dashed
      outlines on the values a formula names; `Create <name>` on an unknown name and
      `Make La.biso a user variable` on a refused one (the check route's two refusals carry a
      code and the path the fix makes); Make equal for several picked values (`tie_equal`,
      the `equal` arm of `PATCH /api/params`); the popover's "Followed by …" line; "used by
      N" on a variable's row; a variable's limits, as `remove_variable` plus `add_variable`
      in one Apply (`session._redeclare_variable`), the ties that read it released and
      declared again. A test holds the whole working state equal but for the bounds.
- [x] **Settings' Numbers reaches every display of a refined value** (siblings). Yue,
      2026-12-17: "Can you look into the density and the number format?" The first build
      reached Parameters alone. The Interactive tab's sliders (`lib/interactive.ts:fixFormat`),
      History's comparison (`lib/history.ts:formatSide`, `formatPercent`) and a series' values
      (`next/seriesresults.ts`) now ask `gui/src/lib/numslot.ts`. Under Plain no slider, history
      cell or series value takes an exponent. `lib/numslot.test.ts:OWN_FORMAT` lists every other
      file that writes a number itself, with its reason, and a new one fails.
- [x] **Density reaches the graph title bar and the action bar** (siblings). Yue, 2026-12-17:
      "Can you look into the density and the number format?" Both bars had literal heights. They
      now take `--bar-h` and `--actions-h` (`gui/src/next/next.css`), at 40 and 44 px by default
      and the prototype's step of 4 px a stop. The action bar's buttons keep their height, so at
      Compact it stands at its buttons, 43 px.
- [x] **The model panel's floor, measured per density** (siblings). At the old 360 px floor
      the action bar's Refine button sat 62 px past the panel's edge at every density, and at
      Reading the tab strip's `?` box sat 2 px past it too. The floor is now the widest thing the
      panel keeps whole, the action bar's right-hand group: 435 px by default, 458 at Reading,
      411 at Compact (`gui/src/lib/resize.ts:MODEL_MIN_BY_DENSITY`). The window stacks below
      817 px at the default density, where it stacked below 742.
- [x] **Row 55, a hovered peak lit on the plot and in its row** (siblings). WP-2214 kept the
      row ("the maintainer, 2026-11-07 (hkl highlighting comes over)"). Nothing wired it at
      `/next`, and the walk's check passed on three corner pixels one grey level apart. Hovering
      a row in the Pick step's list now rings its line's lens on the Pattern graph, as the
      chosen line's ring is drawn, or draws the line a click frames it with where it has no
      lens. Hovering a lens lights its row (`gui/src/next/Pattern.svelte`, `litPeak`;
      `Indexing.svelte`, `hovered`). Both are DOM marks, so a hover repaints no pane. The walk
      now asserts the ring and the lit row themselves.
- [x] **⌘Z steps back across a run and a merge too** (rows 117 and 236; ruling (b), which
      replaced (c)). Yue, 2026-12-17: "undo: let's do b, then." He chose it on learning that
      most desktop software lets undo walk back through every operation, slow ones
      included, and that a step back deletes nothing. After the pending edits, ⌘Z checks
      out the node before each move of the head: an Apply, a run or a merge is one step
      (`gui/src/next/undo.ts:forward`). ⇧⌘Z moves forward along the same path. Past the
      recorded steps, ⌘Z walks the tree one node at a time (`stepBack`). At a merge it
      takes the first parent, the node the merge was made on, as git's `HEAD^` does. A move
      made in History is still not undone: History marks it a jump (`WindowUndo.moved`),
      and ⌘Z steps back from where it landed. The stop and its status-bar sentence are
      gone. Recorded in `gui/STYLE.md` interaction rule 10.
- [x] **The Plan menu heads its two groups "Plans" and "rietx presets".** The plans
      runner's question (1) of 2026-12-17; settled by the ghostshift lead under the
      design-source rule, since the prototype answers it. `gui/src/next/Menu.svelte` gains a
      heading line (`MenuHeading`): it names the rows under it as one `role="group"` for a
      screen reader, and it is no row, so focus, Tab and a click pass it by. "Plans" shows
      only while a saved plan exists. The heading replaces the rule between the groups, as
      in the prototype.
- [x] **The series browser test waits for the page's own save.** Found by a runner on
      2026-12-17: `tests/test_gui_series_browser.py` failed on main after #2317, and its six
      later tests failed with it, since they read the first test's run. The page shows a
      group's tick, a sort and a pasted column at once, and sends the edit to the server
      after. Since #2317 that request also saves the series into the project, so its answer
      lands about 13 ms after the screen changes. The test read the server between the two.
      The product was right, since Run series waits for every edit to land. The test now
      waits for the request at all three edits that change the screen first
      (`_put_lands`).
- [x] **One export dialog for another program's input** (the maintainer's ruling,
      2026-12-17: "For the exports, my idea is that we should have a single export to
      different format modal. The user can select the code that they want to export to, and
      then they will get context on which things cannot be exported. They should then still be
      allowed to export the file, just without those settings (closest equivalent offered).").
      File › Export's four program rows become one, For another program…, which opens a
      dialog: pick TOPAS, FullProf, GSAS-II or GSAS, read what that file cannot hold and what
      it holds instead, and Export writes it anyway. The writers gained `strict=False`
      (`src/rietx/io/projects/export_loss.py`), which writes the closest statement and names
      each setting as `EXPORT_SETTING_CHANGED` or `EXPORT_NOT_READ_BACK`. PR #2347.
- [x] **The chapters checked against the built page** (round 2, after the day's merges). A
      playwright walk of `/next` on the fluorapatite example opened every graph, model and
      bottom tab, the menus, the dialogs, the value popover and both workflows' steps, and
      harvested every visible word and tooltip. Every control name the five chapters quote
      exists on the page or in its source (a state the walk did not reach, such as a series
      run). Updated for the day's merges: the `?` box's foot, the Background graph's title,
      the plan menu's two headings, Settings' Theme and Numbers, the filter's `Free all` and
      `Fix all`, the `Formula` line, the instrument band's position terms and the Series
      steps' buttons. The guide gains § Common jobs, and ⌘Z moves there from § Plan.
- [x] **The export dialog lists, it does not narrate** (the maintainer's answer on the
      review page, question 9, 2026-12-17: "The export dialogue's words are much too wordy.
      I was envisaging something like "Not exported:" then a clearly structured list of
      things that are not exported or partially exported. My feeling is that users will not
      read a large amount of prose like this. we could include manual links or something
      like that if we wanted to give more information."). Under `Not exported:` the dialog
      lists one short line per setting, grouped under Instrument and each phase, marked
      `not exported` or `partly:` with the closest equivalent. A link opens the program's
      part of the manual's new § What an export keeps. The writers' sentences stay in the
      Python diagnostics and the Console. PR #2347.
- [x] **No edit is lost while an Apply is on its way.** Every panel keeps what was edited after its
      request went (`gui/src/lib/pending.ts`): Parameters, Interactive, Plan, Text, the Instrument
      dialog and the indexing search form. `tests/test_gui_edit_in_flight_browser.py`.
- [x] **No click moves the head while a run is being asked for.** A run's request counts as `busy`,
      and History's, the Report's and the agent panel's buttons wait for an Apply too.
- [ ] **TOPAS transparency line confirmed in TOPAS (Mike).** The maintainer, 2026-12-18:
      "1. accept, and tag mike for a topas run before confirming. don't wait to build it,
      though." The line `th2_offset = -Rad*(t)*Sin(2*Th);` ships by default. Mike was asked
      on PR #2347 to run it in TOPAS
      (https://github.com/yue-here/rietx/pull/2347#issuecomment-7825289812). If TOPAS
      disagrees, the refusal returns.
- [x] **TODO for the file runner (#2347):** `reference/gui-menus.md`'s File menu table row
      `Export` and the paragraph under it describe one export at a time. Once the single
      "Export for another program…" window lands, that runner rewrites both; the manual
      runner left them alone.
- [x] **Question for the maintainer: may the swap retake the manual's screenshots?** WP-2377
      § Non-goals keeps the manual's figures ("They ship to readers and stay"), and this
      WP's § The manual reads that as leave to retake them. `gui/CLAUDE.md` states the
      ruling as "No screenshot goes in this repository", and the 2026-12-16 ruling says "We
      shouldn't add any more screenshots to the repository." A retake replaces files, but
      git keeps the old ones. Measured 2026-12-17: `docs/docs/screenshots` holds 30 PNGs,
      2.7 MB; git history holds 282 versions of them, 30.8 MB, of a 473 MB pack. One full
      retake adds about 2.7 MB. Stale against the page today, by a pixel comparison of a
      fresh light set in scratch: `empty-state` (no rietx mark or version), `background-graph`
      (the old title), `parameters` and `first-fit` (stage badges and the atom table),
      `interactive` (slider ranges). Options: (a) retake at the swap and commit, about 2.7 MB
      a retake; (b) keep the files and never retake, so the pictures drift from the page;
      (c) drop the GUI screenshots from the manual and describe in words; (d) serve them
      from outside the repository, which breaks the offline manual build. The manual
      runner committed no PNG.
      *Ruled 2026-12-18* (Yue, verbatim): "commit in-repo at the swap and releases. can we use
      better image compression that still maintains quality?" Option (a), at the swap and at
      each release. *Measured* by the ghostshift lead on the 30 committed shots: the 256-colour
      palette PNGs total 2.84 MB; the same pixels saved as lossless WebP (Pillow,
      `lossless=True, method=6, quality=100`) total 1.71 MB, 40 % smaller and pixel-identical.
      *Settled by Claude under that instruction*: the manual's GUI screenshots are lossless
      WebP of the same palette-quantised image (`make_screenshots.py`'s `_shrink` keeps the
      quantisation and writes `.webp`; `SUFFIX`). No lossy format, since small text is what
      the shots show. No published page links a shot by an absolute URL (README, landing
      page, `pyproject.toml`'s readme and `src/` searched), so every replaced PNG is deleted.
- [x] **The Interactive tab names a phase as Parameters does** (second review page, screen 09b,
      2026-12-17: "here the phase is headed "Phase 1" where Parameters says fluorapatite. This
      picture was taken after a History checkout."). The Interactive and Plan tabs read phase
      names off the last fit's reflection ticks. A checkout leaves no fit, so the names fell
      back to "Phase 1". Both now read the structure Parameters holds
      (`next/Frame.svelte:phaseNames`), and `lib/paramtree.ts:phaseTitle` is the one fallback
      for a phase with no name. `tests/test_gui_phase_name_browser.py` checks a node out with
      a real right-click and reads the heading.
- [x] **The atom table overflows with the U^ij matrix open** (second review page, question 2,
      2026-12-17: "with the matrix open, the Biso column runs past the window's right edge.
      The table scrolls sideways."). Yue, 2026-12-18, on the three options: "uij is going to
      be quite rare, factor that in and make your decision." Settled by Claude under Yue's
      2026-12-18 instruction: the model panel opens at the width this project's atom table
      needs as it first draws, never narrower than 785 px. A U^ij matrix counts only where an
      atom has one. The graphs keep their floor, and a dragged width wins. Built; the
      "panel width" handover entry below has the widths.
- [x] **The Background graph's title gives the band's width** (second review page, question 3,
      Yue, 2026-12-17: "Can we just say background (+-n esd)? Obviously clean up the symbols.").
      The title reads `Background (±3 esd)`. The number is the band's half-width as drawn, so
      `Band drawn` at ×5 reads ±15 and at ×20 ±60. With no band it reads `Background` alone.
      The manual's § The background says so.
- [x] **Each slider opens around its value, with comparable change at each end** (question 4,
      Yue, 2026-12-17: "What I kind of want is for the user to be able to get a visual change
      of approximately equal magnitude on each side. Are you saying that in some cases on one
      side we just hit the wall? If so, that's fine. But otherwise, we should leave sufficient
      slack on each side of the slider for the user to play with."). `lib/interactive.ts:
      measuredRange` sets each end where a full drag reaches its family's `TARGET`, unless a
      hard limit stops it first. help.py's typical ranges stay the fallback where no fit drew
      curves. The measurement is in the "sliders round 2" entry below.
- [x] **Lorentzian sliders stay linear** (question 5, Yue, 2026-12-17: "Go with your lean on
      this one."). Every measured range opens on a linear track.
- [x] **Narrower sliders with their ends as fields** (question 5, Yue, 2026-12-17: "But I think
      what we should do is reduce the size of the sliders a little bit and add the values of
      the left and right extremes as editable fields on the left and right of the slider.").
      Each end is a field beside the track. A lowest value at or above the highest is refused
      in place, in red, and Esc puts it back. The scale pop-up keeps the unit, Scale and
      Default. `gui/STYLE.md` § Interaction amends the 2026-11-07 rule that put the range in
      the pop-up.
- [x] **Keep the three densities** (question 6, Yue, 2026-12-17: "Keep the 3 densities.").
      Recorded only.
- [x] **The Plan menu's headings: style fixed, words ruled** (question 10, Yue, 2026-12-17:
      "I don't like the small text for the plans and rietx preset headings. Did this pass
      against our style guide? What is the standard style practice here? I also don't like
      the wording. Does plans indicate all plans or just user plans?"). The style failed
      `gui/STYLE.md` § Type and is fixed. The "sliders round 2" entry below has the survey
      and three wordings. *Ruled 2026-12-18* (plan menu): Yue took (a), `Saved plans` and
      `Built-in plans`, the lead's lean, quoted with the next item. The style #2363 set stays.
- [x] **The atom row's ⋯ sits clear of the wall and the name** (params round 2). The
      maintainer approved the ⋯ in the name gutter on 2026-12-17, then asked: "Can you just
      confirm that we don't run into any cases where the button ends up too close to the
      wall or the text? What is the best practice for this type of thing? I feel like this
      exists outside of diffraction software." Measured with real clicks; the ⋯ moved
      inside the splitter's reach and shrank to fit a compact row. The handover entry
      carries the table, the practice and one question.
- [x] **x, y and z head their columns, and the U^ij matrix reads as one tensor with one
      box** (params round 2). The maintainer, 2026-12-17: "our atom positions don't state
      where x, y, z is. I know that it's contextually available, but I think we should
      explicitly show them on the columns. For the ADPs, we should also then show the name
      of each ADP. Can you think about the best way to convey the fact that the UIJ values
      are part of the same tensor? We'd also want the ability to refine the whole ADP with
      a single click. I think that's what people would usually do rather than refining
      individual tensor values."
- [x] **The formula hint says a linear formula may name parameters** (params round 2). The
      maintainer, 2026-12-17: "Can we not do things like this BISO equals 2 times the other
      BISO?" It can: the server ties any formula linear in its names. The hint, the
      refusal, Make equal's tooltip and the manual now say so, with examples.
- [x] **The name list's popover is wider** (params round 2). The maintainer, 2026-12-17:
      "You can widen the popover." No line's name or words are cut with two phases' full
      paths, and the window clamps it.
- [x] **The Plan menu's headings read `Saved plans` and `Built-in plans`** (plan menu). Yue,
      2026-12-18, answering the wordings above: "a. we should order the plans by usefulness.
      general-purpose first, then lab only, then series, then magnetic. can we auto-hide
      plans that aren't applicable to the loaded data/instrument?" Option (a) is the two
      headings. `Saved plans` shows only once a plan is saved, as `Plans` did.
- [x] **The built-in plans are ordered by usefulness** (plan menu; Yue, 2026-12-18, quoted
      above). General-purpose first, then lab only, then series, then magnetic. Within a
      group a preset keeps the place it had, `capabilities()`'s order by name. The groups
      are data in `rietx/gui/plan_menu.py`, held equal to `PLAN_PRESETS` by
      `tests/test_gui_plan_menu.py`, so `capabilities()` is unchanged.
- [x] **A built-in plan the open project cannot use is greyed, says why, and is refused**
      (plan menu; Yue, 2026-12-18, quoted above: "can we auto-hide plans that aren't
      applicable to the loaded data/instrument?"). Greyed rather than hidden: Yue confirmed
      on 2026-12-18, "dim unavailable items". Hiding stays one switch,
      `next/plan.ts:UNAVAILABLE_PLANS`, set to `dim`. `GET /api/plans` carries each reason. The rule per
      group is in the "plan menu" entry below.
- [x] **A user variable's limits keep the remove-plus-add route** (Yue, 2026-12-18, on the
      formula editor entry's question 1: "keep it."). A limits change stays `remove_variable` plus
      `add_variable` in one Apply (PR #2360), and no new verb is added. Recorded only.
- [x] **The atom row's ⋯ stays 20 px wide** (Yue, 2026-12-18, on the params round 2
      entry's question 1: "ok"). Option D: Apple's macOS minimum. Recorded only.
- [x] **A lab plan greys only when the source is certainly no X-ray tube** (plan menu;
      Yue, 2026-12-18, on the "plan menu" entry's questions 2 and 3: "only when certain").
      A neutron source greys the three lab plans. Any X-ray source keeps them, whatever its
      wavelength, since the schema states no synchrotron. `lab_bragg_brentano` still greys
      on a stated capillary or transmission geometry.
- [x] **The Structure graph's polyhedra are a group of their own** (round 3, item 8; Yue,
      2026-12-18: "I don't like that polyhedra is in line with the atom options. It
      currently looks like it's a type of atom or something."). A rule sets the polyhedra
      apart from the species, and their on switch is a box beside the word.
- [x] **The U^ij unit stands centred beside the matrix; the elements already refine one at a
      time** (round 3, item 25; Yue, 2026-12-18: "The UIJ matrix looks good now. The
      angstrom squared symbol should sit in the middle of the matrix rather than at the top,
      vertical alignment wise. In terms of refinement, can these terms be refined
      separately, or are they always refined together? If so, do we have enough refinement
      toggles?"). The unit is one cell spanning the three rows. The answer is in the
      "round-3 review fixes (model)" entry below. No toggle is added.
- [x] **The space-group list heads its columns and stands in no box of its own** (round 3,
      item 29; Yue, 2026-12-18: "For the space group selection panel, can we show some
      headings on the columns? Give me one second. There's also something off about the
      aesthetics. Can you have a think about it?"). What changed, and what was rejected, is
      in the entry below. Yue reviews it on the next page.
- [x] **A formula's hint shows a sum, and a bare atom label is refused by name** (round 3,
      item 48; Yue, 2026-12-18: "Is there no way of defining formulas such as CA1 plus CA2
      and then parsing it internally?"). The answer is in the entry below.
- [x] **The links row links the User variables band** (round 3, item 50; Yue, 2026-12-18:
      "If we have a user variables heading, should there also be a user variables hyperlink
      at the top?"). It does now, before any variable exists as well as after.
- [x] **The formula name list takes the width its whole list needs, up to 50em** (round 3,
      item 54; Yue, 2026-12-18: "The panel is currently too wide in the example. Can we
      auto-scale the width up to a maximum? Otherwise, the value is very far from the name
      of the parameter and description"). One question is left in the entry below.
- [x] **New project asks for the pattern once, in one box, and its fields match the others**
      (round-3 review fixes (shell), screen 2). Yue, 2026-12-18: "Choose a pattern file button
      is a button within a box. Do we need both? Also, choose a pattern file is written twice,
      once in the pattern section and once at the bottom. Finally, just to confirm, are the
      text fields for project consistent with our other text field formats?" The dashed box
      is now the control, and the footer keeps quiet while the box asks. The fields did not
      match, and now do.
- [x] **The Background band's choices name the half-width they draw** (round-3 review fixes
      (shell), screen 7). Yue, 2026-12-18: "The total reads ± 3 ESD, but band drawn is
      indicated at X1. What does that mean? Can the user adjust the ESD?" `Band` reads
      `±3`, `±15` and `±60` `esd`, the numbers the title carries.
      *Amended 2026-12-18, round 4:* the title is gone and the ± is written once,
      `Band ± 3 15 60 esd` (the item below).
- [x] **A rule parts the Plan menu's groups, and History's node clears the picked row's bar**
      (round-3 review fixes (shell), screen 30). Yue, 2026-12-18: "It's almost impossible to
      see the difference between the heading and the actual plans. Can we use structural
      elements instead to separate them out? In the history graph view, I don't like how the
      orange line highlight touches the graph node. There should definitely be some space
      between them."
- [x] **The export dialog's list reads `Cannot be exported:` and leads with what is lost**
      (round-3 review fixes (shell), screen 47). Yue, 2026-12-18: "I don't like how the
      program selection bar extends far beyond the text. There's too much empty gray on the
      right. Instead of not exported, should we say cannot be exported? The text blocks below
      is still quite difficult to parse. Can you have a think about how to make it more
      aesthetically pleasing? It looks like a lot of similar text, and there's not enough to
      distinguish where the eye should be drawn."
- [x] **Every dialog's text field takes the one `textfield` drawing** (round-3 note 2;
      Yue, 2026-12-18: "just to confirm, are the text fields for project consistent with our
      other text field formats?"). Plan settings, the instrument dialog, the space-group
      search, the folder browser and the small forms (Rename…, Change species…, Add atom…,
      Save as new plan) now take it, beside New project, export and Save a copy. Settled by
      Claude under that question and Rule 5's convention test: one drawing serves one job.
      Built in PR #2369.
- [x] **Round-4 review fixes.** Yue's round-4 notes, 2026-12-18, verbatim (page:
      https://github.com/yue-here/rietx-review/blob/9e56e067098b717255bb619ae917fbed8e8cd46e/2378/round-4/README.md):
      "background: drop the title completely, since it's aleady in the tab. Can we drop the
      +- in the band size too? looks cluttered. Either use it once or not at all. for choose
      a folder, does every existing folder get a edge-connected rounded rectangle? this
      feels inconsistent with our aesthetics. structure viewer: are the atoms toggle-able?
      aside from balls or ellipsoids, we should also be able to switch them on/off."
      Built in PR #2369:
      1. *Background.* The graph has no title. Its title line keeps a state alone:
         `Preview` (was "Background preview"), a refusal or the wait. The band reads
         `Band ± 3 15 60 esd`: the ± once, before the choices, so the numbers still read as
         half-widths. Each choice's accessible name is `±N esd`, and the group's tooltip
         still states the level and the multiplier apart. The cut title at 1440 × 900 went
         with the title. `gui/STYLE.md`'s graph-title rule is amended for this graph.
      2. *Choose a folder.* Each folder was an outlined ghost button, stacked edge to edge.
         It is now a row as the start screen's Recent list draws one (`next/Start.svelte`,
         the Row pick register): no rule, no ground at rest, the hover ground under the
         pointer. A project row in Open takes the same drawing.
      3. *Structure viewer.* There was no switch for all the atoms, only one per species.
         An `Atoms` box now heads the species in the colour key, as `Polyhedra` heads its
         group (#2370). It is on by default and kept with the other viewer choices, in the
         graph's own state. Cleared, it takes the balls or ellipsoids away and leaves the
         bonds, the polyhedra and any filled ring drawn.
- [x] **The formula name list writes an instrument value by its short name** (Yue,
      2026-12-18, "go on all", answering the "round-3 review fixes (model)" entry's
      question 1). `geometry.sample_displacement` stands for
      `instrument.geometry.sample_displacement`, wherever the formula reader takes the short
      name back to the path; a user variable or the only phase's path of that name keeps
      the prefix. Fluorapatite's popover measures 42.4em at 1440 × 900, down from 48.9em,
      with no name cut. Built in PR #2369.
- [x] **The export list's order and inks stand** (Yue, 2026-12-18, "go on all", on the
      round-4 page's question): a wholly lost setting shows its name alone under
      "Cannot be exported:". `gui/STYLE.md`'s findings-list rule records the approval.
- [x] **The swap and the deletion**, after the four conditions hold and the maintainer approves:
      `/` serves the new page; the deletion list above goes; the tests above move; `--new` goes;
      `gui/CLAUDE.md` pruned; the dist rebuilt.
      *Built 2026-12-18 in PR #2369*; it merges only after the maintainer approves the third
      review page. The dist is rebuilt by CI's bot on merge.
      *Approved 2026-12-18:* Yue, on the round-4 page's questions: "go on all". The swap
      stands approved once the round-4 fixes above are in.
- [x] Skill: none expected. The agent skill drives the Python API, and the GUI's pages are not in
      it. Check `docs/skill/rietx/` for `--new` or `/next` before closing.
      *Checked 2026-12-18:* neither appears in `docs/skill/rietx/` or `.claude/skills/`.
- [x] **The undo browser test that found no step after a run** (from § Inherited, 2026-12-22).
      The test now waits for the server's answer to the run's request (`_run_answered`), as do
      the Console and Refine tests that waited the same way. ⌘Z is refused from the press on
      Refine, where it used to check out the step before under a run on its way.
- [x] **The browser tests on a Windows desktop** (from § Inherited, 2026-12-23): WP-2414's five,
      WP-2385's six and the ones that failed now and then. Four defects of the pages are fixed,
      and the tests wait for what they read.
- [x] **Seven faults the GUI hunt of 2026-12-25 met by hand**: a limit, target or σ typed below a
      value was lost on Enter (every box now follows one rule); the word Restrain closed the
      editor; a formula did not know a name waiting for Apply; the background sliders took one
      arrow key; a region's bar counted channels twice; the filter's count was the whole
      project's; a saved PNG had no axis titles.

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

- **2027-01-01** (ghostshift runner, branch `live-fit-under-0101`) — On the Peaks graph, an agent's
  running fit is now drawn under the last fit, as it already was on the Pattern graph. Both of the graph's
  views drew it over.

  *Done.* `Peaks.svelte` has one drawing function for both views. It draws the dashed fit before the
  observed points, and its residual before the last fit's. A compared step is still drawn last. The
  manual already said "drawn under yours", so no page changed.

  *Measured.* A browser test follows a real fit in an agent's copy with a step compared at the same
  time, and reads the order of the strokes on each canvas. On main it passes on the Pattern graph and
  fails on the Peaks graph. It passes on both now. A vitest holds the same order in both views.

  *Settled by Claude* under `gui/STYLE.md` § Plots, checked blind by `decision-check`: the running fit
  lies under. That check did not ask about the observed points. It lies under them too, because the
  Pattern graph draws it there.

  *Left alone.* With a preview and a compared step both drawn, the Peaks graph puts the compared step
  on top and the Pattern graph puts the preview on top. The rule does not say which. A person's own
  running fit is not drawn live on any graph (WP-2434).

  *Review.* `/code-review medium` found nothing. *Generality.* No heuristic was added and `_audit.py` is
  unchanged.

  *Gates.* Windows 11, Python 3.12, `[dev]` with playwright, four workers. The GUI, browser, manual and
  docs test files give 1895 passed, 1 failed and 11 skipped. The failure was
  `test_refused_occlusion_maps_are_said_and_asked_for_again`, which compares two pictures of the 3D
  viewer byte for byte. Its file run alone failed twice in two on main's build and passed twice in two on
  this one, so it fails now and then on this machine without this change. It is not fixed here. The full
  suite did not run, since only the page changed. Vitest gives 1549 passed. Svelte-check, ruff and Vale report no
  errors. The new browser test takes about 14 s with its fixture.

  *Next.* Nothing from this entry.

- **2027-01-01** (ghostshift runner, branch `wp2378-peaks-compared-fit`) — On the Peaks graph,
  `Peak shape alone` now draws a compared step beside the last fit, each over its own background.
  Before, it drew the last fit alone while History still showed `Compare` pressed. An agent's running
  fit had the same gap. Computing a curve also no longer switches off python's warnings for the whole
  server, so an edit made meanwhile keeps its sentence in the Console.

  *Done.*
  1. **The compared fit** (`36fbb185f5`). The note in § Inherited was wrong on one point: neither
     route sent a background. `GET /api/history/curves` and `GET /api/agent/live` now send
     `y_background`. `Peaks.svelte` draws both views from one list, so the line, its colour and its
     dash are those of `Data and model`. `shapeRange` holds the other fit as `windowRange` does.
     The Peaks graph has no key in either view, and none was added.
  2. **The warnings** (`3eda73d75a`, `d139709232`). Five places in `session.py` and `watching.py` hid
     python's warnings on a server thread without `_WARNINGS_STATE`. They hide nothing now. A
     comment at the lock says why a curve takes no lock.

  *Measured.* All on Windows, with the fluorapatite example.
  - Two browser tests failed before and pass now. One compares a step 1.6 times as tall. The other
    follows an agent's running fit.
  - With real timings and nothing patched, 9 of 200 edits sent near the end of an esd computation
    left python ignoring every later warning. In a test where the curve ends during the edit, the
    Console lost the sentence.
  - Over the GUI tests the five places ran 748 times and hid no warning of rietx's.
  - An edit takes 0.03 s and a fit 0.33 s while a curve is held open for 3 s, so neither waits for it.
  - The library's own blocks inside a drawing are left (§ Inherited). They last 0.15 ms of its 260 ms.
    In four runs of 200 edits aimed anywhere in the computation, they left the filters changed 3
    times in 800. The old code did so 15 times in 600.

  *Settled by Claude*, checked blind by `decision-check`. The five silences are deleted. The first build
  kept them in one shared block that took the lock only at its two ends. The check preferred deleting
  them, unless a stored step with a stale hold or tie filled the terminal. Neither does: a stale hold
  draws without a word, and a stale tie is refused. So its answer was adopted. Holding the lock for a whole
  computation was the third option, and it makes an edit wait.

  *Review.* `/code-review high --fix` found nothing to fix. It read the tree before the silences were
  deleted, and was told of that change.

  *Generality.* No heuristic was added and `_audit.py` is unchanged.

  *Gates.* Windows 11, Python 3.12, `[dev]` with playwright. The fast suite gives 30597 passed, 1 failed,
  642 skipped and 30 xfailed, with 582 of the passes in browser files. The failure was a manual page 92
  characters over its cap. The page was cut after the run and the manual's tests pass. The added tests
  take 3.3 s together.
  Vitest gives 1545 passed. Svelte-check and ruff are clean.

  *Next.* The two notes this entry adds to § Inherited. Then where the browser tests run, which waits
  on the maintainer's word.

- **2026-12-30** (ghostshift runner, branch `wp2378-recorded-faults`) — Seven faults recorded here
  without an owner are fixed. One could change a fit without a word. Deleting a background peak, an
  emission line or a rigid body from Python left each restraint on its old number. The restraint then
  pulled whatever took that number. The other six are in the window: ticks that came back, a refused
  switch, a cut-off line, a sideways scroll, a false "Not run yet." and a test that read the page too
  early.

  *Done.*
  1. **`Refinement.edit` and list entries** (`3b63898855`, `9f8ebb6ca3`). Restraints are read into the
     new numbering with the ties, on an instrument-only edit too and in a series' `prepare` hook.
     `entry_moves` now covers rigid bodies, their torsions and distortion modes. Two components alike
     with a tie or a restraint on one refuse the delete, and the message asks for a `label` first. A
     parameter the edit removes takes its tie, restraint and free row along. The GUI routes' own
     renumbering is deleted, since the core does it.
  2. **The exported script** (`1e7961dba0`). The free set is cleared in `edit`, so the window and the
     script share one path. The script labels the peak it deletes where two are alike.
  3. **`Anisotropic ADPs`** (`859a99f5f5`) unticks a ticked Biso.
  4. **The refused run's line** (`4c4d1314e5`) puts the ways out first and the names last.
  5. **The window's floor** (`500db8b918`) is 382 px at Reading too. Compact keeps its 366.
  6. **A finished series read late** (`c5402f4aea`, and a commit from the review) says "Reading the
     results…". The graph's title no longer says "not fitted" meanwhile.
  7. **The strip's test** (`a1d7f70511`) waits for the page to open on Series.

  *The class.* Atoms are told by label and phases by name, and both followed already. A Chebyshev
  term's number is its order, so a shorter list drops what named the lost terms. **Left alone:** a
  background changed to another kind keeps a tie or restraint on `c3`, though `c3` may then mean
  something else. That is a redefinition and no deletion.

  *Measured.* In the added test a height restrained to 25 went to 44 before the fix, and the peak
  after it was held at 25. The status line took 1005 px of the 712 it has at 1440. Its ways out now
  end inside the 712.

  *Settled by Claude*, checked blind by `decision-check`.
  - Refuse to delete one of two alike, where the old edit dropped both ties. Ground: Rule 1, an input
    that leaves a choice open is surfaced.
  - A removed parameter comes back left to the plan, with no warning. The alternative was to keep the
    old tick.
  - A restraint on a removed parameter is dropped with a warning, as one on a deleted atom is.
  - Biso's tick is not handed to the tensor. The alternative ticks up to six rows nobody asked for.
  - A harmonic coefficient keeps its tick when the order changes. The first build cleared it. The
    check found that `c4_1` is the same quantity at any order, and its answer was adopted.

  *Review.* `/code-review high --fix` found one fault, fixed: a first fit that ended while the record
  was being read brought "Not run yet." back.

  *Generality.* No heuristic was added and `_audit.py` is unchanged.

  *With PR #2748.* The two merge without a conflict. On the merged tree the restraint, renumbering,
  site-twin, series and echo tests pass.

  *Gates.* Windows 11, Python 3.12, `[dev]` with playwright, on the final tree. The fast suite
  gives 30053 passed, 642 skipped and 30 xfailed, with 518 of the passes in browser files.
  Vitest gives 1474 passed, and svelte-check, ruff, vale and the PR-only checks are clean. The added
  tests take 4.8 s together. The default fit's printout does not move.

  *Gotchas.*
  - The inventory walk's rows 83 and 234 fail at times on this Windows machine, on main too. The walk
    presses `/` and reads the focus two frames later. They failed in three runs and passed in the
    fast suite. With a 0.4 s wait the filter has the focus.
  - A wavelength ticked beside a cell the plan frees is refused in the library's words, `vary=True`
    among them, and the status bar cuts that sentence too.

  *Next.* Yue's word on one case: an atom whose Biso a person fixed gets tensor rows left to the plan
  when `Anisotropic ADPs` goes on, so a plan can free a displacement they had fixed. It was so before
  this branch. Then the compared fit on the Peaks graph (§ Inherited), and where the browser tests run.

- **2026-12-30** (ghostshift runner, branch `wp2378-instrument-menu`, PR #2746) — A person can now
  add surface roughness, a broad background peak or an extra peak from the window, and delete a peak
  from its own row. Before, only Python or an agent could. Yue saw the menu drawn and asked for it as
  its own pull request.

  *Done.*
  1. **The route.** `POST /api/instrument/feature` makes one `Refinement.edit` a click.
     `gui/instrument_features.py` holds what each item adds. `GET /api/instrument` says which
     roughness is on, and why none can be. The schema's own validators decide where roughness
     applies: the route tries the block on a copy.
  2. **The menu.** Three rows stand under `Source and geometry…`. The two peak rows open a small form.
     A 2θ outside the pattern, or a height that is not above 0, is refused in the form.
  3. **The table.** Each peak is a group of its own under Background, titled by its 2θ. Its `⋯`, or a
     right-click, has `Delete`. Deleting one renumbers the free paths, holds, ties and restraints of
     the later ones.
  4. **Two more ways in.** The command palette lists the rows, and the filter box offers one that its
     text names.

  *Starting values.* All are the schema's defaults but one. Suortti a 0.5 and b 0, Pitschke c 0 and
  τ 0.05, a broad peak 5° wide, an extra peak 0.1° wide with η 0.5 and area 0. An extra peak's 2θ
  must have limits and the schema gives none, so it takes the pattern's 2θ range.

  *Settled.*
  - An extra peak's 2θ keeps the pattern's whole range as its limits. Ground: Yue's ruling of
    2026-10-21 that a default bound is not the package's to set. The manual tells the reader to narrow
    it. On fluorapatite with a 0.12° line added, the whole range and ±0.5° landed alike in 11 of 12
    fits, and in the twelfth only the whole range found the line. A limit past about 172° under Cu Kα
    drops the Kα2 image, so the upper limit stops where the longest line stops diffracting.
  - Roughness is grey too where every phase is fitted by Pawley or Le Bail, since it reaches no
    refined intensity (`gui/STYLE.md`, "only when certain"). The alternative was the spec's two
    conditions alone. One phase still in Rietveld keeps the row live. `decision-check` reached the same
    answer on both, with the build in view.

  *Where it differs from the drawing.* A peak's group title carries its position. Its rows are named
  2θ, Height, Width, Area and Mixing. The peak's `⋯` stands at the right end of its row, under the
  band's own, and shows on hover.

  *Checked, no code needed.* The window has no joint fit, and a time-of-flight pattern is refused
  when a project is made. A series uses the project's instrument, so what is added here is in it. In a
  running or a watching window the rows are disabled and the route refuses.

  *Review.* `/code-review high --fix` found four faults, all fixed. A delete refused over its restraint
  list left the peak relabelled. A tick made while a delete was on its way landed on the next peak. A
  menu left open over a changed list could delete the wrong peak. One import was out of order. No
  heuristic entered the audit table, so the generality judge was not dispatched.

  *Gotchas.*
  - `Refinement.edit` matches a component by its whole content. Two alike leave it unsure which one
    went, and it then drops the ties of both. The route marks the one to delete with a temporary label.
    Plain Python meets this still, and its restraints on a later component are not renumbered.
  - The exported script's `ref.edit(…)` does not clear what a run left free. Roughness switched off and
    on after a fit can come back ticked in the script's copy, as with the phase menu's corrections.

  *Measured* (Windows, `[dev]` with playwright, CPython 3.12). The 41 `*_browser.py`
  files, which CI skips: 511 passed, 10 skipped, 1 failed. The failure is a focus check on the key page
  (`test_gui_access_browser.py`), and its file passed alone (6). The fast selection without those
  files: 28930 passed, 626 skipped, 30 xfailed, 1 failed. The failure was real: `gui-guide.md` was over
  its 50 000 characters (below). vitest
  1454 passed, svelte-check clean. The 14 added server tests (34 cases) took 12 s in that run. With the
  free-path filter, the restraint renumbering, the temporary label or the upper-limit stop taken out,
  the tests written for each fail. The slow tests did not run, since nothing outside `gui/` changed.

  *Joined with the Peaks view* (PR #2743, merged into this branch and tested with it; it reached main first, the same day).
  - `gui-guide.md` § Changing the model moved to `gui-workflows.md`, whole, since the two pages'
    edits together left no room. Its old heading stays with a link. The page is back to 47 000 of its
    50 000 characters.
  - The Peaks graph reads a hump as background and an extra peak as one stop named `(extra)`. A peak
    with no area yet stood at its Kα2 image, 37.40° for one placed at 37.30°. `peakList` now keeps it
    at its first line. A second extra peak with no area has no window until it has one.
  - The gates on the joined tree. The 42 `*_browser.py` files: 517 passed, 10 skipped. The fast
    selection without them: 28931 passed, 626 skipped, 30 xfailed. vitest 1471 passed, svelte-check
    clean. `test_gui_access_browser.py` alone, five times: 6 passed each time, so its one failure
    above came under load.

  *Next.* The two `Anisotropic ADPs` faults in § Inherited. Then the TOPAS transparency line, which
  waits on Mike.

- **2026-12-30** (ghostshift runner, branch `wp2378-phase-menu-features`, PR #2742) — A person can now
  switch on a phase's anisotropic strain, preferred orientation or extinction from the window. Before,
  only Python or an agent could. Yue asked for it after testing the GUI ("Can't find some features like
  anisotropic strain") and approved the drawing on 2026-12-30.

  *Done.*
  1. **The route.** `POST /api/structure/feature` switches one correction, as one `Refinement.edit`.
     `gui/phase_features.py` holds what each one is, its seed and why a phase cannot take it.
     `GET /api/structure` carries that per phase as `features`.
  2. **The menu.** Three rows stand between `Add atom…` and `Replace from CIF…`, as drawn.
     Choosing a ticked one, or `None`, takes it off.
  3. **The table.** The March-Dollase row shows its axis where a unit stands. The strain's free
     directions are drawn by the coefficient that names each, S₄₀₀, S₂₀₂ and S₀₀₄ for fluorapatite,
     and the other twelve coefficients fold into one line read off the server's ties.
  4. **Two more ways in.** The command palette lists the rows. The filter box matches parameter paths,
     so where nothing matches it offers the correction its text names.

  *Settled by Claude.*
  - Preferred orientation and extinction are grey on a Pawley or Le Bail phase, since neither reaches
    a refined intensity (`model/forward.py`). The alternative was to add a row no fit can move.
  - Taking a correction off drops the restraints on it and names them. `Refinement.edit` drops a tie
    whose parameter went and keeps such a restraint, and the next fit then raised.
  - Adding the strain unticks Lorentzian strain, since the schema refuses the pair. The alternative was
    a refusal, which would have met every user who had ticked it. Taking the strain off brings the
    value back, unticked.
  - The strain group is titled `Stephens strain`. The drawing had `Stephens strain coefficient`, which
    took two lines.

  *Not done.* `/code-review` was skipped to save quota, on the coordinator's word: the runner read the
  source diff once, which found that a linear restraint on a removed row survived (fixed, with a test).
  To change the axis, take March–Dollase off and add it again.

  *Measured* (Windows, `[dev]`, CPython 3.12). The GUI's Python tests with the docs, manual,
  portability and audit files: 1302 passed and 2 failed, both fixed and passed on a rerun of their
  files. Six browser files: 102 passed and 1 failed, a test that listed the old menu, fixed and passed
  alone. vitest 1439 passed, svelte-check clean. The other browser files and the full suite were not run.

  *Next.* The instrument menu, in § Inherited, once Yue approves it by name. (Built the same day, PR #2746.)

- **2026-12-29** (ghostshift runner, branch `wp2378-late-font-and-settings-save`, PR #2709) — The
  parameter panel now always opens at the width its atom table needs, and two settings chosen
  quickly are both kept. Before, the panel opened too narrow whenever the page's fonts arrived after
  the table, and its table then scrolled sideways by 2 px after a refinement. Nothing on screen moves
  that did not move before.

  *Done.*
  1. **The panel's width.** Parameters' first load waits for the two faces the table is set in
     (`next/fonts.ts:tableFonts`), beside the two reads it already waits for. A face that fails ends
     the wait at once. One that hangs ends it after 3 s, about the wait CSS Fonts 4 gives a browser, and
     the table is then measured in the fallback face. The one measurement stays one. Measuring again
     later would move the panel once it is on screen, which is the maintainer's call.
  2. **The settings file.** `settings.json` had two writers, `GuiSession.settings_patch` and
     `theme.set_theme_choice` (the theme button of `rietx watch`). Each read, merged and wrote with
     no lock, and both used one temporary file. Each now holds `_writer.turn` on the state directory,
     and `theme.store_ui` alone writes the file. The settings route also dropped any key outside `ui`,
     which `set_theme_choice` kept, and now keeps it. No third writer was found.
  3. **The recent list** had the same fault: of rows removed together, some came back. Its six
     changes take the same turn.

  *Measured* (this Windows machine, `[dev]`, Python 3.12, playwright 1.66).
  `test_the_table_stays_whole_through_anisotropic_atoms_and_a_refinement` run alone failed 8 of 8
  without the wait (817 px of table in 815) and passed 16 of 16 with it. Two settings sent together
  lost one in 200 of 200 pairs before the fix, and in 0 of 200 after it. GUI browser tests: 364
  passed, 10 skipped. Page tests: 1425 passed in vitest, and svelte-check is clean. The server,
  watcher, telemetry, palette and portability tests: 609 passed, 2 skipped. Four tests are new,
  eight cases in all.

  *Not found.* Why PR #2705's branch failed that test more often than main. Its change to
  `Frame.svelte` adds nothing before the measurement for this example. The failure depends only on
  whether the fonts or the table come first, and main itself failed 8 of 8 here.

  *Gotchas.* Between two processes the turn holds on macOS and Linux. Windows has no lock for a
  folder, so two programs writing at the same moment there can still lose one. `plans.json` takes
  turns inside one process only, as it did. `/code-review` was not run, to save quota. The diff was
  read by hand.

  *Next.* Nothing follows from these two. The other notes under § Inherited stand, and the TOPAS
  transparency line still waits on Mike's run.

- **2026-12-27** (ghostshift runner, branch `gui-echo-1227`) — Each Python line the Console prints now
  does what the click did, and a test runs the lines to hold it. Two differences in the exported
  script remain, listed under *Open*.

  *The class.* The page's source holds 97 call lines, and the server words others. Each was read
  against the verb behind it. 24 of the 97 were wrong, with one comment that hid an act, and six of
  the server's (a suggestion's stage, an adopted cell, three peak lines, a redeclared variable).
  - *A missing argument or call*: a built-in plan without its geometry (the report); a geometry edit,
    a method switch, a restored structure and an adopted cell without the plan that follows; Run plan
    under Pawley with no stored plan; Run this stage without its other fields; the search and the
    extinction screen without the form's settings and the range; the series and its first fit without
    mode, plan, range and labels; the GSAS export without its title; an agent's step without the
    settings the window kept; a declined proposal without its reason.
  - *A name nothing binds*: `data` and `notes` in the four other-program exports, `data` in a
    suggestion's stage, `patterns` in the exported script, and `rx.viz.html`, which `import rietx`
    does not load.
  - *A value changed*: a peak's 2θ at six figures (`:g`); a redeclared variable without its unit; a
    value typed with its limit set twice; the result's JSON written in Windows' own encoding.
  - *Left out of the exported script*: limits and restraints, a space group, a CIF or an instrument
    profile read in, an adopted cell, and the anisotropic toggle.

  *Done.* `tests/test_gui_echo.py` reads each line's template off the page, drives the act through
  `GuiSession` on one copy of a project, runs the line on another, and compares settings, models,
  rows, ties and the step reached. Each line has a case or a written reason it cannot run alone, held
  both ways. The server answers with the calls an edit needs after it (`calls`, `kept`, `declined`,
  `stage_call`, and `api_call` for a search), so the page repeats what ran and works nothing out.
  A comment may carry a runnable form. Copy takes that form wherever the shown line cannot run. A
  window that watches a script no longer puts an elided edit into its export.
  An instrument edit whose rows already refine records no second, empty step.

  *Settled by Claude.* Lines that name one changed field (`structure.phases[0].name = …`) keep their
  wording, since the wording on screen is the maintainer's, and their script is the whole model.
  A file read from the browser is repeated as the model it held, since the browser gives no folder.

  *Open.*
  1. A cleared tick is one step in the window and two in the script (`set_vary(…, False)`, then
     `None`), so a later `ref.checkout("n0012")` in an exported script names the step before. A switch
     that first marks a whole Pawley fit's phases has the same gap. Closing it needs a second History
     row per cleared tick, or a public argument for what the window does privately
     (`Refinement._write_vary(release=True)`).
  2. A switch back to Rietveld puts ticks back in the plan's free set, which no public verb writes.
     Its line, `ref.set_vary(…, True)`, ticks the same rows and also marks them to refine.

- **2026-12-26** (ghostshift runner, branch `gui-nightly-chores`) — In a narrow window the GUI cut
  controls and names, and it cuts none of them now. The GUI's browser tests also run in the nightly,
  as a job of their own that reports without blocking.

  *Done.*
  1. The controls of the Peaks, Background, Structure and Map graphs ran past the graph's right edge.
     At 1100 px a graph is 382 px wide beside the atom table. With two phases the Structure graph lost
     its View menu at 1440 px too. A title line now breaks once its title is at its floor
     (`next.css:.ghead`). A line that fits is as it was, at all three densities.
  2. The Structure title is whole beside "No atoms". The Background graph's two choices stand over each
     other where they do not share a line, so "Preview" arrives without moving the plot.
  3. Add atom had a width of 420 px and its boxes need 463. It is as wide as its boxes now, wraps in a
     narrower window and stays inside the window's bottom edge.
  4. At 382 px, Settings ran off both sides, a plan's stage names were two letters long, the crystal
     system list was cut and the plan's + Add list scrolled sideways.
  5. `nightly.yml` has the job `browser`, and `gh workflow run nightly.yml --ref <branch> -f
     scope=browser` runs it alone. It builds the page, installs playwright 1.66.1 with its Chromium and
     Firefox, and stops where the full Chromium is missing, since each file would skip there.
     `slow-due.yml` does not count such a run as a run of the slow suite.

  *Found.* The two failing rows of `test_gui_agent_browser.py` needed no change here. They drive a
  person's change of window, and the headless shell keeps the focus in every page. The lookup of the
  full Chromium missed Windows' cache folder until `23fff2db` (WP-2385). Both pass since, alone and
  beside two other workers.

  *Measured* (Windows 11, Python 3.12, `[dev]` with playwright 1.66.1, the page built from this branch).
  The window was swept at 1440, 1100, 852, 851 and 382 px on three projects: every tab, step, menu and
  dialog, each word's ink and each control against the box that clips it.
  `tests/test_gui_narrow_browser.py` has 10 rows, and 9 fail on the page as it was; the tenth, the
  Structure title at 382 px, holds a floor. All `*_browser.py`, three workers: 415 passed, 10 skipped
  (no Firefox here), in 10 min. Vitest: 1370 passed. svelte-check: 0 errors.
  The job on GitHub, alone on this branch, takes 15 min and its guard is 90. Run 51993646238 passed 423
  of 425. Both failures were the tests', and Linux showed them. One read only wholly covered pixels of
  a thin ring. The other saved a report beside a project in a temporary folder, which no root of the
  server holds there. Run 51996641142, with both mended, passed all 425, Firefox's rows included.

  *Left for the maintainer's eye*, each a choice of look, all at 382 px unless said:
  - Parameters: the units (Å, mm, ° 2θ) stand up to 84 px past the edge, and the table scrolls sideways.
  - The filter's hint, "Filter, for example biso or Ca1", loses its last 35 px.
  - History: Compare and Restore stand up to 87 px past the edge, in the list that scrolls sideways by
    WP-1217.
  - The Pattern title gives up "GoF" and "In stages" at 1100 px, by the rule that a title gives way.

  *Left open.* A report cannot be saved beside a project that lies outside both the home folder and the
  folder `rietx gui` was started in, and that is where the export dialog points first. The two roots
  are WP-1205's decision, so they are not widened here.

  *Next.* `browser` loses its `continue-on-error` after two weeks of green nights.
- **2026-12-25** (ghostshift runner, branch `gui-page-1225`) — A limit, a restraint's target or a σ
  typed below a value in the Parameters tab was lost when it was closed with Enter, and nothing said
  so. It is kept now. Six smaller faults of the same hunt are fixed with it: rows 1, 3, 8, 9, 10, 11
  and 13 of its list. The server-side rows went to another runner.

  *Done.*
  1. One rule for every box that is taken as it is left: Enter, Tab and a click elsewhere keep what is
     typed, and Esc drops the text being typed. `Params.svelte:closeEditor` reads the popover's boxes
     itself, since a key that closes it comes before their `change`. The two limits are read as a pair.
     An empty target is refused. `lib/typedbox.ts` is the Esc half for the other boxes: a region's
     bounds, the search settings, the series values and the Map's width. In the Interactive tab a click
     elsewhere now takes the typed number, as it already took a range's end.
  2. The word Restrain ticks its box. Chromium drops a click on a label while text is selected, so the
     label is no selectable text.
  3. `next/formula.ts:storedNames` writes a name that waits for Apply as the name the server has,
     before the formula is checked or kept. A word that already names something keeps its meaning.
  4. The background sliders, Type and Curve stay enabled while their own edit is on its way. Edits go
     one at a time, and keys pressed meanwhile go as one edit at the last value.
  5. The bar over a region or the fitted range counts the pattern's own 2θ list (`Window.channels`).
     A region deleted since the fit was missed, where one drawn since was counted twice.
  6. The filter's count is over the rows shown. With no filter it is the server's `n_free`.
  7. `next/rxplot.mjs:image` redraws the panes from their spec, as the SVG does, so a PNG has the
     titles. A title longer than its pane runs on past it in both. The Map's colour key was cut on
     screen and in its picture, and moves left where its label is long.

  *Measured* (Windows 11, Python 3.12, `[dev]` with playwright 1.66.1).
  `tests/test_gui_typed_boxes_browser.py` holds six of the seven as real clicks and keys, and
  `gui/src/next/heldrows.test.ts` the filter's count. All pass, and each failed without its fix. Every `test_gui_*_browser.py` on a scratch
  build: 267 passed, 10 skipped (no Firefox here), 2 failed. The two are
  `test_gui_agent_browser.py`'s zoom-and-row and removed-atom tests, and both also fail on the page
  as it was before this branch. Vitest: 1354 passed. svelte-check: 0 errors. The other GUI, manual and
  tree-wide files: 1282 passed, 1 skipped, and 3 failed. Two are the stale dist, which CI rebuilds. The
  third was the guide's 50,000-character cap. The page was cut to fit and that test passes now. The
  guide has almost no room left for the next change. The fast and full suites were not run.

  *Settled by Claude.* Esc drops the text being typed and keeps an earlier box that Tab left, as
  `tests/test_gui_inventory_browser.py` row 94 already expected. Dropping everything since the
  popover opened was the alternative.

  *Not generalised.* A formula typed while an Apply that renames its atom is on its way is refused at
  the next Apply, by name. `gui/src/lib/pattern.ts` has a second `windowOf` that only its test reads.
  Neither a PNG nor an SVG names the phases beside their ticks, which the window does. That is a change
  to the figure's look, so it is a question for the maintainer.
- **2026-12-23, second session** (ghostshift runner, PR #2553) — An
  edit made in the GUI while an Apply was on its way left the screen without a word. It stays now, as
  the next pending edit. In the Text tab it often has to be typed again, and the tab says so. A click
  could also move the project to another step while a refinement was starting, so the refinement began
  from the wrong step. No button does that now.

  *Done.*
  1. `gui/src/lib/pending.ts` holds the rule. A panel notes what it sent, and drops only what still
     stands as it was sent. It also keeps a value put back to the old one, which used to be read as
     "no edit" because the old value was still the stored one.
  2. The four panels § Inherited named: Parameters, Interactive, Plan and Text. Two more had the fault.
     The Instrument dialog closed on a field typed into after Apply. In the indexing search form, the
     answer to one press put a second press back. The Console repeats only what was sent.
  3. ⌘Z takes back the edit made meanwhile first, then the Apply.
  4. In the Text tab, the server reads the sent text again. Where it says nothing would change, the
     typing is an edit of the new text. Otherwise it stays on screen as stale, and nothing is merged
     (WP-1013). The first value edit after a fit goes stale, because the text prints esds that the edit ends.
  5. A run's request counts as `busy`. History's Make current and Branch, the Report's Undo and the
     agent panel's Accept and Go back also wait for an Apply, as ⌘Z already did. During an Apply the
     server is idle, so it would take a checkout there.

  *Measured* (Windows 11, Python 3.12, `[dev]` with playwright 1.66.1, other sessions running).
  `tests/test_gui_edit_in_flight_browser.py` holds the request and clicks with the mouse: all 16 fail on
  the page as it was, and all 16 pass now. The head-moving click was also tried in real time, with nothing held: Refine,
  then Make current, 12 times. The checkout left 12 to 34 ms after the run's request, before its answer,
  in all 12. The server refused all 12 with a 409, since its run had begun. So one lands only where the
  request itself is slow to arrive, or while an Apply before the run is on its way. Vitest: 1270 passed.
  svelte-check: 0 errors.

  The fast suite, 12 workers on a shared machine: 19965 passed, 607 skipped, 31 xfailed, 6 failed.
  The six are browser tests of the bottom panel (4), a series and the layout sweep at 700 px. Run again
  one at a time, five passed. The sixth, the panel's maximise test, also failed on the page as it was
  (1 of 4 runs), so it is not this change. It measured the tabs before the History tab's count had
  arrived. That test and the narrow-window one now wait for the count, and the maximise tests then
  passed 5 of 5 runs. The layout sweep has the same weakness: the plan's name can arrive after its
  snapshot. It is left as it is. The full suite was not run after this edit to two tests.

  *With PR #2500* (another shift's: ⌘Z pressed twice in the agent panel). It queues the presses made
  while a step is in flight, in `next/Frame.svelte:undoWindow`. This branch leaves that function alone.
  The two merge without a conflict. The `busy` this branch widens and
  the `asking` that function reads are the same moment, so the pressed keys are treated as before.

  *Not generalised.* The Background graph's and the shortlist's own edits still go through during an
  Apply. Each is a step of its own that the run then fits with, so nothing is lost. Two excluded regions
  drawn within one answer would keep the second alone; each drag has to be armed first, so it was not
  tried. A new defect is in § Inherited: an empty stage makes the Text tab's document unreadable.

  *Review* (`/code-review high`): nine findings, all fixed. Three were edits still lost
  in the shorter wait between the Apply's answer and the re-read, or a label `01` taken for `1`. Two
  were ⌘Z steps filed in the wrong order. The others: Index could start before a setting pressed just
  before it, a plan's stages could be matched with another request's, a reverted text could turn stale,
  and a finished series left the Run table when Refine was pressed.

  *Generality.* No heuristic, threshold or automatic action, and `_audit.py` is untouched, so the judge
  was not asked. `python -m tests.reader_output`: unchanged.

  *Settled by Claude* (the blind checker picked the same four).
  1. Text typed during an Apply is kept, and the server decides whether it is stale. The rule is
     WP-1013's: no merge, and only the server decides validity. Always stale was the alternative.
  2. The head-moving buttons wait for an Apply as well as for a run's request. The alternative was the
     request alone, as § Inherited proposed.
  3. The Instrument dialog stays open on a late edit (`gui/STYLE.md`: an edit is pending until Apply).
     Turning the fields off during the request was the alternative.
  4. The edits made meanwhile are one undo step. One step for each was the alternative.

  *Brought to `main` at `95fc17323`* the same day, with #2536 and #2500 in. One conflict, a comment in
  `next/Candidates.svelte` beside the word this branch changes. On the merged tree vitest gives 1290
  passed and svelte-check no errors. The 29 browser files on four workers beside other sessions gave
  357 passed, 10 skipped and 4 failed: three sections of the inventory walk, and the layout sweep at
  700 px, which reached 77 controls of the 100 it asks for. Run alone, the sweep and two of the three
  pass. The third, the indexing section, also failed alone, and it fails on `main`. Its probe counted
  the picked lines before the list had arrived, then waited for a button that only an unpicked pattern
  has. It waits for one of the two now, and passes.

  A local merge of this branch, PR #2535 and PR #2554 gave 20403 passed, 625 skipped and 31 xfailed on the fast suite (win32, Python 3.12, `[dev]`),
  without the browser files.

  *Next:* the shift lead starts no slow run for this, since nothing outside the GUI's page changed. Then
  the empty stage in § Inherited.

- **2026-12-23** (ghostshift runner, PR #2536) — The tests that drive the GUI in a real browser
  failed on a Windows desktop, some always and some now and then. Most of the "now and then" was one
  real defect: on Windows a page of rietx could open blank or without its style. That is fixed, with
  three smaller faults of the pages. The other failures were the tests' own. No CI job runs these
  tests, so the entry ends with a costed proposal for one that would.

  *The pages.*
  1. The three local servers let five connections wait (`socketserver`'s default). A page asks for
     more at once, and Windows refuses the rest. `_http.LocalServer` lets 128 wait, Werkzeug's number.
     In eight loads of the agent panel's test, 15 stylesheet or script requests were refused at five
     and none at 128.
  2. Opening a second project drew its tables, went back to "Loading the table…" and drew them again,
     with every route fetched twice. The run's frame names the next project before the open answers.
     `next/Frame.svelte` now keeps that frame until the project is published.
  3. Apply, Refine or Run this stage pressed while an Apply was on its way did nothing. Each now waits
     for it. A run whose project was replaced during the wait is dropped, and the Console says so.
  4. The watcher's run list drew its heading as `r…` at its narrowest in Windows' Consolas. The floor
     counted the cell's 14 px of padding in characters. It is now 69ch + 14 px: 513 px on a Mac as
     before, and 470 px on Windows, up from 469.

  *The tests, each with its cause.*
  | Test | Failed on main, of 3 | Cause | Now |
  |---|---|---|---|
  | in use, three cases | 3 | Windows has no lock to ask, so it says it cannot tell (WP-2397) | each platform's words |
  | icons in every bar, tabs' words, Compact | 3 | a chevron's thin tips fade, so its painted centre read 0.25 px low | the icon's centre is its shapes' |
  | an atom's row | 3 | the Wyckoff letters are a second answer | waits for them |
  | a closed tab's edit | 3 | `browser.new_page()` closes its window with the tab, and that ends the last request: 0 of 10 arrived, and 10 of 10 from a window that stays | the test's own window |
  | a dense pattern as one band | 3 | Windows paints a slanted 1 px stroke fainter: 0.476 of the plot is inked, against a bar of 0.5 | bar 0.25; without the fill it is 0.025 |
  | the watcher's floor | 3 | page fault 4 | fixed in the page |
  | inventory, Plan | 2 | page fault 1, and stages counted before they were drawn | waits for them |
  | a second project's width | 2 | page fault 2 | fixed in the page |
  | the background graph's edits | 1 | page fault 3 | fixed in the page |
  | the agent's Undo | 1 | a ⌘Z pressed during a step is dropped | **PR #2500 fixes it**; not touched here |
  | the watcher's old panel choice | 0 | seen once: Windows gave the server port 10080, which Chromium refuses to open | this PC's setting, below |

  On Windows the words of a Compact bar are painted 0.75 px above the icons' centre, the whole of what
  the test allows. An icon's offset is now read to the quarter pixel, the picture's own step.
  Two more failed only with four workers, in the inventory's graphs and in Settings. Both read a page
  before it had answered, and both now wait.

  *Measured* (Windows 11, Python 3.12, `[dev]` with playwright 1.66.1, other sessions running). The 15
  named tests, each alone in its own process, three times: 43 of 45 passed, and the two that failed
  were faults in this branch's first edits, fixed before the second round. All 28 browser files on four
  workers: 352 passed, 10 skipped. Fast suite: 19955 passed, 607 skipped, 31 xfailed, the browser files among them. vitest: 1259 passed, four of them new.

  *Not generalised.* Resetting the open example reopens the same path, so its frame is not kept and it
  still draws twice. A Refine waiting on an Apply could still reach a project that New project is
  creating, until the server answers; that needs an Apply slower than filling the form.
  `rietx watch` and `rietx compare` do not refuse a port in use on Windows as the GUI's server does;
  not tried. This PC hands out ports from 1024 up, so about one server in a thousand gets one that
  Chromium refuses. `netsh int ipv4 set dynamicport tcp start=49152 num=16384`, as administrator,
  sets the usual range.

  *Review* (`/code-review high`): two findings. A Refine could run on a project opened during its wait,
  fixed. An edit made while an Apply is on its way is dropped, older than this branch, now in
  § Inherited.

  *Generality* (the judge's verdicts). The queue length, a number `_audit.py` leaves out of the
  table: **holds**, since it reaches no fit and its source checks out. The page's waiting: **weak**
  on the first reading. It found that Run this stage did not wait, that New project skipped the
  check, and that a dropped Refine said nothing. *Author:* all three are fixed, the first
  with a test. The dropped edit it also names is in § Inherited.

  *Settled by Claude* (the checker picked the same four; it had seen the first two in the code).
  - The watcher's floor is 69ch + 14 px, on the padding being in pixels. The other way: 72ch, which
    moves the Mac by 7 px for nothing, or a before/after for the maintainer over one pixel.
  - An icon's centre is read off its shapes, on the 0.25 px being the reading's own. The other way:
    a bar of 1 px, which would pass a real slip. A planted 1 px shift fails, up or down.
  - The dense band's bar is 0.25, ten times the broken value. The other way: 0.45, 5 % above
    one machine's antialiasing.
  - 128 connections wait, Werkzeug's number. The other way: the system's maximum, which varies.

  *Where the browser tests could run: proposed, not built.* A job `browser` in `nightly.yml`, on Linux,
  under the condition `middle` has, so a branch's run and the run after a merge do not pay for it. It
  installs `[dev]` and playwright, runs `playwright install --with-deps --only-shell chromium`, and
  runs the 28 files on four workers. Here that is 8 minutes of wall clock and about 34 minutes of test
  time. CI has run 3 to 4 times slower than a desktop (WP-1547), so expect 25 to 35 runner minutes a
  night, on top of the 334 that the night of 2026-12-22 took. The same job on each PR that touches the
  GUI would cost at least five times that: 72 of the last 310 merges did, about five a day, before
  counting their second pushes. JupyterLab runs its browser tests on PRs and on a schedule, whose runs
  feed a flakiness report. marimo runs them on PRs that touch its front end. Playwright's own guide
  advises against caching the browser. Not measured: whether the files pass on Linux, whose fonts
  differ again. One dispatched run answers that before the job is allowed to turn a night red.

  *Next:* the maintainer says whether to build that job. Then the edit dropped during an Apply
  (§ Inherited). The WP still waits on Mike's TOPAS run (PR #2347).

- **2026-12-22** (at the maintainer's word, PR #2496) — A series stopped exactly between two
  patterns was recorded as finished. `rietx watch` showed it so. The GUI's window corrected it by
  reading the series' answer. The record itself now says the series was stopped, so every viewer
  agrees and the window no longer needs its correction.

  *Done.* A stop inside a pattern is said by that fit's `fit_end`. A stop between two abandons no
  fit, so no event said it, and `close` wrote `done`. `sequential.py:_run` now calls
  `RunRecorder.stopped` where it adds `SEQUENTIAL_CANCELLED`, for the forward chain and for the
  backward one, so the record and the answer say the same. `gui/watching.py:_publish_run` drops
  its own reading of the answer. No release holds records that need it: `viz/series_files.py` and
  the watching window are both newer than 1.14.0.

  *Measured* (Windows 11, Python 3.12, `[dev]`, on `ad06b85a2`). The new test in
  `tests/test_telemetry.py` stops a series forward, backward, and on the way back of `both`. All
  three read `done` with the two calls taken out, and `cancelled` with them. One test in
  `tests/test_gui_watching_series.py` checks the window. Fast suite: 19462 passed, 618 skipped, 31 xfailed, playwright not
  installed. Four tests are new.

  *Review* (`/code-review high`): no important issue.

  *Next:* unchanged from the entry below. The WP waits on Mike's TOPAS run (PR #2347).

- **2026-12-22** (ghostshift runner, PR #2482) — `main` went red on a test that watches another
  process's fit. The watching window was right, and the test was at fault: it looked every so often,
  and a stage could begin and end between two looks. Seven tests had that shape, and
  four more in the browser file. None depends on the machine's speed now. Making them exact showed
  one real defect. A person who stopped a watched series could read "Finished, 2 of 8 converged", and that is fixed too.

  *Cause.* The writer's own clock on the failing two-stage fit: stage 1 starts at 22 ms, its step
  lands at 70, stage 2 starts at 78, its step lands at 136. The test held each stage's end for 0.4 s,
  so the state it missed lasted about 0.5 s, and one slow look on a loaded runner is longer. The
  window skips no stage in its log: it hands on every event of the run's file. Its drawing shows the
  newest step at each look, so a short stage may never be drawn, which is what a poll is for.

  *Done.* The test's second process has `held(...)`, an `events=` callback that stops the fit at an
  event and waits for a line; `Agent.steps` and `Agent.let_go` drive it (`tests/test_gui_watching.py`).
  Each test looks once at each step. The two in the agent panel's file do the same with a thread
  (`_fit_standing_at`). `_until`, `_live_until` and the sleeping callbacks are gone. The assertions
  are exact where they were ranges: the stage test names its four states in order, and the test that
  follows a fit checks that no step was passed over. Four browser tests hold the fit the same way.

  *The defect.* A series' record said `cancelled` as the stopped pattern's fit ended, about 70 ms
  before the series wrote its answer. The window then read the answer once, without the stop in it,
  and the page kept it until a reload. The window looks every 0.5 s, so about one stop in seven would
  land there. `runs.py:RunRecorder` now says `cancelled` as it closes, after the answer. The state a
  finished record holds is unchanged.
  `test_a_stopped_series_is_running_until_its_answer_is_written` holds the series inside that gap,
  and fails without the fix.

  *Measured* (Windows 11, Ryzen 3900X, Python 3.12, `[dev]` venv with playwright). With every look
  made 0.6 s late, 5 of the 7 old tests failed; at 2.0 s, 6 did. The 7 pass at both, and so does the new one. Then 20 runs of each passed, in
  parallel batches: 20 of 20 for those 8, and 20 of 20 for the browser tests changed.
  The fast suite on
  this branch, on `d3ee6cddd`, playwright not installed: 19378 passed, 618 skipped, 31 xfailed in 13 min 54 s. Three
  tests are new, and all three pass.

  *Not generalised.* `test_gui_agent_browser.py`'s Stop test repeats its fit until a click lands, so
  a slow look costs it time and no answer. The other waits in the GUI's tests are for a state that
  stays once reached. One more gap is left alone:
  the recorder removes a request to stop about 10 ms before it writes who asked, so a look between the
  two reads `running` once more (seen in a probe).

  *Review* (`/code-review high --fix`): three findings, all fixed, each against this session's own
  change. A series stopped on a full disk was left at `running`. A second request to stop, made
  while the answer was being written, was recorded as who stopped it. One changed browser test
  counted steps before the window had read the last. The first two have tests in
  `tests/test_telemetry.py`.

  *Next:* unchanged. Windows' words in the three `test_gui_in_use_browser.py` cases, then the two
  icon rows, which need a visual call. The WP itself still waits on Mike's TOPAS run (PR #2347).

- **2026-12-22** (ghostshift runner, PR #2480) — A browser test said a run made in the window left
  no step to undo. The run does leave its steps, and ⌘Z takes them back: the test looked before
  the run had begun. A person could meet a gap beside it, on any platform, by pressing ⌘Z within a
  tenth of a second of Refine. The window then stepped the model back while the run was on its
  way, and the run started from the older model with nothing said. That press now does nothing,
  as during a run.

  *Done.* `test_undo_takes_a_run_made_in_the_page_back_in_one_step` waits for the answer to
  `POST /api/run` (`tests/test_gui_inventory_browser.py:_run_answered`). It waited for the
  button's "Refining…", which the page draws from the press (`next/Frame.svelte:starting`), and
  then for an idle server. The siblings of that wait are fixed too: the Console's exported script
  (an Apply had already moved the head it polled) and "the next run need not wait for the words".
  `next/Frame.svelte:undoWindow` drops ⌘Z and ⇧⌘Z from the press on (`refining`, and `asking` for
  the runs that start in `starting` alone, which are the Report tab's Apply and the series').

  *Measured* (Windows 11, Ryzen 3900X, Python 3.12, `[dev]` venv). The failure reproduced alone,
  1 of 1. A probe of the page then found the cause: in 8 of 8 presses the state route said idle
  when the button already said "Refining…". In the same 8 the run wrote 5 nodes, ⌘Z reached the
  start, and ⇧⌘Z the end. The run's request was answered in 14 to 84 ms on models of 2 to 62
  atoms. With it held for 400 ms, ⌘Z checked out the parent under the run in 3 of 3 tries. After the fix the undo
  file passed 5 of 5 runs. The fast suite on this branch with main merged (`2b8410c57`): 19368 passed, 624 skipped, 31 xfailed in 14 min 25 s, playwright not installed, so every browser file skips, as in CI. The one pytest added is in such a file and moves neither count. vitest: 1255 passed, one of them new. Browser files run alone, before the merge: inventory and layout 63 passed; Console, Refine, bottom panel, agent and in-use 54 passed, 5 failed, the five in § Inherited.

  *Settled by Claude under STYLE.md interaction rule 10 and the guard an Apply has; the blind
  check picked the same:* the press is dropped. The alternatives were to leave it, to
  remember it and undo the run at its end, or to read it as Stop. Also settled, and picked alike:
  the test waits for the route's answer, where `_wait_refining` needs a Stop button that a short
  run may never enable.

  *Review.* `/code-review high` returned no finding, but said it could not get the diff itself, so
  it counts for little. The author read the diff again.

  *Not done.* The seven other Windows failures do not share this cause (§ Inherited says what each
  shows). A click on Make current in the same interval is recorded there, read in the code only.

  *Next:* Windows' words in the three `test_gui_in_use_browser.py` cases, which need no visual
  call; then the two icon rows, which do. The WP itself still waits on Mike's TOPAS run
  (asked on PR #2347).

- **2026-12-20** (ghostshift close-batch, PR #2427) — The Status line caught up with two
  merges. It was dated 2026-12-18 and written on the swap's own branch, so it called the swap
  built and did not name the round-3 shell fixes. The swap (PR #2369) merged on 2026-12-19 as
  `2af36909e`, and the shell fixes (PR #2371) on 2026-12-18 as `f44c06348`. Both are recorded
  in their entries below. The line now says every task but one has landed. The open one is
  Mike's run of the TOPAS transparency line in TOPAS. Nothing else in the WP moved.
  *Next:* Mike's TOPAS run (asked on PR #2347); then the maintainer closes the WP.

- **2026-12-18, round-3 review fixes (shell)** — four of Yue's round-3 notes (screens 2, 7, 30
  and 47 of the round-3 page), each quoted in a checklist item above. PR #2371 carries it.

  *Built, per note.*
  - **2, New project.** The dashed box is the file control itself, as the prototype draws
    it. The button inside it went. The footer's "Choose a pattern file." is hidden while the
    box asks, and Create's hover gives the reason. The answer to his question: the Name and
    Where fields did **not** match. They were the browser's own box, square, in mono, shorter
    than the Browse… beside them. Every text field in New project, and Name and Where in the
    export and Save a copy dialogs, now take one drawing, the class `textfield` in
    `next/next.css`: the Parameters filter box's rule and radius, a button's height. Name and
    Where take the words' face, as the prototype sets them.
  - **7, Background.** What "×1" meant: the band is drawn at 3 esd, and ×5 and ×20
    multiplied it to 15 and 60 esd, so a band thinner than the curve's line can be seen. The
    title already followed the multiplier. The answer to "Can the user adjust the ESD?": yes,
    among those three widths, and no other. `Band` now reads `±3`, `±15` and `±60` `esd`, so
    the control and the title say the same number. No new control was added.
  - **30, Plan menu.** A rule stands above every group's heading after the first, and the
    heading is set out to the tick's column, left of the labels. Weight and the muted ink stay.
    **History.** The rails sit 10 px further in (`--rail-in`), so the current node's ring is
    8 px clear of the picked row's 3 px bar.
  - **47, export dialog.** The Program choice is as wide as its words. The heading is
    `Cannot be exported:`, his proposal. A setting the file leaves out wholly is its name
    alone, and those come first in their group. One stated in part follows, with
    `partly: …` beside it in the muted ink rather than at the far edge. Group names take the
    muted ink, settings the ink, the heading the heading weight.

  *Settled under `gui/STYLE.md`.* The dialog field's values (the filter box's strong rule,
  the button radius and height, the panel ground). The rail gap, at the spacing step `--s3`
  past the bar. The New project box's hover ground and keyboard focus ring, the page's own.

  *Visual choices for Yue's next look, each with the alternative rejected.*
  - Plan menu: a rule plus a set-out heading. Rejected: a tinted band behind each heading,
    which reads as a hovered row.
  - Band: the choices name the half-width (`±3 ±15 ±60 esd`). Rejected: keep `×1 ×5 ×20` and
    write both in the title ("±15 esd, drawn ×5"), which is more words to say one number.
  - Export list: a wholly lost setting stands alone under the heading, and comes first.
    Rejected: `cannot be exported` on every line, which repeats the heading down the list.
  - Export list: `partly: …` sits beside its setting. Rejected: the right-hand column it had,
    which put the detail far from its name.
  - New project: the footer line is hidden while the box asks. Rejected: rewording it, which
    still says the same thing twice.

  *Questions left.*
  1. Four dialogs still draw their own fields: Plan settings (`.grid input`, a smaller box
     on the page ground), the instrument dialog (`.fld input`, the control radius), the space
     group search (`.row input`) and the folder browser (`.nav input`). Should they take
     `textfield` too? Each is a class and a deleted rule, and each dialog's rows grow a little.
     The code review found that a rule applied to every dialog gave these a mix of two
     drawings, so the class is opt-in.
     *Settled 2026-12-18 by Claude in the swap's PR #2369*: yes, every one of them, and the
     small forms too (the checklist item above).
  2. The STYLE rule on findings lists said each line names the thing **and its state**. A
     wholly lost setting now names the thing alone, since the heading states it. The rule is
     marked amended 2026-12-18 and waits on Yue.

  *Gates* (`[dev]` venv, darwin arm64). vitest 1358 passed; every GUI browser file 137
  passed on this branch's build; the new browser file's 5 tests fail on main's dist. Fast
  suite 19007 passed, 565 skipped, 7 failed: browser rows reading main's committed dist,
  which this PR leaves alone. The review's one finding is fixed (an opt-in field class).
  *Next:* Yue reviews the five visual choices on the next page; then question 1 above.

- **2026-12-18, round-3 review fixes (model)** — Yue's round-3 notes on screens 8, 25, 29,
  48, 50 and 54 of the third review page (yue-here/rietx-review, `2378/round-3/` at
  adfa4d924), each quoted in a checklist item above. PR #2370 carries this work.
  The Structure graph's key no longer reads its polyhedra as a species. The U^ij unit
  stands centred on the matrix. The space-group list heads its columns. The User
  variables band has its link. The formula name list is no wider than its contents. A
  sum of two parameters already worked as a formula, and the hint now shows one. Two
  questions are left for Yue, at the end of this entry.

  *Built.*
  (8) The Structure graph's colour key: the polyhedra follow a rule in the strong line,
  and `Polyhedra` is a box with the word beside it. The species stay switches as before.
  (25) The U^ij matrix's `Å²` is one cell spanning its three rows. It sits within half a
  pixel of the matrix's middle (measured on fluorapatite's CA1, 2026-12-18).
  (29) The Change space group list heads its columns: `No.`, `Symbol` and
  `Crystal system`, muted as the atom table's heads are. The heads stay in view while it
  scrolls. A setting is a muted word after its symbol. Only 80 of gemmi's 564 settings
  carry one, so the old fourth column stood empty for most rows. The list sits on the
  dialog's ground between two rules. Before, it was a bordered white box inside the
  dialog's box.
  (48) The formula hint shows a sum, `(CA1.biso + CA2.biso)/2`, where the phase has two
  other atoms. A bare atom label is refused: "CA1 is an atom. Name one of its values, such
  as CA1.occ." The field named is the edited value's own where that is an atom's occupancy
  or Biso, else `occ`. Before, `CA1` read as an unknown user variable and offered
  `Create CA1`. The manual's example list shows the sum, at no extra length, and
  `gui-power.md` names the refusal.
  (50) The links row under the filter ends with `User variables` while the band shows
  only its Add line, as it did once a variable existed.
  (54) The value popover takes the width its whole name list needs, up to the 50em it
  had. Zero-height sizer rows hold every name, so typing never resizes it. The value
  column follows the words' column with no slack. On the two-phase example the popover
  is 42.4em (was 50em). Fluorapatite's still asks 48.9em, because its longest name is
  `instrument.geometry.sample_displacement`.

  *Answers to Yue's questions.*
  Item 25: each U^ij element the site lets move is its own parameter
  (`phases.i.atoms.j.adp.k`, one per independent direction), so the package refines them
  separately. The page has two toggles. The box left of the bracket frees or fixes the
  whole tensor, and shows a dash when only some are free. The matrix's `⋯`, or a
  right-click on it, lists `Refine U₁₁` and the rest as checkboxes, one per independent
  direction. An element the symmetry ties to another (`= U₁₁`) moves with it. GSAS-II
  has one U flag per atom. FullProf and TOPAS take a code or a name per element. So the
  box covers the usual case and the menu the rare one. No toggle is added.
  Item 48: yes, for a sum. `= CA1.occ + CA2.occ` already works. Any formula linear in
  its names, k + Σ c·name, is a tie to those parameters. A formula that is not linear,
  such as `CA1.occ * CA2.occ`, may name user variables only (ruled 2026-11-07). Its
  refusal offers `Make CA1.occ a user variable`. A bare `CA1` names no single value. The
  name list offers `CA1.occ` and `CA1.biso` as you type it, and `Enter` inserts the
  highlighted one. Typed past the list, it is now refused by name.

  *Review.* `/code-review high --fix` over this branch found two defects, both fixed. A
  space-group row walked to with ↑ landed under the sticky heads, 28 px hidden. The
  list's scroll padding now clears them, and the browser walk presses the keys. A
  case-folded match refused a new variable such as `b` in LaB6. Only a label in its own
  case is refused now.

  *Measured* (local, macOS arm64, `[dev]` plus playwright 1.66 with the cached chromium,
  another runner's suite on the machine at times). The fast selection: 19 015 passed, 559
  skipped, 31 xfailed. No pytest test was added: the new checks extend existing ones. vitest:
  1363 passed in 88 files, six of them new. Every `tests/*_browser.py` file: 261 passed.

  *Settled under the style guide and design Rule 1.*
  The polyhedra switch is the Checkbox register ("anything else is on"). The rule is
  `--line-strong`, the bracket's line. The space-group heads take the atom table's head
  drawing. The bare label is refused, never read as the edited value's own field, because
  Rule 1 surfaces an input that leaves a choice open.

  *Rejected alternatives (Yue reviews items 8 and 29 on the next page).*
  Item 8: the polyhedra on a second line under the species. Rejected: a key line costs
  graph height, and the rule separates them on one line. Item 29: the heads over the old
  bordered box. Rejected: a box inside the dialog's box is the pattern Yue questioned on
  screen 2. Item 54: the value moved next to the name. Rejected: a short name would still
  stand far from its value, since the name column is as wide as the longest name.

  *Questions for Yue.*
  1. Item 54: should the name list write an instrument value by the shorter name the
     reader already takes, `geometry.sample_displacement` for
     `instrument.geometry.sample_displacement`? Fluorapatite's popover would fall from
     48.9em to about 42em. It changes the names a person sees and types, so it is yours.
  2. Item 48: should a bare label mean the edited value's own field, so `= 1 - CA1` in
     CA2's occupancy reads `1 - CA1.occ`? Not built, since Rule 1 surfaces the choice.

  *Next.* Yue reviews screens 8, 25, 29 and 54 on the next review page, and answers the
  two questions. The swap's pull request merges this one after it lands.

- **2026-12-18, plan menu** — Yue's three rulings of 2026-12-18, each quoted in a checklist
  item above. The Plan menu's built-in plans now come in order of use: general-purpose,
  then lab, then series, then magnetic. A plan the open project cannot use is greyed. Its
  hover says why, and a click refuses it with the same words. On fap every lab plan stays
  live. On nac, a synchrotron capillary, only `lab_bragg_brentano` of the lab plans greys,
  for its stated capillary (amended under Yue's "only when certain", below). Both grey the
  series plan and the two magnetic plans. Yue confirmed greying over hiding the same day: "dim
  unavailable items".
  PR #2368 carries this work.

  *Built.* (1) The headings read `Saved plans` and `Built-in plans`, in the style #2363 set.
  (2) `GET /api/plans` lists the presets in the menu's order. Each row adds `group` and
  `unavailable`, a reason or `null` (`rietx/gui/plan_menu.py`). (3) The menu greys a row with
  a reason. The row stays focusable (`aria-disabled`, WAI-ARIA's menu pattern), and a click
  puts the reason in the panel's refusal line and stores nothing. The menu asks the route
  again each time it opens, since staging a series moves no node. (4) The manual's plan menu
  moved from `gui-guide.md` to `gui-menus.md` § The plan menu, with a table of what greys
  each plan. `gui-guide.md` fell from 48 328 to 47 739 characters. The old text said a
  preset for another mode is greyed. It only gains a `Not for` tooltip, and the page now
  says so. (5) The two record-only rulings are ticked items above.

  *Where the group lives.* No field of `PLAN_INFO` separates the groups: `modes` does not,
  and the titles are prose. So the group is data, `plan_menu.PLAN_GROUPS`, keyed by preset
  name and held equal to `PLAN_PRESETS` by a pytest. It sits in the GUI server rather than
  in `PLAN_INFO`, so `capabilities()` and its meta-tests do not move. It sits in Python
  rather than TypeScript because the applicability tests read the model and the package's
  anode table, and one table then carries both facts.
  *Amended 2026-12-24.* The order within a group was by internal name, so WP-2358's rename of
  `lab_calibrate` moved the calibration above `lab_bragg_brentano`. `PLAN_GROUPS` now lists the
  presets in the menu's order, and the menu is back as it was.

  *What decides each preset.*

  | Group | Presets | Greyed when |
  |---|---|---|
  | general | `mccusker_default`, `mccusker_structural`, `pawley_default`, `profile_only` | never |
  | lab | `lab_bragg_brentano`, `lab_calibrate`, `lab_sample_refine` | a neutron source (CW or TOF). Any X-ray source keeps them, whatever its wavelength. *Amended 2026-12-18* under Yue's "only when certain": the first build also greyed one X-ray line that `background.identify_anode` matches to no tabulated Kα1 |
  | lab | `lab_bragg_brentano` only | also a geometry stated as `debye_scherrer` or `flat_plate_transmission`; `unstated` is no evidence |
  | series | `series_sample_refine` | fewer than two patterns staged under Series, the count the Series panel needs to run |
  | magnetic | `magnetic_structural`, `magnetic_width` | no atom with `moment` set |

  A mode mismatch still greys nothing. `resolve_plan` runs `mccusker_default` as
  `profile_only` or `pawley_default` in the other modes, so "not for this mode" is not
  "cannot use". Its tooltip keeps the `Not for <mode>` prefix.

  *Measured.* fap greys `series_sample_refine`, `magnetic_structural`, `magnetic_width`.
  nac greys those and `lab_bragg_brentano`, with "For a Bragg-Brentano flat plate. This
  project's geometry is a Debye-Scherrer capillary." (After the amendment below; the first
  build greyed all three lab plans on nac.) Read off both examples by
  `tests/test_gui_plan_menu_browser.py`, with real clicks in chromium. Tab reaches a greyed
  row. A mouse click on one shows its reason and leaves `GET /api/plan` unchanged.
  Playwright's own `click()` waits for an `aria-disabled` element to become enabled, so the
  test clicks the row's centre with the mouse.

  *Settled under rules and practice.* (i) Refuse a greyed plan rather than allow it with a
  warning: `gui/STYLE.md` is silent, and the brief said refuse where it is. (ii) A greyed row
  draws as a disabled one does, the muted ink at 0.45 opacity (`app.css`'s
  `button:disabled`), so the menu has one grey. The first build had muted ink alone, which
  read darker than `Revert to`. (iii) A greyed row stays focusable, from WAI-ARIA's menu
  pattern. (iv) The preset the project holds is never greyed, refused or hidden, edited or
  not, since the project already uses it. (v) The
  reason is two short sentences: what the plan is for, then what the project has.
  (vi) `gui/STYLE.md` § Components gains the greying rule, marked as waiting on Yue.

  *Questions for the maintainer.* (1) Grey or hide: answered, "dim unavailable items"
  (Yue, 2026-12-18). (2) The lab test calls any single X-ray wavelength that is no tabulated
  Kα1 a synchrotron. A Ga or In metal-jet tube, or a W tube, reads the same and is refused.
  Acceptable, or should those plans grey without refusing? (3) `lab_sample_refine` and
  `lab_calibrate` are sound on a synchrotron with a calibrated instrument. Greying them there
  follows your "lab only" grouping. Confirm. *Questions 2 and 3 answered* (Yue,
  2026-12-18): "only when certain". A plan greys only when the package is certain it does
  not apply. So the lab plans grey for a neutron source (CW or TOF), and would for a source
  the project states is synchrotron, but the schema has no such statement. A single X-ray
  wavelength greys nothing. `lab_calibrate` and `lab_sample_refine` never grey for an X-ray
  source. `lab_bragg_brentano` keeps its geometry test. Built in the same PR:
  `plan_menu._not_a_tube` tests the source kind alone, and `identify_anode` is no longer
  read. nac now greys `lab_bragg_brentano`, the series plan and the two magnetic plans. (4) The series plan greys until two patterns are
  staged. A person who chooses the plan before staging the files meets the refusal. Keep, or
  leave the series plan live? (5) The groups have no separator or subheading between them.
  Add one?

  *Gates.* Run on macOS arm64, Python 3.12, in the worktree's `[dev]` venv with playwright
  installed, on main merged in, a local dist built and `RIETX_STALE_DIST=skip`. Load average
  about 26, with another session's suite running. Fast suite: 18990 passed, 559 skipped, 31
  xfailed, 3 failed. The two `test_the_file_menu_moves_nothing` rows were the stale test
  fixed after the run; both pass alone. `test_gui_inventory_browser.py`'s keys row passed
  alone (2 passed with its plan row). The added tests cost 10.5 s on that run, 7.4 s of it
  the browser file's two cases. vitest: 87 files, 1356 tests passed. svelte-check: 0 errors,
  0 warnings. ruff clean. vale over the manual and tutorials: 0 errors. `tests.reader_output`:
  unchanged. *Generality*: not dispatched. `gui/plan_menu.py` moves no fitted value, verdict
  or file read. It greys a menu row, and `gui/` is outside the audit's walk beyond its import
  and symmetry files. The one judgement in it, the single-wavelength lab test, is question 2.

  *Review.* `/code-review high --fix origin/main..HEAD` found two. (1) Fixed: the preset
  the project holds could show greyed, and a click back to it after an edit was refused.
  (2) Declined, and carried as question 3: the two-step lab plans are sound on a synchrotron
  standard, so greying them there is a call on the grouping Yue ruled.

  *Also fixed.* `tests/test_gui_layout_browser.py::test_the_file_menu_moves_nothing` had
  gone stale on main, and CI runs no browser test. The File menu gained `Show in Finder`
  (its words follow the platform), and #2347 folded the four program rows into
  `For another program…`. The test now pins the menu as built. No other browser test or
  vitest names an old program row; `lib/filemenu.test.ts` names the programs only as the
  dialog's list.

  Next: Yue answers questions 2 to 5. Each answer is one line or one predicate in
  `rietx/gui/plan_menu.py` or `next/plan.ts`.

- **2026-12-18, the swap** — `rietx gui` now opens the rebuilt page at `/`, and it is the
  only page. The first page, its nineteen panels and the `--new` flag are deleted, and `/next`
  answers 404. The manual's fifteen screenshots are retaken from `/` in both themes, as
  lossless WebP: the same pixels as before in 40 % fewer bytes. Nothing a user did on the old
  page is lost, since every inventory row has a home on the new one (row 13 of the
  milestone). PR #2369 waits on the maintainer's third review page, and on #2368 and WP-2382
  merging into it.
  *Done*: deleted `gui/src/App.svelte`, `App.test.ts`, `main.ts`, the old `gui/index.html`,
  19 panels (`Exports.test.ts` with them), and `lib/seriesChart.ts` and `lib/tabs.ts`, which
  only those panels imported (import closure re-measured on this tree). `gui/next.html` moved
  onto `gui/index.html`. `vite.config.ts` builds one pass into `app.js`, `app.css` and named
  chunks. `server.py` serves `/` and `/index.html` only; `NEXT_PAGES` and `--new` are gone.
  Settled by Claude under this WP's "Nobody outside the project bookmarks it": `/next` goes
  with no redirect. The recovery copy's Model arm was client-only (`lib/recovery.ts`; the
  server's `recovery.py` stores the client's open dict), so the client drops it on read and an
  old copy holding only that arm reads as none. The tests moved as § The tests that move
  lists: the layout test's 20 old-page cases and the terms-box case are cut; `test_gui_browser`
  reads the Pattern graph's inks; `test_structure3d_browser` opens the Structure graph tab;
  the peaks test is folded into `next/Candidates.test.ts` and the layout test's Judge step;
  every other browser test, `test_gui_panel_width_browser` from #2366 included, opens `/`.
  `test_gui_palette`'s theme test now holds the Settings tab's three choices equal to
  `viz/theme.THEME_CHOICES`. `gui/CLAUDE.md` lost 14 lines on deleted files, and every
  section header now names its `next/` file. Screenshots: the ruling and measurement are in
  the screenshot item above; `make_screenshots.py` gains `SUFFIX`, which
  `test_gui_manual.py` reads.
  *Measured*: the 30 shots total 2.84 MB as palette PNG and 1.74 MB as WebP (`du`).
  `[dev]` + playwright venv, CPython 3.12 arm64, macOS, on this branch with main at
  0b672009b merged: vitest 84 files, 1123 passed; svelte-check 0 errors, 0 warnings, 514
  files; every `tests/*_browser.py` under `-n 4`: 221 passed, 2 skipped, before main's merge,
  and the 8 cases of `test_gui_panel_width_browser.py` passed at `/` after it; fast
  selection (through the shared lock, beside the review drivers) 18 955 passed, 559 skipped, 31 xfailed, none failed; ruff clean; Vale 0 errors; `tests.reader_output` unchanged.
  *Review*: `/code-review high --fix` found two. Fixed: the screenshot checks read every
  file in the folder, so Finder's `.DS_Store` failed them; they skip dotfiles now. Declined:
  "the committed dist is the old page". That is this repository's rule: a branch carries no
  dist, and CI's bot rebuilds it on main after the merge.
  *Not done*: about 60 exports in kept `lib/` modules are now read only by their own tests
  (for example `resize.ts`'s `MODEL_MIN`, `modelThreshold`, `seriesCompact`, `fitColumns`,
  `model.ts`'s `PROFILE_ROWS`). `app.css` keeps rules only the old page used. Both are
  dead-code follow-ups with no behaviour, left so this PR deletes files and does not edit
  kept ones. `gui/STYLE.md` lines 66 and 67 still say "Today's" of two `app.css` rules that
  still exist; left as they are true. `gui/src/next/` keeps its name, so the in-flight PRs
  touching it still merge.
  *For the maintainer*: one question, on the third review page (https://github.com/yue-here/rietx-review/blob/adfa4d9249cff8e96eff3f58cb7f1cffb0bf995b/2378/round-3/README.md): do these
  screens clear the swap?
  Next: merge #2368 and the WP-2382 branch into this one as each lands, re-run the browser
  tests, and mark the PR ready once both are in and the maintainer has approved.

  *Second runner, 2026-12-18 (afternoon).* Main's #2364, #2366, #2368 and #2370 merged in,
  then #2371. Two conflicts, both mechanical. The WP file kept both sides, with the swap's
  item ticked. The layout test's old-page cases that main and #2371 edited stay deleted with
  the old page, and so does `App.test.ts`, which #2371 also edited; its New project checks
  live on in #2371's browser test. Two new browser tests opened `/next` and now open `/`.
  *Built.* (1) Every dialog's text field takes #2371's `textfield` drawing: Plan settings,
  the instrument dialog, the space-group search, the folder browser, and the small form
  behind Rename…, Change species…, Add atom… and Save as new plan. Each dialog's own drawing
  rule went. Settled by Claude under Yue's round-3 note 2 and Rule 5's convention test; the
  checklist item above quotes it, and `gui/STYLE.md`'s Dialog field row lists the dialogs. The
  small form's widths add the box's padding back, so its text room stays 16ch and 7ch.
  (2) Photographing the folder browser found its Use this directory button wrapping onto two
  lines beside a long path, cut by its own height. It no longer shrinks or wraps; the path
  wraps. (3) The manual's 30 screenshots were retaken at `/`; 12 changed (Background,
  Structure, Parameters, first fit, both History views, each light and dark). Each was looked
  at. Together they are 1.7 MB, as before.
  *Round-4 review page*:
  https://github.com/yue-here/rietx-review/blob/9e56e067098b717255bb619ae917fbed8e8cd46e/2378/round-4/README.md
  It shows the 21 screens changed since round 3, light and dark, beside their round-3
  pictures, with each note quoted.
  *Seen, not fixed*: at 1440 × 900 the Background graph's title is now cut, "Background (±3
  e…". The Type choice gained Manual (#2364) and the Band choice gained `esd` (#2371), which
  widened its row. The fix is a layout choice, so it is on the review page for Yue.
  *Gates* (`[dev]` + playwright 1.66 venv, CPython 3.12 arm64, macOS; the GUI built from
  source): vitest 86 files, 1146 passed; svelte-check 0 errors, 0 warnings,
  516 files; every `tests/*_browser.py` under `-n 4`: 231 passed, 1 failed, the polyhedra
  test; after it took #2370's checkbox its file passed alone, 8 of 8; fast selection through the shared
  lock 19 023 passed, 563 skipped, 31 xfailed, 1 failed: the inventory walk's `keys` row
  timed out at 5 s waiting for a dialog under `-n auto`, and passes alone and under `-n 4`;
  ruff clean; Vale 0 errors; `tests.reader_output` unchanged.
  The merged tree's browser run found one semantic conflict: the swap had moved the
  polyhedra test onto the Structure graph, and #2370 then made Polyhedra a checkbox. Fixed.
  *For Yue*, on the round-4 page: do these screens clear the swap; may `gui/STYLE.md`'s
  findings-list rule be amended so a wholly lost setting shows its name alone under
  "Cannot be exported:"; should the formula name list show an instrument value by its short
  accepted name.
  Next: Yue answers the round-4 page. The PR merges on his approval; it is ready for CI now.

  *Third runner, 2026-12-18 (evening), round 4b.* Yue's round-4 notes and his "go on all"
  are quoted in the checklist above, under "Round-4 review fixes" and the two items after
  it. *Built*, each with a vitest and a real-click browser check that failed on the
  previous build: (1) the Background graph has no title, and its band reads
  `Band ± 3 15 60 esd`; (2) Choose a folder lists each folder as a row, not an outlined
  button; (3) an `Atoms` box heads the structure key's species and hides every ball or
  ellipsoid, leaving bonds and polyhedra; (4) the formula name list writes an instrument
  value by its short name, and fluorapatite's popover measures 42.4em at 1440 × 900, down
  from 48.9em. The manual's Background and Structure screenshots were retaken and looked
  at; only those two pairs are committed. `gui/STYLE.md` carries the
  graph-title amendment, the folder row, the atoms switch and the findings-list approval.
  *Round 4b review page*:
  https://github.com/yue-here/rietx-review/blob/d6bb4efd637f98771839e88c4fe4ac1fe9c0b2cb/2378/round-4/README.md#round-4b-the-fixes-for-your-round-4-notes
  *Settled by Claude* (under `gui/STYLE.md`, the prototype and Rule 5's convention test):
  the ± kept once rather than dropped, so the numbers read as half-widths without a
  hover; "Preview" alone for the background preview, since the tab names the graph; the
  folder row copies the Recent list's padding, radius and hover ground; the `Atoms` box
  heads the species, mirroring `Polyhedra`, rather than standing beside the `Polyhedra`
  box; the species switches stay live with the atoms off, since they still hide that
  species' bonds. Each is on the round-4b page.
  *Gates* (`[dev]` + playwright 1.66 venv, CPython 3.12 arm64, macOS; the GUI built from
  source): vitest 86 files, 1150 passed; svelte-check 0 errors, 0 warnings,
  516 files; every `tests/*_browser.py` under `-n 4`: 235 passed; `test_gui_manual`,
  `test_manual`, `test_gui_dist` and `test_docs_consistency` 152 passed, 1 skipped; ruff
  clean; Vale 0 errors; `tests.reader_output` unchanged. All on the tree merged with main
  at f47e857ba. The merge kept the swap's side of four conflicts: `App.test.ts` stays
  deleted, and three old-page browser tests stay gone. WP-2385's Windows fix for a
  copied line's `\r\n` was carried into the kept Copy data check.
  *Seen, not fixed*: main's `gui/scripts/vendor.py` now passes `newline=` to
  `Path.write_text`, which Python 3.9 lacks, so `npm run build` fails where `python3` is
  this Mac's 3.9.6. It builds with the venv first on `PATH`. WP-2385 owns that script.
  Next: Yue looks at round 4b. The PR then merges on his approval.
- **2026-12-18, panel width** — The model panel now opens at the width the project's atom
  table needs. This answers the U^ij overflow item above. PR #2366 carries this work.

  *The answer and the decision.* The "review fixes" entry below offered three options: (A)
  open the panel at the atom table's width, (B) keep 785 px and scroll, (C) fewer U^ij
  digits. Yue, 2026-12-18: "uij is going to be quite rare, factor that in and make your
  decision." The ghostshift lead decided, under that instruction: open the panel at the
  width this project's atom table needs as it opens, never narrower than today's 785 px
  default. A U^ij block counts only when an atom in the project has one. Settled by Claude
  under Yue's 2026-12-18 instruction. It differs from the prototype in one way. The
  prototype measures with every section open, so a project with no anisotropic atom would
  pay for a matrix it never draws. Here the table is measured as it draws.

  *Built.* `next/Params.svelte` measures each atom table as the structure lands. It lays the
  table out once at `max-content`, reads its width against its box, and puts it back in the
  same task, so nothing is painted in between. It reports the widest table's excess and
  the head it loaded at (`onatomwidth`). `next/Frame.svelte` adds the panel's own chrome
  and opens the panel there, through `lib/workflows.ts:panelWidth`, which now takes the
  table's need. That function already floors at 785 px and leaves the graphs their
  density's floor. One report is taken per project read. A later table change, such as
  ticking Anisotropic ADPs or a fit's esds, scrolls sideways and moves no layout, under
  the 2026-11-07 rule that a click never moves a region. A width kept in the project's
  `ui` (`side_width`) wins. Double-clicking the sash returns to the measured width.

  *No visible jump.* Each painted frame was recorded from before the page's first script.
  The first version reported after the Wyckoff letters loaded, so the table drew at 785 px
  for a frame or two and then the panel widened. The report now goes as the structure
  lands. The panel takes its width in the frame the table first draws in. The one move
  left is from 785 px with the table still loading to the measured width; the graphs have
  not drawn yet at that point. A report at head null, from Parameters' load at mount, is
  taken for the page's first project, since the shell has no head yet then.

  *Measured.* Fluorapatite example at first open, 1440 × 900, chromium, no fit. The model
  panel's width, and what the graphs give up against 785 px (they had 655 px):

  | density | plain | with CA1 anisotropic |
  |---|---|---|
  | Reading | 824 px, −39 | 827 px, −42 |
  | Default | 793 px, −8 | 795 px, −10 |
  | Compact | 785 px, 0 | 785 px, 0 |

  The Biso column's ink now sits 12 px inside its box in every cell: that is the last
  column's own padding. Before, it was cut by 26 px (plain) and 29 px (anisotropic) at
  Reading. At Default the ink fitted, but the table was 7 px wider than its box, so it
  scrolled sideways by its padding. That is why Default now costs 8 px. After a fit the
  esds shorten the coordinates: reopened after the default fit, plain fap opens at 815 px
  at Reading and 785 px at Default. The graphs' floors (398, 382 and 366 px) are far from
  binding at 1440.

  *Test.* `tests/test_gui_panel_width_browser.py` opens fap plain and with CA1 anisotropic,
  at each density, and reads the Biso column's ink against its box and the panel. It checks
  the graphs keep their floor, and that no painted frame shows the table at a second width.
  A real drag on the sash, a reload, and the dragged width opens; a double-click returns to
  the measured one. A second project opened from File › Open recent draws its table at one
  width. Without the fix three of the first seven fail: both Reading rows and the
  dragged-width row. `lib/workflows.test.ts` covers `panelWidth`'s clamp.

  *Review.* `/code-review high` over this branch found two things. (1) Opening a second
  project from the File menu, its table drew at 785 px for a frame and the panel then
  widened. The reviewer's cause was a stale head in the run frame. The measured cause was
  different: the server's next run frame reloads Parameters on the new project during the
  open's first await, before the shell reads the project, and the measuring window was
  still shut. The shell now opens it at the start of the open (`next/Frame.svelte:aimAt`).
  The switch test failed three runs of three without it, drawing `[785, 824]`. The
  reviewer's own patch, which rewrote the run frame's head on open, did not change that
  test's result and was not kept. After main was merged the same test failed once more,
  under a load average near 28, again `[785, 824]`. Under load the server's frame for the
  new project can arrive before the open's own answer. The window now opens before the
  request goes (`next/Frame.svelte:expectOpen`), taking any report until the answer
  names the head, and a refused open shuts it. Two runs of the switch test beside three
  other browser files under `-n 6`, at load 23 to 27, then passed 28 of 28. The race
  that failed could not be made to fail on demand, so this part has no test that fails
  without it. (2) A hidden Parameters tab at open measures nothing.
  Declined: measuring on first show would widen the panel on a tab click (Settled (3)).

  *Settled.* (1) The need is the table's own box, its last column's 12 px padding included,
  never the ink alone. The ink fits at Default with 5 px to spare, but the box scrolled.
  (2) Measured once per project read, never again on a density change in Settings. A
  density change keeps the open width, as it keeps a dragged one. (3) A hidden Parameters
  tab at open (a recovered Interactive draft, a workflow's steps) measures nothing; the
  panel opens at 785 px or the workflow's own width.

  *Not generalised.* The Peaks and indexing workflow keeps its declared 952 px rather than a
  measured candidate table.

  *Gates*, on this branch at main of 2026-12-18 (`15546d473`), `.venv` CPython 3.12 arm64,
  macOS, `[dev]` plus playwright. Fast selection: 18 940 passed, 1 failed, 559 skipped,
  31 xfailed. The failure, `test_gui_style_guide`'s ban on a restated size, was this
  branch's `785 px` in `gui/STYLE.md`, now named by its constant. That file and
  `test_docs_consistency.py` then passed alone, 64 passed and 1 skipped. The load
  average was 4 to 5 with other sessions' shells live. The eight added tests run 32 s
  locally in one run, and skip in CI, which installs no playwright. Every
  `tests/*_browser.py` under `-n 4`: 258 passed, before the review fix and the switch
  test; the four files nearest the fix (panel width, switch, undo, recovery) then 17
  passed. vitest 86 files, 1349 passed; svelte-check 0 errors and 0 warnings; ruff
  clean; vale 0 errors; `tests.reader_output` exit 0, unchanged.

  On the tree merged with main of 2026-12-18, `test_gui_layout_browser.py`'s
  `test_the_file_menu_moves_nothing` fails at both widths: its File menu list predates
  main's export-dialog change, and this branch does not touch the File menu. CI runs no
  browser test, so main's own run did not see it.

  Next: the File menu test's list follows the export dialog's menu, in whichever runner
  owns that dialog. The maintainer looks at the opening width on the next review page.

  *Questions for the maintainer.* None.
- **2026-12-17, export dialog terse** — The export dialog for another program now shows
  a short list in place of the writers' sentences, as Yue asked on the review page
  (question 9). Under `Not exported:` each line names a setting and says `not exported`,
  or `partly:` with the closest equivalent in a few words. Lines are grouped under
  Instrument and each phase. A link opens the program's part of a new manual section,
  § What an export keeps (`reference/foreign-writers.md`). The writers' full sentences
  stay in the Python diagnostics and in the Console after an export. PR #2347.
  *Done*: each writer site that names a lost setting also records a short form
  (`export_loss.Loss`: the setting's words, and the equivalent or none). The form is
  recorded only inside `export_loss.collecting()`, which the GUI opens around one write.
  So a Python caller's diagnostics are unchanged, and nothing parses a message. A
  warning without its short form raises `TypeError` at the site. The session groups the
  records (`session._export_lost`) and the preview answers `lost` and `manual` beside
  `notes`. Three writers' notes covered several settings in one sentence (the `.instprm`,
  the `.prm`, the GSAS-II CIF); each now records one line per setting in use.
  *Settled by Claude*: (1) Notes that are exact for the other program leave the dialog:
  `EXPORT_NOT_READ_BACK` (a partial occupancy, dispersion off), a value narrowed to the
  columns, the setting restated in operators, deuterium as D. They are not losses, and
  the heading says `Not exported:`; the manual section names the first two. (2) The
  dialog lists losses no writer reported before: FullProf's background (a flat
  two-point placeholder), and the GSAS `.EXP`'s phase scale, sample broadening, preferred
  orientation and extinction (no histogram). The list would otherwise call them exported.
  (3) The `.prm`'s "geometry" clause gives no line: the geometry kind is not a GSAS
  setting, and the displacement, transparency and absorption it carries get their own
  lines when in use. (4) Past two atoms a line counts them ("of 7 atoms"). (5) A line is
  at most 72 characters, setting and state; the longest on fap, nac and a lossy fap is
  67. (6) Group headings at the dialog's text size, `Not exported:` at weight 600 and the
  groups at normal weight; the state right-aligned, wrapping under a long setting. (7)
  Phases head as `Phase: <name>`, since nac's phase name is a number. (8) The fitted 2θ
  range and the excluded regions are the project's, and only TOPAS's whole input states
  them. For the other three the session names them under a first group, `Pattern`.
  *Strings the dialog shows*: `Export for another program`; `Program`; `TOPAS`,
  `FullProf`, `GSAS-II`, `GSAS`; `Name`; `Where`; `Browse…`; `Also writes <stem><ext>
  beside it.`; `Checking…`; `Not exported:`; `Pattern`; `Instrument`; `Phase: <name>`; each line's
  setting; `not exported`; `partly: <equivalent>`; `Every setting is exported.`;
  `Details in the manual`; `Cancel`; `Export` or `Replace`; a refusal in red.
  *Test*: `test_gui_file_menu.py::test_the_export_dialog_names_settings_in_words` now
  also reads each list line on fap, nac and a lossy fap: no internal name, none over 72
  characters, and a list wherever a writer warns. `test_the_export_dialogs_manual_links_name_headings`
  holds each link to a heading, and `…_names_the_range_and_regions_only_topas_carries`
  the Pattern group. `test_export_loss.py` gains two (recorded only while
  collecting; a warning names itself). `lib/filemenu.test.ts` gains `lostState`.
  *Measured*: real clicks in chromium on scratch copies of fap (`/next`) and nac (`/`),
  temporary state directory: all four programs' lists, a FullProf export, and the
  Replace refusal. No line wraps on `/next`. On `/`, whose dialog sets mono, nac's
  longest line wraps its state under it.
  Fast suite, once, under the serial lock, `[dev]`, macOS arm64, Python 3.12, on the branch
  merged with main `76e8592e3` (before the Pattern group and the review fixes): 18727
  passed, 575 skipped, 31 xfailed, 2 failed. Both failures are `test_gui_dist.py`'s
  stale-dist rows, which CI skips, since the PR carries no dist. After the last commits:
  the file-menu, export, manual and docs files pass; vitest 1331 passed in 86 files;
  svelte-check, ruff and vale clean; `tests.reader_output` unchanged.
  *Review*: `/code-review high --fix` keyed the list's groups by position, since two
  phases may share a name. It also had the TOPAS writer name an absorption rietx infers
  (a thickness, a capillary radius or a transmission plate, with no µR or µt stated).
  Under the default that change would refuse such a file, which the PR's open question
  on the writers' default covers, so the name is given under `strict=False` alone. Two
  findings declined: the GSAS and GSAS-II writers have no `strict` and still refuse an
  anisotropic site in a `.EXP`, a third emission line or a harmonic in an `.instprm`, and
  a transmission geometry. The dialog then shows the refusal in red and no list. Adding
  `strict` to two more public writers is a new API name, so it waits on the open
  question. The `.prm`'s `ZERO` in centidegrees is the PR's open question 3.
  *Questions for Yue*: none new. The open ones on this PR stand (`strict`, the two code
  names, the writers' default). The TOPAS absorption and the GSAS refusals above join
  the default question. *(The TOPAS half was answered on 2026-12-24 in WP-1911, PR #2628: a typed
  radius or thickness is refused at the default, and so is every transmission plate.)*
  Next: Yue reads the list on the review page.

- **2026-12-17, export dialog words** — The export dialog's two lists now name each
  setting in words. Yue's review page showed `phases.0.cell.a` in the list, and one
  note for each cell length. A FullProf line on fluorapatite read "The bound [1, inf] on
  phases.0.cell.a is not written to the .pcr", three times. It now reads "The bound
  [1, inf] on the lattice parameter a, b, c of fluorapatite is not written to the .pcr",
  once. PR #2347.
  *Done*: the words are made in Python, at the writers, since a Python caller reads the
  same messages. `help._setting_words` names a parameter by its `help.py` title. It
  names an atom by its label and a phase by its name, and names one family in one
  phase once. Each diagnostic keeps its dot-paths in `where`. Fixed at the writer:
  `FULLPROF_LIMITS_NOT_WRITTEN` is one row per family, phase, bound and reason;
  `GSAS_EXP_VALUE_NARROWED` and `GSAS_EXP_REFINE_FLAG_MERGED` name their parameters in
  words; `GSAS_PRM_VALUE_NARROWED` names the parameter and the file's own field ("the
  Caglioti W, written as GW"), and its `where` is now dot-paths, not `PRCF GW`. The
  `.prm` and `.instprm` notes lost `debye_scherrer`, `'voigt'`,
  `instrument.profile.box_a`, `tail_extent` and `vary=False`. The FullProf and TOPAS
  geometry notes take `help.py`'s titles, so "Sample transparency" is now "Specimen
  transparency".
  *Test*: `test_gui_file_menu.py::test_the_export_dialog_names_settings_in_words` asks
  the dialog's preview for all four programs on fap, nac and fap with every lossy setting
  switched on. It fails on a dot-path, a snake_case name or `vary`, and on a family in a
  phase named twice under one code. All three cases fail on the previous head.
  *Measured*: real clicks in chromium on scratch copies of fap (`/next`) and nac (`/`),
  temporary state directory: every program's list, an export, and the Replace refusal.
  No list line holds an internal name.
  *Settled by Claude*: a parameter family's words are its `help.py` title, since the
  parameter arm has no `label`. So three cell lengths read "lattice parameter a, b, c",
  not "the cell lengths". The alternative was a new label per family, which would be new
  words on the surface.
  *Left*: a writer's refusal, shown in the dialog's red line, can still spell a dot-path
  (an anisotropic site in a `.EXP`). No example raises one.

- **2026-12-17, export modal** — File › Export now offers another program's input through
  one row and one dialog, as the maintainer ruled on 2026-12-17: "For the exports, my idea
  is that we should have a single export to different format modal. The user can select the
  code that they want to export to, and then they will get context on which things cannot
  be exported. They should then still be allowed to export the file, just without those
  settings (closest equivalent offered)." The dialog lists each setting the chosen
  program's file cannot hold, in the writer's own sentence, and what the file holds
  instead. Export writes the file anyway. The Python writers still refuse by default.
  PR #2347 carries this work.

  *Done.*
  - GUI: `lib/filemenu.ts` keeps the four kinds as `PROGRAMS` and shows one row,
    `FOREIGN_ROW`. `panels/FileMenu.svelte:startForeign` opens the dialog: a segmented
    Program choice, Name and Where, the companion file named, then the list. Picking a
    program posts `POST /api/export/<kind>` with `"preview": true`, which writes into a
    temporary folder and answers only `notes` (`session.py:_export_preview`). A note is now
    `{level, code, message, where}`. Warnings are listed under "What the … file cannot hold",
    infos under "Notes". Export waits for the list. The Console echo gains
    `strict=False, diagnostics=notes`.
  - Python: `write_fullprof_pcr`, `write_topas_inp` and `write_gsas_prm` take
    `strict: bool = True`. `strict=False` needs `diagnostics=[]` and raises without it,
    naming the fix. Two codes: `EXPORT_SETTING_CHANGED` (warning: the other program
    computes a different pattern) and `EXPORT_NOT_READ_BACK` (info: it computes the same
    one, and only rietx's reader refuses the file). Audit rows, help entries, skill rows.
  - FullProf, exact at every `strict`, each measured with fp2k 8.20 as a black box on fap
    (Cu Kα), as max |rietx − s·FullProf| over the largest peak; the floor with nothing
    switched on is 1.33e-3:
    Bragg-Brentano displacement as `SyCos` = −(2s/R)(180/π) (manual eq. 3.37), 1.32e-3,
    where writing it at the identity gave 0.956; transparency as `SySin` = −t(180/π)
    (eq. 3.38), 1.32e-3 against 0.818; polarisation as `Ilo = 3`, `Cthm = 1`,
    `Rpolarz = 1 − K` (eq. 3.26, p. 53, p. 76), 1.75e-3 at K = 0.95 against 4.92e-2, and
    1.66e-3 at K = 0.3 against 2.66e-2; March-Dollase as `Nor = 1`, `Pref1 = r`
    (pp. 54-55, already measured in `test_projects_fullprof_flags.py`). Each derivation
    was checked against rietx's own formula in `tests/test_export_loss.py`.
  - FullProf, approximate under `strict=False`: axial divergence as `S_L`/`D_L` with
    `AsyLim = 180` (p. 69, p. 112), 3.57e-2 at 31.9° 2θ and 1.09e-2 above 40°, where
    leaving it out gave 0.274. Swapping S and D changed nothing; doubling or halving both
    was worse (0.241, 0.184). An exact Voigt as the TCH pseudo-Voigt; an anisotropic site
    as 8π²·U(eq); the first two emission lines.
  - FullProf, the same pattern but not read back (info): a partial occupancy as
    `Occ` = occ·m/M (p. 102); dispersion off as f′ = f″ = 0.
  - FullProf, left out under `strict=False`: harmonics, a zero shift without
    `write_zero_shift`, displacement or transparency off Bragg-Brentano, capillary offsets,
    absorption, surface roughness, extra components, texture, extinction, microstrain, the
    box and the tail.
  - TOPAS: transparency on Bragg-Brentano is now written as
    `th2_offset = -Rad*(t)*Sin(2*Th);`, derived from rietx's −t·sin 2θ and written in the
    form of the measured displacement line, not run in TOPAS. Under `strict=False`: Voigt
    as the TCHZ pseudo-Voigt, a polarisation outside 1/2 to 1 as the nearest `LP_Factor`,
    and the rest of its refusal list left out.
  - GSAS `.prm` under `strict=False`: a third line left out; a zero shift as `ZERO` in
    centidegrees, GSAS-II's reading (`GSASIIfiles.py:251` in 5.8.4 divides by 100).
  - Manual: `reference/foreign-writers.md`, `reference/instrument-files.md`,
    `guides/foreign.md`, `reference/gui-menus.md` and `reference/gui-power.md`.
  *Settled* (each a call a reviewer could make the other way):
  1. The default stays refusing and the lossy mode is a keyword, `strict=False`, read
     only with `diagnostics=[]` (the brief; the package's `diagnostics=` convention).
     Alternative: a separate writer per target.
  2. Two codes, not one code at two levels. `tests/test_audit_table.py` requires one
     level per code and says to split a code whose consequences differ.
  3. What FullProf states exactly is written at every `strict`, since io/CLAUDE.md's rule
     refuses only what the reader refuses, and the reader reads these fields. So a call
     that refused before now writes. Alternative: keep refusing by default.
  4. Axial divergence is approximate, not left out: 3.6 % of the largest peak against
     27 % at the identity. Alternative: leave it out.
  5. The program is a segmented choice (`gui/STYLE.md`'s "one of N modes"), TOPAS first as
     the rows were. Export waits for the list, so no file is written unseen.
  6. The GSAS-II CIF and `.instprm` and the GSAS `.EXP` take no `strict`: what they refuse
     (a non-finite value, a label the format cannot hold) has no closest equivalent, and
     what they drop is already named by their own `*_NOT_WRITTEN` warnings, which the dialog
     lists.
  *Measured* (rietx 1.15.0.dev0, `[dev]`, macOS arm64, Python 3.12):
  `tests/test_gui_file_menu.py` 32 passed; the audit,
  help, skill, FullProf and file-menu files together 570 passed; vitest 1316 passed in 85
  files; svelte-check 0 errors; ruff clean; vale 0 errors; the reader output unchanged.
  The fast suite, once, under the serial lock, on the branch merged with main `8084aae29`
  (before the review fixes): 18711 passed, 575 skipped, 31 xfailed, 5 failed in 16 min 40 s.
  Two were `test_gui_dist.py`'s stale-dist rows, which CI skips since this PR carries no
  dist. Three were this branch's and are fixed: a silence pair for the new warning
  (`tests/silence.py`), `encoding=` in the new tests, and the help-key fixture. After the
  review fixes, the writers', audit and silence files (`-k "fullprof or rhombohedral or
  restate or topas or gsas or export or silence or audit"`, not slow) gave 2154 passed,
  18 skipped, 1 xfailed; `tests/test_export_loss.py` 25 passed.
  Chromium with real clicks on `--scratch` copies, against a local build: fap at `/next`,
  nac at `/`. The row reads For another program…; each program shows its list; FullProf
  lists axial divergence on fap and nothing on nac (its K = 0.99 is now exact); Export
  wrote the `.pcr` and closed; a second Export said the file exists and offered Replace.
  *Questions for the maintainer*: (a) the names `strict` and the two codes, which are new
  and provisional; (b) the words: the row "For another program…", the title "Export for
  another program", "Program", "What the FullProf file cannot hold", "Notes", "Checking
  what the FullProf file can hold…", "The FullProf file holds every setting." and "Also
  writes x.xye beside it."; (c) GSAS `ZERO` is written in centidegrees under
  `strict=False`, GSAS-II's reading, which GSAS itself has not confirmed; (d) TOPAS's
  transparency line is derived and not run in TOPAS, and it now writes by default;
  (e) settled call 3 changes what the default writers do: FullProf's displacement,
  transparency, polarisation and preferred orientation, and TOPAS's transparency, were
  refused and are now written. Each FullProf one is measured exact.
  *Ruling* (the maintainer, 2026-12-18, on these questions): "1. accept, and tag mike for a
  topas run before confirming. don't wait to build it, though." So the writers' new
  defaults, `strict` and the two codes `EXPORT_SETTING_CHANGED` and `EXPORT_NOT_READ_BACK`
  are accepted. TOPAS's transparency line ships by default. Mike (GitHub mustachefeeling)
  was asked on the PR to run it in TOPAS
  (https://github.com/yue-here/rietx/pull/2347#issuecomment-7825289812). If TOPAS
  disagrees, the refusal returns. The open checklist item "TOPAS transparency line
  confirmed in TOPAS (Mike)" tracks it.
  *Generality* (the `generality-review` agent, 2026-12-17, on the branch diff; condensed from
  its eight sections to each verdict and finding):
  - **EXPORT_SETTING_CHANGED (code, tier 1, ambiguity 1, warning): holds.** It records a
    change the caller asked for, and tier 1 matches the sibling writer codes
    (`TOPAS_FIELD_NOT_WRITTEN`, `GSAS2_CIF_FIELD_NOT_WRITTEN`, `FULLPROF_LIMITS_NOT_WRITTEN`).
    The evidence omits that the GUI's export always passes `strict=False`, so every GUI export
    can raise it. One fault: `responds` promised "the stated amount", which most messages do
    not give. Sibling inconsistency: under a Stephens block FullProf writes `lor_strain` as 0
    and TOPAS wrote Y plus the stored, ignored `lor_strain`.
    *Author*: `responds` no longer promises an amount; TOPAS now states 0 under a block,
    pinned by `test_topas_states_no_lorentzian_strain_under_a_stephens_block`.
  - **EXPORT_NOT_READ_BACK (code, tier 1, ambiguity 1, info): holds.** For a partial
    occupancy "the same pattern" rests on the FullProf manual's definition (p. 102), not on a
    FullProf run. What would change it: a run on a partly occupied site differing by more than
    the 1.3e-3 floor. *Author*: accepted as stated; not run.
  - **FullProf `SyCos`/`SySin`: holds.** An identity, checked to 1e-12 at 30 angles, and run
    against FullProf. The handover does not state the s and t of the run.
  - **FullProf polarisation as `Ilo = 3`, `Cthm = 1`, `Rpolarz = 1 − K`: holds.** The
    docstring overstated the match: 1.75e-3 and 1.66e-3 are above the 1.3e-3 floor.
    *Author*: the docstring now says within 1.8e-3, the floor 1.3e-3.
  - **Default goniometer radius 217.5 mm: decides nothing.** A Bragg-Brentano `Geometry`
    without a radius is refused by its validator, so the fallback is unreachable and the
    manual's sentence describes a refused case. *Author*: fallback and sentence removed.
  - **Axial divergence as `S_L`/`D_L`, `AsyLim = 180`: holds.** The message's "a few per
    cent" comes from one pattern at one setting; FCJ asymmetry grows at low angle and wider
    slits. *Author*: the message now says "up to 3.6 % of the largest peak on the fluorapatite
    example, and more at low angle or wider slits".
  - **Anisotropic site as B = 8π²·U(eq): weak.** The standard substitute, but no test wrote
    one. *Author*: `test_an_anisotropic_site_is_written_as_its_equivalent_biso` checks the
    code and the written B.
  - **TOPAS transparency as `th2_offset`: holds on derivation; no run.** Sign and unit share
    the displacement line's TOPAS oracle; that two `th2_offset` lines add is recalled, not
    checked. What would change it: a TOPAS run with both terms showing another shift.
  *Review*: `/code-review high --fix` found two faults and fixed both. A rhombohedral
  phase's March-Dollase axis was written unchanged after the hexagonal restatement, so
  FullProf textured the wrong plane; it is now restated ((111) becomes (001)). Under
  `strict=False` a rhombohedral phase with an anisotropic site was still refused, because
  the restatement refuses a tensor; the site now becomes its B(eq) first. Both are pinned by
  `test_a_rhombohedral_phase_keeps_its_texture_axis_and_its_aniso_site`.
  *Gotchas*: the branch also adds four lines to closed WP-2133, from the earlier file-menu
  session: a correction to its own record (decision 13 amended), so it stays.
  Next: the maintainer answers (a) to (e); then the remaining gap rows, the manual and the
  review page, as the entries below say.

- **2026-12-17, sliders round 2** — Five of the maintainer's answers on his second review page
  (yue-here/rietx-review, `2378/round-2/README.md` at `00542bc8`, questions 3, 4, 5, 6 and 10).
  Each is quoted in a checklist item above. PR #2363 carries this work.

  *Built.* (1) The Background graph's title is `Background (±3 esd)`, its number the band's
  half-width as drawn. (2) Each Interactive slider opens on a range measured by its effect
  (below). (3) Every measured range opens on a linear track. Each range end is a field beside the track, typed like
  the value box. A lowest value at or above the highest is refused in place. The scale
  pop-up lost its From and To, since the ends now sit on the track. (4) Densities: recorded
  only. (5) The Plan menu's group headings were checked against `gui/STYLE.md` and failed it,
  so their style is fixed. Their words are unchanged and wait on the maintainer.

  *How a range is measured.* `lib/interactive.ts:effect` computes what a value does from the
  parameter rows. It looks at 64 angles across the last fit's 2θ range and every phase the
  parameter reaches. A width term changes the most-changed peak's TCH FWHM, read as
  |ln(new/old)|. A zero shift, displacement or cell length moves the most-moved peak, in units
  of that peak's FWHM. An axial term changes how far a peak's FCJ tail reaches, in the same
  units. A scale changes every intensity. `reach` walks out from the value each way until the
  change reaches `TARGET`: ln 1.5 for a width, 2 widths for a shift or tail, one half for a
  scale. A hard limit stops it first where one comes sooner: the row's bound, Γ_G² at the
  model's floor, or Γ_L below zero. A displacement needs the goniometer radius, which the tab
  now reads from `GET /api/instrument`. With no curves the old rules apply, help.py's typical
  ranges first.

  *The check.* The measure of "visual change" is the RMS change of the calculated curve at
  an end. It is a share of the RMS of the curve's Bragg part (y_calc minus background) at the
  last fit. It was computed with `rietx.gui.preview.evaluate` on both shipped examples after
  a default fit. The ranges are as computed. The tab then rounds each end outward by at most
  1 % of the span. "At" is where the last fit sits on the track, 0 at the left end.

  | Example | Slider | Range | At | Change, low end | Change, high end | Wall |
  |---|---|---|---|---|---|---|
  | fap | `profile.u` | -8.604e-05 to 0.006495 | 0.18 | 0.011 | 0.037 | low |
  | fap | `profile.v` | -0.003507 to 0.007926 | 0.21 | 0.050 | 0.110 | low |
  | fap | `profile.w` | 0.0008222 to 0.007722 | 0.28 | 0.150 | 0.149 | none |
  | fap | `profile.x` | 0 to 0.04232 | 0.02 | 0.008 | 0.231 | low |
  | fap | `profile.y` | -0.0343 to 0.0456 | 0.43 | 0.101 | 0.099 | none |
  | fap | `zero_shift` | -0.139 to 0.139 | 0.50 | 1.144 | 1.145 | none |
  | fap | `sample_displacement` | -0.1968 to 0.3355 | 0.50 | 1.127 | 1.127 | none |
  | fap | `axial_sl` | 0 to 0.03134 | 0.54 | 0.060 | 0.120 | low |
  | fap | `axial_hl` | 0 to 0.03456 | 0.58 | 0.085 | 0.136 | low |
  | fap | `phases.0.scale` | 0.0004821 to 0.001446 | 0.50 | 0.500 | 0.500 | none |
  | fap | `phases.0.cell.a` | 9.359 to 9.386 | 0.50 | 0.515 | 0.516 | none |
  | fap | `phases.0.cell.c` | 6.877 to 6.896 | 0.50 | 0.299 | 0.299 | none |
  | fap | `phases.0.lor_size` | 0 to 0.06594 | 0.37 | 0.249 | 0.231 | low |
  | fap | `phases.0.lor_strain` | 0.002629 to 0.08252 | 0.43 | 0.101 | 0.099 | none |
  | fap | `phases.0.gauss_size` | 0 to 0.004411 | 0.00 | 0.000 | 0.150 | low |
  | fap | `phases.0.gauss_strain` | 0 to 0.005386 | 0.00 | 0.000 | 0.037 | low |
  | nac | `profile.u` | 0.0006983 to 0.002003 | 0.28 | 0.081 | 0.123 | none |
  | nac | `profile.v` | -0.0003188 to -6.813e-05 | 0.28 | 0.147 | 0.188 | none |
  | nac | `profile.w` | 1.705e-05 to 5.125e-05 | 0.28 | 0.220 | 0.239 | none |
  | nac | `profile.x` | 0 to 0.005248 | 0.38 | 0.412 | 0.338 | low |
  | nac | `profile.y` | -0.009576 to 0.02555 | 0.42 | 0.286 | 0.232 | low |
  | nac | `zero_shift` | -0.01025 to 0.009772 | 0.50 | 1.343 | 1.343 | none |
  | nac | `axial_sl` | 0 to 0.003795 | 0.00 | 0.000 | 0.238 | low |
  | nac | `axial_hl` | 0 to 0.003795 | 0.00 | 0.000 | 0.238 | low |
  | nac | `phases.0.scale` | 1.099e-05 to 3.297e-05 | 0.50 | 0.500 | 0.500 | none |
  | nac | `phases.0.cell.a` | 10.25 to 10.26 | 0.50 | 1.139 | 1.140 | none |
  | nac | `phases.0.lor_size` | 0 to 0.003257 | 0.00 | 0.000 | 0.338 | low |
  | nac | `phases.0.lor_strain` | 0 to 0.02031 | 0.00 | 0.000 | 0.231 | low |
  | nac | `phases.0.gauss_size` | 0 to 2.448e-05 | 0.00 | 0.000 | 0.238 | low |
  | nac | `phases.0.gauss_strain` | 0 to 0.0009407 | 0.00 | 0.000 | 0.123 | low |
  | nac | `phases.1.scale` | 6.175e-06 to 1.853e-05 | 0.50 | 0.019 | 0.019 | none |
  | nac | `phases.1.cell.a` | 5.462 to 5.468 | 0.50 | 0.044 | 0.044 | none |
  | nac | `phases.1.lor_size` | 0 to 0.003257 | 0.00 | 0.000 | 0.013 | low |
  | nac | `phases.1.lor_strain` | 0 to 0.02031 | 0.00 | 0.000 | 0.009 | low |
  | nac | `phases.1.gauss_size` | 0 to 2.448e-05 | 0.00 | 0.000 | 0.009 | low |
  | nac | `phases.1.gauss_strain` | 0 to 0.0009407 | 0.00 | 0.000 | 0.005 | low |

  Read: every end a limit does not stop changes the curve by a comparable amount. The worst
  pair is nac's U, 0.081 against 0.123, a ratio of 1.5. Shifts and scales agree to the third
  figure, since the curve moves the same either way. The walls are these. Every size and
  strain term sits at 0 on nac, and fap's Gaussian ones too. fap's Lorentzian size reaches 0
  before its peak narrows by 1.5. Both axial terms start at 0 on nac. fap's X sits near its
  0 floor. fap's U and V stop where Γ_G² reaches the model's floor at
  the highest angle. fap's axial terms stop at 0. nac's Y stops where Γ_L would go negative.
  nac's second phase (CaF₂, a minor phase) changes the whole curve by 0.5-4.4 %, because its
  peaks carry little of the pattern. Its own peaks move by the same factor as the main
  phase's. The width target was chosen between two shapes with this measure. ±50 % of the
  FWHM left fap's Y at 0.179 against 0.099 (1.8:1). A factor of 1.5 either way gave 0.101
  against 0.099. The scale's linear ±50 % gives 0.500 against 0.500. The old ×½ to ×2 gave
  0.5 against 1.0.

  *Q10, the Plan menu headings against the style guide.* Measured in chromium on the built
  page, the headings were 10.5 px at all three densities. They were weight 400, muted ink and
  sentence case, under rows of 13, 14 and 15 px. Two rules failed. `gui/STYLE.md` § Type
  says "Steps scale with density, one pixel a stop". The step below the words is the first
  GUI's 10.5 px, and no stop moves it. § Type also sets a heading apart by weight. The
  maintainer's ruling of 2026-12-03 ("We should strive for consistency on font sizes") puts a
  pane's words at one size. Fixed: each heading is an `h3`, so it takes the page's heading
  role, the words' size at weight 600. It keeps the muted ink. Measured after: 13, 14 and
  15 px at weight 600, the rows' size at each stop. Case passed, and no rule governs the
  colour.

  Practice, read on 2026-12-17. macOS 14 has `NSMenuItem.sectionHeader(title:)`, "a section
  header for a logical grouping of menu commands". Apple's docs and the HIG Menus page state
  no size, weight or colour for it. WinUI's MenuFlyout has no header element. Windows groups
  with `MenuFlyoutSeparator` only (learn.microsoft.com, "Menus and context menus"). In GNOME
  a GMenu section's `label` is "a user-visible string to use as section heading". GTK draws
  it under a rule. libadwaita styles it bold and dimmed, at the items' size (`_menus.scss`,
  `gtkmenusectionbox.c`). VS Code's Quick Pick has `QuickPickItemKind.Separator`, "a divider
  and label". Its guide states no typography. Office's modern font picker heads its groups
  "Most Recently Used", "Pinned Fonts" and "Office Fonts". Its typography is not documented.
  GTK is the one documented drawing: the items' size, bold and dimmed. The fix gives the
  same. No documented source uses a smaller size. On wording, every source names what the
  group holds, in a short noun phrase.

  The wording. "Plans" holds only the person's saved plans. "rietx presets" holds the
  built-in ones. Three proposals, each a noun phrase naming the group's source:
  (a) `Saved plans` and `Built-in plans`. They are parallel, and both say plan. Lean.
  (b) `Your plans` and `rietx presets`, the smallest change.
  (c) `Custom` and `Built-in`, the words Word heads its style and table galleries with
  (recall, not checked).

  *Settled under rules and measurement.* (i) The title's number is the band's half-width as
  drawn, ±15 at ×5, on Yue's "+-n esd". The alternative was ±3 at every multiplier, since
  `lib/background.ts` states the level and the multiplier apart. The multiplier still stands
  beside the title as `Band drawn ×5`. (ii) The ± is closed up to its number, as the band's
  tooltip and the Peaks residual's "±3 esd band" write it. (iii) A scale's range is ±50 % on a
  linear track, chosen by the RMS measure over the old ×½ to ×2. (iv) The width factor of
  1.5, chosen by the same measure over ±50 %. (v) The pop-up's From and To are removed. The
  end fields hold the same two numbers (`gui/STYLE.md` principle 2). (vi) A computed end is
  rounded outward to a hundredth of the span's leading digit, so a field reads in two to four
  figures. Zero is written `0`. (vii) The end fields are tinted value cells in the muted ink.
  Every slider's fields take one width, so the tracks align. (viii) The menu heading takes the
  page's heading role. The alternative was a new small step that moves with density.

  *Questions for the maintainer.* (1) The Plan menu's words: (a), (b) or (c) above. (2) A
  number to look at, not a defect: fap's displacement now opens at −0.197 to 0.336 mm. That
  is wider than help.py's "|s| < 0.05 mm". Two peak widths at 15° 2θ are that far on a
  217.5 mm goniometer.

  *Gates.* Run on macOS arm64 in the worktree's `[dev]` venv. Fast suite with `RIETX_STALE_DIST=skip` and no playwright, as CI runs it: 18676 passed, 581 skipped, 31 xfailed. Another session's suite ran beside it. vitest: 86 files, 1341 tests passed. svelte-check: 0 errors, 0 warnings. ruff clean. vale on the manual: 0 errors. `tests.reader_output`: unchanged. Every `tests/*_browser.py` against a local build: 249 passed and 2 failed under shared load; the two (`test_gui_inventory_browser.py`'s frame and keys rows, 60 s timeouts) passed alone. The layout and inventory files ran again after the review's fixes: 87 passed and 1 failed with a "Failed to fetch" under load, which passed alone.

  *Review.* `/code-review high --fix` found three. (1) Building the sliders blocked the page for 85-471 ms on one to six phases. The unmoved widths are now cached and the bisection stops at a relative 1e-9: 31-142 ms. (2) A typed end could widen every end field and so move every track. The width is now set only where the sliders are rebuilt. (3) The manual said every track is linear, but with no fit a non-laboratory source's scale and width terms still open logarithmic. The manual now says so.

  *Not generalised.* The old page (`panels/Interactive.svelte`) keeps its ranges and pop-up.
  The swap deletes it. TOF instruments and peak equations add widths `effect` does not model.
  A slider there opens on a range measured without them.

- **2026-12-17, params round 2** — Four of the maintainer's answers to the second review
  page, built. The atom table now heads its position columns x, y and z, names each U^ij
  element, sets the six as one bracketed matrix, and frees the whole tensor with one box.
  The formula hint now says a Biso may be twice another atom's, with examples. The name
  list's popover is wide enough for two phases' full paths. The atom row's ⋯ was measured
  against the wall and the name in every case, and moved where it was too close. Four
  visual choices made here wait on the maintainer (below). PR #2362 carries this work.
  *Done.*
  (Q1) The atom row's ⋯, measured with real clicks in chromium at 1440 × 900 on the
  fluorapatite example, light and dark (identical), at each density, for a short name
  (F4), the longest shipped (CA2), a 27-character name (O7 renamed), a selected row, a
  hovered row, the U^ij matrix's own ⋯ and a scrolled table. No case nests further. Before
  (the 28 px icon button at the gutter's edge): its first 4-5 px lay under the splitter's
  grip, which reaches 4 px into the panel, so a click on its left edge moved the splitter;
  its box overlapped the name's by 1 px, with 7.5 px between the dots' ink and the name's;
  and it overhung a compact row by 2 px. After (20 × 24 px from the grip's edge), in every
  case: 0 px from the grip with 4.5 px to the dots' ink, 2 px clear of the name's box with
  6.5 px ink to ink, 8, 4 and 0 px inside the row at reading, default and compact, and a
  real click on its centre and on each edge opens the menu. Names are never cut, since a
  long name widens the column. Practice: WCAG 2.2 SC 2.5.8 asks 24 × 24 CSS px, or 24 px
  spacing between target centres; Apple's HIG gives macOS 28 × 28 pt as the default and
  20 × 20 pt as the minimum, and asks for spacing around a control as for its size;
  Material asks 48 × 48 dp touch targets 8 dp apart. Notion's help says its block handle
  "appears in the left margin whenever you hover over a new line or content block", the
  shape built here. VS Code's tree views show inline actions on hover and ask for at most
  three (recall for the hover, its UX guidelines for the cap); Finder's disclosure
  triangles sit in the same gutter (recall).
  (Q2) x, y and z head their columns. The head is two rows: `Position` and its box span
  the three axes, and every column's own head sits below. Each U^ij element is named in
  muted ink, U₁₁ to U₂₃, before its value or what it equals. A thin bracket in the strong
  rule stands at each side of the three rows, drawn in the columns' padding. One box,
  left of the bracket in the padlock column, frees or fixes exactly that atom's
  `phases.*.atoms.*.adp.*` DOFs, and shows a dash when only some are free. The
  per-element boxes are gone, since STYLE.md and the prototype give them no place: one
  element alone is freed from the matrix's own ⋯ or its right-click menu, a menu of
  checkboxes that stays open. Practice, all recall except where named: GSAS-II's atom
  table has one refine column of letters, F, X and U, and U flags the whole Uiso or Uij
  of that atom; SHELXL's ANIS refines all six; FullProf and Jana2006 code each element;
  VESTA lists U11 to U23 with no refinement. Width, the table's max-content width with
  CA1's matrix open, reading/default/compact: 876.3/841.5/806.9 px before, 881.7/843.4/805.2
  after, so +5.4/+1.9/−1.7 px. With no matrix open, 822.3/791.1/760.1 before and after.
  (Q7) The hint reads "A linear formula may name parameters, such as `2*CA2.biso` or
  `1 - CA2.occ`. Any other formula may name user variables only." The examples name
  another atom of the same phase, or the phase's first atom for any other value
  (`next/formula.ts:formulaExamples`). The server's refusal now reads "… is a parameter.
  A formula that is not linear may name user variables only." Make equal's tooltip is in
  three short sentences. The manual's Parameters text gains `= 2*La.biso`. The row 94
  walk types `= 2*phases.0.atoms.1.biso` into another atom's Biso and reads the tie,
  `[["phases.0.atoms.1.biso", 2.0]]`, from the server.
  (Q8) With the name list open the popover is 50em wide, clamped to the window as
  before. At 420 px, on the two-phase example, 5 or 6 of 54 lines had their words cut;
  on fluorapatite, up to 24 of 50. The list's longest name, words and value ask up to
  45.0em together on the two-phase example and 49.2em on fluorapatite, whose instrument
  paths are longer. At 50em: 0 lines cut on either, at every density and at a 1024 px
  window. 50em is 700 px at the default density, 750 at reading, 650 at compact. Found
  while measuring: a taller popover opened 200 px from the window's foot ran 19 px past
  it, so a popover that would run past the foot now opens above its value.
  *Settled.* The element names in muted ink, by analogy with the table's muted column
  heads (`gui/STYLE.md` § Type, secondary text). Per-element refine moved to the
  matrix's menu, under the brief, since the prototype has no anisotropic atom. The ⋯ at
  20 px wide, Apple's macOS minimum, since 24 px does not fit the gutter less the grip.
  50em for the popover, from the measurement above. Q1 and Q2 share one commit, since the
  matrix's ⋯ shares the row ⋯'s drawing and one browser probe checks both.
  *Questions for the maintainer.* (1) The ⋯'s width. The gutter is 26 px, and the grip
  takes 4, so a 24 px target does not fit: (A) widen the atom table's gutter by 4 px, which
  adds 4 px to the table; (B) take 4 px from the name column's right padding, which costs
  no width but moves the names off the panel's shared left edge; (C) narrow the splitter's
  reach into the panel (VS Code's sash is 4 px wide, rietx's grip 7 px), which touches the
  frame; (D) keep 20 px, which meets Apple's minimum and not WCAG AA. Lean D for now, A if
  WCAG AA is the bar. (2) The brackets around the matrix, a new drawing in the strong rule.
  (3) The two-row head, with `Position` over x, y and z. (4) The tensor box's place, in the
  padlock column left of the bracket. Each is built and reversible in one CSS or markup
  change. The atom table's overflow with the matrix open is the review fixes entry's
  question, and this work adds +1.9 px to it at the default density.
  *Measured.* Venv `[dev]` + playwright, Python 3.12.10, macOS arm64, on the tree
  merged with main at 1797053c8. vitest 86 files, 1337 passed (7 added this round: 3 for
  the hint's examples, 4 in the menu file); svelte-check 0 errors; ruff clean; vale 0
  errors; `tests.reader_output` unchanged. `tests/test_gui_*_browser.py` by glob under
  `-n 4`: 121 passed, 1 failed, `test_gui_undo_browser.py`'s step-back test (the head
  one node late), which passed 2 of 2 run alone, beside another runner's suite. The
  params walk passed again after the review's fixes. test_gui_server, test_gui_manual,
  test_gui_style_guide, test_docs_consistency and test_gui_dist (`RIETX_STALE_DIST=skip`):
  316 passed, 1 skipped. The full suite did not run: the change is GUI code and one
  refusal's words, so it cannot move a measured number, and another runner held the
  suite lock. `gui-guide.md` is 47 970 bytes, under the 50 000 cap.
  *Review.* `/code-review high --fix` found four defects, all fixed in one commit: the
  tensor's box freed held DOFs; in Staged plan the matrix showed a box where every group
  shows its stage; the matrix's menu offered live rows for elements the table will not
  free; and the popover's move above read a stale height. A vitest pins the first and
  third, and the params walk the second.
  Next: the maintainer answers the four questions above. Then the remaining gaps, the
  review page and the swap.

- **2026-12-17, review fixes** — Two defects from the maintainer's second review page. The
  Interactive tab's "Phase 1" is fixed as a class. The atom table's overflow with the U^ij
  matrix open is measured, and its fix waits on a layout call. PR #2361 carries this work.
  *Done.* Every tab on the rebuilt page now names a phase from the structure. The cause:
  `next/Frame.svelte` built the names the Interactive and Plan tabs read from the last fit's
  reflection ticks. A History checkout leaves no fit, so the Pattern graph draws the data
  alone and there are no ticks. `lib/interactive.ts` then fell back to "Phase 1". Parameters
  reads the structure, so it still said "fluorapatite". Frame now reads the names Parameters
  holds (`Params.svelte:phaseNames`). `lib/paramtree.ts:phaseTitle` is the one fallback for an
  unnamed phase, used by the Parameters band, the sliders and the palette's space-group
  commands. Plan's chips and picker read the same list. After a checkout a two-phase plan's
  chips lost their phase names and its picker lost its per-phase groups; both are back. `tests/test_gui_phase_name_browser.py` checks a node out through History's
  right-click menu and reads the heading. It failed before the fix with `['Instrument',
  'Phase 1']`. Not generalised: the Pattern graph's legend and tick labels still read the
  fit's own names, since they label that fit's curves. A series names phases from its saved
  answer (`next/seriesresults.ts`), a record of its own. The old page (`App.svelte`,
  `panels/Interactive.svelte`) has the same tick source and is left alone, since the swap
  deletes it.
  *Measured: the atom table with the matrix open.* Fluorapatite example after the default
  fit, window 1440 × 900, model panel at its 785 px default, chromium. The table's rightmost
  ink (the Biso column) against the right edge of its scroll box, in px, plain then with
  CA1's matrix open: Reading +17 then +62, default −5 then +29, Compact −12 then −5. A
  positive number is ink cut off and a sideways scroll. The matrix adds 33 px at the default
  density. Its cause: a free U^ij element shows 6 significant figures with no esd,
  `0.00481271`, two characters wider than a coordinate, `0.333333`. The x and z columns each
  widen by those two characters. At Reading the plain table already overflows, matrix or not.
  At each density's floor (458, 435 and 411 px) the plain table is 822, 791 and 760 px wide.
  So no atom table fits at the floor. It scrolls sideways under its sticky Atom column there,
  by design, as the prototype's does.
  *What the prototype implies.* Its model panel opens at the width the atom table needs,
  measured once with every section open, and the person drags it narrower or wider. Narrower
  than the table, the table scrolls sideways under its sticky name column. The rebuilt page
  opens at a fixed 785 px instead (`MODEL_DEFAULT`, WP-2215). That width fits fluorapatite's
  plain table at the default density only.
  *Question for the maintainer.* How should the atom table fit with the U^ij matrix open?
  (A) As the prototype: the panel opens at the width its atom table needs, measured with every
  section open. Opening the matrix later moves no layout, so the table scrolls sideways until
  the next open. At 1440 px the graphs give up 6 to 73 px, by density. This also ends the
  overflow at Reading with no matrix. (B) Keep 785 px, and let a wider table scroll sideways
  under its sticky Atom column, as it does today. (C) Write U^ij at fewer places, such as six
  decimals (`0.004813`), so the matrix fits the coordinates' columns. This is a number-format
  rule, and it leaves the Reading overflow. Lean: A, because it is the prototype's, and gui/STYLE.md
  already says the atom table is fully visible by default. No layout was built, as the brief
  asked.
  *Review.* `/code-review high` found one defect, fixed in its own commit. With names read
  from the structure, two phases may share a name. The Interactive tab merged its bands by
  title, and the plan picker kept one offer per name. So the second phase lost its band and its
  own picker groups. Both now key on the phase's index. `next/planwords.test.ts` covers the
  picker and fails without the fix. The band key has no test of its own: no vitest mounts the
  Interactive tab.
  *Gates*, on this branch merged with main of 2026-12-17, `.venv` CPython 3.12 arm64, macOS,
  `[dev]` plus playwright: vitest 86 files, 1330 passed; svelte-check 0 errors and 0 warnings;
  ruff clean; vale 0 errors; `tests.reader_output` exit 0. Every browser file under `-n 4` at a
  load average near 11: 249 passed and 2 failed (the 3D viewer's picture and the inventory's
  keys row). Both pass alone (2 passed). The fast and full suites did not run: the change is
  GUI-only and moves no measured number, so CI's fast matrix is its run.
  *Settled by Claude.* The Interactive heading, Plan's chips and the palette read the structure,
  never the fit. The alternative kept the ticks and fell back to the structure only without a
  fit. It loses because two sources can disagree after a rename, before the next fit.

- **2026-12-17, manual** — The manual's GUI chapters were checked against the page as it
  stands after the day's merges, and brought up to date. PR #2359 carries it. The item
  "The manual rewritten" stays open on two things: the swap's PR sets
  `make_screenshots.py`'s `PAGE = ""`, and the screenshots wait on the maintainer's
  question in the checklist.
  *Done*: a playwright walk of `/next` (fluorapatite example, 1440 × 900, scratch state
  directory) opened every tab, menu, dialog, the value popover and both workflows' steps,
  and harvested every visible word, tooltip and label. Each control name the five chapters
  quote (`start/gui-quickstart.md`, `reference/gui-guide.md`, `gui-menus.md`,
  `gui-power.md`, `gui-workflows.md`) is on the page, or in the rebuilt page's source where
  the walk reached no such state (a series run, a Report still loading). Changed:
  `gui-guide.md` (the `?` box's foot names `Show all commands ⌘K`; the Background graph's
  title; the plan menu's `Plans` and `rietx presets`; the filter's `Free all` and `Fix all`;
  the `Formula` line; the instrument band's position terms; a new § Common jobs table with
  § Undo, moved there from § Plan since ⌘Z acts across the window); `gui-menus.md`
  (Settings' `Theme` and `Numbers` choices, and `Plain` reaching every refined value);
  `gui-workflows.md` (`Fit the first pattern`, `Run series`). Page sizes, in characters:
  guide 45 938, menus 7 781, quickstart 11 772, power 21 086, workflows 13 951; the cap is
  50 000. After the merge with #2360's § Parameters text: guide 47 283, power 21 236.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12):
  `test_gui_manual.py`, `test_manual_api.py`, `test_docs_consistency.py` and
  `test_manual.py` 154 passed, 1 skipped. A fresh light screenshot set, taken into scratch
  and compared pixel by pixel, found five committed shots stale (the question's list).
  *Settled by Claude*: § Common jobs sits after § The shape of the window, since the brief
  asked for what each panel is for, then the common jobs; a table of links keeps the guide
  under its cap. ⌘Z's paragraph moved from § Plan to § Undo, as the key undoes edits in
  every tab.
  *Left alone*: the File menu's `Export` row and paragraph in `gui-menus.md`, which the file
  runner's PR #2347 rewrites (TODO in the checklist). The formula editor's paragraphs in
  § Parameters (the name list, pressing a value to insert its name, Make equal,
  `Followed by …`, a variable's use count and limits) are #2360's, kept whole in the
  merge with main.
  *For Yue*: the screenshot question in the checklist. No PNG was committed.

- **2026-12-17, formula editor** — The rebuilt Parameters tab now has the whole formula
  editor of row 94's prototype. While you type a formula a list offers the names you can
  use, and clicking another value writes its name in. The values a formula names are
  outlined. A refused formula offers the fix: create the missing user variable, or turn a
  parameter into one. Several picked values can be made equal in one step. A value says
  which others follow it, and a user variable says how many values use it. A variable's
  limits can be changed. No Python verb does that, so Apply removes the variable and
  declares it again, and a test shows nothing else in the working state moves. No new
  public Python name was added.

  *Done* (PR #2360): `PATCH /api/params` gains an `equal` arm (`tie_equal`, one node per
  group), and its `variables` arm takes `{value, min?, max?}`. A known name sent with a
  limit is a limits change (`session._redeclare_variable`): it unties what reads the
  variable, calls `remove_variable` and `add_variable`, restores the free flag, and ties
  everything again. `GET /api/params` serves the functions a formula may call. The check
  route's two refusals carry a code (`UNKNOWN_VARIABLE`, `PARAMETER_IN_FORMULA`) and the
  path the offered fix makes. In `gui/src/next/`: `formula.ts`'s name list, resolver
  twin and renaming; `Params.svelte`'s list, point mode, outlines, offers, Make equal,
  "Followed by", "used by N" and the limits inputs. A formula being typed stays open while
  the pane scrolls and follows its row, so a value off screen can be clicked. Row 94's
  walk does each piece with real clicks and leaves the model as it found it.
  `/code-review high --fix` found seven defects, all fixed in `f4d9aa92a`: a fixed
  variable came back free after a limits change; a second declaration without limits
  silently dropped the stored ones; "Make … a user variable" renamed one spelling only,
  and accepted a value no tie may set; Enter on a whole name could swap in a longer one;
  the highlight survived a caret move into a shorter list; a pending limits change
  resent a stale value.

  *Settled* (by Claude, on the grounds named): Make equal is one `tie_equal` per group,
  not N `tie` calls, because the verb exists and records one node (practice of the
  package). A limits change records several history nodes (untie, remove, add, a
  `set_vary` when needed, one tie per reader); the brief allowed this route and the test
  shows no state is lost. "used by N" takes the words' size, quiet by colour only, under
  the 2026-12-03 one-size ruling (`style.test.ts` ONE_SIZE), where the prototype had 13 px.
  The name list keeps the prototype's grid but gives the name column up to half the
  width, not 38 %: with two phases a name is a full path. The popover takes its full
  420 px while the list shows. A dotted unknown name says "There is no parameter called
  X." and a bare one "There is no user variable called X.", both the prototype's.
  The list's values are refined values, so they go through `lib/numslot.ts` at 4
  significant figures, by Settings' Numbers choice (#2352 landed while this was open).

  *New wording for Yue* (no prototype sentence): "{X} is fixed by the model, so it can't
  follow a user variable." (adapted from the prototype's "… can't be a source");
  "{A} already follow {B}." (Make equal over values that already do); the Make equal
  button's tooltip "The first in table order carries the freedom; the others follow it";
  the console comment "# {X} now follows the user variable {name}"; the manual's new
  paragraphs in `gui-guide.md` § Parameters.

  *Questions for Yue*: (1) a limits change shows up as several History nodes, not one.
  Acceptable, or should a verb that sets a declared variable's limits exist? A new verb
  is a new API name, so it is your call. (2) The name list's middle column (what a name
  is) truncates to "User …" or "Lattic…" when names are full paths. Wider popover, or
  drop that column when the names are long?

  *Measured* ([dev] + playwright, macOS arm64, Python 3.12, rietx 1.15.0.dev0). The fast
  selection, on this branch before the last merge of main (`f4d9aa92a` plus the entry):
  18928 passed, 559 skipped, 31 xfailed, 1 failed. The failure was the walk's row 55,
  which failed on main's own tree too and which main has since fixed. Another session's
  suite ran beside it for most of the run, so its wall clock is not quoted. The three
  added server tests take 0.54 s together. On the merged tree: vitest 1328 passed
  (86 files); svelte-check 0 errors; ruff clean; `tests.reader_output` exit 0; the GUI
  server, manual, docs-consistency and dist files 312 passed, 1 skipped; the browser files
  250 passed (all `tests/*_browser.py`, run locally since CI runs none).

  Next: the other gaps of § The inventory's gaps, then the review page and the swap.

- **2026-12-17, series browser** — The series browser test is green again on main's code
  and build. Nothing in the GUI was wrong. The test read the server's copy of the series
  a few milliseconds before the page's own save reached it. That gap opened when #2317
  made each series edit also save into the project. The fix waits for the save in the
  test, at the three edits that show on screen before the server answers. PR #2353
  carries it.

  *Done.*
  - Reproduced on origin/main `6d7652980` with a fresh local build, which matched the
    committed dist. The first test failed at the Zero shift tick: the checkbox showed
    unticked, and `session.series()["settings"]["held"]` still read `[]`.
  - Found the merge by running the file at each of today's dist rebuilds on main, each from
    a `git archive` snapshot. After #2338 (`522e05103`) and after #2348 (`3566ab586`): 12
    passed. After #2317 (`76daa81c3`) and after #2344 (`9c949c9ae`): 1 failed, the same
    assertion. So #2317 introduced it.
  - Cause: `Series.svelte`'s `setRefined`, `sort` and `pasteX` change the screen first,
    then send the whole list as one PUT. The test waited on the screen, then read the
    session. A probe timed it: the screen changed after 27-39 ms, and the PUT's answer
    landed 13 ms later each time, with status 200 and the right held list. #2317's
    `series_put` saves the series into the project before it answers
    (`_series_save`), which is where the 13 ms goes.
  - Test-stale, not product-wrong: a person sees the tick at once, and Run series awaits
    `landed()` before it starts, so a run never starts from the list before the edit.
  - The class: every place in the browser tests that reads server state after an edit the
    page shows first. In this file there are three: the sort, the Zero shift loop, and the
    pasted coordinate column. Each now sits inside `_put_lands`,
    which waits for the series PUT's response. The carry and direction edits show the
    server's answer, so their reads were already safe. No other `tests/*_browser.py` reads
    session state after a page edit (grep for `session.` asserts: one, in
    `test_gui_switch_browser.py`, made before the server starts).

  *Measured* (darwin arm64, worktree venv `[dev]` plus playwright 1.66.0, node 24.22.1):
  - `tests/test_gui_series_browser.py` alone: 14 passed, twice.
  - `tests/*_browser.py` under `-n 4`: 246 passed, 1 failed. The failure was
    `test_structure3d_browser.py`'s viewer row, a blank WebGL picture under load; that file
    alone: 8 passed. `npm --prefix gui test`: 84 files, 1291 tests passed.
    `npm --prefix gui run check`: 0 errors, 0 warnings. `test_gui_server.py`: 220 passed.
    `test_docs_consistency.py` with `test_gui_manual.py`: 70 passed, 1 skipped. ruff clean.
    `tests.reader_output`: unchanged. Vale: 0 errors.

  *Review:* `/code-review high --fix` found nothing.

  *Next:* none for this item.

- **2026-12-17, siblings** — Three defects other runners found are now fixed as classes.
  Settings' Numbers choice reached only the Parameters panel. It now reaches every display of
  a refined value, and a test fails when a new display writes a number past the one
  formatter. Density now moves the graph title bar and the action bar. The model panel's
  floor had never been measured. At 360 px the Refine button sat 38 to 86 px outside the
  panel, at every density. The floor is now measured per density, so the window stacks at
  817 px by default, up from 742 px. Hovering a row in the peak list now rings its line on
  the pattern, and hovering a lens there lights its row. The walk's check for that row had
  passed on a few noisy pixels while nothing was wired. It and three other pixel checks now
  assert a real change. Next: the review page and the swap, as above. #2351 landed first, so
  the merge with main adds `next/formula.ts` to `lib/numslot.test.ts:OWN_FORMAT` (one
  `toPrecision`, a tie's constant and factors in formula text the server reads back). PR #2352 carries this work.

  *Done.* Four ticked checklist items above, quoting the maintainer's notes of 2026-12-17.
  - Numbers. `lib/numslot.ts` is the one place that decides how a refined value is written.
    It gains `numText` (a value with its esd as one string) and `plainFigures`. The sliders
    (`lib/interactive.ts:fixFormat`) take numslot's sci threshold, and rebuild when the
    setting changes. History's comparison (`lib/history.ts:formatSide`, `formatPercent`)
    writes plain under Plain, and its width gives way. A series' values table
    (`next/seriesresults.ts`) goes through `numText` without the esd tail, since the esd has
    its own column. The guard is `lib/numslot.test.ts`'s `OWN_FORMAT`: every file under
    `lib/` and `next/` that formats a number itself is listed with a count and a reason. A
    new call, or an unlisted file, fails.
  - Left out, each with its reason in `OWN_FORMAT`: Rwp and GoF, fixed scanned columns; axis
    tick labels (`rxplot.mjs`, `seriestrends`, `seriesmap`); the Instrument dialog's edit
    text, which a typed edit is compared against; atom coordinates and occupancy, always
    plain; peak 2θ and intensity, a scanned column at fixed places; the hover readout's
    intensities; the report's statistics and template coefficients; indexing candidates'
    cells and figures of merit; the console stream. The old page (`panels/`, `App.svelte`,
    `lib/series.ts:stepCells`) is outside the guard, since the swap deletes it. History's sci
    mode keeps its own e-form spelling.
  - Density. `next/next.css` gains `--bar-h` (40, 44, 36 px) and `--actions-h` (44, 48,
    40 px) for default, Reading and Compact. `.ghead` and ActionBar's `.actions` take them as
    a minimum height. `next/style.test.ts` checks every stop declares every `-h` token, and
    that both bars read theirs.
  - The model floor. `lib/resize.ts:MODEL_MIN_BY_DENSITY` is 435, 458 and 411 px, and
    `FRAME_MIN.graphs` is 382. `Frame.svelte` reads the floor of the density in force, for the
    stacking test, the splitter's minimum, and the panel's flex basis. A width stored under
    the floor opens at the floor. `tests/test_gui_layout_browser.py` opens each density at
    the two floors' sum and asserts the tabs and Refine stay inside the panel.
  - Row 55. The plot had no way to show a hovered row. `Indexing.svelte` now hands its
    hovered row to the shell (`hovered`, bindable), and `Pattern.svelte` draws it: a ring in
    `--fg` round the row's lens, or a full-height line in `--plot-calc` where the line has no
    lens. Hovering a lens sets the same index, which lights the row. A peak edit that
    renumbers the lines carries the hover by 2θ, as the selection is carried. The walk's r55
    now asserts no ring before the hover, one ring during it, none after, and the lit row
    from the lens side.
  - The other pixel-difference rows are r49 (a lens drag), r72 (the zoom) and r56 (the
    difference curve toggle). Each was a real check of a drawn change, but passed on any
    one differing pixel. Each now needs 200 pixels changed by more than 8 grey levels. They
    measured 5245, 69 019 and 150 104.
  - `gui/STYLE.md`, `gui/CLAUDE.md` § Numbers, and the manual (`reference/gui-guide.md`'s
    stacking widths, `reference/gui-workflows.md`'s Pick peaks) say the same.

  *Settled by Claude.* The two bar tokens move by the prototype's 4 px step a density stop,
  since the prototype leaves both bars to their contents; the alternative leaves them fixed,
  which is the defect. The model floors are the measured min-content of the tab strip and
  the Refine group plus padding; the alternative keeps 360 and lets the action bar wrap
  outside the panel. The stacking threshold moves from 742 to 817 px as a consequence. The
  hover ring is `--fg` and the unmarked line `--plot-calc`; a selected lens keeps its own
  look, so a hover never hides a selection. The pixel threshold of 200 sits 26 times under
  the smallest real change measured. A series' values drop the esd tail, which has its own
  column there.

  *Review.* `/code-review high` found three, all fixed in one commit. A stored model width
  under the new floor drew the panel under it. A peak edit left the hover ring on another
  line. Under Plain a slider for a value under about 1e-8 capped its decimals at twelve and
  read 0; it now keeps five figures, as a Parameters slot does.

  *Measured.* Chromium, 1440 × 900, at load. Bar heights: `.ghead` 40, 44, 36 px and
  `.actions` 44, 48, 43 px (Compact's buttons are 43 px tall) for default, Reading, Compact.
  At the old 360 px floor Refine overran the panel by 62, 85.8 and 38.2 px. Min-content
  widths: the tab strip 354.9, 369.0, 340.7 px; the Refine group 409.0, 432.8, 385.2 px;
  padding 24 px and border 1 px. Against origin/main's dist the new r55 times out waiting
  for the ring, so it catches the gap the old check passed. Gates, on this branch merged
  with main of 2026-12-17, `.venv` CPython 3.12.10 arm64, macOS: vitest 83 files, 1306
  passed; svelte-check 0 errors and 0 warnings; ruff clean; vale 0 errors;
  `tests.reader_output` unchanged; the fast selection without the browser files 18 671
  passed, 565 skipped, 31 xfailed. Every browser file (playwright installed locally): 241
  passed and 8 failed. One was the settings walk's Reading stacking width, which the new
  floor moved, now fixed (860 and 850 px). The other seven are `test_gui_series_browser.py`,
  which fails the same way on origin/main's dist and code: the first test clicks Zero
  shift's row and reads `held` as empty, and the six after it need its finished series.
  This is a defect on main, outside this group's scope, for a later runner.

  *Gotchas.* A `$state` rune in a `.ts` test throws `rune_outside_svelte`; a props object
  with a getter and setter stands in. A dragged model width persists between pages, so a
  probe measures at load. The model grip is `section.model > .grip`.
  `gui/STYLE.md` may name no size and no token that `tokens.css` or `app.css` lacks
  (`test_gui_style_guide.py`), so a rule about the rebuilt page's own tokens says it in words.

  *Questions for the maintainer.* None new. The review page and the swap stay as above.

- **2026-12-17, model** — The maintainer's notes of 2026-12-17 on the atom table and the
  space-group dialog are built on the rebuilt page. An anisotropic atom now shows its U^ij as
  a 3 × 3 matrix under the atom. A free element shows its value and box. An element the site
  symmetry ties is greyed and says what it equals, such as `= ½U₁₁` or `0`. An atom row shows a
  ⋯ while hovered or selected, so the atom menu has a visible way in. On a Mac a Control-click
  opens that menu and no longer adds a value to the selection. The Change space group dialog
  now searches every setting gemmi knows by number or symbol, and names each one's crystal
  system. The stage-badge ruling (question 2, A) is recorded as built. Three small questions
  are left for the maintainer, below. PR #2344 carries this work.

  *Done.* Items 2 to 5 of the maintainer's notes, each a ticked checklist item above.
  - The matrix: `lib/paramtree.ts:atomAdp` reads the relation off the site's live
    `wyckoff.adp_basis` rows (the component rows are affine ties onto the `adp.k` DOFs). A
    DOF is named by the first element it moves in U₁₁, U₂₂, U₃₃, U₁₂, U₁₃, U₂₃ order, as the
    site-symmetry tables write it. Where an element is a multiple of its DOF (U₁₁ = 2·DOF on a
    3-fold axis), the cell shows and takes the element's value, and the edit is sent in DOF
    units. The G2 rows and their fold line are gone.
  - The ⋯ sits in the name cell's left gutter, where a group's chevron hangs. A trailing
    column was tried first. It made the atom table side-scroll at a 1440 px window, so it was
    dropped.
  - `GET /api/spacegroups` serves gemmi's 564-entry table once (`gui/symmetry.py:
    space_group_table`). `next/spacegroups.ts:matchGroups` matches a number exactly then by
    prefix, and a symbol ignoring spaces and case, exact then prefix then substring. Both
    settings of a two-origin group are listed, each named (origin choice 1 or 2, hexagonal or
    rhombohedral axes). Picking one fills the field and previews it. Typed text that names one
    row previews that row's full symbol. Text that names two settings (`227`, `Fd-3m`)
    previews nothing and asks for a pick, so no setting is chosen silently.
  - `gui/STYLE.md` gains two rules: the matrix, and a row's ⋯ with Control-click on a Mac.
    The manual's model-edit table (`reference/gui-guide.md`) and the route table
    (`reference/gui-power.md`) say the same.

  *Settled by Claude.* Only the upper triangle is drawn, since U is symmetric by definition;
  the alternative draws U₂₁ = U₁₂ again. A DOF is named by its diagonal element first, from
  the site-symmetry tables; naming by the off-diagonal one would give U₁₁ = 2U₁₂. The ⋯ hangs
  in the gutter rather than in a column of its own, because a column side-scrolled the table.
  The dialog lists a setting in words ("origin choice 2") rather than gemmi's `:2`.

  *Review.* `/code-review high` found one defect, fixed in its own commit: Enter on `227`
  previewed gemmi's origin choice 1 with no word about origin choice 2, while the list showed
  both.

  *Measured.* Over 3010 site-symmetry instances in all 230 groups (29 distinct ADP bases), no
  element is moved by more than one DOF, so every tied element is one term or zero. In
  Chromium on macOS a Control-click fires mousedown with ctrlKey, then contextmenu, and no
  click. Gates, on this branch merged with main of 2026-12-17, `.venv` CPython 3.12 arm64,
  macOS: vitest 83 files, 1264 passed before the review fix, 8 passed in the dialog's file
  after it; svelte-check 0 errors and 0 warnings; ruff clean; vale 0 errors on the touched
  pages; `tests.reader_output` exit 0; the docs, manual, style-guide and server tests 294
  passed and 1 skipped. Every browser file (playwright installed locally): 239 passed and 1
  failed under load (the 3D viewer's picture); the layout and inventory files rerun after
  the ⋯ moved: 91 passed and 2 failed under load. The three red rows pass alone (3 passed).
  The fast suite did not run: the shared suite lock was held for over 30 minutes. After the
  second merge of main, at a load average near 70: vitest 13 failed, 10 of them 5-second
  timeouts, none in this group's files; those six files rerun alone gave 293 passed and 2
  timeouts. svelte-check, ruff and the 294 docs and server tests held.

  *Gotchas.* Showing the ⋯ is by opacity, so it moves nothing. A pointer left on the row by
  an earlier right-click keeps it shown, which is why the layout test moves the mouse away
  first. Playwright is not in `[dev]`; installing it into a worktree venv makes the browser
  files run in the fast selection.
  `reference/gui-guide.md` passed the manual's 50 000-character page cap (50 274), so the top
  bar, File menu, Settings and action bar sections moved whole, unedited, into a fifth GUI
  chapter, `reference/gui-menus.md`; gui-guide is now 43 319 bytes. Every section a `?` box
  links to stays in gui-guide.

  *Questions for the maintainer.* (1) The ⋯ overlaps the gutter left of the atom name; is
  that placement right, or should it trail the row? (2) The space-group field's placeholder,
  "Number or symbol", is drawn in the mono face, as every typed field's is; your note on
  placeholders in mono covers it, and another runner owns that rule. (3) Is "U<sub>ij</sub>"
  with "Å²" beside the first row the label you want?

  Next: the maintainer's look at the matrix and the ⋯; then the swap.

- **2026-12-17** — frame, the start screen and Settings. The start screen shows the rietx
  lockup and the version again, above New project…. Settings now offers Density and Numbers
  beside the theme, as the prototype draws them. Density moves the words, the parameter rows,
  the bars and the tab strips together. Numbers can write every Parameters value plain. Both
  are kept with the person's settings, and both default to today's look. A placeholder in a
  number box is now set in the words' face, not in mono. PR #2348 carries this work.
  *Answers to Yue's three questions.* (1) The wordmark: on 2026-11-10 the maintainer said
  "drop the wordmark and other random infoslop (this comment could be generalised to more of
  the gui)". That was said of the header (WP-2214 row 3). Row 213 extended it to the start
  screen under the 2026-11-11 audit ruling, "Yes, work it out as you go". Row 213 is now
  marked amended, dated 2026-12-17; row 3 stands for the header. (2) Density and number
  format: no ruling dropped them. The maintainer ruled the dialog holds both (2026-11-07).
  WP-2215 built the theme alone and deferred the other two "with the first piece that draws
  what they change". No later piece took them up. (3) The monospace placeholder: a number box
  sets its value in IBM Plex Mono, as every number is. A placeholder takes its box's face
  unless a rule says otherwise, and none did.
  *Done*: `gui/src/next/Lockup.svelte` (the favicon's mark, held to it by
  `tests/test_manual.py`, beside app.css's `.wordmark`); the version under it in
  `Start.svelte`; inventory row 213 walked again (`tests/test_gui_inventory_browser.py`).
  `gui/src/lib/prefs.svelte.ts` (the choices, their words and readers); Settings' two rows;
  `Frame.svelte` reads and saves both through `/api/settings`; `next.css`'s
  `:root[data-density]` stops; `--row-h` lifted from `Params.svelte` to `next.css` (one line);
  `lib/numslot.ts` reads the Numbers choice; `lib/resize.ts:GRAPHS_MIN_BY_DENSITY`. The
  placeholder rule and `--sans-family` in `next.css`. STYLE.md § Type, § Spacing and density
  and § Numbers and words on screen; the manual's Settings section and the quickstart's start
  screen. `tests/test_gui_settings_browser.py` (3 cases, real clicks).
  *Settled by Claude*: (a) the choices are `ui` keys in `state_dir/settings.json` beside the
  theme, since they are about the person (WP-1044's rule); no `viz/theme.py` function, since no
  Python page reads them. (b) Each stop takes the prototype's values for the words, the rows,
  the top and status bars and the tab strips. (c) `--text-sm` and `--text-band` move one pixel
  a stop. STYLE says the steps scale with density, and it wins over the prototype, which holds
  its small text still. (d) `--text-xs` stays, since it sets a number inside a fixed 18 px ring.
  (e) Buttons and spacing keep their size, as the prototype's do. (f) Plain spells a tiny or
  huge value digit for digit, and an esd past twelve places sets the last place. (g) The
  version reads "Version X" in the muted ink under the lockup, as the prototype writes it.
  (h) Every placeholder takes the words' face, because STYLE makes every placeholder a word;
  the new page has no number-pattern placeholder.
  *Review* (`/code-review high --fix`): two findings, both fixed. Plain drew a value with a
  sub-1e-12 esd as zero (fixed by the review). Reading's wider graph strip (397 px) passed the
  382 px floor the frame stacks by, so a 742-758 px window overflowed; the floor is now
  measured per stop.
  *Not done, for a later piece*: Numbers reaches the Parameters panel only. The Interactive
  sliders (`lib/interactive.ts:fixFormat`) and History's comparison (`lib/history.ts:formatSide`)
  have formatters of their own; both sit in other runners' areas, so they were left and
  STYLE says so. Density does not reach the Pattern graph's title bar or the action bar, whose
  heights are literals in `Pattern.svelte` and `ActionBar.svelte`; the prototype moves its
  graph bar with density. The model panel's 360 px floor was not re-measured at Reading.
  *Measured* (`[dev]` venv plus python `playwright`, darwin arm64; other sessions' suites
  shared the machine, load 20-37): the fast selection on the tree merged with main at
  `522e05103`, 1 failed, 18902 passed, 559 skipped, 31 xfailed, about 17 min. The failure was
  the manual's 50 000-character page cap on `reference/gui-guide.md`, which main's own growth
  and the new Settings words together passed; the section was shortened and the row passes.
  No baseline was measured, so the count is not compared. The three added cases are the new
  browser file, 5.7 s together. vitest on the merged tree: 1271 passed in 82 files.
  svelte-check, ruff and vale clean (vale's 323 warnings are all on lines this branch did not
  write); `tests.reader_output` unchanged. Under load 65-128 earlier, vitest timed out 3-5
  cases in `App.test.ts` and `next/projectSwitch.test.ts`; main's own source timed out the
  same case under the same load. Two inventory sections failed once at load 128 (rows 244 and
  55) and passed alone.
  *Questions for Yue*: none new. The look of Reading and Compact is the prototype's; the review
  page can show both if wanted.
  Next: wire the Interactive and History formatters to the Numbers choice, and the graph bar and
  action bar to density, when those files are free.
- **2026-12-17** — equals (the value popover's `=` button, inventory row 94). A value in
  the Parameters tab can now follow a formula, as a spreadsheet cell can. The popover's
  `=` button, or a typed `=`, opens the formula. Numbers alone set the value. A straight
  sum such as `= 1 - La.occ` ties the value to those parameters. Any other formula reads
  user variables only. User variables have their own Add line under the last band, so a
  person can declare one, tie values to it and refine it, all from the GUI. The rest of
  the prototype's formula editor (the name list while typing, pointing at a value to
  insert its name, Make equal) is an open item above, about a day's work. PR #2351 carries
  this work.
  *Done*: `src/rietx/gui/formula.py` reads a typed formula with the package's own grammar
  (`params.expression`). A parameter's dotted name is swapped for a stand-in for the parse
  and back. A straight sum becomes `Refinement.tie(path, {source: c}, offset=k)`, numbers
  alone `set_values`, anything else `tie(expression=)`, whose verb refuses a name that is
  not a variable. `PATCH /api/params` gains two arms: `variables` (`add_variable` first,
  `remove_variable` last) and `ties` (a release before the values, a formula after the
  positions; a formula typed over a user tie releases it first). `POST /api/params/formula`
  runs one formula on `Refinement._trial(record=False)` and answers its kind, call and
  value, nothing committed. `gui/src/next/formula.ts` writes a stored tie back as the
  formula a person types (`tieFormula`, `formulaName`). `Params.svelte`: two pending maps
  (`tieEdits`, `varEdits`) in the draft, so undo and recovery carry them; Enter on a
  formula checks it on the server, keeps the editor open with the refusal, and shows the
  value it gives; a user tie opens as its formula with Untie; the Add user variable line
  shows even before the first variable; Delete variable in a variable's popover. The
  popover now stays inside the window. At the atom table's right-hand columns it ran past
  the edge, so its Untie could not be clicked (found by the walk; the limit rows had the
  same overflow). The walk's row 94 ties La Biso to a new variable, sees it open as `= Bm`
  with Untie, unties it and deletes the variable with real clicks; `GAPS` is empty.
  `gui-guide.md` § Parameters and `gui-power.md`'s routes say all of it.
  *Review*: `/code-review high --fix` on this branch's commits found seven defects and
  fixed all seven (`72d546ee6`): a retyped tie was refused as already tied; `= 10^400`
  was a 500; a number over a selection with one tied value was dropped; a variable deleted
  and re-added in one Apply was refused; a draft's variable edits were not pruned against
  the head; an unapplied variable left its pending edits behind; a label such as `O1'`
  opened as a formula the server cannot read.
  *Settled by Claude*: (1) the routes are two arms of `PATCH /api/params` plus a check
  route, not three committing routes: `gui/STYLE.md` says an edit is pending until Apply,
  and WP-2126 made Apply one all-or-nothing request. The alternative was a route per verb,
  committing at once. (2) The names a formula takes are the prototype's round 10 list,
  resolved on the server. (3) Visual values from the prototype: the formula editor at
  least 32 characters wide with a 2 px edge and the accent at 12 % as its tint, the
  pressed `=` in the same tint, the popover clamped to the window as the prototype's
  `placeVp` does. (4) While a formula is typed the popover says "A straight sum may name
  parameters. Any other formula reads user variables only." in place of the limit rows,
  which the prototype hid. The prototype showed the live value there instead, which waits
  on the name list.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright, macOS arm64, Python 3.12, this branch
  with main merged, load average about 30 from other runners): vitest 1266 passed in 83
  files; svelte-check 0 errors, 0 warnings; ruff clean; Vale 0 errors; reader output
  unchanged (exit 0); `test_gui_server.py`, `test_gui_manual.py`, `test_docs_consistency.py`
  and `test_gui_dist.py` 302 passed and 7 skipped; the 16 `tests/*_browser.py` files under
  `-n 4` 240 passed and 1 failed. The failure was the walk's row 170 reaching a row it
  expects to be out of reach, after this walk's row 94 had left La Biso at the variable's
  0.9. Row 94 now declares the variable at La Biso's own value and checks the value is
  unchanged at the end; the inventory file alone then passed 16 of 16. The full suite was
  not run: the change moves no measured number, and CI's fast matrix is the gate.
  *Next*: the open item above (the name list, point mode, Make equal, a variable's
  limits), in that order, since the name list is what makes a formula discoverable.
- **2026-12-17** — undo (⌘Z across a run, ruling (b)), and the Plan menu's two headings.
  PR #2349. ⌘Z now steps back across a refinement run and a merge, as across any applied edit.
  The stop at a run and its status-bar sentence are gone. Nothing leaves the history: each
  step is a checkout. The Plan menu now heads its groups "Plans" and "rietx presets", the
  prototype's words.
  *Done*: `gui/src/next/undo.ts` (`forward` replaces `editChain` and takes any node kind;
  `stepBack` returns the first parent of any node; `EDIT_KINDS` and `stopText` are gone;
  `WindowUndo.moved` takes a `jump` mark, and `markJump` sets it on a move already
  recorded); `Frame.svelte` (a run in flight is read as one
  move when it ends; History's moves are marked `jump`; the stop note is gone, and the
  status bar now shows only a refused checkout); `History.svelte` (its `onmoved` names the
  node it moved from and the one it moved to); `Menu.svelte` (`MenuHeading`, `MenuLine`, `menuBlocks`: a heading and
  the rows after it, up to the next separator or heading, render as one `role="group"`
  named by the heading); `Plan.svelte`'s plan menu. Recorded: the ruling's item above,
  `gui/STYLE.md` interaction rule 10 (ruling (c) marked replaced), `gui/CLAUDE.md`'s ⌘Z
  rule, and the manual's `gui-guide.md` § Plan and `gui-power.md`'s key table.
  *Settled by Claude* (each with its grounds):
  (1) At a merge, ⌘Z goes to the first parent. `Refinement.merge` records `[ours, theirs]`,
  so the first parent is the head the merge was made on. This is git's `HEAD^`. The
  alternative, asking which parent, puts a question in the way of every press.
  (2) A run made in the page is one ⌘Z step, however many stage nodes it makes. Undo takes
  back one operation in desktop software, and a run is one press of Refine. Before this,
  each stage node the run frame reported mid-run became its own step, so the count of
  presses depended on timing. Past the recorded steps (a node made before the page
  loaded), ⌘Z walks the tree one node at a time, since a node does not record which run
  made it.
  (3) A move made in History is still not undone; (b) does not make that rule wrong. Ruling
  (b) is about which nodes ⌘Z may cross. A History move is navigation and makes no node.
  ⌘Z steps back from where it landed, as before. Under (c) the rule held by the tree's
  shape alone. Under (b) a run counts as a forward move, so a Make current onto a later node
  would have looked like a run and been undone. History now marks its moves (`jump`), so
  the rule holds by where the move came from. History passes both ends of its move, since
  the run frame can report the new head before History's call returns
  (`WindowUndo.markJump`), and a branch at the head moves nothing. The alternative is to
  undo a Make current, which takes the head back to where History found it.
  (4) The report's Undo is unchanged: it moves the head to an earlier node, which is not a
  forward move, so ⌘Z steps back from there.
  (5) The menu heading's look, from the prototype and `gui/STYLE.md`: the section-heading
  type step (`--text-xs`) in the muted ink, no weight of its own, its words on the labels'
  left edge. The heading replaces the rule the menu drew between the two groups, as in the
  prototype. "Plans" shows only while a saved plan exists (the lead's brief). The heading is
  no row: focus, Tab and a click pass it by. The menu has no arrow-key or type-ahead
  navigation, so there was nothing there to skip.
  *Review*: `/code-review high --fix` found one defect, and its fix is a commit of its own.
  The run frame could report a History move before History said it made it, so the move
  was recorded unmarked and ⌘Z took it back. The fix marks the recorded move. The review
  noted one edge left: a branch at the head would mark the latest move. History now passes
  the head it moved from, so a branch at the head marks nothing.
  *Questions for the maintainer*: none.
  *Counts* (local, `[dev]` venv plus playwright, darwin/arm64, on main merged in, other
  runners working beside it): vitest 1266 passed in 83 files, 4 of them new (two in
  `undo.test.ts` net, two in `menuheading.test.ts`); svelte-check 0 errors. Browser:
  `test_gui_undo_browser.py` 2 passed (its run case added); the inventory walk and the
  layout file 85 passed. The run case fails with the run-folding line switched off (the head
  stops at a stage node, not at the run's start), and passes with it. pytest
  `test_gui_manual.py`, `test_gui_dist.py` (`RIETX_STALE_DIST=skip`),
  `test_docs_consistency.py` and `test_gui_server.py`: 300 passed, 7 skipped. The fast suite
  was not run locally: this branch changes no Python under `src/`, and its Python test
  edits are browser files, which CI does not run. CI's fast matrix is the gate. ruff clean;
  `tests.reader_output` unchanged; vale 0 errors.
  *Not covered*: past the recorded steps, a run made before the page loaded takes one ⌘Z
  per stage node. The old page (`/`) has no menu headings.
  Next: the other gap rows, the review page and the swap, as before. Nothing here waits on
  a ruling.

- **2026-12-17** — plot: four of Yue's review notes of 2026-12-17 are built on the rebuilt page.
  The ‹ › pan buttons now sit in line with the x tick labels, at the plot area's two edges, and
  no plot shrinks for them. A tick label under a shown button is not drawn. The Background
  graph's title says what it shows. The Interactive tab's sliders, under a laboratory source,
  now open on ranges that change the peaks visibly. Every tickbox on the page has one drawing.
  Peak picking's boxes differed because nothing drew them, so the browser's own blue box showed.
  PR #2339 carries this work.
  *Done*: `gui/src/next/Pattern.svelte` and `pattern.ts:panCovered` (the buttons' place, the
  labels giving way, the x hint ending where › begins, and every label drawn for a PNG or a
  copied image); `Background.svelte`'s title; `lib/interactive.ts:TYPICAL` and `CELL_SHIFT`,
  read under a lab anode (`labSource`, `next/instrument.ts:anodeOf`), with
  `tests/test_gui_slider_ranges.py` holding each number to `rietx.help`; one checkbox drawing in
  `next/next.css`, with the panels' own `accent-color` rules removed and a style test that
  refuses one; `gui/STYLE.md` § Plots and § Components; the manual's slider table
  (`reference/gui-guide.md`).
  *Why peak picking's boxes differed* (Yue asked): WP-2240 (37c5e2476) styled each panel's
  boxes in its own scoped CSS. The Parameters panel drew a pale box with an accent tick. The
  peak list filled the browser's box in solid orange. The picking settings' two boxes had no
  rule, so Chromium drew its default blue. No rule or ruling made them differ, and STYLE
  principle 3 says one register has one drawing. Two other readings of "ticks" were checked.
  The blue peak marks on the plot are ruled (STYLE § Plots, Yue 2026-11-08 and 11-09). The
  Peaks graph's window labels are its own drawing (PeakFits, WP-2240), not uPlot's ticks.
  *Measured* on the fluorapatite example after a fit, as the largest change of a peak window's
  profile over the slider's full travel, as a share of the peak's height. Old range, then new:
  U ×¼-×4 (3-24 %) to 0-0.05 (19-62 %); V ±0.41 (82-106 %, the peaks collapse) to -0.05-0
  (22-39 %); W ×¼-×4 (24-54 %) to 0.001-0.02 (32-59 %); X ×½-×2 (2 %) to 0.001-0.05 (35-36 %);
  Y ±0.64 (25-42 %) to 0-0.05 (13-32 %); zero shift ±1.28° (2.5 FWHM) to ±0.05° (0.6-0.8
  FWHM, 68-97 %); displacement ±0.1 mm about the fit to -0.05-0.07 (29-81 %); axial S/L 0-0.05
  unchanged (7-32 %), H/L 0-0.06 to 0-0.05 (7-34 %); cell ±5200 ppm (1.5-3.8 FWHM) to ±1000 ppm
  (0.3-1.6 FWHM); Lorentzian size ×½-×2 (37-39 %) to 0-0.3 (108-113 %), Lorentzian strain
  (16-49 %) to 0-0.3 (57-122 %); Gaussian size 0-0.41 to 0-0.05 (55-58 %), Gaussian strain
  (50-68 %) to 0-0.05 (19-52 %); scale unchanged. On the NAC synchrotron example (FWHM about
  0.007°) the lab ranges would widen a peak 5-60 times, so other sources keep the earlier
  ranges. Gates (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12,
  load 25-110 from other sessions): vitest 1272 passed in 82 files on the tree merged with
  main; svelte-check 0 errors; ruff clean; vale 0 errors; `tests.reader_output` exit 0. The
  fast suite, before main's last merge: 18887 passed, 565 skipped, 31 xfailed, 2 failed. One
  was the manual's 50 000-character page cap, which `reference/gui-guide.md` crossed once
  main's plan text landed; the slider text is now one table, and the page is 49 973. The
  other was a layout browser test reading main's committed dist, which this branch does not
  rebuild; on this branch's dist the layout, gui, apply and switch browser files gave 77
  passed. The walk and the peaks files gave 17 passed and 1 failed (row 55, below). The two
  added pytest cases take under 0.01 s.
  *Review*: `/code-review high --fix` found three, all fixed. The layout browser test waited
  for the old title. The title named a band where none is drawn; it now says `Background`
  there. A PNG or copied image taken while zoomed lost the end tick labels.
  *Gotchas*: the walk's row 55 (a peak row's hover lights the plot) passes on main by three
  corner pixels one grey level apart. No code wires a row's hover to the plot, on main or
  here, and on this branch the pixels match, so the check fails. Its premise needs a look
  before the swap. Frame's `widestFwhm` reads 0.64° on fluorapatite, where the true FWHM is
  about 0.14°, since merged lines inflate it; the non-lab ranges still use it.
  *Settled by Claude*: the typical ranges apply under a laboratory anode only, since help.py
  states them for a laboratory diffractometer. The cell travels ±1000 ppm, the top of help.py's
  cell typical range. Axial S/L and H/L start at 0, their default. Scale keeps ×½-×2. A label
  gives way when its ink comes within 4 px of a shown button, at 0.6 em a character. The x
  hint now ends where › begins, so the button's hover border never crosses it.
  *For the maintainer*: (1) the title words `Background and its esd band` are new words on the
  main surface. (2) help.py's typical V, −0.05 to 0, narrows the low-angle peaks towards the
  width floor at its low end on fluorapatite; help.py is unedited. (3) The Lorentzian size and
  strain sliders run 0-0.3 on a linear track, so the first tenth does most of the visible work.
  Next: the walk's row 55, then the remaining gap rows, the manual and the review page.
- **2026-12-17** — file group: the File menu's two notes from the maintainer's review of screen 16.
  The File menu now has Show in Finder. It shows the project's folder in the platform's file
  manager. On Windows the row reads Show in File Explorer, and on Linux Open containing folder.
  Under `rietx gui --scratch` it shows the scratch copy and says so. File › Export now writes the
  model as a TOPAS, FullProf, GSAS-II or GSAS input, through the package's own writers. Each row's
  tooltip says what its file leaves out. A writer that cannot state a field refuses, and the
  dialog shows its words. Show in Finder was absent because WP-2133 (its decision 13) judged it
  impossible from a web page. The server is on the same machine, so it can run the command. PR
  #2347 carries this work.
  *Done*: `POST /api/project/reveal` (`src/rietx/gui/session.py:GuiSession.project_reveal`,
  `reveal_command`): `open -R` on macOS, `explorer /select,` on Windows, `xdg-open` on the
  folder holding the project elsewhere. It takes no path from the request and a run does not
  refuse it. `project_doc` gained `scratch_of`, set by `server.main` on `--scratch` and keyed on
  the session's `Project` object, so a rename keeps it and opening another project ends it.
  Four export kinds, `topas`, `fullprof`, `gsas2` and `gsas`, each answered from the model
  (`_EXPORT_MODEL_ONLY`) and refused for a Le Bail or Pawley project. They call
  `write_topas_inp` (a whole input with `free=` the refinement, TOPAS's scale, the data cropped
  to the project's limits and written beside it as `.xye`), `write_fullprof_pcr` (with
  `write_zero_shift=True`), `write_gsas2_phase_cif` with `write_gsas2_instprm`, and
  `write_gsas_exp` with `write_gsas_prm`, as `examples/guides/foreign.py` does after a fit. Both
  files are written into a temporary folder beside the target and moved into place together, so
  a refusal leaves neither. The answer carries `files` and the writers' `notes`; the Console
  prints the notes. `lib/filemenu.ts` holds the rows, each tooltip from its writer's docstring;
  the manual's File menu and route tables name them.
  *Settled* (each a call a reviewer could make the other way):
  1. The row's words: "Show in Finder" on macOS (the prototype's row, Apple's own wording);
     "Show in File Explorer" on Windows (the prototype's verb with Windows' name for the
     program, as VS Code's "Reveal in File Explorer" names it); "Open containing folder" on
     Linux (VS Code's Linux label, and what `xdg-open` does, since it selects nothing).
     Alternative: the prototype's "Show in Explorer" and "Show in folder".
  2. One row per program, the second file written beside the first under its stem.
     Alternative: two rows each for GSAS-II and GSAS.
  3. The program rows need a Rietveld project. The writers state atoms and none has a form for
     Le Bail or Pawley intensities, so the file would compute a Rietveld model on the
     placeholder atoms. Alternative: write the structure anyway.
  4. FullProf is written with its zero shift (`write_zero_shift=True`), whose convention is
     measured against FullProf 8.20 in the writer's docstring. Alternative: the writer's
     default, which refuses a non-zero zero shift.
  5. TOPAS's file is named `<project>_topas.inp` by default (the review's fix), so its data
     file is never the measured `<project>.xye` beside the project.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright-core in the scratch folder, macOS arm64,
  Python 3.12): `tests/test_gui_file_menu.py` 31 passed, 17 of them added (28 s in one local run); vitest 1257 passed in 82 files; svelte-check 0
  errors; ruff clean; vale 0 errors; the reader output unchanged. The fast suite ran once on the tree merged with main, under the serial lock at a load average of 30 to 53, in 1 h 9 min: 18641 passed, 573 skipped, 6 failed, 23 errors. One failure was this branch's: `reference/gui-guide.md` crossed the manual's 50 000-character page cap by 45, and the paragraph was cut. The 23 errors were the manual build's 300 s timeout under that load; the manual rows passed when rerun (the manual, help, API, GUI-manual and docs-consistency files: 195 passed, 1 skipped, two workers). The other five failures passed alone (the two `test_gui_dist.py` rows under CI's `RIETX_STALE_DIST=skip`).
  One chromium pass with real clicks on a `--scratch` copy of the fap example, the reveal
  command stubbed: the Export submenu lists the four rows with their tooltips; TOPAS wrote
  `fap.inp` and `fap.xye`; FullProf refused, naming axial divergence; Show in Finder ran
  `open -R` on the scratch copy and the toast said "Showing the scratch copy". Browser tests do
  not run in CI, and this branch adds none.
  *Review*: `/code-review high --fix` found three faults and fixed all three. A first file
  named as its companion (`x.xye` for TOPAS) was written over by it. TOPAS's default name put
  the measured pattern one Replace away from being overwritten. A GSAS file name the `.EXP`
  title card cannot hold (`α-Fe2O3`) refused the export over a field nobody set.
  *Gotchas*: the brief's premise that TOPAS has no writer was stale. `write_topas_inp`
  (`src/rietx/io/projects/topas.py`) writes a whole input, so the TOPAS row is built and no
  writer WP is owed. The FullProf writer refuses both shipped examples: fap for its axial
  divergence, nac for its synchrotron polarisation (0.99). The row stays, and its refusal is
  the writer's honest answer. The File menu is `gui/src/panels/FileMenu.svelte`, not under `gui/src/next/`. It is
  shared with today's page, so today's page gains the rows too until the swap.
  *Questions for the maintainer*: (a) the program rows sit last in Export, after a rule; the
  prototype has no such rows, so the place is a layout choice. (b) Should FullProf export
  stay offered when its writer refuses most lab and synchrotron projects (axial divergence,
  polarisation)? Mapping rietx's axial divergence onto FullProf's S_L/D_L pair is writer work,
  not GUI work.
  WP-2133 is closed. Its decision 13 and its Non-goals line gained an *amended 2026-12-17*
  mark: a correction to its own record, which asks for no work.
  Next: the maintainer answers (a) and (b); nothing else in this group is open.
- **2026-12-17** — plans (named plans and ⌘Z), the maintainer's rulings of the day. A plan can
  now be saved under a name and reused in any project on the computer. The Plan menu lists the
  saved plans above the presets, saves the plan on screen under a typed name, loads one as
  picking a preset does, and deletes the one the project holds a copy of. ⌘Z now goes past the
  pending edits: it checks out the node before an applied edit, ⇧⌘Z checks it out again, and
  at a refinement run it stops and the status bar says to use History. Nothing leaves the
  history. PR #2338 carries this work.
  *Done*: `src/rietx/gui/named_plans.py` (the store: `plans.json` in the state directory,
  `{"format_version": "1", "plans": [{"name", "saved_utc", "plan"}]}`, `plan` exactly as
  `PlanSpec.model_dump(mode="json")` writes it; another major version or an unreadable file
  is refused and never written over; names compare without case or edge spaces; a preset's
  name or title is refused; writes take turns under a lock, each through its own temporary
  file and `os.replace`); `GuiSession.saved_plans`, `saved_plan_save`, `saved_plan_delete`
  and `plan_put`'s `{saved}` arm, with the routes in `gui-power.md`'s table; `Plan.svelte`'s
  menu rows, the name form (`Ask`) and `named`, the saved plan whose copy the project holds,
  matched on every field; `undo.ts`'s `HEAD` steps (`moved`, `walked`, `forgetBehind`),
  `editChain` and `stepBack`; `Frame.svelte`'s head watcher, `nodeStep` and the status
  bar's sentence. The walk's row 104 now saves, loads and deletes a plan with real clicks
  and leaves the gap list; `tests/test_gui_undo_browser.py` applies an edit, undoes it,
  redoes it and stops at the run with real keys. The manual (`gui-guide.md`,
  `gui-power.md`), `gui/STYLE.md` interaction rule 10 and `gui/CLAUDE.md` § Shell and
  layout say how ⌘Z behaves now.
  *What ⌘Z does at each kind of node*: a pending edit is taken back first, newest first, as
  before. An applied edit (a `set_value`, `set_vary`, `set_tie`, `set_variable`,
  `set_hold` or `edit_model` node) is taken back by checking out its parent; one Apply
  that wrote several nodes is one step while the page saw it happen, and one node per
  press after a reload. A run (a `stage` node) and a merge stop ⌘Z, and the status bar
  says "Use History to undo past a refinement run." (or "… past a merge.") for five
  seconds. A branch point is passed like any node: ⌘Z steps back onto it, ⇧⌘Z returns to
  the child it came from, never to another branch, and a new edit there starts a new
  branch and clears the way forward. A move made in History (Make current, Branch here,
  the report's Undo) is not itself undone; ⌘Z steps back from where it landed.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12, on
  this branch merged with main, load average 100-120 from other runners): vitest 1260 passed
  and 2 failed in 82 files, the two being `projectSwitch.test.ts` timeouts that pass alone
  (2 passed); svelte-check 0 errors, 0 warnings; ruff clean; Vale 0 errors; reader output
  unchanged; `test_gui_named_plans.py` 6 passed (new), with `test_gui_manual.py`,
  `test_docs_consistency.py` and `test_gui_server.py` 295 passed, 1 skipped; browser files
  eight files on the rebuilt page (the walk, layout, undo, apply, recovery, switch, console and peaks files) 97 passed and 1 failed in one run (three workers, about 19 min). The failure was the new undo case: its first ⌘Z came while Apply was still in flight, when ⌘Z waits. The case now waits for Apply to end, and passed alone (1 passed). Browser tests do not run in CI, so these are local counts. vitest gained
  7 cases (3 in `Plan.test.ts`, 4 in `undo.test.ts`); pytest gained 7 (6 server cases, 1
  browser case). The fast suite did not run locally: the machine was at a load average over
  100, and CI's fast matrix is its run.
  *Review*: `/code-review high --fix` found six faults and fixed all six in one commit. A
  second ⌘Z during a checkout used up a step. ⌘Z during an Apply could check out a node
  between the Apply's own nodes. A saved plan could carry a stage budget under one iteration
  past the refusal a typed plan meets. Two saves at once could publish a half-written file.
  Two saved plans differing only in a setting the tab has no box for were matched as one.
  A load that started before a save put the older list back. None has its own new test.
  *Settled by Claude* (listed for review): the store is one file rather than one file per
  plan, since names then need no filename rules; a saved plan's name is refused when it is
  taken, rather than offering to replace it (the route takes `replace`, the menu does not
  use it); the saved plans sit above the presets behind a rule, the prototype's order,
  without the prototype's two headings, since `Menu.svelte` draws no heading row; the
  form's default name is the prototype's "My plan"; Delete this plan acts at once and
  cannot be undone, as the project keeps its copy and Save as new plan… brings it back;
  "Revert to the saved plan" now reads `Revert to “<plan name>”`, the prototype's words,
  since "saved plan" now names something else; loading a saved plan echoes
  `p.doc.plan = rx.PlanSpec.model_validate_json(...)` in the Console, as Apply does, and
  saving or deleting one echoes a comment, since no Python verb does either; ⌘Z's stop
  sentence goes in the status bar's run slot, empty at rest, for five seconds; a move made
  in History is a stop for the step that recorded it and not undone, so ⌘Z never moves the
  head forward. The alternative for the last is to undo a Make current by checking out the
  node it left, which can carry the head back across a run.
  *Questions for the maintainer*: (1) the plan menu draws no heading over the saved plans
  and the presets, where the prototype has "Plans" and "rietx presets"; should the shared
  menu gain a heading row? (2) The stop sentence's words, "Use History to undo past a
  refinement run.", are new on the surface.
  *Not covered*: a peak edit applied from the Text tab is still undone out of order (G3's
  declined case); the old page (`/`) has no named plans.
  Next: the manual's screenshots of the plan menu (`plan-ladder`) are retaken with the
  swap; the other gap rows, the review page and the swap go on.
- **2026-12-17** — design, the point background. Yue asked again for a background drawn
  through points the user places. It needs a decision before any build, so it is filed as
  WP-2382 with the practice survey, a measurement and the decision brief. Nothing on the page
  changes, and the swap does not wait on it.
  *Done*: WP-2382; a section in `docs/practice.md` (seven programs); the probe in
  `docs/wp/2382-probe/`; the task above; a pointer in the milestone record.
  *Settled*: none on the page. *Questions for Yue*: the three in WP-2382's brief (the option,
  linear or cubic, the names). Docs only, so no GUI gate ran. PR #2336.
- **2026-12-17** — G3, the frame and app-wide behaviour. Seven of the walk's gap rows are closed on
  the rebuilt page: 6, 13, 117, 178, 236, 242 and 251. ⌘Z now takes back the newest edit in the
  window, whichever panel made it: a pending parameter value, a slider, the fitted range or an
  excluded region, a plan edit or a peak edit. ⇧⌘Z makes it again. An edit that has been applied
  is a history node and leaves this undo; History's Restore takes it back, as before. The palette
  now holds the first GUI's commands that had no home, a command per tab, and the File menu's and
  the shown graph's menu rows. The model width and the console height are kept with the project,
  the project name's tooltip names its data file and point count, every `?` box names ⌘K at its
  foot, and the Series Patterns table shows each file's 2θ range and σ source. One question is
  left for the maintainer, below. PR #2320 carries this work.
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

- **2026-12-17** — G2 (Parameters, the plan and atoms), PR #2318. Four of the walk's gaps
  are closed, and the fifth waits on a decision. Under Staged plan, a Parameters group now
  shows the number of the plan stage that frees it where its box was, and a click on that
  number opens the stage in the Plan tab. A stage's Fix row has its own + Add. Ticking
  Anisotropic ADPs opens the atom's U^ij rows under it in the atom table, and the Delete key
  on a selected atom row deletes the atom. Save as new plan… is not built: it needs somewhere
  to keep named plans, and rietx has none. Next: the maintainer answers the two questions
  below; the other gap groups (G1, G3) and the manual go on meanwhile.
  *Done*: row 110 (`Plan.svelte`, the Fix row's `+ Add` opens the picker on Fix); row 131
  (`Params.svelte`, `selectAtom` and `atomKey`: a click selects the row and focuses it,
  Delete or Backspace runs the atom menu's own delete, one history node, and nothing while
  edits are pending, with the reason in the panel's refusal line); row 130
  (`lib/paramtree.ts:atomAdp`: the u11-u23 rows and the ADP DOFs leave the family group they
  fell into and sit under their atom, one row per DOF labelled by the component it moves
  with coefficient 1, the rest folded as `U₁₁ = U₂₂ = 2U₁₂, U₁₃ = U₂₃ = 0`); row 97
  (`Params.svelte:stageBadge`, read off `GET /api/plan/resolve`'s `frees` and `fixes`,
  which the Plan tab hands up through `onresolved`; the badge's drawing moved from
  `Plan.svelte` to `next.css`, one register for both panes; a group no stage frees shows a
  dashed dash whose reason opens through `Help`, never a tooltip). The walk's rows 97, 110,
  130 and 131 move from gap to reached, each probe with real clicks; the 130 and 131 probes
  now put the project back (the tensor off through the menu, the deletion by a checkout,
  then a refit), where before they left it changed for later probes.
  *Review*: `/code-review high` found four defects in rows 130 and 131 and all four are fixed
  in one commit: Delete pressed in an atom row's own box or value deleted the atom; shift-click
  across U^ij values threw; a U^ij fold under a search could call a component zero; and a U^ij
  row could vanish before the site facts loaded. Nothing was declined.
  *Measured* on the merged tree (this branch with main merged on 2026-12-17), `[dev]` venv,
  darwin/arm64, under shared load (load average about 60-70, other suites running): vitest
  1231 passed in 79 files; svelte-check 0 errors, 0 warnings; the browser files
  (`tests/*_browser.py`, which CI does not run) 239 passed and 1 failed, the walk's keys
  section on row 244 timing out waiting for a dialog, which passed alone (1 passed, 37 s);
  the fast suite 18892 passed, 559 skipped, 31 xfailed, 1 error, the error being the manual
  build's 300 s timeout in `test_help.py::test_every_anchor_resolves_in_the_built_manual`
  under load (no file under `docs/docs` changed here). No pytest test was added: the walk's
  rows moved from gap to reached inside existing cases, and vitest gained 12 cases. Reader
  output unchanged.
  *Gotchas*: with the default refine choice (Staged plan) the group boxes are badges, so a
  browser case that ticks a group's box chooses As ticked first (two cases changed:
  the walk's rows 86-88, and the background-group case in `test_gui_layout_browser.py`).
  A symmetry-zero U^ij component is stored as round-off (−3.9×10⁻¹⁹ Å² on LaB6's La after
  `AnisoU.isotropic`), so the fold's rows leave the zero components out and the fold's last
  clause says they are 0.
  *Settled by Claude*, each under a written rule: the badge replaces a group's box only (group
  heads and the atom table's Position, Occ and Biso heads), since WP-2126, the milestone's
  owed list and inventory row 97 all name the group toggles; the alternative is the
  prototype's, which replaces every row's and cell's box too (question 2 below). Atom-row
  selection takes the selection tint the Candidates and Series tables use. Delete on a
  selected atom acts at once and History's Restore brings it back (`gui/STYLE.md`
  interaction rules 10-12, as the menu's Delete already does); ⌘Z does not yet undo it,
  which is row 117's work (G3). The U^ij rows are the panel's ordinary rows with the fold
  the cell uses (`gui/STYLE.md` § Type, held rows fold into the crystallographer's
  notation); the prototype draws no ADPs. *(Amended 2026-12-17 by the maintainer's ruling on question 3:
  a 3 × 3 matrix, tied elements greyed and named.)* An ADP DOF offers no limits, as a coordinate DOF
  does not. The Fix row's `+ Add` exists only while the stage fixes something, as the
  prototype draws the Fix row only then (principle 2).
  *Questions for the maintainer*: (1) Row 104. Where should a plan saved under its own name
  live: in rietx's state directory beside the settings (every project on the machine sees
  it), or in the project? Either is a new stored file, so it is yours to choose. Lean: the
  state directory, since a named plan is reused across projects, as TOPAS users reuse `.inp`
  macros. (2) Row 97. Should the badge stand in for every box in plan mode, rows and atom
  cells too, as the prototype draws it? Built narrower: with Staged plan the default refine
  choice, the prototype's reading leaves the default Parameters panel with no checkboxes at
  all. Lean: keep it to the groups.

- **2026-12-17, manual** — The manual's GUI chapters now describe the rebuilt page as it will be
  served at `/`, a fourth chapter holds the two workflows, and every screenshot is retaken from
  it. The manual item stays open for
  two things: `make_screenshots.py` drives `/next` until the swap (`PAGE = "next"`, one line the
  swap's PR sets to `""`), and the text already describes the gap tasks above as built, so the
  shots they change are retaken when they land. Next: each gap PR that changes a shot listed
  below reruns `make_screenshots.py`; the swap's PR sets `PAGE = ""`, retakes, and ticks the item.
  PR #2321 carries this work.
  *Done*: `start/gui-quickstart.md`, `reference/gui-guide.md` and `reference/gui-power.md`
  rewritten, and a fourth chapter, `reference/gui-workflows.md`, for the Peaks and indexing and
  Series workflows, since the guide passed the manual's 50 000-character page cap with them (History's Graph and Table views with the menu words; § How a Refine ran with the
  title-line words, the status bar, the Console's plan line and the Plan tab's one-stage row;
  the Peaks and indexing and Series workflows step by step; the keyboard and the command
  palette); the panel corpus written from `next/tabs.ts` and the built workflows, so the
  partition test names every graph tab, model tab, bottom tab, workflow and step; three `?`
  box anchors moved to the new headings (`next/helpbox.ts`, held by `HelpBox.test.ts`); eight other pages
  that described the old shell; `make_screenshots.py` rewritten for the new page (15 shots
  in four phases: empty, fitted, refitted, forked); 30 PNGs retaken, eight old ones removed.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12):
  `test_gui_manual.py`, `test_manual_api.py`, `test_docs_consistency.py` and `test_manual.py`
  154 passed, 1 skipped, on the final tree; vitest 1214 passed and 5 failed under the
  screenshot run's load, the five passing alone (73 passed in their five files), and
  `HelpBox.test.ts` and `tabs.test.ts` 6 passed after the anchor change; svelte-check 0 errors;
  the manual builds under `-W`; Vale 0 errors; reader output unchanged; after the review,
  `test_gui_series_trace.py` and `test_gui_manual.py` 22 passed. The fast suite started through
  the machine-wide queue but reached 11 % in 15 minutes at a load average of 28 (other
  runners' browsers and builds), so it was stopped and CI's fast matrix is its run.
  *Review*: `/code-review high --fix` found two faults and fixed both. The quickstart's rewrite
  had dropped the series strip's table of marks, which `test_gui_series_trace.py` reads; it is
  back in the workflows chapter under § The trace. The screenshot script would have
  photographed a page whose Refine ran no fit; it now raises.
  *Left for the swap*: tutorial 03 (`examples/tutorials/03_peaks_indexing_pawley.py`) describes
  the old Peaks tab's gestures and links the stable manual, so it changes when the swap ships.
  *Shots a gap PR may change*: G1 (#2319) merged after the shots were taken, and none of them
  shows its rows (no candidate, no zoom, no empty pattern), so they stand; `parameters` (rows 97,
  130, 131);
  `plan-ladder` and `refit-plan` (rows 104, 110); `empty-state` (row 6's tooltip does not show).
  No shot covers Series (row 178).
  *Gotchas*: the bottom panel opens 200 px tall, which shows three History rows, so the script
  drags its sash to 520 px for the bottom panel's shots; the Report fetches on first show, so its
  shot waits for the loading line to go.
  *Settled by Claude*: the `?` boxes for Peaks, Structure and the Peaks and indexing workflow
  link `the-peaks-graph`, `the-structure-graph` and `peaks-and-indexing`, the headings the
  sections now carry; `(peaks)=` stays as a label, since tutorial 03 links it on the stable
  manual. The guide keeps a short Peaks and indexing section and a Series section, so those
  boxes land on a link to the workflows page. The rule choosing polyhedra and bonds moved from
  the guide to `reference/figures.md`, which `render_structure` shares with the viewer. The guide
  stands at 49 168 characters, close to the cap. The chapters name
  the gap tasks' features as built, since the WP describes the page complete. Where a
  control has no field term, the chapters quote the page's own words and coin none.
  *For Yue*: none from this item.

- **2026-12-17** — G1, the Pattern graph and File › Export. Six of the walk's gaps are built,
  and the walk now reaches each of them with real clicks: 199 of the 233 live rows, up from 193,
  with 13 gaps left. File › Export lists the Pattern graph's and the Structure graph's pictures,
  so a person who never right-clicks a graph still finds them. The Pattern graph's key names a
  chosen indexing candidate as `#n`, and hovering a candidate row draws that cell's lines before
  the click. ‹ › move a zoomed pattern sideways, and the graph's empty state offers Refine.
  PR #2319 carries this work.
  *Done*: Export › Pattern plot (PNG)… and Structure image (PNG)… (rows 36, 79; row 225's Pattern
  plot half), handed to the shared File menu as an optional list (`lib/filemenu.ts` `pictures`),
  each saved by its graph's own writer after `Frame.svelte`'s `savePicture` brings that graph
  forward, as the Report's framing does; the key's `#n` entry, a switch like the other curves
  (row 38); ‹ › (row 49); the empty state's Refine (row 54); the hovered candidate's lines,
  dashed in the chosen lines' grey, fetched once per row per answer (row 56). The walk's six
  `GAPS` lines are gone and its probes act: Export › Pattern plot from the Peaks graph downloads
  `pattern.png`, Export › Structure image from the Pattern graph opens Save image, › moves the
  zoomed picture, and the empty state is made by answering the curves route with `NO_RESULT`.
  *Measured* (rietx 1.15.0.dev0, `[dev]` + playwright 1.66.0, macOS arm64, Python 3.12, load
  average 33-60 from other sessions): the walk's pattern, graphs, fresh, keys and indexing
  sections pass, rows 36, 38, 49, 54, 56 and 79 reached; row 244 failed once under that load
  and passed alone on the rerun. vitest 1226 passed in 80 files (1217 before, 9 added); svelte-check 0
  errors. Every `tests/*_browser.py` file, on the final tree at the same load:
  the walk and the layout tests 84 passed and 1 failed, row 55 (a peak row's hover), which this
  branch does not touch, and that section passed alone; the other twelve files 152 passed and
  1 failed, today's 3D viewer drawing nothing, which passed alone. Browser tests do not run in
  CI, so these are local counts. The fast suite did not run locally: the branch changes no
  Python outside a browser file, which skips without playwright.
  *Review*: `/code-review high --fix` found three faults and fixed each, with a test for
  two: an Export request made while its graph had nothing to draw saved a picture unasked after
  a later run; a hovered row's dashed lines outlived a search that replaced the table; a failed
  lines fetch was remembered until the next answer.
  *Settled by Claude* (under `gui/STYLE.md` and the prototype; the review page of precondition 4
  shows each): the labels Pattern plot (PNG) (the prototype's) and Structure image (PNG) (the
  same form), after the server's files behind a rule and ahead of the Console's script, as the
  prototype orders them; choosing one brings its graph forward (`frameWindow`'s precedent), and
  Structure image opens that graph's own Save image choices rather than saving at once; neither
  waits on a run in flight, as the graphs' own items do not; Structure image is greyed with no
  phase and outside Refinement, its tooltip saying why. The `#n` entry follows the compared
  node and precedes Preview, its swatch a full-height line in `--line-strong`, the chosen lines'
  ink; a newly chosen candidate arrives drawn, and Show only the data hides it. The hovered lines
  are dashed (§ Interaction, rule 9: a hover previews the click). ‹ › take the icon-button
  register, not the prototype's smaller bordered box (principle 9), pan by half the view as the
  prototype's do, and stop at the pattern's ends; they keep their place hidden where they cannot
  move. The empty state's Refine is an outlined button, since the action bar holds the window's
  one primary, and a series member, which is no fit to refine, gets none. `panels/FileMenu.svelte`
  is shared with today's page and gained optional props rather than moving under `next/`, as
  WP-2212 and WP-2243 did; today's page passes none, and a vitest holds its list unchanged.
  *For the maintainer*: the prototype puts › at the plot's lower-right corner. Here the plot's
  right margin is about 23 px, narrower than a button, so › stands just before the x axis's
  "° 2θ" hint, about 60 px in from the corner; ‹ is at the lower-left corner as drawn. Moving it
  to the corner means widening the right margin or shrinking the button. It is on the review
  page with the rest. *Amended 2026-12-17 by Yue's answer (the plot group's entry above): ‹ and ›
  now sit in line with the tick labels, inside the plot area's edges.*
  *Gotchas*: a graph's picture needs the graph mounted, and every graph tab unmounts when it is
  not shown, so a request bumps a counter a tick after the switch; a request already standing
  when a graph mounts is an old one and saves nothing. The walk's row 54 needs the curves route
  intercepted, since a project with a pattern always draws it.
  Next: G2 and G3's rows, then the manual, the review page and the swap.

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
