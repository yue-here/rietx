# WP-2018 — The clash table: actions that read or move the same parameter, measured both ways

Milestone: generality · Status: 🔄 2026-12-24 — the corundum seed row restated after a red nightly (PR #2459); follow-ups #2264 (`b6db23ca5`) and #2273 (`c371c4774`) merged: owed groups (4) text and one test, (5) the March-Dollase floor and the ΔBIC half of (6) (Q14) are on `main`; PRs #2268-#2271, which carry groups (1), (2), (3) and the Q6 half of (6), are merged; every live pair has a verdict, C35 and the ramp halves of C3 and C18 included, and `compare_freed` and the rigid-body check charge a held column (PR #2523); the bound beside an active row (#2507) is built; the WP is complete but for Mike's answer on the distortion block test (#1075)
Track: The audits
Depends on: —
Priority: P3 2026-10-20 — split from WP-2002 by the maintainer; 38 candidate pairs found and none measured, and one past clash (WP-1320) changed a design

## Goal

For each pair of automatic actions that read or move the same parameter in one fit, the
measured interaction: Rwp and the parameter's value with the actions in both orders, on a
dataset that exercises both. A pair that interacts is reported with what it changes and
what a caller sees; a pair that does not is recorded as measured and independent.

## Context

**Why a clash table.** The generality milestone's plan review asked each audit to keep one,
because heuristics interact (`docs/milestones/generality.md`, the plan review): WP-1320
chose the fraction profile's axis because the collapse rule fought it. WP-2002's readers
listed 38 candidate pairs, deduplicated in `docs/wp/2002-batch/clashes.md` with the
parameter, both actions at file and line, the dataset that exercises both and which reader
named it. Nothing there is measured. Line numbers are of 2026-10-19 and have moved.

**Two pairs to start with.** C1 is WP-1320's clash: `profile_fraction` pins one width per
branch and refits through `run_stage`, against the stage-start hold and the collapse
restore. WP-1320 measured it under the pre-WP-1523 significance test and never since. C3 is
the cell window, the hold and the reset-and-hold that replaced the clamp (2026-10-20).

**What changed since the list.** The B8 cell reset replaced the clamp; the position bounds
went; Le Bail and Pawley now refine the emission lines; the package's own trials inherit
`phase_support_sigma` and `correlation_guard`. Re-derive each pair's file:line before
measuring, and drop a pair one of these changes dissolved, saying why.

### Inherited

- **2026-12-23, from the issue triage (#2507, found reviewing this WP's PR #2268): a bound that
  holds the answer beside an active inequality row is not reported.** Three species share a site
  with occupancies tied to sum to one, and the data hold only one. The free species that ends on 0
  reads `at_bound=True` with `FLOOR_HIT` when Co is the tied one, and `at_bound=False` with no
  finding when Ni is. *Reproduced at `a46df2922`* (Windows, `[dev]`) with both of the issue's
  scripts. The site case shows it in three of four seeds. On 3000 random bounded least-squares
  problems with inequality rows, a limit held the minimum in 1361. `active_mask` missed 119 of
  those, each exactly on its limit, and reported none that did not hold.
  *Cause.* `lm.minimize` reads a bound's multiplier as the sign of the gradient on that column
  (`optimize/lm.py:874`). An inequality row on its face adds its own share to that gradient and
  can turn the sign.
  *Options.*
  - (a) The reporter's: a value exactly on a limit, with a row on its face at the same column, is
    flagged whatever the gradient says. It amends a written rule, that the bound test asks whether
    the limit carried load and never whether the value is near one (WP-1434, root CLAUDE.md), so
    it is Yue's call.
  - (b) Solve the bounds' and the rows' multipliers together, and read the bound's own. It keeps
    the rule. The reporter found it recovers the missed bounds. The split is not unique where more
    limits meet than there are columns.
  - (c) `at_bound=None`, meaning not measured, wherever a row on its face touches a column on its
    limit. It keeps the rule and stops the false "no", and it raises no finding.
  - (d) Nothing.

  *Settled by Claude, 2026-12-23, and not ruled by Yue:* (b), with (c) where the split is not
  unique. Yue had said that day "resolve anything you're sure of, and bring any real decisions to me
  as full briefs". *Grounds:* WP-1434's rule stands, that the test asks whether the limit carried
  load. The reporter's (a) would amend that rule, and (b) answers its question correctly. *To
  build, now that PR #2268 is merged, which edits `bound_findings`:* solve the bounds' and the rows'
  multipliers together and read the bound's own. Report `at_bound=None` where more limits meet than
  there are columns. `profile_interval` takes the side from the finding's limit, since the sign of
  the residual cosine can point the other way. Issue #2507 stays open until it is built.
  *Built 2026-12-24.* `lm._limits_holding` solves the multipliers of the limits and the rows
  together, wherever a row on its face reaches a column on its limit. A limit that carries load in
  every split of the gradient holds, one that carries none in any split does not, and one that
  differs between splits reads `at_bound=None`. A row the limits already imply is left out, so X and
  Y on their floors keep their own flags. The rows' share is taken out of
  `LSQOutcome.residual_cosine`, so the sign of a `BOUND_HIT`'s `value` is the finding's limit, and
  `profile_interval` reads the side from it with no new field on `Diagnostic`.
  *Measured* (Windows, `[dev]`). The issue's 3000 random problems: 119 missed before, 0 after, and
  none reported that does not hold. The issue's site: the three seeds that read `False` read `True`.
  The acceptance, tutorial and example fits made 2830 solves, 386 with a held limit, and 15 changed
  their active set. None went from `False` to `True`. Eleven went from `True` to `False`, all a phase's
  `gauss_strain` or `gauss_size` on 0 beside a Γ_G² row, where the row carries the whole load. Four
  became undetermined: `profile.x` in the series guide and tutorial 05, and `profile.w` twice in the
  acridine test. *On finished results* (128, from the five files that hold 14 of the 15), no row's `at_bound`
  changed, because `CONSTRAINT_ACTIVE` names those widths. Eleven `FLOOR_HIT` warnings that repeated
  it are gone.
  *Judged on stack 14* (`generality-review`): `BOUND_HIT_COS_MIN` and `BOUND_HIT_ESD_FRAC` hold. `lm._ON_FACE` has a
  second use here, the zero test on a multiplier, which its audit row did not say and nobody had measured. On 2987
  random corners no flag moves between 1e-12 and 1e-7, one moves at 1e-6 and 50 at 1e-4. The row says so now.
  *Left open there, fixed 2026-12-25:* `profile_interval` found no far end for a species in such a
  three-way tie. A probe started with the other two where the fit left them, so the tied one started
  below its floor, and the refit refused it (`upper_stop="error"`). § Handover log, 2026-12-25.
- **2026-12-23, on PR #2523: the rigid-body check counts the parameters that were held.** Its
  Hamilton test takes that count in the number of parameters added and in its denominator, so
  `RIGID_BODY_MISFIT` can fire where it did not. No case in the test suite does. The PR's own entry
  left open whether the call goes to Yue. *Ruled by Yue, 2026-12-23 ("Go with your call", relayed by
  the shift lead):* it goes in as built. *Grounds:* a parameter the fuller model states is part of
  that model even where the data could not move it, no threshold moves, and only a caller who asks
  for the check meets it. A blind check picked the same, as a lean. *The alternative:* count only what
  the solver moved, as `main` did.
  *Next, built 2026-12-23:* the warning `RIGID_BODY_MISFIT` is gone, with its two thresholds and
  `BodyMisfitRow.fires`. The row's numbers are what a caller reads.

- **From WP-2002 (2026-10-21, 5th session, PR #1085).** The closing stage meets every per-stage action, measured by WP-2002's test lanes. `AIR_SCATTER_UNDECLARED` scores lower under it only because its fixture is drawn at the 2 % windows (redrawn at 1e-3, every claim holds). The stopped-early `BOUND_HIT` case and the interval's short-of-minimum case no longer occur, since the closing stage carries the fit to its minimum. `HOLD_BLOCKED_PLAN`, `STAGE_PATH_UNKNOWN` and `HIGH_CORRELATION` name the closing stage. A per-stage finding repeated on the same paths is now reported once, the latest (`refine._run_plan`). Under TRF the closing stage stops CPD brucite where one S_HKL esd collapses (t = -268), LM unaffected.
- **From WP-2002 (2026-10-21, PR #1085).** C20 measured: the Suortti roughness seed, 0.3 against 0, leaves Biso, the scale and b within 2.7e-3 of an esd on five lab patterns from three laboratories (`tests/test_seed_invariance.py`), but Pitschke's c under the same literal is not invariant (zincite lands in the turned-over regime from 0). C18 measured in part: the absent-phase hold flips between `intermediate_ftol` 1e-6 and 1e-9 on cpd-1a with zircon declared, under LM (`docs/wp/2002-batch/waiting.md` § B7). Polish both orderings to a fixed point from one common start: LaB6's polish fixed points are not unique.

## Non-goals

- Fixing a clash found here. A fix is the owning audit's, or a ruling for the maintainer.
- Pairs across fits in a series (WP-2003's).

## Tasks

- [x] Re-derive the 38 pairs against the tree; drop or merge the dissolved ones with a line
      each.
- [x] Per pair, the dataset that exercises both, chosen before running.
- [x] Measure both orders (or with and without one action, where order is fixed by the
      code): Rwp, the shared parameter, and its esd. PNGs to `tests/output/`.
- [x] The table in this file: pair, effect, size in esds, verdict (independent, ordered,
      or a clash). A clash goes to its owner WP's `### Inherited` or to the maintainer.

## The table

Rows are added as pairs are re-derived and measured. "Read" means the file:line was re-read
against `origin/main` at 4c55b9011 (2026-11-09); nothing in the three re-derivation tables is
measured. The measurements are in § Measured, and each pair's reading in § Verdicts.

### Re-derivation, the C3 family (2026-11-09, read only)

The post-solve clamp to ±15 % is gone. `refine.reset_cell_runaway` (refine.py:1805, called at
:5258 and :5502, read) now puts the **whole** free cell of a phase that left
`CELL_SAFETY_FRACTION` back at the stage's start values, and the caller holds it and solves once
more (WP-2002 B8, ruled 2026-10-19). Its docstring states it writes committed values only and
never a bound the solver sees.

| # | Status | Reason (file:line, read) |
|---|---|---|
| C3 | **live, to measure** | Still a triple, with the clamp replaced by the reset: the support window (`least_squares._freeze_cell_windows`, least_squares.py:2944, called :3196; `vector.cell_window`, vector.py:606, applied :4225), the absent-phase hold, and the reset (refine.py:1805). Dataset as listed: the 68-pattern in-situ series and #481's ramp |
| C3a | **live, unchanged** | The window still binds free entries only (vector.py:4218-4226 loops `self._free_idx`), so a held cell is never windowed; the tie case stays the only one where both act |
| C3b | **dissolved** | The clamp wrote the window edge and the collapse restore the stage start. The reset now writes the stage start too, and refine.py:5360-5365 makes the two holds disjoint (a path both reach is the collapse's), so both actions write one value and one record holds each path |
| C3c | **dissolved** | The clamp is gone. The reset acts after the solve on committed values and restores the cell the stage's own residual evaluated, whose volume is positive (refine.py:1821-1826), so the degenerate-cell guard, which acts during the solve, never sees a reset value |
| C3d | **dissolved** | The clamp moved θ after the solve, under a bound test reading the first solve. Now the reset's paths are held (`set_vary(reset_hold, False)`, refine.py:5406) before the second solve (:5469), whose outcome replaces the first (:5523), and `check_guards` (called :5563) takes `free = table.free_paths` (staged.py:2283) into `bound_findings` (:2355): a reset cell is no longer a free column when the bound test runs |

### Re-derivation, C1, C2 and C6 (2026-11-09, read only)

| # | Status | Reason (file:line, read) |
|---|---|---|
| C1 | **live, to measure** | `profile_fraction` still pins one width per branch (`trial.set_vary([axis], False)`, fraction_profile.py:216) and refits through `run_stage` (:224), so each refit meets the stage-start hold and the collapse restore (refine.py:5372-5399). The module's own account of the clash (fraction_profile.py:14-23) is still dated to the pre-WP-1523 test. Dataset: `tests/test_qpa_multimodal.py`'s two-basin fixture |
| C2 | **live, narrowed, to measure** | Since #1075 each probe starts from the fit's own free set (`fresh()`, parameter_interval.py:269-279: the pinned path and every path the fit held), so a probe can no longer free a cell the fit held. Its comment says a refit may still hold *more*, since a lower pinned scale can hide a phase the fit saw: that half of the pair is what to measure. Dataset: a weak phase in a weighed mixture, as listed |
| C6 | **designed apart, confirm by measuring** | `_significance_columns` (refine.py:2205-2218) still leaves out every column that moves only displacements, occupancies and other phases' scales, so the absent-phase test cannot read a scale-B ridge as absence. The docstring's 153.7σ against 0.02σ on the fluorite is why the exclusion exists, not a measurement of the pair; the WP-2002 reader asked for one. Dataset: `tests/test_scale_b_ridge.py`'s fluorite |

### Re-derivation, C4, C5 and C7-C38 (2026-11-09, read only)

Read by three delegated read-only readers at 4c55b9011 and spot-checked here at eight of their lines (forward.py:1766, instrument.py:1224-1226, :1539, :2340-2344, vector.py:1347-1348, :2867, refine.py:1742, :5062). Line numbers are that commit's.

| # | Status | Reason (file:line) |
|---|---|---|
| C4 | **live, to measure** | Ridge hold `_hold_scale_b_ridges` (refine.py:984, called :5193 and late :5421) against the µR/µt multiplier (`_absorption`, forward.py:1310, applied :2133): the ridge probe reads a phase component that already carries A(θ) and holds the Biso/ADP columns µR shifts; nothing separates them |
| C5 | **designed apart** | The collapse set is drawn from free paths (refine.py:697, called :5347) and the ridge hold is kept out of `phase_held` through `apart` (:5295), so a ridge-held B is never restored by the collapse (:5384-5389) |
| C7 | **live, to measure** | Moment hold and turn (`_hold_flat_moments`, refine.py:1535, called :5185; turn writes :1518) against the stationary-angle test (least_squares.py:931, run :3294/:3565, read refine.py:2354): on a site held as a combination only dof2 is held (:1451-1452), so the turned dof1 stays free for the test in the same stage |
| C8 | **designed apart** | The moment hold runs after the phase hold (refine.py:5177 then :5185) and scans free paths only (:1401); the release asks only `moment_held` (:5294-5297) |
| C9 | **designed apart** | `sequential._floor_unsupported_moments` (sequential.py:1089, called :2036) acts between patterns on a copied carry source after acceptance, keeps the direction (:1151-1153) and skips rows with no verdict (:1127), never inside the fit whose collapse (refine.py:5384-5389) acted |
| C10 | **live, to measure** | The phase hold leaves a seen-lineless phase's scale free (refine.py:684, filter :697); `FLOOR_HIT` from `bound_findings` (staged.py:2057, emitted refine.py:7472) has no check against the support verdict, so a blank-frame phase can fire both |
| C11 | **designed apart** | Every seeded phase's prior significance is set to inf (refine.py:1742) before the hold reads it (:1745) |
| C12 | **live, to measure** | `seed_stephens` (vector.py:3934, called refine.py:5079-5082) skips a nonzero user-set block; such a block can start infeasible, and the cone rows are then dropped (least_squares.py:2433, built :3147). The default seed itself starts inside the cone |
| C13 | **gone** | Under a Stephens block every width reader takes `CompiledModel.lor_strain_term` (forward.py:1766), which is 0, so a locked nonzero `lor_strain` no longer enters the width sum (WP-1467) |
| C14 | **live, to measure** | Γ_G² ≥ ε rows (`gaussian_width_inequalities`, least_squares.py:2478, added :3149) against `bound_findings`' exact active set (`_exact_active_bounds`, staged.py:2032, read :2147), which covers box sides only: a U, V or gauss_* held on a row is never reported at a bound. W now has a box floor at ε (instrument.py:1539), so W alone is caught |
| C15 | **designed apart** | W's box floor equals the clamp's threshold (`TCHZ_BOUNDS`, instrument.py:1539; `_MIN_GAMMA_G2`, caglioti.py:88), and under LM the rows hold total Γ_G² ≥ ε. `FLOOR_SEEDS` (vector.py:1119) now sizes only the FD step, and lm.py:184-185 is no longer a polish. Not covered: TRF and joint fits build no rows, so a negative U or V can still reach the clamp |
| C16 | **designed apart** | The mode-fixed drop (refine.py:5066-5070) runs before the seeds (:5072-5077), as the comment at :5062 requires |
| C17 | **designed apart** | `_answer_significance` frees only `phase_held` (refine.py:2355, called :5302), drawn from free paths (:697), and `set_vary` never frees a held entry (vector.py:3822) |
| C18 | **live, to measure** | `intermediate_ftol` 1e-6 (staged.py:352, `stage_ftols` :429-465, plan.py:73) against the holds and release that read each stage's end point (refine.py:5177, :5184, :5193, :5307). WP-2002 measured one flip (C18 in § Inherited) |
| C19 | **live, to measure** | `lebail_update` after each stage's solve (refine.py:5557) still runs at the 1e-6 end point of intermediate stages |
| C20 | **live, measured in part** | `ROUGHNESS_SEED` 0.3 (staged.py:224, applied refine.py:5072-5077) with Biso still free under cumulative staging (staged.py:510). WP-2002 measured it (§ Inherited): invariant on five lab patterns except Pitschke's c |
| C21 | **live, to measure** | Extinction (extinction.py:174, stage staged.py:535) and Suortti/Pitschke roughness (corrections.py:28, :62, stage staged.py:536) are both degenerate with scale and Biso and free together in the late stages; the plan orders only when each is freed. µR is a declared float, not refined (instrument.py:1264) |
| C22 | **live, to measure** | `solve_magnetic`'s release (magnetic.py:1469, now 0.05 × seed, `SOLVE_RELEASE_FRACTION` :263) against `_hold_flat_moments` in every stage (refine.py:5184) |
| C23 | **designed apart** | `tie_to_parent` holds the cell (magnetic.py:1369), `_without_cell` strips the plan's cell glob (magnetic.py:1505, used :2396, :2465), and `set_vary` refuses held entries (vector.py:3822) |
| C24 | **gone** | Under a Stephens block `lor_strain` is force-fixed (vector.py:1347-1348) and read as 0 (forward.py:1766), and `bounds()` runs over free entries only (vector.py:4219), so the strain cap (vector.py:886) cannot reach it; the cone acts on the microstrain DOFs only (least_squares.py:2391) |
| C25 | **live, reconciled** | Size cap (vector.py:1005, applied :4231-4234) and `SIZE_LAMBDA_POWER` (multi.py:77, used :147) both act on the shared size column of a joint fit; each table reads its cap in its own scaled units and the bounds are intersected (least_squares.py:3045, docstring :3054-3059). Measure on a joint X-ray and neutron fit |
| C26 | **live, to measure** | σ widening uses the compile-time background scale (forward.py:4643-4651) while the same scale is a free design row (:4638-4640); the comment at :4644-4647 accepts the per-stage lag |
| C27 | **dissolved by WP-1952** (rewritten 2026-12-09 to the rules re-derived at bc77a934e in § Measured; Q17) | No floor acts on σ any more. A stated σ ≤ 0 leaves the fit under the reader option `nonpositive_sigma="exclude"`, the default (`PatternData.in_range_mask`, pattern.py:236), or takes the Poisson fallback √max(y, 1) under `"poisson"` (`_poisson_where_nonpositive`, pattern.py:41, applied by `PatternData.sig` at :221). `RefinementResult.sig` applies the same function to the σ the fit stored (results.py:2466), a no-op on a fit's own result, whose σ is never ≤ 0. The compile still widens σ for a measured blank (C26), which adds to a σ already positive. So no two rules act on one σ |
| C28 | **designed apart** | `_fix_origin` holds through `Entry.held` (vector.py:3150); `_holdable` skips held, tied or locked entries (:3212), the take-back respects caller holds (:3189-3191), stage holds use `set_vary` on free paths (refine.py:711), and the ridge hold acts on B, not on a DOF |
| C29 | **live, rarely binding** | `MARCH_R_MIN` (structure.py:62) with its repair (:276-289), against `tie_window` (vector.py:1033, called :2796) and the unseen-phase hold (refine.py:1684). WP-2002 B9 cut the box to a 1e-6 pole guard with no ceiling (structure.py:43-60) |
| C30 | **gone** | Displacement, both capillary offsets and `zero_shift` have had no default box since 2026-10-20 (instrument.py:1224-1226, :1239-1254, :2340-2344), so there is no bound for layer 2's position actions (layer2.py:84, read :1014) to meet |
| C31 | **designed apart** | The extinction skip gate (forward.py:4557-4560) skips only at exactly 0 and outside `moving_paths`, so a stage freeing extinction turns it off; the holds come after compile (refine.py:5170-5173) and can only leave the gate evaluating an E it could have skipped (cost, never a wrong value) |
| C32 | **designed apart** | WP-1953 made the FCJ profile continuous at a zero aperture (fcj.py:22-29, :95-102), and the sizing floor (forward.py:4326-4329, `AXIAL_SIZING_FLOOR` :312) applies whenever either aperture is positive or free (:4318-4321), so landing on the zero bound (instrument.py:1255-1256) meets no jump |
| C33 | **live, to measure** | The reflection list and windows are frozen at compile-time zero and shift (`REFLECTION_MARGIN_DEG` forward.py:331, :4129-4130; `WINDOW_MIN_DEG` :220; `window_slack_deg` :4501-4502) while the now unbounded zero and shift move in the stage (:4333-4340), and Pawley's `off_data` flag (:4574) reads the compile-time list; `rewindow` (:4802) resizes windows only |
| C34 | **designed apart** | The phase scale is mode-fixed in Pawley (refine.py:341); c_w scales the soft-restraint rows only, and the Pawley rows are their own stripe (least_squares.py:1790-1795, :2326-2333; forward.py:3608-3611, :3624) |
| C35 | **live, to measure** | Equal-start seed (forward.py:4571), floors (:638, :3349, `LEBAIL_INTENSITY_FLOOR` :586) and the carried `ReflectionState` (refine.py:5131-5133, `_restore_lebail` :9603) all write `hkl_intensity` in one fit |
| C36 | **live, to measure** | `auto_background(seed=True)` (auto.py:92, :161-165, :187-188) is opt-in (default False, :97); by default the stage-start partition (refine.py:5141-5144) runs against an unfitted background, as the docstring says (auto.py:122-130) |
| C37 | **live, to measure** | A free measured-background scale (forward.py:4638-4640) and the Chebyshev rows (forward.py:4609) describe the same curve; `select.py` (:100, :114-118) only counts the scale in its BIC, and nothing in the fit separates them |
| C38 | **designed apart** | `check_wavelength_against_cell` (vector.py:2844, called least_squares.py:3194) returns early for a joint table (vector.py:2867), which hands λ to `check_wavelength_freedom` (multi.py:1377, :461-464) |

### Datasets for the live rows (2026-11-09, task 2, chosen before running)

Chosen from `tests/data/README.md` and the acceptance suites; no fit was run. Held-out families (yue-here/rietx#1052) are excluded.

| # | Dataset | Why |
|---|---|---|
| C1 | `tests/test_qpa_multimodal.py`'s synthetic two-basin trace | The pair's own fixture (WP-1320): known basins, so a profile that the collapse restore deflects is visible against the truth |
| C2 | `qarr/` round robin (`tests/test_acceptance_qpa_roundrobin.py`), the sample with the smallest weighed fraction | A weak phase with a weighed answer; an interval on its scale probes low enough to make a refit hold more than the fit did |
| C3 | `seqrefine_cucr2o4/` (WP-2003 family B: the CuO minor phase along the ramp) and `tests/test_absent_phase.py`'s fixture | The 68-pattern in-situ series of the original list is not vendored; the CuO minor phase fades along a vendored ramp, and the absent-phase fixture plants a phase whose cell can run |
| C3a | `tests/test_absent_phase.py`'s fixture plus a user tie from the absent phase's cell to the visible phase's | Read in code, the window binds only through such a tie; no vendored fit carries one, so the case is built on a fixture whose answer is known |
| C4 | `tests/test_scale_b_ridge.py`'s fluorite with µR declared, and 11-BM SRM 660a (`tests/test_acceptance_capillary.py`) for ΔB alone | The fluorite fires the ridge hold; SRM 660a pins the ΔB = c(µR)λ²/2 the hold must not undo |
| C7 | `gsas2_hb2a_cr2wo6_4K.dat` and `gsas2_bt1_lamno3_50K.gsas` (`tests/test_acceptance_magnetic.py`, `…_lamno3.py`) | Two unrelated magnetic families with published moments, on two instruments; both carry moment angles at symmetry-fixed directions |
| C10 | `tests/test_absent_phase.py`'s fixture with the absent phase's scale on its floor | Fires `PHASE_UNCONSTRAINED` by construction; whether `FLOOR_HIT` also fires on that scale is the question |
| C12 | brucite (`tests/test_acceptance_stephens.py`) started from a nonzero user block outside the cone | The default seed is inside the cone, so only a caller's infeasible block reaches the dropped-rows branch |
| C14 | 11-BM NAC (`tests/test_acceptance_nac.py`) | W sat on its floor there before WP-1938; with U, V free a Γ_G² row can bind without a box side |
| C18 | `qarr/` cpd-1a with zircon declared, at `intermediate_ftol` 1e-6 and 1e-9, and `seqrefine_cucr2o4/` | WP-2002 B7 already saw the hold flip on cpd-1a; the ramp adds a phase near the support threshold across many fits |
| C19 | #740's synthetic LaMnO₃-like Le Bail pattern (`tests/test_lebail_cycles.py`) | The listed fixture; Le Bail intensities extracted at a 1e-6 end point against a 1e-9 one |
| C20 | the five lab patterns of `tests/test_seed_invariance.py`, Suortti and Pitschke | WP-2002 measured Suortti invariant and Pitschke's c not; the remaining measurement is Pitschke's, from both seeds |
| C21 | the same five lab patterns under a plan freeing extinction and roughness | Lab Bragg-Brentano fits from three laboratories; both corrections free together is the case |
| C22 | `gsas2_hb2a_cr2wo6_4K.dat` through `solve_magnetic` | Ba₆Co₆ is not vendored; Cr₂WO₆ is a solved magnetic structure whose release can be watched against the moment hold |
| C25 | the published Nd₂Ru₂O₇ X-ray and neutron pair (README § Refinable-wavelength, `tests/test_joint_xray_neutron.py`) | The only vendored joint fit of one specimen at two wavelengths, where the size cap and the λ scale meet |
| C26 | Si SRM 640c in Kapton with its blank (`11BM_Kapton.xy`, README § The background-peak worked example), `fixed_sigma`, scale free | A measured blank whose scale the fit can move, so σ's compile-time scale and the free scale can part |
| C27 | an esd-column file with one σ set to 0 (a copy of a vendored `.xye`) | #897's two files are not vendored; the pair is idempotent by reading, so one planted zero checks it |
| C29 | no vendored textured minor phase: a synthetic two-phase pattern (`tests/_synthetic_weak_lines.py`) with March r on the minor phase | Needs building; rarely binding since B9, so it ranks last |
| C33 | 11-BM NAC cold-fitted from a cell 0.1 % short, Rietveld and Pawley | WP-1459's case: zero and shift move inside a stage whose reflection list is frozen |
| C35 | `seqrefine_cucr2o4/` chained under Le Bail | A series carry of `ReflectionState` meeting the equal-start seed and the floors |
| C36 | #740's pattern (`tests/test_lebail_cycles.py`) and `tests/test_lebail_background_hump.py` | A partition against an unfitted background, with and without `auto_background(seed=True)` |
| C37 | `11BM_Kapton.xy` with `BackgroundFixedPlusChebyshev` and a free scale | The measured curve and the Chebyshev rows describing it are both present |

### Measured (2026-11-16, task 3)

Scripts and their raw output are in `docs/wp/2018-measure/` (one JSON line per arm; PNGs to
`tests/output/wp2018/`). The package under test is `origin/main` at bc77a934e, unchanged on
this branch. An arm switches one action off by patching the function that takes it, or by
`phase_support_sigma = None` where the package offers that switch; each script's docstring
names its arms. "esd" is the arm-with-the-action's own esd of that parameter. The rows say
what moved and by how much; what the table calls each pair was asked in § Questions for the
maintainer and is written in § Verdicts, from the answers.

**C1, `profile_fraction` against the support hold and collapse** (`fraction_profile.py`; macOS
arm64, `[dev]`). The two-basin trace fit (Rwp 0.06887, W(CaF₂) = 0.93(33) %), then the shipped
12-point FWHM grid on `phases.1.lor_strain`, each refit warm from the last, in two arms: the
probe as shipped (`phase_support_sigma` 3) and the same refits with it `None`.

| FWHM (°) | 0-1.50 (8 points) | 3.47 | 7.99 | 18.4, 42.5 |
|---|---|---|---|---|
| shipped: what the refit did | 0-0.12: nothing held; 0.28-1.50: the cell held at stage start and released at the answer | cell held at stage start, never released | same | nothing held |
| W shipped − W no_support | under 4e-5 pp | −0.013 pp (5.692 % vs 5.705 %) | −0.003 pp | 0 |
| Δχ² shipped − no_support | 0 | +0.062 | +0.001 | 0 |
| CaF₂ scale, shipped − no_support | 0 | +0.007 esd | −0.004 esd | 0 |
| admissible (cut 5.19) | first four yes | no (Δχ² 14.1) | no (15.6) | 18.4 no, 42.5 yes |

The probe's own answer is identical in both arms: range 0.930-77.07 %, excess 117.77, the same
admissible flags, `QPA_FRACTION_RANGE` alone. The hold keeps the cell through the solve at two points of twelve (at three more it is released
at the answer and the refit matches the free one to 4e-5 pp), and both lie in the barrier, outside the cut by 9-10 in Δχ² either way. WP-1320's account (the width held
at 4× and 8× the fitted scale and χ² ran away, `fraction_profile.py:14-23`) is not reproduced
under the WP-1523 test: χ² at the held points is 0.06 and 0.001 above the free refit. The
module docstring still states the old measurement as current.

**C3, the support window, the support hold or collapse, and the cell reset**
(`absent_phase.py`; macOS arm64, `[dev]`). `tests/test_absent_phase.py`'s fixture (LaB₆, plus a
LaB₆ copy at a = 5.2 Å and scale 1e-9 that is not in the pattern), `mccusker_default`, eight arms:

| Arm | absent a (Å) | absent scale | Rwp | what acted, by stage | codes naming phase 1 |
|---|---|---|---|---|---|
| default | 5.2, held | 0 (at its floor), esd 5.8e-9 | 0.041557 | hold from `cell` to `closing` | `PHASE_UNCONSTRAINED` (0.0σ), `FLOOR_HIT` (ρ +0.0088) |
| no_reset | identical to default, every digit | | | | |
| no_hold | identical to default to 1e-14 relative | | | the collapse at the answer takes the cell in every stage instead | same |
| window_only (no hold, no collapse) | 5.0243(21) | 1.51(67)e-8 | 0.041525 | nothing | `PHASE_UNCONSTRAINED` (2.62σ) |
| no_support (`phase_support_sigma=None`) | identical to window_only, every digit | | | | same |
| neither (no_support, no reset) | identical to window_only, every digit | | | | same |
| escape_no_hold (positive arm) | 5.2, held | 0 | 0.041557 | the `cell` solve is made to answer 1.3 × a: reset and collapse both reach the path; the collapse records it, `cell_reset` stays empty | `CELL_RUNAWAY` (1.56 Å), `PHASE_UNCONSTRAINED`, `FLOOR_HIT` |
| escape_no_support (positive arm) | 5.0243(21) | 1.51(67)e-8 | 0.041525 | the reset puts a back at 5.2 and holds it for the `cell` stage; later stages refit it to the free answer (to 2e-10 Å) | `CELL_RUNAWAY`, `PHASE_UNCONSTRAINED` (2.62σ) |

The no_hold patch also empties the "unseen" set the width-twin hold reads (refine.py:5227); no twin hold acts in either the default or the no_hold arm here, so the numbers are unaffected. On this fixture the three actions never meet. The default cell window changed no digit (the
free answer, 5.024 Å, is inside it, and window_only equals neither exactly). The reset fires only
when an escape is injected (it does not walk since WP-1938, as `test_cell_runaway_safety.py`
says). The hold and the collapse are interchangeable: either one alone gives the default answer.
No arm runs the hold without the collapse; in the default arm the collapse takes nothing (the
hold has already taken the cell, so `collapsed` is empty in every stage), so default is the hold alone.
The two answers the caller can get differ in the absent phase alone. Held: a = 5.2 with no esd and
the scale on its floor. Free: a phase at 2.62σ with a cell at 5.0243(21) Å, which is noise fitted
by a phase that is not there. The visible phase moves 7e-9 Å in a (0.002 esd) and 0.004 esd in
scale between the two. When the reset and the collapse reach one path, the records stay disjoint
as refine.py:5391-5394 says, but `CELL_RUNAWAY` still fires beside `PHASE_UNCONSTRAINED` on the
same path. The second C3 dataset, the CuCr₂O₄ ramp, has no fit harness in the tree
(`tests/data/README.md` § WP-2003 series family B), and was not run (it was, on 2026-12-22:
§ The ramp halves, below).

**C10, the phase hold leaves the scale free, against `FLOOR_HIT`** (same fixture and arms).
Under the default plan both codes fire on the absent phase in the same fit, with no forced
value: the scale ends exactly on 0 by itself, `FLOOR_HIT` names `phases.1.scale` (ρ +0.0088,
`at_bound` True, esd 5.8e-9), and `PHASE_UNCONSTRAINED` names `phases.1.cell.a` at 0.0σ. Without
the hold (window_only, no_support) the scale leaves its floor (1.51(67)e-8), `FLOOR_HIT` does
not fire and `PHASE_UNCONSTRAINED` reads 2.62σ. So the hold (or, without it, the collapse) is
what puts the scale on its floor here, and the two codes name different paths of one phase.
Whether the caller should see one finding or two is § Questions for the maintainer, (3).

**C14, the Γ_G² ≥ ε rows against the bound test** (`gaussian_rows.py`; macOS arm64, `[dev]`;
the NAC arms also run on a Linux x86_64 machine, output not committed: Rwp equal to 12 digits and U to 7e-10 relative). Three arms:
LM as shipped, LM with `gaussian_width_inequalities` building no row, and `solver="trf"`.

On 11-BM NAC (`tests/test_acceptance_nac.py`'s protocol) the rows never come near binding: the
smallest Γ_G² over each phase's reflections is 1179 ε (NAC) and 1187 ε (CaF₂), no stage
truncated a step, and LM without the rows is the shipped fit to every digit. TRF lands within
3e-7 relative of it in U, V, W and X (Rwp to 4e-11). NAC does not exercise C14 since WP-1938 moved W's floor to ε.

So the positive arm is a synthetic LaB₆ pattern (`test_gaussian_width_floor.py`'s
construction and plan) whose true Γ_G² = 9e-4·(tanθ − 0.1)² touches 0 at 2θ = 11.43° with W
interior (9e-6):

| Arm | Γ_G² at 11.43° | U, V, W, X: shift from the no-row fit (shipped esds) | distance from the truth (own esds) | what the caller sees |
|---|---|---|---|---|
| shipped (rows) | exactly ε (ratio 1 − 2e-13); 6 steps held in `profile`, 3 in `closing` | −0.60, +0.61, −0.40, −0.67 | +0.26, −0.33, +0.52, −0.05 | `CONSTRAINT_ACTIVE` (info, `where` empty, the message names the block "instrument.profile (phases.0): 3" in stage 'closing'); `at_bound` False on U, V, W; no `BOUND_HIT` or `FLOOR_HIT`; esds as for a free fit |
| no_rows | −1.21 ε, at 1 of 17 reflections | 0 | +0.83, −0.91, +0.90, +0.68 | `RESOLUTION_NOT_POSITIVE` (warning, names U, V, W: 158 of 4200 points, worst −1.21e-8 deg²) |
| trf | −1.21 ε, the no_rows answer to 2e-9 relative in U-X | 0 | same | same |

What the re-derivation row said is half right. A width held on a row is reported, by
`CONSTRAINT_ACTIVE`, which the 2026-11-09 reading missed. But that record names no path, and
`at_bound` and `bound_findings` read box sides only, so U, V and W each read "not at a bound"
with an unconditional esd while the answer is held at ε. The rows move the answer 0.4-0.7 esd,
here toward the truth (which lies on the face). Both RESOLUTION_UNCONSTRAINED and
HIGH_CORRELATION (U-V, ρ −0.988) fire in all three arms. Question (4) below.

**C4, the scale-B ridge hold against capillary absorption** (`ridge_absorption.py`; macOS arm64,
`[dev]`; the LaB₆ `plain` arm also on a Linux x86_64 machine, its record the file's last two
lines: Rwp equal to 6e-14, B to 1.4e-11 Å²). Capillary absorption is A = K·exp(c·sin²θ), an exact
reparameterisation of each phase's {scale, B} whose content is ΔB = c(µR)λ²/2; the ridge hold
reads a phase component that carries A and holds the B column A's shift lands on. The probe of
every arm is recorded each time the runner asked it. The dataset row named the fluorite as the
phase that fires the hold; on that fixture it is the iron (one reflection in range, (110)), and
the fluorite is the neighbour above the probe's floor (though `FLAT_DIRECTION` still reads its
scale and B as one direction, ρ +1.000, in every arm).

*The ridge fixture* (`tests/test_scale_b_ridge.py`'s four phases, noise seed and `cell_then_B`
staging, moved to the `debye_scherrer` preset at Cu Kα1 with the Bragg-Brentano profile, the
pattern drawn with µR = 1.0, predicted ΔB = 0.48869 Å²):

| Arm | Fe B (Å²) | Fe separation, stage `b` (floor 6.3e-8) | Fe scale ÷ corundum scale, relative to mu_hold | Fe wt% | Rwp |
|---|---|---|---|---|---|
| mu_hold (shipped) | 0.35, held in `b`, `w`, `closing` | 5.9e-13 | 1 | 1.5084 | 0.0827765366 |
| mu_nohold (positive arm) | 0.052(2.9), free | 5.9e-13 | 0.9644 | 1.4556 | 0.0827765366 |
| nomu_hold (µR undeclared) | 0.35, held in the same stages | 7.4e-13 | 1.0613 | 1.5994 | 0.0827765366 |
| nomu_nohold | 0.049(0.57), free | 7.4e-13 | 1.0231 | 1.5427 | 0.0827765366 |

Rwp agrees across all four arms to 3e-11 (the reparameterisation and the ridge are both flat).
A changes no hold decision: the probe reads corundum 0.223 against 0.228, zincite 0.193 against
0.190 and iron 5.9e-13 against 7.4e-13 with µR declared and not, so the same phase is held in the
same stages, and `SCALE_B_INSEPARABLE` names `phases.3.atoms.0.biso` alone in both hold arms. Every
site of the three phases above the floor moves by ΔB between `mu_hold` and `nomu_hold` to within
1.3e-5 Å² of the prediction (corundum 7e-8 and 8e-8, zincite 8e-6, fluorite Ca +1.2e-5 and F
−2e-6, against esds of 1.2, 4.3 and 3e3-1e4 Å²); between the two free arms, where the iron's B
moves too, to within 4.7e-3 Å² (zincite −4.6e-3). The iron cannot carry its share: held, its B
takes none of ΔB, and its scale takes A at (110) instead, 1.0613 measured against
exp(2ΔB·s²(110)) = 1.0613 predicted, so its weight fraction moves 6.0 % relative (0.44 of the
held fit's scale esd) between declaring µR and not. Free, its B walks from the 0.35 it was handed to
0.05 in both arms and takes 0.0033 Å² of ΔB (0.7 %), and the fraction moves the same 6.0 % (0.17
and 0.87 of the free fits' scale esds, µR declared and not). So
the 6 % is the ridge's, not the hold's: no setting of an iron B the data cannot see absorbs a
correction the data cannot see either. The fluorite's separation falls to 1.6e-6 (µR declared)
and 4.0e-6 (not) by the closing stage in the hold arms (25 and 64 times the floor), and to 8.8e-6
and 1.7e-6 in the free arms.

*11-BM SRM 660a* (`tests/test_acceptance_capillary.py`'s protocol, dispersion off, µR estimated at
0.6788): the hold never fires, plain or corrected (separation 0.771-0.780, seven orders above the
floor); B(La) and B(B) move by 0.01687472 Å² between the arms, 2.3e-9 and 2.9e-9 Å² from the
predicted ΔB, and Rwp by 3e-14. The positive arm `corrected_forced` raises the floor to 2 so the
hold takes both B in the `biso` and `closing` stages: they stay at the 0.3 Å² handed in, ΔB is
lost entirely, `SCALE_B_INSEPARABLE` fires, and Rwp goes from 0.08809 to 0.11246. Had the hold
fired on SRM 660a, the ΔB measurement would have shown it.

**C7, the moment hold and turn against the stationary-angle test** (`moment_hold.py`; the
rhombohedral arms on macOS arm64, `[dev]`; Cr₂WO₆ and LaMnO₃ on a Linux x86_64 machine, py3.12).
Four arms: shipped; `no_hold` (`_flat_moment_scan` answers nothing, so no moment direction is held,
released, collapsed or turned); `no_turn` (`_turn_onto_meridians` turns nothing, so the azimuth is
held where the stage found it); `no_test` (`stationary_angle_test` answers nothing, so every angle
stays a column of the covariance).

*The two datasets chosen for the row never meet the pair.* On HB-2A Cr₂WO₆ at 4 K and BT-1 LaMnO₃
at 50 K (Pn′ma′), each with its acceptance protocol, the hold finds no flat direction in any stage,
so `no_hold` and `no_turn` are the shipped fit to every digit. The test acts alone: it zeroes the
polar angle in every stage (Cr₂WO₆ stationary at 0, then π, the moment along ±a, statistic ≤ 0.002 against
the cut 2.706; LaMnO₃ at π/2, 0.49-0.57), and `MOMENT_ANGLE_STATIONARY` names it. With the test
off no value moves; the modulus esd goes from 0.0450 to 0.0507 μ_B (Cr₂WO₆) and 0.0433 to 0.0482
(LaMnO₃), and the polar angle carries an esd (0.40 and 0.062 rad) where shipped it carries a profile
interval ([2.910, 3.373] and [1.400, 1.742] rad). Cr₂WO₆'s site has two moment DOFs and LaMnO₃'s
plan frees two of its three, and a combination needs the polar angle and the azimuth both free.

*The pair meets on a combination site*: `tests/test_magnetic.py`'s #599 fixture (one Mn on
rhombohedral axes, uniaxial about [111], start (3, 0.2, 0.2)), with the truth off the axis, (1.5, 2,
3) at ψ = 10.20° from [111], and on it, (2, 2, 2), each noise-free (`rh`, `rh111`) and with Poisson
noise (`rhn`, `rh111n`). The noisy rows:

| Arm | truth at 10.20°: ψ, Rwp | what the test said of the polar angle | truth on [111]: ψ, Rwp | what the test said |
|---|---|---|---|---|
| shipped | 10.34°, 0.07872 | not stationary (statistic 107-111): esd 0.0087 rad | 1.13°, 0.08332 | stationary (0.012-0.029): interval [1.070, 1.240] rad, `MOMENT_ANGLE_STATIONARY` |
| no_test | the shipped fit to every digit | — | the shipped fit to every digit; polar esd 0.089 rad, modulus esd 0.0311 against 0.0247 μ_B | — |
| no_turn | 27.84° (#599's trap), 0.1446 | **stationary** (−4e-6): interval [1.078, 1.114] at the trap's closest approach | 27.84°, 0.1591 | **stationary** (−9e-6), the same point |
| no_hold | 10.34°, 0.07872 | the pair fails jointly (107); the polar angle alone **stationary** (6e-10): interval [0.958, 1.351], azimuth esd 0.0097 rad, `unmeasured_directions` empty | 1.13°, 0.08332 | both stationary jointly (0.012-0.029), `unmeasured_directions` empty |

The noise-free rows say the same at every arm (ψ 10.199° and 0.0025° shipped, against 10.20° and 0
true; 27.84° without the turn), with the test's statistic read at roundoff in the closing stage
of every converging arm (χ² 4e-22 to 2e-13); the trapped `no_turn` arms end at χ² 2.6-2.9, so
their statistic is a reading.

So the test's verdict is right when the hold and the turn have acted: they act at stage start,
the test reads the turned polar angle after the solve, and it gets both truths right while
changing no value (`no_test` is bit-identical in all six datasets; only esds and intervals move).
Take either half of the hold away and the test still answers, wrongly. Without the turn the polar
angle ends 27.84° from [111], at the point the test finds stationary along its meridian (it is
one, along that meridian), and `MOMENT_ANGLE_STATIONARY` presents a trapped answer at Rwp 0.145 as
a symmetry-fixed direction with a 0.036 rad interval: wrong and confident. Without the hold the
answer itself is the shipped one (ψ and Rwp equal), but the test refits the azimuth while it moves
the polar angle, which the flat cone allows at no cost, so a flat combination reads as a
stationary polar angle with a 0.39 rad interval (45 times the shipped esd), the azimuth gets an
esd of its own, and the report says no direction is unmeasured: the verdict and the report are
wrong, the values are not. `_refitted_increase` refits every other free angle and has no check
for a flat combination, so the test's verdict is right only after the hold has run. No arm
reorders the two; each removes one.

**C12, the Stephens seed's skip against the cone rows' drop** (`stephens_start.py`; macOS arm64,
`[dev]`, 4 s a fit). Brucite under `tests/test_acceptance_stephens.py`'s LM protocol (strain seed
800 ppm in `sample_broadening`, `intermediate_ftol` 1e-6, no closing stage), from five starting
blocks. The record says, per solve that frees the block, whether the σ²(M) ≥ 0 rows were built
and how many of the stage's 43 reflections start outside the cone, counted two ways:
`n_negative_at_start` strictly (σ²(M) < 0) and `n_violated_at_start` by the drop test itself
(`LinearInequality.violated`, which allows `_ON_FACE` of the block's largest |σ²(M)|; added in
the review fix-ups, rerun at a4f540e14 with every other field unchanged). The start counts in
the table are the drop test's. The two agree wherever rows were dropped; where rows were built
the drop test counts 0 while the strict count is up to 2, rows on the face (zero's `biso` stage).

| Arm (start; driver) | seed | rows in the 3 strain stages | reflections out at the end | Rwp | what the caller sees |
|---|---|---|---|---|---|
| zero (the test's: all-zero block; LM) | writes the 800 ppm ray | built, all three | 0 (one at −1.9e-18 of the largest σ², on the face) | 0.181470 | `CONSTRAINT_ACTIVE` (27 steps held in `biso`) |
| ray (the caller hands in `isotropic(800)`; LM) | skips it | built, all three | 0 (roundoff) | 0.180448 | `CONSTRAINT_ACTIVE` |
| out (the ray with s004 negated, 12 of 43 out; LM) | skips it | **dropped, all three** (12, 24, 19 out at their starts) | **19**, worst σ² −0.51 of the largest | 0.180540 | `STEPHENS_STRAIN_NOT_POSITIVE` (44.8 % of m·\|F\|²); nothing says the rows were dropped |
| out_seeded (out, the skip removed; LM) | overwrites it with the ray | built, all three | 0 (roundoff) | 0.181936 | `CONSTRAINT_ACTIVE` |
| out_trf (out; TRF) | skips it | none (TRF) | 19 | 0.180554 | `STEPHENS_STRAIN_NOT_POSITIVE` |
| zero_trf (the test's TRF fit) | writes the ray | none (TRF) | 19 | 0.180419 | `STEPHENS_STRAIN_NOT_POSITIVE` (the positive arm: it fires) |
| trf_then_lm (zero_trf's fitted models, refitted under LM) | skips it | **dropped, all three** (19 out at each start) | **19** | 0.179462 | `STEPHENS_STRAIN_NOT_POSITIVE` (44.7 %), suggesting "Under solver='trf', refit with the default LM driver" |
| trf_then_lm_seeded (the same, the skip removed) | overwrites it | built, all three | 0 (roundoff) | 0.180299 | `CONSTRAINT_ACTIVE` |

The zero and zero_trf rows reproduce the test module's 1.10.0 figures (LM 18.15 % with none
out, TRF 18.04 % with 19 of 43). A caller's block that starts outside the cone turns the LM
fit into an unconstrained one for the whole plan: the seed leaves it (it is not all zero), the
rows are dropped at each stage's start because the start violates them, and since the solve
then never returns inside, every later stage drops them too. The answer is TRF's (out against
out_trf: 19 of 43 out both, Rwp to 1.4e-5, the four DOFs within 0.14 of TRF's esds), and the
record looks like TRF's: the guard fires, `CONSTRAINT_ACTIVE` does not, and no field or code
says the driver held nothing. The realistic route there is the guard's own advice: refitting
the TRF answer under LM (`trf_then_lm`) carries the out-of-cone block in, and the LM fit ends
19 of 43 out again with the same suggestion to switch to LM. Without the skip (`*_seeded`) the
same starts end inside the cone. The ray arm shows the skip costs nothing when the caller's
block is inside: the rows hold; it lands in another of brucite's minima (dof 3 at 15630(5261)
against 7840(4819)), because a nonzero block broadens the peaks from the first stage (stage-1
Rwp 0.770 against 0.802), the multi-start spread the test module documents. Also seen, not
pursued: both `trf_then_lm` arms fire `RESOLUTION_NOT_POSITIVE`, which zero_trf does not, and
`trf_then_lm`'s dof 0 reads −9050(110) against zero_trf's −8623(165886). Question (7).

**C2, the profile interval's refits against the support hold** (`scale_interval.py`). Two
datasets, each with the interval as shipped and with the hold and the collapse at the answer
switched off during the interval only (`no_hold`); the fit is the same in both arms, and every
refit's held, released and collapsed paths are recorded.

*The trace, the positive arm* (`test_qpa_multimodal.py`'s two-basin fit, macOS arm64, `[dev]`):
CaF₂'s scale 2.688e-6, esd 9.61e-7, the fit holding nothing. The cut is Δχ² 5.196.

| Arm | lower end (esd below) | upper end (esd above) | refits | what the refits held |
|---|---|---|---|---|
| shipped | 1.3935469e-6 (1.347) | **4.6094e-6 (2.000)** | 30 | CaF₂'s `cell.a` and `lor_strain` at 7.66e-7 and every lower-side probe after it, and at every upper-side probe from 5.144e-6 down to 4.6099e-6, though not at 6.531e-6 |
| no_hold | 1.3935465e-6 (1.347) | 5.1460e-6 (2.558) | 24 | nothing |

On the lower side the hold changes nothing: a held refit's χ² equals the free one's to 2e-5,
and the ends agree to 3e-7 relative. On the upper side it moves the answer. Held, the refit at
5.144e-6 reads Δχ² 10.67, free 5.19, so the hold alone puts that value outside the cut. Every
Brent probe between 4.6094e-6 and 5.144e-6 was held and read Δχ² 11.05-11.20, so the end Brent
returned is the bracket's inner point, the unheld probe at exactly +2 esd (Δχ² 3.33): the
shipped interval is 14 % narrower (3.22e-6 against 3.75e-6) and its upper end is a step in the
profile the hold made (Δχ² 3.33 to 11.20 across 4.8e-10 in the scale), not a crossing of the
cut. Which probe is held is not monotone in the pinned value (6.531e-6 free, 5.144e-6 held, in
one walk), but it is monotone in walk order: on each side, once a probe was held every later
probe was (lower side: 1.727e-6 free, then 7.66e-7 and all after it held; upper side: 3.649e-6,
4.609e-6 and 6.531e-6 free, then 5.144e-6 and all after it held). A refit through `run_stage`
passes no prior significance, so its stage-start hold reads the screen at the state the probe
starts from, which is the previous probe's answer; why each side switched where it did was not
traced. Every held refit fires `PHASE_UNCONSTRAINED` inside the walk; the interval's
own record (`ParameterInterval.points`) carries none of it. Question (8).

*cpd-1a, the dataset chosen for the row* (`qpa_plan()`, three phases; Linux x86_64, py3.12, 43
and 45 s, 380 MB): corundum's scale 1.608(612)e-5, W = 1.72(64) wt % against 1.15 weighed. Both
arms make the same 28 refits to every digit, no refit holds anything, and the interval is
[8.787e-6, 3.705e-5], 1.19 esd below and 3.43 esd above (cut Δχ² 77.4): a lopsided profile, but
not the hold's. The weighed trace phase sits far enough above the support threshold that no
pinned value inside its interval reaches it, so the pair does not meet on cpd-1a.

**C18, `intermediate_ftol` against the holds that read each stage's end** (`ftol_holds.py`;
Linux x86_64, py3.12, 11-45 s, ≤ 366 MB). cpd-1a with zircon declared (a phase the sample
lacks), `qpa_plan()`, LM, at 1e-6 and None, with and without the closing stage:

| Arm | zircon held before the last stage | the last stage | zircon W (wt %) | largest move between tolerances | iterations, 1e-6 / None |
|---|---|---|---|---|---|
| close (shipped) | never, either tolerance | `closing`: 9 structural paths collapsed and held, either tolerance; `PHASE_UNCONSTRAINED` | 0.03(7) | 0.0053 plain esd (fluorite `lor_strain`) | 380 / 677 |
| open (B7's arms, no closing stage) | never, either tolerance | `biso`: nothing of zircon held; zircon free, a = 6.6145(78) Å, scale 6.5(3.5)e-7 (plain esd); no `PHASE_UNCONSTRAINED` | 0.08(16) | 0.065 plain esd (fluorite `a`, then zero and displacement) | 266 / 561 |

B7's flip (2026-10-21: at 1e-6 the last stage held nine zircon paths, at 1e-9 nothing) does not
reproduce on this tree: in no stage of any arm does the tolerance change what is held. Every
hold, release and collapse decision is the same at 1e-6 and 1e-9, both with the closing stage
(which holds zircon either way, as `test_staged_start_invariance.py` asserts) and without it
(which never holds it). The tolerance moves only values, within 0.0053 plain esd behind the
closing stage and 0.065 without it, and halves the iterations. The ramp half of the row
(`seqrefine_cucr2o4/`) was run on 2026-12-22 (§ The ramp halves, below). Question (10).

**C19, the Le Bail partition at an intermediate stage's end** (`lebail_ftol.py`; macOS arm64,
`[dev]`). `test_lebail_cycles.py`'s #740 pattern under its `profile_only` Le Bail plan, with
and without the closing stage, at `intermediate_ftol` 1e-6 and None (every stage at 1e-9): each
pair is the same fit to every digit, parameters and extracted intensities alike. The tolerance
never governs a stage here: each ends in 2-3 LM iterations on another stop, and the LM driver's
`ftol` test needs three consecutive iterations under it, so the positive arms at 1e-2, 1e-1 and
5e-1 are bit-identical too. With the closing stage the cell lands at −1.5, −4.6 and −1.4 ppm
from the truth and Rwp 0.010660 against the true structure's 0.010879; without it, −1.7, −6.3,
−1.3 ppm and 0.012097. So on the dataset chosen for the row the pair cannot meet, and a
positive arm on it cannot fail. Question (9).

**C20, the roughness seed against Biso, Pitschke's c** (`roughness_seed.py`; macOS arm64,
`[dev]`, ≤ 4 s a fit). The remaining half of WP-2002's measurement: the five lab patterns of
`tests/test_seed_invariance.py`, each under its acceptance protocol with a `RoughnessPitschke`
block and the shipped roughness stage appended last (no closing stage, as that test runs), c
seeded to 0.3 against c started on its floor of 0. "Plain esd" is `stderr_uncorrected`, and
the worst move is over every Biso, scale, c and τ, in the smaller of the two arms' plain esds.

| Family | c, τ from the seed | c, τ from 0 | worst move (plain esd) | χ², zero − seeded, relative |
|---|---|---|---|---|
| FAP (GSAS protocol) | 1.1325(786), 0.1113, `ROUGHNESS_OUTSIDE_REGIME` | the same | 6e-6 | −9e-13 |
| SRM 660c LaB₆ (NIST protocol) | 4e-16, τ 0: off | 0 on its floor, τ 0.05: off | 0.013 (La Biso) | −1.4e-6 |
| CPD corundum | 0, τ 0: off | **0.022(145), τ 0.3 on its ceiling** (`BOUND_HIT`, `ROUGHNESS_OUTSIDE_REGIME`) | **0.83 (Al Biso)** | −4.3e-4 |
| CPD fluorite | 1.08 ± 55.9, 0.0116 | 0.89 ± 34.7, 0.0143 | 0.0055 (c) | +1.9e-6 |
| CPD zincite | 0, τ 0: off | 0, τ 0.05: off | 6e-6 | +4e-12 |

Four families are start-invariant at WP-2002's bar; corundum is not. From 0 its fit walks τ to
the 0.3 ceiling, past sinθ at the lowest angle (0.221 at 25.5°), with c small but free, and the
Biso and scale esds grow 2.2-3.3× and 11× (the off state from the seed has no c or τ column, so the
neighbours' esds there are conditional, as WP-2002 found for Suortti). Al Biso moves 0.83 plain
esd (0.2273(117) to 0.2177(384) Å²), larger than the 0.26 WP-2002 recorded on corundum, and
zincite's turned-over landing that WP-2002 recorded from c = 0 does not reproduce (both starts
off). The seed is the one that keeps corundum out of the outside-the-regime answer (FAP's τ is
outside the regime from both starts, and both agree); both corundum answers converge. Question (11).

*Superseded in part, 2026-12-22.* From c = 0 corundum does not always reach the ceiling.
Rounding picks between that answer and the off one, and zincite's turned-over answer exists
too, reached from τ = 0.3. The handover entry of that date has the mechanism and the counts.
Since WP-2412 (the same day) the start at 0 reaches the off answer on corundum too, so C20's seed
is no longer load-bearing there.

**C21, extinction and roughness free together** (`extinction_roughness.py`; macOS arm64,
`[dev]`). The same five protocols (no closing stage) with neither correction, primary
extinction alone (`Phase.extinction = 0.0`, the plan's `extinction` stage), Suortti roughness
alone (the shipped roughness stage), both in the plan's order, and both swapped. Worst move over
every Biso, scale and extinction coefficient, in the smaller plain esd:

| Family | which turns on alone | both, against the one that turned on | both, against swapped | esds with both, against that one alone |
|---|---|---|---|---|
| FAP | roughness (b 0.81, a 0.54; scale 123 esd from neither); extinction stays on its floor | 0.0001 | 0.0008 | ×1.00 |
| SRM 660c LaB₆ | neither (extinction on its floor, roughness off) | 0.0082 (against extinction alone) | 0.0003 | ×1.06-1.16 |
| CPD corundum | extinction (2.87(62) µm²; scale 4.8 esd from neither); roughness off | 0.0066 | 0.0072 | ×1.16-2.22 |
| CPD fluorite | roughness (b 0.028 ± 1.50, a 0.54 ± 22.7: a hinge); extinction on its floor | < 1e-4 | 0.0011 | ×1.33-1.39 |
| CPD zincite | extinction (0.54(10) µm²; scale 8.7 esd from neither); roughness off (a on 1) | < 1e-4 | < 1e-4 | ×1.01-2.29 |

On every pattern at most one of the two leaves its identity, and which one is the pattern's,
not the plan's: declaring both, in either order, gives the answer of the one the data used to
0.0082 plain esd, and reduced χ² to 3.8e-4 relative (each idle correction is one more free
parameter in N − P).
Each correction alone moves the scale by 4.8-123 esd, so a shared trade would show at this size;
none appears. What the idle partner does change is the esds: a declared but idle correction
keeps its floored row in the covariance (WP-1929's marginal reading), so its neighbours' esds
grow, up to 2.29× on zincite (extinction on, roughness off) and 2.22× on corundum; between the
two orders the corundum esds differ by the same factor because roughness lands in two different
off states (a = 0.885, b = 0 in the plan's order; a = 1, b = 0 swapped, where b's column is
identically zero and leaves the covariance). Question (12).

**C3a, the support window on an unseen phase's cell that drives a visible one**
(`tied_window.py`; macOS arm64, `[dev]`, ≤ 1 s a fit). C3's fixture with the visible LaB₆'s
a tied to the absent copy's (`ref.tie("phases.0.cell.a", "phases.1.cell.a", scale=4.1606/5.2)`),
`mccusker_default`. The window keys on the free column's path (`_cell_parameter_name`,
vector.py:600, applied in `bounds()` :4409), so it bounds the absent phase's a and through the
tie the visible one; the support hold reads what the column moves (`column_reach`), so it
never holds it.

| Arm | visible a − truth (Å) | absent a (Å) | Rwp | held | codes naming phase 1 |
|---|---|---|---|---|---|
| notie (C3's default) | +1.64e-7 (esd 4.34e-6) | 5.2, held | 0.041557 | `phases.1.cell.a`, `cell` to `closing` | `PHASE_UNCONSTRAINED` (cell.a, 0σ), `FLOOR_HIT` (scale) |
| tie | +1.64e-7 (esd 4.34e-6) | 5.195001(5) | 0.041557 | nothing | the same two |
| tie_no_window, tie_no_support | identical to tie, every digit and iteration count | | | | |
| tie_narrow (positive arm: window ±0.01 %, no pad) | **+2.34e-3** | 5.197920 | 0.3736 | nothing | the same two; no `BOUND_HIT` |
| notie_narrow (control) | identical to notie, every digit | | | | |

On the fixture the window does not bind: the source travels 0.005 Å against a ±0.31 Å
window, and the visible cell lands where it lands untied (to 1e-14 Å, its esd to 2e-7
relative). The hold correctly leaves the tied column free. Two things a caller is told are not
what happened. First, `PHASE_UNCONSTRAINED` still names `phases.1.cell.a` and says "1 of its
parameters was refined without signal", while that column is the visible cell's and carries
its esd (5.42e-6 = 4.34e-6 / 0.8001). Second, the positive arm shows that when the window does
bind, nothing reports it: the source ends where four stages in a row (`cell` to `closing`), each stopped on
its lower edge, put it (5.2 × (1 − 1e-4)⁴ = 5.1979203, to every digit), the visible cell stops 2.34e-3 Å
(about 540 of the tie arm's esds) short and Rwp is 9× the free fit's, yet `at_bound` reads False and
no `BOUND_HIT` fires. Read, not traced: the stage commits the answer (refine.py:5273) before
`check_guards` (:5594) calls `table.bounds()` again, and `cell_window` anchors on the entry's
current value, so the guard sees a window centred on the answer rather than the one the solver
stopped on. That reaches any binding support window, tied or not; this fixture is the only one
here where one binds. Question (13).

**C22, `solve_magnetic`'s one-site release against the flat-moment hold** (`release_hold.py`;
macOS arm64, `[dev]`, 12-15 s an arm). The chosen dataset cannot exercise the pair: Cr₂WO₆
has one magnetic site, and `_starts` returns before any release when a class has fewer than two
(`strategy/magnetic.py`:1553-1554, read; `test_a_single_site_class_is_started_once`), so it was not run.
The two-site Pnma fixture of `tests/test_magnetic_solve.py` (Mn1 3.5 µB and Mn2 0.7 µB along x,
A-type 62.448, CW neutrons) was run through `solve_magnetic` instead: four classes, each fitted
from the flat seed and from each site alone then released, 21 fits an arm with the nuclear
reference. Arms: shipped; no_hold (`_flat_moment_scan` holding nothing, C7's arm); tiny (the
release at 1e-4 of the seed rather than 0.05); tiny_no_hold.

| Class (BNS) | shipped: start, ΔBIC | no_hold | tiny | tiny_no_hold |
|---|---|---|---|---|
| 62.448 (the truth) | flat, 1037.42 (Rwp 0.011395) | identical | identical | identical |
| 62.441 | Mn2 released, 144.628 | the same to 1e-6 | the same to 1e-6 | the same to 1e-6 |
| 62.447 | Mn2 released, 3.4185 | identical | 3.4185 | 3.4185 |
| 62.446 | Mn2 released, **−19.99** | Mn1 released, **−29.98** | flat, −19.99 | Mn2 released, −29.98 |

The hold acts in 8 of the 20 shipped trial fits, always on an azimuth: of a moment the leg
left on the polar axis (held at the moment stage's start and released at its answer), or, in
62.446, of both sites once their moduli collapse to 0.11 µB with esds of 542-552 µB. A released
site's angles are held only there (two fits), as the flat start's fit of the same class holds
them too. The verdict, the winner, its start and its ΔBIC are the same in every arm, and so is
the runner-up's to 1e-6. Two things move, both in the class the data reject. First, in the tiny
arm both released starts of 62.446 end in another minimum (Rwp 0.5060993 and 0.5060991 against
0.5060964), with no hold acting in the released fits themselves but the hold having held Mn2's
azimuth in the Mn2-only leg they start from; with the hold off as well (tiny_no_hold) the
Mn1-released start returns to 0.5060964. So the release fraction decides where a released site
lands, in combination with what the hold did to the leg. Second, the hold
moves 62.446's ΔBIC by 9.99 at an Rwp equal to 1e-9 relative, because ΔBIC's parameter charge is
the count of *free* moment rows in the result (`n_moment`, `strategy/magnetic.py`:1610-1611, read): a held
azimuth is not charged. Question (14).

**C25, the size cap against `SIZE_LAMBDA_POWER` in a joint fit** (`joint_size_cap.py`; macOS
arm64, `[dev]`, about 3.5 s an arm). The published Nd₂Ru₂O₇ pair of
`tests/test_acceptance_wavelength.py` (11-BM X-ray as histogram 0, the CW neutron pattern as
histogram 1, λ ratio 3.727) under its own `mccusker_structural` protocol, both λ held, with a
`size` stage appended that frees `lor_size` and `gauss_size`. Each stage's cap freeze is logged
per histogram table. Arms: shipped; no_cap; no_lambda (`SIZE_LAMBDA_POWER` emptied); tight
(`SIZE_CAP_RANGE_FRACTION` 1e-8, a cap of 4.05e-7°) and tight_no_lambda; tight6 (1e-6, a
cap of 4.05e-5°, just under the fitted size); and three arms starting both sizes at 2e-5
(column units) rather than 0: seeded, tight6_seeded, tight6_seeded_no_lambda.

| Arm | lor_size (°, column) | gauss_size | Rwp X-ray, neutron | what the cap did |
|---|---|---|---|---|
| shipped | 4.8e-5 ± 2.5e-4 | 3.2e-5 ± 5.5e-4 | 0.0919566, 0.0623754 | never armed |
| no_cap, tight, tight6 | identical to shipped, every digit | | | never armed |
| no_lambda, tight_no_lambda | 4.8e-5 ± 2.5e-4 | 3.6e-5 ± 5.9e-4 | 0.0919565, 0.0623747 | never armed |
| seeded | 6.8e-5 ± 2.5e-4 | 5.2e-5 ± 5.5e-4 | 0.0919567, 0.0623754 | never armed |
| tight6_seeded | 5.1e-5 ± 2.5e-4 | 0, on its floor (`FLOOR_HIT`) | 0.0919534, 0.0623760 | armed in `size` only |
| tight6_seeded_no_lambda | 5.3e-5 ± 2.5e-4 | 0, on its floor | 0.0919534, 0.0623762 | armed in `size` only (`gauss_size`) |

The sizes are not resolved on this pair (each within its esd of 0). Started at 0 they sit at 0
at every stage's compile until the closing stage moves them, so the cap, which arms only on a copy that
has already reached it at compile (`size_cap_hi`, vector.py:1033), never arms: switching it
off or narrowing it to 1/119 of the fitted size changes no digit. `SIZE_LAMBDA_POWER` off moves
the sizes 0.0006 and 0.0064 esd and the cell 5e-5 esd. The seeded positive arm shows the two
meeting as WP-1131's docstring says (least_squares.py:3294-3313): at the `size` stage's compile
the neutron copy of `lor_size` (7.45e-5°) arms and the X-ray copy (2e-5°) does not, so the
intersected bound is the neutron table's, 1.0867e-5 in column units (4.05e-5° / 3.727); both
copies of `gauss_size` arm and the neutron's binds, 1.18e-10 (1.64e-9 / 13.89). The stage
starts above both bounds and ends with both sizes at 0. The closing stage then compiles at 0,
nothing arms, and it takes `lor_size` to 5.13e-5°, 1.27× the 4.05e-5° cap and 4.7× the column bound the
`size` stage held it under; the closing compile declares the cap again, but nothing arms at 0. In every arm the
closing stage sets the size the caller reads, and it compiles before any copy reaches a cap.
Question (15).

**C26, σ widened at the compile-time blank scale while the scale is free**
(`blank_sigma_scale.py`; macOS arm64, `[dev]`, about 4 s a fit). Si SRM 640c in Kapton with its
measured blank, the `blank_free` protocol of `tests/test_acceptance_si640c.py` (3 Chebyshev
terms, the blank's esd column as `fixed_sigma`, its scale free from 1.0). Each compile's blank
scale is logged. The fit compiles eight times: the six declared stages, the closing stage, and
the report's fresh compile at the answer, which keeps the solve's σ (`fresh.sigma =
model.sigma`, refine.py:6433). Arms: start_1 (shipped); start_conv and start_3 (the scale started
at 0.85 and at 3.0); again (one more declared stage freeing every glob, so the closing stage
compiles one solve later); pinned (every compile widens σ at the start_1 answer's scale,
0.841316, by setting the scale for the compile alone; a free scale is a design row, so the
compile reads it only for σ); no_sigma (the blank's esd column dropped: no widening).

| Arm | scale the closing stage compiled at | answer's scale | worst move against start_1 (esd) | σ against σ at the answer's scale |
|---|---|---|---|---|
| start_1 | 0.837415 | 0.84132(1074) | — | up to 0.24 % |
| start_conv, start_3 | 0.837415 | the same | 2.5e-6, 1.4e-6 | up to 0.24 % |
| again | 0.837429 | the same to 1.3e-7 | 9.3e-5 | up to 0.24 % |
| pinned (σ at 0.841316 in every stage) | (σ at 0.841316) | 0.84128(1075) | **0.0061** (c0; scale 0.0036, `lor_size` 0.0047) | 0.0024 % |
| no_sigma (positive arm) | — | 0.84528(999) | **0.78** (c0; `lor_size` 0.67, blank scale 0.37, Si scale 0.34, Biso 0.22) | the widening itself is up to 45 % of σ_y |

The per-stage lag does not survive the plan: only the first compiles see the start (1.0, 0.85
or 3.0), and from the fourth compile on start_1, start_conv, start_3 and again compile at the
same scale to 1e-6. What reaches
the caller is the closing stage's own move: it compiles at 0.837415 and lands at 0.841316, 0.36
of the scale's esd, so the σ the result divides by is the one at 0.837415, within 0.24 % of
the σ at the answer on every channel (the widening it carries is up to 45 %). The pinned arm,
where every stage weights at the answer's scale, moves no value by more than 0.0061 esd
against the shipped fit, while dropping the widening moves values up to 0.78 esd, so the arms
can see a weighting effect of this kind; the lag is about 1/130 of it. Question (16).

**C27, the rules that act on σ** (`zero_sigma.py`; macOS arm64, `[dev]`, about 3 s a fit).
Re-derived first: WP-1952 has landed, so the row read at 4c55b9011 is out of date. There is no
`_floor_sigma` any more. A stated σ ≤ 0 leaves the fit under the reader option
`nonpositive_sigma="exclude"`, the default (`PatternData.in_range_mask`, pattern.py:236), or
takes the Poisson fallback √max(y, 1) under `"poisson"` (`_poisson_where_nonpositive`,
pattern.py:41, which `PatternData.sig` applies at :221). `RefinementResult.sig` applies the same
function to the σ the fit stored (results.py:2466), and the compile still widens σ for a
measured blank (C26). The dataset as chosen: a copy of `11BM_LaB6_cBN_mg2044.xye` with σ planted
at the strongest channel in the fitted range (8.070°, LaB₆ 110, y = 122 248, file σ 355.8),
under `test_acceptance_lab6_cbn.py`'s `PLAN_SHARED`. Arms: original; zero_exclude; zero_poisson;
floor (the positive arm: σ = 1e-3 × the column's median, 0.0115, what the retired floor gave a
zero, and which no rule touches).

| Arm | channels fitted (`sigma_rule`) | σ stored at the channel | LaB₆ wt % | worst move (esd) | `sig()` = `sigma` |
|---|---|---|---|---|---|
| original | 44 895 file | 355.8 | 17.787(319) | — | bit for bit |
| zero_exclude | 44 894 file, 1 excluded; reader's `PATTERN_SIGMA_NONPOSITIVE` | not in the fit | 17.729(319) | 0.28 (LaB₆ scale) | bit for bit |
| zero_poisson | 44 894 file + 1 Poisson | 349.6 | 17.788(319) | 0.009 | bit for bit |
| floor (positive arm) | 44 895 file | 0.0115 | 18.455(319) | **3.2** (LaB₆ scale); Rwp 6.4e-5, `STAGE_MAX_ITER` | bit for bit |

The rules no longer stack: in every arm the σ the result stores is the σ the fit used and
`sig()` returns it unchanged, so the second application is a no-op on a fit's own result, as
its docstring says (it acts only on a hand-built result). That column cannot fail by itself,
since no arm's fit stores a σ ≤ 0, so each arm also hands `sig()` a copy of its result with
σ = 0 planted at the strongest fitted channel (`sig_on_stored_zero`, added in the review
fix-ups and rerun at a4f540e14 with every other field unchanged): in all four arms `sig()`
returns √max(y, 1) there (349.6 at 8.070°; 343.1 at 8.069° under zero_exclude, whose 8.070°
channel is not in the fit) and every other channel bit for bit. A planted zero is now one channel's
worth of data: dropped by default, it moves the LaB₆ scale 0.28 esd and its fraction 0.18 esd
because the channel is a peak top; weighted as Poisson, 0.009 esd. The positive arm shows what
the retired floor did with the same zero: one channel weighted about a million times a median channel
(and 9.6e8 times its own file σ's weight), the LaB₆ scale 3.2 esd away and an Rwp of 6.4e-5. The blank's widening was
measured in C26 and does not meet these rules (it adds to a σ that is already positive).
Question (17).

**C29, the March-Dollase floor, the tie window and the unseen-phase hold** (`march_minor.py`;
macOS arm64, `[dev]`, under 1 s a fit). The dataset built as chosen: no vendored pattern has a
textured minor phase, so the `weak_second_phase` construction of `tests/_synthetic_weak_lines.py`
(Mo host, α-MoO₃ trace, its synchrotron instrument, Poisson counts on 7700) with the oxide drawn
at r = 0.6 along [010], at trace 0 (absent), 0.006 (the fixture's) and 0.03. Fitted with both
phases declared and MoO₃'s r free from 1.0 (plan: scales and background, cells, r; closing
stage), each trace under shipped, nosupport (`phase_support_sigma = None`), tied (r = 0.5·vars.rv,
rv free from 2, so `tie_window` gives rv ≥ 2e-6) and tied_nosupport; and a positive arm at trace
0 with r started at 2e-6 and the hold off, so the floor can be met.

| Trace | shipped | nosupport | tied | tied_nosupport |
|---|---|---|---|---|
| 0 | r held from `texture` on (with the cell), `PHASE_UNCONSTRAINED` 0.85σ names r | r 1.04(46), `PHASE_UNCONSTRAINED` 2.33σ names r | rv held, the code names rv | rv 2.08(92), r 1.04(46); the code names the cell only |
| 0.006 | r 0.6030(23), nothing held | identical | r the same to 7e-10 | identical to tied |
| 0.03 | r 0.6008(6), nothing held | identical | r the same to 3e-11 | identical to tied |
| 0, pole (positive arm) | — | Rwp NaN, `STAGE_NOT_FINITE` in all four stages, `MODEL_FAR_FROM_DATA` | — | — |

Where the oxide is there (at 0.006 and 0.03) the hold never acts and the tie window, 2e-6
against rv ≈ 1.2, never binds: the four arms agree to 7e-10, and r lands 1.33 and 1.30
esd from the truth. Where it is absent the hold holds r, through the variable as well (the column
reaches only the unseen phase), and without the hold r wanders to 1.04 ± 0.46, nowhere near the
floor; so on this fixture the pair never meets. One finding beside it, from the positive arm:
the floor is not a place the model is defined. MoO₃'s (0k0) lie exactly on the [010] axis, and
`cos2_alpha` returns their cos²α as 1 ± 2.2e-16 (probed with the script's own metric,
diag(1/a², 1/b², 1/c²) from the stored cell, not the compiled model's) (5 of the 11 off by one or two ulps, 3 of them above 1).
At r = 2e-6 the bracket r²cos²α + sin²α/r is then dominated by the rounding (2.2e-16/r = 1.1e-10
against r² = 4e-12), negative where cos²α rounds above 1, and `march_term` returns NaN for 3 of
the 11, and 8e14-2e15 instead of 1.25e17 for two more; at the floor itself, 1e-6, the same three
are NaN. That the pole arm's NaN comes from these reflections is inferred from the probe, not
traced inside the fit. At 1e-5 all eleven are finite, but five still read 7.4e14-1.46e15 against
1e15. The floor's docstring (structure.py:51) says every factor is finite in fp64 at every
angle on the bound itself. Question (18).

**C33, positions that move inside a stage whose list and windows are frozen**
(`frozen_positions.py`; macOS arm64, `[dev]`, about 1 s a fit). 11-BM NAC (`build_nac_inputs`)
cold-fitted from a cell 0.1 % short, Rietveld under `mccusker_default` and Pawley under
`pawley_default`, with the zero started at 0 (shipped), +0.1° and +0.6° (the positive arm,
past the 0.5° reflection margin). Every solve logs the zero at its start and its answer (no
geometric shift is free in either plan). The arm with less of the freeze runs each declared
stage three times in a row (16 solves against 6), so the list and the windows are recompiled
at two more points along every stage's path; it is run from 0 and from +0.1°.

| Arm | Rietveld: a (Å), zero (°), Rwp | largest in-stage zero move | Pawley: a, zero, Rwp | largest in-stage zero move |
|---|---|---|---|---|
| 0 | 10.251212(56), −0.00024(7), 0.1401 | 0.0056° (`zero`) | 10.251213(54), −0.00025(7), 0.1345 | 0.0052° |
| 0, repeated | the same to 8e-12 Å and 1e-11° | 0.0056° | the same to 2e-11 Å and 4e-11° | 0.0052° |
| +0.1 | scale on its floor, cell held from `cell` on; zero 0.1, no esd; Rwp 0.838, `MODEL_FAR_FROM_DATA` | 0 | 10.2653(78), 0.153(12), Rwp 0.836, `MODEL_FAR_FROM_DATA` | 0.040° (`cell`) |
| +0.1, repeated | identical | 0 | the same to 2.3e-7 Å | 0.039° |
| +0.6 | as +0.1 | 0 | 10.2450(65), 0.594(11), Rwp 0.831 | 0.0033° |

Recompiling three times as often changes no answer: from 0 the repeated arms agree to 2e-11,
and from +0.1° the Pawley fit lands in the same wrong basin to 2.3e-7 Å. In the converged fits
no stage moves the zero more than 0.0056°, under 2 % of the 0.3° of movement headroom every
window carries (`WINDOW_MIN_DEG`), and the Pawley off-data ridge marks the same eight reflections either
way. A 0.1° start error fails for reasons that are not the freeze: in Rietveld the scale falls to its floor in the first stage (`FLOOR_HIT`), after which
nothing of the phase moves the pattern, so the zero's column is flat: it never moves and ends
with no esd, and the support hold takes the cell from `cell` on; in Pawley the fit reaches the zero-cell
correlation's other basin (ρ = 0.985). So on NAC the pair does not change an answer, and the
positive arm cannot make it act, because the scale's floor or the basin decides first. Question
(19).

**C36, the background's start against the Le Bail partition at stage compile**
(`lebail_bkg_seed.py`; macOS arm64, `[dev]`, under 1 s a fit). Three patterns of one synthetic
Pnma phase (CW neutron 2.4 Å, drawn with W = 0.25, X = 0.001, U = V = Y = 0, true cell known):
#740's (`test_lebail_cycles.py`, strong peaks on a 300 + 2·2θ pedestal) and the two of
`test_lebail_background_hump.py` (the phase at 1/50 of that scale on the same pedestal, and
with a 600-count hump at 50°), each fitted as that module fits (`profile_only` Le Bail from the
true cell and widths). Arms: zero (`auto_background`, the default: every coefficient 0), seed
(`seed=True`), truth (the positive arm: the true curve held, four Chebyshev terms free from 0).

| Pattern | arm | Rwp | background / truth at 50° | W (truth 0.25) | Y (truth 0) | cell axis furthest from the truth, in its esds (ppm) |
|---|---|---|---|---|---|---|
| #740 | zero / seed / truth | 0.0108 / 0.0107 / 0.0108 | 1.004 / 1.004 / 0.994 | 0.2500 / 0.2499 / 0.2498 (6e-4) | within 1.2 esd of 0 in all three | b, −4.6 to −4.8 (esd 1.3) |
| flat | zero | 0.0547 | 0.978 | 0.219(20) | **0.079(25)**, U −0.016(8), X on its floor | c, −36(35) |
| flat | seed | 0.0468 | 0.983 | 0.249(12) | 0.034(14) | b, −38(20) |
| flat | truth | 0.0425 | 0.987 | 0.254(9) | 0.012(11) | b, −40(16) |
| hump | zero | 0.1001 | 0.817 | 0.190(55), `RESOLUTION_NOT_POSITIVE` | 0.030(67) | a, −60(130) |
| hump | seed | 0.0934 | 0.830 | 0.255(47) | −0.017(59) | a, −71(106) |
| hump | truth | 0.0405 | 0.996 | 0.253(10) | 0.010(12) | b, −40(16) |

On #740's pattern, where the peaks dwarf the pedestal, the start changes nothing (cell within
0.6 esd, widths within 0.4 esd, across all three). Where the phase is weak against the
pedestal the partition against an unfitted background does reach the answer: from zero, Y
ends 3.1 esd from its true 0 and U 1.9 esd negative on the flat pattern, and W 1.1 esd low with
`RESOLUTION_NOT_POSITIVE` on the hump; the seed takes W to within 0.1 esd of the truth on
both, but Y stays 2.4 esd off on the flat pattern and the hump's background still ends at 0.83
of the truth (WP-1542's 0.83, reproduced). Only the true curve held brings every width within
1.2 esd and the background to within 1.4 %. The cells move less: between the zero and truth arms by at most 1.2 of the truth arm's esds
on the flat pattern and 2.5 on the hump (0.4 of the zero arm's own, which are 6× wider), and
on the two weak-phase patterns the axis furthest from the truth is furthest in the truth arm
(2.6 esd, against at most 1.9 in the others; #740's b sits 3.5-3.7 esd off in all three), so what
the start moves first is the profile and the esds. Question (20).

**C37, a free measured-background scale beside the Chebyshev rows** (`blank_chebyshev.py`;
macOS arm64, `[dev]`, about 4.5 s a fit). C26's Si 640c in Kapton with its blank under the
`_fit_chebyshev` protocol, the blank's scale free from 1.0 under 2, 3 (the `blank_free`
fixture), 6 (`blank_free_cheb6`) and 10 Chebyshev terms (the positive arm, room for the
polynomial to imitate the blank), and held at 1.0 under 3 (`blank_held`) and 10. The scale's
correlation with each coefficient is read from the closing solve's correlation matrix.

| Arm | blank scale | largest ρ(scale, c_k) | Si scale (×1e-4) | Biso (Å²) | `lor_size` (°) | Rwp (own σ) |
|---|---|---|---|---|---|---|
| free, 2 terms | 0.501(16) | −0.81 (c0) | 2.942(12) | 0.4170(96) | 0.002169(83) | 0.0921 |
| free, 3 terms | 0.841(11) | −0.88 (c0) | 2.9449(53) | 0.4217(43) | 0.002287(37) | 0.0734 |
| free, 6 terms | 0.693(19) | −0.95 (c0) | 2.9453(57) | 0.4220(46) | 0.002295(39) | 0.0735 |
| free, 10 terms | 0.695(24) | −0.95 (c0) | 2.9451(57) | 0.4219(46) | 0.002293(39) | 0.0733 |
| held at 1, 3 terms | 1 | — | 2.9463(54) | 0.4228(44) | 0.002304(38) | 0.0736 |
| held at 1, 10 terms | 1 | — | 2.9456(50) | 0.4222(40) | 0.002303(35) | 0.0724 |

The blank's scale is not a measurement independent of the polynomial beside it: from three
terms to six it moves from 0.841 to 0.693, 7.7 of the six-term esd and 14 of the three-term
one. Its correlation with c0 grows with the
order to −0.95, under the 0.98 guard, so nothing fires (no `HIGH_CORRELATION`, no
`BACKGROUND_ABSORPTION`, whose targets are the `phases.` columns, the scale being part of
the span they are projected onto).
The specimen does not follow it: from three to ten terms, free or held, the Si scale, Biso and
`lor_size` move at most 0.44 esd (`lor_size`, held against free at 3 terms). Two terms are too
few (Rwp 0.092): there the scale falls to 0.50 and `lor_size` sits 3.2 of the three-term fit's esds low, which is the
polynomial's shortfall rather than the pair's. Question (21).

**The ramp halves of C3 and C18** (2026-12-22, `ramp.py`, `ramp_report.py`; the 17 frames of
`seqrefine_cucr2o4/`, 6.8 to 288.7 K, chained cold to hot with WP-2301's models and
`series_sample_refine`). These rows waited for a harness that fits the files, and WP-2301
brought one. Switching off the stage-start hold, the support test (hold and collapse both) or
the cell reset leaves all 17 fits bit-identical. CuO, the minor phase, reads 16.5 to 27.0σ on the
package's own support test, so the 3σ rule never comes near it. `intermediate_ftol=None` changes
no hold decision, moves no value by more than 0.013 plain esd and costs 660 iterations against
526.

The positive arm adds a third phase the sample lacks (cubic, started at 5.2 Å, scale 1e-9) to
every frame:

| Arm | Absent phase | Its cell along the ramp (Å) | CuO scale, largest move | Frames at `max_iter` | Iterations |
|---|---|---|---|---|---|
| shipped | collapsed in frame 1 and held there, held from the start in the other 16 | 5.198 throughout | — | 0 | 502 |
| no stage-start hold | held in 10 frames, always by the collapse; free in 7 | 5.198 to 6.496 | 10.7 plain esd | 4 | 3580 |
| neither hold nor collapse | free in 17 | 5.201 to 6.496 | 8.6 | 1 | 2047 |
| no cell reset | as shipped, bit for bit | 5.198 throughout | 0 | 0 | 502 |
| `intermediate_ftol=None` | as shipped | 5.198 throughout | 0.002 | 0 | 617 |

On the single pattern of `test_absent_phase.py` the hold and the collapse each gave the default
answer alone. Along a chain they do not. Without the hold the collapse catches the phase in 10
frames. In the other 7 the phase passes the support test: it is broad enough to fit background
(`BACKGROUND_ABSORPTION` names its scale in the same 7). Its cell then walks from frame to
frame, to 6.50 Å. CuCr₂O₄'s own values move at most
3.0 plain esd in either arm. The CuO scale, which a caller reads as a phase fraction, moves by
up to 10.7 plain esd (81.9 % of its value).

**C35, the carried intensities against the equal-start seed and the floors** (2026-12-22, same
scripts; the same chain in Le Bail mode, CuO left out, forward and backward). Three arms per
direction: the previous pattern's intensities carried (`carry_hkl_intensities=True`), every
pattern from the equal-start seed (`False`), and, as the positive arm, every second carried
intensity put on `LEBAIL_INTENSITY_FLOOR` before it seeds the next pattern. No cell length
moves by more than 2.3e-6 plain esd, no reflection's intensity by more than 9e-8 of its
pattern's total, and the iteration counts are equal (142 forward, 366 backward). 13 to 46
reflections a frame end on the floor, the same number in every arm of a direction, so a
floored start does not keep a reflection on the floor. The partition reaches its own fixed
point in every fit and forgets its start.

The Le Bail fits themselves are poor. On the 134 K frame (`OH_26`), fitted alone, the isolated
peak at 4.98° is calculated at 3.4 times its net observed area, and at 1.7 times with a 12-term
background above 3° in place of the 8 terms used here. Pawley on the same frame and background
gives 0.71. The calculated excess matches the net counts the background leaves in the peak's
wide window, so this is C36's effect again: the partition gives a peak whatever the background
left under it. C35's reading is of the start alone.

### Verdicts (2026-12-09, from the answers)

Each pair's reading, from the answers to § Questions for the maintainer (2026-11-16 to
2026-11-18; the handover entry of 2026-12-09 gives each answer with its grounds). "Ruled" is
the maintainer's word, or Mike's on the magnetic path under #1075; "settled" is Claude's call,
with its grounds, which the maintainer may reverse. The size is from § Measured, in the esd
basis given there. Where an answer owes a change, the last column names it and where it is
built; "follow-up PR" means one of ours, off `main` once this PR merges.

| # | What the measurement shows | Size | Reading | Answer | Owed change, and where it lives |
|---|---|---|---|---|---|
| C1 | `profile_fraction`'s range, excess and admissible flags are identical with and without the support hold; the hold keeps the cell at 2 of 12 grid refits, both in the barrier | W 0.013 pp, Δχ² 0.06 | independent | Q1, settled | `fraction_profile.py`'s docstring (lines 14-23) rewritten to this measurement: follow-up PR (text and one test) |
| C2 | the interval's refits hold the trace's cell, and the upper end sits on a step the hold made; on cpd-1a nothing is held | 0.56 esd (the upper end, early) | clash | Q8, settled | the interval's refits hold only what the fit held (no stage-start hold, no collapse inside the walk): follow-up PR (the profile interval) |
| C3 | the window and the reset change no digit; the hold and the collapse each give the default alone; the absent cell held at 5.2 Å with no esd is the hold's designed output (WP-1999) | held 5.2 Å against free 5.0243(21) Å at 2.62σ | independent on the fixture | Q2, settled | none. On the CuCr₂O₄ ramp (2026-12-22) nothing acts on its two phases. With an absent phase added, the hold is load-bearing along the chain: without it the phase escapes the collapse in 7 of 17 frames |
| C3a | with a user tie the window never binds and the visible cell is the untied answer; a ±0.01 % window binds with no report | 1e-14 Å; positive arm 2.34e-3 Å (about 540 esd) | independent on the fixture | Q13, settled | two reports, each a bug for its owner: `PHASE_UNCONSTRAINED` leaves out a column whose reach includes a seen phase; `check_guards` reads the bounds the solver used: follow-up PR (absent-phase and bound reports) |
| C4 | absorption changes no ridge-hold decision; ΔB lands to 3e-9 Å² on SRM 660a; a one-reflection phase takes an undeclared µR in its fraction | 6.0 % of the fraction (0.44 of the scale's esd) | independent | Q5, settled | the µR sentence in `rietx.help`'s `SCALE_B_INSEPARABLE` entry and the manual, not in the message: follow-up PR (text and one test) |
| C7 | the shipped order gives both #599 verdicts right; without the hold or the turn the test certifies a flat or trapped direction as symmetry-fixed | no value moves; esds only | ordered | Q6, ruled by Mike (2026-11-18, #1075) | the test's own guard (the flat-rotation axis, overlap 1 to roundoff), `_flat_moment_scan` reading `column_reach`, and pins on #599; the row's datasets become the #599 fixture and simulated NiO on R-3m:R, with Cr₂WO₆, LaMnO₃ and Co₃O₄ as negatives: follow-up PR (magnetic path) |
| C10 | `FLOOR_HIT` on the scale and `PHASE_UNCONSTRAINED` on the cell fire for one absent phase | two findings, one cause | not stated: Q3 answered the report, not the pair | Q3, ruled by the maintainer (2026-11-17) | `PHASE_UNCONSTRAINED` absorbs the second code for the same phase (`CELL_RUNAWAY` too, C3's positive arm): follow-up PR (absent-phase and bound reports) |
| C12 | a caller's Stephens block outside the cone leaves the LM fit unconstrained for the whole plan with no record; `STEPHENS_STRAIN_NOT_POSITIVE`'s advice leads there | 19 of 43 reflections out; TRF's answer to 0.14 of its esds | clash | Q7a, settled; Q7b, ruled by the maintainer (2026-11-17) | the suggestion stops sending an LM fit into the unconstrained path; an outside start moves onto the isotropic ray, and the move is recorded: follow-up PR (the Stephens start) |
| C14 | on NAC the rows never bind (smallest Γ_G² 1179 ε); on the touching-truth LaB₆ they hold Γ_G² at ε, recorded only by `CONSTRAINT_ACTIVE` with an empty `where` | U, V, W, X 0.4-0.7 esd, toward the truth | not stated: Q4 answered the report, not the pair | Q4, settled | `CONSTRAINT_ACTIVE` names U, V, W and X in `where`; `bound_findings` takes LM's active constraint rows as it takes box bounds: follow-up PR (absent-phase and bound reports) |
| C18 | no hold decision changes with the tolerance, with the closing stage or without it. Without it (`closing_window_tol=None`, a caller's opt-out) the absent zircon ends free, its scale 1.8 plain esd from zero, with no `PHASE_UNCONSTRAINED` | ≤ 0.0053 plain esd (0.065 without the closing stage) | independent | Q10, settled | the zircon line is this row (2026-12-09); the CuCr₂O₄ ramp agrees (2026-12-22: no decision changes, ≤ 0.013 plain esd) |
| C19 | bit-identical at 1e-6, 1e-9 and the positive arms 1e-2 to 5e-1; every stage ends in 2-3 iterations | 0 | does not meet on this dataset; closed (the closing stage repartitions at the answer in every arm, and Pawley is the direction, 2026-11-05) | Q9, settled | none |
| C20 | Pitschke's c is start-invariant on four lab patterns; on CPD corundum the start at 0 reaches τ's ceiling or the off answer, as rounding falls (2026-12-22) | Al Biso 0.83 plain esd where it reaches the ceiling | ordered (the seed is load-bearing on corundum) | Q11, settled | a Pitschke row in `tests/test_seed_invariance.py` asserting invariance on four patterns and naming CPD corundum as the failing case: follow-up PR (text and one test) |
| C21 | at most one of extinction and roughness leaves its identity; either order gives the same values; an idle partner inflates neighbours' esds up to 2.3× | ≤ 0.0072 plain esd | independent; the inflation is the designed marginal reading (WP-1929) | Q12, settled | none |
| C22 | on the two-site Pnma fixture the winner, start and ΔBIC are identical with the hold off and with the release at 1e-4; Cr₂WO₆ has one site; the hold raised a rejected class's ΔBIC by 9.99 | 0 | independent; the row's dataset becomes the two-site Pnma fixture | Q14, ruled by Mike (2026-11-18, #1075) | ΔBIC charges the class's moment dimension, the sum of `determinable_amplitudes` over its independent sites, whatever a stage held: #2273 (magnetic path); `compare_freed` and the rigid-body check, PR #2523. The distortion block test is Mike's (#1075) |
| C25 | the size cap never arms on the joint X-ray and neutron pair of § Datasets; seeded, the closing stage moves the size 1.27× past it | — | independent, reconciled by design; the cap stays a stage-granularity backstop | Q15, settled | none |
| C26 | the per-stage lag washes out; the values lie within 0.0061 esd of a fit weighted at the answer | 0.0061 esd, under WP-2017's 0.1 plain-esd bar | independent | Q16, settled | none |
| C27 | since WP-1952 no rule stacks: `sig()` returns the stored σ bit for bit; a planted zero is excluded or Poisson-weighted | 0.28 esd (excluded), 0.009 (Poisson) | dissolved by WP-1952 | Q17, settled | its re-derivation row rewritten to the current σ rules (2026-12-09) |
| C29 | the March floor, the tie window and the unseen-phase hold never meet; at the 1e-6 floor 3 of 11 on-axis factors are NaN | — | independent | Q18, settled | clamp `cos2_alpha` to [0, 1] and correct the floor's docstring; raise `MARCH_R_MIN` only if a test after the clamp shows a need: follow-up PR (the March-Dollase floor) |
| C33 | recompiling the list and windows three times as often changes nothing | 2e-11 | independent; closed | Q19, settled | none |
| C35 | carried intensities, the equal-start seed and half the intensities on the floor all end at one answer, along the ramp in both directions (2026-12-22) | ≤ 2.3e-6 plain esd | independent for the refined parameters: the partition forgets its start | settled by Claude on the measurement (2026-12-22) | none |
| C36 | the partition reads the background the stage starts from; from a zero start the weak-phase widths end off, the seed fixes W but not Y | 1.1-3.1 esd | ordered by design (WP-1542) | Q20a, settled; Q20b, ruled by the maintainer (2026-11-16) | Q20b: `seed=False` stays (#725 closed 2026-11-04) and the "under a broad hump, hold SNIP" recipe is withdrawn, carried out by #1630 (merged 2026-11-17) |
| C37 | the blank's scale follows the Chebyshev order beside it (0.841 at 3 terms, 0.693 at 6) with no code firing; the specimen does not follow | 7.7 esd (blank scale); ≤ 0.44 esd (specimen) | independent for the specimen | Q21, settled | one `help.py` sentence: the blank's scale depends on the polynomial order beside it: follow-up PR (text and one test) |

The rows of § Datasets stay as chosen before running. Mike's rulings replace two of them: C7's
datasets become the #599 fixture, with simulated NiO on R-3m:R as a second flat-rotation
family, and C22's the two-site Pnma fixture.

### Questions for the maintainer (2026-11-16, answered 2026-11-16 to 2026-11-18)

Asked on 2026-11-16, when the verdict on each was left to a ruling. Every question is now
answered: the answer follows each one, the reading is in § Verdicts, and the handover entry
of 2026-12-09 gives each answer's grounds.

1. **C1.** On the two-basin fixture the support hold changes the width profile's answer by
   nothing (range, excess and admissible flags identical; the two held points move 0.013 pp in
   W and 0.06 in χ², both outside the cut). Is C1 recorded *independent* on this evidence, and
   should `strategy/fraction_profile.py`'s docstring (lines 14-23, the pre-WP-1523 account of
   χ² running away at 4× and 8×) be rewritten to this measurement, and by which WP?
   *Answer.* Settled by Claude (2026-11-16): independent; the docstring is rewritten to this measurement.
2. **C3.** On the absent-phase fixture the window and the reset never act, and the hold and
   the collapse each give the default answer alone. The measured difference the triple makes
   is the absent phase's own row: held at 5.2 Å with no esd, or free at 5.0243(21) Å and 2.62σ.
   Is that the *designed* outcome (the row reads as the hold's purpose), so C3 is recorded
   independent on this fixture? And is the CuCr₂O₄ ramp still owed for C3, given that it needs
   a series harness the tree does not have (WP-2003's family B)?
   *Answer.* Settled by Claude (2026-11-16): independent; the held cell with no esd is the hold's designed output (held paths leave the result, WP-1999). The ramp half stays owed on WP-2003's series harness, with no harness built for it alone.
3. **C3 and C10, two codes for one cause.** When the reset and the collapse reach one path,
   `CELL_RUNAWAY` fires beside `PHASE_UNCONSTRAINED` on `phases.1.cell.a`; under the default
   plan, `FLOOR_HIT` on the scale fires beside `PHASE_UNCONSTRAINED` on the cell. Should a
   caller see both (each names a different act), or should one defer to the other? Neither
   is a wrong value; the question is what a reader is told.
   *Answer.* Ruled by the maintainer (2026-11-17): `PHASE_UNCONSTRAINED` absorbs the second code for the same phase, so one cause gives one finding.
4. **C14.** When the answer sits on a Γ_G² row, the only record is `CONSTRAINT_ACTIVE` with an
   empty `where`; U, V and W read `at_bound` False and carry free-fit esds. Should
   `bound_findings`' active set (and so `at_bound`) take the rows' active set as it takes the
   box's (WP-1929's "a row on its bound stays in the matrix" rule, extended to a combination),
   or should `CONSTRAINT_ACTIVE` carry the paths in `where`, or both? NAC, the dataset chosen
   for the row, never reaches it; the synthetic touching-truth pattern does.
   *Answer.* Settled by Claude (2026-11-16): both. `CONSTRAINT_ACTIVE` names U, V, W and X in `where`, and `bound_findings` takes LM's active constraint rows as it takes box bounds.
5. **C4.** Absorption changes no ridge-hold decision, and the hold never fires on SRM 660a
   (ΔB lands to 3e-9 Å²). On the ridge phase, an undeclared µR moves the weight fraction
   6.0 % relative (0.44 of the held fit's scale esd) with or without the hold, because B there cannot
   carry ΔB either way. Is C4 recorded *independent*? And should `SCALE_B_INSEPARABLE`, which
   already states the fraction's sensitivity per Å² of B, also say that an undeclared
   absorption correction lands on that phase's fraction rather than its B?
   *Answer.* Settled by Claude (2026-11-16): independent; the µR sentence goes in `rietx.help`'s `SCALE_B_INSEPARABLE` entry and the manual, not in the message.
6. **C7.** On Cr₂WO₆ and LaMnO₃ the hold never acts, so the pair never meets; on the #599
   combination fixture the shipped order gives the test's verdict right both ways (not
   stationary at 10.3°, stationary on [111]) and the test moves no value. The arms remove the
   hold or the turn rather than reorder them, so what is measured is a dependency: the test's
   verdict is right only once both have acted. Is C7 recorded *ordered* on that evidence? The
   `no_hold` and `no_turn` arms show the test itself cannot tell a flat combination or a trapped
   meridian from a symmetry-fixed direction: should it carry a guard of its own (refusing a
   candidate whose Δχ² vanishes because another free angle absorbs the move), or is the hold's
   precedence the design? And should the row's
   datasets be replaced by the #599 fixture, since the two chosen ones cannot exercise it?
   *Answer.* Ruled by Mike under #1075 (2026-11-18): ordered. The test carries a guard of its own, since four caller plans bypass the hold's precedence; the row's datasets become the #599 fixture and simulated NiO on R-3m:R.
7. **C12.** A caller's Stephens block that starts outside the cone makes the default LM fit
   unconstrained for the whole plan (the seed skips a nonzero block, the rows drop at every
   infeasible start), with nothing in the record saying so; following
   `STEPHENS_STRAIN_NOT_POSITIVE`'s own advice from a TRF answer lands there (19 of 43 out,
   the same suggestion again). Is C12 recorded a *clash*? And which of these, if any, is the
   owner's to do: (a) a record or code when a phase's cone rows are dropped; (b) the
   suggestion to stop telling an LM fit to switch to LM; (c) put an infeasible start back on
   the isotropic ray (as `seed_stephens` does for a zero block, and as the `*_seeded` arms show
   holds the cone), which changes a caller's starting values and so is a default flip?
   *Answer.* Settled by Claude (2026-11-16): a clash, and (b) the suggestion is fixed. Ruled by the maintainer (2026-11-17): (c) the start moves onto the isotropic ray, and the move is recorded. The ruling names no magnitude on that ray; that part is settled by Claude (2026-12-22, handover log).
8. **C2.** On the trace the hold acts inside the interval's refits and narrows the upper end
   by 0.56 esd (14 % of the width), and that end sits on a step the hold made rather than a
   crossing of the cut. On cpd-1a's corundum (1.15 wt % weighed) no refit holds anything
   (§ below). Is C2 recorded a *clash* on the trace's evidence? Should the interval's refits
   hold only what the fit held (no stage-start hold and no collapse inside `_walk`), or should
   a held refit end the side as `"error"` the way an unmeasurable point does, so a hold never
   becomes an end?
   *Answer.* Settled by Claude (2026-11-16): a clash; the refits hold only what the fit held, with no stage-start hold and no collapse inside the walk.
9. **C19.** On #740's pattern `intermediate_ftol` never binds (2-3 iterations a stage), so the
   partition never runs at a 1e-6 end point that differs from 1e-9. Is C19 recorded *does not
   meet on this dataset*, and is a dataset whose Le Bail stages run long owed, or is the row
   closed by the closing stage (which repartitions at the answer in every arm)?
   *Answer.* Settled by Claude (2026-11-16): does not meet on this dataset, and closed.
10. **C18.** On cpd-1a with zircon declared no hold decision changes with the tolerance, with
    or without the closing stage; B7's flip no longer reproduces. Is C18 recorded
    *independent* on this evidence? Without the closing stage the absent zircon ends free
    with no `PHASE_UNCONSTRAINED` (scale 1.8 plain esd from zero); is that the support test's
    designed reading, or worth a row of its own?
    *Answer.* Settled by Claude (2026-11-16): independent; the zircon without the closing stage is written into C18's row in § Verdicts, since it needs a caller's opt-out.
11. **C20.** Pitschke's c is start-invariant on four of the five lab patterns; on CPD corundum
    the start at 0 reaches τ's ceiling outside the model's regime and moves Al Biso 0.83 plain
    esd, while the shipped seed stays off. Is C20 recorded *ordered* (the seed is load-bearing
    for Pitschke on corundum), and is a Pitschke row owed in
    `tests/test_seed_invariance.py`, which today asserts Suortti only?
    *Answer.* Settled by Claude (2026-11-16): ordered; a Pitschke row is owed in `tests/test_seed_invariance.py`.
12. **C21.** On five lab patterns from three laboratories at most one of extinction and
    roughness turns on, and the order changes no value (≤ 0.0072 plain esd). Is C21 recorded
    *independent* on this evidence? The idle partner inflates the neighbours' esds up to 2.3×,
    and on corundum the order picks which of two off states roughness reports, and so which
    esds: is that WP-1929's designed marginal reading, or a report an idle correction owes
    (for instance, that it ended at its identity)?
    *Answer.* Settled by Claude (2026-11-16): independent; the inflation is the designed marginal reading (WP-1929).
13. **C3a.** With a user tie from an unseen phase's cell to a visible one, the shipped window
    does not bind on the fixture and the visible cell is the untied answer, so is C3a recorded
    *independent* there? Two reports are owed a ruling. (a) `PHASE_UNCONSTRAINED` names the tied
    source as "refined without signal" while it carries the visible cell's esd: should the
    finding leave out a column whose reach includes a seen phase, as the hold already does?
    (b) When a support window binds (the ±0.01 % positive arm), `at_bound` and `BOUND_HIT` stay
    silent; read, not traced, the guard recomputes the window around the committed answer: should
    `check_guards` read the bounds the solver used (frozen with the window set), and is that
    the owner's fix (WP-1110's window) or a new row?
    *Answer.* Settled by Claude (2026-11-16): independent; (a) and (b) are both bugs, routed to their owners.
14. **C22.** On the two-site fixture the release and the flat-moment hold never meet on a class
    the data support: winner, start and ΔBIC are the same with the hold off and with the release
    at 1e-4. Is C22 recorded *independent* on this evidence, given that the dataset chosen for it
    (Cr₂WO₆, one site) cannot exercise it? And one finding beside the pair: a held azimuth is not
    charged in ΔBIC (`n_moment` counts free moment rows), so the hold raised the rejected class
    62.446's ΔBIC by 9.99 at an unchanged χ². Should ΔBIC charge the class's moment DOFs whatever
    a stage held, or is a held direction rightly free of charge?
    *Answer.* Ruled by Mike under #1075 (2026-11-18): independent, on the two-site Pnma fixture; ΔBIC charges the class's moment dimension (the sum of `determinable_amplitudes` over its independent sites) whatever a stage held.
15. **C25.** On the Nd₂Ru₂O₇ pair the size cap never arms (the sizes are unresolved and only
    the closing stage moves them), and a positive arm shows the cap and the λ scaling meeting
    as WP-1131 documents: the neutron copy arms first and its bound, in column units, is the one
    the intersection keeps. Is C25 recorded *independent* (reconciled by design) on this
    evidence? And beside the pair: the cap arms only at a compile where a copy has already
    reached it, so a size the closing stage moves past it (1.27× in the positive arm) is never
    capped. Is that the intended reach of a stage-granularity backstop, or does the closing
    stage owe the cap a second look?
    *Answer.* Settled by Claude (2026-11-16): independent, reconciled by design; the cap stays a stage-granularity backstop.
16. **C26.** On Si 640c in Kapton the stage-start scale's lag washes out of every intermediate
    stage, and what reaches the caller is the closing stage's own move (0.36 esd of the
    scale), which leaves `result.sigma` within 0.24 % of σ at the answer and the values within
    0.0061 esd of a fit weighted at the answer throughout. Is C26 recorded *independent* (the
    lag accepted, as forward.py's comment says) on this evidence, and is the bar for "the
    lag is accepted" the maintainer's to state?
    *Answer.* Settled by Claude (2026-11-16): independent, on the 0.1 plain-esd bar WP-2017 already uses.
17. **C27.** Since WP-1952 the σ rules no longer stack: `RefinementResult.sig` returns a fit's
    σ unchanged in every arm, and a planted zero is excluded (0.28 esd on a peak top) or Poisson
    weighted (0.009 esd), where the retired floor moved the scale 3.2 esd. Is C27 recorded
    *dissolved* by WP-1952, and should the row's file:line be rewritten to the rules above?
    *Answer.* Settled by Claude (2026-11-16): dissolved by WP-1952; C27's row in § The table is rewritten to the current σ rules.
18. **C29.** On a synthetic textured MoO₃ trace the floor, the tie window and the hold never
    meet: the hold holds an absent phase's r (directly or through a variable), and a seen
    phase's r is the same in all four arms. Is C29 recorded *independent* on this evidence? And
    the positive arm's finding, for B9's owner: at the 1e-6 floor (and at 2e-6) `march_term`
    returns NaN for reflections on the texture axis whose cos²α rounds above 1, so a fit started
    there is NaN in every stage. Should `cos2_alpha` clamp to [0, 1], should the floor rise
    to where the rounding no longer sets the factor (2.2e-16/r equals r² at r = 6e-6, and
    at 1e-5 five of eleven factors are still off), or both, and does the
    floor's docstring need correcting either way?
    *Answer.* Settled by Claude (2026-11-16): independent; clamp `cos2_alpha` to [0, 1] and correct the floor's docstring, raising `MARCH_R_MIN` only if a test after the clamp shows a need.
19. **C33.** On NAC cold-fitted from a cell 0.1 % short, recompiling the list and the windows
    three times as often changes no answer (2e-11 from a zero of 0; the same wrong basin from
    +0.1°), and no converged stage moves the zero more than 0.0056°. Is C33 recorded
    *independent* on this evidence? A larger start error fails before the freeze can act (the
    Rietveld scale floors in the first stage; Pawley lands in the zero-cell basin at ρ 0.985),
    so is a dataset that moves a position by more than the 0.3° headroom inside one stage and
    still converges owed, or is the row closed?
    *Answer.* Settled by Claude (2026-11-16): independent, and closed.
20. **C36.** On #740's pattern the background's start changes nothing; on the weak-phase
    patterns of `test_lebail_background_hump.py` the first partition against an unfitted
    background leaves the profile 1.1-3.1 esd off from a zero start, the seed recovers W but
    not Y (2.4 esd) or the hump, and only the true curve recovers both. Is C36 recorded
    *ordered* (the partition reads the background the stage starts from, by design), and is
    #725's question, whether `seed=True` should be the default, answered or reopened by these
    numbers? (The verdict on a default is the maintainer's.)
    *Answer.* Settled by Claude (2026-11-16): ordered by design (WP-1542). Ruled by the maintainer (2026-11-16): `seed=False` stays (#725 closed on 2026-11-04), and the "under a broad hump, hold SNIP" recipe is withdrawn (#1630).
21. **C37.** On Si 640c in Kapton the blank's refined scale depends on the Chebyshev order
    beside it (0.841 at 3 terms, 0.693 at 6, 7.7 esd), with ρ(scale, c0) reaching −0.95 and
    no code firing, while the specimen moves at most 0.44 esd from 3 to 10 terms, free or
    held. Is C37 recorded a *clash* (the scale a caller reads as "how much blank" is not
    separable from the polynomial), *independent* (the specimen does not care), or something
    the scale's own reading owes, for instance a note that a free blank scale is conditional on
    the polynomial order?
    *Answer.* Settled by Claude (2026-11-16): independent for the specimen; one `help.py` sentence says the blank's scale depends on the polynomial order beside it.

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

Every pair in `2002-batch/clashes.md` has a measured row or a stated reason it was dropped.

## References

- WP-2002, `docs/wp/2002-batch/clashes.md`; WP-1320 (the fraction profile's clash);
  WP-1523 (the significance test).
- `docs/milestones/generality.md`, the plan review's clash-table requirement.

## Handover log

- **2026-12-29 (readings that changed when nothing physical did, a ghostshift runner)** — Readings that hung
  on the last digit of a start value or an intensity no longer do. No fitted value changes. Branch
  `night-1228-rounding` (#2706). Two repairs in the magnetic path followed in `night-1228-rounding-magnetic` (#2707).
  - *What was covered.* Start values and intensities were moved by 1e-14 to 1e-10 of themselves, and every
    field, code, status and printed word of the result, the report and `suggest` was compared. Three passes.
    (1) 226 tests from about 12 % of the files, and 15 kinds of fit on 30 inputs each. No diagnostic code,
    status, `at_bound` or `held` changed there, beyond the constraint finding of the entry below. (2) 197 tests
    of 219 more files, stopped at about 6 % of them. Words changed in 46, and codes in some. (3) A random
    quarter of the tests the first two had not run: 370 tests with
    552 fits, each also replayed with no nudge. The other three quarters were not run.
  - *Triage of pass 2*, the 46 and 4 where only a printed digit moved. 16 are the harness: 11 differ under a
    replay with no nudge, 1 injects its fault by call count, and 4 leave the warm refit when a start moves.
    6 had a defect, of four causes, now mended. 24 are edges, in the table. The 4 are last digits. Five tests
    fail under the harness because they count solver calls or expect one fit. They pass without it.
  - *Triage of pass 3.* Words changed in 83 tests. 9 of them also differ with no nudge, and one keys its injected
    fault on the data. 16 had a defect, of four causes. Two causes are mended here (12 tests)
    and two in the branch for Mike (4 tests). 57 are edges, in the table. A code or a flag came or went
    in five: `STAGE_SLOW_DESCENT` in two, `at_bound` of a scale in two, X's limit in one. Replayed on the code
    with all four, none of the 74 moves in a mended reading. 11 tests fail under the harness and pass without it.
  - *Why it stops here.* The quarter found four causes in 370 tests against four in 197, and all four are
    siblings of ones mended before it. What is left would mostly repeat the table.
  - *Mended: order.* Rows with equal values were listed by their last digit. These were neighbours at one
    distance (25 LaB₆ cells gave 9 bond tables), ticks at one position, a d-shell's members, the reflections
    outside a fit range, the line a residual peak names, the axes of the texture ranking, equal correlations,
    a soft mode's sign, the steps and direction gaps of a series, and the summary's exchangeable parameters. They use `symmetry._order_with_ties` now. `suggest`
    listed a phase's two occupancies in either order in 35 of 60 fits of two rutile models, and in none of 24 now.
  - *Mended: the exchange scan.* Columns that are one to rounding shared a partner's loading at random.
    Corundum's largest loading was 613, 33 or 900 at starts 4e-14 apart, and is 3.38. Fluorite's was 5290 to
    15400, and is 6.06. The columns are scaled first, and the solve is cut where `resolved_correlation` cuts. The
    loadings are the minimum-norm split, not a measurement of the share. Zincite's flat triple sits at 10.7 times
    the cut and is left in, with the same partners at every start and loadings up to 283 to 295.
  - *Mended: no intensity.* A line whose intensity is a rounding was read by that rounding. Altomare's count took a
    line of exactly 0 as one observation and one of 4e-29 as none. Both are none now. R_Bragg's count left out a
    line of exactly 0 and took one of 1e-33 (67 or 76 of 86). Both are counted now.
  - *Mended on the magnetic path*, in `night-1228-rounding-magnetic` (#2707).
    (1) A magnetic child's line with neither part was ticked on the phase's own row or the magnetic one by the ratio
    of two roundings (95 to 121 of 344 lines). It goes on the phase's own row, or on the magnetic row where the
    stated magnetic group forbids it a nuclear part. (2) Two propagation vectors with the same matches
    and one worst offset traded the name of best. They are listed by name, and the note calls it a tie that chooses
    nothing.
    Both are settled by Claude under the written rules: (1) `_magnetic_fraction`'s docstring, "0 where both vanish",
    and (2) Rule 1 of `docs/DESIGN-RULES.md`. Mike's Claude agreed on the PR and probed both. Mike has not ruled on them.
  - *Mended: a gain on an absorbed candidate.* `suggest` read 0 to 6 on a column the free set already holds. It is 0
    now, below √n of the column's own error. Of 14 kinds of synthetic fit from three starts, the Lorentzian widths
    sit at 0.01 of that cut or less in nine. Nothing else is under 11, but for `gauss_size` at 0.12 to 0.30 and
    `gauss_strain` at 0.45 to 1.57. So `gauss_strain` can still fall either side.
    The largest gain was 3.7 at half the cut, 0.13 at the cut and 0.06 at twice it.
  - *Mended: esds.* An angle in a cell tied to a sum had an esd or none by the start (70 to 103 of 312 in LaB₆ without
    one, now the same 22 as in the untied fit). A cubic cell's fixed angles read 6e-36° or none, and now none.
  - *Proof that no fit moved.* 971 fits of 29 test files, the files of every fit whose effective count moved among them, ran on the
    source without the changes and with them. Every value and esd (11 461 parameter rows), Rwp, χ², Rexp, y_calc and diagnostic code is
    bit-identical. The effective count moved in 48 (226 to 165 for a weak Le Bail phase, 64 to 50 beside an
    absent phase), and no `DATA_SUPPORT` level changed. 17 more fits differ only in which test built a shared fixture.
    The run was on `316662ea19`. It held the first of the two magnetic
    repairs, which changes no fit. What came after it is `main` merged in.
  - *Threads and kernels*, on the 15 fits. A repeat and 7 threads are bit-identical. One thread and the numpy
    kernels differ in last digits only. No word, code or status differs.
  - *The GUI test that depended on timing* was a class. At idle priority 8 of 9 failures were vitest's own 5 s
    limit, and the rest were waits of 1 s. A wait may now take 60 s and a test 180 s. With 16 busy
    processes above it, an idle-priority run passed 1394 of 1394 in 232 s. Eight tests took over 5 s, and the
    longest 35.8 s against 2.0 to 3.9 s on a free machine. The 180 s is three waits, so a stuck wait reports
    itself before the test's own limit cuts it off.
  - *Honest edges, left as they are.*

    | what changes | when | why it is left |
    |---|---|---|
    | counts and order of residual peaks, regions and satellites | intensities nudged, where the model is flat or the data have no noise | a channel stands at the threshold, and either count is right |
    | whether an attribution is significant, its shares and small coefficients | a nudge, or one thread | the gate's threshold falls beside the value |
    | which loadings a soft mode or an exchange lists | any nudge | the loading stands at the listing cut of 0.1 or 0.05, or the modes are degenerate |
    | a correlation, or none | any nudge | the pair sits at the accuracy of its columns |
    | a stage's stop word, `STAGE_SLOW_DESCENT`, Le Bail's stop word, `lebail_gap.n_cycles`, a moment test's `reached` | any nudge | they describe the search |
    | axial S/L and H/L from an equal start | any nudge | two mirror minima of one cost (`test_low_angle_asymmetry`) |
    | the Biso of two mirror oxygens, and so `worst_absorption_path` | any nudge | two mirror answers of one cost, 0.093 and 0.009 or the reverse |
    | `FLOOR_HIT` on LaB₆'s `gauss_size` | any nudge | a flat valley: 0 or 1.9e-4, at one cost |
    | `FLOOR_HIT` or `CONSTRAINT_ACTIVE` on X | a start nudged | X ≥ 0 is stated as a limit and as a row of the width's constraint; `at_bound` agrees |
    | `at_bound` of a phase scale | flat or noise-free data | the scale has nothing to be held by |
    | partners of an exchange, with loadings up to 22 | a moment angle on a symmetry-fixed direction | its column is near 0 and is scaled up from noise; Mike's area |
    | tick order of (h k l) and (k h l) in a child that is tetragonal but for its refined a and b | any nudge | the two positions differ, by the fit |
    | the order of a series' weakly determined size and strain steps | any nudge | the steps differ, by the fit |
    | the strain reading's r² (0 or 0.01, 0.0142 or 0.0154) | a specimen with no strain | the widths move by 8 % with the start |
    | a normal matrix's condition number near 1e16 | any nudge | singular either way |

  - *Not traced.* `broadest_hkl` was `None` or (6 3 4) on a parent-cell fit that cannot hold its strain. The
    line it crossed was not found. `test_joint_report`'s runaway cell gives other attributions at every nudge.
  - *Siblings left.* A child cell angle that nothing moves has a parameter row with an esd of 8e-20 or 7e-35, where
    `None` would be honest. The top three of `report/distortion.py`, `satellites._radius`, the magnetic report's sorts,
    layer 2's template sorts and `riding._nearest_parent` still pick by the last digit. No run showed those move.
  - *Settled by Claude after a blind check*, under Rule 1 and this WP's Q4. The check agreed on (a) to (e) and
    changed (f). (a) Equal rows keep the model's order, grouped before any cut to the first few. Printing fewer
    digits would not have ordered them. (b) An intensity under machine epsilon of the strongest is raised to that
    floor in Altomare's count, which moves `shells` too. Dropping such lines would have changed the lists the
    shells count. (c) The accuracy of a Jacobian column decides which correlations are equal, so there is
    no new number. (d) Gains are compared by their square root, grouped before `top_n`, then listed by path.
    (e) A GUI test's limit is a runaway guard. (f) An absorbed candidate has a gain of 0. The first version
    took off only what rounding could make, and the reading still came and went.
  - *Generality review* of the audit rows: all hold. It read each use of `FD_COLUMN_ERROR`, the new cut on a gain
    included, and the two rows the magnetic repairs read. It had the count of Pawley columns and five texts
    corrected.
  - *Gates* (Windows, Python 3.12, `[dev]`, no jax or torch): the touched files and those that read a count,
    a tick, an esd or an order, with the audit, docs, reference, manual, help, skill, suite-alarm and GUI-dist files and
    their slow rows, 2778 passed, 3 skipped, 5 xfailed. The audit text, one comment and the records were edited after, and
    the files that read them were run again. vitest 1424 passed, svelte-check clean. Vale and the CI lints pass, and
    `python -m tests.reader_output` is unchanged. No full suite was run. That run held the two magnetic repairs. After they were
    taken out and `main` with #2702 was merged in, 31 of the affected files gave 2147 passed, 7 skipped, and vitest 1425.

- **2026-12-27 (a constraint the fit had let go of, a ghostshift runner)** — `CONSTRAINT_ACTIVE` now speaks
  only of a constraint the answer sits on. No fitted value changes. Branch `constraint-active-false-c4aacd`.
  - *What showed it.* `test_the_step_a_fit_ends_on_says_what_the_fit_said_of_its_run` failed once on GitHub's
    Windows runner. The fit's W ended at 2.2e-4, 40 esd above its floor of 1e-8, and the finding said the data
    asked for no Gaussian width. Moving the starting scale by 1e-14 to 1e-10 gave it in 3 of 24 fits, with the
    same answer.
  - *Why.* The finding read the solver's count of steps held on a constraint. That count is of the search.
    A rejected trial counts, and so do a crossing the fit later left and a stage's first solve where a second
    replaced it. A trial onto W's own floor also counts where it rounds under the Γ_G² row beside it.
  - *Now* the solver records which blocks of rows the answer sits on the face of (`LMOutcome.blocks_on_face`),
    by the 1e-9 test `active_rows` already used. The finding needs both, a counted step and the face
    (`staged.pressed_blocks`). The 24 fits give it in none. Where one block holds the answer and another let
    go, the message lists the one that holds, with its own step count, and advises on that one alone.
  - *Measured* over the constraint tests' fits. Blocks that hold end within 1e-15 of their face, as a fraction
    of the block's largest slack or of 1. Those that let go end 1.2e-3 or more of it away for the strain cone,
    and 2.4e-5 deg² or more for the width floor. On `main`, a fit in nine of those tests was told that
    its strain coefficients sat on the edge, or that the data asked for no Gaussian width, when neither held.
  - *Sibling fixed.* A tied value's `BOUND_HIT` or `FLOOR_HIT` read the same count beside its distance test of
    0.01 esd. It reads the corrected record now. The tests of tied limits pass unchanged.
  - *Sibling left.* `n_degenerate_cell_probes` counts trials too, and its texts say so. The help and manual
    entries of `n_constraint_truncations` said a nonzero count placed the answer on a constraint, and now do not.
  - *Settled by Claude* under this WP's Q4 and Rule 4. A blind check picked the same on (1) to (3) and
    the tied value, though it had met the branch's docstrings for two of them. (1) The face, and not a
    positive multiplier: two rows that coincide share one load, and the solve can give it all to either.
    (2) The rounding allowance in `LinearInequality.crossed` stays. Widening it would change which steps are
    solved again, and the finding no longer depends on it. (3) The count stays a count of the search.
    (4) A block that let go is left out of the message. The first draft listed it with its count, and the
    check's reason against that was taken: it asks nothing of the reader, and it would still come and go
    with the start's last digit.
  - *Generality review:* tier 1 holds. `lm._ON_FACE`'s row now names this third use.
  - *The solver's path is untouched*: the new record is read off the returned point. Every solve of eight
    constraint test files, 803 of them, was compared with `main` on its answer, cost and evaluation count to the
    last bit. 801 match when the files share three workers. The other two are in `test_bounds_beside_rows.py`,
    whose 589 all match when it runs alone.
  - *Gates* (Windows, Python 3.12, `[dev]`, no jax or torch): solver, constraint, tie, history,
    joint, series, audit, docs, manual, help, skill, golden and compiled-kernel files with slow rows, 1273 passed,
    81 skipped, 1 xfailed. The golden arrays compare bit for bit only on macOS arm64, so those rows are among
    the skips. The message's last edit came after that run, and its files were run again. CI's lints pass, Vale
    at error level included, and `python -m tests.reader_output` is unchanged.

- **2026-12-25 (two refusals over tied limits, a ghostshift runner)** — The two points the next entry left
  open now say what to do. No fit that finished changes. Branch `trf-ties-1225`, on `tied-bound-1225`.
  - *What trf did.* Data with Zr and Ca alone, and Zn = 1 - Zr - Ca: noise put Zn at -0.014 to -0.050 in 4 of
    5 fits, and the write-back refused each. Fits whose answer is inside the limits agree with LM. The message
    named the row, the limit and the tie, and nothing of the solver. The earlier stages are kept, in the
    model and the history. A joint fit raises too, and a series drops the pattern.
  - *Now* it adds that trf cannot hold that limit and the default can. The sentence comes only for a row LM
    would hold: never for an edit, a tie with one free source or a formula.
  - *What a row with no room did.* A stage that frees Ca on a site full of Zr, with Zr fixed, was refused in
    one of three wordings, by solver and rounding, and most named no parameter. `min == max` does the same.
    One message now names the stage, the row, the limits and the fixed row it trades with.
  - *Where it asks.* `least_squares._refuse_no_room`, at the start of the solve, with the drivers' own test,
    so it adds no threshold. Two limits that meet no longer raise from `set_vary` when they round past each
    other (2 of 9 splits), which stopped a caller who would free the partner next.
  - *Settled by Claude, blind check agreed on both.* (1) Say it better. Refusing every such trf fit before
    work (WP-2302) would also refuse the ones that finish. Finishing with a warning, as the Stephens block
    does, needs a model that can hold the value, and a `Parameter` checks its bounds. scipy's TRF takes only
    a box, and a change of variables would move the numbers it is kept to reproduce. (2) Refuse by name.
    The alternative was to hold the row and record it. The likeliest way in is a forgotten partner, and a
    held row would hide that. Refusing before the first stage saves little, since earlier stages are kept.
    *Replaced the same day by WP-2156:* (1) now finishes with `PARAMETRIC_OUT_OF_RANGE`, whose suggestion says it.
  - *Differs from the check:* it would also refuse the one LM fit in nine that finishes because its two
    limits round 5.6e-17 apart. That fit is left alone.
  - *Open:* past 128 free columns the default solver takes a row with equal limits and finishes, and a tied one
    reads `at_bound=False` with an esd, though its limits set it. Shown by lowering the cut; no real fit seen.
    *Closed 2026-12-25:* the refusal by name now applies at every size. It is the answer the smaller fit
    already gave. Past the cut, a Pawley fit of a synthetic fluorapatite pattern with 235 columns quoted
    0.00011° for a zero shift whose limits were both 0, with `at_bound=True`. Settled by Claude under Rule 4,
    *A new API* (a value the call cannot honour raises, naming the argument and the fix); the blind check
    picked the same, over holding the row and over keeping it with no esd. A tied row whose two limits round
    5.6e-17 apart still passes at any size.
  - *Manual:* `parameter-table.md` said no solver holds a tie with several sources, stale since WP-1325.
  - *Gates* (Windows, Python 3.12, `[dev]`, no jax or torch): parameter, tie, solver, interval, joint and
    series files with slow rows, 1893 passed, 1 xfailed; 19 more files that fit under trf, jointly or in series,
    with slow rows, 842 passed, 8 skipped, 3 xfailed; tree-wide and docs files, fast rows, 2317 passed,
    1 skipped. CI's lints pass, Vale at error level included. `python -m tests.reader_output` is unchanged against `d98c07307f`.

- **2026-12-25 (a tied value a rounding past its limit, a ghostshift runner)** — A fit no longer dies on its
  own rounding where a tied parameter ends on its limit. Branch `tied-bound-1225`, on `small-defects-1225`.
  - *The point that showed it.* `profile_fraction`'s fourth point in the two-phase fit of the entry below now
    has a fraction, 0.0306, and the points beside it are the same to the last digit.
  - *An ordinary `fit()` hits it.* Three occupancies tied to fill one site, started full: of 35 cases, 5 lost
    the fit at the write-back, about one rounding past the tied one's floor (-5.6e-17 on 0), and 5 were
    refused at `tie()`. Of 12 joint cases 2 were lost. A two-phase fit with a size tied to two strains was
    lost too, though it started 0.05 inside. A tie with one source is lost where the source stops on the end
    of its window, for one coefficient in 17 (5 of 5 fits that got there). A series raised at its first
    pattern, from the declaration in its `constrain` hook.
  - *The declaration had it too.* `tie()` refused 40 of 199 splits of a full site, and a formula 20 of 99.
  - *Not reachable:* a size shared across wavelengths, since both patterns' limits bound the one column.
  - *Fix.* `params.vector.landed`. The table stores a value it computes from a tie on the limit it crossed,
    where the crossing is rounding. The write-back and its refusal are untouched, and so is the solver's
    arithmetic. A fit that finished before keeps its numbers: the other 25 of the 35 print the same values,
    flags and findings to the last digit. `tie()` and the joint table's two checks read the function too.
  - *Settled by Claude, blind check agreed:* rounding is `lm._ROW_ROUNDING`, 1e-12 of the summed sizes of the
    tie's terms, which the driver already counts as a row's rounding. The largest crossing in 48000
    synthetic problems was 1.2e-14 of it. The alternatives were a few machine epsilons, which misses that tail,
    and 1e-10, which would pass what the next item refuses. A polished step may cross by up to 1e-10 in
    principle, so a crossing between the two is still refused; none was seen.
  - *`at_bound` reads the same.* Starts that round either side of the limit give the same flag and finding.
  - *One warning goes with it.* `PARAMETRIC_OUT_OF_RANGE` no longer names a linear equation's or a formula's
    target that crossed its range by rounding, since that value now sits on the limit.
  - *Not rounding, answered in the entry above:* `solver="trf"` holds no limit of a tie with several sources. In that corner its answer
    ends 1e-11 to 0.7 past, and the fit is refused after the solve (64 of 72 with unit coefficients).
  - *Not rounding, answered in the entry above:* a stage that frees a parameter its ties leave no room raises before the solve, under
    both solvers ("cannot be reconciled", or scipy's "strictly less"). Example: Zr on a floor of 0.4 with Ca
    held at 0.6 and the site full.
  - *A limit on a formula's row still ends a profile's side on `"error"`.* The reach of a pin is a linear
    program, a formula is not linear, and following one needs a nonlinear solver.
  - *Gates* (Windows, Python 3.12, `[dev]`): params, ties, solver, interval and profile files with their slow
    rows, 891 passed; the goldens, both solvers' files, series, joint and the validation matrix with slow
    rows, 2685 passed, 312 skipped, 5 xfailed; tree-wide and docs files, fast rows, 3466 passed, 7 skipped.
    No golden moved, and `python -m tests.reader_output` is unchanged. CI's lints pass; Vale was not run,
    since no manual page changed. jax and torch are not installed here, so their rows are among the skips.

- **2026-12-25 (the interval of a parameter in a three-way tie, a ghostshift runner)** — Three occupancies
  tied to fill one site now each get both ends from `profile_interval`. Branch `small-defects-1225`.
  - *Two causes.* (1) A refit pinned one species and started the others where the last solve left them. With
    Zn = 1 − Zr − Ca at its floor of 0, raising Zr made Zn negative, and the model refused it. (2) Nothing
    knew that Zr's floor and Zn's floor also stop Ca at 0.9, so a probe above that was refused too.
  - *Fix.* `strategy/pinned_start.py`. A pin that would push a tied row past its bound also moves the free
    rows it shares the tie with, by the least number of esds that keeps every bound. The limit a tie leaves a
    parameter ends its side with `"bound"`. Any other pin starts as it did.
  - *Known answer.* Which species is tied is bookkeeping, and tying Ca already worked. The two agree on the
    far end: 0.1007772 both ways for Zr, on a floor of 0.1. Over 12 noise draws and both floors they differ by
    at most 8e-4 of the interval, and no side ends on an error.
  - *Sibling fixed.* `profile_fraction` pins a width the same way. In a two-phase fit with a width tied to two
    others, the point at 0.1° had an error and now has a fraction. *Read and left:* `compare_rivals` and the
    co-sited moment tests set a null or their own starts.
  - *Seen, not touched.* A solve that starts on a tied row's bound can end 5.6e-17 past it, and the write-back
    then refuses the answer (`writing … back to the model breaks its own bounds`). It cost one other point of
    that same `profile_fraction`, before and after. `tied_bound_inequalities` drops its margin for a start
    inside it, so an ordinary fit restarted from such an answer could raise the same way.
  - *Settled by Claude:* `"bound"` covers a limit set by a tie, with no new word in `IntervalStop`. The
    alternative was an error that says why. No threshold and no public name is added. A blind check agreed,
    provided the manual says what is not covered: a tie written with `expression=`. The same limit ends a
    side with `"bound"` when the tie is linear and with `"error"` when it is an expression (measured).
  - *Not run:* `generality-review`. No audit row changed, and the new module has no constant.

- **2026-12-24 (PR #2268 merged, by Mike, in PR #2615)** — A phase the data cannot see now gets one
  warning, and a width that a constraint holds is named. #2268 was the last of the four follow-ups
  #2268-#2271. #2269 merged on 2026-12-23 as `0e08d0b3d`.
  - *What a reader sees.* `PHASE_UNCONSTRAINED` says itself that the scale ended on its floor or that
    the cell ran away (Q3). `CONSTRAINT_ACTIVE` names U, V and W where the instrument's Gaussian width
    reaches zero, and their rows read `at_bound=True` (Q4). A default cell window that stopped the fit
    is reported (Q13).
  - *What it met in the merge.* Two tests looked for `FLOOR_HIT` or `CELL_RUNAWAY` as its own finding:
    #2606's hidden-phase test and the triclinic Le Bail test of `tests/test_cell_runaway_safety.py`.
    Both now read it inside `PHASE_UNCONSTRAINED`. A drawn step of the history gives `at_bound=None` on
    the free widths, since only the solver knows which rows held the answer (WP-1990).
  - *Gates.* PR #2615 lists them, slow rows included.
  - *Next.* (1) Issue #2507: solve the bounds' and the rows' multipliers together, as § Inherited
    settles it. (2) Mike's answer on #1075, or its move to a WP of its own. Then this WP can close.

- **2026-12-23 (the rigid-body warning becomes numbers)** — `check_rigid_bodies` no longer warns that
  the data reject a body. It returns the numbers the warning was built from, and the manual says how
  to read them. Built on PR #2523, on the branch `wp2018-rigid-body-misfit-field`. *2026-12-24:*
  merged in PR #2592.
  - *Removed.* `RIGID_BODY_MISFIT`, `MISFIT_ALPHA`, `MISFIT_BIC`, the keywords `alpha` and
    `bic_threshold`, and `BodyMisfitRow.fires`, whose `True` was the same verdict. *Grounds:* the
    2026-11-16 trigger in `docs/rulings.md`, which says a demotion to a field is not brought.
  - *Nothing was in the message alone*, so no field is added. `f_statistic` and `p_value` are now
    `None` where Hamilton's test has no degree of freedom. They were 0 and 1, and a p-value of 1
    reads as a body the data accept.
  - *The tests keep the bars*, p < 1e-3 and ΔBIC > 10, as their own (`tests/test_body_misfit.py`,
    `rejected`). The deposited acridine body must now also have a negative ΔBIC.
  - *Judge* (`generality-review`): the four removed rows hold. Its corrections to the manual's text
    are in. It notes that the field has no `rietx.help` entry. None is added, since
    `FreedComparison` and `SplitSiteTest`, the sibling comparisons, have none either.
  - *Checked blind on 2026-12-23*, and the check agreed with the call. It named two gaps, closed
    the same day. (1) `alpha` and `bic_threshold` are refused before any refit, naming `p_value` and
    `delta_bic` (`_nearmiss.refuse_retired`). `row.fires` raises Python's own `AttributeError`: the
    package has no form for a removed attribute. (2) `report.delta_bic` returns `None` where either
    χ² is not positive. It returned 0, which reads as no preference.
  - *The other callers of `delta_bic`.* `compare_freed`, `suggest`, the distortion block test, the
    magnetic trials and the subgroup audit pass the `None` to their fields. The readers of those
    fields take the branch they took at 0, with one exception: the distortion test's reduced-child
    retest took a block at 0 and leaves an undefined one alone. The peak fitter publishes no ΔBIC and still keeps no
    component on an undefined one. `ExtinctionCandidate.delta_bic` stays a number. The ranking and
    the GUI's table sort on it, its 0.0 is documented as the unfitted state beside `screened`, and
    a class reaches a χ² of 0 only by fitting a measured pattern exactly.
- **2026-12-23** — A second reader checked the five calls of PR #2523 without seeing the picks, and
  picked the same on all five. The first check had seen them. The code is unchanged.
  - *Blind check* (`decision-check`, on a checkout without the change). (1) A second count beside
    `n_added`: clear. (2) Held parameters are charged and held moment components are not: a lean.
    (3) The rigid-body check's Hamilton test takes the same count, in its denominator too: a lean.
    (4) A pair that differs only in what was held raises: clear. (5) C35 is independent: clear, for
    the refined parameters.
  - *Where it corrects the entry below.* The moment exception does not follow from Mike's ruling
    alone. #2273 charges a moment direction a stage held and leaves out only what the powder cannot
    see. So moments stay as they are on `main` until he answers. C35 does not cover how the
    intensity divides between reflections at one d-spacing, which keeps the ratio it starts with.
  - *Routed by the check.* Call (3) lets the warning `RIGID_BODY_MISFIT` fire where it could not
    before, and Yue holds warnings that fire on a tuned threshold (`docs/rulings.md`, 2026-11-16).
    The counter-reading: no threshold moves, no suite case fires, and only a caller who asks for
    the check meets it. The shift lead decides whether it goes to him before the merge.
    *Yue ruled on 2026-12-23 that it goes in as built:* § Inherited has the call.
  - *Synced with main in a stack's merge commit.* `report-thresholds` lands as 1.24. The held-azimuth
    test leaves the moment of its nuclear start undecided (`vary=None`), since a row set to refine must
    now be freed by some stage (WP-2341).
- **2026-12-22 (held columns, and the last pair)** — `compare_freed` and the rigid-body check now
  charge a parameter the fuller model states even where the fit held it because the data could
  not move it. Before, holding a parameter made a model look cheaper by one ln N_eff. The last
  unmeasured pair (C35) and the ramp halves of C3 and C18 are measured too, so every live pair
  now has a verdict. PR #2523, by a ghostshift runner.
  - *Done.* `FreedComparison.n_charged` and `BodyMisfitRow.n_charged` sit beside `n_added`, which
    stays the solver's count. ΔBIC, its raw-N twin and the rigid-body check's Hamilton test
    charge `n_charged`. A held new column is listed in `freed` with no t-ratio and a reason. A
    pair whose every new column was held gets a ΔBIC where it used to raise. A pair whose
    restricted fit held a parameter the fuller one never freed is refused, since neither model
    contains the other. A held moment component is still not charged (below).
    `report-thresholds` is 1.18.
  - *Measured, on eight standards* (SRM 660c, corundum, zincite, fluorite, brucite, FAP, NAC,
    capillary LaB₆; main `4b132fb21` against the branch). `suggest`'s lists are identical: none
    appears, vanishes or reorders. All 28 `compare_freed` calls, one per suggestion, give the same
    ΔBIC. One verified suggestion changes: SRM 660c's strain width, whose fuller fit held the new
    column, had no ΔBIC and now reads −4.90. It was rejected before and still is.
  - *Measured, over 16 test files* (165 `compare_freed` calls, 11 rigid-body checks): the count
    differs in this PR's own new tests alone.
  - *Measured, the ramp* (§ Measured, C3, C18 and C35). With a phase the sample lacks added, the
    stage-start hold is load-bearing along a chain. Without it the phase escapes the collapse in
    7 of 17 frames, its cell walks to 6.50 Å, and CuO's scale, a real phase's, rises by up
    to 82 % (10.7 plain esd).
  - *Left for Mike* (#1075, asked there, unanswered): the distortion block test
    (`report/distortion.py`). The same change would not carry over directly. `_test_one`'s
    restricted refit frees only what the full fit left free, so the full fit's unrelated held
    columns would be charged to the block. The block test reads `n_added`, so nothing in it
    moved here.
  - *Settled by Claude* (a `decision-check` agent read the evidence, though the tree
    already showed the picks; it differed on one part). (1) A new field beside `n_added`,
    since redefining `n_added` would have moved Mike's block test. (2) Every held column is
    charged, structurally flat ones included, as the manual already says of a dead freed column.
    The exception is a held moment component, uncharged as on `main`. My first version
    charged it. The check and the code review both found that this contradicts Mike's amended
    ruling, under which an amplitude the powder cannot see is not charged. The cost: the moment
    of a phase too weak to see is not charged either, where `solve_magnetic` charges it. That is
    for Mike, with the distortion question. (3) Hamilton's q takes the same count, and its
    denominator counts what the body arm held (the checker's catch), so the rigid-body warning
    can fire where it did not. No suite case does.
    (4) A pair that differs only in what was held raises "nothing added". (5) C35 is independent,
    on the measurement.
  - *Merging.* `git merge-tree` finds no conflict with #2464, #2492, #2268 or #2269. #2464 edits
    other hunks of `layer2.py` and `body_misfit.py`.
  - *Gates.* Windows, `[dev]` venv. Fast selection on `720c91d98`, before the merge of `main`: 19605
    passed, 618 skipped, 31 xfailed, 1 failed. This PR caused the failure: a sentence it added
    put `reference/parameter-table.md` 93 characters over its size cap. The sentence is
    shortened. On the merged tree `ec3389e59`, seven files (the manual, the docs, the audit
    table and the changed code's tests) gave 335 passed, 1 skipped, and `ruff`, `audit_delta`
    and `reader_output` were clean. The whole fast selection was not repeated there. The 16
    files above, slow rows included, gave 686 passed, 4 skipped, 1 xfailed, 1 failed on
    `a19c7e519`, before the review fixes. That failure, a restart row of
    `test_distortion_block_machinery.py`, is on `main` on Windows too (WP-2385). The full suite
    was not run. Branch nightly: left to the shift lead, after the sync.
  - *Next.* #2268 and #2269. With them merged, and the distortion question answered or moved to
    its own WP, this WP can close.
- **2026-12-22 (PR #2271 merged, docs only)** — A fit no longer calls a moment's azimuth fixed
  by symmetry where the powder average simply cannot see it. The Q6 half of group (6) is on
  `main` (`bc30dd5f6`, reviewed at `0df0c55ac`, all seven earlier findings fixed).
  - *Ran on the merged tree `dfa15b62f`.* CI green. The slow tests of 31 files covering
    magnetism, distortion modes and joint fits, on Windows: exit 0. `ruff`, `audit_delta` (0 new
    at `unaudited`) and `reader_output` clean.
  - *Follow-ups, on the PR for Mike:* `reference/magnetic.md` still says a passing angle "is named
    by `MOMENT_ANGLE_STATIONARY`"; a second free column on a fired angle, and an untied angle that
    also moves another site, stay as they are.
  - *#2312 is not merged.* Its review (2026-12-22) found that `magnetic_width_rungs` reads
    `free_paths`, so a width driven by a variable counts as held, and that `freed_between` misses a
    path refined, fixed and freed again. It takes #2271 and #2495 first.
- **2026-12-22 (later)** (Yue's answers, docs only) — Yue approved three of Mike's PRs ("go on
  all"): #2269's audit row for the moved Stephens start, dated 2026-12-22; #2271's stored field
  `MomentAngleTest.flat_rotation`; and #2312's removal of `MAGNETIC_WIDTH_MOVED_MOMENT` and
  `STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT`, both shipped in 1.14.0. The approvals cover those
  choices, and each PR still takes its review and gate. The question whether the distortion-mode
  block test charges ΔBIC for held columns (Q14's third path) was posted to Mike on #1075 the
  same day.
- **2026-12-22** (decision funnel, PR #2468, a ghostshift runner, docs only) — Where a caller's impossible
  anisotropic-strain start is moved to is settled as PR #2269 builds it: the stage's own
  `strain_seed`, and `STRAIN_SEED_PPM` (1000 ppm) where the stage names none. The PR still waits
  on Yue's dated approval of its audit row.
  - **Settled by Claude under DESIGN-RULES Rule 5 *Convention***: the same seed already serves a
    block that starts at zero. A blind `decision-check` agent picked the same, a clear call.
    What decides it: an isotropic magnitude can be close to nothing (brucite's fitted isotropic
    strain is 0.35 ppm, `_audit.py`), and there the width's square root has unbounded slope. Alternatives: that
    magnitude; the nearest allowed point and a refusal, both excluded by the 2026-11-17 ruling.
  - *Not settled here:* the row `StageResult.strain_start_moved` is a tier-3 action, so
    `CONTRIBUTING.md` § A heuristic needs its tier keeps its date for Yue. The 2026-11-17 ruling
    covers the move and names no magnitude.
  - *For #2269 before it merges.* The row's grounds call it the ruling of exactly this action;
    they should say that Claude settled the magnitude. The `STRAIN_SEED_PPM` row and comment
    describe an all-zero block only, and should name this second use. The brucite result (0 of 43
    reflections at a negative variance, 19 before) used the plan's 800 ppm stage seed; the
    1000 ppm fallback is tested on a synthetic case alone.

- **2026-12-22** — #2270 (Q8, the profile interval's refits), approved by Yue, lands in the
  stack on PR #2410.

- **2026-12-22** — The nightly's one failing slow test is repaired, and the reason it differed
  between machines is known. On one corundum pattern the Pitschke surface-roughness correction
  has two answers. A fit that starts with the correction switched off reaches one or the other
  by rounding error alone, so the Mac and the Linux machine disagreed without either being
  wrong. The start rietx ships always reached the same answer, so no user's default fit is
  affected by this. The cause is a solver step that moves a parameter the data say nothing
  about, and that now has a work package of its own. A ghostshift runner's repair, PR #2459.
  - *Done.* `test_the_pitschke_seed_does_not_change_the_answer` keeps FAP, LaB₆, fluorite and
    zincite at the 0.1 plain esd bar. Corundum's strict xfail is replaced by
    `test_the_pitschke_start_picks_between_two_answers_on_corundum`. It asserts that the
    shipped start reaches the off answer, that τ started at 0.3 reaches the ceiling answer,
    that the two differ by more than the bar, and that c started at 0 reaches one of the two.
    The test count is unchanged: one xfail became one pass. Nothing in `src/` changed.
  - *Mechanism.* At c = 0 the model does not depend on τ, so τ's column is exactly zero, and
    c's gradient holds c on its floor. The step solve (`optimize/lm.py::_solve_step`) has a
    second nearly singular direction on corundum, whose eigenvalue (about 2e-12 of the largest)
    sits at the solver's cut. When rounding keeps it, its eigenvector carries about 1e-6 of τ,
    and dividing by the small eigenvalue moved τ by 0.25 in one captured step. When rounding
    cuts it, τ moves by 1e-15. From τ = 0.3, c's gradient points off the floor.
  - *Measured* (macOS arm64, `[dev]`, 1.15.0.dev0, kernel wheel in). The starting w times
    1 + k·1e-14, 73 distinct |k| ≤ 400: the start at 0 reached the ceiling 37 times and off 36
    times. The shipped start reached off every time. The two seeded answers are 0.806-0.816
    plain esd apart over 15 values of k on each of the compiled and numpy paths, and the new
    test's assertions passed at all 30. With zero columns taken out of the step solve, 15 of 15
    starts at 0 reached off. The other four families passed at 11 values of k, and LaB₆ and
    zincite at 80 more draws. With the ceiling arm's τ started at 0.05 the new test fails, as
    it should. `pytest tests/test_seed_invariance.py -k pitschke`: 5 passed.
  - *Zincite.* From τ = 0.3 it reaches c 2.10, τ 0.177, scale ×2.1, Biso(O) 0.56 and χ² 4.7 %
    lower. That is the landing WP-2002 recorded from c = 0 and this WP could not reproduce. That
    the same mechanism produced it then is an inference.
  - *Not known.* No Linux run printed its parameters. That Linux reached the off answer is
    inferred from its pass, and the gap between the answers is unmeasured there. The next
    nightly's full job is the first Linux run of the new test, because PR CI skips slow tests.
  - *Settled by Claude*, the `decision-check` agent agreeing blind on both. (1) A positive test
    of the two answers, under the task's bar and `tests/CLAUDE.md` § Budgets in tests.
    Alternatives: `strict=False`, which can never fail; a strict xfail on the τ = 0.3 start,
    which hides which assertion failed; the solver fix, out of this repair's scope. (2) The
    solver defect is filed as WP-2412, not fixed here, since its reach on converged fits is
    unmeasured. WP-1955 is no home: its last task is in PR #2397.
  - *Review*: `/code-review high --fix` found nothing. No CLAUDE.md, audit row or skill changed.
    `ROUGHNESS_SEED`'s comment and its two `_audit` rows still quote WP-2002's zincite landing
    from c = 0. They are dated evidence under an approved row, so they stand, and WP-2412
    carries the note.
  - *Next.* (1) Read the new test in the next nightly. (2) WP-2412. (3) The four follow-up PRs
    #2268-#2271, as the entry below lists them.

- **2026-12-20 (later)** — Three of Mike's PRs merged on 2026-12-20, after this shift's
  reviews and one full-suite gate on the five PRs merged together that day (these three, #2248
  and #2223). Two are #1576's follow-ups and build three of the owed changes the 2026-12-09
  entry groups. The third carries tests for the WP index. Post-merge bookkeeping by a
  ghostshift runner, close-only PR #2440.
  - **#2264, merged as `b6db23ca5`.** Groups (4) and (5). Group (5): `cos2_alpha` clamps
    cos²α to [0, 1]. On an on-axis reflection the ratio rounded to 1 + 2.2e-16, and at
    `MARCH_R_MIN` (1e-6) `main` returned NaN March-Dollase factors. `MARCH_R_MIN`'s
    docstring and audit evidence now say that the floor's finiteness rests on the clamp (Q18).
    The floor stays at 1e-6, since no test after the clamp showed a need. Group (4):
    `fraction_profile.py`'s docstring is rewritten to C1's measurement (Q1). `rietx.help`'s
    `SCALE_B_INSEPARABLE` entry and the Theory tab's esds page carry the µR sentence (Q5).
    `help.py` says the blank's scale depends on the Chebyshev order beside it (Q21).
    `tests/test_seed_invariance.py` gains the Pitschke row, slow-marked (Q11). It asserts
    start-invariance on four lab patterns and xfails CPD corundum strictly. The corundum
    re-measure on that test's protocol is 0.79 plain esd in Al Biso, against the 0.83 in
    § Measured, and the test quotes both. *Review*: two rounds (pullrequestreview-6427886038
    at `38a8fddca`; round 2 at `93716d2df`, a one-string change). The clamp moves a value only
    where the ratio left [0, 1] by rounding. cos²α's derivative with respect to the cell is
    zero at both ends, so no Jacobian column moves. `tests.reader_output` is unchanged.
  - **#2273, merged as `c371c4774`.** The ΔBIC half of group (6) (Q14, pair C22), under
    Mike's ruling of 2026-11-18, amended 2026-12-15. `solve_magnetic`'s ΔBIC now charges the
    rank of the moment rows a trial leaves free, taken jointly over its magnetic sites and
    read on the trial's statement before the fit. So a direction a stage holds is still
    charged. Amplitudes the powder intensity cannot see are not. The solve table gains a `k`
    column. Two audit rows are added at tier 3, dated by Mike: `isotropy.AMPLITUDE_RANK_FLOOR`
    (1e-7) and `strategy.magnetic.SOLVE_RANK_MARGIN_DECADES` (2). On the PR's eight magnetic
    patterns every fit is bit-identical, and ΔBIC moves by exactly the change in k times
    ln N_eff. No verdict, winner or listing order moves (release note
    `fu1576q14.numbers-that-move.md`). *Review*: two rounds (pullrequestreview-6427903557 at
    `178231e2c`; round 2 at `82523d7df`, no findings).
  - **#2372, merged as `f8f2a220e`.** Tests only, and it names no WP. It is recorded here
    because the 2026-12-20 entry below tracked it with #2264. The hook fix it tests landed
    first, in WP-2385's `8051ae8ae`. `tests/test_workflow_hooks.py` gains
    `test_a_crlf_index_is_stale_and_rerunning_writes_lf`. `test_the_wp_index_is_the_generators_output`
    now compares bytes, so a CRLF `docs/wp/README.md` fails it. *Review*: one round, at
    `434901e74`.
  - *Gate* (the five PRs stacked as `225853c66` on main `e2dbf130e`; macOS arm64, `[dev]`
    venv). Lint clean. Fast selection: 19110 passed, 589 skipped, 31 xfailed. Slow selection:
    1036 passed, 34 skipped, 19 xfailed, 1 xpassed. This entry's PR ran only the docs checks.
  - *Next.* (1) Review and merge #2268 (Q3, Q4, Q13), #2269 (Q7a, Q7b), #2270 (Q8) and #2271
    (Q6). #2268, #2269 and #2270 change what a reader receives, so each carries
    `python -m tests.reader_output`'s before and after. (2) The follow-up the 2026-12-20 entry
    below settled under Rule 5: carry #2273's held-column charge into `compare_freed`
    (`report/layer2.py:320`) and `rigid_body_misfit` (`report/body_misfit.py:550-551`), and ask
    Mike about the distortion block test. No PR for it was open on 2026-12-20. (3) The series
    harness for C35 and the ramp halves of C3 and C18.

- **2026-12-20** — the decision funnel on the follow-up PRs' open calls (a ghostshift runner,
  docs only, PR #2432). Each premise was re-checked on main `2bf9decda`; a blind
  `decision-check` agent read the evidence without the author's pick.
  *Settled.* (1) **#2270's moved number** (Q8): the profile interval's upper end moves from
  2.10 to 2.56 esd above the value on the two-basin trace fixture, because a refit no longer
  adds a hold the fit did not make. *Settled by Claude under the profile likelihood's
  definition (a profile is taken over one model; Venzon & Moolgavkar 1988) and Yue's 2026-10-23
  ruling that physics precedes existing workflows*; the checker agreed, a clear call. The
  docstring at `strategy/parameter_interval.py:37-38` already promised that a refit keeps the
  fit's own free set. Alternatives: keep main's refits; hold the PR for a ruling on the number.
  Merging still needs Yue's word in the session, since auto mode will not merge a moved number.
  (2) **#2273's follow-up scope** (Q14): a follow-up carries the held-column ΔBIC charge into
  `compare_freed` (`report/layer2.py:320`) and the rigid-body misfit test
  (`report/body_misfit.py:550-551`), and asks Mike about the distortion block test
  (`report/distortion.py`, his under #1075). *Settled by Claude under DESIGN-RULES Rule 5,
  Convention* ("a convention found wrong is changed everywhere in one change"); the checker
  agreed, a lean. It added one point, adopted: the proposed count of affected calls reports
  which numbers move and does not decide whether the fix lands, since how often a case occurs
  cannot decide a fix. The follow-up shifts `rigid_body_misfit`'s pass against `MISFIT_BIC`, so
  its author checks it against the 2026-11-16 trigger on thresholded verdicts. Alternatives: a
  docstring saying why a hold may lower k there; nothing.
  *Sent to Yue* (briefs held with the shift's batch): #2269's dated approval of
  `StageResult.strain_start_moved`; #2271's stored field `MomentAngleTest.flat_rotation` and
  its split of the manual's API page (page layout, his visual trigger); and
  `MAX_HKL_GRID_POINTS`. The last was proposed as settled (the judge's `holds` stands as the
  approval); the checker found two facts against that, so it goes to him: the propagation-vector
  satellite code reads the constant too (`crystallography/satellites.py:95,306,354`), and of the
  two caps its row calls its siblings, one has a caller override and the other reports the
  search incomplete rather than refusing. Whether a refusal is an "automatic action" under
  CONTRIBUTING.md § A heuristic needs its tier is a reading of his rule.
  Next: the follow-ups' merges, each with its handover entry here (#2264 and #2372 still owe a
  slow-suite run on current main).

- **2026-12-12** — Mike's PR #1576 merged on 2026-12-12 as `4bf3bc1d4`. The measurements of 21 of the 22 live pairs are now on `main`, with their scripts, their raw output and § Verdicts. The 2026-12-09 entry and the four 2026-11-16 entries below record what the PR landed, and nothing is added to them here. The WP stays open. Task 3 waits on C35 and on the CuCr₂O₄ ramp halves of C3 and C18, which need a series harness for WP-2003's family B. Task 4's table is written, but none of the owed changes in § Verdicts is built, and no PR for one was open on 2026-12-12. Post-merge bookkeeping by a ghostshift runner, PR #2193. Next: (1) the six follow-up PRs the 2026-12-09 entry groups, off `main` now that #1576 has merged; (2) the series harness.

- **2026-12-09** — The 21 questions this WP asked on 2026-11-16 were all answered between 2026-11-16 and 2026-11-18, and this entry records the answers, so that the next session does not ask them again (the maintainer's round 1 on PR #1576, 2026-12-09, at `cd6b317b1`). The answers came in three notes on the PR: the maintainer's decisions walk of 2026-11-16 (posted 2026-11-17), the maintainer's answers of 2026-11-17, and Mike's rulings of 2026-11-18 on the two magnetic-path questions under #1075. "Ruled" is the maintainer's word, or Mike's on the magnetic path; "settled" is Claude's call, with its grounds, and the maintainer may reverse it. Five questions carry a ruling (Q3, Q6, Q14 wholly; Q7 and Q20 in one part each) and the other answers are settlements: 16 questions wholly, and Q7a and Q20a.

  *Ruled.* Q3 (the maintainer, 2026-11-17): `PHASE_UNCONSTRAINED` absorbs the second code for the same phase (`CELL_RUNAWAY` or `FLOOR_HIT`), so one cause gives one finding. Q7b (the maintainer, 2026-11-17): a caller's Stephens start outside the cone, under the default LM solver, moves onto the isotropic ray, and the move is recorded; an outside start had silently left 19 of 43 brucite reflections at negative variance. Q20b (the maintainer, 2026-11-16): #725 is closed (2026-11-04), so `seed=False` stays the default, and the "under a broad hump, hold SNIP" recipe is withdrawn everywhere, the recipe becoming a co-refined background; #1630 carried it out (merged 2026-11-17). Q6 (Mike, 2026-11-18, #1075): C7 is *ordered*, since the stationary-angle verdict is valid only once the flat-moment hold and the turn have acted (reordered on the #599 fixture, the verdict is wrong both ways). The hold's precedence is not the design, because four caller plans run the test with the hold and the turn unable to act (a plan leaving the azimuth out, `Refinement.hold` on it, `Stage(turn_off=…)` on it, a named variable tied to either angle; with joint or series fits under them, five paths). So the test carries a guard of its own: it fires when the hold's flat-rotation axis (`_flat_rotation_axis`) moves the direction and lies in the span of the site's free angle tangents (overlap 1 to roundoff, read through `column_reach`); on a firing the column stays out of the covariance and the intervals are kept, the symmetry-fixed claim is not made, and a warning names the site, the axis, ψ, the overlap, the Δχ² and the caller action, saying the interval is conditional on it. `_flat_moment_scan` reads `column_reach` instead of matching names. The row's datasets become the #599 fixture (rh, rh111 and their Poisson twins) and simulated NiO on R-3m:R (k = (½ ½ ½), BNS 2.7) as a second flat-rotation family, with Cr₂WO₆, LaMnO₃ and Co₃O₄ as negatives. Q14 (Mike, 2026-11-18, #1075): C22 is *independent*, on the two-site Pnma fixture, which replaces Cr₂WO₆ (one site). ΔBIC charges the class's moment dimension, the sum over its independent magnetic sites of `determinable_amplitudes`, fixed before any fit: held directions, floored moduli, pole azimuths, released sites and stationary-kept angles are charged; directions the group locks, chart gauges, rows the caller holds and powder-invariant combinations are not. On the 8 fixtures no winner, verdict or margin changes. Whether `compare_freed`, `body_misfit` and the distortion block test follow the same count is the maintainer's (D1), raised on the implementing PR.

  *Settled by Claude (2026-11-16), with the grounds the note gave.* Q1: C1 independent, on the measurement (range, excess and admissible flags identical with and without the hold); `fraction_profile.py`'s docstring (lines 14-23) is rewritten to it. Q2: C3 independent, under the written rule that held paths leave the result (WP-1999), so the held cell with no esd is the hold's designed output; the ramp half stays owed on WP-2003's series harness, with no harness built for it alone. Q4: both fixes for C14, under CLAUDE.md § Guards (every guard carries its paths in `where`), WP-1929 (where the driver's active set is exact, it is the answer) and WP-1076 (a field must not read "not at a bound" about rows nothing checked): `CONSTRAINT_ACTIVE` names U, V, W and X in `where`, and `bound_findings` takes LM's active constraint rows as it takes box bounds. Q5: C4 independent; the fact that an undeclared µR lands on a one-reflection phase's fraction (6.0 %) goes in `rietx.help`'s `SCALE_B_INSEPARABLE` entry and the manual and stays out of the message, under the maintainer's 2026-11-04 ruling that findability is documentation. Q7a: C12 a clash, on the measurement (the advice reproduces the failure); `STEPHENS_STRAIN_NOT_POSITIVE`'s suggestion stops sending an LM fit into the unconstrained path. Q8: C2 a clash, under the method (a profile likelihood is over one model) and the measurement (the upper end 0.56 esd early, on a step the hold made); the interval's refits hold only what the fit held, with no stage-start hold and no collapse inside the walk. Q9: C19 does not meet on this dataset, and is closed, because the closing stage repartitions at the answer in every arm and the maintainer's 2026-11-05 ruling makes Pawley the direction. Q10: C18 independent; the zircon with no closing stage (free, scale 1.8 plain esd, no `PHASE_UNCONSTRAINED`) goes into C18's row, since that case needs `closing_window_tol=None`, a caller's opt-out. Q11: C20 ordered, under the mechanical ground's stated failing case; a Pitschke row goes in `tests/test_seed_invariance.py`, asserting invariance on four patterns and naming CPD corundum as the failing case. Q12: C21 independent, and the idle partner's 2.3× esd inflation is the designed marginal reading (WP-1929: a row on its bound stays in the matrix). Q13: C3a independent; both reports are bugs for their owners, under WP-1342's "all, never any": `PHASE_UNCONSTRAINED` leaves out a column whose reach includes a seen phase, and `check_guards` reads the bounds the solver used. Q15: C25 independent, reconciled by design; the cap stays a stage-granularity backstop, under frozen-per-stage discreteness and the measurement (it never armed on real data). Q16: C26 independent, on the 0.1 plain-esd bar WP-2017 already uses (measured 0.0061). Q17: C27 dissolved by WP-1952 (`sig()` returns the stored σ bit for bit); its row is rewritten to the current σ rules. Q18: C29 independent; `cos2_alpha` is clamped to [0, 1] and the floor's docstring corrected, under WP-1938 (a bound must be a value where the model and its columns are defined; 3 of 11 on-axis factors are NaN at the floor); `MARCH_R_MIN` rises only if a test after the clamp shows a need. Q19: C33 independent, and closed, on the measurement (2e-11). Q20a: C36 ordered by design, since the partition reads the background the stage starts from (WP-1542). Q21: C37 independent for the specimen (at most 0.44 esd from 3 terms up); one `help.py` sentence says the blank's scale depends on the polynomial order beside it (0.841 at 3 terms, 0.693 at 6), under `help.py` as the one authority for what a name is.

  *The table.* § Verdicts (new) gives each of the 22 live pairs its reading. Independent: C1, C3, C3a, C4, C18, C21, C22, C25 (reconciled by design), C26, C29, C33 and C37 (for the specimen). Ordered: C7, C20 and C36 (by design). Clash: C2 and C12. Does not meet on its dataset, closed: C19. Dissolved by WP-1952: C27. No reading stated: C10 and C14, whose answers (Q3, Q4) settle what the reader is told, not the pair. Not measured: C35. C18's row carries the zircon line (Q10) and C27's re-derivation row is rewritten to the σ rules of bc77a934e (Q17); both are done in this PR. § Questions keeps each question with its answer under it, and § Datasets keeps the rows chosen before running (Mike's rulings replace C7's and C22's, as § Verdicts says). Task 4 stays open until C35 has a row.

  *Owed, where it lives.* No owed change is in this PR or on `main`. Read on `main` at 403444d17: `CONSTRAINT_ACTIVE` has no `where`, `SCALE_B_INSEPARABLE`'s help has no µR sentence, `fraction_profile.py:14-23` still tells the pre-WP-1523 story, `test_seed_invariance.py` asserts no Pitschke row, `cos2_alpha` has no clamp, `STEPHENS_STRAIN_NOT_POSITIVE` still advises an LM refit, `parameter_interval.py`'s refits may still hold more than the fit, ΔBIC still counts free moment rows, and nothing absorbs a second code on the same phase; Q13's two were not traced. No open or merged PR carries any of them. They are ours, as follow-up PRs off `main` once this PR merges, grouped by what they touch. (1) *Absent-phase and bound reports*: Q3 (`PHASE_UNCONSTRAINED` absorbs `CELL_RUNAWAY` and `FLOOR_HIT` on the same phase), Q4 (`CONSTRAINT_ACTIVE`'s `where`; `bound_findings` taking LM's active constraint rows) and Q13 (the two reports). (2) *The Stephens start*: Q7a (the suggestion) and Q7b (the start moved onto the isotropic ray, recorded). (3) *The profile interval*: Q8. (4) *Text and one test*: Q1 (the docstring; WP-2018 cannot close before C35 has its harness, so the docstring does not wait for the closing commit), Q5 (the µR sentence in `help.py` and the manual), Q11 (the Pitschke row in `test_seed_invariance.py`) and Q21 (the `help.py` sentence on the blank's scale). (5) *The March-Dollase floor*: Q18 (the clamp and the docstring). (6) *The magnetic path, under #1075*: Q6's guard with the `_flat_moment_scan` fix and its pins, carrying the ruling's three MEASURE lines; and Q14's ΔBIC charge, which raises D1 with the maintainer. Q4, Q7a, Q7b, Q8, Q3 and Q13 change what a reader receives (a `where`, a suggestion, a recorded move, an interval's ends, which codes fire), so each of those PRs carries `python -m tests.reader_output`'s before and after for the maintainer. The ramp halves of C3 and C18 and C35 itself wait on WP-2003's series harness. None is one we would rather not carry.

  *Done* (PR #1576, docs only): § Verdicts; an answer under each question in § Questions; C27's re-derivation row; the Status line; `stephens_start.py`'s import block sorted, since `ruff check docs/wp/2018-measure` had started to flag it (no line of the script's logic changed). *Tests*: CI's `docs` job at `01519191f` (`test_docs_consistency`, `test_closed_wp_writes` and the other planning tests; Linux): 319 passed, 1 skipped; on macOS arm64, `python3 .claude/hooks/wp_index.py --check` exit 0 and `ruff check src tests examples docs/wp/2018-measure` clean. No file under `src/` or `tests/` changed. Next: (1) the six follow-up PRs above, after this PR merges; (2) a series harness for WP-2003's family B, which C35 and the ramp halves of C3 and C18 wait on.

- **2026-11-16 (fourth round)** — Nine more pairs of the clash table are measured, so 21 of the 22 live pairs now have numbers; the last, C35, needs a harness that fits a series of patterns, which the tree does not have. On the datasets chosen for them, none of the nine changes an answer a caller reads in a way the code does not intend, but four of them found something worth a ruling. When a support window does bind (forced in a positive arm), nothing reports it, because (read, not traced) the bound test recomputes the window around the answer (C3a). The magnetic solver's ranking does not charge a moment direction the flat-moment hold froze, so a held class pays fewer parameters (C22). The March-Dollase texture factor is NaN at its own floor for the reflections on the texture axis whose cos²α rounds above 1 (3 of 11 on the fixture), so the floor is not, as its docstring says, a place the model is defined (C29). And a measured blank's refined scale moves 7.7 esd with the order of the polynomial beside it, with no code firing, while the specimen does not follow (C37). Nine questions for the maintainer, (13)-(21), join the twelve already waiting; nothing was fixed. *Done* (PR #1576, docs and measurement scripts only): § Measured gains C3a, C22, C25, C26, C27, C29, C33, C36, C37 and a line on C35; scripts `tied_window.py`, `release_hold.py`, `joint_size_cap.py`, `blank_sigma_scale.py`, `zero_sigma.py`, `march_minor.py`, `frozen_positions.py`, `lebail_bkg_seed.py`, `blank_chebyshev.py` with their raw JSON lines in `docs/wp/2018-measure/`. Task 3 not ticked: C35 and the CuCr₂O₄ ramp halves of C3 and C18 wait on a series harness. *Measured*: C3a on the absent-phase fixture with a user tie from the absent cell to the visible one: the window never binds (the visible cell is the untied answer to 1e-14 Å); a ±0.01 % window binds four stages running, stops the visible cell 2.34e-3 Å short, and `at_bound`/`BOUND_HIT` stay silent; `PHASE_UNCONSTRAINED` calls the tied source "refined without signal". C22 on the two-site Pnma fixture through `solve_magnetic` (Cr₂WO₆ has one site, so no release): winner, start and ΔBIC identical with the hold off and with the release at 1e-4; the hold raises the rejected class's ΔBIC by 9.99. C25 on the Nd₂Ru₂O₇ joint pair: the size cap never arms; seeded positive arms show the neutron copy arming first and its bound kept by the intersection, and the closing stage moving the size 1.27× past a cap that arms only at a compile, where the size sat at 0. C26 on Si 640c in Kapton: the per-stage lag washes out; the closing stage's own move leaves σ within 0.24 % and values within 0.0061 esd of a fit weighted at the answer. C27 re-derived after WP-1952 (no floor any more) and measured with a planted zero σ: `sig()` returns the stored σ bit for bit, exclusion moves the LaB₆ scale 0.28 esd, Poisson 0.009, the retired floor 3.2. C29 on a synthetic textured MoO₃ trace: floor, tie window and hold never meet; started at 2e-6 every stage is NaN. C33 on NAC cold from a cell 0.1 % short: recompiling three times as often changes nothing (2e-11), and larger zero errors fail first on the scale's floor or the zero-cell basin. C36 on three Le Bail patterns: from a zero background the weak-phase widths end 1.1-3.1 esd off, the seed fixes W but not Y, the true curve fixes both. C37: the blank's scale 0.501/0.841/0.693/0.695 at 2/3/6/10 terms, the specimen within 0.44 esd from 3 terms up. *Gotchas*: C27's row was written before WP-1952 landed and is out of date (re-derived in § Measured). Two chosen datasets cannot exercise their pair (C22's Cr₂WO₆, C29's, which had to be built), and C33's positive arm cannot make the freeze act, since the scale's floor or the basin decides first. The report's fresh compile at the answer keeps the solve's σ (refine.py:6433), so a compile log's last entry is not the closing stage's (C26). `magnetic._fit` returns `(ref, result)`. *Tests*: no file under `src/` or `tests/` changed, so the fast suite was not rerun (last run at 2ee0c3af3, entry below); `tests/test_docs_consistency.py`, ruff and `python -m tests.reader_output` as in the PR body. Every fit ran on macOS arm64, `[dev]` (under 1 s to 15 s an arm), so the workstation was not used. *Review*: a read-only review agent recomputed every figure from the JSON and confirmed each arm's patch reaches the code it switches off and every cited line; it found the C25 size esds and the C37 Si-scale esds written ten to a hundred times too small, C26's no_sigma moves on two esd bases (0.80 for 0.78) and its "every arm" covering two arms it does not, the C27 floor arm's 3.6 esd on its own esd (3.2 on the original's), the C22 tiny arm's minimum stated without the hold upstream of it, the C3a mechanism stated as traced in question (13), C29's NaN stated for every on-axis reflection and its probe's metric unstated, C36's furthest-axis claim and seven roundings, and C25's "never re-reads"; all corrected (03b866811). Next: (1) the maintainer's rulings on questions (1)-(21); (2) a series harness for WP-2003's family B, which C35 and the ramp halves of C3 and C18 wait on.

- **2026-11-16 (third round)** — Six more pairs of the clash table are measured, so 12 of the 22 live pairs now have numbers. Two of them change what a caller gets. First, a user-supplied anisotropic-strain block that starts outside the physically allowed region makes the default solver fit it with no positivity constraint at all, for the whole refinement, and nothing in the result says so; the easiest way to get there is to follow the existing warning's own advice and refit an unconstrained answer with the default solver (C12). Second, the profile-likelihood interval for a weak phase's scale can be cut short by the hold that freezes an unseen phase's cell, because each refit inside the interval re-decides that hold: on the trace-phase fixture the upper end lands 0.56 esd early, on a jump the hold made rather than where the profile crosses the threshold (C2). The other four do not interact on their datasets: the intermediate stage tolerance changes no hold decision on cpd-1a with zircon (the flip WP-2002 recorded no longer reproduces), never even binds on the Le Bail fixture, the roughness seed matters for Pitschke's model only on CPD corundum, and extinction and roughness never both turn on. Six questions for the maintainer, (7)-(12), join the six already waiting; nothing was fixed. *Done* (PR #1576, docs and measurement scripts only): § Measured gains C12, C2, C18, C19, C20, C21; scripts `stephens_start.py`, `scale_interval.py`, `ftol_holds.py`, `lebail_ftol.py`, `roughness_seed.py`, `extinction_roughness.py` with their raw JSON lines in `docs/wp/2018-measure/`. *Measured*: C12 on brucite (LM protocol of `test_acceptance_stephens.py`) from eight starts: from a block outside the cone the rows drop in all three strain stages and the fit ends 19 of 43 reflections out, Rwp 0.18054, TRF's answer to 0.14 of TRF's esds; the carried TRF answer refitted under LM ends 19 of 43 out again; with the seed's skip removed both end inside. C2 on the trace and on cpd-1a's corundum: trace upper end 4.609e-6 shipped against 5.146e-6 with the hold off during the interval (lower ends equal to 3e-7); on cpd-1a no refit holds anything and both arms agree to every digit. C18 on cpd-1a + zircon at 1e-6 and None, with and without the closing stage: identical hold decisions in every stage, values within 0.0053 plain esd (0.065 without the closing stage), iterations halved. C19 on #740's pattern: 1e-6, None, and the positive arms 1e-2, 1e-1, 5e-1 bit-identical (2-3 iterations a stage). C20 on five lab patterns: Pitschke's c start-invariant except CPD corundum, where the start at 0 reaches τ's ceiling outside the regime and moves Al Biso 0.83 plain esd. C21 on the same five: at most one of extinction and roughness leaves its identity, either order within 0.0072 plain esd; the idle partner inflates neighbours' esds up to 2.3×. *Gotchas*: the C12 dataset row's "user block outside the cone" is reached naturally by carrying a TRF answer into an LM refit. The C19 fixture cannot exercise its pair: a positive arm there cannot fail (question 9). The C2 cpd-1a row cannot either: corundum's trace is too well determined for a pinned scale to reach the support threshold, so the trace fixture is the one that does. The CuCr₂O₄ ramp half of C18 waits on the same series harness as C3. Plain esds (`stderr_uncorrected`) are used for C18, C20, C21 as WP-2002 did. *Tests*: no file under `src/` or `tests/` changed, so the fast suite was not rerun (last run at 2ee0c3af3, entry below); `tests/test_docs_consistency.py`, ruff and `python -m tests.reader_output` as in the PR body. A Linux x86_64 workstation (py3.12) ran C2 on cpd-1a and the four C18 arms (11-45 s each, ≤ 380 MB, one pinned core each); the rest ran on macOS arm64, `[dev]` (≤ 4 s a fit). *Review*: a read-only review agent confirmed every arm's patch acts as stated and the numbers against the JSON; it found the C2 hold's mechanism stated beyond what was traced (a prior that `run_stage` does not pass), the C20 χ² signs and FAP's own outside-the-regime flag missing, and five figures (a tolerance of 0.13 for 0.133, an esd rounded wrong, a Δχ² range, fluorite's roughness esds taken from the wrong arm, a χ² tolerance of 2.8e-4 for 3.8e-4); all corrected (1827dc79d). Next: (1) the maintainer's rulings on questions (1)-(12); (2) C22, C25, C26, C27, C29, C33, C35, C36, C37 and C3a by § Datasets, of which C35 waits on the series harness.

- **2026-11-16 (second round)** — Two more pairs of the clash table are measured, the capillary absorption correction against the hold that freezes a displacement parameter the data cannot separate from its phase's scale (C4), and the hold that freezes an unseen magnetic moment direction against the test that decides whether a moment angle sits on a symmetry-fixed direction (C7). Neither changes an answer anyone reads on the datasets chosen for it: absorption moves no hold decision, and on SRM 660a the hold never fires, so the predicted displacement shift lands to 3e-9 Å²; on Cr₂WO₆ and LaMnO₃ the moment hold never acts, so the pair never meets. What the measurements did find: a phase with one reflection in range cannot carry an absorption correction in its displacement parameter, held or free, so an undeclared µR moves its weight fraction 6 % instead; and on the one fixture where the moment pair does meet (#599's rhombohedral site), the angle test gives the right verdict only because the hold and the turn ran first, and without either it certifies a trapped or a flat direction as symmetry-fixed. Two questions for the maintainer, (5) and (6), join the four already waiting; nothing was fixed. *Done* (PR #1576, docs and measurement scripts only): § Measured gains C4 and C7; scripts `ridge_absorption.py` and `moment_hold.py` with their raw JSON lines in `docs/wp/2018-measure/`. *Measured*: C4 on `test_scale_b_ridge.py`'s four phases moved to a capillary with µR = 1.0, hold on and off, µR declared and not: the probe reads iron at 5.9e-13 and 7.4e-13 against the 6.3e-8 floor either way; sites above the floor move by ΔB to 1.3e-5 Å²; the iron's scale takes exp(2ΔB·s²(110)) = 1.0613 (measured 1.0613). On SRM 660a the separation is 0.771-0.780 and the forced-hold positive arm loses ΔB entirely (Rwp 0.088 to 0.112). C7 over four arms (shipped, no hold, no turn, no test) on Cr₂WO₆ 4 K, LaMnO₃ 50 K and the #599 fixture with the truth at 10.2° from [111] and on it, noise-free and Poisson: switching the test off moves no value in any of the six datasets, only esds (the modulus ×1.11-1.26 wherever the test zeroes an angle); without the turn the fit ends at #599's trap, 27.84° from [111], and the test calls it stationary; without the hold the values are the shipped ones but the polar angle reads stationary with a 0.39 rad interval and the report says nothing is unmeasured. *Gotchas*: the C4 dataset row named the fluorite as the phase the hold fires on; it is the iron. The two magnetic datasets chosen for C7 cannot exercise it (two moment DOFs at most); the #599 fixture does. `ref.fit` inside the tests' own `_fit` helpers records a run unless `RIETX_TELEMETRY=0`, which `moment_hold.py` sets. The noise-free #599 rows read the test's statistic at roundoff (χ² 4e-22 to 2e-13), which is why the Poisson variants exist. *Tests*: no file under `src/` or `tests/` changed, so the fast suite was not rerun (last run at 2ee0c3af3, see the entry below); `tests/test_docs_consistency.py` and the other gates as in the PR body. A Linux x86_64 workstation (py3.12) ran the Cr₂WO₆ and LaMnO₃ arms and one LaB₆ arm (4-52 s each, ≤ 330 MB); the rest ran on macOS arm64, `[dev]`. *Review*: a read-only review agent confirmed every arm switches off what it claims and every number against the JSON; it found the C4 ΔB and esd figures quoted for the hold arms as if for all four, two fluorite and Cr₂WO₆ wordings, and C7's dependency written as an order no arm tested; all corrected (6e969871a). Next: (1) the maintainer's rulings on questions (1)-(6); (2) C2, C12 (brucite from a user block outside the cone), C18, C19 and the rest by § Datasets.

- **2026-11-16** — The first four pairs of the clash table are now measured, each with and without the action in question. On the datasets chosen for them none changes an answer anyone reads: the width profile of a trace phase gives the same range whether or not the support hold acts during its refits, and on the planted absent phase the cell window and the cell reset never act while the hold and the collapse each produce the default answer alone, and on NAC the Gaussian-width rows never come near binding. A synthetic pattern built to reach that floor shows the rows moving the widths 0.4-0.7 esd, toward the truth. What the measurements did find is about what a caller is *told*: when the fit sits on the Gaussian-width floor of a combination of U, V and W, the only record is an unlocated info message, and the three widths each say "not at a bound" with a free-fit esd; and one absent phase can draw two findings (support plus floor, or support plus runaway) for one cause. Four questions for the maintainer are written into § Questions for the maintainer; nothing was fixed, as the non-goals require. *Done* (PR #1576, docs and measurement scripts only): § Measured (2026-11-16, task 3) holds C1, C3, C10 and C14 with numbers and sizes in esds; scripts and raw JSON lines in `docs/wp/2018-measure/` (`common.py`, `fraction_profile.py`, `absent_phase.py`, `gaussian_rows.py`, three `*_results.jsonl`), PNGs to `tests/output/wp2018/`. Task 3 not ticked: 18 live pairs are still unmeasured. *Measured*: C1 on the two-basin trace, the hold keeps the cell through 2 of 12 grid refits, both in the barrier (at 3 more it is released at the answer), W moves 0.013 pp and Δχ² 0.06, the profile's range 0.930-77.07 % and excess 117.77 identical; WP-1320's runaway is not reproduced under WP-1523's test. C3 on the absent-phase fixture over eight arms: window and reset change no digit, hold ≡ collapse (1e-14), held a = 5.2 Å vs free 5.0243(21) Å at 2.62σ; two injected-escape positive arms show the reset firing and the collapse claiming a path both reach. C10: `FLOOR_HIT` and `PHASE_UNCONSTRAINED` both fire on the absent phase under the default plan, on different paths. C14 on NAC: rows never within 1179 ε, rows off is the shipped fit to every digit; on a synthetic touching-truth LaB₆ the rows hold Γ_G² at ε, move U, V, W, X 0.4-0.7 esd toward the truth, and leave only `CONSTRAINT_ACTIVE` with an empty `where`. *Gotchas*: the 2026-11-09 C14 row missed `CONSTRAINT_ACTIVE` (a channel exists, it names no path); NAC is the wrong dataset for C14 since WP-1938. `rietx.refine` imported as a module attribute is the function: the scripts use `importlib.import_module("rietx.refine")`. The NAC arms take seconds on either machine; the Linux x86_64 run agrees with the Mac to 12 digits in Rwp. *Tests*: `tests/test_docs_consistency.py` 26 passed (macOS arm64, `[dev]`); fast suite `-m "not slow" -n 6 --dist loadgroup` on a Linux x86_64 workstation venv (py3.12) at 2ee0c3af3: 14850 passed, 280 skipped, 32 xfailed, 0 failed, 595 s; no test added, so no count moved by this branch; `python -m tests.reader_output` exit 0, unchanged. *Review*: a read-only review agent checked the patches, the probe mirror and the Γ_G² formula (no code bug) and found four overstated tolerances and a wrong hold count in C1; all corrected (2ee0c3af3), plus a note that the no_hold patch also empties the width-twin hold's input (no effect on this fixture). The handover entry's first commit (c11aec119) named the workstation host, removed in 670baa1c8: a squash merge keeps it off main. No forward reference pushed: all four findings wait on rulings, and none changes another WP's work until one is made. Next: (1) the maintainer's rulings on questions (1)-(4), which set C1, C3, C10 and C14's verdict column; (2) then C4 and C7 (fixtures in the tree, no build needed), then C2, C12, C18, C19 and the rest by § Datasets; the CuCr₂O₄ ramp for C3 and C35 waits on a family-B series harness (WP-2003).

- **2026-11-09** — Every entry of the clash list now has a row saying whether it still exists in today's code. Of 42 entries (the 38 numbered pairs and C3's four sub-pairs), six no longer exist, mostly because the cell clamp, the position bounds and the frozen `lor_strain` were removed since the list was written; fourteen are kept apart by the code on purpose; twenty-two are real and none of those is measured. So the list to measure has shrunk from 42 to 22, and no fit has yet said whether any of them changes an answer. *Done* (PR #1512, docs only): tasks 1 and 2 ticked; each of the 22 live rows has a dataset chosen before running (§ Datasets for the live rows), six of them needing a fixture built or a vendored file modified (C3a, C10, C12, C27, C29, and C2's low-scale probe). § The table holds all 42 at 4c55b9011 with file:line. Live (22): C1, C2, C3, C3a, C4, C7, C10, C12, C14, C18, C19, C20 (measured in part by WP-2002), C21, C22, C25 (reconciled by intersected bounds), C26, C27 (idempotent by reading), C29 (rarely binding), C33, C35, C36, C37. Gone (6): C3b, C3c, C3d, C13, C24, C30. Designed apart (14): C5, C6, C8, C9, C11, C15, C16, C17, C23, C28, C31, C32, C34, C38. C1-C3d and C6 were read in this session; C4, C5 and C7-C38 by three delegated read-only readers, spot-checked at eight lines. No clash found or routed and no issue filed, since nothing was measured. `### Inherited` kept: both entries still describe the tree. *Gotchas*: read-only verdicts, not measurements; two rows the readers flagged as narrow gaps are worth a first look: C14 (a width held on a Γ_G² row is never reported at a bound) and C15's TRF and joint-fit case (no rows built, so a negative U or V can still reach the clamp). The session was a ghostshift runner under a hard stop; no fit ran. On this Mac a pytest run with `-n` is refused unless it goes through `testslot.sh`. *Tests* (macOS arm64, `.venv` `[dev]`): `tests/test_docs_consistency.py` 25 passed; `python -m tests.reader_output` exit 0, unchanged. Next: (1) measure C1 and C3 first, both orders or with and without the action, Rwp, the shared parameter and its esd, PNGs to `tests/output/`; (2) then C14 and C10, whose gaps are reporting rather than value changes and may route straight to their owners.
- **2026-10-20** — Filed by WP-2002's session at the maintainer's request ("split"): the clash table moves here so that 2002 closes on its owed tests and B14's lifts. Nothing measured yet.

