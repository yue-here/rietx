# The GUI panel by panel

This page covers the GUI's whole window, part by part: what each tab and
workflow is for, and the handful of things about it that the screen cannot say
about itself.

The [GUI tutorial](../start/gui-quickstart.md) runs one fit and reads it.
Read this page beside the app. Every control has a
tooltip, on a short hover or from the keyboard. It says what the control does,
with its key on a second line. A dotted underline means a definition is one click away, and the
popover it opens is generated from the same help corpus as the
[parameter map](parameters.md) and the [diagnostic codes](diagnostics.md). Each
tab strip ends in a `?`, which opens a short note on the tab that is up. Its
foot holds `Open in the manual`, which links to the tab's section here, and
`Show all commands ⌘K`, the command palette's key. What is written here is the part no tooltip can
hold: why a control behaves as it does, and when you should reach for it.

## The shape of the window

A bar along the top, the graphs on the left, the model on the right, a bottom
panel under both, and a status bar along the foot.

- The top bar holds the two panel toggles, the workflow menu, the project's
  name with its File menu, and Settings.
- The graphs have their own tab strip: `Pattern`, `Peaks`, `Background` and
  `Structure`. A workflow may show other graphs: the Series workflow shows
  `Pattern`, `Trends` and `Map`.
- The model shows `Parameters`, `Interactive`, `Plan`, `Text` and `History` in
  the Refinement workflow, over the action bar.
  Another workflow replaces them with its steps.
- The bottom panel holds `Console` and `Report`. It opens hidden.
  The button at the right of its tabs maximises it over the graphs and the
  model, and restores it. `Refine` stays in reach.
- The status bar starts with `>_`, which opens the bottom panel, then the run in
  flight with `Stop`, or what the last run did. Its right end
  counts the last fit's errors and warnings, and reads values off the plot under
  the pointer.

A filter you typed, an edit you have not applied and a half-typed text buffer
all survive a look at another tab.

`⌘B` hides or shows the graphs, `⌥⌘B` the model and `⌘J` the bottom panel.
One of the graphs and the model always stays, so the toggle
of the last one showing is disabled. What is hidden or maximised is not kept.
The width of the model and the height of the bottom panel are kept with the
project, and double-clicking a sash resets it. The model opens wide enough for
the project's atom table, and at least 785 px wide. In a wide window it also
leaves room for refined coordinates, which are longer. The graphs keep their
floor, so in a narrow window the table scrolls sideways. The Peaks and indexing
workflow opens the model at 952 px for its candidate table. A width you dragged
wins over both.

Below an 852 px window the graphs and the model cannot both meet their floors,
382 px of graph and 470 px of model, so they stack. The graphs go on top and
the model below, and the sash then drags up and down. The floors follow
Settings' density: at Reading the window stacks below 890 px, and at Compact
below 815 px.

A stacked window has the tabs as icons down its left side, the graphs' first. A
click on the current icon hides its panel. If short too, it shows one panel.

[The GUI's menus and action bar](gui-menus.md) covers the top bar, its
File menu and Settings, and the action bar under the model.

## Common jobs

| Job | Where | How |
|---|---|---|
| Open data | the start screen, or the File menu | `New project…` takes a data file and any CIFs; `Open…` opens a `.rex` folder; [the tutorial](../start/gui-quickstart.md#then-your-own-data) walks the dialog |
| Set up the model | [Parameters](#parameters) | a phase band's space group and method change on a click; the instrument band's `⋯` opens `Source and geometry…` |
| Choose what refines | [Parameters](#parameters) or [Plan](#plan) | tick boxes for `Refine ticked`; stages for `Run plan` |
| Refine | the action bar | `Refine ticked`, `⌘⏎` or `r`; or `Run plan`; [How a Refine ran](gui-menus.md#how-a-refine-ran) says what it did |
| Read the result | [the Pattern graph](#the-pattern) and [Report](#report) | the title line's Rwp and GoF, the difference curve, then the findings count in the status bar |
| Undo | anywhere outside a text field | `⌘Z`, described below |
| Try something and compare | [History](#history) | click a step, `Make current`, then refine; `Compare` draws any other over it |
| Export | the File menu | `Export`, described in [The File menu](gui-menus.md#the-file-menu) |

### Undo

`⌘Z` and `⇧⌘Z` undo and redo while the cursor is outside a text field. `⌘Z`
takes back the pending edits first, newest first. After them it takes back
applied edits and refinement runs, one at a time. Each step checks out the node
before the edit or the run, so the project goes back to where it stood. `⇧⌘Z`
checks the later node out again. Nothing leaves the history. At a merge, `⌘Z`
goes to the node the merge was made on. A move you make in History is not
undone. `⌘Z` steps back from the node History moved to.

## The pattern

The `Pattern` graph draws the measured points, the last fit, the background,
a row of reflection ticks per phase, and the difference curve underneath.

```{image} ../screenshots/pattern-graph-light.webp
:class: only-light
:alt: The Pattern graph after a staged run, with its title line, legend, difference strip and ticks
```

```{image} ../screenshots/pattern-graph-dark.webp
:class: only-dark
:alt: The Pattern graph after a staged run, with its title line, legend, difference strip and ticks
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
and the last fit. A History node you compare adds an entry with its number and step.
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

While the pointer is over the plot, the status bar's right half
reads 2θ, d, then the observed, last-fit, background and difference values in
the legend's words, then the nearest reflection of each phase with its hkl and
its offset, such as `fluorapatite (2 1 1) +0.012°`. A narrow window drops the
reflections first. A vertical line marks where you are, across every pane.

### The fitted range and excluded regions

These change what is fitted, move Rwp, and are written to the project the
moment you set them. Choose `Set the fitted range…` or `Exclude a region…`
from the view menu or the plot's right-click menu. A note over the plot says
what the next drag does, and `Esc` cancels. One drag sets it and disarms.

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
`Save as SVG…`. Each takes the plot as it is now, at your zoom, and the
pictures leave your hidden curves out. The PNG is at your screen's pixel
density, and the SVG is redrawn as vectors for a figure you will edit.
`Copy data` copies every channel in view as tab-separated columns:
`two_theta`, `y_obs`, `excluded` (1 for an excluded channel), `y_calc`,
`y_background`, and the difference the axis shows. File › Export offers the
picture as `Pattern plot (PNG)…`.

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
([Fit peaks](gui-workflows.md#fit-peaks)).

```{image} ../screenshots/peaks-graph-light.webp
:class: only-light
:alt: The Peaks graph: an overview strip, then windows on single reflections
```

```{image} ../screenshots/peaks-graph-dark.webp
:class: only-dark
:alt: The Peaks graph: an overview strip, then windows on single reflections
```

## The background

The `Background` graph draws the background on its own. The observed pattern is
greyed behind it, and the frame is set by the curve, so the peaks run off the
top. The curve is drawn at the working values, the ones the next run starts
from.

The shaded band is where the curve may move when the free parameters refine.
It is the curve's esd at each channel, taken through the whole covariance of
every free parameter: equation {eq}`est-derived` of
[Esds of derived quantities](../theory/esds.md#esds-of-derived-quantities),
with the background curve as the derived quantity. `rietx.gui.background`
computes it. A free scale or Biso that trades against the background
therefore widens it. `Band ± 3 15 60 esd` sets the band's half-width: 3 esd by
default, or 15 or 60 esd to see a thin band. A
wider band exaggerates the picture and is not a probability. The band is linearised at the current values, so before a fit
converges it describes the curvature there and nothing more. With no background
term free there is no band, and the tooltip on `Band` says why. The route
behind it is `GET /api/background`.

```{image} ../screenshots/background-graph-light.webp
:class: only-light
:alt: The Background graph with its band, Type, Terms and Hold at last fit
```

```{image} ../screenshots/background-graph-dark.webp
:class: only-dark
:alt: The Background graph with its band, Type, Terms and Hold at last fit
```

`Type` on the title line chooses `Chebyshev`, `P-spline` or `Manual`. The
controls under the plot follow it.

| Type | Control | Does |
|---|---|---|
| Chebyshev | `Terms` | the number of terms, 2 to 16 |
| Chebyshev | `Hold at last fit` | one chip per term; a held term keeps its value from the last fit, and no plan stage frees it until it is released |
| P-spline | `Stiffness` | the penalty's weight λ, in five steps from 0.01 to 10⁶; larger is stiffer |
| Manual | `Curve` | `Cubic spline` through the points, the default, or `Straight lines` between them |

`Type`, `Terms`, `Stiffness` and `Curve` apply at once, each as one history node. A held
term is a pending edit, so the band redraws at once as the hold would leave it
(`Preview` on the title line) and `Apply` writes it. A hold is
`Refinement.hold`, and a release `Refinement.unhold`. The Parameters tab offers
no switch per coefficient, since one coefficient alone means little.

### A manual background

A manual background is a curve through points placed on the graph
([Manual background](background.md#manual-background) has the model). Switching
`Type` to `Manual` puts a point on the current curve at each end of the fitted
range and three between. It adds more wherever the new curve would miss the old
one by more than the data's esd. Every height is refined.

The points are edited on the plot, like peaks on the Pattern graph:

| Gesture | Does |
|---|---|
| Click on empty space | adds a point there |
| Click a point | selects it and opens its bar |
| Drag a point | moves it between its neighbours |
| `Option`-click a point, or `Delete` with it selected | deletes it |
| `Esc` | backs out of a drag, undoes the last move, or closes the bar |
| Right-click a point | opens a menu with the bar's actions |

A selected point's bar holds `Held`, `Refined` and a delete button. A held
height is `Refinement.hold`, pending until `Apply` like a term's chip. A held
point is drawn filled. Each add, move and delete is one history node. The end
points stay at the ends of the fitted range, so the curve covers every fitted
channel. At least two points remain. The heights are
`instrument.background.h0`, `h1`, … in 2θ order, so adding or deleting a point
renumbers those after it. A hold follows its point. The report reads each held
point against the data (`BACKGROUND_POINTS_HELD`, `BACKGROUND_POINT_ABOVE_DATA`).

## The Structure graph

The `Structure` graph draws the cell in 3D, with rietx's own WebGL2 renderer,
so every sphere, ellipsoid and stick is exact at any zoom. The title line reads
`Structure at the current values`, or `Preview, not refined` while the
Interactive tab moves a position or the cell.

```{image} ../screenshots/structure-graph-light.webp
:class: only-light
:alt: The Structure graph: fluorapatite in balls with PO4 tetrahedra and the colour key
```

```{image} ../screenshots/structure-graph-dark.webp
:class: only-dark
:alt: The Structure graph: fluorapatite in balls with PO4 tetrahedra and the colour key
```

On the title line, `Look down` `a`, `b` or `c` turns the view down that axis,
and `Balls` or `Ellipsoids` chooses how atoms are drawn. A project with two
phases or more adds a menu choosing the phase. Under the title line is the
colour key: `Atoms` and one switch per species, then `Polyhedra` and one
switch per polyhedron formula. Clearing `Atoms` hides every atom and keeps the
bonds and polyhedra. The view menu, `⋯`, holds `Reset view`, `Drawing…`,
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
its axes point nowhere in particular. Where two principal values are equal, the
rings are pinned to the lattice vector nearest their plane, so every machine
draws the same picture.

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

Which atoms are centres, which are corners and where a shell ends follow one rule, which
[How bonds and polyhedra are chosen](figures.md#how-bonds-and-polyhedra-are-chosen)
states with the cases it does not cover.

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
`Structure image (PNG)…`.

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
has a band with its name, space group and crystal system, and at the right its
method and a count of what is free. Click the space group or the method to
change it, or elsewhere to fold the phase. The instrument
follows in its own band, and the user variables come last. The links under the filter jump to a band.

Inside a phase, single parameters such as `Scale` come first. The groups follow
in the order a refinement frees them: `Cell`, then `Size and strain`. The atoms
come last, in a table with one row per atom: the label, the species, the
Wyckoff letter, x, y and z under one `Position` heading, the occupancy and
Biso. The instrument band lists
the zero shift and the specimen-position terms first (displacement,
transparency and the capillary offsets). Then come `Background`, `Peak shape`,
`Axial divergence` and `Source and geometry`.

The `Cell` group shows only the edges and angles the space group leaves free.
The rest fold into one line, such as `a = b, α = β = 90°, γ = 120°` for a
hexagonal cell. Press that line to see the held rows behind it.

A box stands beside each parameter it frees, and nowhere else. A group's
heading has a box that frees or fixes every member at once; it shows a dash when
only some are free. The atom table's column headings carry the same kind of box
for every position, every occupancy and every Biso. An atom's position has one
box per direction its site allows, beside the coordinate that direction moves.
An anisotropic atom's displacement matrix stands one step in, under its atom.
The box beside Uᵢⱼ frees or fixes every element the site symmetry allows, and
a press on Uᵢⱼ folds the matrix away. To refine one element alone, use the
matrix's own `⋯` or its right-click menu.

A row that cannot be freed has no box. It carries a mark naming the reason it is
held: it is locked by symmetry, tied to another parameter, fixed by the
intensity mode, or needs a held cell. Press the mark for the reason in the
package's own words.

The padlock is `hold`, which sets `vary=False`. A fixed parameter stays fixed
even when a plan stage's glob names it. An atom with a free site
has a padlock beside its Wyckoff letter, which holds its whole position. A
plain row shows its padlock in the box's place while it is held.

Press a number to edit it. The editor opens over the number, wide enough for
the whole value, so nothing else moves. `Enter` keeps the value, and `Esc` drops
it. It opens in full, so `4.1568(2)` opens as `4.15678`. Unchanged text is no
edit. Below the editor, `Limits` sets the value's lower and upper limit, and
`Restrain` adds a restraint toward a target with a σ. A value at or near one
of its limits is drawn in another colour, with a mark on that side.

A value can follow a formula, as a spreadsheet cell can. Press `=` on the
popover's `Formula` line, or type `=` in the value, then the formula. `Enter` checks it
and shows the value it gives. A formula of numbers alone sets the value. A
linear formula ties the value to the parameters it names, such as `= 2*La.biso`,
`= (La.biso + B.biso)/2` or `= 1 - La.occ`. Any other formula may name user variables
only, such as `= B0 * exp(B0)`. A parameter is named by its atom's label and field
(`La.biso`), by its path inside the only phase (`cell.a`) or the instrument
(`geometry.sample_displacement`), or by its full path. A tied value opens as its formula, and `Untie` beside the `=` releases
it. The value then stays where the tie left it, fixed until you free it.

While you type a formula, a list under it shows the names you can use: the
user variables, the values a tie may follow, and the functions. Right after
the `=` it shows them all. After that it shows the names that match what you
type. The arrow keys move through it. `Tab` or `Enter` inserts a name.
`Esc` puts the list away. You can also press another value in the tab to
insert its name, scrolling to it first if you need to. The values a formula
names are outlined with a dashed line. A name nothing defines is refused with
`Create <name>`, which adds that user variable. A parameter in a formula that
is not linear is refused with `Make <name> a user variable`. That adds
a variable at the parameter's value, ties the parameter to it, and writes the
variable into your formula. A value others follow says so in its popover, as
`Followed by …`.

To make several values equal, pick them (see below), press one, and choose
`Make equal`. The first in table order keeps its freedom, and the others
follow it. This is `tie_equal`.

A user variable is a value of your own that a formula or a tie can read, as
TOPAS's `prm` is. `Add user variable`, under the last band, takes a name and a
starting value. A variable has a box like any parameter, so a fit can refine
it. Its row says how many values use it. Press its value to set its limits,
or for `Delete variable`, which is refused while anything follows it. No verb
changes a declared variable's limits, so `Apply` removes the variable and
declares it again with the new ones. The ties that read it are released and
declared again around that, so they stay as they were. Each step is a node in
History. Formulas, ties and variables are pending edits like the rest, and
`Apply` sends them.

To edit several values at once, press them with `⌘` held (`Ctrl` off a Mac),
or press one and then another with `Shift` held to take every value between
them in the same column. Press any of the picked values and type: the value
goes to all of them.

The filter box (`/`) narrows the tab. Type a word, or a glob such as
`phases.*.cell.*`; a bare word matches anywhere in a name. The count beside it,
such as `20 free of 81`, counts what is shown. `⋯` beside it holds `Free all`
and `Stop refining all`, each with its count. Each acts on everything the filter
matches in one `set_vary` call, which is one history node, and so do `f` and
`x`.

Edits wait until `Apply`, or until a refine applies them first. The action bar
counts them.

```{image} ../screenshots/parameters-light.webp
:class: only-light
:alt: The Parameters tab: the fluorapatite band, its Cell and Size and strain groups, and the atom table
```

```{image} ../screenshots/parameters-dark.webp
:class: only-dark
:alt: The Parameters tab: the fluorapatite band, its Cell and Size and strain groups, and the atom table
```

### Changing the model

A value goes through the parameter table: a lattice parameter, an occupancy, a
Biso or a profile term. An atom's label and species are edited in its row as a
number is, and wait for Apply. `Tab` moves from the label to the species. A
label the phase already has, or a species with no form factor (no scattering
length in a neutron project), is refused where you typed it. An atom added or
removed, or the geometry, is offered on a menu.

| Where | Item | Does |
|---|---|---|
| a phase band | the space group | a dialog that previews what the change would invalidate; a number, part of a symbol or a crystal system (`cubic`, `mono C`) narrows its list, and so do two filters, by crystal system and by centring |
| | the method, `Rietveld` or `Pawley` | [Switching a phase](gui-workflows.md#switching-a-phase-between-rietveld-and-pawley) |
| a phase band's `⋯` | `Rename…` | renames the phase |
| | `Add atom…` | a label, a species and x, y, z |
| | `Replace from CIF…` | replaces the whole structure, every phase, with a CIF's |
| an atom row's `⋯`, shown while the row is hovered or selected, or its right-click menu, which a Mac also opens with Control held | `Anisotropic ADPs` | switches the atom between Biso and anisotropic displacement parameters. The displacement matrix opens under the atom. A free element shows its value, and an element the site ties names what it equals |
| | `Delete` | deletes the atom; so does `Delete` on a selected row |
| the displacement matrix's `⋯`, or its right-click menu | `Refine U₁₁` and the like | frees or fixes one element at a time |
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

A fast drag never queues previews behind itself. On a pattern past 150 000
channels the preview is drawn on the pattern's thinned channels.

Each slider opens on a range around the last fit. A full drag to either end
changes the pattern by about the same amount. Each end stops early only at a
hard limit, such as a size at zero or a width at its floor. The amount depends
on what the parameter does.

| Parameter | A full drag either way |
|---|---|
| a phase scale | every intensity by half |
| a peak-width term (U, V, W, X, Y, size, strain) | the most-changed peak's width by a factor of 1.5 |
| the zero shift, the specimen displacement, a lattice parameter | the most-moved peak by two of its own widths |
| the axial apertures | how far the most-changed peak's low-angle tail reaches, by two widths |

Each is measured over the last fit's 2θ range, from the parameter table's
values. With no fit drawn yet, a laboratory source's ranges are the help
entries' typical values, and another source's are measured from a fallback
peak width. Every range stops at the parameter's own bounds. A measured range
and a laboratory source's range open on a linear track. Without a fit, another
source's scale and nonzero width terms open on a logarithmic track.

The range's ends sit in the fields at either end of the track. Type in one to
move that end, and `Enter` takes it. An end that would pass the other end, or
the parameter's bound, is refused in red, and `Esc` puts it back. A range you
set is kept when a fit moves the values. Click the parameter's name for its
unit, the `Scale` (`Linear` or `Logarithmic`) and `Default`, which gives the
default range back.

Click the number to type a value, which opens in full. `Enter` takes a change
and `Esc` leaves it. It reads `1.5×10⁻³` too. A value outside the parameter's
bounds is refused with the bound it crossed. `↺` puts one slider back at the
last fit, which the mark on the track shows.

```{image} ../screenshots/interactive-light.webp
:class: only-light
:alt: The Interactive tab's sliders, each with the last fit marked on its track
```

```{image} ../screenshots/interactive-dark.webp
:class: only-dark
:alt: The Interactive tab's sliders, each with the last fit marked on its track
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

After a one-stage re-fit ([How a Refine ran](gui-menus.md#how-a-refine-ran)), a `One stage`
row stands after the stages, drawn like the closing stage, and carries the Rwp.
The stage rows keep their counts and leave Rwp blank, since that run did not
visit them.

```{image} ../screenshots/plan-ladder-light.webp
:class: only-light
:alt: The Plan tab after a staged run: one row per stage with its count and Rwp
```

```{image} ../screenshots/plan-ladder-dark.webp
:class: only-dark
:alt: The Plan tab after a staged run: one row per stage with its count and Rwp
```

```{image} ../screenshots/refit-plan-light.webp
:class: only-light
:alt: The Plan tab after a one-stage re-fit, with the One stage row carrying the Rwp
```

```{image} ../screenshots/refit-plan-dark.webp
:class: only-dark
:alt: The Plan tab after a one-stage re-fit, with the One stage row carrying the Rwp
```

The plan's name at the top opens the plan menu. It lists your saved plans and
the built-in ones, and holds `Save as new plan…` and `Plan settings…`
([The plan menu](gui-menus.md#the-plan-menu)). `+ Stage` adds an empty stage at
the end. `Stage settings…` holds the stage's iteration budget, stopping tolerance, Le
Bail cycles, seeds, restraint weight and peak-window margins.

The arrow beside `Run plan` lists the same plans, from any tab.
An edit to the plan waits in the action bar as one pending edit. `Apply` stores
it, `Revert` drops it, and `Run plan` stores it before running. A row you
ticked that no stage frees stops `Run plan` before it starts, and the
message names the row. The tab lists those rows as `N ticked, freed by no
stage`. `Refine ticked` refines them.

The counts describe the plan the server holds. After an edit, the stages above
the first change keep theirs, and every stage from that change down reads `not
applied` until you apply. `⌘Z` takes a plan edit back as it takes any other
([Undo](#undo)).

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

(gui-history)=
## History

Every state the refinement has passed through, newest at the bottom. The line at the top
counts the steps. A project's history only grows, so nothing you try here can lose a fit.

Three buttons at the top choose how the tab shows it, and your choice is kept for all your
projects.

| View | A row is | Use it to |
|---|---|---|
| `Timeline` | a run, an edit, an offer or a note, in the order they happened | read what was done, and why |
| `Graph` | the same, with lines that show what came from what | see where you went back, and what you tried |
| `Table` | one step | sort every step, by Rwp for example |

An open row stays open, and in sight, when you change the view.

### Timeline

A run is one row, however many stages it had. The row says what was done, who did it (`You`
or `Agent`) and the Rwp before and after. Click it to see its steps, and click a step to open
its details. Several edits in a row are one row too. A row that starts from an older step
names it, as in `from n0012`. The row you stand at is tinted and marked `current`.

```{image} ../screenshots/history-timeline-light.webp
:class: only-light
:alt: The History tab's Timeline view, with one row for each run
```

```{image} ../screenshots/history-timeline-dark.webp
:class: only-dark
:alt: The History tab's Timeline view, with one row for each run
```

Your coding agent's offers and your notes to it stand in the same list
([](gui-agent.md)).

### Graph

Each row has a dot, and a line joins it to the row it came from. The way to the current fit
is drawn whole. The tries you left are folded into one row under the step they began at, as in
`3 other tries from here, 10 steps, lowest Rwp 8.71 %`. Click that row to open it, and again to
fold it. `Unfold all` opens every one.

A branch with an offer that waits for you, or with a note you wrote on one of its steps, stays
in sight until you fold it.

```{image} ../screenshots/history-graph-light.webp
:class: only-light
:alt: The History tab's Graph view, with a refit that was left as a branch
```

```{image} ../screenshots/history-graph-dark.webp
:class: only-dark
:alt: The History tab's Graph view, with a refit that was left as a branch
```

In the pictures the plan was run and refitted, then run again from an earlier step. One try was
left, so it is drawn as a branch and there is nothing to fold.

### Table

`Table` lists every step with its numbers: `Node`, `Step`, `Rwp`, `GoF`, `Free` and `When`.
Click a heading to sort by it, and again to turn the order round. A narrow panel leaves out the
last three columns, which the step's details also give.

A step reads `Start` for the root, the stage's name for a fit, or what an edit
did, such as `free 3 paths` or `set 2 values`. A node's name follows it, and its
note runs underneath.

```{image} ../screenshots/history-table-light.webp
:class: only-light
:alt: The History tab's Table view of the same history
```

```{image} ../screenshots/history-table-dark.webp
:class: only-dark
:alt: The History tab's Table view of the same history
```

### Compare, Restore and the details

Two buttons stand at the right of every row but the first. On a row that holds several steps
they act on its last.

- `Compare` overlays that step's fit on the Pattern graph, recomputed at its
  own values, with its own legend entry. Press it again to take it off.
- `Restore` loads that step's values as pending edits. Nothing changes until
  `Apply`, and `Revert` drops them as it drops any edit. Where the step's model
  differs from the working one (an atom added, a phase removed), Restore cannot
  express the difference as values, says so, and offers `Make current`.

A step's details give its whole note, its status, iterations, free count, Rwp and GoF, when it
was made, the call that made it and its diagnostics.
`Make current` and `Compare values…` are there too. After a
Le Bail run that alternated, the details say which pass of the alternation the node
belongs to and whether the fit kept it.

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
against, and `×` goes back to the list. Only Rwp is coloured for direction:
a parameter difference has no good direction, and colouring one would be a
claim. In a narrow window the comparison takes the list's place.

`Make current` draws [the node it moves to](gui-menus.md#a-node-you-move-to). The
history is append-only, so exploring it cannot lose anything: making an old node
current deletes nothing, and the newer nodes stay in the tree.

### When to branch

A Rietveld refinement is a sequence of decisions that are hard to unmake. Free
the wrong thing early and the fit slides into a minimum that looks fine and is
wrong, and by the time the difference curve says so you have made ten more
decisions on top of it.

Branching turns that into an experiment you can run twice:

- Before a decision you are not sure of, branch, try it, and compare against the
  state you left. Freeing anisotropic displacement parameters, adopting a
  candidate cell and turning on preferred orientation are all that kind of
  decision. A correction that improves Rwp while moving a cell by 1000 ppm has
  told you something you can only see beside the other answer.
- When the report could not separate two explanations, run a branch each and
  see whether they disagree about anything you care about.
- Before anything irreversible in the model, such as a space-group change or a
  replaced structure, because `Make current` restores the parameter count and
  not only the values.

## Report

The `FitReport` rendered, in the bottom panel. The count at the right of the
status bar is the last fit's errors and warnings, each beside its symbol, plus
what reading the project found, and a click on it opens this tab.
[](../concepts/report.md) is what the statements mean; five things about this
tab will otherwise be misread.

```{image} ../screenshots/report-light.webp
:class: only-light
:alt: The Report tab: the summary, the head line, the diagnostics and the worst regions
```

```{image} ../screenshots/report-dark.webp
:class: only-dark
:alt: The Report tab: the summary, the head line, the diagnostics and the worst regions
```

The tab opens with the summary sentence and a head line: Rwp, GoF, how many
regions the statements cover, and counts of unindexed and unobserved peaks.
`Diagnostics on open` lists what reading the project repaired or assumed: a
scan reordered, rows dropped, intensities rescaled, or a parameter range
restored to an old log or left off. It does the same for the CIF and the
instrument profile the model came from, until you undo that step. Each
changes the next fit, so it shows before any fit. `Fit diagnostics` lists the result's own. Errors come first and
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
  back where it stood, and draws that fit again as `Make current` does.

(peaks)=

## Peaks and indexing

The workflow for a pattern with no structure yet: pick its lines, fit them,
search for a cell, judge the candidates, and adopt one as a Pawley start.
Choose `Peaks and indexing` from the workflow menu. Its four steps are
`Pick peaks`, `Fit peaks`, `Index` and `Judge`, and
[Peaks and indexing](gui-workflows.md#peaks-and-indexing) describes each.

## Series

N separate refinements chained by a warm start: a temperature ramp, an in-situ
run, a tray of related specimens. Choose `Series` from the workflow menu. Its four
steps are `Patterns`, `First fit`, `Run` and `Results`, and its graphs are
`Pattern`, `Trends` and `Map`. [Series](gui-workflows.md#series) describes each.
