# WP-2228 — A reflection centred past the range end keeps its tail

Milestone: unscheduled · Status: ⬜
Track: What fires, and what stays silent
Depends on: 2222 (the closing stage off by default); 2075 soft (the report half: a reflection straddling a range end)
Priority: P2 2026-11-19 — a silent wrong answer on a path few fits take: a default Le Bail cell 7-15 esd off, reported `converged`, where a strong reflection sits just past the data's end

## Goal

A reflection that rietx generates because its tail can reach the data has a
window that reaches the data. With that in place, the two closing-stage rules
that work around the range end go: a carried Pawley series no longer forces
the closing stage, and no Le Bail rule is added.

## Context

**What happens.** rietx generates reflections up to `REFLECTION_MARGIN_DEG`
(0.5°) past each end of the fitted range, so that a peak centred just outside
still puts its tail inside. Each reflection is computed over a window frozen
at the stage's start. Since WP-2222 a default fit's window drops 2 % of the
peak's area (`forward.WINDOW_AREA_TOL`). For a nearly Gaussian peak that is
about ±1 FWHM, plus the 0.3° movement slack (`WINDOW_MIN_DEG`). A reflection
centred 0.4-0.5° past the end can therefore be in the list while its window
holds no data channel. Its real tail in the data goes unmodelled.

**Measured 2026-11-19** (macOS arm64, `[dev]`, compiled tier on), on issue
#440's synthetic fluorapatite ramp (`tests/test_pawley.fap_series`: data to
74.99°, FWHM 0.064°, η 0.027, cell +0.3 % over ten patterns). (6 0 2) sits at
75.39° on pattern 2. Its 2 % window, ±0.37°, holds 0 channels; its 0.1 %
window holds 80.

- *Le Bail, single fit from the CIF cell.* The nearest in-data reflection,
  (5 -2 4) at 75.04°, takes the unmodelled tail: intensity 319 at 2 %
  against 9.9 at 0.1 %. The cell follows it. Started 0.067 % off, the cell
  lands 6.9 esd from the truth (Rwp 0.083) against 0.28 esd with the closing
  stage (Rwp 0.041). Started 0.133 % off, 15.0 against 0.37 esd. Both report
  `converged`. A closing stage at 2 % does not help (6.9 esd), so the cause
  is the window and not the extra stage.
- *Localised.* Moving the upper limit from 74.99° to 74.9° drops (6 0 2) out
  of the generated list. The 2 % fit then lands 0.16 esd from the truth.
  Limits of 74.7°, 74.4°, 74.0° and 73.0° give 0.03-0.18 esd at both window
  fractions.
- *Le Bail series.* At the default, carried or re-seeded, the cell reaches 32
  esd off at pattern 5 (Rwp 0.26 against 0.036) and recovers by pattern 7.
  With the closing stage, at 1e-3 or 2e-2, it stays within 3 esd at Rwp
  0.036-0.037. In a chain the extra stage's recompile at the answer is
  enough.
- *Pawley series.* Carried without the closing stage, the cell moves up to
  0.77 esd from the reference at pattern 5 (Rwp 0.0407 against 0.034) and
  recovers by pattern 7. Re-seeded without it, 0.03 esd. Cut at 72°, carried
  without it, 0.05 esd and no Rwp drift. WP-2222's rule forcing the closing
  stage on a carried Pawley chain answers this edge, not the carrying.
- *Unaffected.* Single Pawley and Rietveld fits on the same ramp move under
  0.15 esd with the window fraction. Rietveld's intensities come from the
  structure, so no neighbour can absorb a tail. On real 11-BM NAC, which has
  no such reflection, the Le Bail cell moves 0.01-0.02 esd.

The probe scripts were not kept. The first task rebuilds the decisive one,
the Le Bail single fit at pattern 2, as a test.

**How far a window reaches, against TOPAS.** TOPAS cuts each peak at 0.001
of its own height (`docs/practice.md` § How far a peak is computed).
rietx's 2 % of each peak's own area matches that only for a pure Lorentzian.
For a mixed peak TOPAS's window is wider: 1.6 against 1.0 FWHM at η = 0, 4.2
against 1.6 at η = 0.1, 11.2 against 9.5 at η = 0.6, before rietx's 0.3°
slack. On this ramp TOPAS's window would be ±0.13°. TOPAS would therefore
leave the same tail unmodelled, and its 0.5° margin (`extra_X_right`) is
rietx's.

**Tier.** To be set by the fix: a window rule for reflections whose window
does not reach the data is a new default, tier 2 if it follows a program's
rule, tier 3 otherwise.

**Maintainer's direction, 2026-11-19.** Fix the edge itself (option C of the
session's brief), on established practice, rather than keeping the closing
stage for Le Bail or carried Pawley.

## Practice

Surveyed 2026-11-19, recorded in `docs/practice.md` § A reflection centred
past the range end. **No program has a mechanism for this edge.** TOPAS and
FullProf generate the reflection and give it a free intensity on whatever
sliver of data its window reaches. GSAS-II and RIETAN-FP do not generate it,
so its tail goes unmodelled and a neighbour absorbs it, as here. FullProf
(`Dum = 3`) and RIETAN-FP (`H` in the `.lst`) leave edge reflections out of
R_Bragg and say so in their output. GSAS-II's Pawley help advises against
reflections past the limits. The literature read covers each peak's own
cut-off and nothing about a peak centred outside the data.

So the mechanism is rietx's own, tier 3, and needs the maintainer's
approval. Candidates, from what rietx already has:

- *A window that reaches the data.* A reflection generated inside the margin
  but centred outside the range gets a window sized at
  `CLOSING_WINDOW_TOL`, or at least to the data's end. Its tail is then
  modelled, as at 0.1 % today. Cost: a few windows per fit. Its Le Bail
  intensity rests on a sliver of data: at 0.1 % on the ramp, (6 0 2) took
  2.77e4, ten times the strongest in-range reflection, harmlessly for the
  cell. Pawley's ridge (WP-1459) already bounds that intensity.
- *Not generating it* (GSAS-II, RIETAN-FP). This leaves the tail unmodelled,
  which is the failure measured here. Dropped.
- *Flagging it* (FullProf, RIETAN-FP). Report only, WP-2075's half. It does
  not fix the cell.

### Inherited

- **2026-12-30, from the issue triage (#2531, a silent wrong number; in three pull requests): a line just past the data's
  end is left off the reflection list.** Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script. A
  time-of-flight bank's data stop just short of a line, and the line's tail is on the data. Fitted to
  noise-free data, χ² is 2.34e4, against 0.031 in the control. The scale comes out 5.98 esd high and Biso 6.39 esd
  high. The list of a constant-wavelength pattern reaches 0.5° past the end, so only a broader tail is lost there.
  *The bank half* is Mike's PR #2549, and the call on it is his (time of flight). *The scan half* is measured in draft
  PR #2541. Draft PR #1843 changes the same margin for Le Bail and Pawley fits, and draft PR #2556 cites the issue. Read
  the three together before landing any: each moves which lines past the end a fit holds. The four issue scripts
  agree with what the pull requests claim, so nothing was asked on the issue.
- **2026-12-26, from WP-2017: the same ridge moves the cell of a 1 wt % phase.** In a Pawley fit
  of IUCr CPD cpd-1a, two corundum reflections, (3 -1 -14) and (1 0 16), lie 0.24° and 0.59° past
  the data's end at 150°. Corundum is 1.15 wt % of that specimen. Its c axis reads 12.9818 Å with
  the ridge off, 12.9863 Å at the shipped weight of 1 and 12.9912 Å at 4, against a reported esd
  of 0.0065 Å. FAP and NAC move under 0.001 esd between half and twice the weight. The weight
  stays at 1: the pure corundum pattern's c/a favours none, and without the ridge such an
  intensity has run to 1e8 (settled by Claude, checked blind). The sweep is
  `docs/wp/2017-batch/pass_20261226_summary.md`.
- **2026-12-16, from WP-2351: Pawley's off-data ridge biases a phase's strongest line
  once the range end cuts it, with or without a tail.** On `docs/wp/2351-measure/`'s
  synthetic three-phase Cu Kα pattern (30-60°, `pawley_default`, no tail drawn or
  modelled), fluorite (2 2 0) at 47.0° is that phase's strongest line in range. On the
  whole range it fits at 1612 (5.7); cut 0.05, 0.15, 0.30 and 0.50° below it, it comes
  back as 1491 (65), 40 (3.1), 8.3 (13) and 1.2 (8.7): `ridge_reach.py untailed fluorite`,
  output in its docstring. With the ridge off (the tailed arm) it stays within 1.2 esd. A
  corundum line, whose phase keeps its strongest line on the data, stays within 1.3 esd.
  The ridge's width s is the phase's largest *on-data* intensity, which falls when that
  line leaves. The esd then claims a precision the data do not hold, against
  `CompiledModel.build_pawley_restraint`'s docstring. At the 0.15° cut the line is still
  flagged on the data and lands at 40 (3.1), a cause not traced. Same range-end
  reflection as this WP's, on the Pawley path rather than the window: trace both,
  pin the bias in a test beside `tests/test_pawley.py`'s off-data tests, and fix or flag it.
- **2026-12-04, from the funnel pass (Claude): the blocking PbSO₄ question is
  withdrawn as stale.** Settled by Claude under a fact of the tree, checked
  blind (agreed, a clear call). The question named
  `test_the_gate_misses_pbso4_at_one_percent_short`, which no longer exists.
  Since `ec39928cd` (2026-12-02, WP-2062 site A2) the extinction screen fits
  Pawley throughout (`indexing/extinction.py`, `SCREEN_MODE = "pawley"` and
  the `pawley_default` prefit). Option B's step sits only in the Le Bail
  partition (`CompiledModel.lebail_update`). Main's row is now
  `test_pbso4_at_one_percent_short_comes_back_to_the_index_cells_answer`, which
  abstains by ΔBIC 17.1 against a 19.3 margin. So B should no longer reach the
  screen, but only a rerun shows it. *Next:* merge main into #1843 (it
  conflicts), then rerun that row, the `nudged` row of
  `test_cell_runaway_safety.py` and the full suite. The `nudged` row
  needs no re-pin: its macOS-only assertion was dropped on 2026-12-09
  (WP-2048 § Handover log). If the PbSO₄ row
  still flips, re-pinning would change the outcome of WP-2076's ruled margin,
  and the question goes to the maintainer. Alternatives weighed: bring it now;
  close #1843.

- **From WP-2316 (2026-11-29, angle 5 built): the NAC Le Bail runaway is the
  partition's fixed point.** #1843 waited on WP-2316. Its source diff, applied
  by hand to main and to the Newton branch, gives on 11-BM NAC (default plan,
  2θ 2-24°): main 1477 max intensity (24× the median), Rwp 14.34 %; #1843 alone
  3.9e4 (736×), 15.58 %; #1843 with the Newton partition 3.6e4 (603×), 15.56 %.
  The solve reaches the same runaway as the cycles, so it is the fixed point of a
  reflection whose window holds only its tail. Option B (a Le Bail twin of
  Pawley's off-data ridge) is the route left. Probe:
  `~/.cache/ghostshift/rietx/wp-2316-angle5/nac1843.py` (scratch).
- **From WP-2003 (2026-11-29): no Le Bail chain rule waits on this WP.** WP-2222 asked
  WP-2003 whether a carried Le Bail chain drifts without the closing stage, and if so to
  widen the carried-Pawley rule. Re-measured on main `67c4c2668` (macOS arm64, `[dev]`,
  `profile_only`, the ten-pattern ramp): carried and re-seeded chains agree to every printed
  digit, the cell reaching 13.2 esd off at pattern 4 (Rwp 0.1225) without the closing stage
  and staying within 1.9 esd with it. Independent single fits of patterns 2, 3, 4 and 7 miss
  by 6.5, 8.9, 6.4 and 21.5 esd without it, all `converged`. Carrying is not the cause, so
  WP-2003 widened nothing and this WP's fix is the whole answer. The probes are kept:
  `docs/wp/2003-batch/measure-2026-11-29/` (`lebail_chain_probe.py`, `lebail_single_probe.py`).
- **2026-12-23, from #2531 (Mike's report, scan half; ghostshift runner, measured, nothing built): a
  line whose centre lies past `REFLECTION_MARGIN_DEG` is left off the list though its tail reaches
  the data.** Checked against the tree at `34159f957`: `generation_window` still adds a fixed 0.5°
  at each end, and only a live `tail_extent` widens it. The time-of-flight half is Mike's. This is
  the Rietveld case, where the structure fixes the missing intensity. #1843 fits the Le Bail
  intensity of an off-data line that is already listed, and #2532 changes a stage's movement slack.
  Neither lists more lines. PR #1577 measured the same constant for WP-2017 group P on SRM 660c,
  FAP, cpd-1a and NAC. It found at most 0.19σ and 0.06 esd, and settled its question 35: the
  answer's move decides, against a bar of 0.1 plain esd, with the σ beside it. By that bar 0.5°
  passes on its four families. It fails here on seven of the 16 settled refits below, and on the
  Ba₂FeSbSe₅ ramp.

  *How often* (macOS arm64, `[dev]`, compiled tier on). The end states of the 183 Rietveld fits that
  the constant-wavelength acceptance tests (indexing's left out) and four real-data series and
  magnetic test files run on 50 real patterns, each redrawn with a 20° margin at the shipped 2 %
  windows, σ the pattern's own:

  | Largest missing tail | Fits | Patterns |
  |---|---|---|
  | over 0.1σ | 82 | 28 |
  | over 1σ | 36 | 14 |

  Every one is at the high-angle end. The 14 are neutron: the twelve temperatures of Ba₂FeSbSe₅
  (2.3-5.0σ at 81.9°, peaks 0.75° wide), LaMnO₃ (1.6σ at 156.0°, 1.7° wide) and PbSO₄ (1.1σ at
  155.8°, 1.4° wide). Lab patterns miss up to 0.5σ, the worst having a peak 1.1° wide at 150°.
  Synchrotron patterns miss under 0.05σ, their margin being 5 to 80 peak widths.

  *What it does to the answer.* 17 of those fits were polished to a fixed point under each margin.
  In plain esds, the largest shift of any scale is 0.18, of any Biso 0.29 and of any cell length
  0.17, brucite left out. Widths move most: 0.83 (D1B Ba₆Co₆ClO₁₆, `profile.x`) and 0.57 (cpd-2,
  `gauss_size`). Over the Ba₂FeSbSe₅ ramp `profile.u` moves 0.3-0.5 and the ordered moment 0.01.
  Brucite's Stephens block moves 3.8, but its wide arm had not settled after 14 rounds. χ² falls on
  most (LaMnO₃ by 29, and over its last degree from 29 to 9.5 on 20 points). It rises on Ba₆Co₆ClO₁₆
  (reduced χ² 1.192 to 1.201) and slightly on Ba₂FeSbSe₅ (45.14 to 45.16).

  *Where it starts to matter.* Synthetic ceria, Cu Kα₁, strongest line 10 000 counts over 60, the
  data ending 0.65° below (4 2 2). Noise-free truth, converged windows, bias in the esds of a
  Poisson draw:

  | Peak width at the end | Margin in widths | Biso, Lorentzian peaks | Biso, Gaussian peaks |
  |---|---|---|---|
  | 0.14° (100 nm) | 3.6 | 0.06 | 0.00 |
  | 0.24° (50 nm) | 2.1 | 0.25 | 0.00 |
  | 0.38° (30 nm) | 1.3 | 0.70 | 0.00 |
  | 0.56° (20 nm) | 0.9 | 1.5 | 0.02 |
  | 1.1° (10 nm) | 0.4 | 5.2 | 0.44 |
  | 2.2° (5 nm) | 0.2 | 14.5 | 2.5 |

  A scan starting 0.65° above the strongest line, (1 1 1), is worse: scale 0.5 esd at 0.19° wide,
  7.6 at 0.83° and 39 at 1.6°, Lorentzian.

  *A width-aware margin, tried in a scratch copy.* A line is listed when its own window, the one the
  compile already sizes, reaches the data. The margin never falls below 0.5°. On the same fits the
  largest missing tail falls from 5.0σ to 0.16σ (LaMnO₃). The list grows by a median 1.8 % (at most
  21 %) and the window points by 0.9 % (at most 23 %). At the 1e-3 closing windows it grows far
  more, 1772 to 3068 lines on `bigcell`. The first trial took the last angle whose window reaches
  the data. tan θ diverges at 180°, so it listed FAP to 180° (437 lines) where the reach that is
  contiguous from the data end needs 340. The numbers here are the contiguous reach's. The timings
  are the first trial's, whose lists are never shorter, over three interleaved rounds of
  `bench_refinement.py`:

  | Case | 0.5° | Width-aware |
  |---|---|---|
  | `nac`, the shortest | 0.32-0.34 s | 0.35-0.36 s |
  | `cpd-1a` | 1.37-1.46 s | 1.50-1.55 s |
  | `hkust1-structural` | 1.10-1.13 s | 1.14-1.17 s |
  | `bigcell-structural` | 5.35-5.58 s | 5.31-5.35 s |
  | `bigcell-pawley` | 2.88-2.91 s | 2.91-2.95 s |

  WP-2002 built such a rule at the closing stage's 1e-3 windows and reverted it, because it freed a
  scale-B ridge. That does not recur: on `test_scale_b_ridge.py`'s pattern both staging orders keep
  iron's Biso held and corundum at 69.2 wt %, with and without the closing stage.

  *Why Rietveld only.* In a structure-free fit each added line is a free intensity on a sliver of
  data. On FAP the contiguous list moves the Le Bail cell by 0.5 esd and leaves the Pawley cell
  where it was. The first trial's list to 180° moved the Le Bail cell by 3.0 esd. That half belongs
  to #1843's rule. **The compile's mode does not say which kind a fit is.** `SolveCost.from_pawley`
  compiles in Rietveld mode and then frees every intensity, so it must ask for the 0.5° list by
  name.

  *Practice.* `docs/practice.md` § Reflections past the fitted range has it. FullProf's margin above
  the range scales with the width (3 × `Wdt` × FWHM). TOPAS's is a fixed 0.5° the user can set.
  GSAS-II drops a line centred outside the limits and its tail with it (re-read in `GSASIIstrIO.py`,
  5.8.4).

  *Kind, and recommendation.* An arithmetic setting under Rule 5 (*Arithmetic accuracy*), and Rule
  1's first kind for a Rietveld phase: the structure fixes the line and its tail, so the data are
  not asked. A competent refiner could object only in a structure-free fit. Build the width-aware
  list for Rietveld phases, floor 0.5°, the reach contiguous from the data end, leaving
  structure-free lists and the solve cost alone.

  *What it would move.* 117 of 182 of these fits change a digit. In the acceptance suites and
  thirteen neighbouring files 8 of 555 tests fail, every one passing on main. The two strict xfails
  of `test_reflection_margin_meets_the_bar` now pass. One neutron width pin moves by 8e-6. The
  runaway of `test_the_hostile_pairs_runaway_reports_its_stale_windows` no longer runs away. The
  other four are traced here, with a fifth that the first trial failed.

  *The three FAP rows of `test_texture_floor_and_value_against_a_cost_rebuilt_at_r`.* The quantity
  is `chi2_floor`, the χ² left with every intensity free. It must not depend on the March-Dollase r,
  and it reads 241154.03, 241130.87 and 241071.38 for the three starting textures against 241071.06
  rebuilt at r = 0.6. At 0.5° all read 242801.71. The added lines enter the solve with columns down
  to 3e-7 of the largest. `lstsq` cuts directions on the unscaled matrix, so r decides how many it
  keeps (rank 227 or 231). A plain 20° margin fails the same way (241653.12 against 241459.84). With
  the columns scaled to unit norm and a cut of 1e-8 the floor is 239813.3116 at every r. So it is
  the solve cost's own weakness, which a longer list exposes.

  *`test_the_roughness_seed_does_not_change_the_answer` (FAP).* The two starts' scales, 0.00129856
  and 0.00130117, differ by 0.013 of an esd against a bar of 0.01. On main they differ by 0.006. A
  plain 20° margin gives the same digits as the contiguous reach. Both starts stop just short of one
  minimum. With the last stage at `ftol` 1e-13 they agree to 8e-5 esd.

  *`test_the_pitschke_start_picks_between_two_answers_on_corundum`.* The first trial failed it by
  0.46 esd and the contiguous reach passes it, but rounding decides. Over 12 changes of the starting
  w by 1e-14 it fails 0 times at 0.5°, 4 times with the contiguous reach and 12 times at 20°. In a
  failing run the shipped start stalls after about 106 evaluations with roughness off and reports
  `converged`. Its scale is 0.0027134, against 0.0027208 for the same model from c = 0. A tighter
  `ftol` does not free it. Refitted without the roughness block, both ends reach one minimum within
  0.003 esd. It is a solver stall, near WP-2412's subject, and its cause was not traced further.

  *Do two starts freeze different lists?* Not in these rows. Both starts compile the same list at
  every stage, and the 20° margin, whose list does not depend on the widths, fails both. Starts that
  differ in width do. Six fits were started at 0.7 and 1.4 times their widths. After one stage the
  lists differ on five (LaMnO₃ 285 and 296 lines). After a second they agree on four. Sample 4 keeps
  201 and 206, and FAP 341 and 340. In both the two starts end at widths 4 to 12 esd apart, and at
  0.5° too. The gap between the two starts after two stages, the largest over scale, Biso, cell,
  coordinates and `profile.x`, in plain esd:

  | Fit | 0.5° | Contiguous reach | 20° |
  |---|---|---|---|
  | LaMnO₃ | 0.013 | 0.021 | 0.024 |
  | PbSO₄ neutron | 0.054 | 0.032 | 0.032 |
  | Ba₆Co₆ClO₁₆ | 0.056 | 0.057 | 0.057 |
  | FAP | 0.78 | 0.78 | 0.78 |
  | corundum | 1.06 | 1.05 | 1.05 |
  | CPD sample 4 | 2.64 | 2.65 | 2.64 |

  A staged plan already recompiles at each stage, so no other way of sizing the list is needed.
  Sizing it from the closing stage's windows would lengthen it and would not repair either row.

  *Task, waiting on the maintainer.* It changes a default for every Rietveld fit and reopens his
  ruling of 2026-10-22 (keep 0.5° until WP-2017's second pass). If yes: after #1843, #2532 and #1577
  merge, since all three edit `forward.py` or this constant's audit row, build it in
  `compile_model`, keep the solve cost on the 0.5° list, tighten the FAP seed row's last stage,
  settle the corundum stall, add the ceria case as a test and re-pin in one change. Scripts and
  tables: `~/.cache/ghostshift/rietx/issue-2531/` (scratch).

## Non-goals

- Reporting a reflection that straddles a range end: WP-2075.
- Windows that follow the parameters during a stage (WP-2047, WP-2051, closed).
- The closing stage's default (WP-2222, ruled).

## Tasks

- [ ] Reproduce the four measurements of § Context as a test on `fap_series` (Le Bail single fit at pattern 2 from the CIF cell, cell within 1 esd of the truth at the default plan)
- [ ] Choose the mechanism from § Practice, measure it on the ramp and on NAC, and bring the choice to the maintainer if practice does not settle it
- [ ] Implement it in `compile_model`'s window sizing; `_audit.py` row for the new default
- [ ] Remove the carried-Pawley closing-stage rule (`SequentialRefinement.fit`) and `tests/test_sequential.py::test_a_carried_pawley_chain_runs_the_closing_stage`; the Pawley series lands within 0.1 esd of the closing answer without it
- [ ] Tests + obs/calc/diff PNGs to `tests/output/`
- [ ] Skill: none expected (the fix needs no caller action); say so at handover or add a row if the mechanism leaves the caller a choice

## Acceptance

`.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_pawley.py tests/test_sequential.py -k "range_end or carried or fap"`
green, with the default Le Bail fit of pattern 2 within 1 esd of the truth
and the carried Pawley chain within 0.1 esd of its closing-stage answer.

## Handover log

- **2026-12-20** — the decision funnel (a ghostshift runner, docs only, PR #2432), on draft
  PR #1843. Its open question was the PbSO₄ extinction screen: under option B the screen named
  P c - a at a 1 %-short cell where main abstained, so accepting B looked like amending
  WP-2076's ruled abstention. *The premise is stale.* Since WP-2062 (`ec39928cd`, 2026-12-02)
  the screen fits Pawley only (`SCREEN_MODE = "pawley"`, `src/rietx/indexing/extinction.py:962`,
  used at `:1045`, `:1110` and `:1317`), and option B acts only in Le Bail mode, so it can no
  longer move the screen. Main's rewritten test
  (`tests/test_extinction_gate.py:467`) has the Pawley prefit bring the cell back within
  0.014 % and the screen abstain. What is left on the PR (the triclinic `nudged` start in
  `test_cell_runaway_safety.py:1104`, the two weak judge verdicts on the Pawley constants the
  step borrows) falls under Yue's 2026-12-12 delegation, "Your call on all le bail stuff":
  *settled by Claude under that delegation*, each to be settled with a blind check when the PR
  is rebased. One caveat for that session: B's step also runs in the Le Bail probe every
  Rietveld report runs (`report/layer0.lebail_gap`), so it can move a Rietveld report's
  Layer 0 reading. That is reader output, settled in the PR with a blind check (delegation of
  2026-11-22). The defect is still live on main. Next: rebase #1843 (about 4 400 commits
  behind) and re-measure every number against current main.

- **2026-11-19** — created from WP-2222's follow-ups. No open WP owns the
  window at a range end: WP-2075 reports a straddling reflection and changes
  no model. In the same session the maintainer approved
  `Refinement.run_stage:window_area_tol` at tier 2 on TOPAS's cut (the
  `_audit.py` row's `approved`), and the carried-Pawley rule's comment and
  test docstring now name this cause.

  *CI on this WP's PR* failed `test_examples.py[moment]` twice on Linux
  py3.14, and the same test failed on main locally (macOS arm64, `[dev]`).
  The moment guide's rounds ran one all-free stage with no closing stage
  since WP-2222, and round 1 stopped wherever rounding put it: |m| 2.0 at Rwp
  0.114 on the CI runner, 2.10 at 0.107 with esd 0.052 on the Mac, against
  the pinned 0.04. Under start nudges of ±1e-14 and ±3e-14, one of four
  stopped elsewhere (Rwp 0.108). With the closing stage on each round, as
  the `branch` and `path` guides already have it, all four agree (Rwp 0.105
  in both rounds) and every assertion passes. The guide now declares it, and
  the page quotes 0.105. The first CI attempt also failed
  `test_examples.py[magnetic]` once (`MOMENT_ANGLE_STATIONARY` decided
  differently on that runner); it passed on the re-run and locally, and is
  not touched here.
