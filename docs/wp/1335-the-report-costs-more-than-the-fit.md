# WP-1335 — the report costs more than the fit

Milestone: unscheduled · Status: 🔄 2026-12-24 — the strain extraction no longer builds its dense design: 4× faster at 1 175 reflections, at 1/30 of the memory, the same numbers to rounding (PR #2591). Its last solve still grows as the cube of the reflection count. Four smaller items are left in Tasks
Track: A long run is not one fit
Depends on: —
Priority: P2 2026-12-23 — unchanged: a report at about 2 100 reflections still takes minutes, so a user is still at the wall, though the 4 GB design is gone

## Goal

Building a report stops dominating the wall clock of a refinement. The
per-phase strain analysis pays for itself only where it can produce an answer,
a caller that wants both the summary and the structured report builds one
report, and the cost of `stage_reports=True` is visible in the event log
rather than inferable from a wall-clock discrepancy.

## Context

Three issues from the same campaign, all measured, all in the report path
(#245, #250, #251). Together they are the reason a 4 s fit takes 112 s to
deliver.

**#250 — `analyse_strain` pays the expensive part before the early-out.**
`report/strain.py::analyse_strain`'s per-phase loop calls
`_strain_errors(model, values, ip)` **first** (line 268), and only afterwards
computes `live` / `n_used` and takes the guard (line 282):

```python
if n_used < max(STRAIN_MIN_REFLECTIONS, len(basis) + 1):
    out.append(StrainAnalysis(...))
    continue
```

`_strain_errors` runs `_GAUSS_NEWTON_ITERATIONS = 4` iterations per phase,
each a dense `npts × 2·n_group` `np.linalg.lstsq` with `npts = len(model.tt)`
— the full pattern. **The issue's premise that the guard does not need its
output is wrong on the tree**: `_strain_errors` returns `(d_lambda, weight)`,
`weight` feeds `live` (the √weight leverage cut just below the call), and
`live.sum()` is the `n_used` the guard tests. So the hoist is not a line move.
What the guard needs is the per-reflection leverage weight, a squared column
norm of the design; the question is whether that norm can be had without the
four Gauss-Newton solves that follow. If the design columns are built once and
the norms taken before any `lstsq`, the guard hoists; if the weights are
re-formed each iteration at the updated Λ, it does not, and the saving is one
iteration's cost rather than four. Establish which before claiming the number.
Measured on a ~49 000
point three-phase fit, timed end to end against the fit's own `wall_s`:

| | end to end | fit only | ratio |
|---|---|---|---|
| run 1 | 112.75 s | 4.14 s | 27.2× |
| run 2 | 112.43 s | 4.28 s | 26.3× |

Under `cProfile`, `np.linalg.lstsq` alone is 120.1 s of 138.8 s profiled over
80 calls. The accidental control is a joint fit of the same material at
1.11–1.14×, because `MultiHistogramRefinement` has no `.report()` and none of
this executes (that gap is 1341).

**A question #250 asks rather than asserts, and it should be answered rather
than assumed:** should a phase with **no free structural parameter** get the
pass at all? Two of the three phases above were scale-only and received the
full Gauss-Newton treatment. The docstring shows the neighbouring case was
decided deliberately — *"Runs whether or not the phase already carries a
`microstrain` block: with one, the question becomes 'is there anisotropy
*left*', which is how the result gets checked after refining it"* — and that
argument is about *refined* microstrain. Whether it extends to a phase with
nothing free is a real design call.

**#251 — `summary()` offers no way to reuse the report it builds.**
`Refinement.summary(*, deliverable, plot, plan)` calls
`report = self.report(plan=plan)` (`refine.py:1935`), formats it, and returns
only the string. There is no `report=` parameter and no accessor, so

```python
summary_text = ref.summary(deliverable=...)
report = ref.report(plan=plan)
```

runs `build_report()` twice, and with it `analyse_strain`. In a batch of a few
hundred patterns that doubling is the dominant cost of the run. Three shapes
were offered and the first is the smallest: `summary(..., report=None)`
accepting a precomputed report; a `summary_with_report() -> (str, Report)`; or
caching on the instance keyed by plan.

**#245 — `stage_reports=True` costs 6.5× the fit, and falls outside the stage
brackets.** On `tests/data/11BM_NAC.fxye` with `examples/nac_11bm.py`'s own
setup, single-threaded, median of 3:

| | median | Rwp |
|---|---|---|
| `stage_reports=True` | **1.923 s** | 0.140398 |
| `stage_reports=False` | **0.296 s** | 0.140398 |

Rwp agrees to six decimals — the refinement is bit-identical, so this is pure
reporting overhead, exactly as WP-1003/1064 promised. `cProfile` on one
`stage_reports=True` fit (2.369 s cumulative): `_stage_report` 1.767 s
(**75 % of the fit**), of which March-Dollase texture 0.932 s and Stephens
strain 0.593 s, against `_run_stage` at 0.555 s (23 %). The texture and strain
analyses re-run at **every** stage — five times here — and each costs more
than the optimisation step it reports on.

**The event-log half is the part that misled a consumer.** Measured with an
`EventStream` on the same fit:

| | wall | Σ(`stage_start`→`stage_end`) | `fit_start`→`fit_end` |
|---|---|---|---|
| `stage_reports=True` | 2.044 s | 0.225 s (**11 %**) | 2.042 s (99.9 %) |
| `stage_reports=False` | 0.440 s | 0.223 s (**50 %**) | 0.438 s (99.5 %) |

The bracketed time is essentially identical in both rows — it is the solve.
The log is not missing anything (`fit_start`→`fit_end` covers ~100 % of wall
clock either way); the trap is that **summing stage durations and calling the
result "fit cost" understates it by ~9×**, and the reporter's own aggregator
walked into exactly that. A span around the stage-report work would make the
cost countable rather than inferable. Note that `EventKind` is closed and a
new kind is an `EVENT_SCHEMA_VERSION` bump (`history/events.py`), so whether
this is a new kind or a field on an existing one is a decision to take.

**No behaviour here is wrong.** It is a cost invisible until profiled, on a
flag whose name suggests it only adds output. The reporter turned it on for
every fit of a multi-hundred-pattern batch because it seemed the diligent
choice.

### Inherited

- **From WP-2348 (2026-12-23): what a cheaper strain solve may change, and one saving
  beside it.** The step limits are now named constants in `report/strain.py`
  (`_STEP_BROADEN_FWHM`, `_STEP_NARROW_FWHM`, `_STEP_AMPLITUDE`, `_SHARED_STEPS_MAX`), and
  their audit rows hold the measurements.
  - *A small error in the step is harmless.* Each per-reflection step was multiplied by a
    random relative error (three draws, the planted LaMnO₃ rows at 20° and 30°). An error
    of 4e-6, the largest #2104 measured for the sparse AᵀA route, moved r² by at most 1e-5
    and the ratio by 2.4e-6, and renamed no direction. An error of 1e-4 moved r² by at
    most 2.4e-4 and the ratio by 6e-5. The draw is even over the unknowns. A real route's error gathers in the
    weak directions near the `rcond` cut, so check the route itself on the fixture.
  - *The four per-reflection steps have not converged on an overlapped pattern*, so the
    reading depends on their count (the numbers are in WP-2004's `### Inherited`). A
    route that changes the count changes what the report says.
  - *A shared step held at its floor repeats to the cap.* Where the fit's own width is
    already too broad and the phase has no Lorentzian width to give up, each shared step
    asks for less than zero and is held, so all four run and the last ones change nothing
    (`test_the_shared_steps_are_capped_where_none_can_land`). Each costs a full column
    build. Ending the shared steps when every held group sits at its floor saves them.

- **From WP-2004 (2026-12-23): the Le Bail gap now runs until its ratio settles, and a cheaper
  Newton step would pay for it.** The gap costs 0.03-5 s on the standards, 7-16 s at 1 100
  reflections and 66-73 s at 2 900, where the rest of the report costs about 123 s (Windows, loaded).
  - *The stop.* It ends once the solve predicts under 0.1 % of the ratio still to gain, three
    iterations running (`report.schemas.LEBAIL_GAP_TOL`, `model.forward.LEBAIL_MISFIT_STREAK`). A
    Le Bail stage's own stop took 187-250 s at 2 900 reflections for a ratio at most 0.44 % away.
    A tighter setting buys little: at 0.02 % the ratio still stops up to 0.39 % low, because the
    prediction itself reads low there.
  - *Where it goes.* On fluorapatite about 65 % of the solve is the sparse product that builds the
    Hessian, in `model/forward._newton_partition`. A dense BLAS product, timed in a scratch copy,
    takes fluorapatite from 1.9 to 0.8 s and gives the same ratio to 8 decimals. It is slower
    where the matrix is sparse (LaMnO₃ at 3 % nonzero: 0.13 to 0.6 s; NAC at 11 %: 0.12 to 0.17 s),
    so it needs a choice on density. It would move the rounding of every Le Bail fit.
  - *A start from the Rietveld intensities* reaches the same ratio in 6-17 cycles where the flat
    start takes 8-28 (NAC, corundum, fluorapatite, cpd-1c). It saves up to a third of the time.
  - *Against the rest of the report, before that stop* (2026-12-23, Windows, four BLAS threads, a
    loaded machine; one simulated P 2₁2₁2₁ phase). The gap, then the rest: 0.2 and 1.8 s at 294
    reflections, 7 and 16 s at 1 030, 93 and 193 s at 2 608. The gap was the dearer half in two cases:
    186 and 123 s at 2 904 reflections, and 12 and 8 s at 616 with a Lorentzian size width of 0.3°.
  - *The start from the Rietveld intensities was tried and not taken.* On one BLAS thread it takes
    66-95 % of the flat start's processor time on six of these patterns, and the ratio agrees to 6
    parts in 10⁴ or better. The number of cycles can go up: 833 against 745 at 2 608 reflections. So
    the product that builds the Hessian is the larger saving.
  - *Cancel.* `fit(stage_reports=True, cancel=...)` reads no token while a stage report is built, so
    a stop request waits for the whole report. `lebail_update` takes a `check`; `build_report` passes
    none. Read in the code, not timed.
- **From WP-2348 (2026-12-09): the strain arm's solve is right first, and its fixture is
  here.** `_strain_errors` now runs one to four *shared* steps (one Λ and one amplitude
  for the phase, a two-column solve) before the four per-reflection solves, and every
  step sits in a halve-or-double trust region. A shared step costs a column build and no
  dense solve. A faster per-reflection solve (#2104's split by overlap cluster, or any
  other) is checked against `tests/test_strain_arm_planted.py`: its six rows name h00
  broadest or abstain, and the two 50° rows (1 146 and 1 154 reflections used, 59-72 s for
  the arm alone on darwin arm64 under load) are `slow`. Equilibrating the columns before
  the `rcond` cut was measured there and made the extraction worse (ΔΛ to −617 at 50°
  with the profile held), so the cut's scaling is not the lever.

- **From WP-2347 (2026-12-08): the strain extraction's solves grow as
  n_refl^2.6, and the report's misfit twin evaluates over windows a third of
  the pattern wide.** WP-2347's scaling audit found both. The guard row
  lands here with the fix (*The guard*, below).
  - *The growth.* Each Gauss-Newton iteration is a `gelsd` on an
    npts × 2·n_refl design, so its cost is O(npts·n_refl²) and its memory
    about 3·npts·2·n_refl·8 B. This file records the solve as dense over the
    whole pattern but never its growth with the reflection count.
  - *Measured:* `analyse_strain` alone on the bench's bigcell, idle,
    `OPENBLAS_NUM_THREADS=1` (`docs/wp/2347-probe/strain_scale.py`):

    | 2θ max | reflections | time | each solve |
    |---|---|---|---|
    | 50° | 212 | 1.57 s | 0.07 s |
    | 70° | 482 | 4.35 s | 0.5 s |
    | 90° | 886 | 14.18 s | 2.3 s |
    | 120° | 1 568 | 54.53 s | 11 s |

    That is about n_refl^1.8 end to end over the range and n_refl^2.4 over
    its last step, with the solves near n_refl^2.6. The probe compiles by
    hand, so at `compile_model`'s own default, `CLOSING_WINDOW_TOL = 1e-3`;
    at a fit's `WINDOW_AREA_TOL = 2e-2` the solves cost the same (2.0-2.6 s
    at 90°, rechecked 2026-12-08) and the design is 3-5 % nonzero. At 50 000
    points and 5 000 reflections the design is 4 GB.
  - *Under load* (load average about 9, default OpenBLAS threading), the
    50° solve took 4.9-5.6 s, 70-90× the idle single-threaded one. A report run beside other
    work can pay that; a `threadpoolctl` limit around these solves is a
    candidate.
  - *The windows.* `report()` hands `analyse_strain` the fit's own model
    (`report/__init__.py`, `report.strain = analyse_strain(model, values)`),
    not a reading model. After a plan without a closing stage that model is
    at 2e-2, so the strain design is already sparse there; it is 25-58 %
    nonzero only at 1e-3 (the probe, or a plan with a closing stage). The
    report's misfit twin (`report/__init__.py::_reading_models`) does compile
    at `CLOSING_WINDOW_TOL = 1e-3`. There a pure Lorentzian window spans
    ±318 FWHM (k = 1/(π·tol)), and the mean window is 38 % of the pattern on
    bigcell at 120°. That makes Layer 1's misfit evaluation
    O(n_refl·n_points): one `evaluate` at 57 500 points (a 0.002° step) took
    5.8 s and 665 MB, against 0.55 s and 54 MB at 2e-2.
  - *Fix order.* The strain solve's cost is the dense `gelsd`, whatever the
    windows: split it into overlap clusters, scaling each cluster's rcond to
    the global largest singular value so it reproduces the global cut. That
    only regroups arithmetic. Narrowing the misfit twin's windows (an
    O(FWHM) core plus an analytic or coarse-grid Lorentzian tail) is the
    second fix, and the one that also makes a 1e-3 strain design sparse. The
    tail change moves numbers, so it needs a ruling under DESIGN-RULES
    Rule 5 *Arithmetic accuracy*.
  - *The guard* (revised 2026-12-08). The fix lands with a count row beside
    the ones already in `tests/test_report_cost.py`, in WP-2347's form: the
    widest dense solve in `_strain_errors` is no wider than the largest
    overlap cluster, read off `_counting_lstsq`'s operand shapes, and the row
    is shown failing on the unfixed tree. The existing row
    `test_a_phase_above_the_floor_still_takes_every_gauss_newton_step`
    selects full-height solves, so the fix rewrites it. The windows have a
    count too: the total of window points, frozen at compile, bounded by a
    multiple of the summed FWHM once Rule 5 has given the tail's tolerance.
    WP-2347's bench ladder (`bench_refinement.py --session --sweep`) is
    where the report's seconds against the fit's are read at size, before
    and after.

- **From WP-2152 (2026-11-22): the strain report's θ may lag a refined λ.**
  `report/strain.py::_components` takes each line's Bragg angle off
  `model.line_wavelengths`, which is frozen at compile, through a clipped arcsin. A phase
  peak equation reading `wavelength` binds 2·d·sinθ off that θ, so the report evaluates
  it at the compile-time λ too. On a fit with λ refined, the report's widths would then
  differ from the forward model's. Not measured: whether the model the report is built
  from is compiled at the answer, which would make the gap zero, is the first check. It
  lives in the function this WP's `_strain_errors` work already opens, so it is filed
  here rather than as a WP of its own.

- **2026-10-11, from the issue triage (#245): the reporter's three paired
  timings of 2026-09-04 are not carried here.** Neutron CW, neither a
  March-Dollase nor a Stephens block, 3 292 points: 2.81 s against about
  0.55 s (5.1×). X-ray, one phase, isotropic broadening, 13 997 points: 2.92 s
  against 0.80 s (3.65×). X-ray with March-Dollase and a Stephens block,
  48 001 points: 298.22 s against 5.35 s (55.7×), with another arm at about
  26× on about 49 000 points. The reporter withdrew "scales with N_points",
  since the 13 997-point case sits below both others. They suspect the
  per-reflection texture and strain analysis at every stage, not isolated; a
  pair differing only in the Stephens block would isolate it. The same comment
  measured the bracketed `stage_start` to `stage_end` time at 2.36 s of the
  298.22 s, and says `y_obs`, `y_calc`, background and ticks are filled whether
  or not `stage_reports` is on. Checked against the tree at 7d9be3cb:
  `refine.py:4115` still says "≈2.5× the fit", `_strain_errors` is still called
  first (`report/strain.py:301`), and `references/series.md` in the skill
  already gives 6.5×.

- **From WP-1341 (2026-10-12): the joint fit waits on this WP for
  `stage_reports=`.** `MultiHistogramRefinement.fit` declines it, because one
  rung there is a report per histogram per stage, so the joint trajectory
  would cost this WP's fixed ~0.36 s times the histogram count. The reason
  is written in that method's docstring and in `docs/docs/reference/joint.md`. Once the
  per-report cost is cut, offering it there is a small change on top:
  `MultiHistogramRefinement.report(h)` already builds one histogram's report,
  and `_run_plan` has the stage boundary. Those two sentences go when it is
  offered.

- **2026-12-08, from the issue triage (#2104): on a large low-symmetry pattern
  one report costs about 60× the fit, and the rungs about 1000×.** The
  reporter's case is COD 1542181 (Ba₂SiO₄, Pnma, 443 Å³), simulated at
  0.4137 Å over 1.5-50° at 0.001° (48 500 points, about 2 100 groups). A
  1.5-3.1 s fit took 100-181 s for one `report()`. The same fit with
  `stage_reports=True` took 1 626 s, of which `stage_report_seconds` was
  1 623 s. Under `cProfile` 145 of 157 s were the four `lapack.lstsq` calls in
  `_strain_errors`, each on a 48 500 × 4 282 design. The reporter's own fits
  with rungs ran 1-4 h against 2-10 min of stages. They turned the rungs off,
  and still want one report faster.
  - *Reproduced at `2ad1d9234`*, on a substitute because COD was unreachable
    from the sandbox: `tests/data/gsas2_bt1_lamno3.cif` (LaMnO₃, Pnma,
    243 Å³) through the issue's own synthesis, 48 500 points, 1 175
    reflections. The fit took 1.3-1.8 s and one report 73-89 s, of which the
    solves were 59-72 s. `[dev]` venv, darwin arm64, single runs on a shared
    machine. The scripts are `docs/wp/2348-probe/planted.py` and `chain.py`.
  - *An overlap-cluster split buys nothing here.* On the same substitute the
    peak windows chain the pattern: at the fit's window tolerance (2e-2) they
    form 2 clusters, the larger holding 1 165 of 1 169 reflections, and at
    1e-3 they form one. The reporter found the same in the solve: the normal
    matrix AᵀA has two connected components, of 6 and 4 276 columns. So a
    split into clusters that reproduces the global cut leaves the cost where
    it is on a dense synchrotron pattern of a low-symmetry phase. Measure that
    before building any split.
  - *A route that gives nearly the same step.* The reporter solved the saved
    designs through sparse AᵀA and Aᵀb and a dense `eigh`, keeping eigenvalues
    above rcond²·λ_max. That took 11-15 s against 37-53 s per solve, and moved
    the step by 0.9e-6 to 3.9e-6 relative. Solving each connected component
    alone did no better (12.5 s). They found no gap at the cut: 254 of 4 282
    eigenvalues fall under 1e-12 of the largest, and the spectrum runs
    smoothly through it. So the cut is a regularisation, and its result needs
    the whole spectrum.
  - *Who decides.* This WP's 2026-11-02 entry sent any cut that moves a rung
    number to the maintainer. DESIGN-RULES Rule 5, *Arithmetic accuracy*
    (ruled 2026-11-19 to 11-27), now settles a speed change: it holds what a
    user reads to that user's need, read in esd, and Rule 2's pinned-number
    test does not apply. So the route above is this WP's call, settled in its
    PR with a blind check.
  - *Order.* WP-2348 (filed the same day, from #2105) finds that the same
    solve loses the planted anisotropy as the reflection count grows, and
    suspects the rcond cut on unequilibrated columns (their norms span about
    ten decades here). Make the solve right there first, on its planted
    fixture, and then make it cheaper here. A faster solve is checked against
    that fixture, which the reporter asked for.
  - *The cost a caller reads before choosing.* `refine.py`'s `stage_reports`
    docstring and the skill's `references/series.md` give 4.7-5.7× on NAC.
    The skill's `references/history.md:30` still gives "≈2.5–2.8× the fit's
    wall clock" and calls the cost flat per stage, which is the figure the
    reporter's scripts read. Its line 10 ("The first thing to do with a fit is
    read the report at every stage") reads as a default for every fit, against
    the same page's WP-1064 finding that unasked rungs bought no better
    decisions. None says that the cost grows with the square of the reflection
    count. Each should name that growth, about four solves of
    npts × (2·n_group)² per phase per rung, and say to sample rungs on a large
    cell. In the skill, as a direction without the evidence (Yue's ruling of
    2026-11-30, `docs/rulings.md`).
  - *Priority.* A user is now at the wall, which moves this WP's row from P3
    to P2. PR #2106 makes the same re-rating on WP-2347's audit. The line is
    left for that PR to change, so the two edits do not conflict.

## Non-goals

- The solver's own cost, and the exhausted-budget stop rule — 1334.
- A joint fit's `stage_reports=` (Inherited, from 1341): offered on top of
  this WP once the per-report cost is cut far enough.
  *2026-11-23, raised in the review of PR #1364:* not built, and nothing filed.
  This Non-goal keeps the reopen condition. Settled by Claude under DESIGN.md
  Rule 5 Direction ("nothing is built before a case needs it"), 2026-11-23;
  checked blind.
- Removing the per-stage report. WP-1058's rule stands: **the report at every
  stage boundary, because a run's last state is routinely its least
  informative.** This WP makes it cheap and countable, not optional-by-stealth.

## Tasks

- [x] Separate the leverage weights from the Gauss-Newton solve in
      `_strain_errors` so the reflection-count guard runs before any `lstsq`,
      if the weights admit it; measure the recovered fraction on the #250
      shape either way.
      **Done 2026-11-02, in the bound form.** The weights are re-formed every
      iteration at the updated Λ, so the exact count is not known before the
      solves. An upper bound is: a reflection with no leverage at the start
      has none later. `_strain_errors(min_reflections=)` returns the first
      iteration's weights with no solve when that bound is under the floor.
      Recovered fraction on the #250 shape: about zero, by construction. A
      solve costs npts × (2·n_group)², and a phase under the floor has fewer
      than 16 groups. The phases that cost the 120 s pass the floor. Zero-row
      trimming of the design was measured too and dropped: the windows cover
      75-100 % of the rows on LaB6+cBN and NAC, and trimming moved Λ by up to
      1.8e-7 relative.
- [x] Decide, and write down, whether a phase with no free structural
      parameter is analysed at all — the docstring argument covers refined
      microstrain and does not obviously extend.
      **Decided 2026-11-02: analysed.** Settled by Claude under the module's
      written rule (`report/strain.py`'s docstring: the subject is the
      specimen, not the residual). A held width model is where a
      directional misfit has nowhere else to show, and acting on it is the
      Layer-2 veto's call. Written into `analyse_strain`'s docstring.
- [x] `summary()` accepts a precomputed report, or returns one; the doubling
      goes away by a documented route rather than by a caller's workaround.
      **Landed in PR #259**: `summary(report=)`, refusing `plan=` beside it;
      the test counts builds at `build_report`, the seam both routes share.
- [x] A span (or field) covering the stage-report work, so a caller summing
      events sees it; decide the `EVENT_SCHEMA_VERSION` question deliberately.
      **Done 2026-11-02: a field.** `fit_end.stage_report_seconds` is the
      wall time the rungs took, absent when no rung was built, and `rietx
      events` adds it to the fit line. Settled by Claude under
      `history/events.py`'s written rule: a new key on an existing kind does
      not bump `EVENT_SCHEMA_VERSION`, a new kind does. A span kind would
      have been the first kind added for timing alone, and WP-1024's
      precedent reused existing kinds with added keys.
- [x] Document what `stage_reports=True` costs, roughly, where the flag is
      documented — the reporter would have sampled rather than enabled it
      everywhere had the tax been stated.
      **Done 2026-11-02**: `Refinement.fit`'s docstring (its "≈2.5×" gone),
      the manual's `reference/report.md` § Reports at every stage, and the
      event tables in `reference/refinement.md` and `reference/cli.md`.
- [x] Tests: a counter over `build_report` across a `summary()` + `report()`
      pair asserts **1**; a phase below the reflection floor costs no solve.
      The counter landed with PR #259 (`tests/test_termination_view.py`); the
      floor test and the bit-identity oracles are `tests/test_report_cost.py`.
- [x] Skill: `references/batch.md` — the row on when to enable
      `stage_reports`, and the row warning that per-stage sums are not fit
      cost.
      Both rows live elsewhere since the skill was split: the cost row in
      `references/series.md` (re-measured) and the sum row as § 9c.11 of
      `references/batch-operating.md` (now naming the new field).

- [x] The strain extraction's growth with the reflection count (WP-2347's A1, #2104).
      **Done 2026-12-23**: `optimize/banded.py` reduces the design to a triangle by orthogonal
      transforms over ranges of rows, and LAPACK's truncated solve takes the triangle. What was
      measured and dropped is in the 2026-12-24 entry.
- [ ] The report's misfit twin, and any closing-stage model, evaluates each peak over windows cut
      at 1e-3 of its area (Inherited, WP-2347's A2). On a wide Lorentzian peak that is a third of
      the pattern. Narrowing them moves numbers, so it needs its own grounds under Rule 5.
- [ ] A cheaper product for the Le Bail gap's Hessian, chosen on density, and a `check` from
      `build_report` so a stop request is read while a stage report is built (Inherited, WP-2004).
- [ ] The strain extraction's shared steps end when every held group sits at its floor
      (Inherited, WP-2348). Check first that the amplitude has settled by then.
- [ ] Whether the report's model is compiled at the refined λ (Inherited, WP-2152).

## Acceptance

The #245 fixture's `stage_reports=True` / `False` ratio falls well below 6.5×
with Rwp bit-identical; a `summary()` + `report()` pair builds one report.

```sh
.venv/bin/python -m pytest tests/test_report_apply.py tests/test_termination_view.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Issues #245, #250, #251 — rietx 1.3.0, `SCHEMA_VERSION` 0.16, `main` plus
  PRs #206 and #233, single-threaded, `tests/data/11BM_NAC.fxye`.
- Root CLAUDE.md § Numbers — quote wall clock as a range with its venv and
  platform, never as a figure.

## Handover log

### 2026-12-24 — the strain extraction stops building the whole pattern's matrix

The fit report asks whether a specimen's strain broadening depends on direction, and on a large
cell that question was most of the report's cost. It built a matrix of every pattern point by
every reflection, four times over. It now uses the fact that a peak is zero away from its own
place, and never builds that matrix. On simulated LaMnO₃ with 1 175 reflections the check went
from 189 s to 44-58 s, and its memory from 3.5 GB to 0.12 GB. Every number and every flag it
reports is the same to rounding. The wait is shorter and not gone: at about 2 100 reflections the
check still takes three minutes on a loaded machine, because its last step grows as the cube of
the reflection count.

*Done.* `optimize/banded.py` is new. `_triangle` reduces the per-reflection columns to a triangle
by QR over successive ranges of rows (Lawson & Hanson 1974, ch. 27), and `banded_lstsq` hands the
triangle to `lapack.lstsq` at the same `rcond`. `_strain_errors` holds each reflection group's two
columns over that group's window alone. An orthogonal transform from the left moves no singular
value and no right singular vector, so the cut discards the same directions and the minimum-norm
answer is kept. That matters on every design measured: between 2 % and 40 % of the directions fall
under the cut. The tests hold the solver to the dense call on windows that share no row, chained,
coincident and crowded peaks, and more columns than rows. They hold the whole extraction to it on
LaMnO₃ at 30°. The cost guard counts operand sizes, not seconds. It bounds the largest operand by
the triangle rather than by an overlap cluster, which is what WP-2347 had asked for, because the
windows chain these patterns into one cluster.

*Measured.* `[dev]` venv, win32 x86-64, one BLAS thread, the machine at 70-100 % load from other
runners. Each row is one run of `analyse_strain`, wall and processor seconds, and the memory it
adds. The two large-cell rows are WP-2347's cell with its windows cut at 2e-2 and at 1e-3.

| pattern | reflections, points | before | after |
|---|---|---|---|
| LaMnO₃ 20° | 89, 18 500 | 0.9 s (0.7), 101 MB | 0.2-0.4 s (0.1-0.2), 3 MB |
| LaMnO₃ 30° | 277, 28 500 | 7.7-12.4 s (3.5-7.0), 480 MB | 0.8-1.5 s (0.1-1.0), 13 MB |
| LaMnO₃ 50° | 1 175, 48 500 | 189 s (138), 3 490 MB | 44-58 s (24-32), 115 MB |
| LaMnO₃ 62° | 2 097, 60 500 | not run | 180 s (123), 309 MB |
| large cell 90°, 2e-2 | 886, 4 250 | 36 s (15), 232 MB | 13-27 s (11-24), 57 MB |
| large cell 90°, 1e-3 | 886, 4 250 | 46 s (34), 234 MB | 42 s (35), 144 MB |

- *Where it helps.* The saving is the part of the cost that grew with the pattern's length. A
  pattern with few points per reflection has little of it, as the two large-cell rows show. The
  12 250-point, 10 704-reflection pattern in #2104's last comment has more columns than points.
  It should lose the copies of its design and little of its time. Not run.
- *The same numbers.* On seven designs r² agreed to 2e-8, the ratio to 2e-9 relative, and every
  name, count and flag exactly. The leverage weights agreed to 6e-8 of the largest. The strain
  widths agreed to 2e-7 of the widest on LaMnO₃ and 1e-5 on the large cell. The dense solve moves
  as much when its own columns are reordered: 1.1e-4 against 3.8e-4 on the large cell's worst
  reflection, which carries 2e-6 of the largest leverage, and 2.0e-9 against 4e-10 on LaMnO₃.
- *What is left.* At 1 175 reflections one report takes 72 s against a 6 s fit. The four solves of
  the triangle take 54 s of it, the Le Bail gap 7 s and the texture screen 5 s.
- *Threads.* With OpenBLAS at its default on this loaded machine, the dense 18 500 × 178 solve
  took 36 s against 0.4 s on one thread. A slow report on a shared machine can be that.

*Dropped, each measured.*
- *The normal equations* (#2104's route: AᵀA, `eigh`, a cut at `rcond`²). They were 2-20 times
  faster than the dense solve. They moved one amplitude step by 0.03 to 0.67 on the four designs
  tried, where a step is held to 0.5. The cut sits at 1e-12 of the largest eigenvalue, so rounding
  exchanges the directions beside it.
- *Overlapping windows*, each solved alone and compared with its neighbour. At a margin of 225
  reflections the 1 175-reflection pattern agreed to 4e-9 and took 5.9 s. A margin read off the
  local overlap failed on the same patterns, by up to 0.5. On the large cell no margin up to a
  third of the pattern worked, because there the directions at the cut run across the whole
  pattern. It would need three tuned numbers and a whole solve to fall back on.
- *Blocks that share no rows.* There is one block on these patterns, as #2104 found.

*Practice*, from recall and not checked: GSAS-II and FullProf accumulate dense normal equations
reflection by reflection, and TOPAS solves sparse ones by conjugate gradients. None has a
per-reflection strain screen with a truncated solve, as far as is known here. The banded QR is
textbook practice for the design this one has.

*Settled by Claude*, checked blind (both picks agreed or adopted):
- The exact reduction alone, with the cubic part left. Grounds: DESIGN-RULES Rule 5, *Arithmetic
  accuracy*, and the smallest change that solves the problem. The alternatives are the two above.
- The WP stays open. The author's list held the misfit twin alone. The checker found four more
  items here with no other owner. Three are now tasks, and the fourth is done: the `fit` docstring,
  the report page and the skill's `series.md` say that a report's cost grows with the reflection count.

*Review.* `/code-review high --fix` on the code commits found nothing. It also compared the solver
with the dense call on 4 000 random designs, and the largest relative difference was 5e-10.

*Generality.* `rietx._audit` is unchanged, and the change adds no constant, threshold or fallback.

*Gates*, `[dev]` venv, win32, on the branch of PR #2586 at 0a705bf5d with this work on top. `main`
was then at 3567b5ee9, which that branch holds. The fast suite gave 22 023 passed, 633 skipped and
36 xfailed. With their slow rows, the strain, Stephens, satellite and magnetic-width files gave 301
passed and 2 xfailed, and the report, termination and LAPACK files 297 passed. The audit, help,
manual, docs and skill files gave 492 passed and 1 skipped. CI's lint steps are clean, and Vale has
no error. `reader_output` is unchanged. This session added 13 cases from 5 test functions, all in the
fast tier. The slowest took 7.7 s in one run. It is not marked `slow`, because it is the only test
that holds the whole extraction to the dense solve where directions are cut.

*Next.* The misfit twin's windows, which is the item that moves numbers and needs its grounds
first. The Le Bail Hessian product is the largest of the small ones. The slow suite on the branch
is the shift lead's to start after the sync.

- **2026-12-23** — PR #1364 merged as `a4aae64d5` and changes text only: `JointRefinement.fit`'s
  docstring, `reference/joint.md` and WP-2028's non-goal now say the report's cost is this WP's
  open work. Nothing got faster. Entry from the 2026-12-23 merge round, docs only. A joint fit's
  `stage_reports=` stays unbuilt under the settlement of 2026-11-23, and it reopens when someone
  asks for a joint fit's stage trajectory. *Next:* the strain extraction's growth with the
  reflection count (`### Inherited`, 2026-12-08), after PR #2123, which edits the same solve.

- **2026-11-02** (rulings, PR #1349) — The stage reports' cost is not
  cut further. The two cuts left were fewer Gauss-Newton steps in the
  Stephens strain arm on the intermediate rungs, or a coarser March-Dollase
  grid. Either would make the rungs' numbers less accurate than the final
  report's. Asked in chat on 2026-11-02, the maintainer answered "no idea".

  *Settled by Claude: no further cut.* Grounds: root CLAUDE.md's companion
  rule, the report at every stage boundary, exists because a run's last state
  is routinely its least informative. A cheaper, less accurate rung would
  undercut the reason the feature exists. The cost is also opt-in:
  `stage_reports` is off by default, and PR #1346 put the rungs' wall time in
  `fit_end.stage_report_seconds`, so a caller sees what it pays.

  *Acceptance.* Its "well below 6.5×" is read as met by PR #1346's measurement:
  NAC with its seven stage reports at 4.7-5.7× the bare fit, CPU seconds on a
  shared machine (the entry below has the conditions), Rwp and every report
  field bit-identical. The second half, a `summary()` + `report()` pair
  building one report, landed with PR #259.

  *Next.* A joint fit's `stage_reports=` (from WP-1341, in `### Inherited`)
  is the one open item. `MultiHistogramRefinement.fit` declines it today;
  offering it means one rung per histogram per stage, built from
  `MultiHistogramRefinement.report(h)` at `_run_plan`'s stage boundary, and
  deleting the two sentences in that docstring and in
  `docs/docs/reference/joint.md` that say why it is declined.

- **2026-11-02** — a stage report costs about a third less, with every
  report number unchanged, and its cost is now in the event log. Measured on
  this machine against `main`, a NAC fit with its seven stage reports went
  from 7.1-8.3× the bare fit to 4.7-5.7×. On the 49 000-point LaB6+cBN fit,
  the shape #250 reported, one report went from 2.85-3.13 s to 2.41-2.85 s of
  CPU, so there the cut is about a sixth. What remains is arithmetic the
  answers are made of: the Stephens strain arm's four Gauss-Newton solves,
  each a dense least-squares problem over the whole pattern, and the
  March-Dollase grid's 121 powers per angle. Cutting either further would move
  rung numbers, and that is a reader-output change for the maintainer. A
  `fit_end` now carries `stage_report_seconds`, so a caller summing events
  sees the rungs' share instead of inferring it. PR #1346.

  *Done.* Task 1 in its bound form: `_strain_errors(min_reflections=)` returns
  the first iteration's leverage, with no solve, when fewer reflections than
  the floor have leverage and tanθ > 0. The weights are re-formed every
  iteration, so only that bound is known before the solves. Task 2: a phase
  with no free structural parameter is analysed, settled by Claude under
  `report/strain.py`'s own rule that the subject is the specimen; written into
  `analyse_strain`'s docstring. Task 4: a field, not a kind, settled by
  Claude under `history/events.py`'s written rule (a key on an existing kind
  does not bump `EVENT_SCHEMA_VERSION`); `rietx events` prints it on the fit
  line. The savings beyond the task list, each bit-identical:
  `strain_basis` and `zone_boundary_candidates` are cached per group (both
  are exact-rational eliminations repeated per phase per stage); the texture
  grid is scored a block of r at a time and raises each distinct cos²α to
  its power once; a rung's `_build_result(with_geometry=False)` skips the
  bond search, which no `StageReport` field reads. Docs: `fit`'s docstring
  lost its "≈2.5×", the manual's report and event pages and the skill's
  `series.md` row and § 9c.11 carry the re-measured cost and the field.

  *Measured.* `[dev]` venv, darwin arm64, CPU seconds (`time.process_time`)
  with BLAS and kernel threads pinned to 1, on a machine at load average
  30-110 from other runners' suites, so wall clock was unusable and every
  figure is a range. Bit-identity: every field of the seven NAC rungs, the
  NAC final report and the LaB6+cBN report, dumped as JSON, is byte-identical
  to an `origin/main` snapshot (`cmp`). Recovered by the floor guard on the
  #250 shape: about zero, by construction, since a solve costs
  npts × (2·n_group)² and a phase under the floor has under 16 groups.
  Trimming the design's all-zero rows was measured and dropped: the windows
  cover 75-100 % of the rows, and trimming moved Λ by up to 1.8e-7 relative.
  The fast suite did not run locally: the machine's suite lock had six
  waiters ahead of it, so CI's fast matrix is the gate. A targeted selection
  of 23 files reaching the changed modules, on the tree merged with
  `origin/main` (e4d4f044c), gave 830 passed, 2 xfailed and 3 failed. The
  three (an audit row, the events page over its size cap) were fixed and
  their files rerun green, 124 passed. This session added 17 cases from 9
  test functions, all in `tests/test_report_cost.py`: 1.25 s together
  locally, the slowest 0.52 s. The full selection did not run: the change
  claims bit-identity, checked directly on two real-data fits.
  `reader_output`: unchanged.

  *Review.* `/code-review high --fix` found seven. Fixed four: the two floors
  shared a name, the cache docstrings quoted single figures, the manual's
  cancelled `fit_end` omitted the key, the skill claimed bit-identity
  everywhere rather than where measured. Declined three: the floor guard's
  saving is near zero (kept, because the task and its test ask for it and
  it costs one comparison); `_stage_report_seconds` is instance state that a
  kept Le Bail pass does not restore (no reader); the blocked texture grid's
  bit-identity rests on numpy summing a row as it sums a 1-D array (the
  oracle test runs on every CI platform, which is the check). The
  generality judge passed the audit row's `invariant` tier and found the
  oracle test never cut the grid into blocks of more than one r; it now
  does, at 50.

  *Gotchas.* `n_reflections_used` on a phase under the floor is now counted
  at the fitted widths rather than four steps on; the two differ only where
  a reflection's leverage crosses the 1e-6 relative cut between them, and
  were equal on the brucite fixture. The events page
  (`reference/refinement.md`) sits 11 characters under its 50 000 cap, so
  `stage_report_seconds` is named on the report page, not in the events
  table's `fit_end` row. Symmetry-equivalent texture axes cannot
  be merged without changing which of them the report names, since their
  scores tie to the last bit only by accident.

  *Next.* (1) Offer `stage_reports=` on a joint fit (Inherited, from 1341):
  the cut is a third, so the per-histogram multiple the docstring warns of
  is smaller but not gone; decide whether that is enough. (2) If the
  maintainer wants rungs cheaper still, the levers move rung numbers: fewer
  Gauss-Newton steps on intermediate rungs, or a coarser r grid there. Each
  is a reader-output change and goes to the maintainer first.

- **2026-09-03** — created, from the 2026-09-03 issue triage (issues #245,
  #250, #251). Verified on the tree that `analyse_strain` calls
  `_strain_errors` before its early-out and that `summary()` calls
  `self.report(plan=plan)` unconditionally. Re-checked the same day: the
  issue's premise that the guard does not need `_strain_errors`' output is
  wrong on the tree — `n_used` comes from the `weight` it returns — so the
  hoist is a separation, not a line move. Task 3 landed the same day as PR
  #259 on its own branch, being the one task here that needed no
  measurement.
