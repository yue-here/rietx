# The magnetic search and its result

`solve_magnetic` starts from a converged nuclear fit, enumerates the magnetic models, refines one per class the powder cannot separate, ranks them by a criterion that is not Rwp, and abstains when the top classes tie.
It is {ref}`provisional by declaration <provisional-by-declaration>`: the chain of steps is settled and the ranking criterion is expected to change.
[Magnetic refinement](magnetic.md) gives the satellite evidence it reads, and how a moment and its magnetic space group are stated.

<!-- api-doc: no-exec — it needs a converged neutron refinement -->
```python
import rietx as rx

ref = rx.Refinement(nuclear, instrument)
ref.fit(data, plan="mccusker_structural")

solution = rx.solve_magnetic(ref, data, sites=["Mn1"], ion="Mn3+")
print(solution)
if solution.verdict == "solved":
    print(solution.best.bns_number, solution.best.moments[0].magnitude)
solution.write_magcifs("candidates/")
```

`print(solution)` prints the ranked table.

| Argument | Default | Sets |
|---|---|---|
| `phase` | 0 | the phase to solve |
| `sites`, `species` | every site whose species is a magnetic form-factor key; a site whose species is a bare element that could carry a moment is refused until `ion` states it | the sites that carry a moment, by label or by species |
| `ion`, `g` | the site's species where the form-factor table carries it; g = 2 for a 3d, 4d or 5d ion and the free-ion g for a 4f or 5f ion the species states | the form-factor key and Landé g, one value or a mapping from label or species (one `ion` is read only for the sites `sites` or `species` names, and with neither it is refused where the species of a site taken that way states another ion); a g it had to assume is reported as [`LANDE_G_ASSUMED`](diagnostics-structures.md#lande_g_assumed) |
| `k` | chosen from the satellite evidence | the propagation vector, when a single crystal has given it |
| `top_k`, `k_trials`, `k_tie_width` | 3, 2, 10.0 | how many ranked k to carry, how many to refine in full, and the ΔBIC gap below which two k are not separated |
| `d_min` | 1.5 Å | the d limit the equivalence classes are a statement about |
| `magnitude` | 2.0 μ<sub>B</sub> | the seed modulus |
| `plan` | three stages, `moduli`, `moment` and `all` (`rietx.strategy.magnetic.SOLVE_STAGE_NAMES`) | the stages for every trial and the nuclear reference; they must differ only by the moment paths |
| `tie_width` | 6.0 | the ΔBIC gap below which two classes are tied |
| `generator` | `zone_boundary_candidates` | the candidate k set |
| `nuclear_group` | `"parent"` | the group a k ≠ 0 supercell's atom positions refine under |
| `tie_to_parent` | `False` | hold a k ≠ 0 trial's cell at the parent's and tie together the child Biso of one parent atom, in the trial and its reference, reported as [`SOLVE_B_TIED_PER_PARENT_SITE`](diagnostics-structures.md#solve_b_tied_per_parent_site); a class the parent's group cannot state (a k that lowers the crystal class, say) is held whatever it says. With `False`, `nuclear_group="magnetic"` ranks it untied, and also lowers the nuclear group of the classes the parent's group can state |
| `cif_dir` | `None` | a directory to write one magCIF per refined class into |

## Steps

1. The propagation vector. The satellite evidence sorts the positive residual peaks of the nuclear fit. Peaks on a lattice point the nuclear structure factor forbids are the k = 0 signature and are never scored against a candidate. Otherwise the unexplained peaks are scored against the candidate set, the top vectors are taken, and the rest are kept in `MagneticSolution.k_candidates`. `MagneticSolution.k_route` records the route.
2. The candidates. For each named site, every order-parameter direction of every small irreducible representation with a non-zero multiplicity, each as a magnetic space group in its own cell. A k ≠ 0 candidate is stated in its magnetic supercell, with the anti-centring applied as a constraint on the moment parameters. `MagneticTrial.anti_translation_drift` measures how far the refined structure left its group, and should read zero.
3. One trial refinement per powder-equivalence class. The members of a class are models this pattern cannot tell apart to `MagneticSolution.d_min`. Refining each would give N copies of one answer, so they are named in `MagneticTrial.members` instead, and that they cannot be separated is the finding.
4. The ranking, given in `MagneticSolution.criterion`.

A candidate with more free amplitudes always reaches a lower Rwp, so ordering by Rwp orders by freedom.
The ranking is `MagneticTrial.delta_bic` against a nuclear reference refined under the same stages minus the moment paths, so the two models differ only by the moment block.
The added parameters, `MagneticTrial.n_moment_parameters`, are the rank of the moment rows the trial leaves free, taken over all its sites together before any fit.
A direction a stage held is charged; amplitudes the powder cannot see are not, nor is a moment row the caller's plan never frees (named in `MagneticSolution.caveats`).
The −n<sub>added</sub>·ln N term of ΔBIC charges every extra amplitude {cite}`schwarz1978`, so a nested set of groups reaching one profile ranks smallest group first.
ΔBIC charges N/f² observations in place of the N fitted channels, as `compare_freed` does, with f the Bérar-Lelann factor of the nuclear reference's fit.
Neighbouring channels of one peak share the sign of their misfit, so at the raw count any χ² gain outvotes the parameter penalty.
Before 1.10 the count was N.
On the Cr<sub>2</sub>WO<sub>6</sub> 4 K tutorial pattern f is 3.38, so ΔBIC charges 153 of the 1749 channels, and the winner's lead over the next class falls from 1682 to 143, still far past the tie width.
`MagneticTrial.r_magnetic` is a profile R over the channels the nuclear model puts nothing on, where 1 means it explains none of the intensity there and 0 all of it.
It is reported and ranks nothing.
A supported moment is a condition for winning.
A trial whose every moment fails the support test cannot win whatever its ΔBIC, and neither can one whose ΔBIC is not positive.
When no trial passes both, the verdict is `"nothing to solve"`, or `"abstained"` if no moment has an esd.

Classes whose ΔBIC lies within `MagneticSolution.tie_width` of the leader's are tied on ΔBIC.
A tie is an abstention: `MagneticSolution.tied` names the classes, the verdict is `"abstained"`, and the reason gives each tied class's moment-parameter count and magnetic-only R.
The tied classes come first in `MagneticSolution.trials`, fewest moment parameters first, the order of the convention that reports the highest symmetry the data allow.
Neither the count nor the R ranks them, because ΔBIC already charges each parameter.
Before 1.10 a gap in the magnetic-only R of more than 2 %, and then a smaller parameter count, broke a tie and gave `"solved"`.
The 2 % margin was never measured.
The default width, 6.0, is "strong" on the scale of Kass and Raftery (1995).
A cubic collinear structure gives another abstention: one class, a well-measured modulus and a direction the powder cannot determine, reported in `MomentRow.unmeasured_directions`.

A moment stage over several sites is not convex, and an equal-magnitude start can land in a minimum that is provably not the best, a three-amplitude fit with a worse Rwp than the one-amplitude model it contains.
Compared at such points, the ranking would measure the start.
So every class with more than one magnetic site is refined from each one-site start, the other sites' moments absent, then released, and the best converged minimum is reported.
`MagneticTrial.n_starts`, `MagneticTrial.n_minima` and `MagneticTrial.start` show that sweep, and a class whose starts stopped at more than one place says so in `MagneticSolution.caveats`.
`MagneticTrial.minima` lists every place the starts stopped, with the starts that ended there, its χ², every start's χ², and each site's |m| and esd.
Places are told apart by their moduli, not their Rwp: two starts count apart when some site's |m| differs by more than three combined esds (`SOLVE_MINIMUM_MODULUS_SIGMA`), measured on synthetic k = 0 neutron P n m a sets only.
Two sites related by a translation that leaves the magnetic intensity unchanged at equal Biso can swap moduli for about one unit of χ², so the pattern constrains their sum and difference but not which site carries which: [`MOMENT_MINIMA_TIED`](diagnostics-structures.md#moment_minima_tied) lists the places the starts stopped within the tie width, with the range each modulus spans over them.
Quote the places together, never one alone: the moduli of one place belong together.
Whether two close places are one assignment is not tested.
Only the classes the solve leaves open are read this way, such as the best and those tied with it.
Every start frees the moduli before the directions.
A small moment's direction barely moves the pattern, and the default driver scales every column to the same size, so with both free it took its largest steps along the direction and stopped far from the minimum.

When the fit left channels out, `MagneticTrial.from_leader` says how far each class's calculated pattern is from the leading class's there.
It is a `RivalDifference` with two sums of ((y<sub>rival</sub> − y<sub>leader</sub>)/σ)², one over the channels left out and one over the fitted ones, and the lines with the largest part of the first.
Left out are the excluded regions, the channels outside `two_theta_limits`, and channels dropped for a σ of zero or below.
y is the phases' calculated intensity without the background, since no fitted channel holds the refined background inside a cut.
A sum over the channels left out that is large beside the fitted one means the cut holds lines that separate the two models.
A small sum does not show that the cut was harmless.
It compares two models with each other and neither with the data, so a line that every listed class gets wrong in the same way is not in it.
Nothing is ranked by these numbers and no threshold is applied to them.
In a channel left out, σ never comes from the channel's own counts, since a dead channel's counts are zero.
It comes from the fitted channels: σ² = a + b·y is fitted to them, evaluated at the leading class's calculated intensity on the background interpolated across the cut, and scaled to the median σ² of the fitted channels within 1° of the cut.
A declared hump or a line of a measured blank inside the cut is not in that σ, which makes the sum too large, by up to 2.2 times in the cases tried.
A background of only a few counts also makes it too large: on a simulated pattern with about 4 counts it was 1.3 to 1.9 times the sum at the known σ.

A `plan` that leaves no moment free at its end in some class is refused; `phases.*.atoms.*.moment.dof*` covers every class.

A stage pattern that frees nothing makes the compared models differ from the ones the plan describes, so `solve_magnetic` puts any such pattern in the caveats.
A trial fit or nuclear reference that stops on its iteration budget is continued up to ten times, and one still short is listed and not ranked.

Without a `plan`, the trials and the nuclear reference run no closing stage, so the ranking compares every χ² at the declared stages' windows.
The winner then runs one closing stage from its own fit.
Its moments and their esds, Rwp, GoF and magnetic-only R come from that stage, and a caveat says so.
Its ΔBIC stays the ranking's.
On a synthetic two-site orthorhombic pattern the larger modulus's esd falls from 0.00242 to 0.00151 μ<sub>B</sub>, because the declared windows drop the peak tails.
A `plan` you pass keeps its own `closing_window_tol` for every fit, the winner's included.

`solve_magnetic` refuses a pattern that is not constant-wavelength neutron, a refinement that has not fitted, a phase that already declares a magnetic space group, and a phase that declares a propagation vector.
Everything else, such as no unexplained intensity or a tie at the top, is reported.

The nuclear model it starts from is the one in the refinement you hand it, fitted without a moment.
[How to refit the nuclear model with the moment present](../guides/moment.md) gives two ways to start from a better one.

## The solution

`solve_magnetic` returns a `MagneticSolution`, whose fields are these.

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
| `MagneticSolution.k_trials` | one `KTrialSummary` per vector refined in full | one row unless a runner-up indexed as many peaks within 0.5° of the winner's worst offset |
| `MagneticSolution.n_residual_peaks` | positive residual peaks of the nuclear fit | before the sort |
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
| `MagneticSolution.write_magcifs` | writes one magCIF per refined class and returns the paths | nothing is written unless you call it or pass `cif_dir=` |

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
