# WP-2140 — Every atom is named by its unique label

Milestone: unscheduled · Status: ✅ 2026-12-28 — every reference names its atom by label and stays on it through a reorder, an insertion, a removal or a rename; an edit that does not say which atom is meant is refused (PR #2681)
Track: What fires, and what stays silent
Depends on: —

## Goal

Every reference to an atom names it by its site label, and a label is unique within its phase.
A restraint, a rigid body, a tie, a hold, a plan glob, a dot-path and a saved history all reach
the same atom after any reorder, insertion or removal. Every saved project from before the change
still opens.

## Context

- **The ruling.** Yue, 2026-11-09, answering WP-2121's question on restraints: "labels for
  everything, and make sure they're unique". Asked whether that includes parameter dot-paths
  (`phases.0.atoms.3.biso` read as `phases.0.atoms.O1.biso` in plans, holds, ties and saved
  histories), Yue answered: "yes, if this is the clear way to remedy this defect". So the scope is
  every atom reference, and the first task tests whether label dot-paths are that clear way.
- **The defect class.** An index names an atom by its place in `Phase.atoms`, and a place changes
  when the list does. WP-1991 (#1264) made holds, ties and carried values follow their atoms
  through an edit by matching atoms by label (`crystallography.twins.atom_moves`,
  `_matched_atoms`, `_renumber_atoms`). WP-2121 (#1463) did the same for the seven restraint
  kinds (`twins.carry_restraints`). Both renumber at each crossing point, and WP-2121 left three
  holes that renumbering at crossing points cannot reach:
  1. An edit given the very object `ref.structure`, mutated in place, renumbers nothing for
     holds, ties or restraints, since old and new are one object.
  2. A restraint's `op_index` picks an image from its atom's orbit. An edit that moves the site
     onto or off a special position changes the orbit, and the index is not re-read.
  3. A plan or stage glob naming a literal atom index (`phases.0.atoms.3.*`) is not renumbered.
  A label key removes the first and third. The second is about the orbit and survives any key.
- **What already uses labels.** Rigid bodies (`RigidBody.atoms`, `BodyTorsion.axis`/`moves`,
  `riding`) name atoms by label, checked by `Phase._bodies_name_their_atoms`. A series keys each
  trajectory by phase name and atom label (`sequential._SeriesNumbering`), and
  `sequential._refuse_duplicate_names` refuses a repeated label within a phase (Yue's ruling,
  2026-11-01). That refusal is the model for this WP's uniqueness rule, which today holds in a
  series and nowhere else.
- **Practice.** TOPAS (`Distance_Restrain`, `Flatten`) and GSAS-II restraints name atoms by site
  label (recall, not re-checked in either manual). GSAS-II keys refinable parameters by atom number
  (`0::Ax:3`, also recall), so the programs may answer the dot-path half differently. Check both
  manuals in the assessment and save the survey to `docs/practice.md`.
- **What a label dot-path must survive.** Dot-paths are split on `.` and glob-matched with
  fnmatch, so a label holding `.`, `*`, `?`, `[` or `]` cannot be a path segment (root CLAUDE.md,
  Conventions: no brackets in paths). A label spelled as digits (`3`) reads the same as an index.
  CIF labels are free text, so the reader meets both.
- **What a dot-path change touches.** The assessment measures each of these, with counts:
  - `src/rietx/help.py`: the `phases.*.atoms.*.…` families (coordinates, `dof`, `occ`, `biso`,
    `u11`…`u23`, `adp`, `moment`). A family glob still matches a label segment, so the families
    may not change at all.
  - `gui/src/lib/history.ts`: `PLACES`, one print format per family, held equal to the
    vocabulary by its vitest (`gui/CLAUDE.md`). A family change means `npm --prefix gui test`
    and a rebuilt dist.
  - `src/rietx/schemas/migrate.py`: `READ_POINTS`, the three points a stored document is read.
    Its repair is a static textual rename (old name to new name). An index-to-label migration is
    not one: it needs the structure stored in the same document to map `atoms.3` to `atoms.O1`,
    and that structure can differ from node to node of one history. This is the largest unknown.
  - Every `atoms.` glob in the plan presets (`strategy/staged.py`, `strategy/suggest.py`,
    `strategy/magnetic.py`; 10 `"phases.*.atoms…"` literals in `strategy/` on 2026-11-09). A
    wildcard segment matches a label as well as an index.
  - `ParameterTable` (`params/vector.py`), which builds the paths, and every reader that parses
    an atom index back out of a path (`twins`, `schemas/structure.py`'s atom-path regex).
- **The two remedies the assessment compares.** (A) Label dot-paths: the table builds
  `phases.0.atoms.O1.biso`, and stored references move to labels. (B) Index dot-paths kept, with
  renumbering at every crossing point, and only stored references (restraints, ties, holds,
  saved plans) moved to labels. A reference that keeps an index under (B) still owes the
  renumbering record below.
- **Folded from WP-2121 (closed 2026-11-09).**
  - *The renumbering records that it fired.* Settled by Claude under DESIGN.md Rule 1 and Rule 4
    (an automatic action records that it fired) and the reader rule that a repair is made only
    where it can say it did. `SITE_DOFS_RENUMBERED` already records the coordinate-direction
    case. Whatever still renumbers after this WP records it: one warning `Diagnostic` for holds,
    ties and restraints together, with its help entry, skill row and audit row. The maintainer
    may reverse this.
  - *Construction checks every atom a restraint names.* Settled by Claude under Yue's ruling
    that old files must always open (2026-08-21, the compatibility promise). `Phase._valid_restraints`
    checks bond, angle, planarity and torsion indices at construction; tether, anti-bump and a
    `ValueRestraint`'s atom are checked only at `edit()`. Building a new structure checks all
    seven kinds. A saved history holding such a node opens with a warning and is never refused.
    Under labels this is one check: the label exists in the phase. The maintainer may reverse
    this.
  - *The GUI and the API disagree on a removed restrained atom.* The GUI validates a whole
    structure on arrival, so it refuses removing the last-listed restrained atom, where `edit()`
    drops the restraint with a warning. The construction check above decides one behaviour for
    both.
  - *The generality judge never re-ran on WP-2121's prefix rule* (commit `09001aa00`). Moot for
    every restraint that moves to a label. If any keeps an index, run the judge on it.
- **Stored format.** This is a stored-format change: `project.json`, `history.jsonl`, saved
  plans and the `.rxt` document all hold atom paths. It needs a version bump on each format it
  touches (`_about.py` names the tokens; root CLAUDE.md, Conventions) and a migration at read.
  rietx users are few and in direct contact, so old code may break, but every old file opens.
- **Tier.** Label keys follow from the dot-path convention: tier 1. Uniqueness enforcement is a
  refusal with the reason named: kind 1. A reader that repairs duplicate labels makes an
  automatic action, so it records a `Diagnostic` (root CLAUDE.md, a silent correction is a
  reader's to make).

## Findings: the assessment (task 1, 2026-11-16)

Measured on `origin/main` bc77a934e. The probes stayed in the session's scratch directory, so
each claim below names its `file:line` or the call that shows it.

**The premise holds.** On PbSO₄ (`tests/data/gsas2_pbso4.gpx`: Pb1 S2 O3 O4 O5), with a bond
restraint on S2–O3, a hold on `phases.0.atoms.4.occ` (O5) and a tie `atoms.3.biso = atoms.2.biso`
(O4 follows O3), O3 and O5 were swapped in place:

- A deep copy handed to `edit()`, the control: all three follow their atoms (bond S2–O3, hold on
  `atoms.2.occ`, tie source `atoms.4`).
- `ref.structure` itself handed to `edit()` (hole 1): the bond restrains S2–O5, the hold sits on
  O3 and the tie reads O5. No warning names any of the three.
- No `edit()` at all, then `parameters()`: the hold sits on O3. The one warning is about another
  path (`atoms.4.dof.2` dropped from a restored set).
- Hole 3: after the swap, `set_vary("phases.0.atoms.2.biso")` frees O5, which that path did not
  name when the glob was written.
- Construction checks bond, angle, planarity and torsion indices; tether, anti-bump and
  `ValueRestraint` are checked at `edit()` only (`schemas/structure.py:1855-1888`, `:1938-1958`),
  as Context says.
- A CIF with two sites labelled `O1` reads with no diagnostic (`Structure.from_cif` and
  `structure_from_cif(diagnostics=[])`, both `['Na1', 'O1', 'O1']`). Thirteen label-keyed dicts in
  `src` already assume uniqueness: `cif.py:1077` builds `{a.label: k}`, so a repeated label makes
  `CIF_SPECIES_NORMALISED` name the last atom of that label.

**What names an atom by index today** (`src`, the committed GUI dist excluded):

| Surface | Count | Where |
|---|---|---|
| Builds an index path (`atoms.{j}`) | 106 lines | readers and writers 40 (mostly `Diagnostic.where`: `io/projects/*`, `cif.py`, `magcif.py`, `io/recipe.py`, `io/exporters.py`); model and optimizer value lookups 18 (`model/forward.py:1555-1653`, `model/restraints.py:311-662`, `optimize/qpa.py:471-662`, `optimize/least_squares.py:1472,2013`); `ParameterTable` 10 (`params/vector.py:1409-1417,1982,4961-4971`); GUI server 10 (`gui/symmetry.py`, `gui/structure3d.py:1057`, `gui/imports.py:433`); renumbering 8 (`crystallography/twins.py`); other crystallography 7; `strategy/` 5; `report/` 4; `refine.py` 4 |
| Reads an index back by regex | 18 | `magnetic/moments.py:104`, `twins.py:313`, `gui/session.py:1829`, `gui/symmetry.py:310`, `io/projects/topas_refined.py:218`, `multi.py:3119`, `optimize/least_squares.py:96,98,168`, `refine.py:831,2210,8356,8523`, `schemas/sequential.py:417`, `schemas/structure.py:1906`, `sequential.py:1054`, `strategy/parameter_interval.py:93`, `strategy/staged.py:43` |
| Reads an index back by `split`/`int` | 9 | `io/projects/fullprof.py:3887`, `io/projects/topas_ties.py:433`, `io/recipe.py:1678`, `refine.py:4478,7830,8405,10403`, `params/vector.py:1884,1912` |
| GUI front end | 7 parsers, 6 builders | `gui/src/lib/model.ts:482,543,552,679-689`, `lib/paramtree.ts:240,250,289`, `next/Params.svelte:447,533,609,847`, `panels/Params.svelte:379,617` |
| Restraint fields typed `int` | 7 kinds | `schemas/structure.py:604-605,627-629,854-855,877-878,912,962`; `ValueRestraint.path` (`:646`) is an index dot-path |
| GUI routes carrying one | 9 | `PATCH /api/params`, `PUT /api/plan`, `PATCH /api/structure` (restraint indices), `POST /api/structure/aniso` and `/position` (`gui/session.py:1763,1807,1829`), `GET`/`POST /api/structure/symmetry` and `/preview` (`gui/symmetry.py:310`), `GET /api/structure3d` |
| Literal index paths outside `src` | tests 929 lines in 102 files, 36 restraint constructor lines; docs (WP files excluded) 80 lines in 29 files; examples 62; the skill 7, in each of its three copies; `src` docstrings 40 |

**What needs no change under either remedy.** Every family glob matches a label segment as well
as an index, since fnmatch's `*` matches any text: `help.py`'s 15 atom families (`:1089-1256`)
and the anisotropic opt-in (`:1362-1364`), `PLACES`' 15 atom rows (`gui/src/lib/history.ts:426-444`,
so its vitest and the dist are untouched), and the 67 `atoms.*` lines in `src` (the presets in
`strategy/staged.py`, `strategy/magnetic.py`, `purposes.py`, `viz/compare.py`). No partial-index
glob (`atoms.1*`, `atoms.?`) occurs in `src`, tests, docs or examples; 48 lines carry a
literal-index glob (`atoms.3.*`).

**What is stored.** A history node: `NodeAction.turn_on`, `turn_off`, `values`, `ties`,
`untied`, `held`, `unheld` (`schemas/history.py:114-149`); `RefinementState.free_paths`, `ties`,
`holds`, `stderr` (`:300-360`); the restraints inside its structure; `Diagnostic.where` (`:388`);
`TreeHeader.plan` (`:419`). `project.json`: `ProjectDoc.plan` (`schemas/project.py:155`), in a
document holding no structure. The `.rxt`: rows such as `atoms.0.biso` under a phase block
(`gui/textdoc.py:26`). Also `live/events.jsonl` (`free_paths`, `held`), a result's JSON, and the
GUI's recovery copy of unapplied edits. Version tokens: `SCHEMA_VERSION` 0.61,
`PROJECT_FORMAT_VERSION` 1.6, the textdoc `FORMAT_VERSION` 1, `EVENT_SCHEMA_VERSION` 3, the
recovery `FORMAT_VERSION` 1.

**What already names atoms by label.** Rigid bodies; a series, whose `_SeriesNumbering`
(`sequential.py:715`) matches by label and then writes the key back as an index path; the
PowderLine recipe, which keys sites by label (`io/recipe.py:1075-1112`); the report's moment rows
(`report/schemas.py:1699`).

**Labels in the files we hold.** The 19 committed CIFs (17 blocks with atom sites) carry no
repeated label, no digits-only label and none holding `.`, `*`, `?`, `[` or `]`. No wider corpus
was measured, so this says nothing about what a reader meets in general.

**The migration at read.** `migrate.py`'s textual rename cannot carry it, for three reasons. It
has no structure, and `atoms.3` becomes `atoms.O1` only through the structure the path was written
against. That structure can differ from node to node. And it is unversioned and idempotent
(`migrate.py:124-145`), so a digits-only label is indistinguishable from an old index. The module's
second repair can: `restore_declared_ranges` is structural, gated on the version a node was written
under, and applied per node at `RefinementTree.load` (`DECLARED_RANGE_READ_POINTS`,
`migrate.py:157-160`). Each node holds its own structure. Four cases need a decision beyond that:

1. A node whose action changed the atom list holds two numberings: its action's paths may name
   the parent's atoms.
2. `project.json`'s plan has no structure beside it; read it against the history head.
3. An `.rxt` is parsed against the live model (`textdoc.parse`), which has the structure.
4. `events.jsonl` sits outside `READ_POINTS` on purpose (display-only, `migrate.py:58-64`), and a
   result's JSON records a finished fit. Both can stay as written.

**The two remedies, and a third from practice.**

- **(A) Label dot-paths.** A path names the atom, so holes 1 and 3 and the no-`edit()` route close
  by construction, with no crossing point to miss. It retires the atom half of the renumbering
  (`twins.atom_moves`, `carry_restraints`, `_renumber_atoms`) and of `_SeriesNumbering`. Cost: the
  106 builders, 27 parsers and 7 front-end parsers above, about a thousand test lines, four
  format bumps (history schema, project, `.rxt`, recovery) with the structural migration, and a
  label-syntax rule that refuses labels a CIF allows, so every reader that builds atoms needs a
  rename with a `Diagnostic`. Hole 2 stays open.
- **(B) Index dot-paths with renumbering, stored references on labels.** The restraints move to
  labels; their migration is the cheapest of anything here, since a `mode="before"` validator can
  read the sibling `atoms` list in the same phase. Holds, ties, the free set and plan globs are
  dot-paths themselves, so keeping the table on indices while they hold labels means two spellings
  and a translation at every boundary; in practice (B) keeps them on indices, renumbered. Hole 1
  closes if `edit()` compares against a label snapshot of the last accepted state rather than
  `self.structure` (`numbering_moves` already accepts a `CoordinateSnapshot`, `twins.py:578`). The
  no-`edit()` route closes only if that comparison runs at every table build. Hole 3 needs saved
  plans renumbered at each edit too. The class stays open: each new register of atom paths owes
  its own renumbering, the shape of WP-1441's absences.
- **(C) GSAS-II's hidden stable id** (`docs/practice.md` § Naming an atom). Not proposed: it adds
  an invisible key beside the visible one the user already writes.

**Settled, and the question left.** Neither remedy closes the class at comparable cost: (A)
closes it by construction at the cost above; (B) closes the three known routes at a fraction of
it and leaves the class open. The choice is a stored-format change, so it goes to Yue as the
brief below rather than being settled here. Whichever way it goes, three tasks are needed and
can start now: labels unique per phase at construction, the decision for duplicate labels at
read, and the seven restraint kinds on labels.

> **For Yue.** Label dot-paths (A) close the class by construction and cost about 140 code
> sites, about a thousand test lines and four format bumps with a per-node structural migration.
> Renumbering with restraints on labels (B) closes the three known routes at a fraction of that,
> and every new register of atom paths will owe renumbering. Which? Recommendation: (A), landed
> in two steps: restraints on labels and uniqueness first (needed under either), then the paths.
> If (A): are labels holding `.`, `*`, `?`, `[`, `]` or only digits renamed at read with a
> `Diagnostic`, or refused? And may `events.jsonl` and a result's JSON stay in the old spelling?

*2026-11-23:* the choice between (A) and (B) stays with Yue, as a stored-format change. One
sub-call is settled. If (A) is chosen, `events.jsonl` keeps the old spelling, since
`schemas/migrate.py:56-70` leaves its reader outside `READ_POINTS` on purpose. A result's JSON goes
with Yue's call. Settled by Claude under DESIGN.md Rule 5 Convention and that comment, 2026-11-23;
checked blind.

*2026-12-02:* **Ruled by Yue, 2026-12-02: (A), label dot-paths** (`phases.0.atoms.O1.biso`),
landed in the two steps recommended above. The uniqueness and restraint step is #1956. The
paths are tasks 4-7 below. Two sub-calls were settled by Claude under the recommendation Yue
accepted:
- A label holding `.`, `*`, `?`, `[` or `]`, or made only of digits, is renamed at read with a
  `Diagnostic` naming each rename. This follows how #1956 treats a repeated label from a file. A
  `Phase` built in python with such a label is refused, as one with a repeated label is.
  Alternative: refusing the file at read.
- A result's JSON keeps the old spelling, as `events.jsonl` does (the 2026-11-23 sub-call). A
  result is an answer already given, and `schemas/migrate.py` leaves `RefinementResult` outside
  `READ_POINTS` on purpose. Alternative: a fourth read point that migrates it like a project.

## Design: restraints on labels (task 4, first half, 2026-12-25)

Written before the code. Six of the seven kinds hold atoms: `BondRestraint`, `TetherRestraint`,
`AntiBumpRestraint` (`atom_i`, `atom_j`), `AngleRestraint` (`atom_i`, `atom_j` the vertex,
`atom_k`), `PlanarityRestraint` and `TorsionRestraint` (`atoms`). The seventh, `ValueRestraint`,
holds a dot-path. It moves with the dot-paths in the next leg, as do `LinearRestraint` and
`ExpressionRestraint`.

**Names and types.** The ruling: "labels for everything, and make sure they're unique" (Yue,
2026-11-09). The task as approved on 2026-12-11 (question 1, option a) reads "the seven restraint
kinds on labels (fields typed `str`, a `mode="before"` validator reading the sibling atom list for
old documents, the schema bump)". So the field names stay and the type changes: `int` to `str`,
`list[int]` to `list[str]`. No new public name.

| Where | Before | After |
|---|---|---|
| Python | `BondRestraint(atom_i=2, atom_j=4, target=1.54, sigma=0.01)` | `BondRestraint(atom_i="C1", atom_j="F1", target=1.54, sigma=0.01)` |
| Python | `TorsionRestraint(atoms=[0, 1, 2, 3], target_deg=180, sigma=1)` | `TorsionRestraint(atoms=["C1", "C2", "C3", "C4"], target_deg=180, sigma=1)` |
| Saved history (`history.jsonl`) | `"atom_i": 2, "atom_j": 4` | `"atom_i": "C1", "atom_j": "F1"` |
| Value restraint, every surface | `phases.0.atoms.2.occ` | unchanged; next leg |
| `project.json`, `.rxt` | hold no geometric restraint | unchanged, so neither format's version moves |
| GUI model editor | draws no geometric restraint; it carries them through a structure edit | carries labels; nothing visible changes |
| A result's `RestraintRow.atoms` | `[2, 4]` | `["C1", "F1"]` |

**Practice** (`docs/practice.md` § Naming an atom). TOPAS restrains by site name
(`Distance_Restrain`, `Angle_Restrain`, `Flatten`). GSAS-II's scripting `addDistRestraint` takes an
atom object, an index or a label. FullProf's soft distance constraints are lines after `NDIST`, and
a worked line on the SDPD mailing list (2004, msg00103) starts with the two atoms' labels; its
manual's own field table was not reached.

**An old file.** An atom field holding an integer can only be the old spelling, since a label is
text. `Phase` reads it against the `atoms` list of the same document and writes the label
(`schemas.structure._restraints_named_by_index`). The compiled rows hold the same indices as
before, so no fit moves. The read happens for every document, a stored history or a dict the caller
hands back, with one exception: an edit candidate, whose sender may count a list it is editing away
from, is refused.

Two old files need more:

- *Two atoms share a label and a restraint numbers one of them.* The repeat is renamed as a
  structure reader renames it (`O1` to `O1_2`), in memory only, and `ATOM_LABELS_RENAMED` says so
  once per history. A repeated label no restraint numbers stays as stored. Outside a stored
  document nothing would report the rename, so there the phase refuses the repeat as it always did.
- *A number past the end of the list.* It is kept as the text `index 7`, which no label can be, and
  `HISTORY_ATOM_REFERENCES_KEPT` names it. The next fit and the next edit refuse. The fit raised a
  bare `IndexError` before.

A saved `RefinementResult` holds no structure, so a `RestraintRow.atoms` of integers stays integers.

**An index from a caller.** `BondRestraint(atom_i=2, ...)` raises where it is built. The message
says that a restraint names its atom by label and shows `phase.atoms[2].label`.

**A removed or renamed atom.** Removed by `Refinement.edit`: the restraint is dropped with a
warning, as today (§ Tasks, "The GUI upload and `edit()` agree"). Renamed in place: the restraint
follows its atom, and a warning now says so. Its label gone while another atom arrives: the edit is
refused, since a rename and a removal read the same there, and the message asks for one change per
edit.

**What the next leg finds.** `Phase.atoms` order still carries `ValueRestraint.path`, the paths of
`Structure.restraints`, ties, plan globs and dot-paths. `twins.carry_restraints` renumbers the first
two alone. An edit that takes the label of a tied atom, or of one a
`ValueRestraint` names, away beside an arrival still drops the tie or restraint with a warning. It
should be refused the same way. (2026-12-28: it is, § Design: which old atom a new one is.)

## Design: paths on labels (tasks 4 and 5, second half, 2026-12-25)

Written before the code. The form is the ruling's own: `phases.0.atoms.O1.biso` (Yue,
2026-12-02). Everything after the label is spelled as it was (`dof.0`, `adp.1`,
`moment.dof0`). The phase stays an index (§ Non-goals).

**Size**, re-counted on `3ebc46309a`, since the November counts have grown:

| What | Lines |
|---|---|
| `src` lines that build an atom path from an index | 143 in 38 files |
| `src` lines that read an index back out of one | about 90 in 25 files: 25 regexes, the rest `split(".")` |
| Tests holding an index path | 1654 in 175 files, 158 of them built in an f-string |
| Docs, examples, tutorials, skill | about 125 in 38 files |
| GUI front end | 40 in 11 source files, about 150 in its tests |

That is three legs. Each merges alone.

1. **One authority, the index still in the path** (built 2026-12-25). One module builds and reads
   every atom path. No other place in `src` spells one, and a test holds that. Nothing a user sees
   moves.
2. **The switch.** The authority writes the label. Stored documents migrate at read, the formats
   bump, and the tests, docs, examples, skill and GUI move with it. This is one change, since two
   forms would otherwise stand side by side.
3. **What the switch makes dead goes** (2026-12-25). The atom half of `twins`' renumbering and of
   `_SeriesNumbering`. The refusal of an edit that takes a named label away beside an arrival
   was listed here and is not dead: a label gone beside a new one is still a rename or a
   removal, and the labels cannot say which.

**The authority.** `src/rietx/_atom_paths.py`, private, as `_nearmiss.py` is. It imports nothing
from the package, so `schemas` can use it. A builder takes the atom list and the place, never the
place alone, so leg 2 respells a path by changing `segment` and `place` alone.
`tests/test_atom_paths.py` tests that: it swaps the two for their label forms and refits PbSO₄ with
a tie, a hold, a value restraint and a bond. Every value, esd and the Rwp are the same bits.

**The hot loop.** A compiled model keeps indices. The forward model looks values up by path, so
each phase carries its atoms' path bases (`CompiledPhase.atom_bases`), built once where a stage
compiles.

**What a reader sees after leg 2.** A row is 0.9 characters longer on average, and at most 3 (300
sites in the committed CIFs: a label averages 2.4 characters, an index 1.5). The GUI's parameter
tree already shows the label and never the path. Tables, `.rxt` rows and a report's paths change
spelling and keep their order.

**Settled for leg 2**, by Claude under the grounds named. A `decision-check` agent saw the evidence
without the picks and chose the same option on all six.

1. *An index a caller writes* is refused before any work, and the message names the label path. That
   covers a literal and a glob whose atom segment is all digits. Grounds: Design Rule 4, and the
   ruling of 2026-11-23 on `hist.` ("Rename, with refusal"). Alternative: read it as the atom now at
   that place. Its edges: a plan refuses only where the index has an atom to name, and past the end
   keeps `STAGE_PATH_UNKNOWN`. `result.parameter(path)` on a saved result matches that result's own
   rows first. A lone `ValueRestraint` cannot know the label, so its message shows
   `phase.atoms[3].label`. `phases.*.atoms.3.biso` lists each phase's label.
2. *A stored glob that mixes digits and wildcards* (`atoms.1*`) is matched against the old index
   paths of its own structure. It stays where the atoms are the same, and becomes one glob per atom
   where they differ. Match the whole glob, since `*` crosses dots. A node's action reads its
   parent's numbering, its state its own, and `TreeHeader.plan` the root's. Grounds: a saved plan
   means what it meant. Alternative: refuse it at load.
3. *`plans.json`* has no structure to read an index against, so an entry is translated when it is
   loaded into a project (`gui/session.py`, `plan_put`). `save()` rewrites each entry under the
   current version, so a mixed glob needs a mark per entry. Alternative: refuse old plans.
4. *A plan in `project.json`* is read against the history's head, after `from_node` in
   `Project.open`. It changes in memory, and `_saved` stays the bytes on disk. Alternative: the root.
5. *A stored label that cannot be a segment, or repeats,* is renamed at read (Yue, 2026-12-11). The
   rename reaches rigid bodies (`atoms`, `riding`, a torsion's `axis` and `moves`, a Z-matrix's
   `atom`) and restraints. It runs before the site-twin merge and reuses the parent node's rename.
6. *A stored index past the list* stays as written and is named in `HISTORY_ATOM_REFERENCES_KEPT`,
   whose text gains the case. It does not stop a fit. Alternative: `index 7`, which a `.rxt` row
   splits on its space.

**Two formats the 2026-12-11 approval did not name.** Approved 2026-12-26: Yue, "15. yes", to "May the
files that hold saved plans and saved series get a new format version?" The 2026-12-11 approval covered the history,
project, `.rxt` and GUI-recovery formats. The saved plans (`plans.json`) and a saved series
(`series.json` and `run.json`, whose `carry`, `held` and `plan` hold globs) came later.

Each format goes from `"1"` to `"2"`, and a `"1"` file is still read. An entry of `plans.json`
gains `counts_atoms`, true for one a `"1"` file held, since only the project it is loaded into
says which atom a place is. `series.json` is read against the project's head and `run.json`
against the models that run fitted. Neither format is in a release.

**Found while building leg 2** (2026-12-25), each fixed there.

- *A file read against the head goes stale at the next step.* `project.json` counted the atoms
  of the step the project stood at, and opening writes nothing. An edit that reorders atoms,
  then a reopen with no save between, read the plan against the new order. So the file is
  written on labels before the first step this build appends
  (`RefinementTree._before_append`, `Project._write_as_read`). Settings nobody saved stay unsaved.
- *A project opened and saved kept format 1.7*, so its label globs were read as counted ones at
  the next open. `Project.open` now sets the version of the document it holds.
- *A rename changes the paths of the atom it renames.* An edit typed in the GUI while a rename is
  on its way follows its atom (`Params.svelte`, `follow`).

## Design: which old atom a new one is (2026-12-28)

An edit hands rietx a whole new atom list. Where a label is gone and another has arrived, the package has to
say whether the atom was renamed or replaced. It used the place in the list: with the list's length unchanged,
the missing and the arrived label at one place were one atom. That put a reference on the wrong atom. Rename
O5 to X9, remove O4 and append Pb9, and Pb9 stands where O5 stood: a bond restraint, a tie and every
restraint on a path moved to Pb9.

**The rule.** An atom is renamed when an arrived atom holds exactly what the missing one held, the label
apart (`twins._renamed`). Species, coordinates, occupancy, displacement, their bounds and their fix or refine
settings all count, and the comparison is exact. Two missing or two arrived atoms that hold the same name
neither. So nothing is matched on being near in position or in occupancy.

| The edit, with O5 named by a reference | What each kind of reference does |
|---|---|
| O5 renamed, with any atom added, removed or moved beside it, and no other atom takes the label O5 | follows, and a warning says so |
| O5 removed, nothing added | dropped, and a warning says so |
| O5 gone, and an atom arrives that is not O5 unchanged | the edit is refused, and the message names both |
| the labels O3 and O5 traded, or O5 renamed while O4 takes the label O5 | stays with the label O5, and nothing says so |
| O5 renamed or removed in `ref.structure` itself, then `edit()`, `fit()` or `run_stage()` | refused |

"Each kind" is the six geometric restraints, a value, a linear and a formula restraint, and a tie as target,
as source or in a formula.

**What an edit loses.** With O5 named by a reference, these went through before and are refused now. Each needs
a second call, or the reference taken off first.
- O5 gets a new label and any other change at once: a value, a species, a refine setting. The reference followed.
- O5 gets a new label on a structure kept from before the fit, whose values the fit has since moved. The reference
  followed. The message says to work on a copy of the working structure.
- Another atom under a new label takes O5's place. The reference moved to it.
- O5 is removed and an atom is added. A tie or a restraint on a path was dropped with a warning.
- A model with other labels replaces the phase. The same, or the reference moved by place where the count was equal.
- `fit` or `run_stage` with a tie on an atom taken out of `ref.structure` in place. It ran without the tie.
- An edit renames an atom and also moves it onto its special position, and an `op_index` on it then names no
  operation, or another. It was accepted. Without the rename it was refused already.

**Three callers know more than the atoms do.** The GUI's Apply can send a new label and a new species for one
atom together, so it states its renames (`Phase._atoms_renamed`, private and never stored). A cell put in
place of a model holds a placeholder atom, which is no atom's new name, so its ties are dropped with a
warning, as before. A series compares a `prepare` hook's result with the structure the hook was given and not
with the declared one, whose values a fit has since moved.

**Settled by Claude,** each checked blind by a `decision-check` agent that picked the same.
1. *Exact contents identify a renamed atom.* Grounds: Design Rule 1, first kind, since no competent refiner
   would read it otherwise. Alternatives: refuse every rename beside an arrival; match on position.
2. *Every kind refuses where the atom cannot be told.* Grounds: § Design (restraints on labels) already said
   so. WP-2382 built the same refusal for a list entry, argued from fixed parameters. Alternative: drop every kind with a
   warning.
3. *A new label and a changed value on one atom, in one Python edit, refuses.* Alternative: go by the place
   in the list where the length is unchanged. The place put references on a wrong atom.
4. *Traded labels stay with the label.* Grounds: Yue, 2026-11-09, "labels for everything".
5. *A fit refuses a tie on an atom the list lost in place.* It ran without the tie and warned. Grounds: a
   restraint in the same state already refused the fit. A lean, since a script that ignored the warning now
   stops. `parameters()` still skips such a tie with a warning.

**Not generalised.** Where the values differ because a fit moved them, contents cannot match, so a series'
carry between patterns and a history step applied to another state still use label, then place. Phases are
matched by name (§ Non-goals): renaming phase B beside adding C drops the ties on B with a warning, and
putting C in B's place leaves them on `phases.1` in silence. A fit whose last phase was removed in place still
skips a tie on that phase, with a warning.

## Non-goals

- Phase keys. Phases are matched by name where unique (WP-1991), and `phases.0` stays an index
  unless the assessment shows the same defect there.
- Restraints in a joint fit: WP-1995.
- WP-1965's "subset by condition, or by label", a parametric equation's glob over atoms. It reads
  the same labels and should reuse whatever path form lands here.

## Tasks

Yue ruled (A) on 2026-12-02. Tasks 4-7 (every reference by label, migration at read, the format
bumps and the renumbering record) and the path-segment task no longer wait on anything.

- [x] **Assess the remedy.** (2026-11-16, #1625: § Findings; not clear at comparable cost, so
      the brief for Yue closes that section.) Compare (A) label dot-paths against (B) index dot-paths with
      renumbering and only stored references on labels. For each, measure what it touches (the
      list in Context, with counts), what the migration at read needs (above all whether
      `migrate.py`'s textual rename can carry it), and which of WP-2121's three holes it closes.
      Check TOPAS's and GSAS-II's manuals and save the survey to `docs/practice.md`. Settle it if
      one remedy closes the class at comparable cost. Bring it to Yue only if it is not clear,
      as a full brief.
- [x] **Labels unique per phase, at construction.** (2026-12-02, #1956: `Phase._labels_are_unique`;
      a stored history skips it and says so as `HISTORY_ATOM_REFERENCES_KEPT`.) A `Phase` with a
      repeated label is refused, naming the labels, as `sequential._refuse_duplicate_names` does
      today.
- [x] **A label that cannot be a path segment** (`.`, `*`, `?`, `[`, `]`, or digits only) is refused
      at construction, as a repeated one is, and renamed at read with a `Diagnostic` naming each
      rename. Split from the task above on 2026-12-02; unblocked by the (A) ruling the same day
      (§ Findings, 2026-12-02). (2026-12-11: `structure.label_segment_fault`, an empty label
      included; `twins.renamed_labels` for the five readers and the recipe, a CIF renaming in
      every loop that names the label; `ATOM_LABELS_RENAMED` widened.) (2026-12-20: the
      allow-list of question 2, `structure.LABEL_ALLOWED_CHARACTERS`, replaces the refuse-list;
      `_label_stem` writes `_` for each other character.)
- [x] **Labels unique per phase, at read.** (2026-12-02, #1956: renamed with
      `ATOM_LABELS_RENAMED` by `.gpx`, `.EXP`, `.pcr`, `.inp` and CIF; a CIF whose aniso or
      moment loop names a repeated label is refused; a recipe repeating a JSON key is refused.)
      For each reader that builds atoms (CIF, the foreign
      project formats, the GSAS-II `.gpx`), decide by name what a duplicate label does: refused
      naming the file and the labels, or renamed with a `Diagnostic` naming each rename. Never a
      silent rename.
- [x] **Every atom reference by label.** Restraints of all seven kinds, ties, holds, plan and
      stage globs, and whatever the assessment adds. Rigid bodies already comply.
      (2026-12-25: the six geometric restraint kinds, § Design. The seventh, `ValueRestraint`,
      holds a dot-path and moves with the ties, holds, globs and paths.)
      Split into three legs in § Design: paths on labels:
  - [x] **One module builds and reads an atom's path**, the index still in it. (2026-12-25,
        `rietx._atom_paths`, held by `tests/test_atom_paths.py`.)
  - [x] **The switch to the label**, with the migration, the format bumps, the tests, docs, skill
        and GUI below, in one change. An index a caller writes is refused. (2026-12-25.)
  - [x] **The renumbering the switch makes dead goes.** (2026-12-25.)
  - [x] **What names a lost atom by a path refuses the edit, as a bond does.** (2026-12-28,
        `twins.unplaced_atoms`, § Design: which old atom a new one is. An atom that is otherwise unchanged
        keeps its references, so most such edits no longer refuse at all.)
- [x] **Migration at read.** Every old index-keyed file opens: projects, histories, saved plans,
      `.rxt`. A test opens a project saved before the change and fits from its head.
      (2026-12-25: histories and structure documents whose geometric restraints hold integers,
      `Phase._restraints_by_label`. Then every path: `schemas.migrate.AtomNumbering`, and
      `tests/test_stored_atom_places.py` opens a project 1.14.0 wrote.)
- [x] **Stored-format version bump** on each format touched, with the bump comment that is the
      changelog, and the change staged in the release record and notes on the day it lands.
      (2026-12-25: history, project 1.8, `.rxt` 2 and GUI recovery 2. 2026-12-26: saved plans
      and saved series, § Design.)
- [x] **The renumbering record** for whatever keeps an index (Context, folded from WP-2121).
      (2026-12-25: a phase keeps its index. An edit that removes phase 0 carries a tie on phase 1
      to `phases.0` without a word. A renamed atom's tie follows it in silence too.)
      (2026-12-26: one warning from `Refinement.edit`, `twins.constraints_followed_message`.)
- [x] **Construction checks every atom a restraint names**, and a saved history holding a bad
      reference opens with a warning (Context). (2026-12-02, #1956: all seven kinds, the
      `ValueRestraint` path at `Structure`; `HISTORY_ATOM_REFERENCES_KEPT` on load.)
- [x] **The GUI upload and `edit()` agree** on a removed restrained atom. Split from the task
      above on 2026-12-02 and still open: see the 2026-12-02 handover entry. (2026-12-11:
      `PATCH /api/structure` validates under `schemas.common.EDIT_CANDIDATE`, which leaves the
      restraint indices to `edit()`'s check after the carry.)
- [x] **`op_index` re-read** when an edit moves a restrained atom onto or off a special
      position, or a refusal that names the restraint. (2026-12-11: the refusal,
      `twins.restraint_images_moved`, called by `Refinement.edit` after the carry.)
- [x] **An atom may be labelled `cell`, `texture` or `microstrain`.** (2026-12-28.) Settled by Claude under
      Yue's ruling of 2026-12-11, whose words are that a label is ASCII letters, digits and `_`, not digits only and
      not empty. These three pass it. No real file with such a label is known, and the blind check of 2026-12-26 would leave them. The
      alternative was to refuse the three words and rename such an atom at read, which adds to that ruling.
      *What stays:* `ref.set_vary("phases.*.cell.*")` on PbSO₄ with Pb1 renamed `cell` frees the three cell edges and
      also that atom's x, z, occupancy and Biso, since a `*` crosses dots. A shipped plan does the same at its cell
      step. One real file with such a label would reopen this.
- [x] Tests: a reorder, an insertion and a removal through each reference kind, an in-place
      mutation of `ref.structure`, a literal-index plan glob, a duplicate label at construction
      and at read, an old project opening. (`tests/test_atom_paths.py`.)
- [x] Skill: the path form an agent writes in a plan, tie or hold, if it changes; the uniqueness
      refusal's suggestion carries the rest.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_restraint_renumbering.py tests/test_site_twins_merged.py tests/test_restraints.py tests/test_sequential.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
npm --prefix gui test
.venv/bin/python -m ruff check src tests examples
```

## References

- WP-1991 (#1264, #1360) and WP-2121 (#1463): the renumbering this WP replaces or completes.
- `docs/DESIGN.md` § Rules, rules 1 and 4.

## Handover log

- **2026-12-29** (PR #2702) — a text document that rietx 1.14.0 wrote, applied with no edit, now leaves the project as it is. It
  could swap the plan, tick background terms or be refused. *Settled by Claude under `gui/CLAUDE.md`'s rule that an untouched
  document emits no verbs, after a blind check by Claude.*
  - **The plan (same pick).** Stage lines equal to the project's plan keep it where a preset's name no longer fits, and a message
    says so at a check and at Apply. The window sends no Apply for a text that changes nothing, and it checks at every pause in
    typing, so the Console says a sentence once while it stands. A changed preset and a name
    typed over `custom` leave the same text. In an `rxt 1` file this holds where the plan is another live preset too. In
    `rxt 2` it cannot, since a name typed over a live preset reads the same and must switch. That is left: a later release whose
    preset takes over another's old stages would switch, and the check shows the plan as a change. Alternative: a table of each
    release's presets.
  - **`@` and `held` in an `rxt 1` file (the check disagreed, and its way was taken).** They are not read, and one message says
    where they differ. The first version compared them with the flags 1.14.0 stored, read from the log. *Measured:* 1.14.0 ran the
    same fit, bit for bit, with `@` added, with it taken away, or untouched, though its `run_stage` did read the flags. Here an
    added `@` on the zero shift makes the next fit refuse the plan. The log keeps 1.14.0's flags after a reopen, an edit and a fit
    here, but `RefinementTree.save` to another path drops them. An `@` taken off a project that was never fitted was lost without
    a word. That last one decided it.
  - A moment angle within 1e-12 is no edit.
  - Found by this work's own test: four presets handed out one roughness stage, and two of them one `extra_components` stage, for
    the whole process, so an edit reached every later fit. Each call now builds its own (`staged._own`). A plan object passed to
    `resolve_plan` is still returned as it is, which a test pins.
  *Measured:* 1.14.0's document at all 252 steps of 33 projects. On main 129 asked for a change and 19 were refused. Now 16
  differ, all in one project, where a checkout to a Le Bail step sets the project's mode here and did not in 1.14.0. Saved at the
  first of those steps and reopened, it asks for nothing. *Left:* a plan that numbers atoms, in a document from before the atom
  list was reordered, is read by the numbers of the open list. A document with esd annotations is refused on a reopened project,
  as in 1.14.0.

- **2026-12-28** — renaming an atom no longer costs it its ties. A person can now rename one atom and add, remove or
  move others in the same change, and every tie and restraint stays on the right atom. Before, such a change could drop a tie, stop on a bond, or in one
  case move the constraint to a different atom without saying so. Where a change does not say which new atom is the old one, rietx
  stops and asks for one change at a time. Some changes that went through before stop there now. This was the last gap, so the work is closed.

  *Done.* § Design: which old atom a new one is has the rule, the calls and the list of what an edit loses. An atom unchanged but for
  its label is the same atom (`twins._renamed`). `twins.unplaced_atoms` lists the atoms an edit leaves open, and every kind of reference to one
  refuses the edit. `fit`, `run_stage` and `edit` refuse a tie on an atom taken out of the list in place.

  *Measured* (Windows 11, `[dev]`, Python 3.12, no jax), on main at `9d93fe024a` merged in. Fast suite: 28540 passed, 655 skipped, 30 xfailed. Main's own count was not measured here.
  Slow rows of the files on history, series, constraints and rigid bodies: 74 passed in 17 files, none failed or skipped. The full suite did not run. `tests.reader_output`: unchanged, exit 0.
  Thirteen tests are new, 3.55 s together on this machine, and one was renamed.
  Fifteen ordinary edits, each after a fit of PbSO₄ and with five kinds of reference on O5, were run on main and on this branch.
  A rename, a rename beside a new atom or a new phase, a moved atom, another atom under the same label, a new value on every atom, the
  model through JSON or a CIF: all are accepted, and the fit, a checkout of the step before and a second fit all run. Seven are refused that main took.
  They are in § Design's list.

  *Review.* `/code-review high --fix` found one defect, fixed: an edit that renamed an atom and moved it onto its special
  position skipped the check of a restraint's `op_index`. An earlier pass of this review was cut off, and its fixes are in the first two commits.
  The refusal now says when an atom counts as renamed. Without that, a user who renamed one atom on a structure kept from before the fit
  was told to make one change per edit.

  *Generality*, as the `generality-review` agent wrote it on the first commit. Answers: gap B is fixed (the rename is
  read before the edit moves a site) and tested. Gap A follows Yue's ruling of 2026-11-09, and the table, the release note
  and a test now state it. The wrong citation in item 2 is corrected. A phase taken out in place is under "Not generalised".

  None of the three has a table row, a tier or a stated threshold. My `holds` therefore approves nothing by itself: each is an action, and those are the maintainer's. I read code and ran nothing. Paths are under the worktree; "WP" is `docs/wp/2140-every-atom-is-named-by-its-unique-label.md`.

  #### 1. An atom unchanged but for its label is that atom renamed (`twins._renamed`, `_matched_atoms`)

  **weak**: the case for acting is much stronger and the rule should stay, but its stated reach is wider than the code in two cases.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1 Decides | "An atom is renamed when an arrived atom holds exactly what the missing one held, the label apart" (WP § Design: which old atom a new one is) | It moves the caller's ties (one parameter follows another) and restraints to a new label. | clear |
  | 2 Ambiguity | "Design Rule 1, first kind" (WP, Settled 1) | Agrees. Exact equality leaves one reading, and two equal candidates match neither. | holds |
  | 3 Against | "no competent refiner would read it otherwise" | No dissenter found on the rule itself. **Gap A, a chain of renames:** in one edit O5 becomes X9 and O4 becomes O5. A reference to O5 stays on the label, so it now sits on the old O4, with no warning. X9 holds all that O5 held. The author's table states only the two-label trade. Its first row, and the release note's "whatever else the edit adds, removes or moves", promise that O5's reference follows. Renumbering labels in a run is ordinary work. Keeping the label fits the "labels for everything" ruling; the silence does not fit the text. **Gap B, a plain rename refused:** `edit` moves near-special sites onto their special position (`refine.py:5461`) before it compares atoms (`:5471`). A fit writes coordinates back without that move (`_write_back`). If a fit left a full-occupancy atom within 5e-4 of a special position, renaming it changes its contents too. A referenced atom is then refused with "Make one change per edit", though the caller made one. | gaps |
  | 4 For | "The place put references on a wrong atom": rename O5, remove O4, append Pb9, and a bond, a tie and path restraints moved to Pb9 | Strong: a silent wrong constraint is removed. Seven reference types times five edits are tested (`tests/test_restraint_renumbering.py`). | strong |
  | 5 Tier | none given | Tier 1 (arithmetic) fits. `docs/practice.md` § Naming an atom: GSAS-II keeps stored constraints on hidden ids through renumbering; TOPAS restrains by site name. Neither covers matching by contents. | holds |
  | 6 Evidence | PbSO₄, synthetic edits | No threshold, so families do not apply. | n/a |
  | 7 Record | "a warning says so" | A python `UserWarning` names each. The history node keeps the resulting ties and labels, but no statement that a rename was inferred. | adequate |

  Smaller: "exactly" also covers the stored esd (`Parameter.stderr`) and unit, which the design's list omits. An atom rebuilt by hand from the refined values therefore does not match. That errs toward refusal.

  Would change the verdict to holds: a warning in the chain case, or text that states it; and the comparison made before the special-position move, with a test of a plain rename after such a fit.

  #### 2. An edit that may have renamed or removed a referenced atom is refused (`unplaced_atoms`, `refuse_unplaced`)

  **holds**: the case for refusing is stronger, though one cited ground does not support it.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1 Decides | "the edit is refused, and the message names both" | The caller must now split the edit, or release the reference first. | clear |
  | 2 Ambiguity | none given | Rule 1's "an input that leaves a choice open is surfaced", in its refuse form. | fits |
  | 3 Against | Alternative listed: "drop every kind with a warning" | A refiner who replaces O5 by split sites O5a and O5b, or swaps in a whole new model, means the old reference to go. GSAS-II drops a stored constraint whose item was deleted (`docs/practice.md` § Naming an atom, from its manual), but its hidden id tells it which atom went. rietx has no such id. | moderate |
  | 4 For | "dropping it could lose a constraint its caller still wants, and following the atom's place in the list put it on another atom" (`unplaced_atoms` docstring) | Strong. Bond-type restraints already refused, so this makes one behaviour of two. The cost is one extra call, not measured. | strong |
  | 5 Tier | "`docs/rulings.md` 2026-12-05 decided the same for a list entry" | **It did not.** That ruling says a parameter someone fixed is never freed later. The refusal for list entries was a runner's own work (WP-2382, entry of 2026-12-20), argued from holds (fixed parameters). A tie is not a hold. The 2026-11-22 trigger sends any widening of a ruling to him. The other ground, the earlier design text, stands and is enough. | correct the citation |
  | 6 Evidence | Four edits by seven reference types, PbSO₄ | No threshold. | n/a |
  | 7 Record | The raised `ValueError` | It names the atom, the arrivals, the reference and two remedies. It names only the first reference: releasing them one at a time costs one refusal each, while splitting the edit costs one. It does not name `untie`. | adequate |

  Would change the verdict: evidence that callers mostly replace atoms rather than rename them.

  #### 3. `edit`, `fit` and `run_stage` refuse a tie on an atom lost in place (`_refuse_ties_on_no_atom`)

  **holds**, as a lean: refusing is the stronger case, but it covers atoms only, and it stops fits that ran before.

  | Question | Author's answer | What I found | Verdict |
  |---|---|---|---|
  | 1 Decides | "It ran without the tie and warned" (WP, Settled 5) | The fit no longer runs. The caller must call `untie`, or make the change on a copy through `edit`. | clear |
  | 2 Ambiguity | "nothing says whether the atom was renamed or removed" (docstring) | Same as item 2: an open choice, surfaced. | fits |
  | 3 Against | "A lean, since a script that ignored the warning now stops" | A caller who deliberately deleted the tie's *target* loses nothing when the tie is skipped, so stopping gains nothing there. A project whose fit ran in that state may also have stored the dead tie. It should still open, and its next fit would refuse until `untie`. No test covers that. | moderate |
  | 4 For | "a restraint in the same state already refused the fit"; skipped, "the fit answered a model without a constraint its caller declared" | Strong where the atom was renamed, or was the tie's *source*: the target then has a freedom the caller had removed. The refusal comes before any work, and the message gives the exact `untie` call. | strong |
  | 5 Tier | none given | rietx convention (restraints refuse). No program was surveyed for this case. | thin, honest |
  | 6 Evidence | Seven reference types, renamed and removed, through all three calls | No threshold. | n/a |
  | 7 Record | `ValueError` | Clear. | holds |

  Sibling not covered: if a trailing *phase* was removed in place, the check skips the tie (`at.phase >= len(s.phases)`), and the fit still runs without it, with only the old warning. The same reasoning applies there. "Not generalised" in the WP covers phases at an edit, not at a fit. I did not check joint fits.

  For the maintainer: this changes what a plain `fit` does for any user in that state, and the WP lists it only under "Settled by Claude".

  Would change the verdict: a real script or saved project that relied on the skipped tie.

  *Gotchas.* An atom rebuilt by hand from printed values does not count as renamed, since the comparison is exact. A tie follows a phase
  by its name, and by its place where the name is new: put phase C where B stood, and a tie on B is on C. That is the older rule (§ Non-goals)
  and no WP is open for it.
  The slow suite on the branch was not dispatched: the shift lead starts it once the branch is synced.

  Next: nothing in this WP.

- **2026-12-28** — each kind of reference was checked again, to see whether this work could close. It cannot
  yet. A restraint, a tie, a fixed parameter or a plan stays on its atom whatever is added, removed or moved
  beside it, and no reference landed on a wrong atom. (Corrected the same day, in the entry above: one that
  renames, removes and adds atoms at once did.) One case still loses something: rename an atom and add
  another in the same edit, and a tie on the first atom is dropped. A warning says so. A bond restraint in the same
  place stops the edit and asks for one change at a time.

  This entry is bookkeeping, by a ghostshift runner (PR #2669). It changes no code.

  *Checked* at `6bf2962559`, on PbSO₄, by a script over the public calls. Every change was made through `edit` and
  again on `ref.structure` in place.

  | Reference | Reorder, insertion, removal of another atom |
  |---|---|
  | the seven restraint kinds | same atoms and same computed value, all 42 cases |
  | a tie, a tie to a named variable, a fixed row, a row set to refine | on its atom, all 6 changes each |
  | a stage naming three atoms, one of them fixed | frees the two others |
  | a rigid body | its four atoms stay where they were |
  | a project saved after a reorder and opened again | tie, fix and bond on their atoms |
  | a series: `held`, `carry`, and a tie from `constrain`, the second pattern reordered | same values in both patterns |
  | a joint fit: `per_pattern` and `held` | on the named atom |

  `tests/test_atom_paths.py` covers the linear and formula restraints. `tests/test_stored_atom_places.py`
  covers what 1.14.0 saved: a history, a plan, an `.rxt` and a recovery copy. With the four other files on restraints,
  twins and the matrix, 363 passed (Windows 11, `[dev]`, Python 3.12).

  A path that counts atoms (`phases.0.atoms.4.biso`) was tried in 14 calls, and each refuses it. They are a
  linear and a formula restraint, a tie and its source, `suggest`, a stage's `turn_off`, `result.parameter`, a series' `held`, `carry` and
  plan, and a joint fit's `per_pattern`, `shared` and `held`.

  *Not covered.* The page was not driven in a browser. A distortion-mode record holds one row per atom, in the
  list's order. `edit` moves the rows with their atoms. The one swap tried in place, Ta with O2 on NaTaO₃, is refused, with a
  message about coordinates that does not name the swap. That record is Mike's area.

  *Stale text seen, not changed here:* the opening docstring of `tests/test_restraint_renumbering.py`, and
  `_restraint`'s, still say that a `ValueRestraint` numbers its atom.

  *Review.* `/code-review` was skipped, since only prose changed.

  Next: the refusal, in `crystallography.twins` for the restraints and in `Refinement.edit` for a tie. Then Yue's
  answer on the three words, and the WP closes.

- **2026-12-26** — Yue's answers to the decision page, built on `yue-answers-1226` by a ghostshift runner. No PR.
  *His words:* "1a. good. b. fine. c. fine. 2. yes 3. yes 4. yes 5. yes 7. yes 8. yes 9. looks reasonable but double check for
  agent ambiguity first. 10 yes to all 15. yes", later "yes to removals", "6. show", "Yes, allow B" and "12a, it's fine."
  *Where each is recorded:* 2 in WP-2211 and WP-1990; 3 and 4 in WP-2006 and WP-2418; 5 in WP-2005; 6 in WP-2004 and WP-2208; 7 in WP-2424;
  8 in WP-2369; 9 in the WP of each name; 12 in WP-2418 and `docs/milestones/generality.md` § The rule; 13 in WP-2080; 15 in § Design here.
  *Recorded here:* (1a) a phase with a cell and no atoms shows none. (1b) The Report tab lists every peak left in the difference curve
  with its nearest reflection, and the count of leftover peaks is grey. (1c) The names `HISTORY_OTHER_CHANNELS` and
  `SeriesEntry.carried`. (10) The ring on the second run of a series' trend, the padlock of a group whose rows are all fixed, the axis titles of
  a saved picture and the wizard's monochromator angle.
  *Name changed:* `StepSettings` is now `RecordedModeAndPlan`, chosen by Claude as the other names were ("looks reasonable but double check for agent ambiguity first").
  It is a python type, and no file stores its name.
  *Not answered, so nothing changed:* 11, the four pieces of advice in the guides and the brucite figure. 14, undoing a start value that raised χ².

- **2026-12-26** — stack 23: what an import leaves out, the facts a file states, and the unmatched-peak count joined on
  stack 22, by a ghostshift runner on `stack/2026-12-26-c4aacd-23`. No PR. Each branch's own entry is in the WP it worked on
  (1314, 1911, 2007, 2425).
  *Where they met:* the table of TOPAS constructs held `Variable_Divergence_Intensity` as a term rietx has no counterpart for, and
  `Variable_Divergence` as a peak shape that changes no intensity. Both have a row now that names `geometry.divergence_slit`.
  A second `generality-review` of WP-2425 failed two rows, and both warnings now rest on a tube's line (WP-2425 § Decisions).
  `Sent0` and `PSD` of a `.pcr` are named by the import's own message alone. The rule on import losses left
  `src/rietx/io/CLAUDE.md` for the docstring of `io/projects/import_loss.py`, which brings the rulebook under its limit.
  *Waits on Yue:* the names of the five new codes, the wizard's monochromator box, and the briefs of WP-1911 and WP-2425.
  *Waits on Mike:* the position error and the lattice symmetries near 90° (WP-2007).

- **2026-12-26** — stack 22: the TOPAS and FullProf work, the closing batch, the counting times and the automatic slit joined
  on stack 21, by a ghostshift runner on `stack/2026-12-26-c4aacd-22`. No PR. Each branch's own entry is in the WP it worked on
  (1911, 1941, 1949, 2006, 2012, 2073 to 2075, 2326, 2382, 2394, 2402, 2424 and this one). `main` with PR #2646 is in.
  *Where they met:* the table of what each project writer does with every instrument field did not hold
  `Geometry.divergence_slit`. All five writers name it or refuse it, and the table says so now. Two branches had fixed the
  case-blind glob in `report/layer2.py` and the sizes in the calibration guide, with the same result.
  *Waits on Yue:* the automatic slit's names and who sets it (WP-2424), and the items of WP-1911, WP-2073 and WP-2326 listed in their entries. To drop the slit
  setting, revert `706edc17d1`, `e7a485640d` and `e12a9e9ed8`, in that order. The readers' report of the slit stays, and its
  advice is then to divide the data by sin θ. The reverts apply cleanly, and the tree's checks pass without the three.

- **2026-12-26** — an edit says which constraints changed path, by a ghostshift runner on `closing-1226`. No PR.
  *Done:* deleting phase 0 moved a tie, a `ValueRestraint` and a structure-level restraint on phase 1 to
  `phases.0`, correctly and in silence. `Refinement.edit` now gives one `UserWarning` that lists each with its
  old and new path. It covers a renamed atom's tie too, and a tie on a list entry whose number changed. A series'
  `prepare` hook says the same for its restraints. Tests: `tests/test_restraint_renumbering.py`.
  *Settled by Claude*, checked blind (decision-check picked the same on both). (1) A `UserWarning`, where the
  2026-11-09 text said a `Diagnostic`. The same verb already warns this way for a dropped tie, a dropped
  restraint and a restraint on a renamed atom, and the GUI shows those sentences. A new code would need a name
  from Yue and says nothing more. (2) A fix is not listed. Since WP-2341 it is the parameter's own setting and
  needs no renumbering, and a model can hold dozens.
  *Open then:* the version steps of saved plans and saved series, approved later that day.

- **2026-12-26** — stack 21: five branches of fixes joined on the label paths, by a ghostshift runner on
  `stack/2026-12-26-c4aacd-21`. No PR. Each branch's own entry is in the WP it worked on (1131, 1933, 1947, 2003 to 2006, 2008, 2073, 2103,
  2115, 2243, 2378, 2385 and this one).
  *Where they met:* the new tests, documents and examples name atoms by label. The stopped-run test sent `restart`, a key the GUI's server has
  refused since stack 19; no page sends it. A run stopped partway reports only the rows its finished stages freed as "already
  refined". A suggestion on a row the person fixed is active in `report(plan=)`, and the GUI shows it without its Apply button, with the
  row's own reason. One help sentence of the series failed the prose lint.
  A series of one phase lists no gap between its walks' weight fractions, which are 100 % by definition (settled by Claude; the
  alternative is a row of zeros a pattern). `layer2` matches a suggestion's glob with `fnmatchcase`, since `fnmatch.filter` read `FE1`
  as `Fe1` on Windows. Eight stored test files name their atoms by label now, and no number in them moved.
  *Waits on Yue:* the R_Bragg rule (`883ebe3c03`, WP-2005), and whether such a suggestion stays active (WP-2004). The files refused
  by their column heading, and the code for missing points (WP-2006). Restore waited too
  (the entry below). All answered on 2026-12-26.

- **2026-12-26** — a plan pattern that picks no atom says so, by a ghostshift runner on `hunt5-fixes-1225`. No PR.
  *Done:* `atoms.[0-3].biso` freed four atoms by place and nothing by label, and the fit ended in silence.
  `STAGE_PATH_UNKNOWN` now covers a pattern that picks a phase or an atom the model lacks (`_atom_paths.picked`).
  A test holds every glob of the shipped plans silent.
  *Open, for Yue:* an atom labelled `cell`, `texture` or `microstrain` is freed by a shipped plan's
  `phases.*.cell.*`, since a `*` crosses dots. Over the 10 presets those three words are all. By reading,
  `purposes.py`'s patterns add `rigid_bodies`, `distortion_modes` and `preferred_orientation`. No real file has such
  a label. The short fix refuses a phase's field names as labels, which adds to the ruling of 2026-12-11 on what a
  label may hold. The blind check would leave it.

- **2026-12-25** — merged into stack 20 beside the joint fit's new verbs, by a ghostshift runner on
  `stack/2026-12-25-c4aacd-20`. No PR.
  *Done:* what stacks 18 and 19 wrote by place is on labels (5 test files and one example).
  Three calls newer than the switch did not give the label for a counted atom. `JointRefinement.profile_interval`
  raised an `AttributeError` for any unknown path, `JointRefinement.untie` warned that a counted pattern matched
  nothing, and `predict_then_verify` said that the model has no such parameter. All three refuse it now.
  A stage pattern scoped to one pattern of a joint fit (`pattern.1.phases.0.atoms.O9.b*`) is reported too.
  *Settled by Claude,* checked by a `decision-check` agent that chose the same but had seen the choice in this file:
  a stage pattern over one atom its phase lacks is named by `STAGE_PATH_UNKNOWN` at `warning`, under Design Rule 4
  and the ruling of 2026-11-22 on reader output. Alternatives: stay silent, a field alone, refuse the plan, or rewrite the
  saved plan at the rename.
  *Generality* (the `generality-review` judge, four rows): the behaviour stands on each. `ATOM_LABELS_RENAMED` and
  `STAGE_PATH_UNKNOWN` were weak and `HISTORY_ATOM_REFERENCES_KEPT` failed as written, all for their words: the Jana reader
  was missing, "no phase has it" is "its phase lacks it", and a stored pattern that is left out was not stated. Fixed in the
  rows and the help. An old `phases.*.cell.*` is no longer left out where an atom is labelled `cell`. A test covers the note on a place past
  the end. The refusal of a counted atom holds.
  *Merged with it:* the Restore fix of `gui-server-1225` (`48e453927b`). Restore refused every step before an atom's
  rename. It is Make current now, and a step stores its mode and plan (`RefinementState.settings`).
  *Waits on Yue:* whether his ruling of 2026-12-24, that going back restores the previous state in full, covers the Restore
  button and the plan. That it does is Claude's reading, and it changes his answer of 2026-11-21, "both verbs" (WP-2211,
  Question 2). Built, not approved. (Answered 2026-12-26: "yes".)
  *Listed, not fixed:* `*` crosses a dot, so a preset's `phases.*.cell.*` also reaches the rows of an atom labelled `cell`.
  A plan written in code with `atoms.[0-3].biso` matches nothing and nothing says so; the release note does.

- **2026-12-25, five faults the third hunt found in the window** — by a ghostshift runner on branch
  `gui-server-1225`, off `label-cleanup-1225` (`b48253feea`). No PR.
  *Done, one commit each:*
  (1) Restore from a step before an atom was renamed was refused, since it compared the step with now by path. It is a
  `checkout` now, and compares nothing. A round trip is tested over a rename, an atom added, removed and
  replaced, a phase and a space group, through the API and the window. `RefinementState.settings` stores the
  mode and plan of a project's step, so the plan comes back with it (`Project._put_back`).
  (2) Deleting an atom dropped its ties and restraints, and only the server's stderr said so. Each route that edits
  the model answers with `warnings`, and `api.ts` tells the window what any answer warned.
  (3) After an applied edit the server said that no fit had been run. `_why_no_answer` names the last fit's
  step. The File menu and the Report tab say that sentence. An edit from the Text tab keeps the curve, by
  WP-2406's rule.
  (4) A stopped or failed run left the curve from before it. `GuiSession._work` draws the head where it moved.
  (5) Not every call the Console prints was Python: Windows paths, and a plan written as prose.
  `test_gui_console_python.py` reads the calls off the page's source and compiles each.
  *Settled by Claude under the ruling of 2026-12-24, asked of Yue:* that Restore moves the project there, and that the
  plan comes back. **Approved by Yue on 2026-12-26: "yes".** The maintainer answered "both verbs" on 2026-11-21
  ([WP-2211](2211-the-history-table.md), question 2): Restore loads values as pending edits, and Checkout moves the
  head at once. `48e453927b` changes what that answer settled. `Make current` went on 2026-12-26 with his answer.
  *Settled by Claude:* Compare values lists a renamed atom as gone and new, since no record says that it was a rename and
  a guess could join two atoms. Pending edits stay pending through a Restore, as through Make current. `...` stands for a
  plan or model in a printed call, and Copy writes the runnable form there.
  *Not covered:* a fit's own `UserWarning`s still reach stderr alone. They are raised on the worker thread, and
  catching them would hold Python's one filter list through the whole fit.
  *Gates* ([dev], Windows 11, cpython 3.12, worktree `.venv`, three workers. No full suite.) GUI server, history, project,
  manual and tree-wide files, slow rows in: 3987 passed. Its failures were one test that expected a warning on stderr, now
  changed, five that need a git checkout and pass in the tree, and the two of `test_gui_dist.py` on the committed page.
  44 more files that edit a model or go to a step, fast rows, with the server's again: 2646 passed, those two failed.
  The 27 browser files on a page built outside the tree: 260 passed, 10 skipped, 2 failed. Both, in
  `test_gui_agent_browser.py`, wait for the browser to lose focus, which headless Chromium here never reports.
  vitest: 1346 passed. `svelte-check`, CI's lint steps and Vale's errors are clean. The reader's output is unchanged.

- **2026-12-25** — the last of the three legs of label paths, by a ghostshift runner on branch
  `label-cleanup-1225`, off `727f9ed85a` (leg 2 without its last commit). No PR.
  *Done:* `twins.atom_moves` lists the atoms an edit renamed or removed and the phases it moved,
  and no other atom. A series reads a pattern's paths through the phase's number alone. The page's
  `withoutAtom` had no caller and is gone.
  *Kept, with the reason:* what reads old documents (`migrate.AtomNumbering`,
  `history/tree._paths_on_labels`, `Phase._restraints_by_label`, `_atom_paths.place_as_saved` and
  `as_saved`, `textdoc._on_labels`, `session._draft_on_labels`). What follows a phase's number, a
  coordinate direction's number (`dof.0`) or a list entry's. The refusal in § Design item 3.
  *Found and fixed:* (1) the page's Delete atom removed the atom at the row's place in the list it had
  drawn. Where the list had changed since, it deleted another atom. It finds the atom by label now.
  (2) A label assigned in place (`phase.atoms[4].label = "O3"`) runs no validator, so two atoms shared
  one path and an edit of it reached one of them. Every table refuses it now. (3) A stage's pattern
  over an atom that was renamed (`phases.0.atoms.O5.dof.*`) matched nothing without a word, and the
  coordinates stopped refining. `STAGE_PATH_UNKNOWN` names it. (4) `fnmatch.fnmatch` folds case on
  Windows, so an `.rxt` line over `O3` reached `o3` too. Four files used it, and a test keeps it out.
  *The reader-output check was blind.* The LaB6 fit prints no atom path, so leg 2's "unchanged" said
  nothing about the respelling. It now ends with the names of `result.parameters`, outside the budget.
  Against `aa284d55b7` that line alone differs: `atoms.0.biso` and `atoms.1.biso` became
  `atoms.La.biso` and `atoms.B.biso`, so it reads each tree.
  *Labels tried at the edges:* a dot, a space, a star, a bracket, a quote, digits only, an empty one, a
  unicode prime and a repeat are refused by the phase, `edit` and the GUI's rename, and a CIF reader
  renames each and says so. A 200-character label, `1e5`, `inf`, `cell`, `dof` and `x` pass every verb,
  a save, a reopen and an `.rxt` round trip.
  *Settled by Claude:* finding (3) warns and does not raise, as a missing literal does (Design Rule 4:
  "A pattern the caller passed that matches nothing warns"). Alternatives: rewrite the saved plan when
  an atom is renamed, or stay silent. It fires only where the pattern spells out the phase and the
  atom, so a preset's `phases.*.atoms.*` stays silent.
  *Listed, not fixed:* a CIF 2.0 file with an unquoted unicode prime in a label does not open, since
  gemmi reads it as a wrong number of values (the same before this WP). A rigid body's members do not
  follow a rename made through `edit`, which refuses it. An edit that takes a tied atom's label away
  beside an arrival drops the tie with a warning, where a geometric restraint is refused. Both as before.
  In `gui/src/lib/model.ts` and `table.ts` some helpers have no caller but their tests since the page
  was replaced (`atomRows`, `positionEdits`, `phaseFields`, `varyOfAll` and others).
  *Measured:* ([dev], Windows 11, cpython 3.12, worktree `.venv`, two to three workers. No full suite.)
  59 files on history, projects, migration, edits, ties, holds, restraints, bodies, series and the GUI server:
  2825 passed and 1 failed, whose expected record listed the atoms of a moved phase and now does not.
  Slow rows of those files, the distortion ones left out: 25 passed. The other 200 files that name an atom:
  11830 passed, 396 skipped, 28 xfailed and 4 failed. Two are `test_gui_dist.py`'s on the committed page, which
  main rebuilds. Two expected the TOPAS writer's words for a bad label, which the new refusal now
  comes before; their species half still reaches the writer. The failures outside
  `test_gui_dist.py` pass now. `npm --prefix gui test`: 1335 passed. `svelte-check` is clean. CI's lint steps
  pass, and Vale has no alert on a changed line.
  *The version steps of saved plans and saved series* waited on Yue then. (Approved 2026-12-26.)
  *Next:* the renumbering record (§ Tasks).

- **2026-12-25** — the switch, the second of three legs of label paths, by a ghostshift runner on
  branch `label-switch-1225`, off `aa284d55b7` (stack 17). No PR.
  *Done:* a parameter path names its atom by label: `phases.0.atoms.O1.biso`, where it was
  `phases.0.atoms.3.biso`. A path or a glob from a caller that counts atoms is refused before any
  work, and the message gives the label. Old histories, projects, `.rxt` files and GUI recovery
  copies are read onto labels (`schemas.migrate.AtomNumbering`). `tests/test_stored_atom_places.py`
  opens a project that 1.14.0 wrote and refits it to the same bits. The manual, the examples, the
  skill, the help keys, the release notes and the GUI follow.
  *Settled by Claude:* the six calls of § Design, built as written. Two more came up in the build.
  (1) `project.json` is put on labels before the first step this build appends, since it is read
  against the history's head (§ Design, Found). Alternative: write it when the project opens,
  against the rule that opening writes nothing. (2) `solve_magnetic` refuses a plan that counts
  atoms at the call. Each class's own fit refused it, so the answer read as every class refused.
  Alternative: leave it in each class's `refusal`.
  *Found by the tests and fixed:* the note on where a stationary moment angle points read its atom by
  number, so a fit of a phase in a magnetic cell would have raised (`report.magnetic`). The scan in
  `tests/test_atom_paths.py` had missed it and sees that form now.
  *Names that move with the path:* a sorted list of paths orders atoms by label. A
  `ParametricEquation` over a pattern of atoms names its members `B_La_biso`, once `B_0_biso`.
  *Measured:* ([dev], Windows 11, cpython 3.12, worktree `.venv`, three to four workers.)
  The whole fast suite: 25538 passed, 629 skipped, 35 xfailed and 32 failed. The page rows (26 browser
  rows and the two of `test_gui_dist.py`) fail on the committed page, which main rebuilds.
  `test_tutorials.py` waits for the two notebooks below. The rest were a manual page over its size cap, a test helper that
  could not read an annotated type and one respelled label. Each passes now, and so do
  `test_manual.py` and `test_manual_api.py` whole. Slow rows of the 46 touched files that have any: 240 passed,
  13 skipped, 5 xfailed. `npm --prefix gui test`: 1334 passed.
  The hash that pins the constant-wavelength parameter tables moved, and with each label put back to
  its place it is the old hash. `tests.reader_output` against `aa284d55b7`: unchanged. CI's lint
  steps and Vale pass. Over a scratch build of the page, all browser rows ran: 390 passed, 10 skipped
  and 2 failed (`test_gui_agent_browser.py`). Those two wait for the page to have the focus and fail
  on `aa284d55b7` too.
  *Limits:* a GUI recovery copy that holds an old Text draft comes back as a stale draft. A project
  written by an unreleased build of stack 17 with a value restraint refits in stages where it
  refitted warm. A `RefinementResult`, a `SeriesResult` and an `events.jsonl` written before keep
  their old names.
  *Not done:* the committed page (`gui/src` changed, so main rebuilds it), and the notebooks
  `02_simple_rietveld.ipynb` and `02b_steering_a_refinement.ipynb`, which `examples/tutorials/build.py`
  rebuilds.
  *Waited on Yue, approved 2026-12-26:* the version steps of saved plans and saved series (§ Design). They are this
  branch's last commit, which can be dropped alone.
  *Next:* leg 3. Delete what § Design lists as dead: the atom half of `twins`' renumbering and of
  `_SeriesNumbering`, and the refusal of an edit that takes a named label away beside an arrival.
  The renumbering record (§ Tasks) closes with it.

- **2026-12-25** — the first of three legs of label paths, by a ghostshift runner on branch
  `label-paths-1225`, off `3ebc46309a` (stack 16). No PR.
  *Done:* § Design: paths on labels gives the size, the split and what leg 2 does. This leg changes
  no spelling: `phases.0.atoms.3.biso` is still the path. `src/rietx/_atom_paths.py` now builds and
  reads every one, and 51 files of `src` call it. `tests/test_atom_paths.py` scans the syntax tree
  of `src` for any other place that spells one. Two messages differ. A `ValueRestraint` whose path
  has a label (`atoms.O3`) is refused where the structure is built, where the fit refused it before.
  An atom address in a GUI request that has a label answers 404, not 400.
  `parent_site_ties` takes the child's atoms, a new required argument.
  `test_both_bars_keep_one_baseline` waits for the findings count.
  *Settled by Claude, checked blind by a `decision-check` agent:* the six calls of leg 2, § Design.
  The split into three legs is the runner's own, under the brief's size rule.
  *Measured:* ([dev], Windows 11, cpython 3.12, worktree `.venv`, five workers.)
  A project written by the code at `3ebc46309a` (PbSO₄, 47 rows, an anisotropic site, a tie, a hold, a
  value restraint and a bond) refits here to the same result document, times and ids left out. So
  does the same model built and fitted by each tree. Fast rows: 37 files gave 4 failures and 2272 passes, 41 gave 9 and 3100
  passes, 82 more 29 and 2985, and 81 more (goldens, docs, manual, skill, API and GUI files) 2 and
  4206. The 44 were a CIF rename and a FullProf call, both fixed, tests that call a helper whose arguments
  changed, a missing audit entry, and the two rows of `test_gui_dist.py`. Those two ask for a
  rebuilt page; this branch changes no file under `gui/`. The files that failed pass now, those two
  apart. Slow rows of the restraint, history, series, plan, joint, solve, displacive, NAC and
  cross-backend files: 55 passed, 11 skipped, 2 xfailed. The slow rows of the magnetic files from
  a to k: 37 passed, 5 skipped. The full suite was not run, by the brief. `tests.reader_output`
  against `3ebc46309a`: unchanged. The manual builds with `-W -E`. CI's lint steps pass. Vale was
  not run: its style package is not installed here, and no file it reads in CI changed.
  *The suite with the paths on labels:* a pytest plugin swapped `segment` and `place`, and three
  groups of files ran. 7876 rows passed and 895 failed, some files counted twice. Every exception
  raised in `src` was read by its line. One was a reader the scan had missed
  (`refine._held_moment_diagnostics`), now fixed, and the scan sees its form. The others refuse an
  index that a test writes. The failures that are plain assertions were sampled, not all read.
  *Merged into stack 17, 2026-12-25:* the FullProf reader's overall-B findings and limits take their paths
  from the module. The scan missed digits that stand in the text (`{path}.atoms.0.occ`,
  `phases.{}.atoms.0.biso`), in three places. They are routed, and the scan sees that form.
  *Not done:* the GUI's own 40 lines in 11 source files keep their spelling and move in leg 2, since
  a rebuilt page for no visible change buys nothing. The scan reads `src` alone.
  *Next:* leg 2, the switch. Change `segment` and `place`, then take § Design's six calls in order.
  Run the suite with the two functions swapped first (`python -m pytest -p` a plugin that sets them),
  and read the failures as the list of tests to respell. Ask Yue's answer on the two extra formats
  before their version steps.

- **2026-12-25** — the six geometric restraint kinds on labels, by a ghostshift runner on branch
  `restraint-labels-1225`, off `7e9694f90f` (`fit-limits-1225`). No PR.
  *Done:* § Design says what each surface holds. The fields keep their names and hold text.
  Labels become list places once, where a stage compiles its rows
  (`model.restraints.resolve_phase_restraints`), so the residual and the Jacobian are untouched.
  The code that renumbered geometric restraints is gone from `twins.carry_restraints`; it still
  renumbers a `ValueRestraint.path` and permutes distortion-mode rows. The hole that code could not
  reach is closed: `ref.structure` changed in place now keeps each restraint on its atoms.
  An "Also in 0.64" schema note and two release notes (`2140-restraint-labels.*.md`).
  *Settled by Claude, checked blind by a `decision-check` agent, which saw a few docstring lines of
  two of the calls:*
  (1) An integer from a python caller is refused where the restraint is built, under Design Rule 4
  ("a literal the call cannot honour raises before any work, naming the argument and the fix").
  Alternative: accept it and convert at the phase.
  (2) A dict or JSON document converts in every context but an edit candidate. A label is text, so
  the integer is unambiguous there. Alternative: convert only a stored document. The exception was
  the checker's, since a GUI page left open counts a list the server has moved on from.
  (3) A stored phase repeating a label that a restraint numbers has the repeat renamed at read, in
  memory, and reported (Yue's 2026-11-03 ruling, old files always open). Alternative: refuse.
  (4) A stored number past the list is kept as the text `index 7` and the next fit refuses.
  Alternative: drop the restraint at read.
  (5) `RestraintRow.atoms` holds labels, and its type still admits integers so that a saved result
  opens. Alternative: add a second field.
  (6) An edit that takes a restrained atom's label away beside an arrival is refused. This is the
  checker's pick over the author's, which dropped the restraint with a warning.
  (7) `anti_bump_restraints(atoms=…)` and the pairs of `stale_anti_bump_pairs` are labels.
  Alternative: leave the helpers on indices.
  *Measured:* ([dev], Windows 11, cpython 3.12, worktree `.venv`, five workers.) A project written by the
  code at `7e9694f90f`, with one restraint of each of the six kinds, opens here and refits to the
  same bits: every value, esd and the Rwp, and all nine compiled rows. The fast rows of 146 files (GUI server, project,
  history, `.rxt`, geometry, restraint, audit and docs files): 8656 passed, 308 skipped, 6 xfailed, 3
  failed. The three were a constant with no audit row and two lines of `restrain.md`. After the fixes
  the eight files holding or near them gave 546 passed, 1 skipped, and 54 further files with the
  history and restraint files 3458 passed, 14 skipped, 4 xfailed. The slow rows of 11 files with a
  restraint: 39 passed, 13 skipped, 3 xfailed. The full suite was not run, by the brief.
  `tests.reader_output` against `7e9694f90f`: unchanged. The manual builds with `-W -E`. Vale gives no
  error, and no warning on a changed line. CI lint steps pass. `gui/` did not move.
  A `generality-review` agent read the two changed audit rows. It found a rename outside a
  stored document that nothing reported, and texts wider than the code. Both are fixed.
  *Next:* label paths. `ValueRestraint.path`, `Structure.restraints` paths, ties, holds, plan globs
  and every `phases.*.atoms.<n>.*` path. An edit that takes a label a tie or a
  value restraint names away beside an arrival should take call (6)'s refusal. `carry_restraints`, `renumber_path` and `atom_moves` go
  with it, bar the distortion-mode permutation.

- **2026-12-22** — PR #2421 merged at 04:30 UTC with PR #2410's stack, so the label rule below is
  on `main`. `8708c934f` shortened the `ATOM_LABELS_RENAMED` skill row to fit its file's budget.
  *Next:* unchanged, task 4. Recorded by a ghostshift runner in PR #2491.

- **2026-12-20** — the label allow-list of question 2, by a ghostshift runner; PR #2421, which
  lands in the stack on PR #2410 (2026-12-22). An
  atom label is now ASCII letters, digits and `_`, with at least one character that is not a
  digit, as Yue ruled on 2026-12-11. A phase built in python refuses any other label, and every
  structure reader renames one (`O(1)` to `O_1_`, `C1'` to `C1_`, a space or a non-ASCII letter
  to `_`) and says so, as it already did for `.` and the glob characters. A project saved
  before this keeps its labels: it opens with a note, its values and fits work, and a structure
  edit refuses until the label is renamed. So the next step, labels in restraints and paths,
  meets one rule for every label.
  *Done:* `structure.LABEL_ALLOWED_CHARACTERS` replaces `LABEL_FORBIDDEN_CHARACTERS` in
  `label_segment_fault`; `twins._label_stem` writes `_` for each character off the list, so
  every reader that calls `renamed_labels` (CIF, `.gpx`, `.EXP`, `.pcr`, `.inp`) meets the
  rule with no change of its own. `cif.structure_from_cif` moves a caller's `moment_ions` and
  `moment_g` keys onto a renamed label (`Mn(1)` reaches `Mn_1_`). The refusal texts (phase,
  GUI label field, recipe site key), help, the audit row's evidence, the manual
  (`structure-files.md`, `recipe.md`), the skill row and its two copies say the new rule. A
  schema note "Also in 0.64" and a release note (`wp2140.code-to-check.md`).
  `tests/test_cif_numbers.py`'s space-label writer test now builds its label the way a stored
  history does (`model_copy`), since construction refuses `Mn 1`.
  *Settled by Claude:* (1) the schema change takes an "Also in 0.64" note and no new number,
  under `schemas/common.py`'s comment ("any change a consumer could observe"; one number per
  release cycle, 0.64 being after 1.14.0) and the 0.16 → 0.17 precedent (a shrunk set of legal
  constructions is observable). Alternative: no note, as #1956 and #2183 had none. (2) A
  stored project holding such a label opens, fits and takes values, and `edit()` refuses it
  until renamed, under Yue's 2026-11-03 ruling ("old files must always open … only a new write
  is refused"), the mechanism #1956 built. Alternative: rename stored labels at read now,
  which is task 5's per-node migration.
  *Measured* ([dev], Windows 11, cpython 3.12, worktree `.venv`; fast suite at `-n 12
  --dist loadgroup -m "not slow"` through the shift's serial lock): on `069235d5f`, 3 failed,
  18945 passed, 608 skipped, 31 xfailed; the three were writer tests building a label a phase
  now refuses (`Al 1`, `Fe#1` in `.pcr`) or round-tripping `Ca 1` through the `.EXP` reader,
  fixed in `a5edd3c7e`. On the final tree merged with `origin/main` (`7d43933ee`): 18950
  passed, 608 skipped, 31 xfailed, the 3 fixed plus the 2 tests added after the first run. No
  base run, so no passed+skipped delta against main is quoted. `tests.added_test_times`: 3
  added test functions, 0.23 s, the slowest 0.14 s. `tests/test_unique_labels.py` 45 → 59 cases;
  `tests/test_magcif.py` +1, `tests/test_gui_server.py` +2 cases. The 300 atom-site labels of
  the 21 CIF blocks under `tests/data`, `src/rietx/data`, `examples` and `docs/docs` all pass
  the allow-list (re-measured; the 12-11 entry said 22 CIFs). `python -m tests.reader_output`:
  unchanged (exit 0). CI's lint steps (ruff, format, skill caps, skill surface, code
  references, rulebook limits, printout cap) pass; Vale: 0 errors, no warning on a line this
  branch wrote.
  *Review:* `/code-review high --fix` found two, both fixed in `069235d5f`: a caller's
  `moment_ions={"Mn(1)": …}` was refused as a misspelling once the reader renamed the label,
  and the branch staged no release note.
  *Generality* (the `generality-review` judge, on `069235d5f`; verdicts and findings abridged,
  the author's answers in italics): `ATOM_LABELS_RENAMED` **holds**: the credit to Yue's
  ruling is accurate; the firing rate on outside CIFs (`O(1)`, primed labels) is not measured,
  and a caller passing no `diagnostics=` hears nothing, as every reader repair. The
  construction refusal **holds**: `(`, `)`, `'`, `+`, `-` rest on the ruling, not on a syntax
  that breaks today, though the expression grammar's names are exactly letters, digits and
  `_` (`params/expression.py:248-266`); the schema note's "already-written documents are
  unaffected" overstated, since a stored project with `O(1)` cannot be edited until renamed
  *(note reworded, release note extended, and a test opens such a project, sets a value, is
  refused an edit and edits after the rename)*. The rename spelling and the `moment_ions`
  re-keying **hold**, with three rare edges: a leading non-ASCII letter loses its element
  (`Ö1` to `_1`), composed and decomposed Unicode spell one label two ways, and a caller
  passing both spellings of one site gets the last *(left: each is visible in the rename
  report, CIF 1.1 is ASCII-only, and the spelling is the ruling's "as now")*.
  *Gotchas:* a `Phase` refuses `O(1)`, so a test that needs such a label on a model builds it
  with `model_copy(update=...)`, which skips validation, or under `STORED_DOCUMENT`.
  *Next:* task 4, the seven restraint kinds on labels with the schema bump (Q1 covers it),
  then the label paths, the per-node migration at read (which also renames a stored `O(1)`,
  closing the edit refusal above) and the other three format bumps. `model/restraints.py` is
  edited by open PRs #1642, #2136, #2187 and #2234, so task 4 waits for them or rebases on
  them.

- **2026-12-11** — question 2 ruled, docs only, recorded by a cloud session. Asked whether to
  refuse spaces, commas and `#` too, Yue asked "should we just limit to alphanumeric?". Claude
  recommended an allow-list of ASCII letters, digits and `_` (the readers' renames write `_`),
  digits-only still refused. **Ruled by Yue, 2026-12-11: "2 confirm".** So a label is ASCII
  letters, digits and `_`, not digits only, and not empty. A file from another program that
  holds any other character, such as `O(1)`, `C1'`, a space or a non-ASCII letter, is renamed at
  read with `ATOM_LABELS_RENAMED`, as now. The allow-list replaces the refuse-list
  (`.`, `*`, `?`, `[`, `]`) of `structure.label_segment_fault`. Measured: the 300 atom-site
  labels of the 22 CIFs in `tests/data` and `src/rietx/data` already pass. *Next:* land the
  allow-list before the label paths, so stored histories meet one round of renames.
- **2026-12-11** — rulings on the 12-11 handover's questions, docs only, recorded by a cloud
  session. **Question 1 ruled by Yue, 2026-12-11: (a)** ("1. a."). The 2026-12-02 label ruling
  covers the four format bumps (history schema, project settings, `.rxt`, GUI recovery copy) and
  the per-node migration at read, so the runner that lands tasks 4-7 ships them without asking
  again. **Question 3 ruled by Yue, 2026-12-11: keep the refusal** ("your lean"). A recipe site
  key that cannot be a path segment stays refused, naming the key, and `write_recipe_tables`
  gains no argument. **Question 2 is open.** Yue: "It seems reasonable. is there practice for
  this? surely it must come up a lot." The survey went back to Yue the same day: DDLm's `Code`
  type, which `_atom_site.label` is expected to carry, forbids ASCII white space (checked
  (dictionary), COMCIFS `ddl.dic`; that the label carries `Code` sits in `templ_attr.cif`, not
  reached). GSAS-II's `MakeUniqueLabel` strips non-ASCII characters only, and its callers are
  phase names, not atoms (checked (source), `GSASIIobj.py`). SHELXL, TOPAS and FullProf split
  fields on white space (recall). Nothing checked forbids a comma or `#` in a label.
  *Next:* task 4 (the seven restraint kinds on labels, with the schema bump), then the paths.
  Question 2's answer is needed before the paths land.
- **2026-12-11** — the path-segment refusal, the GUI/edit agreement and the `op_index`
  refusal, by a ghostshift runner; PR #2183. An atom label must now be usable as one piece
  of a parameter path, as your label ruling needs: a phase built in python refuses a label
  that is empty, holds `.`, `*`, `?`, `[` or `]`, or is digits only, and the file readers
  rename such a label (`O1.a` to `O1_a`, `3` on an iron site to `Fe3`) and say so. Removing
  a restrained atom in the GUI now drops its restraint, as the python edit does, instead of
  refusing. An edit that moves a restrained atom onto or off a special position, so that a
  restraint's chosen symmetry copy would silently become another, is refused and names the
  restraint. Restraints on labels, label paths, the migration and the format bumps are not
  started: they change stored files, and the bump approval is the first question below.
  *Done:* `schemas.structure.label_segment_fault` and its refusal in
  `Phase._refuse_repeated_labels` (construction and edit; a stored history keeps the label
  and says so through `HISTORY_ATOM_REFERENCES_KEPT`). `twins.renamed_labels` (was
  `renamed_repeats`) and `_label_stem` for the `.gpx`, `.EXP`, `.pcr`, `.inp` and CIF
  readers; the CIF renames a label stated once in every loop naming it (`cif._rename_labels`).
  The PowderLine recipe refuses such a site key (question 3). `ATOM_LABELS_RENAMED` widened:
  help, audit evidence, skill row, `reference/structure-files.md`; `reference/recipe.md` gains
  the refusal row. `schemas.common.EDIT_CANDIDATE`: `PATCH /api/structure` validates its body
  under it, which leaves the restraint indices to `Refinement.edit`'s check after
  `carry_restraints`. `twins.restraint_images_moved`, called by `edit` and by a series'
  `prepare` hook (judged against the warm start): a carried restraint, found by kind, atom
  labels and images anywhere in the list, whose `op_index` names a different operation in its
  atom's new orbit split, refuses with both operation counts.
  *Settled by Claude* (decision-check run blind on seven calls; it agreed on six): the empty
  label is refused too, since `atoms..biso` is no path; the rename spelling (`_` for each
  character, the element in front of digits, `_2` on a clash); one widened code rather than a
  second; a CIF renames a label stated once in its aniso and moment loops rather than refusing;
  the GUI defers the restraint check to `edit()` rather than renumbering in the front end,
  where `carry_restraints` would refuse every later row as ambiguous; `op_index` is refused
  rather than re-read, since off a special position one copy splits into several and the
  re-read would be a guess. On the seventh, the recipe, the checker picked rename with the
  original key written back to the output tables; that needs a new public argument, so the
  refusal landed and the choice is question 3.
  *Measured* ([dev], darwin arm64, `.venv` cpython 3.12): `tests/test_unique_labels.py` 18 →
  45 cases; one GUI test in `tests/test_gui_server.py`, so +28 in the fast selection. Targeted runs at `-n 4 -m "not slow"`:
  2795 passed, 2 skipped (readers, CIF, audit, help, skill, recipe, restraint and series
  files, before item 2); 639 passed (restraint, rigid-body and GUI server files); 266 passed
  (labels, audit, series, renumbering) after the judge fixes. The fast suite did not run: four
  suites were queued ahead of it on the machine lock, the oldest for 34 min, so it was
  stopped and CI's fast matrix is the gate. In its place, on main merged in (`6d35dd8ff`), the
  touched files and the tree-wide meta-tests (portability, manual API, API choices,
  capabilities, GUI manual, help, skill, audit, docs consistency, 28 files): 2713 passed, 1
  skipped. No passed+skipped delta is quoted, since that is not the fast selection.
  `python -m tests.reader_output`: unchanged (exit 0).
  *Review:* `/code-review high --fix` (`99a8ae103`): the `op_index` check refused an edit
  that did not move the atom when an `op_index` was already out of range, paid two orbit
  computations per anti-bump row on every edit, blamed the hook for a move the warm start
  made, and let an unknown group symbol escape the table's wording; all fixed. Left alone: the
  list form of `_as_structure` (several CIFs at project creation) keeps the strict check, as
  each member is its own document.
  *Generality* (the `generality-review` judge; verdicts and findings abridged, the author's
  answers in italics): `ATOM_LABELS_RENAMED` **weak**, holds once its evidence credits the
  rename at read to Claude's settlement rather than to the ruling *(fixed in `cc45e4712`)*.
  The rename spelling **holds**. The construction refusal **weak**: the forbidden set was
  taken from the path and glob syntax and not checked against the `.rxt` text document, whose
  rows split on whitespace and `,` and treat `#` as a comment, and `HISTORY_ATOM_REFERENCES_KEPT`'s
  evidence was stale *(row widened; the set is question 2; the test no longer pins `O 1` as
  kept)*. The recipe refusal **holds**. The `op_index` refusal **weak**: it compared the
  whole split rather than the one operation, missed a restraint moved up by a dropped one,
  and the series hook skipped it *(all three fixed in `cc45e4712`, with tests)*. The GUI
  context **weak**: the dropped restraint's warning never reaches the page *(not done; the
  GUI shows no python warnings from an edit today, and a new display is a visual question)*.
  *Gotchas:* `EDIT_CANDIDATE` skips only the two restraint-index checks; everything it skips
  `edit()` reruns. An `op_index` is an index into `symmetry.site_orbit`'s coset list, which
  keeps the identity at 0, so a low index often names the same operation across a move.
  *Not done:* restraints on labels, label dot-paths, the migration at read, the bumps, the
  renumbering record, and the reference tests (tasks 4-7 and 11-12). The GUI does not show
  the dropped-restraint warning. A fit moving a restrained atom within `SITE_TOL` of a special
  position changes the next fit's orbit split with no edit, so `restraint_images_moved` does
  not see it. For Mike (the magnetic path is his): the CIF reader now renames a label that
  cannot be a path segment in the moment loops too, one-to-one; recorded here for #1075,
  since a runner posts nothing.

  > **Question 1, for Yue: do the format bumps need a second approval?**
  > *The decision.* Whether your 2026-12-02 ruling for label paths covers the version bumps
  > it costs, so the next runner can ship them without asking again. Trigger: a stored-format
  > change.
  > *Why it matters.* Restraints store atoms as numbers, and every parameter path stores an
  > atom's place in the list (`phases.0.atoms.3.biso`). Under the ruling both become labels
  > (`phases.0.atoms.O1.biso`), so the history log, the project settings file, the `.rxt`
  > text document and the GUI's recovery copy store a new spelling. Each format's version
  > string moves by one (history schema 0.63, project 1.7, `.rxt` 1, recovery 1), and a
  > migration at read turns old numbers into labels node by node from the structure each
  > node stores. Old files keep opening; a file written after the change does not open in an
  > older rietx, as with every bump. Moderate.
  > *Options.* (a) The ruling covers the bumps: the next runner lands restraints on labels
  > with the schema bump, then the paths with the other three. (b) Each bump comes back to
  > you before it lands. Doing nothing leaves the paths on numbers, so a reorder can still put
  > a hold or a plan glob on the wrong atom.
  > *Practice.* Not a field question: rietx's own rule is one version step per observable
  > change, its comment the changelog.
  > *Recommendation.* (a), clear call: the brief you ruled on named the four bumps and the
  > per-node migration as the cost of label paths.

  > **Question 2, for Yue: may the label rule also refuse spaces, commas and `#`?**
  > The ruled list is `.`, `*`, `?`, `[`, `]` and digits only (with empty added here). The
  > `.rxt` text document reads a parameter row's path up to the first space, splits a stage's
  > globs on spaces and commas, and starts a comment at `#`. Once paths hold labels, a label
  > `O 1`, `O1,a` or `O#1` breaks that document. Adding them amends your list, so it is
  > yours. Recommendation: add them before label paths land, renamed at read like the rest
  > (`O 1` to `O_1`), so stored histories meet one round of renames, not two. Lean.

  > **Question 3, for Yue: should a recipe rename a bad site key rather than refuse it?**
  > Landed: refuse, naming the key. The blind checker preferred renaming, as the other
  > readers do, with the recipe's original key written back to the output tables' atom
  > column; that needs a new argument on `write_recipe_tables`, a name on the public API,
  > so it is yours. Minor; recommendation: keep the refusal, since a recipe author can
  > rename the key in one edit.

  *Next:* Yue's answer to question 1. On (a), task 4 begins with the seven restraint kinds
  on labels (fields typed `str`, a `mode="before"` validator reading the sibling atom list for
  old documents, the schema bump), then the paths. Question 2 should be answered before the
  paths land.

- **2026-12-02** — the (A)/(B) ruling recorded, docs only, by the ghostshift runner landing
  WP-2317 R10 (PR #1973 carries this commit). Ruled by Yue, 2026-12-02: (A), label dot-paths.
  § Findings holds the ruling and the two sub-calls settled under it; the Status line and the
  task list say what is unblocked. No code changed for WP-2140. *Next:* task 4, every atom
  reference by label, then migration at read and the format bumps in the same change.
- **2026-12-02** — tasks 2, 3 and 8, the three that wait on no ruling, by a ghostshift runner;
  PR #1956. A phase can no longer hold two atoms with one label, and every restraint must name
  an atom the phase has, whatever its kind. A file from another program that repeats a label
  still reads: the repeat is renamed (`O1` to `O1_2`) and the reader says so. A CIF whose
  anisotropic or moment rows name a repeated label is refused instead, because the file does not
  say which site those rows belong to. Saved histories written before this open as stored, with
  a note, and a repeated label in one fits from its head as before. Label dot-paths, renumbering, migration and any
  format bump are untouched and still wait on the (A)/(B) ruling.
  *Done:* `Phase._labels_are_unique` (construction) and `_refuse_repeated_labels` in
  `_check_atom_references` (edit time, for a label changed in place). `_check_restraint_indices`
  now checks all pair kinds at construction, and `Structure._value_restraints_valid` checks a
  `ValueRestraint`'s atom path; the `every_kind` flag is gone. All three are skipped under
  `STORED_DOCUMENT`, the hump-position precedent (WP-2013), and `RefinementTree.load` reports
  what it skipped as `HISTORY_ATOM_REFERENCES_KEPT` (info). Readers:
  `twins.renamed_repeats` and `twins.labels_renamed` (`ATOM_LABELS_RENAMED`, info), called by
  the `.gpx`, `.EXP`, `.pcr` and `.inp` builds and by `cif._rename_repeated_labels`, which
  renames in the gemmi block before any label-keyed column is read. The recipe reader refuses a
  JSON key stated twice (`recipe._refuse_repeated_keys`): json keeps the last of two equal keys,
  so a recipe repeating a site label dropped a site without a word. `sequential` reuses
  `repeated_labels`. Audit, help and skill rows for both codes; a manual paragraph in
  `reference/structure-files.md`.
  *Settled by Claude:* (1) rename rather than refuse for the four project formats, under root
  CLAUDE.md's reader rule (a report, not a contradiction): GSAS-II, GSAS and FullProf key atoms
  by number, TOPAS writes a mixed site as two sites with one name (the reader's own account,
  `topas._site_occupancies`),
  and nothing those readers read names a site afterwards. The alternative was refusing, which
  would have refused TOPAS's own mixed-site spelling, read today by
  `test_a_mixed_site_with_several_occ_tokens_builds_one_atom_per_species`. (2) CIF: rename unless
  the aniso or moment loop names a repeated label, then refuse, under memory
  "ambiguity is warned, not guessed" (refuse where a wrong pick fits the wrong data). The
  alternative was refusing every repeat, since the core dictionary makes the label the category
  key. (3) Both new codes are info: neither moves a number, and a warning must name the number it
  guards (`_audit.py` docstring; the judge, below). (4) The restraint check moved into construction for all kinds,
  as Context settled; the stored-document context, rather than leaving construction lax, is how
  old histories open.
  *Measured* ([dev], darwin arm64, `.venv` cpython 3.12): new file `tests/test_unique_labels.py`,
  17 tests. The fast suite through `serial.py` waited over an hour behind the machine lock and
  was stopped, so per the runner's rule the touched files and their siblings ran instead:
  three runs of the touched and sibling files, each at
  `-n 4 --dist loadgroup -m "not slow"`: 3509 passed and 3 failed (the three pinned the old
  lax construction in `tests/test_restraint_renumbering.py`, updated in `e0758bcf0`); 1133
  passed, 1 skipped, 1 xfailed (meta-tests, docs, manual API, examples, readers, multi); after
  the review fixes, 2239 passed, 1 skipped. `tests.added_test_times`: 14 added tests (18
  cases), 0.90 s, the slowest the fit from a repeated-label head at 0.54 s. Not the fast suite,
  so no passed+skipped delta is quoted. `python -m tests.reader_output`: unchanged (exit 0). Vale over the manual: no alert
  on a line this branch wrote.
  *Gotchas:* `validate_assignment` reruns a `Phase`'s after-validators on any field assignment,
  without the stored context; the fit from a duplicate-label head passed
  (`test_a_project_holding_a_repeated_label_fits_from_its_head`), but code that assigns a field
  on such a phase would raise. A reader passing no `diagnostics=` list renames without a record,
  as every reader's repairs do; the channel is opt-in.
  *Not done:* the TOPAS reader merges a magnetic part into its nuclear phase by site label
  (`topas_ties.split_magnetic_parts`) before the rename, so a repeated nuclear label there gives
  both sites the moment; this predates the branch and is untested. And the GUI upload and `edit()` still disagree on a removed restrained atom.
  `withoutAtom` (`gui/src/lib/model.ts`) leaves restraint indices in the old numbering, and
  `PATCH /api/structure` validates them against the new atom count before `edit()` renumbers by
  label, so the GUI refuses removing the last-listed restrained atom while `edit()` drops the
  restraint with a warning. Construction now refuses it for all seven kinds, which widens that
  GUI refusal from four kinds to seven. Split into its own unticked task. The path-segment half
  of task 2 is split out too, since it applies only if (A) wins.
  *Review* (`/code-review high --fix`, applied in `6504ca8e1`): the `.pcr` writer's per-phase
  flag read built a one-phase `Structure` that the new value-restraint check refused for a phase
  past the first; the CIF rename note's `where` used file rows, wrong once a twin is dropped;
  the GSAS and GSAS-II symmetry-fixed notes found atoms by label, the class this WP closes;
  two refusal messages and a docstring said untrue things; the CIF column took an unquoted
  label. Left alone, from the review: `gui/textdoc._schema_keeps` re-checks a phase and, for a
  stored phase with a repeated label, now skips its bounds clean-up without saying so; the
  magnetic search and the GUI's structure list-join build one-phase structures that could meet
  the value-restraint check (not traced to a failure).
  *Generality* (the `generality-review` judge, on `07a0ae879`; the first and third rows verbatim, the rest abridged to
  their verdicts and findings; the author's answers in italics):

  ## ATOM_LABELS_RENAMED (code, tier 1, ambiguity 1, info)

  **Verdict: holds.** The case for renaming is stronger: refusing would block project files that GSAS-II, GSAS and FullProf treat as legal, and the rename moves no number. One weakness: in one CIF path the record can point at the wrong atom.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `_audit.py` row `responds`: "nothing: no number moved; refer to the renamed atoms by their new labels". WP task line: "renamed with `ATOM_LABELS_RENAMED` by `.gpx`, `.EXP`, `.pcr`, `.inp` and CIF". | The package decides two things. A repeated label is renamed rather than refused. The first atom keeps the label and each repeat gets a suffix. The caller asked for neither. | clear |
  | 2. Ambiguity kind | `ambiguity=1`. Evidence: "arithmetic: fires exactly when a reader meets an atom label stated twice". | Kind 1 fits. Given the maintainer's ruling that labels are unique (WP Context, 2026-11-09), the choice is only rename or refuse. Neither changes a position, an occupancy or a displacement. | agrees |
  | 3. Case against acting | none given | GSAS-II 5.8.4 does neither. Its CIF import keeps the repeated label and warns "note: repeated atom label" (`rietx-bench/tools/gsas2/GSAS-II-5.8.4/GSASII/imports/G2phase_CIF.py:583-586`, source read). rietx cannot keep the repeat, because the ruling forbids it. I found no program that refuses such a file. | none found |
  | 4. Case for acting | Row: "renaming a repeat after the first changes no number, and a phase refuses the repeat otherwise". `help.py`: "GSAS-II, GSAS and FullProf name an atom by its number". | Refusing would block a GSAS-II, GSAS or FullProf project that is legal in its own program, and the caller would have to hand-edit a foreign file. Tests confirm no number moves: `tests/test_unique_labels.py::test_a_cif_repeating_a_label_reads_with_the_repeat_renamed` asserts the renamed site keeps its own y. The cost was not measured. | strong |
  | 5. Tier | Tier 1, "arithmetic". | Tier 1 is right for the fact the code reports (a label stated twice). The `.inp` half of "reads no later reference to the label" is not exact. `to_structure` merges a TOPAS magnetic part into its nuclear phase by site label at `topas.py:4336` (`topas_ties.py:104,186-189`), before the rename at `topas.py:4530`. With a repeated nuclear label, both sites would take the moment and the part's species. I read this code and did not run it, and no test covers it. The help text also says "TOPAS writes a mixed site as two sites with one name". `docs/practice.md` § Naming an atom does not support this: it says neither manual states what a duplicate label does. | holds; evidence partly inexact |
  | 6. Dataset families | none given | There is no threshold, so families do not apply. No real file with a repeated label has been read. The 19 committed CIFs carry none (WP § Findings). The tests use real `.gpx` and `.EXP` files with one label overwritten, plus synthetic CIF, `.pcr` and `.inp` text. | n/a |
  | 7. Record that it fired | `where=[f"{prefix}.atoms.{k}.label"]`, `value=` the number of renames (`twins.labels_renamed`). | In the CIF reader, `k` is the row's place in the file. The rename runs at `cif.py:1017`, before `_drop_listed_twice` removes duplicate sites (`cif.py:1177-1179`). `ATOM_LABELS_RENAMED` is not among the codes `_locate` rewrites to final positions (`cif.py:1324`). It is also appended before `first_own` is taken (`cif.py:1161`). So if a site earlier in the list is dropped, `where` names its neighbour, or an index past the end. The project readers drop no atoms, so their `where` is right. | weak |

  Evidence that would change the verdict: a real project file whose repeated label is read again later, or a test of the TOPAS magnetic-part merge with a repeated nuclear label.

  *Author: Q7 was fixed by the code review in `6504ca8e1` (the note is built from the final atom
  list). Q5's TOPAS magnetic-part merge by label predates this branch and is recorded under Not
  done. The mixed-site claim is the reader's own (`topas._site_occupancies` docstring), not the
  manual's.*

  ## ATOM_LABELS_RENAMED.suggestion (suggestion, tier 1, ambiguity 1, value 1)

  **Verdict: holds.** Neither side has much at stake. The text offers two ways forward and picks neither. (Q2: kind 3 is arguable, since the path depends on the caller's purpose; the table has precedents both ways. Minor disagreement.)

  ## HISTORY_ATOM_REFERENCES_KEPT (code, tier 1, ambiguity 1, warning, scope all)

  **Verdict: weak.** Keeping an old history as stored and saying so holds firmly. The `warning` level applied to every purpose is not argued. For the repeated-label half, the row's own evidence says nothing moves. Q4: nothing tests that a node holding an out-of-range tether "fits as before"; `model/restraints.py` reads `_atom_xyz(phase, r.atom_j)` directly, so such a fit may raise rather than run. Q5: a warning's `responds` names a result number or a plan outcome, and this one names neither; its sibling `HISTORY_CELL_TIE_CORRECTED` is `info`; two consequences get two codes, never one shared level. Q7: a docstring named `HISTORY_LABELS_REPEATED`, which no code produces.

  Evidence that would change the verdict: a stated reason why a repeated label owes a `warning` under every purpose, or a split into two codes. A test that fits from a node holding an out-of-range tether.

  *Author: taken in `6504ca8e1`. The code is now `info`, its suggestion no longer promises a fit
  ("to edit this structure, first ..."), and the docstring names the real code. A fit from a node
  holding an out-of-range restraint does whatever it did before this branch; that behaviour is
  not changed or tested here.*

  ## HISTORY_ATOM_REFERENCES_KEPT.suggestion (suggestion, tier 1, ambiguity 1, value 1)

  **Verdict: holds.** It offers both repairs and picks neither. Its "fit as before" is unverified for the restraint half. *(Author: reworded, as above.)*

  ## (a) The rename scheme (`twins.renamed_repeats`)

  **Verdict: holds.** It matches GSAS-II's own suffix habit (`MakeUniqueLabel`, `GSASIIobj.py:59-89`; its CIF writer at `exports/G2export_CIF.py:488-490`, `2116-2137`) and moves no number. One edge case is open: `taken` holds only the `_atom_site` labels, so an orphan aniso row labelled `O1_2` with no site of its own would attach to a newly renamed `O1_2` site. This needs a malformed file and is untested.

  ## (b) CIF: rename unless the aniso or moment loop names a repeated label, then refuse

  **Verdict: holds.** Refusing where the file does not say which site a row belongs to follows Rule 1's rule that an open choice is surfaced, not settled by the package. GSAS-II's silent assignment (`G2phase_CIF.py:562-567`) is the only dissent, and it is a silent pick. An exact duplicate row (one site listed twice) plus an aniso row is now refused, though that row is unambiguous; untested both ways. `_rietx_atom_site_moment.label` was missing from the list *(author: added in `6504ca8e1`, with a moment-loop test)*.

  ## (c) The recipe reader refuses any JSON key stated twice in one object

  **Verdict: holds.** A key stated twice is a statement made two ways, which the recipe rules refuse. The refusal is broader than sites and was measured on no recipe. The error text spoke of sites for any key *(author: reworded by the review in `6504ca8e1`)*.

  ## (d) Construction refuses a repeated label and every restraint kind's missing atom, skipped under `STORED_DOCUMENT`

  **Verdict: holds.** It rests on the maintainer's 2026-11-09 ruling for labels, and on WP-2121's Claude-settled item for restraints. It is skipped only where a stored history is read. The GUI upload (`gui/session.py:4874`) validates without the context, so it now refuses an old structure; the WP leaves that open as a split task.
  Next: Yue's answer to the (A)/(B) brief in § Findings decides tasks 4 to 7. Without it, the
  startable work left is the seven restraint kinds on labels (part of task 4) and the GUI/edit
  agreement, whose fix is to validate the candidate's restraints after `edit()` renumbers them
  rather than before.
  CI (run 46832138508) found one test the new check rightly refuses: `_two_site_table` in
  `tests/test_magnetic_moment_frame.py` added a second site at (½, 0, ½) also labelled `Mn`; it is
  now `Mn2`, a test-only fix with the physics unchanged.

- **2026-11-28** — **Repair, close-only bookkeeping** (ghostshift runner; PR #1886). PR #1625
  merged on 2026-11-23, and a decision record landed on the same day. Neither had an entry, so
  the session-start scan flagged this WP. This repair adds the reconstructed 2026-11-23 entry
  below and moves the Status date. The WP stays open. Tasks 2 to 12 are unticked, and the
  choice between label paths (A) and renumbering (B) is still Yue's.
  *Checked on `origin/main` at `300853e90`:* no later ruling on (A) or (B) in the WP file. The
  2026-11-23 ghostshift log keeps the question in the batch for Yue.
  *Next:* unchanged from the 2026-11-16 entry. Yue's answer to the brief in § Findings decides
  tasks 4 to 7. Tasks 2 and 3 and the seven restraint kinds on labels can start under either.

- **2026-11-23** — (reconstructed post hoc) Two commits reached main without an entry.
  PR #1625, task 1's assessment, merged at 19:54 UTC. Its two WP commits carry this date as
  their commit date and are covered by the 2026-11-16 entry. Commit `993fa489f`, merged at
  20:55 UTC by PR #1811, added a dated paragraph to the end of § Findings. It records one
  sub-question of the brief as settled. If (A) is chosen, `events.jsonl` keeps the old
  spelling, because `schemas/migrate.py` leaves its reader outside `READ_POINTS` on purpose.
  The paragraph names its grounds as DESIGN.md Rule 5 and says it was checked blind. The
  choice between (A) and (B), and the spelling of a result's JSON, stay with Yue. The commit
  touched only this file. The diff does not say who ran the blind check.

- **2026-11-16** — task 1, the assessment, by a ghostshift runner; PR #1625. No format or
  behaviour changed. The defect is real on today's main. An edit given the working structure
  itself puts a restraint, a hold and a tie on the wrong atom with nothing said. A swap with no
  edit at all moves a hold. A saved index glob frees the atom that took the old one's place. A CIF
  with a repeated label reads silently. Label dot-paths close the class by construction, but at
  about 140 code sites, a thousand test lines and four format bumps. Renumbering with restraints
  on labels closes the known routes far more cheaply and leaves the class open. That is not
  "comparable cost", so the choice went to Yue as a brief rather than being settled.
  *Done:* § Findings (counts with `file:line`, the stored surfaces, the migration analysis, the
  two remedies and GSAS-II's third), the brief that closes it, and `docs/practice.md` § Naming an
  atom (TOPAS v6 Technical Reference and GSAS-II documentation, read by one agent, no source and
  no macro body). *Measured:* the probes are listed in § Findings and stayed in the session's
  scratch directory: a PbSO₄ swap through each route, the duplicate-label CIF, and label hazards
  over the 19 committed CIFs (none). *Gotchas:* `migrate_document_text` is unversioned and
  idempotent, so it cannot tell a digits-only label from an old index. The structural per-node
  repair (`restore_declared_ranges`' pattern) is the one that can carry this. `_user_holds` is
  the user's hold register; `_held` is the stage's (root CLAUDE.md § A hold). *Not done:* no
  forward note to WP-1965 (its label glob reuses whatever form lands here, which is undecided).
  Next: Yue's answer to the brief. Meanwhile the three tasks needed under either remedy can start:
  uniqueness at construction (task 2), the duplicate-label decision at read (task 3), and the seven
  restraint kinds on labels (part of task 4), whose migration reads the sibling atom list.

- **2026-11-09** — created, from the maintainer's 2026-11-09 answers to WP-2121's questions. No
  open WP owns atom keys: WP-2121 closed today and folds its remaining items here; WP-1991 (✅)
  matched atoms by label at crossing points; WP-1965 (parametric) owns a glob subset by label, not
  a key; WP-1933, WP-1468 and WP-2003 mention labels for other purposes. Numbered 2140, past the
  2130s, because another shift is filing GUI WPs there today. Bookkeeping PR: #1513. Next: the
  assessment task, which decides between label dot-paths and stored references alone.
