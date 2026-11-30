# The generality judge on WP-2003's seventh session, 2026-11-29

The `generality-review` agent's report, unedited, on the branch diff at `59773471f` plus the
code review's fixes (`11eebfbf8`). No item `fails`. Each weak or stale-text finding was fixed in
`8078e4c37`, except where the author's answer under it says otherwise.

## Item 1: `rietx.schemas.sequential.SeriesResult.relative_paths` and `.angle_paths` (now tier-1 action rows, moved out of `_audit.OTHER_RECORD_FIELDS`)

**holds** for both rows. The case for acting is arithmetic, and I found no case against.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | relative: "a coordinate DOF measured from where its fit began, or a rigid-body rotation DOF, is a step and has no position to compare across patterns, so the scans leave it out of direction_gaps and steps"; angle: "a moment angle is compared across patterns modulo a turn" (`_audit.py` rows at 3211-3224) | Matches the code. `_series_steps` skips these paths (sequential.py:2928) and takes angle steps modulo 2π (:2936-2937). The two fields list the paths each rule applies to. `OTHER_RECORD_FIELDS` is the list of result fields that claim to report no action. These two do report one, so the move is the table's own rule. | holds |
| 2. Kind of ambiguity | `ambiguity=1` | Kind 1 (the data settle it). | agrees |
| 3. Case against | none given | none found. A displacement DOF (degree of freedom) has no absolute value to compare between patterns. φ and φ+2π are the same direction. | — |
| 4. Case for | "#604"; "WP-1317, WP-1333" | sequential.py:2865-2867: a moment at φ = 3.13 in one pattern and −3.14 in the next read as a 2π jump, when the direction had moved 0.01 rad. | strong |
| 5. Tier | 1, arithmetic | Agree. Tests: `tests/test_moment_angle_chart.py::test_the_angle_paths_are_read_off_the_frames` and the `_angle_difference` checks in that file; `tests/test_body_torsions.py` line 489 checks that a body torsion is in `_relative_paths`. | holds |
| 6. Families | not applicable (no threshold) | not applicable | — |
| 7. Record | the fields themselves | Written at sequential.py:1593-1594 and 1662-1663. | holds |

Would change the verdict: a case where an anchored DOF or a moment angle has to be compared as an absolute value.

## Item 2: `rietx.schemas.sequential.SeriesEntry.rungs_tried` and `.rungs_raised` (unaudited → tier 3, approved 2026-11-22)

**holds**. The rows transcribe the maintainer's ruling, and the case for acting (Rule 1, "records each") is stronger. One sentence of the evidence overcounts the dataset families.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "records every rung attempted, in ladder order"; "records each rung that raised, with repr(exc)" (rows at 3255-3265) | A rung is one attempt in the retry ladder: a warm one-stage refit, then the staged plan from the warm start, then the staged plan cold. The fields themselves decide nothing. They are tiered with the ladder they record, as the sibling rows `.rung` and `.reseeded` are. | holds |
| 2. Kind of ambiguity | `ambiguity=1` | Agrees with the sibling rows. | agrees |
| 3. Case against | in the evidence: "no program restarts a pattern by itself (docs/practice.md § Sequential refinement)" | Confirmed at practice.md:556: "None of the seven restarts a pattern by itself." So every surveyed program dissents from the *ladder*. The ladder itself was ruled on 2026-11-03 (the `.reseeded` row) and is not reopened here. Against *recording* it: none found. | — |
| 4. Case for | "so a reader can see whether the kept attempt was the only one; series rule 6 ('each act is recorded')" (grounds) | DESIGN-RULES.md:47-49 says to keep the best attempt "and records each". The cost of the ladder's order: 838-904 / 1623 / 2863 iterations on CPD sample 1 (sequential.py `_ladder` docstring). | strong |
| 5. Tier | 3, `approved="2026-11-22"`, `approved_by` defaults to maintainer | Matches generality.md:861: "Ruled by Yue 2026-11-22: tier 3 approved, dated 2026-11-22". Both names leave `UNAUDITED_BASELINE`, so the list shrinks, and the diff adds no name to it. | holds |
| 6. Families | "no arm quarantined anything on eight families (2003-batch/reseed.md), so the give-up point rests on the injected divergence (tests/test_sequential.py)" | reseed.md has eight sections, but counted by laboratory, instrument and material (the rule's count) they are five families. CPD sample 1 is a real lab Cu Kα chain with three arms. The planted perovskite ramp is synthetic, with a null twin. The trigger series is synthetic. Cr₂WO₆ on HB-2A is real neutron data. Tutorial 05's LaB6 ramp is synthetic, in two variants. So two families are real and three synthetic, all development data. The give-up point is honestly said to rest on the injected case. | weak (wording only) |
| 7. Record | the fields themselves | Yes, beside `SeriesEntry.rung` and `.reseeded`. | holds |

Would change the verdict: a reversal by the maintainer. Rewording "eight families" to "five families (two real)" would not change it.

*Author:* reworded in `8078e4c37`.

## Item 3: `rietx.sequential.SequentialRefinement.fit:refit` (unaudited → tier 2, value `"single"`)

**holds** on the tier, and the case for acting is stronger. The row leaves out a measured case against acting that is in the function's own docstring. It also leaves out the cost dissent recorded in the batch file.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "a warm rung fits in one stage freeing the set its neighbour's fit converged" (row at 7315) | The caller passes a staged plan. Every warm-started pattern then runs it collapsed into one stage, which the caller did not ask for. A warm fit that diverges, raises or carries an error-level code still climbs to the staged plan (sequential.py:1243-1247). | holds |
| 2. Kind of ambiguity | `ambiguity=1` | A default that switches on an action faces the action's judgement ground (generality.md:75-76). Kind 1 holds if no competent refiner stages every pattern of a series. See row 3. | agrees, narrowly |
| 3. Case against | "Dissent: McCusker et al. (1999), BGMN and MAUD stage a first fit, and none speaks to a series" | (a) **Not in the row:** sequential.py:1248-1253 says "under a plan freeing U, V and W the round-robin chain sat 1.04-1.29× above `"stages"` with no reseed". A collapse that every pattern shares is not caught, and only the `RESOLUTION_UNCONSTRAINED` counts name it. That measure is Rwp, so it shows a worse minimum, not an accuracy loss. (b) **Not in the row:** the batch file's dissenter field for this row (2003-batch/rows.json) reads "on cost: trigger-series, where the staged plan is cheaper (1253 against 1603 nfev, WP-1127)". (c) BGMN stages every fit by itself (practice.md:175), and a Profex batch runs each project's own control file (practice.md:502, inferred). So a BGMN batch probably stages every pattern. That is not checked. RIETAN-FP's `NAUTO=2` stages within each run (practice.md:174), and whether it is the default is not established. | real but narrow |
| 4. Case for | "GSAS-II and EasyDiffraction fit every pattern of a series with one vary list (checked in source) … agrees with the maintainer's 2026-11-19 ruling on WP-2224" | Confirmed in practice.md:546 (GSAS-II fits each histogram with `RefineCore`, the single fit's solver) and :498 (EasyDiffraction), and in generality.md:802-804. **Measured cost, not quoted in the row:** 904 iterations against 1623 staged and 2863 unchained, with the phase-fraction error identical (RMS \|ΔW\| 2.26 against 2.27 wt %) on the eight CPD sample-1 mixtures (sequential.py:1238-1241). Those are weighed compositions, so this validates on one family of development data. Staging every pattern costs about 1.8× the iterations for no accuracy gain there. | strong |
| 5. Tier | 2, established practice | It holds, because a dissenter does not move a default off tier 2 (generality.md:70-71). I took GSAS-II and EasyDiffraction from practice.md and did not reopen their source. FullProf: the row says "inferred", but practice.md:1557 has "checked (manual)" for "the same codes for every pattern". The row understates its own evidence. | holds |
| 6. Families | none given | One family: the IUCr CPD sample-1 round robin, lab Cu Kα, against weighed compositions, development data. Tier 2 does not require families. | — |
| 7. Record | none given | `SeriesEntry.rung` reads `"warm"` against `"warm_staged"`, and `rungs_tried` shows the escalation. The row should name them. | finding |

Would change the verdict: a series under a recommended plan (instrument held) where `"single"` and `"stages"` accept different values, with `"stages"` nearer the reference. To fix before merge: add (a), (b), the CPD measurement and the record field to the evidence.

*Author:* all four added in `8078e4c37`, and FullProf marked checked.

## Item 4: `rietx.schemas.sequential.SeriesEntry.rung` (evidence changed)

**holds**. The new text matches the code in substance. It has two small gaps, and the approval date predates the criterion it now describes.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "Rwp where they did not and sigma agrees, and the data rows' chi2 under the pattern's own sigma … where sigma differs (_data_chi2 …)" (row at 3145-3150) | The code (sequential.py:2438-2446) also falls back to Rwp when the result's channels cannot be found in the pattern. The evidence leaves that out. | holds |
| 2. Kind of ambiguity | `ambiguity=1` | It is Rule 1's protection, keeping the best attempt. | agrees |
| 3. Case against | — | See item 5. | — |
| 4. Case for | — | See item 5. | — |
| 5. Tier | 3, `approved="2026-11-03"` | A protection's ranking criterion is still tiered (generality.md:226-227). The σ criterion was settled by Claude on 2026-11-21, after the approval date. The evidence says so ("settled by Claude 2026-11-21"), so a reader can see it. `grounds` was not updated: it still reads "the alternative was Rwp throughout". | weak (text) |
| 6. Families | "no chain on disk reaches it, sigma identical across all 22 CPD attempts" | Honest. No family exercises the new branch. | — |
| 7. Record | the field | `rung` records the kept attempt. Nothing records which criterion decided (cost S, Rwp or χ²). Only the warm rung's Rwp is kept (`entry.rwp_warm`, sequential.py:1977). | finding |

Would change the verdict: none expected. To fix: add the channel fallback to the evidence and a sentence on the σ criterion to `grounds`.

*Author:* both added in `8078e4c37`. No record of which criterion decided was added: the three
criteria apply in a fixed order to facts already on the two results, so the record would restate
them.

## Item 5: `sequential._better`'s σ fallback (outside the table: a fallback chain)

**holds**. The case for acting (one weighting for both attempts, and the package's own invariant) is stronger. The case against is that nothing on disk reaches the branch and that its last step, back to Rwp, is silent.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "ranks two attempts whose sigma arrays differ by the data rows' chi2 under the pattern's own sigma (PatternData.sig(), before WP-1309's background widening) … falls back to Rwp when sigma agree, when no pattern is passed, or when a result's channels cannot be found" (dispatch; WP file line 314) | This is what the code does (sequential.py:2396-2446). WP-1309's widening means compile adds a measured background's counting noise to σ (σ² + s²·σ_f²). So two rungs at different background scales s carry different σ. The only caller always passes the pattern (sequential.py:1892). | holds |
| 2. Kind of ambiguity | the parent row says 1 | Using one weighting for both attempts is arithmetic. Which weighting to use is the open choice. | agrees |
| 3. Case against | the alternative "was the widened σ at one chosen background scale. It needs a choice of scale" (generality.md:829-830) | (a) Under the pattern's own σ, channels dominated by the background weigh as much as clean ones, and the background's own noise, which the fit did use, is ignored. A refiner could rank under the more widened σ instead. No measurement separates the two. (b) When channels cannot be matched, Rwp under two σ decides, with no word to anyone. That is the comparison the rule says ranks nothing. `_data_chi2`'s docstring says compile copies 2θ exactly; I did not find a case where the match fails. (c) No dataset reaches the branch. The only test is a three-channel synthetic, `tests/test_sequential.py::test_two_attempts_whose_sigma_differ_rank_under_the_patterns_own_sigma`. | real but weak |
| 4. Case for | "settled by Claude … under the root CLAUDE.md rule that a column of Rwp across σ ranks nothing until one σ is chosen for all of it" (`_better` docstring) | The root CLAUDE.md quotes the cost: "7.2 % of one arm's is weighting; 1309". When σ and data are equal, χ² and Rwp order identically, so the change can alter a pick only where the old comparison was ill-defined. | strong |
| 5. Tier | not a row | Tier 1 for "one weighting". The choice of σ has no free parameter. No program offers a comparison, since none keeps the best of several attempts (practice.md:556). | holds |
| 6. Families | "no chain on disk reaches it" | none | finding (none) |
| 7. Record | none given | none. No field records which criterion ranked the attempts, and the losing attempt's χ² is not kept. | finding |

Would change the verdict: a real chain whose rungs carry different σ where the two weightings keep different rungs, with the kept rung's values compared to a reference.

*Author:* left as is. The unmatched-channel fallback is unreachable while compile copies 2θ
from the pattern, and a record field for a branch no chain reaches would be a declared name
with no exercised writer.

## Item 6: `sequential._rows_of_first_pairs` and the noise-floor skip (outside the table: a selection)

**holds**. Counting pattern pairs is Yue's ruling of 2026-11-29. The session's two choices add no new number, and the case for is stronger. One table row is now stale (row 5).

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "selects the first k distinct pattern pairs of SeriesResult.steps and writes cold_ratio on every row of those pairs, skipping rows whose size_esd is 0.0" (dispatch; WP file 319-325) | Matches sequential.py:2771-2784 and :2274. `size_esd == 0.0` is the marker `_series_steps` writes when a step is under `NOISE_FLOOR_REL` (1e-9 of the parameter's magnitude, sequential.py:2953-2954). `cold_ratio` is the cold refit's step over the chain's step, signed. | holds |
| 2. Kind of ambiguity | the caller row says 1 | The ratio is reported without a threshold (kind 3), and the count is the caller's. | agrees |
| 3. Case against | none given for the two choices | (a) Every row of a chosen pair gets a ratio. That includes rows whose step is above the 1e-9 floor but under one esd, such as a scale moving 0.3 esd at a pair chosen for its cell. That ratio divides one noise-level step by another, and can read −3 ("moved the other way") or 20. The skip catches only steps at floating-point level. `size_esd` sits beside the ratio, but no help text says to read the two together. (b) `None` now means three things: pair not chosen, cold fit failed, or step under the floor. (c) The same k now buys more refits for existing callers. On the guide's ramp `k=3` now also refits the 800 K pair. The release note (`1900.changed.md`) says so. | real, small |
| 4. Case for | "every row of a chosen pair carries its cold_ratio, since its refits are paid for" (WP file 322-324) | Before the change, `k=3` went to one pair through the tied a, b and c rows (15,810 esd each), and the p004→p005 step (−14,062 esd) read "not refitted" (the WP file's folded Inherited note). The skip reuses the tier-1 `NOISE_FLOOR_REL` (`_audit.py`:6455). | strong |
| 5. Tier | the count is a `caller` row; the floor is tier 1 | **Stale:** the `fit:verify_steps` row (`_audit.py`:7396-7400) still says "a cold refit of the two patterns of each of the k largest SeriesResult.steps … which steps it refits is the caller's k over a list sorted by size". It should say pairs. The caller class's condition 2 still holds, since `cold_ratio` moves no fitted value. | finding |
| 6. Families | not applicable | No threshold. Tests: `test_verify_steps_counts_pattern_pairs_not_rows`, `test_verification_leaves_a_step_under_the_noise_floor_unmeasured`, and the assertions in `examples/guides/path.py`. | — |
| 7. Record | `SeriesStep.cold_ratio` | Yes, plus the summary's count of verified rows. | holds |

Would change the verdict: a reader misled by a ratio on a sub-esd row, where neither the docs nor the help say to read `size_esd` beside it. To fix: update the `fit:verify_steps` row's evidence to say pairs.

*Author:* the row says pairs, and the `SeriesResult.steps` help now says to read a ratio
beside `size_esd` (`8078e4c37`).

## Item 7: `rietx.multi.MultiHistogramRefinement.fit:weights` (hand row, tier 1, in `docs/wp/2003-batch/rows.json`)

**holds**, and the case for is stronger. Unit weights are the arithmetic identity of the joint χ², and GSAS-II's per-histogram weight factor also defaults to 1.0. The row's line citations are stale.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "each histogram weighted 1.0, so the joint chi2 is the sum of each histogram's own" (rows.json:1723) | `weights = [1.0] * n` when the caller passes none (multi.py:1773-1775). The caller must decide whether one histogram's σ is less honest than another's. | holds |
| 2. Kind of ambiguity | 1 | Kind 1. | agrees |
| 3. Case against | "dissenter": "none found" | A refiner whose histograms' σ are unequally honest (one histogram's GoF far above 1) reweights so that histogram does not dominate. GSAS-II's `wtFactor` exists for that, but defaults to 1. practice.md has no survey of histogram weights (the Decisions entry notes the same gap for `SharingMap`). | weak |
| 4. Case for | "the joint likelihood of independent measurements whose sigma is honest" | Any other default needs a number chosen from the data. GSAS-II 5.8.4 defaults `wtFactor` to 1.0 (`GSASIIdataGUI.py`:1625, :2169) and multiplies by it (`GSASIIstrMath.py`:4782-4806). I checked that in the rietx-bench copy of GSAS-II, outside this repo. | strong |
| 5. Tier | 1, hand row because `MultiHistogramRefinement.fit` is no `DEFAULT_SEATS` seat (B14) | The seat is not in `DEFAULT_SEATS` (`_audit.py`:222-244), confirmed, so a hand row is right under B14. Tier 2 would also hold on GSAS-II's default. | holds |
| 6. Families | not applicable | not applicable | — |
| 7. Record | "recorded in HistogramResult.weight" | The field exists (schemas/results.py:1585). **Stale citation:** "multi.py:1127-1129, 1199" now points into `_rehold_multi` and `_flat_moments_multi`. The default is applied at multi.py:1773-1775. | finding (text) |

Would change the verdict: a survey that finds a program whose default rescales each histogram, for example by its own GoF.

*Author:* the citation is current and names GSAS-II's default (`8078e4c37`).
