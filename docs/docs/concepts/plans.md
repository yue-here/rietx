# About refinement plans

A refinement plan frees the parameters in stages, and this page says why rietx stages a fit, what each preset is for, the order its presets free the parameter groups in, and where that order comes from.

## Why a fit runs in stages

A staged plan brings a model from its starting values into the basin of the right answer.
While the peaks sit in the wrong place or the scale is wrong, the width and intensity parameters point at the wrong repair.
Two parameters can also change the calculated pattern in nearly the same way, so the data cannot tell them apart ([About correlations and esds](correlations.md)).
Freed together from a poor start, such parameters walk into a false minimum.
Freed in order, each group starts from values the earlier stages have already put near the answer.

rietx has a second reason.
A stage fixes its peak windows and reflection list at the values it starts from, and holds them while the solver runs ([The forward model](../theory/forward-model.md)).
Each stage compiles them again, so a long move is made over several compiles.
One stage from a rough start ends on windows sized for where it began.

A plan is a list of stages, and each stage frees one group of parameters and runs before the next group joins.
Staging is cumulative: a parameter stays free once freed, so each stage refines everything released so far, and the last stage refines everything together.
The IUCr guidelines {cite}`mccusker1999` ask for that last joint stage, because an esd is correct only when every parameter, profile and structural, is refined at once.

### A re-fit runs one stage

A second `Refinement.fit` on a model that its last fit converged runs one stage, named `warm_refit`.
That stage frees everything the plan frees, at once.
The model is already in the basin, and its windows compile at the answer, so the staged order has nothing left to do.
On the eight standards of `rietx compare`, a one-stage re-fit ended within 0.21 esd of the first fit's answer on every parameter.
It spent 0.32-0.50 of the staged re-fit's evaluations, and 0.15-0.27 for a plan without a closing stage.
From a cold start, one stage reached the staged answer on 20 of 48 starts, and the staged plan on 46.
So the first fit of a model stays staged.

A fit counts as a re-fit when the working state is exactly where an accepted fit of the same pattern left it.
The pattern, the mode and the fitted channels must be the same.
No value may have been written since, by `set_values`, `edit`, `run_stage` or a checkout to another node.
Passing another plan, or changing what is free with `set_vary`, `hold` or `tie`, keeps it a re-fit as long as the plan frees nothing that the last fit held.
A parameter the last fit held starts cold, so a plan that releases one runs in stages.
On brucite, freeing a March-Dollase block in one stage ended 2.25 esd from the staged answer on the profile's W.
`summary()` says how a re-fit ran: in one stage, or in stages, naming the parameter it released.
An accepted fit is one with `status="converged"`, no error-level diagnostic, and an Rwp better than the background alone reaches.
A project reopened at a converged fit's answer is a re-fit too.
The GUI's two buttons make the same choice, and its Pattern graph says which way the fit ran ([How a Refine ran](../reference/gui-menus.md#how-a-refine-ran)).

If the one stage diverges, carries an error-level diagnostic or fits no better than the background alone, rietx discards it.
The model goes back to where that stage started, the staged plan runs from there, and the result carries `WARM_REFIT_REJECTED`.
| `staged=` | A first fit | A re-fit |
|---|---|---|
| left out | in stages | one stage, `warm_refit`; if it is rejected, in stages from the same start, with `WARM_REFIT_REJECTED` |
| `True` | in stages | in stages |
| `False` | all at once, in one stage named `all_at_once` | all at once |

`staged` never changes which parameters are refined.
It works the same whether you set the refine flags yourself or named a plan.
`staged=False` is what most refinement programs do on each run.
It is faster, and it needs starting values near the answer.
A plan with a stage that fixes parameters refuses `staged=False`.

`Refinement.fit`, `refine`, `refine_sequential` and the joint fit all take `staged=`.
`refine` builds a new `Refinement`, so it re-fits only when its `history` is a tree whose head is such a fit's answer.
A plan with a stage that fixes parameters (`Stage.turn_off`) always re-fits in stages, because one stage cannot replay a fix that a later stage undid.
A series has made the same choice per pattern since v0.5 ([How to refine a series of patterns](../guides/series.md)).

A plan is an ordinary Python object.
`RefinementPlan.stages` is a list of `Stage`, and [How to add a stage to a refinement plan](../guides/plan.md) edits one.
[Plan presets](../reference/plans.md) draws every stage of every preset, and [The refinement](../reference/refinement.md#plans) gives the plan and stage fields.

## The presets

Each preset is a constructor on `RefinementPlan`, and `Refinement.fit` also takes its name, as `plan="instrument_calibrate"`.
`PLAN_INFO` gives each preset's title, description, modes and when to use it, so a program can offer the choice without a list of its own.

| Constructor | Frees, in order |
|---|---|
| `RefinementPlan.mccusker_default` | scale and background, zero shift, cell, the constant width W, then U, V, X and Y; no structure |
| `RefinementPlan.mccusker_structural` | the same, then declared extra components, coordinates, displacement parameters, and the preferred orientation, extinction and surface roughness the model declares |
| `RefinementPlan.magnetic_structural` | scale and background, the magnetic moment moduli, every moment degree of freedom, then the `mccusker_structural` order with the moments still free |
| `RefinementPlan.lab_bragg_brentano` | the `mccusker_default` order with the specimen displacement beside the zero shift, then the emission-line weights and the axial-divergence ratio S/L (H/L follows it where you set none), then surface roughness |
| `RefinementPlan.instrument_calibrate` | the instrument on a standard: scale and background, zero shift and specimen displacement, the wavelength where a monochromator set it, the widths, line weights and the axial-divergence ratio S/L (H/L follows it where you set none), then displacement parameters; never the cell, which stays at the standard's certified value |
| `RefinementPlan.sample_refine` | a specimen against a calibrated instrument: scale and background, specimen displacement, cell, the specimen's size and strain widths, displacement parameters and surface roughness |
| `RefinementPlan.series_sample_refine` | each pattern of a series against a calibrated instrument held fixed: scale and background, specimen displacement, cell, then the specimen's size and strain widths; no other instrument parameter, and no displacement parameters ([How to fit a temperature series](../guides/series.md)) |
| `RefinementPlan.profile_only` | background, zero shift, cell and widths, for a Le Bail fit or a Rietveld fit that leaves the structure alone; in Rietveld mode the first stage refines the scale too |
| `RefinementPlan.pawley_default` | the same groups for a Pawley fit |
| `RefinementPlan.magnetic_width` | the magnetic moment with the scale and background, then the magnetic peak widths, then both ([Magnetic peak width](../reference/magnetic-width.md)) |

`Refinement.use_preset(preset)` sets a preset's parameters to refine, and `fit(data)` then refines them with any you add ([What refines](fit.md#what-refines)).
`fit(data, plan=name)` runs the preset's own stages.
The name `mccusker_default` follows the geometry the instrument states.
On a `bragg_brentano` instrument it frees the specimen displacement in place of the zero shift, and the zero stays at the instrument's stated value. On a flat plate the displacement is the largest peak-position error, and the two correlate almost exactly when both are free, so the plan never frees both.
It frees nothing else of `lab_bragg_brentano`: the Kα2 ratio and the axial-divergence ratios stay where you set them, which on a calibrated instrument is its calibration.
On a capillary, a transmission plate or an unstated geometry it frees nothing geometry-specific.
In a joint fit each pattern follows its own geometry ([What refines](../reference/joint.md#what-refines)).
A plan you build yourself, or a preset you call as `RefinementPlan.mccusker_default()`, runs as written.

An instrument built without `Geometry(kind=...)` has an `unstated` geometry, and a fit on it warns with `GEOMETRY_UNSTATED`.
Under it the package applies no displacement, transparency, capillary offset, absorption or texture correction, because each belongs to one geometry.
The instrument presets `Instrument.bragg_brentano`, `Instrument.debye_scherrer` and `Instrument.flat_plate_transmission` each state theirs.
`RefinementResult.instrument_at_defaults` lists the instrument values a fit held at a value equal to a package default (a value you typed that equals one is listed too): an unstated geometry, a polarisation of 0.5 or 0.99, a Kα2/Kα1 ratio of 0.5, a goniometer radius of 217.5 mm.
The radius is listed where the fit has a specimen displacement: a wrong one rescales the displacement in millimetres and leaves the cell and Rwp as they are.
A joint fit lists every pattern's, a pattern's own value under its `pattern.<h>.` path, and `RefinementResult.for_pattern` gives one pattern its own.
`instrument_calibrate` and `sample_refine` are the two halves of separating the instrument's peak width from the specimen's ([Instrument and specimen](parameters.md#instrument-and-specimen)).

## The order the presets follow

The presets follow the order the IUCr Rietveld refinement guidelines set out {cite}`mccusker1999`.

1. Background and scale first. The guidelines want good starting values for the background before the structure is touched, and the calculated pattern scaled to the observed one before anything is read off a difference plot.
2. Peak positions next. The cell and the 2θ corrections refine before the widths and before the structure: the zero shift, and in `lab_bragg_brentano`, `sample_refine` and `series_sample_refine` the specimen displacement. The guidelines say a refinement cannot work until the calculated peak positions match the observed ones.
3. Then the widths, then the asymmetry. `mccusker_default` stops after the widths, and `lab_bragg_brentano` and `instrument_calibrate` continue with a stage for the line weights and axial divergence.
4. Then the structure, coordinates before displacement parameters. The scale, the occupancies and the displacement parameters correlate with each other and are the parameters most sensitive to a background error, so they come after the positions.
5. Everything free together at the end, which staging gives every preset.

The guidelines do not say which phase of a mixture to start with, and the presets start with one.
Their `cell` stage frees every cell together.
Where that moved a line further than the line is wide, the stage runs a second time (`Stage.one_phase_first`).
It tries each phase's cell alone, starts from the one that lowers χ² most, and frees every cell from there.
The run that ends at the lower χ² is kept, on the same data, channels and free parameters.
`pawley_default` frees the cells together, because no Pawley fit measured needed the step.
Without the second run, a weak phase whose cell is free can move onto the lines of a strong phase whose cell is still off, and stay there.
`StageResult.first_phase` names the phase where the second run was kept.
The lower χ² at this stage is not proof: with a strong phase's cell 1 % off, both runs can end wrong.
Compare each cell with where it started (`RefinedParameter.start`), and start again from a better cell where one moved too far.

`mccusker_structural` departs from the guidelines in one place.
The guidelines suggest refining the heavier atoms' positions before the lighter ones, and `mccusker_structural` frees every coordinate in one `coordinates` stage.
Nothing in rietx measures what the split would gain.
If your structure has a large scattering contrast and a poor starting model, split that stage yourself.

## Ordering rules of rietx's own

Three rules in the presets are rietx's own.

The constant width term `w` comes before `u`, `v`, `x` and `y`.
Freed first, the tan θ and 1/cos θ terms take up a constant offset, and then fight `w` for it when it joins.

The intensity corrections come last, after the structure has settled.
Preferred orientation, extinction and surface roughness rescale intensities as a function of angle, and so do the scale, the occupancies and the displacement parameters.
Freed early, a correction takes intensity that belongs to the structure.

Anisotropic strain is freed in the same stage as the isotropic size and strain widths, never after it.
A Stephens block locks `Phase.lor_strain` and replaces it, because the block's isotropic direction is that same column ([Anisotropic strain](../reference/data.md#anisotropic-strain)).
`sample_refine` frees `phases.*.microstrain.dof.*` beside the size and strain widths for that reason.
A stage after it would leave the isotropic width unrefined until the block's correlated coefficients, up to fifteen of them, turned on at once.
