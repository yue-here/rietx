# WP-2245 — the Pattern graph's empty difference axis and its blank right margin

Milestone: gui-overhaul · Status: ✅ 2026-12-03 — closed: an empty pane labels no range, and the key and the phase labels leave the data clear (PRs #1822, #1946, #1976, #1984)
Depends on: —

## Goal

The Pattern graph at `/next` labels only what it draws, and its plot reaches the legend gutter
the way the prototype's does. A pane that holds no value in view prints no tick labels, so the
difference pane before a fit no longer reads 100 and 0 under the intensity's 500 and 1. The
plot area ends where the gutter starts, instead of 25 px short of it.

## Context

Found 2026-11-23 by the WP-2243 look (`~/.cache/ghostshift/rietx/gui-r7/look/`, screenshot
`a-patterns-light.png`), outside the series work: "the Pattern graph's √-scale y labels read
500, 1, 100, 0 top to bottom, and the plot leaves about a fifth of its pane blank on the right".
No open WP owned the graph: WP-2216 built it and is closed, and the open GUI WPs (2211, 2227,
2231, 2243) are other tabs. Reproduced on the `nac` example at `origin/main` `661997aed`.

- **The labels.** 500 and 1 are the intensity pane's lowest two ticks on its √ axis. They are
  the prototype's rule (`niceTicks`: 1, 2 and 5 times a power of ten from 1 up, each kept 22 px
  from the last), reproduced by `next/rxplot.mjs`'s `decadeSplits`. 100 and 0 are the difference
  pane's. Before a fit that pane draws nothing, and uPlot ranges a scale with no data over 0 to
  100, so its axis labels a range no data has. Today's page `/` shares the defect through
  `src/rietx/viz/static/rxplot.mjs`: its empty difference pane reads 0, 50 and 100. The same
  fallback fires on a fitted pattern zoomed into a region the fit skipped, where the residual
  is null.
- **The margin.** The prototype's plot ends `Rr` = 112 px from the canvas edge and its legend
  labels start 10 px right of the plot. `/next` insets the chart host by `GUTTER` = 112 px for
  the legend, and uPlot then pads the plot's right by 25 px more (`autoPadSide`: half its
  default y axis width, for a side with no axis). Measured at 1500 × 950: plot area 80-562 px, host edge
  587 px, pane edge 699 px, legend labels from 591 px. The blank right of the plot is 137 px,
  20 % of the pane, against the prototype's 112 px. The 25 px also hold a 2θ label centred on
  the plot's right edge, which the canvas would otherwise cut in half.
- `rietx watch` and `rietx compare` draw with the shared module and have no legend gutter, so
  uPlot's right padding is their plot's only margin there. The margin fix is `/next`'s alone.
- The tier of each rule this WP adds: none. It adds no flag, threshold or automatic action.

## Non-goals

- The legend gutter's width. It is ruled (`gui/STYLE.md` § Plots, 2026-11-07) and matches the
  prototype's. Whether it narrows when it holds one label, or on a narrow pane, is a visual
  question for the maintainer (§ Questions).
- The √ axis's lowest label, 1. It is the prototype's rule (§ Questions).

## Tasks

- [x] 1. Reproduce both in a real browser on a real project, with screenshots.
- [x] 2. A pane that draws no value in view labels no range: both copies of `rxplot.mjs`, with a
  case in `tests/test_rxplot_browser.py`.
- [x] 3. The `/next` plot area meets the legend gutter; a `/next` browser case; the dist
  rebuilt.
- [x] Skill: none. The agent skill drives the Python API, never the GUI.
- [x] 4. Question 1 as ruled: below some pane width the legend moves into the plot and the
  gutter's width goes to the data. Draw the width and the in-plot legend, whole window with the
  region boxed, and bring them to the maintainer before building. Superseded in part
  2026-12-02: Yue restated that day that the legend goes back onto the plot, at every width, so
  the plainest in-plot legend was built and its arrangement is § Questions 3.
- [x] 5. Question 1's follow-up: the legend takes too much space at every width, so draw ways to
  shrink it further and bring them to the maintainer. Each option must keep every phase's row
  of reflection tick marks easy to tell apart. Yue expects more choices to come out of this
  ("there will be some other choices too"). Drawn 2026-12-03
  (`2245-screenshots/task5/README.md`) and ruled the same day (§ Rulings, task 5): no blank
  Preview row, the see-through ground kept, the key on the plot at every width.
- [x] 6. Question 2 as ruled: label the foot 0. Change `decadeSplits` in both copies of
  `rxplot.mjs`, with a browser case for the foot label. Only the GUI's copy has `decadeSplits`:
  today's copy takes `sqrtSplits`, whose foot already reads 0 (2026-12-02).
- [x] 7. Question 3 as ruled: each phase's label moves into the plot's left margin at its row's
  height, cut to the margin's width, with its whole name on hover and on keyboard focus. Check
  it with real clicks, hover and Tab in a browser at one and at three phases with long names,
  and put before and after pictures on the WP's review page.

## Questions

For the maintainer, not settled here. Questions 1 to 3 are ruled (§ Rulings). The smaller
choices under question 3 were drawn as task 5 and ruled on 2026-12-03 (§ Rulings, task 5).

1. **The gutter beside a lone label.** Before a fit, and through the series workflow, the
   gutter holds only "Observed", so 112 px of the pane stays blank beside the plot: 18 % of a
   620 px pane, 40 % of a 280 px one. Options: keep the ruled width; or narrow the gutter to its
   longest label; or drop to an in-plot legend below some pane width.
2. **The √ axis's floor label.** The √ axis labels 1 at its foot, where the value is all but
   zero, and skips 2 to 200 when the pattern reaches 10⁵ counts, so the foot reads "500, 1".
   Options: keep the prototype's rule; or label the foot 0.
3. **Where the phase labels sit on the plot** (asked 2026-12-02, ruled the same day). The legend now lies on the
   plot at every width. The curves' labels sit in one key at the main pane's top right. Each
   phase's label sits at the left end of its own row of reflection ticks, on the plot's ground
   at 85 % opacity, so a row is still told apart by where it is. The label covers that row's
   first 60 to 90 px of ticks. On the nac example at a 1000 px window the fitted range (2-24°)
   is about 140 px wide, and the two labels (84 and 61 px) cover most of its ticks. Zoomed onto
   14-17°, the first label hides the ticks of the two strong peaks at 14.3° and 14.4°. Options:
   - keep the labels at the left end of each row (built);
   - set them in the empty tick-label column left of the tick band, which prints no y labels:
     each row keeps its label beside it and no tick is covered, but the column holds about
     65 px, so a name longer than about six characters ends in an ellipsis;
   - list the phases in the key, each with its tick drawn in its own colour, in row order: no
     tick is covered, and a row is matched by colour and order rather than by place;
   - put the label at the right end of each row, where it covers the high-angle ticks instead.

   Smaller visual choices left open in the build, which the ruling did not cover: the key keeps a blank row for the Preview
   label, so a preview arriving moves no label, and inside a box that row reads as a gap; the
   key's corner (top right) and its see-through ground; and whether a wide pane brings the
   gutter back, since question 1's ruling said "below some pane width" and the restatement of
   2026-12-02 said the legend goes onto the plot without one. The key holds one width, 112 px,
   whatever it lists, so a compared node's longer name arriving moves no label in it. The
   Difference label moved into the key: in the gutter it sat beside its own pane, centred on
   the trace's zero line (the maintainer's look of 2026-11-21, item 2). And the key takes the
   pointer it covers, so a drag, a wheel zoom or a peak click starting under it does nothing.
   The phase labels no longer do, since they left the plot.

### Rulings

- **Question 1, 2026-12-01, the maintainer: drop to an in-plot legend below some pane width**
  (ruled by Yue on the 2026-12-01 questions page). A narrow pane gives the gutter's width to the
  data, and the labels sit inside the plot. Keeping the ruled 112 px width and narrowing the
  gutter to its longest label were the other options. Yue's note: "I think we should go
  further: the legend does take up way too much space. We should be careful about this
  though—I'd like to ensure that e.g. tickmarks can still be easily identified. there will be
  some other choices too". Tasks 4 and 5 carry the ruling and the follow-up.
- **Question 2, 2026-12-01, the maintainer: label the foot 0** (ruled by Yue 2026-12-01 (chat),
  after the practice brief below). Keeping the prototype's 1 at the foot was the other option.
  Grounds: every program and library read labels the foot of a √ axis 0. Task 6 carries it.
- **Question 3, 2026-12-02, the maintainer: the phase labels go in the left margin** (ruled by
  Yue 2026-12-02). His words: "The legend on the plot is good. However, the tickmark
  label can't overlay the tick marks. maybe it can go in the left margin and be condensed or
  abbreviated to the size of the margin. On hover or something, it can then show what it is if
  people want to know." The other options were to keep the labels at each row's left end, list
  the phases in the key, or put the labels at each row's right end. Task 7 carries it.
- **Task 5, 2026-12-03, the maintainer, on the options page** (relayed by the shift lead).
  (1) The blank Preview row: "no opinion", so the page's lean B is taken. The key keeps no
  blank row, and the Preview label joins at its foot while a preview exists. Keeping the row
  and a greyed label were the other options. (2) The key's ground: "see through I think. is
  there best practice on this? e.g. hover making the panel more opaque?" The practice survey
  (`docs/practice.md` § A key drawn over the data, and hover) found no plotting library whose
  legend turns opaque on hover; the one overlay that did, OpenLayers' map controls, dropped
  the rule by version 7. So the see-through ground stays, unchanged under the pointer,
  settled by Claude on that survey. Hover-to-opaque was the other option. (3) A wide pane:
  "key on plot". The key stays on the plot at every width, as built, with no gutter; a
  gutter from a 900 px pane was the other option.

### Question 2's practice brief (ruled 2026-12-01; practice survey 2026-12-01)

The rows and sources are in `docs/practice.md` § The foot of a square-root intensity axis.

*What practice does.* GSAS-II 5.8.4 plots √I itself, titles the plot "√I for …" and labels the
axis "√Intensity", so its ticks are values of √I and the foot reads 0 (`GSASIIpwdplot.py`,
read in the source). matplotlib's function scale, the documented way to draw a √ axis there,
takes the linear axis's tick rule: evenly spaced data values, with 0 at the foot when the data
starts at 0. d3's `scaleSqrt` does the same, since its ticks are the linear scale's ticks over
the data range. WinPLOTR offers a SQRT y scale (its news file, June 2014), but how it labels was
not found. Neither was TOPAS's or Profex's.

*How settled.* Every program and library read labels the foot 0. None labels 1, 2 and 5 times
each power of ten on a √ axis. That rule belongs to a log axis, where 1 is a real value and 0
cannot be drawn. On a √ axis 0 is drawn like any other value.

*Which option it supports.* Label the foot 0.

*Recommendation: label the foot 0. A clear call.* The crux is what the reader takes from the
lowest label. Under the prototype's rule a "1" sits 0.3 % of the axis height above 0 on a
pattern reaching 10⁵ counts, so the label names a value the eye cannot tell from zero. Every
source read puts 0 there. What would flip it: a √ axis whose foot is not 0, such as one zoomed
to start above zero, where the lowest label should name the lowest value in view.

Not in the question, and noted for the maintainer: the labels above the foot differ too.
GSAS-II spaces them evenly in √I. matplotlib and d3 space them evenly in counts, which crowds
them toward the top of a √ axis (0, 20000, 40000 and so on sit at 0, 45, 63, 77, 89 and 100 %
of the height). The prototype's 1-2-5 rule spreads them more evenly on screen than those two
libraries do. Only its foot label is in question.

## Acceptance

```sh
npm --prefix gui test && npm --prefix gui run check && npm --prefix gui run build
git diff --exit-code src/rietx/gui/static
node --test tests/rxplot.test.mjs tests/watch_core.test.mjs tests/compare_core.test.mjs
.venv/bin/python -m pytest tests/test_rxplot_browser.py tests/test_gui_layout_browser.py -n 0
```

## References

WP-2216 (the Pattern graph at `/next`), WP-1461 (the chart module), WP-2243's look of 2026-11-23.

## Handover log

- **2026-12-03** — closed in PR #PRNUM (branch `close-gui-wps-2026-12-03`), by a ghostshift
  close-only runner. The Pattern graph's two defects are fixed and every question they raised is
  ruled. A pane with no data labels no range, and the √ axis reads 0 at its foot. The key of
  curves sits on the plot at every width, with no gutter. Each phase's label sits in the left
  margin beside its own row of ticks, so no label covers a tick. Nothing in this WP waits on
  anyone.
  - *Done*: checked that every task is ticked and that PRs #1822, #1946, #1976 and #1984 merged
    (`gh pr view`). § Questions said the smaller choices under question 3 stayed open; task 5's
    ruling settled them, and the line now says so. Status set to ✅; the Priority line deleted;
    the narrative moved to the v1.14 record. No `### Inherited` section to empty.
  - *Not carried*: § Questions 3 records that the key takes the pointer it covers, so a drag, a
    wheel zoom or a peak click starting under it does nothing. No ruling asked for a change, so
    no open WP inherits it.
  - *Measured*: nothing; the close changes docs only.

  Next: none in this WP.

- **2026-12-03** — task 5 as ruled: the key keeps no blank Preview row (PR #1984)

  The key on the Pattern graph is one row (20 px) shorter while no preview exists: it lists
  Observed, Last fit, Background and Difference. A slider drag that makes a preview adds the
  Preview label at the key's foot, with the Show choice under it, and no label above it moves.
  The key keeps its see-through ground, the same under the pointer, and stays on the plot at
  every width. Yue ruled all three on 2026-12-03 (§ Rulings, task 5). The review page is
  `docs/wp/2245-screenshots/task5/README.md`. The branch built on PR #1976 and was merged
  with `origin/main` once #1976 merged.

  *Done.*

  - `Pattern.svelte`: the Preview entry leaves its place after Last fit and joins the key last,
    after a compared node, only while a preview is in hand. While the Show choice draws the
    last fit, its slot stays blank, so the choice does not move under the pointer. A compared
    node arriving during a preview moves only the Preview label.
  - Hover to opaque, asked about by Yue, was surveyed rather than built:
    `docs/practice.md` § A key drawn over the data, and hover. matplotlib (0.8), Bokeh (0.95)
    and Plotly (opaque) keep one ground whatever the pointer does. The one overlay found that
    turned more opaque on hover, OpenLayers' map controls (0.4 to 0.6), dropped the rule by
    version 7. So the ground stays as built, settled on that survey.
  - `gui/STYLE.md` § Plots: the legend rule says the key lists only what can be drawn and keeps
    its ground under the pointer, citing the ruling.
  - `tests/test_gui_layout_browser.py`: the rebuilt window's slider-drag case asserts no
    Preview row before a drag and the label last after it. It failed on #1976's dist
    (`['Observed', 'Last fit', 'Preview', 'Background', 'Difference']`) and passes on this one.

  *Measured* (`.venv` `[dev]` plus playwright, macOS arm64, Python 3.12, node v24.22.1).

- vitest 74 files, 1132 tests passed; svelte-check 514 files, 0 errors. The dist rebuilt.
  - Every `tests/*_browser.py` file, `-n 4 --dist loadgroup`: 209 passed, 1 failed. The failure
    was the 3D viewer's blank canvas (`test_structure3d_browser.py`), which this change does
    not touch and which failed the same way on #1976's merge; rerun alone, 8 passed.
  - `test_gui_dist.py`, `test_gui_style_guide.py`, `test_docs_consistency.py`,
    `test_gui_manual.py` and `test_vale.py`: 111 passed, 1 skipped.
  - The CI lint job's steps run locally: ruff, `rulebook_limits`, `audit_delta`,
    `code_references --delta`, all exit 0; Vale 0 errors (295 warnings, none on a file this
    branch touches). The fast and full suites were not run: the change is the GUI's drawing.
  - The key measured 104 px tall with no preview before and 84 px after; with a preview,
    186.5 px in both builds (probe, nac, 1440 × 900).

  *Screenshots*: `docs/wp/2245-screenshots/task5/` (light crops before and after, with no
  preview and with one; dark crops and whole windows under a fold), made by `t5/probe.py` in
  the runner's scratch directory (`~/.cache/ghostshift/rietx/gui-a/`). The options page they
  answer is at `8eeb60094` on `wp2245-task5-options`.

  *Generality.* Not dispatched: no change to `_audit.py`, and no threshold, fallback chain or
  data correction.

  - After merging `origin/main` (with #1976): vitest 1132 passed; svelte-check 0 errors;
    every `tests/*_browser.py` file 210 passed; the GUI python and docs tests 113 passed, 1
    skipped; the lint steps all exit 0. The dist rebuilt to no diff.

  Next: Yue's look at the review page, then the merge, which closes the WP.

- **2026-12-03** — the phase labels move into the left margin (PR #1976)

  Each phase's label on the Pattern graph now sits in the plot's left margin, beside its own
  row of reflection ticks, so no label covers a tick. Yue ruled this on 2026-12-02 (§ Rulings,
  question 3). The margin is 64 px wide, so a long name is cut with an ellipsis to fit it
  ("Lanthanum hexaboride (SRM 660c)" reads "Lantha…"). Hovering a label, or reaching it with
  Tab, shows the whole name in a tip. A click on the label still hides and shows its ticks.
  The review page with before and after pictures is `docs/wp/2245-screenshots/README.md`.

  *Done.*

  - `Pattern.svelte`: a phase label is placed at `left: 0` with the margin's measured width
    (the plot's left edge less `ROW_GAP` = 4 px), right-aligned, and as tall as its row up to
    20 px, so three rows' labels do not overlap. It carries no symbol, which leaves the text
    the margin's whole width. The see-through ground is gone, since the label no longer sits
    on the plot. Its `title` gave way to a tip (`rowTip`, `#row-tip`): the whole name and
    "Click to hide its reflection ticks" (or show), at once on focus and after 0.45 s of
    hover, the axis hints' delay. The label is described by the tip while it shows.
  - Shortening: CSS's end ellipsis at the measured width. The model has no short name for a
    phase (`Phase` carries `name` alone), so truncation was the plainest rule.
  - `gui/STYLE.md` § Plots: the legend rule names the margin, the ellipsis, the missing symbol
    and the tip, citing the ruling.
  - Tests in `tests/test_gui_layout_browser.py`: `test_each_phase_label_sits_on_its_own_row_of_ticks`
    became `test_each_phase_label_sits_in_the_margin_by_its_row_of_ticks` (one phase, drawn
    whole), and `test_a_long_phase_name_is_cut_to_the_margin_and_shown_whole_on_hover_and_focus`
    is new (three phases under long names; a real hover, Tab presses and a real click). Both
    failed on main's `Pattern.svelte` (rebuilt in place and restored): the labels sat at
    84-196 px, inside the plot, which starts at 80 px.
  - Task 5 was left: its design is not ruled, since it asks for drawn options first.
  - `/code-review high --fix` found seven things, five taken: the tip is placed from the
    layout, so a resize moves it with its label; a mouse click waits for the hover delay, and
    only keyboard focus (`:focus-visible`) shows it at once; Escape hides it (the long-name
    test presses it); the teardown clears both tip timers; the key's symbol lost its dead
    phase branches. Declined: `flex-basis: 0` on the cut name, since `min-width: 0` already
    cuts it and the test measures the cut; and the tip's "Click to …" wording for a keyboard
    user, which matches the axis tips' "Click to choose …". The axis tips share the Escape
    gap and were left alone.

  *Measured* (`.venv` `[dev]` plus playwright, macOS arm64, Python 3.12, node v24.22.1; load
  average about 23 from other sessions).

  - vitest 73 files, 1105 tests passed. A first run had one failure in `App.test.ts` (the old
    page's text pane, which this change does not touch); that file passed 222 of 222 alone,
    and the whole run passed after. svelte-check 512 files, 0 errors. `node --test` over
    `rxplot`, `watch_core` and `compare_core`, 77 passed. The dist rebuilt to no diff.
  - Every `tests/*_browser.py` file, `-n 4 --dist loadgroup`: 204 passed. This branch adds
    one browser case and renames one.
  - After the review's fixes: `test_gui_layout_browser.py` and `test_gui_dist.py`, 78 passed;
    vitest over `src/next`, 287 passed; svelte-check 0 errors; the dist rebuilt to no diff.
  - The GUI's python tests and `test_docs_consistency.py` (`test_gui_*.py` less the browser
    files, `-m "not slow"`): 456 passed, 1 skipped.
  - The CI lint job's steps run locally: ruff, ruff format on the tutorials,
    `rulebook_limits`, `skill_caps`, `audit_delta`, `tests.reader_output`, all exit 0; Vale 0
    errors (295 warnings, none on a file this branch touches); `test_vale.py` 21 passed. The
    fast and full suites were not run: the change is the GUI's drawing alone.
  - The margin measured 64 px at 1000 and 1440 px windows (plot area from 80 px, the host
    from 16 px). A label takes 60 px, which holds "Lantha…", "Cerium …" and "Silicon (…".
    The nac example's two names, "1000236" and "CaF2", fit whole.

  *Screenshots*: `docs/wp/2245-screenshots/` (light crops before and after; dark crops and
  whole windows under a fold), made by `probe.py` in the runner's scratch directory
  (`~/.cache/ghostshift/rietx/wp-2245/r2/`).

  *Gotchas.* A project shows reflection ticks only after a fit, so a test of the phase labels
  runs a stage first. The phase name is the only name a phase has, so any shorter form is a
  cut of it.

  *Generality.* Not dispatched: no change to `_audit.py`, and no threshold, fallback chain or
  data correction. The rules added are about drawing.

  Next: Yue looks at the review page's four small choices (how a name is shortened, no
  symbol, right alignment, the tip). Then a session draws task 5's options for shrinking the
  legend further, each keeping every phase's tick row easy to tell apart, and brings them to
  Yue. The smaller choices under question 3 (the key's blank Preview row, its corner and
  ground, whether a wide pane brings the gutter back) go with them. With task 5 ruled and
  built, this WP closes.

- **2026-12-02** — the legend lies on the plot, and the √ axis's foot reads 0 (PR #1946)

  The Pattern graph at `/next` has no legend gutter any more. Its 112 px went to the data, and
  the legend now lies on the plot: the curves' labels in one key at the main pane's top right,
  and each phase's label at the left end of its own row of reflection ticks, so a row is still
  told apart by where it is. The √ intensity axis now reads 0 at its foot where it read 1. Both
  follow Yue's rulings of 2026-12-01; he restated on 2026-12-02 that the legend goes back onto
  the plot. Where the phase labels should sit is a new visual question (§ Questions 3): at a
  1000 px window on the nac example they cover most of the fitted range's ticks.

  *Done.*

  - `Pattern.svelte`: the gutter, its 25 px overhang and the `padRight` plumbing behind them
    (`pattern.ts`, `rxplot.d.ts`, the GUI's `rxplot.mjs`) are gone; the plot keeps uPlot's own
    right padding. `layout` splits the legend into `key` (the curves, the difference among them,
    the Preview slot and a compared node) and `rows` (one per phase, placed on its tick row).
    The key is 112 px wide whatever it lists, sits on the plot's ground at 85 % opacity, and
    only its controls take the pointer. The Show choice sits in the key under the labels.
  - The GUI's `rxplot.mjs`: `decadeSplits` takes `zero`, true on a √ axis, and puts 0 at a foot
    at or under 0; the gap test then drops the 1. A log axis keeps 1. Today's copy has no
    `decadeSplits`: its `sqrtSplits` already reads 0 at the foot.
  - `gui/STYLE.md` § Plots: the legend rule now says the labels lie on the plot, its
    arrangement marked provisional.
  - Tests: `test_the_gui_copys_sqrt_axis_labels_its_foot_0` in `tests/test_rxplot_browser.py`
    (serves the GUI's copy at `/next/rxplot.mjs`; failed on the unfixed code, reading 1, 500,
    2k); `test_the_legend_lies_on_the_plot_and_an_empty_pane_labels_nothing` replaces the
    gutter test in `tests/test_gui_layout_browser.py`; `test_each_phase_label_sits_on_its_own_row_of_ticks`
    is new there; the slider test now holds the key's labels still while the Show choice
    arrives; the `.gutter` selectors became `.legend`.
  - `/code-review high --fix` found four things, all taken: the key widened when a longer
    label arrived and moved every label in it (now one width); its padding and the hidden
    Preview slot took the pointer; question 3 did not say the Difference label left its pane;
    a docstring overstated when the 1 is dropped.
  - Not generalised: the Series trends chart (`SeriesTrends.svelte`) keeps its own right-hand
    legend gutter. The rulings were about the Pattern graph, so its gutter waits on question 3.

  *Measured* (`.venv` `[dev]` plus playwright, macOS arm64, Python 3.12.10, node v24.22.1;
  load average 4-7 from other sessions).

  - On the final tree (main had not moved since the branch was cut): vitest 73 files, 1090
    tests passed; svelte-check 512 files, 0 errors; `node --test` over `rxplot`, `watch_core`
    and `compare_core`, 77 passed; the dist rebuilt to no diff.
  - Every `tests/*_browser.py` file, `-n 4 --dist loadgroup`: 199 passed. The run before the
    review's fixes had 198 passed and 1 failed, `test_structure3d_browser.py`'s WebGL draw,
    which no change here touches and which passed in the second run.
  - The GUI's python tests and `test_docs_consistency.py` (`test_gui_*.py` less the browser
    files, `-m "not slow"`): 445 passed, 1 skipped.
  - The CI lint job's steps run locally: ruff, ruff format on the tutorials, `skill_caps`,
    `skill_surface`, `audit_delta`, `code_references --delta`, `rulebook_limits`, all exit 0;
    Vale 0 errors (295 warnings, none on a file this branch touches). `tests.reader_output`
    exit 0. The fast and full suites were not run: the change is the GUI's drawing alone.
  - Added tests: 3 browser cases (1 in `test_rxplot_browser.py`, 2 in
    `test_gui_layout_browser.py`, one of them replacing the gutter case), so the browser
    count grows by 2 against main. None runs in CI, which installs no playwright.

  *Screenshots* (`~/.cache/ghostshift/rietx/wp-2245/shots/`, red boxes round the key and the
  phase labels, whole window): `after-{nac,qarr}-{light,dark}-{1440,1000}.png`, and the same
  with `-zoom` for a zoom onto 14-17° (nac) and 55-70° (qarr: corundum, fluorite and zincite
  from the QPA round robin's cpd-1a). Made by `probe.py` beside them.

  *Gotchas.* The legend renders only once the chart has published its geometry, so a test
  waits on `.legend .gut`. A box hung from its right edge and fitted to its contents moves
  every label in it when a wider one arrives.

  *Generality.* Not dispatched: no change to `_audit.py`, and no threshold, fallback chain or
  data correction. The rules added are about drawing.

  Next: Yue answers § Questions 3 (where the phase labels sit, and the smaller choices under
  it). Task 5, drawing ways to shrink the legend further, follows from that answer. With both,
  this WP closes.

- **2026-12-01** (PR #1945, docs only) — Yue ruled question 2 in chat: the √ axis's foot is
  labelled 0. Task 6 builds it.

- **2026-12-01** (PR #1939, docs only) — Yue answered question 1 on the 2026-12-01 questions page:
  the legend moves into the plot below some pane width, and the legend should shrink further while
  each phase's tick marks stay easy to tell apart. Tasks 4 and 5 hold both, to be drawn before
  they are built. Question 2 came back as "best practice?", and its brief now waits on him.

- **2026-11-24** — both defects fixed; two visual questions wait on the maintainer (PR #1822)

  The Pattern graph no longer labels a pane that has nothing in it. Before a fit, the difference
  pane's axis read 100 and 0, a range uPlot invents for a pane with no data; now it is blank, with
  no tick marks, gridlines or zero line. Today's page `/` and any zoom onto channels the fit
  skipped had the same fault, and both are fixed too. At `/next` the plot now ends where the
  legend gutter starts: the blank right of the plot fell from 137 px (20 % of a 683 px pane) to
  the prototype's 112 px. The gutter itself still holds one label before a fit. Whether it should
  shrink is § Questions 1, and the √ axis's foot label 1 is § Questions 2.

  *Done.*

  - Both copies of `rxplot.mjs`: `drawsData(u)` asks whether any shown series holds a finite value
    between the channels in view, cached per pane until the view, data or visibility moves.
    `quietWhenEmpty` wraps every labelled y axis without a fixed `range`: blank labels, and null
    from the ticks' and grid's filters. `drawZero` returns early on such a pane.
  - `/next`: `Pattern.svelte`'s `OVERHANG` = 25 px is passed as the panes' `padRight`, and the host
    is inset by `GUTTER − OVERHANG`, so the canvas reaches 25 px into the gutter. The plot ends at
    the gutter and a 2θ label centred on its right edge is drawn whole. The floating bars clamp to
    `columnWidth`, the host short of the gutter, as before. An export keeps uPlot's own padding.
  - `/code-review high --fix` found three things, all taken. It added the trajectory fix: a
    trajectory pane whose forward chain is null in view carried no series for the backward points
    it draws, so it now carries the backward chain as a second, unpainted series in both copies.
    The cut edge label it found led to `OVERHANG`; a first version set the padding to 0. Its third
    finding, the zero line at the foot of the empty pane, is the `drawZero` change. It called the
    last two visual calls. They are not: each restores what the graph drew before or what the
    prototype draws.
  - Tests: `test_a_pane_that_draws_nothing_in_view_labels_no_range` and the review's
    `test_a_trajectory_drawn_by_its_backward_chain_alone_keeps_its_labels` in
    `tests/test_rxplot_browser.py`; `test_the_rebuilt_plot_reaches_its_gutter_and_labels_only_what_it_draws`
    in `tests/test_gui_layout_browser.py`. The first and third failed on the unfixed code (checked by
    reverting the fix in place and rebuilding).

  *Measured* (`.venv` `[dev]` plus playwright 1.65.2, macOS arm64, Python 3.12, node v24.22.1;
  load average 21-60 from other sessions throughout).

  - vitest 67 files, 1030 tests passed; svelte-check 500 files, 0 errors; `node --test` over
    `rxplot`, `watch_core` and `compare_core`, 77 passed. All on the tree with main merged.
  - Every `tests/*_browser.py` file, `-n 4`, before the merge: 191 passed, 1 failed. The failure was
    `test_structure3d_browser.py`'s WebGL draw, which passed 8 of 8 run alone. The series browser
    test timed out once at load 60 and passed on the rerun.
  - Fast selection on the merged tree (`-n auto --dist loadgroup -m "not slow"`, playwright
    installed, so the browser files join it): 15911 passed, 440 skipped, 30 xfailed, in 15 min 57 s
    after 30 min queued behind two other runners' suites. The 3 added tests cost 4.4 s on this
    run (layout 2.1 s, the two rxplot cases 1.4 s and 0.9 s), none in the slow tail. No baseline
    run on main, so passed+skipped is not compared against one.
  - The CI lint job's steps run locally: ruff, ruff format on the tutorials, Vale (0 errors),
    `skill_caps`, `skill_surface`, `audit_delta`, `code_references --delta`, `rulebook_limits`,
    all exit 0. `tests.reader_output` exit 0.
  - Screenshots before and after, light theme, `nac` example:
    `~/.cache/ghostshift/rietx/gui-pattern-ticks/` (`before-*.png`, `after-*.png`, `after2-*.png`).

  *Gotchas.* uPlot draws axis labels on its canvas, so a browser test reads `axes[1]._values` or
  the canvas's pixels, never the DOM. uPlot's right padding is `autoPadSide`, half its default
  y axis size of 50, whatever size the axis is given.

  *Generality.* Not dispatched: no change to `_audit.py`, and no threshold, fallback chain or
  data correction. The rule added is about drawing.

  Next: the maintainer answers § Questions. Each answer is a small change to `Pattern.svelte` or
  `decadeSplits`. With both answered, this WP closes.
