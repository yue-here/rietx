# WP-1813 — fragment I/O: XYZ, Z-matrix write, SMILES behind an extra

Milestone: rigid-bodies · Status: 🔄 2026-12-23 — a reference triple that misplaces its atom is refused (PR #2558); XYZ, Z-matrix write (#1610) and SMILES (#1961) landed; the skill row waits on the rigid-body export (WP-1812)
Depends on: 1802
Priority: P4 2026-10-06 — a fragment can already be built by hand or from a Z-matrix

## Goal

A `Fragment` reads from XYZ, writes as a Z-matrix, and builds from SMILES when an
optional extra is installed. This is chunk R12 of issue #561, sized M.

## Context

- **The XYZ read is this WP's alone** (folded from 1319's 2026-10-09 inherited
  note: 1319 narrowed to #756's CIF writer chunks and gave up its XYZ half). It
  lands on 1802's `Fragment` in `crystallography/fragments.py`, not in `io/`,
  whose readers are pattern readers; molecular XYZ does not collide with the
  `xy`/`.xye` pattern reader.
- Bare XYZ carries element symbols and Cartesian coordinates and nothing else (no
  cell, no bond order, no aromaticity, no symmetry), so a coordinate-only file is
  untrusted for an aromatic or multiple-bond body, and any space group at placement
  is the caller's claim. The `solution case 1` run (1510 has the source,
  2026-09-28) built its ideal aromatic ring and its hydrogens by hand, which is this
  WP's use case.
- Bonds are declared, never perceived from geometry (WP-1319's rule), so an XYZ read
  needs its bonds from somewhere else: the caller declares them.
- **Licensing:** RDKit (BSD-3) only, never OpenBabel (GPL-2). XYZ and the Z-matrix
  are built from their format definitions; no other program's source is opened.
- It touches no v1.6 file.
- The tier of each rule this WP adds: none is a physics threshold or an automatic
  action. The XYZ refusals are format facts. The Z-matrix writer's choice of
  reference atoms is a construction convention (the geometry it encodes is the
  same either way, though WP-1814 makes it matter: see its `### Inherited`), and it
  writes an angle as exactly 0° or 180° where the atom sits on its reference line
  within `COLLINEAR_TOL`, moving it by at most r·1e-6 Å. That constant's row is tier 1
  (WP-2006, `ee2291849`, 2026-11-17), and its evidence now names this second use:
  `from_zmatrix` asks it of a different triple (B, C, D) and refuses rather than moves,
  while `to_zmatrix` moves an atom by at most r·1e-6 Å, a numerical floor far below any
  coordinate esd. The XYZ
  element spelling and token grammar are format facts (tier 1).

### Inherited

- **2026-12-23, from the review of PR #2051 (merged as `69742dcdc`): `to_zmatrix(refs=...)`
  should refuse a reference triple that is nearly collinear.** The call refuses a triple only when
  it is collinear as placed. One a little off its line passes, and the rebuilt fragment's
  distances can move by 0.22 Å
  (`test_the_writer_takes_the_best_conditioned_dihedral_reference`, `tests/test_fragments.py`).
  The docstring states this today. *Settled by Claude under design rule 4* in that review: a value
  the call cannot honour raises, naming the argument and the fix. The alternative was the docstring
  sentence alone. **The test needs no new threshold:** rebuild the fragment from the lines, compare
  its distances, and refuse past the tolerance the writer's own choice of references keeps. The
  docstring's "carry no such promise" sentence and the test's 0.22 Å arm change with it.
  Checked against the tree at `95fc17323`.

## Non-goals

- Rebuilding a body from CIF flags (WP-1810's non-goal).

## Tasks

- [x] XYZ read
- [x] Z-matrix write
- [x] SMILES behind an extra, with a refusal naming the extra when it is absent
- [x] Tests (the acceptance below)
- [x] `to_zmatrix(refs=)` refuses lines that do not put an atom back (PR #2558)
- [ ] Skill: a reference row for the new readers

## Acceptance

- Benzene built from SMILES has a planar template.
- An install without the extra refuses, naming the extra.

## References

- Issue #561; PR #596; WP-1319.

## Handover log

- **2026-12-23** (ghostshift runner, PR #2558) — A Z-matrix written from reference atoms that lie
  almost on a line could describe a different molecule, with no word. `to_zmatrix(refs=)` moved an
  atom by 0.22 Å in the test that documented it. The call now refuses and names the three atoms.
  - *Why it happens.* An atom within 1e-6 of a line is written exactly on it. That moves it about
    1e-6 Å, and a nearly collinear triple containing it magnifies the move.
  - *Built.* `fragments.check_placement` places the lines again, lays them on the original by a
    proper rotation, and refuses past `ZMATRIX_REBUILD_TOL`, 1e-4 Å.
    `bodies.zmatrix_body_from_atoms` had the same silent loss and calls it too: 53 of 7 310 random
    bodies were past the bar, the worst by 0.51 Å.
  - *Why not an angle.* Triples down to a sine of 1e-6 rebuild to 3e-10 Å when no atom was moved, so
    an angle cut would refuse sound templates. Every triple above a sine of 0.1 put atoms within
    7e-6 Å (10 011 fragments), and the writer's own choice within 6e-6 Å (6 084).
  - *Settled by Claude; the refusal itself was settled in PR #2551's note.* The draft compared
    distances. The blind check reasoned that a half-plane turned by 180° gives a mirror image with
    every distance kept. A search found one: the atom comes back 1.5 Å on the other side of its
    plane and no distance moves by more than 1e-5 Å. So positions are compared, and
    that case is a test. Alternatives: the angle cut; the chooser's own worst loss as the bar, which
    refuses sound triples; having the body builder pick another reference by itself, which changes
    the torsion a refined internal means and waits for a case.
  - *Generality.* `ZMATRIX_REBUILD_TOL` was judged **weak** on the draft: a near-planar molecule
    hides an out-of-plane shift from its distances, and "1e-3 A" had no source. Comparing positions
    answers the first. The row now cites `RIGID_BODY_INVARIANCE_TOL`'s arithmetic, that a coordinate
    typed to three decimals is off by up to 5e-4 Å. Tier 1 fits. The judge would send the row to
    the maintainer as an automatic refusal. His trigger covers verdicts over fit metrics or
    residuals, and this is neither, which the `decision-check` confirmed.
  - *Next.* The skill row, with WP-1812.

- **2026-12-20** (ghostshift close-batch, PR #2427) — PR #1961 (Mike's) merged on
  2026-12-06 as `a3caf756b`. Building a rigid-body template from a SMILES string is now on
  `main`, behind the optional extra `rietx[smiles]`. The 2026-12-02 entry below describes
  the code that merged; the branch's only later commit merged `main` into it. Both
  acceptance lines hold and four of the five tasks are ticked. The fifth, the skill row,
  lands with the rigid-body export in WP-1812, so the WP stays 🔄. No code changed in this
  session.
  - *Done.* The Status line now says SMILES landed. The maintainer's review (round 1 at
    `acb9f0baf`, https://github.com/yue-here/rietx/pull/1961#issuecomment-7444832603)
    asked for nothing before merge. Its note 3 said the PR's hunk in WP-1812's
    `### Inherited` goes beyond what CONTRIBUTING hands a contributor. The review took that
    hunk as the project's own fold of the skill-row task, so it stands as merged. Its note 4
    is now a second WP-1812 `### Inherited` entry: the export owes SMILES a `capabilities()`
    feature flag and a fresh look at the names `from_smiles`, `force_field` and `hydrogens`.
  - *Measured in the review* (macOS arm64, Python 3.12.10, `[dev,jax,smiles]`, RDKit
    2026.09.3, merged onto main `dde20c7f9`): `tests/test_fragments.py` 79 passed; fast
    17 117 passed, 281 skipped, 31 xfailed, 0 failed; slow 997 passed, 20 skipped, 18
    xfailed, 1 xpassed, 0 failed. `tests.audit_delta` changed no row and
    `tests.reader_output` exited 0. `import rietx` loads no `rdkit`. Nothing was re-run for
    this entry.
  - *Not taken.* The review's notes 1 and 2 were marked non-blocking and are still open on
    `main`. A non-int `max_iterations` raises `ValueError`, where a non-int `seed` raises
    `TypeError`. The message for several unassigned centres reads "atom 1 (C); atom 4 (C)".
    Mike's open PR #2051 carries #1610's three follow-ups and the `read_xyz` encoding
    message, and neither of these.
  - *Next:* the skill row, with WP-1812's export. When #2051 merges, its merge record is the
    next entry here.

- **2026-12-02** — A rigid-body template can now be built from a SMILES
  string, once RDKit is installed through the new optional extra
  `rietx[smiles]`, which the maintainer approved on #1617. Without RDKit the
  call refuses and names the extra. Three things a string does not settle are
  left to the caller, because competent users differ on each: the force field
  that relaxes the embedding, whether the template keeps its hydrogens, and the
  configuration of any stereocentre or double bond, which the string must
  assign. Both acceptance lines hold. The skill row still waits on the
  rigid-body export, now an Inherited entry in WP-1812.
  - *Done.* `fragments.from_smiles(smiles, *, hydrogens, force_field, seed=0,
    max_iterations=2000)`: ETKDG v3 embedding with hydrogens, then MMFF94,
    MMFF94s, UFF or none; bonds the string's (declared, as WP-1319's rule
    asks); species the element, an isotope label kept (`[2H]` is `2H`),
    formal charge dropped as `from_xyz` drops it. Refused: unparsable or
    unsanitisable strings (RDKit's message), empty, `*`, disconnected
    (`.`-separated) molecules, an unassigned stereocentre or double bond
    (named), a force field without parameters (the fix named), a
    non-converged minimisation, a seed outside 0 to 2³¹ − 1, a bad
    `force_field` (`_nearmiss.check_choice`, registry `SMILES_FORCE_FIELDS`).
    `pyproject.toml`: `smiles = ["rdkit>=2024.3.2"]`, not in `[dev]`. Nightly
    `full` installs `[dev,jax,smiles]` and asserts RDKit imports, so it is the
    one CI job running the RDKit tests; per-push CI runs only the two that need
    no RDKit. Install page row; release note `wp1813.new.md`.
    `capabilities()` is unchanged: it lists backends' optional dependencies,
    and nothing in `fragments` is exported. No lock file in the repository.
  - *Measured.* `tests/test_fragments.py` (worktree venv, macOS arm64,
    Python 3.12, numpy 2.5.5): 79 passed with RDKit 2026.09.3; without RDKit
    67 passed, 12 skipped. On `origin/main`'s `src` the 14 new tests fail,
    each on an `AttributeError` (no `from_smiles`; one, no
    `SMILES_FORCE_FIELDS`), and main's 65 pass. Workstation fast run on
    3c368d960 (`-m "not slow" -n 8 --dist loadgroup`, the workstation's
    `rietx-py312` venv without RDKit, tree on `PYTHONPATH`, Linux x86_64):
    16723 passed, 317 skipped, 31 xfailed, 0 failed in 485 s. The floor: under
    numpy 2.5.5 the 2023.9.1, 2023.9.6 and 2024.3.1 wheels segfault on
    import, and 2024.3.2 passes the 14 SMILES tests. `audit_delta`: no row
    changed. `reader_output`: unchanged. Benzene's C–C bonds span 0.017 Å
    from the bare embedding and agree within 1e-5 Å after MMFF94 (seed 0).
  - *Generality* (judge, Opus, on the first cut; summarised from its report).
    `max_iterations=2000` **holds** (it only refuses). The required
    `hydrogens` **holds**. The disconnected refusal **holds**. The species
    policy **holds**. The floor **holds**, but `full` should assert RDKit
    imports (taken). A default `force_field="mmff94"` was **weak**: MMFF94s
    (Halgren 1999) is a named dissent for crystal-like geometry, so the choice
    is now the caller's. `seed=0` **failed** on its stereocentre half (Rule 1:
    an open choice in the input is surfaced, never settled by a seed), so an
    unassigned configuration is now refused.
  - *Citations.* Crossref resolves all five (ETKDG 2015, ETKDG v3 2020, MMFF94
    1996, MMFF94s 1999, UFF 1992) with matching authors, volume and pages.
    None is held, so the claim-support fact-check did not run; they are rows
    in our fetch list.
  - *Gotchas.* RDKit's `MolFromSmiles(..., sanitize=False)` leaves `/` and `\`
    unperceived, so every double bond reads as unassigned; the reader
    re-parses with sanitisation after `DetectChemistryProblems`. A negative
    seed means "random" to RDKit. A UFF type check logs to stderr unless
    wrapped in `rdBase.BlockLogs`.
  - *Next:* the maintainer reviews the PR. If he prefers a default force
    field, MMFF94s is the judge's candidate and wants CSD-mean geometries over
    a few molecule classes as evidence. `Fragment` records neither the force
    field, the seed nor the RDKit release that built it: a provenance field is
    a design question for the rigid-body record, not taken here. The skill row
    lands with WP-1812.

- **2026-12-01** — PR #1610 merged as `8c3448541`, after a second review round
  (https://github.com/yue-here/rietx/pull/1610#issuecomment-7311752221). The XYZ read
  and the Z-matrix write are on main. SMILES stays held under issue #1617, so the WP
  stays 🔄.
  - *Measured* on the merged tree (main ab2df3467 plus head 7b71a8321; macOS arm64,
    Python 3.12, `[dev,jax]`): fast 16373 passed, 275 skipped, 30 xfailed, 0 failed;
    slow 977 passed, 20 skipped, 17 xfailed, 1 xpassed, 0 failed. CI green on
    680ae0110 against main 38f192b97.
  - *Follow-ups*, offered to Mike for his `read_xyz` PR. (1) The `COLLINEAR_TOL` audit
    row should cite `test_the_writer_takes_the_best_conditioned_dihedral_reference`
    (`tests/test_fragments.py`), not the acetylene test, and say the bound is per atom.
    (2) Given `refs=`, a nearly collinear reference triple moves the round-trip
    distances by 0.22 Å with no refusal, so `to_zmatrix`'s round-trip promise needs
    qualifying, or the case refused. This ties to WP-1814's first `### Inherited`
    entry. (3) The audit rows `INERTIA_RANK_TOL` and `_COINCIDENT_A2` cite stale line
    numbers.
- **2026-11-16** — A rigid-body template can now be read from a bare XYZ file, with
  its bonds declared by the caller, and written back out as a Z-matrix that rebuilds
  it exactly, mirror image excluded. The SMILES route is not started: it adds RDKit as
  an optional extra, a dependency decision that is the maintainer's, and the WP's
  acceptance and its skill row hang on it or on an export that does not exist yet.
  PR #1610; the leftovers are issue #1617.
  - *Done.* `fragments.from_xyz` / `read_xyz` (one bare frame; elements as symbols in
    any case or atomic numbers, stored in standard spelling; plain decimals only;
    refusals by file and line; CRLF and BOM read). `fragments.to_zmatrix` (lines in
    `from_zmatrix`'s form; references the caller's or chosen: b bonded-then-nearest,
    (c, d) the best-conditioned pair; on-line atoms written at exactly 0°/180°).
    Inherited pruned into Context (1319 gave up its XYZ half; the read lands beside
    `Fragment`, not in `io/`). Premise checked against main bc77a934e: no XYZ structure
    reader and no Z-matrix writer existed.
  - *Not done, and why.* SMILES (dependency ruling); "Tests (the acceptance)" (both
    acceptance lines are SMILES; the XYZ and Z-matrix tests landed with their code);
    "Skill row" (nothing in `fragments` or `bodies` is exported, and the skill's API
    pages are generated from `rx.`). All three in #1617.
  - *Measured.* `tests/test_fragments.py` 56 passed, 31 more than main's 25 (worktree
    `.venv` `[dev]`, macOS arm64). Workstation canary (5 files, `-n 4`): admitted
    `running=1`, commit and tree `rietx.__file__` printed, 151 passed, 69 s, 435 MB,
    154 % on 4 cores. Workstation fast run on 374da3acc (`-n 4 --dist loadgroup -m "not slow"`, the workstation's
    `rietx-py312` venv with the tree on `PYTHONPATH`, Linux x86_64, beside other jobs):
    14881 passed, 280 skipped, 32 xfailed, 0 failed in 1604 s, 6.1 GB, 391 % on 4
    cores; the `-n 8` try was never admitted (co-tenant CPU cap) and was stopped. The
    added tests cost 0.15 s in all (junit, `tests.added_test_times`). No main control
    run: the change moves no measured number. `python -m tests.reader_output`:
    exit 0, unchanged. Positive control: flipping the writer's dihedral sign fails 3
    tests.
  - *Review* (read-only agent, high effort). One narrow bug fixed: the first
    acceptable dihedral reference could be a triple barely off its line, which a
    0°/180° write's ~1e-6 Å move turned by O(1), 0.22 Å in the distances; the
    chooser now takes the best-conditioned pair (regression test added). XYZ
    hardening taken: labels and `X` refused, `nan`/`inf`/`1_0`/`1.0D0` refused,
    ASCII-only digits, `\n` line ends, `utf-8-sig`, a `None` reference a
    `ValueError`. Nothing declined.
  - *Generality* (judge, unedited verdicts in brief): XYZ element spelling **holds**;
    `_DIGITS`/`_DECIMAL` **hold**; the reference chooser **weak** (prospective: once
    WP-1814 refines internals the choice decides which torsion an esd is about;
    author's answer: written into 1814's `### Inherited` as that WP's question); the
    0°/180° write **weak** (its ground was wrong: `COLLINEAR_TOL` was `unaudited`
    when written, and this is a second use; author's answer then: Context corrected,
    handed to WP-2006's `### Inherited` to tier; since 2026-11-17 the row is tier 1,
    and in round 1 of #1610 its evidence was extended to name this use).
  - *Gotchas.* `str.splitlines` splits on `\f`, `\v` and `\x85`, which can sit in an
    XYZ comment line; the reader splits on `\n`. Python's `float` reads `nan`, `inf`
    and `1_0`, hence the decimal grammar.
  - *Next:* the maintainer rules on RDKit as an extra (#1617). If yes, add the extra,
    `from_smiles` with the refusal naming it, and the two acceptance tests; then the
    skill row lands with whatever WP exports the rigid-body API.
- **2026-10-06** — created by WP-1803's re-cut, from #596's proposal.
