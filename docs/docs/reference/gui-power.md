# The GUI as a text document and a wire

This page describes the surfaces under the GUI's window: the `.rxt` text document, the keyboard, the command palette and the HTTP routes.

Each exists for the same reason. The GUI is a front end for
the Python API, and none of what it does should be reachable only by pointing at
it.

:::{admonition} What here is a promise
:class: warning
The GUI's HTTP routes are declared provisional; see
{ref}`provisional-by-declaration`. They are the surface this page
describes for the release it ships with, and a route may be added, renamed or
split in any release. Build programs on the [Python API](api.md) instead.

The `.rxt` grammar is normative for the format version it states. The format
carries its own version number, so a change to it is something a reader can see
rather than infer.
:::

## The `.rxt` document

The Text tab renders the whole project as one line-oriented document: the
settings, the plan, and every parameter row. It is the fastest way to change
many things at once, and it is a format you can read.

### The shape of it

```text
rxt 2
project "fap"
pattern "FAP.XRA"                 # gsas, sha256 b567c0…, 5753 pts, 15–130.04°
mode rietveld
limits none
excluded 129.99 1000

plan custom
tolerance 1e-06                   # intermediate_ftol
closing 0.001                     # closing_window_tol
stage scale_bkg   free phases.*.scale, instrument.background.*
stage cell        free phases.*.cell.*

phase 0 "fluorapatite"            # P 63/m (No. 176), hexagonal, Laue 6/m
  cell.a                  9.3717  min 1
  cell.b                  9.3717  min 1  = 1·phases.0.cell.a
  cell.alpha                  90  locked
  scale                    0.001  min 0
  atoms.Ca1.z           0.001913  = 0.001913 + 1·phases.0.atoms.Ca1.dof.0   # Ca1 Ca

instrument
  profile.u                                0.0002  min -0.05  max 1
  background.c0                         @       0
```

```{image} ../screenshots/text-document-light.webp
:class: only-light
:alt: The Text tab showing the rxt document with syntax highlighting, the file's name and its sync state on the tab's title line
```

```{image} ../screenshots/text-document-dark.webp
:class: only-dark
:alt: The Text tab showing the rxt document with syntax highlighting, the file's name and its sync state on the tab's title line
```

### Grammar

The header line is `rxt {{ RXT_FORMAT_VERSION }}` and states the format
version. It is quoted here from the parser itself, so a bump to the format
cannot leave this page behind.

Indentation is the dispatch. A line at column zero opens a block or sets a
document-level key; an indented line is a parameter row inside the block above
it. It is not cosmetic: an indented `plan` line is a parameter named `plan`, and
not the plan block.

Document-level keywords:

| Keyword | Takes |
|---|---|
| `rxt` | the format version, first line; a document that starts `rxt 1` numbers its atoms, and is read against the model's own list. Its `@` and `held` marks are not read, and a message says where they differ from the project |
| `project` | the project name, quoted |
| `pattern` | the data file name, quoted; the comment beside it carries the reader, digest, point count and range |
| `mode` | `rietveld`, `lebail` or `pawley` |
| `limits` | the fitted 2θ range, or `none` |
| `excluded` | the excluded regions, each low then high, or `none`; repeatable, and the lines add up |
| `plan` | the plan preset name, or `custom` for any other plan |
| `tolerance` | the intermediate-stage convergence tolerance, or `none` |
| `passes` | the Le Bail cap (`lebail_passes`); written only away from the default, and absent means 10, or 1 in an `rxt 1` document |
| `support` | the absent-phase hold's threshold in esds (`phase_support_sigma`), or `none` for no significance hold (a phase with no line in range is still held); written only away from 3, and absent means 3 |
| `closing` | the closing stage's window area fraction (`closing_window_tol`), `auto` for the fit's table to decide (1e-3 where it frees a magnetic width), or `none` for no closing stage; always written, and absent means `auto` |
| `stage` | one stage: its name, double-quoted where it holds a space or a `#`, then `free` and a comma-separated glob list (empty for a stage that frees nothing), then optionally `fix` and the globs the stage fixes after its frees (`turn_off`) |
| `phase` | opens a phase block: its index, then its name quoted, then `intensities pawley` while the phase is fitted by Pawley (or `intensities extracted`); to read, not to edit |
| `instrument` | opens the instrument block |
| `peaks` | opens the picked-line block |
| `guard` | a guard setting |

A parameter row is a dot-path, then the value, then any number of modifiers.
They render in this order:

| Modifier | Means | Editable |
|---|---|---|
| `@` before the value | this parameter is free; a bare value holds it | yes |
| the value itself | the parameter's value | yes |
| `min` / `max` | the bound the solver is given | no; bounds come from the schema rather than from this document |
| `softplus` / `logit` | read only from a document written before 1.8, as the bound it enforced: `min 0`, and `max 1` for `logit` | no; nothing writes it now |
| `locked` | structurally fixed, by symmetry or by a representation that owns the value | no |
| `mode-fixed` | held because of how the phase's intensities are fitted; Le Bail and Pawley force-fix every atom parameter, the phase scale and a texture coefficient | no |
| `esd` | the standard uncertainty the last fit produced | no; an esd is a result of a fit and not an input to one |
| `= …` | this parameter is tied, and its value follows the expression | no |

A tie renders last on its line, because the expression contains spaces and runs
to the end of the line.

Column widths are per block and not fixed across the document, which keeps a
narrow value from being padded into its neighbour.

Everything after `#` is a comment. Comments do not survive a re-render: a
document regenerated from the project has one authority, and storing your
comments in the project would make two.

### The plan block

The plan's lines are the plan `Run plan` runs. `Refine ticked` does not read
them. It refines the rows marked `@`. Where two `plan` lines are live, the last
one counts.

To choose a preset, write its name on the `plan` line. If the line says `custom`,
delete the stage lines as well. Over the project's own stage lines, a preset's name
may only be older than the preset, so Apply keeps the plan and says so.

### What is safe to edit

Values render at {{ RXT_VALUE_DIGITS }} significant digits, so the document holds
less precision than the project. That is safe, because a typed number is compared against the rendered
value rather than the stored one. Apply an untouched document and it emits no
verbs at all. Only a row whose text you actually changed becomes a call.

Five consequences:

- A read-only field is an error only when it differs. Everything can be shown
  without a "look, don't touch" syntax, because leaving it alone is not an edit.
- Every refusal is the verb's own words, with a line number attached. It is the
  same sentence the form would have given you.
- A word rietx does not know is refused with the word it is close to. On a
  `stage` line every word before the first key has to be a parameter path or a
  glob, so a misspelled key there is refused too.
- A keyword, a phase block or a parameter row written twice is refused, with
  the number of the line that already has it. `excluded` and `stage` lines
  repeat, and `plan` follows the rule above.
- A glob line is bulk sugar. Writing `profile.* @` frees everything the glob
  matches; the next render expands it into one line per parameter.

Applying goes through the same verbs a form calls and records the same history
nodes. There is no merge and no force-apply: if the project moved under your
buffer, re-read and re-apply. Your stale buffer carries the old value of every
row you did not touch, so applying it anyway would silently revert them.

`⌥`-drag is a rectangular selection, and the format aligns its columns for it:
one field down a hundred rows is a column you can select. A changed document is
a pending edit like any other: the action bar counts it, and its `Apply` applies
it. Inside the editor `⌘⏎` applies the document and runs nothing.

## The keyboard

`?` opens `Keyboard shortcuts`. The keys are these, with `Ctrl` for `⌘` off a
Mac:

| Key | Does |
|---|---|
| `⌘⏎` | `Refine ticked`, which applies waiting edits first |
| `r` | the same, in the Refinement workflow |
| `.` | run the Plan tab's selected stage |
| `/` | focus the Parameters filter |
| `f` / `x` | free / fix every parameter the filter matches |
| `⌘.` | stop the run |
| `⌘Z` / `⇧⌘Z` | undo / redo (`Ctrl+Y` too, off a Mac) the newest edit in the window; past the pending edits, check out the node before an applied edit or a run |
| `⌃1` to `⌃9` | the tab at that place, the graphs' tabs first and then the model's; `Alt+1` to `Alt+9` off a Mac |
| `⌃⇧1`, `⌃⇧2` | Console and Report, and again to close the panel; `Alt+Shift+1` and `Alt+Shift+2` off a Mac |
| `←` `→` `Home` `End` | the next, previous, first or last tab, on a focused tab; `↑` and `↓` where the tabs are a column |
| `⇧⌘E` | show or hide the project bar |
| `⌘B` | hide or show the graphs |
| `⌥⌘B` | hide or show the model |
| `⌘J` | hide or show the bottom panel |
| `⌘,` | Settings |
| `⌘K` | the command palette |
| `⌘O` | the folder browser, to open a project |
| `⇧⌘S` | `Save a copy…` |
| `⌘S` | says `Saved`; the project is already saved |
| `?` | `Keyboard shortcuts` |
| `↑` / `↓` | the previous or next pattern, in the Series workflow |
| `Esc` | back out of the menu, dialog or gesture in progress |

These keys work from a text field too. The tabs' numbers are their places, as
in VS Code, so in the Series workflow `⌃2` is Trends. `⌘1` to `⌘9` stay the
browser's.

A key with no modifier fires only when focus is not in a text field, so typing `r`
into the filter box does not start a fit. `r`, `/`, `f` and `x` act in the
Refinement workflow only, and `f` and `x` need a typed filter. `Esc` never stops
a run. That is `⌘.`, as it is across macOS, so backing out of a popover cannot
throw away a fit in flight.

## The command palette

`⌘K` is the index of what the app can do, and it is executable. It lists every
command with its key and the Python call it makes:

```text
Refine                             ⌘Enter  ref.fit(data, plan=…)
Run the stage “cell”               .       ref.run_stage(Stage(…))
Free the filtered parameters       f       ref.set_vary(glob, True)
Show the report                            ref.report()
Stop the run                       ⌘.      token.cancel()
```

Type to narrow the list, move with the arrow keys, and press `Enter` to run the
command. A command that cannot run right now is shown greyed and sorted last,
and never hidden. So the palette lists everything the app can do, rather than
what it can do at this moment. The workflows and the three themes are commands
too.

The same echo prints in the Console when you click a control. Anything you did
by pointing, you can look up as the call that did it. When a call warns, a
`warning:` line under it says what Python would have printed. A pattern that
matches no parameter is one case. Another is an atom deleted with a tie or a
restraint on it, which go too. The status bar shows a model edit's warning for
a few seconds. A session of clicking
leaves a console you can read top to bottom as the script you could have
written, and the objects it names are the ones [](../concepts/fit.md) and
[](../guides/branch.md) describe. File › Export › `Console as a Python script`
writes it to a file.

The transition is meant to be gradual. The project the GUI made is an ordinary
`.rex` directory ([](../concepts/project.md)), so open it from Python and the history the GUI
wrote is the history `Refinement.history` gives you.

(gui-attach)=
### An agent beside the window

A script or a coding agent on the same computer can work with the project you have
open. `attach` finds the window, and everything after it happens in a copy:

<!-- api-doc: no-exec — needs a window open on the reader's computer -->
```python
from rietx.gui import attach

live = attach()
print(live)                  # the project, its current step, and the mode
copy = live.copy_project()   # a Project of the agent's own
live.working("Refining the atom positions")   # you see it in the window
copy.fit(plan="mccusker_structural")          # drawn in the window as it runs
proposal = live.propose(copy, "The positions were still the CIF's",
                        title="Refine the atom positions")
print(proposal)              # whether it waits for you, and why
for reply in live.wait_for_reply():    # your notes, and your answer
    print(reply)
```

What the window then shows is [Working with your agent](gui-agent.md).
`live.proposal_mode` reads the mode you chose, and `proposal.status` is `waiting` or
`current`. `current` says the window took it in Auto, and you may not have looked yet.

`live.view` says what is on your screen, so you can ask about "this peak" in your agent's
own window and type no number. With the Pattern graph zoomed and an atom selected,
`print(live)` has the line:

```text
  on the person's screen: the pattern graph at 31.60 to 32.20 degrees 2theta; selected phases.0.atoms.O5
```

| Field | Holds |
|---|---|
| `graph` | the graph that is up, or `None` while the graphs are hidden |
| `two_theta` | the 2θ range it is zoomed to, or `None` at full scale and on a graph with no zoom |
| `selected` | the paths of the values and the atom you have selected in the Parameters panel, the atom in the Structure graph, or the background point |
| `selected_peak` | the 2θ of the line you have selected in Peaks and indexing |
| `pattern_label` | the label of the pattern of a series the Pattern graph draws or the Map marks, which `result()` does not read |

It holds what shows at that moment, and `attach` reads it once, so the agent attaches again
for a later look. A selection on a tab you have left is not in it. `view` is `None` once you
close the page. With the project open in two browser tabs, it is the tab you used last. The
view is kept in the window's memory and written to no file.

A person can keep any of it from the agent ({ref}`gui-agent-sees`). `view.withheld` then
lists the names of those fields. Each is `None`, but `selected` lists what they have
selected since. `view.turned_off` is true once they have turned the view off in Settings,
and every field is withheld. So check `withheld` before you read `None` as "nothing", and
ask the person what they mean. `print(live)` says both in words:

```text
  on the person's screen: the pattern graph; the person withheld two_theta, selected
```

An agent that fits with another mode, 2θ range or excluded region names it, as in
`project_settings=["excluded_regions"]`. Accepting then changes the setting with the fit. A
difference it does not name is refused. `live.finish_without_proposal("Preferred orientation did not
help")` ends a try that it offers nothing from. One `wait` lasts at most two minutes, and
an agent calls it again to go on waiting. A call raises once you have opened another
project in the window. The agent's copy and a fit in it go on, and the same calls work
again when you open its project again. `attach()` then finds the other project, so the
agent asks you first. A window started with
`rietx gui --watch` writes nothing and takes no proposal. `attach` reads one that watches a
project, but takes your own window on the same project before it, and never one watching a
folder of runs. It lists each watch window as watching when it names the windows open.

(gui-key)=
### The key

Every program on the computer can reach `127.0.0.1`, including those of other accounts.
So each route asks for a key, and `rietx gui` makes a new one at each start.

- A browser gets the key from the link `rietx gui` prints. A cookie keeps it, and the key
  leaves the address. The plain address then works in that browser until the window closes.
- A browser without the key meets a page that asks for it. Paste the key, or the whole link.
- A script calls `attach`, which reads the key from a file in the state directory that only
  your account can read. A program that calls the routes itself sends the header
  `Authorization: Bearer <key>`, with the key from the `url` of `rietx gui --machine`.

A request without the key is answered 403 with the code `KEY_REQUIRED`.

Two things the key does not stop. A program you run yourself can read the file, as `attach`
does. And a browser sends a cookie to every port of a host, so another local server you
open at `127.0.0.1` receives the key too. The key stops working when the window closes.

`rietx watch` and `rietx compare` ask for no key. Anyone with an account on the computer can
open their pages while they are served. {ref}`watch-access` and {ref}`compare-access` say what
such a person can do there.

## The routes

The server is the Python standard library's `http.server`, bound to `127.0.0.1`. Every route
asks for {ref}`the key <gui-key>`. Every response is JSON
except the static files and the two `curves` routes, and every request body is
JSON except the uploads. Mutating routes return 409
while a run is in flight, and that refusal outranks body validation. The
package's frozen-per-stage rule is enforced structurally rather than by
discipline.

A request that changes several things is applied whole or not at all.
`PATCH /api/params` with values, vary flags, holds, limits, restraints,
atom positions, user variables, ties and Make equal records a history node per verb, and a refusal from any of them
leaves the model and the history as they were. The refusal names the path in
`where` and the arm it came from in `details`. A position the atom's site
cannot reach is refused with the nearest position it can reach. `POST /api/project`, `PUT /api/textdoc` and
`POST /api/history/branch` follow the same rule.

A key in the request body that the route does not read is refused with 400, and
`where` names it. Nothing in that request is applied.

Non-finite floats are spelled as strings (`"Infinity"`, `"-Infinity"`, `"NaN"`)
in responses and event frames alike, because `JSON.parse` rejects the bare
tokens Python writes by default.

The `curves` routes send numbers rather than text. The body is a little-endian
uint32 giving the header's length, then a JSON header, then the arrays the
header lists, each starting on an 8-byte boundary. Floats are float64 and
indices int32, so a browser reads each array without copying it.
`rietx.viz.packed.unpack` reads one in Python.

### The build, and things that are not a project

| Route | Is |
|---|---|
| `GET /api/capabilities` | what this build can do: backends, solvers, plans, formats, contract versions |
| `GET /api/version` | the package version |
| `GET /api/help` | the help corpus the popovers and the [parameter map](parameters.md) are written from |
| `GET /api/spacegroup` | what one symbol constrains; the New project dialog's typed cell needs it before a project exists |
| `GET /api/spacegroups` | every space-group setting gemmi's tables hold, each with its number, symbol and crystal system; the Change space group dialog searches it |
| `GET /api/settings` · `POST /api/settings` | the person's own settings, the theme among them, stored beside the recent list rather than in the project; not behind the 409. `agent_view` is a page's to set, and a script that sends it gets 403 `PERSON_ONLY` |
| `GET /api/recent` | the list of recently opened projects, newest first, with a project that has moved marked `missing` |
| `POST /api/recent/remove` | take one path off that list; a path that is not on it is no error |
| `POST /api/recent/clear` | empty that list |
| `GET /api/projects` | the projects bar's list: `projects`, the `.rex` folders directly inside `folder`, and `elsewhere`, the recent ones from other folders. Each row has the Rwp of its last fit (`rwp`, a fraction), `edited` when the model was changed after that fit, `offers`, the number of an agent's proposals waiting, `run`, how far a running fit has got, and `in_use`, `missing` and `open`. `copies` lists the working copies an agent made of the project through this window, oldest first, each with its `path`, `title`, `run` and `rwp`. `files` is `null` unless the query names the row's path, as in `?files=PATH`, once for each project. It then lists the pattern, the exports and a saved series' patterns, each with its `path`, `name` and `kind`. It opens no project and writes nothing. It answers 304 to an `If-None-Match` that still holds; not behind the 409 |
| `GET /api/fs` | the filesystem browser's listing, confined to the home directory and the working directory |
| `GET /api/examples` | the example projects |
| `POST /api/examples/open` · `POST /api/examples/reset` | build one into the state directory and open it, downloading its files if the wheel lacks them; throw a copy away and rebuild it |

### The project

| Route | Is |
|---|---|
| `POST /api/project/new` · `POST /api/project/open` | create; open, replacing the session's. A create answers `warnings`, what reading the structure warned. A project [another program holds](project.md#who-may-write) answers 409 `PROJECT_IN_USE` with who and since when; `copy: true` opens a temporary copy instead, and `take_over: true` takes it from another window. The last fit's curve is computed again. The document's `drawing` is true where it takes over a second and is still to come. `GET /api/projects` then lists the folder the project is in; `from_list: true` leaves that list as it is |
| `GET /api/project` · `POST /api/project` | the project document; a merge into its settings. The document carries `data_diagnostics` and `history_diagnostics`, what the pattern reader and the history reader repaired or assumed when this session read the project (a reversed scan, a declared range restored or left off), as diagnostics with `code`, `level`, `message` and `where`; empty for a project that needed nothing. `file_diagnostics` is the same for the CIFs and the instrument profile the current step's model came from. `without_atoms` names each Rietveld phase with a cell and no atoms |
| `POST /api/project/save` | write the settings file |
| `POST /api/project/copy` | copy the `.rex` folder, history included, to a `directory` under a `name`; the session stays on the original |
| `POST /api/project/rename` · `POST /api/project/move` | rename the folder in place; move it into another `directory` |
| `POST /api/project/close` | close the project; the next launch shows the start screen |
| `POST /api/project/reveal` | show the project's folder in the file manager, with the platform's own command. `path` names another project that the last `GET /api/projects` listed, or a file it gave under one, and any other path is refused. A run does not refuse it |
| `GET /api/recovery` · `PUT /api/recovery` | the open project's pending edits, kept in the state directory apart from the project; `PUT` takes `{project, head, draft}` for any project folder, including the one that closed a moment ago, and `draft: null` deletes the copy; not behind the 409 |
| `GET /api/params` · `PATCH /api/params` | every parameter row, and the functions a formula may call; value, vary, hold, limit, restraint and position edits, user variables (a declared one's limits too), ties, Make equal's groups (`equal`, `tie_equal`), and atoms' labels and species (`atoms`) |
| `POST /api/params/formula` | what a value typed as a formula would do, without doing it: `{path, formula, variables}` answers its kind (a value, a linear tie or a formula tie), the call it makes and the value it gives. A bare atom label, such as `La`, is refused. The refusal names a value it may mean, such as `La.occ` |
| `POST /api/params/atoms` | whether an Apply would take these labels and species, `{atoms: {path: {label, species}}}`, without doing it; a refusal names the field |
| `GET /api/plan` · `PUT /api/plan` · `GET /api/plans` | the plan; replace it with `{preset}`, `{saved}` or `{plan}`; the presets |
| `GET /api/plans/saved` · `POST /api/plans/saved` · `POST /api/plans/saved/delete` | the plans saved under a name, kept in the state directory so every project sees them; save `{name, plan}`, which refuses a name already saved unless `replace` is true; delete `{name}`; not behind the 409 |
| `GET /api/plan/resolve` | the ladder: per stage, what it frees and what stays held |
| `GET /api/structure` · `PATCH /api/structure` | the model, its sites and its symmetry; a whole validated replacement |
| `POST /api/structure/aniso` | switch one atom between isotropic and anisotropic displacement |
| `POST /api/structure/feature` | switch one of a phase's corrections, `{phase, feature, on}`: `stephens_strain`, `march_dollase` with `axis`, `spherical_harmonics_texture` with `order`, or `primary_extinction`; `GET /api/structure` lists each one's state, and why one cannot be added |
| `POST /api/structure/method` | switch one phase, `{phase, method}`, between `rietveld` and `pawley`; the answer names the refine ticks that came back, and the step the atoms came from where an Adopt had replaced them |
| `POST /api/structure/position` | one atom's typed coordinate, projected onto the site's own directions; the Parameters Apply sends positions in `PATCH /api/params` instead, so a refused one refuses the whole edit |
| `GET /api/structure/symmetry` | the Wyckoff letter per atom, which costs a search per atom |
| `POST /api/structure/symmetry/preview` · `POST /api/structure/symmetry` | what a space-group change would invalidate; the change |
| `GET /api/structure3d` | the model as the geometry the 3D view draws |
| `POST /api/structure3d` | the same geometry at values sent in the body and never applied, as `POST /api/preview` takes them; writes nothing |
| `GET /api/instrument` · `PATCH /api/instrument` | the instrument, and edits to it |
| `POST /api/instrument/feature` | add to the instrument or take off it, `{feature, on}`: the surface roughness `suortti` or `pitschke`, a `hump` with `two_theta` and `height`, or a `peak` with `two_theta`; `{feature, on: false, index}` deletes one `hump` or `peak`; `GET /api/instrument` says which roughness is on, and why none can be |
| `GET /api/textdoc` · `PUT /api/textdoc` | render the `.rxt` document; apply one |

### Running, and what came back

| Route | Is |
|---|---|
| `POST /api/watch/show` · `POST /api/watch/copy` | under `rietx gui --watch`: show one history node (`node_id`), or follow the newest with `null`; open a working copy in a window of its own. For a watched folder the first takes `run`, the id of a run that `GET /api/watch/runs` lists, or `null`. That list has `folder`, `older`, the number of runs left out, and `runs`, newest first. Each run has its `id`, `name`, `null` where it was given none, `created`, `state`, `stopping`, `run`, how far it has got, `patterns`, `rwp`, a fraction, and `project`. It answers 304 to an `If-None-Match` that still holds. `GET /api/watch/curve` is the last curve of a run with no view of its own. Every other route that writes answers 403 there |
| `POST /api/run` · `POST /api/cancel` · `GET /api/run/state` | start the plan; ask it to stop between iterations; where it is. In a watching window `/api/cancel` takes `run`, the id of the run it was asked about, and answers 409 where another is on screen |
| `GET /api/result` | the fit's numbers, without the curves. It waits for the curve of a newly opened project |
| `GET /api/result/curves` | every channel of the pattern and, after a fit, its curves on the channels it kept |
| `GET /api/result/whole` | the whole `RefinementResult` as one document, curves included, as a script reads it |
| `POST /api/preview` | the calculated curve, the background, each phase, the three residuals and the ticks at values sent in the body and never applied; writes nothing, and says whether it evaluated the last compile, resized its windows or compiled afresh. Every compile cuts the peak tails where the last fit did, so at the head's values the curve and Rwp are the fit's. A Rietveld phase with a cell and no atoms adds nothing to the curve, and its ticks stay |
| `GET /api/background` | the background curve at the working state's values, the observed pattern, and the curve's esd at each fitted channel through the whole covariance of the free parameters, or on a Pawley fit the last fit's own `y_background_esd`, which the header's `band_from` tells apart; where there is no band, `band_absent` says why; `?hold=` names paths held for that answer alone, so the band shows what a pending hold would give; `?band=0` asks for the curve alone, served before the model compile the band needs, its header saying `band_pending`; writes nothing |
| `GET /api/report` · `POST /api/report/apply` | the `FitReport`; run the stage one of its suggestions names |

### Peaks and indexing

| Route | Is |
|---|---|
| `GET /api/peaks` · `POST /api/peaks` | the picked list; pick it, with `shoulders`, `two_theta_range` and `flag_contamination`; the range is `pick_peaks`'s `two_theta_limits` |
| `POST /api/peaks/add` · `POST /api/peaks/remove` · `POST /api/peaks/move` | one line, added, removed, moved |
| `POST /api/peaks/flag` · `POST /api/peaks/refit` | mark a line; refit its group |
| `POST /api/peaks/undo` · `POST /api/peaks/redo` | put the list back as it was before the last edit; make that edit again |
| `POST /api/index` · `GET /api/index/result` | search for a cell; the ranked candidates |
| `GET /api/index/ticks` | one candidate's predicted lines, for the overlay |
| `POST /api/index/adopt` | adopt any candidate as a phase with a cell and no atoms, fitted by Pawley unless `mode` says `lebail` |
| `POST /api/index/extinction` · `GET /api/index/extinction` | screen the extinction classes; the answer |

### Series and history

| Route | Is |
|---|---|
| `GET /api/series` · `PUT /api/series` | the staged pattern list; replace it whole |
| `POST /api/series/run` · `GET /api/series/result` | run the chain; its per-pattern answers and trajectories |
| `GET /api/series/curves` · `GET /api/series/history` | one member's channels and curves, as float64 arrays, by its entry (`index`) or by its place in the run's or the staged list (`pattern`, `of`), mid-run too; one member's tree |
| `GET /api/series/map` | every staged pattern's counts on one 2θ grid, and each fitted one's difference in esd, as float64 arrays |
| `GET /api/history` | the node graph |
| `GET /api/history/diff` · `GET /api/history/compare` | one node against its parent; two nodes against each other |
| `GET /api/history/curves` | one node's calculated curve, recomputed at its own values, its background, and its difference from the data in esd, for Compare |
| `POST /api/history/propose` | add the steps made in a copy of the project as a branch; `copy` is its folder, `node` its step and `why` the sentence shown beside it; `status` in the answer is `current` where the window made it so, or `waiting`, with the reason in `waiting_because`; waits up to a minute for a run in flight |
| `GET /api/agent` | whether a proposal waits (`approval`) or is taken (`auto`), the proposal the window has a notice about, in `taken` the one the fit stands at and the step before it, every one that can be answered (`waiting`, and why in `held`), and the notes and rows History draws |
| `POST /api/agent/mode` · `POST /api/agent/answer` | set that mode; `accept`, `decline` or `go_back` for the proposal `node_id`, with a `reason`; a page's to call, and a script gets 403 `PERSON_ONLY` |
| `POST /api/agent/note` · `POST /api/agent/stop` | the person's note, with the `two_theta` range they look at; stop the fit `run` in the agent's copy; a page's to call too |
| `POST /api/agent/view` | what the page shows, as `project`, `page` (which browser tab says it) and `view`: the first five fields of `live.view`, or null as that tab closes. `withhold` keeps what that view has chosen from the agent. The answer is what an agent would read; a page's to call too |
| `GET /api/agent/live` | the fit running in one of the agent's copies, with the curve, background and difference of its last finished stage, and what the agent is doing |
| `GET /api/agent/wait_for_reply` | the notes and answers the agent has not read, waiting up to `seconds` for one. `look=1` answers at once, marks none read, and is the one route that gives the `view` |
| `POST /api/agent/working` · `POST /api/agent/finish_without_proposal` | a `title` for what the agent is doing, or for a try it proposes nothing from |
| `POST /api/agent/copies` | the folder the window follows an agent's copies in |
| `POST /api/history/checkout` · `POST /api/history/branch` | restore a state; fork from one |
| `POST /api/history/tag` · `POST /api/history/annotate` | name a node; attach a note |

### Exports and uploads

| Route | Is |
|---|---|
| `POST /api/export/cif` · `POST /api/export/html` · `POST /api/export/qpa` | the refined structure; the page `rietx html` writes; the phase fractions |
| `POST /api/export/reflections` · `POST /api/export/result_json` | the reflection list; the whole result |
| `POST /api/export/instrument_profile` | the instrument, answered from the project because it needs no result |
| `POST /api/export/script` | the console as a Python script; the page holds the session's calls, so the body carries the text as `script` and the route only writes it |
| `POST /api/export/topas` · `POST /api/export/fullprof` | the working model as another program's input, through `write_topas_inp` (a whole input, the data beside it as `.xye`) and `write_fullprof_pcr`, both under `strict=False`; refused for a Le Bail project and for a phase with a cell and no atoms. `notes` lists each setting the file changed or left out, as `level`, `code`, `message` and `where`. With `"preview": true` the route writes nothing and answers `notes`, `lost` and `manual`: `lost` is the export dialog's list, groups of `setting` and `instead` (`null` for a setting left out), and `manual` the link to that program's part of the manual |
| `POST /api/export/gsas2` · `POST /api/export/gsas` | the phases with the instrument file beside them: `write_gsas2_phase_cif` and `write_gsas2_instprm`, or `write_gsas_exp` and `write_gsas_prm` (the instrument files under `strict=False`); the answer lists both files, `notes` holds what each writer left out, and `"preview": true` answers `notes`, `lost` and `manual` as above |
| `POST /api/export/series_table` | the last series answer, one row per pattern the run reached, as `SeriesResult.write_csv` writes it; refused with `NO_SERIES_RESULT` until a series has completed |
| `POST /api/upload/pattern` · `POST /api/upload/cif` · `POST /api/upload/instrument` | the three routes whose body is raw bytes rather than JSON: a file goes up as itself, with its name and reader options in the query string |
| `GET /api/upload/pattern/scans` | what each scan in a multi-scan file is, fetched when the picker is opened |

Uploads are two-phase. A file is staged and read before anything is created, and
only an opaque token crosses back, never a path. So the wizard can show you what
a file contains and what the reader made of it before you commit to a project.

[](../guides/export.md) documents what each export contains; the routes above only choose
where it is written. Without a body, an export goes into the project's `exports/`
and replaces a file of the same name there. With a `directory` and a `filename`,
it goes into that folder, which must lie under the folder browser's two roots,
and a file already there is refused unless the body says `overwrite`.

The folder verbs share three refusals. A destination folder that exists is
refused, and a folder is never replaced. A destination outside the folder
browser's roots is refused. A folder cannot be copied or moved into itself.
