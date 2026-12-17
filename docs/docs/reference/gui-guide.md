# The GUI panel by panel

This page covers the GUI's whole window, part by part: what each tab and
workflow is for, and the handful of things about it that the screen cannot say
about itself.

The [GUI tutorial](../start/gui-quickstart.md) runs one fit and reads it.
Read this page beside the app. Most controls carry
their own explanation. A tooltip says what a button does, with its key on a
second line. A dotted underline means a definition is one click away, and the
popover it opens is generated from the same help corpus as the
[parameter map](parameters.md) and the [diagnostic codes](diagnostics.md). Each
tab strip ends in a `?`, which opens a short note on the tab that is up and
links to its section here. What is written here is the part no tooltip can
hold: why a control behaves as it does, and when you should reach for it.

## The shape of the window

A bar along the top, the graphs on the left, the model on the right, a bottom
panel under both, and a status bar along the foot.

- The top bar holds the two panel toggles, the workflow menu, the project's
  name with its File menu, and Settings.
- The graphs have their own tab strip: `Pattern`, `Peaks`, `Background` and
  `Structure`. A workflow may show other graphs: the Series workflow shows
  `Pattern`, `Trends` and `Map`.
- The model shows four tabs in the Refinement workflow, `Parameters`,
  `Interactive`, `Plan` and `Text`, with the action bar under them. Another
  workflow replaces them with its steps.
- The bottom panel holds `Console`, `History` and `Report`. It opens hidden.
- The status bar's left end is the `Console` button and, while a run is in
  flight, the run's state and `Stop`. Its right end counts the last fit's
  findings, and reads values off the plot while the pointer is over one.

Every tab stays mounted while another is up. A filter you typed, an edit you
have not applied and a text buffer you are half way through all survive a look
at another tab.

`⌘1` hides or shows the graphs, `⌘2` the model and `⌘J` the bottom panel
(`Ctrl` off a Mac). One of the graphs and the model always stays, so the toggle
of the last one showing is disabled. Hiding is a view choice and is not kept.
The width you drag on the sash between the graphs and the model, and the
height of the bottom panel, are kept with the project, and double-clicking
a sash resets it. The model opens 785 px wide, and the Peaks and indexing
workflow opens it at 952 px for its candidate table.

Below a 742 px window the graphs and the model cannot both meet their floors,
382 px of graph and 360 px of model, so they stack. The graphs go on top and
the model below, and the sash then drags up and down.

## The top bar

| Control | Does |
|---|---|
| the left toggle | hides or shows the graphs; `⌘1` |
| the workflow menu | `Refinement`, `Peaks and indexing` or `Series`; it reads the one you are in |
| the project's name | opens the File menu, below; its tooltip names the data file and its point count; `No project` when none is open |
| the gear | Settings; `⌘,` |
| the right toggle | hides or shows the model; `⌘2` |

A workflow keeps the window and the project, and changes what the model shows
and which graphs are offered. Two more workflows are listed with
`(not built yet)`: `Structure solution` and `Rigid bodies`. Choosing one shows
its steps and a sentence saying what each will hold.

### The File menu

Click the project's name to open the File menu. Work saves itself as you go, so
the menu has no Save. `⌘S` answers `Saved` and does nothing else.

| Item | Does |
|---|---|
| `New project…` | the New project dialog |
| `Open…` | the folder browser, to open another `.rex`; `⌘O` |
| `Open recent` | the other projects on the recent list, and `Clear the list` |
| `Save a copy…` | copies the whole `.rex` folder with its history, under a name and into a folder you choose; the window stays on the original; `⇧⌘S` |
| `Rename…` | turns the name into a text box; `Enter` renames the folder, and `Esc` keeps the old name |
| `Move to…` | moves the folder into another folder you choose |
| `Export` | writes one export into a folder you choose, starting beside the project |
| `Close project` | returns to the start screen |

`Export` offers the refined structure as CIF, the reflections, the phase
fractions, the fit report as a page, the whole result as JSON, the instrument
profile, the Console as a Python script, the series table, and two pictures:
the pattern plot and the structure image, through the same writers as the two
graphs' own menus.

The folders come from the folder browser, which lists only your home directory
and the working directory. A page in a browser cannot open the system's own
save dialog. None of these items replaces a folder that already exists. An
export refuses a file of the same name once, and the dialog's button then reads
`Replace`. Every item that changes the folder is refused while a run is in
flight.

An export that needs a fit stays disabled until there is one, and its tooltip
says so. The instrument profile is the exception, because it is read from the
project. Phase fractions also need a Rietveld fit with two phases or more, and
the series table a completed series.

`Close project` shows the start screen, and the next `rietx gui` with no
project named shows it too. The start screen is the only place the example
projects are offered.

### Settings

`Settings` holds the theme: `Match system`, `Light` or `Dark`. Its foot is the
About line, `rietx` and the package's version. The theme belongs to you and not
to the project. It lives beside the recent list in the application's own
settings, so it follows you across projects, ports and browser profiles. It
also still works while a run is in flight, because it is not about the project.

What this build of the package can do (its backends, solvers, plans and the
formats it opens) is `rietx.capabilities()` in Python, and
`GET /api/capabilities` on the wire.

## The action bar

One row under the model, in the Refinement workflow.

| Control | Does |
|---|---|
| `As ticked` \| `Staged plan, 6 stages` | what a refine runs: every ticked parameter together until it converges, or the project's plan |
| the pending count | how many edits wait, such as `3 pending`, or `invalid edit` with the refusal in its tooltip |
| `Revert` / `Apply` | drop or apply the pending edits |
| `Refine` | run the choice; it reads `Apply and refine` while edits wait, and applies them first |

`⌘⏎` (`Ctrl+Enter` off a Mac) presses `Refine`, and so does `r`. A refused
edit runs nothing. `Refine` is disabled with `Add a phase before refining` on a
project with no phase.

The pending edits are the Parameters tab's typed values and flags, the
Interactive tab's slider values, the Background graph's held terms, an edited
plan (one edit however many changes), and a changed Text document (one more).
`Apply` applies the Text document first, then the Parameters edits, then the
slider values, then the plan. A refusal brings its tab forward. So a slider
wins over a typed value on a parameter both touched.

`As ticked` runs `p.run_stage(rx.Stage("cycle", turn_on=[]))`, one stage over
exactly what is ticked. `Staged plan` runs the plan. A plan replaces the vary
flags, so a parameter you ticked by hand stays free under `As ticked` and may be
held again under `Staged plan`. The Plan tab lists those.

While the graphs are hidden, `Rwp` and `GoF` sit in the action bar, so the
answer stays in sight.

There is no Save command. Settings persist on the verb. The moment you tick a
box or drag a region it is written to the project, so there is nothing to save
on close.

### Edits not yet applied

An edit in the action bar's count stays pending until `Apply`. The window keeps
the pending edits in a recovery copy, in the application's own state directory
beside the recent list and apart from the project, as editors such as VS Code
keep theirs. The copy is written half a second after each change, and again
before the project closes. So closing the project, opening another, closing the
browser tab or stopping the server keeps them. The Text document is kept as you
typed it, comments included.

Opening the project again shows `Unapplied edits`, naming each part by where it
lives: "Not applied when the project closed on Nov 17, 2026, 12:44 AM: 1 edit
waiting at Apply, and the Text document." Only the parts present are named.
`Restore` puts them back as pending edits, and `Discard` deletes them. `Esc`
closes the dialog and keeps the copy without restoring it, and offers it again
at the next open. Edits you make before then are not kept.

If the project has been refined or edited since, for example by a fit run from
Python, the dialog adds "The project has been refined or edited since. Restored
values will replace the current ones." A Text document adds "The Text document
comes back marked out of date. Copy what you need from it, then re-read."

The copy is deleted once the edits are applied, reverted or discarded. It
follows the project through `Rename…` and `Move to…`. `Save a copy…`, and a
folder moved outside the app, leave it behind.

### How a Refine ran

A first `Refine` walks the plan in stages. A second `Refine` on a model the last
fit converged re-fits it in one stage, every free parameter at once, because
the plan's early stages exist to bring a model near its answer and this one is
there already. It runs the plan in stages again when the plan frees a parameter
the converged fit held, and when the one-stage fit is rejected.

The words beside `GoF` on the Pattern graph's title line say which happened:

| Words | Means |
|---|---|
| `In stages` | the plan ran stage by stage |
| `One stage: the model had converged` | one stage re-fitted every free parameter at once |
| `In stages: Atom position shift was held` | the plan frees something the last fit held, named here, so it ran in stages |
| `In stages: the one-stage re-fit diverged` | the one stage was tried and diverged, so the plan ran in stages |
| `In stages: the one-stage re-fit was discarded` | the one stage was tried and rejected, so the plan ran in stages |

```{image} ../screenshots/refit-pattern-light.png
:class: only-light
:alt: The Pattern graph's title line reading Last fit, Rwp, GoF and One stage: the model had converged, over the fitted pattern
```

```{image} ../screenshots/refit-pattern-dark.png
:class: only-dark
:alt: The Pattern graph's title line reading Last fit, Rwp, GoF and One stage: the model had converged, over the fitted pattern
```

The status bar reads the same words while the run is in flight. After each fit
the Console adds a comment carrying the plan line `Refinement.summary()`
prints. The Plan tab draws a one-stage re-fit as its own row after the stages,
described under [Plan](#plan).

`As ticked` is always one stage, and none of these words apply to it.

## The pattern

The `Pattern` graph draws the measured points, the last fit, the background,
a row of reflection ticks per phase, and the difference curve underneath.

```{image} ../screenshots/pattern-graph-light.png
:class: only-light
:alt: The Pattern graph after a staged run: the title line with Rwp, GoF and In stages, the legend at the plot's right, the difference strip and a row of fluorapatite ticks under the pattern
```

```{image} ../screenshots/pattern-graph-dark.png
:class: only-dark
:alt: The Pattern graph after a staged run: the title line with Rwp, GoF and In stages, the legend at the plot's right, the difference strip and a row of fluorapatite ticks under the pattern
```

### The title line

The title line says what the graph shows. It reads `Observed pattern` before
any fit, and `Last fit` with `Rwp`, `GoF` and how the run went after one. While
the Interactive or Text tab has values waiting, it reads `Preview, not refined`
with the preview's Rwp beside the last fit's. Past an Rwp of
{{ MATURITY_MAX_RWP }} it adds `Not a fit yet`. When the fitted range or an
excluded region has changed since the curves were fitted, it adds
`fitted over other channels` until the next run. Its tooltip holds the whole
line, so nothing is lost when the window is too narrow for it.

At its right are `Show all`, live only while you are zoomed in, and `⋯`, the
view menu:

| Item | Does |
|---|---|
| `Show only the data` | hides every curve but the measured points; again brings them back |
| `Set the fitted range…` | arms a drag that sets the range the next fit uses |
| `Exclude a region…` | arms a drag that leaves a region out of the next fit |
| `Fit the whole pattern` | removes the fitted range |

With no fit yet, the plot says so in one line and offers `Refine`.

### The legend and the axes

The legend sits at the plot's top right: `Observed`, `Last fit`, `Background`
and `Difference`. Each name is its curve's switch. A curve that cannot be drawn
keeps its name, greyed, with the reason in its tooltip. While a preview exists,
a `Preview` entry joins the legend, with `Show` choosing between the preview
and the last fit. A History node you compare adds an entry named for its step.
Each phase's name sits in the left margin beside its row of ticks, and a click
on it hides or shows those ticks.

Each axis is its own control. Click the intensity axis's labels for `Linear`,
`Square root` (the default) or `Log`. Click the difference axis's labels for
`Difference in esd (Δ/σ)`, `Difference in counts (Δ)` or `Cumulative χ²`. A
small mark beside each axis says which is chosen. Both choices are kept with
the project.

`Cumulative χ²` adds up the weighted misfit from the left edge of the view, so a
flat stretch is a region that cost nothing and a step is a region that cost a
lot. A curve that is a staircase with one tall step tells you where to look in a
way that no whole-pattern number can.

### Reading under the pointer

There is no tooltip box over the data; a box that covered the data was worse
than no box. While the pointer is over the plot, the status bar's right half
reads 2θ, d, then the observed, last-fit, background and difference values in
the legend's words, then the nearest reflection of each phase with its hkl and
its offset, such as `fluorapatite (2 1 1) +0.012°`. A narrow window drops the
reflections first. A vertical line marks where you are, across every pane.

### The fitted range and excluded regions

These change what is fitted, move Rwp, and are written to the project the
moment you set them. Choose `Set the fitted range…` or `Exclude a region…`
from the view menu or the plot's right-click menu. A note over the plot says
what the next drag does, and `Esc` cancels. One drag sets it and disarms.

They have to be modes because a region drag and a zoom drag are the same
gesture at every distance. There is no radius at which the app could tell them
apart.

The range and each region are then objects on the plot. Click the shading to
select one. A bar over it holds its bounds as two boxes you can type in, the
channel count (`N of M channels` for the range), and a bin to delete it. `Delete`
or `Option`-click removes the object under the pointer. A refused range or
region says why in a note beside the bar.

### Zooming

The plot holds every channel of the pattern, sent once, so a zoom fetches
nothing and zooming in shows every point the file has. Drag across the plot to
zoom: a flat drag zooms in 2θ, a tall narrow one in intensity, a box in both.
The wheel zooms about the pointer, and `Shift`-wheel, a sideways scroll or an
`Option`-drag pans. While zoomed, `‹` and `›` step the view along the pattern.
Double-click, or `Show all`, returns the whole pattern. The view stays where you
put it across an edit, a scale change and a fit that lands on the same channels.
A pattern past 150 000 channels arrives as a min/max sample, and the plot says
so.

### Saving the picture

Right-click the plot for `Copy image`, `Copy data`, `Save as PNG…` and
`Save as SVG…`. Each takes the plot as it is now, at your zoom, and the two
pictures leave your hidden curves out. File › Export offers the same picture
as `Pattern plot`.

| Item | Gives |
|---|---|
| `Copy image` | the PNG, on the clipboard |
| `Copy data` | every channel in view as tab-separated columns, which a spreadsheet pastes |
| `Save as PNG…` | the plot as a PNG file, at your screen's pixel density |
| `Save as SVG…` | the plot redrawn as vectors, for a figure you will edit |

The columns are `two_theta`, `y_obs`, `excluded` (1 for an excluded channel),
`y_calc`, `y_background`, and the difference the axis shows, and a hidden curve
keeps its column. A note beside the plot says what each press did, and says so
when a browser refuses the clipboard.

(single-peaks)=

## The Peaks graph

The `Peaks` graph frames single reflections, one window each, at the last fit's
scale. The pattern is cut into equal ranges of 2θ, and each range offers its
strongest reflection, ranked by the last fit's height above its background. A
strip across the top draws the whole pattern with each window's range shaded.
As many windows as the graph has room for are drawn. Each window's title gives
its 2θ, its hkl and its phase, and `‹` and `›` step it to the next reflection
down or up in 2θ.

Each window draws the observed points, the last fit and a residual strip below
with a ±3 esd band. `Show` switches between `Data and model` and
`Peak shape alone`, the model over its background without the data. While the
Interactive tab has values waiting, the preview is drawn over the last fit. The
y range stays the last fit's, so a peak the preview grows runs off the top of
its window. A comparison that rescaled with each drag would hide the change you
are trying to see.

Before any fit there is nothing to frame, and the graph says so. In the Peaks
and indexing workflow the same tab draws the peak fits instead
([Fit peaks](#fit-peaks)).

```{image} ../screenshots/peaks-graph-light.png
:class: only-light
:alt: The Peaks graph: a strip of the whole pattern with shaded windows, then windows on single reflections, each with observed crosses, the fitted curve, a residual strip and arrows beside its title
```

```{image} ../screenshots/peaks-graph-dark.png
:class: only-dark
:alt: The Peaks graph: a strip of the whole pattern with shaded windows, then windows on single reflections, each with observed crosses, the fitted curve, a residual strip and arrows beside its title
```

## The background

The `Background` graph draws the background on its own. The observed pattern is
greyed behind it, and the frame is set by the curve, so the peaks run off the
top. The curve is drawn at the working values, the ones the next run starts
from, and the title line says `Background at the current values`.

The shaded band is where the curve may move when the free parameters refine.
It is the curve's esd at each channel, taken through the whole covariance of
every free parameter: equation {eq}`est-derived` of
[Esds of derived quantities](../theory/esds.md#esds-of-derived-quantities),
with the background curve as the derived quantity. `rietx.gui.background`
computes it. A free scale or Biso that trades against the background
therefore widens it. The band is drawn at ±3 esd, and `Band drawn` at `×5` or
`×20` draws it wider still. A multiplier exaggerates the picture and is not a
probability. The band is linearised at the current values, so before a fit
converges it describes the curvature there and nothing more. With no background
term free there is no band, and the tooltip on `Band drawn` says why. The route
behind it is `GET /api/background`.

```{image} ../screenshots/background-graph-light.png
:class: only-light
:alt: The Background graph after one fit: the greyed pattern behind a falling background curve with a narrow band, Chebyshev and the band's multiplier on the title line, and the terms slider and Hold at last fit chips under the plot
```

```{image} ../screenshots/background-graph-dark.png
:class: only-dark
:alt: The Background graph after one fit: the greyed pattern behind a falling background curve with a narrow band, Chebyshev and the band's multiplier on the title line, and the terms slider and Hold at last fit chips under the plot
```

`Type` on the title line chooses `Chebyshev` or `P-spline`. The controls under
the plot follow it.

| Type | Control | Does |
|---|---|---|
| Chebyshev | `Terms` | the number of terms, 2 to 16 |
| Chebyshev | `Hold at last fit` | one chip per term; a held term keeps its value from the last fit, and no plan stage frees it until it is released |
| P-spline | `Stiffness` | the penalty's weight λ, in five steps from 0.01 to 10⁶; larger is stiffer |

`Type`, `Terms` and `Stiffness` apply at once, each as one history node. A held
term is a pending edit, so the band redraws at once as the hold would leave it
(`Background preview` on the title line) and `Apply` writes it. A hold is
`Refinement.hold`, and a release `Refinement.unhold`. The Parameters tab offers
no switch per coefficient, since one coefficient alone means little.

(the-3d-view)=

## The Structure graph

The `Structure` graph draws the cell in 3D. The server computes the geometry,
and the browser draws it with rietx's own WebGL2 renderer, so every sphere,
ellipsoid and stick is exact at any zoom. The title line reads
`Structure at the current values`, or `Preview, not refined` while the
Interactive tab moves a position or the cell.

```{image} ../screenshots/structure-graph-light.png
:class: only-light
:alt: The Structure graph: fluorapatite's cell in balls with PO4 tetrahedra, Look down a b c and Balls or Ellipsoids on the title line, and the colour key with a switch per species and per polyhedron formula
```

```{image} ../screenshots/structure-graph-dark.png
:class: only-dark
:alt: The Structure graph: fluorapatite's cell in balls with PO4 tetrahedra, Look down a b c and Balls or Ellipsoids on the title line, and the colour key with a switch per species and per polyhedron formula
```

On the title line, `Look down` `a`, `b` or `c` turns the view down that axis,
and `Balls` or `Ellipsoids` chooses how atoms are drawn. A project with two
phases or more adds a menu choosing the phase. Under the title line is the
colour key, one switch per species, then `Polyhedra` and one switch per
polyhedron formula. The view menu, `⋯`, holds `Reset view`, `Drawing…`,
`Save image…` and `Copy image`.

The projection is parallel and there is no axis box, so the cell's own a, b, c
edges are the frame of reference. Drag to rotate (a free trackball),
`Shift`-drag or right-drag to pan, and scroll to zoom. Double-click resets the
view. The status bar names the atom or bond under the pointer.

Click an atom to select it. Its bar holds `Show coordination`, which draws
that atom's environment alone: its shell among every element, as Daams and
Villars (1993) draw an atomic environment. `Show every atom` ends it. The same
two are on the right-click menu.

In ellipsoid mode each anisotropic site also shows its three principal
ellipses, the rings of an ORTEP drawing. An isotropic site shows none, because
its axes point nowhere in particular. Where a site displaces equally in two
directions, as on a threefold or higher axis, two of its rings could sit at any
angle round the third. One of them is drawn through the lattice vector nearest
their plane, and each symmetry copy of the site shows the copy of those rings.
Every machine draws the same picture.

Ball mode also draws coordination polyhedra: the shape the nearest anions make
around a cation, such as SiO₄ or AlF₆. Shells of four to six ligands are drawn
by default, which are the tetrahedra and octahedra of a framework. Larger
shells, such as NAC's CaF₈, start switched off. A species with two shapes, such
as a CaO₆ site beside a CaO₈ one, has two switches. A formula whose ligands
would take the picture past the 400 atoms the viewer draws keeps its switch,
greyed out, and its tooltip says why. `Polyhedra` is held per mode, so
polyhedra start on in ball mode and off in ellipsoid mode, where the faces would
cover the ellipsoids. A drawn polyhedron takes the place of its centre's
sticks. It also brings the ligands it needs outside the cell, and they go when
it is switched off. A centre outside the cell carries no polyhedron, so it is
drawn only while its site's polyhedra are off, as in VESTA. Pointing at a face
names the polyhedron, its ligand count, its mean distance and its gap. When a
second gap is nearly as large and would close a shell of its own, the status bar
names it too, as `next gap ×1.15 after 4`. Brunner and Schwarzenbach (1971)
call two such gaps approximately equal, and the shell drawn is then a choice
the data barely makes.

A centre is a metal, or a non-metal bonded to a more electronegative one, as P
is in PO₄. A ligand is any other non-metal except hydrogen. A non-metal bonded
to a metal and to one more electronegative atom is a ligand too, as the C of a
cyanide or a carbonyl is. The ligands are searched out to three times the
nearest one's distance. An atom bonded to one of the centre's own ligands, and
lying behind it, is part of that ligand and is left out, as a cyanide's N is.
The shell ends at the largest jump in the sorted distances. It is drawn only
when that jump is at least 1.15 times, every ligand is a corner, and the centre
is inside. On 21 test phases, from spinel to gypsum, this draws the picture a
chemist would, and Prussian blue's C-bonded iron draws FeC₆. It does not cover
three cases:

- An intermetallic has no anions, so it draws no polyhedra.
- A split site draws none. That is a shell holding two partly occupied ligands
  closer to each other than to the centre.
- A split pair can still get a stick. Two non-metals closer than 0.7 times
  their radius sum are read as one atom over two positions: no stick joins
  them, and neither makes the other a cation. With a metal in the pair, the
  bound is 0.5, since uranyl's U=O sits at 0.67. Two partly occupied non-metals
  further apart lose their stick when they sit closer to each other than to an
  atom both are bonded to, as a disordered nitrate's O do round Na. A pair that
  meets no test keeps its stick, as Prussian blue's C and a vacancy's water O
  do, and Ag β-alumina's Ag and O4 do at 0.6 to 0.7 of their radius sum. A
  file's disorder groups settle those, where it has them.

`Drawing…` opens the drawing choices:

| Choice | Does |
|---|---|
| `Probability`, `Size` | in ellipsoid mode, the probability the surfaces enclose, and a drawing multiplier from ×1 to ×4 |
| `Bonds up to` | the bond threshold, ×0.90 to ×1.40 of the summed covalent radii |
| `Centres`, `Corners` | one chip per element for the atoms a polyhedron is drawn round, and for the atoms at its corners |
| `Major alternative only` | for a file with disorder groups, each assembly's most occupied group alone |
| `Images outside the cell` | atoms close outside the cell |
| `Depth cue` | fades each surface toward the background with its distance |
| `Fill planar rings` | fills each ring of five or six bonded atoms within 0.1 Å of one plane |
| `Default` | puts every choice back |

A CIF that states disorder groups is drawn with every alternative, and the
viewer reads the groups. It draws no stick between two sites the file says are
never occupied together, and no polyhedron holding both.
`Major alternative only` leaves the others out. A group with a minus prefix is a
site disordered about a special position: its symmetry copies are its
alternatives, and that choice leaves them all drawn.

`Centres` and `Corners` override the rule, as Mercury's central and ligand
element lists override its own. Both start as the rule picks them. Any element
may go in either, so F at the centre with Ca at the corners draws fluorite's
anion-centred FCa₄. Cs at the centre with Cs and Cl at the corners finds
CsCl's 14-atom environment, and its switch starts off, as every shell of more
than six does. An intermetallic's environments are asked for the same way.
`Default` goes back to the rule, and so does a change of phase.

`Depth cue` makes the near layer stand out from the far one in a still picture.
`Fill planar rings` draws a translucent grey face. Flat is all the fill says:
coordinates cannot tell an aromatic ring from any other flat one. The viewer
draws one cell, so a ring that crosses the cell's boundary stays open; a block drawn by
`render_structure` closes it. Both start off.

`Save image…` renders the picture again, 3000 pixels on its long side, with the
a, b, c letters drawn in. That is a 17 cm figure at 300 dpi with room to crop.
`Transparent background` leaves the background out, and the depth cue with it,
since there is nothing to fade toward. File › Export offers the same picture as
`Structure image`.

Two things here will mislead you if nobody says them:

- The bond threshold is a drawing threshold rather than chemistry. Bonds are
  drawn at a fraction of the sum of covalent radii, and no single value is right
  for both an ionic solid and an organic. LaB₆ at the default draws every La–B
  contact and looks like a cage; one step of `Bonds up to` down and the B₆
  octahedron appears. No stick joins a metal to a cation at any threshold, so
  forsterite's Mg is never joined to the Si of its SiO₄ neighbours.
- The ellipsoids are a diagnostic. Their axes are refined quantities, so a
  background flexible enough to imitate the peaks arrives here as balloons,
  while improving Rwp. A non-positive-definite tensor arrives as a flat disc,
  and the status bar gives the reason when you point at it. Six
  ordinary-looking numbers in the parameter table are obvious in the picture.

`Size` is a drawing multiplier, and no ellipsoid stands above 100 %. A figure
exported at a multiplier other than 1 is not an ORTEP-quotable surface. The
title line prints both numbers, as `Ellipsoids at 50 %, drawn ×1.50`, so it
cannot be quoted as one by accident.

Element colours are chosen per phase rather than per element, so the same
element can be drawn in two colours in two phases. The familiar assignments
never move; the rest are separated against whatever else is in that phase.

## Parameters

Every parameter the model has, grouped the way a refinement is read. Each phase
has a band headed by its name, its space group and its crystal system, and a
count of what is free in it. The instrument follows in a band of its own, and
user variables after it where the project has any. The links under the filter
jump to a band.

Inside a phase, single parameters such as `Scale` come first. The groups follow
in the order a refinement frees them: `Cell`, then `Size and strain`. The atoms
come last, in a table with one row per atom: the label, the species, the
Wyckoff letter, x, y and z, the occupancy and Biso. The instrument band lists
the zero shift and the displacement first, then `Background`, `Peak shape`,
`Axial divergence` and `Source and geometry`.

The `Cell` group shows only the edges and angles the space group leaves free.
The rest fold into one line, such as `a = b, α = β = 90°, γ = 120°` for a
hexagonal cell. Press that line to see the held rows behind it.

A box stands beside each parameter it frees, and nowhere else. A group's
heading has a box that frees or fixes every member at once; it shows a dash when
only some are free. The atom table's column headings carry the same kind of box
for every position, every occupancy and every Biso. An atom's position has one
box per direction its site allows, beside the coordinate that direction moves.
With `Staged plan` chosen in the action bar, a group shows the plan stage that
frees it in place of its box.

A row that cannot be freed has no box. It carries a mark naming the reason it is
held: it is locked by symmetry, tied to another parameter, fixed by the
intensity mode, or needs a held cell. Press the mark for the reason in the
package's own words.

The padlock is `hold`. A held parameter stays fixed even when a plan stage's
glob names it, which `vary=False` alone does not do. An atom with a free site
has a padlock beside its Wyckoff letter, which holds its whole position. A
plain row shows its padlock in the box's place while it is held.

Press a number to edit it. The editor opens over the number, wide enough for
the whole value, so nothing else moves. `Enter` keeps the value, and `Esc` drops
it. It opens in full, so `4.1568(2)` opens as `4.15678`. Unchanged text is no
edit. Below the editor, `Limits` sets the value's lower and upper limit, and
`Restrain` adds a restraint toward a target with a σ. A value at or near one
of its limits is drawn in another colour, with a mark on that side.

To edit several values at once, press them with `⌘` held (`Ctrl` off a Mac),
or press one and then another with `Shift` held to take every value between
them in the same column. Press any of the picked values and type: the value
goes to all of them.

The filter box (`/`) narrows the tab. Type a word, or a glob such as
`phases.*.cell.*`; a bare word matches anywhere in a name. The count beside it,
such as `20 free of 81`, counts what is shown. `⋯` beside it frees or fixes
everything the filter matches in one `set_vary` call, which is one history
node, and so do `f` and `x`.

Edits wait until `Apply`, or until a refine applies them first. The action bar
counts them.

```{image} ../screenshots/parameters-light.png
:class: only-light
:alt: The Parameters tab: a band for fluorapatite with its space group, the Scale row, the Cell group with its folded symmetry line, Size and strain, and the atom table with one row per atom
```

```{image} ../screenshots/parameters-dark.png
:class: only-dark
:alt: The Parameters tab: a band for fluorapatite with its space group, the Scale row, the Cell group with its folded symmetry line, Size and strain, and the atom table with one row per atom
```

### Changing the model

A value goes through the parameter table: a lattice parameter, an occupancy, a
Biso or a profile term. A species, a label, an atom added or removed, the
geometry or the space group changes what the table contains, so it goes as a
whole validated model and is offered on a menu.

| Where | Item | Does |
|---|---|---|
| a phase band's `⋯` | `Rename…` | renames the phase |
| | `Change space group…` | a dialog that previews what the change would invalidate before it commits |
| | `Add atom…` | a label, a species and x, y, z |
| | `Replace from CIF…` | replaces the whole structure, every phase, with a CIF's |
| an atom row's right-click menu | `Rename…`, `Change species…` | the atom's label and species |
| | `Anisotropic ADPs` | switches the atom between Biso and anisotropic displacement parameters, whose rows open under the atom |
| | `Delete` | deletes the atom; so does `Delete` on a selected row |
| the instrument band's `⋯` | `Source and geometry…` | the Instrument dialog |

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
once. A field's row follows what it describes, whatever its dot-path. The axial
apertures are drawn with the profile they shape. There is no Z; GSAS and
FullProf spell the profile letters differently, so match the physics (size
varies as 1/cos θ, strain as tan θ) and never the letter. The refinable profile
values themselves (U, V, W, X, Y, the zero shift, the displacement) are rows of
the instrument band.

## Interactive

Sliders for the values you would adjust by hand before a fit: the scale and
lattice parameters a, b and c of each phase, the zero shift and specimen displacement, the axial
apertures, and the peak-width terms. Each parameter the table could free gets
one. A tied, locked or force-fixed parameter gets none, so under a hexagonal
cell `b` follows `a` and has no slider. Atom positions, occupancies, Biso, cell
angles and the background are left to the Parameters tab.

Moving a slider changes nothing in the project. The graphs redraw at the new
values through `POST /api/preview`, and the title line says `Preview, not
refined` with the preview's Rwp beside the last fit's. The values wait in the
action bar like a Parameters edit. `Apply` writes them as one `set_values`
history node, `Apply and refine` writes them and runs, and `Revert` drops them.
The sliders start from the head's values, so a typed Parameters edit is not
drawn in the preview until it is applied.

A drag asks the server for one preview at a time. While one is out, only the
newest position waits, so a fast drag never queues behind itself. On a pattern
past 150 000 channels the preview is drawn on the same thinned channels as the
pattern.

Each slider opens on a range set by the last fit:

| Parameter | Range | Track |
|---|---|---|
| a phase scale | half to double | logarithmic |
| a lattice parameter a, b or c | the change that moves the highest-angle peak by two peak widths | linear |
| the zero shift | two peak widths either way | linear |
| the specimen displacement | 0.1 mm either way | linear |
| the axial apertures | 0 to three times the value, or to 0.05 | linear |
| a Gaussian width term (U, V, W, size, strain) | a quarter to four times | logarithmic |
| a Lorentzian width term (X, Y, size, strain) | half to double | logarithmic |

A Gaussian term is in squared degrees, so a quarter to four times its value is
half to double the peak width. A term at zero opens on a linear track one peak
width wide. Every range stops at the parameter's own bounds. Click the
parameter's name to set `From`, `To` and the `Scale` (`Linear` or
`Logarithmic`) yourself. A range you set is kept when a fit moves the values,
and `Default` gives the measured one back.

Click the number to type a value, which opens in full. `Enter` takes a change
and `Esc` leaves it. It reads `1.5×10⁻³` too. A value outside the parameter's
bounds is refused with the bound it crossed. Each number keeps one format for
its whole range, so the digits stay put while you drag. `↺` puts one slider
back at the last fit, and the mark on the track shows where that is.

```{image} ../screenshots/interactive-light.png
:class: only-light
:alt: The Interactive tab, with sliders grouped under the phase name and Instrument, each showing its parameter name, its value and a track with the last fit marked
```

```{image} ../screenshots/interactive-dark.png
:class: only-dark
:alt: The Interactive tab, with sliders grouped under the phase name and Instrument, each showing its parameter name, its value and a track with the last fit marked
```

## Plan

The stage list, and what each stage will actually do.

The tab resolves the plan against the real parameter table and shows, per
stage, how many parameters are free and the stage's Rwp from the last run.
That resolution is the real verb and not a preview. It is the same call the fit
makes, so the ties, the locks and the mode's force-fixes shown are the ones you
will get.

The plan reads top to bottom, one stage to a row. Each row holds:

- a handle. Drag it to move the stage, or focus it and press the up and down
  arrow keys.
- the stage's name, which you can type over.
- the stage's count of free parameters and its Rwp. Press it to open what the
  stage frees: `Freed here`, `Fixed here`, `Already free`, and
  `Matched and held` with the reason on each path.
- `⋯`, with `Run this stage`, `Stage settings…` and `Delete stage`. A
  right-click on the row opens the same menu. `Run this stage` (`.`) runs that
  one stage from where the model stands and keeps what you freed by hand. It
  applies the pending edits first, as `Refine` does.
- a bin, which deletes the stage. The last stage cannot be deleted.
- a `Free` row of what the stage frees, each with a `×`, and `+ Add`.
- a `Fix` row of what the stage fixes, with its own `+ Add`. The stage fixes
  these after it frees its own, so a stage that frees `phases.*` and fixes
  `phases.*.atoms.*.biso` frees all of the phase but its displacements. A
  parameter stays fixed until a later stage frees it again.

`+ Add` opens a picker with a search box and three sections: `Glob`, for a
pattern you type, `Groups` and `Parameters`. Its `Free` and `Fix` switch says
which row it adds to. Fix offers only what is free by that stage.

Under the last stage the tab names the closing stage every plan ends with. It
frees every stage's globs once more, on peak windows that drop 0.10% of each
peak, and its Rwp is the answer's. When a stage fixes a parameter that no later
stage frees again, the closing stage keeps it fixed and says how many it
keeps. The plan's `closing` line in the text document sets the fraction, and
`none` removes the stage. Under it, `Never freed` lists what no stage frees.

After a one-stage re-fit ([How a Refine ran](#how-a-refine-ran)), a `One stage`
row stands after the stages, drawn like the closing stage, and carries the Rwp.
The stage rows keep their counts and leave Rwp blank, since that run did not
visit them.

```{image} ../screenshots/plan-ladder-light.png
:class: only-light
:alt: The Plan tab after a staged run: the plan's name, then one row per stage with a handle, its name, its count of free parameters, its Rwp and its Free row, and the closing stage last
```

```{image} ../screenshots/plan-ladder-dark.png
:class: only-dark
:alt: The Plan tab after a staged run: the plan's name, then one row per stage with a handle, its name, its count of free parameters, its Rwp and its Free row, and the closing stage last
```

```{image} ../screenshots/refit-plan-light.png
:class: only-light
:alt: The Plan tab after a one-stage re-fit: the stage rows with their counts and no Rwp, then a One stage row carrying the Rwp, then the closing stage
```

```{image} ../screenshots/refit-plan-dark.png
:class: only-dark
:alt: The Plan tab after a one-stage re-fit: the stage rows with their counts and no Rwp, then a One stage row carrying the Rwp, then the closing stage
```

The plan's name at the top opens the plan menu: the presets, `Save as new
plan…`, `Revert to the saved plan`, and `Plan settings…`, which holds the
correlation guard's threshold. A preset that does not fit the project's mode is
greyed, with the reason. `+ Stage` adds an empty stage at the end.
`Stage settings…` holds the stage's iteration budget, stopping tolerance, Le
Bail cycles, seeds, restraint weight and peak-window margins.

An edit to the plan waits in the action bar as one pending edit. `Apply` stores
it, `Revert` drops it, and `Refine` stores it before running. A plan replaces
the vary flags rather than continuing them, so a row you freed by hand that no
stage names is held. The tab lists those rows as `N you freed by hand, held by
the plan`.

The counts describe the plan the server holds. After an edit, the stages above
the first change keep theirs, and every stage from that change down reads `not
applied` until you apply. `⌘Z` and `⇧⌘Z` undo and redo while the cursor is
outside a text field.

## Text

The whole project as one text document: settings, plan, and every parameter
row, where `@` frees a parameter and a bare value holds it. It is the fastest
way to free thirty things at once, and the only tab where a rectangular
selection (`⌥`-drag) makes sense. The format aligns its columns for that
reason.

The title line names the file, such as `fap.rxt`, and its state: `in sync`,
`edited`, `checking…`, or how many lines could not be read. A changed number is
a pending edit, as in Parameters, and previews on the graphs as a slider does.
Edited lines are highlighted, and a line rietx cannot read is underlined and
listed under the editor with its line number. The action bar's `Apply` applies
the document, and inside the editor `⌘⏎` does.

The normative description of the format is in [](gui-power.md). Two facts about
using it belong here:

- There is no merge and no force-apply. If the project moved under your buffer,
  the tab says so and offers `Re-read`, and you apply your edit again. Your
  stale document also carries the old value of every row you did not touch, so
  applying it anyway would silently revert them.
- Comments do not survive a re-render, because a document regenerated from the
  project has one authority and storing your comments would make two. The tab
  warns when you have added some.

## Console

The `Console` tab of the bottom panel. Every action prints as a block: its time,
then the Python call that would have done the same thing behind a `>>>`
prompt, then what came back. A refusal prints in the verb's own words. A run's
engine events fold under the call that started it, into one line you can open.
After each fit a comment carries the plan line `Refinement.summary()` prints.

`Copy` copies the calls alone, one per line, as a script. `Follow` appears when
you scroll away from the newest line, and takes you back to it. When the
server's event ring of 4096 frames overflows, a line says how many frames were
dropped. File › Export › `Console as a Python script` writes every call since
the page loaded.

## History

Every state the refinement has passed through, one row a node, newest at the
bottom. The tab's label counts the nodes. What this tab changes is what you are
free to try.

### Graph and Table

`Graph` and `Table`, at the right of the tab strip, are two views of the same
nodes. `Graph` opens first.

`Graph` draws the tree as lanes beside the rows. A lane is where the tree
divided: an edge runs down its lane, and a branch leaves it with a rounded
corner. There are no named branches here and no moving refs. With more lanes
than the palette has hues a colour repeats, and that repeat is a collision you
can see. Each row gives the node, its step and its Rwp.

`Table` lists the same rows with their numbers: `Node`, `Step`, `Rwp`, `GoF`,
`Free` and `When`.

A step reads `Start` for the root, the stage's name for a fit, or what an edit
did, such as `free 3 paths` or `set 2 values`. A node's name and note follow it.
The current node is marked `current`.

```{image} ../screenshots/history-graph-light.png
:class: only-light
:alt: The History tab's Graph view: rows of nodes with a second lane leaving the first with a rounded corner, each row with its step, Rwp, Compare and Restore, and the selected node's details at the right
```

```{image} ../screenshots/history-graph-dark.png
:class: only-dark
:alt: The History tab's Graph view: rows of nodes with a second lane leaving the first with a rounded corner, each row with its step, Rwp, Compare and Restore, and the selected node's details at the right
```

```{image} ../screenshots/history-table-light.png
:class: only-light
:alt: The History tab's Table view of the same tree: columns Node, Step, Rwp, GoF, Free and When, with Compare and Restore on each row
```

```{image} ../screenshots/history-table-dark.png
:class: only-dark
:alt: The History tab's Table view of the same tree: columns Node, Step, Rwp, GoF, Free and When, with Compare and Restore on each row
```

The pictures above are the state this section is about. The plan was run, then
run again from the `disp` node, and the two lineages sit side by side.

### Compare, Restore and the details

Click a row to read its details at the right: the call that made it, its
status, iterations, free count, Rwp and GoF, when it was made, its note and its
diagnostics. After a Le Bail run that alternated, the details say which pass of
the alternation the node belongs to and whether the fit kept it.

Two buttons sit on every row but the root:

- `Compare` overlays that node's fit on the Pattern graph, recomputed at its
  own values, with its own legend entry. Press it again to take it off.
- `Restore` loads that node's values as pending edits. Nothing changes until
  `Apply`, and `Revert` drops them as it drops any edit. Where the node's model
  differs from the working one (an atom added, a phase removed), Restore cannot
  express the difference as values, says so, and offers `Make current`.

### A node's menu

Right-click a row for the rest. Each item's tooltip says what the click does,
with the Python call on its second line, and the Console echoes the call.

| Item | Does | Python |
|---|---|---|
| `Compare values…` | shows which values differ from the current state | `p.history.diff(…)` |
| `Make current` | makes this node the working state now | `ref.checkout(…)` |
| `Branch from here…` | starts a new lane from this node, under a name | `ref.branch(…)` |
| `Name…` | names the node | `history.tag(…)` |
| `Note…` | attaches a note | `history.annotate(…)` |

`Compare values…` opens the comparison beside the list. It reads the Rwp and
the free count of both nodes, then one row per differing parameter: `Parameter`,
the two values, `Δ` and `Δ %`. Each side is printed at its own family's number
of decimal places, and the percentage is taken against the first value. A
filter box narrows the rows, a menu at the top chooses the node compared
against, and `×` goes back to the details. Only Rwp is coloured for direction:
a parameter difference has no good direction, and colouring one would be a
claim. In a narrow window the comparison takes the list's place.

`Make current` throws away the fitted curves, as any checkout does, and the
graphs redraw at the node's values. The history is append-only, so exploring it
cannot lose anything: making an old node current deletes nothing, and the newer
nodes stay in the tree.

### When to branch

A Rietveld refinement is a sequence of decisions that are hard to unmake. Free
the wrong thing early and the fit slides into a minimum that looks fine and is
wrong, and by the time the difference curve says so you have made ten more
decisions on top of it.

Branching turns that into an experiment you can run twice:

- Before a decision you are not sure of, branch, try it, and compare against the
  state you left. Freeing anisotropic displacement parameters, adopting a
  candidate cell and turning on preferred orientation are all that kind of
  decision. The comparison is the point: a correction that improves Rwp while
  moving a cell by 1000 ppm has told you something, and you can only see it
  beside the other answer.
- When two explanations both fit, run both. The report will already have told
  you it could not separate them; a branch each is how you find out whether they
  disagree about anything you care about.
- Before anything irreversible in the model, such as a space-group change or a
  replaced structure, because `Make current` restores the parameter count and
  not only the values.

## Report

The `FitReport` rendered, in the bottom panel. The count at the right of the
status bar, such as `2 findings`, is the last fit's errors and warnings plus
what reading the project found, and a click on it opens this tab.
[](../concepts/report.md) is what the statements mean; five things about this
tab will otherwise be misread.

```{image} ../screenshots/report-light.png
:class: only-light
:alt: The Report tab: the summary sentence, the head line with Rwp, GoF and the region count, the diagnostics folded to their codes, and the suggestions with their Apply buttons
```

```{image} ../screenshots/report-dark.png
:class: only-dark
:alt: The Report tab: the summary sentence, the head line with Rwp, GoF and the region count, the diagnostics folded to their codes, and the suggestions with their Apply buttons
```

The tab opens with the summary sentence and a head line: Rwp, GoF, how many
regions the statements cover, and counts of unindexed and unobserved peaks.
`Diagnostics on open` lists what reading the project repaired or assumed: a
scan reordered, rows dropped, intensities rescaled, or a parameter range
restored to an old log or left off. Each changes the next fit, so it shows
before any fit. `Fit diagnostics` lists the result's own. Errors come first and
open in full. Every other row folds to its code, paths and the purposes it is a
warning under. Then come `Suggestions`, `Worst regions` and
`Peaks with no partner`. A 2θ in any of them frames that window on the Pattern
graph. Trends, attribution, texture and strain sit under `Advanced`.

- A suggestion with no `Apply` button is still a suggestion. Four of the action
  kinds are advice, and the note beside them is the deliverable. The
  background-flexibility pair is the case to watch: a more flexible background
  lowers Rwp while biasing displacement parameters up and scales down, so there
  is no honest one-click version.
- A greyed suggestion giving a veto's reason is the engine agreeing with you and
  having already handled it. It looks like a refusal and is the opposite.
- `Could not rule out` is the headline. Where two explanations fit the misfit
  equally well, the report names both and caps its confidence rather than
  choosing. On the package's own test case, applying a zero-shift correction to
  a fit whose cell was wrong improved Rwp from 21.6 % to 9.3 % by putting the
  error in the wrong parameter, and the report had said so in advance.
- The predicted Δχ² is one number for the whole report and it is not a bound.
  The tab prints it once, over the suggestions, and it cannot be used to rank
  them.
- `Apply` runs one stage, so it takes the same path as the Plan tab's
  `Run this stage` and records one history node. A note then reads
  `Applied` with the predicted and observed Δχ², and `Undo` puts the project
  back where it stood. Undo is a checkout, which throws the fitted curves away
  for the same reason `Make current` does.

(peaks)=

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
line on the pattern.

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

(indexing)=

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
stays, muted, and its `refuted` names the reflections that refute it. The class
the gate picks carries `rietx's pick`. The teaching point is the package's own.
The extinction symbol is what a powder measures, and a single space group out of
a class is a convention you choose rather than a measurement the table made.
Choose a class, then a group in it under `Adopt in`.

`Adopt as a Pawley start` turns the candidate into a structure-free scaffold in
Pawley mode. Every candidate can be adopted. Beside the button is
`rietx's pick` with its grade, or, for any other row, its grade and caveats,
which the adoption writes into the history node's label. `Apply` adopts it and
returns to the Refinement workflow.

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
beside files that do not, which fits the series under two weightings.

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

Refine the walk's first pattern alone, and the series starts from that result.
The step names the model, the plan and the 2θ range, and after the fit its Rwp,
GoF, iterations and warnings. It says when the fit no longer matches the first
pattern, the model or the settings. `Open in Refinement` opens the first pattern
in the Refinement workflow, where it is the project's own pattern.

### Run

Each fit as it lands, with a progress bar and the fit in flight. The table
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

`Converged` counts the fits. `Largest walk gap` gives the largest disagreement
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
per pattern, as File › Export's series table does.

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
added, before any run.

Under all three is a strip along the series. Drag along it, or use `←` and `→`,
to step through the patterns. A pattern that failed,
stayed unrecovered or was reseeded draws a line through the strip, solid,
dashed or dotted, and a row counts each fit's warnings. Its axis label switches
the graphs between the series axis and the pattern's place in the list. `⌃`
opens every number per pattern. Right-click `Trends` or `Map` to save or copy
the picture.

A series does not persist. Its patterns are staged uploads and its answer lives
in the session, so closing the project loses the staged list and the results.
`Save table…` before you close it.
