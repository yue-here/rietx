# WP-2211 — the History table: Compare on the pattern, Restore as pending edits

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: History at `/next`, with Compare, Restore, a details pane and a value diff (PRs #1772, #1964)
Depends on: 2214 (the rebuild's plan: it builds on piece R1's bottom panel)

## Goal

The History tab of the bottom panel is a table of nodes, newest last, and its tab label carries
the node count ("History 8"). Each row can overlay its fit on the pattern (Compare) and load its
values into the action bar as pending edits (Restore). Every verb the History panel has today
stays reachable.

## Context

### Where it starts

WP-2206 (PR #1521, not yet merged on 2026-11-10) moved the History panel into the bottom panel
whole and left this redesign as its follow-up. After that PR, `gui/src/panels/History.svelte`
(WP-1012, WP-1217) is a tab of `panels/Bottom.svelte`, laid out in two columns: the node graph
with lanes on the left, and on the right a selected node's details, its verbs (Checkout, Tag,
Branch, Label) and a two-node compare table (`⇄`). The tab strip is `BOTTOM_TABS` in
`gui/src/lib/tabs.ts`, and its label carries no count. Read WP-2206's handover entry on `main`
once it lands; its open visual question 1 is this WP's subject.

That plan changed on 2026-11-11 (WP-2214, the rebuild's plan): the maintainer ruled to rebuild
the GUI's front end beside today's instead of porting it piece by piece. PR #1521 (WP-2206,
WP-2207) closed as a source and never merged, so this WP builds in the new front end at `/next`,
on the bottom panel its piece R1 built, as part of piece R5. The design below stands; what it
says about `panels/History.svelte` and `panels/Console.svelte` describes today's GUI, which the
new page replaces at the swap. WP-2214's inventory rows 152-160 give the homes this WP keeps
reachable.

### The design, and the rulings it rests on

The prototypes are not published, so the design is restated here.

- **The rulings.** A History tab and a collapsible console (the maintainer's sixth review,
  2026-11-07). Work saves itself, so "going back is History's Restore" and there is no revert
  to saved (the file and project I/O ruling, 2026-11-07). The history panel is one of the
  first GUI's elements that "come over one at a time, each checked with" the maintainer (fifth
  review, 2026-11-07; `gui/STYLE.md` § Layout and panels). Port acceptance (2026-11-09): a
  piece hews close to the prototype through `gui/STYLE.md`, and completes what the prototype
  left unfinished by the guide's motives. Where the motives are unclear, the question goes to
  the maintainer.
- **The tab label** reads `History 8`: the word, then the node count in the muted register.
- **The table**, one row per node, oldest first, the newest at the bottom. Columns: Node (the
  id), Step (the stage's display name; "Start" for the root), Rwp (in %, two decimals), GoF
  (two decimals), Free (the number of free parameters), When (the time of day, `HH:MM:SS`), and
  an unlabelled column of row actions. A missing number shows `—`. Numbers are right-aligned.
  Rows are 30 px with a rule between them, and the header row is sticky. The head's row is
  tinted with the accent's soft fill and carries a "current" mark after its Step. The row
  being compared takes the third surface tint. Hovering a row shows its `api_call` (the public
  call that made the node) as the row's tooltip.
- **Compare** (a toggle button on each row but the root, tooltip "Overlay this fit on the
  pattern") draws that node's calculated curve on the Pattern graph as a dashed line in the
  secondary ink. The legend gains an entry named after the node's step, and the curve hides
  and shows like any other. One node is compared at a time, and a second press clears it.
- **Restore** (a button on each row but the root, disabled on the head, tooltip "Load this
  fit's values as pending edits") puts every value that differs between that node and the
  working state into the action bar as pending edits. Nothing is written until Apply. Revert
  drops them, as it drops any pending edit. The Parameters panel and the Text tab show them as
  they show any other pending edit.
- **The help box** for the tab says: each refinement adds a row; Compare overlays that fit on
  the pattern; Restore loads its values as pending edits (the panel's `?`, no permanent text).

### What the prototype does not settle

The prototype drew one straight run of eight nodes, from the fluorapatite example's fit. A real
tree branches, and a real node can differ from the head by more than values. Four questions
follow. The first two are visual or naming questions, so they go to the maintainer with the
options drawn before the panel is built (the maintainer's standing rule of 2026-11-06 that
visual questions go to him first).

1. **Branches and the verbs the table has no place for.** The table is linear. Today's graph
   draws lanes for forks, and Tag, Branch and Label act on a node. Milestone acceptance row 2
   requires each to stay reachable. Options to draw: a lane gutter at the table's left edge; a
   row's context menu holding Checkout, Tag, Branch and Label (the interaction rules give
   right-click the object's bar actions, 2026-11-08); the graph kept as a second view of the
   tab.
2. **`Restore` against `Checkout`.** The prototype says Restore and means pending edits. The
   server's `POST /api/history/checkout` moves the head at once (`Refinement.checkout`). WP-2206
   gave this WP the naming. One reading keeps both: Restore for the values, and Checkout in the
   row's menu for the whole state.
3. **A node Restore cannot express as pending edits.** Pending edits carry parameter values.
   A node can also differ in vary flags, ties, holds, the plan, or the model itself (an atom
   added, a phase removed). `GET /api/history/diff` names every differing path. Claude's lean,
   to be measured on the shipped examples first: Restore offers the values when the diff is
   values only, and otherwise names what else differs and offers Checkout.
4. **Compare on such a node.** `POST /api/preview` (WP-2125) evaluates the working model at
   other values and refuses a path the working table lacks. A node whose model differs needs
   its own curve. `refine.replay` recomputes a node evaluate-only. In Le Bail and Pawley
   mode a node's extracted intensities live in the node (`ReflectionState`), so its curve comes
   from replay as well.

### Rulings

Questions 1 and 2 went to the maintainer on 2026-11-21 as drawn options: whole windows of the
prototype with the changed region boxed, on a private page.

- **Question 1, 2026-11-21, the maintainer: a Table | Graph toggle in the tab, defaulting to
  Graph.** The table is the design above. The graph is today's lanes view, rebuilt in the new
  front end, and a branch leaves its lane with a rounded corner, never an angled step. Checkout,
  Tag, Branch and Label stay reachable from a node's context menu in both views.
- **Question 2, 2026-11-21, the maintainer: both verbs.** Restore loads values as pending edits;
  Checkout moves the head at once and sits in the node's menu. The words a person reads are
  open (question 5).
  *2026-12-25:* `48e453927b` changes what this answer settled: Restore goes back to the step whole, as Checkout does.
  Claude read it into the ruling of 2026-12-24 ([WP-2140](2140-every-atom-is-named-by-its-unique-label.md) § Handover log).
  *2026-12-26, the maintainer:* "yes", to "Should Restore in the History move the project to that step?", with
  "“Make current” now does the same, so it goes". So the node's menu lost Make current. The first step gained a
  Restore button, since Make current was the only way back to it (settled by Claude).
- **Question 5, opened 2026-11-21 by the maintainer: the git words.** A person who has never
  used git may not know Checkout, Tag or Branch. Teach the words, or rename them in the window?
  Tooltips are the maintainer's first thought, with a link into the manual.
  **Ruled 2026-11-21, the maintainer: plain words in the menu** (option B of two; A kept the git
  words and taught them). Checkout reads **Make current**, matching the table's "current" mark.
  Tag reads **Name…** and Label reads **Note…**, which also tells the two apart. Branch reads
  **Branch from here**. Restore keeps its word. Each tooltip says what the click does, with the
  Python call (`ref.checkout`, `history.tag`, `history.annotate`, `ref.branch`) on its second
  line, and the console still echoes the call. The tab's `?` box links to the GUI chapter's
  History section, rewritten in this WP, and no separate GUI how-to is written. Practice, from
  recall and not checked: TOPAS, GSAS-II and FullProf have no history tree; Google Docs, Overleaf
  and Figma say "Restore this version" and "Name this version"; "Branch" reaches non-programmers
  in Onshape and Figma, while "Checkout" and "Tag" stay in programmers' tools.
- **The maintainer's look at PR #1772, 2026-11-22**, on the five items it listed
  (pictures in `2211-screenshots/`):
  1. The compared curve's dark ink, `#f5f5f5`: kept.
  2. The Graph | Table choice and the `?` at the strip's right: kept.
  3. The Graph view: "don't need more columns, but there is way too much white space. user
     can't compare 2 entries at a single glance." Tightened: the view is one grid whose rows
     are subgrids, every column as wide as its widest cell, so Rwp and the row's actions
     follow the step name (292 px from the step's first letter to the end of Rwp, where it
     was 1170 px at 1440 wide). The candidate not taken, each row capped at 760 px, is
     `alt-graph-capped-*.png`.
  4. Step names stay the stage's own for now.
  5. The manual: WP-2214 holds, so nothing changes until the swap. The History section's
     rewrite (ruling 5) is listed with the swap's manual work in WP-2214 § Tests and the
     manual.
- **Question 6, 2026-12-01, the maintainer: B, a details pane at the tab's right** (ruled by
  Yue on the 2026-12-01 questions page). The pane is always there, 440 px wide, and shows the
  clicked node. A disclosure under the row (A) and a popover (C) were the other options. Yue's
  note: "B is good. We should have an auto-collapse feature when the window narrows below a
  certain point, like many other apps". So the pane collapses below a window width. The width
  and what the collapsed pane leaves on screen are drawn and brought to the maintainer (§ Tasks).
- **Question 7, 2026-12-01, the maintainer: A, a pane at the tab's right** (ruled by Yue on the
  2026-12-01 questions page). Compare values… opens the diff in a 640 px pane, and × closes it.
  The list and the plot stay in view. Replacing the list (B) and a floating window (C) were the
  other options. Yue's note: "A seems good. can we check against best practice, e.g. vs code's
  multi panel approach with the terminal etc, also any other popular eg IDEs?" The check is
  § Questions 6 and 7, question 7's practice brief.
- **Question 7's practice check, 2026-12-01, the maintainer: go, keep A, and below a width the
  diff replaces the list** (ruled by Yue 2026-12-01 (chat), after the check below). The width
  is drawn with question 6's collapse. Keeping A at every width was the other option. Grounds:
  the two sources that say what a narrow window does, Material's list-detail layout and
  VS Code's diff editor, both give up the side-by-side layout there.
- **The maintainer's look at PR #1964, 2026-12-02**, after seeing the pictures:
  - On the type: "the mixture of fonts and emphasis in the details panel is chaotic and makes it
    hard to parse. The History panel also seems to have too many fonts. For example, there's a
    monospace font for the checkout name, and then the compare and restore buttons seem to have
    different fonts to the checkout title."
  - On width: "You also need to enforce minimum widths, because at 1000 px, the left panel is
    completely pointless. It should either be collapsed or limited to a certain size." The left
    panel is the History list beside the diff in the 1000 px picture.
  - A general ruling the same day: "We should strive for consistency on font sizes."
  - Seen by Yue 2026-12-02 without comment, so kept: the diff header's node picker, Compare
    values… first on the node's menu, × returning to the compared node's details, and the accent
    bar on the shown row.
  - Built in the same PR. Every text in the tab is at the words' size. Names (a node's id, a tag)
    are words in the text face, and mono is kept for numbers that line up and for the call a
    person copies. One emphasis device per level: the heading's weight, the muted ink for what is
    secondary, a state colour for a diagnostic's level. The list keeps the width its rows need;
    below it the diff takes the list's place and the details fold away. Pictures and the open
    choices: `2211-screenshots/README.md` § What to decide.
- **The maintainer's look at the four pictures, 2026-12-03** (relayed by the shift lead):
  "#1964 and #1967 look fine." Every lean on `2211-screenshots/README.md` § What to decide
  stands, item 4's open part included: below the width the details pane needs, the folded pane
  leaves nothing on screen. A control that brings it back over the list was the other option.

### Measured: questions 3 and 4 (2026-11-22)

Each shipped example was opened, fitted with its stored plan (seven nodes: the root and six
stages), and every earlier node set against the head. Scripts and logs stay in the runner's
scratch directory; the numbers are below.

| | fap | nac |
|---|---|---|
| nodes whose parameter paths differ from the head's | 0 of 6 | 0 of 6 |
| nodes whose free set differs from the head's | 6 of 6 | 6 of 6 |
| rows Restore sets (untied, unlocked, differing) | 20 | 24 |
| paths still differing after Restore and Apply | 0, on every node | 0, on every node |
| a node's curve through `refine.replay` | 64-67 ms | 58-214 ms |
| the same curve through `POST /api/preview` | 3-18 ms, 1e-14 σ from replay's | 2-29 ms, 9e-14 σ |
| older nodes whose paths differ after one atom is removed | 7 of 7 | 7 of 7 |

**Question 3, decided.** Restore loads values, as ruling 2 words it: the differing values of
every untied row, and a moved atom as a position edit. It leaves the free set, ties and holds
as the working state has them. Claude's lean would have offered Checkout on every node of a
default fit, because each stage frees more than the last, so the free set always differs.
A node whose parameter paths differ from the head's (an atom added or removed, a background
of another type) cannot be loaded as pending edits: Restore says so and offers Make current.

**Question 4, decided.** Compare draws `refine.replay`'s curve, served by one new route,
`GET /api/history/curves?node=`. A preview at the node's values draws the same curve faster,
but only for a node with the head's paths, no moved atom and no Le Bail intensities of its own.
Replay answers every node, at its own 2θ range, in under a quarter of a second. The NAC root's
curve is on a different 2θ range from the head's, so the client places a compared curve by
2θ, never by index.

### Questions 6 and 7 for the maintainer (2026-11-23): where a node's details and the value diff open

Two placements are left on the History tab. Both are layout on the main window, so they go to
the maintainer with the options drawn (the standing rule of 2026-11-06). The prototype draws
neither, so no option leads as the prototype's. The pictures are
`2211-screenshots/q155-*.png` and `q158-*.png`, light and dark. Each is the real `/next` page at
1440 by 900 (two at 1000 by 900) on the `fap` example with the fork described in that folder's
README. Every click was a real pointer event. The dashed box marks the region that changes, and
it was drawn afterwards. The options were drawn by a patch to the page that was never committed.

**Question 6: where does a node's details open?** (WP-2214's inventory row 155)

*The decision.* Where a person reads one node's details: the Python call that made it, its
status, iterations, free count, Rwp, GoF and time, its note, and its diagnostics.

*Why it matters.* Today's GUI shows these in a footer under the node list, for the selected node.
At `/next` only the call is shown, in the row's tooltip. The details tell a person why a stage
stopped and what a guard reported. On `nac` the last stage carries `FLOOR_HIT` (a parameter
resting on its lower bound), and nothing in the row says so. A typical node's details run to
three or four lines. On `fap` none of the eight nodes carries a diagnostic, and on `nac` one of
seven does. A poor placement either costs rows of the list each time someone looks, or takes
width when nobody is looking. Importance: moderate.

*Aim.* A person going back through a fit reads why a step ended without losing sight of the
other steps. This serves the look's ruling of 2026-11-22, that a person must compare two entries
at a glance.

*Options.* Dropped: a tooltip (diagnostics run long and cannot be copied) and the model panel
(it holds the Parameters, Interactive, Plan and Text modes).

- **A. A disclosure under the row** (`q155-a-disclosure-*`). This is the placement WP-2214's
  inventory names, from `gui/STYLE.md`'s disclosure rule. A chevron hangs at the row's left, and
  one click opens the details under the row. It takes no width. The open block for `sample_lor`
  (a note, no diagnostics) is 114 px tall, and it pushed 3 of the 8 rows out of the 283 px tab.
  It stays open while other things are clicked, as the style guide asks. In the Graph view the
  lanes stretch through the block.
- **B. A details pane at the tab's right** (`q155-b-pane-*`). The pane is always there and shows
  the current node until a row is clicked. The clicked row takes an accent bar at its left edge.
  It takes 440 px of width at all times. At 1440 px wide the list keeps 1000 px, against the
  560 px its rows use, so the pane fills width that is empty today. At 1000 px wide the list
  keeps 560 px, just enough for the rows.
- **C. A popover beside the clicked row** (`q155-c-popover-*`). One click on a row opens a
  floating box to the right of the row, and Esc closes it. It takes no space. It shows one node
  at a time, and a click elsewhere would close it once built.
- **Do nothing.** The details stay unreachable at `/next` except the call in the tooltip. That
  breaks the milestone's rule that every feature of today's GUI stays reachable.

Each option is a front-end change and can be undone in a later piece.

*Practice.* From recall, not checked against documentation. The git applications (GitHub
Desktop, Sourcetree, Fork, GitKraken) list commits and show the selected one's details in a pane
beside or below the list. Figma's properties panel follows the selection (the workshop's
interface survey, from Figma's help page). Expandable rows are common in data tables, such as
IBM's Carbon design system. TOPAS, GSAS-II and FullProf keep no history tree. Today's rietx GUI
uses the stacked form of the pane.

*Recommendation: B, a lean.* The crux is whether looking at one node costs the person the rest
of the list. Under B nothing moves. The pane fills the width the 2026-11-22 look found empty,
and question 7's diff can open in the same pane. A loses on that crux: the bottom panel shows
8 rows at this height, and one open node hides 3 of them. C loses on persistence, since the style
guide asks a disclosure to stay open while other things are clicked and a popover cannot. If
narrow windows matter more than the empty width, A wins, because it takes none.

**Question 7: where does the value diff open?** (WP-2214's inventory row 158)

*The decision.* Where Compare values… on a node's menu shows the parameters that differ between
that node and the current state. It shows the two Rwp and free counts, a filter, and for each
parameter its two values, the change and the change in per cent, largest first. It is drawn
against the current state, as Restore is. Today's panel compares any two nodes, and a picker for
the other node fits the header in every option.

*Why it matters.* Compare draws how an earlier fit looked; the diff says which numbers moved.
`sample_lor` against the current `biso` branch differs in 20 values: Lorentzian strain −34 %,
Lorentzian size +43 %, and Biso by up to 21 %. A person checking which step moved a value wants
the numbers and the overlaid curve together. The table's five columns need about 640 px.
Importance: moderate.

*Aim.* A person sees which values an earlier step held, beside the curve Compare overlays, and
returns to the list in one click.

*Options.* Dropped: a third bottom-panel tab (a tab for a view that is opened and closed) and a
tab among the graphs (their four tabs were ruled on 2026-11-07).

- **A. A pane at the tab's right** (`q158-a-pane-*`). Right-click, then Compare values…, opens
  the pane, and × closes it. It takes 640 px while open. The list keeps 800 px at 1440 wide,
  enough for its rows, and 360 px at 1000 wide, where the rows scroll sideways. It shows 7 of the
  20 rows, and the plot stays in view.
- **B. The diff replaces the list** (`q158-b-replace-*`). The same two clicks swap the list for
  the diff, and ← All nodes brings the list back. It uses the tab's whole width and shows 7 of
  the 20 rows. The list is out of sight while it is open.
- **C. A floating window** (`q158-c-dialog-*`). The same two clicks open a 720 by 460 px window
  over the page, and × closes it. It shows 14 of the 20 rows. It covers the middle of the plot
  and part of the Parameters panel.
- **Do nothing.** No diff at `/next`. Restore still loads a node's values as pending edits, and
  the Parameters panel then shows them one row at a time.

*Practice.* From recall, not checked against documentation. VS Code's Timeline opens a
comparison in the main editor area. GitHub Desktop shows a commit's changes in the pane beside
the commit list. JetBrains' Local History opens a separate window holding the list and the diff.
Google Docs' version history keeps the list in a right sidebar and shows the version in the
document's place.

*Recommendation: A, a lean.* The crux is whether the person can read the numbers with the plot
and the list in view. A keeps both. B hides the list and C covers the plot. If question 6 takes
B, one pane holds both views and × on the diff returns to the node's details. If losing 640 px
in a narrow window matters more, B is the choice that never takes width.

**Question 7's practice check (ruled 2026-12-01; practice survey 2026-12-01).** Yue ruled A and
asked how it compares with VS Code's panels and other IDEs. The rows and their sources are in
`docs/practice.md` § Where a comparison opens beside a list.

*What practice does.* By default every program surveyed shows the selected item's detail
beside the list while the window is wide. JetBrains' Git log puts the commit list in the middle
and the selected commit's files and details at its right. Its Show Diff Preview option opens a
file's diff in a pane inside the same tool window. VS Code opens a comparison in its main editor
area (from recall), with the list in a side bar beside it. Its panel holds the terminal and the
problems list, and it can move to any side or be maximised. Visual Studio docks tool windows to
any edge and can auto-hide them. JetBrains and VS Code also let a person move a diff into a
window of its own, as a choice. Apple's guidelines say to prefer a split view to a new window
for supplementary information. Material's list-detail layout shows both panes at expanded
widths (840 dp and over). Below that it shows the detail in place of the list, and Back returns
the list. VS Code's diff editor also changes at a narrow width. When it is too narrow for two
columns it merges them into one, and the two return when it widens (VS Code 1.82, August 2023).

*How settled.* Settled for the wide window: a pane beside the list is every source's default.
For the narrow window two sources say what happens, and both give up the side-by-side layout.
VS Code's main editor area has no equivalent here. The graph tabs were ruled on 2026-11-07, and
a tab among them was dropped above.

*Which option it supports.* A while the window is wide. B below a width, which is the same
collapse Yue asked for on question 6. No source makes C, a floating window, its default.

*Recommendation: keep A, and fall back to B below a width. A lean.* The crux is the narrow
window. At 1000 px the list keeps 360 px beside an open diff, and its rows scroll sideways.
Material answers that by showing the detail in place of the list, with one action back. The
width at which the fallback happens is a visual call, drawn with question 6's collapse. What
would flip it: if people mostly open the diff to read it beside the list's Rwp column, a narrow
window should keep the list and drop the plot instead.

### Seams

- **Routes.** `GET /api/history` (`tree_payload` in `src/rietx/gui/session.py`) already serves
  every column: `rwp`, `gof`, `n_free`, `created_utc`, `kind`, `name`, `label`, `api_call` and
  `n_nodes` for the tab's count. `GET /api/history/diff?a=&b=` gives a node's differing values
  against the head. `POST /api/preview` draws the pattern at them for a values-only node.
  Question 4 may need one new route serving a node's curve through replay. A new route joins
  `tests/test_gui_manual.py`'s partition and a GUI chapter.
- **Pending edits** are the action bar's store (WP-2123, WP-2126). Restore writes into it and
  adds no second store. WP-2209 (PR #1523) keeps pending edits across a close or a crash; a
  restored set then survives a crash like any other.
- **The plot.** The Pattern graph's curves and legend (`gui/src/lib/plot.ts`,
  `panels/Plot.svelte`). A compared curve is one more series, hidden and shown from the legend
  like the others (the maintainer's fourth review, 2026-11-07: every curve can be hidden).
  Its colour is a role, so it is a token in `src/rietx/viz/theme.py` (milestone acceptance row
  4), and the dashed line in the secondary ink is the prototype's choice to confirm with the
  maintainer.
- **The console.** Restore echoes the calls Apply will make, as every verb does. Compare
  echoes nothing, because it changes nothing.
- **No click moves the layout** (milestone row 1): Compare and Restore are actions on a row,
  so neither may move another element. The layout browser test sweeps the table.

### Tier

Nothing here reads the data or decides for a fit, so no row joins `rietx._audit`.

## Non-goals

- Console lines tagged by kind and the console exported as a script: WP-2212.
- The bottom panel itself, its toggle and its sash: WP-2206 and WP-2207.
- Any change to the history tree or its stored format. Restore composes existing verbs.

## Tasks

- [x] Questions 1 and 2 drawn as options and brought to the maintainer; the rulings recorded
  here (§ Rulings, 2026-11-21).
- [x] Question 5, the git words: ruled 2026-11-21 (§ Rulings).
- [x] The Graph view with rounded branch corners, the Table | Graph toggle defaulting to Graph,
  the node menu shared by both views. Vitest over a branched tree's lanes.
- [x] Questions 3 and 4 measured on the shipped examples: how many nodes differ from their head
  by more than values, and the replay cost of a node's curve. The decision written here.
- [x] The tab label carries `n_nodes`; `BOTTOM_TABS` and the panel corpus follow. Vitest.
  Done at `/next`: the count is drawn by `next/Frame.svelte` beside the label, so `BOTTOM_TABS`
  keeps the word, and the panel corpus waits for the swap (WP-2214 § Tests and the manual).
- [x] `panels/History.svelte` as the table, with the verbs placed as ruled. Vitest over the
  rows a branched tree produces.
  Built as `gui/src/next/History.svelte`, the rebuild's page (§ Where it starts).
- [x] Compare: the dashed curve on the Pattern graph, its legend entry, its token. A browser
  test that Compare draws the node's curve and moves no element.
- [x] Restore: the node's values into the action bar's pending edits, the refusal or the
  Checkout offer for a node that is more than values, the console echo. Vitest and a browser
  pass: Restore, then Apply, reaches the node's values; Restore, then Revert, changes nothing.
- [x] The GUI chapter on History, the screenshot driver, the screenshots retaken, each beside
  the prototype's at 1440 by 900 in the PR (milestone row 11).
  The pictures are `2211-screenshots/` (its README maps WP-2214's rows 152-160). The chapter and
  `docs/docs/make_screenshots.py` stay as they are, under WP-2214 § Tests and the manual
  ("unchanged until the swap"). The maintainer placed the chapter's History rewrite at the
  swap, 2026-11-22 (§ Rulings, the look's item 5).
- [x] Skill: none. The GUI is a human surface, and an agent drives the python API.
- [x] WP-2214's inventory row 158: the diff panel (filter, metrics, ranked paths; WP-1217),
  opened by Compare values… on a node's menu. Where it opens is a placement the prototype
  never drew, so it goes to the maintainer as drawn options first. Added 2026-11-22: R5 owns
  rows 152-173, and this WP's tasks predate the inventory.
  Drawn 2026-11-23 as three options (§ Questions 6 and 7, question 7). Ruled 2026-12-01: A, a
  pane at the tab's right (§ Rulings). The practice check was ruled 2026-12-01: build A, and
  below a width the diff replaces the list (the collapse task below).
  Built 2026-12-02 as ruled: Compare values… heads the node's menu and swaps the details pane
  for the diff at 640 px; × returns to that node's details. The header's picker sets the other
  node, the current one by default, so any two nodes compare as today's panel allows. Vitest
  and a browser case (`test_the_history_panes_hold_their_widths_and_move_no_row`).
- [x] WP-2214's inventory row 155: a node's details (its diagnostics, notes and action) in the
  row's disclosure. Same origin and the same placement question as row 158.
  Drawn 2026-11-23 as three options (§ Questions 6 and 7, question 6). Ruled 2026-12-01: B, a
  details pane at the tab's right (§ Rulings).
  Built 2026-12-02 as ruled, in both views: the pane shows the current node until a row is
  clicked (or Enter on a focused row), and the shown row carries the accent bar. Below a width
  the list scrolls sideways beside the pane until the collapse task lands. Vitest and the
  layout browser sweep (a row's click moves no place).
- [x] The details pane collapses when the window narrows below a width, as Yue asked on
  2026-12-01 ("like many other apps"). Draw the width and the collapsed state, whole window with
  the region boxed, and bring them to the maintainer before building. Question 7's diff pane
  takes the same width: below it the diff replaces the list, as ruled 2026-12-01 (§ Rulings).
  Draw that state in the same set.
  Built 2026-12-02 after the maintainer's look asked for minimum widths (§ Rulings): the list
  keeps the width its rows take, measured off the rows drawn (`next/history.ts:paneSpot`). Below
  the list's floor plus a pane's width the diff takes the list's place and the details fold
  away, leaving nothing on screen. What the folded details leave is open for his look.
- [x] The type in both panes and the list, after the maintainer's look of 2026-12-02: one face
  for words, mono for numbers and the call, the words' size throughout, one emphasis device per
  level. The class guard in `next/style.test.ts`: no component may add a family, an italic or a
  weight beyond its count on 2026-12-02.

## Acceptance

```sh
npm --prefix gui ci && npm --prefix gui run build
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py tests/test_gui_manual.py tests/test_gui_dist.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The browser files skip in CI (no playwright there), so the PR quotes their local counts.

## References

- The maintainer's rulings of 2026-11-07 (fifth and sixth reviews, file and project I/O),
  2026-11-08 (the interaction rules) and 2026-11-09 (port acceptance), restated above.
- WP-1012 and WP-1217 (the History panel), WP-2125 (the preview route), WP-2206 (the bottom
  panel), WP-2209 (edit recovery).

## Handover log

- **2026-12-03** — closed in PR #2003 (branch `close-gui-wps-2026-12-03`), by a ghostshift
  close-only runner. The History tab at `/next` is done. A person can draw any node's curve on
  the Pattern graph and restore its values as pending edits. A details pane says why the node's
  step ended, and a diff pane lists the values that differ between two nodes. The maintainer
  accepted the last four pictures on 2026-12-03, so every lean stands (§ Rulings). Nothing in
  this WP waits on anyone.
  - *Done*: checked that every task is ticked and that PRs #1772 and #1964 merged
    (`gh pr view`). Recorded the look of 2026-12-03 in § Rulings. Status set to ✅; the Priority
    line and the empty `### Inherited` heading deleted; the narrative moved to the v1.14 record.
    The 2026-12-02 entry's follow-up list (the type in the other `/next` panes) had no owner. No
    open WP holds it, so it joins `docs/milestones/gui-overhaul.md` § Owed to the port.
  - *Measured*: nothing; the close changes docs only.

  Next: none in this WP. The other panes' type waits in the gui-overhaul record's owed list.

- **2026-12-03** (PR #1964, after the maintainer's look of 2026-12-02) — The History tab now
  reads in one voice. Names are words, numbers line up in mono, the call a person copies is the
  only other mono text, and everything is at the words' size. A narrow window no longer squeezes
  the list: it keeps the width its rows need, and below that the diff takes its place and the
  details fold away. Four pictures wait on the maintainer's look in `2211-screenshots/README.md`
  § What to decide; none blocks the merge.
  *Done*: § Rulings records the look's words and the general ruling on font sizes. In
  `next/History.svelte` the node id, tags, the diff header, its picker and its filter are in the
  text face; Compare, Restore and × take the `.ib.words` variant at the words' size; "current",
  tags and notes share the muted ink; column heads keep the muted ink at the words' weight; the
  details pane's heading is the step name in `h3`, with the id and "current" moved into the line
  of facts; a diagnostic's code is a word in its level's colour. `next/history.ts:paneSpot` and
  `DETAILS_W`/`DIFF_W` state the width rule once; the list's floor is read off the rows drawn.
  The class guard is in `next/style.test.ts` (a shrink-only count per component of declared
  families, italics and weights; History went from 4 to 0, and the pre-fix file fails it); its
  line is in `gui/STYLE.md` § Checks. A browser case checks the 1000 px window.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright, the `fap` tree of the
  README, light theme at 1440 px; a combination is one family, size, weight, style, ink and case):
  the Graph list drew 6 combinations at 2 sizes, now 4 at 1; the Table list 8 at 2, now 5 at 1;
  the details pane 5 at 1 (13 px), now 4 at 1 (14 px); the diff pane 6 at 1 (13 px, the picker in
  the UA's black), now 4 at 1 (14 px). The list's floor is 593 px in the Graph view and 684 px in
  the Table view, so the details sit beside it from a 1033 px window (1124 px) and the diff from
  1233 px (1324 px). Gates on the tree with main merged at
  ab439b330: vitest 1116 passed in 73 files; svelte-check 0 errors; `tests/*_browser.py` 204
  passed; the GUI server, manual, dist, style-guide, palette and docs-consistency files 335 passed
  and 1 skipped; ruff clean; Vale 0 errors.
  *The follow-up list* (the same measurement over every other `/next` pane, 2026-12-02, before
  this PR's change; each count includes the pane's own tab strip or step strip and action bar):
  Pattern 8 combinations at 2 sizes, Parameters 23 at 6, Interactive 13 at 3, Plan 13 at 3,
  Text 14 at 2, Console 5 at 2, Pick peaks 14 at 3, Fit peaks 11 at 3, the Index form 15 at 3,
  Candidates 18 at 3, Judge 29 at 5, Series 15 at 3. The worst, with their causes:
  (1) Judge: step names at medium weight and muted, `#1` at bold, the subscripts of M₂₀ and of
  space groups at two more sizes, and space groups at 13 and 14 px (serif and italic are their
  rule, so 12 of the 29 are typesetting); (2) Parameters: the band title at 17 px, units at
  0.87 em and the space group at 1.06 em (another runner's job), atom names at medium weight,
  links at 13 px bold in the accent's ink; (3) Candidates: number fields in mono at 13 px in the
  UA's black beside 14 px words. Three causes are shared by every pane and live in shared
  drawings: form fields are 13 px (`app.css`) and take the UA's black ink in the light theme;
  the step strip draws its names at medium weight and muted; the `?` button is 13 px bold and
  muted. A follow-up WP owns them; nothing outside this PR's files changed.
  *For the maintainer* (pictures in `2211-screenshots/README.md`, settled under `gui/STYLE.md`
  and listed for his look): (1) names in the text face, including node ids and tags; (2) one
  muted ink for "current", tags and notes, where "current" was in the accent's ink; (3) column
  heads muted at the words' weight, where they were medium and muted; (4) what the folded
  details leave on screen: nothing, so a window narrower than 1033 px shows no node's details.
  *Gotchas*: the tab mounts hidden while the bottom panel is closed, so the floor is measured
  again when the tab first gets a width; a hidden list keeps the floor it had.
  Next: the maintainer's look at the four pictures; then the merge.

- **2026-12-02** (PR #1964) — A person at `/next` can now read why any step of a fit ended
  without leaving the History tab. Clicking a row shows that node's call, how its stage ended,
  its note and its diagnostics in a 440 px pane at the tab's right. Compare values… on a row's
  menu swaps the pane for the values that differ between that node and the current one, and the
  pane's header can pick any other node, so every comparison today's panel offers stays
  reachable. Both panes are the placements the maintainer ruled on 2026-12-01. Below about
  1000 px the list scrolls sideways beside a pane, because the collapse is not built.
  *Done*: `next/History.svelte` holds both panes in one `aside` (the details by default, the
  diff while open, × back to the diffed node's details), in the Graph and the Table views; a row
  is picked by a click or Enter, and the shown row carries the accent bar at its left. Pure
  words in `next/history.ts` (`utcText`, `nodeFacts`, `diffMetrics`); the diff reuses
  `lib/history.ts`'s ranking and formatters. The `?` box names both. A `/code-review high --fix`
  pass found five defects in the diff pane, all fixed with two regression tests: a repeated
  Compare values… left the pane blank; a diffed node made current compared itself; the header
  named a new pair over the old pair's rows while loading; a failed reload left the diff up; a
  long path was cut at its leaf. Pictures `history-details-*` and `history-diff-*` in
  `2211-screenshots/`; that README's rows 155 and 158 now say where each lives.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright, the `fap` example with
  the README's fork): the details pane 440 px and the list 1000 px at 1440 wide, 560 px at
  1000 wide; the diff pane 640 px and the list 800 px and 360 px; no row moved up or down on
  either open in either view; the page never scrolled sideways. Gates: vitest 1111 passed in 73
  files (+2 over the build commit's 1109, the review's regression tests; +6 over main's); svelte-check
  0 errors; `tests/*_browser.py` 201 passed and 1 failed under load
  (`test_structure3d_browser.py`, untouched here, 8 of 8 alone); fast suite 16783 passed,
  468 skipped, 31 xfailed with playwright in the venv; the added browser test 3.8 s; ruff clean;
  Vale 0 errors; `tests.reader_output` unchanged.
  *Gotchas*: the pane exists before any click, so a row's click changes content only and the
  layout sweep's "moves no place" holds; opening the diff narrows the list by ruling, so its
  browser test checks rows and the window's places outside the tab instead.
  Next: draw the collapse task (the width, the collapsed details pane, and the diff in place of
  the list below that width), whole window with the region boxed, and bring it to the
  maintainer before building it.

- **2026-12-01** (PR #1945, docs only) — Yue ruled on question 7's practice check in chat:
  keep the diff pane (A), and below a window width the diff replaces the list. The width is
  drawn with question 6's collapse, and the collapse task now covers both panes.

- **2026-12-01** (PR #1939, docs only) — Yue answered questions 6 and 7 on the 2026-12-01
  questions page. A node's details open in a pane at the tab's right, and the pane collapses when
  the window narrows. The value diff opens in a pane too, and Yue asked for a check against
  VS Code and other IDEs. The check is written under question 7 and waits on his answer. The
  collapse is a new task, to be drawn before it is built.

- **2026-11-23** (PR #1805, docs only) — The two History features still missing at `/next`, a
  node's details and the table of values that differ between two nodes, now have three drawn
  placements each, with what each costs. The maintainer can choose from pictures of the real
  page instead of descriptions. The drawings show that a details block under a row hides three
  of the eight rows the tab holds, and that the value table needs about 640 px. Nothing is
  built, and the two tasks stay open until the answer.
  *Done*: § Questions 6 and 7 in the decision-brief order; 16 pictures `q155-*` and `q158-*` in
  `2211-screenshots/`, light and dark, at 1440 × 900 and two at 1000 × 900; that folder's README
  lists them and updates rows 155 and 158 of its inventory; the Status line now names the
  questions. The options were drawn by patching `next/History.svelte` in a scratch copy of the
  tree (`git archive HEAD`), built there and served from it, so this branch carries no GUI code.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12, chromium through python playwright, the
  `fap` example with the fork the README describes and a note on n0004): the disclosure block is
  114 px and leaves 5 of 8 rows in view; the details pane takes 440 px, leaving the list 1000 px
  at 1440 wide and 560 px at 1000 wide; the diff pane takes 640 px, leaving 800 px and 360 px;
  the diff shows 7 of its 20 rows in the tab or the pane and 14 in the 720 × 460 px window.
  Diagnostics on nodes: none of `fap`'s 8 after its plan, one of `nac`'s 7 (`FLOOR_HIT` on its
  last stage).
  *Gotchas*: no `fap` node carries a diagnostic, so the pictured details show "No diagnostics".
  The diff pane first drawn at 440 px cut off the change columns, which is how 640 px was found.
  Beside a pane the rows wrapped into each other at 1000 px until the list was made to scroll
  sideways; a build must do the same or narrow the pane. The practice lines in both questions
  are from recall and not checked.
  Next: the maintainer answers questions 6 and 7 (leans: the pane for both, so one pane holds
  the details and the diff). Then build the chosen placements in a second code PR, with vitest
  over the details and the diff and a browser case that opening either moves no row.

- **2026-11-22** (after the maintainer's look) — The Graph view now reads across: a row's step
  name, Rwp, Compare and Restore sit together, so two fits can be compared at a glance, at
  1440 and at 1000 px alike. The maintainer kept the other four items as built, and the
  manual's History rewrite now waits for the swap, where WP-2214 lists it.
  *Done*: the five answers in § Rulings; the Graph view as one grid of subgrid rows, columns
  sized by their widest cell; `history-graph`, `history-compare` and `history-restore`
  retaken in the Graph view, light and dark, with `history-graph-1000-*` and the candidate not
  taken as `alt-graph-capped-*`; the rewrite added to WP-2214 § Tests and the manual. That WP
  is closed, so this is a line in its swap plan, which the session filing the swap reads.
  *Measured* (macOS arm64, `[dev]` venv, Python 3.12): vitest 952 passed in 55 files;
  svelte-check 0 errors; the layout and gui browser files 53 passed; docs consistency, dist
  and manual 83 passed.
  Next: unchanged. Draw the placements for rows 155 and 158 for the maintainer, then build
  them in a second PR.

- **2026-11-22** — The History tab is built at `/next`, in review as PR #1772. A person can
  now see every fit as a row, in the graph view it opens in or the table, overlay any earlier
  fit on the pattern, and load an earlier fit's values as pending edits that Apply writes and
  Revert drops. Measuring first changed the design: offering Make current whenever a node
  differed by more than values would have offered it on every node of a default fit, so Restore
  carries values and refuses only a node whose model differs. Compare needed one new route,
  because only a replay can redraw a node with moved atoms or another 2θ range. Five choices
  wait on the maintainer's look; none blocks the merge.
  *Done*: questions 3 and 4 measured and decided (§ Measured); `GET /api/history/curves`; the
  `--plot-compare` token and the dashed layer with its legend entry; `gui/src/next/History.svelte`
  (Graph and Table views, Compare, Restore, the node menu in the ruled words, the `?` box);
  the tab's count; `Params.loadRestore`; three browser cases; the shared menu now opens upward
  where the window has no room below (a History row's menu showed one item of four, and every
  menu built on it gains the turn); the pictures in `2211-screenshots/` with an inventory of
  WP-2214's rows 152-160; § Inherited folded into § Where it starts.
  *Not built*: WP-2214's inventory rows 155 (a node's details) and 158 (the diff panel, opened
  by Compare values… on the menu). R5 owns them, but this WP's tasks predate the inventory, so
  both are added as tasks for a second PR. Each needs a placement the prototype never drew.
  *Review* (`/code-review high --fix`): nine findings, seven fixed in one commit. Restore had
  dropped absolute DOFs (anisotropic strain, texture), skipping every `.dof.` path where only a
  site's or a body origin's is relative. History now remounts per project, and an open or
  close clears the compared curve and the count, since node ids repeat across projects.
  Compare drops a late answer to an earlier press and is disabled during a run (its route
  answers 409 then). The curves route thins past `CURVES_CEILING` as its neighbour does. The
  preview and compared curves share one trace loop. The docstring now says replay uses the
  project's current excluded regions, since a node records none; changing that is outside
  this WP. Declined: the tab reads "History 0" while a load error shows, a cosmetic case.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12, on this branch with origin/main merged
  after #1764): the fast selection 15303 passed, 433 skipped, 32 xfailed in 11 min 04 s, with
  playwright installed, so the browser files ran inside it. The three added tests are browser
  cases, 15.05 s together locally (3.7-7.0 s each); CI skips them. vitest 952 passed in 55 files;
  svelte-check 0 errors; every `tests/*_browser.py` 180 passed (layout and gui 53, compare,
  peaks, recovery and html 25, rxplot and structure3d 49, watch 53); ruff clean; vale 0 errors
  and no warning on a changed line; `tests.reader_output` exit 0, unchanged.
  *Gotchas*: macOS folds case, so `History.test.ts` and `history.test.ts` are one file; the
  mount cases are `historyPanel.test.ts`. #1764 merged mid-handover; History now writes
  through its `say(kind, text, script?)`, the verbs as runnable calls and the Restore line as
  a comment.
  *For the maintainer* (pictures in `2211-screenshots/`, its README § Open):
  (1) the compared curve's dark ink, `#f5f5f5`, since the prototype's equals the observed
  points'; (2) the Graph | Table choice and `?` at the strip's right; (3) Graph rows carry Rwp
  alone; (4) step names are the stage's own (`scale_bkg`), not the prototype's friendly names;
  (5) **the chapter's timing**: ruling 5 says the GUI chapter's History section is rewritten in
  this WP, while WP-2214 § Tests and the manual keeps the manual unchanged until the swap. This
  PR follows WP-2214, so the chapter still describes today's page; say if ruling 5 should win.
  Next: the maintainer's look at the pictures. Then draw the placements for rows 155 and 158
  as options for the maintainer and build the chosen one in a second PR. If ruling 5 wins,
  that PR also rewrites `reference/gui-guide.md` § History against `/next`.

- **2026-11-21** — The maintainer has ruled the History panel's shape from drawn options, so
  the session that builds it now knows what to build. The tab shows the nodes as a graph by
  default, with a switch to the table, and branches turn with rounded corners. Both Restore
  (values as pending edits) and Checkout (move to the node at once) stay. The menu speaks plain
  words, Make current, Name…, Note… and Branch from here, with the Python call in each tooltip.
  Nothing is built yet.
  *Done*: § Rulings written (questions 1, 2 and 5); tasks ticked and two added (the Graph view,
  question 5). The options were drawn on a copy of the private workshop prototype and shown as a
  private page; menus, the Restore press and the fold were real clicks, while tooltips, the Graph
  view and the console sessions were drawn by script. *Gotchas*: the practice line under question
  5 is from recall, not checked against any program's documentation. Today's GUI chapter
  (§ History, "When to branch") still describes today's graph and git verbs; this WP's chapter
  task rewrites it with the new words. Next: measure questions 3 and 4 on the shipped examples
  (how many nodes differ from their head by more than values, and what a node's curve costs
  through replay), because their answer decides whether Restore needs the Checkout offer and
  whether Compare needs a new route. Then build the table.

- **2026-11-10** — created by a ghostshift runner from WP-2206's follow-ups. No open WP owns the
  History panel: a search of the open WPs for History, Restore and pending edits found none,
  and WP-1012 and WP-1217 are closed. The four questions above are for the session that builds
  it; nothing waits on the maintainer before then. Next: once PR #1521 merges, bring questions 1
  and 2 to the maintainer.
