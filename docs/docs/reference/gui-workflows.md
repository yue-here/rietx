# The GUI's workflows

The GUI has three workflows, chosen from the menu at the left of its top bar.
`Refinement` is the window [The GUI panel by panel](gui-guide.md) describes.
This page covers the other two: `Peaks and indexing`, for a pattern whose cell is
not known yet, and `Series`, for many patterns refined one after another. Each
replaces the model's tabs with its steps, in order, and offers its own graphs.
The top bar, the bottom panel and the status bar stay as they are.

Between them, it says [how to change the model](#changing-the-model) from the
Parameters tab, and [how a phase moves between Rietveld and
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
  `Index` gives an answer in bounded time. After a run that hit its ceiling, the
  caveats beside a grade say what was not checked, and the full search is one
  rerun away.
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

## Changing the model

A value goes through the parameter table: a lattice parameter, an occupancy, a
Biso or a profile term. An atom's label and species are edited in its row as a
number is, and wait for Apply. `Tab` moves from the label to the species. A
label the phase already has, or a species with no form factor (no scattering
length in a neutron project), is refused where you typed it. An atom added or
removed, or the geometry, is offered on a menu.

| Where | Item | Does |
|---|---|---|
| a phase band | the space group | a dialog that previews what the change would invalidate; a number, part of a symbol or a crystal system (`cubic`, `mono C`) narrows its list, and so do two filters, by crystal system and by centring |
| | the method, `Rietveld` or `Pawley` | [Switching a phase](#switching-a-phase-between-rietveld-and-pawley) |
| a phase band's `⋯` | `Rename…` | renames the phase |
| | `Add atom…` | a label, a species and x, y, z |
| | `Anisotropic strain`, `Preferred orientation`, `Extinction` | [Corrections a phase can carry](#corrections-a-phase-can-carry) |
| | `Replace from CIF…` | replaces the whole structure, every phase, with a CIF's |
| an atom row's `⋯`, shown while the row is hovered or selected, or its right-click menu, which a Mac also opens with Control held | `Anisotropic ADPs` | switches the atom between Biso and anisotropic displacement parameters. A displacement you fixed stays fixed in the new form. The displacement matrix opens under the atom. A free element shows its value, and an element the site ties names what it equals |
| | `Delete` | deletes the atom; so does `Delete` on a selected row |
| the displacement matrix's `⋯`, or its right-click menu | `Refine U₁₁` and the like | frees or fixes one element at a time |
| the instrument band's `⋯` | `Source and geometry…` | the Instrument dialog |
| the instrument band's `⋯` | `Surface roughness`, `Add a broad background peak…`, `Add an extra peak…` | [what an instrument can carry](#what-an-instrument-can-carry) |
| a broad or extra peak's `⋯`, or a right-click on its row | `Delete` | takes that peak off |

These items wait while edits are pending, since a model edit would leave them
describing a table that no longer exists.

Coordinates are typed as x, y and z, and the site answers. A site refines along
the directions its symmetry allows, and a fully fixed special position gets no
coordinate box at all. A position the site cannot reach is refused, naming the
directions it does allow and the nearest position they reach. It is never
snapped, because snapping would move the atom to a different site than the one
you asked for.

The space-group preview lists incompatible values with their nearest allowed
ones, coordinates that would be dropped, and the consequences a table diff
cannot see: a setting change, an orbit collision, or the cell's atom count
doubling under a symbol with the same number of free parameters.

The Instrument dialog has three rows, `Source`, `Geometry` and `Peak shape`, and
`Load an instrument profile…` under them, which replaces the instrument at
once. It takes a rietx `.json`, a GSAS `.prm` or a GSAS-II `.instprm`.
Each field sits with what it describes. The axial
apertures are drawn with the profile they shape. There is no Z; GSAS and
FullProf spell the profile letters differently, so match the physics (size
varies as 1/cos θ, strain as tan θ) and never the letter. The refinable profile
values themselves (U, V, W, X, Y, the zero shift, the displacement) are rows of
the instrument band.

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

## Corrections a phase can carry

A phase band's `⋯` in Parameters switches three corrections on and off. A tick
marks what is on. Each click is one step in History, and `⌘Z` takes it back.
The rows a correction adds arrive with no tick, so nothing refines until you tick
them or a plan's stage frees them.

| Item | Adds |
|---|---|
| `Anisotropic strain` | the Stephens coefficients the symmetry allows. They start from the phase's Lorentzian strain, or from 1000 ppm where it has none, and the Lorentzian strain is then locked |
| `Preferred orientation` › `March–Dollase…` | the March-Dollase coefficient at 1, which is no texture. It asks for the axis, h k l, which its row then shows |
| `Preferred orientation` › `Spherical harmonics…` | the texture coefficients of an even order, which it asks for |
| `Extinction` | the primary extinction coefficient, at 0 |

`Anisotropic strain` shows only the coefficients that refine. The ones the
symmetry ties or fixes fold into one line, such as `S₂₀₂ = S₁₁₂ = S₀₂₂`. Press
that line to see them.

A phase holds one kind of preferred orientation, so choosing one replaces the
other. Choose a ticked item again, or `None`, to take a correction off. Its
values, limits and ticks go with it, and so do any tie or restraint on them.
The Console names each tie and restraint it dropped.

An item the phase cannot take is grey, and its tooltip says why. A phase
fitted by Pawley or Le Bail takes its intensities from the pattern, so
preferred orientation and extinction would change nothing there.

The command palette (`⌘K`) finds each item by name. The filter box offers one
when its text names it and matches no parameter: type `anisotropic`.

## What an instrument can carry

The instrument band's `⋯` in Parameters adds surface roughness and peaks that no
phase explains. Each click is one step in History, and `⌘Z` takes it back. The
rows arrive with no tick, so nothing refines until you tick them or a plan's
stage frees them.

| Item | Adds |
|---|---|
| `Surface roughness` › `Suortti` or `Pitschke` | the two numbers of that model of a rough flat specimen, which weakens the low-angle reflections. A tick marks the model that is on |
| `Add a broad background peak…` | a broad Gaussian on top of the background, such as an amorphous hump. It asks for the 2θ and the height in counts, and starts 5° wide |
| `Add an extra peak…` | one sharp peak from something that is not a phase, such as a sample holder. It asks for the 2θ, and starts 0.1° wide with no area |

An instrument holds one roughness model, so choosing one replaces the other.
Choose the ticked one again, or `None`, to take it off. The item is grey unless
the data are X-ray and the geometry is Bragg-Brentano. It is grey too where every
phase is fitted by Pawley or Le Bail, which take the intensities from the pattern.

Each peak is a group of its own under the background, named by its 2θ. Its `⋯`,
or a right-click on its name, deletes it. The other peaks keep their values,
limits, ticks and ties. The Console names any tie or restraint that went with
the one you deleted.

An extra peak's 2θ may move anywhere in the pattern. Click its value to set
closer limits, which keep it off a neighbouring reflection and make the fit
faster.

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

`Walk` opens with what the series `Starts from`: the project's last fit, the
current model where you changed it since, or the first fit once you have made
one. The model's ties, user variables and fixed values come with it, and every
pattern is fitted under them. `Walk` also sets the axis's name and the `Order`:
`First to last`, `Last to first`, or `Both, and compare`.

`Refined in each pattern` lists every group of values the run refines. Clear one
to hold it on every pattern at the value the series starts from. A tied value
shows what it follows, for example `= 0.1 × CuCr2O4 scale`. A group whose values
are all tied has no tick box, because it moves with its source. A value you
fixed is not refined, so it is not in the list.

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
The step says what the fit starts from, and names the model, the plan and the 2θ
range. After the fit it gives the Rwp, GoF, iterations and warnings. It says when the fit no longer matches the first
pattern, the model or the settings. `Open in Refinement` opens the first pattern
in the Refinement workflow, where it is the project's own pattern.

### Run

`Run series` starts the chain. It needs two patterns or more. The step shows
each fit as it lands, with a progress bar and the fit in flight. The table
gives each pattern's Rwp, the second walk's Rwp, what it started from
(`first fit`, `previous`, or `previous, whole plan`), and the largest gap
between the walks in esd. `Stop` keeps the patterns already fitted.

The table marks the pattern being fitted. The `Pattern` graph keeps the last
finished fit, under that pattern's own name, until the next fit lands. A click
on a row shows that pattern instead, and `Follow the run` goes back to the
latest fit.

A warm fit that diverged, raised or carries an error-level diagnostic is tried
again a rung at a time, keeping the best attempt. `previous, whole plan` is the
second rung, still from the neighbour's answer. `starting model` on a later
pattern is the last, a cold start from the project's own values. A pattern
still rejected after its last attempt is unrecovered: it seeded no successor and
joined no median.

### Results

`Converged` counts the fits. A pattern on which every attempt stopped with an
error is `failed`, and selecting it gives the reason where the others give their
warnings. `not fitted` is one a stopped run never reached. `Largest walk gap`
gives the largest disagreement between the two walks in esds (the two walks' esds
combined), with the value and pattern it sits at, and `Largest step` the largest
change between neighbours. `Plot` beside either draws it on `Trends`. The `Patterns` table gives each
pattern's Rwp, GoF, start and warning count, and a row selects that pattern on
every graph.

`Plot` lists every refined value and fit statistic, grouped by phase, atom and
instrument; a tick draws it on `Trends`. `Warnings across the series` lists each
code with the patterns it fired on. `Largest steps between neighbours` lists
the change in each value between neighbouring patterns, later minus earlier,
with its size in esds, largest first. No step is called a jump, because what a
jump is (a transition, a sample shift, a beam dump, a wrong model) depends on
the sample's history, which no pattern records. `Save table…` writes one row
per pattern the run reached, a failed one included, with every value `Plot` lists, as File ›
Export's series table does.

A series is saved with its project as you edit it. Opening the project shows the
Series workflow, with the patterns and the last run's answer. [Project and run
directories](project.md) says what is kept.

### The series graphs

While the Series workflow is up, `Pattern` draws the selected pattern and its
fit, with `‹` and `›` to step; a selection of several draws their observed
patterns together.

`Trends` draws one small panel per value you plot, sharing the series axis, each
point with its esd bar. With two walks, filled dots are the first walk and rings
the second. A panel's caption says how far the walks differ, in esds, where its
values have an esd; Rwp, GoF and R<sub>Bragg</sub> have none. The legend's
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
