# WP-2114 — turn families composition does not keep: cross-body ties, a late hold, a profile

Milestone: unscheduled · Status: ✅ 2026-12-12 — cross-body rotation ties refused where no commit can carry them (items 2-3); a profile of one turn direction of three keeps its "error" stops and names the pinned direction in one line (item 4); item 1 went to WP-1811
Track: What fires, and what stays silent
Depends on: 1805 (PR #1388 lands the refusal these items extend)

## Goal

Every way into a rigid body's turn family is either exact or refused. A cross-body
rotation tie and a late package hold cannot make `ParameterTable._chart_matrix` re-chart an esd it
cannot compute. A profile of one turn direction of three has an answer.

## Context

**Source.** Issue #1390. WP-1805 closes in PR #1388, which refuses a body whose turn is free in two
directions of three (`RIGID_BODY_PARTIAL_TURN`). `_chart_matrix` is then exact in the shapes a stage
allows: no direction free, one, or every direction. Four ways into a turn family remained. Items 1-3 were
found by reading the code and item 4 was measured. Item 1 moved to WP-1811 on 2026-12-06. `refuse_partial_turns` and `free_turn_directions`
reached main with PR #1388 (checked 2026-12-06). `_chart_matrix`, `_displace_body_rotations` and
`_refuse_body_increment_tie` are on main at `541f0daf7` (`params/vector.py`).

**1. A series carry writes a held rotation increment: folded into WP-1811 on 2026-12-06.** The carry
is WP-1811's seam, so the measurement and the fix are a task there, and its `### Inherited` holds this
item's mechanism and its two candidate fixes.

**2. Rotations tied across bodies at a scale other than 1.** A body DOF may follow another body DOF of the
same kind. Tie body B's rotation to body A's at c ≠ 1, and both bodies' charts land on A's columns.
`_chart_matrix` writes each body's block in turn, so B's J_l(c·ω)⁻¹ overwrites A's J_l(ω)⁻¹. The two bodies
need different matrices on one column. At c = 1, with E = I for both, the blocks agree and the re-chart is
exact. A linear body's E moves with its anchor, so there even c = 1 may disagree. This predates #1388.
Options: refuse a cross-body rotation tie at stage start unless the two charts agree (c = 1, both bodies
with three directions), or refuse cross-body rotation ties outright.

**3. A package hold after the check can make the refused shape.** `Refinement._run_stage` runs
`refuse_partial_turns` before WP-1301's support hold. With item 2's ties, body A's `rotation.1` and
`rotation.2` can follow body B in a seen phase while A's own `rotation.0` is held with A's unseen phase.
That leaves A with two free directions after the check passed, and `_chart_matrix` skips the re-chart.
Refusing cross-body rotation ties closes this as well. Otherwise the check also runs after the holds.

**4. A profile of one turn direction of three has no ends.** `Refinement.profile_interval` pins one DOF and
refits the rest as stages, so on a three-direction body each refit is the refused shape. Each side stops
on `"error"`, with the refusal as its reason. #1388 pins that with
`test_a_profile_of_one_turn_direction_of_three_says_why_it_has_no_ends`. Before #1388 the call returned an
interval off refits whose esds were re-charted by the deleted projection. A profile reads only χ², so the
re-chart was never used for it. What remains is the held direction's drift at each fold: from the
2026-10-08 probe, 0.05 esd from 10° off, and small near the answer. To decide: exempt a profile refit from
the refusal, or ask a turn's interval another way. WP-2060 owned `profile_interval` and closed on
2026-11-07 (PR #1459) without changing it again, so its handover log is the record to read first.

**The instrument.** `tests/test_rigid_body.py`'s `_recharted_and_fresh` measures a re-chart against a fresh
solve at the committed values. Items 2 and 3 need it before anything changes.

**Measured 2026-12-10 (items 2 and 3).** Two c6br bodies in one P-1 phase, body B's turn tied to body A's
as B.rotation = L·A.rotation, the pair started 10° off a truth inside the tied family; 3100 points, so an
esd is itself good to about 1/√(2(N − P)) = 1.3 %. The number is the largest relative error of a
re-charted rotation esd against a fresh solve at the committed values (scratch script, `[dev]` venv,
darwin/arm64):

| L | esd error | correlation error |
|---|---|---|
| I (equal turns) | 2.8e-7 | 4.6e-7 |
| 2·I | 1.5 % (0.46 % from 3° off, 0.15 % from 1°) | 0.030 |
| 0.5·I | 3.6 % | 0.050 |
| −I | 4.5 % | 0.13 |
| R, a proper rotation (90° about z) | 2.9e-7 | 7.6e-7 |
| −R (improper) | 13 % | 0.18 |
| one axis each (A's rotation.0 alone, B's rotation.0 = 2·A's) | 1.5e-8 | 4.9e-8 |
| A all three, B's rotation.0 = A's alone | 4.9 % | 0.072 |

The error grows linearly with the turn the stage made, and every inexact row but the 3° and 1° ones exceeds
the esd's own precision, so item 2 is a defect and not a note. The exact rows follow from the algebra: a turn
about one fixed axis composes by addition, and J_l(R·ω) = R·J_l(ω)·Rᵀ for a proper rotation R, so its block
equals A's. Anything else changes the family of poses the next stage explores, which no matrix restates. The
same classes as #801's partial turn, which the maintainer answered by refusing (answer (c)).

**Tier.** A refusal states what the arithmetic cannot do, so it is tier 1 and carries no threshold.

## Non-goals

- A body in a series, the carry of item 1 included: WP-1811.
- Where a body's origin sits: that question is with the maintainer in issue 1417, which has no WP yet.

## Tasks

- [x] Measure items 2 and 3 with `_recharted_and_fresh`: the esd error against a fresh solve on a cross-body tie at c ≠ 1. A measured error under the esd's own precision closes that item as a note. *(2026-12-10: 1.5 % to 13 % after a 10° turn against an esd precision of 1.3 %, so a defect; the table is in Context.)*
- [x] Items 2 and 3: refuse the cross-body ties the charts cannot serve, which also closes item 3, or run the check after the holds. *(2026-12-10: `RIGID_BODY_SHARED_TURN`, raised by `refuse_partial_turns` after the per-body check. Kept: every body turning about one axis, and equal turns on three-direction bodies off a special position. Both survive the support hold, so the check stays before it.)*
- [x] Item 4: decide and land the profile's route, with its test replacing or keeping `test_a_profile_of_one_turn_direction_of_three_says_why_it_has_no_ends`. *(2026-12-10, settled by Claude under the maintainer's answer (c) on #801 and DESIGN-RULES Rule 5 *Direction*: the profile keeps stopping on `"error"` and the test stays. Exempting a profile refit would amend that ruling, so it is his; a chart-free profile is built for no case.)*
- [x] Tests for each shape in `tests/test_rigid_body.py`. *(2026-12-10: `test_a_shared_turn_*` and `test_a_fit_refuses_a_shared_turn_before_writing_anything`; item 4's test is kept as it was.)*
- [x] Item 4's stop reason: a profile point that hits `RIGID_BODY_PARTIAL_TURN` quotes the refusal's remedies (free all three, hold all three, tie to one axis), which a profile's caller cannot act on. Weigh a one-line reason naming the pinned direction instead. It is reader output, so it takes the blind check. From the 2026-12-10 decision check. *(2026-12-12, settled by Claude under the reader-output rulings and Rule 4, checked blind: `parameter_interval._pinned_turn` words the point in one line naming the pinned DOF and each body it splits; the refits and the `"error"` stops are unchanged.)*
- [x] Skill: a row for any new refusal in the diagnostics reference, or "none" if the code stays `RIGID_BODY_PARTIAL_TURN`. *(2026-12-10: `RIGID_BODY_SHARED_TURN`'s row in `references/abstention.md`.)*

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_rigid_body.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- Issue #1390; WP-1805, WP-1811, WP-2060; PR #1388.

## Handover log

- **2026-12-12** — Asking for the profile interval of one turn direction of
  a rigid body that turns in three directions now says in one line why there
  is none. Pinning that direction leaves the body free to turn in the other
  two, and every refit refuses that shape. Each side's point used to carry
  the whole refusal, with three remedies that each undo the pin. The line now
  names the pinned rotation DOF and each body the pin splits. Nothing else
  moved: the refits run and stop as before, and a fit prints the same text.
  This was the WP's last task, so it closes. PR #2197.

  *Done.* `strategy.parameter_interval._pinned_turn` builds the line from
  `free_turn_directions`, counting the pinned path, and what the fit's answer
  stage held, as held. `_walk` records it in place of a refit's refusal text
  when that text starts with `RIGID_BODY_PARTIAL_TURN:`. The profile test now
  pins the exact text, and
  `test_a_pinned_turn_direction_names_every_body_it_splits` covers the other
  shapes: a shared equal turn names both bodies, and a turn tied to one axis
  or a pin off the turn gives no line. Release note `wp2114.changed.md`.
  Siblings: the profile is the only refit the package runs with a rotation
  DOF pinned. A pin reaches `RIGID_BODY_PARTIAL_TURN` before
  `RIGID_BODY_SHARED_TURN`, and the Z-matrix refusals refuse a free internal,
  which a pin cannot create.

  *Measured.* The point's text went from 450 to 190 characters on the test
  body. Fast selection on this branch with main merged at `c7ad3fc20` (`[dev]` venv, darwin/arm64, beside another shift's runs): 17835 passed, 536 skipped, 31 xfailed in 11 min 6 s. The branch adds one test of one case, 0.03 s in that run. `tests.reader_output`: unchanged (exit 0); the
  standard fit runs no profile.

  *Review.* `/code-review high --fix` found two nits. Taken: the match reads
  the code with its colon, so a later code sharing the prefix keeps its own
  text. Declined: a clause in the skill's `RIGID_BODY_PARTIAL_TURN` row for a
  profile point. The point's own line says the direction has no interval,
  and the package's output is the cheapest place that holds it (WP-1338).

  *Settled* (blind `decision-check`, which picked the same option and revised
  the wording; its wording was adopted). The options were to leave the
  refusal text, to replace it with one computed line while the refits still
  run (taken), to do that and skip the refits, or to refuse the call up
  front. Grounds: the reader-output rulings in `docs/rulings.md` (a line
  that gives no action is junk) and Rule 4. Skipping the refits saves only a
  refusal at stage start, which costs nothing. Refusing up front would undo
  item 4's kept `"error"` stops.

  *Generality.* Not dispatched: no `_audit.py` change, and the line is
  computed from the table with no threshold.

  Next: nothing in this WP. Issue #1390 stays open for its item 1, the series
  carry, which is a task in WP-1811.

- **2026-12-10** — Two rigid bodies can no longer share a turn in a form
  that makes their esds wrong. Before, tying one body's rotation to another's
  at a scale, with a sign, or to part of a three-direction turn ran, and the
  rotation esds came back 1.5 % to 13 % off after a 10° stage turn. That is
  above the 1.3 % to which an esd is itself known. Such a stage now refuses
  at its start, as a turn free in two directions of three already does, and
  names the calls that fix it. The two shared turns that stay exact still run.
  The late-hold problem (item 3) closes with it, and the profile question
  (item 4) is settled as it stands. PR #2168.

  *Done.* `ParameterTable._refuse_shared_turns`, called at the end of
  `refuse_partial_turns`, so both runners (`Refinement._run_stage`,
  `JointRefinement`) reach it. Bodies whose rotation rows of C share a free
  column form a group. A group passes when every body has rank 1 (a turn
  about one axis, composing by addition, chart the identity), or when every
  body is a three-direction body off a special position with identical rows
  (each block J_l(ω)⁻¹). Anything else raises `RIGID_BODY_SHARED_TURN`
  naming the bodies, the shared columns, the `untie` call on the tied paths
  and the two `tie_equal` remedies. Item 3: both kept shapes survive the
  support hold, since it holds a column only when nothing it moves is seen;
  in the identical-rows shape every column moves every body, so all three go
  or none does. `test_a_shared_turn_a_late_hold_could_split_is_refused_at_stage_start`
  pins that reach. Review fix: `RIGID_BODY_UNSUPPORTED`'s advice named
  `<body>.rotation.*`, which holds none of a shared turn's columns owned by
  another body; it now lists every free column reaching the turn. Theory
  page, joint reference, skill row (`references/abstention.md`), release
  note `2168.code-to-check.md`.

  *Measured.* The table in Context (scratch script, `[dev]` venv,
  darwin/arm64). The error grows linearly with the stage's turn (2·I: 1.5 %,
  0.46 %, 0.15 % from 10°, 3°, 1°). Fast selection on the final tree
  (`[dev]`, darwin/arm64, main unmoved since the branch): 17602 passed, 497
  skipped, 31 xfailed in 12 min 43 s. The branch adds 8 cases in 5 tests,
  all passing, 3.1 s together in one run here, the slowest 1.6 s, so none
  joins the slow tail. `tests/test_rigid_body.py` alone: 76 passed.
  `tests.reader_output`: unchanged (exit 0); the new text is a refusal and an
  advice line, which the standard fit never prints.

  *Settled* (blind `decision-check`, which agreed on calls 1-3 and 5 and
  revised 4). (1) Refuse the inexact shapes, rather than approximate, report
  or leave them: Rule 4, and `RIGID_BODY_PARTIAL_TURN`'s convention (Rule 5).
  (2) Keep the two exact shapes reached by `tie_equal`; refuse a
  proper-rotation map, which is exact but needs a rounding bound on the tie's
  coefficients that nothing supplies (a lean, on Rule 5 *Direction*).
  (3) No second check after the holds: the kept shapes are hold-stable.
  (4) The refusal's text names runnable calls on the real paths and says the
  tie stops holding (the checker's revision, adopted). (5) Item 4 stays as it
  is: exempting a profile refit would amend the maintainer's answer (c) on
  #801, and a chart-free profile is built for no case.

  *Gotchas.* `tie_equal` refuses a path that already follows another, so
  every remedy starts with `untie`. `untie` returns the paths refinable, not
  held, so the plan's globs free them again. #1390 stays open: its item 1
  is WP-1811's series carry.

  *Generality.* Not dispatched: no `_audit.py` change, and a refusal of what
  the arithmetic cannot do is tier 1 with no threshold.

  Next: the wording task on a profile's stop reason, or nothing; it is P4.

- **2026-12-06** — Item 1, the series carry, folded into WP-1811 as a task,
  with its mechanism in 1811's `### Inherited`: the carry is 1811's seam and
  both WPs wait on 1805. This WP keeps items 2-4, which share
  `_chart_matrix` but not the carry, so it stays open. Its title, goal,
  tasks, dependency and priority line now name three items. No code changed.
  PR #2054.
  Next: the measurement of items 2 and 3, which may retire them.

- **2026-11-05** — created, from the 2026-11-05 issue triage (issue #1390). Checked against the tree at `541f0daf7` and PR #1388's WP file: the named functions exist as the issue says, and items 1-3 were read, not run; no open WP owns the seam: WP-1805 closes in #1388, WP-1811 owns the carry and not the chart, and WP-2060 owns the profile and not the refusal. Combined because all four sit on `_chart_matrix` and `_recharted_and_fresh`. Next: the measurement, which may retire items.
