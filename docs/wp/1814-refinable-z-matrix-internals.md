# WP-1814 — refinable internal geometry: Z-matrix lengths, angles and dihedrals

Milestone: rigid-bodies · Status: 🔄 2026-11-09 — the placement's exact tangent built; design adjudicated (four chunks); chunk C1, the restraint refusal on bodies with no Z-matrix, is on branch `wp1814/c1-restrain-or-refine`; the table, block and refusals wait on #1388
Depends on: 1815 (the derived-geometry table its esds are reported through); 1805
Priority: P3 2026-10-16 — TOPAS users expect it, and a refined bond with its esd is what a paper reports; nothing is wrong without it

## Goal

A rigid body built from a Z-matrix can refine its bond lengths, bond
angles and dihedral angles as ordinary parameters, each with an esd.

## Context

Issue #759 (mustachefeeling, 2026-10-06), section 1, chunk "1814" in its
provisional numbering, kept here. A Z-matrix places each atom of a molecule
from three earlier ones by a bond length r, a bond angle θ and a dihedral
φ. TOPAS refines them (Coelho, *TOPAS-Academic V6 Technical Reference*,
2015, § 10.22.1).

Checked at `138d55dc`: `from_zmatrix` (`crystallography/fragments.py:252`)
takes constant lengths, angles and dihedrals.

The proposal (#759 § 1), taken as the plan on 2026-10-16:

- `RigidBody.zmatrix: list[ZLine]`, each line's `r`, `angle` and `dihedral`
  a `Parameter`; a `PointLine` for a Cartesian template point.
- The map x_i = o + M(cell)⁻¹·Exp(δω)·R₀·(T_i(ζ) − c₀), with **c₀ a constant
  body-frame point frozen at declaration**. Recomputing the centroid as a
  length changes would turn a bond stretch into a shift of every atom.
- ∂x/∂ζ by forward-mode tangent propagation through the placement
  recursion. The reporter checked it against central differences to 8e-11
  on a synthetic triclinic fragment.
- A Z-matrix dihedral is not WP-1808's named-bond torsion. The subtree rule
  is wrong for it in general (line 3's angle off by 0.065 Å per degree on
  the reporter's fragment). A body declaring both on one bond compares the
  two reaches and refuses on a difference.
- Restrained or refined, never both by accident: a restraint on a fixed
  template quantity is refused at compile; on a refined `r` it is that
  parameter's prior.

### Inherited

- **From [1813](1813-fragment-io.md) (2026-11-16): `fragments.to_zmatrix` writes a
  fragment as Z-matrix lines, and its default reference choice is not a torsion
  chain.** Without `refs=`, b is the nearest earlier atom among those declared bonded
  (else the nearest), and c, d are the earlier pair that makes B, C, D furthest from
  collinear, so a dihedral need not be a torsion about a bond and, with no bonds
  declared, r need not be a bond length. Geometry round-trips either way. Once these
  internals are refined parameters the choice decides *which* r, angle and torsion a
  paper's esd is about: decide whether this WP consumes the caller's `refs=` only, or
  asks 1813's chooser to keep bonded chains (c bonded to b, d to c) above a stated
  conditioning floor (the generality judge's reading, quoted in 1813's handover entry).
- **From [1813](1813-fragment-io.md) (2026-11-16, the PR #1610 review): an atom
  written at 0° or 180° takes its d by distance, not by conditioning.** Its dihedral
  is inert, so `to_zmatrix` takes the earlier atom nearest C as d, and that atom can
  lie on the same line (the terminal H of propyne, written after its carbons, gets
  the methyl carbon). `zmatrix_points` then gives the line's angle a zero tangent
  column, so once the internals refine, that angle can never leave 180°. The
  geometry is unaffected today. Decide whether the chooser should take d by the
  best-sine rule there too, or this WP should refuse a refinable angle over a
  collinear triple.
- **From [2330](2330-a-torsion-that-splits-a-riding-hydrogen-is-refused.md)
  (2026-12-04, issue #1986): a torsion that parts a riding H from its parent is
  refused in `RigidBody._consistent`.** It reads each parent from
  `crystallography.riding.riding_parents`, so a Z-matrix body's torsions meet
  the check once `riding_parents` answers a Z-matrix body by the H line's `b`
  (PR #1665 does). Add a Z-matrix case to WP-2330's test pair: a torsion moving
  the parent line's atom and not the riding H is refused, and with the H in
  `moves` it keeps the H line's `r` after a 120° turn.

## Non-goals

- Named-bond torsions (WP-1808, shipped).
- TLS and the TOPAS rigid import (fenced 2026-10-16).

## Tasks

- [ ] `ZLine`/`PointLine` on `RigidBody`, the frozen c₀, and the dot-paths.
- [ ] The tangent-propagation Jacobian; the six placement partials checked against complex step.
- [ ] The restrain-or-refine refusals and the torsion-reach refusal.
- [ ] Tests: placement partials vs complex step < 1e-12; the map's Jacobian vs FD < 1e-9; a freed C–C on acridine IX (COD 2242872) within its published esd
- [ ] Skill: the routing row for refining a Z-matrix body

## Acceptance

```sh
.venv/bin/python -m pytest tests/ -k "zmatrix or rigid_bod" -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Coelho (2015), *TOPAS-Academic V6 Technical Reference*, § 10.22 (papers-only fence).
- Von Dreele (2019), *Powder Diffr.* 34, S32.
- Issue #759.

## Handover log

- **2026-11-24** — repair, by a ghostshift runner, PR #1817. The session-start hook
  flagged this WP because a `WP-1814:` commit of 2026-11-13 was newer than the last entry
  (2026-11-09). The entry below reconstructs it from `git log` and the two merged PRs. No
  task is ticked, because each merge did half of a task. The Status line was left as it
  was. Its words "chunk C1 … is on branch `wp1814/c1-restrain-or-refine`" are stale:
  C1 merged on 2026-11-17. Mike's PR #1665 (C2b, Z-matrix bodies refine their internals)
  is open and in flight, so it is not recorded here. *Next*: #1665's review under
  `/pr-review`.

- **2026-11-13** (reconstructed post hoc) — Both 2026-11-09 chunks are on `main`. The
  placement and its exact tangent merged as PR #1509 on 2026-11-12. Chunk C1 merged as PR
  #1510 on 2026-11-17, carrying commit `1269d900` of 2026-11-13. That commit applies Yue's
  ruling of 2026-11-13 on #1510's two questions. (b): warn and keep the row, so
  `RESTRAINT_ON_FIXED_BODY_GEOMETRY` became a `level="warning"` diagnostic on
  `CompiledRestraints.findings`, carried to `result.diagnostics`, with no
  `RestraintRefused` raise. (a): the structural reading. The commit also updates the audit
  row (tier 1, ambiguity 3, response warning), the skill's diagnostics row in all three
  copies, `help.py` and the suggestion, which gains a fourth way out: keep the row. It
  rewrote the 2026-11-09 C1 entry below in place to say so, and added no dated entry,
  which is what the hook flagged. The commits do not record #1510's merge gate.

### 2026-11-09 — the placement and its exact tangent

A Z-matrix can now be differentiated exactly: `fragments.zmatrix_points`
places every line, dummies included, and returns ∂(positions)/∂(internals)
in closed form, per Å and per degree, so a later chunk can hand those
columns to the rigid-body block without a finite difference anywhere.
`from_zmatrix` places through it with its signature and results unchanged.
Nothing refines yet: no schema, table, block or reader change.

- *Done*: `zmatrix_points(refs, values, *, tangents=False, names=None)`, the
  six placement partials in closed form (`_place_partials`) chained forward
  line by line into an (m, n, 3) tangent in the twist tangents' layout
  (columns line by line, r, angle, dihedral); `zmatrix_reach(refs)`, the
  lines each line's internals can move, read off the references (a covering
  pattern). Task 2's placement half; its block half (seeding the columns
  into `body_tangents` after the twists) is the table chunk's.
- *Measured* (`tests/test_fragments.py`, numpy, arm64 macOS, a dev
  venv): the six partials against complex step, worst 3.6e-15 on
  100 draws; the whole-template tangent against complex step, worst
  7.8e-16, 4.7e-16 and 1.9e-15 of max|J| on a branched 8-atom fragment, a
  dummy with two 180° lines and acridine (COD 2242872, 23 atoms, 63
  internals), each at the anchor and 50 random states; the tangent takes
  about 2 ms on acridine. Old against new `from_zmatrix`: bit-identical
  positions on 241 random Z-matrices and identical refusal text on 62.
- *Gotcha*: at an angle of exactly 0° or 180° the position ignores the
  dihedral, but the angle's column is the one-sided derivative into
  [0, 180], which needs an open reference triple; over a collinear one no
  other angle is admissible and the column is zero. A free angle that
  reaches 180° in a fit therefore keeps a nonzero column when its triple
  is open, and has none over a collinear one.
- *Next*: the table chunk (schema, paths, block, write-back, every
  stage-start refusal), after #1388 merges; the restraint refusal on bodies
  with no Z-matrix is its own chunk.

- **2026-11-09** — A restraint can no longer sit on geometry a rigid body
  holds fixed without anyone noticing. A bond, angle, torsion or planarity
  restraint whose atoms all lie in one copy of one body, where no declared
  torsion turns some of those atoms and not the others, used to compile into a
  constant row that restrained nothing; the compile now warns with
  `RESTRAINT_ON_FIXED_BODY_GEOMETRY` (first built as a refusal, ruled a warning, see below), naming the restraint, its atoms and the
  body. This is the first half of the third task (chunk C1 of the adjudicated
  design); the half for Z-matrix bodies and the torsion-reach refusal come
  with the Z-matrix itself.
  *Done*: the set rule in `model.restraints._fixed_body_findings`,
  called from `resolve_phase_restraints` per restraint after its images are
  frozen, returned as a warning `Diagnostic` on `CompiledRestraints.findings`
  and carried to `result.diagnostics` (built first as a `RestraintRefused`
  error, changed on the ruling below); `help.py` entry; `_audit` rows for the
  code (tier 1, ambiguity 3, response warning), its suggestion and
  `_SAME_IMAGE_TOL`.
  The rule reads the declared torsions, never `vary`: read off `vary` it
  would report every restraint in a stage that holds the internals. One
  copy means one frozen image (R, t + n) shared by every entry. Tether and
  anti-bump rows are not checked. *Measured*: over all 546 bonds, angles and
  torsions of a generic seven-atom body with a chained torsion, the rule
  reports the 45 that stay put (within 1e-13, Å or degrees) when every
  torsion twists and the pose and cell move, and no other; the other 501
  moved by at least 0.021.
  `tests/test_restraint_body_refusal.py`, 18 tests; with the rule removed
  10 fail, and with the torsion test loosened to "turns any of them" 2 fail.
  *Ruled by Yue 2026-11-13*: warn, keep the row. The refusal became
  `level="warning"` (audit row tier 1, ambiguity 3, response `warning`), the
  row stays in the fit and the finding reaches `result.diagnostics`; the one
  dissenter, a refiner keeping a restraint set across a with-body and a
  without-body comparison, is why. The scope is the structural reading (the
  declared torsions decide, on bodies with no Z-matrix, none on a Z-matrix
  body), settled on the held-parameter precedent: rietx accepts a constant row
  of a held parameter everywhere else. *Next*: chunk C2a (placement and tangents), then
  C2b (Z-matrix bodies) after C2a and #1388.

- **2026-10-16** — created, from the 2026-10-16 issue triage (issue #759),
  behind WP-1815 as the maintainer decided. Checked against the tree at
  `138d55dc`: `from_zmatrix` takes constants. No open WP owns it: WP-1808
  names it as a non-goal and is closed. Next: wait for WP-1815.
