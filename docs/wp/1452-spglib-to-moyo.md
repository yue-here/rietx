# WP-1452 — spglib to moyo, once

Milestone: unscheduled · Status: ⬜
Track: The repo's own process
Depends on: 1327, 1418, 1419 (the v1.6 magnetic PRs carry most of the call sites)
Priority: P3 2026-12-19 — P2's row since #2316 and #2322 (the setting a bare label names, a decision with a named user that difference 1 waits on; PRs #2315 and #2323 have merged), down a rung: nothing here starts until the maintainer answers it. Yue set the direction (moyopy for everything, at some point) with no date

## Goal

rietx calls moyopy wherever it calls spglib today, in one migration. Every
magnetic group round-trips, and every place the two libraries give
different answers is either matched or shown to be the right one.

## Context

**Direction, ruled by Yue 2026-11-03** (in chat): rietx moves from spglib to
moyopy "for everything at some point". moyopy is the Python binding of moyo,
spglib's Rust successor (`spglib/moyo` on GitHub, MIT OR Apache-2.0). The
reason is one symmetry dependency with a maintained Python API that exposes
Wyckoff data. spglib's Python API (2.7) does not expose it, so rietx rebuilds
or ports what it needs. WP-2085 needs the first printed coordinates of each
Wyckoff position. It waits for this migration and reads them from moyopy's
`WyckoffPosition.coordinates` (ruled by Yue 2026-11-03). No milestone is
set. The first task is an inventory only.

Issue #426 (2026-09-23) and the maintainer's reply on its thread the same
day, which took the timing decision: **one migration, after the v1.6
magnetic PRs land**, so no in-flight branch is ported twice. No WP moves
the package to spglib's new error mode. moyo makes that moot, and the
`DeprecationWarning` noise (about 1530 from `test_magnetic_operators.py`
alone) is bearable until then.

**Call sites on `main`**, checked at `644dff84`: ten `spglib.` calls in
three files. `crystallography/magnetic/operators.py` has seven
(`get_magnetic_spacegroup_type`, `get_magnetic_symmetry_from_database`,
`get_spacegroup_type`, `get_magnetic_spacegroup_type_from_symmetry`).
`crystallography/wyckoff.py` has one `get_symmetry_dataset`, and
`indexing/reduce.py` has two. Since PR #389, `magnetic/isotropy.py` also
imports `spglib.error.SpglibError`. The magnetic branches will add their
own sites. The issue's table maps each call to its moyopy 0.19.0
counterpart (`MoyoDataset`, `SpaceGroupType`, `HallSymbolEntry`,
`MagneticSpaceGroupType`, `magnetic_operations_from_uni_number`,
`MagneticSpaceGroup`).

**The one semantic difference the reporter found.** moyo identifies a group
only from **primitive-basis** operations. Conventional-cell operator lists,
which rietx holds, fail on every centred group. The migration needs a
reduction step before identification.

**Why moyo**: spglib 2.7.0 fails the 1651-group round trip on UNI 282 →
275, 283 → none and 284 → 277, the three type-4 groups filed under No. 37
whose operators are No. 36 black-white groups. moyopy 0.19.0 passes all
1651. The maintainer's run reproduced this.

**Four differences a round trip cannot catch**, from the maintainer's run
(moyopy 0.19.0 against spglib 2.7.0, every kind of call on `main`):

1. **218 magnetic groups at a different origin.** The database lists
   differ for 221 UNI numbers: 282-284 and 218 in the 24 space-group
   families with two origin choices (48, 50, 59, 68, 70, 85, 86, 88, 125,
   126, 129, 130, 133, 134, 137, 138, 141, 142, 201, 203, 222, 224, 227,
   228). For UNI 355 (BNS 48.257) spglib puts the inversion at
   `-x+1/2,-y+1/2,-z+1/2` and moyo at `-x,-y,-z`. Every stored operator
   list and every magCIF in those settings moves. **Settle which library
   matches the Stokes & Campbell BNS tables before anything else.**
2. **moyo serves only the default setting.**
   `magnetic_operations_from_uni_number(uni, *, primitive=False)` takes no
   Hall number. `operators.magnetic_group(spec, hall_number=...)` and
   `database_settings` walk the alternative settings through spglib, so
   the migration builds them itself, probably by transforming the default.
   This is the largest piece of new code.
3. **Wyckoff letters differ on 215 of 136,416 sites** (`wyckoff.site_constraints`
   over all 564 gemmi settings on a 7-value coordinate grid, moyo in
   `Setting.spglib()`). The site-symmetry symbol agrees everywhere. Every
   difference swaps two positions of equal multiplicity and site symmetry
   (133 `8h` ↔ `8i`, 15 `4c` ↔ `4d`, 68 `4a` ↔ `4b`). A golden pinning a
   letter moves.
4. **The standardised cell is not idealised.** On `indexing/reduce.py`'s
   path (400 cells × 7 Bravais types × 3 `symprec`, 1200 cases), the
   space-group number and short symbol agree on all 1200. The cell agrees
   to 1e-6 on 959. The rest differ in axis order (Pmmm, P2/m, P4/mmm) or
   return the noisy metric (Im-3m: 89.9985° against spglib's 90°).
   `conventional_cell` would idealise it itself.

**Smaller facts.** Every moyo failure raised a plain `ValueError`.
`moyopy._moyopy.MoyoError` is not an exception class, so catch
`ValueError`. Speed is a wash (the Wyckoff sweep: 138.5 s spglib, 128.5 s
moyo, mostly rietx's own code). moyopy ships abi3 wheels for every CI
target under MIT OR Apache-2.0, so the licensing fence allows it. It is
pre-1.0, with six releases since 2026-07-04, so pin a version range. It
needs Python ≥ 3.10. spgrep depends on spglib, so spglib stays in `[dev]`
while spgrep is the irreps oracle.

**The reporter offers** the primitive-reduction helper, the 1651-group
acceptance test and a checklist of every magnetic golden that pins a
spglib convention, as PRs against the migration branch once it exists.

### Inherited

- **2026-12-23, from the merge round: PR #2315 merged (mustachefeeling), so a magnetic group typed
  as a number no longer claims a setting.** For the 218 groups whose operators sit in the other
  origin choice, `MagneticSymmetry.setting` is `None` where it said "identity". The nine numbers
  that name two axis settings are refused, in and out of TOPAS. No setting changed. *Still open
  here:* which setting a bare number should give (Mike's), and item (3) of the 2026-12-19 entry
  below. The TOPAS writer still writes `mag_space_group 227.131` for operators in origin choice 1,
  and TOPAS builds origin choice 2 from that number. The review put that first, since the file then
  states another structure and nothing says so. *Two sentences it left:* `coverage.py`'s
  `mag_space_group` row says a number is the group, with no word on the nine. `structure-files.md`
  says a number resolves to its standard setting, which is untrue for the 218.
- **2026-12-23, from the merge round: PR #2323 merged as `f77e46d80`.** A CIF with a bare
  two-origin symbol and no operators now reads in origin choice 1 and warns, as Yue ruled on
  2026-12-20. Item (4) of the 2026-12-19 entry below is done, and so is that entry's "PR #2323
  (open)". *Owed by whichever change follows it:* the warning's suggestion says CIF's newer DDLm
  tag names are not read. PR #2474 (Mike's draft) reads them, so when it lands it drops that
  wording and its two test cases. *Done 2026-12-24*, in PR #2615.

- **2026-12-19, from the issue triage (#2316 and #2322, a question of rule with
  measurements): which setting a bare group label names, on every route.** This WP's
  difference 1 ("settle which library matches the Stokes & Campbell BNS tables") is #2316's
  question, so both issues are placed here, combined by the decision they share.
  - **#2316.** A magnetic number (BNS, OG or UNI, through `magnetic_group(n)` or
    `MagneticSymmetry`) resolves to spglib's database setting. For 227 of 1651 groups that is
    not the published reference setting (Campbell, Stokes, Perez-Mato & Rodríguez-Carvajal
    2022, *Acta Cryst.* A78, 99, SI Table S3): 218 differ by origin choice, and 9
    orthorhombic groups by an exchange of axes, where the symbol itself reads only in the
    published setting. Reproduced at `46aab583f` (Windows, `[dev]`): `magnetic_group("27.80")`
    (Pc′c2′) primes `x,-y,z+1/2`, a glide normal to **b**, where Table S3 primes the glide
    normal to **a**; `magnetic_group("227.131")` returns origin-choice-1 operators
    (`-x+1/4,-z+1/4,-y+1/4,-1`). The reporter's evidence for the nine (11 MAGNDATA files in
    four groups, each equal to the published generators) was not re-run. PR #2315 (merged 2026-12-23)
    stores no identity transform for the 227 and refuses a bare number for the nine, in and
    out of TOPAS; it changes no setting.
  - **#2322.** A bare two-origin label means different things by route at `dce392764`:
    origin 1 with `SPACE_GROUP_SETTING_ASSUMED` when typed into `Phase.space_group` (Rule 1),
    origin 2 silently from a CIF with no operator loop, origin 2 for a superspace basic group
    and `standard_setting`, origin 1 for `maximal()` and a magnetic number. The CIF row
    reproduces at `46aab583f`: diamond in origin 1 under a bare `F d -3 m` reads as
    `F d -3 m:2` with no diagnostic and no warning. The 218 groups of #2316 are exactly the
    BNS numbers in the 24 two-origin types, and spglib's origin-2 Hall entry gives the
    published setting for all 218. The reporter ran TOPAS 6 on six inputs (comment of
    2026-12-18; not re-run here): `mag_space_group` builds the published setting for 27.80,
    16.3, 227.131 and 48.259, with misses of 30 to 1000-fold against the other setting.
  - **The proposal, five items.** (1) Write the rule: a phase is held in the setting it was
    stated in, its operator list is its symmetry, and a number or symbol standing for
    operators means the reference setting (the IUCr one for space groups, Table S3's
    generators for magnetic groups). (2) The magnetic number route returns the reference for
    all 1651 (#2316's option 2); saved projects keep their operators; the reporter measured
    that mixing a reference-setting magnetic group with an origin-1 nuclear group is refused
    before a fit in 2894 of 2902 test phases, and asks to make those refusals name the
    origins. (3) TOPAS magnetic numbers read and written in the reference: a defect against
    TOPAS's own table. (4) The CIF route warns as the typed route does: this is PR #2323
    (open, Mike's); WP-1933 owns the CIF reader's setting. (5) A question: keep Rule 1 for
    typed symbols, or move every bare two-origin label to origin 2, still warning, with the
    resolved symbol saved. An acceptance test for (2) and (3) would ship per-group digests of
    Table S3's closed generators in `tests/`, not the table.
  - **What is already decided, and where it conflicts.** This WP's 2026-09-30 entry chose
    origin choice 2 for all 24 families on both paths, "the maintainer left it to judgement".
    DESIGN-RULES Rule 1 (ruled 2026-11-21, WP-2006 § Rulings 23) keeps origin 1 for a bare
    typed symbol and warns. The tree follows Rule 1 on the typed route only.
  - **Decision owed, not taken here.** Items (1) and (5) are Yue's: they reach non-magnetic
    fits and would amend his Rule 1 ruling. Items (2) and (3) are on the magnetic path, which
    is Mike's under #1075, but (5)'s answer decides whether a typed `"227"` and `"227.131"`
    end in two origins, so the four are brought to Yue together. The digests in `tests/` are
    a data question for Yue; the triage's lean is that they may ship, since `tests/` is not
    the wheel and a digest of a closed operator set does not reproduce the table. Item (3)
    is a defect fix whatever (5) decides, since it only matches TOPAS's own table.

- **2026-12-01, from WP-2323: spgrep 0.9.0 depends on moyopy, not spglib**, so
  every `[dev]` environment already installs moyopy (MIT OR Apache-2.0), and
  importing spgrep no longer changes spglib's error mode. `tests/conftest.py`
  now has a `spglib_raise_mode` fixture, which sets `SPGLIB_OLD_ERROR_HANDLING=0`
  and checks spglib raises. Five of the thirteen sites that catch
  `SpglibError` have a raise-mode test: `wyckoff.py:414`, `reduce.py:322,371`
  and `operators.py:935,1147`. `operators.py:1015` is untested on purpose (its
  docstring says no caller can reach it). The other seven have none:
  `cif.py:472`, `magcif.py:1197`, `subgroups.py:677,1365`, `distortion.py:596`
  and `isotropy.py:1993,2382`. The port rewrites each, so its refusal test
  belongs with it; until then spglib 3.0 makes raise mode the only mode.
- **2026-10-16, from the issue triage (#426): the spglib call-site count is
  now 15 in 8 files, not 14 in 7.**
  `crystallography/representation/distortion.py:546` (PR #950, merged
  2026-10-15, WP-1419 chunk C1) calls `spglib.get_symmetry_dataset` to name
  each mode component's isotropy subgroup (`_probe_group`, symprec
  `_PROBE_SYMPREC`), catching `SPGLIB_REFUSALS`. It is a nuclear
  identification call, so it belongs in the port's step 2, and its
  `data.international` / `data.number` / `len(data.rotations)` reads are what
  moyo's `MoyoDataset` must reproduce. WP-1419's later chunks may add more;
  recount before the port. `pyproject.toml:56` still reads `spglib>=2.8`.
  Nothing else on #426 moved since the 2026-10-11 reply. Checked at
  origin/main 138d55dc with `git grep -E 'spglib\.[a-z_]+\('` over `src`
  (magcif 1, magnetic/operators 7, magnetic/supercell 1,
  representation/distortion 1, superspace/generation 1, superspace/operators
  1, wyckoff 1, indexing/reduce 2).

- **2026-10-10, from the fix for main's red CI: spglib 2.8.0 fixed the
  round trip, and rietx now requires it.** 2.8.0 (PyPI 2026-10-10) corrects
  the time-reversal flags of UNI 282-284. All 1651 groups now round-trip, and
  every type IV group's unprimed part is its family. Main's fast tier went red
  on every leg the day it shipped, because five tests pinned the defect. The
  fix raised the floor to `spglib>=2.8` and deleted `UNI_NOT_IDENTIFIABLE`. The
  unnamed path is now tested on `not_a_group()` in
  `tests/test_magnetic_operators.py`. **The 29-row sweep was the same
  defect**, and not the quarter-translation setting effect its comments
  claimed. On 2.7.0 an 8-operation subgroup in every row went unnamed. On
  2.8.0 all are named, some outside the 282-284 family (UNI 133, 275).
  `_identify_in_a_reduced_cell` may now be dead weight; that is not measured.
  **A crash for this WP's error handling:** spglib segfaults (exit 139, 2.7.0
  and 2.8.0 alike) on UNI 283's operators with the time-reversal flag of
  index 3 flipped. `identification` passes any list through, so a malformed
  list from a magCIF can kill the process. The "Why moyo" paragraph's first
  reason is now gone.

- **2026-10-02, from the issue triage (issue #426): the reporter holds no ITA
  Vol. A either, and one letter-rule data point.** Their reply of 2026-09-30
  (after the maintainer's) says the check of the printed Fd-3m tables has to
  be done from a copy on the maintainer's side; Bilbao's WYCKPOS served them a
  human-verification page. The data point, spglib 2.7.0 as a black box: the
  usual spinel description in `Fd-3m:2` (Mg ⅛⅛⅛, Al ½½½, O x x x with
  x = 0.2624) standardises to Hall 525 (origin choice 1) with origin shift
  (⅝, ⅛, ⅛), and the sites come back Mg 8b, Al 16c, O 32e. The usual labels
  are 8a / 16d / 32e. The two differ by the (½, ½, ½) normaliser shift, so
  both are valid, and the choice is the undocumented tie-break. A candidate
  test for decision (1): under origin choice 2 the rule gives 8a / 16d / 32e
  on the textbook spinel.

- **2026-09-30, from the issue triage (issue #426): the two rules only the
  maintainer can set, with a recommendation each.** *Evidence is thin*: the
  local paper corpus held no space-group, Wyckoff or Bilbao item, and no
  International Tables text was read. What was read: moyo's `setting.rs`
  (`Setting::Standard` is origin choice 2 for centrosymmetric groups;
  `Setting::Spglib` is the smallest Hall number, which is origin choice 1 by
  accident of numbering), and a gemmi 0.7.5 run (a bare `Fd-3m` resolves to `:1`).
  The remaining tool defaults (GSAS-II, FullProf, TOPAS, VESTA, pymatgen) are
  unchecked. **Decided 2026-09-30 (the maintainer left it to judgement; evidence thin, so the Fd-3m check in (2) gates the code):** (1) origin choice 2 for
  all 24 two-origin families on both the magnetic and nuclear paths, since it
  matches Bilbao, the ISO-MAG and BNS tables and moyo with no transform, and
  moves only goldens at hall 0 and 525; other Hall numbers follow the ITA
  setting transformation, not the normalizer, which has 1 to 92 160 candidates
  (median 64); (2) rietx writes its own Wyckoff-letter rule, matching a site's
  orbit to ITA's listed coordinates in the chosen setting, because the two
  libraries differ on 151 of 23 497 sites (spglib) and 215 of 136 416 (moyo) and
  no tool documents its tie-break; check it against the printed Fd-3m tables for
  `:1` and `:2` first, since the libraries disagree in opposite directions there.
  Record one golden per family with the inversion centre at (0, 0, 0), and a
  release-note line for the move.

- **2026-09-23, from the issue triage.** Issue #418 proposes moving
  `irreps.py`, `modes.py` and half of `isotropy.py` out of
  `crystallography/magnetic/`. Both changes touch the same files and both
  wait on the magnetic PRs, so whichever goes second rebases onto the
  first. WP-1419's Inherited carries #418.

- **2026-10-11, from the issue triage (#426): the reporter's 2026-09-29
  measurements, moyopy 0.21.0 against spglib 2.7.0, are not carried here.**
  - Call sites: on this tree 14 `spglib.get_*` calls in 7 files, against this
    file's "ten in three". `superspace/generation.py:916` and
    `superspace/operators.py:962` (PR #682) are new.
  - Trap: a rotation with determinant other than ±1 makes moyo raise
    `pyo3_runtime.PanicException`, a `BaseException`, which `except ValueError`
    and `supercell.py`'s `except Exception` both miss. The guard belongs in the
    nuclear-identification step. `time_reversals` must be `bool`, and
    mismatched list lengths pass silently.
  - Hall numbering agrees for all 530 settings, and the 1651 magnetic types
    agree.
  - Doubled cells: of 4953 lists, 4910 agree, 35 are named by moyo where
    spglib refuses, and 8 are named differently (UNI 1561-1568 doubled along
    b, not adjudicated).
  - moyo is stricter on 14 of 400 noisy cells at symprec 1e-3.
  - 295 tests call spglib; 31 diverge when their calls are replayed through
    moyo. `test_wyckoff.py`'s `Fd-3m (0,0,0) 8a` becomes `b`.
  - Suggested order: primitive-reduction helper, nuclear identification,
    Wyckoff and reduction, magnetic identification, settings, the dependency.

  Checked against the tree at 7d9be3cb: the call count above. spglib 2.8.0 is
  the floor since PR #861, so the 282-284 failure this file's "Why moyo"
  cites is gone, as the 2026-10-10 entry notes.

## Non-goals

- The spglib error-mode move (moot; see Context).
- Removing spglib from `[dev]` while spgrep needs it.
- Magnetic symmetry search on a cell (`MoyoCollinearMagneticDataset`); no
  caller wants it today.

## Tasks

- [ ] Inventory only, no migration: list every spglib call site in `src/`
      (`subgroups._spglib_letters` and `_hall_table` among them) and every
      place that would gain from moyopy, such as code that rebuilds or ports
      Wyckoff data spglib's Python API does not expose (WP-2085's S1 waits
      on this for moyopy's Wyckoff coordinates). Record the list here as
      the port's checklist. A first count at origin/main `85d2ab514`: 23
      `spglib.<fn>(` calls in 10 files (`git grep -E 'spglib\.[a-z_]+\('
      -- src`), against 15 in 8 on 2026-10-16.
- [ ] Settle difference 1 against the Stokes & Campbell BNS tables, and
      record which library matches and what rietx does with the other.
- [ ] Primitive reduction before identification (take the reporter's helper
      if offered).
- [ ] Alternative magnetic settings built from the default, checked against
      spglib on every Hall number until they agree.
- [ ] Port the ten call sites and the error handling to `ValueError`.
- [ ] Idealise the standardised cell in `conventional_cell`.
- [ ] Re-derive every golden pinning a Wyckoff letter, Hall number or
      standardised setting, from the reporter's checklist.
- [ ] Tests: the 1651-group round trip with zero failures, UNI 282-284
      included; the settings agreement check; the fast selection and
      `tests/test_acceptance_indexing.py` (an engine is touched).
- [ ] Skill: none expected, since no user-facing name changes. Check
      `references/magnetic.md` if it exists by then.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_magnetic_operators.py tests/test_acceptance_indexing.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- moyo / moyopy (MIT OR Apache-2.0), 0.19.0.
- Stokes & Campbell, the ISO-MAG tables of magnetic space groups (BNS and
  OG settings).
- Issue #426 and the maintainer's reply of 2026-09-23.

## Handover log

- **2026-12-23** — Both pull requests that waited on this WP's setting question have merged, and
  neither changes which library rietx calls. A CIF with a bare two-origin symbol now reads in origin
  choice 1 and warns (PR #2323). A magnetic group typed as a number no longer claims a setting
  (PR #2315). Both are recorded under `### Inherited`, with what each left. Docs only (PR #2567). *Next:* the
  TOPAS file that states the wrong origin for 218 magnetic groups, which is Mike's. Then the setting a
  bare magnetic number gives, also Mike's.

- **2026-12-20** — Yue ruled the origin a CIF route takes (given in a ghostshift close-out
  session; pointer in [rulings.md](../rulings.md) § Promoted, beside Rule 1). The question: a
  CIF names a two-origin group by a bare symbol, with no operator loop and no Hall symbol.
  Today the reader takes origin 2 in silence, where a typed symbol takes origin 1 and warns.
  Three options were put: (a) the CIF route moves to origin 1 and warns, as Rule 1 says;
  (b) amend Rule 1 so a CIF's bare symbol takes origin 2 and warns, while a typed one keeps
  origin 1; (c) refuse a bare two-origin symbol in a CIF with no operators. Yue answered
  "(a)". Rule 1 covers the CIF route as written, and its text does not change. For this
  route the 2026-09-30 choice of origin 2 no longer holds.
  - PR #2323 (Mike's, open) carries the code change. It warns today and keeps origin 2; a
    review posted on it on 2026-12-20 asks for origin 1. WP-1933's task C-e (one resolver
    for a bare symbol) follows the same answer.
  - Still open: items (1) to (3) of the 2026-12-19 proposal, and the other routes #2322
    lists (a superspace basic group and `standard_setting` at origin 2). The ruling was given
    for the CIF route, so it is not widened to them (rulings.md, 2026-11-22). Recorded in
    PR #2428; no code changed.

- **2026-12-20** — one sub-question of #2316 settled (ghostshift runner, decision-funnel
  batch). Mike asked whether `tests/` may hold, per magnetic space group, a digest of the
  closed generator set in Campbell et al. 2022's Table S3, so a test can check rietx's
  magnetic settings against the published ones without the table in the repository. No
  trigger holds: Mike's areas are the magnetic path's physics, names and audit rows, and
  test-data policy is not among them.
  - **Settled by Claude under `tests/data/README.md`'s convention for a public file with no
    redistribution licence, checked blind: yes, digests in `tests/`.** That convention
    already commits a sha256 per such file (`tests/local_data.py`), and a digest holds none
    of the table's content. `tests/` ships in neither the wheel nor the sdist. Two
    conditions: the table's source is registered in `tests/local_data.py` by URL and sha256,
    and the script that rebuilds the digests from it is committed, so a mismatch traces to
    its group. If the supplement carries an open licence, the table itself is committed
    instead, as with the COD file. The blind checker picked the same, as a lean, and added
    both conditions. Alternatives weighed: a test against the table fetched at test time,
    which always skips in CI and so verifies nothing on a push; no such test.
  - The main question of #2316 and #2322, which origin a bare two-origin symbol names, still
    waits on the maintainer.

- **2026-11-03** — Yue's direction ruling folded in (Context's first
  paragraph, the Priority line and a new first task, the inventory). The
  brief asked for a new WP. This one already owns the migration, so the
  ruling went here instead. WP-2085 then planned to port spglib's
  `coordinates_first` as a stop-gap. A later ruling the same day dropped
  the port, and WP-2085 now depends on this WP. Next: the inventory.

- **2026-10-10** (reconstructed post hoc) — A session fixing main's red CI
  landed `b0d5c521` under this WP's prefix (PR #861, merged as `f52167e9`).
  It raised the floor to `spglib>=2.8`, deleted `UNI_NOT_IDENTIFIABLE` and
  repinned five fast tests that had asserted the 2.7.0 defect. It also
  rewrote the Priority line. The details are under `### Inherited`
  (2026-10-10). No task is ticked, because the commit did none of the
  migration. *Next:* task 1, unchanged.

- **2026-09-23** — created, from the 2026-09-23 issue triage (issue #426).
  Checked against the tree at `644dff84`: ten `spglib.` calls in three files,
  plus `isotropy.py`'s error import since PR #389. The timing and the four
  differences are the maintainer's, from the thread. Next: wait for the
  magnetic PRs, then settle difference 1 first.
