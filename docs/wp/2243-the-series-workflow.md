# WP-2243 — the series workflow at `/next`: patterns, first fit, run, results, with Trends and Map

Milestone: gui-overhaul · Status: 🔄 2026-12-02 — tasks 3c, 6a, 11, 12 and 13 on PR #1949 (draft, handover owed); Q5-Q10 wait on the maintainer
Depends on: 2240 soft (the workflow frame R6 builds on); 2300 soft (what each pattern refines)
Priority: P2 2026-11-23 — a feature the open milestone was opened for: R7, the rebuild's last piece before the swap

## Goal

The rebuilt GUI at `/next` gains the series workflow. Chosen from the top bar's workflow
menu, Series walks a person through four steps across the model panel: Patterns, First fit,
Run and Results. Patterns loads the files and sets the walk. First fit refines the walk's
first pattern alone. Run shows each fit as it lands. Results holds one row per pattern, the
values to plot, the warnings and the largest steps. Two graph tabs join Pattern: Trends draws
any refined value against the series coordinate, and Map draws every pattern as a row of
colour. One selected pattern links the three. The scrubbing of WP-1317 is redesigned into
them. The piece is judged whole beside the prototype at 1440 × 900, light and dark.

## Context

WP-2214 is the plan. Its § The pieces names R7 and the inventory rows it owns: 174 to 192
(today's Series tab, each given its home in the four steps). Today the workflow menu lists
Series as "not built yet", and the model panel shows the four step names with a sentence each
(`gui/src/lib/workflows.ts`, R1). The milestone record's § R7 carries the series scrubber and
§ R7 is designed from loading to output state what R7 adds to round 12's design, and are not
restated here.

The server half mostly exists (WP-1016). `PUT /api/series` stages the whole list and the walk
settings, every file read there; `POST /api/series/run` runs the chain on the one run
machine; `GET /api/series/result` serves the entries, trajectories, steps, walk gaps and
fences, with WP-1317's `trace` arm (#1395, merged 2026-11-21); `GET /api/series/curves` and
`GET /api/series/history` serve one member each. During a run, every event carries
`series_index`, `series_label`, `series_n` and `series_pass`, and a pattern's `fit_end`
carries its Rwp and GoF, so the Run step folds the progress out of the stream the Console
already follows. What the server lacks is named in the task that needs it.

WP-1317 belongs to another contributor. Its follow-up PR #1786 is open and edits
`src/rietx/gui/series.py`, `gui/src/panels/Series.svelte` and the trace's drawing in
`src/rietx/viz/static/rxplot.mjs`. R7 reads what is on `main` and edits none of the three
until #1786 has merged. Today's Series tab stays as it is until the swap deletes it.

### The rulings R7 rests on, restated

- **Series is a workflow, not a tab** (the maintainer, sixth review, 2026-11-07). A workflow
  keeps the window and shows its steps across the model panel (`gui/STYLE.md` § Layout and
  panels).
- **Round 12 closed with "looks great"** (2026-11-08), after four looks. All 38 of its settled
  calls stand, and the design below restates them. The tabs are named Trends and Map ("trends/
  map is good", 2026-11-08).
- **Most series fits do not refine zero** (2026-11-08): the full McCusker plan does not suit
  the later patterns, so Patterns offers what each later pattern refines, by group, with zero
  shift and profile held by default (round 12c calls 27 to 29). How a series names that set
  waits on WP-2300 (series rule 1, accepted 2026-11-16).
- **A series can start from one pattern fitted alone** (2026-11-08: "start a pattern in single
  refinement mode, then pass it as a warm start"). That is the First fit step.
- **The scrubber's idea is sound and its UI is redesigned** (2026-11-21, on #1395): "The
  fundamental idea is sound, but we need to bring it into the new gui. … We will need to fully
  re-design the UI however." Its nine features are the milestone's S1 to S9.
- **The whole path is designed, from loading to output** (2026-11-21): "data loading and
  cleaning, pre-visualisation, visualisation against parameters, output formats such as
  interactive html".
- **The averaging window is set by dragging a bar on the plot**, with a typed field kept in
  step (2026-11-08, "a genius move"); a colour key sits in empty space inside the plot, never
  in a margin of its own (2026-11-08). Both are in `gui/STYLE.md`.
- **No permanent explanatory text** (2026-11-07, repeated for the series on 2026-11-08: "again,
  too much AI prose"), and a disclosure stays open across other clicks (2026-11-08).
- **The prototype is the ruling for every visible difference** (2026-11-11, "Merge, then
  polish"). Where it would break a written rule, the rule wins (`gui/STYLE.md` principle 9).

### The design, restated (round 12 and its looks, 2026-11-08)

The step strip is R6's: each step a numbered button, the current one raised, `›` between.
Each step's body scrolls, and its action sits in a foot pinned under it.

1. **Patterns.** A heading names the count and the 2θ span ("17 files · 5.0–49.9° 2θ"). Add
   files… takes many files at once, and Sort by <axis> puts them in order of the coordinate
   (disabled when they already are). The table: #, File, the coordinate as a typed value, the
   point count, and × to remove. There is no drag to reorder (call 15). Under "Walk": the
   axis name, typed, and Order as a segmented choice of First to last, Last to first, and
   Both, and compare, with rietx's default, First to last (call 16). Under "Refined in each
   pattern": one tick per group (each phase's scale and cell, the background, zero shift,
   profile), zero shift and profile unticked (calls 27 to 29). More settings, a disclosure,
   holds the carried-over globs. The foot holds First fit (filled) and Run series, with the
   count and the number of walks beside them, or "Needs two patterns", or "Changed since the
   last run" (call 13).
2. **First fit.** The walk's first pattern, named with its coordinate (call 18). Four
   label-value rows: model, plan, 2θ range, starts from. While it runs, a progress line; when
   it ends, Rwp, GoF, iterations and warnings. The foot: Fit <pattern> (filled) and Open in
   Refinement; after the fit, Run series (filled), Fit again and Open in Refinement. The step
   is optional (call 19).
3. **Run.** A status line ("Fitting <pattern> · <coordinate> · first walk · 3 of 34") over a
   progress bar, and a table that fills as fits land: #, pattern, coordinate, Rwp (%), started
   from (model, first fit, previous, previous with the whole plan) and, for two walks, a
   second-walk column. The graphs follow the pattern being fitted until a row click, and
   "Follow the run" resumes (call 9). The foot holds Stop while running, which keeps what
   finished (call 10); after, See results (filled) and Run again, which replaces everything.
4. **Results.** Three label-value rows: Converged, Largest walk gap and Largest step, the last
   two with Plot, and no verdict (call 11). The per-pattern table: #, coordinate, Rwp, GoF,
   started from, warnings. The Plot list: every refined value and statistic, grouped, a tick
   to plot it on Trends, with its value at the selected pattern and "7/17" where it was
   refined on only some patterns (calls 20, 22). The selected pattern's warnings, the
   series' warnings, and the largest steps under a disclosure.

**One selected pattern** links Pattern, Trends and Map: a row click, a point click, a map-row
click, ‹ › in the graph title and ↑ ↓ all move it (call 2). Pattern draws that pattern's fit
as Refinement draws one.

**Trends** draws the ticked values as small panels sharing the coordinate axis, one per value,
two values sharing a panel when they share a unit and overlap (b and c). Points with esd bars,
never joined (call 6). The second walk draws as rings over the first walk's dots, and each
panel names how far the walks part on it (call 4). A panel's axis spans the values and their
bars, reaching at most one value-spread past the values (call 23). A Plot menu on the view
lists every value, one submenu per group, and stays open while ticking; each panel has ×;
"Against" switches the axis between the coordinate and the pattern number (call 21).

**Map** draws every pattern as a row, first at the top (call 7): Observed on a log scale in
cividis, or Difference, the mean of (obs − calc)/esd under each pixel, red to blue at ±5 esd
(calls 8, 24). Map | Waterfall (Map by default) and a Cuts box (on by default, call 31). A
click sets a cut at that 2θ and selects the row; below the map the selected pattern's profile,
beside it each pattern's intensity at the cut averaged over a width. The width is a bar on the
profile below, drawn, resized by its grips and moved, with a typed width kept in step (calls
35, 36). A drag across zooms 2θ, a drag down shows a window of rows, shift-drag picks an area
to average (calls 32, 34). Flip puts the first pattern at the bottom (call 37). The colour key
is a horizontal bar in the empty corner under the profile beside the map (call 38). Map and
Pattern share one 2θ zoom.

### The tier of each rule this WP adds

The views read the record's own numbers (`SeriesResult.steps`, `direction_gaps`, the
trace's marks) and set no threshold. A later task that adds a pre-run check (members that
disagree on wavelength, range or step; a blank pattern) names its tier here before it lands.

Task 9 adds one automatic action, kind 1, tier 3 on the maintainer's ruling of 2026-11-08:
a GUI series starts from a held First fit's refined models while that fit is current. No
competent refiner who asked for the fit would want the chain to ignore it. It is recorded as
the run's `first_fit` and as "first fit" in Started from. The fit stops applying, and the
series starts from the model, when the walk starts at another file, the model or the
project's settings moved, or the fit is one the chain rejects (`schemas.sequential._rejected`).
Each is an identity check, tier 1, shown to the user as the fit's `stale` reason.

Task 11 adds a check and an automatic action. The check (`GuiSession._series_agreement`)
reports where the staged members disagree on 2θ range, median step or stated wavelength,
and acts on nothing: kind 3, since only the person knows whether a member from another scan
setting belongs. Each comparison is an identity at 1e-6 (tier 1), a bound that separates
only float spellings of one number. The action fills a newly staged file's coordinate from
its header's `temperature_k` and names a default axis "Temperature (K)": kind 1 on round
12's call 14 (accepted with the round, 2026-11-08). The value lands in the typed column, so
a person who disagrees retypes it; no threshold. A blank-pattern check is not built: any
"no signal" verdict needs a threshold nothing has measured (§ Open questions).

### Inherited

- From the milestone's § Owed to the port: a GUI series lives in session memory only. Saving
  a series with the project is round 12's decision 2, deferred with series file I/O on
  2026-11-08, and is a stored-format change, so it comes to the maintainer when task 12 is
  reached.
- From round 12's flagged list: the Map needs every member's curves, which the route serves
  one at a time; a walk cannot start mid-series (call 18); Trends cannot plot one refined
  value against another (call 21); the coordinate is not read from file headers (call 14).
  WP-1952's open PR #1659 decides the XYDATA TEMP line.

## Rulings

Ruled by Yue on the 2026-12-01 questions page. Each entry gives the question, the option
chosen with its meaning, and his note verbatim. The follow-ups are tasks 3c, 6a and 8a.

- **The scrubber's placement (task 8): where does the series scrubber go?** The scrubber lays a
  series out along one axis, one column per pattern. It marks failed, diverged and restarted
  fits, draws a warning-count bar per pattern, shades the largest step, and moves the selected
  pattern when dragged. Chosen: **A, a strip under the graphs.** A band about 120 px tall sits
  under Pattern, Trends and Map, and dragging it redraws the fit above. The Pattern view loses
  about a seventh of its height. His note: "under pattern view is the correct place, although
  we should workshop the exact visualisation more." Ruled by Yue on the 2026-12-01 questions
  page. Follow-up: task 8a.
- **Q1 (2026-11-24, from the 11-23 look). Where does each pattern's walk gap show in the
  Run step?** The gap per pattern is the largest |gap| over the two walks' paths, in
  combined esds, read off `SeriesResult.direction_gaps`. Chosen: **(b), both numbers in one
  cell, "4.31 · 0.8 esd".** No new column; each second-walk cell holds two numbers. Built
  before the ruling: the Rwp alone, which was (c). His note: "the two rwps should be close
  to each other for easy comparison". Ruled by Yue on the 2026-12-01 questions page.
  Follow-up: task 3c.
- **Q2 (2026-11-24, task 6). Which inks tell apart two to four values sharing a Trends
  panel?** Chosen: **(b), a small series palette in `viz/theme.py`.** New plot colours for
  Trends, held apart from the page's others by `test_gui_palette.py`. Built before the
  ruling: the reused page colours `--plot-obs`, `--plot-peak`, `--phase-0` and `--phase-1`,
  which was (a). His note: "also useful to be able to toggle point-to-point markers". Ruled
  by Yue on the 2026-12-01 questions page. Follow-up: task 6a.
- **Q3 (2026-11-24, task 6). Where do the summary rows' Plot buttons sit?** Chosen:
  **inline, a Plot link at the end of each value**, as built. Each action sits next to the
  value it plots, like the page's other inline links. No note. Ruled by Yue on the
  2026-12-01 questions page. No follow-up.
- **Q4 (2026-12-01, task 9). What does the First fit step's Open in Refinement do when the
  walk's first pattern is not the project's own?** The Refinement workflow fits the
  project's one pattern. A series can start at another file, for example after Order is
  set to Last to first. Chosen: **(a), disable it, with the explanatory title**
  "<pattern> is not this project's pattern", as built. The other options were (b), replace
  the project's pattern with that file, a change to the project that needs its own
  confirmation, and (c), hide the button. Ruled by Yue 2026-12-01 (chat). Grounds: the
  button stays where the design draws it, and its title says why it does nothing.
  Pictures: `docs/wp/2243-screenshots/gui-2-first-fit-stale-light.png` and `-dark.png`;
  the enabled state is `gui-2-first-fit-done-*.png`. No follow-up.

## Open questions for the maintainer

Q4 is ruled (§ Rulings). Six opened 2026-12-02, each built in its plainest form where it
could be. Pictures: `docs/wp/2243-screenshots/gui-5-*` to `gui-9-*`.

- **Q5 (task 6a). Which three inks does a shared Trends panel take?** The ruling asked for
  new plot colours held apart by `test_gui_palette.py`. Held 0.13 OKLab from every colour a
  page already draws, the free space is the purples and magentas, with a blue and a green
  left on the dark ground. Built: light `#e7298a` `#0000aa` `#8833ff`, dark `#e7298a`
  `#0055ff` `#007700` (the farthest-apart trios a search of sRGB found). The other reading
  holds them apart only from what a Trends panel draws (the history lanes' precedent),
  which allows three Okabe-Ito hues the pattern plot already uses. `gui-8-trends-*.png`.
- **Q6 (task 6a). Is "point-to-point markers" a line joining the points?** Built as a Lines
  key in the walks' gutter, off by default (call 6), solid under the first walk and dashed
  under the second. `gui-8-trends-lines-*.png`.
- **Q7 (task 11). What counts as a pattern with no signal?** Any verdict needs a threshold
  nothing has measured, so none is built. Today a blank frame shows as a dark row in the Map
  before any fit (`gui-9-map-*.png`, row 9 past 18°).
- **Q8 (task 11). Does the Series workflow offer setting the 2θ range and excluded
  regions?** They are the project's, and `gui/CLAUDE.md` § Series says the protocol is
  quoted, never offered. Built: quoted under More settings. The agreement line names the
  2θ every member covers.
- **Q9 (task 12). An interactive page for a series.** `viz.write_html` takes one fit, so a
  series page is a new public function, and no program surveyed writes one. Not built.
- **Q10 (task 12). Saving the series with the project** is a stored-format change. Not
  built.

## Non-goals

- WP-1317's external annotations (a typed transition temperature, a beam dump), deferred by
  the milestone until a series is saved with the project.
- A joint fit of the patterns (`multi.py`, series rule 2's second call), and a series started
  from a joint fit's result (WP-2103).
- The manual's GUI chapters, rewritten at the swap.

## Tasks

- [x] 1. File this WP; the milestone's R7 row names it.
- [x] 2. The workflow built at `/next` with the Patterns step: Add files… for many files,
  Sort by <axis>, the table with the typed coordinate and ×, the axis name, Order, More
  settings with the carried-over globs, and a foot with Run series. A vitest mount case.
- [x] 3. The Run step: Run series, the status line and progress bar, the table folded from the
  run's events as fits land, Stop, and See results and Run again after.
- [x] 3b. The five defects a look at the Patterns and Run steps found on 2026-11-23 (a
  ten-pattern ramp, both walks, a 1.2 s pause per fit), fixed:
  - The Axis box cut its label "Temperature (K)" at 12 characters. It is now as wide as
    the Carried over box beside it (20 characters).
  - The status line counted the fits of both walks ("14 of 20") while the Console counts
    the pattern's place in the series per walk ("7/10"). It now counts as the Console does
    (`seriesrun.ts:fittingText`).
  - The status line counted the fit still running as done, and lost the pattern's name
    between two fits ("Fitting · 5 of 20"). It now names the pattern that started last
    until the next one starts.
  - First fit was the filled button while its step showed only a sentence. Until task 9
    builds that step, Run series is the filled one, as in the Run step's foot.
  - The second-walk column showed only ✓. It now shows that walk's Rwp as each fit lands,
    headed "Second walk Rwp (%)". A page opened after the run still shows ✓, because the
    record keeps no second-walk fits; `gui/series.py` could serve them, and that file waits
    for #1786. Where each pattern's walk gap goes is a placement question, open below.
  - Found by this session's look, a sibling: coordinates typed one after another lost two
    of ten. An earlier PUT's answer, lacking an edit typed while it was on the wire,
    replaced the list, and the next PUT sent the list without that edit. The PUTs now go
    one after another and only the last one's answer replaces the list. The task-8 runner
    saw the same loss staging 40 files (one coordinate of 40). Its cost is larger than one
    cell: with any coordinate missing the run passes no `x`, so the record holds none for
    any pattern and the axis reads "index".
- [x] 3c. The Run step's second-walk cell carries the walk gap beside that walk's Rwp, as
  Q1's ruling (b) (§ Rulings), honouring his note: "the two rwps should be close to each
  other for easy comparison". The second-walk column now sits next to the first walk's
  Rwp, headed "Second walk Rwp (%) · gap"; each cell prints the record's largest sized
  gap at its pattern over every path (`seriesresults.ts:gapAt`) once the record is read.
- [x] 4. The Results step: the summary rows, the per-pattern table, the Plot list, the
  selected pattern's warnings, the series' warnings and the largest steps.
  `seriesresults.ts` reads the record. The list is headed "Values at <pattern>" and has
  no ticks yet: a tick plots on Trends, so the ticks, the heading "Plot", and the summary
  rows' Plot buttons land with task 6.
- [x] 5. The selected pattern: Pattern draws its fit while Series is up, ‹ › in the title,
  ↑ ↓, and the graphs following the run until a row click. `seriespattern.ts` holds the
  rules. A selection names the list it was made on, the staged one or the run's, so a
  removal after a run moves neither table's mark onto another file. `GET
  /api/series/curves?pattern=&of=` serves a member by its place, before a run from its
  file and mid-run from each fit `on_result` hands over. Series stays mounted under
  another workflow once chosen.
- [x] 6. The Trends graph tab: small panels, the Plot menu, Against, the second walk's rings,
  the bars' span, a point click selecting its pattern. `seriestrends.ts` holds the rules,
  `SeriesTrends.svelte` draws them. Results gains the ticks under the heading "Plot" and a
  Plot link on its two summary rows. Trends draws the record only, so during a run it
  waits for the run to end.
- [x] 6a. Trends' inks: a small series palette in `viz/theme.py`, held apart by
  `test_gui_palette.py`, as Q2's ruling (b) (§ Rulings); and a toggle for point-to-point
  markers, from his note: "also useful to be able to toggle point-to-point markers".
  `--trend-1` to `--trend-3` follow the observed points' ink in a shared panel; each clears
  0.13 OKLab from every colour a page draws and 3:1 on the page. A Lines key in the walks'
  gutter, off by default, joins each walk's points (solid first walk, dashed second).
  The values wait on the maintainer's look (§ Open questions).
- [x] 7. The Map graph tab, with a route serving every member's observed counts and
  difference on one grid: Map and Waterfall, Observed and Difference, cuts and the two
  profiles, the averaging bar, the row window, area averaging, Flip and the colour key; drawn
  from the observed counts before a run too (pre-visualisation).
- [x] 7a. Map and Pattern sharing one 2θ zoom (§ The design, Map). Task 7 left it to
  task 5 because it moves Pattern, and task 5 merged first without it.
- [ ] 8. The scrubber's nine features (S1 to S9) placed in the new design: drawn on real
  pages and brought to the maintainer, since round 12 predates them and neither the workshop
  nor `gui/STYLE.md` places them; then built as ruled. Placement ruled 2026-12-01: A, a
  strip under the graphs (§ Rulings).
- [ ] 8a. Workshop the scrubber strip's exact visualisation with the maintainer before it is
  built, from his note: "we should workshop the exact visualisation more."
- [x] 9. The First fit step, with the verb that fits the walk's first pattern alone under the
  project's plan and starts the series from its result; Open in Refinement.
- [ ] 10. Refined in each pattern, once WP-2300 names the declaration the series call takes.
- [ ] 11. Loading and cleaning: a check before the run that the members agree on wavelength,
  range and step; a pattern with no signal found before it is fitted; excluded regions and a
  2θ range for the whole series; the coordinate from file headers where the reader has it.
  The step check also decides the Map on mixed steps: a coarser member fills every k-th
  cell of the finest grid, and a map zoomed past its step draws the cells between as gaps.
  Built 2026-12-02: the agreement check (a warning line per disagreeing fact under the
  Patterns table, the odd files by their number, the 2θ every member covers); the header
  coordinate on a newly staged file; the project's 2θ range and excluded regions quoted
  under More settings; the Map's mixed steps, which already drew as asked and are now
  pinned by `seriesmap.test.ts`. Open: the blank-pattern check, and whether the Series
  workflow offers setting the range and excluded regions (§ Open questions).
- [ ] 12. Output: Save table… (`SeriesResult.to_table`), an interactive page for a series,
  and saving the series with the project (a stored-format change, to the maintainer first).
  Built 2026-12-02: Save table…, a ghost button in the Results step's foot that opens the
  File menu's Export dialog for a new kind `series_table` (`series.csv`, written by
  `SeriesResult.write_csv`; gated on a completed series by `_EXPORT_SERIES`). Open: the
  interactive page (a new public function, since `viz.write_html` takes one fit) and saving
  the series with the project (§ Open questions).
- [x] 13. Browser passes over the four steps and both graphs by real clicks; screenshots at
  1440 × 900, light and dark, under `docs/wp/2243-screenshots/`, beside the prototype's in the
  runner's scratch, with an inventory of where each of today's Series features lives. The
  last PR waits on the maintainer's look.
  Measure the Map's hover on a large series: each pointer move redraws the whole raster.
  Done 2026-12-02: `gui-5-*` to `gui-9-*` (README there). Hover: `hover` is a dependency of
  the Map's draw effect (`SeriesMap.svelte`), so each move repaints the raster and rescans
  the colour scale. Median over 30 moves: 48 patterns × 4 200 points, 8.5 ms (14.2 ms at
  2× pixels), inside one 60 Hz frame; 200 patterns, 26-40 ms, about two frames a move.
- [ ] Skill: none. The skill drives the Python API, and this piece changes only the GUI.

## Acceptance

```sh
npm --prefix gui ci && npm --prefix gui run build
npm --prefix gui test && npm --prefix gui run check
.venv/bin/python -m pytest tests/test_gui_series_trace.py tests/test_gui_server.py tests/test_gui_dist.py tests/test_gui_manual.py tests/test_gui_style_guide.py tests/test_gui_palette.py
.venv/bin/python -m pytest tests/*_browser.py   # local: CI runs no browser test
```

The piece closes when every task is ticked and the maintainer has looked at its screens beside
the prototype's (WP-2214 § How the maintainer reviews).

## Handover log

- **2026-12-02** — ghostshift runner wp-2243, tasks 3c, 6a, 11, 12, 13; PR #1949 (draft;
  `/wp-handover` not yet run, see Next). The Run step's second-walk column now sits beside the
  first walk's Rwp and carries the largest walk gap. A Trends panel sharing values draws
  them in three new inks, and a Lines key joins each walk's points. Before a run, the
  Patterns step names the files that disagree on 2θ range, step or wavelength, and a newly
  staged file takes its header's temperature. The Results step saves the series table. Six
  questions (Q5-Q10 above) go to the maintainer with screenshots.

  *Done.* 3c (`seriesresults.ts:gapAt`). 6a (`--trend-1..3` in `viz/theme.py`, four tests in
  `test_gui_palette.py`; `joined` in `SeriesTrends.svelte`, held in `Frame.svelte`). 11
  (`GuiSession._series_agreement`, `_header_coordinates`; `seriesrun.ts:agreementLines`,
  `excludedText`; the Map's mixed steps already drew gaps, now pinned in `seriesmap.test.ts`).
  12 (export kind `series_table`, `_EXPORT_SERIES`; File › Export lists it; the Results foot
  opens its dialog; built by a lane). 13 (a lane; shots and inventory). The lane's pass found
  `test_gui_layout_browser.py` counting six export kinds (now seven), and words drawn in the
  number font under More settings; both fixed.

  *Measured* (arm64 macOS, worktree venv `[dev]` plus playwright 1.65.3, node 24.22.1, load
  26-46 from other sessions). Browser files, serially: series 5, gui 4, console 1, layout 54
  passed and 2 failed (the export count, since fixed and rerun: passed), peaks 2, recovery 5,
  switch 2, compare 6, html 12, rxplot 43, structure3d 7 passed and 1 failed (passes alone,
  under load), watch 53. Palette, watch-app and compare-UI python files: 189 passed. Not yet
  run on the final tree: the full vitest, svelte-check, the fast suite, CI's lint and Vale,
  `tests.reader_output`.

  *For the record, found and left.* The new frame passes no `hasResult` to `<FileMenu>`, so
  every fit export there reads "Run a fit first" (`Frame.svelte`, predates this branch). The
  old page's File menu lists the series table, always disabled. The Map title cuts the axis
  name at 1440 px (`SeriesMap.svelte:coord`). Seven old Series-tab features have no owning
  task: renaming a label, ↑ ↓ reorder, the refit-mode select, ordering by gap, figure export
  from Trends and Map, a member's own history tree, the iterations and cold-ratio columns
  (inventory in the runner's scratch).

  *Settled by Claude.* The second-walk column moved beside the first Rwp (his note on Q1);
  its header reads "Second walk Rwp (%) · gap". The agreement check reports and refuses
  nothing, comparing at 1e-6 (tier section). A header temperature fills only a newly staged
  file without a coordinate, and renames only a default axis.

  Next: run `/wp-handover` from this entry (code review, the generality judge on task 11's
  check and action, the verify pass, lint and Vale, reader output, then mark #1949 ready).
  Then Q5-Q10 wait on the maintainer; tasks 8/8a and 10 stay blocked.

- **2026-12-01** (PR #1945, docs only) — Yue ruled Q4 in chat: Open in Refinement stays
  disabled, with its explanatory title, when the walk's first pattern is not the project's.
  That is what task 9 built, so nothing changes in the code.

- **2026-12-01** — ghostshift runner wp-2243-r8, tasks 9 and 7a; PR #1935. The Series
  workflow at `/next` now has its First fit step. One button fits the walk's first pattern
  alone, under the project's plan, mode and limits, and the series then starts from that
  fit's refined model instead of the project's. The project's own history does not move,
  since the file need not be the project's pattern. The Map and Pattern graphs now share one
  2θ zoom, so a range picked on one is the range shown on the other. One visual question
  (Q4) goes to the maintainer; the task can merge on green.

  *Done.* Task 9. A run kind `series_first` on `/api/run` (no new route) fits the member at
  `_walk_start` with its own in-memory `Refinement` and holds the answer in session memory
  (`GuiSession._series_first`), as series trees are held. `GET /api/series` carries
  `first_fit` (`_first_fit_payload`: the place, `own`, the phases, the plan's title, the
  limits, and the fit's numbers with a `stale` reason). A series run seeds from the held fit
  while `_first_fit_state` finds it current, and the run result says `first_fit`. The
  staged curve at the walk's start draws the fit. The client is step 1 of
  `gui/src/next/Series.svelte` with its words in `seriesfirst.ts`: Model, Plan, 2θ, Starts
  from; a progress line counting stages while it runs; Result (Rwp, GoF, Iterations,
  Warnings); Run series, Fit again and Open in Refinement. Task 7a. The zoom lives in
  `Frame.svelte` (`seriesZoom`, reset when a project opens); SeriesMap binds it and Pattern
  takes `zoom`/`onzoom`. A task-5 defect found in the screenshots is fixed too: an added
  file was asked for before its PUT landed, and the Pattern graph kept the server's refusal
  ("no staged series pattern 0") until its key moved. A staged load now waits on the PUTs.
  `style.test.ts`'s table counts Series' filled primaries at 5 (was 3): First fit's Fit
  <pattern> and Run series. Screenshots of every new state, light and dark, are in
  `docs/wp/2243-screenshots/` with a README.

  *Review.* `/code-review high --fix` found seven. Five fixed in one commit: a First fit
  recorded its events twice (`records_itself` lacked the kind); a cancelled one named a node
  of the member's tree as the project's; a diverged or error-level fit seeded the series
  (now stale `"rejected"`); the staged curve drew the fit at a place the walk no longer
  starts; the Patterns step's Run series title still said "without a first fit". Declined:
  the zoom reported as none when it covers a member's whole range (only members of
  different ranges reach it; task 11's range check owns it), and the model copy before the
  idle check (the series branch does the same; pre-existing).

  *Generality* (the judge, items as dispatched; its tables summarised, verdicts verbatim).
  1, the seed: **holds**; weak on the record, since a cold restart mid-walk read "model"
  though it starts from the chain's initial models, the First fit's. Fixed: every cold fit
  of a seeded run reads "first fit". 2, when a fit stops seeding: **weak**; settings live in
  `project.json` and move no head, so a mode or limits change left the fit seeding. Fixed:
  stale `"settings"` over mode, plan, limits and excluded regions, with a server test.
  Answer to its convention point: `refine._refit_key` digests the arrays and every model
  value for "does this start repeat the last fit", a different question; a `set_vary` node
  staling the fit costs one fit and errs safe. 3, `_walk_start`: **holds** (a third
  derivation of the chain's order; no test ties it to `sequential.py`; declined as low
  stakes). 4, `own`: **holds**. 5, the zoom's 1e-9°: **holds**. The tier section above now
  names the seed and its four stale reasons.

  *Measured* (arm64 macOS, worktree venv `[dev]` plus playwright 1.65.2, node 24.22.1; the
  node 22 floor is met). Fast suite through `serial.py`, on main merged in at 5e868121e,
  before the generality fixes (which add assertions and no test): 16394 passed, 456
  skipped, 30 xfailed in 10 min 43 s. The two added Python tests cost 2.58 s (the browser
  case) and 2.25 s (the server case). On the final tree: vitest 1090 passed in 73 files (+2
  files, `seriesfirst.test.ts` and the task-9 cases); svelte-check 0 errors over 512 files;
  ruff clean; CI's Vale steps 0 errors, 287 warnings, all in files this branch does not
  touch; `tests.reader_output` unchanged. The acceptance's Python files plus
  `test_docs_consistency.py`: 333 passed, 1 skipped. The seven `tests/test_gui_*_browser.py`
  files, serially (CI runs none): 74 passed in 4 min 16 s.

  *Gotchas.* A zoom shared through an effect must compare against the zoom the graph last
  reported, never the chart's scale: uPlot rounds the scale, and comparing to it set the
  zoom without end (`effect_update_depth_exceeded`; the browser test caught it). In
  `rietx` the name `refine` is the function, so a probe patches `rietx.refine.Refinement`
  with `from rietx.refine import Refinement`.

  *Settled by Claude* (each a call a reviewer could make the other way): the fit lives in
  session memory, never the project's history (the pattern need not be the project's; as
  series trees); it stops seeding on any head move, a no-value `set_vary` included (errs
  safe); `series_first` is a run kind, not a route (one run machine, WP-1008); the
  progress line counts stages, as the iteration total is unknown live; an edited plan's
  Plan row reads "Custom, N stages"; the shared zoom is Frame's and resets on a project
  open, and the Map's row window is not shared (the design shares the 2θ zoom only).

  Next: Q4 (above) waits on the maintainer. Then task 11, whose range check also decides
  the review's declined zoom finding, or task 13's browser passes; task 8 still waits on its
  placement ruling, task 10 on WP-2300.

- **2026-11-24** — ghostshift runner wp-2243-c, task 7 alone; PR #1823, built beside #1820
  (task 4) and merged over it. The Series workflow at `/next` now has its Map graph. Every
  staged pattern is a row of colour on one 2θ axis, drawn from the observed counts as soon as
  the files are staged, before any fit. After a run the Difference view shows where each
  pattern's model misses, in esd. A click sets a cut and selects the pattern. The profile
  under the map and the profile beside it read the selected pattern and every pattern at the
  cut. The task can merge on green; the maintainer's look waits for task 13.

  *Done.* Task 7. `GET /api/series/map` (`GuiSession.series_map`, with the grid in
  `gui/series.py` `map_grid`, `binned`, `map_payload`) sends every staged member as packed
  float64. Members that share their channels keep them. Others go onto one uniform grid at the
  finest member's step, each cell the mean of the channels in it. Past `MAP_CELLS` (1.5 M) the
  columns merge. `diff` rides only when the staged list is the one that ran and no run is in
  flight. Each staged file is read once while it stays staged (`_series_reads`), dropped on a
  project close or open. The manual's route table (`reference/gui-power.md`) has the row.
  The client is `gui/src/next/SeriesMap.svelte` with its arithmetic in `seriesmap.ts`. Every
  control in § The design, Map is built, at the prototype's frame constants. It sits as the
  Map tab in `next/tabs.ts`, `workflowOnly`, listed by the series in `lib/workflows.ts`, with
  a help entry. **Of the other runner's files**, `Frame.svelte` gained the import, two state
  lines (`seriesSelected`, `seriesStamp`), the `graphTabs` filter that hides a `workflowOnly`
  tab from a workflow without a `graphs` list, the reset in `chooseWorkflow` reading that
  filter, the Map branch, and `onstaged` on `<Series>`. `Series.svelte` gained the `onstaged`
  prop, called after a PUT lands (kept through #1820's rewrite of that function in the
  merge). `/code-review high --fix` found seven issues; five fixes
  landed as their own commits (the workflow-switch tab reset, the empty state before any
  pattern, the nearest cell in three helpers, the cache reset). Two went forward: task 11
  (mixed steps) and task 13 (hover cost). Map and Pattern sharing one 2θ zoom went to task 5,
  since it moves Pattern.

  *Measured* (arm64 macOS, worktree venv `[dev]` plus playwright, node 24.22.1; the WP's
  node 22 floor is met, and no 22 is installed here). Route, 34 patterns of 4 200 channels:
  reading every file took 930 ms before the cache; the grid 17 ms; the payload 1.2 MB.
  Before the merge of #1820: the fast suite (`serial.py`, playwright in the venv) 15911 passed,
  440 skipped, 30 xfailed, 1 failed; the four added tests cost 11.5 s, 11.3 of it the browser
  case. The failure was task 2's `test_a_series_is_loaded_sorted_walked_and_run`, under
  `-n auto` only: Sort by index stayed disabled because the server never held the typed
  coordinates. That is the race under Gotchas, which #1820 fixed. After the merge, with the
  dist rebuilt from the merged source: vitest 1048 passed in 69 files, two of them new here
  (`seriesmap.test.ts`, `MapGraph.svelte.test.ts`); svelte-check 0 errors over 504 files;
  the Acceptance GUI python files with `test_docs_consistency.py` 332 passed; the seven
  `tests/test_gui_*_browser.py` files, serially, 71 passed (after #1822 too). Server tests: three new in `tests/test_gui_server.py`. Lint as CI runs it: ruff, ruff
  format on the tutorials, Vale (0 errors), skill caps, skill surface, audit delta, code
  references, rulebook limits, all clean. Reader output unchanged. Screenshots of the Map,
  Observed, Difference and Waterfall, light and dark, looked at in the runner's scratch.

  *Gotchas.* macOS folds case, so `SeriesMap.test.ts` overwrites `seriesmap.test.ts`; the
  mount test is `MapGraph.svelte.test.ts`. A test using `$state` must be named
  `*.svelte.test.ts`. Before #1820, typing twelve coordinates fast in the Patterns table kept
  four on the server: concurrent PUTs, and a stale response absorbed over a newer edit. #1820
  fixed it in `Series.svelte`; the screenshot probe still waits for each value on the server.

  *For the maintainer.* One visual choice the design does not make: in Difference, a row with
  no fit (every row before a run, or a pattern the run quarantined) is drawn in the `--hover`
  token. Zero difference is the plot's ground, so an unfitted row must differ from it, and
  `--hover` is the nearest token the pages already lay over an area. Built that way; it
  comes to the maintainer at task 13's look.

  Next: task 5, which also takes the Map and Pattern shared zoom; then task 6.

  *Main merged* (steward, after #1825). Both sides' tabs, routes, help entries and
  session fields are kept: the series lists Pattern, Trends and Map, and
  `GET /api/series/map` sits beside `GET /api/series/curves?pattern=&of=`. The Map's own
  `seriesSelected` is gone. The Map marks the row `Series.svelte` hands it (`onmark`, the
  drawn pattern's place in the staged list) and a click calls `Series.select(row,
  "staged")`, so a Map click, a table row, ‹ › and ↑ ↓ move one selection. The series
  browser test now clicks a Map row, sees the Patterns table and the Pattern graph follow,
  clicks a table row and sees the Map follow. The dist was rebuilt from source. Still open:
  Map and Pattern sharing one 2θ zoom, which task 5 merged without (task 7a).

- **2026-11-24** — ghostshift runner wp-2243-d, third session; PR #1825. One selected
  pattern now links the Series steps and the graphs. The Pattern graph draws the selected
  member's fit, before a run from its file alone and during a run as each fit lands, and
  follows the pattern being fitted until a person clicks a row. A new Trends tab plots any
  refined value against the series coordinate, and Results ticks choose what it plots.
  Trends draws only the record, so it stays empty until a run ends.

  *Done.* Task 5 (`seriespattern.ts`, the selection in `Series.svelte`, `source` and `nav`
  on `Pattern.svelte`, ↑ ↓ and the Series mount in `Frame.svelte`; `GuiSession`'s
  `series_pattern_curves` and the `pattern`/`of` arm of `GET /api/series/curves`). The two
  findings #1820 declined are fixed: a selection names the list it was made on, so a
  removal after a run moves no mark onto another file; Series stays mounted under another
  workflow once chosen. Task 6 (`seriestrends.ts`, `SeriesTrends.svelte`, submenus in
  `Menu.svelte`, the Plot ticks and summary Plot links in Results), built by a lane and
  read here before its commit. Trends joins the tab strip the way #1823 adds Map
  (`workflowOnly` in `tabs.ts`, the same `graphTabs` filter), so their merge is a
  two-line union.

  *Gotchas.* A pattern's `fit_end` event can reach the page before the chain hands the
  result over (`on_result` runs after the ladder picks a rung), so the page asks up to
  four times, 250 ms apart, while it expects a fit (`seriespattern.ts:loadMember`). The
  second walk of "Both" keeps no fits, so a member's drawn fit is always the reported
  walk's. #1823's Map keeps its own `seriesSelected` in the frame; whichever PR merges
  second points the Map at `Series.select`/`move` so all three views share one selection.

  *Review.* `/code-review high --fix` found five issues, all fixed in their own commit:
  the live run is published in the block that publishes the running state, so a member
  asked for the moment a run is seen is never the last record's; ↑ ↓ leave an open menu
  alone; `awaiting` is set only when the record will be read; the series browser module
  keeps one worker (`xdist_group`). A sixth, older than this branch, is fixed too: a
  reload after the staged list was re-ordered drew the record against the wrong files,
  so Results now builds its run list from the record when the labels disagree
  (`Series.svelte:runList`). None declined.

  *Measured* (arm64 macOS, worktree venv `[dev]` plus playwright, node 24.22.1, on
  298f63c3e). vitest 1057 passed in 70 files (1030 at #1820). svelte-check 0 errors in
  506 files. Dist rebuilt from source; `test_gui_dist.py` passes. The seven
  `test_gui_*_browser.py` files: 71 passed (68 + 1 failed at #1820; this branch adds two
  series tests). Fast suite (`-m "not slow"`, through `serial.py`): 15911 passed, 440
  skipped, 30 xfailed. `test_docs_consistency.py` 57 passed. ruff clean, Vale 0 errors.
  `python -m tests.reader_output` exit 0, reader output unchanged. Not measured: the
  lane's token use, since `session_usage.py lanes` keys on the parent session and found
  none.

  *Open questions for the maintainer*: Q2 and Q3 above, two visual choices built on the
  nearest existing pattern. Next: Q1 to Q3 wait on the maintainer. Task 8 waits on the
  scrubber placement. Then task 9 (First fit), which makes First fit the filled button
  again.

  *Main merged* (steward, 37d551db0). #1822's `padRight`/`OVERHANG` and this branch's
  `source`/`nav` props merged clean in `Pattern.svelte`. Only the dist conflicted, and it
  was rebuilt from source. vitest 1057 passed, svelte-check 0 errors, the seven browser
  files 72 passed, `test_gui_dist.py` 16 passed, CI's lint steps clean (arm64 macOS,
  worktree venv `[dev]` plus playwright, node 24.22.1).

- **2026-11-24** — ghostshift runner wp-2243-a, second session; PR #1820. The Series
  workflow at `/next` now has a Results step. After a run, a person reads how many
  patterns converged, the largest walk gap and the largest step with their sizes in esds,
  one row per pattern, every refined value at the selected pattern, and the warnings. The
  five defects the 11-23 look found on Patterns and Run are fixed. One more was found and
  fixed here: typing coordinates quickly could lose one, and then the whole run lost its
  axis. Task 5 (the selected pattern on the Pattern graph) was not started.

  *Done.* Task 3b (the look's defects, listed in the task), task 4 (`seriesresults.ts`,
  the Results branch of `Series.svelte`). `/code-review high --fix` found seven issues;
  five fixes landed as their own commit: a refused PUT now reverts to the list an earlier
  PUT left on the server, every refused PUT says so, Results says a run is in progress
  instead of "Not run yet.", the value groups key on their path rather than their title,
  and the browser test fails with its rows rather than a ValueError. Declined: the one
  `selected` index shared by the three steps drifts when a pattern is removed after a
  run, since Results reads it against the list as the run left it. That linking is task
  5's. Also declined as speculative: a verify refit after both walks could leave the
  status naming the last pattern.

  *Measured* (arm64 macOS, worktree venv `[dev]` plus playwright, node 24.22.1, load
  average 42-48 from other sessions). vitest 1030 passed in 67 files (995 before task 3's
  merge, 1028 after this session's first two commits). svelte-check 0 errors in 500
  files. The Python files named in Acceptance plus `test_docs_consistency.py`: 329
  passed. GUI browser files (`test_gui_*_browser.py`, seven files): 68 passed and 1
  failed, the series test pinning the old ✓; after its update it passes alone. Not run:
  `test_compare_browser.py`, `test_html_browser.py`, `test_rxplot_browser.py`,
  `test_structure3d_browser.py`, `test_watch_browser.py`, which this branch does not
  reach, and the fast suite, since no Python source changed. Lint as CI runs it: ruff,
  ruff format, Vale (0 errors), skill caps, skill surface, audit delta, code references,
  rulebook limits all exit 0. `python -m tests.reader_output` exit 0, reader output
  unchanged. The probe (ten-pattern ramp, both walks, 0.8 s pause per fit) and its
  screenshots are in the runner's scratch: the status line read "second walk · 7 of 10"
  beside the Console's "(7/10)", all ten coordinates survived, no page errors.

  *Gotchas.* A page opened after the run shows ✓ in the second-walk column, since the
  record keeps no second-walk fits; `gui/series.py` could serve them once #1786 merges.
  `GET /api/series/curves` serves a member only after the run ends, and its `index` is
  the entry's position, which differs from the series index past a failed pattern: task
  5's "graphs follow the run" needs a server arm for a member mid-run. The tied cell
  edges (b and c under a cubic a) are listed as values of their own, because
  `trajectories` lists every path, not only the free ones.

  Next: Q1 above waits on the maintainer. Then task 5: Series reports its selection to
  the frame, Pattern takes a fetcher for a member's curves and a title with ‹ ›, and
  Series stays mounted across a workflow switch (the frame's convention for a panel
  holding state, as the model pane is). Then task 6, which also adds the Plot ticks and
  the summary rows' Plot buttons that task 4 left out.

- **2026-11-23** — ghostshift runner gui-r7, first session; PR #1794. The rebuilt page at
  `/next` now has a working Series workflow for its first and third steps. A person can load
  many pattern files at once, type a coordinate for each, sort by it, choose the walk order,
  and run the chain. The Run step shows each pattern's Rwp and where its fit started as the
  fits land, and a page opened after the run reads the same table off the record. First fit
  and Results are drawn in the strip and not built yet, so the strip says so. This PR is an
  early piece and can merge on green; the maintainer's look waits for the last PR (task 13).

  *Done.* Tasks 1-3. `gui/src/next/Series.svelte` holds both steps, `gui/src/next/seriesrun.ts`
  their pure helpers (the span, the order check, the fold of the run's events into a table,
  the record's merge). Tasks 2 and 3 landed as one commit because they share the component.
  `/code-review high --fix` found ten issues and seven fixes landed as their own commit: the
  record is no longer read mid-run or after a failed run, the Run table keeps the list and
  walk that ran, a run started elsewhere starts an empty table, a panel mounted mid-run
  replays the server's event buffer, and three smaller ones. Declined: a cold restart after a
  quarantined or skipped pattern reads "previous" until the record lands, because no event
  says it restarted cold (a stamp in `sequential._SeriesStream` would; that file is under
  Mike's #1786, so it waits); and the panel unmounting on a workflow switch is only covered
  by the replay, since keeping it mounted is a Frame layout change (task 5's question).
  One choice settled here: the progress gauge's fill is an accent wash
  (`color-mix` 70 % over `--line`), since `tests/test_gui_palette.py` refuses a solid accent
  fill and the rebuilt pages lay the accent over an area only as a wash.

  *Measured* (arm64 macOS, worktree venv `[dev]`, node 24.22.1). vitest 995 passed in 61
  files, two of them new (`Series.test.ts`, `seriesrun.test.ts`). svelte-check 0 errors.
  `tests/test_gui_*` python files named in Acceptance: 272 passed. Browser, local only:
  `tests/test_gui_series_browser.py` 1 passed (new), `tests/test_gui_layout_browser.py` with
  it 52 passed. Fast suite (`serial.py`, alone, playwright in the venv): 15358 passed, 438 skipped,
  32 xfailed; the one added test costs 7.29 s in that run, not marked `slow` because CI
  skips it (no playwright there) and the other `*_browser.py` files are unmarked too. Lint as CI runs it: ruff, ruff format on the tutorials,
  Vale (0 errors; its warnings are on manual lines this branch does not touch), skill caps,
  skill surface, audit delta, code references, rulebook limits all clean. Reader output
  unchanged. No rulebook edit; no heuristic the audit table covers (GUI only).

  *Gotchas.* `app.css` gives `.file` `display: inline-flex`, so a `td.file` stops being a
  cell; the file column's class is `fname`. `lib/help.test.ts` counts `title=` by finding the
  last `<` before it, so a `<` inside an attribute expression ahead of a title miscounts:
  derive the boolean first (`few`). A step button's `inner_text` carries a newline between
  its number and name.

  Next: task 4 (Results), then task 5 (the selected pattern, which decides whether Series
  stays mounted across a workflow switch), then Trends and Map (6, 7). Task 8's scrubber
  placement is drawn and brought to the maintainer before it is built.
