(guide-restrain)=
# How to restrain a bond length or an angle

Put a `BondRestraint`, `AngleRestraint` or `ValueRestraint` in the phase's `Phase.restraints` list before the fit, and each one adds a weighted observation of that quantity.

A restraint keeps every parameter free and adds information from chemistry, which powder data lose to peak overlap {cite}`mccusker1999,waser1963`.
To link two parameters exactly instead, see [How to tie parameters together](tie.md).
Restraints act in a Rietveld fit.
A Le Bail or Pawley fit leaves them out, since it refines the intensities and holds the atoms, and `RESTRAINTS_NOT_APPLIED_OUTSIDE_RIETVELD` on its result says so.
Where a row it left out names a parameter the fit refined, such as a lattice parameter, the finding is the warning `RESTRAINED_PATH_REFINED_OUTSIDE_RIETVELD` instead.

## Declare the restraints

Each kind names its quantity, a target and an uncertainty `sigma`:

```python
import rietx as rx
from rietx.examples import examples_dir
from rietx.schemas.structure import AngleRestraint, BondRestraint, ValueRestraint

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
structure.phases[0].restraints = [
    BondRestraint(atom_i="P3", atom_j="O5", target=1.54, sigma=0.01),
    AngleRestraint(atom_i="O5", atom_j="P3", atom_k="O6", target_deg=109.47, sigma=1.0),
    ValueRestraint(path="phases.0.atoms.F4.biso", target=1.0, sigma=0.2),
]
```

| Restraint | Names the quantity with | Target and its unit |
|---|---|---|
| `BondRestraint` | `atom_i` and `atom_j` | `target`, in Å |
| `AngleRestraint` | `atom_i`, `atom_j` (the vertex) and `atom_k` | `target_deg`, in degrees |
| `ValueRestraint` | `path`, a parameter's name | `target`, in that parameter's unit |

The atom fields are site labels, `Atom.label`, so a restraint stays on its atoms when the atom list changes.
A label the phase does not have is refused, and the message names the closest one.
A parameter's name holds the label too: `phases.0.atoms.F4.biso` is the Biso of the atom labelled F4.
A file saved while restraints and names numbered their atoms opens with the labels in place.

## Choose sigma

`sigma` is the uncertainty you claim for the target, and it sets how hard the restraint pulls.
Each restraint adds one residual, √weight × (computed − target) / sigma, beside the residuals of the pattern {eq}`par-restraint`.
The optional `weight` multiplies that residual and defaults to 1.

Give the uncertainty of the outside knowledge.
The fit weighs `sigma` against the pattern's counting errors alone.
Afterwards it multiplies every esd by √χ² and by `Statistics.esd_inflation`, on restrained parameters too.
Where the product of those two is near 1, nothing more is needed.
Where it is well above 1, the pattern counts for more than its quoted esds say.
Take the product from a fit without the restraint and divide `sigma` by it.
On a simulated rutile pattern the product was 1.18, the pattern alone gave the cell volume an esd of 0.0034 Å³, and a second measurement gave 0.0020 Å³.
The two combine to 0.0017 Å³.
The divided `sigma` reproduced that esd, and the plain one gave 0.0019 Å³.

The restraint residuals enter the covariance, so they shrink the esds of the parameters they touch.
They are left out of Rwp, the Durbin-Watson statistic and the Bérar-Lelann esd correction, because they are not measurements of the pattern.

## Run the fit and read the restraints

This fit restrains the three P–O bonds of fluorapatite's phosphate group to 1.54 Å, and one O–P–O angle to the tetrahedral 109.47°.
It refines the GSAS-II tutorial pattern that ships with rietx.

```{literalinclude} ../../../examples/guides/restrain.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/restrain.py -->
```text
bond ['P3', 'O5'] 1.552 +1.2
bond ['P3', 'O6'] 1.573 +3.3
bond ['P3', 'O7'] 1.526 -1.4
angle ['O5', 'P3', 'O6'] 110.833 +1.4
```

`RefinementResult.restraints.rows` holds one row per restraint, with the computed value and its deviation from the target in units of sigma.
`RefinementResult.restraints` is `None` when the fit declared no restraint.
The P3–O6 bond ends 3.3 sigma from its target, and its row is where that shows.
Whether a deviation that size is a restraint fighting the data is your call: the row carries the number, and no diagnostic restates it.

Here the pattern's 5 751 points outweigh four restraints.
The script refits with every sigma a thousand times larger, so the restraints pull on nothing, and each bond moves by at most 0.0011 Å:

<!-- output of examples/guides/restrain.py -->
```text
bond shifts: 0.0004, 0.0011, 0.0004
```

So the data place the bonds, and the restraints add little.
When a restraint is in tension, either correct its target, loosen its sigma, or accept that the data overrule it.
The full script is `examples/guides/restrain.py`.

## Hold a ring or a group planar

A fourth kind, `PlanarityRestraint`, holds four or more atoms to their least-squares plane.
`PlanarityRestraint.atoms` lists their site labels, `PlanarityRestraint.sigma` is the uncertainty in ångströms and `PlanarityRestraint.weight` multiplies the rows.
It adds one row per atom, √weight × d / σ, where d is that atom's signed distance from the plane, so it is order-free and has no target {eq}`par-planarity`.
`PlanarityRestraint.symmetries` gives each listed atom's symmetry image as [a code](#choose-the-symmetry-image), one entry per atom, for a ring that crosses a symmetry element.
Leave them out and each atom takes the image nearest the centroid of the atoms listed before it, so a large plane stays inside one molecule.

## Hold a torsion angle

A fifth kind, `TorsionRestraint`, holds the torsion angle of a chain of four atoms near a target.
`TorsionRestraint.atoms` lists the four site labels in chain order, `TorsionRestraint.target_deg` is the target in degrees, `TorsionRestraint.sigma` the uncertainty in degrees and `TorsionRestraint.weight` multiplies the row.
The row is √weight × Δ / σ, where Δ is the angle's circular difference from the target, wrapped into (−180°, 180°] {eq}`par-torsion-restraint`.
So a target of 180° is as smooth as any other, and an angle of −179.9° is 0.1° from it.
The sign is Klyne and Prelog's, the one `GeometryTorsion` reports, so a value read off the geometry table is a valid target.
`TorsionRestraint.symmetries` gives each atom's symmetry image as [a code](#choose-the-symmetry-image), one entry per atom.
Leave them out and each atom takes the image nearest the atom before it, so the chain follows its bonds.
A chain with a straight bond angle has no torsion, and a restraint on one is refused when the stage compiles.

## Choose the symmetry image

A bond or an angle may reach an atom in a neighbouring unit cell, or a symmetry copy of it.
If you name no image, rietx takes the nearest one at the start of each stage and keeps it for that stage.
Name the image yourself when an atom may move far enough to change which copy is nearest.

The name is the image's CIF symmetry code, such as `"2_655"`:

- the number before the underscore is the operation, counted from 1 in the space group's own list, which `rietx.model.geometry.symmetry_operations` prints;
- the three digits after it are the whole cells added along a, b and c, each plus 5, so `655` is one cell along a and `555` is none;
- `"."` is the atom as it is stored.

`Refinement.geometry()` prints the code of every contact it lists, so copy it from there:

```python
from rietx.schemas.structure import BondRestraint

# the table's row: Mn-O1  2.122 Å, symmetry_2 = "2_655"
BondRestraint(atom_i="Mn", atom_j="O1", target=2.12, sigma=0.02, symmetry_j="2_655")
```

`BondRestraint.symmetry_j` places `atom_j`.
`AngleRestraint.symmetry_i` places `atom_i` and `AngleRestraint.symmetry_k` places `atom_k`, about a vertex that stays where it is stored.

A code names the same image wherever its atom moves, on a special position or off it.
An edit that changes the space group, or its list of operations, is refused where a code would then name another operation.
A code holds one digit per axis, so it reaches from five cells down to four cells up.
An atom stored farther out than that is brought back by adding whole cells to its coordinates.

Release 1.15 and earlier took a number, `op_index`, and a `translation`.
Writing them now raises, and the message gives the code.
A saved project opens with its numbers turned into codes, and [a diagnostic](../reference/diagnostics-history.md#history_restraint_image_unstated) names any restraint whose image the file does not settle.
[Another](../reference/diagnostics-history.md#history_other_image_restrained) names any restraint that a saved fit held at another contact.
A `Structure` saved on its own as JSON has no history to settle one, so it opens on the image an earlier release fitted from it.
A Python warning then gives each such restraint a line: the codes it could mean, what it measures with each, its target where it has one, and the code taken.
Check the value, set another code where a different copy was meant, and save the structure again.
A number no operation answers to, or a shift outside −5 to +4 cells, is still refused.

## Restrain a sum across phases

A `LinearRestraint` holds a weighted sum of parameters near a target, and its parameters may belong to different phases.
It goes in `Structure.restraints`, not in a phase's list, so it survives a phase being removed or reordered.
Its row is √weight × (Σ coefficient × value − target) / sigma {eq}`par-linear-restraint`.

```python
import rietx as rx
from rietx.examples import examples_dir
from rietx.schemas.structure import LinearRestraint

structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
other = rx.Structure.from_cif(examples_dir() / "cod_1000236.cif")  # Na2Ca3Al2F14
two = rx.Structure(phases=[structure.phases[0], other.phases[0]])
two.restraints = [LinearRestraint(
    terms=[("phases.0.scale", 0.6), ("phases.1.scale", -1.0)],
    target=0.0, sigma=1e-5, label="scale ratio 1/0.6")]
```

| Field | What it holds |
|---|---|
| `LinearRestraint.terms` | (parameter name, coefficient) pairs, each name an entry and not a glob |
| `LinearRestraint.target` | the sum's target, 0 by default |
| `LinearRestraint.sigma` | the uncertainty claimed for the sum, in its unit |
| `LinearRestraint.weight` | multiplies the row, 1 by default |
| `LinearRestraint.label` | a name for the row in the report; nothing reads it |
| `LinearRestraint.occupancies` | each occupancy the coefficients were computed from, with its value then |

A restraint is soft, unlike a tie: a phase that really did change can still pull away from it, and the report says how far.
A fit that could not hold the row refuses it: a time-of-flight bank, or a row on the scale or an atom of a phase with `intensities="pawley"`, whose scale is held, or on an atom of one with `intensities="extracted"`.
To make one parameter an exact function of others, use [a tie](tie.md) instead.

The common case is a conserved elemental ratio.
When a specimen loses only oxygen, say, a ratio such as Cu/(Ca+Al) keeps its as-prepared value, and diffraction alone may not split the mass between two phases.
`elemental_ratio_restraint` builds the row from each phase's element counts and cell volume {eq}`par-ratio-restraint`:

```python
import rietx as rx
from rietx.examples import examples_dir
from rietx.model.restraints import elemental_ratio_restraint

two = rx.Structure(phases=[
    rx.Structure.from_cif(examples_dir() / "fluorapatite.cif").phases[0],
    rx.Structure.from_cif(examples_dir() / "cod_1000236.cif").phases[0]])
two.restraints = [elemental_ratio_restraint(two, "Ca", ["P", "Al"], 1.2, sigma=0.05)]
print(two.restraints[0].label)     # Ca/(Al+P) = 1.2
```

Here `sigma` is a σ on the ratio itself, at the scales the structure holds when you build the row.
Build it after the scales are refined, never from placeholder scales.
The ratio you declare is your input, and no result reports it as a measurement.

Read the row in the report like any other restraint, as kind `linear` keyed `restraints.0`.
Two cases need care:

- Where the data cannot measure the partition at all, a wrong ratio is never in tension, because nothing in the pattern disagrees with it.
  The row's `deviation_over_sigma` can only grow where the data measure the partition themselves.
- The row reads each phase's occupancies once, when it is built.
  A stage that refines one of those occupancies reports `LINEAR_RESTRAINT_STALE`.
  Rebuild the row from the refined occupancies, or hold them while the row is on.

(guide-restrain-formula)=
## Restrain a formula

An `ExpressionRestraint` holds the value of a formula near a target.
Other programs call one a penalty.
It goes in `Structure.restraints` beside the sums, and its row is √weight × (formula − target) / sigma {eq}`par-expression-restraint`.
This one holds the volume of a tetragonal cell near 62.460 Å³, a value from another measurement with an uncertainty of 0.002 Å³:

```python
import rietx as rx

volume = rx.ExpressionRestraint(
    expression="a*a*c",
    paths={"a": "phases.0.cell.a", "c": "phases.0.cell.c"},
    target=62.460, sigma=0.002)
```

Set `structure.restraints = [volume]` before the fit.
On the simulated rutile pattern of [Choose sigma](#choose-sigma), the pattern alone gave a volume of 62.4529(34) Å³.
With this restraint the fit gave 62.4576(19) Å³.

| Field | What it holds |
|---|---|
| `ExpressionRestraint.expression` | the formula, in the grammar of [Expressions](../reference/expressions.md), with angles in radians |
| `ExpressionRestraint.paths` | each name in the formula, mapped to the parameter it reads; a name left out is a variable declared with `add_variable` |
| `ExpressionRestraint.target` | the formula's target, 0 by default |
| `ExpressionRestraint.sigma` | the uncertainty claimed for the formula's value, in its unit |
| `ExpressionRestraint.weight` | multiplies the row, 1 by default |
| `ExpressionRestraint.label` | a name for the row; nothing reads it |

The row is squared in the fit, like every restraint here.
TOPAS's `penalty` adds its equation to χ² as written, so a TOPAS penalty already holds the square.
Take the square out, and give what it divided by as `sigma`.

A fit refuses the row before its first stage in three cases, naming the row and what to change:

- A name is neither a key of `paths` nor a declared variable.
- A path is no parameter of the model.
- The formula or its slope is not finite at the starting values, such as the logarithm of a negative number.

A row whose every parameter the model fixes, such as a cubic cell's α, gives a warning and stays.
No fit can change it, so it pulls nothing.

Avoid a formula whose slope is infinite where the fit will end, such as `sqrt(max(0, x))`: the fit stops there as `diverged`.
Read the row in the report as kind `expression`, keyed by its place in the list, such as `restraints.0`.

### Put a limit on a quantity

To limit one parameter, set its own `min` and `max` ([How to set limits on a parameter](limit.md#guide-limit)).
In a joint fit where an equation sets the parameter, see [Limit a parameter that an equation sets](limit.md#guide-limit-equation).
Use a restraint for what no bound can state.
That is a product of parameters, such as the volume of a cell that is not cubic, or a limit that has an uncertainty of its own.

A hinge such as `max(0, a*a*c - 62.460)` is zero under the limit and pulls back above it.
It is a soft limit, and `sigma` sets how far past it the value ends.
Compare `sigma` with the esd the quantity has in a fit without the restraint.
At a tenth of that esd, about 1 % of the excess over the limit is left.
At several times that esd, almost all of it is left.

On a simulated ramp the data put a lattice parameter at 3.6250 Å with an esd of 0.000008 Å, over a limit of 3.6215 Å:

| `sigma` (Å) | Value at the answer (Å) | `computed` (Å) | `deviation_over_sigma` |
|---|---|---|---|
| 0.00005 | 3.62494 | 0.00344 | 69 |
| 0.00001 | 3.62337 | 0.00187 | 187 |
| 0.000001 | 3.62151 | 0.00001 | 10 |

All three fits converge.
Read `RestraintRow.computed`, the distance past the limit, to see whether the limit held.
In a joint fit read it for each pattern, in `RefinementResult.patterns[k].restraints.rows`, since `RefinementResult.restraints` shows pattern 0 only.

## Make the restraints stiff early and relax them later

The IUCr guidelines {cite}`mccusker1999` give restraints a large weight while a model is approximate, and a smaller one as it improves.
`Stage.restraint_weight_scale` multiplies every restraint's weight for one stage, as c<sub>w</sub> in {eq}`par-restraint-weight`:

```python
import rietx as rx

coords = ["phases.*.atoms.*.dof.*"]
plan = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    rx.Stage("coords_stiff", coords, restraint_weight_scale=300.0),
    rx.Stage("coords_free", coords),
])
assert [s.restraint_weight_scale for s in plan.stages] == [1.0, 300.0, 1.0]
```

The default, 1.0, leaves each restraint as declared.
A scale of 0.0 switches the restraints off for that stage while keeping their rows, so the fit statistics count the same rows throughout the plan.
`RefinementResult.restraints` records the scale it was measured under as `RestraintReport.weight_scale`.

On a synthetic structure in rietx's test suite, with a Zr–O bond started at 3.73 Å for a true 1.87 Å, this plan recovers the bond and both oxygen positions.
The same plan with every scale at 1.0 also converges, with the bond at 4.84 Å and its restraint 149 sigma in tension.
Rwp is 0.0393 against 0.0327, and the two difference curves look much alike.
Read the restraint deviations, because Rwp barely separates the two fits.

:::{warning}
A stiff weight makes a restraint more authoritative, not more correct.
If the assumed chemistry is wrong, such as a tetrahedral target on a site that is octahedral, a larger weight makes the fit worse.
:::

## See also

- [About the report](../concepts/report.md) lists the report's restraint and geometry sections.
- The theory of restraints is in [Parameterisation](../theory/parameterisation.md).
