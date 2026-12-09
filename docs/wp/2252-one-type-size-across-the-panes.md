# WP-2252 — one type size and weight across the panes

Milestone: gui-overhaul · Status: ✅ 2026-12-05 — closed: the panes at one type size and weight, code in the maintainer's scheme B (PR #1977, merged 2026-12-03); the four held-out panes went to WP-2253
Depends on: [2211](2211-the-history-table.md)

## Goal

Every pane at `/next` draws its words, numbers, fields and controls at the words' size and
weight, as the History tab does since WP-2211. A pane uses as few type styles as its roles
need, and a guard keeps each finished file there.

## Context

- **The rulings.** The maintainer looked at the History panes on 2026-12-02: "the mixture of
  fonts and emphasis in the details panel is chaotic and makes it hard to parse". The next day:
  "We should strive for consistency on font sizes." WP-2211 § Rulings records both.
- **The rules WP-2211 applied to History.** All text is 14 px. Names and ids are words in the
  text face. Mono is kept for numbers, dot-paths and calls. A heading takes `h3`'s weight, and
  column heads keep the muted ink at the words' weight. Fields and secondary words take the
  page's inks, never the browser's black.
- **The measurement.** WP-2211's handover measured twelve more panes on 2026-12-02, counting
  one combination per family, size, weight, style, ink and case. Its worst were Judge (29 at 5
  sizes), Parameters (23 at 6) and Candidates (18 at 3). Three causes were shared by every pane:
  form fields at 13 px in the browser's black, the step strip's names at medium weight, and the
  13 px bold `?`.
- **Which panes this WP owns.** Open PRs edit Pattern (#1976), Parameters (#1974), the Index and
  Judge steps in `Candidates.svelte` (#1970) and the space-group typesetter (#1971). Those files
  stay as they are here. The shared fixes still reach their panes.
- **The tier of each rule.** None reaches the package. The rules are the GUI's drawing.

## Rulings

The maintainer on the review page's four questions, 2026-12-03:

1. "A": a number in a ring stays 10.5 px.
2. "I think people will be most familiar with existing IDE color schemes and formatting, such
   as the defaults in VS Code. Try to stay consistent with this." Code in the Text tab and the
   Console takes the token colours of VS Code's Default Light Modern and Default Dark Modern,
   upright and at the normal weight. The survey is `docs/practice.md` § How a code editor
   colours and sets code, read in `microsoft/vscode` at `ea1c06254`.
   Narrowed the same day, after the VS Code colours were drawn: "the text as reviewed, it's
   much too difficult to distinguish the keywords and values. The VS Code default colors make
   it much easier to read, but they're extremely ugly. Can we build a more distinctive color
   scheme that's still consistent with our color scheme? I didn't ask for VS Code default
   colors. I just asked for colors best practice that allow us to distinguish the different
   types of words." Three schemes in rietx's hues were drawn for his pick. He chose the same
   day: "B". The format's words are orange (`--accent-ink`), numbers blue, strings green, and a
   parameter's state (`@`, `locked`, `held`, a peak's flags) violet, each from rietx's own
   palette, in light and dark (`viz/theme.py`'s `--code-*` tokens). Names stay in the ink, and
   comments and operators in the muted ink. The upright, normal-weight setting stands.
3. "Keep it at 14 pixels. Presumably we also have a scaling option like in common IDEs." The
   document stays at 14 px. The GUI has no scaling option (§ Follow-ups).
4. "Can't really tell the difference. Use your best judgment." Settled by Claude: A, the
   graphs' title line and the action bar at 14 px, under the ruling of the same week that the
   panes strive for one font size (WP-2211 § Rulings).

## Follow-ups

- **A text-scaling setting.** None exists. Settings offers the theme and About. The density
  choice is ruled (`gui/STYLE.md` § Spacing and density: three stops that move row height, bar
  heights and type size together) and waits in the gui-overhaul milestone's Settings row, "with
  the first piece that draws what they change". Until then the browser's page zoom (⌘+ and ⌘−)
  scales the whole page. VS Code offers both kinds: `editor.fontSize` for the editor and a
  window zoom (`docs/practice.md` § How a code editor colours and sets code). Not built here;
  the milestone's Settings row owns it.
- **The Console's calls in full colour.** The Console colours a call's strings and comments
  only (`next/console.ts` `pieces`). VS Code would also colour Python's keywords, numbers and
  names. Not built here; WP-2253 owns it since 2026-12-05.

## Non-goals

- `Pattern.svelte`, `Params.svelte`, `Candidates.svelte`, `SpaceGroup.svelte` and the space-group
  helpers. Each follows once its open PR merges; WP-2253 owns the pass since 2026-12-05.
- Today's page at `/`. `app.css` keeps its sizes, and `/next` overrides them in `next.css`.

## Tasks

- [x] The shared causes, in `next.css`: fields at the words' size and ink, with a muted
      placeholder; the icon button at the words' size; the step strip, segmented choices and
      the graphs' title line at the words' size and weight. The `?` loses its bold
      (`HelpBox.svelte`), and the action bar its smaller size (`ActionBar.svelte`).
- [x] Interactive, Plan, Text, Console, the Pick peaks and Fit peaks steps (`Indexing.svelte`)
      and Series follow History's rules.
- [x] The guard: `next/style.test.ts` lowers four files' counts, and holds every finished file at
      the words' size.
- [x] The review page, `2252-screenshots/README.md`.
- [x] The maintainer's look at the review page: four rulings on 2026-12-03 (§ Rulings).
- [x] The rulings applied: code in VS Code's default colours, upright and at the normal weight
      (`viz/theme.py`'s `--code-*` tokens, `app.css`, `Console.svelte`), and the document's
      lines 1.5 apart (`Text.svelte`). The survey went into `docs/practice.md`.
- [x] The maintainer's look at the drawn colours: VS Code's values rejected, a scheme in
      rietx's own hues asked for (§ Rulings 2).
- [x] Three schemes built from rietx's hues and drawn, each measured for contrast and
      separation (`2252-screenshots/README.md` § What to decide); one `--code-*` token per kind
      of word, so the pick is nine values per theme in `viz/theme.py`. The survey went into
      `docs/practice.md` § How a colour scheme keeps token kinds apart.
- [x] The maintainer's pick among A, B and C: B, applied in `viz/theme.py` (§ Rulings 2).
- [x] Skill: none. The change is the GUI's drawing, not a rule for an agent driving rietx.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py
```

## References

- WP-2211's handover of 2026-12-03, which holds the follow-up list and its measurement.
- `gui/STYLE.md` § Type and § Checks.

## Handover log

- **2026-12-05** — closed (a ghostshift close-only runner, PR #2039). PR #1977 merged on
  2026-12-03 at `c6560a076`, so every pane no other PR was editing now draws its text at one
  size and weight, and code in the Text tab and the Console takes the maintainer's scheme B.
  The status line had said the PR waited on its merge, which no longer held. Two items here
  still asked for work. The four held-out panes (Pattern, Parameters, Index and Judge, the
  space-group typesetter) have had their PRs merged since, and the Console's calls are
  coloured by strings and comments only. No open WP owned either, so both went to a new
  WP-2253, filed in the same PR. The text-scaling follow-up already has an owner in the
  milestone's Settings row. The narrative moved to the v1.14 record. No Inherited section or
  Priority line was left to delete. Next: none here; WP-2253 takes the rest.

- **2026-12-03** (PR #1977, branch `wp2252-pane-type`, by a ghostshift runner) — Every pane no
  open PR edits now draws its words, numbers, fields and controls at 14 px, and the step strip,
  segmented choices and column heads at the words' weight. Fields are in the text ink, where the
  light theme drew them in the browser's black. Four pictures wait on the maintainer's look in
  `2252-screenshots/README.md` § What to decide; none blocks the merge.
  *Done*: `next/next.css` holds the shared fixes (fields, placeholder, icon button, segmented
  choice, step strip, the graphs' title line, the Plan dialog's option rows, the Text tab's
  tokens by ink alone). `HelpBox.svelte` drops the `?`'s bold. `ActionBar.svelte`,
  `Interactive.svelte`, `Plan.svelte`, `Text.svelte`, `Console.svelte`, `Indexing.svelte` and
  `Series.svelte` follow WP-2211's rules. `lib/editor.ts` names `--mono-family`, which today's
  page defines as the same stack it spelled. `next/style.test.ts` lowers four counts and holds the
  finished files at the words' size; its line in `gui/STYLE.md` § Checks says so.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright, the `fap` example run
  through its plan, light theme at 1440 × 900; a tickbox and a slider are no longer counted, so
  "before" is re-measured that way at 607676ecb): Interactive 12 combinations at 3 sizes, now 8
  at 2; Plan 13 at 3, now 8 at 2; Text 14 at 2, now 9 at 1; Console 5 at 2, now 5 at 1; Pick
  peaks 13 at 3, now 7 at 2; Fit peaks 11 at 3, now 6 at 2; Series' first step 15 at 3, now 8 at
  2. The shared fixes alone take the Index form from 15 at 3 to 7 at 2, and Parameters from 22
  at 6 to 20 at 6. The second size left is a number in a ring or an exponent. Gates: vitest 1134
  passed in 74 files; svelte-check 0 errors; `tests/*_browser.py` with the GUI server, manual,
  dist, style-guide and palette files 490 passed; docs consistency and `test_vale.py` pass; ruff
  clean; rulebook limits clean; Vale 0 errors.
  *For the maintainer* (pictures in the review page, each with a lean): (1) a number in a ring
  stays 10.5 px; (2) code told apart by ink alone, with no bold keywords and no italic
  comments; (3) the Text tab's document at 14 px, which holds about 7 % fewer characters a line;
  (4) the graphs' title line and the action bar at 14 px, which reaches every graph and model
  pane.
  Next: the maintainer's look; then the merge. `Pattern.svelte`, `Params.svelte`,
  `Candidates.svelte` (Index form and Judge) and `SpaceGroup.svelte` take the same pass once
  #1976, #1974, #1970 and #1971 merge, and each joins `ONE_SIZE` in `next/style.test.ts`.

- **2026-12-03, rulings round** (PR #1977, branch `wp2252-pane-type`, by a ghostshift runner) —
  The maintainer answered the review page's four questions (§ Rulings), and this round applies
  them. Code in the Text tab and the Console now takes VS Code's default colours, upright and at
  the normal weight. One look at the drawn colours waits on the maintainer in
  `2252-screenshots/README.md` § What to decide; it does not block the merge.
  *Done*: `viz/theme.py` gains `--code-keyword`, `--code-type`, `--code-number`,
  `--code-comment` and `--code-variable`, and `--code-string` takes VS Code's value; each is the
  value Default Light Modern or Default Dark Modern gives the scope, read in `microsoft/vscode`
  at `ea1c06254` (`docs/practice.md` § How a code editor colours and sets code). `app.css`
  colours the `.rxt` tokens by them on both pages and drops the bold and italic, so `next.css`
  no longer overrides them. A line-opening keyword, a flag and an annotation word are the
  keyword colour, the vary mark `@` a Java annotation's teal, a dot-path a variable's colour,
  and an operator the ink. The Console's comments take the comment colour. The Text tab's lines
  sit 1.5 times the size apart, VS Code's macOS default. `tests/test_gui_palette.py` holds every
  code colour to 4.5:1 on the page and the panel.
  *Settled by Claude*: (a) question 4, A, under the one-size ruling of the same week; (b) the
  type teal `#267f99` and the number green `#098658` sat at 4.40:1 and 4.41:1 on `--bg`, so each
  moved 0.005 in OKLab lightness to clear the AA rule `gui/STYLE.md` § Colour states, where
  keeping VS Code's exact values would need an exemption; (c) `min`, `esd`, `free` and `locked`
  take the keyword colour as the format's reserved words, where muted was the alternative; (d)
  the editor stays in IBM Plex Mono (`gui/STYLE.md` § Type), where VS Code uses the platform's
  monospace; (e) the colours reach today's page too, since `app.css` is one rule set for both.
  *Not built*: a text-scaling setting and the Console's full Python colouring (§ Follow-ups).
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright): vitest 1134 passed in 74 files; svelte-check 0 errors in 514 files; the thirteen `tests/*_browser.py` files with the GUI server, dist, manual, palette, style-guide, docs-consistency and Vale tests 570 passed, 1 skipped and 1 failed under `-n auto` beside another runner's suite, the 3D viewer drawing a blank canvas, which passed 8 of 8 run alone; ruff clean; rulebook limits clean; Vale 0 errors.
  *For the maintainer*: the look at the drawn colours, which reverses two earlier looks. A
  string is VS Code's red or orange, where the Console's green was accepted on 2026-11-21, and
  the annotation words are blue, where they were muted.
  Next: the maintainer's look; then the merge. The four files held out for open PRs still take
  the same pass once those merge.
- **2026-12-03, question 2 again** (PR #1977, branch `wp2252-pane-type`, by a ghostshift runner) —
  The maintainer rejected VS Code's values as the scheme and asked for colours chosen by
  practice in rietx's own palette (§ Rulings 2). This round surveyed how colour schemes keep
  token kinds apart, built three schemes from rietx's hues and drew them for his pick. **Question
  2 awaits the maintainer, and the PR does not merge with an unchosen scheme.** VS Code's values
  stay drawn until the pick lands.
  *Done*: `viz/theme.py` carries one `--code-*` token per kind of word `lib/rxt.ts` emits
  (keyword, annotation, flag, vary, number, string, comment, path, operator), and `app.css`
  colours each `.tok-*` class by its own token. A scheme is therefore nine values per theme in
  `viz/theme.py`, and applying the pick is that edit, `python -m rietx.viz.theme >
  gui/src/tokens.css` and a dist rebuild. The values are unchanged from the last round.
  `tests/test_gui_palette.py` reads the `--code-*` set from `TOKENS`, so a new kind is held to
  4.5:1 without an edit there. The survey is `docs/practice.md` § How a colour scheme keeps
  token kinds apart. The review page's § What to decide carries the three schemes, their values,
  the measurements and the pictures, and drops the superseded `q2-phase-now-*` pair. Origin/main
  merged at 26ca7f72b (the practice survey kept both sides; the dist took main's and was rebuilt).
  *The three schemes*: A colours the format's words orange (`--accent-ink`), numbers blue and
  strings green; B adds a parameter's state (`@`, `locked`, `held`, the peak flags) in violet; C
  adds names in a dark slate or pale blue. Lightness varies by kind. Solarized's single
  lightness band, measured in rietx's hues, left a string and a comment 0.016 apart in OKLab
  under deuteranopia, so no option uses it.
  *Settled by Claude*: (a) one token per kind, where scope-named tokens with the mapping in
  `app.css` were the alternative, so that a scheme is values only (the brief's one-edit switch);
  (b) `--code-operator` holds the ink's or the muted ink's hex, since `tests/test_gui_palette.py`
  measures hex values and a `var()` reference would need the test to resolve it; (c) `free`
  stays an annotation word in all three schemes, where the state colour was the alternative,
  since moving it is a scanner change in `lib/rxt.ts` and the option text says so; (d) the
  Console's temporary-folder string is shortened in the page before each picture, where the
  last round painted over it, so the string's colour shows.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright): vitest 1135 passed in 74 files; svelte-check 0 errors in 514 files; the thirteen `tests/*_browser.py` files with the palette, GUI server, dist, manual, style-guide, docs-consistency and Vale tests 573 passed, 1 skipped and 1 failed under `-n auto`, the 3D viewer drawing a blank canvas as in the last round, which passed 8 of 8 run alone; ruff clean; rulebook limits clean; Vale 0 errors. Every drawn code colour read back with `getComputedStyle` equals its scheme value (0 mismatches over 4 schemes, 2 themes, 9 kinds).
  *For the maintainer*: the pick among A, B and C (lean B, the crux being how many kinds a
  reader holds; C if coloured names are what made VS Code easier to read).
  Next: the maintainer's pick; apply it in `viz/theme.py`, regenerate `tokens.css`, rebuild the
  dist, refresh the review page's "now" pictures; then the merge.
- **2026-12-03, question 2 ruled** (PR #1977, branch `wp2252-pane-type`, by a ghostshift runner) —
  The maintainer chose B (§ Rulings 2). VS Code's values are gone from the branch.
  *Done*: `viz/theme.py`'s nine `--code-*` tokens per theme take B's values as measured on the
  review page at 8d0e5bbf2, its comment and note say how each hue was built, and
  `gui/src/tokens.css` and the dist are regenerated. `gui/STYLE.md` § Colour carries the ruling.
  `tests/test_gui_palette.py`'s contrast docstring names the weakest pair again (`--ok` on the
  light page, 4.95:1; the weakest code colour is the dark violet on the panel, 5.46:1).
  `docs/practice.md` § How a colour scheme keeps token kinds apart ends on the pick. The review
  page moves question 2 into its rulings, with B as built beside the branch as first reviewed,
  and drops the A, C and VS Code pictures (they stay at 8d0e5bbf2). The rulings section's Text
  and Console "after" pictures are redrawn in B. No option-switching code existed in the tree:
  the options were drawn by setting the custom properties from a scratch script. Origin/main
  merged at c3a95a054 (the dist took main's side and was rebuilt).
  *Measured*: every code colour read back off the built page with `getComputedStyle`, in light
  and dark, equals B's value (20 readings, 0 mismatches). On macOS arm64, `[dev]` venv on Python 3.12 plus playwright: vitest 1143 passed in 75 files; svelte-check 0 errors in 515 files; the thirteen `tests/*_browser.py` files with the palette, GUI server, dist, manual, style-guide, docs-consistency and Vale tests 572 passed, 1 skipped and 2 failed under `-n auto` (the 3D viewer's blank canvas, as in the last two rounds, and one layout test's stale hold), both of which passed run alone (9 of 9); ruff clean; rulebook limits clean; Vale 0 errors.
  Next: the merge.
