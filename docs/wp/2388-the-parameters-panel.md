# WP-2388 — the Parameters panel: U^ij under its atom, names typed in the row, and no sideways scroll

Milestone: gui-overhaul · Status: ✅ 2026-12-19 — U^ij sits under its atom, names are typed in the row, and the panel opens wide enough; PR #2378, its screens approved by the maintainer
Depends on: 2378 (the swap: the page this changes)

## Goal

An atom's U^ij reads as part of that atom, with one control that frees it all and one that folds
it away. An atom's label and species are typed where they stand. The panel opens wide enough
that the atom table needs no sideways scroll wherever the window has the room.

## Context

The maintainer, 2026-12-19, using the page after the swap:

> For the anisotropic ADPs, can we make it clearer that the parameters belong to the atom above
> it? Currently, the UIJ symbol sits at the same rank as the atom symbol. once expanded, UIJ
> should also have the option to refine all and to collapse the section.

> Why do we make it so that we have to click the 3 dots to change the atom species and label?
> Would it be better to just make these editable fields?

> default open the parameters panel to a size where horizontal scrolling is not required if
> possible.

### U^ij under its atom

Reproduced on main (318b7f101) with the fluorapatite example. The box that refines the whole
tensor existed, and the page as it opens did not show it: in staged-plan mode, the default, it
gave way to a faint stage badge. It stood in the padlock's column, far from the U^ij word. There
was no way to fold the matrix.

The panel already has a drawing for "these rows belong to that name", its group head: a chevron
in the gutter, the name, the box that frees every row, then "n free", with the rows one step in.
U^ij now takes it, once in from its atom. Three points are particular to it.

- **The box stays in staged-plan mode.** A group's box gives way to its stage there, and an atom
  cell's does not. The tensor's box stands in for the atom's Biso box, so it follows the cells.
- **It starts open.** An atom is anisotropic because somebody asked for it.
- **No line is drawn from parent to child.** No other nesting in the panel has one.

**The rest of the class.** Read from `lib/paramtree.ts`, where every phase path gets its place.
Occupancy and Biso are cells of the atom's own row. Cell, size and strain, Stephens coefficients,
extinction and rigid bodies belong to the phase, and their groups stand one step under it. No
other row sits under an atom at the atom's rank. One family sits further away: a magnetic
moment's components (`phases.*.atoms.*.moment.*`) are drawn as a group of the phase, and its rows
do not say which atom they belong to. Left here, since where a moment goes is a layout choice of
its own.

### Label and species in the row

**Why they were in the menu.** WP-2214's row 128 records "the maintainer, 2026-11-07 (label and
species locked in the row)", and WP-2216 built that. The maintainer's words of that day ask for
"a way to lock individual atom positions" and for the row to show "atom label/id _and_ species".
They ask for a padlock on the position and for two columns. No quotation asks for the names to
be locked. His words of 2026-12-19 settle it either way, and row 128 is amended.

Practice, checked 2026-12-19:

| Program | Label | Species |
|---|---|---|
| GSAS-II 5.8.4 | typed in the atom grid's Name cell (`GSASIIphsGUI.py:4660`, `ChangeAtomCell`) | double-click the Type cell for a periodic table; the pick also renames the atom (`:4746`, `AtomTypeSelect`; source) |
| VESTA | a text box above the site list; "In-place editing of a list item is also supported" ([manual § 6.3](https://jp-minerals.org/vesta/en/doc/VESTAch6.html)) | a text box, or a periodic table behind Symbol… |
| Olex2 | typed, `name O1 O2` ([`name`](https://www.olexsys.org/olex2/docs/reference/commands/name/)) | the same command, `name $q C` |
| Profex | the structure file's text (recall) | the same (recall) |
| Grids on the web | Enter or F2 opens a cell's field, Escape can undo the edit, Tab goes to the next ([ARIA grid pattern](https://www.w3.org/WAI/ARIA/apg/patterns/grid/)) | |

None hides a name behind a menu. No concrete fault turned up in typing them in place, so it is
built. GSAS-II's renaming of an atom when its type changes is not copied: a label is a name the
person chose, and constraints in a paper or a script may use it.

How it behaves:

- **An edit waits for Apply**, as every other tinted value does, and shares the pending count,
  Revert, ⌘Z and the recovery copy. The menu's version acted at once, and so refused while any
  number was pending.
- **A refusal is at the cell.** Enter or Tab asks the server (`POST /api/params/atoms`, Apply's
  own rehearsal), and a refused name keeps the editor open with the reason: a species with no
  form factor (no scattering length in a neutron project), a label another atom of the phase has, an empty one, one with `. * ? [ ]`, or
  digits alone. A name left by a click elsewhere turns red, and Apply waits.
- **What refers to the atom follows.** Ties, holds, restraints and formulas hold paths, which a
  rename leaves alone. A rigid body lists labels in five places, and the rename rewrites them.
  On main, renaming a body's atom was refused.
- **Two labels cannot trade in one Apply.** `Refinement.edit` matches atoms by label, so a swap
  would carry each atom's holds and ties to the other. The second rename is refused until the
  first is applied.
- **Keys.** Tab goes from label to species and on, Shift-Tab back, Escape leaves the name as it
  was. During a run the names are text.
- **A stray click** opens an editor and changes nothing. A typed edit shows as pending, so an
  accidental one is seen before Apply.

**What is left in the atom's ⋯:** Anisotropic ADPs and Delete. Both stay. The first has no other
home, and Delete's other home is a key. Two items earn the button, since it is the only visible
way to either.

### Values without their esds after a run

Found while the width was tested, and older than this work. The panel reads its rows when the
history moves, and a run commits its last node just before it publishes its result. A read in
between returned the fitted values with no esds, and no later change asked again. Under a load
of 20 to 30 it happened on 6 of 57 pages. The route already marks such an answer `live`, so the
panel now reads once more when the run ends. After that, 54 of 54 pages showed their esds at
a load of up to 95.

### The opening width

Measured on main at a 1440 px window, default density. "Over" is how far the atom table is wider
than its box.

| State | Panel, main | Over, main | Panel, now | Over, now |
|---|---|---|---|---|
| fluorapatite as opened | 793 | fits | 843 | fits |
| one special-position atom made anisotropic, same page | 793 | 1 | 843 | fits |
| one general-position atom made anisotropic, same page | 793 | 480 | 843 | fits |
| every atom anisotropic, reopened | 1058, its cap | 164 to 215 | 843 | fits |
| positions and U^ij refined, same page | not measured | not measured | 843 | fits |
| NAC as opened | 785 | fits | 843 | fits |

- **The cause was one number.** An isotropic start on a hexagonal cell leaves U₁₃ at −7.1 × 10⁻¹⁹.
  It was written plain, with 24 decimal places, and widened three columns. A U^ij with no esd is
  now written to six places, a coordinate's width. The editor still opens on the stored value.
- **A fitted coordinate is wider than an unfitted one**, 0.3395(12) against 0.333333 or 0.25. So
  a panel measured before the fit scrolled after it. The opening width now leaves each movable
  coordinate that room. It costs the graphs 50 to 58 px at 1440. Only graphs wide enough to
  show every control on their title lines give it (`GRAPHS_WHOLE`, 1.4 times their floor: 535 px
  against the 532 the Structure tab needs). At 1280 the panel opens at 793, the table as drawn.
- **The matrix takes no more width than the coordinates above it**, so ticking Anisotropic ADPs
  moves nothing.
- **The Background tab has no title** and still kept 9em for one, which pushed its controls out of
  a 597 px graph. It keeps none now.
- **When the window has no room**, under about 1175 px, the graphs keep their floor, the panel
  takes the rest, and the table scrolls sideways under its fixed Atom column. At 1152 px it is
  over by 21, at 1024 by 149.
- **A dragged width is the person's.** The project keeps it, and a double-click on the divider
  returns to the measured one.

Not generalised: `AnisoU.isotropic` still stores the round-off. Only its drawing changed, since a
stored value moves a fit's start.

## Tasks

- [x] U^ij drawn as a child of its atom: chevron, box in both refine modes, free count, fold
- [x] label and species typed in the row, pending until Apply; `PATCH /api/params`'s `atoms` arm
      and `POST /api/params/atoms`
- [x] the opening width leaves room for fitted coordinates; a U^ij never widens the table
- [x] the rows are read again at a run's end when the last read came during it
- [x] STYLE.md, WP-2214's row 128 and the manual say what the page now does
- [x] Skill: none; nothing here changes what an agent calls in python
- [x] the maintainer has looked at the screens: approved 2026-12-19, "go with your leans"

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_server.py -k name
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_panel_width_browser.py tests/test_gui_inventory_browser.py
```

## Non-goals

- Where a magnetic moment's components are drawn (§ U^ij under its atom).
- What `AnisoU.isotropic` stores.
- The other three notes of 2026-12-19: the start screen (WP-2386), the bottom panel
  (WP-2387) and the run controls (WP-2389).

## Handover log

- **2026-12-19** — built, as PR #2378. An anisotropic atom's matrix now reads as part of its
  atom, folds away, and is freed by one box whichever way the refinement runs. An atom is
  renamed, or its species changed, by typing in its row. The atom table opens without a sideways
  scroll at 1175 px and wider, and stays so after a refinement at about 1380 px and wider. On the
  way an older fault turned up and is fixed: a refinement's esds could stay missing from the
  panel until something else changed.

  *Done.* § Context has each piece. `/code-review high --fix` found four faults, all fixed: a
  refusal shown in the wrong cell's editor, a refusal that outlived the model change that cured
  it, an X-ray lookup on a neutron project, and the Background tab's controls pushed out of a
  597 px graph. The last is why the room for fitted coordinates now yields to the graphs.

  *Measured* (macOS arm64, `[dev]` venv, main merged in, a loaded machine). Vitest 1165 passed and svelte-check
  clean. The GUI's non-browser tests with the docs-consistency and manual-API tests: 580 passed,
  1 skipped. Five browser test files (layout, panel width, inventory, the page itself, recovery):
  75 passed and 1 failed. This work's new layout test had moved the history of a project it
  shared, which broke the slider-drag test after it. It serves its own project now, and the two
  pass together; the five files were not run whole again after that. The fast suite did not run here, since other suites held the machine:
  CI's run on the pull request's head is the full one.

  *Gotchas.* Selecting an atom's row needs a click on a cell that is not typed in, such as the
  Wyckoff letter, since a click on a name opens its editor. A test that adds a run and reads the
  panel may meet the rows twice, once with `live` set.

  *Settled by Claude*, each open to reversal: names wait for Apply rather than acting at once
  (the pending-edit rule; the menu's version acted at once); the U^ij box stays in staged-plan
  mode (an atom's cells keep theirs); two labels cannot trade in one Apply (`Refinement.edit`
  matches by label).

  *The maintainer's answers*, 2026-12-19, on the pictures: "go with your leans". So a label and a
  species carry the editable tint all the time, as numbers do, and the panel keeps its 50 px of
  room for fitted coordinates.

  *Next*: nothing is left here. No skill row, theory equation or audit row is owed, since nothing
  an agent calls in python changed. Where a magnetic moment's components are drawn is the one
  thing seen and left (§ U^ij under its atom); it has no owner until somebody asks for it.
- **2026-12-19** — created. WP-2378 owns the swap and its Tasks are the inventory's gaps, so
  these notes on the finished page take their own file, as the maintainer's shift asked.

