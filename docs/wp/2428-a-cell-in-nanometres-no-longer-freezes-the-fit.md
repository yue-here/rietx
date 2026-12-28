# WP-2428 — A cell typed in nanometres no longer freezes the fit

Milestone: unscheduled · Status: ✅ 2026-12-28 — the geometry table, its CIF and the structure figure count before they list, and say what they leave out; a nanometre cell fits in half a second
Track: What fires, and what stays silent
Depends on: —

## Goal

A fit, a geometry table or a structure figure returns in seconds however many atoms the cell packs
together, and its result says what it left out. Every table a real structure gives stays as it was.

## Context

Found by the shift's triage agent on main `9d93fe024a`. Rock salt with a = 0.42 Å was not done
after 50 s, in `model/geometry._torsion_chains`. The table a Rietveld fit closes with lists each
atom's bonds, the angles between them and the chains of four bonded atoms. Their numbers grow as
the first, second and third power of the atom density. A cell typed in nanometres has 1000 times
the density.

| rock salt, a (Å) | bonds | angles | chains |
|---|---|---|---|
| 5.64 | 12 | 30 | 432 |
| 1.5 | 310 | 25 391 | 8.2 × 10⁶ |
| 0.9 | 1 684 | 733 722 | 1.3 × 10⁹ |
| 0.564 | 6 844 | 1.2 × 10⁷ | 8.5 × 10¹⁰ |

- **The class.** Growth faster than the density itself sits in two places: this table, and the
  structure figure's coordination polyhedra, whose screen compares every pair of a centre's
  possible ligands. It took 11 s a picture at 0.564 Å and filled 6 GB at 0.42 Å. Contacts,
  `anti_bump_restraints`, `solve.chemistry.contacts` and the figure's bonds grow as the density.
  They took 0.02 to 10 s down to 0.3 Å, and they are unchanged.
- **The tier.** `_ROOM_BONDS_PER_ATOM` is tier 1, report scope, beside the table's three caps.
  Rule 1's first kind: no refiner wants 10¹⁰ rows. It judges nothing about the cell.
- No open WP owned it. 1815 (torsions) and 2347 (the scaling audit) are closed. 1335 is about the
  report's cost on a large cell.
- Practice: [practice.md](../practice.md) § A geometry table on a cell far too small.

## Non-goals

- A warning that a cell looks wrong. See *Decisions*.
- A fence on small cells. Every cell that fits today still fits.
- The restraint builder's row count. The caller asks for those rows, and they grow as the density.
- The figure under 0.1 Å. No cell typed in nanometres is that small. *Built after the close, 2026-12-28.*

## Tasks

- [x] The table counts before it lists, and leaves out what is past its room, with the count in
      `GeometryTable.notes`.
- [x] The structure figure bounds its ligand screen and says so in `note`.
- [x] An exported CIF repeats those notes in `_geom_special_details`.
- [x] Tests, the audit row, the manual, the practice survey.
- [x] Skill: none. The note is the package's own output and names what was left out.

## Decisions

Each settled by Claude under DESIGN-RULES rule 1 and the report-cap clause of
[generality.md](../milestones/generality.md) § The rule. The `decision-check` agent judged all of
them on the evidence and picked the same. Its searches had shown it part of the change, so its
agreement on 1, 2, 4 and 5 is weak evidence.

1. **The bound is a budget for the phase.** It is what 24 bonds on each of 200 atoms make. The
   alternative was a cap for each atom, as SHELXL has. Ten cations on one site give an O atom 60
   real bonds, and any cap low enough to help would cut them.
2. **Past the bound each atom keeps its 24 nearest bonds, and an over-long listing of angles or
   chains is left out whole with its count.** The short distances are what show a user the cell is
   wrong. Angles over the nearest 24 of 4 126 would describe the cut.
3. **Nothing new says the cell looks wrong.** The note states how many atoms sit within bonding
   distance, and `PHASE_UNCONSTRAINED` fired in the fits tried. A warning needs a density
   threshold of rietx's own, which is the maintainer's call, and no case asks for one.
4. **The bound holds for the explicit `rx.geometry_table` too.** That call would freeze the same
   way. Its room grows with the atoms past 200, so a large cell loses nothing.
5. **The figure passes over a centre whose screen would compare over a million pairs.** The most
   crowded real centre compares 6 336. The figure's `note` says how many centres.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_geometry_table.py tests/test_geometry_torsions.py tests/test_structure3d.py tests/test_solve_chemistry.py tests/test_audit_table.py -n auto --dist loadgroup
.venv/bin/python -m ruff check src tests examples
```

A cell in nanometres fits in about the time its right cell does, and the table of every CIF in
`tests/data` is byte for byte the one main gives.

## References

- SHELXL's `CONN` and CrysFML's `Allocate_Coordination_Type`, as read in `docs/practice.md`.

## Handover log

### 2026-12-28 (2nd session) — the figure of a cell below 0.1 Å no longer fills the memory

The picture of a cell far too small now comes back at once, however small the cell is. It was the one
part this work left out. A structure at an ordinary density meets the new bound only with tens of thousands of
atoms in its cell. PR #PRNUM.

**Done.** `gui/structure3d._orbit` counts the images it would list and lists none past `_ORBIT_IMAGES`,
four million. The figure's note then says no polyhedron was looked for, in the words it already had.

**Measured** (Windows, Python 3.12, `[dev]`, a Ryzen 3900X, other sessions running), rock salt:

| a (Å) | before | after |
|---|---|---|
| 0.16 | 3.65 million images, listed | the same: 2.4 s, 0.54 GB at peak |
| 0.09 | 15 s, 2.2 GB | 0.01 s |
| 0.06, 0.05 | past 6 GB, stopped (0.06) | 0.01 s (0.05) |

**Reviews.** Both judges read the first version and found the same fault. With no image listed only a
metal counts as a cation, so silica had no centre and its note said nothing. The note now comes from the
bound itself, and a test holds silica to it. The `decision-check` agent picked a bound with that fix. The
`generality-review` agent gave the first version `weak`, and `fails` on its record, for that fault. Its
other point, the comment's 148 000 atoms, is corrected.

*Generality*, the judge's words on `aef217024a`, the version before the mend:

`_ORBIT_IMAGES = 4_000_000` (src/rietx/gui/structure3d.py:174)
**weak**: the case for the cap is stronger. But its firing is silent for a phase with no metal, because the cap also empties the list that decides which non-metals are cations. From reading the code; nothing run.

| Question | Author's answer | Found | Verdict |
|---|---|---|---|
| 1 Decides | "Past `_ORBIT_IMAGES` no image is listed" (`_orbit` docstring) | It drops every polyhedron. **It also changes the cation choice, unstated:** `build` passes the empty list to `_cation_sites` (l. 806-808), which then returns metals only. So Si in SiO4 or P in PO4 stops being a centre, moves from `centre_elements` to `ligand_elements`, and loses the rule that hides metal-Si sticks. | weak |
| 2 Ambiguity | "A cost bound and no verdict" (comment); no row, since `gui` is in `_audit.NOT_WALKED` ("payload caps") | Kind 1. The label is right for the cap, not for its effect on cations. | holds |
| 3 Against acting | "a real cell meets it past 148 000 atoms" (comment) | No refiner found who wants the list on a 0.06 Å cell. The comment's inference is loose: 27 cells is the minimum, so 148 000 atoms guarantees firing. A cell with an axis under 6 Å, or a long ligand window, fires at fewer. At ordinary density that is still tens of thousands of atoms (my estimate). | holds |
| 4 For acting | "rock salt at 0.06 Å asked for 7 × 10⁷ and passed 6 GB"; "4 million take about 3 s and 0.6 GB" (comment) | Strong: the alternative is a full memory. Both figures are in the comment only, with no machine or handover entry. | holds |
| 5 Tier | none given | Tier 1's report-cap clause fits: complete inside the cap, and the notes count what is outside. `test_a_cell_too_small_to_list_its_images_is_drawn_without_them` shows the first half (LaB6 identical at 2 401 images). The second half fails for non-metal centres. | weak |
| 6 Evidence | LaB6 at 2 401 and 2 400 images, and LaB6 with its cell ÷ 40 (same test) | Not a search heuristic; no families needed for a cost cap. LaB6's centre is a metal, so the test cannot see the fault. | weak |
| 7 Record | "`_polyhedra` reports for each centre" (`_orbit` docstring) | `note` gives the centres and a density estimate (270 against 264 real). **Silica, or any phase with no metal, has no centre left, so `crowded` is empty and `note` says nothing.** A silicate with a metal counts only its metals. `cut` has no key, as for `_SCREEN_PAIRS`. | fails |

Would change the verdict to `holds`: `note` reports the cap from `too_many` itself, or the cations are decided without the empty list, with a test on a phase with no metal (e.g. SiO2) past the cap. Also fix two stale lines in docs/wp/2428-a-cell-in-nanometres-no-longer-freezes-the-fit.md, which this diff does not touch: § Non-goals "The figure under 0.1 Å", and the handover's "The figure below 0.1 Å still fills the memory".

The author's answer to row 7: mended in `1465cf5903`. The note comes from `too_many`, and the test holds silica to it.
This entry corrects the closed file's own record and asks for no work.

**Known.** Past the bound a non-metal is never read as a cation, so the lists of centre and ligand elements
name Si as a ligand. Rock salt has no sticks left to draw at 0.2 Å.

**Checked.** The fast suite: 28586 passed, 655 skipped, 30 xfailed in 1194 s. One test was added (0.14 s). The slow suite has not
run on this branch; the shift lead starts it after the branch is synced.

**Next.** Nothing is left here.

### 2026-12-28 — a cell typed in nanometres fits and says what it left out

A person who types a cell in nanometres now gets their fit back in half a second. Before, the
program worked for ever on a list of bonds, angles and torsions with billions of rows, and
filled the memory. The result says how many rows it left out and why, and so does the CIF. The
picture of such a structure had the same fault and is cured the same way. No structure in the
test data loses a row, and nothing new judges whether a cell is right. PR #2682.

**Done.** `model/geometry._phase_items` finds and counts every neighbour first. A listing past the
phase's room (`_room`) is left out, with a note that opens "too many to list". The gate before the
search uses the atom density alone. `_room_notes` hands those notes to the CIF writer.
`gui/structure3d._polyhedra` passes over a centre whose screen is too large.

**Measured** (Windows, Python 3.12, `[dev]`, a Ryzen 3900X, other sessions running). Fits are
rock salt under `profile_only`.

| a (Å) | fit before | fit after |
|---|---|---|
| 1.5 | 15.7 s, 0.63 GB | 5.4 s, 0.22 GB |
| 0.9 | stopped past 6 GB | 1.0 s, 0.17 GB |
| 0.564 | stopped past 6 GB | 0.5 s, 0.17 GB |
| 0.42 | stopped past 6 GB | 0.5 s, 0.17 GB |

- A 43-atom and a 51-atom molecular CIF with the cell ÷ 10 fit in 1.9 s each.
- The figure of rock salt takes 0.13 s at 0.564 Å (was 11 s) and 0.21 s at 0.42 Å (was past 6 GB).
- 20 CIFs at 1, 0.6 and 0.45 times their cell give 60 tables. 59 are byte for byte main's. The other
  is a molecule at 0.45, whose torsions are left out (4.7 million chains).
- A table just inside its room takes 2-4 s (rock salt at 1.9 Å: 1.9 s, 1.6 million chains). The
  search just inside the gate takes 1 s (0.105 Å).
- Fast suite before the last merge of main: 28 423 passed, 655 skipped, 30 xfailed in 25 min. The 7
  added tests (10 cases) take 1.4 s. Slow rows of the NAC, QPA round-robin and restraint files, before that merge: 31 passed, 1 warning in 109.57s (0:01:49).
- `python -m tests.reader_output` exits 0.

**What a user loses.** Rock salt at 1.5 Å used to list 72 torsions, the first 36 of each atom, and now
lists none. Its 310 bonds and 25 391 angles are still there. At 0.9 Å and below the fit passed 6 GB and was stopped.

**Reviews.** `/code-review high` found one fault, now fixed: the CIF wrote the cut bond loop as
if it were whole. The `generality-review` agent's verdicts, on the diff before the last commit:

- *`_ROOM_BONDS_PER_ATOM`, tier 1:* `holds`. It asked for the three cases to be told apart in the
  row and the manual, and for this file's empty decisions. Done.
- *`_SCREEN_PAIRS`, not in the table:* `weak`, since the note did not count the centres passed over.
  The note counts them now. `cut` gains no key: that would be a new output name.
- *The gate before the search:* `weak`, since the note gave no count, and neither the row nor the
  code said why the chain limit is the one used. All three are said now.

**Left as they are.** The figure below 0.1 Å filled the memory, until the entry above. `Refinement.geometry(request)`
lists what is asked for. The older contact and torsion caps are still not stated in the CIF, because
that would change the CIF of ordinary structures.

**Next.** Nothing is left here. The slow suite was not started on the branch: the shift lead starts it.

- **2026-12-28** — created from the shift's triage note, checked against main `9d93fe024a`.
