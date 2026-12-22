# 7j. The magnetic family: a satellite, a stated moment and the child group it implies

Load it when a magnetic `Diagnostic` fired — from `analyse_moments` on a fit's `FitReport.magnetic` rows, from `solve_magnetic`'s `MagneticSolution`, or from `magnetic_supercell`'s returned statement — when you were handed a magnetic structure to read, or before you read `FitReport.satellites`.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

The magnetic diagnostic family lives in this file and `magnetic-interchange.md`, not in §7's tables (`references/diagnostics.md`; maintainer ruling, issue #286, and its approval of this split, PR #2063): one order-parameter question, kept out of §7. **The channel varies by table**, and each row says which:

* **Moment codes** are about a refined moment (WP-1327) and ride on the report's `MomentEvidence` rows (`analyse_moments`, `FitReport.magnetic`); the **magnetic-width codes** (WP-1343) ride on `result.diagnostics`.
* **Candidate codes** are not on `result.diagnostics` at all: they are on the `SupercellStatement` `magnetic_supercell` returns, because the question — does a Hermann-Mauguin symbol name the child group this cell carries — is settled before a fit exists, the same way a project reader's own codes are.
* The **satellite arm** (WP-1326, `FitReport.satellites`) emits no code at all; its readings are in the next section.
* **Series codes** (WP-1329) ride on a `SeriesResult`, from a series of patterns with a refined moment: the held-moment and onset-bracket codes.
* The **determination verb** (WP-1418, `solve_magnetic`) answers on the `MagneticSolution` it returns, readings and codes in one table.
* **Interchange codes** are about a magnetic structure read from a file (WP-1328) and fire at *import* — pass `diagnostics=[]` to the reader to collect them; they never reach `result.diagnostics`. Their table is in [`magnetic-interchange.md`](magnetic-interchange.md).

## The satellite arm

| reading | what you must not assume, and what to do |
|---|---|
| `SatelliteCandidate.matched` at the top of `SatelliteEvidence.candidates` | Read the top row as the propagation vector. The count has no chance baseline: on the Cr₂WO₆ tutorial set the best zone-boundary k indexes 2 of 6 leftover peaks at 4 K and 2 of 5 at 150 K, where there is no order. Compare `matched` with `n_satellites` (a k with a line everywhere matches by being everywhere) and with the runner-up (the note quotes all three, and calls a tie), then declare the k (`Phase.propagation_vector`) and run a Pawley stage: whether the extraction puts intensity on the satellites is the measurement |
| `SatelliteEvidence.excess_on_absent_lattice_lines` > 0 | Read it as a k = 0 magnetic structure. The points are forbidden only under the group you assumed: a lower nuclear group, λ/2 contamination and an impurity line also put intensity there, and on X-rays magnetism is not a cause at all. Rule those out first; on neutrons, then test a moment model under a k = 0 magnetic space group (§7j above), not a propagation vector, which refuses k = 0 |
| `SatelliteEvidence.excess_on_nuclear_lines` > 0 | Call it magnetic or nuclear from this pattern. A k = 0 structure and a nuclear misfit look alike here; a pattern of the same specimen above its ordering temperature separates them |
| `SatelliteEvidence.radiation == "xray"` | Call intensity at G ± k magnetic. On X-rays it is a superstructure reflection |

## The k-grid machinery

`rietx.indexing.kvector` (WP-1418 M-8, K1a) scores any k you name against the unexplained peaks and enumerates a rational grid by stratum. It ranks nothing; the radius, denominator, strata, band, and the null's exclusion windows, shuffle count, percentile and seed are all yours to pass. A grid record covers the grid points it lists and claims nothing about a k between them.

| reading or code | what you must not assume, and what to do |
|---|---|
| `K_SEARCH_PARTNER` | (info; on `KEquivalents.diagnostics` from `kvector_equivalents`) Choose k over the partner from positions. A near-symmetry of the metric within your `tol` maps k onto a vector no symmetry relates to it, listed in `KEquivalents.rows` as a `partner` with its `metric_deviation`. The map is only near a symmetry, so score the partner's neighbourhood, not the exact image, and keep every k that matches; intensities (a moment or modulation model) or a sharper instrument separate them |

## The determination verb

`rx.solve_magnetic` (signatures: [`api-magnetic.md`](api-magnetic.md)) answers with a `MagneticSolution`, provisional by declaration. Its codes ride on `MagneticSolution.diagnostics`, never on `result.diagnostics`; `MAGNETIC_ION_ASSUMED` and `LANDE_G_ASSUMED` (interchange rows below) arrive there too when the solve had to resolve a site's ion.

| reading or code | what you must not assume, and what to do |
|---|---|
| `MagneticSolution.verdict == "abstained"` | Pick a class from `trials` yourself, or widen `tie_width` until one wins. The leading classes lie inside `tie_width` ΔBIC; `tied` names them, fewest moment parameters first (the highest-symmetry convention's order), and `reason` gives each one's parameter count and R_mag, neither of which ranks them. Report the tie with every tied class, and separate them with data (another temperature, a single crystal) rather than with a threshold. The same verdict with every class **refused** is a statement about what could be modelled, not about the specimen, and `reason` says so |
| `MagneticSolution.verdict == "nothing to solve"` | Read it as a search that failed. No refined class both carries a supported moment (WP-1327's null test) and improves on the nuclear model (ΔBIC > 0), which is the answer for a pattern above its ordering temperature. A class can clear the null test and still be here, so read `reason` for which half failed. On the Cr₂WO₆ tutorial set at 150 K the converged class fails both, its moments at 1e-4 μ_B and ΔBIC −37 (Measured: WP-2002, at N/f²). A trial whose fit still stops on its iteration budget after `SOLVE_MAX_CONTINUATIONS` continuations has `fit_status` `"max_iter"` and is listed, not ranked (Measured: WP-1418, WP-1954) |
| `MagneticTrial.members` longer than one | Report the representative as the structure. The members are models this pattern, to `MagneticSolution.d_min`, cannot separate; quote the class and name them all |
| `MagneticSolution.margin` | Diff `trials[0].delta_bic` against `trials[1]` by hand. `trials` lists the eligible classes and then the rest, so the second row can be an unsupported class with a higher raw ΔBIC; `margin` is over the best *other eligible* class and is `None` on an abstention |
| `MomentRow.paired_with` non-empty | Quote `MomentRow.magnitude` or judge the row by `MomentRow.supported`. The two moduli ride a flat direction and each fails the null test alone; the powder measures `paired_magnitude`, and the gate reads `MomentRow.pair_supported` for it |
| `SOLVE_B_TIED_PER_PARENT_SITE` | (info; only with `solve_magnetic(tie_to_parent=True)`) Coordinates were held as always; the tie covers the cell and Biso only. |
| `K_VECTOR_UNSEPARATED` | (info) Treat the winning propagation vector as settled. `k_trials` holds one row per k actually refined. The code tests the gap of the top two entries against `k_tie_width` ΔBIC (default 10.0) and nothing else, whatever the message says about the satellite step. |
| `MAGNETIC_SUBGROUP_PREFERRED` | (**warning**) Trust the ranked list's top row without reading `MagneticSolution.subgroup_note`. `value` is the margin and the message names both groups. The code reports; it does not change `MagneticSolution.best`. Only a k = 0 winner is audited, and a k ≠ 0 winner's note says the audit was not attempted |

## Mode-amplitude blocks

A child stated on mode amplitudes (`Phase.distortion_modes`) reports per irrep block on `RefinementResult.distortion_totals`; `Refinement.distortion_block_tests` refits with blocks held at 0. Numbers only: no verdict field, and `DISTORTION_LATTICE_SHIFTED` (§7). `distortion_totals` is `None` on a joint fit's result too (its builder writes no per-phase technique field), so `None` there does not mean no modes.

| reading | what you must not assume, and what to do |
|---|---|
| `DistortionTotal.t2` | Turn it into a p against χ²_m. χ² is even in a symmetry-breaking amplitude, so at a zero-truth block T² ≈ 4 × the likelihood ratio and that p is wrong exactly there (Measured: LaMnO₃ Γ null block, p < 0.05 on 0.465 of 400 seeds). Compare the block by a refit, `distortion_block_tests` |
| `DistortionTotal.esd` | Quote A_τ ± esd as a measurement of zero, or read a missing esd as zero. The label says it: linearised, undefined at `a_tau` = 0, Rice-biased below about 2 esd. `None` means not measured |
| `DistortionTotal` between modes of one block | Read a correlation inside one block as physics. It is the basis; `a_tau`, `esd`, `t2` and `collinearity` are basis-invariant; `collinearity_partners` is invariant within the held block only, so a partner that is another block's mode depends on that block's basis |
| `DistortionBlockTest.lambda_p` small | Read it as "the block is present". Λ holds its size on white-noise nulls, but under model misfit it can call a block that absorbs the misfit (Hypothesis: from the design's misfit argument, no public counter-case measured) |
| `DistortionBlockTest.delta_bic` | Hold several blocks one at a time and add the answers. A gain two blocks share is charged twice alone; pass them as one set in `hold` to measure it |
| `DistortionBlockTest.a_det` | Read it as calibrated. On LaMnO₃ white noise it was +2 % (five-mode Γ block), +9 to +12 % (ten-mode zone-boundary block) and +48 % (one mode of a 57-mode P1 child) off the 50 % point at bar 6, and it is uncalibrated on misfit, and it needs your own positive `detectability_probe` (Å) beside the bar: the scaling is leading-order, so the figure depends on it (the three offsets were measured, WP-1419, LaMnO₃ synthetic arms; the dependence on the probe is the leading-order argument, not measured against a second probe) |
| `DistortionRestart.tests_before` | Read a row there as evidence about its block. It stands against a fit the restart proved short of its optimum (a restricted refit cannot lie below the full model's optimum: Kerman et al. 2012, *Acta Cryst.* A68, 222, p. 231); read `DistortionBlockTests.tests` |
| `DistortionBlockTest.delta_bic` ≤ 0 with `lambda_p` ≥ 0.05 | Drop those blocks. Other blocks can carry a real block's intensity (the inclusion step of Kerman et al. 2012, *Acta Cryst.* A68, 222, § 3.5); read its `DistortionBlockTests.reduced_retests` entry, a number, not a ruling |
| `DistortionTotal.primary` `None` | Read it as "not primary". The record's parent operations did not map its reference structure onto itself, so the answer could not be built; the other fields stand |
| `DistortionBlockTests.restarts` non-empty | Read the rows against the fit you passed in. A restricted refit fell below it, so the full fit was refitted; the rows compare against `DistortionBlockTests.restarted_result` |

## Moment codes

| code | what you must not assume, and what to do |
|---|---|
| `LOW_ANGLE_ASYMMETRY_UNCALIBRATED` | (warning) No nuclear-only line lies below the lowest magnetic ones, so an asymmetry refined there is unchecked. `value` is its shift (deg). Follow the suggestion (Measured: Ba₂FeSbSe₅, LaMnO₃, #1090) |
| `MOMENT_PAIR_DEGENERATE` | (info — from `report.magnetic.moment_pair_diagnostics` over `analyse_moments`' rows) Read either site's own `MomentEvidence.magnitude` for a paired row. The pair is `MomentEvidence.paired_magnitude` and `.paired_magnitude_esd`, `paired_with` naming the other site. On a `solve_magnetic` solution the message opens with `class N` (and `k = (…)` off Γ): the pairs of every class tried are listed there, so read the winner's own `MagneticTrial.moments` for its rows |
| `PLAN_FREES_NO_MOMENT` | (**warning**, from the *plan*, before the first stage runs; `where` is each held site's modulus path, then the phase's `scale`, which is not a site: it is there because the moment and the nuclear values share it, and it keeps the level at warning under every purpose the scale reaches; filter `where` for `…moment.dof0` to get the sites) Quote the moment, or the nuclear values fitted beside it: the moment is your start value, with no esd. `mccusker_default` and `mccusker_structural` free none. Use `plan="magnetic_structural"` (moduli, then every moment DOF, then the structural order, the moments free to the end). A moment you `hold` is left out. In a series, `SEQUENTIAL_MOMENT_HOLD` names it as the cause |
| `MOMENT_ANGLE_STATIONARY` | (info — on `result.diagnostics`, from the last stage's `StageResult.moment_angle_tests`) Do not read a `where` angle's missing esd as unmeasured, nor quote it ± an esd. Quote it by its row's `RefinedParameter.interval`, the 95 % profile interval a single fit computes unasked; the message says whether it includes the direction. A joint fit computes none. The other esds stop depending on where the solver stopped (Measured: two-site Pnma moduli 0.031/0.159 → 0.0015/0.0011 μ_B, WP-1929; the intervals cost 20-32 refits an angle, 2.6-16.7 s on 0.2-1.2 s fits, WP-2002). `value` is Δχ²/(χ²_red·f²), under the round's `cut`. The same sites' moduli keep esds that assume the angles sit on the direction, so quote each by its `interval`, computed unasked too (Measured: Mn2 at 0.7 μ_B covered 0.83 with the esd, 0.97 with the profile, #1075; 2.5-11.8 s a modulus). A modulus the message withholds has `interval` `None`: the fit missed its minimum, so refit from the value it gives, never quote the esd |
| `MOMENT_UNSUPPORTED` | (**warning**, on `result.diagnostics`; the FitReport's `MomentEvidence.supported` verdict, `where` the moduli) Do not quote value ± esd, and do not read the moment as small: it is unsupported. Near m = 0 the column vanishes, so the esd is no interval (Measured: m = −8.5e-8 ± 1.7e4 μ_B, `converged`, on a pattern simulated with no moment, #1075). For an upper limit, call `Refinement.profile_interval(data, path)` and quote `.upper` |
| `MAGNETIC_FORM_FACTOR_COMPUTED_TAIL` | (info, `result.diagnostics`; `value` the largest s) Past each row's range (s = 1.5 Å⁻¹ for 3d/4d/actinide rows, 1.2 for rare earths) the form factor is a computed free-ion curve, not peer-reviewed; `approximation_name` on each `MomentEvidence` names every row's footing. Past s = 6 Å⁻¹ every row is refused at compile |

**`RefinedParameter.interval` on a modulus keeps the modulus's sign** where the data cannot see it (one moment site in the phase, or free angles). A modulus on 0 then gets a one-sided interval from 0, with `lower_stop` `"bound"`. Quote it as an upper limit. (Measured: seeds 3, 4, 8 of #1075's repro, 0 to 0.052-0.065 μ_B, where the esd read 1.5e4-2.4e5 μ_B, WP-2060.)

**A held moment direction is not a code.** It is in `StageResult.held` (`…moment.dof1`/`dof2`) and in `MomentEvidence.unmeasured_directions`. Do not quote a held angle as measured: it has no esd because the powder cannot see it (Shirane, *Acta Cryst.* **12**, 282, 1959). On a site whose flat rotation is a combination of the two angles (a uniaxial powder on axes whose frame pole is not the unique axis, e.g. R-3m:R about [111]), the fit first turns the moment about that axis and then holds the azimuth. `StageResult.moment_flat_axes` names the axis and `.moment_turned` records the turn. The reported `crystalaxis` direction is then one of a cone of equally good ones; quote the angle to the axis (the polar esd is its esd), not the direction.

**A small moment's angles may be freed in the stage that frees its modulus.** They barely move the pattern, and an angle the symmetry fixes not at all. Before 1.9 the default LM driver gave them its largest steps, crawled, and read three tiny steps as `converged`. It now keeps each column's largest scale and measures the curvature of a column it cannot see curve. `solve_magnetic` still frees the moduli a stage first (`SOLVE_STAGE_NAMES`). (Measured: the two-site Pnma set with every moment DOF freed together reaches 3.498/0.700 μ_B at χ²_red 1.0574; its released start had stopped at χ² 454 660; WP-1938, WP-1953.)

## Magnetic-width codes

On `result.diagnostics`, from a fit (WP-1343). The terms are `Phase.magnetic_lor_size`/`_strain`, the magnetic component's own Lorentzian width; the turn-on order is `plan="magnetic_width"` (moment with widths at zero → widths beside the converged moment, which keeps refining → both).

| code | what you must not assume, and what to do |
|---|---|
| `MAGNETIC_WIDTH_UNMODELLED` | (**warning**) Quote the refined moment. `value` is the residual's centre-vs-tails sign split at the magnetic-only reflections minus the same split at the nuclear-only ones, in units of its own noise; a wrong instrument profile or background moves both sets and cancels. Fires only while both widths are held at zero. Run `plan="magnetic_width"` |
| `STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT` | (**warning**, from the *plan*, before the first stage runs) Read either number as a measurement of its own quantity. Use the three-step order (`strategy.staged.MAGNETIC_WIDTH_STAGE_PATHS`); silent when the width already has a value |
| `MAGNETIC_WIDTH_UNMEASURED` | (info) Quote a freed width as a magnetic coherence length. `value` = value/esd, against `MOMENT_SUPPORT_SIGMA` (3, the moment's own bar); `None` means back with **no esd**: not measured, never "zero", and the message names the cause it checked (zero magnetic intensity or the zero floor, else none). Expect one of the two terms back this way. Read `MAGNETIC_WIDTH_MOVED_MOMENT` before dropping it |
| `MAGNETIC_WIDTH_MOVED_MOMENT` | (**warning**, from the plan's step-1 and step-3 rungs) Drop a width because it is unmeasured. Quote the released moment and give the width as an upper bound (value + esd) |

## Series codes

On a `SeriesResult` (the series' own `diagnostics`, or a pattern's entry), from a series of patterns whose phase carries a refined moment (WP-1329); a single `fit()` never emits one. The other series codes are in §9b, [series](series.md); the moment trajectory and its onset bracket are described in its *A moment through an ordering transition*.

| code | what you must not assume, and what to do |
|---|---|
| `SEQUENTIAL_MOMENT_HOLD` | Read held patterns as small moments, or plot them as zero. A held `value` is its fit's modulus, judged against its *own* esd, so the trajectory withholds the esd. It fires on `MOMENT_UNSUPPORTED` patterns; a no-verdict one is not held |
| `SEQUENTIAL_MOMENT_ONSET` | (`info`) It is a **bracket** (`MagneticOnset`), its ± half *your pattern spacing*, not a fitted critical temperature; quote it only when no `…_UNRESOLVED` names the site, and not from one pass |
| `SEQUENTIAL_MOMENT_ONSET_UNCHECKED` | (`info`, `direction="both"`) One chain gave no verdict, so the other's onset went unchecked; quote it as one pass's |
| `SEQUENTIAL_MOMENT_ONSET_UNRESOLVED` | (**warning**) Quote no onset for that site; the message says why (stopped early: raise `max_iter`; verdicts switch more than once; chains disagree) |

## Candidate codes

| code | what you must not assume, and what to do |
|---|---|
| `CHILD_GROUP_UNNAMED` | (info — from `magnetic_supercell`, on the returned statement rather than on a `FitReport`; its `where` is `space_group`, relative to the returned phase) Read the child's `space_group` as a symbol. The group is `phase.symmetry_operations`, and every orbit, multiplicity and systematic absence comes from it; the cell's metric constraints come from the closest type's point group and lattice, which are this group's own. Quote the operation list, or the type **with the cell transform beside it**. Such a group has no Wyckoff letter (`site_constraints(...).wyckoff` is empty) and no `SPACE_GROUP_SETTING_ASSUMED` warning, both being properties of a tabulated setting. A published symbol for the same superstructure names a type in some other cell |
| `CHILD_VARY_RESET` | (info — from `displacive_statement`, on the returned statement; `where` names the reset rows as `phases.0.*`) A stated child's free cell rows (under `Phase.parent_cell`) and moved atoms' x, y, z come back held. The message names, row by row, what carries each one (`phases.*.cell.*` frees the parent's edges, a strain only by naming `phases.*.parent_cell.strain.*`, the amplitudes move the atoms), and says a row nothing carries is fixed by the child's group. `DisplaciveStatement.held` pairs each reset row with what carries it |

## Interchange codes

The interchange codes, for a magnetic structure read from a file, are in §7j, [`references/magnetic-interchange.md`](magnetic-interchange.md).
