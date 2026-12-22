# WP-1513 — The contacts a chemist checks by eye

Milestone: unscheduled · Status: ✅ 2026-12-12 — the census shipped (tasks 1, 4); Yue ruled build nothing more (12-11), so tasks 2 and 3 closed unbuilt and task 5 had nothing left to document
Track: Data and metadata in, a structure out
Depends on: —

## Goal

The bond and contact census rietx already computes for a converged Rietveld
fit can be asked of any coordinates, with the periodic images right. A fit
whose structure holds a non-bonded contact shorter than chemistry allows
says so. An agent writing its own search loop has a correct census to call,
and the skill tells it where that census and the evaluate-only path are.

## Context

**Source.** `solution case 1` (private corpus map § 5), described in
WP-1510. The agent solved the structure with its own annealing loop on
`Refinement.predict()` and wrote its own contact code for the chemistry
terms of the cost (a clash penalty and a coordination prior). Two defects in
that code cost the run most:

- **The images were shifted before they were wrapped.** The code applied
  ±1 cell shifts to symmetry images without first bringing each image into
  the cell. Contacts from any atom with a coordinate above 0.5 were
  evaluated a whole cell away and missed. The chemistry terms were blind
  through every annealing and polish stage, while the diffraction terms
  were right. No diagnostic fired. The person found it by opening an
  ordered-configuration CIF and seeing a ring sitting on its own inversion
  image in the next layer.
- **A pure-Python O(N²) contact loop ran about 7 h.** The vectorised
  rewrite finished in about 4 min.

**What exists.** `src/rietx/model/geometry.py`: `geometry_table` (line 421)
fills `RefinementResult.geometry` (`schemas/results.py:1159`) with bonds and
contacts out to `CONTACT_MAX_ANG` = 3.5 Å, using `_neighbours` (line 230),
whose completeness is proved by orbit counting (root CLAUDE.md). Limits:
Rietveld mode only, only on a result, `MAX_ASYM_ATOMS` = 200, and nothing
reads the contacts. No diagnostic code in `src/` names a short contact or a
clash.

*Superseded in part, 2026-11-16 (checked at `bc77a934e`).* The line numbers
moved: `geometry_table` is `model/geometry.py:639`, `_neighbours` `:268`,
the result field `schemas/results.py:2247`. "Only on a result" no longer
holds: `Refinement.geometry()` (WP-1815) answers with no live fit, at the
current model's values with every esd `None`, but it needs a `Refinement`
in Rietveld mode, so a bare `Structure` or a search loop's coordinates
still had no census. `rietx.solve.chemistry` (WP-1997, #562 S3) landed the
solve's own contact search, `contacts()`: a minimum-image search over the
expanded P1 cell, wrapped before shifted, checked pair for pair against
`_neighbours` on WP-1466's 21 phases, with this WP's boundary defect as its
test (`test_an_atom_past_its_inversion_image_clashes`), and the occupancy
rule below as its first cut (`site_clash` skips a pair whose occupancies
sum to at most 1 and names it in the notes). It is not exported and returns
bare index pairs, no labels, no symmetry codes and no bond/contact split, so
task 1 shares `_neighbours` through the geometry table's own assembly rather
than reusing it; task 2 can take its clash radii and occupancy rule. Still
true: nothing outside `solve` reads the contacts, and no diagnostic code
names a short contact or a clash.

**Occupancy is the design problem.** In a split-site model two
half-occupied sites overlap on purpose, and the run's clash was invisible in
the average structure. It showed only in an ordered configuration's CIF. So
the diagnostic must know which atoms coexist. The first cut can skip pairs
whose occupancies sum to at most 1 and say that it did. A configuration-aware
check waits for a representation of configurations. The rigid-body
milestone WP-1514 scopes carries the disorder copies.

**The skill gap beside it.** The agent wrote its own SNIP background,
although `rietx.background.snip` ships (WP-1323's fold carries that half),
and built its loop on `predict()` plus `set_values` on the `…dof.k` paths.
It had to learn that a coordinate DOF is relative (root CLAUDE.md, WP-1432),
so it tracked the current value and pushed deltas. The skill describes
neither pattern.

## Non-goals

- Hydrogen placement, and restraint kinds such as a tether (the milestone
  WP-1514 scopes).
- Figures of contacts. The person's asks (metal···metal contacts drawn, a longer
  bond cutoff, one picture per configuration) belong to WP-1468's controls.
- A configuration-aware clash check (after that milestone).

## Tasks

- [x] A public census over a `Structure` or bare fractional coordinates
      without a fit, sharing `_neighbours`, with its limits stated. A test
      puts an image pair across the cell boundary at a coordinate above 0.5
      (the run's defect class) and asserts the pair is found.
- [x] A diagnostic on Rietveld results for a non-bonded, fully occupied pair
      closer than a stated floor (a sum of van der Waals radii less a
      tolerance, the source cited). Code named at review, with its `help.py`
      entry and a `Diagnostic.suggestion`. *Closed unbuilt, 2026-12-11: Yue ruled
      "build nothing for now" (handover entry of that date).*
- [x] Partial occupancy handled as above, with a test on a split site. *Closed
      unbuilt with task 2, 2026-12-11.*
- [x] Cost stated for a large cell: the census on a few-hundred-atom P1
      supercell, timed as a range.
- [x] Manual Part 1 and the api surface partition. *Closed with nothing added,
      2026-12-12: the census is in `reference/derived.md` § Without a fit, and
      every name it puts on the surface is documented (see that day's entry).*
- [x] Skill: a reference row for the shape "writing your own search loop":
      `predict()`, `set_values` on DOF deltas, this census. Tagged
      `(Measured: solution case 1)`. *Closed with no new row, 2026-12-11,
      settled by Claude under the 2026-11-30 and 2026-12-09 skill rulings
      and WP-1338's cheapest-place rule: each piece already has a place (see
      the 2026-12-11 entry).*

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_geometry_table.py tests/test_diagnostics_geometry.py -n auto --dist loadgroup
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The boundary-image test passes, and the diagnostic fires on a structure
with a planted clash and on none of the bundled acceptance structures.

## References

- Bondi, A. (1964). *J. Phys. Chem.* 68, 441–451. Van der Waals radii, one
  candidate for the floor. Read before citing.

## Handover log

- **2026-12-12** — closed (ghostshift runner, PR #2198). Nothing was left to
  build or document. The census, rietx's bond and contact table for any
  coordinates with no fit, was already in the manual with a run example and
  its measured cost, and every name it adds to the public API is documented.
  Yue's 12-11 ruling closed the short-contact warning and the occupancy rule
  unbuilt. This session retired three pointers that still named those tasks
  as pending, and corrected one docstring sentence the 12-09 entry flagged.
  - *Done.* Task 5 ticked with no change. `rx.geometry_table` is in
    `reference/derived.md` § Without a fit (executed example, the 200-atom
    cap it lifts, the timing). Against the derived API surface, it and every
    member of `GeometryTable`, `GeometryDistance`, `GeometryAngle`,
    `GeometryTorsion` and `GeometryRequest` count as documented, and none is
    in `tests/api_surface_deferred.txt`. Docstrings: `geometry_table`'s
    split-site sentence and `test_the_census_keeps_a_split_site_and_lists_its_halves_as_bonded`
    no longer say task 3 may change the listing; `_check_child_cell` no
    longer says the child's group is never asked for cell ties, since
    `geometry_table` applies them to the stored cell after the check.
  - *Settled by Claude.* The child-cell sentence: the docstring now states
    the divergence from the parameter table instead of the code being
    changed to match it. Grounds: the 12-09 review called it "one sentence to
    align" and measured no changed row on 69 children; a code change would
    add behaviour after a build-nothing ruling. Alternative: skip the child's
    ties for a `parent_cell` phase, which would make the census equal the
    table by construction.
  - *Forward.* WP-1517's `### Inherited` now says row 8 (the ring clash) has
    a census and no diagnostic, so it counts as raised only if the agent
    calls the census unprompted.
  - *Gates* (Apple M4, macOS arm64, `.[dev]` venv, on `a32e09cdc`). Fast
    selection: 17826 passed, 536 skipped, 31 xfailed, 0 failed, in 724 s.
    No test was added. `test_manual_api`, `test_manual`,
    `test_geometry_table` and `test_docs_consistency` together: 192 passed,
    1 skipped. Sphinx `-W` clean. Ruff and ruff format clean. CI's vale
    steps: 0 errors, and this branch writes no line under `docs/docs`.
    `skill_caps`, `skill_surface`, `audit_delta`, `rulebook_limits`,
    `code_references --delta`: exit 0. `tests.reader_output`: exit 0,
    unchanged. `/code-review` skipped: the `.py` diff is docstrings only. No
    audit row or heuristic was added, so no generality review.
  - *Next.* None for this WP. Reopen the warning only on the observation the
    12-11 entry names: a user who hits a clash a full-occupancy warning would
    have caught.

- **2026-12-11** — the short-contact warning, docs only, recorded by a cloud session. **Ruled
  by Yue, 2026-12-11: option A, build nothing for now** ("build nothing for now"). Contacts stay
  a listed field and nothing judges them. Tasks 2 and 3 close unbuilt. The 12-11 entry keeps
  the design and the measurements, so the call can be reopened. What would flip it: a user who
  hits a clash that a full-occupancy warning would have caught. Task 5 (the manual's Part 1 and
  the API partition) was listed as waiting on this call. Whether anything is left in it for the
  census alone is for the next session to check before it closes the WP.
- **2026-12-11** — tasks 4 and 6 (ghostshift runner, PR #2181). The census's
  cost is now stated: a few hundred atoms take one to a few seconds, so a
  search loop runs it on a candidate rather than on every move. The skill
  task closed with nothing added, because every piece it named already has a
  place. The short-contact warning (task 2) was designed and measured but not
  built. Measured on the package's own structures, a warning built on van der
  Waals radii is either silent only after several exclusions or fires on
  almost every oxide. The blind check also found that the run which motivated
  it would not have been caught: its clash sat between two half-occupied
  sites. Whether to build it is Yue's call, brought below. Tasks 2, 3 and 5
  wait on it.
  - *Done.* Task 4: `geometry_table`'s docstring and the manual's
    `reference/derived.md` § Without a fit give the measured cost. Task 6:
    closed, no skill row. That a coordinate DOF is a step from where the fit
    began is in `help.py`'s `phases.*.atoms.*.dof.*` entry. `predict` and
    `rx.geometry_table` are in the skill's `references/api.md`, and the
    census's docstring names the search-loop use. Adding a row would restate
    them, and `rietx.solve`, which replaces a hand-written loop, is not public
    yet.
  - *Measured* (Apple M4, macOS arm64, `.[dev]` venv, under load 6-10).
    `rx.geometry_table` on structures expanded to P 1 supercells, three runs
    each: quartz ×3³ 243 atoms 1.57-1.68 s; quartz ×4³ 576 atoms
    5.74-7.72 s; calcite ×2³ 240 atoms 1.02-1.18 s; gypsum ×2³ 384 atoms
    3.51-3.91 s; forsterite ×2³ 224 atoms 0.92-1.05 s; grossular 160 atoms
    0.59-0.61 s.
  - *Measured, for task 2.* Each non-bonded pair's van der Waals overlap
    (sum of Bondi 1964 radii, Mantina 2009 for main-group elements Bondi
    lacks, minus the distance), with bonds by the package's rule, over the 21
    phases of `tests/data/polyhedra_phases.json` and the 16 CIFs in
    `tests/data`. Pairs two bonds apart overlap by 0.5-1.4 Å on most
    inorganic phases (corundum Al···Al 2.66 Å, 1.02 Å). Three bonds apart,
    up to 0.93 Å (andalusite Si···O 2.69 Å). Four or more bonds apart,
    gypsum's H···O hydrogen bond at 1.82 Å overlaps 0.90 Å. A rule that
    judges only two non-metals more than three bonds apart, never a pair
    that can hydrogen-bond, at overlap ≥ 0.4 Å, is silent on all 21 phases
    and on 15 of the 16 CIFs. It fires on the published glutaric
    acid–isonicotinamide cocrystal (`cod_1567181.cif`: H···H 1.87 Å, C···H
    2.48 Å), and on benzoic acid's two half-occupied carboxyl H atoms
    1.16 Å apart, which an occupancy rule removes. The script is not
    committed.
  - *Blind check.* The `decision-check` agent took seven calls without the
    author's pick. It agreed on six. On the seventh, whether to build the
    warning, it raised two facts the author had missed and leaned to not
    building it. Under the funnel's "by reason" rule the author adopts that
    pick, and the call is brought because its crux is a value judgement.
    Settled, if the warning is built: Bondi plus Mantina radii, a pair with
    an element in neither table not judged; 0.4 Å below the radii sum;
    level "warning"; a pair whose occupancies sum to at most 1 skipped and
    named; the code `SHORT_CONTACT`, the term checkCIF and the CSD use and
    the CIF `_geom_contact` category's meaning.
  - *Question for Yue: should a fit warn about a short non-bonded contact?*
    1. **The decision.** Whether a Rietveld fit should warn when two atoms
       that are not bonded sit closer than chemistry allows (task 2), or
       leave the contacts as numbers the reader judges. It comes to you
       because its crux is a value judgement nothing written settles, and a
       built warning is a threshold row your rules send to you.
    2. **Why it matters.** Every Rietveld result already lists each atom's
       contacts out to 3.5 Å with their distances, and so does
       `rx.geometry_table` with no fit. Nothing judges them. The proposed
       warning would compare each contact with the sum of the two atoms'
       van der Waals radii. Those radii describe molecules touching, not
       ions in a framework: in corundum two Al atoms sit 1 Å inside their
       radii sum, and that is the correct structure. So a usable warning
       must decide which pairs it judges. Every such exclusion is rietx's own
       choice, tuned on our own structures. Two kinds of correct contact it
       would still flag can be named: a hydrochloride's N–H···Cl⁻ contact
       near 2.2 Å, and a halogen bond such as C–I···N near 2.9 Å (distances
       from recall, not measured). The run that motivated this WP would not
       have been caught, because its clash was between two half-occupied
       sites. A wrong choice either flags correct salts and cocrystals or
       stays silent. It reaches structure-solution and molecular-crystal
       users only. Importance: minor.
    3. **Aim.** Trust in a refinement nobody drove by hand (Design Rule 1),
       for agents solving molecular structures, against your rule that
       attention is a cost and a number is a record field.
    4. **Options.**
       - *A. Build nothing.* The contacts stay a listed field. Tasks 2 and 3
         close unbuilt. Task 3 shrinks to one question: a half-occupied atom
         next to its own image is listed as a bond 0.004 Å long, and the
         listing's note already gives both readings. Undoable: the design
         and measurements are in this entry.
       - *B. Build the warning for two non-metals more than three bonds apart,
         never a pair that can hydrogen-bond, at 0.4 Å inside the radii
         sum.* Measured silent on 36 of 37 bundled structures. It fires on
         one published powder structure, whose H···H contact at 1.87 Å
         checkCIF would also flag. Cost: about a day, a new diagnostic code,
         a help entry and a tier-3 threshold row. Undoable by removing the
         code.
       - *C. Build it only for pairs in different molecules*, as checkCIF's
         intermolecular contact test does, with hydrogen-bond and
         halogen-bond typing. Silent on every framework by construction.
         Cost: more than B, since rietx has no molecule or bond-type
         perception yet. Not measured.
       - Dropped: judging every non-bonded pair, because it fires on almost
         every oxide.
    5. **Practice.** From recall and the project survey, partly checked.
       TOPAS and GSAS-II list distances and do not judge them; TOPAS's
       anti-bump penalty uses a distance the user declares (not checked in
       its manual). checkCIF (PLATON) warns about short intermolecular
       contacts at publication: H···H below 2.4 Å between molecules and
       2.0 Å within one (checked, WinGX help page). Its general rule for
       other atoms was not reached. MolProbity counts a "serious clash" at
       0.4 Å overlap between atoms more than three bonds apart, with
       hydrogen bonds typed (project survey, `docs/practice.md` § Which
       pairs inside a molecule a contact term checks). No Rietveld program
       was found that warns at fit close.
    6. **Recommendation.** A, a lean. The crux is whether rietx should own a
       verdict on a radii floor that no caller stated. The motivating case
       would not have been caught, and B has nameable false alarms, so the
       warning buys little over the listed distances. B loses there; it
       would win if a user hit a clash that a full-occupancy warning would
       have caught. That observation would flip the pick.
  - *Gates* (Apple M4, macOS arm64, `.[dev]` venv, on `8f0851354`). Fast
    selection: 17681 passed, 501 skipped, 31 xfailed, 0 failed, in 737 s.
    No test was added, so no count should move. `test_docs_consistency`:
    64 passed, 1 skipped. CI's four vale steps: 0 errors, no warning on a
    line this branch wrote. Ruff clean. `tests.reader_output`: unchanged.
    `/code-review` skipped: the only `.py` change is four docstring lines.
    No audit row or heuristic was added, so no generality review.
  - *Next.* Yue's answer decides the rest. Under A: close tasks 2 and 3 with
    the reason above, close task 5 (nothing new to document), and close the
    WP. Under B or C: build task 2 with the settled choices above, then task
    3's occupancy test, then task 5's manual page.

- **2026-12-09** — PR #1608 merged, so task 1 is on `main`: `rx.geometry_table` gives the fit's
  bond and contact table for any coordinates, with no fit. Tasks 2-6 stay open. One sentence to
  align when this is next worked: `_check_child_cell`'s docstring says the child's group is never
  asked for cell ties, and `geometry_table` still applies them to a `parent_cell` phase. The
  review measured no changed row on 69 children.

- **2026-12-07** — task 1, round 1 of Yue's review on PR #1608. The entry
  below describes the head before his ruling and before this round; where
  the two differ, this entry wins.
  - *The name.* Yue ruled it on 2026-11-17: the public verb is
    `rx.geometry_table`, not `rx.geometry_census` (question 1 below is
    answered). The internal builder the fit closes with is now
    `fit_geometry_table`; `geometry_census` survives only in the entry below
    and the PR title.
  - *Question 2 (the asymmetric-unit cap), settled by Claude on 2026-11-16*,
    not ruled by the maintainer: the census lifts `MAX_ASYM_ATOMS`
    (`_assemble(..., capped=False)`), because the caller asked for it and pays
    the time, and the fit-close table keeps the cap and its note.
    `test_the_explicit_census_runs_past_the_asym_cap_and_fit_close_does_not`
    covers both arms. The *Tier* line below ("reads `MAX_ASYM_ATOMS` as it
    is") holds only for the fit-close table.
  - *Question 3 (the merge moves coordinates), settled by Claude the same
    day*: the twin merge runs on the coordinates handed in, with no switch, as
    a fit would. Task 4 no longer waits on question 2.
  - *Round 1, item 1.* The census applied the setting's ties without two
    refusals the parameter table makes at build. It now refuses a tied cell
    length more than `SYMMETRY_LENGTH_RTOL` off its source (`check_cell_ties`,
    WP-2150) and, for a phase with `parent_cell`, a stored cell that is not
    the one its parent and strains give (`child_cell_block`, the table's own
    drift test, now a function both call). Not built: the rigid-body drift
    test (`_check_body_drift`), which would refuse a trial coordinate that a
    search loop must be able to hand in. Each refusal has a row in
    `tests/test_geometry_table.py`, beside the `Refinement.geometry()` call
    that refuses the same structure.

- **2026-11-16** — task 1 (ghostshift runner, PR #1608). Anyone can now ask
  rietx for the bond and contact list of a structure without fitting it,
  including for coordinates a search loop is trying, and gets the very table a
  fit would report, found by the search whose completeness is already proved.
  The run's defect (images shifted before they were wrapped) cannot happen
  inside it: an atom above ½, or handed in at x = 3.95 by a loop that never
  wraps, still finds its 0.5 Å neighbour. The premise was half stale: a
  no-fit table already existed behind `Refinement.geometry()`, and the solve
  already had its own contact search (`solve.chemistry.contacts`), so nothing
  new was searched for; the work was a door and its tests.
  - *Done.* `rx.geometry_census(structure, coordinates=None)` in
    `model/geometry.py`, exported. `geometry_from_sites` now hands its loop to
    `_assemble(sites_of, values, phases, table, covariance)`, which the census
    calls with a values dict built from the structure, no table and no
    covariance (every esd `None`). It takes a `Structure` or a `Phase`;
    `coordinates` is an (n_atoms, 3) array for one phase or one entry per phase
    (`None` keeps a phase's own). The orbit split is decided at the coordinates
    given (`phase_orbit_split`, no form factor looked up). Before measuring it
    does what a `Refinement` does to its model first: the setting's cell ties
    (`cell_constraints(...).ties`) and `merge_site_twins`, the merge's message
    joining `GeometryTable.notes`; without the merge a site 3·10⁻⁴ off a special
    position listed its own images 0.003 Å apart as bonds. Occupancy is read
    once, by the merge's gate (corrected 2026-11-16 after review; this entry
    first said it was not read): a site whose occupancy marks it as a split
    pair is kept (`SITE_TWINS_KEPT`), and its halves are listed at whatever
    distance they sit, as bonded within the radii. A half-occupied O 3·10⁻⁴
    off a mirror lists a 0.0036 Å O1–O1 bond; a test pins that for task 3 to
    settle. The census also refuses a symmetry-fixed angle the cell disagrees
    with (`check_cell_angles`), as a `Refinement` does. Documented in `reference/derived.md` § Without a fit (executed
    example) and in the skill's `api.md` Results section (the verb gate
    required a door; task 6's search-loop row is still to write).
  - *Reuse answer.* `solve.chemistry.contacts` is a minimum-image search over
    the expanded P1 cell returning index pairs: no labels, no symmetry codes, no
    bond/contact split, and not exported. The census needed all three, which
    `_neighbours` plus the table's assembly already give, so it shares those.
    `chemistry.contacts` stays the solve's (it is already checked pair for pair
    against `_neighbours`); task 2 can reuse its radii and occupancy rule.
  - *Tests* (`tests/test_geometry_table.py`, +10): the P -1 boundary pair at
    x = 0.95 and 0.05 with the shifted-before-wrapped stand-in as positive arm
    (it misses at 0.95, finds at 0.05); bare coordinates across x = 1; x = 3.95
    and −6.05 never wrapped; census equals `Refinement.geometry()` before a fit
    on corundum, zincite and fluorite; a hexagonal cell stored b ≠ a with sites
    near ⅓,⅔ (ties and merge); rutile Ti moved off 2a (m 2 → 16) with orbit
    counting over the bonds; refusals.
  - *Revert checks (2026-11-16).* `base = 0` and a ±1 shell in `_neighbours`:
    the x = 0.95 boundary row fails, nothing else in the file. `base = 0`
    alone: only the x = 3.95 row fails (`_shell`'s spare cell covers stored
    coordinates in [0, 1)). Merge removed, or ties removed: the b ≠ a row fails.
  - *Review.* A read-only Opus subagent reviewed the diff (in place of
    `/code-review`, which edits the main checkout under the shift's rules). Its
    four findings were all taken, in `bf3fc4eb7`: the ties and the merge above,
    the x = 3.95 test, the cap-note assertion naming the contact cap, and
    clearer refusals for a one-phase structure's coordinates.
  - *Tier.* The census adds no flag, threshold, default or action, and no
    `_audit` row: it reads `CONTACT_MAX_ANG`, `MAX_CONTACTS_PER_ATOM`,
    `MAX_TORSIONS_PER_ATOM`, `MAX_ASYM_ATOMS` and `TWIN_COORD_TOL` as they are.
  - *Measured* (the workstation, Linux x86_64, py3.12 venv, `bf3fc4eb7` on
    `bc77a934e`, under load 14-37 from other jobs). Fast selection at `-n 4`:
    14860 passed, 280 skipped, 32 xfailed, 0 failed, in 1411 s (+10 passed
    against 14850 on main the same day; no new skip), 6.1 GB peak. The added
    tests cost 0.20 s together on that run (`tests.added_test_times`).
    Canary (`-n 4`, geometry_table, manual_api, skill, audit_table, help): 288
    passed, 78 s, 428 MB. Mac `.[dev]` arm64, file by file: geometry_table 37,
    manual_api 19, skill 174, skill_cli 13, audit_table 23, docs_consistency 26.
    `python -m tests.reader_output`: exit 0, unchanged against `bc77a934e`.
  - *Questions for Yue.* (1) The name and the top-level export,
    `rx.geometry_census`; documenting it freezes it. (2) `MAX_ASYM_ATOMS` = 200
    skips a phase in the census as at fit close, so task 4's few-hundred-atom
    P1 supercell gets an empty table and a note. Should the census lift it (a
    keyword, or no cap off the fit-close path), given it costs the caller's
    time rather than a fit's? Task 4 times it either way. (3) The merge moves
    coordinates the caller handed in (and says so); a search loop sees its trial
    atom snapped. That is what its fit would do; say if you want it a choice.
  - *Next.* Task 2, the clash diagnostic, reading this census over
    `result.geometry`'s fully occupied non-bonded pairs; the floor and its
    source (Bondi 1964 is the WP's candidate; `solve.chemistry` already cites
    Shannon, Pauling and Pyykkö radii per #677) are a physics choice to put to
    Yue before code. Then task 3 (occupancy, `solve.chemistry`'s rule), task 4
    after question 2, then 5 and 6.

- **2026-09-28** — created from the review of `solution case 1`, with
  WP-1510 to 1512 and 1514 to 1517. Nothing started.
