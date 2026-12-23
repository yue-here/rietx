# WP-2379 — The GUI rulebook's visual rules move to the style guide

Milestone: gui-overhaul · Status: ✅ 2026-12-17 — the GUI's visual rules live in `gui/STYLE.md`; all five questions answered; PR #2310
Depends on: —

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
| 3 | Three type steps; secondary is muted ink, never a size | departs | question 1, answered: muted ink alone (Yue 2026-12-16); the roles merged into § Type, the tokens and the chip tones stay as code |
| 4 | Theme is three-way, stamped as `data-theme` | covered | the three choices are § Colour's; the stamp stays as code |
| 5 | A `.pick` row carries its own hover | partly | merged into row 2's "Row pick"; dropped |
| 6 | A register's width is the call site's | code | stays |
| 7 | A placeholder is a word | partly | "no default, no placeholder" merged; dropped |
| 8 | Chrome is not a palette | partly | "no free hue" and the Trends exception (Yue 2026-12-03, WP-2243 Q5) merged; dropped |
| 9 | State rides on shape, never a second colour | covered | § Plots' red-only peak-layer ruling (Yue 2026-11-09) decides the departure; the old Peaks tab's shapes stay as a code note |
| 10 | A mark carrying no quantity takes chrome ink | partly | pointer-line rule merged into § Plots; the `rxplot.panes` seam stays |
| 11 | Only the Rwp badge may be green | departs | question 2, answered: plain ink, the Rwp included (Yue 2026-12-16); dropped |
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
| 28 | An armed range gesture shows `col-resize` | uncovered | question 3, answered: yes (Yue 2026-12-16); merged into § Interaction, `.u-over` stays as code |
| 29 | Candidate lines under everything | covered | § Plots (Yue 2026-11-23); dropped |
| 30 | A scanned column's places are fixed | partly | the principle merged into § Numbers and words; the formatters stay |
| 31 | A form's column count; a cell is a `subgrid` | code | the old Model form's mechanism; stays |
| 32 | The structure viewer's look is crystallography's | partly | the drawing's details merged into § Plots; two code pins stay |
| 33 | Distinguishability is a property of the set drawn | partly | CPK by element and colours chosen as a set merged; `_CPK`, `phase_palette` stay |
| 34 | The cell frame takes `--accent` | covered | § Plots; dropped |
| 35 | Lanes are half a palette in each place | code | hues in TypeScript, lightness and chroma in CSS, the floor in the palette test: where the values live; stays |
| 36 | A difference is given twice, as % of \|a\| | uncovered | question 4, answered: yes (Yue 2026-12-17); merged into § Numbers and words, `formatPercent` stays as code |
| 37 | Every choice ships a default (Defaults) | partly | "measured across phases" merged into principle 8; section dropped |
| 38 | Both side panels collapse (Shell) | covered | § Layout; "session-local, unpersisted" stays as code |
| 39 | At `/next` a peak mark is a lens (Plot) | covered | § Plots; `LENS_HEIGHT` stays |
| 40 | A curve that cannot be drawn is listed, disabled, with its reason (Plot) | departs | question 5, answered: greyed (Yue 2026-12-17); § Plots' key sentence reworded, `CurveToggle.absent` stays as code |

Counts: 12 covered, 13 partly covered and merged, 5 sent to the maintainer, 10 code. All five are answered.

## Non-goals

- No code change. The GUI draws what it drew.
- The rulebook's byte budget in `tests/rulebook_limits.py` is not lowered. Sibling runners are
  editing the rulebook, and the swap's deletion PR prunes it next.
- No answer to the five questions is guessed. Their rules stay in the rulebook as they were.

## Tasks

- [x] Claimed.
- [x] The merges of § The sorting into `gui/STYLE.md`.
- [x] The covered and merged rules dropped from `gui/CLAUDE.md`, their code halves kept.
- [x] The five questions written into the handover entry.
- [x] Answers 1 to 3 applied: a `[Yue 2026-12-16]` rule in `gui/STYLE.md`, the bullet out of `gui/CLAUDE.md`.
- [x] Answers 4 and 5 applied the same way.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_gui_style_guide.py tests/test_docs_consistency.py -n auto --dist loadgroup
.venv/bin/python -m tests.rulebook_limits
.venv/bin/python -m ruff check src tests examples
```

## Handover log

- **2026-12-17** — ghostshift runner, third session; PR #2310. Closed. Every visual rule
  the GUI follows is now in `gui/STYLE.md`, and `gui/CLAUDE.md` keeps only the code
  rules beside them. The maintainer answered the last two questions in the ghostshift
  session. His words, relayed by the lead: 4 "Yes, the percentage change is valuable",
  5 "I think that having them grayed out is right". All five questions are answered.

  4. History's comparison gives each changed parameter twice: the change itself, and
     the change as a percentage of the earlier value's size in a muted column beside it
     (§ Numbers and words, `[Yue 2026-12-17]`). The muted column and the three
     significant figures are marked inferred from WP-1217. The rulebook keeps one code
     bullet: the column is `formatPercent`'s, divided by |a|.
  5. § Plots' key sentence no longer says the key lists only what can be drawn. It now
     says the key holds still: every curve in a fixed order, a curve this tab cannot
     draw greyed in its place with its reason on hover, and the Preview label at the
     foot while a preview exists. The motive is a stable key, so no label moves when the
     tab changes or a preview arrives. That motive is the 2026-12-03 ruling's, stated
     here for the first time. Yue approved this wording on 2026-12-17, after asking for
     a more elegant one than the first draft. The marker keeps the ruling of 2026-12-03
     for the Preview label and adds `Yue 2026-12-17 for the key holding still and its
     greyed curves`. The rulebook keeps one code bullet: a greyed entry is
     `CurveToggle.absent`, and `dataOnlyHidden` covers absent ids. Later the same day
     Yue ruled "also do the cut": the Preview label's clause "and never waits as a blank
     row" is gone. It was false while a preview exists and the plot shows the last fit,
     since `Pattern.svelte` keeps the Preview row reserved and empty then. "The key holds
     still" covers that case.

  *Done.* The rulebook is 40 731 bytes, against 44 944 on `main`. The milestone's owed
  item for this move is gone, since nothing is owed. The budget in
  `tests/rulebook_limits.py` stays at 44 972: a swap runner and a WP-2253 runner are
  editing the rulebook now, and the swap's deletion PR prunes it next. `/code-review`
  did not run, since the branch touches only markdown.

  *Measured* (`.venv` `[dev]`, macOS arm64, Python 3.12): see the PR for the gate counts.

  Next: none in this WP. Lowering the rulebook budget falls to whichever PR lands last
  among the rulebook's current editors.

- **2026-12-16** — ghostshift runner, one session; PR #2310. The GUI's visual rules now
  live in one place. Of the 40 visual rules in `gui/CLAUDE.md`, 25 are gone from it: 12
  that `gui/STYLE.md` already stated, and 13 whose missing part was merged into
  `gui/STYLE.md` first. Ten are code rules (CSS traps and mechanisms) and stay. Five
  disagree with `gui/STYLE.md` or have no ruling behind them; they stay in the rulebook
  unchanged until the maintainer answers the questions below. The rulebook fell from
  44 944 to 41 002 bytes. No file the GUI builds from changed.

  *Questions for the maintainer.* Each is a visual rule the GUI follows today. Answering
  one either moves it into `gui/STYLE.md` or deletes it from `gui/CLAUDE.md`. Nothing on
  screen changes until a later piece redraws the panel.

  1. **Is smaller type a way to mark secondary text?** The rulebook (WP-1201) has three
     sizes: prose; a control and everything on its row; chips and section headings. It
     says secondary text is greyer, never smaller. `gui/STYLE.md` § Type names its steps
     "prose and controls, secondary text, headings", with those roles marked inferred.
     With the rulebook's reading, a unit or a caption sits at its neighbours' size in grey
     ink. With the style guide's, it is also a size smaller. Lean: the rulebook's, because
     WP-2211 counted too many type styles per pane already (29 in one), and grey alone
     marks the difference.
  2. **May a falling Rwp be green?** The rulebook (WP-1217) lets the Rwp alone carry a
     judgement colour. The first GUI's History list shows an Rwp drop in green and a rise
     in ochre. `gui/STYLE.md` § Colour, inferred from the same WP, says no number is
     judged by colour, the Rwp included. The rebuilt page already draws it in plain ink.
     Lean: the style guide's. It matches the rebuilt page and "show less".
  3. **Does an armed range drag show a column-resize cursor?** In the first GUI, arming
     the excluded-region drag turns the pointer over the plot into a left-right resize
     cursor (WP-1044). `gui/STYLE.md` says nothing about cursors. With the rule, a person
     sees before pressing that a drag will mark a 2θ range. Without it, a redraw may show
     the ordinary pointer while armed. Lean: adopt it into § Interaction, inferred from
     WP-1044, since a changed cursor is the common software signal for a changed drag.
  4. **Is a parameter's change shown twice?** History's comparison gives each changed
     parameter as the change itself and as a percentage of the earlier value's size, to
     three significant figures (WP-1217). The rebuilt page does the same. `gui/STYLE.md`
     says nothing about differences. With the rule, a row carries the change and, in a muted
     column beside it, the percentage. Without it, a redraw may show one of the two. Lean: adopt it into § Numbers and
     words, inferred from WP-1217.
  5. **Does the key list a curve that cannot be drawn?** The rulebook (WP-1210) lists such
     a curve in the key, greyed, with its reason on hover, so "where did my markers go"
     has an answer. The rebuilt page does this too. `gui/STYLE.md` § Plots says "the key lists only
     what can be drawn", citing the ruling of 2026-12-03 about the Preview label. Read
     literally, that sentence drops the greyed entries. With the rulebook's rule, a person
     sees why a curve is missing. With the literal reading, the key is shorter and the
     reason is gone. Lean: keep the greyed entries and reword the style guide's sentence
     to be about the Preview label, since that was what the ruling decided.

  *Done.* § The sorting above is the classification, one row a rule, re-done against
  `0f3a5e054`, since both files moved after WP-2134 sorted the first 36 on 2026-11-10.
  Rules 37 to 40 were added to the rulebook after that sort. Every merged sentence in
  `gui/STYLE.md` carries an `[inferred, WP-N]` marker naming the rulebook WP it came from.
  The exception is the Trends inks, which carry the ruling of 2026-12-03 (WP-2243 Q5).
  The inferred additions are for the maintainer's one read of the guide: principle 8's
  measured defaults, the "no free hue" rule, the Row pick component, the tooltip's cut
  value, the scanned column, the box with no placeholder, the button that does not grow,
  the skill name for prose, the readout strip's shape, the pointer line, the 3D drawing's
  details and the CPK colours.

  *Settled here.* Two departures were not asked again, because a dated ruling in
  `gui/STYLE.md` already decides them. Rule 21 (overflow wraps and never truncates) gives
  way to § Layout's title rule (2026-11-09), which names the departure itself. Rule 9
  (state by shape, one colour per layer) gives way to § Plots' peak marks (2026-11-08,
  2026-11-09): lenses, and red as the layer's only state colour. The first GUI's hollow
  and diamond shapes stay recorded in the rulebook's Plot section until the swap. The
  alternative was to ask both, which would put a ruled question to the maintainer twice.
  Rules 6, 12, 13, 14, 16, 18, 20, 22, 31 and 35 were judged code, since each states a
  CSS trap or names the identifiers a change must keep in step. WP-2134 had left that
  call open for 6, 12, 13, 14, 20 and 22.

  *Not done.* The rulebook's byte budget in `tests/rulebook_limits.py` is left at 44 972,
  so a sibling runner's addition still fits. `docs/milestones/gui-overhaul.md`'s owed item
  now points here.

  *Measured* (`.venv` `[dev]`, macOS arm64, Python 3.12): see the PR for the gate counts.

  Next: the maintainer answers questions 1 to 5. Each answer is one edit: a sentence into
  `gui/STYLE.md` with his marker, and the bullet out of `gui/CLAUDE.md`. Then the WP closes.
  If the swap's deletion PR lands first, a rule it deletes with the first GUI drops its
  question.

- **2026-12-16** — ghostshift runner, second session; PR #2310. The maintainer answered
  questions 1 to 3 in the ghostshift session. His words, relayed by the lead: 1 "grey
  only", 2 "plain ink", 3 "yes". Each answer is now a rule in `gui/STYLE.md` marked
  `[Yue 2026-12-16]`, and its bullet is gone from `gui/CLAUDE.md`.

  1. Secondary text is marked by the muted ink alone and keeps its neighbours' size
     (§ Type). The type rule now names the three steps' roles from WP-1201 and no longer
     names a step for secondary text. The rulebook keeps the step tokens, the `.small`
     and `.tiny` refusal and the chip tones, which are code.
  2. No number is judged by colour, the Rwp included (§ Colour). A falling Rwp is not
     green. Rule 11 is gone from the rulebook. No other green or ochre rule was left
     there.
  3. While a 2θ-range drag is armed, the pointer over the plot is a left-right resize
     cursor (§ Interaction). The rulebook's arming bullet keeps the code half: the cursor
     is set on `.u-over`.

  Questions 4 and 5 are still open. Their rules stay in the rulebook unchanged. The merge
  of `main` was clean through the index's merge driver, and `wp_index.py` reproduced it.

  Next: the maintainer answers questions 4 and 5. Each is one edit, as above. Then the WP
  closes.
