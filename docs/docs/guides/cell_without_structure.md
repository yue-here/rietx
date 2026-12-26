(guide-cell-without-structure)=
# How to refine a cell without a structure

Build a phase from the space group and the cell with `lebail_scaffold`, fit it with `mode="pawley"`, and refine the specimen displacement on a flat plate or the zero shift on a capillary.

You need the space group and a cell close enough that its calculated peaks fall on the observed ones.
[How to index an unknown cell](indexing.md) finds them for a phase you do not know.
A symbol with two origin settings, such as `F d -3 m`, gives the same peaks in both, so either serves here.

## Fit the peaks without atoms

The pattern is NIST's own scan of SRM 660c, a LaB₆ powder with a certified lattice parameter, on a laboratory diffractometer with Cu Kα radiation.

```{literalinclude} ../../../examples/guides/cell_without_structure.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/cell_without_structure.py -->
```text
a 4.1568460(99) Å  displacement -0.07622(79) mm  Rwp 0.0799
```

A Pawley fit refines each reflection's intensity, so the lattice parameters answer to the peak positions alone {cite}`pawley1981`.
`mode="lebail"` divides the observed intensity among the reflections instead, and its a here is 5 ppm higher, two esds.
It needs a cell and widths near the answer, so start with Pawley ([Le Bail against Pawley](../reference/le-bail.md#le-bail-against-pawley)).
`rietx.schemas.structure.lebail_scaffold` puts one placeholder atom in the phase, and neither mode uses it.

`position_plan` changes `pawley_default` in two ways.
It names the correction to the peak positions, which the next section chooses.
It also adds a stage for axial divergence, which gives the low-angle peaks a tail and pulls their apparent centres down.
Without that stage this fit's a is 96 ppm below the certificate.
If you know the receiving slit's height, set `instrument.geometry.axial_hl` to half of it over the goniometer radius, as [the calibration guide](calibrate.md#where-the-plan-ties-the-two-ratios) describes.

Look at the fit before you read the cell, with `fit.plot()`.
A peak with no reflection under it is an impurity or a sign of the wrong cell, and a reflection with no peak anywhere can mean a space group with too few absences.

## Choose between the zero shift and the displacement

The zero shift belongs to the diffractometer and moves every peak by one angle.
The displacement belongs to the specimen: a surface above or below the goniometer axis moves a peak in proportion to cos θ.
Over an ordinary range both look much like a change of cell.

```{literalinclude} ../../../examples/guides/cell_without_structure.py
:language: python
:start-after: "# guide: positions start"
:end-before: "# guide: positions end"
```

<!-- output of examples/guides/cell_without_structure.py -->
```text
displacement  a 4.1568460(99)    +5 ppm,  +2.0 esd  Rwp 0.0799
zero          a 4.157207(16)    +92 ppm, +24.1 esd  Rwp 0.0867
both          a 4.156683(43)    -35 ppm,  -3.4 esd  Rwp 0.0790
```

Use the displacement on a flat plate in reflection.
The surface's height changes with every mount, and an aligned goniometer's zero does not.
GSAS-II's laboratory tutorial and the FullProf manual say the same.
NIST aligned this goniometer independently and records a displacement of −0.0788 mm for the scan, which the fit finds to within 0.003 mm.
Set `instrument.zero_shift` to the value your last calibration gave.
Without one it stays at 0, and the report should say so.

Use the zero shift on a capillary or a transmission plate at a synchrotron, where the goniometer radius is long and the offset of the specimen is small.
Called by its name, `pawley_default` makes the same choice from the geometry the instrument states.

Do not refine both on a sample alone.
They vary with angle in much the same way, so a can drift with the pair.
Rwp does not choose either: here it is lowest for the pair, which is 35 ppm out.
On a pattern with no certified answer, compare them.
This is the fluorapatite of the GSAS-II tutorial:

```{literalinclude} ../../../examples/guides/cell_without_structure.py
:language: python
:start-after: "# guide: compare start"
:end-before: "# guide: compare end"
```

<!-- output of examples/guides/cell_without_structure.py -->
```text
displacement  a 9.373329(59) c 6.887083(56) Rwp 0.0769
zero          a 9.372404(69) c 6.886397(62) Rwp 0.0766
both          a 9.36873(70)  c 6.88368(52)  Rwp 0.0760
{'FLAT_DIRECTION'}
```

The two single corrections put a 99 ppm apart, about fifteen esds.
Refining both moves it by another 490 ppm and multiplies the esd by twelve.
The finding [`FLAT_DIRECTION`](../reference/diagnostics-refinement.md#flat_direction) says that the data do not separate the parameters.

## Mix in an internal standard

A certified powder mixed into the sample sits at the same height and is measured by the same goniometer.
Its cell is known, so its peaks measure both corrections and the sample's peaks are left to measure the sample.
Mix in a standard whose peaks fall between the sample's, and grind the two together.

This mixture of ZnO and SRM 660c LaB₆ is calculated, with a zero shift of 0.02° and a displacement of −0.08 mm together, so the true a is known to be 3.25 Å:

```{literalinclude} ../../../examples/guides/cell_without_structure.py
:language: python
:start-after: "# guide: standard start"
:end-before: "# guide: standard end"
```

<!-- output of examples/guides/cell_without_structure.py -->
```text
LaB6 cell free   displacement ZnO a 3.249850(24)   -46 ppm,  -6.2 esd
LaB6 cell free   zero         ZnO a 3.250524(30)  +161 ppm, +17.3 esd
LaB6 cell free   both         ZnO a 3.25017(26)    +51 ppm,  +0.6 esd
LaB6 cell fixed  displacement ZnO a 3.250008(16)    +2 ppm,  +0.5 esd
LaB6 cell fixed  zero         ZnO a 3.250116(21)   +36 ppm,  +5.4 esd
LaB6 cell fixed  both         ZnO a 3.250014(16)    +4 ppm,  +0.9 esd
```

Fix the standard's cell at its certificate, at the temperature of the scan, and refine both corrections.
With the cell fixed the pair is measured, and its esd is no larger than one correction gives alone.
With no standard, neither correction alone was right, and only the pair's large esd covered the truth.

The standard does not make up for a wrong wavelength, which scales both cells.
At a synchrotron, calibrate the wavelength first ([Calibrate the wavelength](calibrate.md#calibrate-the-wavelength-at-a-synchrotron-or-a-reactor)).

## Judge how far to trust the esd

The esd says how precisely the counts fix a within the model you chose.
It says nothing about whether the model is right {cite}`mccusker1999`.
On SRM 660c the esds are 2 to 10 ppm and the three choices of position correction span 126 ppm.
No multiple of the esd turns the one into the other.

Even the best of them is not at the certificate by its own esd.
The scan was taken at 20.85 °C, where NIST's own analysis of it gives 4.156780 Å, and the fit is 16 ppm above that, or seven esds.
The certificate's own uncertainty is 19 ppm.

So take the accuracy from outside the fit:

- with an internal standard, from the standard's certificate and the scatter between mounts
- with an external standard run on the same setup, from how far its refined cell lies from the certificate
- with neither, from how far a moves between the fits you could defend

Without a standard, change more than the position correction.
Leave out the lowest-angle peaks, where the asymmetry is largest, and fit without the axial stage.
This is the round robin's magnetite, on a flat plate:

```{literalinclude} ../../../examples/guides/cell_without_structure.py
:language: python
:start-after: "# guide: spread start"
:end-before: "# guide: spread end"
```

<!-- output of examples/guides/cell_without_structure.py -->
```text
displacement, 15-150°    a 8.39185(47)
zero shift               a 8.39205(59)
from 30° up              a 8.39354(38)
no axial divergence      a 8.39043(32)
spread 371 ppm
```

The two position corrections agree to 24 ppm, and the 2θ range and the asymmetry move a by 370 ppm.
Its esd is about 50 ppm.
Quote this cell as 8.392 Å with an accuracy of about 0.002 Å.
On SRM 660c, whose peaks are sharper, starting the fit at 35° moves a by only 5 ppm.

The findings `RESOLUTION_UNCONSTRAINED` and `RESOLUTION_NOT_POSITIVE` are about the instrument's widths.
They matter for a size or a strain.
On SRM 660c, holding U and V removes the second and leaves a unchanged.

A difference between two samples measured and refined in the same way is usually better known than either cell, because they share most of the error.
They do not share the displacement, so refine it for each.

## Report the cell

State these beside the lattice parameters:

- the space group, and that the cell comes from a Pawley fit
- the esd, how it was computed, and the accuracy you estimated
- the wavelength, because the cell scales with it
- the position correction refined, its value, and what was held
- the standard and its certified value, where you used one
- the temperature, or that it was not recorded, and the 2θ range

[How to quote lattice parameters with their esds](cell.md) writes the numbers and covers a cell from a Rietveld fit.

## See also

- [How to calibrate an instrument on a standard and reuse it](calibrate.md) measures the zero shift and the widths.
- [How to index an unknown cell](indexing.md) finds the cell and tests its space group.
