# The GUI style guide

This guide states how `rietx gui` looks and behaves, and why.
Read it before you change how anything in the GUI looks or responds.
It holds rules and their motives.
The values are in code: colours in `src/rietx/viz/theme.py`, generated into `gui/src/tokens.css`, and sizes, spacing and component drawings in `gui/src/app.css`.
The guide names those tokens and never restates a value.
Where the code still holds the first GUI's value, the rule gives the target and the milestone piece that moves it (`docs/milestones/gui-overhaul.md`).

The design was worked out in twelve rounds of prototypes that the maintainer reviewed on screen, 6 to 8 November 2026.
The prototype is a mockup, so many elements in it are unfinished.
Complete an unfinished element by the rule for its kind.
Where no rule covers it, follow the principles below in order.
Where two rules disagree, or a rule is unclear, ask the maintainer before you build: visual questions go to the maintainer first.

## How to read the markers

Each rule ends with a marker in brackets.

- `[Yue 2026-11-07]` means the maintainer stated the rule or its motive on that date.
- `[inferred]` means Claude inferred the motive from the rulings, the site and common practice. A WP number after it names the first GUI's work the rule comes from. The maintainer approved this way of writing the guide on 2026-11-09 and reads it once.
- `[open Bn]` means the rule waits on item Bn in its WP's § Questions to the maintainer.
- `provisional` after a date means the maintainer chose the rule for now, and a later review may revisit it.

## Principles

1. The website and the manual are the reference for the visual language. [Yue 2026-11-06]
2. Show less. The maintainer disliked the first GUI's information overload, its dense rows, its boxes and chips with no clear purpose, and controls whose purpose was unclear. [Yue 2026-11-06]
3. A style element communicates one thing, and that thing is the same throughout the interface. Size, padding and radius belong to a register (a named kind of control or label, with one drawing), never to the place it is used. [Yue, WP-1201]
4. No click moves the layout unless it asks to. Expanding, collapsing, switching a tab and jumping ask. Editing a value, ticking a box, holding a term, choosing a type and dragging a slider do not. [Yue 2026-11-07]
5. No permanent explanatory text. Lines such as "Read it top to bottom" read as AI prose. Explanations live in tooltips, the help popover and each panel's ? box. [Yue 2026-11-07, repeated 2026-11-08]
6. What a screen shows follows the crystallographer's conventions: one atom per row, typeset space groups, rietx's own plot conventions. [Yue 2026-11-06, 2026-11-07]
7. How a screen behaves follows common software practice where diffraction has none: autosave, undo, Esc, context menus, panel toggles, recovery copies. [Yue 2026-11-09, on drafts; inferred as a general rule]
8. Every choice ships a default that suits most phases. A setting most users would change means the default is wrong. A default is measured across phases, and the measurement is kept where the choice is made. [Yue, WP-1462]
9. Where the prototype and a rule disagree, the rule wins. The prototype is a mockup of the real thing. [Yue 2026-11-09]

## Colour

The default theme is the site's palette: warm neutrals, an orange accent, an orange calculated curve and a grey difference curve.
Each chrome token takes the site's value for the same job. [Yue 2026-11-06, 2026-11-09; WP-2200]
Other established themes (Solarized light and dark, Monokai and others) come later, as further palettes in `theme.py`. [Yue 2026-11-06, 2026-11-09]

- Settings offers the theme as three choices: Match system, Light and Dark. Match system is the default. Light and dark are built first. Named themes such as Solarized come later, and Settings lists them after the three. [Yue 2026-11-09]
- A colour is chosen by its job, never by its look. [Yue 2026-11-06, adopting the site's rule]
- The chrome tokens are `--fg`, `--bg`, `--panel`, `--hover`, `--line`, `--line-strong`, `--muted`, `--accent`, `--accent-ink`, `--ok`, `--warn` and `--bad`. A page's extra role (a focus ring, a sunken track, a tinted cell) is a `color-mix` over them. A site role enters as a token only when a register reads it and no mix gives it, as the accent's text role, the control border and the hover ground did. [inferred, WP-1429, WP-2200]
- The accent marks things and sets no running words. It marks the current tab's underline, the focus ring, a ticked box's tick, a selection on a plot, and the calculated curve. Text that the accent would colour, such as a link, takes the accent's text role, `--accent-ink`. [Yue 2026-11-06 for the curve; inferred, from the site, for the rest]
- The state colours (`--ok`, `--warn`, `--bad`) mean states and nothing else. A warning is ochre, so it never reads as the brand. An info state joins them when a panel first needs one. [inferred, from the site]
- No number is judged by colour, the Rwp included. Rwp and GoF are set in plain ink, so a falling Rwp is not green and a rising one is not ochre. No row turns green because a value moved. [Yue 2026-12-16]
- Every text colour clears 4.5:1 against each ground it sits on, and the accent clears 3:1 as a mark. `tests/test_gui_palette.py` measures each pair. [inferred, from the site]
- A plot mark takes a `--plot-*` token of its own, and every plot colour stays at least the floor in `tests/test_gui_palette.py` from every other one. The pairs under it are named there with their measured distance and may only improve. The dashed background is one of them, since its dash carries what its colour cannot. [inferred, WP-1210, WP-2200]
- The plot palette has no free hue left for a further mark that carries a quantity. [inferred, WP-1211]
- A series Trends panel draws its values in the page's own plot colours, held apart from each other and from the panel's other marks. [Yue 2026-12-03, WP-2243]
- Phases take `--phase-0` onwards in order, with the most legible first. A single phase's ticks are neutral ink. [inferred, WP-1029]
- Code in the Text tab and the Console takes a `--code-*` token per kind of word, in four hues from rietx's palette. The format's words are orange, numbers blue, strings green, and a parameter's state (`@`, locked, held) violet. Names stay in the ink, comments and operators muted. [Yue 2026-12-03, WP-2252]
- `rietx watch` and `rietx compare` read the same `theme.py`, so they change colour with the GUI. Their layout is outside this guide. [inferred, WP-1429]

## Type

- Words are set in Instrument Sans. Greek letters come from IBM Plex Sans, because Instrument Sans has none. Numbers and code are set in IBM Plex Mono. [Yue 2026-11-06]
- Numbers are mono so digits line up and a changing value never shifts the text around it. [inferred]
- Space-group symbols are typeset in a serif face, with italics, subscripts and overbars, and take no comma. [Yue 2026-11-06, 2026-11-07]
- Identifiers that are words, such as Wyckoff letters, use the text face. [Yue 2026-11-07]
- Every font is served by the app itself. No built file names a remote host, which `tests/test_gui_dist.py` checks. [inferred, WP-1010]
- A type size is a role. Each step names what it sets: prose; a control and everything on its row; a chip and a section heading. Steps scale with density, one pixel a stop. A number set in a ring keeps its size, because the ring does not grow. Mono is a family and sets no size of its own. `gui/src/lib/style.test.ts` fails a size that is not a step. [Yue, WP-1201, for the principle; inferred, WP-1201, for the roles; inferred 2026-12-17, WP-2378, for the pixel a stop and the ring]
- Secondary text, such as a unit or a caption, is marked by the muted ink alone. It takes its neighbours' size. [Yue 2026-12-16]
- Words in a row share one baseline, and an icon beside them is centred on their capitals. So a button takes its row's line height, and a bar with a rule under it has padding above it as deep as the rule. [Yue 2026-12-19, WP-2387, on the status bar: "The misalignment of console starting the stop button and the icon is a little janky"; inferred for the capitals]
- Headings are sentence case app-wide, with weight setting them apart. No heading, column head or label is uppercase or tracked. [Yue 2026-11-06, 2026-11-09; inferred for column heads]
- A selected item never changes weight. A bolder word is wider, so it re-wraps its line and moves what is under it. [inferred, from principle 4 and the site]
- Held rows fold into one line in the crystallographer's notation, such as `a = b = c, α = β = γ = 90°`, built from the symmetry. Only rows that cannot be freed fold. [Yue 2026-11-06]
- An anisotropic atom's U^ij is a 3 × 3 matrix under the atom, in the x, y and z columns. Only the upper triangle is drawn, since U is symmetric by definition. A free element shows its value. *Amended 2026-12-17, round 2: a free element no longer carries a box of its own; see the next rule.* An element the site symmetry ties is greyed and names what it equals, such as `= U₁₁`, `= ½U₁₁` or `0`. The element named is the first of U₁₁, U₂₂, U₃₃, U₁₂, U₁₃, U₂₃ that the DOF moves, so the diagonal comes first. This amends the fold line the U^ij rows took on 2026-12-17 (WP-2378, G2). [Yue 2026-12-17 for the matrix and the named elements; inferred for the triangle and the naming order, from the site-symmetry tables]
- The U^ij matrix reads as one tensor. Each element is named in muted ink before its value, U₁₁ to U₂₃. A thin bracket in the strong rule (`--line-strong`) stands at each side of the three rows. One box, beside the U^ij name, frees or fixes every element the site allows, and shows a dash when only some are free. One element alone is freed from the matrix's own ⋯ or its right-click menu. The unit stands once, right of the bracket, centred on the three rows. [Yue 2026-12-18, round 3: "The angstrom squared symbol should sit in the middle of the matrix rather than at the top, vertical alignment wise."] [Yue 2026-12-17: "we should explicitly show them on the columns. For the ADPs, we should also then show the name of each ADP. Can you think about the best way to convey the fact that the UIJ values are part of the same tensor? We'd also want the ability to refine the whole ADP with a single click"; inferred for the bracket, the box's place and the menu, from GSAS-II's per-atom U flag; the bracket's drawing waits on Yue]
- The U^ij block is a child of its atom, drawn as a group's head one step in: the chevron under the atom's name, then U^ij, its box and the free count. The chevron folds the matrix away, and it starts open. The box stays with Staged chosen, where a group's gives way to its stage, because it stands in for the atom's Biso box. An element with no esd is written to a coordinate's width, and the matrix never widens the atom table. [Yue 2026-12-19: "can we make it clearer that the parameters belong to the atom above it? … once expanded, UIJ should also have the option to refine all and to collapse the section"; inferred for the head's form, from the panel's groups; settled by Claude for the box with Staged chosen, WP-2388]
- The atom table's position columns are headed x, y and z under one `Position` heading, which carries the column's box. [Yue 2026-12-17: "our atom positions don't state where x, y, z is"; inferred for the two-row head, which waits on Yue]

## Spacing and density

- Density has three stops: reading, default and compact. The default sits between the other two. Row height, bar heights and type size move together, and Settings offers the choice. [Yue 2026-11-06]
- Density is the person's choice, kept with the theme, and the default stop is the page as it was before Settings offered it. It moves the type steps, the parameter rows, the top and status bars, the graph title bar, the action bar and the tab strips, at the prototype's values. The status bar is taller than the prototype's, so that it meets WCAG 2.2's minimum target (2.5.8) at every stop. A bar the prototype leaves to its contents moves by the prototype's step between stops, held in a bar-height token per bar in the rebuilt page's stylesheet. Buttons keep their height, as the prototype's do. [Yue 2026-11-07 for the dialog; built on Yue's note of 2026-12-17; inferred, WP-2378, for where it is kept and for the two bars; 2026-12-19, WP-2387, on the status bar: "narrower than it should (hard to click the console button)"; the height approved on screen the same day]
- Spacing uses `--s1`, `--s2` and `--s3`, and every control's padding is two of them. Spacing does not move with density. [inferred, WP-1201; inferred 2026-12-17 for density, from the prototype]
- Bars earn their height. No bar is empty and no bar is crowded. The graph title shares a row with the view's controls, and the action bar is one row. [Yue 2026-11-07]
- Space separates groups. A gap sits above each group and each table. Rows inside a section carry no rules, and a rule sits above a group or a table. [Yue 2026-11-07]
- A family of parameters for one effect is a group, and a single parameter is a row. Groups follow the refinement order. [Yue 2026-11-07]
- Labels share one left edge. Disclosure chevrons hang in a gutter, so group names and labels align and children indent once. [Yue 2026-11-07]
- Every scalar value box in a panel has one width, so units form one column. A box is wide enough for every value it can hold. [Yue 2026-11-07, 2026-11-08]
- A checkbox keeps clear space from the column on its left. [Yue 2026-11-07]

## Components

The drawings live in `gui/src/app.css`, and the page's own in `gui/src/next/next.css` (WP-2214, WP-2246). Each kind below means one thing (principle 3).

| Kind | Means | How it is drawn | Source |
|---|---|---|---|
| Primary button | The one action of a view (Apply and refine, Create) | Filled in the accent's text role (`--accent-ink`), inked in `--panel`. One per view | [Yue 2026-11-06] |
| Button | Any other action | Outlined in the strong rule (`--line-strong`) with ink text, the hover ground (`--hover`) on hover | [Yue 2026-11-06] |
| Icon button | An action whose icon is familiar | No border at rest, a border on hover. A word beside it where the icon is unfamiliar | [inferred] |
| Menu button | Opens a menu, or the dialog that holds a list too long for one (the workflow menu, a plan's name, a phase's method and its space group) | A word and a chevron. No border at rest, a border on hover and while its menu is open (`.mbtn`) | [Yue 2026-12-01 for the kind, WP-2246; drawing inferred, from the rebuild; Yue 2026-12-20 for the method and the space group on a phase's title line, WP-2393] |
| Segmented choice | One of N views or modes | A sunken track with one raised option, so a choice never looks like an action (`.segmented`) | [Yue 2026-11-07] |
| Tab | One of N panels | A word over a rule. The current word is ink over an accent underline | [inferred, from the site] |
| Row pick | Select this row (a history node, a group header, a recent project, a folder in the folder browser) | A button that gave up its box, because the whole row is the target. It keeps the row's type and ink, and the row carries its own hover ground, or it reads as prose (`.pick`) | [inferred, WP-1201, WP-1204] |
| Checkbox | A parameter refines, or anything else is on (a peak used, a setting chosen) | A pale accent tint with an accent tick, the same drawing on every panel and never the platform's own box. It sits by the parameter it controls, never by a follower | [Yue 2026-11-07; Yue 2026-12-17 asked why peak picking's boxes differed, and principle 3 answers it] |
| Padlock | A parameter is held | The one stroked padlock, never an emoji, the same on every row. A cell with a checkbox cell's geometry, so locking moves no number. No column heading | [Yue 2026-11-07; Yue 2026-11-22 for one padlock] |
| Editable value | A number you can change, or an atom's label or species | A tinted cell, the whole cell the target. Its editor floats over the cell and shows the whole number. A name is in the text face. Both wait for Apply, and a refused name keeps its editor open with the reason | [Yue 2026-11-07; Yue 2026-12-19 for the names: "Would it be better to just make these editable fields?"; the tint at rest approved Yue 2026-12-19; inferred for the wait, from the pending-edit rule] |
| Dialog field | A value typed into a form | A bordered box, because it is a control. The label column fits the longest label. One drawing, the class `textfield` in `next/next.css`: the Parameters filter box's strong rule and a button's radius on the panel ground, as tall as a button so a field lines up with its Browse…. Every text field in a dialog or a small form takes it: New project, export, Save a copy, Plan settings, the instrument dialog, the space-group search and its two filters, the folder browser, and Rename…, Add atom… and Save as new plan | [inferred; Yue 2026-11-08 on the overlapping label; Yue 2026-12-18 asked whether the project fields matched the others, and they did not; inferred for the drawing, from the filter box; every dialog settled by Claude 2026-12-18 under Yue's question and the convention rule] |
| Link | Go somewhere | The accent's text role (`--accent-ink`), underlined where it sits in running text | [inferred, from the site] |
| Help term | An explanation is one click away | The help cursor and no other mark. A click opens the term's `rietx.help` entry | [inferred, WP-1203] |
| Fact | A grade, a flag, a state | Words, in a state colour where the tone is a judgement, with no border. A bordered box is a control, so `.chip` and `.pill` go as their panels are redrawn | [inferred, from principle 2 and the site] |

- A tooltip says what a click does, as a verb phrase, or shows the whole of a value the layout cut short. An explanation is a help entry and never a tooltip. A tooltip appears after a short hover and at once on keyboard focus, with any shortcut on a second line. [inferred, WP-1203]
- A menu takes no heading that restates the button that opened it. Submenus open on hover, click or the arrow key. A menu of checkboxes stays open while you tick. [Yue 2026-11-07, 2026-11-08]
- A menu's groups are told apart by structure, never by weight alone. A rule stands above each group after the first, and the group's heading is set out to the tick's column, so its rows hang under it. [Yue 2026-12-18: "It's almost impossible to see the difference between the heading and the actual plans. Can we use structural elements instead to separate them out?"; inferred for the set-out heading, which waits on Yue]
- A menu keeps the tick's column only where one of its rows can take a tick, or where rows hang under a heading. The rows of any other menu start at its padding. [inferred, WP-2391, from the platforms' menus]
- A menu row the open project cannot use is greyed, and its hover says why. A row greys only when the package is certain it does not apply [Yue 2026-12-18, on the lab plans: "only when certain"]. The keyboard still reaches it. A click refuses it with the same words. Hiding it instead is one switch (`next/plan.ts:UNAVAILABLE_PLANS`). [Yue 2026-12-18 asked for the Plan menu: "can we auto-hide plans that aren't applicable to the loaded data/instrument?", then ruled "dim unavailable items"; inferred for the focus and the refusal, from WAI-ARIA's menu pattern, which keeps an unavailable item focusable]
- Floating layers (popovers, menus, editors, dialogs) share one drawing: the panel ground, a hairline and one shadow. A shadow means "floats above the page", so nothing in the page's flow takes one, except the raised segmented option. [inferred]
- Settings and New project are modal dialogs. New project is one dialog with no steps. [inferred]
- A disclosure stays open when something else is clicked, and keeps its state when the panel redraws. A section never folds itself. [Yue 2026-11-06, 2026-11-08]
- Every control shows the accent focus ring on keyboard focus. [inferred, from the site]
- Hover styles apply only where the device hovers, because a touch screen keeps the hover on the last thing tapped. [inferred, from the site]
- Motion is limited to a short fade or turn on a disclosure or tooltip, and none under a reduced-motion setting. [inferred, from the site]
- Icons are one stroked SVG set in the site's stroke. Each is even and fits its box. A glyph appears only as text, such as ⌘ in a shortcut, and never as an emoji, which draws in colour and in each platform's own picture. [Yue 2026-11-08 on the cog; Yue 2026-11-22 on the emoji padlock; inferred for the set]

## Layout and panels

- Graphs sit on the left in tabs: Pattern, Peaks, Background and Structure. The model sits on the right in tabs: Parameters, Interactive, Plan, Text and Agent. The right-hand tabs switch mode, and two modes never show together. [Yue 2026-11-07; Yue 2026-12-19 for Agent: "the agent interaction should be in the right side panel rather than the console"]
- The top bar holds, left to right, the graphs toggle, the workflow menu, the project name (which opens the File menu), Settings and the model toggle. The status bar holds the console toggle at its left. The bars never change, so no toggle moves. A button in the status bar takes a click over the bar's whole height. [Yue 2026-11-07 on the shape; 2026-12-19 for the status bar's buttons, WP-2387; inferred for the fixed bars]
- Work the window does in the background reports its progress in the status bar, beside Stop, in a run's `(k/N)` form. A graph's title keeps its own text. [Yue 2026-12-17, WP-2376: "Status bar is the right place."; inferred for work other than a saved series' recompute]
- A window that only watches keeps the editing window's shape. Its top bar is tinted and starts with an eye and the word Watching, where the workflow and File menus stand. A verb that has no use there is absent, and a value that can be read is greyed in place. [Yue 2026-12-20, WP-2391]
- A view that follows live work stops following when the person picks something older, says how much has arrived since, and offers Back to live. [inferred, WP-2391; Grafana, Live Share and Figma do this]
- Both side panels collapse, each from a button on its own side that never moves. Graphs and model cannot both be hidden. [Yue 2026-11-07]
- The panels resize as in VS Code. The atom table is fully visible by default. [Yue 2026-11-07]
- The model panel opens at the width the project's atom table needs as it first draws, with room for each movable coordinate's fitted form where the graphs still show their title lines whole, and never narrower than its default width (`MODEL_DEFAULT`). The graphs keep their floor, and then the table scrolls sideways under its fixed Atom column. A width the person dragged wins. [Yue 2026-12-19: "default open the parameters panel to a size where horizontal scrolling is not required if possible"; Yue 2026-12-18 for measuring the project's own table; the room for fitted coordinates is approved, Yue 2026-12-19, WP-2388]
- The start screen shows the newest five recent projects and a `Show all` button with the count, so the examples stay in view under a long list. A first run has no recent projects and shows the examples alone. A path too long for its row is cut at its start, because its end tells two projects of one name apart. [Yue 2026-12-19: "the examples are at the very bottom"; inferred for the five, the button and the cut, WP-2386, from VS Code and Blender]
- Below a width computed from the panels' minimums, the window is one column, graphs above the model. The page never scrolls sideways. [Yue 2026-11-07]
- The graphs carry a title saying what they show, so a preview never reads as a changed fit. [Yue 2026-11-07] *Amended 2026-12-18, round 4:* the Background graph carries no title, since its tab names it. Its title line keeps a state alone, such as "Preview". [Yue 2026-12-18: "drop the title completely, since it's aleady in the tab"]
- The graph title gives way before the view's controls do: it shrinks with an ellipsis and shows the whole text on hover. No control wraps while the title can still shrink. This departs from the first GUI's rule that overflow wraps and never truncates. [Yue 2026-11-09]
- The action bar holds Revert, Apply, the Together or Staged choice, and Apply and refine. While the graphs are hidden it also carries Rwp and GoF beside Refine. [Yue 2026-11-07; Yue 2026-11-09, "try B"]
- The bottom panel holds Console (the Python the window runs) and History (with Compare and Restore). The status bar toggles it, and it starts hidden. One button at the right end of its tab row maximises it over the graphs and the model and restores it, at one place whichever tab shows. The action bar stays on screen, and asking for anything the panel covers restores it. [Yue 2026-11-07 for both views; 2026-12-19, WP-2387: "There needs to be a button to maximize the console."; its action bar, icon and Compare's restore approved on screen the same day; inferred for one shared panel and for the rest]
- A History node named away from its row gives its number first, then its step. [Yue 2026-12-19, WP-2387: "the label on the legend should give the node number as well"; inferred for the order and for places other than the legend]
- The Agent tab is one list in time order: the person's notes, the agent's proposals and each side's work, with the note box at its foot. It shows titles, reasons and numbers, and never the agent's replies. A proposal that lands while the tab is off screen is said on the status bar, as the report's findings are. [Yue 2026-12-19: "the user messages should be positioned in chronological order with the agent actions" and "Changes only in the window"; inferred for the status bar, WP-2398]
- Workflows (peaks and indexing, series, structure solution, rigid bodies) are entries in the workflow menu, never tabs. A workflow keeps the window and shows its steps across the model panel. [Yue 2026-11-07]
- An element of the first GUI (tooltips and manual links, hkl highlighting, the history panel) comes over one at a time, each checked with the maintainer. [Yue 2026-11-07]

## Interaction

Claude inferred rules 1 to 12 from the rulings on background points and peak picking, and the maintainer adopted them on 2026-11-08.

1. Objects placed on a plot share one grammar. Click empty space to add one, click one to select it, drag to move it. Delete removes the selection, and Option-click removes one at once. [Yue 2026-11-08]
2. Esc backs out of the gesture in progress. During a drag it puts the object back, and the dragged mark follows the pointer until then. Right after a drag, while the object is still selected, the first Esc takes the move back. Otherwise Esc clears the selection. [Yue 2026-11-08]
3. Where people place many objects in a row (peaks, background points), a click places one and nothing opens. Where they place one object and then set it up, the new object is selected. An object's bar of actions opens when you select it and closes on ×, Esc or a click elsewhere. [Yue 2026-11-08]
4. The plot shows what takes part, and the list holds everything. An object left out leaves the plot and stays in the list as a greyed row whose tickbox brings it back. A left-out region, such as an excluded 2θ range, stays on the plot as shading, because its position is the information. [Yue 2026-11-08]
5. The list and the plot point at the same thing. A row click frames its object on the plot, with a line where the object has no mark. A click on a mark brings its row into view. [Yue 2026-11-08; Yue 2026-11-23 for a line that is not dotted]
6. Navigation uses the common gestures. Drag a box to zoom, double-click to show everything, scroll sideways to pan. Double-click does nothing else. [Yue 2026-11-08]
7. A control never covers what it is about. The view leaves room above the data for marks and the selection bar. [Yue 2026-11-08]
8. No click moves the layout unless it asks to (principle 4). [Yue 2026-11-08]
9. Hover previews the click. A dashed outline shows where a click would place something, and a mark shows the danger colour while Option is held over it. [Yue 2026-11-08]
10. Every edit can be undone. [Yue 2026-11-08] ⌘Z takes back pending edits first. Then it takes back applied edits, refinement runs and merges, each by checking out the node before it. At a merge that is the first parent, the node the merge was made on. ⇧⌘Z goes forward again. A step back deletes nothing: every node stays in the history. A move made in History is not undone; ⌘Z steps back from where it landed. [Yue 2026-12-17, ruling (b): "let's do b, then." It replaced ruling (c) of the same day, under which ⌘Z stopped at a run.]
11. Ask when the program cannot tell which of several things you mean, and offer the candidates. An action aimed at one object happens at once. An action that reaches past what you pointed at warns first, unless undo can bring the work back. [Yue 2026-11-08]
12. Right-click opens a context menu holding the object's bar actions, and Delete there acts at once. This replaces the first GUI's right-click that removed a peak. [Yue 2026-11-08]

- A table row that has a context menu shows a ⋯ button while the row is hovered or selected, and the ⋯ opens the same menu. A one-button trackpad then has a visible way in. On a Mac, Control-click opens the menu too, and only ⌘ adds to a selection. [Yue 2026-12-17 asked for the clue; inferred for the form, from the start screen's rows]
- A row's ⋯ is no taller than a compact row, and its whole box takes a click. It sits clear of the splitter's grip, which reaches into the panel, and clear of the name's ink. Its size meets Apple's minimum target for macOS. It is narrower than WCAG 2.2's minimum target (SC 2.5.8), and that choice waits on Yue. The sizes and clearances are in `Params.svelte` beside `.atomtab .more`. [Yue 2026-12-17: "Can you just confirm that we don't run into any cases where the button ends up too close to the wall or the text?"; inferred for the sizes, from the measurements in WP-2378]
- Modifier keys keep one meaning each: Option removes, Shift extends a range, and ⌘ (Ctrl elsewhere) adds to a selection. [inferred, from the rounds on selection and peaks]
- Selecting several values and typing one number sets them all. A selection of differing values reads "Mixed". [Yue 2026-11-07 asked for it; inferred for the word]
- Work saves itself, and there is no Save command. ⌘S answers with a short "Saved". [Yue 2026-11-07]
- An edit is pending until Apply. Pending edits survive a close or a crash in a recovery copy kept in rietx's state directory, apart from the project, as editors such as VS Code keep theirs. [Yue 2026-11-09]
- A preview keeps the last fit's scale, so the comparison never moves. [Yue 2026-11-07]
- A window on a plot, such as an averaging width, is set by dragging it on the plot, with a typed field kept in step. [Yue 2026-11-08]
- While a 2θ-range drag is armed, the pointer over the plot is a left-right resize cursor (`col-resize`). A person sees before pressing that a drag will mark a range. [Yue 2026-12-16]
- A slider keeps one number format while you drag it, and clicking its number opens it for typing. Its unit and scale live in a pop-up opened from the parameter's name, and a slider may have a non-linear scale. [Yue 2026-11-07]
- A slider's range ends sit in a field at each end of its track, and a person types in either one. An end that would pass the other end is refused in place. This amends the range's place in the pop-up, ruled 2026-11-07. [Yue 2026-12-17: "add the values of the left and right extremes as editable fields on the left and right of the slider"]
- A slider opens on a range around its value. A full drag to either end changes the pattern by about the same amount. Only a hard limit, such as a size at zero, stops one end sooner. The tracks are linear. [Yue 2026-12-17: "we should leave sufficient slack on each side of the slider for the user to play with"; Yue 2026-12-17 for linear Lorentzian tracks]
- A value may be a typed expression. Typing "=" shows a visible formula mode with a list of names, and the value's popover has an "=" button that opens it. [Yue 2026-11-08]
- A value near one of its limits shows it by text colour and a small mark on the limit's side, wherever the value appears. [Yue 2026-11-08]
- `tests/test_gui_layout_browser.py` checks principle 4. It clicks every control and compares element boxes before and after. A check clicks as a person does, through real pointer events, because a scripted click can reach a control a person cannot. [Yue 2026-11-07; inferred for the method]

## Numbers and words on screen

- Numbers are aligned on the decimal point. A number from 0.01 up to below 10 000 is written plain, and one outside that range in scientific notation. Atom-table numbers are always plain. [Yue 2026-11-07 for scientific by default; Yue 2026-11-09 for the range]
- Settings' Numbers offers "Scientific when small or large", the default, and "Plain". Plain writes every number plain. The choice is the person's, kept with the theme. It reaches every display of a refined value: Parameters, the Interactive tab's sliders, History's comparison and a series' values. `gui/src/lib/numslot.ts` decides the form, and `gui/src/lib/numslot.test.ts` lists each file that writes a number itself and why. [Yue 2026-11-07 for the dialog; the prototype for the words; built on Yue's note of 2026-12-17; inferred 2026-12-17, WP-2378, for every display]
- Switching a number between plain and scientific moves nothing. Each number slot reserves room for an exponent, and the slots come from the last fit, never from an edit. A column a reader scans keeps fixed decimal places. [Yue 2026-11-07; inferred for the slots, and for scanned columns from WP-1209]
- Units follow the value, on the number side, in one column. Sliders are the exception: their units live in the pop-up opened from the name. [Yue 2026-11-07]
- Groups such as cell parameters align on the decimal point. [Yue 2026-11-06]
- No caption or readout restates what the plot shows. [Yue 2026-11-07]
- Labels are few and plain, in sentence case, and use the field's term: "user variables" for the values a person defines. [Yue 2026-11-08 for the name; inferred for the rest]
- A placeholder is a word, such as `default`, never a plausible number. A box with no default has no placeholder. [inferred, WP-1206]
- A placeholder is set in the words' face, even in a number box whose value is mono. [Yue 2026-12-17, who asked why it was mono]
- No centre dot separates facts. Where there is room, each fact takes a label or a column (`Facts.svelte`). In a tooltip, a readout or a one-line status, commas and plain words separate them. A dot inside a product or a hydrate's formula is a symbol and stays. `gui/src/lib/style.test.ts` checks it. [Yue 2026-12-09 for the dots and the structure; inferred for where commas do]
- No tab label is shortened, and no button grows to fill its row. [inferred, WP-1034]
- What a name means is a `rietx.help` entry, and a short label comes from that entry's label field. [inferred, WP-1203, WP-1209]
- History's comparison gives each changed parameter twice. One column holds the change itself. A muted column beside it holds the change as a percentage of the earlier value's size, to three significant figures. [Yue 2026-12-17; inferred, WP-1217 for the muted column and the three figures]
- Text in prose takes the minus sign −, and a number a person may copy takes the hyphen-minus -. [inferred, WP-1213]
- Any sentence the GUI shows (help, empty states, error text) is written under the house documentation style (the `yue-docs-style` skill), in British spelling. [inferred, WP-1201]
- Each sentence the GUI shows has one clause. A second idea takes a sentence of its own. [Yue 2026-12-17: "It's easier to read short sentences than long sentences with lots of clauses."]
- A dialog that reports several findings lists them, one short line each, under a heading that says what the list is, grouped by what each finding is about. Each line names the thing and its state in a few words. Detail goes behind a link to the manual, never into the dialog. The export dialog's list is the first. [Yue 2026-12-17: "I was envisaging something like "Not exported:" then a clearly structured list of things that are not exported or partially exported. My feeling is that users will not read a large amount of prose like this. we could include manual links or something like that if we wanted to give more information."] *Amended 2026-12-18, round 3:* the export list's heading is "Cannot be exported:". A line whose state is the heading's names the thing alone, and those lines lead their group. A group's name takes the muted ink and each thing the ink, so the eye goes to the things. [Yue 2026-12-18: "Instead of not exported, should we say cannot be exported? ... there's not enough to distinguish where the eye should be drawn"; the order and the inks approved by Yue 2026-12-18: "go on all"]
- The Refine choice reads "Together" or "Staged (<plan name>)", in every menu, tooltip, label and manual page. A plan's name is cut with an ellipsis inside its brackets, and hovering the button shows the whole of it. The choice is never called "One cycle": in the field a cycle is one least-squares iteration. [Yue 2026-12-19: "the options should be standard and staged, and then for staged in brackets, the name of the stage"; Yue 2026-12-19, later, on the first word: "go with your leans, except renaming as ticked to standard. I don't want to change all of the other names. Can we say something like "together" or classic? come up with some ideas"; his pick the same day: "Together"; Yue 2026-11-22 for "One cycle"; replaces "As ticked" and "Staged plan, N stages"]
- The Text tab and the action bar never disagree on whether a plan will run. With Together chosen the plan's lines are comments. [Yue 2026-12-19: "if we switch to the none stage plan, the plan would disappear or be commented out or something"; Yue 2026-12-19, later: "go with your leans", for comments over the block's absence]
- A run is answered on screen however fast it was. Its words stay up at least half a second, which delays neither the result nor the next run. Then the status bar keeps one line saying what the run did, until the next one. That line gives numbers, says plainly when no value changed, and calls no fit better or worse. [Yue 2026-12-19: "sometimes when you do a refinement cycle, it's so fast that there's no visible feedback"; Yue 2026-12-19, later: "go with your leans", for the line's form]

## Plots

- The pattern follows rietx's plot conventions in the GUI's colours. Observed points are crosses, sized by how densely they sit, and always clearly visible. The calculated curve is a solid line. The difference sits below on its own axis, in esd, over a band of ±3 esd. Reflection ticks are lenses in their own band at the foot, one row per phase, and never on the difference axis. [Yue 2026-11-07; inferred, WP-1032, for the band]
- Every curve and the data can be hidden and shown. Their labels act as the switches: the curves in one key on the plot at the top right, and each phase's label in the left margin beside its own row of reflection ticks, so a row is told apart by where it is and no label covers a tick. A phase label is cut with an ellipsis to the margin's width and carries no symbol; hovering or focusing it shows the whole name. The key holds still. It lists every curve the project has, in a fixed order. A curve this tab cannot draw keeps its place, greyed, and its hover says why. The Preview label joins at the foot while a preview exists. Its ground is the plot's own, a little see-through, and does not change under the pointer. A hidden curve is not remembered, so a curve a later build adds arrives drawn. [Yue 2026-11-07; Yue 2026-12-01 for the key on the plot; Yue 2026-12-02 for the phase labels in the margin; Yue 2026-12-03 for the key at every width, its Preview label and its ground; Yue 2026-12-17 for the key holding still and its greyed curves; inferred, WP-1032, WP-2245]
- Another fit drawn over the last one (a compared step, an agent's proposal) is a solid line in `--plot-compare`, with its difference in the strip. It lies over the last fit, since the person asked to see it. A fit still running in the agent's copy is dashed and lies under, since nobody asked for it. [Yue 2026-12-19: "The initial proposed fit in dotted gray is quite difficult to view against the data"; inferred for the colour and for what lies over, which wait on Yue, WP-2398]
- A preview is drawn in the accent, and the last fit turns grey only while a preview exists. [inferred]
- Horizontal gridlines run from the intensity ticks across the pattern, as the prototype draws them. No vertical gridlines, no title inside the plot, no shadow. [Yue 2026-11-07, adopting rietx's plot conventions; Yue 2026-11-21 for the horizontal gridlines]
- A scale's mark (√, log, Δ/σ) sits in its axis's tick-label column over the top labelled tick, never in a column of its own and never on a label. [Yue 2026-11-21]
- Every curve and mark stays inside the plot area at any zoom. Nothing is drawn into the axis margins. [inferred, WP-2200]
- No plot shrinks to make room for a control. A control on a plot stays within the plot area's width, and a mark under it gives way. The ‹ › pan buttons sit in line with the x tick labels, at the plot area's left and right edges, and a tick label under a shown button is not drawn. This amends the first placement, which set ‹ outside the plot area and › well in from its corner, under the tick labels. [Yue 2026-12-17]
- A legend puts its symbols in one column on the left, with the labels aligned after them. A colour key goes in empty space inside the plot, never in a margin of its own. [Yue 2026-11-08]
- The hover readout is a strip under the plot, never a box that follows the pointer. A new fact about a mark goes in the strip. The strip's shape follows the data, the tab and the curve toggles, and never the pointer. A slot that varies as the pointer sweeps keeps its place and empties, so the plot above never resizes. [inferred, WP-1213]
- The pointer line is solid text ink (`--fg`), because a dotted muted line is an excluded region's edge. A mark that carries no quantity takes chrome ink and never borrows the muted ink. [inferred, WP-1210, WP-1213]
- Shading for an excluded region spans every pane and stops at the measured range. [inferred, WP-1033]
- Peak marks are lenses that echo the reflection ticks, larger and higher above the peak. A used peak's mark is filled and an unused one has no mark on the pattern. They are blue, the complement of the orange fits. The picked peaks' fitted curve takes the calculated curve's colour, because indexing draws no refinement to confuse it with. [Yue 2026-11-08; Yue 2026-11-09 on the colour; Yue 2026-11-23 for the fitted curve]
- A chosen candidate cell's lines run the plot's full height, under everything, in the strong rule's grey (`--line-strong`). [Yue 2026-11-23]
- A selected mark is drawn larger, with a ring in the text ink (`--fg`). Red, the danger colour, marks only a peak no line explains, and it is the layer's only state colour. Orange stays the fit's alone. [Yue 2026-11-09, provisional]
- A colour scale is perceptually uniform, and a residual map uses a diverging scale centred on zero. [inferred]
- The 3D structure follows crystallography's drawing. The projection is parallel, with no Cartesian axis box. The cell's a, b and c edges are labelled. A bond is drawn in two tones, each half in its own atom's colour. The trackball has no up direction. In ellipsoid mode an anisotropic site shows its three principal ellipses and an isotropic one shows none. The cell frame takes the accent, because a hairline vanishes in a scene. [inferred, WP-1015, WP-1462] The atoms switch on and off as a whole, by a box heading the species in the key, and the bonds and polyhedra stay drawn. [Yue 2026-12-18: "aside from balls or ellipsoids, we should also be able to switch them on/off"; inferred for the box's place, beside Polyhedra's]
- Atoms take the CPK colours by element. The colours of one picture are chosen as a set, so each stays distinguishable from the others drawn with it. [inferred, WP-1015, WP-1029]
- A drawn colour is checked on the rendered result, because a chart can paint something other than the option it was handed. [inferred]

## Checks

These tests hold the rules a machine can check cheaply. A new rule that a machine can check gets a test here.

- `tests/test_gui_palette.py`: the token values and the generated `gui/src/tokens.css`, the plot palette's floor, every text colour's contrast on its grounds, and the ink on the primary fill.
- `tests/test_gui_layout_browser.py`: no click moves the layout, collapse buttons stay where they were, and a phone-width window never scrolls sideways.
- `gui/src/lib/style.test.ts`: no panel sets a register's size, padding or radius, no size falls outside the steps, no source names an emoji character, and no source shows the words "One cycle".
- `gui/src/next/style.test.ts`: the rebuilt page sets no heading in capitals or tracking, keeps a tab's weight when it is selected, lets no component add a family, an italic or a weight of its own beyond the count each had on 2026-12-02, which may only fall, and holds each finished pane at the words' size.
- `tests/test_gui_dist.py`: no built file names a remote host, so every font is the app's own.
- `tests/test_gui_style_guide.py`: this guide names only tokens and tests that exist, carries a marker on every rule, and restates no colour or pixel value.

Where the prototype drew a panel fully, the PR that ports it puts its screenshot beside the prototype's at the same window size. That comparison is for review, not a pixel test (`docs/milestones/gui-overhaul.md` § Acceptance).
