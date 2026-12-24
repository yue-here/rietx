# WP-2228 — A reflection centred past the range end keeps its tail

Milestone: unscheduled · Status: 🔄 2026-12-23 — a peak centred past the range end keeps its place for the stage in Le Bail and Pawley mode (PR #1843, draft); left, the carried-Pawley closing-stage rule
Track: What fires, and what stays silent
Depends on: 2222 (the closing stage off by default); 2075 soft (the report half: a reflection straddling a range end)
Priority: P2 2026-11-19 — a silent wrong answer on a path few fits take: a default Le Bail cell 7-15 esd off, reported `converged`, where a strong reflection sits just past the data's end

## Goal

A reflection that rietx generates because its tail can reach the data has a
window that reaches the data. With that in place, the two closing-stage rules
that work around the range end go: a carried Pawley series no longer forces
the closing stage, and no Le Bail rule is added.

*Amended by the maintainer's ruling of 2026-11-29 ~16:00 UTC (§ Context):*
the window rule (option A) is dropped. A Le Bail reflection centred off the
data takes Pawley's ridged least-squares answer instead (option B), and its
window stays the stage's, as on main and in TOPAS.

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
  *Superseded in part, 2026-11-25:* NAC does have such reflections. Under
  the acceptance limits (2-24°) 8 of 129 are centred off the data, and at
  the 2 % fraction 6 of their line windows hold no channel.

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

**Ruled 2026-11-29 (maintainer): build option B before shipping #1843.**
Option B is the Le Bail twin of Pawley's off-data ridge (§ Handover log,
2026-11-25's question): the window rule stays, and a reflection centred off
the data has its Le Bail intensity held the way Pawley's ridge holds its
Pawley intensity.

**Ruled 2026-11-29 ~16:00 UTC (maintainer): "drop option A and ship option B
alone."** This amends the ruling above, whose "the window rule stays" it
reverses. The measurements behind it are in § Handover log (2026-11-29,
option B). Option A broke the round-robin QPA series cpd-1a → cpd-1b
(Rwp 0.80 against main's 0.138), moved the neutron width pin and the nudged
triclinic start. B alone gave the ramp's Le Bail cell −0.30/−0.20 and
−0.28/−0.13 esd (a/c, patterns 2 and 4) and NAC equal to main, with every
Rietveld and Pawley fit main's.

**Ruled 2026-12-23 (maintainer)**, asked whether Pawley should take #1843's
rule: "your call but consider the following. We shouldn't be using these kind
of tails to determine cells. If we're trying to obtain cell data using tails,
then the real judgment should be whether to use the data at all or to cut it."
The measurements taken on those words are in § Handover log (2026-12-23).

**Settled by Claude under those words, 2026-12-23 (the shift lead):** design D, in both
modes. A reflection centred past the end is drawn and its intensity fitted, and its position
is frozen for each stage. Pawley's pull toward zero takes the pattern's strongest on-data
line as its width. The message names the peak, where it is centred, the end of the data, and
the angle at which the range could end to leave it out. It offers the choice and recommends
neither. This supersedes the rulings of 2026-11-29 where they disagree. *Alternative not
taken:* the blind reviewer (`decision-check`) would have left the angle out.

**The frozen position is ruled, 2026-12-23 (maintainer):** "We shouldn't be using these kind of
tails to determine cells." The `generality-review` judge had read "your call" as answering the
ridge's width alone and asked for his own yes. The shift lead relayed the same evening that these
words are that yes. He gave them before the below-37° failures of § Handover log were measured.

**Deferred to its own WP:** whether a structure-free fit should leave an
intensity centred off the data out of its exported reflection list
(§ Handover log, 2026-11-29's second question). It would change Pawley's export
too, so Rule 5's convention test puts it in one change for both modes, not in
this PR.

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
  *Traced 2026-12-22 (§ Handover log):* the width is the cause, and the pattern's strongest
  on-data line as the width removes the cell error. Pawley is unchanged until it is ruled.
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

## Non-goals

- Reporting a reflection that straddles a range end: WP-2075.
- Windows that follow the parameters during a stage (WP-2047, WP-2051, closed).
- The closing stage's default (WP-2222, ruled).

## Tasks

- [x] Reproduce the four measurements of § Context as a test on `fap_series` (Le Bail single fit at pattern 2 from the CIF cell, cell within 1 esd of the truth at the default plan)
- [x] Choose the mechanism from § Practice, measure it on the ramp and on NAC, and bring the choice to the maintainer if practice does not settle it
- [x] Implement it in `compile_model`'s window sizing; `_audit.py` row for the new default (as ruled 2026-11-29: in `CompiledModel.lebail_update`, `forward._off_data_step`; its rows are the `LEBAIL_OFF_DATA_RIDGED` code's and the ridge constants')
- [ ] Remove the carried-Pawley closing-stage rule (`SequentialRefinement.fit`) and `tests/test_sequential.py::test_a_carried_pawley_chain_runs_the_closing_stage`; the Pawley series lands within 0.1 esd of the closing answer without it
- [x] In PR #1843, for Le Bail and Pawley (design D of 2026-12-23): freeze an off-data reflection's position at each stage's compile; give Pawley's ridge the pattern's strongest on-data line as its width (`build_pawley_restraint`); say in both `*_OFF_DATA_RIDGED` messages that the peak gave the cell nothing and where to end the range. Tests: the fluorite cut in both modes, the residual unmoved by the cell through such a peak, the warm ramp series
- [x] Tests + obs/calc/diff PNGs to `tests/output/`
- [x] Skill: none expected (the fix needs no caller action); say so at handover or add a row if the mechanism leaves the caller a choice (a `LEBAIL_OFF_DATA_RIDGED` row, the code's)

## Acceptance

`.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_pawley.py tests/test_sequential.py -k "range_end or carried or fap"`
green, with the default Le Bail fit of pattern 2 within 1 esd of the truth
and the carried Pawley chain within 0.1 esd of its closing-stage answer.

## Handover log

- **2026-12-23, second session** (ghostshift runner, PR #1843, a draft) — Design D is built, in Le
  Bail and Pawley mode, as § Context records it settled. Rietveld mode is unchanged.

  *What changed.* `CompiledPhase.off_data_positions` (`forward.OffDataPositions`) holds each
  off-data reflection's d, Bragg angles and drawn angles from the stage's compile. The forward
  model, both `shift` equation branches and the traced twins read them, so the cell, the
  wavelength, the zero shift, the specimen offsets and a `shift` equation all have a column of
  exact zeros on such a peak. The ridge's width is `_off_data_ridge_width`, one function for both
  modes. The place is recorded per node (`ReflectionState.off_data_positions`), because the
  node's own values cannot give it back. `replay`, a checkout, `predict`, the report and the
  GUI's preview read it. `_off_data_words` writes both messages.

  *One step past the prototype.* The prototype froze only the drawn angle, and the peak's width
  still followed the cell through d and θ. Here both are frozen, so no cell column is left. The
  profile parameters still read the tail's shape. A width equation that reads 2θ or a direction
  still reads the current values.

  *The message's angle* is where the peak's own half-width holding 98 % of the area ends
  (`forward.peak_reach`, `WINDOW_AREA_TOL`, no slack). The cutting arm (C) also stopped at
  0.5° from the centre. The message does not, because a cut there would leave part of
  the tail on the data with nothing drawn under it. The angle is for the peaks the message names, one phase
  at a time. A new end can fall short of another peak, and the next fit then names that one.

  *Checked.* Fluorite cut 0.15° below (2 2 0): Pawley +56 ppm (0.24 esd), Le Bail +57 ppm (0.26
  esd), against +3728 ppm (42 esd) for Pawley on main. Six fits with no off-data peak (three modes, both
  solvers) and one Rietveld fit with five are main's to the bit: every parameter, esd,
  intensity and channel. Ridge weights of 0, 0.1, 1 and 10 give the same cell to 0.01 esd on the
  fluorite cut and on ramp patterns 2 and 4, in both modes. Four mutations, each removing one half
  of the freeze or one derivative row, each fail a named test. New tests are in
  `tests/test_off_data_peaks.py`, with two states in `tests/test_cross_backend.py`.

  *The shipped code at the first session's range ends* (Pawley, seven real mixtures; counts against
  main, errors in the fit's own esd). The prototype column is the table D was settled on.

  | Ends | cells | | better / worse | over 3 esd | cells with no esd |
  |---|---|---|---|---|---|
  | 45° or above | 500 | main | | 24 | 0 |
  | | | prototype | 4 / 0 | 24 | 0 |
  | | | shipped | 4 / 0 | 24 | 0 |
  | 37 to 45° | 132 | main | | 4 | 0 |
  | | | prototype | 2 / 2 | 6 | 6 |
  | | | shipped | 3 / 4 | 5 | 1 |
  | below 37° | 180 | main | | 62 | 14 |
  | | | prototype | 33 / 33 | 28 | 68 |
  | | | shipped | 17 / 68 | 73 | 52 |

  At 45° or above the two give the same counts. Below 37° this table cannot rank them, because "over
  3 esd" counts only cells that have an esd, and the prototype lost more of those. The third session's
  entry compares them pair by pair. The three
  synthetic seeds, the ramp's ten single fits and its twenty cuts give the prototype's counts.

  Le Bail, the same patterns, against the Pawley cell of the full range: at 45° or above (512 cells)
  102 better and 9 worse, 34 over 3 esd against main's 81, all equal to the prototype's counts. From 37
  to 45° (127 cells) 38 better and 8 worse, 16 over 3 esd against 23, equal again. Below 37° (173 cells)
  22 better and 47 worse, where the prototype counted 30 and 52.


  *The limits, for whoever reads the numbers.* Ends below 45°: no design is safe, because a phase
  has three lines or fewer on the data. Brucite of cpd-2 cut at 50.69° goes from +1686 to −4136 ppm
  in *c*. Fluorite cut 0.05° below its line reads +56(238) ppm where main reads +16(41).

  *Both ends and excluded regions.* The ends are the first and last fitted channels. An excluded
  region that reaches an end therefore moves it, and a peak inside it is held. A peak centred in an
  excluded region inside the range counts as on the data, and its two tails still place it. That is
  left alone: such a peak has data on both sides, and nothing was measured. A time-of-flight bank
  has no list margin and no off-data rule, so nothing is held there.

  *Generality review.* Both codes went to tier 3 and kind 3, and both suggestions to tier 3. The two
  ridge constants' rows gained the wider width, the weight sweep and the known growth of such an
  intensity (2.1e3 to 2.0e4). The judge held `PAWLEY_OFF_DATA_SCALE_FLOOR`.

  *Tests* (macOS arm64, `[dev,jax,torch]`, compiled tier on). `tests/test_off_data_peaks.py` 28
  passed with its slow rows. The slow rows of 9 related files, 75 rows. Run by
  name: `test_lebail_cycles.py` 14 passed; `test_sequential.py`, `test_acceptance_fap.py` and
  `test_off_data_peaks.py` 14 passed, 1 xfailed. The NAC, SRM 660c, cross-backend and
  `test_acceptance_sequential.py` rows: 42 passed, 1 skipped, 2 xfailed. That is 74 of 75.

  `python -m tests.reader_output`: no change. Trial merge with
  `rehearsal/s1-final-trial` (b97a654ad): no conflict. No pinned number moved in what has run.

- **2026-12-23, third session** (ghostshift runner, PR #1843) — The two open questions are
  measured, and main is merged (3567b5ee9). WP-2004's early stop for the report's Le Bail gap and
  this WP's off-data step now share one partition. The code is otherwise the second session's.

  *Why the shipped form counted worse than the prototype below 37°: it does not.* Seven real
  mixtures, Pawley, `mccusker_default`, on one tree. "Shipped" freezes d, θ and the drawn angle.
  "Angle only" freezes the drawn angle and lets the width follow the cell. That is the prototype:
  the two gave identical cells in all 126 fits compared. An end "failed" where Rwp is over 30 %.

  | 140 new ends, 33 to 37°, 740 cells | main | shipped | angle only |
  |---|---|---|---|
  | ends that failed | 22 | 35 | 44 |
  | cells with no usable esd | 300 | 355 | 367 |
  | cells over 3 esd | 120 | 145 | 140 |
  | cells within 1 %, of those at ends that did not fail | 57 % | 55 % | 57 % |

  The old count was misleading in two ways. "Over 3 esd" leaves out a cell that has no esd, and the
  prototype lost more of them. The count also moves by itself: with the start cell moved by 1 ppm,
  at the first session's 34 ends, shipped reads 67 to 78 and the prototype 58 to 70.
  Pair by pair, the shipped form fails alone at 6 ends and the angle-only form at 15 (sign test
  p = 0.08). The angle-only form looks closer to the reference at 25 ends against 11, but a cell that runs
  away is put back to its start, and the start is nearly right. 15 of its failed ends score that
  way. Where both forms fitted (90 ends), shipped is closer at 4 and further at 7 (p = 0.55). So
  accuracy does not separate them, and failures lean to the shipped form. It stays. *Settled by
  Claude on this measurement; the alternative is to freeze the drawn angle alone.* The ends are
  0.2° apart on seven patterns, so they are not independent and the p values flatter.

  *What it costs against main there, not reported before.* 19 ends fail only here and 6 only on
  main (p = 0.015). The cause, read stage by stage on cpd-1b cut at 36.05°: with three lines or fewer a
  phase, the cell, the displacement and the widths trade against each other, and main's tail
  held them. Frozen, it holds nothing. The cell runs past 15 % in the profile stage, twice, and the
  runaway rule (WP-2002) puts back the cell alone, with the widths and intensities of the runaway.
  That leaves Rwp at 88 %. Main ends that fit at 12 % with corundum's *a* 9.8 % too long and no
  runaway reported. Of the 35 failed ends, 34 carry the `CELL_RUNAWAY` warning, as
  all of main's 22 do. The other (cpd-1c at 34.4°) carries `FLAT_DIRECTION`, `HIGH_CORRELATION` and
  `FLOOR_HIT`. From 37 to 45° (23 ends) no fit failed in any form.

  *Why the slow alternation row takes 4 passes against main's 2.* The loop runs until a pass does not
  lower Rwp. Both trees agree through the fourth stage (Rwp 78.4 %) and part at the fifth, where
  both fits are lost: main's LaB6 cell goes from 4.233 to 4.625 Å and this branch's to 4.184 Å (true
  4.157 Å). Main then reads 90.6 and 115.7 %, this branch 171.0, 138.5, 120.8 and 150.6 %. Every
  number repeated in a second run. Moving main's start by ±1e-9 scatters its Rwp
  (109.6 then 115.6 %, and 93.0 then 336.3 %), and it still takes 2 passes. So the values are chaotic, and three
  main starts against one here do not say whether this branch takes more passes in general. The same
  two nudges on this branch were stopped part-way.

  *Owed.* The row itself has not run to its end on this branch. Its first fit alone ran 4145 partition
  cycles against main's 1837, so a slow run will take several times as long over it.

  *Tests.* macOS arm64, `[dev,jax,torch]`, compiled tier on. The fast suite on this tree with main
  merged: 22619 passed, 105 skipped, 36 xfailed, 2 failed. Both read this PR's own change and now pass.
  `test_a_no_k_le_bail_node_gains_exactly_one_null` lists the record's fields and lacked the new one.
  `test_the_lebail_gap_is_the_settled_partitions` asks for five cycles and expects an unsettled ratio.
  A peak past the end gives the partition two rounds, so it ran ten: 1.524, which is main's value at ten. The
  settled ratio is 1.928 on both, in 46 cycles. The test now asks for two a round. Nothing under
  `src/` changed after that run. The gap's two slow rows on crowded peaks pass. No pinned number moved.
  ruff, Vale (0 errors), the audit, skill, rulebook and code-reference steps and `reader_output` exit 0.

  *Next:* the two nudged starts on this branch, the row itself, then the merge. The carried-Pawley closing-stage rule (§ Tasks) is untouched, and whether D lets
  it go is unmeasured. A runaway found after a stage's second solve leaves the widths and intensities
  it ran away with. It is so on main too: all 22 of its failed ends carry the warning.

- **2026-12-23** (ghostshift runner, measurements for draft PR #1843, docs and three test lines
  only) — The maintainer's words of today (§ Context) are the criterion: a tail does not determine
  a cell. Five designs were measured against main in Le Bail and Pawley mode. One of them meets the
  criterion without deleting data. It draws the tail and fits its intensity, and it holds the
  peak's position fixed during each stage, so the tail gives the cell nothing (D below). No
  real Pawley cell cut at 45° or above gets worse by 1 esd, it repairs most of the Le Bail cells
  that main gets wrong there, and its esds cover its errors. The blind check picked it too.
  The PR's code is unchanged and it stays a draft.

  *The designs.* A is main. B is #1843 with Pawley's pull toward zero as wide as the pattern's
  strongest on-data line. C cuts the data: the range ends where no outside peak reaches it. "Reaches"
  is rietx's own peak window (the half-width holding 98 % of the area, no slack), applied to every
  phase and emission line centred within 0.5° of the end, again after each cut. The cut was read
  from B's converged profile, which flatters C. D is B with an off-data reflection's position
  frozen at the stage's compile. E lets that position follow the cell and drops only its
  derivative.

  *Method* (macOS arm64, `[dev]`, compiled tier on, plan `mccusker_default`, default start). Seven
  real round-robin mixtures (`qarr` cpd-1a to 1g, 2, 4) and the three-phase synthetic at three noise
  seeds, each cut 0.05, 0.15 or 0.30° below strong lines and on an even grid of ends. Errors are in
  the fit's own esd. The real cells' reference is the Pawley cell of the full range, a rietx number
  and no certificate, so the real rows verify and do not validate. "Better" and "worse" mean that |error|
  moved by more than 1 esd against A.

  | Real patterns, ends at 45° or above | better / worse | over 3 esd | over 1000 ppm | worst, esd |
  |---|---|---|---|---|
  | Pawley A (94 ends, 500 cells) | | 24 | 9 | 6.2 |
  | Pawley B | 0 / 0 | 24 | 9 | 6.2 |
  | Pawley C | 4 / 6 | 28 | 12 | 6.4 |
  | Pawley **D** | 4 / 0 | 24 | 11 | 6.2 |
  | Pawley E | 4 / 1 | 25 | 9 | 6.2 |
  | Le Bail A (96 ends, 512 cells) | | 81 | 64 | 14.4 |
  | Le Bail B | 14 / 2 | 70 | 57 | 13.9 |
  | Le Bail C | 98 / 9 | 34 | 26 | 11.4 |
  | Le Bail **D** | 102 / 9 | 34 | 27 | 11.7 |
  | Le Bail E | 101 / 7 | 35 | 28 | 9.5 |

  | Real patterns, ends below 45° | better / worse | over 3 esd | over 1000 ppm | worst, esd |
  |---|---|---|---|---|
  | Pawley A, B, C, D, E (57 ends, 312 cells) | –, 21/12, 32/58, 35/35, 70/39 | 66, 67, 74, 34, 26 | 158, 159, 125, 115, 136 | 112, 112, 531, 108, 80 |
  | Le Bail A, B, C, D, E (55 ends, 300 cells) | –, 19/11, 91/30, 68/60, 93/17 | 82, 69, 48, 77, 29 | 151, 150, 153, 147, 148 | 123, 13, 22, 49, 8 |

  | Synthetic, truth known; worst cell error, esd | A | B | C | D |
  |---|---|---|---|---|
  | Three phases, 63 ends, 315 cells, Pawley | 42.0 (3 over 3) | 2.0 | 2.0 | 2.0 |
  | The same, Le Bail | 1.5 | 1.5 | 1.5 | 1.5 |
  | Fluorite cut 0.15° below (2 2 0), Pawley, ppm | +3728 | +301 | +55 | +57 |
  | FAP ramp, ten single fits, Le Bail | 32.5 | 1.2 | 1.3 | 1.2 |
  | FAP ramp as a warm series, Le Bail | 16.1 | 11.6 | not run | 3.4 |
  | FAP ramp as a warm series, Pawley | 2.1 | 2.1 | not run | 2.1 |
  | 34 range ends, Gaussian peaks, Le Bail | 9.5 | 1.0 | 1.0 | 1.0 |
  | 21 ends, ramp pattern 4, Le Bail | 26.3 | 11.5 | 0.6 | 0.6 |
  | 20 ends below strong lines, ramp pattern 2, Le Bail | 16.3 | 12.5 | 0.9 | 0.9 |

  D closes the 11.5, 12.5 and most of the warm-series misses that the entry of 2026-12-22 listed
  as what stays wrong. 11-BM NAC gives the same cell in every arm. `qarr/corundum.prn` at its own
  file end (150°, a line at 150.5°) moves in Le Bail: c is 12.98966(35) on A and B, 12.99071(38) on
  D and 12.99069(35) on C, against 12.99062(34) from Pawley in every arm. So a default Le Bail fit
  is 81 ppm (2.7 esd) off there today.

  *Whether D is a consistent least-squares problem.* Yes within a stage. The position is a
  constant, so the residual does not depend on the cell through that peak and the columns are its
  true derivatives. Between stages the position is brought up to date, so it lags the cell by one
  stage. A second fit started from the answer measures the lag:

  | Cells a second fit moves by over 1 esd | A | B | D |
  |---|---|---|---|
  | Pawley, real, 45° or above (500) | 46 | 45 | 22 |
  | Le Bail, real, 45° or above (512) | 71 | 74 | 49 |
  | Le Bail, real, below 45° (245 to 274) | 37 | 33 | 58 |
  | Synthetic, both modes (110) | 0 | 0 | 0 |

  In the warm series the lag shows as a worse fit at one pattern (Rwp 0.065 against B's 0.050).
  E is dropped: its columns are not the derivatives of its residual, so its stopping point is no
  minimum of anything it computes, however good its numbers look.

  *Whether D's esds are honest.* 80 noise draws at each of three ends and 40 on the ramp, both
  modes. The root mean square of error over esd should be near 1.

  | Fluorite *a*, cut 0.15° below (2 2 0), Pawley | bias, ppm | scatter, ppm | reported esd, ppm | rms error / esd |
  |---|---|---|---|---|
  | A | +3355 | 83 | 97 | 35 |
  | B | +135 | 149 | 167 | 1.22 |
  | C | −7 | 196 | 242 | 0.79 |
  | D | −5 | 196 | 234 | 0.81 |

  Every other cell at every other end gives 0.4 to 1.1 for D, as for B and C. Main's Le Bail ramp
  gives 6.7 and 8.9. D's esd covers its error.

  *What D costs.* A line a hair past the end does carry a position, and D drops it. With fluorite cut
  0.05° below (2 2 0), Pawley, main reads *a* at +16(41) ppm and D at +56(238). The esd is six times
  larger. The median esd ratio D/B over the real cells cut that close is 1.01. This is what the
  maintainer's first sentence asks for. Evaluations per fit: median ratio 1.00 in every arm, and
  1.04 to 1.06 for D below 45°. Paired times sit at 0.97 to 1.05 of main's on a loaded machine.

  *What the real cells that get worse share.* In Pawley, a phase with three or fewer lines on the
  data (11 of B's 12, 34 of D's 35, 58 of C's 64), all of B's and D's at ends below 45°. Those cells are
  not determined with main either, which is up to 17 % off there with a good-looking fit. D reports
  no esd at all more often (238 cells carry one, 298 on main). For phases with ten or more lines on
  the data, C makes four worse and B and D none. In Le Bail at 45° or above, D's nine are
  three corundum cells of cpd-1a, all still within 1.6 esd and all but one where B puts them, four brucite
  cells of cpd-2 (a phase with two competing minima) and two cpd-4 cells that move 1.2 and 1.3 esd.
  Counted in ppm instead (further off by more than one of main's esd), D has three worse Pawley
  cells at 45° or above and B none. Two are brucite of cpd-2 cut at 50.69°, four lines on the data: *c* goes
  from +1686 ppm (2.7 esd) to −4136 ppm (3.6 esd), the other minimum. The third is zircon *c*,
  163 ppm further off.

  *Cutting (C).* It cuts 82 of the 94 real ends at 45° or above and 23 of 35 even-grid ends, for a
  median 0.9 % of the channels (most 4 %; 8 % below 45°). Where its cut starts another minimum it
  loses a good cell: cpd-4 at 72.2°, magnetite *a* from 0.9 to 4.7 esd. No surveyed program cuts the
  data. Rule 1's unanimity gate fails, so it is not a default.

  *Pawley's width under D.* The phase's own strongest line gives the same Pawley cells as the pattern's
  at 45° or above and on the synthetic. Below 45°, 41 cells are over 3 esd against 33. The pattern's
  width is kept so that both modes have one rule, and because the phase's biases the intensity
  (§ Inherited, 2026-12-16).

  *Starts.* Four patterns, starting cells moved by 0.3 % and 1 % each way; cells over 3 esd at ends
  of 45° or above. At 0.3 % (424 cells): Pawley A 2, B, C and D 0; Le Bail A 46, B 41, C 16, D 15. At 1 % no
  arm is safe: Pawley A 192, B 200, C 189, D 212 of about 417; Le Bail A 74, B 66, C 43, D 49 of about 270.

  *Plots looked at:* the worst case of each arm, plus the fluorite cut. In A the fluorite tick has
  walked onto the data at 46.84° and the misfit shows at the edge; main's diagnostic then does not
  name it. The A, B and C worst cases are two or three lines a phase, a fit that looks good and cells
  5 to 23 % off.

  *Recommended, for the lead to settle:* D in both modes, with the message. Both `*_OFF_DATA_RIDGED`
  texts say that the peak gave the cell nothing, and give one angle at which to end the range to be
  rid of it. That angle is C's end point, so it needs no new threshold. **D departs from every surveyed
  program**: TOPAS and FullProf let the peak's position follow the cell, GSAS-II and RIETAN-FP leave the
  peak out. The wrong number their convention causes here is the 42 esd above. *Blind check
  (2026-12-23, `decision-check`):* picked D for both modes at the pattern's width, a clear call
  over A, B, C and message only, and routed it `settle`, since he had the question and answered "your
  call". It leans against the angle, because the text beside it says to widen the range. The case for
  the angle is his second sentence: using or cutting the data is the user's judgement, and it needs
  the number. The two pieces of advice then read as one choice. His words do not reach a Rietveld
  phase, whose intensities come from the structure, and D does not touch one.

  *Gotchas.* D leaves an off-data peak's width following the profile. The range end is still a
  switch: a line that crosses it changes role at the next stage's compile. The warm ramp series,
  whose lines drift across the end, is the test of that.

  *Tests:* main (`9b436537f`) merged in; the three Le Bail test fits now name `mccusker_default`, since
  a plan-less fit frees only flagged parameters (#2464). `tests/test_pawley.py`'s range-end rows: 11
  passed. The prototypes and results are in `~/.cache/ghostshift/rietx/wp-2228/arms/` (scratch).

  Next: (1) the lead settles D; (2) build it in #1843 with the tests § Tasks names, a new audit row
  for the freeze, and the diagnostics' text; (3) the carried-Pawley closing-stage task.

- **2026-12-22** (ghostshift runner, takeover of draft PR #1843) — A default Le Bail fit
  no longer lets a peak just past the end of the data drag the cell. The defect was still
  live on current main, on ten of ten patterns of the synthetic ramp. The question that had
  blocked the PR, a wrong space-group pick on PbSO₄, is gone, because that screen now fits by
  Pawley. Testing range ends nobody had tried found that the first version of the fix could
  itself put a cell far off, and so does Pawley on main today. The Le Bail half is fixed
  here. The Pawley half changes a default for every user, so it waits on the maintainer.

  *Done.* Main (`4b132fb21`) merged in. Two changes to option B:
  1. The ridge is as wide as the strongest on-data intensity of the whole pattern, where
     Pawley's is the phase's own.
  2. `lebail_update` runs the step and the partition for two rounds, then the step once
     more. `/code-review` found that one round from flat intensities leaves a tail in its
     neighbours. `report.layer0.lebail_gap` does exactly that in every Rietveld report.
  The step runs in `lebail` mode only, so a cold Pawley `suggest()` starts where it did.

  *Measured* (macOS arm64, `[dev]`, compiled tier on, default `mode="lebail"`; errors are
  cell errors from the truth in esd, and every fit reports `converged`).

  | Case | main | PR |
  |---|---|---|
  | Ramp pattern 2, a / c, Rwp | −6.78 / −9.21, 0.0584 | −0.29 / −0.19, 0.0429 |
  | Ramp pattern 4, a / c, Rwp | −7.11 / −11.44, 0.2644 | −0.29 / −0.12, 0.0841 |
  | Ramp, ten single fits | 1.2 to 32.5, eight above 9 | at most 1.25 |
  | Ramp as a warm series, no closing stage | worst 13.2 | worst 8.6 |
  | 34 range ends, Gaussian peaks | worst 9.5, eight above 3 | worst 0.99 |
  | 21 more ends, second pattern | worst 26.3, four above 3 | worst 11.5, two above 3 |
  | 21 ends below strong lines, ramp pattern 2 | worst 16.3, three above 3 | worst 12.5, two above 3 |
  | True structure's `lebail_gap`, cut 0.15° below fluorite (2 2 0) | 0.998 | within 0.02 of 1 (one round 0.658) |
  | `lebail_gap` ratio at the true start, ramp patterns 2 and 4; NAC | 2.178, 3.885; 0.98086 | 2.229, 3.965; 0.98087 |
  | 11-BM NAC, a, Rwp | 10.2512137(54), 0.14336 | the same |
  | `qarr/corundum.prn`, a / c, Rwp | 4.758826 / 12.989656, 0.15914 | 4.758821 / 12.989668, 0.15860 |
  | Real FAP, 41 ends, against its full-range cell | worst 2.36 | worst 1.45 |
  | Real corundum, 41 ends, the same | worst 3.65 | worst 3.64 |

  The ridge's width on a synthetic corundum, zincite and fluorite pattern cut 0.15° below
  fluorite's strongest line (2 2 0):

  | Fluorite cell error, esd (ppm) | Le Bail | Pawley |
  |---|---|---|
  | main | 1.6 | 42 (3787) |
  | ridge as wide as the phase's own strongest on-data line | 28 (2458) | main's |
  | ridge as wide as the pattern's | 1.3 | 1.6 (282) |
  | no ridge | 1.3 | not run |

  No ridge fails elsewhere: on the 34 Gaussian ends an intensity reached 1.4e10 and ten cells
  moved 1.5 to 2.7 esd. Weights of 0.1 and 10 give 1.3 and 1.5 esd on the cut above.

  *PbSO₄.* The extinction screen is identical on both trees (the lead of 17.0 stays under
  the 19.3 margin, and it abstains), and the step runs zero times in it. The `nudged` row needs
  no re-pin (WP-2048, 2026-12-09).

  *What stays wrong.* The step is no cure at every end: the table's 11.5 and 12.5 esd, and
  the warm series' 8.6, are silent. A pattern with no reflection on the data at all (fluorite
  alone, cut below its first line) fits worse, Rwp 0.098 against 0.054, because the ridge is
  then the floor of 1. The older entry's claim that no case is known where the step leaves a
  cell further off is withdrawn. PbSO₄ started 1 % short as P n m a and cut at 90° lands on a
  wrong cell (Rwp 1.62) where main stays near (0.44). That is sensitivity to the start: over
  42 fits of PbSO₄ as P c m n at 14 starts and 3 ends, 13 fail on main and 10 here. Seven
  are better here and one is worse.

  *Settled by Claude under the maintainer's delegation of 2026-12-12 ("Your call on all le
  bail stuff"), each checked blind on 2026-12-22 and agreed as clear:*
  1. The Le Bail width is the pattern's. Alternatives: the phase's (Pawley's), none, or zero
     intensity. **This departs from Pawley's convention, and the wrong number the convention
     would cause is the 28 esd above** (Rule 5).
  2. Two rounds inside `lebail_update`. Alternatives: accept 0.658, call twice from the two
     cold readers, or iterate to a tolerance. Since it reaches a Rietveld report, its ground is
     the reader-output delegation of 2026-11-22.
  3. No step in a cold Pawley `suggest()`. Alternative: allow it, which would move a Pawley
     answer and is outside the delegation.
  4. The PbSO₄ question is closed as stale, and `nudged` is left alone.

  *For the maintainer.* Should Pawley's ridge take the same width? Rule 5 says a convention
  found wrong "is changed everywhere in one change", and also allows a named departure. Whether
  #1843 may go first turns on which governs. The first blind check leaned to hold it and the
  second to ship it. Both sent it to him, so the PR stays a draft. Evidence for yes: the 42 esd
  above. Fits with one phase, or with no off-data reflection, cannot move, because the two
  widths are then the same number or unused. With fluorite at a tenth or a fiftieth of its scale
  no cell was worse than 2.3 esd either way. A fluorapatite series warm-started beside a
  corundum phase 3 and 100 times stronger moved by at most 0.01 esd. Its cost: an off-data
  intensity may grow to the wider width (2.1e3 to 2.0e4, and 6.7e3 to 8.2e4). It is already
  flagged as not a measurement.

  *Generality review.* `LEBAIL_OFF_DATA_RIDGED` and its suggestion hold. The two ridge
  constants and the step were weak on their words and on two measurements. The rows now carry
  the failing cases, the second Gaussian sweep and weights 0.1 and 10. No value moved. The
  step is Rule 1's first kind only in that it computes one intensity and reports it. TOPAS and
  FullProf leave such an intensity free, and GSAS-II and RIETAN-FP omit it. No real pattern
  with a certified cell shows the step helping.

  *Tests* (same venv and platform, final tree): fast selection 19637 passed, 590 skipped,
  31 xfailed. Slow rows of 51 files that touch these paths: 74 passed. The full slow suite
  was not run. `tests.reader_output` exits 0.

  *Gotchas.* `diagnostics.md` was 63 B over its budget, so the two off-data codes share a row.
  `lebail_cycles_run` is the larger round's count.

  Next: (1) the maintainer's answer on Pawley's width; (2) if yes, make it here with its test
  and re-run the Pawley files, and either way mark #1843 ready; (3) the carried-Pawley
  closing-stage task; (4) the export question deferred on 2026-11-29.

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

- **2026-11-29, later** (ghostshift runner, option B alone, PR #1843) — Under
  the maintainer's ruling of ~16:00 UTC, option A is gone and option B ships
  alone. A peak centred past the range end keeps the stage's window again, as
  on main and in TOPAS, so every Rietveld and Pawley fit is main's and A's
  re-pins are back at main's numbers. The default Le Bail fit still gets the
  fluorapatite ramp right: its cell lands within 0.3 esd of the truth where
  main puts it 6.4-9.8 esd off, `converged`. The cause there is (5 -2 4),
  itself centred 0.05° past the last channel, which the partition fed the
  unmodelled tail of the line beyond it; the off-data step takes it out of
  the partition. On NAC and on the round-robin corundum pattern the cell
  moves 0.00-0.16 esd. But the full suite finds B making the extinction
  screen name the wrong class on PbSO₄ at a 1 %-short cell, where main
  abstains, so the PR stays a draft. Task 4 (the carried-Pawley rule) stays
  open, and its only measurement was taken with A on.

  *Done.* `forward.OFF_DATA_WINDOW_TOL`, `_half_widths` and their audit row
  are removed; `on_data` and `CompiledPhase.off_data` stay. Reverted to
  main's: the three backend goldens and their README paragraph, the no-peak
  stage Rwp, the identity partition's visible count (17 at 2e-2 again), the
  hold counterfactual, nine guide pages and scripts, the GSAS-II switching
  page. The A-only window test is deleted. B's prose (step and diagnostic
  docstrings, the λ row, the Theory paragraph, the practice row, the NAC
  test's comment) is re-measured with A off. Two small changes beyond the
  ruling's list, from the generality judge: where no off-data window holds
  a channel, the step now floors those intensities instead of leaving them
  at the seed (the fit cannot see the difference; a test pins it), and a
  Le Bail silence test twins the Pawley one. The ruling, the amended Goal
  and the export deferral are in § Context.

  *Measured* (macOS arm64, `[dev]` venv, compiled tier on, this tree against
  a snapshot of `origin/main` 30929c1a8; probes in
  `~/.cache/ghostshift/rietx/wp-2228/b/`):
  - Ramp default Le Bail, cell a/c from the truth in esd (Rwp): pattern 2
    main −6.51/−8.68 (0.0557), B −0.30/−0.20 (0.0424); pattern 4 main
    −6.36/−9.84 (0.2453), B −0.28/−0.13 (0.0848). At pattern 2 (5 −2 4)'s
    window holds 46 channels and its intensity is 122.4 on main, 28.6
    under B; (6 0 2) holds none (213 on main, its seed; 0 under B). The
    earlier entry's "(6 0 2)'s intensity is 28.6" for B alone named the
    wrong reflection.
  - λ 0.1 / 1 / 10: the cell moves ≤ 0.01 esd, (5 −2 4) under 2 %.
  - 11-BM NAC default Le Bail (2-24°): a 10.2512137(5.4e-5), Rwp 0.14336,
    both main's; the eight off-data intensities all 0. Divided by its
    largest count (the floor binds): the same to 7 digits.
  - `qarr/corundum.prn` default Le Bail: main a 4.757870 c 12.987200 Rwp
    0.15792; B a 4.757866 c 12.987142 Rwp 0.15755 (−0.04 and −0.16 esd).
    (1 0 16), centred past 150° with 128 channels, takes 3841 on main and
    3226 under B, against a strongest on-data 1169: the ridge does not
    hold a tail the data measure, so NAC's "none above the strongest" is
    NAC's and not a rule.
  - The ramp divided by its largest count is not a test of the floor: the
    ramp carries no σ, so the Poisson fallback changes the weights.

  *Code review* (`/code-review high --fix`): four fixes committed (nnls's
  iteration cap falls back to `lsq_linear`; the diagnostic reads the model
  the step ran on, not the fresh compile at the fitted cell; its message
  covers an intensity set to zero; the background is built once). Declined:
  (1) `lebail_settled` reads True although the second step moves the
  off-data intensities after the partition's stop. The one-before,
  one-after schedule is settled call 3 of the earlier entry, and its
  20-round check (≤ 0.001 esd) was measured with A on; not re-measured.
  (2) An interior excluded region makes two more range ends, where a peak
  in the gap keeps the stage's window and the partition owns it:
  pre-existing, the earlier entry's item (2), not filed here. (3) The stop
  share's denominator counts the held intensities: moving it moves pinned
  numbers for a dilution that is small. (4) The ramp test inherits
  `Source.dispersion`: Le Bail intensities are empirical, so it cannot move
  the pinned cell.

  *Generality* (`generality-review` on this tree, verdicts condensed by the
  author, each judge's request quoted in substance). `LEBAIL_OFF_DATA_RIDGED` code and suggestion: holds. Deleting
  `OFF_DATA_WINDOW_TOL`: holds. `PAWLEY_OFF_DATA_SCALE_FLOOR`: weak, since
  NAC's off-data intensities sit on NNLS's zero bound, where the floor
  cannot act; it asks for the ramp and corundum scaled. Answer: corundum
  is left; the ramp has no σ (above). `PAWLEY_OVERLAP_LAMBDA`: weak, one
  synthetic development family and a self-contradicting clause. Answer:
  the clause now says where it is narrower; corundum's λ sweep is not run.
  The step itself: weak, one family with an effect, no stated kind of
  ambiguity, the partition no longer at its own fixed point (f +3.5 on
  corundum). Answer: corundum's cell is now quoted (−0.04/−0.16 esd); no
  case is known where the step leaves a cell further from its reference
  than the partition does. Neither constant holds, so neither gets
  `approved_by="checked"`; the maintainer reads both.

  *Settled by Claude* (no blind review this round; both are small and
  reversible):
  1. Where no off-data window holds a channel, those intensities land on the
     floor, not on their seed. Grounds: the ridge's least-squares answer for
     a column with no rows is zero (arithmetic). Alternative: the seed, as
     main's partition leaves it.
  2. The diagnostic reads the solved model's off-data set, not the fresh
     compile's at the fitted cell. Grounds: Rule 4, a new output says what
     was done. Alternative: the final compile's set.

  *Tests*: fast selection 16093 passed, 467 skipped, 30 xfailed, no
  failure (macOS arm64, `[dev]` venv, tree merged with `origin/main`
  30929c1a8). Five tests added, all in `tests/test_pawley.py`, 1.43 s together
  on this machine (0.08-0.77 s each).

  *Reader output*: `python -m tests.reader_output` exits 0, unchanged against
  the merge-base 30929c1a8. The diagnostic's text is the only addition a
  reader sees, on a Le Bail fit with a reflection centred off the data.

  *Full suite* (once, through `serial.py`, on the tree merged with
  `origin/main` 30929c1a8, macOS arm64, `[dev]` venv): 2 failed, 17062
  passed, 478 skipped, 47 xfailed, 1 xpassed. Both pass on a snapshot of
  main and fail on this tree run alone, so both are B's:
  - `test_extinction_gate.py::test_the_gate_misses_pbso4_at_one_percent_short`.
    The screen now picks P c - a, the wrong class, where main abstains.
    P c - a's ΔBIC is −60.15 (main −60.11), but P c - n's falls from −43.19
    to −34.36, so the lead grows from 16.9 to 25.8, past the 19.3 margin.
    With the step disabled on this tree the screen is main's again; the
    seed-to-floor change is not the cause. In P c - n's fits the step gives
    tail-only reflections (column area 0.005-0.2 on 7-12 channels) up to
    7.98e4 against a strongest on-data 1765: on a cell 1 % short the ridge
    is weak beside the misfit a tail can absorb at the range end.
  - `test_cell_runaway_safety.py`, the `nudged` row: no start from −6 to +6
    (× 1e-14) now reaches a non-finite model. The earlier entry blamed A
    for this; with A off it stays, so it is B's. The pin is re-chosen
    whenever a trajectory moves, but none in that range qualifies.


  **Question for the maintainer (blocking).** The PbSO₄ row pins WP-2076's
  ruled abstention (2026-11-13) on an out-of-basin cell, and B turns it into
  a confident wrong pick. Accept and re-pin it (as the strict xfail it was
  before WP-2076), or narrow B so a tail-only intensity cannot outgrow the
  phase's strongest on-data one (Pawley's ridge would then differ from
  Le Bail's, or change too)? Re-pinning amends a ruling's outcome, so it is
  not Claude's to settle.

  Next: the answer above. Then widen the triclinic nudge scan past ±6 and
  re-pin the first start that reaches the non-finite model; rerun the two
  rows and the full suite; mark #1843 ready. Then task 4: measure the
  carried-Pawley chain without the closing stage on this tree (the 0.43 esd
  against a 0.1 bar, 2026-11-25, was taken with A on). Then the export
  question as its own WP, for Pawley and Le Bail together.

- **2026-11-29** (ghostshift runner, option B, PR #1843) — A default Le Bail
  fit now handles a reflection centred just past the range end on both test
  cases. Its tail stays modelled (option A), so the fluorapatite ramp's cell
  stays within 0.25 esd of the truth, where main puts it 6.5-9.8 esd off. Its
  intensity no longer runs away on real data: on 11-BM NAC the fit is main's
  again, cell equal to 7 digits. The intensity of such a reflection is not a
  measurement either way. A new info diagnostic names those reflections. The
  carried-Pawley task is still open: nothing here touches Pawley.

  *Built.* `forward._off_data_step`: in `lebail` mode an intensity centred off
  the data is taken out of the partition and fitted by Pawley's own weighted
  least-squares rows plus WP-1459's off-data ridge, non-negative (NNLS), the
  rest held. It runs before and after each partition, which holds those
  intensities fixed. `CompiledPhase.off_data` is set in every mode, so the
  Le Bail probe a Rietveld report runs (`report/layer0.lebail_gap`) takes
  the step too. `LEBAIL_OFF_DATA_RIDGED` (info) names the reflections, the
  twin of `PAWLEY_OFF_DATA_RIDGED`: `_audit.py` rows (code, suggestion),
  `help.py`, the skill's diagnostics row, a Theory equation
  (`fm-lebail-off-data`), a `docs/practice.md` survey. Tests: an oracle test
  against `scipy.optimize.lsq_linear`, a Pawley-seed bit-identity test, the
  diagnostic in the ramp test, and the NAC acceptance test's intensity bound.

  *Why not a ridge inside the partition* (variant 1, built and measured, then
  replaced). Pawley's prior added to the partition's Poisson objective, with
  an exact MAP-EM step and the Newton solve, left (10 2 2) at 3.0e4 (width in
  the data's variance per unit intensity) and 3.1e4 (width matched per
  reflection to Pawley's χ² curvature). The partition hands every count left
  between peaks to the only Bragg curve there, a 1°-wide tail. Its clipped
  `max(y_obs − bkg, 0)` feeds it noise as well. A prior cannot outweigh that.
  Pawley's least squares has the background competing and no clipping.

  *Measured* (macOS arm64, `[dev]` venv, compiled tier on; probes in
  `~/.cache/ghostshift/rietx/wp-2228-optB/`, plots there):
  - NAC default Le Bail (2-24°), main / A (#1843 with WP-2316's Newton) / B:
    Rwp 0.14336 / 0.15562 / 0.14336; largest intensity 1476.5 / 36 285
    (10 2 2) / 1476.5; on-data median 60.5 / 60.2 / 59.1, so largest/median
    24× / 603× / 25×; the eight off-data intensities under B all sit on the
    floor (Pawley's fit also puts them at 0). Cell a under B = main's,
    10.2512137(5.4e-5).
  - Ramp Le Bail cell from truth, a/c in esd (Rwp): pattern 2, main
    −6.51/−8.68 (0.0557), A −0.15/−0.03 (0.0477), B −0.25/−0.15 (0.0441);
    pattern 4, main −6.36/−9.84 (0.2453), A −0.13/+0.07 (0.0950), B
    −0.18/+0.01 (0.0889). Under B (6 0 2)'s intensity is 1.45e4 / 4.2e4; the
    generating structure gives ~270 and Pawley's joint fit ~2975 (strongest
    on-data 2812).
  - Pawley and Rietveld fits bit-identical A vs B (every parameter, esd,
    intensity, y_calc sample and `str(result)`, ramp pattern 2 and NAC); NAC
    Rietveld report text identical; `lebail_gap` ratio on NAC Rietveld
    0.98086 / 0.98088 / 0.98088 (main / A / B).
  - For the judge: λ 0.1 / 1 / 10 move the ramp's cell ≤ 0.11 esd; the step
    and partition iterated 20 rounds instead of one and a half move it ≤
    0.001 esd and NAC not at all; NAC divided by its largest count (the
    ridge's floor binds) gives the same cell and Rwp to 7 digits.

  *Settled by Claude* (blind review by a fresh Opus agent, given the numbers
  and the rules, not the pick):
  1. Mechanism B-variant-2 over a ridge inside the partition, holding at zero,
     or A alone, under the 2026-11-29 ruling and the measurements. Review:
     clear, same pick.
  2. Pawley's λ and floor reused, no Le Bail constants (Rule 5, convention;
     the ruling's "twin"). Review: clear, same.
  3. One step before and one after each partition, no inner loop (measured
     ≤ 0.001 esd against 20 rounds). Review: lean, same.
  4. The Rietveld report's Le Bail probe takes the step too (closing the
     class; ratio unchanged on NAC). Review: clear, same.
  5. A new info code rather than reusing the Pawley one (Rule 5). Review:
     clear to report, lean new code; it found the first message claimed a
     hold that the ramp does not show, so the text now says the values are
     fitted to tails alone and are not measurements.
  6. The ramp's off-data intensity stays 5-15× the strongest on-data one,
     named by the diagnostic and exported like Pawley's ridged intensities
     (Rule 5, convention: Pawley's are handled the same way). **Review
     disagreed** (lean, close to clear): withhold such intensities from
     exports as a kind-1 action. That change would apply to Pawley too, so it
     is the maintainer's question below, not this PR.
  7. The path guide's jump moves from 1.5 % to 1.0 % (Rule 3: the page
     teaches `verify_steps`, and its example must not sit on a chaotic edge).
     With option A the chained 700 K warm fit at 1.5 % ends in a false
     minimum, Rwp 0.171, where main reached 0.0395. That is basin noise, not
     a trend: from 1.4 % to 1.9 % over 8 seeds the collapsed warm fit lands
     in 32 of 48 cases on this branch and 28 of 48 on main, and from 0.5 %
     to 1.25 % in every case on both. Alternative: keep 1.5 % and teach the
     false minimum. Review (fresh Opus, blind): clear, same pick.
  8. The stage guide now says both `profile` paths reach Rwp 0.0940; the
     preset's lead fell to 6e-6 (0.093951 against 0.093957). Alternative:
     print five decimals. Review: clear, same pick (five decimals would teach
     an Rwp comparison the rules refuse as evidence).

  *Re-pinned for option A* (each moved by the tail of a line centred off the
  data): backend goldens `toy_roughness`, `toy_anomalous` and `nac`, only in
  their last 23, 31 and 879 channels, by at most 2.2e-5 of the largest
  y_calc (`tests/data/README.md`); the no-peak stage Rwp 0.0402660 →
  0.0402523; the identity partition's visible count at 2e-2 windows, 17 →
  19; the no-check counterfactual of the instrument hold (the zero shift is
  still held at `zero` and `cell`; `profile` now holds nothing); the guide
  pages cell, equation, export, interval, next, path, series, stage and the
  GSAS-II switching page. Tutorial 05's committed output still says 504.8σ
  where the run gives 504.7σ; committed outputs are the builder's to refresh.

  *Generality* (judge, `generality-review`, on this branch): the two code rows
  and the suggestion row hold or are weak only for want of their own tier-3
  action row. This branch answers that, as the Pawley twin does, through the
  constants' rows, which now carry the ruling. `OFF_DATA_WINDOW_TOL`'s
  `approved_by="checked"` (option A, 2026-11-25) is **weak**: two families,
  both development data, and no run of `tests/test_scale_b_ridge.py` or a NAC
  default Rietveld fit without the closing stage quoted. The full suite on
  this tree runs the first. The λ row's stale clause ("acts only on
  directions the data do not constrain") is rewritten. The probe, schedule
  and floor questions are answered by the measurements above.

  *Tests*: fast selection 16085 passed, 467 skipped, 30 xfailed (macOS arm64,
  `[dev]` venv, before merging WP-2314); the four added tests take 1.5 s.

  *Code review* (`/code-review high --fix`, after merging WP-2314): five
  fixes committed (k(η) bisected only for off-data peaks, bit-identical on
  random inputs; the `Chosen` tag on `OFF_DATA_WINDOW_TOL`; B's numbers
  quoted beside A's; a stray probe print; a loop variable shadowing `off`).
  Left, with reasons: (1) a lattice-coincident off-data group is ridged per
  member, λ/n on its sum, where Pawley ridges it once; the docstring now says
  so, and the measured λ insensitivity covers a factor of n. (2) A peak
  centred inside an interior excluded region keeps the stage's window; that
  is outside this WP and a candidate for a new one. (3) The empty-window NaN
  path of the structure-factor partition lost its pin (both rows now see 19
  reflections); a new fixture is needed. (4) `nnls` raising on a NaN residual
  or at 3n iterations reaches the caller raw; no run has hit it. (5) A
  floored intensity that comes onto the data is lifted: on the ramp fixture
  the partition restored four on-data intensities floored at 1e-10 to their
  values to 3 decimals, at `tol` 1e-7 and 0.

  *Reader output*: `python -m tests.reader_output` is unchanged against the
  merge-base. The new code's text is the only addition a reader sees, on a
  Le Bail fit with a reflection centred off the data.

  *Full suite* (once, through `serial.py`, on the tree merged with WP-2314,
  macOS arm64, `[dev]` venv): 8 failed, 17055 passed, 478 skipped, 47
  xfailed, 1 xpassed. All 13 cases pass on a snapshot of `origin/main`.
  Two (`test_lebail_cycles` bar 1, corundum and fap) are B's: the bar's
  reference partition now holds the shipped off-data intensities, fixed.
  One (`test_indexing_unit_share` monoclinic) passes alone, a wall-clock
  budget under load. Five stay failing, and they are option A's:
  - **The round-robin QPA series breaks.** `test_acceptance_sequential`'s
    cpd-1a → cpd-1b pair, `qpa_plan`, Rietveld. Two corundum reflections,
    (3 −1 −14) and (1 0 16), sit just past 150°. At 1e-3 of their area
    their windows reach far into the data, while their on-data neighbours
    stop at 2e-2. In the collapsed warm stage the zero shift walks to
    −0.32° and the displacement to −0.36, corundum's scale floors, and the
    frozen windows lose 97 % of the intensity (Rwp 2.89 before the closing
    stage, 0.80 after, `axial_sl` 82.5). Main reaches 0.186 and 0.138. The
    same branch with `OFF_DATA_WINDOW_TOL` set back to 2e-2 reaches main's
    0.186, so A alone is the cause. It is not rounding: every axial start
    tried (0, 0.0083, 0.02, the carried 0.039) gives the same answer on each
    tree. The two other rows of that file move with it (the pre-WP-2045
    counterfactual no longer runs away; the series' mean Rwp rises 0.0015
    against a 0.001 bar).
  - `test_acceptance_wavelength`'s neutron width pin, 0.0103546 → 0.0103520.
  - `test_cell_runaway_safety`'s nudged triclinic Le Bail start: none of
    the starts −6 to +6 (× 1e-14) now reaches a non-finite model. That pin
    is re-chosen whenever a trajectory moves.

  **B alone fixes the WP's cases** (this branch, `OFF_DATA_WINDOW_TOL` set
  to 2e-2, so A is off and B on): fluorapatite ramp Le Bail cell a/c from
  truth −0.30/−0.20 esd at pattern 2 (Rwp 0.0424) and −0.28/−0.13 at
  pattern 4 (0.0848), against main's −6.5/−8.7 and −6.4/−9.8 and A + B's
  −0.25/−0.15 and −0.18/+0.01. (6 0 2)'s intensity is 28.6 and 1e-10,
  against the generating structure's ~270 and A + B's 1.45e4 and 4.2e4.
  NAC is main's again (Rwp 0.14336, cell 10.2512137(5.4e-5), largest
  intensity 1477). With A off, every Rietveld and Pawley fit is main's, so
  the five failures above and option A's re-pins in this branch revert.
  TOPAS's window would leave the same tail unmodelled (§ Context, ±0.13° on
  the ramp), so B alone is also established practice for the window.

  **Question for the maintainer (blocking).** Drop option A and ship B
  alone? Your 2026-11-29 ruling says "the window rule stays", so this
  amends it. What it costs: a peak centred past the range end keeps the
  stage's window, as on main and in TOPAS. Task 4 (carried Pawley) was
  measured with A on and would need measuring again.

  **Second question.** Should a structure-free fit (Le Bail and Pawley)
  leave an intensity centred off the data out of its exported reflection
  list (`io.exporters.reflection_table`), rather than export it with a
  diagnostic? The blind reviewer leans yes (no competent refiner would use
  one). Today Pawley exports its ridged ones, and this branch follows.

  Next: the maintainer's answer to the blocking question. If yes: set A off
  (remove `OFF_DATA_WINDOW_TOL`'s use in `_half_widths`, keep `on_data`),
  revert A's re-pins, rerun the fast and full suites. Then task 4 (the
  carried-Pawley closing-stage rule), still at 0.43 esd against a 0.1 bar
  (2026-11-25); its cause is not isolated.

- **2026-11-25** (ghostshift runner, draft PR #1843) — **paused on a
  question for the maintainer**; nothing merged. PR #1480 (WP-2075) was
  checked first: it edits `refine.py` and `report/fit_range.py`, not window
  sizing, so no collision.

  *Built* (commit f1e098ccf): `forward._half_widths`, shared by
  `compile_model` and `window_sizing`, sizes the window of any line centred
  outside `[tt_min, tt_max]` at `OFF_DATA_WINDOW_TOL` (= the closing stage's
  1e-3) whatever the stage's fraction. A line on the data is untouched, bit
  for bit. Two tests in `tests/test_pawley.py` (both fail with the rule
  removed), an `_audit.py` row (tier 3, `approved_by="checked"` pending the
  generality judge), a `docs/practice.md` row.

  *Measured on the ramp* (macOS arm64, `[dev]`, compiled tier on; probes in
  the runner's scratch, `~/.cache/ghostshift/rietx/wp-2228/probe/`):
  - Le Bail single fit, pattern 2 from the CIF cell: 6.85 → 0.11 esd (a),
    −9.24 → 0.00 (c), Rwp 0.083 → 0.054. Pattern 4: 15 → 0.09 esd.
  - Pawley single fit, pattern 2: −0.44/−0.58 → −0.57/−0.76 esd. Rietveld:
    −0.03/+0.08, unchanged.
  - Carried Pawley chain without the closing stage: worst Rwp 0.0368
    (pattern 3) against 0.0341 with it; cell up to 0.43 esd from the
    closing answer (pattern 4). Main's figure was 0.0407 and 0.77 esd. So
    the fix halves the drift but misses task 4's 0.1 esd bar, and the
    carried-Pawley rule stays. At edge windows of 1e-4 the Rwp drift goes
    but the cell scatters ±1.5 esd. Cause of the remainder not isolated.
  - Le Bail chain, no closing stage: main worst 39 esd (Rwp 0.26), fix
    worst 11.9 esd (Rwp 0.058). With the data cut at 72° or 74°, where the
    edge reflections' windows already reach the data, main and fix both
    drift 12-33 esd. Cut at 73.5°, with no reflection in the margin, both
    sit at 3.4 esd (Rwp 0.040 against 0.036 with the closing stage). So
    most of the Le Bail chain drift is not the window: it is a tail-only
    reflection's Le Bail intensity in a warm chain, plus a 3-esd lag of
    the warm one-stage fit itself. A closing stage at 2e-2 removes all of
    it (≤ 2 esd).

  *Measured on 11-BM NAC* (acceptance protocol, 2-24°): Rietveld with its
  closing stage is unchanged to 7 digits. **The default Le Bail fit is
  worse**: two tail-only reflections, (6 6 6) and (10 2 2) just past 24°,
  run away to an extracted intensity of 9.37e4, against a phase median of
  60 and a strongest real reflection of 1477. Rwp 0.143 → 0.172; the cell
  moves +1.8e-5 Å (0.25 esd) away from the Rietveld value. Main never
  showed this: its edge windows held no channel, and its closing stage (at
  1e-3 for every reflection) runs too few cycles for the runaway (max 1504).
  The partition is unstable for an intensity that only a tail determines.
  Pawley already has the cure for its own case (WP-1459's ridge); Le Bail
  has none.

  **Question for the maintainer.** The window that reaches the data fixes
  the ramp, but on real synchrotron data it lets Le Bail's partition send
  a tail-only intensity to 1500× the median. Choose one:
  (A) ship the window rule as built and accept the NAC Le Bail regression;
  (B) ship it with a Le Bail twin of the Pawley ridge, holding or bounding
  the intensity of a reflection centred off the data (a new tier-3
  heuristic, no program does it; to be designed and measured);
  (C) drop the window rule, keep the carried-Pawley rule, and file the
  ramp's Le Bail failure as known. The runner leans to B, as a close
  call: A ships junk intensities to every Le Bail user whose range ends
  inside a strong tail, and C leaves the headline 6.9-esd failure.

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
