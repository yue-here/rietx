# WP-2399 — The space-group dialog filters by crystal system and centring

Milestone: gui-overhaul · Status: ✅ 2026-12-20 — two filters and a search that reads crystal systems; the maintainer approved the look; PR #2405
Depends on: —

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
   collide: `c` is in 177 settings, `m` in 239, `h` in 7. So a word of two letters or more
   that begins a system's name is a system, and one letter stays a symbol fragment. `tri` is both triclinic and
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
- [x] The look goes to the maintainer (a visual choice is his). *Approved 2026-12-20:* "Looks
      right", on round 2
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

### 2026-12-20 (4th session) — closed: the look is approved

The maintainer approved round 2 of the dialog ("Looks right"), so every task is done and the work
package closes. A person can find a space group by its crystal system and centring as well as by
its number or symbol.

*Next.* Nothing is left here. PR #2405 waits for its merge. The Python 3.9 defect found on the way
is in WP-2385's `### Inherited`.

### 2026-12-20 (3rd session) — round 2 of the look

The two filters now line up with the rest of the dialog. The maintainer, on the first round: "the
arrow position in the drop-down buttons seem inconsistent with others in the gui (too close to the
edge). the two dropdowns also look very haphazard, with the whitespace on the right."

*Done.* The browser's arrow is replaced by the menu buttons' chevron, 10 px from the edge, as the
words are. The two boxes are equal and span the dialog. Vitest 1202 passed, and the dialog was read
in chromium in both themes.

*Not generalised.* The page's other drop-down lists (Instrument, Structure, History, the indexing
search, New project) still draw the browser's arrow. Changing them is a look the maintainer has not
asked for.

*Next.* The maintainer looks at
[round 2](https://github.com/yue-here/rietx-review/blob/026c7aab30e9715659c48c2e8993c1f7c4c55959/2399/README.md). If it stands, tick the
last task and close.

### 2026-12-20 (2nd session) — built; the look is out for review

A person changing a phase's space group can now cut the list of 564 settings down by crystal
system and by centring, or type `cubic` or `cubic F` in the search. Nothing on the server
changed, and no fit can be affected. The one thing left is the maintainer's look.

*Done.* Two drop-down lists under the search field. `spacegroups.ts` gains `filterGroups`,
`latticeLetter` and `readQuery`. The `textfield` drawing in `next.css` now covers a `select` that
asks for it. No other select on the page changed.

*Settled by Claude.* (1) The server row gained no field, because the letter is the first of
`xhm`. (2) Each filter holds one choice. (3) Text naming a symbol the filters hide clears the
filters, so the named group is on screen when it is previewed. (4) Picking a row under a filter
leaves the list in place with the row marked; with no filter the list narrows to the pick, as
before. (5) `R` gives both settings of an R group.

*Measured* (macOS arm64, `[dev]` plus playwright). Centring R 14 settings, cubic 43, cubic with F
14, `cubic F` typed 14, read in chromium in both themes with no page error. Vitest 1200 passed
before the review's two fixes and the two tests that hold them. The server, manual, docs and dist
tests: 346 passed, 1 skipped. The browser walk's parameters section and the layout-shift sweep
(43) passed. The fast and full suites did not run here: the change touches no package Python, and
other sessions were running suites. CI runs the fast one.

*Review.* `/code-review high` found two defects, both fixed, each with a test that fails without
its fix. A filter changed after a pick still narrowed by text the field no longer showed, and
Enter under a filter marked a row out of view.

*Gotcha.* `npm --prefix gui run build` and `wp_index.py` fail under the Mac's own Python 3.9,
which has no `newline=` in `Path.write_text`. Put `.venv/bin` first on `PATH`. Left for WP-2385.

*Next.* The maintainer answers
[the review page](https://github.com/yue-here/rietx-review/blob/629d17d75fe3debb94c0326ca90f505485016f46/2399/README.md). If the
drop-down lists stand, tick the last task and close.

- **2026-12-20** — created from the maintainer's request of the same day. The dialog already
  searches numbers and symbols and shows each row's system, so what is missing is the centring,
  the two filters and the system words. No open WP owns it: WP-2378 built the search and has one
  task left, a TOPAS check. Filed as 2397 and renumbered within the hour, because a ghostshift
  runner held 2397 and 2398. Next: the first task.
