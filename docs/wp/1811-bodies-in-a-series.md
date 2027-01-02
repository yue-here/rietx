# WP-1811 — bodies in a series

Milestone: rigid-bodies · Status: 🔄 2026-12-22 — every task built on branch `wp1811/bodies-in-a-series`; the record's shape, the turn's covariance and `fitted_structures`' keying are the three calls #1558 left to review
Depends on: 1805, 1333
Priority: P3 2026-10-06 — a series with a body is the in-situ case; a single fit is not affected

## Goal

A series reports each rigid body's orientation on every pattern. The record is a quaternion
kept continuous along the series, and the turn from the first accepted pattern that measured
it, with an esd.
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
  #2685 (WP-2429). Bodies are what is left. *Direction:* match a body by its name and refuse where the name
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
- [x] The orientation record on each entry, per body, for both chains. The quaternion's sign
  is chosen so that q_k · q_{k−1} ≥ 0 against the previous accepted pattern, rather than
  the canonical sign. The turn from the first accepted pattern that measured the orientation carries an
  esd propagated from the fit's covariance. Keyed by pattern index, never by list position. A torsion's absolute
  angle is recorded the same way, continuous modulo 360°, as the moment angles are
  (`angle_paths`, #604).  *(2026-12-22: `SeriesEntry.bodies`, `BodyOrientation`,
  `TorsionAngle`, `sequential._orient_along`.)*
- [x] An orientation row in `direction_gaps`. It takes the smallest geodesic angle over ±q
  times the body's point group and records the element it used. The atom rows stay the main
  comparison. On a symmetric body the same element relabels the atoms, so the atom rows need
  it too.  *(2026-12-22: `sequential._orientation_gaps`, the element from
  `crystallography.bodies.body_rotations`, `DirectionGap.element` and
  `.backward_path`.)*
- [x] `fitted_structures`: keyed by pattern index and covering the backward chain, or its
  docstring corrected.  *(2026-12-22: a dict keyed by `SeriesEntry.index`, and
  `backward_fitted_structures` / `backward_fitted_instruments`.)*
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
- [x] `help.py`: what the record means, and that `rotation.k` is a step.
- [x] Tests (the acceptance below) + obs/calc/diff PNGs to `tests/output/`
  (`tests/test_bodies_in_a_series.py`).
- [x] Skill: a row in `references/series.md` for the record.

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

- **2027-01-01** — A rigid body now follows the same rule as an atom and a phase, in a
  series and in `Refinement.edit` (PR #2486, on top of #2685, WP-2429). A tie or a restraint
  on a body stays on that body, or the change is refused and the message names it.
  - *One rule.* `main`'s `entry_moves` and `carry_restraints` already followed a body by name,
    so this branch's own `body_moves` over place, and its restraint code, are gone. The values
    a series carries go through `twins.value_moves`, which now names bodies and torsions
    too: the object the hook was given, then the same contents, then the name, never the
    place. So a body that a hook renames and moves at once keeps its pose, where the
    entry below started it at the declared one.
  - *Another body in A's place, under another name,* took A's tie in an edit, with nothing
    said, on `main` after #2685 too: a list of the same length read as entries changed where
    they stood. Now `edit` and a series refuse it. A body under a new name is A where it alone
    holds all that A held, which replaces the test on its atoms in the entry below.
  - *A fresh reader found four more faults* (2027-01-02), each now with a test. (1) A phase a
    pattern cannot see, kept from its cold rung, is handed on as the pattern before held it. It
    was read in the unseen pattern's order of bodies, so a hook that reversed them there gave
    each body the other's pose: 70° off on the next pattern, at the Rwp of the right answer
    (0.0186) and with the same codes. `main` did not do this. (2) A tie told on a
    `Refinement` follows the body the hook was given (`entry_moves`' `through`), as it
    follows an atom. Two bodies or two phases that swapped names turned A follows B into B
    follows A. (3) A value restraint in a phase that is renamed while another phase comes or
    goes is read through that phase's own lists; it stood on the body's old place. (4) A
    Z-matrix line's values follow its atom, and dummy lines pair in order. (2) to (4) were on
    `main` too.
  - *Two phases that swap names in the edit that also changes one's bodies* leave a value
    restraint on the body's old place, on `main` too: neither phase is missing by name.
  - *Still open, on `main` too*: bodies reordered in `ref.structure` itself. `_settle_phases`
    refuses a phase list changed in place, and looks at none of the lists a phase holds.
  - Next: as the entry below says. #2725 is its own pull request.

- **2026-12-29** — `main` is merged (PR #2486), so a series can start from a fit whose bodies
  are tied, and each body starts where that fit left it. A body now keeps its pose and its
  ties when a `prepare` hook changes its place in the list.
  - *The fault* was in the carry, on `main` too: it matched bodies by place. Two bodies
    turning 3° a pattern, their list reversed on every other pattern, read 72° with an esd
    of 0.04° at Rwp 0.018. A body turning 12° a pattern after another left read 22.7° for
    36°, in both chains, so no gap showed it. Synthetic patterns, C₆Br in P-1.
  - *The fix* is `twins.body_moves`, which matches by name. `entry_moves` reads it, so a tie
    between two bodies follows them through `Refinement.edit` as well.
  - *Four more places read by place*, found by reading that fix cold. (1) A body's origin
    tied to a named variable, with a hook that adds a body ahead: the variable read 0.0036
    and 0.0042 for a planted 0.008 and 0.012, at Rwp 0.018 with nothing said. (2) Torsions
    within a body, in the carry and in a tie: a reordered list gave each the other's angle,
    and a list of another length raised. (3) The series numbering (WP-1991) counted bodies
    by place, so `trajectory` of an origin joined two bodies. It now numbers them by name
    within their phase, as it does phases, and torsions within their body. A name the
    declared structure lacks brings its displacement DOFs into the skipped set: on the declared
    paths alone, a renamed body's `origin.dof.0` headed `direction_gaps` at 26 esd over two
    chains that agree. (4) A value or linear restraint on a body's path, which stayed on the
    place and pulled another body's origin from 0.3098 to 0.3124.
  - *A body put in another's place* was read as that body renamed, on `main` too. A hook
    that swapped body A for body D on pattern 1 gave A the pose of D on pattern 2: 120°
    off at Rwp 0.80, now 0.02° at 0.019. A body is now renamed only where it places the
    same atoms, a torsion where it turns the same atoms about the same bond.
  - *Still by place, outside a series*: `Refinement.cherry_pick`, `Refinement.merge`, the
    history's `diff` and the GUI's ticks after a method switch. `NumberingMoves.renumber`
    reads atoms and phases but no body.
  - Next: as the 2026-12-24 entry says, and `NumberingMoves` carrying `body_moves`, which
    closes those four.

- **2026-12-24** — A body now has a turn only on the patterns whose own fit measured
  its orientation (PR #2486). A phase that appears part-way through a series no longer
  gives its body the start model's error as a turn, and a series that never refines
  the rotation reports no turn where it reported 0. A forward/backward check no longer
  hides a false minimum behind the declared occupancies.
  - *The reference* is the chain's first accepted pattern that measured the
    orientation: the first with a rotation covariance, or, where the last stage
    held the rotation on every pattern, the first with a stage that refined it.
    With the body's phase absent on pattern 0 and the start model 5° off, a body
    that never turns read 5.0° on every later pattern, and now reads 0.047(71)°.
  - *No turn is not 0* (design rule 4). A Pawley, Le Bail or scale-only series
    read a turn of 0 with no esd. The body stood at its declared orientation and
    nothing measured it. Such a row now has no turn and no reference, and
    `direction_gaps` has no orientation row for it.
  - *The atoms an element swaps* are compared on the values each chain's fitted
    model holds. With an occupancy of 0.3 set by a `prepare` hook, a backward chain
    half a turn away at 7 times the Rwp read 4.2° apart on the declared values. A
    body whose atoms, species or template a hook changed is compared by the
    symmetry of the body the chains fitted.
  - *Known limit.* An occupancy or Biso refined in an earlier stage and then held
    agrees between the chains only to the convergence (5.5e-8 and 2.0e-6 on
    acceptance (b)'s ramp), so the element is refused and a true agreement reads
    180°. Freed in the last stage too, the same ramp reads at most 0.004°. The esds page
    says so. A tolerance there would be a new number, so none was added.
  - *Known limit.* A stage that frees the rotation with the phase's scale fixed fits
    an absent phase's body to noise. With the rotation then held, that pattern still
    has a turn, without an esd, and can be the reference. The esds page says so.
  - *Left.* The turn takes no element of the point group, so a chain that jumps to
    an equivalent orientation part-way reads 180° for a small turn. The series page
    says how to read one.
  - Next: the maintainer rules the three calls of the 2026-12-22 entry, and whether a
    turn nothing measured is `None`, at the review of PR #2486; then close.

- **2026-12-22** — A series with a rigid body now says where the body points on
  every pattern, how far it has turned since the first pattern and how sure that
  turn is, and the forward/backward check compares orientations the way the
  molecule's own symmetry says it should: a ring the two chains found with its
  atoms relabelled reads no gap, and a chain stuck in a false minimum still reads
  tens of degrees. The turn's esd was checked against the scatter of 200 noisy
  repeats. Callers that iterated `fitted_structures` as a list must now iterate
  its values: it is keyed by pattern index.
  - *Done.* `SeriesEntry.bodies` (`BodyOrientation`: the quaternion, sign
    continuous against the previous accepted pattern in series order; the
    reference, the chain's first accepted pattern; the turn |Log(R·R_refᵀ)| in
    degrees, the angle between the lines for a linear body; its esd
    √(uᵀΣu + uᵀΣ_ref u); the 3 × 3 rotation covariance, E·Σ_k·Eᵀ of the last
    stage's re-charted block; `TorsionAngle` rows, continuous across ±180°).
    `SeriesEntry.body`, `SeriesResult.body_names`, `.body_trajectory`.
    `direction_gaps` rows `….orientation` (smallest angle over the body's proper
    point group, `DirectionGap.element`) and `….torsions.t.angle` (modulo 360°);
    a body atom the element relabels is compared against its image
    (`DirectionGap.backward_path`). `crystallography.bodies.body_rotations` and
    `body_line`; the element match reuses `RIGID_BODY_INVARIANCE_TOL`, so no new
    number. `fitted_structures`/`fitted_instruments` are dicts keyed by
    `SeriesEntry.index`, and the backward chain's models are published.
  - *The three questions, as built.* (1) A typed record, the
    `SeriesEntry.magnetic` shape: rows in `parameters` would reach `steps` and
    `direction_gaps` with no code, but a difference of quaternion components is
    not an angle (the w = 0 ramp: 1.999 between stored quaternions, 357° between
    rotation vectors, for a 3° turn). (2) The last stage's rotation block, which
    the commit re-charts to the tangent at the committed orientation; its
    diagonal is the `rotation.k` rows' esd² to 1e-12, and the body atoms' rows
    are derived from it, rank-deficient and lose the correlations. (3) Keyed by
    pattern index: a list let `zip(fitted_structures, temperatures)` pair the
    wrong pattern after a failure, silently (rule 5, a convention found wrong).
  - *Measured* (`.venv-test` shared venv `[dev]`, darwin/arm64, at `64bfbcade`).
    (a) 3° ramp: turns 2.9597(327)° and 5.9628(343)°, 1.2 and 1.1 esd from the
    planted; across w = 0 (base 178.5°) the stored quaternions dot −0.9997, the
    record +0.9997. Esd: N = 200 noise realisations, scatter over the esd before
    the Bérar-Lelann factor 0.976 and 1.024 (95 % band ±0.098); over the reported
    esd 0.737 and 0.771, the factor every rietx esd carries (1.32-1.41 on these
    fits). A fresh single fit of pattern 2 gives the chain's turn esd to 1e-3.
    (b) C₆Br spun 180° about its C–Br line in 13 steps: the chains differ by the
    half turn on every pattern, the row names it and reads ≤ 0.026 esd, and the
    relabelled atom rows ≤ 0.027 esd. `FLAT_DIRECTION` did not fire, against
    this file's "expected" line: no point of this passage makes a turn direction
    flat. (c) s = 15°, origin as declared: backward false minima at Rwp 0.748 and
    0.773 read 69.0° (8 esd) and 44.1° (14 esd), the atom rows > 5 esd. With the
    origin 0.008 off (the 2026-12-02 protocol) the backward cold fit of pattern 2
    now raises `RIGID_BODY_IMAGE_OVERLAP` and is a recorded failure.
  - *Held data.* Ni(NCS)₂ D1B 3 kbar (nott.7336, public), the ten scans above
    T_N (60.4-64.8 K), NCS⁻ as a body on the C2/m mirror (one turn direction):
    turns 0.07-1.25° at esds 0.85-0.95°, all within 1.4 esd of none; the record
    continuous (neighbour dot ≥ 0.99996); the chains agree to ≤ 0.003 esd.
  - *Gotchas.* An element is found only where the template meets
    `RIGID_BODY_INVARIANCE_TOL`; a template typed to four decimals in a large
    cell can miss it and then reads its relabelling as a gap, never the reverse.
    A Z-matrix body gets the identity alone. The orientation row's `forward`
    and `backward` are each chain's turn, so its `gap` is not their difference.
  - Next: the maintainer rules the three calls at review; then close. A
    `steps` row for the orientation (the geodesic between neighbours) was not
    asked for and is not built.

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
