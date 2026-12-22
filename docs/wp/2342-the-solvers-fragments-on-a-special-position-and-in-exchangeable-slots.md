# WP-2342 — the solver's fragments: a body on a special position, and which body sits on which site

Milestone: unscheduled · Status: 🔄 2026-12-09 — the survey and the six questions of #2070 and #2071 settled (PR #2120); the code waits on #2108 (WP-1997)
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

**Prior art.** Surveyed 2026-12-09 into `docs/practice.md`, § A rigid body on
a special position during a structure search and § Which content sits on which
site during a search. In short: no powder search program builds the site
constraint from the group. DASH and GSAS-II let the user fix the origin and cut
the rotation to one axis by hand. FOX, EXPO and TOPAS let the body roam and
merge coincident atoms by a dynamic occupancy. The CSP generators PyXtal and
Genarris derive the allowed orientations per Wyckoff position, as rietx
refinement does. Every search program but TOPAS hands free atoms to
refinement. FOX alone exchanges contents (it swaps two scatterers' positions
in 2 % of moves). Outside diffraction, contents are a per-site list, a vacancy
is a content, and a swap conserves the composition exactly.

### Settled 2026-12-09

The issues' six open questions, settled by Claude under the decision funnel
(`docs/rulings.md`). None is delegated to the reporter, since solver decisions
are not among Mike's paths, and no trigger sends one to the maintainer: the
solver is unexported, so no default changes for any user. A blind
`decision-check` agent saw the evidence and options without the picks. It
agreed on four. On two it found a fact the author had missed, so its pick is
taken (funnel step 3) and both picks are recorded.

1. **#2070 Q1, a body the site does not map onto itself: refused at any
   occupancy**, naming the body, the atom and the order of the site's
   stabiliser, with the fixes (orient the body, move the origin, or search a
   subgroup). Settled by Claude under Rule 5 *Convention*: refinement's
   template verb `add_body` refuses such a body whatever its occupancy
   (`crystallography/bodies.py:287-291, 418-428`). Automatic disorder at
   1/|G_s| fails Rule 1's unanimity gate, since a refiner who meant a subgroup
   or another site would dissent; no check at all is #876's doubled count.
   The author's pick was to accept a declared 1/|G_s| occupancy as a
   disordered body with all three turns free, "as refinement does". The
   checker found that premise wrong: the parameter table gives a site body its
   origin stabiliser's turns at every occupancy (`params/vector.py:2297-2306`),
   one on a mirror or a 2-fold, so a disordered body searched with three turns
   could not hand over exactly (call 3). A disordered branch waits for a case,
   and changes refinement's turn rule in the same change when it comes. The
   Zr₆ node of the motivating case is invariant.
2. **#2070 Q2, which classes: the caller names the class per unit**, as a
   `FreeSite` does, and the solver checks the body against it (call 1). It
   generates the starting orientations itself: every discrete alignment of the
   body to the site, so the search can reach each one (one sense of a polar
   body along a 2-fold axis cannot turn into the other). Settled by Claude
   under Rule 5 *Convention* and *Direction*: `units=` is "used as given"
   (`solve/workflow.py:663-665`), and enumerating classes belongs with
   fragments in the space-group race (S9, #677, a non-goal here). Checker
   agreed (lean); it noted the alignments can be generated from one aligned
   orientation and the site stabiliser's normaliser, without detecting the
   body's point group.
3. **#2070 Q3, the hand-over: a candidate's `structure` carries each fragment
   as a `RigidBody`** in refinement's stored form, for general-position
   fragments as well as site-bound ones (today `_candidate_structure` drops
   every body, `solve/workflow.py:489-503`). A site body lists one atom per
   image set, or the table refuses it at full occupancy. A test builds the
   parameter table from the candidate and reproduces the search's coordinates
   to rounding. Settled by Claude under the WP's Goal and Rule 4 *A new
   output* (the next call needs no re-chart); a body inside a `Structure` is
   model, not a companion. The reader-output delegation of 2026-11-22 covers
   the changed result. Checker agreed (clear call).
4. **#2071 Q1, declaration: on the units.** A slot unit lists its candidate
   contents, and the inventory (a whole count per content over the slots) is
   declared with them. A vacancy is a content, as the reporter proposed. The
   inventory is exact and the swap is the only move; transpositions reach
   every arrangement of a fixed inventory. An uncertain composition is a list
   of inventories raced, #2084's form, never a tolerance window, which would
   be a new tier-3 number and needs a Δμ a solve has no source for. The
   issue's one-slot change move is dropped. Settled by Claude under Rule 5
   *Convention* (exact counts; the model on the units, `SolveSpec` holding
   search settings only, `solve/engines.py:8-21`) and *Practice* (every code
   read makes a vacancy a content). Checker agreed (clear call).
5. **#2071 Q2, which slots exchange: any declared slots whose classes share a
   multiplicity**, so a swap keeps every content's count per cell. The
   author's pick was one site class only, the site exchange's rule
   (`solve/moves.py:271-277`). The checker found that a class with no free
   coordinate is one orbit. The motivating case puts linker centres on fixed
   sites such as edge midpoints, so each edge orbit is its own class and the
   one-class rule offers no partner. Equal multiplicity is the physical bound.
   Settled by Claude under Rule 5 *Direction* (the WP's own case needs it) and
   *Practice* (no code read requires a shared orbit).
6. **#2071 Q3, pose across a change of template: the slot keeps its origin and
   orientation.** The caller declares a slot's templates in one frame; each
   template keeps its own torsions, and the slot's slice of u is sized for the
   template with the most. Settled by Claude under Rule 5 *Convention* (the
   site exchange trades the parameters themselves, and it exists because the
   search stalls with every position right and the species permuted,
   `solve/moves.py:41-49`) and *Practice* (FOX and Towhee keep the pose).
   Re-seeding at random would make almost every swap a rejection at low
   temperature. Aligning declared connection points by Kabsch, as MOF assembly
   codes do, can be a declaration-time helper later. Checker agreed (lean).

### Inherited

- **2026-12-08, from the second issue triage of the day: #2084, one slot state
  for the solve, occupancy first and then which content sits on a site.** A
  proposal with no code, by the reporter of #2071, who also commented on #2071
  the same morning (2026-12-08 00:20Z, after this WP was written). Folded here
  because it answers half of #2071's open question 1 and reorders this WP. **The
  proposal.** A slot on a site class holds one of a declared set of contents
  (a species, a vacancy, later a fragment template), each with an occupancy.
  Step 1 makes a free site's occupancy a bounded search variable, with
  optional ties that conserve a species' atoms per cell, and declared
  exclusion groups whose members skip the clash term against each other and
  whose occupancies sum to at most 1. A list of compositions is raced. Step 2
  makes the content a label changed by an inventory-conserving move; today's
  two-atom site exchange is its two-species case, and fragments join after
  #2070. On #2071 the reporter answers the "empty" half of that question's
  Q1: a vacancy is one of the declared contents, never a separate kind of
  slot. Where the set and the composition are declared stays open, as he
  says there. **Checked against the
  tree at `9b9880b64`** (the issue measured `be05e4760`): `workflow.py` builds
  every composition-route atom as a `FreeSite` at occupancy 1.0 and raises
  `SolveRefused` when no placement exists; `{"O": 1}` in P6₃/m has 0
  assignments (run here); `site_classes.py` refuses a non-integer count;
  `FreeSite` and `FragmentUnit` each carry one fixed `occ`; the exchange
  (`SearchSpace.partners`) pairs free sites of one class holding different
  species. **What it changes here.** (1) This WP's non-goal "part-occupied
  slots beyond one state" is what #2084 step 1 proposes to build, so the
  session that starts this WP settles it again with the survey, and the
  occupancy half can land as its own first PR, since it needs no fragment.
  (2) Ranking the raced compositions needs the comparison statistic of #677's
  open question 2, one of the six questions put to the maintainer on
  2026-10-05 and never ruled by him; the reporter's answer from his side is in his
  2026-12-08 comment on #677 (ΔBIC at the winner's N/f² with a tie of 6, the
  convention `SOLVE_TIE_DELTA_BIC` already uses). **Settled by Claude on 2026-12-08** under the maintainer's 2026-11-07 rule that a measured draw is decided by rietx convention (Rule 5 *Convention*): the ranking is ΔBIC at the winner's own N/f² with a tie of 6 (`SOLVE_TIE_DELTA_BIC`, Kass & Raftery 1995's "strong" band). Checked blind by the `decision-check` agent, which agreed (a clear call). The alternatives were N_clump with a tie of 10, or bringing it to him. The tier-3 approval of the constant at its new seat comes with the WP that builds it, so the 2026-10-19 approval for the magnetic solve is not widened. (3) The race needs #2077's fix first (a composition whose
  assignment has no free parameter stops the run), which is folded into
  WP-1997. The issue's options: status quo; (a) occupancy then identity, as
  above; (b) both at once; (c) FOX's merge of close atoms followed by an
  occupancy fit (Favre-Nicolin & Černý 2002), which the reporter's arithmetic
  on its eq. (2) finds biased for a count. Its stated limit stands in any
  option: with the scale free only occupancy ratios are observed, and
  occupancy trades against the B the search holds, so a searched occupancy is
  reported as a seed, never as a refined value (Rule 4's *new output*). Its
  acceptance: a simulated half-occupied site found with its occupancy and the
  true composition ranked first; a fully occupied structure gains no partial
  site; the same structure with the site declared at its true occupancy
  reaches the same χ².

## Non-goals

- Fragments in space-group competition (S9, #677) and the group race's list
  check (#2076, folded into WP-1997).
- Part-occupied slots beyond one state, unless the survey shows them cheap
  (#2071 says the same).

## Tasks

- [x] Practice survey: how DASH, FOX, GALLOP, TOPAS and the literature place
      a rigid body on a special position and exchange fragment identities;
      into `docs/practice.md` (§ A rigid body on a special position during a
      structure search; § Which content sits on which site during a search)
- [x] Settle #2070's three questions under the funnel and record them here
      (§ Settled 2026-12-09, items 1-3)
- [ ] A fragment unit bound to a site class: origin on the class's free
      coordinates, orientation moves composed inside the stabiliser's rotation
      subspace, torsions only where the stabiliser keeps them, orbit frozen from
      the class; the class named by the caller, the starting orientations
      generated over every discrete alignment (§ Settled, item 2); a
      candidate's `structure` carries every fragment, general-position ones
      included, as a `RigidBody` (item 3)
- [ ] #2070's tests: a body on a 2-fold axis and one on a mirror found from
      random starts; the positive arm (the same body on the general position of
      the matching subgroup reaches the same structure); the negative arm (a
      non-invariant body is refused at any occupancy, naming body, atom and
      the stabiliser's order, item 1); `special_position_seed` unchanged for
      free atoms; a candidate's body builds a table that reproduces the
      search's coordinates to rounding
- [x] Settle #2071's three questions under the funnel (§ Settled 2026-12-09,
      items 4-6)
- [ ] Fragment slots: a declared content list per slot (a vacancy is a
      content) and an exact inventory, a swap move under the existing
      tempering rule between slots whose classes share a multiplicity, each
      slot keeping its pose across a swap (§ Settled, items 4-6)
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

- Issues #2070 and #2071; #2084 (the slot state, occupancy first); #1153 (the
  site exchange); #562 (the solver's scope); #677 (the comparison statistic).
- WP-1807 (a body on a special position), WP-1997 (the solver on main).

## Handover log

- **2026-12-09** (ghostshift runner, PR #2120) — The two halves of this WP now
  have a design, and no code yet. How other programs place a rigid body on a
  special position, and how they change which content sits on a site, is in
  `docs/practice.md`. The six open questions of #2070 and #2071 are settled in
  § Settled 2026-12-09, so the session that writes the code has no call left to
  make before it starts. The code waits for #2108 (WP-1997), which rewrites the
  same solver files.
  *Done*: two survey sections in `docs/practice.md`, one agent each, with
  every row marked and the load-bearing citations checked here (FOX's 2 %
  scatterer swap at `Crystal.cpp:1199-1227`; GSAS-II MC/SA's multiplicity
  computed once at `GSASIImath.py:5688-5692, 5890`). Six calls settled, checked
  blind by the `decision-check` agent: it agreed on items 2, 3, 4 and 6, and
  on items 1 and 5 it found a fact the author had missed, so its pick stands
  and both are recorded there. Item 3 is the one call in ten shown to the
  maintainer. Tasks 2 and 5 ticked; tasks 3, 4 and 6 rewritten to the
  settlements.
  *Inherited*: the #2084 entry stays. It is still true, and item 4 takes its
  form for an uncertain composition (a raced list of inventories).
  *Not done*: no code. Every code task touches `solve/moves.py`,
  `solution.py` or `workflow.py`, which #2108 changes, and nothing in the
  settlements is independent of those files. Nothing was built ahead of its
  consumer.
  *Gotchas*: the survey's papers were not in the Zotero library and
  journals.iucr.org refused every fetch. The two sections list the papers to
  ask for (FOX 2002, DASH 2006, GALLOP 2021, Endeavour 1999, Kofke & Glandt
  1988 and others); none would change a settlement, since each settles a
  "recall" or "secondary" row about a program's history, not a behaviour read
  in source. Item 1's refusal leaves a disordered body unsearchable on a site;
  a case for one changes refinement's turn rule in the same change.
  *Measured* (macOS arm64, `.venv` `[dev]`, Python 3.12): a docs-only
  branch, so no suite ran and no number can move. `test_docs_consistency.py`
  62 passed, 1 skipped; ruff clean; CI's Vale steps 0 errors (306 warnings,
  none on this branch's lines, since `docs/practice.md` is outside the
  checked trees). `session_start.py` raises no flag for this WP. Step 6's
  `/code-review` skipped: the branch touches no code.
  Next: once #2108 merges, task 3 (the site-bound fragment unit, with the
  candidate's `RigidBody` hand-over for every fragment), then task 4's tests;
  then task 6 (slots) and task 7's tests. Task 6 can start without task 3 for
  slots on general positions, but the motivating case puts slots on special
  positions.

- **2026-12-08** — created, from the 2026-12-08 issue triage (issues #2070
  and #2071). Checked against the tree at `be05e4760`: `FragmentUnit` is
  general-position only and `check_seed` refuses a special seed; the site
  exchange covers free sites only. No open WP owns it: WP-1997 fences
  fragment moves and mixed occupancy out, and the rigid-bodies WPs refine a
  body rather than search for one. Combined because the two share
  `FragmentUnit` and #2071's special slots need #2070. Next: the survey.
