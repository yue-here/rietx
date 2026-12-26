(guide-check)=
# How to check a pattern before fitting

Plot the pattern and choose the range from the plot, call `rietx.diagnose` on it, then draw it under your model's reflection ticks.

No step needs a fit, and none changes the pattern.

## Plot the pattern and choose the range

`data.plot()` draws the counts against 2θ, and `data.plot(y_scale="log")` shows a weak tail better.
Look at both ends of the scan.
Counts that fall away and stay low are a beamstop's shadow, or angles the detector did not reach.
A rise near the direct beam is air scatter.
Leave both out of the fit, as [How to limit the fit range or leave out a region](range.md) shows.
Also look for a gap, a spike or a broad hump that the numbers below should then explain.

## Read the pattern diagnostics

`diagnose` measures the pattern with no model.
Pass the wavelength, so it can screen for a Kβ or tungsten Lα line.
This runs on the GSAS-II tutorial fluorapatite pattern that ships with rietx:

```{literalinclude} ../../../examples/guides/check.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/check.py -->
```text
PatternDiagnostics of 5753 points, 15–130.04° 2θ
  checked on every pattern
    steps_per_fwhm:       4.65
    n_peaks_measured:     76
    contamination:        none
    signal_to_background: 146
  matters on some instruments
    dead_channels:        not checked (no measured σ)
    coverage_plateau:     not checked (no measured σ)
    coverage_regions:     not checked (no measured σ)
    air_scatter_gain:     0.745
    amorphous_hump_score: 0.162
  rietx's own measurements
    baseline_lambda:      10000
    noise_sigma_median:   12.0
    peak_fraction:        0.524
    n_peaks:              97
    peak_density_per_deg: 0.843
```

The rows fall under three headings.
Read the first group on every pattern.
The second group matters on some instruments and specimens: a detector with dead cells, a bank of detectors, air scatter at low angle, or an amorphous hump.
In it, `coverage_plateau` and `coverage_regions` describe the σ your file gives, and they ask for no action, because the fit weights each point by its own σ.
The third holds numbers rietx measures for its own use, such as the baseline stiffness it chose.
A row reads `none` when its check ran and found nothing, and `not checked` when the check could not run.

Every field is measured over the whole range of the pattern it is given.
Where you trimmed the scan, pass the trimmed pattern, `data.crop(lo, hi)`.

Read these four rows in this order:

1. `steps_per_fwhm` is how many 2θ steps span the top of a typical peak.
   The IUCr guidelines ask for five to ten {cite}`mccusker1999`.
   This pattern has 4.65, so the integrated intensities are slightly under-sampled, and the fit reports `PATTERN_UNDERSAMPLED`.
   Only a new measurement at a finer step fixes it.
2. `contamination` lists Kβ or tungsten Lα lines, each at a fixed ratio to its parent reflection.
   Without a wavelength the row reads `not checked`.
   A synchrotron wavelength reads the same, because it has no anode lines, unless it lies within 0.01 Å of an anode's Kα₁.
   At 0.70 Å the check runs as it would for a molybdenum tube (0.7093 Å), and any line it lists there is false.
3. `dead_channels` names runs of channels that count almost nothing with a tiny σ.
   Such a channel can carry thousands of times the weight of a live one, and it drags the background down to meet it.
   Exclude it as [How to limit the fit range or leave out a region](range.md) shows.
   The check needs the file to give a σ for each point.
   This pattern gives none, so the row reads `not checked (no measured σ)`.
4. `air_scatter_gain` measures the low-angle rise from air scatter.
   Above 0.3, `auto_background` adds a 1/2θ term to the background.

## Check the starting cell against the peaks

`PatternData.plot` with `model=` draws one row of reflection ticks per phase under the data, at the positions the model gives now:

```{literalinclude} ../../../examples/guides/check.py
:language: python
:start-after: "# guide: ticks start"
:end-before: "# guide: ticks end"
```

Each tick should sit under a peak.
A cell 1 % too large puts every fluorapatite tick about 0.3° to the left of its peak between 25° and 40°.
An offset that is the same at every angle points to a zero shift.
On a flat plate a specimen displacement gives about the same offset below about 50° 2θ, and falls away only at high angle.
An offset that grows with angle comes from the cell or the wavelength, which peak positions alone cannot tell apart.
A peak with no tick is an impurity, or a phase you have not declared.

The plot also draws the model's background at its starting values, as a dashed line.
Between the peaks it should run through the observed counts.
This model keeps the default background, which is zero everywhere, so none is drawn.
`model=` needs the linear intensity axis, and refuses any other `y_scale`.

## Size the background from the diagnostics

`auto_background` reads two of the diagnostics and sizes a background model to the pattern.
It returns the model with the scores it chose on:

```{literalinclude} ../../../examples/guides/check.py
:language: python
:start-after: "# guide: background start"
:end-before: "# guide: background end"
```

<!-- output of examples/guides/check.py -->
```text
BackgroundPSpline with 41 coefficients
knot step 3°: hump score 0.162, trigger 0.05
air-scatter term True: gain 0.745, trigger 0.3
```

It sets the knots 3° apart because `amorphous_hump_score` is above its trigger, and 8° apart otherwise.
It adds the air-scatter term because `air_scatter_gain` is above its trigger.
When you will fit a narrower range, pass `two_theta_limits`, so the knots stay inside it.
Assign `choice.background` to `Instrument.background`.

The full script is `examples/guides/check.py`.

## See also

- [How to limit the fit range or leave out a region](range.md) acts on what this check finds.
- [Pattern diagnostics](../reference/pattern-diagnostics.md) gives every field and the measurements behind them.
