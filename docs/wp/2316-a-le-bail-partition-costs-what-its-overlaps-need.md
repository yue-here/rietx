# WP-2316 — a Le Bail partition costs what its overlaps need, not thousands of cycles

Milestone: unscheduled · Status: ✅ 2026-12-11 — a Newton partition (8-44× on the bench case, acceptance met) and batched profile terms (1.3-2.3× more, answers within 2e-5 esd); the other angles declined on the numbers, angle 8 held by ruling
Track: A large cell
Depends on: 2317 soft (its `bigcell-lebail` case and rulings R0, R2, R3); 2017 soft (group Q owns `lebail_tol`'s number); 2062 soft (Rule 5's Le Bail fence)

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
tier on; a large cell, P2₁2₁2₁, Cu Kα doublet + FCJ, `mccusker_default`,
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

**The bench case** (folded from `### Inherited` on 2026-12-09). `bigcell-lebail`
in `examples/bench_refinement.py` carries Nb₁₈W₁₆O₉₃ (COD 2107344, Pbam, 886
reflections at 2θ ≤ 90°), its background seeded by
`rx.auto_background(data, kind="chebyshev", seed=True)` as the skill says.
GSAS-II 5.8.4, run on probe 1's unseeded start through its GUI's Le Bail reset,
took 79-87 s and landed at Rwp 0.083 (WP-2317's Context; driver
`2317-probe/gsas2_bigcell.py`). It was not run from the seed.

**The pass count** (folded from `### Inherited` on 2026-12-09; numbers in the
handover entry of 2026-11-29, 2nd session, and `docs/practice.md` § A Le Bail fit
in a group with extra reflections). On tutorial 03's aragonite pattern, a staged
Le Bail fit's Lorentzian Y still creeps at pass 6, in Pmcn as in Pmmm. So the
alternation of solves and partitions had not reached a fixed point after six
passes. That is a question about passes, which this WP's Non-goals name WP-1323
for. It is not about what one partition costs. WP-1323 closed on 2026-10-03 and
does not record this finding, so it went to WP-2062's § Inherited on 2026-12-10,
beside WP-1542's re-partition question.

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
- [x] Wait for WP-2317 task 3's answer on R2-R3. If it is "route to Pawley", close
      this WP on angle 9 and say so. *Answered 2026-11-27 (WP-2317 R2-R3): follow
      practice and lift the fence, and the speed work goes ahead whatever the
      user's case shows. So this WP does not close on angle 9.*
- [x] Measure main against the branch on `bigcell-lebail`, interleaved, one
      machine, min-max over at least three runs. Record cycles per update, first
      against second update of each stage, and angle 6's floor count.
      *Done 2026-12-09/10 against the tree before angle 5: nine pairs at 2θ ≤ 120°,
      three at 90°, the cycles and floor counts per partition (handover entry).*
- [x] Angle 1. Byte-equal where stated, R0 (a) elsewhere. *Declined 2026-12-10
      on the numbers: the plain cycle is 4 % of the bench fit after angle 5, and
      its likelihood is already gone.*
- [x] Angle 2 or 3: the pinned-pairwise kernel or R0 (a)'s bound, run with
      `RIETX_COMPILED=0` and `=1`. *Declined 2026-12-10 for the same 4 %. Angle 3's
      sparse form already serves Newton's fallback step.*
- [x] Angles 4-8, each as ruled, with group Q's families for any tolerance change.
      Every new or moved number gets its `rietx._audit` row and its Rule 1 kind,
      and goes to generality review. *Angle 5 built 2026-11-29, with group Q's
      families and generality review; angle 8 held by ruling. Angles 4, 6
      and 7 declined 2026-12-10 on the numbers (handover entry): a looser
      intermediate tolerance saves 0-7 % and moves answers up to 0.2 esd at
      1e-4 (at 1e-3, 3-12 % and 1.3 esd);
      projected Newton already holds the floor as an active set; the cycles an
      accelerator would speed are 4 % of the fit.*
- [x] Tests: `test_lebail_cycles.py`, `test_window_domain.py`'s bar 1,
      `test_lebail_alternation.py`; a runaway guard on the bench case's cycles.
      *`test_lebail_cycles.py` and bar 1 done for angle 5 2026-11-29. The guard
      landed 2026-12-09:
      `test_the_bench_case_partitions_in_newton_steps_not_thousands_of_cycles`
      (slow), which bounds the dearest partition at 1 500 cycles and the fit at
      3 000, by count.*
- [x] Skill: none for angles 1-3, 5-7. If angle 4 or 8 moves a default, the help
      entry for `lebail_tol` changes with it (`help.py`). *Angle 5 changed
      what `lebail_tol` measures, so its help, the schema text and the skill's
      `LEBAIL_CYCLES_AT_CAP` row were reworded 2026-11-29.*
- [x] Build `_partition_terms` batched. Its per-reflection loop through
      `_reflection_profile` builds 31 376 profiles per update on the bench case
      at 2θ ≤ 120°: 1.43 s of a 4.52 s profiled fit, the largest partition cost
      left. The route is `_omega_batch` with the spelling the scalar profile
      uses passed in (root CLAUDE.md, the two Ω builders), verified at fixed
      parameters and re-pinned under R0 (a). *Added 2026-12-10. Built
      2026-12-11: verified at fixed parameters against the loop, which stays
      as the oracle; the bit goldens held, so nothing was re-pinned.*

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

### 2026-12-11 — the partition's profiles built batched; the WP closes (PR #2184)

A Le Bail partition now builds its reflections' profiles the way the fitted curve
already did: one batched pass per phase instead of one call per reflection. Nothing
it computes has changed beyond rounding. Against the per-reflection loop at fixed
parameters, every reflection with a symmetric profile is identical to the last bit,
and every reflection with an axial-divergence profile agrees to 4e-17 of its own
area. Whole fits move by at most 2e-5 esd. On the bench case the partitions take
1.5-2.6 times less time, and the whole fit 1.3-2.3 times less. With this the last
task is done and the acceptance was already met, so the WP closes.

*Done.*
- `_partition_terms` (`model/forward.py`) builds each phase's profiles through
  `_omega_batch` in the forward model's spelling (`SPELL_FORWARD`), the planes the
  residual already uses. The per-reflection loop stays as
  `_partition_profiles_scalar`: the path on a traced backend, which
  `reflection_support` gates the same way, and the oracle.
- Each window's profile sum is taken alone, as the loop takes it. A first version
  summed over the padded row. That regrouped the additions and moved the
  `toy_lebail` and `toy_pawley` bit goldens (`tests/test_backend_shim.py`) by one
  ulp (1.1e-13 and 2.3e-13 absolute). Summed alone, both goldens hold bit for bit,
  so nothing was re-pinned. The per-row sum costs 26 ms over the bench fit's
  31 376 rows (review's measurement).
- `test_the_batched_profiles_are_the_per_reflection_loops`
  (`tests/test_lebail_cycles.py`, four cases): `issue-740` (all symmetric rows)
  and `fap` (656 of 658 rows axial), kernels on and off. Indices exactly equal,
  profiles and sums to 1e-13 relative per row, bit-equal on `issue-740` with the
  kernels off. Seen to fail with the bases' spelling (`SPELL_BASIS`) passed in.
- Review (`/code-review high --fix`): two fixes, one commit. The batched path kept
  a row on `mass > 0`, the loop on `not sum <= 0`, so a NaN sum split them. And the
  test bounded every row's sum by the line's smallest. One nit declined: the
  kernels-on case does not skip when the kernel wheel is absent, since the wheel
  is a hard dependency and the other kernel tests use the same switch.
- Not generalised: the other per-reflection loops through `_reflection_profile`
  (`structure_intensity_partition`, `_reflection_support_split`,
  `report/strain.py`, `report/magnetic.py`) run once per fit or per report,
  never per partition, so they are not a cost on any measured fit.
- No generality review: the audit table is untouched and no heuristic was added,
  since the row test is the loop's own. No rulebook, skill or help text changed.

*Measured* (macOS arm64, worktree `[dev]` venv, compiled kernels on unless
stated; a scratch snapshot of each tree run by `PYTHONPATH`; load average 21-84).
- Fixed parameters, `_partition_terms` batched against the loop, at each
  family's start values. Symmetric rows (`issue-740`, `-weak`, corundum, nac,
  LaMnO3): profiles and sums bit-equal, kernels on and off. Axial rows: profile
  points to 2e-17 (kernels off) and 7e-17 (on) of the row's sum on `fap`, 4e-17
  on the bench case; sums to 3e-16 relative. One call on the bench case at
  2θ ≤ 120° (3 138 rows, 3 134 axial): 0.72-1.18 s looped, 0.13-0.14 s batched
  with the kernels on, 0.79-1.15 s with them off (the numpy node mix is no
  faster than the loop).
- Bench case at 2θ ≤ 120°, three interleaved pairs against main `e5fdc3ab1`:

  | | main | branch |
  |---|---|---|
  | wall | 4.18-9.75 s | 3.14-6.76 s |
  | CPU | 5.31-9.52 s | 4.38-7.66 s |
  | time in partitions | 3.20-7.58 s | 2.15-4.67 s |
  | cycles per stage | identical | identical |
  | reflections on the floor per partition | identical | identical |

  Per-pair ratios: wall 1.33, 2.28, 1.44; partitions 1.49, 2.59, 1.62. Each arm
  is bit-identical across its three repeats.
- Answers, branch against main: all 23 parameters with an esd moved, the largest
  by 1.8e-5 esd (cell c and a), Rwp by 7e-8 of itself (3.733351 % both to six
  figures). These are within R0 (a) by four orders of magnitude.
- A profile of one branch fit, loaded machine (9.7 s): the partition 5.6 s, of
  which the Newton solve 5.3 s and the profile build about 0.3 s. The Newton solve
  is now the partition's cost.
- Acceptance files (`test_lebail_cycles.py` with its slow rows,
  `test_window_domain.py`, `test_compiled_kernels.py`, `test_backend_shim.py`):
  133 passed, 1 skipped, 9 xfailed.
- Fast selection, on this branch merged with main `2dcebc7d7` (macOS arm64, worktree `[dev]` venv, through `serial.py`): 17 723 passed,
  536 skipped, 31 xfailed, none failed. The four added cases are in it (0.92 s
  together, one local run). Main's own count was not re-measured, so the +4 is by
  construction, not by subtraction. The full suite was not run: the slow rows that
  reach a Le Bail partition (`test_lebail_cycles.py`'s) ran above.
- `tests.reader_output`: exit 0, unchanged against `2dcebc7d7`. Vale as CI runs
  it: 0 errors.

*Settled by Claude* under Rule 5 *Arithmetic accuracy* and the 2026-11-27
delegation of speed trades:
1. Sum each window alone, keeping the goldens bit-identical, over a vectorised
   sum that would re-pin them by one ulp. The cost is 26 ms a fit. The
   alternative is the plain row sum and a re-pin.
2. Keep the loop as the traced-backend path and the oracle, as
   `reflection_support` and `_phase_component_scalar` do, over deleting it. The
   alternative drops the oracle and leaves a traced caller on the batched numpy
   code.
3. Close the WP. Every task is ticked and the acceptance was recorded met on
   2026-12-10. The Newton solve's cost is no task of this WP, and the closing
   record names it. The alternative is to keep the WP open for it.

*Gotchas.*
- `_omega_batch` with the kernels off is no faster than the loop on axial rows.
  The speed comes from the compiled node-mix kernel, which a default install runs.
- Scratch: `~/.cache/ghostshift/rietx/wp-2316/r4/` (`fixed.py`, `measure.py`,
  `run_ab.sh`, `answers.py`, the logs).

*Next.* None in this WP. If a large-cell Le Bail fit needs to be faster still,
the Newton solve is the cost: its sparse Hessian products, Cholesky and mat-vec.
Measure before choosing a form.

### 2026-12-10 — the acceptance measured over nine pairs; angles 1-4, 6 and 7 declined on the numbers (PR #2150)

The Newton partition (angle 5) is now measured as the acceptance asks. On the bench
case at 2θ ≤ 120° a Le Bail fit runs 8-44 times faster than the tree before it, in
nine interleaved pairs on a shared machine, and its partitions run 430 cycles where
they ran 44 543. Seven of the nine wall-clock pairs clear the 10× target, so it is
recorded as met. The remaining speed angles were measured against what is now
left. Each would save at most a few per cent of the fit, so all were declined. The
largest partition cost left is building the reflections' profiles once per
partition, which no angle named. It is now this WP's one open task. This session
also added a slow test that fails if the bench case's partitions go back to
thousands of cycles.

*Done.*
- `test_the_bench_case_partitions_in_newton_steps_not_thousands_of_cycles` (slow,
  `tests/test_lebail_cycles.py`). It counts cycles and never reads a clock: at
  most 1 500 in one partition and 3 000 in the fit (`BENCH_PARTITION_CYCLES`,
  `BENCH_FIT_CYCLES`), ten times what Newton ran. Plain cycles ran 5 657 and
  22 910 at 2θ ≤ 90°. Made to fail once on purpose at a bound of 100: it names the
  per-partition list.
- § Inherited folded into Context: the bench case and GSAS-II's timing as **The
  bench case**, the tutorial 03 pass-count finding as **The pass count**. Its
  table and bisect moved into the 2026-11-29 (2nd session) entry. The finding
  itself went to WP-2062's § Inherited, since WP-1323, which owned passes, is
  closed. The heading stays, empty, as a mailbox.
- Review (`/code-review high --fix`): two findings fixed in the record (the folded
  table had been dropped, and the finding pointed at a closed WP), and four nits
  fixed (the guard's docstring quoted a cap this case never hit, a missing
  Chosen tag, the Status line and the angle-4 summary lacked qualifiers). One
  declined: a separate xdist group for the new slow test, left until a
  `--durations` reading shows `lebail-cycles` sets the full suite's length.
- Tasks: the measurement, angles 1-4 and 6-7 and the skill task ticked. A new
  task records the batched `_partition_terms`.

*Measured* (macOS arm64, worktree `[dev]` venv, compiled kernels on, a scratch
snapshot of each tree run by `PYTHONPATH`). The machine was shared with other
runners throughout, load average 7-180, so every wall figure is a range. "Before"
is `7d9ca1302` (the commit before #1893), "after" is main `229a13556`. Both arms
are bit-identical across repeats.

| 2θ ≤ 120°, 1 569 reflections | before | after |
|---|---|---|
| wall, nine runs | 93.8-541.7 s | 3.81-48.5 s |
| CPU time, six runs | 88.3-184.5 s | 4.93-12.6 s |
| cycles in all partitions (dearest) | 44 543 (17 666) | 430 (189) |
| reflections on the floor as each partition ends | 774-805 | 822-869 |
| Rwp | 3.7331 % | 3.7334 % |

- Per-pair wall ratios: 9.4, 27.2, 23.9 (load 14-74); 11.2, 39.7, 44.4 (load
  12-180); 25.4, 8.4, 21.7 (load 7-30). Per-pair CPU ratios: 14.7, 15.6, 24.3,
  17.9, 8.7, 14.9. In both pairs under 10 the after arm took three to eleven times its
  own fastest run, so they measure load. The fastest after run (3.81 s) matches
  the 2026-11-29 entry's 3.83 s at low load.
- At 2θ ≤ 90° (886 reflections, three pairs): wall 50.2-152.0 s before, 5.98-7.35 s
  after, per-pair 7.8-20.7×. Cycles 22 910 → 305. Floor 329-367 before, 369-404
  after.
- Cycles per partition, after, (before the solve, after it) per stage at 120°:
  (189, 8), (15, 16), (6, 60), (15, 64), (9, 48). The first update of a stage runs
  plain cycles to the hand-over (6-189), and the second runs mostly Newton
  (8-64).
- Answers: the worst non-background move is 0.31 plain esd (cell a) at 120° and
  0.20 (cell b) at 90°, as the 2026-11-29 entry recorded.
- Profile of one after fit at 120° (cProfile, 4.52 s): `lebail_update` 3.37 s. Of
  that, `_newton_partition` takes 1.88 s: the sparse Hessian products 0.75 s,
  Cholesky 0.40 s and sparse mat-vec 0.27 s. `_partition_terms` takes 1.43 s:
  31 376 per-(line, reflection) profiles over 10 updates. The plain `cycle` takes
  0.19 s over 160 calls, 4 % of the fit. The least-squares solves take 0.46 s.
- Angle 4, a looser `lebail_tol` in the intermediate stages with 1e-7 kept in the
  last (single runs, CPU time, load about 8):

  | intermediate tol | 120°: CPU, cycles, worst move | 90°: CPU, cycles, worst move |
  |---|---|---|
  | 1e-7 (as shipped) | 5.68 s, 430 | 3.05 s, 305 |
  | 1e-5 | 5.27 s, 421, 0.065 esd | 3.10 s, 293, 0.000 esd |
  | 1e-4 | 5.26 s, 385, 0.199 esd (cell c) | 3.04 s, 287, 0.010 esd |
  | 1e-3 | 5.02 s, 325, 0.519 esd (zero shift) | 2.95 s, 254, 1.279 esd (cell c) |

- `tests.reader_output`: exit 0, reader output unchanged against `229a13556`.
- Counts (macOS arm64, worktree `[dev]` venv, through `serial.py`, on `0d0cc1ff8`):
  fast selection 17 586 passed, 497 skipped, 31 xfailed, none failed (17 min 30 s,
  machine shared). The added test is `slow`, so the fast selection does not move.
  Run alone it passes, compiled kernels on and off (9.7-28.7 s). The full suite was
  not run: the branch changes a test and the record, and no measured number.
  Vale as CI runs it: 0 errors. `test_docs_consistency.py` 64 passed, 1 skipped.

*Settled by Claude* under Rule 5 *Arithmetic accuracy* and the maintainer's
2026-11-27 delegation of speed trades. A fresh blind checker (the
`decision-check` agent, given the evidence without the picks) chose the same on
all six:
1. Angles 1-3 declined. The plain cycle is 4 % of the fit, angle 1's likelihood
   saving landed with angle 5, and angle 3's sparse form is Newton's fallback step.
2. Angle 4 declined. It saves 0-7 % and moves answers up to 0.2 esd at 1e-4, and
   3-12 % for up to 1.3 esd at 1e-3. A
   looser tolerance would also change a default for every user.
3. Angle 6 declined. Projected Newton already holds a floored reflection as an
   active set, and the tail that cost thousands of cycles is gone.
4. Angle 7 declined. SQUAREM is gone, and the cycles left are 4 % of the fit.
5. The batched `_partition_terms` recorded as an open task, not built in this
   session. It regroups arithmetic and needs its own verification and re-pin.
   The checker's pick was the same, as a lean.
6. The acceptance recorded met, on seven of nine wall pairs, five of six CPU
   pairs and a 104-fold fall in cycles. The runner-up was to leave the verdict
   open. A low-load wall pair under 10 would flip it. Batch 3's 8.4 came where the
   after arm's own CPU time was twice its fastest.

*Gotchas.*
- CPU time is not a load-proof measure here either. The after arm's CPU time
  ranged 4.9-12.6 s over identical work.
- The bench module defines no 120° Le Bail case. The probe builds it as
  `_bigcell("lebail", 120.0, …)` with the same `auto_background` seed.
- Scratch probe: `~/.cache/ghostshift/rietx/wp-2316/r3/` (`measure.py`, `angle4.py`,
  `prof.py`, the logs).

*Next.*
1. The batched `_partition_terms`: the open task gives the route. It is a third
   of the bench fit and touches every Le Bail update.
2. After that, the Hessian products (0.75 s) are the next cost. Measure before
   choosing a form.

### 2026-12-06 — the R2-R3 gate ticked; what is left

A bookkeeping entry, with no code and no measurement. The task that held every angle
until the maintainer answered R2-R3 was answered on 2026-11-27 and is now ticked: Le
Bail follows the established programs, and the speed work goes ahead. Angle 5 has
since merged and made the bench case 16× faster on one run, so the acceptance's 10×
target is likely met. It is not yet recorded as the acceptance asks.

*Done.* Task 2 ticked with the answer. The Status line restated from the task list.
`### Inherited` was left for the next working session to prune, since this session
did no work on the WP. Ghostshift close-only runner, PR #2053.

*Checked against the tree at a3caf756b.* WP-2317's R2-R3 ruling (its Context, R3)
and DESIGN-RULES Rule 5 *Structure-free fitting* both say Le Bail follows practice.
No task beyond the gate has been done since 2026-11-29.

*Next*, in order:
1. The acceptance's interleaved min-max over three runs on `bigcell-lebail`, main
   against the last commit before #1893. It decides whether angles 1-4, 6 and 7
   are still owed or can be declined on the numbers.
2. The bench case's runaway guard (the Tests task).
3. WP-2228's option B, the Le Bail twin of Pawley's off-data ridge, for the
   tail-only reflection that still runs to the cap (the 2026-11-29 entry).

### 2026-11-29 (2nd session) — a Le Bail check's profile terms follow the pass count (PR #1896)

A docs-only session that records a measured finding. Tutorial 03's Le Bail fit in a
group with extra reflections returns a width term that walks with the number of Le
Bail passes. The walk is about 0.02-0.03° over six passes, three to five times its
esd, and the peak cut barely moves it. GSAS-II and FullProf are further off in that
group, by an amount set by their peak cut. So such a check's profile terms are not a
measurement. In rietx the walk also happens in the true group, so a staged Le Bail
fit had not reached a fixed point after six passes. No code moved.

*Done.* § Inherited gains the tutorial 03 probe: the rietx table by pass, the bisect,
and the cross-code numbers. `docs/practice.md` gains § A Le Bail fit in a group with
extra reflections, with seven foreign-code behaviours. The FullProf row of § How far a
peak is computed points there for `Ias`. The Status line now says #1893 has merged.

*Measured* (2026-11-29, main `1ef7e2108`, macOS arm64, `[dev]`; rietx-bench with
GSAS-II 5.8.4, FullProf 8.20 and RIETAN-FP 3.12). Every number is below and in the
practice section, checked against the probe logs. § Inherited held them until it was
folded into Context on 2026-12-09. This PR's gates are CI's Vale steps and
`tests/test_docs_consistency.py`, with counts in the PR.

The probe, as § Inherited held it. Tutorial 03
(`examples/tutorials/03_peaks_indexing_lebail.py`) simulates aragonite (COD 9000229,
Pmcn) with the tanθ Lorentzian term Y at 0 and no axial asymmetry. It Le Bail-fits the
indexed cell in Pmmm. Pmmm keeps the reflections that Pmcn's glides remove. There Y
follows the number of Le Bail passes, and the peak-window cut barely moves it. At one
pass, 2 % and 0.1 % windows put Y 0.001° apart. One more pass at 2 % moves it 0.008°.
Six passes walk it to zero and past at either cut. Started from the CIF's cell in Pmcn,
rietx's Y walks as far (table, Y in degrees).

| Le Bail fit | pass 1 | pass 2 | pass 6 |
|---|---|---|---|
| Pmmm, no closing stage (the default) | −0.0202(59) | −0.0118(61) | −0.0029(74) |
| Pmmm, closing stage at 2e-2 | −0.0118(61) | −0.0056(70) | +0.0014(76) |
| Pmmm, closing stage at 1e-3 | −0.0127(52) | −0.0035(48) | +0.0060(46) |
| Pmcn, no closing stage | −0.0142(36) | −0.0036(29) | +0.0118(31) |
| Pmcn, closing stage at 1e-3 | −0.0079(29) | +0.0030(26) | +0.0116(27) |

The tutorial's −0.0202 is 3.4 esd below the truth, where v1.12.0 gave −0.0052(56). The
bisect lands on #1708 (WP-2222), which turned the default closing stage off and so took
one pass out of the fit; Y there was −0.0436(139). It came back to −0.0201 at the merge
of #1881 (R7), most likely through R7's re-solve on fresh windows (not isolated).
Turning off R7's slack sizing or R6's intermediate tolerance on main moves Y by under
1e-4°. A Rietveld fit with the true structure lands on zero at both cuts, +0.0020(29)
and +0.0013(27). The drift is older than this WP: in Pmcn v1.12.0 reaches
+0.0165(33), +0.0171(33) and +0.0110(27) at pass 6 (no closing stage, 2e-2, 1e-3),
against main's +0.0118(31), +0.0160(33) and +0.0116(27). v1.12.0 levels off by pass
5-6, while main is still creeping at pass 6 (both with compiled kernels).

*Gotchas.* The return of Y from −0.0436° to −0.0201° at the #1881 merge is put down to
R7's re-solve on fresh windows by inference. Only R7's slack sizing was toggled, and it
moves Y by under 1e-4°. FullProf names this term X, and rietx and GSAS-II name it Y.

*Next.* No task here changes. Whether tutorial 03 should report a width from Le Bail
in Pmmm at all is a question for whoever next edits the tutorial. For this WP, a
convergence test of the solve-partition alternation should count the passes to a
stable Y on this pattern. The six passes here do not reach one.

### 2026-11-29 — angle 5 built (PR #1893): a Le Bail partition is a Newton solve of its fixed point

A Le Bail fit's intensity partition now solves for its fixed point directly. A
few plain Richardson-Lucy cycles start it, and projected Newton finishes it, in
5-189 steps where the cycles took up to 25 000. Le Bail fits run 1.0-16× faster
whole-fit, most on the dense patterns. Measured interleaved with main: BT-1
LaMnO₃ 85.9 → 6.6 s (13×), the bench case at 2θ ≤ 120° 61.0 → 3.8 s (16×), and
at 2θ ≤ 90° 16.7 → 1.7 s (9.6×). So the acceptance's 10× target is met at 120°,
on one run each rather than the three it asks for. The partitions now reach the
fixed point, which the old stop did not, so answers moved by up to 0.66 plain esd,
each toward that fixed point.

*Ruled 2026-11-29 (maintainer):* build angle 5 in main's structure; hold angle 8.
Recorded in the angle list and the Status line (first commit of this branch).

**Done**
- `forward._newton_partition` replaces `_settled_partition` (SQUAREM) for every
  partition with `tol > 0`. Plain cycles (`CompiledModel.lebail_update`'s own
  `cycle`) run until one moves `LEBAIL_NEWTON_START_SHARE` = 1e-3 of the Bragg
  counts. Then projected Newton (Bertsekas 1982) on f(I) = Σ A_k I_k − Σ net·log y,
  with an Armijo search and a plain cycle where the search fails. The stop is a
  full Newton step moving ≤ `lebail_tol`, or a Newton decrement ≤ 2e-9 (about
  4.5e-5 esd of the intensities). A fallback cycle never stops it (blind review).
  `check` runs before every cycle and Newton iteration. Each counts once against
  `lebail_cycles` and in `StageResult.lebail_cycles_run`. `tol = 0` is untouched,
  so the Pawley seed and old nodes' fixed counts are bit-identical.
- A lattice coincidence (`CompiledPhase.lattice_groups`, now built in Le Bail
  mode too, by Pawley's `_lattice_merge_groups`) is one Newton variable at the
  ratio it arrives with. The cubic 333/511 test keeps 3.7 to 1e-10.
- The Hessian is built on the free columns only (a held column needs its
  diagonal alone). That halves its cost on the bench case.
- Tests: the synthetic SQUAREM tests became Newton tests (cap, monotone
  likelihood, floor, group ratio, decrement stop). New:
  `test_the_solve_lands_no_lower_than_cycles_stopped_at_the_tolerance` (one
  problem: the solve's likelihood ≥ plain cycles' at 1e-7, curve within 0.1 σ)
  and `test_the_hand_over_to_newton_decides_no_answer` (#740 fast, LaMnO₃ slow).
  Bar 1's reference is the fixed point itself (`REFERENCE_TOL`, the decrement
  stop). FAP's strict xfail and LaMnO₃'s non-strict xfail are removed: both pass.
- Manual: `theory/forward-model.md` § the partition gains the objective
  (`fm-lebail-objective`) and the Newton paragraph; `varadhan2008` out,
  `bertsekas1982` in. Help (`lebail_tol`, `lebail_cycles`,
  `StageResult.lebail_cycles_run`, `LEBAIL_CYCLES_AT_CAP`), the schema
  descriptions, `docs/practice.md`'s rietx row, the skill's diagnostics row.
- Audit: `SQUAREM_STEP_GROWTH` row deleted with the constant;
  `LEBAIL_NEWTON_START_SHARE` enters at `invariant`; `StageSpec:lebail_tol`
  (value kept, evidence and grounds rewritten) and `StageSpec:lebail_cycles`
  (evidence) rewritten.

- Review fixes (generality review and `/code-review high --fix`):
  - The decrement stop reads the data's variance per unit of intensity,
    Σσ²/Σy, so it is in the data's own esds. Unscaled, #740's pattern scaled
    by 1e-9 stopped 0.023 σ short; now 4e-13 σ
    (`test_the_answer_does_not_read_the_datas_units`).
  - The decrement is `LEBAIL_NEWTON_DECREMENT`, with a Chosen tag, an audit
    row at `invariant` and a manual substitution. Bar 1's reference sets it
    to 0, so the reference stops on rounding alone and is no longer the
    shipped stop's own answer.
  - The ridge is in EM's metric, 1e-10·A_k/I_k, not 1e-10 of the diagonal.
    Equal columns that no group merges (a phase that declines the merge, two
    phases on one peak) then keep the ratio they arrived with. Under the old
    ridge a 3.7 ratio ended at 893. The same change cut the bench case's
    iterations from 558 to 430.
  - The decrement counts a held reflection's own move, so a damped step
    cannot leave a held reflection above the floor and call it settled.
  - The objective clamps y at 1e-12 rather than dropping the point, so a
    trial that empties a point holding counts is not rewarded.
  - The fallback solve goes through `optimize.lapack.lstsq`
    (`test_lapack_fallback.py` found a bare `np.linalg.lstsq`).
  - The cycle no longer computes an unread likelihood.
  - The `lebail_tol` help says that a share of 1e-3 or more stops on a plain
    cycle, short of the fixed point. A test pins the help's copy of 1e-3.
  - The release note `docs/releases/unreleased/wp2316.numbers-that-move.md`.
- Declined review findings:
  - The dense Hessian (O(n²) memory in the free reflections): fine at 886,
    left as a gotcha below.
  - The variance read from the widened σ (a measured background's σ_f, the
    √max(y,1) floor): kept, since that σ is the one the fit weighs by, so
    the stop is in the fit's own esds.
  - A near overlap is split at its likelihood maximum, as before (B11).
    RIETAN-FP and PROFIT share one equally. No Le Bail code reports such a
    split. Recorded for WP-2017 group Q.

**`lebail_tol`'s meaning.** It now tests the share a full Newton step moves.
Newton converges quadratically, so the answer is at the fixed point to about the
square of it. Fits at 1e-7 and 1e-12 agree to the printed Rwp and 0.000 esd on
LaMnO₃, #740 at 2 %, corundum, FAP and the bench case, within one iteration.
The help entry, both schema descriptions and the audit row are reworded.

**Measured** (macOS arm64, worktree `[dev]` venv, compiled tier on; one run each).
Main is `origin/main` f8ebb95b0, run from a scratch snapshot. The three slow cases
ran interleaved with main on the final tree, load 2.2-4.2. The rest are the final
tree at load 4.3-4.7 against main's earlier runs at load 4-9. Families fit
`profile_only` with the closing stage declared; the bench cases run their own
plan. Esd is plain (`stderr_uncorrected`), the larger arm's.

| case | wall s, main → Newton | Rwp %, main → Newton | cycles in all partitions (dearest) | worst non-background move, esd | worst background, esd |
|---|---|---|---|---|---|
| #740 | 0.18 → 0.11 | 1.0668 → 1.0668 | 3 102 (905) → 69 (27) | 0.011 | 0.00 |
| #740 at 2 % | 0.13 → 0.11 | 4.5595 → 4.5403 | 1 104 (167) → 121 (37) | 0.659 (cell c) | 0.03 |
| corundum | 0.30 → 0.28 | 15.1795 → 15.1729 | 309 (59) → 89 (13) | 0.324 (profile y) | 0.05 |
| FAP | 2.37 → 1.61 | 10.0478 → 10.0408 | 810 (164) → 106 (22) | 0.302 (cell c) | 0.06 |
| 11-BM NAC | 0.30 → 0.31 | 14.3459 → 14.3459 | 36 (8) → 29 (5) | 0.000 | 0.00 |
| 11-BM LaB₆+cBN | 0.85 → 0.81 | 13.5862 → 13.5862 | 105 (26) → 53 (7) | 0.000 | 0.00 |
| BT-1 LaMnO₃ | 85.9 → 6.58 | 16.9543 → 16.9522 | 48 479 (25 000, `LEBAIL_CYCLES_AT_CAP`) → 386 (82) | 0.335 (cell c) | 0.09 |
| `bigcell-lebail`, 2θ ≤ 90° | 16.67 → 1.74 | 3.7145 → 3.7147 | 22 910 (5 657) → 305 (149) | 0.197 (cell b) | 0.01 |
| the same, 2θ ≤ 120° | 60.98 → 3.83 | 3.7331 → 3.7334 | 44 543 (17 666) → 430 (189) | 0.306 (cell a) | 0.08 |

- The review fixes moved no answer by more than 0.000 esd, except LaMnO₃'s
  cell a by 0.061 esd. They cut iterations by 0-30 % and wall by up to 2.3×
  (the EM-metric ridge).
- Bar 1 against the fixed point, at each fit's answer: max|Δy|/σ 4e-6 (#740),
  2e-7 (2 %), 1e-8 (corundum), 3e-6 (FAP), 3e-6 (NAC), 6e-8 (LaMnO₃); bar 0.1.
  Bar 2 passes on its five families.
- Plots of every run: `~/.cache/ghostshift/rietx/wp-2316-angle5/runs/*.png`
  (scratch). LaMnO₃'s low-angle misfit (12°, 20-50°) is the same in both arms.
- The probe's `swap` put LaMnO₃ at Rwp 16.49 %; the build gives 16.95 %. The probe
  run on this tree still gives 16.49 %. The probe floored every reflection with no
  window point in range; the build keeps it, as the cycles do. With that one line
  changed the probe gives 16.9527 %, the build's figure. So LaMnO₃'s Le Bail answer
  depends on what an out-of-range intensity carries into a later stage, by
  0.46 Rwp points and about 0.5 esd in the cell. The build keeps main's convention.
- Profile of the bench case (cProfile, loaded): 57 % of the fit in the Newton
  partitions, 60 % of that in the sparse Hessian product before the free-column
  change; `_partition_terms` (unchanged) 0.9 s.
- Two variants measured and dropped: re-solving with every free reflection a full
  step would cross held on the floor, with or without a gradient test, raised the
  bench case's iterations from 3-62 to 124-300 a partition; a Hessian scattered
  from precomputed pairs ran 2× slower than scipy's product.

**Counts** (macOS arm64, worktree `[dev]` venv, on the final tree before the two
re-pins below):
- Fast selection: 1 failed, 16056 passed, 467 skipped, 30 xfailed (8 min 24 s).
- Full suite (through `serial.py`): 1 failed, 17025 passed, 478 skipped,
  47 xfailed, 1 xpassed (31 min 52 s). The xpass is a non-strict mark, not
  traced to this change.
- Each failure was a pinned trajectory that the Newton partition moved. Both
  re-pinned rows pass alone.
  - `test_extinction_gate.py`'s FAP row: the Le Bail prefit now brings a
    ×0.99 cell back to 0.33 % off, so the row starts at ×0.98.
  - `test_cell_runaway_safety.py`'s nudged triclinic row: of the starts -6
    to +6 (× 1e-14), -5, -2, +2 and +4 reach a non-finite model, so the
    nudge is -2.

**#1843 (WP-2228) waited on this WP.** Its NAC Le Bail runaway, re-measured with
its source diff applied by hand to main and to this branch (default plan, 2-24°):
main 1477 max intensity (24× median), Rwp 14.34 %; #1843 alone 3.9e4 (736×),
15.58 %; #1843 with Newton 3.6e4 (603×), 15.56 %. So the runaway is not gone. It
is the fixed point of a tail-only reflection, which Newton reaches as the cycles
did. WP-2228's option B (a Le Bail twin of Pawley's off-data ridge) is the open
route.

**Settled by Claude** (a fresh Opus reviewer, given the evidence without the
picks, chose the same on all six):
1. `lebail_tol` stays 1e-7, under Rule 5 *Arithmetic accuracy*: 1e-12 moves nothing.
2. The moved answers (≤ 0.66 plain esd) ship as the ruled method's consequence;
   each partition is at the fixed point, and the old ones had lower likelihood.
3. `LEBAIL_NEWTON_START_SHARE` is answer-invariant while the stop is met.
4. A lattice coincidence is one variable at its arriving ratio (Pawley's convention).
5. The two bar-1 xfails go.
6. A Newton iteration counts as a cycle, in the existing cap and field.

**Gotchas**
- The Hessian's free block is dense, built by a scipy sparse product and
  Cholesky-factored: O(n²) memory and O(n³) time in the free reflections. Fine at
  886; it becomes the cost at several thousand.
- `lebail_cycles` counts a Newton iteration as a cycle. An iteration costs a
  Hessian, so a partition whose line search failed every step would reach the
  25 000 cap far later than 25 000 plain cycles did. No measured partition came
  near: the dearest ran 189.
- Two phases with identical peaks are two variables kept at their arriving
  ratio. The split is the start's, as under plain cycles, and no field says so.
- A history node replayed or cherry-picked from before this change re-solves its
  partitions by Newton, so its intensities land nearer the fixed point than they
  were recorded.

**Next**
1. The acceptance's interleaved min-max over three runs on `bigcell-lebail`
   (one run each here), and the bench case's runaway guard.
2. WP-2228 option B, now that the runaway is shown to be the fixed point.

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
