# Model comparison

This page gives the objects that compare two models of one pattern: `Refinement.suggest`'s ranking of which held parameter to free, `compare_freed`'s measurement once it is freed, where along 2θ an improvement lives, and the check of a rigid body against free atoms.

[How to choose the next parameter to free](../guides/next.md) uses `Refinement.suggest` and `rietx.report.compare_freed` step by step.
[Which parameter to free next](../theory/estimation.md#which-parameter-to-free-next) derives the gain and the ΔBIC.
[`rietx compare`](cli.md#rietx-compare) runs a bundled standard under several settings and draws the cumulative Δχ² against a reference.

## Which parameter to free next

`Refinement.suggest(data)` asks which held parameter has the most leverage on χ² at the current state.
Layer 2 of the report reads the shape of the residual, and `suggest` reads the Jacobian.
The two methods are independent, so their agreement is stronger evidence than either alone.
Neither ranks by leverage alone.
Toby gives the reason: the parameter with the largest derivative is not always the right one to vary, and his example frees an instrument width where the broadening belongs to the sample {cite}`toby2024`.

<!-- api-doc: no-exec — it needs a refinement that has run -->
```python
s = ref.suggest(data)
print(s.summary)
best = s.best_or_none()
if best is not None:
    ref.set_vary([best.path], True)
```

`suggest` changes nothing.
It scores deep copies of the models, records no history node and leaves the working state alone.
Its keywords are `top_n` (5 groups by default), `include` and `exclude` (dot-path patterns that narrow the candidates), `mode`, `two_theta_limits`, and `report`, a `FitReport` whose suggestions it cross-references.

| Field | Is | Reads as |
|---|---|---|
| `SuggestionResult.groups` | the ranked answer, at most `top_n` `CandidateGroup` entries; the members of a group past `top_n` are in no list | descending gain, and only candidates above the noise floor; a converged fit has an empty list, which is the right suggestion |
| `SuggestionResult.non_separable` | the candidates the absorption gate refused | each one's `ParameterCandidate.absorption` says why; reported, not dropped; one that is a listed candidate's twin is a member of that group instead |
| `SuggestionResult.bound_limited` | the separable candidates whose gain clears the floor only with their bounds ignored | a parameter on its bound with the data pushing it through: the data would move it and its box will not; `ParameterCandidate.gain_unbounded` says how far; its gain is for freeing it alone, and once a parameter like it is free the next call scores it again (a near-twin then comes back in `non_separable`) |
| `SuggestionResult.below_floor` | the other separable candidates, at or below the noise floor, largest gain first | one can still have a positive `delta_bic` where the logarithm of `n_effective` is under 9 or `chi2_red` is under 1; `None` in a result stored before the field |
| `SuggestionResult.skipped` | dot-paths whose columns are zero at this state | no leverage either way |
| `SuggestionResult.n_evaluated` | how many candidates were scored | what tells "no suggestion" from "nothing was looked at" |
| `SuggestionResult.chi2_red` | the current state's reduced χ², seeded candidates excluded | the scale the floor is set from |
| `SuggestionResult.noise_floor` | the gain a group must exceed to be listed | {{ SUGGEST_MIN_GAIN }} × the larger of `chi2_red` and 1, stored so a serialised result explains its own gate |
| `SuggestionResult.n_effective` | the observation count every `CandidateGroup.delta_bic` was charged at | the probe's residual rows over the square of their Bérar-Lelann factor (`rietx.optimize.statistics.effective_sample_size`); `None` where no factor was measured, and the ΔBIC is then at the raw count |
| `SuggestionResult.summary` | one sentence | the whole answer for a reader; it gives the gain as a share of χ² too, and where `chi2_red` is well above 1 a small share means no single held parameter explains most of the misfit; it counts the groups `top_n` cut |
| `SuggestionResult.best_or_none` | the top group's parameter, or `None` | `None` when no group clears the floor, the top group is a tie, the top group's `delta_bic` is not positive, or the top group holds `instrument.polarization`, which the beam optics fix and which a wrong Biso, absorption or roughness imitates; a lower group ΔBIC admits is not promoted |

| Field | Is | Reads as |
|---|---|---|
| `CandidateGroup.members` | one or more `ParameterCandidate` | |
| `CandidateGroup.gain` | the predicted fall in χ² from freeing the whole group | the joint gain the data measures; the members' own gains are near-equal by construction |
| `CandidateGroup.resolved` | false exactly when the group has more than one member | a tie the data cannot split, merged by pairwise collinearity instead of being reported as a winner |
| `CandidateGroup.rho2` | how alike the members are: the squared correlation the fit would report for the pair if both were freed | members merge above 0.95; for three or more, the smallest value the group needs to hold together; `None` for one member |
| `CandidateGroup.delta_bic` | the gain read as a model-selection answer, ΔBIC at `SuggestionResult.n_effective` | Schwarz's ΔBIC {cite}`schwarz1978` at the Gauss-Newton prediction of what freeing the group reaches; positive favours freeing, and `None` where the predicted χ² is not positive |
| `CandidateGroup.delta_bic_raw_n` | the same ΔBIC at the raw residual row count | an upper bound on the evidence; where it is positive and `delta_bic` is not, the leverage is real and the serial correlation says it is not independent evidence |

`gain` ranks: it is the leverage the parameter has on χ² at this state.
`delta_bic` decides whether that leverage is worth a parameter.
It charges ln N for each one, with N the effective count, the rows over the squared esd inflation, because a powder residual is serially correlated.
At raw N almost any improvement wins.
Four synchrotron fits of about 49 500 channels each gave raw-N ΔBIC of +36 to +211 for an occupancy within 2σ of zero, and the ΔBIC at N/f² was negative for all four.
A group can clear the noise floor, the 3σ point of χ²₁ on every pattern, and still be refused by ΔBIC on a long pattern.
The reading is then "this parameter has leverage, and the leverage does not justify it".
That is what a pair of nested refits would measure, available before you run them.

| Field | Is | Reads as |
|---|---|---|
| `ParameterCandidate.path` | the dot-path | what `Refinement.set_vary` takes |
| `ParameterCandidate.gain` | the exact Gauss-Newton predicted fall in χ² from freeing this parameter alone, as far as its bounds let it move | in units of Σw·Δ², not divided by N − P; compare it with `SuggestionResult.noise_floor` and nothing else; 0 on a bound the data push it through |
| `ParameterCandidate.gain_unbounded` | the same prediction with the bounds ignored | equal to `gain` unless a bound is nearer than the step; `None` on a candidate `suggest` did not build |
| `ParameterCandidate.gradient` | the derivative of χ² along the parameter, in its physical units, with the free parameters re-solved | which way it moves when freed: up where negative, down where positive; 0 where the free parameters absorb it |
| `ParameterCandidate.delta_bic` | the predicted ΔBIC of freeing this parameter alone, charged as its group's is | in a tie one member can be positive where the group is not, because the group is charged for every member, one its bound stops included |
| `ParameterCandidate.absorption` | the R² of this column on the span of the free columns | 0.0 when nothing is free; near 1 puts the candidate in `SuggestionResult.non_separable` |
| `ParameterCandidate.seeded` | whether the score was measured away from the stored value | true for surface roughness at 0, a Stephens block at S ≡ 0 and an FCJ axial ratio at 0, scored where their stage would start the solve; a width at 0 is scored at 0 and never seeded |
| `ParameterCandidate.seed_value` | where, when it was seeded | a probe point that was assumed must never look like a measured state |
| `ParameterCandidate.action_kind` | the matching `SuggestedAction.kind`, when `report=` was passed and the paths agree | two independent methods naming the same move |

On the NAC Rietveld fit, `ref.suggest(data)` scores 29 candidates against a noise floor of 112, at N<sub>eff</sub> 349.
It returns five groups, all resolved, led by the impurity's `phases.1.lor_strain` at a gain of 31 953 and ΔBIC +38.
Sixteen more groups are past `top_n`.
Six candidates are refused as non-separable.
Four are the major phase's sample widths, at absorption values of 0.986 to 0.991, which the free instrument widths already reproduce.
`phases.1.atoms.Ca.occ` is refused at 0.973 with a gain of 7840, and `instrument.polarization` at exactly 1.000.
Nothing is skipped.

## Comparing two χ² by hand

Two fits you run yourself each cut their peaks at their own widths, and χ² depends on where the cut falls.
Each peak is computed out to where 2 % of its area is left ([The closing stage](refinement.md#the-closing-stage)).
A width that moves by a tenth of its esd can carry that edge across one channel, and the peak's height there then enters or leaves the residual.
A refit from a fit's own answer therefore gives a slightly different Σw·Δ², with nothing added to the model.

On simulated pairs whose added parameter is truly zero, the fall in Σw·Δ² was wrong by 0.1 to 1.5 (root mean square over 12 noise seeds), and by 3.7 at worst.
A likelihood-ratio test at one parameter puts its 95 % point at 3.84, so an error that size can make a result or hide one.
It grows with the counts and the number of peaks, and a Gaussian peak shape has none of it.
Refits of fluorapatite and LaB₆ laboratory patterns moved by under 0.1.
A tighter convergence stop does not remove it.
In the same tests the refined values moved by under 0.3 esd, and the esds by under 2 %.
At a million counts in the strongest peak they moved by up to 0.5 esd and 8 %.

Two ways give a closer difference:

- For nested models, call `rietx.report.compare_freed`. It reads both answers on one fit's windows. The error was then 0.02 to 0.2 for a width and 0.05 to 0.4 for an occupancy.
- For any pair, give both plans a closing stage with `closing_window_tol=1e-3`. The error was then under 0.02 on the same pairs.

The pinned refits of `profile_interval` run on the windows of the fit they are read against.
A refit whose peaks outgrow those windows sizes its own.
Where the two fits can't share windows, `compare_freed` reads each on its own, as it did before 1.15.
That is so for a phase whose space group differs, a fit with a magnetic width, and peaks too broad for the other fit's windows.

End both fits on the same cut.
On the simulated pairs, a closing stage on one fit alone made the fall in Σw·Δ² wrong by 22.
With the closing stage on the fuller fit, ΔBIC then favoured a parameter that is truly zero in 11 of 12 pairs.
No reading of the two fits corrects it, so `compare_freed` raises `ValueError` for such a pair.
The message names the looser fit and ends in the `run_stage` call that solves it again on the tighter cut.
`result.stages[-1].window_area_tol` is the share of each peak a fit's last stage left out, and `None` there means 2 %.
Two cases give an unequal pair without your asking.
Freeing a magnetic width turns the closing stage on by default.
A `run_stage` on a branch of a closed fit runs at 2 % unless you pass it `window_area_tol`.
On a time-of-flight bank the share is `StageResult.lorentz_window_tol`, which differs only where you set it on a last stage.

## Measuring a freed parameter

`rietx.report.compare_freed(restricted, full)` measures what `suggest` predicted.
It takes two `Refinement` objects you have already fitted on one pattern, the second freeing everything the first frees and more.
A branch that ran one more stage is the usual pair.
It runs no fit.
It takes refinements and not results because a result lists only what varied, and the value the restricted fit held is in its working table.

<!-- api-doc: no-exec — it needs a refinement that has run -->
```python
from rietx.report import compare_freed

trial = ref.branch()
trial.run_stage(data, rx.Stage("occupancy", ["phases.0.atoms.O1.occ"]),
                window_area_tol=ref.result_.stages[-1].window_area_tol)
c = compare_freed(ref, trial)
for p in c.freed:
    print(p.path, p.t_ratio)
print(c.delta_bic, c.delta_bic_raw_n)
```

`window_area_tol` ends the trial on the cut `ref` ended on, whether or not `ref` had a closing stage.

Each freed parameter comes back with its t-ratio beside the ΔBIC of adding the set.
For one parameter the two agree, ΔBIC being close to t² − ln N<sub>eff</sub>, so a parameter within 1σ of where the restricted fit held it cannot be decisive.
At raw N it can.
On a synthetic LaB₆ fit whose model lacks the data's Lorentzian width (21 400 channels, Durbin-Watson 0.10, f = 5.77), freeing the boron Biso gave t = +1.67, raw-N ΔBIC +87 and ΔBIC −3.6 at N<sub>eff</sub> 642.

| Field | Is | Reads as |
|---|---|---|
| `FreedComparison.freed` | one `FreedParameter` per path the fuller fit frees beyond the restricted one | |
| `FreedComparison.n_added` | the difference in free-parameter count | the solver's count, so a tied row adds nothing |
| `FreedComparison.n_charged` | the parameters ΔBIC charges: those the fuller model frees and the restricted one does not | a parameter a fit's last stage held (`StageResult.held`) counts as one that fit frees, because a hold leaves the model as you stated it. A held moment component is the exception: it is not charged. Equal to `n_added` where neither fit held anything |
| `FreedComparison.n_points` | the channel count both fits saw | |
| `FreedComparison.chi2_full` | the fuller fit's Σw·Δ², its `Statistics.chi2` times N − P | what ΔBIC takes |
| `FreedComparison.chi2_restricted` | the restricted fit's Σw·Δ², read on the peak windows the fuller fit ended on | what ΔBIC takes; it can differ by a few units from that fit's own `Statistics.chi2` times N − P ([Comparing two χ² by hand](#comparing-two-χ²-by-hand)) |
| `FreedComparison.esd_inflation` | the restricted fit's Bérar-Lelann factor f | the residual `suggest` measures f on, so a prediction and its refit are charged alike |
| `FreedComparison.n_effective` | N/f² | `rietx.optimize.statistics.effective_sample_size` |
| `FreedComparison.delta_bic` | ΔBIC charged at `n_effective` | positive favours the fuller model; `None` where either χ² is not positive, as `delta_bic_raw_n` is |
| `FreedComparison.delta_bic_raw_n` | the same at the channel count | an upper bound on the evidence, kept so the gap is visible |
| `FreedComparison.status_restricted`, `FreedComparison.status_full` | each fit's own `status` | a fit not `converged` may not sit at its optimum |
| `FreedComparison.chi2_ordered` | whether what the fuller fit minimised, the data χ² plus any restraint and penalty rows, with both data parts read on the fuller fit's windows, is at or below the restricted fit's plus 2, the absolute margin `rietx.report.layer2.NESTED_COST_MARGIN` in χ² | `False` proves the fuller fit short of its minimum, since a model that contains another cannot fit worse at its optimum |
| `FreedComparison.n_identified` | the freed parameters with an esd and off their bounds | fewer than `n_charged` means some charged columns carried no information; `delta_bic` still charges them |
| `FreedComparison.diagnostics` | [`COMPARISON_UNCONVERGED`](diagnostics-refinement.md#comparison_unconverged) when either status is not `converged` or the ordering fails | read it before quoting `delta_bic` |

| Field | Is | Reads as |
|---|---|---|
| `FreedParameter.path` | the dot-path | |
| `FreedParameter.held_at` | where the restricted fit held the parameter | read off its working table; a coordinate DOF is read through the coordinate row it drives, because a DOF is a step from where its own fit began; `None` where the restricted model has no such entry, such as a phase the fuller model adds |
| `FreedParameter.value` | the fuller fit's value | |
| `FreedParameter.esd` | the fuller fit's esd | already inflated by that fit's Bérar-Lelann factor |
| `FreedParameter.t_ratio` | `(value - held_at) / esd` | how far the parameter moved, in its own esds; `None` where either is |
| `FreedParameter.at_bound` | the fuller fit's own `RefinedParameter.at_bound` for the row | `True` means a limit carried load, so the t-ratio is no Wald number |
| `FreedParameter.t_reason` | why `t_ratio` is `None` | `None` wherever `t_ratio` is a number; a parameter the fuller fit held says so here |

There is no verdict field.
A comparison that rests on a fit short of its optimum is flagged and not refused, because a fit stopped on its budget can still sit at its optimum.
The ordering test lets the fuller fit's cost end up to 2 above the restricted fit's.
That margin is the lower edge of the "positive evidence" band of Kass and Raftery (1995), so an excess inside it can't change a ΔBIC verdict.
Two converged fits stop about 1e-7 of their cost apart, so above a cost of about 10⁷ a converged pair can read as unordered.
On the synthetic LaB₆ pattern of `tests/test_compare_freed.py`, freeing La Biso gave ΔBIC +264 when the fuller fit converged.
Stopped after one iteration from Biso = 4, the same comparison gave −1941, with `status_full` `max_iter`, `chi2_ordered` `False` and `COMPARISON_UNCONVERGED` on `diagnostics`.
A pair that is not nested raises `ValueError`: a different channel count, different intensities or a different mode, a path the restricted fit frees or held and the fuller one neither frees nor held, nothing added, or a free count that moved by other than the free paths.
So does [a pair that ended on different peak cuts](#comparing-two-χ²-by-hand).
A refinement that has not been fitted raises `RuntimeError`.

### Trying a suggestion

`rietx.report.predict_then_verify(ref, data, action)` frees a `SuggestedAction`'s paths in one stage and measures the result.
It runs on a branch of the history, or on a copy of the models when the history is disabled.
It accepts the action when the reduced χ² falls by more than `min_improvement` of its value, 1 % by default.
Your refinement keeps its own fit whatever the verdict.
To make an accepted change, run the `ref.run_stage` call that ends the reason.

| Field | Is |
|---|---|
| `VerificationOutcome.kind` | the action's kind |
| `VerificationOutcome.predicted_delta_chi2` | the action's `expected_delta_chi2` |
| `VerificationOutcome.observed_delta_chi2` | the fall in the reduced χ² the stage achieved |
| `VerificationOutcome.accepted` | whether that fall passed the `min_improvement` rule; `None` where a fit short of its optimum could flip the rule, so the action was not judged |
| `VerificationOutcome.reason` | the χ² before and after and the verdict, as a sentence; on an accepted action, then the `ref.run_stage` call that makes the change |
| `VerificationOutcome.comparison` | the trial's `FreedComparison`; `None` when no trial fit ran, when every parameter the action freed was already free or held in your fit, or when `compare_freed` refuses the pair, which `reason` then says |

An action with no parameter paths, and a trial whose fit fails, come back rejected with the reason.
So does an action that can free nothing here, because every parameter its patterns match is fixed or locked or the model has none, and no trial runs.
Where some of its patterns can free a parameter the trial runs, and the reason also names each pattern whose every match you fixed.
A path that names one fixed parameter outright raises `ValueError`.
A trial that stopped on its iteration budget and fell short of the rule comes back with `accepted` `None`, since more iterations could only lower its χ².
A trial that diverged comes back rejected.
A gain over your own fit that was itself short comes back `None` too, since the gain may be that fit continuing.
The reason then says which fit was short.
On a synthetic LaB₆ fit with the cell 0.0005 Å off, verifying `refine_cell` predicted 16.16 and observed 16.31, with a reason that begins `χ² 16.93 → 0.6239 (+96.31%); accepted`.

## Where the improvement lives

ΔBIC says whether a richer model paid off, not where along 2θ it did.
Two functions in `rietx.report` answer that from two results on one pattern, fitted over the same limits and exclusions.
Neither runs a fit, and neither has a threshold or a verdict field.

<!-- api-doc: no-exec — it needs two results that have run -->
```python
from rietx.report import cumulative_delta_chi2, split_localisation

prof = cumulative_delta_chi2(cubic_result, tetragonal_result)
print(prof.total, [(q.two_theta_min, q.share) for q in prof.quantiles])

loc = split_localisation(cubic_result, tetragonal_result)
print(loc.split_share, loc.split_point_share)
for f in loc.families:
    print(f.hkls, f.splits, f.delta_chi2)
```

`cumulative_delta_chi2(a, b)` is Σ(δ²<sub>b</sub> − δ²<sub>a</sub>) up to each channel, with δ = Δ/σ on each fit's own σ.
It is the curve `rietx compare` draws with `a` as its reference, so a falling stretch is `b` fitting better there.
`n_quantiles=` (default 10) sets how many equal-count runs of channels it sums.
`rietx.report.cumulative_chi2` is one fit's half, and it is what each `rietx compare` record stores.

| Field | Is | Reads as |
|---|---|---|
| `DeltaChi2Profile.two_theta`, `DeltaChi2Profile.cumulative` | the fitted channels, and Σ(δ²<sub>b</sub> − δ²<sub>a</sub>) up to each | negative-going where `b` fits better |
| `DeltaChi2Profile.total` | the last value of the curve, the raw χ² difference | the shares are not informative when it is near zero |
| `DeltaChi2Profile.n_points` | the channel count | |
| `DeltaChi2Profile.quantiles` | one `DeltaChi2Quantile` per equal-count run of channels, in 2θ order | where the difference accumulates |
| `DeltaChi2Quantile.two_theta_min`, `DeltaChi2Quantile.two_theta_max`, `DeltaChi2Quantile.n_points` | the run's range and size | |
| `DeltaChi2Quantile.delta_chi2`, `DeltaChi2Quantile.share` | the run's Δχ² and its share of `total` | a negative share moves against the total; `None` when the total is 0 |

`split_localisation(higher, lower)` takes a fit and a symmetry-lowering of it.
It assigns each of `lower`'s reflection ticks to the nearest of `higher`'s, within the same emission line.
The two fits may therefore be in different settings and need no transformation matrix.
Reflections of `higher` at one 2θ, such as 333 and 511 of a cubic parent, form one family carrying every hkl there.
A family is split when its assigned ticks sit at more than one position.
Each family is windowed from its lowest assigned tick to its highest, widened on each side by the FWHM of `higher`'s calculated peak there, or by `half_width=` degrees.
The Δχ² is then shared among the windows of split families, the windows of the other families and the rest of the pattern.

| Field | Is | Reads as |
|---|---|---|
| `SplitLocalisation.higher_phase`, `SplitLocalisation.lower_phase` | the phases compared | |
| `SplitLocalisation.total` | Σ(δ²<sub>lower</sub> − δ²<sub>higher</sub>) over the pattern | negative where the lower symmetry fits better |
| `SplitLocalisation.n_points`, `SplitLocalisation.n_split_families` | the channel count, and how many families `lower` splits | |
| `SplitLocalisation.split_delta_chi2` | the Δχ² in the split windows | |
| `SplitLocalisation.split_share` | the split windows' share of `total` | `None` when `lower` splits nothing in range |
| `SplitLocalisation.split_point_share` | the fraction of channels in a split window | what `split_share` is read against |
| `SplitLocalisation.unsplit_share`, `SplitLocalisation.unsplit_point_share` | the same for the windows of families that do not split | |
| `SplitLocalisation.elsewhere_share`, `SplitLocalisation.elsewhere_point_share` | the same for the channels in no window | the three shares sum to one |
| `SplitLocalisation.n_unmatched` | `lower` ticks in range with no `higher` reflection within two widths | superstructure reflections, counted and not windowed |
| `SplitLocalisation.families` | one `SplitFamily` per `higher` position and emission line | |
| `SplitFamily.hkls`, `SplitFamily.emission_line`, `SplitFamily.two_theta` | the reflections at that position, which line's image, and the position | emission line 0 is the shortest wavelength; the position may lie beyond an end of the range when a child lies inside it |
| `SplitFamily.n_assigned`, `SplitFamily.spread`, `SplitFamily.splits` | how many of `lower`'s ticks were assigned, their spread in degrees, and whether they split | |
| `SplitFamily.window`, `SplitFamily.n_points` | the 2θ interval its Δχ² is summed over, and its channel count | anchored on the in-range children (on the position when none is), so it may reach past an end of the range; `n_points` counts only the channels inside it |
| `SplitFamily.delta_chi2`, `SplitFamily.share` | the window's Δχ² and its share of `total` | |

A distortion the data hold puts its gain where it splits reflections, so `split_share` runs well above `split_point_share`.
The function exists because of a laboratory pattern where the lower-symmetry model won every global statistic and the reflections it splits carried none of the gain.
The synthetic pairs of `tests/test_localisation.py` reproduce the contrast, with `compare_freed`'s `delta_bic` positive when the tetragonal model wins.
On a tetragonal Cu pattern, ΔBIC is +190 at N/f², and the split reflections carry +68 % of the gain on 3.2 % of the points.
On a cubic pattern with a peak shift that depends on the reflection, ΔBIC is still +25 at N/f², and the split reflections carry −30 % on 4.9 % of the points.

Two results on different grids, intensities or σ raise `ValueError`, from either function.
A measured background widens σ, so two fits that declare different backgrounds can differ there.
A result with more than one indexed phase raises too, unless `higher_phase=` or `lower_phase=` names the phase.
The coexistence case, a second phase beside the parent, transfers weakly and is not what `split_localisation` measures.

## Rigid bodies against the data

A rigid body can converge to a good pose with the wrong shape, and nothing in the report names the body.
`Refinement.check_rigid_bodies(data)` refits each body twice from the fitted state: as the body, and as free atoms held near the template by soft restraints on every template bond and bonded angle.
The body refit frees the body's origin and rotation, and those of its torsions and Z-matrix internals that your own fit refined; one you fixed stays fixed.
Where different stages refined a torsion and a dihedral about the same bond, it frees the one your fit freed last.
In the released refit a riding hydrogen keeps riding: its coordinates are tied to its parent's, so only the other atoms add parameters, 3 per atom less the body's own.
Both refits run under the refinement's own 2θ limits, ties, holds, backend and solver.
It compares them on the data χ² with Hamilton's R-factor ratio test {cite}`hamilton1965` and with ΔBIC {cite}`schwarz1978`, both at the effective observation count.
It returns those numbers and does not judge them.
It adds [`COMPARISON_UNCONVERGED`](diagnostics-refinement.md#comparison_unconverged) for a body whose refits did not both reach their optimum.
It costs two refinements per body and is not part of `fit`.

<!-- api-doc: no-exec — it needs a refinement of a rigid-body phase that has run -->
```python
out = ref.check_rigid_bodies(pattern)
for row in out.rows:
    print(row.body, row.p_value, row.delta_bic, row.deviations[:3], row.dropped)
```

Its keywords, with their defaults: `free` (`phases.*.scale` and `instrument.background.*`), the non-body parameters both refits refine; `bond_sigma` (0.02 Å) and `angle_sigma` (2°), the restraint widths of the released refit; and `max_iter` (200).
It returns a `rietx.report.body_misfit.BodyMisfitResult`, whose `rows` hold one `rietx.report.body_misfit.BodyMisfitRow` per body and whose `diagnostics` hold any `COMPARISON_UNCONVERGED`.

| Field | Is |
|---|---|
| `BodyMisfitRow.phase_index`, `BodyMisfitRow.body` | which phase, and the body's name |
| `BodyMisfitRow.chi2_body`, `BodyMisfitRow.chi2_released` | the data χ² of each refit, restraint rows excluded |
| `BodyMisfitRow.n_points`, `BodyMisfitRow.n_effective` | the channel count and the effective count both tests used |
| `BodyMisfitRow.n_free_body`, `BodyMisfitRow.n_added` | the free parameters of the body refit, and how many the released refit adds |
| `BodyMisfitRow.n_charged` | the parameters both tests charge: `n_added`, with those each refit's stage held counted too |
| `BodyMisfitRow.f_statistic`, `BodyMisfitRow.p_value` | Hamilton's test: F, and the chance of a χ² drop this large if the body has the right shape. Both are `None` where the test is undefined: `n_charged` is 0, the effective count leaves no degrees of freedom, or `chi2_released` is not positive |
| `BodyMisfitRow.delta_bic` | ΔBIC, positive favouring the released atoms; `None` where either χ² is not positive |
| `BodyMisfitRow.status_body`, `BodyMisfitRow.status_released`, `BodyMisfitRow.chi2_ordered` | each refit's `status`, and whether the released refit's cost, restraint rows included, is at or below the body refit's plus 2 |
| `BodyMisfitRow.deviations` | (label, template value, released value, Δ/σ) for each template bond and angle, largest first. σ is the restraint width, `bond_sigma` or `angle_sigma`, not an esd |
| `BodyMisfitRow.dropped` | your ties and holds that could not follow into the released refit |

Read `p_value` and `delta_bic` together.
The released atoms carry more parameters, so they normally fit at least as well as the body whatever its shape, and each number asks whether the drop in χ² is more than that.
A small `p_value` says the drop is unlikely to be the extra parameters fitting noise.
A positive `delta_bic` says the drop is worth more than the parameters cost, at ln N<sub>eff</sub> each.
ΔBIC approximates twice the natural log of a Bayes factor, and on Kass and Raftery's (1995) scale 2 to 6 is positive evidence, 6 to 10 strong and above 10 very strong.

When both favour the released atoms, check the template's bond lengths, angles and atom assignment against the source they came from.
Start with the first entries of `deviations`, the ones the data moved furthest.
Correct the template and refit before you quote the body's geometry.
Where those first entries are small (well under one restraint width) and your fit held a torsion or a Z-matrix internal, look at that first: refine it, then run the check again.
A torsion changes no template bond or angle, so one held at a wrong value barely shows in `deviations`.
On a synthetic pattern, a torsion held 10° from its true value gives p = 3 × 10<sup>−176</sup> with no entry above 0.19 restraint widths.
When neither does, the data give no reason to change the shape.
A small `p_value` with a negative `delta_bic` is undecided, because ΔBIC charges more for each parameter.
It does not clear the body, so look at the first `deviations` before you quote those bonds.

On the measured pattern of acridine form IX, the published molecule gives p = 0.40 and ΔBIC = −233.
The same molecule with one C–C bond made 0.3 Å too long gives p = 9 × 10<sup>−43</sup> and ΔBIC = +52, and that bond comes first in `deviations`, moved from 1.705 to 1.463 Å (−12 restraint widths).

A refit that stopped short biases both numbers.
If `status_released` is not `converged`, or `chi2_ordered` is false, the released atoms could still gain.
If `status_body` is not `converged`, part of the gain may be the body refit unfinished.
Raise `max_iter` where a status is `max_iter`, and run the check again.
[`COMPARISON_UNCONVERGED`](diagnostics-refinement.md#comparison_unconverged) says what to do in the other cases.

A template bond wrong by more than the bonding criterion's slack is not found as a bond, so the check cannot see it.
A tie or hold on the released body, or on a later body of its phase whose index the release shifts, is dropped from the released refit and listed in `dropped`.

### The released arm by hand

`Refinement.released_arm(body)` builds the released refit the check runs, so you can fit it yourself or free other atoms.
It works on the refinement's current structure, so call it after `fit`, as the check does.
It returns a `rietx.report.body_misfit.ReleasedArm`:

| Field | Is |
|---|---|
| `ReleasedArm.structure` | the structure with the body removed and the restraints added |
| `ReleasedArm.phase_index`, `ReleasedArm.body` | which phase, and the body's name |
| `ReleasedArm.freed` | the member atoms whose coordinates the refit frees |
| `ReleasedArm.riders` | each riding hydrogen that rides, and the parent it follows |
| `ReleasedArm.restraints` | the bond and angle restraints added, at the geometry the body placed |
| `ReleasedArm.free` | the coordinate globs of the freed atoms, for a stage |
| `ReleasedArm.ties` | each rider coordinate and its source, for `Refinement.tie` |

<!-- api-doc: no-exec — it needs a refinement of a rigid-body phase that has run -->
```python
arm = ref.released_arm("acridine")
released = rx.Refinement(arm.structure, ref.instrument)
for path, source in arm.ties.items():
    released.tie(path, source)
released.fit(pattern, plan=rx.RefinementPlan(stages=[
    rx.Stage("released", ["phases.*.scale", "instrument.background.*", *arm.free])]))
```

The check's refit also carries your own ties, holds and 2θ limits; one built this way carries what you declare on it.
By default every member that is not a riding hydrogen is freed.
`freed=` names the members to free instead; a riding hydrogen it names is freed with them, and one it leaves out still rides.
A member that is neither freed nor riding stays where the body placed it.
`phase=` names the phase when two phases carry a body of that name, and `bond_sigma` and `angle_sigma` are the restraint widths, as in the check.

A riding hydrogen's parent is the nearest template atom that does not ride.
The tie gives the hydrogen its parent's every shift, so at a held cell the parent–hydrogen vector stays exactly as the body placed it.
At a refined cell the vector follows the cell, as a fractional offset does.
The hydrogen does not turn when its neighbours do, which the body's hydrogen does; re-placing it from its neighbours is riding on a free atom, which rietx does not do yet.
A bond or angle with a riding hydrogen in it is not restrained.

## A split site against one elongated atom

A pair of half atoms at ±d/2 and one atom whose U along the pair is larger by d²/4 have the same first and second moments.
A pattern tells them apart only at fourth order, so only where its resolution reaches far enough {cite}`bachmann1984`.
`Refinement.split_site_tests(data)` reports, for each such site of a Rietveld fit, the Δχ² a refit of the other description would show.
It predicts that Δχ² from one linearised step of each description, inside the parameters' bounds, without refitting, and changes nothing.
It is not part of `fit`.

Two kinds of site get a row.
A site the model holds as a split pair is an atom two or more of whose own images lie closer than the pattern's resolution limit, `SplitSiteTest.d_min`, and hold at most one atom between them.
Its alternative is one anisotropic atom at the images' centre, carrying their whole content and their second moment.
A site the model holds as one elongated atom is an anisotropic atom on a special position whose largest principal axis its site symmetry reverses.
Its alternative is the pair at ±d/2 along that axis, with d = 2√(U∥ − U⊥) and each half isotropic at U⊥, the mean of the two smaller principal values.
The halves match the atom's second moment exactly only when the tensor is uniaxial.
Inversion reverses every axis, so every anisotropic atom on an inversion centre gets a row: read `bound` beside `delta_chi2`, since a bound of a few hundredths of an ångström is thermal motion.
Every other site is silent.
`sites=` limits the test to atom labels, with `*` and `?` as wildcards, and a pattern that matches no qualifying atom warns.

<!-- api-doc: no-exec — it needs a refinement that has run -->
```python
for row in ref.split_site_tests(pattern):
    print(row.label, row.form, row.separation, row.bound, row.delta_chi2, row.lambda_)
```

It returns a list of `rietx.report.SplitSiteTest`:

| Field | Is |
|---|---|
| `SplitSiteTest.phase`, `SplitSiteTest.atom`, `SplitSiteTest.label` | which site |
| `SplitSiteTest.form` | the description the model holds, `"split"` or `"single"` |
| `SplitSiteTest.separation` | the distance between the pair's images in Å, the model's or the alternative's |
| `SplitSiteTest.bound` | 2√(U∥ − U⊥) of the one-atom description in Å: the largest static split its second moment allows |
| `SplitSiteTest.d_min` | the fitted range's resolution limit in Å: the wavelength over twice the sine of the highest θ fitted |
| `SplitSiteTest.delta_chi2` | the predicted Δχ², not divided by the number of observations; positive favours the description the model holds |
| `SplitSiteTest.chi2_red`, `SplitSiteTest.esd_inflation`, `SplitSiteTest.lambda_` | the fit's χ²_red and Bérar-Lelann factor f, and Δχ²/(χ²_red·f²) |
| `SplitSiteTest.n_free_alternative` | the parameters the alternative's step moved: those the fit refined at its answer, mapped onto the alternative's site |
| `SplitSiteTest.alternative` | the phase with the site in the other description, at the matched values, ready to fit |

On issue #1010's synthetic toy (`tests/split_site_probe.py`: space group `Pnma`, neutrons at 1.5 Å, a resolution limit of 0.78 Å) the prediction from the split-pair fit read the refit's Δχ² to within 1.5 on all 48 rows.
The two descriptions were told apart at d = 0.30 Å, where the refit's Δχ² ran from 11 to 32 in favour of the truth.
At 0.20 Å they were not: no Δχ² exceeded 2.5 either way.
There is no verdict field.
A Δχ² near zero says the pattern cannot choose between the two, and never that the site is ordered.
To compare them by a refit, fit `SplitSiteTest.alternative` yourself.
Repeat a split-pair refit from several separations: the split and the elongated atom can each hold a stable minimum at nearly the same χ², as in BaTiO₃ {cite}`kwei1993`, and a prediction from one linearised step does not see the second.
