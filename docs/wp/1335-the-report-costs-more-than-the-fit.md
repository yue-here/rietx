# WP-1335 — the report costs more than the fit

Milestone: unscheduled · Status: 🔄 2026-12-30 — a stage report on a large cell takes about half the time or less, its matrix now factored as a band; two items are left in Tasks, one of them the maintainer's
Track: A long run is not one fit
Depends on: —
Priority: P3 2026-12-24 — was P2: the report of several minutes and the 4 GB design are gone, and what is left is cost alone, near a minute at 2 100 reflections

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

### The strain screen on `main` *(2026-12-24)*

WP-2004 replaced the four per-reflection solves this WP was re-rated for (PR #2601). The screen now
fits three width models to the pattern, each a normal matrix summed over blocks of 2 048 points
(`report/strain.py`). The points × 2·reflections design is gone. The step solve is a Cholesky
factor of a matrix of twice the reflection count, so its cost still grows as the cube of that count
and its memory as the square. The guard comes first: a phase under the reflection floor pays no
solve. `tests/test_report_cost.py` holds the three solve sizes and the blocked sum.

### Inherited

- **From WP-2004 (2026-12-23): the Le Bail gap now runs until its ratio settles, and a cheaper
  Newton step would pay for it.** The gap costs 0.03-5 s on the standards, 7-16 s at 1 100
  reflections and 66-73 s at 2 900, where the rest of the report costs about 123 s (Windows, loaded).
  - *The stop.* It ends once the solve predicts under 0.1 % of the ratio still to gain, three
    iterations running (`report.schemas.LEBAIL_GAP_TOL`, `model.forward.LEBAIL_MISFIT_STREAK`). A
    Le Bail stage's own stop took 187-250 s at 2 900 reflections for a ratio at most 0.44 % away.
    A tighter setting buys little: at 0.02 % the ratio still stops up to 0.39 % low, because the
    prediction itself reads low there.
  - *Where it goes.* Superseded on 2026-12-24, when WP-2004 itself (`5088d88071`) replaced the sparse
    product that took 65 % of the solve. The 2026-12-28 (second) entry has today's shares.
  - *A start from the Rietveld intensities* reaches the same ratio in 6-17 cycles where the flat
    start takes 8-28 (NAC, corundum, fluorapatite, cpd-1c). It saves up to a third of the time.
  - *Against the rest of the report, before that stop* (2026-12-23, Windows, four BLAS threads, a
    loaded machine; one simulated P 2₁2₁2₁ phase). The gap, then the rest: 0.2 and 1.8 s at 294
    reflections, 7 and 16 s at 1 030, 93 and 193 s at 2 608. The gap was the dearer half in two cases:
    186 and 123 s at 2 904 reflections, and 12 and 8 s at 616 with a Lorentzian size width of 0.3°.
  - *The start from the Rietveld intensities was tried and not taken.* On one BLAS thread it takes
    66-95 % of the flat start's processor time on six of these patterns, and the ratio agrees to 6
    parts in 10⁴ or better. The number of cycles can go up: 833 against 745 at 2 608 reflections. So
    the product that builds the Hessian was the larger saving. It is taken (2026-12-28, second entry).
- **From WP-2347 (2026-12-08): the report's misfit twin evaluates over windows a third of the
  pattern wide.** `report/__init__.py::_reading_models` compiles it at `CLOSING_WINDOW_TOL` = 1e-3.
  A pure Lorentzian window there spans ±318 FWHM (k = 1/(π·tol)), and the mean window is 38 % of
  the pattern on the bench's bigcell at 120°. One `evaluate` at 57 500 points took 5.8 s and
  665 MB, against 0.55 s and 54 MB at 2e-2. The candidate is a core of a few FWHM plus an analytic
  or coarse-grid Lorentzian tail. That moves numbers, so it needs grounds under DESIGN-RULES Rule 5
  *Arithmetic accuracy*. Its guard would be the total of window points, frozen at compile, bounded
  by a multiple of the summed FWHM.
- **From WP-1341 (2026-10-12): the joint fit waits on this WP for
  `stage_reports=`.** `MultiHistogramRefinement.fit` declines it, because one
  rung there is a report per histogram per stage, so the joint trajectory
  would cost this WP's fixed ~0.36 s times the histogram count. The reason
  is written in that method's docstring and in `docs/docs/reference/joint.md`. Once the
  per-report cost is cut, offering it there is a small change on top:
  `MultiHistogramRefinement.report(h)` already builds one histogram's report,
  and `_run_plan` has the stage boundary. Those two sentences go when it is
  offered.

- **2026-12-08, from the issue triage (#2104): on a large low-symmetry pattern one report cost
  about 60× the fit, and the rungs about 1000×.** The reporter's case is COD 1542181 (Ba₂SiO₄, Pnma),
  48 500 points and about 2 100 reflection groups. A 1.5-3.1 s fit took 100-181 s for one `report()`
  and 1 626 s with `stage_reports=True`. They turned the rungs off, and still want one report
  faster. *Who decides:* a speed change is this WP's call under Rule 5 *Arithmetic accuracy*, settled
  in its PR with a blind check. *What a caller reads:* the `fit` docstring, `reference/report.md`
  and the skill's `series.md` give the cost on NAC, and none says that it grows with the reflection
  count.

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
- [x] The strain extraction's growth with the reflection count (WP-2347, #2104).
      **Done 2026-12-24 by WP-2004** (PR #2601), which replaced the extraction. PR #2591, this WP's
      own cure for the old one, is superseded and not merged. The 2026-12-24 entry compares them.
- [x] The strain screen is still most of a large cell's report: 36 of 42 s at 1 175 reflections, 26 s
      of it the fit with a width per reflection. Look for a cheaper step in that fit. Ordered by
      2θ, its normal matrix is zero between peaks that share no point, so measure its bandwidth first.
      **Done 2026-12-26** (that entry): solved sparse where at most a quarter of it is nonzero.
- [ ] The misfit twin's windows (Inherited, WP-2347).
- [x] A cheaper product for the Le Bail gap's Hessian, chosen on density (Inherited, WP-2004).
      **Done 2026-12-28** (second entry). No switch on density: one product is faster on every pattern timed.
- [x] Factor the partition's Hessian as a banded matrix (2026-12-28, second entry). **Done 2026-12-30**
      (that entry): the reflections of every phase stand in one order of angle, and past a fifth of
      the rows the full factor is taken as before.
- [x] `build_report` passes a `check` to the Le Bail gap, so a stop request is read while a stage
      report is built (Inherited, WP-2004). **Done 2026-12-28** (that entry).
- [x] A large normal matrix no longer costs 60 times more on many BLAS threads than on one
      (`lapack.gram`, 2026-12-24).
- [ ] `eigh` and `solve` still slow down on every logical core (2026-12-24 entry, *Left*). The cure
      is a BLAS thread limit, which holds for the whole process, so it is the maintainer's call.
- [x] Say that a report's cost grows with the reflection count where the cost is given: the `fit`
      docstring, `reference/report.md` and the skill's `series.md` (#2104). **Done 2026-12-27.**
- [x] The strain screen finishes on a pattern whose peaks nearly all overlap (COD 4002100). **Done
      2026-12-27** (that entry): each step is solved on a working set.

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

### 2026-12-30 — a stage report on a large cell takes about half the time (ghostshift runner)

On a simulated pattern of 6 493 reflections, a short fit with stage reports took 136-143 s and
takes 41-55 s on one thread. On this PC's default of 24 threads it took 207-235 s and takes 103 s. A Le Bail fit of 886
reflections takes a sixth to a quarter less. Below about 300 reflections nothing changes that a person would
notice. No refined value moves by more than 1.1e-5 of its esd.

*The premise holds on main* (4240f87aa). The factorisation was 91 of 143 s on one thread and 182 of 235 s
on 24. On one thread it is now 2 of 41 s.

*Done.* In `model.forward._newton_partition`, the step's matrix is now solved by a banded Cholesky factor
(`scipy.linalg.solveh_banded`), as the texture screen already does.
- The reflections of every phase stand in one order of angle. Two that share no point have a zero between
  them, so the matrix is zero away from its diagonal.
- `_partition_reach` reads how far from the diagonal an entry can lie, from the points where each curve
  starts and ends. In that order the bound is exact, and in any other it is never short.
- `_partition_step` takes the band where it reaches at most a fifth of the rows (`_PARTITION_BAND`), and
  the full factor otherwise.

*Where the matrix has no band.* The full factor is taken, as before.
- *Several phases.* Listed phase by phase, their matrix has no band. In order of angle it has one: on two
  simulated phases of 2 294 reflections together, 86 of 87 steps were banded.
- *Wide tails.* A stage report's windows cover much of the pattern. On NAC, CPD 1a and fluorapatite (111
  to 329 reflections) the matrix reaches 79 to 100 % of its rows, so those reports take the full factor.
  A made pattern with one wide phase over a sharp one is the test's case.

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, no suite running). Main's partition and the
branch's in turn in one process, wall seconds, the range of the runs:

| call | reflections | runs | one thread | 24 threads |
|---|---|---|---|---|
| NAC, fit with stage reports | 140 | 5 | 3.7-4.8 to 3.7-4.7 | 4.0-5.3 to 4.0-4.2 |
| NAC, Le Bail fit | 129 | 5 | 1.1-1.2 to 1.2-1.3 | 0.96-0.98 to 0.95-0.99 |
| fluorapatite, fit with stage reports | 329 | 5 | 4.0-4.7 to 4.0-4.7 | 3.6-3.9 to 3.6-3.8 |
| fluorapatite, Le Bail fit | 329 | 5 | 8.2-9.4 to 8.0-9.7 | 7.8-8.6 to 7.8-8.8 |
| CPD 1a, report | 111 | 5 | 3.7-4.3 to 3.5-4.6 | 3.6-3.9 to 4.0-4.1 |
| Nb₁₈W₁₆O₉₃ to 90°, Le Bail fit | 886 | 3 | 8.6-9.2 to 7.1-7.6 | 12-15 to 9.3-10 |
| two simulated phases, fit with stage reports | 2 294 | 3 | 15-26 to 7.5-11 | 24-36 to 10-12 |
| simulated P 2₁2₁2₁, fit with stage reports | 3 034 | 3 | 24-37 to 11-13 | 27-53 to 14-23 |
| the same, larger | 6 493 | 1 | 136 to 55 | 207 to 103 |

- *What it costs a small pattern.* Putting the curves in order takes 3 to 15 ms a partition on NAC, CPD 1a
  and fluorapatite, timed on a loaded machine. CPD 1a's 0.2 s at 24 threads is more than that explains, and
  the partition alone was 11 ms slower there.
- *On 24 threads the gain is smaller.* On saved matrices whose band reaches 70 rows or more, the banded
  solve took 1/3 to 1.3 of the full one's time there, and 1/24 to 1/5 on one thread. OpenBLAS threads its
  small blocks too. The thread limit is still the maintainer's call (Tasks).

*Numbers at fixed parameters.* Every partition of eleven calls was solved by main's code and by the branch's
from the same inputs. The cycle counts are the same in all of them. The curves agree to 6e-9 of the highest
point. An extracted intensity moves by at most 2.9e-4 of the esd it would have with every other held. That
is on NAC, which takes the full factor both times, so it comes from the new order. Where the band is taken
the most is 2.9e-5.

*Numbers after a whole Le Bail fit*, main, branch and main again, on one BLAS thread:

| pattern | largest move of a refined value, in its esd |
|---|---|
| NAC | 0 |
| fluorapatite | 1.1e-8 |
| Nb₁₈W₁₆O₉₃ to 90° | 1.1e-5, the zero shift |
| the same to 120° | 8.5e-6 |
| two simulated phases | 3.1e-9 |

On 24 threads the largest was 3.3e-8 on fluorapatite and 5.0e-6 on Nb₁₈W₁₆O₉₃ to 90°.
Main repeated itself exactly, and every stage took the same iterations. On fluorapatite one stage's
`termination` reads `exhausted_fp64` where it read `no_descent`: both say the solver ran out of rounding. A
Rietveld fit solves the partition for its report alone, and its refined values are identical.

*Settled by Claude*, under DESIGN-RULES Rule 5 *Arithmetic accuracy*: the value 0.2. Up to it the band was
slower by 4 ms at most on made matrices of 60 to 3 000 rows. At 0.25 it took twice the full factor's time on 24
threads. One thread alone would allow 0.5. No golden moved, so none was re-pinned.

*Tests.* The banded and the full step reach the same intensities to 1e-9 on one phase, two phases and a
doublet, and a pattern with no band takes the full factor. The reach is held against the matrix itself on
100 random sets of windows.

*PR*: #2739, a draft until release 1.15.0 (#2727) lands. *Review.* `/code-review high --fix` found nothing to change. *Reader output*: unchanged.

*Generality* (the judge's verdict, summarised). `_PARTITION_BAND` holds as an invariant. It asked for "beyond
rounding" in the row, for the routing case to be named as such, and for the threads' part in the choice. All
three are in. It would change its mind if a banded and a full solve of one fit differed by a noticeable share
of an esd.

*Gates* (Windows 11, Python 3.12, `[dev]`, no jax or torch), on the final code:
- The fast selection: 28 876 passed, 658 skipped, 30 xfailed, and 1 failed. The failure asked for this
  dated entry (`tests/test_chosen_values.py`), and passes with it. The added tests took 0.1 s.
- The slow rows of 19 files that partition, report, index or run a series: 144 passed, 12 xfailed, and
  11 skipped in `test_cross_backend.py`, 8 of them for want of jax or torch.
- The full selection was not run. The branch's slow suite on GitHub is the shift lead's to start.

Next: the misfit twin's windows, the last open task that is not the maintainer's. In the 41 s stage report
above, the product that builds the same matrix is now the largest single part, at 11 s.

### 2026-12-28 (second) — a Le Bail partition takes 4 to 42 % less time (ghostshift runner)

A Le Bail fit of 886 reflections takes about a tenth less processor time on one thread and a third less
on this PC's default of 24. No refined value moves by more than 2.3e-5 of its esd. An ordinary Rietveld
fit gains nothing a person would notice, because this step is under 5 % of its report. On a large cell
another step now costs most, and it could probably cost a tenth of what it does. That is the new task.

*The premise was half stale.* The task said a sparse product took 65 % of the solve. WP-2004 replaced
that product with dense blocks of 512 points the day after it wrote the note (`5088d88071`). So the shares
were measured again on that tree (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, one BLAS thread, one run
each, wall seconds; the machine was quiet, apart from this session's own runs):

| pattern | reflections | call | whole call | product | factorisation |
|---|---|---|---|---|---|
| 11-BM NAC, CPD 1a, fluorapatite | 111-329 | report, and fit with stage reports | 0.9-4.0 | 0.01-0.09 | 0.02 or less |
| fluorapatite | 206 | Le Bail fit | 7.4 | 0.23 | 0.10 |
| Nb₁₈W₁₆O₉₃ to 90° | 886 | fit with stage reports | 3.2 | 0.40 | 0.36 |
| the same | 886 | Le Bail fit | 9.2 | 1.9 | 1.7 |
| the same to 120° | 1 568 | Le Bail fit | 44.5 | 11.8 | 15.9 |
| simulated P 2₁2₁2₁ | 3 034 | fit with stage reports | 27 | 6.0 | 14 |
| simulated P 2₁2₁2₁ | 6 493 | fit with stage reports | 183 | 29 | 114 |

A final report spends 1 to 5 % of its time in the product at every size.

*Done.* `model.forward._partition_blocks` and `_partition_hessian`, taken out of `_newton_partition`:
- A block is as long as the median peak window, between 256 and 512 points. A longer one multiplies zeros.
- Each block's product is `lapack.gram`, which does half the work of the plain product and does not stall
  on 24 threads. With 256-point blocks the plain product took 30 ms on fluorapatite there, against 17 before.
- A block's reflections run together in 2θ order, so its sum is added as one slice.
- A block is written from the matrix's own entries. scipy's indexing had cost NAC's Le Bail fit more
  than its iterations did.

*Measured.* The partitions alone, old and new in turn on the same inputs, five or nine times each:

| | NAC | NAC, Le Bail | CPD 1a | fluorapatite | the same, Le Bail | Nb₁₈W₁₆O₉₃ | the same, Le Bail |
|---|---|---|---|---|---|---|---|
| one thread | −7 % | −42 % | −4 % | −12 % | −18 % | −14 % | −18 % |
| 24 threads | −15 % | −40 % | −11 % | −10 % | −22 % | −18 % | −24 % |

Whole calls, three rounds in turn, median processor seconds:

| call | one thread | 24 threads |
|---|---|---|
| NAC, Le Bail fit | 1.11 to 1.04 | 1.12 to 1.10 |
| fluorapatite, fit with stage reports | 8.52 to 8.51 | 8.57 to 8.40 |
| Nb₁₈W₁₆O₉₃ to 90°, Le Bail fit | 12.0 to 10.7 | 19.9 to 13.3 |
| the same to 120° | 29.4 to 27.4 | not run |
| 3 034 reflections, fit with stage reports | 32.0 to 29.2 | 396 to 213 (runs from 276 to 425, then 124 to 392) |

- *Settled by Claude*, under DESIGN-RULES Rule 5 *Arithmetic accuracy*: no switch on density. No pattern
  got slower on either thread count, and the sparse product was never the fastest where it was timed.
- *Numbers at fixed parameters.* Each element of the matrix is within (points + 4) roundoffs of the exact
  sum, and a new test holds it to twice that against the plain product. Over 169 partitions the cycle
  counts are the same. The curves agree to 4e-13 of the highest point. An extracted intensity moves by at
  most 3e-4 of the esd it would have with every other intensity held. That is between reflections so close that the data barely split them. No golden moved, so none was re-pinned.
- *Numbers after a whole Le Bail fit.* Each pattern was fitted with the old product,
  the new one and the old one again:

  | pattern | BLAS threads | largest move of a refined value, in its esd | of an esd |
  |---|---|---|---|
  | NAC | 1 | 0 | 0 |
  | fluorapatite | 1 | 3.2e-8 | 8e-9 |
  | Nb₁₈W₁₆O₉₃ to 90° | 1 | 2.3e-5, the zero shift | 2e-7 |
  | the same | 24 | 2.0e-5, the zero shift | 2e-7 |
  | the same to 120° | 1 | 4.2e-6 | 4e-8 |

  The old product repeated itself exactly each time, at 24 threads too, so these moves are the change's own.
  The solver took the same iterations in every stage. One Le Bail refresh ran 33 cycles where it ran 32. No
  correlation moved by more than 8e-7. One near zero changed by 1 % of itself. A Rietveld fit solves
  the partition for its report alone, and its refined values are identical.

*Left.* **The factorisation of the same matrix is now the largest cost** on a large cell. Ordered by 2θ, the
matrix is zero away from its diagonal. On matrices saved from these fits, scipy's banded Cholesky was 9 to
50 times faster than the dense one from 500 reflections up: 2.9 to 0.22 s at 5 941 free reflections, 80 to
1.6 ms at 1 342. The answers agree to 5e-8. Converting to banded form was not timed. Several phases must be
put in 2θ order first, and small or fully overlapped patterns gain nothing.

*PR*: #2694. *Review.* `/code-review high --fix` found nothing to change. *Reader output*: unchanged.

*Generality* (the judge's verdict, summarised: its text stayed in the session that ran it). Both items hold:
`_PARTITION_BLOCK` as an invariant, and the block's length taken from the median window. It found the
constant's comment too wide, so the comment now says at which sizes 256 points are faster. It asked for a
block that is neither tiny nor whole in the test, so 100 was added.

*Gates* (Windows 11, Python 3.12, `[dev]`, no jax or torch):
- The fast selection on `9c903a5236`, before the last merge of main and the block of 100: 28 589 passed, 655
  skipped, 30 xfailed. The new test's four blocks are +4. The merge brought no Le Bail code.
- On the merged tree, the fast rows of the Le Bail, report, audit, manual and documentation tests: 481 passed, 1 skipped.
- On the merged tree, the 145 slow rows of 18 files that partition, report or index: 135 passed, 10 xfailed.
- `tests/test_cross_backend.py`: 256 passed, 303 skipped for want of a second backend, 2 xfailed.
- The full selection did not run. The branch's slow suite on GitHub is the shift lead's to start.

Next: the banded factorisation, which would take most of the wait out of a stage report on a large cell.
Then the misfit twin's windows. The thread limit is the maintainer's call.

### 2026-12-28 — a stop is read while a stage report is built (ghostshift runner)

A person who stops a fit while it builds a stage report no longer waits for the whole report. On a
simulated pattern of 8 156 reflections the wait was minutes and is now at most 3 s. No fitted
number changed. A stop there never loses the stage it follows, because that stage has already finished.

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, four BLAS threads, one run each; the
simulated phase is P 2₁2₁2₁ with 20 atoms, and the plan has two stages). Other shifts loaded the
machine, so read the waits as sizes. The wait runs from the stop to the exception. The 209 s and the
16 s were read on the tree before #2657.

| reflections, points | stop asked | before | now |
|---|---|---|---|
| 3 335, 5 800 | 1 to 3 s into the Le Bail gap | 35 s (16 s in a quieter run) | 0.5 s |
| 8 156, 29 000 | 0.3 to 1 s into the gap | 209 s (the whole gap takes 98 s in a quieter run) | 0.3-0.9 s |
| 8 156, 29 000 | 15 s into the gap | not run | 1.5-3.0 s |
| 8 156, 29 000 | as the report starts | not run | 0.6-1.8 s |

- *Where a stage report spends its time* at 8 156 reflections: the gap 98 s, the two model compiles
  1.2 s, the regions 1.0 s, the transient result 0.7 s. The texture screen took 5 s and left stage
  reports with #2657, which merged during this work. So the gap is the one part that needed a check.
- *No cancel asked.* On 11-BM NAC with six stages, `main` and this branch give the same bytes for
  the result, the models, every stage report, the final report and every history node, with history
  on and off, and with an unset token and none. Processor time for four such fits, three runs each:
  26-29 s on `main`, 24-27 s here.

*Done.*
- `report._built` takes a private `check` and hands it to `lebail_gap`, which passes it to
  `lebail_update`. It is the check the solver already uses (`_cancel_check`). It is also read before
  and after the two compiles.
- A cancel read there drops that stage report alone. The stage's node is recorded. The next stage
  reads the same token and is the one abandoned, through the existing path.
- *A sibling, found on the way.* With `history=False` a cancel in stage 2 put the models back to
  where stage 1 started, though `completed_stages` listed stage 1. Finished values are now written
  back at the end of every stage, as they were with history on.
- *From the code review.* A stop pressed in `rietx watch` during the last stage's report left
  `cancelled_by` beside a `done` run, and the GUI's agent panel printed "Fit stopped" for it. The
  recorder now drops the field once a run is done. The review's second point is the first call below.
- Three tests (four cases) in `tests/test_report_cost.py`. They count the gap's cycles and time nothing. Before the
  change, both stop tests failed, with history on and off.

*Settled by Claude*, checked blind by a fresh agent, which picked the same three:
- **A stop during the last stage's report returns the result**, one stage report short. The
  alternative was to raise with every stage listed as finished. Grounds: the refits a fit runs after
  its last stage already swallow a cancel this way, and a series would lose the whole pattern to an
  exception. The cost is that the caller's token stays set. A script that reuses one token over
  several fits gets `RefinementCancelled` from the next one unless it calls `reset()`.
- **The write-back happens with history off whether or not a token is given.** The alternative was
  only with a token, which would make the state after an error depend on the token.
- **`Refinement.report()` takes no `cancel=`.** Nothing can ask it to stop today: the GUI's stop acts
  on a run, and its report request is not one. Grounds: DESIGN-RULES Rule 5, Direction. It reopens
  when a script or the GUI needs to stop one, and the strain screen would then need a check too.

*Every other caller.* A joint fit builds no stage reports. A series passes no `stage_reports=`. A
Le Bail or Pawley fit has no gap to compute.

*Left.* After its last stage a Le Bail fit extracts its intensities once more on the answer's windows
(`_on_answer_windows`), and that partition reads no token. It is part of the result, so stopping it
needs a decision on what the fit returns. It was not timed.

*Reader output*: unchanged. *Generality*: no heuristic was added, so the judge was not run.

*Gates.* PR #2662. The fast selection on `main` at `fab5fd156` merged in: 28 229 passed, 653 skipped,
30 xfailed (Windows 11, `[dev]`, Python 3.12, eight workers). No skip is new. The added tests took
1.7 s together in that run. CI's lint steps pass, Vale included. The slow suite was not run here, since
no measured number moves; it was started on the branch.

Next: the three open tasks. The Hessian's product comes first, since the gap is now most of a stage
report. It moves the rounding of every Le Bail fit.

### 2026-12-27 — the strain screen finishes on a pattern whose peaks nearly all overlap (ghostshift runner)

COD 4002100 has 5 129 reflections and 49 499 points to 150°. Its fit takes 135 s alone, on four BLAS
threads, and took 337 s on a loaded machine. Its report had not finished after 14 minutes. It now takes 251 s alone and
took 394 s loaded. So on this pattern the report still costs more than the fit.

*The cause.* Each step of the strain screen's three width fits summed the products of every height and
width with every other, a matrix of 10 258 square, and solved over them all. Its memory grows as the
square of the reflection count. The work of a step grows between the square and the cube. On this
pattern most heights sit on zero, because the peaks are too close for the data to tell them apart.

*The cure.* A step is solved on a working set, the columns that are not held on their bounds
(`optimize/working_set.py`; Lawson & Hanson 1974, Portugal, Júdice & Vicente 1994). It is returned
only when the optimality conditions hold over every column, so it is the whole problem's step. A
pattern whose peaks are mostly apart keeps the old solve and its numbers. The choice is
`_Drawn.whole`. Two siblings got cheaper by exact means:

- The texture screen multiplies by blocks of its overlap matrix. Between two grid values of r it
  reads a polynomial through eight points, where it had formed some twenty products an axis. One
  pass at 8 285 reflections went from 40 s to 6.
- The Le Bail gap's line search tries step lengths in batches, and its products are split over the
  kernel pool. Its ratio is the same to the last bit.

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, eight BLAS threads, one run each, seconds).
"Resident" is the peak memory held. Every pattern is a public COD deposit.

| COD | reflections | fit | report, before | report, now | strain screen | Le Bail gap | resident, GB |
|---|---|---|---|---|---|---|---|
| 4002100 | 5 129 | 135 | not finished in 14 min | 251 | 182 | 99 to 58 | 7.3 now |
| 4003695 | 2 513 | 432 | 74 | 75 | 58 to 63 | 1.8 | not read |
| 2022527 | 8 285 | over 1 200 | 574 | 456 | 365 to 345 | 116 to 87 | 16.1 to 9.1 |
| 2243204 | 8 593 | over 300 | 730 | 695 | 515 to 560 | 126 to 107 | 17.5 to 9.9 |

The last two reports read a state its fit was stopped at, after 300 s. Their "now" figures predate the
change in the next paragraph, so they are too long by about 160 to 200 s.

*The first step.* It now holds every bounded column and grows the set. On COD 2022527 it had let go of
8 285 heights at once, and the box solver walked them back one face at a time in 190 s. It takes
4 s now, to the same predicted gain. The isotropic fit there went from 168 s to 7.

*Not measured:* the whole report on 2022527 and 2243204 after that change, the old tree's resident
memory on 4002100, and a fit of 2022527 or 2243204 to its end.

*Every section of the report was timed.* Those that can pass a fit's own time are the strain screen
and the Le Bail gap. The texture screen, the regions and the misfit twin take under 15 s each at
8 285 reflections. `summary(report=)` takes 0.1 s. The misfit twin and the regions hold most of the
memory: 7.1 of the 7.3 GB on COD 4002100, before the strain screen starts. That is the open task on
the twin's windows, and a cure there moves numbers.

*The answers.* Twenty trial patterns, eleven COD deposits and nine from series, were reported by
both trees at the same BLAS threads. Every number agrees to 2.1e-7 relative, apart from values below
1e-12 in size. One phase (portlandite) has texture axes tied exactly, and they swap places in the
candidate list. On COD 4002100 the three width fits end on the χ² the old solver reached in the
fits it finished.

*Settled by Claude* under DESIGN-RULES Rule 5 *Arithmetic accuracy*:

- The working set starts past a quarter of the peak pairs sharing a point, or past 6 000 unknowns.
  Using it everywhere was tried. It took 98 s in the strain screen against 63 on COD 4003695, whose peaks are mostly apart.
- The fit over the Stephens coefficients runs to its own tolerance. Stopping it at a share of the
  answer's fall would save about 8 of its 26 steps on COD 4002100 and move r² by up to 5e-4
  relative. It would not bring the report under the fit, so it was left.

*Left.* The Le Bail gap is 59 to 87 s here: 202 Newton iterations, each halving its step some
twelve times on COD 4002100. A better direction would save most of that, and it would move the
rounding of every Le Bail fit. The task on the Hessian's product stays open beside it.

`tests/test_cost_growth.py` counts the matrices and products, never seconds. Three of its counts
fail on the code before this entry.

### 2026-12-26 — the strain screen solves its matrix sparse where it is mostly zeros (ghostshift runner)

The screen takes about half the time it did on a pattern whose peaks do not all overlap. Its largest
fit has a height and a width per reflection, and two peaks that share no point have a zero between
them. `report/strain._as_solved` hands that matrix to the step solve as sparse, which the solve already
takes for a Pawley fit (WP-2315), and each step starts from the bounds the last one ended on.

*Measured* (Windows 11, Ryzen 3900X, `[dev]`, Python 3.12, processor seconds of the screen alone, one
run each; other work ran on the machine). The Lorentzian width is `instrument.profile.x` on a
4 000-point Cu Kα pattern.

| reflections | width | share nonzero | dense | sparse |
|---|---|---|---|---|
| 834 | 0.03 | not read | 13.0 | 8.4 |
| 834 | 0.1 | 0.13-0.24 | 12.5 | 6.5 |
| 834 | 0.4 | 0.35-0.54 | 17.8 | 18.0 |
| 834 | 1.5 | 0.76-0.98 | 41 | 65 |
| 1 653 | 0.03 | not read | 60 | 23 |
| 1 653 | 0.1 | not read | 47 | 27 |

So the switch is at a quarter nonzero (`_SPARSE_FILL`), and a pattern of very broad peaks keeps the
dense solve. Both solves stop at the same tolerance. The screen's r², ΔBIC and condition number
agree to 1e-9 on these patterns.

*Left.* What remains at 1 653 reflections is spread over real iterations: 667 sparse factorisations,
the solve over the strain cone and the summing of the matrix. No part of it repeats another.
The other half of a large report is the Le Bail gap and the misfit twin, whose tasks stay open.
WP-2347's entry of the same day has the sweep that measured this.

### 2026-12-24 (second) — a large product stalled on every BLAS thread (ghostshift runner)

A report on a large structure took up to five times longer on a PC with many cores than it needed
to, and most of that is gone. The cause was one matrix product. numpy forms `A @ A.T` with BLAS
`syrk`. Once the matrix has 8 rows a thread, OpenBLAS runs `syrk` on every logical core and the
threads wait on one another, so any other work on the machine stalls them all. `lapack.gram` forms
the same matrix in blocks of 96 rows, off the diagonal with `gemm`, and that did not stall.

*Measured* (Windows 11, Ryzen 3900X, 12 cores and 24 threads, `[dev]`, Python 3.12, OpenBLAS 0.3.34;
seconds of wall time, one to three runs a cell; other work ran on the machine, which moved a repeat
by up to 25 %). In the last column's session one thread took 35 s for the acridine fit and 32 s for its
report.

| | 1 thread | 4 threads | 24 (the default), before | 24, after |
|---|---|---|---|---|
| nac, SRM 660c, cpd-1a: fit | 1.0, 1.2, 3.9 | 1.0, 1.3, 3.7 | 1.1, 1.2, 3.7 | as before |
| cpd-1a report | 3.1 | 3.3 | 3.7 | 4.0 |
| acridine form IX (COD 2242872): fit | 26 | 27 | 26 | 31 |
| the same, report | 25 | 24 | 39 | 33 |
| the same report, four processes at once | 44 | 43 | 233 | 51 |
| Nb₁₈W₁₆O₉₃, 886 reflections: report | 13 | 8.6 | 64 | 16 |
| Nb₁₈W₁₆O₉₃, 886 Pawley intensities: fit | 10 | 9.8 | 91 | 43 |
| the same fit, four at once | 13 | 15 | not run | 127 |

- *By size*, at 24 threads against one: `syrk` of 300 × 2 048, 5 ms to 300-630 ms; `solve` of 100
  unknowns, 0.06 ms to 32-64 ms; `eigh` of 60, 0.3 ms to 1.6 ms; `cholesky` of 300, 0.4 ms to 1 ms.
  From 1 to 12 threads the worst was `solve`, 30 times.
- *Numbers.* Up to 96 columns the product is numpy's own call. nac, SRM 660c, cpd-1a and acridine
  are the same bits. The structural fit of the large cell moved by at most 1e-7 esd, and its esds
  by 3e-8 of themselves. A thread count already moves more: 3e-6 esd, 4e-5 of an esd.
- *The kernels' own pool* (`model/compiled.py`) makes no BLAS call and is untouched.

*Left.* What remains at 24 threads is inside LAPACK's `eigh` and `solve`, where no call site can
choose. It is 40 of the large Pawley fit's 43 s. A limit on BLAS threads during a fit would cure it,
and on OpenBLAS that limit holds for the whole process. The embedding guide names the variable.
`docs/practice.md` § BLAS threads in one process has what other packages do. The magnetic and
distortion-mode modules form a few products of the same shape. They are small and were left.

*Generality* (the `generality-review` judge, on the merge into stack 13). `lapack._GRAM_TILE`: weak as written at tier 1,
holds with its replacement row, which is applied. The setting moves time and no answer, so its tier is `invariant`, as the
table's other block sizes are. The row now says that at 12 logical cores or fewer a block still runs threaded.
- The test now also runs with blocks of 7 rows and of 10 000. The comment on the constant gives the cost at 4 and 12 threads.
- The embedding guide said "16 or more logical cores". Only a 24-thread PC was timed, so it now gives that timing.
- Not changed: the judge reads `report.strain._BLOCK_POINTS`, at tier 1, as the same kind of setting and so misfiled. It also
  notes that Macs run the blocks too, with Apple's library, and that nobody has timed that.

### 2026-12-24 — the strain extraction was replaced on main, and this WP stays open for the rest

The part of the report that made a large cell wait minutes is gone. WP-2004 replaced it for another
reason, that its verdict moved with the number of steps, and the new one is also cheaper. This WP's
own cure sped up the old extraction, so it has nothing left to act on and is not merged. A report on
a large cell is still far dearer than its fit, 42 s against 2 s, so the Goal is not met and the WP
does not close. Docs only, PR #2613.

*Measured.* `analyse_strain` on the simulated LaMnO₃ of `2348-probe/planted.py`, one BLAS thread,
loaded Windows PC, with the memory it adds. The two cures were timed in separate sessions, so read
the columns as sizes and not as a race. The #2601 times are CPU seconds (WP-2004's 2026-12-24 entry),
and the last cell is another shift's.

| reflections, points | old extraction | PR #2591 | PR #2601, on `main` |
|---|---|---|---|
| 1 175, 48 500 | 189 s, 3.5 GB | 44-58 s, 115 MB | 40 s, 248 MB |
| 2 097, 60 500 | not run | 180 s, 309 MB | 64 s, 693 MB |

Run again on `main` at `652a88196`, the first row, one run under `cProfile`: fit 2.0 s, report 42.3 s
wall and 36.2 s CPU. The strain screen is 35.6 s of it, the Le Bail gap 4.3 s and the texture screen
1.2 s.

*Why #2591 was not merged.* It made the old extraction cheaper and kept every number the same.
PR #2601 removed that extraction, so the two change the same function and only one can stand. The
draft uses less memory, and more time at 2 097 reflections.

*What #2591's branch learned* (`wp1335-strain-extraction-growth`, head `c311be982`), kept here because
the branch will not merge. It took the old design to a triangle by QR over successive ranges of rows
(Lawson & Hanson 1974, ch. 27), then solved the triangle by LAPACK's truncated solve at the same cut.
That is exact, and applies to any least-squares design whose columns are zero outside a window.
Between 2 % and 40 % of the directions fell under the cut on the designs measured. The routes it
dropped, each measured:
- *The normal equations* (#2104's route: AᵀA, `eigh`, a cut at `rcond`²). They were 2-20 times faster
  than the dense solve. They moved one amplitude step by 0.03 to 0.67 on four designs, where a step
  is held to 0.5. The cut sits at 1e-12 of the largest eigenvalue, so rounding exchanges the
  directions beside it. `main`'s screen does solve normal matrices. It compares χ² at a minimum,
  which does not depend on where along such a direction the widths sit.
- *Overlapping windows*, each solved alone and compared with its neighbour. With a margin of 225
  reflections the 1 175-reflection pattern agreed to 4e-9 and took 5.9 s. A margin read off the local
  overlap failed on the same patterns, by up to 0.5. On WP-2347's large cell no margin up to a third
  of the pattern worked.
- *Blocks that share no rows.* The windows chain these patterns into one block, as #2104 found.
- *Where it did not help.* With 886 reflections on 4 250 points it took 13-42 s against 36-46 s. The
  saving was the part of the cost that grew with the pattern's length.
- *Threads.* With OpenBLAS at its default on a loaded machine, one dense 18 500 × 178 solve took 36 s
  against 0.4 s on one thread. A slow report on a shared machine can be that.

*Inherited pruned.* Gone, because the code they describe is gone: WP-2348's two entries on the step
limits and the shared steps, WP-2347's growth table and its cluster split, and the measurements in
the #2104 entry. WP-2152's question is answered. The final report's model carries the refined
wavelength exactly. A stage report's model carries the one its stage started from. On a stage that
moved λ by 290 ppm that was the whole gap, and its effect on a width was not measured. The October
note on #245's extra timings is dropped too, since it recorded what this file does not carry.

*Settled by Claude:* the WP stays open and drops to P3. Grounds: the Goal, and the items below that no
other open WP owns. The alternative was to close it and file each item. A blind check on PR #2591 had
already picked staying open.

*Next.* The sentence on the cost's growth is the smallest task. The per-reflection fit is the one that
would shorten a wait.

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
