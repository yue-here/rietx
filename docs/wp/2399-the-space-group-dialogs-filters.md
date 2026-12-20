# WP-2399 — The space-group dialog filters by crystal system and centring

Milestone: gui-overhaul · Status: 🔄 2026-12-20 — claimed by @yue-here
Depends on: —
Priority: P3 2026-12-20 — a view over what the list already holds; typing part of a symbol is the workaround

## Goal

In `Change space group…`, a person narrows the list of settings by crystal system and by
centring, and typing a crystal system (`cubic`, `mono`, `cubic F`) in the search finds its rows.

## Context

The maintainer asked for it on 2026-12-20: "For the GUI, the space group selector should have
filters for the different crystal systems and centerings. The text search should also be able to
search through the crystal system."

### Where it lives

- `gui/src/next/SpaceGroup.svelte` is the dialog, and `gui/src/next/spacegroups.ts` its search
  (`matchGroups`, `namedRows`), pure and tested by `spacegroups.test.ts`. Both were built in
  WP-2378.
- `GET /api/spacegroups` serves `src/rietx/gui/symmetry.py:space_group_table`, one row per
  setting: `number`, `xhm`, `short`, `system`, `setting`. It carries no centring, and needs
  none: the letter is the first of `xhm`, so the page reads it (2026-12-20).
  `tests/test_gui_server.py:test_spacegroups_route_lists_every_setting_from_gemmi` pins it.
- `gui/STYLE.md` § the table of controls decides what a filter is drawn as. Chips are out
  (principle 2, and the Fact row). The dialog is 480 px wide.
- The New project wizard types a symbol in a plain field with no list (`NewProject.svelte`).

### Measured on gemmi 0.7.5's table, 2026-12-20

564 settings. By system: orthorhombic 247, monoclinic 115, tetragonal 88, cubic 43, trigonal 32,
hexagonal 27, triclinic 12. By the first letter of `xhm`: P 295, I 84, C 51, B 44, A 43, F 33,
R 14.

1. **`centring_type()` is the wrong source for this filter.** It answers `P` for the seven
   `R …:R` settings (`R -3 m:R`), because the cell on rhombohedral axes is primitive. A person
   who filters on R wants both settings of 166. The symbol's own first letter gives 14 rows
   under R, so the filter reads the letter of `xhm`, and never `short`, which spells the
   hexagonal setting `H-3m`.
2. **A system word of two letters or more collides with no symbol.** No prefix of two to five
   letters of a system's name occurs in any of the 564 symbols with spaces removed. One letter does
   collide: `c` is in 177 settings, `m` in 239, `h` in 7. So a word of two letters or more that begins a system's
   name is a system, and one letter stays a symbol fragment. `tri` is both triclinic and
   trigonal, and keeps both.

### Behaviour the filters must not break

- **The dialog opens holding the current symbol**, so a filter ANDed with that text would
  empty the list at the first click. Text the person has not typed (the opening symbol, or a row
  they picked) does not narrow the list once a filter is set.
- **Enter never lets gemmi choose a setting** (design Rule 1, `namedRows`). Text naming a
  symbol the filter hides still resolves against the whole table, because the server would settle
  a bare `Fd-3m` by itself. Text that is only a system names no group, so Enter walks to the
  list and does not send `cubic` to the server.
- Typing never moves the preview below the list, so the list keeps its fixed height.

### Practice

ICSD and the CSD's search forms take crystal system and centring as two separate fields, and VESTA
narrows its space-group list by crystal system (recall, not checked).

### Tier

No heuristic, threshold or default. The filters start empty and the list is then the one shown
today.

## Non-goals

- The New project wizard's typed symbol field gaining the list.
- Filters by Laue class, point group or extinction symbol. Those belong to the Judge step.
- `rhombohedral` as a search word. It is a lattice system, and the R filter answers it.

## Tasks

- [x] The centring, read off the symbol's first letter in `spacegroups.ts:latticeLetter`; the
      server is unchanged
- [x] The search reads crystal-system words beside a symbol or a number
- [x] The two filters in the dialog, with the opening text and Enter handled as above
- [x] Vitest, a real-click browser check (row 125 of `tests/test_gui_inventory_browser.py`), and
      the manual's line in `gui-guide.md`. CI's bot rebuilds the dist on merge
- [ ] The look goes to the maintainer (a visual choice is his)
- [x] Skill: none. The agent skill drives the Python API, and this is a dialog

## Acceptance

With R set, the list holds 14 settings. With cubic and F set it holds 14. `cubic F` typed with no
filter gives the same 14 rows.

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_server.py tests/test_gui_manual.py tests/test_docs_consistency.py
.venv/bin/python -m ruff check src tests examples
```

## References

- *International Tables for Crystallography*, Volume A: crystal systems, and the R lattice on
  hexagonal and rhombohedral axes.

## Handover log

- **2026-12-20** — created from the maintainer's request of the same day. The dialog already
  searches numbers and symbols and shows each row's system, so what is missing is the centring,
  the two filters and the system words. No open WP owns it: WP-2378 built the search and has one
  task left, a TOPAS check. Filed as 2397 and renumbered within the hour, because a ghostshift
  runner held 2397 and 2398. Next: the first task.
