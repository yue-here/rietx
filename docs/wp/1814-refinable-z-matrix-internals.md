# WP-1814 — refinable internal geometry: Z-matrix lengths, angles and dihedrals

Milestone: rigid-bodies · Status: 🔄 2026-12-07 — Z-matrix bodies refine, with every stage-start refusal (PR #1665, merged 2026-12-06); C1's restraint warning (#1510) is merged and leaves Z bodies alone; acceptance on acridine and the skill row remain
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
  *Answered in the 2026-12-01 handover entries below: the body never calls `to_zmatrix`,
  and refinable references come from the caller's bond tree (decided 2026-12-01).*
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
- [x] The tangent-propagation Jacobian; the six placement partials checked against complex step.
- [x] The restrain-or-refine refusals and the torsion-reach refusal.
- [ ] Tests: placement partials vs complex step < 1e-12; the map's Jacobian vs FD < 1e-9; a freed C–C on acridine IX (COD 2242872) within its published esd
- [ ] Skill: the routing row for refining a Z-matrix body
- [ ] Theory tab: the section for the Z(ζ) − c₀ equation, deferred from the refine chunk to the acceptance chunk (a WP that adds physics adds its equation there)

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

### 2026-12-07 — #1665 merged (C2b)

PR #1665 merged on 2026-12-06 as `84985fe12`, after six review rounds. Z-matrix bodies
now refine their bond lengths, angles and dihedrals on `main`, with every stage-start
refusal. The WP stays 🔄: acceptance on acridine, the skill row, the Theory-tab section and
task 1's `PointLine` remain. This entry was written by a ghostshift runner in the
close-only PR #2061.

*Done in rounds 5 and 6.* The joint fit's `refuse_free_internals(joint=True)` call moved
from `params/multi.py` into `joint.py`, beside `refuse_partial_turns`, with a call-site test.
The GUI dist was rebuilt and matched the committed one byte for byte.

*Open, not blocking.* The `dihedral_paths` row in `_audit.py` says "ruled" where Claude
settled it. The follow-up on `RIGID_BODY_INERT_INTERNAL` at the anchor line and round 1's five follow-ups stand.
Issue #759 stays open while the WP is.

*Next.* The Inherited item from WP-2330 is now unblocked, since `riding_parents` answers a
Z-matrix body by the H line's `b` on `main`: add its Z-matrix case to WP-2330's test pair.
Then the acceptance chunk: the acridine C–C within its published esd, the Theory-tab
section and the skill row.

### 2026-12-03 — review round 3 (Yue on #1665)

*Ruled by Yue, 2026-12-02: the stored form accepted as built.* Each Z-matrix
line names its atom by the atom's label. The fields are `RigidBody.zmatrix` and
`RigidBody.zmatrix_origin`. The refinable paths are
`phases.i.rigid_bodies.b.zmatrix.k.r`, `.angle` and `.dihedral`. Nothing in the
code changes.

Round 3's other items: the stand-in refusal reads **C**'s coefficients (it read
`_reach`'s 0/1 pattern, so a tie of slope 2 or 0.5 passed), with the slope cases
in the test; `SeriesResult.dihedral_paths` moved from `OTHER_RECORD_FIELDS` to a
tier-1 row beside `angle_paths`; the release fragment says schema 0.63 and
1.13.0; the skill-page copies were re-synced after the merge of `main`.
Follow-up, ours: `RIGID_BODY_INERT_INTERNAL` reads the tangent at the anchor, so
a direction dummy's `r` is refused at stage start (Yue's answer to question 1).

### 2026-12-01 — main merged; the two inherited entries answered

`origin/main` (08a259d3, with 1813's #1610) is merged. The one conflict was
`src/rietx/crystallography/fragments.py`, two constant blocks after
`COLLINEAR_TOL`: both stay (1813's `_DUMMY_ADVICE`, this WP's `ZMATRIX_R_FLOOR`
and `ZMATRIX_ANGLE_EDGE`). The answers to the two `### Inherited` entries, from
the code as it stands:

- *`refs=` in `to_zmatrix`*: **no, this WP never calls `to_zmatrix`.** Nothing
  in `src/` outside `fragments.py` does (`grep -rn to_zmatrix src`), so a
  caller's `refs=` has no path into a body. A body's references are its
  `ZLine.b`, `.c`, `.d` (`schemas/structure.py:799-828`), and they come from
  one of two places. `add_body(zmatrix=...)` takes them as the caller wrote
  them (`crystallography/bodies.py:299-304`; they are the `refs` of
  `zmatrix_points`, `ZLine.refs()`). `zmatrix_body_from_atoms` chooses them from
  the caller's bond `tree`, not by 1813's chooser: b is the atom's parent in the
  tree (`bodies.py:222`), c is b's parent (`bodies.py:228`), and d is the first
  earlier atom (parent of c, then b's neighbours, then the rest) whose b, c, d
  sine clears `COLLINEAR_TOL` (`bodies.py:235-238`). So a refined dihedral is a
  torsion about a bond whenever the tree and the geometry allow it, which is the
  second option of the inherited entry, kept in the body builder and not in
  `to_zmatrix`. The gap is narrow and is a design choice the code does not
  settle: `to_zmatrix`'s default lines (not a bond chain) are not accepted by
  `add_body` as they stand (it validates `ZLine` records, not 1813's tuples), so
  feeding an exported Z-matrix back as a refinable body is a manual step whose
  esds are about whichever refs the writer chose. Decided in the next entry.
- *An angle at 0° or 180° over a collinear triple*: **refused, never refined.**
  A free angle on a line whose reference triple is collinear raises
  `RIGID_BODY_COLLINEAR_ANGLE` at stage start (`params/vector.py:5016-5022`; the
  lines are found at the anchor by `ZMatrixMap.on_line`,
  `params/bodies.py:206-208`), and a free dihedral on a line at exactly 0° or
  180° raises `RIGID_BODY_INERT_DIHEDRAL` (`params/vector.py:5011-5015`). The
  test is `tests/test_zmatrix_body.py:446`
  (`test_an_inert_dihedral_and_a_pinned_angle_are_refused`: line 4 of `BENT`
  sits over the collinear C3, C0, C1 and both refusals fire). The inherited
  entry's alternative, taking d by the best-sine rule, is what
  `zmatrix_body_from_atoms` already does (`bodies.py:235-238`), so a body built
  from atoms has such a line only when no earlier atom opens the triple. The
  box (`params/vector.py:2131-2138`) is for the other case, an angle strictly
  inside (0, 180) at the anchor, which is kept `ZMATRIX_ANGLE_EDGE` from the
  ends.
- *Decided (Michael, 2026-12-01)*: `add_body` does not take `to_zmatrix`'s
  lines, and 1813's chooser stays as it is. The two choosers do two jobs.
  `to_zmatrix` writes geometry and picks references for conditioning, so its
  round trip is exact; a refinable internal is read as a bond length, bond
  angle or torsion with its esd (this WP's Priority line), so its references
  come from the bond tree the caller declares. Which ring bond the tree leaves
  out decides what a refined internal moves, and no data settles that, so it
  stays the caller's (Rule 1, third kind). `to_zmatrix`'s docstring now names
  the misuse (refining its lines) and points to `zmatrix_body_from_atoms`
  (Rule 4, a new API's likeliest misuse). Not built: a `Fragment` plus a tree
  giving `ZLine`s for `add_body(zmatrix=...)`, for a molecule the phase does
  not hold yet (XYZ, or SMILES once #1617's extra lands). That is the tree
  walk in `zmatrix_body_from_atoms` factored out, and it waits for a case
  that needs it (Rule 5, Direction); this WP's acceptance case, acridine from
  its CIF, has its atoms in the phase.

Checks: see the PR comment of this date.

### 2026-11-18 — a restraint on a Z-matrix body is not reported

C1 (#1510) merged with the maintainer's ruling, a warning that keeps the
row, so this chunk now meets it: `_fixed_body_findings` returns nothing for a
body with a Z-matrix, whose lines' lengths, angles and dihedrals can change
any quantity a restraint over its atoms measures (the design review's M20,
"Z bodies: no structural refusal"). The third task is complete with it.

- *Done*: the guard in `model.restraints._fixed_body_findings`; its
  docstring, the `help.py` entry, the audit row's evidence and the skill's
  diagnostics row say so; one line in the release-note fragment. C1's tests
  renamed from refuse to warn (the maintainer's #1510 round 2, follow-up 2):
  `tests/test_restraint_body_warning.py`, `_warned`,
  `test_the_rule_warns_on_exactly_what_the_body_holds_fixed`.
- *Measured*: a bond (line 1's r) and an angle (line 2's angle) restraint on
  #759's branched fragment as a Z body raise nothing; the same restraints on
  the same template with the Z-matrix dropped warn. With the guard removed
  both cases fail.
- *Next*: unchanged, the acceptance chunk (T7, T8) and the routing row.

### 2026-11-17 — Z-matrix bodies refine

A body built from a Z-matrix now refines its bond lengths, angles and
dihedrals as ordinary parameters with esds, and a stage refuses at its start
every free internal the construction cannot carry.

- *Done*: `ZLine` and `RigidBody.zmatrix`/`zmatrix_origin` (c₀, frozen at
  declaration; `template` is the record Z(ζ) − c₀, checked at construction);
  the paths `phases.i.rigid_bodies.b.zmatrix.k.{r,angle,dihedral}`, absolute
  entries boxed to r ≥ 0 and the angle in [0, 180]; the block reads the
  internals after the twists and seeds `zmatrix_points`' tangent into the
  torsion loop, with a traced twin; an unboxed dihedral wraps at commit; the
  write-back stores the internals, then the template.  Stage-start refusals
  (`ParameterTable.refuse_free_internals`, beside `refuse_partial_turns`):
  `RIGID_BODY_TORSION_REACH`, `RIGID_BODY_INERT_DIHEDRAL`,
  `RIGID_BODY_RIDING_INTERNAL`, `RIGID_BODY_LINEAR_BEND`,
  `RIGID_BODY_NOT_INVARIANT` for a site body, an angle over a collinear
  triple, and an internal that moves only dummies.  Builders:
  `add_body(zmatrix=)` and `zmatrix_body_from_atoms(..., tree=)`.  A riding
  H on a Z body rides on its line's b.  The misfit check's body arm frees the
  internals the model frees.  A series compares the dihedrals modulo 360°
  (`SeriesResult.dihedral_paths`).  Task 2's block half; task 1 lacks
  `PointLine`, which waits on the maintainer (the review asks to defer it).
- *Measured* (`tests/test_zmatrix_body.py`, numpy, arm64 macOS, a dev venv):
  σ of each line's own bond, angle and torsion equals σ of its internal to
  1e-9 relative through the real table; the composed block against central
  differences under 1e-9 at three states (two chained torsions, a turned
  anchor, triclinic), its reach covering every nonzero at 20; a planted
  r 1.51 → 1.56 Å and a dihedral across ±180° recovered on a simulated
  pattern.  An expression tie on an internal is refused by `add_derived`
  (declaration order).
- *Gotcha*: the numpy fit's columns come from `_peak_chain_column`, which
  decodes through the block, so a wrong Z tangent moves the esds and the
  geometry table, not the fit: test the esds, never only a recovery.
- *Next*: the acceptance chunk (T7 simulated acridine, T8 the real-data
  record against WP-1806 Part 2's free-atom control) and the skill's routing
  row; the restraint rule on bodies with no Z-matrix is #1510.

### 2026-11-19 — review round 1 (Yue on #1665)

- *Done*: the box of a refined internal stops short of what `zmatrix_points`
  refuses mid-solve (a length at 0 raises, and an angle at 0° or 180° makes a
  later line's reference triple collinear): `ZMATRIX_R_FLOOR` (1e-6 Å) and
  `ZMATRIX_ANGLE_EDGE` (the angle whose sine is twice `COLLINEAR_TOL`), an
  anchor already past one keeping its own value in the box; `zmatrix_body_from_atoms`
  reads 0° for the dihedral of an exactly linear group instead of 0/0; the
  misfit check's body arm frees a Z body's torsions only where `vary` is set,
  as it does the internals; the two stage-start refusals without a code
  now carry `RIGID_BODY_COLLINEAR_ANGLE` and `RIGID_BODY_INERT_INTERNAL`; the
  theory page's "a distance has no esd" qualified for a Z body.
- *Next*: unchanged, the acceptance chunk (T7, T8), the routing row and the
  Theory-tab section (Tasks).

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
