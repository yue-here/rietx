# Modulated phases

`Phase.modulation` declares a modulation vector q that need not be commensurate.
A Pawley fit then puts intensity on the satellites at H ± m·q and refines the free components of q with the cell.
The fit is of the profile alone: rietx has no structural model of a modulation yet.

```python
phase = phase.model_copy(update={"modulation": rx.Modulation(
    vectors=[rx.ModulationVector(
        line="(0,0,γ)", lambdas=[rx.Parameter(value=0.31, vary=True)])],
    satellite_orders=(1,))})
result = rx.Refinement(rx.Structure(phases=[phase]), instrument).fit(data, mode="pawley")
```

The types are {ref}`provisional by declaration <provisional-by-declaration>`.

| name | what it holds |
|---|---|
| `Modulation.vectors` | a list of one `ModulationVector`. More than one is refused for now, [`MODULATION_MORE_THAN_ONE_VECTOR`](diagnostics-refinement.md#modulation_more_than_one_vector) |
| `Modulation.vector` | that one vector |
| `Modulation.satellite_orders` | the orders \|m\| whose satellites are reflections of the phase, such as `(1,)` or `(1, 2)`. It chooses reflections and is not a term of a wave. There is no default |
| `ModulationVector.line` | the line q lies on, with a letter for each free component: `(0,0,γ)`, or `(1/2,0,γ)` where one component is exactly ½ |
| `ModulationVector.lambdas` | one `Parameter` for each free component, in the line's order |
| `ModulationVector.values` | the values of the free components |
| `ModulationVector.q` | q at those values, in reciprocal lattice units |
| `ModulationVector.vector` | the line as a superspace `ModulationVector` |

Each free component is a parameter, `phases.0.modulation.vectors.0.lambdas.0` for the first, and the cell stage of every preset plan refines it.
Theory: {ref}`sec-refined-modulation`.

A phase declares either a modulation or a `Phase.propagation_vector`, [never both](diagnostics-refinement.md#modulation_with_propagation_vector).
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
χ² can have several minima along the line, some at the same Rwp, and the esd says nothing about the others.
On a laboratory pattern of LaTaO<sub>4</sub> at 483 K (Mo Kα, satellites to third order), starts from 0.4550 to 0.4565 all ended at α = 0.45676(18).
A start at 0.4570 ended at 0.45905(19), 13 esd away.
Rwp was 0.0787 for both.
The published value, from neutron data, is 0.456 (Howieson et al. 2020, [10.1002/adfm.202004667](https://doi.org/10.1002/adfm.202004667)).
So refit from starts either side of the answer, at least as far as the uncertainty of the value you began with, and compare where they end.

**The satellites take the phase's own peak width.**
They are drawn with the width law of the main reflections, and no width of their own is built.
A modulation or a magnetic order that is coherent over a shorter distance than the crystal makes them broader.
On the neutron pattern of Ca<sub>2</sub>CoN<sub>2</sub> at 5 K (Werhahn et al. 2026, [10.1038/s41467-026-78995-8](https://doi.org/10.1038/s41467-026-78995-8)), the isolated satellites were 1.70 times as wide as the fit drew them, and the main reflections 1.05 times.
There the esd of q does not account for the misfit of the satellites' shape.
Look at the residual under an isolated satellite before you quote it.
