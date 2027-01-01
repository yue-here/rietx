(guide-calibrate)=
# How to calibrate an instrument on a standard and reuse it

Refine a line-profile standard under `instrument_calibrate` with its certified cell held, save the instrument with `rietx.save_instrument_profile`, and load it with `rietx.load_instrument_profile` for each sample measured on the same setup.

A sample's peak width is the instrument's width combined with the sample's own.
Over angle, each sample term follows the same shape as an instrument term, so a fit to the sample alone cannot tell them apart.
A standard with little broadening of its own, such as NIST SRM 660c LaB₆, measures the instrument's half.
Its certificate gives a domain size of about 0.8 µm.
`rx.Structure.from_standard("SRM 660c")` builds the standard with its certified cell fixed, and holds the width of that size apart from the instrument's ([Certified standards](../reference/data.md#certified-standards)).
The result names that width in the finding [`STANDARD_WIDTH_HELD`](../reference/diagnostics-structures.md#standard_width_held).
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
H/L is half the receiving slit's height over the goniometer radius, so take it from the instrument's dimensions.
The slit here is 6 mm high on a 200 mm radius, which gives 3/200.
Do not enter the full height.
With 6/200 this standard gives a zero shift of 0.01346(53)° where the pattern was made with 0.02°, and no finding says so.

### Where the plan ties the two ratios

Where you do not know the slit's height, leave H/L at 0.
A slit of no height passes no signal, so rietx reads 0 as "not declared", and `instrument_calibrate` then ties H/L to S/L and refines one number.
GSAS-II's single `SH/L` is the same model.
On this standard the tied pair came back as 0.020223(99) each, half the sum of the 0.025 and 0.015 that made the data.
`StageResult.tied` records the tie. It stays for later fits until `Refinement.untie` removes it.
The `lines_axial` stage of `instrument_calibrate` and `lab_bragg_brentano` asks for the tie with `Stage.tie_axial_ratios="auto"`, and a stage of your own can ask the same way.
It makes no tie where you fixed, held or tied either ratio, or set H/L to refine or to a tighter bound than S/L.
The fitted instrument carries the tied value in H/L, and a new fit from that instrument reads it as a height you set.
Put H/L back to 0 to tie the pair again.

Declare the height when you can.
On calculated patterns the tie fitted better than H/L held at 0 wherever the true H/L was at least a third of S/L ([issue #1910](https://github.com/yue-here/rietx/issues/1910)).
With a much shorter slit the tied sum was 8 to 22 esd off, and no finding said so.

## Check the calibration before saving it

Read the calibration's diagnostics:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: check start"
:end-before: "# guide: check end"
```

<!-- output of examples/guides/calibrate.py -->
```text
info[HIGH_CORRELATION]: Correlated pair: instrument.zero_shift ~ instrument.geometry.sample_displacement (ρ=+0.993). Flagged in stages: zero_disp, profile_w, profile, lines_axial, biso, closing.
  at: instrument.zero_shift, instrument.geometry.sample_displacement
```

The zero shift and the specimen displacement still correlate with the cell held.
The zero shift refined to 0.01976(61)° against 0.02° in the instrument that made the data, and the displacement to −0.0006(14) mm against zero.
The profile keeps the zero shift and drops the displacement, and the sample fit refines a displacement of its own.

Do not save a calibration that reports [`RESOLUTION_NOT_POSITIVE`](../reference/diagnostics-refinement.md#resolution_not_positive).
It says U, V and W give a negative Gaussian width somewhere in the fitted range.
The model then clamps the width to a floor finer than any diffractometer, so a size or strain read against it is wrong.
It happens on a standard whose peaks are mostly Lorentzian, where the data cannot fix three Gaussian terms.
Fit such a standard again with U and V fixed at 0, their starting value, so that W is one constant Gaussian width:

<!-- api-doc: no-exec — the standard here does not need it -->
```python
calibration = rx.Refinement(lab6(), instrument)
calibration.hold(["phases.0.cell.*", "instrument.profile.u", "instrument.profile.v"])
calibration.fit(standard("first"), plan="instrument_calibrate")
```

On a laboratory scan of SRM 660c this clears the finding, and GoF goes from 1.80 to 1.83.
[`RESOLUTION_UNCONSTRAINED`](../reference/diagnostics-refinement.md#resolution_unconstrained) may then name W, because peaks this Lorentzian hardly measure a Gaussian width.
Where you know the instrument's U, V and W, you can hold those instead.
Do so where the peaks are mostly Gaussian, as on a neutron diffractometer.

## Save it and reuse it on a sample

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: reuse start"
:end-before: "# guide: reuse end"
```

<!-- output of examples/guides/calibrate.py -->
```text
first profile, first sample  size 300.0(23) Å  strain 0.001016(44)  Rwp 0.0460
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
second profile, first sample size 324.5(27) Å  strain 0.001053(44)  Rwp 0.0461
first profile, second sample size 281.1(21) Å  strain 0.000928(46)  Rwp 0.0465
```

Each crossed profile moves the size by eight to ten esd, and Rwp stays within 0.001 of the matched fit.
With the wider profile, the fit reports the same two `FLOOR_HIT` findings as the matched one, on the Gaussian size and strain the sample does not have.
With the narrower profile, the instrument width it misses appears as a Gaussian size of 1440(190) Å and a Gaussian strain, which the sample does not have.
Nothing in either fit says the profile is wrong.

Measure the standard again whenever the slits, optics, wavelength or detector change, and keep each profile with the setup it describes.

(calibrate-wavelength)=
## Calibrate the wavelength at a synchrotron or a reactor

A monochromator sets the wavelength there, so it is known only as well as someone measured it.
An error in it moves every cell you refine by the same fraction.
Give the instrument its wavelength as a number, and `instrument_calibrate` refines it against the standard's fixed cell.
Build it with `rx.Instrument.debye_scherrer(wavelength=...)` for X-rays.
At a reactor, use `rx.Instrument.constant_wavelength_neutron(wavelength=..., fwhm_deg=...)`, where `fwhm_deg` is the peak width you see in the pattern, in degrees.
The scan here is SRM 640c silicon on beamline 11-BM, from the repository's `tests/data/`:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: wavelength start"
:end-before: "# guide: wavelength end"
```

<!-- output of examples/guides/calibrate.py -->
```text
library standard  +30.6 ppm, esd 1.2  Rwp 0.0722
```

The wavelength lies 31 ppm above the one in the scan's header.
That is 0.0002 Å on a 5.43 Å cell.

The esd covers the counting noise and leaves out the peak-shape model.
Axial divergence makes the low-angle peaks lopsided, and the model of that asymmetry decides where each peak's true position lies.
The scan declares no slit height, so the plan refined the two axial ratios as one number. With H/L held at 0 the same fit gives 19 ppm.
XND, which models the asymmetry another way, finds +41 ppm on the same scan with an esd of 1 ppm.
So treat a wavelength from one 11-BM scan as good to a few tens of ppm, and compare it with the beamline's own history.
A neutron diffractometer's peaks are broader, and the esd alone can pass 100 ppm there, so read it before you use the value.

If the standard's cell is not fixed, the wavelength stays where you put it, and the result carries the warning [`WAVELENGTH_HELD`](../reference/diagnostics-refinement.md#wavelength_held).
The same holds for a standard mixed into a sample, whose cell is open, so calibrate on the standard alone.
A joint fit refines only the wavelengths you set to refine with `vary=True`.

You can change a stage's iteration limit or tolerance and the plan still makes this decision.
A plan whose stages free other parameters is your own, and it refines every wavelength it lists that you left open.

Save `beam.instrument` with `save_instrument_profile`, as above.
`load_instrument_profile` returns the calibrated wavelength fixed.

## Use a standard rietx does not list

`rx.capabilities().standards` lists the NIST standards rietx carries.
For any other, a cell and a space group are enough.
The same route suits a standard whose grains lie flat, such as the solid corundum plate SRM 1976, because no powder structure gives its intensities.
`rietx.schemas.structure.lebail_scaffold` builds a phase without atoms, and Pawley refines the intensities the atoms would have given:

```{literalinclude} ../../../examples/guides/calibrate.py
:language: python
:start-after: "# guide: own start"
:end-before: "# guide: own end"
```

<!-- output of examples/guides/calibrate.py -->
```text
own cell, Pawley  +31.3 ppm, esd 1.2  Rwp 0.0704
```

The plan trusts the cell because its three lattice parameters are fixed.
With a structure of your own, from a CIF or built by hand, fix its cell the same way and leave `mode` at its default.

The full script is `examples/guides/calibrate.py`.

## See also

- Tutorial 04, `examples/tutorials/04_peak_shape_and_microstructure.py`, compares the calibrated sample fit with one on a default instrument.
- A profile saved by an earlier release can carry a parameter whose range that release dropped. `load_instrument_profile(path, diagnostics=[])` restores it and reports the repair on that list.
- In the GUI, File › Export › `Instrument profile (JSON)…` writes the same file, and the Instrument dialog's `Load an instrument profile…` reads it.
