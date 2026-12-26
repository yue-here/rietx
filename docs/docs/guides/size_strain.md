(guide-size-strain)=
# How to measure crystallite size and microstrain

Calibrate the instrument's widths on a standard, refine the sample's four broadening terms against that fixed profile, and read `FitReport.microstructure` for the sizes, the strains and the limits where the data give no value.

## Calibrate the instrument first

A peak's width is the instrument's width combined with the sample's.
The two follow the same shapes over 2θ, so a fit to the sample alone cannot divide them.
Measure a line-profile standard on the same setup, with the same slits, optics, wavelength and detector.

The pattern here is a lithium manganese oxide cathode with a Li₄MgWO₆ second phase, measured at 0.1665 Å on beamline 28-ID-1 of NSLS-II with an SRM 660c LaB₆ standard.
`_width_samples.py` beside the script reads the files and holds the structures.

```{literalinclude} ../../../examples/guides/size_strain.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

On a laboratory diffractometer, build the instrument with `rx.Instrument.bragg_brentano` as [How to calibrate an instrument on a standard and reuse it](calibrate.md) shows.
That guide also covers the checks to make before you save the profile.
Without a standard you can fit the pattern, and you cannot report a size or a strain from it.
A profile from the instrument's supplier or beamline is a substitute only as far as [the last check](#check-the-profile-against-a-standard) shows.

## Refine the four terms

`sample_refine` leaves the instrument widths fixed and frees `lor_size`, `gauss_size`, `lor_strain` and `gauss_strain` for each phase.
Size broadening varies as 1/cos θ and strain broadening as tan θ.
Each has a Lorentzian and a Gaussian part.

```{literalinclude} ../../../examples/guides/size_strain.py
:language: python
:start-after: "# guide: sample start"
:end-before: "# guide: sample end"
```

<!-- output of examples/guides/size_strain.py -->
```text
DRX_33         lor_size      over 100 Å
DRX_33         gauss_size    over 131 Å
DRX_33         lor_strain    under 1.9e-02
DRX_33         gauss_strain  under 1.4e-02
K 0.9  size against strain -0.91  Rwp 0.0718
```

Hold a displacement parameter the pattern cannot measure.
This oxide puts four elements on one site, so the script holds every Biso at its published value.
Keep the Biso free where your structure supports it, because it changes no width.

## Read a size with its K

A size reading is the Scherrer relation with the constant `scherrer_k`, 0.9 here.
K changes with the crystallite's shape and with the measure of width, so state it beside the size.
Programs differ: for a Lorentzian peak FullProf's size from the integral breadth is not on the scale of rietx's size from the full width at half maximum ([Size and strain](../reference/derived.md#size-and-strain)).
The number is a coherent domain size, the length over which the lattice diffracts in phase.
A particle in a micrograph can hold many domains, so call it a crystallite or domain size.
Quote it to two figures at most, even where the esd is smaller, because K alone is uncertain by more.

A term within its uncertainty of zero prints as a 95 % limit, such as "over 100 Å", with no value.
Report the limit as it stands.
Where the Lorentzian term has a value and the Gaussian term of the same kind is a limit, the broadening is Lorentzian, so quote the Lorentzian value and add the limit.
[A width the data cannot tell from zero](../theory/microstructure.md#a-width-the-data-cannot-tell-from-zero) gives the rule.

## Decide between size and strain

All four terms of the oxide are limits, although its peaks are wider than the standard's.
The width is measured and its division between size and strain is not.
Refine each explanation alone to see the range:

```{literalinclude} ../../../examples/guides/size_strain.py
:language: python
:start-after: "# guide: alone start"
:end-before: "# guide: alone end"
```

<!-- output of examples/guides/size_strain.py -->
```text
only lor_size    362 ± 1.3e+02  Rwp 0.0734
only lor_strain  0.0046 ± 0.0015  Rwp 0.0720
```

Each looks like a measurement and depends on the other being zero.
Quote neither number alone.
What the pattern supports is a sentence such as "the broadening corresponds to a domain size of about 360 Å if it is all size, or a microstrain of about 5 × 10⁻³ if it is all strain".

Judge the pair with all four terms free, because the esd of each term then includes its trade with the others.
`RefinementResult.identifiability.top_correlations` lists the strongest pairs, and the Lorentzian size and strain here stand at −0.91.
A term held at zero gives the other a smaller esd and a wrong value ([Separating size from strain](../reference/derived.md#separating-size-from-strain)).

To separate the two, measure to a higher angle, where tan θ grows faster than 1/cos θ.
Outside evidence also helps: a micrograph that shows single crystals of 1 µm rules out a domain size of 360 Å.

## Look for a width that depends on direction

Plates, needles, stacking faults and strained layered crystals broaden some reflections more than others at the same angle.
`FitReport.strain` compares the directions, phase by phase.
A `delta_bic` above 10 is very strong evidence that the width depends on direction.
The second phase shows it, and a Stephens block then gives its strain one coefficient for each term its symmetry allows {cite}`stephens1999`:

```{literalinclude} ../../../examples/guides/size_strain.py
:language: python
:start-after: "# guide: direction start"
:end-before: "# guide: direction end"
```

<!-- output of examples/guides/size_strain.py -->
```text
broadest (2, 0, -1)  narrowest (2, 4, 2)  ratio 6.1  delta_bic 343
Rwp 0.0718 to 0.0687
s400 70000(65000)
s301 -37000(75000)
s220 14000(29000)
s202 -119000(86000)
s121 -5000(24000)
s103 44000(89000)
s040 1900(3100)
s022 -5000(22000)
s004 91000(76000)
```

The dependence on direction is certain and no coefficient is measured, since each is within two esds of zero.
Keep the block, because the peaks fit better with it.
Report which reflections are broadest, and leave the coefficients out.
The block describes strain.
Where the broad reflections share a stacking direction, a stacking-fault model may explain them better.
[Stephens anisotropic strain](../theory/microstructure.md#stephens-anisotropic-strain) gives the model and its limits.

## Check the profile against a standard

A width close to the instrument's own is the least certain, because a small error in the profile becomes a size or a strain.
Measure the standard again beside your samples and refine that second scan as if it were a sample, or mix the standard into the sample.
The scan you calibrated on cannot make this check, because the profile was fitted to it.
Build the standard for the check with `rx.Structure.from_standard(name, own_width=False)`, which leaves its broadening terms free.
What it reads beyond its certificate is the error to expect on every sample measured then.

Beamline 11-BM supplies an instrument file with each scan.
The one for these two scans was fitted to LaB₆ in February 2009, and the scans date from April 2011 and February 2014.
The first is CuCr₂O₄, and the second is SRM 660b LaB₆ mixed into cubic boron nitride:

```{literalinclude} ../../../examples/guides/size_strain.py
:language: python
:start-after: "# guide: check start"
:end-before: "# guide: check end"
```

<!-- output of examples/guides/size_strain.py -->
```text
CuCr2O4        lor_size      3.36e+04 ± 1.9e+04 Å
CuCr2O4        gauss_size    over 9097 Å
CuCr2O4        lor_strain    0.000197 ± 2.9e-05
CuCr2O4        gauss_strain  under 1.7e-04
LaB6           lor_size      3.21e+04 ± 8e+03 Å
LaB6           gauss_size    over 12379 Å
LaB6           lor_strain    0.000225 ± 1.2e-05
LaB6           gauss_strain  under 1.1e-04
cBN            lor_size      over 16030 Å
cBN            gauss_size    over 5064 Å
cBN            lor_strain    0.000651 ± 5.4e-05
cBN            gauss_strain  under 2.8e-04
```

The CuCr₂O₄ strain of 2.0(3) × 10⁻⁴ is seven esds from zero, and the LaB₆ standard reads the same strain with the same profile.
So that number may belong to the instrument.
Report it as a limit: a strain of no more than about 2.5 × 10⁻⁴.
The boron nitride reads 6.5(5) × 10⁻⁴, well above the standard beside it, so most of that is the sample's.

## Report the result

State these beside a size or a strain:

- the standard, and when it was measured on this setup
- the 2θ range and the wavelength
- the value with its esd, or the limit
- K for a size, and the definition for a strain (rietx's is the full width of the spread in d over d, Δd/d)
- whether size and strain were refined together, and their correlation
- any dependence on direction

## See also

- [Size and strain](../reference/derived.md#size-and-strain) defines every field of `PhaseMicrostructure`.
- [Microstructure](../theory/microstructure.md) gives the equations.
- [How to correct for preferred orientation](preferred_orientation.md) covers a habit that changes intensities.
