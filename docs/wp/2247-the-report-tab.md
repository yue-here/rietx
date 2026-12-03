# WP-2247 — the Report tab at `/next`: the fit report in the bottom panel, opened from the findings count

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: the Report tab at `/next`, opened from the status bar's findings count (PR #1967)
Depends on: 2214 (the rebuild's plan and its rulings 2 and 3); 2215 (piece R1's bottom panel and status bar)

## Goal

The rebuilt page at `/next` shows the fit report as a third tab of the bottom panel, beside
Console and History. The status bar's count of findings opens it, as VS Code's problem count
opens its Problems panel. Everything today's Report panel does stays reachable: the head line,
the summary, Layer 1's abstention and refused gates, the fit's diagnostics, the suggestions with
Apply and the veto or refusal beside each, the worst regions and unpartnered peaks that frame the
plot, and the Layer 1 tables behind a disclosure.

## Context

### Where it starts

The new front end is a second page of the same build, served at `/next` (WP-2214, WP-2215). Its
bottom panel holds Console and History (`gui/src/next/tabs.ts`, `BOTTOM_TABS`). Its status bar's
right half already prints the count ("3 findings": the last result's errors and warnings,
`next/Frame.svelte`, `findingsText`), as plain text that opens nothing. No `/next` file reads
`GET /api/report`.

Today's page draws the report in `gui/src/panels/Report.svelte` (WP-1012, WP-2037), with its
logic in `gui/src/lib/report.ts` (`headline`, `actionRows`, `orderDiagnostics`, `underNote`,
`worstRegions`, `zoomWindow`, `predictionNote`). The rebuild keeps `gui/src/lib` and the
server's routes (`GET /api/report`, `POST /api/report/apply`, `POST /api/history/checkout`), so
this WP is a new `next/Report.svelte` over the same helpers and routes. Nothing server-side
changes.

### The rulings it rests on

- **WP-2214 question 2, ruled 2026-11-11 ("Yes"):** the report is a Report tab in the bottom
  panel beside Console and History, and its count of findings sits in the status bar, which
  opens it.
- **WP-2214 question 3, ruled 2026-11-11 ("No"):** the status bar's right half shows the count of
  findings only, never the mode or the σ source. The hover readout takes the half while the
  pointer is over a plot (question 5).
- **The "infoslop" ruling, 2026-11-10:** chrome text that serves no decision goes. Row 162 (the
  thresholds version) is removed under it.
- **`gui/STYLE.md`:** a fact (a grade, a flag, a state) is words, in a state colour where the
  tone is a judgement, with no border, so today's `.chip`s go; no box without a purpose
  (principle 2); no permanent explanatory text (principle 5); a disclosure keeps its state when
  the panel redraws; headings in sentence case; no number judged by colour; a row click frames
  its object on the plot (interaction rule 5); every edit can be undone (rule 10).
- **The review rule (WP-2214 § How the maintainer reviews):** small visual values are settled
  under `gui/STYLE.md` and listed in the PR. The prototype draws no report, so any layout choice
  the guide does not settle goes to the maintainer as drawn options, whole window with the
  region boxed, light and dark. The tab may land with the port's layout, marked as awaiting his
  look.

### The inventory rows (WP-2214, rows 161-173, and 14 and 253)

| # | Feature | Home |
|---|---|---|
| 14 | The Le Bail alternation verdict | a finding in the report, counted in the status bar |
| 161 | The head line (Rwp, GoF, regions, unindexed and unobserved counts) | the Report tab; its count of findings in the status bar |
| 162 | The thresholds version | removed |
| 163 | The summary sentence | kept, the tab's first line |
| 164 | Layer 1 abstained, gates refused | kept |
| 165 | "Applied <kind>", predicted and observed Δχ², Undo | a toast with Undo |
| 166 | Diagnostics, errors open and the rest folded | kept |
| 167 | Suggestions with Apply, rationale, paths, refusal | kept |
| 168 | The expected-Δχ² note | printed once, over the suggestions |
| 169 | Worst regions, which zoom the plot | kept |
| 170 | Peaks with no partner, which zoom the plot | kept |
| 171 | Trends, attribution, texture, strain (Advanced only) | a disclosure |
| 172 | Loading, nothing suggested | a one-line empty state |
| 173 | `?` opens the report | `?` opens the list of keys; the report from the status bar's count or the palette |
| 253 | 2θ links that zoom the plot | kept |

### What the report must not lose in the port

`panels/Report.svelte`'s docstring names four deliberate choices, each a guard on the
FitReport's rule against a confident wrong singleton. An abstention renders as an abstention. A
vetoed suggestion is greyed with the veto as its reason, never hidden. A non-separable
attribution is labelled. The predicted Δχ² is shown once, since `build_report` stamps one
estimate on every action. Which suggestions have an Apply button is the route's `apply` arm,
never a rule the page re-derives.

### Tier

No rule, threshold or automatic action is added. The tab renders what the report and the
result already carry.

## Non-goals

- The manual's GUI chapter (`reference/gui-guide.md` § Report) and `tests/data/gui/panels.json`:
  both change at the swap (WP-2214 § Tests and the manual). `next/tabs.ts` stays out of the
  panel corpus until then, so `tests/test_gui_manual.py` is untouched.
- Any change to `FitReport`, the report routes or the diagnostics' text.
- History and Console: WP-2211 and WP-2212.

## Questions

Two layout choices `gui/STYLE.md` does not settle, drawn 2026-12-02 as options in
`2247-screenshots/` (whole window with the region boxed, a 2× crop, light and dark). The tab
lands with option A of each, awaiting the maintainer's look. Both are cheap to change later:
each is one block of `next/Report.svelte`.

1. **Where the head line sits** (row 161). The line carries Rwp, GoF, how many regions passed
   Layer 1's gates, and the unindexed and unobserved peak counts.
   - A (built): a line under the summary, inside the tab, so it scrolls away with the summary.
   - B: at the right of the bottom panel's tab strip while Report is up, where History puts its
     Graph and Table choice. It stays in view as the tab scrolls, and saves one line.
   - Lean: A, a close call. B crowds the strip, and at a narrow window the line would collide
     with the tabs, against STYLE § Spacing "no bar is crowded". B wins if the numbers are wanted
     in view while reading the suggestions.
2. **How the worst regions and the unpartnered peaks are drawn** (rows 169, 170).
   - A (built): tables with column heads, drawn as the History table is (30 px rows, muted
     heads, the 2θ cell a link that frames the plot).
   - B: today's rows: no heads, each value carrying its unit or label ("100.0 % χ²",
     "Rwp 98.8 %", "17 hkl").
   - Lean: A. It takes the shape `/next` already uses for a list of numbers (DESIGN-RULES
     Rule 5, convention), and the heads say each unit once. B is denser by a line per table.

### Rulings

- **Questions 1 and 2, 2026-12-02, the maintainer: A of each, as built.** His words: "A is
  fine, I think. But again, note the chaotic text and mix of fonts and emphasis." On question 2
  he added: "Tables for the worst regions." The head line stays under the summary, and the
  worst regions and the unpartnered peaks stay tables.
- **A general ruling the same day:** "We should strive for consistency on font sizes." The
  same look at WP-2211's History tab found its type chaotic too (WP-2211 § Rulings), so the
  Report tab takes the History tab's type: every text at the words' size, words and codes in
  the text face, mono for numbers and dot-paths, column heads at the words' weight. A table row
  is the target, as a History row is, so its 2θ is a plain number rather than a link. Pictures
  and the choices left open: `2247-screenshots/README.md` § What to decide.
- **Questions 3 and 4, 2026-12-03, the maintainer** (relayed by the shift lead): "#1964 and
  #1967 look fine." Both leans stand. Codes and kinds are in the text face and column heads at
  the words' weight, as in the History tab. A table row's 2θ is a plain number, since the row is
  the target. Keeping codes in mono and keeping the 2θ a bold link were the other options.

## Tasks

- [x] `BOTTOM_TABS` gains Report; `next/Report.svelte` ports today's panel under `gui/STYLE.md`
  (rows 161-164, 166-172), with its `?` box. It reads the report only while the tab shows. Vitest
  mount over a fixture report.
- [x] The status bar's count is a button that opens the bottom panel on the Report tab, and the
  palette gains "Show the report" (rows 161, 173). Vitest.
- [x] Apply runs the suggestion's stage under its call in the Console, and the applied toast
  carries the predicted and observed Δχ² and Undo (row 165). Vitest.
- [x] A worst region, an unpartnered peak and a suggestion's 2θ frame the Pattern graph (rows
  169, 170, 253). A frame request now carries a width (`Pattern.svelte`, `frameAt.span`) and
  waits for a graph the switch mounted.
- [x] Browser tests in `tests/test_gui_layout_browser.py`: the count opens the tab by a real
  click, a region row frames the plot, and no Report control moves the window.
- [x] The layout choices `gui/STYLE.md` does not settle, drawn as options (whole window, region
  boxed, light and dark) and brought to the maintainer (§ Questions). Drawn 2026-12-02; the
  rulings are owed.
- [x] The type, after the maintainer's look of 2026-12-02 (§ Rulings): one size, words and
  codes in the text face, mono for numbers and dot-paths, one emphasis device per level, and no
  declared family, italic or weight beyond a reset to the words' weight (the class guard WP-2211
  adds in `next/style.test.ts` holds Report at none).
- [x] Skill: none. The GUI is a human surface, and an agent reads the report through the python
  API.

## Acceptance

```sh
npm --prefix gui ci && npm --prefix gui run build
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_layout_browser.py tests/test_gui_browser.py tests/test_gui_manual.py tests/test_gui_dist.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The browser files skip in CI (no playwright there), so the PR quotes their local counts.

## References

- WP-2214 (the rebuild's plan, its inventory and rulings 2-5), WP-2215 (the frame), WP-2216
  (the status bar's hover readout).
- WP-1012 (today's Report panel), WP-2037 (which diagnostics open in full), WP-1985 (the
  summary's one sentence a line).
- VS Code's Problems panel and its status-bar count: the practice ruling 2 adopted.

## Handover log

- **2026-12-03** — closed in PR #PRNUM (branch `close-gui-wps-2026-12-03`), by a ghostshift
  close-only runner. The fit report has its home at `/next`: a Report tab beside Console and
  History, opened by the status bar's count of findings or from the palette. Apply runs a
  suggestion's stage under its call, and the toast reports the predicted and observed Δχ² with
  Undo. A worst region, an unpartnered peak or a suggestion's 2θ frames the Pattern graph. The
  maintainer accepted the last two pictures on 2026-12-03 (§ Rulings). Nothing in this WP waits
  on anyone.
  - *Done*: checked that every task is ticked and that PR #1967 merged (`gh pr view`).
    Recorded the look of 2026-12-03 in § Rulings. Status set to ✅; the Priority line deleted;
    the narrative moved to the v1.14 record. No `### Inherited` section to empty. The manual's
    Report section and the panel corpus change at the swap (§ Non-goals), under WP-2214's plan
    for the manual.
  - *Measured*: nothing; the close changes docs only.

  Next: none in this WP.

- **2026-12-03** (PR #1967, after the maintainer's look of 2026-12-02) — The Report tab now
  reads in the History tab's voice. Questions 1 and 2 are ruled A, as built, and recorded in
  § Questions › Rulings with the general ruling on font sizes. Two pictures wait on the
  maintainer's look in `2247-screenshots/README.md` § What to decide; neither blocks the merge.
  *Done*: in `next/Report.svelte` a diagnostic's code, a suggestion's kind, a refused gate's
  code, the toast's applied kind and a trend's template name are in the text face; numbers and
  dot-paths stay mono. Column heads keep the muted ink at the words' weight (they were medium).
  A worst region's or an unpartnered peak's 2θ is a plain mono number in a `.pick` button, since
  the row is the target; a suggestion's 2θ stays a link. The file declares no family, italic or
  weight beyond a reset to the words' weight, so the class guard WP-2211 adds in
  `next/style.test.ts` holds it at none once both PRs merge. The review README now follows the
  one-page shape: both ruled questions kept as the record, two new ones with before and after.
  *Measured* (macOS arm64, `[dev]` venv on Python 3.12 plus playwright; the shipped `nac`
  example fitted with its plan, light theme; a combination is one family, size, weight, style,
  ink and case, counted over everything the tab draws): at 1440 px the tab drew 8 combinations at one size (14 px) and three weights, and draws 7 at one size and two weights; 1000 px gives the same counts. Bold mono text in the accent's ink fell from 19 places to 1, a suggestion's 2θ link. Gates on the tree with main merged at fdcc13a79: vitest 1117 passed in 74 files; svelte-check 0 errors; `tests/*_browser.py` 203 passed and 1 failed under load, `test_structure3d_browser.py::test_the_viewer_draws_the_structure_and_asks_for_no_plotly`, which this PR does not touch and which passed alone; the GUI server, manual, dist, style-guide, palette and docs-consistency files 335 passed and 1 skipped; ruff clean; Vale 0 errors.
  *For the maintainer* (pictures in `2247-screenshots/README.md`, settled under `gui/STYLE.md`
  and the History tab's choices, and listed for his look): (3) codes and kinds in the text face
  and column heads at the words' weight, matching WP-2211's questions 1 and 3; (4) a table row's
  2θ as a plain number, the row being the target, where it was a bold accent link.
  Next: the maintainer's look at questions 3 and 4; then the merge.

- **2026-12-02 (2nd entry)** — built, in PR #1967. The rebuilt page now shows the fit report
  as a Report tab beside Console and History, and the status bar's count of findings opens and
  closes it. Everything today's panel does is reachable there: Apply runs the suggestion as a
  call in the Console, the toast keeps the predicted and observed Δχ² with Undo, and a worst
  region, an unpartnered peak or a 2θ link frames the Pattern graph. Two layout choices the
  style guide does not settle are drawn in `2247-screenshots/` and wait on the maintainer
  (§ Questions); the tab ships option A of each.
  - *Done:* every task above. `next/Report.svelte` over `lib/report.ts`'s helpers and the
    unchanged routes; `BOTTOM_TABS` gains Report; the findings count is a button
    (`aria-pressed`); the palette gains "Show the report"; `Pattern.svelte`'s frame request
    carries a width and waits for a graph the switch mounted. `/code-review high --fix` found
    two real defects, both fixed: the toast and its Undo died with the bottom panel (the frame
    now holds `applied`, `lib/report.followApplied`), and a cancelled applied run left the toast
    saying "running…" with an Undo that would clear the fit.
  - *Measured* (venv `[dev]` + playwright 1.65.3, macOS arm64): vitest 74 files, 1115 passed;
    svelte-check 0 errors; every `tests/*_browser.py` file with `test_gui_manual.py` and `test_gui_dist.py`, 229 passed; fast selection 16783 passed, 468 skipped, 31 xfailed, 1 failed. The failure is `test_no_parameters_control_moves_the_layout[wide]`, a Parameters-panel test this branch does not touch: under xdist load it found no controls, and alone it passes (2 passed). The 2 added tests cost 10.05 s locally.
    Python tests added: 2, both in `tests/test_gui_layout_browser.py`, which skip in CI.
  - *Not done, from the review:* reopening the panel reads the report again at an unchanged
    head (it costs a derivative expansion; the fix keeps the last report in the frame); a
    stage that leaves χ² exactly unchanged shows "running…" for good (the fix compares the
    result's node, which the result does not carry). Pre-existing and shared with Refine:
    `run = payload` can overwrite an idle frame the stream already delivered.
  - *Gotchas:* the browser fixture has no suggestion, so Apply and the toast are covered by
    vitest alone. The manual's chapter and `panels.json` change at the swap, not here.
  - Next: the maintainer's look at questions 1 and 2. A ruling of B on either is one block of
    `next/Report.svelte` plus its vitest. Then close the WP.

- **2026-12-02** — created. No open WP owns the report: the gui-overhaul record lists R5 as
  WP-2211 (History), WP-2212 (Console, closed) "and the report", and neither WP's tasks name a
  row from 161 to 173. WP-2211 is in flight in another session, so the report is filed apart
  rather than folded there. Next: `/wp-start`, then the first task.
