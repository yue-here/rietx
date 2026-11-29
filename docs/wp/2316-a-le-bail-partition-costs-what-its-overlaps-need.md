# WP-2316 — a Le Bail partition costs what its overlaps need, not thousands of cycles

Milestone: unscheduled · Status: 🔄 2026-11-29 — Ruled 2026-11-29 (maintainer): build angle 5 (a Newton partition) in main's structure, hold angle 8; angle 5 is being built on `wp2316-newton-partition`
Track: A large cell
Depends on: 2317 soft (its `bigcell-lebail` case and rulings R0, R2, R3); 2017 soft (group Q owns `lebail_tol`'s number); 2062 soft (Rule 5's Le Bail fence)
Priority: P2 2026-11-27 — the maintainer's large-cell track, ruled to proceed whatever the user's case shows (cells this size are met in the wild); 95-97 % of a large-cell Le Bail fit is in the partition, and R2-R3 are ruled: follow practice, fence lifted

## Goal

A large-cell Le Bail fit costs no more than its overlaps need, through a cheaper
partition cycle and fewer cycles. On `bigcell-lebail` at 2θ ≤ 120° the fit runs at
least 10× faster (target). Every moved number satisfies WP-2317's ruling R0, and
the maintainer has ruled, under R2-R3, how far the partition's method and
tolerance may move. If the answer is "route a large cell to Pawley" (R3,
WP-2062), this WP closes on that.

## Context

**The bar** (WP-2317, restated because it is load-bearing): the maintainer asked on
2026-11-27 for "accuracy on par with other codes … speed as fast as possible by any
means". R0 was ruled that day (WP-2317, DESIGN-RULES Rule 5 *Arithmetic accuracy*):
- a change that only regroups arithmetic is verified at fixed parameters
  (`compiled.py` rule 3), guarded on the whole fit by the measured spread
  (`test_compiled_kernels.FIT_THETA_ESD`), and re-pins its goldens in the same
  change;
- a change of tolerance, stopping rule or method holds each quantity a user
  reads as accurately as users need, the established programs being the evidence
  of what suffices, with the error read in esd (R0 clarified the same day; Claude
  settles each such trade and lists it).

**Rule 5's fence, in full** (DESIGN-RULES, ruled 2026-11-05, #1434): "Pawley is
the structure-free method rietx leads with. WP-2062 carries the move to it as the
default. Le Bail gets only what a ruling already asked of it, in its smallest
correct form. A change to Le Bail that moves every fit's numbers waits for
WP-2062."
- The third sentence fences even a bit-identical Le Bail kernel unless a ruling
  asks for it, and the first argues for angle 9 (route to Pawley) over a Le Bail
  speed project.
- So **no angle here starts before WP-2317 task 3 has put R3 to the maintainer.**
  The question is whether a user at the wall on Le Bail is the ruling that asks.
- **Ruled 2026-11-27 (WP-2317 R2-R3): follow practice, fence lifted.** Rule 5 now
  says Le Bail follows the established programs' practice, so every angle here may
  start. A number-moving one answers to R0 (b). WP-2317 § Inherited lists the
  cascade a per-cycle extraction reaches.

**The measurement** (WP-2317 probe 1; Linux x86_64, 4 cores, `[dev]`, compiled
tier on; 12 × 36 × 4 Å, P2₁2₁2₁, Cu Kα doublet + FCJ, `mccusker_default`,
`mode="lebail"`). Unprofiled walls, one run each, atoms ≥ 1.5 Å apart:

| | wall | Rwp | Pawley on the same data |
|---|---|---|---|
| 899 reflections | 154.9 s | **0.1512** | 23.7 s, 0.0447 |
| 1 601 reflections | 351.8 s | **0.1449** | 125.4 s, 0.0420 |

**Le Bail lands at three times Pawley's Rwp.** Before any speed work, task 1 asks
whether this is a wrong valley, the background protocol (WP-1542's subject), or
the partition. A fit made faster at the wrong answer gains nothing.

*Superseded in part, 2026-11-27 (task 1).* The gap is a wrong valley, and the
probe's background protocol put the fit there. Probe 1 starts every Chebyshev
coefficient at 0, the case SKILL.md §2 rule 5 warns about. The first partition
hands the 900-count pedestal to the reflections, and the stages that follow
widen the profile to carry it. With the background seeded as the skill says,
Le Bail lands at Rwp 0.047 against Pawley's 0.044 (a seeded Chebyshev;
the default P-spline seed gives Le Bail 0.048). The partition is not the
cause: settled at Pawley's parameters it gives 0.0455. So the table's walls
are of a fit at the wrong answer. The handover entry of 2026-11-27 (task 1)
has every number. **Every Le Bail run here, seeded or not, ends its last
partition at the 25 000-cycle cap**, so the speed question stands.

The split comes from the first probe (atoms in a sub-box, profiled; 150.0 s and
364.2 s):

| | 899 reflections | 1 601 reflections |
|---|---|---|
| `lebail_update` (10 calls: two per stage) | 146.3 s | 357.9 s |
| → `_settled_partition` → `cycle` | 79 320 cycles, 143.1 s | 90 689 cycles, 352.5 s |
| per cycle | 1.80 ms | 3.89 ms |
| → `np.add.at` | 25.4 s | 59.4 s |
| → `np.add.reduceat` / `logical_or.reduceat` | 8.5 s | 19.9 s |
| → `np.zeros_like` | 7.0 s | 16.6 s |
| → `cycle` own time (array arithmetic) | 99.3 s | 252.5 s |
| the least-squares solves | 2.4 s | 4.4 s |

That is about 8 000-9 000 cycles per update, even with SQUAREM acceleration.

**The code.** `CompiledModel.lebail_update` (`src/rietx/model/forward.py:3702`)
builds per-(phase, line) terms once (`_partition_terms`), then each `cycle`
(`:3781`) does the following:
- builds y_bragg by `np.add.at(y_bragg, line.channel, curve)` per line;
- forms each reflection's share `curve / y_bragg[channel] · net[channel]`;
- reduces the shares per reflection by `np.add.reduceat` (the `tol=0` path, the
  Pawley seed, by per-span `.sum()`);
- normalises by mass and floors at `LEBAIL_INTENSITY_FLOOR` = 1e-10;
- returns the moved share Σ A_k|ΔI_k| / Σ A_k I_k and the Poisson likelihood.

`_settled_partition` (`:770`) wraps it in SQUAREM S3 (Varadhan & Roland 2008),
with a bounded steplength and a likelihood landing test
(`reached >= start`, `:812-821`). It stops at `Stage.lebail_tol` = 1e-7 under
`Stage.lebail_cycles` = 25 000 (`src/rietx/schemas/plan.py:220-223`). The step
is Richardson-Lucy, an EM step on a Poisson likelihood, which slows to a linear
rate where reflections overlap.

**Arithmetic facts that bound the angles** (WP-2317 review, checked 2026-11-27,
numpy 2.5.5):
- `np.add.at` accumulates sequentially in index order: a serial loop reproduces
  it bit for bit.
- `np.add.reduceat` does **not**. Each segment is `a[s] + a[s+1:e].sum()`, the
  first element plus numpy's pairwise sum (426 of 500 random segments differed
  from a sequential loop). The same holds for every `.sum()` in the cycle
  (`held`, `share`, the likelihood).
- A compiled `log` is not numpy's `log`. The likelihood decides SQUAREM's landing
  test, so a 1-ulp change can flip a landing and change the path.
- Each cycle is ~20 vectorised numpy calls over ~223 000 window points at
  2θ ≤ 90°. It is memory-bound, not Python-bound, so a fused kernel likely buys a
  few ×. **10× needs fewer cycles**, and fewer cycles need a ruling.

**The tolerance and its owners.**
- `lebail_tol` = 1e-7 was settled under the maintainer's delegation on 2026-11-05
  (WP-1542), against `tests/test_window_domain.py` bar 1 (max|Δy|/σ ≤ 0.1 at fixed
  parameters, against a 1e-10 reference). 1e-7 was "the largest decade under the
  bar on all seven from flat". FAP fails it warm at 1.23. LaMnO₃ needs 12 293
  cycles from flat (8 495 in-fit).
- Practice (`docs/practice.md` § Structure-free fitting): GSAS-II, FullProf, TOPAS
  and RIETAN-FP extract **once per least-squares cycle**. rietx holds the model
  frozen through a solve, so one partition carries what their cycles carry.
- **WP-2017's group Q owns `StageSpec:lebail_tol`'s number** (on LaB₆ + cBN,
  `fap`, `cpd1a`). Any tolerance angle here is measured with group Q, not past it.
- WP-2062's `### Inherited` holds WP-1542's re-partition question.

**Angles, ordered by what each needs:**
1. **Hygiene** (kind (a); bit-identical where stated).
   - Preallocate the per-cycle arrays: `zeros_like` is 7-17 s of the profiled fits.
   - Hoist `weight[owner]` (only that gather; folding it into `omega`
     reassociates).
   - The likelihood is unused on one cycle in three (the `twice` cycle), so
     skipping it there saves at most a third of the `log` cost.
2. **A compiled cycle** (kind (a), not bit-identical). Two choices:
   - transcribe numpy's pairwise sum into the kernel and pin it with a test
     against numpy (an internal, not a contract), leaving `log` and the scalar
     sums in numpy;
   - accept R0 (a)'s bound.

   It may need a new kernel under `compiled.py`'s four rules.
3. **Sparse products** (kind (a)). Ω as one CSR per partition:
   y_bragg = Ω·I, num = (Ωᵀ(net ⊘ y_bragg)) ⊙ I. Two SpMVs a cycle with no new
   kernel. A cross-check for angle 2, or its replacement.
4. **A tolerance schedule** (kind (b); the cheapest cut in cycles). Loose in the
   intermediate stages, 1e-7 in the last declared stage. This is the
   `intermediate_ftol` convention (WP-2045, Rule 5 *Convention*), and it changes
   no final-stage tolerance. It is measured on group Q's families.
5. **Solve the fixed point directly** (kind (b)). *Ruled 2026-11-29 (maintainer): build it in main's structure, where a solve holds the intensities fixed and a partition runs between solves. Grounds the maintainer saw: GSAS-II's per-cycle scheme ends stages on a loose χ² stop that calls a small rise converged; FullProf's manual and Rodríguez-Carvajal (1993) give no pass schedule or convergence rule; angle 5 reaches the same fixed point 6-13× faster.* With Ω frozen, the partition's
   fixed point is the Poisson maximum likelihood over I ≥ 0, a convex problem. A
   bounded Newton step on the banded ΩᵀDΩ reaches the same fixed point with
   quadratic convergence instead of EM's linear rate.
6. **The floor tail** (measure first). Count the reflections still decaying
   toward `LEBAIL_INTENSITY_FLOOR` when each partition ends. If they carry the
   tail, an active set on the floor removes it.
7. **A better accelerator** (kind (b)). Anderson acceleration or SQUAREM's other
   schemes, in cycles to 1e-7 on WP-1542's seven patterns plus the bench case.
8. **Partition inside the solve, as every other program does** *Ruled 2026-11-29 (maintainer): held. Measured slower and unconverged on branch `wp2316-lebail-practice-2`.* (R2; a design
   change). One partition per LM iteration. The hkl list, windows and FCJ nodes
   stay frozen, since the intensities are not θ, but the residual changes under
   the solver between iterations, and LM's acceptance test must allow for it. It
   is the largest change and the one practice supports.
9. **Route a large cell to Pawley** (R3, WP-2062): on this case Pawley is already
   3-7× faster, and WP-2315 makes it faster still.

*Considered and dropped:* settling per overlap cluster. At the declared-stage
windows (`WINDOW_AREA_TOL` 2e-2, 2θ ≤ 90°) the bench case's 913 reflections form
**one** connected component, with no singletons (reviewer's count, 2026-11-27). It
returns only if a real pattern shows several components; count them before
proposing it.

**Related evidence.** Issue #1733 (the Le Bail wander test at 5 586-8 230 s in
the nightly) was folded into WP-2036, which changed the test's setting, not the
partition's cost. `test_lebail_alternation.py` is a natural second timing case.

### Inherited

- **From WP-2317, 2026-11-27 (task 2 and the cross-code timing).** The bench
  case is `bigcell-lebail` in `examples/bench_refinement.py`, its background
  seeded by `rx.auto_background(data, kind="chebyshev", seed=True)` as this
  WP's 2nd session asked: 61.69-61.75 s on one Mac, Rwp 0.04685, 34
  evaluations over five stages, so the time is the partition's. From probe 1's
  unseeded start (58.39-83.92 s, Rwp 0.15121), GSAS-II 5.8.4 on the same
  pattern and free set, through its GUI's Le Bail reset path, took
  79.05-87.19 s and landed at Rwp 0.0831-0.0835, its curve following the data
  except the first degree, its a 1 700 ppm low. GSAS-II was not run from the
  seed. The protocol and the table are in WP-2317's Context; the driver is
  `2317-probe/gsas2_bigcell.py`.
- **From WP-2317, 2026-11-27 (4th session): the case is now a real
  structure.** `bigcell-lebail` carries Nb₁₈W₁₆O₉₃ (COD 2107344, Pbam,
  886 reflections at 2θ ≤ 90°), seeded as before. Its b is not 3a, so the
  exact d-spacing pairs this WP's 2nd session found behind the 25 000-cycle
  partitions are absent. The figures above are probe 1's; this WP's "before"
  and its 10× target are re-read on the new case. WP-2317's Context has the
  new range.

## Non-goals

- Which structure-free method is the default: WP-2062.
- `lebail_tol`'s audited number: WP-2017 group Q (angle 4 is measured with it).
- Le Bail's stopping across passes (`LEBAIL_CONVERGED_REL`, WP-1323).
- The Pawley seed's fixed `PAWLEY_SEED_CYCLES` = 3, beyond what a faster cycle
  gives it.

## Tasks

- [x] Why Le Bail lands at Rwp 0.15 where Pawley lands at 0.045 on the same
      pattern: compare the two answers' cells, profiles, background and per-hkl
      intensities, and rerun Le Bail from Pawley's answer. Record whether the gap
      is a valley, the background or the partition, and file it where it belongs
      if it is a defect. *Answered 2026-11-27: a valley, entered through the
      probe's unseeded background. No package defect; nothing filed
      ([`2316-probe/diag_gap.py`](2316-probe/diag_gap.py)).*
- [ ] Wait for WP-2317 task 3's answer on R2-R3. If it is "route to Pawley", close
      this WP on angle 9 and say so.
- [ ] Measure main against the branch on `bigcell-lebail`, interleaved, one
      machine, min-max over at least three runs. Record cycles per update, first
      against second update of each stage, and angle 6's floor count.
- [ ] Angle 1. Byte-equal where stated, R0 (a) elsewhere.
- [ ] Angle 2 or 3: the pinned-pairwise kernel or R0 (a)'s bound, run with
      `RIETX_COMPILED=0` and `=1`.
- [ ] Angles 4-8, each as ruled, with group Q's families for any tolerance change.
      Every new or moved number gets its `rietx._audit` row and its Rule 1 kind,
      and goes to generality review.
- [ ] Tests: `test_lebail_cycles.py`, `test_window_domain.py`'s bar 1,
      `test_lebail_alternation.py`; a runaway guard on the bench case's cycles.
- [ ] Skill: none for angles 1-3, 5-7. If angle 4 or 8 moves a default, the help
      entry for `lebail_tol` changes with it (`help.py`).

## Acceptance

- `bigcell-lebail` at 2θ ≤ 120° is ≥ 10× faster than main's, measured interleaved
  in the same session (target; the measured min-max is recorded).
- Every moved number is within R0 (a)'s bound or ruled under R0 (b).
- Or the WP closes on angle 9 by ruling.

```sh
.venv/bin/python examples/bench_refinement.py --cases bigcell-lebail
.venv/bin/python -m pytest tests/test_lebail_cycles.py tests/test_window_domain.py tests/test_compiled_kernels.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Le Bail, A., Duroy, H. & Fourquet, J. L. (1988). *Mater. Res. Bull.* 23,
  447-452.
- Richardson, W. H. (1972). *J. Opt. Soc. Am.* 62, 55-59; Lucy, L. B. (1974).
  *Astron. J.* 79, 745-754 (the partition as an EM step; cited by
  `_settled_partition`).
- Shepp, L. A. & Vardi, Y. (1982). *IEEE Trans. Med. Imaging* 1, 113-122.
- Varadhan, R. & Roland, C. (2008). *Scand. J. Stat.* 35, 335-353 (SQUAREM).
- Walker, H. F. & Ni, P. (2011). *SIAM J. Numer. Anal.* 49, 1715-1735
  (Anderson acceleration, angle 7).

## Handover log

### 2026-11-28 (practice research) — GSAS-II's stop read and run; angle 5 measured at 5-13× and nearer the fixed point than main

Asked by the maintainer after the 4th session measured angle 8 (branch
`wp2316-lebail-practice-2`, head `9e02896c6`, unmerged; that entry is on the
branch). Three questions: how GSAS-II keeps its stages ending with an extraction in
every cycle, what FullProf and the papers say, and what angle 5 costs. Docs only.
Probes in [`2316-probe/`](2316-probe/): `newton_probe.py` (angle 5: `states` solves
each of a fit's partitions both ways, `swap` runs a whole fit with Newton in the
partition's place), `jacobian_probe.py` (the synthesis) and `gsas2_wrap.py` (logs
GSAS-II's outcome per refinement around WP-2317's driver).

**GSAS-II 5.8.4** (checked (source), and run). The detail and line numbers are in
`docs/practice.md` § How a refinement with an extraction in every cycle ends.
- It extracts one partition pass per cycle, at the end of the Hessian build, at the
  last accepted point (`GSASIIstrMath.HessRefine`). The intensities stay fixed
  through the λ search, since `errRefine` does not extract.
- Its stop compares each cycle's trial χ², with the new intensities, against the
  previous cycle's χ², with the old ones (`GSASIImath.HessianLSQ`). So the
  extraction's own change is inside the test.
- A change under 1e-3 of χ² ends the refinement as converged, and a small rise
  counts. A larger rise raises λ from 0 to 1e-3, then tenfold, and doubles the
  tolerance each time; past λ = 10 it stops at the last accepted point, flagged.
- So in GSAS-II a rise ends the stage. On angle 8's branch the solver searched past
  each rise, and five of six LaMnO₃ stages ran to `STAGE_MAX_ITER`.
- Run on probe 1's unseeded `bigcell-lebail` (WP-2317's driver, cap 100 cycles a
  stage): stages of 22, 39, 86, 3 and 5 cycles, each ended by the 1e-3 test, the
  fourth on a rise of 0.19 %. λ left 0 once. In the third stage χ² was still
  falling 0.1-0.35 % a cycle, and the stop fired on a small step of an alternating
  pattern. 92.5 s, Rwp 0.0831, as WP-2317 recorded. So the stop marks a slow cycle.
  It does not certify a converged stage.

**FullProf and the papers** (checked (manual), checked (paper)).
- FullProf's manual (July 2001): profile matching extracts "using iteratively the
  Rietveld formula" every cycle (PDF p.15). It stops on shifts < `Eps` × esd
  (PDF p.77). `Dum` = 2 stops on any rise in χ² between cycles (PDF p.68).
  Relaxation factors scale every shift (PDF pp.13, 77).
- Le Bail et al. (1988) give the method one sentence (p.448). Le Bail (2005, p.318)
  describes ARITB: equal starting intensities, each iteration's extraction becoming
  the next one's calculated intensities while cell and profile refine. Neither gives
  a stopping rule or a convergence discussion.
- Rodríguez-Carvajal (1993), *Physica B* 192, 55-69, which FullProf's manual cites for
  its profile-matching algorithm (manual PDF p.14), was read on 2026-11-29 (text layer
  only, unchecked). It states the extraction as a fixed-point iteration I^k = F[I^(k−1)]
  with Rietveld's I(obs) formula as F (eqs 14-17, pp.58-59). It notes that overlap makes
  the fixed point a region, not a point (p.58). The other profile parameters "can be
  refined simultaneously with the usual LS procedure" (p.59). It gives no schedule of
  passes per cycle, no stopping rule and no damping. It does not change the reading
  above.

**Angle 5, measured** (macOS arm64, `[dev]` venv, compiled tier on, `origin/main`
`d240a039e`; one run per row on a shared machine, so walls are indicative).
- Method: f(I) = Σ y − net·log y with y = A·I, over I ≥ `LEBAIL_INTENSITY_FLOOR`,
  where A is the partition's own y_bragg per unit intensity. One EM step on A
  reproduces main's cycle to 6e-16 relative, so the objective is main's. Projected
  Newton (Bertsekas 1982) on the dense AᵀDA, with an Armijo search and a stop on the
  Newton decrement. A few EM cycles go first, until a cycle moves 1e-3: from a flat
  start Newton alone stalled, because where y ≪ net a Newton step only doubles y.
- `states`, every settled partition of main's own fit, from main's starting
  intensities:

| case | partitions | main: cycles, wall | Newton: iterations, EM warm-up, wall | worst max\|Δy\|/σ, main vs Newton | at the floor (Newton) |
|---|---|---|---|---|---|
| #740 | 12 | 3 102, 0.08 s | 2-5, 1-23, 0.02 s | 0.20 | 0-1 of 76 |
| LaMnO₃ | 12 | 48 479 (the last at the 25 000 cap), 88.7 s | 2-45, 2-62, 16.6 s | 0.91 | 60-84 of 296 |
| `bigcell-lebail` (Nb₁₈W₁₆O₉₃) | 10 | 22 910, 16.8 s | 10-61, 1-101, 3.3 s | 0.22 | 369-404 of 886 |

- Newton's answer has the higher likelihood in all 34 partitions, by 0.004-6.1. So
  where the two differ, main stopped short. Its objective is the same.
- The largest gaps are reflections main holds below one count that the fixed point
  puts at 17-680 counts. The share test weights a reflection's move by its own
  intensity, so it cannot see one growing from near zero. Bar 1's 1e-8 reference
  has the same blindness (pushed to WP-2017 § Inherited).
- No exact overlap is present in these cases, so the Hessian had no ridge. One would
  leave y unique and the split along it free.
- On LaMnO₃'s closing stage a Newton iteration took 0.1-0.2 s, against 2.9 ms a main
  cycle. The probe builds AᵀDA by a scipy sparse product over wide windows. An
  implementation would build it from window overlaps.
- `swap`, the whole fit with every settled partition replaced by Newton, main's
  structure otherwise:

| case | main: wall, Rwp % | swap: wall, Rwp % | cell, swap against main |
|---|---|---|---|
| #740 | 0.2 s, 1.0668 | 0.1 s, 1.0668 | equal to the printed digits |
| `bigcell-lebail` | 17.4 s, 3.7145 | 3.0 s, 3.7147 | a 0.04 and b 0.11 esd apart, c equal |
| LaMnO₃ | 89.0 s, 16.954 | 7.0 s, 16.490 | a 0.48, b 0.56, c 0.16 esd apart |

- LaMnO₃'s answer moved because main's partitions there end short of the fixed point
  and its closing partition ends at the cap. It is a moved number under R0 (b). It
  moves toward the fixed point main's own rule aims at, and no independent reference
  was run.
- The bench case is now Nb₁₈W₁₆O₉₃, without a closing stage, at 17.4 s. The
  Inherited section's 61.7 s was probe 1's pattern.

**The synthesis.** `jacobian_probe.py` at main's final answer, on the result's own
compile, with the intensities re-solved by Newton. J_p holds the intensities fixed,
as every surveyed program's least squares does. J_t differentiates
r(θ, I*(θ)), with the intensities at their fixed point for every θ. Esds come from
J_p, χ²-scaled, without Bérar-Lelann; the fit's quoted esds are 1.7-3.6× larger.

| | `bigcell-lebail` | LaMnO₃ |
|---|---|---|
| \|J_t\|/\|J_p\|, cell and zero | 0.50-0.59 | 0.65-0.86 |
| \|J_t\|/\|J_p\|, U V W X Y | 0.63-0.86 | 0.85-0.98 |
| background columns: norm ratio, cosine | 0.53-0.79, 0.19-0.29 | 0.50-0.73, 0.22-0.29 |
| χ² before and after one Gauss-Newton step on J_t | 8 977 → 6 629 | 39 108 → 22 664 |
| that step, in esds | cell and zero 27-39, widths 5-12, background to 17 | cell 2-4, widths 7-15, background to 43 |

The background of #740 is a P-spline. The probe leaves out its penalty rows, so #740 is
not in the table.
- A converged extraction at every LM iteration makes χ² a fixed function of θ. The
  frozen-intensity Jacobian then describes it poorly. The background columns point
  70-80° away from the true ones, and every column is shorter, because the
  re-extraction absorbs part of each parameter's effect (measured).
- With the missing term, dI*/dθ = −H⁻¹·∂g/∂θ, LM would minimise that function. H is
  the Hessian Newton already factors. ∂g/∂θ needs each reflection's profile
  derivative, a new derivative path. Its minimiser is a different estimator from
  practice's. It lowers χ² by 26-42 % in one step, mostly by trading background
  against intensities (measured as one step; the converged point is inferred).
- Angle 8's branch moved that way, with LaMnO₃ at Rwp 13.70 % against 17.30 % and
  its cell 3 esd off (inferred link).
- Practice's answer is the joint fixed point: each intensity at its partition fixed
  point, each other parameter stationary with the intensities held. GSAS-II reaches
  it with one pass a cycle and a stop that ends the stage on a small or rising
  change. A cheap exact extraction inside each iteration changes the function LM
  sees, so the two are not additive as asked.
- The additive form keeps main's structure. A solve holds the intensities fixed, a
  partition runs between solves, and passes repeat. That is practice's fixed-point
  iteration with more least-squares iterations per extraction. Each partition
  becomes a Newton solve: 5.8× on the bench case and 12.7× on LaMnO₃, whole fit
  (`swap`). The 10× goal is met on LaMnO₃ and not yet on the bench case, measured
  at 2θ ≤ 90°.

*Settled for the record:* Le Bail's target stays practice's joint fixed point.
That is Rule 5 ("Le Bail follows the established programs' practice"), and it rules
out the J_t estimator above.

*For the maintainer:* whether to hold angle 8 and take angle 5 inside main's
structure as this WP's route.

*Next* (if angle 5 is taken): build the Newton partition in `forward.py` beside
`_settled_partition`, with AᵀDA built from window overlaps. Pin it against the
probe on the three cases above. Run bar 1 with the fixed point as its reference
(WP-2017 group Q). Re-measure the 10× goal at 2θ ≤ 120°, and count angle 6's floor
reflections on the new path.

### 2026-11-27 (2nd session) — task 1: the Rwp gap is a valley, entered through an unseeded background

Le Bail's threefold Rwp on the large-cell probe is not the partition's fault.
The probe started the background at zero, so the first partition gave the
900-count pedestal to the reflections. Every later stage then widened the
peaks to carry it, and the fit settled in a self-consistent wrong answer.
Seeded the way the agent skill already says, Le Bail lands beside Pawley. No
package code changed and nothing was filed. Two things move for the later
tasks. Probe 1's Le Bail walls timed a fit at the wrong answer. And every Le
Bail run here still ends its last partition at the 25 000-cycle cap, so the
speed question stands on a correctly seeded fit.

*Measured* (macOS arm64, `[dev]` venv, compiled tier on, `af159cf7d`; probe 1's
pattern rebuilt at `NATOMS=10`, 2θ ≤ 90°, 899 reflections;
[`2316-probe/diag_gap.py`](2316-probe/diag_gap.py), one run per row; walls are
one-run figures on a shared machine, not timings):

- **Reproduced.** Pawley Rwp 0.0447, Le Bail 0.1512, the Linux numbers to four
  digits. The generating model itself gives 0.0283, the noise floor. Le Bail's
  diagnostics: `FLOOR_HIT` (W) and `LEBAIL_CYCLES_AT_CAP`; none names the
  background.
- **The two answers.** Background c0 is 911 for Pawley and 261 for Le Bail
  (truth 900). Le Bail's background lies 677 counts under the truth on average
  (186-908). Le Bail's per-hkl intensities sum to 2.94× Pawley's, and 527 of
  910 sit at the floor. Its profile is broad: W on its floor, V 0.122 against
  0.0028, X 0.123 against 0.075. Its cell is off too: b 35.914 against
  35.991, zero shift −0.075° against −0.020°. Le Bail's banded Rwp is worst at
  low angle (0.22 at 5-20°, 0.046 at 80-90°), where the pedestal is largest
  beside the peaks. The zoom at 40-46° shows a calculated curve dipping to
  ~400 counts between peaks over an observed floor of ~950.
- **The first stage decides it.** After the `bkg` stage Le Bail stands at
  0.478 and Pawley at 0.060. The rest of Le Bail's plan only works down from
  there.
- **Rerun from the other's answer.** Le Bail started from Pawley's answer stays
  at 0.0457. Pawley started from Le Bail's answer climbs out to 0.0445. So the
  joint least-squares solve can leave the valley and Le Bail's alternation of
  partition and solve cannot.
- **The partition at fixed parameters** (25 000-cycle cap, tol 1e-7):
  | parameters | seed | Rwp after |
  |---|---|---|
  | Pawley's | Pawley's intensities | 0.0455 |
  | Pawley's | flat | 0.0455 |
  | Le Bail's | Le Bail's intensities | 0.1395 |
  | Le Bail's | Pawley's intensities | 0.1395 |
  | Pawley's + Le Bail's background | Pawley's | 0.2542 |
  | Le Bail's + Pawley's background | Le Bail's | 0.1155 |

  The answer follows the parameters, never the intensity seed, and the
  background alone breaks Pawley's set.
- **Seeded as SKILL.md §2 rule 5 says** (`rx.auto_background(data,
  seed=True)`): Le Bail 0.0469 (Chebyshev, 16 terms), 0.0484 (P-spline);
  Pawley on the same seeded Chebyshev 0.0441.
- **Cycles.** Le Bail unseeded: 76 965 in all, its last stage at the cap twice.
  Seeded Chebyshev: 84 086, all three last updates at the cap. From Pawley's
  answer: all ten partitions at the cap (250 000). The partition at the true
  parameters settles from flat in 98 cycles with 8 reflections at the floor.
  Moving b by 2e-4 there sends it to the cap with 284 at the floor.
- **The invented cell is metrically degenerate.** b = 3a exactly, so 779 of
  the 899 reflections share their d-spacing with a neighbour (546 coincident
  adjacent pairs, some in clusters of three or more). Pawley's answer
  has b/a − 3 = 1.5e-4. Restoring b = 3a at Pawley's parameters still runs to
  the cap (300 at the floor), so the degeneracy is not the whole cause. What
  the slow cycles are is not measured here. The floor counts point at angle 6.

*Settled by Claude* (no maintainer trigger; R0-R8 untouched):
- The classification: a valley entered through the background seed, under the
  measurement above. The alternative, the partition, fails on the first row of
  the table.
- No defect filed, under SKILL.md §2 rule 5 ("Unseeded, every coefficient is
  0.0 and the pedestal goes to the reflections") and WP-1542's two rulings of
  2026-11-03: Q1, no finding for a background left at its seed, and Q2,
  `auto_background`'s `seed` stays `False`. The alternative is a WP for a Le
  Bail finding on this case. It would amend Q1, so it is the maintainer's.
  Q1 reopens on a statistic that separates the cases on real patterns, and
  one synthetic run is not one.
- Forward references: WP-2317's `### Inherited` (seed the `bigcell-lebail`
  case's background, and its cell's degeneracy), and a correction under
  WP-2062's entry of the same day, which said Pawley "lands at a third of" Le
  Bail's Rwp.

*Review* (`/code-review high --fix`, seven findings). Fixed: the
coincidence count (779 reflections, not 546, which counts pairs); the seeded
0.047 now names its Chebyshev kind beside the P-spline's 0.048 in all three
WPs; the probe's docstring lists `degenerate`, and an unknown step exits with
a message; WP-2317's Context bullet points to its answer; this WP's Priority
line says its 95-97 % share was measured at the wrong answer. Declined: seed
the reflections missing from a cross row's intensities at the median rather
than the floor. No row lacks any: Le Bail's 910 reflections all appear in
Pawley's 913, and every other row seeds from its own answer's list.

*Gates* (PR #1863; macOS arm64, `[dev]` venv, current main merged in, which
was already up to date at `af159cf7d`). Fast selection: 15 819 passed, 452
skipped, 30 xfailed. No test was added, and the full selection did not run,
since no package code path changed. CI's lint steps were clean: ruff,
`tests.rulebook_limits`, and vale with 0 errors. `tests.reader_output` exited
0. No generality review: the branch adds no heuristic to the package.

*Gotchas.* A probe that writes to a file buffers its stdout, so run it with
`-u` to read rows as they land. The cross step took 22 min on this
machine, mostly partitions at the cap.

*Next:* WP-2317 task 3's answer on R2-R3, as before. Then task 3 here on a
`bigcell-lebail` case whose background is seeded, recording angle 6's floor
count at each update, since the floor count tracks the slow partitions above.

- **2026-11-27** — Filed from WP-2317's probe. A fresh subagent reviewed the plan
  the same day, and its findings are folded in:
  - `reduceat` is pairwise, so no kernel is bit-identical for free;
  - Rule 5 is quoted whole;
  - per-cluster settling is dropped, since the bench case is one component;
  - the tolerance schedule and the direct Newton solve are added.

  *Fold-first:* no open WP owns the partition's cost.
  - WP-2017 group Q owns `lebail_tol`'s number. Angle 4 is measured with it,
    and a note is in its `### Inherited`.
  - WP-2062 owns the method choice; a note is in its `### Inherited`.
  - WP-1323 and WP-1542 are closed.

  *Next:* task 1, why Le Bail lands at three times Pawley's Rwp here. Then wait
  on WP-2317 task 3's answer to R2-R3.
