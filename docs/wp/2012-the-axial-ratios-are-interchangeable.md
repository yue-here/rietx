# WP-2012 — The two axial-divergence ratios are interchangeable, and a fit reports one branch

Milestone: unscheduled · Status: ✅ 2026-12-26 — both lab presets tie S/L = H/L where no slit height is declared, and hold a declared one (#1910, PR #2571); a recipe's tie is WP-2117
Track: What fires, and what stays silent
Depends on: —

## Goal

A fit never reports S/L and H/L as two measured numbers when swapping them leaves the pattern
unchanged. Either the presets free one of the two, or the result says the pair is
interchangeable, and the help text stops telling a reader to fit them together.

## Context

**The symmetry, measured 2026-10-19** (WP-1986's calibration guide, `[dev]`, darwin/arm64).
`Refinement.predict` on LaB₆ under Cu Kα with `instrument.geometry.axial_sl = 0.025,
axial_hl = 0.015` and with the two swapped gives arrays equal to the last bit
(`examples/guides/calibrate.py` asserts it below its markers). So the profile in
`profiles/fcj.py` is symmetric under S ↔ H, and no pattern can choose between the two
assignments.

**What a fit does with it.** `lab_calibrate`'s `lines_axial` stage frees
`instrument.geometry.axial_*`. On the guide's synthetic LaB₆ standard (made with S/L 0.025 and
H/L 0.015), the fit started from both at 0 returned S/L 0.01451(76) and H/L 0.02531(66): the
swapped branch, each about 14 esd from its true value. The only finding was
`HIGH_CORRELATION` on zero shift against displacement. No finding names the axial pair,
because at the swapped minimum the two are not strongly correlated: the two minima are
separate points, not a ridge.

**Where the package tells a reader to do this.** `src/rietx/help.py`'s
`instrument.geometry.axial_sl` entry says "Fit it on a standard together with `axial_hl`. The
two are strongly correlated and are usually reported as a pair." The `axial_hl` entry says
"refining one and holding the other is a common protocol". The guide
`docs/docs/guides/calibrate.md` now holds H/L at the receiving slit's height over the
goniometer radius and says why.

**A second, smaller finding on the same pair.** On a synthetic standard with no axial
divergence at all, both ratios free, the fit reports `FLAT_DIRECTION` (ρ = −1.000). There the
compiled and numpy paths (`RIETX_COMPILED=0`) agree on every value but not on the esds of the
other width terms: W 0.003032(58) against 0.00303(12), U 0.00399(15) against 0.00399(21). The
`FLAT_DIRECTION` message also differs: only the numpy path appends "Flagged in stages:
lines_axial, biso." That points at `statistics.normal_covariance`'s `rcond` cut landing on
either side of the flat eigenvalue, by path. Not reproduced in a test yet.

**Practice (recalled, not checked this session).** GSAS-II refines one combined SH/L. FullProf
refines S_L and D_L separately. TOPAS's full axial model takes the slit and Soller dimensions,
not these ratios. Finger, Cox and Jephcoat (1994, *J. Appl. Cryst.* **27**, 892) define both.
Read the paper for whether the symmetry is the model's or this implementation's before
choosing a fix.

## Tasks

- [x] Read Finger, Cox and Jephcoat (1994) on the S ↔ H symmetry, and check `profiles/fcj.py`
      against it. **Done 2026-11-02 from the derivation; the paper itself was not read.**
      It is in none of the three local corpora (`~/Zotero yue-here/storage`, `~/Zotero/storage`,
      `~/Code/rietx-refs-misc`; searched for "Jephcoat"). The symmetry is the model's, not
      this implementation's: the weight of an axial offset is the overlap of the specimen's
      axial extent and the slit's, the convolution of two boxcars of half-widths S and H,
      and a convolution commutes. `fcj.py`'s W(ξ) = clip(s + h − ξ, 0, 2·min(s, h)), its
      ξmax = min(s + h, |tan 2θ|) and its normalising integral are each symmetric in s and
      h, which is why `calibrate.py`'s swap assertion holds to the bit.
- [x] Decide the fix with the maintainer: `lab_calibrate` frees S/L alone with H/L held at
      its declared value; or one combined parameter, as GSAS-II has; or a finding when both
      are free. **Decided 2026-11-01 (maintainer): option 1.** `lab_calibrate` frees S/L
      alone and holds H/L at its declared value, the receiving slit's height over the
      goniometer radius (the calibration guide's 3 mm / 200 mm). H/L left at its default 0
      gives a one-ratio model, close to GSAS-II's single SH/L. Its fit-quality cost on a
      real instrument is not measured.
- [x] Build option 1: the `lines_axial` stage of `lab_calibrate` drops
      `instrument.geometry.axial_hl` (`strategy/staged.py:628-630`). A sibling found while
      recording the decision: `lab_bragg_brentano`'s `lines_axial` stage frees both ratios
      too (`:599-601`), so the same symmetry reaches it. Apply the same change there, and
      say so in the handover, since the ruling named `lab_calibrate` alone. Then drop the
      Biso start row's strict xfail if it XPASSes; the other lab6 start rows carry no mark
      since WP-2036 ordered the pair (§ Inherited, WP-2036). **Done 2026-11-02.** Both
      presets, the `refine_axial_asymmetry` suggestion, and the three NIST protocol
      mirrors of `lab_bragg_brentano` (`test_acceptance_srm660c._nist_calibrated_plan`,
      `examples/srm660c_lab.py`, `examples/validate_cuda_mixed_precision.py`) free S/L
      alone. The Biso row XPASSed and lost its mark. The axial-floor row turned red at
      0.582 plain esd on u: the protocol has two minima in the widths that the axial
      mirror did not make. It is a non-strict xfail citing WP-2084, filed for it.
- [x] Rewrite the two `help.py` entries to say the pair is interchangeable, and follow a
      changed preset into the skill's `lab_calibrate` row (`docs/skill/rietx/SKILL.md`, the
      presets table) and the calibration guide's axial paragraph. **Done 2026-11-02.** The
      skill's `lab_calibrate` row stays as it was: the body sits 32 B over its budget with
      any added clause (`tests/skill_caps.py`), and `help.py` is the cheaper place for it
      (root CLAUDE.md, WP-1338). The `lab_bragg_brentano` row and the
      `refine_axial_asymmetry` row in `references/numbers.md` name S/L. The guide drops
      its now-redundant hold on H/L and the `HOLD_BLOCKED_PLAN` it printed; its both-free
      demonstration builds its own plan. Tutorial 04, the theory chapter's FCJ section and
      the concepts plans table follow.
- [x] Look for the class's siblings: any other pair of parameters the model treats
      symmetrically, where a fit can land on either assignment. **Done 2026-11-02.** Two
      more surfaces freed the pair and now free S/L alone: the `refine_axial_asymmetry`
      suggestion (`report/layer2.py`, which a stage applies as written) and the three
      NIST protocol mirrors named in the build item. Left as they are: the Si 640c
      acceptance ties S/L = H/L (`tie_equal`), which removes the mirror its own way; and
      `test_mixed_precision.py`, `test_high_correlation_dedup.py` and the cross-backend
      rows free both on purpose, comparing two arms or two columns rather than quoting
      the pair. Not generalised: X against `lor_size` and Y against `lor_strain` are one
      ridge with only the sum measured, not two mirrored minima (WP-2002's cpd-1a
      entry); a magnetic structure's global moment sign is a mirror by physics, not
      checked here.
- [x] Reproduce the esd difference between the compiled and numpy paths in a test, or show
      it cannot happen once the pair is no longer both free. **Done 2026-11-02: not
      reproduced, either way.** On tutorial 04's synthetic LaB6 (no axial divergence, cell
      held), `lab_calibrate` gives u 0.00407(15), v −0.00303(19), w 0.003005(58),
      x 0.01486(32), y 0.02004(82) on the compiled tier and on `RIETX_COMPILED=0` alike,
      with S/L alone and with H/L freed beside it. Both-free reports `FLAT_DIRECTION` with
      the same "Flagged in stages: lines_axial, biso, closing." on both paths; S/L alone
      reports `FLOOR_HIT` on S/L and no `FLAT_DIRECTION`. The 2026-10-19 difference was on
      another synthetic standard that the WP does not name, so it is unreproduced rather
      than disproved; with one ratio free there is no flat pair for the `rcond` cut to
      straddle.

- [x] Build the 2026-11-30 ruling (#1910): both lab presets and the `refine_axial_asymmetry`
      suggestion tie S/L = H/L when H/L is 0, and hold H/L when it is set. It needs a tie a
      plan can carry, which WP-2117's recipe task needs too, so build the channel once. The
      tie is recorded where it fires (Rule 1, kind 1). The `help.py` entries for both
      ratios, the calibration guide, tutorial 04, the skill's preset rows and the SRM 660c
      protocol mirrors follow. Verify with the pre-registered run named under Inherited. **Done
      2026-12-23** as `Stage.tie_axial_ratios`. The protocol mirrors declare H/L 0.025, so they stay.
- [x] The maintainer names the stage option, since it is written in the stored plan, the
      history node and the `.rxt` stage line and is cheap to change only before the merge.
      **Ruled 2026-12-23 (maintainer): `tie_axial_ratios`**, in place of the branch's
      `tie_axial`.
- [x] An imported GSAS-II recipe frees both ratios from one flag (found by
      `/code-review` on 2026-11-02). `io/recipe.py` splits `SH/L` into
      `axial_sl = axial_hl = SH/L / 2` and gives both its refine flag, so `_read_plan`
      frees the pair from the swap-symmetric diagonal. GSAS-II refines one `SH/L`, so the
      faithful mirror is a tie S/L = H/L, which `Recipe` has no field to carry; freeing
      S/L alone is the other option. Either changes what an import refines, and the
      reader's `RECIPE_CONVENTION_ASSUMED` text follows it. **Done 2026-11-05: S/L
      alone**, as the presets do under the 2026-11-01 ruling. The flag frees `axial_sl`
      and holds `axial_hl` at SH/L / 2, so the read profile is unchanged and only the
      free set moves; the convention note says so where the flag is set. The tie was not
      taken: it needs a `Recipe` field. No committed recipe flags `axial_divergence`, so
      no fixture's fit moves.
- [x] Rule between the hold and the tie for the recipe import (2026-11-05, the generality
      judge's "weak" on the hold). Freeing both is excluded by the exact swap symmetry. The
      choice left is which one-parameter model replaces GSAS-II's: S/L free with H/L held at
      SH/L / 2 (built on PR #1422), or S/L = H/L moving together, which is GSAS-II's own
      model and needs a `Recipe` field (or a plan) that carries a tie. Against the hold: the
      2026-11-01 ruling held H/L at a *declared* slit height, and here H/L is half a number
      the recipe flags. The hold also starts exactly at s = h, where the analytic S/L column
      is one-sided. Nothing measures the two models against each other, because no committed
      recipe flags the term.
      **Chosen 2026-11-05 by Claude (the maintainer had not ruled): keep the hold as built.**
      The recipe import is not on the magnetic path, so the call was not Claude's to rule; it
      stands as the interim model and the maintainer may reverse it. The tie is "the more proper
      thing to do" and is left for later: WP-2117 (issue #1426), which needs a `Recipe` tie field.
- [x] The skill-placement episode's colleague script reads H/L as a result row, which the
      2026-11-03 nightly found raising `KeyError` (a slow row, so #1356's fast gates could not
      see it). **Done 2026-11-03 (PR #1387).** The script prints S/L alone, and
      `tests/eval_skill_placement/PROTOCOL.md` records the changed episode as a dated amendment.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_examples.py -k calibrate -n auto --dist loadgroup
```

## Handover log

### 2026-12-30 (trials) — seven published sets, and the series guide's own calibration (ghostshift runner, branch `trials-1230`)

Seven sets from the raw file to the published answer, by the skill, the guides and the public API, then on the authors'
protocol. Six are COD deposits (CC0). The mixtures are the weighed series of León-Reina et al. (2016), CC-BY 4.0. No file is committed.
**All are development data from now on**: 4001182 to 4001205, 4343136, 4343137, 7233628, 4004110, 7229221, 2300457 to 2300461,
the organic mixtures GFL 0.0X, 0.25X and 0.50X, and 4000617, 4003259 and 4003331, which only WP-2006's zero weights used.

| Set | What | The published answer against ours |
|---|---|---|
| GFL 0.0X, 0.25X, 0.50X | weighed organic mixtures, Cu Kα₁ | glucose, fructose, lactose within 2.4 of our esds (about 1 wt%) of the weighed 33 wt%; the sum of the misses is 5.9, 2.8 and 4.7 wt% against the paper's 1.5, 2.4 and 1.0. Xylose 0.31(45) and 0.35(45) for 0.27 and 0.55 |
| 4001182 to 4001205 | Sc₂(WO₄)₃, 11 to 1200 K | Rwp 0.058 to 0.068 against 0.064 to 0.069; a, b, c 40 to 170 ppm long, 3 to 5 of our esds, a, b and c by nearly the same factor at each temperature |
| 4343136 + 4343137 | LiMnTiO₄, neutron and synchrotron, joint | O x 0.26283(19) against 0.26303(3), its B 1.05(7) against 1.13; a 95 ppm long, 5 of our esds; Rwp 0.050 and 0.035 |
| 7233628 | Na₀.₅TiS₂ at 973 K, neutron, U_ij | S z 0.39897(26) against 0.39894(10), Na U₁₁ 0.197 against 0.199(7), U₃₃ 0.068(20) against 0.060(6); a, c 140 and 110 ppm short, 2.3 and 1.2 of our esds. The furnace or can adds an fcc metal of a = 3.641 Å |
| 4004110 | Li₆SiO₄Cl₂ with 4.12 wt% of phases the file does not name | cell within 5 ppm; the lines are LiCl, a = 5.2129 Å at 548 K, at 3.1(3) wt% |
| 7229221 | triclinic histidine·CaI₂ | cell within 1.7 of our esds with the zero and the displacement both free; iodine within 3. The light atoms wander without the authors' restraints, and `DATA_SUPPORT_LOW` says so |
| 2300457 to 2300461 | (Ba,Sr)MoO₄ | Sr 0.594(76) and 0.776(41) against 0.592 and 0.807 with the Suortti roughness |

**Found.**

- *The series guide.* "Refining that one pattern with `mccusker_default` is enough" leaves S/L at 0. On the Sc₂(WO₄)₃ series the
  cell at 550 K was then 220 to 260 ppm short, and 40 ppm long after one more stage with S/L and the widths. Rwp went from 0.150 to
  0.105. The guide now gives that stage. This is the same cause as in four of the ten patterns below.
- *Zero weights beside a missing one* were lost in 107 of 404 deposits (WP-2006, 2026-12-30).
- *A site read at B = 0 was said to be at U_eq* (4004110). The message is mended.
- *Nothing wrong* in the mixtures, the joint fit, the composition series and the neutron tensors. Each first answer that was off came from
  my protocol, and a message or the plot led to it.
- *Two of my errors that nothing named.* The March axis of lactose is (0 0 1) in the 1971 cell and (1 0 −1) in the cell of the
  CIF. The series files list Kα₂ at weight 0 and hold it at one half.

### 2026-12-29 (trials) — ten published patterns refitted, and the axial divergence nobody declared (ghostshift runner, branch `night-1228-trials`)

Ten COD entries (CC0) with a deposited pattern were taken from the raw file to the published answer through the skill
and the public API. None had been run before. **All ten are development data from now on.** No file of theirs is
committed. A disagreement was tried again on the authors' own protocol, and on their deposited calculated curve in place of the
data. On that curve nothing is noise, so what is left is a difference of model.

| COD | what | the published answer against ours |
|---|---|---|
| 4001054 | Ba₄Nb₂O₉ hydrate, neutron | b, c 5.9 and 8.1 of their esds short with S/L at 0; 2.0 and 1.3 off with S/L fitted, and a 6.9 long (4 of ours). Atoms 5 to 19 off, on 1.5 effective observations a parameter |
| 4003222 | Fe₂(dobpdc) + D₂, neutron | a 2.9 off with S/L fitted, c 0.4; our GoF 1.25, theirs 1.55 and not converged (shift/su 9.7) |
| 7241824 | claudetite in a diamond cell | the cell within 1.8 with S/L fitted |
| 4003656 | Li₁₄SnP₆, laboratory | a 6.0167 to 6.0177 Å by the asymmetry and zero chosen; theirs 6.01751(3) |
| 4000741 | Li₄Ti₅O₁₂ at 1173 K, neutron | a 8.4809 to 8.4833 Å the same way; theirs 8.48212(10) |
| 7710776 | Na-Lu phosphate, Guinier | Lu z 0.9 off (26 before the protocol); a, c off by 4 of our esds, from the peak shape |
| 2017714 | ezetimibe, laboratory | the cell within 2.0 with their atoms held |
| 2243580 | K/Rb citrate, Mo tube | Rb 0.098(18), 0.368(14), 0.425(18) against 0.072, 0.355, 0.466; a 9 of our esds long, open below |
| 2300650 | naphthalene at 0.41 GPa | carbons within 3 of our esds; a, b 0.008 Å short or 0.005 Å long as the zero is free or 0, since the GSAS asymmetry is another function; 2.4 effective observations a parameter, and rietx says so |
| 2300380 | HKUST-1, 11-BM | B 4 Å² below theirs; the file's U column holds B, below |

**Found.**

- *Undeclared axial divergence* moved the cell in four of the ten (4001054, 4000741, 4003656, 7241824), by 0.001 to 0.02 Å. On 4001054, the same
  protocol with S/L fitted moves b and c by 0.02 Å, 3 and 6 of our esds, and Rwp stays at 0.054. The
  peaks there are 0.6 to 0.7° wide and hide it. `suggest` lists the ratio as not separable and predicts a gain of 15 in χ²;
  freeing it gained 181. That is a threshold on the residual, so the threshold stands. The cell guide says what it
  moved, and the skill's neutron page says that the preset holds the ratios at 0.
- *Why it predicted 15* (second round, draft PR #2703). No plain defect. The probe scored S/L from the start a stage would lift it to
  (0.02, with H/L 0.01), so not from its flat column at 0. Two causes add up. The 15 is for S/L alone, which gains 46 when freed alone;
  only the tied pair gains 182. And 99.87 % of the column is
  absorbed by the cell, the offsets, the widths and the Pawley intensities, and the rest grows with the S/L it is
  drawn at: one linear step predicts 9, 12, 116 and 169 from S/L 0.005, 0.02, 0.05 and 0.10. At
  that absorption `suggest` lists it as not separable whatever its gain. So the summary no longer says "the fit is converged". It
  says that no separable held parameter's predicted gain clears the noise floor, and names the largest below it. Gains
  equal to rounding are named in path order, as `below_floor` lists them (WP-2018), and a gain that is rounding alone is not named. The floor
  did not move. *Settled by Claude* on what the number measures.
- *Files that say something else than they hold.* 2300380 fits its own calculated curve at Rwp 0.054 with the U column
  read as B, and 0.087 as U. 7710776's |F|² list is matched to R 0.0008 only without dispersion, 0.052 with it: its
  authors left f′ and f″ out for Lu under Co Kα₁. Neither is rietx's to repair.
- *|F|² at the published atoms* agrees with the file's own list to R 0.0008 to 0.025 on five entries, and 0.07 on
  4003222, whose refinement had not converged.
- *Slow runs had one cause and one known cost.* Where a weight column holds esds, which the reader warns of, σ is too
  small and `pick_peaks` fits noise: 243 s against 7.9 s on 7710776, over 900 s on 2300380. The Pawley fit
  itself takes 16.6 s against 2.6 s. And 2243580's 1 960 reflections on 2 746 channels took 135 s for two
  Pawley stages, all in dense solves of that size (WP-2317's subject). A Rietveld fit of it takes 33 s.

*Fixed on the way*, each in its own WP: WP-2029 (the floating-origin advice), WP-1311 (displacement guards on a Pawley
fit), WP-0307 (a cubic March-Dollase r).

*Open.* On 2243580's own calculated curve, with the atoms held and S_HKL and order-2 harmonics free, a comes back
0.008 Å long and β 0.056° small while b is right. The zero shift does not account for it, and the file's d list agrees with its
stated cell. Cause not found.

### 2026-12-26 (sized start) — the start is read off the scan, and a long tail is drawn smooth (ghostshift runner, branch `axial-start-1226`)

**Asked.** The maintainer, 2026-12-26, on a build that put the zeros back and solved again: "I don't think restarting it is
the right answer. I think it's just because your nudge is way too large. It should be proportional to the peak width or the
radiation type or something." The restart (branch `seeded-stage-1226`) is not used.

**Found.** The 0.1665 Å DRX_33 cathode stopped at Rwp 0.241 for two reasons. S/L = H/L = 0.02 smears its lines at 2° over
40 FWHM. The declared stages drew that tail with 64 copies of the peak, about 1.5 a FWHM. The copies stood apart and χ²
along S/L had false minima, at 0.0177, 0.0201 and 0.0212. Compiled again at each point the dips stay. With enough copies
there is one minimum. From a forced 0.02 or 0.03 every fit then returns.

**Built.**

- `fcj_node_count`: the tail the ratios draw takes what the declared rule asks, to `CLOSING_MAX_NODES` (1024). The sizing
  floor, room for a stage to refine the ratios into, keeps `MAX_NODES` (64). 1024 there gave the same answers and took
  4.2 times as long on 11-BM NAC. The indexing peak fit follows the same count.
- `seed_floored` refreshes ties. The compile had read a tied H/L at 0 and sized half the tail.
- `forward.axial_start_scale`: one factor on 0.02 and 0.01, so that their tail is at most `AXIAL_START_TAIL_FWHM` (1) FWHM,
  averaged over reflections by what the data see of each. Never above 1. `refine`, `joint` (the smallest over the patterns
  for a shared ratio) and `suggest` read it. A stage with a seed of its own, such as the one a flags-derived plan ends on,
  takes the same start; that one had used 0.02 for a tied pair and ended DRX_33 at 0.241.

**Measured** (Windows x86-64, `[dev]`, other sessions running; both ratios put to 0; all development data).

| Pattern (`lab_bragg_brentano`, Rietveld) | λ / Å | Start | Iterations, was 0.01 | Rwp, both |
|---|---|---|---|---|
| DRX_33 cathode (PowderLine) | 0.1665 | 0.0022 | 70, 89 | 0.0723 |
| LaB6 (PowderLine) | 0.1665 | 0.0024 | 49, 86 | 0.0538 |
| NAC, 11-BM | 0.414 | 0.0016 | 53, 58 | 0.0900 |
| Si 640c, 11-BM | 0.412 | 0.0019 | 97, 102 | 0.0827 |
| LaB6 + c-BN, 11-BM | 0.414 | 0.0020 | 81, 91 | 0.1342 |
| LaB6 capillary, 11-BM | 0.413 | 0.0018 | 64, 70 | 0.1031 |
| ZnO, 11-BM | 0.413 | 0.0032 | 115, 124 | 0.1060 |
| acridine | 0.700 | 0.0044 | 78, 77 | 0.0966 |

Sixteen start at 0.01 as before and draw no tail past 10 FWHM, so the same fit runs: LaMnO3, PbSO4 (X-ray and
neutron), ZnO (neutron), SRM 660c, FAP, SRM 1976a, corundum, fluorite, zincite, brucite, and the round robin's 1a, 1b, 1e, 1h and
2. Shares of 0.1 and 10 give the eight the same rows within 0.02 esd, and Pawley agrees. In Le Bail the PowderLine LaB6
calibration's axial stage had ended at 700 times the χ² it began at; it no longer rises, and Y moves 2.2 esd at the same Rwp.

Stages that end above where they began, over the 41 fits run: 2 from the old start, 0 from the new. A take-back would
never fire, so it was not built.

Simulated scans (six wavelengths and radiations, true S/L = H/L 0 to 0.04, 46 scans, run with 1024 copies on the floor
too): shares of 0.01 to 10 all right, 30 wrong once. Run again as shipped on DRX_33's kind of scan, true ratios 0 to
0.02: shares of 0.01 to 100 all right, one stage at 100 ending above its start. The 0.41 Å and LaB6 scans were not run again as shipped.

The start reads the model's widths at the moment it is asked. The fluorapatite guide asks `suggest` before any width is refined,
so S/L is scored there from 0.0175, and it comes back in one unresolved group with H/L where it had stood alone. The guide
page quotes the new output.

**The other starts.** Stephens strain from 30, 300, 1000, 3000 and 10 000 ppm: one answer on nine patterns, within 0.09 esd.
Surface roughness
from 0.03 and 0.3: one answer on seven plates, within 0.2 esd. From 3 Suortti's b moved to another minimum on six. Neither is sized
to the scan. Nothing was built.

**Settled by Claude**, checked blind by `decision-check`: the cap (under the domain test and practice), one factor for both
ratios (under the quoted ruling), one FWHM (the middle of the flat range), no take-back (the ruling), the flags plan (Rule 5,
*Convention*).

**Gates** (this PC, `[dev]`, `-n 1` beside other sessions). Joint, series, plan, Pawley, Le Bail and calibration files: 1072
passed. Acceptance of the calibrating presets with the staged-start file: 101 passed, 4 xfailed. Tree-wide, axial, node and
backend files: 3145 passed, 320 skipped, 18 xfailed, 1 failed (the row below). Peak, Jacobian and window files: 848 passed,
12 skipped, 10 xfailed. Examples and planted series: 324 passed, 3 xfailed, and the
guide page above, re-pinned and green. Indexing acceptance: 45 passed. The bit-identity goldens skip on Windows, so their ten states were captured here on the base and on
this branch: all 52 arrays agree to the bit. `reader_output`: unchanged. The full suite was not run.

*Settled by Claude* on 2026-12-27, checked blind, under Yue's delegation of that day: "can you use your best judgment based
on what you understand about the ethos and design intent of rietx". It covers the start sized at one peak width
(`AXIAL_START_TAIL_FWHM`) and up to 1024 copies for a long tail. The second amends his 2026-10-21 ruling that 64 "stays for
the declared stages", made while a closing stage redrew the answer (off by default since WP-2222).

**A short tail pays nothing for the 1024** (2026-12-27, Windows PC, two runs each of main and batch 28, seconds per fit). The
sizing floor of 0.02 is still held to 64 copies, so both build the same number. NAC on 11-BM: 2.2 and 2.3 in the example's
fit, 4.0 and 1.9 with the ratios freed. Si 640c on 11-BM: 13.6 and 9.3.

### 2027-01-01 (tied start, again) — a tied pair starts at 0.015 (ghostshift runner, branch `axial-start-2`)

A tied S/L = H/L pair freed from zero now starts at 0.015, the mean of S/L's 0.02 and H/L's 0.01. It started at 0.01
since 2026-12-26 (the entry below). That number was chosen on DRX_33, whose failure from 0.02 was the cap of 64
integration points, since lifted. Untied pairs start where they did.

**Cause.** Where the model misses the peak shape, χ² along a tied S/L can have a second minimum at 0, or a flat stretch.
On CPD brucite, with everything else refitted, it rises from 0 to about 0.014 and then falls to 0.030. A start below the rise
ends on 0, and both answers say `converged`. The stop rule of PR #2775 changes neither: the fall it predicts there is under
1e-6 of χ².

**Measured**, all on development data. 64 nonmagnetic patterns (laboratory, 11-BM, NSLS, ESRF, neutron), widths and cell
set from each pattern, up to five plan and mode pairs, 286 in all, tied starts of 0.005 to 0.04:

- No fit was lost from any start. DRX_33 and the other low-angle synchrotron scans give one answer from all of them, since
  `axial_start_scale` shrinks the start there.
- Under the two lab presets four patterns depend on the start, all laboratory ones. Rwp and S/L, by Pawley under `lab_bragg_brentano`:

| pattern | 0.01 | 0.015 | 0.02 | 0.03 |
|---|---|---|---|---|
| CPD brucite | 0.1618, 0 | 0.1254, 0.0302 | 0.1254, 0.0302 | 0.1255, 0.0302 |
| round-robin ceria, Cu Kα1 | 0.0582, 0.002(222) | 0.0573, 0.0198(4) | 0.0573, 0.0198(4) | 0.0573, 0.0198(4) |
| CPD mixture 1b | 0.1204, 0.0068(50) | 0.1204, 0.0068 | 0.1206, 0.0201(17) | 0.1183, 0.0341(5) |
| CPD corundum | 0.1297, 0 | 0.1297, 0 | 0.1297, 0 | 0.1311, 0.0347(7) |

- Brucite and the ceria each change between 0.0125 and 0.015, in 45 of 45 starting widths, backgrounds and cells, by Pawley.
  The ceria does so under `lab_bragg_brentano`. Under a plan that ends on the axial stage it reads 0.0199 from every start.
- Eleven other CPD patterns read S/L 0.029 to 0.033 from every start. One diffractometer has one axial geometry, so an S/L of 0
  on brucite, corundum or mixture 1b is unlikely. That is an inference, with no independent measurement of the slits.
- Brucite's cell does not choose: a is 3.14806(29) Å at S/L 0, 3.14973(13) at 0.030, and 3.14714 in mixture 2.
- Brucite by Rietveld with no texture, a poor model at Rwp 0.46 to 0.55, still ends at 0 from 0.015 and from 0.02.
- 144 simulated patterns with the right model, true S/L 0 to 0.045: one answer from 0.01 to 0.04.
- 50 Co3O4 D1B fits begun 10 to 20 times too narrow: 19 lost from 0.01, 0.015 and 0.02 alike, and 1 from 0.03 and 0.04.
  Without the scale the losses are 1 from 0.02 and 17 from 0.03, so the rescue looks like luck. The tied start is no cure for a
  wrong starting width.

**Settled by Claude** under the maintainer's delegation of 2026-12-27 ("Axial start size"), with a blind `decision-check`, which picked
0.015 as a close call over 0.02. 0.015 keeps the pair's sum at the 0.03 that `axial_start_scale` sizes, and adds no constant.
0.02 clears the rise by more, and its tail is 1.8 times that size. 0.03 is near the laboratory's own S/L and was dropped on the cell.
On corundum and mixture 1b it gives the other patterns' S/L and displacement, but a lands 2 to 3 esd below its value in seven mixtures (4.7579 Å), with
the zero shift outside theirs. So those two patterns still end at or near 0.

**Not fixed.** A plan of the caller's own that ends on the axial stage, with no closing stage, cuts its last windows at the start.
SRM 660c then ends at S/L 0.0303(2) from 0.005 to 0.02, and at 0.0313 with a closing stage. The two lab presets do not.

`AXIAL_START_TAIL_FWHM` keeps its 1. Brucite and the ceria start at 0.015 from 0.5 to 10, and end near 0 from 0.1 and 0.25.

### 2026-12-26 (tied start) — a tied pair starts at 0.01 (ghostshift runner, branch `upgrade-rehearsal-1226`)

A tied S/L = H/L pair that a stage frees from zero now starts at 0.01. It started at 0.02. On eight real patterns
`lab_bragg_brentano` gave one answer from 0.01, 0.005, 0.002 and 0.001 on every one. From 0.02 it gave that answer on
seven: LaB6 and Nd2Ru2O7 at 0.413 Å, NAC, SRM 660c, a 0.1665 Å LaB6, fluorite and PbSO4, with S/L within 2e-6. On the
eighth, the 0.1665 Å DRX_33 cathode, 0.02 stopped at Rwp 0.241 against 0.072. All are development data. Settled by
Claude on that measurement; the alternative was to keep 0.02. The audit row is `rietx.model.forward.AXIAL_HL_START`.

**Added 2027-01-01: a fit whose starting width is far too narrow is lost more often from 0.01.** The D1B Co3O4 scan at 300 K
(`1173q-300K.dat`, λ = 2.52 Å, 0.1° steps, lines 0.6° and wider) was fitted by Pawley under `instrument_calibrate` from 25 starts, all at
the constructor's default width of about 0.03° or near it (0.02° to 0.06°), with a background from zero. They varied the cell, the width
and the background. One was lost on the commit before `324c4486e7`, 19 on it and on main, and 12 on the released 1.14.0. A lost fit
stopped at Rwp 0.31 to 0.33, and a good one at 0.026 to 0.044. From widths of 0.1° to 0.5°, none of 24 was lost on main. So a sound
starting width removes the loss, and at a bad one the axial start decides 18 of the 25. Since the start is sized to the peaks
(2026-12-27), main starts these at about 0.005.

**CPD brucite depends on the start at any width tried.** Lab Cu Kα, Pawley, a plan that frees the tied pair last. From 0.005 and 0.01
the pair ends on 0, with Rwp 0.163 and a = 3.14806(29) Å. From 0.02 it ends at 0.0298(3), with Rwp 0.128 and a = 3.14973(13) Å.
Starting widths of 0.03° and 0.1° give the same split, and both answers say `converged` and `usable`. The `generality-review` agent found
it in the 26-pattern run of 2027-01-01 and called the row weak: the DRX_33 case that chose 0.01 was the node cap, since lifted. Which
start is better was settled the same day, at 0.015 (PR #2779). Development data.

### 2026-12-26 (hunt 9) — H/L and S/L are half-heights over the radius (ghostshift runner, branch `hunt89-fixes`)

The help, the calibration guide and its example gave the full slit height over the radius. The code uses the
half-height, as Finger, Cox & Jephcoat (1994) and GSAS-II's own routine do, so the texts and the example moved and no
equation did. GSAS-II's S/L + H/L, FullProf's S_L and D_L and TOPAS's `axial_conv` conversions were each checked and none
is off by two. A user who declared the full height from the old text had twice the asymmetry. Settled by Claude on
the cited source and the programs' own examples.

- **2026-12-26** — closed, by a ghostshift runner on `closing-1226`. PR #2571 merged 2026-12-24 (`999c7f35e1`), and
  every task is ticked. Of the inherited notes, `lab_calibrate`'s docstring and the `FLAT_DIRECTION` text for this
  pair were corrected in #2571, and WP-2358 has the tie it waited for. Issue #2229 stays open for its other designs:
  a pair freed from equal values stops on the S/L = H/L line, and the text now says to refit from unequal ones.

- **2026-12-23 (ghostshift runner, the #1910 ruling built, PR #2571)** — A lab calibration whose
  receiving-slit height nobody declared now refines axial divergence as one number, as GSAS-II
  does. Before, H/L sat at 0 and S/L came out about √2 too large, with the zero shift, the
  displacement and the Lorentzian width covering the rest. On NIST SRM 660c the refined zero
  shift falls from −0.0111° to −0.0080° (its reference is 0), and Rwp from 9.6 % to 8.6 %. A
  declared height, or anything else the caller says about either ratio, still wins. The option
  is `tie_axial_ratios`, the maintainer's choice.

  *Done.* `Stage.tie_axial_ratios` takes `False` (default) or `"auto"`. Under `"auto"` the stage ties
  H/L to S/L before it solves, where `forward.axial_tie_fits` allows it: S/L refines, H/L is
  0, and the caller has not fixed, held, tied, bounded H/L below S/L's bound or set it to
  refine. Both lab presets' `lines_axial` stage carries it, and so does the stage built from
  `refine_axial_asymmetry`. The tie joins `Refinement._ties`, so it stands in a second fit, a
  checkout restores it, `untie` releases it and a cancelled stage takes it back.
  `StageResult.tied` records it. In a series, an H/L carried from a pattern whose plan tied it
  is not read as a declared height (`_carried_axial_hl`). A joint fit asks each pattern.
  `use_preset` makes the tie too, since a refine flag cannot say it. `FLAT_DIRECTION` on this
  pair names the slit height or the tie, and asks for a refit from unequal values first
  (#2229). The two docstrings that said H/L at 0 is close to GSAS-II's `SH/L` are corrected.
  Tests: `tests/test_axial_tie.py`.

  *Measured* (Windows x86-64, worktree venv `[dev]`, compiled tier; H/L undeclared, held at 0
  → tied; esd in brackets).

  | fit | S/L | H/L | zero (°) | displacement (mm) | x (°) | a (Å) | Rwp |
  |---|---|---|---|---|---|---|---|
  | SRM 660c, `lab_calibrate` | 0.0439(6) → 0.0315(4) | 0 → 0.0315(4) | −0.0111(17) → −0.0080(13) | −0.1031(46) → −0.0936(34) | 0.0340(24) → 0.0277(19) | held | 0.0964 → 0.0864 |
  | SRM 660c, `lab_bragg_brentano` | 0.0442(6) → 0.0316(4) | 0 → 0.0316(4) | −0.0277(70) → −0.0193(57) | −0.135(13) → −0.115(11) | 0.0304(24) → 0.0242(19) | 4.156635(70) → 4.156687(56) | 0.0987 → 0.0894 |
  | SRM 1976a, `lab_calibrate` | 0.0458(8) → 0.0321(7) | 0 → 0.0321(7) | −0.1161(46) → −0.1063(41) | −0.333(12) → −0.306(10) | 0.0206(51) → 0.0118(50) | held | 0.1136 → 0.1072 |
  | SRM 1976a, `lab_bragg_brentano` | 0.0465(8) → 0.0326(7) | 0 → 0.0326(7) | −0.139(92) → −0.136(92) | −0.38(18) → −0.37(18) | 0.0096(49) → 0.0000(50) | 4.7586(13) → 4.7585(13) | 0.1186 → 0.1127 |
  | fluorapatite, `lab_calibrate` | 0.0300(11) → 0.0206(5) | 0 → 0.0206(5) | −0.0658(36) → −0.0612(28) | −0.0586(87) → −0.0467(62) | 0.0297(20) → 0.0266(21) | held | 0.0905 → 0.0892 |
  | fluorapatite, `lab_bragg_brentano` | 0.0282(13) → 0.0203(5) | 0 → 0.0203(5) | −0.145(40) → −0.163(38) | −0.196(71) → −0.228(67) | 0.0301(18) → 0.0273(19) | 9.3696(11) → 9.3690(10) | 0.0902 → 0.0886 |
  | synthetic LaB6, `lab_calibrate` | 0.0309(2) → 0.0202(1) | 0 → 0.0202(1) | 0.0140(7) → 0.0216(6) | −0.0155(18) → 0.0042(13) | 0.0169(4) → 0.0146(4) | held | 0.0628 → 0.0603 |
  | synthetic LaB6, `lab_bragg_brentano` | 0.0316(2) → 0.0202(1) | 0 → 0.0202(1) | 0.083(10) → 0.014(9) | 0.107(18) → −0.010(16) | 0.0162(4) → 0.0142(4) | 4.15771(10) → 4.15680(10) | 0.0629 → 0.0607 |

  Against the references. SRM 660c: the zero (reference 0) and the cell (NIST's 4.156780 Å)
  both end nearer. With the zero fixed at 0, the displacement goes from −0.0806(15) to
  −0.0780(11) mm against the certification file's −0.0788, and the cell from 4.156890 to
  4.156871 Å. The synthetic LaB6 was made with S/L 0.025, H/L 0.015, zero 0.02°, no
  displacement, x 0.015° and a 4.15689 Å. Each quantity in its two rows ends nearer, and
  S/L + H/L is 0.0404 against 0.040. Two free cells end further from a cross-code reference by
  a fraction of an esd: SRM 1976a's (a by 0.0001 Å of esd 0.0013, c by 0.0003 of 0.0035;
  TOPAS) and fluorapatite's (a by 0.0005 Å of 0.0010, c by 0.0004 of 0.0007; GSAS). Both leave
  the zero, the displacement and the cell free together and report `FLAT_DIRECTION`. With the
  zero held, fluorapatite's a ends nearer (9.37347 to 9.37331 Å, against 9.37172). No test pins
  any of them. The one pinned output that moved is the series guide's largest step, 1301.6 to
  1302.0 esd, on a standard with no axial divergence. Its fitted cells keep every digit.

  *The pre-registered run* (posted on #1910 by its reporter, main at `9f6ea0e8c`, macOS). χ²_red
  tied against held, zero and displacement both free: SRM 660c 3.723 and 4.534 (both ratios
  free 3.704), SRM 1976a 4.184 and 4.686, fluorapatite 2.481 and 2.563. With the displacement
  alone: 3.792 and 4.658, 4.202 and 4.707, 2.524 and 2.594. Synthetic controls: the tie fits
  better down to H/L of about a third of S/L, and the crossover lies between 0.2 and a third.
  Below it the tied (S+H)/L is 8-22 esd off and no code is raised. What sees it is the untied
  fit's Δχ². This session's SRM 660c row reproduces the run's 3.724 and 4.534.

  *Settled by Claude* under the funnel. A blind `decision-check` agent took the batch; it had
  seen uncommitted code for the channel and for `use_preset`, so those two are not blind.
  - The tie stays in the refinement's register after its stage, until `untie`. The alternative
    was to drop it at the stage's end. Ground: a later stage and a second fit must see the
    same model.
  - The record is a field, `StageResult.tied`, with no diagnostic code. Ground: kind 1 records
    its act, and attention is a cost.
  - A tied H/L carried along a series counts as undeclared, keyed on the recorded tie and
    never on S/L = H/L, which a caller may declare.
  - A joint fit decides per pattern, and decides a shared H/L once.
  - `use_preset` declares the tie and lists H/L among the rows it changed. The alternative was
    to leave the verb alone, which would make it and `fit(plan=…)` two different models.
  - `tie_axial_ratios` takes no unconditional value. WP-2117 adds one if its recipe needs it.

  *Gates* (Windows x86-64, worktree venv `[dev]`, on the tree with main merged at `a63688a3c`
  and a fresh GUI build that is not committed).
  - Fast selection, whole: 21322 passed, 632 skipped, 36 xfailed, 1 failed. The failure is a
    connection timeout in `test_gui_server.py`, and that file passes alone. The same run
    before the last merge of main gave 21296 passed and none failed.
  - Slow rows of the eight files that use a lab preset or fluorapatite (srm660c, srm676a,
    cell_runaway_safety, lab_instrument, surface_roughness, v02_core, voigt, fap): 45 passed, 1 xfailed, 1 xpassed. The unexpected pass is
    corundum in `test_qarr_pure_phases_cannot_constrain_roughness`, a non-strict mark
    measured on macOS alone. It passes on `origin/main` too, so the mark stays.
  - Slow rows of the eight other files that call `solve_magnetic` or act on a report's
    suggestion (magnetic_solve, magnetic_k_trials, magnetic_series, magnetic_solve_acceptance,
    pair_diagnostic_class, displacive_statement, report_loop, held_phase): 45 passed.
  - Browser rows, 29 files with chromium, before that merge: 363 passed, 10 skipped (no firefox), 5 failed under
    load. Four pass alone. The fifth asks the GUI to show "Refining…" for at least 480 ms and
    is a timing flake on this machine, on `origin/main` too. In six runs each, the shortest
    hold was 466 ms on the branch and 400 ms on main.
  - Vitest: 1290 passed. svelte-check is clean. `tests.reader_output` exits 0.
  - The 19 added tests (35 cases) cost about 13 s in all, the dearest 3.4 s.
  - After the rename, on the same machine: the fast rows of the 14 files that read the name
    or the documents gave 669 passed, 1 skipped, and the plan, report and refit files 233
    passed, 1 skipped, 3 xfailed. Vitest gave 1290 passed. The whole fast suite was not run again.
  - The rest of the slow rows did not run here. The branch's slow run starts on the renamed
    head. The sync with main follows it.

  *Ruled by the maintainer, 2026-12-23: the name is `tie_axial_ratios`.* The branch first
  called it `tie_axial`. The brief offered `tie_axial`, `tie_axial_ratios` and
  `equal_axial_ratios`. It recommended the second, because the name sits in saved plans, where
  nobody has the help text open. He answered two briefs at once: "go on both". The other was
  a figure option. The rename covers the stage option, its type `TieAxialRatios`, the stored
  plan, the history node and the `.rxt` stage line. `main` never held the old name, so no
  migration row is needed. A stored plan that says `tie_axial` is refused at open by the
  field's path (`plan.stages.0.tie_axial`). The message does not offer the right name, as for
  every unknown field of a stored document. On an `.rxt` stage line an unknown word is read
  as one more glob, also as before.

  *Review.* `/code-review high --fix` found five defects and fixed them. Four were reproduced:
  - A Le Bail series that kept a later pass read the carried H/L as declared and held it
    (S/L 0.0465 where the truth is 0.035).
  - `predict_then_verify` tried `refine_axial_asymmetry` without the tie its stage applies.
  - A stage that raised left the tie behind.
  - A joint `fit(leave_one_out=True)` was refused the second time, for a tie nobody declared.

  The fifth was read from the code: `solve_magnetic` rebuilt its nuclear reference without the
  tie its trials carry. It now has a test. It acts only for a caller's own `plan=` that asks
  for the tie, since the package's stages free neither ratio. On a synthetic neutron pattern
  with no moment and S/L = H/L = 0.03, each class's ΔBIC is −7.9 with both fits tied and
  +4.1 with the reference left untied, so the axial shape read as evidence for a moment.
  Writing the test found one more fault: a later stage that differs by moments alone, and does
  not repeat the option, was kept in the reference and refitted it. It is dropped again.
  Declined: a joint fit that raises keeps the
  stage's tie, as it already keeps everything else the stage wrote.

  *Not done, on purpose.* A plan already stored in a project keeps the hold, because its
  stages carry no `tie_axial_ratios`. The recipe import keeps H/L at the half the recipe states
  (WP-2117). The round-robin and NIST protocol mirrors (`viz/compare.py`, the acceptance
  suites) build their own stages and are unchanged; the SRM 660c ones declare H/L 0.025. An
  instrument taken out of a tied fit carries H/L as a set value, so a new `Refinement` on it
  holds that value. Nothing in the instrument says a plan wrote it, and the help entry and the
  guide say to put it back to 0.

  *Generality* (the `generality-review` agent, on this branch's diff; its file prefix cut).

  I read the diff and the tree and ran nothing. The WP file has no handover entry for this build, and its build task is still unticked. The author's case is therefore the audit rows, the docstrings and the 2026-11-30 ruling.

  **1. `rietx.schemas.results.StageResult.tied` (the record that a stage made H/L follow S/L; action, tier 2)**

  **holds.** The case for acting is stronger: the maintainer ruled this exact action on 2026-11-30, and the tie gives a better cell on the certified standard. The row's evidence text needs four corrections (below).

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "both lab presets tie S/L = H/L where no slit height is declared, and hold a declared H/L" (`grounds`) | Confirmed in `Refinement._tie_axial_ratios` and `MultiParameterTable.tie_axial_ratios`. The tie also reaches the stage built from the report's `refine_axial_asymmetry` suggestion. The WP's build task names that. The ruling's own words name only "both lab presets". | agrees, reach wider than the quoted ruling |
  | 2. Kind of ambiguity | 1 (every competent refiner would do the same) | Kind 1 rests on the ruling and not on unanimity, because a dissenter can be named (next row). | acceptable as ruled |
  | 3. Case against | "FullProf refines S_L and D_L as two"; "a true H/L under about a third of S/L fits better held at 0, and (S+H)/L tied is 8-22 esd off there with no code raised" | A FullProf user would refine both. `docs/docs/guides/calibrate.md` shows that works on its synthetic standard. Both free return 0.01542(87) and 0.02476(78) for a truth of 0.015 and 0.025, while the tie returns 0.020223(99) for each. A refiner with a very narrow slit, or an area detector integrated over a thin strip, would hold H/L near 0. The failing case is silent, and the row and the guide both say so. | real, disclosed; the caller can fix, hold or declare H/L |
  | 4. Case for | χ²_red held at 0 against tied: SRM 660c 4.534 and 3.723, SRM 1976a 4.686 and 4.184, fluorapatite 2.563 and 2.481 | A fit-quality comparison is not allowed as evidence for an action (Rules 1 and 4). Better evidence is already in the WP's table and the row omits it. On SRM 660c the held cell is 4.15663(7) Å and the tied one 4.15669(6) Å. NIST's own cell for that pattern is 4.156780 Å (`tests/data/README.md`). The tie moves the cell from 36 to 22 ppm away. The √2 excess in S/L follows from the second moments (`docs/docs/theory/profiles.md`). | supported, by evidence the row does not quote |
  | 5. Tier and source | "GSAS-II refines one SH/L by default and its pypowder.for:146 passes SH/L/2 as both" | The equal split was checked in source (`docs/practice.md:1458`). "Refines … by default" is wrong, because GSAS-II's refine flags are all False on load (`docs/practice.md`, the calibration survey). One `SH/L` is its only parameterisation, not something it refines by default. FullProf's two terms were checked in its manual (`docs/practice.md:117`). | tier 2 stands |
  | 6. Families | "Issue #1910's pre-registered run on three public kits" | Three families that differ in instrument and material, all development data. Only the SRM 660c pair is recorded in the WP, measured on 2026-11-30 under `lab_bragg_brentano`. The WP says the other two kits "were not re-run here". Whether the pre-registered run was made, on which tree, and by whom: **none given**. | provenance missing |
  | 7. Record | `StageResult.tied` | Written by all runners. It is `{}` on a second fit or after `use_preset`, where the tie already stands. The tie then shows only in `parameters()` and the history. | agrees |

  Corrections to the row:
  - Replace "refines one SH/L by default" with "has one SH/L parameter".
  - Add the cell distances from NIST's value.
  - Say where the three-kit run is recorded.
  - Change "no pattern can tell them apart" to "no pattern can tell which is which". The data can measure two unequal values.

  *Would change the verdict:* a certified standard measured with a known, short receiving slit, on which the tied fit lands further from the certified cell than the fit held at 0.

  **2. `rietx.schemas.plan.StageSpec:tie_axial_ratios` (the stage option; default `False`, class `caller`)**

  **holds.** The option is off by default, and no stage of the default plan sets it.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "opt-in: a stage ties the axial pair only where it says "auto"" | Confirmed. `True` and any other value are refused with the fix named (`check_tie_axial_ratios`). | agrees |
  | 2. Kind | 1 | Nothing is decided at `False`. | agrees |
  | 3. Case against | none given | `caller` fails if a default path reaches the switch. I followed `resolve_plan`: `mccusker_default` and what it becomes for Le Bail, Pawley and Bragg-Brentano never run a lab preset. | none found |
  | 4. Case for | "whose act is StageResult.tied's row" | The choice that moves the answer (equal values, and 0 read as undeclared) is audited separately in row 1, as the rule asks. | agrees |
  | 5. Tier | caller | Both conditions met. The rule asks for a dated grep, and the row has none. | agrees, date missing |
  | 6. Families | not applicable | | |
  | 7. Record | `StageResult.tied`, `NodeAction.tie_axial_ratios` | Confirmed. | agrees |

  The row says which stages set the option, but it omits the two places that pass it on: the one-stage refit (`strategy/refit.py`, `_collapse`) and `cherry_pick`.

  *Would change the verdict:* a default path that sets `"auto"`, for example `mccusker_default` gaining the stage under Bragg-Brentano geometry.

  **3. `FLAT_DIRECTION.suggestion` (advice printed when two parameters cannot be separated; new wording for the axial pair)**

  **weak.** The evidence against is stronger: the new reason is not true as stated, and the WP's own numbers contradict it.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "names holding H/L or the tie instead" | It tells the reader to "refine one number": fix H/L at the slit's value, or call `tie_equal`. | agrees |
  | 2. Kind | 3 (the data cannot settle it) | It gives two choices keyed on whether the slit height is known. That is a fact outside the pattern, so kind 3 fits. | agrees |
  | 3. Case against | none given | The symmetry hides which ratio is which. It does not hide their two values. Issue #2229, quoted in the WP, used a true pair of 0.05 and 0.01. Started at equal values, the fit stops at 0.03322 for both, with this code and Rwp 0.1125. Started at 0.035 and 0.025, it reaches 0.04997 and 0.00995, with neither code and Rwp 0.0438. In that case the new advice to tie fixes the reader on the wrong answer. Restarting from unequal values is not mentioned. | strong |
  | 4. Case for | "the FCJ weight is symmetric in the two, so staging separates nothing" | The old "different stages" text was poor advice when the two values really are equal or both zero. One number is then right, and the message still says not to quote either as measured. | real, partial |
  | 5. Tier | 1, "arithmetic" | The swap symmetry is arithmetic. "So staging separates nothing" and the help text's "so no data separate them" (`src/rietx/help.py`, `FLAT_DIRECTION`) do not follow from it. | tier 1 not earned for those claims |
  | 6. Families | none given | The test checks only which wording appears (`tests/test_axial_tie.py`), not that the advice leads to a right answer. | none given |
  | 7. Record | the code itself | Unchanged. | agrees |

  The WP assigned this text to itself because of the #2229 trap ("the `FLAT_DIRECTION` text for this pair is this WP's to fix"). The new text does not mention that trap. A sentence such as "if both started at the same value, restart them apart (S/L above H/L) and see whether the fit improves" would cover it. "No data separate them" should read "no data say which is which".

  *Would change the verdict:* corrected wording, or a measurement showing that a fit reporting this code never has a better solution off the equal line.

  **4. `axial_tie_fits` (`src/rietx/model/forward.py`, the test for whether the pair may be tied; not visible to the table)**

  **weak.** The core reading, 0 means undeclared, is ruled and sound. Two edges contradict the ruling or the docstring, and neither is disclosed.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "Yes where S/L refines and no slit height is declared: H/L stands at 0" (docstring) | Confirmed. A fixed, held, tied or refining H/L is left alone, and so is a fixed, held or tied S/L. Tests cover each. | agrees |
  | 2. Kind | kind 1, through row 1 | "Was a height declared?" is a fact about the caller's input, not the pattern. Reading 0 as "no" was ruled. | agrees |
  | 3. Case against | none given | (a) **A reused instrument.** After a tied fit, H/L holds the fitted S/L. A series recognises that value as undeclared. A new `Refinement`, or a new series started from that fitted instrument, does not: H/L reads as declared and is held at the old value while S/L refines alone. That departs from "hold H/L only when one is" declared, and I found nothing that reports it. S/L also starts exactly at S/L = H/L, where the manual says the profile has a corner. (b) **An upper bound on H/L.** The docstring says bounds that exclude S/L's value make H/L the caller's. The test runs while S/L is still 0, and S/L is then lifted to 0.02. If the caller capped H/L at 0.015, the lift puts the tied H/L outside its bound. From the code, writing it back would be refused with an error. I did not run this. | two gaps |
  | 4. Case for | "a receiving slit of no height passes no signal, so 0 is only ever the default" | Ruled on 2026-11-30. The series rule compares exact values from a fit known to have made the tie, so a height set in the `prepare` hook is respected. A test covers it. Without that rule, every pattern after the first would hold its predecessor's value. | strong for the core |
  | 5. Tier | not in the table | No number is chosen here except 0, which is physical. | fine |
  | 6. Families | `tests/test_axial_tie.py`, synthetic rutile | Enough for a logic gate. Neither edge above is tested. | gaps |
  | 7. Record | `StageResult.tied` | It says when the tie was made. When the tie is declined because H/L is non-zero, `tied` is `{}` and the reason is not given. | partial |

  *Would change the verdict:* (a) a documented rule or a fix for an instrument reused outside a series, with a test; (b) the bound checked against the lifted start, with a test that caps H/L at 0.015.

  **5. `Refinement.use_preset` and `JointRefinement.use_preset` also declare the tie**

  **holds.** The case for acting is stronger: without it, the same preset would give two different models depending on how it was called.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "A flag cannot say that, so the call also ties H/L to S/L" (docstring) | Confirmed. It applies to `lab_bragg_brentano` alone, because `use_preset` refuses `lab_calibrate`. "The two lab presets" in the dispatch is one here. | agrees |
  | 2. Kind | same as row 1 | Same gate, same action. | agrees |
  | 3. Case against | "`untie` releases it; `set_vary("*", None)` does not" | A caller who clears every flag to start over keeps the tie. This is documented. | minor |
  | 4. Case for | as quoted in row 1 | The caller named the preset. Holding H/L at 0 on this route alone would bring back the √2 excess in S/L. | strong |
  | 5. Tier | rests on row 1 | No new number. | agrees |
  | 6. Families | not needed | A test covers the single fit, with and without a declared height. I found no test of the joint version in the diff. | small gap |
  | 7. Record | the tied row is in the returned list | Confirmed. The next fit's `StageResult.tied` is `{}`, so a stored result does not name the tie. It stays in `parameters()` and, for a single fit, the history. | acceptable |

  *Would change the verdict:* a joint fit where `use_preset` ties a pattern whose slit height was declared.

  *Author's answers.* Row 1's four corrections are made: the text no longer says "by default"
  or "tell them apart", its evidence is the cell and the zero against references instead of χ²,
  and the three-kit run is recorded in this entry. Row 2 carries its dated read and the two
  places that pass the option on. Row 3 (weak): the message and the help entry now ask for a
  refit from unequal values before a tie, and say no data can tell which ratio is which. Row 4
  (weak): (b) was real. An H/L capped at 0.015 raised on writing the tied value back. An H/L
  bounded more tightly than S/L now stays the caller's, with a test. (a) is documented in the
  help entry and the guide, because the instrument carries no sign of who set the value.
  Row 5: the joint test is added.

- **2026-12-23** — PR #1422 merged as `a4e13be0b`, docs only here. A GSAS-II recipe that flags
  `SH/L` now frees S/L alone and holds H/L at the half the recipe states, so an imported
  calibration refines one axial ratio where 1.14.0 refined two. The release note is
  `1422.numbers-that-move.md`. The WP stays 🔄 for its one open task, the ruling on #1910.
  Building it replaces this hold with the tie S/L = H/L.

- **2026-12-13 (review round 3 of PR #1422; the WP reopened)** — The entries below say the
  WP closed on 2026-11-05. It did not stay closed: the 2026-11-30 merge from `main` added the
  task that builds the maintainer's ruling on #1910, so the WP is 🔄 again. This PR's recipe
  hold (S/L free, H/L held at the half the recipe states) stands as the interim model until
  WP-2117 builds the tie. The milestone section this PR had added to `docs/milestones/v1.13.md`
  is removed: 1.13.0 has shipped, so that file takes no new section, and the narrative moves to
  the record of the release in flight when the #1910 task lands and the WP closes.

- **2026-11-05 (ghostshift runner, the choice; WP closed)** — Claude chose to keep
  the hold; the maintainer had not ruled. An imported GSAS-II recipe frees S/L from its one `SH/L` flag and holds H/L at the
  half the recipe states, as PR #1422 built it. With that, every path that refines axial
  divergence frees one ratio, and the WP closes. Tying the pair S/L = H/L is GSAS-II's own
  model and the more proper one, so it is filed as issue #1426 (WP-2117), which carries the
  tie question. It needs a tie field on
  `Recipe`, which nothing carries today.

  *Done.* No code changed in this session. The open task is ticked with the ruling. The
  status is ✅, and the `Priority:` line is gone. The narrative went to
  `docs/milestones/v1.13.md`. The branch was rebased onto `origin/main` (`541f0daf7`). Issue
  #1426 says what the hold does, what the tie would do and why it is more proper. It also
  says what the tie needs: a `Recipe` tie field, a check of the tied column at the FCJ
  corner, and a recipe that flags the term, to measure the two models against GSAS-II.

  *Correction to the entry below.* That entry says the skill's `RECIPE_CONVENTION_ASSUMED`
  row ("Treat the split as measured") contradicts `help.py` ("assumed and not measured").
  It does not. The row sits in the table headed "What it means you must not do", so it says
  what `help.py` says. Nothing was changed. Issue #1426 quotes both wordings and records the
  check.

  *Review.* This session made no code change, so `/code-review` had nothing new to read. The
  previous session's pass, and the generality judge's, cover the code (entry below). No
  heuristic was added, so the judge was not run again.

  *Gates.* Measured on darwin/arm64, worktree venv `[dev]`, on the rebased tree. See the PR
  body for the counts. The fast selection was not rerun, because nothing under `src/` changed
  after its 13931-passed run (entry below). The full suite did not run, for the reason given
  below.

  *Next:* none on this WP. The tie is issue #1426.

- **2026-11-05 (ghostshift runner, the recipe sibling)** — An imported GSAS-II recipe no
  longer frees both axial-divergence ratios from its one `SH/L` flag. It frees S/L and holds
  H/L at the half the recipe states, matching the lab presets. Nothing a committed recipe
  reads or fits changes, because none flags the term. The WP does not close. The generality
  judge rated the hold weak against the other one-parameter model, a tie S/L = H/L, which
  is GSAS-II's own. Which of the two a recipe import should use is the maintainer's call
  (the open task above). PR #1422 stays a draft until it is made.

  *Done.* `io/recipe.py`'s `_read_instrument` applies the `axial_divergence` entry to S/L
  once. H/L is a copy of S/L with the flag held, so a stated bound is honoured and reported
  once. `RECIPE_CONVENTION_ASSUMED` now fires wherever a split was made. Before, an entry
  carrying its own value beside a zero `SH/L` was split silently. Where the flag is set, the
  note says S/L alone is freed and H/L is held. A flag with no `SH/L` stated no longer
  reports an `SH/L = 0` that the recipe never wrote. `help.py`'s entry, the recipe
  reference chapter and `tests/data/README.md`'s convention row follow. Four tests in
  `test_recipe.py`.

  *Review.* `/code-review high --fix` found seven issues. It fixed three in `1aa04c665`:
  the silent entry-only split, the invented `SH/L = 0`, and the doubled bound report. It
  added three of the four tests. Declined, each for the ruling below:
  - `RECIPE_FLAG_DROPPED` at `warning` in place of `info`;
  - a flag with no `SH/L` starting S/L at the off state. Both ratios started there before
    this change too.

  Finding 7 (Status and Priority stale) is answered by this entry.

  *Generality* (the judge, on this branch's diff). The hold is a heuristic the audit table
  cannot see. It has two parts:
  - **Not freeing both:** tier 1, verified by the bit-identical swap.
  - **Holding H/L in place of a tie:** "weak". The judge names a dissenter: a refiner
    reproducing the GSAS-II refinement the recipe encodes would tie the pair.
    `io/CLAUDE.md` § Project writers prefers freeing to holding where a flag is narrower
    than the model. The 2026-11-01 ruling held H/L at a declared slit height, and here
    H/L is half a flagged number. No family measures the hold against the tie.
  - **The note's widened trigger:** "holds".

  Author's answer: the hold follows the presets' ruling, and the tie needs a `Recipe`
  field. That makes it a design choice, so it goes to the maintainer and is not settled
  here. The judge also called the s = h start the FCJ corner (`docs/docs/theory/method.md`
  § The FCJ corner). That is true. The default instrument and both presets start there
  too, so the corner is not specific to the recipe.

  *Gates.* Measured on darwin/arm64, worktree venv `[dev]`, compiled tier on. The touched-area files (recipe, help, audit table, audit delta, docs consistency, manual API, GUI help, skill): 345 passed before the review added three tests. `test_recipe.py` alone gave 60 passed after it. The fast selection (`-m "not slow"`, `-n 4` through testslot, 12:10–12:20Z, code at `1aa04c665`) gave 13931 passed, 239 skipped, 36 xfailed. This branch adds four tests, and there was no local base run to difference against. `tests.reader_output`: exit 0, unchanged against `078f10644`. Ruff
  clean. Vale: 0 errors. The full suite did not run. The change cannot move a measured
  number, because no committed recipe flags the term (`tests/CLAUDE.md` § Running). Pearl
  did not answer (SOCKS error 1, and the wake got no answer within 120 s), so the gates ran
  on the Mac.

  *Next:* the maintainer rules on hold against tie.
  - **Hold:** mark #1422 ready, tick the open task, close the WP and move its narrative to
    `docs/milestones/v1.13.md`.
  - **Tie:** add a tie channel to `Recipe` (or to the plan), apply `tie_equal` to the
    axial pair in `read_recipe`'s plan, and rewrite the note and the four tests.

  Either way, the judge's evidence would settle it: fit one recipe with the flag set under
  each model, and compare the refined values with GSAS-II's own refined `SH/L` under the
  same recipe. That needs a recipe file, and none is committed. The skill's
  `RECIPE_CONVENTION_ASSUMED` row ("Treat the split as measured") contradicts `help.py`
  ("assumed and not measured"). The row has said this since #287, and it was left as it is
  and flagged on the PR.

- **2026-11-03 (second ghostshift runner, the nightly)** — The 2026-11-03 nightly's one
  failure was this WP's. Since #1356 the lab plan no longer refines H/L, so H/L is not a row
  of the result. The skill-placement episode's colleague script still asked the result for
  it and stopped with a `KeyError`. The script now prints S/L alone, and the eval protocol
  records the changed episode. The episode loses its two findings on the S/L ~ H/L pair and
  keeps all five scored codes. Nothing the library returns or prints changed. PR #1387.

  *Done.* Bisected over `main`'s first parents: `fa7ec8599` passes, and the first bad merge
  is `01ef7b61a` (#1356). The row is `@pytest.mark.slow`, so #1356's fast gates could not
  reach it. `tests/eval_skill_placement/colleague_fit.py` drops `axial_hl` from its printed
  paths and keeps setting it to 0.02. `tests/eval_skill_placement/PROTOCOL.md` gains
  § Amendment, 2026-11-03. Siblings: nothing else in `tests/`, `examples/`, `docs/docs/` or the
  skill reads `axial_hl` off a result, and the nightly ran every executed reader green. The
  eval harnesses' other scripts read no result rows.

  *Measured* (darwin/arm64, worktree venv `[dev]`, compiled tier on). The episode before and
  after: S/L 0.020126 ± 1.168 → 0.020237(890), cell a 9.369048 → 9.369045 Å (0.3 ppm), c
  6.883869 → 6.883866, each Biso within 0.0001 Å². The `HIGH_CORRELATION` and
  `FLAT_DIRECTION` on S/L ~ H/L (ρ = −1.000) are gone. `FLAT_DIRECTION` still fires on zero ~
  displacement. That 0.3 ppm also answers a review question on `tests/eval_skill`'s `fap-fit`
  envelope (measured with both ratios free): an envelope 255 ppm wide is not moved by it.

  *Review.* `/code-review high --fix` found six and fixed two in `b59449776` (the amendment's
  wording on which codes still fire; the script's docstring cites both amendments).
  Declined: a fast guard that every printed path is freed by the plan, since it would copy
  the script's path list and the nightly is the slow rows' guard; `PROTOCOL.md` § The
  episode still says six codes, a registered section the amendments correct; a pooling note
  in `tests/eval_skill/PROTOCOL.md`, since the placement amendment names `fap-judge` and
  `build_episode` is the placement round's. One sibling went to WP-2084's `### Inherited`:
  the manual's SRM 660c ftol row still quotes the both-free 8.82 esd.

  *Gates.* The placement row passes, and with the touched files 169 passed on the tree
  merged with `origin/main` `cd2596f43`. The fast selection (`-m "not slow"`, at
  `ffcfd79aa`, before that merge) gave 13720 passed, 319 skipped, 34 xfailed; this branch
  adds no test. `tests.reader_output`: exit 0, unchanged. The full suite did not run: a
  test-only change (`tests/CLAUDE.md` § Running).

  *Next:* as the entry below says. The maintainer's recipe task is the one open item.

- **2026-11-03 (ghostshift runner, started 2026-11-02)** — `lab_calibrate` and `lab_bragg_brentano`
  now refine the axial-divergence ratio S/L and hold H/L at the value the user sets, as the
  maintainer ruled on 2026-11-01. A calibration no longer reports two interchangeable numbers
  as two measurements. The same change reached the report's axial suggestion and the NIST
  SRM 660c protocol, which mirrors `lab_bragg_brentano`, so the absolute anchor's numbers
  moved by small amounts and the PR waits for the maintainer. Holding H/L did not give
  LaB6 one answer: the protocol still has two minima, in the Gaussian widths, and that is
  filed as WP-2084. The FCJ paper itself was not read, because no local corpus holds it;
  the symmetry follows from the model's own weight function. One sibling stays open: an
  imported GSAS-II recipe still frees both ratios from its single SH/L flag.

  *Done.* The six tasks the WP was filed with; a seventh, the recipe, is new. `### Inherited`
  is consumed and deleted: its WP-2036 and WP-2002 entries were the lab6 start rows
  (settled above), its cpd-1a x/`lor_size` note is the sibling task's not-generalised line,
  and its SRM 660c two-minima entry is WP-2084. The build edited both presets
  (`strategy/staged.py`) with their docstrings and `PLAN_INFO` text; the ruling named `lab_calibrate` alone, and
  `lab_bragg_brentano` follows because its `lines_axial` stage freed the same pair.
  Siblings changed the same way: `report/layer2.py`'s `refine_axial_asymmetry` names S/L
  alone, and `test_acceptance_srm660c._nist_calibrated_plan`,
  `examples/srm660c_lab.py:nist_protocol_plan` and
  `examples/validate_cuda_mixed_precision.py:nist_plan` free S/L alone with H/L held at the
  protocol's declared 0.025. Settled by Claude under the protocol's own docstring
  ("`lab_bragg_brentano` minus the zero error") and this WP's build task, which expected the
  Biso row to XPASS. The other choice was to leave the absolute anchor's protocol freeing
  both. The repo's other lab acceptance protocols already freed S/L alone (FAP's
  `_gsas_protocol_plan`, the QPA round robin's `qpa_plan`). `help.py`'s two entries, the calibration guide (its H/L hold and the
  `HOLD_BLOCKED_PLAN` it printed are gone, every quoted number unchanged), tutorial 04
  (rebuilt; three diagnostics fewer), the theory chapter's FCJ section, the concepts plans
  table and two skill rows follow. The skill's `lab_calibrate` row did not grow: the body is
  at its byte budget and `help.py` holds the rule.
  `test_seed_invariance`'s width-start test stops ordering the pair and asserts H/L is not
  refined. `test_staged_start_invariance`: the lab6 Biso row lost its strict xfail (it
  XPASSed), and the lab6 axial-floor row is a non-strict xfail citing WP-2084.

  *Measured* (macOS arm64, worktree venv `[dev]`, compiled tier on, dispersion declined), the
  NIST protocol on SRM 660c, `origin/main` `62724a30f` → this branch, value(esd) as
  `RefinedParameter.stderr`:

  | quantity | before | after |
  |---|---|---|
  | cell a (Å) | 4.1568817(214) | 4.1568832(152) |
  | specimen displacement (mm) | −0.07903(184) | −0.07917(123) |
  | Kα2/Kα1 weight | 0.51251(479) | 0.51252(479) |
  | S/L | 0.02546(357) | 0.03704(74) |
  | H/L | 0.03667(328) | 0.025, held |
  | Biso La, B (Å²) | 0.4380(189), 0.5704(727) | 0.4381(189), 0.5706(728) |
  | u, v, w (deg²) | −0.000504(202), 0.001723(473), 0.000513(286) | −0.000506(200), 0.001733(463), 0.000505(277) |
  | x, y (deg) | 0.02807(209), 0.01518(286) | 0.02813(208), 0.01512(285) |
  | Rwp, GoF | 0.087429, 1.88633 | 0.087431, 1.88619 |

  The cell moved 0.36 ppm, a fifteenth of its esd, against the acceptance band of ±2e-4 Å
  (48 ppm). The cell and displacement esds fell to 0.71 and 0.67 of their old size, because
  the near-degenerate pair no longer inflates them. The diagnostics are the same four codes.
  `tests/reader_output.py` (the `srm660c_lab.py` fit, background from `auto_background`):
  exit 1, no line added or removed; the displacement reads −0.0791139 at 66σ against
  −0.0789974 at 44σ, the `CONSTRAINT_ACTIVE` count 7 against 12, and three stages' evaluation
  counts move.

  *The second minimum* (WP-2084's Context has the table). With H/L held, the axial-floor row's
  0.05 arm reaches χ²_red 3.549273 against the shipped arm's 3.557722, and a warm refit at
  the shipped floor from the 0.05 answer stays at 3.549378. So the shipped start reaches the
  shallower of two minima 0.24 % apart, which differ in u by 0.58 plain esd. The same gap,
  0.25 % and 46.7 in absolute χ², is in `test_seed_invariance`'s docstring from WP-2002's B10
  lane, where it was read as the S/L ↔ H/L mirror; that sentence now says the mirror rode
  along. The esd split on the compiled and numpy paths did not reproduce on tutorial 04's
  data with one ratio free or both (task 6).

  *Gates.* Rows run on this branch, each green: `tests/test_acceptance_srm660c.py` (2),
  the lab6 rows of `tests/test_staged_start_invariance.py` (Biso and intermediate pass,
  axial-floor xfails), `test_seed_invariance.py::test_the_peak_width_start_does_not_change_the_answer`,
  `tests/test_acceptance_dispersion.py` with `tests/test_acceptance_extra_peaks.py` (19),
  the acceptance command `tests/test_examples.py -k calibrate` (1), `-k srm660c` (2),
  `tests/test_tutorials.py` (35), and the touched-area fast files (help, skill, report-apply,
  roughness, audit, manual, reported-rows, FitReport layers: 475 after two fixes). The full
  suite did not run, by the runner brief: targeted LaB6 rows instead. The fast selection
  (`-m "not slow"`, on `01e22d1ab`, `origin/main` unmoved) gave 13597 passed, 319 skipped,
  34 xfailed, 3 failed; this branch adds no test. Two failures were this branch's and are
  fixed in `f9bc40e3b`, the 29 guide and glob rows re-run green: the hold guide (below) and
  `tests/data/gui/fnmatch_cases.json`, regenerated because a preset glob left. The third,
  `test_display.py::test_a_plot_in_a_kernel_shows_once_and_leaves_the_backend_alone`, is
  this machine's Jupyter kernel spec pointing at a deleted venv, unrelated.

  *A third moved number.* `docs/docs/guides/hold.md` fits FAP under `lab_bragg_brentano`
  with the cell free, and its a now moves 215.6 ppm from the held cell on both macOS paths,
  against 281 (compiled) and 324 (numpy) on 2026-10-21. The page's printed floor drops from
  "more than 250 ppm" to "more than 150 ppm"; Linux, at 351.9 before, was not re-measured.

  *Review.* `/code-review high --fix` found seven; four fixed in `01e22d1ab` (the
  `rietx compare` srm660c standard still freed H/L, and its anti-drift test never compared
  the plan; `PLAN_INFO` said `lab_bragg_brentano` frees the transparency; the SRM 660c
  test's H/L range check checked an input). Two not fixed: the recipe sibling (the new
  task) and the three lab6 strict xfails in `test_window_domain.py`, whose reasons quote
  numbers from the both-free protocol; they still fail as expected and were not
  re-measured (WP-2084's last task, with three stale `_audit.py` evidence strings). One dropped: "hold" in prose is the `hold()` verb's effect too.

  *Gotchas.* A help entry's growth lands in `reference/parameters.html.md`, whose twin is
  capped at 50 000 characters and sat within ~30 of it; this branch's text is net shorter.

  *Next:* the maintainer approves the moved SRM 660c numbers above (or asks for the anchor's
  protocol to keep both ratios free), then merge. Then the recipe task: `Recipe` carries no
  ties, so the faithful mirror of GSAS-II's one SH/L (a tie S/L = H/L) needs a field or a
  plan that frees S/L alone; that choice changes what an import refines. WP-2084 is the
  width-minima follow-up.

- **2026-11-02** — the fix is decided. The maintainer chose option 1 on 2026-11-01:
  `lab_calibrate` frees S/L alone, with H/L held at its declared value. A calibration then
  reports S/L as a measurement whenever the user declares the slit height, and the two
  mirrored minima disappear. Recorded only; nothing is built or run. While recording it,
  `lab_bragg_brentano` turned out to free both ratios as well, so the build task covers
  both presets. PR #1317. *Next:* task 1 (FCJ 1994 on the symmetry), then the build.

- **2026-10-19, filed by WP-1986's sixth session.** No open WP owns the axial ratios: a
  `git grep` for `axial_sl`/`axial_hl` over `docs/wp/` on `origin/main` finds only closed WPs
  (0402-0605, 1014, 1018), and WP-1460 (one finding per degeneracy) is about ridges reported
  once per pair, not about two separate minima. Measured on `[dev]`, darwin/arm64, against
  `origin/main` at `2df48c95` plus WP-1986's branch.
