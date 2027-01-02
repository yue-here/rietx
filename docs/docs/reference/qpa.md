# Phase fractions

This page gives the weight fractions a Rietveld fit reports for its phases: the fields of the answer, what an esd on a fraction does and does not cover, the width profile that tests whether a fraction is determined, the Brindley microabsorption correction, and the limits of the method.

A Rietveld fit refines one scale per phase, and the scales are proportional to how much of each phase is present.
The Hill-Howard relation {cite}`hill1987` turns them into weight fractions, W<sub>p</sub> ∝ S<sub>p</sub>·(ZMV)<sub>p</sub>, renormalised to sum to 1 across the phases {eq}`corr-qpa`.
Every Rietveld fit reports them on `RefinementResult.qpa`, and a single phase reads 100 % (unless it has no reflection in range, which leaves it none).
A Le Bail or Pawley fit reports none, because its scales are degenerate with the extracted intensities.
[How to find the weight fraction of each phase in a mixture](../guides/qpa.md) gives the procedure on a pattern included with the package.

<!-- api-doc: no-exec — it refines a three-phase mixture -->
```python
result = rx.refine(pattern, structure, instrument, plan="mccusker_default")
for row in result.qpa.phases:
    print(row.name, 100 * row.weight_fraction)
```

## The answer

`QuantitativePhaseAnalysis` is the mixture's answer.

| Field | Holds |
|---|---|
| `QuantitativePhaseAnalysis.phases` | one `PhaseQuantity` per phase |
| `QuantitativePhaseAnalysis.method` | `"zmv"`, the Hill-Howard route, and the only one |
| `QuantitativePhaseAnalysis.crystalline_only` | `True`: the fractions are of the modelled crystalline content alone |
| `QuantitativePhaseAnalysis.unmeasured_phases` | the phases with no fraction: no reflection in range, or a scale a stage held |
| `QuantitativePhaseAnalysis.unmeasured_held` | the part of that list a stage held while a reflection is in range at the answer |
| `QuantitativePhaseAnalysis.structure_free_phases` | the part of that list with no Z·M·V: a phase fitted by Pawley (`Phase.intensities`), one holding extracted intensities with no calibrated cell mass, or one that states a cell and no atoms |
| `QuantitativePhaseAnalysis.microabsorption` | the `MicroabsorptionCorrection` record, when the correction ran |
| `QuantitativePhaseAnalysis.microabsorption_skipped` | why it did not run, when a phase asked for it |
| `QuantitativePhaseAnalysis.weight_fraction_covariance` | the covariance of the uncorrected fractions, a square matrix in `phases` order, or `None` when the esds are `None` |
| `QuantitativePhaseAnalysis.formula_unit_withheld` | why the mole fractions are absent, naming the phase: a formula unit left unresolved, or a calibrated cell mass (then both bases are absent) |
| `QuantitativePhaseAnalysis.esd_basis` | where the esds came from when `Refinement.qpa` was given a covariance, or that one is not known at a step of the history, and `None` otherwise |
| `QuantitativePhaseAnalysis.scale_cov` | the covariance of the scales the fractions were formed from, in `scale_cov_paths` order: a fit's own block, or the one `Refinement.qpa` was given; `None` where none was |
| `QuantitativePhaseAnalysis.scale_cov_paths` | the scale path of each row of `scale_cov` |

`PhaseQuantity` is one phase's row.

| Field | Holds |
|---|---|
| `PhaseQuantity.name` | the phase name |
| `PhaseQuantity.weight_fraction` | its mass fraction, from 0 to 1, or `None` for an unmeasured phase |
| `PhaseQuantity.weight_fraction_stderr` | that fraction's esd, or `None` |
| `PhaseQuantity.mole_fraction` | its mole fraction counted in unit cells, from 0 to 1, or `None` where the weight fraction is, or on every row where a calibrated phase is measured beside another |
| `PhaseQuantity.mole_fraction_stderr` | that fraction's esd, or `None` |
| `PhaseQuantity.mole_fraction_formula_unit` | its mole fraction counted in formula units, or `None` unless every measured phase's formula unit is known |
| `PhaseQuantity.mole_fraction_formula_unit_stderr` | that fraction's esd, or `None` |
| `PhaseQuantity.weight_fraction_calibration_stderr` | the esd the fraction takes from a calibrated cell mass, kept apart from `weight_fraction_stderr`; `None` unless the fit holds a calibrated phase ([PONKCS](#a-phase-with-no-known-structure-ponkcs)) |
| `PhaseQuantity.scale` | the refined scale it came from |
| `PhaseQuantity.cell_mass` | Z·M, the mass in one unit cell, in g/mol |
| `PhaseQuantity.cell_volume` | V, in Å³ |
| `PhaseQuantity.zmv` | their product, the quantity the fractions are proportional to |
| `PhaseQuantity.z` | formula units per cell |
| `PhaseQuantity.z_source` | where `z` came from: `"composition"`, `"declared"` or `"unresolved"`; `None` on a calibrated phase |
| `PhaseQuantity.molar_mass` | one formula unit's mass, in g/mol |
| `PhaseQuantity.element_counts` | atoms per unit cell by element symbol, at the refined occupancies |
| `PhaseQuantity.support_sigma` | how many esds from zero the phase's scale is, the number `PHASE_UNCONSTRAINED` decides on (on a joint fit, in this row's pattern, and the finding reads the largest) |
| `PhaseQuantity.conditional_on` | the phase's paths the last stage held or left on a bound, and its own scale where that stage did not refine it |
| `PhaseQuantity.cell_mass_calibration` | for a phase holding extracted intensities, the record of the calibration its cell mass came from; `None` where the cell mass is summed from the atoms |
| `PhaseQuantity.particle_radius_um` | the particle radius you supplied, in µm, when the correction ran |
| `PhaseQuantity.mu_cm` | the phase's linear attenuation coefficient µ, in cm⁻¹ |
| `PhaseQuantity.mu_r` | its µ·R, with R the particle radius |
| `PhaseQuantity.brindley_tau` | its Brindley particle-absorption factor τ |
| `PhaseQuantity.weight_fraction_corrected` | the fraction after that correction |

The last five fields are `None` unless the microabsorption correction ran.

`PhaseQuantity.support_sigma` and `PhaseQuantity.conditional_on` say what the fraction rests on, so a reader of `result.qpa` alone sees them (WP-2073).
`PhaseQuantity.support_sigma` is written for every phase of a Rietveld fit, whether or not [`PHASE_UNCONSTRAINED`](diagnostics-refinement.md#phase_unconstrained) fired, and is that finding's own number rather than a second test.
On a joint fit each `PatternResult.qpa` row carries the reading in its own pattern, the scale that row's fraction is formed from.
The joint `PHASE_UNCONSTRAINED` decides on the largest of those readings over the patterns, so a phase plain in one pattern and absent from another has a low `support_sigma` in one row while no finding fires.
`PhaseQuantity.conditional_on` lists the phase's paths that the answer stage held (`StageResult.held`) and the phase's paths at a [`BOUND_HIT`](diagnostics-refinement.md#bound_hit).
A width on its zero floor ([`FLOOR_HIT`](diagnostics-refinement.md#floor_hit)) is not listed, because zero width is the correction off.
It also lists the phase's own scale wherever the answer did not refine it, whether you held it, set `vary=False` or ran a plan that never freed it.
The fraction beside such a scale is computed from the value you gave, or from an earlier stage's where the plan turned the scale off again.
The other phases' fractions follow it, because all of them sum to one.
A scale tied to a refined one is not listed, because the fit moved it.
The ratio in the tie is still yours, so two phases whose scales are tied to each other have the fractions that ratio gives, and those fractions have no esd.
No esd in the table carries an error for that value.
On simulated LaB₆ and silicon, silicon reads 88.1 ± 0.1 wt% with its scale refined and 78.8 ± 0.6 wt% with its scale held at half the true value.
`PhaseQuantity.support_sigma` on such a row reads the scale the data would give, so it can be high while the value you gave is wrong.
It can also be near zero for a phase that is there, because it reads one phase at a time with the other scales as you gave them.
On a simulated pattern of LaB₆, `Refinement.evaluate` from a start with LaB₆'s scale 1.8 times too high and a second, absent phase at a third of that value reads 0σ for both.
It can be high for a phase that is not in the specimen, where that phase's lines lie on another's.
On a simulated pattern of lanthanum alone, LaAg on nearly the same cell with its scale held at 5 wt% reads 12σ, and the fit's GoF is 1.00.
`IdentifiabilityEvidence.exchanges` then lists the held scale with an `ExchangeFinding.r2` of 0.998: the refined parameters reproduce its effect almost entirely, so the pattern cannot check the value.
Refining the scale need not settle it either, so fit once without the phase and compare.

The same happens where a phase's peaks have broadened into a flat line, because the width then reproduces the scale.
An absent LaB₆ with its scale held, on the 11-BM NAC pattern, reads 20 wt% with a `PhaseQuantity.support_sigma` of about 10¹⁰.
Its `ExchangeFinding.r2` is 1.0, and its size in [`RefinementResult.microstructure`](derived.md#size-and-strain) is 0.0003 Å, far shorter than the lattice parameter.
A refined scale has no such row, so read `Identifiability.background_absorption` at its path beside the size.
On simulated mixtures with a broad hump the model lacked, 36 fits gave a phase of 0 to 30 wt% a fraction of 43 to 86 wt%, 15 to 31σ from zero.
The background reproduced at least 0.93 of the scale's effect in each, and the size was under 10 Å.
These numbers say what the pattern cannot check, and never that a phase is absent: a zincite that is in the specimen, broadened the same way, read an `ExchangeFinding.r2` of 0.9998.
An ordinary reading does not confirm a fraction either.

No scale is listed on a row with no fraction, or where only one phase has a fraction, since that phase is 100 % whatever its scale.
Any other path you held yourself, such as a cell or an occupancy, is not listed, although the fraction depends on it.
`Refinement.parameters` gives those, with the reason in `ParameterRow.held_because`.
An empty list means that the stage held none of the phase's paths, that none sat on a bound, and that the scale was refined or decides nothing.
Neither field decides anything: no threshold applies, and the fraction is quoted either way.
The QPA table carries a `#` caveat naming each such phase that has a fraction, its paths and its support.
Both fields are `None` on a row from `Refinement.qpa`, which measures neither.

`PhaseQuantity.cell_mass` and `PhaseQuantity.cell_volume` are the unambiguous quantities.
`PhaseQuantity.z` and `PhaseQuantity.molar_mass` split the cell mass into an integer count and a formula-unit mass, and fall back to `z = 1` with `molar_mass` equal to `cell_mass` when the composition does not reduce to integers under refined occupancies.
The weight fraction never depends on that split, so a surprising `z` changes nothing else.
The site multiplicities are the ones the model compiled, so a coordinate that drifted near a special position cannot change the count.

`PhaseQuantity.weight_fraction_stderr` is propagated through the covariance of all the scales together, rather than from each scale's esd alone, so it carries the same conditioning as every other esd rietx reports.
W<sub>p</sub> divides by a sum over every phase, so one scale the data carry no gradient in makes every fraction's esd unknown.
The whole block of esds is then `None`, and [`QPA_ESD_UNAVAILABLE`](diagnostics-refinement.md#qpa_esd_unavailable) names the phase that withheld it.
A fraction that the model sets whatever the data say also has the esd `None`.
The only phase of a model is 100 % at any scale, and a mixture whose scales are all tied in fixed ratios keeps the fractions those ratios give.
The scales' variances then cancel in the fraction's variance, which counts as zero below {{ VARIANCE_CANCELLATION_FLOOR }} of the sum of its terms, as an [angle fixed by symmetry](derived.md#absent-esds) does.
A mixture with one ratio of scales still free keeps every esd.
`QuantitativePhaseAnalysis.weight_fraction_covariance` is the whole propagated matrix, so a ratio or sum of two fractions takes its esd from it rather than from the two esds alone.
Its diagonal is each `PhaseQuantity.weight_fraction_stderr` squared, and each row sums to zero because the fractions sum to one.
The row and column of a phase with no esd hold `None`, not zero.
Where the refined scales give a non-positive Σ S·ZMV, there are no fractions to form: `RefinementResult.qpa` is `None`, and [`QPA_UNAVAILABLE`](diagnostics-refinement.md#qpa_unavailable) names the scales at or below zero.

### A mixture of three phases

Sample 1e of the IUCr round robin on quantitative phase analysis {cite}`madsen2001` is corundum, zincite and fluorite, weighed at 55.12, 15.25 and 29.62 wt %.
Under the protocol of `tests/test_acceptance_qpa_roundrobin.py`, with anomalous scattering off, the fit reaches Rwp 0.126 and gives:

| Phase | W (%) | esd | Z | Z·M (g/mol) | V (Å³) | Weighed (%) | Error |
|---|---|---|---|---|---|---|---|
| corundum | 57.25 | 0.43 | 6 | 611.77 | 254.68 | 55.12 | +2.13 |
| zincite | 12.96 | 0.22 | 2 | 162.76 | 47.59 | 15.25 | −2.29 |
| fluorite | 29.79 | 0.37 | 4 | 312.30 | 163.04 | 29.62 | +0.17 |

The errors are inside the published participant spread for this sample.
Corundum's error is 5 times its esd and zincite's 10 times, which is the usual case.
An esd measures how well this model fixes the scales against this pattern, and it says nothing about how close the answer is to the weighed composition.

## Mole fractions

A mole fraction comes from the same scales as the weight fraction, as in {eq}`corr-qpa-mole`.
W<sub>p</sub> ∝ S<sub>p</sub>·(Z·M)<sub>p</sub>·V<sub>p</sub>, so dividing by the cell mass leaves S<sub>p</sub>·V<sub>p</sub>, the number of unit cells, with no mass in it.
`PhaseQuantity.mole_fraction` is that number renormalised, counted in unit cells, and it is reported wherever the weight fraction is, except where a calibrated phase is measured beside another phase.
In that case no phase has a mole fraction on either basis (see [PONKCS](#a-phase-with-no-known-structure-ponkcs)); a calibrated phase measured alone reads 1.0.
`PhaseQuantity.mole_fraction_formula_unit` multiplies by Z and counts formula units, which is what reaction stoichiometry and phase diagrams use.
The Z it uses is the reduced formula, the greatest common divisor of the whole-number counts in the cell, so a molecular crystal of benzene counts CH units (z = 24 for its Z = 4 cell); declare `Phase.formula_units` where the formula unit you mean is a larger one.
Both esds go through the correlated scale block, as the weight fraction's does.
Both mole fractions come from the uncorrected scales: no Brindley-corrected mole fraction is reported beside `weight_fraction_corrected`.

### A column that sums to 100 % can still mix two bases

A mole-fraction column that sums to 100 % is no evidence that its basis is uniform.
Z is recovered from the cell contents, and a solid solution or a partly occupied site has no formula unit those contents establish.
When its counts per cell are not whole numbers, its `z` is 1 and its `molar_mass` is the whole cell's.
When they happen to be whole, as La<sub>0.5</sub>Sr<sub>0.5</sub>FeO<sub>3</sub> in a Z = 4 cell counts La 2 and Sr 2, its `z` is their greatest common divisor, which is not the formula unit either.
Dividing `weight_fraction` by that `molar_mass` puts one phase per cell and the others per formula unit, and the column still sums to 1.
On a 50/50 wt % mixture of LaFeO<sub>3</sub> and La<sub>0.6</sub>Sr<sub>0.4</sub>FeO<sub>3</sub>, both perovskites with Z = 4, the true composition is 47.8/52.2 mol %, and that route gives 78.5/21.5.
So the per-formula-unit column is reported only when every measured phase's formula unit is known, and is otherwise `None` on every row: one phase on the other basis spoils the comparison for all of them.
A phase with a mixed or partly occupied site withholds it, whatever its counts per cell.
`QuantitativePhaseAnalysis.formula_unit_withheld` names the phase and its counts or occupancies.
`PhaseQuantity.mole_fraction` still stands, and for that pair, both cells holding four formula units, it is the 47.8/52.2 itself.
It counts unit cells, so it equals the mol % of formula units only where every phase's cell holds the same number of them; where the cells differ, declare the formula units.

A solid solution's formula unit is a choice its occupancies cannot express, so declare it: `Phase.formula_units = 4` on La<sub>0.6</sub>Sr<sub>0.4</sub>FeO<sub>3</sub> gives the per-formula-unit column, `z_source` reads `"declared"`, and `molar_mass` follows the declared Z.
A CIF written from the phase states the same Z, with the formula and its weight per that unit.
Reading that CIF leaves `Phase.formula_units` at `None`, so declare it again.
A Z that does not divide the cell's content gives a formula with decimals, such as `Cl1.3333 Na1.3333`.

## One basin

`PhaseQuantity.weight_fraction_stderr` comes from the curvature of χ² where the fit converged.
It describes the basin the fit stopped in, and it cannot see any other.
For most fractions that is the whole story, and for a trace phase it may not be.

A phase's scale and its peak width trade against each other.
Broadened far enough, a weak phase's peaks become a hump the background can share, and its scale can then grow with almost no change in χ².
Along that ridge χ² can hold separate basins at nearly the same value.
Each basin has ordinary curvature, so each gives a tight esd, and the fit reports whichever it reached.
The case was first measured on a laboratory in-situ series, where one pattern admitted three basins at almost the same Rwp and the fit flagged nothing.

No quantity measured at one point sees this, because every basin looks healthy from inside.
The check is a scan along the width, and `Refinement.profile_fraction` runs it.

1. It pins one of the phase's width terms at a series of values, from no sample broadening up to a peak width of half the fitted range.
2. At each value it refits everything else, starting from where the previous value finished.
3. It reads the phase's weight fraction and the data's χ² at every point.

<!-- api-doc: no-exec — needs a fitted multi-phase refinement; tests/test_qpa_multimodal.py runs this call -->
```python
profile = ref.profile_fraction(data, "CaF2")
print(profile.range_low, profile.range_high, profile.excess)
for d in profile.diagnostics:
    print(d.code, d.message)
```

The axes are the phase's own `lor_strain`, `lor_size`, `gauss_strain` and `gauss_size`, each one that was free in the last fit, and never its scale.
`axes=` names them instead, and `fwhm=` sets the grid as the phase's own FWHM in degrees 2θ at the middle of the fitted range.
The default grid is 0 and then 11 values evenly spaced on a log scale from 0.01° to half the fitted span.
Further refits between those widths follow the dips in χ² that could come under the cut, or below the lowest χ² found.
Others then find the widths where the range ends, each to 1 % of the cut or 0.25 % of the range.
A stretch whose fractions lie inside the range keeps the ends the grid gave it.
Whether a dip could come under the cut is judged from the slopes beside it, so a narrow one can be missed.
A point with χ² below both its neighbours' and above the cut is such a dip, and a `fwhm=` grid around it measures it.
One width term costs 12 to 20 refits on a phase with one answer, and can cost more on a phase with several.
A grid you give in `fwhm=` is run as it stands.
Every refit runs on a branch, so the working state and `Refinement.result_` are left as they were.
The call runs in Rietveld mode only, after a fit.
It refuses a phase name it does not know, a path that is not one of the phase's width terms, a tied width, an empty or non-finite grid, a phase none of whose width terms was free, and a phase whose scale the last fit did not refine.
At a fixed scale every refit reads the fraction off the value you gave, which would pass for a confirmed esd.

A refit at a pinned scale could reach the hump basin only by broadening the phase until the data cannot see it.
At that point the stage holds the phase's structure ([Held parameters](refinement.md#held-parameters)), so a scan along the scale would stop short of the basin it is looking for.

A point is admissible when its χ² is within {{ FRACTION_PROFILE_DCHI2 }} × χ²<sub>red</sub> × f² of the lowest χ² the profile found, with f the fit's `Statistics.esd_inflation`.
That is the 95 % Δχ² for one parameter, scaled by the two factors every esd already carries.
On a single well-behaved minimum it reproduces W ± 1.96 esd.
On the test suite's control pattern every admissible fraction stayed within 0.72 of that interval's half-width.

`FractionProfile` is the answer.

| Field | Holds |
|---|---|
| `FractionProfile.phase` | the phase's name |
| `FractionProfile.phase_index` | its position in the structure |
| `FractionProfile.axes` | the width paths that were pinned |
| `FractionProfile.weight_fraction` | the fit's fraction, copied from its row |
| `FractionProfile.weight_fraction_stderr` | the fit's esd, or `None` |
| `FractionProfile.points` | one `FractionProfilePoint` per pinned value |
| `FractionProfile.chi2_fit` | the fit's own data χ², not reduced |
| `FractionProfile.chi2_best` | the lowest data χ² found, the fit's included |
| `FractionProfile.delta_chi2_cut` | the admissibility cut, in χ² |
| `FractionProfile.fit_admissible` | whether the fit's own point is within the cut |
| `FractionProfile.range_low`, `FractionProfile.range_high` | the smallest and largest admissible fractions |
| `FractionProfile.excess` | the farthest admissible fraction from the fit's, in units of 1.96 esd, or `None` without an esd |
| `FractionProfile.diagnostics` | the `QPA_FRACTION_RANGE` record, wherever `FractionProfile.excess` is defined |

| Field | Holds |
|---|---|
| `FractionProfilePoint.axis` | the width path pinned |
| `FractionProfilePoint.value` | its value, in its own unit |
| `FractionProfilePoint.fwhm` | that value as the phase's FWHM at mid-range, in degrees 2θ |
| `FractionProfilePoint.admissible` | whether the point is within the cut |
| `FractionProfilePoint.weight_fraction` | the fraction the refit reached |
| `FractionProfilePoint.chi2` | its data χ² |
| `FractionProfilePoint.delta_chi2` | its distance above `FractionProfile.chi2_best` |
| `FractionProfilePoint.rwp` | its Rwp |
| `FractionProfilePoint.status` | how the refit ended: `converged`, `max_iter` when it used all its evaluations, or `chi2_out_of_reach` when it was given up because the rest could not have brought χ² under the cut |
| `FractionProfilePoint.error` | why a refit raised, with the numbers left `None` |
| `FractionProfilePoint.node_id` | the history node the refit recorded |

A refit that did not converge leaves an upper bound on χ² at its width.

The range is an inner bound.
Each admissible point's fraction is inside the 95 % profile interval for W, so a finer grid can only widen it.
When `FractionProfile.fit_admissible` is `False`, a pinned refit found χ² lower than the fit's by more than the cut, so the fit did not reach the lowest basin along this ridge.

Every profile of a fit with an esd carries a [`QPA_FRACTION_RANGE`](diagnostics-refinement.md#qpa_fraction_range) info record.
It names the range and the widths that produced it, and its value is `FractionProfile.excess`, the farthest admissible fraction's distance from the fit's in the esd's 95 % half-widths.
Below 1, the profile confirms the esd: that control reached 0.72.
Well above 1, the fraction is not determined by this pattern, whatever its esd says, so quote the range rather than the point, once the fit is admissible (when `FractionProfile.fit_admissible` is `False` the suggestion first names an unmodelled background or broad feature as the reading, because a range computed on a fit that did not reach the lowest basin is not a range of the fraction): the synthetic trace below reached about 99.
Before 1.10 the record was the warning `QPA_FRACTION_UNDETERMINED`, which fired only past an excess of 2, a number chosen rather than measured.
The basins separate only on information the fit does not have: a width held at a value the specimen justifies, a background that can take the hump itself, or more counts on the phase's strongest lines.

The synthetic trace is LaB₆ with 1 wt % CaF₂ and a small amorphous hump under a six-term Chebyshev background, in `tests/test_qpa_multimodal.py`.
The fit reports CaF₂ at 0.93 ± 0.33 wt %, and the profile admits everything from 0.93 % to 77.1 %, in two basins separated by a barrier the data can see.

A wrong Z·M·V is a different failure.
A wrong site multiplicity or a wrong space-group setting ([`SITE_SNAPPED_TO_SPECIAL_POSITION`](diagnostics-structures.md#site_snapped_to_special_position), [`SPACE_GROUP_SETTING_ASSUMED`](diagnostics-structures.md#space_group_setting_assumed)) moves the Z·M·V factor of one phase by a fixed multiple, at unchanged Rwp.
A width profile cannot see that, and it finds only the case where the pattern admits several fractions at once.

### A profile that confirms the esd

A profile that confirms the esd does not establish that the phase exists.
The profile tests whether the pattern admits other fractions, and it cannot test whether the intensity the phase took is its own.
A phase that is not in the specimen, with lines close to another phase's, can take intensity the model lacks, such as a broad component under the other phase's lines.
It then reports a fraction with an ordinary esd, [`PHASE_UNCONSTRAINED`](diagnostics-refinement.md#phase_unconstrained) stays silent because the phase's lines do carry intensity, and the profile stays inside the esd.

Issue #1213 measured this on rietx's own simulated data.
The specimen was LaB₆ alone, with a broad LaB₆ component the model lacked, and the model added a cubic perovskite whose lines lie within 0.3 % of LaB₆'s.
The fit reported the absent perovskite at 17.7 ± 2.2 wt %, with a [`BOUND_HIT`](diagnostics-refinement.md#bound_hit) and a high `Identifiability.background_absorption`, and its profile reached an excess of 0.31 with the fit admissible.
A real CaF₂ phase at 3 nm in the same family reads as high, and draws `BOUND_HIT` under the same bounds, so every single-fit rule the issue tested either fired on both or missed the absent phase.

The check that separated them is a rival model.
Add a broad copy of the phase whose lines coincide (here a second LaB₆ phase with a small size seeded), free its scale and its size, and refit.
An absent phase that only held the missing component falls to nothing, because the rival describes that component better: 9 of 9 such fits fell to 0.05 wt % or less.
A real phase keeps its fraction: 0 of 15 fits moved.
In the negative runs the rival was the component that generated the data, the most favourable case a rival can be.
These counts come from one synthetic family, LaB₆ with one cubic minor phase under a laboratory Cu Kα source, and are untested beyond it.
`tests/test_qpa.py` carries the issue's four cases as fixtures (the rival-model refits are not among them).

## Fractions at given values

`Refinement.qpa(data)` gives the weight fractions at the values the refinement holds, with no fit (WP-2073).
It reads `Refinement.structure` as it stands, whether a fit, `Refinement.set_values` or your own typing put the values there, and it compiles `data` to find which phases have a reflection in range.
That range is the last fit's, or the whole pattern before a fit, unless `two_theta_limits`, `tof_limits` or `d_limits` gives another.
A phase with no reflection in it has no fraction, even where you set its scale by hand after the fit: pass a range that holds one of its reflections.
`data` can be a time-of-flight bank's pattern, whose `intensity_basis` must be stated.
`Refinement.result_` and the history are untouched, and the answer is a `QuantitativePhaseAnalysis`.
`Refinement.set_values` refuses a tied path, such as a cubic `cell.b` that follows `cell.a`, so `values` names untied paths only: set the source of a tie, and the tie follows.

<!-- api-doc: no-exec — needs a pattern and a refinement; tests/test_qpa.py runs this call on issue #1213's real weak case -->
```python
ref = rx.Refinement(structure, instrument)
ref.set_values(values)
qpa = ref.qpa(data)
print(qpa.phases[1].weight_fraction)         # the fit's fraction at these values, bit for bit
print(qpa.phases[1].weight_fraction_stderr)  # None: no covariance was given
```

With no covariance every esd is `None`.
An esd on a fraction comes from the covariance of the scales a fit refined, and nothing here refined one.
Pass `scale_cov` to propagate one: the covariance of the scales of the phases that have a reflection in range and a Z·M·V (a Pawley phase has none), in phase order, square.
The esds are then propagated through the whole of it, correlations included.
The covariance that marginalises the background and every other parameter is a fit's own, and its `result.qpa.scale_cov` is that block in this shape (`scale_cov_paths` names the rows), so `ref.qpa(data, scale_cov=result.qpa.scale_cov)` at the fit's values gives the fit's own esds.
A block from a solve that held them drops the scales' correlations with them, and an esd then moves by ×0.71 to ×1.15, in both directions.
`QuantitativePhaseAnalysis.esd_basis` says so wherever `scale_cov` gave an esd, and the QPA table repeats it.

`PhaseQuantity.support_sigma` and `PhaseQuantity.conditional_on` stay `None` on these rows: they are measurements of a fit's answer stage.

`Refinement.qpa` raises `ValueError` where there is no fraction to form, and the message says which case holds.
The cases are a model with no phase, a `data` range that holds no reflection of any phase, and scales whose Σ S·ZMV is not positive, with the scales at or below zero named.
A fit reports the same cases inside its result instead (`QPA_UNAVAILABLE`, `QuantitativePhaseAnalysis.unmeasured_phases`), because there QPA is one field of an answer.

A plan of one empty stage gives the same fractions inside a full `RefinementResult`, with statistics and diagnostics, when you want those.
`Refinement.fit` with `rx.RefinementPlan(stages=[rx.Stage("evaluate", [])])` evaluates the model where it stands, with 0 free parameters, and its esds are `None` for the same reason.
Each row's `PhaseQuantity.conditional_on` names its scale there, because the fit refined none.
`Refinement.run_stage` with an empty stage does not do this on a refinement that has already fitted: it continues the previous fit's free set, so the values you set are refitted away.
`Refinement` copies the `Structure` it is given, so the values live on `Refinement.structure`, while your own `Structure` still holds what you built it with.

## Scope

`QuantitativePhaseAnalysis.crystalline_only` is `True` on every result.
The fractions are of the modelled crystalline content, renormalised across the phases in the model, so they sum to 1 whatever is missing.
In the three-phase mixture above they sum to 1 to nine decimal places.

Two things therefore do not show as a shortfall:

- an amorphous fraction, such as glass, a poorly crystalline binder or an X-ray amorphous gel, which the crystalline phases absorb in proportion;
- a crystalline phase you did not put in the model, whose intensity is shared out among the phases you did.

Neither is visible in the fractions, because both leave a set that sums to 1.
The fit shows them.
An amorphous fraction is a broad hump the background has to absorb, and a missing phase is a set of peaks with no tick under them, which the report's Layer 0 names ([The fit report](report.md)).

Quote a fraction as a share of the crystalline content: 57.3 % corundum is wrong if the specimen is 20 % glass, while 57.3 % of the crystalline content is right either way.

### A phase with no reflection in the fitted range

A phase none of whose reflections lies in the fitted range has no fraction: its `weight_fraction` and esd are `None`, and `QuantitativePhaseAnalysis.unmeasured_phases` names it.
Its scale's column is zero at every value, so the stage holds the scale at the value you handed in, under every solver, and a fraction read off it would be that start value.
The other fractions are normalised over the phases seen in range, so they sum to 1 without it.
They are relative to those phases, not to the crystalline content: a specimen known to hold the unmeasured phase has no absolute fractions from this range.
[`PHASE_UNCONSTRAINED`](diagnostics-refinement.md#phase_unconstrained) says so, and so do the QPA table's caveats.
The Brindley correction is skipped while a phase is unmeasured, with that reason in `microabsorption_skipped`, because its mixture-average µ needs every phase's fraction.
A phase with no line wants a wider range; one whose scale a stage held (a refined zero shift moved a line into range afterwards) wants a start where a reflection is already in range, so its scale refines. Either may be taken out of the model.
Internal-standard and amorphous quantification, spiking a known weight of a known phase and solving for the rest, is not implemented.

### A phase fitted by Pawley

A phase with `Phase.intensities = "pawley"` has no fraction either: its intensities are refined one per reflection, so its scale is fixed and no structure gives its Z·M·V.
`QuantitativePhaseAnalysis.unmeasured_phases` and `structure_free_phases` both name it.
The other fractions are relative among the phases fitted from a structure.
For a fraction of the Pawley phase, fit it from a structure, or calibrate its cell mass as the next section describes.
Where the phase states a cell and no atoms, `PhaseQuantity.cell_mass`, `PhaseQuantity.zmv` and the composition are `None` too.

### A phase with no known structure (PONKCS)

A phase that indexes but has no published structure can still carry a weight fraction, by the method of Scarlett and Madsen {cite}`scarlett2006`, known as PONKCS (partial or no known crystal structure).
Its intensities are extracted once, held as a table of |F|², and scaled as one entity.
The missing cell mass is calibrated on one mixture of known composition that also holds a standard of known structure {eq}`corr-ponkcs`.
The method needs a specimen in which the phase is pure or the main phase, a mixture in which the phase and the standard can both be measured, and an unknown that does not vary much from that specimen.

Three fits make the calibration, and every later mixture is then an ordinary Rietveld fit.

<!-- api-doc: no-exec — it refines a three-phase mixture three times -->
```python
corundum.intensities = "pawley"
ref = rx.Refinement(rx.Structure(phases=[corundum, zincite, fluorite]), instrument)
ref.fit(mixture_e, plan=plan)                 # 1. extract corundum by Pawley
held = ref.extracted_phase("corundum")        # 2. hold its intensities as |F|²
ref = rx.Refinement(rx.Structure(phases=[held, zincite, fluorite]), instrument)
ref.fit(mixture_e, plan=plan)                 # 3. its scale refines
cal = ref.calibrate_cell_mass("corundum", standard="zincite",
                              weighed={"corundum": 55.12, "zincite": 15.25})
print(cal.cell_mass, cal.stderr)
phases = [cal.calibrated_phase, zincite, fluorite]   # fit any other mixture
```

`Refinement.extracted_phase` returns a copy of a phase the last fit extracted, with `Phase.intensities` set to `"extracted"` and its table in `Phase.extracted_intensities`.
Each refined intensity is divided by the phase's scale and by what a Rietveld phase multiplies |F|² by on the primary line: the multiplicity, the Lorentz-polarisation factor, the specimen absorption and the surface roughness.
At the extracting fit's values the held phase draws the same pattern, and from then on its scale, cell and widths refine while the table stays fixed.
Its atoms and its extinction are force-fixed.
The table holds the specimen's texture, so the copy drops the phase's extinction, preferred orientation and texture blocks, which the extracting fit never applied.
The table covers the reflections whose peaks lay on that fit's data, so one wholly inside an excluded region has no row.
A later fit with a point within half a FWHM of the centre of a reflection the table lacks is refused, naming it.
One that reaches only its flank draws it at zero, and the reflection table leaves its `ReflectionRow.f_squared` and `ReflectionRow.intensity` empty.
A negative refined intensity, which an unresolved overlap can leave, is held at zero with a warning.

`Refinement.calibrate_cell_mass` reads the last fit, which must hold the phase with its intensities extracted and its scale refined, beside `standard`, a phase fitted from its structure.
`weighed` gives the weighed amounts of at least those two phases, in any one unit, since only their ratio enters.
It returns a `CellMassCalibration`:

| Field | Holds |
|---|---|
| `CellMassCalibration.phase` | the phase calibrated |
| `CellMassCalibration.standard` | the standard of known structure |
| `CellMassCalibration.weight_ratio` | W<sub>α</sub>/W<sub>s</sub>, from `weighed` |
| `CellMassCalibration.cell_mass` | the calibrated (ZM)<sub>α</sub> {eq}`corr-ponkcs`, on the table's scale |
| `CellMassCalibration.stderr` | its esd from the fit, or `None` |
| `CellMassCalibration.scale` | S<sub>α</sub>, the phase's refined scale |
| `CellMassCalibration.scale_standard` | S<sub>s</sub>, the standard's refined scale |
| `CellMassCalibration.zmv_standard` | (ZMV)<sub>s</sub>, from the standard's atoms and refined cell |
| `CellMassCalibration.cell_volume` | V<sub>α</sub>, from the phase's refined cell, in Å³ |
| `CellMassCalibration.calibrated_phase` | the phase with the constant written into its table |

The esd goes through the calibration fit's covariance of both scales, both cells and the standard's occupancies.
It is the fit's precision alone, so the weighing's error is not in it.
In a later mixture the constant is an input shared by every mixture calibrated with it, so `PhaseQuantity.weight_fraction_stderr` leaves its esd out.
`PhaseQuantity.weight_fraction_calibration_stderr` reports that part beside it {eq}`corr-ponkcs-share`.
In a mixture every measured phase carries one, the standard and the other phases too, because the fractions divide by a sum that holds the calibrated phase.
For the calibrated phase it is W(1 − W)·σ(c)/c, and for each other phase W<sub>α</sub>·W<sub>p</sub>·σ(c)/c.
It is `None` on every phase when no calibrated phase is measured, or when the calibration recorded no esd.
On CPD sample 1, with corundum calibrated on 1e, the constant's esd is 1.8 % of its value.
On the four mixtures holding 27-55 wt % corundum, corundum's share is then 0.35-0.45 wt %, about the size of its 0.30-0.37 wt % esd from the scales.
The constant has no physical meaning and belongs to the table it was calibrated against, so a table extracted again needs a new calibration.
A calibrated phase reports `PhaseQuantity.z` and `PhaseQuantity.molar_mass` as `None`, and since it carries no composition, the Brindley correction is skipped with that reason.

## Microabsorption

A strongly absorbing coarse phase hides the inside of its own particles, so its intensity is suppressed against a weakly absorbing phase and its weight fraction comes back low.
This is the Brindley microabsorption effect {cite}`brindley1945`, {eq}`corr-brindley`.

The correction needs a particle radius for every phase, and the pattern cannot give one.
Set `Phase.particle_radius_um` on every phase from a micrograph or a particle-size measurement.
Profile broadening measures a coherent domain size, which is not a particle size ([Size and strain](derived.md#size-and-strain)).
With no radius on any phase the correction is not attempted.
With a radius on some phases but not all, it is skipped, `QuantitativePhaseAnalysis.microabsorption_skipped` says why, and [`MICROABSORPTION_SKIPPED`](diagnostics-corrections.md#microabsorption_skipped) is reported.

µ comes from the pattern's own radiation.
An X-ray pattern reads the McMaster photoabsorption table by element, and a constant-wavelength neutron one reads the Sears (1992) cross-sections by nuclide, the same two tables the capillary µR estimate uses.
A source with neither skips the correction and says why.
A nuclide in the structure (`D`, `2H`, `7Li`) enters the cell mass at its own mass: 2.0141 for ²H, and the mass number otherwise, within 0.26 % of the nuclide's mass above A = 4.

When the correction runs, `QuantitativePhaseAnalysis.microabsorption` records what it assumed.

| Field | Holds |
|---|---|
| `MicroabsorptionCorrection.method` | `"brindley_sphere"` |
| `MicroabsorptionCorrection.wavelength` | the primary emission line µ was evaluated at, in Å |
| `MicroabsorptionCorrection.mu_mean_cm` | the volume-weighted mean attenuation of the solid mixture, in cm⁻¹ |

The corrected fraction is reported beside the uncorrected one and never replaces it.
`PhaseQuantity.weight_fraction` stays the uncorrected Hill-Howard number, and `PhaseQuantity.weight_fraction_corrected` sits beside it.
The esd belongs to the uncorrected fraction.
The corrected one inherits the uncertainty of the radii you supplied, which dominates and is not statistical, so the statistical esd does not apply to it.

### The Brindley regime

Brindley's treatment is derived for fine to medium powders, µ·D ≤ 0.1 with D the particle diameter, so µ·R ≤ {{ BRINDLEY_MU_R_FENCE }}.
Past that the expression is used outside what it was derived for, and [`BRINDLEY_OUTSIDE_REGIME`](diagnostics-corrections.md#brindley_outside_regime) names the phases.
`PhaseQuantity.mu_r` travels with the answer for that reason.

Sample 4 of the round robin was designed to fail on microabsorption: corundum, magnetite and zircon, weighed at 50.46, 19.64 and 29.90 wt %.
With order-of-magnitude radii of 0.5, 5.0 and 1.5 µm and the same protocol, the fit reaches Rwp 0.279 and gives:

| Phase | µ (cm⁻¹) | µR | τ | W (%) | Error | Corrected (%) | Error |
|---|---|---|---|---|---|---|---|
| corundum | 125.8 | 0.006 | 1.009 | 74.60 | +24.14 | 70.96 | +20.50 |
| magnetite | 1134.8 | 0.567 | 0.520 | 4.56 | −15.08 | 8.42 | −11.22 |
| zircon | 379.8 | 0.057 | 0.969 | 20.84 | −9.06 | 20.63 | −9.27 |

The table makes three separate statements.
The uncorrected errors have the microabsorption shape: the two absorbing phases suppressed and the weakly absorbing one inflated.
The correction moves the two extremes toward the weighed values and leaves zircon slightly worse, which is the shape of a correction applied outside its regime.
`BRINDLEY_OUTSIDE_REGIME` fires on magnetite (µR = 0.567) and zircon (µR = 0.057), so the corrected numbers arrive labelled as not quotable.
A corrected fraction still 11 wt % from the weighed value is evidence that this specimen needs a different preparation.

## Writing the table

`Refinement.write_qpa_table` writes the table to a CSV file, or a tab-separated one for a `.tsv` or `.tab` suffix ([Exports and derived tables](exports.md)).
The file opens with `#` comment lines stating the crystalline-only scope and, where they apply, that the fractions are correlated, why no mole fraction per formula unit is given, and the microabsorption correction or why it was skipped.
After `phase`, its columns are the `PhaseQuantity` fields of the same names, with `_esd` for `_stderr`, and a value the fit does not have is an empty cell.
The calibration's esd has a column of its own, `weight_fraction_calibration_esd`, because `weight_fraction_esd` leaves it out.
`element_counts` is one cell in the form of a CIF's `_chemical_formula_sum`, such as `Fe4 La2.4 O12 Sr1.6`, but counts the atoms in one unit cell at the refined occupancies.
A joint fit reports a `QuantitativePhaseAnalysis` per pattern on `PatternResult.qpa`, and a series reports one per pattern on `SeriesEntry.qpa`.
`SeriesResult.qpa_trajectory` turns one phase's fraction into a trajectory across the series ([Sequential refinement](series.md)). `QPATrajectory.support_sigma`, `QPATrajectory.conditional_on` and `QPATrajectory.unconstrained` give, per point, the phase's `PhaseQuantity.support_sigma`, its `PhaseQuantity.conditional_on` as the row carries it (`None` stays `None`, distinct from an empty list) and whether the pattern carried `PHASE_UNCONSTRAINED` on it. A point whose pattern held the phase's structure is kept and marked, not dropped: that hold leaves the scale free, so the fraction is still measured. Where you fixed the scale yourself, `QPATrajectory.conditional_on` names it. No threshold decides the mark. A finding marks the point when a path it names is the phase's own or is on the row's `PhaseQuantity.conditional_on`, so a held variable driving the phase's cell, which the finding names alone, marks it too.
The other fields of the row come per point as well, `None` where that pattern has none.
`QPATrajectory.mole_fraction`, `QPATrajectory.mole_fraction_stderr`, `QPATrajectory.mole_fraction_formula_unit` and `QPATrajectory.mole_fraction_formula_unit_stderr` are percentages, as the weight fraction in `QPATrajectory.value` is.
`QPATrajectory.weight_fraction_calibration_stderr` is in the unit of `QPATrajectory.stderr`, and `QPATrajectory.cell_mass_calibration` names the calibration.
That constant is one number for the whole series, so its error moves every point together and does not scatter them.
`QPATrajectory.element_counts` gives the atoms per unit cell at each point's refined occupancies.
