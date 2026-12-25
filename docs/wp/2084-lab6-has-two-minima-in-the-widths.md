# WP-2084 — The SRM 660c protocol has two minima in the Gaussian widths, and the shipped start reaches the shallower

Milestone: unscheduled · Status: 🔄 2026-12-25 — task 2's fix is built and measured (#2648): a stage's start goes back on a width row it is under. LaB6 reaches one answer, and its two strict xfails pass. It moves default CPD fits by up to 0.32 esd, so it waits on Yue
Track: What fires, and what stays silent
Depends on: —
Priority: P3 2026-11-02 — a start-dependent answer on the absolute anchor's widths; the cell moves 0.18 esd between the two and nothing fires; a reader quotes u, v and w, which `RESOLUTION_UNCONSTRAINED` already says not to quote

## Goal

Either the NIST protocol on SRM 660c reaches one answer from every start and every
window setting the start tests try, or the result says that its widths sit in one of
two minima.

## Context

**Measured 2026-11-02** (WP-2012's session; macOS arm64, worktree venv `[dev]`, compiled
tier on, dispersion declined). WP-2012 made the NIST protocol
(`tests/test_acceptance_srm660c.py::_nist_calibrated_plan`) free S/L alone and hold H/L
at its declared 0.025. That removed the S/L ↔ H/L mirror, and the protocol still has
two minima:

| arm | χ²_red | u | v | w | S/L |
|---|---|---|---|---|---|
| shipped (`AXIAL_SIZING_FLOOR` 0.02), cold | 3.557722 | −0.000506 | 0.001733 | 0.000505 | 0.037039 |
| floor 0.05, cold | 3.549273 | −0.000547 | 0.001822 | 0.000463 | 0.037098 |
| floor 0.02, warm from the 0.05 answer | 3.549378 | −0.000554 | | | 0.037108 |

So at the shipped floor a deeper point exists and the shipped start misses it. The gap
is 0.24 % of χ², about 45 in absolute χ² over 5332 points. Between the two the cell
moves 0.18 plain esd and u, v and w 0.58, 0.54 and 0.42 (the larger of the two arms'
plain esds). The probe fitted `test_window_domain._protocol("lab6")` cold at each floor,
then refitted each answer under the other floor with the same plan. Every arm reports `RESOLUTION_UNCONSTRAINED`, `RESOLUTION_NOT_POSITIVE` and
`CONSTRAINT_ACTIVE`: the Gaussian width is on its Γ_G² ≥ 1e-8 cone somewhere in range,
which is where to look first.

**The same pair of minima was seen before and blamed on the axial mirror.**
`tests/test_seed_invariance.py::test_the_peak_width_start_does_not_change_the_answer`'s
docstring records starts with x at 0.02 or 0.03 landing 0.38 esd away in u at χ² 0.25 %
lower, 46.7 apart in absolute χ² (WP-2002's B10 lane, 2026-10-21). With both ratios free
the two were near mirror images in S/L and H/L. With H/L held the gap is the same size,
so the mirror rode along and does not cause it.

**What it fails.** `tests/test_staged_start_invariance.py`'s lab6 axial-floor row reads
0.602 plain esd on u against a 0.1 bar (0.582 on 2026-11-16, before main moved it; Findings, 2026-12-05). WP-2012 marked it a non-strict xfail citing this
WP, non-strict because only one platform was measured and rounding has picked these
minima differently on Linux before (WP-2036).

### Findings, 2026-11-16: one row of the Γ_G² cone separates them

The numbers in this section are those of 2026-11-16 on bc77a934e. Main has since moved some of them; where this section and the next differ, the next, of 2026-12-05, is today's.

Measured on origin/main bc77a934e with `docs/wp/2084-measure/probe2084.py` (one fit of
`_protocol("lab6")` through the closing stage, about a second), on macOS arm64 (worktree
venv `[dev]`, compiled tier on) and on Linux x86_64 (numpy 2.5.3, rietx-kernels 1.5.0
installed; the tier was requested and its state not recorded on that run). The two
platforms agree to every printed digit on all twenty arms both ran. The table's
Γ_G² < 0 counts and every esd shift below are computed from the probe's JSON (its `rows`,
`uvw` and `reflections`) with `test_window_domain._shift`'s rule, not printed by it.

**Which row.** The cone's rows sit at the frozen Bragg angles. LaB6's last reflection in
range (20.30–150.91°) is h² + k² + l² = 27, (333) and (511), with its Kα1 image at 148.68°
and its Kα2 image at 149.71°. The shipped answer has Γ_G² on its face at the Kα2 image
(Γ_G² = 0 at 149.7137°). The floor-0.05 answer has it on its face at the Kα1 image
(148.6797°), with Γ_G² clamped at ε past it.

**Why a start reaches one or the other.** `gaussian_width_inequalities` drops a row the
stage's start violates by more than `lm._ON_FACE` (1e-9 of the block's largest |slack| or
1). The closing stage starts with the Kα2 row's Γ_G² at 2.59e-8 under the shipped floor, so the row is kept
(slack +1.6e-8, 48 rows) and the stage stops on it. Under the 0.05 floor it starts at
4.35e-9 (slack −5.7e-9), so the row is dropped (47 rows) and the stage walks on to the
Kα1 row. Floors 0.02, 0.025 and 0.03 land on the Kα2 face; 0.04 and 0.05 on the Kα1 face.
So the floor acts through the sizing it gives every earlier stage, which moves where the
closing stage starts against that row's face; the row kept or dropped then makes two
answers out of a difference of 2e-8 in Γ_G².

**The shipped answer is not a fixed point of its own plan.** Refitted from its own answer
under the same floor, the Kα2 row reads −1.2e-9 (slack −1.1e-8) at the start of the
first stage that frees w and is dropped there, and the fit lands deep: χ²_red 3.549230, 0.134 plain esd on w
from the floor-0.05 arm, 0.473 on u from the shipped answer. Re-running the plan from its
own answer moves it.

**Not the FCJ nodes or the windows at the answers, not rounding.**

| arm (shipped floor unless named) | χ²_red | largest shift from the shipped answer |
|---|---|---|
| shipped: 12 closing nodes per FWHM, `closing_window_tol` 1e-3 | 3.557722 | — |
| 24 closing nodes per FWHM | 3.557722 | 0.000 |
| 6 closing nodes per FWHM | 3.557745 | 0.048 on `axial_sl` |
| `closing_window_tol` 1e-4 | 3.557391 | 0.003 on x |
| w start × (1 + k·1e-14), k = ±1, ±3, ±7, ±20 | 3.557722 | identical digits, both platforms |
| floor 0.05, k = ±1, ±7 | 3.549273 | stays deep, identical digits |

The shipped answer and the deep answer the shipped floor reaches from its own answer,
both compiled at 0.02, differ in their closing node counts at 3 of 60 (line, reflection)
pairs and in their windows by at most 5 points. (Against the floor-0.05 arm the counts
differ almost everywhere, since that floor sizes every compile wider.) Both floors keep
their minimum for nudges of the w start up to ±1e-6 relative as well (the read-only
review's re-run), so the strict xfail does not rest on a rounding.

**Holding a near-face row does not make the answer unique (as of 2026-11-16; it no longer holds, see the next section).** With `lm._ON_FACE` raised to
1e-7, floors 0.02, 0.04 and 0.05 all land on the Kα2 face, 0.004 plain esd apart. On that
face the answer still moves with the path: floor 0.03 lands 0.442 esd on w away, and the
shipped arm refitted from its own answer 0.580 on w. The deep face shows the same spread:
its four other arms land up to 0.266 esd on w from the floor-0.05 arm.

**What χ² cannot fake.** With no cone rows in any stage (the clamp in the model left as it
is), both floors land at a third point.

| arm | χ²_red | points with Γ_G² < 0 (of 5332) | Γ_G² = 0 at | a (Å) | displacement against NIST's −0.07877 mm |
|---|---|---|---|---|---|
| shipped | 3.557722 | 75 | 149.71° | 4.1568832(54) | −0.92 esd |
| floor 0.05 | 3.549273 | 140 | 148.68° | 4.1568842(53) | −1.14 esd |
| no cone | 3.491663 | 674 | 133.97° | 4.1568955(52) | −3.25 esd |

Each step down in χ² is bought by letting the Caglioti Gaussian width go negative, held at
the clamp, over more of the range, and the displacement walks away from the certificate's
as it does. At the 0.24 % step the walk is 0.22 esd, inside its noise, so the reference does
not separate the shallow answer from the deep one; it separates both from the no-cone
answer (7.02 esd on u and 2.28 on the cell from the shipped answer). The certificate cell
separates none of them: all three sit near 4.15688 Å against 4.156780 at 20.85 °C. Every arm
reports `RESOLUTION_UNCONSTRAINED` (the Gaussian carries 44 % of the width), so u, v and w
are not quotable at any of them.

**The other two LaB6 start rows** both land on the Kα2 face: `intermediate_ftol` 1e-6
against None reads 0.000 plain esd (1.8e-7 on w), and Biso 0.5 against 1.5 reads 0.009 on x.

### Findings, 2026-12-05: main moved four numbers, and one reads the other way

Measured on a tree of this branch merged with origin/main be3feb419 (the review's main
was 1e1ae9e30, an ancestor), with the same `probe2084.py` and `probe7.py lab6`, macOS arm64
(`.venv-test`, compiled tier on, rietx imported from the merged worktree). Every
number the review quoted reproduces to the printed digit. The tolerance row's wall clock was
taken with the machine loaded and is not quoted; its evaluation counts do not depend on load.

| arm | χ²_red | largest shift from the shipped answer (plain esd, the larger of the two) |
|---|---|---|
| shipped floor 0.02 | 3.557724 | — |
| floor 0.03 | 3.557733 | **0.024** on `w` (was 0.442) |
| floor 0.04 | 3.549260 | 0.524 on `u` |
| floor 0.05 | 3.549277 | **0.602** on `u` (was 0.582) |
| Biso 0.5 against 1.5 | 3.557726 / 3.557725 | 0.038 on `axial_sl` (was 0.009 on x) |
| shipped arm refitted from its own answer | 3.549232 | 0.475 on `u`, Γ_G² root at 148.68° |
| `intermediate_ftol` 1e-6 against None | equal to 7 digits | 6e-6 on `w` (was 1.8e-7), 69 against 94 evaluations (1.36×; was 101/76, 1.33×) |

The Γ_G² roots are still at 149.71° and 148.68° and the 0.05 floor's χ²_red is still
0.24 % under the shipped one, so the Kα2 / Kα1 row story stands. The closing stage's
start now reads Γ_G² 2.97e-8 under the shipped floor (slack +2.0e-8, kept), 1.34e-8 under
0.03 (kept), 6.7e-9 under 0.04 and 4.55e-9 under 0.05 (slack −5.5e-9, dropped).
Floor 0.03 therefore lands on the Kα2 face and floor 0.04 on the Kα1 face; on 2026-11-16
the boundary lay between 0.03 and 0.04 as well, but 0.03 had landed 0.442 on `w` away.

**Holding a near-face row now does make the answer nearly unique.** With `lm._ON_FACE` at
1e-7, floors 0.02, 0.03, 0.04 and 0.05 all land on the Kα2 face within 0.030 plain esd of the
shipped floor's answer (0.024, 0.030 and 0.018) and within 0.050 of each other at most
(floors 0.03 and 0.04, on `w`). The shipped arm refitted from its own answer lands 0.022
away. All of it is inside the 0.1 bar. The 2026-11-16 spread (0.442 on `w` for floor
0.03, 0.580 for the refit) has gone with the numbers main moved.

**What this does to the options.** Option (b), keeping a cone row the stage's start
violates by a small margin, would now pass the floor row at the bar the test uses, and
the start rows too. The cost is not this WP's to settle: `lm._ON_FACE` is a tier-1
tolerance with several readers (the LM driver applies it to every inequality row,
`least_squares.py` reads it in a bound test, `forward_tof.py` in its two width floors), so
a change needs measuring across the fits it acts on. These numbers are evidence for that
measurement and change nothing here.

**Settled earlier, recorded here.** The maintainer's note on this PR (the decisions walk of 2026-11-16 and
the answer of 2026-11-17): no plan change, the LaB6 axial-floor row stays a strict xfail (a
settlement by Claude, not a ruling of the maintainer's); `lm._ON_FACE`'s evidence says it decided a
row, evidence only, any retier going to WP-2017; and, accepted 2026-11-17, the grounds of
`AXIAL_SIZING_FLOOR` are re-worded to the facts of the day and the approval re-dated to
2026-11-17, tier 3 kept. Task 2 stays open because today's numbers change what (b) costs.

### Findings, 2026-12-25: refits walked down the rows one by one, and a start put back on its row stops it

Windows, `[dev,jax]`, compiled tier on, trees `bca6c7961` and this branch. #2648 found four refits in a row on LaB6 whose
χ² fell while each read `converged`, with `closing_window_tol=1e-3`. It is the mechanism of § Findings, 2026-11-16,
repeated. A stage ends with a width on its row. The cell has moved, so the next stage writes the row at a new angle and
starts 5e-9 to 1.6e-8 deg² under it. The row is dropped, and the last reflection's Gaussian width goes. Rows held fell
48 → 46 → 45 → 44 → 43. Each fit is at the minimum of the rows it was given, by the shift test in most and by
`exhausted_fp64` in one. The inequality does not block the step, and the cost is not at its rounding.

**Three forms.** χ² of LaB6 and its refits, each fit from the last one's answer:

| form | χ² | largest shift, esd |
|---|---|---|
| main: drop the row | 18905.75, 18860.7, 18691.7, 18664.4 | 3 |
| hold the row's face where the start stands (#2473) | 18905.75, then 18905.74-.80 | 0.018 |
| **raise the start onto the row** (built) | 18905.747, then 18905.748-.749 | 0.019 |

Holding the face lets the width sit under the clamp. The model has no slope there, and the finite difference reports one.
CPD zincite then took 102 evaluations where it took 3, and `test_zincite_cell_does_not_move` failed at 0.101 of its 0.1 esd.
The start raised onto the row takes 3. The step raises one free width column by the least that meets the rows. It picks the column
that adds least to the phase's other widths. Rebuilding the rows as the cell moves was not built, since the rows are frozen
for a stage (root CLAUDE.md, frozen-per-stage discreteness).

**Which fits move.** A solve that starts under no row takes the same path to the last bit.

| set | identical | moved |
|---|---|---|
| synthetic fits near the floor (6 shapes, 2 count levels, 4 seeds, closing stage on and off) | 96 of 96 | |
| acceptance suites but indexing (closing stage at 1e-3) | 117 of 152 | 35. A simulated Stephens fit moves by 2e-8 esd. The rest are CPD samples: 0.27 esd or less in a single fit, 1.15 on V in the warm chain |
| default settings: SRM 660c, fluorapatite (two plans), CPD 1a to 1h and 2 | 10 of 12 | cpd-1f 0.021 esd, cpd-2 0.014 |
| default settings: the eight CPD mixtures chained, twice | 6 of 16 | 0.32 esd at most, on S/L of cpd-1f, and under 0.11 on the rest |

A refit whose χ² falls by more than 1 from a `converged` fit: 10 of 113 acceptance fits before, none of 112 after. At the default settings
the largest fall was 0.49 before and is 0.40 now, so a default fit never met the case at that size.
Floors 0.03, 0.04 and 0.05 land 0.024, 0.042 and 0.052 esd from the shipped 0.02. The closing-stage test on LaB6 passes at 0.014 (it missed at 0.55).
Phase scales move by 0.02 esd at most in any of these.

**What it costs a series.** WP-1955's synthetic LaB₆ series whose last cell jumps, seeds 101-200, the same draws on both trees.
How many find the peaks at the first attempt, before the cold restart, and in the end:

| jump | main | as built | lost at the first attempt | gained |
|---|---|---|---|---|
| 2 % | 42 / 44 / 44 | 42 / 44 / 44 | 0 | 0 |
| 2.25 % | 29 / 38 / 43 | 26 / 35 / 40 | 3 (seeds 132, 137, 185) | 0 |
| 2.5 % | 13 / 16 / 24 | 13 / 16 / 24 | 0 | 0 |

A paired sign test on the 3 gives p = 0.25. The loss is real on its draw. At seed 137 the walk had left a width far under its row, and the raise put
0.048 deg² on U. The exact slope lost 11 of 100 at 2 % (p = 0.02).

**A start far under the floor gains.** With V set so that Γ_G² is about 0.01 deg² under at some reflections, main stops `converged` at Rwp 0.1048 on
SRM 660c and 0.1820 on cpd-1a. As built they reach 0.0874 and 0.1626, the answers from the ordinary start. Fluorapatite
lands the same either way (0.0909).

**What is left.** On CPD fits with a width on the floor, some solves stop `exhausted_fp64` up to 2.2 in χ² (0.57 esd, on V or S/L) above the minimum.
The slope of √max(Γ_G², ε) at the clamp is the cause: J·Δ is up to 42 % wrong there. With WP-1955's exact slope
the same refits settle in one fit and stay within 0.05 in χ². That slope stays declined (Yue, 2026-12-22, PR #2397), and this number is new since.

**A sibling, not changed.** The time-of-flight rows (`_tof_polynomial_inequalities`) drop a row the start is under in the same way. They are
Mike's area. The Stephens cone and the tied bounds do not depend on the cell.

### Inherited

- **2026-12-22, from WP-1955 (closing): the closing-stage xfail is this WP's mechanism.**
  `tests/test_window_domain.py::test_the_closing_stage_meets_the_bar[lab6]` fails by 0.55 plain esd
  on `u` (Windows, `[dev]`, 2026-12-19). WP-1955 had blamed the finite-difference width column at the
  floor. An exact column leaves the gap at 0.553 against 0.555. The closing answer leaves two used
  reflections at Γ_G² = −0.6 ε. The polish the test compares with drops their rows as violated and
  takes them to −2.7e4 ε, χ² 3.5577 → 3.5489 (0.25 %), `u` −5.055e-4 → −5.431e-4. Further polishes
  move nothing. That is the row kept or dropped of § Findings, so task 2's ruling decides this test
  too. *Done 2026-12-25:* the test passes, its mark is gone, and the comment on `CLOSING_WINDOW_TOL`, the two
  `_audit.py` rows and the `tests/validation_matrix.py` note say so.

- **2026-12-22, from the issue triage: #2473, points the LM width rows do not hold.**
  mustachefeeling reports two gaps in `least_squares.gaussian_width_inequalities`, the rows that
  keep Γ_G² at or above ε = 1e-8 deg² inside the default solver's step. Both are stated in its
  docstring, and both reproduce at `d3ee6cddd` (macOS arm64, `[dev]`, compiled tier on). The
  issue's own case (NAC8 with the opt-in monochromator box freed) was not re-run.
  1. **No row between reflections, or past the last one.** On a synthetic body-centred cubic
     whose true quadratic dips under zero between the lines at 100.9° and 115.2°, the 7 rows all
     hold. The least Γ_G² at a reflection is 4.0e4 ε, and 561 of 6000 points are under zero. TRF
     ends the same way (558 points). On this WP's shipped LaB6 arm the 75 negative points all lie
     past the last reflection. `RESOLUTION_NOT_POSITIVE` fires in each case. No calculated
     intensity reads those points, because `gaussian_fwhm` is evaluated at reflections only. So
     this gap costs the report of U, V and W, which the warning already covers.
  2. **A row stays at the stage's starting angles, and a row the start violates is dropped.** This
     is the mechanism of § Findings, 2026-11-16. The shipped LaB6 arm's last stage ends with its
     row on the floor at the starting angles and two reflections at −0.71 ε at their final
     angles. Refitted from that answer, every stage that frees a width drops 1 or 2 rows (47 of
     48 kept in the first). It ends at χ²_red 3.5492 against 3.5577, with 140 points under zero
     against 75 and reflections down to −2.7e4 ε.

  **What it adds here.** Task 2's option (b) keeps a row the start violates by under 1e-7. That
  reaches this WP's LaB6 start (−5.7e-9) and not the issue's (−1.9e-5 deg²). The issue proposes a
  shifted floor instead: a violated row holds Γ_G² at its starting value, so it cannot get worse.
  That needs no size limit. Rebuilding the rows as the cell moves is the third option, option (b)
  of the 2026-12-22 entry in WP-1955 (PR #2490). Weigh the three together, since each moves a
  default fit. Gap 1 needs no new row on this evidence. A grid of rows would hold U, V and W at
  angles the model never draws.

  **Beside WP-1955's finding (PR #2490).** The two are separate faults with one cause in common.
  A stale row leaves a LaB6 reflection just under the floor, which is gap 2. The Jacobian then
  reports a slope there that the clamped model does not have, which is WP-1955's. Zeroing that
  slope makes the fit converge and leaves the reflection under the floor. Moving the rows with
  the cell would keep the reflection out and leave the slope wrong for any stage that starts
  there. *Decided 2026-12-22 (Yue, PR #2397 closed):* the slope stays as it is on main, since zeroing it
  cost series their restarts (WP-1955, that day's fourth entry). Priority unchanged: the warning fires in every case seen.

## Tasks

- [x] Find what separates the two minima: the Γ_G² cone's active rows, the FCJ node
      counts at each, or the windows. Start from the three arms above. *Done 2026-11-16:
      the Kα2 row of (333)/(511), kept or dropped at the closing stage's start (Findings).*
- [ ] Decide between a plan change that reaches the deeper minimum from the shipped start
      and a finding that says which minimum the fit is in. The deeper χ² is not by itself
      the evidence (root CLAUDE.md: never an Rwp comparison). *Built 2026-12-25 as a third way:
      every start reaches the shallower answer, since no stage loses a row (Findings of that
      day). It moves default fits, so Yue decides.*
- [x] Make the lab6 axial-floor row strict, or drop its mark. *Done 2026-11-16: strict,
      since both platforms land the same way at every 1e-14 nudge (Findings). If the
      ruling on the task above makes the floors agree, the mark drops then.*
- [x] Re-word three `_audit.py` evidence strings that still quote LaB6 from before WP-2012:
      `AXIAL_SIZING_FLOOR` (the floors' answers agreeing behind the closing stage, now
      0.582 plain esd on u, 0.602 on 2026-12-05), and `INTERMEDIATE_FTOL` with `StageResult.ftol` ("fails on
      SRM 660c, 8.82 esd on axial_sl"; the row passes since WP-2036 ordered the pair and
      still passes with H/L held). WP-2012 left them because a table edit sends the
      branch to the generality judge. The three LaB6 strict xfails in
      `tests/test_window_domain.py` also quote both-free numbers; they still fail as
      expected and were not re-measured. *Done 2026-11-16: `AXIAL_SIZING_FLOOR` gains the
      0.582 and its cause; the same SRM 660c sentence sat in four rows (`INTERMEDIATE_FTOL`,
      `StageResult.ftol`, `PlanSpec:intermediate_ftol`, `StageSpec:ftol`), each now 0.000
      (1.8e-7 on w) and 101/76 evaluations (1.33×; on 2026-12-05 6e-6 on w and 94/69, 1.36×), re-measured three interleaved rounds on
      macOS arm64 `[dev]`, None 0.56-0.62 s against 1e-6's 0.50-0.60 s, Rwp equal to 7
      digits. The manual's row and its two sentences (the Inherited item) say the same. Only
      evidence strings moved; `AXIAL_SIZING_FLOOR`'s approved grounds still say the floor
      "passes on LaB6", which is a question for the maintainer (handover entry). The three
      `test_window_domain.py` xfails were not re-measured.*

## Acceptance

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_staged_start_invariance.py -k lab6
```

## Handover log

- **2026-12-25** — a ghostshift runner's session, from #2648. LaB6 now reaches one answer from every start and window
  setting the tests try, and a refit stays on it. A stage that starts a hair under a width row puts its
  start back on the row, where it used to drop the row. The two strict xfails that recorded the
  two minima pass and their marks are gone (`test_staged_start_invariance.py`, `test_window_domain.py`). Findings has the numbers.

  *Waits on Yue.* The change moves default fits of the CPD mixtures by up to 0.32 esd in a warm chain and 0.02 esd alone. It is the last
  commit of branch `converged-1225`, so it can be dropped by itself. The approved grounds of `AXIAL_SIZING_FLOOR` still say
  the floor misses its test on LaB6 at 0.602. If the change lands, that text needs his re-dated approval.

  *Settled by Claude* (blind `decision-check`).
  - The form is the raised start. The checker, not shown the pick, chose it too. The alternatives are the table's, and a larger `lm._ON_FACE`,
    which needs a chosen size.
  - The raise is not recorded in the stage record. The checker leaned to a field for it (Rule 1). A value clipped to its
    own bound is not recorded either, and a field needs a public name, so the question goes to Yue with the change.
  - A solve that ends `exhausted_fp64` keeps the status `converged` (WP-1937: a series quarantines on `diverged`). `StageResult.termination`
    carries the stop's name.

  *Gates.* Windows, `[dev,jax]`, no torch, so its rows skipped. Every acceptance suite but indexing, 175 passed and 1 xfailed. Solver,
  bounds, interval, comparison and width files with slow rows, 632 passed. Staged start, windows, joint, sequential, magnetic width and
  history, 686 passed. Backends and compiled kernels, 435. The files with goldens, 1461. Documents and tree-wide, 2185. The printout is
  unchanged against `bca6c7961`, and the audit table changes evidence only. The manual builds with `-W`. The full suite and the
  indexing suite did not run. The `generality-review` judge did not run. No PR.

- **2026-12-07** — PR #1583 merged on 2026-12-06 as `100450771`. Three of the four tasks are
  now on `main`, with the numbers the 2026-12-05 entry re-measured. Task 2, the plan choice,
  stays open, so the WP stays 🔄. The merge review found the round's changes were numbers and
  prose only, and it kept `AXIAL_SIZING_FLOOR`'s approval date. This entry was written by a
  ghostshift runner in the close-only PR #2061.

  *Next.* Task 2: the maintainer reads the cost of option (b) in Findings, 2026-12-05, and
  chooses the plan. The PR body's "Not done" bullet on the cpd-1a strict-xfail clause is stale:
  the 2026-11-17 push fixed it.

- **2026-12-05** — a pro-queue session's answer to the review of PR #1583 (head
  `4e524cd98`). The review found that the quoted numbers had moved with main; they were
  re-measured on a tree merged with main be3feb419 and every place that quotes them
  updated: `AXIAL_SIZING_FLOOR`'s evidence and grounds (0.602), `lm._ON_FACE`'s evidence
  (0.60), the four `intermediate_ftol` rows and `schemas/plan.py`'s comment (94/69, 1.36×;
  6e-6 on `w`), `test_staged_start_invariance.py` (module docstring, `_WIDTH_MINIMA`; the
  Biso row now passes at 0.038), and the manual's row, which lands on `reference/stopping.md`
  since #1890 moved the table there. The floor-0.03 sentence is replaced by what floor 0.03
  and floor 0.04 do today. Task 2 stays open (Findings, 2026-12-05). The approval date of
  `AXIAL_SIZING_FLOOR` was not changed: only a number in grounds the maintainer accepted
  moved, with the maintainer's review asking for it.

- **2026-11-16** — a ghostshift runner's session (PR #1583). The two SRM 660c minima are
  not two basins of one fit. They are two stopping places on the guard that keeps the
  Gaussian width real: the fit stops where that guard holds at the last reflection's
  Kα2 image, or, when a stage starts a hair past it and the guard drops it, one reflection
  image further down. Which happens turns on a 2e-8 difference at the closing stage's
  start, the same on macOS and Linux and under every small nudge of the start, so the
  floor test fails deterministically and is now a strict xfail. The deeper answer is not
  the better one: each step down in χ² comes from letting the Gaussian width go negative
  over more of the range, and the displacement moves away from NIST's as it does. Picking
  what the protocol should do about it is the maintainer's call, written below.

  *Done.* Task 1 (Findings, 2026-11-16) with its probe at `docs/wp/2084-measure/`. Task 3:
  the lab6 axial-floor row is strict, its reason the cone row. Task 4: the SRM 660c
  sentence re-worded in five `_audit.py` rows (`AXIAL_SIZING_FLOOR`; `INTERMEDIATE_FTOL`,
  `StageResult.ftol`, `PlanSpec:intermediate_ftol` and `StageSpec:ftol`, which carried one
  sentence four times), the manual's tolerance row and its two sentences (the Inherited
  item, folded and removed), and the same stale clause in `schemas/plan.py`'s comment.
  Evidence strings only: no tier, value, grounds or approval moved.

  *Measured* (macOS arm64 worktree venv `[dev]`, compiled tier on, unless named). The
  Findings tables; the tolerance row three interleaved rounds, 101 → 76 evaluations
  (1.33×), 0.56-0.62 s → 0.50-0.60 s, 0.000 esd, Rwp equal to 7 digits. Linux x86_64 on
  the workstation reproduced every printed digit of twenty probe arms. Acceptance
  (`tests/test_staged_start_invariance.py -k lab6`, `-n 3`): 2 passed, 1 xfailed. Fast
  suite on Linux x86_64 (workstation venv, `-n 6`, at 9e6bce19f): 14849 passed, 280
  skipped, 32 xfailed, 1 failed, 653 s. The failure was this branch's: the manual note put
  `reference/refinement` 61 characters over the 50000-character page cap. The note was
  cut to one line and `test_manual.py`'s twin test then passed on macOS. No test added;
  one row went from non-strict to strict, so passed + skipped does not move.

  *Review.* A read-only Opus reviewer re-ran the probe and found no bug; it confirmed each
  monkeypatch takes effect and reproduced every number. Its wording points were taken:
  the floor acts by moving where the closing stage starts, not "not the sizing"; the node
  comparison names its pair; "ten times a rounding" became the measured robustness (both
  arms hold for w nudges up to ±1e-6 relative); the dropped-row value is quoted at the
  stage that drops it; the probe records the compiled tier and whether the cone was
  applied.

  *Generality* (the judge's verdicts, its tables in PR #1583's body): `AXIAL_SIZING_FLOOR`
  **weak**: the added sentence is supported, but the row now contradicts its approved
  grounds, which say the floor "passes on LaB6 … and misses on cpd-1a"; today LaB6 misses
  (0.582) and cpd-1a passes (0.010 since the width twin hold). Author: left the grounds
  alone because they are the maintainer's ruling text; the question is below.
  `INTERMEDIATE_FTOL`, `StageResult.ftol`, `PlanSpec:intermediate_ftol`, `StageSpec:ftol`
  **hold**, with one unmeasured margin noted: a start difference of 2e-8 in Γ_G² can move
  u by 0.58 esd on LaB6, and the tolerance arm missed that only by where it landed. The
  second trigger (a heuristic outside the table) is confirmed absent.

  *Questions for the maintainer* (task 2 stays open on them):
  1. The plan choice. (a) A change that reaches the deeper minimum from the shipped start
     buys 0.24 % χ² by putting Γ_G² under zero at 140 points instead of 75, with the
     displacement 0.22 esd further from NIST's; the evidence here does not favour it.
     (b) Keep a cone row the stage's start violates by a small margin (measured with
     `lm._ON_FACE` at 1e-7): floors 0.02, 0.04 and 0.05 then land on the Kα2 face, 0.004
     esd apart, so the floor row's 0.02/0.05 pair would pass. Not every floor: floor 0.03
     keeps the Kα2 row yet lands 0.442 esd on w from the shipped answer with a higher χ²,
     so the floor moves the answer past the 0.1 bar without dropping a row, under (b) as
     under (c). The start rows would not pass either, because along that face the answer
     still moves 0.44-0.58 esd on w with the path. It changes a tier-1 constant
     the guards share. (c) A finding: the result says which reflection's Γ_G² row the
     answer stops on and that a stage dropped one, and the floor row stays a strict xfail.
     (d) The test's bar includes u, v and w, which every arm's `RESOLUTION_UNCONSTRAINED`
     already marks unquotable; whether a start test should hold rows the result tells the
     reader not to quote is a test-design question. Which, if any?
  2. `AXIAL_SIZING_FLOOR`'s grounds: does ruling (a) of 2026-10-22 stand with LaB6's 0.582
     as the strict xfail in place of cpd-1a's 0.138, and will you re-word the grounds
     and re-date the approval?
  3. `lm._ON_FACE` is tier 1 on "the last-bit disagreement of two association orders";
     here it decides a row at ±1e-8 slack and moves u by 0.58 esd. Should its row's
     evidence say so, and in which WP?

  *Not done.* The three LaB6 strict xfails in `tests/test_window_domain.py` still quote
  both-free numbers and were not re-measured. The `AXIAL_SIZING_FLOOR` evidence still
  calls cpd-1a's corundum c a strict xfail, which it no longer is; that clause is the
  cpd-1a family's, outside this WP's SRM 660c scope.

  *Overlap.* PR #1422 (WP-2012) also edits `docs/wp/README.md`, the generated index; this
  branch rewrites only WP-2084's row there.

  *Next:* the maintainer answers question 1. On (a) or (b), write the change and drop the
  floor row's mark; on (c), build the finding and keep the strict xfail; on (d), change
  the bar. Then question 2 settles the audit row's grounds.

- **2026-11-02, filed by WP-2012's session.** No open WP owns the SRM 660c width minima:
  the index's open rows name WP-2080 (a warm series rung in a wrong basin, a different
  path) and WP-2072 (the Le Bail and Pawley cell), and neither covers the Rietveld
  protocol's widths.
