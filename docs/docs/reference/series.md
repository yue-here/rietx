# Sequential refinement

This page gives the calls that fit patterns one after another, their arguments, what crosses between patterns, the `SeriesResult` and its trajectories, the checks against a trend the chain made, and events and cancellation.

A series is N separate refinements in order, each starting from the answer of the one before.
A joint fit is one refinement whose residual stacks several patterns, and the patterns share the parameters that describe the specimen ([Joint refinement](joint.md)).

|  | Series | Joint fit |
|---|---|---|
| Residual | N of them, solved one at a time | one, with every pattern's points in it |
| What crosses a pattern | the starting values | the shared parameters themselves |
| Answer | a trajectory, such as a(T) or w(t) | one set of numbers, informed by every pattern |
| Used for | an in-situ ramp, a parametric sweep, a tray of specimens | one specimen measured twice, at two wavelengths or on two instruments |
| Entry point | `SequentialRefinement`, `refine_sequential` | `JointRefinement`, `refine_joint` |
| Modes | any | Rietveld or Pawley |

The question is whether the specimen changed.
Eight mixtures with different compositions are eight specimens, so their cells are eight measurements and a series is the right shape.
One powder measured at two wavelengths is one specimen, so its cell is one number and a joint fit is the right shape.

Fitting a(T) to a functional form of T across every pattern at once is parametric refinement {cite}`stinton2007`.
It puts every pattern in one residual, so it is a joint fit ([Parametric refinement](parametric.md)).
[How to fit a temperature series](../guides/series.md) runs a series from start to finish.

## Entry points

`SequentialRefinement` takes the starting models once, or a finished fit's `Refinement` ([Constraints on every pattern](#constraints-on-every-pattern)), and the patterns at `SequentialRefinement.fit`.
`refine_sequential` is the same run as one call.

<!-- api-doc: no-exec — it refines the reader's own series of patterns -->
```python
import rietx as rx

series = rx.SequentialRefinement(structure, instrument)
result = series.fit(patterns, plan="mccusker_default", x=temperatures, x_label="T (K)")

result = rx.refine_sequential(patterns, structure, instrument, plan="mccusker_default",
                              x=temperatures, x_label="T (K)")
```

Without `plan`, every pattern refines the parameters set to refine on the models you pass, as a single fit does ([Entry points](refinement.md#entry-points)).
A `constrain` function can set more on one pattern.
Where nothing is set to refine, or nobody has set the background or a phase's scale, the series raises a `ValueError`.
It raises before the first fit, or at the pattern whose `prepare` or `constrain` left the choice open.
It never quarantines a pattern for this.

Both return a `SeriesResult`.
The runner keeps more after a fit:

| Attribute | Holds |
|---|---|
| `SequentialRefinement.results_` | each pattern's full `RefinementResult`, with its curves |
| `SequentialRefinement.trees_` | each pattern's history tree |
| `SequentialRefinement.result_` | the `SeriesResult` that was returned |
| `SequentialRefinement.forward_` | under `direction="both"`, the forward chain's `SeriesResult`, set before the backward chain starts; `None` on a one-direction run |
| `SequentialRefinement.backward_` | the backward chain's `SeriesResult`, when one ran |
| `SequentialRefinement.failures_` | the patterns on which every attempt raised, as `SeriesFailure` rows |
| `SequentialRefinement.fitted_structures`, `SequentialRefinement.fitted_instruments` | each entry's refined models, in series order; a pattern that failed has none, so these can be shorter than the patterns |
| `SequentialRefinement.structure`, `SequentialRefinement.instrument` | deep copies of the models you passed, so a fit leaves your originals as they were |

`SequentialRefinement.forward_` lets an `events=` callback judge the forward trajectory when the first event stamped `series_pass="backward"` arrives.
It carries every diagnostic of the forward chain and none from the comparison of the two chains, and it is not rewritten when the run finishes.

Five settings are constructor arguments, because they describe the whole chain: `backend`, `solver`, `history`, `SequentialRefinement.carry` and `SequentialRefinement.carry_hkl_intensities`.
[Entry points](refinement.md#entry-points) gives where each setting of a single fit goes.

`history` behaves as it does for a single refinement ([The history setting](history.md#the-history-setting)), with one addition.
Given a directory, each pattern's first attempt is written to `<dir>/<label>.jsonl`.
A label that cannot name a file on every system is refused before any fit: one that holds `/ \ : * ? " < > |`, a Windows device name such as `NUL`, or one of two labels that differ only in case.
A later attempt on the same pattern writes `<label>.warm_staged.jsonl` or `<label>.cold.jsonl`, and the backward chain of `direction="both"` adds `.backward` before that suffix.
So the tree a refitted pattern's `SeriesEntry.node_id` points into is in the suffixed file.
There is one tree per fit and none for the series.
A tree is pinned to its pattern by a data fingerprint, and that pin stops a node being replayed against the wrong data.
The chain is recorded instead as annotation notes on each tree's root node ([Tags and annotations](history.md#tags-and-annotations)).
The default is `False`, because a long series makes many trees.

### Series coordinate

`x` is the series coordinate: the quantity the experiment varied, or on an in-situ run the point of the experiment.
A vendor file records it where its format has a field for it, and the reader puts it in the pattern's own metadata.

<!-- api-doc: no-exec — reads a multi-scan file that does not ship with rietx -->
```python
import rietx as rx

patterns = [rx.read_pattern("ramp.raw", scan=i) for i in range(68)]
temperatures = [float(p.metadata["temperature_k"]) for p in patterns]
```

`PatternData.metadata` holds strings, so the conversion is yours.
Read the key with `dict.get` and refuse to go on when it is missing.
An absent key is a file that recorded nothing, and not a specimen at ambient temperature.
Bruker `.raw` version 3, FullProf `XYDATA` and `Ins = 8`, HDF5 and APS 11-BM headers can hold one.
A reader does not guess a temperature from an axis named for something else.

`rietx.io.readers.list_scans` answers the same question without reading the patterns.
It returns one `rietx.io.formats.base.ScanInfo` per scan, each carrying its `index`, `n_points`, the stepped range and the temperature where the file gave one.
The temperature also appears in its `label`, since the scans of a reel are otherwise indistinguishable.

### Arguments of `fit`

`SequentialRefinement.fit` and `refine_sequential` take these.

| Argument | Default | Does |
|---|---|---|
| `patterns` | required | the series, in order; each pattern keeps its own σ, and patterns are never pooled |
| `x`, `x_label` | `None`, `"index"` | the series coordinate and its name; without `x` the pattern index is the axis, and with `x` but no `x_label` the name is `"x"` |
| `labels` | each pattern's file name, else `p000`, `p001`, … | a name per pattern, used in messages, tables and history filenames |
| `mode` | `"rietveld"` | as for a single fit: `"rietveld"`, `"lebail"` or `"pawley"` |
| `plan` | `None` | the plan run on the first pattern and on any pattern refitted from the starting models |
| `staged` | `None` | `None` walks the plan on the first pattern and collapses it into one stage for a warm-started one; `True` walks it on every pattern; `False` refines everything at once on every pattern |
| `two_theta_limits`, `d_limits` | `None` | one fit range, in degrees 2θ or in Å, applied to every pattern |
| `direction` | `"forward"` | `"forward"`, `"backward"` or `"both"` ([Forward and backward chains](#forward-and-backward-chains)) |
| `reseed`, `reseed_factor` | `True`, `None` | whether a rejected or raised warm start climbs the ladder, and your own Rwp fence as a multiple of the accepted median, none by default ([Restart ladder](#restart-ladder)) |
| `first_rung_factor` | `None` | your own bound on the first attempt, a multiple of the dearest one this chain has converged; none by default |
| `verify_steps` | 0 | how many pattern pairs with the largest steps to re-measure, each by refitting its two patterns cold and independently ([Steps between patterns](#steps-between-patterns)) |
| `moment_intervals` | `True` | whether each pattern gets the profile interval of a moment whose esd assumes a direction, at tens of refits each; `False` skips them ([The error of a moment beside a fixed direction](#the-error-of-a-moment-beside-a-fixed-direction)) |
| `prepare` | `None` | `(index, data, structure, instrument) -> None`, called on the warmed models before each pattern's fit |
| `declare` | `None` | a `rietx.Declaration` of each parameter's kind; a series honours `per_pattern` and `held` ([Each parameter's kind](#each-parameters-kind)) |
| `constrain` | `None` | `(index, ref) -> None`, called on each pattern's `Refinement` before its fit, where a tie, a named variable or a hold is declared |
| `on_result` | `None` | `(index, result) -> None`, called with each pattern's full result as it finishes |
| `on_error` | `"carry"` | what a pattern on which every attempt raised does to the chain: `"carry"` warm-starts its successor from the last accepted pattern, `"skip"` starts it cold, `"raise"` ends the chain in the exception |
| `events`, `cancel`, `telemetry`, `label`, `progress` | `None` | as on `Refinement.fit`, per pattern ([Events, history and cancellation](#events-history-and-cancellation)) |

`staged` sets the first attempt on each warm-started pattern, and the ladder may use the full plan later ([Restart ladder](#restart-ladder)).
The staged order keeps early stages well conditioned from a poor starting model, and a converged neighbour is not a poor starting model, so the default collapses the plan.
When the neighbour is not a good start either and the warm fit diverges, the ladder refits it.
A collapse every pattern shares converges, so nothing refits it, and no Rwp fence would either, because the median rises with it.
With a plan that frees U, V and W, read `RESOLUTION_UNCONSTRAINED` in the code counts ([Per-pattern codes counted](#per-pattern-codes-counted)): on the round-robin mixtures it named six or seven of eight patterns under the default and none under `staged=True`.

## Carried parameters

`SequentialRefinement.carry` is a list of dot-path globs, matched as `Refinement.set_vary` matches them, naming the parameters carried from one pattern to the next.
The default is `["*"]`, every parameter.
A parameter it leaves out restarts from the starting model on every pattern.

A refined atomic coordinate crosses as its site's displacement.
The degree of freedom a plan frees (`phases.*.atoms.*.dof.*`) is rebuilt at zero for every fit, so the chain carries where the fit moved the atom.
A glob naming either the coordinate or its degree of freedom moves every coordinate the site ties to it, and the atom stays on its special position.
The degree of freedom's value is measured from where its fit began, which in a chain is the previous pattern's answer, so its trajectory is each pattern's step.
Chart the coordinate rows instead.
They carry the same esd, and `SeriesResult.steps` and `SeriesResult.direction_gaps` list them.

A Le Bail or Pawley pattern's per-hkl intensities are not parameters, so no glob reaches them.
`SequentialRefinement.carry_hkl_intensities` decides whether they cross.
The default, `True`, seeds each warm pattern from its predecessor's intensities, matched by hkl.
With `False`, every pattern's extraction starts afresh, as the first pattern's does.

Carrying everything is cheap: on the eight IUCr round-robin sample-1 mixtures the chain took 3.0 times fewer iterations than independent fits.

`prepare` is for a parameter estimated afresh from each pattern, which no `carry` glob can express.
Excluding the phase scales from `carry` on that round-robin series would fall back to the first mixture's guess.

### Each parameter's kind

`declare` takes the `rietx.Declaration` of [Joint refinement](joint.md#shared-parameters).
A series refines every parameter on each pattern, so `per_pattern` changes nothing here.
`held` holds its paths on every pattern, on every attempt of the restart ladder, at the value your models carry.

<!-- api-doc: no-exec — it refines the reader's own series of patterns -->
```python
instrument.zero_shift.value = 0.00797
series = rx.SequentialRefinement(structure, instrument)
result = series.fit(patterns, plan="mccusker_default",
                    declare=rx.Declaration(held=["instrument.zero_shift"]))
```

`shared` and `parametric` raise before any fit and name `rietx.refine_joint`, since one value across the patterns needs one least-squares problem.

### Constraints on every pattern

A tie and a named variable live on a `Refinement` and in no model, so no `carry` glob reaches them.
A series started from the `Refinement` that holds them declares them on every pattern: `rx.refine_sequential(patterns, ref)`.
The series takes the fitted models with their settings, limits and restraints, and the ties and variables.
It does not take the plan, mode, fit range, `backend`, `solver` or extracted intensities.
Built from `ref.structure` and `ref.instrument` instead, it takes the models alone, and a tied parameter refines freely.
A `Refinement` brings its instrument, so passing one beside it raises a `TypeError`.

`constrain` declares them pattern by pattern, after those of the `Refinement` the series started from ([How to tie parameters together](../guides/tie.md)).

<!-- api-doc: no-exec — it refines the reader's own series of patterns -->
```python
def constrain(index, ref):
    ref.add_variable("B_site", 0.5, min=0.0, max=5.0)
    ref.tie_equal(["phases.0.atoms.La.biso", "phases.0.atoms.B.biso"],
                  source="vars.B_site")

result = series.fit(patterns, plan="mccusker_default", constrain=constrain)
```

The function runs once per fit: every attempt of the restart ladder calls it, and so does each cold refit `verify_steps` runs.
A raise inside it ends the series, as a raise in `prepare` does.

A held path drops out of that pattern's `SeriesEntry.parameters` and out of the trajectory, because a held value is your input and not a measurement.

`vars.B_site` is an ordinary dot-path, so `carry` governs it like any other parameter, and the variable warm-starts from the last accepted pattern.
`carry=["phases.*.cell.*", "vars.*"]` carries exactly what that glob says.

A coordinate's degree of freedom tied to a variable is where the two carries meet.
The carried coordinate already holds the variable's fitted displacement.
The chain therefore takes that displacement back out before warming the variable, and the pattern starts where its predecessor left the atom rather than one displacement further on.
Leave `vars.*` out of `carry` and the coordinate restarts with its variable.

## Series result

`SeriesResult` is the serialisable answer, a few kB of refined values, esds, agreement indices and diagnostics.
It stores no curves, which for nine patterns come to about 2 MB of JSON already on disk as the input files.
The curves stay on `SequentialRefinement.results_`.
[Series result fields](result-fields-series.md) says what each field holds and what it means when it is empty.

| Member | Holds |
|---|---|
| `SeriesResult.entries` | one `SeriesEntry` per pattern, in series order |
| `SeriesResult.mode` | the mode the series was fitted in |
| `SeriesResult.direction` | `"forward"`, `"backward"` or `"both"` |
| `SeriesResult.backward` | under `"both"`, the reverse chain's own `SeriesResult`; else `None` |
| `SeriesResult.x_label` | the axis name |
| `SeriesResult.diagnostics` | the series diagnostics ([Series diagnostics](#series-diagnostics)) |
| `SeriesResult.code_counts` | one `SeriesCodeCount` per per-pattern code and parameter, largest count first ([Per-pattern codes counted](#per-pattern-codes-counted)); `None` in a document written before the field existed |
| `SeriesResult.direction_gaps` | under `direction="both"`, one `DirectionGap` per path and pattern, largest in esds first ([Forward and backward chains](#forward-and-backward-chains)); `None` when the comparison did not run |
| `SeriesResult.steps` | one `SeriesStep` per step of every refined path between consecutive patterns, largest in esds first ([Steps between patterns](#steps-between-patterns)); `None` in a document written before the field existed |
| `SeriesResult.relative_paths`, `SeriesResult.angle_paths` | the paths whose value is a step from where each fit began, and the angle paths ([Paths to plot](#paths-to-plot)) |
| `SeriesResult.phase_names`, `SeriesResult.atom_labels` | the series numbering ([below](#phases-and-atoms-added-or-removed)) |
| `SeriesResult.failures`, `SeriesResult.n_failed` | the patterns on which every attempt raised, and how many ([Restart ladder](#restart-ladder)) |
| `SeriesResult.provenance` | package version, timestamp and settings, as for a single fit |
| `SeriesResult.x` | the axis: the coordinate given, or the pattern index |
| `SeriesResult.labels` | one label per entry |
| `SeriesResult.rwp` | one Rwp per entry |
| `SeriesResult.n_iterations` | residual evaluations summed over the entries: the reported chain, not the whole run |
| `SeriesResult.summary` | the printed view, which `str(result)` returns ([Printing a result](result.md#printing-a-result)) |

It iterates, indexes and has a length, so `for entry in result` walks the patterns in order.
`SeriesResult.diagnostics` is the place to start reading a series.
A series is where one unread warning multiplies: in the in-situ run this diagnostic comes from, 425 `BOUND_HIT` findings went unread across 68 patterns, and the parameters they named were quoted as a measured trajectory.

### Series entry

`SeriesEntry` is one pattern's place in the series and how its fit went.

| Field | Holds |
|---|---|
| `SeriesEntry.index` | position in the series |
| `SeriesEntry.label` | its name |
| `SeriesEntry.x` | its coordinate, or `None` when none was given |
| `SeriesEntry.status` | `"converged"`, `"max_iter"` or `"diverged"` |
| `SeriesEntry.statistics` | that pattern's own `Statistics` |
| `SeriesEntry.parameters` | the `RefinedParameter` rows the fit determined |
| `SeriesEntry.qpa` | the phase quantities, when the fit produced them |
| `SeriesEntry.phase_agreement` | per-phase `PhaseAgreement` (R<sub>Bragg</sub>, R<sub>F</sub>), empty outside Rietveld mode |
| `SeriesEntry.magnetic` | one `MomentEvidence` per magnetic site ([Magnetic moment across a transition](#magnetic-moment-across-a-transition)) |
| `SeriesEntry.restraints`, `SeriesEntry.absorption`, `SeriesEntry.microstructure`, `SeriesEntry.air_scatter_chi2_share`, `SeriesEntry.roughness_intensity_decrease`, `SeriesEntry.hump_width_ratios`, `SeriesEntry.low_angle_residual`, `SeriesEntry.overlap_groups` | that pattern's copy of the [result's](result.md) field of the same name, empty or `None` where the result's is |
| `SeriesEntry.diagnostics` | that pattern's own diagnostics |
| `SeriesEntry.n_iterations` | residual evaluations over every attempt on this pattern that returned a fit |
| `SeriesEntry.reseeded` | the warm start was rejected and the pattern was refitted cold |
| `SeriesEntry.rwp_warm` | the Rwp the first, warm attempt reached, set whenever the ladder escalated |
| `SeriesEntry.rung` | which attempt produced these values: `"warm"`, `"warm_staged"` or `"cold"` |
| `SeriesEntry.rungs_tried` | every attempt made, in ladder order |
| `SeriesEntry.rungs_raised` | the attempts among those whose fit raised, each with `repr` of the exception |
| `SeriesEntry.rwp_over_median` | the kept attempt's Rwp over the median Rwp of the patterns accepted before it in the walk, with no threshold; `None` where no median existed, on the first pattern walked or after every earlier pattern was quarantined |
| `SeriesEntry.warm_gof_over_seed` | the first warm attempt's GoF over the GoF of the pattern its warm start came from, a record and no trigger: a high value is a reason to rerun that pattern with `staged=True` ([Restart ladder](series-ladder.md#restart-ladder)); `None` without a warm start or when that attempt raised |
| `SeriesEntry.seeded_from` | the index of the pattern whose fitted state seeded this pattern's warm rungs: the last one accepted before it in the walk, which skips a quarantined pattern; `None` where there was no warm start |
| `SeriesEntry.carried` | whether the chain carried this pattern on, as a start for the next and in the median; `False` where the fit was rejected, or fits no better than the background alone ([Quarantine](series-ladder.md#quarantine)); `None` in a series stored before the field |
| `SeriesEntry.floored` | the moment modulus paths that reached the kept attempt at their floor, because the pattern it warm-started from did not support them; empty when the kept attempt started cold |
| `SeriesEntry.held_values` | each path `declare` or the `constrain` hook held on this pattern, with its value, site coordinate DOFs left out; `None` where nothing was held |
| `SeriesEntry.held_shift_over_esd` | per held path, how many esds this pattern's data would move it if freed alone, signed, with no threshold; `None` where nothing was held, or for a path no fit could free or the data cannot see |
| `SeriesEntry.pattern_paths` | this pattern's own path, where it differs |
| `SeriesEntry.node_id`, `SeriesEntry.tree_id` | where this pattern's history lives |

`SeriesEntry.value` and `SeriesEntry.stderr` look a path up in the entry's parameters, `None` when it is absent.

`SeriesEntry.rung` and `SeriesEntry.reseeded` answer different questions.
`rung` says where the numbers came from, and the first pattern of a chain is always `"cold"` because it has no predecessor.
`reseeded` says whether the chain was broken here.
`"warm_staged"` does not set it, because it is still a warm start.

`SeriesEntry.phase_agreement` does not test whether a minor phase is real.
Both indices are biased towards the model being tested, and a trace phase's index is not comparable with the major phase's ([Structure agreement indices](result.md#structure-agreement-indices)).
In a series the field serves the trajectory: one pattern's R<sub>Bragg</sub> is a value, and sixty of them are a shape.
Whether the data can see a phase at all is measured by [`PHASE_UNCONSTRAINED`](diagnostics-refinement.md#phase_unconstrained), from each phase scale's value over its counting-noise esd.
It reaches an entry through `SeriesEntry.diagnostics`, and `SeriesResult.code_counts` counts it over the chain.
Read R<sub>Bragg</sub> beside that, and beside the weight fraction with its esd.

### A phase that appears part-way

In an in-situ series a product phase is often in the model from the first pattern and in the specimen only from some point on.
Below that point the fit holds the phase's structural parameters, because the data cannot see the phase.
The entries say so three ways:

- `SeriesEntry.parameters` does not list them, because a held parameter was not free, has no esd and did not move.
- `SeriesEntry.diagnostics` carries `PHASE_UNCONSTRAINED`, naming the phase, the stages that held it and the `a` the next pattern starts it from.
- The fitted model keeps each held parameter at the value the pattern started from: yours until some pattern sees the phase, then the one from the last pattern that saw it. Read it as an input.

Above that point nothing is held, including in the pattern where the phase first appears.
If the phase appears while a stage is still solving, that stage lifts the hold and solves again rather than deferring to the next pattern.
A phase can also drop out of sight in a pattern's last solve, while its parameters are free. Its entry then keeps them where the noise left them, and `PHASE_UNCONSTRAINED` says how many were refined without signal.

The next pattern starts the phase from the cell it had when last seen. To start from the declared one, leave the phase's cell out of `carry=`, or set a cell in `prepare=`.

A phase that returns with its lines moved further than they are wide can be missed. Fit that stretch again as its own series, from a cell near the expected one.

`SeriesResult.trajectory` reads the entries' parameter lists, so a held pattern contributes no point.
`Trajectory.x` begins at the onset, and its length is the number of patterns that measured the parameter.

## Trajectories

`SeriesResult.trajectory` returns one parameter's path across the series as a `Trajectory`.

| Member | Holds |
|---|---|
| `Trajectory.path` | the dot-path |
| `Trajectory.x`, `Trajectory.x_label` | the axis and its name |
| `Trajectory.value` | the value at each point |
| `Trajectory.stderr` | its esd, `None` wherever that pattern estimated none |
| `Trajectory.labels` | the pattern label at each point |
| `Trajectory.positions` | which entry of `SeriesResult.entries` each point came from |
| `Trajectory.phase`, `Trajectory.atom` | the phase name and atom label it follows |
| `Trajectory.pattern_paths` | each point's path in its pattern's model |
| `Trajectory.arrays` | `(x, value, stderr)` as float arrays, a missing esd as NaN |

A pattern where the path is absent has no point.
The gap is a real thing, such as a phase not yet in the model or a stage that did not run.
`len(trajectory)` is therefore the number of points with a value, and not the number of patterns.
Where no pattern has a row for the parameter, `SeriesResult.trajectory` returns an empty one with a `UserWarning` that says why.
A path that names no parameter raises `KeyError` with the nearest one.

`SeriesResult.qpa_trajectory` gives a phase's weight fraction as a percentage, as a `QPATrajectory`.
Its `QPATrajectory.path`, `QPATrajectory.x`, `QPATrajectory.x_label`, `QPATrajectory.value`, `QPATrajectory.stderr`, `QPATrajectory.labels` and `QPATrajectory.positions` read as a `Trajectory`'s.
`QPATrajectory.unmeasured` lists, per point, the phases that pattern quoted no fraction for, and `QPATrajectory.basis_changes` says whether the points are fractions of different sets of phases, as when a reflection crosses the range edge part-way through the series.
It also carries the phase's mole fractions, as percentages, and what a calibrated cell mass adds to the esd ([Writing the table](qpa.md#writing-the-table)).
`SeriesResult.agreement_trajectory` gives a phase's structure agreement index, with `metric="r_bragg"` (the default) or `"r_f"`.
`SeriesResult.agreement_phases` lists the phases that carry one.
A phase can carry an agreement index without a weight fraction, because a weight fraction needs Z and a molar mass and an R index does not.
Every esd of an agreement index is `None`, because R<sub>Bragg</sub> is a residual and has no covariance entry to propagate from.
Outside Rietveld mode the agreement trajectory is empty.
In Le Bail mode the partition is the fit, and in Pawley mode the intensities are refined, so a zero would read as a perfect fit.

`SeriesResult.resolve_trajectory` is the one call behind these and the moment's trajectory ([Magnetic moment across a transition](#magnetic-moment-across-a-transition)).
It dispatches on a display path's `qpa.`, `r_bragg.`, `r_f.` or `magnetic.` prefix, and passes any other dot-path to `trajectory`.
`SeriesResult.is_derived_path` says whether a display path names one of those four derived curves.

`SeriesResult.plot` plots one or more trajectories against the series axis, and `style="dark"` draws it for a dark page.
It rings a point refitted from the starting models, crosses a `SEQUENTIAL_UNRECOVERED` point, shades the pair of each step re-measured cold, and quotes the largest forward-backward gap in each title.

### Phases and atoms added or removed

`prepare` may add or remove a phase or an atom.
Every path reads the phase numbers of the structure you gave and names an atom by its label, so a trajectory follows one atom.
[Example](../guides/series.md#say-which-patterns-a-phase-exists-in).
A repeated phase name, or atom label within a phase, raises `ValueError`.

### Paths to plot

`SeriesResult.paths` lists every parameter path present anywhere in the series, in first-seen order.
`varied_only=True` drops the tied paths.
The default keeps them, because a hexagonal `cell.b` is not free but is as measured as `cell.a`.

`SeriesResult.moved_paths` returns at most `n` display paths (default 6), largest movement first.
Movement is a path's peak-to-peak spread divided by the median of its own esds.
Only paths that moved at least `min_sigma` esds (default 3) are returned.
`SeriesResult.plot` takes the list:

<!-- api-doc: no-exec — it reads a series the reader has fitted -->
```python
result.plot(result.moved_paths(), path="moved.png")
```

The spread is taken over measured points: a point with an esd, on a pattern the chain [carried on](#quarantine).
Three kinds of path are never ranked.
A path with no esd, which includes every agreement index, has no scale to rank on.
A path whose value is a step from where each fit began, a coordinate degree of freedom or a rigid body's rotation, gives way to the coordinate rows it drives.
A tied path that repeats an earlier candidate's values exactly, such as a cubic `cell.b`, is the same curve.
An angle path is spread over the shortest arc that covers its values.
Only the run knows which paths are steps and which are angles, so it records them in `SeriesResult.relative_paths` and `SeriesResult.angle_paths`.
Both are `None` in a document written before they existed, and `moved_paths` then treats no path as either.

### Tables and CSV files

`SeriesResult.to_table` returns `(header, rows)` in wide form, one row per pattern attempted with a value and an esd per parameter.
`SeriesResult.write_csv` writes it, with a tab delimiter for a `.tsv` or `.tab` suffix and a comma otherwise.
The columns are `index`, `label`, the axis, `status`, `rung`, `rwp`, `gof` and `carried`, then each path followed by its `_esd` column.
`rung` travels beside `status`, because a point refitted from the starting models is a good fit whose start did not come from its neighbour.
`carried` is `False` where the chain [stepped over](#quarantine) the pattern, which a `converged` blank frame can be.

`paths=` takes the derived kinds too.
`to_table(paths=["qpa.LaB6"])` exports the weight-fraction curve, and `r_bragg.` and `r_f.` export the agreement indices, all resolved by `SeriesResult.resolve_trajectory`.
A path no pattern carries raises, naming it and listing what does exist.
A kind with no esd by construction, an agreement index, gets no `_esd` column.
A kind that has esds keeps its column even where this series estimated none, because there a blank says that the pattern did not estimate one.

Where a trajectory skips a pattern, the table still has a row for it and leaves the cell empty.
`Trajectory.positions` keeps the two aligned, since neither `x` nor `label` identifies an entry on its own.

The axis column takes `SeriesResult.x_label`, unless that name is already one of the fixed columns, in which case it is `x`.
A series with no coordinate has the `x_label` `"index"`, which is such a name.

A pattern on which every attempt raised has a row whose `status` is `failed`.
It holds the pattern's place, `SeriesFailure.x` being its coordinate, and no other number.
A row is therefore found by its `index`, and never by its place among `SeriesResult.entries`.
A pattern a cancelled series never reached has no row, and the message of [`SEQUENTIAL_CANCELLED`](diagnostics-series.md#sequential_cancelled) names the first and the last of those.

## Magnetic moment across a transition

A neutron ramp through T<sub>N</sub> grows a moment from nothing.
The magnetic model is stated once (`Atom.moment` and `Phase.magnetic_symmetry`, [Moments](magnetic.md#moments)), and the chain refines it on every pattern.
The magnetic intensity |F<sub>m</sub>|² is proportional to m², so a moment the data cannot see is a flat direction and the fit leaves it near zero.
The report of that is "the data does not support a moment here", and never a small measured moment such as 0.02(1) μ<sub>B</sub>.

Each entry carries the evidence beside the value.
`SeriesEntry.magnetic` is one `MomentEvidence` row per magnetic site, the same rows a single pattern's `FitReport.magnetic` carries ([Moment evidence](magnetic.md#moment-evidence)).
`SeriesEntry.moment` fetches one of them by its `MomentEvidence.path`, the modulus dot-path `phases.*.atoms.*.moment.dof0`, or by its atom label.
Naming nothing takes the only site, and refuses when there are two, because "the moment" is not one quantity on a two-sublattice structure.

`SeriesResult.magnetic_trajectory` is |m| against the axis for one site, and `SeriesResult.magnetic_sites` lists the sites that carry one.
It returns a `MagneticTrajectory`, which is a `Trajectory` with more columns, so it exports and plots through the same code.

| Member | Holds |
|---|---|
| `MagneticTrajectory.x`, `MagneticTrajectory.x_label` | the axis and its name |
| `MagneticTrajectory.value` | \|m\| in μ<sub>B</sub> at each point, from that pattern's own fit |
| `MagneticTrajectory.stderr` | its esd, `None` on every unsupported point |
| `MagneticTrajectory.supported` | per point, whether \|m\| cleared three of its own esds |
| `MagneticTrajectory.held` | the complement of `supported` |
| `MagneticTrajectory.measured` | per point, whether the pattern gave a verdict at all; `False` where the modulus has no esd (it was stated and held, or the pattern could not see the phase) or the chain [stepped over](#quarantine) the pattern |
| `MagneticTrajectory.status` | that pattern's fit status, because `supported` is a ratio against a covariance |
| `MagneticTrajectory.labels`, `MagneticTrajectory.positions` | the pattern label at each point, and its index in the series |
| `MagneticTrajectory.atom`, `MagneticTrajectory.ion` | the site and its form-factor key |
| `MagneticTrajectory.path` | the modulus dot-path |
| `MagneticTrajectory.onset` | where the moment stops being supported, as a `MagneticOnset` |

A held point keeps its value and loses its esd.
The value is the modulus the fit reached, and the numerator of the ratio that called the point unsupported.
Deleting it would delete the evidence, and zero would claim a measurement no fit made.
The esd is withheld because an error bar on an unsupported number reads as a small measured moment.
`Trajectory.arrays` hands a plotter NaN there, so no error bar is drawn.
`result.plot("magnetic.Mn")` draws held points hollow and a pattern with no verdict as a cross, and shades the onset bracket.

The onset is read off the verdicts, and never off the values.
A warm-started chain carries a smooth |m| column straight through the transition, so a threshold on the numbers finds wherever the chain relaxed.
The first pattern whose moment is held finds where the data stops carrying one.

| Member | Holds |
|---|---|
| `MagneticOnset.x`, `MagneticOnset.x_esd` | the midpoint of the bracket and half its width |
| `MagneticOnset.bracket`, `MagneticOnset.bracket_labels` | the last released pattern and the first held one |
| `MagneticOnset.sense` | `"falls"` (supported at low x), `"rises"` or `"none"` |
| `MagneticOnset.monotone`, `MagneticOnset.boundaries` | whether there is one boundary, and each boundary as the pair of x values either side of it |
| `MagneticOnset.n_supported`, `MagneticOnset.n_held`, `MagneticOnset.n_unconverged` | the counts over the patterns that gave a verdict |
| `MagneticOnset.n_unmeasured`, `MagneticOnset.unmeasured_labels` | the patterns that gave none, left out of the bracket |
| `MagneticOnset.bracket_verdicts_final` | whether neither bracket pattern owes a supported verdict to a fit that stopped early; `None` where there is no bracket, so ask `is False` |
| `MagneticOnset.path`, `MagneticOnset.atom` | which site it is about |
| `MagneticOnset.note` | the reading in words, including why it is not quotable when it is not |

A pattern that gives no verdict is left out of the bracket rather than read as held.
A closed-shutter frame is the plain case: the phase is invisible, its structural paths are held for the stage, and the modulus comes back with no esd.
Counted as held, such a frame one step below T<sub>N</sub> would end the bracket at itself, a confident onset one pattern early.
Left out, the bracket spans it and is wider, and `MagneticOnset.note` names it.

`MagneticOnset.x_esd` is the spacing of the measurements, not a fitted uncertainty.
A 50 K ramp places the loss of support to ±25 K at best, and T<sub>N</sub> only from below.
Nothing here fits m ∝ (1 − T/T<sub>N</sub>)<sup>β</sup>.
That form is nonlinear in its coefficients, and the exponent is yours to fit to the trajectory.
[`SEQUENTIAL_MOMENT_HOLD`](diagnostics-series.md#sequential_moment_hold) counts the patterns whose moment came back unsupported, and [`SEQUENTIAL_MOMENT_ONSET`](diagnostics-series.md#sequential_moment_onset) gives the bracket.

<!-- api-doc: no-exec — it needs a magnetic model and a ramp through an ordering transition -->
```python
import rietx as rx

result = rx.refine_sequential(patterns, magnetic_structure, instrument,
                              plan=plan, x=temperatures, x_label="T (K)",
                              direction="both")
traj = result.magnetic_trajectory()          # the only site
print(traj)                                  # |m| per pattern, held marked
print(traj.onset)                            # the bracket and its half-width
result.plot("magnetic." + traj.atom, path="moment_vs_T.png")
```

A modulus a pattern did not support is reseeded to its floor before it becomes the next pattern's start.
The modulus stays free, because it is the one direction that is not flat, and a moment climbs back out through it on a cooling ramp.
A modulus with no verdict is not reseeded, so the next pattern starts from the last value a fit judged.

```{warning}
The reseed cannot protect the first pattern above the transition, which is warm-started from a supported neighbour.
Whether that pattern comes back unsupported is a measurement.
Two checks cover it, and you have to ask for both.
`direction="both"` compares the chains' brackets.
They agree when the brackets overlap, both chains read the same `sense`, and neither bracket owes a verdict to a fit that stopped early.
`SEQUENTIAL_MOMENT_ONSET` then carries the other's bracket.
Otherwise `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` says why.
`MagneticOnset.bracket_verdicts_final` catches a supported verdict from a fit that stopped at its iteration cap.
On a synthetic ramp starved to `max_iter=1`, the moment above the transition came back supported and the onset moved to a confident, wrong bracket, with Rwp fine and no other fence firing.
```

### The error of a moment beside a fixed direction

A moment's angle can end at a direction the pattern is even about ([An angle at a symmetry direction](magnetic.md#an-angle-at-a-symmetry-direction)).
The esd of the moment's size then assumes that the angle sits on that direction, and for a weak moment it is too small.
So each pattern the series keeps gets the size's 95 % profile interval as well, on `RefinedParameter.interval`, as a single fit does.
Quote those intervals, and not the esds, beside a plot of moment against temperature.

The intervals take most of such a series' time.
While you are still trying out a plan, skip them:

<!-- api-doc: no-exec — needs a magnetic ramp -->
```python
result = rx.refine_sequential(patterns, structure, instrument, x=temperatures,
                              plan="magnetic_structural", moment_intervals=False)
```

On two simulated series of three patterns each, a run without them was 7 to 13 times faster.
No value, esd, support verdict or onset changes.
Every interval that a single fit computes unasked is skipped, the moment of a position two magnetic atoms share included.
[`MOMENT_ANGLE_STATIONARY`](diagnostics-structures.md#moment_angle_stationary) says on each pattern it names that no interval was computed and why.
The profile also checks that the fit reached its minimum, so that check does not run either.
Run the series with the intervals before you quote a moment, or fit the pattern you quote alone.

## Series diagnostics

A sequential fit is path-dependent by construction, so one bad pattern's error can pass to every successor and still draw a smooth curve.
These diagnostics fence that, and none of them alters a fitted value.
[Series and joint fits](diagnostics-series.md) gives each code's full entry.

| Code | Says |
|---|---|
| `SEQUENTIAL_RESEED` | the warm start was rejected and the pattern was refitted cold; not raised on a pattern the chain stepped over |
| `SEQUENTIAL_UNRECOVERED` | the pattern's fit was rejected on every attempt; it seeded no successor and joined no median |
| `SEQUENTIAL_PATH_CHECK_NOT_RUN` | under `direction="both"`, the comparison did not run |
| `SEQUENTIAL_PATH_CHECK_INCOMPLETE` | under `direction="both"`, the comparison ran on fewer patterns or paths than the series has |
| `SEQUENTIAL_MOMENT_HOLD` | how many patterns' moment came back unsupported, and which successors' modulus was reseeded to its floor |
| `SEQUENTIAL_MOMENT_ONSET` | where along the axis the moment stops being supported, as a bracket |
| `SEQUENTIAL_MOMENT_ONSET_UNCHECKED` | a chain gave no verdict, so no cross-check |
| `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` | why the onset is not quotable |
| `SEQUENTIAL_CANCELLED` | the series stopped before its last pattern ([Events, history and cancellation](#events-history-and-cancellation)) |
| `SERIES_PATTERN_FAILED` | every attempt on a pattern raised ([Restart ladder](#restart-ladder)) |

### Per-pattern codes counted

A per-pattern diagnostic can only say "this pattern", so in a run of 68 it cannot say "42 of 68".
One `BOUND_HIT` is a pattern that hit a bound, while a `BOUND_HIT` in most patterns is a bound that is wrong.
`SeriesResult.code_counts` counts each pair of code and parameter over the entries, one `SeriesCodeCount` each, largest count first.
`SeriesCodeCount.code` and `SeriesCodeCount.path` name the pair, and `path` is `None` for a code that named no parameter.
A code that names a position in its own pattern, a 2θ span or a line of the file, also has `path` `None`: the positions usually differ from file to file, so they stay on each entry's diagnostic. `rietx.sequential.PLACED_IN_ITS_PATTERN` lists those codes.
`SeriesCodeCount.count` is the patterns it fired on, `SeriesCodeCount.n_patterns` the patterns in the series, and `SeriesCodeCount.level` the worst level among them.
`SeriesCodeCount.labels` lists those patterns' labels, `None` in an older document.
The summary prints three codes in its trajectory block, the worst level first and the largest count within a level, each with its first path and the number of its other paths.
A code about how a pattern was measured, listed in `rietx.sequential.NOT_A_SERIES_FINDING`, is never counted.

### Steps between patterns

`SeriesResult.steps` lists every refined path's change between consecutive patterns, one `SeriesStep` each.
`SeriesStep.path` names the parameter, `SeriesStep.labels` and `SeriesStep.indices` name the pair, earlier first, and `SeriesStep.step` is the signed change, later minus earlier.
`SeriesStep.size_esd` is that step over the two patterns' combined esd, $\sqrt{\sigma_1^2 + \sigma_2^2}$, and `None` where either fit measured none.
Each esd already carries its fit's Bérar-Lelann factor, so on noise alone fewer steps pass 2 esd than the 4.6 % of a normal distribution.
The list is sorted by the size's magnitude, largest first, with the `None` rows last.
The summary prints the first row in its trajectory block.

No step is called a jump, and no diagnostic fires on one.
A step may be a phase transition, a sample shift, a beam dump or a wrong model, and only the sample's history can say which.
A symmetry-mode refinement across the step is what separates a transition from the rest.

`verify_steps=k` re-measures the k pattern pairs with the largest steps.
Each pair's two patterns are refitted cold and independently, with no warm start and no neighbour, and `SeriesStep.cold_ratio` is the cold step over the chain's ([How to check a series for path dependence](../guides/path.md)).

<!-- api-doc: no-exec — it refines a whole series and then refits the largest steps -->
```python
result = rx.refine_sequential(patterns, structure, instrument, x=temperatures,
                              plan="mccusker_default", verify_steps=3)
```

Near 1 the step is in the data.
Near 0 the chain made it, because the two patterns agree when nothing carried an error between them.
The ratio is signed, so a cold pair that stepped the other way reads about −1.
`cold_ratio` stays `None` on a step the check did not reach, and on one whose cold pair raised or did not determine the path.
The refits are separate `Refinement` runs writing their own `<label>.verify` histories, and no fitted value, `rung` or median moves because of one.
`verify_steps` takes a count; `True` is refused, and so is a negative number.

It is off by default.
A cold fit runs the full staged plan from the starting models, and k pairs run up to 2k of them, since two pairs sharing a pattern share its refit.
On a 68-pattern thermal ramp with four steps over four patterns, the chain took 11.6-12.0 s and the chain with the check 12.1-12.2 s, 5 % more.
The time scales with the patterns refitted, not with the series length.

A step into or out of a pattern the chain stepped over (`SeriesEntry.carried` is `False`) is left out of the list, because its values are not a measurement.
The steps are dropped, never bridged, because a bridge over several such patterns spans that many steps.
A pattern whose Rwp is high over the median keeps its steps.
In a 24-pattern ramp with one blank frame, the blank's cell is fitted to noise and steps 33 times the median, and a cold refit confirms that step at 1.00, because two cold fits reproduce the same noise.
So read a large step beside its patterns' GoF and R<sub>exp</sub> ([Quarantine](#quarantine)).
A path whose value is a step from where its fit began, in `SeriesResult.relative_paths`, has no rows, and a moment angle's step is taken modulo a turn.

### Restart ladder

A warm fit that diverged, raised, carries an `error` code or fits no better than the background alone climbs a ladder of attempts: the collapsed warm refit, the full staged plan from the warm state, then the full staged plan from the starting models.
A clean warm fit never climbs on its GoF: `SeriesEntry.warm_gof_over_seed` records the ratio and you decide.
The entry keeps the best attempt, and `SeriesEntry.rung` says which one it was.
[Restart ladder and quarantine](series-ladder.md#restart-ladder) gives the triggers, the first-rung bound and the attempts that raise.

### Quarantine

A fit still rejected after the last attempt is quarantined: it seeds no successor and joins no median.
A pattern no attempt fits better than the background alone is stepped over the same way, and is called no failure.
[Restart ladder and quarantine](series-ladder.md#quarantine) says why a high Rwp alone is not quarantined.

### Forward and backward chains

`direction="both"` runs the series forward and backward and compares the two trajectories.
`SeriesResult.entries` are the forward ones.
`SeriesResult.direction_gaps` lists each path's gap at each pattern, one `DirectionGap` each, largest first ([How to check a series for path dependence](../guides/path.md)).
`DirectionGap.path`, `DirectionGap.label` and `DirectionGap.index` name the parameter and the pattern.
In a series of two phases or more a weight fraction has rows too, as a percentage under `qpa.<phase>`.
`DirectionGap.forward` and `DirectionGap.backward` are the two values, and `DirectionGap.gap` is their signed difference.
`DirectionGap.forward_rung` and `DirectionGap.backward_rung` are the rungs each chain kept.
`DirectionGap.gap_esd` is the gap over the two esds combined in quadrature, 0 under the noise floor and `None` where either chain has no esd.
It is `None` as well on a weight fraction whose two fits left different phases out of the sum, since the two are then fractions of different totals.
An agreement index has no esd, so it has no row.
No gap is called a verdict, and the summary line names the largest.

It is the only check that separates a measured trajectory from an ordering artefact.
On the round-robin series the nine paths past 3 esds were all peak-shape terms, such as `lor_size`, `gauss_strain` and `instrument.profile.x`, and none was a cell parameter or a scale.
A parameter near zero with an esd near zero can show thousands of esds with no physical size, so read the two values.

`SequentialRefinement.backward_` is the same object as `SeriesResult.backward`.
Its `backward`, `direction_gaps` and `provenance` are `None`, its `steps` are never re-measured cold, and its `diagnostics` hold only the moment diagnostics.

`direction_gaps` is `None` when the comparison did not run.
[`SEQUENTIAL_PATH_CHECK_NOT_RUN`](diagnostics-series.md#sequential_path_check_not_run) then fires at `warning`, naming the chain that was cancelled or raised and the pattern it stopped on.
When it ran on less than the series, [`SEQUENTIAL_PATH_CHECK_INCOMPLETE`](diagnostics-series.md#sequential_path_check_incomplete) fires at `info`, its `where` naming the patterns one chain lacks or the paths no pattern has two esds for.
A backward chain's own failures are on `result.backward.failures`.
Its raise under `on_error="raise"` keeps the forward chain, on `SequentialRefinement.result_` and on the exception as `series_result`.

Under `direction="both"`, `SeriesResult.n_iterations` counts the forward chain and `result.backward.n_iterations` the backward one.

## Events, history and cancellation

`events=` and `cancel=` act per pattern.
Every event a pattern's fit emits is forwarded with its place in the series stamped into the event's `data`: `series_index`, `series_label`, `series_n` and `series_pass`, plus `series_rung` and `series_cold` on a restart.
`series_pass` is `"forward"`, `"backward"` or `"verify"`, the last for the refits `verify_steps` runs.
These are added fields on existing kinds, so no event kind is new and the event schema version does not move ([Events](refinement.md#events)).
Read `data` with `.get`, and "pattern k of N" off `fit_start`.
`progress=` stamps each line with the pattern's place ([Progress lines](result.md#progress-lines)), and `label=` names the whole series' run directory ([Recording and run names](refinement.md#recording-and-run-names)).

Cancelling a series returns what completed rather than raising ([Cancellation](refinement.md#cancellation)).
The pattern in flight is abandoned by `Refinement.fit` itself, with no node, no commit and its models restored.
The patterns already walked are finished fits with committed nodes, and raising would throw them away.
[`SEQUENTIAL_CANCELLED`](diagnostics-series.md#sequential_cancelled) says how many of how many patterns were reached, and names the first and the last that have no fit.
A truncated series and a finished one are the same shape, so check for it before reading the last entry as the end of a ramp, or a slope over the entries as a slope over the experiment.
