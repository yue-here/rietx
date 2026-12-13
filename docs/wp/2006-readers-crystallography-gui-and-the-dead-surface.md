# WP-2006 — Readers, crystallography and GUI codes, and the dead surface

Milestone: generality · Status: 🔄 2026-12-13 — Rulings 14 and 18 built (PR #2205); a half-occupied site's reading waits on Yue; Rulings 7-13, 15 and 19-22 and five constants for Yue remain
Track: The audits
Depends on: 2001
Priority: P3 2026-10-19 — 2001 closed, so nothing blocks it; expected mostly tier 1 (records of what was done to a file); the fast one

## Goal

The codes raised in `src/rietx/io/` (90 `code="…"` literals, plus five the GSAS instrument
readers raise through a name), `crystallography/` (20) and `gui/` (27) are in the audit
table with a tier, and the public surface's 2 238 entries have been walked for
reachability, with the unreached ones listed for the maintainer. Inventory from
`docs/reference_pages.diagnostic_index()`, never from the literal grep (2001).

## Context

The rule is `../milestones/generality.md` § The rule. The record § Scope says the reader
codes were measured and not pruned at the open, being *records of a repair*: "I applied the
attenuator", "I snapped β to 90", "σ withheld because the scale is unknown". A record is
tier 1 by construction. This WP confirms that row by row rather than assuming it, because
"nothing wrong here" is weaker than a finding (memory `a-clear-is-weaker-than-a-finding`),
and because `io/CLAUDE.md`'s rule "a reader may repair a file only where it can say that it
did" has thresholds of its own: `CIF_ANGLE_CORRECT_MAX_DEG` (0.1°, in
`src/rietx/crystallography/cif.py`, not under `io/`) decides whether a fixed angle is
snapped or refused (WP-1028, ≤ 830 ppm in d), and that number is a tier-3 threshold under
a tier-1 action.

The GUI's 27 are HTTP error names (`NOT_RUNNING`, `PROJECT_ERROR`), not `Diagnostic`s;
they are in the 276 literals and not the 256 codes. The table's code rows are held equal
to `DIAGNOSTIC_HELP`'s keys (2001), so these get no row; the handover lists them as not
heuristics.

**The dead surface** is the API half of DESIGN.md's purpose (§ Why this package
exists: the API follows current Python practice), not the heuristics half this milestone
mostly audits; it rides here
because the walk is cheap and the seam is the same session's. 3 of 193 top-level exports are used by nothing in `src`, `examples`
or `gui`: `IndexingEvidence` (named in the skill), `CaveatEvidence`, `CandidateEvidence`
(tests only). The derived surface (`tests/api_surface.py`, `derive_surface()`) is 2 238
entries; reachability over those has not been run. This is a mechanical job for a cheap
model: for each entry, is it reached from an example, the skill, the GUI, the manual's
Part 1, or another public entry? An entry reached by tests alone is a candidate the
maintainer rules on. **The maintainer rules; this WP removes nothing** (a removed entry
fails `test_manual_api.py`'s partition until documented as removed, and the compatibility
promise stages every break).

### Inherited

- **2026-12-02, from WP-2238: the "Held for Yue" test in § Rulings is partly answered.** On
  2026-11-28 (issue #1836) Yue gave Mike the call on magnetic readers: "for magnetic readers,
  give the decision to mike. He owns magnetic". Each new non-magnetic case still goes to Yue.
  Whether distortion-mode readers count as magnetic was not said. Recorded in
  `docs/rulings.md` § Triggers; update the held line when this WP is next worked.

Pruned 2026-11-17 (part 2's session; the handover entry says why each other entry went).

- **2026-11-28, from the issue triage (#1836, a process question): Mike's reading of
  WP-2037's level rule on the magnetic and distortion paths, sent for Yue's check.** It
  adds no level and asks no change on `main`. Seven clauses: raise on a contradiction,
  refuse an open choice unless a ruling names keep-and-warn, raise on a literal (Rule 4),
  then `warning`, `info`, a field with no diagnostic, and one response per code. Checked
  against `docs/milestones/generality.md` § The rule, *Attention is a cost*, at
  `02341ffdb`. Clauses 4, 6 and 7 restate clauses 1 and 2 and § Demotion as written.
  Clause 5 is narrower than the text: the text's `info` is "nothing to do for this
  purpose", and a code's level under a purpose is computed from its one response, so
  `info` is not only "an act taken by rule or a caller's stated choice". Clause 1 files
  an input contradiction under Rule 1's third kind; Rule 1's third kind is a verdict that
  needs facts outside the pattern, and an input contradiction is closer to Rule 1's input
  paragraph and Rule 4's raise. The two level calls it changes
  (`LOW_ANGLE_ASYMMETRY_UNCALIBRATED`, #1493, a `warning`; `MAGNETIC_FORM_FACTOR_COMPUTED_TAIL`,
  #1806, `info`) are magnetic-path calls and Mike's under #1075. **Held for Yue:** the
  offered test for Rule 1's "a new case asks which of the two forms fits it" (ruling 23
  above): keep and warn only when the kept reading is a format's or the established
  programs' default (tier 2) and the warning states what each alternative implies in terms
  checkable without a rerun; otherwise refuse. The reporter says it reproduces both picks
  of ruling 23. The scan refusal follows (no program's default to keep). The origin pick
  follows only through the *format's* default: FullProf and GSAS-II both read a bare
  two-origin symbol as origin 2 (`docs/practice.md`, `FULLPROF_ORIGIN_CHOICE`), and rietx
  keeps origin 1, so the test holds there only if the symbol convention itself makes
  origin 1 the default (not checked in this triage). It reads a criterion into a rule of Yue's that the text does not state, so it is Yue's to
  accept or decline.

- **From WP-2013 (2026-11-03, PR #1369): a reader default the hump ruling left standing.** `HumpComponent.position` is now required of a caller (maintainer, 2026-11-02), because the old 0.0 placed a hump below any measured range. `io/recipe.py`'s background-peak builder still writes `0.0 if pos is None`, silently, so a PowderLine recipe whose `single_peaks` entry has no position gets the placeholder the ruling removed, and a flagged position starts its refinement there. Refusing it or reporting it changes what `read_recipe` returns, so it goes to the maintainer before merge (memory rule on reader output). No recipe with a null position has been seen; whether PowderLine writes one is unchecked. Still open; on the maintainer's list of 2026-11-16.
- **From WP-2001 (2026-10-19): numbers inside a dict, list or array.** The constant walk sees module-level numbers and tuples of numbers only, so a number held in a dict, list or array in `crystallography/` and the walked `io/` and `gui/` files is audited by hand. Nobody has looked yet; part 2 did not.
- **From [2014](2014-a-heuristic-meets-the-judge-on-every-path.md)'s close, confirmed 2026-11-17: a silent repair in the FullProf reader.** `fullprof._OCCUPANCY_RTOL = 5e-3` lets per-site occupancy ratios spread 0.5 % and then builds 1.0 on every site with no diagnostic (`io/projects/fullprof.py` around lines 2364 and 3635). A probe that scaled one site's Occ by 0.996 built every site full with no record; 0.995 is refused. The constant's comment puts the file's rounding at 2e-5. The same constant gates the magnetic Scale × f² match (around line 2730). A fix adds a record or narrows the bound, and either changes what `read_project` returns, so it goes to the maintainer. The row is a tier-3 candidate in `2006-batch/tiers.md`.
- **2026-10-20, from [1986](1986-guides-and-theory-move-over-and-the-old-tree-retires.md): declared names with no writer.** `PhaseMicrostructure.separable` and `.size_strain_collinearity` (written only on the report's copy) and `ProjectFormat.refuses` (set by no member). Re-checked 2026-11-17; the write, retire or document choice is in `2006-batch/surface.md` for the maintainer. The third, `SuggestedAction.vetoed_by`'s docstring, was fixed in part 2.
- **2026-11-28, from the issue triage (issue #1629, WP-1448's follow-ups): two constants whose
  original choice has no record.** `crystallography.cif.CIF_ANGLE_CORRECT_MAX_DEG` and
  `crystallography.symmetry.SYMMETRY_ANGLE_TOL_DEG` predate the WP-1066 rename, so the
  alternatives first weighed are lost. Checked against the tree at `300853e90`: both are still
  `unaudited`, and item 16 of § Rulings settles them at tier 3. The successor that writes those rows
  writes their `evidence` as the record of that day. A `*(Chosen: …)*` tag (root CLAUDE.md,
  WP-1448) may point at it only if that record names what was rejected. Settled by Claude
  2026-11-28 under WP-1448's rule: no record of the original choice is reconstructed.

## Non-goals

- `indexing/`: 2007 (its own rulebook, 48 codes, 76 constants, the benchmark).
- Changing a reader's repair (the action) or `io/CLAUDE.md`'s dispatch rules.
- Removing any public entry: a follow-up WP per batch of removals, with the break staged.

## Tasks

- [x] Inventory the 142 codes (io 90 literals plus five by name, crystallography 20, gui
      27): raise site, `level`, condition, whether it records an act or asserts a
      judgement. `LANDE_G_ASSUMED` and `MAGNETIC_ION_ASSUMED` are raised here and in
      `strategy/magnetic.py`; 2002 tiers them on both sites and this WP reads the row.
- [x] The constants of `io/` (~30) and `crystallography/` (66 by AST), entered by 2001's
      walk: tier each, expected mostly tier 1 (byte offsets, physical limits) with the
      few thresholds named above. (2026-11-17: 120 constant rows; 62 tiered, 22 tier-3
      candidates and 36 left, `2006-batch/tiers.md`.)
- [x] Tier each; for the few thresholds (`CIF_ANGLE_CORRECT_MAX_DEG`, the attenuator
      conventions measured per format, the axis refusal), evidence and families.
      (2026-11-17: 218 of 290 rows tiered, 56 responses given; 36 tier-3 candidates and
      36 left rows in `2006-batch/tiers.md`.)
- [x] The reachability walk over `derive_surface()`'s 2 238 entries, as a script in
      `tests/` run by hand (a Haiku-grade task: collate, do not judge), its output a table
      with one row per unreached entry and where it *is* referenced.
- [x] The batch to the maintainer: tier-3 rows with grounds, plus the unreached-entry
      table with a recommendation per row. (2026-11-17: `2006-batch/tiers.md` and
      `2006-batch/surface.md`.)
- [ ] Approved demotions (expected few); rulings dated into the table. (2026-12-07, in
      part: § Rulings 16-17's seven codes written at tier 3 as ruled, and of the six
      constants sent to the judge one judge-checked and five back to Yue at unaudited.
      Rulings 7-15 and 18-22 change code or wait on a measurement, and are the
      successor's. 2026-12-13: Rulings 14 and 18 built; Ruling 15 not built, see the entry.)
- [x] `read_pattern` refuses a multi-scan file read with no `scan=`, listing the scans, in
      place of `PATTERN_MULTISCAN_DEFAULTED`'s scan 0 (ruled by Yue 2026-11-21, § Rulings 23).
      (2026-12-07: `base.require_scan` raises `ScanNotChosen` in the six multi-scan readers;
      the code is retired; `rietx index --scan`; an old project reopens on scan 0.)
- [x] The import wizard's scan picker for a file holding several scans (ruled by Yue
      2026-11-21, § Rulings 23). It may move to a gui-overhaul WP if the rebuilt page
      owns the wizard by then. (2026-12-07: the preview of such a file reads nothing and
      lists the scans; New project's Scan picker starts on "Choose a scan…" and Create
      waits for it; a series member of several scans is refused. Its look is a question
      for Yue, `2006-screenshots/README.md`.)
- [x] Tests; the fast count moved by exactly the tests added. (2026-12-07: +8 collected, the entry below.)
- [x] Skill: `references/diagnostics-projects.md` and the io rows of `diagnostics.md`
      checked against the table; none expected to move. (2026-11-17: no level, message or
      suggestion changed, so no skill row moves.)

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_audit_table.py -q          # no io/crystallography/gui row at unaudited
.venv/bin/python -m pytest tests/test_readers*.py tests/test_cif*.py tests/test_gui*.py -q
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
```

## References

- `docs/milestones/generality.md`; `src/rietx/io/CLAUDE.md`; WP-1028, 1047, 1117 (the
  derived surface).

## Rulings

From the rulings triage of 2026-11-21, over this file and PR #1636's batch
(`2006-batch/tiers.md` and `surface.md` on that branch). Nothing here is the maintainer's
approval, and no tier-3 row is recorded as approved.

**Settled by Claude, 2026-11-21.**

1. *"The gate ruling" in the status line* is stale. Yue ruled on 2026-11-16 that 2005 to 2007
   run now (`generality.md` § The order), and PR #1636 ran part 2 under it.
2. *The 29 unreached surface entries and the three indexing evidence exports* are kept.
   Settled under the reading that a keyword constructor uses its fields by construction and
   a return type is surface whether or not anyone spells it. Keeping deletes nothing. The
   alternative was to list them for removal.
3. *`PhaseMicrostructure.separable` and `.size_strain_collinearity`* stay `None` on the
   result and are documented. Settled under the root CLAUDE.md WP-1076 invariant: `None` is
   the honest empty state and cannot read as an answer. The alternative was to write them on
   the result or retire them from it.
4. *`magnetic.supercell.CHILD_SITE_TOL`* takes `SITE_TOL`'s tier. Settled under
   `generality.md` § The rule: a threshold derived with no free factor inherits its source's
   tier. The alternative was to route it to Mike as a magnetic row.
5. *`bruker_raw.py:346`'s `np.isclose`* passes `rtol=0` when its closing test is written.
   Settled under a measurement: on the one real v4 file every tolerance from 0 to under 5°
   picks the same drive, so the change moves nothing. The alternative was to keep numpy's
   default `rtol`.
6. *The inherited pdCIF weight-column note* is stale, as PR #1636 found. Yue ruled the
   whole-column fallback on 2026-10-26 (`PATTERN_WEIGHT_UNUSABLE`, issue #1181).

**The consent lines, answered 2026-11-22.** Each was "I will X, unless you object". A rule sent
it to him: a tier-3 keep needs his dated approval, and a reader-output change or a deletion is
his.

Answered 2026-11-22 under the maintainer's routing rules of that day (WP-2238): each item was
settled by Claude and checked by a fresh agent that did not see the pick, or brought to the
maintainer, who answered "All as recommended".

7. `fullprof._OCCUPANCY_RTOL`: tighten its nuclear use to the file's printed rounding, so a
   site at Occ × 0.996 is refused rather than built full with no record. The magnetic
   Scale × f² use goes to Mike. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the constant's own
   docstring rule, "a real partial occupancy is refused rather than rounded off".
8. `FULLPROF_OCCUPANCY_UNCHECKED`: fire only for a one-atom phase whose symbol has a second
   origin setting (clause 1 of *Attention is a cost*). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 1.
9. The three writer notices that fire on every write (`GSAS2_CIF_FIELD_NOT_WRITTEN`,
   `GSAS2_INSTPRM_FIELD_NOT_WRITTEN`, `GSAS_PRM_FIELD_NOT_WRITTEN`): the fixed part moves to
   each writer's docstring and help entry, and a code stays only for a dropped item that
   varies with the model (clause 1). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 1.
10. `RECIPE_FIELD_DROPPED`: split into one code per level (clause 2). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 2.
11. The recipe hump's `0.0 if pos is None`: refuse a background peak with no position, under
    the 2026-11-02 ruling that made `HumpComponent.position` required. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: that ruling.
12. A symmetry-fixed angle within 1e-3° of its value (`cif.py:98`): snap it and record
    `CIF_CELL_ANGLE_CORRECTED`, as the reader already does from 1e-3° to 0.1°. **Settled by Claude 2026-11-22, checked blind:** NOT the proposal: leave a symmetry-fixed angle within 1e-3° as stored, with no record; the proposal (snap it and record `CIF_CELL_ANGLE_CORRECTED`) was the alternative. Grounds: nothing changes, so there is no repair to report, and a record would fire on rounding noise (*Attention is a cost*, clause 1).
13. `gui.imports.WAVELENGTH_RTOL`: match a header to the rounding of its own printed digits,
    so 0.71 Å reads as Mo and 0.56 Å as Ag. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the printed-digit convention (`CIF_PRINTED_ROUNDING`).
14. `ProjectFormat.refuses`: retire it. No member has set it since WP-2013 (Rule 5). It is a
    deletion, staged in the release notes. **Ruled by Yue 2026-11-22:** retire it, as proposed. `capabilities()` also exposes it as `ProjectFormatCapability.refuses` (`capabilities.py:248`), so the release note names that output change too. **Built 2026-12-12**: both fields gone, with a release note.
15. `CIF_STATED_MULTIPLICITY_SNAP_TOL`, `DUPLICATE_U_TOLERANCE`, `OCCUPANCY_TOLERANCE`: take
    `CIF_PRINTED_ROUNDING`'s per-file printed-digit rule and become tier 1 (Rule 5,
    convention). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the printed-digit convention (`CIF_PRINTED_ROUNDING`). **Not built 2026-12-13**: Ruling 18 took hematite off the snap, so the build first counts the CIF sites on disk whose snap acts beyond `SITE_TOL`, and that count has not run; the occupancy and U tokens also still need carrying through `_site_statements` (handover entry, 2026-12-13).
16. Keep at tier 3 as written: `TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG` (the WP-1028 band
    in the root CLAUDE.md), `SYMMETRY_ANGLE_TOL_DEG`, `MAX_HKL_GRID_POINTS` (the shape of the
    approved memory caps), `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV` (an XAFS citation would move
    it to tier 2), `GSAS_EXP_REFINE_FLAG_MERGED` and `PATTERN_ROWS_DROPPED` sites 2 and 3. **Settled by Claude 2026-11-22, checked blind:** the six constants (`TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`, `MAX_HKL_GRID_POINTS`, `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV`) stay at tier 3. Each takes `approved_by="checked"` when its row is written and the
generality judge calls it `holds`; any other verdict sends it to the maintainer. **Ruled by Yue 2026-11-22:** `GSAS_EXP_REFINE_FLAG_MERGED` and `PATTERN_ROWS_DROPPED` sites 2 and 3: tier 3 approved, dated 2026-11-22 ("All as recommended").
17. Keep at tier 3 under the rare-feature clause, each naming its one family:
    `GSAS_BANK_COMMENTED`, `RECIPE_BACKGROUND_PEAK_DEGENERATE`,
    `RECIPE_ENGINE_DEFAULT_DECLINED`, `RECIPE_PLAN_STAGED`, `TOPAS_PHASE_TERM_READ`. **Ruled by Yue 2026-11-22:** tier 3 approved for the five, dated 2026-11-22 ("All as recommended").
18. `SITE_TOL`: widen to GSAS-II's reach (2e-4 per coordinate) at tier 2 if the 564-setting
    orbit sweep and the rigid-body tilt case pass at it, else keep it at tier 3 with the
    four-decimal case named. **Settled by Claude 2026-11-22, checked blind:** proposal as written: the measurement decides. Run the orbit sweep and the tilt case; widen to 2e-4 at tier 2 if they pass, else tier 3 naming the case. **Built 2026-12-13**: both passed, so `SITE_TOL` is 2e-4 at tier 2, and `CHILD_SITE_TOL` takes the tier (Ruling 4). The sweep: 564 settings, 81 216 sites, 0 invariant failures, 0 raises. The tilt case builds at 0.99 × its bound and is refused at 1.01 ×. No site of the 550 in CIF and project files on disk changed multiplicity.
19. `HEAD_BYTES` and `gsas._GSAS_TIME_MAP_SCAN_BYTES`: one 64 kB sniff window, dropping the
    two escalations it makes redundant. The 2026-11-17 probe found no change in which reader
    claims any of the 210 files in `tests/data`. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the 2026-11-17 probe.
20. The phase-scale start of 1e-3 (`GSAS2_GPX_SCALE_NOT_COMPARABLE`,
    `GSAS_EXP_SCALE_NOT_COMPARABLE`): a start-invariance test from 1e-3 and from a
    data-seeded scale. If both answers agree, the start is answer-invariant. If not, it
    stays at tier 3 with the case named. **Settled by Claude 2026-11-22, checked blind:** proposal as written: the measurement decides.
21. `RECIPE_BACKGROUND_RESEEDED`: compare GSAS-II 5.8.4's Chebyshev basis with rietx's. If
    they are equal, carry the coefficients (tier 1). If not, refuse a held background
    rather than zero it. **Settled by Claude 2026-11-22, checked blind:** proposal as written, with one addition: compare the bases first. If equal, carry (tier 1). If not, the refuse-or-reseed choice comes back to the maintainer before it is built, since a reader's refuse-versus-repair form is his (reversal of 2026-11-21).
22. `GSAS_PRM_GEOMETRY_ASSUMED`: adopt GSAS-II's rule (one wavelength is Debye-Scherrer, a
    doublet is Bragg-Brentano) at tier 2, keeping the warning. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: GSAS-II's own rule (tier 2).

**Ruled by Yue, 2026-11-21.** 23. The two reader picks where careful refiners differ (the
brief is in the 2026-11-21 handover entry).

- `PATTERN_MULTISCAN_DEFAULTED`: "we do need a scan picker for the gui". The import wizard
  gains a scan picker, so a person chooses the scan rather than receiving scan 0. Owed as a
  task. And "scan: refuse" (Yue, 2026-11-21, correcting Claude's first reading that python
  kept scan 0 with a warning): `read_pattern` with no `scan=` on a file of more than one
  scan refuses, listing each scan's range and step. A one-scan file reads as before. This
  changes reader output, so it lands with a release note.
- `SPACE_GROUP_SETTING_ASSUMED`: "this shouldn't be statistical—if unknown, warn the user".
  No count of which origin the files in the corpora mean decides the pick. Where a bare
  symbol leaves the origin unknown, the reader keeps today's pick, origin choice 1, and
  warns, quoting the cell contents each setting implies. The row is approved as it stands.

**Mike's** (#1075): the nine other magnetic tier-3 candidates in `tiers.md`,
`_OCCUPANCY_RTOL`'s Scale × f² use, `_MAGNETIC_MATCH_ATOL`, the two-level
`CIF_MAGNETIC_SYMMFORM` and `GSAS2_GPX_PHASE_MAGNETIC`, and the judge's three magnetic
reading defaults.

## Handover log

- **2026-12-13** — the crystallography and project half, by three ghostshift runners in turn. PR #2205.
  A site now counts as sitting on a special position when every symmetry operation moves it
  by at most 2e-4 in fractional coordinates, where the limit was 1e-4. That is GSAS-II's
  limit on the same quantity. Hematite's oxygen on rhombohedral axes, printed to four
  decimals 2e-4 off x + y = 3/2, now reads with the right count through that rule alone. The
  project-format capability's `refuses` field, which no format had set since WP-2013, is
  gone. One consequence waits on Yue: a half-occupied site in the newly reached band now
  counts as one atom on the special position, where it was read as a possible split pair
  with both readings named. Ruling 15's build is left for the next session.

  *Done*: Ruling 14 (`17fd03473`): `ProjectFormat.refuses` and
  `ProjectFormatCapability.refuses` retired, with a release note. Ruling 18 (`c9058a75a`,
  `57753156f`, `e5ad6b7b4`): `symmetry.SITE_TOL` = 2e-4 at tier 2 (GSAS-II's `GenAtom`,
  `atol=2e-4`); `CHILD_SITE_TOL` takes the tier under Ruling 4 and Mike's ruling;
  `bodies._SNAP_REACH` follows in value and, on the judge's reading of the inheritance rule,
  in tier (2). Fixtures inside the wider reach moved outside it, each keeping its intent: the
  twin-merge tests (offsets 1e-4 and 6e-5 to 2e-4 and 1.5e-4, y = 0.2501 to 0.2502, the
  coupled positions to 4e-4), the stated-multiplicity snap (x + y = 1.5004), the silence
  fixtures of `SITE_TWINS_MERGED`, `SITE_SNAPPED_TO_SPECIAL_POSITION` and
  `SITE_MULTIPLICITY_KEPT`, the fresh-compile split test, the near-special magnetic fixture
  (1e-4 to 5e-4 off the `P m -3 m` origin), and the orbit sweeps, now in units of
  `SITE_TOL`. The inclusive-boundary test keeps ICSD 18318's float at an explicit
  `tol=1e-4`, since the slack is relative. Yue's `P m -3 m` case lands at y = 0 through the
  orbit snap now, and the old merge is asserted at `tol=1e-4`. A new test reads hematite's
  row at the orbit tolerance; it sits on the boundary, inside through the 1e-9 slack. Two
  rigid-body assertions loosened: the bound's agreement to rel 1e-5 (the template's spacing
  moves at O(h²), 1.5e-6 at h = 1e-4), and the overlap refusal names either O, since the two
  sit equally far off. The help entries of `SITE_MULTIPLICITY_KEPT` and
  `SITE_DOFS_RENUMBERED`, the skill's reading rows and the manual's structure-files page give
  the new reach. Release note `wp2006c.numbers-that-move.md`.
  *Ruling 15, re-checked*: hematite, the one case the 2026-12-12 objection rested on, no
  longer depends on the stated-multiplicity snap. Whether another file needs the snap between
  2e-4 and 1e-3 is unmeasured, so the build starts by counting the CIF sites on disk whose
  snap acts beyond `SITE_TOL` and beyond half a printed digit. Zero leaves the 11-22
  settlement as written; any other count re-settles the snap's reach first. Not built in this
  PR, for two reasons: the count has to come first and was not run, and the occupancy and U
  tokens still need carrying through `_site_statements`, a change of its own.
  *Measured* (`.venv [dev]`, darwin/arm64): the orbit sweep over gemmi's 564 settings at
  2e-4, 6 bases × 8 offsets from 0 to 5 × 2e-4 × 3 draws, 81 216 sites: every multiplicity
  divides |G| with |orbit| × |stabiliser| = |G|, 0 failures, 0 raises; 5 936 sites differ
  from 1e-4, all at offsets between the two reaches. 25 CIF blocks (375 sites) and 8 project
  files (175 sites) under `tests/data`, `~/rietx-local-data` and the bench cases: 0
  multiplicity changes. Rigid-body tilt: builds at 0.99 × the bound, refused at 1.01 ×.
  Fast selection on the merged tree (`6f891f40e`, `origin/main` at `f1622b1f6` merged in;
  `.venv [dev]`, darwin/arm64, one run): 17 863 passed, 536 skipped, 31 xfailed, 0 failed,
  512 s.
  Collected against `origin/main`: +1 (`test_cif_stated_columns.py` +2, the hematite test;
  `test_projects_registry.py` −1, Ruling 14's stub); every other changed file equal.
  Added-test cost (`tests.added_test_times`, that run): the hematite test, 2 cases, 0.01 s.
  `tests.reader_output` exits 0 against `f1622b1f6`.
  *Generality* (judge, 2026-12-13), verdict paragraphs as given, tables omitted:
  `SITE_TOL` **holds**: "The case for acting is stronger: GSAS-II uses the same 2e-4 by
  default on the same quantity, and I checked that in its source in this repository's bench
  copy. The case against is narrow. It is the half-occupied site in the newly reached band,
  and this change gives it a weaker warning than it had before." Would change it: "a program
  among the seven that by default treats a partly occupied near-special site differently, or
  a file on disk whose half-occupied site sits in the 5e-5 to 1e-4 band off a mirror."
  Author: agreed; the docstring's "each coordinate rounded on its own" is corrected, and the
  half-occupied site goes to Yue (below).
  `CHILD_SITE_TOL` **weak**: "The tier coupling is sound ... But the row's justification
  does not hold at most of the places the alias is used. In those places, doubling the value
  doubles a reach in Å that GSAS-II's figure does not speak to." Author: Mike's; in WP-1918's
  Inherited.
  `_SNAP_REACH` **weak**: "The value is right ... But the tier contradicts the rule's
  inheritance sentence." Author: agreed; tier 2.
  `SITE_SNAPPED_TO_SPECIAL_POSITION` **holds**. Author: its stale line numbers corrected.
  *Review*: `/code-review high --fix` found 3 and fixed 1 (the help text and skill rows still
  quoting 1e-4); a sweep for the class found one more, in `twins.py`. Declined 2: the
  supercell matches (Mike's, WP-1918) and the half-occupied site's message (Yue's, below).
  *Settled by Claude* (checked blind by a fresh agent, which agreed on every pick; most
  important first): (1) the tilt case passes at 2e-4 with its two fixture assertions
  loosened, since both compare the fixture's own arithmetic, not the axis test. Grounds:
  Ruling 18's condition names the case, and the 0.99/1.01 split held. Alternative: count it
  failed and keep 1e-4 at tier 3. (2) Ruling 15 stands, with the measurement above first.
  Alternative: build now, or re-settle the reach now. (3) Yue's case keeps its coordinates
  and asserts the orbit snap. Alternative: move the coordinates. (4) The boundary test runs
  at an explicit 1e-4. Alternative: construct a float on 2e-4.
  *For Yue* (the blind check routed it there under the 2026-11-28 trigger, a reader's form
  for an ambiguous input): a part-occupied site 5e-5 to 1e-4 off a mirror, or 1e-4 to 2e-4
  off another relation, was general and the merge kept it with `SITE_TWINS_KEPT`, which
  names both readings. Now the orbit snap counts it special, 4 × 0.5 in place of 8 × 0.5
  atoms, and `SITE_SNAPPED_TO_SPECIAL_POSITION` names the multiplicity alone. A site under
  5e-5 off a mirror was already handled that way. How many real files it reaches: none
  measured. Of the 550 sites on disk above, 0 change multiplicity between the two reaches,
  so 0 sit in the band, part-occupied or not (1 CIF did not parse; 127 files with a
  project extension did not build a structure and were not counted). The options, as each
  reads a user's file with such a site: (a) keep the snap as built: the site moves onto the
  special position by at most 2e-4, the cell holds half the atoms a split-pair reading
  gives, and the warning names the new multiplicity alone; (b) keep the snap and widen its
  message, a class fix for every snapped distance: the same model, and the warning gives
  the site's atoms per cell both ways; (c) keep the snap's old reach, 1e-4, for a site with
  occupancy below 1: such a site stays general and `SITE_TWINS_KEPT` names both readings,
  at the cost of a second rule on one tolerance; (d) nothing beyond (a). Both reviewers
  lean to (b). All four undo cleanly, and no file measured changes under any.
  *For Mike* (WP-1418 and WP-1918's Inherited): the widening reaches the magnetic defaults
  (the moment basis of a site in the band) and doubles `CHILD_SITE_TOL`'s supercell reach;
  `isotropy._silent` is not invariant to an overall moment scale between 1.05e-4 and 4e-4
  off the `P m -3 m` origin, which the old fixture avoided.
  *Gotchas*: a fixture offset near a special position has to clear `SITE_TOL`/2 on a mirror
  and `SITE_TOL` elsewhere; a test whose intent is "general but near" now needs 1e-4 to
  5e-4 off a mirror to reach the merge.
  Next: (1) Yue answers the half-occupied site. (2) Mike's two notices, posted on #1075 by
  the shift lead. (3) Ruling 15: count, then build. (4) The five constants wait on Yue
  (`TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`,
  `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV`).

- **2026-12-09** — PR #2066 merged: the maintainer approved the New project dialog's look, once
  its width was shown not to change as a file loads (660 px before and after, both GUIs, six
  window sizes; `test_the_new_project_dialog_holds_still_and_its_labels_fit` now holds it).
  He asked in the same message for the centre dots between facts to go, with the facts better
  structured and Claude's judgement where space is short. *Done*: labelled pairs through
  `gui/src/Facts.svelte` where there is room, commas or plain words elsewhere, in both GUIs,
  the `.rxt` comments, `rietx watch` and `rietx compare`; the rule in `gui/STYLE.md`, checked by
  `gui/src/lib/style.test.ts`. Before and after: `2006-screenshots/centre-dots/`.
  *Settled by Claude* under that message: the second walk's gap stays in the Rwp cell (ruled
  2026-12-01), set apart by space and colour.
  Next: Rulings 7-15 and 18-22, and the five constants for the maintainer.

- **2026-12-09 (second)** — Yue answered the picker's look, and the dialog is revised (PR #2066).
  He kept the dropdown and asked for each scan's range and step in its entry. He also found the
  pattern summary hard to read, the Phases placeholder "aggressively AI", the rows misaligned
  and the centre dots too many. *Changed:* `patternFacts` gives four labelled values in place of
  one sentence; `scanText` writes a scan's entry, in µs for a flight time; "Optional" replaces
  the placeholder; every row aligns on its text baseline, held by
  `test_the_new_project_rows_share_a_baseline`; the dialog has no centre dot; its dropdowns use
  the text font; `suggest_instrument`'s note is plain, and now says the geometry is assumed,
  which the old one left out. `structureSummary` had no caller and is gone.
  *Not generalised:* the other GUI panels join facts with centre dots too, many of them on
  screens he has approved, so that sweep is his to ask for.
  *Next:* his look at `2006-screenshots/README.md`, then merge.

- **2026-12-09** — the zip of patterns joins the refusal (PR #2066, after #1592 merged).
  A `.zip` holding several patterns, read with no `scan=`, is now refused and lists its members,
  as every multi-scan format is. This is item 2 of #1593, settled by § Rulings 23; items 1 and 3
  had landed in #1592 and #1602, so the inherited note is gone. Two consequences were fixed with
  it. A member that itself holds several scans is refused with "extract that member", since its
  own reader's `scan=` advice would pick another member. `ScanInfo` gains `axis`, so a
  time-of-flight member's range reads in µs, and the listing takes the caller's reader options.
  *Settled by Claude:* `ScanInfo.axis` takes `PatternData.axis`'s name and spellings (Rule 5
  *Convention*); the alternative was to leave the unit off every range. A check the same
  day agreed on the field and its name. It was not blind, since it found the built field. It
  caught the first default, `"two_theta"`, which was false for a `.uxd` φ scan. The default is
  now `None`, "not stated".

- **2026-12-07** — part 3, by a ghostshift runner. PR #2066.
  A vendor file that holds several scans is no longer read as its first scan when nobody
  named one. `read_pattern` now stops and lists the scans, each by its range, step, point
  count, temperature and the file's own label, saying once what every scan shares. The
  GUI's New project dialog asks which scan to read and will not create the project until
  one is chosen. A project made before this change still opens, on the scan it was fitted
  on. Seven codes of § Rulings 16-17 now carry Yue's dated tier-3 approval. Of the six
  constants Ruling 16 sent to the generality judge, one is approved on its check and five
  are back with Yue at unaudited, two of them because a judge's `holds` does not approve a
  constant that sets where a repair becomes a refusal.

  *Done*: `io/formats/base.require_scan` raises `ScanNotChosen` (a `ValueError` carrying the
  format's `ScanInfo` listing as `.scans`) in the six multi-scan readers (`ras`, `rasx`,
  `bruker_raw`, `xrdml`, `uxd`, `brml`). `PATTERN_MULTISCAN_DEFAULTED` is retired from
  `help.py`, `_audit.py`, the skill's diagnostics reference and its two copies,
  `help_keys.json`, the manual and `io/CLAUDE.md`, with a release note
  (`docs/releases/unreleased/2066.code-to-check.md`). `rietx index` gains `--scan` and turns
  the refusal into a usage error in its own spelling. `Project.open` reopens a project that
  recorded no scan on scan 0, writes `scan="0"` into its data reference, and still raises
  if the parsed-array fingerprint disagrees. The GUI: `imports.preview_pattern` returns
  `scan_required: true` and `scans` instead of a curve for such a file; New project's Scan
  picker opens on "Choose a scan…", `wizard.blocked` says "Choose which scan to read.", and
  a failed re-read puts the picker back; `series.members_from` and both Series panels
  refuse a member of several scans, since a series row has no scan control yet. The
  quickstart's Pattern step describes the picker. `_audit.py`: § Rulings 16-17's seven
  codes at tier 3 approved 2026-11-22 by Yue; `MAX_HKL_GRID_POINTS` tier 3 `checked`;
  `TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`,
  `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV` back at unaudited with the judge's verdict in each
  row's evidence; `RECIPE_PLAN_STAGED`'s grounds lose a 0.0004-esd figure the judge found
  measures a different change (WP-2045's ftol shift, not staging against one pass).
  WP-2243's Inherited gained the series-member refusal. `/code-review high --fix` found 6
  and fixed 4 (each of the two Series panels refusing such a member, the temperature in
  the listing, the picker reset); it declined 2: the stray `.rex` directory `Project.create` leaves on a failed
  read (predates this branch) and the uncapped listing (Ruling 23 says "listing each scan").
  A blind reader-output check then judged three parts of the refusal junk: the per-line
  range, step and point count where every scan shares them (101 identical lines on the
  mesh file), a sentence restating the rule, and the old warning's `list_scans` pointer
  missing. All three were fixed (`dc92ee9c2`).
  *Measured* (Darwin arm64, `[dev]`, merged with `origin/main` at `cbd3f05d1`): fast selection 17 318 passed, 497 skipped, 31 xfailed, 1 failed in 695 s, on the
  tree before `36cd5b452`. The failure was main's new demand (WP-2037,
  `tests/test_silence.py`) for a fire-and-silent pair per code whose row declares a
  warning response: three of this branch's rows had none. `36cd5b452` adds them, and the
  reader, project, GUI-server, silence, audit-table, help and docs-consistency files then
  ran 960 passed, 2 skipped, 0 failed.
  Collected in the fast selection against `cbd3f05d1`: +8 (`test_readers.py` +2,
  `test_gui_server.py` +2, `test_project.py` +1, `test_silence.py` +3), every other file
  equal; that is 10 tests added, 5 rewritten away and 3 silence cases. The 10 added tests cost 0.17 s together in that run, the
  slowest 0.05 s; the three silence cases 2.5 s together, run alone. `npm --prefix gui test` 1178 passed,
  `svelte-check` 0 errors, dist rebuilt. `tests.reader_output` exits 0. Vale 0 errors
  (306 warnings, none on a line this branch wrote).
  *Generality* (judge, 2026-12-07), verdicts: `GSAS_BANK_COMMENTED`,
  `GSAS_EXP_REFINE_FLAG_MERGED`, `PATTERN_ROWS_DROPPED`,
  `RECIPE_BACKGROUND_PEAK_DEGENERATE`, `RECIPE_ENGINE_DEFAULT_DECLINED`,
  `TOPAS_PHASE_TERM_READ` **hold**. `RECIPE_PLAN_STAGED` **weak** (the one figure quoted
  for staging's cost measures a different change; what would change it is one pass against
  the staged plan on the two committed recipes). Author: the figure is cut; Yue's approval
  stands. `MAX_HKL_GRID_POINTS` **holds** (a refusal before any memory is allocated,
  naming the count). `CIF_ANGLE_CORRECT_MAX_DEG` **holds** (an angle δ off moves d by at
  most δ/2 in radians, 873 ppm at 0.1°). `SYMMETRY_ANGLE_TOL_DEG` **holds** (at most
  8.7 ppm in d). Author: both set the line between a recorded repair and a refusal, so the
  handover rule sends them to Yue whatever the verdict. `TWIN_DISTANCE` **weak** (a split
  site never reaches the distance test, so the narrow reach protects nothing, while a
  duplicate typed to two decimals in a large cell counts twice in silence). Author:
  agreed, to Yue. `LINE_DISPERSION_TOL` **weak** (the census of 7 refused doublets in 576
  is uncited, and which of them this constant refuses is unmeasured). Author: agreed.
  `NEAR_EDGE_EV` **fails** (`dispersion.near_edge` has no caller under `src`, and the
  Theory page says such a request is refused, which no code does). Author: agreed; a
  defect for the successor. The retirement of `PATTERN_MULTISCAN_DEFAULTED`, the legacy
  reopen on scan 0 and the two baselines **hold**.
  *Settled by Claude* (checked blind by a fresh agent, which agreed on all eight; most
  important first): (1) an old project opens on scan 0 and records it, vouched by its
  fingerprint. Grounds: Rule 1's "protects work already done", the bank fallback above it
  in `Project.open`. Alternative: refuse to open. (2) The refusal lists every scan.
  Grounds: Ruling 23's text; the shared facts are said once. Alternative: a head and tail
  with a count. (3) A series member of several scans is refused. Grounds: Rule 1; the
  Series panel has no scan control. Alternative: a per-member picker, which widens
  Ruling 23 and is a GUI design call. (4) pdCIF's `block=` keeps reading the first
  pattern block. Grounds: the ruling named `scan=`, and a new case asks which form fits.
  (5) `rietx index --scan` with a usage error. (6) The picker's behaviour follows Ruling
  23 and its look goes to Yue. (7) An XRDML label that restates the range stays, folded
  into the look question. (8) Five constants back to unaudited, one kept `checked`.
  *Gotchas*: `ScanNotChosen` subclasses `ValueError`, so a caller catching a reader's
  `ValueError` catches it too; the GUI and `Project.open` catch it by name first. The CLI
  rewrite is string replacement on the reader's message, pinned by
  `test_the_index_command_refuses_in_its_own_spelling_and_takes_scan`.
  Next, in order: (1) Yue answers the picker's look on `2006-screenshots/README.md`
  (pinned to this branch's head), because a change to the labels moves the refusal
  message too. (2) Yue tiers the five constants; `NEAR_EDGE_EV` first needs either a
  caller with its own warning code or the Theory page corrected, and
  `LINE_DISPERSION_TOL` a census at 0.5 % and 2 % of Z. (3) Rulings 7-15 and 18-22, the
  code changes and measurements § Rulings settles; Ruling 18's orbit sweep decides
  `SITE_TOL`. (4) pdCIF `block=`, the sibling of this refusal, goes to Yue as a new case.

- **2026-11-24** — part 2 brought to merge, by a ghostshift runner. PR #1636.
  The branch now merges cleanly with main, and Mike's ruling on its ten magnetic rows is in
  the table as he gave it, after one pass of the generality judge. Six of those rows are now
  tier 3 with a dated approval. Three are back with Mike, because the judge found each weak.
  Three stay unaudited by his own ruling. The review also found a real defect on the magCIF
  reader's path. A site 5e-4 to 1e-3 off a parent 4-fold axis is read under the parent and
  built with twice the atoms the file states, with only an info note. It is recorded for
  WP-1918 and is Mike's to rule. Mike's question about which ground wins for a read-time
  default is a brief for Yue below. The PR does not wait on it.

  *Done*: merged `origin/main` twice. The first merge had 19 conflicting hunks in
  `_audit.py`. Each row was taken from the side that tiered it, and every hunk had one such
  side. The two shrink-only baselines were merged as sets against the merge-base (a name stays
  only if neither side dropped it). The five `SEQUENTIAL_WIDTH_GROWTH` rows main deleted
  stayed deleted. The WP file's two handover entries were both kept, and the index
  regenerated. Triage's "lint is red" was stale: the PR's last run (11-17, `5afc3cc3d`) was
  green throughout. Mike's rows (comment of 2026-11-23 09:04Z, corrected 11:47Z):
  `CIF_MAGNETIC_NUCLEAR_GROUP` is tier 3 and kind 2 with his approval, recorded as a
  departure, and has its info response. The 1e-3 merge in `magcif._orbit_size` is now
  `_ORBIT_MERGE_TOL` with a tier-3 row on his ruling that it "stays" and an injected mirror
  case (`tests/test_magcif.py`, 1 test added). `MOMENT_DIRECTION_SUPPORT` is tier 3 on his
  ruling. `SEED_TILT` (with his supercell clause) and `K_MAX_DENOMINATOR` (with his corrected
  stakes) are tier 3, judge-checked. Back to Mike at `unaudited`, each with its reason in
  the evidence: `CROSS_IRREP_DRAWS`, `INVARIANCE_MOMENT_TOL`, `INVARIANCE_POS_TOL`. Left
  unaudited as he ruled: `MOMENT_FORM_AGREEMENT_MU_B` (retired, WP-1918 builds the box),
  `WITHIN_IRREP_DRAWS` (its case is owed first), `CHILD_SITE_TOL` (takes `SITE_TOL`'s tier).
  WP-1918's Inherited gained the 4-fold finding and the three returned rows.
  `/code-review high --fix` found 9 items and fixed 5 nits. It declined 4: the 4-fold band
  (Mike's), stale `magcif.py:` line citations in about 15 rows (a class-wide rewrite, left),
  fullprof's own 1e-4 orbit count (another reader), and whether a refusal threshold such as
  `K_MAX_DENOMINATOR` needs Mike rather than the judge (in the reply to Mike).
  *Measured* (Darwin arm64, `[dev]`, merged with `origin/main` at `00f9c6bc3`): fast
  selection 15 218 passed, 450 skipped, 32 xfailed in 565 s, 0 failed (one test added). Added-test cost: the one added test, 0.11 s locally. A first run on a tree I was still
  editing failed `test_audit_delta.py::test_the_reader_agrees_with_the_import` once. It passed
  alone and on the final tree. `tests.reader_output` exits 0. CI's lint steps run
  locally against the merge-base: ruff, tutorial format, skill caps, skill surface, audit
  delta (1 added, 228 changed, 0 new at `unaudited`), code references and rulebook limits
  pass, and Vale reports 0 errors (282 warnings) over the manual and the tutorials. Probe of the 4-fold case: `P m m m` (BNS 47.249) under
  `P 4/m m m`, a = b = 4 Å, O at d along x. At d = 3e-4 it is merged onto the axis. At d =
  7e-4 it is read under the parent with O unmoved, 4 images where the file's group gives 2.
  At d = 1.2e-3 it is read under the file's own group, `P m m m`.
  *Generality* (judge, 2026-11-24, on this session's eleven rows), verdicts:
  `CIF_MAGNETIC_NUCLEAR_GROUP` **weak** ("the keep rests on an unwritten class"; it holds once
  a sentence admits a recorded read-time keep, which is Mike's question to Yue). Author:
  Mike's approval stands, and the grounds now say it is a second-kind pick outside Rule 1's
  two cases. `_ORBIT_MERGE_TOL` **weak** (the 4-fold band; "unexercised", not "measured").
  Author: agreed. The evidence names the band and the grounds say "never exercises", and the
  finding went to Mike. `CROSS_IRREP_DRAWS` **weak** ("`draws=` is the caller's" is false on
  `solve_magnetic`, so it is an action's threshold). Author: agreed, back to Mike.
  `MOMENT_DIRECTION_SUPPORT` **holds**. `SEED_TILT` **holds**. `INVARIANCE_MOMENT_TOL`
  **weak** (Mike's 2-decimal FYI is a dissent). Author: agreed, back to Mike.
  `INVARIANCE_POS_TOL` **weak** (a 3-decimal hexagonal pair can be 1.5e-3 apart). Author:
  agreed, back to Mike. `K_MAX_DENOMINATOR` **holds**. The three left unaudited **hold**
  (`WITHIN_IRREP_DRAWS` reworded: pairs at 3 draws do run, and what is missing is a case
  where 3 and 12 differ). These are the verdicts and reasons only: the judge's full tables (about 10 kB) stay in the shift's scratch, a deliberate departure from pasting them whole.
  *Settled by Claude* (most important first; checked blind by a fresh agent, which agreed on
  all seven):
  (1) `MOMENT_DIRECTION_SUPPORT` and `_ORBIT_MERGE_TOL` carry Mike's dated ruling, not the
  judge's check. Grounds: each sets an automatic action's threshold, and WP-2238 keeps such
  a constant off the judge (`CONTRIBUTING.md`, `/wp-handover` step 7). Alternative: the
  judge's check, as his review routed rows 3-8.
  (2) The merge was named and tiered in this PR. Grounds: Mike asked for its row, and a new
  name may not enter at `unaudited`. Alternative: leave the literal and owe the row to
  WP-1918.
  (3) The three weak rows went back to Mike. Grounds: § The rule, "a disagreement goes to
  the maintainer", and his "if the judge disagrees on one, send it back to me". Alternative:
  keep them checked.
  (4) `WITHIN_IRREP_DRAWS` stays unaudited until its case lands. Grounds: § The rule, a guard
  no ordinary fit reaches is "recorded kept" only on its injected case. Alternative: tier 3
  now.
  (5) `MOMENT_FORM_AGREEMENT_MU_B` stays unaudited. Grounds: Mike retires it. Alternative:
  tier it until WP-1918 lands.
  (6) Kind 2 for the nuclear-group row. Grounds: Rule 1, two nested models the data could
  score. Alternative: kind 3.
  (7) The 4-fold defect was reported, not fixed. Grounds: it changes magnetic-path reader
  output, which is Mike's (#1075). Alternative: fix it in this PR.
  *For Mike* (draft reply in the shift's batch): the three returned rows; the 4-fold band;
  whether a refusal threshold (`INVARIANCE_*`, `K_MAX_DENOMINATOR`) is an "action" for
  WP-2238's exception; his FYI that the nuclear-group code fires at index 1 with nothing
  chosen (777 of 883 MAGNDATA files on his count).

  #### Brief for the maintainer: which ground wins for a read-time default

  **The decision.** When a file reader fills an open choice by default, and some established
  program makes the same choice while another program or a named competent refiner would
  not, is the audit row tier 2 or tier 3? Mike asked for one sentence in `generality.md`
  § The rule to settle it. It comes to you because it reads into your rule a meaning the
  text does not state.

  **Why it matters.** Tier 2 means the field already does this: a citation, or the same
  default in one of the seven programs. Tier 3 means rietx chose it, and a tier-3 code row
  needs a dated approval. The rule says two things that pull apart here. A program default
  stays tier 2 even if another program does otherwise. And a default that switches on an
  action still faces the judgement ground, where a named dissenter outweighs it. A reader's
  pick is both a default and an act on the model. `SPACE_GROUP_SETTING_ASSUMED` is the live
  case. A bare `F d -3 m` reads as origin 1, as TOPAS and gemmi do. GSAS-II 5.8.4 takes
  origin 2, and the wrong origin swaps a spinel's A and B sites. You approved that row
  "as it stands" on 2026-11-21, but its tier is unwritten and depends on this answer. Mike's
  `CIF_MAGNETIC_NUCLEAR_GROUP` is the other: he ruled it tier 3 on the judgement ground. No
  reader output or warning text changes either way. What changes is which rows need a dated
  approval. Without a sentence, each such row comes back as a question, as these two did.
  Importance: minor.

  **Aim.** I read it as keeping the table honest about who decided: a pick a competent
  refiner would make differently should not be filed as settled by the field. Correct me
  if you see tier as provenance alone, kept apart from the approval gate.

  **Options.** (1) The judgement ground wins at read time. A read-time default that changes
  what is refined, with a named dissenter, is tier 3 with a dated approval, and the program's
  default is cited as evidence. `SPACE_GROUP_SETTING_ASSUMED` becomes tier 3 under your
  2026-11-21 approval. (2) Tier 2 wins at read time. The dissent goes in the row's
  `ambiguity`, and the reader still surfaces the choice, as Rule 1's last paragraph requires.
  `SPACE_GROUP_SETTING_ASSUMED` becomes tier 2 on TOPAS and gemmi, with GSAS-II named. (3) Do
  nothing, and argue each row. Each option costs one sentence or none, and each can be undone.

  **Practice.** This is a rule about rietx's own record, so no diffraction program has a
  practice to follow. `generality.md` already says "an action here still faces the judgement
  ground under tier 3 ... a named dissenter outweighs it" (ruled 2026-10-19). Rule 1's last
  paragraph (ruled 2026-11-21) says a reader surfaces an open choice. Neither says whether
  reading is acting.

  **Recommendation.** Option 1, a lean. The crux is whether a read-time pick is an action. It
  decides which parameters refine, or which atoms sit where, so it acts on the model in the
  2026-10-19 ruling's sense. Option 2 lets one program's default stand for a choice Rule 1's
  unanimity test fails. If you see tier as provenance alone, with the dissent recorded in
  `ambiguity`, option 2 is the cleaner split. That part of the crux is a value judgement.

  **Can PR #1636 merge without the answer?** Yes. No row the PR writes depends on it.
  `CIF_MAGNETIC_NUCLEAR_GROUP` is tier 3 either way, since GSAS-II does not share rietx's
  default. The PR's tier-2 reader rows name no dissenting program. The answer sets
  `SPACE_GROUP_SETTING_ASSUMED`'s tier, which the PR leaves unaudited, and rows written later.

  *Next*: Yue answers the brief, and Mike answers the reply (three rows, the 4-fold band,
  the refusal-threshold reading). Then the successor PR writes those answers and the 2026-11-21
  and 2026-11-22 rulings into `_audit.py` (§ Rulings 7-23), builds the consent lines' changes
  with their tests, and closes the 36 rows left at `unaudited`. WP-1918 builds the print box
  and settles the 4-fold band.

- **2026-11-21** — A rulings triage, docs only (PR #1759), over this file and PR #1636's
  batch. The gate ruling this WP waited on was made on 2026-11-16, and PR #1636 has since
  tiered 218 rows under it. So what waits now is that PR's batch. Of its items, six are
  settled by a written rule or a measurement, 16 were consent lines (answered 2026-11-22, § Rulings above),
  one was a brief (answered 2026-11-21), and the magnetic ones are Mike's. § Rulings above lists each. Nothing was
  built, and PR #1636 needs no change for these rulings to stand.

  #### Brief for the maintainer: two reader picks where careful refiners differ

  **The decision.** For two readers that must choose for the caller, whether each keeps
  choosing and warning (you approve the tier-3 row), or refuses and lists the alternatives
  (Rule 1's third kind). It comes to you for three reasons. Both sit on the main reading
  surface. Two written rules point different ways on the second. And the cost of refusing
  depends on what scientists' files look like, which I have not measured.

  **Why it matters.**

  1. *A file with several scans* (`PATTERN_MULTISCAN_DEFAULTED`). Bruker, PANalytical and
     Rigaku files can hold more than one scan. With no `scan=`, `read_pattern` reads scan 0
     and warns "scan 0 of N". The scans may be repeats, and then scan 0 is fine. They may
     be adjacent ranges, and then scan 0 is part of the measurement. Or the file is a map:
     `panalytical_mesh.xrdml` holds 101 scans, and slice 0 refines as if it were the
     sample. The GUI's import wizard has no scan picker, so it always takes scan 0. If the
     default is wrong, every refined number is a fit to the wrong data, and the warning is
     the only signal. Importance: moderate.
  2. *A bare space-group symbol with two settings* (`SPACE_GROUP_SETTING_ASSUMED`). A
     symbol such as `F d -3 m` with no origin choice and no operator list names two
     settings. The reader takes gemmi's first (origin choice 1) and warns, quoting the cell
     contents each setting implies. A file that lists its operators never reaches this
     code. The wrong origin swaps a spinel's A and B sites: A2BO4 in place of AB2O4, and
     wrong weight fractions. Importance: moderate.

  **Aim.** I read the aim as Rule 1: a default acts only where every competent refiner
  would act the same way, and nobody fits the wrong pattern or structure without being
  told. Correct me if convenience on the common file should weigh more.

  **Options.**

  - Multi-scan file. (keep) Read scan 0 and warn, with the tier-3 row approved. Nothing
    changes, and a mesh can still be fitted as one slice under the warning. (refuse)
    Refuse when there is more than one scan and no `scan=`, listing each scan's range and
    step. A python caller pays one rerun with the list in hand. The GUI needs a scan
    picker, about a day. It changes reader output and is undoable. Dropped: returning
    every scan, as GSAS-II imports each as its own pattern, because `read_pattern` returns
    one pattern and the series reader serves many.
  - Bare symbol. (keep) Origin choice 1 with both settings quoted: tier 3 approved, or
    tier 2 on TOPAS's and gemmi's default with GSAS-II named as the dissenter. (origin 2)
    Origin choice 2 for a centrosymmetric group, as GSAS-II does. Published structures
    mostly state origin 2 (issue #217). A TOPAS `.inp` keeps origin 1, which is that
    format's own rule. It changes reader output. (refuse) Refuse a bare two-setting symbol
    and list both settings with their contents, so the caller adds `:1` or `:2`.

  **Practice.** For multi-scan files, GSAS-II 5.8.4 imports every scan as its own pattern
  (`G2pwd_Panalytical.py:50-76`, `G2pwd_rigaku.py:222-250`, read on 2026-11-17). The other
  six programs were not checked, and `docs/practice.md` has no section on this. For bare
  symbols, GSAS-II 5.8.4 takes origin choice 2 (`G2phase_CIF.py:729-783`), and TOPAS and
  gemmi take origin choice 1. FullProf was not checked. The rule conflict is in
  `generality.md` § The rule's tier 2: a program's default stays at tier 2 despite a
  dissenter, while for an action a named dissenter outweighs the default. Reading a symbol
  is both a default and an action.

  **Recommendation.**

  - Multi-scan: refuse, as a lean, and a close call. The pick is right only when the scans
    are repeats. For ranges and maps the warning forces the same rerun a refusal would, but
    only after a fit to the wrong data. A mesh user and GSAS-II would both choose
    otherwise, so Rule 1's unanimity test fails. Keep loses on that. Its one advantage is
    the GUI, which needs a picker anyway before it can read anything but scan 0. Finding
    that most multi-scan files on users' disks are repeats would flip me.
  - Bare symbol: keep origin choice 1, as a lean with low confidence. Nobody has counted
    which files reach this code. Formats that state their operators never do, and TOPAS
    files mean origin 1. The crux is whether the files that do reach it are mostly typed
    from papers (origin 2) or written by programs that mean origin 1. A count of bare
    two-setting symbols in the corpora by source would settle it. A majority typed from
    papers would flip me to origin 2. Refuse loses to both, because the warning already
    quotes both settings' contents, which is the ranking Rule 1's second kind asks for.

  *Next.* Yue answers the consent lines and the brief, and Mike answers the magnetic rows.
  Then PR #1636's successor dates the approved rows into `_audit.py`, builds the consent
  lines' changes with their tests, and writes the closing tests for the 36 rows left at
  `unaudited`.

- **2026-11-17** — part 2, the tiers, by a ghostshift runner. PR #1636.
  Ruled by Yue, 2026-11-16 (decision walk): run 2005-2007 now under the gate as written.
  Three of every four reader, crystallography and GUI rows in the audit table now carry a
  tier with its evidence. Almost all of them are tier 1, because a reader's code records a
  repair the file's format forces, which is what the WP expected. The rest are rietx's own
  numbers or conventions. They need the maintainer's approval or a test before they can be
  tiered, and each is written up with what it waits on. Nothing was removed, and no level or
  message changed, so a reader receives the same text. One inherited suspicion is now a
  confirmed defect: the FullProf reader builds a 0.4 % vacancy as a full site and says
  nothing.

  *Done*: 218 of the 290 unaudited rows tiered (98 codes, 56 of them given a response; 58
  suggestion sites; 62 constants): 190 tier 1, 25 tier 2, 2 caller, 1 invariant. `2006-batch/tiers.md` holds the other 72: 36
  tier-3 candidates with both grounds and their stakes (14 codes, 22 constants, the magnetic
  ones marked for Mike) and 36 constants left at `unaudited` with the test that would close
  each, plus the three reader decisions audited by hand and 59 lanes' notes on tiered rows.
  `2006-batch/surface.md`: the walk re-run at HEAD (2 504 entries), 29 entries reached by no
  use, all rigid-body and restraint constructor fields, each recommended kept; the three
  exports the WP named, kept; the declared names with no writer. `SuggestedAction.vetoed_by`'s
  two docstrings now say what sets it. `docs/practice.md` gained this session's tier-2
  program-default rows. Inherited pruned: the `VOLUME_RATIO_BOUNDS` entry went (tiered 2 under
  the #1121 ruling, 2026-10-24); the seven-programs rule went (it is in `generality.md`); the
  WP-2001 mechanics went, and its GUI guard note with it (`Plan.svelte`'s 0.98 is an initial
  value replaced by `GET /api/plan` on load, so the GUI holds no second copy); the five reader
  decisions went (dif, peaklist and gsas are walked rows, bruker_raw and pdcif are audited in
  `tiers.md`, and pdcif's zero-weight note was stale: WP-1952 excludes the point and reports
  it); the B15 entry went (the form-factor rows follow 2002's ruling); the #1058 triage line
  went (part 1 landed). `PATTERN_DEAD_CHANNELS` is shared with `refine.py` and left to WP-2005.
  `/code-review high --fix` did not run: the branch's python is table data and two docstrings,
  and the generality judge read the table.
  *Measured* (Darwin arm64, `[dev]`, merged with `origin/main`): fast selection 14 685 passed, 433
  skipped, 32 xfailed, 1 failed in 645 s: `test_silence.py`, because a code row declaring a
  `warning` response needs a silence pair (a fixture where it fires and one where it stays
  silent). The 31 warning responses without one were held back, each proposed sentence kept in
  `tiers.md`'s notes; `test_silence.py` and `test_audit_table.py` then passed (59). No test added. `tests.reader_output` exits 0 (unchanged against the merge-base). `session_usage.py lanes` finds no lanes
  under this runner's id; three read-only lanes wrote the rows (Opus on crystallography,
  Sonnet on the pattern readers and the project readers).
  *Findings, nothing fixed*: (1) `fullprof._OCCUPANCY_RTOL` (5e-3) builds a site at Occ ×0.996
  beside full ones as full, with no record; ×0.995 is refused (probed); it also gates the
  magnetic Scale × f² match. (2) `FULLPROF_OCCUPANCY_UNCHECKED` warns on every one-atom phase,
  including symbols with one setting (F m -3 m probed). (3) `GSAS2_CIF_FIELD_NOT_WRITTEN`,
  `GSAS2_INSTPRM_FIELD_NOT_WRITTEN` and `GSAS_PRM_FIELD_NOT_WRITTEN` warn on every write, which
  § Attention is a cost's clause 1 does not admit. (4) `CIF_MAGNETIC_SYMMFORM`,
  `GSAS2_GPX_PHASE_MAGNETIC` and `RECIPE_FIELD_DROPPED` raise at two levels under one code. (5)
  `cif.py:98`: a fixed angle within 1e-3° of its value is neither snapped nor reported (≤ 8.3
  ppm in d). (6) `gui/imports.WAVELENGTH_RTOL` (5e-4) matches Cu but not a header's 0.71 (Mo)
  or 0.56 (Ag). (7) `bruker_raw.py:346`'s `atol=1e-6` runs with numpy's default `rtol=1e-5`, so
  the tolerance applied is about 1e-4°. (8) GSAS-II 5.8.4's CW `.prm` importer never reads
  PRCF12 (in `docs/practice.md`).
  *Gotchas*: a reader code's `where` is an interval or a column name, never a parameter path,
  so every reader row with a response declares `scope`. Seven code rows are tiered on the act
  alone, and each holds only as far as the threshold rows it names, all of them in `tiers.md`.
  *Generality* (judge, 2026-11-17; 104 of 222 rows read in full, 31 evidence claims checked):
  tier 2, 23 of 26 hold; caller, both hold; warning sentences, 33 of 37 name a result number;
  tier-1 sample, 44 of 45 hold; escalation family, none. Weak: `RECIPE_PLAN_STAGED` (PowderLine
  dissents; author: agreed, now a tier-3 candidate); `GSAS2_INSTPRM_GEOMETRY_ASSUMED` (kind 3,
  sentence named no number; author: fixed); `CALC_POINTS_PER_FWHM` (the tests do not exercise
  it; author: agreed, back to unaudited); `K_FLOAT_TOL` and `_SNAP_MESSAGE_SITES` (no invariance
  or cap test; author: agreed, back to unaudited); the three writer warnings' level (author:
  agreed, a level change is the maintainer's). Cannot tell: `FULLPROF_ORIGIN_CHOICE`'s manual
  quote (author: checked in FullProf 8.20's manual, cited in the row). Magnetic rows that settle
  a reading default: `CIF_MAGNETIC_CENTERING_ASSUMED`, `CIF_MAGNETIC_ION_UNCHARGED` (info, yet
  its sentence asks for an act), `TOPAS_MOMENT_ION_UNCHARGED`, for Mike.
  *Settled by Claude* (most important first): code rows tiered on their act with the
  threshold left separate, under § The rule's "each part tiered on its own" (the alternative
  held the code row back with its threshold); `RAS_ATTENUATOR_PRESENT` at tier 2 on GSAS-II's
  default although no `.ras` on disk varies the column, under tier 2's program-default clause
  (alternative: a tier-3 candidate); two caller rows, under the caller class's two conditions;
  the judge's weak rows taken back to unaudited rather than argued, under B10 and the
  invariance rule; `/code-review` skipped, under its prose-only clause read for table data;
  `vetoed_by` documented rather than written, under WP-1076; `PATTERN_DEAD_CHANNELS` left to
  WP-2005 to avoid a shared row.
  *For the maintainer*: approve or demote the 36 tier-3 candidates (`tiers.md`; magnetic ones
  are Mike's); rule on the FullProf occupancy repair, the one-atom warning and the three
  writer warnings (each changes what a reader receives); the recipe hump `0.0` (still on the
  2026-11-16 list); write or retire the declared names in `surface.md`.
  Next: the maintainer's batch. Then the 31 silence pairs, which give the held warning responses. Then the approved rows dated into the table, and the 36 left
  constants closed by the tests `tiers.md` names (one small test each), then the numbers
  inside dicts and lists (still unaudited by hand).

- **2026-10-24** — PR #1101 merged (`50bc4555`, review round 4), by `/pr-review`.
  *Done*: part 1, which removes and rules on nothing.
  `tests/reachability_walk.py` (run by hand, not collected) writes
  `docs/wp/2006-batch/reachability.csv`, one row per `derive_surface()` entry
  (2 267). `collate_inventory.py` writes `inventory.json` from the tree and the
  one hand-written input, `judgements.json`: 115 codes with raise site, level,
  condition and act or judgement; 225 module-level numbers with what each
  decides; the reader decisions; the GUI's HTTP error names. The maintainer
  accepted the folder's place under `docs/wp/2006-batch/` (2026-10-24).
  *Measured*: `cut_texts()` over `judgements.json` returns nothing at the merged
  head; the review re-scanned all 346 texts by hand over three rounds.
  *Gotchas*: the walk reads text, not imports, so a common member name
  over-counts and a `getattr` with a built string is missed; each cell carries
  its evidence grade. The GUI side has 32 names by AST where the WP says 27.
  Next: part 2, the tiers, after the gate ruling (WP-2004).

- **2026-10-18** — created, from the milestone's opening session.
