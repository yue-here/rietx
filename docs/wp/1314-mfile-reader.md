# WP-1314 — a Jana2020 project reader: .m50/.m40/.m41

Milestone: unscheduled · Status: 🔄 2026-11-16 — first slice in #1627: reader and refusals; registry, manual and writer to come
Track: Coming from another code
Depends on: — (1118 closed ✅ 2026-09-16 and delivered what this waited on: the
model-format registry, `io/projects/registry.py`, and the answer's shape)
Priority: P3 2026-09-23 — a reader nobody is waiting for; Jana exports a CIF

## Goal

Reading a Jana2020 m-file triplet — `.m50` (cell, symmetry, structure
metadata), `.m40` (atomic parameters), `.m41` (powder profile/instrument
parameters) — returns the model it describes under the WP-1118 contract: the
`Structure`/`Instrument` pair plus the refine flags, carried faithfully or
refused by name, never silently defaulted. Jana is the remaining major
Rietveld code with no import route.

## Context

From issue #147 (filed in the #130 proposal channel as a list entry, scoped
here).

**The contract is WP-1118's, restated short.** The refine flags are the
payload, not the numbers: which parameters were free, which held, what was
excluded. A construct the reader does not carry is reported by name; one
that would change the answer is refused ("the stated-key rule the TOPAS
reader's five review rounds established"). The answer takes the same shape
as the sibling readers — whatever 1118's first task decides (model + vary
set, or a `Project`) — which is why that task gates this WP.

**The files are plain text and documented in Jana's own manuals.** That
makes this a spec-only format in the io/ sense: layouts written from
documentation with any source file closed, provenance in `ATTRIBUTION.md`.

**The honest difference, said at the top rather than discovered at
acceptance: validation inverts.** A bounded sweep of the archive that
grounded the TOPAS reader (606 solved `.inp`) and the FullProf reader (six
`.pcr`) found **zero** Jana m-files. So the evidence is: Jana2020's own
distributed example suite (licence checked per file before any vendoring;
synthetic fixtures otherwise), the `io/CLAUDE.md` perturbation-fuzz
discipline (`test_readers_robust.py`), and cross-code number checks against
published Jana refinements. Weaker than the siblings', and the WP says so.

**The refusal is the deliverable for Jana's speciality.** Modulated and
composite structures are what Jana is *for*, and superspace groups are a
schema rietx does not have — so an `.m50` declaring modulation is refused by
name, exactly as the `.pcr` reader refuses a Fourier-component magnetic phase
(WP-1328). A user with such a file is told what they have, not handed a
truncated model. A *commensurate* magnetic phase is no longer on that list:
WP-1327 gave the package a moment model, and the TOPAS and `.pcr` readers now
read one into it (1328), so an `.m50` magnetic phase stated in its magnetic
cell with an operator list is read the same way. An incommensurate one is
modulation and stays refused.

**The writer rides the reader's tables, later.** Issue #148 pairs each
writer with its reader so both land against one spec table; Jana's writer is
the lowest-priority of that family until this reader has fixed the tables.
It is this WP's final, explicitly-later task, and its consumer is the
handoff workflow (refine here, finish in Jana for modulated work / charge
flipping).

### Inherited

- **2026-11-19, from [2150](2150-a-tied-cell-value-that-contradicts-its-symmetry.md):
  the reader refuses a cell its space group contradicts, by name.**
  The parameter table now refuses a tied cell entry (b and c to a on a cubic
  cell, b to a on a tetragonal or hexagonal one, β and γ to α on rhombohedral
  axes) further than `SYMMETRY_LENGTH_RTOL` (1e-5) or `SYMMETRY_ANGLE_TOL_DEG`
  from its source. Every other project reader calls
  `crystallography.symmetry.check_phase_cell_ties(phase, prefix="phases.N")`
  inside the boundary that turns a refusal into one naming the file
  (`io/projects/topas.py` is the shortest example). The Jana reader of PR
  #1627 was open when WP-2150 landed and does not call it, so a `.m50` whose
  cell contradicts its symbol is refused only later, by the table, without
  the file's name.
- **2026-09-16, from [1118](1118-foreign-model-files.md): the `write` arm
  publishes a registry member's writer, and a writer that is not the format's
  own file has no member to sit on.**
  `capabilities().project_formats[i].write` carries the exported name of that
  format's writer or `None`. GSAS-II's writers are `rx.write_gsas2_instprm` and
  `rx.write_gsas2_phase_cif`, the pair that program *imports*, so the
  `gsas2_gpx` member's `write` stays `None` and that is true: this build writes
  no `.gpx`. The pair is published in the manual and the skill instead, and a
  client asking the arm a GSAS-II-shaped question is told nothing. A `.m50`
  writer has its own member and fills the field. A writer aimed at some other
  file Jana imports meets the same gap, and closing it is a deliberate change
  to the arm rather than a writer hung on a member it does not write.

- **2026-09-16, from [1118](1118-foreign-model-files.md): a `.m50` states its
  symmetry operators, so its setting is read rather than assumed.** A bare
  Hermann-Mauguin symbol is two groups for 40 of gemmi's settings, and gemmi
  picks the first; a format that also writes the operations has already chosen.
  `crystallography.symmetry.setting_from_operators` takes the expanded group
  (centring and inversion included) and returns the setting matching exactly,
  which is where `.gpx` sends `SGData['SGOps']` × `SGCen` × `SGInv`. Measured
  there: 4 of 46 corpus phases state a bare two-setting symbol and every one
  is origin choice 2 where the symbol alone resolves to choice 1 — read the
  other way that is CuCr₂O₄ built as Cu₂CrO₄. Jana writes a symmetry-operation
  list in the `.m50`, so this reader is on the operator side of that fork and
  should not reach for `SPACE_GROUP_SETTING_ASSUMED`, which is the answer only
  for a format stating a symbol alone (`io/CLAUDE.md` carries the rule).
- **2026-09-16, from [1118](1118-foreign-model-files.md): the registry has a
  binary member now, and two of its rules are yours to inherit.** The GSAS-II
  `.gpx` reader went in first in `PROJECT_FORMATS`, because every other sniff
  decodes the head with `errors="ignore"` and meets a binary file as text with
  its bytes dropped. Two rules landed in `io/CLAUDE.md` with it and neither is
  about pickles. **A binary format's sniff is not its magic bytes**: 11 of 34
  real `.gpx` files carry no protocol header, so the test is "opens as one *and*
  names one of its own labels", and a Jana `.m50` claimed on a first line should
  expect the same kind of exception from its own writer. And **every schema
  object a conversion builds is built in one place, inside one guard**, so a
  pydantic `ValidationError` cannot reach a caller naming a `Parameter` instead
  of the file — `gsas2.to_structure` closes the class `read_gsas_prm` opened,
  and a `.m40` full of real refined values will find the same edges (a negative
  displacement parameter, an occupancy outside the schema's range).

- **2026-09-15 (2nd session), from [1118](1118-foreign-model-files.md): one
  vendor's several file kinds read a record through one function, and
  `io/CLAUDE.md` now says so.** A `.prm` and a `.EXP` are both GSAS, and their
  instrument records are the same records under different four-character keys.
  This package parsed three of them two ways for a milestone. The corpus hid
  it, because a whitespace split is right only while two optional fields stay
  blank. GSAS's grammar now lives in `io/projects/gsas.py`, public, and the
  `.prm` reader a package away calls it. **Staying outside the registry is
  about dispatch and never about parsing**, which is the clause aimed straight
  at a `.m50`/`.m40`/`.m41` trio: however this WP decides to claim the set, the
  three files want one Jana grammar module between them. Second rule from the
  same session, and the one no test runs: **a refusal's reason can expire**. A
  parser's reads are tested and its refusals are prose, so "no file establishes
  this" sat in the `.prm` doublet refusal long after the file establishing it
  had been committed. Audit the refusals whenever the parser gets sharper.

- **2026-09-15, from [1118](1118-foreign-model-files.md): the registry has a
  third member, and it moved a seam a Jana reader will meet.**
  `ProjectFormat.reports_at` is no longer two-valued — the GSAS `.EXP` reader
  repairs both while parsing and while building, so it declares `"both"`, and
  either single value would have dropped one channel in silence. Decide which
  end a `.m50`/`.m40` reader repairs at **before** writing it, and note that the
  meta-test now partitions both ways, so a channel that exists and is not
  declared fails rather than going quiet. Two smaller things worth copying: a
  fixed-format record is read by **column** and never by splitting on
  whitespace (a blank optional field re-assigns every token after it), and a
  sniff measures the head's **bytes**, because `head()` decodes UTF-8 with
  `errors="ignore"` and drops any byte that is not valid UTF-8.

- **2026-09-13, from [1118](1118-foreign-model-files.md): the registry this WP
  was gated on exists, and a Jana reader now has four things to fill in rather
  than a shape to invent.** `io/projects/registry.py` holds `PROJECT_FORMATS`,
  an ordered tuple whose order is behaviour, reached through
  `read_project_model`, which dispatches on **content**. A new member declares
  `name`/`title`/`extensions`/`sniff`, a `carries` list saying in words what the
  file holds beyond a structure, a `reports_at` of `"read"` or `"build"` saying
  which call takes a caller's diagnostics list, and its `matches`/`read`/
  `to_structure` callables; `refuses` stays `None` unless the format is
  recognised in order to be declined. Four consequences for this WP. (1) The
  answer stays the format's **own** model — a `JanaModel` beside `TopasModel` —
  never a shape shared across formats with a blank where a file is silent, which
  is the rule that decided the registry. (2) A `.m50`/`.m40`/`.m41` trio is a
  file *set* and no member declares a sniff for one, so how the trio is claimed
  is this WP's first question and the registry does not answer it: `matches`
  takes one path. (3) The member's `read` must be a top-level `rx.` export, and
  that fires two documentation gates the moment it lands —
  `tests/test_manual_api.py` on the public surface (`rietx.io.projects` is
  declared provisional, so the models inherit that tier, but the verb still
  needs a Part 1 chapter row) and `tests/test_skill.py` on
  `docs/skill/make_api_index.py`'s `SECTIONS`. (4) `io/CLAUDE.md` § Project
  readers now carries three further rules, all of which govern this reader.

- **2026-09-01, from [1118](1118-foreign-model-files.md): the package this
  reader belongs in now exists, and so do the two rules that govern it.**
  `src/rietx/io/projects/` landed with the TOPAS `.inp` reader (PR #98) — one
  module per format, exporting only format-named entry points, with the
  model→`Structure` conversion kept *module-level* (`projects.topas.to_structure`)
  precisely so a sibling format's `to_structure` cannot shadow it through the
  package export. `src/rietx/io/CLAUDE.md` § Project readers carries the two
  standing rules to follow here: **derive the obligations from the specification
  and use real files only to corroborate** (three of the TOPAS reader's six
  grammar corrections were invisible to any archive sweep, so a sweep-and-fix
  loop finds one dialect's bugs and never the silent ones), and **a project
  reader refuses where a pattern reader would repair**, because its output is a
  whole model and a caller cannot see which part came from the file.
  The mechanism both rest on is worth copying rather than reinventing:
  `io/projects/coverage.py` declares one **stance** per construct of the format
  (read / ignored / reported / refused) with the argument for it, and its scope
  table is partitioned by test against the format's own keyword tree, so a
  construct with no stance fails rather than being dropped in silence.
  **What has still not landed is the thing this WP depends on**: there is no
  `PROJECT_FORMATS` registry beside `PATTERN_FORMATS` and no `capabilities()`
  arm — `read_topas_inp` is reached by importing it, and whether these readers
  become top-level `rx.` exports is still open. 1118's first task, unchanged.

## Non-goals

- **Not single-crystal projects, not `.m90` data files.** Powder protocol
  only; the pattern goes through `read_pattern` as ever.
- **Not superspace/modulated support** — refused by name; a schema for it is
  nobody's current plan.
- **Not Rietica or XND** — issue #196 widens the family beyond the majors;
  recorded on [1118](1118-foreign-model-files.md), deliberately unscheduled.
- **Not the registry design** — 1118's first task owns the shape this
  plugs into.

## Tasks

- [x] Spec tables for `.m50`/`.m40`/`.m41` from the Jana documentation
      (source files closed; `ATTRIBUTION.md` row), with the refusal list
      (modulation, composites, an incommensurate magnetic phase) written
      first; a commensurate magnetic phase reads through 1327's model, as
      the TOPAS and `.pcr` readers do (1328). *2026-11-16: the tables are
      `jana.M50_STANCES` and the module docstring; the documentation
      describes no magnetic keyword, so a commensurate magnetic phase is
      refused too (Handover log).*
- [x] The reader: triplet → model, the refine keys on it, under the 1118 contract,
      every uncarried construct named in diagnostics. *2026-11-16:
      `io/projects/jana.py` (`read_jana`, `to_structure`), not yet in the
      registry (Handover log).*
- [ ] Carry the refine keys, which are parsed onto the model, to the built
      structure once a flag can record that it came from a file (WP-2341, task
      B2), with a warning where a site's keys name fewer directions than it
      allows.
- [ ] Fixtures: Jana-distributed examples licence-checked per file, else
      synthetic; perturbation fuzz in `test_readers_robust.py`'s arm;
      cross-check against at least one published Jana refinement's numbers.
- [ ] Verify the three conventions read from the manuals' prose against
      Jana's own output (root `CLAUDE.md` § Conventions; PR #1627 review,
      2026-11-23): the `ai` convention, U → Biso through 8π², and the `.m41`
      cell units. One real refinement with an atom on a special position,
      read locally and compared field by field with the CIF Jana exported
      from it; nothing needs vendoring. Until this is done the reader's
      docstring states them as unverified assumptions and the reader stays
      out of `PROJECT_FORMATS` (the next task waits on this one). The same
      files answer two more (PR #1627, round 8):
  - A site printed near a special position but not on it (an occupancy of
    0.333 on six images; `ai` 1.0 beside a mirror, building 4 of 8 atoms) is
    left as read. If a real file shows that Jana prints such positions, the
    change goes to the maintainer with it.
  - A `.m41` cell far from the `.m50`'s is not reported. A real file shows
    whether Jana rewrites the `.m50` cell after a run, and that decides it.
- [x] Classify every name the reader meets, as `io/CLAUDE.md` asks of a
      project reader, before it joins `PROJECT_FORMATS`: `REFINE` commands
      other than `autkeys` and the constraints (not read), and the `.m41`
      sections that change intensities (on the model, not reported).
      *2026-12-26: `tests/test_import_loss.py`'s Jana rows (Handover log).*
- [ ] `capabilities()` model-format arm entry, skill routing-row widening
      (SKILL.md byte budget — see 1118's Inherited), manual section,
      provenance rows.
- [ ] Later, after the tables have settled: the `.m50/.m40/.m41` writer,
      naming what did not cross (issue #148's pairing).

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_reader_mfile.py tests/test_readers_robust.py   # first module is new, this WP's
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

The bar: a distributed-example triplet round-trips to a model whose protocol
matches its published refinement field for field; a modulated `.m50` refuses
naming modulation; fuzzed files refuse naming the file, never a parser
exception.

The shipping PR carries `Closes #147`.

## References

- Issue #147; issue #148 (the writer pairing); issue #196 (the family
  boundary).
- Petříček, V., Dušek, M. & Palatinus, L. (2014), *Z. Kristallogr.* **229**,
  345 — Jana2006/2020; the m-file layouts are in its documentation.
- [1118](1118-foreign-model-files.md) — the contract, licence fences, and
  registry this reader plugs into.

## Handover log

- **2026-12-26** (ghostshift runner, branch `import-loss-1226`) — every field the reader parses is
  now sorted, and a test plants another value in each to check the sorting.
  **What it means:** a set that Jana refined with a preferred orientation or an absorption now says
  so when it builds. Before, the built structure lacked the term in silence.
  - A `.m41` section is sorted by the words of its own title, since no manual in reach lists the
    titles. Orientation, texture, absorption, roughness and extinction are a warning
    (`IMPORT_CORRECTION_NOT_CARRIED`). Shift, background, Gaussian, Lorentzian and asymmetry are in
    every set and say nothing. Any other title is named with its values as unknown.
  - `JanaModel.refine_commands` holds the `REFINE` lines other than `autkeys` and the constraints.
    A build names them (`IMPORT_SETTING_NOT_CARRIED`), except `cycles` and `damp`.
  - Still open, and each needs Jana's own output or a ruling: the refine keys (WP-2341 B2), the
    fixtures, the three conventions, the registry entry and the writer.
- **2026-12-23** — round 8 of the review of PR #1627, after #2464 (WP-2341).
  **What it means:** a structure built from a Jana set now leaves every
  parameter to the plan, as the other project readers' do, so a later fit can
  free one that Jana held.
  - The refine keys stay on the model and are written to no `vary`. Carrying
    them waits for a flag that records that a file set it (WP-2341, task B2).
  - `JANA_REFINE_KEY_MERGED` is removed, since no key is merged into a flag now;
    the reader has six codes. When the keys are carried, the warning and
    `held_directions` can come back from commit `44fa3a5d6`.
- **2026-12-23** — a defect review and `/code-review` of the whole diff, PR #1627.
  **What it means:** statements the reader used to pass over in silence are now
  refused by name or reported, so a set that builds is closer to the one Jana ran.
  - *Refused now:* a nonzero overall temperature factor; nonzero extinction
    parameters; a phase with no atoms; two phases of one name;
    a named `.m41` block at another phase's position; a magnetic (primed) symbol
    and one whose group is not the operators'; a phase stating neither lattice
    letter nor group number; a control section without its `end`; an atom the
    header does not count; an isotropic atom stating U22..U23; an atom type with
    no form factor here; two cell sections for one phase; key digits other than
    0 and 1.
  - *Reported now:* keys on zero extinction parameters; a constraint that is not the first
    command on its line, or is spelt out, cut short or run into its colon.
  - *Read right now:* keys only on symmetry-fixed components free nothing; a key
    on a tied cell length frees the one it follows; an `ai` printed as zero is an
    absent atom; labels a phase cannot hold are renamed (`ATOM_LABELS_RENAMED`).
  - *Since the first entry below:* `JANA_NOT_CARRIED` was split on 2026-11-25, so
    the reader has seven codes, and PR #1607 has merged. The registry member now
    waits only on the verification task above. WP-2150's tie check reaches a Jana
    cell through the `ParameterTable` the build makes, inside the guard that
    names the file.
  - *Open:* a site printed within 5e-4 of a special position but not on it. Its
    `ai` settles the atoms per cell, which the shared merge gate does not know, so
    `SITE_TWINS_KEPT` offers an occupancy the file does not mean; and a site the
    gate moves can build short (both cases are on the verification task).
- **2026-11-17** — review fix-ups on PR #1627 (ghostshift). An anisotropic
  tensor whose symmetry tie misses only in its last printed digit (U12 =
  U11/2 on P6₃/mmc 2c, printed 0.012347 / 0.006174) is moved onto the site's
  form within the print, as the CIF reader does, and named in
  `JANA_NOT_CARRIED`; one off by more is still refused. `.m41` phase blocks are
  matched to the `.m50` phases by name where both name them, and two lists of
  names that differ are refused naming both files. A command on the REFINE
  section's own line (`refine restric O1 1`) is read. `where` points a snapped
  ai at `.occ`. `tests/test_reader_mfile.py`: 53 passed.
- **2026-11-16** — first slice, ghostshift runner, PR #1627. **What it means:** rietx
  can now read a Jana powder project (the `.m50`/`.m40`/`.m41` trio) into the
  file's own model and build a `Structure` from it with Jana's refine keys on
  `vary`, its space-group setting taken from the operators the file lists, and
  each site's occupancy recovered from Jana's `ai` through the site multiplicity.
  The honest cost, found first: **Jana publishes no description of its modern
  files.** The only layouts in print are the Jana98 manual (keyword grammar,
  `.m40` in symbolic form) and the Jana2000 manual part 1 (the multiphase
  organisation and one annotated `.m41`); neither states a column or a Fortran
  format, and nothing at all describes a magnetic keyword. So this reader is the
  Jana98/2000 grammar and refuses everything outside it by name, and no real
  Jana2020 file has been through it.
  - *Done:* `io/projects/jana.py` (`read_jana`, `to_structure`, `JanaModel`,
    `M50_STANCES` — one stance per Table 9 keyword); refusals by name for
    modulation (`ndim`>3, `qi`/`qr`, `commen`/`tzero`, superspace symbol, wave
    counts, the `.m40` commands section), composites, twins, rigid bodies,
    anharmonic/TLS ADPs, the beta form, any keyword outside Table 9, a missing
    part-I `end`, run-together positive values, an occupancy past one;
    `ATTRIBUTION.md` row; three codes (`JANA_KEYS_MAY_BE_IGNORED`,
    `JANA_CONSTRAINTS_NOT_CARRIED` at read, `JANA_NOT_CARRIED` at build) with
    help, audit and skill rows, and silence pairs for the two warnings (`JANA_` joins
    `FOREIGN_FILE_PREFIXES`). Fixtures are **synthesized** from the manuals
    (`tests/test_reader_mfile.py`, 48 tests incl. a truncation arm): the Jana2020
    licence covers the program and documentation and says nothing of example
    data, and the Jana2000 example archives state no terms, so nothing is vendored.
  - *Deviations from the WP text:* (1) a **commensurate magnetic phase is
    refused**, not read through 1327's model, because no document says how Jana
    writes one; (2) the setting comes from `gemmi.find_spacegroup_by_ops` on the
    expanded group (an equality, and a stated number that disagrees is refused),
    which covers what `setting_from_operators` would; (3) the fuzz arm lives in
    the new test file, not `test_readers_robust.py`, which open PR #1607 edits.
  - *Not done:* registry member in `PROJECT_FORMATS` (claiming a trio by its
    `.m50`), the `capabilities()` arm, the top-level `rx.` export, the manual
    section and the routing row (item 4 — the registry change fires
    `test_capabilities.py`, which #1607 also edits, so land it after #1607);
    a cross-check against a published Jana refinement (needs a real file);
    the writer (item 5).
  - *Measured* (`[dev]` venv): Linux-workstation canary on d14bb4c4a,
    1 failed / 176 passed (the skill-row gate, fixed in 0372ef598), 35 s, 435 MB,
    4 pinned cores, 166 % CPU; fast suite (`-n 8`, Linux): on 0372ef598, 14899 passed / 280 skipped / 32 xfailed / 1 failed in 452 s (5.8 GB, 760 % CPU on 8 pinned cores); the failure was `test_portability` (three test-file `write_text` calls without `encoding=`), fixed in the next commit and re-run alone with `test_reader_mfile.py`: 64 passed.
    `python -m tests.reader_output`: exit 0, unchanged.
  - *Review:* a read-only reviewer found 11 issues; fixed in d14bb4c4a: positive
    run-together values read as plausible wrong cells, non-finite values escaping
    unnamed, `formtab` tables misread as keywords, repeated operators refused, rows
    after the declared atoms ignored (now counted and named), a missing `.m41`
    `end` silently dropping part II, keywords before the first `phase` dropped,
    no-operator phase built as P1, occupancy past one, `x1 x2 x3` operators, and
    the `ParameterTable` refusals now raised at build naming the file.
  - *Questions for the maintainer (not decided here):* (a) a `.m50` that
    **states** `autkeys 1` is read with a definite warning that the keys are not
    the refined set; should it refuse instead? (b) an occupancy within `ai`'s
    printed precision of 1 is snapped to 1 and reported; is that repair wanted, or
    keep the arithmetic value? (c) is refusing commensurate magnetic Jana phases
    acceptable until a real Jana2020 magnetic file is in hand?
  - *Generality* (the judge's verdicts, condensed from its report; the
    author's answers in italics):
    - JANA_CONSTRAINTS_NOT_CARRIED (code): **holds**, with a detection gap.
      Reporting rather than acting matches GSAS2_GPX_CONSTRAINT_NOT_CARRIED;
      tier 1 right for a record. Against: detection was `head.startswith(...)`
      inside a section headed exactly `refine`, so an abbreviated header or
      command dropped its ties silently; it fires only into
      `read_jana(diagnostics=)`. Would change it: a test that abbreviated forms
      fire. *Author: fixed in d14bb4c4a — header and commands match by
      three-letter-or-more abbreviation, tested.*
    - JANA_KEYS_MAY_BE_IGNORED (code): **weak**. Treats "autkeys absent" and
      "autkeys 1 stated" as one case, but the file settles the second; under
      WP-1118's stated-key rule a stated 1 should be refused or given a definite
      message. The absent case: warning is the cheapest honest answer; the
      firing rate on real Jana2020 files is unmeasured. *Author: the stated-1
      case now has its own definite message (d14bb4c4a); refuse-or-warn is
      question (a) above, for the maintainer.*
    - JANA_KEYS_MAY_BE_IGNORED.suggestion: **holds**.
    - JANA_NOT_CARRIED (code): **weak**. Missing from the record: the `.m50`'s
      f′/f″/fneutron and the discarded `.m50` cell; the merged-key case shares
      an info with the scale, `where=` the scale only. *Author: fixed in
      d14bb4c4a — f′/f″/fneutron, the `.m50` cell when it differs, trailing
      `.m40` rows and snapped occupancies are named, and `where` carries the
      affected atoms; the merged case stays in this code, naming
      `Phase.floating_origin`.*
    - JANA_NOT_CARRIED.suggestion: **holds**.
    - (a) scale seeded at 1e-3: **holds** (convention, as gsas/gsas2; recorded
      with the file's own value).
    - (b) one-flag coordinate merge: **holds** on the action (ParameterTable
      frees a site's DOFs together, params/vector.py:1688), **weak** on the
      record: a polar group's held axis is freed and the message did not name
      `floating_origin`. *Author: now named (d14bb4c4a).*
    - (c) inert biso from the trace/3: **holds**; `adp.u_equivalent` is exact.
      *Author: switched to `u_equivalent` (d14bb4c4a).*
    - (d) occupancy not snapped: **weak** — rounding to `ai`'s printed six
      decimals is arithmetic and can be reported; a full site read 0.999984.
      *Author: snapped to 1 within the printed precision and reported
      (d14bb4c4a); question (b) above.*
    - (e) `.m41` cell preferred: **cannot tell** without a manual page; nothing
      recorded the `.m50` cell. *Author: the `.m50` cell is now named when it
      differs; the preference stays (the keys exist only in the `.m41`).*
    - (f) autkeys absent read as 1: **holds** for the absent case.
    - (g) unknown keywords refused, unique prefix accepted: **holds** on the
      refusal, **weak** on abbreviation — uniqueness is against this reader's
      vocabulary, not Jana2020's. *Author: an ambiguous-prefix refusal is now
      tested; a minimum prefix length is not in M98.*

  - **Next:** (1) after #1607 merges, the registry member and its gates (item 4);
    (2) obtain one real Jana2020 powder set with a stated licence (or ask the
    Jana authors for a format note) and run it through, since every layout here
    is from 2000-era manuals; (3) the published-refinement cross-check; (4) the
    writer.
- **2026-09-01** — created, from issue #147 (2026-09-01 triage). Settled:
  the contract and the refusal list; blocked on 1118's first task for the
  answer's shape; first own item is sourcing the distributed examples and
  their licence status.
