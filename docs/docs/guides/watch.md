(guide-watch)=
# How to watch or stop a running fit

Run `rietx watch` in the directory the fit was started from, and it lists every recorded run, plots the one you pick and gives a running fit a stop button.

Every fit records itself without being asked, so this works for a fit started from a script, a notebook or an agent.
To stop a fit from your own code instead, pass it a `CancelToken`.

## Watch a fit

```console
$ rietx watch --open
```

The page lists the runs under the working directory, newest first, and shows the newest until you select another.
The selected run shows its status line, the observed and calculated pattern as of the last finished stage, and its event log.
`--port` sets the port (8899 by default).

A fit records into `.rietx/runs/` under the directory it ran in.
A fit started from a project records into the project's `live/` directory.
Pass a run's directory to open it directly:

```console
$ rietx watch ./my_sample.rex/live
```

Without a name, a run's row shows the name of its working directory or project.
Pass `label=` to the fit to name it, which tells forty fits started from one directory apart:

<!-- api-doc: no-exec — it refines your own pattern -->
```python
result = ref.fit(data, label="candidate-07 rutile")
```

The `state` column says whether each run is still going:

| State | Means |
|---|---|
| `running` | a process on this machine is writing the run |
| `done`, `failed`, `cancelled` | the run recorded how it ended |
| `abandoned` | the run says it is running, but no process is writing it, as after a crash |
| `unknown` | this machine cannot tell, for example because the run was written on another host |

## Watch one project in the GUI

```console
$ rietx gui --watch my_sample.rex
```

This opens the GUI's own window on a project another process refines.
The graphs, the parameters, the history, the Console and the report follow each stage as it finishes.
You can start it first: the window waits until the project exists.

The window changes nothing in the project.
The controls that edit the model or start a run are absent or greyed.

In the History tab, `Show` draws an earlier step in every panel, and `Compare` lays its curve over the one on screen.
The graph and its key call the curve by that step's number.
The window then stays at that step while new ones arrive, and `Back to live` follows the newest again.
Where the other process has changed a value since its last fit, the curve is called `Current values`.
`Stop` asks first, then stops the fit as below.
`Open a working copy` starts an ordinary GUI window on a copy of the project as it stands.

The report is recomputed from the history, which keeps each parameter's esd and no covariance.
The window computes the covariance again, so distances and phase fractions have the esds the fit gave them.
It shows no table of correlations.
A fit made without a project is followed in its folder, as below.

## Watch a series, a batch or a fit with no project

```console
$ rietx gui --watch .
```

Give `--watch` a folder in place of a project, and the window follows the newest run recorded there.
It reads the runs in the folder itself, where a fit started with `telemetry=` writes them.
It also reads `.rietx/runs/` in it, where a fit started from that folder leaves them, and the `live/` folder of each project directly inside it.
It looks no deeper.

The folder button at the left of the top bar lists those runs, the newest first.
A run in progress shows its stage and the number of stages, as in `fitting 2/6`, and a series shows its pattern.
A finished fit shows its last Rwp, and a finished series the number of its patterns.
Other rows say `stopping`, `stopped`, `failed`, or `unfinished` for a run whose process ended without finishing it.
The tooltip gives the whole name, when the run started and the project it belongs to.
Name each run with `label=`.
A run without one is listed by the time it started, after its project's name if it has one.
The list holds the newest 500 runs, and says how many older ones it leaves out.

A click on a row shows that run and stays with it while others start.
The top bar then counts the new runs, and `Back to live` follows the newest again.
`Stop` asks first, then stops the run on screen and no other.

A series opens on the Series workflow's own graphs.
`Patterns` lists each file, its place in the order and its axis value, with the script that gave them.
`Run` fills as each pattern lands.
`Trends` plots the values and esds of the patterns that have landed, and `Map` shows every pattern's counts and the difference of the fitted ones.
A row draws that pattern with its fit.
All of it stays after the series ends, is stopped or crashes.

Any other run shows its name, its state and the curve of its last finished stage.
A joint fit records no curve.

A series run inside a project's `live/` folder is shown in that project's window, under `Series`.
It records its values and no curves, so `Pattern` and `Map` are empty there.

## Stop a fit from the page

A `running` run has a stop button, which asks you to confirm.
The fit stops at its next residual evaluation, usually within a fraction of a second.
In the process running the fit, `fit` raises `RefinementCancelled`, as if the fit had been given a cancel token and the token had been set.
A script that doesn't catch the exception prints a traceback and exits.

The stages that finished are kept, and the model stands at the last of them.
The stage in flight is abandoned: it records no history node, and the model goes back to the values that stage started from.

Only a run being written on this machine can be stopped.
`rietx watch --read-only` serves the same page without the stop button.
Use it on a computer you share, because the page asks for no key and anyone with an account there can open it ({ref}`watch-access`).

## Stop a fit from your own code

Pass `fit` a `CancelToken` and call `CancelToken.cancel` from anywhere, usually another thread.
This script stops a fit from its own event stream when the first stage ends, so the run stops at the same place every time:

```{literalinclude} ../../../examples/guides/watch.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/watch.py -->
```text
started scale_bkg
ended scale_bkg converged
started displacement
ended displacement cancelled
abandoned: displacement
completed: ['scale_bkg']
working state at node n0001
```

The token is read between residual evaluations, so the fit never stops part-way through one.
`RefinementCancelled` carries three fields:

- `stage`, the name of the abandoned stage;
- `completed_stages`, a `StageResult` for each stage that finished, empty if the first stage was cancelled;
- `node_id`, the history node the model now stands at, or `None` if no stage finished or the history is switched off.

A cancelled fit therefore loses only the stage in flight.
The full script is `examples/guides/watch.py`.

## Read the events yourself

`events=` takes a function, called with each event as a dictionary, or a file path, to which each event is appended as one line of JSON.
Each event has a `kind`, a time `t` and a `data` dictionary.
The kinds are `fit_start` and `fit_end`, `stage_start` and `stage_end`, and `eval` for each residual evaluation.

Read `data` with `.get`, because a later version of rietx may add fields to a kind.
A cancelled fit's `fit_end` carries no statistics.
An exception raised in your function stops the fit, since the function is yours.

## Draw the fit as it runs

To draw the curve and the atoms while the fit runs, pass `events=rietx.history.EventStream(callback=draw, preview=True)`.
Each accepted `eval` then reaches `draw` with a `preview` key beside `data`.
`preview["two_theta"]` and `preview["y_calc"]` are arrays on the grid the stage fits.
On a time-of-flight bank the grid is `preview["tof"]`, in µs, as `RefinementResult.tof` is.
`preview["values"]` holds every parameter that can move in the stage, by its path, with the atom coordinates and lattice parameters as absolute values.
On a magnetic fit the moment components are not among them, because they are refreshed only when a stage commits (issue #1626).
So `draw` needs no second refinement and no `predict()` call, which compiles a model on every frame.
In a Le Bail fit, `y_calc` uses the intensities extracted before the stage's solve, so it moves when the stage ends and they are extracted again.

The preview reaches your function and nothing else.
The file you name, the run directory and `progress=` write the same lines with it on and off.
Copy an array you keep after `draw` returns.
`preview=True` without a callback raises `ValueError`, and so does a joint fit given one.

## Switch recording off

| Setting | Reaches |
|---|---|
| `RIETX_TELEMETRY=0` in the environment | this process and every process it starts |
| `telemetry=False` on a call | that call |
| `rietx.runs.set_enabled(False)` | this process, until you set it back |
| `telemetry="/some/dir"` on a call | records, into the directory you name |
| `RIETX_RUNS_DIR=/some/dir` or `rietx.runs.set_root("/some/dir")` | records, every fit in the process, into the directory you name |

`RIETX_TELEMETRY=0` wins over `telemetry=`.
Only `rietx.runs.set_enabled(True)` turns recording back on in a process started with `RIETX_TELEMETRY=0`.
A run that is not recorded can't be watched, and has no stop button.
Where an application sets these once for itself is in [How to embed rietx in an application](embed.md).

:::{warning}
A run directory holds every free parameter's value at every recorded evaluation.
It also holds the observed intensities at most of the pattern's points, so that the page can draw the plot.
Set `RIETX_TELEMETRY=0` where the refinement or the data are confidential and the working directory is shared.
:::

A failure to write a run never stops the fit.
The recorder stops, warns once per process and, where it can still write, says why in the run's `status.json`.

## See also

- [How to run a plan one stage at a time](stage.md) takes `events=` and `cancel=` too.
