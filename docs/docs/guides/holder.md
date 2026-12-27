(guide-holder)=
# How to fit a peak from the sample holder

Append a `PeakComponent` to `Instrument.extra_components` with bounds around the line, and free `instrument.extra_components.*` in a stage after the scale and background.

A sharp peak that no phase in the model explains can come from the sample holder, a mount, a window or an unidentified impurity.
If it sits on empty background, leave its region out of the fit, as [How to limit the fit range or leave out a region](range.md) shows.
Declare it when it overlaps a reflection of the sample, so the channels under it stay in the fit.
GSAS-II calls this a background peak, and TOPAS an `xo_Is` peaks phase.

## Declare the peak

Give the line's position, a starting area and width, and a range for each:

```python
import rietx as rx

instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.extra_components = [rx.PeakComponent(
    label="steel holder 110",
    center=rx.Parameter(value=44.6, min=44.4, max=44.9, unit="deg"),
    area=rx.Parameter(value=10.0, min=0.0, unit="counts*deg"),
    fwhm=rx.Parameter(value=0.1, min=0.02, max=0.4, unit="deg"))]
assert instrument.extra_components[0].center.vary is None
```

`center` is the line's 2θ for Kα1, and `area` its integrated intensity in counts·degrees.
`center` and `fwhm` need a finite `min` and `max`, because rietx evaluates the peak only over a window those bounds set.
A wide bound makes a wide window, so give the range you believe.
`eta`, the Lorentzian fraction of the pseudo-Voigt, defaults to 0.5 and refines between 0 and 1.
`label` is free text, shown in the fit's messages and never part of a parameter's name.

The parameters are named `instrument.extra_components.0.center`, `.area`, `.fwhm` and `.eta`, numbered by the peak's place in the list.
All four are left to the plan (`vary=None`), and a declared peak with zero area changes nothing.

The holder diffracts the same Kα2 the sample does, so rietx places an image of the line at each emission line by default.
Set `all_lines=False` for a line that is not diffraction, such as fluorescence or a detector artefact.

`center` is the 2θ where the line appears in the pattern.
No zero shift, specimen displacement or transparency is applied to it, because the holder sits at its own height and has its own errors.
Do not read a d-spacing from it.

## Free it after the scale and background

`mccusker_structural` frees declared peaks in its `extra_components` stage, after the zero shift or the specimen displacement, the cell and the peak widths.
No other preset frees them, so with another plan add a stage for `instrument.extra_components.*` after the scale and background, as [How to add a stage to a refinement plan](plan.md) shows.
A free peak turned on before the general level is set takes intensity from whatever lies nearest.

No plan or suggestion ever adds a peak.
A free area lowers Rwp on any pattern, so a peak in a fit is one somebody declared.
If an agent's fit carries one, ask what evidence it had for the line.

Under Le Bail and Pawley a declared peak stays free.
Its curve is subtracted before the reflection intensities are shared out, so the phases are not handed the holder's counts.

## Compare ignoring, excluding and declaring

No pattern that rietx ships has a holder line, so this guide adds one to the fluorapatite scan.
`examples/guides/_holder_line.py` makes the 110 line of a ferritic steel at 44.65° 2θ, with area 60 counts·degrees, FWHM 0.12° and its Kα2 image, and adds Poisson noise to the counts.
The line overlaps fluorapatite's (400) reflection at 44.57°.

The script fits the pattern three ways and compares each with the fit to the pattern before the line was added:

```{literalinclude} ../../../examples/guides/holder.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/holder.py -->
```text
ignored   largest move 1.84 esd, phases.0.atoms.O7.x
excluded  largest move 0.24 esd, phases.0.atoms.O7.x
declared  largest move 0.21 esd, phases.0.atoms.O7.x
```

Ignored, the steel line pulls the x coordinate of O7 1.8 esd.
Excluding 44.3-45.1° removes the line and fluorapatite's (400) with it, and every esd grows by at most 4 %.
This pattern has hundreds of other reflections, so losing one changes little.
Declare the line when the reflection under it matters more, such as the strongest line of a minor phase.

The declared line comes back close to the one that was made:

```{literalinclude} ../../../examples/guides/holder.py
:language: python
:start-after: "# guide: line start"
:end-before: "# guide: line end"
```

<!-- output of examples/guides/holder.py -->
```text
center 44.6507(79)
area   67.5(63)
fwhm   0.122(26)
```

Each lies within 1.5 esd of the value it was made with.

A line on the side of a much stronger reflection can have two answers, and the start decides between them.
There, fit twice, with `center` started a tenth of a degree to each side, and keep the fit with the lower Rwp.
If the two areas differ by more than their esds, quote neither.

## Read what the fit reports

The fit reports [`EXTRA_PEAK_ON_REFLECTION`](../reference/diagnostics-corrections.md#extra_peak_on_reflection) when a declared peak ends within {{ LAYER0_MATCH_TOL_DEG }}° of a reflection the model predicts:

```{literalinclude} ../../../examples/guides/holder.py
:language: python
:start-after: "# guide: diagnostic start"
:end-before: "# guide: diagnostic end"
```

<!-- output of examples/guides/holder.py -->
```text
info[EXTRA_PEAK_ON_REFLECTION]: Declared peak 'steel holder 110' sits 0.040 deg from a position this model already predicts.
  at: instrument.extra_components.0.center, instrument.extra_components.0.area
  help: If the component stands in for a misfitting reflection, fix the phase's scale, profile and preferred orientation instead.
```

Here the reflection is the Kα2 image of (400) at 44.69°.
The two peaks share the counts between them, and nothing in the data says how.
That is expected for a holder line on a sample peak.
If you declared the peak to cover a reflection the model misfits, fix the model instead.

A declared peak's positions also join the reflection ticks, under the key `"(extra)"` of `result.ticks`.
The report shows where a line is ignored, and that declaring it removes the misfit:

```{literalinclude} ../../../examples/guides/holder.py
:language: python
:start-after: "# guide: residual start"
:end-before: "# guide: residual end"
```

<!-- output of examples/guides/holder.py -->
```text
ignored   worst region 44.4-45.0°, 12% of χ²
  44.66° +17σ, nearest reflection fluorapatite [4, 0, 0] at 44.69°
declared  worst region 31.5-32.5°, 10% of χ²
```

With the line ignored, its place is the worst region of the pattern, and `FitReport.residual_peaks` lists it 17 esds above the calculated curve.
The nearest reflection is the Kα2 image of (400), 0.03° away.
Lying near a reflection does not mean that the reflection explains the peak.
Declaring the line removes both.

## Check a peak the data may not have

Declare the same peak on the pattern without the steel line:

```{literalinclude} ../../../examples/guides/holder.py
:language: python
:start-after: "# guide: absent start"
:end-before: "# guide: absent end"
```

<!-- output of examples/guides/holder.py -->
```text
area 7.7(99)
warning[BOUND_HIT]: instrument.extra_components.0.center stopped on an upper limit of 44.9, and the fit would take it higher.
  at: instrument.extra_components.0.center
  help: If you know the limit holds, keep it and look for what drives the value there: a tie, a correlated parameter or a wrong model. If it was a guess or a default, widen it and refit. If the data show nothing there, remove the component.
warning[BOUND_HIT]: instrument.extra_components.0.fwhm stopped on an upper limit of 0.4, and the fit would take it higher.
  at: instrument.extra_components.0.fwhm
  help: If you know the limit holds, keep it and look for what drives the value there: a tie, a correlated parameter or a wrong model. If it was a guess or a default, widen it and refit. If the data show nothing there, remove the component.
warning[BOUND_HIT]: instrument.extra_components.0.eta stopped on an upper limit of 1, and the fit would take it higher.
  at: instrument.extra_components.0.eta
  help: If you know the limit holds, keep it and look for what drives the value there: a tie, a correlated parameter or a wrong model. If it was a guess or a default, widen it and refit. If the data show nothing there, remove the component.
```

The area is less than one esd from zero, and the centre, width and Lorentzian fraction end on their bounds.
The steel line on the other pattern refined inside its bounds, with an area eleven esds from zero.
Of the choices `BOUND_HIT` gives, the last one fits: there is no line to find, so remove the peak.

A peak declared over empty background refines to zero area.
Declared at 60.1° on this pattern, it reports [`FLOOR_HIT`](../reference/diagnostics-refinement.md#floor_hit) on the area.
At zero area nothing fixes the centre, so the centre and its esd are not measurements.

`result.identifiability.extra_peak_absorption` gives, for each structural parameter, the fraction of its effect on the pattern that the declared peaks could reproduce.
No threshold is applied to it.

The full script is `examples/guides/holder.py`.

## See also

- [How to fit a sample holder's lines from its cell](holder_cell.md) places every line of a known holder crystal from one lattice parameter and one height.
- [How to add a hump to the background](hump.md) declares a broad feature, such as a container's amorphous halo, on the same list.
- `save_instrument_profile` leaves declared peaks out, holder lines included, so declare the line again on each sample's instrument. [How to calibrate an instrument on a standard and reuse it](calibrate.md) covers the profile.
- In a series, `carry=["*"]` passes the peak's refined values from each pattern to the next, and its area and centre come back as trajectories. [How to fit a temperature series](series.md) has the details.
