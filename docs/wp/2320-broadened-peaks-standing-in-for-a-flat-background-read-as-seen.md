# WP-2320 — Broadened peaks standing in for a flat background read as a seen phase

Milestone: unscheduled · Status: 🔄 2026-12-06 — claimed by @yue-here (ghostshift runner)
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

- **2026-11-29** — created by WP-2003's session (issue #1411 item 4). No open WP owns
  the mechanism (Context, last paragraph but two). The evidence is WP-2003's sixth-session
  measurement, restated above so this file stands alone.
