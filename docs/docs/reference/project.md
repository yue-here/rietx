# Project and run directories

A rietx project is a directory ending in `.rex`, and this page lists every file rietx writes into one, the fields of `project.json`, what `Project.open` checks, and the run directories a fit writes outside a project.

The tree comes from a project built from the `fap` example, so the entries are the ones a project holds.
`Project.create` makes the directory, `Project.open` reads it, and `rietx gui my_sample.rex` opens it in the GUI.
[About the project](../concepts/project.md) gives why a project is laid out this way.

```{include} ../_generated/project.md
```

## Creating a project

<!-- api-doc: no-exec — it creates a directory from the reader's own files -->
```python
project = rx.Project.create("my_sample.rex", pattern="my_sample.xye",
                            structure=structure, instrument=instrument,
                            plan="mccusker_default")
project.fit(plan=project.doc.plan)   # the stored plan; fit() alone follows your refine flags
project.save()

project = rx.Project.open("my_sample.rex")
```

`Project.create` copies the pattern file into the directory byte for byte, reads it, writes `project.json` and starts `history.jsonl` with a root node.
`pattern=` is a path, not a `PatternData`, because the file's bytes and its esd column are what the project keeps.
Its other keywords set the first settings: `mode=`, `plan=`, `two_theta_limits=`, `excluded_regions=`, `reader_options=` (`block` or `scan`, recorded as the reader call) and `ui=`.

`Project.create` refuses a directory that already holds a `project.json`, a pattern file that does not exist, and a time-of-flight pattern.

## Opening a project

`Project.open` resumes at the history head, and appends a line to `history.jsonl` saying so.
With `read_only=True` it appends nothing, it leaves out a last history line another process is still writing, and `save`, `fit` and `run_stage` raise `io.UnsupportedOperation`, also through its `refinement`.
`Project.read_only` says how a project was opened.
The history verbs still move the project in memory, and nothing they do reaches the disk.
It re-checks every binding rather than assuming it, and each failure raises with its own message, because each has a different cause and a different fix:

| Refused when | Raises |
|---|---|
| the directory holds no `project.json` | `FileNotFoundError` |
| `project.json` was written under another major version of the project format | `ValueError`, naming both versions |
| `project.json` lists no pattern, or more than one | `ValueError` |
| the pattern file is missing from the directory | `FileNotFoundError` |
| the pattern file's bytes no longer hash to the recorded sha256 | `ValueError`: the file changed after the project was made |
| the pattern reads as time of flight | `ValueError` |
| the bytes match but this build parses them to different numbers | `ValueError`: a reader change, not a corrupt project, naming the recorded reader and options |
| `history.jsonl` is missing | `FileNotFoundError` |
| the history was recorded against a different pattern | `ValueError`, naming both fingerprints |
| the history log holds no node to resume from | `ValueError` |

A `project.json` holding a field or word this build does not know raises a `ValueError` before any of these.
Its message names the file, the place in it, such as `plan.stages.0.tie_axial`, and the name that is close.
An older release's project may spell component paths the old way in its saved plan.
`Project.open` rewrites those paths in the text before reading it, so the plan's globs still free what they freed.

Opening writes nothing.
Every verb that changes a project writes into its directory as it runs.
To try something without changing a project, open a copy: `rietx gui PROJECT.rex --scratch` copies the directory byte for byte to a temporary one and opens that ([The command line](cli.md)).

## Who may write

One program writes a project at a time.
`rietx gui` holds a project while it is open in the window, and `Refinement.fit` and `Refinement.run_stage` hold one while they run.
The holder leaves a file `writer.lock` in the project's directory.
It names the program, the computer, the person and the time, and it goes when the holder lets go.

`Project.open` always works.
A verb that writes raises `ProjectInUseError` before it does anything, in two cases that `ProjectInUseError.code` tells apart:

| `code` | Means | Do |
|---|---|---|
| `"PROJECT_IN_USE"` | another program holds the project; `ProjectInUseError.writer` says which | wait for it, or work in a copy |
| `"PROJECT_CHANGED"` | another program has written to the project since you opened it | `Project.open` it again |

The verbs that write are the fits, every edit of a parameter or a model, a checkout of another step, a tag and `Project.save`.
To read an earlier step while somebody else holds the project, take `project.history["n0002"].state`.

`writer` is a `Writer`, with the fields `program`, `pid`, `host`, `user`, `since`, `state` and `url`.
`state` is `"running"` when the holder was found alive.
It is `"unknown"` when the holder is on another computer, or on Windows, where a process number may have passed to another program.

A crash shuts nobody out.
rietx replaces the claim of a process that is gone.
A claim it cannot check, such as one from another computer in a synced folder, it never removes by itself.
The message gives the file's path, to delete when that program no longer runs.
The second check, that the log is as long as this process left it, needs no claim, so it also stops a write over one from an older rietx.
Two computers that each write their own copy of a synced folder can still lose a step, because neither sees the other's write in time.

## A saved series

The GUI saves a series in the project's `series/` folder as it is staged, and a run's answer beside it when the run ends.
`project.json` does not change, so a project holding a series opens in a rietx that knows no series.

```
my_ramp.rex/
    series/
        series.json              the patterns and the walk's settings for the next run
        data/                    each pattern file, byte for byte, one copy per distinct file
        answer/                  the last run, replaced whole by the next
            run.json             what that run used: the patterns, the settings, the plan, mode, limits and excluded regions
            result.json          the answer, a SeriesResult
            result.backward.json the second walk's answer, when the run went both ways
            history/             one history log for each pattern, as refine_sequential writes them
```

Each pattern in `series.json` and `run.json` is recorded as the project records its own pattern: the file name, the sha256 of its bytes, a fingerprint of the numbers read from it, and the reader and its options.
A file of several scans is stored once and named by each pattern read from it.
`series.json` carries its own `format_version`, `"2"` in this release.
A `"1"` file names an atom by its place in the list. It is read onto the labels of the project it sits in.
Each history log is named after its pattern's label. So the GUI refuses a label that is not a file name on every system, or that differs from another label only in case.

The answer reads without the GUI:

<!-- api-doc: no-exec — it reads a project the reader made in the GUI -->
```python
from pathlib import Path

answer = Path("my_ramp.rex/series/answer/result.json").read_text(encoding="utf-8")
series = rx.SeriesResult.model_validate_json(answer)
```

The curves are not stored.
The GUI recomputes a pattern's curves from its history log by replaying the node the run kept, against the file read with the run's own excluded regions.
The status bar counts the fits recomputed for the Map graph.

Opening the project in the GUI checks each pattern file's sha256, and its fingerprint when the file is first read.
A mismatch, a document that does not validate, or a `series.json` of another major version leaves the series on disk, opens the rest of the project, and names the reason above the Series panel's Patterns list.
A rerun writes its answer to `answer.new/` and swaps it in only when it is complete, so a crash leaves the previous answer whole.

## A project with no structure

`structure=` may be left out, which makes a pattern-only project: zero phases, for a pattern whose phase you do not know yet.

<!-- api-doc: no-exec — it creates a directory from the reader's own files -->
```python
project = rx.Project.create("unknown.rex", pattern="unknown.xye",
                            instrument=instrument)
```

Peak picking and indexing work over it, and the parameter table holds the instrument and the background.
Both routes out of it end in a phase: index the peaks and adopt a candidate cell, or build a Le Bail scaffold from a space-group symbol and the cell parameters that setting leaves free (`rietx.schemas.structure.lebail_scaffold`).
In the GUI it is the New project dialog with its `Phases` row left empty.

It cannot be refined.
A phase reaches the pattern only through `scale × |F|² × profile`, so with no phase only the background is left to fit, and a plan run over it would converge on the background and report success.
`Refinement.fit`, `Refinement.run_stage`, `refine_joint` and `refine_sequential` therefore raise `NoPhasesError` before they start.
`NoPhasesError.code` is the string `NO_PHASES`, which the GUI also gives as its reason for a disabled Run button:

```python
import rietx as rx

print(rx.NoPhasesError.code)
```

```text
NO_PHASES
```

`Refinement.predict` still works, because evaluating the background as it stands is not a refinement.

## The open project

An open project holds the session in seven attributes.

| Attribute | Holds |
|---|---|
| `Project.path` | the project directory |
| `Project.doc` | the `ProjectDoc`, which is `project.json` in memory |
| `Project.data` | the `PatternData` read back from the copied file |
| `Project.refinement` | the `Refinement`, positioned at the history head |
| `Project.history` | that refinement's `RefinementTree` |
| `Project.data_diagnostics` | what the pattern reader repaired or assumed on the last read |
| `Project.history_diagnostics` | what reading the history log repaired, on the last open ([The refinement history](history.md#repairs-on-read)) |

The two diagnostics lists are held in memory and are not `project.json` fields.
The pattern's repairs are a function of the bytes, the reader and its options, which the data reference already records.
The history's repairs are a function of the log and of the release reading it.

`Project.parameters`, `Project.fit` and `Project.run_stage` are the session verbs, with the meaning they have on `Refinement`.
Each takes the mode from the project's settings unless you pass one.
`Project.fit` takes the 2θ limits and the plan from them too, `Project.run_stage` the limits and the `phase_support_sigma` of the plan, and both record the run into `Project.live_dir`.
`Project.exports_dir` and `Project.live_dir` are the paths of `exports/` and `live/`.
`Project.data_ref` returns the pattern's `DataRef`.

## project.json

`ProjectDoc` is `project.json`, the half of a session that nothing else records.
The model state is in `history.jsonl`, whose head is the working state, so no parameter value is written in both places.
Every verb that changes the model commits a history node as it runs, so the work is on disk whether or not anyone calls `Project.save`.
`Project.save` rewrites `project.json` alone.

| Field | Holds |
|---|---|
| `ProjectDoc.patterns` | the data references, one per pattern |
| `ProjectDoc.plan` | the plan the next run will use, as a `PlanSpec` |
| `ProjectDoc.mode` | the intensity mode the next run will use |
| `ProjectDoc.two_theta_limits` | the range the next run will fit |
| `ProjectDoc.excluded_regions` | 2θ regions masked out of the residual |
| `ProjectDoc.indexing` | the next indexing run's controls |
| `ProjectDoc.history_file` | the log's filename inside the directory |
| `ProjectDoc.format_version` | the version of the `.rex` format ([Compatibility](compatibility.md#the-seven-version-strings)) |
| `ProjectDoc.package_version` | the version of rietx that wrote it |
| `ProjectDoc.created_utc`, `ProjectDoc.updated_utc` | when it was created, and when it was last saved |
| `ProjectDoc.ui` | keys a front end persists, with no schema |

The plan, the mode and the limits are what `Project.fit` and `Project.run_stage` will be called with.
A history node records a mode and limits too, as the ones a past run used.
The document says what the next run will use.
Before the first run there is no node to ask.

`ProjectDoc.patterns` is a list because stacking several patterns into one joint residual is a later milestone's work.
A project holds one pattern today, and `Project.open` refuses a document carrying more rather than opening the first.

`ProjectDoc.ui` has no schema on purpose.
A front end owns those keys and the document only stores them, so a layout change is not a schema change.

### The indexing controls

`IndexingControls` is what `ProjectDoc.indexing` persists: everything a run is asked with but the data.

| Field | Default | Holds |
|---|---|---|
| `IndexingControls.search` | every default | the `SearchSpecSpec` ([The search specification](indexing.md#the-search-specification)) |
| `IndexingControls.engines` | `None`, every engine | which engines to run; an unknown name raises `ValidationError` |
| `IndexingControls.validate_candidates` | `True` | whether to run the Pawley validation |
| `IndexingControls.check_top` | `None`, three | how many top candidates get the expensive checks, at least 1 |
| `IndexingControls.formula` | `None` | the specimen's formula, for `formula_units` |
| `IndexingControls.temperature` | `None`, 298 K | its temperature in K |

`two_theta_limits` is not a field: the project document owns it.

## The pattern reference

The pattern file is copied byte for byte, because the reader takes σ from the file's own esd column.
`Project.data_ref` returns the `DataRef` that makes those bytes trustworthy on re-open.

| Field | Holds |
|---|---|
| `DataRef.filename` | the pattern file's name inside the directory |
| `DataRef.sha256` | the digest of the file as copied, which catches an edit in place |
| `DataRef.fingerprint` | the digest of the parsed 2θ and intensity arrays, which catches a change of reader |
| `DataRef.reader`, `DataRef.options` | which pattern format claimed the file, and the reader options it was read with |
| `DataRef.n_points`, `DataRef.two_theta_range` | the number of points and the 2θ range |
| `DataRef.has_sigma` | whether σ was measured, from an esd column or the format's own counting convention, rather than the Poisson fallback |

The reader call is part of the reference, because a pdCIF holding a measured and a calculated block is a different pattern depending on the block.
Agreeing bytes with a disagreeing fingerprint mean the reader changed, and the file is intact.
`DataRef.has_sigma` is a property of every fit in the project that is invisible once the data are read, so it is written down.

## Fit range and excluded regions

`Project.set_excluded_regions` records regions to leave out of the fit, in the document and on the data together.
They live in `project.json` because they are protocol that neither the pattern file nor a history node records.
An inverted or empty interval is refused rather than reordered.

`Project.fitted_mask` answers which channels the next run fits: the excluded regions intersected with `ProjectDoc.two_theta_limits`.
`rietx.project.fitted_mask` asks the same of any pattern:

```python
import rietx as rx
from rietx.examples import examples_dir
from rietx.project import fitted_mask

data = rx.read_pattern(examples_dir() / "11BM_NAC.fxye")
print(len(data.two_theta), int(fitted_mask(data, (2.0, 24.0)).sum()))
data.excluded_regions = [(7.4, 7.6)]
print(int(fitted_mask(data, (2.0, 24.0)).sum()))
```

```text
59498 22003
21803
```

On the 11-BM NAC pattern, limits of 2–24° keep 22 003 of 59 498 channels, and excluding 7.4–7.6° as well removes 200 more.

## Run directories outside a project

A fit records itself into a run directory unless recording is switched off ([How to watch or stop a running fit](../guides/watch.md)).
A fit from a project records into the project's `live/`.
Any other fit records under `.rietx/runs/` in its working directory, one directory per fit, named for the date, the time and the process id, such as `20261020-030217-66184`.
A fit given `telemetry=` records into the directory it names instead.

```text
.rietx/runs/
    .gitignore
    20261020-030217-66184/
        events.jsonl
        snapshot.json
        summary.txt
        meta.json
        status.json
        run.lock
```

The generated table above gives what each file holds.
The `.gitignore` holds `*`, so runs stay out of `git status`.
rietx writes it only into a runs root it chose itself, and leaves a directory named with `telemetry=` alone.
A directory named for the whole process by `RIETX_RUNS_DIR` or `rietx.runs.set_root` counts as one rietx chose, so it gets the retention below, and the `.gitignore` too if it was empty.

Two directories are spelled `.rietx`, and they have nothing to do with each other.
`$HOME/.rietx` holds the GUI's per-user state: the recent list and the theme.
`--state-dir` or `RIETX_STATE_DIR` moves it.
The runs root is relative to the working directory unless `RIETX_RUNS_DIR` or `rietx.runs.set_root` names one for the whole process ({ref}`guide-embed`).
`RIETX_STATE_DIR` does not move it.
A fit run inside somebody else's package leaves `.rietx/` in their working directory, and `RIETX_TELEMETRY=0` is how a process declines.

### Retention

The first time a process records under a runs root that rietx chose, it prunes that root by age and size, never by count.
When the root holds more than 1 GiB, rietx deletes finished runs older than a week, oldest first, until the root is under 1 GiB.
If the root is over the limit with nothing old enough to delete, rietx warns and keeps everything.
A directory is deleted only if its name is a run id, it sits directly under the root, and its `meta.json` carries rietx's record tag, so a directory a user made there is never pruned.

### What a run records

`events.jsonl` holds every free parameter's value at every recorded evaluation, with the stage boundaries and the statistics at each.
`snapshot.json` holds the observed, calculated and difference curves of the last finished stage, decimated for drawing, and is rewritten each stage.
A series adds files of its own, which `rietx gui --watch` draws from.
`series.json` lists the patterns, their axis values and their order, and `series.jsonl` gains a line of values and esds as each pattern lands.
`series-0000.bin` and its siblings hold one pattern each with its fit, decimated as the snapshot is, and `series_result.json` is the whole `SeriesResult` at the end.
They take about 170 kB a pattern on a laboratory pattern of 5753 points, so 17 MB for a hundred patterns.
A series inside a project's `live/` writes no curve files.
No pattern file is copied into a run.

The decimation keeps the minimum and the maximum of every curve in each of 2000 bins, the 4000-point budget the GUI and the comparison page use too.
Where the curves' extremes fall at different points a bin keeps more than two, so the drawn count can pass 4000.
A long pattern reaches a run as a picture of itself, and a short one arrives nearly whole: the fluorapatite pattern's 5753 points reached the snapshot as 5221.

`meta.json` holds the run's label, its start time, the rietx version, the working directory and the command line.
`status.json` holds the state (`running`, `done`, `failed` or `cancelled`), the process id and host, a heartbeat time, the current stage and its index of how many, and Rwp, the goodness of fit, χ² and the number of free parameters at that stage.
A series member's run adds its place in the series, and a run that stopped recording, or declined a stop request, says why.
`run.lock` is held locked while the fitting process lives, and `cancel` appears when a viewer asks the fit to stop.

The run directory carries no version string ({ref}`provisional-by-declaration`).
A run holds every free parameter's trajectory and most of the observed pattern, so set `RIETX_TELEMETRY=0` where the refinement is confidential and the working directory is shared.
