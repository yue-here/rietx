# WP-2250 — one space-group typesetter: `lib/spacegroup.ts:typesetSpaceGroup` for every caller

Milestone: gui-overhaul · Status: 🔄 2026-12-02 — claimed by a ghostshift runner
Depends on: —
Priority: P4 2026-12-02 — bookkeeping: a second parser of one symbol grammar, whose absence changes no number and no decision; owed by the milestone record

## Goal

The GUI parses a Hermann-Mauguin symbol into typeset pieces (italic letters, a barred
rotoinversion, a subscripted screw axis) in one function, `gui/src/lib/spacegroup.ts:typesetSpaceGroup`,
and every place that draws a typeset symbol calls it. Every such place draws the same pixels as
before. Where today's places draw one symbol differently, the difference is recorded with
screenshots and put to the maintainer, and each place keeps its drawing until he rules.

## Context

### The two functions, read on `c7fc24447`

- `gui/src/lib/spacegroup.ts:typesetSpaceGroup` (WP-2126) returns `SgToken[]`: `italic`,
  `digit`, `bar`, `screw` (digit and subscript), `slash`, and `ext` for an origin or axes
  choice (`:H`, kept as `":H"`). It merges adjacent italic tokens, so `F m -3 m` gives one
  italic run `Fm`. `spaceGroupText` reads the tokens back as plain text (`P6_3/m`).
- `gui/src/lib/symmetry.ts:symbolTokens` (WP-2131) returns `{tokens: SymbolToken[], ext}`:
  `letter`, `digit`, `bar`, `screw`, `slash` (text `/`), with the setting returned apart and
  trimmed (`H`). It does not merge, so `F m -3 m` gives two letter tokens, `F` and `m`.

Both split the symbol at `:`, then at white space, then each word at `/`, and read a part by
the same three patterns (`-d` a bar, `dd` a screw, `d` a digit, anything else letters).

### Where a typeset symbol is drawn

| Place | Page | Component | Function today |
|---|---|---|---|
| Recent projects on the start screen | today's and `/next` | `gui/src/SpaceGroup.svelte`, from `panels/Start.svelte` and `next/Start.svelte` | `symbolTokens` |
| A phase in the New project dialog | today's | `gui/src/SpaceGroup.svelte`, from `panels/NewProject.svelte` | `symbolTokens` |
| A phase's header in the Parameters panel | today's | `panels/Params.svelte` | `typesetSpaceGroup` |
| A phase's header in the Parameters panel | `/next` | `next/Params.svelte` | `typesetSpaceGroup` |
| Extinction classes, their space groups and the Adopt line in the Judge step | `/next` | `next/Candidates.svelte`'s `sg` snippet | `typesetSpaceGroup`, called once per word |

Plain-text symbols are not typeset and stay out of this WP: the Model panel's symbol field,
`panels/Peaks.svelte`'s space-group list, `panels/Structure3D.svelte`'s caption, and
`next/SpaceGroup.svelte`, the symmetry editor.

### What disagrees, measured on `c7fc24447`

Measured over every symbol gemmi's table spells (`xhm()`, `hm` and `short_name()` of each
entry, 1135 distinct strings):

1. **Italic runs.** The two functions' tokens agree on every symbol once `symbolTokens`'s
   letters are merged. 343 of the 1135 symbols differ before that merge (`P m m m`, `F m -3 m`).
   Merging is visible: in `app.css`'s `.sg` face at 13 px, 56 of the 343 render different
   pixels and 108 a different width, at most 0.03 px narrower, because the font kerns inside one
   text run. The Parameters headers draw merged runs. The start screen, the New project dialog
   and the Judge step draw one run per word (the Judge step's `sg` snippet calls the function a
   word at a time, so nothing merges). Under the Judge step's and the headers' stylesheets, every
   `<i>` carries `margin-right: 0.08em`, so a run per word also opens a gap of about 1 px between
   `F` and `m` there.
2. **The setting.** The start screen and the New project dialog draw `R -3 c:H` as the symbol
   then `:H` in the muted colour and the window's sans face (the component's leading space is
   dropped by Svelte's whitespace rule). The Parameters headers and the Judge step draw `:H` in
   `<small>` inside the serif face.
3. **Four stylesheets for `.sg`.** `app.css` (the start screen and the New project dialog) draws
   a rotoinversion's bar as a 0.07 em rule above the digit and spaces letters by 0.015 em. The
   three component sheets (`panels/Params.svelte`, `next/Params.svelte`, `next/Candidates.svelte`)
   draw it with `text-decoration: overline`, add 0.08 em after each italic run, and differ among
   themselves in letter spacing and in the subscript's size (`--text-xs` in the two headers).

None of these is a typesetting rule the maintainer ruled between. His rulings of 2026-11-06,
11-07 and 11-08 (WP-2126, WP-2131) say: a serif face, letters italic, a rotoinversion under a
bar, a screw axis with its subscript, no spaces, and the setting kept beside the symbol. So this
WP keeps each place's drawing and brings the three to him.

### Approach

Keep `typesetSpaceGroup`: three of the four call sites already use it, it carries the setting
as a token, and `spaceGroupText` reads it. Remove `symbolTokens` and `SymbolToken`. Until the
maintainer rules on item 1, the merge is an option of the one function, `mergeItalics`, on by
default, which `SpaceGroup.svelte` turns off. His ruling deletes the option. The three call
sites that already used `typesetSpaceGroup` are unchanged, so no file a parallel WP edits is
touched.

The proof of identity has two halves. `gui/src/lib/spacegroup.test.ts` replays every symbol of
the live vocabulary through a frozen copy of the old `typesetSpaceGroup` and through the kept
one, as the headers call it and as the Judge step calls it (a word at a time).
`gui/src/SpaceGroup.test.ts` mounts the component and a frozen copy of it as it stood
(`gui/src/test-SpaceGroupOld.svelte`, with `symbolTokens` inside) for every symbol, and asserts
equal markup. The vocabulary is a committed corpus a pytest writes from gemmi's
table and from `indexing.extinction.extinction_symbol` (gui/CLAUDE.md's "Python owns a
vocabulary; TypeScript replays a committed corpus of it"). Then a browser pass screenshots
every place in the table above on the committed dist before the change and on the rebuilt dist
after it, and compares them pixel for pixel.

### Tier

No flag, threshold or automatic action. The change is a refactor of display code.

## Non-goals

- Settling the three disagreements above. They are visual questions, which go to the
  maintainer (gui/STYLE.md), and each place keeps its drawing until he rules.
- One `.sg` stylesheet, or one Svelte component drawing every typeset symbol. Both follow from
  his ruling, since today the four sheets draw differently.
- Typesetting the plain-text symbols listed above.
- The Judge step's en dash for an extinction symbol's `-` position, which belongs to the
  extinction symbol and not to the space group.

## Tasks

- [x] Filed and claimed (this commit). No open WP owns the duplicate: it sits in
  `docs/milestones/gui-overhaul.md` § Owed to the port, from WP-2126's leftovers.
- [x] A corpus of every symbol the package spells, `tests/data/gui/space_group_symbols.json`,
  written by `tests/test_gui_space_groups.py` from gemmi's table and the derived extinction
  symbols, and replayed by `gui/src/lib/spacegroup.test.ts` through frozen copies of both old
  functions and the kept one.
- [x] `typesetSpaceGroup` takes `mergeItalics`; `SpaceGroup.svelte` calls it; `symbolTokens`
  and its tests go; the dist is rebuilt.
- [ ] Before and after screenshots of every place in the table, compared pixel for pixel, and
  screenshots of each disagreement for the maintainer.
- [ ] The milestone record's owed item is closed, and the three questions are recorded here.
- [ ] Skill: none. No agent driving rietx reads the GUI's typesetting.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_space_groups.py tests/test_gui_dist.py
.venv/bin/python -m ruff check src tests examples
```

The browser comparison reports zero differing pixels at every place in the table.

## References

The maintainer's typesetting rulings of 2026-11-06 to 11-08, restated in WP-2126 and WP-2131.

## Handover log

- **2026-12-02** — filed by a ghostshift runner on `c7fc24447`, from the milestone record's owed
  list. No open WP owns the duplicate. The token comparison above ran on a scratch probe; the
  committed corpus and vitest are task 2.
