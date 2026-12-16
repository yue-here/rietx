# WP-2253 — the last four panes at one type size, and the Console's calls in every code colour

Milestone: gui-overhaul · Status: 🔄 2026-12-16 — claimed by a ghostshift runner, for the two follow-ups #2151 left: the chart's fallback face on first draw, and an error note's level word
Depends on: —
Priority: P2 2026-12-05 — P3 by its row (a drawing inconsistency a reader works around), up a rung: it is the last rung of WP-2252's pass, whose rulings, tokens and guard are paid for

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

Found on this WP's pictures, outside its scope, recorded here since no open WP owns either.

- **The chart's axis numbers draw in a fallback face until the chart redraws.** On a fresh
  load of `/next`, the pattern's tick labels on the canvas (`rxplot.mjs`'s 11 px
  IBM Plex Mono) come out in a narrower fallback monospace. A resize redraws them in Plex
  Mono. The canvas does not wait for the web font, and nothing redraws when it arrives
  (`History.svelte` waits on `document.fonts.ready` for its own measure). Compare
  `2253-screenshots/pattern-after-light.png` (first draw) with `foot-after-light.png`
  (redrawn).
- **A note at level `error` says "Warning."** Both the Pick peaks step
  (`Indexing.svelte`) and the Judge step (`Candidates.svelte`) print "Warning." for a
  warning and an error alike, in the error's ink for an error, so the word and the colour
  disagree. Found by the blind check of 2026-12-09.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py
```

## References

- WP-2252's handover log and `2252-screenshots/README.md`.
- `gui/STYLE.md` § Type, § Colour and § Checks.

## Handover log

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
