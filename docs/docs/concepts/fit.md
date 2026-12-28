# About a fit

A fit is one call, `Refinement.fit`, which refines a structure and an instrument against a pattern in stages and records each stage in a history.

```{mermaid}
flowchart LR
  P["Pattern"] --> R
  S["Structure"] --> R
  I["Instrument"] --> R
  R["Refinement"] --> L
  subgraph L ["Each stage of the plan"]
    direction TB
    F["Free the stage's parameters"] --> C["Compile the model"]
    C --> H["Fix what the data cannot see"]
    H --> V["Solve"]
    V --> G["Check"]
    G --> N["Commit a history node"]
  end
  L --> O["RefinementResult"]
  O --> Q["FitReport"]
```

## Inputs

The pattern is a `PatternData`, which `rx.read_pattern` builds from a file.
The weights come from the file's esd column when it has one, and from counting statistics (√y) when it does not, which assumes the file holds counts.
rietx never subtracts a background from the counts.
The [weighting section of the theory](../theory/estimation.md#objective-and-weights) gives the objective function.

The structure is a `Structure` holding one or more phases, each with its cell, space group and atoms.
`rx.Structure.from_cif` reads one from a CIF.

The instrument is an `Instrument` holding the source, the geometry, the peak profile and the background.
`rx.Instrument.bragg_brentano(radiation="CuKa")` builds a laboratory diffractometer.

`rx.Refinement(structure, instrument)` holds both models.
Their current values are the working state, and every stage of a fit moves them.
The pattern goes in at the fit, as `fit(data, plan=...)`, so one refinement can be fitted to several patterns in turn.

rietx fits X-ray and constant-wavelength neutron patterns, singly or several of one specimen together.
[Data rietx fits](../switching/at-a-glance.md#data-rietx-fits) lists the instrument presets, and says what is not covered, such as neutron time of flight.

A fit runs in one of three modes, set by `fit(mode=...)`.
`"rietveld"`, the default, calculates intensities from the structure.
`"lebail"` and `"pawley"` refine each reflection's intensity as its own number, and fix the atoms and the phase scale.
In a `"rietveld"` fit, one phase can be fitted by Pawley beside the others: set its `Phase.intensities` to `"pawley"`.
That phase then has no weight fraction, and the other fractions are relative among the phases fitted from a structure.
A `"pawley"` phase in a `"lebail"` fit raises.
A phase whose `Phase.intensities` is `"extracted"` holds intensities an earlier Pawley fit extracted, and its scale refines, so with a calibrated cell mass it carries a weight fraction ([PONKCS](../reference/qpa.md)).
It fits in `"rietveld"` mode only.

## What refines

Each parameter carries a refine setting, `Parameter.vary`.
`Refinement.fit` refines every parameter set to `True`, and no other.
`Refinement.set_vary(path, True)` sets one, and `Refinement.use_preset(name)` sets a usual starting set.
The settings last until you change them, so a refinement grows as it does in GSAS-II or FullProf: set some, fit, set more, fit again.

<!-- api-doc: no-exec — it refines the reader's own pattern -->
```python
ref.use_preset("mccusker_default")              # scale, background, zero or displacement, cell, widths
ref.fit(data)
ref.set_vary("phases.*.atoms.*.biso", True)     # the same set, and every Biso
ref.fit(data)
```

You choose the parameters and `fit` chooses the order.
It frees them in groups, in the order of the [family table](../reference/plans.md#family-order), and every group stays free to the end.
A fit that frees everything from the first iteration can stop far from the answer and still report `converged`.

`fit` raises before any work in two cases.
With nothing set to refine, it names the presets.
With a phase whose scale has no setting, it names the phase: a phase added after the settings were made has none.
`set_vary(path, False)` says the scale is fixed on purpose.

## The plan

A plan replaces both choices: it is a list of stages, and each stage names the parameters it frees.
Pass one when you need an order or a stage option of your own.
Staging is cumulative.
A parameter freed in one stage stays free in every later stage, so the last stage refines everything together.
`fit(data, plan=...)` takes a preset's name or a `RefinementPlan`.
`mccusker_default` frees the scale and background, then the zero shift, then the cell, then the peak widths, and never the atoms.
On a flat plate in reflection it frees the specimen displacement in place of the zero shift.
The [plan presets](../reference/plans.md) page draws every stage of every preset.
To free something no preset frees, such as an occupancy, append a `Stage` to a preset's `RefinementPlan.stages` list.

Under a plan, the settings still hold, and the plan decides only the parameters left at `None`, the default.
`False` fixes it, and no stage of any plan frees it.
`True` refines it in every fit, and the plan must free it at one of its stages, or the fit is refused before any work.
`Refinement.set_vary(path, value)` writes the setting, and it lasts until you change it ([How to keep a parameter fixed whatever the plan frees](../guides/hold.md)).

:::{admonition} Coming from GSAS-II, TOPAS or FullProf
:class: note

In GSAS-II a refine flag stays as you set it, and in FullProf a codeword does.
In TOPAS a parameter marked to refine refines from the first iteration.
In rietx both settings stay as you set them too.
A setting of `True` joins the fit with its group, or at the stage of a plan you name that frees it.
:::

## One stage

Every stage runs the same six steps in this order.

### Freeing the stage's parameters

The stage's names select the parameters it frees.
The stage frees only parameters left to the plan, and every parameter set to refine stays free.
Some parameters stay fixed whatever the stage names: a parameter you fixed, one the space group ties to another, and the atoms in a Le Bail or Pawley fit.
A fixed parameter a name matched is recorded in `StageResult.blocked_by_hold`.
A parameter set to refine that the stage's `turn_off` matched stays free, and `StageResult.kept_by_setting` records it.

### Compiling the model

rietx builds the reflection list, the range of points each peak spans, and the number of points used to integrate axial divergence.
These stay fixed while the stage solves and are rebuilt before the next stage.
A reflection entering the list mid-solve would make the residual jump, and fixing the list keeps it smooth.
The [forward model](../theory/forward-model.md#discreteness-frozen-per-stage) states the rule.

### Fixing what the data cannot see

Before it solves, the stage compares each phase's scale with its esd.
A phase whose scale is under {{ PHASE_SUPPORT_SIGMA }} esds is too weak for the data to fix its cell and atoms, so the stage fixes them and tests the phase again at its answer.
The plan sets that number (`RefinementPlan.phase_support_sigma`), and `None` turns off the significance test only: a phase with no reflection in the fitted range is still held, scale included, because its column is zero whatever the value.
A magnetic moment direction the powder average cannot determine is fixed the same way.
So is a phase's displacement parameter when its reflections in range cannot separate it from the scale.
When no phase is seen at a stage's answer, the zero shift, the displacement and the profile terms are fixed too, provided the residual is noise: Durbin-Watson $d \geq Q$, {eq}`est-dw-q`.
With no phase line in the fitted range they are fixed whatever $d$ reads, because their columns are zero.
A blank frame whose background the model follows passes that test. A phase whose peaks missed does not, because its scale went to zero and left every real peak in the residual, so those terms stay free to find them.
Staying free gives the fit a chance and no more. The peaks have to widen until they overlap the real ones, and where that walk lands depends on the noise.
On one synthetic LaB₆ pattern redrawn 100 times, a single fit reached its cell from every start up to 1.5 % away, 93 times from 2 %, 83 from 2.25 %, 36 from 2.5 % and 3 from 3 %.
The test reads any structure, so a background the model cannot follow, such as an empty capillary's hump, also leaves those terms free.
The test reads the fitted channels, and neither side depends on the scale of σ, which is why χ² is not used.
`Statistics.durbin_watson` is the $d$ tested, printed as `DW`. `Statistics.n_points` and `Statistics.n_free_parameters` give $N$ and $P$. A stage's own $d$ is on its history node.
`StageResult.held` lists what was fixed.
The diagnostic `PHASE_UNCONSTRAINED` reports a held phase, and `SCALE_B_INSEPARABLE` a held displacement parameter.
This is separate from a refine setting of `False`, which you set and which lasts until you change it.

### Solving

The default solver is a bounded Levenberg-Marquardt with an analytic Jacobian, in double precision.
Each parameter refines in its own units, and its `min` and `max` are hard bounds.
Every stage but the last stops at a looser tolerance, since the parameters it frees keep refining in every later stage.
The [solvers](../theory/estimation.md#solvers) and [convergence](../theory/convergence.md) sections give the details.

### Checking the answer

After each stage rietx checks for pairs of parameters correlated above 0.98, for a bound the answer rests on, and for values outside their physical range, such as an anisotropic displacement tensor that is not positive definite.
Each finding becomes a diagnostic with a code, such as `HIGH_CORRELATION` or `BOUND_HIT`.

### Committing a node

The refined values are written back into the structure and instrument, and the stage becomes a node in the history.

## Outputs

`fit` returns a `RefinementResult`.
It holds the status (`converged`, or `max_iter` when the last stage ran out of iterations), the agreement statistics, every refined parameter with its esd, a record of each stage, the diagnostics, and the observed, calculated and background curves.
The esds come from the last stage, where every freed parameter refines together.
`RefinementResult.stages` holds one `StageResult` a stage, and `StageResult.rwp` is that stage's Rwp at the values it ended on.
It is measured on the stage's own frozen peak windows, so the last stage's can differ slightly from the result's own Rwp.
It is `None` on a result stored before the field existed.
`StageResult.termination` names the test that ended the stage's solve.
A stage the slow-descent rule stopped reads `slow_descent`: at the rate its cost was falling, another 300 evaluations would have moved the answer by less than one esd.
Its status is `converged`, and the result carries a `STAGE_SLOW_DESCENT` diagnostic naming the stage.
The rule reads how fast the cost was falling, not how far the minimum is.
A plan's last stage usually reads `shift_over_esd`: no free parameter's undamped shift had reached a tenth of its esd, the field's test of a converged refinement ([The shift test](../reference/stopping.md#the-shift-test)).
[About correlations and esds](correlations.md) explains what an esd here does and does not measure.

`Refinement.report()` builds a `FitReport` from the last fit.
It reads the misfit and says what it can attribute, and with what confidence.
[About the report](report.md) describes its three layers.

## The history

Every stage of a fit, and every edit to the models, commits an immutable node.
The edits include `set_vary`, `set_values` and `tie`.
A node stores the parameter values and settings, not the curves, at about 10 kB a node.
`Refinement.checkout` returns the models to any node, `Refinement.branch` starts a second line of work from one, and `rx.replay(tree, node_id, data)` recomputes a node's fit without refining.
`Refinement.history` is the tree of nodes.

A replayed node can differ slightly from the statistics recorded when it ran.
The recorded statistics come from a model compiled at the values the stage started from, and a replay compiles at the values it ended on.
A large difference means the stage moved the model far enough to change its reflection list or peak ranges.

In a project the history is the file `history.jsonl`, and its last node is the working state.
[About the project](project.md) describes the other files.
