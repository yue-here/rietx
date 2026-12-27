# WP-1955 — a column at a zero aperture, and a column the agreement matrix cannot see

Milestone: unscheduled · Status: ✅ 2026-12-22 — tasks 1-6 and 8-11 landed (PRs #1321, #1372, #1821, #1924, #2206, #2216, #2219, #2221); task 7 measured and not built, ruled by Yue (PR #2397, closed unmerged; PR #2516)
Track: What fires, and what stays silent
Depends on: —

## Goal

The numpy analytic `axial_hl` column at H/L = 0 matches the feasible side's
one-sided difference, as the jax and torch columns already do. The
cross-backend agreement matrix checks a small column at its own scale, so a
column tiny beside the largest is checked rather than skipped. Whether the
column error moved any reported number is measured and written down.

## Context

**Where it came from.** WP-1953's second session (2026-10-12, PR #918), two
review findings it declined because they reach beyond that WP. Measured there
on macOS arm64, `[dev,jax,torch]`, Python 3.12.10.

**The column.** WP-1953 made one FCJ aperture at 0 the h → 0⁺ limit, so LM's
exact bounded step now lands H/L on 0 (`fcj.fcj_live`, `test_e8`'s verify
stage). On `test_cross_backend.py`'s `axial_one_zero` config the `axial_hl`
column at H/L = 0 has a one-sided central difference of norm 0.04696. jax and
torch meet it to rel-L2 1.5e-3
(`test_a_zero_aperture_column_meets_its_one_sided_difference`). The numpy
analytic column has norm 0.0486 and sits 0.240 rel-L2 off the same reference.
No test checks the numpy column there. The fix the review named changes how
`model/forward.py` differences the FCJ nodes at a bound, so it moves every fit
that frees an axial ratio from 0.

**Why it can matter.** A row on its bound stays in the covariance (root
CLAUDE.md, the equilibrated normal matrix, WP-1929), so the esds of S/L and its
neighbours at H/L = 0 read this column. The bound test reads the residual's
cosine with it (`LSQOutcome.residual_cosine`, WP-1434). Neither consequence is
measured.

**The matrix's cut.** `test_cross_backend.py` treats a column as dead when its
norm is under `DEAD_COL_FRAC` (1e-6) of the largest column. The axial column at
H/L = 0 is 0.047 against a largest of 1.82e6, so every backend row skips it.
That is why the traced columns' error (a jax column of norm 3360 against the
reference's 0.047, from a tie at the FCJ kink) went
unseen until CI's jax job hit a different config, and why #918 added a
dedicated test. Any column small beside the largest escapes the same way: a
moment angle near a fixed direction, a weak phase, a parameter in small units.
WP-1953 found a third of all fast-suite LM solves start with a column under
1e-6 of the largest.

**A sibling not probed.** `caglioti.py`'s `xp.maximum(g2, _MIN_GAMMA_G2)` ties
when U and V are both zero beside W on its floor. It is the only other
`minimum` or `maximum` on the traced path found sitting on a bound LM lands on.
`sharp_widths` covers W on its floor with U and V nonzero.

**Both apertures at zero** (folded from `### Inherited` on 2026-11-02).

- **From WP-2060 (2026-11-02): `profile_interval` no longer answers [0.0, 0.0] by its step alone.** A first probe past the Δχ² threshold now steps back in from the fit until one lands inside, so the axial-ratio profile of #1075's repro 1 should find a real end or a lower χ² (`fit_is_minimum=False`) instead of confirming the floor. Not re-run on repro 1. Re-measure it here before building on WP-2060's Context, which quotes the old [0.0, 0.0].
- **From WP-2003 (2026-10-26): both apertures at 0 cost an answer, not only an esd.** CPD
  sample 1b fitted independently under `qpa_plan()` ends with S/L and H/L both on their
  floors at 0 (S/L esd 251). A warm refit of 1c from that state collapses: Rwp 10.724 with
  the closing stage off, 0.791 with it on (S/L to 64.8 and 4284, `STAGE_WINDOWS_STALE`),
  against the independent 1c's 0.10901. The same start with S/L lifted to 0.011 converges at
  0.10881 in 39 evaluations. Reading: the column at the double zero is nearly flat, the first
  LM step is tens to thousands of units, and the windows sized from `AXIAL_SIZING_FLOOR` at
  compile are stale for the rest of the solve. The default CPD chain escapes only because its
  own 1b ends off the floor. Measurement and reproduction: `docs/wp/2003-batch/clashes.md`
  X17 (`measure_reseed.py --family cpd-noclose --arm status_runaway`, and the probe it
  describes). A remedy is this WP's shape one rank out, WP-1938's rule: a floor or a lift where
  the column is live, and it moves every fit that frees an aperture from 0.

- **2026-10-26 issue triage: #1075 repro 1, LM stops with both axial ratios at 0
  on `lab_bragg_brentano` from the constructor's defaults, and calls it
  converged.** Checked against the tree at c0e32ab29 (1.11.0.dev0, macOS arm64,
  numpy), the issue's script with `auto_background(...).background`: Si, Cu Kα,
  truth S/L 0.035, H/L 0.025, transparency 0.0005 (not refined by the plan),
  seed 1. The fit ends `converged`, Rwp 0.0834, S/L = H/L = 0.0 ± 103.8,
  `at_bound` True, `FLOOR_HIT` (plus `FLAT_DIRECTION`, `HIGH_CORRELATION`,
  `RESOLUTION_UNCONSTRAINED`). One more LM stage moves nothing; one TRF stage
  over the same free set reaches Rwp 0.0454 with 0.0329/0.0267, Δχ² −15 905 =
  −1 198 χ²_red·f²; LM from 1e-4 stops at 8e-5. `profile_interval` on S/L
  returns [0.0, 0.0] with `fit_is_minimum=True`. Since the issue's run on
  `d885ade2` the bound flag has started firing, and the profile has stopped
  noticing. Mechanism (the reporter's): the FCJ shift is quadratic in the
  apertures, so both columns are ~1e-6 of the largest at 0, the same scale this
  WP's matrix cut skips, and the way down is a joint move with zero,
  displacement and the widths that Gauss–Newton cannot see from a vanishing
  column. Without the transparency LM left 0 in 42 of 42 fits. This is the
  driver's handling of a small column, which this WP's non-goals give to
  WP-1953; 1953 is closed and its fix does not reach this case, so it lands
  here. Re-rated P3 → P2.

- **2026-11-02, from WP-1467 (closing): the Gaussian-width floor is this WP's
  class one parameter over.** Both bullets came to 1467 from WP-2002 (PR
  #1085, 2026-10-21), and 1467 owns only the Stephens clamp, so they move here,
  where a column read at a floor is the subject. (1) The SRM 660c and cpd-1a
  protocol answers end with high-angle reflections on `caglioti._MIN_GAMMA_G2`
  (`CONSTRAINT_ACTIVE`; a Kα2 reflection near 149.7° on LaB6, corundum past
  150° on cpd-1a). There the FD width column is 2.2e-2 off the right
  derivative, because the step moves Γ_G² by about 0.7 of the floor. A polish
  under a 5e-7 FD step or a 1e-10 floor stops 1.2 plain esd away on
  `profile.u` at χ² 0.25 % worse, and an FD step of 1e-8 does not cure it. A
  candidate fix is analytic width scalars at the clamp
  (`optimize/least_squares.py` near the width step and the scalar block, the
  clamp in `caglioti.py`). Tests: `tests/test_gaussian_width_floor.py` and
  `tests/test_cross_backend.py::test_fd_columns_hold_at_every_protocol_answer`
  (strict xfails on lab6 and cpd1a). (2) The closing stage's LaB6 answer sits
  0.908 plain esd from the converged-tails answer in `profile.u` for the same
  reason: a second recompile moves u by 1 esd and a third by 0.002.
  `tests/test_window_domain.py::test_the_closing_stage_meets_the_bar[lab6]` is
  a strict xfail citing this WP, and turns green when the clamp stops moving
  u. 1467 measured one thing nearby: from a collapsed start on synthetic LaB6
  (U, V, W and scale free) both drivers stay under the floor on 20 of 20
  reflections at χ² 6.34 against 1.01 from the true start, a stall rather than
  a hinge the fit exploits, which is why 1467 left the floor alone.
  *Superseded in part 2026-12-19 (Windows, `[dev]`, main `6ebd019f7`):* cpd-1a's answer has no
  reflection near the floor (least Γ_G² 4.8e-3 deg²). Its column fails because corundum's
  `gauss_size` and `gauss_strain` sit on their bound of 0 and are stepped by 1e-12. The closing
  stage's gap is a dropped Γ_G² row, WP-2084's mechanism. It reads 0.555 esd with main's width
  column and 0.553 with an exact one, so no work on the column closes it.

## Non-goals

- The FCJ limit itself and the traced kink: shipped in WP-1953 (#918).
- The LM driver's handling of a small column in general: WP-1953 (#923).
  The case at both apertures zero (#1075) is this WP's, since 1953's fix
  does not reach it.

## Tasks

- [x] Measure the numpy analytic `axial_hl` and `axial_sl` columns at one
      zero aperture against the one-sided difference, and find the line in
      `model/forward.py` where the node differencing departs from it. A test
      that fails on `main`.
- [x] Fix it, and re-measure the fits that free one aperture from 0:
      `test_e8`, QPA cpd-1a's `lines_axial` stage, the Stephens brucite
      protocol. Record the esds of S/L before and after.
      Reverted in PR #1321. The fix (a second-order node difference, measured
      in the first 2026-11-02 entry) strands a fit at a zero aperture, so it
      returns with task 5. Ruled by Yue 2026-11-02: split. The exact column
      lands later together with a lift off a zero aperture (task 5), as one
      reader-output change with numbers. Until then the numpy rows of the
      zero-aperture test are a strict xfail naming task 5, and the matrix
      leaves out that one column (`KNOWN_DEFECT_COLUMNS`).
      Landed 2026-11-03 with task 5 (the reverts reverted); the re-measures
      are in that day's handover entry.
- [x] The dead-column cut: count the configs whose columns fall under
      `DEAD_COL_FRAC`, and decide whether the matrix checks such a column
      against its own difference at its own scale, as the zero-aperture test
      does. Record it as `Decided YYYY-MM-DD:`.
      Decided 2026-11-02: the matrix checks every column at its own scale
      and skips only a column that is exactly zero on both sides. Two of 30
      configs had columns under the cut, nine columns in all, and every one
      was live: the aperture at zero in `axial_one_zero` (2.6e-8 of the
      largest), and in `nac` the two Biso and six background columns
      (1.3e-9 to 1.3e-7). Every backend and fp32 row met each at its own
      scale, the worst 1.8e-3 at the aperture and 2.4e-7 elsewhere, all under
      the existing bars. Settled by Claude under the WP's acceptance line (no
      backend row skips a live column for its size alone) and the
      measurement. `DEAD_COL_FRAC` stays only in the FD-step oracle, which
      is not a backend row.
- [x] Probe the Caglioti tie: U = V = 0 with W on its floor, traced against
      numpy.
- [x] Both apertures at 0: reproduce WP-2003's warm CPD collapse (X17) and
      #1075's LM stop on `lab_bragg_brentano`, and say whether one remedy (a
      floor or a lift where the column is live, WP-1938's rule) serves both.
      Land task 2's exact column with that remedy, in one change: the
      calibrate guide's second calibration (S/L freed from 0, H/L held) is
      the case the column alone breaks. Remove the strict xfail and the
      `KNOWN_DEFECT_COLUMNS` entry in `tests/test_cross_backend.py` then.
      Decided 2026-11-03: one remedy serves all three, a lift. A stage that
      frees an aperture sitting on zero starts it at `AXIAL_SIZING_FLOOR`
      (0.02), the value its windows and nodes are already sized for
      (`forward.apertures_to_lift`, both runners, recorded in
      `StageResult.seeded`). A floor cannot serve: the column at a small
      positive floor is as small as at zero. #1075 repro 1: Rwp 0.0834 on
      zero → 0.0453; X17's warm 1c: Rwp 10.73 → 0.10881; the calibrate
      guide's second calibration leaves zero again. Settled by Claude on
      those measurements. Revised 2026-11-05 under the review of #1372: the
      start is two constants of its own, `AXIAL_SL_START` 0.02 and
      `AXIAL_HL_START` 0.01, apart from `AXIAL_SIZING_FLOOR`.
- [x] The start value's evidence (added 2026-11-03 from the generality
      judge's "weak"): a start-invariance test for the lift, 0.02 against
      0.002 and 0.005 and against TRF from zero, on three unrelated families,
      one of them synchrotron (`tests/test_seed_invariance.py` is the
      roughness seed's precedent), and the exact column's comparison against
      jax at S/L and H/L from 0.001 to 0.005 and at a low-angle reflection
      under the ξ cap. The start-invariance test now moves the start alone
      (`AXIAL_SL_START`/`AXIAL_HL_START`, not the sizing floor). The rows for
      both starts and for `AXIAL_NODE_STEP` (tier 3) carry Yue's
      `approved="2026-11-17"` since ec7cbd49b; the `AXIAL_SIZING_FLOOR` row is
      left alone.
      Done 2026-12-14 (PR #2219): four families (SRM 660c LaB6, FAP, cpd-1a,
      APS 11-BM Si 640c), no row moved by more than 6e-4 plain esd; the
      columns meet jax to 2.4e-6 at 0.001-0.005 and 4e-9 under the cap. No
      constant changed. The 2026-12-14 (second session) entry has the numbers.
- [x] The Gaussian-width floor (Context, from WP-1467): the FD width column
      at `caglioti._MIN_GAMMA_G2` and the strict xfails that cite this WP
      (`test_fd_columns_hold_at_every_protocol_answer` on lab6 and cpd1a,
      `test_window_domain.py::test_the_closing_stage_meets_the_bar[lab6]`).
      Decided 2026-12-22, not built. Ruled by Yue ("Close it", on PR #2397), which replaces his
      approval of the zero slope earlier the same day. Main keeps its forward difference. The
      exact slope, the zero slope under the floor and three softer slopes were built and
      measured. Each costs a series some of its restarts, and none moves a fit by an amount a
      user would see. The code is PR #2397's branch `wp1955-gaussian-width-floor`
      (`d31acb248`), kept on origin. The 2026-12-22 (fourth session) entry has the table.
      **What reopens it:** a real fit whose answer visibly moves because of this column. The
      candidate to build then is that entry's version D. The two column xfails stay, and the
      closing-stage one is WP-2084's.
- [x] `Refinement.suggest` scores an aperture on zero from its exact,
      nearly zero column, while a stage freeing it now starts at 0.02.
      Measure whether it should score from the lifted state, as it does a
      roughness at b = 0, without manufacturing a gain (`strategy/suggest.py`
      § the seeds' history).
- [x] The curvature rescue measures a coordinate on its bound (#1991,
      Inherited 2026-12-03): `_measured_curvature` takes a one-sided second
      difference where the central one leaves the box, forward at a lower
      bound and backward at an upper one, with the inequality-row test
      applied to both outer points. Both call sites (the gate and the
      rescue) take it. Tests on the
      reporter's case: a first-trial stall, a mid-stage stall and a
      closing-stage stall each reach the clean endpoint, and a fit that never
      stalled keeps its answer.
      Landed 2026-12-13 (PR #2206). The reporter's script and data are not in
      the repo, so the tests are the driver's own: `_vanishing_column` with φ
      started on a floor or a ceiling, its column 1e-9 pointing out of the box
      from the first iteration or after one accepted step. The closing stage
      calls the same driver, and no closing-stage test was added. A fit that
      never stalled keeping its answer rests on the fast suite (no pinned
      number moved) and `test_a_run_that_never_crawls_never_measures_a_curvature`.
      Settled by Claude under established practice
      (scipy's `approx_derivative` turns one-sided at a bound) and the
      measurement, blind-checked 2026-12-13: the remedy (one-sided against a
      re-lift, a hold or nothing) and the stencil (the three-point one at the
      central step, against a four-point second-order one or a step of ε^⅓).
      The checker picked the same on both, the first a clear call and the
      second a lean.

- [x] The same stall at an inequality row (found by the review of PR #2206):
      a coordinate pinned on a row's face, such as a Stephens coefficient on
      the strain cone, still returns no curvature, since a central stencil
      that crosses a row returns `None` without trying the side inside. The
      remedy is task 9's, one-sided into the feasible side. It moves fits on
      a cone face where the gate fires, so measure the Stephens protocols
      (brucite) before and after, and find a stall to test first.
      Landed 2026-12-14 (PR #2216), narrowed: one-sided at a smooth row's
      face (a tied parameter's bound), never at an `interior` row's, whose
      face is a √ kink. So the Stephens cone, the example named above, keeps
      returning `None`. Settled by Claude, blind-checked; the 2026-12-14
      entry has the grounds and the brucite numbers (bit-identical: the
      rescue never fires there).

- [x] The traced columns when the trapezoid's kink lies past the ξ cap
      (found by task 6, 2026-12-14). Once |S/L − H/L| exceeds |tan 2θ| at a
      reflection, `fcj_offsets_weights` caps the kink at ξ_max, so the second
      quadrature segment has zero length and sits at ξ = tan 2θ, where
      cos 2φ = 1. Measured: jax's derivative of those nodes' 2φ with respect
      to S/L is NaN, and of their weights finite; arccos's infinite slope
      times a node that does not move is the likely product. jax then returns
      NaN in every column (11-BM LaB6, S/L 0.12 or 0.101 beside H/L 0 to 0.001,
      LaB6 (100) at 5.706°); numpy's columns are finite and meet the
      one-sided difference at a step of 1e-6 to 6e-4. torch shares the traced
      twin and was not measured. Reached only on the optional backends, and
      only where |S/L − H/L| passes tan 2θ: below 1.2° 2θ for the lift's
      0.02 beside a zero H/L. Test: the strict xfail row of
      `tests/test_cross_backend.py::test_the_aperture_columns_meet_jax_at_synchrotron_scale_and_under_the_cap`.
      Landed 2026-12-14 (PR #2221). The cause was as stated: a node on the
      cap reads arccos at ±1. Those nodes now take 2φ as a constant (0° below
      90° 2θ, 180° above) and arccos reads a safe 0, the package's
      double-`where`; numpy's values are unchanged. The row passes at 2.3e-9
      rel-L2. torch was finite before and after. One sibling was fixed: a
      time-of-flight bank at σ² = 0 gave jax NaN in every column
      (`forward_tof.py`, a clamp before a √).

## Acceptance

The numpy, jax and torch `axial_hl` columns at H/L = 0 meet the one-sided
difference under one bar, and no backend row skips a live column for its size
alone.

```sh
.venv/bin/python -m pytest tests/test_cross_backend.py tests/test_lab_instrument.py
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1953 (the FCJ limit, the traced kink, the curvature rule) and its second
  session's handover entry.
- Finger, L. W., Cox, D. E. & Jephcoat, A. P. (1994). *J. Appl. Cryst.*
  **27**, 892-900.

## Handover log

### 2026-12-25 — A new size for the wrong slope, from WP-2317 (no change)

CPD round-robin fits on the acceptance protocols (closing stage at 1e-3) can have a Gaussian width on its floor. Main's column
stops them short of the minimum: up to 2.2 in χ² and 0.57 esd, on V and S/L, over 15 fits. Such a solve stops `exhausted_fp64`
and reads `converged`. With the exact slope each refit settles at once, and later ones stay within 0.04 in χ². J·Δ is wrong
by up to 42 % there. Those fits already kept their width rows (WP-2084). Without that, main's own 18 answers lie up to 3.9 in χ² and 0.75
esd on V from the same minimum. V is not quotable in these fits. Phase fractions were not compared.
That is larger than the 0.24 esd known when the exact column was declined. The ruling of 2026-12-22 stands, and the number
goes to Yue with WP-2084's question. If he reopens it, version D is the candidate.

### 2026-12-22 (fourth session) — The exact width column is not built (task 7, PR #2397 closed)

The package reads how a peak's Gaussian width changes with U, V and W by taking a small step and
comparing. Close to the smallest width it allows, that reading is up to 5 % wrong at a finished
LaB6 fit. PR #2397 replaced it with the exact derivative. Measured against main, the exact form
moved no answer by an amount a user would see, and it made a temperature series recover less often
after a jump in the cell. Yue closed the PR on 2026-12-22 and main stays as it is. This entry keeps
the measurements so that nobody repeats them. It is a ghostshift runner's.

*Versions.* ε is the floor on Γ_G², 1e-8 deg² (`caglioti._MIN_GAMMA_G2`).

- **A**: main, a forward difference of the widths.
- **B**: the PR, the exact slope 1/(2Γ_G), zero under the floor where the model is flat.
- **C**: B with the slope read at max(Γ_G², k·ε), k = 3, 30 or 300. The model is unchanged.
- **D**: the model's own Γ_G follows its tangent line below 3 ε, so C's slope is that model's true
  one. A width on the floor becomes 1.15e-4° in place of 1.00e-4°.

*Measured* (macOS arm64, Python 3.12.10, `[dev,jax,torch]`, compiled tier on, rietx 1.15.0.dev0
at `d31acb248`). LaB6 cells read: furthest move in plain esd from the best minimum any of A to C
reached, how many of 12 starts end within 0.05 esd of it, mean residual evaluations. The starts move
W by 3e-12 to 5e-2 of itself. "SRM 660c" is its acceptance protocol
(`tests/test_window_domain.py::_protocol`). "Roughness" is `test_seed_invariance._pitschke_fit`, half
its starts with c seeded and half from c = 0. "Held" keeps the cell at its certificate. Series cells
read: draws of 100 that found the peaks after the first attempt, after the second fit, and after the
cold restart. The series is five synthetic LaB6 patterns under `mccusker_default`, seeds 101 to 200,
the same draws for every version. A rate's standard error is 2 to 5.

| | A | B | C, k = 3 | C, k = 30 | C, k = 300 | D |
|---|---|---|---|---|---|---|
| SRM 660c, held | 0.016; 12; 82 | 0.068; 11; 169 | 0.035; 12; 60 | 0.034; 12; 61 | 0.034; 12; 60 | 0.035; 12; 60 |
| roughness, held | 0.131; 6; 86 | 0.215; 0; 172 | 0.001; 12; 70 | 0.008; 12; 70 | 0.043; 12; 68 | 0.009; 12; 70 |
| SRM 660c, free | 0.000; 12; 69 | 0.003; 12; 67 | 0.003; 12; 67 | 0.003; 12; 66 | 0.003; 12; 65 | 0.003; 12; 67 |
| roughness, free | 0.028; 12; 80 | 0.000; 12; 76 | 0.042; 12; 76 | 0.000; 12; 76 | 0.000; 12; 75 | 0.009; 12; 76 |
| series, 2 % jump | 44 / 88 / 95 | 33 / 77 / 94 | 24 / 73 / 92 | 29 / 77 / 95 | 25 / 75 / 93 | 29 / 79 / 92 |
| series, 2.25 % | 33 / 62 / 79 | 15 / 47 / 73 | 12 / 47 / 74 | 18 / 45 / 72 | 13 / 41 / 74 | 20 / 49 / 74 |
| series, 2.5 % | 14 / 24 / 36 | 8 / 19 / 31 | 19 / 31 / 44 | 6 / 16 / 32 | 7 / 20 / 36 | 11 / 24 / 36 |

Fluorapatite is the same to every digit in all of them. NAC and cpd-1a move by under 1e-5 esd.

- *What main's column costs.* At most 0.13 esd here, on La's Biso in the roughness fit with the cell
  held. Judged on its six seeded starts alone it is 0.24, and B's is 0.39. With the cell free it is
  at most 0.03.
- *What B costs.* After the second fit it finds fewer series, 77 against 88 at 2 % (paired sign test
  p = 0.02) and 47 against 62 at 2.25 % (p = 0.008). At 2.5 %, and after the cold restart, the
  difference is within noise. With the cell held it takes twice the evaluations and ends as
  `slow_descent`.
- *C stops where the true gradient is not zero*, in all 72 of its held-cell fits. The gradient was
  taken by a central difference of the residual, which uses no Jacobian of the package. C parks two
  reflections on the floor, where the minimum has them at 2.7 to 2.9 ε. The undamped step still open
  there is 0.8 of a joint esd, and C's own slope reads it as 0.00 to 0.03. So C is another wrong slope that
  happens to help. The harm is small: seven usable descents from C's held-cell answers moved no parameter by
  more than 0.05 esd, and χ² by at most 2e-6. D's open step is at most 0.034 in every fit.
- *Why main recovers more series* was not established. Its step crosses the floor from below and
  reads a slope the model does not have, which may be what lifts a collapsed width out.
- *Also tried, single starts only.* The true gradient with C's curvature, and the floor's rows kept
  interior as the Stephens cone's are. Both ended further out than C with the cell held. A
  tolerance that counted a reflection just under the floor as on it cut the first attempt from 33 to
  7 of 100 at 2 %.

*Where the rest is.* The branch's copy of this file holds three more entries: the derivation (2026-12-20,
fourth session), the two slow failures (2026-12-22) and the zero slope (third session). The probe is
`1955-probe/width_slope.py` and its printed summary is `results.txt` beside it. It patches the
branch's code, so it runs on a checkout of the branch. It folds the scratch scripts that made the
table into one file. Twelve of their rows were re-run through it: eleven gave the same outcome, and
one series took the first attempt where the scratch script had needed the cold restart, on a last-bit
difference in how the slope is written.

*Tests.* One repair came over from the branch, and one did not.

- `test_the_lift_lands_where_trf_from_zero_does[cpd1a]` starts TRF's S/L at 1e-4 in place of 0. It is
  main's own coin toss: with main's column, 2 of 21 starts of W moved by k·1e-12 (k = 1 and 9)
  stay on S/L = 0 and miss the bar, V about 4.5 esd away. From 1e-4, 1e-6 or 1e-3 all 21 land
  0.10 esd from the lifted answer. Both were measured on main's code at `f9ef3fb51`.
- The blank frame's noise draw stays at seed 107 (`tests/test_phase_significance.py` and its
  joint-fit twin). On main its screen reads 3.03σ at all 25 starts of W moved by k·1e-14, never
  under the 3σ the test needs, and CI on Linux passes. It fell under only on the branch. Should a
  later change trip it, seed 288 reads 3.76σ or more at the same starts.

Two strict xfails gave a wrong cause and are corrected: cpd-1a's in `tests/test_cross_backend.py` and
LaB6's in `tests/test_window_domain.py`. LaB6's in the first file now names this decision.

*PR.* #2516 carries this record and the test repair.

*Forwarded.* WP-2084 § Inherited has the closing-stage cause, and the places in `src` that still blame
the clamp. WP-1460 § Inherited has zincite's row, which passes on the branch and fails on main.

*Found and not changed.* Two pages quote rates that main no longer gives. `docs/docs/concepts/fit.md` says a single
fit finds its cell in 92, 85, 37 and 4 of 100 draws from 2, 2.25, 2.5 and 3 % off. Main gave 81, 68,
33 and 3. Tutorial 05 says a warm start reached the cell 99, 81 and 42 times at 2, 2.25 and 2.5 %. Main's
series reached it 95, 79 and 36 times, restarts included, and 44, 33 and 14 on the first attempt.

*Gates* (macOS arm64, Python 3.12.10, `[dev,jax,torch]`). The fast suite ran once, with main `bc30dd5f6`
merged in (`a3dabb6f6`): 20 052 passed, 97 skipped, 31 xfailed, 0 failed. No test was added. Main then
moved by six merges and was merged again (`b29260572`), and the fast suite was not repeated. On that
tree the three edited slow tests and `tests/test_docs_consistency.py` give 68 passed, 1 skipped and 3
xfailed, the three being the strict xfails named above. Ruff and the lint job's Python steps pass.
Vale was not run, since no manual page or tutorial changed. No file under `src/` changed, so no slow suite
was started. `/code-review high --fix` found two unfilled placeholders in this entry and no code
defect.

*Next.* Nothing is left in this WP. WP-2084 owns the Γ_G² rows. The two pages' rates need one docs
commit from whoever next touches them.

### 2026-12-22 (second session) — Why PR #2397's exact width column moves two fits

The new derivative is correct wherever a peak's Gaussian width is above its floor. The two fits
move for two different reasons, and neither is an error in the new arithmetic. On LaB6 the solver
is misled by an older defect that the PR kept: just under the floor the package reports a slope
that its own model does not have. On cpd-1a the TRF fit starts from an axial-divergence ratio of
zero, and rounding decides whether it ever leaves zero. That fit also fails on main's own
column, for 2 of 21 rounding-size changes of the start. PR #2397 stays on hold. This entry is a
ghostshift runner's, and it changes no source.

*Tree.* PR #2397's branch (`55e2f0391`) merged locally with main `d3ee6cddd`. Only four WP files
conflicted, and `src` merged clean. macOS arm64, Python 3.12.10, `[dev,jax]`, compiled tier on.
"FD" is main's finite-difference column and "exact" is the PR's. S is the solver's own sum of
squares, ε is the floor on Γ_G² (`caglioti._MIN_GAMMA_G2`, 1e-8 deg²), and moves are in plain esd.

*LaB6 with the Pitschke block, default solver.*

- All stages before `roughness` end alike (S within 7e-8 relative) on identical windows and FCJ
  nodes. The two columns part in `roughness`, the last stage.
- The binding reflection is the Kα2 image at 149.714°. LM keeps it on its Γ_G² row, and the row is
  built at the cell the stage started from. The cell then refines, so the reflection's real Γ_G²
  ends 0.13 to 0.63 ε under the floor in all four fits (two starts, two columns).
- Under the floor the model is clamped, so the true slope in U, V and W is zero there. The PR
  keeps main's forward difference under the floor, and that step crosses back over it. Against
  jax, both columns are then wrong by up to 2.5 of the U column's norm.
- So LM is promised a decrease that does not exist. At the exact arm's end the undamped step
  promises ΔS = −2.07 and gives +1.95, and at 1e-4 of the step it promises −4.2e-4 and gives
  +6e-7. λ climbs to 1e6 or more and the stage stops as `exhausted_fp64`. Both columns stall. The
  exact one takes another path and stalls further out.
- With the slope set to zero under the floor, in scratch, the eight starts tried (each arm's start
  and end) reach one point. S is 18942.78880 and no parameter differs by more than about 1e-4 esd. λ ends near 1e-4.

| arm | S above that minimum | furthest parameter |
|---|---|---|
| FD, c seeded | 0.0093 | V 0.028 esd |
| FD, c from 0 | 0.0074 | W 0.03 esd |
| exact, c seeded | 0.1685 | scale 0.17 esd |
| exact, c from 0 | 0.0135 | W 0.04 esd |

The FD answer is the nearer one. It is not at the minimum either.

*cpd-1a, `solver="trf"`, the lift switched off.*

- The arms part in `lines_axial`, which frees S/L from 0. The FD arm escapes in 25 evaluations.
  The exact arm stops in 5 with S/L at 1e-17 and S 4.7 % higher (14925.1 against 14252.7).
- Below S/L of about 1e-10 the S/L gradient is rounding noise. It reads +2.6e-5 at 1e-10, where
  its trend from larger values gives −8.5e-5.
- Changing that stage's starting W by k·1e-12 relative, 31 values of k, the FD column escapes zero
  16 times and the exact column 18 times. From the exact arm's own start, the FD column stays on zero too.
- Whole fits with the instrument's starting W changed the same way (21 values of k) miss the
  test's 1.0 esd bar 2 times with FD (k = 1 and 9) and 3 times with exact (k = −2, 0 and 2). A
  miss always lands on χ²_red 1.8477, V about 4.5 esd away. k = 0 is the test, so the PR
  drew a losing number.
- A missed escape is not repaired later. `lines_axial` ends with other values of U, X and Y, and the
  width twin hold keeps them through the closing stage. Exchanging those three held values
  between the arms exchanges the answers (S 13239.2 and 13326.9). Three further closing passes
  from the worse end stay there. Within its own closing model each end is the minimum: LM and TRF
  from both ends agree.
- The FD end is the better one, by 0.66 % in χ².

*Why the solvers differ.* Only LM holds the Γ_G² rows, and holding a reflection on a stale row is
what parks it under the floor on LaB6. On cpd-1a no reflection is near the floor. The default
driver starts S/L at 0.02 (the lift), so nothing is left to chance there.

*Is the column right?* On every accepted iterate of the LaB6 fits from `profile_w` on, against jax
(worst rel-L2, 44 to 45 points for W, 31 to 32 for U and V):

| least Γ_G² | column | FD | exact |
|---|---|---|---|
| above the floor | U / V / W | 0.11 / 0.076 / 2.6e-3 | 1.4e-7 / 3.0e-7 / 3.4e-10 |
| under the floor | U / V / W | 2.5 / 0.92 / 0.17 | the same |

The jax comparison on cpd-1a was stopped unfinished, its compile being too slow. A one-sided
second-order difference replaces it, its step taken off a ladder by least own error (at most
7e-9). Over every accepted iterate of both TRF fits, the exact column is within 2.8e-6 rel-L2 of
it and the FD column within 1.9e-5 (U, V, W, `gauss_size`, `gauss_strain`; the worst is
`gauss_strain` in both). No reflection there is near the floor.

*Ruled out.*

1. A wrong column above the floor: the table above. Under the floor it is wrong, in both arms.
2. An early stop: on LaB6, `ftol` 1e-14 changes nothing (the exact arm still ends at S
   18942.957). On cpd-1a the FD column from the exact arm's start
   stays on zero down to `ftol` 1e-12. The exact column leaves it at 1e-8, so no tolerance is a cure.
3. Two valleys: on LaB6, no. There is one minimum. On cpd-1a the two ends belong to
   two closing models with different held widths.
4. Column scaling or the trust region: with the same scaling rule, the corrected slope converges
   from every LaB6 start. On cpd-1a a start changed by 1e-12 flips the outcome within one column.
5. Different windows, nodes or rows: windows and nodes are identical where each pair parts. The
   arms' LaB6 row sets differ (96 against 100), and swapping them moves S by 0.06 at most.

*Options for #2397.* None is applied.

- **(a) Zero slope under the floor, added to the PR (recommended).** `gauss_step_widths` returns its
  zero for a reflection under the floor and the caller keeps no difference. jax and
  `peak_equation_partials` already do this. Measured in scratch on the default solver: both LaB6 +
  Pitschke starts agree (χ²_red 3.565950950 each, within 5e-6 esd; at most 0.030 over 11
  changes of the start). Against main that fit moves 0.028 esd and its χ² falls. The four
  acceptance protocols move as they do under the PR (LaB6 0.003 esd, the others under 1e-4). The LaB6 seed
  test passes, as do `test_gaussian_width_floor.py`, `test_joint_report.py`,
  `test_instrument_hold_noise.py` (fast rows) and the protocol-answer column rows. The PR kept the difference because a
  review said a stage started under the floor would lose its only slope. On LaB6 started with
  every reflection far under it, that slope rescued nothing: all variants stop at χ²_red 5.110.
  A start within one ε of the floor was not tried. Limiting the zero to reflections that started
  the stage above the floor gave the same numbers.
- **(b) The rows follow the cell.** Rebuilding them at each iterate would keep the reflection on the
  real floor. It removes the cause, and may bear on WP-2084's dropped row, whose reflections
  sit at −0.6 ε after a closing stage. That link is a reading, not measured. It is a driver change,
  since the rows are frozen per solve.
- **(c) Accept the move.** A LaB6 user with this roughness model sees Biso and scale shift by 0.17
  esd, away from the minimum.
- **(d) Drop the PR.** Main keeps a U column up to 11 % wrong near the floor, and the same stall.

Option (a) does not settle the cpd-1a test, which is a coin toss on any column.
`test_the_lift_lands_where_trf_from_zero_does[cpd1a]` needs a TRF reference that starts off zero, or
an assertion that holds for either landing. A TRF user who frees S/L from 0 is protected by the
lift, which the shipped runners apply under both solvers.

*Next.* Yue picks the option. Then (a) needs the whole slow suite, a start within one ε of the
floor, and new goldens only if a golden state has a reflection under the floor. Scripts and logs are
in `~/.cache/ghostshift/rietx/pr-2397-why/` on this Mac (`b3`, `b4`, `c1`, `c3`, `c5`, `e1`, `e2`, `f1`).

### 2026-12-14 (third session) — Task 11 done (PR #2221)

The optional jax backend now gives finite axial-divergence columns when one
aperture is much larger than the other at a low-angle reflection. Before, it
returned NaN in every column there, which stops a jax fit on its first step.
The cause was the one task 6 suspected. A few quadrature points sit exactly
where arccos has an infinite slope, and they do not move. jax multiplied the
two and got NaN. The same mistake was in the time-of-flight model at zero
Gaussian width, the default, and is fixed too. The default numpy backend
computes the same numbers as before. This entry is a ghostshift runner's.

*Done.* `model/profiles/fcj.py`: in `fcj_offsets_weights`, a node with
cos 2φ = ±1 takes 2φ as the constant arccos gives there (0° or 180°), and
arccos reads 0.0 on those nodes. That is the package's double-`where`, as in
`stephens.py` and `extinction.py`. `model/forward_tof.py`: σ = √σ² read
through the same construction instead of `sqrt(maximum(var, 0))`. Tests: the
strict xfail row of the aperture-column test is now a plain row;
`test_the_fcj_nodes_past_the_cap_have_a_finite_derivative` (jax and torch,
2θ 5.706° and 178°) and
`test_a_bank_at_zero_gaussian_width_has_finite_traced_columns` (jax and
torch). Each new test was failed on purpose against the unfixed code: the
jax rows fail, the torch rows pass (torch was finite before).

*Measured* (macOS arm64, Python 3.12, venv `[dev,jax]` plus torch 2.15.0):

- Node routine, S/L 0.12 beside H/L 0.001, 16 nodes: jax's derivative of the
  8 capped nodes' 2φ was NaN at 5.706° and at 178° (the 180° side), and is
  now 0. Under the cap (S/L 0.06, H/L 0.05) the gradient is unchanged to
  every printed digit.
- Whole-model aperture columns against numpy on the 11-BM LaB6 state, 4-12°:
  past the cap jax 2.3e-9 and 2.4e-9 rel-L2, torch the same; under the cap
  2.1e-9 and 3.2e-9 on both. The row's bar is 1e-4.
- TOF bank at σ² = 0 (sig0 = sig1 = sig2 = 0): jax NaN on 899 of 7401 rows in
  every column (cell, scale, sig1), now finite. Against numpy's difference:
  scale 7e-10, cell 2.3e-3 (numpy's step on peaks this sharp). The sig1
  column reads 0 on jax, the exact derivative under the profile's σ floor;
  numpy's difference steps across that floor and is not 0. Neither is the
  feasible side's slope, which is infinite. torch was finite before.
- Fast suite (`-m "not slow"`, through `serial.py`, this branch at
  `0fe99c392` on main `1080367a2`, venv `[dev,jax]` plus torch): 18 816
  passed, 86 skipped, 31 xfailed, none failed. Against task 6's run
  (`[dev,jax]`, no torch: 324 skipped, 32 xfailed) the skips fell because
  torch rows ran, and one xfail became a pass. This branch adds 6 cases
  (4 node, 2 TOF) and turns 1 xfail into a pass. The review's later edits
  touched comments only.
- `tests/test_cross_backend.py` whole: 387 passed, 53 skipped, 2 xfailed.
- Added test seconds (local junit, `-n auto`): the TOF test 6.8 s over 2
  cases, the node test 2.3 s over 4. Both are fast-tier; the TOF jax case
  pays one trace of the bank.
- `tests.reader_output`: unchanged, exit 0.

*Review* (`/code-review high --fix`): no correctness finding. Three nits
fixed: the σ comment now names the NaN σ² case, `sample_broadening_terms`'
docstring no longer cites a softplus floor that does not exist, and the
Status and Priority lines. A fourth asked for these numbers.

*Siblings swept* (every `xp.sqrt`, `xp.arccos`, `xp.arcsin`, `xp.log`,
`** 0.2` and `xp.where` in `src/`). Already guarded by a select:
`caglioti.gaussian_fwhm`, `stephens`, `extinction`, `preferred_orientation`,
`rotation`, the expression grammar. `tof_pseudovoigt_widths` at σ = γ = 0
with γ freed is finite under the forward mode both traced backends use
(measured on jax), since a `where` passes a tangent by selection; reverse
mode would see 0·∞ in its unselected branch. Not generalised, with the
reason:
- `restraints.py` angle restraint, arccos at a straight angle: the true
  slope is infinite there, so a NaN is no 0·∞ artefact.
- `lattice.py` two-theta, arcsin of NaN past s = 1: the value itself is
  absent for a reflection out of range, by design.
- `parent_cell.py` angles, `derived.py` volume, `tof.py` d-from-TOF: an
  edge only an unphysical cell or calibration reaches.
- `forward_tof.peak_fwhm`: never inside the residual.
- `fcj_offsets_weights_batch`: numpy-only, no derivative taken.

*Gotchas.* A whole-Jacobian jax build of the TOF bank, `moving_paths=None`
and 4 free columns, peaked at 5.2 GB and was killed. Single-column `jax.jvp`
is cheap, so the new test uses it. Not investigated: a fit on jax passes
`moving_paths` and its test runs in 25 s. Also seen, not changed (a
time-of-flight call, so Mike's): at γ = 0 with γ freed, jax's γ column is 0
and numpy's difference is not (rel-L2 1.0). The jax path selects the
Gaussian shape at γ = 0, so its derivative there is the Gaussian's;
`back_to_back_pseudovoigt_derivs` refuses a γ derivative at 0 for the same
reason.

Next: task 7 (the Gaussian-width floor), the WP's last open task.

### 2026-12-14 (second session) — Task 6 done (PR #2219)

Where a fit starts an axial-divergence ratio it frees from zero does not
change the answer. Starting S/L at 0.002 or 0.005 instead of the shipped 0.02
moves no reported number by more than 6e-4 of its esd, on four real patterns:
NIST's SRM 660c LaB6, the GSAS-II fluorapatite, the CPD round robin's cpd-1a,
and APS 11-BM's Si 640c, a synchrotron pattern whose answer (0.0024) is a tenth
of the start. The only cost of the lab-scale start on synchrotron data is
iterations (130 against about 70). The exact aperture column also holds at
synchrotron-scale apertures and under the ξ cap (the low-angle limit on the
FCJ integration). One new defect turned up on the optional jax backend: past
the cap it returns NaN in every column (task 11). No constant or default
changed. This entry is a ghostshift runner's.

*Done.* `tests/test_staged_start_invariance.py`: three slow tests, one xdist
group per family. The start moved to 0.002 and 0.005 on the four families
(8 rows); TRF with the lift switched off against the lifted answer, under
`ROUTE_BAR` 1.0 (fap, cpd1a, si640c); the protocol's declared S/L against zero
plus the lift (lab6, fap). Each protocol runs with its freed S/L on zero, so the
lift fires on all four; the module docstring carries the table.
`tests/test_cross_backend.py`: `test_the_aperture_columns_meet_jax_at_synchrotron_scale_and_under_the_cap`,
numpy against jax on a synthetic LaB6 state at 11-BM's wavelength, 5 rows and
one strict xfail (task 11), bar `APERTURE_JAX_REL_MAX` 1e-4. The audit rows of
`AXIAL_SL_START`, `AXIAL_HL_START` and `AXIAL_NODE_STEP` now carry the numbers;
tier, value and Yue's 2026-11-17 approval unchanged. Task 11 filed in this WP.

*Measured* (macOS arm64, Python 3.12, venv `[dev,jax]`, compiled tier on;
largest shift against the shipped start in plain esd, every row but the
background).

| route | LaB6 | FAP | cpd-1a | Si 640c |
|---|---|---|---|---|
| S/L answer | 0.03704(26) | 0.01720(62) | 0.03929(73) | 0.002422(14) |
| lifted to 0.002 | 0.0000 | 0.0000 | 0.0005 | 0.0000 |
| lifted to 0.005 | 0.0000 | 0.0000 | 0.0006 | 0.0000 |
| TRF, no lift | stays on 0 | 0.067 | 0.100 | 0.037 |
| LM, no lift | 59.8 | 0.0000 | 0.0002 | 0.0000 |
| declared start | 0.0023 | 0.0002 | n/a | n/a |

- FAP's shipped arm starts S/L at 0.01, since its declared H/L is 0.02.
  LaB6 (S/L zeroed beside H/L 0.025) is the one family where leaving zero
  needs the lift: both drivers stay on zero there at χ² 69 % above the lifted
  answer, the displacement 60 esd off. TRF's 0.100 on cpd-1a is corundum's
  Biso, with TRF's χ² 3.8e-6 relative above LM's: an early stop.
- Iterations summed over the plan, Si 640c: 130 from 0.02, 69 and 71 from
  0.002 and 0.005, 84 with no lift. Other families: within 6 of each other.
- Columns, numpy against jax (rel-L2). Apertures 0.001-0.005, both nonzero:
  1.4e-8 to 2.4e-6 (synthetic 11-BM LaB6 and the lab `families` state alike).
  Under the cap (LaB6 (100) at 5.706°, S/L + H/L above its tan 2θ of 0.0999,
  the kink below the cap): under 4e-9. One aperture on zero beside a partner of
  0.001-0.005: the column is 1e-10 of the largest, jax and numpy disagree by
  0.2 to 300, and a whole-model one-sided difference changes by more than the
  column between steps of 1e-6 and 1e-5. Nothing resolves it, so it is not a
  row. Beside a partner of 0.02 or 0.03 all three agree to 4e-3.
- Past the cap (|S/L − H/L| above tan 2θ): jax NaN in all 7 columns over the
  capped reflection's rows. Measured in the node routine: ∂2φ/∂S/L is NaN at
  the second segment's nodes and the weights' derivative is finite. numpy's
  column is finite and meets a one-sided difference at a step of 1e-6 to 6e-4.
  torch not installed here.
- `tests.reader_output`: unchanged, exit 0.
- Fast suite (`-m "not slow"`, through `serial.py`) on this branch merged with `main` 6b18e966e: 18 551 passed, 324 skipped, 32 xfailed, none failed. This branch adds 5 passed and 1 xfailed there (the column test); the 13 lift rows are slow and passed on their own (13 passed, `-n 4 --dist loadgroup`, 19.7 s). Full suite not run: no pinned number can move.
- Added test seconds (this run's junit, this machine, under `-n auto`): the column test 14.6 s over its 5 cases, the first paying jax's compile. It stays in the fast tier because it runs only where jax is installed (CI's `[dev,jax]` job).

*Generality* (generality-review, verdict lines unedited): AXIAL_SL_START
**holds**; AXIAL_HL_START **holds**; AXIAL_NODE_STEP **holds, but one phrase
in the evidence must change before the approval is recorded** ("11-BM LaB6" is
a synthetic state). Author's answer: fixed in the row text, with the four
families marked as development data, the Si tie named, H/L's symmetry with
FAP's arm cited, and "both apertures nonzero" added. The judge suggested
re-dating the three approvals to today with `approved_by="checked"`. Not done:
Yue approved these rows himself, the values are unchanged, and the branch only
adds the evidence his approval waited on.

*Review* (`/code-review high --fix`): five fixes, committed. One xdist group
per family; the shipped start asserted per family (0.01 for FAP only); Chosen
tags on both new bars; the node-step row names task 11; a docstring's range.
Declined: `test_window_domain._shift` passes when no row was compared
(pre-existing, shared by many slow tests).

*Gotchas.* `import rietx.refine` binds the function `rietx.refine`, not the
module; patch through `sys.modules["rietx.refine"]`. The gc warning on every
git verb in this worktree is the shared repository's, not the branch's.

Next: task 7 (the Gaussian-width floor), then task 11 (the traced past-the-cap
NaN; a guard where the second segment has zero length).

- **2026-12-14** — Task 10 done (PR #2216), narrowed. The driver's rescue for a crawling
  parameter, which task 9 taught to measure a parameter on its box bound from the side
  inside, now does the same at the face of a linear inequality whose model is smooth
  there, such as the bound of a tied parameter. Before, it skipped such a parameter, and
  on a synthetic problem built that way the stage stopped at its start cost. The Stephens
  strain cone, the case the task named, is deliberately left out: its face is a
  square-root kink, where a second difference reads a number 1e5 times too large and the
  driver would hold it for the rest of the stage. The CPD brucite and corundum Stephens
  fits never reach the rescue at all, so their numbers are bit-identical. This entry is a
  ghostshift runner's.

  *Done.* `lm._measured_curvature` tries its three stencils in a fixed order (central,
  forward, backward) and takes the first whose two outer points lie in the box and cross
  no inequality row. A central stencil refused by an `interior` row returns `None`, as
  before. The order reproduces task 9's choice at a box bound exactly, and a point the
  central stencil measured reads as before, so the only new behaviour is at a smooth row
  the central stencil crossed. Both call sites (the gate and the stop's re-check) take it
  unchanged. Tests in `tests/test_lm_solver.py`: the unit reading at a smooth row's face
  (four placements, two pinning cases, a far row bit-identical), the √-face refusal, and
  the driver stall at a row (both signs, both stall points). Manual
  `theory/estimation.md` gained two sentences; the `_CURVATURE_STEP` audit row's evidence
  one clause; release note `docs/releases/unreleased/2216.numbers-that-move.md`.

  *Measured* (macOS arm64, Python 3.12, venv `[dev,jax]`).
  - The stall: `test_lm_solver`'s vanishing column with φ ≥ 0 (or ≤ 0) held by an
    inequality row instead of the box, box open. Under the old rule the run stops
    `exhausted_fp64` with λ (the damping) at 1e12, at χ² 9.571 (column pointing out from
    the first iteration) or 1.663 (after one accepted step). One-sided, each reaches the
    free minimum 0.744854 in 10-13 evaluations. A row coupling φ with another coordinate
    did not stall under the old rule; it crawled 160-195 evaluations to the same minimum,
    against 13.
  - The √ face: on (0.3 − √φ)·e^(−t) at φ = 0 the one-sided reading is 1.3e6, against
    10.3 for ‖e^(−t)‖². A synthetic peak whose width is 0.3 + 0.2·√φ (four truths, 0 to
    0.2) never reached the rescue under either rule, so no stall at a √ face has been
    seen either.
  - Brucite, Stephens protocol (`tests/test_acceptance_stephens.py`'s plan), LM with the
    cone: Rwp 0.18122963305507706 before and after, with identical stages, esds and
    codes. The isotropic LM fit (0.18640065906005993) and the corundum block fit
    (0.14559959219871882) are identical too. The rescue was called 0 times in each. The
    strain-seed sweep the module docstring tabulates (400, 1600, 3000; 800 is the
    protocol's own) gives Rwp 0.18123 at every seed under both rules, with 0 calls. So no
    pinned number moved, and none moved away from its reference. Measured on the
    every-row version; the final version differs from it only at an interior row, which
    these fits never reach.
  - Fast suite (`-m "not slow"`, through `serial.py`) on this branch merged with `main` a8193e957: 18 501 passed, 324 skipped, 31 xfailed, none failed; six test items added in `tests/test_lm_solver.py`, 0.03 s in all. `tests.reader_output`: unchanged, exit 0. CI's vale steps: 0 errors. Full suite not run. The fast suite's count of fits reaching the new branch was not measured.

  *Settled by Claude* (blind-checked by the decision-check agent, which picked the same
  and routed it to settle): at a row's face the measurement reads one-sided at every row
  but an `interior` one (option B), against every row (A) and against reverting to no
  measurement at any row (C). Grounds: the `interior` flag is the package's own statement
  that the residual is not differentiable on that face (WP-2317), the one-sided stencil
  assumes smoothness on the feasible side as scipy's does, and the √-face reading above.
  The checker called the interior half a clear call and keeping the smooth rows (against
  C) a lean, carried by the sibling rule: a tied bound is #1991's box bound held as a row.

  *Generality* (generality-review, unedited verdict lines, judged on the every-row
  version): `_CURVATURE_STEP` evidence: **holds**, with a weak case against at a √ face
  and the pre-existing gaps that its only tests use a residual linear in θ and that no
  field records a measurement. The stencil order: **holds**, kind 1, with the same √-face
  caveat. Would change either: a √-face residual where the row-face reading fires and the
  stage ends worse. Author's answer: option B removes the interior row from the change,
  and `test_an_interior_rows_face_is_not_measured` pins it.

  *Review* (`/code-review high`, run without `--fix` while a suite ran): four findings.
  The √ kink at the cone's face (important): fixed by option B. Two nits (the row test's
  50 % floor at an interior row, and the release note's band for it) are moot under B,
  since a non-interior row's floor is its face. The fourth asked for the brucite numbers
  in the record: above.

  *Not generalised.* Rows that are not flagged `interior` but have a non-smooth face are
  read one-sided: the TOF σ²(d) row (a width going as √σ²) and the Lorentzian Γ_L ≥ 0 row
  may be such. The flag is the one declaration the driver has, and the step rule trusts
  it the same way. A coordinate on its box bound and on an interior face at once is still
  read one-sided by task 9's rule. Neither has been seen to reach the rescue.

  *Gotchas.* In the synthetic flip case the first accepted step, a Gauss-Newton step of
  about 4e8 solved over the row, lands φ some 4e-7 past the row's face: a rounding of the
  step's length, older than this task, seen under both rules. Box bounds land exactly
  (`_landed`); rows have no such snap. Recorded in the test's docstring.

  Next: task 6 (the lift's start-value evidence), then task 7 (the Gaussian-width floor).

- **2026-12-13** — Task 9 done (#1991, PR #2206). A stage could stop at its
  start cost, reporting converged, when an earlier stage had left an FCJ
  aperture on 0. The driver's rescue for a crawling parameter measures that
  parameter's real curvature, but it skipped any parameter on or within one
  step of its bound. It now measures such a parameter from the side inside
  the box. A fit that never meets that case runs the same arithmetic as
  before; one that does now moves where it had stalled. #1924 (task 8) does
  not touch the driver, so it had not fixed #1991.

  *Done.* `lm._measured_curvature` takes S(x) − 2S(x+h) + S(x+2h) at a lower
  bound and the mirror at an upper one, same `_CURVATURE_STEP`, inequality
  rows checked at both outer points; `None` only when neither side fits. The
  central branch is the old arithmetic in the old order. Both call sites
  (the gate and `_turned_curvatures`) take it unchanged. Manual
  `theory/estimation.md` gained one sentence; release note
  `docs/releases/unreleased/2206.numbers-that-move.md`; the `_CURVATURE_STEP`
  audit row's evidence gained the clause that the one-sided stencil is the
  central one centred h into the box.

  *Measured* (macOS arm64, Python 3.12.10, venv `[dev]`). The reporter's
  script and npz are not in the repo, so the tests are the driver's:
  `_vanishing_column` with φ ≥ 0 (or ≤ 0) started on 0 and its column
  1e-9·bump pointing out of the box. Central-only, the run ends
  `exhausted_fp64` with λ 1e12 at its start χ² 9.571 (sign out from the first
  iteration), or at 1.663 after one accepted step (sign out from the second);
  one-sided, each reaches the free minimum 0.744854 in 10 evaluations with
  λ 0.0016. Five of the six new tests fail on main's `lm.py` (5 failed, 14
  passed in the selection, run before the sixth was added); the sixth pins
  that the stop's re-check now reads a coordinate on its bound one-sided and
  drops a held curvature that reads negative there. A 48-fit scan of a four-stage synthetic rutile fit (both
  apertures freed in stage 2, one landing on 0 by stage 3, then freed again
  with B and coordinates; seeds 1, 3, 7, start nudges k·2⁻⁵², k = 0-7) never
  stalled and gave identical output under both measurements. Targeted:
  `test_lm_solver.py`, `test_budget_and_tolerance_invariance.py`,
  `test_cross_backend.py`, `test_lab_instrument.py`: 334 passed, 238 skipped,
  23 xfailed. Fast suite (`-m "not slow"`) on this branch with
  `main` d5b132919 merged in: 17 898 passed, 548 skipped, 31 xfailed, none
  failed; six tests added, 0.03 s in all. Before the review's test and the
  merge, the bare branch gave 17 875 passed, 536 skipped, 31 xfailed, none
  failed, so no pinned number moved. Full suite not run. `tests.reader_output`:
  unchanged.

  *Settled by Claude* under established practice and the measurement,
  blind-checked 2026-12-13 by the decision-check agent, which picked the
  same on both: the remedy (one-sided difference, against re-lifting an
  aperture an earlier stage refined, holding the coordinate, or nothing; a
  clear call) and the stencil (three-point at the central step, against a
  four-point second-order stencil or a step of ε^⅓; a lean, since the
  three-point stencil is the central difference at x ± h and its value need
  only exceed the damped diagonal).

  *Generality* (generality-review, unedited verdict line): **holds.** No new
  row; the `_CURVATURE_STEP` row's evidence takes one clause (done). Its two
  gaps: no field records that a curvature measurement ran (inherited from the
  `_CURVATURE_GATE` row), and the fast suite's count of fits reaching the new
  branch was not given; the fast suite's pinned numbers stand as the
  evidence that none moved.

  *Review* (`/code-review high --fix`): five findings. Three fixed (the
  docstring's first line, its scipy sentence, the sixth test). One recorded
  as task 10: a coordinate on an inequality row's face is still unmeasured.
  One answered in task 9's note (which tests carry the "never stalled"
  clause).

  *Gotchas.* The reporter's mid-stage and closing-stage stalls were not re-run
  under the patch by anyone; the closing stage calls the same driver.

  Next: task 6 (the lift's start-value evidence), then task 7 (the
  Gaussian-width floor). If the reporter shares the script, re-run its
  mid-stage and closing-stage stalls under this branch.

- **2026-12-13** — PR #1924 (Mike's task 8, the 2026-11-30 entry below) merged
  into `main` as `696a608c61d30b441bbf9acecab66effcb9780fd`. Its two review
  rounds asked for the gain test to assert rank, `seeded`, `seed_value` and a
  gain above the noise floor rather than a ratio of two converged fits, which
  landed before the merge. Task 8 is done on `main`.

- **2026-11-30** — Task 8 measured and done: `suggest` now scores an aperture
  on zero from the stage's lift (`axial_lift_start`, S/L first), in the
  second probe build beside roughness and Stephens, with no constant of its
  own. On synthetic rutile at lab counts (truths 0.03/0.02, 0.05/0.01,
  0.035/0.025; four noise seeds each; both ratios free, or S/L alone with H/L
  held) the exact column at zero put the pair second to the {zero,
  displacement} tie at 0.63 to 0.81 of the Δχ² a refit realised; from the
  lift it leads at 0.75 to 0.98, never above. On data with both at zero the
  seeded gains are 0.00 to 1.02 against a noise floor of 9.4 to 9.8, so it
  manufactures no gain. On the tutorial fluorapatite (the next-parameter
  guide) the exact column was further off: S/L scored 14, under a floor of
  693, after the cell stage, where freeing it realises Δχ² 157 929, and the
  pair read non-separable (absorption 0.956) after the widths, where S/L
  freed alone realises 932 at t = 33. Seeded the pair leads there (1385,
  1141), above that one refit by up to 1.5×, so the guide's quoted output
  and its last paragraph move. Tests: `test_suggest_scores_an_aperture_on_zero_from_the_stages_lift`
  (fails on main: the tie leads) and the control
  `test_suggest_does_not_raise_an_aperture_the_data_lack`. Task 6's rows are
  untouched.

- **2026-11-24** — Main went red after #1372 merged, on one test that
  asserted a fit lands a value on exactly 0. Nothing in the package was
  wrong. The test's data put the aperture's best value at the bound itself,
  where the column vanishes, so the last step lands on 0 or on a few times
  1e-9 by rounding. The test now gives H/L a positive lower bound the data
  push against, which the fit lands on exactly whatever the rounding. It
  still fails when the gate it guards is removed. This entry is a ghostshift
  runner's, written so Mike can see what changed in his test; the PR is
  #1821. It is also the repair of the 2026-11-23 entry below, which the
  session-start hook flagged as missing.

  *Done.* `test_an_aperture_an_earlier_stage_refined_is_not_lifted_again`:
  H/L's model parameter is `Parameter(value=0.005, min=0.005, vary=False)`
  over data with S/L = H/L = 0. Stage 1 lifts H/L to 0.01 (the lift writes
  a row whose value equals its lower bound, `seed_floored`). The data pull
  H/L below its bound, and the bounded LM step lands it on 0.005 at the
  first accepted step, where it stays for all five. The assert reads
  `== floor` instead of `== 0.0`. The docstring says why. No package code
  changed. No checklist item corresponds; tasks 6-8 are untouched.

  *Measured* (macOS arm64, `[dev]`, Python 3.12.10, this branch).
  - CI main run 45326385396 (merge of #1819), `fast py3.14 1/4`: stage 1
    ended at H/L 4.36e-9, S/L 7.01e-5. The same code (PR head 318fae76f
    differs from main only in WP-1418's docs) passed on the PR.
    `gh run rerun --failed` (attempt 2 of the same run ID) passed. So it
    flakes on one platform with no code change.
  - Old design, stage 1's accepted H/L values: 0.0045, 0.0011, 1.0e-4,
    8.4e-7, then 0, 0, 2.0e-11, 4.1e-11, 0, 8.6e-12, 0, 0, 3.9e-10,
    1.5e-9, 0 (compiled path); the numpy path (`RIETX_COMPILED=0`) ends
    0 after 2.3e-9. No state leaks between tests. The data's optimum is the
    bound with a vanishing gradient, so steps hop on and off it.
  - New design: H/L 0.005 exactly on all five accepted steps, compiled and
    numpy paths. With `refined_before` ignored (monkeypatched
    `_run_stage`) the test fails at `res.stages[1].seeded == {}`, on both
    paths; stage 2 then seeds S/L 0.02 and H/L 0.01.
  - `tests/test_lab_instrument.py` 71 passed, 21 xfailed. Fast suite
    (`-m "not slow"`, through serial.py): 15719 passed, 452 skipped, 30
    xfailed, no failures; it ran before the docstring-only review commit.
    CI's vale steps: 0 errors. `tests.reader_output`: unchanged.
  - `/code-review high --fix`: one nit applied (the docstring named
    `apertures_to_lift` for the floor test, which lives in `seed_floored`).
    The review edited `refine.py` in this tree to check the counterfactual
    while the fast suite ran, and restored it. The suite started first, so
    its workers had most likely imported the module already; the suite
    showed no failure either way.

  *Siblings.* Searched `tests/`, `src/`, `examples/` and the manual for an
  aperture asserted exactly 0 after a fit, and for a lift assertion resting
  on one. None: line 519's `axial_hl.value == 0.0` is a held row nothing
  writes, the `test_gsas_prm.py` zeros are reader values, and the other
  `seeded == {}` asserts are the roughness seed's.

  *Not generalised.* The lift fires only on a value exactly on its bound, so
  an aperture a fit leaves at 4e-9 instead of 0 is not lifted by a later
  `run_stage` or a series warm start, where 0 would be. On noise-free rutile
  (S/L = H/L = 0.03 in the data, both freed, `run_stage`, 40 iterations)
  a start at 4.36e-9 still reached the answer, in 31 iterations against 14
  from a lifted 0. Not measured on #1075's repro or X17's warm CPD refit,
  the two cases that stalled. Next for task 6 or a successor: measure
  whether those stall from 1e-9. If they do, "on its floor" needs a
  tolerance, which is a new heuristic with an audit row.

  *Next.* Tasks 6-8 as before, task 6 first.

- **2026-11-23** (reconstructed post hoc) — One commit on PR #1372 after the
  last entry, 19f07b251 (Mike), recorded here by the 2026-11-24 repair.
  `test_an_aperture_an_earlier_stage_refined_is_not_lifted_again` had run on
  data with S/L = H/L = 0.03, so stage 1 left both apertures off zero and the
  test passed with the `refined_before` gate removed. It now runs on data
  with no axial asymmetry, reads where stage 1 left H/L off the event
  stream's last accepted evaluation, asserts that value is exactly 0, and
  asserts stage 2 seeded nothing. The same commit stopped the release note
  calling the aperture columns exact (a second-order difference, within 5e-4
  of the exact column at one zero aperture), and the note and both help
  entries now say the lift also moves a row sitting on a positive lower
  bound. The commit message gives these reasons; nothing else is known.

- **2026-11-05** — Yue's review of #1372, six items before merge (ghostshift
  autopilot `ap_1372_1`, Sonnet; Yue's checks quoted below are his).

  1. *Two lifted ratios on the S/L = H/L line.* The pattern is symmetric in
     the pair, so at equal values the columns are identical and a step keeps
     them equal. The start is now two constants, S/L 0.02 and H/L 0.01, and
     `forward.axial_lift_start` gives a ratio the other ratio's number when
     its own would equal its partner's value (S/L declared 0.02, H/L lifted:
     H/L 0.01; H/L declared 0.01: H/L 0.02; and so on). Probe (this branch,
     synthetic rutile at lab counts, strongest line about 68 000, a stage
     freeing only the two ratios from 0/0, four seeds, truths 0.05/0.01 and
     0.035/0.025): both started at 0.02, 4 of 8 fits ended on the line
     (0.0332/0.0332 twice, 0.0303/0.0303 twice); from 0.02/0.01, 0 of 8 did,
     and each reached the true pair, S/L and H/L exchanged in all eight, as
     the symmetry allows. The seeds differ from Yue's, so the 4 of 8 is not
     his 3 of 8. New test `test_two_lifted_apertures_do_not_stop_on_the_equal_line`
     (unequal truth); it fails with the two starts set equal.
  2. *A hand-freed aperture.* The gate was "in the free set before the stage",
     which `set_vary` then `run_stage` satisfies. It is now "an earlier stage
     of this fit refined it": `_run_stage(refined_before=…)`, filled by the
     plan loop in `fit` and the joint runner, empty for `run_stage`. Test
     `test_an_aperture_the_caller_freed_by_hand_is_lifted_too`; the closing-stage
     test now runs a two-stage plan through `fit`.
  3. *Audit rows.* `AXIAL_SL_START`, `AXIAL_HL_START` and `AXIAL_NODE_STEP`
     (was a local `h_ax`) are module constants with tier-3 rows, no `approved`;
     `AXIAL_SIZING_FLOOR`'s row is untouched and `StageResult.seeded`'s is
     amended. The sizing-floor invariance test says it moves only forward's
     binding. The one `approved` test on the three new rows stays red until Yue
     writes the date (the documented waiting state).
  4. *Docstrings* of `apertures_to_lift`: a row on its floor is moved (a typed 0
     and value = min = 0.005), the small-floor sentence now says Yue's
     measurement (any start 0.001 to 0.05 cured repro 1 with S/L alone), and the
     0.0834 → 0.0453 figures are marked as the two-ratio route no shipped plan
     takes since WP-2012 (the shipped one: 0.0831 → 0.0630).
  5. *Joint runner.* Test `test_the_lift_starts_off_the_partners_value_in_a_joint_fit`
     covers all four rows; the docstring of `axial_lift_start` says the two
     histograms may end on opposite orders of the pair.
  6. *Records.* `docs/practice.md` § Axial divergence at zero carries the
     start; `docs/releases/1.12.0.md` has a "Numbers that move" note; the
     `test_e8` row above is marked measured before WP-2012.

  *Reader output.* Yue's follow-up ruled: leave the lift out of the printed
  output; `StageResult.seeded` records it, which Rule 4 asks. Settled by
  Claude under Yue's 2026-11-01 reader-output ruling and Rule 4. On LaB6,
  cutting the pattern from below until S/L could not be seen left no value
  resting at 0.02 with a small esd (Yue's measurement).

  *Follow-up, not blocking.* The S/L = H/L line trap predates this PR: any
  two-column stage started at equal values meets it, and `HIGH_CORRELATION`
  fires with "the data does not separate them", which is wrong for this case.
  A diagnostic there is worth a WP (Yue's suggestion; `OWED_BY_US.md` row).

- **2026-11-03** — A fit that frees an axial-divergence ratio sitting on zero
  now leaves zero. Each stage that newly frees S/L or H/L at zero starts it at
  0.02, the value its peak windows were already sized for. With that in place
  the exact aperture column, reverted from PR #1321, is back. Three cases that
  stalled or collapsed are cured: issue #1075's lab fit that stopped
  `converged` at S/L = H/L = 0 (Rwp 0.0834 → 0.0453 on four seeds of four),
  WP-2003's warm CPD series refit that collapsed (Rwp 10.73 → 0.10881, against
  the independent fit's 0.10901), and the calibrate guide's second
  calibration. A positive floor was ruled out: the column at a small floor is
  as flat as at zero. The start value 0.02 has one real lab family behind it
  and no synchrotron one, so the generality judge rated it weak, and task 6
  holds the evidence it asks for. This entry is a ghostshift runner's; the PR
  is #1372.

  *Done.* Task 2: the four reverts of #1321 reverted (one commit), so
  `_aperture_node_derivs` (second-order, h = 3e-6, mirrored at the kink), its
  gap test, the batched-bases oracle and the `srm660c`/`toy_rich` goldens are
  back. Task 5: `forward.apertures_to_lift` plus the lift in
  `Refinement._run_stage` and `MultiHistogramRefinement`'s stage loop, before
  the plan's `Stage.seed`, recorded in `StageResult.seeded`; the strict xfail
  and `KNOWN_DEFECT_COLUMNS` are gone. `/code-review high --fix` found the
  closing stage re-lifting an aperture an earlier stage had walked back to
  zero; the lift now applies only to a path the stage newly frees (fixed,
  with a test). Help entries for both ratios and `StageResult.seeded`, the
  calibrate guide page and script (its both-free fit now lands on the
  exchanged pair, which the profile's S/L ↔ H/L symmetry allows), and
  `_collapse`'s docstring follow. Review findings declined: `suggest` still
  scores an aperture on zero from its exact column (task 8); a stencil can
  still straddle the kink with both apertures under 2h (rare, needs a new
  rule); the second-order rule costs two more node evaluations per bucket
  (accepted in its docstring); `apertures_to_lift` repeats
  `params.multi._unscoped`'s one line rather than import a private helper
  across the layer.

  *Measured* (macOS arm64, Python 3.12.13, `[dev,jax,torch]`; probes in the
  runner's scratch, control arm `main` at 4099cbd07 on the same machine).
  - #1075 repro 1 (the issue's script; seed 1): main `converged` at 0/0, Rwp
    0.0834, one TRF stage 0.0454. Lifted: S/L 0.030, H/L 0.030, Rwp 0.0453,
    and a further TRF stage moves nothing. Seeds 2-4: Rwp 0.0454, 0.0455,
    0.0459, S/L ≈ H/L ≈ 0.030. A (0.02, 0.01) start gave the same answer as
    (0.02, 0.02) *on this repro*, where transparency flattens the split (esd
    0.13); the review of #1372 found an equal start does trap a stage that
    frees only the two ratios on data with unequal ratios (2026-11-05 entry).
    `profile_interval` on S/L: main [0.0, 0.0533] `fit_is_minimum=False`;
    lifted [0.02744, 0.03251], True.
  - X17 (independent CPD 1b under `qpa_plan()`, warm collapsed 1c): closing
    stage off, main max_iter at Rwp 10.726 with `axial_sl` 64.8; lifted
    converged 0.10881 in 43 evaluations (independent 1c 0.10901). Closing on,
    lifted 0.10495 (independent 0.10518); main's closing-on control was
    stopped after 14 min (WP-2003 records 0.79140 there). 1b walks from 0.02
    back to its floor, the same answer as main.
  - Task 2's list, S/L ± esd main → branch: cpd-1a 0.036439 ± 0.002867 →
    ± 0.002809, Rwp 0.163072 both, fractions within 5e-11. Stephens brucite
    iso (LM) 0 ± 363.7 → 0 ± 363.6. Brucite aniso (TRF) 2.6e-26 ± 3915 →
    2.6e-8 ± 7445, Rwp 0.180419 → 0.180453. `test_e8` report loop: main S/L
    0.04132 ± 0.0161, H/L 0 ± 13 232; branch the mirror answer, S/L 0 ± 41 350,
    H/L 0.04132 ± 0.000307 (as with the column alone). *Measured before
    WP-2012*, with the suggestion freeing both ratios: no shipped route frees
    both now. The shipped report loop frees S/L alone and returns S/L 0.036375
    ± 0.00056 with H/L held at 0.02, on main and on the branch, 3e-5 esd apart
    (the review of #1372).
  - Calibrate guide: both calibrations quote main's numbers to every digit;
    the both-free fit returns S/L 0.01542(87), H/L 0.02476(78), the pair
    exchanged.
  - Tests: `tests/test_cross_backend.py` 241 passed, 36 skipped, 2 xfailed
    (the two numpy zero-aperture rows now pass, xfailed → passed). Against
    main the fast selection gains 11 tests (collected, `-m "not slow"`, `.venv-test`
    Mac, `test_cross_backend.py` 305 → 307, `test_lab_instrument.py` 59 → 68, no
    other touched file moves): the gap test's 2 rows (back with task 2) and 9 in
    `test_lab_instrument.py` (the lift's starts, the no-relift row, and the
    equal-line, hand-freed and joint-runner rows of the 2026-11-05 round).
    Fast and full counts on the merged tree: the PR body.
  - Re-measured after merging `origin/main` at 5d7622d60, whose WP-2012
    has `lab_bragg_brentano` free S/L alone with H/L held. #1075 repro 1
    (seed 1, H/L at the constructor's 0): main stops `converged` at S/L
    0.00012, Rwp 0.0834, `profile_interval` [0.0, 0.0529]
    `fit_is_minimum=False`. Lifted: S/L 0.04535, Rwp 0.0632, the one-ratio
    minimum (a further stage from main's answer reaches the same 0.0632),
    interval [0.04490, 0.04578], True; `FLOOR_HIT` on the profile's W,
    whose simulated value is 1e-4. The 0.0453 above is the two-ratio fit,
    which now needs H/L freed by hand. `examples/guides/calibrate.py` passes
    unchanged on the merged tree. `python -m tests.reader_output`:
    unchanged, exit 0. The added tests' local seconds: the gap test 24.75 s
    over its 2 rows (it sat in the fast tier before #1321 reverted it), the
    lift's 4 rows 1.64 s. The full suite's one failure,
    `test_eval_skill.py::test_the_placement_episode_builds_and_fires_its_codes`
    (`KeyError` on `axial_hl`), fails on `main` at 9b888120c too: issue
    #1384, not this WP's.

  *Generality* (judge's verdicts, summary). The lift: weak. The action is
  kind 1 (a free parameter whose column vanishes at its start cannot be
  refined), strong for; the start value reuses the approved
  `AXIAL_SIZING_FLOOR` row, whose evidence covers sizing only, and
  `StageResult.seeded`'s row names only the roughness seed; one real
  family; a synchrotron refiner (apertures 0.001-0.005) would start nearer
  GSAS-II's 0.002. Would change it: a start-invariance test on three
  families, one synchrotron, and the rows amended and approved. The column
  stencil: weak, better than before; untested at apertures 0.001-0.005 and
  under the ξ cap. Author's answer: both are task 6; the PR asks Yue whether
  to amend the two rows or give the start value its own.

  *Gotchas.* A lift on every freed path re-lifts on the closing stage, which
  re-frees every glob; compare against the free set before `set_vary`.
  A fast run started before `/code-review --fix` finishes measures a tree
  that changes under it; the first fast run here was discarded for that.

  Next: Yue's ruling on the audit rows (PR body). Then task 6 (the
  start-invariance test with a synchrotron family decides whether 0.02 stays
  or the start depends on the instrument), task 7, task 8.

- **2026-11-02 (second)** — Yue ruled the open question: split. PR #1321
  now carries only the test and traced-backend half, and changes no default
  output. Ruled by Yue 2026-11-02: split. The exact column lands later
  together with a lift off a zero aperture (task 5), as one reader-output
  change with numbers.

  *What the PR contains now.* Task 3: the agreement matrix checks every column
  at its own scale and skips only an exactly zero one. Task 4: the Caglioti
  floor is a select, so jax and torch return the full width column at
  U = V = 0 with W on its floor. Task 1's test: the zero-aperture test has
  numpy, jax and torch rows for both apertures; the numpy rows are a strict
  xfail whose reason names task 5.

  *Reverted.* Task 2, by `git revert` of 976318b07 (node difference and the
  golden re-captures), 851bb6b9f (gap test) and 29724e63b (batched-bases
  oracle), and of the `forward.py` half of e1c225bca (mirrored stencil),
  whose test half (the width-floor test's `importorskip` moved ahead of the
  state build) belongs to task 4 and stays. `forward.py`, both goldens,
  `tests/data/README.md` and `test_derivative_bases_batched.py` are now
  identical to `origin/main`.

  *Departure from task 3's Decided line.* The matrix's reference is numpy's
  analytic column, so with the defect back every backend row of
  `axial_one_zero` failed on `axial_hl` (fd row: rel-L2 0.2316). The matrix
  leaves out that one (config, path) pair, listed in `KNOWN_DEFECT_COLUMNS`
  beside the strict xfail that still holds it; every other column of that
  config is checked. Settled by Claude under the ruling (a green suite must
  not hide the known defect, and the xfail keeps it visible).

  *Measured* (macOS arm64, Python 3.12, `[dev,jax,torch]`, merged with
  `origin/main` at 37e85ae9d). `tests/test_cross_backend.py`: 230 passed,
  35 skipped, 4 xfailed (the two numpy zero-aperture rows and two older
  ones). `test_examples[calibrate]` passes at main's quoted numbers.
  `python -m tests.reader_output`: unchanged against the merge-base, exit 0.
  Fast-suite counts: see the PR body.

  Next: task 5, with task 2's column. The first 2026-11-02 entry holds the
  column's measurements and the calibrate failure that the lift must cure.

- **2026-11-02** — The numpy Jacobian now gives the right axial-divergence
  column when one aperture (S/L or H/L) sits on zero, and the esd of the other
  aperture there is now right too. On the `test_e8` report-loop fit, the
  nonzero aperture's esd was 50 times too large (0.00903 against an exact
  0.000181 from jax's column). The cause was a first-order difference of the
  FCJ quadrature nodes. At a zero aperture the column is a small residue of
  much larger terms, so the difference's small error was 23 % of it. The
  cross-backend test no longer skips columns that are tiny beside the
  largest. It now checks every column at its own scale, and nine such columns
  were checked for the first time, all correct. The Gaussian-width floor also
  gave jax and torch half of each width column where U = V = 0 and W sits on
  its floor; that is fixed. Task 5, both apertures at zero (the warm CPD
  collapse and #1075), is not started. This entry is a ghostshift runner's,
  ended early because its context passed 300K.

  *Done.* Task 1: the zero-aperture test gained a numpy row and an S/L-at-zero
  mirror; on main the numpy rows fail at rel-L2 0.2316 for both apertures, and
  jax and torch pass. Task 2: `_aperture_node_derivs` (`model/forward.py`)
  takes (−3f(0) + 4f(h) − f(2h))/2h at h = 3e-6, from a scan against jax's
  column (1e-7: 8.9e-3 off at zero; 3e-6: 5.3e-4; interior under 2e-7 for
  3e-7 to 1e-5). `/code-review high --fix` found that this stencil crosses
  the S/L = H/L kink when one aperture is under the other by at most 2h, and
  mirrored it there (backward second-order); a test at gaps of 1e-6 and 5e-6
  holds it to 1e-5 against jax (a mutant without the mirror fails at 2.2e-3
  and 7.6e-4). Goldens `srm660c` and `toy_rich` re-captured: only their two
  aperture columns moved, by 3e-6 to 1.1e-5 of their norm
  (`tests/data/README.md`). Task 3: `_assert_columns` skips only a column that
  is exactly zero on both sides (Decided line under the task). Task 4:
  `caglioti.gaussian_fwhm`'s floor is `where(g2 < floor, floor, g2)`; numpy
  values are unchanged, and jax and torch now take g2's side of the tie
  (was rel-L2 0.500 on U, V and W; now 7e-7, 8e-6 and 3e-4 against the
  one-sided difference, the last being the difference's own truncation).

  *Measured* (macOS 26.7.2 arm64, Python 3.12.10, `[dev,jax,torch]`; fits
  through probes on an `origin/main` snapshot at 816fe35ea and on this
  branch). S/L and H/L as value ± esd; Rwp unchanged unless stated.
  - QPA cpd-1a (`qpa_plan`, frees S/L with H/L held at 0): S/L 0.036439 ±
    0.002867 → 0.036439 ± 0.002852. Rwp 0.163072 both; fractions move under
    1e-9.
  - Stephens brucite iso (LM): S/L 0 ± 363.7 both, bit-identical. Both
    apertures sit at zero, where the axial columns take whole-model FD.
  - Stephens brucite aniso (TRF): S/L 2.6e-26 ± 3915 → 2.9e-10 ± 874 714.
    Rwp 0.180419 → 0.180479. TRF parks next to the double zero, where the
    column is nearly flat and either esd means "unmeasured".
  - `test_e8_collinear_window_applies_no_position_action` (report loop,
    `refine_axial_asymmetry` accepted): before S/L 0.041320 ± 0.0161, H/L 0 ±
    13 232; after S/L 0 ± 41 350, H/L 0.041320 ± 0.000307. The FCJ profile is
    symmetric in S/L and H/L, so the fit now lands on the mirror answer. At
    that answer, on one free set, the nonzero aperture's esd is 0.00903 from
    the old column, 0.000181 from the new and 0.000181 from jax.
  - Dead-column count: 2 of 30 configs had columns under `DEAD_COL_FRAC`
    (`axial_one_zero`'s H/L at 2.6e-8 of the largest; `nac`'s two Biso and
    six background columns at 1.3e-9 to 1.3e-7). Every backend and fp32 row
    met each at its own scale: worst 1.8e-3 at the aperture, 2.4e-7
    elsewhere.
  - Tests added: +9 in the fast selection (zero-aperture test 2 → 6 rows,
    width floor 3, gap 2). Fast and full counts: see the PR body, measured
    on this branch merged with `origin/main` at 62bc2ac2b.

  *Reader output.* This moves fitted numbers and esds of every fit that frees
  an aperture (above, and the e8 mirror answer). It goes to Yue before merge
  (the reader-output rule).

  *Generality* (judge's verdicts, unedited summary): 1, the node step: weak,
  for want of tests at a gap under 2h and at synchrotron-scale apertures, and
  for the unrecorded task-2 esds. 2, the mirrored stencil: weak, no test. 3,
  the Caglioti select: holds. 4, the matrix cut: holds. Author's answer: the
  task-2 esds are recorded above, and the gap test now exists (commit after
  the review). Synchrotron-scale apertures (0.001-0.005) are not yet tested.

  *Gotchas.* A forward difference against a column that is a cancellation
  residue fails at any step that is fine elsewhere; check a small column
  against an exact one (jax), never against its size. `fcj` nodes have two
  more kinks a stencil can straddle: the ξ cap (`_tan_cap`) at low angle,
  rare and not handled.

  *Blocking finding, after the fast suite.* The fast run (13 506 passed,
  128 skipped, 32 xfailed, 3 failed) failed `test_examples[calibrate]`, and
  the cause is this change. The calibrate guide's second calibration frees
  S/L from its default of 0 with H/L held at 0.015. On main LM leaves 0 and
  lands S/L 0.02464 (truth 0.025), W 0.00595 and X 0.0305 (truth 0.006 and
  0.030), Rwp 0.0596. On this branch S/L stays at 0, and W 0.00887 and X
  0.0324 absorb the asymmetry, Rwp 0.0642, every stage `converged`. The
  profile is quadratic in a zero aperture, so the exact column there is
  nearly zero, and Gauss-Newton sees no way off the bound. The old
  first-order column carried a spurious O(h) term (0.013 in norm), and that
  error was what pushed LM off zero. This is #1075's mechanism with one
  aperture held. The guide's quotes were left as main's, so that test stays
  red on this branch. The other two failures are not this change's: the
  scalar oracle in `test_derivative_bases_batched.py` still used the
  first-order rule (fixed, commit 29724e63b), and
  `test_display.py::test_a_plot_in_a_kernel…` fails on a Jupyter kernel spec
  pointing at a deleted venv (an environment fault on this Mac). The full
  selection was stopped before it ran.

  *Question for Yue (ruled 2026-11-02: split, see the entry above).* Ship the exact column only together with a lift
  off a zero aperture (a stage that frees an aperture seeds it off 0, WP-1938's
  "a floor or a lift where the column is live"), which also covers task 5 and
  moves every fit that frees an aperture from 0; or revert the column fix
  until that lift exists, keeping the matrix and Caglioti changes. The PR
  stays a draft until this is ruled.

  Next: the ruling above. Then task 5. Reproduce WP-2003's X17 (`docs/wp/2003-batch/clashes.md`)
  and #1075 repro 1 at this branch, since neither path touches the columns
  fixed here (both apertures at zero take whole-model FD). Then decide
  between a floor and a lift for the apertures (WP-1938's rule); either moves
  every fit that frees an aperture from 0, so it comes to Yue with the
  numbers. Also worth a row: the aperture columns at synchrotron-scale
  apertures.

- **2026-10-13** — Filed from WP-1953's close. No open WP owns it: 1467 is a
  Stephens clamp, and the WPs citing the agreement matrix are magnetic,
  rigid-body and test-tier work. The two findings combine because both are a
  column tiny beside the largest, on one test file.
