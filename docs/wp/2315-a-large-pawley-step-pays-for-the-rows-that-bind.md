# WP-2315 — a large Pawley step pays for the rows that bind, not for every intensity

Milestone: unscheduled · Status: 🔄 2026-12-26 — a step over mostly overlapped peaks is solved to its minimum (1 653 reflections: 448 s to 87-134 s; 2 719: 3 788 s to 530 s, single runs); a fit whose old stop was false can take longer, and its time depends on the start; the damping rule was measured on every family and stays; next: the constrained step
Track: A large cell
Depends on: 2317 soft (its `bigcell-pawley` case and rulings R0, R4 (settled 2026-11-28), R5)
Priority: P3 2026-12-23 — a cost-only item once the dense fallback went; one task left, on the large-cell track the maintainer ruled to proceed

## Goal

A Pawley step past `BVLS_MAX_COLUMNS` that crosses a width row costs about what a
box-only step costs, because two things change:
- the constrained solve sees only the rows and box limits that can bind;
- the work the dense route spends on the intensity block goes.

On `bigcell-pawley-120` (2θ ≤ 120°) the fit runs at least 3× faster (target), with
every moved number answering to WP-2317's ruling R0.

## Context

**The bar** (WP-2317, restated because it is load-bearing): the maintainer asked on
2026-11-27 for "accuracy on par with other codes … speed as fast as possible by any
means". R0 was ruled that day (WP-2317, DESIGN-RULES Rule 5 *Arithmetic accuracy*):
- a step that solves the **same** problem (pruned rows, the same LSI) only
  regroups arithmetic, so it is verified at fixed parameters and re-pins its
  goldens in the same change;
- a different step (a clamp, a fallback, a profiled block, Angle 9's merge) is a
  change of method, and answers to an independent measurement where one exists,
  otherwise to the established programs' answer on the same pattern.

**The measurement** (WP-2317 probe 1, atoms ≥ 1.5 Å apart; Linux x86_64, 4
cores, `[dev]`, compiled tier on, one run each; a large cell, P2₁2₁2₁, Cu Kα
doublet + FCJ, `mccusker_default`, `mode="pawley"`):
- 899 columns (2θ ≤ 90°): 23.7 s unprofiled, Rwp 0.0447.
- 1 601 columns (2θ ≤ 120°): **125.4 s** unprofiled, Rwp 0.0420. A profiled run
  (127.6 s) splits as below.

| call | calls | cumulative |
|---|---|---|
| `lm.minimize` (all stages) | 5 | 119.1 s |
| `lm._solve_constrained_step` | 31 | **72.8 s** (12.9 s own) |
| → `_least_distance` → `nnls` | 31 / 62 | 37.6 s / 34.6 s |
| → `numpy.linalg.eigh` | 46 | 13.2 s |
| `bccg.projected_cg` (the box-only step past 128) | 73 | 30.9 s |
| → `spilu` | 1 056 | 23.9 s |
| Jacobian | 78 | 7.5 s |

The first probe (atoms in a sub-box, profiled) read 24 crossings and 53.5 s at
1 601 columns and 18 crossings and 10.3 s at 899. Per call that is 0.57 s →
2.23 s for 1.78× the columns, an exponent of about 2.4, from one run each. At
6 477 reflections (0.459 Å to 50°) this step would dominate any fit.

**The seam.** `lm.minimize` (`src/rietx/optimize/lm.py`, the inner loop near
`:590`) takes the box-only step from `_solve_step`. Past 128 columns that step is
`bccg.projected_cg` on a sparse A preconditioned by the free block's incomplete LU
(WP-1953, WP-2011). The loop then tests `iq.crossed(x, step)` for every
`LinearInequality`. On a crossing it calls `_solve_constrained_step` (`:955`),
which takes the following route:
- it **densifies a sparse A** and takes a full `eigh` of the n × n equilibrated
  matrix;
- it builds the least-distance problem's G from an identity block for the box
  limits (Pawley intensities are bounded [0, ∞), `model.pawley_bounds()`, so
  **n** box rows) plus the inequality rows;
- it forms G·E⁻¹, about 2e10 flops a crossing at 1 601 columns, much of it
  multiplying the identity block;
- it solves the problem by `nnls`.

This happens "whatever `BVLS_MAX_COLUMNS` says" (WP-1938).

**Which rows can bind.**
- The rows come from `gaussian_width_inequalities` and
  `lorentzian_width_inequalities` (`src/rietx/optimize/least_squares.py:2761`,
  `:2888`): Γ_G² ≥ 1e-8 deg² and the Lorentzian twin, one row per (reflection,
  line) after de-duplication. Each is affine in the free profile columns.
- `_pad_inequalities` (`:3192`) widens each block's T by zero columns for the
  Pawley tail. So **every row is zero on every intensity column**, and the
  constraint lives in a ≤ ~10-dimensional subspace. Of thousands of rows in that
  space, only the hull (the extreme-θ reflections) can be active together.
- The padding stores T dense: 3 200 × 1 615 ≈ 41 MB a block at 1 601 columns.
  `crossed` costs ~14 ms a call on one thread, twice per inner step (reviewer's
  microbenchmark, 2026-11-27).

**The preconditioner.** `bccg.projected_cg` already reuses its ILU while the free
set is unchanged (`bccg.py:414-415`). The 1 056 builds in 73 solves are about 14 a
solve: free-set changes, plus a fresh factor for every call, and so for every
λ retry. The open angle is reusing a stale *superset* factor as the fixed set
grows, and keeping the factor across λ retries (λ shifts only the diagonal).
*Superseded 2026-11-30: the sparse step now takes the free block's complete
factor, rebuilt on every change of the free set, as the dense step does (4th
session's handover).*

**Why it was left, and whether real data reach it.**
- WP-1938's fifth session found no Pawley fit crossing a row ("neither changed,
  because neither reaches a fit"). Forced onto FAP's 343 columns, the constrained
  step took 42-70 ms against BCCG's 0.4-1.9 ms.
- The probe reaches the step on every Pawley run. But its truth uses the
  instrument defaults U = V = Y = 0, and it starts at w = 0.010, a profile likely
  to sit near the Γ_G² floor.
- So the first task counts crossings on a **real** large-cell Pawley fit (an
  `index_pattern` validation of a large candidate; the validation fit has been
  Pawley since WP-2011) before calling the path routine.

**Task 1's count (2026-11-27, macOS arm64, `[dev]`, compiled tier on).** No real
large-cell pattern is on the tree, so the stand-ins are the real patterns whose
Pawley block passes `BVLS_MAX_COLUMNS` (FAP.XRA, 11-BM NAC), the real
`index_pattern` path (FAP.XRA's candidate validations) and two lab Cu patterns
that run to high angle (QPA round robin cpd-1a and cpd-1h). They carry real
instrument profiles, which is the probe's open question. The probe is
[`2315-probe/count_crossings.py`](2315-probe/count_crossings.py).

| case | least-squares runs | columns | crossings | constrained step | fit wall (one run) |
|---|---|---|---|---|---|
| FAP.XRA, default plan | 5 | 335-343 | 0 | 0 | 1.2 s |
| NAC, whole file | 5 | 1 492-1 499 | 0 | 0 | 11.3 s |
| FAP.XRA `index_pattern` | 12 | ≤ 375 | 1 (Γ_G² floor) | 0.05 s | 18.3 s |
| cpd-1a, cpd-1h | 5 each | 117-128 | 0 | 0 | 0.8-1.4 s |
| probe 1, 2θ ≤ 90° | 5 | ≤ 1 619 | 22 (Γ_L) | 8.6 s | 13.6 s |
| probe 1, 2θ ≤ 120° | 5 | ≤ 1 621 | 31 (Γ_L) | 36.2 s | 54.7 s |
| probe 1 + true `lor_strain` 0.03, 90° | 5 | ≤ 1 619 | 0 | 0 | 6.4 s |
| probe 1 + true `lor_strain` 0.03, 120° | 5 | ≤ 1 621 | 53 (Γ_L) | 80.2 s | 102.4 s |

- **Real data reached the step once in 32 least-squares runs**, for 0.05 s.
  Every probe crossing is in the last (`profile`) stage and on the
  **Lorentzian** rows (Γ_L ≥ 0), never the Γ_G² floor the Context above
  suspected.
- A strain term in the probe's truth does not remove the crossings at 120°.
  So the probe's zero tanθ Lorentzian is not the whole cause. Why its
  profile stage presses on Γ_L is not measured (a hypothesis: X and
  `lor_size` are both 1/cosθ terms, so their difference is a flat direction
  the LM step can overshoot along).
- `solver="trf"` is no way round (one run each): it took 159.5 s at 90° (LM 13.6 s), stopped
  its `profile` stage at the 400-evaluation cap, and ended at Rwp 0.0511
  against LM's 0.0447. At 120° it was stopped after 9 min (LM 54.7 s), and on
  NAC after 19.5 min (LM 11.3 s).
- What this re-rates: the step is as costly as filed when a fit reaches it,
  and no real pattern on the tree reaches it. Whether the user's pattern
  does is WP-2317 task 1's question.

**Re-read on the real structure (2026-11-28; macOS arm64, `[dev]`, compiled
tier on, rietx 1.13.0.dev0 at 8e691ccb8).** Since WP-2317's 4th session the
bench cases carry Nb₁₈W₁₆O₉₃ (COD 2107344, Pbam) on probe 1's instrument,
broadening, start offsets and plan. Neither case crosses a width row, so the
constrained step costs nothing on either. The probe is
`count_crossings.py bench:<case>`.

| case | free columns (886 or 1 569 intensities, the rest the model's) | width rows (last stage) | crossings | constrained step | fit wall (min-max of 3) | Rwp |
|---|---|---|---|---|---|---|
| `bigcell-pawley` (2θ ≤ 90°) | 892-901 | 3 544 | 0 | 0 s | 3.84-4.03 s | 0.03088 |
| `bigcell-pawley-120` | 1 575-1 583 | 6 272 | 0 | 0 s | 14.70-15.36 s | 0.02999 |
| probe 1, 2θ ≤ 90°, same tree | 919-928 | 3 652 | 28 (Γ_L) | 9.5 s | 14.6 s (one run) | 0.04467 |

- The instrument and the start are the same as probe 1's, so the crossings
  were a property of probe 1's invented structure and intensities. The
  U = V = Y = 0 truth suspected above is shared by both and is not the
  cause.
- One profiled run of `bigcell-pawley-120` (15.4 s under the profiler):
  `spilu`'s factorisation (`gstrf`) is 7.3 s over 1 290 builds, about half
  the fit. `eigh` is 1.7 s over 15 calls, none in a step, since no
  constrained step ran. So Angle 4, the
  preconditioner, is the leading cost on the bench. Angles 0-3 wait on a case
  that crosses.

**The ruling this touches (WP-2317's R4).** Practice (`docs/practice.md`
§ Peak-width limits) floors by value: GSAS-II per reflection, FullProf at
Γ_G = 1e-10, while RIETAN-FP rejects a step to a negative width. rietx holds the
floor inside the step because LM stalled without it:

| case | LM Rwp without the row | TRF Rwp |
|---|---|---|
| NAC | 0.18028 | 0.13375 |
| Cr₂WO₆ | 0.25458 | 0.09924 |
| LaB₆ with a width equation | 0.195 | 0.0416 |

Source: the `gaussian_width_inequalities` docstring. The same docstring says
GSAS-II's clamp works because its Marquardt takes no bounds. So a clamp is not a
free swap under LM.

**Angles, ordered by what each needs:**
0. **Bit-identical costs** (no ruling): slice `E_inv[has_lo]` rather than
   multiply an identity block; keep T on the table columns only and widen lazily,
   or let `crossed` read the table block. This is plausibly much of the profiled
   step's unattributed time (a hypothesis; the profile split says).
   *Measured 2026-11-27 (3rd session):* only the cached |T| is bit-identical
   on every BLAS. Any blockwise G·E⁻¹ changes bits under x86_64 OpenBLAS,
   so it is a rounding move under R0 like Angles 1-2. The handover log has
   the numbers.
1. **Row and box-row pruning** (exact; no ruling). Pass the LDP only the rows the
   box step crossed, plus those within a slack of the current point, re-adding any
   the solved step violates. Pass likewise only the box rows of variables on or
   near their bound. The LDP shrinks from n + rows to tens, and the answer is the
   same problem's answer. The slack is a new number, so it gets a
   `rietx._audit` row (a tier, a reason) and goes to generality review.
2. **Cholesky instead of `eigh`** whenever λ > 0, since H is then positive
   definite. Lawson & Hanson's LSI → LDP route takes any factor of H.
3. **Block elimination** (exact if the intensity block's active set is held and
   re-checked). The rows touch only the profile block P, so solve in P with the
   intensity block eliminated (the Schur complement
   H_PP − H_PI·H_II⁻¹·H_IP), with I's box handled by the projected CG at the
   chosen P. H_II is banded plus low rank (WP-1902).
4. **Preconditioner:** a stale superset ILU and reuse across λ retries,
   measured in CG products against build cost.
   *Done 2026-11-28 for the superset half: products 5 887 → 11 481, builds
   1 290 → 67, the 120° fit 14.25-14.73 s → 7.87-8.28 s. Reuse across λ
   retries was built, measured and dropped: 3 of 300 projected-CG solves on
   five cases were retries. The handover log has the numbers.*
   *Superseded 2026-11-30 (4th session): the incomplete LU is gone. On a
   user's nearly singular block it did not precondition at all, so the
   sparse free block now takes its complete factor, and the stale-factor
   reuse went with the factor it served.*
5. **The fallback as the step** (kind (b)). Past 128 columns, shorten the box
   step to the first row it reaches (today's `_NoConstrainedStep` fallback).
   WP-1953's caveat applies: from a point on a face this gives τ = 0, so λ must
   rise.
6. **Clamp by value** (R4; kind (b)). It must answer the LM stalls above and
   state its Rule 1 kind. `PEAK_WIDTH_NOT_POSITIVE` reports the clamp.
   *Dropped 2026-11-28: R4 settled by Claude under measurement, keeping the
   width floor inside the LM step in every mode (LM stalls without the row:
   NAC Rwp 0.180 against TRF's 0.134, Cr₂WO₆ 0.255 against 0.099; TRF took
   159.5 s against LM's 13.6 s on probe 1 at 90°). A blind review agreed.*
7. **Profile out the intensities** (R5; kind (b), and the WP-2062
   conversation): a bounded VarPro, LM over the profile columns with the
   intensities by NNLS per evaluation.
8. **Measure `solver="trf"` first.** TRF never sees the rows, so it is angle 6's
   cost model without the ruling.
9. **Merge lattice-forced coincidences** (WP-2317's R5, ruled 2026-11-27,
   "go (b)"; a change of method under Rule 5, so judged against independent
   references). Reflections whose d agree in every cell of the setting
   (cubic 333/511, hkl/khl under 4/m, -3, 6/m) become one intensity column
   carrying their sum; each member is drawn at its multiplicity's share (equal
   F²) and reports no esd. Accidental coincidences (probe 1's b = 3a) keep the
   restraint, whose target moves from equal peak intensity to equal F². A
   phase whose model reads hkl (a Stephens block, a peak equation, satellites,
   a magnetic component) keeps one column per member. *Done 2026-11-27 (4th
   session); the handover log has the numbers.* It shrinks the block on
   cubic, tetragonal, trigonal and hexagonal phases. It cannot shrink probe 1,
   whose P2₁2₁2₁ metric forces no coincidence.

### Inherited

- **2026-12-26, from a trial on public series: a six-phase Pawley fit that says nothing for minutes.**
  The last pattern of a cement series (Zenodo 2565904, 5-30° at 0.6225 Å, 5 999 points, six phases
  with 893 reflections, most of them overlapped) was fitted with `mode="pawley"`. It had not finished in
  several minutes, on the tree of 2026-12-26 (`9949eaf554`), and was stopped, so the full time is not
  known. It printed nothing: progress is a line per stage. Time it on this WP's current step first.

- **2026-11-30, from WP-2317 (the cone runner): the cone decision came back
  to the maintainer.** The maintainer ruled option B (the cone off by
  default, with an opt-in) behind a measurement gate. The gate stopped it:
  with the cone rows removed, two of the suite's Stephens fits ended with Rwp
  10 % and 87 % above the cone-held fit, and one stage ended
  `exhausted_fp64` where the cone had converged. So option A stands for now
  and nothing here changes. WP-2317's R9 and its handover entry of that date
  carry the numbers, and a draft of option B is kept outside the tree.

## Non-goals

- Which structure-free method is the default: WP-2062.
- The Stephens cone and texture rows, beyond what angles 0-3 give them for free.
- The Pawley restraint rows and their scale: WP-2311 (closed) and WP-1459.

## Tasks

- [x] Count crossings per stage (`truncated_by`) on a real large-cell Pawley fit,
      an `index_pattern` candidate validation, and on `bigcell-pawley`, plus
      `solver="trf"`'s wall on both. If real data never cross, re-rate this WP and
      say so. *Done 2026-11-27: one crossing in 32 real-data runs; the table is
      Context § Task 1's count.*
- [x] Measure main against the branch on `bigcell-pawley`, interleaved, one
      machine, min-max over at least three runs, plus one profiled run for the
      split. *Done 2026-12-12 (8th session): today's main against the tree
      before this WP's first speed change, 7.61-8.29 s against
      14.57-15.57 s at 120° and 2.64-3.23 s against 3.99-4.43 s at 90°; the
      handover log has the split.* *Measured 2026-11-27 on probe 1 at 2θ ≤ 120° for a form of
      Angle 0 since withdrawn (the `bigcell-pawley` bench case is not on the
      tree yet): main 55.0-55.4 s, that branch 52.6-52.9 s, three runs each.
      The split is in the handover log. The cached |T| alone was not timed.*
      *"Before" re-read 2026-11-28 on the real-structure cases: 3.84-4.03 s
      at 90° and 14.70-15.36 s at 120°, three runs each, with no crossing
      (Context § Re-read on the real structure).*
- [x] Angle 0, its bit-identical part. *Done 2026-11-27:
      `LinearInequality.crossed` keeps |T|, bit-identical by construction.
      The blockwise G·E⁻¹ (`lm._rows_in_z`) was byte-equal on macOS
      Accelerate and arm64 OpenBLAS and not on x86_64 OpenBLAS (Linux CI,
      and Rosetta here), so it was withdrawn to the next item.*
- [x] Angles 0 (blockwise G·E⁻¹), 1 and 2. The blockwise, pruned and Cholesky
      steps equal to the full step within the
      polish tolerance (`_POLISH_FEASIBLE`) on the existing constrained-step cases
      and the bench case. The audit row for the slack. *Held 2026-11-28:
      neither bench case crosses a row, so nothing on the tree but probe 1
      exercises the step. Start this item on a case that crosses.*
      *Superseded 2026-11-30 (5th session): Angle 3 landed instead. On the
      user's Stephens fit 80-85 % of the dense step was its first `nnls`,
      walking the 211-440 intensities held on their floor. Pruning the box
      rows to variables on or near a bound (Angle 1) keeps every one of
      them, and Angle 3 leaves no dense work in n for Angles 0 and 2 to
      shrink. The dense route survives as Angle 3's fallback, unchanged.*
- [x] Angle 4, measured. *The leading cost on `bigcell-pawley-120` since
      2026-11-28: `spilu` is about half the fit.* *Done 2026-11-28:
      `bccg.projected_cg` keeps a sparse free block's incomplete LU while
      variables only leave the free set. The 120° fit went from
      14.25-14.73 s to 7.87-8.28 s, 1.8×, and every parameter moved under
      3e-7 esd.*
- [x] The covariance `eigh` (the 2nd session's Next 1). *Done 2026-11-28:
      `statistics.equilibrated_eigen` is solved once a stage and read by
      both `normal_factors` and `discarded_directions`, bit-identical by
      construction. The 120° fit went from 7.83-7.97 s to 6.78-6.82 s.*
- [x] The constrained step reads the cancel between its dense stages (a
      sibling of #1231: one call took 3.7-4.6 s on the user's Stephens fit,
      and a stop waited that long). *Done 2026-11-30 (5th session):
      `_trial_step` hands `check` on; `_solve_constrained_step` calls it after
      `eigh`, the G·E⁻¹ product and each `nnls`.*
- [x] Angle 3 only if 0-2 and 4 leave the constrained step above ~10 % of the fit.
      *Done 2026-11-30 (5th session), taken first: on the user's Stephens fit
      80 % of each constrained call was the first `nnls` walking the 211-227
      intensities held on their floor, which no pruning of the box rows
      removes. `lm._block_step` eliminates the columns no row reaches through
      their free block's complete factor, solves the rows in the 7 columns
      they reach, and re-checks the intensity active set by the projected CG;
      the dense route stays the fallback. The handover log has the numbers.*
- [x] The shift test's undamped (λ = 0) constrained calls (the 5th session's
      Next 2). *Done 2026-12-04 (6th session): the cost was the re-check's
      walk, not a missing factor. A failed block pass now takes its flipped
      signs as the next guess. On the user's 41° Stephens fit the
      constrained step went from 7.0 s to 2.7-3.3 s and the fit from
      20.6-21.0 s to 16.4-18.4 s, bit-identical.*
- [x] The box-only step on `bigcell-pawley-120` (the 6th session's Next 1):
      Angle 4's superset half, for the complete factor. *Done 2026-12-09
      (7th session): `bccg.projected_cg` solves a face inside the last
      factored one through that factor and the held variables' Schur
      complement (`bccg._FaceFactors`), refactoring where the CG through it
      stalls. 1 072 sparse factorisations in 50 solves became 152, the same
      active set in every solve, steps to 4e-11. The projected search reads
      its trials off one H product, bit-identical, a quarter off the walk.
      The handover log has the fit's numbers.*
- [x] Put angles 5-7 to the maintainer only if 0-4 miss the target, with the
      measured remainder and each one's Rule 1 kind. *Done 2026-12-23: settled
      under the funnel instead (2026-12-20). Angle 7's one number was measured
      and does not pay (the handover log). Angles 5 and 6 are dropped: 6 under
      R4, 5 because the constrained step no longer needs a fallback.*
- [x] The shift test's undamped box solve starts from the last one's active set
      (`bccg.projected_cg(start=)`). *Done 2026-12-23: the 120° bench spends 7 %
      fewer instructions, bit-identical.*
- [x] A constrained step over coincident reflections (`lm._proximal_block_step`).
      *Done 2026-12-23. Since 1.14 a coincident pair carries no restraint, its
      block is singular at λ = 0, and nearly every such step took the dense
      route.*
- [x] The box-only step where most peaks overlap (`interior.solve_box`).
      *Done 2026-12-26 (10th session): the walk returned an unsolved step and
      the shift test read it.*
- [x] The crawl that step uncovers: 83 to 321 last-stage iterations on a flat
      valley, λ falling from 1 to 1e-7 and then returning to 1 on one rejected
      step (`lm._LAMBDA_FAIL_FLOOR`, Coelho 2018 eq. 9). *Measured 2026-12-26
      (11th session) and kept: no rule tried beats today's by more than a
      change of the start does. The length of the crawl is mostly chance.*
- [ ] The constrained step under a tenth of the user's Stephens fit (42 % on
      2026-12-23). `lm._block_step` factorises the free block once a pass, and
      a proximal step takes 40-100 factorisations. `bccg._FaceFactors` already
      solves a face inside the last factored one without refactoring; the
      block route does not use it.
- [ ] Tests: the FAP.XRA and NAC Pawley protocols within their recorded envelope;
      the bench case verified as R0 asks of the angle's kind. *Open on
      2026-12-12: both passed in the 7th session's full suite (2026-12-09),
      and each angle was verified under R0 when it landed. The item gates
      the final tree, and main has changed the Pawley path since (WP-2368's
      background band), so it is re-run when the WP closes.*
- [x] Angle 9 (R5 (b)): the merge, its detection tested on every Laue class
      against GSAS-II's identities, the exception for hkl-dependent models, the
      equal-F² restraint target, and the cascade (statistics, diagnostics,
      exporter, help, manual, skill row). *Done 2026-11-27 (4th session).*
- [x] A user's case (4th session, 2026-11-30): Pawley fits of a large-cell
      two-phase capillary pattern (about 1 660 columns) take minutes a stage.
      Find why, fix it if the fix is clear, and record the per-stage
      measurement before and after, sparse against dense. *Done 2026-11-30:
      the sparse step's incomplete LU did not precondition the nearly
      singular block, and 57 of 66 solves ran out of budget. The sparse
      free block now takes its complete factor. The isotropic fit went from
      95.3-98.4 s to 12.9-13.0 s (dense 10.1-10.4 s); the handover log has the
      per-stage table.*
- [x] Skill: none (no API change). *Angle 9 rewrote the
      `PAWLEY_OVERLAP_UNRESOLVED` row in `references/diagnostics.md` to point
      at `ReflectionState.merged_groups`.*

## Acceptance

- `bigcell-pawley-120` (2θ ≤ 120°) is ≥ 3× faster than main's, measured interleaved
  in the same session (target; the measured min-max is recorded).
- The constrained step is under 10 % of the fit.
- Every Pawley acceptance number is within its envelope.

```sh
.venv/bin/python examples/bench_refinement.py --cases bigcell-pawley,bigcell-pawley-120
.venv/bin/python -m pytest tests/test_lm_solver.py tests/test_bccg.py tests/test_pawley.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Lawson, C. L. & Hanson, R. J. (1974). *Solving Least Squares Problems*,
  ch. 23 (the LSI → LDP → NNLS route `_solve_constrained_step` takes).
- Coelho, A. A. (2005). *J. Appl. Cryst.* 38, 455-461 (BCCG; bounds inside the
  solve).
- Golub, G. H. & Pereyra, V. (1973). *SIAM J. Numer. Anal.* 10, 413-432
  (variable projection, angle 7).

## Handover log

### 2026-12-26 (11th session) — the damping rule stays: no other rule is measurably better, and how long a flat fit crawls is mostly chance (ghostshift runner; branch `lm-damping-1226`)

When a trial step makes the fit worse, the solver shortens the next one through a damping
constant, λ. The 10th session's one-run patch raised λ less after a failed step, and a slow
1 653-reflection fit finished in 57 iterations in place of 83. This session measured that patch and
four other rules on every public family. Ordinary fits gained nothing. On the slow fits, moving the
start by 1e-4 changes the work as much as changing the rule does. No code changed.

*What the rule is.* λ starts at 0 in each stage. The normal matrix is scaled to a unit diagonal (Moré
1978). Coelho (2018) eq. 9 has four branches:
- a rejected step sets λ to 10·max(λ, 0.1), so a first rejection gives 1;
- an accepted step at or under its predicted gain multiplies λ by 0.2 to 0.5;
- an accepted step that overshoots raises λ, though χ² fell;
- when most of the last ten steps overshot, λ falls tenfold.

The paper prints 0.1 and never varies it.

*What others do.* GSAS-II 5.8.4 starts at 0, and its first rejection sets 1e-3
(`docs/practice.md` § Structure-free fitting). FullProf damps nothing and scales its shifts. TOPAS's
rule is Coelho's. Nielsen (1999), read in Madsen, Nielsen & Tingleff (2004), eq. 2.21, sets λ from
the ratio of actual to predicted gain, and starts it at 1e-6 to 1. Transtrum & Sethna
(2012, § 2.1) raise λ by 1.5 to 2 and lower it by 3 to 5. They find that no one method wins on every problem.

*Method.* `lm.minimize` was recompiled with its λ updates routed to a chosen rule. The bench is 17
to 18 public patterns under eight plans (each case's own, five presets, Le Bail and Pawley). The starts
are good, 0.3, 1 and 3 % off in the cell, 3× off in the widths, and four seeded random mixes. *Same*
means χ² within one reduced χ² of today's answer. Floors of 0.07 and 0.15 in place of 0.1 are the
**null arms**: they carry no idea, so what they change is chance.

| rule | fits | path differs | worse | better | evaluations | Jacobians |
|---|---|---|---|---|---|---|
| first rejection 1e-3 (GSAS-II's; floor 1e-4) | 1 159 | 405 | 14 | 17 | +0.9 % | −1.1 % |
| null, floor 0.07 | 1 117 | 354 | 11 | 12 | 0.0 % | 0.0 % |
| null, floor 0.15 | 1 036 | 273 | 8 | 13 | −0.4 % | −0.1 % |
| first rejection 1e-5 (the one-run patch) | 829 | 66 | 0 | 0 | +0.5 % | −2.8 % |
| Nielsen, from 1e-3 | 264 | all | 3 | 8 | +0.8 % | −0.2 % |
| Nielsen, from 1e-6 | 787 | all | 18 | 22 | +1.0 % | −1.4 % |
| delayed gratification, ×1.5 / ÷5 | 227 | all | 1 | 7 | +15.6 % | −1.9 % |
| today's without the overshoot branch | 1 201 | 5 | 0 | 0 | +1.6 % | +2.0 % |

The work columns count the fits that took another path and landed the same. The arms ran on different
sets of starts, so compare each with today's rule and never with each other. The one-run patch ran on few
random starts, which may be why it shows no loss. From good starts and cells 0.3 % off, the 1e-3 rule was never
worse. All its losses come from random mixes and from cells 3 % off, where most of the null arms' do too.

Joint, series, magnetic, Stephens, texture and large simulated cells (14 cases, two starts each) land
the same under the 1e-3 rule. The cpd-1 series falls from 894 evaluations to 745, and CuCr₂O₄'s
from 247 to 171. The Cr₂WO₆ magnetic fit rises from 691 to 813, and LaMnO₃'s second start from 326 to 445.

*The slow Pawley fits*, in evaluations. Starts 1 and 2 are the first with seeded cell errors under 1e-4.

| fit | start | today | 1e-3 | null 0.07 | null 0.15 |
|---|---|---|---|---|---|
| 1 653, simulated | 0 | 85 | 57 | 66 | 68 |
| | 1 | 102 | 82 | 100 | — |
| | 2 | 63 | 54 | — | — |
| COD 2107344, 0.4° | 0 | 297 | 146 | 188 | — |
| | 1 | 174 | 160 | 151 | 212 |
| | 2 | 212 | 256 | 163 | 193 |
| COD 2107337, 0.4° | 0 | 403 | 200 | 568 | unfinished, stopped by hand at 3 090 CPU s |
| | 1 | 196 | 366 | — | — |

COD 2107337 is the case that decided it. From start 0 today's rule took 1 671 CPU s and the 1e-3 rule 276 s.
From start 1 today's rule took 314 s and the 1e-3 rule 1 021 s. So the
10th session's 500 s to 2 100 s is one draw from a wide spread. The χ² of the runs on it spans 3 609 to 3 622.

At 412, 834 and 1 240 reflections, and on COD 2107337 at 0.15°, no step is rejected and the floor is never
read. Nielsen's rule from 1e-6 was the quickest on the 1 653 fit (21 evaluations), on one start. On COD
2107337 it took 249 and stopped 10.5 lower in χ². Neither was repeated from a second start.

*Decision, settled by Claude under DESIGN-RULES Rule 5 and WP-2317 R0, checked blind.* Today's rule stays. The
check leaned the same way, asked for the null arms on the slow fits, and named what would flip it: the 1e-3
rule beating them on both. On the 1 653 fit it did, in all three starts. On the two COD fits it did not.
The landing bar was changed from "no worse anywhere" to "no worse than the null arms" after the bench ran
and before the slow fits' null arms did, because the null arms fail the first bar too. The runner-up is the
1e-3 rule. It would also need the maintainer's approval, since its audit row is dated for 0.1 and it reaches every user's default.

*The overshoot branch fires more than the record says.* It fired in 30 of 1 199 bench fits under today's
rule, and in one series. Two of the 30 began from a good start (SRM 660c `mccusker_structural` and cpd-2's own
plan), and a third is a Le Bail fit. WP-2017 saw it on none of its 13 starts. Without it every fit
landed the same, and one moved by more than 0.2 esd. That bears on the open question of removing it. It was
left in place.

*Checked.* With the 1e-3 rule patched in, 38 solver, Pawley, joint, series, magnetic, cross-backend and
acceptance files ran with their slow rows: 1 238 passed and 2 failed. The two failures expect today's path:
a magnetic fit cut at three iterations, and a runaway the patch no longer reaches. Both pass on the tree
as it stands. No source file changed, so no golden moved.

*Not measured.* Nielsen's rule with the overshoot branch, delayed gratification with it, and ×2 / ÷3 away
from the 1 653 fit. The null arms show the bench cannot separate rules this close.

**Next:** the constrained step under the user's Stephens fit. The crawl itself is open only as a question
about the stop: these fits walk a valley that changes χ² by a few units in 3 600.

### 2026-12-26 (10th session) — a Pawley step over mostly overlapped peaks is now solved, and one of the fits it repairs takes longer (ghostshift runner; branch `pawley-cost-1226`)

A Pawley fit whose peaks nearly all overlap took minutes, and it reported convergence before it
had converged. The solver of each step gave up short of the answer, and the stop then read that
unfinished step. The step is now finished by a second method wherever the first would give up.
Most fits of this kind are quicker. One took longer, because it no longer stops early.

*Added after the 11th session:* every time below is one run from one start. The 11th session moved the start of the
slow case (COD 2107337, 0.4°) by less than 1e-4 in the cell, and it took 314 to 1 671 CPU s. So its 500 and 2 098 s
give no ratio. The cheaper step and the end of the false stop do not rest on them.

*The mechanism.* `bccg.projected_cg` walks from face to face of the box. On an ill-conditioned
block it fails in two ways. At 834 reflections it fixes one variable a face and its budget goes in
search trials. At 1 653 the free block is singular to rounding, and CG through its shifted factor
ran 3 333 products a solve. The last undamped solve of the 1 653 fit still had 120 in χ² to fall.
The shift test is ruled to read that step "solved over the box" (WP-2317 R6), and it was not.

*Why #2539's proximal passes did not help.* `lm._proximal_block_step` runs only where a step
crosses an inequality row. These steps cross none.

*Done.*
- `optimize/interior.py`, `solve_box`: Mehrotra's (1992) primal-dual interior point, certified by
  the walk's own gradient test. No new dependency.
- `projected_cg(must_settle=)` raises `Unsettled` where the walk would stop short, or where a face
  needs a raised diagonal. `lm._solve_large_box` then takes the interior point, and the old walk if
  that declines. `_solve_step` and `_block_step`'s re-check share it.
- `tests/test_interior.py`: 13 rows. They count factorisations at 150, 300 and 600 columns.
- WP-1335's `_SPARSE_FILL` has a test of the whole strain screen at both extremes.

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, one BLAS thread, CPU seconds, single
runs, other jobs beside them, so a figure repeats to about 1.5×). Synthetic: P-1, 4 000 points, a
three-iteration plan that stops at 24 evaluations.

| reflections | peaks | before | after | χ² before → after | stop before → after |
|---|---|---|---|---|---|
| 412 | overlapped | 1.3 | 1.4 | 3795.185, same | shift test, same |
| 834 | overlapped | 4.9-7.1 | 4.0-5.9 | 3580.670 → 3580.668 | shift test at 4 → at 5 |
| 1 653 | overlapped | 448-456 | 87-134 | 3403.6 → 3329.4 | shift test at 10 (false) → the cap |
| 2 719 | overlapped | 3 788 | 530 | 3148.5 → 2983.2 | shift test at 12 (false) → at 16 |
| 1 653 | separated | 9.7-13 | same route | same Rwp to the last digit | same |

Run on to its own stop, the 1 653 fit takes 83 iterations and 320 s, to χ² 3329.08.

Public patterns and cells, `pawley_default`. *In groups* is the reflections nearer than half a
width to another. P-1 is a deliberately low symmetry. The last four rows are simulated from public
CIFs at FAP's fitted laboratory widths, with a Lorentzian size width added.

| case | intensities | in groups | before | after | largest move |
|---|---|---|---|---|---|
| FAP, true cell | 206 | 16 | 2.0 | 1.4 | none |
| PbSO₄ X-ray, true cell | 384 | 174 | 2.9 | 2.2 | none |
| PbSO₄ as P-1 | 1 387 | 1 322 | 23-30 | 21-26 | another minimum, below |
| FAP as P-1 | 1 788 | 1 766 | 107 | 77 | Rwp 0.07393 → 0.07387 |
| COD 2107344, 0.15° | 886 | 155 groups | 15.6 | 15.2 | none |
| COD 2107337, 0 | 1 367 | 851 | 10.9 | 13.3 | none |
| COD 2107337, 0.15° | 1 367 | 1 262 | 100 | 71 | 0.45 esd; group sums 0.70 |
| COD 2107337, 0.4° | 1 367 | nearly all | 500 | 2 098, one start (314 to 1 671 from others) | 0.44 esd; group sums 0.24 |

So none of the true cells met this below 1 000 intensities. The one of about 1 400 meets it once a size
width of 0.15° or more is added to a laboratory instrument.

*What moved, in esds.*
- Where every old solve settled, nothing moved.
- 834: at most 0.025 esd, group sums 0.004. Both codes sit 0.17 esd from a fit run to 1e-3 esd.
- 1 653: the old answer is up to 0.98 esd in the cell, 1.2 in the Lorentzian width and 1.9 to 2.5
  in the background from the converged one. The new one at the cap is up to 0.51 esd from it.
- 2 719: the old answer is up to 0.55 esd in the cell, 0.64 in the width, 1.4 in the background and 1.0 in
  a group's sum from the new one.
- **The converged background is further from the truth.** The simulated c0 is 200. The old fit gives
  −164 and the converged one −2 652, 2.2 esd off. The fit started at 200, so the old answer is near
  partly because it had not moved. A Pawley background that falls is WP-2368's subject.
- PbSO₄ as P-1 has four minima that mirror the angles about 90°, χ² 11 628 to 11 753. From the exactly
  degenerate start the old code reached 11 630 and the new one 11 753. From five starts moved by
  1e-4 both reached the same minimum each time.

*Captured solves* (`bccg` problems pickled from the 412, 834 and 1 653 fits). All 69 were certified.
A sample of 35 took 13-29 factorisations. `_TO_THE_BOUND` at 0.9, 0.99 and 0.9995 took 18-34, 13-29
and 12-28, with the same curve to 5e-10 σ near convergence (3e-11 of itself on the first step) and at most one variable on another bound.

*Checked* (Windows, `[dev]`). Pawley, Le Bail, strain, cross-backend, FAP acceptance and shim files with their
slow rows: 919 passed, 383 skipped, 4 xfailed, the skips mostly rows for backends this venv lacks.
`tests/test_acceptance_indexing.py`: 45 passed. The printed reader output is unchanged. The full suite
was not run, and the Mac goldens were not run.

*Candidates not taken.*
- The proximal passes on the box step: 300-400 factorisations a solve at 1 653, one of three
  captured solves failed in 40 passes, and the fit took 159 s.
- A smaller shift in the walk's factor (1e-12, 1e-9): the solves still stop 30 to 8e7 short in χ².
- One variable a group, or members held equal: another model. The equal-split restraint left the
  default on 2026-12-04.
- Stopping the walk at the singular mark: cheap, and the stop still reads an unsolved step.
- The interior point always: 13-29 factorisations where a settled walk takes a few.

*Practice* is in `docs/practice.md` § Structure-free fitting and § Reflections that coincide in d:
GSAS-II ties only reflections its metric forces together or that agree within 1e-4 in d, and
TOPAS leaves each intensity free. FullProf offers no Pawley. Pawley (1981) and Sivia & David (1994)
were not read here. No program's step solver was compared.

*Decisions, settled by Claude under DESIGN-RULES Rule 5 and WP-2317 R0, checked blind.*
1. The interior point where the walk stops short. The check: a clear call. Its case against: a second
   solver to keep, and a silent fallback to the walk if it declines, which no captured solve did.
2. The moved numbers are a repair of a stop that broke its own rule. The check: a lean, on
   the evidence before the 0.4° case was timed. **That case is new since the check**, so the
   merge should weigh it.

*Gotchas.*
- `test_a_failed_guess_is_followed_by_its_flipped_signs` moved its coincident-pair row from seed 1 to
  seed 4. Its starting guess is the box step's side, now the true minimiser's (3-13 variables from
  the constrained answer over eight seeds, where the walk's was 6-61). From there seed 1's flips
  cycle and take one re-check. The step is the same to 3e-15.
- PR #2332 (tailed-profile kernels) touches no solver file. A tailed Pawley fit takes this step too.

**Next:** the λ schedule. With the failed-step floor at 1e-6 in place of 0.1 the 1 653 fit stopped at 57
iterations and χ² 3328.72, against 83 and 3329.08 (one run, in-process patch). Then the undamped
solve, 479 s of the 0.4° case's first 553 s of step solves: a start from the last one's active set
is refused on a dense A.

### 2026-12-23 (9th session) — Angle 7 does not pay, and a strain fit on coincident reflections loses its dense fallback (ghostshift runner; PR #2539)

A Pawley fit of a large cell with an anisotropic strain block had become slow again in
1.14.0. Where two reflections sit at the same angle the data cannot say how they share their
intensity. Release 1.14 stopped pulling the two together, and the fit's step then had no
unique solution. The solver fell back to a dense calculation over every intensity at
nearly every iteration. It now reaches the same step through a short run of slightly damped
problems. The user's two-phase capillary fit takes 28-64 s where main takes 446 s, with the
same iterations and answer. The other idea left on this WP, solving the intensities out of
the fit altogether, was measured and gains nothing. The WP stays open for one reason: on
that same fit the constrained step is still 42 % of the time.

*Done* (4cc9f32a7, d64e48bfc, 5a1dc38b3, a931abce2, e450752a8).
- **Warm start.** Each iteration of a last stage solves an undamped step to read the shift
  test. That solve now starts from the active set the last one ended on
  (`bccg.projected_cg(start=)`, `undamped_side` in `lm.minimize`). It is passed only where
  λ > 0, so the solve is read and never taken, and only on a sparse A, whose shift is one
  number. A start that does not settle repeats the cold solve.
- **Proximal passes.** `lm._proximal_block_step` runs where `_block_step` cannot factor or
  does not settle, before the dense route. The method is Rockafellar's (1976) proximal point
  iteration. It ends by handing its active set to the unshifted `_block_step`.
- **Angle 7's probe**, `docs/wp/2315-probe/angle7_varpro.py`.

*Measured* (macOS arm64, `[dev]`, compiled tier on, one BLAS thread; other jobs ran beside
it, so CPU time or instructions decide and wall is a range).

| Fit | columns | wall, main | wall, branch | constrained step (CPU), main → branch | largest move |
|---|---|---|---|---|---|
| user's two-phase capillary, Stephens | 1 655 | 446 s (one run) | 28-64 s (5 runs) | 388 → 12-26 s | 7e-8 esd |
| WP-2317's probe 1 (simulated, b = 3a), 120° | 1 621 | 296 s (one run) | 20-27 s | 269 → 5.2-6.1 s | 3.0e-6 esd |
| the same, 90° | 928 | 24 s (one run) | 7-10 s | 18.5 → 0.6-0.9 s | 3.6e-6 esd |

- Iteration counts and row crossings are the same in all three. On main 27 of the user
  fit's 44 constrained steps took the dense route, and none does now.
- `bigcell-pawley-120` crosses no row. Net of set-up it spends 130.9 G instructions against
  main's 140.3 G and 255 G before this WP: 1.95×, against a target of 3×. The 15 parameters
  and esds compared are bit-identical on both bench cases, FAP and NAC.
- **When it slowed.** Probe 1 at 90° spends 5.8 s of CPU in the constrained step under 1.13.0
  and 26 s under 1.14.0. The coincident pair's zero restraint weight was ruled on 2026-12-04
  and shipped in 1.14.0 (`forward.py`, the overlap rows). That it is the cause is read from
  the code, not bisected.
- **Angle 7's number.** On `bigcell-pawley-120` a bounded intensity solve, warm in values and
  active set, costs 2.9 factorisations an evaluation (107 over 37). The whole fit spends
  167.2-167.3 G instructions against the shipped driver's 166.6-166.8 G, and 17.2-17.5 s of
  CPU against 12.2-13.8 s. The probe builds each Jacobian twice, about 2.5 s of that, and
  the intensity solves are 1.7 s. With both of those free it would run at 13.0 s, no faster
  than the shipped driver. That bound closes the angle, more than the 2.9 does.
- Other schedules were tried on the captured steps of both fits. The best started at 1e-4
  in place of 1e-1: 18 % fewer factorisations and 12 % less CPU on the user's steps. That is
  under the scatter between runs here, so the plain tenth-a-pass schedule stays.

*Tests*: 25 cases added (`tests/test_bccg.py` 4, `tests/test_lm_solver.py` 21). Two older
checks moved from bit-for-bit or 1e-9 to 1e-7 against the dense route, because the dense
route is the less exact of the two there. Each now also asserts the optimality conditions to
1e-12. No golden moved. On main `b8232a77a` merged in
(macOS arm64, `[dev]`): the fast suite gives 19740 passed, 592 skipped, 31 xfailed. The
solver, Pawley, cross-backend, compiled-kernel, golden, manual and audit files were run with
their slow rows, the FAP.XRA, NAC and Stephens acceptance suites among them: 1073 passed, 347
skipped, 4 xfailed, and one failure on this entry's own headings, fixed and re-run (60
passed, 1 skipped). The added and renamed tests take 3.1 s together in the fast run.

*After the branch slow run* (Windows leg of run 51253732349). One case of
`test_the_proximal_schedule_moves_cost_alone` failed there, on an exact comparison of two
active sets. On a Mac 10 of 14 nudges of the start by 1e-14 fail the same way. Two
coincident reflections are one column twice, and a member held on its floor has its partner's
gradient. That is zero while the partner is free (under 8e-8 measured, against at least 1e-2
where both are held), so held or free is a rounding. Each position's sum and the profile
columns agree to 7.1e-9 esd over three seeds, 15 starts and three routes, and the model value
to 1e-14 relative. No reported number reads the set: `LSQOutcome.active_bounds` covers table
columns alone. The test now compares the positions held whole and each position's sum in its
esd. No other exact comparison of active sets in the two files moved under the nudges.

Main's WP-2412 (a column of exact zeros takes no step) met this branch in two places. The
proximal route passes its mask on, and `_solve_step`'s split hands the warm start on, which
git had merged away without a conflict. `test_a_zero_column_beside_coincident_reflections`
covers both.

*Settled by Claude* (under Rule 5, *Arithmetic accuracy*, and the maintainer's instruction of
2026-11-27 in WP-2317; the first five checked blind, all agreed).
1. Angle 7 is not built. Alternative: a prototype outside the default path, which the
   2026-12-20 entry would have asked for at about one factorisation an evaluation.
2. The proximal route takes every constrained solve the block route cannot, on a dense A too.
   Alternative: sparse A only. Six tests hold it to the dense route's answer and shift reading.
3. The warm start stays, for 7 % on the bench. Alternative: drop it as not worth its lines.
4. The two checks loosened to 1e-7, with the optimality assertion added.
5. Both new constants sit at tier 1.
6. **The WP stays open.** The blind check agreed to close it, on the ground that every
   remaining candidate was under a tenth of a fit. The user's fit, timed afterwards, shows
   the constrained step at 42 %, over this WP's own 10 % line, so that ground no longer
   holds. Alternative: close at about 2× and file the remainder.

*Code review*: `/code-review high --fix` found nothing to fix.

*Generality* (the `generality-review` judge, on a931abce2). Answered in e450752a8: the rows
now state the 1e-8 sign tolerance, "synthetic", the third route and the user's fallbacks;
`_PCG_TOL`'s row names its second use; a dense A keeps its cold start in the constrained
solve, and `test_a_started_constrained_solve_reads_the_same_shift` covers the warm one.

**`rietx.optimize.lm._PROXIMAL_PASSES` (new, tier 1, value 40)**

**weak**: tier 1 is right and the case for acting is much the stronger. The row states a tighter accuracy bound than the code enforces.

This caps how many attempts a new solver route gets before the old, slow route takes over. The new route handles a Pawley step in which two reflections sit at the same 2θ, so the data cannot say how they share intensity.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "a cost bound on lm._proximal_block_step, past which the dense route takes the step" (`_audit.py:7688`) | Agreed. It applies above 128 free columns, when a width or strain limit binds and the first route (`_block_step`) fails. | holds |
| 2. Kind of ambiguity | None stated. A constant row does not need one. | First kind, arithmetic. | holds |
| 3. Case against acting | "on an exactly singular block which of the equal minimisers is returned" | No dissenting refiner: none found. Three points on the evidence follow the table. | weak |
| 4. Case for acting | 18 captured steps took "8-14 passes and 0.07-0.9 s, the dense route 2.8-28 s on each" | Strong. Without the route, the convergence test at zero damping pays the dense cost at nearly every iteration on that cell (`lm.py:1682-1686`). I found no script or handover entry for these captures in the WP file or its probe folder. | holds, not checkable yet |
| 5. Tier and source | Tier 1; 40 "over the 8-14 measured" (`lm.py:311`) | Tier 1 fits, as for `_BLOCK_PASSES`: hitting the cap hands the step to the dense route. At the measured 0.01-0.1 s a pass, 40 passes cost at most about 4 s against 21-28 s. One pass may itself take up to 16 inner attempts, so 4 s is not a strict ceiling. | holds |
| 6. Dataset families | One cell, 928 and 1 621 columns | One family. The WP calls it "WP-2317's invented structure", and the row does not say it is synthetic. Tier 1 does not need three families. | holds, say "synthetic" |
| 7. What records that it fired | none given | No field records the route. Earlier reviews accepted that for this chain because no answer depended on it. | holds |

**The three points in question 3:**
- **The accuracy bound is overstated.**
  - The row says a step is returned "only where its miss … is under bccg._PCG_TOL of the gradient", which is 1e-10.
  - The code tests only the part of the miss that comes from the added shift (`lm.py:1701-1703`).
  - Each shifted pass may itself be accepted with a miss up to `_POLISH_STATIONARY`, 1e-8 of the gradient (`lm.py:1618-1621`, `1639`). Where the unshifted solve then fails, that point is returned (`lm.py:1707-1708`).
  - The guaranteed bound is therefore about 1e-8. The test cases do measure under 1e-10.
- **The test shows less than the row says.**
  - `test_the_proximal_schedule_moves_cost_alone` uses only a sparse matrix and compares ΔᵀAΔ. That is the convergence reading for a sparse matrix, not the per-parameter one a dense matrix gets.
  - Its cap of 200 probably changes nothing, since captured steps took 8-14 passes. The cap of 1 is the arm that tests the cap.
- **The chosen split is taken, not only read.**
  - At zero damping the same solve is the fit's own trial step (`lm.py:753-755`).
  - The split changes no calculated pattern at that point. The members' esds are absent and `PAWLEY_OVERLAP_UNRESOLVED` (the overlap warning) names the group (`forward.py:960-962`).
  - For an accidental overlap such as b = 3a, the split feeds the derivatives for a and b, so later iterations could differ. No whole-fit comparison is given. The `_BLOCK_PASSES` row does give one, 3e-5 esd.

**Sibling row to update:** `bccg._PCG_TOL` (tier 3) now also decides when this route stops, and its row does not say so. The `_POLISH_*` rows were amended for the same reason in earlier sessions.

Evidence that would change the verdict: the bound restated as the larger of the two tolerances, plus one whole fit of that cell by each route, compared in esd.

**`rietx.optimize.lm._PROXIMAL_SHIFTS` (new, tier 1, 1e-1 to 1e-8 by tenths)**

**holds**: the case for acting is stronger, because the schedule sets the path and the acceptance test reads the unshifted problem.

The shifts are small amounts added to the matrix diagonal to make it solvable, lowered pass by pass.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "it moves cost, and on an exactly singular block which equal minimiser is returned" (`_audit.py:7701`) | Agreed. "Exactly singular" should read "numerically singular": the fallback point is also returned for a pair too close for the block to factor. | holds |
| 2. Kind of ambiguity | None stated; not required | First kind, arithmetic. | holds |
| 3. Case against acting | Same wording as above | None found on the values. The split caveat above applies here too. | holds |
| 4. Case for acting | "falling by a hundredth a pass left 12 with an unsettled active set and by a tenth 3, which going back one shift then settled" | This is a real comparison of two schedules, and it supports tenths. It counts 19 steps where the other row counts 18, and neither explains the difference. | holds, reconcile the counts |
| 5. Tier and source | Tier 1; Rockafellar 1976 for the method | The paper is the source of the method. The values are rietx's own, which the row makes clear. I did not check the paper. Tier 1 rests on the acceptance test and on `test_coincident_reflections_do_not_need_the_dense_route`. That test has six cases, dense and sparse. It checks the optimality conditions, the model value and the convergence reading against the dense route. | holds |
| 6. Dataset families | 19 captured steps; two other schedules in the test | One family by the text, and the captures also chose the value. That matters little for a cost setting. The two other schedules (half-decade steps, and stopping at 1e-6) reach the same active set and model value on a coincident and a nearly coincident pair. | holds |
| 7. What records that it fired | none given | None, as above. | holds |

The step back by one shift after a failed pass (`lm.py:1696-1700`) and the start from zero movement (`lm.py:1687`) are choices the table cannot see. Both end at an accepted step or the dense route. The start from zero picks the split, as the dense route's own small curvature did before.

Evidence that would change the verdict: a case where two schedules both settle but differ in model value or active set.

**`rietx.optimize.lm._BLOCK_PASSES` (evidence reworded, tier 1, value 16 unchanged)**

**weak**: the tier and value still hold, but the new sentence is wrong for the case it was added to describe.

No diff file was named. I compared the row with the copy in the main checkout, `/Users/yue/Code/rietx/src/rietx/_audit.py:7456`, which may lag origin/main.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "it chooses which route computes the constrained step" | Still true, now among three routes. The row omits a second use: every pass of the new route calls `_block_step`, so this cap also bounds each of those passes. | weak |
| 2. Kind of ambiguity | None stated; not required | First kind, arithmetic. | holds |
| 3. Case against acting | "an unsettled one takes lm._proximal_block_step, certified the same way" | Not the same way where two reflections coincide. There the unshifted check cannot run, and the route returns its own point on the tolerance test described above. | weak |
| 4. Case for acting | A pass is one factorisation, 0.05-0.08 s, against 3.7-4.6 s dense | Unchanged and sound. | holds |
| 5. Tier and source | Tier 1; `test_an_unsettled_block_step_is_the_dense_step_bit_for_bit` | The test sets the cap to 0, which disables the new route as well. It still proves the dense fallback. It says nothing about a cap that fails the first route and lets the new one succeed. | holds, with that limit |
| 6. Dataset families | 54 steps of two fits, "none fell back" | True of that user's data. The new docstring says "nearly every such solve took the dense route" on the P2₁2₁2₁ cell (`lm.py:1682-1684`). The row should carry both. | weak |
| 7. What records that it fired | none given | None, as before. | holds |

Two texts are now out of date. The comment at `lm.py:289-291` and the docstring of `_BlockUnsettled` (`lm.py:1481-1483`) still say the dense route comes next.

Evidence that would change the verdict: wording only. Say "certified the same way where the block factors, otherwise by its miss of the unshifted conditions", name the second use, and add the cell where steps do fall back.

**The warm start (`start`, `undamped_side`): not a row**

**weak**: it adds no hidden number, and the case for acting is stronger. It does carry three choices the table cannot see, and one contradicts its own docstring and has no test.

The convergence test solves an undamped step at each iteration. That solve now begins from the set of intensities the previous one left on their zero floor.

| Question | Author's answer | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the start moves no step the fit takes" (`lm.py:589`) | True by construction: the start is passed only when damping is above zero (`lm.py:729`), where the solve is read and never taken. It can still affect when a stage stops. The three choices are listed below. | holds |
| 2. Kind of ambiguity | none given | First kind, arithmetic. | holds |
| 3. Case against acting | "A dense A keeps the cold start because its shift is read per parameter" (`lm.py:1266-1268`) | Not so once a limit binds: see choice 3 below. | weak |
| 4. Case for acting | The last eight solves took "0.15 s of CPU against 0.72 s, to the same active sets" (`lm.py:1265`) | Sound, on one bench case. | holds |
| 5. Tier and source | none given (no row) | No constant to tier. `test_a_start_reaches_the_cold_answer` covers three guesses. `test_a_start_that_does_not_settle_is_the_cold_solve_bit_for_bit` covers the fallback. `test_the_undamped_solve_starts_from_the_last_ones_bounds` shows the fit visits identical points. | holds for the unconstrained solve |
| 6. Dataset families | `bigcell-pawley-120` | One case, enough for a cost claim. | holds |
| 7. What records that it fired | none given | None. No reported number should depend on it for a sparse matrix. The per-parameter `final_shift_over_esd` also reads this step (`least_squares.py:4456-4468`). It skips parameters with no esd, which by `forward.py:960-962` includes the members of an unresolved overlap. | holds |

**The three choices the table cannot see:**
1. **When to use it:** only above zero damping. This is what keeps the fit's path unchanged, and it is tested.
2. **What to do if the warm walk does not finish:** run again from cold with a full new budget (`bccg.py:516-517`).
   - One solve may now spend twice what `_PCG_BUDGET_PER_VARIABLE` allows, and that row does not say so.
   - Where the cold solve would have run out of budget, the warm one can finish. The reading then differs, in the more accurate direction.
3. **Which first guess the constrained solve gets:** the previous bounds replace the current step's own (`lm.py:929`), for a dense matrix as well as a sparse one.
   - Suppose one of two coincident reflections was held at zero last time. The block then factors, and all the intensity goes to the other. A cold start would split it differently.
   - A dense matrix is read per parameter, so its convergence reading could change and move the stopping iteration.
   - I derived this by reading the code and did not run it. The WP records no measured dense fit above 128 columns with a binding limit.
   - No test passes a warm start into a constrained solve. The warm-start fit test has no limits, and the constrained tests all use the cold bounds.

Evidence that would change the verdict: either pass `start` to the constrained solve only for a sparse matrix, or add a test that warm-starts a dense and a sparse constrained solve on a coincident pair and compares the convergence reading with the cold one.

*Gotchas.*
- The user's drivers and data are local (`~/rietx-local-data/largecell-capillary`). Only
  times, counts and ratios from them may be written here.
- A pickled step from that fit replays in a second, and is the quickest way to judge a change
  to the block route.

**Next:** the open task: let `_block_step` reuse a factor across its passes, as
`bccg._FaceFactors` does across faces, and time the user's Stephens fit. A proximal step there
takes 40-100 factorisations, and they are about two thirds of its time. If that does not bring
the step near a tenth, close the WP with the figure.

### 2026-12-20 — settled: measure Angle 7's one number first, and close at about 2× if it fails (ghostshift runner, decision-funnel batch)

The 2026-12-12 entry asked the maintainer whether to close at about 2× or to prototype Angle
7. No trigger sends that choice to him: the 3× target and the checklist line "put angles 5-7
to the maintainer" were written by Claude sessions, and speed against accuracy is Claude's
under Rule 5, *Arithmetic accuracy*. Landing Angle 7 itself would still be brought, since it
changes the method of every Pawley fit past 128 columns.

- **Settled by Claude under the maintainer's instruction of 2026-11-27 (WP-2317: "speed as
  fast as possible by any means necessary … leave room for exploring angles of attack"),
  checked blind.** The next session measures one number before building anything: the cost
  per evaluation of a warm-started bounded intensity solve (the observation the 2026-12-12
  entry names as the one that would flip its pick). If it costs about one factorisation per
  evaluation, Angle 7 is prototyped as a probe outside the default path. Otherwise the WP
  closes at about 2×, with Angle 7 recorded as untried and why.
- **The blind check changed the pick.** This session's author picked closing at about 2× at
  once. The checker picked the scoped measurement, and its reason rested on a ruling the
  author had weighed too lightly. The maintainer's bar is "as fast as possible", not 3×, so
  missing 3× decides nothing, and his instruction asks for untried angles to stay open. By
  the funnel's step 3 the author adopted the checker's pick. Alternatives weighed: close now
  at about 2×; keep the WP open with no work scheduled.
- **Next:** the measurement above, a fraction of a session.

### 2026-12-12 (8th session) — the remainder measured: no regrouping reaches 3×, and the next step is the maintainer's (ghostshift runner; PR #2199)

The large-cell Pawley bench now runs 1.8-2.0× faster than before this WP.
This session measured what is left of the 120° fit and looked for a change
that keeps the answer while cutting the time. None is worth taking. The
covariance's eigensolve cannot be swapped for a cheaper factorisation,
because the same eigensolve decides which parameters get no esd, and on
this bench that verdict sits at rounding level. The other candidates would
save under a tenth of the fit. Reaching 3× needs a change of method, and
the only one left, profiling the intensities out of the step (Angle 7), is
not estimated to get there either. So the WP asks the maintainer whether to
close at about 2× or to build Angle 7 as a probe first. No code changed.

*Measured* (macOS arm64, worktree `.venv` `[dev]`, compiled tier on; the
machine was shared with other runners, load 5-65, so wall clock is loose).
- **Whole fits**, today's main (eb3fca424) against the tree before this
  WP's first speed change (9f3dd5542, main just before PR #1878),
  interleaved, three rounds, through the suite lock, load 5-17:
  - 120°: 14.57-15.57 s → 7.61-8.29 s, 1.8-2.0×.
  - 90°: 3.99-4.43 s → 2.64-3.23 s, 1.2-1.7×.
  - The answer moved for reasons outside this WP: Rwp 0.029987 → 0.029477
    at 120° and 0.030882 → 0.030507 at 90°. Main has merged two weeks of
    other work in between (WP-2368's Pawley background build among it), so
    the ratio is main's, and this WP's share is the 7th session's and
    earlier entries'.
- **Split of the 120° fit**, one profiled run of 7.89 s (`cProfile`, under
  the lock):

  | part | time | calls |
  |---|---|---|
  | box step (`bccg.projected_cg`) | 2.5-2.9 s | 50 solves, 152 sparse factorisations |
  | covariance `eigh` | 1.26 s | 8 at 1 575-1 583 columns |
  | Jacobian | 0.94 s | 48 |
  | sparse normal equations | 0.82 s | 42 (0.37 s numeric product, 0.27 s its symbolic phase) |
  | equilibrated normal matrix, pseudo-inverse product | 0.31 s, 0.19 s | 8 each |

  The 8 eigensolves are 6 covariance solves over the 5 stages (two at
  1 583 and two at 1 579 columns) and 2 of the background band's esd
  (`background_band.background_esd`, data rows alone, so a different
  matrix). Which solve the sixth covariance is was not traced.
- **The covariance matrices.** The 8 equilibrated normal matrices, captured
  from the fit, have condition numbers 3.3e10 to 1.6e15. The last
  covariance's matrix, and the last background band's, each has one
  eigenvalue cut, 1.7e-14 against a cut of 2.55e-14
  (`PINV_RCOND`·|λ|max), so the discard verdict on this bench sits within a
  factor of 1.5 of rounding.
  - A dense Cholesky inverse is 5-8× cheaper than `eigh` plus the
    pseudo-inverse. It differs from it by 4e-7 to 8e-4 relative in an esd.
    Its backward error, about n·ε·‖E‖ ≈ 1e-11, is far above the cut, so a
    factor that succeeds cannot show that no eigenvalue lies under it.
  - `eigvalsh` first, then Cholesky where nothing is cut, keeps every
    verdict on these 8 matrices. It costs 0.35-0.65 s against 0.55-0.90 s
    for `eigh` at load 20, and adds an `eigvalsh` where a direction is cut.
    Scaled to the profiled run that saves about 0.2-0.3 s, 3 % of the fit,
    and moves every fit's esds at rounding level.
- **Active sets between box-step solves.** Of the 1 569 intensities,
  476-782 sit on their zero floor in a solve. Consecutive solves change a
  median 24 of them (0 to 675), and only 5 of 46 change none. This is the
  measurement behind Angle 7's estimate below.

*The question for the maintainer* (also in the PR body).
1. **Source.** WP-2315's checklist item "Put angles 5-7 to the maintainer
   only if 0-4 miss the target", written by a Claude session; the 7th
   session's Next 2. This session (a ghostshift runner) did the measuring.
2. **The decision.** Close WP-2315 at about 2× on the large-cell Pawley
   bench, or first build Angle 7 as a probe to measure. The trigger is the
   WP's own: the target is missed, and Angle 7 changes the method of every
   Pawley fit past 128 columns.
3. **Why it matters.** A Pawley fit refines one intensity per reflection
   beside the cell and profile. On a large cell that is about 1 600
   intensities, and each least-squares step solves for all of them with
   their zero floor held. The WP's target was a fit 3× faster than before.
   Angles 0-4 (cheaper solves of the same step) reached 1.8-2.0×. What
   remains is spread over the box step (about a third), the covariance (a
   sixth), the Jacobian and the normal equations (a ninth each). If we
   choose badly, a person fitting a large cell waits about 8 s where 5 s
   was hoped for, or a session is spent on a method change that does not
   pay. Importance: minor.
4. **Aim.** Speed for people fitting large cells in Pawley mode, the
   structure-free method rietx leads with (Rule 5), at the other codes'
   accuracy.
5. **Options.**
   - (a) Close at about 2×. Optionally take two small regroupings first:
     reuse the sparse normal matrix's symbolic structure for a stage, and
     write the intensity columns straight into it. Estimated 0.5-0.8 s
     (6-10 %), every large Pawley fit moving at rounding level. Reversible.
   - (b) Build Angle 7 as a probe outside the default path, then bring the
     method change with numbers. Angle 7 is variable projection: least
     squares over the cell and profile only, with the intensities solved
     (bounded at zero) inside every residual evaluation. About one session.
     Nothing changes for users until a second decision.
   - (c) Do nothing: the WP stays open with no next step.
   - Dropped: Angles 5 and 6 act only when a step crosses a width row, and
     this bench crosses none (Angle 6 was dropped on 2026-11-28).
6. **Practice.** Not checked for this decision. From recall, labelled so:
   TOPAS, GSAS-II and FullProf refine Pawley or Le Bail intensities jointly
   or by Le Bail's iteration. None is known to profile them out. The
   project's own record says profiling out a linear block cannot save an
   evaluation and buys a smaller step, and that a bounded block loses even
   that once a bound is active (root CLAUDE.md invariant, WP-1125).
7. **Recommendation.** (a), without the two regroupings. Lean. The crux is
   whether Angle 7 removes the box step's cost or moves it. With 476-782
   intensities on their floor and a median 24 changing between solves, each
   evaluation under Angle 7 would walk a similar active set, so the bounded
   solve's 2.5-2.9 s moves into the evaluations rather than going. Angle 7
   would remove the normal equations and part of the Jacobian, about 1.2 s.
   That gives an estimated 6.5 s, about 2.3×, which is not measured. The
   regroupings buy under a tenth and re-pin goldens for it. (b) loses on
   that estimate. One observation would flip the pick: a probe showing that
   a warm-started bounded intensity solve costs about one factorisation per
   evaluation, which would put Angle 7 near 3×.

*Settled by Claude* (blind check: agreed on S1 and S3, and leaned the
other way on S2, which therefore joins the question above as option (a)'s
variant).
- S1. The covariance keeps its `eigh`. Grounds: measurement and R0 (a
  regrouping must keep the reported verdict, and a Cholesky inverse cannot
  certify the cut). Alternatives: Cholesky with an `eigh` fallback; the
  measured `eigvalsh`-then-Cholesky route (about 3 % of the fit, every
  fit's esds moving at rounding level); another eigen driver.
- S3. The Tests item stays open. Grounds: it gates the final tree, and main
  has changed the Pawley path since the 7th session's full suite.
  Alternative: tick it on the 12-09 run.

*Gates.* No code changed, so no test suite ran (root CLAUDE.md: the full
suite only where a change could move a measured number). The nightly full
job has been red since 2026-12-09 on setup errors in unrelated tests, so it
does not confirm the Tests item either.

*Next.*
1. The maintainer's answer to the question above.
2. On (a): re-run the FAP.XRA and NAC Pawley acceptance on the final tree,
   tick the Tests item, close the WP, and move its narrative to the release
   record. On (b): a probe of Angle 7 on `bigcell-pawley-120`, starting
   with the warm-started intensity solve's cost per evaluation.

### 2026-12-09 (7th session) — the box step reuses its factor across faces (ghostshift runner; PR #2139; handover finished by a second runner)

On the large-cell bench, which never crosses a width row, half the fit was
the ordinary bounded step. That step finds which intensities sit on their
zero floor by walking from face to face, and it refactored the whole free
intensity block at every face, though each face fixes only one or two
intensities. A face inside the last factored one is now solved through
that factor plus a small correction for the intensities it holds. The
step's line search also stopped paying a full matrix product per trial.
The walk visits the same faces and returns the same steps to rounding. The
120° bench fit went from 14.7-15.4 s to 7.7-8.0 s, with its answer unchanged
to 2.5e-7 esd. The 3× target is still missed. What remains lies mostly
outside the step: the covariance eigensolve, the Jacobian and the normal
equations.

*Done* (commits 8d862f7b3, add39aabd, 884e8093f).
- `bccg._FaceFactors` / `bccg._Restricted`: a face whose free set the last
  factorisation covered is solved through it and the held variables' Schur
  complement (Gill, Murray, Saunders & Wright 1990). A shifted factor is
  never reused. A reused factor whose CG misses its floor within
  `_RESTRICTED_PRODUCTS` (10, tier 1, audit row), or meets a flat
  direction, is dropped and the face refactored in place.
- `bccg._projected_search`: each Armijo trial's sᵀHs comes from one H·w and
  H's block on the variables clipped at β = 1.
- Tests in `tests/test_bccg.py` (6 added, 8 cases): the restricted solve
  against the face's own factor, reuse against refactoring every face,
  a cap of 0, caps 5 and 40 at λ = 1e-6 and 0, a shifted factor, and the
  search against a per-trial product.

*Measured* (macOS arm64, `[dev]`, compiled tier on; machine shared with
other runners, load 8-20, so wall clock is loose).
- The 50 captured box-step solves of `bigcell-pawley-120`: 1 072 sparse
  factorisations → 152, the same active set in every solve, steps to 4e-11
  of their largest component. Caps 3, 5, 10, 20, 40: 174, 157, 152, 151,
  148 factorisations. The search change was bit-identical there, and the
  walk took 6.20 s against 8.22 s (two interleaved passes).
- Whole fits, main (archive of 96cd174eb) and branch interleaved, three
  rounds: 90° 3.72-4.86 s → 2.67-2.93 s; 120° 14.67-31.13 s → 7.65-17.73 s
  (the two unloaded rounds: 14.67, 15.44 → 7.65, 8.02). Same iterations
  per stage, Rwp equal to 10 digits, the 15 refined parameters within
  2.5e-7 esd, esds within 8e-8 relative.
- Remainder of the 120° fit (one profiled run): box step ~3 s, covariance
  `eigh` ~1.1 s (12 dense calls at 1 583 columns), Jacobian ~1 s, normal
  equations ~0.9 s, residual evaluations the rest.

*Tried and dropped.* The 6th session's flipped-sign guesses on the box step
settled 28 of 50 solves; 22 oscillated to the cap (an overlapping-peak
block is not an M-matrix), 1 284 factorisations. Bertsekas's projected
Newton: 1 266, 12 unsettled at 60 iterations.

*Review.* `/code-review high --fix`: five findings, all fixed (a budget stop
no longer discards its face's direction; a failed reuse refactors in place;
CSR slicing; two docstrings now say what is exact and what is to rounding).
Generality judge: the cap row and the fallback chain **weak** (the row
claimed both solves exact to rounding; a stall through a reused factor was
accepted). Fixed: the row reworded, a stall refactors,
`test_the_reuse_cap_moves_cost_alone` added. The search **holds**; its open
gap is a hypothesis: cancellation when a trial is clipped to |w|/|s| ≥ 1e5,
untested. The judge's other evidence ask is the FAP.XRA and NAC Pawley
acceptance runs, which the full suite covers.

*Settled by Claude* (blind check agreed on A-D, refined E): A, verified
under R0 as the same problem regrouped (alternative: a change of method);
B, the cap at 10, tier 1 (alternative: 20, or tier 3); C, keep the search
change (alternative: drop); D, drop both active-set alternatives;
E, angles 5-7 are not brought now. Angles 5-6 act only on crossings, which
the bench has none of. Angle 7 (profiling out the intensities) is the
remaining change-of-method angle and would cut the step and the normal
equations. Brief it only after the R0 moves on the covariance and the
Jacobian, and check it against "changes what a default does for every user".

*Gates* (a second runner, same day; worktree `.venv` `[dev]`, macOS
arm64).
- Fast selection on 884e8093f: 17 419 passed, 497 skipped, 31 xfailed.
  The six added tests cost 0.27 s together (`tests.added_test_times`).
- Full suite on origin/main (a8988d7b0) merged in, through `serial.py`:
  18 566 passed, 509 skipped, 49 xfailed, 1 xpassed, 46 min. The NAC
  Pawley acceptance (both tiers) and FAP's Pawley-past-the-BVLS-cut test
  passed. An earlier run is not quoted: it overlapped a broken shared
  matplotlib font cache, and its 23 errors were the manual build's 300 s
  runaway guard.
- `tests.reader_output`: exit 0, printout unchanged. CI's lint steps,
  Vale included: clean, Vale 0 errors (its warnings are on pages this
  branch does not touch). Audit delta: one row added, tier 1.

*Next.*
1. The covariance `eigh` on a Pawley block (1.1 s of the 120° fit), then
   the Jacobian and the normal equations, each under R0.
2. Brief Angle 7 (profiling out the intensities) to the maintainer only
   after those, as a change of method.

### 2026-12-04 (6th session) — a failed block pass takes its flipped signs as the next guess (ghostshift runner; PR #2001)

The shift test solves an undamped step at every iteration, and on a large
Stephens Pawley fit that step crosses the strain cone. The 5th session's
block route solved it, but each call then spent most of its time checking
which intensities sit on their zero floor. It walked to the answer one
face at a time, refactoring the intensity block at each face. The next
guess is now read straight off the failed check: an intensity that went
negative is held on its floor, and a held one that wants to rise is freed.
On the user's 41° Stephens fit the constrained step went from 7.0 s to
2.7-3.3 s and the fit from 20.6-21.0 s to 16.4-18.4 s. Every step and the
fit's answer are bit-identical to main's.

*The lead was not the cause.* The 5th session's *Next* 2 read the cost as
shifted factorisations and proposed reusing the box step's factor. Traced on
current main (macOS arm64, `[dev]`, compiled tier on), no factorisation was
shifted. Each λ = 0 call ran 2-3 block passes, and every failed pass handed
its re-check to `bccg.projected_cg` from the Cauchy point. That walk
refactored the free intensity block (about 1 200 columns) at every face, 4-12
times a re-check. One call took 6-29 sparse factorisations, most of its
time. A warm start from the guess, with its factor handed in, cut one call
from 26 to 11 factorisations and lengthened another from 6 to 11. Clipping
the guess fixes the variables its face solution overshoots, and the CG then
frees them again one face at a time. It was dropped.

*Done.*
- `lm._block_step`: where a pass fails by more than a rounding, the next
  guess holds each free variable that left its box on the bound it crossed
  and frees each held one whose gradient points inward. This is the
  primal-dual active set strategy (Hintermüller, Ito & Kunisch 2002, SIAM J.
  Optim. 13, 865-888), one factorisation a pass. The projected CG still
  takes a failure within rounding (certifying as before) and any guess the
  flips have tried already. Certification is unchanged: an exact read of
  the signs, or the CG's same active set within `_POLISH_FEASIBLE` and
  `_POLISH_STATIONARY`.
- `lm._BLOCK_PASSES` 4 → 16, with its audit row rewritten. A pass costs one
  sparse factorisation (0.05-0.08 s at 1 655 columns), the dense fallback
  3.7-4.6 s, so the cap is a cost bound. At 4, 8 of the 12 captured calls
  would fall back; the one timed that way took 26 s on a loaded machine.
- Test `test_a_failed_guess_is_followed_by_its_flipped_signs` (6 cases):
  several passes, no projected CG, the dense step's active set and step to
  1e-9. It fails on main, where every failed pass calls the CG.

*Measured* (macOS arm64, `[dev]`, compiled tier on; "main" is an archive of
`origin/main` at c3a95a054 run from this venv; timed runs interleaved under
the shift's suite lock).

| the user's fit 2 (Stephens) | main | branch |
|---|---|---|
| 5-41°, fit (3 runs each) | 20.6-21.0 s | 16.4-18.4 s |
| widths stage, 13 it both | 13.2-13.3 s | 8.8-10.9 s |
| constrained step, 24 calls | 7.03-7.07 s | 2.68-3.32 s |
| of which the 13 at λ = 0 | 4.88-4.90 s | 1.71-2.10 s |
| 5-30°, fit (2 runs each) | 3.52 s | 2.91 s |
| constrained step, 30 calls | 1.23 s | 0.60-0.61 s |

- Every run's Rwp, χ² and refined parameters are bit-identical to main's,
  at both ranges. On 12 captured calls (8 at λ = 0) the block step is
  bit-identical to main's, and both agree with the dense route to
  7e-15-1.8e-10 of the step.
- Passes per call, uncapped, over the 54 constrained calls of both fits:
  2-7, none unsettled. Re-run at the cap of 16, the same calls took 2-7
  passes, no CG re-check and no dense route. Main's calls took 2-3 passes,
  each failed one with a CG walk.
- Probe 1 (WP-2317's invented structure) now crosses the Γ_L rows 6 times
  at 90° and 120°, against 28 and 31 before WP-2317's cone work. Its
  constrained step took 0.26 → 0.14 s at 90° and 0.90 → 0.43 s at 120°.
  The Rwp agrees to the six digits printed and the iterations per stage
  are the same. FAP.XRA's `index_pattern` validations cross nothing.
- What is left: the widths stage is 8.8-10.9 s of the fit, the constrained
  step 2.7-3.3 s of it. WP-2317's cone work had already taken this fit from
  75-80 s to about 21 s, and the stage from 117 iterations to 13.
- On the synthetic nearly coincident pairs at λ = 0 of the test file, the
  flips oscillate, so three of the four pair cases spend up to 16 passes and
  then take the dense route. Main took the dense route there after two
  passes. The extra cost is up to 16 factorisations a call, on a case no
  real fit has produced.

*Tests* (worktree `.venv`, `[dev]`, macOS arm64).
- Fast selection (`-m "not slow"`), on the branch before the review's
  fixes: 16 666 passed, 480 skipped, 31 xfailed, 0 failed. The one added
  test (6 cases) took 0.16 s in that run's junit. The review then added
  `test_a_guess_the_recheck_returns_to_is_not_solved_again` (2 cases).
- Full suite on main (at 2919f942c) merged into the branch: 17 663 passed,
  491 skipped, 49 xfailed, 1 xpassed, 0 failed. No golden or acceptance
  test was edited, so no pinned number moved.
- `tests.reader_output`: unchanged against the merge-base (exit 0).
- CI's lint steps run locally on the merged tree: ruff, the tutorial
  format check, Vale (0 errors; its 299 warnings are on lines this branch
  did not touch), skill caps, skill surface, audit delta, code references
  and rulebook limits all exit 0.

*Review.* `/code-review high --fix` found six things and fixed four.
- A guess the projected CG returned to was solved again, and the passes then
  cycled to the cap. A repeated guess now raises at once, and the dense
  route takes the step. On two synthetic λ = 0 pair cases the probe found
  one repeated pass each before the fix. A test covers both.
- The `_block_step` docstring now lists that raise. `_BLOCK_PASSES` carries
  its *Chosen* tag. A test spy was renamed.
- Declined: the oscillation cost on synthetic pairs (recorded above), and
  the entry's placeholders (filled here).

*Generality* (the `generality-review` judge, on the branch before the
fixes below; summarised).
- `lm._BLOCK_PASSES`, tier 1: **holds**. Every outcome is a certified step
  or the dense route's, so the cap moves only cost. The row said "a pass is
  one sparse factorisation", which holds only for a flipped pass, since a
  pass handed to the CG walks 4-12 more. One family measured. *Fixed:* the
  row and the code comment now name both costs.
- The flipped-sign next guess and its fallback chain: **holds**.
  Certification is unchanged. Hintermüller, Ito & Kunisch's convergence
  result covers M-matrices, and a Pawley block with overlapping peaks has
  positive off-diagonal entries, so the theory guarantees nothing here. The
  synthetic cycling is that gap, and it costs time only.
- `_POLISH_FEASIBLE`, `_POLISH_STATIONARY`, tier 3: **weak**. Their rows
  missed the new routing use. *Fixed:* each row now names it, and that no
  failure on the 54 measured calls fell inside the window.
- Record field: nothing records the route or the passes (all three items).
  As in the 5th session, no answer depends on it, so none was added.

*Not generalised.*
- The box-only step (`_solve_step`'s projected CG) keeps its Cauchy start
  and its refactoring walk. It is the same walk on a different problem, but
  changing it moves every large Pawley fit's arithmetic, and no fit measured
  here was slow in it.
- An oscillating flip sequence is not detected before the cap, only an
  exact repeat. No real call oscillated.
- The `### Inherited` note (the cone stays) is still true and was kept.

*Settled by Claude* (for blind review):
- Solve the λ = 0 cost in the re-check rather than by reusing the box
  step's factor, which the 5th session's *Next* proposed. Grounds: the
  trace above; no factorisation was shifted, and the box step's factor is
  over a different free set. Alternative: the proposed reuse.
- Verify it under R0 as the same problem solved another way. Grounds:
  certification is unchanged, and steps and fits came out bit-identical.
  Alternative: judge it as a change of method.
- `_BLOCK_PASSES = 16`, tier 1. Grounds: the measured 2-7 passes, and a
  cost bound (16 passes cost about a quarter of one dense fallback).
  Alternative: 8, nearer the measured maximum.
- Keep the projected CG for rounding failures and repeated guesses.
  Grounds: certification by the CG's agreement within rounding is the
  reviewed rule, and a repeat is where the flips cannot progress.
  Alternative: certify rounding failures on the tolerances alone.

*Next.*
1. The 3× target on `bigcell-pawley-120` is still untouched: that case
   crosses no row, so its cost is the box step and the Jacobian.
2. NAC's 2224-reflection candidate on the complete factor, once a candidate
   cache exists (the 5th session's *Next* 4).

### 2026-11-30 (5th session) — the constrained step solves the rows in the columns they reach (ghostshift runner; PR #1903)

A Stephens strain fit on a large Pawley block was slow because of one step.
Whenever a trial step crossed the strain cone, the driver solved the step
again densely, over every intensity and its zero floor. On the user's case
that cost about 4 s a call and 95 % of the fit. The cone rows reach 7 of
1 655 columns. The step now solves the intensities through the sparse factor
the box step already uses, and solves the rows in those 7 columns. It is the
same problem solved another way. Every captured step agrees with the old one
to 3e-11 of its size, and the fits take the same iterations to the same
answer. The user's Stephens fit over 5-41° went from 788-835 s to 75-80 s,
against GSAS-II's 103 s on the same protocol. A stop request is now read
inside that step too. One question goes to the maintainer: whether the cone
stays inside the step at all. The brief is below.

*The case.* As the 4th session's: the user's large-cell two-phase
capillary case. Fit 1 refines background, zero, cell, then `lor_size` and
`lor_strain`. Fit 2 adds a Stephens block on the first phase. The data are
unpublished and the drivers are local. Only times, counts and ratios from it
are on the tree.

*Measured first* (the old route, timed stage by stage offline on steps
captured from fit 2; macOS arm64, `[dev]`, compiled tier on):

| | 5-30°, 742 columns (4 steps) | 5-41°, 1 655 columns (4 steps) |
|---|---|---|
| box rows (intensity floors) | 714 | 1 627 |
| cone rows, columns they reach | 936, 7 | 2 170, 7 |
| intensities on their floor | 211-227 | 419-440 |
| cone rows active | 1-2 | 1-2 |
| one call | 0.35-0.38 s | 3.9-4.7 s |
| first `nnls` | 0.28-0.30 s (78-80 %) | 3.39-3.87 s (82-87 %) |
| `eigh`, G·E⁻¹, polish, second `nnls` | 0.03, 0.004, 0.02, 0.02 s | 0.23-0.32, 0.05-0.07, 0.15-0.22, 0.14-0.17 s |

- The plan's hypothesis held. The cost is `nnls` walking the hundreds of
  intensities held on their floor. Pruning the box rows to the variables on
  or near a bound (Angle 1) keeps every one of those rows. So Angle 3 was
  built first, and Angles 0-2 were not built (task note).

*Done.*
- `lm._trial_step` hands its cancel check to `_solve_constrained_step`, which
  reads it after `eigh`, after G·E⁻¹ and before each `nnls`. It is a sibling
  of #1231. One call took 3.7-4.6 s here, and a stop waited it out. An unset
  check leaves the step bit-identical (tested).
- Angle 3 (`lm._block_step`). Above `BVLS_MAX_COLUMNS`, given the box-only
  step's active set, the free columns no row reaches are solved through their
  complete factor (`bccg._sparse_factor`, no shift). The rows are then solved
  by the dense route over the Schur complement in the columns they reach.
  The guess is certified by an exact read of the eliminated block's
  optimality conditions: free variables inside the box, held ones' gradients
  pointing out. Where a sign fails, the projected CG solves that block at the
  chosen point, and the same active set certifies too. Otherwise the CG's
  answer is the next guess. After `_BLOCK_PASSES` (4) guesses, or on a free
  block that is not numerically positive definite, the dense route takes the
  step, bit for bit. The dense route's body moved into
  `_least_squares_inequalities` with its arithmetic unchanged.
- `LinearInequality._support` caches the columns a block reaches.
- Tests (`tests/test_lm_solver.py`). The block step equals the dense step to
  rounding on a Pawley-shaped problem (164 overlapping peaks, about half on
  their floor, 12 rows on 4 profile columns), dense and sparse, at λ = 0,
  1e-3 and 0.1. An unsettled block step is the dense step bit for bit. The
  constrained step reads the cancel. Breaking the Schur complement's sign
  fails two of the six block cases; in the other four the active rows pin
  the profile columns.
- `_audit.py`: `lm._BLOCK_PASSES`, tier 1 (it chooses the route, never the
  step).
- WP-2317's cone task now points here for the step's cost (the plan's
  bookkeeping). Commit 894a3ec2d's ruling text was already on main.
- The user ruled on 2026-11-30 that the case's cell identifies it, rounded
  or not. Every prose mention of it on the tree now reads "a large cell":
  this WP, 2314, 2316, 2317, 2017, 2062, ROADMAP, the bench script's
  comment, `tests/data/README.md` and a test docstring. The two probe
  scripts' synthetic cells (`2316-probe/diag_gap.py`,
  `2317-probe/probe1_bigcell.py`) are code, and were left for the lead.
- The Inherited section is gone. Both of its notes came from WP-2317. The
  sparse fit's loss was fixed by the 4th session, and the Stephens step is
  this session's subject.

*Measured* (macOS arm64, `[dev]`, compiled tier on; "main" is an archive of
`origin/main` at 3afd015d9 run from this venv; every timed run under the
shift's suite lock, two rounds, interleaved):

| fit 2, 5-41° | main | branch |
|---|---|---|
| background | 2 it, 0.84-0.86 s | 2 it, 0.89-0.96 s |
| zero | 7 it, 1.12-1.19 s | 7 it, 1.18-1.28 s |
| cell | 25 it, 5.08-5.38 s | 25 it, 5.51-5.75 s |
| widths | 117 it, 781-827 s | 117 it, 68.3-71.6 s |
| of which the constrained step (199 calls) | 747-791 s | 34.8-36.4 s |
| fit | 788-835 s | 76-80 s |

| fit 1, 5-41° | main | branch |
|---|---|---|
| background | 2 it, 1.05-1.06 s | 2 it, 1.03-1.10 s |
| zero | 7 it, 1.48-1.50 s | 7 it, 1.53-1.54 s |
| cell | 19 it, 5.08-5.18 s | 19 it, 5.06-5.09 s |
| widths | 12 it, 4.89-5.00 s | 12 it, 4.91-4.95 s |
| fit | 12.9-13.2 s | 13.0-13.1 s |

- Fit 1 crosses no row, and its answer is bit-identical on both.
- Fit 2: Rwp agrees to 5e-8 of its value, every refined parameter to 3e-5
  of its esd. Fit 2 at 5-30°: main 67.9-69.6 s, branch 9.7-9.8 s, the
  widths stage 112 iterations on both. Its constrained step took
  62.1-63.8 s against 3.9 s, and the parameters agree to 2e-5 esd.
- At fixed parameters (R0's check), on the eight captured steps, the block
  step agrees with the dense step to 1.2e-14-2.8e-11 of the step's largest
  component, and its model value to 1e-12. On two steps one intensity is
  held on its floor by one route and sits there free in the other. The block
  step took 0.006-0.066 s at 742 columns and 0.18-0.65 s at 1 655.
- The fallback never fired. All 1 293 constrained steps in seven branch fits
  settled, and the captured steps took one or two passes. No `nnls`
  iteration cap was hit either. After the review's fixes (*Review*), four
  more branch fits settled all 746 of their steps, with answers bit-identical
  to the runs above: 5-30° in 9.1 s (two runs), and 5-41° in 74.8-78.7 s
  interleaved with main's 796.6 s. Across both sets main took 788-835 s
  (three runs) and the branch 75-80 s (four).
- What is left of the step at 41°: 84 of its 199 calls are at λ = 0 (the
  shift test's undamped step) and take 25.5 s, 0.30 s each, mostly in the
  projected CG's shifted factorisations. The 115 damped calls take 11.0 s.

*Measurement 2, the cone and the iteration count* (one run each; "without"
drops the cone rows from the driver, a probe only):

| widths stage of fit 2 | with the cone | without the cone | fit 1, no block |
|---|---|---|---|
| 5-30° | 112 it, `slow_descent` | 81 it, `exhausted_fp64` | 12 it |
| 5-41° | 117 it, `slow_descent` | 75 it, `ftol_runs` | 12 it |

- With the cone the fit reports `CONSTRAINT_ACTIVE` and `STAGE_SLOW_DESCENT`.
  Without it `STEPHENS_STRAIN_NOT_POSITIVE` fires. Some reflections' strain
  variance went negative, and their width sits on the clamp. Rwp falls by
  2.5 % and 2.2 % of its value, which is evidence for neither (an Rwp
  comparison).
- No step fell back to the shortened step, so there is no τ to report.
- So the cone binds at the answer and costs iterations as well as the step.
  A cheaper step cannot change the count. Without the cone the 41° fit took
  36.5 s.

*Decision for the maintainer: keep the Stephens cone inside the LM step, or
drop it.*
1. **The decision.** Whether a Stephens anisotropic-strain fit keeps σ² ≥ 0
   at every reflection inside each step, or lets it go negative and reports
   it afterwards, as GSAS-II and TOPAS do. Trigger: it changes what a default
   does for every Stephens fit.
2. **Why it matters.** Stephens' model gives each reflection a strain
   variance σ², a quadratic in up to 15 coefficients. A variance cannot be
   negative, so rietx's driver holds σ² ≥ 0 as one linear row per
   reflection inside each step (the "cone"). Where the data pull a
   reflection's σ² below zero, the fit stops on that face. On this case the
   walk along it took 117 iterations against 75 without it. Without the
   cone those reflections get zero anisotropic width (a clamp), and the
   fit's Stephens numbers are not quotable. The guard says so. A user would
   see a fit about twice as fast that carries a warning, against one that
   is physical everywhere. Importance: moderate.
3. **Aim.** Speed at the accuracy the other programs' users already accept
   (Rule 5), for anyone refining Stephens strain.
4. **Options.**
   - A, keep the cone (nothing changes). Fit 2 at 41° takes 75-80 s, under
     GSAS-II's 103 s. Every σ² ≥ 0, and `CONSTRAINT_ACTIVE` names the rows.
   - B, drop the cone from the LM step, and let the existing guard report
     the clamp. Fit 2 took 36.5 s (one probe run), 75 iterations. Every
     Stephens fit whose cone binds at its answer would change answer; which
     pinned tests have one was not checked. CLAUDE.md's invariant on the cone
     is amended. Reversible.
   - Dropped: a switch for the cone, a setting no user has asked for.
5. **Practice** (`docs/practice.md` § Stephens anisotropic strain, from
   #1901 and WP-1467, checked in source or docs there). GSAS-II 5.8.4 takes
   the square root of the sum unconstrained. TOPAS's shipped macros clamp
   with `Max(mhkl, 0)`, and one takes `Abs()`. Neither reports it. FullProf
   was not checked. No program surveyed holds the cone; rietx alone does.
6. **Recommendation.** A, a lean. The crux is whether a further 2× on fits
   whose cone binds is worth returning strain numbers that sit on a clamp.
   Angle 3 already made this case faster than GSAS-II, so the speed reason
   for B is mostly gone, and B's answer is the one the guard calls not
   quotable. What would flip it: Stephens fits whose cone binds turning out
   to be mostly exploratory, where a quick flagged answer serves the user.
   That part is a value judgement.

*Measurement 3, which fits cross a row* (branch, one run each; the joint and
user-tie cases skipped, as the lead asked):

| case | free columns | crossings | constrained step |
|---|---|---|---|
| the user's fit 1, 5-30° and 5-41° | about 740, about 1 650 | 0 | 0 |
| the user's fit 2, 5-30° | about 740 | 174 (cone) | 3.9 s of 9.7 s |
| the user's fit 2, 5-41° | about 1 650 | 199 (cone) | 35-36 s of 75-80 s |
| `bigcell-pawley`, `bigcell-pawley-120` | 892-1 583 | 0 | 0 (fits 2.9 s, 6.4 s) |
| FAP.XRA Pawley, 11-BM NAC Pawley | 212-300 | 0 | 0 |

*Measurement 4, #1902's leftovers.* NAC Pawley, five interleaved rounds:
before #1902 (an archive of 746b1452a) 1.9-2.1 s, main 2.0 s, the same
iterations per stage (2, 24, 13, 6, 6), Rwp 0.126203. #1902 did not slow it.
The earlier 3.4-4.7 s ranges were a busier machine. NAC's 2224-reflection
monoclinic candidate was not re-run. Its candidate cache (WP-2011 probe 11's
`nac_checked.json`) is not on this machine, and rebuilding it is a
`preset="full"` indexing run.

*Tests* (worktree `.venv`, `[dev]`, macOS arm64; main had not moved, so
the branch is the merged tree).
- Fast selection (`-m "not slow"`): 16 104 passed, 468 skipped, 30 xfailed,
  1 failed. The failure was `test_audit_delta.py::test_the_reader_agrees_with_the_import`,
  which compares `_audit.py` on disk with the module imported at the run's
  start. The judge's text fixes landed mid-run. Re-run on the final tree,
  `test_audit_delta.py` and `test_audit_table.py` pass (39).
- Added: four tests in `tests/test_lm_solver.py`, 3.96 s together (16
  cases). Passed plus failed is 16 105, 16 more than the 4th session's
  16 089 at the same 468 skips: exactly the added cases.
- Full suite, on the final tree after the privacy edits: 17 075 passed,
  480 skipped, 47 xfailed, 1 xpassed, 0 failed. Every golden and acceptance
  test passed at its pinned number. None was edited, so no pinned number
  moved.
- `tests.reader_output`: unchanged against the merge-base (exit 0).

*Not generalised.*
- Angles 0-2 (superseded, task note).
- The joint and user-tie row kinds were not measured. They reach the same
  step, so the block step serves them unchanged.
- `_pad_inequalities` still stores each width block dense over every column,
  and `crossed` reads it twice an inner step. No fit measured here has a
  width row that crosses.
- Below `BVLS_MAX_COLUMNS` the dense route stays. There it cost 42-70 ms at
  343 columns (WP-1938), and a Rietveld fit has no intensity block.
- The λ = 0 calls (above) were left as they are.
- A Rietveld stage over 128 columns with a binding row also takes the block
  route. No fit or test measured here has that shape.
- Nothing records that a step fell back to the dense route.
  `LMOutcome.n_truncated` counts only the shortened step. A fit that fell
  back on every step would be about 10× slower and say nothing. Every
  measured fit settled every step, so no field was added (DESIGN-RULES
  Rule 4).

*Generality* (the `generality-review` judge, on the branch before the
fixes below).
- `lm._BLOCK_PASSES`, tier 1: **weak**. The tier holds, since every outcome
  is a certified step or the dense route's. The row's evidence was stale. It
  named the projected CG's agreement as the certificate, which the review
  fix withdrew, and it said the count never moves the step, where the
  routes agree to rounding (3e-5 esd on refits). The evidence now names the
  exact sign read and the `_POLISH_*` window, and quotes the agreement.
- The fallback chain in `_solve_constrained_step` (not a row): **holds**.
  Every link falls toward an exact route. Its gaps are the two in *Not
  generalised* above. The docstring's agreement numbers predated the review;
  they now match *Measured*. `BVLS_MAX_COLUMNS`'s row now names its third
  use.
- `_POLISH_FEASIBLE`, `_POLISH_STATIONARY` in the re-check: **weak**. The
  rejected failures sit five or more decades above both, and either outcome
  is bounded. The rows recorded only the polish's use, and the floor of 1
  on the step's scale was unstated. Both rows now name the second use, and
  the code comment names the floor (`LinearInequality.violated`'s). The
  accepted breaches were not measured, which the rows say. The judge's other
  suggestion, the dense polish's own scale in place of the floor, would
  change code after the timed runs and was not taken.

*Review.* `/code-review high --fix` found three defects in the block step,
each reproduced on a synthetic case before it was fixed.
- The projected CG's agreement with a guess certified it whatever the
  guess's own face solution did. The CG stops at a tolerance, so on nearly
  coincident peak pairs at λ = 0 it agreed with face solutions 1e2-1e7
  outside the box, and with held intensities whose gradient pointed into the
  box at 1e-3 of the gradient's size. An agreed guess is now taken only where
  its breach is within the dense polish's own tolerances (`_POLISH_FEASIBLE`,
  `_POLISH_STATIONARY`); otherwise the dense route takes the step.
- An `nnls` cap on the reduced problem skipped the dense route and took the
  shortened step. It now falls through to the dense route.
- A regression test with near-coincident pairs at λ = 0, dense and sparse:
  8 of 8 cases fail on the code before the fix.
- Declined: the dense route's eigenvalue cut is not applied to the
  eliminated block. After the fixes no probe case differed from the dense
  step by more than 1e-10 without falling back, and no user step did.
- The user's fits were re-run after the fixes: the same answers bit for bit,
  no fallback (*Measured*).

*Settled by Claude* (for blind review):
- Build Angle 3 before Angle 1, where the plan leaned to Angle 1. Grounds:
  measurement 1, on the plan's own crux (80-87 % of the call walking 211-440
  floor-held intensities, rows Angle 1 keeps). Alternative: Angle 1 first.
- Verify it under R0 as the same problem solved another way, at fixed
  parameters (agreement to 3e-11 of the step, the same iterations,
  parameters to 3e-5 esd). Alternative: judge it as a change of method
  against an independent reference.
- Certify a guess by reading the optimality conditions exactly, with the
  projected CG only where a sign fails. Grounds: they define the answer and
  need no tolerance. Alternative: always re-solve the block by projected CG,
  0.41-1.10 s against 0.18-0.65 s on the 41° captures (the first set timed
  beside another run).
- `_BLOCK_PASSES = 4` at tier 1. Grounds: every outcome is a certified step,
  equal to the dense one to rounding, since the dense route takes any step
  not certified. The judge rated it weak on stale evidence, now rewritten
  (*Generality*). Alternative: tier 3
  with a measured count.
- The block step is gated by the existing `BVLS_MAX_COLUMNS`, with no new cut
  on how many columns the rows reach. Alternative: a cut on that fraction,
  a new number with an audit row.
- A free block that is not numerically positive definite goes to the dense
  route, never to a shifted factor. Grounds: a shifted factor solves a
  different problem. It never fired.

*Next.*
1. The maintainer's answer on the cone (brief above). B is a WP-2317 task.
2. The λ = 0 calls, 25.5 s of the 41° fit's 36 s in the step. The shift
   test's undamped step meets a singular intensity block, so its re-check
   pays shifted factorisations. Reusing the box step's factor there is the
   lead.
3. Why the widths stage takes 117 iterations: WP-2317's task, which the cone
   decides.
4. NAC's 2224-reflection candidate on the complete factor, once a candidate
   cache exists.
5. The 3× target on `bigcell-pawley-120` is untouched: that case crosses no
   row.

### 2026-11-30 (4th session) — a user's large-cell Pawley fit: the sparse step takes its complete factor (ghostshift runner; PR #1902)

A user's Pawley fits of a large-cell, heavily overlapped two-phase pattern
took minutes a stage. The cause was the step solver on the sparse path. Its
incomplete-LU preconditioner did not work on the nearly singular intensity
block. Almost every step solve ran to its product budget and returned a step
well short of the true one, so each stage took more and slower iterations.
The sparse path now factors the free block completely, as the dense path
already did. The isotropic fit went from 95-98 s to 13 s, at the same Rwp
to five digits, and no solve ran out of budget. The Stephens fit is slow for
a different reason, which is this WP's own subject: the strain-cone rows are
crossed on almost every step, and the dense constrained step costs 92 % of
that fit. That makes the user's case the crossing case that Angles 0-2 were
held for.

*The case.* The user's large-cell two-phase capillary case:
synchrotron, fitted over 5-41°, two heavily overlapped phases, one of them
pseudo-symmetric. The plan is the
user's: background, zero, cell, then `lor_size` and `lor_strain` of the
first phase, the second's widths held. The data is unpublished and stays
off the tree. The probe (instrumented `projected_cg`, `_factor` and
`_solve_constrained_step`, one JSON line a solve) is in the runner's
scratch, not committed.

*Mechanism, measured* (66 step systems captured from main's run at 5-41°,
1 640-1 649 columns, re-solved offline, macOS arm64):
- Main: 57 of 66 solves spent the whole 2n budget (3 282-3 302 products).
- Given 50n products, two systems tried still stopped short: projected
  gradient 7.4e-3 and 3.4e-4 of the starting one, one of them with 145 more
  variables on a bound than the box minimiser has.
- A fresh incomplete LU per free-set change (no stale factor) failed the
  same way, so Angle 4's reuse was not the cause.
- On a system whose active set was already right (393 fixed), the
  incomplete-LU CG spent 3 294 products and the complete factor 5.
- The complete factor reached the dense solve's model value to ten digits
  on every system tried, in 5-104 products. The step the main path took
  lowered the model 1.0-20× less than the true step.
- The block has 231-304 nonzeros a row: the two phases' table columns couple
  to every intensity, and the windows overlap widely. That is the regime
  where scipy's `spilu` defaults (drop 1e-4, fill 10) drop what a nearly
  singular factor needs (a hypothesis for *why* the factor is poor; the
  numbers above are what it does).

*Done.*
- `bccg._factor` builds a sparse free block's complete factor
  (`_sparse_factor`: SuperLU in symmetric mode, minimum degree on Aᵀ + A,
  diagonal pivots), read as a Cholesky factorisation. A pivot that is not
  positive, a row exchange or a singular factorisation counts as failure,
  and the same shift loop as the dense block's raises the diagonal
  (`_CHOLESKY_SHIFT`, `_CHOLESKY_SHIFTS`, unchanged). The step is then the
  dense path's face Newton step and projected search.
- Removed: the incomplete LU, Angle 4's stale-superset reuse and its switch
  `_REUSE_STALE_FACTOR`, which served only the incomplete LU.
- Tests (`tests/test_bccg.py`): a synthetic nearly singular sparse block
  (pairs of reflections 0.05 points apart, six background columns, 30 % of
  intensities zero) reaches the dense minimiser in 83 of 612 products, where
  the incomplete LU spent all 612 and stopped 17 short of the model value
  -1 025 (measured on main). The sparse twin of the singular-block shift
  test. The failed-factor fallback now patches `splu`. The stale-factor test
  is gone with its feature.
- Docstrings: `projected_cg`, `_factor`, `lm` module and `_solve_step`,
  `PAWLEY_SPARSE_DENSITY`'s comment.

*Measured* (macOS arm64, `[dev]`, compiled tier on; "main" is rietx 1.13.0
from PyPI with rietx-kernels 1.5.0 in the user's venv, which has no
optimiser change since v1.13.0; the branch is this worktree's venv; every
timed run under the shift's suite lock, two rounds interleaved, branch,
dense, main):

| 5-41°, isotropic | main (sparse, incomplete LU) | branch (sparse, complete factor) | dense (`PAWLEY_SPARSE_DENSITY = 0`, main) |
|---|---|---|---|
| background | 15 it, 1.01-1.06 s/it, 15.2-15.9 s | 2 it, 0.53 s/it, 1.1 s | 2 it, 0.40 s/it, 0.8 s |
| zero | 10 it, 1.30-1.34 s/it, 13.0-13.4 s | 7 it, 0.22 s/it, 1.5-1.6 s | 7 it, 0.16 s/it, 1.1 s |
| cell | 20 it, 1.70-1.77 s/it, 33.9-35.4 s | 19 it, 0.27-0.28 s/it, 5.1-5.3 s | 19 it, 0.14-0.15 s/it, 2.7-2.8 s |
| widths | 16 it, 2.04-2.08 s/it, 32.7-33.3 s | 12 it, 0.40-0.42 s/it, 4.8-5.1 s | 11 it, 0.46-0.47 s/it, 5.0-5.2 s |
| fit | 95.3-98.4 s | 12.9 s (one full run; the other's stages sum to 13.0 s) | 10.1-10.4 s |
| solves at budget | 57 of 66 | 0 of 48 | — |
| Rwp, against dense | 2e-6 above | equal to six decimals | — |
| `lor_size`, against dense | +0.004 esd | +0.001 esd | — |
| `lor_strain` | on its floor | on its floor | on its floor |
| zero shift, against dense | −0.11 esd | −0.024 esd | — |

- Main's first, solo run took 178.7 s with the same iterations, on a
  busier machine; the table's main is the interleaved pair.
- Main's zero shift sits 0.11 esd from the dense answer and the branch's
  0.024 esd. Main's background stage stopped on `ftol_runs` after 15
  iterations of short steps, where the branch stops after 2.
- 5-30° isotropic (about 730 columns): main 3.3 s (two runs), branch 1.9 s
  (two runs), the same Rwp to seven decimals.
- Stephens added on the first phase, 5-30°: main 84.1 s, branch 73.4 s (one
  run each). Both take 112 iterations in the widths stage and stop on
  `slow_descent`. The box-only step crosses the strain cone on 174 of the
  stage's trial steps, and the constrained step (dense `eigh` plus `nnls`
  over every intensity's box row, 742 columns) costs 0.4 s each: 65.8-67.3 s
  of the fit. Main's projected CG also hit its budget on 63 of 174 solves
  there; the branch's on none. Every Stephens coefficient's esd is about as
  large as its value.
- Stephens at 5-41° (branch, one run): 846 s, the widths stage 117
  iterations to `slow_descent`, 199 constrained steps of 3.7-4.6 s at 1 655
  columns, 800 s of the fit (95 %). The user reported main unfinished at
  40 min; main was not re-run. The constrained step's cost per call grows
  9.5× for 2.2× the columns, an exponent of about 2.8.
- Bench, interleaved, three rounds (`examples/bench_refinement.py --configs
  off`, a busy machine, so wide ranges): `bigcell-pawley` main 4.53-5.35 s,
  branch 4.29-5.00 s; `bigcell-pawley-120` main 12.99-16.20 s, branch
  11.17-13.37 s; the same evaluations per stage (2, 8, 11, 8, 8) and Rwp
  0.03088 and 0.02999 on both.
- NAC Pawley, whole file (`2315-probe/count_crossings.py nac`, about 300
  columns since Angle 9's merge), two rounds: main 3.4-4.1 s, branch
  4.1-4.7 s, the same iterations per stage (2, 24, 13, 6, 6), Rwp 0.126203.
  The branch's range starts where main's ends, so NAC may be up to a
  second slower, at the same iterations; two rounds cannot say more.

- Tests: the fast selection (`-m "not slow"`, worktree `.venv`, macOS arm64,
  on the branch merged with `origin/main`) gave 16 089 passed, 468 skipped,
  30 xfailed. `tests/test_bccg.py` adds two tests (0.05 s together) and drops
  the stale-factor one; `test_lm_solver.py`, `test_bccg.py` and
  `test_pawley.py` gave 105 passed.

*Not generalised.*
- The FAP monoclinic C candidate (944 columns), WP-2011's weak case of the
  incomplete LU, and NAC's 2224-reflection monoclinic candidate were not
  re-run: both need a cached candidate list that is not on the tree. WP-2011
  had measured a complete LU at 57.7 s against the incomplete one's 37.5 s
  on the second. That run cut the CG at each bound (3 233 products, nearly
  the incomplete LU's 3 266), so it never took the face Newton step this
  path now takes. It is the measurement most likely to come out the other
  way, and the next session should re-run it.
- No diagnostic for a solve that spends its budget. The brief suggested one.
  With the cause removed no branch solve hit the budget on the user's case,
  on its Stephens fit or on the synthetic case, so it would be a code with
  no measured firing (DESIGN-RULES Rule 4).
- No switch to the dense path by column count. Dense ran 10.1-10.4 s here
  against the branch's 12.9-13.0 s, but it pays a dense JᵀJ per iteration, which
  is what the sparse build exists to avoid on long patterns (WP-2011), and
  a column cut would be a new number with an audit row. The complete factor
  fixes every case below the density cut without one.
- The constrained step, the Stephens fit's cost, is Angles 0-2's item,
  untouched here.

*Review.* `/code-review high --fix` took the user's refined values and
acquisition details out of the tree (the table now gives differences from
the dense answer in esd), quoted wall times as ranges, widened the
`_CHOLESKY_SHIFT` comment to sparse blocks, and gave the product counter a
floor. It also asked what a complete factor costs past this case, since its
fill is uncapped. Measured on a synthetic block with the user's coupling
(about 255 nonzeros a row, near-coincident pairs): one factorisation took
0.045 s at 1 650 columns, 0.12 s at 4 500 and 0.17 s at 6 500, its fill
growing linearly. On the user's fit the factorisations were 6.0 s of the
12.9-13.0 s (229 of them, none over 0.043 s), so a cancel waits at most that
long. No fill cap was added; the NAC candidate in *Next* is the case that
could still want one.

*Settled by Claude* (for blind review):
- Replace the incomplete LU outright, rather than keep it beside the
  complete factor. Grounds: the dense path's own method (WP-2011), and
  established practice for a sparse least-squares problem of a few thousand
  unknowns, which is a direct sparse factorisation with an iterative solve
  kept for problems too large to factor (recall: Ceres Solver's
  `SPARSE_NORMAL_CHOLESKY`; Lin & Moré's incomplete Cholesky in TRON
  targets far larger problems). Measured: the bench and NAC unchanged in
  evaluations and inside their spreads. Alternative: keep the incomplete LU
  and fall back to the complete factor when a solve hits its budget, which
  keeps a code path no measured case needs.
- Under R0 this is a step that solves the same box-constrained model more
  exactly, so it was verified at fixed parameters: the complete factor's
  step equals the dense solve's to ten digits on every captured system.
  No golden moved in the fast selection (16 089 passed). Alternative: treat it as a
  change of method and judge it against an independent reference.
- Keep the sparse build and its shift-test reading (`_max_shift_over_esd`
  reads a bound on a sparse A, exactly on a dense one) rather than send the
  case dense. Alternative: a column-count cut to dense (above).

*Next.*
1. Angles 0-2 on the user's Stephens fit, the first real case that crosses
   a row: 174 constrained steps of 0.4 s at 742 columns, 199 of 3.7-4.6 s
   at 1 655. Pruning the box rows to the variables on or near their bound
   (Angle 1) attacks the `nnls` over 742 box rows directly.
2. Re-run NAC's 2224-reflection monoclinic candidate (WP-2011 probe 12) on
   this path, the one recorded measurement where a complete LU lost.
3. The 112 iterations and `slow_descent` stop of the Stephens stage are a
   separate question: the cone holds the step on almost every iteration.

### 2026-11-28 (3rd session) — one eigensolve for the covariance and its discard test (ghostshift runner; PR #1883)

A large Pawley fit now eigendecomposes each stage's normal matrix once
where it did so twice. The covariance inverts that matrix, and the test
for directions the data do not move reads the same decomposition. Both
used to build the matrix and solve it again. The input to the solve is
the same array either way, so every esd, correlation and "no esd"
verdict is the one the two solves gave, bit for bit on one machine.
On the 120° bench case the fit went from about 7.9 s to about 6.8 s, and
the 90° case from about 2.43 s to about 2.19 s.
The 3× target is still not reached.

*Done.*
- `statistics.equilibrated_eigen(jac)` builds the Jacobi-equilibrated
  normal matrix through the one builder `normal_factors` and
  `discarded_directions` now share (`_equilibrated_normal`), and
  eigensolves it. Both readers take it as `eigen=`. Without it each
  builds and solves as before. A reader refuses a decomposition built
  from another Jacobian object, since `_without_columns` makes a copy of
  the same shape with a different answer. A joint fit's
  `BlockJacobian` and a Jacobian with no column get `None` and keep their
  own paths.
- `_guarded_covariance` builds it inside its `LinAlgError` guard and hands
  it to both. `_SHARE_EIGEN` switches it off for probes, as
  `bccg._REUSE_STALE_FACTOR` does.
- The sibling: `gui/background.py`'s band esd asked both readers of one
  Jacobian, and now shares one decomposition too. The other eigensolves
  on the covariance path (`resolved_correlation`, `soft_modes`) read the
  table columns only, 6-15 a stage here, and were left.
- Tests (`tests/test_discarded_direction.py`): the two paths equal to the
  bit on four synthetic Jacobians (nothing discarded, a three-column
  combination, a dead column, a 1e-170 column `column_rescale` lifts);
  a whole Pawley fit (LaB₆ overlap, numpy path declared) equal in every
  table value and esd, every intensity esd and every diagnostic; the
  refusal of a foreign Jacobian.

*The bar.* The brief asked that any faster route reproduce every esd and
every `unmeasured_rows` verdict. This route does by construction: the
matrix handed to `eigh` is built by the same code from the same Jacobian,
and the decomposition is only read. The tests assert equality, never a
tolerance. Nothing is claimed across BLAS builds. Under R0 this is
neither a rounding move nor a change of method, so no golden moves.

*Measured* (macOS arm64, `[dev]`, compiled tier on, Accelerate; main a
`git archive` of 20a0fcd1a and the branch of 925628e55, each run by
`PYTHONPATH`; every run under the shift's suite lock).
- Interleaved bench, three rounds, `--configs off`, main then branch each
  round: `bigcell-pawley-120` 7.83-7.97 s → 6.78-6.82 s (1.16×);
  `bigcell-pawley` 2.42-2.44 s → 2.18-2.19 s (1.11×). Same Rwp to the
  printed digits and the same evaluations per stage (2, 8, 11, 8, 14).
- Profile, 120°, one run each: main 8.54 s with `eigh` 1.65 s over 15
  calls; branch 7.40 s with `eigh` 0.81 s over 10. The rest of the saving
  is the second dense JᵀJ (`_equilibrated_normal` is 0.24 s over 5).
- What is left on the branch's profiled 7.07 s fit: `projected_cg`
  2.89 s (sparse products 1.36 s over 11 889, ILU solves 0.75 s over
  9 857, `spilu` 0.48 s over 67); the covariance 1.21 s (its one `eigh`
  0.81 s over 5); the Jacobian 0.93 s over 44; the step's normal
  equations 0.75 s over 39 (sparse JᵀJ products); the residual 0.22 s.
- Where the eighs were (`count_eigh.py`, one run, one thread, no timing):
  per stage, two of the 1 575-1 583-column matrix (`normal_factors`
  through `_psd_pinv`, then `discarded_directions`), ten a fit; plus one
  6-15-column `soft_modes` a stage.

*Tests* (macOS arm64, `[dev]`, on 925628e55, which is origin/main
20a0fcd1a plus this branch): fast selection (`-m "not slow"`) 15 910
passed, 462 skipped, 30 xfailed, 8.4 min, no failure. The six added cases
(three tests) cost 0.31 s locally, 0.30 s of it the whole Pawley fit. No
main run on this machine to diff the counts against. The full suite was
not run: the change is bit-identical by construction, so it cannot move
a measured number. `tests.reader_output`: unchanged against the
merge-base. CI's lint steps, Vale included, ran clean (Vale: 0 errors,
283 warnings, none on a line this branch wrote).

*Review* (`/code-review high --fix`): six nits, four taken (the
foreign-Jacobian refusal and its test, `eq=False` on the dataclass, a
docstring that still promised a second `eigh`, the whole-fit test
declaring the numpy path). Two declined. The shared decomposition keeps
one n² array (about 20 MB at 1 583 columns) alive while the covariance is
assembled, which is the price of not solving twice. The GUI band has no
test of its own comparing the two paths; the readers' shared path is
tested, and a switch or a GUI test for it is more than the change needs.

*Settled by Claude* (for blind review):
- The covariance `eigh` belongs here, not to WP-2317: this WP's Priority
  line owns what Angle 4 left of the 120° fit. Alternative: file it under
  WP-2317, which owns the bench.
- Take the shared decomposition, bit-identical, before any faster
  eigensolver. A Cholesky inverse with `eigvalsh` for the cut would cost
  less again but moves every esd by rounding and can move a discard
  verdict at the cut, so it is a rounding move under R0 with goldens to
  re-pin. Alternative: take that route now.
- No generality review: the change adds no threshold, no default and no
  automatic action. Alternative: send it as an always-on rule.

*Next.*
1. Against the "before" re-read on this machine (14.70-15.36 s, Context
   § Re-read on the real structure) the 3× target is about 5 s. The fit
   is now about 6.8 s, 2.2-2.3× across sessions (not interleaved). The CG
   is the largest piece left (about 40 % of the fit), and Angle 4's stale
   factor doubled its products. The 2nd session held a rebuild rule by
   how far the free set has shrunk for a case hitting the 2n budget more
   than twice. At 40 % of the fit the doubled products are reason to
   measure it on the 120° case now: products against builds, with the
   fraction as a new number and its audit row.
2. The covariance's one `eigh` (0.81 s) has two faster routes, both
   rounding moves under R0: a Cholesky inverse where `eigvalsh` shows
   nothing under the cut, and a block route through the Pawley block's
   banded structure. Either must show every discard verdict unchanged on
   the goldens and re-pin them in the same change.
3. Angles 0-2 as before, only once a case crosses a width row.

### 2026-11-28 (2nd session) — Angle 4: the incomplete LU is kept while the free set only shrinks (ghostshift runner; PR #1878)

The large Pawley fit at 2θ ≤ 120° now takes about 8 s where it took about
14.5 s. Almost all of the saving is one change. The step's conjugate-gradient
solve used to rebuild its incomplete-LU preconditioner every time an
intensity landed on its zero floor, about 33 times a solve. It now keeps the
factor it has, because a factor built on a larger free set still
preconditions a smaller one. The solve takes about twice as many cheap
matrix products and stops at the same residual floor, and every fitted
parameter on five cases moved by less than a millionth of its esd. Reusing
the factor across λ retries, the WP's other half of Angle 4, was built and
dropped: on those five cases 3 of 300 solves were retries. The 3× target is
not reached. What is left of the 120° fit is the CG's products, a dense
eigendecomposition outside the step, and the rest of the model.

*Done.*
- `bccg.projected_cg`: a sparse H's incomplete LU is rebuilt only when the
  free set gains a variable the factor was not built on. A shrink keeps it,
  and `_preconditioned` solves on the factor's set with r zero on the
  variables fixed since and drops the answer there. A failed factor is
  rebuilt on any change, as before. The dense Cholesky path is unchanged.
  `_REUSE_STALE_FACTOR` switches it off for probes, as `_PRECONDITION_DENSE`
  does for WP-2011's.
- `tests/test_bccg.py::test_a_stale_superset_factor_reaches_the_same_minimiser`:
  on the banded Pawley-shaped box QP the stale path builds once (the
  refactoring path 115 times), lands within 1e-8 of the largest component
  of the refactoring path's answer, and puts the same variables on their
  bound, inside the default 2n budget.
- The λ-retry cache (a `FactorCache` threaded from `lm.minimize` through
  `_solve_step`) was built, measured and removed before commit.
- The probe is a scratch script outside the tree: it wraps
  `_factor`, `_preconditioned` and `projected_cg` and counts builds by kind
  (first, shrink, grow), CG directions and Hessian products per solve.

*The bar.* Under R0 clarified (WP-2317) this is a speed change, and a speed
change leaves the model as it was. The CG's stopping rule is untouched
(‖r‖² ≤ `_PCG_TOL`²·‖g‖²), so a converged solve returns the same box
minimiser to that floor. A solve that spends its 2n budget returns its best
point on either path, so the bar on the fit is measured, not derived: every
parameter in esd units, the convention of
`test_compiled_kernels.FIT_THETA_ESD`. No byte-equality is claimed on any
BLAS; the move is the CG tolerance's, far above rounding.

*Measured* (macOS arm64, `[dev]`, compiled tier on, Accelerate; main is a
`git archive` of 20366d726 run by `PYTHONPATH`, the branch at a7a0b7ef6;
every run under the shift's suite lock).
- Interleaved bench, three rounds, `--configs off`, main then branch each
  round: `bigcell-pawley-120` 14.25-14.73 s → 7.87-8.28 s (1.8×);
  `bigcell-pawley` 3.76-3.83 s → 2.47-2.67 s (1.5×). Same Rwp to the
  printed digits and the same evaluations per stage (2, 8, 11, 8, 14).
- Counts, one run each (product counting on, so walls run high):

| case | solves | builds | factorisation | products | solves at budget | λ retries |
|---|---|---|---|---|---|---|
| `bigcell-pawley-120` main | 39 | 1 290 | 10.3 s | 5 887 | 1 | 0 |
| `bigcell-pawley-120` branch | 39 | 67 | 0.5 s | 11 481 | 2 | 0 |
| `bigcell-pawley` main | 39 | 707 | 1.67 s | 1 699 | 0 | 0 |
| `bigcell-pawley` branch | 39 | 63 | 0.18 s | 3 321 | 0 | 0 |
| NAC Pawley main / branch | 50 | 212 / 55 | 0.05 / 0.02 s | 700 / 731 | 0 | 0 |
| FAP.XRA Pawley main / branch | 31 | 71 / 38 | 0.02 / 0.01 s | 300 / 383 | 0 | 0 |
| FAP.XRA `index_pattern` main / branch | 141 | 326 / 172 | 0.11 / 0.06 s | 1 422 / 1 575 | 0 | 3 |

  On main 1 223 of the 120° case's 1 290 builds were shrinks, 28 grows and
  39 a solve's first.
- Fit shift, branch against main, in esd units: 120° worst 2.4e-7
  (`instrument.profile.u`), 90° 2.1e-7, NAC 1.3e-9, FAP.XRA 2.6e-8. Rwp
  relative 3.3e-10, 7.2e-10, 8.6e-14, 1.3e-13.
- Profile, 120°, one run each: main 14.9 s with `gstrf` 7.3 s over 1 290
  calls; branch 8.2 s with `projected_cg` 2.9 s (sparse products 1.35 s
  over 11 889, ILU solves 0.66 s over 9 857, `gstrf` 0.43 s over 67) and
  `eigh` 1.6 s over 15 calls from `statistics.normal_factors` and
  `discarded_directions`, outside the step.

*Tests* (macOS arm64, `[dev]`, on fb29877ac, origin/main 5a06184af merged
in): fast selection (`-m "not slow"`) 15 892 passed, 457 skipped, 30
xfailed, 8.7 min; full suite 16 853 passed, 468 skipped, 49 xfailed, 1
xpassed, 33.8 min, no failure. The one added test costs 0.06 s locally.
No main run on this machine to diff the counts against, so the count check
rests on the one added test. `tests.reader_output`: unchanged against the
merge-base. Main then moved by 11 commits, WP-2314's angle 3 among them
(`structure_factor.py`, `forward.py`, goldens), none in `bccg.py`. On
a9d61c21e, with that main merged in: fast selection 15 904 passed, 462
skipped, 30 xfailed, 8.8 min, and `test_acceptance_fap.py`'s Pawley row
passed. The full suite was not rerun on that tree.

*Review* (`/code-review high --fix`): five findings, four docstring fixes
taken (each path's rebuild rule stated exactly, the "same stop" claim
limited to a converged solve, the timing quoted as a range). One left: a
stale factor kept however far the free set shrinks could spend the 2n
budget on a case where most intensities floor in one solve. The 120° case
went from 1 to 2 budget-bound solves with the fit unchanged, and the four
other cases had none. A refactor-by-fraction rule is a new number, so it
waits for a case that needs it (Next 2).

*Not done.* WP-2317's `### Inherited` is not edited: another runner is
working in that file today, and this WP already owns the result.

*Settled by Claude* (for blind review):
- Accept the path change under R0 clarified as a speed change, on the
  measured shift (≤ 2.4e-7 esd). Alternative: hold it as a kind (b) move
  and ask for a ruling.
- Drop the λ-retry cache: 3 of 300 solves were retries, a few milliseconds.
  Alternative: keep it for the WP's completeness.
- Keep the factor however far the free set shrinks, with no threshold.
  Alternative: rebuild once the free set falls below a fraction of the
  factored set, a new number with an audit row.
- No generality review: the change adds no threshold and no automatic
  action on a result, only a solver path. Alternative: send it as an
  always-on rule.

*Next.*
1. The 3× target against what is left at 120° (about 8 s): the CG's
   products and ILU solves (about 2 s), `eigh` in the covariance (1.6 s,
   15 calls, outside the step) and the model. The eigh is in
   `optimize/statistics.py`, not in this WP's seam; say there whether it
   belongs to WP-2317 or here before building.
2. A rebuild rule by how far the free set has shrunk would cut the doubled
   products. Measure it only with a case that hits the 2n budget more than
   twice, since it needs a number.
3. Angles 0-2 as before: only once a case crosses a width row.

### 2026-11-28 — Angles 0-2 held: the real-structure bench crosses no row (ghostshift runner; PR #1875)

The expensive constrained step this WP set out to shrink is not reached by
either bench case now that they carry a real structure. Both cases ran their
five least-squares stages with no crossing of a width row, so the step cost
nothing in fits of 3.84-4.03 s and 14.70-15.36 s. Probe 1's invented structure still crosses
on today's tree, with the same instrument and start, so its crossings came
from that structure. This session wrote no solver code. Angles 0-2 would
optimise a path no case on the tree but probe 1 exercises. On the 120° case
about half the fit is now the incomplete-LU preconditioner's factorisation,
which is Angle 4.

*Done.*
- `count_crossings.py` gained `bench:KEY`, which runs a single-fit case of
  `examples/bench_refinement.py` under the crossing counter.
- Context § Re-read on the real structure carries the table, the profiled
  split and the new "before". Tasks 2, the Angles 0-2 item and Angle 4 carry
  dated notes. The Status and Priority lines say what reaches the bench.
- `### Inherited` deleted. Its first bullet's numbers are probe 1's GSAS-II
  timing and the b = 3a overlap count, both kept in WP-2317's Context, and
  R5 was built as Angle 9. Its second bullet asked for the "before" to be
  re-read on the new cases, which this entry does.
- WP-2317's `### Inherited` has a bullet for R4: no step on the bench
  crosses a width row.
- R4 settled by Claude under measurement (LM stalls without the row: NAC
  0.180 against 0.134, Cr₂WO₆ 0.255 against 0.099; TRF 159.5 s against
  13.6 s), 2026-11-28; a blind review agreed; Angle 6 dropped. Recorded at
  the shift lead's word; the Angles list marks it.

*Measured* (macOS arm64, `[dev]`, compiled tier on, Accelerate, rietx
1.13.0.dev0 at 8e691ccb8; every run under the shift's suite lock).
- Crossings: the Context table. The last stage (`profile`) carries 3 544
  width rows at 90° and 6 272 at 120°. The `profile_w` stage carries one.
  No other stage carries any.
- Bench, three runs each, `--configs off`: 3.84-4.03 s at 90°, 14.70-15.36 s
  at 120°, Rwp 0.03088 and 0.02999, five stages converged.
- Profile, 120°, one run: `gstrf` 7.3 s over 1 290 factorisations, `eigh`
  1.7 s over 15 calls (no constrained step ran), sparse matrix-vector
  products 0.7 s. The five least-squares runs took 11.6 s of the 15.1 s fit
  in the crossing probe's run; the rest is outside them and was not split.
- Probe 1 at 90° on this tree, one run: 28 crossings, all on the Lorentzian
  rows of the last stage, and 9.5 s of its 14.6 s in the constrained step
  (the 2nd session read 22 crossings and 8.6 s of 13.6 s).

*Not done.* No suite ran: the branch changes a probe script under
`docs/wp/` and the WP files, which CI's planning set treats as docs.

*Review* (`/code-review high --fix`): seven findings. Five taken: the probe
refuses an unknown or a series case and drops runs a case's build makes; the
Context table names free columns, not intensities; the Goal, Acceptance and
command name `bigcell-pawley-120`; this entry quotes ranges. Two left: the
probe 1 placeholders, since filled from the run; and whether the 3× target
still fits a 15 s fit with no crossing, which Next item 1 re-reads.

*Settled by Claude* (for blind review):
- Stop at the premise, under the brief's own rule ("if it no longer crosses
  … stop with a docs-only PR"). Alternative: build Angles 0-2 for the
  maintainer's "cells this size are met in the wild", tested on probe 1.
- Keep P2 rather than drop to P3. The maintainer ruled the track to proceed
  whatever the user's case shows, and Angle 4 reaches the bench.
  Alternative: P3, as the 2nd session's next-step said for a case that does
  not cross.

*Next.*
1. Angle 4 on `bigcell-pawley-120`: count CG products against `spilu`
   builds, then try reusing the factor across λ retries (λ moves only the
   diagonal) and a stale superset factor as the fixed set grows. Each moves
   numbers at rounding level at most, so R0 governs it. Re-read the 3×
   target against what Angle 4 can remove: `spilu` is about half the fit,
   so 3× needs more than the preconditioner.
2. Angles 0-2 only once a case crosses: the user's pattern (WP-2317 task 1),
   or a bench case whose truth presses Γ_L. The design notes in the Angles
   list stand. Pruning keeps the polish's inputs, so a pruned step that finds
   the same active rows, in the same order, gives the same polished step.
3. Why probe 1's structure presses on Γ_L is still unmeasured. The review
   of R4 left a lead: every probe 1 crossing is on the Γ_L ≥ 0 rows, and X
   and `lor_size` both go as 1/cosθ, so their difference may be a flat
   direction. If so, the crossings are a conditioning problem rather than a
   step-cost one. Test it on probe 1 by the correlation of X and `lor_size`
   in the `profile` stage, or by refitting with one of them held.

### 2026-11-27 (4th session) — Angle 9, the lattice merge (ghostshift runner; PR #1869)

A Pawley fit now refines reflections that share a d-spacing in every cell of
their space group, such as cubic 333 and 511, as one intensity. That is the
only quantity the pattern measures, and GSAS-II does the same. The fit
reports the group's sum with its esd and marks each member's own value as
unmeasured, so it no longer hands back an equal split that looks like a
measurement. Accidental overlaps keep their restraint, now towards equal F².
On the three real patterns measured, the merge removed 4 to 123 intensity
columns and moved no cell by more than 0.02 esd. It cannot speed up the
large-cell bench case, whose orthorhombic cell forces no coincidence.

Built WP-2317's R5 (b), "go (b)". Branch `wp2315-pawley-lattice-merge`,
stacked on the `wp2317-rulings` commits (through aa612fe02).

*What changed.*
- `symmetry.lattice_coincidences` finds reflections whose d agree for every
  metric the setting allows. Two orbits coincide for every allowed metric
  exactly when their orbit second moments Σ_R (Rᵀh)(Rᵀh)ᵀ agree. That sum is
  the Reynolds projection of hhᵀ onto the invariant metrics, and it is an
  integer matrix, so the test is exact.
- `forward._lattice_merge_groups` declines the merge for a phase whose model
  reads hkl: a Stephens block, a peak equation (any `peq`, since one may read
  h, k, l), satellites or a magnetic component. Texture and extinction never
  enter a Pawley fit.
- `PawleyBlock` now holds columns. A merged group is one column carrying the
  sum. Each member is drawn at m_k/Σm of it (equal F², since a Pawley
  intensity is the whole peak) and reports an infinite esd. `expand` is a
  gather on numpy and a frozen dense matmul on the traced backends. The groups
  are frozen at compile and do not depend on the cell.
- The overlap restraint's target is equal F² (m_k/Σm). Groups with equal
  multiplicities give the old rows bit for bit.
- Cascade: `n_free_parameters` counts columns; each merged group is a
  `MergedGroup` (member hkls, the measured sum, its esd) in
  `ReflectionState.merged_groups`, and `PAWLEY_OVERLAP_UNRESOLVED` stays for
  accidental overlaps (5f9a7e80e replaced the first form, where that code
  listed the merged groups); `ReflectionRow.merged_group` in the exporter;
  the series carry goes through `set_pawley_intensities`, which expands per
  phase; help, `_audit` (suggestion count 1), the manual's
  `fm-pawley-lattice` equation and the `fm-pawley-split` share,
  `reference/exports.md`, `reference/history.md`, `guides/export.md`,
  practice.md's rietx and GSAS-II rows, the skill row (copies re-synced), a
  `pawley_merged` cross-backend config, and the schema 0.62 note.
- `toy_pawley`'s golden is re-pinned: only its restraint rows moved
  (`tests/data/README.md` § backend_goldens).

*Verified.* `tests/test_pawley_lattice_merge.py`: on 18 space groups covering
every Laue class and setting, the groups equal GSAS-II's per-class identities
(GSASIIstrIO.py:955-998) to 2θ 110°; random cells drawn from
`cell_constraints` agree with the d-classes; the textbook pairs (cubic
333/511 and 410/322, tetragonal 210/120 under 4/m and not under mmm); a merged LaB6 block; the Stephens
exception with its equal-F² rows; and each of the four hkl-reading declines. `tests/test_pawley.py`'s overlapped LaB6 fit
reports the 221+300 sum within 6 % of the truth and the members as unmeasured.

*Measured* (`docs/wp/2315-probe/merge_measure.py`; macOS arm64, `[dev,jax]`,
compiled tier on; main = aa612fe02's `src`; three runs each, interleaved, on a quiet machine). References are
independent where one exists, else GSAS's answer on the same pattern.

| fit | columns main → branch | merged groups | n_free | wall main / branch (min-max of 3) | moved values |
|---|---|---|---|---|---|
| FAP.XRA (P 6₃/m) | 329 → 206 | 115 | 343 → 220 | 0.76-0.88 / 0.69-0.73 s | a 9.3716750 → 9.3716754 Å (+0.007 esd; GSAS's EXP 9.371724, gap 4.9e-5 on both); c 6.8858654 → 6.8858663 Å (+0.016 esd; EXP 6.885867, gap 1.6e-6 → 0.7e-6); esd(a) 5.90e-5 → 5.84e-5 |
| SRM 660c LaB6 (P m-3m) | 30 → 24 | 6 | 43 → 37 | 0.25-0.29 / 0.26-0.28 s | a 4.157066932 Å, unchanged to 3e-13 (CIF 4.156780; the gap is the protocol's, the same on both); esd 1.6462e-5 → 1.6452e-5 |
| corundum, SRM 676a (R-3c) | 64 → 60 | 4 | 78 → 74 | 0.38-0.42 / 0.41 s | cell unchanged to 1e-12, c/a 2.7298426 on both (certificate 2.7298468) |

Rwp moved only on FAP (0.07824420 → 0.07824007) and is not the evidence.
The wall moves are within run-to-run spread except FAP's, about 10 %
faster. These fits are too small for the column count to dominate. A large
cubic, tetragonal, trigonal or hexagonal cell is where the merge pays;
probe 1 (P2₁2₁2₁) has no coincidence to merge. The plots
`tests/output/wp2315_<case>_pawley.png` and the LaB6 overlapped fit were
looked at. Each matches main's; corundum's peak-shape residual at low angle
belongs to the protocol and is the same on main.

*Tests* (macOS arm64, `[dev,jax]`): fast selection (`-m "not slow"`) 16 066 passed, 268 skipped, 30 xfailed, 16.5 min. full suite (`-n auto --dist loadgroup`) 17 031 passed, 275 skipped, 49 xfailed, 1 xpassed, 1 failed, 53 min. The failure was `test_audit_delta.py::test_the_reader_agrees_with_the_import`, caused by an `_audit.py` prose edit landing mid-run (the reader read the new text, the import was older); alone on the final tree it passes, 16 of 16.
`tests.reader_output` exit 0 on the tree before the `MergedGroup` record.
After it, on the final tree: fast selection 16 069 passed, 268 skipped, 30 xfailed, 18 min (one test edited after the run: `test_satellites`' key list gains `merged_groups`; that file passes alone), and `tests.reader_output` exit 0. The seven added tests cost 2.6 s locally, 2.25 s of it `test_pawley_lattice_merge.py`, none in the slow tail. Count check: passed + failed moved by 4 against the earlier fast run (16 066 → 16 070, the two now-fixed failures included), where 5 tests were added since. The one-test gap was not traced. The full suite was not rerun after the record:
the record moves no fitted number (the coordinator's rule for this item).

*Review* (`/code-review high --fix`): seven findings. Five taken: the probe
refuses an unknown or a series case and drops runs a case's build makes; the
Context table names free columns, not intensities; the Goal, Acceptance and
command name `bigcell-pawley-120`; this entry quotes ranges. Two left: the
probe 1 placeholders, since filled from the run; and whether the 3× target
still fits a 15 s fit with no crossing, which Next item 1 re-reads.

*Settled by Claude* (for blind review):
- Detection by the orbit's second moment in `symmetry.py`, not by calling
  `cell_constraints`. The root CLAUDE.md makes `ParameterTable` its only
  caller. The test crosses the two. Alternative: route detection through
  `ParameterTable`.
- Any peak equation declines the merge, even one that reads no hkl.
  Alternative: parse the expression for h, k, l. The conservative form costs
  columns, never accuracy.
- A merged member reports an infinite esd, the existing "unmeasured" spelling
  (`LSQOutcome.discarded`), and keeps its share in `ReflectionState.intensity`,
  since that list is what a checkout restores. Alternative: `None` there,
  which would need a second restore path.
- The record is `ReflectionState.merged_groups` (5f9a7e80e), settled by the
  coordinator under Rule 4 (a new output; kind 1 records that it fired) and
  the generality review's finding. **It is a stored-format addition**: schema
  0.62, additive, `None` by default, refused by an older build. The
  maintainer's CLAUDE.md sends stored-format changes to him. **Ruled
  2026-11-27: "a, go ahead"**, option (a) of three: keep the stored field as
  is, over (b) a diagnostic only, which loses the sum on reload and in the CIF
  export, and (c) leaving R5 (b) unimplemented.
- The two WP-2311 restraint tests keep LaB6's 221/300 pair apart by
  monkeypatching `_lattice_merge_groups`, since that pair is now merged.
- For generality review: the merge is an automatic action the audit table
  cannot see. Its tier is the physics (a metric identity) plus GSAS-II's
  practice; it has no threshold.

*Rule 1 kind.* The merge is kind 1. The split inside a group cannot be
measured at any cell the setting allows. The dissenters checked: TOPAS, BGMN
and MAUD leave both intensities free with no stated rule (practice.md), which
is no different physical answer; GSAS-II ties them as this does. A history
node's `inf` esd round-trips as `"Infinity"` (`ser_json_inf_nan`).

*Generality review* (the `generality-review` agent, Sonnet, 2026-11-27).
Held: the merge (tier 1 detection, tier 2 share convention), the suggestion
count, the restraint target. Acted on: a test now pins each of the four
hkl-reading declines (`test_each_hkl_reading_term_declines_the_merge`), and
`PAWLEY_OVERLAP_FWHM_FRAC`'s grounds name the equal-F² target and say its
sweeps predate it. It rated the first form of the report weak: an `info`
`PAWLEY_OVERLAP_UNRESOLVED` firing on every cubic, tetragonal, trigonal and
hexagonal Pawley fit (3 of 3 here). The coordinator settled the fix, and
5f9a7e80e records the merge on `ReflectionState.merged_groups` instead; the
code is back to accidental overlaps and its suggestion count to 1. The judge
was not re-dispatched: the table's only remaining change is that row's prose.

*Code review* (`/code-review high --fix`, 5d6c743b3): five nits, all taken.
The help names the four terms that decline the merge; the diagnostics count
member reflections, not columns; a real-fit test of an unmerged overlap
(`test_an_unmerged_overlap_comes_back_flagged_with_its_split_unresolved`);
`lattice_coincidences` cites Toby & Von Dreele (2013); this entry's cascade
bullet. Its sixth point is the stored-format flag above.

*CI fix (Linux py3.11).* `test_a_pawley_fit_depends_neither_on_the_units_nor_on_a_high_background_start`
read LaB6's (2 2 1) and (3 0 0) swapped between two fits. Each member's share was
right for its hkl; the reflection list's order was not. numpy's argsort is unstable
and lattice-equal d may differ by an ulp, so the pair's order depended on the
platform and the start. `generate_reflections`, the satellite lists and both list
merges now keep d within 1e-12 relative in first-met orbit order
(`symmetry._order_by_d`, audit row tier 1). `srm660c` and `nac` goldens re-pinned:
only tied reflections' summation order moved, at most 1.6e-16 relative. Two tests
pin it, one with the pair's shares at four starts. Fast selection after it (macOS
arm64, `[dev,jax]`): 16 075 passed, 268 skipped, 30 xfailed; +5, the tests added.

*Left undone.*
- `solve/cost.py`'s nuisance columns are not merged.
- torch is not installed here, so the `pawley_merged` torch rows did not run.

*Next.* (1) Done 2026-11-27: the stored-format addition was ruled (a) and
PR 1869 merged. (2) Angles 1-2 and 4 on the bench case,
which the merge does not reach. A large cubic or hexagonal cell is where the
merge's column saving would show in the wall; no bench case has one yet.

### 2026-11-27 (3rd session) — Angle 0's blockwise product withdrawn (ghostshift runner; PR #1861)

Linux CI failed `test_the_rows_in_z_are_the_dense_product_byte_for_byte` on
all four seeds, on py3.11 and py3.14. Linux's BLAS sums the blockwise
product in a different order from the dense one. So on Linux the change
moved numbers at rounding level, which puts it under WP-2317's R0 with
Angles 1-2. This session removed `lm._rows_in_z` and its two tests. The
cached |T| in `LinearInequality.crossed` stays: `abs` is exact and T is
frozen for the run, so it reuses the same bytes. The PR now ships task 1's
probe and counts, the cached |T|, and the WP-2317 entry. It claims no
speed-up, since the 1.04-1.05× was measured with the blockwise product in.

*Measured* (`docs/wp/2315-probe/blockwise_bytes.py`, run with each BLAS's
interpreter: eight random shapes, n = 300-591, 500 width rows, 7 columns of T
nonzero, signed zeros in E⁻¹). Two blockwise forms against the dense
`G @ E_inv`: (a) the PR's, T read on its nonzero columns; (b) the box rows
sliced and T's rows multiplied whole.
- macOS Accelerate and OpenBLAS 0.3.34 arm64 (`neoversen1`): both forms
  byte-equal on all eight shapes.
- OpenBLAS 0.3.34 x86_64 (`Sandybridge` kernels, an x86_64 numpy 2.5.5
  under Rosetta): both forms differ on every shape, (a) in 727-96 905
  elements, (b) in 115-5 099. The box rows matched in every case; only T's
  rows moved. The largest difference was 2.3 ε of |T|·|E⁻¹| for (a) and
  2.0 ε for (b), so it is rounding.
- So no blockwise form is byte-equal on every BLAS. Form (b) shows that
  splitting the GEMM by rows already moves T's bits. A BLAS promises no
  reduction order, so a byte-equality test on one BLAS certifies only that
  BLAS. An x86_64 venv under Rosetta reproduces the Linux split on this Mac.
- Tests (macOS arm64, `[dev]`): `test_lm_solver.py`, `test_bccg.py`,
  `test_pawley.py` and `test_gaussian_width_floor.py` together, 115 passed,
  1 xfailed (the 2nd session's 122 less the 7 removed cases). Fast selection
  (`-m "not slow"`, this branch over main e94925ae9): 15 819 passed,
  452 skipped, 30 xfailed.

*Next.* As the 2nd session's, with the blockwise G·E⁻¹ added to Angles 1-2
behind R0.

### 2026-11-27 (2nd session) — task 1, the measurement, Angle 0 (ghostshift runner; PR #1861)

No real pattern on the tree reaches the expensive step: one crossing in 32
least-squares runs over FAP.XRA, 11-BM NAC, FAP.XRA's `index_pattern`
validations and two lab Cu round-robin patterns. WP-2317's synthetic probe
reaches it in its last stage on the Lorentzian width rows, and there the
step is 63-78 % of the fit. So the WP's cost is real but, on the evidence
here, specific to the probe until the user's own pattern says otherwise.
Angle 0 ran the same steps byte for byte on this Mac, for about 5 % less
wall on the probe. *Corrected by the 3rd session:* Linux CI's BLAS gave
different bits, so only the cached |T| ships and the 5 % does not. The rest
of the step is the nnls solve and the eigendecomposition, which only Angles
1-2 can shrink, and those move numbers at rounding level.

*Scope.* The shift held this session to task 1, the measurement and Angle 0,
until the maintainer answers WP-2317's R0-R8. Angles 1-2 and later were not
started.

*Done.*
- Task 1: `docs/wp/2315-probe/count_crossings.py` wraps `lm.minimize` and
  the constrained step and prints crossings per run and per stage. The table
  is Context § Task 1's count.
- Angle 0: `lm._rows_in_z` builds G·E⁻¹ by blocks (row slices of E⁻¹ for the
  box rows, T on the columns it reads). `LinearInequality.crossed` keeps |T|
  in a cached property. (The 3rd session removed `_rows_in_z` and both
  tests; the cached |T| stays.) Two tests, seven cases, in `tests/test_lm_solver.py`: the helper
  against the dense product on four seeds, with signed zeros and padded
  columns, and a Pawley-shaped constrained step (262 columns, a sparse A,
  the least-distance path reached) against the dense product on three seeds.

*Measured* (macOS arm64, `[dev]` venv, compiled tier on, Accelerate BLAS;
every timing under the shift's suite lock, `serial.py`).
- Byte equality: the first 8 of probe 1's 31 constrained steps at 120°
  (captured from main's run) come back byte-equal from both main and the
  branch. The whole 120° fit is byte-equal too: y_calc, the 15 values and
  esds, Rwp, every stage's iteration count. The helper's equality also held on
  40 random shapes under OpenBLAS 0.3.34 (arm64) and Accelerate. Without the
  `+ 0.0` all 40 differed in the sign of a zero. Linux CI (x86_64 OpenBLAS)
  failed the helper's test on all four seeds, on py3.11 and py3.14.
- Wall, probe 1, Pawley, 2θ ≤ 120°, unprofiled, interleaved: main 55.0-55.4 s,
  branch 52.6-52.9 s (three each), 1.04-1.05×. This machine runs the probe at
  about 0.44× the Linux wall the Context quotes (125.4 s there).
- Per constrained step, the 8 captured calls, best of 3: main 1.19-1.20 s,
  branch 1.09-1.12 s. `crossed` 5.3-5.6 ms → 3.5-3.6 ms a call for both blocks.
- Profiled split, branch (main in brackets): constrained step 34.2 s
  (36.9 s) over 31 calls, of it own time 1.3 s (4.1 s); `nnls` 23.2 s
  (23.3 s); `eigh` 7.3 s; `_equality_step` 2.3 s. `projected_cg` 11.4 s, of it
  `spilu` 8.9 s over 1 058 builds. On one captured step `nnls` is 68 % and
  `eigh` 16 %.
- `solver="trf"`, one run each: probe at 90° 159.5 s against LM's 13.6 s, its `profile`
  stage at the 400-evaluation cap, Rwp 0.0511 against 0.0447. Stopped after
  9 min at 120° and after 19.5 min on NAC.
- Tests: `test_lm_solver.py`, `test_bccg.py`, `test_pawley.py` and
  `test_gaussian_width_floor.py` together, 122 passed, 1 xfailed.
- Fast selection (`-m "not slow"`, on main 94804b716 plus this branch):
  15 821 passed, 452 skipped, 30 xfailed. The 7 added cases are passes, no
  new skip. They cost 0.50 s in one local run (`tests.added_test_times`).
  The full suite did not run. Its premise, that the change was
  byte-identical, held on this Mac only.

*Settled by Claude.*
- The stand-ins for "a real large-cell pattern", under the shift's brief (say
  which, and why) and the Context's own question, which is the instrument
  profile and not the cell. Alternative: Durham's ZrP₂O₇ (Pa-3, a ≈ 24.7 Å)
  in the local data root, dropped because its file is a multi-range VT
  series with two internal standards and the Durham input models it as a
  subcell.
- Priority stays P2 provisional, settled by Claude under the line's own
  trigger, which needed both WP-2317 task 1 and this task 1, and only this
  one is in. Alternative: P3 now, on the rubric's "a cost-only item with no
  user at the wall".
- `crossed` and `slack` still multiply the padded T. Dropping its zero
  columns there goes through a matrix-vector product, whose BLAS kernels sum
  in SIMD lanes, so the order and the last bit can change. That is a
  rounding move for Angle 1, settled by Claude under Angle 0's byte-equal
  bar. Alternative: take it as R0 (a)'s working reading allows.

*Gotchas.*
- Probe 1 takes `PROFILE=0` for a wall. A main snapshot runs from a
  `git archive` of `origin/main`'s `src/` with `PYTHONPATH`, never `-I`.
- One captured call is 82 MB pickled (two 41 MB T blocks).
- The cached |T| is a second dense copy of each block, 41 MB a block at
  1 601 reflections, for 1.8 ms a `crossed` call. Narrowing it to the
  columns T reads is Angle 1's, with `slack`.

*Review* (`/code-review high --fix`): no correctness finding. It widened
`test_the_rows_in_z_…` so odd seeds spread T's columns over the whole
problem (taken; the spread form also measured byte-equal on 40 shapes under
OpenBLAS and Accelerate). It asked for ranges on the single-run walls
(answered by labelling them one run) and flagged the |T| copy (kept, above).

*Next.*
1. The maintainer's answers to WP-2317's R0, R4 and R5, and WP-2317 task 1's
   pattern. A pattern that does not cross makes this WP P3.
2. If it crosses: Angle 1, the pruned box rows and width rows. It targets the
   nnls solve, 68 % of the step, whose problem has 1 619 box rows and 6 424
   width rows where a handful bind. Then Angle 2 for `eigh`.
3. Why probe 1's `profile` stage presses on Γ_L at 120° even with a strain
   term in its truth is unmeasured. It decides whether the probe is a fair
   stand-in for a user's lab pattern.

- **2026-11-27** — Filed from WP-2317's probe. A fresh subagent reviewed the plan
  the same day, and its findings are folded in:
  - n box rows, not 2n;
  - ILU reuse already exists;
  - the exponent is ~2.4;
  - the identity-block and dense-T costs;
  - Cholesky in place of `eigh`;
  - the LM stalls behind R4.

  *Fold-first:* no open WP owns the constrained step past `BVLS_MAX_COLUMNS`.
  WP-1953 and WP-1938 are closed, and named it out of scope on a premise this
  probe breaks. WP-2062 owns the method choice, not the step.

  *Next:* task 1, count crossings on a real large-cell Pawley fit, since the
  probe's U = V = Y = 0 truth may be what puts it on the floor.
