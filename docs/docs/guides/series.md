(guide-series)=
# How to fit a temperature series

Calibrate the instrument once, then pass the patterns in temperature order to `rietx.refine_sequential` with the calibrated instrument, `plan="series_sample_refine"` and the temperatures as `x`.
Read `SeriesResult.diagnostics` and `SeriesResult.code_counts`, then read each parameter's path across the series with `SeriesResult.trajectory`.

Each pattern gets its own refinement, and each fit starts from the answer of the pattern before it.
The `series_sample_refine` plan refines each pattern's scale, background, lattice parameters and specimen broadening.
It holds the zero shift, the profile terms and every other instrument parameter but the background and the displacement at the values you pass in, on every pattern.
On a flat plate it also refines the specimen displacement, a property of the mount that a heating stage can move.
This is the route for a series on an unchanged instrument, such as a temperature ramp.

## Calibrate the instrument

This page uses seven synthetic LaB6 patterns from 300 K to 900 K, and one LaB6 standard measured on the same setup.
`_lab6_ramp.py`, beside the script, makes them from a known model with Poisson noise, and the lattice parameter grows by 0.05 % per 100 K.
The starting model has the cell 0.1 % too large and the peaks about 20 % too wide.

Fit the standard with its certified cell held, so that the zero shift and the profile terms are measured against a known lattice:

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: calibrate start"
:end-before: "# guide: calibrate end"
```

<!-- output of examples/guides/series.py -->
```text
zero shift 0.00800°, W 0.00025 deg²
```

The standard was made with a zero shift of 0.008° and W of 0.00025 deg².
[How to calibrate an instrument on a standard](calibrate.md) covers the calibration and how to save it for later sessions.
With no standard, calibrate on the pattern of the series with the sharpest peaks, and hold what it gives.
A pattern whose peaks the specimen has broadened gives an instrument wider than the real one, and the sharper patterns then cannot be fitted.
Refine that one pattern with `plan="mccusker_default"`, because no certified cell is there to hold.
That plan leaves the axial-divergence ratios S/L and H/L at the values you set, 0 by default.
If the low-angle peaks lean to low angle, refine the ratios with the widths in one more stage before you hold them:

<!-- api-doc: no-exec — it needs a pattern of your own series -->
```python
calibration.fit(sharpest, plan="mccusker_default")
calibration.run_stage(sharpest, rx.Stage(
    "axial", ["instrument.geometry.axial_sl", "instrument.profile.*"],
    tie_axial_ratios="auto"))
calibrated = calibration.instrument
```

On a published laboratory series of Sc₂(WO₄)₃ (COD 4001182 to 4001205), the lattice parameters at 550 K were 220 to 260 ppm short of the published ones without that stage, and 40 ppm long with it.

## Fit the series

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/series.py -->
```text
SeriesResult: 7 pattern(s), rietveld, direction=forward
  series diagnostics: none; each pattern's own are counted below
  trajectory (T (K)):
    largest step phases.0.cell.a 910.6σ at p002→p003 (series.steps)
    per-pattern codes, worst level first: FLOOR_HIT on phases.0.gauss_strain 7 of 7 (+3 paths), PATTERN_UNDERSAMPLED 7 of 7, CAPILLARY_OFFSET_UNAVAILABLE on instrument.geometry.goniometer_radius_mm 7 of 7 (series.code_counts)
    [1/7] p000 x=300 converged carried=yes Rwp=0.0409 (background alone 0.9639)
    [2/7] p001 x=400 converged carried=yes Rwp=0.0410 (background alone 0.9637)
    [3/7] p002 x=500 converged carried=yes Rwp=0.0400 (background alone 0.9638)
    [4/7] p003 x=600 converged carried=yes Rwp=0.0406 (background alone 0.9639)
    [5/7] p004 x=700 converged carried=yes Rwp=0.0407 (background alone 0.9639)
    [6/7] p005 x=800 converged carried=yes Rwp=0.0403 (background alone 0.9640)
    [7/7] p006 x=900 converged carried=yes Rwp=0.0404 (background alone 0.9641)
```

`carried=no` marks a pattern the chain stepped over: its fit was rejected, or it fits no better than its background, as a frame with no beam does.
Such a frame still reads `converged`.

A series of more than ten patterns prints its first five and last five rows.
The line between them counts the others and gives the range of their Rwp, as in `… 51 more, Rwp 0.0529 to 0.0701 …`.
`series.summary(max_entries=30)` prints up to 60 rows.

`labels=` names the patterns, and without it they are `p000` to `p006`.
`two_theta_limits=` applies one fit range to every pattern.

## Read the diagnostics first

The series itself reports no finding here.
`SeriesResult.code_counts` counts each per-pattern diagnostic over the series, one row per code and parameter, largest count first, with the patterns' labels in `labels`.
The summary names three codes, the worst level first and the largest count within a level, each with its first path and the number of other paths it fired on.
A code that fired on most of the patterns describes the model, so fix it once for the series.
Three codes fired on all seven patterns, and all three come from the synthetic setup:

- `CAPILLARY_OFFSET_UNAVAILABLE` says the capillary offsets are held at zero, because the instrument declares no goniometer radius.
  An unmodelled offset moves every cell edge by the same fraction.
  Set `Geometry.goniometer_radius_mm` on the instrument when you know it.
- `FLOOR_HIT` on the specimen's size and strain terms says they ended at zero.
  The synthetic specimen has no broadening of its own, so zero is the right answer here.
  On a real specimen, a width at zero on every pattern has two readings.
  Either the calibration accounts for the whole peak width, or it is wider than the instrument.
  Rwp tells them apart: with a calibration that is too wide it rises on the patterns whose peaks are sharper than the calibration's.
  Plot one of those patterns, and calibrate on it instead.
- `PATTERN_UNDERSAMPLED` says the 2θ step is too coarse for quotable intensities.
  Only a new measurement fixes it.

Each pattern's own diagnostics are in `series[k].diagnostics`.

## Read a trajectory

`SeriesResult.trajectory` takes a parameter name and returns its value and esd at each pattern:

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: trajectory start"
:end-before: "# guide: trajectory end"
```

<!-- output of examples/guides/series.py -->
```text
Trajectory: phases.0.cell.a, 7 point(s)
  label  T (K)  value
  p000   300    4.1565980(17)
  p001   400    4.1586777(17)
  p002   500    4.1607580(16)
  p003   600    4.1628342(16)
  p004   700    4.1649112(17)
  p005   800    4.1669922(17)
  p006   900    4.1690720(16)
```

Each value lies within 2 esd of the cell edge its pattern was made from.

These esds are conditional on the held instrument.
They count the noise in each pattern and leave out the calibration's own error, as the esds of any fit leave out what it holds.
Here the standard pins the zero shift and the profile well, so the lattice parameters still land within 2 esd.
A calibration error moves every pattern's lattice parameter by the same fraction, so a trend along the series is better measured than its absolute level.

Declare the held parameters and each pattern says whether its data agree with them.
The declaration changes no value.

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: held start"
:end-before: "# guide: held end"
```

```text
[-1.2, -1.28, 1.1, 1.35, -0.18, -2.03, -1.74]
```

`SeriesEntry.held_shift_over_esd` is how many esds each pattern's data would move the held zero shift if it were freed.
The scatter about zero grows as the square root of χ²_red, which is near 1 here.
The values scatter about zero with both signs and the largest is 2.03, so the data agree with the calibration on every pattern.
Far beyond that scatter, with one sign on every pattern, the data want the held value moved.
That is a calibration that no longer fits, or another misfit the held parameter can imitate, so check the fit before freeing it.
The theory is in [Estimation § A held parameter along a series](../theory/estimation.md#a-held-parameter-along-a-series).

A pattern that did not refine the parameter has no point in the trajectory, so `len(a)` can be shorter than the series.
`series.plot("phases.0.cell.a")` draws the trajectory with its esds, and `series.write_csv("ramp.csv")` writes every parameter, one row per pattern.

## Check where each fit started

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: rungs start"
:end-before: "# guide: rungs end"
```

<!-- output of examples/guides/series.py -->
```text
p000  cold   17 evaluations
p001  warm    6 evaluations
p002  warm    6 evaluations
p003  warm    6 evaluations
p004  warm    5 evaluations
p005  warm    5 evaluations
p006  warm    5 evaluations
```

The first pattern runs the whole plan from your starting model.
Every later one starts from its neighbour's answer and runs the plan as a single stage, about a third of the work here.
When a warm fit raises, diverges, carries an `error` diagnostic or fits no better than the background alone, the pattern is fitted again from the neighbour's answer with the whole plan, and then from your starting model.
`entry.rung` says which of the three attempts gave its values: `warm`, `warm_staged` or `cold`.

`carry=` limits which parameters start from the neighbour's answer.
A parameter it leaves out restarts from your starting model on every pattern.

## Read the temperatures from your files

<!-- api-doc: no-exec — reads a multi-scan file that does not ship with rietx -->
```python
import rietx as rx

patterns = [rx.read_pattern("ramp.raw", scan=i) for i in range(68)]
temperatures = [float(p.metadata["temperature_k"]) for p in patterns]
```

A reader puts the specimen temperature in `PatternData.metadata["temperature_k"]` when the file states one.
[`temperature_k`](../reference/pattern-files.md#metadata) lists the formats that can.
`rietx.io.readers.list_scans` lists a file's scans, with the temperature of each, without reading the patterns.
For any other format, read the temperatures from your own log.

## When the instrument cannot be held

Pass `plan="mccusker_default"` when the setup may have changed during the series, or when you have neither a standard nor a pattern sharp enough to calibrate on.
It refines the profile terms on every pattern, beside the scale, background and cell.
It also refines one peak-position correction, the specimen displacement on a flat plate in reflection and the zero shift otherwise.
It assumes nothing about the experiment, and its widths mix the instrument with the specimen.

An instrument read from a file or from a saved profile has its zero shift and profile terms [fixed](../reference/instrument-files.md), and no plan refines them until you give them back to it.
Left fixed under `mccusker_default`, they hold every peak width for the whole series, because that plan refines no specimen broadening.
[`HOLD_BLOCKED_PLAN`](../reference/diagnostics-stages.md#hold_blocked_plan) names them on each pattern.
A change in peak width then moves the lattice parameters.
Give the terms back, and start the series from that `Refinement`:

<!-- api-doc: no-exec — it needs an instrument file and a series of your own -->
```python
ref = rx.Refinement(structure, instrument)
ref.set_vary(["instrument.zero_shift", "instrument.profile.*"], None)
series = rx.refine_sequential(patterns, ref, plan="mccusker_default")
```

## Say which patterns a phase exists in

A phase that forms during the series is absent from the patterns before it.
When you know where it starts, take it out of the earlier models in a `prepare=` function, which the series calls on each pattern's own copy of your structure before the fit:

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: phases start"
:end-before: "# guide: phases end"
```

<!-- output of examples/guides/series.py -->
```text
Trajectory: qpa.CeO2, 4 point(s)
  label  T (K)  value
  p003   600    22.889(26)
  p004   700    37.208(28)
  p005   800    47.036(26)
  p006   900    54.145(24)
```

`in_air` is the same ramp with CeO₂ forming at 600 K, and `oxide()` returns the CeO₂ structure.
The three patterns below 600 K have no CeO₂ in their model, so its trajectory starts at 600 K.
The first pattern that has the phase starts it from your structure, and each later one from its neighbour's answer.
A fitted value goes to the next pattern with its own atom and phase, also where `prepare` renamed them.
An atom or phase that `prepare` replaces by a new one under a new name starts from the values you gave.
The same holds for a background point and an extra component.

Without the function every pattern keeps both phases.
Where the data show no CeO₂, its cell and widths are held, the fraction reads near zero, and `PHASE_UNCONSTRAINED` says so on each of those patterns.
Leave the phase in when you do not know where it starts.

## Keep a parameter fixed or tied on every pattern

`declare=rx.Declaration(held=[...])` holds a parameter on every pattern at the value your models carry, whatever the plan frees.
A tie or a named variable belongs to a `Refinement` and not to its structure or instrument.
So fit one pattern with the ties set, then start the series from that `Refinement`:

<!-- api-doc: no-exec — it refines the reader's own series of patterns -->
```python
ref = rx.Refinement(structure, instrument)
ref.tie("phases.1.scale", "phases.0.scale", scale=0.1)
ref.fit(patterns[0], plan="mccusker_default")
result = rx.refine_sequential(patterns, ref, plan="mccusker_default")
```

[Constraints on every pattern](../reference/series.md#constraints-on-every-pattern) says what the series takes from it, and shows the `constrain=` function for a tie that some patterns need and others do not.

## Start a subgroup off its parent's cell

A distortion product is often modelled as a subgroup of the parent phase, started at the group–subgroup identity point: for a face-centred cubic parent and its body-centred tetragonal subgroup, a<sub>t</sub> = a<sub>c</sub>/√2 and c<sub>t</sub> = a<sub>c</sub>.
At that point every subgroup line sits under a parent line, so the data cannot judge the subgroup on its own.
Its scale is collinear with the parent's, so whether it counts as seen, and is held, depends on where along that ridge the fit stands rather than on whether the specimen contains it.
Under `mccusker_default`, in 15 of the 21 forward chains started at the identity point (for each sign below) it was refined in the patterns where it was absent, with no [`PHASE_UNCONSTRAINED`](../reference/diagnostics-refinement.md#phase_unconstrained).
On the first noise draw, what named it there was `HIGH_CORRELATION` and `FLAT_DIRECTION` on its scale.

A fit started at the identity point has to leave it in one direction or the other, and on the series below a single fit chose the wrong direction every time.
The series is synthetic: a Cu parent, and its `I 4/m m m` subgroup present from the fifth of eight patterns with c/(a√2) − 1 = +6.0 × 10<sup>−3</sup>, at 0.15, 0.25 and 0.40 of the parent's scale, over seven noise draws.
A single fit of a pattern with the subgroup present, started at the identity point, ended on the wrong side in 42 of 42 fits.
With the distortion's sign reversed in the data, it ended on the wrong side in 42 of 42 again, so the data pulled the fit away from the truth rather than leaving the choice to chance.
A chain started at the identity point did no better, and how it failed moved with the plan.
Under `mccusker_default`, which runs no closing stage, the chain ended on the wrong side in 15 of 21 forward chains and 21 of 21 backward ones (11 and 21 of 21 with the distortion's sign reversed).
In 3 of the 21 forward chains, for each sign, the subgroup's cell stayed at the identity point, with c/(a√2) − 1 within ±1 × 10<sup>−3</sup>, in every pattern where the subgroup was present.
Where both directions ended on the wrong side, in 15 of the 21 series (11 with the sign reversed), `SeriesResult.direction_gaps` showed gaps under 0.2 esd on the subgroup's cell in all but one of the 26 series (5.2 esd in that one), so comparing the two directions does not reveal the error.
Where the two directions disagreed, the gaps were 23 to 56 esd.
`mccusker_default` holds the subgroup with `PHASE_UNCONSTRAINED` in 21 of the 42 chains (18 with the sign reversed).
Most of the holds are in the patterns where the subgroup is absent: in 15 of the 21 backward chains (12 with the sign reversed), at p000 to p003, and in 3 forward chains at p002.
The other 3 forward chains, for each sign, held it at its onset, p004, and it re-entered at the next pattern on the true side in 3 of the 3 (0 of the 3 with the sign reversed).
No chain held it in any later pattern where it is present.

Choose the side by fitting, not by chaining:

1. Take one pattern where the subgroup is present, and fit it twice, starting each fit a few parts per thousand off the identity point, one on each side.
2. Keep the fit with the lower Rwp. On the series above it was the true side in 84 of 84 pairs, 42 for each sign of the distortion. The wrong side's Rwp was 2–3 %, 5–8 % and 14–17 % higher at the three fractions.
3. Chain outward from that pattern, carrying the kept fit's cell.

A start off the identity point given to the chain's first pattern need not survive the patterns where the subgroup is absent, because its cell can drift there.
Two forward chains, one from each side, each ended on its own side at the last pattern in 15 of the 21 series (20 with the sign reversed), and the chain with the lower mean Rwp ended on the true side in 15 of 21 (21 with the sign reversed).
In these chains the subgroup was held over the absent patterns in 39 of the 42 chains for each sign, and at its onset in 1 chain (6 with the sign reversed), and in no later pattern.
The single fits of steps 1 and 2 picked the true side in 84 of 84 under either plan.

This was measured on one parent–subgroup pair, with one distortion size, one instrument and one start offset (c/(a√2) − 1 = ±3 × 10<sup>−3</sup>), and it is untested beyond that.
It applies to a distortion with one symmetry-breaking direction whose two sides are different structures.
Where the two sides are the same structure, such as a and b exchanging in an orthorhombic subgroup of a tetragonal parent, both starts give the same Rwp and there is nothing to choose.

## See also

- [How to check a series for path dependence](path.md) runs the chain both ways and refits a suspicious step on its own.
- [Sequential refinement from another program](../switching/series.md) maps GSAS-II's, TOPAS's and FullProf's sequential modes onto this route.
