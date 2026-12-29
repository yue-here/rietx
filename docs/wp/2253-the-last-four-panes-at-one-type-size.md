# WP-2253 — the last four panes at one type size, and the Console's calls in every code colour

Milestone: gui-overhaul · Status: ✅ 2026-12-17 — every pane at one type size and the Console coloured by kind (PR #2151); every canvas draws again once a web font arrives, and an error note says Error (PR #2308)
Depends on: —

## Goal

The Pattern, Parameters, Index-and-Judge and space-group panes at `/next` draw their words,
numbers, fields and controls at the words' size and weight, as every other finished pane does,
and each joins the guard's `ONE_SIZE` list. The Console colours a call's keywords, numbers and
names with the code tokens the Text tab already uses.

## Context

- **Where this comes from.** WP-2252 (closed 2026-12-05, PR #1977) set every pane no open PR
  edited at one type size and weight. It held four files out because open PRs edited them:
  `Pattern.svelte` (#1976), `Params.svelte` (#1974), `Candidates.svelte` (#1970, the Index and
  Judge steps) and `SpaceGroup.svelte` (#1971). All four PRs have merged since. No open WP owned
  the pass, so it is filed here rather than lost in a closed WP.
- **The rulings this applies.** The maintainer, 2026-12-02, on the History panes: "the mixture
  of fonts and emphasis in the details panel is chaotic and makes it hard to parse". On
  2026-12-03: "We should strive for consistency on font sizes." WP-2211 § Rulings and WP-2252
  § Rulings record both, with the four review-page rulings of 2026-12-03. Ruling 1 keeps a
  number in a ring at 10.5 px (`--text-xs`).
- **The rules.** All text is 14 px (`var(--text)`). Names and ids are words in the text face.
  Mono is kept for numbers, dot-paths and calls. A heading takes `h3`'s weight, and column heads
  keep the muted ink at the words' weight. Fields and secondary words take the page's inks,
  never the browser's black. `gui/STYLE.md` § Type and § Checks state them.
- **The guard.** `gui/src/next/style.test.ts` holds a file named in `ONE_SIZE` to sizes of
  `var(--text)`, `var(--text-xs)` or `inherit`, and a file joins the list when its pane is done.
  `ROLE_DECLARATIONS` counts each file's own family, italic and weight declarations; a count may
  only fall, so a file this WP clears lowers its line.
- **What the four files declare today** (read on `origin/main` at `37a18241c`, 2026-12-05).
  `Params.svelte`: 14 sizes (9 `--text-sm`, 3 `--text`, one `--text-band`, one `--text-xs`)
  and 8 weights (3 × 400, 3 × 500, 2 × 600). `Pattern.svelte`: 6 × `--text-sm`.
  `Candidates.svelte`: 2 × `--text-sm`, weights 400 once and 500 twice. `SpaceGroup.svelte`:
  one `--text-sm`. A `--text-xs` may stay where it sets a number in a ring.
- **The Console.** `next/console.ts`'s `pieces` colours a call's strings and comments only.
  The Text tab colours every kind of word through `viz/theme.py`'s nine `--code-*` tokens per
  theme, the maintainer's scheme B (WP-2252 § Rulings 2): the format's words orange, numbers
  blue, strings green, a parameter's state violet, names in the ink, comments and operators in
  the muted ink. VS Code colours Python's keywords, numbers and names too
  (`docs/practice.md` § How a code editor colours and sets code). The tokens exist, so this
  task adds a Python tokenizer's kinds to `pieces` and no new colour.
- **A visual question goes as a review page** (WP-2251): before and after pictures, light and
  dark, in a `2253-screenshots/README.md` pinned to a sha. WP-2252's page is the model.
- **The tier of each rule.** None reaches the package. The rules are the GUI's drawing.

## Non-goals

- A text-scaling setting. The Settings row in `docs/milestones/gui-overhaul.md` owns density,
  "with the first piece that draws what they change".
- Today's page at `/`.

## Tasks

- [x] `Pattern.svelte`, `Params.svelte`, `Candidates.svelte` and `SpaceGroup.svelte` follow
      the rules above; each joins `ONE_SIZE`, and `ROLE_DECLARATIONS` lowers what fell
      (Candidates 4 → 2, Parameters 7 → 3, SpaceGroup 1 → 0). The guard lets Parameters name
      `--text-band` too, for the band's 17 px name (WP-2246 § Rulings, the reversal).
- [x] The Console's `pieces` gives a call's keywords, numbers and names their `--code-*`
      tokens, with a vitest case per kind. Each piece is named for the Text tab's token and
      drawn through `app.css`'s `.tok-*` class, so the Console and the Text tab read one
      mapping; operators and commas take the muted ink, as the Text tab draws them, and brackets
      and dots stay plain (the review page asks about those).
- [x] The review page, `2253-screenshots/README.md`, for the maintainer's look.
- [x] The committed dist rebuilt.
- [x] The maintainer's answer to the review page's question 1: a Console call's brackets and
      dots plain (A, built) or muted like operators (B). Ruled 2026-12-12: A stays.
- [x] A note at level `error` says "Error." in the Pick peaks and Judge steps, from one
      word table both read, with a vitest case in each step that mounts an error.
- [x] Every canvas at `/next` that draws text redraws once a web font arrives, so the
      chart's axis numbers never stay in the fallback face, with a browser test that holds
      the font back and reads what was drawn after it came.

## Follow-ups

Found on this WP's pictures, outside its first scope, and since done here as the last two
tasks (2026-12-17): the chart's axis numbers in a fallback face until a redraw, and a note at
level `error` that said "Warning.".

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py tests/test_gui_fonts_browser.py
```

## References

- WP-2252's handover log and `2252-screenshots/README.md`.
- `gui/STYLE.md` § Type, § Colour and § Checks.

## Handover log

- **2026-12-29** — the nightly's red font test mended (a ghostshift runner; PR #2708, branch
  `font-canvas-test-c4aacd`). `test_the_background_canvas_draws_its_numbers_again_in_the_pages_face`
  failed in the nightly's Linux browser job on 12-29. The page is right and the test was too
  strict, so only the test changed.
  - *Cause.* Since WP-2431 (`b4e01e5116`, PR #2697) the Background graph asks for its curve and
    then for the curve with its band, and each answer draws the canvas. The test released the
    fonts after the first draw. In 3 traced runs of 4 the band's draw then landed
    about 3 ms later, and the fonts finished loading 25-30 ms after the release. The test
    refused any draw in the fallback after the release. The redraw at the load replaced that
    text every time. On `95ae774df`, the last green nightly, the graph sent one request and
    nothing drew in between (6 runs of 6).
  - *Done.* The test now judges what is left on the canvas. Clearing a whole canvas drops the
    text recorded on it, and all that stands after the load must be in the page's face. The
    pattern chart's test shares the check. The Background test also waits for the band before
    it releases the fonts. Without that wait, the band's draw can land after the load and stand
    in for a missing redraw.
  - *Measured* (`[dev]` venv plus playwright 1.66.1, win32, Python 3.12, chromium 1260). The
    file passes 30 runs of 30. With the page's `loadingdone` listeners renamed in the built
    `app.js` and `rxplot.js`, both tests fail 10 runs of 10. Without the wait for the band, the
    Background test passes 10 of 10 on the good page and misses the broken one 3 times in 10.
  - *Not generalised, on purpose.* No other browser file reads `loadingdone` or times a draw
    against a font load.

  *Next:* none.

- **2026-12-17** — the two follow-ups fixed, and the WP closed (a ghostshift runner; PR
  #2308, branch `wp2253-close-followups`). On a fresh load of `/next` the pattern's axis
  numbers drew in a narrower fallback monospace until something redrew the chart. The page's
  faces are web fonts, a face still loading draws in a fallback, and nothing repainted a canvas
  when the face arrived. Every canvas at `/next` that draws text now draws again after each
  finished font load, and a browser test holds the fonts back to prove it. A note at level
  `error` in the Pick peaks and Judge steps now says "Error." where it said "Warning.".
  - *Done.* `next/rxplot.mjs` (the `/next` copy) listens for `document.fonts`'
    `loadingdone` in `panes` and repaints every pane; `destroy` removes the listener.
    `next/fonts.ts` turns the same event into a reactive count through svelte's
    `createSubscriber`, and the draw effect of every hand-drawn canvas reads it: Background,
    Peaks (both effects), PeakFits, SeriesStrip, SeriesMap and SeriesTrends.
    `lib/report.ts:levelWord` gives a note's word from its level, beside `diagnosticTone`, and
    both steps read it.
  - *Not generalised, on purpose.* The shared `src/rietx/viz/static/rxplot.mjs` is untouched:
    today's page, `rietx watch` and `rietx compare` load no web font (no `@font-face` under
    their static trees), so their canvases draw in a system face that is always there. The 3D
    viewer's exported letters are drawn on a click, after the fonts have loaded.
  - *Settled.* "Error." for a note at level `error`: the diagnostic's own level name, which the
    Report tab already prints, and the word the error's ink already implies. No visual question
    arose: no colour, size or layout changed.
  - *Review.* `/code-review high --fix` found one miss: SeriesTrends' canvas, which the first
    search had not caught. Fixed in its own commit. A second pass found nothing.
  - *Measured* (`[dev]` venv plus playwright, darwin/arm64, node v24.22.1, load 10-40 from
    other runners). The two new vitest cases fail on the old wording and pass on the new. The
    two browser rows fail without the font fix ("drew nothing once its face arrived") and pass
    with it, four runs in a row. All 14 `tests/*_browser.py` files (CI runs none): the nine
    GUI files 97 passed, and the font file with the other five 127 passed. The fast selection
    on the merged tree with the browser files set apart: 18619 passed, 561 skipped, 31
    xfailed, 2 failed, 23 errors. The two failures are `test_gui_dist.py`'s freshness checks:
    with `GUI_DIST_PUBLISH` on, a branch leaves the dist to main's rebuild and CI skips them
    (`RIETX_STALE_DIST=skip`). The 23 errors are the manual build's 300 s ceiling on a loaded
    machine, and a rerun of the two files errored the same way beside other runners' suites. The manual itself builds: `sphinx -W -E` on this tree exits 0, in 473 s of wall clock for 90 s of CPU. This branch touches nothing under `docs/docs`. Vitest 1214 of 1217 in 79 files at load 30-40; the three failures were 5 s timeouts in `structure3d.test.ts` and `projectSwitch.test.ts`, and those two files pass alone, 52 of 52. svelte-check 527 files, 0 errors. Ruff,
    Vale (0 errors), `skill_caps`, `skill_surface`, `audit_delta`, `code_references --delta`,
    `rulebook_limits` and `reader_output --cap` all clean. The added python tests are all in
    the browser file, so the fast selection gains none.
    Main was merged in a second time before the PR went ready, bringing only rulebook, docs
    and test-file changes outside this diff (WP-2379, WP-2351, the analytics page); the docs
    consistency, style-guide and analytics tests passed on that tree, 66 passed, 1 skipped.
  - *Gotchas.* A held font delays the page's load event, so the browser test waits for
    `domcontentloaded`. `document.fonts.check` answered true for a held Instrument Sans, so
    the test times each draw against the `loadingdone` events instead.

  *Next:* none. The WP is closed once PR #2308 merges.

- **2026-12-12** — the maintainer's ruling recorded, and `main` merged in (a ghostshift
  runner; PR #2151). The maintainer (Yue), 2026-12-12, on question 1: "I cannot tell the
  difference between A and B". Option A, as built, stays: a Console call's brackets and dots
  stay in the ink. Nothing in the code changes. The visual question is closed, and the PR is
  ready to merge.

  *Next:* merge PR #2151. Then the WP closes.

- **2026-12-12** — main merged in and the review page refreshed (a ghostshift runner; PR
  #2151). The branch conflicted with `main` only in the committed dist, so CI could not run.
  The merge took `main`'s sources, and the dist was rebuilt with `npm run build`, never
  hand-merged. The Console pictures, A as built and B drawn by restyling the page in the
  browser, were re-shot on the merged build. The review page,
  `2253-screenshots/README.md`, now opens with "What to decide", and the panes' record
  follows it. **Question 1 still waits on the maintainer**: a Console call's brackets and
  dots plain (A, built) or muted (B).
  - *Measured* (`[dev]` venv plus playwright, darwin/arm64, node v24.22.1), on the merged
    tree: vitest 1189 of 1189 in 77 files; svelte-check 520 files, 0 errors; ruff and
    `ruff format --check` clean; Vale 0 errors; `skill_caps`, `skill_surface`,
    `audit_delta`, `code_references --delta`, `rulebook_limits` and `reader_output --cap`
    all exit 0. At bea78a724, the fast suite with the browser files set apart: 17798 passed, 524 skipped, 31 xfailed. All 13 `tests/*_browser.py` files (CI runs none): 213 passed.

  *Next:* the maintainer answers question 1 on the review page. Then the WP closes.

- **2026-12-09** — the four panes and the Console (PR #2151, branch
  `wp2253-the-last-four-panes-at-one-type-size`, by a ghostshift runner). Every pane at
  `/next` now draws its words, numbers, fields and controls at 14 px. The four panes open PRs
  held back from WP-2252 (Parameters, Pattern, the Index and Judge steps, the space-group
  dialog) are done and guarded like the rest. The Console colours a call's keywords, numbers,
  strings, names and operators with the Text tab's own code colours, through the same CSS
  classes, so the two cannot drift apart. One question waits on the maintainer: whether a
  call's brackets and dots stay in the ink or go muted. The review page is
  `2253-screenshots/README.md`.
  - *Done.* Pattern drops six 13 px sizes. Parameters drops nine, and its column heads,
    atom names and exponent lose their 500 weight. The band's name keeps 17 px under
    WP-2246's reversal, so the guard names `--text-band` as Parameters' one extra size.
    Candidates drops two sizes, its column heads go to 400, a note's level word takes its
    level's ink as in the Pick peaks step, and the Judge step's "#1" takes a heading's 600
    where the browser drew it at 700. SpaceGroup drops its size and a `.mono` rule the global
    one already sets. Each file joins `ONE_SIZE`. `ROLE_DECLARATIONS` falls: Candidates
    4 → 2, Parameters 7 → 3, SpaceGroup 1 → 0. `pieces` is a small Python tokenizer whose
    classes are the `.tok-*` names, and `Console.svelte` loses its own `.str` and `.cm`.
  - *Settled (blind-checked by a `decision-check` agent).* "#1" at 600, a heading's weight,
    as the series navigator's name (checker agreed). A note's level in its ink, as Indexing
    (agreed). Atom names and column heads at 400, by the WP's rules (agreed). The exponent:
    first kept at 10.5 px; the checker found that the 10.5 px ruling covers a number in a
    ring only, so it now takes the browser's superscript size, as Interactive does. A comma:
    first plain; the checker found the Text tab mutes it (`lib/rxt.ts` `OPERATORS`), so it is
    muted. Brackets and dots: the author leaned plain (VS Code), the checker leaned muted
    (Python's tokenizer, the survey behind scheme B); a difference of judgement, so it is the
    review page's question 1, with A built.
  - *Measured* (`[dev]` venv plus playwright, darwin/arm64, node v24.22.1, `fap` at
    1440 × 900). Type combinations per region, before → after: the phase band 18 → 14, the
    atom table 6 → 4, the graph 6 → 4, the space-group dialog 8 → 6, Index 10 → 9, Judge
    17 → 15. No page errors in any view. Gates: vitest 1186 of 1186 in 77 files;
    svelte-check 519 files, 0 errors; the GUI and docs pytest selection 140 passed, 1
    skipped; all 13 browser files 213 passed; ruff clean; `tests.reader_output` exit 0.
  - *Gotchas.* The probe applies an edit for the Console picture, so a later view in the
    same session sees 34 free parameters; run the Console view in its own process. The
    pattern's canvas numbers depend on whether the chart has redrawn (§ Follow-ups).

  *Next:* the maintainer answers question 1 on the review page. B is a change to the
  operator class in `next/console.ts` and one vitest line; A needs nothing. Then the WP
  closes.

- **2026-12-05** — filed (a ghostshift close-only runner, PR #2039), from WP-2252's close.
  WP-2252 left two items that asked for work: its four held-out panes, and the Console's
  calls coloured by kind, which it recorded as not built. A closed WP is not read again, and
  no open WP owns either: WP-2249 edits `Candidates.svelte` for the Judge step's words, not
  its type, and WP-2243 owns the series workflow. Both items apply WP-2252's rulings, so they
  are one WP. Facts above checked on `37a18241c`.

  *Next:* the four panes first, since the guard measures them; then the Console.
