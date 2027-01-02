(sec-magnetic-solution)=
# Magnetic solution

[`solve_magnetic`](magnetic.md#solve_magnetic) returns a `MagneticSolution`.
Like the verb, it is {ref}`provisional by declaration <provisional-by-declaration>`: the ranking criterion is expected to change.
Its fields come first, then those of a `MagneticTrial`, one per class of models the powder cannot separate, and of a `MomentRow`, one per magnetic site.

## The solution

| Field | Is | Reads as |
|---|---|---|
| `MagneticSolution.verdict` | `"solved"`, `"abstained"` or `"nothing to solve"` | the third is an answer about the specimen |
| `MagneticSolution.reason` | why, in a sentence | never empty |
| `MagneticSolution.criterion` | the ranking rule, stated | the same string every run |
| `MagneticSolution.best` | the winning `MagneticTrial`, or `None` | `None` for every verdict but `"solved"` |
| `MagneticSolution.margin` | the winner's ΔBIC over the best other eligible class | `None` with no winner or no second eligible class; above the tie width otherwise |
| `MagneticSolution.phase`, `MagneticSolution.space_group` | the phase solved | |
| `MagneticSolution.sites` | the sites given a moment | |
| `MagneticSolution.k` | the propagation vector used, as three rationals | `None` when the run stopped before choosing one |
| `MagneticSolution.k_route` | how it was chosen | `"forbidden lattice points"`, `"satellite ranking"` or `"given by the caller"`; `"nothing to solve"`, `"no candidate k"` or `"no satellite arm"` when none was |
| `MagneticSolution.k_reason` | why that k, in a sentence | separate from `reason`, which is the verdict's |
| `MagneticSolution.k_candidates` | the ranked vectors, as (spelling, matched, satellites in range) | empty when the satellite step did not run |
| `MagneticSolution.k_trials` | one `KTrialSummary` per vector refined in full, best first | one row unless a runner-up indexed as many peaks within 0.5° of the winner's worst offset |
| `MagneticSolution.n_residual_peaks` | positive residual peaks of the nuclear fit | before the sort; this and the three counts below are `None` when you pass `k=`, since nothing was counted |
| `MagneticSolution.n_on_nuclear_lines` | those on a calculated reflection | not scored |
| `MagneticSolution.n_on_forbidden_lattice_points` | those at a systematic absence | the k = 0 signature |
| `MagneticSolution.n_unexplained` | those at neither | the only ones a k is needed for |
| `MagneticSolution.trials` | one `MagneticTrial` per class: the eligible ones best first, then the rest | refusals and unsupported models included |
| `MagneticSolution.tied` | the class indices inside the tie width | one entry when the verdict is `"solved"` |
| `MagneticSolution.tie_width` | the ΔBIC below which two classes are tied | |
| `MagneticSolution.d_min` | the d limit the classes are a statement about | |
| `MagneticSolution.nuclear_rwp`, `MagneticSolution.nuclear_gof` | the reference fit's agreement | |
| `MagneticSolution.nuclear_r_magnetic` | the reference's own magnetic-only R | near 1 on a nuclear model that explains none of it; the scale every `MagneticTrial.r_magnetic` is read against |
| `MagneticSolution.n_magnetic_channels` | channels in that region | zero makes `r_magnetic` `None` |
| `MagneticSolution.caveats` | what the run wants you to know, as sentences | includes the N/f² count ΔBIC charged, with N and f |
| `MagneticSolution.diagnostics` | structured diagnostics | [`K_VECTOR_UNSEPARATED`](diagnostics-structures.md#k_vector_unseparated), [`MAGNETIC_SUBGROUP_PREFERRED`](diagnostics-structures.md#magnetic_subgroup_preferred) and the assumed ion and g among them |
| `MagneticSolution.subgroup_audit` | the winner's maximal magnetic subgroups at its k, each refitted from the winner's solution, one `SubgroupAudit` each | empty when k ≠ 0, or when no class already enumerated is a subgroup |
| `MagneticSolution.subgroup_note` | which subgroup beat the winner and by how much, that none did, or why the audit was not run | set on every solved verdict |
| `MagneticSolution.write_magcifs` | writes one magCIF per refined class, the magnetic phase alone in each, and returns the paths | nothing is written unless you call it or pass `cif_dir=` |

| Field | Is |
|---|---|
| `KTrialSummary.k` | the propagation vector, as three rationals |
| `KTrialSummary.matched`, `KTrialSummary.worst_offset_deg` | the satellite step's score for this k; `None` on a route with no scoring |
| `KTrialSummary.best_delta_bic` | the best eligible class's ΔBIC for this k, or `None` |
| `KTrialSummary.n_refined` | how many of this k's classes refined |
| `SubgroupAudit.bns_number`, `SubgroupAudit.label` | which subgroup |
| `SubgroupAudit.n_moment_parameters` | its charged moment count, as a trial's |
| `SubgroupAudit.delta_bic_over_winner` | ΔBIC with the winner as the restricted model; positive favours the subgroup, `None` when it refused or where either χ² is not positive |
| `SubgroupAudit.status`, `SubgroupAudit.refusal` | `"refined"` or `"refused"`, and why |

## Trials

| Field | Is | Reads as |
|---|---|---|
| `MagneticTrial.class_index` | the powder-equivalence class | stable within one run |
| `MagneticTrial.label` | what the table prints | the BNS number with the irreducible representation and direction |
| `MagneticTrial.representative` | the representation and direction refined | the smallest family of the class |
| `MagneticTrial.members` | every candidate in the class | more than one is the finding |
| `MagneticTrial.site` | the site whose representation produced it | |
| `MagneticTrial.irrep`, `MagneticTrial.direction` | the labels, such as `S2` and `(a)` | |
| `MagneticTrial.bns_number`, `MagneticTrial.uni_number`, `MagneticTrial.msg_type` | what spglib recognised the operator list as | `"unidentified"` and `None` are answers, not errors |
| `MagneticTrial.free_amplitudes` | the representative site's amplitudes before any data | per site; `n_moment_parameters` is the whole model's count |
| `MagneticTrial.determinable_amplitudes` | how many of them a powder to `d_min` can determine | the deficit is the flat directions; `None` on a refused trial |
| `MagneticTrial.status`, `MagneticTrial.refusal` | `"refined"` or `"refused"`, and why | a refusal such as a magnetic orbit that cannot cover the nuclear one |
| `MagneticTrial.fit_status`, `MagneticTrial.reference_status` | the trial fit's status and its nuclear reference's, after the continuations | anything but `"converged"` lists the trial and leaves it out of the ranking |
| `MagneticTrial.stopped_short` | which of the two stopped short, in words | `None` when both converged |
| `MagneticTrial.rwp`, `MagneticTrial.gof` | the trial's own agreement | context, never the ranking key |
| `MagneticTrial.delta_bic` | the ranking quantity | positive favours the magnetic model; `None` on a refused class, and where either χ² is not positive |
| `MagneticTrial.r_magnetic` | the magnetic-only R | read against `MagneticSolution.nuclear_r_magnetic` |
| `MagneticTrial.n_moment_parameters`, `MagneticTrial.n_free_parameters` | the moment parameters the ΔBIC charges, held rows included, and the whole free count | `None` on a refused trial |
| `MagneticTrial.moments` | one `MomentRow` per site with a moment | |
| `MagneticTrial.held` | the parameters the stage held | a direction here was not measured |
| `MagneticTrial.supported` | whether any site, degenerate pair or mixed position passed the support test | false disqualifies the trial |
| `MagneticTrial.anti_translation_drift` | how far a supercell refinement left its own group, μ<sub>B</sub> | zero is the pass; `None` for k = 0 |
| `MagneticTrial.n_starts` | the starts the moment stage ran from | one per magnetic site plus the equal-magnitude one; 1 for a single site |
| `MagneticTrial.n_minima` | how many places the starts stopped, two counted apart when some site's \|m\| differs by more than `SOLVE_MINIMUM_MODULUS_SIGMA` combined esds at the ranking's windows, a site without an esd counting apart unless both starts removed its moment | more than one means a single start could have reported another answer; one does not show a single minimum, only that `n_starts` starts agreed. Measured on synthetic k = 0 neutron P n m a sets only |
| `MagneticTrial.minima` | one `MomentMinimum` per place the starts stopped, lowest χ² first | the first is the start `moments` continue from; `moments` are after the winner's closing stage, so their \|m\| and esds differ slightly from this entry's; `None` on a refused trial |
| `MagneticTrial.start` | which start won | `"flat"` or `"<site> only, then released"` |
| `MagneticTrial.from_leader` | a `RivalDifference`: how far this class's calculated pattern is from the leading class's, in the channels left out and in the fitted ones | `None` on the leading class and a refused one, and on every class when no channel was left out, no class is eligible, or the comparison failed (a caveat says why) |
| `RivalDifference.leader` | the `class_index` compared with | the eligible class with the highest ΔBIC, also on a tie |
| `RivalDifference.left_out`, `RivalDifference.fitted` | Σ((y<sub>rival</sub> − y<sub>leader</sub>)/σ)² over the channels left out and over the fitted ones, phases only | read one against the other; neither is a χ² or a ΔBIC |
| `RivalDifference.n_left_out`, `RivalDifference.n_fitted` | the channels in each sum | |
| `RivalDifference.reflections` | one `ReflectionDifference` per line with a part of `left_out`, largest first | the parts add up to `left_out`; reflections of one d-spacing are one line, whatever hkl each class lists them under |
| `ReflectionDifference.hkl`, `ReflectionDifference.line`, `ReflectionDifference.two_theta` | the leading class's strongest reflection of that line, the emission line (0 the primary) and where it is drawn, ° 2θ | |
| `ReflectionDifference.left_out` | its part of the sum | a line on which the two classes agree gets almost none |
| `ReflectionDifference.cell_of` | the `class_index` whose cell `hkl` is stated in | the leading class, or this one for a line the leading class does not list |
| `ReflectionDifference.phase` | the phase the line belongs to, by its name in the nuclear fit | equal to `MagneticSolution.phase` for the solved phase; another phase where the two models refined it differently, with its index where two share a name |
| `MomentMinimum.starts` | the starts that ended in this minimum, lowest χ² first | |
| `MomentMinimum.chi2` | the weighted residual sum of squares at the ranking's windows | two entries' ΔBIC is N/f² × ln of their χ² ratio, with f from the class's own best fit in `MOMENT_MINIMA_TIED`; the raw difference is not a ΔBIC |
| `MomentMinimum.moduli` | each moment-carrying site's \|m\| in μ<sub>B</sub>, at the best of the starts | a minimum differing only in directions or relative signs is the same entry |
| `MomentMinimum.esds` | each site's \|m\| esd at the same start, `None` where the fit gave none | the entry's best start's; each entry is more than `SOLVE_MINIMUM_MODULUS_SIGMA` combined esds from every entry above it on some site; the other starts' esds are not kept |
| `MomentMinimum.start_chi2` | every start's χ², in the order of `starts` | a start joins the first entry whose best start it agrees with, so an entry's starts agree with that best start, not necessarily with each other |
| `MomentRow.label`, `MomentRow.ion` | the site and its form-factor key | |
| `MomentRow.magnitude`, `MomentRow.esd` | \|m\| in μ<sub>B</sub> and the modulus's esd | the components carry none |
| `MomentRow.sigma` | \|m\| over its own esd | `None` without an esd |
| `MomentRow.crystalaxis` | the three components | |
| `MomentRow.supported` | the support test for this site | co-sited: the position's; `None` where nothing was tested (no esd, or on a co-sited row no zero-moment refit) |
| `MomentRow.cosited_with`, `MomentRow.cosited_magnitude`, `MomentRow.cosited_magnitude_esd`, `MomentRow.cosited_esd_excludes`, `MomentRow.cosited_delta_chi2_zero` | as on `MomentEvidence` | |
| `MomentRow.unmeasured_directions` | directions the powder average did not determine | a result about the measurement |
| `MomentRow.paired_with` | the other site this modulus is powder-degenerate with | |
| `MomentRow.paired_magnitude`, `MomentRow.paired_magnitude_esd` | the pair's quadrature sum and its esd | the number the powder measures for the pair; `None` without a pair |
| `MomentRow.pair_supported` | the support test on the quadrature sum | each modulus of a degenerate pair fails alone, its esd being the length of the flat direction, so the gate reads this; false for an ordinary row, `None` with no esd |
