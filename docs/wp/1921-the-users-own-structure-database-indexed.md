# WP-1921 — the user's own structure database, indexed: is this phase or this cell already known?

Milestone: unscheduled · Status: ⬜
Track: Data and metadata in, a structure out
Depends on: —
Priority: P3 2026-10-08 — a workaround covers it (the person finds the CIF by hand), and the agent's "is it already known?" check has a named use but no measured cost yet

## Goal

`rietx.refdb` (or the module the maintainer names) builds a local index over
structure files the user already holds and answers three lookups: by formula
and space group, by element set, and by reduced cell. Every answer is a
pointer back into the user's own file, and the package ships no data.

## Context

Issue #813 (mustachefeeling, 2026-10-07) proposes an index builder in four
stages: 1a (`build`, `find`, `cif` over CIF sources), 1b (`find(cell=)` and
`analogues()`), 2 (pattern records from vendor peak-list exports), and 3
(`candidates()`, search-match). This WP takes 1a and 1b. Stage 3 is the
fenced item: ROADMAP § v2+ "Solution" names search-match phase
identification, with the guillemot study's 36-cell screen as its prior art.
Stage 2 exists to feed stage 3.

**The use.** WP-1510's motivating session had the formula, two candidate
cells and an isostructural analogue's CIF in the person's first two
messages. An agent that can ask "is this cell already known?" before
indexing or solving saves that exchange. WP-1515 records a measured caution
from the same session: transplanting the analogue's coordinates did worse
than a blind start. So `analogues()` earns its place as a source of cells and
structure types first. A starting model from it is a hypothesis to test.

**Checked against the tree at 5d1f5f67.** Every piece the issue composes
with exists:
- `crystallography/cif.py` `structure_from_cif`, the full read `cif()` hands
  to.
- `indexing/reduce.py`: `reduce_cell`, `reduced_af`, `equal_reduced_many`,
  `same_lattice`, `CELL_EQUALITY_RELATIVE` = 5e-3, `NIGGLI_EPS_RELATIVE` =
  1e-5. A cell lookup uses indexing's own equality test.
- `Refinement.summary(deliverable="phase_id")` (`refine.py:4999`) and
  `IndexingResult.unmatched_observed_two_theta` (`schemas/indexing.py:1029`).
  These are stage 3's inputs and stay unused here.
- `_about.STATE_DIR_NAME` and `STATE_DIR_ENV`. `$HOME/.rietx` is the
  per-user state the GUI keeps. The working directory's `.rietx/` is run
  telemetry, and its retention deletes by age and size. An index under the
  per-user one is outside that retention.
- Six `tests/data/cod_*.cif` under COD's public-domain dedication, with
  their README rows.

**The prototype's numbers** (the issue's, on one licensed export of 200 809
CIFs, Apple M4, gemmi 0.7.5; none is about an entry's content): build 14.6 s
at 4 workers; index 44 MB with search fields and pointers only; 88 files
(0.044 %) needing a scalar fallback with no sites; `cif()` 0.014 ms after a
405 ms first call; `find(formula=)` 0.2 ms median; Niggli reduction of every
cell 0.2 s. Phase keys at 0.5 % cell tolerance: 149 373 for 136 727
(formula, space group) pairs.

**Licence hygiene is the design** (issue § Licence hygiene, kept here):
- The index stores search fields and a pointer (file, member or offset) and
  the source's sha256. It never stores CIF text. A test asserts no
  `_atom_site` text reaches it.
- The index is written where the user says, by default under the per-user
  state directory. Nothing is written inside the package or the repo.
- Fixtures are COD only, as WP-1324 kept ICSD 18318 out of the tree.
- Proprietary binary databases are read only through the vendor's own
  export. A native decoder is a non-goal.
- Prior art: COD's own tooling and pymatgen's structure matching. Check each
  one's licence before reading its code. A GPL source is concepts only
  (root CLAUDE.md § Licensing).

### Inherited

- **2026-12-20, from the issue triage (#2283): `reduce_cell` returns an unreduced cell,
  silently, when the input's float64 numbers no longer fix the lattice.** *On `main` since
  2026-12-23, PR #2325 (mustachefeeling):* `reduce_cell` raises `ValueError` where the input's
  volume, or its own answer's, is not finite and positive. So `find(cell=)` (task 1b) must expect
  that error. On x86-64 the input check also refuses some oblique cells that the old code reduced
  correctly: none with basis elements up to 30, 32 of 1500 up to 100, and 216 of 1500 up to 300
  (the reviewer's count). Issue #2283 stays open for the 60 cases below, and that half is Mike's.
  *As filed:* reproduced at `a9c8dc2bb` on macOS arm64: the cell
  (2504.82, 7962.63, 2757.59 Å, 179.960°, 179.990°, 0.051°) has a NaN gemmi volume and comes
  back unchanged; a unimodular re-set of (3.9, 12.4, 97.3 Å, 90°, 90°, 90°) with elements up
  to 763 has a finite volume (120 543.80 Å³ against the lattice's 4705.43) and comes back as
  a 70 886 Å cell. PR #2325 refuses both shapes with `ValueError` (input volume not finite
  and positive; returned cell's volume not finite and positive). Its own table leaves 60 of
  6000 large-element re-sets uncaught, each with a finite volume both ways. Catching those
  needs a bound on the rounding, the issue's option 3, which is a tier-3 number. The
  `reduce_cell` half is an indexing call, so it is Mike's (the 2026-12-15 delegation in
  `docs/rulings.md`). This WP reaches `reduce_cell` through `find(cell=)` (task 1b).

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): `_niggli_violation` has three conditions no test
  could be shown to need, and its test lost its independent check (PR #2244).** No open work
  package owns `indexing/reduce.py`. This one reaches it through `find(cell=)` (task 1b), so
  the note is left here. WP-2374 planted small errors in the lines PR #2244 wrote and ran
  every fast test that executes each line. Three survived and a judge could not rule them
  (2244-01, -02, -03; `rulings-*.json` under those ids, low confidence). Each flips a sign
  in one Niggli condition of `_niggli_violation` (lines 324, 330 and 332 at `4e4e190eb`),
  and about 55 000 random and near-tie cells showed no change in the reduced cell. Either
  the three conditions are redundant after the reduction loop, or no test cell reaches them.
  Separately, PR #2244 deleted the copy of `_niggli_violation` that
  `tests/test_indexing_reduce.py` had written from Gruber (1973) and Křivý & Gruber (1976).
  The test now imports the one in `rietx.indexing.reduce`, which the reduction loop itself
  calls, so a wrong condition there passes both. Missing: the test's own check restored from
  the two papers, and a cell built to sit on each of the three conditions. Checked on main
  at `28b7054f2` (2026-12-17): the three lines and the test are unchanged.

- **2026-11-16, from [1933](1933-the-cif-module-beyond-the-structure-block.md)
  (#913 items 1-3, PR #1587): the core CIF reader now refuses two shapes a
  database export writes, so an adapter reading such files in bulk meets
  refusals rather than silent misreads.** `structure_from_cif` refuses a
  fractional coordinate written `.` or `?` by file, site and tag, so this WP's
  "read `.` as 0" repair (the export's convention, not CIF's) must run before
  the text reaches the core reader, with its own diagnostic. It also refuses a
  file whose closed operator loop is a group of another type than its H-M
  symbol, naming both: #913 counts 3 C2/m entries with the centring lost and
  7 `B 1 21 1` entries whose screw axis has the wrong sign on y (a closed
  B-centred P-1) in one release of 200 809 entries. The last 7 read correctly
  on `main` by luck (gemmi fell back on the symbol) and are now refused too.
  The maintainer's ruling of 2026-11-02 declined a tie-break and a
  `symmetry_source` keyword for rarity, and named this WP as the trigger to
  revisit: a refusal stops a batch. Not checked against any database here.
  (Written by PR #1587's author; moved here at its merge record, 2026-11-29,
  WP-1933's entry of that date. PR #1587 merged as `197b4c680`.)

- **2026-11-03, from the issue triage (#1330): S3 of the standardization
  proposal lands here, as `analogues()`'s identity test.** #1330 proposes two
  levels for "is this the same entry?". First an invariant key: space-group
  number, the Wyckoff sequence with the species on each position, the reduced
  formula and the Pearson symbol. Then a normaliser-aware `compare(a, b)` inside
  each bucket, returning the transform and the largest displacement in Å. The
  tolerance verdict is a heuristic and needs an `_audit` row. Exact equality of
  standardized coordinates is not enough, because Γ-minimal coordinates are
  discontinuous (Parthé & Gelato 1984, Tables 7–8). Checked against the tree at
  62724a30f: `compare` exists in substance. `rietx.solve.cluster.equivalences`
  builds the Euclidean normaliser on a metric, and `align(eq, xa, xb, species)`
  returns `Alignment(rmsd, max_dev, element)`. Its `max_dev` is the largest
  displacement in Å and `element` indexes the transform. It pairs atoms one to
  one per species, so two entries with different atom counts need the key's
  bucket first. Build on it rather than writing a second comparer. The
  standardization itself (S0 in PR #1332, S1 and S2 in
  [2085](2085-a-phase-in-its-standardized-description.md)) is a soft
  prerequisite: the key's Wyckoff sequence reads off a standardized phase.

- **Decided 2026-10-16 (maintainer, from the issue triage, #990): search-match
  stays behind the v2+ fence.** #990's request to unfence it is declined for
  now, and this WP stays at lookup (stages 1a and 1b). Task 1's question (1)
  is answered: stage 3 does not leave the fence.

- **2026-10-16, from the issue triage (#813): the reporter split stage 3 out
  as #990 (their comment of 2026-10-15), and ROADMAP now names #990 at the v2+
  fence; WP-1921 does not.** #990 proposes search-match (`candidates()`) as
  its own WP, sourced from the user's CIFs, a local COD mirror or this index
  "when one exists". It makes WP-1921's task 1 question (1), "does stage 3
  leave the fence or does the module stop at lookup", a question #990 owns
  (its question 1 asks "own WP or this WP's stage 3"). The reporter's reading:
  WP-1921 can stay at lookup (stages 1a and 1b). ROADMAP.md line 555 records
  #990 as held for the maintainer, 2026-10-16. Nothing in the tree moved (no
  `refdb`, `landed references: none`, checked at `2c94d848`). Task 1 question
  (1) should point at #990 and be answered with it.

## Non-goals

- `candidates()`, search-match against a pattern (stage 3). It stays behind
  the § v2+ "Solution" fence unless the maintainer moves it.
- Pattern records and peak-list adapters (stage 2), until stage 3 is decided.
- Any shipped or downloaded database, and any network call.
- Structure solution from an analogue. That is WP-1515's to scope.

## Tasks

- [ ] **Decision (maintainer):** #813's three questions. (1) Does stage 3
      leave the fence, or does the module stop at lookup? (2) Is it
      top-level `rietx.refdb` with a default index path, `rietx.io.refdb`,
      or a required `out=`? (3) Is the phase key's cell tolerance
      `CELL_EQUALITY_RELATIVE` (5e-3)?
- [ ] 1a: `StructureRecord`, the phase key, and triage with its reasons;
      adapters for a CIF directory, a zip of CIFs and a multi-block CIF;
      `build`, `find(formula=, sg=, elements=)`, `cif()`
- [ ] 1a tests on 20-50 COD CIFs: no `_atom_site` text in the index, a
      rebuild is idempotent, a moved source file is reported
- [ ] 1b: `find(cell=)` through `indexing.reduce`, timed on the fixture set
- [ ] 1b: `analogues()` with a structure-type match (Pearson symbol and
      Wyckoff sequence) and a radius tolerance. The issue's MgTiO₃ (an
      ilmenite) among BaTiO₃'s one-swap analogues is the test it must pass
- [ ] Each fixture's README row: COD entry, citation, licence
- [ ] Skill: a routing row for "a phase or cell that may already be known"
      in a new `references/` shape file, and the entry points in a generated
      `api-<shape>.md` (never `api.md`)

## Acceptance

On the COD fixture set, `find` returns every entry the fixture declares for
each query, `find(cell=)` agrees with `equal_reduced_many` on every pair, and
the index file contains no structure text.

```sh
.venv/bin/python -m pytest tests/test_refdb.py -n auto --dist loadgroup
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Crystallography Open Database (Gražulis et al. 2009, *J. Appl. Cryst.*
  **42**, 726-729), public-domain dedication.
- Shannon, R. D. (1976). *Acta Cryst.* A **32**, 751-767.
- WP-1510 (the session's chemist knowledge), WP-1515 (structure solution,
  the analogue measurement), WP-1324 (ICSD kept out of the tree).

## Handover log

- **2026-10-08** — created, from the 2026-10-08 issue triage (issue #813).
  Checked against the tree at 5d1f5f67: `structure_from_cif`, the
  `indexing.reduce` cell equality, the per-user state directory and six COD
  fixtures all exist; no index over a structure collection exists. No open
  WP owns it: WP-1510 (🔄) feeds what the chemist knows into indexing,
  WP-1515 (⬜) scopes solution, WP-1511 (⬜) checks a cell against one
  powder, and search-match sits in § v2+. Next: the maintainer's decision.
