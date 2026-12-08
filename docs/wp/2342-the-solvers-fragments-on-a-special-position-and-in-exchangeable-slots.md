# WP-2342 — the solver's fragments: a body on a special position, and which body sits on which site

Milestone: unscheduled · Status: ⬜
Track: Data and metadata in, a structure out
Depends on: 1997 (the solver on main; its engine holds `FragmentUnit`) (1807 soft: the site form a refined body already has)
Priority: P3 2026-12-08 — a workaround covers both halves (search in a subgroup or P1 and lift the answer by hand; search each guessed arrangement as its own run), and the solver is not yet exported

## Goal

The direct-space solver searches a rigid fragment bound to a site class, so a
molecule or cluster on a 2-fold axis, a mirror or a centre is found from random
starts and hands over to `RigidBody` without a re-chart. Then a fragment slot
holds one of a declared list of templates, and two moves search which template
sits on which slot.

## Context

From issues #2070 and #2071 (mustachefeeling, 2026-12-07), both proposals
with open questions and no code. Combined because they share one seam
(`FragmentUnit` in `solve/moves.py`) and #2071's slots on special positions
need #2070 first. #2071 on the general position can land alone, so the
tasks keep the two halves apart.

**Checked against the tree at `be05e4760`.**

- `solve/moves.py`: `FragmentUnit` is "a rigid fragment on the general
  position", and the module docstring says a fragment on a special position
  "is WP-1807's and is not searched here". `SearchSpace.check_seed` refuses a
  seed more special than its class (`SearchRefused`,
  `"special_position_seed"`); every atom's orbit is frozen from its class.
- Refinement has the site form since WP-1807 (✅): the origin takes its site
  basis and the turn the axial-vector invariant subspace of the site
  stabiliser.
- The site exchange (`moves.py` docstring and `SearchSpace.propose`'s
  `exchange`) swaps species between free sites of one class (#1153). No
  equivalent exists for fragments: a `FragmentUnit` carries one template and
  one occupancy.
- WP-1997's non-goals fence "rigid-body fragment moves" and "mixed occupancy
  in the enumeration" out of that WP, so this one owns both.

**The motivating case.** A framework whose nodes sit on special positions
(the Zr₆ node of a UiO-type MOF in most of its candidate groups) can only be
searched today by dropping to a subgroup or P1, which multiplies the units and
DOFs. A mixed-linker framework, where each node-to-node edge carries one of
two linkers, a capping ligand or nothing, can only be searched one guessed
arrangement per run.

**Open questions from the issues**, to settle under the decision funnel when
the work starts (`docs/rulings.md`; none is delegated to the reporter, since
solver decisions are not among Mike's paths):

- #2070 Q1: a body not invariant under the site stabiliser is refused by name,
  as refinement does, or placed as a disordered body at occupancy 1/|G_s|
  (WP-1807's stored form). Q2: which classes a body may occupy, every class or
  only those whose stabiliser the body's point symmetry contains. Q3: the form
  of a site body in `Solution`, so the hand-over to refinement is exact.
- #2071 Q1: where the template list and composition are declared (`SolveSpec`?),
  and whether "empty" is a template or a slot state. Q2: whether slots must
  share a site class. Q3: how a slot keeps its pose across a swap between
  templates of different length.

**Prior art.** DASH, FOX, GALLOP and TOPAS search bodies on special positions
in some form; FOX and GALLOP are GPL (concepts only), TOPAS by paper. Not
surveyed yet; the first task does it, and adds the survey to
`docs/practice.md`.

### Inherited

## Non-goals

- Fragments in space-group competition (S9, #677) and the group race's list
  check (#2076, folded into WP-1997).
- Part-occupied slots beyond one state, unless the survey shows them cheap
  (#2071 says the same).

## Tasks

- [ ] Practice survey: how DASH, FOX, GALLOP, TOPAS and the literature place
      a rigid body on a special position and exchange fragment identities;
      into `docs/practice.md`
- [ ] Settle #2070's three questions under the funnel and record them here
- [ ] A fragment unit bound to a site class: origin on the class's free
      coordinates, orientation moves composed inside the stabiliser's rotation
      subspace, torsions only where the stabiliser keeps them, orbit frozen from
      the class; maps onto `RigidBody` without a re-chart
- [ ] #2070's tests: a body on a 2-fold axis and one on a mirror found from
      random starts; the positive arm (the same body on the general position of
      the matching subgroup reaches the same structure); the negative arm (a
      non-invariant body gets the settled outcome, naming body, atom and the
      stabiliser's order); `special_position_seed` unchanged for free atoms
- [ ] Settle #2071's three questions under the funnel
- [ ] Fragment slots: a declared template list, swap and change moves under
      the existing tempering rule, a declared composition bounding the
      arrangements
- [ ] #2071's tests: a simulated two-linker framework's arrangement recovered
      from random arrangements; identities fixed to the truth reach the same χ²;
      a wrong fixed arrangement ends measurably worse
- [ ] Skill: none while `solve_structure` is unexported; then a row in the
      solver's reference naming the site-bound fragment and the slot

## Acceptance

Both issues' "what would show it works" arms pass as tests.

```sh
.venv/bin/python -m pytest tests/test_solve_engine.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issues #2070 and #2071; #1153 (the site exchange); #562 (the solver's scope).
- WP-1807 (a body on a special position), WP-1997 (the solver on main).

## Handover log

- **2026-12-08** — created, from the 2026-12-08 issue triage (issues #2070
  and #2071). Checked against the tree at `be05e4760`: `FragmentUnit` is
  general-position only and `check_seed` refuses a special seed; the site
  exchange covers free sites only. No open WP owns it: WP-1997 fences
  fragment moves and mixed occupancy out, and the rigid-bodies WPs refine a
  body rather than search for one. Combined because the two share
  `FragmentUnit` and #2071's special slots need #2070. Next: the survey.
