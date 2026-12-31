# The GUI: a first fit

This tutorial takes you in the GUI from an empty screen to a fit you have read.

`rietx gui` is a browser front end to the package.
It runs a small HTTP server on your own machine, serves one page to a browser,
and calls the same `Refinement` methods a script would. Nothing about a project
is private to it: a project the GUI made opens in Python, and a fit run from a
script shows up in the GUI's history.

[](../reference/gui-guide.md) then goes through the window part by part, and
[](../reference/gui-power.md) covers the text document, the keyboard and the wire.

## Install and start

The GUI needs nothing beyond rietx itself. Its front end is committed inside
the package, so installing it never needs node.

```console
$ pip install rietx
$ rietx gui
rietx gui — http://127.0.0.1:8731/?key=Zt5Rr0mCq3yKx8uWn1VbLg
  no project — open or create one in the app
  Ctrl-C to stop
```

A browser opens the window. `--no-open` suppresses that, `--port` moves it,
and `rietx gui my_sample.rex` starts with a project already open.
The end of the printed link is the window's key, new at each start. Another
browser needs that link the first time ({ref}`gui-key`).
`rietx gui --help` lists every option.

Everything you do writes to the project as you do it. There is no unsaved state
and no "are you sure?" on close, because each verb persists as it runs. To try
something without changing the project, use `rietx gui my_sample.rex --scratch`,
which works on a byte-for-byte copy in a temporary directory.

One program writes a project at a time. If another window or a script has it,
the window says who and since when, and offers a working copy
([the File menu](../reference/gui-menus.md#a-project-somebody-else-is-using)).

## Start with an example

`rietx gui` with no project named reopens the project you had open last, unless
you closed it from the File menu. Otherwise it shows the start screen. The left
column opens with the rietx name and the version you are running. Under them are
`New project…`, `Open…`, and links to this manual and its tutorials. On
the right are the five projects you opened last and the example projects included
in the package. `Show all` lists the other recent projects, up to 20 in all. A
first run has no recent list, so it shows the examples alone.
Start from an example if you have no data of your own.

Each row opens with one click. Its `⋯` button, or a right-click, offers the
rest: `Remove from list` on a recent project, and `Open a fresh copy` on an
example you have opened before. A project that has moved since you last opened
it stays on the list as `Not found`, with `Locate…` to find it again. `In use`
in place of the date means another window or a script is writing the project.

A project you have fitted opens with its last fit on screen.

There are {{ N_EXAMPLES }} examples. Each is a real specimen with a published
reference value. Opening one makes your own copy, so anything you change stays
yours. `Open a fresh copy` throws that copy away and builds it again.

The CuCr₂O₄ example is a series, 17 patterns from 6.8 to 288.7 K. Its first open
downloads about 7 MB. It opens in the `Series` workflow, which lists the patterns
and runs them ([](../reference/gui-workflows.md#series)). The run takes about half
a minute. On the Trends graph the lattice parameters b and c meet between 111 and
123 K. The published transition is near 130 K. Above it b and c have wide error
bars, because their peaks overlap and the data fix only their mean.

Open the fluorapatite example. It is an ordinary laboratory pattern from an
ordinary diffractometer, with seven atomic sites. At that size a refinement
starts to need a plan rather than a button.

```{image} ../screenshots/empty-state-light.webp
:class: only-light
:alt: The start screen: New project, Open and the Manual and Tutorials links on the left, and the included example projects with their descriptions on the right
```

```{image} ../screenshots/empty-state-dark.webp
:class: only-dark
:alt: The start screen: New project, Open and the Manual and Tutorials links on the left, and the included example projects with their descriptions on the right
```

## What is on the screen

The window has a bar along the top, the graphs on the left, the model on the
right, and a status bar along the foot.

The top bar holds, from the left: the button that hides the graphs, the
workflow menu (it reads `Refinement`), and the project's name, which opens the
File menu. At the right end are Settings and the button that hides the model.

The graphs have four tabs:

| Tab | Draws |
|---|---|
| `Pattern` | the measured pattern, the fit, the background and the difference |
| `Peaks` | single reflections, one window each, at the last fit's scale |
| `Background` | the background on its own, with the band it may move in |
| `Structure` | the refined cell in 3D |

The model has five tabs:

| Tab | Holds |
|---|---|
| `Parameters` | every parameter, with the box that frees it |
| `Interactive` | sliders that move a value and show the pattern before you apply it |
| `Plan` | the stages a fit runs, and what each one frees |
| `Text` | the whole project as one editable text document |
| `History` | every state the refinement has passed through, to compare or return to, with your coding agent's work among them |

Under the model is the action bar, with `Run plan` and `Refine ticked`. Under everything is the
status bar. The button at its left end, `>_`, opens the bottom panel.
That panel has two tabs: `Console`, the log of what ran, and `Report`, what the
package says about the last fit.

Each tab strip ends in a `?`. It opens a short note on the tab that is up, with
a link to the section of this manual about it. Rest the pointer on any button,
and a tooltip says what it does and which key does the same.

In a narrow window the graphs sit above the model, and the tabs become a column
of icons at the left. Each icon's tooltip names its tab.

## Run the fit

Press `Run plan` in the action bar, the solid button while nothing is ticked. The plan chooses which parameters refine,
and in what order. Its name stands on the button.

The other button, `Refine ticked`, refines the parameters you have ticked and
nothing else. `⌘⏎` (`Ctrl+Enter` off a Mac) and the `r` key press it.

While it runs, the status bar names the stage and counts them off, and `Stop`
appears beside it. The Console prints each stage as it starts and finishes,
and beside each one the Python call that would have done the same thing. That
echo is the on-ramp described in [](../reference/gui-power.md). You can always
find out what a button you pressed actually did. When the run ends, the status
bar keeps a line with the Rwp before and after and the time it took.

```{image} ../screenshots/first-fit-light.webp
:class: only-light
:alt: The whole window after a run: the fitted pattern with its difference curve on the left under a title line reading Last fit, Rwp, GoF and In stages, the Parameters tab on the right above the action bar, and the status bar counting two findings
```

```{image} ../screenshots/first-fit-dark.webp
:class: only-dark
:alt: The whole window after a run: the fitted pattern with its difference curve on the left under a title line reading Last fit, Rwp, GoF and In stages, the Parameters tab on the right above the action bar, and the status bar counting two findings
```

When it stops, the title line over the pattern reads `Last fit`, then `Rwp` and
`GoF`, then how the run went. A first fit reads `In stages`. Lower Rwp is
better. What counts as good depends on the data, and
[Agreement statistics](../theory/estimation.md#agreement-statistics) defines Rwp
beside the expected value it is judged against.

:::{admonition} A hopeless fit says so
:class: note
Past an Rwp of {{ MATURITY_MAX_RWP }} the title line adds `Not a fit yet`, and
the run itself may still have converged. Both are true: the optimiser stopped
moving, and the model is not yet describing the data. Believe the warning, and
open the Report.
:::

## Read what happened

Look at the plot first. Three curves are drawn over the measured points: the
last fit, the background, and underneath them the difference. The legend at
the plot's right names each curve, and a click on a name hides or shows it.
Structure in the difference curve is the model failing to explain something,
and where it sits is the diagnosis. A difference that swings under one peak is
a shape or a position problem; one that follows the whole pattern is a scale or
a background problem.

Each axis is its own control. Click the intensity axis's labels to choose
`Linear`, `Square root` or `Log`. `Square root` makes weak peaks visible
without pretending they are strong. Click the difference axis's labels to
choose the difference in esd, in counts, or `Cumulative χ²`. The cumulative
curve adds up the misfit from left to right, so a flat stretch contributed
nothing and a step is where the fit is bad. It shows where the worst misfit is,
which no single number can.

Then press the count at the right of the status bar, a warning triangle and a
number. It opens the Report tab. The Report states what the package is prepared to say
about this fit, and it is built to refuse a confident wrong answer: where two
explanations fit the misfit equally well it says so and names both, instead of
picking one. [](../concepts/report.md) is the full account of what those
statements mean.

```{image} ../screenshots/report-light.webp
:class: only-light
:alt: The Report tab in the bottom panel: the summary sentence, the diagnostics, and the suggested actions, each with its Apply button
```

```{image} ../screenshots/report-dark.webp
:class: only-dark
:alt: The Report tab in the bottom panel: the summary sentence, the diagnostics, and the suggested actions, each with its Apply button
```

## Refine again

Press `Run plan` a second time. The model has converged, so the package re-fits
it in one stage instead of walking the plan again, and the title line says
`One stage: the model had converged`. A Refine after you free something the
last fit held runs the plan in stages again, and the title line names what was
held. [How a Refine ran](../reference/gui-menus.md#how-a-refine-ran) lists each
case.

## Then your own data

`New project…` on the start screen, or in the File menu, opens one dialog of
four rows:

1. `Pattern`. Choose a data file. The row lists the 2θ range, the step, the
   point count and where the esds come from, and draws the pattern small. A
   vendor file holding several scans is not read until you choose one in the
   `Scan` picker, which gives each scan's range and step, and `Create project`
   waits for that choice. A two-column text file has no picker.
   `How the file was read` names the reader that claimed the file and holds its
   options and diagnostics. This is where you find out that a scan was stored
   backwards, or that an attenuator factor has been applied to the counts. A
   warning, such as points whose esd is zero, is also a line above it.
2. `Phases`. `Add phase` takes a CIF (`From a CIF…`) or a typed space group
   and cell (`Space group and cell…`), as many as the specimen holds. The typed
   form offers only the cell parameters the symmetry leaves free, so a `b` under
   a tetragonal symbol is not a value you can get wrong. With no phase the
   project starts from the pattern alone, which is the right start when the
   cell is what you are looking for. See
   [Peaks and indexing](../reference/gui-workflows.md#peaks-and-indexing).
   Each phase's name is in a box you can type in. It starts from the name the
   CIF gives the phase, and a second `CuO` becomes `CuO 2`. Two phases cannot
   share a name, because the tick marks, the report and a series find a phase
   by it.
   Where a CIF left something out or needed a correction, a line under its phase
   says so: `b: missing cell parameter taken from the space group`.
   `How the file was read` under it gives the value and the reason. The Report
   tab keeps both after the project is made.
3. `Instrument`. One line says the geometry and the source, and a tag says
   where that came from: the data file's header, a saved instrument profile, or
   `assumed`. `Change…` opens the form. Its `Radiation` list names the
   tube, commonest first. A capillary's list also has `Custom wavelength`, for a
   synchrotron or any other source, and you type the value in Å. The form starts
   there unless the file's header names an anode.
   `Load an instrument profile…` in the form takes a file rietx saved
   (`.json`), a GSAS `.prm`, such as the one 11-BM sends with its data, or a
   GSAS-II `.instprm`. A GSAS file states no geometry, so the row says so and
   asks for it. A file that needed a correction says so as a CIF does.
4. `Project`. The name and the folder the `.rex` directory goes in. Both follow
   the data file until you type in them.

A file that does not load says so in its own row: what the file is, and what to
do. `Details` under it holds the reader's own words.

The dialog asks for no intensity mode and no plan. A typed cell has no atoms,
so a project with one is Pawley and every other project is Rietveld. The
word on a phase's band in the Parameters tab switches it later. The plan
is the default until you edit it in the Plan tab. Nothing is written until you
press `Create project`, and the sentence beside the button says what is still
missing.

:::{admonition} Check an assumed anode
:class: warning
Where the file's header names no anode, the dialog assumes Bragg-Brentano with a
Cu Kα1/Kα2 anode and tags the line `assumed`. A wrong wavelength ends up in
every cell parameter you go on to refine, and it is invisible in Rwp. The fit is
as good as ever and the numbers are wrong.
[The wavelength–cell degeneracy](../theory/peak-positions.md#the-wavelengthcell-degeneracy)
has it in full.
:::

## Where to go next

- [](../reference/gui-guide.md): every part of the window, and when to branch
  the history.
- [](../reference/gui-workflows.md): the Peaks and indexing and Series
  workflows, step by step.
- [](../reference/gui-power.md): the `.rxt` text document, the keyboard, the
  command palette and the routes.
- [](tutorials.md): the same fluorapatite pattern fitted in Python, one step a notebook cell.
- [](../guides/index.md): one task a page, each done from a Python script.
- [](../concepts/fit.md): what the stages of a plan are actually doing.
