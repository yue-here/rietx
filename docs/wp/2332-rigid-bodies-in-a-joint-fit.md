# WP-2332 — rigid bodies in a joint fit: an answer test, the unsupported-DOF finding, and each body verb added or refused

Milestone: unscheduled · Status: ✅ 2026-12-08 — a joint fit with a rigid body is tested to an answer, warns on a turn it cannot see, and refuses the body verbs it lacks (PR #2095)
Track: What fires, and what stays silent
Depends on: — (2103 soft: the joint `hold` and `tie`, PR #1643; 1995 soft: soft restraints in a joint fit)

## Goal

A rigid body in `MultiHistogramRefinement` is covered by a test that runs it
to an answer. `RIGID_BODY_UNSUPPORTED` fires on the joint path. Each body verb
a single fit has, `check_rigid_bodies`, `geometry`, `hold` and `tie`, is either
on the joint class or refused there by name.

## Context

From issues #1989 and #1988 (mustachefeeling, 2026-12-03). The reporter
offered to write this file; the triage filed it so the scope can be amended
here.

**Checked against the tree at `81eb1425f`.**

- `refine._rigid_body_unsupported` builds `RIGID_BODY_UNSUPPORTED` (one
  finding per body, `where` naming its DOFs whose column had no gradient). It
  is called only from `Refinement._build_result` (`refine.py`).
  `src/rietx/multi.py` never names it.
- `tests/test_multi_diagnostics.py` places every helper named `_*_diagnostics`
  in `multi.DIAGNOSTIC_SCOPES`, keyed on the name suffix (its line 39), so a
  helper named otherwise is invisible to it. `_rigid_body_unsupported` is the
  case the issue found.
- `MultiHistogramRefinement` has no `check_rigid_bodies`, `geometry`, `hold` or
  `tie` on `main`. PR #1643 (WP-2103) adds `hold`/`unhold` and the tie verbs
  to the joint class, so those two come from there if it merges first.
- `tests/test_rigid_body.py` builds a body in a joint table
  (`test_a_joint_commit_one_histogram_refuses_leaves_every_table_as_it_was`)
  and checks the joint runner refuses a partial turn
  (`test_the_joint_runner_refuses_a_partial_turn_too`). No test runs a body in
  a joint fit to an answer.
- WP-1811 (bodies in a series) lists "Bodies in a joint fit (`multi.py`)" as a
  non-goal. No other open WP takes them.

*Superseded in part, 2026-12-08 (checked at `9b9880b64`).* WP-2305 renamed
`MultiHistogramRefinement` to `JointRefinement`, in `joint.py`, and a
per-pattern path is scoped `pattern.N.`; read `multi.py` above as
`joint.py`. PR #1643 (WP-2103) merged on 2026-12-07, so the joint class has
`hold` and the tie verbs, and `test_the_joint_runner_refuses_a_partial_turn_too`
now runs a held and a tied body to convergence. It checks no answer.

**The census fix.** The issue proposes the census keys on what a helper
returns (a list of `Diagnostic`) rather than on its name, so the next helper
like this one is caught. A return annotation is the cheapest key that does
not depend on naming. The census stays WP-2028's design (task 7 there); this
WP only widens what it finds.

**A refusal's shape.** A verb not on the joint class is an `AttributeError`
today, which tells a user nothing about joint fits. DESIGN-RULES.md Rule 4
(*A new API*): a call the class cannot honour raises before any work, naming
the argument and the fix. So each verb not built here is defined and raises
`NotImplementedError` saying joint fits do not support it yet and what to do
instead (fit the histograms separately, or the single-fit verb on one).

## Non-goals

- Bodies in a series (WP-1811), and turn families across a series (WP-2114).
- The joint fit's other verbs (WP-2103) and its soft restraints (WP-1995),
  beyond reading what they ship.

## Tasks

- [x] `RIGID_BODY_UNSUPPORTED` on the joint path, scoped in
      `DIAGNOSTIC_SCOPES`; the census keys on helpers returning
      `list[Diagnostic]`, and it fails if `_rigid_body_unsupported` is
      unplaced. A positive arm: a joint fit with a body whose turn moves only
      zero-occupancy atoms gets the finding naming the DOF.
- [x] The answer test: a body in a two-histogram joint fit runs to an answer,
      with the body's anchors equal across the histograms' tables, and a
      positive arm that fails when one table's anchor drifts.
- [x] `check_rigid_bodies` and `geometry` on the joint class, or each refused
      by name. Measure what each costs on the answer test before choosing.
      *Both refused (2026-12-08).* Runtime did not decide it: on the answer
      test's body a single fit's `geometry()` took 0.04 s and
      `check_rigid_bodies` 0.8 s. The check's released arm needs soft
      restraints, which a joint fit refuses (WP-1995). `geometry` needs the
      joint covariance carried through one pattern's table, and a joint
      result carries no bonding table at all.
- [x] `hold` and `tie` with bodies: if WP-2103 has merged, a test that holds
      and ties a body DOF in a joint fit; otherwise a refusal by name.
      *WP-2103 merged; tested.*
- [x] Skill: the joint-fit reference row says which body verbs a joint fit
      has, or "none" if every verb is built.
      *No row (2026-12-08).* The skill has no joint-fit reference row, and
      each refusal's own message names the single-pattern route. CLAUDE.md
      § Roadmap (WP-1338) puts guidance in the package's own output before a
      reference row, since no upgrade leaves that stale. The manual's
      `reference/joint.md` § Rigid bodies says which verbs a joint fit has.

## Acceptance

A joint fit with a body reaches an answer under test, the unsupported-DOF
finding fires on it, and each of the four verbs runs or refuses by name.

```sh
.venv/bin/python -m pytest tests/test_rigid_body.py tests/test_multi_diagnostics.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #1989 and #1988. WP-1805 (the body), WP-1811 (bodies in a series),
  WP-2028 (the joint census), WP-2103 (the joint verbs).

## Handover log

- **2026-12-08** — (ghostshift runner) the joint bonding table settled, WP closed. PR #2095.

  *Settled by Claude under Rule 5 Direction, checked blind.* A joint-fit result keeps
  `RefinementResult.geometry` as `None`, as `reference/joint.md` now says, and nothing is
  filed. Rule 5 *Direction*: nothing is built before a case needs it, and no user or issue
  asks for a joint bonding table. The runner's own blind check had already judged it not a
  call to bring now. A second `decision-check` agent, given the evidence and options without
  the pick, agreed and called it clear. The alternative was to file a WP to build it. Reopen
  when a user or an issue asks.

  *Done.* The open question below is answered; the WP closed and its narrative moved to the
  v1.14 record; `main` merged in.

- **2026-12-08** — A joint fit with a rigid body is now tested to an answer,
  and it says when it cannot measure part of a body. Before, a joint fit
  whose body turn moved only empty sites returned no esds for that turn and
  no warning (#1988). Now it warns once, as a single fit does, and names the
  joint fit's own `hold`. The test that places each diagnostic in a joint
  fit found the diagnostic functions by their names, which is how this one
  hid. It now finds them by what they return, and eleven more functions got
  a placement. The single fit's body check and bonding table are refused on
  the joint class with the route to take instead: the check needs
  restraints a joint fit refuses, and the table needs a covariance
  projection nobody has built. Ghostshift runner session, PR #2095.

  *Done.* All five tasks, in five commits. (1) `joint._rigid_body_once`
  asks `refine._rigid_body_unsupported` of every pattern's table, as
  `_occupancy_once` asks the occupancy flag, so a shared DOF is one finding
  named bare and a per-pattern one is named `pattern.h.…` with its turn
  glob scoped the same way. The helper now takes the table's physical esds
  and the class whose `hold` its suggestion names; on a single fit the paths
  it flags are unchanged, since `CELL_RUNAWAY`'s withheld esds are cell
  paths. The census (`test_multi_diagnostics._helpers`) now keys on a
  return annotation naming `Diagnostic`, a body that builds one, or the
  suffix. That found eleven helpers: `_rigid_body_unsupported`,
  `_rigid_body_once`, `_occupancy_once`, `_joint_origin_findings`,
  `_centroid_finding` (SPECIMEN); `_cell_runaway_diagnostic`,
  `_non_finite_diagnostic`, `_joint_fixed_literals` (FIT);
  `_quantify_phases` (PATTERN); `_warm_refit_rejected`,
  `_dedup_high_correlations`, `_lebail_stop_diagnostic` (ABSENT, each with
  its reason). Before writing the key I checked every module-level function
  in `refine.py` and `joint.py` that builds a `Diagnostic`: all are
  annotated. (2)-(4) Tests at the end of `tests/test_rigid_body.py`: C₆Br at
  Cu Kα1 and Mo Kα1, the anchors' agreement with its positive arm (one
  table's `r0` turned by 1e-9 rad), the blind body's joint finding, a
  per-pattern turn's finding called directly on `_rigid_body_once`, hold
  and `tie_equal` on the turn, and the two refusals (three calls). (5) No
  skill row: see the task's note. The manual's `reference/joint.md` gains
  § Rigid bodies and a table row, and its sentence counting "three" absent
  rows, stale before this WP, now names examples instead of a count.

  *Measured* (`.venv` `[dev]`, darwin arm64, machine shared with other
  runners). On current main the blind body in a two-pattern joint fit
  returned `rotation.0`/`.1` esds `None` and no diagnostic at all: #1988
  reproduced. The answer test's fit: 0.0049° from the true orientation
  (bar 0.1°), anchors bit-equal across the two tables, 0.6-1.0 s a fit.
  Held, the orientation is the start's exactly; tied, the turn's three
  components agree to 1e-9 relative. A single fit on the same body:
  `geometry()` 0.04 s, `check_rigid_bodies` 0.8 s.
  Fast selection on `317637b88` (code identical to the handed-over tree):
  17348 passed, 497 skipped, 31 xfailed, 615 s, beside other runners'
  load. Not compared with a main baseline (never run on main); the branch
  adds 30 test ids by construction: six functions (eight ids, one parametrised
  three ways), and 22 from the eleven new `DIAGNOSTIC_SCOPES` keys
  under the two tests parametrised over them. No new skip. The added
  tests cost 4.3 s on this run, the slowest 1.7 s (hold and tie, two
  joint fits); none joins the slow tail. `test_rigid_body.py` and
  `test_multi_diagnostics.py`: 237 passed before the last fix.

  *Settled, checked blind.* The `decision-check` agent, given the evidence
  without the picks, chose the same on all five calls: the census key
  (annotation, builder or suffix, since `list[Diagnostic]` alone misses six
  helpers); both verbs refused rather than built; no skill row; the
  finding once at the top level. It added: document that a joint result's
  `geometry` is `None`, now a line in `reference/joint.md`. It judged the
  open question below not a call to bring now, since nothing asks for a
  joint bonding table; it is kept as a question because it is his trigger
  if ever proposed.

  *Review.* `/code-review high --fix` found four nits and no bug. Fixed:
  `check_rigid_bodies()` with no argument raised a bare `TypeError` before
  its refusal; two joint tests saved no PNGs; the hold test read the origin
  of the last pattern only. The fourth, a per-pattern turn's bare glob in
  the suggestion, was fixed in its own commit with a test.
  *Generality:* no `_audit.py` change and no heuristic added, so the judge
  was not dispatched. *Reader output:* `tests.reader_output` reports
  unchanged; what a joint-fit reader can now receive is the single fit's
  `RIGID_BODY_UNSUPPORTED` text with `JointRefinement.hold`, and the two
  refusal messages where an `AttributeError` was.

  *Gotchas.* `_angle_deg` of two identical quaternions is 1.8e-16, not 0:
  compare the tuples. PR #2083 (WP-2028) edits other rows of
  `DIAGNOSTIC_SCOPES`; the rows here are placed away from its hunks.

  *Pushed forward.* WP-1995's `### Inherited`: `check_rigid_bodies` on the
  joint class waits on soft restraints in a joint fit.

  *Open, for the maintainer* (settled by Claude 2026-12-08, entry above). A joint result
  carries no bonding table
  (`RefinementResult.geometry` is `None` on every joint fit), where a
  single fit's carries one by default. Adding it changes what every joint
  fit hands back, so it is his call, and `JointRefinement.geometry` would
  follow it. No WP holds it.

  Next: the maintainer reviews PR #2095, which closes #1988, and answers
  the open question; on a yes, file a WP for the joint bonding table. Then
  close this WP.
- **2026-12-03** — created, from the 2026-12-03 issue triage (issues #1989
  and #1988). Checked against the tree at `81eb1425f`: `multi.py` never calls
  `_rigid_body_unsupported`, the census keys on the `_diagnostics` suffix,
  and the joint class has none of the four verbs. No open WP owns it: WP-1811
  fences joint fits out, WP-2028 built the census but its open tasks are
  WP-1523's test and an observations count, and WP-2103 adds verbs but not
  bodies. #1988 is combined here because its finding only matters once a body
  runs in a joint fit, and its census fix lands in the same tests. Next: the
  first task, which is small and runnable now.
