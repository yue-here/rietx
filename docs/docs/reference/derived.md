# Derived quantities

This page gives the quantities a fit computes from its refined parameters: interatomic distances, angles and torsion angles, each phase's cell volume, each phase's crystallite size and microstrain in physical units, the summed intensity of each overlapping group of a Pawley fit, and that fit's background curve, each with its esd.

All are fields of the `RefinementResult` a fit returns.
[The refinement result](result.md) gives the rest of the result.
Each esd is propagated through the parameter covariance, as [Esds of derived quantities](../theory/esds.md#esds-of-derived-quantities) derives in equation {eq}`est-derived`.
[About correlations and esds](../concepts/correlations.md#derived-quantities) explains why the whole covariance matters.

## Bonding geometry

The IUCr guidelines rank the distances and angles above every R value.
The two most important criteria for judging a refinement are the profile fit and the chemical sense of the structure {cite}`mccusker1999`.
`RefinementResult.geometry` is a `GeometryTable` that carries the distances, angles and torsion angles.

| Field | Is | Reads as |
|---|---|---|
| `GeometryTable.distances` | one `GeometryDistance` per neighbour | every asymmetric-unit atom's whole environment, so the rows naming an atom count its coordination number and a bond between two sites is listed twice, once from each end |
| `GeometryTable.bonds`, `GeometryTable.contacts` | the two halves of that list | split by `GeometryDistance.bonded` |
| `GeometryTable.angles` | one `GeometryAngle` per pair of bonded neighbours | at every vertex, over that vertex's complete bonded environment; a contact is never an arm |
| `GeometryTable.torsions` | one `GeometryTorsion` per chain A–B–C–D of three bonds | each torsion once, never again read from its other end; `None` on a table written before the field existed, an empty list where the listing ran and found none |
| `GeometryTable.bond_slack` | the slack added to the covalent-radius sum, in Å | 0.4 Å |
| `GeometryTable.contact_max` | the listing radius for non-bonded contacts, in Å; bonds are found past it | 3.5 Å |
| `GeometryTable.notes` | where coverage stopped | empty means nothing was bounded |

A pair is bonded when its distance is at most the sum of the two covalent radii plus `GeometryTable.bond_slack`.
A pair of two metals is always a contact, because a radius criterion is no evidence of a metal-metal bond.
Past the slack a pair is still listed, as a contact, out to `GeometryTable.contact_max`.
The guidelines ask for both kinds: "interatomic distances (both bonding and nonbonding) should be reasonable" {cite}`mccusker1999`.
The slack and the search radius are conventions rather than physical constants, and the table records the values it used.

Five limits write a note at fit close.
Each atom keeps its 24 nearest contacts, and a note counts the contacts the cap dropped.
Each atom keeps 36 torsions about the bonds it starts, and a note counts the torsions that cap dropped.
A chain with a straight bond angle has no torsion, and a note counts those chains.
At fit close a phase with more than 200 asymmetric-unit atoms is not searched, and a note names it; `rietx.geometry_table` lifts that cap.
A phase has room for 4 800 bonds, 55 200 angles and 2 764 800 chains to search for torsions, which is what 24 bonds on each of 200 atoms make.
A listing that needs more is left out, and a note that says "too many to list" counts it.
Where the bonds need more, each atom keeps its 24 nearest.
Where the neighbours alone outnumber the chains, the phase is not searched and lists nothing.
An exported CIF repeats these notes in `_geom_special_details`.

Read such a note as a question about the cell.
No structure rietx is tested on comes near those numbers.
A cell typed in nanometres does, because it packs 1000 times the atoms into each cubic ångström.

A row's value is `GeometryDistance.distance` in ångströms, or `GeometryAngle.angle` in degrees.
Each row names its atoms twice.
The first naming uses the labels the structure carries: `GeometryDistance.atom_1` and `GeometryDistance.atom_2`, or `GeometryAngle.atom_1`, `GeometryAngle.atom_2` and `GeometryAngle.atom_3` with the vertex in the middle.
The second uses indices into `Phase.atoms`: `GeometryDistance.atom_index_1`, `GeometryDistance.atom_index_2`, `GeometryAngle.atom_index_1`, `GeometryAngle.atom_index_2` and `GeometryAngle.atom_index_3`.
`GeometryDistance.phase_index` and `GeometryAngle.phase_index` say which phase, in a multi-phase fit.

`GeometryDistance.symmetry_2` is the CIF `n_klm` code of the image the second atom sits at.
It resolves against the operation list the exported CIF writes beside it.
The code holds a lattice shift of −4 to +4 along each axis, and an image that needs a larger one carries `None`.
The distance and its esd are unaffected.
`GeometryDistance.symmetry_1` is always `.`, the published position.
So is `GeometryAngle.symmetry_2`, the vertex, while `GeometryAngle.symmetry_1` and `GeometryAngle.symmetry_3` code the two arms.

### Torsion angles

A `GeometryTorsion` is the torsion angle of a chain A–B–C–D whose three links are bonds of the table.
`GeometryTorsion.angle` is in degrees, in the range (−180°, 180°], so an anti chain reads 180 and never −180.
Its sign is Klyne and Prelog's, the one the CIF dictionary states for `_geom_torsion`: looking along B → C, the angle is positive when the bond B–A turns clockwise, by less than 180°, to eclipse C–D {cite}`klyne1960`.
Equation {eq}`par-torsion-restraint` gives the angle.
`GeometryTorsion.atom_1`, `GeometryTorsion.atom_2`, `GeometryTorsion.atom_3` and `GeometryTorsion.atom_4` are the labels in chain order.
`GeometryTorsion.atom_index_1`, `GeometryTorsion.atom_index_2`, `GeometryTorsion.atom_index_3` and `GeometryTorsion.atom_index_4` are the indices into `Phase.atoms`.
`GeometryTorsion.phase_index` says which phase.
`GeometryTorsion.symmetry_1`, `GeometryTorsion.symmetry_3` and `GeometryTorsion.symmetry_4` code the images of A, C and D as a distance's codes do.
B sits at its published position in the table, so its `GeometryTorsion.symmetry_2` is `.`.
The esds, `GeometryTorsion.stderr` and `GeometryTorsion.stderr_diagonal`, follow the distances' conventions.
Their partials are analytic, so a torsion at exactly 180° has a finite esd.

Torsions are listed about each asymmetric-unit atom B in turn, over its bonds B–C nearest first, then A and D nearest first.
The 36 kept about one atom are every chain a molecule of atoms with at most four bonds has, so a molecular structure is listed whole.
A densely bonded inorganic phase reaches the cap: in LaB₆ the La has 24 bonded B and 4 374 chains.
The cap changes which rows are listed, never an esd.

### Asking for particular rows

`Refinement.geometry()` returns the same table.
`Refinement.geometry(request)` returns only the rows a `GeometryRequest` names, so a torsion past the cap, a contact past the listing radius, or a torsion over atoms that are not bonded can be measured too.
A plain dictionary with the same fields is accepted in place of the object.

| Field | Is |
|---|---|
| `GeometryRequest.distances` | pairs of atoms |
| `GeometryRequest.angles` | triples of atoms, the vertex in the middle |
| `GeometryRequest.torsions` | chains of four atoms |
| `GeometryRequest.phase_index` | which phase the labels name; 0 by default |

Each atom is its label, such as `"C1"`, or its label and a CIF symmetry code, such as `("C1", "2_655")`.
An atom given by its label alone sits at the image nearest the atom it is measured from.
That is the previous atom of a distance or a torsion, and the vertex for an angle's two arms.
The first atom of a distance or a torsion, and an angle's vertex, sit at their published positions unless a code says otherwise.
Each row in the answer names the image it used, so the codes it prints reproduce it.
A torsion whose chain has a straight bond angle has none, and the answer's notes say so.
An unknown label, or a code that is not of the form `n_klm`, raises.

<!-- api-doc: no-exec — it needs a refinement of a structure with these labels that has run -->
```python
got = ref.geometry({"torsions": [["C2", "C3", "C4", "C5"]],
                    "distances": [["O1", ("N2", "2_555")]]})
got.torsions[0].angle, got.torsions[0].stderr
```

The answer has esds while the last fit's covariance is still live, which is from the end of `Refinement.fit` or `Refinement.run_stage` to the next edit.
The esds come from the covariance the fit's parameter esds were read off, with the Bérar-Lelann factor already in it, so a row the table lists carries the same numbers in both.
After a checkout to a fitted node, the covariance is computed again at the node's values.
With no live fit, before one or after an edit, the values are the current model's and every esd is `None`.
The verb returns `None` in Le Bail and Pawley mode, as the result does.

A distance prints on one line, such as `Ca1–O5  2.3898(50) Å  5_565` from the fluorapatite tutorial fit.

Geometry is computed for a Rietveld fit only.
In Le Bail and Pawley mode `RefinementResult.geometry` is `None`, because the dummy atom those modes require is not a structure to measure.
For the same reason a phase that states a cell and no atoms has no rows beside Rietveld phases, and a note names it.
The table is computed when the fit closes.
The covariance it needs comes from the final Jacobian, and the Jacobian is not stored.

### Without a fit

`rietx.geometry_table` returns the same table for a `Structure` or a single `Phase`, with no refinement, pattern or instrument.
Its search and its assembly are the fit's, so it equals `Refinement.geometry()` before a fit, row for row, and every esd is `None`.
The one difference is a phase of more than `MAX_ASYM_ATOMS` asymmetric-unit atoms: the census searches it, and `Refinement.geometry()` keeps the cap and says so in a note.
`coordinates=` replaces the stored fractional coordinates: an array of shape (atoms, 3) for a one-phase structure, or one entry per phase, `None` keeping that phase's own.
The coordinates follow the order of `Phase.atoms`, and the structure itself is not changed.
A search loop that moves atoms calls it in place of contact code of its own.
Every image is first brought next to the atom it is measured from, so a contact across a cell face is found from an atom on either side of it.

```python
import rietx as rx
from rietx.examples import examples_dir

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
table = rx.geometry_table(structure)
xyz = [[a.x.value, a.y.value, a.z.value] for a in structure.phases[0].atoms]
xyz[0][2] += 0.01
moved = rx.geometry_table(structure, coordinates=xyz)
```

The limits are the table's, and each writes a note where it applies.
The search time grows a little slower than the square of the atom count.
Measured on structures expanded to a P 1 supercell, the call took 1-2 s for 220-250 atoms, 3.5-4 s for 384 atoms and 6-8 s for 576 atoms, on an Apple M4 laptop under other load (2026-12-11).
A search loop that calls it on every trial move pays that each time, so it suits a check on a candidate rather than an inner cost term.
The orbit of each atom is decided at the coordinates given, so an atom moved off a special position has its whole orbit.
Before measuring, it does to the model what a fit does first.
A space group that fixes an angle the cell disagrees with is refused, as a fit refuses it.
The cell takes the ties its space-group setting imposes, such as b = a, and a site within a few 10⁻⁴ of a special position is moved onto it, with a note saying so.
Occupancy is read once, at that step.
A site whose occupancy marks it as one half of a split pair is left where it is, and the note gives both readings.
Its two halves are then listed at whatever distance they sit, and as a bond when that is within the radii.
A half-occupied O atom 3·10⁻⁴ off a mirror lists its own image 0.004 Å away as bonded.
Coordinates handed in are merged in the same way.

### Esds of distances and angles

`GeometryDistance.stderr` is propagated through the whole parameter covariance.
The guidelines require the whole correlation matrix, and not only its diagonal, in the esd of any derived quantity {cite}`mccusker1999`.
`GeometryDistance.stderr_diagonal` is the same propagation with the correlations between refined parameters set to zero.
It is the number a reader combining the printed parameter esds in quadrature would get.
It is reported so the difference can be seen, and it is never the answer.
`GeometryAngle.stderr` and `GeometryAngle.stderr_diagonal` are the same pair for an angle, in degrees.

```{image} ../figures/geometry-esd-light.png
:class: only-light
:alt: Diagonal-only esd divided by the full-covariance esd for each NAC distance, scattered from 0.86 to 1.41 on both sides of a dotted line at one
```

```{image} ../figures/geometry-esd-dark.png
:class: only-dark
:alt: Diagonal-only esd divided by the full-covariance esd for each NAC distance, scattered from 0.86 to 1.41 on both sides of a dotted line at one
```

Dropping the correlations is not a conservative approximation.
The figure shows the 88 distances of an 11-BM NAC refinement under `mccusker_structural` (Rwp 0.0819), each as its diagonal-only esd over its full one.
The ratio runs from 0.86 to 1.41, on both sides of one.
So the diagonal-only number is sometimes too small and sometimes 40 % too large, and nothing in the row says which.

The spread appears only once the coordinates refine.
Under a plan that frees the cell and nothing structural, a cubic phase's distances depend on one free parameter.
The quadratic form then has one term, and the two esds agree to the last digit.
The guideline is about correlation between coordinates, so a table quoted from a profile-only refinement shows no difference.

### Absent esds

An esd is `None` when it cannot be measured.
That is an absence, and it never means σ = 0.
Four routes lead there, for a torsion as for a distance:

- The result has no covariance behind it.
  Any evaluate-only pass, a replay of a history node included, has distances and no esds at all.
- Nothing free reaches the row.
- Symmetry fixes the value, as for a fluorite Ca–F distance with the cell held, or a rutile O–Ti–O angle, which stays at exactly 90° however the one free coordinate moves.
  The variance then reaches zero by cancelling terms, and a variance below {{ VARIANCE_CANCELLATION_FLOOR }} of the sum of those terms counts as zero.
  A rigid body's template fixes a distance or a torsion inside it the same way, and so does an inversion centre for a torsion A–B–B′–A′ across it.
- The angle is within {{ ANGLE_LINEARISATION_LIMIT_DEG }}° of 0° or 180°.
  Such an angle is a stationary point, where the linear propagation of {eq}`est-derived` does not hold.

The distance or angle itself is exact in all four cases.
Only its uncertainty is withheld.

## Cell volume

`RefinementResult.cell_volumes` holds one `CellVolume` per phase, in every mode, because a Le Bail cell is refined as surely as a Rietveld one.
`CellVolume.phase_index` names the phase and `CellVolume.volume` is in Å³.
`CellVolume.stderr` goes through the covariance of the six cell entries, so a tie such as b = a and a correlation between a and c both reach it.
On a cubic cell it is exactly 3a²σ(a).
`CellVolume.stderr_diagonal` is the diagonal-only number, as for a distance.
The four absences of a distance's esd apply unchanged.
The refinement CIF writes the volume with this esd.
`RefinementResult.cell_volumes` is `None` on a result that did not come from a fit.

(pawley-background)=
## Overlapping reflections of a Pawley fit

A Pawley fit refines one intensity per reflection.
Where reflections overlap, the data fix their summed intensity better than how it divides among them.
`RefinementResult.overlap_groups` lists every group of reflections whose neighbours lie within half a peak width of each other, one `OverlapGroup` each.

| Field | Holds |
|---|---|
| `OverlapGroup.hkl` | the reflections, one `[h, k, l]` each, or `[h, k, l, m]` for a satellite |
| `OverlapGroup.phase_index` | which phase each belongs to, paired by index |
| `OverlapGroup.intensity` | their summed intensity |
| `OverlapGroup.stderr` | the esd of that sum, or `None` where the data do not determine it |

The esd of the sum goes through the whole covariance.
The members are negatively correlated, so their own esds added in quadrature overstate it.
Whether a member's own intensity is good enough is for you to judge from its esd, in `ReflectionState.stderr`.
A sum over two phases belongs to neither phase alone.

Reflections whose d-spacings agree in every cell of the space group, such as cubic (3 3 3) and (5 1 1), are refined as one intensity.
They are in `ReflectionState.merged_groups`, and in this list only where another reflection lies beside them.

The list is empty where no reflections overlap, and `None` outside a Pawley fit.
A joint fit has one list per pattern, on `PatternResult.overlap_groups`.

## The background of a Pawley fit

In a Pawley fit every reflection's intensity is free and bounded at zero.
Where reflections crowd, their summed tails can stand in for part of the background.
The background then falls while the high-angle intensities grow, and Rwp hardly moves.
`RefinementResult.y_background_esd` shows how firmly the data fix the curve: the esd of `RefinementResult.y_background` at each channel, in counts.
It is equation {eq}`est-background`, from the data rows alone and marginal over every other free parameter, the intensities included.
[The background curve of a Pawley fit](../theory/esds.md#the-background-curve-of-a-pawley-fit) derives it.
In the GUI it is [the band of the Background graph](#pawley-band).

Read it against the observed intensity over the high-angle end of the range, where reflections crowd most:

<!-- api-doc: no-exec — it needs a Pawley fit that has run -->
```python
import numpy as np

tt, y_obs = np.asarray(result.two_theta), np.asarray(result.y_obs)
end = tt >= tt[-1] - 0.1 * (tt[-1] - tt[0])
esd = np.array([np.nan if e is None else e for e in result.y_background_esd])
print(f"{100 * np.nanmean(esd[end] / y_obs[end]):.1f} % of the observed intensity")
```

Measured over the last tenth of the range (`docs/wp/2368-probe/field_check.py`), it reads:

| Fits | Chebyshev background | P-spline background |
|---|---|---|
| 75 simulated crowded fits whose background fell 11-1160 % | 11 to 11 700 % | 160 to 8 300 % |
| seven real standards, healthy | 1.4 to 4.9 % | 3.3 to 17 % |
| three real overlapped patterns | 4.5 to 19 % | 18 to 65 % |

A large reading says the curve is not fixed by the data, and the high-angle intensities with it.
On a P-spline background the reading leaves the smoothness penalty out, so it is larger than the spread of a refit, which keeps the penalty.
No threshold separates a healthy reading from a fallen one, so the field carries no verdict and the printed result does not mention it.

A small reading does not say that the curve is right.
Two failures pass it.

- A background fixed in the wrong place. On GSAS-II's PbSO₄ lab X-ray tutorial pattern every Pawley background ends 16-17 % below the one two Rietveld codes agree on, at a reading of 4.5-6.3 % with a Chebyshev background and 18 % with a P-spline, within the range of healthy fits.
  Drawn, the Pawley curve runs under the minima between peaks.
- A background too stiff to follow the data. The esd measures the freedom the curve was given.
  A P-spline on a simulated fluorapatite pattern that is not crowded ended 26-28 % low.

An element is `None` where a direction the data do not fix reaches that channel, because such a channel's esd is undetermined, never small.
The whole field is `None` outside a Pawley fit, on a joint fit, where no free parameter reaches the background, and where no covariance was computed.

(pawley-penalty)=
### Keeping the background up

`pawley_intensity_penalty` finds the background under a penalty on the size of the intensities, and then holds it {cite}`wright2004`:

<!-- api-doc: no-exec — it needs a crowded pattern and its model -->
```python
result = ref.fit(data, mode="pawley", plan="pawley_default", pawley_intensity_penalty=w)
```

The plan runs three times from the same start.
The first fit has no penalty and sets its scale.
The second has the penalty of equation {eq}`fm-pawley-penalty` and finds the background.
The third holds that background, drops the penalty and gives the result.
The call therefore takes about three times as long.
A declared hump is part of the background curve and is held with it.
Your own refine settings come back afterwards.

| Field | Holds |
|---|---|
| `PawleyIntensityPenalty.weight` | the weight you gave |
| `PawleyIntensityPenalty.chi2_free` | the first fit's sum of squared weighted residuals, which the weight multiplies |
| `PawleyIntensityPenalty.held` | the background parameters the third fit held |
| `PawleyIntensityPenalty.intensity_sum_free` | the first fit's sum of squared intensities, the other half of the scale; at 0 there was nothing to scale by and no penalty acted |
| `PawleyIntensityPenalty.free_status`, `PawleyIntensityPenalty.penalised_status` | how the first and the second fit ended |

`RefinementResult.pawley_intensity_penalty` holds this record, a `PawleyIntensityPenalty`, and is `None` on every other fit.
The history shows the third fit alone, after a step that sets the background and a step that holds it.
`refine`, `Project.fit` and a series' `fit` take the argument too, and a joint fit does not.
A mode other than `"pawley"` (a Rietveld fit holding a Pawley phase included), a negative or non-finite weight, and a fit that refines no background raise `ValueError` before any work.

The weight is yours to choose, and no rule for it exists.
Too small a weight leaves the background low, and too large a one lifts it above the data's own minima.
The scale comes from the first fit, whose own intensities are too large where its background fell far, so one weight acts more weakly there.
Draw the result, as [the check above](#the-background-of-a-pawley-fit) says.
Measured at 0.3, over the last tenth of the range and against a Rietveld fit's background of the same form (`docs/wp/2368-probe/`):

| Pattern | Background without the penalty | With it |
|---|---|---|
| WO₃, Cu Kα to 150°, crowded, 10 Chebyshev terms | 283 % below | 47 % below |
| acridine, 0.70 Å, crowded, 10 Chebyshev terms and a hump | 2.1 % below | 2.6 % below |
| PbSO₄, X-ray, three backgrounds | 17-19 % below | 17-18 % below |
| PbSO₄, neutron, three backgrounds | 2.4-4.4 % below | 1.5-3.7 % below |
| Ba₂FeSbSe₅, 13 Chebyshev terms | 4.6 % below | 3.0 % below |
| Ba₂FeSbSe₅, 6 Chebyshev terms | 1.2 % below | 2.0 % above |
| Ba₂FeSbSe₅, P-spline | 0.4 % above | 4.7 % above |
| ZrP₂O₇ with Si and Al₂O₃, 8 counts a point | the same | 1.2 % above |
| seven real standards, two backgrounds each | 14 % below to 4.2 % above | within 0.6 points of that |

The result's esds take the held background as exact, and `y_background_esd` is `None` because nothing free reaches the curve.
An intensity's esd therefore leaves out the error of the background under it.
Over 50 noise seeds of each of four simulated crowded patterns at a weight of 0.3 (`docs/wp/2368-probe/penalty_api.py`):

| Overlap-group sums over the last 3°, share within two esds of the truth | No penalty | Penalty | True background held |
|---|---|---|---|
| organic, peaks 5 times the background | 100 % | 97 % | 100 % |
| the same, 50 times | 100 % | 44 % | 100 % |
| lead iodide hybrid, 5 times | 100 % | 96 % | 100 % |
| the same, 50 times | 100 % | 84 % | 100 % |

Lower in the pattern the shares were 87 to 99 % with the penalty, against 96 to 100 % with the true background held.
The fit without the penalty has the larger esds, which do cover the truth.
Quote those beside an intensity of this fit: on the half of the sums that both fits grouped alike, every one then lay within one such esd of the truth.
Wright {cite}`wright2004` likewise reports the weight matrix without the penalty.
The intensities themselves came closer to the truth on all 200 patterns and were still too high.
The net intensity of the last 3° was 119 to 517 % above the truth in the median, against 141 to 2663 % without the penalty.
Without the penalty the error sits at that end.
Over ten seeds of each pattern, fitted to 32°, the median net intensity below 20° was within 5 % of the truth, so leaving out the intensities at the end is another remedy.
The cell's errors stayed near those with the true background held: 0.65 to 1.26 esd (root mean square), against 0.64 to 1.22.

(pawley-band)=
### Its band in the GUI

On a Pawley fit the shaded band of the [Background graph](gui-guide.md#the-background) is this esd, times the number chosen at `Band`.
On every other fit the band also counts a P-spline's stiffness as evidence.
Around a background that has sunk under crowded peaks, such a band stays narrow, because the stiffness still holds the sunken curve steady.
Where an element is `None` the band has a gap.

Only a finished fit measures it, and the project does not store it.
There is no band after a changed value, a hold, a new fit range or a cancelled fit, and none in a reopened project or at a step reopened from the History tab.
Until the next Refine draws it, the graph's title line says `No band yet`.
A term held but not yet applied takes the band away too, and releasing the term brings it back.
A window that only watches draws none.

## Size and strain

A refined profile width is a number of degrees, and a number of degrees does not transfer between instruments.
The same 0.09° of 1/cosθ broadening is a coherent domain of about 410 Å on Mo Kα and about 880 Å on Cu Kα.
`RefinementResult.microstructure` holds one `PhaseMicrostructure` per phase, in phase order.
Each reads the four sample-broadening coefficients as the two quantities behind them.
[Reading a width as a size](../theory/microstructure.md#reading-a-width-as-a-size) and [Reading a width as a strain](../theory/microstructure.md#reading-a-width-as-a-strain) state the two conversions as equations {eq}`ms-size-coefficient` and {eq}`ms-strain-coefficient`.

| Field | Is | Reads as |
|---|---|---|
| `PhaseMicrostructure.phase_index`, `PhaseMicrostructure.phase_name` | which phase the block is about | the index into `Structure.phases` and that phase's `Phase.name`, so a block reads on its own in a multi-phase fit |
| `PhaseMicrostructure.terms` | one `MicrostructureTerm` per sample coefficient | four rows (`lor_size`, `gauss_size`, `lor_strain`, `gauss_strain`), whether or not any of them refined; `PhaseMicrostructure.term` fetches one by coefficient name, such as `term("lor_size")` |
| `MicrostructureTerm.kind` | `"size"` or `"strain"` | which conversion produced `MicrostructureTerm.value`: a coherent domain size in ångströms, or a dimensionless Δd/d |
| `MicrostructureTerm.coefficient` | the refined coefficient | in its stored units, deg 2θ for the Lorentzian pair and deg² for the Gaussian variances, so a row can be checked against `RefinementResult.parameters` without converting anything |
| `MicrostructureTerm.value`, `MicrostructureTerm.esd` | the reading and its esd | `None` for a cause that `MicrostructureTerm.unavailable` names |
| `MicrostructureTerm.lower`, `MicrostructureTerm.upper` | a one-sided 95 % bound, a size's `lower` or a strain's `upper` | set where the data cannot tell the width from zero, and printed in place of the value and esd; `None` where the width is measured or has no esd. [A width the data cannot tell from zero](#a-width-the-data-cannot-tell-from-zero) says when |
| `MicrostructureTerm.path` | the parameter it came from | such as `phases.0.lor_size`, so the row joins `RefinementResult.parameters` and any diagnostic's `where` |
| `PhaseMicrostructure.wavelength`, `PhaseMicrostructure.scherrer_k` | the two constants the size reading used | the wavelength of the source's heaviest line (Kα1 of a doublet), and the Scherrer K, so a size can be rescaled to another convention |
| `PhaseMicrostructure.size_agreement`, `PhaseMicrostructure.strain_agreement` | the Gaussian reading divided by the Lorentzian one | 1 means the two independent columns describe one specimen; `None` when either reading is absent or reads as a bound |

`FitReport.microstructure` is the same list on the report, so a reader working from `Refinement.report()` need not go back to the result.

A coherent domain size is the length over which the lattice diffracts in phase.
It is not a particle size and must not be reported as one.
`Phase.particle_radius_um` is a different quantity for a different correction, the absorption path through a grain, and a particle is an aggregate of domains.
A domain size is also not a two-figure number.
K moves 10-20 % with crystallite shape, so `SCHERRER_K` = 0.9 is one convention among several.
GSAS-II reads its size off the same FWHM with K = 1.
FullProf reads it off the integral breadth, which for a pure Lorentzian is π/2 = 1.571 times the FWHM rietx uses.
Quote the size as an order of magnitude, with the K the row carries.

### Separating size from strain

Over a short 2θ range 1/cosθ and tanθ are nearly the same curve, so a fit can trade a size against a strain with no change in Rwp.
That is the Williamson-Hall problem.
To quote both numbers, refine both, and read two things from the result:

- the esds. With `lor_size` and `lor_strain` both free, each `MicrostructureTerm.esd` already includes the trade with the other. An esd that is a large part of its value says the pattern does not settle that number.
- the correlation. `RefinementResult.identifiability.top_correlations` lists the strongest pairs, and a size against its strain is usually among them.

A number refined with the other held at zero has a small esd that means little, because it takes the other's broadening as its own.
On calculated Mo Kα patterns with a planted size of 400 Å and a planted strain of 1.0 × 10<sup>−3</sup>, over three noise seeds:

| Freed | 2θ range | Size (Å) | Strain (10<sup>−3</sup>) | Correlation |
|---|---|---|---|---|
| both | 5° to 42° | 397(3) to 400(3) | 0.95(3) to 0.99(3) | −0.91 |
| both | 5° to 20° | 403(7) to 407(7) | 1.05(11) to 1.14(10) | −0.98 |
| size alone | 5° to 42° | 328(1) | 0, held | |
| strain alone | 5° to 42° | none, held | 6.1(1) | |

The size refined alone is 18 % low, some 60 of its own esds.
Where the esds are too large to use, measure over a wider 2θ range.

The width misfit the fit left over is a separate question.
The report fits what remains with one 1/cosθ curve and one tanθ curve, and gives the answer as the `"width"` entry of `FitReport.trends` ([Trends across regions](report.md#trends-across-regions)).
Where one curve explains the remainder much better than the other, it points to the term to free next.

### Esds and absent readings

Each reading is a function of exactly one refined coefficient, so its esd is that coefficient's scaled by the derivative and nothing is dropped.
For the Lorentzian pair the reading's relative esd equals its coefficient's.
The Gaussian pair store a variance, whose square root is the width, so the reading's relative esd is half its coefficient's.
A combined Gaussian-plus-Lorentzian size would be a function of two correlated columns, and is not reported.
The two are read separately and compared through `PhaseMicrostructure.size_agreement` instead.

`MicrostructureTerm.unavailable` names why a number is missing:

| `unavailable` | What happened |
|---|---|
| `"at_zero"` | the coefficient is at its off state, where a size is infinite and a strain is a perfect lattice; true, and not a number to report. A coefficient a fit drove to its floor of zero says this too, with `FLOOR_HIT` beside it, whichever solver stopped there. A phase whose widths were never refined says this in all four rows |
| `"no_wavelength"` | the source declares no emission line, so no size can be read; a strain has no wavelength in it and never says this |
| `"not_measured"` | the coefficient has no esd, so `MicrostructureTerm.value` stands and `MicrostructureTerm.esd` does not: the parameter was never freed, its column measured nothing, or the result came from `rietx.replay` |
| `None` | nothing is missing |

### A width the data cannot tell from zero

A size is one over its coefficient.
Within an esd or two of zero, a symmetric value ± esd reaches sizes the data exclude and hides that the upper end is open.
On SRM 660c, with the sample widths freed over the instrument fit, it read LaB6's size as 1.07 mm ± 163 mm.
So where the coefficient lies under {{ BOUND_QUANTILE }} of its own esds, the term carries a one-sided 95 % bound and prints it in place of the value and esd.
A size reads as `MicrostructureTerm.lower` and prints as `≥` and the bound in Å.
A strain reads as `MicrostructureTerm.upper` and prints as `≤` and the bound.
[A width the data cannot tell from zero](../theory/microstructure.md#a-width-the-data-cannot-tell-from-zero) states the rule as equation {eq}`ms-width-bound`.

`MicrostructureTerm.value` and `MicrostructureTerm.esd` keep their numbers, so code that already reads them sees no change.
A coefficient on its floor still says `"at_zero"`, and carries the bound too where the fit gave it an esd.
The bound is read off the esd, and no refit runs.
`Refinement.profile_interval` gives the same kind of bound from the data's χ², at the cost of a walk of refits.

### Size in a joint fit

A joint fit shares the crystallite size and not the degrees it is read in.
In a joint fit `JointRefinement` normalises the size coefficients by wavelength.
A Lorentzian size coefficient goes as λ and a Gaussian one as λ², while a strain coefficient does not depend on λ.
The shared column is the coefficient at the first pattern's wavelength, and each pattern's own structure copy carries the value it needs.
With a time-of-flight bank in the list, the column is a bank's K/L in Å⁻¹ instead, whatever the list order ([joint fits](joint.md#what-a-bank-shares)).
So the crystallite behind them is a single number, and the [`SIZE_NORMALISED_ACROSS_WAVELENGTHS`](diagnostics-series.md#size_normalised_across_wavelengths) diagnostic says so.
Read a shared `phases.*.lor_size` as pattern 0's coefficient (K/L with a bank listed), never as the number your second pattern shows.
