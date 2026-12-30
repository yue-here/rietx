# WP-1811 — bodies in a series

Milestone: rigid-bodies · Status: ⬜
Depends on: 1805, 1333
Priority: P3 2026-10-06 — a series with a body is the in-situ case; a single fit is not affected

## Goal

A series reports each rigid body's orientation on every pattern. The record is a quaternion
kept continuous along the series, and the turn from the first accepted pattern with an esd.
Under `direction="both"` the two chains' orientations are compared modulo the body's
equivalences. The carry itself is built (WP-1805). This is chunk R11 of issue #561, re-cut
from issue #1558 under the 2026-11-17 ruling, sized M.

## Context

- **The carry is built.** `_carry_into` (`sequential.py`) hands each body's quaternion,
  origin and torsions to `ParameterTable.displace_anchored_dofs`. The successor's increment
  is set through `Log` (WP-1805), never by copying the increment. The wrong rule, carrying
  the increment, is off by 0.0147° at 3° (WP-1803's record), and
  `test_the_series_carry_sets_the_increment_by_log_not_by_subtraction` pins it.
- **No orientation reaches the result.** `rotation.k` is an increment that a commit zeroes,
  so each `SeriesEntry` reads 0.0 for it, with an esd. It is an anchored path
  (`ParameterTable.anchored_rotation_paths`), so `steps` and `direction_gaps` skip it
  (`sequential._relative_paths`). A torsion's twist is the same kind.
- **The stored quaternion is canonical, w ≥ 0** (`crystallography/rotation.py`). A body
  turning through w = 0 flips the whole stored vector between neighbours.
- **`SequentialRefinement.fitted_structures` holds the first chain walked only**, as a list
  over the patterns that have an entry. The backward chain's models are never published, and
  a pattern that raised shifts every later index. Its docstring says "each pattern's refined
  structure, in series order".
- **Three design questions from #1558, settled in the build.** (1) A typed record on
  `SeriesEntry`, or absolute rows in `parameters`. Rows would reach `trajectory()`, `steps`
  and `direction_gaps` with no new code. But a difference of quaternion components is not an
  angle, so a step or a gap on them would be wrong. The 2026-11-17 ruling puts the shape at
  PR review. (2) Which covariance gives the turn's esd: the last stage's rotation block, or
  the body atoms' rows. (3) Whether `fitted_structures` is keyed by pattern index and covers
  the backward chain. That changes what existing callers read, so it is settled in its PR
  under the reader-output rule.

### Inherited

- **2026-12-30, from the issue triage (#2725, a silent wrong number): four places still follow a rigid body by its place in the
  list.** `cherry_pick`, `merge`, `diff` and the GUI's stage ticks. Reproduced at `4240f87aa2` (Windows, `[dev]`) with the issue's script:
  with two bodies listed in the other order on one branch, a cherry-pick takes Rwp from 0.0546 to 0.1917, and a merge
  swaps the two bodies' values. Atoms are followed by label since WP-2140. Phases are followed by name in PR
  #2685 (WP-2429, open). Bodies are what is left. *Direction:* match a body by its name and refuse where the name
  does not settle it, as those two do. No decision is needed. It wants a pull request of its own after #2685 and draft PR #2486,
  which edit the same lines; Mike asked whether that is the order, and the batch of this triage says yes.
- **2026-12-13, from the issue triage (issue #1390, item 1): the carry leaves no
  held increment, so the 2026-12-06 entry below does not occur.** *Checked
  against the tree at `d5b132919`, and run.* `_displace_body_rotations` does
  write every untied rotation entry, held ones included. But it writes them on
  a table local to `_carry_into`. That function then calls
  `ParameterTable.apply_to_models`, which composes the increment into the
  body's `orientation` record, R₀ ← Exp(δω)·R₀. The pattern's `Refinement`
  then builds a fresh table from those models, and every build sets the
  increment to zero. So the stage starts at δω = 0 in all three directions,
  and the one free column's chart is exact. Both steps date from WP-1805
  (2026-10-06), before the issue was filed. The probe: a C₆Br body declared
  10° off the truth, the previous answer 4° off about another axis, and a
  stage freeing `rotation.0` alone (`[dev]` venv, darwin/arm64). The carried
  orientation matches the source to 1e-14°. The successor's table reads 0.0
  on all three increments. The re-charted rotation esd at the first commit
  matches a fresh solve to 1e-14, and the correlations to 2e-15. Run on the
  displaced table with no rebuild, which no caller does, the same stage is
  2.6 % off, against an esd precision of 1.3 %. So the issue read the
  mechanism right and missed the rebuild. `displace_anchored_dofs` has one
  caller, `_carry_into`. A sibling checked: `Refinement.set_values` on a held
  rotation increment also composes into the record, and the table reads 0.0
  after it. The probe scripts were kept in the triage's scratch directory and
  are not committed. The task below closes as a note.

- **2026-12-06, folded from WP-2114 (its item 1, issue #1390): a series carry
  writes a held rotation increment.** *Superseded 2026-12-13 by the entry above:
  the increment is composed into the record before any stage sees it.* This replaces the 2026-11-05 entry's
  "WP-2114 owns the fix": the fix is now this WP's, because the carry is this
  WP's seam. `_displace_body_rotations` (`params/vector.py`, checked at
  `a3caf756b`), the rotation half of `displace_anchored_dofs`, writes
  θ = E⁺·Log(R_target·R₀ᵀ) into every untied rotation entry of the body, held
  ones included. A body with one free turn direction then starts its stage at
  δω = a·t + d, with d ≠ 0 on the held components. The stage-start check
  (`refuse_partial_turns`) counts free directions, so it passes. At the commit
  the chart on the free column (`_chart_matrix`) stays the identity, which is
  exact only while ω* ∥ a. So that column's re-charted esd and correlations are
  approximate, by O(|d|·|δ|), and only at the first commit after the carry,
  since a commit zeroes every increment. Read, not run. The instrument is
  `tests/test_rigid_body.py`'s `_recharted_and_fresh`, which measures a
  re-chart against a fresh solve at the committed values. The two fixes
  WP-2114 named: compose a carry's held components into R₀ before the stage,
  or refuse a nonzero held increment beside a free one. A refusal states what
  the arithmetic cannot do, so it is tier 1 and carries no threshold. WP-2114
  keeps its items 2-4 (cross-body ties, a late hold, a profile), which share
  `_chart_matrix` but not the carry.

- **2026-12-02, from the issue triage (issue #1558), re-checked and rerun.** *Checked
  against the tree at `5e8e6a558`.* Every claim of the 2026-11-15 entry below still holds.
  `SeriesEntry` and `SeriesResult` carry no orientation field, and no `direction_gaps` row
  is on a rotation path. The reporter's ramp was rerun with `tests/test_rigid_body.py`'s
  C₆Br helpers: three Poisson patterns turned by 0, s and 2s about one axis, a start 2° and
  about 0.008 off pattern 0, and one stage freeing scale, background, origin and rotation
  (`BODY_GLOBS`). macOS arm64, `[dev]` venv.
  - **s = 3°: reproduced to the digit.** Orientation errors 0.0122°, 0.0700°, 0.0385°;
    turns from pattern 0 of 2.960° and 5.963°. The largest direction gap is 0.014 esd. Each
    `rotation.k` reads 0.0 with an esd of 0.021°-0.041°.
  - **Across w = 0: the flip reproduced.** A base 178.5° turn about the ramp axis, stepped by
    3°. The orientation errors are 0.015°-0.031° and the turns 2.996° and 5.986°. The dot
    product of patterns 0 and 1's stored quaternions is −0.9997, so every component changes
    sign for a 3° turn.
  - **s = 15°: the forward chain reproduced, the "every gap is 0.0" claim did not.** The
    forward turns are 14.998° and 29.989°, as reported. The backward chain starts cold on
    pattern 2 from the same start model, which is 32° from that pattern's truth. It converges
    into a false minimum at Rwp 0.745, against 0.023 forward, with status `converged`. The
    warm carry keeps pattern 1 there too, at Rwp 0.695. Pattern 0 recovers. The atom rows
    of `direction_gaps` catch it, at up to 31 esd (`atoms.6.x`, the Br). The same run on the
    reporter's tree `e2c5e6a42` gives the same gaps, so this is a protocol difference rather
    than a regression. Two consequences for this WP. Acceptance (a) has to name each chain's
    start, and this run is a ready case for acceptance (c).
  - **Stale in the proposal's item 5:** the refusal of a turn free in two directions of three
    is merged (PR #1388, WP-1805 ✅). WP-2114's item 1, the approximate first carried esd of a
    one-direction turn, is still ⬜, so the limit to bodies with 0 or 3 free turn directions
    stands. *(Lifted 2026-12-13: the carried esd is exact, see the entry above.)* The proposal's item 6, the per-segment free set, follows issue #1439, still open.

- **2026-11-15, from the issue triage (issue #1558): the carry is built, and the
  orientation never reaches the result.** *Checked against the tree at `98d7ba8e3`:*
  `_carry_into` (`sequential.py:786`) passes each body's quaternion, origin and torsions
  to `ParameterTable.displace_anchored_dofs` (`params/vector.py:3678`, the call at
  `sequential.py:838`). The increment-carry failure is pinned by
  `test_the_series_carry_sets_the_increment_by_log_not_by_subtraction`
  (`tests/test_rigid_body.py:515`). So the first task and the third acceptance line
  are done in substance; whoever starts this WP ticks them with what did it. The
  reporter measured, not rerun here: three-pattern C₆Br ramps at 3° and 15° steps read
  the planted turns within 0.07°, and every direction gap is 0.0. What is missing:
  - No quaternion reaches `SeriesResult`. `rotation.k` is an increment a commit
    zeroes, so it reads 0.0 on every pattern, and `steps` and `direction_gaps` skip it
    as a relative path. A torsion's twist is the same. So the acceptance line "the
    trajectory is the quaternion" fails today.
  - The stored quaternion is canonical, w ≥ 0 (`crystallography/rotation.py:17`). On a
    ramp across w = 0 the whole vector changes sign between neighbours (dot −0.9997), so
    a plotted z component jumps by 1.6 for a 3° turn.
  - `SequentialRefinement.fitted_structures` (`sequential.py:2338`) holds the first chain
    only, as a list over the patterns that have an entry, so a pattern that raised
    shifts every later index.
  The reporter offers a rewrite of this WP's goal, tasks and acceptance around the
  result surface: a continuous quaternion and the turn from the first accepted pattern
  with a propagated esd, per body and per chain, and orientations compared modulo ±q and
  the body's point group. It also asks three design questions (a typed field or
  absolute rows; which covariance gives the turn's esd; whether `fitted_structures`
  changes what its callers read). Each is a scope or reader-output call, held for the
  maintainer on 2026-11-15, so this WP's goal is unchanged until that answer.

- **2026-11-05, from the issue triage (issue #1390, item 1):** `_displace_body_rotations` writes
  into held rotation entries too, so a body with one free turn direction starts its stage with a
  nonzero held increment, and the esd re-charted at the first commit is approximate. WP-2114 owns
  the fix. Read its Context before relying on a carried body's first-pattern esds.
  *(Superseded: the fix moved here on 2026-12-06, and on 2026-12-13 the defect was found not to
  occur.)*

## Non-goals

- Bodies in a joint fit (`multi.py`).

## Tasks

- [x] The carry rule in `sequential.py`: landed with WP-1805 (`_carry_into` →
  `displace_anchored_dofs`), pinned by
  `test_the_series_carry_sets_the_increment_by_log_not_by_subtraction`.
- [ ] The orientation record on each entry, per body, for both chains. The quaternion's sign
  is chosen so that q_k · q_{k−1} ≥ 0 against the previous accepted pattern, rather than
  the canonical sign. The turn from the first accepted pattern carries an esd propagated from
  the fit's covariance. Keyed by pattern index, never by list position. A torsion's absolute
  angle is recorded the same way, continuous modulo 360°, as the moment angles are
  (`angle_paths`, #604).
- [ ] An orientation row in `direction_gaps`. It takes the smallest geodesic angle over ±q
  times the body's point group and records the element it used. The atom rows stay the main
  comparison. On a symmetric body the same element relabels the atoms, so the atom rows need
  it too.
- [ ] `fitted_structures`: keyed by pattern index and covering the backward chain, or its
  docstring corrected.
- [x] The carry into a body with one free turn direction (folded from WP-2114,
  `### Inherited`): measure the re-charted esd against a fresh solve on a
  planted carry with `_recharted_and_fresh`. An error under the esd's own
  precision closes it as a note. Otherwise compose the held components into
  R₀, or refuse the shape, with a test in `tests/test_rigid_body.py`.
  *(2026-12-13, issue triage: closed as a note. The carry already composes the
  increment into R₀ before the stage, so the esd matches a fresh solve to
  1e-14; `### Inherited` has the run. A one-direction body in acceptance (a)
  pins it.)*
- [ ] `cherry_pick`, `merge`, `diff` and the GUI's stage ticks follow a body by name (#2725, § Inherited), after #2685
      and #2486. Both need `main` merged first, since #2736 and #2729 moved `sequential.py` on 2026-12-30. Trial merges: #2486
      (`0493586443`) conflicts there and in this file; #2685 (`c49479fca9`) there, in `refine.py` and in
      `docs/milestones/v1.15.md`.
- [ ] `help.py`: what the record means, and that `rotation.k` is a step.
- [ ] Tests (the acceptance below) + obs/calc/diff PNGs to `tests/output/`.
- [ ] Skill: a row in `references/series.md` for the record.

## Acceptance

- (a) A three-pattern ramp reads the planted turns within 3 esd, and its quaternion stays
  continuous across w = 0. Each chain starts near its own first pattern. The 2026-12-02
  rerun under `### Inherited` shows why: a backward chain started 32° away converges into a
  false minimum.
- (b) A body whose orientation passes through a symmetric configuration. There the two
  chains agree only modulo the element, and `FLAT_DIRECTION` with a large esd is expected at
  the symmetric point. Expected, not yet run.
- (c) A planted real difference survives the mapping of the orientation row, so the mapping
  cannot hide a real gap. The 2026-12-02 s = 15° backward chain is one such case.
- The tests may use a body with one free turn direction: the carry into one is exact
  (2026-12-13, `### Inherited`). One ramp with such a body pins that the carry still composes
  before the stage.

## References

- Issue #561; PR #596; WP-1333; issue #1390 and WP-2114 (the folded carry item).

## Handover log

- **2026-12-13** — Issue triage of #1390, the last open item of the report.
  The one-direction carry task closes as a note: the carry composes the
  increment into the body's orientation before the next pattern builds its
  table, so no stage starts with a held increment. Measured on `d5b132919`:
  the first carried esd matches a fresh solve to 1e-14. Acceptance no longer
  limits the tests to bodies with 0 or 3 free turn directions. No code
  changed. Next: build, starting with the orientation record.

- **2026-12-06** — WP-2114's item 1, the approximate esd at the first commit
  after a series carry into a body with one free turn direction, folded in as
  a task. It is the same seam as this WP's carry and has the same dependency
  (1805). The mechanism and the two candidate fixes are under `### Inherited`.
  No code changed, and the premise was checked against the code: the
  function still writes held entries. PR #2054. Next: build, with the carry measurement
  first, since it decides whether acceptance (a) may use a one-direction body.

- **2026-12-02** — Goal, Context, Tasks and Acceptance rewritten from #1558 by the issue
  triage, as the 2026-11-17 ruling asked. The reporter's ramp was rerun (`### Inherited`).
  No code changed. Next: build.

- **2026-11-17** — Ruled by Yue 2026-11-17: the result surface #1558 asks for is built. Its
  design follows the written rules, and the field's shape (a typed field or absolute rows)
  is settled at PR review. This lifts the 2026-11-15 hold under `### Inherited`. Recorded
  from Part B item 44 of the 2026-11-17 decisions batch (Ghostshift runner, no code
  changed). Next: take the reporter's rewrite of the goal, tasks and acceptance into this
  file, then build.

- **2026-10-06** — created by WP-1803's re-cut, from #596's proposal.
