# WP-2246 — the register guard reads the rebuilt page: `lib/style.test.ts` scans `gui/src/next/`

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: the guard reads `next/`, the band's sizes on the type scale bar its 17 px name, the symbol's gap one step (#1965, #1974)
Depends on: —

## Goal

The house-style guards in `gui/src/lib/style.test.ts` read the rebuilt GUI's components in
`gui/src/next/` as well as `App.svelte` and `panels/`. The milestone's acceptance row 3 ("a
choice never looks like an action", measured by `lib/style.test.ts`) is then measured on the
new page, which the milestone record says it must be for every rebuild piece.

## Context

- **What the guard does.** `styledFiles()` (`gui/src/lib/style.test.ts`) lists the files three
  assertions read: (1) no file gives a register (a control kind drawn once, in `app.css`: the
  `REGISTERS` table, `button`, `.chip`, `.pill`, `.segmented`, `.tab`, `.link`, `.file`) its
  own size, padding or radius; (2) every `font-size` names a type-scale step (`var(--text…)`);
  (3) one filled primary per view, counted per file against an `ALLOWED` table. Today
  `styledFiles()` returns `App.svelte` and `panels/*.svelte` only. The emoji and sentence-case
  checks already read `next/`.
- **Measured at `ce9f2de00`** with a python copy of the three assertions over the 24
  `next/*.svelte` files (script kept by the 2026-11-24 issue triage; re-measure, the counts
  grow with each piece):
  - (1) 4 geometry overrides under today's `REGISTERS`; 6 with `.ib` (icon button) and `.mbtn`
    (menu button) added. `next/Plan.svelte`: `.ib.words { padding; font-size }` and
    `button.op { padding; border-radius; font-size }`. `next/Params.svelte`:
    `.jump .link { padding: 2px 0 }`.
  - (2) 2 literal font sizes, both in `next/Params.svelte`: `calc(var(--text) * 1.06)` and
    `0.87em`.
  - (3) 69 buttons across 18 files that the test's rule counts as filled (a bare `<button>`
    without `ghost`, `tab`, `pick`, `link`, `help` or `ink` in its class). WP-2231's session
    measured 45 across 13 files at its handover and reported that the rebuild draws a bare
    button differently from `app.css`. `next/main.ts` loads `app.css` then `next.css`, and
    `next.css`'s `button:not(.pick, .tab, .link, .ib, .mbtn, .step)` rule sets only geometry,
    its comment saying the registers keep their meaning from `app.css`. So find out first
    which buttons `/next` actually draws filled, then restate the one-filled-primary check
    for the new page from that.
- **What `gui/STYLE.md` settles.** Its Components table lists the icon button as a kind, so
  `.ib` is a register under principle 3 ([Yue, WP-1201]) and joins `REGISTERS`. It has no
  menu-button row, so whether `.mbtn` is a register is open. STYLE.md also says "the drawings
  live in `gui/src/app.css`", while the rebuild draws `.ib` and `.mbtn` in `next/next.css`.
  Both are style-guide questions, and visual questions go to the maintainer: bring them with
  the overrides listed, never settle them here.
- **The fix's shape**, from the issue and WP-2231's measurement: extend `styledFiles()` to
  `next/*.svelte`; add `.ib` (and `.mbtn` once ruled) to `REGISTERS`; name `next.css` beside
  `app.css` as a place a register's geometry may be declared until the swap; move the six
  overrides there as named variants (moving a rule between stylesheets changes no pixel where
  specificity is kept; check with the piece screenshots); replace the two literal sizes with
  type-scale steps or bring them as a visual question; restate the filled-primary table for
  `/next`.
- Rulebook: `gui/CLAUDE.md` and `gui/STYLE.md`. Commands: `npm --prefix gui test && npm
  --prefix gui run check`, then rebuild the committed dist if any `.svelte` or `.css` moved.

### Measured (2026-11-25, at `0e79e455f`)

- (1) and (2) over the 26 `next/*.svelte` files reproduce the counts above: 4 geometry
  overrides, 6 with `.ib`, and the same 2 literal sizes. Adding `.mbtn` to `REGISTERS` adds
  none, since no piece sets a menu button's size, padding or radius.
- (3): a browser pass over `/next` (example `fap`, every Graphs, Model and bottom tab)
  read the computed background of 188 distinct buttons. Two drew the accent fill: the start
  screen's New project… and the action bar's Refine, both bare buttons. Every classed button
  it saw drew no fill: `.ib`, `.mbtn`, `.step` from `next.css`, and the pieces' own classes
  (`.pname`, `.axis`, `.gut`, `.x`, `.term`, `.entry`, `.facts`, `.reset`, `.num`), each
  with a background rule of its own. The test's old reading counted 69 of these as filled.
  Read the way the page draws them, 16 buttons in 10 files are filled. Each is a step's or
  a form's own primary, mostly in `{#if}` branches of each other (list in
  `lib/style.test.ts`'s `ALLOWED`).
- The old check skipped `class:on=…` but not the shorthand `class:on`, so Candidates'
  time-limit options, a segmented choice, counted as filled.

### Questions for the maintainer

1. **Is the menu button (`.mbtn`) a register?** `gui/STYLE.md` § Components has no row for
   it. It is a word and a chevron on the top bar (`next/Frame.svelte`, the workflow menu) and
   the Plan's name (`next/Plan.svelte`). Making it one adds a Components row and one line to
   `REGISTERS`, and today fails nothing.
2. **Where do the rebuild's drawings live?** STYLE.md says "The drawings live in
   `gui/src/app.css`". The rebuild draws `.ib`, `.mbtn` and `.step` in `next/next.css`, and
   this WP moved three variants there: `.ib.words` (the Plan's "+ Stage", from
   `next/Plan.svelte`), `button.op` (the Plan add dialog's option rows, from
   `next/Plan.svelte`) and `.jump .link` (Parameters' links row, from `next/Params.svelte`).
   Either the sentence names `next.css` until the swap, or these drawings move into `app.css`
   now. Neither changes a pixel.
3. **Two type sizes are off the scale**, both in `next/Params.svelte`. The space group after
   a phase's name (`.bt .sg`, line 1583) is `calc(var(--text) * 1.06)`, 14.8 px beside 14 px
   words. A unit beside its number (`.unit`, line 1712) is `0.87em`, about 12.2 px beside a
   14 px number. Moving them to `--text` (14 px) and `--text-sm` (13 px) changes what is
   drawn, so they wait on `OFF_SCALE` in `lib/style.test.ts`.

### Rulings

- **Question 1, 2026-12-01, the maintainer: yes, the menu button is a register** (ruled by Yue
  on the 2026-12-01 questions page). `gui/STYLE.md` § Components gains a row for it, and
  `REGISTERS` in `lib/style.test.ts` gains `.mbtn`. Nothing fails today, since no piece sets a
  menu button's size, padding or radius. The other option left `.mbtn` a style of its own,
  unguarded. No note.
- **Questions 2 and 3, 2026-12-01: first answered with requests for practice.** Yue asked
  "what's the best practice?" on question 2 and "best practice?" on question 3. The briefs
  below answer them. The rows and sources are in `docs/practice.md` § Where a design system's
  control styles live during a rebuild, and § Font sizes off a type scale.
- **Question 3, 2026-12-01, the maintainer: go, move both sizes to the scale** (ruled by Yue
  2026-12-01 (chat), after the practice brief below), pending his look at an example he asked
  for. The space group (`.bt .sg`) goes from 14.8 px to `--text` (14 px), and the unit (`.unit`)
  from about 12.2 px to `--text-sm` (13 px). Keeping both as drawn was the other option.
  Grounds: practice takes every font size from the type scale. The example is a pair of
  screenshots of the Parameters panel, now and with the two sizes moved
  (`~/.cache/ghostshift/rietx/gui-rulings-b/sg-now.png` and `sg-on-scale.png`).
- **Question 2, 2026-12-01: name `next.css` in `gui/STYLE.md` until the swap, settled by Claude
  under the cheapest route once the old page's cost was ruled irrelevant.** Yue's words in
  chat: "I don't care, the old one gui is not important and not widely used". Moving the
  drawings into `app.css` now was the other option, and it would first rename the old page's
  `.step` buttons. Naming `next.css` costs one sentence, made in PR #1945.
- **Question 3, 2026-12-02, the maintainer, on the example** (relayed by the shift lead): "I
  can't really tell the difference between the two font sizes, but the space between the
  space group symbol and hexagonal is too long. We should strive for consistency on font
  sizes." Both sizes move to the scale as ruled on 2026-12-01, and the gap between the symbol
  and the crystal system shortens. The gap is settled by Claude at `--s3` (8 px), the spacing
  step `gui/STYLE.md` § Spacing and density names and the one the name-to-symbol gap already
  takes. Today's page draws the same pair 8 px apart, so it needs no change. The other
  candidate was `--s2` (4 px), which would set the system closer to the symbol than the
  symbol sits to the name.
- **The band's name, 2026-12-03, the maintainer: the same size as its neighbours** (relayed by
  the shift lead, on the review page): "The sizing is probably okay if everything's the same
  size. Why is [the phase name, e.g. Fluorapatite] larger? I think we should have that the
  same size as well." His reasons: "it's already bold, so it's highlighted", and "there's also
  the darker colored background". `gui/STYLE.md` § Type already sets headings apart by
  weight. So the band's name drops from 17 px to `--text` (14 px) and keeps its bold, its rule
  and its ground. `--text-band` leaves `next.css`, and the size test accepts three steps.
  Keeping 17 px was the other option.
- **The band's name, 2026-12-03 later, the maintainer: back to 17 px** (relayed by the shift
  lead, after the review page at `8e5de6500`): "I take it back, the smaller name looks bad."
  This reverses the ruling above. The name returns to `--text-band` (17 px) in `next.css`,
  with the space group and the crystal system after it at `--text`, as before `85b3136ad`.
  The size test accepts the four steps it did then. The rest of PR #1974 stands.

### Question 2's practice brief (settled 2026-12-01; practice survey 2026-12-01)

*What practice does.* A design system draws each component once and names where. GitHub's
Primer and IBM's Carbon each ship one package of component styles, and each lints application
code against it (`@primer/stylelint-config`, `stylelint-plugin-carbon-tokens`). A rebuild that
runs beside the old interface follows the strangler fig pattern (Fowler): the new part is
built on top of the old code base but kept apart from it, and the old part is retired piece by
piece. Svelte keeps a component's own styles in the component and shared ones in a global
sheet, which is what `app.css` and `next.css` both are.

*What the tree shows.* The old page `/` loads `app.css` alone. The rebuilt page `/next` loads
`app.css`, then `next.css`. The old Plan and Peak windows panels already use a class named
`.step` for buttons of their own (`panels/Plan.svelte`, `panels/PeakWindows.svelte`). Moving
`next.css`'s `.step`, `.ib` and `.mbtn` drawings into `app.css` now would send them to the old
page too, where `.step` would reach those buttons unless it is renamed first.

*How settled.* Settled on one home for each drawing once a migration ends. During one, two
homes are the pattern, provided the guide says which is which.

*Which option it supports.* Naming `next.css` beside `app.css` until the swap.

*Recommendation: name `next.css` in STYLE.md until the swap. A lean.* The crux is whether the
move can be made without touching the old page. It cannot without a rename, and the swap (WP-2214)
retires the old page and merges the two sheets anyway. The sentence then names one file again.
What would flip it: a swap far enough off that two homes would confuse the people working on
the GUI in the meantime.

### Question 3's practice brief (ruled 2026-12-01; practice survey 2026-12-01)

*What practice does.* Design systems take every font size from their type scale and lint for
it. Primer's `primer/typography` rule enforces typography variables for font sizes. Carbon's
`carbon/type-use` rule does the same for `font-size`, `font-family`, `font-weight` and
`line-height`, and accepts a token or `type-scale(n)` in place of a literal. Primer's rule
names the nearest variable in its message. Neither offers a list of allowed literals.
Where a size is wanted that the scale lacks, the practice is to add a step to the scale.

*How settled.* Settled. Both lints ship as defaults of their design systems.

*Which option it supports.* Moving both to the scale. Keeping both as drawn departs from it.

*Recommendation: move both to the scale. A clear call on practice.* The crux is whether an
off-scale size is a value or an exception. Practice treats it as an exception to remove. The
change is under a pixel each way: the space group goes from 14.8 to 14 px, the size of the
words beside it, and the unit from about 12.2 to 13 px, still a pixel under its number. The
pixels are the maintainer's call. If the space group should stand out from the words, or the
unit should stay smaller, the practice route is a new step in the type scale (`next/next.css`
sets `/next`'s `--text` steps), never a literal in the panel.

## Non-goals

- The swap of `/next` into `/` (WP-2214 § The swap), which retires `panels/` and may merge the
  two stylesheets. This WP measures the page as it stands.
- Redrawing any control. Where an override is a deliberate new look, it becomes a named
  variant or a question, never a change of pixels.

## Tasks

- [x] `styledFiles()` reads `next/*.svelte`; the parse-coverage assertion counts them.
- [x] `.ib` joins `REGISTERS`; `.mbtn` and the `app.css`-only sentence of STYLE.md go to the
      maintainer as questions, with the overrides listed.
- [x] The geometry overrides and literal font sizes found are moved or ruled, so (1) and (2)
      pass over `next/`. The six geometry overrides moved to `next.css`; the two font sizes
      sit on the test's `OFF_SCALE` list until the maintainer rules (§ Questions 3).
- [x] The one-filled-primary check restated for `/next` from what the page draws, with its
      `ALLOWED` table.
- [x] Tests: the vitest suite and svelte-check green; a deliberately added override in a
      `next/` file fails the guard (run red once).
- [x] Skill: none. The guard is a test over the GUI's source and changes nothing an agent
      driving rietx reads.
- [x] Apply question 1's ruling of 2026-12-01: `.mbtn` joins `REGISTERS`, and STYLE.md
      § Components gains a menu-button row.
- [x] Apply question 2 as settled on 2026-12-01: STYLE.md's "drawings live in `app.css`"
      sentence names `next/next.css` too, until the swap (PR #1945).
- [x] Apply question 3 as ruled on 2026-12-01: in `next/Params.svelte`, `.bt .sg` takes
      `var(--text)` and `.unit` takes `var(--text-sm)`; both leave `OFF_SCALE` in
      `lib/style.test.ts`; the dist is rebuilt. Build it after Yue's look at the example,
      unless he changes the sizes. Built after his look of 2026-12-02, with the symbol's gap
      to the crystal system shortened to `--s3` (§ Rulings); before and after in
      `2246-screenshots/README.md`.
- [x] Apply the ruling of 2026-12-03: the band's name at `--text`, bold and on its ground;
      `--text-band` removed; the same heading pattern checked across the band's siblings.
- [x] Apply its reversal of the same day: the band's name back at `--text-band` (17 px).

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
```

`lib/style.test.ts` reads every `next/*.svelte` file and passes. The milestone record's
acceptance row 3 names this WP.

## References

- Issue #1656 item 2 (WP-2215's review, 2026-11-11), and the maintainer-side triage comment
  of 2026-11-22 on it.
- WP-2231 § Inherited (the 2026-11-21 fold) and its handover's *Not done* bullet.
- `gui/STYLE.md` § Components; WP-1201 (the guard's origin).

## Handover log

- **2026-12-03, reversal** (PR #1974, branch `wp2246-q3-sizes`, by a ghostshift runner) — The
  name in each Parameters band is 17 px again, as before the follow-up below. Yue saw the 14 px
  name on the review page and took that ruling back: "I take it back, the smaller name looks
  bad." The rest of the PR stands: the space group and the crystal system at 14 px, a unit at
  13 px, the symbol's 8 px gap, and the guard reading `next/`.
  - *Done*: § Rulings records the reversal and a task line ticks it. `85b3136ad`'s change to
    `gui/src` is reversed whole: `--text-band` (17 px) is back in `next/next.css`, `.bt` takes
    it, `.bt .sg` and `.bt .muted` take `var(--text)` again, and `lib/style.test.ts` accepts
    four steps. The milestone record says the name keeps 17 px. Merged `origin/main` at
    `607676ecb` (the dist taken from main and rebuilt; `v1.14.md` kept both new sections).
    The review page now shows 14 px before and 17 px after, on `fap` and `nac`, both themes.
  - *Measured* (`[dev]` venv plus playwright, darwin/arm64, node v24.22.1, the band probe on
    `fap` and `nac` at 1440 × 900): band names 14 px before and 17 px after, no page errors.
    vitest 1132 passed in 74 files; svelte-check 514 files, 0 errors. `test_gui_dist.py`,
    `test_gui_style_guide.py`, `test_docs_consistency.py`, `test_gui_manual.py` and
    `test_vale.py`: 111 passed, 1 skipped. Every `tests/*_browser.py` at `-n 4`: 209 passed.
    Ruff, rulebook limits, audit delta and code references clean; Vale 0 errors (295
    warnings, none on a file this branch touches).
  - *Next*: Yue's look at the review page, then the merge.

- **2026-12-03, follow-up** (PR #1974, branch `wp2246-q3-sizes`, by a ghostshift runner) — The
  name in each Parameters band is now 14 px, the size of the space group, the crystal system
  and the rows under it. It stays bold, under its 2 px rule, on the darker ground, as Yue
  ruled the same day. The band keeps its 44 px height, so nothing below it moves. On the
  two-phase `nac` example, two shut phase bands still sit 14 px apart, each with its own rule
  and ground. The review page shows both, before and after.
  - *Done*: § Rulings quotes the maintainer. `.bt` in `next/Params.svelte` takes
    `var(--text)`; the `.bt .sg` and `.bt .muted` sizes, now inherited, are gone.
    `--text-band` leaves `next/next.css`, and `lib/style.test.ts` accepts three steps, so a
    heading set larger than its words fails the guard. Dist rebuilt.
  - *Siblings in `Params.svelte`*: the phase and Instrument bands share `.bt`, so both moved.
    A group's name (`.ht`: Cell, Size and strain) was already 14 px bold. The atom table's
    column heads are 13 px, the size of the numbers in its cells. Nothing else changed.
  - *Siblings outside the file, listed, not changed*: (1) `next/Start.svelte`'s `h2`
    (Recent, Examples) is 13 px, weight 500, muted, over 14 px rows, so it sits apart by size
    and colour rather than weight. (2) Today's page sets every `h2, h3` uppercase at
    `--text-xs` (10.5 px) in `app.css`; `gui/STYLE.md` § Type already names it for the
    sentence-case piece. Every other `/next` heading takes `next.css`'s 14 px bold `h2, h3`
    rule, and `next/Interactive.svelte`'s tinted `.grp` band is already 14 px bold.
  - *Measured* (`[dev]` venv plus playwright 1.65.3, darwin/arm64, node v24.22.1, a browser
    probe on `fap` and `nac` at 1440 × 900, both themes): band names 17 px before, 14 px after,
    weight 600, band height 44 px both; no page errors. vitest 1105 passed in 73 files;
    svelte-check 512 files, 0 errors. `test_gui_dist.py`, `test_gui_style_guide.py`,
    `test_docs_consistency.py`, `test_gui_manual.py` and `test_vale.py`: 107 passed, 1
    skipped. Every `tests/*_browser.py` at `-n 4`: 201 passed, 2 failed. The two were the 3D
    viewer's blank canvas and a series run's timing, neither on this panel. Rerun alone, both
    files gave 13 passed. Ruff, rulebook limits, audit delta and code references clean; Vale
    0 errors (295 warnings, none on a file this branch touches).
  - *Next*: Yue's look at the review page.

- **2026-12-03** (PR #1974, branch `wp2246-q3-sizes`, by a ghostshift runner) — Every font size
  on the rebuilt page now names a step of the type scale, so the style test's list of
  exceptions is empty. The space group in a phase's band is drawn at 14 px, the size of the
  words beside it, and a unit at 13 px, the size of its number. The symbol now sits 8 px from
  its crystal system, where it sat 12 px, the same step as between the name and the symbol.
  The maintainer had said he could not tell the two sizes apart and that the gap was too long.
  The review page `2246-screenshots/README.md` shows each change before and after. The WP
  closes with every task ticked.
  - *Done*: § Rulings records the maintainer's words of 2026-12-02 and the gap's step
    (`--s3`, settled by Claude under `gui/STYLE.md` § Spacing and density). In
    `next/Params.svelte`, `.bt .sg` takes `var(--text)` and `--s3`, `.bt .muted` `--s3`, and
    `.unit` `var(--text-sm)`. `OFF_SCALE` in `lib/style.test.ts` is gone; the test asserts
    no off-scale size. Dist rebuilt. Today's page draws the same pair 8 px apart and needs
    nothing; no other place draws a symbol beside its crystal system. Narrative moved to the
    v1.14 record; the empty § Inherited and the Priority line deleted.
  - *Measured* (`[dev]` venv plus playwright 1.65.3, darwin/arm64, node v24.22.1, a browser
    probe on `fap` at 1440 × 900): before, the symbol 14.84 px, the unit 12.18 px, the
    symbol-to-system ink gap 13.2 px (12 px margin) and the name-to-symbol gap 8.0 px. After,
    14 px, 13 px and 9.1 px (8 px margin); today's page 9.0 px. vitest 1104 passed in 73
    files (no new case: the size test now asserts an empty list); svelte-check 0 errors.
    Every GUI browser file with the GUI python files and `test_docs_consistency.py` (`-n 4`
    beside other runners' suites): 413 passed, 1 skipped, 1 failed. The failure was today's
    page's Refine button not drawn within 30 s, in a test this branch does not reach; it
    passed alone, with the baseline test (3 passed). `test_gui_dist.py` and
    `test_docs_consistency.py` on the final tree: 72 passed, 1 skipped. Ruff clean; Vale 0
    errors (295 warnings, none on a file this branch touches); rulebook limits and skill caps
    clean; `tests.reader_output` exit 0, unchanged. The fast selection did not run: other
    runners held the machine's suite lock, so CI's matrix is its count.
  - *Review*: `/code-review high --fix` found three. Fixed: the review page had said the unit
    sits a pixel under its number, but the value box draws its digits at `--text-sm` too, so
    the unit now matches the number; the same rule reaches the value popover's limits row
    (11.3 px to 13 px), which the page now names. The `.unit` comment says so. Fixed too: the
    size test accepted any `var(--text…)`, so a new step declared anywhere passed. It now
    names the four it accepts: `app.css`'s three and `next.css`'s `--text-band`, the
    prototype's 17 px band name. A planted `var(--text-huge)` fails it (run red once). No heuristic, audit-table row or CLAUDE.md
    line was added, so no generality review.
  - *Next*: none in this WP. If the maintainer, on the review page, wants the unit smaller
    than its number or another gap, practice adds a type-scale step, and a new WP carries it.

- **2026-12-02** (PR #1965) — The menu button is now a register the style test guards, as Yue
  ruled on 2026-12-01. A piece of the rebuilt page that gives the workflow menu or a plan's
  name its own size, padding or radius now fails the test, and `gui/STYLE.md` has a
  menu-button row. Nothing on screen moved. One task is left, question 3's two type sizes. It
  still waits on Yue's look, and the light and dark screenshots for it are made.

  *Done.* `.mbtn` joins `REGISTERS` in `lib/style.test.ts`. `gui/STYLE.md` § Components gains
  a Menu button row; its drawing is described from the rebuild's `next.css` and marked
  inferred. The review added `.ib` and `.mbtn` to `gui/CLAUDE.md`'s register table ("eleven
  registers") and moved `next.css`'s menu-button comment onto its rule. Those rows took
  `gui/CLAUDE.md` 188 B over its byte budget (`tests/rulebook_limits.py`), so each row is one
  clause and the section's pointer to WP-2134 is gone. The dist is rebuilt, because the digest
  covers `.test.ts` and `.css` files; only `build-info.json` moved.

  *Measured.* Node v24.22.1 on macOS arm64. A planted `.mbtn.name { padding: 1px }` in
  `next/Plan.svelte` turned the guard red (1 of 10 tests), then was removed. Vitest 73 files,
  1102 tests passed; svelte-check 512 files, 0 errors, 0 warnings. Python, worktree `[dev]`
  venv plus `playwright`: `test_gui_dist.py`, `test_gui_style_guide.py` and
  `test_docs_consistency.py` gave 76 passed and 1 skipped (the 1.14.0 release-notes round
  trip, an empty notes file). No python changed, so the python suite did not run.

  *Question 3's screenshots, for Yue.* A real browser (chromium, example `fap` fitted through
  the server, 1440 × 900, a temp state dir) on the committed dist, with the two sizes moved by
  an injected stylesheet; no source was edited and the change is not applied. In
  `~/.cache/ghostshift/rietx/wp-2246/shots/` (a copy in
  `~/.cache/ghostshift/rietx/gui-rulings-b/wp2246-light-dark/`): `pair-light.png` and
  `pair-dark.png` put today on the left and the scale on the right at device scale 2;
  `window-{light,dark}-{now,on-scale}.png` show the whole window with the region boxed in red;
  `measures.json` holds the computed sizes. Both themes measure the same: the space group goes
  from 14.84 to 14 px under a 17 px phase name, and a unit from 12.18 to 13 px beside a 14 px
  value. No page errors.

  *Review.* `/code-review high --fix` made the two fixes above. Declined, each a visual
  question for Yue's screen review (milestone row 10) like the seven classes of the 2026-11-25
  entry: (a) the File menu's name button (`.fm-name`, `panels/FileMenu.svelte`) takes the menu
  button's drawing in `next.css` but is spelled `pick fm-name`, so the guard cannot see the
  radius and hover ground FileMenu sets. Read from the selectors, not in a browser, its hover
  shows a tinted ground where the workflow menu shows a border. (b) The chevron is drawn three
  ways: `.mbtn .chev` 12 px in ink (Frame), Plan's own `.caret` 10 px muted, and a `▾` glyph in
  the File menu. Also declined: `rules()` splits selectors on the commas inside `:not(…)`, so
  `.x:not(.mbtn) { padding }` would read as an override; it fails closed and no file hits it.

  *Settled by Claude.* The STYLE.md row's words ("Opens a menu"; a word and a chevron, no
  border at rest, a border on hover and while its menu is open) describe what `next.css`
  draws, under the ruling that it is a kind; the source tag says the drawing is inferred.

  *Generality.* Not dispatched: no `_audit.py` row and no package heuristic.

  Next: Yue looks at `pair-light.png` and `pair-dark.png` and says go, or names other sizes
  (practice's route for another size is a new type-scale step in `next/next.css`, never a
  literal). Then one short session does the last task: two lines in `next/Params.svelte`,
  `OFF_SCALE` emptied, the dist rebuilt, vitest and svelte-check, and the WP closes.

- **2026-12-01** (PR #1945, docs only) — Yue ruled question 3 in chat: both off-scale sizes
  move to the scale, pending his look at an example (two screenshots, § Rulings). On question 2 he
  said the old page does not matter, so Claude settled it: STYLE.md names `next.css` until the
  swap, edited in the same PR. One task is left, the two sizes.

- **2026-12-01** (PR #1939, docs only) — Yue answered question 1 on the 2026-12-01 questions page:
  the menu button is a register. Questions 2 and 3 came back as requests for best practice, and
  their briefs now wait on him. Two tasks apply the answers.

- **2026-11-25** — The house-style guard now reads the rebuilt page, so the milestone's
  acceptance row 3 is measured on `/next` as the record requires. A piece that gives a
  button, a chip or an icon button its own size, padding or radius now fails the test, and
  so does a type size off the scale or a new filled button. Nothing on screen moved: three
  overrides changed files, and a browser read the same computed styles before and after.
  Three style-guide calls are left for the maintainer (§ Questions), and two type sizes wait
  on an explicit list in the test until then. PR #1840.

  *Done.* `styledFiles()` reads `next/*.svelte` (26 files), and the parse check floors each
  directory. `.ib` joins `REGISTERS`; `.mbtn` stays out pending question 1. `.ib.words`,
  `button.op` (with its disabled and hover rules) and `.jump .link` moved unchanged from
  `next/Plan.svelte` and `next/Params.svelte` into a commented block at the end of
  `next/next.css`. The test's header names `next.css` beside `app.css` as exempt until the
  swap, which is question 2's provisional answer, not a ruling. The two off-scale sizes
  are `OFF_SCALE`, an exact list that fails both ways. The filled-primary check now reads a
  class as unfilled where its own rule (in the file, or in `next.css` for a `next/` file)
  sets a non-accent background or `all: unset`, through `groundedClasses()`, which has its
  own fixture test. The shorthand `class:on` now counts as a segmented option, like
  `class:on=…`. `ALLOWED` gains 16 buttons in 10 `next/` files; the six `panels/` rows are
  unchanged. Milestone row 3 names this WP.

  *Measured.* Browser pass (chromium 1255, example `fap`, 1600 × 1000): § Measured above.
  Computed padding, radius, font size and weight, height, width, colour, background, border,
  underline, opacity and line height of every `.jump .link`, `.ib.words` and `button.op`
  (59 rows, with hover and disabled states) were identical before and after the move. A
  planted `.chip.zz { padding; font-size: 11px }` and `.ib.zz { border-radius }` inside
  `@media` in `next/Plan.svelte` turned the geometry and size checks red (3 + 1 findings),
  then were removed. Gates, node v24.22.1 on macOS arm64: vitest 72 files, 1076 tests
  passed (one new); svelte-check 510 files, 0 errors, 0 warnings. No python changed, so the python
  suite did not run beyond `tests/test_gui_dist.py`, `tests/test_gui_style_guide.py` and
  `tests/test_docs_consistency.py`.

  *Review.* `/code-review high --fix` made one fix: the class match in the filled check is
  `(?<![\w-])class="`, so `data-class="…"` no longer reads as a class. It also led to one
  comment in `next.css` saying the moved rules now hold page-wide. Declined, each a
  deliberate limit: the moved overrides are moved rather than resolved (that is question 2);
  `groundedClasses()` grounds a class through a descendant selector anywhere on the page
  (tightening it would count `.steps .step`, `.chips .term` and `.pt .x` as filled, which
  the browser showed they are not); `class:on` outside a `.segmented` track would be
  skipped though filled (none exists); the guard checks no `height`/`width` (WP-1201's
  choice for every register); a quoted string inside `class="{…}"` is misread (none exists).

  *Not generalised.* The geometry check sees only a selector that names a register. A
  button drawn through its own class is invisible to it, and `/next` has seven such
  classes that set their own radius, in eight rules: `.pname` 6 px and `.num` 4 px (Interactive), `.axis`
  and `.gut` 4 px (Pattern, SeriesTrends), `.pt .x` 10 px (Plan), `.chips .term` 5 px
  (Background), `.entry` 3 px (Structure). Each is a deliberate look in a piece, so
  closing that class would be seven visual questions; it is left for the maintainer's
  screen review (row 10).

  *Generality.* Not dispatched: the branch touches no `_audit.py` row and adds no package
  heuristic; the guard is a test over GUI source.

  Next: the maintainer answers § Questions 1-3 (question 1 ruled 2026-12-01, § Rulings). Then one short session applies them: add
  `.mbtn` to `REGISTERS` (and STYLE.md's table) if it is a register; rewrite STYLE.md's
  "drawings live in `app.css`" sentence or move the `next.css` drawings, per question 2;
  replace the two `OFF_SCALE` sizes, rebuild the dist and empty the list. That closes the WP.

- **2026-11-24** — created, from the 2026-11-24 issue triage (issue #1656 item 2; PR #1827). Checked
  against the tree at `ce9f2de00`: `styledFiles()` still lists `App.svelte` and
  `panels/*.svelte` only, and the measurement above reproduces WP-2231's geometry and
  font-size counts exactly (6 and 2) while the filled-button count has grown from 45 to 69
  as R6 and R7 landed. No open WP owns it: WP-2231 (R4, 🔄) held it in § Inherited from
  2026-11-21, but its handover left it listed as "more than this PR's fix", every task is
  ticked, and its next step, the maintainer's look, closes it. No other open gui-overhaul WP
  (2211, 2227, 2243, 2245) touches the style guard. Milestone gui-overhaul, since its
  acceptance row 3 is measured by this guard. Next: the first task.
