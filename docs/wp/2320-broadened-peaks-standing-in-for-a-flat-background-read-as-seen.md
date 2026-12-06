# WP-2320 — Broadened peaks standing in for a flat background read as a seen phase

Milestone: unscheduled · Status: 🔄 2026-12-06 — the support test reads a scale no stage refines at the data's value (PR #2057); the background re-pin waits on whether `profile_only` refines the scale in Rietveld mode
Track: What fires, and what stays silent
Depends on: —
Priority: P2 2026-11-29 — a silent wrong answer on a path few fits take: on data with no peaks, the background lands wherever the last solve stops (1.0 on macOS arm64, 2931 on Linux x86-64), reported `converged` or `max_iter` with no code naming the cause

## Goal

On a pattern with no Bragg peaks, a phase whose widths can grow until its peaks
imitate the background is held as unseen, on both the single and the joint
runner. The background then lands on the data's level on every platform, and the
joint test in `tests/test_joint_xray_neutron.py` can pin it again.

## Context

**The defect.** The support test (`refine._answer_significance`, WP-1523; the root
CLAUDE.md invariant "A phase the data cannot see is a flat direction") holds a
phase whose scale is under 3σ of its counting-noise esd. A phase is meant to
reach the pattern only through `scale × |F|² × profile`. Here the profile
stage gives it a second route: its widths grow until its peaks are broad enough
to stand in for a flat background. Its scale then carries real gradient, so it
reads as measured, and the hold releases it.

**Measured in WP-2003's sixth session** (2026-11-03, macOS arm64, `[dev]`; its
handover log's *Measured*, last item). The fixture is
`tests/test_joint_xray_neutron.py::test_a_mixed_joint_fit_runs_at_all`: a flat
X-ray pattern and a flat neutron pattern, both at 1.0 counts from 20° to 80°,
fitted jointly with corundum under `profile_only`.
- Through `profile_w` the scale's z stays at 3e7 to 8e5, because the broadened
  peaks stand in for the background.
- The profile stage reads z = 1e-13 and collapses 14 paths.
- The closing stage starts with them held, reads z = 7.7e5 at its answer and
  releases all 14.
- Its second solve runs to `max_iter` with every column free on data with no
  peaks. The background constant lands at 1.0 on macOS arm64 and at 2931.21 on
  Linux x86-64 py3.11 (CI, twice, the same digits). A pin on 1.0 (`d8f0da7`)
  failed CI and was withdrawn (`223a2f7`).
- Before WP-2003's C10 the same pair ran the background constants to −2467 and
  −13175 (Rwp 2.5e4), reported `converged`. The defect is older than C10.
- The single X-ray fit releases the same way.

**Why no open WP owns it** (2026-11-29). WP-1311, 1460, 1535, 1930, 2012 and 2225
say "flat pair" for two degenerate parameter columns, a different thing. WP-1523
built the support test and is closed. WP-2003 found the defect while auditing
the joint hold, and an audit fixes no support test (its Non-goals).

**The fix's constraint.** The support test cannot tell this case from a real
weak phase by the scale's z alone, since both have real gradient. Candidate
evidence, none measured yet:
- the phase's widths at the answer against the instrument's own, since a
  phase imitating a background needs widths far past any physical size;
- the projection of the phase's contribution onto the background column span
  (`optimize.statistics.background_absorption`, the root CLAUDE.md's
  "Background flexibility" invariant): a contribution the background can
  absorb almost entirely is not a seen phase;
- the number of lines whose peak rises above the local background by more than
  its noise (`phase_line_counts`' neighbour).

**The tier of each rule this WP adds.** A support test is an automatic action
(a hold). Its statistic must be physics or arithmetic (tier 1) or carry three
families under the mechanical ground (`../milestones/generality.md` § The rule),
and the hold's action is already approved (WP-2002 B1). A new threshold is tier
3 until measured. Kind of ambiguity 1: no competent refiner lets a phase with no
peaks in the data refine its widths into the background.

## Non-goals

- The range-end defect (WP-2228), a different missed tail.
- The 3σ threshold itself, tiered by WP-2002 (B1).

## Tasks

- [x] Reproduce on both runners, single X-ray and joint, with the per-stage z and
      the width at each stage. Record the widths the phase reaches against the
      instrument's.
- [x] Measure each candidate statistic above on this case and on the real weak
      phases the support test must keep (`test_a_weak_real_pair_is_still_refined`,
      WP-1523's suites). Choose by separation, never by Rwp.
      *Superseded in part, 2026-12-06*: the reproduction found that
      `profile_only` never frees the scale, so the three candidates were not
      measured. The test reads the scale the data give instead (handover log).
- [x] The test, in the support test's one authority, on both runners.
- [ ] Re-pin the joint flat pair's background at the data level, checked on Linux
      in CI before the pin lands. *Blocked 2026-12-06*: with the scale held at
      1, no answer puts the background on the data. Waits on the question in
      the handover log.
- [x] Tests + PNGs to `tests/output/`.
- [x] Skill: none expected. A hold already reports itself (`PHASE_UNCONSTRAINED`).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_joint_xray_neutron.py tests/test_joint_phase_significance.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## Handover log

- **2026-12-06** — ghostshift runner, PR #2057. The defect was not the widths.
  The `profile_only` plan never refines a phase's scale, so corundum stayed at the
  scale it was handed. The support test then read that stored value as a measurement
  and called a phase with no peaks seen. The same reading called a real phase unseen
  when its stored scale was low. The test now reads a scale that no stage refines at
  the value the data give it. Both runners now report the flat pair's phase as unseen.
  The background still cannot land on the data while the scale stays held, so the
  re-pin waits on one question for the maintainer (below).

  *Done.* `refine._answer_significance` and `joint._joint_answer_significance` read
  a phase whose scale is not in `moving_paths` at the scale one Gauss-Newton step
  with it freed would reach (`refine._fitted_scale_theta`), over the same marginal
  esd as before, floored at zero, with no screen bound. This covers a scale the plan
  never frees and one the caller fixed with `Refinement.hold`; the measurement lifts
  the hold around its own `set_vary` (`ParameterTable._lift_holds`). A tied or locked
  scale, and a phase with no line in range, keep the screen. A stage's start reads
  the previous answer's significance alone for such a phase
  (`refine._start_support`), so a real phase stored low is not held at every start
  and released at every answer. A scale the solve refines keeps its solved value, so
  every fit that frees its scales is bit-identical. Tests: three cases in
  `test_phase_significance.py` (a real phase held low by the plan and by a user hold,
  a blank held high; all three fail on main), the step's exactness on a linear
  problem, and the flat pair held as unseen on both runners in
  `test_joint_xray_neutron.py`. `test_fit_usable.py`'s positive arm put a minor phase
  at a held scale beside data without it, and read seen only through this defect: its
  data now carry the minor phase. `StageResult.held`'s audit row names the reading.
  One sentence in the manual's `reference/refinement.md`.

  *Measured* (macOS arm64, `[dev]`, py3.12; eight starts with the X-ray W multiplied by
  1 + k·1e-14, k = 0, ±1, ±3, ±7, 20).
  - Before: the scale stayed at 1.0 in every stage. The test read 3.0e7σ, 1.7e7σ,
    1.4e7σ and 7.7e5σ at the first four answers, which is the screen at the stored scale.
  - Widths against the instrument's. Single X-ray: W 0.001 → 0 and X 0.001 → 0 deg², so
    the peaks fell between the 0.05° channels. The background landed at 1.0 at 8 of 8 k.
    Joint neutron: W 0.09 → 6.98 deg², X 0.001 → 25.3, Y 0 → −37.6, so the peaks widened
    into the background and read 40σ. The collapse then restored the X-ray widths and
    their peaks came back. The X-ray constant landed at −7775, −655, −7299 or −11483,
    with no `PHASE_UNCONSTRAINED`.
  - After, on the final tree: single, under 1e-7σ at every answer, the cell held from
    the `cell` stage, the background at 1.0 at 8 of 8 k. Joint, `PHASE_UNCONSTRAINED`
    at 8 of 8 k. The X-ray constant lands at 1.0 (k = 0) or −4155.72 (seven k), the
    neutron one between −6307 and −6946.
  - The same fixture with `phases.*.scale` added to the `bkg` stage: both constants
    exactly 1.0 at k = 0, 1, −3, with `PHASE_UNCONSTRAINED`.
  - LaB₆ from `test_phase_significance.py`, scale held. A real phase planted at 2.5e-7
    and held at 2.5e-8: main held it as unseen (1.4σ to 2.5σ); now 15σ to 19σ past the
    first answer, one solve per stage (8 solves for 5 stages before `_start_support`),
    the cell 1.5e-5 Å from the planted one (esd 1.1e-3). The blank frame held at 7.5e-4:
    main read 76581σ and the cell ran away (`CELL_RUNAWAY`); now under 2.5σ, the cell
    held. Held at 10× the truth, both trees end with the phase held and reported.
  - `python -m tests.reader_output`: exit 0, unchanged.
  - The WP's three candidate statistics were not measured. Each assumed a free scale.
  - Fast selection (`-m "not slow"`, `[dev]`, macOS arm64, py3.12, tree 79ded1fe1): 16899 passed, 492 skipped, 31 xfailed. The change adds five test items, 4.2 s between them. The slow selection did not run here.

  *Review.* `/code-review high --fix` found ten. Eight fixed: a lineless phase taken
  for a caller's scale (it broke bit-identity on fits that free their scales), a
  non-finite residual raising, the joint densifying its matrix per phase, a negative
  reading, a scale column listed twice, two stale docstrings, a joint assertion that
  could not fail, the manual naming no hold. Of the two it left, the double solve is
  fixed by `_start_support`, and the hold flag is now written by the table.

  *Generality* (judge, unedited verdicts; the tables are in the session's record):
  - Item 1, the data-scale reading: **holds.** Tier 1 statistic, kind 1; threshold
    and action unchanged. Owed: docstring wording (fixed), and row 7 "weak":
    `PHASE_UNCONSTRAINED`'s message says the scale "was at most zσ from zero" beside
    a stored scale of 1.0, and no field carries the data's scale.
    Author: a message change is a reader-output change, left to the maintainer below.
  - Item 2, the fallback where `set_vary` declines: **weak**, families **fails**.
    Author: the user-hold case it named is now read at the data's value and tested;
    a tied or locked scale keeps the screen, untested.
  - Item 3, the audit table: no row or retier; an evidence clause owed on
    `StageResult.held` (added).

  *Blind review* of the calls below (fresh Opus agent, given the evidence without the
  picks): agreed on all six, and that the preset question is the maintainer's. Its
  one caveat: a plan's first stage has no previous answer, so a real phase stored low
  is still held at that stage's start and released at its answer (one extra solve).

  *Settled by Claude* (most important first).
  - The reading for an unfitted scale: the one-step least-squares value over the
    marginal esd, on Rule 1 kind 1 and arithmetic (tier 1, the threshold unchanged).
    Alternatives: the WP's three candidates (each a new tier-3 threshold), leaving such
    phases out of the test, or changing the plan.
  - A refined scale keeps its solved value, so every such fit is bit-identical.
    Alternative: the one-step value everywhere.
  - A user-held scale is read the same way. Alternative: its stored value.
  - A stage's start takes the previous answer's reading alone for such a phase.
    Alternative: the minimum with the screen, at a second solve per stage.
  - The flat pair pins the report, never a background value (WP-2086's "a test pins the
    decision, never the landing"). Alternative: pin −4155.72, which moves with k.
  - `test_fit_usable.py`'s positive arm gets data containing its minor phase.
    Alternative: keep the old reading for that case.

  *Not generalised.* A plan's first stage reads the screen at its start (no prior). A
  tied or locked scale keeps the screen. The QPA, the default cell window and the
  collapse's restore of a held-scale phase are unchanged.

  *Questions for the maintainer.* (1) The re-pin task waits on this one: should
  `profile_only` refine each phase's scale when the fit is in Rietveld mode? The plan's
  description says "Background, zero shift, lattice parameters and widths only". Under
  it a Rietveld phase keeps whatever scale it was handed. RIETAN-FP's and MAUD's staged
  plans start with scale and background (`docs/practice.md`). Yes changes a preset for
  every user, and moves the numbers of every Rietveld-mode `profile_only` fit. No keeps
  this fixture's background where the solver stops, and the pin stays withdrawn.
  (2) Should `PHASE_UNCONSTRAINED` say, for a scale no stage refined, that it was read
  at the data's value rather than the stored one? It is a reader-output change.

  *Next:* the maintainer's answers. To (1), yes: add the scale to the plan's first
  stage in Rietveld mode, then pin the flat pair's backgrounds at 1.0, checked on
  Linux in CI; no: close the WP with the re-pin dropped. To (2), yes: one clause in
  the message where the phase's scale was not in the free set.

- **2026-11-29** — created by WP-2003's session (issue #1411 item 4). No open WP owns
  the mechanism (Context, last paragraph but two). The evidence is WP-2003's sixth-session
  measurement, restated above so this file stands alone.
