(guide-calibrate)=
# How to calibrate an instrument on a standard and reuse it

Refine a line-profile standard under `instrument_calibrate` with its certified cell held, save the instrument with `rietx.save_instrument_profile`, and load it with `rietx.load_instrument_profile` for each sample measured on the same setup.

A sample's peak width is the instrument's width combined with the sample's own.
Over angle, each sample term follows the same shape as an instrument term, so a fit to the sample alone cannot tell them apart.
A standard with little broadening of its own, such as NIST SRM 660c LaB₆, measures the instrument's half.
Its certificate gives a domain size of about 0.8 µm.
`rx.Structure.from_standard("SRM 660c")` builds the standard with its certified cell fixed, and holds the width of that size apart from the instrument's ([Certified standards](../reference/data.md#certified-standards)).
A standard you build by hand carries no width of its own, so `instrument_calibrate` counts its broadening as the instrument's.
A Lorentzian size read against that profile then comes out too large, by about 4 % at 300 Å and 14 % at 1000 Å.
[The instrument ⊕ sample width split](../theory/profiles.md#the-instrument--sample-width-split) gives the equations.
Tutorial 04 walks through the same steps one cell at a time.

## Calibrate on the standard

No pattern that rietx ships pairs a standard with a sample from the same diffractometer, so this guide uses synthetic patterns.
`examples/guides/_calibration_pair.py` computes a LaB₆ standard and a CeO₂ sample on two Cu Kα setups and adds Poisson noise.
The sample has a crystallite size of 300 Å and a microstrain of 1.0 × 10⁻³, both Lorentzian.
The synthetic standard has no broadening of its own, so the script builds its LaB₆ by hand.

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/calibrate.py -->
```text
u 0.00399(17)
v -0.00293(25)
w 0.002957(83)
x 0.01483(37)
y 0.02018(88)
```

Each width term lies within one esd of the instrument that made the data.

Hold the cell at the certificate's value.
With the cell fixed, the peak positions measure the zero shift and the specimen displacement, which a free cell would absorb.
`instrument_calibrate` frees one group a stage: the scale and background, the zero shift and displacement, with the wavelength where the instrument leaves it open, the width term W, the other four width terms, the emission-line weights and the axial-divergence ratio S/L, and the Biso.
[Plan presets](../reference/plans.md#instrument_calibrate) draws its stages.
It then ends with the closing stage, which other presets leave off ([The closing stage](../reference/refinement.md#the-closing-stage)), because every fit that loads the calibrated profile inherits its error.

`instrument_calibrate` refines one of the two axial-divergence ratios, S/L, and holds the other, H/L, at the value you set.
The two are interchangeable in the Finger-Cox-Jephcoat profile: swapping their values gives the same pattern to the last bit.
Refined together on this standard, they came back as S/L 0.01542(87) and H/L 0.02476(78), the pattern's 0.025 and 0.015 exchanged.
The exchanged pair gives the same pattern, so nothing in the data chose this order, and no finding names the pair.
H/L is the receiving slit's height over the goniometer radius, 3 mm over 200 mm here, so take it from the instrument's dimensions.
Left at 0, it gives a model with one axial ratio.

## Check the calibration before saving it

Read the calibration's diagnostics:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: check start"
:end-before: "# guide: check end"
```

<!-- output of examples/guides/calibrate.py -->
```text
warning[HIGH_CORRELATION]: Correlated pair: instrument.zero_shift ~ instrument.geometry.sample_displacement (ρ=+0.993). Flagged in stages: zero_disp, profile_w, profile, lines_axial, biso, closing.
  at: instrument.zero_shift, instrument.geometry.sample_displacement
  help: Fix one of the two at a known value, or free them in separate stages.
info[HOLD_BLOCKED_PLAN]: 1 held parameter was matched by the turn_on glob of stages 'closing', 'zero_disp' and stayed fixed: instrument.source.lines.0.wavelength.
  at: instrument.source.lines.0.wavelength
  help: If you meant the plan to refine them, call unhold() on one held with hold(), or set the vary of one the model fixes (vary=False) to None or True.
```

The zero shift and the specimen displacement still correlate with the cell held.
The zero shift refined to 0.01976(61)° against 0.02° in the instrument that made the data, and the displacement to −0.0006(14) mm against zero.
The profile keeps the zero shift and drops the displacement, and the sample fit refines a displacement of its own.

The second finding needs no action on an X-ray tube.
Naming the anode, as `radiation="CuKa"` does, fixes the wavelength at the emission line, which is a physical constant.

Do not save a calibration that reports [`RESOLUTION_NOT_POSITIVE`](../reference/diagnostics-refinement.md#resolution_not_positive).
It says U, V and W give a negative Gaussian width somewhere in the fitted range.
The model then clamps the width to a floor finer than any diffractometer, so a size or strain read against it is wrong.

## Save it and reuse it on a sample

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: reuse start"
:end-before: "# guide: reuse end"
```

<!-- output of examples/guides/calibrate.py -->
```text
first profile, first sample  size 300.7(23) Å  strain 0.001016(44)  Rwp 0.0460
```

The size and strain each lie within one esd of the values the sample was made with.

`save_instrument_profile` writes the instrument as JSON and leaves out what belongs to one specimen: the background, the specimen displacement and transparency, surface roughness, absorption, and any declared humps or peaks.
Give the loaded instrument a background of its own, and declare a holder line again if the sample needs one, as [How to fit a peak from the sample holder](holder.md) shows.

`load_instrument_profile` returns the calibration fixed, so no plan refines the zero shift or the instrument widths again.
It leaves the specimen displacement and transparency to the plan, because they belong to each sample.
`sample_refine` frees the sample's scale, background, displacement, cell, the four sample-broadening terms and Biso, and leaves the zero shift and instrument widths alone.
The script asks for the closing stage on these fits too, because their size and strain are numbers to quote.
Where the model declares them, it also frees anisotropic strain and surface roughness ([Plan presets](../reference/plans.md) draws each stage).
Do not free the instrument widths on the sample, because the sample's own terms would then trade against them again.

`result.microstructure` reads the broadening terms as a crystallite size and a microstrain.
The size is a coherent domain size, read with the Scherrer constant `scherrer_k` the result carries.
[Reading a width as a size](../theory/microstructure.md#reading-a-width-as-a-size) gives the conversion.

## Use a profile only on the setup that measured it

The widths belong to the slits, optics and wavelength the standard was measured with.
The second setup in `_calibration_pair.py` has twice the first's W and X.
Calibrate on its standard, then use each profile on the other setup's sample:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: mismatch start"
:end-before: "# guide: mismatch end"
```

<!-- output of examples/guides/calibrate.py -->
```text
second profile, first sample size 325.3(27) Å  strain 0.001053(44)  Rwp 0.0461
first profile, second sample size 281.8(21) Å  strain 0.000928(46)  Rwp 0.0465
```

Each crossed profile moves the size by eight to ten esd, and Rwp stays within 0.001 of the matched fit.
With the wider profile, the fit reports the same two `FLOOR_HIT` findings as the matched one, on the Gaussian size and strain the sample does not have.
With the narrower profile, the instrument width it misses appears as a Gaussian size of 1440(200) Å and a Gaussian strain, which the sample does not have.
Nothing in either fit says the profile is wrong.

Measure the standard again whenever the slits, optics, wavelength or detector change, and keep each profile with the setup it describes.

(calibrate-wavelength)=
## Calibrate the wavelength at a synchrotron or a reactor

A monochromator sets the wavelength there, so it is known only as well as someone measured it.
An error in it moves every cell you refine by the same fraction.
Give the instrument its wavelength as a number, and `instrument_calibrate` refines it against the standard's fixed cell.
The scan here is SRM 640c silicon on beamline 11-BM, from the repository's `tests/data/`:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: wavelength start"
:end-before: "# guide: wavelength end"
```

<!-- output of examples/guides/calibrate.py -->
```text
library standard  +19.0 ppm, esd 1.5  Rwp 0.0710
```

The wavelength lies 19 ppm above the one in the scan's header.
That is 0.0001 Å on a 5.43 Å cell.

The esd covers the counting noise and leaves out the peak-shape model.
Axial divergence makes the low-angle peaks lopsided, and the model of that asymmetry decides where each peak's true position lies.
XND, which models the asymmetry another way, finds +41 ppm on the same scan with an esd of 1 ppm.
So treat a wavelength from one scan as good to a few tens of ppm, and compare it with the beamline's own history.

If the standard's cell is not fixed, the wavelength stays where you put it, and the result carries the warning [`WAVELENGTH_HELD`](../reference/diagnostics-refinement.md#wavelength_held).

Save `beam.instrument` with `save_instrument_profile`, as above.
`load_instrument_profile` returns the calibrated wavelength fixed.

## Use a standard rietx does not list

`rx.capabilities().standards` lists the NIST standards rietx carries.
For any other, a cell and a space group are enough.
`rietx.schemas.structure.lebail_scaffold` builds a phase without atoms, and Pawley refines the intensities the atoms would have given:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: own start"
:end-before: "# guide: own end"
```

<!-- output of examples/guides/calibrate.py -->
```text
own cell, Pawley  +19.5 ppm, esd 1.4  Rwp 0.0692
```

The plan trusts the cell because its three lattice parameters are fixed.
With a structure of your own, from a CIF or built by hand, fix its cell the same way and leave `mode` at its default.

The full script is `examples/guides/calibrate.py`.

## See also

- Tutorial 04, `examples/tutorials/04_peak_shape_and_microstructure.py`, compares the calibrated sample fit with one on a default instrument.
- A profile saved by an earlier release can carry a parameter whose range that release dropped. `load_instrument_profile(path, diagnostics=[])` restores it and reports the repair on that list.
- In the GUI, File › Export › `Instrument profile (JSON)…` writes the same file, and the Instrument dialog's `Load an instrument profile…` reads it.
