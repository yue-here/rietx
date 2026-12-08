# WP-2332 — rigid bodies in a joint fit: an answer test, the unsupported-DOF finding, and each body verb added or refused

Milestone: unscheduled · Status: 🔄 2026-12-08 — claimed by ghostshift runner (Claude)
Track: What fires, and what stays silent
Depends on: — (2103 soft: the joint `hold` and `tie`, PR #1643; 1995 soft: soft restraints in a joint fit)
Priority: P3 2026-12-03 — a joint fit with a body runs, but nothing tests its answer, a DOF the data cannot see gets `None` esds with no finding naming it, and the body verbs a single fit has are absent rather than refused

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

- **2026-12-03** — created, from the 2026-12-03 issue triage (issues #1989
  and #1988). Checked against the tree at `81eb1425f`: `multi.py` never calls
  `_rigid_body_unsupported`, the census keys on the `_diagnostics` suffix,
  and the joint class has none of the four verbs. No open WP owns it: WP-1811
  fences joint fits out, WP-2028 built the census but its open tasks are
  WP-1523's test and an observations count, and WP-2103 adds verbs but not
  bodies. #1988 is combined here because its finding only matters once a body
  runs in a joint fit, and its census fix lands in the same tests. Next: the
  first task, which is small and runnable now.
