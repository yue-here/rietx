# The GUI's workflows

The GUI has three workflows, chosen from the menu at the left of its top bar.
`Refinement` is the window [The GUI panel by panel](gui-guide.md) describes.
This page covers the other two: `Peaks and indexing`, for a pattern whose cell is
not known yet, and `Series`, for many patterns refined one after another. Each
replaces the model's tabs with its steps, in order, and offers its own graphs.
The top bar, the bottom panel and the status bar stay as they are.

Between them, it says [how a phase moves between Rietveld and
Pawley](#switching-a-phase-between-rietveld-and-pawley), which is where a cell
adopted from indexing goes next.

## Peaks and indexing

The workflow for a pattern with no structure yet: pick its lines, fit them,
search for a cell, judge the candidates, and adopt one. Choose
`Peaks and indexing` from the workflow menu. The model shows four steps,
`Pick peaks`, `Fit peaks`, `Index` and `Judge`, and the graphs show `Pattern`
and `Peaks`. `↺ iterate` at the strip's right goes back to `Pick peaks`, which is
where to go whenever the ticks say a line is missing or extra.

### Pick peaks

`Pick peaks` runs the picker over the pattern. Its settings are the 2θ range,
`Look for shoulders` and `Flag Kβ and tungsten lines`. The list then fills the
step, one row a line: a box that uses the line in the search, its 2θ, d, its
intensity as a percentage of the strongest, and a note. `All`, `Used` and
`Not used` filter the list, each with its count. A click on a row frames its
line on the pattern. Hovering a row rings its line's mark on the pattern, and
hovering a mark there lights its row.

The note says why a line is as it is, in words that each open their
explanation: `added by you`, `σ assumed`, `shoulder`, `Kβ ghost`,
`not separable` and the rest. A line the fitter could not resolve is drawn
differently rather than hidden, and its note says why. That is the fitter
explaining the shape of a strong peak. A pasted position list is `σ assumed`,
and its σ is a stated assumption rather than a property of your data.

While this workflow is up, the pattern is an editing surface, and every pointer
verb has a typed twin:

| On the pattern | Does | Typed route |
|---|---|---|
| click empty space | adds a line; a dashed mark shows where it would land | the 2θ box at the foot of the list, and `Add` |
| drag a line | moves it; `Esc` puts it back | the Text tab's `2theta` column |
| click a line | selects it; its bar holds `Used`, `Not used` and a bin | the line's box in the list |
| `Option`-click a line | removes it | the bin, or `Delete` on a selected line |
| right-click a line | `Leave out of the search`, `Delete the line` | |

A pointer is not available to everyone, and a position typed to four decimals
is not a position aimed at with a mouse. A click near an unused line selects it
rather than adding a twin. `⌘Z` and `⇧⌘Z` undo and redo a peak edit.

`Picking settings`, under the list, runs the picker again. Picking again
replaces the list, so where you have added, moved or ruled on lines it says
first how many of your edits it replaces. `Notes from the picker` holds what the
picker reported.

### Fit peaks

Each group of overlapping lines fitted in its own window, with its own esd. The
step lists the groups: their 2θ range, how many lines, χ²ᵣ (the reduced χ²) and
a note. `To look at` shows the groups worth a look, those above a χ²ᵣ of 10 or
carrying a flag such as `shoulder` or `not separable`, and `All groups` shows
the rest. The `Peaks` graph draws the fits from the chosen group on, each window
with a switch per line and `Refit`.

### Index

The short form asks three things: `Crystal systems`, `Largest volume`, and a
`Time limit`. `More settings` holds the rest of the search: engines, centrings,
axis and volume bounds, line counts, budgets, a seed, `Check the best cells by a
Pawley fit`, the formula and temperature, and two editors for what you already
know, `Analogue cells` and `Analogue space groups`. The form is the project's
indexing settings, and its vocabularies come from the build's own capabilities,
so a fourth engine would appear here with no new control written.

Three things to understand before reading an answer:

- The default is a bounded search. A time limit puts a ceiling on the whole run,
  and `Found so far` lists the cells the engines report as they go, so the first
  `Index` gives an answer in bounded time. A `low` grade from a run that hit its
  ceiling means unconfirmed rather than bad, and the full search is one rerun
  away.
- A list with no high-confidence entry is a result. The whole module is built
  so that "the data cannot distinguish these" is an answer it can give, and
  there is no setting that forces an answer.
- State what you already know. A prior cell or space group narrows the search
  honestly, where widening the tolerances does not.

`Formula` takes the specimen's chemical formula and `Temperature (K)` the
temperature the pattern was measured at, and the project stores both. The
temperature waits for a formula, since a temperature only scales the formula's
volumes, and emptying the formula clears it. A run with a formula adds a `Z`
column to the candidates: the formula units each cell's volume holds by
Hofmann's average atomic volumes. Z moves no search and no rank. A correct
inorganic cell reads 0.4 to 0.9 of its true Z, so read it as a guide.

While the search runs, the step lists each crystal system as `waiting`,
`searching…` or `searched`, then `Found so far`, and `Stop` with the time left.
Above the answer the step says what the search covered: the systems not
searched, those whose search stopped early, and whether the time limit ran out.
A short list there is not evidence that no cell exists in a system it never
reached.

The candidates come ranked by rietx, one row each: the lengths and angles, the
lattice, the volume, Z, M₂₀, how many lines are unindexed, how many predicted
lines are absent, the Pawley check's Rwp, and the grade. A mark beside the
number relates a row to another: `≡` the same cell under another lattice label,
`2×` a supercell, `⊇` one that indexes every line the other does and predicts
more. Hover a row to draw its lines on the pattern; choose it and they stay,
with `#n` in the legend. `Judge #n ›` takes it to the next step.

### Judge

One candidate at a time, with `‹` and `›` to step: its cell with esds, its grade
and caveats in words, the Pawley check, the figures of merit, and the engines
that found it. A cell with a geometric partner says
`Geometrically indistinguishable from …`, and `Collect to 2θ ≈ …° to tell this
cell from its partner` says how much more pattern would separate them.

`Screen extinctions` fills the `Space group` table: one row per extinction class,
its ΔBIC, how many groups were tested, and its groups. A class the data refutes
stays, muted, and its `refuted` names the reflections that refute it. No class is
marked as an answer. The extinction symbol is what a powder measures, and a single space group out of
a class is a convention you choose rather than a measurement the table made.
Choose a class, then a group in it under `Adopt in`.

`Adopt as a Pawley start` turns the candidate into a phase with a cell and no atoms,
fitted by Pawley. Every candidate can be adopted. Beside the button are the
candidate's grade and caveats, which the adoption writes into the history node's label. `Apply` adopts it and
returns to the Refinement workflow.

## Switching a phase between Rietveld and Pawley

In the Refinement window's Parameters tab, each phase's band names its method at
the right. Click the word and choose `Rietveld` or `Pawley`. Each phase switches on its own, so one phase
can be Pawley beside a Rietveld one. A switch is one step for `⌘Z`.

| Switch | What happens |
|---|---|
| Rietveld to Pawley | The atoms and the scale stay as they are and are held. Their rows draw the held mark. The cell, the widths and the background go on refining |
| Pawley to Rietveld | The atoms and the scale are free again where they were ticked before. The cell, the widths and the background keep the Pawley fit's values |
| Pawley to Rietveld, after you adopted a cell | The structure that the adopted cell replaced comes back, with its own cell. A phase you added since stays. The console names the history step the structure came from |

To return to the exact state before a Pawley fit, use `⌘Z` or History instead.

The Plan tab's built-in plan follows the switch, and the one you had returns
with Rietveld. A plan you edited stays as it is.

`Rietveld` is greyed for a phase with a cell and no atoms when the history holds
no structure to bring back. Add the atoms with `Replace from CIF…`. Both choices
are greyed in a Le Bail project, whose mode is set in the [Text](gui-guide.md#text) tab.

## Adding, replacing and deleting a phase

In the Refinement window's Parameters tab, each phase's band has a `⋯` menu. Each
of these items changes one phase and leaves the others alone. Each is one step for
`⌘Z`.

| Item | What happens |
|---|---|
| `Add phase from CIF…` | The CIF's phase goes after the others, with no box ticked. Its scale starts where it best fits what the other phases leave unexplained. A repeated name gets a number, as `Si_2` |
| `Replace from CIF…` | The CIF's phase takes this one's place. The boxes that were ticked stay ticked, and the scale starts as an added phase's does |
| `Delete phase` | The phase goes at once. Its ties and restraints go with it, and the status bar names them. The phases after it keep theirs |

Tick the new phase's scale and cell, or run a plan that frees them. Its reflection
ticks appear with the next run.

A plan that names a phase by its number, as `phases.1.cell.a`, is not rewritten.
The Console names the entries to check. A CIF that holds several structures is
refused, naming them. So is a magnetic or modulated phase.

## Series

N separate refinements chained by a warm start: a temperature ramp, an in-situ
run, a tray of related specimens. Its trajectory is N answers in order. Reading
it as one joint fit with a time axis through it is the mistake to avoid. Choose
`Series` from the workflow menu. The model shows four steps, `Patterns`,
`First fit`, `Run` and `Results`, and the graphs show `Pattern`, `Trends` and
`Map`.

It runs under this project's protocol: the mode, the plan, the fitted range and
the excluded regions. The workflow states those rather than offering them,
because one protocol over N specimens is what makes their trajectories
comparable.

### Patterns

`Add files…` adds patterns; a file holding several scans first asks which. The
table lists each file in series order: its number, its name, its value of the
series axis, which you type (a pasted column fills several rows), its point
count, its 2θ range and where its σ comes from. `Sort by` puts the files in the
order of that axis. A click selects a pattern on every graph, and `↑` and `↓`
move the selection. Under the table the step warns about what the files
disagree on: the 2θ range, the step, the wavelength, or files that carry esds
beside files that do not, which fits the series under two weightings. A file
whose reading needed a correction is named there too, and
`How the files were read` holds what the reader said.

`Walk` sets the axis's name and the `Order`: `First to last`, `Last to first`, or
`Both, and compare`. `Refined in each pattern` lists the groups the plan refines;
clear one to hold it on every pattern at the value the series starts from.
`More settings` sets what is carried from one pattern to the next, and quotes
the fitted range and excluded regions, which are set in the Refinement
workflow.

Run it both ways once. `Both, and compare` refines the chain forwards and
backwards and records how far the two walks differ. It is the only check that
separates a measured trajectory from an ordering artefact, and a smooth curve is
exactly what a poisoned chain produces. No parameter is called path-dependent,
because no gap size separates a real dependence from chance across many
parameters and patterns. You decide which size matters for your specimen. Then
decide whether you need to keep paying for the second walk.

### First fit

`Fit the first pattern` refines the walk's first pattern alone, and the series
starts from that result.
The step names the model, the plan and the 2θ range, and after the fit its Rwp,
GoF, iterations and warnings. It says when the fit no longer matches the first
pattern, the model or the settings. `Open in Refinement` opens the first pattern
in the Refinement workflow, where it is the project's own pattern.

### Run

`Run series` starts the chain. It needs two patterns or more. The step shows
each fit as it lands, with a progress bar and the fit in flight. The table
gives each pattern's Rwp, the second walk's Rwp, what it started from
(`first fit`, `previous`, or `previous, whole plan`), and the largest gap
between the walks in esd. `Stop` keeps the patterns already fitted.

A warm fit that diverged, raised or carries an error-level diagnostic is tried
again a rung at a time, keeping the best attempt. `previous, whole plan` is the
second rung, still from the neighbour's answer. `starting model` on a later
pattern is the last, a cold start from the project's own values. A pattern
still rejected after its last attempt is unrecovered: it seeded no successor and
joined no median.

### Results

`Converged` counts the fits. A pattern on which every attempt stopped with an error
is `failed`, and selecting it gives the reason where the others give their
warnings; `not fitted` is one a stopped run never reached. `Largest walk gap` gives the largest disagreement
between the two walks in esds (the two walks' esds combined), with the value and
pattern it sits at, and `Largest step` the largest change between neighbours.
`Plot` beside either draws it on `Trends`. The `Patterns` table gives each
pattern's Rwp, GoF, start and warning count, and a row selects that pattern on
every graph.

`Plot` lists every refined value and fit statistic, grouped by phase, atom and
instrument; a tick draws it on `Trends`. `Warnings across the series` lists each
code with the patterns it fired on. `Largest steps between neighbours` lists
the change in each value between neighbouring patterns, later minus earlier,
with its size in esds, largest first. No step is called a jump, because what a
jump is (a transition, a sample shift, a beam dump, a wrong model) depends on
the sample's history, which no pattern records. `Save table…` writes one row
per pattern, a failed one included, with every value `Plot` lists, as File ›
Export's series table does.

A series is saved with its project as you edit it, and opening the project
brings it back with its last run's answer. [Project and run
directories](project.md) says what is kept.

### The series graphs

While the Series workflow is up, `Pattern` draws the selected pattern and its
fit, with `‹` and `›` to step; a selection of several draws their observed
patterns together.

`Trends` draws one small panel per value you plot, sharing the series axis, each
point with its esd bar. With two walks, filled dots are the first walk and rings
the second, and a panel's caption says how far the walks differ. The legend's
`First walk`, `Second walk` and `Lines` are switches. A value refined on only
some patterns says so, as `7 of 17`, and has points only there. `Plot` adds a
value, and `×` removes a panel. A click on a point selects its pattern.

`Map` draws every pattern as one row, the first at the top, coloured by its
counts on a log scale, or as a `Waterfall`. `Difference` colours each fitted
row by (observed − calculated)/esd: red where the model is too low, blue where
it is too high. Drag across to zoom in 2θ, or down to show a window of rows.
With `Cuts` on, a click sets a cut: under the map is the selected pattern,
beside it each pattern at the cut. The map has data as soon as patterns are
added, before any run. Right-click `Trends` or `Map` to save or copy the
picture.

### The trace

Under all three is a strip along the series. Drag along it, or use `←` and `→`,
to step through the patterns. A pattern that failed,
stayed unrecovered or was reseeded draws a line through the strip, solid,
dashed or dotted, and a row counts each fit's warnings. Its axis label switches
the graphs between the series axis and the pattern's place in the list. `⌃`
opens every number per pattern. Its marks come from the series answer:

| mark | label | meaning |
|---|---|---|
| `SERIES_PATTERN_FAILED` | failed | no fit |
| `SEQUENTIAL_UNRECOVERED` | unrecovered | diverged |
| `SEQUENTIAL_RESEED` | reseeded | fit cold |
| `findings` | findings | bar: codes raised |
| `largest_step` | largest step | a rank, no verdict |
