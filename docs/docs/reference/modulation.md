# Modulated phases

`Phase.modulation` declares a modulation vector q that need not be commensurate.
A Pawley fit then puts intensity on the satellites at H ± m·q and refines the free components of q with the cell.
The fit is of the profile alone: rietx has no structural model of a modulation yet.

```python
phase = phase.model_copy(update={"modulation": rx.schemas.modulation.Modulation(
    vectors=[rx.schemas.modulation.ModulationVector(
        line="(0,0,γ)", lambdas=[rx.Parameter(value=0.31, vary=True)])],
    satellite_orders=(1,))})
result = rx.Refinement(rx.Structure(phases=[phase]), instrument).fit(data, mode="pawley")
```

The types are {ref}`provisional by declaration <provisional-by-declaration>`.

| name | what it holds |
|---|---|
| `Modulation.vectors` | a list of one `ModulationVector`. More than one is refused for now, [`MODULATION_MORE_THAN_ONE_VECTOR`](diagnostics-structures.md#modulation_more_than_one_vector) |
| `Modulation.vector` | that one vector |
| `Modulation.satellite_orders` | the orders \|m\| whose satellites are reflections of the phase, such as `(1,)` or `(1, 2)`. It chooses reflections and is not a term of a wave. There is no default |
| `ModulationVector.line` | the line q lies on, with a letter for each free component: `(0,0,γ)`, or `(1/2,0,γ)` where one component is exactly ½ |
| `ModulationVector.lambdas` | one `Parameter` for each free component, in the line's order |
| `ModulationVector.values` | the values of the free components |
| `ModulationVector.q` | q at those values, in reciprocal lattice units |
| `ModulationVector.vector` | the line as a superspace `ModulationVector` |

Each free component is a parameter, `phases.0.modulation.vectors.0.lambdas.0` for the first, and the cell stage of every preset plan refines it.
Theory: {ref}`sec-refined-modulation`.

A phase declares either a modulation or a `Phase.propagation_vector`, [never both](diagnostics-structures.md#modulation_with_propagation_vector).
Keep the propagation vector for a commensurate k.

## Where a modulation is refused

A modulated phase is fitted by Pawley or Le Bail, on constant-wavelength data.
A fit that takes the phase's intensities from its structure is refused before it starts, because every satellite would be zero and nothing would refine q.
To fit the phase beside Rietveld phases, set its `intensities` to `"pawley"`.
A time-of-flight bank, a phase with moments, a peak equation, a change of setting and the four project writers (TOPAS, FullProf, GSAS and GSAS-II) refuse it as well.
`Structure.to_cif` writes the average phase without its modulation, and the structure's own JSON keeps it.

(sec-modulation-esd)=
## Reading the esd of q

Two limits apply to every esd of q, and the fit reports neither.

**The esd holds for the minimum the fit found.**
MEASURED_MINIMA

**The satellites take the phase's own peak width.**
MEASURED_WIDTH
