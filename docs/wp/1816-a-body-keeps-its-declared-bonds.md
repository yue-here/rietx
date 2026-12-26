# WP-1816 — a rigid body keeps its declared bonds, and anti-bump checks the pairs a torsion folds

Milestone: rigid-bodies · Status: 🔄 2026-12-24 — bodies on special positions, #2602 and #2603, are PR #2627; the declared-bonds half waits on Mike's view on #1507 and the stored-format approval
Depends on: 2144 (the warning this narrows); 1814 soft (its torsion test, PR #1510, and its Z-matrix reach)
Priority: P3 2026-12-06 — was P2 for #1987, which PR #2059 lands; the declared-bonds half has WP-2144's warning as its workaround

## Goal

A stored `RigidBody` carries the bonds its builder declared, or `None` when
none were declared. With bonds, the anti-bump builder and the stale check
keep a row for each intra-body pair four or more bonds apart that a declared
torsion moves. Without bonds, WP-2144's warning stays the answer.

## Context

**Ruled by Yue 2026-11-13** on issue #1507 ("both": WP-2144 now, this WP
for the direction). The stored `RigidBody` keeps its declared bonds:
an optional field, `None` meaning undeclared, so files written before it
open unchanged. WP-1319's rule is kept: bonds are declared, never perceived
from distances. With bonds, anti-bump restrains intra-body pairs four or more
bonds apart that a torsion moves. Pairs one to three bonds apart are
excluded, not scaled. A floor on a torsion's two ends (the pair three bonds
apart) biases the conformation, and a preference for a conformation belongs
in a torsion prior. Without bonds: WP-2144's warning.

**Counting bonds.** "n bonds apart" is the shortest path along the bond
graph. One bond apart is a bonded pair (force-field "1-2"), two is the ends
of a bond angle ("1-3"), three is the ends of a torsion ("1-4"), four is
"1-5". The ruling restrains four and more and excludes one to three.

**What exists, checked 2026-11-13 at `4c442c0dd`.**

- `crystallography.fragments.Fragment.bonds` (`fragments.py:136`) is
  `tuple[tuple[int, int], ...] | None`: declared, `None` when none were,
  never inferred (module docstring, "Bonds are declared, never perceived").
  `from_zmatrix(lines, bonds=None)` takes them as an argument, because a
  Z-matrix distance reference is not always a bond.
- `crystallography.bodies.add_body` accepts a `Fragment` as its template and
  keeps only its `xyz` (`bodies.py:108-120`). The bonds are dropped there,
  because `schemas.structure.RigidBody` (`structure.py:751`) has no field
  for them. `body_from_atoms` has no bonds argument.
- `model.restraints.anti_bump_restraints(..., exclude_same_body=True)` skips
  every pair inside one copy of a body (identity operation, the shift that
  keeps the image in the same molecule). `stale_anti_bump_pairs` skips the
  same pairs. WP-2144 documented this and added
  `RESTRAINT_BODY_CONTACTS_UNCHECKED`, which fires for any torsion body that
  turned and counts the rows the list holds inside it
  (`model.restraints.body_own_rows`). A hand-written row for one pair does
  not silence it, because the end-of-run search still skips the body's other
  pairs (WP-2144's review).
- The reproduction from #1507 is `tests/test_one_sided_restraints.py`'s
  `_chain_phase`: N1–C2–C3–C4–C5–O6 with torsions about C2–C3 and C4–C5,
  N1···O6 at 4.50 Å at the template and 1.50 Å at twists of −120° and
  −120°, under a 3.0 Å N–O minimum. N1 and O6 are five bonds apart, so the
  ruling gives them a row.

**Which pairs a torsion moves.** PR #1510 (WP-1814 chunk C1, open at
filing) writes `model.restraints._refuse_fixed_body_geometry`. A torsion
changes a set of atoms when it turns some of them, other than its own two
axis atoms, and not the others. For a pair that is the predicate this WP
needs, chained torsions included. Import it once #1510 merges; do not write
a second one. WP-1814's refinable Z-matrix internals (`fragments.zmatrix_reach`,
PR #1509, merged) move pairs too, and join this rule through the reach that
WP builds.

**Coordinate with WP-1814 (Mike's).** Cite it; do not edit its file. Its
Z-matrix bodies already carry their own construction graph, which is not the
bond graph (a dummy point may place a hydrogen). Whether a Z-matrix body's
bonds come from its `bonds=` argument only, as `from_zmatrix` does today, is
a question for Mike on #1507 before the first commit here.

**The same graph serves other work.** A declared bond list is what each of
these needs, and none should build its own:

- #1508: a ring in a Z-matrix body refines tree bonds only, so a free ring
  bond also moves the closing bond. Ring closure is a cycle in the bond graph.
- The torsion moved-set check: a declared `BodyTorsion.moves` can be checked
  against the side of the axis bond the graph puts each atom on (today it is
  declared and never checked, `structure.py:709`).
- #1510 (WP-1814 C1): which restraints a body holds fixed.
- WP-1814: which Z-matrix internals are bonds and which are construction
  references.
- Riding hydrogens (WP-1810): each H's parent is a bonded neighbour.
- The CIF writer's `_geom_bond` loop: today bonds are found by the
  covalent-radius rule (`GeometryTable.bonds`); a declared list can say which
  of those the model holds as bonds.
- GUI bonds: the structure viewer draws bonds by distance; a declared list
  draws the molecule as the user built it (WP-1548's ring perception, PR
  #1554, is a renderer's reading and does not feed the model).
- Rotatable-bond suggestions: a bond not in a ring, between two atoms each
  with another neighbour, is a torsion candidate.

**Practice** (`docs/practice.md` § Which pairs inside a molecule a contact
term checks, surveyed 2026-11-13). Every molecular code that checks contacts
inside a molecule picks the pairs from the bond graph. GROMACS excludes pairs
up to `nrexcl` bonds apart (3 in shipped force fields) and adds the 1-4 pairs
back scaled. CHARMM (`NBXMOD 5`), AMBER (`SCEE` 1.2, `SCNB` 2.0) and OPLS-AA
(0.5) exclude 1-2 and 1-3 and scale 1-4. Rosetta gives weight 0 up to three
bonds apart, 0.2 at four and 1 beyond, so that the torsion term is not
counted twice. Probe (MolProbity) excludes up to three bonds apart, and four
when one end is a hydrogen. MoveIt's Allowed Collision Matrix disables
adjacent links. DASH puts the torsion preference in a prior (Mogul
Distribution Bias); GALLOP's cost has no clash term. FOX selects anti-bump
pairs by scattering-power type with no bond filter seen. TOPAS was not
reached. The ruling's exclusion of one to three bonds apart is Rosetta's and
Probe's; the force fields' 1-4 scaling is declined for the reason the ruling
gives. Marks and sources: that section.

**Tier.** Excluding pairs one to three bonds apart is named practice (tier
2: Rosetta, Probe, GROMACS's `nrexcl` 3), cited above. "A rigid pair keeps
its distance" is physics. The minimum a pair is held to stays the caller's
(#677's rule): this WP chooses which pairs get a row, never a distance.
`exclude_same_body`'s default has no row in `_audit.DEFAULT_SEATS`; when its
meaning changes here, the default gets one (ambiguity: every competent
refiner would exclude bonded and angle pairs, so kind 1 for that half).

**Stored format.** A new optional field on `RigidBody` is a schema change:
`SCHEMA_VERSION` (`schemas/common.py`) moves, and a document without the
field must load as `bonds=None`. The `.rxt` text document and its parser
need the field too (WP-1812 owns the body's textdoc form; check its state
first). A stored-format change goes to Yue before merge (the user's standing
rule), with the field's name.

**A site body is one molecule (#1987, folded 2026-12-03, landed 2026-12-06).**
A body whose origin sits on a special position lists one atom per image under
the origin's site group G_o, and the space group places the rest (WP-1807).
So the body's molecule is its stored atoms plus their images under G_o:
`model.restraints.body_molecules`, read by the anti-bump skip,
`body_own_rows`, the end-of-run stale search, the fixed-geometry check
(`RESTRAINT_ON_FIXED_BODY_GEOMETRY`) and the misfit check's released arm. A
body disordered across its site carries a `disorder_group` (CIF core
`_atom_site_disorder_group`; `RIGID_BODY_IMAGE_OVERLAP` reads the field the
same way): its images are its other orientations, kept out of its contacts
and never restrained to it. Tier: crystallographic definition (the space
group places a site body's other atoms) and the CIF dictionary's meaning of a
disorder group; kind 1, no threshold. The bond-count rule below then counts
bonds across these images.

**A body on a special position, three defects (#2602 and #2603, folded
2026-12-24).** Both reports are Mike's and both reproduced on `main`
`c3626286e`. They sit here because the last task made this WP the owner of the
site body's molecule, and WP-1807 is closed.

1. The rotation count read the listed atoms alone. A site body lists one atom
   per image, so SO₄ on -4 lists S and one O, two points on a line. It was
   refused as a tilted linear body. Half of HNNH on -1 lost its third turn with
   no message.
2. `add_body(centre=True)` projected the template's centroid with the site's
   crystal-frame operations before the orientation was applied. It subtracted
   the wrong part.
3. `site_orbit` never returned on a NaN position, a regression from WP-2349.

The first also deletes the tilt bound and the refusal text the maintainer
accepted on 2026-11-17 (#1386, WP-1807). That question was about a body typed on
its site to within the site tolerance, and such a body still builds. A whole
body maps onto itself, so a linear one lies exactly along its site's axis or
across it, and the bound could no longer be passed. One mistake is no longer
caught: a CO₂ tilted by more than about 23° off a mirror, declared with
`body_from_atoms`, builds as C with four O. From its two listed atoms it cannot be told
from S and one O of an SO₄. A smaller tilt still meets
`RIGID_BODY_IMAGE_OVERLAP`, and `add_body` refuses any.

Tier: 1 and 3 add no number. 2 compares with half of
`RIGID_BODY_INVARIANCE_TOL`, the arithmetic bound on one typed point (tier 1).

### Inherited

- **2026-12-24, from WP-1995's close: two joint-fit leftovers about bodies and
  contacts, neither this WP's acceptance.** No other open WP owns them.
  (1) `JointRefinement.check_rigid_bodies` raises `NotImplementedError`, because the
  check refits each body against a released arm held by restraints
  (`report/body_misfit.py`), and a joint fit refused restraints when WP-2332 wrote it.
  A joint fit takes them now, so the verb can be built. The refusal, its test
  (`test_the_body_verbs_a_joint_fit_lacks_are_refused_by_name`) and
  `reference/joint.md` § Rigid bodies change with it.
  (2) The stale anti-bump search and the body-contact check read pattern 0's copy of
  the structure only. With per-pattern coordinates, a contact that forms in a later
  pattern alone is not reported. Build it when a case reaches it.

- **2026-12-06, from WP-1515's close (first from WP-1809, closed, PR #1287): a
  radii-backed default for the anti-bump minimum, a later convenience and not
  this WP's acceptance.** The maintainer ruled on 2026-11-01 that
  `anti_bump_restraints` keeps the caller-stated minimum as the settled design.
  What stays open is reading Shannon, Pyykkö and Pauling radii
  (`crystallography/radii.py`, landed with #1016) for an r₀, and saying which
  species pairs got no row. It sits here because this WP is the open owner of
  the anti-bump builder. Leave it for its own WP if this one closes first.

## Non-goals

- Perceiving bonds from distances (WP-1319's rule).
- Scaling 1-4 pairs, or any torsion prior (ruled out above; a torsion prior
  is its own WP if wanted).
- Choosing minimum distances for the caller (#677).
- Refinable Z-matrix internals themselves (WP-1814).
- The consumers listed above. Each takes the field when its own WP runs; this
  WP lands the field and the anti-bump rule.

## Tasks

- [ ] Ask Mike on #1507 for his view of the direction (the draft comment is
      in the WP-2144 runner's scratch), and fold his answer in here before
      the first code commit.
- [ ] `RigidBody.bonds: list[tuple[str, str]] | None = None`, by atom label,
      validated (both ends body atoms, no self-bond, no duplicate); schema
      version bump; an old document loads with `None`. `add_body` carries a
      `Fragment`'s bonds; `body_from_atoms` takes `bonds=`.
- [ ] `.rxt` and JSON round-trip of the field, if WP-1812 has not given the
      body a textdoc form yet, then JSON only and a note in WP-1812.
- [ ] The rule: with bonds, `anti_bump_restraints` keeps a row for an
      own-copy pair four or more bonds apart that a declared torsion moves
      (#1510's predicate); `stale_anti_bump_pairs` names such a pair the
      same way; one to three bonds apart stays skipped.
      `RESTRAINT_BODY_CONTACTS_UNCHECKED` then fires only for a body without
      bonds, so WP-2144's warning narrows to it.
- [ ] Tests: the chain fixture (N1–O6 gets a row; C2–C5, three bonds apart,
      does not); a pair no torsion moves keeps the skip; a body with
      `bonds=None` still warns; a positive control that fails with the rule
      reverted.
- [ ] Skill: the `RESTRAINT_BODY_CONTACTS_UNCHECKED` row says the warning
      means the body declared no bonds; `references/` row for declaring them.
- [ ] Manual: the theory chapter's anti-bump paragraph states the bond-count
      rule with its sources.
- [x] A site body is one molecule (#1987, folded 2026-12-03): its stored
      atoms plus their images under the origin's stabiliser, read by the
      anti-bump skip, `body_own_rows`, the stale-pair search and the released
      arm. Tests: the P-1 half chain gets no row on its own bonds, the released
      arm restrains the bonds joining the halves, and a disordered body at
      occupancy 1/|G_s| keeps its other orientations out of its contacts.
- [x] The rotations of a site body are read off its listed atoms with their
      images (#2602, folded 2026-12-24). Test: the table's DOFs span the rigid
      motions that keep the site, derived from the images alone, on 15 site
      symmetries and eight shapes.
- [x] `add_body(centre=True)` puts the template's centroid on the origin, on a
      special position as on a general one (#2603, folded 2026-12-24). A template
      already centred to its typed rounding keeps that rounding, so the bound
      `RIGID_BODY_INVARIANCE_TOL` gives a three-decimal template still holds.
- [x] A position that is not finite is refused at the call (#2603, folded
      2026-12-24), in `site_orbit` and by name in the body builders.
- [ ] A two-atom molecule centred on a site (N₂ on -1) keeps one listed atom, and
      `RigidBody` needs two. `add_body` now says so and names the way on, the atom
      with a `BondRestraint` to its own image. A one-atom body would refine its
      turns and hold the bond exactly. It is a stored-format question, since 1.14
      refuses such a file. Take it when a structure needs it.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_one_sided_restraints.py tests/test_body_torsions.py tests/test_planarity_restraints.py -q
.venv/bin/python -m pytest tests/test_audit_table.py tests/test_silence.py tests/test_help.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #1507 (anti-bump same-body skip), #1508 (ring closure), #677 (the
  caller-stated minimum), #759 (the Z-matrix proposal); PR #1510 (WP-1814
  C1).
- `docs/practice.md` § Which pairs inside a molecule a contact term checks.
- Alford, R. F. et al. (2017), *J. Chem. Theory Comput.* 13, 3031 (Rosetta's
  count-pair crossover).
- Cornell, W. D. et al. (1995), *J. Am. Chem. Soc.* 117, 5179 (AMBER).
- Jorgensen, W. L., Maxwell, D. S. & Tirado-Rives, J. (1996), *J. Am. Chem.
  Soc.* 118, 11225 (OPLS-AA).
- Kabova, E. A. et al. (2017), *J. Appl. Cryst.* 50, 1421 (DASH's Mogul
  Distribution Bias).

## Handover log

- **2026-12-24** — ghostshift runner, PR #2627. A rigid body on a special position now
  refines exactly the turns its site allows. Before, a sulphate ion on a four-fold
  inversion axis was refused, and a planar half molecule on a centre lost one of its
  three turns without a word. `add_body(centre=True)` now puts the molecule's centroid on
  the origin given, where it could sit 2 Å away. A position that is not a number is
  refused at once, where the call never returned. The declared-bonds half of this WP did
  not move and still waits on Mike's view on #1507.

  *Done.* #2602: `params.bodies.whole_body_points` places the listed atoms' images, and
  `RigidBodyBlock` reads whether the body is a line, and its inertia axes, from all of
  them. #2603: `crystallography.bodies._centring_shift`, `_refuse_not_finite`, and
  `symmetry._refuse_no_position` where every non-magnetic reader of a site passes.
  A two-atom molecule centred on a site is still refused, and now with its way on.

  *The tilt refusal accepted on 2026-11-17 is gone* (#1386, WP-1807; the text "tilted
  off its site's axis" and its bound). It can no longer fire. The images of the listed
  atoms under the site's operations map onto one another, so the whole body maps onto
  itself. If the whole body is a line, each operation maps that line onto itself. An
  axis or a mirror normal n does that only to a line along n or across n. So the tilt is
  0° or 90° to rounding, and the bound was never passed. The bodies the ruling was about,
  typed on their site to within the site tolerance, still build. What it caught by the
  way is recorded in § Context: a CO₂ declared 25° off a mirror builds as C with four O.

  *Verified.* The table's own columns were compared with the rigid motions that keep the
  site, derived from the images alone, on 15 site symmetries × eight shapes. Every
  count and span agrees. On `main` the same comparison fails for two atoms off a line on
  -1 (2 turns, should be 3) and is refused for a general arm on 2, m, 2/m, 4, -4, 4/m, 3,
  -3 and -6 (should be 1). Centring: 15 sites, turned frames, exact and three-decimal
  templates. 96 000 random off-centre three-decimal templates on eight site symmetries
  missed their images by at most 0.84 of `RIGID_BODY_INVARIANCE_TOL`; the corner case is
  twice it and is named in the audit row.

  *Swept.* `site_orbit`, `expand_orbit`, `expand_positions`, `site_stabilizer_indices`,
  `site_twin_merge`, `site_constraints` and a table build over an infinite coordinate.
  The package's other `while` loops cannot be held by a NaN. **Left:**
  `MagneticGroup.site_orbit` ends on a NaN and returns one NaN image per operation with no
  error. The magnetic path is Mike's.

  *Measured* (Windows, `.venv` [dev]). Slow rows in: body, symmetry, site, table and
  cross-backend files 1344 passed, 289 skipped, 2 xfailed; geometry, help, skill, audit,
  manual, satellite and bank files 1152 passed, 9 skipped. Fast suite on current `main`
  merged in: 23730 passed, 633 skipped, 44 xfailed, on `1182e64f0`. The 13 added tests (47 cases) cost 2.1 s together, none near the slow tail.
  `tests.reader_output` exit 0. The branch's slow suite was not dispatched: the shift
  allows no extra workflow.

  *Review.* `/code-review high --fix` found one defect in this branch, fixed here. Counting
  the images made Ni(CN)₄ on a 4-fold non-linear, so a bend at C became free although no
  turn chooses its plane. `RIGID_BODY_LINEAR_BEND` now reads the line's own atoms too.
  The helper sits clear of Mike's PR #2235, which merges with this branch without conflict.

  *Settled by Claude, checked blind* (`decision-check`, all five agree after one change).
  (1) The tilt bound is deleted, on the geometry above. Alternative: keep a guard that
  cannot fire. (2) Centring takes the whole centroid off, except a template already
  centred to its typed rounding, which keeps the ruled tolerance as it stands.
  Alternatives: raise the tolerance, or refuse an off-centre template. (3) The NaN refusal
  sits in the one internal function. Alternative: only at the public builders. (4) The
  grid refusal leaves λ and 2θ_max out at 2θ_max = 180° (WP-2328). The checker routes that
  wording to Mike. (5) One atom left after its images: the message and a task. The
  first pick was to leave it; the checker's was taken.

  *Generality* (`generality-review`): all five items **hold**. `_SNAP_REACH` and the
  tilt bound deleted: "The tilt test asked whether two listed atoms lay straight on the
  site. The right question is about the listed atoms plus their symmetry images."
  `RIGID_BODY_INVARIANCE_TOL`, half of it as the already-centred test: tier 1, "derived,
  not chosen". It found the 96 000 figure in no record (now above) and a gap on a site of
  symmetry 3 (now in the row). `SITE_TOL`: bookkeeping. `MAX_HKL_GRID_POINTS`: tier 3 and
  its approval stand; the deleted "no dataset family" line is back. The along-or-across
  choice for a linear body: "separates two exact cases and is not a threshold".
  `INERTIA_RANK_TOL`'s row gained the clause it asked for.

  *Next.* Unchanged: Mike's view on #1507 decides the declared-bonds half, then the stored
  field's name goes to Yue. The one-atom body waits for a structure that needs it.

- **2026-12-07** — PR #2059 merged (a ghostshift runner, close-only PR #2065). The
  entry below is now on `main` as written: a rigid body whose origin sits on a special
  position is read as one molecule. Nothing else in the WP moved.
  *Done.* Merged on 2026-12-07 as `deeeaac4b`, with the 2026-12-06 session's six commits.
  Status line dated. *Next.* Unchanged: the declared-bonds half waits on Mike's view on
  #1507 and the stored-format approval.

- **2026-12-06** — ghostshift runner, PR #2059. A rigid body whose origin
  sits on a special position is now one molecule everywhere the package asks.
  Its stored half and the half the space group places are no longer read as
  two neighbouring molecules. On #1987's case, half a chain about a P-1
  centre, the anti-bump builder stops listing the 1.50 Å bond through the
  centre and its 2.49 Å 1-3 pair under a 3.0 Å minimum, so
  `RESTRAINT_TENSION` no longer blames a contact that is a bond. The misfit
  check's released arm now restrains the bonds joining the halves. A body
  disordered across its site keeps its other orientations out of its
  contacts and restrains nothing to them. The declared-bonds half of this WP
  did not start: its first task asks Mike's view on #1507, which a runner
  cannot post, and #1507 has no comment yet.

  *Done.* `model.restraints.body_molecules` (stored atoms plus their images
  under the origin's site group, measured about the origin snapped onto its
  element) is read by the anti-bump skip, `body_own_rows`, the stale search
  through the builder, and `_fixed_body_findings` through `_one_molecule`
  (torsion-free bodies only; a body with a torsion and a cross-image
  restraint is accepted, as its docstring says errors land). The released
  arm's `_template_geometry` adds bonds with a stored end and angles with a
  stored vertex to the images, deduplicated by the site group's orbit, each
  frozen at its image (`_image_op`); deviations prime an image (C1–C1′). An
  atom in a minus-prefixed disorder group brings no image, and a body whose
  images overlap its stored atoms (`RIGID_BODY_IMAGE_OVERLAP`'s limit)
  brings none, which covers occupancy-only disorder. Help, the
  `RESTRAINT_BODY_CONTACTS_UNCHECKED` message, the skill row, the theory
  page and two audit rows' evidence now say "molecule". `_is_own_copy` and
  `_identity_op` are gone.

  *Measured* (`.venv` [dev], macOS arm64). Half chain on P-1: rows before
  the fix at 1.500, 2.487 and 3.824 Å (×2) besides three neighbour contacts
  at 3.59-3.93 Å; after, the neighbour contacts alone; the stale search
  before named 1.500 and 2.487. Perhydropyrene (COD 1550439): released-arm
  bonds 21 → 23, adding C1–C1′ 1.511 Å and C3–C8′ 1.505 Å; every restraint
  measures its target at the placed geometry to 1e-9. The misfit check on
  it does not fire (released arm GoF 1.05). An origin 5e-5 off its element
  on each axis brought four inside rows back when measured about the raw
  origin; snapped, none. The WP acceptance plus the body and misfit suites:
  337 passed. Fast selection: see the PR.

  *Generality.* The `generality-review` judge, on the first commit: the
  `RESTRAINT_BODY_CONTACTS_UNCHECKED` evidence change **holds**;
  `body_molecules` and the released arm's disorder rule **weak**, for three
  reasons: (1) any `disorder_group` withheld images while the CIF dictionary
  gives that meaning to the minus prefix only, and an occupancy-only
  disordered body got restrained to its other orientation; (2) the images
  were measured about the stored origin, which the table accepts up to
  `SITE_TOL` off its element; (3) the help entry and the message still said
  "one copy", and the fixed-geometry row's evidence was not updated.
  Author: all three fixed in the second commit, each with a test; the
  raw-origin version fails the new origin test. Not done: an
  `exclude_same_body` seat in `_audit.DEFAULT_SEATS`. A seat audits every
  default of `anti_bump_restraints` (`sigma`, `weight`, `margin` too), and
  the Context ties it to the bond-count rule, so it goes with that half.

  *Review* (`/code-review high --fix`): four findings, three fixed in their
  own commit (the `RESTRAINT_ON_FIXED_BODY_GEOMETRY` help and message name
  the molecule when the entries sit at different images; the
  `RIGID_BODY_OVERLAP_FACTOR` row names its second reader; a docstring in
  `refine.py`). Declined: a site body only partly disordered (one atom 0.3 Å
  from its own image, the rest ordered) brings no image at all, so the
  released arm restrains none of its joining bonds, the behaviour before
  this change. A per-atom rule would restrain an occupancy-only disordered
  body to its other orientation, because not every image of such a body
  lies within the overlap limit; the all-or-nothing rule fails safe. The
  review's evidence edit to the `RIGID_BODY_OVERLAP_FACTOR` row came after
  the judge ran and was not judged again. After the fixes the six touched
  files ran 185 passed, and `tests.reader_output` exited 0 (unchanged). The
  full selection did not run: no acceptance suite fits a site body.

  *Fast selection* (`.venv` [dev], macOS arm64, before the skill trim and
  the review fixes): 1 failed, 16960 passed, 497 skipped, 31 xfailed; the
  failure was the skill byte budget (`diagnostics.md` 64 B over), trimmed in
  its own commit, after which `test_skill.py`, `test_skill_cli.py` and
  `test_docs_consistency.py` passed (262 passed, 1 skipped). The nine added
  tests cost 3.48 s locally, 3.30 s of it the one misfit check that runs two
  short fits; it stays in the fast tier beside the file's other fits.

  *Settled by Claude* (grounds in brackets): images of a site body are its
  molecule [crystallographic definition, WP-1807's listing rule]; a
  minus-prefixed group or an overlapping image means other orientations
  [CIF core `_atom_site_disorder_group`; `RIGID_BODY_IMAGE_OVERLAP`'s
  existing limit]; the fixed-geometry check widened to site molecules
  [generalise-the-fix: the fifth reader of "one copy"]; a primed label for an
  image [crystallographic convention]; the bonds half not started [its own
  first task, coordination with Mike].

  Next: decide whether a partly disordered site body should drop only its
  overlapping atoms' images (above); then post the draft comment to Mike on #1507 (the WP-2144 runner's
  scratch holds it), fold his answer into Context, then the `RigidBody.bonds`
  field, which goes to Yue as a stored-format change before merge.

- **2026-11-13** — created by the WP-2144 runner from Yue's ruling of
  2026-11-13 on #1507. No open WP owns the bond list: WP-1814 (Mike's)
  refines Z-matrix internals and leaves the anti-bump skip alone, WP-1812 is
  the GUI, textdoc and manual form of a body, WP-1805 is the body's schema
  and is in flight on other follow-ups, so a fold into any of them would
  split this decision from its rule. The practice survey behind the ruling is
  in `docs/practice.md`; AMBER, OPLS-AA, DASH and the papers behind Probe
  were read only through secondary sources, and TOPAS was not reached. Next:
  Mike's view on #1507, then #1510's merge.
