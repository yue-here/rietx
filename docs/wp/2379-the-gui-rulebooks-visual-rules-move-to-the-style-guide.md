# WP-2379 — The GUI rulebook's visual rules move to the style guide

Milestone: gui-overhaul · Status: 🔄 2026-12-16 — claimed by a ghostshift runner
Depends on: —
Priority: P2 2026-12-16 — on the milestone's owed list, and it must land before the swap's deletion PR prunes `gui/CLAUDE.md`

## Goal

`gui/STYLE.md` holds every visual rule the GUI follows, and `gui/CLAUDE.md` keeps only the code
rules a session needs beside them. Each visual rule the two files disagree on, or that no
ruling covers, is a question in this WP for the maintainer.

## Context

- **Source.** `docs/milestones/gui-overhaul.md` § the owed list: "`gui/CLAUDE.md` still holds 36
  visual rules that belong in `gui/STYLE.md`". WP-2134 (closed) listed the 36 under § Visual-style
  rules for the style guide and sorted them against `gui/STYLE.md` on 2026-11-10. No open WP
  owned the move. The sorting is re-done here against the tree at `0f3a5e054`, since both files
  have moved since.
- **The two files.** `gui/STYLE.md` (WP-2142) states how the GUI looks and behaves, with a
  marker on every rule: `[Yue <date>]` for the maintainer's ruling, `[inferred, WP-N]` for a
  motive Claude inferred from the first GUI's work. `tests/test_gui_style_guide.py` holds it to
  existing tokens and files, a marker per rule, and no restated colour or pixel value.
  `gui/CLAUDE.md` is the rulebook loaded under `gui/`. `tests/rulebook_limits.py` caps its bytes
  and `tests/test_docs_consistency.py` checks the paths it names.
- **The method.** Each visual rule falls in one of four kinds.
  1. *Covered*: `gui/STYLE.md` states it. The rulebook copy goes; any code mechanism in it stays.
  2. *Partly covered*: the part `gui/STYLE.md` lacks is merged in, with the rulebook's WP as its
     provenance and an `[inferred]` marker unless the maintainer ruled it.
  3. *Departs or uncovered*: a question for the maintainer (visual questions go to him). The
     rulebook copy stays until he answers. A departure that a dated ruling of his in
     `gui/STYLE.md` already decides is not asked again; it counts as covered.
  4. *Code*: a CSS trap or a mechanism, not a look. It stays in the rulebook.
- The tier of each rule this WP adds: none. It moves rules between two documents.

### The sorting (2026-12-16, against `0f3a5e054`)

Rows 1 to 36 are WP-2134's numbers. Rows 37 to 40 are visual rules added to the rulebook since.

| # | Rule (rulebook section) | Kind | What happens |
|---|---|---|---|
| 1 | Registers own size, padding, radius (House style) | covered | principle 3 and § Checks; dropped |
| 2 | The register table | partly | `.pick` joins § Components as "Row pick"; table dropped |
| 3 | Three type steps; secondary is muted ink, never a size | departs | question 1 |
| 4 | Theme is three-way, stamped as `data-theme` | covered | the three choices are § Colour's; the stamp stays as code |
| 5 | A `.pick` row carries its own hover | partly | merged into row 2's "Row pick"; dropped |
| 6 | A register's width is the call site's | code | stays |
| 7 | A placeholder is a word | partly | "no default, no placeholder" merged; dropped |
| 8 | Chrome is not a palette | partly | "no free hue" and the Trends exception (Yue 2026-12-03, WP-2243 Q5) merged; dropped |
| 9 | State rides on shape, never a second colour | covered | § Plots' red-only peak-layer ruling (Yue 2026-11-09) decides the departure; the old Peaks tab's shapes stay as a code note |
| 10 | A mark carrying no quantity takes chrome ink | partly | pointer-line rule merged into § Plots; the `rxplot.panes` seam stays |
| 11 | Only the Rwp badge may be green | departs | question 2 |
| 12 | Two cascade traps | code | stays |
| 13 | A `ch` column holds at one font and size | code | stays |
| 14 | A non-table-cell `td` is not a cell | code | stays |
| 15 | GUI prose under `/yue-docs-style` | partly | the skill's name merged into § Numbers and words; dropped |
| 16 | A name's meaning is a `rietx.help` entry via `<Help>` | code | the look is § Numbers and words'; the mechanism stays |
| 17 | `title=` is what is left over | partly | "a value cut short, never an explanation" merged into the tooltip rule; the count test stays |
| 18 | A term is a focusable `<span role="button">` | code | the look is § Components' "Help term"; the markup stays |
| 19 | A chip's words are the corpus's | covered | § Numbers and words; `labelFor` and the label test stay |
| 20 | No mute fields | code | stays |
| 21 | Overflow wraps, never truncates | partly | the departure is decided by § Layout's title ruling (Yue 2026-11-09); "no button grows" merged; the `flex-basis` trap stays |
| 22 | A column that must not lose gets a flex basis | code | stays |
| 23 | A tick has its own band | covered | § Plots; dropped |
| 24 | Hiding a curve is by exception | covered | § Plots; dropped |
| 25 | The hover readout is a strip; its shape never follows the pointer | partly | the strip's shape and slots merged; the uPlot-box test and `ch` sizing stay |
| 26 | Prose takes `−`, numbers `-` | covered | § Numbers and words; dropped |
| 27 | Shading spans every pane | covered | § Plots; the `viz/` export clause stays as code |
| 28 | An armed range gesture shows `col-resize` | uncovered | question 3 |
| 29 | Candidate lines under everything | covered | § Plots (Yue 2026-11-23); dropped |
| 30 | A scanned column's places are fixed | partly | the principle merged into § Numbers and words; the formatters stay |
| 31 | A form's column count; a cell is a `subgrid` | code | the old Model form's mechanism; stays |
| 32 | The structure viewer's look is crystallography's | partly | the drawing's details merged into § Plots; two code pins stay |
| 33 | Distinguishability is a property of the set drawn | partly | CPK by element and colours chosen as a set merged; `_CPK`, `phase_palette` stay |
| 34 | The cell frame takes `--accent` | covered | § Plots; dropped |
| 35 | Lanes are half a palette in each place | code | hues in TypeScript, lightness and chroma in CSS, the floor in the palette test: where the values live; stays |
| 36 | A difference is given twice, as % of \|a\| | uncovered | question 4 |
| 37 | Every choice ships a default (Defaults) | partly | "measured across phases" merged into principle 8; section dropped |
| 38 | Both side panels collapse (Shell) | covered | § Layout; "session-local, unpersisted" stays as code |
| 39 | At `/next` a peak mark is a lens (Plot) | covered | § Plots; `LENS_HEIGHT` stays |
| 40 | A curve that cannot be drawn is listed, disabled, with its reason (Plot) | departs | question 5 |

Counts: 12 covered, 13 partly covered and merged, 5 sent to the maintainer, 10 code.

## Non-goals

- No code change. The GUI draws what it drew.
- The rulebook's byte budget in `tests/rulebook_limits.py` is not lowered. Sibling runners are
  editing the rulebook, and the swap's deletion PR prunes it next.
- No answer to the five questions is guessed. Their rules stay in the rulebook as they were.

## Tasks

- [x] Claimed.
- [ ] The merges of § The sorting into `gui/STYLE.md`.
- [ ] The covered and merged rules dropped from `gui/CLAUDE.md`, their code halves kept.
- [ ] The five questions written into the handover entry.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_style_guide.py tests/test_docs_consistency.py -n auto --dist loadgroup
.venv/bin/python -m tests.rulebook_limits
.venv/bin/python -m ruff check src tests examples
```

## Handover log
