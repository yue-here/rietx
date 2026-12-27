(guide-qpa)=
# How to find the weight fraction of each phase in a mixture

Refine every phase in Rietveld mode, read `result.qpa.phases`, and check the minor phase's esd and correlations before you quote its fraction.

A Rietveld fit with more than one phase converts the phase scales into weight fractions by the Hill-Howard relation, W<sub>p</sub> ∝ S<sub>p</sub>·(ZMV)<sub>p</sub>, renormalised to sum to 1.
Nothing has to be switched on.

## Read the fractions

The NAC pattern that ships with rietx, measured at APS 11-BM, carries a CaF₂ impurity.
This refines both phases with `mccusker_structural`:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/qpa.py -->
```text
NAC    98.65 ± 0.12 wt%
CaF2    1.35 ± 0.12 wt%
```

The starting widths W and X and the six background terms suit this synchrotron pattern.
On a laboratory pattern leave the widths at their defaults.
Let [`auto_background`](check.md#size-the-background-from-the-diagnostics) choose the background, because one with too few terms leaves misfit that a minor phase can take up.

Each row is a `PhaseQuantity`, with the fraction, its esd, the refined scale and the Z·M and V it was computed from.
The esd is propagated through the covariance of all the scales.
With two phases the fractions sum to 1, so their esds are equal.

The fractions are of the crystalline phases in the model, and `result.qpa.crystalline_only` says so.
An amorphous component or a crystalline phase you did not model is shared out among the phases you did, so the fractions still sum to 1.
Report them as "wt % of the crystalline content".
A phase with no reflection in the fitted range has no fraction (`None`), and the others are relative to the phases seen in range ([QPA reference](../reference/qpa.md#a-phase-with-no-reflection-in-the-fitted-range)).

## Check the minor phase

A minor phase has few strong peaks, so read its diagnostics before you quote its fraction:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: why start"
:end-before: "# guide: why end"
```

<!-- output of examples/guides/qpa.py -->
```text
FLOOR_HIT | phases.1.atoms.Ca.biso refined to its floor (ρ=+0.197).
```

The Ca Biso of CaF₂ went to 0, which no real crystal has.
The data cannot fix the displacement parameters of a phase this weak, so hold them:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: hold start"
:end-before: "# guide: hold end"
```

<!-- output of examples/guides/qpa.py -->
```text
NAC    98.59 ± 0.07 wt%
CaF2    1.41 ± 0.07 wt%
```

The esd falls from 0.12 to 0.07 wt %, and `mccusker_default`, which frees no structural parameter, gives 1.38 wt % for CaF₂.
Rwp rose from 0.089 to 0.090 when the two Biso values were held.
A Biso on its floor lowered Rwp, so Rwp cannot choose between the two fits.
The fit reports the holds as `HOLD_BLOCKED_PLAN`, because the plan tried to free paths you held.
[How to keep a parameter fixed whatever the plan frees](hold.md) explains holds.

## Declare extinction only where the data can measure it

Extinction is opt-in, so the plan freed none here.
A phase declares it with `phase.extinction = 0.0`, and then the plan's extinction stage frees it.
Declared on the minor phase, it trades against the scale:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: extinction start"
:end-before: "# guide: extinction end"
```

<!-- output of examples/guides/qpa.py -->
```text
NAC    96.31 ± 3.74 wt%
CaF2    3.69 ± 3.74 wt%
HIGH_CORRELATION | Correlated pair: phases.1.scale ~ phases.1.extinction (ρ=+0.998). Flagged in stages: extinction, roughness.
```

With a few weak peaks, the extinction and the scale can scale the same intensities.
The fraction moves from 1.35 to 3.69 wt %, and its esd from 0.12 to 3.74 wt %.
Rwp falls from 0.089 to 0.083, so Rwp would choose the fit with the meaningless fraction.

## Check that the fraction has one answer

A weak phase's scale can also trade against its peak width: broadened far enough, its peaks become a hump the background can share.
`Refinement.profile_fraction` pins a width term at a series of values, refits everything else at each, and reports every fraction the data cannot tell from the best one:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: profile start"
:end-before: "# guide: profile end"
```

<!-- output of examples/guides/qpa.py -->
```text
admissible 1.55 to 1.62 wt%, fit admissible: False
NAC    98.40 ± 0.07 wt%
CaF2    1.60 ± 0.07 wt%
admissible 1.55 to 1.62 wt%, fit admissible: True
```

The plan never refined the strain width of CaF₂, so the fit kept it at 0.
Pinned at small widths and refitted, the pattern prefers 1.55 to 1.62 wt %, and the fit's own 1.41 wt % is outside that range.
`fit_admissible` is `False` when a pinned refit has a lower χ² than the fit by more than the cut.
Freeing that width moves the fraction to 1.60 wt % and lowers Rwp from 0.090 to 0.086.
The second profile then confirms it: the range is one stretch around the fit, so the fraction has one answer.
A point is admissible when its χ² is within {{ FRACTION_PROFILE_DCHI2 }} × χ²<sub>red</sub> × f² of the lowest χ² found, f being the Bérar-Lelann factor.
Every profile of a fit with an esd carries a `QPA_FRACTION_RANGE` info record, whose value is the farthest admissible fraction's distance from the fit's, in the esd's 95 % half-widths.

Read `fit_admissible` before you quote either number.

- When it is `True` and the info record's value is below 1, the profile confirms the esd.
- When it is `True` and the value is well above 1, the esd describes only the basin the fit stopped in.
  Quote the range.
- When it is `False`, quote neither the fraction nor the range.
  The pattern prefers a width the fit did not have, as here, or one many degrees broad that stands in for a missing piece of background.
  `profile.points` gives the width at each admissible point.
  At a width near the lines' own, free that width as above.
  At several degrees or more, give the background more terms or [declare the hump](hump.md), then fit and profile again.
  Until then the range is no guide: a 1 wt % phase can read as [tens of wt %](../reference/qpa.md#one-basin).

Without `axes=`, it uses the phase's width terms that were free in the last fit, and refuses if none was.

## Give each main phase a width of its own

The standard presets refine one set of peak widths for all the phases.
Each phase is a powder with its own crystallite size.
Under one shared width a phase with broader peaks than the rest reads low, a sharper one reads high, and no finding says so.
In a simulated mixture, 5 wt % of a phase with 32 nm crystallites among sharper phases read 2.0 wt %, and 5.0 wt % with a size of its own.

1. Choose the background with [`auto_background`](check.md#size-the-background-from-the-diagnostics).
2. Start from a preset: `ref.use_preset("mccusker_default")`.
3. Free the Lorentzian size of each phase that carries the pattern: `ref.set_vary(["phases.0.lor_size", "phases.1.lor_size"], True)`.
4. Fit with no plan named: `ref.fit(data)`.
   A named plan refuses a parameter that none of its stages frees.

These sizes hold a share of the instrument's width, and the fit warns with `INSTRUMENT_WIDTH_HELD` where every phase has one free.
Use them for the fractions, and never quote them as crystallite sizes.

Leave a minor phase's size fixed, or free it last and look at the width it reaches.
[A review of quantification by Rietveld refinement](https://doi.org/10.2138/rmg.2012.74.5) refines such a width "with extreme care" or keeps it fixed.
Freed over a background with too few terms, a phase that was not in the simulated specimen spread into a hump and read up to 73 wt %.

A width is one cause of a wrong fraction among several.
On a weighed mixture of calcite, gypsum and quartz, with 31.5 wt % of gypsum, a size for each phase moved the gypsum from 26.9 to 28.0 wt %.

## Correct a phase whose crystallites lie flat

Plates and needles do not settle at random when a powder is pressed into a holder.
Reflections from the plates' faces come out too strong and the others too weak, and the phase's fraction goes wrong with them.
Suspect it for mica, clay, hydroxides, carbonates and anything else that cleaves.

Sample 2 of the IUCr round robin on quantitative analysis holds corundum, zincite, fluorite and brucite, weighed at 21.27, 19.94, 22.53 and 36.26 wt %.
Brucite cleaves into plates parallel to (001).
This fits it without a correction:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: texture start"
:end-before: "# guide: texture end"
```

<!-- output of examples/guides/qpa.py -->
```text
corundum   17.6 ± 0.8 wt%   R_Bragg 0.096
zincite    15.2 ± 0.4 wt%   R_Bragg 0.060
fluorite   17.3 ± 0.6 wt%   R_Bragg 0.052
brucite    49.9 ± 0.9 wt%   R_Bragg 0.249
Mg Biso 19.8(14) Å²
```

Brucite comes out 14 wt % too high.
No warning says why, so look for three signs in one phase:

- its `r_bragg` is well above the other phases';
- the plot's difference curve is off at that phase's lines, high for some indices and low for others;
- a Biso is far from its usual 0.3 to 2 Å², because it absorbed the intensity error.

A wrong structure, or few large grains in the beam, leaves the same signs.
A fit that frees no Biso can tell them apart: after `mccusker_default` on this pattern, `FitReport.texture` detects an orientation in brucite and in no other phase.
[How to correct for preferred orientation](preferred_orientation.md) reads that table and chooses the axis.
The test is to declare the orientation along the axis the crystal's habit gives and see whether the signs go.
`axis` is an hkl: the plate's face, or the plane a needle stands upright on:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: march start"
:end-before: "# guide: march end"
```

<!-- output of examples/guides/qpa.py -->
```text
corundum   22.0 ± 0.3 wt%   R_Bragg 0.054
zincite    19.6 ± 0.2 wt%   R_Bragg 0.036
fluorite   22.4 ± 0.2 wt%   R_Bragg 0.027
brucite    36.0 ± 0.3 wt%   R_Bragg 0.062
March-Dollase r 0.6570(32)
```

Every fraction is now within 0.8 wt % of the weighed one.
On a flat plate in reflection, r below 1 means plates and r above 1 needles.
[Other mounts differ](preferred_orientation.md#read-what-r-means-for-the-mount).
Refined before the atoms, an r within a few esds of 1 says the pattern shows no orientation along that axis.

If `r_bragg` stays high while r is far from 1, suspect the structure, because r can also take up the error of a missing atom.

Refine r before the atoms, as here.
In a single `mccusker_structural` fit the Biso values are freed first and take up the intensity error, so r stops at 0.982(18) and brucite at 48.8 wt %.
Once r is refined, `mccusker_structural` can free the atoms too, and it gives brucite 37.4 wt %.

The correction describes one axis and a moderate effect.
When r is far from 1, mount the specimen again from the side or the back, or spin it in a capillary.
[Spherical harmonics](../reference/data.md#spherical-harmonics-texture) describe an orientation with no single axis.

## Correct for microabsorption

A strongly absorbing coarse phase hides the inside of its own particles, so its fraction comes out low.
The Brindley correction needs a particle radius for every phase, which the pattern cannot give: measure it, for example from a micrograph.
Set `Phase.particle_radius_um` on every phase before the fit:

```{literalinclude} ../../../examples/guides/qpa.py
:language: python
:start-after: "# guide: brindley start"
:end-before: "# guide: brindley end"
```

<!-- output of examples/guides/qpa.py -->
```text
NAC   µR 0.0021  98.59 -> 98.58 wt%
CaF2  µR 0.0014  1.41 -> 1.42 wt%
```

The radii here are assumed, to show the call.
At 0.414 Å both phases absorb so little that the correction moves each fraction by about 0.001 wt %, which shows only as the last printed digit rounding the other way.
With Cu Kα and an iron-bearing phase the effect is far larger.
In sample 4 of the round robin, corundum, magnetite and zircon weighed at 50.46, 19.64 and 29.90 wt % [come out at about 75, 5 and 21 wt %](../reference/qpa.md#the-brindley-regime), and no diagnostic names the cause.
Brindley's correction does not rescue such a specimen.
Grind it finer, or measure it at a wavelength the heavy phase absorbs less, such as Co Kα for an iron-bearing one or Mo Kα.

The corrected fraction is reported beside the uncorrected one, and the esd belongs to the uncorrected one: the radii's uncertainty is not statistical.
Above µR = {{ BRINDLEY_MU_R_FENCE }} the correction is outside the regime Brindley derived it for, and `BRINDLEY_OUTSIDE_REGIME` names the phases.

## Write the table

`Refinement.write_qpa_table` writes the fractions to a CSV with the crystalline-only caveat in it.
A joint fit reports the fractions for each of its patterns on `PatternResult.qpa`, and a series per pattern on `SeriesEntry.qpa`.

## See also

- [How to quote a parameter that ended on its bound](interval.md) gives an interval for a Biso on its floor.
- [Intensity corrections](../theory/corrections.md) gives the Hill-Howard and Brindley equations.
