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
With no standard, calibrate on patterns of the series you choose, and hold what they give.

## Fit the series

```{literalinclude} ../../../examples/guides/series.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/series.py -->
```text
SeriesResult: 7 pattern(s), rietveld, direction=forward
  diagnostics: none
  trajectory (T (K)):
    largest step phases.0.cell.a 1301.6σ at p001→p002 (series.steps)
    most frequent per-pattern codes: CAPILLARY_OFFSET_UNAVAILABLE on instrument.geometry.goniometer_radius_mm 7 of 7, FLOOR_HIT on phases.0.gauss_strain 7 of 7, FLOOR_HIT on phases.0.lor_size 7 of 7, … (series.code_counts)
    [1/7] p000 x=300 converged Rwp=0.0409
    [2/7] p001 x=400 converged Rwp=0.0410
    [3/7] p002 x=500 converged Rwp=0.0400
    [4/7] p003 x=600 converged Rwp=0.0406
    [5/7] p004 x=700 converged Rwp=0.0407
    [6/7] p005 x=800 converged Rwp=0.0403
    [7/7] p006 x=900 converged Rwp=0.0404
```

`labels=` names the patterns, and without it they are `p000` to `p006`.
`two_theta_limits=` applies one fit range to every pattern.

## Read the diagnostics first

The series itself reports no finding here.
`SeriesResult.code_counts` counts each per-pattern diagnostic over the series, one row per code and parameter, largest count first.
The summary names the three largest.
A code that fired on most of the patterns describes the model, so fix it once for the series.
Three codes fired on all seven patterns, and all three come from the synthetic setup:

- `CAPILLARY_OFFSET_UNAVAILABLE` says the capillary offsets are held at zero, because the instrument declares no goniometer radius.
  An unmodelled offset moves every cell edge by the same fraction.
  Set `Geometry.goniometer_radius_mm` on the instrument when you know it.
- `FLOOR_HIT` on the specimen's size and strain terms says they ended at zero.
  The synthetic specimen has no broadening of its own, so zero is the right answer here.
  On a real specimen, a width at zero on every pattern says the calibration already accounts for the whole peak width.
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
When a warm fit diverges or its Rwp rises well above the series median, the pattern is fitted again from the neighbour's answer with the whole plan, and then from your starting model.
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

As of rietx 1.10, the Bruker `.raw` version 3 reader is the only one that records a specimen temperature, in `PatternData.metadata["temperature_k"]`.
`rietx.io.readers.list_scans` lists a file's scans, with the temperature of each, without reading the patterns.
For any other format, read the temperatures from your own log.

## When the instrument cannot be held

Leave out `plan=` when the setup may have changed during the series, or when no calibration exists.
The default plan refines the zero shift and the profile terms on every pattern, beside the scale, background and cell.
It assumes nothing about the experiment, and its widths mix the instrument with the specimen.

## Keep a parameter fixed or tied on every pattern

`declare=rx.Declaration(held=[...])` holds a parameter on every pattern at the value your models carry, whatever the plan frees.
A tie or a named variable belongs to one pattern's refinement, so declare it in a `constrain=` function that the series calls before each fit.
[How to keep a parameter fixed whatever the plan frees](hold.md) and [How to tie parameters together](tie.md) show the function.

## See also

- [How to check a series for path dependence](path.md) runs the chain both ways and refits a suspicious step on its own.
- [Sequential refinement from another program](../switching/series.md) maps GSAS-II's, TOPAS's and FullProf's sequential modes onto this route.
