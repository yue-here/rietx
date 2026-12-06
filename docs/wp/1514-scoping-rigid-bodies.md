# WP-1514 — Scoping rigid bodies: the milestone that makes the parameter map nonlinear

Milestone: unscheduled · Status: ✅ 2026-12-06 — closed post hoc: the scoping became the rigid-bodies milestone, WPs 1801-1816, with the seam decided by 1803 (#596)
Track: Data and metadata in, a structure out
Depends on: — (1319 soft, the fragment file; 1515 and 1516 soft, the sibling scopings it is placed against)

## Goal

A queued milestone draft for rigid bodies and Z-matrices (#195): WP files,
a ROADMAP section, and a DESIGN.md entry if a locked decision moves. The
draft answers one question before any other: where the nonlinear map from a
body's parameters to its atoms' coordinates lives, and how coordinate esds
come back out of it. It is sized, ordered, and placed against v1.6, v1.7
and the two sibling scopings (1515, 1516). This WP builds nothing.

## Context

**Unfenced 2026-09-28.** "Z-matrices and rigid bodies (#195)" sat in
ROADMAP § v2+. The grounds for moving it are in DESIGN.md § Locked
decisions, *Structure fence revised*. The same day this WP was re-scoped
from an implementation WP to a scoping one, because the measurement below
put the work at milestone size.

**Why it is milestone-sized** (measured on `c1bd21dd`).

- **It breaks a stated design property.** The parameter table is "an
  affine constraint block **p_phys = C·p_free + d** (sparse C, rebuilt at
  every stage boundary, constant during a least-squares run — a constant
  matmul stays exact under the future autodiff backends)"
  (`src/rietx/params/vector.py:8`). A rotation cannot be written as a
  constant C.
- **Many readers depend on C's fixed structure.** `moving_paths` has 36
  references in 6 files, `column_reach` 14 in 3, `unmeasured_rows` 9 in 7,
  and `rebase_anchored_dofs` 7 in 2. `stderr_physical` computes
  σ² = diag(C·Cov·Cᵀ). `decode` has 52 call sites in 18 files. The traced
  twin (`backend/traced.py`) rebuilds the same map for jax and torch.
- **The one precedent does not transfer.** v1.6's magnetic moment is the
  only non-affine parameterisation in the package (`vector.py:1203`). Its
  DOFs are a modulus and angles. The components are locked entries,
  refreshed at commit, and "a component has no `C` row, so it has no esd".
  That was right for a direction a powder cannot determine. A rigid body's
  atom coordinates carry esds that bond lengths, the geometry propagation
  in `model/geometry.py`, and the CIF all need.
- **The work reaches past the core.** Restraint partials
  (`model/restraints.py`, whose second consumer is the geometry esds), the
  analytic Jacobian's declared reach (`_column_extras`), the cross-backend
  rows, riding hydrogens, the CIF writer, the GUI's structure table and 3D
  viewer, history serialization, `help.py` and manual Part 2.
- **For scale:** v1.6, the magnetic structure, is 7 WPs over one non-affine
  parameterisation.

**What the source run needed.** `solution case 1` (private corpus map § 5;
WP-1510 has the source) has two metal sites and two rigid aromatic ligands
in the asymmetric unit.
- At about 2.4 effective observations per parameter, free atoms let the
  rings buckle to chase intensity.
- The agent built an 18-DOF body outside rietx: per ligand an anchor atom,
  an axis and a twist, as a Rodrigues rotation of an ideal template. It
  pushed coordinates in through `set_values`.
- The Rietveld handoff held ring shape with `BondRestraint` on the 1-2, 1-3
  and 1-4 distances at `restraint_weight_scale=100`.
- Two disorder copies of each ligand were tethered by a penalty in a raw
  scipy loop, because rietx's restraints (`Bond`, `Angle` and `Value`,
  `schemas/structure.py:623-676`) are all equalities.
- Hydrogens were placed by hand for the CIFs.

**Rigid bodies are useful without a solver.** Any molecular crystal or MOF
refinement wants them. So the first rung stands alone, and 1515's milestone
builds on it.

## What the scoping decides

1. **Where the map lives.** (a) A C that depends on θ, rebuilt from the
   body map's local Jacobian at each evaluation. Every reader of C is kept,
   and "constant during a run" is broken. (b) A nonlinear stage in the
   forward model after C, as the moment does, with coordinate esds
   propagated through the body map's own Jacobian. (c) Whatever the prior
   art does that neither of these is. Measure each against the readers
   above.
2. **The parameterisation.** Quaternion or Euler angles, the body's origin,
   torsions as a Z-matrix or as named rotatable bonds, and a body sitting on
   a special position.
3. **The restraints the milestone needs.** A tether (a maximum distance,
   so an inequality), and planarity for a ring that is not rigid.
4. **Hydrogens** riding on a body, written to the CIF.
5. **Where a fragment comes from.** An ideal template, a CIF fragment, or
   WP-1319's molecular XYZ. SMILES comes later, behind an optional
   dependency.
6. **The public acceptance corpus.** Molecular and MOF structures with
   public powder data and published models.
7. **Placement.** Before, beside or after v1.7, and its relation to 1515's
   milestone.

## Non-goals

- Building any of it. A throwaway spike to measure (1) is allowed, and
  nothing from it merges.
- Global search (1515).

## Tasks

- [x] Prior art with licences: the 2026-09-30 review of #561 and WP-1803's
      record (TOPAS, FullProf and GSAS-II each compute body atoms exactly).
- [x] Measure the placements in (1) against the readers of C: WP-1803's spike,
      decided as the typed `derived` block (#596).
- [x] The public acceptance corpus, with provenance for
      `tests/data/README.md`: acridine form IX (WP-1806) and diacetylene at 5 K
      (WP-1807).
- [x] The smallest first rung that is useful alone: rotation mathematics and
      the fragment type (WP-1801, WP-1802).
- [x] The milestone draft: WPs 1801-1816 in the 18xx block, ROADMAP
      § rigid-bodies and its table row, and DESIGN.md § Parameter system.
- [x] The maintainer's decision recorded here (the 2026-12-06 entry).

## Acceptance

The draft's WP files exist and are self-contained, ROADMAP carries the
queued section, and the index is regenerated. The maintainer's decision on
where the map lives is recorded in this file.

```sh
python3 .claude/hooks/wp_index.py
.venv/bin/python -m pytest tests/test_docs_consistency.py -n auto --dist loadgroup
```

## References

- Coelho, A. A. (2000). *J. Appl. Cryst.* 33, 899–908. Rigid bodies and
  Z-matrices in whole-profile simulated annealing (TOPAS; papers only).
- Coelho, A. A. (2018). *J. Appl. Cryst.* 51, 210–218. TOPAS's
  computer-algebra layer, cited in the `ExtraComponent` contract. Verify the
  pages before quoting them.
- Favre-Nicolin, V. & Černý, R. (2002). *J. Appl. Cryst.* 35, 734–743. FOX
  (GPL-2; concepts only).
- Toby, B. H. & Von Dreele, R. B. (2013). *J. Appl. Cryst.* 46, 544–549.
  GSAS-II (BSD-style; verify its LICENSE before reading code).
- David, W. I. F. et al. (2006). *J. Appl. Cryst.* 39, 910–915. DASH
  (MIT, per the 2026-09-30 review).

## Handover log

- **2026-12-06** — Closed post hoc. The scoping this file asked for happened in
  other files. The rigid-bodies milestone is queued with sixteen WPs, 1801 to
  1816, and eleven of them have shipped. Nothing here asks for work that those
  WPs do not already carry.
  *Where each question went:* (1) the map, WP-1803 and the typed `derived`
  block in DESIGN.md § Parameter system (#596); (2) the parameterisation,
  WP-1801, 1805, 1807, 1808 and 1814; (3) the tether and planarity, WP-1809;
  (4) riding hydrogens, WP-1810; (5) where a fragment comes from, WP-1802 and
  1813; (6) the corpus, WP-1806 (acridine form IX) and WP-1807 (diacetylene
  at 5 K); (7) the placement, ROADMAP § rigid-bodies. The maintainer decided on
  2026-09-30 that R0 and R1 start at once as 1801 and 1802, that 1803
  settles question 1 by measurement, and that v1.6 ships whole first. That
  day's adversarial review is on issue #561.
  *The consumed `### Inherited`:* the #561 scoping proposal is the milestone
  itself. The 2026-10-03 note from WP-1433, that four TOPAS archive files stop
  on a rigid body, now rides on the ROADMAP § v2+ fence line for the TOPAS
  rigid import, which #759 fenced on 2026-10-16.
  *Corrected:* the References' DASH and FOX licences, as the 2026-09-30 review
  found them.
  PR #2054 (the 2026-12-06 planning cleanup).
  Next: none here. Rigid-body work continues in 1811-1814 and 1816.

- **2026-09-28** — created as an implementation WP and re-scoped the same
  day into this scoping WP, after the measurement in Context put it at
  milestone size. Nothing started.
