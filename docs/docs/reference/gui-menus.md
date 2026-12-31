# The GUI's menus and action bar

This page covers the two bars of the GUI's window that sit outside every
tab, and the Plan tab's plan menu. The top bar holds the workflow menu, the
File menu and Settings. The action bar sits under the model and runs a refine.
[The GUI panel by panel](gui-guide.md) covers the rest of the window.

## The top bar

| Control | Does |
|---|---|
| the folder | keeps the project bar open, or closes it; `⇧⌘E` |
| the left toggle | hides or shows the graphs; `⌘B` |
| the workflow menu | `Refinement`, `Peaks and indexing` or `Series`; it reads the one you are in |
| the project's name | opens the File menu, below; its tooltip names the data file and its point count; `No project` when none is open |
| the gear | Settings; `⌘,` |
| the right toggle | hides or shows the model; `⌥⌘B` |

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
| `Show in Finder` | shows the project's folder in Finder; on Windows the row reads `Show in File Explorer`, and on Linux `Open containing folder` |
| `Export` | writes one export into a folder you choose, starting beside the project where the window can write there, and in your home directory where it can't |
| `Close project` | returns to the start screen |

`Export` offers the refined structure as CIF, the reflections, the phase
fractions, the fit report as a page, the whole result as JSON, the instrument
profile, the Console as a Python script, the series table, and two pictures:
the pattern plot and the structure image, through the same writers as the two
graphs' own menus.

Below a rule, `For another program…` opens one dialog that writes the model as
a TOPAS, FullProf, GSAS-II or GSAS input. Choose the program at the top. Under
`Cannot be exported:` the dialog lists each setting that program's file leaves out
or states approximately, grouped under the pattern, the instrument and each phase.
A setting the file leaves out comes first, as its name alone. One the file states
approximately follows, with `partly:` and the closest statement the file holds.
`Details in the manual` opens that program's part of
[What an export keeps](foreign-writers.md#what-an-export-keeps).
`Export` writes the file anyway. TOPAS gets the data beside it as `.xye`.
GSAS-II and GSAS get the instrument file beside the phases. The row needs a
Rietveld project, because the files state atoms.

Under `rietx gui --scratch`, `Show in Finder` shows the scratch copy.

### A project somebody else is using

One program writes a project at a time. Opening one that another window or a
script is writing shows who has it and since when:

| Button | Does |
|---|---|
| `Cancel` | leaves the project alone |
| `Take over` | opens it here; the other window stops saving and says so. Not offered while a fit runs there, or to a script |
| `Open a working copy` | copies the project to a temporary folder and opens the copy; the project itself does not change |
| `Go to that window` | shows the window that has it, when it runs on this computer |

A window whose project was taken over keeps showing its fit. An edit or a run
there brings the choices up again. Its status bar says `Not saving`. Click that
to take the project back, open a working copy or close it. The same happens when the project's files
change under an open window, as in a folder another computer syncs. There the
button is `Open again`, which loads the project as it stands.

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

`Settings` holds the theme, the density, the number format and what an agent sees. `Theme` is
`Match system`, `Light` or `Dark`. `Density` (`Reading`, `Default`,
`Compact`) moves the text, the rows and the bars together. `Numbers` is
`Scientific when small or large` or `Plain`. `Plain` drops the power of ten
from every refined value on screen: Parameters, the Interactive sliders,
History's comparison and a series' values. `Agent` lets an attached agent read the 2θ
range and the selection on your screen, and is ticked by default
([](gui-agent.md)). The foot is `rietx` and the
version. These choices are yours, not the project's. They
follow you across projects, ports and browsers, even mid-run.

## The action bar

One row under the model, in the Refinement workflow.

| Control | Does |
|---|---|
| `Run plan: Standard (profile only)` | runs the project's plan, named on the button; the plan chooses the parameters |
| the arrow beside it | lists the plans; picking one makes it the project's plan and runs nothing |
| the pending count | how many edits wait, such as `3 pending`, or `invalid edit` with the refusal in its tooltip |
| `Revert` / `Apply` | drop or apply the pending edits |
| `In stages` | on, `Refine ticked` frees the ticked parameters step by step; cleared, it refines them all at once |
| `Refine ticked` | refines every ticked parameter and nothing else |

The solid button is the run that has something to do: `Run plan` while nothing
is ticked, and `Refine ticked` once anything is. The pale one still works.

`⌘⏎` (`Ctrl+Enter` off a Mac) presses `Refine ticked`, and so does `r`. Both
buttons apply the pending edits first. A refused edit runs nothing. Both are
disabled with `Add a phase before refining` on a project with no phase.

The pending edits are the Parameters tab's typed values and flags, the
Interactive tab's slider values, the Background graph's held terms, an edited
plan (one edit however many changes), and a changed Text document (one more).
`Apply` applies the Text document first, then the Parameters edits, then the
slider values, then the plan. A refusal brings its tab forward. So a slider
wins over a typed value on a parameter both touched.

`Refine ticked` refines exactly what is ticked. With `In stages` on, rietx
frees the ticked parameters in its own order: scales and background first, then
positions, the cell, the peak widths and the atoms. History shows each step as
a stage. Clear `In stages` to refine everything at once, as most refinement
programs do. It is faster, and it needs starting values near the answer. The
box is kept with the project.

`Run plan` runs the plan's own stages, whatever `In stages` says. Afterwards the
parameters it freed are ticked, so `Refine ticked` can carry on from there. Where
you ticked a parameter that no stage of the plan frees, `Run plan` does not
start. It names the parameter, and you press `Refine ticked`, add it to a stage,
or clear its tick box. The Plan tab lists those parameters. A cleared box does
not keep a parameter out of the plan. Hold the parameter for that.

Each button is one Python call, and the Console shows it:

| Button | Call |
|---|---|
| `Refine ticked` | `p.fit()` |
| `Refine ticked`, `In stages` cleared | `p.fit(staged=False)` |
| `Run plan` | `p.fit(plan=p.doc.plan)` |

`p.fit()` reads the refine flags stored in the model. After `Run plan` some
parameters are ticked with no flag set, so the Console then shows
`p.fit(plan=rx.PlanSpec(stages=[...]))`. `Copy` writes the stages out.

The arrow's list is [the plan menu](#the-plan-menu)'s, so you can choose a plan
from any tab. `Edit this plan…` at its foot opens the Plan tab. Where a plan is
refused, the Plan tab opens and says why.

A long plan name is cut inside its button. Point at the button to read the
whole name and the number of stages.

In a narrow window the row folds. `Revert`, `Apply` and the count become one
button, such as `2 edits`, whose menu holds both. Narrower still, the plan's name
leaves the button, and the arrow's list ticks it.

While the graphs are hidden, `Rwp` and `GoF` sit in the action bar, so the
answer stays in sight. They leave a row too narrow for them.

### Edits not yet applied

An edit in the action bar's count stays pending until `Apply`. The window keeps
the pending edits in a recovery copy in the application's own state directory,
beside the recent list, as editors such as VS Code keep theirs. It is written
half a second after each change and again before the project closes, so closing
the project, the browser tab or the server keeps them, the Text document as you
typed it.

Opening the project again shows `Unapplied edits`, naming each part kept.
`Restore` puts them back as pending edits, and `Discard` deletes them. `Esc`
keeps the copy and offers it again at the next open. If the project has been
refined or edited since, for example from Python, the dialog says the restored
values will replace the current ones, and a Text document comes back marked out
of date.

The copy is deleted once the edits are applied, reverted or discarded. It
follows the project through `Rename…` and `Move to…`. `Save a copy…`, and a
folder moved outside the app, leave it behind.

### How a Refine ran

A first run walks its stages. A second run on a model the last
fit converged re-fits it in one stage, every free parameter at once, because
the early stages exist to bring a model near its answer and this one is
there already. It runs in stages again when it frees a parameter
the converged fit held, and when the one-stage fit is rejected.

The words beside `GoF` on the Pattern graph's title line say which happened:

| Words | Means |
|---|---|
| `In stages` | the plan ran stage by stage |
| `One stage: the model had converged` | one stage re-fitted every free parameter at once |
| `In stages: Atom position shift was held` | the plan frees something the last fit held, named here, so it ran in stages |
| `In stages: the one-stage re-fit diverged` | the one stage was tried and diverged, so the plan ran in stages |
| `In stages: the one-stage re-fit was discarded` | the one stage was tried and rejected, so the plan ran in stages |

```{image} ../screenshots/refit-pattern-light.webp
:class: only-light
:alt: The Pattern graph's title line reading One stage: the model had converged
```

```{image} ../screenshots/refit-pattern-dark.webp
:class: only-dark
:alt: The Pattern graph's title line reading One stage: the model had converged
```

The status bar reads the same words while the run is in flight. After each fit
the Console adds a comment carrying the plan line `Refinement.summary()`
prints. The Plan tab draws a one-stage re-fit as its own row after the stages,
described under [Plan](gui-guide.md#plan).

This holds for both buttons. With `In stages` cleared, the words are `All at
once`. While `Refine ticked` runs, the status bar says `Refining the ticked
parameters`.

### A node you move to

`Restore` in History draws the node it moves to, and so do `⌘Z` and `⇧⌘Z`. A
node keeps its values and no curve, so the curve is computed again. That took about
0.1 s on the shipped examples.

Opening a project you have fitted draws the node you left it at in the same way. No
fit runs, and nothing is written to the project. Where the curve takes longer than a
second, the project opens on its data. The status bar then says `Recomputing the
curve` until it is drawn. You can work in the window meanwhile.

`Restore` and `Branch from here…` also put back the excluded regions,
the 2θ range, the fit mode and the plan the node was made under, and the next run uses
them. The status bar and the Console say what changed, such as `Excluded regions put
back: none.` A node made by rietx 1.14 or earlier records neither its excluded regions
nor its plan. The project's stay, and the line says so for the regions.

`⌘Z` takes back one thing at a time. Setting the range or a region is a step of its
own. After you exclude a region and refine, the first `⌘Z` takes back the fit and
leaves the region out. The second puts the region back.

At a node that ran a fit you see its fit, titled `Last fit`, with the Rwp and the
esds it recorded. A node keeps no covariance. A file or a report that states the esd
of a weight fraction, a cell volume, a distance or an angle therefore computes it
again at the node's values, and no fit runs. Each parameter's esd must come back
within 1 % of the one the fit recorded. Where one does not, whatever depends on it
has no esd.

The report's evidence on correlated parameters is computed with them: the strongest
correlations, the softest combinations, and the share of each scale and displacement
parameter that the background could take. Where an esd did not come back, the
correlations and the combinations are left out, and so is each share that rests on
that parameter.

The warnings come back as well: a phase the data cannot see, Pawley intensities the
restraint set and not the data, a specimen width that rests on a held instrument
width. A parameter the fit held is not listed as refined. What the fit reported about
its own run is on its last step: a stage that ran out of iterations or crept towards its
answer, a limit that held the answer, and a parameter the plan named and could not
free. A step made by an older rietx does not have these. The full stage records are not
kept, so `stages` is `None`. Γ<sub>G</sub>² ≥ 0 holds the widths U, V and W together,
and where the step does not say that it held them, `at_bound` has no answer for them.

Every file in `Export` is written as it was after the fit. Its Rwp is that of the
curve in it, which can differ in the last digits from the one History lists. Where an
esd did not come back, the refined CIF and the phase fractions say that it is not
known, and in the result it is `null`.

The curve is drawn on the points the node's fit counted. After `⌘Z` the project can
leave out other regions than that fit did. The title then says `fitted over other
channels`.

A node made by rietx 1.14 or earlier does not record its excluded regions. Where they
have changed since its fit, the curve is drawn on today's points. The graph and the
Report tab say `fitted over other channels` beside the Rwp. The refined CIF, the phase
fractions, the result and the HTML report are refused, because that Rwp counts other
points. The entry gives that reason. Put the regions back, or refine from the node.

The same four are refused at a node whose fit left an atom a little off a special
position, where going to the node put the atom on it. The model is then not the one
the fit measured. They are refused too where an atom ended on a special position and
the history does not say how many images the fit counted there. Refine from the node
to write them.

A node that only edited a value was never fitted. Its curve is
calculated at the node's values, and the graph calls it `Current values`. Its Rwp
says how far those values are from the data. Once you apply another edit there, the
curve on screen is one node behind, and the title gives the number of the node it
was drawn for.

After you apply an edit to a fit, from the Parameters tab or the Text tab, the fit stays
on screen as the last fit. It no longer describes the model, so `Export` offers none of
its files and the entry says which node the fit is. Run a fit, or go back to that node.

At a node that only edited a value the same four files wait. To write a file that
waits, refine from the node. Refining adds a node, and values may move slightly.

The reflections, the instrument profile and the files for other programs stay open.
The profile and the GSAS-II file then hold their values without esds.

### What the last run did

A refine can finish in a fifth of a second. The button reads `Refining…`, or `Running:` before the plan's name, and
the status bar says what is running for at least half a second from the start.
The result is drawn as soon as it exists, and the next run need not wait.

Then the status bar keeps one line until the next run. It survives a reload of
the page. `⌘Z` past the run, and opening another state in History, take it
down.

| The line | Means |
|---|---|
| `Refined ticked: Rwp 10.41 → 9.25 %, largest shift 4.2 esd, 3 cycles, 0.20 s` | Rwp before and after, the largest change of a free parameter in units of its esd, the least-squares iterations and the time; point at the line to read which parameter moved most |
| `Refined ticked: no value changed. The fit had already converged. Rwp 9.25 %, 0.16 s` | every free parameter has exactly the value it had |
| `Nothing is ticked, so nothing was refined. Tick parameters, or press Run plan.` | nothing is ticked, in a Rietveld fit |
| `Refined ticked, all at once: …` | the same, with `In stages` cleared |
| `Ran plan, 6 stages: …` | the plan ran, with the same numbers |
| `Stopped after 12.3 s. The model keeps the first 2 stages of 6.` | you stopped the run, and the stages that had finished stand. The graph draws the last of them |
| `Refine ticked failed after 0.20 s: …` | the run raised an error, and its message follows |

A Le Bail or Pawley run refines intensities that no parameter lists, so its
line always gives the numbers.

One Rwp stands alone after the first fit, and after a change of mode or of the
fitted range, since the one before does not compare with it.

## The plan menu

The plan's name at the top of the Plan tab opens the plan menu.
The arrow beside `Run plan` opens its list of plans.
`Saved plans` lists the plans you saved, once you have saved one.
`Built-in plans` lists rietx's presets, the most widely useful first. The
general-purpose plans come first. The lab plans follow, then the series plan,
then the magnetic plans. Below them are `Save as new plan…`, `Revert to` the
plan the project holds, `Delete this plan` and `Plan settings…`.
`Plan settings…` holds the correlation guard's threshold.

A built-in plan the open project cannot use is greyed. Its tooltip says why.
Choosing it shows the same words under the plan's name, and the project's plan
stays as it was. The built-in plan the project holds is never greyed, even after
an edit.

A built-in plan follows the instrument's geometry. Switch a capillary to
Bragg-Brentano, and `Standard (profile only)` refines the displacement in
place of the zero shift. A plan you edited stays as it is.

| Plan | Greyed when |
|---|---|
| `Lab diffractometer (one pass)` | the source is neutrons, or the geometry is stated as a Debye-Scherrer capillary or a flat plate in transmission |
| `Calibrate the instrument on a standard`, `Refine a sample on a calibrated instrument` | the source is a time-of-flight bank |
| `Series: refine each specimen` | fewer than two patterns are staged under Series |
| the two magnetic plans | no atom carries a magnetic moment |

A plan greys only when rietx is certain it does not apply. Any X-ray source
keeps the lab plans, whatever its wavelength. One wavelength may come from a
synchrotron. It may also come from a tube behind a monochromator, or from a
gallium metal-jet source. A preset meant for another mode is not greyed. Its
tooltip begins `Not for`, followed by the mode.

`Save as new plan…` asks for a name and keeps the plan on screen under it. A
name already saved is refused. Saved plans live in rietx's settings folder, so
every project on this computer lists them. Choosing one copies it into the
project, as choosing a preset does. `Delete this plan` removes the saved plan
whose copy the project holds. The project keeps its copy.
