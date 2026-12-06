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
  esd as before, with no screen bound. A scale the solve refines keeps its solved
  value, so every fit that frees its scales is bit-identical. Tests: two cases in
  `test_phase_significance.py` (a real phase held low, a blank held high), the step's
  exactness on a linear problem, and the flat pair held as unseen on both runners in
  `test_joint_xray_neutron.py`. One sentence in the manual's `reference/refinement.md`.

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
  - After: single, under 1e-7σ at every answer, the cell held from the `cell` stage, the
    background at 1.0 at 8 of 8 k. Joint, `PHASE_UNCONSTRAINED` at 8 of 8 k. The X-ray
    constant lands at 1.0 (k = 0) or −4155.72 (seven k), the neutron one between −6307
    and −6946.
  - The same fixture with `phases.*.scale` added to the `bkg` stage: both constants
    exactly 1.0 at k = 0, 1, −3, with `PHASE_UNCONSTRAINED`.
  - LaB₆ from `test_phase_significance.py`, scale held. A real phase planted at 2.5e-7
    and held at 2.5e-8: main held it as unseen (1.4σ to 2.5σ); now 14σ to 19σ, the cell
    2.6e-7 Å from the planted one. The blank frame held at 7.5e-4: main read 76581σ and
    the cell ran away (`CELL_RUNAWAY`); now under 2.5σ, the cell held. Held at 10× the
    truth, both trees end with the phase held and reported.
  - `python -m tests.reader_output`: exit 0, unchanged.
  - The WP's three candidate statistics were not measured. Each assumed a free scale.

  *Not generalised.* The stage-start hold still reads the screen at the stored scale.
  There a high reading only keeps a phase free, and a low one means its paths are
  flat, which is what the hold needs. The QPA, the default cell window and the
  collapse's restore of a held-scale phase are unchanged.

  *Question for the maintainer* (the re-pin task waits on it): should `profile_only`
  refine each phase's scale when the fit is in Rietveld mode? The plan's description
  says "Background, zero shift, lattice parameters and widths only". Under it a
  Rietveld phase keeps whatever scale it was handed. RIETAN-FP's and MAUD's staged
  plans start with scale and background (`docs/practice.md`). Yes changes a preset for
  every user, and moves the numbers of every Rietveld-mode `profile_only` fit. No
  keeps this fixture's background where the solver stops, and the pin stays withdrawn.

  *Next:* the maintainer's answer. Yes: add the scale to the plan's first stage in
  Rietveld mode, then pin the flat pair's backgrounds at 1.0, checked on Linux in CI.
  No: close the WP with the re-pin dropped.

- **2026-11-29** — created by WP-2003's session (issue #1411 item 4). No open WP owns
  the mechanism (Context, last paragraph but two). The evidence is WP-2003's sixth-session
  measurement, restated above so this file stands alone.
