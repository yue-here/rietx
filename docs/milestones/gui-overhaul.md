# gui-overhaul — the GUI redesigned around the pattern and the model

**Opened 2026-11-08** by the maintainer, who chose the first piece that evening. **Turned into a
rebuild on 2026-11-11** (§ The rebuild). [`../ROADMAP.md`](../ROADMAP.md) § gui-overhaul carries
the short prose, and the WP index lists the rows. The block 22xx is claimed for the pieces after
the first. The first piece is WP-2123, numbered before this record was written.

Narrative about the WPs below goes to the record of the release in flight,
[v1.15](v1.15.md) today, as for every other WP (protocol rule 5).

## Scope

The maintainer dislikes the GUI's current look: too much information at once, dense rows,
boxes and chips with no clear purpose, and controls whose purpose is unclear (ruled
2026-11-06). The website and the manual are the reference for the new visual language. The
redesign was worked out between 2026-11-06 and 2026-11-08 in twelve rounds of prototypes the
maintainer reviewed on screen. Each WP restates the designs it builds and the ruling each
rests on, dated, because the prototypes are not published.

The order the maintainer accepted on 2026-11-06: redesign inside today's `rietx gui` first,
then agent access, then a downloadable desktop app (Tauri, for people who do not use Python,
unsigned for now), then a browser build. This milestone is the first of those four.

Every piece is judged against `gui/STYLE.md`, the style guide WP-2142 writes. The maintainer
ruled on 2026-11-09 for "a consistent style that hews very close to the workshop version",
achieved through a concise guide that states each rule's motive, so a piece completes what the
prototype left unfinished by the guide rather than by copying the prototype.

## The rebuild

On 2026-11-11 the maintainer ruled, on a brief, to rebuild the GUI's front end from the
prototype, beside the old GUI, instead of porting it piece by piece. In his words: "What I want
is the new gui to look and feel like the prototype. I'd like you to find elegant ways to include
the extra features of the current gui into the new one in a visually uncluttered way. For
example, the many buttons above and below the main panels should be hidden and accessible
according to UI design best practice. At the moment, I feel that we're litigating every small
change to the old gui." The evening before he had said "a large part of the redesign is
concealing a lot of these cluttered buttons", and asked to "drop the wordmark and other random
infoslop (this comment could be generalised to more of the gui)".

The rebuild keeps the Python server and its routes, the logic layer in `gui/src/lib`, the chart
module and the colour tokens in `src/rietx/viz/theme.py`. It replaces the shell and the panels.
The new front end is a second page of the same build, served beside today's at `/next`
(`rietx gui --new` opens it), and may be incomplete until it reaches parity. Then it replaces
today's page. The rule that every merge leaves every panel reachable moves from each merge to
that swap.

[WP-2214](../wp/2214-the-gui-rebuild-plan-and-inventory.md) holds the plan and an inventory of
every feature of today's GUI, each given its home in the new design, with five placements waiting
on the maintainer. The pieces, in order, each a screen or a workflow judged whole beside the
prototype at 1440 × 900:

| Piece | WP | What it builds |
|---|---|---|
| R1 | [WP-2215](../wp/2215-the-frame.md), merged 2026-11-11 (#1534) | the frame: the `/next` page, top bar, status bar, side and bottom panels, the workflow and File menus, Settings, the command palette and keys, one menu and context-menu component; the start screen, New project and the Console mounted in it |
| R2 | [WP-2216](../wp/2216-the-refinement-window.md), merged 2026-11-11 (#1537), polish 2026-11-17 (#1538) | the refinement window: the Pattern graph (legend gutter, view menu, the fitted range and excluded regions as plot objects, the plot's context menu), the Parameters tab with the phase and atom menus, the action bar with one Apply, and the recovery offer for the edits it brings (moved from R1 by WP-2215) |
| R3 | [WP-2218](../wp/2218-hand-fitting-and-the-other-graphs.md), merged 2026-11-18 (#1673) and 2026-11-19 (#1680, #1683, #1684) | hand fitting and the other graphs: the Interactive tab, the Peaks, Background and Structure graphs, the Instrument dialog |
| R4 | [WP-2231](../wp/2231-the-plan-and-text-tabs.md), in flight | the Plan tab with Free and Fix rows, and the Text tab whose edits ride the action bar |
| R5 | [2211](../wp/2211-the-history-table.md), [2212](../wp/2212-console-lines-by-kind.md), [2247](../wp/2247-the-report-tab.md) | History as a table, Console lines by kind, and the report |
| R6 | [WP-2240](../wp/2240-the-peaks-and-indexing-workflow.md), merged 2026-11-23 (#1788, #1791, #1792) | the peaks-and-indexing workflow in four steps |
| R7 | [WP-2243](../wp/2243-the-series-workflow.md), closed 2026-12-16 (#2294) | the series workflow in four steps, with Trends and Map, and the scrubbing of WP-1317 redesigned into it, from loading the patterns to the output (§ R7 carries the series scrubber, § R7 is designed from loading to output) |
| Swap | [WP-2378](../wp/2378-the-gui-swap.md) | `/` serves the new page; today's shell and the panels nothing imports are deleted; the manual's GUI chapters rewritten and their screenshots retaken; File › Export gains the structure image (inventory row 79), with the POV-Ray, glTF and SVG writers as they land (#1667 item 1), which R3 offers only on the canvas's menus while the File menu is today's panel. Its PR waits on the maintainer, since it deletes |

The maintainer reviews whole screens beside the prototype at each piece's end, and never single
values. A small visual value is settled under `gui/STYLE.md` and listed in the PR. A piece's
earlier PRs merge on green, and its last waits on his look.

### R7 carries the series scrubber

On 2026-11-21 the maintainer ran PR #1395 (WP-1317, the series scrubber) on a planted
40-pattern series. The ruling, in the maintainer's words: "The fundamental idea is sound, but we need to bring it into the
new gui." And: "We will need to fully re-design the UI however." So R7 delivers what WP-1317
does, in a UI designed for the new GUI. It ports nothing from #1395's panel. The workshop's
round 12 (8 November) predates that PR, so its Series design does not cover these features.

The server half carries over, as the rebuild keeps the routes. Once #1395 merges, R7 reuses
three things from it. The first is the `trace` key of `GET /api/series/result`. The second is
`gui/series.TRACE_VOCABULARY`, the one statement of which result fields mark a pattern. The
third is the curves and history routes' member lookup by the entry's own index (#1396). Before
that fix, every pattern after a failed one showed its neighbour's fit.

What WP-1317 does that the round-12 design lacks:

| # | Feature in #1395 | The nearest thing in round 12 |
|---|---|---|
| S1 | The series coordinate drawn against the pattern index, failed patterns included | Trends' "Against" switch; the Map's rows |
| S2 | Marks for failed, unrecovered and reseeded patterns, read from the result; a code with no row drawn under its own name | the per-pattern table's status; a warnings list |
| S3 | A bar per pattern counting its own fit's findings, so a cluster shows where the fits changed | the selected pattern's warnings |
| S4 | The shown parameter's largest step, shaded between its two patterns | a summary row naming the largest step, with Plot it |
| S5 | Drag along the series to move the pattern view, with the zoom and hidden curves kept | selection by click, ‹ ›, ↑ ↓ and Map row; a 2θ zoom shared by Map and Pattern |
| S6 | ← → step, Home and End jump to the ends, a key skips a pattern with no fit, and a note names a failed pattern a drag lands on | ↑ ↓ only |
| S7 | A hover tip: label, coordinate, Rwp and findings | the Trends tooltip |
| S8 | A key giving each mark's meaning and the field it reads | the Trends legend |
| S9 | The trace is a slider to a screen reader, its value naming the pattern | not stated |

Round 12 also draws a ring for the second walk's value (its call 4), while #1395 draws a ring
for a reseeded pattern. The redesign gives each one glyph.

What stays out: WP-1317's external annotations (a typed transition temperature, a beam dump),
deferred until a series is saved with the project; and WP-1317's owed screenshots, which the
swap retakes from `/next`.

An interactive HTML page for a series stays out too (WP-2243, Q9; settled by Claude
2026-12-16 on practice, checked blind: no program surveyed writes one). Save table… and the
graphs' Save image… are the outputs. Saving a series with its project is
[WP-2376](../wp/2376-a-series-saved-with-its-project.md), without its curves (ruled by Yue,
2026-12-16).

### R7 is designed from loading to output

Also on 2026-11-21, in the maintainer's words: "we'll need to think carefully about
user-friendly UIUX for the series feature, from soup to nuts. Off the top of my head (and these
might already be in there), data loading and cleaning, pre-visualisation, visualisation against
parameters, output formats such as interactive html." So R7's design round covers the whole
path, and the gaps below are its starting list. Round 12 designed the fit and its results. On
8 November the maintainer deferred file I/O ("we can massage the file i/o etc later").

| Stage | In round 12 | Not yet designed |
|---|---|---|
| Loading | the Patterns list, Sort by temperature, Remove; temperatures read from file headers (flagged, since rietx takes them as typed) | adding a folder or many files at once; mixed formats in one series; a check before the run that the members agree on wavelength, range and step |
| Cleaning | nothing | finding a bad pattern before fitting it (the demo's blank frame at pattern 14 showed only as a failed fit); excluded regions for the whole series; a 2θ range common to every member |
| Pre-visualisation | Map and Waterfall of the observed patterns, with cuts | both come after a run, and the Patterns step draws nothing; they need every member's curves, which the route serves one at a time (flagged) |
| Against parameters | Trends: any refined value or statistic against the coordinate or the pattern number, the walks' gap, the largest step | against another refined value (flagged, round 12 call 21); S1-S9 above |
| Output | a CSV note in the ? box; `SeriesResult.to_table` in the package | an interactive HTML page for a series (`viz.write_html` takes one fit); saving the series with the project (round 12 decision 2); per-pattern CIFs |

Practice, from the workshop's `review-series.md`: every program surveyed ends a series in a
text table, and GSAS-II alone writes a CIF per pattern. The survey records no interactive page
for a series.

## The port, until 2026-11-11

The redesign was first ported in five pieces, in this order. All five merged before the rebuild
ruling, and the rebuild mounts their panels in its new frame.

| Piece | WP | What it built |
|---|---|---|
| 1 | [2123](../wp/2123-the-layout-shell.md) | the layout shell: graphs on the left in tabs with a title line, the model panel on the right in tabs with a sash, both panels collapsible, a one-row action bar with Apply and refine, the segmented register redrawn, new colour tokens, a one-column layout for a narrow window, and a browser test that no click moves the layout unless it asks to |
| 2 | [2126](../wp/2126-the-parameters-panel.md) | the Parameters panel: one row per atom, number slots that never move, the padlock as `hold`, the floating editor |
| 3 | [2127](../wp/2127-the-plan-tab.md) | the Plan tab on the existing plan routes, read top to bottom as a recipe |
| 4 | [2125](../wp/2125-the-pattern-at-values-nobody-has-applied.md), [2128](../wp/2128-the-model-moved-by-hand.md) | previews: a route evaluating the pattern at unsaved values, the interactive sliders, and the Pattern and Peaks previews drawn at the last fit's scale |
| 5 | [2129](../wp/2129-the-background-tab.md) | the Background tab: a route serving the band from rietx's covariance, a held Chebyshev term, the P-spline's λ |

Until the rebuild, every merge left a working GUI with no panel or route unreachable, and a
panel moved into the new shell as it was before its own piece redesigned it.

### Designed after the five pieces

The design rounds drew these and the five pieces did not build them. Each was filed as a WP in
the 22xx block, or now lives in a rebuild piece. Where to find each since 2026-11-11:

| Piece | What it builds | Ruled | Now |
|---|---|---|---|
| The palette | the site's palette as the default theme, light and dark: warm neutrals, orange accent and calculated curve, grey difference, the plot palette re-measured against its floor, the peak-mark colour | 2026-11-06, 2026-11-09 | [WP-2200](../wp/2200-the-palette.md), PR #1517, merged 2026-11-11 |
| Named themes | established themes (Solarized light and dark, Monokai and others) listed in Settings after Match system, Light and Dark, on the seam WP-2200 leaves. Issue #343 measured Solarized: its accents taken verbatim fail the 0.13 curve floor on 9 pairs light and 6 dark, so its curves are Solarized-derived over Solarized chrome (answered there 2026-09-20; placed here by the 2026-12-06 triage) | 2026-11-06, 2026-11-09 | after the swap |
| Sentence-case headings | one `app.css` rule at the start screen's register, app-wide | 2026-11-09 | R1; PR #1522 (WP-2201) closes as a source |
| Peaks and indexing | the redesign in four steps (pick peaks, fit peaks, index, judge), the eight-column candidate table, lens peak marks, per-line curves in the fit windows | 2026-11-08, 2026-11-09 | R6; PR #1526 (WP-2202) stays open as a source until R6 starts |
| Structure tab | the 3D structure as one of the graph tabs | 2026-11-07 | R3; PR #1519 (WP-2203) closes as a source |
| Workflow menu | the top bar's workflow menu, with structure solution and rigid bodies marked "not built yet" | 2026-11-07 | R1; PR #1524 (WP-2204) closes as a source |
| Settings dialog | theme, density and number format | 2026-11-07 | R1 for the theme; density and number format with the first piece that draws what they change |
| Bottom panel and status bar | Console (the Python the window runs) and History, toggled from the status bar along the window's foot | 2026-11-07 | R1 and R5; PR #1521 (WP-2206, WP-2207) closes as a source |
| Fixing plan stages | a plan stage that fixes as well as frees: `StageSpec.turn_off`, a `fix` clause in `.rxt` | 2026-11-09 | [WP-2208](../wp/2208-a-plan-stage-that-fixes.md), PR #1520, merged 2026-11-11; R4 draws it |
| Edit recovery | unapplied edits kept across a close or crash in a recovery copy in rietx's state directory, apart from the project, as editors such as VS Code keep theirs | 2026-11-09 | [WP-2209](../wp/2209-unapplied-edits-survive-a-close.md), PR #1523, merged 2026-11-11; its follow-up [WP-2213](../wp/2213-text-and-model-edits-join-the-recovery-copy.md) (PR #1633, merged 2026-11-18) adds the Text buffer and the Model forms to the copy for today's page; R4 reuses its `text` arm and `lib/sync.ts`'s `restored` event, and the Model arm goes with today's Model panel at the swap |
| Fit statistics in the action bar | Rwp, GoF and the not-a-fit judgement beside Refine while the graphs are hidden ("try B") | 2026-11-09 | R2; PR #1518 (WP-2210) closes as a source |
| The graph window | curves switched from a legend, a view menu, the fitted range and excluded regions as plot objects | 2026-11-10 | R2; the branch `wp2213-the-graph-window` is a source, and its WP number is retired because PR #1523 files WP-2213 |

Three decisions went to the maintainer before the piece that needs them. The first is now ruled, and two still wait:

- A plan stage that fixes as well as frees. The maintainer wants it (2026-11-07); in rietx it is
  a `turn_off` list on `StageSpec` and a `fix` clause in `.rxt`, both stored-format changes, so
  piece 3 asked for the go-ahead in its WP. Ruled required on 2026-11-09, the mechanism left to
  Claude; WP-2208 built it, merged 2026-11-11 in PR #1520.
- A background drawn through points the user places. rietx has no such background type; a new
  one is a stored-format change.
- A text file kept beside the project, which the maintainer deferred to the port on 2026-11-07.

### Owed to the port

The design rounds found these rietx defects and left them for the port, by the maintainer's
ruling of 2026-11-08 that the design work changes nothing on `main`. Each becomes work in the
rebuild piece that touches it, or a WP of its own.

- The extinction screen is refused on a project with no phase: `GuiSession.run` groups the kind
  `extinction` with the refinement kinds, though WP-1027 ruled the screen ungated, and the
  refusal reads "a extinction run". WP-2124 took `extinction` out of the refusal, so a
  pattern-only project screens a candidate.
- Adopt is gated to `best_or_none()` (`ADOPT_GATED`). The maintainer ruled on 2026-11-08 that a
  person may adopt any candidate, with its grade and caveats shown beside Adopt and recorded in
  the history node. WP-2124 lifted the gate on the route and WP-2130 offers Adopt on every row.
- The Peaks panel hides `systems_searched`, `search_complete` and the run-level `INDEX_*`
  diagnostics whenever there are candidates, against WP-1042's rule that what was not reached
  is said loudly. WP-2130 says it above the list in every case.
- `.rxt` renders no block for user variables, and its tie refusal names only symmetry ties.
  WP-2121 made the refusal name a user tie's own verbs, `ref.untie()` and `ref.tie()`. The
  block for user variables is still owed.
- The Le Bail check's absent lines arrive in its own refined frame, about 0.011° from the
  candidate's ticks on fluorapatite; they should be served as tick indices. The Judge step's
  red marks for the peaks no line explains wait on them too (the prototype's round 11d).
  WP-2329 serves them: the ticks route's `absent` names ticks by index, found by reflection.
  How the page draws them waits on the maintainer (WP-2240's look, question 1).
- `supercell_checks` names a relation for 8 of fluorapatite's 12 candidates (measured by WP-2124
  on 63d7c120a; naming the other four is WP-2124's follow-up); lattice relations between
  candidates ("c doubled", "a × √3", "same cell") belong in rietx.
- `PeakEditor.curves` serves only each group's sum; per-line curves need a route. PR #1526
  (WP-2202) serves them as `lines` on each group, and R6 takes that half. R6 served them in
  PR #1788 (WP-2240).
- `set_flags(..., use_for_indexing=True)` forgets which flags a person overruled. WP-2329
  records them per component in `peaks.json`, serves them as each row's `overruled`, and no
  refit puts one back. The Indexing step at `/next` reads each row's `overruled` since WP-2329's
  follow-up, so its note survives a reload.
- The indexing result is lost when the GUI restarts. Keeping it is a stored-format change.
- Search these, under the Index step's coverage line, waits on a route that searches named
  crystal systems with the rest of the form unchanged (WP-2240 § Non-goals).
- The Judge step prints a grade's caveats and the engine names as code words with the
  underscores replaced (`next/Candidates.svelte`). The prototype's words ("figures of merit
  disagree", "trial and error") need a `rietx.help` arm, since names are described there.
  WP-2249 adds the two arms, `indexing_caveats` and `indexing_engines`, and the Judge step and
  the Index step's engine toggles print their words.
  These three, and the red marks above, come from WP-2202's § Follow-ups, a file that exists
  only on PR #1526's branch (folded 2026-11-24).
- `--plot-peak` (purple) loses to the data crosses as a mark colour. WP-2130 measured the ruled
  blue against the palette and took the choice to the maintainer, who ruled on 2026-11-09 that it
  moves with the palette piece, since the blue was chosen as the complement of orange fits.
  WP-2200 carried it, merged 2026-11-11 in PR #1517.
- The pick route takes only `shoulders`; the 2θ range and `flag_contamination` need to reach it.
  WP-2124 added both to the route, and `pick_options` records all three.
- `/next` has no one-column layout for a narrow window (WP-2214 inventory row 250, `gui/STYLE.md`
  § Layout and panels). Since WP-2231 the graphs keep their tab strip, so below about 740 px the
  model panel is drawn under its grip's 360 px floor and its tab strip's `?` box leaves the
  window (measured at 700 px: the model 319 px wide). No piece owns row 250; the swap's
  inventory walk reaches it. WP-2231's fifth PR built it on the maintainer's word of
  2026-12-02: below 742 px the graphs sit above the model. Below 382 px, the graph strip's
  floor, the maintainer ruled a minimum window width the same day. The page holds it as a
  `min-width` from `FRAME_MIN.graphs` in `gui/src/lib/resize.ts` and scrolls sideways under
  it. The desktop app is not built yet; its window is to take the same number as its
  minimum width.
- Right-click on a plot object opens no context menu, and peak edits have no undo, though the
  maintainer adopted both rules on 2026-11-08. R1 builds the context-menu service; R6 owes the
  peak edits' undo. R6 built it in PR #1791 (WP-2240).
- A GUI series lives in session memory only; several series gaps wait on the series fitting
  now changing on `main`.
- The Model and Text panels keep their own Apply beside the action bar's. R2 and R4 give the
  window one Apply.
- A run started from the Report or Series panel, or by the `.` key, does not apply the
  Parameters edits waiting in the action bar. The bar's Refine, the `r` key (WP-2123) and the
  Plan panel's `Run this stage` (WP-2127) do.
- The Parameters panel has no formula editor: no route serves `add_variable` or an expression
  tie, so the popover's "=" button (design 13) waits for both routes (WP-2126's follow-up).
- The popover offers no limits for a coordinate DOF, whose entry stores no `min`/`max`, and
  refuses them by name for a texture or background coefficient. Both need the path-to-model map
  that lives only inside `ParameterTable`'s write-back (WP-2126's follow-up).
- Two applies still send dependent requests one after another, so a refusal of the later one
  leaves the earlier one applied. Today's Model panel sends its params PATCH, then a whole
  structure, then a whole instrument. The Instrument dialog at `/next` sends the instrument,
  then the typed values. The Parameters Apply became one request in WP-2248, with a `positions`
  arm on `PATCH /api/params`.
- No group toggle in the Parameters panel shows which plan stage frees it. WP-2126 left the
  badges to the Plan tab and WP-2127 left them to the panel. R2 draws them.
- The Plan tab adds a glob by typing it. The prototype's grouped picker ("Cell (2)", "All Biso")
  and its "never freed" row both need the refinable set, which `GET /api/plan/resolve` does not
  serve. Its "Save as new plan…" needs a store for named plans, and rietx keeps one plan per
  project (WP-2127's non-goals).
- New project cannot add a phase from a TOPAS, FullProf or GSAS-II project file, which the
  round-9 design offers. A browser upload carries one file, and such a project names a data
  file beside it (WP-2131's settled call 2).
- `gui/CLAUDE.md` still holds 36 visual rules that belong in `gui/STYLE.md`. WP-2134's § What
  `gui/STYLE.md` covers of these sorts them: drop the covered ones from the rulebook, merge the
  partly covered ones into the guide, and bring the departures and the uncovered ones to the
  maintainer, since visual questions go to him (WP-2134's and WP-2142's next step).
- `rietx watch`'s state pills set their text in a state colour over an 18 % wash of the same
  colour. On the light theme `.running` is 3.90:1 and `.cancelled` 4.45:1, under AA. The fix
  is a pill design call, so WP-2200 left it for whichever piece redraws the chips.
- Most `/next` panes mix more type styles than the History and Report tabs now draw. WP-2211
  measured them on 2026-12-02 (its handover log, the follow-up list), counting each mix of face,
  size, weight, style and ink. The Judge step drew 29 at 5 sizes, Parameters 23 at 6 and
  Candidates 18 at 3. Three causes are shared by every pane. Form fields are 13 px in
  `app.css` and take the browser's black ink in the light theme. The step strip draws its names
  at medium weight and muted. The `?` button is 13 px bold. The class guard in
  `next/style.test.ts` holds each component at its 2026-12-02 count, so a fix lowers that count.

## Acceptance

Written at the open, and adjusted on 2026-11-11 for the rebuild. Each row is checked when its
piece closes, and the milestone completes when all are met on one tree. "Every piece" means every
rebuild piece, on the new page. Rows 2 and 13 moved to the swap with the rebuild ruling; rows 10
and 11 now review whole screens at a piece's end.

| # | Row | Piece | How it is measured |
|---|---|---|---|
| 1 | No click moves the layout unless it asks to. Expanding, collapsing, switching a tab and jumping ask; editing a value, ticking a box and choosing a mode do not | R1, then every piece | the layout-shift browser test clicks every control on a fresh page in each starting state and compares element boxes before and after |
| 2 | Every panel and route of the GUI before the milestone stays reachable | the swap | `tests/test_gui_manual.py`'s partitions, plus a browser pass that opens every tab |
| 3 | A choice never looks like an action: every segmented choice is a sunken track with one raised option, and actions are outlined or filled buttons | R1, then every piece | `lib/style.test.ts`, which reads the new page since WP-2246, and a look at the screenshots |
| 4 | Colour values live in `src/rietx/viz/theme.py`, and `gui/src/tokens.css` is generated from it | R1, then every piece | `tests/test_gui_palette.py` |
| 5 | Below a measured width the window is one column, graphs above the model, with no sideways scroll of the page | R1 | the browser test at 420 px and at the threshold |
| 6 | The graphs say what they show, so a preview never reads as a changed fit | R2, R3 | the title line's text in each state, asserted in vitest |
| 7 | One atom is one row, and switching a number between scientific and plain moves nothing | R2 | the layout-shift test over the Parameters panel |
| 8 | The plan reads top to bottom as a recipe, on the existing plan routes | R4 | a browser pass over a five-stage plan |
| 9 | A preview is drawn at the last fit's scale and never moves the comparison | R3 | the preview route's timing and a browser pass |
| 10 | The maintainer has looked at each screen beside the prototype at its piece's end | every piece | the piece's last PR |
| 11 | A piece's last PR puts whole-window screenshots at 1440 × 900, light and dark, beside the prototype's at the same size, a region in question boxed with a zoomed crop | every piece | a review aid in the PR, not a pixel test |
| 12 | Every rule in `gui/STYLE.md` names its motive and who stated it, and names only tokens and tests that exist | 2142, then every piece | `tests/test_gui_style_guide.py` |
| 13 | Every row of WP-2214's inventory whose home is not "removed" can be reached on the new page | the swap | a browser pass that walks the inventory, recorded in the swap's PR |
