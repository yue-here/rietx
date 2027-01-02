# Exports and derived tables

This page gives the four export writers, the calculated pattern and tick positions a result carries, the reflection list behind them, the items a refinement CIF holds, and the value(esd) notation every writer uses.

[How to export the refined structure as a CIF and the reflection list as a table](../guides/export.md) gives the procedure and reads both files back.
[Files written for other programs](foreign-writers.md) gives the TOPAS, FullProf, GSAS and GSAS-II files.
[Figures and structure pictures](figures.md) gives the fit figure's options and `render_structure`.

## Writers

| Call | Writes |
|---|---|
| `write_refinement_cif` | the refined structure, the fit and the pattern, as a CIF |
| `write_reflection_table` | one row per emission line and reflection: hkl, d, 2θ or a bank's flight time, \|F\|² and intensity |
| `write_qpa_table` | the quantitative phase analysis |
| `rietx.io.exporters.write_correlation_table` | the parameter correlation matrix, one row and one column per free parameter |

`Refinement.write_cif`, `Refinement.write_reflection_table`, `Refinement.write_qpa_table` and `Refinement.write_correlation_table` write the same files from the last fit.
`Refinement.write_cif` also writes the reflection loop, which only a fit's compiled model can build.
`write_refinement_cif` takes the result, the structure and the instrument, so take `structure` from `Refinement.fitted_structure`, which holds the refined values and their esds.
A table's suffix `.tsv` or `.tab` makes it tab-separated.

`rietx.viz.html.write_html` writes the interactive page, and `RefinementResult.plot` writes the static figure.
Both work on a base install.

## The correlation matrix

`Identifiability.correlation` holds the correlation ρ of every pair of free parameters at the answer, as a `CorrelationMatrix`.
`Identifiability.top_correlations` is cut from it ([Identifiability](result.md#identifiability)).
The [`HIGH_CORRELATION`](diagnostics-refinement.md#high_correlation) check reads it too, and keeps the worst ρ of any stage that flagged the same parameters, so its value can be above the matrix's.
A finding over three or more parameters gives only its range of |ρ|, and the matrix holds each pair's.
It is `None` where no correlation was formed: fewer than two free parameters, a covariance that could not be computed, a history step whose esds could not be computed again, a result from `rietx.replay`, or a result stored before the matrix was kept.

| Name | Is |
|---|---|
| `CorrelationMatrix.paths` | the free parameters' dot-paths, in table order |
| `CorrelationMatrix.lower` | the lower triangle with the diagonal, packed row by row, starting ρ(0,0), ρ(1,0), ρ(1,1) |
| `CorrelationMatrix.matrix` | returns the P × P array |
| `CorrelationMatrix.rho` | returns one pair's ρ from its two dot-paths, and raises `KeyError` for a path the matrix does not hold |
| `CorrelationMatrix.from_square` | packs a P × P array over a list of dot-paths |

A pair the data does not determine is `None` in `lower` and from `rho`, NaN in the array and an empty cell in the table, never a zero.
One of its parameters lies on a direction the data does not resolve, or moves no channel, and the other does not.
A parameter with no esd has no ρ with any other one. There are three such kinds:

- a parameter on a direction the covariance [discarded](../concepts/correlations.md#why-a-direction-the-data-do-not-move-has-no-esd). `FLAT_DIRECTION` or `COVARIANCE_DIRECTION_DISCARDED` names it, the first with the solver's ρ;
- a cell parameter that the last stage put back after its final solve (`StageResult.cell_reset`). One put back and held for a second solve has no row;
- a Stephens strain coefficient whose esd is missing because an internal floor sets it (`STEPHENS_ESD_UNAVAILABLE`).

The diagonal is 1.

Three cases keep a number that is not a measurement.
Two parameters of one unresolved direction that the covariance kept have the solver's ρ, which is near ±1.
A pair with a magnetic moment in it keeps the solver's ρ even where one has no esd.
A direction can read as resolved when it is not, because one of its columns is less accurate than the cut assumes. The Gaussian size, the Gaussian strain and W of the zincite standard do.

A Pawley fit's matrix covers the parameters, and is read against the whole solve, so a parameter the intensities can imitate counts as unresolved.

The matrix is on the result only: a history node does not carry it, because 300 parameters make 45 150 numbers.
Its size grows with the square of the parameter count: over 1000 parameters it takes a few tenths of a second to build and adds about 10 MB to the result's JSON (random numbers, macOS arm64), which a joint fit of some hundred patterns reaches.

A joint fit carries the matrix of the joint solve, with each pattern's own rows spelled `pattern.<h>.`, as in `pattern.1.instrument.zero_shift`, and the shared rows as a single fit spells them.
`RefinementResult.for_pattern` gives its view the block over that pattern's own rows and the shared ones, spelled as the view's `parameters` are.
A pair with another pattern's own row is on the joint result's matrix, and so is any pair a diagnostic's `where` spells with `pattern.<h>.`.

`rietx.io.exporters.write_correlation_table` takes a result or its matrix, and refuses a result that carries none.
It writes a labelled square: the first row is `path` followed by each dot-path, and each later row is a dot-path followed by its ρ against every one.
Both halves and the diagonal are written, so a spreadsheet reads it as it stands.
`rietx.io.exporters.correlation_table_csv` returns the same text.

## The calculated pattern

`RefinementResult` carries the curves of the fit: `RefinementResult.y_obs`, `RefinementResult.y_calc` and `RefinementResult.y_background` on `RefinementResult.two_theta`.
Three more fields belong with them.

| Field | Holds |
|---|---|
| `RefinementResult.sigma` | the σ of each point, as the fit weighted it |
| `RefinementResult.ticks` | each phase's reflection positions, in degrees 2θ |
| `RefinementResult.tick_hkl` | which reflection each of those positions is |

### Point weights

`RefinementResult.sigma` is copied from the model the last stage compiled.
It is the pattern's own σ, from the file's esd column or from counting statistics, with one exception.
A background holding a measured curve with `BackgroundFixedPlusChebyshev.fixed_sigma` adds the curve's counting statistics at compile, so σ there is wider than the pattern's ([Fixed curve plus Chebyshev](background.md#fixed-curve-plus-chebyshev)).

`RefinementResult.sig` returns the σ to divide by.
Every weighted residual in the package goes through it: the static figure, the interactive page, the report's Layer 0 and the GUI's windows.
It conditions the array in two ways.
A result recorded before v0.2 carries no σ, and gets the √max(y, 1) fallback the fit itself would have used.
A non-positive entry is floored, so a zero esd becomes a small σ and the residual stays finite.

`RefinementResult.sig` does not say where σ came from, since a file's esds and a counting-statistics estimate are the same array of floats once a result exists.
`DataRef.has_sigma` records which it was, and a figure's residual axis and the GUI's text document are labelled from it ([The pattern reference](project.md#the-pattern-reference)).

### Ticks

`RefinementResult.ticks` maps a phase name to its reflection positions in degrees 2θ.
Each sits where the calculated curve draws its peak, so the zero shift and the geometry's own position correction (sample displacement, transparency or capillary offset) are in it.
It covers every emission line, the Kα₂ positions included.
The calculated pattern has a peak at each of them, and a list without them made the report flag every Kα₂ peak as an unindexed impurity.
Declared extra peaks have their positions under the key `"(extra)"`.

`RefinementResult.tick_hkl` gives each tick's reflection as `[h, k, l]`, paired with `ticks` by index.
One reflection appears once per emission line, so a peak and its Kα₂ image carry the same Miller index.
The three browser pages show it when the pointer is over a tick.
A phase with nothing to say is absent from the mapping rather than present and empty.
The `"(extra)"` key is absent for that reason: a peak declared by its centre has no Miller index.

A satellite of a phase with a propagation vector is `[h, k, l, m]`: its parent reciprocal-lattice vector H and its order m.
H alone does not identify it, because the satellite of (0 0 0) is not the origin, and a nuclear row and a satellite can share a parent.
The browser pages label three-index rows only, so they show a satellite tick unlabelled.

Two reflections can land at the same 2θ to every printed decimal, so a position is not a key into this mapping.
Pair a tick with its reflection by index.

### Evaluating the model

`Refinement.predict` evaluates the calculated pattern at the parameters as they stand.
Given a grid, it compiles a fresh model on it, so it extrapolates beyond the fitted range or resamples inside it.
The grid is a `PatternData` or an array of 2θ values.
With no argument it uses the grid the last fit ran on.

<!-- api-doc: no-exec — needs a structure and an instrument -->
```python
import numpy as np

fine = np.arange(10.0, 90.0, 0.001)
y = refinement.predict(fine)

y_here = refinement.predict(data)   # the pattern's own grid
```

Evaluating a model needs no fit.
The values come off the structure and instrument, whether a fit put them there, `Refinement.set_values` did, or you typed them.
A plan with no stages refines nothing and is refused, so `Refinement.predict` is the call that draws the curve a set of parameters implies.
Two cases need a fit first.
`predict()` with no argument has no grid until a fit has run.
In Le Bail and Pawley mode the per-reflection intensities are extracted by a fit, so a new grid carries them over from the fitted model and there is nothing to carry before one has run.

After a fit, both forms draw the fit's own curve.
`predict()` evaluates the model the result was measured on, so it returns `RefinementResult.y_calc`.
A grid compiles at the peak cut of the fit's last stage, whose windows leave out 2 % of each peak's area after a default fit.
An edit such as `Refinement.set_values` keeps that cut, and so does a project reopened from its history.
So `predict(result.two_theta)` returns `y_calc` bit for bit too.
On a time-of-flight bank `predict(data)` does the same where the fit used all of `data`.
A grid that starts and ends at the fit's first and last flight times uses the lines the fit listed from past the end of its data.
A grid over any other range lists its own, so after a fit with limits pass `result.x()`.
So does every grid once a width, a cell parameter, the space group or the calibration has changed.
The exception is a site the fit left on a special position, reported as `SITE_MULTIPLICITY_KEPT`.
There `y_calc` keeps the orbit count the fit solved at.
A grid keeps it too, until the site's coordinates, occupancy or space group change.

A `Refinement` that has not been fitted compiles windows that leave out 0.1 % of each peak's area (`CLOSING_WINDOW_TOL`), so a synthetic pattern carries near-complete tails.
A twin carrying the fitted values but no fit therefore draws a slightly different curve.
On the fluorapatite tutorial under `mccusker_default` the twin's curve differs from `y_calc` on all 5751 channels, by at most 1.4×10⁻³ of the strongest peak and by 9×10⁻⁵ at the median.
To rebuild a fit's curve from its record alone, pass `window_area_tol=recorded_window_tol(result.stages[-1].window_area_tol)` to `compile_model`.

### The result at the current values

`Refinement.evaluate` returns the `RefinementResult` a fit would report at the values as they stand, with nothing refined.
It carries the statistics, `y_calc`, `y_background`, the ticks and the diagnostics, and no parameter carries an esd.
No [`PHASE_UNCONSTRAINED`](diagnostics-refinement.md#phase_unconstrained) names a phase too weak to see, since that finding says what a run held or refined; [`PhaseQuantity.support_sigma`](qpa.md) carries the number, which before a fit can be low for a phase that is there.
It writes no history node and no run directory, and it leaves the refinement's values, history and `result_` as they were.

<!-- api-doc: no-exec — needs a structure, an instrument and a pattern -->
```python
start = refinement.evaluate(data)    # in the refinement's own mode
print(start.statistics.rwp, start.statistics.gof)

pawley = refinement.evaluate(data, mode="pawley")
```

Unasked, `mode` is the refinement's own: the last fit's, or Rietveld before one.
So is the range: the last fit's, or the whole pattern before a fit, as `Refinement.run_stage` reads it, so the statistics are comparable with the fit's own.
It takes [the three range keywords `fit` takes](../guides/range.md), `two_theta_limits`, `tof_limits` and `d_limits`.
To evaluate the whole pattern after a restricted fit, pass its two ends.
It runs the plan of one stage that frees nothing, `RefinementPlan(stages=[Stage("evaluate", [])])`, on a private copy of the refinement.
Calling `Refinement.fit` with that plan gives the same answer, but it writes history nodes and replaces `result_`.
Before a fit it therefore leaves out the 2 % of each peak's area that a default fit does, where `predict` leaves out 0.1 %.
On strong peaks the missing tails show in the GoF: a simulated laboratory corundum pattern, evaluated at its true model, reads 1.05 with 10⁴ counts in the strongest peak and 2.16 with 10⁵.
At 0.1 % both read 1.04.
In Le Bail and Pawley mode the intensities are still extracted at the current cell and profile, because nothing else supplies them.
Under Pawley the intensity block is free during that extraction, so `Statistics.n_free_parameters` counts it.

A time-of-flight bank is evaluated the same way, in Rietveld mode only.
Its pattern must state its `intensity_basis`, as for a fit.

A phase that states a cell and no atoms has no intensities in Rietveld mode, so `Refinement.evaluate`, `Refinement.predict`, `replay` and every fit refuse it by name.
Pass `mode="pawley"` or `mode="lebail"`, or call `Refinement.reflection_table` with the pattern for the positions alone.
A phase whose scale is 0 and fixed (`vary=False`) is let through, since it adds nothing to the curve and draws its tick marks.

A stage takes at least one iteration.
`Stage(..., max_iter=0)` is refused where it is built, and the refusal names `Refinement.evaluate`.

### The background alone

`Refinement.background` returns the background curve at the current values, with the same two forms as `Refinement.predict`.
It holds the background terms, a measured background and any declared background peaks.
With no grid it is the curve `RefinementResult.y_background` holds after a fit.
A grid form equals that curve only on the grid the fit ran on: the Chebyshev terms span the grid's own range, so after a fit on a range the whole pattern's grid remaps them, as it does for `Refinement.predict`.
Pass that range with the pattern, as `two_theta_limits`, `tof_limits` or `d_limits`, and the curve is the fit's.
A time-of-flight bank's pattern is evaluated the same way.
It changes nothing, so it replaces two workarounds.
One set the phase scales to zero and called `predict`, which writes `set_value` nodes and clears `result_`.
The other called `predict` on a refinement with no phases, `Refinement(Structure(phases=[]), refinement.instrument)`.

<!-- api-doc: no-exec — needs a structure, an instrument and a pattern -->
```python
background = refinement.background(data)
```

## The reflection list

`Refinement.reflection_table` returns one row per emission line and reflection of every phase.
With no argument it lists the last fit's rows.
Given a pattern, `refinement.reflection_table(data)`, it needs no fit: the rows are those of `Refinement.evaluate` on that pattern, so a tick list before a fit needs no extinction rule of its own.
It takes `mode`, `two_theta_limits` and `tof_limits` as `Refinement.evaluate` does, with the same defaults, so after a fit both forms list the reflections of the fitted range; it writes nothing.

Given a range and no pattern, it lists where a structure's reflections fall and how strong they are, for instance to lay a candidate phase's ticks over a pattern before adding it:

```python
import rietx as rx

lab6 = rx.Phase(
    name="LaB6", space_group="P m -3 m", cell=rx.Cell.cubic(4.1566),
    atoms=[rx.Atom(label="La", species="La", x=rx.Parameter(value=0.0),
                   y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0)),
           rx.Atom(label="B", species="B", x=rx.Parameter(value=0.1993),
                   y=rx.Parameter(value=0.5), z=rx.Parameter(value=0.5))])
ref = rx.Refinement(rx.Structure(phases=[lab6]),
                    rx.Instrument.bragg_brentano(radiation="CuKa"))
for row in ref.reflection_table(two_theta_limits=(15.0, 90.0)):
    if row.line == 0:     # the Kα1 rows
        print(f"{row.two_theta:7.3f}  {row.relative_intensity:5.1f}  {row.h} {row.k} {row.l}")
```

The limits are degrees 2θ with 0 < low < high < 180, and a row is kept when its 2θ lies inside them, ends included.
The rows are those the pattern form gives for a pattern over that range, at the current values.
Every emission line has its own rows, so under a Cu Kα doublet a reflection appears at its Kα1 and its Kα2 position.
Reflections that coincide stay separate rows, such as LaB6's (2 2 1) and (3 0 0); add their intensities for the height of the line a diffractometer draws.

A range has no pattern to take intensities from, so they come from each phase's atoms, or from the table a phase with `intensities="extracted"` holds.
The call raises `ValueError` before any work in these cases.

| Case | What to do instead |
|---|---|
| the mode is Le Bail or Pawley, given or left by the last fit | `mode="rietveld"` lists what the atoms give; the pattern, or no argument, gives the fitted intensities |
| a phase has `intensities="pawley"` | set it to `"structure"`, or pass the pattern |
| a cell-only phase from `lebail_scaffold`, whose one atom is a placeholder | give it its atoms, or pass the pattern with `mode="lebail"` |
| a time-of-flight instrument | pass the bank's pattern |

A phase holding extracted intensities with no value for some reflection of the range is refused too: ask for a range inside the one they were extracted over.
A range with no reflection returns an empty list and warns.
The warning gives the d-spacings the range asks for, since a range typed in d looks like a very low angle.
`reflection_table` is the same table as a function.
It takes the compiled model, the decoded parameter values and the structure, for a program that holds those instead of a `Refinement`.
`Refinement.write_reflection_table` writes it to a file, with every column below but `phase_index`.

| Field | Holds |
|---|---|
| `ReflectionRow.phase` | the phase name |
| `ReflectionRow.line` | which emission line, counted from 0 |
| `ReflectionRow.wavelength` | that line's λ in Å |
| `ReflectionRow.h`, `ReflectionRow.k`, `ReflectionRow.l` | the Miller indices |
| `ReflectionRow.d` | the d-spacing in Å |
| `ReflectionRow.two_theta` | the position the model draws the peak at, in degrees |
| `ReflectionRow.multiplicity` | the Laue-group multiplicity of the orbit |
| `ReflectionRow.f_squared` | \|F\|², or `None` in Le Bail and Pawley mode and for a phase that states no atoms; read the paragraphs below on a phase with moments |
| `ReflectionRow.intensity` | the modelled integrated intensity of this row, or `None` where a phase states no atoms and no fit has supplied it, and where a Le Bail or Pawley fit did not measure it (below) |
| `ReflectionRow.relative_intensity` | `intensity` over the strongest row of the same phase in the table, × 100, or `None` (below) |
| `ReflectionRow.satellite_order` | the m of Q = H + m·k, with k the propagation vector; 0 on every nuclear reflection |
| `ReflectionRow.component` | `"total"`, or `"nuclear"` and `"magnetic"` where a magnetic peak width is active |
| `ReflectionRow.phase_index` | the phase's index in the structure, which holds where two phases share a name |
| `ReflectionRow.merged_group` | after a Pawley fit, the group number of a reflection whose d-spacing equals others' in every cell of its space group, or `None` |
| `ReflectionRow.tof` | on a time-of-flight bank, the flight time in µs the model draws the peak at; `None` on a scan |

`ReflectionRow.two_theta` is the Bragg angle plus the zero shift plus the geometry's own position correction, so it matches `RefinementResult.ticks` rather than the ideal Bragg angle.
A reflection whose 2θ is non-physical at one line's wavelength (sin θ > 1) is dropped for that line only, so a row missing from one line may be present in another.

On a time-of-flight bank each reflection has one row, placed by `ReflectionRow.tof`.
`ReflectionRow.wavelength` and `ReflectionRow.two_theta` are `None` there, because a white beam has no emission line, and `ReflectionRow.line` is 0.
The written table has a `tof` column in place of `line`, `wavelength` and `two_theta`.
`ReflectionRow.intensity` on a bank is scale × multiplicity × \|F\|² × d⁴ sin θ × absorption × extinction.
The incident spectrum and the channel width multiply the pattern channel by channel, so they are not in it.

`ReflectionRow.relative_intensity` compares the rows of one phase as they stand, without summing coincident reflections or a reflection's nuclear and magnetic rows.
The fit's rows and a pattern's also list reflections beyond the ends of the data, whose tails reach into it, so in Rietveld mode the row at 100 may be one of those; a range lists only what lies inside it.
It is `None` where every row of the phase is zero, and where `ReflectionRow.intensity` is `None`.

A cell-only phase has positions and no intensities: in Rietveld mode its `ReflectionRow.f_squared` and `ReflectionRow.intensity` are `None`, and the written table leaves the two cells empty.
A Le Bail or Pawley fit supplies the intensities.

After a Le Bail or Pawley fit, `ReflectionRow.intensity` is `None` for a reflection with no emission line centred between the ends of the data, and the written table leaves the cell empty.
Only a tail of such a peak reaches the data, so the number the fit holds for it is no measurement.
On a phase that holds an extracted table, both `ReflectionRow.f_squared` and `ReflectionRow.intensity` are `None` for a reflection the table lacks.
After a Pawley fit `PAWLEY_OFF_DATA_RIDGED` names these reflections.
A Le Bail fit raises no code for them.
A wider fitted range measures them.

The same holds for a reflection inside an excluded region, where no fitted point lies under any of its lines.
No code names it in either mode, since the region is yours.

A reflection whose peak the region covers in part keeps its number, which rests on the points that are left.
Both methods divide by the share of the peak those points hold, and the counting noise is divided by it too.
In simulated Le Bail fits the number was typically 2 % off with the peak's centre at the region's edge, half off with it one FWHM inside, and several times too large from 1.5 FWHM on.
Where that number is the largest of its phase, every `ReflectionRow.relative_intensity` of the phase is read against it.
After a Pawley fit, read the esd in the history.
A Le Bail fit gives no esd, so leave such a reflection out, or fit the phase by Pawley.

`ReflectionRow.intensity` is the whole modelled contribution under the tick.
In Rietveld mode it is scale × multiplicity × \|F\|² × preferred orientation × line weight × Lp × extinction × absorption × roughness.

After a Pawley fit, rows sharing a `ReflectionRow.merged_group` were refined as one intensity, because their d-spacings agree in every cell of the space group: cubic (3 3 3) and (5 1 1), or (h k l) and (k h l) under 4/m.
Their summed `ReflectionRow.intensity` is measured.
Each row's own value is its share of the sum by multiplicity and is not a measurement.
The group's sum and its esd are `MergedGroup.intensity` and `MergedGroup.stderr`, in `ReflectionState.merged_groups`.

`ReflectionRow.satellite_order` is 0 on every row of a phase that declares no `Phase.propagation_vector`.
On a satellite row `ReflectionRow.h`, `ReflectionRow.k` and `ReflectionRow.l` stay the parent vector H, and the row reads as H and m together, the (3+1)-index spelling.
`ReflectionRow.d` is the satellite's own d-spacing.
`ReflectionRow.f_squared` on a satellite row is 0 in Rietveld mode, since a satellite carries no nuclear structure factor.

`ReflectionRow.component` is `"total"` on every row unless a phase's magnetic contribution is drawn with its own width: `Phase.magnetic_lor_size` or `Phase.magnetic_lor_strain` non-zero, or free in the stage that compiled the model ([Magnetic peak width](magnetic-width.md)).
Such a phase gets two rows per line and reflection, one `"nuclear"` and one `"magnetic"`, because the two are drawn on different profiles.
Their `ReflectionRow.intensity` values add to the reflection's total.
`ReflectionRow.f_squared` is each component's own: ⟨\|F<sub>N</sub>\|²⟩ on the nuclear row, and p²⟨\|F<sub>⊥</sub>\|²⟩ on the magnetic one.
Here F<sub>⊥</sub> is the part of the magnetic structure factor perpendicular to the scattering vector, and p is the magnetic scattering length of one Bohr magneton, 2.695 fm ([Intensities](../theory/intensities.md)).

On a `"total"` row of a phase carrying moments, `ReflectionRow.f_squared` is the nuclear ⟨\|F<sub>N</sub>\|²⟩ alone, while `ReflectionRow.intensity` is built from ⟨\|F<sub>N</sub>\|²⟩ + p²⟨\|F<sub>⊥</sub>\|²⟩.
A magnetic-only reflection therefore has `f_squared` 0 beside an intensity that can be among the largest in the pattern.
MnF₂'s (1 0 0) under magnetic space group 136.499 is one: a nuclear absence the magnetic group allows.
Read the magnetic share from `ReflectionRow.intensity`.

Anomalous scattering is on by default, and with it `ReflectionRow.f_squared` is the Friedel average ⟨\|F\|²⟩ = ½(\|F(h)\|² + \|F(−h)\|²).
The two terms differ in a non-centrosymmetric group, both land in the same powder peak, and only the average is observable in a powder.

## The refinement CIF

The CIF is the one a journal asks for, so it carries more than the coordinates.
A joint fit writes one file per pattern: pass `result.for_pattern(h)` with `JointRefinement.fitted_structures[h]` and `fitted_instruments[h]`.
The joint result itself is refused, because its curves are pattern 0's and its R factors are pooled.
Every refined parameter is in the file with its esd.
The zero shift and the specimen's own offsets are in `_pd_calibration_special_details`, as the equation that places a peak.
Stephens' strain coefficients are in `_pd_proc_ls_profile_function`, and the background's coefficients and explicit peaks in `_pd_proc_ls_background_function`.
A P-spline's coefficients stand beside its knots.
`_pd_proc_ls_special_details` states the preferred orientation and the surface roughness, then lists by path each refined parameter that no item states, such as a phase scale or a named variable.
The file is ASCII, as CIF 1.1 is, so a phase named `α-Fe` is written `\a-Fe`, the code CIF gives that letter.

Per phase it writes the agreement indices of [The refinement result](result.md): `_refine_ls_R_I_factor` (R<sub>B</sub>), `_refine_ls_R_factor_all` (R<sub>F</sub>) and `_refine_ls_number_reflns`.
It writes the bond distances, contacts and angles as `_geom_bond_`, `_geom_contact_` and `_geom_angle_` loops, with esds in value(esd) form.
The loops list each bond once, where `GeometryTable` lists it from each end so that the rows naming an atom count its neighbours ([Derived quantities](derived.md#bonding-geometry)).
The torsion angles go in a `_geom_torsion_` loop, one row for each row of `GeometryTable.torsions`, in Klyne and Prelog's sign and the range (−180°, 180°].
A torsion whose image needs a symmetry code the one-digit form cannot write is left out, as a bond or an angle is, and counted in `_geom_special_details`.
A result saved before schema 0.60 holds no torsions, so its CIF has no torsion loop.

Each `_geom_*_site_symmetry_*` code indexes the `_space_group_symop_` loop written into the same block.
A code that pointed at whatever order the reader's own library generated would name a different atom.

With `pattern=` the profile loop holds every measured point, and a weight of 0 marks each point the fit did not use.
Without it the loop holds only the fitted points.
A single-phase file reads back through `Structure.from_cif` and `read_pdcif`.
The exception is a phase that states a cell and no atoms.
Its file has no atom-site loop, formula, Z or density, and `Structure.from_cif` refuses a file with no atom sites.
Build the phase again from the cell with `rietx.schemas.structure.lebail_scaffold`.
A multi-phase file has one block per phase, each of which reads back as a structure, while the pattern loop and the refinement items are in the first block only.

## The structure block

Every CIF this package writes, `Structure.to_cif` included, opens each phase with the same structure block.

It names the setting three ways.
The resolved Hermann-Mauguin symbol goes under `_space_group_name_H-M_alt`, beside the Hall symbol, the IT number and the crystal system.
The full `_space_group_symop_` loop follows, which is the loop the geometry codes index.
An H-M symbol cannot fix the origin, and the Hall symbol and the operations can, so a bare `F d -3 m` never reaches the file.
The deprecated `_symmetry_space_group_name_H-M` is not written.
The GSAS-II phase CIF writes the bare symbol, the only one GSAS-II parses in every release, beside the same Hall symbol and operations ([Files written for other programs](foreign-writers.md#gsas-ii-phase-cif)).

Displacements are U (`_atom_site_U_iso_or_equiv`, with `_atom_site_adp_type` `Uiso` or `Uani`), with each site's multiplicity beside it.
The block also states the formula in Hill order, Z, M<sub>r</sub>, the calculated density and the cell volume, an `_atom_type` loop, and the dictionaries it conforms to: `cif_core.dic` 3.3.0, plus `cif_pd.dic` 2.5.0 in a refinement CIF and `cif_mag.dic` 0.9.9 for a magnetic phase.
A type symbol is the species rietx computes, so `Cu+` is written `Cu1+`, and an ion rietx's table lacks is written as the neutral atom with `_atom_type_description` saying so.

A value with an esd is written in value(esd) form.
A value without one is written as the shortest text that reads back as the same number, so a β of 90.00004 survives a round trip.
Two phases whose names collapse to one block name, such as `ph 1` and `ph-1`, get distinct blocks.
A label with whitespace and a non-finite number are refused by name before the file is written.

A fit can leave a split atom on a special position, reported as `SITE_MULTIPLICITY_KEPT`.
The coordinates then give the site fewer images than the fit counted.
A refinement CIF states such a site as one atom on the position, at the occupancy that keeps the refined atoms per cell.
A pair refined at 8 positions and occupancy 0.5 is written with 4 positions and occupancy 1.
`_pd_proc_ls_special_details` gives the refined numbers.
A coordinate the position fixes has no esd, and a distance or an angle to the atom has none either.
An anisotropic tensor the position forbids to one atom is written as its average over the position's symmetry.
An occupancy above 1 is written, and the note says that more than one atom is there.
`Structure.to_cif` and the writers for other programs take a structure alone, which holds no count, so they count the site from its coordinates.
Restate the site before you use them.
The GUI's exports restate it for you and say so.

Run through IUCr checkCIF, a structure-only file reports the same volume, symmetry, formula, M<sub>r</sub>, density and Z that checkCIF computes.
Its remaining alerts ask for single-crystal and instrument items a powder structure does not have.

## Numbers with uncertainties

`format_su` writes a value and its esd in the crystallographic value(esd) notation {cite}`schwarzenbach1989`.
The esd carries two significant figures, and the value is quoted to the same last decimal.

```python
from rietx.io.exporters import format_su

assert format_su(4.593700, 2.5e-4) == "4.59370(25)"
assert format_su(123.4, 2.5) == "123.4(25)"
assert format_su(12345.0, 250.0) == "12340(250)"
```

An esd of 2.5 × 10⁻⁴ says the sixth decimal is not known, so the esd sets the number of decimals.
The `decimals` argument applies only to a value with no esd, and the CIF writers do not use it.
A CIF writer writes a value with no esd as the shortest text that reads back as the same number, because a fixed number of decimals loses what it does not print.

The function handles three cases a format string does not.
An esd such as 0.0999 rounds up to 100 at two figures, so it is written as 0.10, with one fewer decimal on the value.
An esd of 1 or more takes decimals off the value and keeps its own trailing zeros, so 12345 ± 250 is `12340(250)`.
With no esd it writes the plain number and implies no uncertainty.
An esd of `None`, a non-positive esd and a non-finite one all count as none, as on a fixed parameter or one the fit could not estimate.

```python
from rietx.io.exporters import format_su

assert format_su(1.234567, 0.0999) == "1.23(10)"
assert format_su(4.5937, None) == "4.593700"
```
