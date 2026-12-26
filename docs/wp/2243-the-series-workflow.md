# WP-2243 — the series workflow at `/next`: patterns, first fit, run, results, with Trends and Map

Milestone: gui-overhaul · Status: ✅ 2026-12-16 — the series workflow is built, and Yue called its screens finished (PR #2294)
Depends on: 2240 soft (the workflow frame R6 builds on); 2300 soft (what each pattern refines)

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
`src/rietx/viz/static/rxplot.mjs`. R7 reads what is on `main` and edits none of #1786's
hunks until it has merged. *Amended 2026-12-07:* tasks 7 and 10 add lines to
`gui/series.py` (the map route; the held setting and its groups), none touching #1786's
import line, its comment in the trace vocabulary or `trace()`, so a merge either way is
clean. Today's Series tab stays as it is until the swap deletes it.

### The rulings R7 rests on, restated

- **Series is a workflow, not a tab** (the maintainer, sixth review, 2026-11-07). A workflow
  keeps the window and shows its steps across the model panel (`gui/STYLE.md` § Layout and
  panels).
- **Round 12 closed with "looks great"** (2026-11-08), after four looks. All 38 of its settled
  calls stand, and the design below restates them. The tabs are named Trends and Map ("trends/
  map is good", 2026-11-08).
- **Most series fits do not refine zero** (2026-11-08): the full McCusker plan does not suit
  the later patterns, so Patterns offers what each later pattern refines, by group, with zero
  shift and profile held by default (round 12c calls 27 to 29). A series names that set
  with `rx.Declaration(held=...)` (WP-2300, closed 2026-12-05; series rule 1, accepted
  2026-11-16). *Superseded in part 2026-12-07:* calls 27 to 30 stayed open at round 12's
  close ("waiting on rietx main"), and on 2026-11-16 the maintainer kept the series
  call's default, which refines everything the plan frees ("keep today's default",
  `docs/milestones/series.md` § Ruled after the open). So every group starts ticked;
  holding zero shift and profile is the person's untick (§ Rulings, task 10).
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
   profile), every group ticked (calls 27 to 29; the default since the 2026-11-16 ruling,
   § Rulings). More settings, a disclosure,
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
a header quantity in `session.HEADER_COORDINATES` (today `temperature_k`) and names a
default axis "Temperature (K)": kind 1 on round 12's call 14 (accepted with the round,
2026-11-08). Since Q11 (2026-12-04) it is gated: it fills only where the staged files'
headers state more than one value, GSAS-II's exact test (tier 2, checked in its source),
and otherwise says why on the Patterns step. Withholding is kind 1, since a one-value axis
separates nothing. Filling on any difference has one named dissenter: a measured
temperature logged on an isothermal hold differs in its third decimal and fills. The value
lands in the typed column, so a person who disagrees retypes it, and Against puts the
pattern number back; no threshold. A filled value carries no mark of where it came from
(round 1's option C, not picked). A blank-pattern check is not built: any
"no signal" verdict needs a threshold nothing has measured (§ Open questions).

Task 10 adds no threshold and no default of its own. "Refined in each pattern" starts
with every group ticked, so a run passes no declaration: the series call's default, kept
by the maintainer on 2026-11-16, and the audit row `SequentialRefinement.fit:declare`
(tier `caller`) still holds, since no default path passes one. An unticked group is the
person's `Declaration(held=...)` (WP-2300), recorded in each pattern's
`SeriesEntry.held_values` and in the Console's call. Which groups are listed is a lookup,
tier 1: a group shows where the plan's stages free one of its refinable parameters
(`series.refined_groups`). A held glob the model has no parameter for (an unticked group
of a phase since deleted) is dropped by the run, kind 1, and named in the setup's
`held_unmatched`, so the Console's call is the call made.

## Rulings

- **The walk gap names its value, its phase by number (2026-12-16).** Yue asked what "Gap (esd)"
  is between, and called it "quite misleading" beside the two Rwp. It is no difference of the
  two: it is the largest gap between the walks' values of any one parameter. Offered naming the
  parameter, he said yes, asked what a very long phase name does, and then proposed: "number the
  phases in the refinement and then just use the number label in this column, like phase 1,
  cell C". Built: "Largest walk gap (esd)", its size and then "phase 1 cell.c".
  *Settled by Claude:* phases count from 1, as the Interactive step counts, so the Report's
  Texture and Strain lines now do too (they said "phase 0" for the first). A key under the table
  gives each number's name. One phase alone shows no number. The column moved past Started
  from, away from the two Rwp. The Text view and the dot-paths still count from 0.
- **The second look's two points (2026-12-16).** Yue in chat. On the heading: "2nd walk
  doesn't work because it doesn't mention rwp." On several patterns drawn together:
  "Shouldn't it always just use even spacings through the map color scale?" So the heading is
  "2nd Rwp (%)", and any number of patterns takes even steps through cividis, in series order.
  *Settled by Claude:* the end of the scale nearest the page's ground stays out, where a thin
  line would vanish. He also asked what First fit can start from besides the model. Nothing:
  it always starts from the project's working state. A row that can say one thing is the
  permanent explanation `gui/STYLE.md` rules out, so "Starts from" left that step. The tables'
  Started from varies and stays.
- **Finished (2026-12-16).** Asked whether the series screens are finished, with three smaller
  questions open on the review page, Yue answered "Yes, finished". *Read by Claude:* the three
  stay as built, which was each one's lean. The scan list is a dialog, a Map saved with no cut
  leaves out the side profile, and patterns drawn together have no offset.
- **Hundreds of patterns (2026-12-16).** Yue, shown a mockup of each: "Build both". A list of
  patterns with more of the step under it scrolls in its own box. The key of patterns drawn
  together becomes one colour bar, first name to last, once the names no longer fit.
- **The first look at the finished piece (2026-12-16).** Yue in chat, on the review page:
  "pattern order looks good. plot seems to show a doubled pattern though. I think the expected
  response would be if you click on a particular file name, it plots that one in the plot
  window. If you select more than one, it should plot those together in the fit window."
  On the Run table: "The second walk RWPs should be aligned in one column with the decimal
  point at the same position", and "Can we use a more concise heading than second rWP?" On
  First fit: "I'm not sure what starts from the model means." This supersedes Q1's ruling (b)
  (2026-12-01), which put the walk gap in the second walk's cell. Its note stands: the two Rwp
  sit side by side. Built as task 19. *Settled by Claude:* the modifiers are `gui/STYLE.md`'s
  (⌘ adds, Shift extends); several patterns draw observed counts alone, since a fit, a
  difference and ticks belong to one pattern; the words "starting model". (Its inks and its
  "2nd walk (%)" were replaced by the second look, above.) The missing offset is on the
  review page as a question.
- **Q12 (2026-12-16). What happens when one file holds several scans?** Raised by WP-2006
  (2026-12-07). Ruled by Yue in chat: "The list all ticked sounds good." The Patterns step
  lists the file's scans, every one ticked, and adds nothing until the person presses Add.
  Each ticked scan becomes a member, with its own temperature where the file records one. A
  confirmed list counts as naming the scans under Rule 1's ruling of 2026-11-21. The
  alternatives were the list with nothing ticked, adding every scan unasked, and refusing
  the file. Practice: GSAS-II 5.8.4 opens a "Dataset Selector" of checkboxes for a file of
  several banks (`GSASIIdataGUI.py:1200-1205`).
- **Q13 (2026-12-16). Five controls of today's Series tab that the new page lacks.** Ruled by
  Yue in chat: "Drop them all." Renaming a pattern, the ↑ ↓ reorder, the refit-mode select,
  the iteration and cold-ratio columns, and a member's own read-only history tree go at the
  swap. Grounds offered: a repeated file name is numbered by `unique_labels`; Sort by the
  coordinate reorders; the refit mode stays in Python; the First fit step shows its
  iterations. WP-2214's inventory rows 178, 181, 189 and 190 say so.
- **Q10, answered (2026-12-16). Saving the series with the project.** Ruled by Yue in chat:
  "save without curves", and on the grounds: "the computational cost of recomputing the codes
  is actually not that high and will save a lot of storage for the users." Its own work
  package, WP-2376, which the swap does not wait for.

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
- **Q9 (2026-12-02, task 12). An interactive HTML page for a series.** Deferred to its own
  WP, filed when a case needs it. `viz.write_html` takes one fit, so a series page is a
  new public function, and no program surveyed writes one. When that WP starts, the
  function's public name goes to Yue. Settled by Claude under Rule 5 *Direction* ("nothing
  is built before a case needs it"), 2026-12-03, at Yue's request to settle what can be
  settled. Follow-up: § Non-goals.
- **Q10 (2026-12-02, task 12). Saving the series with the project.** Deferred until
  WP-2300 names the declaration the series call takes, so the stored format is designed
  once. Whether to save it, and in what format, goes to Yue when that work starts, since it
  is a stored-format change. Today a GUI series lives in session memory (measured
  2026-12-03): after a run, a closed and reopened project stages no patterns and serves no
  series result (`NO_SERIES_RESULT`), and the run's only trace in the `.rex` directory is
  its telemetry record under `live/<run id>/`. Settled by Claude under Rule 5 *Direction*,
  2026-12-03, at Yue's request to settle what can be settled. Follow-up: § Non-goals.
- **Q5 (2026-12-02, task 6a). Which three inks does a shared Trends panel take?** The
  built trio was new colours held 0.13 OKLab (a perceptual colour distance) from every colour
  a page draws, which left only purples and magentas: light `#e7298a` `#0000aa` `#8833ff`,
  dark `#e7298a` `#0055ff` `#007700`. The other reading held them apart only from what a
  Trends panel draws, which allows colours the page already uses. His words (2026-12-03, in
  chat with the shift lead): "definitely not A. colors need to be consistent with our
  design style." Chosen: the page's own plot colours, the peak markers' blue
  (`--plot-peak`), the indexing candidate's green (`--plot-candidate`) and the peak fits'
  periwinkle (`--plot-peakfit`), after the observed points' ink. `--trend-1` to `--trend-3`
  are gone from `viz/theme.py`, and `test_gui_palette.py` now holds the four inks 0.13
  apart, each 0.13 from the panel's own marks and 3:1 on the page. Ruled by Yue
  2026-12-03. Pictures: `2243-screenshots/task8a/q5-*`.
- **Q6 (2026-12-02, task 6a). Is "point-to-point markers" a line joining the points?**
  Built as a Lines key in the walks' gutter, off by default, solid under the first walk and
  dashed under the second. His words (2026-12-03, in chat with the shift lead): "Yes, I
  meant lines between markers. A as built is okay. I'd prefer lines that didn't quite
  contact the markers, like they had a small gap." Applied: each segment now stops 3 px
  short of each marker's edge (`seriestrends.ts:gappedSegment`), and two markers closer
  than that stay unjoined. Ruled by Yue 2026-12-03. Pictures: `2243-screenshots/task8a/q6-*`.
- **Q8 (2026-12-02, task 11). Does the Series workflow offer setting the 2θ range and
  excluded regions?** They are the project's (`gui/CLAUDE.md` § Series: the protocol is
  quoted, never offered). Option B: quoted under More settings, with an "Edit in
  Refinement" link that opens the Refinement workflow, where the Pattern graph's View menu
  sets both. His words (2026-12-03, in chat with the shift lead): "Let's do B." Built that
  way the same day. Ruled by Yue 2026-12-03. Pictures: `2243-screenshots/task8a/q78-*`.
- **Task 8a (2026-12-03 review page). Which strip goes under the Pattern, Trends and Map
  graphs?** Three variants were drawn: Tracks (the coordinate, failure marks and findings in
  three lanes), Chart (Rwp in place of the coordinate) and Cells (one shaded cell per
  pattern). His words (2026-12-04, on the review page
  `2243-screenshots/task8a/README.md`): "I think we do need to have a plot of the independent
  variable I guess most commonly that would be something like temperature but also voltage,
  for example, in a battery cycling experiment. Pressure, the plot could be extremely dense
  for highly resolved data. So we should consider that. Probably we'll need the ability to
  switch between the dependent variable and RWP. Let's remember this is a summary and there
  should be a way to expand it. So you can, view all of the different reporting metrics."
  Read as: the strip keeps a lane plotting the series coordinate, as Tracks does; that lane
  can switch to the plotted refined quantity or to Rwp; the strip expands to show every
  per-pattern reporting metric; and it stays legible on a series of thousands of patterns.
  He also asked what "findings" are. Not yet a pick: the redesign is drawn as variants on
  the refreshed review page, and nothing of the strip ships until he picks (task 8).
- **Task 8a, round 2 (2026-12-04 review page). Strip A or B?** A opened its lanes in place
  and pushed the graph up; B keeps one lead lane and a rug of warnings under the graph and
  opens the other lanes in a drawer over the bottom of the graph. His words (2026-12-04, to
  the shift lead): "I like B for 2002." Chosen: **B**, built in task 8. Two calls on the same
  page were **settled by Claude**: the count of a fit's problems is labelled "Warnings" and
  counts the warning and error levels, under convention (the Results table's Warnings column
  counts exactly those, `seriesresults.ts:warningsOf`); a blank frame still gets no verdict,
  under Rule 1 (no measured threshold says what a blank frame is; Q7 below). The switch
  between coordinate and pattern number stays on Trends as built; its move to the strip's
  axis waits on Yue.
- **Task 8a, round 3 (2026-12-04 review page). Two calls.** His words (2026-12-04, to the
  shift lead): "2002: 1. shrink. 2. your call." (1) **Lines on a long series (Q6's gap).**
  The 3 px gap dropped a segment wherever two markers sat closer than their gaps, so past
  about 85 patterns a flat stretch drew no line. Chosen: **shrink**. The gap is now the
  smaller of 3 px and a third of the room between the markers' edges, and a segment drops
  only where the markers touch (`seriestrends.ts:gappedSegment`). At 200 patterns that
  draws 397 of 398 segments, against 176. (2) **The home of the switch between coordinate
  and pattern number.** Delegated by Yue; **settled by Claude under Yue's delegation
  (2026-12-04, "your call"), on the review page's lean**: the switch moves to the strip's
  axis, a menu on its label, so every series graph shares one control where all of them
  sit. The alternative was keeping it on Trends' title line, where the Map and the strip
  followed a control on another tab.
- **Task 10 (2026-12-07). Which groups start unticked under "Refined in each pattern"?**
  Round 12's call 28 (2026-11-08, settled by Claude, reversible) proposed the zero shift
  and the profile, after Yue's "most series fits don't refine zero etc". Round 12 closed
  with calls 27 to 30 open, waiting on rietx main. On 2026-11-16 Yue kept the series call's
  default ("keep today's default"): it refines on every pattern what the plan frees, and
  a held instrument is a preset the caller opts into; holding the instrument at the first
  pattern's fitted values was measured to fail with confident esds (WP-2081). Chosen:
  **every group ticked**, so the GUI's default run is the library's. **Settled by Claude
  under the 2026-11-16 ruling**, after the generality judge found the first build (zero
  shift and profile unticked) contradicted it. The alternative was call 28's two unticked
  rows. Pictures: `2243-screenshots/gui-10-refined-*`.
- **Task 10's two affordances (2026-12-09). Ruled by Yue on the review page: "no row", "no
  tooltip".** A group the plan never frees has no row, and the "Refined in each pattern"
  heading has no tooltip. Both are as built. PR #2064 merged on them.
- **Q11 (2026-12-02, task 11). Does a header temperature fill the coordinate when it barely
  varies?** His words (2026-12-04, on the same review page): "the baseline machinery
  shouldn't just be temperature, it should be robust to a range of different parameters.
  There should be the option to switch between the dependent parameter and just pattern by
  index viewing. Think about the user experience." Applied: the coordinate is any quantity
  under the name and unit typed in the Axis box; the header fill reads a table of header
  quantities (`session.HEADER_COORDINATES`) rather than a key spelled at the call site; a
  column of values pasted into one coordinate cell fills the rows below it; and Against,
  the switch between the coordinate and the pattern number, is one choice the frame holds
  for Trends and Map alike. The default among A, B and C was **settled by Claude under
  GSAS-II practice (B)**: a header value fills the coordinate only where the staged files'
  headers differ (`GSASIIseqGUI.py:GetSampleParms`, 5.8.4), and the Patterns step then says
  why the axis stayed the pattern number. The switch makes the default reversible: a
  jittering header still fills, as in A, and Against puts the pattern number back.

- **Q7 (task 11). A pattern with no signal.** *Settled by Claude, 2026-12-12, under
  DESIGN-RULES Rule 1's third kind (a blank frame may be the experiment's result or a beam
  dump, facts outside the pattern) and the 2026-11-16 trigger on thresholded verdicts;
  checked blind, agreed.* No blank-frame verdict; the Map is the check. The no-usable-channel
  line built 2026-12-03 stays. Alternatives: a thresholded verdict; a total-counts column
  per member (a table-layout change, to Yue if anyone asks).
  The question as it was asked: a blank frame (background only) needs a threshold nothing
  has measured, so no verdict on one is built. Before any fit, the Map draws such a frame at
  the bottom of its colour key. Measured 2026-12-03 (a three-pattern ramp, the middle member
  altered, run through the GUI's routes): a member with **no channel the fit can use** fails
  on every rung the chain tries, and the run reports it only after it ends, as
  `SERIES_PATTERN_FAILED` naming the pattern. A member read wholly outside the project's 2θ
  range fails as "fewer than 10 points remain in the fit range". A member reading zero
  counts then failed as a bare `ZeroDivisionError`. Since WP-2334 (`require_counts`,
  `ce87f3680`, 2026-12-04) the fit refuses it before any solve, saying every count is zero.
  A file whose esd column is all zero is no such member: the reader drops the column and
  the fit runs under Poisson weights. Built for that narrow case, as a defect fix (Rule 4:
  refuse or name before any work), a warning line under the Patterns table: "Nothing to fit
  in #2: fewer than 10 usable channels in the fitted 2θ range", or "…: every count in the
  fitted 2θ range is zero". Which channels count is `project.fitted_mask`, with no
  threshold.

## Open questions for the maintainer

Q4 is ruled (§ Rulings). Seven opened 2026-12-02, each built in its plainest form where it
could be. Pictures: `docs/wp/2243-screenshots/gui-5-*` to `gui-9-*`. On 2026-12-03 Yue
asked Claude to settle what it could: Q9 and Q10 are settled, and Yue ruled Q5, Q6 and Q8
the same day (§ Rulings). Q11 was answered on 2026-12-04 (§ Rulings). Q7 was settled on
2026-12-12 (§ Rulings), so none is open. Task 8a's second round is ruled B, and its third round's two calls (Q6's gap on
a long series, the switch's home) are ruled and settled (§ Rulings).


## Non-goals

- WP-1317's external annotations (a typed transition temperature, a beam dump), deferred by
  the milestone until a series is saved with the project.
- A joint fit of the patterns (`multi.py`, series rule 2's second call), and a series started
  from a joint fit's result (WP-2103).
- An interactive HTML page for a series (Q9, § Rulings): its own WP when a case needs it,
  its public name to Yue.
- Saving the series with the project (Q10, § Rulings): WP-2376.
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
  A Lines key in the walks' gutter, off by default, joins each walk's points (solid first
  walk, dashed second), each segment stopping 3 px short of both markers (Q6's ruling),
  the gap shrinking to a third of the room where markers crowd (round 3's ruling).
  The inks were redrawn 2026-12-03 on Q5's ruling (§ Rulings): the
  page's own `--plot-peak`, `--plot-candidate` and `--plot-peakfit` follow the observed
  points' ink in a shared panel.
- [x] 7. The Map graph tab, with a route serving every member's observed counts and
  difference on one grid: Map and Waterfall, Observed and Difference, cuts and the two
  profiles, the averaging bar, the row window, area averaging, Flip and the colour key; drawn
  from the observed counts before a run too (pre-visualisation).
- [x] 7a. Map and Pattern sharing one 2θ zoom (§ The design, Map). Task 7 left it to
  task 5 because it moves Pattern, and task 5 merged first without it.
- [x] 8. The scrubber's nine features (S1 to S9) placed in the new design: drawn on real
  pages and brought to the maintainer, since round 12 predates them and neither the workshop
  nor `gui/STYLE.md` places them; then built as ruled. Placement ruled 2026-12-01: A, a
  strip under the graphs (§ Rulings). Built 2026-12-04 as variant B (`SeriesStrip.svelte`,
  `seriesstrip.ts`): the lead lane with its coordinate / plotted value / Rwp menu and the
  flags drawn through it (S1, S2), the warnings rug (S3), each value lane's largest step
  hatched (S4), drag, click and the slider's keys moving the selection (S5, S6, S9), the
  status-bar readout (S7), the drawer with every per-pattern number and the flags' key
  (S8); dense series per pixel column.
- [x] 8a. Workshop the scrubber strip's exact visualisation with the maintainer before it is
  built, from his note: "we should workshop the exact visualisation more." Two rounds;
  ruled B on 2026-12-04 (§ Rulings).
- [x] 9. The First fit step, with the verb that fits the walk's first pattern alone under the
  project's plan and starts the series from its result; Open in Refinement.
- [x] 10. Refined in each pattern, once WP-2300 names the declaration the series call takes.
  Built 2026-12-07 on `rx.Declaration` (WP-2300, closed 12-05). The Patterns step lists one
  tick per group, as the prototype draws it: each phase's scale and cell, the background,
  the zero shift and the profile, with the group's members beside it ("3 terms",
  "u v w x y"). A group is listed only where the plan frees one of its refinable
  parameters (`series.refined_groups`), so a tick always changes what a run does. The
  groups start ticked (§ Rulings, task 10). The unticked groups travel as
  `settings.held` on `PUT /api/series`, checked by `Declaration`'s own validator, and the
  run passes them as `declare=Declaration(held=...)`. A parameter in no group (atoms,
  displacement parameters, the specimen's broadening) is refined on each pattern as the
  plan frees it, the series call's default. The Series ? box's Patterns item says what an
  untick does; the heading carries no tooltip. Pictures: `2243-screenshots/gui-10-refined-*`.
  Known and not generalised: the held globs name phases by place, and survive a model
  edit, so deleting phase 0 while phase 1's cell is unticked leaves the old phase 1, now
  phase 0, held. No case has asked for a reset on a change of phases.
- [x] 11. Loading and cleaning: a check before the run that the members agree on wavelength,
  range and step; a pattern with no signal found before it is fitted; the project's 2θ range
  and excluded regions quoted for the whole series, with a link to where they are edited
  (`gui/CLAUDE.md` § Series: the protocol is quoted, never offered); the coordinate from
  file headers where the reader has it.
  The step check also decides the Map on mixed steps: a coarser member fills every k-th
  cell of the finest grid, and a map zoomed past its step draws the cells between as gaps.
  Built 2026-12-02: the agreement check (a warning line per disagreeing fact under the
  Patterns table, the odd files by their number, the 2θ every member covers); the header
  coordinate on a newly staged file; the project's 2θ range and excluded regions quoted
  under More settings; the Map's mixed steps, which already drew as asked and are now
  pinned by `seriesmap.test.ts`. Built 2026-12-03: a member with nothing the fit can use
  (no channel left in the fitted 2θ range, or every count there zero) is named on its own
  warning line (`_series_agreement`'s `unusable`, Q7); an "Edit in Refinement" link under
  the quoted range and regions (Q8, ruled B). Built 2026-12-04, on Q11's answer (§ Rulings):
  the header fill under GSAS-II's test with a line saying when it was withheld, a table of
  header quantities, a column pasted into the coordinate cells, a multi-word axis name kept
  whole ("Sort by Applied load"), and Against shared by Trends and Map. Q7's blank frame:
  settled 2026-12-12, no verdict; the Map is the check (§ Rulings).
- [x] 12. Output: Save table… (`SeriesResult.to_table`), an interactive page for a series,
  and saving the series with the project (a stored-format change, to the maintainer first).
  Built 2026-12-02: Save table…, a ghost button in the Results step's foot that opens the
  File menu's Export dialog for a new kind `series_table` (`series.csv`, written by
  `SeriesResult.write_csv`; gated on a completed series by `_EXPORT_SERIES`). The
  interactive page and saving the series with the project are deferred (§ Rulings, Q9 and
  Q10; § Non-goals).
- [x] 13. Browser passes over the four steps and both graphs by real clicks; screenshots at
  1440 × 900, light and dark, under `docs/wp/2243-screenshots/`, beside the prototype's in the
  runner's scratch, with an inventory of where each of today's Series features lives. The
  last PR waits on the maintainer's look.
  Measure the Map's hover on a large series: each pointer move redraws the whole raster.
  Done 2026-12-02: `gui-5-*` to `gui-9-*` (README there). Hover: `hover` is a dependency of
  the Map's draw effect (`SeriesMap.svelte`), so each move repaints the raster and rescans
  the colour scale. Median over 30 moves: 48 patterns × 4 200 points, 8.5 ms (14.2 ms at
  2× pixels), inside one 60 Hz frame; 200 patterns, 26-40 ms, about two frames a move.
- [x] 14. A file of several scans, on Q12's ruling: Add files… lists its scans, all ticked,
  and Add makes each ticked scan a member with its own label and recorded temperature.
- [x] 15. The temperature an APS 11-BM file states (`# Temp (K) = 6.778`) reaches
  `metadata["temperature_k"]` from both readers that open its files (`gsas.py`, `xy.py`), so
  the Patterns step fills the coordinate. The prototype drew it filled; the build showed it
  empty on the prototype's own ramp.
- [x] 16. Save image… and Copy image on a right-click of Trends and of Map, as the Pattern and
  Structure graphs have (inventory row 185).
- [x] 17. Four display faults found beside the prototype: the Map's Show all clipped 2 px past
  its pane at 1440 px; R_Bragg printed as a fraction beside an Rwp in percent; a coordinate
  printed without its unit in the summary, the headings and the graph titles; and the second
  walk's Rwp shown as ✓ on a page opened after the run, though the answer carries it
  (`SeriesResult.backward`).
- [x] 18. The review page rebuilt on the CuCr₂O₄ ramp, the prototype's own data: four steps,
  Trends, Map and the scan list, light and dark. The maintainer's look closes the piece.
- [x] 19. The first look's changes (§ Rulings): the observed markers fill each pixel column;
  several selected patterns draw together; the Run table's columns; First fit's words, each
  phase's method where they differ.
- [x] 20. A series of hundreds (§ Rulings): the list in its own box, the colour-bar key, one read
  of each file, a run that waits for the last edit, the fitted row kept in sight.
- [x] Skill: none. The skill drives the Python API, and this piece changes only the GUI.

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

### 2026-12-26 — after the close: a stopped series names the patterns it left

A series stopped part way now says which patterns have no fit. The message of
`SEQUENTIAL_CANCELLED` gives the first and the last by number and name, and a chain walks in order,
so the two ends name all of them. Done on branch `leftovers-1226`, by a ghostshift runner.

*Reproduced.* A stopped series gave a count and no name, on the result and in its table.
The Series tab was right already: it knows its own list, and shows `not fitted`. The count was wrong
in two cases. A pattern that had failed was left out of "after 24 of 40" and called never started,
and a chain asked to run backward was called forward.

*Under `on_error="raise"`* there is no result to complete. The exception carries the failed pattern
(`series_failed.index`), and the ones after it were not reached.

*Settled by Claude, on a blind check's fallback.* The names are in the message and `where` stays empty.
The check preferred every name in `where`, if the printed line could be bounded cheaply. It cannot:
`schemas.results._one_line` prints `where` whole for every code, so a 500-pattern ramp stopped at 25
would print 475 names, and a cap would change the line of every other code. A backward stop would also have
marked a good point on the GUI's trace.

*Left, for the maintainer.* The saved table still ends at the stop. A row for an unreached pattern needs its
name and coordinate on the result, and that is a new stored field. Not taken: a row read back out of the
diagnostic's text, which has no coordinate.

*Gates:* in WP-2115's entry of the same day.

### 2026-12-25 — after the close: a failed pattern, the saved table and the second walk

A series run both ways, or holding a file that will not fit, now says so everywhere it is
shown. A pattern that failed reads `failed` and gives its reason. The saved table holds the
weight fractions and a row for every pattern tried. `Trends` rings the second walk on every
panel, so a fraction of 11 % in one walk and 0 % in the other can be seen.

*Done, on branch `series-tab-1225`.* Three faults that a session driving the GUI had found.
(1) `seriesresults.ts:failureLines` gives the stored exception where the row's warnings are;
the summary, the Run table, the graph's title and the Map take the same word. (2)
`gui/series.py:shown_paths` is the one list of what the Results step plots, and
`Save table…` passes it to `write_csv`. `to_table` gives a failed pattern a row, placed by the
new `SeriesFailure.x`. (3) `trajectories` pairs the walks by pattern, for derived curves too,
where it dropped a walk whose length differed; Rwp and GoF come from the second walk's entries.

*Settled by Claude, each on the pick of a blind check.*
- Every recorded second walk is ringed (round 12, call 4, which makes no exception). The old
  reason, that a residual has no σ, bears on the gap's size and never on the value.
- A panel whose values have no esd takes no caption (`gui/CLAUDE.md` § Series: the
  disagreement is the record's number). The other choice was the largest difference in the panel's unit.
- `direction_gaps` has rows for the weight fractions, so the page and an agent read one number.
  Where the two fits left different phases out of the sum the gap has no size. The other choice
  was to compute it in the GUI's server.
- `to_table` itself gives the failed row, for every caller (Rule 5, *Convention*: a silent
  omission is a convention found wrong). The other choices were a keyword, or the GUI alone.

*Left.* A pattern that a stopped run never reached is in no list of `SeriesResult`, so the table
has no row for it. A moment's curve (`magnetic.<site>`) is not plotted by the Results step, so
it is in neither the table nor the gaps.

### 2026-12-16 (3rd session) — closed: Yue calls the screens finished (PR #2294)

A person can now load a series, fit its first pattern, run it both ways and read its trends at
`/next`, with three patterns or with hundreds. Yue looked at the screens and called them
finished, so the rebuild has every workflow it planned except the swap of the new page for the old.

*Done.* Task 20 (the entry below has the details). CI passed on `e4b050d97`: lint, the GUI
checks, the fast selection on Python 3.11 and 3.14, and the jax job. 747 GUI, browser, reader
and docs tests passed here, 2 skipped (`[dev]` plus playwright, macOS arm64). The full selection
did not run, since nothing here moves a fitted number.

*Left out, from round 12's flagged list:* a walk cannot start mid-series (call 18), and Trends
cannot plot one refined value against another (call 21). Nobody has asked for either since, so
neither is filed. The manual's GUI chapters and their screenshots belong to the swap.

*Next:* the maintainer merges #2294 by squash. Then
[WP-2376](2376-a-series-saved-with-its-project.md), a series saved with its project.

### 2026-12-16 (2nd session) — the first look answered: patterns drawn together, the Run table (PR #2294)

Yue looked at the finished piece and asked for four changes, all built. A noisy pattern no
longer looks like two. Selecting several files draws them on one graph, so a peak's shift along
a ramp can be read before any fit. The Run table's numbers line up, each in its own column. The
First fit step names each phase's method where the phases differ.

*Done.* Task 19. `thinMarkers` in both chart modules painted each pixel column's lowest and
highest point (WP-1461), so a dense background had a hollow middle; it now paints one marker per
occupied marker-sized cell between them. `seriespattern.ts:picked` is the selection rule and
`together.ts` the payload, inks and table; `PatternChart.setTogether` draws the lines as a layer.
`seriesrun.ts:pointPads` aligns a column whose numbers have different decimals. `first_fit`
carries each phase's `intensities`, and `modelText` names the methods where they differ. Driven
on three patterns of the ramp with CuO as a Pawley phase beside CuCr₂O₄ by Rietveld: the first
fit and the series ran, 3 of 3 converged. No
control sets a phase's method in the GUI; that is WP-2321's, with his question under its
`### Inherited`. The Map before a run needed nothing.

*Pictures left the branch, the same day.* Yue ruled that no more screenshots enter the repository
(WP-2377). This branch's pictures came out again, so `2243-screenshots/` is as main had it. The
finished piece's review page is pinned at [55792391d](https://github.com/yue-here/rietx/blob/55792391d/docs/wp/2243-screenshots/README.md),
its `record/` folder with it. The branch's history still holds the PNGs, so the PR is merged by
squash.

*A series of 300, the same day.* Yue asked what happens to the phase key under a long table, and
how the screen takes hundreds of patterns. Driven with 300 simulated LaB6 files (4200 points
each), both walks: 600 fits in 117 s, 300 of 300 converged. Trends, the Map and the strip hold.
Four faults, fixed. (1) The key scrolled away; it is pinned to the pane's foot. (2) Run series,
pressed while the list was still on its way to the server, ran the list before it: refused here
with "0 staged", and after a change of setting it would have run the old one without a word.
Both run buttons now wait for the last PUT (`Series.svelte:landed`). (3) Each file was read three
times, so the server took 19 s to accept 300 after 6 s of uploads. It is read once
(`imports.read_upload`): 0.4 s. (4) The row being fitted left the pane; it is followed, unless
the person has scrolled away. The merge of patterns drawn together was one pass over every line
per point, and is pairwise now.

*Both open layouts built, the same day.* Yue, shown mockups of each: "Build both". (1) In Patterns
and Results the list scrolls in its own box, 42 % of the pane's height, so the walk's settings and
the values to plot stay in sight (`Series.svelte`'s `.list`). Its share is fixed, so opening More
settings moves nothing. ‹ › and ↑ ↓ scroll the box and never the step. The Run table keeps the
whole pane, since only the pinned phase key follows it. (2) Patterns drawn together are named
while their names fit down the plot (28 at 1440 × 900). Past that the key is one colour bar between
the first name and the last (`Pattern.svelte:keyBar`). It has no switches, so it draws every
pattern, one hidden by its name included.
Drawing 300 together fell from 14.8 s to 1.4 s: a staged pattern's graph, the first fit and the run
read each file again, and take the one read now (`read_members`'s `read`). The quicker server also
showed that the Run step offered See results before the run's record was read; it waits now.
Pictures went to Yue in the session, not to the repository (WP-2377).

*Third look, the same day.* The gap column names its value (§ Rulings). Results had an older
fault the long-name test found: a long phase name pushed every value out of the pane. Headings
and names there are cut now, with the whole name on hover. The browser test puts two names of
over 200 characters on the record and holds both steps to their pane's width at 1440 px.

*The second look, the same day.* The heading became "2nd Rwp (%)", every count of patterns takes
the Map's colours, and "Starts from" left the First fit step (§ Rulings). The browser test of
the lines' inks had passed on axis text of the same black; it now looks at each line alone.

*Found by driving it.* A zoom was lost on a change to a pattern with other 2θ points: uPlot
applies `setData`'s reset in the next microtask, over a range set in the same one. The reader's
view is now kept through `setCurves`. This predates the change, for any series of unequal grids.

*Measured* (this worktree's `[dev]` venv plus playwright, macOS arm64, load average about 10).
A redraw at 1300 × 700 px with 132 992 points, old then new: 17 and 17 ms at one device pixel
per CSS pixel; at two, 17 and 17 ms for the shared module and 34 and 46 ms for `/next`'s.
The share of a noisy band that is inked: under 0.04 before, over 0.5 now, the new test's bar.
vitest 1214 passed (six added), svelte-check clean; `tests/test_gui_series_browser.py` 11 passed
(one added); the other browser files, the GUI server, dist, manual, palette and docs tests 465
passed (two cases added to `test_rxplot_browser.py`). The fast and full selections did not run
here. CI runs the fast one, and nothing here moves a fitted number.

*Lint.* CI failed twice on `tests.rulebook_limits`: `src/rietx/io/CLAUDE.md` 15 bytes over its
budget, then `gui/CLAUDE.md` 8 bytes over. Both lines are shorter now, and the check passes
locally. Run it before a push that edits a rulebook: pytest does not include it.

*Next:* Yue's look at the pinned review page. A yes closes the piece
as the entry below says.

### 2026-12-16 — every task built: the scan list, header temperatures, saved pictures (PR #2294)

The series workflow at `/next` is built. A file holding several scans now lists them, all
ticked, so it joins a series without being split first. An APS 11-BM file brings its own
temperature, so the ramp the prototype draws needs no typing. Trends and Map save or copy
their picture. Yue ruled that a saved series keeps no curves, and that became
[WP-2376](2376-a-series-saved-with-its-project.md). What is left here is Yue's look.

*Done.* Tasks 14 to 18. `Scans.svelte` and `seriesscans.ts` (14); `base.stated_temperature`
for `gsas.py` and `xy.py` (15); `graphimage.ts`, with `paint` split from `draw` in both graphs
(16); the four display faults and their siblings, the First fit heading and R_F (17);
`2243-screenshots/README.md` on the CuCr₂O₄ ramp, with the earlier pictures in `record/` where
the rulings cite them (18). Tasks 14, 16 and 17 share one commit because their edits share
`Series.svelte`. Inventory rows 178, 181, 189 and 190 of WP-2214 follow Q13.

*Measured* (this worktree's `[dev]` venv plus playwright 1.65.3, macOS arm64). The 17-pattern
ramp, both walks: 34 fits, all converged, largest walk gap 5.8 esd (cell.c at 46.97 K), largest
step 19.5 esd (cell.a, 134.02 to 145.47 K), the prototype's numbers. Recomputing one pattern's
curves by `refine.replay`: 0.10 s against 2.9 s to fit it, over 3 patterns, Rwp identical. The
curves are 0.9 MB of JSON a pattern and the numerical answer 0.026 MB. WP-2376 holds both.
From 122.73 K up the ramp's b and c esds are about 0.029 Å against 0.0009 Å below, because the
`Fddd` model is fitted where b = c, so Trends' esd bars run off that panel.
Tests, on current main merged in (`23130f555`), with another session's suite running beside
them: fast selection 18861 passed, 558 skipped, 31 xfailed in 18:42, browser files included;
`tests/*_browser.py` and `test_gui_dist.py` again serially, 233 passed; vitest 1208 passed;
svelte-check clean. Five test functions were added (12 cases), none skipped. The slowest is the
scan-list browser test at 2.4 s. No count was taken before the change, so the +12 is not
checked against a total. The full selection did not run: nothing here moves a fitted number.

*Settled by Claude, checked blind by `decision-check`:* the 11-BM header temperature is read
(GSAS-II reads the same line); the second walk's Rwp comes from the record; both graphs take
the image menu; a coordinate prints as typed with its axis's unit; the series HTML page stays
out (`milestones/gui-overhaul.md`). A second
blind check agreed on four more: a scan's member is named `<file> scan N`; the list is a
dialog; cancelling one file keeps the others; a saved Map with no cut set leaves the side
profile out. It sent the dialog and the saved Map to Yue's look, so the review page asks both.

*Review.* `/code-review high --fix` found one nit and changed nothing: a zip member's File cell
shows its series label, so a repeated name reads `x_1`. Declined, since the Run table names the
pattern the same way. No rulebook gained a rule; `src/rietx/io/CLAUDE.md`'s temperature rule
names one more case. No lanes: every item was kept, at 180K to 225K of context.

*Gotchas.* The page counts scans from 1, as its other scan picker does (`lib/wizard.ts`), and
`scan=` counts from 0. `SeriesResult.backward` is a whole series, so a reader of the second walk needs
no inference from trajectories. `merged` puts the walk it merges first, so the second walk is
merged before the first. The dist is left out of these commits (`GUI_DIST_PUBLISH`), and a local
browser test needs `npm --prefix gui run build` first.

*Next:* Yue looks at `2243-screenshots/README.md` (three questions). A yes closes this piece: ✅, the
`Priority:` line out, the narrative to the milestone. Then WP-2376, which the swap does not
wait on.

### 2026-12-12 — Q7 settled: no blank-frame verdict, the Map is the check (PR #2203)

The last open question of task 11 is settled, so task 11 is done. The series workflow will not
judge whether a pattern is blank: a frame with no peaks may be the experiment's result or a beam
dump, and only facts outside the pattern say which. The colour map already shows such a frame
before any fit, and the narrow warning for a member with nothing the fit can use stays. The
record also corrects a stale claim: a member reading only zero counts no longer fails as a bare
division by zero, since WP-2334 refuses it before the fit with a named message.

*Done.* Q7 moved from § Open questions to § Rulings with its grounds and alternatives. Task 11
ticked. The stale `ZeroDivisionError` text corrected in Q7 and noted in the 2026-12-03 entry,
and the same correction made in `GuiSession._series_agreement`'s docstring (docstring only;
the module's syntax tree is unchanged apart from it). Recorded by a ghostshift runner from the
shift's decision funnel of 2026-12-12.

*Next.* The whole-piece review beside the prototype (§ Acceptance), which is the maintainer's
look. The several-scans design in § Inherited can go before or after.

### 2026-12-11 — a repair: task 10's review page, ruling and merge recorded

Task 10 is done and merged. PR #2064 merged on 2026-12-09. Yue ruled its two
affordances on the review page the same day, both as built: a group the plan
never frees has no row, and the "Refined in each pattern" heading has no
tooltip (§ Rulings). No handover entry recorded either step, so the
session-start scan flagged the WP. The ruling and the status line were written
on 2026-12-09 inside a merge of main into WP-2006's branch (`cda8ef5ab`), which
PR #2066 landed. The review page itself was rebuilt on 2026-12-08, reconstructed
in the entry below. This repair changed only this file and the index
(ghostshift runner, close-only batch, PR #2179).

*Open.* Task 11 waits on Q7 alone (§ Open questions): what counts as a pattern
with no signal. Its lean is unchanged: no verdict on a blank frame, and the Map
is the check. It is the maintainer's question. One item also waits in
§ Inherited, from WP-2006 (2026-12-07): a file of several scans is refused as a
series member, so an in-situ run stored as one file of N scans cannot yet become
a series. A per-member scan picker, or one file expanding to N members, is this
WP's to design.

*Next.* The maintainer's answer to Q7, then task 11 closes on it. Then the
whole-piece review beside the prototype (§ Acceptance). The several-scans
design can go before or after; nothing else waits on it.

### 2026-12-08 — the review page asks task 10's two questions (reconstructed post hoc)

Reconstructed from the commit's stat and message, and dated by it.
`44123a3c9` (23:35 UTC) changed `docs/wp/2243-screenshots/README.md` and
`docs/wp/2243-screenshots/task8a/README.md` alone (109 lines added and 34
removed between them). Its message says the page had named its pictures as
backtick globs and drawn none. It now opens with a "What to decide" section
holding task 10's two questions: whether a group the plan never frees has no
row or a disabled one, and whether the heading keeps no tooltip. Each light
picture sits under the item it shows, with the dark theme in a fold. It follows
`29d58e0ec` of the same evening, which made every screenshots README a page that
embeds its pictures. No code changed.

### 2026-12-07 — task 10 built: Refined in each pattern, every group ticked (PR #2064)

A person can now choose, on the Patterns step, which groups each pattern of a series
refines: each phase's scale and cell, the background, the zero shift and the profile. An
unticked group is held on every pattern at the value the series starts from, through the
library's `rx.Declaration(held=...)`. Every group starts ticked, so a default GUI series
runs exactly as the library's does. The first build left the zero shift and the profile
unticked, as round 12 drew them, and the generality judge found that contradicted Yue's
later ruling of 2026-11-16 (§ Rulings, task 10). Task 11 stays open on Q7 alone.

*Done.* `series.py`: `DEFAULTS["held"]`, `REFINED_GROUPS`, `refined_groups`, the held
check in `check_settings` (in `Declaration`'s own words). `session.py`: the setup serves
`refined` and `held_unmatched`; `PUT /api/series` takes `held`; the run passes
`declare=Declaration(held=...)`, or nothing when nothing is held (`_series_held`).
`Series.svelte`: the table under Walk, a row click ticking as the box does, and the
Console's call naming the declaration. The Series ? box's Patterns item says what an
untick does. Screens `gui-10-refined-*` (README section "Task 10"). § Inherited pruned
(three of four items done or merged). The #1786 note in § Context amended.

*Measured.* Gates on arm64 macOS, worktree venv `[dev]` plus playwright 1.65.3, Python 3.12.10, node 24.22.1. Fast selection through the suite lock, on this branch merged with `origin/main` at `1064e5a52`: 17500 passed, 485 skipped, 31 xfailed (726 s). The three added server tests cost 1.17 s together (local junit). The Series ? box's text changed after that run, which vitest covers. On the final tree: vitest 1180 passed in 77 files; svelte-check 0 errors over 519 files; `test_gui_series_browser.py` and `test_gui_layout_browser.py` 73 passed; `test_docs_consistency.py` passed; CI's lint steps, Vale included, exit 0; `tests.reader_output` unchanged. The count check against main was not run: main moved 13 commits under the branch, so its own count is not this one's.

*Code review* (`/code-review high --fix`, five findings, four taken). A second tick
while the first PUT was on the wire lost the first; a refused PUT left the box showing
the asked state; a wider held glob read as ticked; pydantic's wrapper reached the
person. The fifth, the Console showing a glob the run drops, was declined by the review
and then fixed on the generality judge's same finding (`held_unmatched`).

*Generality* (judge's sections, unedited in substance, summarised by verdict).
`DEFAULTS["held"] = [zero shift, profile]`: **fails**. A later maintainer ruling
(2026-11-16, "keep today's default", `docs/milestones/series.md` § Ruled after the open)
keeps the series default at refine-all and makes a held instrument opt-in; call 28 was
"settled by Claude, reversible" and still open at round 12's close; the `fit:declare`
audit row (tier `caller`) says no default path passes a declaration. Author's answer:
taken, the default is now `[]` and the run passes no declaration (`713dd188d`).
`REFINED_GROUPS`/`refined_groups`: **holds** (tier 1, a lookup; a hidden group is never
freed on any rung). Dropping an unmatched held glob: **weak**, silent where Rule 4 asks
for a word, and the Console's call disagreed with the run. Author's answer: taken, the
setup names it (`held_unmatched`) and the Console's call leaves it out.

*Blind check* (`decision-check`, six calls, without the author's picks). It agreed on
four, settled: every group ticked (the 2026-11-16 ruling); a parameter in no group refines
as the plan frees it (series rule 1); an unmatched glob dropped and named; editing
`gui/series.py` outside #1786's hunks, with the Context sentence amended. Two it routes
to Yue's whole-screen review, as affordances: rows the plan never frees are hidden
rather than drawn disabled (Q4's sibling ruling chose disabled for a fixed button); the
heading's prototype tooltip moved, corrected, into the ? box, since `help.test.ts` holds
authored titles to a shrinking budget and its words ("the rest keep the first fit's
values") are false under series rule 1.

*Gotchas.* A held glob names a phase by place and survives a model edit (task 10's
known-and-not-generalised note). `npm --prefix gui exec vitest` run from the repository
root leaves a `node_modules/` cache there; run vitest from `gui/`.

*Next:* Yue's look at `gui-10-refined-*` with the two review items above; then Q7 (task
11), the piece's last open question; then the whole-piece review beside the prototype
(§ Acceptance).

### 2026-12-04 (4th session) — round 3 built: Lines' gap shrinks, the switch on the strip's axis (PR #2002)

Yue answered round 3 ("2002: 1. shrink. 2. your call.", § Rulings). With Lines on, a
segment now drops only where two markers touch, since its gap shrinks to a third of the
room between them. The switch between coordinate and pattern number left Trends' title
line for the strip's axis, a menu labelled Against that sets the strip, Trends and the Map
together. The Map's canvas now names its row axis in its accessible name.

*Done.* `seriestrends.ts:gappedSegment` (the shrink). `SeriesStrip.svelte`'s axis menu,
present whenever there is an answer, its coordinate item disabled where Trends'
`hasCoordinates` finds none, so the menu always says and sets what the graphs draw.
`Frame.svelte` binds `seriesAgainst` on the strip; Trends reads it. The review page's head
rewritten as round 3 built; the two-option Q6 pictures removed (in history at
`edd349e5b`).

*Measured.* Lines at 200 patterns: 397 of 398 segments drawn, light and dark. A browser
test that hashed the Map's left-margin pixels could not repeat itself: two draws of one
state hashed differently (likely the first frame drawn before the page font arrived; the
Map had been remounted on every pass before). It now reads the canvas's accessible name.
Gates on the final tree (arm64 macOS, worktree venv `[dev]` plus playwright 1.65.3, Python
3.12.10, node 24.22.1, through the suite lock, after merging `origin/main`): fast selection
16988 passed, 468 skipped, 31 xfailed (712 s); GUI browser files 147 passed and 1 failed,
`test_gui_layout_browser.py::test_no_parameters_control_moves_the_layout[stacked]`, which
this branch does not touch and which passed alone (2 passed); `test_gui_manual.py`,
`test_manual.py`, `test_gui_dist.py`, `test_docs_consistency.py` 153 passed, 1 skipped;
vitest 1176 passed in 77 files; svelte-check 0 errors over 519 files;
`tests.reader_output` unchanged.

*Code review* (`/code-review medium` on this round's diff, six findings, all taken). The
menu used the strip's own coordinate test, which can disagree with Trends' and leave no
control: it now uses Trends' test. An empty axis name falls back to "index" as Trends'
control did. Two browser assertions wait instead of reading once. A comment and a
docstring name the new writer. The Status line.

*Settled by Claude.* The switch's home, under Yue's delegation (§ Rulings). A menu rather
than a segmented control, since the strip's 120 px label column cannot hold "Cell voltage
| Pattern" and the lead lane's label is already a menu.

*Next:* task 10 once WP-2300 lands, and task 11.

### 2026-12-04 (3rd session) — strip B built under Pattern, Trends and Map (PR #2002)

Yue picked strip B ("I like B for 2002."), and it is now built in the page in place of the
prototype. Under Pattern, Trends and Map a series run shows three rows: a lead lane that
plots one number per pattern (the coordinate by default, or any value Trends plots, or Rwp,
chosen from a menu on its label), a rug of warning counts, and an axis. A dragged pointer,
a click or the arrow keys move the selected pattern, and the status bar names the pattern
under the pointer. A button opens a drawer over the bottom of the graph with every other
per-pattern number. A series of 10 000 patterns redraws within a frame. Two calls from the
review page still wait on Yue: Lines on a long series (Q6, drawn at 200 patterns) and the
home of the coordinate switch.

*Done.* `gui/src/next/seriesstrip.ts` (pure: points from the trace merged with the entries,
lanes, the per-pixel-column envelope past `DENSE_PX` = 2 px a pattern, keys, readout) and
`SeriesStrip.svelte` (canvas lanes, the lead menu, a `role="slider"` track, the drawer),
mounted by `Frame.svelte` under the three graph tabs. `SeriesAnswer` carries the trace and
whether a first fit seeded the run. Review page `2243-screenshots/task8a/README.md`
rewritten: strip B as built, the dense series with timing, Q6's two options at 200
patterns, light and dark; the round-2 prototype pictures removed (in history at
`3823e5b95`). The lean Q6 build stays in the runner's scratch.

*Measured.* Strip redraw on a pointer move, Chromium script time, median and largest of 30,
range over two runs: 2000 patterns 0.4-1.0 ms closed and 0.9-1.7 ms open; 10 000 patterns
0.8-1.5 ms closed and 1.8-3.4 ms open (largest 7.4 ms). Q6 at 200 patterns on a 1296 px
panel: markers 5.9 px apart and 5.6 px across; of 398 segments, the current gap draws 176
and the lean one 397. Gates on the final tree (arm64 macOS, worktree venv `[dev]` plus
playwright 1.65.3, Python 3.12.10, node 24.22.1, through the suite lock): fast selection
16988 passed, 468 skipped, 31 xfailed (733 s); six added tests 5.75 s in all; GUI browser
files (`test_gui_*browser`, `test_watch_browser`, `test_compare_browser`) 148 passed;
`test_gui_manual.py`, `test_manual.py`, `test_gui_dist.py`, `test_docs_consistency.py` 153
passed, 1 skipped; vitest 1175 passed in 77 files; svelte-check 0 errors over 519 files;
`tests.reader_output` unchanged against the merge-base.

*Code review* (`/code-review high --fix`, six findings, five fixed). A member left with 1 to
9 usable channels is now named before the run, since `compile_model` refuses under 10 (the
check had caught only zero). The withheld-temperature note clears once the axis is named
for another quantity. → with nothing selected selects the first pattern. The strip parses
an axis label through `seriesrun.axisParts`, so the two cannot disagree. The count lane
finds its largest value with a loop (a spread over 100k+ values throws). The sixth, the
step hatch in `--muted`, is settled below. Not generalised: the floor of 10 is spelled in
both `model/forward.py` and `gui/session.py`, with no named constant between them.

*Settled by Claude.* The count is labelled Warnings and counts warning and error levels
(convention: the Results table's column). A blank frame gets no verdict (Rule 1: no
measured threshold). The hover reads in the status bar rather than a tip (`gui/CLAUDE.md`
§ Plot). The step hatch takes the chrome `--line-strong` (`gui/CLAUDE.md` § House style,
WP-1210: a mark that is not data never borrows `--muted`). The drawer's lane names
"Iterations" and "From model" follow the Results page's words. `LEFT` = 120 px fits the
lead label's caret; `DENSE_PX` = 2 is where one dot per pattern stops reading.

*Next:* Yue's two calls on the review page (Q6's gap; the switch's home), then task 10 once WP-2300 lands, and task 11.

### 2026-12-04 (2nd session) — Q11 built; task 8a's strip redrawn after Yue's answer (PR #2002)

Yue answered task 8a and Q11 on the review page (§ Rulings, verbatim). The series
coordinate is now any quantity: a person names it with its unit, pastes a column of values
into the table in one step, and switches Trends and the Map together between the coordinate
and the pattern number. A header temperature fills the coordinate only where the files'
headers differ, which is GSAS-II's test; an isothermal series keeps the pattern number and
the Patterns step says why. The strip is redrawn as two variants that keep a coordinate
lane, switch it to the plotted value or Rwp, and open to every per-pattern number, and it
stays legible and fast at 10 000 patterns. Nothing of the strip ships until Yue picks.

*Done.* `GuiSession._header_coordinates` gated by GSAS-II's any-difference test
(`HEADER_COORDINATES` names the quantities), `_header_note` → the setup's `header_withheld`
(axis, value, rows, staged count) and the Patterns line `seriesrun.ts:withheldLine`.
`pastedColumn` + `Series.svelte:pasteX` (all or nothing; a blank line inside clears its row;
trailing blank lines dropped). `axisWord` keeps a multi-word name. Against moved to the frame
(`Frame.svelte:seriesAgainst`), shared by Trends and the Map (`seriesmap.ts:rowLabel`,
`axisTitle`). `docs/practice.md` § The series coordinate (GSAS-II from its 5.8.4 source,
TOPAS from recall). Review page `2243-screenshots/task8a/README.md` rewritten for round 2;
prototype and driver in the runner's scratch only.

*Measured.* Strip redraw, script time in Chromium, median of 30 with the pointer moving:
2000 patterns 0.6 ms closed and 1.0 ms open; 10 000 patterns 1.2 ms closed and 3.1 ms open
(largest 4.1 ms), against 8.3 ms (largest 15 ms) drawing one dot per pattern. The envelope
(min-max per pixel column for a line, any-in-column for a mark, the largest count for a
count) is what keeps a lone failure visible at 18 patterns a pixel. The Map's title line with
an Against control of its own carries 891 px of text in 655 px, so it follows Trends.
Gates (arm64 macOS, worktree venv `[dev]` plus playwright 1.65.3, Python 3.12.10, node
24.22.1, other runners' suites queued beside it through the suite lock). Fast selection
before review fixes: 1 failed, 16986 passed, 468 skipped, 31 xfailed (689 s); the failure
was `test_manual.py`'s page cap, since the GUI-guide paragraph this session added put
`reference/gui-guide.md` at 50 431 characters over its 50 000 (paragraph withdrawn; the file
then passed). After the review fixes: `test_gui_server.py` 208 passed, `test_gui_dist.py` and
`test_manual.py` passed, vitest 1152 passed in 75 files, svelte-check 0 errors over 515
files, ruff clean, CI's Vale step 0 errors (one `setpoint` spelling error of this session's,
reworded), `tests.reader_output` unchanged. Added tests: the header test 0.86 s, the table
test under 0.01 s, the browser paste-and-Against test in the GUI browser files' run: ten files (`test_gui_*_browser`, `test_watch_browser`, `test_compare_browser`), 147 passed.

*Code review* (`/code-review high`, ten findings). Taken: a file added to a series already on
the header's axis now fills at a shared value (the gate had left it bare and dropped the axis
to numbers); an axis named for another quantity takes no header value (pre-existing, made
likelier by "any quantity"); a value typed over a withheld file leaves the withheld set, so a
later clear is not refilled; the Map reads typed coordinates under the default name as Trends
does; the withheld line names its rows from the server's counts; trailing whitespace lines of
a paste are dropped; a paste of unchanged values sends nothing; `LINE_GAP` carries its Chosen
tag; the dist rebuilt. To Yue: Lines on a long series (Q6's 3 px gap drops every segment
between dots under 11.6 px apart, so past about 85 patterns on a flat stretch Lines draws
nothing), item 4 on the review page.

*Generality* (`generality-review`, three items; the audit table untouched). `_header_coordinates`
**holds**: withholding a one-value axis is kind 1; GSAS-II's test checked at
`GSASIIseqGUI.py:92-99` (tier 2 for the withhold), but GSAS-II never makes a header value the
default plot axis (`SelectXaxis`, Cancel gives the sequence number), so the fill itself rests
on round 12's call 14. Named dissenter: a measured temperature logged on an isothermal hold
(the D1B reader's `TEMP 298.377`) differs in its third decimal and fills. A filled value
carries no mark of its source (round 1's option C, not picked). The judge also found
`_audit.NOT_WALKED["gui"]`'s reason no longer covers what `gui/session.py` decides, as an
earlier review did; left for whoever next walks `gui/`. `pastedColumn` **holds** (kind 1; the
docstring now says trailing blanks are dropped). `rowLabel` **holds** (a display format; six
significant figures collapse epoch-second timestamps, none on disk).

*Settled by Claude.* B as Q11's default under GSAS-II practice (recorded in § Rulings). The
Map takes no Against control of its own, measured above. A paste is refused whole rather
than filled part way (Rule 4: refuse before any work). The GUI-guide paragraph withdrawn
rather than the page split: the page sits at its cap and the WP's non-goal puts `/next`'s
chapters at the swap.

*For the record, found and left.* The Map's title line already overflows by about 2 px
without any control (656.9 px of text in 655 px).

Next: Yue's look at `2243-screenshots/task8a/README.md` § What to decide (strip A or B,
lean A; "Warnings" for the count of a fit's warning- and error-level codes, lean yes; the
strip's axis as the one home of the coordinate/pattern switch, lean yes once the strip
ships; Lines on a long series; Q7's blank-frame lean). Task 8 then builds the chosen strip
from the prototype's envelope drawing.

- **2026-12-04** — ghostshift runner wp-2243 (r7 rulings), Q5-Q11 follow-ups and task 8a's
  workshop; PR #2002. Yue ruled Q5, Q6 and Q8 on 2026-12-03, and each is applied: the Trends
  values take the page's own plot colours, the Lines key stops each segment a small gap short
  of its markers, and More settings quotes the 2θ range and excluded regions with a link to
  edit them in Refinement. Q9 and Q10 are settled as deferrals. Before a run, the Patterns
  step now names a member the fit cannot use (fewer than 10 usable channels in the fitted range, or zero
  counts there), which until now failed on every rung and was reported only after the run.
  Two calls wait on Yue, each drawn on one review page: the scrubber strip's look (task 8a,
  three variants) and whether a header temperature that barely varies fills the coordinate
  (Q11, three options).

  *Done.* Q7's flag (`GuiSession._series_agreement` → `unusable`, `seriesrun.ts:agreementLines`).
  Q8's link (More
  settings, "Edit in Refinement"). Q5 (`SeriesTrends.svelte:INKS`, trend tokens removed from
  `viz/theme.py`, `test_gui_palette.py` narrowed to the panel's own marks; `gui/CLAUDE.md`'s
  palette rule records the exception). Q6 (`seriestrends.ts:gappedSegment`, `LINE_GAP` 3 px).
  Task 8a's review page: `2243-screenshots/task8a/README.md`, prototypes in scratch only
  (nothing shipped).

  *Measured.* Q7 (a three-pattern ramp through the GUI's routes, 2026-12-03): a member read
  wholly outside the project's 2θ range fails every rung as "fewer than 10 points remain in
  the fit range"; a member of zero counts fails as a bare `ZeroDivisionError` (refused
  before the fit since WP-2334, 2026-12-04; noted 2026-12-12); an all-zero
  esd column is dropped by the reader and fits under Poisson. Q10: reopening a project stages
  no series and serves `NO_SERIES_RESULT`; only `live/<run id>/` telemetry is left.
  Gates (arm64 macOS, worktree venv `[dev]` plus playwright, Python 3.12.10, node 24.22.1,
  other sessions' suites queued beside it). Fast selection through the suite lock: 1 failed,
  16870 passed, 468 skipped, 31 xfailed (682.7 s). The failure was `test_audit_table.py`
  asking for a row for the named point minimum, since reverted; the audit, GUI-server and
  palette files then ran 275 passed. Added tests, from that run's junit: the Q7 server test
  0.49 s, the palette test 0.02 s (2 cases). Browser files touching the series, the GUI or
  the shared tokens (`test_gui_series_browser`, `test_gui_browser`, `test_gui_layout_browser`,
  `test_watch_browser`, `test_compare_browser`): 134 passed. vitest 1145 passed (+1, the Q6
  case), svelte-check 0 errors over 515 files, ruff clean, CI's lint steps clean (Vale,
  skill caps, audit delta, rulebook limits), `tests.reader_output` unchanged.

  *Code review* (`/code-review high`, five findings). Taken: the "range" reason reworded "no
  usable channel", since σ ≤ 0 and the member's own exclusions also remove channels; a ring's
  gap now counts half its stroke; the palette rule amended. Declined: a member keeping 1-9
  channels also fails every rung ("fewer than 10 points"), and is not named before the run.
  Naming the forward model's inline 10 as a constant puts it in the audit table, where a
  tier-3 row needs the maintainer's approval (tried: `test_audit_table.py` failed on it, so
  it was reverted); restating 10 in the GUI would make two copies. The run still names such
  a member after it ends. Declined too: drawing a segment unshortened where markers sit closer than the gap,
  since such markers touch or overlap and a line between them would touch them, against
  Q6's ruling; the second walk's dash restarting per segment (a short segment reads as one
  dash; noted for Yue's look).

  *For the record, found and left.* `optimize.statistics.compute_statistics` divides by
  Σw·y² and raises `ZeroDivisionError` on an all-zero pattern; the GUI now names such a member
  before the run, but the API still raises bare. Owner: none found; a one-line guard for the
  next WP touching statistics. (Fixed by WP-2334 on 2026-12-04: `require_counts` refuses such a
  pattern before any fit, and `compute_statistics` raises a named `ValueError`. Noted
  2026-12-12.) The shot drivers read the coordinate column before Add files'
  PUT answer landed, which looked like a lost header fill; a probe showed the fill arrives
  (no defect).

  Next: Yue's look at `2243-screenshots/task8a/README.md` (8a's variant, Q11's option, Q7's
  blank-frame lean), then task 8 builds the chosen strip and Q11's option lands in
  `_header_coordinates`.

- **2026-12-02** — ghostshift runner wp-2243, tasks 3c, 6a, 11, 12, 13; PR #1949 (ready;
  a second runner ran `/wp-handover` the same day, see *Handover pass*). The Run step's second-walk column now sits beside the
  first walk's Rwp and carries the largest walk gap. A Trends panel sharing values draws
  them in three new inks, and a Lines key joins each walk's points. Before a run, the
  Patterns step names the files that disagree on 2θ range, step or wavelength, and a newly
  staged file takes its header's temperature. The Results step saves the series table. Six
  questions (Q5-Q11 above) go to the maintainer with screenshots.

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
  under load), watch 53. Palette, watch-app and compare-UI python files: 189 passed.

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

  *Handover pass* (second runner, same day). The code review (`/code-review high --fix`)
  made six findings; three are fixed, each its own commit. With Lines on, a value refined on
  only some patterns was joined across the patterns it skipped; the runs now break there
  (`seriestrends.ts:lineRuns`, a vitest case). The agreement line set a file count beside a
  pattern number ("in 3, … in #3"); it now reads "in 3 files". The quoted excluded regions
  printed at 0.1°, so 30.02–30.04 read 30.0–30.0; they now print to four places. Beside the
  review's menu finding, the "found and left" defect above is fixed: the new frame's File
  menu now offers a fit's exports once there is a fit (a Frame mount case). Declined: the
  second parse of a newly staged file in `_header_coordinates` (the cure carries the header
  temperature in `gui/series.py`'s preview, a file that waits on #1786); File › Export ›
  Series table reading "Run a series first" after a reload until the Series workflow is
  opened (the cure is a fetch of the series state on load, whose first answer reads every
  member's file); and the wavelength compared as stated (the line quotes both numbers, and a
  stated wavelength is never used by a fit). Step 5: no other open WP owns what this entry
  leaves; the seven unowned old Series-tab features stay listed above for the maintainer's
  look.

  *Measured on the final tree* (arm64 macOS, worktree venv `[dev]` plus playwright 1.65.3,
  node 24.22.1, load 7-20 from other sessions). vitest 73 files, 1099 passed; svelte-check
  0 errors, 0 warnings over 512 files; dist rebuilt and committed. Fast suite (`-m "not
  slow"`, run under the machine's suite lock): 16721 passed, 463 skipped, 31 xfailed in
  20 min 31 s. The eight added python tests cost 2.24 s on that run (`added_test_times`):
  the agreement check 1.67 s, the header coordinate 0.36 s, the rest under 0.12 s each; none
  joins the slow tail. No main-side fast count was taken, so the +N check is not made.
  Browser files, one at a time: series 5, layout 56, gui 4, console 1, peaks 2, recovery 5,
  switch 2, compare 6, html 12, rxplot 43, watch 53 passed; structure3d 7 passed and 1
  failed twice (`test_the_viewer_draws_the_structure_and_asks_for_no_plotly`, a blank
  canvas), then 8 passed on a third run. That test passed on a snapshot of `origin/main`
  between the two, and this branch touches nothing it draws, so it reads as load. CI's lint
  job run locally: ruff, `ruff format --check examples/tutorials`, skill caps, skill
  surface, audit delta (no row changed), code references, rulebook limits all exit 0; Vale
  over `docs/docs` and the tutorials' prose 0 errors (295 warnings, none on lines this
  branch wrote). `tests.reader_output`: exit 0, unchanged.

  *Generality* (the `generality-review` judge, second trigger only: the audit table did not
  change; pasted unedited, headings demoted to bold).

  **`GuiSession._series_agreement` (the check before a run that the staged files agree on 2θ range, step and stated wavelength)**

  **holds.** The case for reporting is the stronger side. No case for refusing a member exists, and the 1e-6 bound only decides which stated numbers count as equal.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "reports where the staged members disagree on 2θ range, median step or stated wavelength, and acts on nothing" (WP-2243 file, § The tier of each rule this WP adds) | Confirmed in the diff. The method returns `differs` and `common_range` in the setup payload. Nothing refuses, reorders or drops a member. It decides only which values count as equal, and so when a warning line appears under the Patterns table. | holds |
  | 2. Kind of ambiguity | "kind 3, since only the person knows whether a member from another scan setting belongs" (same section) | Agrees. A file at another step or wavelength may be a deliberate change of scan setting mid-ramp or a wrong file, and only the experimenter knows which. There is no audit row, so there is no `ambiguity` field to compare: `gui/` is declared out of the table's walk. | holds |
  | 3. Case against acting (kind 3: does it report the number and stop?) | "reporting and refusing nothing … a member from another instrument or another scan setting is the likeliest wrong file in a list of thirty" (`_series_agreement` docstring) | It reports each value with the files that carry it (`agreementLines`, e.g. "Step differs: … in 9, … in #7") and stops. Two small departures from "separates only float spellings". (a) The code rounds each value to 6 decimals and groups by the rounded value. That is a bin, not a tolerance, so two floats on either side of a sixth-decimal half point land in different groups. With 2θ written to 5 decimals or fewer, this never arises. (b) Two files stating Cu Kα1 as 1.5406 and 1.54056 Å are reported as differing. The line quotes both numbers, so a reader sees that they are one emission line. A file's stated wavelength is "recorded, never used" (`io.formats.base.METADATA_KEYS["wavelength"]`), so the line cannot mislead a fit. | holds |
  | 4. Case for acting (refusing or dropping a member that disagrees) | none given | none found. Each member is fitted on its own under the project's instrument. Mixed steps run, and the Map draws them (WP task 11). A refusal based on the stated wavelength would act on a header value that the rest of the package declines to use. | holds |
  | 5. Tier | "Each comparison is an identity at 1e-6 (tier 1), a bound that separates only float spellings of one number" (WP, same section) | Tier 1 fits: an equality test on numbers read from files, with an allowance for float noise. The 1e-6 is an inline literal (`round(..., 6)`) in `gui/session.py`, which `_audit.NOT_WALKED["gui"]` declares out, so the table cannot see it. It sets when a warning line shows, which is an area the maintainer has made a trigger. It is an equality test, not a tuned threshold, so I see nothing for him to rule. | holds |
  | 6. Dataset families | none given | None needed, since nothing is tuned. `tests/test_gui_server.py::test_the_staged_members_are_checked_against_each_other` covers range and step on synthetic files. No test stages files stating different wavelengths, so the wavelength grouping and its fallback for non-numbers are untested. | holds (wavelength untested) |
  | 7. What says it fired | the payload's `agreement` (`gui/src/lib/series.ts`, `SeriesAgreement`) | The `agreement` key of `GET`/`PUT /api/series`, and the warning lines under the Patterns table. It does not reach the run's `SeriesResult`. That is enough for a report made before the run. | holds |

  Evidence that would change the verdict: real files of one scan setting that the 6-decimal grouping splits, for example through the printed precision of their 2θ column.

  **`GuiSession._header_coordinates` (fills a newly staged file's series coordinate from its header temperature, and renames the default axis "Temperature (K)")**

  **weak.** The case for acting is strong: otherwise 17 to 40 temperatures are typed by hand, and GSAS-II reads header temperatures by default. But a competent refiner who would not want them can be named, the author names none, and nothing records that a coordinate came from a header.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fills a newly staged file's coordinate from its header's `temperature_k` and names a default axis 'Temperature (K)'" (WP, § The tier of each rule this WP adds) | It decides that the series coordinate is temperature wherever a file's reader found one and the person typed nothing. The unit, K, comes from the reader's key name. It fires only on files new to this PUT that arrive with no coordinate, and renames only the default axis name "index" (docstring; `test_a_new_file_takes_its_coordinate_from_its_header`). | as stated |
  | 2. Kind of ambiguity | "kind 1 on round 12's call 14 (accepted with the round, 2026-11-08)" (same section) | Call 14 is a call Claude settled in the workshop prototype and "flagged for the port". Its reason: "Shown because nobody wants to type seventeen temperatures" (`/Users/yue/Code/rietx-gui-workshop/series-decisions.md`, call 14). The maintainer closed round 12 with "Calls 1-38 stand". That accepts the design. It does not meet Rule 4's test for kind 1, which asks the author to name a dissenting refiner or say none exists, and the WP does neither. Whether a file's temperature is the series coordinate is a fact about the experiment, not the pattern. It is kind 1 only if no dissenter can be named, and row 3 names one. | weak |
  | 3. Case against acting | "The value lands in the typed column, so a person who disagrees retypes it; no threshold" (same section) | A refiner running an isothermal time-resolved series: a reaction held at one temperature, battery cycling, or a tray of specimens. Their files still record a temperature, a controller reading that is constant or drifts by tenths of a kelvin. The fill puts every point at nearly one x and labels the axis "Temperature (K)". Trends then collapses into a vertical stack, and undoing it means clearing each cell (40 in the planted series). GSAS-II's own practice guards this case. Its sequential table adds a sample parameter such as Temperature as a column only where it varies over the series (`GSASIIseqGUI.py`, `GetSampleParms`, "not the same over the refinement series"; GSAS-II 5.8.4 source under `/Users/yue/Code/rietx-bench/tools/gsas2`, read for this review). The fill has no such test. Rule 1's last paragraph also applies: an input that leaves a choice open is surfaced, never settled by what most files mean. The fill is visible and editable before any run, which softens this. | a dissenter exists |
  | 4. Case for acting | "nobody wants to type seventeen temperatures" (call 14, quoted above) | Strong for a temperature ramp. Typing coordinates by hand has a measured cost on this branch. Coordinates typed one after another lost two of ten, and one of 40 when staging 40 files. With one missing, "the run passes no `x` … the axis reads 'index'" (WP, task 3b note). Practice: GSAS-II's importers read a header temperature into its Sample Parameters by default. `G2pwd_fxye.py` reads a "Temp=" comment and uses 300 K when none is found. `G2pwd_BrukerRAW.py` reads the range temperature where it is above 7 K. Its xye, csv, Panalytical, CIF and HDF5 readers read one too. So the round-12 survey's "not found in any program surveyed" (`series-decisions.md` l.74) missed GSAS-II. For a temperature ramp, every refiner would use the header values. | strong where temperature varies |
  | 5. Tier | "no threshold" (same section) | No number is involved. Reading the value is the reader's lookup. Using it as the coordinate has GSAS-II's default behind it (tier 2, checked in source here), and GSAS-II shows it only where it varies. Not checked: whether GSAS-II's sequential plot uses Temperature as its default x axis. | tier 2 for a varying temperature only |
  | 6. Dataset families | none given | No threshold, so no families are needed. It is tested on synthetic FullProf XYDATA files only. The Bruker RAW path is not exercised by this change's tests. | n/a |
  | 7. What says it fired | none given | Nothing. A filled coordinate looks the same as a typed one, in the payload (`SeriesMember.x`) and in the run record. Only the axis name "Temperature (K)" hints at it, and only when that name replaced "index". The table cannot see this action at all. It keys actions on record fields, and `gui/` is declared out of the walk. The reason `_audit.NOT_WALKED["gui"]` gives ("ports, payload caps and drawing tolerances") no longer covers everything `gui/session.py` decides. | fails Rule 4's "records that it fired" |

  Evidence that would change the verdict: two changes would make it hold. Fill only where the header temperatures differ across the staged files (GSAS-II's test). Mark each member whose coordinate came from a header, with a field the Patterns cell shows. A maintainer ruling that an editable fill before any run needs no record would also change it.

  Author's answer: kept as call 14 built it and brought to the maintainer as Q11, since gating it
  or marking it changes a GUI default and its look; the fill is shown and editable before any run.

  **Task 6a's palette bounds (`--trend-1..3` in `viz/theme.py`; 0.13 OKLab and 3:1 in `tests/test_gui_palette.py`)**

  **holds** as a claim about scope. These are design-time limits on which colours may be picked, outside the audit table's scope. Nothing about a fit or a caller's answer turns on them.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "each clears 0.13 OKLab from every colour a page draws and 3:1 on the page" (WP task 6a) | Which three colours a Trends panel shared by several values draws. The tests limit the choice. 0.13 is a distance in OKLab, a colour space where distance tracks visible difference. 3:1 is the contrast against the page ground. | as stated |
  | 2. Kind of ambiguity | none given | Not one of Rule 1's kinds. No data is interpreted. Picking the inks is a visual question, and it is with the maintainer as Q5. | n/a |
  | 3. Case against acting | none given | none found that bears on the table. The other reading in Q5 holds the inks apart only from what a Trends panel draws. That is a design choice for the maintainer. | n/a |
  | 4. Case for acting | none given | n/a | n/a |
  | 5. Tier, or whether the table should see them | the theme comment: "`tests/test_gui_palette.py` holds each distance" | Neither is an inline literal the table should see. 0.13 is the existing `rietx.gui.structure3d.MIN_SEPARATION`, reused by import. Its comment says it was measured against three reported element-colour collisions (WP-1029). It lives in `gui/`, which is declared out. 3.0 is a test-only literal from WCAG 2.1 § 1.4.11 (the web accessibility rule for the contrast of non-text graphics). The same file already cites that rule (l.655, WP-2200). The token values are hex strings in `viz/`, declared out by `NOT_WALKED["viz"]` ("sizes, colours"). `tests/` is not walked. | outside scope |
  | 6. Dataset families | none given | n/a | n/a |
  | 7. What says it fired | the four new tests | A failing test in `test_gui_palette.py`. | n/a |

  Evidence that would change the verdict: package code reading one of these colours or bounds to decide something about a fit or a report.

  **The blank-pattern check not built (Q7: what counts as a pattern with no signal)**

  **holds.** Declining a "no signal" verdict is right, and the case for building one is weak. Two corrections: the WP cites the wrong picture, and its wording overstates what needs a threshold.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What the caller must now decide | "Any verdict needs a threshold nothing has measured, so none is built. Today a blank frame shows as a dark row in the Map before any fit (`gui-9-map-*.png`, row 9 past 18°)" (WP, Q7) | The person must decide by looking whether a member is blank. The Map does answer before a run (`GuiSession.series_map` docstring: "Answers before any run, from the staged files alone"). The cited picture shows no blank frame. Its README says "the ninth stops at 18° 2θ": a cut-short file, drawn white because the channels are missing, which the range line of the agreement check reports. The shot is also of the Results step, after a run. A frame of zero or dark counts would draw at the low end of the colour key. No picture of one is on the branch. | evidence miscited |
  | 2. Kind of ambiguity | kind 3, implied by "nothing has measured" | Kind 3 for a realistic blank frame. A frame with no Bragg peaks may be the experiment's result (melting, amorphisation, decomposition) or a fault (beam dump, closed shutter). Which one depends on facts outside the pattern, Rule 1's third kind; its own example names a beam dump. One narrow case is kind 1 and tier 1 and needs no measured threshold: a member with no channel that can enter the fit. "Any verdict needs a threshold" is therefore too broad. The narrow case is rare in real data. | agrees, wording too broad |
  | 3. Case against acting | as row 1 | As row 2. Practice agrees: GSAS-II has "No automatic bad-pattern flag", and "No program here computes an outlier flag on refined values" (`/Users/yue/Code/rietx-gui-workshop/review-series.md` l.92, l.326). | strong |
  | 4. Case for acting | none given | The milestone records the cost: "the demo's blank frame at pattern 14 showed only as a failed fit" (`docs/milestones/gui-overhaul.md` l.115). A failed fit climbs the escalation ladder of up to three refits before it is quarantined. Quarantine already stops it from seeding later fits, one of the protections of finished work that Rule 1 names. Leaving the check to the person therefore costs seconds of refits per blank frame, and the failure is found after the run rather than before. No measurement of that cost is given. A statistic with no threshold, such as total counts per member in the Patterns table, would let the person find a blank frame before the run. The Map already shows the counts themselves, which meets "every withheld verdict leaves its statistic". | weak |
  | 5. Tier | n/a | Nothing was built, so nothing is tiered. | n/a |
  | 6. Dataset families | none given | None needed. | n/a |
  | 7. What says it fired | n/a | After a run, the failed fit's status says it. So does `SEQUENTIAL_UNRECOVERED`, the code for a pattern still rejected after the last refit. | n/a |

  Evidence that would change the verdict: a measured case where a blank or dark frame passes the chain as a converged fit and seeds a wrong starting point for the next pattern; or a real blank frame that the Map does not show.

  Author's answer on the corrections: Q7 now cites the picture correctly and names the narrow
  no-usable-channel case.

  Next: the maintainer's look at `gui-5-*` to `gui-9-*` and Q5-Q11. Tasks 8 and 8a wait on
  the scrubber workshop and 10 on WP-2300. If #1946 or #1947 merges first, merge main here,
  rebuild the dist and rerun the GUI gates.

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
