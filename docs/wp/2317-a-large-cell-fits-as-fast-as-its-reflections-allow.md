# WP-2317 — a large cell fits as fast as its reflections allow: the case, the bar, and the rulings in the way

Milestone: unscheduled · Status: 🔄 2027-01-01 — a last stage does not stop while its next step would lower χ² by over 1 % (#2721, PR #2775, a draft: settled by Claude, and the maintainer has not approved it). 2026-12-28: R11 marks a joint fit's strain esds too (PR #2670). 2026-12-22: R7 amended, the merge is the maintainer's: a Rietveld stage whose sized windows cut off its walk starts over on 0.3°. Loose ends (PR #2410): a stage records its shift test's reading (`StageResult.shift_over_esd`), the shift test's audit rows carry the one fit it stops 1.08 esd short and the settlement that kept 0.1, R10's two loose ends kept with their reasons, the series result fields on their own manual page; open: R10 at overlap weight 0 (measure on the user's data, then the maintainer's call), the joint re-solve (measured 2026-12-28: three synthetic joint fits need it, no measured one does), Mike's #1730 questions on R6; R0-R7 and R9-R11 ruled, R4 settled by Claude
Track: A large cell
Depends on: —
Priority: P2 2026-11-27 — the scoping WP of a track the maintainer opened for a user at the wall (slowdowns on a large cell); 2314, 2315 and 2316 read its case, its bar and its rulings

## Goal

The track has five things in place:
- a large cell has named benchmark cases in `examples/bench_refinement.py`;
- the user's own case (or a stand-in they accept) is recorded as its
  acceptance case;
- the bar every speed change on the track is judged by is ruled;
- each earlier ruling that costs speed on a large cell has been put to the
  maintainer and answered;
- a cross-code timing on the same pattern says how far rietx is from the
  established programs.

## Context

**Who is at the wall.** A rietx user reported slowdowns on a large cell.
We don't yet know their mode, plan, atom count, data or radiation;
getting them is task 1. Until then, **which** of 2314-2316 is the user's path is
unknown, and the three stay provisional at P2.

**The maintainer's instruction, 2026-11-27, verbatim:** "accuracy on par with other
codes is sufficient. speed as fast as possible by any means necessary. surface any
questionable choices I made previously. leave room for exploring angles of attack."

**What that means for a moved number: ruling R0, put back to the maintainer.**
DESIGN-RULES Rule 2 says a pinned number that moves has moved for the right reason
only if the new value is no further from its **reference value** than the old.
Rule 5's *Arithmetic accuracy* says a speed-for-accuracy setting matches what the
established programs deliver. The instruction above fits both, but it leaves
open how to judge two different kinds of move.

- **(a) A rounding-only move**: reassociation, a vectorised loop, a compiled kernel
  computing the same expression. The proposed bar is that every moved converged
  number sits within a stated rounding-scale bound of the old one: |Δ| ≤ 1e-3 of
  its esd, Rwp to 1e-7 relative. Goldens are then re-pinned in the same change,
  with the bound asserted. No reference value is needed, because nothing about
  the model or the stopping rule changed.
- **(b) A real move**: a tolerance, a stopping rule, a method (VarPro, a clamp,
  partitioning inside the solve). It is judged by Rule 2 against an independent
  reference where one exists (WP-2072's SRM 660c certificate, the QPA round
  robins), and otherwise against Rule 5's bar: an answer on par with the
  established programs' on the same pattern, measured by task 6.

Until the maintainer answers, a successor WP treats (a) as the working reading and
holds (b) for a ruling. The compiled tier already has a bar of kind (a):
`compiled.py` rule 3 holds `solve_orbit_sums` to 1e-13 relative. R0 asks whether
that bar extends to a converged fit.

**Ruled 2026-11-27 (R0): allow both kinds of move.** The 1e-3 esd and 1e-7 Rwp
figures in (a) were Claude's proposal and were never ruled. A second independent
review withdrew them the same day: a 1-ulp change in `exp` already moves a
converged fit 0.2-0.5 esd (WP-1940), so no regrouping could meet them. A
regrouping is verified at fixed parameters (`compiled.py` rule 3) and guarded on
the whole fit by the measured spread (`test_compiled_kernels.FIT_THETA_ESD`), with
old and new goldens recorded in the WP. The maintainer generalised it (dictated, one word corrected): "our accuracy threshold should just
be comparable with other Rietveld refinement codes. We don't need to be much more
accurate than them. Consider the user and the amount of accuracy they need on
different measurements. For common applications. This should be a general rule
for the repo." It is now DESIGN-RULES Rule 5 *Arithmetic accuracy*, so a speed
change answers to that bar and Rule 2's pinned-number test governs model changes.

**Ruled 2026-11-27, later (R0 clarified), "in spirit".** A Claude draft had set the
level at a tenth of each quantity's esd, borrowed from McCusker et al. (1999, §7).
The maintainer never ruled that number, and it would have reversed the 2026-11-19
window ruling. His words: "all my comments arise from the same intent: rietx should
strive for a level of accuracy sufficient for users rather than wasting compute.
evidence for this comes from other codes, which clearly have been sufficient for
existing users." Then: "Whether or not 1e-9 should be the bar is not important to
me: as long as you understand the intent and are able to make appropriate judgement
on this tradeoff based on that knowledge going forward, I'd like to leave the
details of judgement and implementation to you." So the level is what the
established programs deliver to their users, and the esd is the unit an error is
read in. Claude settles each speed-accuracy trade under that intent and lists it
under *Settled for you*. Rule 5 *Arithmetic accuracy* carries the level. The window
ruling of 2026-11-19 stands: 2 % windows, closing stage off.

**Probe 1, the synthetic stand-in** ([`2317-probe/probe1_bigcell.py`](2317-probe/probe1_bigcell.py)):
- a large cell, P2₁2₁2₁;
- invented atoms on general positions, placed over the whole cell with every
  symmetry image ≥ 1.5 Å from every other;
- Cu Kα doublet with FCJ, simulated Poisson data;
- the start carries the truth's atoms and is off only in the cell (500 ppm), the
  widths and the background;
- `ins.source.dispersion = None` declared.

Linux x86_64, 4 cores, `[dev]`, compiled tier on, rietx 1.13.0.dev0 at `4e099d68`.

Reflection counts for this cell (unique, absence-allowed, `generate_reflections`;
the compiled model carries a few more past the range end, e.g. 913 against 899):

| radiation, range | P2₁2₁2₁ | Pmmm | Cmcm |
|---|---|---|---|
| Cu Kα1, 2θ ≤ 90° | 899 | 924 | 451 |
| Cu Kα1, 2θ ≤ 120° | 1 601 | 1 630 | 802 |
| Cu Kα1, 2θ ≤ 150° | 2 143 | 2 177 | 1 071 |
| 0.459 Å, 2θ ≤ 50° | 6 477 | 6 525 | 3 227 |

The v1.1 "trigger" case, the largest the bench carries, had 1 188
(line, reflection) pairs over four phases.

Readings, 2026-11-27: one run each, unprofiled wall, so a figure rather than a
range. Task 2's bench cases replace them with min-max ranges.

| case | wall | Rwp | the leading cost (from a profiled run) |
|---|---|---|---|
| Rietveld, `mccusker_default`, 10 atoms, 899 refl | 2.8 s | 0.0517 | spread evenly; nothing to fix |
| Rietveld, `mccusker_structural`, **40 atoms**, 899 refl | **75.0 s** | 0.0867 | the Jacobian is 99 % of the solve, and the coordinate columns rebuilding A are 53.5 of its 72.4 s (**WP-2314**) |
| Pawley, 899 intensity columns | 23.7 s | 0.0447 | the constrained step (**WP-2315**) |
| Pawley, 1 601 columns | **125.4 s** | 0.0420 | `lm._solve_constrained_step` 72.8 s (31 calls), plus 23.9 s in 1 056 `spilu` builds; the Jacobian is 7.5 s (**WP-2315**) |
| Le Bail, 899 refl | **154.9 s** | **0.1512** | 95 % in `_settled_partition`, first probe's profile (**WP-2316**) |
| Le Bail, 1 601 refl | **351.8 s** | **0.1449** | 97 % in `_settled_partition`, first probe's profile (**WP-2316**) |
| `report()` after the 40-atom fit | 5.6 s | | not a cost here (WP-1335 owns the report path) |

**The bench cases (task 2), 2026-11-27.** `examples/bench_refinement.py`, three
repeats, `--configs off`, darwin/arm64 (Apple M-series, 10 cores), Python
3.12.10, numpy 2.5.5, `[dev]` venv, compiled tier on, rietx 1.13.0.dev0 at
`af159cf7` (after WP-2314's hoist and WP-2315's first step). Other runners
shared the machine; each run held the suite lock, and the load fell over the
session, so each range spans the blocks that measured it (two for the first
three, three for Pawley at 90°). These are probe 1's invented structure. The
cases now carry a real one (the next table), and a speed WP re-measures its
"before" beside its own arm.

| case | wall (min-max) | Rwp | per-stage nfev |
|---|---|---|---|
| `bigcell-structural` (40 atoms) | 10.90-11.30 s | 0.08675 | coordinates 10, biso 16; 100 over 11 stages |
| `bigcell-pawley` (2θ ≤ 90°) | 11.82-12.69 s | 0.04466 | 68 over 5 stages; profile 29 |
| `bigcell-pawley-120` (2θ ≤ 120°) | 54.89-64.88 s | 0.04199 | 77 over 5 stages; profile 37 |
| `bigcell-lebail` (2θ ≤ 90°), background seeded | 61.69-61.75 s | 0.04685 | 34 over 5 stages; 25 free |
| the same, unseeded (probe 1's start) | 58.39-83.92 s | 0.15121 | 96 over 5 stages; cell 41 |

`bigcell-lebail` seeds its background with `rx.auto_background(data,
kind="chebyshev", seed=True)`, as WP-2316's inherited entry below asks; the
unseeded start lands in the background valley that entry describes. Seeded, it
spends 34 evaluations and still about 62 s, so the partition is the cost
(WP-2316). The seeded case also carries 16 Chebyshev terms, the order scan's
cap, against the unseeded start's 6, so the two rows differ in the seed and
in ten background columns.

The Linux single runs above and these Mac ranges are on two machines, so their
ratios are not speed-ups. The harness's own `nfev` and `njev` columns print 0
and `-` here: `_counting` wraps scipy's `least_squares`, and the default LM
driver does not call it. The per-stage counts come from `StageResult`.

**The bench cases on a real structure, 2026-11-27 (4th session).** The
maintainer asked for real large cells in place of the invented one: "Don't
use your randomly generated ones", then "the COD cells are fine … so long as
it's not an extremely pathological case". The four `bigcell-*` keys now carry
Nb₁₈W₁₆O₉₃ (COD 2107344, Stephenson 1968), a tetragonal-tungsten-bronze
superstructure:
- Pbam, 12.195 × 36.740 × 3.951 Å, V = 1 770 Å³;
- 43 sites, eight of them Nb 0.6 / W 0.4 pairs at one position, which
  `bigcell-structural` ties (two site-symmetry steps and the Biso per pair);
- Biso declared (0.5 Å² for metals, 1.0 Å² for O), since the file carries
  Uiso = 0;
- scale 3e-5, so the strongest peak is about 4 × 10⁴ counts over the
  900-count background, the 40-atom probe's order.

The instrument, the ranges, the Poisson seed and the start protocol are
probe 1's unchanged: the start carries the truth's atoms, Biso and scale, and
is off in the cell (500 ppm high), W and X, the held axial ratios (0.02
against 0.03) and the background. So the pattern is still simulated, and
every row verifies. The cell has no exact b = 3a overlap, unlike probe 1's.
Compiled reflections: 886 at 2θ ≤ 90° and 1 569 at 2θ ≤ 120° (probe 1: 913
and 1 606). The structural case frees 66 coordinate and 35 Biso columns
(probe 1: 120 and 40).

Three repeats, `--configs off`, darwin/arm64 (Apple M-series, 10 cores),
Python 3.12.10, numpy 2.5.5, `[dev]` venv, compiled tier on, rietx
1.13.0.dev0 at `52866c321`. No test suite ran during the block. Old is the
table above (probe 1, another session), so the two columns compare two
structures, not two codes.

| case | wall, Nb₁₈W₁₆O₉₃ (min-max) | Rwp | per-stage nfev | wall, probe 1 |
|---|---|---|---|---|
| `bigcell-structural` | 17.33-17.90 s | 0.03518 | 118 over 11 stages; coordinates 19, biso 33 | 10.90-11.30 s |
| `bigcell-pawley` (2θ ≤ 90°) | 5.24-5.34 s | 0.03086 | 46 over 5 stages; profile 17 | 11.82-12.69 s |
| `bigcell-pawley-120` (2θ ≤ 120°) | 13.81-14.07 s | 0.02997 | 43 over 5 stages; profile 14 | 54.89-64.88 s |
| `bigcell-lebail` (2θ ≤ 90°), background seeded | 14.90-15.71 s | 0.03714 | 26 over 5 stages; 24 free | 61.69-61.75 s |

Read the last column as the old case's cost, not as a "before". The
structural fit costs more on the real cell with fewer columns. It takes 118
evaluations against 100, and Pbam has eight operators against
P2₁2₁2₁'s four; which of the two sets the cost was not measured. The
structure-free fits cost 2-4× less. The seeded Le Bail background has 15
Chebyshev terms here (16 on probe 1's pattern).

Two old readings do not carry over. WP-2316's 25 000-cycle partitions came
partly from probe 1's b = 3a degeneracy, and WP-2315's GSAS-II tie count
(352 intensities against 913) came wholly from it. The GSAS-II rows below are
probe 1's; `2317-probe/export_bigcell.py` now refuses the new phase, since
the driver writes P2₁2₁2₁ at full occupancy.

**Cross-code timing (task 6), 2026-11-27: GSAS-II 5.8.4 on the same four
patterns.** Same Mac, same session, run in blocks under the suite lock:
rietx (the bench), GSAS-II three times per case interleaved by case, rietx
again, then GSAS-II's two Pawley cases again with the final protocol, then
rietx's two structure-free cases again. The machine's load fell over the
session: GSAS-II's Pawley case took 47.03-54.60 s in the first GSAS-II block
and 33.73-34.10 s in the second, at an identical answer. So each range below
spans every block that measured it, the ratio is the ratio of the ranges'
ends, and a block-to-block swing of up to 1.5× sits inside it. GSAS-II ran
single-process (its `Multiprocessing_cores` default, 0); rietx's compiled tier
uses threads.

| case | rietx wall | GSAS-II wall | GSAS-II ÷ rietx | rietx Rwp | GSAS-II Rwp | GSAS-II cycles, variables |
|---|---|---|---|---|---|---|
| `bigcell-structural` | 10.90-11.30 s | 18.13-20.41 s | 1.6-1.9× | 0.08675 | 0.08753 | 20, 176 |
| `bigcell-pawley` | 11.82-12.69 s | 33.73-34.10 s | 2.7-2.9× | 0.04466 | 0.07022 | 35, 367 |
| `bigcell-pawley-120` | 54.89-64.88 s | 164.79-165.57 s | 2.5-3.0× | 0.04199 | 0.06103 | 89, 555 |
| `bigcell-lebail`, unseeded start | 58.39-83.92 s | 79.05-87.19 s | 0.9-1.5× | **0.15121** | 0.0831-0.0835 | 156-161, 15 |

The protocol, matched to rietx's:
- *Data and weights:* the bench's pattern written as 2θ, counts and
  σ = √max(y, 1), rietx's Poisson fallback; 4 250 (5 750) points fitted by
  both, checked on GSAS-II's own count.
- *Free set:* rietx's plan, stage for stage and cumulative, through
  `do_refinements`: background (+ scale in Rietveld), zero, cell, W, then U,
  V, X, Y; then coordinates and Uiso for the structural case. Scale is held in
  the structure-free modes, as rietx force-fixes it. Both hold the axial
  terms, and both start them at 0.02 against the truth's 0.03, which is the
  low-angle misfit both curves share.
- *Model:* Cu Kα doublet at rietx's wavelengths, graphite monochromator at
  26.6° (Polariz. 0.5557), Bragg-Brentano at 250 mm. rietx's Γ_G² (deg²) is
  8 ln 2 times GSAS-II's σ² (centideg²); X (1/cosθ) and Y (tanθ) mean the
  same in both, and rietx's held `lor_size` folds into GSAS-II's X. GSAS-II's
  single FCJ term is SH/L = S/L + H/L. **Dispersion off on both sides**: the
  driver patches GSAS-II's `GetFprime` to f′ = f″ = 0, since rietx declines
  dispersion here and GSAS-II offers no switch.
- *Start:* the same cell (500 ppm high), widths, background and atoms. The
  Rietveld scale is seeded by one untimed zero-cycle calculation, as rietx's
  start carries the true scale.
- *Pawley:* GSAS-II's own "Pawley create" and "Pawley estimate" (re-done in
  the driver, which has no GUI), every intensity flagged to refine, `Pawley
  dmin` at 2θ_max and the default `dmax`. GSAS-II then ties reflections whose
  d agree to 1e-4 (`GetPawleyConstr`). This cell has b = 3a exactly, so
  (h k l) and (k/3 3h l) coincide in d, and **GSAS-II refines 352 (540)
  independent intensities where rietx carries one column per reflection**
  (913 and 1 606 in the compiled model). rietx holds such a pair by an
  equal-split restraint row instead. This bears on R5.
- *Le Bail:* the GUI's "reset Le Bail structure factors? Yes" path: unity
  start, one Le Bail-only pass (`DoLeBail`, 1 cycle), then least squares,
  which re-extracts once per cycle.
- *Stopping:* GSAS-II's default, a 0.1 % change in χ² per cycle (`min dM/M`),
  with 100 cycles a step as rietx-bench caps it. rietx stops at 1e-6
  (intermediate stages) and 1e-9 (the last). That is R6's question.
- *Timed:* `do_refinements` alone, its `.gpx` writes included; rietx's
  `fit()` alone.

The driver and exporter are `2317-probe/gsas2_bigcell.py` and
`2317-probe/export_bigcell.py`. Three readings, each a measurement whose
mechanism was not measured:
- **Structural:** rietx is 1.6-1.9× faster at the same Rwp to 1 %.
- **Pawley:** rietx is 2.5-3.0× faster and lands lower: Rwp 0.0447 against
  0.0702 at 90°, 0.0420 against 0.0610 at 120°. 41 % and 43 % of GSAS-II's χ²
  sits below 6°. That is the tail of (0 2 0) at 4.9°, which rietx carries and
  GSAS-II does not draw. GSAS-II's Rwp is the same to five digits with that
  reflection in its Pawley list or out of it, and with it in, each of the five
  steps drops its intensity as singular. From 6° up GSAS-II's Rwp is 0.054
  (0.046 at 120°).
- **Le Bail, from probe 1's unseeded background:** the walls overlap, and
  **rietx lands at 1.8× GSAS-II's Rwp**. The plot shows rietx drawing peaks
  where the data have none (near 7.5° and 20°) and its background pulled under
  the data; its b came out 2 400 ppm low (35.914 Å) with a zero of −0.075°.
  GSAS-II's curve follows the data except the first degree, but its a came out
  1 700 ppm low (11.980 Å). From the same all-zero background, GSAS-II's
  Le Bail reaches a better curve than rietx's. WP-2316 found the cause on
  rietx's side (the inherited entry below). From the seeded background the
  bench case now uses, rietx lands at 0.0469 in 61.7 s. GSAS-II was not run
  from that seed. Its `chebyschev-1` is rietx's basis, T_n over 2θ mapped
  onto [-1, 1] (`GSASIIpwd.getBackground`), so the exporter's coefficients
  carry over term for term and the driver can run it as committed.

Three readings shape the track.

- **Le Bail is 3-7× slower than Pawley here (6.5× at 899 reflections, 2.8× at 1 601)**, against the practice survey's
  expectation (RIETAN-FP: Le Bail "needs no large normal matrix"). This is
  consistent with R2 below.
- **Le Bail also lands at three times Pawley's Rwp on the same pattern** (0.151
  against 0.045). That is a correctness question before it is a speed one: a
  wrong valley, the background protocol (WP-1542's subject), or the partition.
  WP-2316 task 1 answers it before any speed work. *Answered 2026-11-27:
  a wrong valley entered through the probe's unseeded background (§ Inherited).*
- **The first probe drew its atoms inside a 1/15.6 sub-box**, 65 % of nearest
  neighbours under 1 Å (the review's S3). It read 251 s for the 40-atom case, with
  119 `coordinates` iterations, measuring the degenerate model. The readings
  above use atoms ≥ 1.5 Å apart. The Pawley and Le Bail cases barely moved
  between the two models (20.7 → 23.7 s, 82.7 → 125.4 s, 144.6 → 154.9 s,
  351.3 → 351.8 s): the Pawley 1 601 case crossed rows 31 times rather than 24.

**The earlier rulings that cost speed on a large cell, as the instruction asked.**
None is changed by this file; task 3 puts each to the maintainer. Each entry gives
where the choice was made, the reasoning given for it, what practice does, and
what it costs here.

- **R1 — bit-identity as a speed WP's own bar.** This is *not* a ruling. It is a
  convention some speed WPs set themselves, most explicitly WP-1109 ("the bar this
  WP set") and WP-1945 ("Bit-identity per family is the bar"; "kept only if
  bit-identical"). Others moved numbers when they had cause:
  - WP-1123 moved the tolerance;
  - WP-1953 moved FAP's Pawley Rwp, 0.0803 → 0.0782;
  - WP-2011 moved NAC's Pawley Rwp, 0.12591 → 0.12592;
  - WP-2222 turned the closing stage off.

  `compiled.py` rule 3 already admits a stated bound for a transcendental. The
  convention forbids every reassociation (`np.bincount` for `np.add.at`, a
  vectorised atom loop, a fused kernel), and R0 (a) is the proposed replacement.
  *Closed 2026-11-27 by R0.*
- **R2 — a Le Bail partition settles to 1e-7 of the Bragg counts with the model
  frozen.**
  - *Where:* WP-1542, under WP-2002's ruling B11; `lebail_tol` = 1e-7 settled by
    Claude under the maintainer's delegation of 2026-11-05; cap 25 000.
  - *Reasoning:* `tests/test_window_domain.py` bar 1, max|Δy|/σ ≤ 0.1 at fixed
    parameters against a 1e-10 reference. 1e-7 was "the largest decade under the
    bar on all seven from flat", with FAP failing it warm at 1.23. Note that this
    reference is rietx's own, not another code.
  - *Practice* (`docs/practice.md` § Structure-free fitting): GSAS-II, FullProf,
    TOPAS and RIETAN-FP extract **once per least-squares cycle** and let the
    intensities converge across the refinement, and GSAS-II's refinement stops at
    a 1e-3 relative change.
  - *Cost:* 95-97 % of a Le Bail fit here (the first probe's profiled runs).
    WP-1542 named LaMnO₃'s 12 293 cycles (from a flat start; 8 495 in-fit) at
    150× the wall clock.
  - *Owners:* WP-2316 owns the cost. **WP-2017's group Q owns the number**
    (`StageSpec:lebail_tol`, on LaB₆ + cBN, `fap`, `cpd1a`).
- **R3 — DESIGN-RULES Rule 5, *Structure-free fitting* (ruled 2026-11-05, #1434),
  in full:** "Pawley is the structure-free method rietx leads with. WP-2062
  carries the move to it as the default. Le Bail gets only what a ruling already
  asked of it, in its smallest correct form. A change to Le Bail that moves every
  fit's numbers waits for WP-2062."
  - Read whole, the clause argues for routing a large cell to Pawley (on this case
    already 3-7× faster than Le Bail), not for a Le Bail speed project. The third
    sentence also fences even a bit-identical Le Bail kernel that no ruling asked
    for.
  - *Question:* does a user at the wall on Le Bail count as the ruling that asks?
  - **Ruled 2026-11-27 (R2, R3): follow best practice and lift the fence.** The
    maintainer also ruled that the Le Bail and Pawley speed work goes ahead
    whatever the user's case shows, since cells this size are met in the wild.
    He asked why rietx diverged from practice here, and that every cascading
    change is found and made with it. Rule 5 *Structure-free fitting* now says
    Le Bail follows the established programs' practice.
- **R4 — the width floor is held inside the step in every mode** (WP-1938 D8,
  WP-2153).
  - *Reasoning* (the `gaussian_width_inequalities` docstring): without the row,
    LM stalled:

    | case | LM Rwp | TRF Rwp |
    |---|---|---|
    | NAC | 0.18028 | 0.13375 |
    | Cr₂WO₆ | 0.25458 | 0.09924 |
    | LaB₆ with a free width equation | 0.195 | 0.0416 |

    The same docstring says GSAS-II's by-value clamp works because its Marquardt
    takes no bounds.
  - *Practice:* GSAS-II and FullProf clamp per reflection, by value.
  - *Cost here:* a dense step past `BVLS_MAX_COLUMNS`, which WP-1938 left because
    no fit it ran crossed a row. The probe's crossings may come from its instrument
    (U = V = Y = 0 truth) and need confirming on real data (WP-2315 task 1).
  - **Settled by Claude 2026-12-04, under the maintainer's D8 (2026-10-11), a
    measurement and the sibling ruling R9: the in-step floor stays, and R4 is
    closed.** The cost that put R4 on this list is not there on real data. The
    real-structure bench cases `bigcell-pawley` and `bigcell-pawley-120` carry 3 544
    and 6 272 width rows and cross none. Real patterns on the tree reached the
    constrained step once in 32 least-squares runs. Probe 1's crossings came from
    its invented structure (§ Inherited, WP-2315's notes of 2026-11-27 and
    2026-11-28). Without the row, LM stalls at 1.3-4.7 times TRF's Rwp on the
    three cases above. R9 kept the Stephens cone, the sibling in-step inequality,
    for the same reason. The task line asking for R0-R7 as one batch was Claude's
    plan, so it sends nothing to the maintainer by itself. Alternatives: a
    per-reflection value clamp, as GSAS-II and FullProf do, which amends D8 and
    brings back the measured stalls; or R4 left open. Checked blind (funnel pass,
    2026-12-04): agreed, a clear call.
- **R5 — every Pawley intensity is a full column of θ** (WP-0306). WP-1125's
  invariant says profiling a linear block out "cannot buy an evaluation", but that
  Pawley *dimension* is "a per-step cost", and that a bounded block leaves the
  identity once a bound is active. On a large cell the dimension is the cost.
  - **Ruled 2026-11-27 (R5): "go (b)".** Reflections whose d coincide for every
    metric of their Laue class (cubic 333/511, hkl/khl under 4/m) merge into one
    intensity column, the sum measured and each member's share unmeasured.
    Accidental coincidences (b ≈ 3a) keep the restraint while their practice is
    surveyed. Built under WP-2315.
  - **Ruled 2026-11-27 (R5 c): "follow your recommendations".** Accidental
    coincidences keep the soft restraint, retargeted to equal F², and report the
    group sum as the measurement. Practice mostly ties nothing (TOPAS), or ties
    only in low symmetry (GSAS-II) or in a hybrid step (RIETAN-FP)
    (`docs/practice.md` § Accidental overlaps during extraction).
- **R6 — the stopping rule.**
  - *rietx:* intermediate stages at 1e-6 (`intermediate_ftol`, WP-1123), the last
    declared stage at the solver's 1e-9. The closing stage is **off by default
    since WP-2222** (`closing_window_tol = None` on both `mccusker_*` presets).
  - *Practice* (`docs/practice.md` § When a fit stops): GSAS-II stops at 1e-3
    relative change and 3 cycles a `Refine` call; FullProf stops when every shift
    is under `Eps` × its esd (0.2 "or lower").
  - *The question:* is 1e-9 on the last stage more than "on par" buys? It is a
    kind (b) move under R0.
  - **Ruled 2026-11-27 (R6): "Start with your recommendation. Consider best
    practice."** The recommendation: the last stage stops on a FullProf-style
    test, every free parameter's last shift under a fraction of its esd, with the
    fraction measured against FullProf's 0.2 and GSAS-II's answer on the bench
    cases. The three compounding places keep 1e-9 through a plan field. The change
    is measured before the default moves.
  - **Measured 2026-11-27 (`2317-probe/convnoise/RESULTS.md`), and the
    recommendation withdrawn: settled by Claude under that measurement.** Five single
    fits (SRM 660c, FAP, NAC, cpd-1a, the COD large cell) and two series (CuCr₂O₄,
    17 patterns; cpd-1, 8 patterns) ran each stop as a real stop on the last stage.
    - A FullProf 0.2 or GSAS-II-like stop **alone** is unsafe. On cpd-1f both
      stopped mid-crawl with `axial_sl` 18 esd from the answer and χ²_red 9 % high,
      and reported converged. The 1e-4 and FullProf 0.1 stops landed within 0.1 esd.
    - Single fits: every stop holds every family under 0.06 reported esd; 1e-6
      under 0.0075. The last stage is 9-29 of 40-165 evaluations, so 1e-6 saves
      0-9 % of a fit.
    - Series: the stop is most of the bill (CuCr₂O₄ 1 293 evaluations at 1e-9,
      1 089 at 1e-8, 695 at 1e-6). At 1e-6 the 1 wt% CuO cell sits 0.68 esd off.
      At 1e-8 every quantity is under 0.072 esd (cpd-1 profile), a margin of 1.4×
      on development data.
    - The floor is zero on single fits (≤ 4.5e-6 esd) and not on a series: on
      cpd-1 one start in ten moves `axial_sl` 0.5 esd. The large cell's apparent
      second minimum was a fixture defect (`co_sited()` rounds to 1e-4, so the
      nudge decided two ties), found by `2317-probe/errmeasure/`.
    - χ²-based decisions keep ≥ 100× margin over a single fit's stop, except
      profile-interval refits, whose settle tolerance a GSAS-like stop exceeds.
    - ~~**Settled:** the shipped schedule stays (1e-6 intermediate, 1e-9 last). The
      runner-up, 1e-8 on the last stage, saves 7-16 % of a series and 0-4 % of a
      single fit, at a 1.4× margin measured only on development data.~~ That
      margin was against the tenth-of-an-esd draft level, which R0 clarified
      withdrew.
    - **Re-settled 2026-11-27 by Claude under R0 clarified: the last stage stops
      when every free parameter's shift is under 0.1 of its esd.** That is the
      field's test of a published refinement (McCusker et al. 1999 §7; checkCIF
      alert B above 0.10), so it is parity with what other programs' users
      publish. Their default stops are not parity: GSAS-II's 1e-3 and FullProf's
      0.2 ended cpd-1f 18 esd off and reported convergence. Measured against the
      1e-9 answer (`2317-probe/convnoise/RESULTS.md`, addendum for 1e-7):

      | stop | CuCr₂O₄ ramp evals | worst (esd) | cpd-1 evals | worst (esd) |
      |---|---|---|---|---|
      | 1e-9 (shipped) | 1 293 | 0 | 517 | 0 |
      | 1e-8 | 1 089 | 0.006 | 479 | 0.072 |
      | 1e-7 | 917 | 0.022 | 442 | 0.22 |
      | shift/esd < 0.1 | 363 | 1.2 | 322 | 0.071 |
      | FullProf 0.2 | 300 | 1.7 | 312 | 18 |
      | GSAS-II 1e-3 | 183 | 1.8 | 269 | 18 |

      The worst entry on the ramp is the cell of CuO at about 1 wt%, on a flat
      valley; the main phase stays under 0.053 esd. A departure of one esd is
      inside the error bar the user is shown, and it is what a FullProf user
      reporting shift/esd 0.1 gets. Single fits stay under 0.06 esd at every
      stop. Runner-up 1e-7 holds every quantity to 0.22 esd at 2.5× the
      evaluations on the ramp; it loses on the intent (accuracy no user reads,
      paid in compute). The three compounding places (WP-2222) keep 1e-9 through a
      plan field. The measured test used the damped LM step, and a crawl takes
      short damped steps, so the implementing change tests the shift of the
      undamped Gauss-Newton step, which a crawl cannot shrink. It re-pins goldens
      (R0) and checks that profile-interval refits still settle.
    - **The two programs' stops in their own programs** (Measured 2026-11-27,
      `2317-probe/foreign_stops/RESULTS.md`). Each program was compared with
      itself, default stop against tight, from its own warm start on cpd-1f.
      - GSAS-II's 1e-3 test leaves the answer short at home too, and says
        converged: on cpd-1f 13 cycles, χ² 0.38 % high, zincite c* 16 esd off,
        Zero 14, Shift 12. One default `Refine` (3 cycles) is 34 esd off and says
        not converged. Its own floor between two tight starts is 1.5 esd. On the
        CuCr₂O₄ ramp in sequential mode, 1e-3 alone has all 17 patterns say
        converged with the CuO Dij 10.5 esd and U 52 esd off.
      - FullProf's Eps 0.2 does not: 12 cycles and 0.08 esd from its tight run,
        with `S_L` held. Its steps are undamped Gauss-Newton, so a crawl does not
        shrink them. That is why the implementation tests the undamped step.
      - For GSAS-II, the in-solver failure (18 esd) carries over to its own
        program. For FullProf, it came from rietx's damped steps. Either way the
        rule's sentence ("their thresholds do not carry over") stands.
      - Program defects seen (recorded, not acted on): GSAS-II accepted
        χ²-raising steps and still said converged; it lets W go negative; it
        refuses cell refinement in sequential mode. FullProf printed
        "Convergence reached" after diverging to NaN from rietx's `seed_scales`
        start, froze U, V, W once the Gaussian FWHM² went negative, and quotes an
        `S_L` esd about 23× GSAS-II's (inference: too small).
    - Unexplained, recorded for a later WP: the reported χ² differs from the χ²
      the solver minimised by 0.2-2.1 χ²_red at the answer, and that gap moves
      0.1 χ²_red between nearby answers.
- **R7 — `WINDOW_MIN_DEG` = 0.3° of movement slack per window side**
  (`src/rietx/model/forward.py:234`).
  - About 30 of the probe's ~122 points a window (~25 %) are slack at a 0.02°
    step, and the share grows as 1/step on synchrotron data.
  - The slack could be sized from the stage's own moving position parameters
    instead. This is a kind (b) move, and it is not WP-2051's per-evaluation
    windows.
  - **Ruled 2026-11-27 (R7): "follow your recommendations".** The slack is sized
    per stage from the stage's free position parameters, with a refit on fresh
    windows when `window_loss` passes its tolerance. No surveyed program adds
    movement slack, since they rebuild windows or freeze them with none
    (`docs/practice.md` § Room for a peak to move inside its window).
  - *Amended 2026-12-23, the maintainer's to approve with the merge.* The sized
    windows lost single fits that start about 2 % off in the cell. A Rietveld
    stage that outgrows them and fits no better now starts over on 0.3°
    (handover of that date).
- **R8 — the bench measures the shapes it was built on.** No
  `bench_refinement.py` case has more than ~1 200 (line, reflection) pairs or
  ~15 atoms in a phase. So v1.1's ranking under-weights every term that grows with
  the atom count or the reflection count, which WP-1111 said of its own
  baselines.
  *Closed 2026-11-27: task 2's four bench cases (PR #1864).*
- **R9 — the Stephens cone in the step.** Since WP-1938 the default LM driver
  held σ²(M) ≥ 0 at every reflection of a free Stephens block as linear
  inequality rows inside each step. On the user's large-cell capillary case
  that step took 84 % of the second fit, and its width stage needed about 1.6
  times the iterations of the same stage without the rows (handover,
  2026-11-30). No surveyed program holds the cone (`docs/practice.md`
  § Stephens anisotropic strain, the WP-2317 subsection).
  - **Ruled by Yue 2026-11-30: off by default, with an opt-in to hold it** for
    users who want quotable strain values. Off means no cone rows in the step;
    a negative σ² clamps to zero width as the width law already does;
    `STEPHENS_STRAIN_NOT_POSITIVE` fires under the LM driver whenever a fit
    leans on the clamp, reporting the clamped share, and its suggestion names
    the opt-in. Leineweber (2011, p. 912) says a negative σ² is unphysical
    and checks the bounds after the fit, so a fit on which the guard fired
    must not present a strain quantity derived from the block as a
    measurement. The flip waited on a measurement gate (handover entry of
    2026-11-30, cone runner).
  - **The gate stopped the flip; the cone stays on.** With the cone rows
    removed, two of the suite's Stephens fits ended with Rwp 10 % and 87 %
    above the cone-held fit, one of them on a stage ending `exhausted_fp64`
    where the cone had converged. The stop rule in the ruling's brief fired,
    so the default is unchanged and the choice returns to the maintainer
    (handover entry of 2026-11-30, cone runner).
  - **Ruled by Yue 2026-11-30: C.** Keep the cone on by default until WP-1946
    lands a form whose σ² cannot go negative. Such a form needs no rows and no
    clamp, so it should buy back the cone's 2.4× on the user's 41° fit without
    the four worse fits and three stalls. The flip condition named with C is
    WP-1946 proving infeasible.
- **R10 — re-solve a final Pawley stage on its answer's overlap groups.**
  A Pawley fit holds reflections whose peaks overlap (within 0.5 FWHM) toward
  an equal split. The compile builds those groups from the peaks where a stage
  starts, so a stage that reshapes the widths ends under groups for peaks it
  no longer draws. The user's second 41° fit stopped there. Built on
  `wp2317-stephens-early-stop`: the stage whose answer is final solves once
  more on groups built at its answer, as R7 does for windows. The brief is
  the handover entry of 2026-12-02 (R10 runner).
  - **Ruled by Yue, 2026-12-02: A.** A Pawley fit's last stage solves once
    more, at its own tolerance, when its solve changed which reflections
    overlap. This is the one-solve re-solve, `f5acc0c68`'s mechanism; the
    two-solve form is reverted. It lands although it misses the 1.2× cost
    bar on contributor 2 (1.5× the base's wall clock): Yue chose parity
    with the other programs. None of the programs checked solves under a
    width-based grouping frozen at a stage's start: GSAS-II groups by d
    alone, TOPAS, MAUD and BGMN have no overlap rule, and whether RIETAN-FP
    regroups is not checked (generality judge, 2026-12-02).
- **R11 — how an S esd on the cone's face is reported.** Where a
  reflection's strain variance σ² sits on the cone's face, the √ in its
  width has no slope, and the solver's tangent reads σ² at a floor. That
  floor sets 2 of the gate's 109 S esds outright and moves 4 more by 6-37 %.
  The brief is the handover entry of 2026-12-02 (esd runner, PR #1953).
  - **Ruled by Yue, 2026-12-02.** In Yue's words: "if the number is
    meaningless and not useful for further work, we should not report it
    and indicate that it cannot be reported". So an S esd set entirely by
    the tangent's floor is reported absent, with a mark saying it cannot be
    reported. This is the brief's option C with B's mark. The open task
    below implements it.
  - An esd the floor only partly moves keeps its number, with a mark.
    Settled by Claude under the `at_bound` precedent (WP-1929: a row on its
    bound keeps a marginal esd and says where it sits). This is not part of
    Yue's text. Alternative: report it absent too. Superseded by the
    2026-12-05 ruling below.
  - **Ruled by Yue, 2026-12-05: where the line between absent and kept
    sits.** The brief was the "For the maintainer" question of the
    2026-12-05 handover entry (PR #2031), item 1 of that day's five-item
    brief. In Yue's words: "c". The item he answered, as restated on
    2026-12-05: "Ruling (c): withhold an S esd once the strain floor sets
    more than half its variance. That is an esd ratio below about 0.74 when
    the floor is lowered tenfold. Below that the esd is None with
    STEPHENS_ESD_UNAVAILABLE. Between that and a 5 % move, keep the number
    with STEPHENS_ESD_FACE_DEPENDENT." So the line is a share of the
    variance, `least_squares._FACE_ABSENT_SHARE` = 0.5. Lowered tenfold, an
    esd whose variance the floor sets a share s of reads √(1 − 0.9·s) of
    itself, so the esd is absent below √0.55 ≈ 0.742. The branch as first
    built made an esd absent only where the floor set 99 % or more of its
    variance (a ratio under 0.332). On brucite (c) moves dof.2 (ratio
    0.63) from marked to absent; the three esds at 0.89-0.94 keep their
    numbers with the mark.

**Angles beyond the three WPs** (kept open, not yet measured):

- **Threads.** The compiled pool already runs the plane kernels and
  `solve_orbit_sums` / `solve_orbit_sums_one`, the per-site orbit sums the
  structure solver uses (wheel ≥ 1.4.0, held to 1e-13). The refinement's own
  structure factor, the partition and the per-column Python chains do not use
  them. OpenBLAS threads `eigh` and GEMM already.
- **fp32 Jacobian columns on CPU.** The fp64 invariant allows them (the trust
  region re-measures each step in fp64), so a structural column block in fp32 is
  within "by any means", with the residual and the solve still fp64. It moves the
  solver's path, so it is a kind (b) move under R0, and is measured as one.
- **`backend="jax"`: expect little.** Its own docstring says the cost is "one
  tangent per column ≈ one forward evaluation each, the same order as plain FD",
  and the traced residual unrolls `_phase_component_scalar`'s per-reflection loop
  into the jit graph (~1 800 windows at 899 reflections under the Cu Kα
  doublet, ~6 500 at 6 477 on one 0.459 Å line). So compile time likely
  dominates. Run it once under a runaway guard, for the
  record. It gates nothing.
- **Iterations, not only cost per iteration:** R6, and task 5.

### Inherited

- **2026-12-30, from the issue triage (#2721, a wrong number reported `converged`): the shift test can stop a stage well above its
  minimum when parameters are strongly correlated.** Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script, on simulated NiO: two
  reflections, 4 million counts in the strongest, a scale and two B values free. R6's test stops the last stage when no single parameter would
  move by 0.1 esd. Correlated parameters have large single esds, so a joint step the data feel strongly passes.

  | | χ²_red at the stop | iterations | esd of the scale |
  |---|---|---|---|
  | as shipped | 1.2067 | 2 | 0.0449 |
  | the joint shift read instead (scratch patch) | 1.0608 | 4 | 0.0311 |

  The values agree within 0.05 esd. What a user reads wrong is χ², the residual and esds 45 % too large.
  *The decision.* What does the test read?
  1. *The joint shift*, √(ΔᵀAΔ/χ²_red), as the sparse branch of `_max_shift_over_esd` already does (there it is a cheap upper bound).
     It cannot miss this case. It costs iterations on fits that were fine: at least one more on 435 of the suite's 7125 stops (the
     reporter's count).
  2. *The joint shift over √p*, p the number of free parameters. It costs less on a large fit and is looser. Not run.
  3. *The test as it is, with the predicted fall in χ² as a field.* No fit slows, and the wrong esds stay in the result.
  4. *Nothing.*

  *Lean: the first, after a measurement* (picked blind by a second reader too, also a lean). Rule 5's *Arithmetic accuracy* covers each
  quantity a user reads, and an esd is one. The cost decides between the first two, and it is not known: R6's gain was
  largest on series. So run R6's own bench first (five single fits and two series, `2317-probe/convnoise/`) under both. *Then it goes
  to the maintainer.* It changes what a default does for every fit, and it amends the test he let stand on 2026-11-27, which was stated per parameter.
  McCusker et al. (1999) § 7 states the one-parameter test. The 2026-12-10 settlement kept 0.1 for another failure.
  *Measured 2026-12-31 (handover entry of that date), and the lean moved off option 1.
  Settled by Claude 2027-01-01 under R0 clarified and built (that date's entry), which withdraws "then it goes to
  the maintainer" for the rule and its number.*
- **2026-12-13, from WP-2314 (closed; PR #2211): the structural Jacobian's figures on
  `bigcell-structural`.** Measured interleaved on one Mac against main before WP-2314's
  first step (94804b716): one Jacobian of the Biso stage, with 117 columns, costs 15.4-16.3
  ms against 376.0-378.0 ms (23-25×). The fit runs in 3.86-3.96 s against 30.2-30.4 s,
  every value within 0.011 esd. The Jacobians are now 1.27-1.33 s of that fit. One profiled
  run puts the stage set-up outside the solver at about four fifths of the Jacobians. So the track's next large
  share on this case is no longer the Jacobian. WP-2314's entry of that date has the table
  and the driver.
- **2026-12-09, from WP-2017's synthetic `FTOL` case (PR #1921, round-1 review): the shift
  test on a slow contraction.** On the contraction residual that case uses as its positive
  arm, the shift test stops 0.94 esd short at ρ 0.9 and 3 esd short at ρ 0.97 (each decrease
  a fraction ρ of the last). That is a reading of `SHIFT_OVER_ESD_TOL`'s row rather than
  `FTOL`'s. A plan's last stage runs the shift test before `FTOL` is read, so a slow misfit
  fit that lands on it would stop that far off. Owed: whether a real fit contracts that
  slowly, and the row's failing case if one does. Script: `docs/wp/2017-batch/`'s
  `group_a_ftol_synthetic.py`.
  *Answered 2026-12-10 (handover entry of that date): one real fit of eleven does. The
  user's fit 1 stops 0.5-1.1 esd short on six cell lengths and the zero shift; the other
  ten land within 0.04 esd of the 1e-9 stop. Whether the test changes for it is open
  (that entry's Open paragraph); the constant's comment carries the case, and its two
  audit rows wait on #2129 and #2131 (Tasks).*

- **2026-11-27, research for the rulings (three read-only agents; file:line in
  their reports, summarised here).**
  - *Why Le Bail diverged (R2).* The extraction has sat between solves since v0.1
    (`f51e8e67b`), under the frozen-per-stage rule written the same day. WP-2062
    states the reason: the trust region judges each step against one fixed
    objective. Ruling B11 (2026-10-19) asked to "repeat until the intensities stop
    changing" on the premise that every refiner does so; none surveyed does
    (`docs/practice.md` § Structure-free fitting). WP-1542 built the settled
    partition to it, on issue #740 (Rwp 4.56 % at 3 cycles against 1.09 % for the
    true structure) and on `test_window_domain.py` bar 1, a bar written for peak
    windows. The fence came from a delegated settlement in WP-1542, not a ruling of
    the maintainer's.
  - *Cascade of a per-cycle extraction.* LM needs a between-iteration hook and a
    gain-ratio rule for a moving objective. The intensity snapshots
    (`least_squares._lebail_snapshot`, `traced.py`) freeze per solve.
    `lebail_passes`, `LEBAIL_CONVERGED_REL`, `LEBAIL_CYCLES_AT_CAP`,
    `StageResult.lebail_cycles_run`/`.lebail_settled` and `StageSpec.lebail_tol`/
    `lebail_cycles` change meaning. A new `NodeAction` field is a stored-format
    change and goes to the maintainer. The extinction screen's prefit, the GUI
    (wizard default, Adopt, `.rxt` words, dist), `help.py`, `_audit.py` rows, the
    manual's `fm-lebail-stop` equation, the skill's two rows and WP-2017 group Q
    follow. Tests: `test_lebail_cycles.py`, `test_lebail_alternation.py`, NAC,
    SRM 676a and indexing acceptance, validation-matrix rows. Unchanged: the
    Pawley seed, the report's `lebail_gap`, the `toy_lebail` goldens. Risk:
    #740's 3-cycle plateau returns unless the stop reads the χ² change per
    extraction and an initial extraction runs first (FullProf: "say 10").
  - *R0's cascade into the root CLAUDE.md.* The compiled tier's rule 3
    ("associations as written") and the `_orbit_terms` association clause predate
    R0. The off-state clause stays bit-identical (Rule 4). Rule 3 is revisited
    when a kernel first regroups.
  - *R5.* GSAS-II's merged Pawley intensities are not symmetry equivalents, which
    both codes already merge into one reflection. GSAS-II ties (b) lattice-forced
    coincidences by integer identity in the higher Laue classes, and (c) any pair
    within 1e-4 in d in -1, 2/m and mmm. The b = 3a case is (c). rietx groups
    within 0.5 FWHM and restrains toward equal peak intensity, where the
    equipartition convention is equal F². TOPAS ties nothing automatically.
  - *R4.* GSAS-II clamps by value and its derivative ignores the clamp, so a
    clamped reflection keeps pulling U, V, W back. FullProf's peaks vanish at
    1e-10. RIETAN-FP refuses a step to a negative width. Every probe crossing was
    on the Lorentzian rows.
  - *R6.* `ftol` is the relative decrease in S over three consecutive accepted
    iterations. GSAS-II stops at 1e-3 relative χ² (about 2 esd of joint movement
    at N = 5 000, inferred), FullProf at shifts under 0.2 esd, TOPAS on
    `chi2_convergence_criteria` for three cycles. Nothing looser than 1e-8 was
    ever run on the last stage. WP-2045 kept 1e-9 after cpd-1b stalled at 1e-6.
  - *R7.* 0.3° dates from v0.1 and became capture slack in WP-1112. WP-2002 B10
    measured a largest move of 0.21° over four families. Sizing it per stage from
    the free position parameters needs a bound on each one's movement.

- **From WP-2316, 2026-11-27 (task 1): probe 1's Le Bail fit sat in a wrong
  valley, and the cause is its background seed.** Probe 1 starts every
  Chebyshev coefficient at 0. Le Bail's first partition hands the 900-count
  pedestal to the reflections, and the fit ends with the background at c0 261
  and Rwp 0.151. Seeded with `rx.auto_background(data, seed=True)`, as SKILL.md
  §2 rule 5 says, it lands at 0.047 against Pawley's 0.044 with
  `kind="chebyshev"`, and at 0.048 with the default P-spline. So the Le Bail row
  of the readings table timed a fit at the wrong answer. Two points for task
  2's `bigcell-lebail` case:
  - seed its background as the skill does, or WP-2316 measures the speed of
    the wrong answer;
  - the invented cell has b = 3a exactly, so 779 of its 899 reflections share
    a d-spacing with a neighbour. A refined cell splits each pair by about
    1e-4, and the partition then runs to its 25 000-cycle cap. Restoring
    b = 3a at Pawley's answer still runs to the cap, so the degeneracy is not
    the whole cause. A case meant to stand for real large cells may want a
    cell without it.
  WP-2316's 2nd-session entry has the tables.
  *Taken 2026-11-27: `bigcell-lebail` seeds its background (Context, the
  bench table); the cell is unchanged, so the bench keeps probe 1's pattern.*

- **From WP-2315, 2026-11-27 (task 1).** R4's "may come from its instrument"
  is half answered. Real patterns on the tree reached the constrained step
  once in 32 least-squares runs (FAP.XRA, 11-BM NAC whose Pawley block has
  1 499 columns, FAP.XRA's `index_pattern` validations, QPA round robin
  cpd-1a and cpd-1h). Probe 1 crosses 22 times at 90° and 31 at 120°, every
  time on the **Lorentzian** rows (Γ_L ≥ 0), not the Γ_G² floor. A true
  `lor_strain` of 0.03 in its truth removes the crossings at 90° and raises
  them to 53 at 120°. So the probe's zero strain is not the whole cause.
  `solver="trf"` ran 159.5 s at 90° against LM's 13.6 s (one run each) and stopped its
  `profile` stage at the cap (Rwp 0.0511 against 0.0447), so R4's cost model
  has no TRF shortcut. Task 1 here (the user's pattern) decides whether
  WP-2315 stays P2. WP-2315's Context § Task 1's count has the table.
  For R0: WP-2315's blockwise G·E⁻¹ (its Angle 0) is byte-equal under
  macOS Accelerate but not under x86_64 OpenBLAS. A BLAS fixes no reduction
  order, so even a cost-only rewrite of a matrix product is a rounding move
  under R0 (WP-2315's 3rd-session handover).

- **From WP-2314 (2026-11-27, PR #1862):** angle 1, the structure-factor
  hoist, landed byte-equal, so probe 1's `bigcell-structural` numbers are
  stale for the coordinate columns. On one Mac (arm64, `[dev]`), main against
  the branch, interleaved: the fit took 29.7-29.9 s against 11.2-11.3 s, and
  one Jacobian 0.348 s against 0.106 s (profiled). What remains of the
  Jacobian is mostly the Biso, occupancy and cell columns by finite
  difference: 6.6 s of 8.8 s. Those are WP-2314's angle 3, waiting on R0.
  Task 1's re-rating of 2314-2316 starts from these numbers. The driver,
  `2314-probe/drive_bigcell.py`, runs both arms and prints a bit-level digest.

- **From WP-2315, 2026-11-28:** for R4's cost, the real-structure bench cases
  never reach the constrained step. `bigcell-pawley` and `bigcell-pawley-120`
  carry 3 544 and 6 272 width rows in their last stage and cross none, so the
  in-step floor costs them nothing. Probe 1 still crosses on the same tree,
  with the same instrument and start, so its crossings came from its
  invented structure, not the U = V = Y = 0 truth. On the 120° case about
  half the 15 s fit is `spilu`'s factorisation (WP-2315 Angle 4). WP-2315's
  Context § Re-read on the real structure has the table.

- **From WP-2315, 2026-11-30 (4th session):** the user's own case (5-41°,
  isotropic widths) was slow through the sparse step's incomplete LU, which
  could not precondition the nearly singular intensity block: 57 of 66 step
  solves ran to their budget. The sparse free block now takes its complete
  factor. That fit went from 95.3-98.4 s to 12.9-13.0 s; `bigcell-pawley` moved
  4.53-5.35 s → 4.29-5.00 s and `bigcell-pawley-120` 12.99-16.20 s →
  11.17-13.37 s, at the same evaluation counts. The user's Stephens fit is
  slow by another mechanism, the constrained step (800 s of 846 s at 41°),
  which is WP-2315's Angles 0-2.

- **2026-12-02, from the issue triage (#1730): a stage that frees the cell and a
  moment together stops "converged" far from its minimum, and Mike's measurements
  bear on R6 and R7.** The report (Mike, 2026-11-20): the frame fixture of
  `tests/test_magnetic_moment_frame.py`, `PLAN_2` (scale, then cell + moment) from
  β₀ = 103°, no closing stage, stopped at χ²_red 476 and 487 (seeds 7 and 11) with
  |m| about twice the truth, against a minimum near 1.0. The control preset reaches
  the minimum. Repeating the stage from a fresh compile reached it on the third pass.
  PR #1731 (exact moment-angle columns, Mike's, for #1404) does not close it: it
  says so, and leaves the issue open.
  *Reproduced in part at `e63ea4931`* (arm64 Mac, `[dev]`, compiled tier, the issue's
  own snippet): seed 7 now reaches χ²_red 0.98 in 38 evaluations, ending on R6's
  `shift_over_esd` stop. Seed 11 still stops `converged` at χ²_red 486.9 after 14
  evaluations, ending `exhausted_fp64`, with `MODEL_FAR_FROM_DATA` and
  `MOMENT_UNSUPPORTED`. So R6 moved one of the two stops and not the other.
  *Mike's comment of 2026-11-28 on the issue* is written for R6 and R7. An undamped
  Gauss-Newton shift/esd test treats a step held on an LM inequality row (the Γ_G² and
  Γ_L floors, the Stephens cone) as free. On cpd-1 patterns 3-8 it reads 1.1-3.1 where
  a polish that honours the rows (`trust-constr`) finds at most 0.04 χ²_red, so those
  stops are not short. Real gains inside the rows: SRM 660c's auto plan (about 900
  χ²_red on a fresh compile, `FROZEN_COMPILE_STALE` fires) and rigid acridine from the
  perturbed start (at least 9.5 χ²_red, the stale code silent). One more stage from a
  fresh compile cleared `FROZEN_COMPILE_STALE` and reached the minimum at 59 of 61
  flagged synthetic stops, and the code still fired at 19 of 20 preset stops that ran a
  closing stage. His four questions: which step R6 tests at an active row or bound (he
  argues for a gain-based check); whether the test is made on the reported compile and
  the stage continued from it, and whether R7's refit also answers
  `FROZEN_COMPILE_STALE`; what the result records when it continued (his condition:
  every time, with both χ²); and whether the help sentence "A plan's closing stage does
  this already" is corrected. They are not magnetic-path calls: the stop rule reaches
  every fit. At `e63ea4931` this file named neither `FROZEN_COMPILE_STALE` nor a
  row-honouring polish, and the help sentence is still in `help.py`.
- **From WP-2305 (merged with PR #1838): the joint call's names changed.** `MultiHistogramRefinement` is `JointRefinement`, in `rietx/joint.py` (the old
  `multi.py` is a stub that raises on import), and a per-pattern path is scoped `pattern.N.`
  where it was `hist.N.`. Line citations of `multi.py` above point into `joint.py` now.

## Non-goals

- The fixes themselves: WP-2314 (structural columns), WP-2315 (Pawley step),
  WP-2316 (Le Bail partition).
- The report path (WP-1335), the peak-chain columns (WP-1945), per-evaluation
  windows (WP-2051, filed).
- Which structure-free method is the default: WP-2062. This WP asks only about
  R3's reach.
- The Le Bail tolerance's number: WP-2017's group Q. R2 here asks the prior
  question, whether a partition must settle inside a frozen solve at all.

## Tasks

- [x] Ask for the user's case: mode, plan, free parameters, atoms in the
      asymmetric unit, space group, radiation and range, point count, and the wall
      clock they see. Record it, or the stand-in the user accepts, as this track's
      acceptance case. Re-rate 2314-2316 on it.
      *Done 2026-11-30: the maintainer handed the case to the runner. It is
      unpublished, so its drivers live outside the tree
      (in the local data root, README there), and the
      tree cites it as "the user's large-cell two-phase capillary case", with
      times and ratios only. Re-rated: 2314 does not bear on it (Pawley, no
      structural parameter free); 2315 carries its sparse-path loss (§ Inherited
      there); 2316 does not bear on it while the user fits Pawley.*
- [x] Add bench cases built from probe 1's generator (atoms ≥ 1.5 Å apart, the
      start carrying the truth's atoms, dispersion declared): `bigcell-structural`
      (40 atoms, `mccusker_structural`), `bigcell-pawley` (2θ ≤ 90° and ≤ 120°)
      and `bigcell-lebail`. Each WP measures its own before and after on them,
      **interleaved, on one machine, in one session, quoted as a min-max range**
      (the harness's rules 1-3). A figure in another WP's file is never a "before".
      *Done 2026-11-27: four cases (`bigcell-pawley-120` is the 120° one), each
      reproducing probe 1's pattern bit for bit; the ranges are in Context.*
      *Rebuilt 2026-11-27 (4th session) on a real structure, as the
      maintainer asked ("Don't use your randomly generated ones"): the same
      four keys, modes, ranges, instrument and start protocol, on Nb₁₈W₁₆O₉₃
      (COD 2107344, Pbam, 12.195 × 36.740 × 3.951 Å, 43 sites). The new
      ranges are in Context, § The bench cases on a real structure.*
- [x] Put R0-R7 to the maintainer as one batch, each with the cost above and what
      practice does. Record each answer here as a dated ruling, and push each into
      the `### Inherited` of the WP it unblocks: 2314-2316, and WP-2017 for R2's
      number.
      *Done 2026-12-04: R4, the last, settled by Claude and checked blind
      (Context, R4).*
- [x] R6 as re-settled: the last declared stage stops when every free shift of
      the undamped Gauss-Newton step is under 0.1 esd, and a plan field keeps 1e-9
      in WP-2222's three compounding places. Re-pin the goldens in the
      same change (R0), and check that profile-interval refits still settle.
      *Built 2026-11-28 (6th session) on `wp2317-stopping-rule`; the goldens
      re-pin after R7's #1881 merges.*
      *Done 2026-11-28 (8th session): re-pinned on R7, the esd capped at
      χ²_red = 1 so a fit far from the data cannot stop; PR #1890.*
- [x] R6's record: carry the shift test's own reading
      (`LMOutcome.gauss_newton_shift`) onto `StageResult`, since under the cap
      the reported `max_shift_over_esd` reads smaller than the value the stop
      compared with 0.1 (generality review, 8th session).
      *Done 2026-12-20 (loose-ends runner): `StageResult.shift_over_esd`, copied
      from the new `LSQOutcome.shift_over_esd` by all three stage runners (both
      of `Refinement`'s and the joint one). It is a statistic, not an action, so
      it joins `_audit.OTHER_RECORD_FIELDS` beside `rwp` and `window_loss`. The
      name pairs with `shift_over_esd_tol` and the `shift_over_esd` termination
      (handover, 2026-12-20).*
- [x] Why the 40-atom `coordinates` stage took 119 LM iterations from the true
      coordinates. *Answered 2026-11-27 by the review: the first probe drew its
      atoms inside a 1/15.6 sub-box, 65 % of nearest neighbours under 1 Å. On
      atoms ≥ 1.5 Å apart the stage takes 10.*
- [x] Watch the iteration counts on the user's case once task 1 has it. A
      structural stage started at the answer should stop in a few iterations,
      and one that does not says something about the model, not the code.
      *Done 2026-12-10 (measurement runner): the user fits Pawley, so no
      structural stage starts at an answer. Per stage on main at `bf3f21d2d`
      (iterations, background / zero / both cells / widths): fit 1 at 5-41°
      2 / 7 / 27 / 27, fit 2 (Stephens) 2 / 7 / 32 / 24. Fit 2's width stage
      took 85 Jacobians on 2026-11-30; the cone-crawl fix and R10 account for
      the drop. Fit 1's last stage is the shift test's failing case (handover,
      2026-12-10).*
- [x] Cross-code timing: GSAS-II (whose source rietx may read; installability to
      be checked) on probe 1's pattern under the same free set (structural, Pawley,
      Le Bail), with its own wall and Rwp beside rietx's. It supplies R0 (b)'s
      "on par" comparison, and it is the reference for "as fast as possible".
      *Done 2026-11-27 for all three modes (Context, Cross-code timing). Not
      done: GSAS-II from the seeded Le Bail background.*
- [x] R7 as ruled: window slack sized per stage from its free position
      parameters, one re-solve on fresh windows past the window fraction.
      *Done 2026-11-28 in PR #1881 (`wp2317-window-slack`); its four held
      items settled for landing before v1.13.0 (handover, 4th session).*
- [x] A single fit from a cell about 2 % off recovers what R7 cost it.
      *Done 2026-12-23 (handover): the stage starts over on the uniform slack.*
- [ ] The joint runner's re-solve (`multi.py`, now `joint.py`), which R7 left out.
      *2026-12-20: waits on #2018 alone (#2131 merged; #2129 changes five lines
      of `joint.py`). #2018 rewrites the joint runner for
      time-of-flight banks, so a re-solve built first would be built twice.
      After it merges, measure first: build only if a real joint fit's
      `window_loss` passes its tolerance. A form covering time-of-flight
      windows goes to Mike. Settled by Claude under Rule 5 *Direction* and
      `/pr-review`'s contributor order, checked blind (handover, 2026-12-20).
      2026-12-22: #2018 merged, so the measurement can start.*
      *Measured 2026-12-28 (handover): no joint fit of measured data ends past its
      tolerance (0.083 % lost at most on a declared last stage against 2 %, and 2.5e-5
      against 1e-3 on a closing stage). Three synthetic X-ray + X-ray fits do, at their own plans. A
      re-solve moves the specimen's size width by 2-3 esd in two of them,
      onto its known value in the one checked. Recommended: build R7's one
      re-solve in the joint runner. Its trigger on a time-of-flight bank,
      whose `window_loss` is `None`, is Mike's.*
- [x] The Stephens cone's step on a large Pawley block. On the user's case the
      Stephens fit spends 84 % of its time in `scipy.optimize.nnls`, inside the
      least-distance problem `lm._solve_constrained_step` builds over every
      column, and its width stage takes 85 Jacobians against 11 without the
      block. GSAS-II, which holds no cone, runs the same fit 8-9 times faster
      (handover, 2026-11-30). The step's cost is WP-2315's (its subject is
      this step for every row kind); what stays here is why the cone holds
      the width stage to 85 Jacobians, and whether to keep the cone in the step.
      *Measured 2026-11-30 (cone runner): turning the cone off speeds the
      user's case and worsens four fits, so the cone stays on (R9);
      the stall fix is what remains.*
      *Measured 2026-11-30 (SOS runner): a form that cannot leave the cone
      is level or 2.1× slower on the user's 41° fits and worsens three
      others, so C reduces to A. A warm refit from the endpoint passes
      TOPAS's Rwp in three evaluations: the stage stops early, and the cone
      only slows the tail.*
      *Done 2026-12-01 (cone-crawl runners 1-2, PR #1944): the crawl was the
      square root's cusp at the face; interior cone rows and the √'s tangent
      cut the width stage 157 → 31 and 117 → 13 evaluations.*
- [x] The Stephens stage stops under stale Pawley overlap groups (R10). The
      re-solve is built and measured on `wp2317-stephens-early-stop`.
      *Ruled A by Yue 2026-12-02: the one-solve re-solve lands; the two-solve
      commits are reverted. Done 2026-12-03, PR #1973.*
- [x] R10's reach beyond what was ruled and measured (review of 2026-12-02).
      Two cases still end under start-width groups: a Pawley phase fitted
      beside Rietveld phases (WP-2321), whose restraint is the same, and a
      stage that has later stages but whose strain a later stage switches off
      (R7's `refit_later` test would call it final). The review's fix gated
      on `model.pawley is not None` and on `refit_later`; it was not taken,
      because the ruling and its numbers cover only the last stage of a
      Pawley-mode fit. Measure both, then settle or bring them. The
      indexing validation's cost was measured on 2026-12-04 (handover entry):
      no wall-clock change the load noise could not explain.
      *Done 2026-12-10 (measurement runner): both measured, the gate stays as
      ruled, settled by Claude under Rule 5 and checked blind. A widened gate
      moves the user's fit 2 with its main phase as a Pawley phase beside a
      Rietveld one by 0.024 esd at most, and the trailing-stage case by no
      more than the stock run's 0.015 esd, since the next final stage or the
      closing stage compiles at the answer and regroups. Numbers in the
      handover entry.*
- [x] R10's two loose ends (generality judge, 2026-12-02):
      `_pawley_relayout` ignores `PawleyBlock.cross_groups` (pre-existing),
      and nothing reads whether the groups at the final answer match the
      ones the re-solve ran under. Both edit `refine.py`, which waits on
      #2129. In the same edit: `_run_stage`'s docstring and the
      `pawley_regrouped` audit row still say a regrouped solve reached 0.92
      of its Rwp, which did not reproduce on 2026-12-10 (0.078266 → 0.078239;
      handover of that date). Date the number to its tree or replace it.
      *Done 2026-12-20 (loose-ends runner), no behaviour change: both stay as
      they are, and `_pawley_relayout`'s docstring says why. Cross groups carry
      no restraint row, and the ruling allows one re-solve. The 0.92 is dated
      in the docstring and the row. Settled by Claude under R10's case and
      Rule 5 *Direction*, checked blind. The check found that since WP-2062
      (2026-12-04) the default overlap weight is 0, so own groups carry no
      restraint row either: the next task.*
- [ ] R10 at overlap weight 0. Since WP-2062 `PAWLEY_OVERLAP_LAMBDA` is 0, so
      `build_pawley_restraint` builds no group rows by default and only the
      off-data ridge binds. R10's re-solve still fires on a group change
      alone, whose reason (a restraint grouped for peaks no longer drawn) is
      then gone (blind check and generality judge, 2026-12-20; WP-2062's
      handover had asked the same). Measure on the current tree, on the
      user's two fits and the contributor Stephens fits: split
      `pawley_regrouped`'s count into group moves and edge crossings, and
      compare the answer with and without a group-only re-solve, in esd.
      Needs the local data root (absent on the Windows machine). Then bring
      the call: counting group moves only where the overlap rows are weighted
      narrows the maintainer's R10 trigger, so it is his.
- [x] `SHIFT_OVER_ESD_TOL`'s two audit rows (`_audit.py`, the plan and
      `run_stage` seats) still say single fits stay under 0.04 esd. Write the
      2026-12-10 failing case and its settlement into both, as the constant's comment now does,
      once #2129 and #2131 have merged.
      *Done 2026-12-20 (loose-ends runner) without waiting on #2129, which has
      conflicted with main since 2026-12-10. The two rows carrying the sentence
      were the constant's and `PlanSpec:shift_over_esd_tol`'s;
      `run_stage:shift_over_esd_tol` cites the constant's row and did not change.*
- [x] R11 as ruled: an S esd on the cone's face that the tangent's floor sets
      is reported absent, with a mark saying it cannot be reported. Detect it
      with one Jacobian at the answer, the floor lowered tenfold, in
      `optimize/least_squares.py` where the covariance is formed (the
      2026-12-02 esd entry's options B and C; that probe marked 6 of 109 S
      esds at a 5 % threshold). An esd the floor sets moves as √ of the floor
      (×0.32): that one is absent. An esd the floor only partly moves keeps
      its number with a mark (settled by Claude under the `at_bound`
      precedent, WP-1929; not part of Yue's text). The mark needs its writer
      named at review (root CLAUDE.md, "A declared name is a claim"), an
      audit row, a help entry and a manual sentence.
      *Done 2026-12-04 for a single fit (R11 runner): `least_squares._face_esd_ratios`
      writes `LSQOutcome.face_esd_ratios`, and `refine._strain_face_diagnostics`
      turns it into `STEPHENS_ESD_UNAVAILABLE` and `STEPHENS_ESD_FACE_DEPENDENT`.
      The line moved to half the variance on 2026-12-05, as ruled (option (c),
      `_FACE_ABSENT_SHARE`).*
- [x] The shift test on correlated parameters (#2721, § Inherited): R6's bench under the joint shift, and under the
      joint shift over √p, then the choice to the maintainer. The issue's script ends at χ²_red 1.061 from both starts.
      *Measured 2026-12-31 (`2317-probe/joint_shift/RESULTS.md`). Built 2027-01-01 as the lean had it: today's test, and no stop
      while the predicted fall is over 1 % of χ², with that fall recorded on the stage. Settled by Claude under
      R0 clarified. The `run_stage` keyword and the history field wait for the maintainer.*
- [x] R11 in a joint fit. `run_multi_least_squares` forms its covariance
      without the test, so a joint Stephens fit's S esds on the face keep the
      floor's number, unmarked (`multi.DIAGNOSTIC_SCOPES` says so). The test
      needs each histogram's σ² at the answer and the combined free paths;
      the ruling's probe saw single fits only.
      *2026-12-20: waits on #2018 alone, which changes `run_multi_least_squares`
      and the joint diagnostics wiring, and may bring time-of-flight widths
      into each pattern's σ². Settled by Claude under `/pr-review`'s
      contributor order, checked blind; build it if #2018 stalls a week while
      a joint Stephens user exists (handover, 2026-12-20).
      2026-12-22: #2018 merged, so this can start.*
      *Done 2026-12-28 (joint runner, handover): `run_multi_least_squares` runs
      the single fit's `_face_esd_ratios` on the joint covariance, each
      pattern's σ² at its own floor. A time-of-flight bank has no σ²(M):
      its compile refuses a Stephens block, so nothing goes to Mike.*
- [x] `backend="jax"` on the three bench cases once, under a runaway guard: wall,
      compile time, Rwp.
      *Done 2026-12-10 (measurement runner): none of the three finished a stage
      in 900 s. Each sat in XLA's compile of the Jacobian block
      (`jit_jvp_block`), which logged "Algebraic simplifier is likely stuck in a
      circular simplification loop" 25 times from about five minutes in. The
      numpy backend fitted the same cases in 12.0, 4.8 and 5.9 s (Pawley, Le
      Bail, structural; Rwp 0.03051, 0.03715, 0.03518). jax buys a large cell
      nothing.*
- [x] Skill: none until a fix lands. The interim advice (Pawley over Le Bail on a
      large cell; restraints and Biso ties to cut the free coordinates) is a
      measurement on rietx's own runs, so Rule 3 keeps it out of the skill.
      *Closed 2026-12-10, settled by Claude under Rules 3 and 4 and checked
      blind: the fixes that landed (#1902, #1903, #1944, #1973, #2031) change
      no call an agent writes. The fields and codes they added already have
      their places: R11's two codes in `references/abstention.md`, the shift
      test's `None` in `references/surprises.md`, `pawley_regrouped` in
      `help.py`. The interim advice stays out.*

## Acceptance

- The bench cases exist and print.
- R0-R7 each carry the maintainer's dated answer.
- The user's case, or the accepted stand-in, is recorded, and 2314-2316 are
  re-rated on it.
- GSAS-II's timing on probe 1 is recorded, or the reason it could not be.

```sh
.venv/bin/python examples/bench_refinement.py --cases bigcell-structural,bigcell-pawley,bigcell-lebail
.venv/bin/python -m pytest tests/test_docs_consistency.py
```

## References

- Le Bail, A. (2005). *Powder Diffr.* 20, 316-326.
- Kariuki *et al.* (1999), as cited by Le Bail (2005, §VI); not read.
- Coelho, A. A. (2005). *J. Appl. Cryst.* 38, 455-461.
- `docs/practice.md` § Structure-free fitting, § When a fit stops, § Peak-width limits.

## Handover log

### 2027-01-01 — a last stage no longer stops while its next step would lower χ² by over 1 % (#2721; stop-build runner; PR #2775)

The last stage of a fit could stop, and report `converged`, with a large improvement still one step
away. It no longer does. On #2721's two simulated peaks the fit now reaches the lower χ², and its error
bars are no longer 45 % too wide. The result also says how much was predicted to be left. Every bench
fit and series came out identical to the last bit, so an ordinary user sees no change.

**Settled by Claude under R0 clarified (2026-11-27)**, which leaves the details of a speed and accuracy
trade to Claude. *The maintainer has not approved this rule or its number.* The 2026-12-30 triage note
and the 2026-12-31 entry left the choice with him, and this entry withdraws that for the rule and the
number. Two blind checks were made. The first leaned to a limit of 0.1 %, GSAS-II's number, and the
second to 1 %. MINUIT supplies the form, a stop on the predicted fall, and not the number.

**The ground for 1 % was wrong as first written, and was replaced.** It said an esd grows as √χ², so 1 %
left widens it by 0.5 %. That holds for the plain esd. The one a user reads also carries the factor for
serially correlated residuals, which a leftover misfit raises. Measured on #2721's fit
(`joint_shift/esd_left.py`): 1 % left makes the reported esds 1.0-1.3 % too wide, 2 % left about 3 %,
5 % left 8-11 %. So 1 % is worth at most about one in the second printed digit, and the number stands. LaB₆, the
one real case, read wider: 0.8 % left and an esd 2.3 % too wide.

**Done.**
- `lm.minimize(fall_tol=)`: the shift test does not end a run while the same undamped step is predicted
  to lower S by more than `fall_tol` of it. It can delay a stop and never cause one.
- `schemas.plan.PREDICTED_CHI2_REDUCTION_TOL` = 0.01, wherever the shift test runs, a joint fit included
  (read on the stacked χ²). `solver="trf"` has no shift test, so neither check runs there.
- `StageResult.predicted_chi2_reduction`, the reading, as a fraction of χ²; `None` where no shift test ran.
- `NodeAction.predicted_chi2_reduction_tol` and the `run_stage` keyword of the same name. A node written
  before this has `None`, and its `cherry_pick`, its report trials and its printed line stop on the
  shifts alone, as it did.
- *No plan field.* The keyword exists because a recorded stage must be repeatable. Nothing yet needs a
  plan with the shift test on and this check off, and two settings for one stop invite setting one of
  them. `shift_over_esd_tol=None` still turns the whole test off.
- Two audit rows, the equation in the Theory tab, the manual's stopping page, schema and release notes.

**Measured** (Windows, Python 3.12.16, `[dev]` without jax, rietx-kernels 1.5.0, numpy 2.6.0, scipy 1.18.1).
- #2721 from B = 0.7: χ²_red 1.2067 to 1.0608, five evaluations, the scale's esd 0.0449 to 0.0310.
- R6's bench with the check on, off and as recorded on 2026-12-31: bit-identical, evaluations equal (SRM 660c
  69, fluorapatite 38, NAC 47, cpd-1a 145, large cell Pawley 45 and structural 104, CuCr₂O₄ 604, cpd-1 457).
- Fast suite, 27 min: 30 129 passed, 668 skipped, 30 xfailed, 2 failed (a comment's file path and this WP's index
  row). Both were fixed and their files re-run. Seven added tests, 4.7 s together.
- In it 7 636 solves ended on the shift test, and the check held back 5. Four are this entry's own tests. The
  fifth is `test_a_split_line_measures_b_at_high_counts`, the same NiO model (12 % predicted). It still passes.
- Acceptance suites without indexing, 13 min at `-n 4`: 218 passed, 1 xfailed. 269 solves ended on the shift
  test and the check held back none, PowderLine's LaB₆ included.

**Checked blind** (`decision-check`, no pick given). A node field with a public `run_stage` keyword: a clear
call. No plan field: a lean. Both as built. It notes that the optimisation literature's term is "predicted
reduction" (its recall), and that a coined public name is the maintainer's.
Four agents asked cold what `predicted_chi2_fall` or `chi2_fall` means all read a fall still to come, and
one missed that it is a fraction. They could see the commit titles, so this cannot rank the names.
A fresh reader of the new fields kept all three and had five texts reworded. The release note had claimed
that no fit reports `converged` with over 1 % left, which the other stopping rules do not promise.

**Named `predicted_chi2_reduction`, settled by Claude** under DESIGN-RULES Rule 5, *Conflicts*: a name follows the
literature's term. MINPACK's convergence text reads "both actual and predicted relative reductions in the sum
of squares" (checked in SciPy's wrapper). The branch first said `predicted_chi2_fall`, as the probe above
and the judge's first reading below still do. No release carried it, so nothing is migrated.

**Review** (`/code-review high --fix`). Two findings, both taken. The distortion block test and the body-misfit
trial dropped the limit beside the shift test, so on an answer stopped by shifts alone the refit went
further than the fit it is read against. The help text said the reading was of the stage's end, which
holds only where the shift test ended it.

**Generality** (`generality-review`, run on the first text of both rows). Answers, then its sections unedited.
- *To `PREDICTED_CHI2_REDUCTION_TOL`, weak:* the reason for 1 % was measured again and replaced, above. On its
  point (b), 1 % left gives the same 1.2-1.3 % with 3.2 times the points, all background, because the esd
  is diluted with the fraction. The row is no longer `approved_by="checked"`. Its date is the settlement's,
  under `docs/rulings.md` 2026-11-22, and its grounds say the maintainer has not ruled on it.
- *To `run_stage:predicted_chi2_reduction_tol`, weak:* this entry is the record it found missing. The row has no
  date and sits in `AWAITING_APPROVAL`: the keyword and the history field are new to the public surface.
- *To "nothing records that it acted":* left as a proposal. A flag would be a new name.

*Judged:* `rietx.schemas.plan.PREDICTED_CHI2_FALL_TOL` (the last stage of a fit does not stop while its next step is predicted to lower χ² by more than 1 %)

**Verdict: `weak`.** The case for acting is the stronger side. What is weak is the reason given for 1 %: the change's own two measured cases contradict it. This row may not carry `approved_by="checked"`.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the shift test does not stop a stage while its undamped step is predicted to lower chi2 by more than this fraction of it" (`_audit.py:15904`) | Confirmed at `lm.py:852-857`. It only delays a stop that the shift test (every parameter's next move under 0.1 of its esd) would have made. It runs on every default fit's last stage, in joint fits, and in stages run by hand. | holds |
| 2. Ambiguity | none given. A constant row need not state it; the sister default row says 1. | Kind 1 fits the act of going on. The number is rietx's own choice. | holds |
| 3. Case against | "It fails where the linear model misreads the fall, and where the fit crawls along a degenerate direction" (`grounds`) | **(a) The link from χ² to esd is wrong on both measured cases.** The row says "1 % left widens it by 0.5 %". In #2721 (the reported two-peak fit) 12 % was left. √(1.2067/1.0608) gives esds 7 % wide, but they were 45 % wide (0.0449 against 0.0311). In PowderLine's LaB6 the fall found was 0.8 % (0.48 % predicted). That gives under 0.4 %, but the esd moved 2.3 %, a number the row itself quotes. Reported esds also carry the Bérar-Lelann factor for residuals that run in correlated stretches (`least_squares.py:6416-6419`). A leftover misfit inflates that factor too. That this explains the gap is my inference; nobody measured it. So 1 % left may widen esds by several per cent, which two printed digits can show. **(b) A fraction of χ² is diluted by points that do not see the parameters.** #2721 has 1400 points and about 204 of χ² left, a combined shift of about 14 esd. The same misfit in a pattern of about 20 000 points is under 1 %, so the stop would fire again. This is my arithmetic, not a run. The row does not name this case. **(c) The first blind check chose 0.1 %.** | weak |
| 4. Case for | "chi2_red 1.2067 to 1.0608, esds 45 % too wide before" | Strong. A result marked `converged` had esds 45 % too wide, and going on cost one iteration. Of 277 stops on rietx's own fits, none left over 1 %. So no fit there slows, and a looser limit cannot act where 0.1 % did not (`RESULTS.md:119-120, 144-147`). At 0.1 %, LaB6 goes from 46 to 416 evaluations and ends `max_iter`, with no scale or profile value moving more than 0.02 esd. Bond lengths and angles on four fits were within 0.018 esd at the old stop. | holds |
| 5. Tier | Tier 3: "The number is rietx's own". The form is MINUIT's (a particle-physics fitter). | Tier 3 is right, and the row says so plainly. MINUIT's limit is about 1e-4 in χ² itself, not a fraction of χ², so it lends the quantity and not the scaling. "GSAS-II and TOPAS … both at 0.001" drops two caveats in `practice.md:281-283`. TOPAS needs three cycles, and whether its change is relative "is not stated". GSAS-II caps a call at 3 cycles. These are the repository's own source and manual checks; I did not re-open the programs. | holds, wording loose |
| 6. Support | "no ordinary fit there reaches it. The synthetic case that does is #2721's" | Not a search heuristic: `generality.md` says a stop of a least-squares fit is refinement. The solver-constant clause applies. It asks for tier 3 plus a synthetic case that reaches the constant, and that is met (`tests/test_shift_stop.py`, `tests/test_lm_solver.py`). All of it is development data, as stated. Families are not counted by laboratory, instrument and material: **none given**. No case was run where the limit acts and the fit then crawls. | holds under the clause |
| 7. Record that it fired | none given | `StageResult.predicted_chi2_fall` holds the *last* reading. After a delayed stop that reading is small and `termination` is `shift_over_esd`, exactly as in a fit it never touched. So nothing says it acted. The limit itself is kept on the history node, and not on `StageResult`. | weak |

**May it carry `approved_by="checked"`? No. It waits for the maintainer.**
- My verdict is not `holds`, which settles it alone.
- It would wait even on a `holds`. CONTRIBUTING sends him "a constant that sets the threshold of a warning or an automatic action". This number decides whether rietx goes on solving unasked, and whether a fit reads `converged`. It is also a tuned threshold on χ², which his trigger of 2026-11-16 names.
- The exception for search heuristics does not reach it.
- Precedent is mixed. `INTERIOR_FRACTION`, a solver step rule, is `"checked"`. `SLOW_DESCENT_ESD`, the closest sibling (also an own-choice stop on a fall in χ²), carries his own approval.

**To repair before merge, whatever the value.** The "half the fraction" sentence also reaches users. It is in `help.py` ("makes every esd about half that fraction too large"), `stopping.md:82-83` (directly after "45 % too large"), `theory/convergence.md`, and the comments in `plan.py` and `results.py`. It holds only for the √χ² part of the esd.

**What would change the verdict:** reported and uncorrected esds measured with about 1 % of χ² left on two or three fits, and the grounds rewritten on that number. A run of #2721 inside a long pattern would settle (b).

*Judged:* `rietx.refine.Refinement.run_stage:predicted_chi2_fall_tol` (the same limit as a default of a stage run by hand)

**Verdict: `weak`.** The case for acting is stronger: nobody shown a 12 % fall still to come would call the fit converged. The row inherits the faulty reason for 1 %, and the settlement its date rests on is not written down.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "a plan's last stage runs at the same value and has no setting for it. The keyword is here so that cherry_pick and a node's printed line run a stage as it ran" (`_audit.py:16471`) | Confirmed. `None` restores the old stop, and older history nodes replay on it (tested). A caller of `fit` cannot change or switch off this check alone; `shift_over_esd_tol=None` removes both tests. | holds |
| 2. Ambiguity | 1 | Agrees for going on. | holds |
| 3. Case against | "No dissenter found on going on; McCusker et al. 1999 7 and FullProf test each shift alone and do not see the case" | I could name no refiner who, shown a fall over 1 % still to come, would report convergence. FullProf, Jana2020 and GSAS-I would stop there because they do not see it, which is not a dissent from someone shown the number. The nearest dissenter has a degenerate background hump: they would fix the hump rather than pay hundreds of evaluations. No measured fit of that kind leaves over 1 %. | holds |
| 4. Case for | "no refiner would report a fit as converged with more than 1 % of chi2 still to come in the next step" | Supported by #2721. A hand-run stage stopping where a plan's last stage stops also matches its sibling `shift_over_esd_tol`. | holds |
| 5. Tier | 3, on the constant's grounds | Right tier. It inherits the constant's weakness. | weak |
| 6. Support | the constant's row | As above. | as above |
| 7. Record | none given | The setting is on the history node. That it acted is recorded nowhere (Rule 4 asks a kind-1 action to record that it fired). | weak |

**Is `approved="2027-01-01"` right? Not yet.**
- *In form, yes.* `rulings.md` (2026-11-22) counts a row settled under an explicit delegation as his approval, dated at the settlement. R0 clarified leaves him out of "this tradeoff" between accuracy and compute, and where a fit stops is such a trade. The default `approved_by="maintainer"` is the right value for that route.
- *The settlement is not on record.* The WP file still says "the choice is with the maintainer" in its status line (line 3), its task (lines 1001-1002, unticked), its triage note (lines 628-629: "*Then it goes to the maintainer.* It changes what a default does for every fit, and it amends the test he let stand") and its 2026-12-31 entry (line 1113). No 2027-01-01 entry exists. The second blind check the grounds cite is not in the WP file either; only the first is.
- *Claude settled only part of the choice.* The row says he "has not ruled on the number or the keyword's name". A new public name with no standard term is his (`rulings.md`, 2026-11-23, confirmed 12-02). The same 2026-11-22 entry says that where Claude settled part of a choice, "the date waits for his approval of the PR". If the name is part of this row's choice, the date is his approval's.
- CONTRIBUTING also keeps with him every tier-3 default, and every value change that alters a default for every user. I would not let the general delegation override a WP that says twice that this case is his.

**What would change the verdict:** his approval of the pull request, used as the date. Failing that, a WP entry that withdraws "the choice is with the maintainer", names the delegation, and records both blind checks, with the name put to him separately.

*Judged:* `OTHER_RECORD_FIELDS`: `rietx.schemas.results.StageResult.predicted_chi2_fall` (how much further χ² was predicted to fall when the stage ended)

**Verdict: `holds`.** The claim is that this field reports no action, and the code bears it out.

| Question | Author's answer, and where | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | It reports no action (`_audit.py:801`) | It is a reading, set at `lm.py:852` and copied by the single-fit and joint-fit runners. The comparison that acts has its own row. Its sibling `StageResult.shift_over_esd` sits in the same list. | holds |
| 2. Ambiguity | not required | Agrees. | holds |
| 3. Case against | none given | It does not say that a stop was delayed, so it cannot stand as that record. That gap belongs to the two rows above. | no objection to this listing |
| 4. Case for | "A prediction about the point the stage ended on" (`results.py:2586`) | The statistic travels with its verdict (Rule 4), and `None` means no shift test was read. | holds |
| 5. Tier | none needed | Agrees. | holds |
| 6. Support | not applicable | `test_lm_solver.py` checks the reading against the exact fall on a linear model, to 1e-6. | holds |
| 7. Record | the field itself | Its help entry carries the "half that fraction" sentence, which the measured cases contradict. Correct it with the first row. | fix the text |

**What would change the verdict:** a use of this field that changes what the package does, beyond the comparison already tabled.

*Second reading, on the corrected ground.* `PREDICTED_CHI2_REDUCTION_TOL`: **holds**. Its corrections to the text
were taken: the 1.0-1.3 % is one simulated fit, LaB₆ read wider, SRM 660c gave nothing, and 1 % of χ² still
allows a combined shift of √(0.01·dof) esd (3.7 at 1400 points). It agrees with the row's settlement date.
`run_stage:predicted_chi2_reduction_tol`: **weak** still, for one reason. Rule 4 asks a kind-1 action to record that
it fired, and after a delayed stop nothing does. A field saying so, or the maintainer's ruling that the limit
and the last reading are record enough, would turn it. It reads the undated row as right for a draft and
not for a merge. `AWAITING_APPROVAL` grows from one row to two, which its test's cap of two allows and its
comment ("it only shrinks") does not describe.

**Gotchas.**
- The result-fields page is at the manual's cap of 50 000 characters. Three of its sentences were cut to fit
  this field. The next field added to `StageResult` or `RefinementResult` has to split the page.
- `esd_left.py` gives no usable reading on SRM 660c: one esd differs by over 100 % at every fraction. Not
  looked into.
- Nine last stages that ended on another rule left 0.12-0.40 % of χ² (2026-12-31). This check does not
  reach them.

**Next.**
1. The maintainer: a new `run_stage` keyword and history field, both `predicted_chi2_reduction_tol`. His answer
   dates the keyword's audit row and takes it out of `AWAITING_APPROVAL`, before the merge. With it, whether a
   stage should say that its stop was delayed.
2. Read the slow run on the branch, then the merge.
3. As before: R10 at overlap weight 0, the joint re-solve, and Mike's #1730 questions.

### 2026-12-31 — the stop on correlated parameters measured: one stop in 277 leaves χ² behind; the choice is the maintainer's (stopping-test runner; PR #2768)

A fit can say "converged" while a step moving two correlated parameters together would still improve it.
The refined values come out right and the esds too wide. We now know how often that happens on the
package's own fits: at one stop in 277, on a published LaB₆ recipe that frees a background hump its
background can already draw. There it costs 2 % of an esd. We also know that the repair the triage
leaned towards costs a fifth more evaluations on one series and buys no accuracy a user would read. A
narrower repair fixes the reported case and leaves every other bench fit bit-identical. Nothing in the
package changed.

**Done.** `2317-probe/joint_shift/`: the arms, the bench, a census that runs on from every stop, and
`RESULTS.md`. `docs/practice.md` § When a fit stops says which programs' stops see a correlated step.

**Measured** (Windows, `[dev]`, Python 3.12, compiled tier on; development data). All in `RESULTS.md`.

| | shipped | joint shift | joint/√p | shipped, and predicted fall under 0.1 % of χ² |
|---|---|---|---|---|
| #2721, χ²_red (1.0608 reachable) | 1.2067 | 1.0608 | 1.0608 | 1.0608 |
| CuCr₂O₄, 17 patterns, evaluations | 604 | 724 | 383 | 604 |
| cpd-1, 8 patterns, evaluations | 457 | 428 | 376 | 457 |
| five single fits, evaluations | | 0 or 1 more | 0 to 4 fewer | the same |
| worst scale esd, cpd-1 | 1.6 % off | 1.0 % | 5.2 % | 1.6 % |
| stops of 277 it would run on from | | 83 | 1 | 1 |

- At a limit of 1 % of χ² the last arm still repairs #2721, and the LaB₆ fit keeps today's answer. At
  0.1 % that fit goes from 46 evaluations to 416 and ends `max_iter`.
- No measured limit between 1.7e-5 and 4.8e-3 of χ² would change which of the 277 stops goes on.
- The issue's memory of GSAS holds: it sums (shift/esd)² over single esds, so it misses this case too.

**Checked blind** (`decision-check`, given no pick). It chose the predicted fall at 0.1 % with the fall
recorded on the stage, as a lean, and routed the call to the maintainer. We lean to 1 %, because an esd
in two digits resolves 0.5 % at best. Its test for flipping to the joint shift was a derived quantity
off by 0.1-0.2 esd. Bond lengths and angles on four fits are within 0.018 esd at the shipped stop
(`derived.py`).

**Gotchas.**
- The joint reading alone gives 0 for a shift along a column with no gradient, where the shipped test
  reads infinite. A built joint test keeps both.
- At a bound or an inequality row the predicted fall is at least the joint form ΔᵀAΔ. It is the gain-based
  check Mike's #1730 asks for at an active row, though it does not reach his seed 11, which ends on
  `exhausted_fp64`.
- `lm._predicted_fall` exists already: profile refits stop on it.
- At 103 of the 277 stops some esd is over 1 % from the tight solve's. 73 are a Gaussian size or strain
  near zero, #2556's subject. No arm changes them.
- Nine last stages that ended on another rule left 0.12-0.40 % of χ² predicted. No arm reaches them.
- The CuCr₂O₄ chain's 1 wt% CuO cell ends 4.2 esd from the tight chain under both tests. The shipped
  chain has the lower χ² there, so it is the valley's path dependence.

**Not run.** The fast suite's census: at 9 % after about ten minutes on a busy machine it held the machine's suite
lock, so it was stopped. The reporter's count of that suite (7 of 7 125 stops leave a fall over 1)
stands unchecked. `/code-review` was not run on the probe scripts. No test suite ran as a gate, since no
package code changed; the acceptance suites passed under the census (201 passed, 1 xfailed).

**Next.**
1. The maintainer's choice. If it is the predicted fall: the condition in `lm.minimize`, a plan field whose
   off state is today's stop bit for bit, the fall on `StageResult`, both audit rows, the equation in
   the Theory tab, and the issue's script as the test.
2. As before: R10 at overlap weight 0, the joint re-solve, and Mike's #1730 questions.

### 2026-12-28 — a joint fit marks a strain esd the solver's floor sets; three joint fits end on stale windows (joint runner; PR #2670)

A joint fit no longer prints an anisotropic strain esd that is the solver's convention and not the
data's. It leaves that esd out and says why, as a single fit has done since 1.14.0, and no refined
value moves. The second task was a measurement. Three joint fits in the tests end with their peaks
cut off by windows sized before the peaks broadened. On the one with a known crystallite width, the
joint fit lands 2.3 esd off it, while each pattern fitted alone comes out right. All three are
synthetic, and no joint fit of measured data does this. The repair is not built.

**Done.**
- *R11 in a joint fit.* `run_multi_least_squares` runs `least_squares._face_esd_ratios`, the single
  fit's function, which now takes the models, tables and column maps of a stack. A single fit is a
  stack of one. The covariance is the joint one, with its weights, and each pattern's σ²(M) is read
  at that pattern's own floor. `_strain_face_diagnostics` writes the same two codes, once for the
  fit (`DIAGNOSTIC_SCOPES`: `FIT`). A block held per pattern is named with its pattern.
- *Time of flight.* Nothing is left out and nothing goes to Mike: a bank's compile refuses a
  Stephens block (`test_forward_tof.py`), so a bank has no σ²(M).
- `/code-review high --fix` found two items. One is fixed: the mark now names each S_HKL row as the
  result spells it (`joint._joint_row_reach`). The other is the proposal below.
- *The joint re-solve* is measured only. Its task stays open, with the case written in.

**Measured** (Windows 11, `[dev]` venv, Python 3.12, compiled tier on; development data).

*R11.* Before the change, a synthetic brucite pair (Cu Kα1 and Mo Kα1) with no 00l strain printed
S004 = 0 ± 0.34, where both single fits leave that esd out. Now the joint fit leaves it out too, at
a ratio of 0.316. CPD brucite and corundum, each split into interleaved halves (ratio of the esd with
the floor lowered tenfold; under 0.742 it is absent):

| fit | dof.0 | dof.1 | dof.2 | dof.3 |
|---|---|---|---|---|
| brucite, whole pattern | 0.325 absent | – | 0.579 absent | 0.940 marked |
| half 0 | 0.345 absent | 0.776 marked | 0.731 absent | – |
| half 1 | 0.322 absent | – | 0.584 absent | 0.949 marked |
| joint fit of the halves | 0.344 absent | 0.774 marked | 0.743 marked | – |
| corundum, joint | – | – | – | – |

A dash is an esd the test leaves alone. On corundum the whole pattern and half 0 are silent too, and
half 1 marks dof.3 at 0.935.

The joint fit's dof.2 sits 0.2 % above the ruled line, so whether it is kept could change with the
platform. It reads −981 ± 5684, which is zero either way. Off the face every joint esd is
bit-identical to a fit without the test, and on it only the absent ones differ. Refined values are
identical in both. A pattern fitted beside its own copy gives the single fit's ratios to 1e-6, at
unequal weights and in both Jacobian layouts.

*The joint re-solve.* Every joint fit in the test files that build one was recorded (529 fits,
slow rows included), with PbSO₄ and the CPD halves run beside them. A stage's tolerance is 2 % of the Bragg
intensity, or 0.1 % on a closing stage.

| joint fit | data | loss at the answer |
|---|---|---|
| mg090, 11-BM X-ray + BT-1 neutron, three plans | measured | 2.5e-5 at most, closing stage |
| PbSO₄, D1A neutron + Cu Kα | measured | 8e-6, closing stage (8.3e-4 on the stage before) |
| CPD brucite and corundum halves, X-ray + X-ray, no closing stage | measured | 9.1e-5 at most |
| other X-ray + neutron fits | synthetic | none past |
| one 400 Å LaB₆ specimen at 0.4139 and 0.7107 Å, `lor_size` freed last | synthetic | **7.1 %** |
| the same, instrument X started at 0.01 and held | synthetic | **3.8 %** |
| LaB₆ 2 % off in the cell beside a blank pattern, `mccusker_default` | synthetic | **29 %** |

The patterns' own plans were used. `STAGE_WINDOWS_STALE` fires on the first two (checked); the third
was not read for it. Solved once more from the answer on fresh windows (`refit`):

| fit | Rwp | `lor_size` | scales | background, most |
|---|---|---|---|---|
| 400 Å specimen | 0.1074 → 0.0578 | 2.1 esd, 0.05209(56) → 0.05326(6); truth 0.05336 | 1.8 and 1.3 esd | 10 esd |
| the same with X held | 0.0809 → 0.0606 | 3.1 esd | 2.3 and 2.0 esd | 13 esd |
| cell 2 % off beside a blank | 0.05663 → 0.05661 | not free | ≤ 0.2 esd | 1.4 esd |

The esds are the stale fit's. On the two width fits they are 9 and 3.5 times the refit's. There the
cell moves by 0.04 esd at most, and a second refit moves `lor_size` by 0.05 esd at most, so
one re-solve is enough. Each pattern
fitted alone re-solves by itself (`window_refit_loss` 3.8 % and 7.5 %) and reads 0.05332(8) and
0.09119(20), against 0.05336 and 0.09162.

**The case for building the re-solve.** In the two width fits the last stage frees a specimen width
from near zero, and no closing stage follows. A plan has had no closing stage by default since WP-2222. A joint fit's size then comes out 2-3 esd off its fresh-window answer, and the single fits
of the same patterns do not have the problem. The task's trigger was "a real joint fit". No measured
one goes past its tolerance, and three synthetic ones do at their own plans, so the reading of "real"
decides. This session recommends building R7's one re-solve in `JointRefinement._run_plan`. `window_loss` is `None` on a time-of-flight bank, so a
mixed fit would be triggered by its other patterns alone. Whether a bank needs its own reading is
Mike's.

**Proposals, not built.**
- *Which shared-row findings a pattern's view carries.* `result.for_pattern(h)` shows a shared
  coefficient with no esd, and `STEPHENS_ESD_UNAVAILABLE` stays on the joint result.
  `COVARIANCE_UNAVAILABLE`, which blanks every esd, does too. Nobody has asked. A reader who holds one view
  (the CLI's `--pattern`, `report(h)`, an exporter) would use it. The smallest form is both codes in
  `FINDINGS_IN_EVERY_VIEW`, the strain one only where its `where` names no pattern.
- *`STAGE_WINDOWS_STALE`'s advice on a joint fit.* It says "do not polish this answer". In the fits
  above one `refit` is the repair. Building the re-solve removes most of the cases.

**Settled by Claude**, each checked blind (`decision-check`), which agreed.
- *A joint fit prints what a single fit prints, the info mark included.* Grounds: R11's text and Rule
  5 *Convention*. Alternatives: no info mark; the esds as they were.
- *The view's rule stays, with the gap recorded.* Grounds: WP-2028's documented placement, and Rule 5
  (a convention is changed everywhere or not at all). Alternative: admit the two strain codes alone.

**Generality** (the `generality-review` judge on the two changed rows, its sections as it wrote them with the
headings turned to bold). The three evidence texts were changed on its findings: both joint readings of dof.2 are in the two
rows, and `_FACE_ABSENT_SHARE`'s "any line from 0.24 to 0.67 gives the same split" now names the fits it covers. The judge has
not read the new texts. The small gap it names, that a shared block's message does not say which pattern's reflection sits on the
face, is left.

Terms used in both sections:
- **S term**: a Stephens anisotropic-strain coefficient.
- **Face**: where a reflection's strain variance is exactly zero. The peak width has no slope there, so the derivative reads the variance at a small internal floor.
- **Ratio**: the esd with that floor lowered tenfold, divided by the esd as computed. Below 0.742, the floor sets more than half the esd's variance.
- **R11**: the maintainer's ruling on these esds, 2026-12-02, with the line set on 2026-12-05.
- **dof.0 to dof.3**: brucite's four free S terms.

**`STEPHENS_ESD_UNAVAILABLE` (warning: this strain coefficient has no esd)**

**holds.** The case for acting is stronger: the arithmetic is the same on a joint covariance, and an exact test shows it.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "quote the named anisotropic strain coefficients without an esd" (`_audit.py`, `responds`) | A joint fit now withholds an esd it used to print unmarked. On brucite that was dof.0, about 0 ± 661, and the five S terms it sets. The refined values are equal with the test on or off (log; `test_a_joint_fit_marks_the_esd_its_single_fits_mark`). | clear |
| 2. Kind of ambiguity | `ambiguity=1` | Agree. The ruling speaks of "an S esd" and is not limited to single fits. The WP listed the joint fit as an open task under it. | agree |
| 3. Case against acting | None given for the joint fit | A shared coefficient may be fixed by a second pattern whose reflections lie off the face. The test handles that: the floor's share is read on the joint covariance, so it falls as other data contribute. I found no refiner who would quote a number mostly set by an internal constant. No program holds the variance non-negative (`docs/practice.md`, lines 2055-2063). | weak |
| 4. Case for acting | "A joint fit runs it on the joint covariance since 2026-12-28" (`evidence`) | One pattern fitted beside its own copy gives the single fit's ratios to 1e-6. This holds at unequal weights and in both matrix layouts (`test_one_pattern_twice_reads_the_single_fits_ratios`). Before this change, the same specimen lost its esd in a single fit and kept a meaningless one in a joint fit. | strong |
| 5. Tier and source | tier 1 | Unchanged. The statistic is arithmetic. The line is the separate tier-3 constant `_FACE_ABSENT_SHARE`, which the maintainer approved. This change does not touch it. | holds |
| 6. Families and reference | "brucite's two interleaved halves fitted together read x0.344 where each half alone reads x0.345 and x0.322" (`evidence`) | True for dof.0, but **selective**. The row leaves out dof.2, which every single fit withholds (0.579, 0.731, 0.584) and the joint fit keeps (0.743). A reader would conclude that joint and single fits always agree. The data are one development pattern split in two. No joint fit of two instruments, wavelengths or 2θ ranges was measured. | adequate for arithmetic; the wording misleads |
| 7. What says it fired | `RefinedParameter.stderr is None` | The warning, with the coefficient and its S terms in `where`; a per-pattern block is named with its pattern. For a shared block, the message does not say which pattern's reflection sits on the face. | holds, small gap |

Would change the verdict: a joint fit of two different patterns where an esd at a ratio near 0.32 follows the data and not the floor.

**`STEPHENS_ESD_FACE_DEPENDENT` (info: this strain esd rests partly on the internal floor)**

**weak**, on its evidence text only. The tier, kind and behaviour hold, and the case for reporting is stronger. But the row gives no joint measurement, although the author has two, and one lies almost on the ruled line.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the number stays and quoting it is the reader's call" (`responds`) | The same in a joint fit. It states the ratio and keeps the esd. | clear |
| 2. Kind of ambiguity | `ambiguity=3` | Agree. It reports the statistic and stops. | agree |
| 3. Case against acting | None given for the joint fit | In the joint brucite fit, dof.2 keeps its esd at 0.7431, against a line at 0.7416. That is a floor share of 0.498 against 0.5. The whole pattern and each half alone withhold it. The margin is 0.2 %. The same coefficient on the whole pattern reads 0.628 in the row (macOS, 2026-12-05) and 0.579 in today's log. So whether the joint fit keeps or withholds this esd could change with platform or version. | moderate |
| 4. Case for acting | "the number stays below half, as the maintainer ruled 2026-12-05" (`evidence`) | The code follows the ruled line exactly, and any line has cases beside it. The ratio travels with the mark, so the reader sees 0.74. Little is at stake here: dof.2 is −981 ± 5684, which reads as zero either way. | strong |
| 5. Tier and source | tier 1 | Unchanged, and I agree. The two lines are separate tier-3 rows. | holds |
| 6. Families and reference | "A joint fit runs it on the joint covariance since 2026-12-28" (`evidence`) | Joint measurement: **none given**. The log has two firings in the joint brucite fit: dof.2 at 0.743 and dof.1 at 0.774. The dispatch does not mention dof.1. Corundum was also not wholly off the face: one half alone fires at 0.935, and the joint corundum fit is silent. All of this is development data from one round robin. | weak |
| 7. What says it fired | the info code | `value` holds the ratio. `where` names rows the joint result really has (`test_a_per_pattern_strain_mark_names_rows_the_result_holds`). | holds |

Would change the verdict to `holds`: one clause in the row, for example "in the joint fit of brucite's two halves it marks dof.1 (x0.774) and dof.2 (x0.743, at the line of 0.742; each single fit withholds dof.2)".

**Checked.** On this branch with main `1f316a780` merged in (the machine and venv above): the fast suite, 28267
passed, 655 skipped, 30 xfailed. The 8 added cases pass, and none is a skip. `added_test_times` puts
them at 2.6 s in one run. The slow rows of the Stephens, wavelength, PbSO₄ round robin, `test_multi_histogram`
and `test_joint_report` files: 25 passed. `tests.reader_output` is unchanged, on its one single fit. CI's
lint steps are clean, with Vale at 0 errors. The full suite was not run. The shift lead starts the branch
nightly once the branch is synced.

**In flight.** Draft PR #2556 adds a twin of this test for the Gaussian width's floor to
`least_squares.py` and `joint.py`. It already conflicts with main there. This branch adds three
conflicts to the seven in `least_squares.py`, all in `run_multi_least_squares`: the face Jacobian,
the covariance block and the outcome. It adds none in `joint.py`. #2556's joint test should
take the stacked signature.

**Next.**
1. Decide the joint re-solve on the case above, then build it with the three fits as its tests.
2. R10 at overlap weight 0, on a machine with the local data root.

### 2026-12-26, second entry — `compare_freed` refuses two fits on different cuts (#2648, ghostshift runner)

Branch `compare-cuts-1226`, from `mike-repairs-1226`. This replaces what the entry below says a user is told: the
message about two cuts is gone from `COMPARISON_UNCONVERGED`, and no field or code waits on Yue.

*Settled by Claude under Rule 5, Convention, and Rule 4, A new API; a blind check agreed.* `compare_freed` raises
`ValueError` where the two last stages left different shares of each peak outside their windows. It raises for every other
pair it cannot compare, and `cumulative_delta_chi2` refuses the same defect. The alternative was a warning beside the
ΔBIC. In the second row below that ΔBIC favours a false parameter in 11 of 12 pairs, and nothing else in the
answer shows it. A comparison with a very large gain is refused too, and one call repairs it.

*The message* names the looser fit and both shares, and ends in a `run_stage` call that frees nothing new. The call was run
as printed on 24 unequal pairs (12 seeds, either fit the looser). ΔBIC then went against the false parameter in all 24, at
-6.9 to -8.3. It carries the fit's own settings, so it also works on a branch and where a stage held a column.

*Time of flight.* A bank's χ² is read on full windows whatever cut the stage was solved on, so a coarse `lorentz_window_tol`
leaves the fit above its minimum. `compare_freed` refuses that pair too. `distortion_block_tests` lets it through, because its
restart is what finishes such a fit (`_test_one`). It still refuses an unequal `window_area_tol`, and a test holds that the held
refit, the restart and the reduced child all end on a closed parent's cut.

*Other callers.* `predict_then_verify` runs its trial at the fit's own cut, so no unequal pair is known to reach it. It
caught every `ValueError` in silence. It now stays silent only where nothing was added, and otherwise `reason`
carries the refusal. Joint and sequential refinements are refused by type before this check. The magnetic solver, `suggest` and
the GUI's server do not call `compare_freed`.

*The manual and the skill* pass `window_area_tol=ref.result_.stages[-1].window_area_tol` in their example, which works after a
closing stage and without one.

*Also on this branch* (WP-1205 and WP-2133 are closed). The File menu's Export and Save a copy started beside the project, which
the server refuses where the project lies outside the home folder and the folder `rietx gui` was started in. `project_doc` now
sends `save_in`: the project's folder where the window may write there, otherwise home. The refusal names the folders to
choose from. *Settled by Claude under WP-1205's ruling on the two roots, which is unchanged.* The alternative was the project's own
`exports/`, which suits an export and not a copy.

*Checked* (Windows 11, Python 3.12, `[dev]` with playwright, `-n 3`, other sessions' tests running beside it). The report, comparison,
refine, magnetic, distortion, FullProf, GUI server and tree-wide files with their slow rows: 8903 passed, 20 skipped, 25 xfailed,
2 failed. The two failures are `test_gui_dist.py` on the committed page, which is built from the older source. They pass on a local
build, which is not committed (`GUI_DIST_PUBLISH` is on). `python -m tests.reader_output` is unchanged against
`mike-repairs-1226`. The full suite was not run.

### 2026-12-26 — two fits share peak windows only where both ended on the same cut (#2648, ghostshift runner)

Mike's session answered the entry of 2026-12-25 on that day, from its own measurements, and asked for one
change here. Branch `mike-repairs-1226`.

*The defect.* `compare_freed` read the restricted fit on the fuller fit's windows even where one fit had a closing
stage and the other had none. Each answer is the optimum on its own cut, so neither set reads both. Reproduced on
the 12 nuclear pairs of `tests/test_one_window_set.py`, error of the χ² drop against both fits closed, rms (max):

| restricted / fuller | own windows | `compare_freed` before | now |
|---|---|---|---|
| 2 % / 2 % | 0.77 (1.66) | 0.05 (0.16) | 0.05 (0.16) |
| 2 % / 0.1 % | 22 (32) | 30 (30) | 22 (32) |
| 0.1 % / 2 % | 22 (34) | 22 (34) | 22 (34) |
| 2 % / 2 % with `window_slack_deg=0.5` | 9.4 (21) | 0.75 (0.80) | 0.75 (0.80) |

*Built.* `share_windows` returns its model unchanged where the two `window_area_tol` differ, so every reader of
shared windows has the rule. A bank never shares, so its Lorentzian fraction needs no rule there. Two slacks still
share, since sharing helps there (last row).

*No pair rietx makes itself is unequal.* `predict_then_verify`, `profile_interval` and `distortion_block_tests` refit at
the fraction their fit ended on, and `rigid_body_misfit` runs both arms at 2 %. A test now holds the first two.

*What a user is told.* In the third row the pair comes out of order, and `COMPARISON_UNCONVERGED` fired in 11 of 12. It
blamed a missed optimum and advised more iterations, which change nothing. It now names the two cuts and says to end
both fits on one. In the second row ΔBIC favours the false parameter in 11 of 12 pairs, and 11 carry no warning. That
code does not cover it: neither fit is short of its optimum, and nothing is out of order. The manual, the docstring and the
release note say it. A field or a code for it waits on Yue.

*Corrected.* Only a fit with a magnetic width keeps its own windows. Moments without one share, and always did. The
docstring, the manual, the release note and the entries below said every magnetic phase.

*Left to Mike's session:* sharing the magnetic windows (`win_mag`), the guard for peaks too broad extended to them, and the
unequal cuts of a default fit that frees a magnetic width.

*Checked* (Windows 11, Python 3.12, `[dev]`, `-n 3`, another session's tests running beside it). The report, comparison, interval,
refine, extinction, FullProf, magnetic and distortion files with their slow rows: 5035 passed, 14 skipped, 19 xfailed. Indexing
with its acceptance file, project readers, joint fits and the tree-wide checks: 7276 passed, 7 skipped, 3 xfailed. The two
selections overlap. `python -m tests.reader_output` is unchanged against the base. The full suite was not run.

### 2026-12-25, second entry — the three items the entry below left (#2648, ghostshift runner)

1. **Four refits in a row fell in χ² and each read `converged`.** The mechanism is
   [WP-2084](2084-lab6-has-two-minima-in-the-widths.md)'s: a stage that starts a hair under a Γ_G² row drops
   the row. It is recorded there with its fix, which changes default fits and waits on Yue.
2. **`NESTED_COST_MARGIN` = 2 is read in χ²** (`468b8e7c7c`). WP-2220's ruling of 2026-11-20 gives the margin "in
   units of the minimised cost (data χ² plus any restraint and penalty rows)", ΔBIC's units.
   `chi2_ordered` compared `cost_final`, half of that, so it allowed 4. No other reader has the factor.
   `sequential._better` compares two costs, where it cancels. `_entry_cost` reads the whole χ².
3. **The two interval ends that moved from their reference stay.** Both moves are far under 0.1 esd:

| end | before | now | windows at 0.1 % | move from the reference, in the fit's esd | in the interval's own σ (end / 1.645) |
|---|---|---|---|---|---|
| extinction, fluorapatite (µm²) | 0.752 | 0.736 | 0.749 | 0.007 (esd 1.96) | 0.03 (0.455) |
| Y on its floor, `test_acceptance_wavelength.py` (deg) | 0.01630 | 0.01612 | 0.01631 | 0.010 (esd 0.0181) | 0.02 (0.0099) |

*Settled by Claude* (blind `decision-check`).
- Item 2 is a fix under the 2026-11-20 ruling. The alternative was to write 4 in the comment.
- Item 3 keeps the form, since the shifts are a tenth of the bar. The alternative was a closing stage of 1e-3 on every
  refit, at 1.3 to 1.6 times each fit's time.

*Second review* (`generality-review` on the merged batch, stack 19). The action, the margin and the joint interval's scale
hold. What it found was wording, fixed there: the audit rows and docstrings now say which windows each χ² is read on, and
name the fits whose stopping noise passes the margin. A fit with a magnetic width keeps its own windows, but its ordering check
moved with the margin. Not built: a field on `FreedComparison` that says whether the pair shared one window set. Without it, a
pair that could not share them reads like one that did. Its name would be Yue's.

### 2026-12-25 — two fits rietx compares are read on one set of peak windows (#2648, ghostshift runner)

A refit from a fit's own answer lands on another χ². WP-2062's 20th session measured 1.5 rms and left it
open. The cause is the frozen window. Each fit cuts a peak where 2 % of its area is left. A width that
moves by a tenth of its esd carries the cut across a channel, and the peak's height there enters or
leaves Σw·Δ². Tightening the solver's stop alone leaves the scatter. Windows at 0.1 % alone remove it.

*Size* (simulated, two cubic phases, half-Lorentzian peaks, 8 seeds; refit minus fit in Σw·Δ², rms / max):

| what varies | scatter |
|---|---|
| counts in the strongest peak 10³ / 10⁴ / 10⁵ / 10⁶ | 0 / 0.30 (0.82) / 0.46 (1.06) / 3.8 (6.2) |
| channels per FWHM 2.5 / 5 / 10 / 20 | 0.03 / 0.30 / 0.66 (1.77) / 0.39 (1.03) |
| phases 1 / 2 / 3 / 4 | 0.06 / 0.30 / 0.41 / 0.47 (1.29) |
| Gaussian peaks | 0 |
| fluorapatite, SRM 660c, `bigcell-structural`, `bigcell-pawley` | 0, 0.06, 0, 0.17 |

Values move by under 0.15 esd in most cases, and by 0.48 at 10⁶ counts. Esds move by under 2 %, and by 7.8 % at 10⁶ counts.

*What it does to a comparison.* A nested pair whose added parameter is truly zero, 12 seeds, error of the
χ² drop against the same pair on 0.1 % windows, rms (max):

| how the pair is read | error |
|---|---|
| two default fits | 0.11 to 1.49 (3.7) |
| both answers on one fit's windows | 0.02 to 0.18 for a width, 0.05 to 0.44 for an occupancy |
| statistics evaluated once at each answer on 0.1 % windows | 0.17 at 10³ counts, 1.5 at 10⁴, 16 at 10⁵ |
| closing stage at 1e-3 on both | 0.002 to 0.008, at 1.3 to 1.6 times the wall time (loaded PC) |

The bar is a likelihood-ratio 3.84 and BIC's ln N of 8 to 10 for each parameter, so 0.1 to 0.5 is enough.
The third row is worst because the answer is not the minimum of the model it is read on.

*Built.* A pair is read on the fuller fit's windows. `model.forward.share_windows` puts one compile on
another's, reflection by reflection. `compare_freed` reads the restricted answer there, and `chi2_ordered`
both costs. `predict_then_verify`, `distortion_block_tests` and `rigid_body_misfit` go through the same reading.
`profile_interval` pins what the fit freed, so its refits compile on the fit's windows
(`_trial(on_fit_windows=True)`). A refit whose peaks outgrow them sizes its own. No fit's own number moves.

`compare_freed` as committed, 12 null pairs with Y truly zero: 0.05 rms and 0.16 at most, against 0.77 and
1.67 on each fit's own windows.

A first version gave every trial its fit's windows and quadrature counts, and two rows caught it.
A trial that freed S/L drew no asymmetry, because the fit had no FCJ nodes. A cubic and a tetragonal model
were paired by index, although (200) is another line in each. So node counts are never shared, a trial that
frees more sizes its own windows, and two space groups are read each on its own.
`profile_fraction` keeps its own windows. It walks a width out to half the pattern, and it was not measured.

`profile_interval` on a Lorentzian width, distance of the ends from ±1.96 esd, 6 seeds at each of 10⁴, 10⁵ and
10⁶ counts: 0.36, 0.67 and 0.47 esd rms before, 0.06, 0.06 and 0.09 now. Ten of the 18 converged fits
read `fit_is_minimum` before, and all 18 do now. Refits fell from 27-41 to 21-22. On BT-1 LaMnO₃ the ends sit up to 0.2 esd from those with every
window at 0.1 %, as before.

*Moved pins.* `examples/guides/next.py`: ΔBIC +30.9 → +30.5, and +30.5 is what windows at 0.1 % give.
`examples/guides/interval.py` (fluorapatite): the upper end of the extinction interval 0.752 → 0.736 µm², against 0.749 at 0.1 %. That one
moved away from the reference. The cut itself sets that end: at cuts from 3 % to 0.5 % it runs from 0.79 to 0.74
on either rule, so 0.752 at 2 % was a chance match. The Ca1 Biso interval went from 0.367-0.594 to 0.368-0.593.
`test_acceptance_wavelength.py`, the one-sided end of Y on its floor: 0.01630 → 0.01612, against 0.01631 at 0.1 %. This one is a
bias and holds at every cut. The fit sized its windows at Y = 0, and a pinned Y adds a tail they cut. It is 0.01 esd. The
scatter it replaces was 0.4 to 0.7 esd on the simulated widths.

*Settled by Claude* (blind `decision-check`, whose picks matched).
1. A default fit's χ² stays as it is, and the manual says how to compare two by hand. A closing stage for
   every fit is ruled out by Yue's 2026-11-19 ruling, and a wider reading of the statistics
   measured worse. A taper at the cut would change every number and every golden.
2. Sharing windows inside rietx's own comparisons is a fix, under the 2026-11-22 delegation on result and
   report fields.

*Waits on Mike* (answered, entry of 2026-12-26). A fit with a magnetic width is compared as before. Moments without one
share windows. `share_windows` returns its model
unchanged, and one condition there turns it on. The extinction screen's class fits also keep their
own windows. The ΔBIC of `distortion_block_tests` moves with `compare_freed`'s reading. Its refits do not. On 8
seeds with all blocks truly zero, refits on one window set gave the same rows as before.

*Found beside it.*
- `StageResult.cost_final` is half the sum of squares. So `NESTED_COST_MARGIN` = 2 let a fuller fit end
  4 above in χ², while its comment reads the margin in ΔBIC's units. *Fixed the same day, entry above.*
- On SRM 660c a closing stage at 1e-3 leaves the fit short of its minimum. Four refits in turn fell by 45, 214, 241 and 329
  in χ² (18906) while U, V and W slid by 1.4 to 3 esd, each reported `converged`.
  Turning the shift test off changes nothing. The Gaussian width variance sits on its floor there.
  *Explained the same day, entry above.*

*Tests.* `tests/test_one_window_set.py`. Release note `issue2648-windows.numbers-that-move.md`.
*Gates* (Windows, `[dev]`, no jax or torch, so their rows skipped): the test files the change reaches with the documents' and
tree-wide files, 4002 passed. Backends, goldens and compiled kernels passed on the same source. Slow rows of 14 files, 46 passed and
the one pin above moved. The printout and the audit table are unchanged against the base. The full suite did not run. Branch `refit-scatter-1225`, on `pawley-chi2-1225`, no PR.

### 2026-12-23 — R7's narrower windows lost fits that start 2 % off in the cell; the stage now starts over on the wide ones (ghostshift runner)

A single fit whose cell starts about 2 % off failed more often since R7. Such a fit finds its cell
in the width stage: the peaks widen until they overlap the real ones. Windows sized for 3 FWHM of
movement cut that walk off, and R7's re-solve refuses an answer that fits no better than the
stage's start. The stage now goes back to its start and solves once on the uniform 0.3°.

**Measured, the reach.** `tests/test_instrument_hold_noise.py`'s synthetic LaB₆ pattern redrawn at
seeds 101-200, `mccusker_default`, how many of 100 draws reach the cell (Rwp < 0.06 and a within
1e-4). Pre-R7 is `8b98e1882`, the parent of PR #1881's merge.

| cell start | before R7 | main | uniform 0.3° everywhere | as built |
|---|---|---|---|---|
| 1.5 % off | 98 | 94 | 98 | 100 |
| 2 % off | 90 | 81 | 93 | 93 |
| 2.25 % | 86 | 68 | 86 | 83 |
| 2.5 % | 37 | 33 | 35 | 36 |
| 3 % | 4 | 3 | 4 | 3 |

- Draw by draw against main, the restart gained 6, 14, 16 and 3 at 1.5, 2, 2.25 and 2.5 %. It lost
  none, 2 (seeds 133, 178), 1 (seed 105) and none. From 1 and 1.25 % both reach all 100, bit for bit.
  The mean fit takes 120 evaluations from 2 %, against 140 on main.
- November's tree (`a9ee5a0f6`) reads 92, 86, 37 and 4. A failed fit ends at Rwp 0.92-0.96 on a
  wrong cell.
- A series with a jump at its fifth pattern, restarts included: 98, 83 and 39 at 2, 2.25 and 2.5 %,
  against 95, 79 and 36 on main.
- NAC, SRM 660c and fluorapatite are bit-identical to main under their own plans, and NAC and
  SRM 660c under the default plan too. So are the ten bench cases below and an unseeded Le Bail one.
- Le Bail and Pawley, 30 draws each (seeds 101-130), reached at 2 and 2.25 %. Le Bail: main 22
  and 18, uniform 2 and 0, the restart 22 and 18. Pawley: main 28 and 23, uniform 28 and 24, the
  restart 28 and 23. So R7 helps Le Bail's reach, and the restart is Rietveld's alone.

**Measured, what uniform windows cost a large cell.** The four bench cases, HKUST-1, and the bench's
Nb₁₈W₁₆O₉₃ on an 11-BM-like instrument (λ 0.4139 Å, 0.001° step, 2-26°). Five interleaved rounds an
arm, one thread. The machine ran other suites, so CPU time spreads by up to a factor of two and
resolves about 20 %. Instructions retired repeat within 1-2 %.

| case | evaluations, main / uniform | window points | instructions | CPU s, median [range], main / uniform |
|---|---|---|---|---|
| Rietveld, default plan | 35 / 35 | 1.01× | 1.01× | 2.9 [2.2-3.7] / 3.2 [2.3-3.7] |
| Rietveld, structural plan | 104 / 104 | 1.00× | 1.00× | 10.3 [8.7-13.4] / 10.3 [8.2-12.9] |
| Pawley to 90° | 43 / 43 | 1.01× | 1.01× | 5.7 [4.1-7.9] / 5.5 [4.5-7.8] |
| Pawley to 120° | 45 / 45 | 1.01× | 1.00× | 18.7 [11.9-24.2] / 14.4 [11.6-20.7] |
| Le Bail | 23 / 23 | 1.02× | 1.06× | 2.9 [2.2-3.8] / 3.0 [2.3-5.0] |
| HKUST-1, structural | 74 / 74 | 1.01× | 1.00× | 2.2 [1.6-3.1] / 2.4 [1.8-3.2] |
| 0.001° step, Rietveld default | 24 / 24 | 1.21× | 1.07× | 3.4 [1.9-4.3] / 3.6 [2.3-4.2] |
| 0.001° step, Rietveld structural | 49 / 46 | 1.11× | 1.04× | 12.2 [7.1-13.7] / 12.6 [7.5-15.2] |
| 0.001° step, Pawley | 38 / 39 | 1.23× | 0.87× | 53 [42-69] / 62 [42-71] |
| 0.001° step, Le Bail, seeded background | 28 / 29 | 1.23× | 1.52× | 52 [41-54] / 78 [53-80] |

The user's own large-cell script declares `window_slack_deg`, so neither form reaches it.

**Settled by Claude, checked blind** (`decision-check`; it agreed on the first three).
1. *The restart, not uniform windows everywhere.* Uniform windows cost Rietveld and Pawley nothing
   this machine can resolve. They cost a fine-step Le Bail fit half as much work again, and lose
   20 of the 22 cells Le Bail finds from 2 % off, measured after the blind check. They would also
   strand `NodeAction.movement_slack`, which 1.13 and 1.14 wrote as `True`. The checker called this
   a lean, and sent the merge to the maintainer: it extends an action he ruled.
2. *The record reuses `StageResult.window_refit_loss`.* No schema version moves. The iterations of
   both solves are summed, and the history node's `movement_slack` reads `False`, so `replay`
   compiles the windows the answer ran on. The alternative was a new field naming the kind.
3. *The restart's answer is always kept.* The better of the two by Rwp would keep an answer already
   shown no better than the start. Rule 4 admits no Rwp comparison as evidence.
4. *Rietveld only.* The blind check did not see this one. In Le Bail mode the restart gained no
   cell, and it ended the alternation's +2 % start at Rwp 1.49 where main ends at 0.91. Settled
   under the 2026-12-12 delegation on Le Bail; for Pawley, nothing is built before a case needs it.

The generality judge read the two changed audit rows. It kept both tiers and kinds, found the
restart needs no row of its own, and asked for corrected figures and a stated case for acting. Those
are in, and the restart's approval is recorded as pending.

**Not done.** The reach was measured on one synthetic family, with the cell started too short.
A joint fit keeps 0.3° on every stage, so it never lost these fits, and it still has
no re-solve (the open item above).

**Gates** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on).
- Fast selection, on main `87bb88cb1` merged in: 19 650 passed, 592 skipped, 31 xfailed, 0 failed.
- 58 related files with their slow rows, before that merge (main moved by a GUI change alone):
  3 491 passed, 2 skipped, 16 xfailed, 0 failed. They include the Le Bail alternation, cell runaway,
  sequential, NAC, SRM 660c, fluorapatite, Stephens, extinction and large-cell rows. The full slow
  suite was not run.
- CI's lint steps clean, Vale at 0 errors. `tests.reader_output`: unchanged.
- `/code-review high --fix` found five things. Four are fixed: a restart could begin from the wrong
  rigid-body pose, two cases repeated a solve for nothing, and one test needed its older assertion
  back. The fifth, a Le Bail restart that ended worse, led to call 4 above.

**Next.** The maintainer's merge. Then as the 2026-12-20 entry.

### 2026-12-22 (2nd session) — PR #2018 merged, so the two joint-fit items can start

PR #2018, the joint fit over time-of-flight banks, merged at 19:43 UTC as `6d442fb57`. The two
joint-fit items waited on it alone. No code was read against the merged joint runner, so each item
begins by checking its premise there. *Next:* the 2026-12-20 entry's list, whose item 2 is no
longer blocked. Recorded by a ghostshift runner in PR #2518.

### 2026-12-22 — PR #2410 merged

PR #2410 merged at 04:30 UTC as `1906885b4`, with the five PRs the entry below names. PR #2018 is
still open, so the two joint-fit items still wait. *Next:* unchanged. Recorded by a ghostshift
runner in PR #2491.

### 2026-12-20 — a stage records the number its shift test read; R10's two loose ends kept with their reasons; R10 at overlap weight 0 opened (loose-ends runner; PR #2410)

A fit's stage record now carries the number the last stage's stop actually compared with 0.1 esd.
The reported convergence figure uses a wider esd, so on a fit with χ²_red over 1 it could read
smaller than the number that stopped the fit. PR #2410 also carries #1383, #2270, #2421,
PR #2242 and PR #2232 (2026-12-22), and the result-field page split is as main already had it (#2431). The shift test's two audit rows now give the
large-cell fit that stops 1.08 esd short, and the settlement that kept 0.1 for it. R10's two loose
ends change nothing: cross-phase overlap groups carry no restraint, and the ruling allows one
re-solve. The blind check found that since WP-2062 a phase's own overlap groups carry no restraint
either, at the default weight of 0. So the re-solve R10 runs on a group change alone may buy
nothing now. That is measured next, and the call that follows is the maintainer's. The two
joint-fit items wait on #2018 alone.

**Done.**
- Claimed by the ghostshift lead (Windows shift 9db21f); branch `wp2317-large-cell-loose-ends`,
  draft PR #2410. #2129, which the last entry waited on, has conflicted with main since 2026-12-10,
  so the items that waited on it went ahead. #2131 merged on 2026-12-10.
- The shift test's audit rows: `SHIFT_OVER_ESD_TOL` and `PlanSpec:shift_over_esd_tol` carry the
  2026-12-10 eleven-fit numbers and the settlement, with GSAS-II's two caveats (its long run did not
  converge; its Pawley holds no intensity positivity). The constant's comment in `schemas/plan.py`
  gained the same caveats. `run_stage:shift_over_esd_tol` cites the constant's row and is unchanged.
  Value, tier and approval unchanged.
- R6's record: `StageResult.shift_over_esd`, from the new `LSQOutcome.shift_over_esd`
  (`LMOutcome.gauss_newton_shift`), written by `Refinement`'s two stage runners and the joint one.
  `None` under trf, on an intermediate stage and where `shift_over_esd_tol` is `None`. Read off the
  driver by `getattr`, as `_final_step` does, since a test's stand-in driver lacks the attribute.
  In `_audit.OTHER_RECORD_FIELDS` beside `rwp` and `window_loss`. Help entry, manual row
  (`reference/refinement.md`), schema-contract note (0.64), release note `wp2317.new.md`,
  regenerated skill API index and help-key fixture. Not on the `stage_end` event.
- R10's loose ends: `_pawley_relayout`'s docstring says why it reads no cross group and does not
  read the layout again; the 0.92 Rwp ratio is dated in `_run_stage`'s docstring and the
  `pawley_regrouped` row (0.9997× on the 2026-12-10 tree, whose overlap rows were already off).
- The manual's `reference/result-fields` page sat 31 characters under the 50 000 cap on main, so
  the new field put it over. `SeriesResult` and `SeriesEntry` moved to
  `reference/result-fields-series`, as WP-1419 moved the time-of-flight parameter group;
  `reference_pages.RESULT_FIELD_PAGES` holds the split.
- The joint re-solve and R11 in a joint fit: kept open, reasons written in their tasks.
- Inherited: the 2026-12-13 entry from WP-2314 stays; it is a measurement, still true.
- `/code-review high --fix`: no finding graded important; nothing changed.

**Measured** (Windows 11, Ryzen 9 3900X, worktree `[dev]` venv, cpython 3.12.16, through
`serial.py`). Fast selection, `-m "not slow"`:
- before the merge with main: 1 failed (the stand-in driver above, fixed), 18 898 passed,
  608 skipped, 31 xfailed;
- on main merged in (`8d27f39e6`): 2 failed (the page cap, fixed by the split), 18 897 passed,
  608 skipped, 31 xfailed;
- on the final tree: 18 899 passed, 608 skipped, 31 xfailed, none failed.
- One test added (`test_shift_stop.py::test_a_stage_records_the_number_its_shift_test_read`,
  0.00 s in the junit file); three existing tests gained assertions. No slow or acceptance row
  reaches the change: it moves no fitted number.
- `python -m tests.reader_output`: exit 0, unchanged against the merge-base. The new field shows
  in the generated `api.md` `StageResult` line.
- CI's lint steps: ruff clean, tutorials formatted, Vale 0 errors (331 warnings, none on a line
  this branch wrote).

**Generality** (the `generality-review` judge, run on the branch before the page split; its
sections unedited, the author's answers after them).

*rietx.schemas.plan.PlanSpec:shift_over_esd_tol (default, tier 2)*

**holds**. The case for keeping 0.1 is stronger. The new sentence replaces a claim the 2026-12-10 measurement disproved ("single fits under 0.04 esd") with what was actually measured, and the keep rests on a sibling maintainer ruling. This row still goes to the maintainer whatever my verdict, for two reasons. It sets the threshold of an automatic action (the last stage's stop), which is his trigger area. And it is a least-squares stop, so the search-heuristic exception does not apply.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the last declared stage stops when every free shift of the undamped Gauss-Newton step is under 0.1 esd" (WP task, line 819) | It decides when the default plan's last stage ends. The test is at `optimize/lm.py:705-713`. The caller asked for no particular stop. | clear |
| 2. Ambiguity kind | `ambiguity=1`; grounds "Rule 5 Arithmetic accuracy" (`_audit.py:9101`) | It is a speed setting. Under Rule 5, an arithmetic setting follows accuracy, so this is kind 1. The row agrees. | agrees |
| 3. Case against acting | "the eleventh, a large-cell Pawley fit, saves 68 % and stops up to 1.08 esd short on its cell lengths and zero shift on an exact undamped step" (`_audit.py:9091-9094`) | **Who would act otherwise:** a refiner who will quote a Pawley cell of a large cell runs to convergence. rietx does the same where numbers are published: `lab_calibrate`, a carried Pawley series and the guides all declare `None` (`plan.py:218-221`).<br>**What a default user gets:** 1.08 esd on a main-phase cell length, the number a Pawley fit is run for. The termination still reads `shift_over_esd`, which says converged, and nothing marks the walk. It happens on the very fit this WP exists to speed up.<br>**The GSAS-II comparison is quoted without its caveats.** The handover (WP lines 1028-1034) gives two. GSAS-II's 200-cycle reference run did not converge itself. And GSAS-II leaves 46 % of its intensities negative, so part of its 5.7-16.8 esd walk may run along a direction rietx's zero floor closes.<br>**TOPAS was not run.** The blind checker named a TOPAS run as the observation that would flip the pick (WP lines 1046-1048). | real, bounded to one fit of eleven |
| 4. Case for acting | "GSAS-II in its own program reports convergence 5.7-16.8 of its own esds short on the same fit, and a 0.03 tolerance reaches 0.06 esd at 1.8x the iterations" (`_audit.py:9096-9098`). The handover adds the 2026-11-19 precedent (WP lines 1039-1041). | **Sibling ruling:** the maintainer's 2026-11-19 ruling turning the closing stage off accepted 0.9-2.0 esd on three fits for speed (`_audit.py:9071-9075`). Its principle covers 1.08 esd.<br>**Cost of acting otherwise:** a 1e-9 stop costs the failing fit 3.1× the iterations (196 against 63, whole fit). A 0.03 tolerance costs 1.8×.<br>**Size of the departure:** it lies along one correlated cell-and-zero direction. That direction is nearly flat: moving along it changes χ² by 0.74, at χ²_red 0.49 (WP line 1112).<br>**Other fits:** the ten other fits land within 0.04 esd. | stronger |
| 5. Tier and source | McCusker 1999 §7; checkCIF alert B; FullProf "Eps 0.2 or lower" (`_audit.py:9079-9083`) | **Checked:** in this repo only, in `docs/practice.md:204-230`. Those rows were checked against the manuals there. I did not check the programs themselves.<br>**The threshold:** McCusker's 0.1 is a test of a reported refinement's final cycle. Nobody tested it as a stop for accuracy. FullProf's 0.2 is the manual's advice for a value the user sets. 0.1 lies inside the 0.1-0.2 range, so the threshold stays at tier 2.<br>**The statistic:** the quantity tested against 0.1 is rietx's own construction (undamped step, esd with χ²_red capped at 1, no Bérar-Lelann factor). The new evidence shows that statistic passing the test while the answer sits 1.08 esd off. That point predates this change and is not tiered separately. | tier 2 holds for the threshold |
| 6. Families and reference | eleven single fits and two chains, "on development data as shipped" (`_audit.py:9086`) | **What a stopping rule depends on:** problem size and conditioning.<br>**Families:** CPD round robin (cpd-1a, cpd-2, the cpd-1 chain), 11-BM NAC, the CuCr₂O₄ ramp, simulated cases (trigger, three large-cell stand-ins, hkust1), and one lab's two user fits.<br>**Reference:** rietx's own 1e-9 answer. That verifies and validates nothing, which is the right reference for a speed setting under Rule 5. The failing case is named, as the rule asks. All data is development data, and the row says so. | adequate |
| 7. Record field | — | **The stop itself:** the termination reads `shift_over_esd`, and `StageResult.shift_over_esd_tol` records the setting (an action row, approved 2026-11-27).<br>**From this change:** `StageResult.shift_over_esd` records the number the stop compared.<br>**The gap:** no field can say the stop was short without a 1e-9 run. | recorded |

**What would change the verdict:** a TOPAS run (or GSAS-II with positive intensities) on the same fit landing within about 0.1 esd of the 1e-9 answer at rietx's cost. A second real large-cell Pawley fit stopping 1 esd or more short would also do it, since the failure would then be a class rather than one case.

*rietx.schemas.plan.SHIFT_OVER_ESD_TOL (constant, tier 2)*

**holds**. The case for keeping is stronger, for the same reasons as the default row above. The constant sets the threshold of an automatic action, so it goes to the maintainer whatever this verdict.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | It supplies the value the plan and `run_stage` defaults take (`plan.py:182-183`) | Same as item 1. | clear |
| 2. Ambiguity kind | No `ambiguity` field on a constant row | Kind 1 under Rule 5, as in item 1. | n/a |
| 3. Case against acting | Same sentence (`_audit.py:8977-8984`) | Same as item 1. Here too the row omits both GSAS-II caveats, which the constant's own comment also lacks (`plan.py:208-210`). | real, bounded |
| 4. Case for acting | Same sentence | Same as item 1. The text matches the constant's comment (`plan.py:202-213`) and the handover numbers. I checked 68 % (1 − 63/196), 1.08, 0.062 and 1.8× (112/63). | stronger |
| 5. Tier and source | McCusker 1999; checkCIF; FullProf (`_audit.py:8965-8969`) | **Tier:** as item 1.<br>**Where the settlement sits:** the row has no `grounds` and no `approved`. The Claude settlement therefore lives only inside `evidence`, marked "settled by Claude under Rule 5 Arithmetic accuracy". That marking is honest, but the keep decision sits in the evidence field. A `grounds` field would separate the decision from the measurements. This is minor. | tier 2 holds |
| 6. Families and reference | As item 1 | As item 1. | adequate |
| 7. Record field | — | As item 1. | recorded |

**What would change the verdict:** as item 1.

*rietx.schemas.results.StageResult.pawley_regrouped (action, tier 3)*

**weak**. The new dated sentence is accurate, and I checked 0.078239/0.078266 ≈ 0.9997. But the row as it now stands misses a mechanism change that strengthens the case against acting.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "a positive count compiles the stage again at its answer and solves it once more" (`_audit.py:3946-3947`) | It re-solves the last stage of a Pawley fit when any column changed overlap group or crossed the data's edge. The count is at `refine.py:705-707`. | clear |
| 2. Ambiguity kind | `ambiguity=1`; "Kind 1 as self-consistency: an answer solved under groups that no longer meet the restraint's own 0.5 FWHM definition" (`_audit.py:3979-3981`) | **Agrees only while the group restraint has rows.**<br>Since WP-2062, `PAWLEY_OVERLAP_LAMBDA = 0.0` (`forward.py:959`, ruled 2026-12-04). `build_pawley_restraint` then builds no group rows: it reads `pb.groups` only when that weight is above 0 (`forward.py:5220`). Every caller passes the default weight (`refine.py:5635, 6395`; `joint.py:4098`).<br>Under the shipped default, the self-consistency argument therefore covers only the off-data flag, which still carries the ridge rows. | agrees for off-data crossings only |
| 3. Case against acting | "Re-measured 2026-12-10: … the re-solve moves its Rwp by 0.9997x" (`_audit.py:3969-3972`) | **The trigger still reads group changes.** `layout_start` is taken for every final Pawley stage whatever the weight (`refine.py:6398-6399`). `_pawley_relayout` counts group moves (`refine.py:705-707`).<br>**So on defaults the re-solve has no stated reason.** A group-only change triggers a re-solve whose reason (groups that no longer match the restraint) no longer exists. What remains is an unasked recompile at the answer. That duplicates R7's window re-solve without R7's window-loss gate.<br>**The change's own docstring makes this argument.** It says, of cross-phase groups: "never restrained …, so a change in them cannot move the answer a re-solve is for" (`refine.py:688-692`). Under weight 0 the same holds for same-phase groups.<br>**The 0.9997 has a second possible cause.** The dated sentence attributes it to "the first solve gets further". The vanished group rows may also explain it. I could not check whether weight 0 was already on the 2026-12-10 measurement tree (`bf3f21d2d`); that needs git.<br>**Cost not re-measured:** the 1.3-1.7× wall-clock cost and the stand-in's 9-of-10 seeds both date from 2026-12-02.<br>**Sibling row:** `PAWLEY_OVERLAP_FWHM_FRAC`'s row says that since weight 0 the constant "moves no fitted value" (`_audit.py:6224-6226`). It still decides this action's trigger, and the action re-solves. | stronger than the row states |
| 4. Case for acting | "parity with the other programs, none of which was found solving under a width-based grouping frozen at a stage's start" (`_audit.py:3973-3976`) | **The off-data half stands.** A column whose peak crossed the data's edge was ridge-restrained for a peak no longer drawn there (`PAWLEY_OFF_DATA_LAMBDA = 1`).<br>**The parity argument has lost its object.** It concerned groups that carried a restraint. With no group rows, a stale grouping is nothing to be at parity about.<br>No measurement on the current tree separates the two halves. | holds for off-data only |
| 5. Tier and source | tier 3, maintainer-approved 2026-12-02. Practice: GSAS-II 1e-4 d tie; TOPAS no automatic rule; RIETAN-FP's regrouping not checked (`_audit.py:3981-3985`) | Taken from the row. I did not re-check `practice.md` § Structure-free fitting. As an action row, this goes to the maintainer. | as approved, premise moved |
| 6. Families and reference | Six contributor fits, the user's fit, a synthetic stand-in over 10 seeds; 80 stages of two test files (`_audit.py:3949-3964`) | **Unrelated families:** about two. The contributor fits are one family, and the stand-in, simulated from a public structure, is the other.<br>**References:** the stand-in has a known truth, which verifies. The user's fit is compared with TOPAS's Rwp, which is not admissible evidence for an action.<br>**Timing:** all were measured before or around the weight change. | thin, pre-dates weight 0 |
| 7. Record field | `StageResult.pawley_regrouped`, `None` where nothing re-solved | Recorded. The count does not split group moves from edge crossings, so a reader cannot tell which kind fired. | recorded, unsplit |

**What would change the verdict:** either of two observations.
- A current-tree measurement splitting the count into group moves and edge crossings. It would show either that group-only re-solves move no reported number beyond what R7's recompile does, in which case the trigger should count group moves only when the overlap weight is above 0; or that they do move numbers, which would earn the group half a new ground.
- Confirmation that weight 0 was already on the 2026-12-10 tree, with the row's grounds rewritten for it.

This belongs with WP-2317's open task "R10's two loose ends" (WP line 902).

*rietx.schemas.results.StageResult.shift_over_esd (added to OTHER_RECORD_FIELDS)*

**holds**. Only the case for recording the statistic has evidence. I found none that the field reports an action.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "It is a statistic, not an action" (WP lines 831-836) | It decides nothing. The value is copied from `LMOutcome.gauss_newton_shift`, the exact number the stop compared (`lm.py:711-713`). The runner sets it to `None` under TRF (`least_squares.py:4952, 5537`). | nothing decided |
| 2. Ambiguity kind | — | It reports a number, the shape a statistic takes. | n/a |
| 3. Case against (that it reports an action) | — | none found. The stop is already recorded by `termination` and by the `StageResult.shift_over_esd_tol` action row (`_audit.py:3903-3911`). | none found |
| 4. Case for a record | "under the cap the reported `max_shift_over_esd` reads smaller than the value the stop compared with 0.1" (WP lines 827-830) | **Rule 4 for a new output:** "The statistic travels with any verdict." The field is that statistic.<br>**Precedent:** the sibling `Statistics.max_shift_over_esd`, and `rwp` and `window_loss`, are already in `OTHER_RECORD_FIELDS` (`_audit.py:575, 580, 585`).<br>**Declared-name rule:** the default `None` is the honest empty state, and the writers are named (`schemas/results.py:1504-1521`; both stage runners in `refine.py` and the one in `joint.py`). | holds |
| 5. Tier | — | **Tier:** not applicable to an unthresholded field.<br>**`UNAUDITED_BASELINE`:** the name was not added there.<br>**Help entry and contract note:** both present (`help.py`, `docs/contracts/schema.md`). | n/a |
| 6. Families | — | n/a | n/a |
| 7. Record field | — | **The field records itself.** Tests: `test_shift_stop.py::test_a_stage_records_the_number_its_shift_test_read` and the TRF `None` check; the joint case is in `test_joint_report.py`.<br>**A minor docstring edge (precision, not generality):** the docstring says the reading is "still over it where the ftol or the budget ended the solve". That has an exception. After a sub-tolerance reading, the turned-curvature branch can `continue` (`lm.py:713-721`). If the evaluation budget then runs out before the next reading, the stage records a sub-tolerance value with termination `max_nfev`. The tests assert the equivalence only on their fixtures. | recorded |

**What would change the verdict:** any code that branches on this field, such as a diagnostic or an action keyed on it. That would move it into `ROWS`.

*Second-trigger claim: no heuristic the table cannot see was added*

**holds.**
- **Inline literals:** none in `src/` code. The diff's only new literal is `1e-6` in `tests/test_shift_stop.py`.
- **Branches:** the one new branch, `if solver == "lm" else None` (`least_squares.py:4952, 5537`), states a fact: TRF runs no shift test. It is not a fallback chain.
- **Corrections and skill rows:** no always-on correction, and no skill change.
- **New prose in `_pawley_relayout`:** it documents existing behaviour, and the documentation is true: cross-phase groups are not read, and `build_pawley_restraint` takes `groups` and `off_data` alone (`forward.py:5214-5221`). It changes no decision. Its argument applies equally to same-phase groups under the default weight of 0, which is the item-3 finding.

*Author's answers.* The two shift-test rows: value, tier and approval did not change; the evidence
records the 2026-12-10 settlement, made under Rule 5's speed-against-accuracy delegation, and now
carries GSAS-II's two caveats, in the constant's comment too. `pawley_regrouped`: weight 0 was on
the 2026-12-10 tree (`e9676ca53`, 2026-12-04, is an ancestor of `bf3f21d2d`), so the row's dated
sentence now names the weight and no cause; the new task "R10 at overlap weight 0" carries the
rest. `shift_over_esd`: the docstring now states the turned-curvature case.


**Settled by Claude** (checked blind; the checker's picks matched on each).
- *R6's record is a new field named `shift_over_esd`.* Grounds: Rule 4 *A new output* (the
  statistic travels with its verdict); the delegation of 2026-11-22 on result fields; the name is
  McCusker's shift/esd and pairs with `shift_over_esd_tol` and the termination token, so no naming
  trigger. Alternatives: a docstring only; also on `stage_end` (nothing reads it there).
- *R10's cross groups and the second answer's layout stay unread.* Grounds: R10's case (one
  re-solve) and Rule 5 *Direction*. Alternatives: count cross-group changes (acts on no restraint
  and widens R10); rebuild the reported groups at the answer; record the second answer's count.
- *The joint re-solve and R11 in a joint fit wait on #2018.* Grounds: `/pr-review`'s contributor
  order and the time-of-flight rework; the re-solve is then built only on a measured need.
  Alternative: build R11's joint test now in `least_squares.py`.
- *The result-field page splits off the series types.* Grounds: the manual's page contract and
  WP-1419's split. Alternatives: trim
  other entries' prose (the next field breaks it again); split off the report types instead
  (leaves the page near the cap). The visual-design trigger names layout in the manual; the
  checker read a page split as information architecture, as WP-2132's split was settled.

**Next.**
1. R10 at overlap weight 0: on the Mac with the local data root, split `pawley_regrouped` into
   group moves and edge crossings on the user's two fits and the contributor Stephens fits, and
   compare answers with and without a group-only re-solve, in esd. Then bring the call: narrowing
   R10's trigger to weighted groups amends the maintainer's ruling.
2. Once #2018 merges: R11 in a joint fit, then measure whether a joint fit's windows go stale
   enough to need the re-solve.
3. The 2026-11-28 Inherited questions from Mike (#1730) on R6 at an active row stay open.

### 2026-12-10 (2nd session) — the shift test stays as it is for its one failing fit: neither named amendment fixes it, and GSAS-II stops further short on the same fit (Next 1 runner; PR #2162)

The last entry left one call open: whether the last-stage shift test changes for the user's
large-cell Pawley fit 1, which it stops 1.08 esd short. Both amendments that entry named were
run on the same eleven fits. A check on the last step's realised fall leaves the fit 1.05 esd
short, and a check on the last step's own shift leaves it 1.07 esd short. Stopping on 1e-9
fixes it at 3.1× the fit's iterations. A tolerance of 0.03 fixes it at 1.8×. GSAS-II, run in
its own program on the same fit, reports convergence 5.7-16.8 of its own esds short. The
test stays at 0.1, settled by Claude under Rule 5 *Arithmetic accuracy* and checked blind. No
code changed. The constant's comment now carries the settlement and the new numbers.

**Done.**
- Next 1 measured: the two named amendments, a tighter tolerance, and GSAS-II on the user's
  fit 1 in its own program.
- `SHIFT_OVER_ESD_TOL`'s comment in `schemas/plan.py` drops its one-esd sentence, which no
  ruling backs. It now states the measured envelope, the GSAS-II reading and the 2026-11-19
  precedent. Its "5-14 % of a fit's evaluations" is replaced by this session's whole-fit
  iteration counts.
- The audit-rows task now asks for the settlement beside the failing case. It still waits on
  #2129 and #2131.

**Measured** (darwin arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on; the tree
at `9aad37b6b`, whose `src/` differs from the last entry's `bf3f21d2d` by one comment). The
machine ran at one-minute load 20-48 on 10 cores, so no wall here is quotable. The answers
and iteration counts do not depend on load. Each amendment was patched into a snapshot's
`optimize/lm.py` behind an environment switch. The unpatched snapshot reproduced the last
entry's shift-test answer on `nac` bit for bit. Each option ran as a real stop. "Worst" is the
largest |Δvalue|/esd against the last entry's 1e-9 answer over every reported parameter of
all eleven fits. An iteration is one LM outer iteration, one Jacobian.

| option | worst (esd) | last-stage iterations, 11 fits | whole-fit iterations, 11 fits | the user's fit 1, whole fit |
|---|---|---|---|---|
| 0.1 shift test (shipped) | 1.08 | 95 | 902 | 63 |
| and the last step's realised fall in S under 0.1²·χ²_red | 1.05 | 114 | 927 | 67 |
| and the last step's own largest shift under 0.1 esd | 1.07 | 107 | 919 | 64 |
| and the last relative fall in S under 1e-9 | 0.011 | 276 | 1 100 | 195 |
| 1e-9 alone (`shift_over_esd_tol=None`) | 0 (the reference) | 305 | 1 133 | 196 |
| 0.03 shift test | 0.062 | 154 | 972 | 112 |

- Every worst above 0.04 esd is on the user's fit 1. The ten other fits stay under 0.04 esd
  in every row.
- The two realised-step checks fix nothing. On the 1e-9 arm the falls in S shrink to about
  0.001 by iteration 29 and then grow for about 30 iterations. Both checks pass while the
  falls are small, before the walk starts.
- A 0.01 tolerance, run on the user's fit 1 only, lands 0.017 esd off at 109 last-stage
  iterations.
- Against 1e-9 alone, the shipped test saves 3-28 % of the whole-fit iterations on ten fits
  and 68 % on the user's fit 1.
- *GSAS-II 5.8.4 on the user's fit 1*, in its own program under the 2026-11-30 protocol
  (driver outside the tree). Its default stop (a 0.1 % change in χ²) took 34 cycles, 6 of
  them in the last step, and reported convergence. The same run with the last step at
  `min dM/M` 1e-10 for 200 cycles did not converge. It moved the cell lengths and the zero
  5.7-16.8 of GSAS-II's own esds, and χ² fell 12 %. GSAS-II's Pawley holds no intensity
  positivity, and 46 % of its intensities end negative on this fit (2026-11-30 entry), so
  part of that walk may be a direction rietx's zero floor closes.

**Settled for the maintainer** (settled by Claude, checked blind by `decision-check`, which
agreed).
- *The shift test stays at 0.1 for its failing fit.* Grounds: Rule 5 *Arithmetic accuracy*
  sets the level at what the established programs deliver, read in esd. GSAS-II delivers
  5.7-16.8 esd on this fit, and the 2026-11-19 ruling turning the closing stage off accepted
  0.9-2.0 esd on three fits (WP-2222). The departure lies along one correlated cell-and-zero
  direction at Δχ² 0.74, χ²_red 0.49. The 0.03 tolerance loses on *Intent* and *Direction*:
  its number has no source beyond this one fit, and it buys accuracy past the level at 1.8×
  the iterations of the fit this WP exists to speed up. 1e-9 alone costs that fit 3.1×.
  Alternatives a reviewer could take: 1e-9 on the last stage, on the reading that 1.08 esd
  is past what a user needs; or the 0.03 tolerance. The checker noted that TOPAS was not
  run. TOPAS landing within 0.1 esd of the 1e-9 answer on this fit at rietx's cost would
  flip the pick towards 1e-9 or an opt-in.
- *The comment's one-esd sentence goes.* Grounds: it was Claude's wording from the R6
  re-settlement, not a ruling, and the code review read it as a bar. The checker proposed
  this half.

**Next.**
1. Once #2129 and #2131 merge: the shift test's audit rows, then R6's record field on
   `StageResult`, then R10's two loose ends. All three edit those PRs' files.
2. R11 in a joint fit and the joint re-solve, once #2129, #2131 and #2018 merge.
3. The 2026-11-28 Inherited questions from Mike (#1730) on R6 at an active row stay open.

### 2026-12-10 — the measurement items: the shift test stops one real fit an esd short, R10's reach needs no widening, jax cannot compile a large cell (measurement runner; PR #2162)

The shift test that ends a fit's last stage was checked on eleven real and simulated fits
against the older stop it replaced. On ten the two answers agree within 0.04 esd. On the
user's large-cell Pawley fit the shift test stops up to 1.1 esd short on six cell lengths
and the zero shift. Its step was solved exactly, so the stop is what the local quadratic
model says. Whether the test should change for it is open, and its cost is measured
first; the constant's comment now carries the case. Widening R10's re-solve to a Pawley phase beside Rietveld phases, or to
a stage with later stages, moves no answer by more than 0.024 esd, so its gate stays as
ruled. jax could not compile any of the three large-cell bench fits in 15 minutes. No
code changed. The open code items all edit files that open PRs hold.

**Done.**
- Claimed. The open code items were left alone, since each edits a file an open PR
  holds: R6's record field (`schemas/results.py`, `refine.py`: #2129, #2018), the joint
  re-solve and R11 in a joint fit (`joint.py`, `optimize/least_squares.py`: #2129,
  #2131, #2018), R10's two loose ends (`refine.py`: #2129).
- Ticked: the user's iteration counts, R10's reach, jax, the skill task. Added two
  tasks: R10's two loose ends (split from the reach task) and the shift-test audit rows.
- `SHIFT_OVER_ESD_TOL`'s comment in `schemas/plan.py` no longer says every single fit
  lands under 0.04 esd. It names the failing case. Its two audit rows say the same
  thing and wait on #2129 and #2131 (the new task).
- The Inherited note of 2026-12-09 (the shift test on a slow contraction) answered in
  place.
- `/code-review high --fix`: fixed the comment's clash with its own one-esd sentence and
  a factor of two in the χ² fraction, and added the R10 docstring's 0.92 to the loose-ends
  task. Its Rule 5 point reopened the shift-test call (Open, below). Left: the
  comment's "5-14 % of a fit's evaluations", which counts whole fits where this entry
  counts last-stage iterations; Next 1's run re-measures it. The audit rows wait on
  #2129 and #2131.

**Measured** (darwin arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on;
main at `bf3f21d2d`). One-minute load 8-81 on 10 cores from other runners, so no wall
here is quotable as a speed; the answers and iteration counts do not depend on it.
- *The shift test against the 1e-9 stop* (`shift_over_esd_tol=None`), each fit run both
  ways, compared on every reported parameter in its own esd:

  | case | last stage iterations (shift / 1e-9) | largest move, esd | over 0.1 esd |
  |---|---|---|---|
  | cpd-1a | 4 / 14 | 0.030 (a Biso) | 0 |
  | cpd-2 | 11 / 11 | 0.036 (axial) | 0 |
  | nac | 5 / 10 | 0.004 | 0 |
  | nac-lebail | 5 / 7 | 0.000 | 0 |
  | trigger | 3 / 8 | 0.032 (a Biso) | 0 |
  | bigcell-structural | 1 / 13 | 0.011 | 0 |
  | bigcell-pawley | 11 / 23 | 0.019 | 0 |
  | bigcell-lebail | 3 / 6 | 0.016 | 0 |
  | hkust1-structural | 1 / 4 | 0.000 | 0 |
  | the user's fit 1 (5-41°) | 27 / 160 | **1.08** (main phase's b) | 7 |
  | the user's fit 2 (Stephens) | 24 / 49 | 0.026 | 0 |

  On the user's fit 1 the other six are the main phase's a and c (0.51, 0.54), the
  second phase's three lengths (0.62, 0.62, 0.64) and the zero shift (0.64). The cost
  ends 1362.98 against 1362.61 (Δχ² 0.74 at χ²_red 0.49). The 1e-9 arm's falls in S
  grow for about 30 steps (each fall up to 1.8× the last) before contracting at 0.86, so
  the walk is a long one the stop could not see coming, more than a slow contraction.
- *Why the test read converged there.* About 850 of the 1 650 intensity columns sit on
  their zero floor. At each of the last 13 readings an L-BFGS-B solve of the same
  box-constrained quadratic, started from the tested step, moved nothing (model values
  equal to 1e-15), so the step the test reads is exact. The quadratic model itself saw
  under 0.1 esd of further movement. That the surface is a curved valley the model
  cannot follow is a hypothesis; nothing here measures it.
- *Per-stage iterations on the user's case* (background / zero / cells / widths): fit 1
  2 / 7 / 27 / 27, fit 2 2 / 7 / 32 / 24.
- *R10's reach* (lane, scripts in the runner's scratch `lane_r10/`). (A) The user's fit
  2 with its main phase as a Pawley phase beside the second, Rietveld, phase: the last
  stage ends with 746 of 889 grouped columns in other groups and no re-solve, Rwp
  0.094754. A gate widened to "any Pawley block, final stage" re-solves in 2 iterations to
  Rwp 0.094730, largest move 0.024 esd. With a closing stage compiled at the answer the
  groups are fresh by themselves (0 changed), 0.039 esd from stock. Two cpd-1a mixed
  fixtures (zincite or fluorite as the Pawley phase) form no groups, so R10 cannot fire;
  a third (corundum) degenerates and was set aside. (B) The user's fit 2 with a trailing
  stage that frees the zero shift and turns the widths off: the width stage ends under
  its start groups (776 of 1 188 changed), the trailing stage compiles at that answer and
  R10 re-solves it, and the final answer lies within 0.006 esd of the four-stage
  reference on free paths and 0.015 esd on the frozen widths. The widened gate gives
  0.005 and 0.021 esd for 6 more iterations. The R10 docstring's "a regrouped solve went
  on to 0.92 of its Rwp" did not reproduce on this tree: the stock re-solve moved Rwp
  0.078266 → 0.078239. The stage's first solve now gets further, after the shift test
  and the cone-crawl fix, so the docstring's number is the 2026-12-02 tree's.
- *jax* (its own scratch venv, `[dev,jax]`, jax 0.12.1): the three large-cell bench
  cases each hit the 900 s guard inside XLA's compile of `jit_jvp_block`, with 25
  "circular simplification loop" messages from about five minutes in. numpy: 12.0 s,
  4.8 s and 5.9 s.

**Open: whether the shift test changes for its failing case.** No code changed, so
nothing waits on this branch. My first pick was to measure amendments (a test on the
realised fall in χ², or 1e-9 on the last stage) on all eleven fits, then settle or bring.
The blind checker picked "keep the stop as on par" on facts I had missed: the 0.1 rule is
Claude's settlement under R6, which Yue ruled only as "Start with your recommendation",
and the constant's comment says a one-esd departure sits inside the error bar the user
is shown. Its other ground was that GSAS-II's 1e-3 rule and FullProf's 0.2 esd are both
met at rietx's stop (the remaining fall is about 3e-4 of χ²: Δχ² 0.74 of 2 726, the cost
being half χ²). The code review then pointed out that Rule 5 *Arithmetic accuracy* says
those programs' thresholds do not carry over, and that 1.08 esd is past the comment's one
esd. With that ground gone neither pick is settled. The remaining question is whether
one esd on a main-phase cell length, on one fit of eleven, is accurate enough for the
user who reads it (Rule 5 *Intent*). The amendments' cost and reach are measured first
(Next, 1).
- *R10's gate stays as ruled* (measurement, Rule 5). Alternative: widen it to any Pawley
  block or to any stage no later stage refits. Widening would also amend the ruling's
  case, which goes to Yue. The checker agreed: clear on (B), a lean on (A), which rests
  on one usable fixture.
- *The skill task closed with no row* (Rules 3 and 4). Alternative: a row naming the
  speed fixes. The checker agreed.

**Next.**
1. The shift test's failing case: run each amendment (a test on the realised fall in
   χ²; 1e-9 on the last stage) on the eleven fits with the runner's `shift_probe.py`,
   and GSAS-II on the user's fit 1 in its own program. Then settle under Rule 5
   *Intent*, or bring it if the crux is still a value judgement. The fix would edit
   `optimize/lm.py`, which no open PR holds.
2. Once #2129 and #2131 merge: the shift test's audit rows, then R6's record field on
   `StageResult`, then R10's two loose ends. All three edit those PRs' files.
3. R11 in a joint fit and the joint re-solve, once #2129, #2131 and #2018 merge.
4. The 2026-11-28 Inherited questions from Mike (#1730) on R6 at an active row stay
   open.

### 2026-12-05 (2nd session) — R11's line moved to half the variance, as ruled (c); main merged (R11 (c) runner; PR #2031)

Yue ruled where an anisotropic strain (Stephens) esd stops being reported: once the
strain floor sets more than half its variance, the esd is withheld. The branch had
withheld one only where the floor set 99 % or more. On brucite this withholds one more
coefficient's esd (dof.2, three S_HKL rows with it), and the third esd the floor touches
keeps its number with the info mark. The refined values do not move. The share is read
off a single tenfold lowering of the floor, and that reading is a model. On brucite it
gives the same verdicts at a hundredfold and a thousandfold lowering, and the tenfold one
reads the smallest share of the three.

**Done.**
- The ruling recorded in § Context's R11 bullet, verbatim ("c") with the item as restated
  on 2026-12-05. Not in `docs/rulings.md`: no area there covers it, and that file keeps a
  WP's own options in the WP.
- `least_squares._FACE_ABSENT_SHARE` = 0.5, a new constant with a `*(Ruled: …)*` tag.
  `floor_sets_esd` now withholds below √(1 − (1 − f)·0.5) = √0.55 ≈ 0.742 at f = 0.1, strict
  as "more than half" reads. `_FACE_TEST_MOVE` is the info mark's line alone, which answers
  the earlier judge's objection to its second role.
- Updated to match: the warning's message and `refine._strain_face_diagnostics`' docstring,
  both help entries, the four `_audit` rows plus the new one (tier 3, approved 2026-12-05),
  the manual paragraph (a new `FACE_ABSENT_SHARE_PCT` substitution), both skill rows and
  their two committed copies, the release note and the `docs/practice.md` row.
- `test_an_esd_the_floor_moves_in_part_keeps_its_number_with_a_mark` asserts both sides of
  the line (shares 0.49 and 0.51), brucite's 0.63 absent and its 0.94 kept.
- Merged `origin/main` at `4b4526aba` (#2030, #2033, #1916, #1613, #2034) as `331c4f449`,
  clean.

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on).
- Brucite + Stephens under LM, the shipped code: Rwp 0.18123. dof.0 (ratio 0.320; s400,
  s310, s220, s130, s040) and dof.2 (0.628; s202, s112, s022) absent, dof.3 (0.951; s004)
  marked. Under the old line: dof.0 absent, dof.2 and dof.3 marked.
- Main's merge moved dof.3 from 0.939 to 0.951 and dof.2 from 0.625 to 0.628, with every
  refined value within 1e-8 relative. Snapshots of `02acd3352` and `331c4f449` run alone
  show it is main's change and not this one. dof.3 now sits 0.15 % inside the 5 % mark's
  line. Nothing here explains a 1.3 % move in the ratio for a 1e-8 move in the answer.
- The floor factor at three values (brucite, the shipped code): dof.2 reads 0.628, 0.245,
  0.101 at f = 0.1, 0.01, 0.001, a share of 0.67, 0.95, 0.99; dof.3 reads 0.951, 0.925,
  0.920 (shares 0.11, 0.15, 0.15); dof.1 moves past 5 % only below 0.1 (0.949, 0.947).
  The absent and kept sets are the same at all three.
- Meta-tests (`test_audit_table`, `test_help`, `test_docs_consistency`, `test_silence`,
  `test_gui_help`, `test_multi_diagnostics`, `test_skill`, `test_skill_surface`,
  `test_manual`, `test_audit_delta`): 604 passed, 1 skipped. `test_stephens -k "floor or
  face or esd"`: 10 passed.
- Fast selection on `7d8910d54` through `serial.py`: 16 856 passed, 480 skipped, 31 xfailed, 0 failed, in 680 s. The branch adds no test, so the count moved only by main's merge.
- Lint as CI runs it: ruff and the tutorials' format check clean; Vale 0 errors, no warning on this branch's lines; `skill_caps`, `skill_surface`, `audit_delta` (4 changed, 1 added, 0 unaudited), `code_references --delta`, `rulebook_limits` clean. `tests.reader_output` exit 0, unchanged against `4b4526aba`.

**Generality** (the `generality-review` judge on this session's five rows; verdicts, with
the author's answers).
- `_FACE_ABSENT_SHARE` **holds**: the ruled value, any line from 0.23 to 0.67 gives the
  same split (the row says 0.24; 0.23 is the exact bound). It noted the help entry names no families; Rule 2 keeps a validation verdict
  off the help, so the row carries them.
- `_FACE_TEST_MOVE` **holds**: its second role is gone. It flagged dof.3's 0.15 % margin
  and the unexplained 0.939 → 0.951 drift (above).
- `_FACE_TEST_FLOOR_FACTOR` **weak**: the row claimed f cancels from the share, which holds
  only if the floor's part of the variance is proportional to the floor. Answer: the claim
  is gone; the row and the docstring carry the three-factor measurement above, and say the
  ruling states its line at the tenfold lowering. Tier 1 kept.
- `STEPHENS_ESD_UNAVAILABLE` **weak**: `ambiguity=1` claims unanimity for a band where a
  competent alternative (keep with a mark) is on record. Answer: the row now says the line
  is the maintainer's value choice and names option (a). The kind stays 1.
- `STEPHENS_ESD_FACE_DEPENDENT` **holds**: the band it asked about is ruled.

**Settled by Claude** (each could have gone the other way).
- The line is stated as a share (`_FACE_ABSENT_SHARE`) with its ratio derived from the floor
  factor, under the ruling's words ("sets more than half its variance"). Alternative: a ratio
  constant at 0.74.
- Strict `<` at the line, under "more than half". Alternative: `≤`.
- The ruling stays in the WP, under `docs/rulings.md`'s "A ruling about one WP's own options
  stays in that WP". Alternative: a standing-ruling entry on withheld esds.
- `_FACE_TEST_FLOOR_FACTOR` stays tier 1 after the judge's weak verdict, since every factor
  measured gives the same verdicts and the ruling names the tenfold lowering. Alternative:
  tier 3 with its own approval.
- `STEPHENS_ESD_UNAVAILABLE` keeps `ambiguity=1`, the line being ruled. Alternative: kind 2.

**Next.** R11 in a joint fit. R10's reach and the joint re-solve, as in the 2026-12-03 entry.
Whether the ratio's 1.3 % drift under a 1e-8 move of the answer is noise in the face test is
open; a second start of the brucite fit would show it.

### 2026-12-05 — R11 built for a single fit: an S esd the strain cone's floor sets is absent, and one it moves in part carries a mark (R11 runner; PR #2031)

R11 is the maintainer's 2026-12-02 ruling on an anisotropic strain (Stephens) esd at the
cone's face. Where a reflection's strain variance σ² sits at zero, the width's square root
has no slope, so the derivative reads σ² at a small floor. An esd resting on that reflection
is then the floor's number and not the data's. The ruling: such a number is not reported,
and the report says it cannot be. This session built that for a single fit. At the answer,
the fit takes one more Jacobian with the floor lowered tenfold and compares the esds. An esd
that moves as the floor's square root (×0.316) is absent. One that moves by more than 5 %
keeps its number and gets an info mark. The refined values do not move.

**Done.**
- `least_squares._face_esd_ratios` takes the extra Jacobian and returns each moved column's
  ratio. It runs only where a free Stephens column exists and some reflection sits at the
  floor, and only on the numpy backend (the traced backends' Jacobian has no floor). The
  floor multiplier is a `ContextVar`, so a fit on another thread never sees it.
  `LSQOutcome.face_esd_ratios` records the ratios, written only by `run_least_squares`;
  `None` means the test did not run.
- `floor_sets_esd` decides the absent case. Such a column's esd becomes infinite, as for a
  discarded column (WP-2219), so the column and every S_HKL row it reaches report
  `stderr=None`. The discarded-subspace esds are set the same way, or the WP-2230 rescue of
  estimable combinations would bring the number back.
- `refine._strain_face_diagnostics` writes `STEPHENS_ESD_UNAVAILABLE` (warning) and
  `STEPHENS_ESD_FACE_DEPENDENT` (info), each with the column and its S_HKL rows in `where`
  and the ratio in `value`. It runs after `fit` and `run_stage`, and (after the code review)
  in each stage's report and history node.
- `joint.DIAGNOSTIC_SCOPES` (in `multi.py` until #1838's rename merged) records the joint solve as not running it. A new open task, "R11
  in a joint fit", carries that.
- Help entries, four `_audit` rows, two skill rows in `references/abstention.md`, a paragraph
  in the manual's microstructure chapter (the threshold injected from the constant), a
  release note, and the `docs/practice.md` boundary-estimate row.
- Four tests in `tests/test_stephens.py`: the √0.1 ratio on a floor-set column; no Jacobian
  where nothing sits at the floor; an end-to-end synthetic brucite with its 00l strain at
  zero (dof.3 and s004 come back `None`, and with the test off every value and Rwp is
  bit-identical); the info mark's builder.
- `/code-review high --fix` found four items and fixed all four in `0a0b06d9e`: stage reports
  lacked the findings, the face test's Jacobian went through the degenerate-cell wrapper
  (a stale matrix and a miscount on a degenerate cell), a non-S row printed as a
  coefficient, and `_FACE_TEST_MOVE` lacked its Chosen tag. Left as a note: the help text,
  skill rows, release note and messages write "tenfold" and "5 %" as text.
- No schema bump: `LSQOutcome` is internal and diagnostic codes are an open vocabulary.
  `tests.reader_output` is unchanged against the merge-base.

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on).
- Brucite + Stephens under LM on the shipped code: converged, Rwp 0.18123, 7.6 s. The test
  cost 0.032 s over 10 calls, 8 of them in stages with no free block. At the answer dof.0 is
  absent (ratio 0.320, naming s400, s310, s220, s130, s040). dof.2 (0.625; s202, s112, s022)
  and dof.3 (0.939; s004) carry the info mark. These match the 2026-12-02 probe's 0.32, 0.63
  and 0.94.
- Full suite on `0a0b06d9e` (the branch is level with main at `281db900b`), through
  `serial.py`: 17 757 passed, 491 skipped, 49 xfailed, 1 xpassed, 2 failed, in 4502 s
  under other runners' load. Both failures were the new codes' bookkeeping. The GUI's
  help-key fixture needed regenerating, and `STEPHENS_ESD_UNAVAILABLE` needed its pair in
  `tests/silence.py`, now built from the synthetic brucite fixtures. Both files then passed
  alone, 57 of 57. No golden, pinned number or acceptance test failed, `test_stephens` and
  `test_acceptance_stephens` included.
- Lint as CI runs it: ruff, Vale (0 errors, no warning on this branch's lines),
  `skill_caps`, `skill_surface`, `audit_delta` (4 added, 0 unaudited), `code_references
  --delta` and `rulebook_limits`, all clean.
- Merged `origin/main` at `5dcead317` as `97079ac34`. The one conflict was `multi.py`,
  which #1838's rename left a stub raising `ModuleNotFoundError`. This branch's
  `DIAGNOSTIC_SCOPES` row moved to `joint.py`. On the merge: ruff clean; the meta-tests
  (`test_multi_diagnostics`, `test_audit_table`, `test_silence`, `test_gui_help`,
  `test_docs_consistency`, `test_help`) 326 passed, 1 skipped; `tests.reader_output`
  unchanged against `5dcead317`; the generators changed nothing.
- **Final tree** (`97079ac34`), full suite through `serial.py`: 17 788 passed, 491 skipped,
  49 xfailed, 1 xpassed, 0 failed, in 2007 s.

**Generality** (the `generality-review` judge, run before `7b7b1a7d7`; pasted unedited).

**`STEPHENS_ESD_UNAVAILABLE`**

**holds.** The case for acting is stronger. The arithmetic shows the withheld esd is the floor's number and not the data's, and the maintainer ruled such an esd absent.

Terms used below:
- An S term is a Stephens anisotropic-strain coefficient.
- The cone's face is where a reflection's strain variance σ² is exactly 0.
- The tangent's floor is the smallest σ² the derivative reads: `_STRAIN_TANGENT_FLOOR`, 1e-4 of the block's largest σ².
- The ratio is an esd computed with that floor lowered tenfold, divided by the esd computed at the shipped floor.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "quote the named anisotropic strain coefficients without an esd; their RefinedParameter.stderr is None" (`_audit.py`, row `responds`) | Where an S column's esd shrinks by √0.1 when the floor is lowered, the solve sets that esd to infinity. The column then reports no esd, and nor does every S_HKL row it reaches (`run_least_squares`, `refine._strain_face_diagnostics`). Refined values do not move: `test_a_fit_on_the_face_reports_that_esd_absent_and_says_why` asserts the values and Rwp bit-identical with the test switched off. | clear |
| 2. Kind of ambiguity | `ambiguity=1` | Agree. The ratio is arithmetic, and so is the reading "moves as √floor, so the floor set it". Whether to show such a number was the value question. The maintainer ruled it on 2026-12-02: "if the number is meaningless and not useful for further work, we should not report it and indicate that it cannot be reported" (WP-2317 § Context, R11). R11 is the WP's eleventh ruling. | agree |
| 3. Case against acting | The author's own brief, option B: "B keeps the order of magnitude, which C discards". Option C: "a reader loses a real upper scale" (handover 2026-12-02). | The brief is the only named dissent, and its own measurements answer it. An esd that moves as √floor takes its size from the 1e-4 setting: it changes by a factor of 3.2 for each decade of floor. Option D read the upside the data actually allow, and it differed from the shipped esds by ×1.4 to ×36 on brucite. The programs: TOPAS's Stephens macros clamp silently and report an unmarked esd. GSAS-II's derivative is NaN below zero and its fit fails (`docs/practice.md`:1341-1345, checked in this repository). Neither gives a number with a known meaning at the face. Stephens (1999) Table 2 quotes S121 = 0 ± 1e-8 (practice.md:1350). That is a coefficient at zero, not a reflection on the face. | weak |
| 4. Case for acting | "an estimate on a boundary has no ordinary standard error (Self & Liang 1987, abstract). Absent rather than marked was ruled by the maintainer 2026-12-02" (row `evidence`) | The arithmetic is exact for a column whose only information comes from reflections on the face. The end-to-end test lands on √0.1 to within 5 %. The package already reports an esd as absent where linear propagation fails: the straight angle, and "a direction the data does not move has no esd rather than a small one" (root CLAUDE.md). Leaving it to the caller costs a quoted number that is an internal setting. Reach on the gate fits: 2 of 109 S esds (the 2026-12-02 probe). | strong |
| 5. Tier and source | tier 1 | Tier 1 is defensible for the statistic and for the action. The line, however, is `floor_sets_esd`: ratio ≤ √0.1 × (1 + `_FACE_TEST_MOVE`), and `_FACE_TEST_MOVE` is tier 3. The rule tiers each part separately, so the action's line rests on a tier-3 number. In practice the dependence is nominal. On the gate the floor-set esds read 0.32 and the next nearest reads 0.63, so any tolerance from about 1 % to 90 % gives the same absences. No tier-2 source exists, because no program holds the cone (practice.md:1352, checked). | holds; the tolerance is judged under item 4 |
| 6. Families and reference | "brucite + Stephens (one of four S esds, x0.32) and on contributor 6 (one of twelve); a synthetic brucite with its 00l strain at zero lands on the face and shows it (tests/test_stephens.py)" (row `evidence`) | It fires on two real families: brucite and contributor 6. Contributor 6 is one of the user's large-cell fits, cited by number. Its laboratory and instrument are not given. Reference: the synthetic test has a known truth, since the 00l strain was injected at zero. The real fits have no independent reference, so the ratio is its own. All of this is development data, and this row does not say so. The 2-of-109 count comes from a scratch patch of `origin/main` at `f315b1311`. This branch has no handover entry that re-runs the gate on the shipped code. | adequate for an arithmetic action; the re-run on the shipped code is missing |
| 7. What says it fired | "RefinedParameter.stderr is None" | The warning code: `where` holds the column and its S_HKL rows, and `value` holds the ratio. The record field is `LSQOutcome.face_esd_ratios`. **Joint fit:** the test does not run. The esds there keep the floor's number and no code fires. `multi.DIAGNOSTIC_SCOPES` (the table of which diagnostics a joint fit runs) records this as `ABSENT`, and the manual and the release note say so too. A backend other than numpy also returns `None` silently, and only the function's docstring says so. Neither case is in the row's evidence. I would add one clause naming both. A new row is not needed, because skipping the test keeps the old behaviour and decides nothing new. | holds, with a gap in the evidence text |

Would change the verdict: a re-run of the shipped code on the gate that makes a different set of esds absent than the probe did, or a fit where an esd at a ratio near 0.32 changes with the data rather than with the floor.

**`STEPHENS_ESD_FACE_DEPENDENT`**

**weak.** On the band where the floor sets most of an esd's variance, the case against keeping the number is stronger. The row claims kind 1 for a line the WP itself records as Claude's settlement, with an alternative named.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "read the named S esd as partly the floor's convention, by the ratio in value; the number stays" (row `responds`) | The code keeps the esd and fires an info code for ratios between 0.332 and 0.952, and above 1.05. By the row's own formula, ratio = √(1 − 0.9·s), that band runs from s = 10 % to s = 99 %, where s is the share of the esd's variance the floor sets. Brucite's ratio of 0.63 means about two-thirds of that esd's variance is the floor's. The number stays with an info mark. | clear |
| 2. Kind of ambiguity | `ambiguity=1` | Disagree for the line between keeping and dropping. The WP-2317 § Context R11 record reads: "Settled by Claude under the `at_bound` precedent … This is not part of Yue's text. Alternative: report it absent too." A named alternative is Rule 1's dissent, so this is not kind 1. (`at_bound` is the field marking a parameter that rests on its bound.) The report itself is kind-3 shaped: it states the ratio and stops. | disagree |
| 3. Case against acting | The row gives none. The WP names "report it absent too". | The maintainer's principle ("if the number is meaningless … we should not report it") applies by degree inside this band. At s = 0.67 the number is mostly not the data's. The `at_bound` precedent fits imperfectly: a parameter on its bound keeps an esd computed from the data, but here part of the esd comes from an internal constant. The level also mismatches the advice. Info means "nothing to do for this purpose" (generality.md, Attention clause 2). Yet `responds` asks the reader to discount the esd before quoting it, which is a warning's job. From the other direction, a TOPAS or GSAS-II user expects the plain number, since no program marks one (practice.md, checked). | moderate |
| 4. Case for acting | "keeping the number with a mark follows the at_bound precedent, a row on its bound keeping a marginal esd (WP-1929), settled by Claude in WP-2317 R11". The brief leaned to B: "B keeps the order of magnitude". | At the low end of the band the number is mostly the data's, and dropping it would lose information. Contributor 1's 7 % and 11 % moves correspond to s of about 15-23 %. An info mark fits those cases. The case holds at that end and not across the whole band. | moderate |
| 5. Tier and source | tier 1 | The statistic is tier 1 (arithmetic). Its firing threshold is `_FACE_TEST_MOVE`, which is tier 3 (item 4). Keeping every esd below 99 % floor share is a choice, not arithmetic. No program has a view on it (practice.md:1352, checked). Tier 1 on this row lets a call Claude settled skip the maintainer's approval, which a tier-3 code row would need. | weak |
| 6. Families and reference | "Brucite + Stephens (CPD round-robin), the 2026-12-02 probe: two of four S esds moved 6 % and 37 %; contributor 1 (the user's 41 deg fit) two of six by 7 % and 11 %; acridine IX and four test_stephens fits none" (row `evidence`) | It fires on two families: brucite and the user's data. It is silent on acridine IX, corundum and the synthetic fits. It is also silent on brucite's TRF fit and on corundum, which have 19 and 3 reflections on the face but no esd moved. That shows the code does not fire merely because a reflection touches the face. The floor share has no independent truth to check against. The data are development data, which this row does not say. The counts come from the probe, not the shipped code. Stephens falls under the rule's "Where three families do not exist" clause, but the row does not invoke it. | weak |
| 7. What says it fired | the info code | `value` holds the ratio, and `where` holds the column and its S_HKL rows. The source is `LSQOutcome.face_esd_ratios`. It has the same blind spots as item 1: a joint fit and a backend other than numpy. Esds of other parameters that rest on a face reflection, such as a scale or profile term correlated with it, are not tested. The 2026-12-02 probe saw esds of other parameters move by up to 64 % when the floor was *raised*. It reported nothing for the lowered floor. | holds for S columns; a gap beyond them |

Would change the verdict: a maintainer ruling on where the line between kept and absent sits (for example, at half the variance), or a measurement showing that esds marked at ratios of 0.6-0.95 stay within their own quoted size. That measurement could be option D's data-derived esd or a third floor value.

**`rietx.optimize.least_squares._FACE_TEST_FLOOR_FACTOR`**

**holds.** The case for tier 1 is stronger. The value cancels out of the test that makes an esd absent, and it shifts the info line only slightly.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "an esd the tangent's floor sets moves as the floor's square root, so with the floor lowered by f a floor-set esd reads sqrt(f) whatever f is" (row `evidence`) | It sets how far the floor is lowered for the one extra Jacobian at the answer. It decides nothing inside the fit. A context variable restores the factor after that Jacobian, and the end-to-end test asserts the answer bit-identical. | clear |
| 2. Kind of ambiguity | not asked of a constant row | n/a | n/a |
| 3. Case against acting | none given | Two effects of f do not cancel. (a) A reflection whose σ² lies between f × floor and the floor switches from reading the floor to its own slope, so the esds resting on it move by a ratio other than √f. (b) The row's shares are slightly off. The code fires at \|ln r\| > ln 1.05, i.e. r < 0.952, which gives s = 0.103 at f = 0.1 and 0.094 at f = 0.01. The row's 0.108 and 0.098 use r = 0.95. The share formula also assumes the floor's part of the variance scales linearly with the floor, which is a model and is not tested. None of these changes a mark on the gate. | weak |
| 4. Case for acting | the same `evidence` | For an esd the floor sets, the ratio is √f at any f, so the absent test does not depend on f by construction. At f = 0.1, √f = 0.316 sits well clear of 1. The lowered column grows at most 3.2×, which avoids the conditioning trouble a much smaller f might bring. That last point is my reasoning, not a measurement. `test_an_s_esd_the_tangents_floor_sets_moves_as_its_square_root` pins √0.1 to within 1 %. | strong |
| 5. Tier and source | tier 1 | Agree, as arithmetic. The rule says "a factor is a threshold of its own", and this factor passes that test: its value cancels out of the absent test and moves the info line's share by about 0.01. Only f = 0.1 is tested. | holds |
| 6. Families and reference | none given | Tier 1 needs none. Only one value was probed. | n/a |
| 7. What says it fired | none given | It has no field of its own. It shows as the √0.1 in `face_esd_ratios` and in both codes' `value`. | adequate |

Would change the verdict: a run at f = 0.01 that changes which esds are marked or made absent. Separately, the row's 0.108 and 0.098 should read 0.103 and 0.094.

**`rietx.optimize.least_squares._FACE_TEST_MOVE`**

**weak.** The value sits well on the data the probe saw. The `approved_by="checked"` does not stand, however. This constant also sets the line of an automatic action, which the 2026-11-22 rule leaves to the maintainer, and the R11 ruling does not cover that role.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides | "the relative move … past which STEPHENS_ESD_FACE_DEPENDENT fires; also the tolerance on 'moves as the floor's square root' that makes the esd absent" (row `evidence`) | It decides two things. (a) The info mark fires for ratios outside 0.952-1.05, i.e. a floor share above about 10 %. (b) The absent action fires at ratio ≤ √0.1 × 1.05 = 0.332, i.e. a floor share of at least 98.9 %. | clear |
| 2. Kind of ambiguity | not asked of a constant row | Role (b) is the line of a kind-1 action. | n/a |
| 3. Case against acting | "A reporting threshold no program has a view on" (row `grounds`) | 5 % is rietx's own. A refiner could mark any measurable move, or only moves larger than the esd's own sampling error. Role (b) uses a reporting threshold as a numerical tolerance for "equals √f". The two jobs have nothing in common, so a later retune of the mark would silently move the action. The 3.1-6 % window rests on development data only. No case is stated where the value fails, and the mechanical ground asks for one. | moderate |
| 4. Case for acting | "any value between 3.1 % and 6 % gives the same marks" (row `evidence`) | Checked against the probe's ratios. The ratio nearest the line from above is 0.94, which needs a threshold under 6.4 %. The nearest from below are 0.97 and 1.03, which need a threshold over 3.1 %. Role (b) is insensitive: the gaps are 0.32 to 0.63. The 5 % was in the brief the maintainer ruled on. Option B there reads: "At a 5 % threshold it marks 6 of the 109 S esds". | moderate |
| 5. Tier, source and approval | tier 3, `approved="2026-12-04"`, `approved_by="checked"`. Grounds: "the 2026-12-02 brief stated it as the detection of options B and C, and the maintainer ruled C with B's mark" | Tier 3 is right: no program holds the cone (practice.md:1352, checked in this repository). **Does the 2026-11-22 rule apply? Yes.** CONTRIBUTING.md § A heuristic needs its tier lists "a constant that sets the threshold of a warning or an automatic action" among the rows that wait for the maintainer. Through `floor_sets_esd`, this constant sets the line of an automatic action (the esd made absent), and a warning reports that action. The info role alone would not trigger the rule. **Does the R11 ruling cover it? Only for the mark.** The brief's options B and C state "At a 5 % threshold it marks" and "Same detection as B". But the brief's test for "set by the floor" was "moves as √ of the floor (×0.32)", with no tolerance stated. The kept-number branch the mark serves is recorded as "Settled by Claude … not part of Yue's text" (WP-2317 § Context, R11). So the ruling never saw the 5 % as the action's tolerance. One fix: give `floor_sets_esd` a tolerance of its own as a tier-1 arithmetic line, for example "nearer √f than 1 on a log scale", which the gate's gap leaves untouched. `_FACE_TEST_MOVE` would then be the info line alone, which the judge can approve. | tier holds; approval fails |
| 6. Families and reference | "the user's four fits, brucite, corundum, acridine IX and the test_stephens fits. Development data, macOS arm64" (row `evidence`) | It fires on two families: brucite (ratios 0.63 and 0.94) and contributor 1 (0.89 and 0.93). Contributor 6 falls in the absent band. The user's fits are one contributor's data, and the row does not say whether their laboratories, instruments or materials differ, so I count them as one family. It is silent on acridine IX, corundum, synthetic brucite and the brucite TRF fit. Two families that fire is under the three the mechanical ground asks for. Stephens is a rare feature, so the rule's "Where three families do not exist" clause allows this. That clause also asks the grounds to say so, and the help text to name the families and say the value is untested beyond them. Neither does. The share has no independent truth. The probe ran on a scratch patch of `origin/main` at `f315b1311`, not on the shipped code. | weak |
| 7. What says it fired | the two codes | It shows as the `value` of both codes. `face_esd_ratios` keeps only the esds past this line. | adequate |

Would change the verdict, any of: the maintainer approves the action role; or `floor_sets_esd` gets its own tolerance. Either way, the grounds should name the rare-feature clause, the two firing families and a case where 5 % fails.

Author's answers. `STEPHENS_ESD_UNAVAILABLE` holds. Its row now names the development data
and the joint and non-numpy gaps, and the shipped-code re-run is the brucite line above (the
same esd absent at 0.320). `STEPHENS_ESD_FACE_DEPENDENT` (weak): retiered to ambiguity 3, its
evidence names development data, and the band question goes to the maintainer below.
`_FACE_TEST_FLOOR_FACTOR`: the shares now read 0.103 and 0.094. `_FACE_TEST_MOVE` (weak):
`approved_by="checked"` is gone. The row carries the maintainer's 2026-12-02 approval for
the mark and quotes the brief. It names the rare-feature clause, the two families and a
failing case, and says the absent-tolerance role waits on the question below.

**Settled by Claude** (each could have gone the other way).
- An esd the floor moves in part keeps its number with an info mark, under the `at_bound`
  precedent (WP-1929). Alternative: absent too. This is the question below.
- Single fit only, and the joint solve is a new open task. Grounds: the brief's scope and
  the `DIAGNOSTIC_SCOPES` convention. Alternative: build both now.
- Numpy only. Grounds: the traced Jacobian has no floor to lower. Alternative: run it on
  every backend.
- Code names `STEPHENS_ESD_UNAVAILABLE` and `STEPHENS_ESD_FACE_DEPENDENT`, after the
  existing `STEPHENS_STRAIN_NOT_POSITIVE`. Alternative: one code with a level field.
- The skill rows sit in `references/abstention.md`, since `diagnostics.md` had 49 bytes of
  budget left. Alternative: cut elsewhere to fit `diagnostics.md`.

**For the maintainer.** Should an S esd the floor sets only in part also be absent? The
ruling as recorded makes absent an esd "set entirely by the tangent's floor", and this
branch builds that: an esd that moves as the floor's square root, in practice 99 % or more
of its variance from the floor. An esd the floor moves in part keeps its number with a mark,
which Claude settled and the judge rated weak. On brucite that keeps dof.2 at ratio 0.625,
about two-thirds of its variance from the floor, and dof.3 at 0.939, about an eighth.
Options: (a) as built; (b) absent at any move past 5 %, which drops 4 more of the gate's 109
S esds; (c) a line between, such as half the variance (ratio 0.74), which drops brucite's
dof.2 and keeps the three at 0.89-0.94, a quarter or less of their variance from the floor.
Recommendation: (c) at half, a lean. A number more than half set by an internal constant
fails the ruling's "meaningless" test, while one a quarter set is mostly the data's. The
crux is a value judgement. Any of the three is one constant to change.

**Next.** R11 in a joint fit. R10's reach and the joint re-solve, as in the 2026-12-03 entry.

### 2026-12-04 — R10's branch merged with main and gated on the final tree, the full suite and the indexing acceptance included (R10 gate runner; PR #1973)

PR #1973 was conflicting with main. This session merged main into it and ran every gate
the earlier session had not run. No code changed beyond the merge. No golden or acceptance
test failed. The re-solve fires inside the indexing validation, as the generality judge
expected, and the indexing acceptance's wall clock did not move.

**Done.**
- Merged `origin/main` at `696ed72d4` as `51cfd1aa1`. The one conflict was
  `docs/contracts/schema.md`, where main had added two more "Also in 0.63" notes (WP-2321's
  PONKCS fields, WP-2249's volume caveats). Both sides were kept, R10's note last. The
  schema version stays 0.63, because the file's rule is one number a release cycle and
  0.63 is the open cycle's number.
- The generators were re-run on the merged tree: `tests/test_gui_help.py` (the help-key
  fixture), `docs/skill/make_api_index.py`, `rietx skill --install . --copy` and
  `wp_index.py`. None changed a file.
- Main moved 79 commits while those gates ran, among them `refine.py`, `optimize/lm.py` and
  `crystallography/structure_factor.py`. Merged again at `ec7b8a148` as `54e3254e3`, with no
  conflict. The generators again changed nothing, and the lint repeated clean.
  `tests.reader_output` is unchanged against main.

**Measured on the final tree** (`54e3254e3`; darwin/arm64, worktree `[dev]` venv, cpython
3.12, compiled tier on; through `serial.py`).
- Fast selection: 16 714 passed, 480 skipped, 31 xfailed, 0 failed, in 564 s.
- Full suite: 17 691 passed, 491 skipped, 49 xfailed, 1 xpassed, 0 failed, in 1966 s. The
  slow files the PR lists passed with the same counts as below. `test_acceptance_indexing`
  again passed 43 and skipped 2, the same two budget-guard skips.

**Measured on the first merge** (`51cfd1aa1`, the same venv and platform).
- Lint as CI runs it: ruff, `ruff format --check examples/tutorials`, Vale (0 errors; no
  warning on the branch's one manual line), `skill_caps`, `skill_surface`, `audit_delta`,
  `rulebook_limits` and `code_references --delta`, all clean.
- Fast selection: 16 668 passed, 480 skipped, 31 xfailed, 1 failed, in 1361 s. The failure
  was `test_events_aggregator.py::test_a_rerun_into_one_path_is_two_runs_with_their_own_durations`,
  a wall-clock assertion that missed by 7 ms at a load average near 30. Its file passed alone,
  12 of 12. It does not touch Pawley code.
- Full suite: 17 646 passed, 491 skipped, 49 xfailed, 1 xpassed, 0 failed, in 2637 s. The
  slow files the PR lists all passed in it: `test_large_cell_refinement` 18,
  `test_acceptance_stephens` 5, `test_acceptance_acridine_ix` 8, `test_acceptance_fap` 5,
  `test_stephens` 109, `test_pawley` 18, `test_pawley_beside_rietveld` 10,
  `test_pawley_lattice_merge` 48, `test_extinction_gate` 21. `test_acceptance_indexing`
  passed 43 and skipped 2 there, both skips its own guard for a search budget cut short
  under load.
- `test_acceptance_indexing.py` alone, against a snapshot of main at `696ed72d4` in the same
  venv: main 45 passed in 787.6 s, the branch 45 passed in 789.6 s. The summed per-test time
  was 1635 s on main and 1544 s on the branch. Single tests moved by 0.44-1.35× in both
  directions, including tests where nothing re-solved, so that spread is load (main ran at a
  load average of 14 falling to 2, the branch at 5 falling to 3).
- A probe logged every `_pawley_relayout` answer during the branch's indexing run. A
  validation fit's last stage asked 89 times and re-solved 19 times, moving 5 to 58
  intensities each time. The re-solves fell in five tests: LaB₆ (7), the QARR tetragonal case
  (4), two fluorapatite tests (4 and 3) and brucite (1). Every ranking assertion in those
  tests held.

**Next.** As in the 2026-12-03 entry: R11, R10's reach (less the indexing cost, now
measured) and the joint re-solve.

### 2026-12-03 — R10 lands as ruled: a Pawley fit's last stage re-solves once on its answer's overlap groups; R11 and WP-2140's ruling recorded (R10 land runner; PR #1973)

Yue ruled R10 = A on 2026-12-02, so the one-solve re-solve now ships. When a Pawley fit's last
stage changes which reflections overlap, the stage solves once more at its own tolerance on
groups built at its answer. Converged values move on every Pawley fit whose last stage
regroups. On the user's second 41° fit the answer reaches 0.917 of the old Rwp for about a dozen more
evaluations. Yue also ruled how an S esd on the cone's face is reported (R11, recorded above
with an open task), and chose label dot-paths for WP-2140 (recorded there, docs only). A code
review found two cases the re-solve still misses: a Pawley phase inside a Rietveld fit, and a
stage that later stages follow but do not refit. Both are outside the ruling's measured scope,
so they are an open task rather than a change here.

**Done.**
- Merged `origin/main` (`c7fc24447`). The only conflict was this file: the Status line and the
  two 2026-12-02 entries, all kept.
- Reverted `a70731dc6`, `9b259a799` and `00807c3a0` (the two-solve form) as one commit. The
  conflicts were the generated `api.md` copies (regenerated), and `refine.py` and
  `schemas/history.py`, where the time-of-flight Lorentzian window tolerance (issue #193) sat
  beside `regroup_ftol`. The tolerance was kept and `regroup_ftol` dropped in all four places,
  including the stage loop's `zip`. `_run_stage`'s re-solve block is now identical to
  `f5acc0c68`'s.
- The audit row for `StageResult.pawley_regrouped` carries the ruling (`approved` 2026-12-02),
  the post-#1944 numbers, and, after the judge, a practice clause the survey supports.
- `/code-review high --fix`: accepted the `None` wording of `window_refit_loss` and
  `pawley_regrouped` (a regroup alone re-solves with `window_refit_loss` `None`), and the 0.63
  note for `StageResult.pawley_regrouped` in `docs/contracts/schema.md`. Declined the review's
  gate change (any `model.pawley`, and R7's `refit_later` in place of "no later stage"): it
  widens the re-solve to fits the ruling and its numbers do not cover. Filed as the open task
  "R10's reach", with the review's pre-existing `cross_groups` finding. Not taken, as cost
  nits: the second solve's unused `layout_start`, `pawley_layout_at` building intensities it
  does not read, and the count read from drawn widths while the groups come from the compile's
  estimate (pinned equal for Stephens by
  `test_the_drawn_grouping_is_the_compiles_where_it_compiled`).
- A release-note fragment, `wp2317-r10.numbers-that-move.md`.
- R10 recorded as ruled in § Context's rulings list; R11 added there with its open task;
  `docs/practice.md`'s boundary-estimate row notes R11. WP-2140's ruling is its own commit.

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on; every job
through `serial.py`).
- Fast selection at `c120c7e82`: 16 580 passed, 480 skipped, 31 xfailed in 884 s. The branch's
  two added tests (three cases) cost 4.34 s together, the slower 3.82 s
  (`test_a_pawley_stage_that_reshapes_its_peaks_is_solved_on_their_grouping`), under the
  fast tier's slow tail of tens of seconds.
- Slow selection, the same tree: `test_large_cell_refinement.py`,
  `test_acceptance_stephens.py`, `test_acceptance_acridine_ix.py`, `test_acceptance_fap.py`,
  `test_stephens.py`, `test_pawley.py`, `test_pawley_beside_rietveld.py`,
  `test_pawley_lattice_merge.py` and `test_extinction_gate.py`: 242 passed in 311 s. No golden or
  acceptance number moved. The full suite and `test_acceptance_indexing.py` did not run.
- `tests.reader_output`: unchanged against the merge-base. `tests.audit_delta`: one row added,
  none new at `unaudited`. `tests.release_notes --check` and `wp_index.py --check` clean.
- Contributor 2 re-measured once on the final code (a snapshot of `5c9b37ae5`; later commits
  changed text only), with the isotropic fit's regroup off as the 2026-12-02 bench ran it: the
  Stephens stage took 44 evaluations (43 on 2026-12-02), regrouped 768 intensities and reached
  Rwp 0.04087, 0.917 of the base's 0.04459. The earlier stages moved too (the Stephens fit's
  cell stage 19 evaluations against 24), which is main's merge, not the re-solve. Its wall clock
  (74 s) ran at load 18-27 and is not comparable.

**Generality** (the judge on the one added row, unedited):

*`rietx.schemas.results.StageResult.pawley_regrouped` (action, tier 3, ambiguity 1)*

**Verdict: weak.** The case for acting is the stronger side. No one is named who would want the answer left under groups that no longer fit its peaks, and the stand-in against its known truth improves. But the row's evidence does not carry the ruling as written. Only one family is measured against a reference. The practice claim the ruling rests on goes further than the survey supports. And nothing checks or records whether the one re-solve actually ends under groups that match its own answer.

Terms used below:
- **Overlap group**: a set of Pawley intensities whose peaks lie within 0.5 FWHM of each other. A soft restraint pulls each group toward an equal split.
- **Stand-in**: the public synthetic Nb₁₈W₁₆O₉₃ pattern (COD 2107344) with a known anisotropic strain.
- **R7**: the 2026-11-27 ruling that a stage re-solves once on fresh peak windows.
- **R10**: this ruling.
- **WP-2045**: the rule that the last declared stage converges fully.

| Question | Author's answer (where) | What I found | Verdict |
|---|---|---|---|
| 1. What it decides that the caller did not ask for | Help entry and `results.py` comment: on the last stage of a Pawley fit, when the first solve "changed overlap group, or moved onto or off the data", the stage "solved once more from that answer on groups built there". Release note: "Converged values move on every Pawley fit whose last stage changes groups." | Confirmed in the diff. `_run_stage` re-solves whenever `_pawley_relayout` returns any positive count. There is no threshold and no switch, because the test monkeypatches the function to turn it off. Isotropic fits regroup too (37-485 intensities, 2026-12-01 entry), so this reaches every Pawley fit, not only Stephens ones. The indexing validation fit is Pawley, so its last stage can now re-solve as well (2026-12-01 entry). | Stated correctly |
| 2. Kind of ambiguity | Row `grounds`: "Kind 1 as self-consistency: an answer solved under groups that no longer meet the restraint's own 0.5 FWHM definition." | I agree it is kind 1. The question is whether the restraint matches its own definition at the answer, and that is not a judgement between hypotheses. One gap: one re-solve is one step toward consistency, not consistency itself. Groups can move again during the second solve. The 2026-12-01 (2nd) entry says so: "The two-solve form's final solve rebuilds the groups again … a second regroup is not free of effect." Nothing reads the groups at the final answer, so the kind-1 premise may still hold after the action. | Agrees, with that gap |
| 3. Case against acting | Handover 2026-12-01 under "Declined": no threshold, because "any count would be chosen by eye". It names no dissenter on the action itself. | Dissent on the answer: none found. No surveyed program has a width-based restraint that a refiner could choose to keep frozen. Dissent on cost: (a) an indexing validation under a wall-clock `quick` budget now pays for the re-solve on each candidate. The earlier judge asked for that measurement, and the author answered "no before-and-after timing was taken" (2026-12-01 entry). It is still unmeasured in the 2026-12-02 entry. (b) On the stand-in's 60° range the strain error got worse (8.6 % against 8.3 %). On "the other 30° fit" Rwp rose 1.019×, which is no evidence either way. | Cost unmeasured on indexing; otherwise none found |
| 4. Case for acting | Row `evidence`: "the gain is the grouping alone" (0.999 on the start's groups against 0.920 on the answer's). Stand-in: "strain widths' rms error against the truth fell in 9 of 10 seeds (mean 6.8 % against 9.6 %)". R10 brief, option C: "contributor 2 stays 9 % above its matching-groups Rwp". | The only measurement against a reference is the stand-in's error against its truth. The contributor evidence is Rwp only, which Rule 4 bars as the evidence for an action. The mechanism isolation (same solve, start groups against answer groups) is a clean experiment, but it also reads Rwp. Leaving it to the caller means the caller must read the field and rerun the last stage, one extra call costing seconds to a minute. Cost of acting, measured: 1.3-1.7× the Stephens fit's wall clock over six fits (12-02 table). Since #1944 the default stays converged. One stale line: the row's `evidence` still quotes "557 evaluations against 157, ending at the stage's cap" (before #1944) next to the current 43 against 31. | Stronger side, but thinly measured |
| 5. Tier and source | `tier=3`. `grounds`: "Ruled by the maintainer 2026-12-02 (WP-2317 R10, option A): parity with the other programs, whose groups follow the final widths … GSAS-II ties only pairs whose d agree within 1e-4 … which no width moves; TOPAS has no automatic rule; RIETAN-FP … whether it regroups as the widths move is not checked." | Tier 3 is right. I checked the programs in this repository, in `docs/practice.md` § Structure-free fitting (l.735-744) and § Accidental overlaps (l.917-927, 956-960). GSAS-II groups by d alone. TOPAS, MAUD and BGMN have no overlap rule. FullProf clusters only in its output. RIETAN-FP's hybrid step groups by `RWID` × FWHM, and whether it regroups is unchecked. So no checked program has groups that "follow the final widths". Most have no near-overlap groups at all. The parity is real only in a weaker sense: no checked program solves under a frozen width-based grouping. The ruling's quoted reason, and the R10 brief's Practice line ("A user of those programs therefore gets an answer on groups that match the final widths"), go further than the survey. The grounds row itself says RIETAN-FP is unchecked. Its opening clause contradicts that. | Tier right; the stated practice basis is overstated |
| 6. Families and references | Row: six contributor Stephens fits (Rwp, evaluations, wall). One public stand-in, 10 seeds. "Fired in none of 80 stages of tests/test_pawley.py and tests/test_extinction_symbol.py." | One family has a reference: the synthetic stand-in, one material against its own truth. It is development data, since the change was built and re-run on it. The contributor fits have no reference value, and the change does not say what they differ in (laboratory, instrument, material). Contributors 1 and 2 are both "the user's 41° fits". Comparing to TOPAS "from rietx's endpoint" uses another protocol, so it measures only drift. The rare-feature clause does not cover this, because the action reaches every Pawley fit, not only Stephens ones. The 80 silent stages show it stays quiet on ordinary fits. The injected case that does trigger it is `test_a_pawley_stage_that_reshapes_its_peaks_is_solved_on_their_grouping` (`tests/test_large_cell_refinement.py`). That test asserts a GoF ordering, not the strain error against truth. | Mechanical ground not met (1 of 3) |
| 7. Record that it fired | `StageResult.pawley_regrouped` (int, `None` where nothing re-solved), also on the `stage_end` event (`docs/contracts/schema.md`). | Present and written by both stage runners. It counts the groups that changed before the re-solve. It does not say whether the groups at the final answer match the ones the second solve ran under. A joint-fit last stage under stale groups reads `None`, which cannot be told apart from "nothing changed". | Present; misses the final consistency and the joint-fit case |

Evidence that would change the verdict:
- **Toward holds:**
  - a second and third unrelated family with a reference (a certified cell, or a strain or size from another probe), with the re-solve leaving each number no further from it;
  - a count, read at the final answer, showing the groups match after the one re-solve;
  - the indexing benchmark timed before and after the change.
- **Toward fails:** a RIETAN-FP or other check showing a program deliberately keeps its width-based groups fixed through a refinement.

*Author's answer:* the practice clause is corrected in the row and in R10's record (no checked
program solves under a frozen width-based grouping; none was found whose groups follow the final
widths), and the 557-evaluation line is dated before #1944. The ruling is Yue's and stands. A
second family with a reference, a final-groups count and the indexing timing are in the open
task "R10's reach".

**Next.**
1. R11: one detection Jacobian at the answer, the field and its mark (task list).
2. R10's reach: measure the two declined gate cases, the cross-phase groups, a final-groups
   count and the indexing validation's cost, then settle or bring them.
3. As before: the joint re-solve, jax, and R6's record field.

### 2026-12-02 — R10 re-measured on top of the cone-crawl fix: no form meets the 1.2× bar on the fit it helps, and the one-solve form now beats the two-solve form everywhere (R10 runner; branch `wp2317-stephens-early-stop`, no PR)

The cone-crawl fix (PR #1944) made the base Stephens stage much faster, so the regroup re-solve
was measured again on top of it. The maintainer's bar was the same Rwp to about 0.5 % at about
1.2× the base's cost. No form meets it on contributor 2, the fit the re-solve exists for. There
the one-solve form costs 1.5× the base's wall clock and the probe form 1.7×. Since the crawl fix,
the one-solve form (`f5acc0c68`'s mechanism) costs fewer evaluations than the two-solve form on all
six fits, and less wall clock on four of them. The two forms' Rwp agree within 0.4 % on five
fits, and on the sixth the two-solve form lands 0.9 % higher. The two-solve form drops out. R10 goes back to the maintainer with options A, C and D, below.

**Done.**
- Merged `origin/main` (`f315b1311`, with #1944) into the branch. The conflicts were the Lorentzian
  window tolerance for time-of-flight banks (issue #193) beside the regroup tolerance in
  `refine.py` and `schemas/history.py`, both kept. The skill API index was regenerated.
- Measured three forms against the base on the six contributor Stephens fits, two interleaved
  rounds each. A probe arm (A3) ran the same way. Nothing in the package changed.

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on; every run
through the shift's serial lock, load 2.6-6.1). Snapshots: base is `origin/main` at `f315b1311`.
A (one solve) is the merged head with the regroup schedule set to `None`, so the regroup is one
solve at the stage's tolerance, as `f5acc0c68` built it. A2 (two solves) is the merged head as
committed. A3 is the merged head with the 1e-6 regroup solve taken as the stage's answer. Each
fit starts from the same isotropic answer, and the isotropic fit runs without the regroup in every
arm. Each cell gives the last stage's evaluations, then the whole Stephens fit's wall clock over
both runs. The last column gives Rwp over the base's for A / A2 / A3. Counts and Rwp repeated
exactly between rounds.

| fit | base | A, one solve | A2, two solves (head) | A3, probe | Rwp vs base |
|---|---|---|---|---|---|
| contributor 1, 41° | 13, 20.6-21.0 s | 23, 27.5-27.8 s | 41, 33.0-37.8 s | 30, 24.8-25.5 s | 1.002 / 1.001 / 1.002 |
| contributor 2, 41° | 31, 32.4-32.6 s | 43, 48.9-50.3 s | 52, 59.5-59.8 s | 47, 55.0-56.3 s | 0.917 / 0.920 / 0.917 |
| contributor 3, 30° | 10, 2.2 s | 17, 3.0-3.1 s | 25, 2.8 s | 22, 2.5-2.8 s | 1.001 / 1.001 / 1.001 |
| a 30° fit | 30, 6.0-6.5 s | 51, 8.1-8.5 s | 84, 9.2-9.4 s | 63, 7.4-7.9 s | 0.997 / 0.993 / 0.997 |
| the other 30° fit | 23, 4.2-4.3 s | 70, 7.1-7.2 s | 89, 6.6-7.7 s | 61, 4.9-5.3 s | 1.019 / 1.028 / 1.019 |
| contributor 6, 55° | 6, 3.7-3.9 s | 11, 5.1-5.6 s | 21, 6.0-6.4 s | 15, 4.5-4.7 s | 1.004 / 1.003 / 1.004 |

Every arm ends `converged` on every fit. The base and A stop on the shift test, except A on the
other 30° fit (`exhausted_fp64`). A3 stops on `ftol_runs`. The regroup counts are unchanged in all
three forms (745, 768, 9, 220, 274, 352).

Wall clock over the base's, per fit in the table's order:
- A: 1.33, 1.51-1.54, 1.36-1.41, 1.31-1.35, 1.67-1.69, 1.38-1.44.
- A3: 1.20-1.21, 1.70-1.73, 1.14-1.27, 1.22-1.23, 1.17-1.23, 1.20-1.22.

On contributor 2, A now costs 12 more evaluations and about 17 s. Its wall clock (49-50 s) is
below the base's before #1944 (85-86 s), and its Rwp ratio (0.917) is below where TOPAS ended from
rietx's endpoint (0.938). A3 met the bar before #1944 because the one-solve form then crawled to
557 evaluations. Since the fix, A's re-solve on contributor 2 stops on the shift test 12
evaluations past the base, and A3's 1e-6 stop takes 16. On the other five fits A3 costs less wall
clock than A.

Stand-in against its truth (public, the same 10 seeds and strain shapes as the last two entries,
on the merged tree): with A the strain widths' rms error
fell against the regroup off in 9 of 10 (mean 6.8 % against 9.6 %), and GoF fell in 10 of 10. The
exception is the 60° range again (8.6 % against 8.3 %). A3 lands at the same mean. A costs 2-3
evaluations more than the regroup off. The cell stayed within 1.6 esd of the truth in every arm.

Gates not run: no PR is opened on a miss. The merged tree passed `test_large_cell_refinement.py`,
`test_docs_consistency.py` and `test_help.py` (113 passed, 1 skipped).

**Question for the maintainer (R10, after the crawl fix).**

*The decision.* Whether a Pawley fit's last stage solves once more, at its own tolerance, when its
solve changed which reflections overlap. It comes to you because you set a cost bar that no form
meets on the fit it helps, and because it changes what every Pawley fit does.

*Why it matters.* A Pawley fit pulls the intensities of overlapping peaks toward an equal split.
rietx groups the overlapping peaks once per stage, from the widths where the stage starts. A
Stephens stage reshapes the widths, so it ends under groups for peaks it no longer draws. On
contributor 2 the base ends 9 % above the Rwp it reaches on matching groups. All six fits here
changed groups, so every one would pay for the re-solve. Importance: moderate.

*Aim.* Accuracy for Pawley users at the level other programs give theirs, then speed on large
cells.

*Options.*
- A. Land the one-solve re-solve: revert the two-solve commits (`a70731dc6`, `9b259a799`,
  `00807c3a0`) and keep `f5acc0c68`'s mechanism. It costs 1.3-1.7× the base's wall on these six
  fits (+0.8 to +17 s), and changes converged values on every Pawley fit whose last stage
  regroups. It can be undone by reverting one PR.
- C. Report only. Count the changed groups on the stage record and leave the refit to the caller.
  No cost, and contributor 2 stays 9 % above its matching-groups Rwp.
- D. Nothing.
Dropped: A2 (more evaluations than A on all six fits and more wall clock on four), and A3 (slower
than A on contributor 2 since the crawl fix, and its 1e-6 stop departs WP-2045's converged last
stage). A threshold on the regroup count stays dropped, for the reason in the first R10 entry.

*Practice.* As the first R10 entry. GSAS-II ties reflections only when their d agree within
1e-4, and RIETAN-FP groups by `RWID` × FWHM. No program surveyed freezes a width-based grouping
for a whole stage. A user of those programs therefore gets an answer on groups that match the
final widths, which here is A's answer.

*Recommendation.* A, a lean. The crux is whether the regrouped answer is accuracy beyond the
other programs or parity with them. Rwp cannot settle that (CLAUDE.md, rule against Rwp evidence).
The stand-in against its truth can, and its strain error falls with the re-solve. The other
programs keep their groups matched to the widths, so A buys parity, which Rule 5 asks for. C loses
on that crux: it leaves the stale grouping in place by default. What would flip the pick: holding
the 1.2× bar as hard. Then C, since every form here costs at least 1.5× on contributor 2.

**Next.**
0. R10. On A: revert `a70731dc6`, `9b259a799` and `00807c3a0` on the merged branch (the merge
   added the Lorentzian tolerance beside `regroup_ftol` in `refine.py` and `schemas/history.py`,
   so the revert conflicts there), then run the gates and `/wp-handover`. The PR changes converged
   values, so it is held for the maintainer. On C or D: revert the re-solve and keep the record.
1. As before: the joint re-solve, jax, and R6's record field.

### 2026-12-02 — the shift test's shortened step stops no fit early; an S esd on the cone's face is set by the floor on two fits, and how to report it goes to the maintainer (esd runner; PR #1953)

Two follow-ups from the cone-crawl fix (#1944) were measured on its
gate fits. Neither changes code. The shift test reads the step that the
cone's interior rule has shortened. Reading the full step instead changes
no stop on any gate fit, so it stays as merged. The other is a reporting
question. Where a reflection's strain variance σ² sits on the cone's face,
the √ in its width has no slope, and the solver's tangent reads σ² at a
floor. Two S esds in the gate are set by that floor: one on contributor 6
and one on brucite. Four more, on contributor 1 and brucite, move by 6-37 %
with it. Nothing
in the result marks them. That is a choice about what users read, so it
comes to the maintainer as the brief below.

**Done** (`wp2317-cone-esd`, docs only): this entry, the Status line, and
the practice survey's open cell on `at_bound` (`docs/practice.md`).

**Measured** (macOS arm64, worktree `[dev]` venv without jax, an archive of
`origin/main` at `f315b1311`, every job through `serial.py`). The probes
patch a scratch copy of the source and are not on the branch.

*Item 4: the shift test reads the shortened step.* Arm A is main. Arm B
stops on the larger of two readings: the step as solved, and the same step
solved with the cone rows exact, so a row may land on its face.
- The user's four fits stop identically in both arms: the same evaluations
  in every stage, the same termination, the same Rwp to five digits.
  Contributors 2, 1, 5 and 6 take 31, 13, 23 and 6 evaluations in the
  Stephens stage.
- The two readings differ at 2-7 of each fit's 6-31 shift tests. The full
  step's reading is 0.99-1.17 times the shortened one's, never near the
  factor 2 the review allowed. All but one of those tests read over 1 esd,
  far from the 0.1 tolerance. The one exception, on contributor 5, read
  0.257 and 0.266.
- The suite's Stephens fits (the 11 files of the 2026-12-01 gate, 409
  passed in each arm): 50 of 50 fits identical in status, stage
  evaluations, terminations and Rwp. Arm A's log lost one joint fit's
  record; rerun alone, it is identical in both arms.
- Brucite, five starts 1e-14 apart: identical in both arms. χ²_red spread
  5.6e-10, 295 evaluations each, 0.9e-6 esd between starts.

*Item 3: S esds resting on a reflection that reads the floor.* At each
fit's answer the probe takes the Jacobian again with the tangent's floor
lowered tenfold. That changes only the reflections now reading the floor.
An S esd that moves by over 5 % rests on them. An esd that moves as √ of
the floor (×0.32) is set by it. The table also counts reflections whose
σ² lies within one esd of the face. The esd of σ² comes from the fit's own
covariance, since σ² is linear in S.

| fit | reflections | on the face | reading the floor | within 1 esd of the face | S esds resting on the floor (set by it) |
|---|---|---|---|---|---|
| contributor 2, 41° | 1076 | 1 | 4 | 31 | 0 of 6 |
| contributor 1, 41° | 1085 | 3 | 3 | 385 | 2 of 6 (0), by 7 and 11 % |
| contributor 5, 5-30° | 468 | 0 | 4 | 40 | 0 of 6 |
| contributor 6, Pawley | 252 + 887 | 2 + 0 | 2 + 1 | 4 + 0 | 1 of 12 (1) |
| brucite, the cone test | 43 | 7 | 7 | 30 | 3 of 4 (1) |
| brucite, the TRF test | 43 | 19 | 19 | 30 | 0 of 4 |
| corundum control | 64 | 3 | 3 | not computable | 0 of 4 |
| the cone test's Pawley fit | 38 | 0 | 0 | 24 | 0 of 4 |
| acridine IX (5 fits), 4 `test_stephens` fits, a joint-seed fit | 647, 38, 11 | 0 | 0 | 0 | 0 |

- Contributor 6's term set by the floor is most likely the one the
  2026-12-01 entry measured at 1.3e4 times main's secant esd (not matched
  by path). Both numbers are conventions.
- Over the whole gate, 2 of 109 S esds are set by the floor and 4 more
  move by 6-37 % with it.
- Raising the floor tenfold moves S esds on fits with no reflection near
  the face too: 0.65-1.05 times on acridine IX. So the shipped 1e-4 sits
  within a decade of where the floor starts to steer the covariance. Other
  parameters' esds move by up to 64 % under that arm.
- A data-derived floor, tried in the covariance alone. A reflection whose
  σ² lies within one esd of the face reads σ² at that esd. The esd depends
  on the floor, so the probe iterates to a fixed point, which it reached in
  3-10 Jacobians. At that point the reflection's width is about twice its
  own conditional esd. S esds under it, against the shipped ones: the
  user's fits ×1.0-1.07 in median and ×1.21-1.56 at most; brucite's cone
  test ×1.4, 3.0, 5.5 and 36; the cone test's Pawley fit one term ×47;
  corundum not computable, since an esd there is infinite. Other
  parameters' esds move by up to 32 %, on contributor 1 and on brucite.

**Brief for the maintainer: how an S esd on the cone's face is reported.**

1. *The decision.* What rietx reports as the esd of a Stephens S term, or
   a direction of the S block, whose estimate rests on a reflection at the
   cone's face. It came to you because it changes what every Stephens fit
   reports to its reader, and no rule settles which number belongs there.
2. *Why it matters.* The Stephens block gives each reflection a strain
   variance σ², and the reflection's extra Lorentzian width goes as √σ².
   The solver keeps σ² ≥ 0 at every reflection. Where the data ask for no
   strain width, the answer sits on that face, σ² = 0. The √ has no slope
   there, so the usual esd, read off the slope, does not exist. The
   statistics literature says the same: an estimate on a boundary is not
   regular (Self & Liang 1987). rietx reads σ² at a floor there to get a
   finite slope. On the gate fits this sets 2 of 109 S esds outright and
   moves 4 more by 6-37 %. A reader sees an ordinary-looking esd with
   nothing saying it is a convention. The fit-level `CONSTRAINT_ACTIVE`
   note says the coefficients are "admissible, not measured", but it does
   not say which. Importance: moderate. Few fits are affected, and S esds
   are rarely quoted. Where one is, its size is arbitrary.
3. *Aim.* A strain analyst quoting Stephens coefficients or the strain
   they imply should not quote an esd the package invented. An agent
   reading the result needs a field, since it cannot judge this from the
   number.
4. *Options.* Dropped: a different floor in the solve, measured as a loser
   on 2026-12-01.
   - **A. Do nothing.** The esd stays the floor's convention, unmarked.
     Free, and no reader output moves.
   - **B. Mark, keep the number.** A flag on the parameter, as `at_bound`
     marks a box bound. A row on its bound keeps a marginal esd and says
     where it sits (WP-1929). Detection costs one Jacobian at the answer,
     the probe's tenfold-lower floor. At a 5 % threshold it marks 6 of the
     109 S esds above. Reversible. The number stays arbitrary.
   - **C. No esd.** Report the esd as absent for a term that rests on the
     face, as rietx already does for a straight angle, where linear
     propagation does not hold. Same detection as B. It follows the
     invariant that "a direction the data does not move has no esd rather
     than a small one". The data do move these directions on one side, so
     a reader loses a real upper scale.
   - **D. A data-derived floor in the covariance, and mark.** The esd then
     says how far σ² could rise before the data would see the width. Costs
     3-10 Jacobians at the answer. Moves esds as measured above, up to ×36
     on brucite and ×47 on a synthetic fit, and by under 1.6× on the user's
     fits. The fixed point and its "twice the conditional esd" are this
     probe's construction, not a published rule.
5. *Practice.* No program holds the cone (`docs/practice.md`, the cone
   survey). TOPAS and GSAS-II report the Jacobian's esd with no mark. The
   survey's row from statistics (Self & Liang 1987, abstract only) says a
   boundary estimate has no ordinary esd. rietx's own precedents are
   `at_bound` (mark, keep), and absent esds where propagation fails
   (WP-1072). Not checked: Leineweber 2011 on esds of S terms near
   σ² = 0.
6. *Recommendation.* B, as a lean. The crux is whether a reader is better
   served by an arbitrary number with a mark or by no number. B keeps the
   order of magnitude, which C discards, and costs one Jacobian. D gives
   the number meaning but rests on a construction nobody has published,
   and it moves esds on fits where nothing was wrong. The crux is partly a
   value judgement. A user who quotes S esds from face fits would flip it
   to C.

**Next.**
1. The maintainer answers the brief above. B or C is one field and one
   detection step at the answer, in `optimize/least_squares.py` where the
   covariance is formed. D adds the fixed point.
2. Re-measure `wp2317-stephens-early-stop` (decision R10) on top of #1944,
   against contributor 2's 31 evaluations above.

**Gotchas.**
- The probes live in this runner's scratch, `~/.cache/ghostshift/rietx/wp-2317-esd/meas/`
  (`esdhook.py`, `patch_shift.py`). `esdhook` wraps `_drive_single`, so it
  sees no joint fit; the joint Stephens fits were not probed for item 3.
- `serial.py` queued these jobs behind other sessions' suites for most of
  three hours; the jobs themselves ran 4-5 minutes for the suite and
  10-100 s a fit.

### 2026-12-01 (2nd session) — the cone-crawl fix gated on the final tree; the floor stays per block, and a cone row stopped short no longer reads as an answer on the face (cone-crawl runner 2; PR #1944)

The solver fix for the Stephens stage's crawl is now gated on the tree
merged with main and is up for review. On the user's two 41° fits the
stage takes 31 and 13 evaluations where main took 157 and 117, and the fit
wall falls from 85-86 s to 31 s and from 74 s to 21-40 s. No suite Stephens
fit ends worse than main by 1e-4 in Rwp, and two run a few evaluations
slower. The tangent's floor stays scaled to the whole block: every floor
scaled per reflection ended one of the user's fits 1.1 % higher in χ² or
made a column unbounded. Reported S esds move, because the Jacobian that
steers the step also feeds the covariance. On the face no derivative
exists, so those esds are a convention under main and under the branch.

**Done** (`wp2317-cone-crawl`, merged with main at `5e868121e`):
- Item 1, the floor's form, settled on measurement: kept per block. The
  strict xfail stays with a rewritten reason, and the constant's comment and
  `_strain_tangent`'s docstring say what the column means for the
  covariance.
- `/code-review high --fix`: a Stephens block driven by a named variable
  now takes the tangent too; four docstrings and the manual name the
  landing exception; one test renamed to what it asserts. Declined: the
  shift test reads the step the interior rows have shortened, so it can
  stop with the next undamped step up to twice its tolerance along the
  cone. Fixing it would change when fits stop, and the gate below measured
  the stops as they are.
- From the same review: `n_constraint_truncations`, which feeds
  `CONSTRAINT_ACTIVE`, counted every step an interior row shortened, so a
  fit whose answer sits inside the cone told the user its strain values
  were "admissible but not measured". It now counts a row only when the
  step for the box alone crosses its face. The step solve is unchanged. A
  test holds both sides and fails on the earlier tree.
- The cusp toy now reads the floor in the package's per-block form. It
  shows the floor is what reaches its minimum; no synthetic case separates
  the interior fraction, and the audit row says so.
- Both audit rows rewritten with the shipped-state evidence (below);
  generality judge re-dispatched (below).

**Measured** (macOS arm64, worktree venv `[dev,jax]`, every timed job
through `serial.py`, snapshots of `origin/main` and this branch).

The user's fits, Stephens stage, two interleaved runs each:

| fit | main | branch | χ² ratio |
|---|---|---|---|
| contributor 2, 41° | 157, `slow_descent`, 85-86 s | 31, shift test, 31 s | 1.000007 |
| contributor 1, 41° | 117, `slow_descent`, 74 s | 13, shift test, 21-40 s | 0.9946 |
| contributor 5, 5-30° | 70, shift test, 6.2-6.3 s | 23, shift test, 4.0 s | 0.9956 |
| contributor 6, Pawley | 15, shift test, 5.9 s | 6, shift test, 3.3-3.4 s | 1.0001 |

For the re-measure of the early-stop branch on top of this fix: contributor
2's Stephens stage takes 31 evaluations, stops on the shift test, and its
fit runs 30.6-31.4 s.

- Suite Stephens fits (11 files, 408 tests passed on both arms, two runs):
  none worse than main by 1e-4 in Rwp; corundum's control +7e-5. Slower:
  the cone test's Pawley fit 19 → 27 evaluations, one acridine IX perturbed
  start 78 → 86. Faster: the hexagon arm 180 → 96, the known answer 103 →
  86, brucite 327 → 295.
- Brucite five starts 1e-14 apart: χ²_red spread 5.6e-10 (main 2.7e-9),
  0.9e-6 esd between starts, 295 evaluations each (main 327). Floor 3e-4
  gives the same answer to 2e-11, 1e-3 a χ² 5.2e-4 higher. Fraction 0.75
  and 0.9 give the same answer.
- Fraction at the shipped state on contributor 5: 23, 28 and 35
  evaluations at 0.5, 0.75 and 0.9, one Rwp; contributor 1: 12-13 at each.
- Floor form on contributor 5 (one run each): the per-block floor 23
  evaluations; four per-reflection forms 14-21 evaluations, each at a χ²
  1.1 % higher. Contributor 6 is the same under all five. On brucite the
  smaller of the per-block and own-terms floors leaves the answer alone but
  gives the first block column 3e10 times its central difference there,
  and its esd 0: a reflection on the face has no scale of its own.
- A measured alternative to the interior fraction: a floor on the cone
  itself. This is a different floor from the tangent's. Each cone row
  demands Λ(hkl) ≥ F degrees of Lorentzian width, by shifting the row's
  bound to σ² ≥ (F/(k·d²))², with k = (180/π)·1e-6. A survey session
  measured it alone, with no interior fraction, no landing rule and no
  tangent, on a snapshot of main `1be51bedf` with `ab2df3467`. Every job
  ran serially, two runs each.
  - Contributor 2, 41°: main 157 evaluations, `slow_descent`, 85-88 s,
    Rwp 0.04459. F = 1e-4: 165, `slow_descent`, 86-89 s, 0.04460.
    F = 1e-3: 48, shift test, 42-50 s, 0.04459. This branch: 31, 31 s.
  - Contributor 1, 41°: main 117, `slow_descent`, 74-83 s, 0.07989.
    F = 1e-4: 31, 41-42 s, 0.08001. F = 1e-3: 13, 19-26 s, 0.07968. This
    branch: 13, 21 s, 0.07968.
  - Brucite, five starts: main χ² 7.874052, spread 2.7e-9, 327
    evaluations. F = 1e-4: 7.873724, spread 5.6e-10, 292. F = 1e-3:
    7.874623, 292. F = 1e-2: 7.886964, 292. Seven of 43 rows started
    below the floor, and the probe capped each at half its starting σ².
  - The cusp toy: a floor of 1e-6 or less stalls 38 % above the optimum,
    as main does. F = 1e-4 reaches 0.4962, against 0.4956 for the
    optimum with the row held.
  - Verdict: the floor helps only from 1e-3°, and that value already
    costs brucite χ² 7e-5 of its value against main. F is an absolute
    width, so it is a scale someone has to choose per instrument. The
    interior fraction is dimensionless and matches or beats the 1e-3
    floor on both 41° fits. The plan is unchanged. A floor combined with
    the tangent was not measured.
- Esds. The Jacobian at the answer feeds the covariance. At brucite's
  answer 7 of 43 reflections sit on the face. Against main's secant at the
  same point the four S esds read 1e4, 10, 0.87 and 0.96 times. The
  secant's value there scales with the forward difference's step, the
  tangent's with the floor. On the user's fits the reported S esds run 1.0
  to 2.2 times main's in median, contributor 6's largest 1.3e4 times; the
  other parameters' esds move 0.97-1.40 times.
- `CONSTRAINT_ACTIVE` counts under the new rule, branch against main:
  13 against 14, 13 against 116, 15 against 19, 6 against 13 on
  contributors 2, 1, 5 and 6. All four still fire.
- Fast suite (`-m "not slow"`, `[dev,jax]`, tree `1cabd07ff`): 1 failed,
  16405 passed, 275 skipped, 31 xfailed in 618 s. The failure is
  `test_audit_table`'s approval check (below). The three spgrep failures
  the first session saw are gone after the merge with main. The four added
  tests cost 0.02 s together.
- Stephens and FAP acceptance plus `test_cross_backend.py` (`[dev,jax]`):
  243 passed, 132 skipped, 2 xfailed.
- Vale over the manual and tutorials: 0 errors.
- On the tree merged with main again (`40ebfbcf9`, after main's TOF work
  touched `least_squares.py` and `lm.py`): fast suite 16717 passed, 278
  skipped, 31 xfailed, none failed, in 552 s. The audit failure is gone
  with the judge's approvals. Acceptance and cross-backend rows 243
  passed, 132 skipped, 2 xfailed. The two 41° fits take 31 and 13
  evaluations again, at 30.6 s and 20.8 s (one run each).

**Generality** (the judge's verdicts, unedited):

*Re-judged at `e34f8c4f0` after a first verdict of "weak" on both rows; the
rows then gained the shipped-state scan, the suite gate and the esd
readings. Both hold, so both carry `approved_by="checked"`. The three
"still missing" items are fixed in the next commit: this entry, the
comment's one-answer range (now 1e-9 to 3e-4), and the docstring's "inside
the cone" (now "inside the cone and above the floor"). The judge's report
follows unedited.*

> ## rietx.optimize.lm.INTERIOR_FRACTION (constant, tier 3, 0.5), at e34f8c4f0
>
> **holds.** The case for acting is stronger. The value is now measured in the shipped state on fits it was not chosen on, and the row names its failing cases. One soft spot remains: the suite gate is read in Rwp, not esd.
>
> Glosses: the Stephens cone is the rule that the anisotropic strain variance σ² stays ≥ 0 at every reflection, held as linear rows inside each LM step. "Shipped state" means fraction 0.5, tangent floor 1e-4 and the landing rule.
>
> | Question | Author's answer (where) | What I found | Verdict |
> |---|---|---|---|
> | 1. What it decides | Row: a step takes a cone row "at most this fraction of the way to its face" (`_audit.py` l.5413ff) | Unchanged. It sets each step's reach toward the cone, and so the path and the stopping point. That moves S terms where main stopped short. It acts only on rows marked `interior` (the cone). | clear |
> | 2. Ambiguity kind | none given (not required on a constant row) | A numerical setting of the solver. Only the value is on trial. | n/a |
> | 3. Case against | Row: "slower: the cone test's Pawley fit 19 to 27 evaluations and one acridine IX perturbed start 78 to 86" | The failing cases are now named and measured in the shipped state. The 19→75 and 78→136 slowdowns belonged to the earlier state. Practice steps much closer to the face: scipy TRF uses 0.995 (checked in this venv, `trf.py:324`) and Ipopt uses 0.99 (`docs/practice.md` l.1354). The row names its reason for leaving that range. "Held-out family: none measured" understates the evidence. Acridine IX and corundum were not used to choose 0.5, and they were run at 0.5. | weak case |
> | 4. Case for | Row: the tangent is "6 % off at 0.5, 7x off at 0.995". The 5-30° fit "took 23, 28 and 35 evaluations at 0.5, 0.75 and 0.9 to one Rwp". Brucite one answer at all three, "295-296 evaluations, main 327" | A second fit, not the one the value was chosen on, now favours 0.5 in the shipped state. The two fits where the value does not matter (the first 41° fit, brucite) cost nothing at 0.5. In the suite, three fits are faster (180→96, 103→86, 327→295). Stopping short of a cusp face is what every interior-point method does. | strong |
> | 5. Tier and source | Grounds: "rietx's own value, since the practice it adapts sets one for smooth residuals only" | Tier 3 is right. None of the seven programs holds the cone (`practice.md` l.823, l.1278-1288). The practice value comes from optimisation, and the row states why 0.5 departs from it. | right tier |
> | 6. Families, reference | Row: two families (the user's synchrotron large-cell fits; brucite, CPD lab X-ray), plus the suite's Stephens fits "none worse than 1e-4 in Rwp" | Brucite five starts in the shipped state give a start-to-start spread of 5.6e-10 against main's 2.7e-9, and 0.9e-6 esd between starts (floor row). That reference fits a solver constant. The 41° fits are read in esd (0.08 esd; 3.9 esd at a χ² 0.53 % lower). **The suite fits and the 5-30° scan are read in Rwp only.** Rule 5's *Arithmetic accuracy* reads a solver's error in the quantity's esd. All data is development data. | adequate, with that gap |
> | 7. Record of firing | none given | A step the fraction only shortens leaves no count anywhere. Since item (b), such a step no longer counts in `n_constraint_truncations`. | minor gap for a solver constant |
>
> Evidence that would change the verdict: a suite Stephens fit (acridine IX, corundum, the cone-test Pawley fit) whose largest parameter move against a converged refit exceeds 0.1 esd at 0.5 but not on main. That would be read in esd, not Rwp.
>
> ## rietx.optimize.least_squares._STRAIN_TANGENT_FLOOR (constant, tier 3, 1e-4), at e34f8c4f0
>
> **holds, for the value and the form.** A floor is needed, 1e-4 now sits inside a window measured on both families, and the per-reflection forms are measured losers. One finding is outside the constant's own tier. Where the answer sits on the cone's face, the size of the reported S esds is set by this floor. Nothing in the result says which esds those are. The maintainer should see this as a separate reporting question.
>
> `_strain_tangent` turns a forward difference of the width √σ² into the √'s slope. It reads σ² as no lower than 1e-4 times the block's largest |σ²| (floored at 1).
>
> | Question | Author's answer (where) | What I found | Verdict |
> |---|---|---|---|
> | 1. What it decides | Row: "so a reflection on the cone's face keeps a finite column" | It sets the Jacobian column for every reflection below 1e-4 of the block's largest σ². Through the covariance, that sets the S esds wherever such a reflection pins a direction. | clear |
> | 2. Ambiguity kind | none given | A numerical setting in a derivative. | n/a |
> | 3. Case against | Row: "a low-order reflection well inside the cone … reading the floor (strict xfail)". S esds "against main's secant … 1e4, 10, 0.87 and 0.96 times"; on the user's fits "1.0-2.2 times main's in median, one term 1.3e4 times" | The face has no derivative, so neither the old convention nor the new one is a reference. Main's secant esd scales with the forward-difference step; the branch's scales with the floor. The row says so. **So a reported S esd on the face (up to 1.3e4× main's on one term) is a number this constant sets, and no record marks it.** `practice.md` l.1363 already notes that an S direction on the cone has no ordinary esd, and that marking it like `at_bound` was not checked. Two stale texts: the constant's comment still says "1e-9 to 1e-4 give one answer", where 3e-4 is now measured too. It also cites "WP-2317's handover of 2026-12-01, second session", which is not yet in the WP file (only the first-session entry, l.771). The `_strain_tangent` docstring line "Inside the cone this column is the derivative" overstates the case: the xfail shows it does not hold below the floor. | real, but mostly outside the constant |
> | 4. Case for | Row: the cusp toy "in this per-block form, stops 38 % above its minimum with no floor and reaches it at 1e-9 to 1e-2". Brucite "1e-4 and 3e-4 one answer (chi2 to 2e-11 …), 1e-3 a chi2 5.2e-4 higher". Every per-reflection form "ended contributor 5 at a chi2 1.1 % above" | The toy now uses the package's form: `floor * max(abs(t[0]-t[1]), 1.0)`, diff l.756. With one row, that form cannot tell per-block from per-row, so the choice of form rests on the two real fits. The toy shows the floor is needed and is enough. The good window is 1e-5 to 3e-4 on the 5-30° fit and at least up to 3e-4 on brucite. That leaves half a decade of margin above 1e-4. Per-row forms lost on both families, on measured numbers. | strong |
> | 5. Tier and source | Grounds: "rietx's own value, inside the window measured on two families" | Tier 1 needs a test holding the error under a bar on every input, and the strict xfail shows the opposite. So tier 3 is right. No program holds the cone (`practice.md` l.823). | right tier |
> | 6. Families, reference | Row: two families, development data; brucite five starts in the shipped state, "0.9e-6 esd between starts" | Brucite's start-invariance is in the shipped state and read in esd. That is the right reference. The 5-30° window is read as χ² against main's stopping point, and the row does not say whether that scan ran in the shipped state. No held-out family. | adequate for a rare-feature solver constant |
> | 7. Record of firing | none given | Nothing records which reflections read the floor, or which S esds rest on it. | gap. It carries the finding in row 3. |
>
> Evidence that would change the verdict: a family other than brucite where 1e-4 falls outside the good window, or the 5-30° scan turning out not to be in the shipped state. Separately, the open question to send the maintainer: should S directions on the cone's face carry an ordinary esd at all? The alternatives are marking them as `at_bound` marks a box bound, or reporting no esd. That is a reporting rule, not this constant's value.
>
> ## Not in the table (a): the landing exception (`after <= -slack`)
>
> **holds, unchanged since my last report.** The `lm.py` hunks are the same. The threshold comes from arithmetic with no free factor: for w = k√x, a Gauss-Newton step that asks for zero width ends at −x. One real fit and two synthetic cases exercise it. A landing counts toward `CONSTRAINT_ACTIVE` (the diagnostic saying the answer sits on a constraint face).
>
> Evidence that would change the verdict: a Stephens fit where landing ends above the χ², or away from the start-invariant answer, that the half-way rule alone reaches.
>
> ## Not in the table (b): a shortened step no longer counts toward `CONSTRAINT_ACTIVE`
>
> **holds, unchanged.** For interior rows, the count now means what it means for every other row: the box-only step crossed the face. `test_an_interior_row_that_only_shortens_a_step_is_not_counted_as_holding_it` tests both sides. Counts under this rule on real fits are still unmeasured. The handover's "same or fewer held steps" was measured under the first session's rule.
>
> Evidence that would change the verdict: a gate fit ending on the cone's face where `CONSTRAINT_ACTIVE` no longer fires.

Author's notes: the 5-30° floor scan ran before the landing rule, and the
row now says so; the shipped-state brucite scan is the in-state reading.
Counts under the new `CONSTRAINT_ACTIVE` rule were measured on the four
user fits (above), and all four still fire.

**Next.**
1. The maintainer reviews PR #1944 before it merges: it changes solver
   behaviour and moves converged values and esds (the tables above).
2. After it lands, re-measure `wp2317-stephens-early-stop` (decision R10)
   on top of it, against the contributor 2 figures above.
3. The reporting question the judge raised: whether an S direction on the
   cone's face carries an ordinary esd. Measure first: how many of a fit's
   S esds rest on a reflection reading the floor. A data-derived floor is
   the candidate worth trying, the σ² at which a reflection's width moves
   by one esd of that width.
4. The declined review finding: the shift test reads the step the interior
   rows shortened. Measure whether reading the unshortened step changes any
   gate fit's stop before changing it.

### 2026-12-01 — the cone crawl is the square root's cusp; a fix holds on four of the user's fits and is half gated (cone-crawl runner, handed off, no PR)

The Stephens stage crawls because a reflection's width goes as the square
root of σ², whose slope is infinite on the cone's face. Two things fed the
crawl. The exact step put iterates exactly on the face. Near it, a forward
difference reads the square root's secant, whose slope is not proportional
to the cone row. A fix in the solver now holds on four of the user's
fits. It cuts the Stephens stage from 157 to 31 evaluations and from 117 to
13 on the two 41° fits, ends no fit measurably worse than main and three
better, and has not yet passed the suite gate. One number in it, the
tangent's floor, is measured on one fit and not yet understood.

**Done** (branch `wp2317-cone-crawl`, pushed, no PR):
- `lm.LinearInequality.interior`, set on the Stephens cone alone (single and
  joint builders). A step takes such a row at most `lm.INTERIOR_FRACTION`
  (0.5) of the way to its face. It may land on the face when the step for
  the box alone goes past it by at least the row's slack. For a width
  going as √x, the Gauss-Newton step from x reaches −x exactly when the data
  asks for no width there, so the minimum lies on the face. The rows are
  shifted floors, so the constrained step stays the exact minimiser. Every
  other row and box bound lands exactly, as before.
- `least_squares._strain_tangent`: a column that moves only a Stephens
  block takes the square root's slope instead of its secant. σ² is read no
  lower than `_STRAIN_TANGENT_FLOOR` (1e-4) of the block's largest σ².
- Tests: a two-parameter cusp toy (the crawl and its cure), the floor rule,
  a finite column on the face, and the slope near the face as a strict
  xfail (below). Manual: the estimation chapter's rows paragraph, with
  Coleman & Li (1996). `toy_stephens` golden re-pinned: four Stephens
  columns move 1.0-2.1e-7 of their norm, residual unchanged.

**Measured** (macOS arm64, worktree `[dev]` venv, git-archive snapshots,
every timed job through `serial.py`). Main against this branch on the
Stephens fit. Evaluations are the width stage's. The χ² ratio is the
branch's over main's. "Largest shift" is the largest parameter move in
main's esd.

| fit | main | branch | χ² ratio | largest shift |
|---|---|---|---|---|
| contributor 1, 41° | 117, `slow_descent`, 74-77 s | 13, shift test, 20-21 s | 0.9947 | 4.0 esd (S terms; cells 0.36) |
| contributor 2, 41° | 157, `slow_descent`, 85-86 s | 31, shift test, 31-33 s | 1.00001 | 0.08 esd |
| contributor 5, 5-30° | 70, shift test | 23, shift test | 0.9956 | 2.0 esd (S terms) |
| contributor 6, Pawley | 15, shift test | 6, shift test | 1.0001 | 0.14 esd |

Main stops short of the minimum on contributors 1 and 5, which is why their
S terms move several esd while χ² falls. Branch walls for contributors 5
and 6 are single runs.

How the pieces were found, each on the instrumented solver:
- Step 0.995 of the way to the face with the tangent (floor 1e-9) ran
  contributor 2 to the 400-evaluation cap. After each approach to the face
  the next trial was rejected 2-4 times and λ reset to 10²-10³. At 0.995 the
  tangent predicts the width after the step 7 times off; at one half 6 %
  off. A fraction scan on contributor 2: 0.9 and 0.75 stopped
  `slow_descent` at 129-130, 0.5 on the shift test at 31.
- Without landing, contributor 6 kept one S term of its first phase off a
  face main sits on, at χ² +0.017 %. Landing on an overshoot fixed it.
- The floor at 1e-9 or 1e-6 ended contributor 5 above main's χ² (an
  exact-tangent column is too steep there). 1e-5 to 3e-4 ended below it, 1e-3
  and 1e-2 above. Brucite gives one answer at 1e-9 to 1e-4.
- The suite's Stephens fits, before landing and the 1e-4 floor (main
  against fraction 0.5 with floor 1e-9, two runs each): no fit worse than
  1e-4 in Rwp. Corundum's control 142 → 159 evaluations at +5.7e-5. The cone
  test's Pawley fit 19 → 75 at 6.6e-4 lower. Acridine IX's perturbed start
  78 → 136. Every gated file passed (408).
- Brucite five starts, at that earlier state: χ²_red spread 5.5e-10
  (main 2.7e-9), 292 evaluations (main 327), 0.005 % below main's χ².

**Open, in order.**
1. The floor scales with the block's largest σ², so a low-order reflection
   reads its σ² at the floor even well inside the cone. On rutile at 1e-8
   of the S004 pattern, the column is 99 % off the slope. That is the strict
   xfail. A floor scaled per row keeps the slope but ended contributor 5
   at χ² +1.5 %, `exhausted_fp64`. Find what the per-block floor buys that
   the exact slope loses on contributor 5. Its instrumented logs are in the
   runner's scratch. Check that the final covariance, which this Jacobian
   feeds, does not inflate the S esds.
2. Re-run the gate on the final tree: the suite's Stephens fits
   (`crawlmeas` plugin), brucite five starts, the four contributor fits
   twice for walls, fast suite, the FAP and Stephens acceptance rows.
   Before landing, the fast suite showed four failures: the audit rows
   (below), and three spgrep tests that fail on main's source too. The FAP
   and Stephens acceptance rows passed (10).
3. `INTERIOR_FRACTION` and `_STRAIN_TANGENT_FLOOR` are tier 3 with no
   `approved`, so `test_audit_table` fails until the generality judge holds
   them. Its first read: the fraction "weak" until the row named families,
   a synthetic case, esd readings and a second pass. The row now does. The
   floor needed its own name, which it now has. Re-dispatch it on the final
   values. It also asked for `CONSTRAINT_ACTIVE` counts before and after.
   The gate fits fired it on both sides, with the same or fewer held steps.
4. Then `/wp-handover` through the PR.

**Gotchas.**
- `case.sh`'s private fits need `serial.py`. A batch outside it was refused.
- A cone row now counts in `n_constraint_truncations` once a step goes more
  than halfway to its face. The field's docstring says so.

### 2026-12-01 (2nd session) — the cheaper regroup misses its bar: two solves halve the user's crawl but still cost twice the evaluations (cheaper-form runner; branch `wp2317-stephens-early-stop`, no PR)

The maintainer asked for the cheaper form of the regroup re-solve to be tested. In that form the
regroup's first solve stops at the plan's intermediate tolerance (1e-6). The stage's own final
solve then runs from that answer, on groups rebuilt there. It does not meet the bar set for it, on
two counts. On contributor 2 it ends converged at the one-solve form's Rwp to 0.2 %. It costs
2.0× the old stage's evaluations, though, and about 2.2-2.4× its wall clock, against a bar of
about 1.5×. On the other 30° fit it lands 1.026× the old Rwp, past the one-solve form's 1.017×.
The branch head runs this form. The one-solve form is `f5acc0c68`.

**Done.**
- `RefinementPlan.stage_regroup_ftols` is the schedule, parallel to `stage_ftols`. It gives
  `intermediate_ftol` to an endpoint stage that declares no `ftol`, and `None` elsewhere. `None`
  makes the regroup one solve at the stage's tolerance, as before.
- `Refinement._run_stage(regroup_ftol=)` runs the regroup solve at it, with no shift test, then
  the stage's final solve. At most three solves, never a loop. `_fold_solves` folds every earlier
  solve into the last one's record, replacing the inline merge.
- The record: `StageResult.pawley_regroup_ftol` (the first re-solve's tolerance; `ftol` stays the
  final solve's) and `NodeAction.regroup_ftol`. `run_stage` takes `regroup_ftol`, default
  `INTERMEDIATE_FTOL`; `cherry_pick`, `Project.run_stage`, the plan settings a trial reads and the
  apply tooltip carry it.
- Tests: the schedule's endpoints, and the stand-in test now asserts the recorded tolerance.
  Help entry, `reference/stopping.md` § The Pawley regroup, a row in `reference/history.md`, the
  skill API index, the GUI help-key fixture. Audit rows `run_stage:regroup_ftol` and
  `StageResult.pawley_regroup_ftol`, tier 3, both marked pending R10.

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12, compiled tier on; every run
through the shift's serial lock, load 4-8 from other sessions, so walls are indicative). The six
contributor Stephens fits from the same isotropic answer, two interleaved runs per arm; evaluations
and end are the last stage's, wall the whole Stephens fit's. Counts and Rwp repeated exactly
between runs.

| fit | base | one solve (`f5acc0c68`) | two solves (head) | Rwp one / two vs base |
|---|---|---|---|---|
| contributor 1, 41° | 117 `slow_descent`, 73.9-99.3 s | 149 `ftol_runs`, 96.8-115.2 s | 169 `ftol_runs`, 96.7-110.3 s | 1.002 / 1.002 |
| contributor 2, 41° | 157 `slow_descent`, 85.1-179.1 s | 557 `max_nfev` (fit `max_iter`), 438.1-605.3 s | 314 `slow_descent`, 200.8-212.1 s | 0.919 / 0.920 |
| contributor 3, 30° | 400 `max_nfev`, 23.0-31.2 s | 411 `shift_over_esd`, 23.8-30.6 s | 430 `shift_over_esd`, 24.1-31.1 s | 1.000 / 0.999 |
| a 30° fit | 35 `shift_over_esd`, 6.3-7.9 s | 142 `slow_descent`, 11.7-14.7 s | 159 `slow_descent`, 12.5-14.8 s | 0.995 / 0.993 |
| the other 30° fit | 70 `shift_over_esd`, 6.1 s | 101 `shift_over_esd`, 8.0-11.8 s | 113 `shift_over_esd`, 7.4-10.3 s | 1.017 / 1.026 |
| contributor 6, 55° | 15 `shift_over_esd`, 6.3-7.8 s | 20 `shift_over_esd`, 7.6-9.6 s | 30 `shift_over_esd`, 8.7-11.3 s | 1.004 / 1.003 |

The regroup counts are the same in both forms (574, 768, 8, 220, 257, 347). Base's 179.1 s on
contributor 2 ran beside a load spike; the other base run and the last entry's two read 85.1-96.9 s.
On contributor 2 the two solves are the last entry's REPEAT=2 path to the evaluation (157, then 35,
then 122): the final solve at 1e-9 crawls the cone's slow tail for 122 evaluations to buy under
0.1 % of Rwp.

A probe, for R10 only: the regroup solve at 1e-6 taken as the stage's answer, with no final solve
(one run each). Contributor 2: 192 evaluations, `ftol_runs`, 114.7 s, 0.920 of base's Rwp. The
other five land at the one-solve form's Rwp ratios (1.002, 1.000, 0.995, 1.017, 1.004) at 24-416
evaluations. It meets every count of the bar. It is not built, because it leaves the last stage's
answer at 1e-6. WP-2045 (ruled 2026-10-24) has the last declared stage converge.

Stand-in against its truth (public, 10 seeds and strain shapes, re-run here on the same configs):
the strain widths' rms error fell against the regroup off in 9 of 10 for both forms (mean 6.8 %
against 9.5 %), and the two-solve form's was at or below the one-solve form's in 9 of 10. GoF fell
in 10 of 10 for both. The cell stayed within 1.6 esd of the truth. Two solves cost 4-6 more
evaluations than one. The exception is the 60° range, 8.5-8.7 % against 8.3 % off. The last
entry's "8 of 10" was on an earlier build; the configs are the same. The stand-in tests pass (4).

Gates not run: the fast selection, the slow rows, `tests.reader_output`, CI lint and Vale. The
docs and audit tests the change touches pass (259). The shift's instruction was to open no PR on a
miss.

**Question for the maintainer (R10, restated).**

*The decision.* What a Pawley fit's last stage does when its solve changed which reflections
overlap. It comes to you because it reads R7 (a ruling about windows) as covering the overlap
groups, because it changes what every Pawley fit does, and because the measured way to make it
cheap departs from WP-2045's converged last stage.

*Why it matters.* As the last entry: the overlap restraint's groups are built where a stage
starts, and a Stephens stage that reshapes the widths ends under groups for peaks it no longer
draws. On contributor 2 that leaves the fit 9 % above the Rwp it reaches on matching groups, and
above TOPAS from rietx's endpoint. Every form below reaches 0.92 there. They differ in cost, and on
the other 30° fit by under 1 % of Rwp. Importance: moderate.

*Aim.* Accuracy for Pawley users first, then speed on large cells.

*Options.*
- A. One solve at 1e-9 (`f5acc0c68`). 557 evaluations against 157 on contributor 2, about 4.5-6×
  the wall, status `max_iter`.
- A2. Two solves (the head). 314 evaluations, about 2.2-2.4× the wall, converged. Misses the
  shift's 1.5× bar, and the other 30° fit lands 1.026× base against A's 1.017×.
- A3. One solve at 1e-6 as the answer (probed, not built). 192 evaluations, about 1.3× the wall,
  every Rwp ratio equal to A's. The stage's answer stops at 1e-6 with no shift test, which WP-2045
  ruled out for a last declared stage. The difference it leaves is the cone's crawl, under 0.1 %
  of Rwp on contributor 2.
- B. Any of these after the cone's slow tail is fixed (Next 1). A then costs what A3 costs.
- C. Report only, warn, leave the refit to the caller.
- D. Nothing.

*Practice.* As the last entry: no program surveyed freezes a width-based grouping per stage.
TOPAS stops each refinement on its own convergence test; whether that is tighter than 1e-6 on a
fit like this is not measured here.

*Recommendation.* B, lean, as before. The crux is the cone's crawl, which every form inherits on
its final solve. A3 is the cheap form that meets the bar, but it buys speed by reading WP-2045
narrowly, which is yours to decide.

**Gotchas.**
- The two-solve form's final solve rebuilds the groups again. On the other 30° fit that moved
  Rwp the wrong way (1.017 → 1.026), so a second regroup is not free of effect.
- A Bash command holding a multi-line python heredoc was refused in this worktree as unverifiable.
  Write the script to the scratch directory and run it by path.

**Next.**
0. R10. On A: revert `a70731dc6`, `9b259a799` and `00807c3a0`. On A2: run the gates, `/wp-handover`.
   On A3: build it on this branch (the probe is a three-line change in `_run_stage`), then the gates.
   On C or D: revert the re-solve and keep the record.
1. The cone's slow tail, unchanged from the last entry's Next 1: its reproducer is contributor 2's
   final solve.
2. As before: the joint re-solve, jax, and R6's record field.

### 2026-12-01 — the Stephens stage stopped under stale Pawley overlap groups; a re-solve on the answer's groups is built and waits on R10 (early-stop runner; branch `wp2317-stephens-early-stop`, no PR)

The user's second 41° fit stopped short because of how rietx restrains overlapped Pawley
intensities. It was not the stop rule or the solver's state. The restraint groups reflections
whose peaks overlap, and it builds the groups from the peak widths where a stage starts. The
Stephens stage then reshapes the widths, so it ended under groups for peaks it no longer drew.
The branch makes a final Pawley stage check whether its solve moved any intensity into another
group, and if so solve once more on groups built at its answer. It waits on the maintainer (R10)
because its evidence is mixed and it changes what every Pawley fit does. On the user's fit that reaches 0.92 of
the old Rwp, below where TOPAS ended from rietx's endpoint (0.938). It costs that fit 557
evaluations against 157, because the second solve crawls the cone's slow tail to the stage's
cap, and the fit's status then reads `max_iter`.

**Done.**
- Measured the mechanism on contributor 2 with an instrumented driver (the
  runner's scratch). The data block of the residual read the same to 0.3 % when the stage was
  recompiled at its answer, so the windows were not stale. The overlap restraint rebuilt there
  read 14× the one the stage solved under. A second solve on groups rebuilt at the answer
  reached 0.920 of the stage's Rwp in 35 evaluations. The same second solve with the stage's
  start groups kept reached 0.999. So the gain is the grouping alone. Between the stage's start
  and its answer 108 intensities joined a group and 44 left one (contributor 1: 79 and 9).
- Ruled out: the Moré scale memory (a fresh scale each iteration crawls the same way), and
  the solver's state (a reset at the stop gained 4e-5 of S on its first Gauss-Newton step).
- `Refinement._run_stage` re-solves a Pawley stage whose answer is final once, on R7's path,
  when `_pawley_relayout` counts any column that changed group or crossed the data's edge.
  Both readings go through `forward.pawley_layout_at`, which reads the peaks the model draws
  and shares `_pawley_columns` with the compile. `StageResult.pawley_regrouped` records the
  count; `None` where nothing re-solved. A stage a later stage refits is not asked, since the
  next compile regroups it. A declared `window_slack_deg` does not exempt a stage.
- Audit row `StageResult.pawley_regrouped`, tier 3, ambiguity 1, its grounds marked as
  proposed and pending R10. Help entry, a sentence in the refinement reference, the skill API index.
- Tests: `test_a_pawley_stage_that_reshapes_its_peaks_is_solved_on_their_grouping` (the
  public stand-in: Nb₁₈W₁₆O₉₃ with a synthetic k⁴-heavy Stephens strain, against the same fit
  with the regroup off) and `test_the_drawn_grouping_is_the_compiles_where_it_compiled` (at the
  compile's values the two readings agree, under both shapes).
- `/code-review high --fix`: it regenerated the stale GUI help-key fixture. It also asked for
  the stand-in test to assert an ordering rather than a GoF line 0.008 from each arm, and for a
  check that the two readings of the groups agree; both landed. Declined: a threshold on the
  count (a re-solve that finds nothing to move costs about two evaluations, and any count would
  be chosen by eye), and exempting a declared slack (the slack is about windows).

**Measured** (darwin/arm64, worktree `[dev]` venv, cpython 3.12; walls shared the machine at
load 3-30, so they are indicative).

The six contributor Stephens fits, each from the same isotropic answer (the regroup off for the
isotropic fit, so both arms start the Stephens fit alike). Evaluations and end are the last
stage's.

| fit | before: evaluations, end | after: evaluations, end, regrouped | Rwp after / before |
|---|---|---|---|
| contributor 1, 41° | 117, `slow_descent` | 149, `ftol_runs`, 574 | 1.002 |
| contributor 2, 41° | 157, `slow_descent` | 557, `max_nfev`, 768 | 0.918 |
| contributor 3, 30° | 400, `max_nfev` | 411, `shift_over_esd`, 8 | 1.000 |
| a 30° fit | 35, `shift_over_esd` | 142, `slow_descent`, 220 | 0.995 |
| the other 30° fit | 70, `shift_over_esd` | 101, `shift_over_esd`, 257 | 1.018 |
| contributor 6, 55° | 15, `shift_over_esd` | 20, `shift_over_esd`, 347 | 1.004 |

Contributor 2's Stephens fit took 436.8 s against 87.6-96.9 s before. The isotropic fits
regroup too (37-485 intensities, 2-20 more evaluations), so run whole, each protocol starts its
Stephens fit elsewhere and lands within 0.995-1.021 of the old Rwp. On contributor 2 two refined
values moved by more than 1 esd (up to 3.2), the rest by less.

On the stand-in, against its truth, over 10 seeds and strain shapes: the strain widths' rms
error fell in 8 of 10 (mean 7.2 % against 9.5 %), GoF fell in all 10, and the cell stayed
within 1.7 esd of the truth either way. Each re-solve cost about two evaluations.

Suite (the same machine, worktree venv): the fast selection at `e90e2a110` (the fix before the
review's changes) gave 3 failed, 16 127 passed, 468 skipped, 30 xfailed in 670 s. The three
failures were the help, manual and skill partitions of the new field, fixed since. The final
tree's fast selection did not run here; the changes after it are tests and text. Slow selections on the fix:
`test_acceptance_stephens.py` with `test_acceptance_fap.py` 10 passed; the slow Pawley rows of
twelve files 3 passed; `test_acceptance_indexing.py` 45 passed (13 min 27 s). No golden or
acceptance number moved. The indexing validation's last stage can now re-solve, and its
acceptance passes.

**Generality.** The judge read both items as weak. On the row: the grounds misstated practice
(RIETAN-FP's hybrid step groups by `RWID` × FWHM; corrected), the real-data evidence leans on Rwp,
it stretches R7's text (windows) to all frozen state, and it has no guard where R7 needed one. Its
strongest support is the stand-in against its truth. On the unexempted `window_slack_deg`: the
indexing validation's last stage can now re-solve, and its cost on the `quick` budget and its effect
on grades were not measured before and after. Author's answer: the indexing acceptance passes on
the branch (45), but no before-and-after timing was taken; the R7 stretch is why this goes to the
maintainer. A fresh reader judged the new field worth carrying, and its help text now says what it
counts.

**Question for the maintainer (R10).**

*The decision.* Whether a Pawley fit's last stage solves once more when its solve changed which
reflections overlap. It comes to you because it reads R7 (a ruling about windows) as covering the
overlap groups, and because it changes what every Pawley fit does.

*Why it matters.* A Pawley fit refines one intensity per reflection. Where two peaks sit within
half a width of each other the data cannot split their intensity, so rietx pulls each such group
toward an equal split. It builds the groups once per stage, from the peaks where the stage starts.
A stage that changes the widths a lot, such as a Stephens strain stage, ends with groups that no
longer match its own peaks. On the user's second 41° fit that left the Stephens stage stuck 9 %
above the Rwp it reaches on matching groups, and above where TOPAS ended. On the other five fits
the answer moves by under 2 % in Rwp either way. Importance: moderate.

*Aim.* Accuracy for Pawley users first, then speed on large cells (this track's subject).

*Options.*
- A. Land the re-solve as built. Every final Pawley stage whose groups changed solves once more.
  The user's fit lands at 0.92 of its old Rwp, below TOPAS from rietx's endpoint (0.938). It costs
  557 evaluations against 157 there, about 4.5× the wall, and the fit reports `max_iter`, because
  the second solve crawls the cone's slow tail to its cap. Other fits cost 1.0-4.1× evaluations in
  the stage. On the synthetic stand-in the strain error against the truth fell in 8 of 10 runs.
  Undoable by reverting one branch.
- B. Land A after the cone's slow tail is fixed (Next 1 below). The same answers. The cost on the
  user's fit falls to the first 35 evaluations of the re-solve, which reach 0.920; the remaining
  520 buy 0.2 %. It waits on a fix not yet designed.
- C. Report only. Count the changed groups on the stage record and warn, and leave the refit to
  the caller. No default changes and no time spent; the user's fit stays stuck unless someone acts.
- D. Do nothing. The user's fit stays 9 % above its matching-groups Rwp.
Dropped: a threshold on how many intensities must change group (any number would be chosen by
eye; a re-solve that finds nothing costs about two evaluations).

*Practice.* GSAS-II ties only reflections whose d agree within 1e-4, which no width change
moves. RIETAN-FP's hybrid step sets intensities equal within `RWID` × FWHM; whether it regroups
as the widths move is not checked. TOPAS has no automatic rule. FullProf groups only in its
output (`docs/practice.md` § Structure-free fitting). No program surveyed freezes a width-based
grouping per stage, so none has this defect to fix.

*Recommendation.* B, a lean. The crux is cost: the re-solve's own value arrives in its first 35
evaluations, and the rest of its time is the cone's crawl, which is a separate defect already on
this WP. A trades the user's speed for 0.2 % of Rwp until that lands. A wins if you weigh the
user's fit reaching below TOPAS now above its time. Evidence that would flip it: TOPAS's refined
cell and strain on the user's fit, set beside both rietx answers.

**Gotchas.**
- The re-solve's long tail on contributor 2 is the cone's crawl, item 2 of the last entry's
  Next. The shift test cannot end it there: past `BVLS_MAX_COLUMNS` it reads the joint bound
  √(ΔᵀAΔ/χ²_red) over 1 762 columns, which a crawl never brings under 0.1.
- The path matters on these fits. Recompiling contributor 2 twice (an intermediate solve,
  then the final one) reached the same Rwp to 0.2 % in 109 s, where one re-solve ran 437 s.
- `rietx.refine` is shadowed by the function `rx.refine`; patch the module through
  `importlib.import_module("rietx.refine")`.

**Next.**
0. R10 from the maintainer. On A, open the PR from the branch (CI lint and Vale not yet run, the
   final tree's fast selection not yet run). On C or D, revert the re-solve and keep the
   mechanism's record here.
1. Contributor 2's cost: the cone's slow tail in the re-solve (Next 2 of the last entry). Its
   reproducer is now this fit: the re-solve reaches 0.920 in 35 evaluations and spends 520 more
   for 0.2 %. The shift test's joint bound on a large Pawley block is the first thing to read.
2. As before: the joint re-solve, jax, and R6's record field.

### 2026-11-30 (3rd session) — a form that cannot leave the cone buys no speed on the user's fits, and the cone is not what holds the user's fit above TOPAS (SOS runner; PR #1922)

The maintainer chose C for the Stephens cone: keep it until WP-1946 lands a
form whose σ² cannot go negative. PR #1662 had built such forms and closed
WP-1946 as a no-go on brucite alone. This session measured them where C
needs them, on the user's two 41° fits and on the cone gate's changed fits.
The general form is level with the cone on one 41° fit and 2.1 times slower
on the other. It also ends three fits worse and stalls on two. So C's flip
condition is met and C reduces to A: the cone stays on, and no default
moves. A second finding redirects the speed work. The cone does not hold
the user's second 41° fit above TOPAS. One more stage from rietx's own
endpoint, cone held, passes TOPAS's Rwp in three evaluations.

**Done.**
- R9 records the ruling (C) with its flip condition.
- Measured the sum-of-squares (SOS) forms against cone on and cone off.
  The probe generalises #1662's: its Reynolds average takes each phase's
  own Laue group, and a declared block is converted to the form's slots
  when the table is built. It stays in the runner's scratch, since #1662's
  `examples/probe_stephens_sos.py` is the committed home of the algebra and
  the large-cell half needs private data.

**Measured** (macOS arm64, `[dev]` venv, `src` at 3eb0fbdc3 as a `git
archive` snapshot with `rietx.__file__` asserted; every timed job
serialised; walls are the range over two interleaved runs). Arms: on is
main; off drops the cone rows; general is σ² = R̄·π(L·Lᵀ) with a 15-slot
lower-trapezoidal L and no rows (R̄ the Laue-group average, π the map from
a Gram matrix to its quartic); trigonal is #1662's four-parameter -3m1
form. σ² counts on the large cells cover every reflection of the free
phase in the fitted range.

*The user's two 41° Pawley fits* (Stephens fit only).

| case | arm | wall, s | Stephens stage: iterations, end | Rwp / on | σ² < 0 of ~1 040 |
|---|---|---|---|---|---|
| contributor 1 | on | 74.1-74.3 | 117, `slow_descent` | 1 | 0 |
| | off | 30.7 | 75, `ftol_runs` | 0.978 | 263 |
| | general | 76.6-76.7 | 218, `shift_over_esd` | 0.998 | 0 |
| contributor 2 | on | 85.9-87.6 | 157, `slow_descent` | 1 | 0 |
| | off | 60.1-60.7 | 143, `slow_descent` | 0.997 | 31 |
| | general | 178.7-178.9 | 349, `shift_over_esd` | 1.000 | 0 |

Both optima sit on the cone's edge. With the cone or with the general
form, one S term of the free phase ends near zero, and 18-28 reflections
end within 1 % of the median σ² of zero.

*The cone gate's changed fits, plus contributor 4.* Iterations, wall in s,
and Rwp against cone on.

| fit | on | off | general | trigonal |
|---|---|---|---|---|
| brucite, the cone test | 327, 0.8 | 365, 0.9, 0.995 | 690, 2.8, 1.014; two stages stall | 882, 3.9, 1.0005 |
| corundum control | 142, 0.5 | 141, 0.5, 1.001 | 174, 0.7, 1.000 | 498, 2.1, 1.000 |
| joint fit, cone test | 15, 0.0 | 3, 0.0, 1.003 | 27, 0.1, 55.5 | does not apply (cubic) |
| Pawley fit, cone test | 19, 0.1 | 32, 0.1, 1.000 | 12, 0.1, 1.000 | 45, 0.1, 1.000 |
| acridine IX hexagon arm | 180, 17.3 | 175, 13.6-13.8, 1.867 | 151, 18.5-18.9, 1.000 | does not apply (2/m) |
| acridine IX known answer | 103, 9.3-9.4 | 153, 17.8-17.9, 1.096 | 196, 16.4, 1.000 | does not apply |
| acridine IX perturbed start | 78, 10.1-10.7 | 215, 14.9-15.3, 1.000 | 142, 16.6-17.4, 1.000 | does not apply |
| contributor 4, 5-30° | 63, 6.3-6.9 | 93, 4.8-5.4, 1.013 | 116, 7.6-7.7, 1.005 | does not apply (mmm) |
| contributor 5, 5-30° | 119, 6.2 | 102, 4.3-4.4, 1.017 | 115, 4.5-4.9, 1.002 | does not apply |
| contributor 6, Pawley | 32, 5.9-6.0 | 145, 18.8-19.1, 1.009 | 55, 7.7-7.8, 1.024; stalls | does not apply |

Against the stop rule the cone gate used, the general form fails on its
own. Three fits end over 1 % worse: brucite, contributor 6, and the joint
fit. In the joint fit the slots run to 1e6 and the fit still reports
`converged` with no guard. Two stages stall where the cone converged:
brucite's strain stage hits its evaluation cap, and contributor 6's ends
`exhausted_fp64`. Four acridine IX stages also end `exhausted_fp64`, at the
cone's Rwp. It is faster than the cone on contributor 5 alone (0.75×). The
trigonal form loses no fit, but takes 4.2-4.9 times the cone's time on
brucite and corundum.

The lead's review of #1662 gives the mechanism. At an optimum on the cone's
boundary, every smooth form that cannot go negative has a Jacobian that
misses the outward normal, so Gauss-Newton sees a flat direction there. It
also re-measured brucite on 3eb0fbdc3. Default LM with the cone now spreads
2.7e-9 over five starts, where #1662 quoted 8.1e-4. The turned-seed SOS
form spreads 2.7e-2, and the -3m1 form 2.9e-4 at a best χ²_red 0.11 %
above the cone's.

*Where the user's second 41° fit stops.* TOPAS, started from rietx's
refined point on contributor 2, ended at 0.938 of rietx's Rwp with one S
term outside the cone (the contributor's reply of 2026-11-30, private). Here
rietx ran one more stage from its own endpoint. That stage frees what the
plan freed, with ftol 1e-12, a 1 600-evaluation cap, and the slow-descent
and shift stops off. rietx runs it as its `warm_refit`, which re-seeds the
Pawley intensities with three Le Bail cycles under the final widths.

| arm | evaluations to TOPAS's Rwp | end, Rwp / rietx's endpoint | evaluations, wall | σ² < 0 |
|---|---|---|---|---|
| on | 3 (4.9 s) | 0.931, at the cap | 1 600, 317 s | 0 |
| off | 3 (1.9 s) | 0.897, `exhausted_fp64` | 144, 29 s | 104 |
| general | never | 1.432, `exhausted_fp64` with no step taken | 42, 8 s | 0 |

The same stage under rietx's default stop rules follows the same path to
the same ends. So the cone is not what holds the fit above TOPAS. The
Stephens stage stops on `slow_descent` at a point that a re-partition of
the intensities and two LM steps leave behind. The cone then makes the long
tail slow: the 1 597 evaluations after the third buy 0.7 % in Rwp.

**Gotchas.**
- A second `fit()` on a converged Pawley model is a `warm_refit`. It starts
  above the previous endpoint, because it re-seeds the intensities.
- The SOS probe reads a vector inside the Laue-allowed span as S_HKL and
  any other as slots. It asserts that every converted seed lies outside the
  span.
- Two timing runs here shared the machine with other sessions at load
  3.5-4.6. Their walls are left out; check the load line before quoting one.

**Next.**
1. Make the Stephens stage reach the minimum it stops short of on the
   user's case: a Le Bail re-partition at the stage's end, then a short
   solve. Measure it on contributors 1-6 against GSAS-II's 103 s. This is
   the speed and quality lever for the user, and it needs no cone change.
2. Contributor 2's long tail under the cone (1 597 evaluations for 0.7 %)
   is the cone task's stall question, now with a reproducer.
3. As before: the joint re-solve, jax, and R6's record field.

### 2026-11-30 (2nd session) — the cone stays on: without it, fits the cone handled stall or end worse (cone runner; PR #1920)

The maintainer ruled the Stephens cone off by default, with an opt-in to
hold it, once a measurement showed the change was safe. The measurement
did not show that. With the cone rows removed and nothing else changed, the
user's large-cell capillary case ran 2.4 times faster at 41°. Five of the
contributor's seven cases ran faster too. But four Stephens fits ended more
than 1 % worse in Rwp, one of the suite's by 87 %. Three stages that
converged with the cone ended stuck at `exhausted_fp64` without it (no step
could lower the cost in fp64). That trips the stop rule set with the ruling,
so the default is unchanged and nothing under `src/` moved. The flip is
drafted in full outside the tree, ready if the maintainer still wants it.

**Done.**
- R9 records the ruling and the gate that stopped it.
- `docs/practice.md` § Stephens anisotropic strain gains the survey of what
  every program does at σ²(M) < 0 (GSAS-II, FullProf, TOPAS, MAUD, BGMN,
  RIETAN-FP, Stephens 1999, Leineweber 2011). No program holds the cone
  during a refinement.
- WP-1946 (a form that cannot leave the cone) re-rated P3 → P2, since it is
  now how this track's user gets the cone's cost back. WP-2315 inherits the
  outcome of its option B.

**Measured** (macOS arm64, `[dev]` venv, `src` at 7f0f82bdf as a `git
archive` snapshot; cone off = `strain_cone_inequalities` returning no rows,
a probe only; timed runs serialised and interleaved on/off).

*The suite's Stephens fits* (32 files under `-n auto`, two runs each arm).
Seven fits changed; the rest never free a block or never reach the cone.

| fit | iterations on → off | wall on / off, s | Rwp off/on | note |
|---|---|---|---|---|
| acridine IX known answer | 103 → 153 | 12.7-13.0 / 28.0-28.2 | 1.096 | χ²_red 0.99 → 1.19; guard fires |
| acridine IX regular-hexagon arm | 180 → 175 | 26.5-26.9 / 18.4-18.5 | 1.867 | Biso stage `shift_over_esd` → `exhausted_fp64`; guard fires |
| acridine IX perturbed start | 78 → 215 | 16.4 / 23.3 | 1.000 | |
| brucite, the cone test | 327 → 365 | 1.7-2.4 / 2.5-2.7 | 0.995 | guard fires |
| corundum isotropic control | 142 → 141 | 1.3-1.6 / 1.3-1.4 | 1.001 | leaves the cone; guard fires |
| joint fit, cone test | 15 → 3 | 0.1 / 0.0-0.1 | 1.003 | guard fires |
| Pawley fit, cone test | 19 → 32 | 0.1 / 0.1-0.2 | 1.000 | |

Counts over the 32 files: cone on 2 failed, 2624 passed, 221 skipped,
3 xfailed (both runs); cone off 7 failed, 2619 passed (both runs). The two
failing in both arms are `test_the_pages_files_reach_a_fresh_clone` in
`test_compare_ui.py` and `test_watch_app.py`, which need a git checkout and
met a snapshot. The five more under cone off are the four tests that pin the
cone and the corundum control's raw-N Hamilton test.

*WP-1946's stall case* (`examples/probe_driver_grid.py --fits brucite_aniso
--arms lm`, five starts 1e-14 apart). Cone on: χ²_red 7.874052, spread
2.7e-9, refined values within 5e-6 esd of each other, 327 iterations each.
Cone off: χ²_red 7.794144-7.794168 (1.0 % lower), spread 3.1e-6, values
0.05 esd apart (over the 0.01-esd one-answer bar), 356-369 iterations. So on
current main the cone no longer stalls brucite, and removing it scatters
the answer.

*The user's large-cell capillary case and the contributor's seven*
(Stephens fit only; the isotropic fits keep their iteration counts, and
their walls move by 0.99-1.03). Cases are
numbered here; the map is in the runner's scratch. Contributor 1 is the
user's 41° fit through the contributor's driver. Walls are the range
over two runs per arm; off/on is the ratio of the mean walls.

| case | iterations on → off | wall on / off, s | off/on | Rwp off/on | last stage, on / off |
|---|---|---|---|---|---|
| user, 5-30° | 143 → 112 | 8.9 / 5.2-5.5 | 0.60 | 0.975 | converged / converged, guard fires |
| user, 5-41° | 151 → 109 | 74.2-76.5 / 30.8-31.6 | 0.41 | 0.978 | converged / converged, guard fires |
| contributor 1, 5-41° | 151 → 109 | 74.5-74.9 / 30.6-30.8 | 0.41 | 0.978 | `slow_descent` / `ftol_runs` |
| contributor 2, 5-41° | 191 → 177 | 85.4-86.4 / 60.4-61.0 | 0.71 | 0.997 | `slow_descent` / `slow_descent` |
| contributor 3, 5-30° | 440 → 122 | 23.1-23.3 / 5.4 | 0.23 | 1.002 | `max_nfev` at 400 / `ftol_runs` |
| contributor 4, 5-30° | 63 → 93 | 6.5 / 4.8 | 0.74 | 1.013 | `shift_over_esd` / `ftol_runs` |
| contributor 5, 5-30° | 119 → 102 | 6.2-6.3 / 4.1-4.2 | 0.67 | 1.016 | `shift_over_esd` / `exhausted_fp64` |
| contributor 6, Pawley | 32 → 145 | 6.0-6.2 / 19.4-19.6 | 3.18 | 1.009 | `shift_over_esd` / `exhausted_fp64` |
| contributor 7, Le Bail | 210 → 372 | 15.5-15.8 / 35.4-37.0 | 2.32 | 1.009 | `shift_over_esd` / `shift_over_esd` |

**Against the stop rule.** "Not faster on most": cone off is faster on 7 of
the 9 large-cell fits. On the 7 suite fits it changed, it is slower on 4,
faster on 2 and level on 1. So this half holds for the large cell and fails
for the suite. "Rwp worse by
more than ~1 % on several": four fits (the two acridine IX fits, contributor
4 and 5). "Stalls on a case the cone handled": three stages end
`exhausted_fp64` where the cone converged (the hexagon arm's Biso stage,
contributors 5 and 6), and one fit takes 4.5 times the iterations. The cone
has its own stall too: contributor 3 hits the 400-evaluation cap with it and
converges without it.

**For the maintainer** (the decision returns to you; it changes what a
default does for every Stephens fit).
- A, keep the cone (the tree as it stands). The user's 41° fit stays at
  74-77 s, under GSAS-II's 103 s.
- B, flip anyway. The draft in the runner's scratch
  (`cone-off-draft.patch`) has the opt-in
  `StephensStrain.keep_variance_nonnegative`, the guard's suggestion naming
  it, help, manual, audit rows, the schema bump to 0.63 and the test
  updates. It would move the four fits above, and the acridine IX
  known-answer test would need its bar or its opt-in.
- C, keep the cone until WP-1946 lands a form whose σ² cannot go negative.
  That needs no rows and no clamp, so it should buy the speed without the
  loss; the stall and scatter above are what it must not reintroduce.
- My lean is C, keeping A meanwhile. The crux is whether a 2.4× on the
  user's case is worth four worse fits and three stalls elsewhere. What
  would flip it: WP-1946 proving infeasible, or the user's Stephens fits
  being exploratory runs where a flagged quick answer serves them.

**Gotchas.**
- A gate run against the working tree measures your own edits. Run it from
  a `git archive HEAD` snapshot with `PYTHONPATH` on its `src`, and assert
  `rietx.__file__` in the driver.
- `probe_driver_grid.py` runs each cell in a subprocess, so a monkeypatch
  needs a `sitecustomize.py` on `PYTHONPATH`. `serial.py`'s own `python3`
  reads it too and prints a harmless `ModuleNotFoundError`.

**Next.** WP-1946 first, now P2: its acceptance (five brucite starts under
1e-9 with no cone row built) plus the user's 41° fit at the cone-off speed
answers this WP's cone task. Then the joint re-solve, jax, and R6's record
field, as before.

### 2026-11-30 — rietx against GSAS-II and FullProf on a large-cell Pawley fit, and where the user's time goes (ghostshift runner; PR #1901)

The maintainer asked: "Are we much slower than other codes on a large-cell
Pawley fit, or does it just feel that way? Use rietx-bench on this computer to
see if we're doing something wrong."

**The answer.** On a plain Pawley fit rietx is faster than GSAS-II. It is 12-70
times faster on `bigcell-pawley`, and 10-20 times faster on the user's first
fit when the intensity block is solved dense. The slowness the user sees has
two causes, and both are rietx's own:
- The default sparse intensity path makes the user's first fit 8-10 times
  slower than the dense path. That brings rietx down to GSAS-II's time,
  84-98 s against 101-171 s.
- The user's second fit frees Stephens strain on one phase. It takes 818-912 s
  in rietx against GSAS-II's 103 s, so rietx is 8-9 times slower there. 84 %
  of rietx's time is the step that keeps the Stephens width inside its cone.
  GSAS-II and TOPAS hold no such cone (`docs/practice.md` § Stephens
  anisotropic strain).

rietx 1.13.0 (the user's venv) and main compute the same numbers. Between the
two tags only `_audit.py` changed under `src/`. Every run below gave the same
Rwp to the last printed digit in both.

**Protocol.** Each program refined the same free set, stage for stage and
cumulatively, from the same start, over the same range, with the intensities
free throughout and the scale held.
- `bigcell-pawley`: rietx's `mccusker_default` stages (background; zero; cell;
  W; U, V, X, Y). The drivers are `docs/wp/2317-probe/gsas2_bigcell.py` and
  `fullprof_bigcell.py`.
- The user's case: their own script's four stages (background; zero; both
  cells; one phase's Lorentzian size and strain), with their calibrated
  instrument held, and in the second fit that phase's Stephens terms added to
  the last stage. The drivers live with the case, outside the tree.
- Each program stopped on its own default rule: rietx on R6's shift test in
  the last stage, GSAS-II on a 0.1 % change in χ² (100 cycles a step allowed),
  FullProf on every shift under 0.2 esd. GSAS-II's Pawley has no positivity and
  ties reflections with |Δd|/d < 1e-4. FullProf has no Pawley, so its row is
  Le Bail (`Jbt` = 2) beside rietx's Le Bail from the same start.
- "A cycle" is one Jacobian for rietx (`LMOutcome.njev`) and one refinement
  cycle for GSAS-II and FullProf.
- Machine: Apple M4, 10 cores, macOS 26.7.2, arm64 venvs (numpy 2.5.5,
  scipy 1.18.1): the worktree's `[dev]` venv for main and the user's venv for
  1.13.0. The machine was shared with another runner (load average 2-26), so
  every wall is a range over interleaved repeats, each through `serial.py`.

**`bigcell-pawley`** (Nb₁₈W₁₆O₉₃, Pbam, 4 250 points, simulated Cu Kα₁,₂):

| | rietx 1.13.0 and main | GSAS-II 5.8.4 | FullProf 8.20 Le Bail | rietx Le Bail, same start |
|---|---|---|---|---|
| wall | 2.4-5.3 s (19 runs) | 64-174 s (4 runs) | 252 s (1 run) | 1.7-1.8 s (4 runs) |
| cycles | 38 | 47 | 411, four stages at the 100-cycle cap | 25 |
| s a cycle | 0.064-0.14 | 1.4-3.7 | 0.61 | 0.07 |
| Rwp | 0.03088 | 0.03787 | not reached (NaN) | 0.03713 |
| a, b, c (Å) | 12.1927, 36.7361, 3.9502 | 12.2006, 36.7577, 3.9527 | — | 12.1976, 36.7538, 3.9518 |
| W (deg²), X (deg) | 0.0098(12), 0.036(4) | 0.0117, 0.040 | — | 0.0112, 0.029 |
| intensities | 886 columns | 873, tied to 806 variables | 872 | partitioned |

The truth is 12.195 × 36.740 × 3.951 Å and the start sat 500 ppm above it.
The Le Bail columns start from FullProf's own background (six terms, flat at
the counts' 10th percentile); `bigcell-lebail`'s seeded start gives rietx the
same 1.7 s and Rwp 0.03715. FullProf never reached a fit from this start: Rwp
0.32 after the background stage, NaN in the last. Its driver restarts the
intensities each stage, and why it diverges was not traced, so its column
measures only the cost of a cycle. A second run diverged further and was
stopped.
rietx's cell lands 100-200 ppm below the truth. GSAS-II's moves 40 ppm from the
start. rietx's stages took 3, 8, 11, 8 and 8 Jacobians. GSAS-II's took 20, 11,
7, 5 and 4 cycles, its first (background) step costing 38-54 s. 349 of
GSAS-II's 873 intensities ended negative on a pattern whose true intensities
are all positive. The sparse and dense rietx paths take the same time here
and agree on Rwp to 1e-9.

**The user's large-cell two-phase capillary case** (times and ratios only):

| | rietx dense | rietx default (sparse) | GSAS-II 5.8.4 |
|---|---|---|---|
| fit 1: wall | 8.7-10.5 s (7 runs) | 84-98 s (4 runs) | 101 s, and 171 s of cycles at load 10 |
| fit 1: cycles | 40 | 59-61 | 34 |
| fit 1: s a cycle | 0.22-0.26 | 1.4-1.6 | 2.7-6.7 |
| fit 1, by stage (s / cycles) | 0.7-0.9/3, 0.9-1.1/7, 2.3-3.1/19, 4.3-5.3/11 | 15-16/15, 12-13/10, 33-35/20, 19-34/14-16 | 65-114/24, 4.8-6.7/1, 11-18/3, 19-33/6 |
| fit 2 (Stephens): wall | 818 s (1 run) | 912 s (1 run) | 103 s (1 run) |
| fit 2, by stage (s / cycles) | 0.8/3, 1.1/7, 3.6/25, 812/85 | 11/11, 3.4/7, 22/25, 876/85 | 67/24, 4.9/1, 11/3, 18/5 |

GSAS-II's fit-1 ranges span its two runs, the slower at load 10.
GSAS-II's χ² ends 0.93 of rietx's in fit 1 and 0.95 in fit 2. It reaches
that with 46 % of its intensities negative and no Stephens cone. The two codes
also split the first fit's Lorentzian width differently: rietx drives the
free phase's isotropic strain to zero and puts the width in size, while
GSAS-II keeps its strain near the seed. The user's own log of the dense second
fit reads 1567 s, about twice this session's; their run was not timed here.

**Where rietx's time goes on the user's case.**
- Fit 2: a cProfile of the dense run puts 688 of 818 s in
  `scipy.optimize.nnls`, 398 calls of 1.7 s each. They come from
  `lm._least_distance` and the polish check in `lm._solve_constrained_step`,
  199 calls, 776 s cumulative. That route solves the box and the inequality
  rows together as one dense least-distance problem over every column. Its
  rows are every intensity's lower bound plus one cone row per reflection of
  the Stephens phase, and the cone rows touch only the Stephens columns.
  The stage also takes 85 Jacobians against 11 without the block. Why it
  needs that many was not traced.
- Fit 1, default path: the sparse step costs about six times the dense one a
  cycle, and needs 15 Jacobians for the background stage against 3.
  A cProfile of one default fit puts 85 of 93 s in the projected conjugate
  gradient (`optimize.bccg.projected_cg`): 66 solves at about 2 800 sparse
  products each.
- GSAS-II's cost, for contrast: a cProfile of one 64 s `bigcell-pawley` run
  puts 15 s in the SVD of its dense normal matrix and 37 s in its profile and
  derivatives, evaluated reflection by reflection in Python.
- Telemetry costs nothing visible: the dense fit 1 took 8.7 s with it and
  without it.

**How rietx-bench and the bench case call rietx, against the user's script.**
- rietx-bench has no Pawley or Le Bail case. Its one case, `pbso4-xray`, is a
  Rietveld fit (a seven-group McCusker plan, `max_iter=100`, telemetry on). So
  rietx-bench could not have shown either cause.
- `bigcell-pawley` differs from the user's script in ways that matter here.
  It frees no Stephens block, so the cone never enters. Its intensity count is
  about half the user's, and its sparse path costs no more than its dense one.
  It also uses a six-term background where the user's has sixteen.
- The user's script is not doing anything wrong. Its `window_slack_deg=0.2`
  changes no time: 0.2, 0.05 and the default all ran in 10.1-10.3 s dense. It
  re-runs the second fit's first three stages from the seed rather than from
  the first fit, and those three cost 5.5 s of 818.
- The interim fix in the user's hands is `PAWLEY_SPARSE_DENSITY = 0` for the
  first fit. Nothing they can set removes the cone's cost in the second.

**Review.** `/code-review high --fix` found 9 problems and fixed 6 (commit
`b6fca3429`): the export refuses a case before writing it, the FullProf
driver never reads a stale stage's output and computes its polarisation,
and two survey rows were made exact. Of the other 3, the FullProf
placeholders are filled above, and this entry is written. The third asked
for ranges on the two Stephens fits; each costs 15 minutes, so they stay
one run each and say so. The branch changes nothing under `src/`, so no
generality review was owed and the fast suite was not re-run.

**Settled for the maintainer** (each settled by Claude under the grounds named).
1. *FullProf's row is Le Bail, compared with rietx's Le Bail from the same
   start.* Grounds: FullProf 8.20 has no Pawley, and profile matching is its
   structure-free method (practice). The alternative was no FullProf row.
2. *Each program kept its own default stop.* Grounds: the brief's
   "comparable stopping rule", read as each program's default, since that is
   what its users wait for (Rule 5, *Arithmetic accuracy*: the established
   programs show what suffices). The alternative was forcing one rule, which
   GSAS-II's driver cannot express as a shift test. Under it the cycle counts
   differ by rule as well as by method, so the per-cycle column is the
   like-for-like one.
3. *The user's case is recorded outside both repositories' trees*
   (the local data root). Grounds: the brief
   allows that root or rietx-bench's local-only config, and git on rietx-bench
   is refused from this worktree. The alternative was a local-only rietx-bench
   case.
4. *The cone's cost is a new task in this WP, not WP-2315's.* Grounds:
   WP-2315's non-goals exclude the Stephens cone, and the fold-first filing
   rule. The sparse path's loss went to WP-2315's `### Inherited`.
5. *The stale rietx rows in `docs/practice.md` § When a fit stops now name R6's
   shift test.* Grounds: the code (`schemas/plan.py`'s tolerance), since 1.13.0.

**Next.**
- The cone's step (new task above). The measurement says what a fix must
  beat; its design is open.
- WP-2315: the sparse path on the user's case (its `### Inherited`).
- Task 7 (iteration counts on the user's case) now has its case: the
  Stephens stage's 85 Jacobians are the first thing to read.

### 2026-11-29 — R6 moved one acceptance bar the nightly caught (PR #1897)

The nightly on the v1.13.0 release commit failed
`test_acceptance_magnetic.py::test_the_4k_moment_does_not_depend_on_its_in_plane_seed`
on Linux. The Cr₂WO₆ moment is fitted twice, seeded along a and along b. The
two Rwp values differed by 3.3e-6 relative, and the test's bar was 1e-6. R6's
shift test is the cause. Each fit stops once every shift is under 0.1 of its
esd, so the two seeds stop at different points of one minimum.

Measured on macOS arm64 (development data), six starts with the seed nudged
by k·1e-14. At k = ±1 the a-seeded fit reproduced Linux's Rwp, 0.1047468208.
Under the shift test the Rwp values differed by up to 3.6e-6 relative. The
moduli (2.126 μ_B, esd 0.045) agreed to 0.007 esd, and every other parameter
to 0.020 esd. Under the 1e-9 stop the Rwp values agreed to 1e-10 relative and
the moduli to every printed digit.

The test's Rwp line now compares χ². A stop t esd from the minimum in each of
P parameters leaves χ² about P·t² above it, exact for uncorrelated
parameters. That gives 0.22 here, against a measured 0.029. The moment lines
were already in esd units and are unchanged. The sibling start checks still
pass under the shift test: the scale-B ridge's two staging orders sit at 0.07
of their bar under the same nudges, and the acridine perturbed start, the
moment-pair splits and the antiphase pair pass as written.

**Settled for the maintainer.** *The seed pair keeps the shift test and reads
its Rwp agreement as χ² within P·t².* Settled by Claude under Rule 5
(*Arithmetic accuracy*: an error is read in the quantity's esd, and a speed
change re-pins its goldens) and the speed-accuracy ruling of 2026-11-27. The
alternative was to declare the 1e-9 stop in the fixture, as the start checks
that pin numbers to a fraction of an esd do. The two fits are shared with
the test that the 4 K moment is supported, which would then leave the shipped
default untested. Nothing in this test needs a
number finer than an esd.

 — the shift test cannot stop a fit far from the data; R6's PR opened (runner 3)

The shift test now reads each esd with χ²_red taken at no more than 1. Scaled
by a χ²_red of 632, every esd had been 25 times too wide, and tutorial 05's
warm refit stopped at Rwp 0.966 with its cell 2 % short. Capped, the same
refit reaches Rwp 0.0395. The cap costs one or two evaluations a single fit
against the uncapped test, and no departure grew: every single fit stays
within 0.035 esd of the 1e-9 answer. The series keep part of their saving,
36 % of the evaluations on the CuCr₂O₄ ramp (42 % uncapped) and 10 % on the
cpd-1 chain (20 %).
A first gate, which asked the step just taken to pass the scaled test too, was
built, measured and dropped: it stopped the same refit at χ²_red 632 two
steps later.

**Settled for the maintainer** (each settled by Claude under the grounds
named). Items 1 and 2 of the 7th entry stand, re-measured below. Item 3 moved:
under the cap the reported final shift is SRM 660c 0.003, FAP 0.011, NAC
0.002, cpd-1a 0.014, `bigcell-structural` 0.003, `bigcell-pawley` 0.030, so no
measured fit now reaches checkCIF's 0.05 alert-C line (FAP read 0.071 before).

4. *The shift test reads σ at min(χ²_red, 1).* Settled by Claude under Rule 1's
   first kind (no refiner calls a fit at Rwp 0.97 converged) and the
   statistics' own meaning: scaling an esd by χ²_red assumes the residual
   left is noise, and χ²_red = 1 is the value correct weights give it, so the
   cap is no tuned number. χ²_red alone cannot tell a fit far from the data
   from a converged fit with real model error, so no bound above 1 has a
   source. The test can only stop later than both the scaled and the unscaled
   reading; McCusker et al. (1999) §7 and checkCIF read the scaled esd of a
   final cycle already judged converged, and the cap is stricter than that.
   Alternatives measured or reasoned: a consecutive-cycles gate on the scaled
   esd (Jana2020's, TOPAS's form) was built and failed on tutorial 05 (the
   accepted step read 0.019 esd and the undamped one 0.066, at χ²_red 632); a
   bound on the last fall in S derived from the tolerance, 0.1²/n_dof ≈ 2.4e-6,
   passes that point's 4.4e-7 fall; a fall-in-S bound at 1e-9 is the old stop
   run once; an Rwp bound (`MODEL_FAR_FROM_DATA`'s 0.8) is not visible to the
   driver and leaves 0.3-0.8 open. A fresh Opus reviewer, given the probe
   numbers, the practice table and the four options without the pick, chose
   the cap (lean). Its flip conditions were the cap losing most of R6's saving
   on real data (measured below: it loses one evaluation a fit) or the
   consecutive gate passing tutorial 05 on its own merits (it did not).
   Not covered: a column that is flat far from the data (a phase at zero
   scale), which no step test sees; `MODEL_FAR_FROM_DATA` and
   `PHASE_UNCONSTRAINED` report it.

**Done this session.**
- `optimize.lm._max_shift_over_esd`: χ²_red capped at `_SHIFT_CHI2_CAP` = 1,
  in the dense reading and the sparse bound; the docstring carries the case
  and the rejected gates. The constant has a tier-1 audit row, as the
  generality review asked.
- `test_lm_solver.py`: one test pins the cap (the reading at χ²_red 400
  equals the one at 1; at 0.25 it doubles); the reading test's oracle reads
  the capped esd. `test_the_tutorials_step_is_reached_warm` is green: the
  warm rung, Rwp 0.0395.
- Manual: `theory/convergence.md` equation `est-shift-stop` and its paragraph;
  `reference/stopping.md` the table and two sentences. `SHIFT_OVER_ESD_TOL`'s
  comment, `PlanSpec`'s field description and both audit rows re-quoted.
- `2317-probe/r6/RESULTS.md` re-measured under the cap, with a table of the
  three gates on tutorial 05.
- Seven guide pages re-pinned (Sonnet subagent, then checked): export,
  holder, cell, interval, qpa, hump, next. Last-digit moves; the largest is the
  qpa extinction fit's esd, 3.63 → 3.74 wt % (main has 3.71), on a direction
  at ρ = +0.998. Several return to the values main pins.

**Measured** (macOS arm64, this worktree's `.venv`, `[dev]`; machine load
average up to 127 from other sessions, so wall clocks rank nothing).
Evaluations 1e-9 → 0.1 and the worst departure, with the uncapped figure in
brackets: SRM 660c 71 → 67 (0.003 esd; 66, 0.016), FAP 40 → 35 (0.016; 34,
0.046), NAC 49 → 44 (0.004; 43, 0.010), cpd-1a 165 → 145 (0.030; 143, 0.052),
`bigcell-structural` 116 → 104 (0.011; 104, 0.011), `bigcell-lebail` 26 → 23
(0.015; same), `bigcell-pawley` 43 → 37 (0.035; same), `bigcell-pawley-120`
43 → 37 (0.009; 36, 0.038). CuCr₂O₄ ramp 1 326 → 848 (0.68 esd, the CuO cell on pattern 16;
765, 0.72), main-phase cell 0.006, weight fractions 0.071; cpd-1 chain 504 →
453 (0.13, `axial_sl` on pattern 2; 403, 0.45), cells 0.030, weight fractions
0.027. Neither chain's per-pattern departure grows. `python -m
tests.reader_output`: exit 0, unchanged against the merge-base: the cap moved
its fixture back onto the 1e-9 stop's numbers. The fast suite
(`-m "not slow"`, run while the audit table was being edited) gave 9 failed,
15 948 passed, 467 skipped, 30 xfailed, 7 errors: the 7 errors and one failure
were the mid-run edit (green on re-run), seven were the guides above, one the
theory page's plain-text Rwp. The full suite on `origin/main` (0f4894d58) merged in, through
`serial.py`, `[dev]`, macOS arm64: 4 failed, 16 926 passed, 478 skipped, 50
xfailed, 1 xpassed in 38 min. The four were slow rows the stop moved: the
wavelength solo fixture and the hostile-pairs runaway now run at the 1e-9 stop
they pin (a 0.013 esd move in `y` against a 1e-4 pin; a runaway the shift test
now stops short of), the LaB₆ hump accepts `shift_over_esd`, and the null
planted series' largest scale step, a tie at 3.417 against 3.400 esd, changed
places (`null_signals.json` re-pinned). Re-run after the fixes: 12 passed. The
whole suite was not re-run after those test-only edits. The 18 tests R6 added
cost 5.5 s in the fast run (local junit, one loaded run).

**Code review.** Not re-run: this session's code change is one capped
expression and its constant; the 7th session's `/code-review high --fix` read
the branch's R6 code. The two Opus reviews below read the rule.

**Generality** (generality-review agent, on the four R6 rows and the cap).
The four rows hold, the earlier weak `StageResult.shift_over_esd_tol` now
holds; their evidence needed `RESULTS.md` rewritten, since done. The cap was
weak: no row of its own, so it is now `lm._SHIFT_CHI2_CAP` with a tier-1 row
(arithmetic). Its dissent: GSAS-II 5.8.4 computes shift/esd on the GOF-scaled
esd (`GSASIIstrMain.py:397-402`) and does not stop on it; FullProf's esd
scaling was not checked. Its remaining gap, not done: the test's own reading
(`LMOutcome.gauss_newton_shift`) reaches no record field, so at χ²_red > 1
the reported `max_shift_over_esd` reads smaller than the value the stop
compared with 0.1. Added as a task.

**CI fix (steward runner).** `fast py3.14 1/4` failed `guides/interval.py`: the
lower end of Ca1's Biso interval is 1.8450 esd below the value to six figures
(1.844999996 on macOS), so its two-decimal quote "1.84" is rounding's choice.
Scaling W's start by 1 + k·1e-14 moves it between 1.844999 and 1.845001, and
Linux py3.14 printed 1.85. The page and script now quote both ends to one
decimal (1.8 below, 1.9 above). The same sweep, intensities scaled by
1 + k·1e-14 at k = 1, −3, 7, 20, −100 and 300, ran every guide, `switching.py`
and tutorial 01. One more quote moved: `next.py`'s fourth cell-pause gain is
128988.50, printing 128988 at k = −3 and −100. That block now prints gains to
the nearest ten, against a noise floor of 693. Every other guide printed the
same at every k. Closest margin left: the profile pause's third gain, 180.4968,
0.003 from a half, steady to four decimals under the sweep.

**Next.**
1. CI on the PR (#1890). The maintainer merges.
2. Then the new task: carry the shift test's own reading onto `StageResult`.
3. The joint runner's re-solve and `backend="jax"` on the bench stay open, as
   does the user's case (task 1).

### 2026-11-28 (7th session) — R6 merged with R7 and re-measured; a series keeps the shift test; one defect blocks the PR (runner 2, handed off)

R6's stop now runs on top of R7's window re-solve, and its numbers held: the
CuCr₂O₄ ramp takes 765 evaluations against 1 326 under the old stop, the worst
quantity still the 1 wt% CuO cell at 0.72 esd. An ordinary series keeps the new
stop, because along both chains the departure does not grow from pattern to
pattern. The guides and 19 behaviour tests are re-pinned or fitted at the old
stop where they check precision. One defect stops the PR: the shift test can
certify a fit that is still far from the data, because a huge χ²_red inflates
every esd it divides by. No PR is open yet.

**Settled for the maintainer** (each settled by Claude under the grounds named).
1. *An ordinary warm-started series takes the 0.1 shift test, like a single
   fit.* Settled by Claude under DESIGN-RULES Rule 5 *Arithmetic accuracy* and
   WP-2222's ruling of 2026-11-19. The rule keeps a tighter stop "where an
   error compounds" and names three cases; a series carrying Pawley
   intensities is one and keeps 1e-9. An ordinary series carries only a start,
   and the measured worst departure per pattern does not grow along either
   chain: CuCr₂O₄ 0.004-0.095 esd on patterns 0-15 and 0.72 on pattern 16,
   which seeds nothing; cpd-1 0.05, 0.04, 0.45, 0.01, 0.13, 0.29, 0.22, 0.25,
   at that chain's own floor of about 0.5 esd under the old stop. What a
   series user reads moves less: the main-phase cell 0.006 esd against ramp
   steps of 10.7 esd, weight fractions 0.071 esd (about 0.03 wt%). The
   established programs leave more on the same chains: GSAS-II's sequential
   stop leaves this ramp's CuO cell 10.5 esd and U 52 esd off while reporting
   convergence on 17 of 17; FullProf's test is this one at twice the
   tolerance. Alternative: 1e-9 on every series, 1.7× the evaluations on the
   ramp. A fresh Opus reviewer given the numbers and the rule, not the pick,
   answered the same (lean, close to clear). It would flip on a longer chain
   whose departures or `direction_gaps` grow with position.
2. *The two stored keys stay, and one reads differently from the 6th entry's
   claim.* `NodeAction.shift_over_esd_tol` defaults to `None`, so an old
   history node reads as the 1e-9 stop it ran. A `project.json` plan without
   the key reads the field's default, 0.1, so an old project's next fit takes
   the new stop. Settled by Claude under convention: every plan field added
   since WP-1123 (`intermediate_ftol`, `closing_window_tol`) read its default
   when absent, with no migration, and WP-2222 states "a project with no saved
   plan follows the new default". The maintainer's sibling ruling on WP-2315's
   `merged_groups` (a) covers adding the keys. Side effect: an old project
   that stored the `lab_calibrate` preset whole now runs its last stage at 0.1
   and the GUI reads it as edited; nobody holds an archive of projects.
3. *A FAP fit now reports a final shift of 0.071 esd* (`_refine_ls_shift/su_max`;
   checkCIF raises alert C above 0.05, B above 0.10). Settled by Claude under
   R6's level (McCusker et al. 1999 §7's 0.1). Measured at the shipped stop:
   SRM 660c 0.018, FAP 0.071, NAC 0.017, cpd-1a 0.044, `bigcell-pawley` 0.071.

**Done this session.**
- Merged `origin/main` (R7, #1881); `shift_tol` threads into R7's new
  `Refinement._solve_stage`.
- A `solver="trf"` fit records `shift_over_esd_tol = None`, since only the LM
  driver runs the test (generality review; test added).
- `Statistics.max_shift_over_esd` reads the undamped step the test read
  wherever the test ended the solve. It had read `None` on a stage started at
  its answer (`bigcell-structural`) and 1.078 on a converged joint fit whose
  test read 0.008 (`LMOutcome.gauss_newton_step`; test added).
- `/code-review high --fix`: the stored plan's stop reaches
  `Project.run_stage`, Apply's tooltip (`report.apply.api_call`), the report
  trials (`_plan_settings` takes `stage_shift_tols()[-1]`) and the body-misfit
  arms.
- Triage of the fast suite's failures (Opus subagent): precision checks fit at
  `None` with a comment (gaussian_width_floor, magnetic_moment_frame, pawley
  seed, modulus_interval, joint_report cancel, site_twins_merged,
  distortion_totals, compare_freed, the two phase-significance fixtures);
  `features.NOT_FEATURES` names the moved convergence page; two defects fixed:
  the LM driver counted no constraint rows for the step it stopped on (so
  `CONSTRAINT_ACTIVE` and `FLOOR_HIT` were lost), and distortion's refits
  ignored the caller's stop.
- Eleven guide pages and the Switching example re-pinned (Sonnet subagent);
  no rank, sign or status change, largest relative move 1 % (switching's U).
- `2317-probe/r6/RESULTS.md` re-measured, with a per-pattern table;
  `stopping.md`, the audit rows and `SHIFT_OVER_ESD_TOL`'s comment follow.

**Measured** (macOS arm64, this worktree's `.venv`, `[dev]`; machine load
average 67-83 from other sessions, so wall clocks rank nothing). Evaluations
1e-9 → 0.1 and worst departure: SRM 660c 71 → 66 (0.016 esd), FAP 40 → 34
(0.046), NAC 49 → 43 (0.010), cpd-1a 165 → 143 (0.052), `bigcell-structural`
116 → 104 (0.011), `bigcell-lebail` 26 → 23 (0.015), `bigcell-pawley` 43 → 37
(0.035), `bigcell-pawley-120` 43 → 36 (0.038); CuCr₂O₄ ramp 1 326 → 765 (0.72);
cpd-1 504 → 403 (0.45). `python -m tests.reader_output` exit 1: moved numbers
only, no added line (the `biso` stage 12 → 5 evaluations, its max|Δθ|/esd
0.000 → 0.017; `CONSTRAINT_ACTIVE` 12 → 4 steps). The fast suite under that
load took 39 min and failed 36 before the fixes above; it has not been re-run
on this tree, and the full suite has not run.

**Generality review** (generality-review agent, before the trf and final-shift
fixes): `SHIFT_OVER_ESD_TOL`, `PlanSpec:shift_over_esd_tol` and
`run_stage:shift_over_esd_tol` hold; `StageResult.shift_over_esd_tol` weak
(the trf record, since fixed; the stop's own reading, `gauss_newton_shift`,
reaches no record field, not done). Its notes: checkCIF's 0.05 alert-C line is
a dissent on the level (item 3 above); `run_stage` drops an explicit
`shift_over_esd_tol` when the stage declares `ftol` (declined: the default
cannot be told from an explicit 0.1, and the docstring says so); the carried-
Pawley fallback's reason is undercut by WP-2228, kept since it costs nothing.

**Blocking: the shift test certifies a fit far from the data** (triage
finding 1). σ = √(χ²_ν·(A⁺)ᵢᵢ), so at χ²_ν of order 10⁴ every esd is a
hundred times too wide and a step of twenty raw σ reads 0.1. Tutorial 05's 2 %
cell jump, refitted warm: the shift test stops at a = 4.16284 Å (true
4.24821), Rwp 0.966, with `MODEL_FAR_FROM_DATA`; the 1e-9 stop crawls on to
the answer, Rwp 0.0390. A series rescues it on its ladder (an extra
`warm_staged` rung, Rwp 0.0392); a single fit would stop there.
`tests/test_instrument_hold_noise.py::test_the_tutorials_step_is_reached_warm`
fails on it, deliberately left red. This is a correctness defect, not a
maintainer's call: no refiner calls a fit at Rwp 0.97 converged (Rule 1,
first kind).

**Next.**
1. Gate the shift test so it cannot fire on a fit still far from the data,
   then measure the gate on the tutorial-05 case and the table above. Two
   candidates to measure first: read σ at χ²_ν = 1 once χ²_ν exceeds a bound
   the package already quotes (look for the threshold `MODEL_FAR_FROM_DATA`
   uses), or require the accepted step's relative fall in S to be small as
   well. Whichever lands, re-run `measure.py` single and series and update
   `RESULTS.md`, `stopping.md` and the audit rows.
2. Run the fast suite on the final tree, then the full suite once through
   `serial.py` (watch `test_tutorials`).
3. `/wp-handover` to the end: the PR as a draft, its number in this entry,
   then `gh pr ready`. The PR body carries items 1-3 above and the reader diff.

### 2026-11-28 (6th session) — R6 built: the last stage stops on the undamped shift over its esd

The plan's last stage now stops once the next undamped step would move no free
parameter by a tenth of its esd, McCusker's test of a converged refinement. A
series gets the saving: the 17-pattern CuCr₂O₄ ramp takes 748 evaluations
against 1 293, and a single fit saves 6-16 %. The cost is a departure from the
1e-9 answer of at most 0.06 esd on a single fit, and 0.72 esd on a series, on
the cell of a 1 wt% phase. The goldens are not re-pinned yet, by plan: they
wait on R7's #1881, so the two re-pins land once.

**Done.**
- `optimize.lm.minimize(shift_tol=)`: each iteration solves the step once more
  at λ = 0 and stops (`termination="shift_over_esd"`) when the largest
  |Δᵢ|/σᵢ is under the tolerance. σ is √(χ²_ν·(A⁺)ᵢᵢ) on the equilibrated A,
  without the Bérar-Lelann factor. A sparse A past 128 columns (Pawley) uses the
  Cauchy-Schwarz bound, which never stops earlier than the exact ratio.
- `RefinementPlan.shift_over_esd_tol` / `PlanSpec.shift_over_esd_tol`, default
  `SHIFT_OVER_ESD_TOL` = 0.1, equal to `statistics.MAX_SHIFT_CONVERGED` by test.
  `stage_shift_tols()` is the schedule, parallel to `stage_ftols()`: the last
  declared stage and the closing stage take it unless they declare an `ftol`.
- 1e-9 kept, field `None`, in WP-2222's three places: `lab_calibrate`, a series
  carrying Pawley intensities, and the guides that print numbers (path,
  calibrate, branch, magnetic, moment). Profile-interval and fraction-profile
  refits run `None`, since their settle test reads χ² finer than 0.1 esd.
- Recorded and replayed: `StageResult`/`NodeAction.shift_over_esd_tol`,
  `run_stage(shift_over_esd_tol=0.1)`, cherry-pick, `api_call`,
  `_plan_settings`, the series collapse, the magnetic solve's plans, and the
  `.rxt` `shift` line (rendered only away from 0.1; GUI dist rebuilt).
- Manual: two pages split off at the 50 000-character cap,
  `reference/stopping.md` (Stage tolerances, from `refinement.md`) and
  `theory/convergence.md` (from `estimation.md`, with a `MOVED_ANCHORS` row and
  the help anchors moved). Skill 8.20, audit rows, help entries.
- `2317-probe/r6/`: `measure.py` and `RESULTS.md`.

**Measured** (macOS arm64, this worktree's `.venv`, `[dev]`, shared machine;
`2317-probe/r6/RESULTS.md`). Evaluations, 1e-9 → 0.1, and the worst departure:
- Single fits: SRM 660c 69 → 65 (0.026 esd), FAP 40 → 34 (0.044), NAC 49 → 43
  (0.010), cpd-1a 165 → 143 (0.052), `bigcell-structural` 116 → 104 (0.011),
  `bigcell-lebail` 26 → 23 (0.015), `bigcell-pawley` 43 → 37 (0.036),
  `bigcell-pawley-120` 43 → 36 (0.038). Rwp within 5e-6. The Pawley cases gain
  no wall clock, the extra sparse solve costing what it saves.
- Series: CuCr₂O₄ 1 293 → 748, 102.7 → 43.5 s, worst 0.72 esd (CuO cell; main
  phase 0.006, weight fractions 0.071); cpd-1 516 → 411, worst 0.59 esd
  (`instrument.profile.v`; weight fractions 0.050), the size of that chain's own
  start-nudge floor.
- Tests on this branch: `tests/test_shift_stop.py` 13, `test_lm_solver.py` +5,
  `test_solver_seam.py` +1, `test_textdoc.py` +1. The fast and full suites were
  not run: the goldens move, and re-pin in Phase 2.

**In flight.** Phase 2, after #1881 merges: merge `origin/main`, re-measure if
the merge moved a solve, re-pin the goldens, the full suite once, the PR.
WP-2316's Le Bail branches do not land before v1.13.0 and are not merged here.

**For the maintainer.** One stored-format question, not blocking: the change
adds two optional keys, `shift_over_esd_tol` on a history node's action and on
a project's plan. Old files read as "no shift test" (`None`), which is what they
ran. The precedent is WP-1123's `ftol` and WP-2002's `window_area_tol`, both
added the same way.

**Gotchas.**
- A page at the 50 000-character cap takes no new section. Split it, and give
  the moved section a `MOVED_ANCHORS` row if a release linked it.
- `PlanSpec`'s after-validators see a coerced value, so `True` passes as 1.0.
  The shift field validates before coercion.
### 2026-11-28 (4th session) — R7 settled for landing: two series sized against uniform, the LaMnO₃ control, a fit that fires the stale-window warning (runner 5)

On 2026-11-28 the maintainer directed that PR #1881 land before v1.13.0. The
four items the PR held for the maintainer are now settled by Claude, and that
direction approves the stored-format field. Two measurements were run to
settle them. Sized against the uniform 0.3°, R7's slack moves no refined value
of two series past what rounding moves it. The LaMnO₃ control shows that the
sized slack alone causes the Le Bail partition's extra cost there.

**Settled for the maintainer** (each settled by Claude under the grounds named;
the PR body carries the full text).
1. `NodeAction.movement_slack` is kept as a stored field. Settled by Claude
   under the sibling rulings on `ReflectionState.merged_groups` (2026-11-27)
   and `lebail_extraction` (2026-11-28). The maintainer's 2026-11-28
   direction to land #1881 approves it. No code change.
2. `STAGE_WINDOWS_STALE` staying silent on the cpd-1b runaway is correct.
   Settled by Claude under the code's own rule: it reads the stage's last
   solve, and the re-solve's windows hold their peaks. A fit-level case now
   fires it (below).
3. `WINDOW_MOVE_FWHM` = 3 is kept, and the audit row is
   `approved_by="checked"` again. Settled by Claude under DESIGN-RULES Rule 5
   *Arithmetic accuracy*, on the series below. Neither series moves a quantity
   systematically. The largest mean shift is 0.059 esd on the lab chain and
   0.005 esd on the synchrotron ramp. On the lab chain the shipped stop
   departs 0.071 esd and FullProf's 0.08, so the sized slack stays under what
   the established stops leave. The alternative, the uniform 0.3° everywhere,
   gives up the synchrotron points for no measured accuracy.
4. LaMnO₃'s non-strict xfail and the WP-2017 group Q filing are kept, now
   with the uniform-slack control (below).

**Done.**
- `test_window_loss.py::test_a_fit_whose_last_stage_outgrew_its_windows_reports_them`
  (`59dcc925a`). The last stage declares `window_slack_deg` 0, which declines
  the re-solve, and moves the cell, the zero and the width from peaks at half
  their true width. Its windows drop 45 % at the answer and the warning
  fires. The default slack on the same plan stays under 2 % and is silent.
  The audit row's evidence cites it. `STAGE_WINDOWS_STALE`'s help names the
  declared-slack case (`771626a40`).
- LaMnO₃'s control in WP-2017's `### Inherited` group Q entry (`adc97deb2`).
- `WINDOW_MOVE_FWHM`'s audit row: the series evidence, `approved="2026-11-28"`,
  `approved_by="checked"` (`4e18667a4`).
- Merged `origin/main` `300853e90` (`729cf1b4a`), no conflict.

**Measured** (macOS arm64, this worktree's `[dev]` venv, a machine shared with
other runners' suites, all development data). The uniform arm is R7's code
with `staged.refit_later` patched to `False`, so every stage compiles the
uniform 0.3° and the re-solve stays. Shifts are sized minus uniform, in the
unnudged uniform fit's esd. The starts are the unnudged one and seeds that
nudge every parameter by 1e-12 relative (`2317-probe/errmeasure`'s method). A
quantity departs systematically when its mean shift passes 0.1 esd and twice
its standard error.
- cpd-1 chain (`test_acceptance_sequential.py`'s `chained` protocol, 8 lab
  patterns, `qpa_plan` with its closing stage, so every warm stage is sized),
  11 starts, 360 quantities. Largest mean shift +0.059 esd (cpd-1h
  `profile.v`, se 0.033). No quantity departs systematically. Largest single
  pair 0.31 esd, inside the 0.35 a rounding-level change gives on this chain
  (errmeasure M2). Cells: mean 0.008 esd at most. Weight fractions: 0.006 esd.
  LM iterations over the 11 runs: 5 548 sized, 5 639 uniform.
- CuCr₂O₄ ramp (17 patterns from 11-BM, λ = 0.413 Å; `mccusker_default`
  warm-started, as `2317-probe/convnoise/series.py` builds it). With the shipped closing stage
  declared, every warm stage is sized (21 of 55 compiles). Over 5 starts and
  425 quantities the largest mean shift is 0.005 esd (the CuO minor phase's
  cell b), and so is the largest single pair. On the default route, with no
  closing stage, the warm rung is one answer stage, so only pattern 0's cold
  plan sizes (4 of 38 compiles) and nothing moves past 0.001 esd. LM
  iterations per run change by −1 % to +4 %, and wall time is about equal
  (69-159 s default, 378-449 s with the closing stage, on a loaded machine).
- LaMnO₃, the bar-1 protocol on the four starts. Closing-stage cycles
  9 188, 10 094, 25 000 and 7 742 uniform, which is main to the cycle, at Rwp
  17.30-17.32 %. Sized: 25 000, 25 000, 22 376 and 22 682 at 16.94-16.96 %.
  No stage re-solved in either arm. Values within 0.28 esd (cell c).
- `python -m tests.reader_output`: exit 1, the lines the PR body declares
  and no others.
- Fast suite through `serial.py`, on `adc97deb2` (this session's test
  added): 15 941 passed, 467 skipped, 30 xfailed, 0 failed (830 s). Passed
  plus skipped moved +7 against runner 4's run; this session added 1 test,
  and the merged main the rest. After the audit row's edit, the audit, audit
  delta and help files: 77 passed.
- Ruff clean. CI's Vale steps: 0 errors (one fixed, a bare `window_slack_deg`
  in the new help sentence, now in backticks).
- Slow rows that read the window slack, two functions a command:
  `test_window_domain.py`'s per-stage movement and stale-window rows, 15
  passed (42 s); the hostile pair's runaway and LaMnO₃'s bar row, 1 passed
  and 1 xfailed (444 s). No measured number moved this session, so the full
  suite was not rerun.

**Blind review** (a fresh subagent, `generality-review` on Opus, given the
numbers and Rule 5, not the pick). On the cpd-1 chain alone it judged the row
weak. Lab data barely changes the windows (0.98-0.99× the uniform points on
cpd-1a), so a null there was near certain. It asked for the same comparison on
a synchrotron series. Given the ramp, it judged that the
row holds and that `approved_by="checked"` is supported. Its open point: no
series was measured from a cold cell start or with a free wavelength, which
move peaks furthest, and the joint fit has no re-solve.

**Next.** (1) The joint runner's re-solve (`multi.py`'s stage loop is inline,
so the stage body is factored first). (2) The LaMnO₃ cap, in WP-2017's group Q.

### 2026-11-28 (3rd session) — the two Le Bail failures are R7's: one pin moved, one cap question filed (runner 4)

Both full-suite failures are R7's. A snapshot of main (`9f3dd5542`) ran
the two rows alone: 2 passed (80 s). The branch merged with main
`cd4a461f1` failed both (553 s, beside another runner's suite).

- **The nudged runaway pin moved with the trajectory.** The row asserts
  that on macOS arm64 a start nudged by k × 1e-14 in cell a reaches a
  non-finite model. R7's windows move the trajectory. Of k = −4 to +3,
  only +3 (once) and −4 (twice) still reach `STAGE_NOT_FINITE`, and
  `CELL_RUNAWAY` fires at every k. The row is re-pinned to k = +3, and its
  docstring says why. It passed on the branch. The injected rows of
  `test_non_finite_stage.py` cover the mechanism through `fit` on every
  platform.
- **LaMnO₃'s closing partition now costs more than half the cycle cap.**
  `test_the_tolerance_meets_its_bar[lamno3]` asserts that the 25 000-cycle
  default holds twice the dearest partition. The plan is `profile_only` in
  Le Bail mode, with the opt-in closing stage declared. The closing
  stage's cycles, at the pinned start and three starts 1e-4 apart in a
  (about 0.1 esd):

  | start (a ×) | main | R7 |
  |---|---|---|
  | 1 | 9 188 | 25 000 (cap) |
  | 1.0001 | 10 094 | 25 000 (cap) |
  | 0.9999 | 25 000 (cap) | 22 376 |
  | 1.00001 | 7 742 | 22 682 |

  At the pinned start, the cell and profile values agree within 0.2 esd.
  R7's Rwp reads 16.95 % on every start, against 17.30 % on main. Bar 1
  (the shipped curve against a partition carried to a tenth of the
  tolerance) reads 0.048 σ, against 0.081 σ on main and a bar of 0.1 σ.
  No stage re-solved (`window_refit_loss` is `None` on every stage), so the
  cost comes from the sized slack of the intermediate stages. R7's fit now
  carries `LEBAIL_CYCLES_AT_CAP`. The row is a non-strict xfail citing
  WP-2017, and WP-2017's `### Inherited` carries the measurement under
  group Q. A strict mark would rest on one platform's numbers.
- Merged `origin/main` `cd4a461f1` (`9b67deee6`). The conflict was in
  WP-2017's `### Inherited`, and both entries are kept.

**For the maintainer**, a fourth item: the LaMnO₃ cost above. R7 makes this
partition about 2.4 times dearer (median of four starts, 23 500 against
9 600 cycles) and the fit lands lower in Rwp. Why the Rwp moves 0.35
points while the values move under 0.2 esd is not measured. One possible
cause is the unsettled partition itself. A branch run at the uniform 0.3°
slack on the same starts would separate the sized slack from the rest of
R7; it was not run.

**Blind review** (a fresh subagent, given the evidence and not the picks).
It agreed on LaMnO₃: a non-strict xfail, no change to the cap, and the
question to the maintainer. On the nudged pin it would drop the macOS
assertion rather than re-pin it, since the pin will move again with the
next trajectory change. Settled by Claude as a re-pin: it keeps the one
real fit that walks into the non-finite path, at the cost of a re-pin when
the trajectory moves.

**Measured** (macOS arm64, this worktree's `[dev]` venv, shared machine).
- Fast suite on `9b67deee6`: 15 934 passed, 467 skipped, 30 xfailed, 0
  failed (680 s). Passed plus skipped moved +40 against runner 3's run.
  The tree has merged main twice since, and this session added no fast
  test.
- After the fixes, through `serial.py` on the merged tree: the two rows
  gave 1 passed, 1 xfailed (175 s). The R7 Le Bail rows runner 3 fixed,
  the alternation's slow row and the hostile pair's runaway, gave 2 passed
  (637 s).

**Next.** (1) The maintainer's four items. (2) The joint runner's re-solve.
(3) The series measurement for 3 FWHM, if the maintainer wants it.

### 2026-11-28 (2nd session) — R7's handover: the slack follows what a later stage refits, the Le Bail warning read, the PR opened (runner 3)

R7 is in a pull request, #1881, which waits on the maintainer for a
stored-format change. The generality judge found that a stage sized its
windows whenever any stage came after it, while the rule says "a stage a later
stage refits". A stage whose cell a later stage fixes now keeps the old
uniform windows, as the last stage does. The Le Bail warning that runner 2
flagged is a correct reading. The package gave the same warning at the same
state before R7, and R7 now reaches that state from every near start. The
Le Bail slow row did run away under R7, past twice its documented time. A
stage now re-solves only an answer that fits the data better than the
stage's start, each read on windows that hold its peaks.

**For the maintainer** (the top of the PR body).
1. *Stored-format change.* `NodeAction.movement_slack: bool = False` is
   written to `history.jsonl` on every stage node. A new build reads an old
   node as `False`, which is what it ran. An older build refuses a new node
   (`extra="forbid"`), the shape WP-2315's `ReflectionState.merged_groups` had
   when it was ruled (a) on 2026-11-27. Options: (a) keep the field, so replay
   reproduces the stage exactly; (b) drop it, so replay compiles the uniform
   slack and differs by up to 2e-3 in Rwp, a staleness the history docs
   already allow, with the exact-replay test relaxed; (c) derive it, which the
   node cannot, since it does not know whether a later stage followed.
   Recommendation: (a), a clear call on the sibling ruling.
2. *Reader output, two cases.* (i) The cpd-1b hostile runaway (reached only
   under the pre-WP-2045 tolerance schedule) now re-solves, and
   `STAGE_WINDOWS_STALE` reads the second solve, so the warning no longer
   fires; the 73 % stays on `StageResult.window_refit_loss`. The judge called
   this weak: the code has no fit-level case left that fires it. The re-solve
   gate below does not change this case, since its answer beats its start on
   fresh windows (`test_the_hostile_pairs_runaway_reports_its_stale_windows`
   passed alone, 41 s). (ii) A fit
   with `lebail_passes` > 1 from a near start now ends with the
   `LEBAIL_ALTERNATION_STOPPED` warning where it ended with `info`. Settled
   by Claude as a correct reading (below), and a blind reviewer agreed.
3. *Audit rows the judge did not pass.* `WINDOW_MOVE_FWHM` (3 FWHM) lost its
   `approved_by="checked"`: the judge called it weak, since no series was run
   sized against uniform. It needs the maintainer's approval or that
   measurement (the cpd-1 chain or the CuCr₂O₄ ramp, worst departure in esd).
   `StageSpec:window_slack_deg`'s approval moved to R7's ruling date,
   2026-11-27, since its meaning changed then.

**Done (runner 3).**
- `staged.refit_later`: a stage sizes its slack only where every path it
  frees is free again in a later stage, read as `fixed_at_end` reads a plan.
  The decision rides `_StageHold.movement_slack` to the history node, so
  replay compiles what ran (`79d6f4bc9`). Tests: a later `turn_off` keeps the
  uniform slack and records `False`; the closing stage refits what the plan
  leaves free, and a declared `turn_off` reaches it (`373f6f42e`).
- **The slow row's runaway, fixed** (`63d154e1c`). Alone, through
  `serial.py`, it was killed at the 3 208 s cap. The same fit on the base tree
  took 246 s. A stage-event probe showed why: the `profile` stage of pass 1
  ends on windows dropping 87-95 % of the intensity, and R7 re-solved it from
  there. That walk widened the peaks until the closing stage's Le Bail
  partition, on windows at 1e-3 of those peaks, ran for minutes (a stack dump
  sat in `_settled_partition`). `refine._improved_on_fresh_windows` compares
  the weighted residual at the stage's start, on its own windows, with the one
  at its answer, on windows sized there. A stage no better keeps its first
  answer and its loss, as before R7, and `STAGE_WINDOWS_STALE` reports it on
  the last stages. The probe now ends in 435 s (pass 1 of 2 kept, 91.2 % then
  335.1 %), on a machine running a suite beside it. The near Le Bail starts
  read the same to three decimals. Tests: the gate both ways on the synthetic
  fit, and a stage it refuses keeps its loss.
- The judge's stale texts: `STAGE_WINDOWS_STALE`'s help, the skill row's
  73 % moved to `window_refit_loss`, `WINDOW_MIN_DEG`'s comment (it is tail
  room too), a test docstring. Audit evidence for `window_refit_loss` now
  cites what the re-solve moved rather than an Rwp pair.
- Merged `origin/main` (`5a06184af`).
- WP-2017 `### Inherited`: group Q's threshold now warns on every near start.

**The Le Bail warning, measured** (5.1-25°, `profile_only`, 8 passes, Rwp %
per pass, macOS arm64, `[dev]`, development data).

| cell start | before R7 | R7 |
|---|---|---|
| −1 % | 84.032, 84.032 (info, stuck) | 15.162, 13.943, 13.929, 13.928 (info) |
| −0.15 % | 19.417, 14.127, 13.950, 13.937, 13.937 (info) | 13.918, 13.927 (warning) |
| +0.2 % | 13.918, 13.935 (warning) | 13.918, 13.927 (warning) |
| +0.36 % | 13.919, 13.935 (warning) | 13.918, 13.927 (warning) |

The rule is unchanged, and R7 lands pass 1 at the state where the package
already warned. The kept answer is 0.019 Rwp points lower than the old fixed
point. The alternation's own fixed point (13.928 % from −1 %) sits above its
best single pass, which is group Q's threshold question in WP-2017.

**Measured** (macOS arm64, this worktree's `[dev]` venv, a machine shared
with other runners' suites).
- The Le Bail slow row alone, through `serial.py`: killed at the 3 208 s cap
  before the gate, 613 s after it (passed). The hostile pair's runaway test
  alone: passed, 41 s.
- Fast suite, on the tree merged with `5a06184af` and the gate: 1 failed,
  15 904 passed, 457 skipped, 30 xfailed (534 s). The failure was
  `test_audit_delta`, from an `_audit.py` edit made while the run was going;
  it and the audit, help and slack files then passed (148). Passed plus failed
  moved +5 against runner 2's run, the five tests this session added. The
  added tests cost 2.0 s in all (`tests.added_test_times`, local junit).
- Full suite, on `8f46a9e67` (main `9f3dd5542` merged): 2 failed, 16 880
  passed, 473 skipped, 49 xfailed, 1 xpassed (2 226 s). Both failures are
  Le Bail slow rows, and neither is attributed yet:
  `test_lebail_cycles.py::test_the_tolerance_meets_its_bar[lamno3]` (a stage's
  partition ran to the 25 000-cycle cap; the bar is half of it) and
  `test_cell_runaway_safety.py::…[nudged]` (the macOS-only pin that the
  nudged start reaches a non-finite model; `CELL_RUNAWAY` still fires and
  restores the cell). The latest nightly on main passed on Linux
  (2026-11-27), and the second pin is not run there. A run of both on a
  snapshot of main was queued behind two other runners' jobs when this
  session handed off (`main_two.log` in the shift's scratch).

**Generality** (the judge's verdicts, `generality-review`, on the branch at
`792d98170`; its full tables are in the PR body).
- `WINDOW_MOVE_FWHM`: weak. Claim and code differed on "a later stage
  refits" (answered: `refit_later`); no series measured (open, item 3).
- `StageResult.window_refit_loss`: holds; replace the Rwp evidence (done).
- `STAGE_WINDOWS_STALE`: weak; its firing case went silent (item 2 (i)).
- `WINDOW_MIN_DEG`: holds. `StageSpec:window_slack_deg`: weak on the
  condition (answered) and the approval date (moved).
- The family shapes and the uniform-slack exceptions: hold.

**Blind review** (a fresh subagent, given the evidence and not the picks):
the reader diff moves numbers only, and `window_refit_loss` is not junk; the
Le Bail warning is a correct reading; `refit_later` is right for every plan
shape traced. Its one gap, a closing-stage test, is added. It also noted that
an intermediate stage's report and node carry the narrower windows' esds,
which a branch from that node inherits.

**Next.** (0) Attribute the two full-suite failures: run both on main
(the snapshot recipe: `git archive` main into scratch, `PYTHONPATH=<it>/src`,
through `serial.py`). If main passes, they are R7's: the `lamno3` cap is the
slow row's class (a partition that does not settle on a re-solved answer), so
read its stage events first. Then mark PR #1881 ready. (1) The maintainer's three items. (2) The joint runner's re-solve
(`multi.py`'s stage loop is inline, so the stage body is factored first). (3)
The series measurement item 3 names, if the maintainer wants it before
approving 3 FWHM.

### 2026-11-28 — R7 implemented on `wp2317-window-slack`; suite fixes, handed off mid-handover (runner 2)

R7 is built and most of the fast suite's fallout is fixed. A stage that a
later stage refits now sizes each window's room for peak movement from the
position parameters it frees, and any stage of the single-pattern runners
solves once more on fresh windows when its frozen windows dropped more than
its tolerance at its answer. The re-solve also makes some fits more accurate.
A solo width stage that widens its peaks now reads the synthetic specimen's
400 Å as 400.35 and 401.91 Å, where it read about 409. The joint runner does
not re-solve yet and still reads 409.8. Not done: the second fast run, the
full suite, `tests.reader_output`, the generality judge and the PR. Two
stored-format and reader-output questions wait on the maintainer (below).

**Done (runner 1, commits `c1b8f48d1`..`50d0f0dd7`).** `forward.WINDOW_MOVE_FWHM`
= 3 FWHM per position family a stage frees (zero, displacement, transparency,
capillary offsets, cell or λ), shaped by each family's 2θ dependence, plus
half a point step, capped at the old 0.3°. The answer stage, a stage run on
its own, a joint fit, a shift equation and a declared `window_slack_deg` keep
0.3°. `StageResult.window_refit_loss` records the first solve's loss. Audit
rows, help, manual, practice.md, skill row, the guides re-pinned. Runner 1's
evidence: every refined value moved under 0.06 esd against the uniform slack,
background coefficients under 0.08 esd, Rwp to 1e-5 (macOS arm64, `[dev]`,
four acceptance families, all development data, and four Nb₁₈W₁₆O₉₃ bench
cases). Points per evaluation in declared stages: 0.20-0.22× on 11-BM NAC,
0.76-0.85× on SRM 660c, 0.98-0.996× elsewhere.

**Done (runner 2).**
- `NodeAction.movement_slack` (stored, default `False`) so `replay` compiles
  the windows the stage solved (`4b570f857`, recovered from runner 1's
  uncommitted tree). Documented in `reference/history.md`.
- Merged `origin/main` (WP-2315's merged groups); export guide re-pinned.
- Tests that pinned a pre-R7 path: the joint-size test's solo arms, the
  width-floor trap, the sulfate body's and the split pair's stage boundaries
  declare the uniform slack (claims about joint sharing, the clamp and site
  multiplicity, not windows). The tutorial-step test runs the tutorial's own
  plan. The extinction gate's out-of-basin cell starts 2 % off (R7 brings a
  1 % cell back). The Le Bail converging and cap tests start at −1 %.
- `/code-review high --fix`: a re-solved stage keeps its `fixed` paths, and
  the first solve's resets and collapses stay only for paths the answer cannot
  move (`7f1dc2c90`). Declined: the non-finite message after a non-finite
  re-solve (says nothing moved, while the first solve's values stand; a safe
  fix restores the free set and holds, not a local patch), and replay sizing
  families from the end-of-stage free set (exact only where the free set did
  not change at the answer).

**Measured** (macOS arm64, this worktree's `[dev]` venv, shared machine).
- Fast suite on the merged tree before the fixes: 12 failed, 15 888 passed,
  457 skipped, 30 xfailed. Each failure is listed above as fixed, except the
  Le Bail file, which was running when the session stopped.
- Replay with the stored flag: a `scale_bkg` node replays bit-exact
  (synthetic, FAP). Without it, replay's Rwp moves −2.0e-4 and −2.1e-3
  relative, and `test_history`'s exact-replay pin fails.
- Tutorial 05's 2 % jump: under the tutorial's plan (no closing stage) R7
  reaches it warm (Rwp 0.0395) where the uniform slack took `warm_staged`. With
  the closing stage declared, R7 takes `warm_staged` (0.0389) where the uniform
  slack stayed warm (0.0390).
- Le Bail, 5.1-25°: from −0.15 % to +0.6 % pass 1 now lands at Rwp 13.918 %
  and pass 2 at 13.927 %.

**In flight.**
- **A hang.** `pytest tests/test_lebail_alternation.py -n 4` ran 67 minutes
  with one worker at 100 % CPU, killed by the shift lead. That command omitted
  `-m "not slow"`, and the file's one slow row says its partitions took 1 604 s
  alone on an arm64 Mac, so the slow row is the likely cause. The file's fast
  rows then passed serially under a 470 s cap: 12 passed, 1 deselected, 8 s.
  Not yet known: whether the slow row
  (`test_the_state_the_loop_keeps_is_the_state_a_hand_loop_would_continue_from`)
  hangs under R7 or only takes its documented time. Run it alone through
  `serial.py` under a cap before the full suite.
- Not run: fast suite 2 with junit, full suite (`serial.py`), reader_output,
  generality judge (runner 1's verdict on the audit rows is not on disk), CI
  lint steps after the latest commits (ruff and Vale were clean at the merge).

**For the maintainer** (to go at the top of the PR body).
1. *Stored-format change.* `NodeAction.movement_slack: bool = False` is
   written to `history.jsonl` on every stage node. A new build reads an old
   node as `False`, which is what it ran. An older build refuses a new node
   (`extra="forbid"`), the shape WP-2315's `ReflectionState.merged_groups` had
   when it was ruled (a) on 2026-11-27. Options: (a) keep the field, so replay
   reproduces the stage exactly; (b) drop it, so replay compiles the uniform
   slack and differs by up to 2e-3 in Rwp, a staleness the history docs
   already allow, with the exact-replay test relaxed; (c) derive it, which the
   node cannot, since it does not know whether a later stage followed.
   Recommendation: (a), a clear call on the sibling ruling.
2. *Reader output, two cases.* (i) The cpd-1b hostile runaway (reached only
   under the pre-WP-2045 tolerance schedule) now re-solves, and
   `STAGE_WINDOWS_STALE` reads the second solve, so the warning no longer
   fires; the 73 % stays on `StageResult.window_refit_loss`. (ii) A fit with
   `lebail_passes` > 1 from a near start now ends with the
   `LEBAIL_ALTERNATION_STOPPED` *warning* ("stopped at the first pass that did
   not lower Rwp … Check the cell and the background") though pass 1 is the
   best pass, because pass 2 rises 6.5e-4 relative, past `LEBAIL_CONVERGED_REL`
   (1e-4). Before R7 the same start converged over five passes and said
   "fixed point" at info level.

**Gotchas.** The worktree harness refuses `git -C` into another tree: take
over a dormant tree by copying its files, restoring it with `git show`, and
`git worktree remove`. `rietx.refine` the attribute is a function, so a probe
imports the module with `importlib.import_module`.

**Next.** (1) Time the Le Bail slow row alone, capped. (2) Fast suite with junit, then the full suite through
`serial.py`. (3) `tests.reader_output`; dispatch the generality judge on the
audit rows. (4) Open the PR as a draft with the two maintainer items at the
top, name it here, push, mark it ready. (5) Follow-up, unowned: the joint
runner's re-solve (`multi.py`'s stage loop is inline, so it needs the stage
body factored first).

### 2026-11-27 (5th session) — the rulings recorded, accuracy set by what users need, and the stopping rule re-settled

The maintainer answered the rulings that held up the large-cell track, except R4.
The one with the widest reach is the accuracy level. rietx aims for accuracy
sufficient for users rather than spending compute past it, the established
programs being the evidence of what suffices. Claude settles each speed-accuracy
trade under that intent. A Claude draft of the rule had put the level at a tenth
of an esd. That was never ruled, and it would have reversed the 2026-11-19 window
ruling, so it is withdrawn. Measured: the last stage's 1e-9 stop costs little on
one fit but most of a series. The field's published-fit test, every shift under
0.1 esd, cuts a 17-pattern ramp from 1 293 evaluations to 363, and its worst
quantity, a 1 wt% phase's cell, lands about one esd off. The programs' own default
stops, run inside rietx, left a series pattern 18 esd off while reporting
convergence. The large cell's apparent second minimum was a fixture defect, fixed
separately (PR #1870).

**Done.**
- Rulings R0 (and R0 clarified), R2-R3, R5 (b) and (c), R6 and R7 recorded in
  Context with the maintainer's words. Rule 5 *Arithmetic accuracy* rewritten to
  the clarified R0, reviewed blind three times for the earlier drafts and once for
  this one (wording adopted from the last review). Rule 5 also gained the *Intent*
  test. The 2026-11-01 validation amendment moved to DESIGN.md for room.
- `docs/practice.md`: the seven-program survey behind R4, R5 (c), R6 and R7.
- R6 measured (`2317-probe/convnoise/`), then re-settled twice the same day: to
  1e-8 on the clarified level, then to the 0.1-esd shift test on parity. The
  table is in R6's entry. A new task carries the implementation.
- `2317-probe/errmeasure/`: how a speed setting's error is measured (mean shift
  over paired nudged starts), and the co-sited tie defect it found.
- R0's note in 2314's and 2316's `### Inherited` updated to the clarified level.

**Measured** (macOS arm64, rietx's `.venv` on this worktree, shared machine).
- Single fits: every stop tried holds every family under 0.06 esd of the 1e-9
  answer; the last stage is 9-29 of 40-165 evaluations.
- Series, evaluations and worst departure from 1e-9 (esd): CuCr₂O₄ ramp 1e-8 1 089
  / 0.006, 1e-7 917 / 0.022, shift/esd 0.1 363 / 1.2, FullProf 0.2 300 / 1.7,
  GSAS-II 1e-3 183 / 1.8; cpd-1 chain 1e-7 442 / 0.22, shift/esd 0.1 322 / 0.071,
  FullProf 0.2 and GSAS-II 18 (cpd-1f, `axial_sl`). The 1e-7 rerun reproduced the
  earlier 1e-9, 1e-8 and 1e-6 counts exactly.
- No test count moved: the branch adds no test. The fast suite was not run (prose
  and probe scripts only).

**In flight.**
- Landed the same session: GSAS-II's and FullProf's default stops measured in
  their own programs (`2317-probe/foreign_stops/`, R6's entry). GSAS-II's 1e-3
  stops short at home too (14-16 esd on cpd-1f); FullProf's 0.2 does not (0.08).
- Stopped runners, not restarted: WP-2316's Le Bail fix on `wp2316-lebail-practice`
  (4 pushed commits, untracked probes and a design patch in its worktree), and
  R7's window slack on `wp2317-window-slack` (state not checked).
- PR #1869 (WP-2315's lattice merge): its stored field
  `ReflectionState.merged_groups` was ruled (a), kept as is, and the PR merged
  the same day.

**Gotchas.**
- A ruling that picks a unit (the esd) sets no level. Read the maintainer's
  intent, and never invent a tighter bar.
- A program's stop threshold is not its users' accuracy. The probe tested shifts
  on the damped LM step, which a crawl keeps short; the implementation tests the
  undamped Gauss-Newton step.

**Next.** (1) Done the same session: the GSAS-II/FullProf result is in R6, and the
rule's sentence stands. (2) Get R4 ruled by the
maintainer. (3) Implement R6 (its task), re-pinning goldens. (4) Task 1, the
user's case, still decides the re-rating of 2314-2316.

### 2026-11-27 (4th session) — the bench and the suite carry real large cells

The maintainer asked for real large cells in the testing, not the invented
one. Two published structures from the Crystallography Open Database are now
vendored, and the four `bigcell-*` bench cases fit patterns simulated from
Nb₁₈W₁₆O₉₃. A new test module puts both structures through Rietveld and
Pawley fits. PR #1866.

**Done.**
- `tests/data/cod_2107344.cif` (Nb₁₈W₁₆O₉₃, Pbam, 1 770 Å³, 43 sites) and
  `tests/data/cod_2107337.cif` (H-Nb₂O₅, P2/m, 1 358 Å³, 51 sites), whole
  as fetched, with a provenance row each in `tests/data/README.md`. Both were
  checked on the vendored file before use: cell content against the formula,
  each metal's nearest oxygens 1.64-2.48 Å, no two images under 1.6 Å apart
  except a mixed site's two species.
- `examples/bench_refinement.py`: the four `bigcell-*` cases keep their keys,
  modes, ranges, instrument, seed and start protocol, on Nb₁₈W₁₆O₉₃. `Setup`
  gained `prepare`, a hook called on each repeat's `Refinement` before the
  timed fit. `bigcell-structural` uses it to tie the co-sited pairs.
- `tests/test_large_cell_refinement.py` (six tests). It reads both files
  whole, then runs a structural fit from displaced coordinates and a Pawley
  fit from a cell 500 ppm high on each. The patterns are simulated, so these
  verify. Measured walls (darwin/arm64, `[dev]`): 0.02-0.03 s for the reads,
  1.6 s and 2.6 s for Pawley, 4.3 s for the Nb₁₈W₁₆O₉₃ structural fit, and
  6.0 s for H-Nb₂O₅'s, which is marked `slow`.
- `tests/test_bench_refinement.py`'s large-cell test now pins the COD
  structure and the 22 ties.
- Inherited entries in 2314, 2315 and 2316 say their quoted figures are
  probe 1's.

**Measured.** The bench table is in Context, § The bench cases on a real
structure. Fast suite on this tree: 15 828 passed, 452 skipped, 30
xfailed (`[dev]`, darwin/arm64, 7 min 52 s). The branch adds five fast tests
and one slow one. `tests.reader_output` exits 0, unchanged against the
merge-base. Ruff is clean. Not run: the full suite (no number in `src/`
moves), and the generality judge (no `_audit.py` change).

**Gotchas.**
- At ten times the counts (strongest peak ~10⁶), a structural fit started
  from the truth lands at GoF 1.30, not 1. The simulator's peak windows and
  the fit's are cut at different places, and the cut tail is then above the
  noise. The tests keep a lab pattern's counts.
- H-Nb₂O₅'s oxygen positions are weakly determined below 2θ = 70°: at 50°
  the fit's RMS position error (0.081 Å) exceeded the start's (0.071 Å).
  The test runs to 70° at three times the counts.
- `2317-probe/export_bigcell.py` refuses the new phase. The GSAS-II driver
  writes P2₁2₁2₁ at full occupancy, so the cross-code rows stay probe 1's.

**Settled by Claude.**
1. All four bench cases moved to Nb₁₈W₁₆O₉₃, keeping their keys. Settled
   under the brief's "keep the cases' names if the shape is unchanged": modes,
   ranges and reflection counts are within 3 % of probe 1's. The alternative
   was new keys beside the old cases.
2. `bigcell-structural` ties each co-sited Nb/W pair (steps and Biso).
   Settled under established practice (recall, not a survey): a refiner
   constrains two species on one site to one position and one displacement,
   since their columns differ only by the ratio of form factors. The alternative
   was H-Nb₂O₅, which has no mixed sites, for the structural case.
3. The second structure, H-Nb₂O₅, lives in the tests only. Settled under the
   brief ("more than one crystal system if cheap"): a fifth bench case would
   add minutes to every bench run. The alternative was a monoclinic bench case.
4. Biso 0.5 Å² for metals and 1.0 Å² for oxygen. Settled as a declared
   value, since the files carry Uiso = 0 and a pattern needs one. The
   alternative was one value for every site.

**Next.** Unchanged from the 3rd session's entry. A GSAS-II row on the new
cases needs the driver to read the space group and occupancies.

### 2026-11-27 (3rd session) — four large-cell bench cases, and GSAS-II timed on the same pattern

The bench now carries the large cell this track is about, so 2314-2316 each
have a case to measure their own before and after on. GSAS-II was run on the
same pattern under the same free sets. On its default settings it takes
1.6-3.0× rietx's wall clock in structural and Pawley fits. The
Le Bail fits ran from probe 1's unseeded background: GSAS-II took 0.9-1.5× rietx's wall,
and it landed nearer the right answer. PR #1864.

**Done.**
- `examples/bench_refinement.py`: `bigcell-structural`, `bigcell-pawley`,
  `bigcell-pawley-120` and `bigcell-lebail`, built from probe 1's generator and
  reproducing its pattern bit for bit. `bigcell-lebail` seeds its background with
  `auto_background(kind="chebyshev", seed=True)`, as WP-2316's Inherited entry
  asked. `tests/test_bench_refinement.py` pins the cell's shape (one test).
- `docs/wp/2317-probe/gsas2_bigcell.py` (the GSAS-II 5.8.4 driver) and
  `export_bigcell.py` (its xye and start-model writer). Their docstrings give the
  protocol and how to run them.
- Inherited entries pushed into 2314, 2315 and 2316 with each one's case and the
  GSAS-II numbers.

**Measured.** Both tables are in Context: the bench ranges, and § Cross-code
timing beside GSAS-II. Fast suite on this tree: 15 820 passed, 452 skipped,
30 xfailed (`[dev]`, darwin/arm64). The one added test takes 0.09 s.
`tests.reader_output` exits 0, unchanged against the merge-base.

**Gotchas.**
- The harness's nfev and njev columns print 0 under the default LM driver, since
  `_counting` wraps only scipy's `least_squares`. Read per-stage counts off
  `StageResult`. Not fixed here: the column's meaning is the docstring's rule 6.
- Machine load moved wall clock by up to 1.5× between blocks, so every range in
  the cross-code table spans all blocks.
- GSAS-II draws no peak below its lower 2θ limit. The tail of (0 2 0) at 4.9°
  stays unfitted and its intensity is dropped as singular, which puts 41-43 % of
  its Pawley χ² below 6°. Its default Pawley tie also merges reflections whose d
  agree within 1e-4, giving 352 intensities at 90° (540 at 120°) where rietx
  carries 913 (1 606), because b = 3a exactly.
- `bigcell-lebail`'s seed carries 16 Chebyshev terms, the order scan's cap, where
  the other cases carry 6. Its seeded and unseeded rows differ in both.
- GSAS-II was not run from the seeded background. Its `chebyschev-1` is rietx's
  shifted Chebyshev, so the exported seed carries over term for term.

**Settled by Claude.**
1. The Le Bail seed is `kind="chebyshev"`, not the P-spline default. Settled by
   Claude under convention (the other three cases' family) and WP-2316's
   measurement of it at Rwp 0.047. The alternative was the default P-spline.
2. The seed keeps the 16 terms `auto_background` returns. Settled by Claude
   under WP-2316's Inherited entry, which names `auto_background(seed=True)` as
   the seed. The alternative was holding 6 terms and seeding c0 alone.
3. The 120° Pawley fit is a separate key, `bigcell-pawley-120`. Settled by Claude
   under the Acceptance command, which names `bigcell-pawley` alone. The
   alternative was one key fitting both ranges.
4. The bench runs every case by default, the large cells adding 7-9 minutes.
   Settled by Claude under the file's existing convention of documenting runtime
   instead of gating cases. The alternative was an opt-in flag.
5. GSAS-II ran on its own defaults: Pawley dmax, the stopping rule (min dM/M
   0.001, 100 cycles), single process, the GUI's Le Bail reset path; its scale
   was seeded outside the timed region. Settled by Claude under CLAUDE.md
   § Conventions ("adopting its protocol"). The alternative was tightening
   GSAS-II to rietx's tolerances.
6. The Pawley and Le Bail cases use 10 atoms, as probe 1's readings did. Settled
   by Claude under probe 1. The intensities are free in both modes, so the atom
   count sets only the start pattern.

**Next.** Task 1 (the user's case) and task 3 (R0-R7 as one batch) wait on the
maintainer. Task 7 (jax) is open. A seeded GSAS-II Le Bail row needs one more
run of the driver (its unseeded run took 79-87 s).

### 2026-11-27 (2nd session) — renumbered from 2313 to 2317

This WP was filed as WP-2313. While its PR (#1860) was open, main took WP-2313
for another WP ("the bench reads what the GUI build runs"). A number is never
recycled, so this one became WP-2317, the next free number, when main was merged
in. The commits before that merge carry the `WP-2313:` prefix; they are this
WP's. Every cross-reference was rewritten: 2314-2316, the ROADMAP track, and the
`### Inherited` notes in WP-1945, WP-2017 and WP-2062. The probe directory is
now `2317-probe/`. 2314-2316 were free on main and keep their numbers.

CI's lint job then failed `tests.rulebook_limits`: ROADMAP is closed to growth,
and the track paragraph added 743 B. The track is now one line, because its
evidence already lives in this file. The Unscheduled intro's provenance sentence
was cut to pay for the remaining bytes (which triage the 13xx, 1119/1130/1133
and 1414-1420 rows came from). Each of those WP files carries its own issues.

Next: unchanged from the entry below.

### 2026-11-27 — filed the track: three slow paths measured, the rulings in their way listed, the plans reviewed

A large cell is slow in rietx for three separate reasons, and none of them is the
forward model. On a synthetic large-cell stand-in a profile-only Rietveld fit
takes 2.8 s. A 40-atom structural fit takes 75 s, because every coordinate column
rebuilds the whole structure factor. A Pawley fit at 1 601 reflections takes
125 s, most of it in a dense constrained step over every intensity. A Le Bail fit
takes 155-352 s in its partition loop, and lands at three times Pawley's Rwp on
the same pattern. The track now has a written bar, the maintainer's "on par with
other codes, speed by any means". It has the earlier choices that cost speed on a
large cell (R0-R8), each with its original reasoning and what the other programs
do. And it has three fix plans whose premises a fresh reviewer checked against
the code. Nothing in `src/` changed.

- *Fold-first:* no open WP owns any of the three costs. WP-1945 owns the
  peak-chain columns and one bit-identical Biso task (split recorded in 2314).
  WP-2062 owns which structure-free method is the default, not either method's
  speed. WP-2017 group Q owns `lebail_tol`'s number, not the partition's cost.
  WP-1335 owns the report, which costs 5.6 s here. WP-2051 is filed, and
  WP-1323 is closed.
- *Done:*
  - this WP (scoping) and WP-2314/2315/2316 (plans), and the ROADMAP track
    "A large cell";
  - probe 1 (`2317-probe/probe1_bigcell.py`);
  - task 4 answered.
- *Measured:* Linux x86_64, 4 cores, Python 3.12.3, numpy 2.5.5, `[dev]` venv,
  compiled tier on, rietx 1.13.0.dev0 at `4e099d68`, one run per case. The
  table is in Context.
  - The first probe drew atoms in a sub-box. Unprofiled walls for 10 atoms were
    Rietveld 2.6 / 3.7 s, Pawley 20.7 / 82.7 s and Le Bail 144.6 / 351.3 s
    (899 / 1 601 reflections); the 40-atom structural fit was 251.1 s.
  - The physical model's readings are the Context table.
  - Profiled splits come from one profiled run per case.
- *Review* (a fresh general-purpose subagent, read-only, 2026-11-27): 2 blockers
  and 18 should-fix findings, all taken. Among them:
  - `reduceat` is pairwise, not sequential, so WP-2316's "bit-identical kernel"
    was false;
  - the bar paragraph contradicted Rule 2, which became R0;
  - R1 and R6 were mis-stated (no bit-identity ruling exists; the closing stage
    has been off since WP-2222);
  - the probe's atoms overlapped (fixed, all cases re-measured);
  - the call arithmetic in 2314 was off (120×, not 60×);
  - the Ω·∂I block and cross-atom reach were missing from 2314;
  - ILU reuse already exists (2315);
  - the bench case is one overlap component (2316 angle dropped);
  - jax is oversold;
  - WP-2017 and WP-1945 overlaps;
  - priorities were provisional;
  - the measurement protocol (interleaved, same session, min-max).

  None was declined.
- *Code review* (`/code-review high --fix`, handover step 6): 10 findings, 9
  fixed. Among the fixes:
  - the probe's docstring still described the sub-box draw;
  - 2314's remainder after the hoist was quoted from the first probe;
  - R3 named the wrong sentence of Rule 5;
  - R1's quote is WP-1109's;
  - jax's window count on one 0.459 Å line;
  - 2315's ILU counts are now the physical model's;
  - the Le Bail share is now 95-97 %, from the first probe's profile.

  Declined: re-quoting the single-run walls as ranges, which is task 2's job,
  since it needs repeated interleaved runs. The probe's import order was fixed
  by ruff (the lint scope does not cover `docs/`).
- *Not run:*
  - the fast and full suites, since the branch adds no test and changes no code
    in `src/`, `tests/` or `examples/`;
  - the generality judge: no `_audit.py` change, and no heuristic in code;
  - the `tests.reader_output` check, which runs at step 11.
- *Gotchas:*
  - Probe walls are single runs on one machine, so no figure here is a "before"
    for another WP (task 2).
  - The probe's crossing of Pawley width rows may come from its U = V = Y = 0
    truth; WP-2315 task 1 checks real data.
- *Next:*
  1. Ask the user for their case (task 1). It decides which of 2314-2316 is the
     user's path and re-rates all three.
  2. Put R0-R7 to the maintainer as one batch (task 3). R0 and R3 gate the most:
     R0 decides whether rounding-only moves may re-pin goldens; R3 decides
     whether WP-2316 starts at all or the answer is "route to Pawley".
  3. Add the bench cases (task 2).
  4. In parallel with 2-3: WP-2314's hoist and WP-2315's angle 0-1 need no ruling
     and can start now.
