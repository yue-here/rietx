(guide-cell)=
# How to quote lattice parameters with their esds

Read each lattice parameter's row with `RefinementResult.parameter`, the volume from `RefinementResult.cell_volumes`, and write each as value(esd) with `rx.format_su`.

The esd measures how precisely the pattern fixes a parameter within the model you fitted.
How close the cell is to the true one depends on the wavelength and the position corrections you declared, which the esd does not include.

## Read the cell and its volume

This runs `mccusker_structural` on the fluorapatite pattern that ships with rietx, a hexagonal cell:

```{literalinclude} ../../../examples/guides/cell.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/cell.py -->
```text
phases.0.cell.a  9.372323(76)  free True
phases.0.cell.b  9.372323(76)  free False
phases.0.cell.c  6.886330(77)  free True
V = 523.857(11) Å³
```

In a hexagonal cell b is tied to a, so its row has `vary` set to `False` and carries a's esd.
The angles are fixed by symmetry, so they have no rows in the result and no esds to quote.
`rx.format_su` gives the esd two significant figures and rounds the value to match.

The volume's esd is propagated through the full covariance of the cell parameters, so the correlation between a and c is included.
`CellVolume.stderr_diagonal` is the same esd with that correlation left out, 0.010 Å³ here.
Quote `stderr`.

## Quote the esd as it is

`result.statistics.esd_inflation` is the factor already applied to every esd:

```{literalinclude} ../../../examples/guides/cell.py
:language: python
:start-after: "# guide: inflation start"
:end-before: "# guide: inflation end"
```

<!-- output of examples/guides/cell.py -->
```text
Bérar-Lelann factor 2.21
```

Neighbouring points of a step scan have correlated residuals, so they carry less independent information than their number suggests.
The Bérar-Lelann factor widens the esds to account for it.
The esds above already include it, so do not multiply them by it, or by the goodness of fit, again.
GSAS's esds do not include it, so compare them with `stderr_uncorrected`, the same esd without the factor.
[Esds and intervals](../theory/esds.md#esds-and-the-bérar-lelann-inflation) gives the formula.

## Check what the esd leaves out

A lattice parameter scales with the wavelength you declare.
rietx's Cu Kα₁ is 1.5405929 Å, and the GSAS tutorial this pattern comes from declares 1.5405 Å, 60 ppm shorter.
Refining again with only the tutorial's wavelengths:

```{literalinclude} ../../../examples/guides/cell.py
:language: python
:start-after: "# guide: wavelength start"
:end-before: "# guide: wavelength end"
```

<!-- output of examples/guides/cell.py -->
```text
a with rietx's Cu Ka      9.372323(76)
a with the tutorial's     9.371703(74)
difference 66 ppm, 8.2 esd
```

A 60 ppm change in the declared wavelength moves a by 8.2 esd, and the esd itself hardly changes.
The esd leaves out the choice of peak-position correction too.
On a flat plate the zero shift and the specimen displacement move the peaks almost alike, so a fit can refine one of them.
On a Bragg-Brentano instrument `mccusker_structural` refines the displacement and holds the zero shift.
This fits the pattern again with the zero shift instead:

```{literalinclude} ../../../examples/guides/cell.py
:language: python
:start-after: "# guide: zero start"
:end-before: "# guide: zero end"
```

<!-- output of examples/guides/cell.py -->
```text
displacement  a 9.371703(74)  Rwp 0.0955
zero shift    a 9.370341(82)  Rwp 0.0948
```

The choice moves a by 17 esd, and the zero shift has the lower Rwp here, so Rwp is no guide to it.
GSAS's own refinement of this pattern, at the tutorial's wavelengths, gives a = 9.371724(36) Å, 2 ppm above the fit with the displacement.
GSAS's file refines the displacement too, so that agreement does not say which choice is right.
Make it from the instrument.
Each specimen sits at its own height, and an aligned goniometer keeps its zero.
If a standard has given you the zero shift, fix it at that value and refine the displacement.

To quote an accurate cell, state the wavelength you used.
On a laboratory instrument, measure a certified standard such as NIST SRM 660c LaB₆ on the same setup, and compare its refined cell with the certificate before you trust a sample's.
Expect it to miss by more than its esd.
On SRM 660c the recipe on this page gives a cell 100 ppm short, 21 esds.
Most of that is the axial divergence, which the recipe leaves at 0.
With S/L and H/L stated as 0.025, the cell is 23 ppm short.
That miss is the accuracy of your setup and model, so quote it beside a sample's esd.
To reduce it, [calibrate on the standard with its cell held](calibrate.md) and refine the sample with `sample_refine`.
At a synchrotron, use the wavelength the beamline calibrated for your run.
A neutron diffractometer needs the same care, and Rwp may not show the difference.
On one published neutron pattern (COD 4001054), refining S/L with H/L tied to it moved b and c by 0.02 Å while Rwp stayed at 0.054.
They then agreed with the published values within 2.0 and 1.3 of the published esds, and a ended 6.9 of them too long.

## See also

- [How to quote a parameter that ended on its bound](interval.md) gives an interval for a row the esd cannot describe.
- [About correlations and esds](../concepts/correlations.md) explains why a parameter's esd depends on what else is free.
