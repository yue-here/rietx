# WP-2253 — the last four panes at one type size, and the Console's calls in every code colour

Milestone: gui-overhaul · Status: 🔄 2026-12-09 — claimed by @yue-here (ghostshift runner)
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
- [ ] The review page, `2253-screenshots/README.md`, for the maintainer's look.
- [x] The committed dist rebuilt.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py
```

## References

- WP-2252's handover log and `2252-screenshots/README.md`.
- `gui/STYLE.md` § Type, § Colour and § Checks.

## Handover log

- **2026-12-05** — filed (a ghostshift close-only runner, PR #2039), from WP-2252's close.
  WP-2252 left two items that asked for work: its four held-out panes, and the Console's
  calls coloured by kind, which it recorded as not built. A closed WP is not read again, and
  no open WP owns either: WP-2249 edits `Candidates.svelte` for the Judge step's words, not
  its type, and WP-2243 owns the series workflow. Both items apply WP-2252's rulings, so they
  are one WP. Facts above checked on `37a18241c`.

  *Next:* the four panes first, since the guard measures them; then the Console.
