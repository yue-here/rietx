(guide-preferred-orientation)=
# How to correct for preferred orientation

Fit the pattern without freeing any Biso, read `FitReport.texture` for the axis, declare a `PreferredOrientation` on the phase, and refine its r before the atoms.

Plates and needles do not settle at random when a powder is packed.
The reflections whose planes lie along the packing are then too strong, and the others too weak.
Suspect it where the misfit follows the indices, such as every 00l too strong and every hk0 too weak {cite}`mccusker1999`.

## Find the reflections that are too strong

The pattern here is brucite, Mg(OH)₂, from the IUCr quantitative phase analysis round robin {cite}`madsen2001`.
Its crystals are plates.
`_round_robin.py` beside the script holds the published structures.
For your own phase, `rx.Structure.from_cif` reads a CIF, and its `phases[0]` takes the place of `brucite()`.
Leave `monochromator_two_theta` out where the beam has no monochromator.

```{literalinclude} ../../../examples/guides/preferred_orientation.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/preferred_orientation.py -->
```text
Rwp 0.557  detected True  axis None
(0, 0, 1)  r 0.65  explains 0.97  trails by 0.0
(2, 1, 0)  r 2.56  explains 0.94  trails by 3.8
(1, 0, 0)  r 1.95  explains 0.83  trails by 8.6
(2, 1, 1)  r 2.41  explains 0.78  trails by 9.9
(1, 1, 0)  r 2.09  explains 0.73  trails by 10.9
```

`detected` says that the peak heights go wrong the way a texture makes them.
Each candidate gives an axis, the March-Dollase coefficient r that fits it best, and the share of the height misfit it explains.
[The report's texture section](../reference/report.md#texture) defines each field.

```{image} ../figures/brucite-texture-light.png
:class: only-light
:alt: Two panels of the brucite pattern from 16 to 54 degrees. Left, the observed 001 peak is more than four times the calculated one. Right, with r refined, the two agree.
```

```{image} ../figures/brucite-texture-dark.png
:class: only-dark
:alt: Two panels of the brucite pattern from 16 to 54 degrees. Left, the observed 001 peak is more than four times the calculated one. Right, with r refined, the two agree.
```

Read the texture with a plan that frees no Biso, such as `mccusker_default`.
The Biso values change intensities too, and on this pattern they absorb the misfit.
After `mccusker_structural`, `detected` is False.

## Tell a texture from a wrong structure

A wrong atom also spoils the intensities, but its misfit does not depend on the angle to one axis.
The round robin's zincite pattern shows the difference when zinc is swapped for magnesium in the model:

```{literalinclude} ../../../examples/guides/preferred_orientation.py
:language: python
:start-after: "# guide: wrong start"
:end-before: "# guide: wrong end"
```

<!-- output of examples/guides/preferred_orientation.py -->
```text
detected False  the best axis explains 0.31
```

Where `detected` is False and Rwp is still poor, check the structure before you add a texture.
A texture with many terms can fit the errors of a wrong structure as well.
An order 8 harmonic texture, described below, lowers the magnesium model's Rwp from 0.163 to 0.123.
A second mount settles a doubt, because the texture changes with the mount and the structure does not.
Measuring the same specimen in reflection and in transmission does the same {cite}`itc-c`.

A few intensities that are wrong with no pattern in the indices suggest large grains.
No correction in the refinement repairs those {cite}`mccusker1999`.

## Choose the axis

Take the crystals' habit first.
A layered compound cleaves into plates parallel to its layers, so the axis is the normal of the layers, (0 0 1) for brucite.
A chain compound grows needles along the chain.
A microscope image shows the habit when the structure does not suggest one.
The habit is where to start and does not decide alone: some materials orient on planes that never appear as crystal faces {cite}`itc-c`.

The candidates above trail (0 0 1) by less than 10, where the evidence against an axis is not yet very strong.
The report therefore names no axis, and the plate habit picks (0 0 1).
Where several axes fit alike and no habit is known, the texture is real and its axis is not measured.
The round robin's zircon pattern is such a case, with six axes within 5 of the best one.
Correct with the axis the habit makes likely, say in the report that the data did not choose it, and do not discuss r.
When one axis leads by more than 10, `best_axis` names it.
A sintered corundum plate, NIST SRM 1976a, names (0 0 1) with r 0.49 and the next axis 16 behind.

Refine the closest candidates in turn:

```{literalinclude} ../../../examples/guides/preferred_orientation.py
:language: python
:start-after: "# guide: axes start"
:end-before: "# guide: axes end"
```

<!-- output of examples/guides/preferred_orientation.py -->
```text
(0, 0, 1)  r 0.7060(67) Rwp 0.169  Biso(Mg) 1.00(13)
(2, 1, 0)  r 2.041(44)  Rwp 0.175  Biso(Mg) 0.69(14)
(1, 0, 0)  r 1.676(86)  Rwp 0.218  Biso(Mg) 1.29(25)
None       r none       Rwp 0.272  Biso(Mg) 19.6(13)
```

`axis` takes the hkl of the planes whose normal is the axis.
In a hexagonal cell the needle direction [0 0 1] and the normal of (0 0 1) coincide.
In a monoclinic or triclinic cell they do not.

`texture_first` moves the plan's texture stage ahead of the atoms.
`mccusker_structural` frees the coordinates and Biso first, and by the time it reaches r the Biso has taken up the texture.
In that order this fit stops at r 0.96, Biso(Mg) 20 Å² and Rwp 0.268.
The finding [`BISO_UNUSUALLY_LARGE`](../reference/diagnostics-refinement.md#biso_unusually_large) reports a Biso that large.

## Read what r means for the mount

r = 1 is a random powder.
Where r is below 1, the reflections from planes normal to the axis are stronger than in a random powder, and above 1 they are weaker.
That holds in every geometry.
The factor on a reflection from those planes is r⁻³, so the brucite's r of 0.71 makes 00l about 2.8 times as strong as in a random powder, and an r of 1.13 makes it 0.7 times as strong.
The habit behind it depends on where the scattering vector points in the specimen: along the normal of a plate in reflection, in the plane of a plate in transmission, and across the axis of a capillary.

| Mount | Crystals | Axis | r |
|---|---|---|---|
| Flat plate, reflection | plates lying flat | plate normal | below 1 |
| Flat plate, reflection | needles lying flat | needle | above 1 |
| Flat plate, transmission | plates lying flat | plate normal | above 1 |
| Flat plate, transmission | needles lying flat | needle | below 1 |
| Capillary | needles along the capillary | needle | above 1 |
| Capillary | plates stacked along the capillary | plate normal | above 1 |

An r on the wrong side of 1 for the habit you know means the axis is wrong or the misfit has another cause.
Spinning a flat plate in its own plane does not remove a texture, and spinning a capillary almost does, except for long needles {cite}`mccusker1999`.

## Use spherical harmonics when one axis is not enough

March-Dollase describes crystals scattered around one direction.
A ribbon or a lath aligns along two.
`SphericalHarmonicTexture` describes any texture with a sum of terms, more of them at each higher even order:

```{literalinclude} ../../../examples/guides/preferred_orientation.py
:language: python
:start-after: "# guide: harmonics start"
:end-before: "# guide: harmonics end"
```

<!-- output of examples/guides/preferred_orientation.py -->
```text
order 2  Rwp 0.1833
    c2_0 1.044(37)
order 4  Rwp 0.1723
    c2_0 1.088(40)  c4_0 0.375(75)  c4_3 -0.069(46)
order 6  Rwp 0.1682
    c2_0 1.105(38)  c4_0 0.520(67)  c4_3 -0.011(50)  c6_0 0.246(54)  c6_3 -0.108(71)  c6_6 -0.002(40)
order 8  Rwp 0.1677
    c2_0 1.067(45)  c4_0 0.466(89)  c4_3 0.003(57)  c6_0 0.259(53)  c6_3 -0.029(80)  c6_6 -0.021(46)  c8_0 0.10(10)  c8_3 -0.07(10)  c8_6 0.029(65)
```

Raise the order until every term it adds is within two esds of zero, then go back one step.
Here that is order 6.
A stronger texture needs more: on the sintered corundum the order 8 term `c8_0` is still 3.5 esds from zero, and at order 2 both Biso values refine below zero.
A negative Biso is a sign of an order set too low.

In a hexagonal or tetragonal cell the terms ending in `_0` describe a texture around c alone.
All the others are within two esds of zero here, so one axis is enough and March-Dollase says the same with one parameter.
Where another term is clear of zero, one axis is not the whole texture.
Keep the harmonics then if they change the quantity you want by more than its esd.
Declare one of the two on a phase.
The finding [`TEXTURE_NOT_POSITIVE`](../reference/diagnostics-corrections.md#texture_not_positive) means the sum gives some direction a negative share of crystals, and that fit is not usable.

## Check what it does to a phase fraction

A phase's scale carries its fraction, so intensities that are wrong move the fraction.
Sample 2 of the round robin holds 36.26 wt % brucite by weighing:

```{literalinclude} ../../../examples/guides/preferred_orientation.py
:language: python
:start-after: "# guide: fractions start"
:end-before: "# guide: fractions end"
```

<!-- output of examples/guides/preferred_orientation.py -->
```text
no correction          brucite  46.5(18) wt %  Rwp 0.170
March-Dollase (0 0 1)  brucite 35.67(73) wt %  Rwp 0.133
March-Dollase (2 1 0)  brucite 32.57(54) wt %  Rwp 0.135
March-Dollase (1 0 0)  brucite 37.97(85) wt %  Rwp 0.149
harmonics, order 2     brucite 37.15(71) wt %  Rwp 0.134
harmonics, order 6     brucite 33.75(88) wt %  Rwp 0.132
weighed                brucite     36.26 wt %
```

Without the correction the fraction is 10 wt % too high.
With one, it moves by up to 5 wt % between texture models, and Rwp does not pick the best of them.
The esds of 0.5 to 0.9 wt % do not include that choice.
[The guide on weight fractions](qpa.md#correct-a-phase-whose-crystallites-lie-flat) fits the same scan with 16 background terms, and gets 49.9 wt % without the correction and 36.0 wt % with it.
Quote the fraction with the texture model you used, and give the spread between the models you could defend as its uncertainty.

## Prepare another specimen

The March-Dollase model is a crude description of a real packing, and removing the texture from the specimen is better than correcting for it {cite}`mccusker1999`.
Do that when the spread between texture models is wider than the answer you need, when the atoms' Biso values change with the model, or when a structure is to be published.

- Grind to 1 to 5 µm. This also cures large grains.
- Load the holder from the back or the side.
- Spray-dry the powder with a binder into small spheres.
- Put it in a spinning capillary, if the absorption allows.

{cite}`mccusker1999` and {cite}`itc-c` describe these.
Refine the new pattern with r free.
r near 1 on the axis you chose shows that the new mount worked.

## See also

- [Preferred orientation (March-Dollase)](../theory/corrections.md#preferred-orientation-march-dollase) and [spherical harmonics](../theory/corrections.md#preferred-orientation-spherical-harmonics) give the equations.
- [How to find the weight fraction of each phase in a mixture](qpa.md) covers the other corrections a fraction needs.
- [How to add a stage to a refinement plan](plan.md) covers changing a plan's stages.
