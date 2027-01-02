# WP-2062 — Pawley is the structure-free default

Milestone: unscheduled · Status: 🔄 2027-01-01 — the extraction keeps the counts below the background, with one start lost and known, PR #2774 (#1552, 22nd to 24th sessions); 2026-12-26: a Le Bail fit repeats its plan up to ten times until Rwp stops falling (21st session); a fit with a Pawley or Le Bail phase has the χ² `evaluate` gives, #2648 (20th session); a Le Bail or Pawley stage no longer counts the scale and Biso an earlier stage left free (19th session); a phase hidden under a Pawley phase's lines reads as unseen and is said to be undetermined, PR #2606, whose widened hold Yue approved on 2026-12-24 (17th and 18th sessions); the empty-phase refusal names the route for a bare cell, #1451's first half, PR #2558 (16th session); a stage may refine a Pawley phase and leave the Rietveld phases beside it alone, PR #2503 (15th session); an overlap group's summed intensity carries its esd, #1852, PR #2200 (14th session); site C's last three texts send a first fit to Pawley, PR #2160 (13th session); every site moved to Pawley (A2 in PR #1958); the three constants re-measured (PR #2014); option D replaced the overlap weight, and the overlap width's re-approval waits on Yue; the pseudo-symmetric distortion explained, a field for it to build; no range-cut rule (9th session); option D built and measured, the overlap rows off by default, the default change merged in PR #2022 (10th session); the cell check renamed Pawley with a Le Bail option, PR #2030 (11th session); its label is Pawley validation and `index_pattern` gets no Le Bail option, as Yue ruled (12th session)
Track: What fires, and what stays silent
Depends on: 2011 (the indexer's validation, built provisionally as Pawley); 2311 (the unit dependence, its first bug task); 1910 soft (the extinction screen's fits)
Priority: P2 2026-11-26 — WP-2311 fixed the unit dependence and left decision 0 standing, so its remaining bug tasks come next; A1 already sends every `index_pattern` user through Pawley

## Goal

Every place where rietx chooses a structure-free fit for a user runs the
method the maintainer picks below, site by site, and every name that would
then describe the wrong fit is renamed or records the mode. The evidence for
each choice, including what TOPAS, GSAS-II and FullProf do, is in this file
and in `docs/practice.md`.

## Context

**What "default" means here.** No argument default picks Le Bail. `mode`
defaults to `"rietveld"` in `Refinement.fit` (`refine.py:4838`),
`rietx.refine()`, `Project.create`, `ProjectDoc`, `SequentialRefinement` and
the GUI's create form, and `_audit.py:3315-3320` records that none of the
seven surveyed programs defaults to Le Bail either. rietx picks Le Bail for
the user in four other ways, inventoried 2026-10-27 (an agent's read, its
load-bearing lines checked here):

| | Site | Who sees it | Pawley-ready? |
|---|---|---|---|
| A1 | the indexer's candidate validation, `validate_by_lebail` (`indexing/workflow.py`) | every `index_pattern` user, the GUI's candidate row | **switched** in WP-2011, provisionally |
| A2 | the extinction screen's fits: `_fit_class` (`indexing/extinction.py:773`), the cell-free prefit (`:825`) and the reference fit (`:983`) | `determine_extinction_symbol`, the GUI's Peaks panel | runs, but unmeasured. Its Hamilton count adds `n_lines + n_free_parameters` (`:1137-1141`), and a Pawley `n_free_parameters` already includes the intensity block, so the count would double (read, not run) |
| B1 | the GUI's Adopt sets `doc.mode = "lebail"` (`gui/session.py:2460`) | a GUI user adopting a candidate | yes: the GUI already runs Pawley projects |
| B2 | the wizard's typed cell flips the mode to `lebail` (`gui/src/lib/wizard.ts:157`, pinned by `wizard.test.ts`) | a GUI user without a CIF | yes; a frontend change needs a rebuilt dist |
| C | prose that tells a person or an agent to run Le Bail first: `docs/skill/rietx/SKILL.md` (:77-137), `docs/docs/start/first-fit.md` ("Le Bail before Rietveld", :170-181), `reference/refinement.md`, tutorials 01, 03 and 06, `examples/nac_11bm.py`, `README.md` | every reader and every agent | yes |
| D | `mccusker_default` runs `profile_only` under `lebail` and `pawley_default` under `pawley` (`strategy/staged.py:719`, `_MODE_SUBSTITUTES`); the two have identical stages | API, GUI, agent | yes; `profile_only` also serves Rietveld, so it cannot simply be renamed |

**Pawley already rests on Le Bail.** A Pawley stage with no intensities
carried in seeds its block from one Le Bail partition (`refine.py:4404-4411`,
`Stage.lebail_cycles` partitions). So no option here deletes Le Bail.
`help.lebail_cycles` said Pawley ignores the setting; WP-2011 corrected it.

**Why Le Bail is in question.** rietx's Le Bail re-extracts the intensities
only between least-squares runs (`lebail_cycles` = 3 partitions before each
solve), so one pass refines widths against intensities partitioned at the
starting profile. Measured:

- WP-2011, nine real patterns' true cells, one pass of the indexer's plan:
  Le Bail left `w` on its floor on corundum and zircon and 21 and 44 observed
  peaks unmatched; Pawley hit no floor and left 12 and 11. On a wrong cell
  the Le Bail background sank (−7.3 counts under magnetite's primitive
  rival; Pawley +13.8). Five or ten Le Bail passes did not close the gap and
  cost more than one Pawley fit.
- WP-2011's non-goals, ordinary `profile_only` against `pawley_default` over
  three passes: corundum 0.234 → 0.179 with `y` still on its floor, against
  Pawley 0.152 → 0.139; FAP 0.130 → 0.085 against 0.083 → 0.078; zircon
  0.184 → 0.172 against 0.172 → 0.149.
- Notebook 03 (aragonite): the indexer's one Pawley pass reaches Rwp 0.044,
  the notebook's own two Le Bail passes 0.053.
- Issue #740, folded into WP-1542: with cell and profile at the truth and
  only the background free, Le Bail plateaus at Rwp 1.62 % from 100 to 400
  cycles, Pawley reaches 1.06 % and the Rietveld fit of the true structure
  1.09 %. The cause found there is the background, not the partition.

**What Pawley costs and lacks** (each read at its line 2026-10-27 unless
marked):

- Cost: one intensity per reflection in θ. About equal to Le Bail below ~450
  reflections; on 11-BM NAC's 837, 3.1× on an idle machine (WP-2011,
  10-18). Above 128 columns LM steps by projected CG (WP-1953), and
  `at_bound` is then not exact (`strategy/staged.py:1858-1870`). The esd
  pass builds a dense n×n (`refine.py:6809`, `:8055`).
- `compare_rivals` raises in Pawley (`report/layer2.py:1202`).
- The exchangeability scan returns nothing in Pawley
  (`optimize/identifiability.py:191`).
- No `FROZEN_COMPILE_STALE` recompile: a Pawley result is the frozen
  compile's (`refine.py:5536`).
- Overlap groups are built per phase, so coincident reflections of two
  phases are neither restrained nor flagged (`model/forward.py:4396-4415`;
  inferred from the code, not tested).
- Its three constants (`PAWLEY_OVERLAP_FWHM_FRAC`, `PAWLEY_OVERLAP_LAMBDA`,
  `PAWLEY_OFF_DATA_SCALE_FLOOR`) are tier 3 on the ground "opt-in Pawley
  mode", measured on LaB6 and FAP only (`_audit.py:1868-1890`). A default
  that reaches users unasked removes that ground, so the generality rule
  reopens them. WP-2011's switch already does this for `index_pattern`, and
  that WP holds the decision.

**Added 2026-10-28, from WP-2011's `quick` measurement** (that file's
§ Re-measured 2026-10-28, probes 8-11):

- Cost on a pseudo-symmetric cell. Unbounded on 11-BM NAC, Pawley took 11 s
  at 1223-1241 reflections and 377 s at 2224, where Le Bail took 1.4-2.4 s.
  The 2224 are NAC's orthorhombic subcell redescribed as monoclinic with β
  90.003°, a routine shortlist member. Its last stage needed 89 LM
  iterations, at 2.4 s of projected CG and 0.8 s of dense JᵀJ each. The
  dense normal matrix and CG's dependence on conditioning are solver
  properties: a banded or sparse intensity block is a third route beside
  decision 0's two.
- Under `quick`, the default preset, Pawley validated none of NAC's
  candidates where Le Bail validated one to three. A larger validation
  reserve is no fix (probe 10). So decision 0's cost argument is measured
  now, and on the indexer's own path.
- A unit dependence. Synthetic LaB6's true cell validates at Rwp 0.164 on
  counts and 0.262 with pattern and σ divided by the maximum count. Le Bail
  is invariant (0.2339, 0.2338). It is not the off-data floor or the LM
  curvature probe. Not found. On nine real true cells no reading moved by
  more than 2e-4. A Pawley default needs it found first.
- The three Pawley constants were re-grounded for the indexer's path on
  2026-10-28 (ruling 3: no unmatched count or status moved under any swept
  value). A site this WP moves reopens them only for that site's readings.
- Names: the maintainer ruled 2026-10-28 that the rename is decided here
  (decision 3), so the names break once.

What Pawley has that Le Bail lacks: per-reflection esds, cell esds
marginalised over the intensities (`docs/solver-survey.md:249-251` calls
Le Bail's "known to be optimistic"), intensities bounded at zero, the
overlap flag `PAWLEY_OVERLAP_UNRESOLVED`, and the off-data ridge
(`PAWLEY_OFF_DATA_RIDGED`, WP-1459).

**Names.** If the method changes, these would describe a fit that is no
longer Le Bail. Public: `rietx.LeBailValidation`, `CellCandidate.lebail`,
`CandidateEvidence.lebail_status` and `.lebail_rwp`,
`rietx.indexing.validate_by_lebail`, the `validate_candidates` label "Le Bail
validation" (`help.py:4828`, `gui/src/lib/controls.ts:104`), and tutorial 03's
file name, which is a published URL. WP-2011 kept them and added
`LeBailValidation.mode`. These stay true whatever is chosen, since Le Bail
still exists: the `Mode` literal, `lebail_passes`, `lebail_cycles`,
`LEBAIL_ALTERNATION_STOPPED`, `lebail_scaffold` (both modes use it), and
`FitReport.lebail_gap`, which is a Rietveld-only diagnostic that runs no
least squares (`report/layer0.py:75-114`). The field's term for both methods
is whole powder pattern decomposition (Le Bail 2005).

**Practice** (surveyed 2026-10-27; the table and its citations are in
`docs/practice.md` § Structure-free fitting: Le Bail or Pawley). Three
findings bear on the choice:

- **rietx's Le Bail is not the one the other programs run.** GSAS-II
  (`GSASIIstrMath.py:4808`, checked), FullProf (ran), TOPAS, RIETAN-FP and
  MAUD all re-extract the intensities inside the refinement, once per
  least-squares cycle or iteration. rietx re-extracts only between whole
  solves, so the stall WP-2011 measured may be rietx's schedule rather than
  the method. WP-2011's "recalled, not checked" note is now checked.
- **TOPAS defaults to Pawley** ("The default is Pawley refinement, the
  keyword lebail triggers a Le Bail refinement", Technical Reference v5 §8,
  p.84; read by the survey agent, not by the lead). GSAS-II offers both and
  defaults to neither. MAUD advises Le Bail first, then Pawley. FullProf and
  RIETAN-FP offer Le Bail only; BGMN's mode called "LeBail" is Pawley-type.
- **No program makes a structure-free fit the default mode.** That matches
  rietx: the question here is which structure-free fit rietx runs where it
  runs one for the user, never whether `mode` should default to one.

Le Bail (2005, §IV.C, pp.318-319): two round robins could not show either
method better, and the paper gives no timings.

**The tier of each rule this WP adds.** A site moved to Pawley is a default
or an automatic action, so each move is tiered by the generality rule
(`docs/milestones/generality.md` § The rule). Its kind of ambiguity is 1
(every competent refiner would act) only if the practice survey shows the
programs agree; otherwise it is 2, and the evidence is the measurements
above, which come from lab and synchrotron single-phase patterns
(LaB6, NAC, FAP, the IUCr round-robin pure phases, aragonite).

### Inherited

- **2026-12-28, from WP-2368 (closed): whether Le Bail also fails where reflections crowd is not measured.** SKILL.md §2
  prefers Pawley to Le Bail, and WP-2352's generality judge noted that this sends an agent into crowded patterns
  too. There a Pawley background falls and the high-angle intensities come out too large. The skill already says to check a crowded
  Pawley cell against a structure. Running the crowded cases of `docs/wp/2368-probe/stress.py`
  under `mode="lebail"` would say whether the preference needs a condition.
- **2026-12-24 (PR #2638): the absent LaB6 that kept 20 wt% on NAC (18th session, *The harm the judge
  asked about*) is filed in [2073](2073-the-qpa-record-says-what-its-fraction-rests-on.md).** Reproduced
  on `main` after PR #2606's merge, with its cause and options. Nothing is owed here, and the hold's rule
  stays as Yue ruled it.
- **2026-12-13, from WP-2352 (closed): two more texts now send a structure-free fit to
  Pawley.** SKILL.md §2's Pawley paragraph prefers it to Le Bail, and the manual's
  `reference/refinement.md` § Le Bail passes shows why: on a Lorentzian-rich synthetic
  LaB₆ pattern Le Bail stalls at 34 and 7.2 times its reference from two documented
  starts, with `usable` True, and Pawley reaches 0.99 and 1.00 times its own.
  `tests/test_lebail_false_minimum.py` holds both columns. When this WP changes the
  structure-free default, reword those two texts with the rest of site C.
- **2026-12-08, from the issue triage (#2100): three of site C's texts still send a known
  structure's first fit somewhere other than Pawley.** An agent ran four rounds of Rietveld
  fits on synchrotron capillary data from COD structures, every round at `mccusker_default`,
  and never ran Pawley. It had loaded the skill. On one pattern with coordinates far off, the
  cell, zero, widths and Stephens strain were refined against the wrong structure (Rwp 39 %),
  and the strain could not be used. Checked against the tree at `2ad1d9234`:
  - `docs/skill/rietx/SKILL.md:73`, the §2 plan table, says `mccusker_default` is "a known
    structure's first fit". Rule 4 (`:86`) and §10 (`:181`) fit Pawley first. An agent
    matching its case to a table row stops at the row. Rule 4's condition, "with no
    instrument profile loaded", holds in almost every real case.
  - `PLAN_INFO["mccusker_default"].when_to_use` (`strategy/staged.py`, about line 1103)
    says "The first fit of a known structure". `mccusker_structural`'s says "Run the
    profile-only plan first if the fit is not already close". Both reach a reader through
    `rx.PLAN_INFO` and `capabilities()`.
  - `docs/docs/index.md:12`, the manual's front card, says "Start with a Le Bail fit of a
    standard". The page it links to, `start/first-fit.md` § Pawley before Rietveld, fits
    Pawley.

  *The task:* make the three agree with rule 4, under Yue's ruling of 2026-11-30 above
  ("pawley gives the best possible profile which can then be fixed for rietveld"). The
  table row says `mccusker_default` is for after a Pawley profile or a loaded instrument
  profile, and for the reset. Keep the skill's token count flat or lower (the same ruling's
  "each token in the skill adds up"); the reporter's one-line default order at the head of
  §2 adds tokens the turn-on rules already carry. The `PLAN_INFO` text is reader output,
  settled in the PR with a blind check (`docs/rulings.md` § Delegations, 2026-11-22).

  *Two proposals the issue made, not taken.* Settled by Claude, 2026-12-08, checked blind:
  - An info-level diagnostic (the issue's `PROFILE_NOT_STRUCTURE_FREE`) when a Rietveld fit
    frees profile terms with no Pawley or Le Bail fit in the history. Declined under Rule 1's
    unanimity gate and the 2026-10-23 ruling. A dissenting competent refiner can be named:
    McCusker et al. (1999)'s staged order, which the `mccusker_*` presets follow, reaches the
    structure with no structure-free fit. The 2026-10-23 ruling says a diagnostic fires only
    where it tells one fit from another, and this one would fire on most correct first fits.
    Each history node already records its fit's mode (`RefinementState.mode`).
  - A preset plan (the issue's `pawley_then_structural`) running both halves with the hold
    between. Not built under Rule 5 *Direction*: the table row meets the reported case. In
    *Practice* (`docs/practice.md` § Pawley or Le Bail first, then Rietveld), TOPAS, FullProf
    and RIETAN-FP run the two fits as two jobs. GSAS-II's scripted recipe runs them as steps
    of one job but keeps the profile refining, so no surveyed program ships fit, hold, refit
    as one preset. A stage cannot switch mode today (`schemas/plan.py` has no per-stage
    `mode`), so building it means new plan machinery, and its preset name would go to Yue.
    Reopen if an agent that has read the corrected §2 still starts at `mccusker_default`.

- **2026-11-30, from a user's benchmark against TOPAS: Le Bail from the skill's background seed
  stays stuck where Pawley from the same start does not.** On a user's two-phase capillary
  pattern, Le Bail at 5-55° ends at 3.1× the Rwp that Pawley reaches with the same plan. The
  number is the same on `main` at `89a87d5ab` and on 1.13.0. TOPAS's Le Bail from the same start
  lands within 3 % of rietx's Pawley. Four probes put the cause in the background's start:
  - `auto_background(kind="chebyshev", seed=True)` seeds a flat line, and this pattern's
    background is far from flat. The first partition hands the difference to the intensities.
    The intensities are then frozen inside each stage, so the background stage has nothing to
    pull it into shape, and no pass of the alternation recovers.
  - With the Pawley answer's background and every other parameter at its seed, Le Bail lands
    within 16 % of Pawley's Rwp. With the Pawley answer's other parameters and the seed
    background, it lands at the stuck value again.
  - From the Pawley answer's parameters with flat starting intensities, one partition lands
    within 4 % of Pawley. So the partition itself works.
  - Holding the background for a first stage, which is what fixed TOPAS's flat start, does not
    help rietx.

  At the stuck answer one phase's Lorentzian size width has grown to carry the misfit, and 774 of
  its 886 reflections sit at zero intensity. Nothing fires except `LEBAIL_ALTERNATION_STOPPED`.
  This is WP-1542's failure with a sloped background in place of a hump. WP-1542 closed it with
  no finding under the 2026-11-03 ruling on Q1, and made the skill's rule 5 (`seed=True`,
  co-refined) the protocol. Here that protocol is what failed. The case is evidence for decision
  0. Pawley escapes because it solves the background and the intensities in one solve. TOPAS
  escapes because it re-partitions every cycle, which is route (b). Probes and per-stage numbers
  are kept outside the tree with the user's data.

- **2026-11-29, from [2076](2076-the-extinction-screen-names-a-wrong-class-at-a-correct-cell.md)
  at its close (PR #1738): the extinction screen's class fits are scored without reading their
  `status`.** Issue #1685 lists the screen among four ΔBIC callers that never read either fit's
  `status`. WP-2220 built the check for the other three and fenced this one out, because the class
  χ² then sat below the reference χ² on every certified row. Since WP-2076's Pawley scoring, that
  reason is mostly gone: 29 of 12 513 class fits sit below the reference on WP-2076's good-cell
  rows, and `test_no_class_fits_better_than_the_lattice_that_contains_it` pins none below it on
  the five synthetic groups. What remains, checked on `main` at `465ecdc51`: `_fit_class`
  returns the fit and nothing reads its `status`, so a class fit stopped on `max_iter` is scored as
  if it were a minimum. The screen already abstains on a class fit that raised, and the prefit
  reports `LEBAIL_CYCLES_AT_CAP`. A2's row owns `_fit_class`, so the check belongs with A2's
  measurement. One more note from WP-2076's last entry: the prior's "contradicting" test still uses
  `>= DECISIVE_DELTA_BIC`, which the 2026-11-13 margin ruling did not address.

- **2026-11-28, from the issue triage (#1852, a bug in an output): the sum
  `PAWLEY_OVERLAP_UNRESOLVED` names as the datum has no esd anywhere.** The
  diagnostic says "Use the group's summed intensity as the datum". The fit
  forms the full covariance of table and intensities, then keeps the
  intensities' esds (`model.pawley.stderr = stderr_full[n_table:]`) and slices
  the correlation to the table block (`corr_full[:n_table, :n_table]`,
  `optimize/least_squares.py:3910-3914` at `02341ffdb`; the blocked path does
  the same). `_pawley_unresolved_diagnostics` (`refine.py:10560`) reads only the
  per-member esds. So a caller can form only √(σ₁² + σ₂²). The reporter's
  synthetic case (`P m m m`, a = 5.000, b = 5.003 Å, the (0 1 2)/(1 0 2) pair):
  ρ = −0.919, the sum's esd from the covariance 2.98, the caller's √(σ₁² + σ₂²)
  10.29, so the caller's number overstates the datum's uncertainty 3.5×. Their
  numbers, not re-run here; the code path is as they describe. The reporter
  offers (a) the group's sum and its esd gᵀCg on the diagnostic or on a typed
  overlap-group row, or (b) the intensity block of the correlation, or a
  `sum_esd(indices)` helper, on the result. Rule 4 ("the statistic travels with
  any verdict") leans to (a): the verdict is the group's, so its statistic rides
  with it. That is an API shape the session working this settles under Rules 4
  and 5. A bug task beside the two absolute floors below.
  *(2026-12-12, 14th session: fixed in PR #2200. The message quotes the
  sum with its esd, option (a) without a new type; § Handover log.)*
- **2026-11-27, from WP-2317: on a large cell Pawley is 3-7× faster than Le Bail
  and lands at a third of its Rwp.**
  - Measured on a synthetic large cell (one run each, Linux, `[dev]`):
    Pawley 23.7 s, Rwp 0.045 against Le Bail 154.9 s, Rwp 0.151 at 899
    reflections; Pawley 125.4 s, 0.042 against Le Bail 351.8 s, 0.145 at 1 601.
  - WP-2317 puts Rule 5's Le Bail fence (R3) to the maintainer, including
    whether "route a large cell to Pawley" is the answer for a user at the wall
    on Le Bail. That would close WP-2316 on its angle 9. *Ruled 2026-11-27: the
    fence is lifted and Le Bail follows practice, so WP-2316 proceeds. This WP's
    route (a), Pawley as the default where rietx picks, is unchanged.*
  - WP-2316 task 1 asks why Le Bail lands so much worse here. Its answer may
    bear on this WP's site-by-site choice. *Answered 2026-11-27 by WP-2316:
    the threefold Rwp came from the probe's unseeded background, so the
    "third of its Rwp" above does not hold for a fit seeded as the skill
    says (seeded Chebyshev: Le Bail 0.047, Pawley 0.044). What does bear
    on this WP: a Pawley fit started from Le Bail's wrong answer climbs
    back to 0.0445, while a Le Bail partition at that answer settles at
    0.1395 whatever intensities it starts from. Pawley's joint solve leaves the valley the unseeded start
    leads into, and Le Bail's alternation of partition and solve does not.*
  - WP-2315 (filed, not started) plans to make the large Pawley step faster.
- **2026-11-26, from WP-2311 (closed): the unit dependence is fixed, decision 0
  stands, and this WP is unblocked.** The 2026-10-28 reading was a start
  dependence. The probe rescaled the data but left the declared background in
  counts, and the equal-split restraint's absolute 1e-10 floor then locked the
  overlap groups the seed had emptied. On real data, groups that collapsed in
  the first stage locked the same way (NAC −1.8e-4 Rwp, magnetite −6.3e-4,
  counts and scaled units now agree). Fixed by
  `PAWLEY_GROUP_SCALE_FLOOR_REL`; a phase with nothing measured gets no group
  rows for the stage. Two absolute floors remain in the Pawley path, both for
  this WP's bug list:
  - **For Yue:** `PAWLEY_OFF_DATA_SCALE_FLOOR` = 1.0 is in counts and binds on
    a pattern scaled to a maximum of 1. That is a 5.7e-6 Rwp gap on zircon's
    true cell and 7e-7 on corundum's, and none at 1e-10 (WP-2311 Finding 4).
    It is tier 3 at 1.0 by WP-2011 ruling 3. A relative form needs an anchor
    for a phase with no measured on-data intensity, and the ruling is yours.
    *(2026-12-04: closed on measurement, settled by Claude. Over nine decades
    of the floor, in counts and with the pattern scaled to a maximum of 1, no
    cell, zero or width row moved 0.002 esd and no intensity 0.012 esd. The
    floor stays absolute at 1.0, and the generality review holds. See the
    7th session's entry.)*
  - `_pawley_unresolved_diagnostics` (`model/forward.py`) divides each esd by
    max(|I|, 1e-10). In small enough units that floor decides
    `PAWLEY_OVERLAP_UNRESOLVED`. Unmeasured: nothing in WP-2311's probes
    reached it.

  And one start dependence that is not the restraint's (WP-2311 Finding 6).
  A one-stage Pawley plan (background, cell, w and the shift freed together)
  from a declared background 70× above the data reads Rwp 0.449 against
  0.162, with or without the group rows. The seed leaves 19 of 20 reflections
  on the partition floor, and the joint solve lands in another basin. Staged
  plans that refine the background first recover. The seed is one Le Bail
  partition against the declared background. Whether it should partition
  against a fitted background, or the plan should always lead with the
  background, is this WP's to decide before Pawley reaches a site where a
  caller's own one-stage plan meets a bad background.

- **2026-11-26, from WP-2311: the unit dependence is its own WP.** At Yue's request, this
  WP's first bug task (synthetic LaB6's true cell at Rwp 0.164 on counts and 0.262 rescaled)
  moved to WP-2311, and this WP now depends on it. That task has its own goal, its own suspects
  and a scale-invariance test to land. The bugs-first order is unchanged: no site here moves
  before WP-2311 closes, and if WP-2311 finds the dependence belongs to the method, decision 0
  goes back to Yue.
  Read on `main` at `68dae52c` while filing it, not ticked here: WP-2076's PR #1460 (merged)
  looks like it has delivered two of this WP's open tasks. `indexing/extinction.py` sets
  `SCREEN_MODE = "pawley"` for the shared, reference and class fits, and `hamilton_justified`
  is passed `n_free_parameters` alone (`:1527`). Only the cell-free prefit is still Le Bail
  (`:1083`). The next session on this WP checks both against its task lines and ticks them.

- **2026-11-19, from WP-2017 group J (PR #1577, Q14): Le Bail's doublet-weight gap and FAP's
  Rwp.** With the Kα2/Kα1 weight free in every mode, Le Bail read it 4.3 and 11 plain esds
  below Rietveld and Pawley on FAP and SRM 1976a, and its FAP Rwp sits above Rietveld's. No
  cell moved more than 0.59 plain esd. The maintainer kept the weight free in Le Bail (one rule
  across modes) and filed the gap and the Rwp here, under the 2026-11-05 ruling that Pawley is
  the direction (#1577, comment 6963408737). Owed here: whether the gap is Le Bail's partition
  (Pawley agrees with Rietveld), read when the default changes.
- **2026-11-19, from WP-2219: a Pawley fit's discarded direction is never named.**
  `staged.py`'s guard skips every solve with `outcome.n_aux`, because the intensity block
  lies outside `outcome.jac`. So `COVARIANCE_DIRECTION_DISCARDED` cannot fire on a Pawley
  fit. WP-2219 owns the fix, which tests the augmented matrix. Once Pawley is the
  default, read that WP's Pawley count before quoting Pawley esds as complete.
  **Update 2026-11-21, from WP-2219 (PR #1718, merged):** the guard now tests the matrix
  augmented by the intensity block, so a Pawley solve's discarded direction is named and its
  parameters carry no esd. Over the full suite, 357 Pawley solves discarded a direction and
  touched 6 758 intensity columns: 5 800 in overlap groups, 423 off the data and 535 in
  neither. WP-2230 owns the 535.
  **Update 2026-11-21, from WP-2230 (PR #1736):** the 535 were a subtraction artefact, so
  nothing here grows. The 423 off-data intensities were also inside the 5 800. The other 958
  came from one joint Pawley fit, whose block the probe could not see. They are the cubic
  (330)/(411) coincidence, grouped and centred just past the data's end. On the merged tree
  every touched intensity sits in an overlap group, and none is cross-phase.

- **(Fixed on the draft PR of 2027-01-01, 22nd session.)** **2026-11-15, from the issue triage (issue #1552): the Le Bail partition clips each
  channel's net count at zero, and that biases the intensities up and the background
  down. Decide it or retire it with this move.** `lebail_update` hands the reflections
  `max(y_obs − background − extra, 0)` per channel, and `structure_intensity_partition`
  does the same so that the two nets agree. Below the background, Poisson noise is set
  to zero while noise above it is kept. *Checked against the tree at `98d7ba8e3`:* both
  clips are there (`model/forward.py:3313` and `:3473`). The clip dates from the first
  Le Bail code, before the 2026-08-14 rename, and no record gives a reason for it.
  `docs/practice.md` § Ranking extinction symbols records that GSAS-II clamps the same
  way (`GSASIImpsubs.py:177`). The reporter measured, not rerun here: on a synthetic
  LaB₆ pattern, χ²_red 1.69 as shipped and 1.09 with the clip removed, against Pawley's
  1.02. At four passes the gap is 1.054 against 1.020. `report.lebail_gap`'s ratio is
  0.826 as shipped and 0.990 unclipped, so `LEBAIL_GAP_NOTABLE` (1.5) reads differently
  once the floor is near 1. On real data the clip is a small part of the Le Bail-Pawley
  gap: SRM 660c 7.2239 to 7.2236 against Pawley's 6.6459, and 11-BM Si 640c 2.4428 to
  2.3426 against 2.1929. Removing it moves every pinned Le Bail number (`test_lebail_*`,
  the Le Bail bar in `test_acceptance_nac`, WP-1542's docstring tables, the
  `lebail_gap` goldens). It also touches Pawley, whose block is seeded by one Le Bail
  partition (`refine.py`, `PAWLEY_SEED_CYCLES`). No code changed, settled by Claude
  under Yue's ruling of 2026-11-05 (a Le Bail change that moves every fit's numbers waits
  or goes to this WP), as the two WP-1542 entries below were. The reporter offers the
  one-line fix with its golden updates as a PR.

- **From WP-2104, 2026-11-12: a joint fit refuses Le Bail, and the joint Le Bail arm
  is retired here.** WP-2104 built the Pawley arm of a joint fit
  (`refine_multi(mode="pawley")`) and left Le Bail refused with a
  `NotImplementedError`, under the 2026-11-05 ruling. Le Bail's partition runs
  between solves, so a joint arm would need a partition loop around the stacked solve.
  The arm was retired to this WP on 2026-11-13, settled by Claude under Yue's
  2026-11-05 ruling, and Yue raised no objection. If this WP retires Le Bail from the
  structure-free sites, the joint refusal is already the end state and needs no work.

- **2026-11-08, from the issue triage (#1451): whether `lebail_scaffold` is exported beside `Phase`.**
  The issue's other half is done: the `Phase(atoms=[])` refusal names the function by its full path
  (PR #2558). A top-level export grows the public surface, so it is the maintainer's call, best made
  with decision 3's rename. The name says Le Bail, and the function serves both methods.

- **From WP-2316, 2026-12-10: a staged Le Bail fit's passes do not reach a fixed
  point.** On tutorial 03's aragonite pattern the Lorentzian width Y still creeps at
  pass 6, in the true group Pmcn as in Pmmm (WP-2316's handover entry of 2026-11-29,
  2nd session, has the table). So how many solve-partition passes a Le Bail fit runs
  changes its answer. WP-1323 owned the pass count and closed on 2026-10-03 without
  this finding. Decide it or retire it with this move. The partition on a result's own windows
  (20th session) leaves it as it was.

- **From WP-1542, 2026-11-05: under TRF a Pawley fit reads its seed on FAP.** With
  `solver="trf"` a 3-cycle seed stops at Rwp 8.17 % and a 300-cycle seed reaches 7.87 %
  (LM 7.86 % from either), 8.8 esd apart. LM reads nothing of the seed on the four
  patterns measured, and TRF nothing on #740's two patterns or corundum.
  `refine.PAWLEY_SEED_CYCLES` stays 3 with this as its failing case. It belongs in
  the Pawley bug list this WP fixes first.

- **From WP-1542, 2026-11-05: three facts about Le Bail for decision 0.** A stage's
  partition now repeats until a cycle moves 1e-7 of the Bragg counts, under a cap of
  25 000. That closes #740's plateau inside a fit: Rwp 1.07 % against the true
  structure's 1.09 %, where three cycles gave 1.61 % on that plan. Its cost falls on
  the caller who picks `mode="lebail"`: BT-1 LaMnO3 went from 0.45 s to about a
  minute. The extinction screen stays on three fixed cycles
  (`indexing.extinction.SCREEN_LEBAIL_CYCLES`), because a settled partition failed
  10 rows of its margin and gate tests. This WP's move to Pawley retires that
  constant, and it should say so when it lands. The issue's per-iteration
  re-extraction question stands, though the plateau no longer argues for it.

- **2026-11-05, from WP-2076: A2 alone loses corundum.** With Pawley in the screen's class and reference
  fits, corundum's `R - c -` becomes `R - - -` (+59 to +70), because the reference's four lines at
  untestable positions absorb neighbouring tails while the BIC charges only the six testable ones. The
  score must drop only the lines a class is charged for, which is one extra fit per class. WP-2076
  § Findings has the numbers and `~/.cache/ghostshift/rietx/wp-2076/candidate.diff` the patch. That patch
  also counts `n_free_parameters` alone, this WP's Hamilton-count task. A Pawley screen read the same
  on two rows at pattern and σ × 5 × 10⁻⁵, so the unit-dependence task does not reach it there.
  Answered 2026-11-07 (Yue): WP-2076 lands it first, once the screen times under 30 s on NAC. So
  WP-2076 takes this WP's Hamilton-count task and its A2 row. Tick them here when WP-2076 merges;
  if the NAC timing sends it back to Yue, they stay here.
  2026-11-07, WP-2076's third session: NAC timed at 0.97-1.04 s against 0.92-0.97 s on `main`, so
  PR #1460 carries both. The shared, reference and class fits are Pawley; the cell-free prefit
  stays Le Bail at `SCREEN_LEBAIL_CYCLES`, whose `_audit` row now says it governs the prefit alone.
  2026-11-07, WP-2076's fourth session: the constant is gone, so this WP has nothing to retire.
  Re-measured on the prefit alone over eleven screens, settling the partition recovers a
  synthetic cell that three cycles lose and moves FAP's cell up to 1474 ppm, and changes no
  answer WP-2076's open margin task does not own. The prefit now settles like every Le Bail
  fit. Moving the prefit itself to Pawley would be a new question, with those eleven screens
  as its bar.

- **From WP-2011, 2026-10-28: Pawley's cost on large patterns, re-measured
  with option (c) built** (WP-2011 § Option (c) probed, commit e39b8c19d on
  its branch). A Pawley stage above the BVLS cut now forms JᵀJ sparse over
  its frozen windows and preconditions the projected CG with an incomplete
  LU. A pseudo-symmetric candidate's fit fell 376 s → 34 s with no reading
  moved, so decision 0's cost argument should be re-measured before it is
  ruled on. Well-conditioned fits gained little (NAC's true cell 6.0 → 4.8
  s, FAP 1.1 → 1.3 s). What still costs on the true cell (probe 15): the
  dense J build (1.1 s of 5.8), the esds every stage computes (0.77 s), and
  recompiling the reflections of a held cell at each stage (0.89 s), each a
  separate change. Merging exact coincidences (one intensity per distinct
  d-spacing) cut NAC's true cell from 849 to 299 columns at an unchanged
  Rwp. It changes the model only where the data cannot separate the
  reflections, so it is a candidate for every site here.
- **From WP-2011, 2026-10-28 (3rd session): the validation default is
  decided, and the dense path is fast too.** Under the maintainer's
  delegation the indexer's validation fit is Pawley, `quick` keeps 15 % of
  its ceiling for validation (was 8 %), and the fits run cheapest first. On
  11-BM NAC that validates the true cell, which no fit reached at 8 %. Past
  `PAWLEY_SPARSE_DENSITY` a Pawley step now uses the exact, shifted Cholesky
  factor and a projected search (Lin & Moré 1999): lab pseudo-symmetric
  candidates went from a whole-budget solve (1204 products at 601 columns)
  to 157, readings unchanged. Two costs stay open for every Pawley site here:
  the sparse ILU path still spends its budget on a singular face (FAP as
  monoclinic C, 944 columns, 1882 of 1888 products, 12 s; a shifted ILU
  fixed it offline but slowed FAP.XRA's real fit), and the panel scoring
  that spends `quick`'s reserve is WP-2063's.
- **From WP-2315, 2026-11-30 (4th session): the sparse step takes a complete
  factor.** Below `PAWLEY_SPARSE_DENSITY` the projected CG's incomplete LU is
  gone. The sparse free block is factored exactly (SuperLU, symmetric mode),
  shifted as the dense block is, with the dense path's face Newton step and
  projected search. A user's 41° large-cell Pawley fit went from 95.3-98.4 s to
  12.9-13.0 s at the same Rwp, and no step solve there now runs to its budget (57 of
  66 did). This answers the note above about the ILU path's singular face only
  in part: FAP as monoclinic C (944 columns) was not re-run, since its candidate
  list is not on the tree. WP-2315's 4th-session entry has the numbers.
- **From WP-2063, 2026-11-01: a Pawley step now stops on its cancel, so its
  cost shows as unvalidated candidates rather than an overrun.** One LM step
  on 11-BM NAC's cI metric described as tP (4552 reflections) refactorised
  its free block 1099 times in 27 s inside the projected CG. The cancel is
  now read there, so a run ends at its ceiling (20.18 s late → 0.01 s under
  `Deadline(15)`). Issue #1231 also reported two costs this did not address
  and did not re-measure: under `preset="full"` on aP2 every candidate read
  `not_validated` where Le Bail validated the top three, and peak RSS rose
  3.0 → 7.7 GB. Both are the Pawley fit's own cost.

## Decisions (maintainer)

0. **Replace, or repair.** Two routes reach a converged structure-free fit.
   (a) Pawley wherever rietx runs one for the user (this WP's sites). (b)
   Re-extract the Le Bail intensities inside the solve, once per
   least-squares iteration, as every surveyed program does. (b) keeps
   Le Bail's per-fit cost, which matters on large patterns (NAC's 1668
   reflections: 107 s against 8.5 s under load, WP-2011 probe 6), but it
   changes the residual between iterations. The bounded LM's trust region
   judges each step by comparing the predicted with the actual reduction of
   one fixed objective, and the frozen-per-stage invariant (root CLAUDE.md)
   exists to keep that objective fixed. So (b) is a design WP with its own
   measurements, not a setting. (a) is the cheaper route and is what
   WP-2011 built for the indexer.
1. **Which sites move.** A1 (done provisionally), A2, B1-B2, C, D, each
   on its own; doing nothing at a site keeps Le Bail there.
2. **A2's timing.** In this WP after WP-1910 lands, or inside WP-1910
   (PR #1170 open, by @mustachefeeling), with the Hamilton count fixed first.
3. **Names.** Keep the `lebail` family and record the mode (WP-2011's
   provisional choice), or rename to the field's term with old files still
   opening (`schemas/migrate.py`'s read-point mechanism).
4. **Le Bail's own repair.** WP-1542 (a Le Bail background left at its seed,
   issue #740) continues as it is, or drops a rung once no default path runs
   Le Bail.

**The record, 2026-11-01.**

- 0. **Decided 2026-11-01 (maintainer): replace, route (a), with Pawley's
  known bugs fixed first.** The end goal is Pawley wherever rietx runs a
  structure-free fit for the user: the extinction screen (A2), the GUI's
  Adopt (B1), the GUI's new-project wizard (B2), and the prose that says
  "Le Bail before Rietveld" (C). The bugs come first, in the order of the
  Tasks below: the unexplained unit dependence (synthetic LaB6's true cell at
  Rwp 0.164 on raw counts and 0.262 rescaled), the extinction screen's
  Hamilton count taking Pawley's intensities twice, `compare_rivals` raising
  in Pawley, the exchangeability scan returning nothing, and cross-phase
  overlaps neither restrained nor flagged. If the unit dependence turns out
  to belong to Pawley in rietx's form, bring decision 0 back: the brief named
  that finding as the one that would favour the repair, route (b).
- 1. **Decided 2026-11-01 (maintainer), with decision 0:** A2, B1, B2 and C
  move. A1 is already Pawley (WP-2011). **Settled 2026-11-01 by Claude under
  the WP's own definition of a site** (rietx choosing for the user): D stays.
  Under `mccusker_default` the caller has chosen `mode="lebail"`, so the
  substitution runs the method the caller picked.
- 2. **Settled 2026-11-01 by Claude under the record:** A2 moves inside this
  WP, after the Hamilton-count fix. The other route, inside WP-1910's PR
  #1170, is gone, because #1170 merged on 2026-11-01 (`3defa3b6`).
- 3. **Settled 2026-11-01 by Claude under the root CLAUDE.md rule "a declared
  name is a claim":** the `lebail`-named public names are renamed to the
  field's term for both methods, whole powder pattern decomposition (Le Bail
  2005). The rename lands in the change that makes Pawley the method, so the
  names break once (the maintainer's ruling of 2026-10-28). Old files open
  through `schemas/migrate.py`'s read points. The names: `rietx.LeBailValidation`,
  `CellCandidate.lebail`, `CandidateEvidence.lebail_status` and `.lebail_rwp`,
  `rietx.indexing.validate_by_lebail`, the label "Le Bail validation", and
  tutorial 03's file name (a published URL). The names listed in § Context as
  true either way stay. A renamed result field changes what a fit returns, so
  it goes to the maintainer before merge under the reader-output rule.
  *(Superseded 2026-12-04: Yue ruled the names Pawley; see the record of that date below.)*
- 4. **Settled 2026-11-01 by Claude, following decision 0** (this decision
  was written to follow the site choice): WP-1542 drops one priority rung,
  P2 to P3. A user who picks `mode="lebail"` still meets its background.

**The record, 2026-11-23.** The first entry is Yue's ruling. Claude settled the
others. An earlier settlement by Claude is evidence for a later session, never a
ruling.

- **Ruled 2026-11-23 (Yue), on the indexing GUI:** "the default structure-free
  fit should be pawley." Yue gave it during WP-2240's review of the indexing
  workflow. It agrees with decisions 0 and 1 of 2026-11-01. Its text names no
  site and no order of work.
- **B2, B1 and C move to Pawley, after this WP's open bug tasks.** B2 is the
  wizard's `modeFor` (`gui/src/lib/wizard.ts:313`), which picks `lebail` for a
  typed cell. B1 is `POST /api/index/adopt` when the request names no mode
  (`gui/session.py:3087`). C is `docs/skill/rietx/SKILL.md`'s advice that Le Bail
  "is for a cell without a trusted structure" (`:84`). The bug tasks come first,
  and the unit dependence comes first among them. The 2026-11-23 ruling does not
  lift decision 0's bugs-first order. Reading it as a waiver would amend
  decision 0, and that call is Yue's. Until the bugs are fixed, a skill row
  sending agents to Pawley would send them to `compare_rivals`, which raises
  there. Settled by Claude under decisions 0 and 1 and the 2026-11-23 ruling,
  2026-11-23; checked blind.
- **The extinction screen's cell-free prefit (part of A2) is measured before it
  moves.** WP-2076 left the prefit on Le Bail and called its move a new
  question, with eleven screens as its bar (§ Inherited, 2026-11-07). Decision 0
  covers A2, so the direction is decided. Measure the prefit under Pawley on
  those eleven screens first. It lands after the bug tasks, like every site. If
  a ranking regresses, the move goes back to Yue. Settled by Claude under
  decisions 0 and 1, with WP-2076's note as the bar, 2026-11-23; checked blind.
- **Report layer 0's `lebail_gap` stays on Le Bail.** It is no fit a user is
  given. It partitions the intensities once at the converged Rietveld state and
  runs no least squares (`report/layer0.py:214-252`). § Context already lists it
  among the names that stay true either way. Moving it would add a solve to every
  Rietveld report and change a number on each, which changes a default for every
  user. Settled by Claude under this WP's definition of a site, 2026-11-23;
  checked blind.
- **`validate_by_lebail` runs Pawley, and the whole `lebail` family is renamed
  in one change.** The family is decision 3's list. No name in it is renamed
  alone. The change lands after the unit-dependence task, because that task can
  reopen decision 0 and return A1 to Le Bail. If a renamed field is stored in a
  document, its migration is a stored-format change, and that goes to Yue.
  Decision 3's reader-output step stands. Settled by Claude under the 2026-10-28
  ruling that the names break once and the 2026-11-23 ruling that API naming is
  Claude's call, 2026-11-23; checked blind.
- **The three tier-3 Pawley constants reopen when the first of B1, B2, C or the
  prefit lands.** They are `PAWLEY_OVERLAP_FWHM_FRAC`, `PAWLEY_OVERLAP_LAMBDA`
  and `PAWLEY_OFF_DATA_SCALE_FLOOR`. This names the trigger for the last task
  below. Settled by Claude under that task and the generality rule
  (`docs/milestones/generality.md` § The rule), 2026-11-23; checked blind.

**The record, 2026-11-30.** The first four entries are Yue's rulings.

- **Ruled 2026-11-30 (Yue), on the skill:** "pawley gives the best possible
  profile which can then be fixed for rietveld. the sections you mentioned
  should be changed. lebail should be replaced with pawley everywhere." And:
  "a common practice is to limit the angular range to get a good profile with
  pawley on an easier background, before fixing the profile for the full
  range. it's useful for agents to know they have these handles. let's be
  mindful that each token in the skill adds up, though." This moves the skill's
  half of site C now. The 2026-11-23 hold existed because `compare_rivals`
  and the exchange scan refuse Pawley. Those run on the Rietveld fit that
  follows, so the skill sends no agent to them in Pawley.
- **Ruled 2026-11-30 (Yue): drop Pawley's Le Bail seed.** "drop it, it seems
  pointless." Measured before removal, on the clean and overlapped synthetic
  LaB6 (raw, units ×1e-3, background 100× high), two large synthetic cells,
  FAP and 11-BM NAC: the seed and a flat start gave the same Rwp to 1e-6 and
  the same cells to 1e-3 esd, at identical iteration counts under LM. Under
  TRF on FAP and NAC the two also agree; the TRF early stop the audit row
  recorded on 2026-11-05 no longer reproduces. A first Pawley stage now keeps
  the compile's flat start (the median count).
- **Ruled 2026-11-30 (Yue): the skill gives directions, not supporting
  evidence**, and should be trimmed further in general. The sections this WP
  touched were rewritten that way. The whole-skill trim is its own task.
- **Ruled 2026-11-30 (Yue): the Pawley-then-Rietveld recipe is tested**, "a
  standard technique in refinement". `test_pawley.py`'s
  `test_a_pawley_profile_held_for_rietveld_keeps_a_wrong_structure_out_of_the_widths`
  is that test.
- **The skill's "seed the background" rule is dropped for Pawley.** On NAC,
  `auto_background` unseeded and seeded reach the same Pawley answer. It was
  a Le Bail rule. Settled by Claude under the measurement, 2026-11-30.
- **The `series.md` line on per-condition Pawley profiles is not added.** The
  section already says to hold the instrument and free the per-phase widths.
  SKILL.md §2 rule 4 now says where the profile comes from. Settled by Claude
  under Yue's token ruling above, 2026-11-30.
- **Ruled 2026-12-02 (Yue): the shorter-range rule is dropped for now.** "drop it
  for now." On synthetic LaB6, NAC and FAP, holding a low-angle Pawley profile
  over the full range missed the high-angle widths and moved the cell. Refitting
  the full range from the low-range answer matched a one-go full-range fit but
  never beat it, and saved no time. None of the three patterns failed in one go,
  so the case the practice serves is untested. The rule returns with a pattern
  where a one-go full-range Pawley fit fails and a short-range start rescues it
  (the numbers are in the 2026-12-01 handover entry). SKILL.md's later rules
  renumber 5-21.
- **Ruled 2026-12-02 (maintainer): A2's prefit moves to Pawley (option b),
  accepting the abstention at ×1.005 on the synthetic monoclinic case.** The
  brief is the 4th session's § Question. On that case the Le Bail prefit let
  the screen name `P 1 21/c 1`, and the Pawley prefit leaves it `unreliable`.
- **2026-12-04: a pseudo-symmetric cell's distortion gets a field, and no warning.**
  Settled by Claude under Yue's 2026-11-16 trigger (`docs/rulings.md` § Triggers:
  a thresholded verdict over a fit result is expected as a field the caller
  reads). The evidence and the warning options considered are in the 8th
  session's handover entry. The field's name and seat go to Yue at
  implementation.
- **2026-12-04 (Yue), direction on the overlap weight**, given on the 7th session's brief,
  verbatim: "Any pulling against the cell, I think, is quite detrimental. I think what a
  human might actually do is try to cut the data to below the point where peaks are clearly
  distinguishable. Is that something that we can implement as a clearly workable heuristic?
  Alternatively, in the skill somewhere? The other thing to do, I think, is to test this on
  a range of data of different symmetry levels if you haven't done so already. ... One is
  the heuristic either implemented programmatically, if there could be clear rules found,
  or via judgment through the skill, and then more testing on the default". The 9th
  session's entry answers both halves and carries the refreshed brief.
- **Ruled 2026-12-04 (Yue), on the 9th session's brief**, verbatim: "pawley: do not add range
  cut to the skill. it's unncessary tokens. save your findings in the appropriate place. Let's
  build D and measure, consider if pseudosymmetry can be sped up somehow". So the skill's
  range-cut paragraph is removed; its findings stay in the 9th session's entry and
  `docs/practice.md` § Where the range of a structure-free fit ends. Option D (the overlap
  rows off, the off-data ridge kept at 1) is built and measured in the 10th session.
- **Ruled 2026-12-04 (Yue), on the 8th session's lattice-symmetry field**, verbatim: "wait on
  the lattice-symmetry field. if we do have it, we don't want it to be distributed with every
  refinement result, since it's often not relevant." So the field is not built now. If it is
  built later, it never goes on `RefinementResult`: it goes on the report or an on-demand call.
- **Ruled 2026-12-04 (Yue), decision 3**, verbatim: "Yes, rename the family to Pawley.
  However, we should retain the option of doing Le bail, should someone, however unlikely,
  want to do that." He weighed three options: A, the field's term for both methods, whole
  powder pattern decomposition ("structure-free" names); B, Pawley (chosen); C, keep the
  `lebail` family and record the mode (WP-2011's provisional choice). This replaces Claude's
  settlement of 2026-11-01, which had picked A. The names: `rietx.LeBailValidation` →
  `PawleyValidation`, `CellCandidate.lebail` → `.pawley`, `CandidateEvidence.lebail_status`
  and `.lebail_rwp` → `.pawley_status` and `.pawley_rwp`, `rietx.indexing.validate_by_lebail`
  → `validate_by_pawley`, and tutorial 03's file → `03_peaks_indexing_pawley`. Each old public
  name raises an error naming its replacement. The names § Context lists as true either way
  stay, and `PawleyValidation.mode` keeps its stored default `"lebail"`, so a record written
  before WP-2011 still reads as the Le Bail fit it was.
- **"Retain the option" is read as: Le Bail stays wherever it already is, and the cell check
  can run it on request.** `fit(mode="lebail")` and the GUI's adopt route are untouched.
  `validate_by_pawley` takes `mode="pawley"` (the default) or `"lebail"`, refuses anything
  else at the call (WP-2302), and records the mode it ran in `.mode`. `index_pattern` gains
  no argument, since a new top-level argument name would be Yue's call. Settled by Claude
  under the ruling's text, 2026-12-04.
- **Ruled 2026-12-05 (Yue), on the shift brief's item 3**, verbatim: "go". His whole reply
  to the five-item brief was "1. c 2. go 3. go 4. no. 5. go." Item 3 was the follow-up to
  PR #2030. The indexer's cell check is labelled "Pawley validation" wherever "Whole-profile
  validation" named it, and tutorial 03's old address in the new tree redirects to its new
  one. This reverses two calls the 11th session settled: number 1 (the label stays) and
  number 4 (no redirect inside the new tree).
- **Ruled 2026-12-05 (Yue), on the shift brief's item 4**, verbatim: "no". `index_pattern`
  gets no Le Bail option: declined by Yue 2026-12-05. `validate_by_pawley(mode="lebail")`
  still accepts Le Bail under the 2026-12-04 ruling above.
- **Ruled 2026-12-24 (Yue)**, verbatim: "1A". rietx holds a Rietveld phase hidden under a Pawley
  phase's lines, and warns. The options and the costs he was shown are in the 18th session's entry.

## Tasks

- [x] Fill § Practice from the survey, and add its section to
      `docs/practice.md`.
- [x] The maintainer's five decisions (0-4), each recorded as `Decided YYYY-MM-DD:`.
      Recorded 2026-11-01 above: 0 and 1 decided by the maintainer, 1's D and
      2-4 settled by Claude.
- [x] The unit dependence, **moved to WP-2311 on 2026-11-26**: synthetic
      LaB6's true cell validates at Rwp 0.164 on raw counts and 0.262 with
      pattern and σ divided by the maximum count, where Le Bail reads 0.2339
      and 0.2338. Tick this when WP-2311 closes. If it shows the dependence
      belongs to the method, decision 0 comes back to Yue. *(2026-11-26,
      WP-2311: not a unit dependence, and not the method's. The probe rescaled
      the data but left the declared background in counts, so the fit started
      from a background up to 100× above the data. The seed then emptied whole
      overlap groups, and the equal-split restraint's absolute 1e-10 floor
      locked them. Fixed by `PAWLEY_GROUP_SCALE_FLOOR_REL`; decision 0 stands.
      WP-2311 § Findings.)*
- [x] The extinction screen's Hamilton test adds `n_lines + n_free_parameters`
      (`indexing/extinction.py:1137-1141`), and Pawley's `n_free_parameters`
      already counts the intensities. Count them once, before A2 moves.
      *(2026-12-02: done by WP-2076, merged in PR #1460, as § Inherited
      2026-11-05 arranged. `hamilton_justified` now takes the scored Pawley
      fit's `n_free_parameters` alone (`indexing/extinction.py:1545-1547`),
      which counts each intensity column once through `refine._pawley_n`.)*
- [x] `compare_rivals` in Pawley (`report/layer2.py:1202` raises).
      *(2026-12-02: the refusal is gone. Both rivals refit the intensity
      block, as every Pawley stage does, so they still differ only in which
      member is free.)*
- [x] The exchangeability scan in Pawley (`optimize/identifiability.py:191`
      returns nothing). *(2026-12-02: each held candidate is projected onto
      the free columns and the whole intensity block. The block is projected
      out first through its sparse normal matrix (Frisch-Waugh), so the cost
      stays off the dense 1 668-column least squares NAC would need.
      `test_a_pawley_fit_measures_the_exchange_and_runs_its_rivals` covers
      both items.)*
- [x] Coincident reflections of two phases: restrain or flag them
      (`model/forward.py:4396-4415` builds overlap groups per phase). Test
      first, since the gap is inferred from the code. *(2026-12-02: flagged,
      not restrained. The gap was real: on LaB6 plus a cubic phase at
      a·√(3/2), nine pairs coincide, one member of each often sits on zero,
      and no code named them. Every member's esd already exceeded its pair's
      sum, so the split was honest but unnamed. `PawleyBlock.cross_groups`
      now feeds `PAWLEY_OVERLAP_UNRESOLVED`. Settled by Claude under Rule 1:
      two phases' F² share no equal-split target, so a restraint would invent
      a split.)*
- [x] Per site chosen (A2, B1, B2, C): switch, record, re-measure the numbers
      that site's tests pin, and stage the change in the release record
      (ROADMAP rule 6). B2 needs a rebuilt GUI dist.
      *(2026-11-30: C's skill half moved, with the Le Bail seed removed.
      C's manual pages, tutorials, `examples/nac_11bm.py` and README remain.)*
      *(2026-12-02: B1, B2 and C moved. Tutorial 03's file name moves with
      the rename. A2's prefit waits on Yue.)*
      *(2026-12-02, 6th session: A2's prefit moved to Pawley under the
      maintainer's ruling of 2026-12-02. Every site has now moved.)*
- [x] The rename (decision 3), in the change that makes Pawley the method,
      with old files opening through `schemas/migrate.py`, and the
      reader-output approval before merge. *(2026-12-04, 11th session: renamed to
      Pawley under Yue's ruling of that date, with a Le Bail option on
      `validate_by_pawley`. No project, history or GUI document stores these fields,
      so `migrate.py` gains no read point. A saved `IndexingResult` reads its old keys
      through a `mode="before"` validator on the schema, as `migrate.py` records for
      `RefinementResult`. The reader-output step now runs per PR (WP-2238).)*
- [x] Reopen the three tier-3 Pawley constants with the generality review
      if any site moves that a user reaches without asking for Pawley.
      *(2026-12-04: all three re-measured and kept. The floor holds; the
      overlap width and weight came back weak and wait on Yue's approval.)*
- [ ] A pseudo-symmetric cell fitted by restrained Pawley lands a distortion
      the data do not support, and nothing at warning level says so (7th
      session's entry, § Finding). Find the mechanism, then decide what
      should fire. *(2026-12-04, 8th session: the mechanism is found. The
      monoclinic description's extra intensity columns become free only
      when the cell distorts, so noise alone buys a 5-8 esd distortion and
      real misfit a larger one. Nothing new fires, under Yue's ruling of
      2026-11-16; a field carrying the refined cell's lattice-symmetry
      reading is the plan, its name and seat to Yue.)* *(2026-12-04, Yue: wait on the
      field; if built, never on `RefinementResult`. § Decisions.)*
- [x] Yue's direction of 2026-12-04: whether a range cut at the resolvability point can be
      a rule, and the overlap weight across six crystal families. *(2026-12-04, 9th
      session: no rule, since a cut costs the cell precision on every family with
      overlap; a skill paragraph says so. The weight's pull comes from the overlap rows
      alone, and the brief now offers splitting it from the ridge.)*
- [x] Yue's ruling of 2026-12-04: the skill's range-cut paragraph removed
      (`references/judging.md` § §2 rule 4), its findings kept in the 9th session's entry and
      `docs/practice.md`.
- [x] Option D: the overlap rows and the off-data ridge get their own named weights and audit
      rows, the overlap rows at 0 and the ridge at 1; `PAWLEY_OVERLAP_UNRESOLVED` still names
      an unresolved split. *(2026-12-04, 10th session: `PAWLEY_OVERLAP_LAMBDA` 0, tier 2;
      `PAWLEY_OFF_DATA_LAMBDA` 1, tier 3. An unweighted exact split is a discarded direction,
      its members' esds absent, and the flag says "has no esd".)*
- [x] D measured against main: the goldens and acceptance numbers it moves (Rule 2's test),
      the per-symmetry cell table, NAC's monoclinic description, the indexing acceptance and
      the bethanechol benchmark; goldens re-pinned with a release note.
      *(2026-12-04, 10th session: no golden moved; the cells move towards their generating
      cells; the bethanechol benchmark runs no Pawley fit. Release note
      `2022.numbers-that-move.md`.)*
- [x] Whether the pseudo-symmetric fit can be made cheaper without a pull on the cell.
      *(2026-12-04, 10th session: no exact way found. GSAS-II's 1e-4 tie is fast but changes
      the model and reports β 2.2 esd from 90°. Nothing landed.)*
- [x] Site C's three texts that still send a first fit past Pawley (#2100, § Inherited
      2026-12-08): the skill's §2 `mccusker_default` row, `PLAN_INFO`'s two
      `when_to_use` texts, and the manual's front card. Re-sync the skill's copies.
      *(2026-12-10, 13th session: all three moved; the loaded-profile case goes to
      `lab_sample_refine`, as the blind check found.)*

- [x] #1852: the sum `PAWLEY_OVERLAP_UNRESOLVED` names as the datum carries its esd
      (§ Inherited 2026-11-28). *(2026-12-12, 14th session: gᵀCg through the solve's
      covariance, quoted in the message; PR #2200.)*

- [x] A Pawley phase beside Rietveld phases: the stage that leaves the Rietveld scale alone
      crashes, and the Pawley phase reads as unseen after a Rietveld fit (WP-2392's trial).
      *(2026-12-22, 15th session: two causes in `refine._answer_significance`, both fixed;
      PR #2503.)*
- [x] A Rietveld phase wholly under a Pawley phase's lines read as present, whether or not it was
      there (probe of #2503). *(2026-12-24, 17th session: the reading is marginal over the Pawley
      intensities; PR #2606.)*
- [x] The two missing overlap-group tests of WP-2374 (`PawleyBlock.overlap_groups`, the two
      suggestion texts). *(2026-12-22, 15th session: four assertions and one hand-built
      block; each planted error now fails two tests.)*
- [x] After PR #2464 merges: `Refinement._run_stage` force-fixes only the paths the stage
      itself frees, so a column left free by an earlier Rietveld stage stays in θ as a dead
      column under Pawley and Le Bail. A lifted hold (`refine.py`, the `set_vary(self._held,
      True)` above it) can bring back structural paths the same way (read, not run). The joint
      runner fixes every free one (`joint._joint_mode_fixed`). Widen the force-fix to every
      free path, in its own change, since `n_free_parameters` and so χ²_red move on earlier
      `run_stage` fits (2.4e-4 relative on the synthetic pair). #2464 edits this block and
      keeps the caller's setting apart from the plan's, which is what makes the change safe.
      *(2026-12-25, 19th session: fixed, and the working free set keeps the rows.)*

## Acceptance

Decided per site. For each site moved: its own tests and the fast suite
green, and no ranking or class decision on the acceptance suites lost.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m pytest tests/test_acceptance_indexing.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

## References

- Pawley, G. S. (1981). *J. Appl. Cryst.* **14**, 357-361.
- Le Bail, A., Duroy, H. & Fourquet, J. L. (1988). *Mater. Res. Bull.* **23**, 447-452.
- Le Bail, A. (2005). *Powder Diffr.* **20**, 316-326, doi:10.1154/1.2135315.
- WP-0306 (Pawley mode), WP-1323 (the Le Bail stop rule), WP-1542 and
  issue #740, WP-1910, WP-1953 (large Pawley stages), WP-2011.

## Handover log

### 2027-01-01 (24th session) — one indexing acceptance row had pinned the dropped counts

The full suite on PR #2774 failed one row of 31 577, a magnetite row of the indexer. It asserted that a wrong cell drives its Le Bail background
below zero. That came mostly from the extraction this PR repairs, so the row now pins what the fits read today. No indexing answer, grade or caveat moved.

A ghostshift runner, branch `issue1552-lebail-clip` with PR #2775 merged in. Windows x86-64, `[dev]`, compiled tier on, a loaded machine.

*The row* is `test_magnetites_correct_cell_is_ranked_and_graded_above_its_rival`. Both cells fitted by the indexer's own validation plan, on the same
candidates, with this branch's tree and with #2775's alone. "Absent" is counted on the fit itself, and the line screen that the indexer reads finds 54 of 92.

| Le Bail unless named | Rwp | background, mean | 5th percentile | below zero | absent |
|---|---|---|---|---|---|
| P rival, old extraction, one pass and up to ten | 0.612 | −7.3 | −23.0 | 94 % | 0 of 163 |
| P rival, new, one pass | 0.197 | 9.8 | −2.8 | 24 % | 3 |
| P rival, new, up to ten | 0.186 | 7.8 | −8.0 | 39 % | 3 |
| P rival, Pawley | 0.174 | 13.1 | 1.8 | 2 % | 3 |
| true F cell, old, one pass and up to ten | 0.191 | 14.5 | 3.1 | 0 | 3 of 52 |
| true F cell, new, one pass | 0.205 | 18.3 | 9.3 | 0 | 16 |
| true F cell, new, up to ten | 0.183 | 14.0 | 4.0 | 0 | 1 |
| true F cell, Pawley | 0.181 | 15.2 | 6.0 | 0 | 3 |

- The reference for 7.8 is the true cell's mean of 15.2. The rival still takes about half of its background, all of it above 70° 2θ: from 75 to 125° it lies
  at −5.1 where the true cell's Pawley fit has 7.2. So a wrong cell does buy background. Before, it read 22 counts low, and now 7.
- A healthier background does not repair a count taken on the fit: 3 of 163 under either method. That is the line screen's reason, and the row pins it now.

*Nine true cells, the validation plan* (cells from a Pawley fit). `w` on its floor after one pass: corundum, zircon, fluorapatite, magnetite. After up to ten: corundum and
fluorapatite. Under Pawley none.

| Rwp | old, one pass | new, one pass | new, up to ten | Pawley |
|---|---|---|---|---|
| SRM 660c | 0.131 | 0.141 | 0.127 | 0.126 |
| NAC | 0.155 | 0.127 | 0.126 | 0.126 |
| fluorapatite | 0.139 | 0.104 | 0.098 | 0.085 |
| corundum | 0.197 | 0.184 | 0.184 | 0.154 |
| brucite | 0.172 | 0.176 | 0.170 | 0.167 |
| zincite | 0.124 | 0.111 | 0.105 | 0.105 |
| zircon | 0.229 | 0.193 | 0.149 | 0.147 |
| fluorite | 0.192 | 0.182 | 0.180 | 0.179 |
| magnetite | 0.191 | 0.205 | 0.182 | 0.181 |

So the indexer's case for Pawley is weaker than WP-2011 measured, and still stands: Pawley is nowhere worse, and it needs one pass. Nothing about the
choice is changed here, since it is an indexing call. The texts that quoted the old numbers are corrected in `indexing/workflow.py`, `screen.py`,
`schemas/indexing.py`, the indexing rulebook, the manual's indexing page, the validation matrix, WP-1043 and WP-2011.

The magnetite search itself was run on both trees too, and its two candidates agree byte for byte.

*Gates.* `tests/test_acceptance_indexing.py` whole: 45 passed. The docs, validation, audit, manual, portability, skill and three indexing test files: 2 072 passed,
1 skipped. Ruff, `vale` and the rulebook limits are clean. CI and the slow suite are dispatched on branch `stack/2026-12-31-c4aacd-18` and not read here.

*Next.* Read those two runs, then the merge named in the 23rd session.

### 2027-01-01 (23rd session) — the whole-pattern extraction is finished, with one start it loses

The change of the 22nd session now has its tests, its manual texts and its audit numbers, and the PR can be judged whole. A Le Bail
fit on 26 patterns ends within half a percent of Pawley's Rwp at the median, where it ended 8 % above. One start that worked no longer
does: 11-BM LaB₆ + cBN with both cells 1 % short. A Le Bail step stored by an older release
still draws the curve it was fitted with. Some Pawley fits of the bench are lost because the bench starts its peaks too narrow, which is not this change.

A ghostshift runner, branch `issue1552-lebail-clip`, PR #2774, kept a draft. Windows x86-64, `[dev]`, compiled tier on, a loaded machine.

*Settled by Claude, checked blind twice before this session*: the whole-pattern ratio for the extraction (the delegation of 2026-12-12
on Le Bail alone), and the signed net for R_Bragg, R_F and the Fourier amplitudes (the delegation of 2026-11-22 on what a reader receives),
both on Rule 5. The choice between the rules is Claude's. The maintainer approved merging #2774 on 2027-01-01, once the full suite passes, as relayed by
the shift's lead session. The lost start was weighed in that decision and did not stop it.

*Settled here by Claude, under the same two delegations and `tests/CLAUDE.md` § Budgets, checked blind.* The checker changed the first from a release note to what is
built, and agreed on the other two.
1. A step stored by 1.12 to 1.15 draws the intensities it holds. Alternatives: extract again and say so, or a new stored field with the old rule kept alive.
2. SRM 660c's Le Bail arm is held to 0.2 esd under a scaled λ. Alternative: tighten the stop for that test alone.
3. A negative `I_obs` has amplitude 0. Alternative: leave it out of R_F and the map, which would keep upward noise only.

*Replay, corrected.* The 22nd session said stored nodes replay the old step because they hold `lebail_tol = 0`. That is true of nodes from before
1.12 only. Since then the default 1e-7 is recorded and the rule is not. 19 Le Bail fits were written on `main` and read here.
- Every file opens, and no stored format changes.
- A node with `lebail_tol = 0` replays and cherry-picks bit for bit.
- A node with 1e-7 would be extracted by the new rule, and its curve drawn 0.2 to 15 % lower in Rwp than recorded (3 % at the median of the 16
  fits that were not lost). The blind check asked whether the step's own intensities could be drawn instead. They can: 18 of 19 then give the recorded Rwp to
  0.04 % of itself, every esd with it, and the nineteenth is a lost fit (3 %, five esds missing). So `replay` does not extract again where the schema is under 0.65
  (1.15.0 wrote 0.64) and the step had a stop. A step a development version wrote at 0.65 before this change cannot be told apart, and is extracted again.
- `cherry_pick` refits, by the new rule, and moves a by up to 0.86 esd, 0.1 at the median, and some background and width terms by up to 7 esd.

*The lost start.* `test_cells_one_per_cent_short_reach_the_right_cell` is a strict xfail that names this WP. The 22nd session's "every start tried
from 0.75 to 1.2 % short does the same" was wrong. The edge is ragged: the new rule is lost at 0.65, 0.70, 0.75, 0.85 to 1.05 and 1.25 %, and finds the
cell at 0.55, 0.60, 0.80 and 1.15 %. The old one found it at 0.65, 0.75 and 1 %, and was lost at 1.25 %. The converging run of the alternation tests is
now a broad-start neutron pattern (Co₃O₄ on D1B, widths three times too wide).

*Pinned numbers*, each beside its reference, are the 22nd session's table. What was settled since:

| Test | Reference | Before | Now |
|---|---|---|---|
| SNIP hump, background over the truth | 1 | 0.967 | 0.972 |
| the same file, no hump | 1 | 0.984 | 0.999 |
| LaB₆ cell refused by the consensus: reflections under −5σ at a, 2a, 3a | 0 at a | 23, 126, 231 | 0, 1, 0 |
| certified cell there: Le Bail Rwp (Pawley 16.39 %) | 16.39 % | 23.62 % | 16.39 % |
| SRM 660c, λ scaled: cell ratio less the scale | 0 | 5e-11 | up to 1.4e-7, 0.05 esd; bar now 0.2 esd |
| Le Bail gap at a true model | 1 | 0.79 | 1.001 |
| the same, a 0.05° zero shift | – | 0.98 | 1.14 |

The SRM row is a rounding check. A λ scaled by 1 + 1e-9 alone moves the cell by 0.05 esd, so the old bar asked for more than the fit holds.
The runaway guard's test starts with b 2 % long, which reaches the guard at five nudges of five.

*The manual.* `reference/le-bail.md` has both tables again. 130 fits, lost over three times the best Pawley Rwp: Pawley 12, one pass 18, ten passes 18,
11 of them from widths a third of the true ones. a off by over 2 esd, lost fits included: 12, 41, 25. The steer to Pawley stands as ruled on
2026-12-11. SKILL.md needed no edit: its reason, that Le Bail needs widths near the answer and stops far off while `usable` is True, is still true.
The page's claim that a measured SRM 660c pattern stalls at 6 and 9 times is cut, since its data is not on this machine and the synthetic stall is gone.

*Two nets in one file* (`model/forward.py`). An iterated share needs only the right fixed point, and a one-off ratio is read as it stands. At a peak p over a
background b the whole ratio would report the misfit times p/(p + b), so R_Bragg would fall towards 0 as the background rises. Both readers of a
negative `I_obs`, `structure_r_factors` and `solve/fourier.py`, already put |F_obs| at 0.

*The indexing extinction screen* does not use this extraction. The screen and its prefit are both Pawley (`SCREEN_MODE`), so line 347's note is
out of date and no answer of Mike's moves. `validate_by_pawley(mode="lebail")` is the one route left, on request.

*a and b of CuCr₂O₄ matched, a correction.* The six CuCr₂O₄ cells are `F d d d` and start with a = b, so a fit may name the two axes either way round.
The bench compared a with a. Frame 00 ends at a 8.5425, b 8.5367 Å by Le Bail where its best Pawley fit has 8.5426(4), 8.5368(4), and a Pawley fit from broad widths has the
same pair exchanged. Read by name, that was "15 esd off". Another session of this shift found it. Recounted from the stored rows, with the axes matched:

| a off by over 2 esd, lost fits included | Pawley | Le Bail, one pass | up to ten |
|---|---|---|---|
| this session, 130 fits, as named | 16 | 41 | 30 |
| matched | 12 | 41 | 25 |
| the 21st session, 112 fits, as named | 3 | 37 | 28 |
| matched | 2 | 37 | 27 |

- No Pawley fit that is not lost is off. At ten passes seven Le Bail fits are: SRM 660c from all five starts (2.1 esd), corundum from a zero background (2.5), and the
  calculated capillary from broad widths, whose cell ran away.
- One pass leaves frame 00 with a and b 0.0002 Å apart, 7 esd from Pawley's. Further passes separate them. So the passes help there, where the 21st session read the reverse.
- The 22nd session's "a off" rows become 9, 27, 22 and 11, 27, 13, against the best Pawley fit of any start. The second row's whole-pattern fits are an earlier draft of the step.
- That draft lost 20 of the 130 at ten passes, as the clipped rule does. The step as built loses 18: it finds CuCr₂O₄ frames 00 and 30 from broad widths, where the draft stopped
  at 79 and 86 %.

*Found, not fixed: the bench starts Pawley too narrow.* Its W is 0.001 (0.03° FWHM), or a ninth of that from sharp widths. YIG and Co₃O₄ are stepped at 0.1° and have
lines of 0.3° and more. Frame 00 is synchrotron data and is found from 0.05°. YIG and frame 00 stand at 51 and 68 % after the first stage and hardly move, before any axial stage. `RefinementResult.usable` is True on
every lost row. The other session ran 1.14.0 and `main`. 1.15.0 itself was not run:

| Pawley Rwp | `pawley_default`, 1.14.0 and `main` | with the bench's axial stage, 1.14.0 | the same, `main` `a1199a40b7` |
|---|---|---|---|
| YIG, preset widths | 49.2 %, 49.2 % | 49.1 % | 49.1 % |
| CuCr₂O₄ frame 00, preset widths | 59.3 %, 59.3 % | 59.2 % | 59.2 % |
| Co₃O₄ (D1B), sharp widths | 29.4 %, 29.4 % | 2.4 % | 29.4 % |
| Co₃O₄ (D1B), background from zero | 2.5 %, 2.6 % | 2.5 % | 32.7 % |

Started at 0.1 to 0.45° (0.05 to 0.15° for frame 00), `main` finds all four, with the axial stage and without. An axial start of 0.02 that is not scaled to the widths also
finds all four, and does nothing about the widths. This entry first blamed `324c4486e7` (WP-2012, 2026-12-26, the axial start 0.02 → 0.01) for three patterns. YIG at 4.9 % and
frame 00 at 14.0 % existed only on `main` between the releases, so nothing a user had was lost there. Co₃O₄ from sharp widths did go from 2.5 to 29.4 % at that commit.
The 21st session ran one of those trees, so its 2 lost Pawley fits of 112 do not compare with the 12 of 130 here.

*Gates.* The fast suite on `main` at `a1199a40b7` merged in, alone on the machine as far as the suite lock sees: 30 123 passed, 668 skipped, 31 xfailed, 1 failed.
The failure was the quoted R_Bragg of `guides/qpa.md`, six values that moved by 0.005 at most. The page is updated and its test passes. Ten added tests take 12 s in all,
and none joins the slow tail. The slow rows of `test_acceptance_srm660c.py` and `test_cell_runaway_safety.py` passed (36) before the code review's fixes. Lint, `vale`, the manual
build and the audit delta are clean, and `tests.reader_output` is unchanged. Not run here: the full slow suite, dispatched on the branch and linked from the PR.

*Code review* (`/code-review high --fix`). Five findings, all fixed: the stop scaled by unlifted counts, the validation record's two SRM 660c rows, the
manual's R_Bragg denominator (Σ|I_o|), the wording of `lebail_tol = 0` in three places, and a stored step that drew a line at the range's end it had no
intensity for. A test holds the last one.

*Generality* (the `generality-review` judge, on the seven changed audit rows and four rules the table cannot see).

Nothing fails and no tier changes. The full report is long, so this is its summary, and not its own text.
- All seven rows hold on their values. Three texts still read as if the old partition's numbers were current, and are corrected.
- It found that data with the background already subtracted had their stop scaled by counts the solve does not use. That is fixed: the scale
  takes the lifted counts, and nothing moves where every count is positive.
- It called the size of the lift `weak`, as rietx's own choice. Measured after: 12 seeds, no intensity moves over 0.26 esd, and one channel
  at −2 000 counts moves none by over 0.1.
- It called the zero amplitude of a negative `I_obs` `weak`. Measured after, on simulated LaB₆ of 2 000 counts over 200 at the true model:
  R_F 26 → 11 %, with 2.6 % of reflections at zero. At ten times the counts, 3.7 → 1.2 % and none.
- It asked for a test of the signed sum. `test_the_observed_intensities_are_unbiased_at_low_counts` is that: Σ I_obs over Σ I_calc 0.98 ± 0.01, where it was 1.75.
- The passes' cost on a cell, from the widths preset: SRM 660c 0.1 to 2.1 esd off Pawley's, CuCr₂O₄ frame 00 7.1 to 0.3 with its a and b matched (0.3 under the old rule).

*Next.*
1. Merging #2774 once the full suite passes, with the one lost start known.
2. The narrow start above is with another session (branch `axial-start`), which found it.
3. What the slow suite linked from PR #2774 finds. A further lost start there reopens the choice of extraction.

### 2027-01-01 (22nd session) — the extraction stops dropping the counts below the background

A Le Bail fit read its intensities too high and its background too low, because the extraction kept the noise
above the background and dropped the noise below it. It now divides the whole observed pattern by the whole calculated
one, which is what MAUD does by default. On simulated patterns the bias goes from 86 % to 2 % at low counts, and
on 26 measured and simulated patterns Le Bail now fits about as well as Pawley from most starts. One pinned start
got worse, so the branch stops at a draft PR and the rest of its test and manual texts wait for a decision.

A ghostshift runner, branch `issue1552-lebail-clip`, a draft PR. Windows x86-64, `[dev]`, compiled tier on.

*Done.* `_settle_partition` and `_newton_partition` (`model/forward.py`) solve
min Σ A_k I_k − Σ n_i log(b_i + (A·I)_i) over the whole observed counts n, with b every curve beneath the peaks. Counts or
backgrounds under zero are lifted by one constant on both sides. `lebail_tol = 0` keeps the clipped step bit for bit, since stored
nodes replay it. `structure_intensity_partition` (R_Bragg, R_F, Fourier maps) takes the signed net.

*Measured, simulated.* Six seeds, medians: strong-line intensity bias, χ²_red, the background less the truth in counts, mean over the pattern.

| Pattern (peak on background, counts) | Clipped | Signed net | Whole patterns | Pawley |
|---|---|---|---|---|
| LaB₆, 20 000 on 200 | +1.6 %, 1.03, −1.0 | +0.3 %, 1.01, −0.8 | 0.0 %, 1.01, −0.7 | −0.1 %, 1.01, −0.9 |
| LaB₆, 2 000 on 200 | +86 %, 1.53, −3.9 | +7 %, 1.04, −1.4 | +1.7 %, 1.01, −1.2 | +0.5 %, 1.02, −1.1 |
| LaB₆, 2 000 on 20 | +12 %, 1.13, −1.3 | +6 %, 1.09, −1.2 | +1.3 %, 1.07, −1.1 | +0.1 %, 1.07, −1.1 |
| crowded orthorhombic, 20 000 on 200 | +12 %, 1.52, −11.8 | +9 %, 1.41, −10.6 | +0.6 %, 0.97, −0.7 | 0.0 %, 1.02, −0.1 |

R_Bragg at the true model, 20 seeds: 8.5 → 1.5 %, 51 → 14 %, 24 → 5 %, 2.9 → 2.6 % on the same four. The signed
ΣI_obs is unbiased within two standard errors on each.

*Measured, 26 patterns* (up to ten passes). Lost is Rwp over three times the best Pawley fit's; a off is over 2 esd from its a, lost
fits included. (The a off rows name a and b as each fit did. The 23rd session matches them.)

| Starts | | Pawley | Clipped | Whole patterns |
|---|---|---|---|---|
| widths right, a third, three times, or a zero background (104 fits) | lost | 9 | 17 | 16 |
| | a off | 11 | 30 | 29 |
| | Rwp > 1.1 × Pawley's | 11 | 59 | 21 |
| | median Rwp over Pawley's | 1.000 | 1.145 | 1.006 |
| cell exact, +0.2, −0.2 and +0.3 % (104; 101 of the clipped) | lost | 9 | 12 | 9 |
| | a off | 12 | 25 | 18 |
| | Rwp > 1.1 × Pawley's | 10 | 48 | 9 |

It costs 1.0 to 1.6 times the clipped fits' time on a loaded machine.

*Why the branch stopped.* The 11-BM LaB₆ + cBN test starts its cells 1 % short and pins the fit at Rwp 13.92 %. It now ends at
54.2 %, with cBN's a at 3.600 Å where every other start gives 3.6163 Å. Both rules leave cBN 0.45 % short
when the cell stage ends. The clipped fit then widened its peaks to Y = 0.043° and slid in, and the new one stops at 0.026°. Every start tried from
0.75 to 1.2 % short does the same. From 0.5 % short to 1 % long the fit reaches 13.67 %, where the clipped one reached 13.90 %, itself lost from 1.3 % short. Pawley is lost
from 0.36 % long and above, where both Le Bail rules land. So it is one basin edge, in the table's direction reversed.

*The stall WP-2352 recorded goes.* From its Lorentzian start Le Bail now reaches 0.94 times the Gaussian start's Rwp, where it stopped at
34 times. The ruling of 2026-12-11 steers that user to Pawley on the stall's evidence, so the steer's texts
(SKILL.md §2, `reference/le-bail.md`) need new evidence or new words. They are untouched here.

*Settled by Claude under the 2026-12-12 delegation* (`docs/rulings.md`), *checked blind, same picks*: the whole patterns' ratio for the
settled partition, over the clip (GSAS-II) and the signed net (FullProf's printed formula); the fixed count unchanged; and, under the 2026-11-22
delegation for report fields, the signed net for R_Bragg. This replaces the 21st session's "it stays (Rule 5)", which rested on
GSAS-II alone. Practice is in `docs/practice.md` § Structure-free fitting.

*Tests that fail on this tree*, left as they were. Every one is a pinned number or a pinned behaviour the change moved.

| Test (reference value) | Before | Now | Side |
|---|---|---|---|
| `test_lebail_alternation`, cells 1 % short: Rwp; cBN a (3.6163 Å from every other start) | 13.92 %; 3.6164 Å | **54.2 %; 3.600 Å** | **away** |
| the same file, cells 0.36 % long: Rwp (Pawley 13.37 % at the right cell) | 13.897 % | 13.670 %, now pass 2 of 3 | towards (4 tests) |
| the same file, corundum from a third of the widths: Rwp (Pawley 13.23 %) | above the background alone's 81.6 % | 14.12 % | towards |
| `test_lebail_false_minimum`: Rwp over the Gaussian start's (1) | 34 | 0.94 | towards |
| the same file: background over the truth after one pass (1) | 0.913 | 0.984 | towards |
| `test_lebail_background_hump`: background over the truth at the hump (1) | 0.83 | 0.911 | towards |
| the same file, a SNIP window as wide as the hump: width X (0) | 0.33 | 0.00 | towards |
| `test_solve_cost`, a phase 36σ strong: Rwp against the background alone's (should be under) | over, both seeds | under, both seeds | towards |
| the same file, a cell 3 % wrong: Rwp (none, a wrong cell) | 2910 % | 677 % | no reference |
| `test_indexing_consensus`, the certified LaB₆ cell: reflections with a residual under −5σ (0) | over 40 % of 28 | 0 | towards |
| `test_suggest`: a Kα₂ weight that is already true is offered for refinement (no) | yes | no | towards |
| `test_acceptance_srm660c`, λ scaled by 1.0001: cell ratio less 1.0001 (0) | 5e-11 | 6e-8, 0.02 esd; the bar is 1e-9 | away, a rounding check |
| `test_cell_runaway_safety`, a wrong 7 Å³ cell under TRF: the cell guard fires (none) | fires | never reached, two starts | no reference |

SRM 660c's Le Bail cell passes its ±48 ppm band: 25.4 ppm over NIST's value before, 26.3 now, Pawley 24.6. One esd is 2.6 ppm.

*Gates.* The 172 test files that name Le Bail or an R index, `-m "not slow"`: 11 906 passed, 385 skipped, 6 xfailed, 22 failed. Six of
the 22 compared the settled partition with the fixed count's step in `test_lebail_cycles.py` and are rewritten (64 passed
after). The other 16 are in the table. `-m slow` on 11 of them: 54 passed, 1 xfailed, 3 failed, in the table. The report evaluations, suite alarms, Fourier, subgroups, magnetic
widths and `test_lebail_cycles.py`, every tier: 1 159 passed, 3 xfailed. Not run: the full suite, a code review, the generality review, `tests.reader_output` and the manual build.


*Next.*
1. Decide whether the lost start stops the change. If it does not, the test takes another converging start and says so.
2. Then the tests, `reference/le-bail.md`'s tables and the audit rows that quote partition numbers are measured again on the
   new rule.
3. `report/texture.py` already divided a signed net, so it needs nothing.

### 2026-12-26 (21st session) — a Le Bail fit repeats its plan until Rwp stops falling

A ghostshift runner, branch `lebail-gap-1226` on `pawley-cost-1226`. The question was why Le Bail
stops at Rwp 0.233 on 11-BM CuCr₂O₄ (OH_53) where Pawley reaches 0.139. All numbers are Windows
x86-64, `[dev]`, compiled tier on, on development data.

*Two causes.*
- *Ours: one pass.* rietx extracts only between solves, so one run of the plan is a few of another
  program's cycles. With more passes the same plan reads 23.3, 17.9, 17.9 % and a lands on
  Pawley's, from 70 ppm off. The background's start is not the cause.
- *The method's: what a partition minimises.* At Pawley's own parameters the partition reads
  15.6 %. It shares counts by the calculated ratio, which is not the least-squares solution, and
  it drops counts below the background. Rwp %, everything else held:

  | Pattern | Partition | Unclipped | χ² solve, I ≥ 0 | Pawley |
  |---|---|---|---|---|
  | OH_53 | 15.56 | 14.31 | 13.85 | 13.79 |
  | OH_00 | 15.21 | 14.45 | 14.06 | 13.97 |
  | corundum | 13.54 | 13.42 | 13.35 | 13.23 |
  | FAP | 7.57 | 7.52 | 7.50 | 7.37 |
  | 11-BM Si 640c | 6.79 | 6.61 | 6.51 | 6.52 |

  GSAS-II clips the same way (`GSASIImpsubs.py:177`), so it stays (Rule 5).

*How general* (`docs/wp/2062-probe/lebail_bench.py`). 26 patterns, up to five starts, 112 fits: cell 0.1 % long with the preset's widths,
a third of them, three times them or a zero background, and cell 0.3 % long. "Lost" is Rwp over
three times the best Pawley fit's; "a off" is over 2 esd from its a, lost fits included.

  | | Pawley | Le Bail, one pass | up to ten |
  |---|---|---|---|
  | lost | 2 | 17 | 17 |
  | a off (2, 37 and 27 with CuCr₂O₄'s a and b matched, 23rd session) | 3 | 37 | 28 |
  | Rwp > 1.1 × Pawley's | 4 | 66 | 58 |

Ten passes cost 1.8 times one at the median and 6.7 at most, and 1.2 times Pawley. Of the 17 lost
Le Bail fits 10 start from widths a third of the true ones. SRM 660c's a moved from 0.1 to 2.0 esd
(5 ppm) with the extra passes, and one CuCr₂O₄ start's from 4.7 to 10 (its a and b exchanged: 4.1 to 0.5 matched, 23rd session). The planted cells: Pawley
lands within 1 esd on the corundum and the capillary, and 9 ppm (0.3 esd) off on fluorapatite once
its 60 ppm wavelength difference is taken out. Le Bail lost the first from sharp widths and ran
the capillary's cell away from a zero background.

*Settled by Claude under the 2026-12-12 delegation (`docs/rulings.md`), checked blind.*
1. `lebail_passes` is 10, was 1. Alternatives: 1 with the manual saying so, 3, no cap.
2. A pass whose Rwp is above the background alone's ends the passes, and
   `LEBAIL_ALTERNATION_STOPPED` gives both numbers at info. The checker narrowed this: the first
   draft named a cause and advised Pawley, against "the number is enough" (Yue, 2026-12-24).
   14 such starts on 10 patterns, run on without the stop, never came below it. NAC's second pass
   took 265 s.
3. `profile_only`'s stage order stays. Widths before the cell rescues the sharp start on four
   patterns and breaks SRM 660c, Si 640c and OH_53.
4. `LEBAIL_CONVERGED_REL` stays 1e-4 as a default stop.
5. An `rxt 2` plan with no `passes` line reads 10. An `rxt 1` one, which 1.14.0 or earlier wrote, reads
   the 1 it meant. *Changed 2026-12-29 (PR #2702), settled by Claude, checked blind by Claude (same pick), under
   `gui/CLAUDE.md`: an untouched document emits no verbs.* Both read 10 before, and a Le Bail document
   nobody had edited was refused.

*Texts.* The mode table, the help and the plan descriptions say Le Bail needs a cell and widths
near the answer (Le Bail 2005, p. 318) and that Pawley comes first.
`docs/docs/reference/le-bail.md`, a new page, carries the table.

*`PhaseMicrostructure.separable`* (item 8 of the guides' findings). It copies the width trend's
verdict on the misfit a fit left over, and `derived.md` told the reader to use it on the refined
size and strain. LaB₆ with 400 Å and 1.0 × 10⁻³ planted, three seeds: size alone reads 328(1) Å;
both free read 397(3) to 400(3) Å with ρ −0.91, and the field reads `None`. The docstring, the
manual, the skill and the printed label now say what it is. Removing or redefining it waits on Yue.

*Axial divergence under `pawley_default`.* The presets stay (issue #1555, settled 2026-12-25,
WP-2369). a in ppm from the certified, planted or with-axial value, displacement freed / zero freed:

  | Pattern | With an axial stage | Without |
  |---|---|---|
  | SRM 660c | +5 / +92 | −96 / −47 |
  | planted, S/L 0.025 | −2 / −3 | −119 / −174 |
  | planted, S/L 0.010 | 0 / 0 | −23 / −33 |
  | fluorapatite, between arms | 0 / −99 | −111 / −256 |
  | magnetite, between arms | 0 / +32 | −189 / −226 |
  | corundum, between arms | 0 / −197 | 0 / −197 |

  The fit says nothing without the stage, but `Refinement.suggest` does: it puts
  `instrument.geometry.axial_sl` first on SRM 660c (ΔBIC +190) and fluorapatite (+257), and puts
  the Kα₂ weight first on corundum, whose S/L refines to 0. `pawley_default`'s description now
  points there and to a calibrated instrument. `lab_bragg_brentano` and `instrument_calibrate`
  are the presets with the stage.

*Tests.* Seven files pinned one run of the plan without saying so and now declare
`lebail_passes=1`; `test_placed_limits.py` switches the background stop off for its own count.

*Gates* (Windows x86-64, `[dev]`, three workers). The 111 files that name Le Bail, fast rows: 11
failures, each repaired and its file re-run green. Slow rows of the Le Bail, Pawley, width and
cross-backend files: 151 passed, 13 skipped, 11 xfailed. `[jax,torch]` rows skipped. Slow indexing
rows not run, since the indexer validates by Pawley. Sphinx `-E -W`, ruff, Vale, the skill caps,
the audit delta and the rulebook limits pass. `tests.reader_output` reads unchanged. The full suite
was not run. One failure is the base's: `test_tutorials.py::test_committed_notebooks_are_their_sources`,
where notebooks 02 and 02b still name atoms by index (`atoms.6`) and their scripts by label.

*Open.* The maintainer decides whether `PhaseMicrostructure.separable` is removed, redefined or
kept. The guides `cell_without_structure.md` and `size_strain.md` on `stack/2026-12-26-c4aacd-24`
speak of Le Bail and of `separable`, and want aligning with this branch when both are merged.

*Added at the merge* (`stack/2026-12-26-c4aacd-25`). Both guides and the prose of tutorial 04 are aligned.
On the guide's SRM 660c fit, from a 760 ppm too long, Le Bail's a was 0.3 ppm below Pawley's at one pass
and is 4.8 ppm above it (two esds) at ten, Rwp 8.054 and 7.981 %. The certificate is 4.156826 Å: 4.6 ppm off
then, 9.7 now. A second `generality-review` corrected the wording of eight audit rows and two help texts.
Figures the rows quote and this entry lacked, read from the bench's own output: 5 of the 112 fits
reached the cap (corundum from three starts, LaMnO₃ from two), and corundum's last gains were
1.1e-3, 1.0e-3 and 3.6e-4 of Rwp. The bench holds 18 starts
on 12 patterns that ran on past a first pass above the background, two or three passes each, none below it
afterwards. The entry above says 14 on 10, and the audit row now quotes the 18.

### 2026-12-25 (20th session) — a fit with a Pawley or Le Bail phase has the χ² `evaluate` gives (#2648)

A result is measured on one more compile, whose peak windows are sized at the answer. A Pawley
fit skipped it and reported the windows its last stage started from. A Le Bail fit had it, and
carried intensities partitioned on the older windows. `evaluate` extracts them on the answer's
windows, so the two read different χ². Both kinds of fit now extract once more there, in
`Refinement.fit`, `run_stage`, a joint fit and a series (`refine._on_answer_windows`,
`least_squares.solve_pawley_intensities`). Esds, cells and widths stay the solve's.

*Cause, measured.* Sizing the solved model's windows at the answer reproduces `evaluate` to 0.011 in
χ². The remainder is the intensities solved again there. Node counts, overlap groups and the
reflection list were the same. The gap is one channel gained or lost at a window's edge, for the
lines of **both** phases. On the issue's small pattern only the strong lines show it. On the
SrTiO₃ child with a 0.05° step it is all over the pattern. Both accounts in the issue are the one mechanism.

| pattern | mode | χ² before | χ² now | `evaluate` − fit, before | now |
|---|---|---|---|---|---|
| CeO₂ + NaCl, four width starts | Pawley beside Rietveld | 4010 | | −0.003 to −0.10 | < 1e-6 |
| CeO₂ + NaCl, two starts | Le Bail | 4500 | | +11.3, −31.5 | < 1e-4 |
| SrTiO₃ child + NaCl, six seeds | Pawley beside Rietveld | 3050 | | −3.2 to +10.3 | < 1e-6 |
| fluorapatite | Pawley | 11186.36 | 11186.27 | −0.09 | < 1e-6 |
| fluorapatite | Le Bail | 20356.3 | 20184.1 | −172 | 1e-5 |
| SRM 660c | Pawley / Le Bail | 15435.99 / 15668.07 | 15435.90 / 15667.95 | −0.09 / −0.12 | < 2e-4 |
| bigcell, 886 lines | Pawley / Le Bail | 6094.71 / 9036.4 | 6096.27 / 8978.5 | +1.56 / −57.9 | < 5e-5 |
| bigcell-120, 1568 lines | Pawley | 7220.56 | 7219.82 | −0.74 | 4e-6 |

The reference value of each row is `evaluate` at the answer, which did not move. A Rietveld-only
fit takes no new branch.

*Cost*, as a share of the whole fit's wall time (loaded PC): the extra compile and the solve take 3.6 % of a 2.0 s
fluorapatite Pawley fit, 4.2 % of a 1.2 s SRM 660c one, and 0.5 and 0.4 % of the two large cells.
Le Bail had the compile already, and its partition adds 1.1, 1.9 and 0.7 %.

*What stays.* A refit from a fit's values still lands on another χ², by 1.06 rms over 16 seeds of
the child with a Pawley phase and 1.54 with Rietveld phases alone. A window's 2 % cut falls on
another channel when a refit moves a parameter by a tenth of an esd. So the false ΔBIC of the
issue can still occur at that size, in every mode. The two would have to be measured on one set of windows.
[WP-2317](2317-a-large-cell-fits-as-fast-as-its-reflections-allow.md)'s entry of the same day does that
for the comparisons rietx makes.

*Settled by Claude* (blind `decision-check`; its picks matched the author's on all three).
1. A Pawley result is extracted on the answer's windows. Carrying the solve's intensities
   there without solving left up to 0.01. Having `evaluate` read the fit's own windows would make
   it depend on what ran before.
2. A Le Bail result is partitioned there too, under Yue's delegation of 2026-12-12. This closes the
   question WP-1542 left here: the cost it had not measured is 0.7 to 1.9 %.
3. Drawing a stored step again extracts as the fit did, so the drawn curve is the fit's. The step
   keeps the intensities its own Rwp was measured with. Writing the final ones into it would change
   what a stored field means.

*Moved pin.* `test_lebail_alternation.WORSE_KEPT_RWP` 0.139185 → 0.138969, which is what `evaluate`
read at that answer on both trees.

*Tests.* `tests/test_structure_free_answer.py`, 30 rows. Of the 29 run on the old source 22 failed.
The Rietveld rows, the cap row and the two stored-step rows passed there. Release note
`issue2648.numbers-that-move.md`.
*Gates* (Windows, `[dev]`, no jax or torch, so their rows skipped): the 194 test files the change can
reach, 11254 passed and one failed. That one, in `test_api_choices.py`, read `refine.py` while its
docstring was being edited, and the file passes on the final tree. Slow rows 231 passed, tree-wide
files 2180 passed. Three Rietveld standards are bit-identical to the old source in curve, values
and esds. The full suite did not run. Branch `pawley-chi2-1225`, no PR of its own.

### 2026-12-25 (19th session) — a Le Bail or Pawley stage no longer counts what an earlier stage left free

A Rietveld `run_stage` that freed the scale and Biso left them free for a Le Bail or Pawley stage
after it. They moved nothing and had no esd, and they were counted, so χ²_red and every esd read
slightly high. The stage now fixes every free row its mode cannot refine, as the joint runner
does. The next Rietveld stage refines them again, as before. `fit()` never had this.

*Measured* (Windows, `[dev]`; each standard's own protocol, then one stage on the cell, old tree
against new):

| pattern | mode | parameters | χ²_red | every esd | largest shift |
|---|---|---|---|---|---|
| SRM 660c | Le Bail / Pawley | 18 → 15 / 42 → 39 | −0.056 / −0.057 % | −0.028 % | 3e-8 esd |
| fluorapatite | Le Bail / Pawley | 20 → 12 / 226 → 218 | −0.14 / −0.15 % | −0.070 / −0.072 % | 0 |
| 11-BM NAC | Le Bail / Pawley | 24 → 14 / 86 → 76 | −0.046 % | −0.023 % | 2e-8 esd |

Rwp and the diagnostics are the same. No row that left the result had an esd.

*Settled by Claude* (blind `decision-check`; its picks matched the author's on all four).
1. The working free set keeps the rows, as it keeps a phase the data could not see
   (`_record_free_paths`). Dropping them, as a staged Pawley `fit()` does, left a Rietveld, Le Bail,
   Rietveld sequence on SRM 660c with 15 free rows where it had 18, and no message.
2. A history step stores that set, so drawing it again fixes the rows too. A step from release 1.14
   or earlier keeps them free, and its count is the one its fit reported. The node's own schema
   stamp tells the two apart, with the step's count of parameters for a development version's step.
3. A row that was free and that the stage's own glob names stays in the set too. It left it before.
4. `StageResult.fixed_by_mode` keeps its meaning: rows the caller set to refine.

The check found two gaps in the draft, both fixed. The count alone misread an old step holding as
many rows as the mode fixed. `result.parameter()` gave no reason for a missing row of a Pawley phase
beside Rietveld ones.

*Tests.* Five cases, three functions, all failing on the old source: `tests/test_refine_setting.py` and
`tests/test_pawley_beside_rietveld.py`. Release note `wp2062-earlier-stage.numbers-that-move.md`.

*Next.* The pseudo-symmetric cell field waits on Yue. Branch `small-fixes-b-1225`, no PR of its own.

### 2026-12-24 (18th session) — the widened hold measured on more structure types, on real data and on phases in the clear

PR #2606 changes which phases rietx calls unseen beside a Pawley phase. Its whole-plan counts came from one
simulated family. This session ran whole plans on more, on main (`c8badf043`) and on the PR (`e8f04513c`). No
behaviour changed. The plans are `mccusker_default` and `mccusker_structural`, and the phase's scale was
refined or held by the user. "Silent" below means that the phase's cell ended free and no `PHASE_UNCONSTRAINED` named it.

| what was fitted | fits a tree | main | PR |
|---|---|---|---|
| (a) 11-BM NAC by Pawley, CaF2 by Rietveld, its cell exact, ±0.05 % and ±0.1 % off | 30 | all free, 585σ, cell within 9 ppm | the same |
| (a) the same, ±0.3 % off | 8 | all free, 585σ, within 9 ppm | the same |
| (a) the same, ±1 % off (the peaks miss) | 8 | 2 held, 6 on a wrong cell at 3.6 to 9.3σ, silent | the same |
| (b) present, AlAs over Ge and Sr2MgWO6 over SrTiO3, 0 to 0.1 % off | 180 | 6 held | the same 6 |
| (b) absent, scale refined | 60 | 0 silent | 0 silent |
| (b) absent, scale held at 0.1 or 1 times a real amount | 120 | 73 silent | 7 silent |
| (c) absent, lines mostly in the clear, scale refined | 144 | 2 silent | the same 2 |
| (c) the same, scale held at 0.05 of a real amount | 72 | 1 silent | 1 silent |
| (c) the same, scale held at a real amount | 72 | 44 silent | 13 silent |

*(a)* CaF2 has most of its lines clear of NAC's, so the hold never engages. It shows that the PR leaves an ordinary
real mixture alone. It does not test the start rule.

*(b)* A present phase reads 140σ (AlAs) and 263σ (the double perovskite) where main read 216 and 443σ. Its cell comes back
within 8 ppm when the scale is refined or held right. The 6 held are AlAs 0.1 % off with its scale refined, which goes to zero before the
cell is freed, on both trees. Ten of main's silent fits look right (GoF 1.02 to 1.04): an absent double
perovskite at 33 to 42σ. On the PR they are held and named at GoF 2.8 to 3.1. No absent fit of (b) on the PR is both silent and under GoF 1.5.
The weight fraction says nothing here, since the one structural phase is always 100 %.

*(c)* Si or Al2O3 beside LaB6 and a primitive La phase beside Si, eight seeds, three plans, two with a width stage added. The same
specimens with the host fitted from its structure gave 2 of 144, 1 of 72 and 12 of 72 silent, on both trees. So beside a Pawley
phase the PR now matches a fit without one, and main did not. The refined-scale phase chases nothing on either tree. With the scale held at a
real amount every fit on the PR is visibly wrong (GoF 2.4 and over), and all but two on main, one of them silent at GoF 1.02. In the
two plots opened the absent phase had pushed the Pawley lines 1 and 5° off their peaks. Even a held phase's cell can end over 0.1 % from its start there,
moved by an earlier stage (PR 21 of 72, main 54, no Pawley phase 34).

*The harm the judge asked about.* The older start guard is off for a phase in the clear, and two things follow when its scale is
held. A stage frees it, solves, puts it back and solves again: 13.2 readings a plan against 7.7 at
0.05, and 3.1 s against 0.9 s. On the 11-BM pattern, with an absent LaB6 or Al2O3 modelled beside NAC and CaF2, a plan took 31 to 54 s against
3 to 6 s. In one of those four fits the LaB6 width ran to 7e4° once a width stage came. The phase then read 9e9σ, was not
named, and kept 20 wt%; `CELL_RUNAWAY` and `SIZE_UNUSUALLY_SMALL` fired. Since PR #2601 removed the second code, a rerun on the merged
tree gives the same numbers and only `CELL_RUNAWAY`, which names the cell and says nothing of the width. Main held and named it. That reading is false because an infinitely
broad phase is flat, so its scale and its width are one direction.

*"Its lines are covered" as the switch: tried, not taken.* It needs no new number: ask for both readings only where the phase
reads seen with the Pawley intensities held and unseen with them free. The four real fits went back to main's
results and 4 to 8 s. But it loses phases that are there. La/Ag present, scale held at 2 %, cell 0.08 to 0.1 % off: 11 of 24 end held,
against 0 on the PR and 5 on main. Scale refined, 0.04 to 0.06 % off: 7, 6 and 4 of 24. *Settled by Claude* on those counts: the PR's switch
stays, since a present phase held for good costs more than a second solve. The alternative is the covered switch.

*Also changed.* The cut under which a column reads as absorbed is named once, `statistics.COLUMN_SEPARATION_FLOOR`, and
`refine.SCALE_B_SEPARATION_FLOOR` reuses it; its audit row is tier 1. `marginal_rows` now says that the cut is the
covariance's own for a pair, and √(P/2) under it with P columns. It also says what rounding leaves: 1e-16 of a column where the lines are
distinct or coincide, and 1e-4 to 1e-3 where a pair lies 2e-7 to 1e-5 of a width apart. The `StageResult.held` row carries this entry's
counts, and the 3σ rows name a real phase wholly under Pawley lines as a failure.
[WP-2073](2073-the-qpa-record-says-what-its-fraction-rests-on.md) goes from P3 to P2: a silent wrong number, on a path few fits run.

*Second review* (independent, on `e8f04513c`). It ran 180 more fits of phases that are present, and the PR held 46 of them against main's 46. It would merge.

*Ruled 2026-12-24 (Yue)*, verbatim: "1A", on the brief "May rietx hold a phase that's hidden under a Pawley phase?". A is to
hold it and warn. B was to warn and not hold, and C to leave main as it was. The brief gave these costs. A hidden phase is held even if it is
in the sample, and a setting turns this off (`phase_support_sigma=None`). Real phases wrongly held stay at 6 of 180 in one test
and go from 4 to 6 of 24 in a harder one. Four real NAC fits with an absent phase added took 31 to 54 s against 3 to 6 s, and in one of
them a peak width ran away, which main prevents. The ruling covers the widened hold and its start rule, so the `StageResult.held` row is
now dated 2026-12-24. That is the dated approval the judge's report below asks for.

*Generality* (the `generality-review` judge's report on `e8f04513c`, unedited):

Read only; nothing run. Counts are the author's (WP-2062, 17th session). The four-column tables are folded into lines to fit 25.

**1. Reading beside a Pawley phase: `holds` as a statistic (tier 1). The hold it now triggers is Yue's row, not mine to approve. The case for is stronger.**
- Decides: a phase wholly under Pawley lines reads near 0σ, so its cell is held even if it is in the specimen. Ambiguity is kind 1 for the hold. Presence is kind 3, and the message says so ("the data cannot show whether the phase is present").
- Against: a refiner who weighed in a known phase and fixed its scale would still refine its cell; `phase_support_sigma=None` lets him. `_significance_columns` leaves out another Rietveld phase's scale for the opposite reason, so the two cases differ on purpose. Fails when the stored scale nearly fills the pattern: 7 of 24 absent La/I fits read over 3σ. The likely cause is that the projection ignores the Pawley intensities' zero limit.
- For: Frisch-Waugh-Lovell is an exact identity, tested against the full solve. The old reading called absent phases present on all 24 of those fits and gave one 15 wt%. No tuned number was added.
- Families: simulated cubic pairs plus one real pattern (11-BM NAC with CaF2), all development data. Program defaults: none given. Record: `StageResult.held`, `support_sigma`, `PHASE_UNCONSTRAINED`. Would change it: a real mixture where a covered, weighed phase is held wrongly.

**2. The cut 2·√PINV_RCOND: `holds`, tier 1, derived. The case for is stronger.**
- For: same derivation as `SCALE_B_SEPARATION_FLOOR`; the 2 comes from λmax ≈ 2, so there is no free factor. By my estimate the verdict barely depends on it: a column keeping 1e-7 of its length reads far under 3σ either side of the cut.
- Against: "the covariance's own" cut is exact only for a pair. With P columns the real cut can be √(P/2) higher, about 27 times at 1500 intensities. `refine.py` says this at the sibling; `marginal_rows` does not. The new tests cover an exactly absorbed column, not the cut's value.
- Row: the table cannot see an inline number, so no test fails, and I found no declarations list for one. Convention wants a row: both siblings (`SCALE_B_SEPARATION_FLOOR`, `RANK_RTOL`) are named constants with tier-1 rows. Name it once in `statistics.py`, let `refine.py` reuse it, add the row; tier 1 needs no dated approval. Would change it: a fit whose verdict flips when the cut moves tenfold.

**3. Start-of-stage rule (hold only when both readings say unseen): `weak`. The case for wins on these fits; its generality is not shown.**
- For: a wrong start hold is permanent for the plan; a missed one costs a second solve and is judged again at the answer. Present phases held wrongly fell from 22 to 6 of 24 and 22 to 0 of 24. Absent ones held: 45 of 48, against main's 34.
- Against: (a) the switch is "the fit has a Pawley phase", but the reason given is "its lines are covered". A phase wholly in the clear also loses WP-1523's protection against chasing noise. (b) "A low reading may mean not found yet" is not special to Pawley; the 3σ row still owes that test for ordinary fits (a minor phase started one peak width off).
- Families: one. Every whole-plan count is simulated CsCl-type La/X over its body-centred parent; the 11-BM case tested the reading, not this rule. The rare-feature clause allows one family only if the row says so, and no row does. It is a tier-3 action, so it goes to Yue.
- Cost: at 93 % and 300 % of the Pawley intensity, 14 and 16 of 32 absent La/I fits are held, against 18 and 32 without this rule and 0 on main (La/Ag: 32 of 32 at both). `_start_support`'s docstring names only the second solve, and the release note names neither.
- Would change it: whole plans on NAC/CaF2 with the cell 0.05 % off and on one non-CsCl pair, plus an absent phase in the clear.

**4. Existing rows: none is now false; two places are incomplete.**
- `StageResult.held`: says an unrefined scale is read "over the same marginal esd, both runners". It omits the free Pawley intensities, the start rule, the one family and the 93 % failure. Yue ruled its earlier widenings (instrument, joint) one by one, so this one needs his line too.
- 3σ limit (`PHASE_SUPPORT_SIGMA` and its two default rows): the stated failure, a real phase at ~1/16 000, should add "any phase wholly under Pawley lines". `PHASE_UNCONSTRAINED`, `released`, `collapsed` and the `SCALE_B` rows stay correct. `PHASE_UNCONSTRAINED.suggestion` was already unaudited and its count stays 1. Outside the table, the `PhaseQuantity.support_sigma` comment also omits the free intensities.

**Before the merge:** no code behaviour must change; on the author's counts it beats main except 6 against 4 present phases held. Required: (i) update the `StageResult.held` row as above; (ii) get Yue's dated approval of the widened hold and start rule, as one question. Should go in the same commit: the named cut with its row, and the 93 % cost in `_start_support`'s docstring and the release note. The item 3 measurements can follow if the row says "one simulated family, untested beyond it".

*Gates* (worktree `.venv`, `[dev,jax]`, win32/x86-64, 6 workers, main merged at `e2f6ed889`, PR #2601 in it). The 20 files
that touch the changed functions, the table, the documents and the names, `not slow`: 909 passed, 1 skipped. The backend matrix with the
round-robin's Pawley row and its trace-phase row (both slow): 369 passed, 168 skipped, 2 xfailed. The whole round-robin file passed (24) before #2601 was
merged, at `9a742b992`. Ruff, Vale (0 errors) and `tests.reader_output` (no change) are clean. No fast or full suite here: CI runs the fast one.

*Next*: the 15th session's list.

### 2026-12-24 (17th session) — a phase hidden under a Pawley phase's lines no longer reads as present

A fit can treat one phase by Pawley and the others from their structures. If every line of one of
those others lies under a Pawley line, the pattern cannot show whether that phase is there, because
the Pawley intensities can draw any line they cover. Since PR #2503 rietx called such a phase clearly
present, freed its cell and gave it a weight fraction, even on patterns made without it. It now reads
as unseen, its cell is held, and a warning says the data cannot show whether it is there. A phase with
lines of its own is still seen on those lines.

*Cause.* `refine._answer_significance` read the scale with the Pawley intensities held. They had
already absorbed whatever the stored scale left under their lines, so the reading was of the stored
value. It is now marginal over them: `statistics.marginal_rows` projects their columns out of the
other columns and out of the residual, and the existing readers run on what is left. A column that
keeps under 2·√`PINV_RCOND` (6.3e-8) of its length is absorbed and reads 0σ. That is where the
covariance itself stops telling two directions apart, derived as `SCALE_B_SEPARATION_FLOOR` is (the 18th
session says for which lines rounding stays under it). There is no new tuned number.

*Why the 15th session read 152σ and the probe did not.* In the 15th session's case both cells were equal and
fixed, so the hidden scale's column lay exactly in the Pawley span. The pseudo-inverse drops such a
direction, and it hands back a small esd instead of none. In that case it returns 514σ for the stored
value. The 152 itself was not reproduced. The probe's cells differed by 2e-4 to 3e-4 or were free, so
nothing was dropped. With the cells offset by 1e-6, 1e-5, 1e-4 and 1e-3 the reading is 0.46, 4.9, 48.7
and 258σ, and 3.6σ with cell and width free.

*The three candidates* (Si or a cubic alloy beside a Pawley phase, simulated, counting noise; 24 seeds
unless said):

| case | held, as #2503 | (a) marginal | (b) lower of the two |
|---|---|---|---|
| absent, all lines covered, stored at 0 to 1 | up to 86.5σ | median 0 to 0.9, 2 of 168 over 3σ, highest 3.64 | at most (a) |
| present, all lines covered, stored at 1 | 255σ | median 0, 2 of 168 over 3σ | at most (a) |
| present, lines clear | 279σ | 279σ | 279σ |
| present, a few weak clear lines, stored at 0 (6 seeds) | 1.0σ | 9.3σ | 1.0σ, so not seen |

(b) still follows the stored scale, and it calls a visible phase unseen. (c), the share of the scale's
column inside the Pawley span, runs from 0.0002 to 1 for a hidden absent phase, whose cell wanders. It
is 0.99 for a phase visible at 12.8σ, so no threshold separates the two.

*Settled by Claude* under those measurements and Rule 1: (a). A blind `decision-check` agreed. It replaces the 15th
session's item 1. The two reasons given there do not hold: the 152σ was the dropped direction, and
another Rietveld phase's scale is left out because the hold could land on a phase that is there, while
a Pawley phase is never held.

*At the package's own decision* (10 seeds, a third phase present). Stored at 0, 0.01, 0.02, 0.05, 0.3,
1, 3 or 10 times the reference, or refined, a hidden phase is held and named by
`PHASE_UNCONSTRAINED` 10 times of 10 in every row, absent or present. A present phase in the clear is
seen 10 of 10 at 130 to 280σ. An absent one in the clear is held in every row bar one refined fit at
3.39σ. The weight fraction of a hidden phase whose scale is not refined still follows the scale handed in
(15 wt% at 0.02), as for any unseen phase, and the warning now stands beside it. On the 11-BM NAC pattern, CaF2
beside Pawley NAC reads 586σ over 2-24° and 646σ over 2-50°. Given a wrong cell, it reads 0 and is held.

*What is left.* La/I in the CsCl arrangement under a body-centred Pawley phase, absent and stored at 1, where it
carries 93 % of the Pawley phase's intensity: 7 of 24 fits still read over 3σ (highest 14), and 4 of 24
with the scale refined (highest 102, the Pawley phase having walked off). At 0.3 or less, none of 24. The old
reading was wrong on all 24. Through whole plans with the scale held, 14 of 32 are held at 93 % and 16 of 32
with three times that stored, more than the pattern holds, so the Pawley intensities stop at zero. The old
reading held none of either. (At `ba821f1aa` these were 18 and 32: the start hold below costs this.) For La/Ag, less like its parent, all 32 are held at both.

*The start of each later stage* (found by an independent review of this PR at `ba821f1aa`). A stage held a phase at its
start when the previous answer read it under 3σ. The new reading sees a mostly covered phase only on its weak
clear lines. While its cell is 0.05 % off they miss their peaks, so the phase read low, its cell was held, and no
later stage could find it. Beside a Pawley phase the start hold now takes the larger of the stage-start screen and the
previous answer (`_start_support`), so it holds a phase only when both call it unseen. The answer still
judges by the new reading alone. `mccusker_default`, La/Ag over its Pawley parent:

| fits held at the end | main | `ba821f1aa` | now |
|---|---|---|---|
| present, cell 0.04 to 0.06 % off, scale refined (24) | 4 | 22 | 6 |
| present, cell 0.08 to 0.1 % off, scale held at 2 % of the true one (24) | 5 | 22 | 0 |
| absent, scale refined, La/I, La/Pd and La/Cu (48) | 34 | 47 | 45 |
| absent, scale refined, La/Ag (16) | not run | not run | 16 |
| absent, scale held at 0 to 3 times the reference, La/Ag (160) | not run | not run | 160 |

*The six.* Each one's scale refined to under 3σ while the cell was off, so the screen holds it too. Main
holds four of them for the same reason and freed the other two because its reading rose to 4.0 and 5.7σ at the last answer.
Freeing the cell of a phase with no intensity is the flat direction the hold exists for, so this stays. The
review's own patch dropped the previous reading only where the stage refines the scale. It leaves the
second row as it was, so it was widened. The price is a second solve in each stage for an absent phase. A series of eight
patterns, the phase growing in, fading out or never there (two seeds), read it at 3.8σ and over wherever it was present and at
3.0σ or under elsewhere.

*Siblings.* The refined scale's reading had the older, weaker form (up to 320σ on a hidden phase)
and is fixed by the same call. Clean, read in the code: esds, `HIGH_CORRELATION`, `FLAT_DIRECTION`,
discarded directions and the QPA esds take the covariance with the intensities in it; a series
copies each pattern's reading; a joint fit refuses a Pawley phase beside Rietveld ones. Left, still
read with the intensities held: the stage-start screen, which only chooses what to hold before
the solve (above); `soft_modes`; the background and roughness absorption tables; and the scale-B separation
test. For the last, a phase over 26-48° beside Pawley lines refined to a scale of 0.0004(8274) and B
of −4.6(15671) with no hold. The same fit with both phases from structures did the same, so the
gap is not Pawley's. `FLAT_DIRECTION` fired on both.

*Rank and size.* With reflections that merge exactly, a restraint row for a line off the data, and a tetragonal
cell within 1e-10 to 1e-5 of cubic, the share of the scale's column that is left equals an SVD's to 4 decimals and
nothing is amplified. The full matrix's pseudo-inverse still returns its false esd when the cells coincide. On 1500
intensities over 48 000 points the projection now takes 90 MB beside the 582 MB Jacobian; copying the block took
629 MB. It costs a few seconds there, most of it the normal matrix and its eigensolve, and that stays.

*Filed in [WP-2073](2073-the-qpa-record-says-what-its-fraction-rests-on.md)*: a scale no stage refines keeps
its weight fraction whatever the reading, and the same absorption happens under another Rietveld phase, in 1.14.0 too.

*Fits with no Pawley phase are unchanged.* Fifteen test files (750 tests) were run on main's source and on
this branch with every result and every significance reading hashed: 1096 distinct records, equal in
both.

*Tests.* In `tests/test_pawley_beside_rietveld.py`, the test that pinned the old reading (257σ) and the old
message's test are replaced by tests of the hidden phase (absent and present), of weak clear lines
against the full-matrix solution, and of a failed eigensolve; two in `tests/test_covariance_scaling.py`.
On main's source eight of those cases fail.
Three more cover the start hold: a present phase off its cell and an absent one, each through a whole plan, and the
rule itself. On `ba821f1aa` the present cases and the rule's test fail. `/code-review high` found one fault, fixed: a failed
eigensolve in the projection would have lost a finished fit.

*Gates* (worktree `.venv`, `[dev,jax]`, win32/x86-64, 6 workers, `not slow`, main merged at `c8badf043`). The 17
files that touch the changed functions, the documents and the names: 816 passed, 1 skipped. The round-robin's
Pawley row (slow): 1 passed. The hash comparison above was repeated on this tree, equal again. The backend matrix ran before
the review's changes: 367 passed, 168 skipped (118 for want of torch, 50 by design). Ruff, Vale (0 errors) and
`tests.reader_output` (no change) are clean. The added tests take 12 s in that run, none in the slow tail. No fast or
full suite here: CI runs the fast one. *Generality*: the judge ran after this session, and the 18th session's entry
carries its report.
CI on `ba821f1aa` failed one test these files missed: the built `reference/refinement` page was 14 characters over its
50 000 cap. The section is cut, and `tests/test_manual.py` joins the gates for a change to a manual page.

*Next*: the 15th session's list.

### 2026-12-23 (16th session) — the empty-phase refusal names the route for a bare cell

A user fitting a cell with no structure met `phase 'bare' has no atoms` and no way on. The message now
adds: "For a Pawley or Le Bail fit of a cell with no structure,
rietx.schemas.structure.lebail_scaffold(space_group, (a, b, c, alpha, beta, gamma)) builds the
Structure: it holds one placeholder atom, which those fits keep fixed" (PR #2558, ghostshift runner).
A test runs the route the message names.

*Settled by Claude under Rule 4 (a refusal names the fix)*, a clear call in the blind check. The
alternatives were a shorter text with the bare name, which nothing exports at the top level, and no
change. Issue #1451 stays open for the export.

*Next*: unchanged from the 15th session.

### 2026-12-22 (15th session) — a stage may refine a Pawley phase and leave the Rietveld phases beside it alone

A fit can treat one phase by Pawley and the others from their structures. If a stage refined
only the Pawley phase's cell and width, the fit crashed after it had finished solving. If both
phases had been fitted from their structures first, it did not crash. It then reported the
Pawley phase as invisible, held its cell, and advised taking the phase out, however plain its
lines were. Both now fit. On the 11-BM Na2Ca3Al2F14 pattern where the second fault was first
seen, CaF2's cell refines to 5.46458(6) Å and Rwp falls from 0.0844 to 0.0777. No fit that ran
before changed.

*Two causes, one function.* `refine._answer_significance` reads how many esds each phase's scale
is from zero at a stage's answer.
1. The crash. Where a stage does not refine a Rietveld phase's scale (WP-2320), or must free a
   held column to measure it, the function rebuilds the Jacobian. It built it at `table.x0()`,
   which leaves out the Pawley intensities that follow the table's columns, so
   `PawleyBlock.expand` raised `IndexError`. It now appends `model.pawley_x0()`, which the solve
   has set to its answer.
2. The false 0σ. `_run_stage` force-fixes only the paths the stage newly frees. So the
   `phases.i.scale` an earlier Rietveld fit freed stays in θ as a column with no gradient, and
   the function read it as 0σ. It now reads only a phase whose own mode is `rietveld`.
   This is the trial's symptom, reproduced on the synthetic pair and on the trial's own data.

*Siblings.* Every site that calls `table.x0()` was read, and every read-only verb was run on both
kinds of mixed fit. Fixed: `staged.stephens_clamp_share` weighed a mixed fit's Pawley phase by
its placeholder atoms' |F|², and now by its own intensities. Clean: `joint.py` refuses a Pawley
phase beside Rietveld ones and returns early when every phase is Pawley; `_probe_state`
(suggest), `identifiability`, `joint`'s form tests and `gui/background.py` already append the
block; `report._reading_models` uses the solve's own model; `split_site_tests` refuses. Left: the
dead column itself, a task above.

*Measured* (worktree `.venv`, `[dev]`, darwin/arm64). Si beside Pawley LaB6 reads 279.22σ with its
scale held at 0.01, 0.5, 1 or 2 times the true value, and 279.22σ with the scale refined. jax and
torch give the same number to 1e-11. On `156d1d46a` and on this branch, 282 fits in 13 test
files, 10 of them mixed and 27 Pawley, dump to the same bytes (statistics, parameters, curves,
diagnostics). So do the eight standards of `rietx compare`. The dead column makes
`n_free_parameters` 29 against 28 and χ²_red 2.4e-4 higher (relative); the cell does not move.

*Tests.* Five (six cases) in `tests/test_pawley_beside_rietveld.py` and one in
`tests/test_pawley.py`, with assertions added to three others. On main's source all six cases
and the Stephens assertion fail. Evaluating at the flat start intensities fails one (275.3σ against 257.0σ), dropping the mode test
fails one, and restoring the old message fails one. WP-2374's two planted errors each fail two.
The Pawley, significance, held-phase, Stephens, joint, Le Bail and QPA round-robin files, slow rows included: 616 passed. Fast suite through `serial.py` on this branch before main was merged in: 19506 passed, 590 skipped, 31 xfailed (seven added cases, none skipped). The added tests take 3 s together in that run, none in the slow tail. Main (`bd170509d`) was merged in afterwards without a conflict, and CI runs the fast suite on that tree. No full suite, since
no earlier fit moves.

*Settled by Claude* (blind `decision-check`; its picks matched the author's on both).
1. The reading leaves the Pawley intensities' columns out of its step and its esd. Grounds:
   `_significance_columns` already leaves out a column that only says how intensity splits, and
   the refined-scale reading of a mixed fit is taken the same way. Checker: clear call.
   Alternatives: intensities in the step alone, or in both. With no overlap all three agree. With
   every line overlapped, the step puts the scale at up to 71 times the truth, and the fully
   marginal reading is 152σ where the refined fit reads 278σ. The price is that under complete
   overlap the reading follows the scale handed in: 2.6σ for a scale stored at 1 % of the true
   one. The checker and the code review both found that `PHASE_UNCONSTRAINED` then said the
   opposite. With a Pawley phase in the fit it now says the intensities were held.
2. The dead column stays for now. Grounds: fixing it moves χ²_red on Le Bail and Pawley fits that
   ran before, and PR #2464 is rewriting that block. Checker: clear against a fix for mixed fits
   alone, a strong lean against the general fix in this change.

*Code review* (`/code-review high --fix`): one finding, the message above, applied.
*Reader output*: `tests.reader_output` reports no change; the one new sentence is in item 1.
*Generality*: not dispatched. `_audit.py` is untouched and nothing here is a heuristic.

*Merges.* PR #2397 (`d31acb248`) merges over this branch. PR #2464 (`c6c4942bd`) merges over this
branch's own commits, and the Pawley, mixed-fit and Stephens tests pass there (156). It conflicts
with main since main's multi-bank merge: eight hunks in `joint.py`, `refine.py` and
`tests/test_tof_axis.py`. The same eight appear with this branch, so it adds none.

*Next.* The dead-column task once #2464 merges. The rest of WP-2062 is unchanged: the
pseudo-symmetric cell field waits on Yue.

PR: #2503.

### 2026-12-12 (14th session) — #1852: an overlap group's summed intensity carries its esd

When a Pawley fit cannot split overlapping reflections, the diagnostic tells the caller to use
the group's summed intensity as the datum. Until now nothing the fit returned gave that sum's
esd. The members' intensities are strongly negatively correlated, so the only esd a caller
could build, the members' esds added in quadrature, overstated it 2.2× to 34× (median 5.8×)
over 26 overlapped pairs of the reporter's kind of pattern. The message now quotes the sum
with its esd, taken through the covariance the solve already formed, for example "Their summed
intensity, 834.1 ± 4.5, is determined". On an exact overlap, where each member has no esd at
all, the quoted esd matches the esd of the same sum refined as one merged intensity to 5e-4.
No new public field or type was added; the number reaches a reader only as message text.

*Done.* `4553e50e6`: the reproduction, red on that commit. `edc840fb1`: the solve keeps each
reported group's gᵀCg (`least_squares._group_sum_stderr`, the single and the joint path) on the
internal `PawleyBlock.group_sum_stderr`, with `statistics.estimable` (WP-2230) deciding whether
the data determine the sum; the own/cross group merge moves from the diagnostic to
`PawleyBlock.overlap_groups()`, the one order both readers share. `49ae99f31`: review fixes (a
non-positive gᵀCg is absent, never clamped to 0; the value printed to its esd's last digit,
`refine._value_pm_esd`, since `.4g` rounds a strong group's value past its own esd). Then the
help entry's two sentences and the blind reader check's wording.

*Measured* (worktree `.venv`, `[dev]`, darwin/arm64). The reporter's case re-run on `eb3fca424`
(`P m m m`, a = 5.000, b = 5.003, c = 3.9 Å, CW neutrons at 1.54 Å, peak 2·10⁴ counts, seed
1852, 10-90° in the test): 14 groups flagged, (0 1 2)/(1 0 2) at I = 749.2 and 84.9, member
esds 80.6 and 80.5, ρ = −0.998, sum's esd 4.53, quadrature 113.9 (25×). The reporter's own run
had ρ = −0.919, 2.98 against 10.29. Every one of the 26 groups had an estimable sum. Exact
overlap (Cu-LaB6 (2 2 1)/(3 0 0) left unmerged): 1.9334 against the merged column's 1.9325. A
two-pattern joint fit of the same data gives 4.532 per pattern. Fast suite through `serial.py` on the branch merged with `origin/main` (`6fc170c6e`): 17839 passed, 536 skipped, 31 xfailed. Four tests added, all in `tests/test_pawley.py`, none skipped, 0.44 s together in that run's junit. Main moved under the branch, so the count is the merged tree's; the branch alone, with three of the four tests, ran 17837 passed, 536 skipped, 31 xfailed. No full suite: no fitted value moves.

*Settled by Claude* (blind `decision-check`, given the evidence and options without the pick;
its picks matched the author's on both calls).
1. Where the sum's esd travels: in the message, with the esd computed on the internal block.
   Grounds: Rule 4 ("the statistic travels with any verdict"), the 2026-11-22 delegation of
   diagnostic text, and the runner brief's "no new public type". Checker: clear call.
   `Diagnostic.value` stays unset, because it is the thresholded headline (the worst relative
   esd), not the sum's esd. Alternatives: a typed overlap-group row on the result, the
   intensity correlation block as a result field, a `sum_esd(indices)` helper, or the groups
   stored beside `ReflectionState.merged_groups` (a stored-format change). None was built.
2. A sum the data do not determine: the message says the data do not determine it either,
   and the suggestion is "Use neither the individual values nor their sum as a datum."
   Grounds: the confident-wrong-singleton invariant. Checker: clear call. Alternative: keep
   "Use the group's summed intensity" for that group. No fit has reached this branch yet; a
   hand-built block tests its text.

*Code review* (`/code-review high`, without `--fix`, since the suite was running in this tree).
Eight findings. Applied: the clamp, the "either" wording, the help entry's condition, the value
rounding, and the test's choice of covariance solve. Declined: (a) carrying the sum's esd on the
result or the history record, which is alternative 1 above. *Corrected 2026-12-24 (WP-2004):* the
result half was never his. A result field is settled in its PR with a blind check (his ruling of
2026-11-22), and it landed as `RefinementResult.overlap_groups` when the diagnostic was removed.
The history record is a stored format, so that half is his; (b) the skill row, which the review misread (its column lists what not to do, and "use an individual
intensity" belongs there); (c) a stale `PawleyBlock.stderr` after a later solve whose
covariance fails, which is older than this change and shared by both fields.

*Reader check* (fresh Sonnet agent, the diff without the author's reading). Every changed text
belongs. Adopted: the no-esd branch's wording, and the help's first new sentence folded into
"Take the sum's esd from the message". Declined: raising the no-esd branch to warning, since a
level is the code's and the branch is unreached.

*Not generalised.* `reflection_table()` rows and the history record still carry only each
member's esd for an unmerged overlap group, so a caller reading those instead of the message
meets the old problem; closing it needs a new field (alternative 1). The worst member's relative
esd prints as large as 41153619478604 % when a member's intensity sits near zero (seen on the
reporter's pattern); a readability defect in the same sentence, left as found.

*Generality.* Not dispatched: `_audit.py` is untouched, `tests.audit_delta` lists no row, and no
threshold or heuristic was added (`estimable` is WP-2230's existing test).

*Next.* Nothing owed by this session. If a caller needs the sum's esd from a stored fit or the
reflection table, the structured shape (alternative 1) goes to Yue with this entry's numbers.
The rest of WP-2062 is unchanged: the pseudo-symmetric cell field waits on Yue.

PR: #2200.

### 2026-12-10 (13th session) — site C's last three texts send a known structure's first fit to Pawley

An agent that loads the skill, reads `rx.PLAN_INFO` or opens the manual's front page is no
longer told that a known structure's first fit is the profile-only McCusker plan. All three now
say to fit the profile by Pawley first and hold it, as the skill's rule 4 and the manual's first
fit already did. The skill's body is 10 bytes smaller. The comment on #2100 had promised that
the plan would also be "for after a loaded instrument profile". The blind check found that this
would send a calibrated user to the wrong plan, because `lab_sample_refine` is the plan for that
case. So that clause was dropped.

*Done.* `cc610cf2c`: the skill's §2 row for `mccusker_default` reads "after a held Pawley
profile (rule 4), and to reset a fit gone wrong", paid for by three words of the Pawley
paragraph ("without one", which repeated the sentence before); both copies re-synced.
`f9665ff14`: `PLAN_INFO["mccusker_default"].when_to_use` says a Pawley fit of the same data sets
the profile, `Refinement.hold` keeps it, or the plan frees the widths and zero shift again, and
a calibrated instrument goes to `lab_sample_refine`; the reset sentence stays.
`mccusker_structural`'s second sentence is "Set and hold the profile first, as for
`mccusker_default`." `4950619a0`: the front card says "Start with a Pawley fit of a standard".
WP-2341 § Inherited gains a note: its task C4 rewrites the `Refinement.hold` sentence when
`hold` retires.

*Measured* (worktree `.venv`, `[dev]`, darwin/arm64). Fast suite through `serial.py`: 17594 passed, 497 skipped, 31 xfailed; the session adds no test.
ruff, `ruff format --check examples/tutorials`, `write_bodies`, tutorials `--prose`, Vale
(`--minAlertLevel=warning`), skill_caps (`SKILL.md` 16 997 → 16 987 B, budget 17 000),
skill_surface, audit_delta, code_references `--delta`, rulebook_limits and `reader_output
--cap` exit 0. `tests.reader_output`: unchanged against the merge-base `bf3f21d2d`, exit 0. No
full suite: nothing here moves a measured number.

*Code review* (`/code-review high`, without `--fix`, since the suite was running in this tree).
Six findings, none applied; the status-line one was already fixed. Two are out of this task's
scope and go to *Next*: the manual's minimal call (`start/first-fit.md` § The minimal call) is
`rx.refine` with no Pawley fit, and `examples/nac_11bm.py` runs Pawley, then `mccusker_default`
with no hold, so the walkthrough refits the profile. Declined: `pawley_default`'s text (Settled
4); `lab_bragg_brentano`'s "free the zero shift alone", which still holds of the two plans;
the reset sentence, whose held entries `HOLD_BLOCKED_PLAN` already names.

*Settled by Claude* (a `decision-check` agent judged the four calls from the evidence and the
options. It was not fully blind, because the edits were already in the worktree when it read
it).
1. The loaded-profile case points to `lab_sample_refine`, and the `mccusker_default` texts say
   Pawley only. The checker's reason was a fact the first draft missed. With a loaded
   calibration, `mccusker_default` frees no size or strain term, and unheld it refits the
   calibration's widths. So the author adopted its pick under `docs/rulings.md` step 3. The
   loaded-profile wording was Claude's, in the #2100 comment, not a ruling of Yue's.
   Alternative: keep the comment's wording.
2. The `PLAN_INFO` text names `Refinement.hold` and says what happens without it. Grounds:
   without it an agent runs Pawley and the plan frees the widths again, which is #2100's
   failure; rule 4 of the skill names the same call. Alternative: no verb, a shorter text.
3. `mccusker_structural` refers to `mccusker_default` instead of repeating it (checker: clear).
4. Not generalised: `pawley_default`'s text, which sends no fit past Pawley, and the GUI vitest
   fixture's invented `when_to_use` (`gui/src/App.test.ts:204`), which no reader sees and which
   would stale the committed dist. The checker picked the same.

*Generality.* Not dispatched: `_audit.py` is untouched, `tests.audit_delta` lists no row, and the
session added no heuristic. The row and the help texts point at rule 4's existing order.

*Next.* Nothing owed by this session. Two texts the review found are a candidate task, not
taken here because the brief held this session to #2100's three: the manual's minimal call, and
whether the NAC walkthrough should hold its Pawley profile. The second moves the printed numbers
`first-fit.md` quotes, so it needs a re-run and a re-pin. The rest of WP-2062 is unchanged: the
pseudo-symmetric cell field waits on Yue (the 8th session's ruling: "wait on the
lattice-symmetry field"). Reopen a one-preset Pawley-then-Rietveld plan only if an agent that has read the corrected §2
still starts at `mccusker_default` (§ Inherited 2026-12-08).

PR: #2160.

### 2026-12-05 (12th session) — the cell check is labelled Pawley validation, and tutorial 03's old address redirects

Yue ruled on the shift brief of 2026-12-05 (§ Decisions, verbatim). A user now sees one name
for the indexer's cell check: "Pawley validation" in the GUI's search controls, the help
entry, `rietx index --help`, the failure message and the manual. A link to the manual section's
old anchor still lands on it. A reader following an old link to tutorial 03 in `dev/`, or in
`stable/` after the next release, reaches the renamed tutorial. `index_pattern` gets no Le Bail
option. Item 5 of the same reply is recorded in WP-1993 in this PR as bookkeeping: A2 is
accepted, so N-W3 splits into N-W3a (Mike's PR #1871) and N-W3b.

*Done.* `fdf6cd954`: the step's three spellings ("whole-profile validation", "the
whole-profile test", "the whole-pattern validation") become "Pawley validation" in
`help.py`, `gui/src/lib/controls.ts`, `cli.py`, the manual's indexing, extinction, evidence and
CLI pages, the `INDEX_VALIDATION_FAILED` message and the docstrings; the GUI dist is rebuilt
(7 bytes shorter per bundle). The manual heading is "The Pawley validation", with
`(the-whole-profile-test)=` above it, so the built page carries both ids. `f44239ea9`:
`docs_versions.RENAMED` and its two tests; `assemble` writes a stub inside each hosted tree
that holds the new page and lacks the old one. `707f388d3`: the two rulings. `91a0be7d6`:
WP-1993's ruling, one Context paragraph. `git merge-tree` of this branch with #1871's head
is clean. `16ccba975`: the code-review fixes below.

*Measured* (worktree `.venv`, `[dev]`, darwin/arm64). Fast suite through `serial.py`: 16851 passed, 480 skipped, 31 xfailed. The session adds 2 tests, costing 0.01 s and 0.00 s on that run. vitest 1176 passed in 77
files; svelte-check 0 errors and 0 warnings over 519 files (node v24.22.1). sphinx `-W` exit 0.
`test_manual.py`, `test_gui_manual.py`, `test_manual_api.py`: 94 passed. ruff, `ruff format
--check examples/tutorials`, skill_caps, skill_surface, audit_delta, code_references
`--delta`, rulebook_limits and release_notes `--check` exit 0. Vale: 0 errors; no warning on a
line this branch wrote. `tests.reader_output`: unchanged against the merge-base, exit 0. No
full suite: nothing here moves a measured number.

*Code review* (`/code-review high --fix`, applied in `16ccba975`). Applied: the agent skill's
indexing reference (and its two copies) and the manual page's opening sentence still said the
old name; the renamed-page test now reads committed pages only, so a stale build folder cannot
fail it. Declined: renaming the outcome chips (Settled 1).

*Settled by Claude* (a fresh Opus subagent checked each blind, given the evidence and not the
pick; it chose the same on all three).
1. The rename covers the step's three names and stops there, under the ruling's text and
   `docs/rulings.md` § Triggers (widening a ruling goes to Yue). The outcome chips "not
   checked by a whole-pattern fit" and "whole-pattern check failed", and the Candidates
   panel's two matching lines, keep their plain wording, which is true of both modes.
   Alternative: rename them to "Pawley fit" and "Pawley check", which would be Yue's call.
2. The manual heading is renamed and the old id is kept by an explicit target, under
   convention (`result.md`, `magnetic.md` and the Theory chapters use them). Tutorial 03's
   link keeps the old anchor, since `stable/` (1.13) has no new id yet. Alternatives: keep
   the heading; or a `MOVED_ANCHORS` row, which serves only the old-tree address.
3. The redirect is a `RENAMED` table beside `RETIRED`, not a `RETIRED` row as the brief
   said: main already holds the `RETIRED` row (PR #2030), `RETIRED` stubs land at the site
   root, and its test admits only old-tree pages. Grounds: Rule 5 *Convention*, since every
   stub is already written by `assemble` through `redirect_page`. Alternatives: the
   sphinx-reredirects extension, a new dependency; a `conf.py` hook, a second writer.

*Generality.* Not dispatched: `_audit.py` is untouched, `tests.audit_delta` lists no row, and
the session added no heuristic (a label, a redirect table, two records).

*Gotchas.* No manual screenshot shows the indexing search controls (`make_screenshots.py`'s
`SHOTS` has none), so none was regenerated.

*Next.* Nothing owed by this session. The rest of WP-2062 is unchanged: the pseudo-symmetric
cell field waits on Yue (the 8th session's ruling: "wait on the lattice-symmetry field").

PR: #2035.

### 2026-12-05 (11th session) — decision 3: the cell check's names are Pawley, and Le Bail stays on request

Yue ruled decision 3 on 2026-12-04: the indexer's cell-check names say Pawley, and Le Bail
stays available. The check's record, its candidate field, its two evidence fields and its
function now carry Pawley names. Each old name raises an error that names the new one, and
a result saved under the old names still loads. A caller who wants the check run as Le Bail
passes `mode="lebail"` to the function, and the record says which fit ran. `index_pattern`
still always runs Pawley and gains no argument. Tutorial 03 is renamed to match.

*Done.* `PawleyValidation`, `CellCandidate.pawley`, `CandidateEvidence.pawley_status` and
`.pawley_rwp`, `rietx.indexing.validate_by_pawley`. The old names answer through
`rietx._TOP_LEVEL_HINTS`, a module `__getattr__` in `rietx.indexing`, and
`_nearmiss.RENAMED_WORDS` (a `"lebail": "pawley"` entry beside #1838's histogram ones; main
was merged in and the three conflicts keep both sides). A `mode="before"` validator on
`CellCandidate` and `CandidateEvidence` reads each old key under its new name. An explicit
new-name value wins over a leftover old key, as in #1838's `results._fold_renamed` and
`RefinementResult._migrate_v1_2_n_background_peaks`; the first draft refused such a record,
and the merge of main aligned it. `validate_by_pawley(mode=)` takes `ValidationMode`
(`Literal["lebail", "pawley"]`, shared with `PawleyValidation.mode`) and refuses anything else
before any work through `check_choice`. `PawleyValidation.mode` keeps its stored default
`"lebail"`. Schema note under 0.63 (no bump: 0.63 is this cycle's number, v1.13.0 shipped
0.62). Release note `wp2062-names.code-to-check.md`; the two WP-2329 notes now name the new
class. Manual, skill references (copies re-synced), root CLAUDE.md's telemetry example, the
GUI's candidate wire (dist rebuilt). Tutorial 03 is `03_peaks_indexing_pawley`; RETIRED's
old-tree row points at it. Two tests: the Le Bail option and its refusal, and every old name
with the old-key load.

*Not done, on purpose.* The label: help.py and `controls.ts` already read "Whole-profile
validation" since WP-2011 (7954836ce), which is true of both fits, so no "Le Bail validation"
label was left to rename. No redirect for the new tree's own tutorial URL
(`/docs/stable/start/tutorials/03_peaks_indexing_lebail.html` 404s once 1.14 is stable):
`RETIRED` covers only the retired old tree, no file in the repository links the new-tree URL,
and the released trees keep their copy. `from rietx.indexing import validate_by_lebail` gets
Python's generic `ImportError`, as `from rietx import agent` does under the
`_TOP_LEVEL_HINTS` precedent; attribute access gets the pointer.

*Measured* (worktree `.venv`, `[dev]`, darwin/arm64, a machine shared with other runners).
Fast suite before the merge of main: 16777 passed, 480 skipped, 31 xfailed, 1 failed (the
manual page `reference/indexing`'s twin at 50095 characters against its 50000 cap; the page
was trimmed in `42d833be9` and that test then passed). The session adds 2 tests; the third
row `tests.added_test_times` lists is a renamed test. Added tests' cost on that run: 0.21 s
and 0.00 s. vitest 1176 passed in 77 files; svelte-check 0 errors and 0 warnings over 519
files; sphinx `-W` exit 0; ruff, `ruff format --check examples/tutorials`, skill_caps,
skill_surface, audit_delta, code_references `--delta`, rulebook_limits, release_notes
`--check` and reader_output `--cap` all exit 0; Vale 0 errors (its warnings on the changed
pages sit on lines this branch did not write). `tests.reader_output`: unchanged against the
merge-base. After the merge of main: the near-miss, schema and parameter-surface files, 484
passed. Full suite through `serial.py` on the tree with main merged at `5dcead317`: 17782 passed,
491 skipped, 49 xfailed, 1 xpassed, 1 failed, 2861 s, under load averages of 45-66 from
parallel runners. The failure, `test_indexing_unit_share.py::test_1374_cases_monoclinic_all_systems_finds_the_cell`,
is a CPU-budgeted search run with `validate=False`, so it never reaches the renamed check.
It passed alone at load 3 (33 s). `tests/test_acceptance_indexing.py` inside that run: 43
passed, 2 skipped. Tutorial 03's tests after its re-execution: 6 passed.

*Code review* (`/code-review high --fix`, applied in `c0ef2e202` and `a11ef7ce4`). Applied:
the old-key read is per field, so a record carrying one old and one new evidence key loads
both rather than losing one; the signature's `mode` is typed `ValidationMode`, so it no
longer offers `"rietveld"`, which the call refuses; stale docstrings; the Svelte comment now
cites `PawleyValidation.mode`; the near-miss comment says which `lebail` names were renamed.
Declined: narrowing `RENAMED_WORDS` to the renamed names alone, because a word-level table is the
shape of #1838 and the hint only ever appends a suggestion.

*Settled by Claude* (a fresh Opus subagent checked each blind, given the evidence and not the
pick; it agreed on six of seven and the seventh follows its pick).
1. The label stays "Whole-profile validation", under the stale-premise check: WP-2011 had
   already taken "Le Bail" out of it, and the words are true of both modes. Alternative:
   "Pawley validation", wrong for a `mode="lebail"` run.
2. Old keys load through a `mode="before"` validator on each schema, under convention
   (`CellCandidate._migrate_volume_caveat` reads an old caveat the same way). No
   `schemas/migrate.py` read point reads an `IndexingResult`. Alternative: a new read point.
3. No schema bump, under `docs/contracts/schema.md`'s rule that the ladder counts observable
   releases ("one number a release cycle"): 0.63 is already this cycle's number. Alternative: 0.64.
4. `RETIRED`'s old-tree row is repointed and no new-tree redirect is built, since `RETIRED`
   covers only the retired tree. Alternative: a stub at the new tree's old tutorial URL.
5. `RENAMED_WORDS` is word-level, under #1838's precedent. Alternative: whole-name entries.
6. `mode` is typed `ValidationMode`, under Rule 4 (*A new API*: a signature must not offer a
   value the call refuses). Alternative: the brief's `Mode`, which offers `"rietveld"`.
7. Tutorial 03's notebook is re-executed, the checker's pick, under the rule "edit the
   script, never the `.ipynb`". Alternative: hand-edit the one repr line, the first draft.
8. A record carrying both an old and a new key loads, the new-name value winning, under
   Rule 5 (*Convention*): #1838's `_fold_renamed` and the v1.2 count migration do the same,
   and both landed first. Alternative: refuse the record, which the first draft did. Not
   blind-checked: it came up at the merge of main, after the check ran.

*Generality.* Not dispatched: `src/rietx/_audit.py` is untouched, `tests.audit_delta` lists
no row, and the session added no heuristic (a rename, an old-key fold and a refused choice).

*Gotchas.* Re-executing tutorial 03 on a loaded machine (load average 16-18 from parallel
runners) left its quick indexing search incomplete, and the notebook's verdict abstained.
Re-executed at load 3 (`4b55cee4e`), the search completes and finds the same cell. Option D,
merged from main, moves the indexer's Pawley Rwp from 0.0444 to 0.0434, so the prose's quoted
0.044 now reads 0.043.

*Question for Yue.* Should `index_pattern` reach the Le Bail option? Today only a direct
`validate_by_pawley(cand, ..., mode="lebail")` runs it, and the ruling's "retain the option"
is met there. Reaching it from `index_pattern` needs a new argument on a top-level call, which
the brief kept out of scope.

*Next.* (1) Yue's answer on `index_pattern`. (2) The rest of WP-2062 is unchanged by this session: the pseudo-symmetric-cell
field, which waits on Yue (option D, PR #2022, merged on 2026-12-04).

PR: #2030.

### 2026-12-04 (10th session) — option D built: no overlap restraint by default, the off-data ridge kept

Yue ruled on 2026-12-04 (§ Decisions, verbatim): no range-cut paragraph in the skill, build
option D and measure it, and look for a way to make the pseudo-symmetric fit cheaper. D is
built. The equal-F² rows on overlapped reflections and the ridge on reflections centred past
the scan end now have separate weights. The overlap weight is 0 by default and the ridge's is
1. On ordinary patterns D moves the cell little. The largest shifts are in monoclinic and
triclinic cells, up to 0.67 of an esd, and they move the cell towards the generating cell. No
warning changes on any ordinary case, and no fast or full-suite pin moved. The cost falls on a
pseudo-symmetric cell. NAC's cubic cell described as monoclinic now reports β 0.07 esd from
90° with a flat direction named, where main reported it 14.6 esd from 90° in silence. That
honest answer takes 1497 residual evaluations and 458-526 s against main's 131 and 19 s, with
three stages stopped at their iteration cap. No exact way to make it cheaper was found. The
PR changes a default, so it stays open for Yue. PR #2022.

*Done.* The skill's range-cut paragraph removed and the copies re-synced. `forward.
PAWLEY_OVERLAP_LAMBDA` (0, tier 2) and `forward.PAWLEY_OFF_DATA_LAMBDA` (1, tier 3) with
their audit rows; `build_pawley_restraint(overlap=, ridge=)` takes either weight. The Theory
page's overlap paragraph and equations carry both weights as substitutions. Tests that pin the
restrained rows now ask for them (`overlap=1.0`, or the `weighted_pairs` fixture). The
unresolved-split test asserts no restraint is built and the flag says "has no esd". The probe
`docs/wp/2062-probe/option_d.py` (`fit <case> [seed] [variant]`) and its table
`option_d_table.py`. Pawley (1981) read and cited directly in `docs/practice.md` and the audit
row. The Davies citation corrected to the 1987 paper, the one held. Yue's lattice-field ruling
recorded in § Decisions.

*Measured* (`[dev]`, darwin/arm64, a machine shared with other runners; development data
throughout). Main is a snapshot of `origin/main` at 1e47a3ba5 with its own venv; main moved
only in docs since.
- *Fast suite on D:* 16773 passed, 480 skipped, 31 xfailed, the same on the final tree after the
  code review (no test added). No pinned number moved.
- *Full suite on D* (through the suite lock): 17749 passed, 491 skipped, 49 xfailed, 1
  xpassed (a non-strict Rietveld xfail), 2249 s. One failure, `test_audit_delta`'s import
  check, came from editing `_audit.py` while the suite ran; it passes on the final tree. No
  golden moved, so none is re-pinned. The release note lists the numbers D moves.
- *The cell, main against D* (the GUI Adopt's Pawley fit, the 9th session's cases; z is the
  error over its esd, rms over cell parameters and seeds; shift is D − main over main's esd,
  mean and largest). Monoclinic: z 0.90 → 0.73, error 8.0 → 7.6 ppm, esd 9.4 → 11.4 ppm,
  shift 0.24 (0.63). Triclinic: z 1.04 → 0.96, esd 5.5 → 6.3 ppm, shift 0.26 (0.67).
  Orthorhombic: z 1.07 → 1.01, shift 0.13 (0.28). Hexagonal 0.03 (0.08). Tetragonal,
  trigonal and cubic at most 0.025. Real: PbSO₄ shifts 0.08 (0.11) and its offset from
  GSAS-II's cell goes 121.5 → 123.2 ppm (drift only, under Rule 2); FAP 0.02, zircon 0.04,
  corundum, fluorite, SRM 660c and NAC under 0.01. These reproduce the 9th session's `split`
  rows. Evaluations fall or stay level (PbSO₄ 303 → 234, monoclinic 33 → 31). The largest
  off-data intensity over the on-data median grows where the overlap rows had also held it:
  monoclinic 213 → 709, triclinic 71 → 132, hexagonal 34 → 42. No warning code changed.
- *Rule 2 on the moved cells.* Every synthetic family's error over esd falls or holds, so
  each moved number is no further from its reference than before. PbSO₄'s reference is
  another code's answer under another protocol, so its 1.7 ppm move measures drift only.
- *Pseudo-symmetric NAC* (β, its distance from 90° in esd, evaluations, wall clock). Main:
  90.0648(44), 14.6, silent, 131, 18.6 s. D: 90.0053(791), 0.07, `FLAT_DIRECTION`,
  `HIGH_CORRELATION` and `STAGE_MAX_ITER`, a's esd unmeasured, 1497, 458-526 s over three
  runs. The zero, cell and width stages each stop at 400 evaluations. A per-evaluation trace
  shows every step accepted at zero damping and the cost falling slowly (the zero stage
  421091 → 363008 over 399 steps).
- *Indexing acceptance* (`tests/test_acceptance_indexing.py`, run alone through the suite
  lock): 45 passed on both, 846 s on main and 838 s on D. The slowest test (FAP's formula
  window) took 77.6 s and 66.3 s. Every ranking assertion passes on both.
- *The bethanechol benchmark is not reached by D.* It calls `index_pattern` on a peak list
  with no pattern, and the validation fit runs only with data and an instrument
  (`indexing/workflow.py`), so no Pawley fit runs. It was not re-run.
- *Making the pseudo-symmetric fit cheaper* (each a variant of D on that cell). A 10×
  larger CG budget per variable: 1485 evaluations, 2824 s, β 90.0063(299). So the inner
  solve's budget is not the cause. `solver="trf"`: 1214 evaluations, 2601 s, three stages at
  the cap, β 90.0024(3642). GSAS-II's tie, reflections within 1e-4 in d made one column
  shared by multiplicity: 91 evaluations, 1.3 s, every stage converged, β 89.9928(33), 2.2
  esd from 90° at an esd 24 times smaller than D's. The tie is fast because it removes the
  flat directions, but it is a model change. It imposes an equal split, and on this cell it
  reports β as determined again. So it fails the task's bar ("exact and moves nothing beyond
  D"). Fixing a flat split at its current value is the same model change with another split.
  Better starting splits cannot help, since a flat split's start is not what the trace shows
  the solver spending its steps on. Nothing is landed. Option C was never a speed-up of D.

*Generality.* The `generality-review` agent's verdict, unedited:

> **PAWLEY_OVERLAP_LAMBDA (0.0, tier 2): holds.** TOPAS and MAUD restrain no split by default, so 0 is inside the range of practice. Pawley (1981) and GSAS-II, which ties exact pairs in -1, 2/m and mmm, are named as dissenters, and a dissenter keeps a default at tier 2. The test the row cites exists: `test_an_unmerged_overlap_comes_back_flagged_with_its_split_unresolved` asserts the "has no esd" message. Two text fixes are needed:
> - "Every weight from 0.01 to 10 … with no warning" is false at 0.1, where FLAT_DIRECTION and HIGH_CORRELATION fire (9th entry).
> - The row leaves out the cost of 0 on the pseudo-symmetric cell (NAC's cubic cell described as monoclinic): 1497 residual evaluations against 131, about 460 s, STAGE_MAX_ITER fired (a stage hit its iteration cap), and a's esd unmeasured. It should say so.
>
> **PAWLEY_OFF_DATA_LAMBDA (1.0, tier 3): weak as written.** The substance would hold, but the row overstates where it was measured, so approved_by="checked" should not stand until the text is fixed. The `split` run it cites covered four synthetic families (hexagonal, orthorhombic, monoclinic, triclinic) plus FAP, PbSO4 and the pseudo-symmetric NAC. It did not cover CPD corundum, zircon or fluorite, SRM 660c, the cubic NAC, or three of the seven synthetic families. Those five real cases were only ever run with both weights equal. The three real families it did cover (GSAS-II's FAP, Hill's PbSO4, 11-BM) still give three by laboratory and instrument. The failing case is only hypothesised, and the data are development data. Also, "within a few hundred medians" understates the 709× measured. Correct the family list and that phrase, and the row holds.
>
> **PAWLEY_OVERLAP_FWHM_FRAC: holds for the edit.** The appended sentence is right: the merge reads `lattice_coincidences`, not this width. But the row's earlier grounds sentence ("an overlapped group gets an equal-F² restraint") now contradicts it. Rewrite that sentence; do not just append. The maintainer's re-approval is still pending, as before.
>
> **PAWLEY_GROUP_SCALE_FLOOR_REL: holds.** The `weighted_pairs` fixture sets the overlap weight to 1, as the row says.
>
> **Sibling text now stale:** `docs/practice.md`'s rietx row still says groups are "held toward equal F² by a restraint row"; the `_lattice_merge_groups` docstring still promises "the overlap restraint" on members it does not merge.

Author's answer: every fix is made. The ridge row now names the four synthetic families and
three real cases its `split` run covered, cites this session's D table (which ran the shipped
setting on all seven families and the five other real cases) for the rest, and says "under a
thousand medians (709 measured)". So `approved_by="checked"` stands. The overlap row records
the warnings at 0.1 and the cost of 0. The width row's grounds sentence is rewritten, and both
sibling texts are fixed.

*Code review* (`/code-review high --fix`, eight findings, seven applied). The help entry for
`PAWLEY_OVERLAP_UNRESOLVED` and the `pawley_default` plan description no longer promise an
equal-split restraint; tutorial 01's stored output is rebuilt to match. The three probes that
called the builder with one weight now pass `overlap=` and `ridge=`, so each again measures
what its records cite. The Pawley Jacobian and sparse normal-equation tests build the overlap
rows at weight 1, so the path the release note offers stays checked. A negative or non-finite
weight is refused. The constants carry Chosen tags and quote the audit's numbers. Declined,
for measurement: `_pawley_relayout` still re-solves a final stage when overlap groups change,
though at weight 0 a group builds no row. `tests/test_large_cell_refinement.py` pins the
re-solve's gain (GoF 1.036 against 1.052), which may now come from its fresh windows alone.
Not generalised: the same one-weight builder call in WP-2011's and WP-2311's probes, which are
those WPs' records.

*Settled by Claude.*
- The bethanechol benchmark was not re-run, under the code path above. The alternative was
  two one-hour runs that cannot move.
- No speed variant landed, under the task's own bar. The alternative was the GSAS-II tie,
  which is what GSAS-II does in these classes, but it changes the model and brings back a
  confident β.
- The overlap weight is tier 2, under the generality rule: two surveyed programs default to
  none. The alternative was keeping it tier 3 with a WP-2062 measurement.

*Next.* Yue's review of PR #2022, which changes a default. Then measure whether the final
stage's regroup re-solve still pays at weight 0 (counting group moves only where the overlap
rows are weighted would cut a solve from large-cell stages). The pseudo-symmetric cost (about
500 s, three stages at the cap) is the open question D leaves. The rename remains.

### 2026-12-04 (9th session) — cutting the range does not protect the cell; the overlap weight across six crystal families

Yue asked two things on 2026-12-04 (§ Decisions, verbatim). First, whether a refiner's habit
of cutting the data where peaks stop being distinguishable can become a rule. Second, how the
overlap weight behaves across symmetry. On the first, no rule was found, and the measurement
argues against cutting. A cut placed where half the reflections overlap made the cell's error
1.5 to 2.6 times larger on synthetic patterns of the four crystal families where it fired, with
esds that grew to match. On real PbSO₄ it moved the cell 2.4-3.8 esd further from GSAS-II's.
No surveyed program cuts a fit's range for its cell. So one skill paragraph tells an agent to
fit the final cell over the whole range, and nothing in the package changes. On the second, the
pull of the overlap restraint on the cell grows as symmetry falls. At weight 1 it is a fifth
of an esd on average in monoclinic and triclinic cells, and under 0.02 esd from tetragonal up.
The off-data ridge, which shares the weight, barely pulls on the cell (under 0.03 esd). Held
at 1 on its own, it keeps the intensities past the scan end bounded while the overlap rows go
to 0. On NAC's cubic cell described as monoclinic, every nonzero overlap weight down to 0.01
reports β 12-15 esd from 90°. With the overlap rows at 0 the fit reports β as undetermined,
0.07 esd from 90° with a warning, at ten times the evaluations. That changes the
recommendation to dropping the overlap rows and keeping the ridge. PR #2017.

*Done.* The probe `docs/wp/2062-probe/range_cut.py` (`run` and `split` commands) and its
table `range_cut_table.py`. The survey in `docs/practice.md` § Where the range of a
structure-free fit ends. One paragraph in the skill (`references/judging.md` § §2 rule 4).
Yue's direction in § Decisions. This branch starts from `origin/wp2062-nac-beta`, since
PRs #2014 and #2015 were not on main when it began.

*Measured* (`[dev]`, darwin/arm64, a machine shared with other runners; development data
throughout, every real pattern here being long-used acceptance data and the synthetic
generator rietx's own). Every fit is the GUI Adopt's Pawley fit (`mode="pawley"`,
`plan="mccusker_default"`, the absence-free lattice group). Synthetic cases: one per crystal
family, drawn with rietx's profile from three atoms in `P 21 3`, `P 42 21 2`, `P 63`, `R 3`,
`P 21 21 21`, `P 1 21/c 1` and `P -1`. Each is Cu Kα1, 5-100° 2θ at 0.02°, FWHM about 0.1°,
with Poisson noise at seeds 1-5. The fit starts 0.05 % long in every length. The model is
exact there, so an error is noise or the method's. Real cases: SRM 660c, CPD fluorite, 11-BM
NAC, CPD corundum and zircon, FAP, PbSO₄ X-ray (Hill 1992), and NAC's cell described as
monoclinic (β 90.003°).
- *Where reflections overlap* (`census`, at the answer of the full-range fit at weight 1, by
  the restraint's own test: centres closer than half a FWHM). The fraction of reflections in
  an overlap group, over the whole range: cubic 0, tetragonal 0.07, trigonal 0.09, hexagonal
  0.32, orthorhombic 0.55, triclinic 0.67, monoclinic 0.71. It rises with 2θ in every family.
  Real: SRM 660c, fluorite and NAC 0, corundum 0.03, FAP 0.04, zircon 0.18, PbSO₄ 0.46,
  pseudo-symmetric NAC 0.92.
- *The computed cut.* The last reflection before the first run of 20 consecutive reflections
  of which half are grouped. It falls at 67-74° (hexagonal; it moves with the seed), 36.5°
  (orthorhombic), 30.6° (monoclinic), 37.2° (triclinic) and 78.5° on PbSO₄'s 15-160°. It does
  not fire on the other families. On pseudo-symmetric NAC it falls at 2.31° of a 2-24° scan,
  leaving 3 reflections, since almost every reflection there is grouped.
- *What the cut does to the cell, at weight 1* (rms error over the lengths and five seeds,
  against the generating cell; median esd; both in ppm). Hexagonal: full range 2.9 and 3.2,
  cut 4.4 and 4.6. Orthorhombic: 5.8 and 5.3, cut 9.7 and 14.2. Monoclinic: 9.0 and 9.4, cut
  23.6 and 31.9. Triclinic: 6.3 and 5.5, cut 15.4 and 15.0. A sweep of fixed upper limits at
  40, 55, 70 and 85 % of the span gives the same order in all seven families. The error falls
  as the range grows, and the full range is best or within noise of best (cubic: 8.8 ppm at
  43°, 2.0 at 86°, 2.0 at 100°). The error over its esd, rms over cell parameters and seeds,
  is 0.58-1.07 on the full range in every family, and about the same on the cut (triclinic
  1.04 and 0.95). So the esds are honest on both sides: the cut makes the cell less precise,
  not biased, and the overlap groups cost the full-range cell nothing measurable.
- *PbSO₄ against GSAS-II's joint neutron and X-ray cell* (`gsas2_pbso4.gpx`, a model's
  answer, axes swapped to this setting). The full range lands −96, −123 and −142 ppm (4.3-6.9
  esd), a uniform offset that the wavelength rietx's preset gives (1.5405 against 1.5405929 Å)
  explains in part. The computed cut lands −173, −178 and −220 ppm, each further away, and
  its esds grow from 20-23 to 34-38 ppm. The cut moved the three lengths −77, −56 and −78 ppm,
  3.5, 2.4 and 3.8 times the full-range esds. Under Rule 2 a reference from another protocol
  measures drift only. FAP against GSAS's converged cell: 3.7 ppm rms on
  the full range, 9-22 ppm at every shorter limit.
- *SRM 660c* has no overlap, so it cannot test the cut. Its full-range Pawley cell sits 69 ppm
  (17 esd) from NIST's cell for this block, and the shorter ranges swing between 0.5 and 87
  ppm. That is the fit's aberration model meeting a refined zero, not overlap. The acceptance
  test holds the zero and refines the specimen displacement.
- *The overlap weight across symmetry* (`run`, full range; a row is paired seed by seed
  against weight 0, its shift over weight 0's esd, mean and largest; the table's `pair`
  section, which also prints the `split` rows below). At weight 1:
  monoclinic 0.21 (0.55), triclinic 0.24 (0.59), orthorhombic 0.12 (0.26), hexagonal 0.02
  (0.08), trigonal 0.015, tetragonal 0.005, cubic 0. At 0.1: 0.06 (0.21), 0.04 (0.11), 0.04
  (0.11), and under 0.005 above. At 0.01: at most 0.014 (0.04). The shift is away from the
  truth: the error over esd goes 0.73 → 0.90 (monoclinic), 0.96 → 1.04 (triclinic) and 1.01
  → 1.07 (orthorhombic) from weight 0 to 1. The esd shrinks as the weight grows (monoclinic
  11.4 → 9.4 ppm). On the real patterns no cell row moves more than 0.11 esd (PbSO₄) at any
  weight. Every fit converged. No warning changes with the weight on any ordinary case.
- *Past the scan end* (the largest intensity of a reflection centred off the data, over the
  on-data median). Weight 0, which also removes the ridge: 1.1e4 (hexagonal), 9.0e3
  (monoclinic), 1.6e3 (triclinic), 1.1e3 (orthorhombic). Weight 0.01: up to 2.5e3. Weight
  0.1: up to 1.2e3. Weight 1: up to 213. Real patterns: at most 63 at any weight.
  Pseudo-symmetric NAC has no ratio at any weight: half its reflections are absent, so its
  on-data median intensity is zero and the probe records `null`.
- *The two jobs of the weight apart* (`split`: the overlap rows at 0, 0.01 or 0.1, the ridge
  held at 1). With the overlap rows at 0 the cell lands within 0.03 esd of the unrestrained
  fit in every family, and the off-data ratio stays at 42 (hexagonal), 709 (monoclinic), 132
  (triclinic) and 7.6 (orthorhombic). With them at 0.01 the cell moves at most 0.04 esd. FAP
  and PbSO₄ move under 0.002 esd. So the pull on the cell comes from the overlap rows alone,
  and the ridge alone bounds what lies past the scan.
- *Pseudo-symmetric NAC* (β from 90° in esd; residual evaluations). Weight 1: 90.0648(44),
  14.6 esd, silent, 131 evaluations. Weight 0.1: 90.0517(41), 12.5 esd, `FLAT_DIRECTION` and
  `HIGH_CORRELATION` fire, 96. Weight 0.01: 90.0648(55), 11.9 esd, silent, 155. Weight 0:
  90.0052(789), 0.07 esd, `FLAT_DIRECTION`, `HIGH_CORRELATION` and `STAGE_MAX_ITER` (a stage
  stopped at its iteration cap), a's esd unmeasured, 1500 evaluations. Cutting the range does
  not help either: at upper limits from 10.8° to 20.7° β stays at 90.049-90.071°, and only
  its esd changes. Under `split` (the ridge held at 1) β matches the fit with both weights
  equal to within 0.0001°: 0.01 gives 90.0648(55) in 158 evaluations, 0.1 gives
  90.0517(41) in 92, and 0 gives 90.0053(791) in 1497 with the same three codes. Wall clock
  over the two runs of each: weight 0 took 458-464 s, the overlap rows at 0.01 took 10-29 s,
  at 0.1 5-15 s. So on this cell every nonzero overlap weight tried, down to 0.01, reports an
  undetermined β as determined: an esd 15-20 times smaller than the unrestrained fit's, and β
  12-15 esd from 90°. The 8th session's synthetic runs agree, with 5-8 esd at weight 1 and 2.2
  esd at 1e-4. Only the unrestrained fit says the direction is flat.

*Range cut: no rule, and the evidence is against one.* Under Rule 1 a cut could act unasked
only if every competent refiner would cut at one computed point. They would not. McCusker
et al. (1999) ask for the widest useful range, GSAS-II and TOPAS fit to the data's limits,
and the measurement shows a cut costing accuracy on every family with overlap. What
refiners do cut is a Pawley fit's low-d intensities before structure solution (TOPAS
§24.1.3), which is about the intensities, not the cell. Nor does a reported resolvability
angle earn a field: it would change no decision about the cell, and
`RefinementResult.data_support` already carries the overlap-corrected observation count. So the
skill gets one paragraph telling an agent not to cut for the cell, citing McCusker and
cot θ, and nothing else lands. The intuition behind Yue's question is right about the
intensities: past the resolvability point they are indeterminate. But the cell reads peak
positions, and an unresolved group still has one.

*Generality* (the `generality-review` agent's report on the skill paragraph, pasted with file paths shortened;
the paragraph was then rescoped to the final fit, "no program" became "no surveyed program",
and the parenthetical measurement was dropped under the 2026-11-30 ruling that the skill gives
directions, not evidence. The PbSO₄ reference now sits in the probe's `REFERENCE`.)

**Holds.** The case for the advice is stronger. It rests on sources outside rietx's own runs: the Bragg-law physics, McCusker et al. (1999), and a survey of four programs that all fit to the data's limits. The measurement checks out against the raw output. Three phrases overclaim, and the paragraph has no carve-out for the start-low-and-widen practice. The cited paper itself suggests that practice.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides that the caller did not ask for | The skill "tells an agent not to [cut], and nothing in the package changes" (handover "2026-12-04 (9th session)", opening paragraph). | It steers an agent driving rietx: keep the Pawley fit's full 2θ range rather than truncate it where reflections start to overlap. When a cut moves the cell, report both fits instead of choosing one. No default, code or field changes. I checked the diff: only `judging.md` and `docs/practice.md` change. | Clear |
| 2. Which kind of ambiguity (Rule 1) | No `ambiguity` field, because a skill row has no audit row. The handover argues kind 1: "a cut could act unasked only if every competent refiner would cut at one computed point. They would not" (§ "Range cut: no rule"). | Kind 1 is the right reading for "do not cut for the cell": the physics and practice settle it. The closing "report both fits" is kind 3 (report and stop). That is a reasonable fallback for a cut made for another reason. | Agrees |
| 3. Case against | none given. The handover names no dissenter. | Four sources come close. Each is about converging or getting a profile first, not about the final cell. (a) McCusker et al., the paper the paragraph cites, as the survey reports it: a Le Bail fit "on low-angle data alone 'may help' a difficult cell refinement". (b) FullProf "progressively increase the angular domain", and RIETAN-FP §11.1 widens step by step. (c) Yue's ruling of 2026-11-30: "a common practice is to limit the angular range to get a good profile with pawley … before fixing the profile for the full range" (WP § Decisions). It was dropped "for now" on 2026-12-02, not forbidden. (d) GSAS-II defaults the Pawley d_min to 1.0 Å. I confirmed this in the 5.8.4 source: `GSASIIobj.py:194` and `GSASIIphsGUI.py:1643`, raised to the data's own d_min at `:2353` and `:12411`. With Cu Kα that ends the Pawley reflection list near 100.8° 2θ unless the user lowers it. That default is a truncation, but not one made for the cell. One case is untested: a high-angle profile misfit. The synthetic patterns use the fit's own profile ("Gotchas"). The paragraph's heading is unscoped, so an agent could read it as forbidding (a)–(c). | Real but narrow. It argues for a scope sentence, not against the rule |
| 4. Case for | "McCusker et al. (1999) ask for the widest useful range, GSAS-II and TOPAS fit to the data's limits, and the measurement shows a cut costing accuracy on every family with overlap" (handover). Full-range error over esd is "0.58-1.07 … in every family. So the full-range esds are honest" (handover). | Strong. Δd/d = cot θ·Δθ is Bragg's law differentiated, with the sign dropped. On the full range the overlap costs the cell nothing measurable, so a cut protects nothing. The cut does cost precision. I recomputed triclinic from `range_syn_triclinic.jsonl`: error 6.32 → 15.36 ppm, which matches the 6.3 → 15.4 quoted. Note that the cut fit's error over its own esd is about the same, an rms of about 1.07 in both. So a cut makes the cell less precise, with an esd that says so, not biased. "Error 1.5-2.6 times larger" is true, but read alone it suggests bias. | Strong |
| 5. Tier and source | McCusker et al. 1999; the programs: GSAS-II "checked (source and help)", TOPAS, FullProf and RIETAN-FP "checked (manual)" (new survey table). | This is practice with outside sources, the tier-2 analogue. I confirmed GSAS-II's default in the source. I could not open the TOPAS, FullProf or RIETAN-FP manuals or McCusker; the paper corpus is local to the maintainer. BGMN, MAUD and EasyDiffraction are not surveyed. Pawley (1981) is "not held". | Supported for 4 of the 7 programs |
| 6. Families and reference | "development data throughout … the synthetic generator rietx's own"; four synthetic crystal families where the cut fired; PbSO₄ "against GSAS-II's joint neutron and X-ray cell … a model's answer" (handover). | Synthetic: one generator, one instrument and profile, no misfit. The cases differ only in symmetry, which is the one thing overlap depends on. Measured against the generating cell, they show the method's error. Counted by laboratory, instrument and material, that is one family. Real: one pattern, PbSO₄. FAP only had the fixed-limit sweep, since the computed cut does not fire on it. PbSO₄'s reference is a fit under another protocol (joint neutron and X-ray), so by Rule 2 it measures only drift. Its absolute ppm figures cannot be reproduced from the committed probe: `range_cut.py`'s `REFERENCE` has no `pbso4` entry, and the raw rows carry `"err": {}`. All of it is development data, and the WP says so. | Thin, but supplementary: the rule rests on the outside sources |
| 7. What says it fired | n/a, a skill row with no package action. | The agent's report of both fits is the only record. That fits a skill row. | n/a |
| Rule 4 skill-row test | The skill paragraph cites McCusker et al. 1999 and cot θ. | It passes on McCusker, the physics and the survey. The parenthetical measurement is rietx's own run, which Rule 3 says cannot carry a skill rule. Here it does not have to. It does conflict with Yue's ruling of 2026-11-30, "the skill gives directions, not supporting evidence" (WP § Decisions). Yue's later ruling suggests cutting the parenthetical and leaving the numbers in the WP. | Passes; the parenthetical is disputable |
| Is "no program cuts a fit for its cell" supported? | The survey concludes: "No written rule places a cut by how many reflections are resolved". | Supported for GSAS-II, TOPAS, FullProf and RIETAN-FP, plus the literature rows. "No program" reaches beyond them: three of the seven programs were not surveyed. GSAS-II's 1.0 Å default is a truncation by default. The survey states it accurately, so it is not a counterexample to "for its cell". "TOPAS drops … only before structure solution": the survey supports the drop (§24.1.3). The word "only" rests on §20.2 saying nothing. | Supported, with "no program" overreaching to 4 of 7 |
| Do the numbers match? | "1.5-2.6 times larger … hexagonal to triclinic"; "PbSO₄'s cell 3.8 esd further from GSAS-II's" (skill). | The ratios are hexagonal 1.52, orthorhombic 1.67, monoclinic 2.62 and triclinic 2.44. PbSO₄: the cut-minus-full shifts are −77, −56 and −78 ppm. In the full fit's esds that is 3.5, 2.4 and 3.8. So "3.8" is the largest of three axes. "Hexagonal to triclinic" spans seven families, but the cut fired on four. | Match the WP and raw output; "3.8" and "hexagonal to triclinic" are selective |

Evidence that would change the verdict: McCusker et al.'s text read in context recommending a low-angle-only fit as the final cell, not as a route to convergence, would make this weak. A real pattern where a resolvability cut leaves the cell closer to a certified value would make it fail. Neither is on disk.

*Gotchas.* The synthetic profile is the fit's own, so the synthetic rows show the method's
error with no profile misfit. The pull on real data with misfit can be larger, as
pseudo-symmetric NAC shows. Removing the overlap rows makes that case honest but slow; the 8th
session's field still names what happened. The census rule is sensitive to noise near its threshold (the hexagonal cut moved
7° between seeds). λ = 0 on pseudo-symmetric NAC took 458-464 s over two runs, ending on
`STAGE_MAX_ITER`; budget for it.

*Review* (`/code-review high --fix origin/wp2062-nac-beta..HEAD`). Fixed in its own commit:
the pseudo-symmetric split rows were missing from the entry; option C quoted the both-weights
run's time instead of its own; the probe wrote the full-range weight-1 row twice per case
(the table now drops the duplicate); the census now walks each phase's own reflection slice
and the profile's TCH width; the table gained the `pair` section that reproduces the paired
shifts; two maxima were rounded the wrong way (0.59 and 0.26); times are ranges led by
evaluation counts; the sign of Δd/d = −cot θ·Δθ; three paper sources relabelled from
"manual". Its third finding changed the recommendation: under option C the pseudo-symmetric
cell keeps the weight-1 distortion, which met the brief's own flip condition, so the lean
moved from C to D. No fast or full suite ran: the branch changes no package code, so no
counted number can move. `tests/test_docs_consistency.py`, `tests/test_skill.py` and
`tests/test_skill_cli.py`: 262 passed, 1 skipped (`[dev]`, darwin/arm64).

*Settled by Claude.*
- No range-cut rule, field or reported angle; one skill paragraph. Under Rule 1's first kind,
  on the physics (cot θ), McCusker et al. (1999) and the four surveyed programs, measured on
  seven families. The generality review rated the paragraph `holds`. The alternative was a
  reported resolvability angle on the result, which would be a new output field for Yue.
- The skill paragraph carries no measurement, under Yue's 2026-11-30 ruling that the skill
  gives directions, not evidence. The alternative was a `(Measured: WP-2062 …)` clause, as
  other reference rows carry.

*Next*, in order:
1. Yue's ruling on the overlap weight (the refreshed brief below). A ruling for any option
   but "keep" is a small code change plus re-pinned goldens, each moved pin held to Rule 2's
   test.
2. The 8th session's field (the cell's lattice-symmetry reading), its name and seat to Yue.
3. The rename (decision 3: the public names Le Bail gave the structure-free path, renamed
   once for Pawley), unchanged.

**Decision for Yue: the overlap weight (refreshes the 7th session's brief).**

*The decision.* What weight the equal-split restraint on overlapped reflections carries in
every Pawley fit, and whether the off-data ridge keeps its own. It comes to you because it
changes a default for every structure-free fit rietx runs.

*Why it matters.* In a Pawley fit each reflection's intensity is a parameter. Where two
reflections sit within half a FWHM, the data fix their sum but barely their split. rietx adds
a soft row per group pulling the split toward equal F². One weight, λ, scales those rows and
also a ridge that pulls toward zero the intensities of reflections centred past the scan's
end. Without the ridge those ran to 1e12 in WP-1459. The overlap rows leak into the cell:
the split moves the peak envelope, and the cell follows. A user of the default fit sees a
cell about a fifth of an esd off in a monoclinic or triclinic cell, up to 0.6 esd in one
seed, and nothing in higher symmetry. On a pseudo-symmetric cell, such as NAC's cubic cell
read as monoclinic, the user sees β reported 12-15 esd from 90° with no warning, where the
data cannot determine it. Importance: moderate. The ordinary shift is under the esd, but the
pseudo-symmetric case is a confident wrong number, and such cells reach Pawley unasked through
the indexer's shortlist.

*Aim.* A cell that the data alone set, which is your 2026-12-04 statement that any pull
against the cell is detrimental, for anyone who clicks Adopt, types a cell or validates an
indexing candidate.

*Options.* Dropped: weights of 10 and above (7th session: 0.76 esd and up), and λ = 0 for
both jobs, which lets off-data intensities reach 1e4 times the median.
- *A. Keep 1 for both.* Nothing changes. The pull stays: 0.21-0.24 esd mean in monoclinic and
  triclinic, 0.12 in orthorhombic. Measured.
- *B. 0.1 for both* (the 7th session's lean). The pull falls to 0.04-0.06 esd mean (0.21
  largest). Off-data intensities reach 1.2e3 times the median, against 213. These are flagged
  `PAWLEY_OFF_DATA_RIDGED` and never used. Measured. Pins with an overlap group move
  slightly; not run.
- *C. Split them: the overlap rows at 0.01, the ridge kept at 1.* On ordinary cells the pull
  falls to 0.014 esd mean (0.04 largest), nearly the unrestrained fit's. The ridge bounds
  off-data intensities as now, within a factor of 3.3. An unresolved split keeps a finite
  esd, about ten times its group's intensity. On the pseudo-symmetric cell it changes
  nothing: β 90.0648(55), 11.9 esd from 90°, silent, in 158 evaluations. It adds one tier-3
  constant to the audit table (a number rietx chose, with no outside source). Measured,
  except the goldens.
- *D. Split them, overlap rows at 0, the ridge kept at 1.* What TOPAS and MAUD do. The cell
  is the unrestrained fit's within 0.03 esd. The ridge bounds off-data intensities within a
  factor of 3.3 of now. On ordinary cells the evaluation counts match weight 1's within
  about 20 %. On the pseudo-symmetric cell β lands 90.0053(791), 0.07 esd from 90°, with
  `FLAT_DIRECTION` and `HIGH_CORRELATION`. That cell cost 1497 evaluations against 131, about
  460 s over two runs, and a stage stopped at its iteration cap. Such a cell is a routine
  member of an indexing shortlist (WP-2011, the indexer's validation fits), so the time lands
  on the indexer. Whether `PAWLEY_OVERLAP_UNRESOLVED` still names a split whose esd is
  unmeasured is not checked. Measured, except the goldens.

*Practice.* From `docs/practice.md` § Accidental overlaps during extraction (2026-11-27), not
re-checked: TOPAS and MAUD restrain nothing, GSAS-II ties only pairs within 1e-4 in d in its
three lowest Laue classes, and RIETAN-FP's equipartition is an optional hybrid step. Pawley
(1981) introduced soft "slack constraints", known here only through Le Bail (2005). No
surveyed program has an off-data ridge. GSAS-II's help says not to refine reflections outside
the limits. So practice is D for the overlap. The ridge has no counterpart in practice, and
D keeps it.

*Recommendation.* D, a lean. The crux is whether any overlap weight lets a cell the data
cannot determine look determined. It does: on the pseudo-symmetric cell every weight tried,
down to 0.01, reports β 12-15 esd from 90° with no reliable warning, and only weight 0 says
the direction is flat. C loses there, since its gain over D is speed on exactly that cell,
bought by reporting the wrong certainty. A and B lose on the same case and on the ordinary
pull. The cost of D is time on pseudo-symmetric cells, about ten times the evaluations. What
would flip it: the indexer's validation running too slowly on such shortlist members, which
would favour C together with the 8th session's lattice-symmetry field; or a real pattern
where the overlap rows at 0 fail to converge.

### 2026-12-04 (8th session) — why restrained Pawley distorts a pseudo-symmetric cell

The 7th session found that NAC's cubic cell, described as monoclinic, lands β 0.065° from
90° at 14.6 esd under the default Pawley fit, with no warning. The mechanism is now measured.
Describing the cubic cell as monoclinic turns each cubic peak into several monoclinic
reflections that coincide exactly at β = 90° and a = c, each with its own intensity
parameter. At that point the pattern cannot tell how a peak's intensity is shared among them.
Any distortion separates them and hands the fit those shares as free parameters, so the fit
gains from distorting even where there is nothing to find. On data the cubic model fits
exactly, noise alone gives two mirror minima at β = 90 ± 0.0028°, each reported at 5-8 esd.
On the real pattern the spare reflections also fit the profile misfit and the CaF₂ impurity,
and the distortion grows to 0.065°. Le Bail escapes because its intensities are not
least-squares parameters. No code changed. Under Yue's standing ruling nothing new fires;
a field carrying the cell's lattice-symmetry reading is the next session's work. PR #2015.

*Done.* The probe `docs/wp/2062-probe/pseudo_cell.py` (ten commands, each named beside its reading below;
it reuses `tier3_constants.py`'s cases and variant patch), the practice survey in
`docs/practice.md` § A cell more symmetric than its space group, and this entry. The task stays
open: its first half (the mechanism) is answered, and its second (what fires) is settled
as a field still to build.

*Measured* (`[dev]`, darwin/arm64, a machine shared with other runners; every fit is the GUI
Adopt's Pawley fit unless named; "esd from 90" is (β − 90°)/esd(β)). The cubic Pawley fit has
52 intensity columns and the monoclinic description 1328.
- *Noise alone makes the distortion* (the `synthetic`, `starts`, `noise` and `hold` commands).
  The data are the cubic Pawley fit's own curve plus Gaussian noise at the data's σ, so the
  cubic model is exact. Seeds 1-3 land β 90.0028(5), 90.0036(5) and 90.0029(6): +5.1, +8.2
  and +5.1 esd from 90, with a − c at ±5 to ±7.5 times the larger of the two esds (not
  σ(a − c), which needs their covariance). Starts at 90.010 and 90.030 land the
  same 90.0028(5); a start at 90.000 lands the mirror, 89.9974(5), −4.8 esd. With no noise,
  the fit from 90.010 returns β 90.000000 and a = b = c to 1e-6 Å, and `FLAT_DIRECTION`
  fires. At 0.1 σ of noise it lands 89.99933(21), −3.3 esd. The distortion shrinks with the
  noise, but its significance stays at 3-8 esd. The χ² profile agrees: holding β at 90.000
  costs Δχ² ≈ 15.7 against the free fit (χ²_red 1.04623 over N − P ≈ 20 661 against 1.04552
  over 20 660, the held fit refining one parameter fewer), a likelihood-ratio reading of about
  4.0 σ for a parameter whose truth is 90. Le Bail on the
  same three data sets lands 0.07-1.05 esd from 90, with `FLAT_DIRECTION` and
  `HIGH_CORRELATION` firing.
- *The restraint makes that minimum look sharp* (`lam`). With the overlap restraint at weight
  1e-4 (groups kept), synthetic seed 1 lands 90.0115(53): an esd ten times wider, 2.2 esd from
  90. On the real pattern the weight does not matter: 0.1, 1 and 10 land 12.6-18.7 esd (7th
  session).
- *On the real pattern the spare reflections fit real misfit* (`multiplets`, `caf2`). At β
  90.065° the 50 allowed cubic multiplets in range are split across a median 3.8 FWHM (largest
  5.3); 48 of them span more than one FWHM. The intensity centroid of every multiplet stays on
  the cubic fit's drawn position (weighted mean −0.008 FWHM, largest 0.31). The largest member carries a median 57 % of
  its multiplet, and several carry 99 %. So the fitted cell does not resolve split peaks. It
  parks one member on each observed peak and uses the others on tails and shoulders. The cubic
  fit's χ²_red is 26.2 and the distorted fit's 24.5. With CaF₂ added as a second Pawley phase,
  β lands 90.049(9), 5.3 esd, and a − c 3.3 times the larger esd; nothing at warning level fires.
- *The stage order finds the deeper minimum; it does not make it* (`stages`, `warm`). The
  cell stage runs at the seeded widths (U = V = Y = 0, against the cubic fit's U 0.0011 and
  Y 0.0052). A plan cut after the cell stage lands β 90.0653(46), +14.2 esd, and the whole
  plan keeps it. The cut plan converges that stage at 1e-9, where the whole plan runs it at
  1e-6, so this reads the minimum the cell stage reaches, not the whole plan's state at its
  end. Started
  from the cubic fit's converged instrument, the fit lands 90.0105(33), +3.2 esd, from β
  90.003, and 89.9891(35), −3.1 esd, from 90.000, with `HIGH_CORRELATION` (and
  `FLAT_DIRECTION` from 90.000). Those two end at χ²_red 25.18 and 25.13, above the cold fit's
  24.50, so the cold fit's 0.065° is the deeper minimum on this pattern.
- *A lattice-symmetry screen's angular arm separates the cases* (`screen`, on fitted cells
  from the 7th session's `fit_*.jsonl`). `indexing.reduce.bravais_screen` has two arms. Its
  gemmi arm, at its tightest angular tolerance (0.5°), calls the distorted NAC cell cubic. It
  returns the declared system for FAP, PbSO₄, corundum, zircon, the synthetic P2₁/c, fluorite
  and cubic NAC, and for two real monoclinic cells near 90° held in `tests/data/`
  (bethanechol, β 93.84°; perhydropyrene, β 92.02°). At its loosest tolerance (3°) it calls
  perhydropyrene orthorhombic. Its spglib arm, a length tolerance at the default cell esd of
  1e-3 Å, calls the distorted NAC cell monoclinic at 1 and 3 esd and orthorhombic at 10. So
  the screen's own verdict (`BravaisScreen.system`, the more conservative arm) is monoclinic,
  and only the gemmi arm's 0.5° reading (or `system_loosest`) fires there.
- Not explained: Le Bail started from the cubic Pawley fit's instrument lands χ²_red 224
  (Rwp 0.39), where the cubic cell's cold Le Bail fit lands 29.5. Recorded here for whoever next fits Le Bail from a warm
  instrument; it does not bear on the mechanism.

*Review* (`/code-review high --fix b992c3202..HEAD`). Fixed, all in the second commit: the
screen bullet named only the gemmi arm's reading while the screen's own verdict stays
monoclinic on NAC; the multiplet centroid used a hand-built cubic position (now the cubic
fit's drawn one, which moved the largest centroid from 0.26 to 0.31 FWHM); the held-β Δχ² used
one N − P (14.5 became 15.7); a − c is over the larger esd and is now labelled so; the cut plan
converges its last stage at 1e-9, now stated; the screen reading gained a command. It also
found that the brief cited the wrong ruling, which turned the decision into the settled plan
below. No fast or full suite ran: the branch changes no package code, so no counted number can
move. `tests/test_docs_consistency.py` passed (62 passed, 1 skipped).

*Gotchas.* χ² comparisons on this cell rank minima of one landscape. They are evidence about
the mechanism, never about a correction (Rules 1 and 4). The held-β fits on the real pattern
landed in different minima from the free fits (β held at 90.065 gave χ²_red 26.16 against the
free fit's 24.50 at the same β), so they are not a profile and are left out above.

*Bearing on decision 1 of the 7th session (the overlap weight).* One argument for 0.1 was that
the pseudo-symmetric fit warns at 0.1 and is silent at 1. The warning at 0.1 is
`FLAT_DIRECTION` or `HIGH_CORRELATION`, which fire on some starts and not others here, and the
distortion at 0.1 is still 12.6 esd. Neither weight fixes the case, so it should not weigh in
that decision.

*What should fire: settled, not brought.* A warning here would be a thresholded verdict over
a fit result. That is Yue's 2026-11-16 trigger (`docs/rulings.md` § Triggers), whose standing
expectation is a field the caller reads; making such a verdict a field is not brought. So
nothing new fires. The plan for the next session is a field on the structure-free fit's
answer carrying the refined cell's lattice-symmetry reading: the higher lattice the screen's
gemmi arm finds at each tolerance of its existing sweep, and the departure from it (β − 90° in
degrees, the length differences in Å). No new threshold is applied; the caller decides. An
agent learns to compare against a fit of the higher lattice through a skill row, whose source
outside rietx's runs is the single-crystal missed-symmetry check and Davies' statistics
(§ Practice below). Two things then come to Yue at implementation: the field's name (an
invented API name), and where it sits (on `RefinementResult` it changes the stored format; on
the report it does not). The GUI's display of it is a visual question for him too.

The warning options were measured before the ruling was found, and stay here in case Yue wants
a warning beyond the field. The gemmi arm at 0.5° fires on the distorted NAC cell and is
silent on the nine genuine cells above. At 3° it also fires on perhydropyrene, a real
monoclinic cell at β 92°. The screen's own verdict (`BravaisScreen.system`) would not fire on
NAC, since its spglib arm calls the cell monoclinic. `reduce.BRAVAIS_OBLIQUITIES` is still
unaudited (`_audit.UNAUDITED_BASELINE`), so a warning built on it would need its row tiered
first. Dropped outright: refitting the higher-symmetry cell and ranking the two, since nothing
can rank them (noise alone favours the distortion, and an Rwp comparison is barred); and
changing the stage order, which moves every Pawley fit's pinned numbers and still lands ±3
esd here.

*Practice.* In single-crystal work, a check for missed symmetry on a refined cell is
established: PLATON's ADDSYM (after Le Page's MISSYM) runs inside checkCIF and raises an alert
(recall; neither paper is held here). For powders, GSAS-II offers a supergroup search through
the Bilbao server's PSEUDO program (Capillas et al. 2011, *Z. Kristallogr.* 226, 186) as a
menu action, never after a fit (checked: `GSASIIphsGUI.OnSuperSearch`, GSAS-II 5.8.4).
Indexing programs search the highest symmetry first (recall). I know of no warning in TOPAS
or FullProf after a Pawley or Le Bail fit (recall, not checked). The statistics are Davies
(1987, *Biometrika* 74, 33-43), which extends Davies (1977, *Biometrika* 64, 247). When a
nuisance parameter enters the model only under the alternative, "traditional large sample
theory is not applicable" (1987, p. 34), and a test that ignores the scan over that parameter
overstates significance. In the paper's two-phase regression simulation, such a "naive test"
rejected a true null in 20.8 % of 1000 samples at a nominal 5 % (Table 2, p. 40; the scan's
text layer, not cropped). The paper treats significance tests, not esds; that the esd is
overstated too is this WP's measurement, not the paper's claim. *(Corrected 2026-12-04, 10th
session: the 1987 paper is held and read; the 1977 paper is not held.)* Pawley (1981) is read
in the 10th session's entry. A field departs from no surveyed powder program, since none acts
after the fit.

*Next*, in order:
1. Yue's rulings on the 7th session's two items (the overlap weight and width).
2. The field above: bring its name and its seat to Yue with the design, then build it with
   its help entry and skill row, and measure that it moves no pinned number.
3. The rename (decision 3), unchanged.

### 2026-12-04 (7th session) — the three tier-3 Pawley constants re-measured where users now reach them

Every structure-free fit rietx runs unasked is now Pawley, so the three constants that shape a
Pawley fit's restraint were measured again on those paths and sent to the generality review.
`PAWLEY_OFF_DATA_SCALE_FLOOR` holds and is now approved as checked. `PAWLEY_OVERLAP_FWHM_FRAC`
and `PAWLEY_OVERLAP_LAMBDA` came back weak and wait on Yue (§ Decisions for Yue). No value
moved, so no pinned number, golden or default moved. One finding needs its own task: a
pseudo-symmetric cell gets a silent spurious distortion (§ Finding). PR #2014.

*Done.* `9e1923671` (the three audit rows re-measured, the probe
`docs/wp/2062-probe/tier3_constants.py`), then one commit carrying the judge's requested
sentences in the rows, the floor's approval, WP-1459's series run at each weight
(`docs/wp/2062-probe/lambda_series.py`), `docs/practice.md`'s rietx row corrected to equal F²
(stale since WP-2315), WP-2311's inherited floor question closed, the new task, and this entry.

*Measured* (`[dev]`, darwin/arm64, a shared machine at load 5-45; each fit is the Pawley fit a
GUI Adopt or typed cell opens: `mode="pawley"`, `plan="mccusker_default"`). Cases: SRM 660c,
11-BM NAC, NAC's cell redescribed monoclinic (β 90.003°), GSAS-II FAP, CPD corundum, zircon
and fluorite, PbSO₄ X-ray (Hill 1992), a synthetic P2₁/c with 13 noise seeds.
- Overlap width (`FWHM_FRAC`; reflections closer than this fraction of a FWHM form a group
  whose split is restrained). At 0.25, 0.35 and 1.0 against 0.5, every cell, zero and width
  row moved under 0.31 esd and every lone intensity under 0.22 esd. Group sums moved under
  1.0 %. The cubic cases hold no group at any value. On the synthetic the cell's rms error
  against its generating cell was 0.85-1.09 esd at every value. Only exact ties (1e-9) cost
  more: 1469 residual evaluations and 777 s on the monoclinic NAC cell, against 131 and
  11-20 s.
- Restraint weight (`LAMBDA`). From 0.01 to 1 every row moved under 0.27 esd. At 10 a cell
  row moved up to 0.96 esd, and at 100 up to 3.1. On the synthetic the mean error of a was
  0.00 esd at 0.1, +0.12 at 1, +0.76 at 10 and +2.36 at 100. Paired seed by seed, a at 1
  sits 0.12 esd above a at 0.1 in 12 of 13 seeds. WP-1459's warm-started ten-pattern FAP
  series converged every pattern at 0.01, 0.1, 1 and 10, with the same cell to the printed
  digit. Its largest off-data intensity was 48, 46, 34 and 9 times the phase median; without
  the ridge it once reached 1.1e12.
- Off-data floor (`FLOOR`; the narrowest the ridge on reflections beyond the scan can be).
  At 1e-6 and 1e3 in counts, and at 1e-6 against 1 with the pattern scaled to a maximum of 1
  (where 1 binds by 9-160×): no cell, zero or width row moved 0.002 esd, no intensity 0.012
  esd.
- The extinction screen on corundum, FAP, PbSO₄, NAC and the synthetic, at every variant of
  all three: no best class, abstention or top-two order moved. Probe 9 (WP-2011's sweep of
  the indexer's validation fit) re-run: 2 of 75 variant runs moved a count, none a status.
- The fast selection on `a4259e445` (`-n auto --dist loadgroup -m "not slow"`, through the
  suite lock): 16 714 passed, 480 skipped, 31 xfailed, 0 failed, 9 min. This session adds
  and removes no test. The later review commit changed audit text, the probes and this
  entry; `tests/test_audit_table.py` and `tests/test_docs_consistency.py` passed on it (85
  passed, 1 skipped).

*Finding: a silent distortion on a pseudo-symmetric cell.* An indexer can offer NAC's cubic
cell as a monoclinic one with β 90.003°. WP-2011 called that cell a routine shortlist member.
Fitted by restrained Pawley at any width 0.25-1.0 and any weight 0.1-10, it lands β
90.065(4)°, 12-19 esd from the cubic 90°, with a − c at −6.5 esd. Nothing at warning level
fires; only info codes do. The unrestrained fit lands β 0.4 esd from 90° and fires
`FLAT_DIRECTION` and `HIGH_CORRELATION`, with a's esd 0.4 Å. Le Bail from the same start, which
a GUI Adopt ran before this WP, lands β 90.0044(24), 1.9 esd from 90°. Pawley from β 90.000
lands 89.989(4), −3.1 esd, so the size depends on the start. The mechanism is not found. NAC
carries an unmodelled CaF₂ impurity, which may matter. No value of either constant removes it,
so it is a new task above, not a reason to change either constant.

*Generality* (the `generality-review` agent's report, pasted unedited; the rows were then
edited to carry the sentences it asked for, and the λ series it asked for was run):

**`rietx.model.forward.PAWLEY_OVERLAP_FWHM_FRAC` (0.5)**

**weak.** On ordinary data the evidence for 0.5 over any other value is strong. The row understates its one failing case. On that case, at every value the row keeps, a user who never asked for Pawley gets a cell 14-17 esd from its truth with no warning. Le Bail, which that site (the GUI's Adopt) ran before WP-2062, lands within 2 esd there. (WP-2062 is the work package that moved every structure-free fit rietx runs unasked to Pawley.)

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "On three default paths: the peak picker's duplicate and unresolved flags, the line screen's testable mask, and since WP-2011 every index_pattern validation … with every structure-free site on Pawley it reaches every fit a GUI Adopt or typed cell opens, every extinction-screen fit and the fit the skill sends an agent to first" (`_audit.py:5136-5148`) | Correct. Reflections whose centres lie within 0.5 of their mean FWHM are grouped (`forward.py:6285`). Each group gets restraint rows that pull its split toward equal F² (`forward.py:4636-4647`). Each group is also a candidate for `PAWLEY_OVERLAP_UNRESOLVED`, an info diagnostic saying "these overlap too strongly to split". That code fires only where a member's relative esd passes `PAWLEY_UNRESOLVED_REL` (`refine.py:11540-11542`). In the extinction screen the value sets how many forbidden lines can be tested. On PbSO₄ that count is 10, 9, 8 and 7 at 0.25, 0.35, 0.5 and 1.0, and the top class's ΔBIC goes −84, −75, −67, −58 (`screen_pbso4.jsonl`). | stated |
| 2. Kind of ambiguity | none (a constant row carries no `ambiguity`) | How the intensity of an unresolved group splits is Rule 1's third kind, since the data cannot settle it. The package regularises the split and flags it. | consistent |
| 3. Case against | "at every value 0.25-1.0 that cell's restrained fit lands beta 90.065(4) deg, 14-17 esd from its cubic truth, where exact ties only lands 0.4 esd from it, so the cell's esd there rests on the restraint" (`_audit.py:5131-5135`) | **Practice dissents.** GSAS-II ties only coincidences the lattice forces, plus pairs within 1e-4 in d in its three lowest Laue classes. TOPAS and MAUD restrain nothing. RIETAN-FP's RWID×FWHM equipartition sits in an optional hybrid step. Source: `docs/practice.md:917-960`, the repository's survey; I did not check the programs themselves. **The failing case is real**, and `fit_nac_pseudo.jsonl` bears out its numbers. The row leaves out three things. (a) At 0.25, 0.5 and 1.0 the only codes are `PAWLEY_OVERLAP_UNRESOLVED` (info, 114-258 groups), `PAWLEY_OFF_DATA_RIDGED` and `CAPILLARY_OFFSET_UNAVAILABLE`, so nothing at warning level fires. With exact ties only, `FLAT_DIRECTION` fires (a warning: a parameter combination the data do not determine), and so does `HIGH_CORRELATION`. The restraint therefore makes an undetermined β look determined. (b) Le Bail on the same cell lands β 90.0044(24), 1.9 esd from 90°, and a 1.6 esd from the cubic fit's 10.2512 Å (`pseudo_lebail.log` line 1). The restrained Pawley fit's a sits 3.5 esd off. On this case, the move from Le Bail to Pawley put the cell further from its reference. (c) From β = 90.000 instead of 90.003, the shipped values land β 89.989(4), −3.1 esd (line 2). The 14-17 esd therefore depends on the start too. No value of this constant is shown to fix the case. WP-2011 called this cell "a routine shortlist member". | real. The failure is stated, but not that it is silent or that the replaced method got it right. |
| 4. Case for | "every cell, zero and width row stays within 0.31 esd of 0.5's, every lone intensity within 0.22 esd, and the 0.5 groups' summed intensity within 1.0 % … the cell's rms error against its generating cell is 0.85-1.09 esd at every value … The extinction screen … keeps every best class, abstention and top-two order … Computed: two equal-width peaks 0.5 FWHM apart have amplitude correlation 0.71 (Gaussian) to 0.80 (Lorentzian)" (`_audit.py:5119-5130`) | Borne out where I checked. I compared exact-ties-only and 1.0 against 0.5 on the FAP, corundum, zircon and PbSO₄ cells, and on the corundum and zircon widths. Every row I checked moved under 0.11 esd. Recomputed from `fit_mono*.jsonl` over the 13 seeds, the mean error of a against the generating cell is −0.02 esd with no grouping and +0.12 at 0.5. The correlations follow from the line shapes: exp(−ln2/2) = 0.707 for two Gaussians and 1/(1 + 0.5²) = 0.80 for two Lorentzians. That places the cut where two equal peaks' amplitudes correlate at 0.7-0.8; it does not derive the cut. Of the five screens, three name a class and two abstain (FAP, PbSO₄) at every value. Cost: exact ties only took 777 s on the pseudo cell, against 11-20 s. | strong on ordinary data |
| 5. Tier | tier 3, "kept at 0.5 (WP-2062, 2026-12-04)" (`_audit.py:5147-5148`) | Tier 3 is right. Near-overlap rules in practice run from none (TOPAS, MAUD), through GSAS-II's 1e-4 in d, to RIETAN-FP's optional RWID (0.35 in its template, 0.05 in a worked example). FullProf clusters at 1.0 FWHM in its output only (`practice.md:919-923`). None restrains at a FWHM fraction by default. Le Bail (2005, p.321) treats reflections nearer than about 0.5 FWHM as discardable for direct methods (`practice.md:942`). The row does not cite this. It is a statement, not a test, so it would not move the tier. No test pins the value's inertness; `tests/` names it only in a comment (`test_peak_picking.py:1075`). Aside: `practice.md:919`'s rietx row still says "toward equal peak intensity". Since WP-2315 the target is equal F². | tier 3 holds |
| 6. Families and reference | "on the floor row's nine cases bar the monoclinic NAC cell" (`_audit.py:5118`) | The three cubic cases (SRM 660c, 11-BM NAC, CPD fluorite) hold no group at any value, so they cannot test this constant. Groups exist on GSAS-II's FAP (lab), the CPD round robin (corundum and zircon: one instrument, two materials, two symmetries), PbSO₄ X-ray (Hill 1992) and rietx's synthetic P2₁/c. That is three real families, at the bar. **References.** The real cases are compared with the 0.5 fit itself. That shows insensitivity and validates nothing. The synthetic has its generating cell, a known truth, but it comes from rietx's own generator. The failing case's reference is the cubic symmetry. **Development data:** none given. All five real families are long-used acceptance data, so they are development data. The picker paths remain unswept, as at WP-2011, which the maintainer ruled on then. | passes at the bar. Development-data status is missing. |
| 7. What records that it fired | none given | `PAWLEY_OVERLAP_UNRESOLVED` names a group only where a member's esd is large. A group that was restrained but whose members came out well determined is recorded nowhere in the result. On the picker, each peak carries its `duplicate_line` and `unresolved_shoulder` flags. In the screen, each class carries its count of testable lines. | partly recorded |
| 8. Approval route | `approved="2026-10-28"` (maintainer) | It sets the threshold of an automatic action: which reflections get the restraint, and on the picker which components leave the line list. It goes to the maintainer whatever my verdict. `approved_by` stays `"maintainer"`. | to the maintainer |

What would change the verdict: the failing-case sentence stating that no warning fires at 0.25-1.0, that Le Bail lands 1.9 esd there, and that the result depends on the start; or a pseudo-symmetric cell on which some value in 0.25-1.0 either warns or lands within 3 esd of its truth.

**`rietx.model.forward.PAWLEY_OVERLAP_LAMBDA` (1.0)**

**weak.** The evidence against values of 10 and above is strong. The row gives no reason for 1.0 over 0.1, and the author's own runs hold two readings where 0.1 does better. λ is the weight of the restraint toward an equal split, and of the off-data ridge (a penalty that pulls toward zero the intensities of reflections centred beyond the scan's end).

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the weight acts only on directions the data do not constrain (an overlapped group's split, and the off-data ridge toward zero)" (`_audit.py:5172-5174`) | Correct (`forward.py:4646, 4652`). It also sets the split's esd, about s/√λ, and through that how many groups `PAWLEY_OVERLAP_UNRESOLVED` names. On the synthetic the flagged reflections number 63, 63, 33 and 10 at λ 0.1, 1, 10 and 100. On FAP the flagged groups fall from 4 to 1 at λ 100. | stated |
| 2. Kind of ambiguity | none (constant row) | As for item 1: a regulariser on a split the data cannot settle. | consistent |
| 3. Case against | "on 11-BM NAC's cell redescribed monoclinic every value 0.1-10 lands beta 90.05-90.07 deg, 12-19 esd from the cubic truth, where the unrestrained fit lands 0.4 esd from it with a's esd 0.4 A against 9e-4" (`_audit.py:5168-5171`) | No surveyed program applies a soft equal-split weight by default. Pawley's (1981) "slack constraints" are known here only through Le Bail (2005) (`practice.md:933`). The raw output adds three readings. **Warning.** On the pseudo cell at λ 0.1, `FLAT_DIRECTION` (warning) and `HIGH_CORRELATION` fire. At 1 and 10 neither does (`fit_nac_pseudo.jsonl` lines 1, 6, 7). **Bias.** Paired seed by seed, a at λ 1 sits +0.12 esd above a at λ 0.1, in 12 of 13 seeds (my computation from `fit_mono*.jsonl`). So the pull toward the equal split that biases a at 10 and 100 is already present at 1, at about a tenth of an esd. **Cost.** On the pseudo cell the fit took 96 Jacobians at 0.1, 131 at 1 and 227 at 10. The row quotes no cost, although WP-2011's review asked for one. | real. The row omits that 0.1 warns where 1 is silent. |
| 4. Case for | "between 0.01 and 1 every cell, zero and width row moves by at most 0.27 esd … 10 biases a by +0.76 esd on average and 100 by +2.36 … 1.0 is the largest value measured that leaves the cell where the data put it" (`_audit.py:5159-5165`, `5179-5181`) | My recomputation matches the 0.76 and 2.36. The mean error of a against the truth is 0.00 esd at 0.1 and +0.12 at 1. At λ 100, PbSO₄'s c moves 1.9 esd and Rwp goes 0.0809 → 0.0835. The upper limit is well placed. Against going toward 0 stands WP-1459's failure without a ridge: one intensity reached 1.45e8 against a median of 81. A λ of 0.1 widens the ridge by √10, about 3.2×, and was not run on the warm-started series where that failure appeared. That is the one unmeasured reason to prefer 1 over 0.1, and the row does not give it. | strong against ≥10. **None given** for 1 over 0.1. |
| 5. Tier | tier 3 (`_audit.py:5150`) | No tier-2 source found. No test pins the value. | tier 3 holds |
| 6. Families and reference | "the nine cases PAWLEY_OFF_DATA_SCALE_FLOOR's row names" (`_audit.py:5157-5158`) | λ acts only where groups or off-data reflections exist. The real families are FAP, CPD and PbSO₄, plus NAC through its off-data ridge. They show insensitivity only. The claim that λ "leaves the cell where the data put it" rests on the one reference that is a truth: rietx's synthetic P2₁/c, one family and development data. **Development data:** none given. | three real families for insensitivity. One synthetic family for bias. |
| 7. What records that it fired | none given | Nothing records λ. Its effect shows only in the esds and in how many groups `PAWLEY_OVERLAP_UNRESOLVED` names. | not recorded |
| 8. Approval route | `approved="2026-10-28"` (maintainer) | It is not a threshold. It is the strength of an action applied wherever a group or an off-data reflection exists, so by the letter a `holds` could be recorded `"checked"`. It does move whether a warning fires: `FLAT_DIRECTION` on the pseudo cell. My verdict is `weak`, so it goes to the maintainer in any case. | to the maintainer |

What would change the verdict: the row weighing 0.1 against 1.0 on the readings where they differ (the paired bias, `FLAT_DIRECTION` on the pseudo cell, the Jacobian counts) and running WP-1459's warm-started FAP series at 0.1. Either 0.1 failing that series, or a stated reason to prefer the larger weight, would make it `holds`.

**`rietx.model.forward.PAWLEY_OFF_DATA_SCALE_FLOOR` (1.0)**

**holds.** The evidence for keeping 1.0 is stronger. Over nine decades, binding by up to 160×, it moved no cell, zero or width by 0.002 esd. The only numbers it sets are ones the package already tells the user not to use.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the off-data ridge is as wide as the phase's largest on-data intensity; the floor of 1 … binds only where that intensity is under 1 or absent" (`_audit.py:5072-5074`) | Correct (`forward.py:4649`). The floor is the narrowest the ridge can be, in the pattern's own intensity units. Where it binds, it sets the ridged intensities and their esds. `PAWLEY_OFF_DATA_RIDGED` tells the user "Do not export or use these intensities" (`refine.py:11591`). | stated |
| 2. Kind of ambiguity | none (constant row) | Holding the ridge at all is Rule 1's first kind: no refiner wants an intensity beyond the data running to 1e8. The floor's value is rietx's own. | consistent |
| 3. Case against | "Failing case: none found; a phase with no on-data reflection at all, where the floor is the whole ridge, is not measured" (`_audit.py:5095-5096`) | A unit dependence remains by construction, since the number is in counts. WP-2311 (the work package that traced the old unit dependence to a start) left a "For Yue" question in WP-2062 § Inherited, line 251: should the floor be relative? The new runs give that question's stakes, and they are none on any quoted number. No surveyed program has an off-data ridge (`practice.md`). The unmeasured case is named. | by construction only. No measured harm. |
| 4. Case for | "the floor at 1e-6 and 1e3 on the counts (1e3 binds wherever the largest on-data intensity is 48-353, six of the nine) and at 1e-6 against 1 with pattern and sigma divided by the maximum (the ridge's scale 0.006-0.11, so 1 binds by 9-160x) moved every cell, zero and width row by under 0.002 esd and every intensity by under 0.012 esd" (`_audit.py:5087-5092`) | The raw output agrees. The largest on-data intensities are 48 (synthetic), 76 (corundum), 257 (PbSO₄) and 292 (FAP). Scaled, they fall to 0.053-0.094. On FAP and corundum, the floor at 1e3 changes the cell in the twelfth figure. The screens and probe 9 (WP-2011's sweep of the indexer's validation fit) did not move. The one change, zircon's unmatched count, is the picker finding 79 peaks against 78, as WP-2311 found. | strong |
| 5. Tier | tier 3 (`_audit.py:5071`) | No program default or citation exists. It is inert enough that an invariance test could place it in the answer-invariant class. No such test exists, so tier 3 stands. | tier 3 holds |
| 6. Families and reference | the nine cases (`_audit.py:5085-5087`) | Off-data reflections exist in 7 of the 9; SRM 660c and fluorite have none. The floor can therefore act on 11-BM NAC (APS synchrotron), FAP (GSAS-II lab), CPD (corundum, zircon) and PbSO₄ (Hill 1992), plus the synthetic. That makes four real families, differing in instrument, intensity scale and range end, which are what the floor depends on. The reference is the shipped fit, so the runs show insensitivity; no independent reference is involved, since the numbers it moves are flagged not to use. **Development data:** none given; all four are. | passes |
| 7. What records that it fired | none given | `PAWLEY_OFF_DATA_RIDGED` names the ridged reflections. Nothing says whether the floor bound. | partly recorded |
| 8. Approval route | `approved="2026-10-28"` (maintainer) | It sets no threshold of a warning or an action. The ridge acts on every off-data reflection whatever the floor, and `PAWLEY_OFF_DATA_RIDGED` fires whenever such reflections exist. This `holds` may be recorded as `approved_by="checked"` with `approved="2026-12-04"`. One loose end: WP-2062 § Inherited still carries WP-2311's "For Yue" question on this constant's form. The WP should either record that item as settled on this measurement, or leave the item with the maintainer. | may be `checked` |

What would change the verdict: a real pattern in units small enough that the floor binds by 1e4× or more, or a phase with no reflection centred on the data, where status, a cell or the ridged intensities move.

*Review* (`/code-review high`). Fixed: the cost figures are residual evaluations, not
Jacobians, in the rows and this entry; the series probe paired each pattern with its
`Refinement` by list position, so it now keys them by the hook's index and counts the calls.
Re-run, the hook fired once per pattern and every number above held. The overlap width's
grounds no longer read as a 2026-12-04 approval. The probe's `scaled` docstring names the
background start it leaves in counts. The weight brief cites Rule 2's test for moved pins in
place of an ad hoc bar. The floor row counts six of the seven cases with off-data
reflections. Its 9-160× is right: the judge's 0.053-0.094 left out NAC (0.0063) and
corundum (0.11).

*Settled by Claude.*
- `PAWLEY_OFF_DATA_SCALE_FLOOR` is approved `"checked"` on 2026-12-04, on the judge's `holds`.
  The audit table's rule allows it, since the floor sets no warning's or action's threshold.
  The alternative was to leave the 2026-10-28 maintainer approval and send it to Yue.
- WP-2311's inherited question (should the floor be relative?) is closed on the measurement
  above. Nine decades of the floor moved no quoted number, so a relative form would change
  nothing a user reads. The alternative was to leave the question with Yue.
- The judge was not dispatched a second time. The row edits add exactly the sentences it named
  as what would change its verdict, and the λ series it asked for. The alternative was a
  second blind review of the edited rows. The pasted `weak` on the overlap width predates
  those sentences.
- A blind `decision-check` (general-purpose Opus following `.claude/agents/decision-check.md`)
  weighed these four calls from their evidence and options. It picked the same option on
  each: three clear calls or leans to settle, the task filing a lean.
- The pseudo-symmetric finding is a task in this WP, not a new WP. It came from this WP's
  switch of the Adopt site from Le Bail to Pawley.

*Decisions for Yue.* Two items need a judgement. The overlap weight gets the full brief.

**1. The overlap weight: keep 1.0, or lower it to 0.1.**

*The decision.* Whether `PAWLEY_OVERLAP_LAMBDA` stays at 1.0 or becomes 0.1. It comes to you
because it changes a default for every Pawley fit, which is now every structure-free fit rietx
runs, and because the generality review returned `weak`.

*Why it matters.* In a Pawley fit each reflection's intensity is its own parameter. Where two
reflections sit closer than half a FWHM, the data fix their summed intensity but barely their
split. rietx adds one soft penalty row per such group, pulling the split toward equal F², and
leaves the sum free. λ is that penalty's weight. The same weight pulls toward zero the
intensities of reflections centred beyond the end of the scan (the off-data ridge), which
otherwise ran to 1e12 in WP-1459. A stronger weight pulls harder toward the equal split, and
that pull leaks into the cell. A user of the default fit would see a cell a tenth of an esd
off at 1, and on a pseudo-symmetric cell no warning at 1 where 0.1 gives one. Importance:
minor.

*Aim.* Accuracy of the cell a structure-free fit reports, and an honest warning when the data
cannot determine it, for anyone who clicks Adopt or types a cell.

*Options.* Dropped: 0.01, which gains nothing measured over 0.1 and loosens the ridge 10×; and
10 or more, which biases the cell by 0.76 esd and up.
- *Keep 1.0.* Nothing changes. Costs a +0.12 esd pull on a (12 of 13 seeds, synthetic only)
  and the silent pseudo-symmetric case. Measured.
- *Lower to 0.1.* Removes that pull (mean error 0.00 esd). On the pseudo-symmetric NAC cell
  `FLAT_DIRECTION` and `HIGH_CORRELATION` fire, in 96 residual evaluations against 131. The ridge is
  3.2× looser. On WP-1459's series every pattern still converged, with off-data intensities
  at most 46× the median against 34× at 1. Every pinned Pawley number with an overlap group
  moves slightly. A weight changes the model, so each moved pin must pass Rule 2's test: no
  further from its reference value than before. Reversible. Measured, except the golden
  moves, which are not run.

*Practice.* From `docs/practice.md`'s survey (2026-11-27), not re-checked: no surveyed program
applies a soft equal-split restraint by default. GSAS-II ties only pairs within 1e-4 in d, and
only in the three lowest Laue classes. TOPAS and MAUD restrain nothing. RIETAN-FP's
equipartition is an optional step. Pawley (1981) introduced "slack constraints", but this
machine holds the paper only through Le Bail (2005). Practice therefore leans toward a weaker
restraint. Both options depart from it.

*Recommendation.* Lean 0.1. The crux is whether a looser off-data ridge risks a runaway that a
0.12 esd pull and a missing warning are worth preventing. The one case built to show a runaway
converged at 0.1, so the crux falls toward 0.1. What would flip it: 0.1 failing a real series
with off-data reflections, or a golden moving further from its reference value.

**2. Re-approve the overlap width at 0.5.** It sets the threshold of an automatic action
(which reflections get the restraint), so its approval is yours whatever the review said. The
review's `weak` was about the row understating the pseudo-symmetric failure, and the row now
states it. No value from 0.25 to 1.0 moved a quoted number on ordinary data, and none fixes
the failure. Exact ties only cost 70× the time there. Recommendation: keep 0.5, clear call.

Also: Pawley (1981), *J. Appl. Cryst.* **14**, 357-361, is not held. With it the row could
cite what the original method weighted, instead of Le Bail's account of it.

*Next*, in order:
1. Yue's rulings on the two items above. A ruling for 0.1 is a one-line value change plus
   re-pinned goldens.
2. The rename (decision 3). Its footprint is in the 5th session's entry, unchanged.
3. The pseudo-symmetric task: does the restraint row mask the flat direction that the
   unrestrained fit reports, and does the CaF₂ impurity drive the distortion? Then decide what
   should fire.
4. Optional, from the 6th session: measure the prefit without its background seed.

### 2026-12-02 (6th session) — site A2's prefit fits Pawley, as ruled

The extinction screen's cell-free prefit now runs `pawley_default` in `SCREEN_MODE`, so every
fit the screen runs is Pawley. Yue ruled option (b) of the 4th session's § Question on
2026-12-02, accepting the abstention at ×1.005 on the synthetic monoclinic case. Every site
(A2, B1, B2, C) has now moved. #1951 merged before this session pushed, so this is
PR #1958, from `main`.

*Done.* `ec39928cd` (the switch: `a2_prefit.patch` applied, the Le Bail partition-cap hand-off
and its test removed; the manual's § The cell it is screened at and § The reference fit is
gated re-measured; the halo protocol and its test moved to a Pawley pre-fit; help and
diagnostic texts that named a Le Bail fit; the gate's audit row; a release fragment),
`4c8b6eded` (the two gate audit rows, after the generality review), this entry.

*Measured* (`[dev]`, darwin/arm64; probes in the session scratchpad, both arms on one tree,
`main` 5e8e6a558 against this branch):
- The eight `tests/test_extinction*.py` files with slow rows: 1 failed, 185 passed, 2
  skipped. The failure was the margin row corundum ×1.015, which abstains now (below). After
  the row moved: every file passes (gate, refine-cell and symbol files 66 passed; halo and
  margin 28 passed).
- A second answer lost, beyond the ruled one: SRM 676a corundum started 1.5 % long. The
  Pawley prefit runs it to 1.87 % long and the screen abstains (`unreliable`, reference 0.83),
  where the Le Bail prefit named `R - c -`. From ×1.005 to ×1.0125 the Pawley prefit lands
  271 ppm short and the screen names `R - c -`. No screen measured returned a wrong class.
  The margin test's true-class row is now ×1.0125 and ×1.015 joins its never-wrong rows.
- The manual's numbers, Pawley prefit against Le Bail on the same tree. Synthetic Si: the
  basin ends between ×1.01 and ×1.015 under both; out of it the reference reads 0.78 (Le Bail
  1.00). SRM 676a ×1.02: 0.87 (1.00). FAP ×0.99: 0.85 (0.95); ×0.98: 0.82 (0.98). NAC ×0.99
  and ×1.02: 0.99 and 1.00 (1.00 and 1.00). PbSO₄ ×1.02: 0.82. Right cells read 0.11-0.16 on
  both. The gate's narrowest margin is now Si's 0.07 above the 0.707 bound.
- PbSO₄ X-ray: from the index cell the Pawley prefit lands within 0.014 % of GSAS-II's
  refined cell, and from ×0.99 on the same cell. Under Le Bail ×0.99 stopped 0.2 % short and
  read 0.26, a cell outside the basin that passed the gate; that miss is gone. Both still
  abstain with `P c - a` ahead of `P c - n` by ΔBIC 17. From an unseeded background the
  Pawley prefit lands on the seeded cell to 3 ppm, and the Le Bail one also ranks as seeded,
  so the manual's "which is why it seeds one" no longer held under either.
- Prefit Rwp is lower under Pawley on every case (corundum 0.149 → 0.135, PbSO₄ ×0.99
  0.208 → 0.079, Si 0.0119 → 0.0104). A whole corundum screen takes 0.3 s either way.
- The fast selection on `ec39928cd` (`-n auto --dist loadgroup -m "not slow"`, through the suite lock): 16 534 passed, 475 skipped, 31 xfailed, 0 failed, 9 min. This session adds no test and removes one
  (the prefit-cap test); the FAP widths test lost its five nudge rows to one monkeypatched
  row (−4).

*Review* (`/code-review high`). Fixed: the gate's audit row and `EXTINCTION_SCREEN_UNRELIABLE`'s
row re-measured under the Pawley prefit (the generality-review agent checked both); the
unreliable suggestion and two help entries that still named a Le Bail fit; the GUI comment;
the prefit comment now states the ruling's result; the cost note re-measured; the FAP
widths test, whose W-at-bound mechanism the Pawley prefit no longer reaches (W 0.035 deg²),
now empties the reference table itself so the gate-before-empty order stays pinned; one
range and one basin quoted two ways. Declined: forwarding `STAGE_MAX_ITER` from the prefit
(the brief removed the Le Bail cap hand-off, and the Le Bail prefit never forwarded the LM
cap either; no measured prefit raised it); a "duplicate assert" in the gate test, which is
two different assertions.

*Settled by Claude.*
- The prefit keeps its background seed. No Pawley measurement needs it, and none was made
  of dropping it on the eleven screens. The docstrings now say it is carried over. The
  alternative was to drop it, which changes a default with no measurement behind it.
- `INDEXING_THRESHOLDS_VERSION` stays 1.12. Its comment says any observable change bumps
  it once per release cycle, but WP-2076's margin and this WP's earlier sites changed screen
  and validation answers after v1.12.0 and v1.13.0 without a bump, and the field documents
  gates and vocabularies, neither of which moved here. The alternative was a 1.13 bump with
  a note.
- The halo protocol (the manual's and the test's caller-run pre-fit) moved to Pawley with
  the prefit, under the 2026-11-30 "Pawley everywhere" ruling. Both halo rows still pass.

*Next*, in order:
1. The rename (decision 3). Its footprint is in the 5th session's entry, unchanged.
2. The three tier-3 Pawley constants with the generality review. B1 and B2 already reach
   users who never asked for Pawley, and A2 now does too.
3. Optional: measure the prefit without its background seed on the eleven screens, and drop
   the seed if nothing moves.

### 2026-12-02 (5th session) — the 4th session's sites reviewed; tutorials 01 and 03 fit Pawley

The review the 4th session owed found no code defect in B1, B2 or the NAC walkthrough. It
found six stale sentences, and five are fixed. Tutorials 01 and 03 now check the cell with a
Pawley fit, which finishes site C apart from tutorial 03's file name. That name belongs to
the rename (decision 3), which is next and untouched. A2's prefit still waits on Yue (§
Question in the 4th session's entry). This is still PR #1951, stacked on #1927.

*Done.* `85161e952` (review fixes), `43539df86` and `92bb9cb86` (tutorials 01 and 03, notebook 02's
first line, the tutorial tables in `examples/tutorials/README.md` and the manual, and 06's row
there, which still said Le Bail).

*Review* (`/code-review high --fix 62901a261..1d69cd7cb`). Fixed:
- `gui/CLAUDE.md`'s second typed-cell rule still said "a typed cell gives Le Bail".
- `reference/history.md` quoted the walkthrough's Le Bail node in four places. It now quotes
  the Pawley node, measured on the current run: 129 refined intensities, 43 paths differing
  from the last node (21 of them CaF₂), and `TreeHeader.plan` holding `pawley_default`'s
  five stages.
- `reference/report.md` sized the walkthrough's Le Bail report. Measured now: the Pawley
  report is 43 kB of JSON and the Rietveld report 121 kB. The page said 85 kB for the
  latter. Nothing measured says when it grew.
- `examples/nac_11bm.py`'s docstring called it the v0.1 acceptance under Pawley. It now says
  v0.1's acceptance ran Le Bail.
- Three vitest stubs of `POST /api/index/adopt` answered `mode: "lebail"` to a request with
  no mode. The reviewer skipped them as costing a dist rebuild. They are fixed and the dist is
  rebuilt, since the GUI gates ran anyway.
- `first-fit.md` sent the reader from a Pawley paragraph to tutorial 03, which fitted Le
  Bail. Fixed by moving tutorial 03.

Declined: none. The reviewer left `report.md:245`, `:425` and `parameter-table.md:450`
alone, because each describes a Le Bail fit of NAC in its own right, not the walkthrough.

*Settled by Claude.*
- Tutorial 01 drops its keep-the-best-pass section rather than rewriting it for Pawley. The
  section taught Le Bail's alternation. A Pawley refit on FAP ran one `warm_refit` stage and
  moved Rwp by less than 1e-4 (0.0820 to 0.081985), so there is no pass to choose. The history
  and `checkout` it introduced stay. The alternative was to keep the section and show that
  the refit changes nothing.
- Tutorial 01 keeps its background start at the 5th percentile, with a new reason. From a
  zero start the Pawley fit reaches the same Rwp (0.081983 against 0.081985) and the same
  diagnostic codes. The start now serves the before-the-fit plots.
- Tutorial 03 keeps its file name `03_peaks_indexing_lebail` until the rename. Decision 3
  lists that name, and `docs_versions.RETIRED` redirects only the old tree, so the rename
  needs a redirect of its own.

*Measured* (`[dev]`, darwin/arm64; probes and logs in `~/.cache/ghostshift/rietx/wp-2062-sites-3/`,
outside the tree):
- Tutorial 01 under Pawley (`tut01_probe.py`): Rwp 0.0820, GoF 1.49, 2.2 s. Ten
  diagnostic rows: `RESOLUTION_UNCONSTRAINED` and `PATTERN_UNDERSAMPLED` (warnings), six
  `PAWLEY_OVERLAP_UNRESOLVED`, one `PAWLEY_OFF_DATA_RIDGED`, one `CONSTRAINT_ACTIVE`. The
  largest misfit is still on the strongest peaks near 32°. The table has 15 rows and no atom,
  since Pawley holds every atom.
- Tutorial 03 under Pawley (`tut03_probe.py`): Rwp 0.0437, GoF 1.04. Five
  `PAWLEY_OVERLAP_UNRESOLVED` rows and one `PAWLEY_OFF_DATA_RIDGED`, no warning. Against the
  pattern's own instrument (W 0.004, X 0.05, no Y) the fit gives W 0.0045(3), X 0.048(1),
  Y 0.005(3). Le Bail's Y had been −0.020(6), 3.4 esds from zero. The cell is within
  0.0001 Å of the CIF's on each axis, in the candidate's order of axes. A second fit moves Rwp by 4e-6.
- GUI: vitest 1090 passed (73 files); svelte-check 0 errors, 0 warnings over 512 files; dist
  rebuilt (node v24.22.1). `test_gui_dist`, `test_gui_peaks`, `test_docs_consistency`: 92
  passed, 1 skipped.
- GUI browser files (`tests/test_gui_*_browser.py`, seven files, playwright 1.65.3 installed
  in the venv for this run only): 75 passed.
- `tests/test_tutorials.py`, every row but the executions of 02b, 03b, 04, 05 and 06: 33
  passed.
- The fast selection on `43539df86` (`-n auto --dist loadgroup -m "not slow"`, through the
  suite lock, playwright removed): 1 failed, 16 511 passed, 475 skipped, 31 xfailed, 24 min. The failure was the manual's 50 000-character cap on tutorial 03's rendered page, 2 620 over. The Pawley result's notebook form prints each diagnostic's explanation under its row, so five `PAWLEY_OVERLAP_UNRESOLVED` rows added 5.6k characters where Le Bail's result had none. The notebook now prints the summary and the five parameter rows its prose discusses. The page-contract test and `tests/test_tutorials.py` then pass: 32 passed. This session adds no test.
- Lint as CI runs it: ruff, `ruff format --check examples/tutorials`, `skill_caps`,
  `skill_surface`, `audit_delta`, `code_references --delta` and `rulebook_limits` exit 0.
  Vale: 0 errors (295 warnings, none on a line this session wrote). `tests.reader_output`
  exits 0.

*Seen, not fixed.* `RefinementResult._repr_html_` repeats one code's explanation under every row of that code, five times over on tutorial 03. A display change moves every notebook's output, so it is a WP of its own, not this one's.

*Next*, in order:
1. Yue's answer on A2's prefit (the 4th session's § Question). Unchanged.
2. The rename (decision 3). Its footprint, counted on `43539df86`: the five public names
   (`LeBailValidation`, `CellCandidate.lebail`, `CandidateEvidence.lebail_status` and
   `.lebail_rwp`, `indexing.validate_by_lebail`) and the label appear in 38 files outside
   the notebooks; `CellCandidate.lebail` alone in 26, among them the GUI's wire
   (`gui/src/next/Candidates.svelte`, `lib/peaks.ts`, `lib/statusbar.ts`, `Peaks.svelte`,
   `App.svelte`), so a dist rebuild. No renamed name is stored: the GUI holds the indexing
   result in memory (`GuiSession._index_result`) and `schemas/migrate.py` has no `lebail`
   read point. Two mechanisms are missing and need building with it. `Base.__getattr__`
   answers a missing field by spelling distance, which will not find a renamed field, and
   `rietx.indexing` has no module `__getattr__`. `rietx.__init__._TOP_LEVEL_HINTS` is the
   precedent for a removed top-level name. Tutorial 03's file rename needs a redirect beside
   `docs_versions.RETIRED`, which covers only the old tree. The names are Claude's call under
   Rules 4 and 5. Decision 3 names the field's term, whole powder pattern decomposition.
3. The three tier-3 Pawley constants with the generality review. B1 and B2 now reach users
   who never asked for Pawley, so the trigger has fired.

### 2026-12-02 (4th session) — sites B1, B2 and part of C move to Pawley; A2's prefit loses one class and goes to Yue

Three of the four sites now hand a user Pawley where they handed Le Bail. In the GUI,
`Adopt` on an indexing candidate now sets the project to Pawley unless the request says
`lebail` (site B1). The new-project wizard makes a typed cell a Pawley project (site B2), and the
committed GUI dist is rebuilt. Part of site C moved too: the NAC walkthrough
(`examples/nac_11bm.py`), the first-fit page's "Pawley before Rietveld" section, the README
and tutorial 06 now fit Pawley first. On NAC the Pawley report still flags the three CaF₂
lines at 7.52°, 12.30° and 14.43°, each above 100σ, which is the walkthrough's point. This is
still PR #1951, stacked on #1927.

The exchange scan's cost is now measured (next action 2). On the extinction screen it adds
0.1-0.4 s a screen, 15-20 % of the screen's time, and changes no ranking. On FAP's Pawley
fit it fires the report's exchange clause twice, as a Rietveld fit there would. Nothing was
tuned. Site A2's prefit, measured Le Bail against Pawley on WP-2076's eleven screens, loses
one correct class, so under the 2026-11-23 record it comes to Yue (§ Question below). The
change is written and set aside as a patch.

*Done.* `62901a261` (next action 1 marked done, citing the unseen-phase entry), `966425281`
(B1: `POST /api/index/adopt` defaults to `pawley`; GUI manual rows), `575fd5555` (B2:
`wizard.modeFor`, the Peaks panel's tooltips, `App.test.ts`, dist rebuilt), `fc1d12772` (C:
NAC walkthrough, first-fit page, README, the impurity-peak and nac-fit figures redrawn),
`1d69cd7cb` (C: tutorial 06).

*Settled by Claude.*
- B1 and B2 follow decision 1 (2026-11-01) and the 2026-11-23 ruling. Nothing new is decided.
- The first-fit page keeps one sentence naming `mode="lebail"` as the other structure-free
  fit, since the mode stays. The alternative was to drop Le Bail from the page.
- The geometry-esd figure was not redrawn. Its page quotes numbers (`derived.md:130`,
  `correlations.md:80`) this session did not re-measure, and it is not a "Le Bail first" page.

*Measured* (`[dev]`, darwin/arm64; scripts and logs in
`~/.cache/ghostshift/rietx/wp-2062-sites-2/`, outside the tree):
- The NAC walkthrough under Pawley: Pawley Rwp 0.1348 (Le Bail printed 0.1436), a =
  10.251213 Å on both. The Rietveld fit after it: Rwp 0.0933, a = 10.251216(40) Å, as the
  README already quoted. Unmatched observed peaks at the CaF₂ lines: 7.52° at 110σ, 12.30° at
  112σ, 14.43° at 108σ (`nac_unmatched.py`).
- GUI: vitest 1090 tests, 1 failure before the App test was updated, then `App.test.ts` 222
  passed; svelte-check 0 errors. `test_gui_peaks`, `test_gui_dist`, `test_gui_manual` 46 passed.
- Next action 2, the exchange scan (`exchange_cost.py`, run twice per tree through the suite
  lock; old = #1927's tree `aa28edd13`, new = this branch). The eleven extinction screens of
  the 2nd session: same status, best class and top-four order on all eleven. The scan ran
  6-16 times a screen (once per scored Pawley fit) and cost 0.10 s a screen on corundum,
  0.38-0.42 s on FAP and 0.14-0.19 s on the monoclinic cell: 2.2 s over the eleven, one
  forward evaluation per call. Whole screens took 12.7 s old against 15.0 s new on the
  quieter repeat (+18 %); per screen +0.1 s corundum, +0.4 s FAP, +0.2 s monoclinic. A
  reader waits that much longer per screen; no answer moves.
- Clause counts on `pawley_default` fits. FAP.XRA: two exchange rows, both R² ≥ 0.9 and both
  firing (held displacement R² 1.000 and transparency R² 0.984 against zero shift, fitted at
  148σ from 0), so the summary clause fires. 11-BM NAC (Debye-Scherrer) and the cross-phase
  fixture: no row, no clause. #1927's tree: no row on any, since its scan returned nothing.
- Dense check on FAP: the sparse projection agrees with a dense least squares on the whole
  block to 2e-14 relative, and R² to 4e-7. Dropping the 10 of 206 intensities that sit on
  their zero bound lowers any R² by at most 2.5e-4, so the bound does not overstate it.
- The fast selection on `1d69cd7cb` (`-n auto --dist loadgroup -m "not slow"`, through the
  suite lock): 1 failed, 16 511 passed, 475 skipped, 31 xfailed, 16 min. The failure was the
  manual's 50 000-character page cap on `gui-guide.md`, 16 over after the Adopt row; the row
  was shortened and `test_manual.py`'s page-contract test passes. This session adds no test.
- Lint as CI runs it: ruff, `ruff format --check examples/tutorials`, `skill_caps`,
  `skill_surface`, `audit_delta`, `code_references --delta` and `rulebook_limits` exit 0
  (`gui/CLAUDE.md` trimmed back under its budget). Vale: 0 errors. `tests.reader_output`
  exits 0.

- Site A2's prefit (`a2_prefit.py`, both arms on this branch, the Pawley arm with
  `a2_prefit.patch` applied, through the suite lock). WP-2076's eleven screens, `refine_cell`
  at its default. Ten keep their status, best class and top-four order. One loses its answer:

  | screen | Le Bail prefit: answer, prefit cell off by | Pawley prefit: answer, prefit cell off by |
  |---|---|---|
  | corundum ×0.995/×1/×1.005 | `R - c -`, −290 to −250 ppm | `R - c -`, −271 to −233 ppm |
  | FAP ×0.995/×1/×1.005 | None, −165 to −170 ppm | None, −165 to −167 ppm |
  | synthetic P 1 21/c 1 ×0.995 | None (`unreliable`), up to −13 230 ppm | None (`unreliable`), up to −6 200 ppm |
  | synthetic ×1 | `P 1 21/c 1`, ≤ 11 ppm | `P 1 21/c 1`, ≤ 13 ppm |
  | **synthetic ×1.005** | **`P 1 21/c 1`, ΔBIC −126.6, +1 240 to +1 640 ppm** | **None (`unreliable`), +3 170 to +6 200 ppm** |
  | PbSO₄ ×0.99 | None, −2 880 to −3 920 ppm | None, −710 to −1 920 ppm |
  | PbSO₄ ×1 | None, −750 to −1 890 ppm | None, −710 to −1 920 ppm |

  The prefit's Rwp is lower under Pawley on every screen (corundum 0.149 → 0.135, PbSO₄ ×0.99
  0.208 → 0.079). Wall time is equal within 15 %. PbSO₄'s cells are against the index cell,
  itself 0.1-0.2 % long.

*Question for Yue: the extinction screen's cell-free prefit.*

1. **The decision.** Whether the extinction screen's first fit, the one that refines the
   cell before any class is compared, moves from Le Bail to Pawley. It comes to you because
   the 2026-11-23 record sends a lost ranking back, and it changes what
   `determine_extinction_symbol` does for every caller.
2. **Why it matters.** The screen ranks extinction classes (the space-group families a
   powder can tell apart) by fitting each one at a shared cell and comparing χ². That cell
   comes from the prefit, which frees the cell from the caller's candidate. Every fit the
   screen compares is already Pawley (WP-2076). Only the prefit is still Le Bail. Its job is
   to pull a candidate cell that is a few tenths of a percent off back to the right one, so
   its basin decides which starts still reach an answer. Measured above: on a synthetic
   monoclinic pattern started 0.5 % long, the Le Bail prefit lands 0.12-0.16 % off and the
   screen names the true class `P 1 21/c 1`. The Pawley prefit lands 0.3-0.6 % off, the
   reference fit fails its gate, and the screen abstains (status `unreliable`, no pick).
   A user sees "no answer" where they had the right one. It never gives a wrong class. On
   PbSO₄ started 1 % short the Pawley prefit lands four times closer, but the answer is
   None either way. Importance: moderate. The GUI's Peaks panel and every agent calling the
   screen meet it, and only on candidate cells off by about 0.5 % or more.
3. **Aim.** Correct class answers for the candidate cells an indexing run hands the
   screen, for GUI users and agents. Consistency with your "Pawley everywhere" ruling serves people who learn
   one method.
4. **Options.**
   - (a) Keep the prefit on Le Bail; do nothing. The screen keeps one Le Bail fit, and
     the manual says so already. Free, and reversible later.
   - (b) Move it to Pawley (the patch). One method in the whole screen. Costs the measured
     answer at ×1.005 and gains the PbSO₄ ×0.99 cell. Reversible.
   - Dropped: Pawley with a Le Bail retry when the reference fails its gate. It is a second
     mechanism for a single measured case, and Rule 5 says build nothing before a case
     needs it.
5. **Practice** (recall, not checked this session). TOPAS defaults to Pawley for
   structure-free fits. ExtSym (David and co-workers) scores extinction symbols from a
   Pawley fit's intensities. Neither says which method should refine a poor starting cell.
   GSAS-II and FullProf have no comparable screen.
6. **Recommendation.** Lean (a). The crux is which fit has the wider basin for an
   off cell, because that is the prefit's only job. On the one case that separates them
   Le Bail's is wider, and the other ten tie. (b) wins on consistency, a value your
   2026-11-30 ruling weighed for prose, not for a convergence basin. A real pattern where the
   Le Bail prefit loses a class that a Pawley prefit keeps would flip it.

*Next*, in order:
1. Your answer on the prefit. Under (a), tick A2 as done with the prefit on Le Bail.
   Under (b): apply `a2_prefit.patch` (the prefit runs
   `pawley_default` in `SCREEN_MODE`; the prefit-cap hand-off and its test go, since a Pawley
   prefit has no partition), run the eight `tests/test_extinction*.py` files with the slow
   rows, and re-measure the prefit cells and gate values `extinction.md:109-115` quotes.
2. `/code-review high` on this session's code (B1, B2, the NAC walkthrough), which this
   session did not run before handing off at its context limit.
3. The rest of C: tutorial 01 (its "keep the best pass" section is Le Bail-only and needs
   rewriting from a Pawley run) and tutorial 03. Then the rename (decision 3). No renamed
   name is in a stored document (indexing results are never written to a project), so it is a
   reader-output change for the PR body. Then the three tier-3 Pawley constants.

### 2026-12-02 (3rd session) — the first-stage phase-support check is measured: no regression

The review of the stacked PR #1951 suspected PR #1927 of a regression. Its first Pawley stage
reads the flat intensity start in the unseen-phase test (`_hold_unsupported_phases` and the
cell windows, both on `CompiledModel.phase_support`). An absent phase would then look seen and
its cell would walk where main held it. The code path is as described: the screen reads the
hkl intensities, flat on this branch and a 3-cycle Le Bail partition on main. The regression is
not real. Main's partition also calls every phase seen, so main holds nothing there either.
This agrees with `test_an_extracted_phase_is_not_unsupported_and_is_not_held`, which pins that
an extracted phase is never held.

*Measured* (`[dev]`, darwin/arm64; `unseen.py`, `new.json`, `old.json` in
`~/.cache/ghostshift/rietx/wp-2062-unseen/`, outside the tree; old = origin/main `f315b1311`,
new = this branch at `4771b82fc`; both trees in one run through the suite lock). Six cases
in Pawley mode. Three are synthetic LaB6 with a LaB6 copy at a = 5.2 Å, planted at scale ratio
0, 0.02 and 0.005. The absent case is run twice, from the preset's zero instrument and from the
true one. Two are real CPD round-robin patterns over 15-90°: cpd-4 with fluorite added though
absent, and cpd-1a, whose corundum is 1.15 wt %. Three plans per case: `pawley_default`, one
stage freeing background, zero, cells and W, and the refit a second `fit()` runs
(`refit="single"`, intensities not carried).
- Stage-start screen of the watched phase, the 3σ threshold beside it: flat start 466-3707σ,
  main's seed 171-1302σ. Every phase of every case passes on both trees.
- `StageResult.held`, `collapsed` and `released` are empty for every stage of every run on
  both trees. `PHASE_UNCONSTRAINED` fires in none.
- `pawley_default`: Rwp, iteration count and the watched cell equal at printed precision in
  all six cases.
- Drift of the absent cell from its start, in its final esd, new against old. Synthetic absent:
  default -6.5 / -6.5, one stage +0.30 / +0.30, refit -4.8 / -4.7. Fluorite in cpd-4: default
  +6.0 / +6.0, one stage -3.6 / -3.6, refit +4.9 / +4.9. So the absent cell walks 4-6 esd on
  both trees. That is main's rule for an extracted phase, unchanged by #1927.
- One landing differs. The calibrated absent case under the one-stage plan puts the absent
  cell at +0.17 esd on this branch and -4.9 esd on main, at equal Rwp (0.0417). It is a
  noise-fitted direction, and neither tree holds it.
- The refit costs fewer iterations from the flat start: 3 against 25 (synthetic absent), 6
  against 9 (cpd-4), 5 against 5 (cpd-1a). Rwp equal in each.

*Next* is the 2nd session's list. The sites PR #1951 can drop its item on this check.

### 2026-12-02 (3rd session) — Pawley's last known bugs fixed: the exchange check, the rival fits, two phases' shared lines

Every Pawley bug the 2026-11-01 ruling listed before the sites move is now fixed. A Pawley fit
now runs the check that asks whether a held parameter could be traded for a free one, such as a
zero shift for a specimen displacement. The follow-up experiment that fits each member alone
runs in Pawley too, and on a displaced specimen it recovers the planted displacement. When two
phases put a reflection at the same 2θ, the split between them was arbitrary and unnamed. One
member often sat at zero. The fit now names those reflections and says their sum is a datum for
neither phase. The flat starting intensity's floor of one count now has an audit row and a
test, measured on three patterns. Nothing in a Rietveld fit changed.
The sites themselves (A2's prefit, B1, B2, the rest of C) and the rename are untouched. This
PR, #1951, is stacked on #1927 and merges after it.

*Done.* `8afb12482` (the Hamilton-count item ticked: WP-2076 did it, PR #1460), `31f7266a5`
(the exchange scan and `compare_rivals` in Pawley), `fca1e948b` (the flat start's floor lifted
to `forward.HKL_INTENSITY_START_FLOOR` and `flat_intensity_start`, shared with report layer 0's
Le Bail gap, which carried the same inline literal; audit row; test), `c5fc498eb` (cross-phase
coincidences flagged: `PawleyBlock.cross_groups` feeds `PAWLEY_OVERLAP_UNRESOLVED`, help entry
amended), `9862db666` (review fixes), `7972e487e` (the judge's fixes).

*Settled by Claude.*
- Cross-phase coincidences are flagged, not restrained, under Rule 1 (a report, kind 3). Two
  phases' F² share no equal-split target, so a restraint would invent a split; every member's
  esd already exceeded its pair's sum. Practice: TOPAS and MAUD restrain no overlaps
  automatically, and GSAS-II ties only within one phase's Laue class (`docs/practice.md`
  :920-924). The alternative is a restraint across phases, which no surveyed program uses.
- The exchange scan's span in Pawley is the free columns plus the whole intensity block, its
  restraint rows included: the system the solve minimised. The intensity block is projected out
  first through its sparse normal matrix (Frisch-Waugh), which is exact. The alternative, a
  dense QR of up to 1 668 intensity columns, was not built, since it would cost more than a
  solve's last step on NAC.

*Measured* (`[dev]`, darwin/arm64; scripts and logs in `~/.cache/ghostshift/rietx/wp-2062-sites/`,
outside the tree):
- The flat start's floor (`start_floor.py`, run through the suite lock): a one-stage Pawley fit
  (background, zero, cell, widths), pattern, σ and background divided by the maximum count,
  floor binding against floor at 1e-30, both against counts. Synthetic FAP, real FAP.XRA (four
  overlap groups) and 11-BM NAC: Rwp equal to 1e-6, every parameter within 8e-4, 7e-4 and 2e-3
  esd. On NAC the binding floor took 55 iterations against 21. On NAC the ridged off-data
  intensities sit near 550× the on-data median in all three arms, so the start is not the
  cause; that is `PAWLEY_OFF_DATA_SCALE_FLOOR`'s ridge, a width of the phase's largest
  intensity.
- Cross-phase probe (`cross_phase.py`): LaB6 plus a cubic phase at a·√(3/2), nine coincident
  pairs, each sum fitted, one member at zero in six, every member's esd above its pair's sum, no
  diagnostic before the change.
- Tests: the fast selection on `7972e487e` (`-n auto --dist loadgroup -m "not slow"`, through the suite lock): 16 512 passed, 475 skipped, 31 xfailed, 0 failed, 17 min. This branch adds three tests (four cases: 0.99 s, 0.86 s, 0.58 s from the junit) and replaces the Pawley refusal test, so the fast count moves by +3 against #1927's tree, not run here. The touched files on the final tree: `test_pawley`, `test_audit_table`, `test_help` 79 passed; the rival and exchange tests 7 passed. The full suite did not run: nothing here moves a measured number on the acceptance suites.

*Review* (`/code-review high --fix`): eight findings, five fixed (one reflection reported twice
when a cross group held a phase's own group; a NaN column given R² = NaN; seed wording in two
docstrings; the chosen-value tag; blank lines). Three declined, carried below: finding 2 is next
action 1; finding 3 (`compare_rivals` with `history=False` starts both rivals flat, since
`Refinement._trial` carries no intensities without history) lies in `_trial`, shared with Le
Bail trials and `predict_then_verify`; finding 8 (the cold Pawley `suggest` probe now settles
its partition, up to 25 000 cycles, where the seed ran 3) is a cost question #1927 introduced
and should time on NAC.

*Generality* (the `generality-review` judge's report, condensed by the author; each verdict and
reason kept):

> **1. `HKL_INTENSITY_START_FLOOR` (new, tier 3). First pass: weak.** Tier 3 is right: on a
> first stage the start is also each overlap group's restraint scale, in counts where the floor
> binds; 1.0 sits between TOPAS's start of 1 and GSAS-II's of 100, and no refiner was found who
> would start elsewhere. Three errors: the test's floor-off arm never reaches the ridge (both
> scaled ridges are `PAWLEY_OFF_DATA_SCALE_FLOOR`'s 1.0); the named failing case was that
> constant's; "against counts" overstated the Cu-LaB6 and screen records, which compared the
> seed with the flat start and old tree with new. All families development data; the reference
> verifies unit-independence and validates nothing. **Re-judged after the fixes and the real
> FAP and NAC runs: holds.** FAP.XRA's four groups reach the group-scale path; NAC's 55
> iterations against 21 is the floor's own failing case, a cost. The judge's agreement stands as
> the approval. Text fix: the families differ in real or simulated counts and groups, not
> material.
>
> **2. `PAWLEY_OVERLAP_FWHM_FRAC` (grounds changed): holds.** Low stakes: in the new use it picks
> which groups an info flag tests, and `PAWLEY_UNRESOLVED_REL` (0.3, unaudited) decides the
> firing. 0.5 sits inside report-clustering practice: FullProf's `.int` 1.0 × FWHM, RIETAN-FP
> 0.35, Le Bail (2005) about 0.5 (`practice.md:922-942`). Evidence is one fixture of exact
> coincidences. First pass found a double report on a partial overlap; after the fix, one edge
> remained, an own group bridging two cross groups. *Would change it:* a near-coincidence
> fixture with phases of different widths.
>
> **3. Flag, never restrain: holds.** Kind 3: the split depends on two structures the pattern
> does not hold. No program found restrains across phases. Defect: the suggestion "use the
> group's summed intensity as the datum" printed on a cross group, whose sum is a datum for
> neither phase. Re-judged after the fix: holds; one call site, so the suggestion row's count
> stands.
>
> **4. Exchange scan in Pawley: weak.** The span is right and Frisch-Waugh is exact on it. Not
> checked: intensities on their zero bound count as free both ways, overstating R²; the
> docstring claimed restraint rows keep every split regular, false for cross groups and
> row-less phases; the scan now runs on every Pawley fit's last stage, the screen's class fits
> and `index_pattern` validations included, with no cost given; the report can now print "This
> fit cannot tell which is physical" on Pawley fits, resting on `EXCHANGEABLE_MIN_R2` (0.9) and
> `EXCHANGE_PARTNER_MIN_SIGNIFICANCE` (5), both unaudited. *Would change it:* the scan on the
> cross-phase fixture against a dense QR; time per class fit, old tree against new; clause
> counts on Pawley fits of FAP and NAC.

Author's answers. Item 1: errors a-c fixed, real FAP and NAC measured, the wording fixed, row
approved as checked. Item 2: bridged cross groups now merge into one. Item 3: own suggestion
text. Item 4: docstring corrected; the cost, the clause counts and the dense-QR check are next
action 2.

*Next*, in order:
1. Before any site moves, measure the review's finding 2 from #1927: on a first Pawley stage the
   unseen-phase test (`_hold_unsupported_phases`, the cell windows of `least_squares.py:4077,
   4201`) reads the flat start, so every phase looks seen. Build a two-phase Pawley plan whose
   first stage frees both cells, one phase absent. If its cell walks before the answer-time
   hold catches it, skip the significance test on an uncarried stage.
   *Done, no regression (the entry "the first-stage phase-support check is measured", above).*
   Six cases, three plans each, both trees. The stage-start screen passed every phase: the flat
   start at 466-3707σ, main's Le Bail seed at 171-1302σ, against a 3σ threshold. No stage held,
   collapsed or released a phase on either tree. An absent cell drifts 4-6 esd on both trees,
   which is main's rule for an extracted phase. `pawley_default` gave equal Rwp, iterations and
   cell in all six. Nothing to change.
2. The exchange scan's cost and reach in Pawley, which this session did not time: per
   extinction-screen class fit, old tree against new, and the number of exchange clauses on
   Pawley fits of FAP and NAC. Also check the scan on the cross-phase fixture against a dense QR
   projection, and whether intensities on their zero bound overstate R².
3. Site A2's prefit: measure Le Bail against Pawley on the eleven screens (§ Decisions,
   2026-11-23). A lost ranking goes back to Yue.
4. B1, B2 (with a rebuilt GUI dist), C's manual pages, tutorials, `examples/nac_11bm.py` and
   README, then the rename (decision 3), then the three tier-3 Pawley constants.

### 2026-12-02 (2nd session) — the two owed checks pass, and a cold Pawley suggestion is repaired

The two checks owed before merge are done. With the Le Bail seed gone, the extinction screen
reaches the same class, with the same ranking, on all eleven screens tried, and a joint
two-histogram Pawley fit lands on the same answer in the same number of steps. The review
found one real regression, and it is fixed. Asked which parameter to free next before any
Pawley fit, `suggest` scored every candidate against peaks of equal height. On the lab
fluorapatite (FAP) and 11-BM NAC patterns it then returned an empty list, which reads as a
converged fit. It now partitions the data first, as the Le Bail probe does, and gives main's
list in main's order. The skill now says a held Pawley profile carries the specimen's
broadening, so no size or strain is quoted after the hold. PR #1927 is ready for review.

*Done.* `4a686eadf` (origin/main merged), `d663e799b` (item 4: SKILL.md §2 rule 4 gains "The
held widths include the specimen's broadening, and no later fit warns. Quote no size or
strain."; the Pawley paragraph trimmed to pay for it; SKILL.md 16 997 of its 17 000 B budget),
`99825b09d` (the review's text fixes: `lebail_cycles` help, `StageSpec`/`Stage` text, the
`lebail_update` docstring and the Theory page no longer describe a Pawley seed; judging.md,
batch.md and the api index point at the renumbered SKILL.md steps; the cross-backend
stage-boundary helper drops its second restraint build), `942bf97d9` (the cold Pawley probe
partitions before it scores, with a test), `e97d62bc9` (the generality judge's fixes).

*Item 4, settled by Claude under the skill's placement rule (root CLAUDE.md, WP-1338).* The
held Rietveld fit stays silent because `RESOLUTION_UNCONSTRAINED` fires only on widths the
stage can move. The package cannot tell a profile held from a calibration
(`load_instrument_profile`) from one held after a Pawley fit, since neither records where its
values came from. So no diagnostic can carry the caveat without new provenance, and the skill
sentence is the cheapest place that holds it. The alternative is that provenance: the held
fit would then warn itself. No reader output changed (`tests.reader_output` exit 0).

*Measured* (`[dev]`, darwin/arm64; scripts, logs and JSON in
`~/.cache/ghostshift/rietx/wp-2062/`, outside the tree; each comparison run alone through the
suite lock, old tree = origin/main `f315b1311`, new = this branch at `4a686eadf` or `942bf97d9`):
- Item 1, the extinction screen (`screens_compare.py`): corundum, FAP and a synthetic
  monoclinic cell at cell factors 0.995, 1.0 and 1.005 in counts, plus corundum and the
  monoclinic cell with pattern, σ and background divided by the maximum count. Same status,
  same best class and same ranking on all eleven. The largest change in any candidate's ΔBIC
  is 0.15, on gaps of about 21. The max-1 rows behave as the counts rows do, so the start's
  1.0 floor stays as it is.
- Item 1, a joint two-histogram Pawley fit (`tests/test_multi_histogram`'s synthetic pair): Rwp
  equal to 5e-12, cell a equal to 1.5e-5 esd, iterations per stage [2, 20, 13, 10, 2] on both.
- The cold `suggest(mode="pawley")` (`suggest_compare.py`, a fresh `Refinement`): main gives
  χ²_red 408 and 8 groups on FAP (top: sample transparency), 17 006 and 7 groups on NAC. The
  branch before the fix gave 3 890 and 230 131 with no group on either. With the fix: 416 and
  16 970, the same groups in the same order as main, gains within 3 %.
  `test_a_cold_pawley_probe_partitions_before_it_scores` fails on the branch before the fix
  and passes on main and after it.
- Item 2, the full suite on `e97d62bc9` (origin/main `f315b1311` merged, unmoved since): 2
  failed, 17 482 passed, 486 skipped, 49 xfailed, 1 xpassed, 68 min. One failure was the WP
  index, stale after this entry's Status edit, since regenerated. The other,
  `test_1374_cases_monoclinic_all_systems_finds_the_cell`, failed in the last session's full
  run too. Alone it passed twice on this branch (36 s, 35 s) and once on main (32 s). It
  indexes synthetic peaks with `validate=False` under a CPU-time budget, so it reaches no code
  this branch changed; it is load-sensitive under `-n auto`. Added tests (from the full run's
  junit): 4 on the branch, 2.8 s in all; this session's one, 0.11 s.
- Lint as CI runs it, on the pushed tree: ruff clean, `ruff format --check
  examples/tutorials` clean, Vale 0 errors (warnings none on lines this branch wrote),
  `tests.skill_caps`, `tests.skill_surface`, `tests.audit_delta`, `tests.code_references
  --delta` and `tests.rulebook_limits` all exit 0.

*Review* (`/code-review high --fix`): eight findings. Fixed: the stale seed text (four places
and the Theory page), the stale step numbers, the double restraint build, a stale test
comment, the `auto_background` docstring. The cold probe (finding 2) fixed after measuring it,
above. Finding 1 (a one-stage Pawley plan's restraint weights read the flat start) is the
extinction screen's path, answered by item 1's eleven screens. The audit row's grounds went to
the judge.

*Generality* (the `generality-review` judge's report, condensed by the author; each verdict
and reason kept):

> **1. `AUTO_BACKGROUND_SEED_PERCENTILE`, grounds changed. Fails.** The new grounds called
> seed=True a caller's opt-in. The extinction screen's prefit passes it whenever the caller's
> background is the preset's all-zero start (`indexing/extinction.py:1088-1091`), under the
> screen's defaults, and the GUI's extinction route calls it with defaults. Tier 3 still fits.
> Evidence weak: WP-1910's 2026-10-16 entry records a steep-background pattern where the seeded
> prefit did not cure the pedestal. *Would change it:* grounds naming the screen's prefit.
>
> **2. SKILL.md rule 4's added sentence. Holds.** `pawley_default` frees only background,
> zero, cell and `instrument.profile.*`, so the specimen's whole broadening lands in U, V, W,
> X, Y. The guard returns nothing when no Gaussian term moves, and fires only on predominantly
> Lorentzian patterns, so even the Pawley fit is often silent. No dissenting refiner found;
> `practice.md` not searched for a size lower bound from uncorrected widths. The sentence is
> the only record, and goes stale if the caveat is ever carried onto the held fit.
>
> **3. The cold Pawley probe partitions. Holds.** Kind 1: equal-height peaks are a wrong setup.
> Against: the probe scores on Le Bail-partitioned intensities, not Pawley least-squares ones;
> refusing with "fit first" is the alternative. Its numbers are the probe stage's defaults,
> both already audited. All development data. Text error: 9x on FAP, not 14x. *Would change
> it:* a case where the partitioned start ranks candidates differently from a converged Pawley
> fit's carried intensities.
>
> **The 2026-12-01 items.** Item 1 (the seed removed) stays holds: the screen and the joint fit
> were its open gaps. Item 2 (the flat start) goes from weak to holds on behaviour. One gap
> stays: the start is an inline literal (`model/forward.py`) with no audit row and no committed
> test, and the comparison script lives outside the tree.

Author's answers. Item 1: the grounds now name the screen's prefit (`e97d62bc9`). Item 3's text
error fixed in the same commit. The flat start's missing row and test are next action 2.

*Gotchas.* The two comparison scripts import rietx from a `git archive` snapshot by
`sys.path`, since the worktree guard refuses a `PYTHONPATH=` prefix; each asserts the tree it
meant on its first line.

*Next*, in order:
1. Review and merge #1927 (Yue or the shift lead).
2. In the change that next touches the Pawley start: give `max(median(y_obs), 1.0)` its audit
   row and a committed test of a one-stage fit with reflections past the data's end, the
   judge's open gap.
3. The open sites: A2, B1, B2, C's manual pages, tutorials, `examples/nac_11bm.py` (still Le
   Bail first) and README, and the rename (decision 3), each per § Tasks.

- **2026-12-02** — rule 5 tested and dropped; the worked default fits Pawley first.

  Fitting Pawley on a low-angle range and holding that profile over the full range gave
  wrong high-angle widths and moved the cell on all three patterns tried. Refitting the
  full range from the low-range answer only matched a one-go fit, so Yue dropped the rule
  for now. The skill's worked example, the block an agent copies, now follows rule 4: it
  fits Pawley first and holds the profile for Rietveld.

  *Done.* `b19b09082` (rule 5 measured, numbers in the 2026-12-01 entry's *Measured*),
  `db1da6a82` (rule 5 dropped on Yue's ruling, § Decisions; rules 6-22 renumbered 5-21
  with their references and the worked example's comments), `6442bf2f3` (§10 fits Pawley
  first, mirrored in `examples/skill_worked_default.py`; the stop conditions renumbered
  22-24). PR body updated. SKILL.md 2 474 words.

  *Measured* (`[dev]`, darwin/arm64). The worked default on FAP: Rwp 0.0934 against 0.0933
  without the Pawley step. The full suite on `e15c232a1` (stale, not quotable): 1 failed,
  17 093 passed, 479 skipped, 47 xfailed, 1 xpassed; the failure,
  `test_1374_cases_monoclinic_all_systems_finds_the_cell`, passed alone in 33 s, and it ran
  beside this session's comparison scripts. Skill, example and docs checks: 464 passed,
  1 skipped.

  *Next*: the 2026-12-01 entry's items 1 and 2, then its item 4 (the uncalibrated-widths
  warning that a held profile no longer carries).

- **2026-12-01** — the skill's half of site C, and Pawley's Le Bail seed removed (session
  began 2026-11-30; paused mid-handover, PR open as a draft).

  The agent skill now tells an agent to fit the profile by Pawley first and hold it for
  Rietveld, and it recommends Le Bail nowhere. A Pawley fit no longer starts its intensities
  from a short Le Bail partition. Yue had not heard of that step, and on every case measured
  it changed no answer and no iteration count. A new test shows why the recipe matters: with a
  wrong structure, a direct Rietveld fit puts W 8 % off its true value, while Pawley's W is
  0.3 % off. Two checks are still owed before merge: the extinction screen and a joint fit,
  old code against new, and the full suite's result.

  *Done.* Commits `8cef2051e` (the seed removed, in the single runner, the probe and the
  joint runner; `PAWLEY_SEED_CYCLES` and its audit row deleted), `c83e6ccce` (skill: SKILL.md
  §2 rules 4-5, the §3 overlap row, judging.md §2 rewritten as directions only, Le Bail
  recommendations replaced in series, magnetic, abstention and indexing references; a
  `LEBAIL_ALTERNATION_STOPPED` row added to diagnostics.md, whose only mention was in the cut
  text), `1bdc269d6` (the 2026-11-30 record in § Decisions), `e15c232a1` (review fix), and a
  last commit with the generality judge's fixes (rule 4 scoped to "with no instrument profile
  loaded"; the release note's claim narrowed to what was measured; the WP-2311 test renamed,
  since no seed now partitions nothing). Forward note to WP-2008 (the whole-skill trim).
  SKILL.md: 2 498 words before, 2 498 after.

  *Measured* (`[dev]`, darwin/arm64; scripts and JSON in `~/.cache/rietx-wp2062/`, outside
  the tree):
  - Le Bail seed against flat start, default LM: synthetic LaB6 clean; overlapped Cu-LaB6 at
    raw counts, units ×1e-3, background ×100; two large synthetic cells (`mccusker_default`
    in Pawley); FAP; 11-BM NAC; NAC under `auto_background` seeded and unseeded. Rwp equal to
    1e-6, cells equal to 1e-3 esd, iteration counts identical. Units ×1e-3 and ×1e-6 hit the
    start's 1.0 floor (median 0.03 and 3e-5) and still agree.
  - Under `solver="trf"`: FAP Rwp 0.07824 from the 3-cycle seed, a 300-cycle seed and the flat
    start alike (LM 0.07824). NAC 0.13479 in all three. The 2026-11-05 audit row's TRF early
    stop (8.17 % against 7.87 %) no longer reproduces.
  - A cold one-stage plan (background, zero, cell, all widths) on LaB6 and FAP, and a cold
    `suggest` on LaB6: identical with either start.
  - The hold recipe on real data (Pawley, hold `instrument.profile.*` and `zero_shift`, then
    Rietveld): NAC Rwp 0.14038 against a direct fit's 0.14035; FAP 0.09068 against 0.09065;
    held widths unchanged; `HOLD_BLOCKED_PLAN` fires (info). With the correct structure the
    hold costs under 0.0001 in Rwp here.
  - Rule 5 as committed (Pawley on a low-angle range, hold its profile, Rietveld over the
    full range), against the full-range recipe, on the correct structure. Script
    `low_range.py`. Low ranges: synthetic LaB6 3-16 of 3-40° (true U, V, W, X, Y all
    nonzero), NAC 2-10 of 2-24°, FAP 15-60 of 15-130°. The low-range U lands 5.5-10.5
    full-range esd off. Over the full range the held profile gives: NAC Rwp 0.158 against
    0.140, the Gaussian FWHM at 23° 45 % too wide, a 21 esd off; FAP Rwp 0.098 against
    0.091, the Gaussian FWHM extrapolated to 129° at the floor (0.000° against 0.055°), the
    scale 2.6 esd off; synthetic 3 % too wide at 39°, a 1.3 esd off. Releasing U and Y in
    the Rietveld fit recovers part of Rwp and none of the cell, since the zero shift stays
    held. A second Pawley fit over the full range, started from the low-range answer, then
    held, reproduces the full-range recipe to 0.01 esd on every row. Its two fits took
    0.4 + 0.9 s on NAC against 1.2 s cold, and 0.6 + 1.7 s on FAP against 1.9 s (loaded
    machine), so on these cells the shorter range buys no time.
  - Pawley-touching test files after the change: 1 243 passed, 219 skipped, 3 xfailed, 0
    failed (before the review fix). Skill and release-note checks green.

  *Review* (`/code-review high --fix`): three findings. The new test's bars left margins of 3×
  and 1.7×: fixed (structure made more wrong, bars now near 10×). The start's 1.0 floor is in
  counts: no change needed, measured at ×1e-3 and ×1e-6 above. `test_cross_backend`'s
  stage-boundary helper rebuilds the Pawley restraint only on uncarried stages: pre-existing,
  skipped, since that check compares Jacobians, which do not read the restraint scale.

  *Generality* (the `generality-review` judge's report, condensed by the author from its tables; each verdict, number and citation kept):

  > **Item 1. `rietx.refine.PAWLEY_SEED_CYCLES` (row deleted). Verdict: holds.** The case for
  > removing the seed is stronger. It moved no measured answer, and WP-2311 found that the seed
  > itself caused one failure. The seed's one measured failing case is reported gone, but no
  > numbers are quoted for it. Q3 (strong): WP-2311 Finding 6: against a declared background
  > 70× above the data, the seed left 19 of 20 reflections on the partition floor, and a
  > one-stage plan ended at Rwp 0.449 against 0.162. GSAS-II's "Pawley create" starts every
  > intensity at 100.0 (`docs/practice.md:773`, checked in source); TOPAS starts each from 1
  > (`practice.md:740`, quote unchecked). Q4 (weak, with gaps): no Rwp given for TRF from the
  > flat start on FAP. A Le Bail start is also practice (RIETAN-FP's hybrid step; MAUD's help,
  > `practice.md:741, 743`). Two paths missing from the measured list: the extinction screen's
  > class fits (a one-stage, background-only plan with no closing stage,
  > `indexing/extinction.py:999`) and the joint multi-histogram Pawley fit. The release note
  > claims more than the record shows. Q6: three families, all development data; verifies
  > start-independence, validates nothing. Q7 (finding): `lebail_cycles_run` now reads `[]` on
  > every Pawley stage, so a flat-started stage and a carried one look the same; the deleted
  > `test_the_pawley_answer_does_not_read_its_seed_count` was the only test asserting the
  > answer does not depend on the start. *Would change the verdict:* the TRF Rwp on FAP from
  > the flat start beside LM's; seed against flat on the screen's class fits and a joint fit.
  >
  > **Item 2. The Pawley start `max(median(y_obs), 1.0)` in `compile_model`. Verdict: weak.**
  > A flat start is what GSAS-II and TOPAS do. But the start's absolute value now reaches the
  > answer of a one-stage fit through the overlap restraint, and no test isolates that path.
  > Q1 (understated): it also sets the first stage's restraint widths: each overlap group's
  > scale s, and the off-data ridge width max(start, `PAWLEY_OFF_DATA_SCALE_FLOOR`). No closing
  > stage runs by default, so a one-stage plan keeps them. Q3 (open): the 1.0 floor is in
  > counts, the class WP-2311 Finding 4 sent to the maintainer; a median channel count and a
  > Pawley intensity are different quantities (inference, unmeasured). Q4 (partial): preset
  > paths covered. Q5: flat form tier 2 (GSAS-II, TOPAS); median scaling and 1.0 floor tier 3;
  > no seat, no test. Q6: none of the measured cases is a one-stage fit with reflections past
  > the data's end, which the extinction screen meets on every run; WP-2062's own bar for the
  > screen was eleven screens. Q7 (finding): the flat start is ≥ 1.0, so the "phase nothing has
  > measured" branch no longer fires on a first stage, and the WP-2311 test no longer reaches
  > it. *Would change the verdict:* old tree against new on the eleven screens, and a one-stage
  > fit with off-data reflections, in counts and at a maximum of 1.
  >
  > **Item 3a. Skill rule 4 (Pawley, then hold). Verdict: weak.** The first half is real. But
  > the hold is unscoped and overrides a calibrated instrument profile: after
  > `load_instrument_profile`, `pawley_default` refits those widths on the specimen (a plan
  > replaces vary flags, WP-1208), and the hold then freezes sample broadening as "instrument".
  > A refiner measuring size or strain would not do this (read from code, not run). From
  > recall: many refiners release the widths in the last Rietveld cycles once the structure is
  > right. Case for: the test (W 8 % against 0.3 %); `practice.md:739` FullProf advises profile
  > matching before Rietveld when the model is crude. Cost of holding with a right structure:
  > none given. One family, W only. *Would change the verdict:* a scope ("when no instrument
  > profile is loaded"), or a test with a loaded calibration.
  >
  > **Item 3b. Skill rule 5 (shorter range first). Verdict: weak.** Only the ruling supports
  > it. U (tan²θ) and Y (tanθ) set the high-angle widths and are weakly determined at low angle;
  > held, they are extrapolated (argument from the width terms, not measured). No test. *Would
  > change the verdict:* high-angle widths from a held low-angle Pawley against a full-range
  > Pawley, in esd, on one real pattern.

  Author's answers. Item 1: TRF from the flat start on FAP is 0.07824, equal to LM's (above).
  Item 1's and item 2's open paths are next action 1. Item 2's Q7: the test is renamed and
  re-docstringed; the branch is now reached only from intensities a solve drove to zero. Item
  3a: scoped, in the last commit. Item 3b: the hold over the full range is Yue's ruling of
  2026-11-30 ("before fixing the profile for the full range"); the U and Y extrapolation goes
  to him as a question, not a change.

  *In flight.* The full suite was launched on `e15c232a1` (main had not moved since
  `1be51bedf`); its result was not recorded before the pause, and later commits followed it,
  so it reruns. The screen and joint-fit comparison script is written and not run.

  *Gotchas.* Root CLAUDE.md says a skill reference written from runs tags every row
  `(Measured: …)`. Yue's 2026-11-30 ruling asks for directions without evidence. The rows this
  WP rewrote carry neither; WP-2008 owns reconciling the two. The data behind the brief are a
  user's unpublished series: no names, files or refined values in commits or PR text.

  *Next*, in order:
  1. Run the comparison on the merge-base and on this branch, alone on the machine, then diff
     the two JSON files:
     `mkdir -p /tmp/wp2062-main && git archive 1be51bedf src | tar -x -C /tmp/wp2062-main`;
     `PYTHONPATH=/tmp/wp2062-main/src .venv/bin/python ~/.cache/rietx-wp2062/screens_compare.py main`;
     `PYTHONPATH=src .venv/bin/python ~/.cache/rietx-wp2062/screens_compare.py branch`.
     Check each run's first line names the tree it meant. If any screen's answer or ranking
     changes, the 2026-11-23 rule sends the move back to Yue before merge. If the max-1 rows
     differ and the counts rows do not, make the start's floor relative to the data.
  2. `/wp-handover` from step 10: fetch and merge main, run the full suite once, quote it here,
     then `gh pr ready` and update the PR body.
  3. Done 2026-12-02: rule 5 dropped on Yue's ruling (§ Decisions), later rules renumbered.
  4. Done 2026-12-02: SKILL.md §10's worked default now fits Pawley first and holds the
     profile and zero (rule 4), mirrored in `examples/skill_worked_default.py`. FAP: Rwp
     0.0934 against 0.0933 before; the Rietveld stages need fewer evaluations. Open: the
     Pawley fit carries `RESOLUTION_UNCONSTRAINED` (uncalibrated widths, size and strain
     not quotable) and the held Rietveld fit does not, so the caveat stays on a result the
     example discards. Harmless for a structure deliverable. Decide whether a held value
     should carry the caveat of the fit that set it, or the skill should say to read the
     Pawley result's diagnostics.

- **2026-11-23** — decisions recorded, nothing run. Yue ruled on the indexing
  GUI that the default structure-free fit should be Pawley. That agrees with
  decisions 0 and 1. Claude settled five consequences, in § Decisions, the
  record of 2026-11-23. Sites B1, B2 and C move after the bug tasks. The prefit
  is measured on WP-2076's eleven screens first. `lebail_gap` stays. The
  `lebail` names are renamed together after the unit-dependence task. The
  Pawley constants reopen with the first site that lands. A first check and a
  blind second check agreed on each (maintainer-local,
  `~/.cache/ghostshift/rietx/decision-check-2026-11-23/`). Recorded by a
  ghostshift runner. No task was ticked or reordered. *Next:* the unit
  dependence, as before.

- **2026-11-02** — the five decisions are recorded (§ Decisions, the record
  of 2026-11-01). The maintainer chose Pawley as the end state at every site
  where rietx picks a structure-free fit, with Pawley's known bugs fixed
  first. Claude settled the rest: D stays, A2 moves here, the `lebail` names
  are renamed in the same change, and WP-1542 drops to P3. The work is now a
  build WP with five bug tasks ahead of the four sites. Recorded by a
  ghostshift runner from the 2026-11-01 decision briefs in PR #1317; nothing
  was run.
  Forward references went to WP-1542 (re-rated) and WP-1910 (A2's mode is
  this WP's). *Next:* the unit dependence, since its answer can reopen
  decision 0.

- **2026-10-28** — forward notes from WP-2011's `quick` measurement added to
  § Context (Pawley's cost on a pseudo-symmetric cell, the `quick` result, a
  Pawley unit dependence, the re-grounded constants, the names ruling). Not
  started: WP-2011's go is back with the maintainer, and decision 0 now has
  a third route (a sparse Pawley solve). *Next:* WP-2011's go, then this
  WP's decision 0.

- **2026-10-27** — filed as a scoping WP by the WP-2011 session, at the
  maintainer's request ("scope out replacing Le Bail as the default
  structure-free fitting method for all of rietx"). No open WP owns the
  package-wide choice: WP-2011 owns the indexer's validation only, WP-1910
  the extinction screen, WP-1542 Le Bail's own background. The inventory is
  an agent's read of the tree at `feae4c75`; the lines this file leans on
  were checked by hand. The practice survey (one agent, seven programs)
  is in `docs/practice.md`; its GSAS-II lines were checked by hand, its
  TOPAS quote was not. *Next:* the maintainer's five decisions, decision 0
  first.
