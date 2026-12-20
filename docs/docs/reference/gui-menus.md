# The GUI's menus and action bar

This page covers the two bars of the GUI's window that sit outside every
tab, and the Plan tab's plan menu. The top bar holds the workflow menu, the
File menu and Settings. The action bar sits under the model and runs a refine.
[The GUI panel by panel](gui-guide.md) covers the rest of the window.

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
| `Show in Finder` | shows the project's folder in Finder; on Windows the row reads `Show in File Explorer`, and on Linux `Open containing folder` |
| `Export` | writes one export into a folder you choose, starting beside the project |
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

(an-agents-proposals)=
### An agent's proposals

Your coding agent can work on a copy of the open project and propose the result.
Its steps arrive in History as a branch, and the top bar shows a notice with its
reason, and with both Rwp values where the agent ran a fit. The `Agent` menu says what happens to a proposal.

| Mode | A proposal |
|---|---|
| `Agent: Approval` | waits. `Compare` overlays it on the pattern, `Accept` makes it the current step, and `Decline` leaves your fit where it is. |
| `Agent: Auto` | becomes the current step as it arrives. `Go back` returns to your own step. |

Every project opens in Approval. Only you can change the mode: an agent can read
it and cannot set it.

In Auto the window still asks you in four cases, and the notice names the one that
applies. You have edits you have not applied. Your own fit was running. You have
gone on to another step since the agent took its copy. The proposal builds on one you
declined or went back from.

One notice stands for several proposals when an agent offers each fit as it
finishes, and it counts them. `Go back` then returns to the step you were at before the
first. `⌘Z` goes back one step at a time. The notice ends with your next step, or
at `×`.

Nothing is deleted. A proposal you decline or go back from stays in History, marked
`declined`. Where it was fitted over another range or mode than your project's, the
reason says so and no earlier Rwp is given, because the two do not compare. Your next
fit uses your project's own settings.

A window opened with `--watch` has no such menu, because it changes nothing.

### Settings

`Settings` holds the theme, the density and the number format. `Theme` is
`Match system`, `Light` or `Dark`. `Density` (`Reading`, `Default`,
`Compact`) moves the text, the rows and the bars together. `Numbers` is
`Scientific when small or large` or `Plain`. `Plain` drops the power of ten
from every refined value on screen: Parameters, the Interactive sliders,
History's comparison and a series' values. The foot is `rietx` and the
version. These choices are yours, not the project's. They
follow you across projects, ports and browsers, even mid-run.

## The action bar

One row under the model, in the Refinement workflow.

| Control | Does |
|---|---|
| `Together` \| `Staged (Standard, profile only)` | what a refine runs: every ticked parameter together until it converges, or the project's plan, named in the brackets |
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

`Together` runs `p.run_stage(rx.Stage("cycle", turn_on=[]))`, one stage over
exactly what is ticked. `Staged` runs the plan. A plan replaces the vary
flags, so a parameter you ticked by hand stays free under `Together` and may be
held again under `Staged`. The Plan tab lists those.

A long plan name is cut inside its brackets. Point at the button to read the
whole name and the number of stages. The choice is kept with the project. The
Text tab shows it too: under `Together` the plan's lines are comments, as
[The plan, on and off](gui-power.md#the-plan-on-and-off) describes.

While the graphs are hidden, `Rwp` and `GoF` sit in the action bar, so the
answer stays in sight.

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

`Together` is always one stage, and none of these words apply to it.

### What the last run did

A refine can finish in a fifth of a second. The button reads `Refining…` and
the status bar says what is running for at least half a second from the start.
The result is drawn as soon as it exists, and the next `Refine` need not wait.

Then the status bar keeps one line until the next run. It survives a reload of
the page. `⌘Z` past the run, and opening another state in History, take it
down.

| The line | Means |
|---|---|
| `Refined together: Rwp 10.41 → 9.25 %, largest shift 4.2 esd, 3 cycles, 0.20 s` | Rwp before and after, the largest change of a free parameter in units of its esd, the least-squares iterations and the time; point at the line to read which parameter moved most |
| `Refined together: no value changed. The fit had already converged. Rwp 9.25 %, 0.16 s` | every free parameter has exactly the value it had |
| `Refined together: no parameter is free, so nothing was refined.` | nothing is ticked, in a Rietveld fit |
| `Stopped after 12.3 s. The model keeps the first 2 stages of 6.` | you stopped the run, and the stages that had finished stand |
| `Refining together failed after 0.20 s: …` | the run raised an error, and its message follows |

A Le Bail or Pawley run refines intensities that no parameter lists, so its
line always gives the numbers.

One Rwp stands alone after the first fit, and after a change of mode or of the
fitted range, since the one before does not compare with it.

## The plan menu

The plan's name at the top of the Plan tab opens the plan menu.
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

| Plan | Greyed when |
|---|---|
| the three `Lab` plans | the source is neutrons |
| `Lab diffractometer (one pass)` | also when the geometry is stated as a Debye-Scherrer capillary or a flat plate in transmission |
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
