# WP-2250 — one space-group typesetter: `lib/spacegroup.ts:typesetSpaceGroup` for every caller

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: one typesetter and one component draw a space-group symbol at every place (PR #1971)
Depends on: —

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
- Typesetting the plain-text symbols listed above.
- Changing the Judge step's en dash for an extinction symbol's `-` position. The typesetter
  now draws it, so the Judge step can call the one component, but it draws as before.

## Tasks

- [x] Filed and claimed (this commit). No open WP owns the duplicate: it sits in
  `docs/milestones/gui-overhaul.md` § Owed to the port, from WP-2126's leftovers.
- [x] A corpus of every symbol the package spells, `tests/data/gui/space_group_symbols.json`,
  written by `tests/test_gui_space_groups.py` from gemmi's table and the derived extinction
  symbols, and replayed by `gui/src/lib/spacegroup.test.ts` (the kept function against a frozen
  copy of itself) and `gui/src/SpaceGroup.test.ts` (the component against a frozen copy).
- [x] `typesetSpaceGroup` takes `mergeItalics`; `SpaceGroup.svelte` calls it; `symbolTokens`
  and its tests go; the dist is rebuilt.
- [x] Before and after screenshots of every place in the table, compared pixel for pixel, and
  screenshots of each disagreement for the maintainer.
- [x] The milestone record's owed item is rewritten to the three questions, which are recorded
  below.
- [x] Skill: none. No agent driving rietx reads the GUI's typesetting.
- [x] Apply the rulings of 2026-12-03 (§ Questions): one italic run everywhere, and today's
  Parameters header's sheet for every place. `SpaceGroup.svelte` draws all five places and
  app.css's `.sg` is the one sheet; `mergeItalics`, the three component sheets and the frozen
  test copies are deleted; the milestone's owed item is closed.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_space_groups.py tests/test_gui_dist.py
.venv/bin/python -m ruff check src tests examples
```

The browser comparison reports zero differing pixels at every place in the table.

## References

The maintainer's typesetting rulings of 2026-11-06 to 11-08, restated in WP-2126 and WP-2131.

## Questions for the maintainer

All three were ruled on 2026-12-03 (§ Handover log), and the build draws the rulings. Three visual questions, each sent by the rule that visual questions go to the maintainer
(gui/STYLE.md). The pictures are in
[2250-screenshots/](2250-screenshots/): each is the whole window with the symbol boxed in red,
and the symbol's row at 4x below it.

1. **One italic run, or one per word?** `Pm3̄m`'s letters are one italic run in both
   Parameters headers (`q1-header-today.png`, `q1-header-next.png`). They are one run per word
   on the start screen and in the New project dialog (`q1-start-next.png`,
   `q1-newproject-today.png`), and in the Judge step (`q1-judge-next.png`). In the start screen's
   face the difference is a fraction of a pixel of kerning. In the Judge step each run carries a
   0.08 em right margin, so `P` and `m` stand about 1 px apart. *Lean: one run everywhere, as
   print sets a symbol. The ruling deletes `mergeItalics`.*
2. **Where the setting goes.** `R -3 c:H` ends in `:H` set small in the serif face in the
   headers (`q2-header-next.png`). On the start screen and in the New project dialog it is `:H`
   in the muted colour and the window's sans face (`q2-start-next.png`). The two WPs read
   your rulings differently: WP-2126's code reads those of 11-06 and 11-07 as "kept, small,
   after the symbol", and WP-2131's reads that of 11-08 as "beside the symbol rather than
   typeset". *Lean: small in the serif face, the 11-07 form.*
3. **One `.sg` look.** Four stylesheets draw the symbol (Context, item 3). They differ in how the
   bar sits over a rotoinversion (a drawn rule against an overline), in letter spacing and in
   the subscript's size. One component with one sheet would follow from questions 1 and 2, and
   needs your pick of the bar and the spacing from the pictures above. *No lean.*

## Handover log

- **2026-12-03 (fourth session)** — closed in PR #PRNUM (branch `close-gui-wps-2026-12-03`), by
  a ghostshift close-only runner. The GUI draws a space-group symbol one way. One parser splits
  it into italic letters, barred rotoinversions and subscripted screw axes, and one component
  under one stylesheet draws it at every place. The maintainer's two open questions of
  2026-12-03 were ruled that day ("fine"): one italic run everywhere, and the Parameters
  header's bar and letter spacing at every place. Nothing in this WP waits on anyone.
  - *Done*: checked that every task is ticked, that the third session's entry records both
    rulings, and that PR #1971 merged (`gh pr view`; squash-merged as `c3a95a054`). Status set
    to ✅; the Priority line deleted; the narrative moved to the v1.14 record. No
    `### Inherited` section to empty. The milestone's owed item was closed in PR #1971.
  - *Measured*: nothing; the close changes docs only.

  Next: none in this WP.

- **2026-12-03 (third session)** — the maintainer's rulings are built: one component draws a
  symbol at every place, under one stylesheet. The review page shows each place before and after.
  - *Ruled by the maintainer, 2026-12-03*, relayed by the shift lead: "fine", to the review
    page's two open leans. Read as: question 1 is A, one italic run everywhere; and every place
    takes today's Parameters header's overline bar and 0.015 em letter spacing.
  - *Done.* `SpaceGroup.svelte` draws the start screens, the New project dialog, both
    Parameters headers and the Judge step (the Judge step's `sg` snippet and the headers'
    inline loops are gone). app.css's `.sg` is the one sheet; the three component sheets are
    deleted. `typesetSpaceGroup` always merges italics, draws an extinction symbol's lone `-` as a
    `dash` token, and trims the setting; `mergeItalics`, `test-SpaceGroupOld.svelte` and the
    frozen copies in both vitests are deleted. The vitests now check the corpus for lost
    characters, split italic runs and spaces, and pin the markup. The milestone's owed item is
    closed. Merged `origin/main`: the `/next` header's `.bt .sg` and `.bt .muted` take main's
    WP-2246 values (`var(--text)`, `--s3`), since that WP's ruling put the header's sizes on
    the scale; the dist is main's side, rebuilt.
  - *Settled by Claude, each under the ruling it applies.* (1) The one sheet is today's
    header's whole sheet, so it also carries the header's 0.08 em room after an italic and its
    `--text-xs` subscript; the ruling named the header as the look. (2) The headers lose the
    start screen's drawn bar and its 0.04 em side margins, which reached them from the global
    sheet under their own overline: a barred symbol is 1 px narrower in each header. Keeping
    both bars was the other option. (3) The `/next` header keeps main's `--s3` gaps rather than
    the previous round's 9 px and 7 px margins. Measured on the drawn letters it stands at 8 px
    and 10 px on LaB₆, the same as today's header, which the maintainer named the best spaced.
  - *Measured*, scale-1 element shots, old build against new (`after/` against `before/` in the
    runner's scratch): start screens and New project 1 to 2 px wider per symbol; headers 1 px
    narrower on a barred symbol and unchanged without one; Judge step 1 to 2 px narrower where
    letters merged, and the screw subscripts redrawn smaller. A missing bar in one element crop
    of the `/next` start screen was the crop: the overline sits on the element box's top edge,
    and a probe of the whole row at device scale 1 and 4 draws it, clipped or not.
  - *Gates* (`[dev]` venv plus playwright 1.65.3, darwin/arm64, node v24.22.1): vitest 1141
    passed in 75 files; svelte-check 515 files, 0 errors; `tests/test_gui_*.py` with
    `test_vale`, `test_help`, `test_docs_consistency` and `test_manual_api`, 633 passed and
    1 skipped; every `tests/*_browser.py` at `-n 4`, 210 passed; ruff, `rulebook_limits`, the
    WP index and CI's Vale steps clean (0 errors).

- **2026-12-03 (second session)** — the maintainer's rulings on questions 2 and 3 are drawn, and
  question 1 is rewritten in plain words with a picture of each option.
  - *Ruled by the maintainer, 2026-12-03.* Q1: "I don't know what 'one italic run' means", so it
    is open, rewritten on the review page. Q2: "A", so the setting is small in the serif face
    everywhere. Q3: "'Parameters header, today' looks best to me in terms of proper spacing
    between the three words. I do realise I also just ruled that a larger title is good though.
    the distance between the three should be roughly equal though, or the symbol should be
    closer to cubic than the name."
  - *Done.* `SpaceGroup.svelte` sets the setting as `<small>` inside the `.sg` span, so the
    start screen and the New project dialog draw it as the headers do. `SpaceGroup.test.ts`
    moves the frozen copy's muted setting to that place before comparing, and pins the new
    markup. `next/Params.svelte`'s header keeps its larger name. Its symbol's margin went from
    8 px to 9 px and the system word's from 12 px to 7 px. Measured on the drawn letters
    (device scale 2, scratch probe), the gaps name to symbol and symbol to system word went from
    8 and 14 px to 9 and 9 px on LaB₆. Over the five test phases they are 9 to 10 px and 7.5 to
    9.5 px, the smallest beside corundum's `:H`. Today's header measures 8 and 10 px. The review
    page shows each ruling before and after. Merged `origin/main` and rebuilt the dist.
  - *Read into a ruling, so sent back.* The maintainer named today's header as the best looking
    for word spacing. Question 3 also asked for the bar and the letter spacing of one `.sg`
    look. Whether his answer picks today's header's overline and 0.015 em spacing is on the
    review page as a follow-up question, not applied.
  - *Q1 in plain words.* A symbol's neighbouring letters (P and m in Pm3̄m) can be drawn as one
    piece of italic text or as one piece per stored part. The font spaces letters inside one
    piece as print does. Between pieces it cannot, and the Judge step's stylesheet adds 0.08 em
    after each piece, so P and m stand about 1 px further apart there.
  - *Measured* (`[dev]` venv plus playwright, macOS arm64, Python 3.12), on the merged tree:
    vitest 1138 passed in 74 files; svelte-check 0 errors in 516 files; `test_vale`,
    `test_help`, `test_gui_help`, `test_gui_dist`, `test_docs_consistency`, `test_manual_api`
    and `test_gui_manual` 169 passed and 1 skipped; `test_gui_space_groups` 2 passed; every
    `tests/*_browser.py` file 208 passed and 1 failed under `-n 4`, the failure
    `test_structure3d_browser`'s drawing check, which passed alone (8 of 8) as in the first
    session; ruff, `rulebook_limits` and CI's Vale steps clean (0 errors).

  Next: the maintainer's answers to question 1 and to the bar and spacing; then one `.sg`
  component and stylesheet for every place, and `mergeItalics` and the frozen test copies
  deleted.

- **2026-12-03** — The GUI now has one space-group typesetter, `typesetSpaceGroup`, and the
  second parser is gone. Every place that draws a typeset symbol draws the same pixels as
  before: 37 symbol boxes at six places, screenshotted on the old and the new build, differ by
  0 px. The places still draw a symbol three different ways, which this WP measured and kept.
  Those three questions (§ Questions for the maintainer) are now his, with pictures, on the
  review page `docs/wp/2250-screenshots/README.md` (rows at device scale 2). Next: his
  answers; then one `.sg` component and stylesheet for every place, and `mergeItalics` and the
  frozen test copies deleted.
  - *Done*: corpus `tests/data/gui/space_group_symbols.json` from `tests/test_gui_space_groups.py`
    (1135 table spellings, 272 extinction symbols); `typesetSpaceGroup(symbol, {mergeItalics})`;
    `SpaceGroup.svelte` through it; `symbolTokens` and `SymbolToken` removed; two vitests
    (`lib/spacegroup.test.ts`, `SpaceGroup.test.ts` with `test-SpaceGroupOld.svelte`); dist
    rebuilt (digest `fc810c4336b3`); the milestone's owed item rewritten to the questions. The
    three Parameters and Judge call sites are untouched, so no parallel WP's file is edited.
  - *Measured* (`[dev]` + playwright venv, cpython 3.12 arm64, macOS): vitest 74 files, 1107
    passed; svelte-check 514 files, 0 errors; `tests/test_gui_space_groups.py` 2 passed;
    `tests/test_gui_dist.py` 16 passed; fast selection on cb6718910 16782 passed, 468 skipped, 31 xfailed (the two added tests 0.23 s); after merging `main`, vitest 74 files 1110 passed, svelte-check 514 files 0 errors, and every `tests/*_browser.py` file 203 passed, two files per command (`test_structure3d_browser`'s drawing check failed once beside `test_watch_browser` and passed alone, 8 of 8). Pixel
    comparison (scratch probe, real chromium, 1300 px wide, light theme): every `.sg` element
    0 px different, old dist against new. Two whole windows and four rows also differed, and
    the same files differ between two runs of the unchanged old dist (the Parameters window at
    `/next` by 1369 px in its pattern graph, the Judge window by 5401 px), so they are run-to-run
    noise and not this change.
  - */code-review high --fix*: three nits. Fixed: the corpus's docstring named one consumer of
    two; its coverage test read a fixture another worker may be rewriting (now reads live).
    Declined: the component reads the setting back off the token's text, which
    `SpaceGroup.test.ts` would catch and question 2's ruling removes. The same fixture race in
    `tests/test_gui_fnmatch.py` and `tests/test_gui_help.py` is left as it is.
  - *Gotcha*: Svelte drops the leading space of `<span class="muted"> :H</span>`, so the start
    screen draws `:H` with no space. A hand-written oracle of the old markup got this wrong,
    which is why `SpaceGroup.test.ts` mounts a frozen copy of the old component instead.
- **2026-12-02** — filed by a ghostshift runner on `c7fc24447`, from the milestone record's owed
  list. No open WP owns the duplicate. The token comparison above ran on a scratch probe; the
  committed corpus and vitest are task 2.
