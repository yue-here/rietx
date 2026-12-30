# Modulated phases

`Phase.modulation` declares a modulation vector q that need not be commensurate.
A Pawley fit then puts intensity on the satellites at H ± m·q and refines the free components of q with the cell.
The fit is of the profile alone: rietx has no structural model of a modulation yet.

<!-- api-doc: no-exec — it refines the reader's own pattern -->

```python
phase = phase.model_copy(update={"modulation": rx.Modulation(
    vectors=[rx.ModulationVector(
        line="(0,0,γ)", qz=rx.Parameter(value=0.31, vary=True))],
    satellite_orders=(1,))})
result = rx.Refinement(rx.Structure(phases=[phase]), instrument).fit(
    data, mode="pawley", plan="mccusker_default")
```

`rietx.Modulation` and `rietx.ModulationVector` are {ref}`provisional by declaration <provisional-by-declaration>`.

| name | what it holds |
|---|---|
| `Modulation.vectors` | a list of one `ModulationVector`. More than one is refused for now, [`MODULATION_MORE_THAN_ONE_VECTOR`](diagnostics-structures.md#modulation_more_than_one_vector) |
| `Modulation.vector` | that one vector |
| `Modulation.satellite_orders` | the orders \|m\| whose satellites are reflections of the phase, such as `(1,)` or `(1, 2)`. It chooses reflections and is not a term of a wave. There is no default |
| `ModulationVector.line` | the line q lies on, with letters for what may move: `(0,0,γ)`, or `(1/2,0,γ)` where one component is exactly ½ |
| `ModulationVector.qx`, `ModulationVector.qy`, `ModulationVector.qz` | the components of q in units of a\*, b\* and c\*, each a `Parameter` holding the value itself |
| `ModulationVector.q` | the three values together |
| `ModulationVector.values` | the value of each letter of the line, which `satellite_rows` takes as `lambdas` |
| `ModulationVector.vector` | the line as a superspace `ModulationLine` |

All three components are parameters, `phases.0.modulation.vectors.0.qx` for the first, and the line says which can move.

| line | `qx` | `qy` | `qz` |
|---|---|---|---|
| `(0,0,γ)` | exactly 0 | exactly 0 | free |
| `(1/2,0,γ)` | exactly ½ | exactly 0 | free |
| `(α,α,0)` | free | tied, equal to `qx` | exactly 0 |
| `(1/3-α,α,0)` | free | tied, ⅓ − `qx` | exactly 0 |
| `(1-γ,0,0)` | free | exactly 0 | exactly 0 |

The rule is the one for a lattice parameter: a tied component follows its source as b follows a in a tetragonal cell, and an exact one is locked.
Give the free components and leave the others out, because the line gives them.
A value more than 0.00002 from the one the line gives is refused, and the message names both: 0.33333 is read as 1/3, and 0.3333 is refused.
On `(1-γ,0,0)` you set and refine `qx` itself, not γ.

A free component follows its `vary` flag as a lattice parameter does.
The cell stage of every preset plan refines it unless `vary=False`, and a `fit()` that names no plan refines it only where `vary=True`.
Hold q where the sample's modulation has locked in to a commensurate value, or where you know it better than this pattern can give, because a free q can settle in a wrong minimum nearby ({ref}`an example <sec-modulation-esd>`).
To hold it, set `vary=False`, or call `Refinement.hold("phases.0.modulation.vectors.0.qz")` before the fit.
In the window's Series workflow, each free component has a row of its own under `Refined in each pattern`: clear that row to hold it, because clearing the cell's row does not.
Theory: {ref}`sec-refined-modulation`.

A phase declares either a modulation or a `Phase.propagation_vector`, [never both](diagnostics-structures.md#modulation_with_propagation_vector).
Keep the propagation vector for a commensurate k.
A phase that really has both cannot be fitted whole yet on this cell, because one set of its satellites is left out.
In the supercell of k the satellites of k are main reflections, so declare that cell with the modulation alone, its q in that cell's axes: on a doubled c, twice the `qz` of this cell.

## Where a modulation is refused

Only a Pawley fit of constant-wavelength data refines a modulated phase, and every other fit is refused before it starts.
Intensities taken from the structure are zero on every satellite, so nothing would refine q.
Le Bail leaves q near its starting value: on a synthetic pattern it ended 2 to 11 esd from the true value, on the side it started from, where Pawley ended within 1 esd.
Holding q does not cure it: with q held at the true value and the cell started 0.05 % away, Le Bail left the cell up to 13 esd off, on the side it started from.
To fit the phase beside Rietveld phases, set its `intensities` to `"pawley"`.

A q that puts every declared satellite on a main reflection is refused, such as 1 on `(0,0,γ)`.
So are a phase with moments, a peak equation, a time-of-flight bank, a change of setting and `solve_magnetic` on the phase itself.
Beside the magnetic phase, `solve_magnetic` carries a modulated Pawley phase and refines its q in every trial.

No CIF and no project file (TOPAS, FullProf, GSAS or GSAS-II) is written for a modulated phase, because the file would lose q in silence.
`Structure.model_dump_json` keeps it.
To write the average phase, set its `modulation` to `None` first.

(sec-modulation-esd)=
## Reading the esd of q

Two limits apply to every esd of q.
The fit measures neither.

### The esd holds for the minimum the fit found

χ² can have several minima along the line, some at the same Rwp, and the esd says nothing about the others.
On a laboratory pattern of LaTaO<sub>4</sub> at 483 K (Mo Kα, satellites to third order), starts from 0.4540 to 0.4565 all ended at α = 0.45676(18).
Starts at 0.4570 and 0.4580 ended at 0.45905(19), 13 esd away.
Rwp was 0.0787 for both.
The published value, from neutron data, is 0.456 (Howieson et al. 2020, [10.1002/adfm.202004667](https://doi.org/10.1002/adfm.202004667)).
So refit from starts either side of the answer, at least as far as the uncertainty of the value you began with, and compare where they end.
`Refinement.profile_interval` gives the interval around the one minimum the fit found.

### The satellites take the phase's own peak width

They are drawn with the width law of the main reflections, and no width of their own is built.
A modulation or a magnetic order that is coherent over a shorter distance than the crystal makes them broader.
On the neutron pattern of Ca<sub>2</sub>CoN<sub>2</sub> at 5 K (Werhahn et al. 2026, [10.1038/s41467-026-78995-8](https://doi.org/10.1038/s41467-026-78995-8)), the isolated satellites were 1.70 times as wide as the fit drew them, and the main reflections 1.05 times.
There the esd of q does not account for the misfit of the satellites' shape.
Look at the residual under an isolated satellite before you quote it.
