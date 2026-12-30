# WP-2006 — Readers, crystallography and GUI codes, and the dead surface

Milestone: generality · Status: 🔄 2026-12-24 — PR #2192: the readers' rulings and Yue's four of 2026-12-22 built; the two CIF angle constants and the hkl-grid ceiling carry Yue's date, a site listed twice is judged at 0.005 of a cell edge (his ruling), a CIF with embedded reflections reads in linear time, Ruling 15 is settled, and Yue approved its two open constants as they stand (2026-12-24); PR #2524 closed 15 numbers' rows with tests, removed two, and built the export dialog's `.instprm`; the magnetic and symmetry-mode tolerances: seven closed with tests, eight stay unaudited, ruled by Mike (PR #2554); the last reader limits are closed (branch `wp2006-last-reader-limits`)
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

- **2026-12-26, from hunt 13: a weight column with nulls at its ends is dropped whole, and with it the points
  the authors left out.** This bears on the ruling of 2026-10-26 (#1181), so it is Yue's. Of 431 powder
  deposits read from the COD, 404 state `_pd_proc_ls_weight`, and 180 of those hold `.` on some rows.
  In 177 the nulls are only at the two ends, and in 176 the calculated column is null on the same rows, which
  is how GSAS writes a point outside its range. The reader then drops the column. 107 of the files also
  hold zero weights, whose exclusion is lost. In 51 of 171 the file's σ differs from the Poisson one by more
  than 1.2 times, and in 16 by more than 3. The only word is the info `PATTERN_WEIGHT_UNUSABLE`.

  *What it does to a fit.* COD 2300558 (NiSi in a diamond cell, synchrotron) has 594 nulls, every
  point past 25.5°. The detector reads zero past 31.1°. As read, it fits at Rwp 0.273 with a 0.034 Å too long.
  With the file's zero and null weights as exclusions it fits at 0.027 with a 0.0046 Å short, 1.1 esd (published
  Rwp 0.011).

  *Options.* (a) A null weight at either end of the column, where the file's calculated column is null
  too, is a point the authors left out: weight zero, by `PATTERN_ZERO_WEIGHT_EXCLUDED`'s route and count. A null inside
  the range still drops the column. (b) Any null is such a point. (c) As now. *Lean:* (a). The file says it
  twice, and `docs/practice.md` reads GSAS-II's unused code to the same intent. The ruling was made on the
  column as a whole, before this count.

  *Counted by kind, 2026-12-27 (all 404).* 97 files leave out a range: 20 or more `.` rows at one end or both, with the
  calculated column `.` on exactly the same rows, and a median of 47 % of the file's points. 80 have one `.`, on the
  last row. 3 state `?` on every row, a missing column. No null stands inside a range. Where the authors also
  say in words what they left out, the ends agree (2242861 below 3°, 4001888 above 39.2°). The pdCIF dictionary gives a
  zero the meaning "not used for refinement" and a null none, so it does not settle this. Fox does use the
  column, point by point, which the ruling's survey had not found (`docs/practice.md`). A fifth option:
  (d) the column stays dropped, and the zeros in it, the dictionary's own mark, still exclude their points (107 files).
  A sixth: (f) the exclusions of (a) with the Poisson σ kept, which leaves the ruling's σ half as it stands. 4 of the 177
  columns look like esds. The file's σ is off the Poisson one by over 1.2 times in 47 of the 97 and 4 of the 80.
  The blind check of 2026-12-27 found that the ruling covers the case, and picked (a) for `.` alone. If (a) is ruled,
  `PATTERN_ZERO_WEIGHT_EXCLUDED`'s message ("carry _pd_proc_ls_weight = 0") needs other words and the share of points.
  *Answered 2026-12-27.* Yue left the call to Claude's judgement. **Settled by Claude: (f).** The range is excluded, and σ
  stays as the ruling of 2026-10-26 has it. (a) had been built ahead of the answer (§ Handover log).
- **2026-12-26, from hunt 13: a case for Ruling 23's origin warning.** The TiO₂ CIF of Zenodo 24091690 states
  `I 41/a m d` with origin-2 coordinates and no operators. rietx keeps origin 1 and warns, naming O16 Ti8
  against O8 Ti4. A user who reads past it gets 5.0 wt% of it in a four-phase mixture where origin 2
  gives 11.8 and GSAS-II 12.4(10). Rwp is 0.146 and 0.145, so the fit does not show it. The warning is the reader's, and
  `summary(deliverable='qpa')` does not repeat it unless the caller hands the reader's list on
  ([2304](2304-a-readers-repairs-reach-the-fits-diagnostics.md)'s subject). Nothing is asked.

- **2026-12-23, from WP-2416: `LINE_DISPERSION_TOL` and its refusal are gone.** An emission line
  whose f′ or f″ differs from line 0's by more than 0.5 % of Z has a structure factor of its own
  (`LINE_SHARE_TOL`). § Rulings 16 has nothing left to approve for the old number. The merge of
  `main` into PR #2535 dropped the old row and PR #2524's two tests of the refusal.
  PR #2524's removal of `NEAR_EDGE_EV` stands.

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
- **From WP-2001 (2026-10-19): numbers inside a dict, list or array.** Done 2026-12-24 (handover): the walk sees them, and `_audit.TABLES` lists the containers that choose nothing. Seven choices stay there for their area's owner.
- **From [2014](2014-a-heuristic-meets-the-judge-on-every-path.md)'s close (2026-11-17): a silent repair in the FullProf reader.** Built 2026-12-22 as § Rulings 7: `FULLPROF_OCCUPANCY_UNEQUAL` warns where a phase whose `Occ` values differ by less than 0.5 % is built full. Checked again 2026-12-25: one site scaled by 0.996, 0.9951 or 1.004 warns. `_OCCUPANCY_RTOL` now gates only the magnetic Scale × f² match, which is Mike's.
- **2026-10-20, from [1986](1986-guides-and-theory-move-over-and-the-old-tree-retires.md): declared names with no writer.** `PhaseMicrostructure.separable` and `.size_strain_collinearity` (written only on the report's copy) and `ProjectFormat.refuses` (set by no member). Re-checked 2026-11-17; the write, retire or document choice is in `2006-batch/surface.md` for the maintainer. The third, `SuggestedAction.vetoed_by`'s docstring, was fixed in part 2.
- **2026-11-28, from the issue triage (issue #1629, WP-1448's follow-ups): two constants whose
  original choice has no record.** `crystallography.cif.CIF_ANGLE_CORRECT_MAX_DEG` and
  `crystallography.symmetry.SYMMETRY_ANGLE_TOL_DEG` predate the WP-1066 rename, so the
  alternatives first weighed are lost. Checked against the tree at `300853e90`: both are still
  `unaudited`, and item 16 of § Rulings settles them at tier 3. The successor that writes those rows
  writes their `evidence` as the record of that day. A `*(Chosen: …)*` tag (root CLAUDE.md,
  WP-1448) may point at it only if that record names what was rejected. Settled by Claude
  2026-11-28 under WP-1448's rule: no record of the original choice is reconstructed.

- **2026-12-22, ruled by Yue: two calls that held PR #2192, and the rule for a reader's
  refusals.** He was shown a brief of five items and answered: "1. Accept all 2 settle the
  ones you can and narrow the ruling. 3. a 4. c 5. go". Items 2 and 4 are this WP's.
  - **Item 4, option (c): a file that states no geometry reads as "not stated".** This
    covers a GSAS `.prm`, which never states one, and a GSAS-II `.instprm` with no
    `Diff-type`. Both readers return `Geometry.kind = "unstated"`. The fit then applies and
    frees nothing geometry-specific, and its `GEOMETRY_UNSTATED` warning names the fix. It
    replaces § Rulings 22 (GSAS-II's rule: one wavelength is a capillary, a doublet a flat
    plate), which PR #2192 built for the `.prm` and main uses for the `.instprm`. The
    217.5 mm against 200 mm radius question goes with it. The options he passed over: always
    a capillary, as main reads a `.prm`; GSAS-II's rule; a refusal until the caller names a
    geometry. Built 2026-12-22 in PR #2192, the last box of § Tasks.
  - **Item 2, option (b): the 2026-11-28 ruling is narrowed.** As the brief put it: "A PR
    may settle a refusal itself when main could not read that file before, and when the
    error names the fix. A blind check is still required." Three things still go to
    him: a reader that picks a reading, a reader that sets a default, and a refusal of a
    file main reads today. `docs/rulings.md` § Triggers holds it. It replaces "each new
    non-magnetic case still goes to Yue" in the 2026-12-02 entry above.
  - **Item 2's three cases.** Two are settled by Claude under this ruling: the `.pcr`
    fields (WP-2058) and the square NeXus block (WP-2394). Both are refused, and a blind
    check on 2026-12-22 picked the same.
  - **The third case, settled and built 2026-12-22 (§ Rulings 21): a recipe stating a number of background terms, no
    coefficients and no refine flag.** The brief leaned to a refusal, and the shift lead
    asked for one. The blind check picked the other way and found a fact the brief left
    out. Main reads such a recipe today (`io/recipe.py`, `_read_background`), so under the
    narrowed ruling a refusal of it is still Yue's to give. The checker's pick is to read it
    with a warning. The message would say the background is held at zero, that the scale and
    Biso absorb any real background, and that stating the coefficients or setting the refine
    flag fixes it. Its grounds: GSAS-II holds zero here too, zero is right for a
    background-subtracted pattern, and a changed level is Claude's to settle. The checker also
    found `help.py`'s `RECIPE_BACKGROUND_RESEEDED` entry wrong for this shape: it said the
    terms "start at zero and refine". The held shape now has its own code and entry. GSAS-II's
    scripting default is a first term of 1.0 with the rest zero (`GSASIIscriptable.py:712`),
    so it holds a flat one count and not zero, as the generality judge found.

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
      successor's. 2026-12-13: Ruling 14 built; Ruling 18 reversed by Yue (PR #2205).
      PR #2192: the readers half built, Rulings 5, 7-13 and 19-22; 12 already held.
      Left: 15, whose snap premise failed (§ Rulings 15).)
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
- [x] A GSAS `.prm`, and a GSAS-II `.instprm` with no `Diff-type`, read as
      `Geometry.kind = "unstated"` (ruled by Yue 2026-12-22, § Inherited). The `.prm` half
      changes PR #2192. The `.instprm` half changes main's reader
      (`io/instrument_profile.py`). Each reader's own `…_GEOMETRY_ASSUMED` code then has
      nothing to say beside the fit's `GEOMETRY_UNSTATED`, so its row, help entry and skill
      row are re-judged. The two writers' readback checks and the GUI's import form follow.
      Release note: what a caller receives changes. (2026-12-22, PR #2192: both codes gone.
      The import form reads rietx's own profile file alone, so a test pins that a profile
      saved from a `.prm` imports as unstated, and no GUI code changed.)
- [x] Date the three constants Yue approved on 2026-12-22 (§ Rulings 16) in `rietx._audit`. The
      hkl-grid refusal names its fix, a larger d_min or a smaller cell.
- [x] `TWIN_DISTANCE` as a fractional bar, measured (§ Rulings 16). A duplicate site typed to two
      decimals in a 20 Å cell lies 0.1 Å from its twin, so the 0.02 Å bar keeps both. *Measured
      2026-12-22 (handover entry); the constant is unchanged.*
- [x] Set `TWIN_DISTANCE`'s bar (§ Rulings 16): 0.005 on each fractional coordinate, in
      `_sites_listed_twice`, the moment test in `_drop_listed_twice` and the messages. The
      constant is now `DUPLICATE_COORD_TOL`.
- [x] A CIF with a long embedded text field reads in quadratic time. Five patterns begin `^\s*`
      under `(?m)`, and `\s` crosses line ends, so each blank line rescans the rest of the run:
      `magcif.refuse_draft_tags` and `refuse_modulation` (run once per tag, on text whose fields
      were just blanked), and three in `cif._magnetic_content`. `[^\S\n]*` stays on the line.
      Measured in the 2026-12-22 (later) entry. (2026-12-24, branch `wp2006-cif-text-speed`.)
- [x] The export dialog writes a GSAS-II `.instprm` for an unstated instrument, with no
      `Diff-type` line and the omission named, where it refuses today. Yue ruled on
      2026-12-17 (WP-2378) that a person exports "just without those settings", and
      WP-2378's settled item 6 missed this refusal. `write_gsas2_instprm` takes the
      `strict=` keyword its siblings have. Found by the blind check of 2026-12-22.
      (2026-12-22, PR #2524.)
- [x] The tests that close the gui, io, fullprof, topas and first crystallography rows of
      `2006-batch/tiers.md` § Left at `unaudited` (2026-12-22, PR #2524).
- [x] `fullprof._USER_B_ATOL_FM`: its named test needs a FullProf 8.20 run. (2026-12-24: tier 1.
      A public `.pcr` that FullProf 8.40 rewrote shows its five decimals, so no run was needed.)
- [x] `peaklist._MIN_ROWS`: say so when a `.pks` or `.udi` opens as a scan, then its tier
      (2026-12-23: `MAX_UPLOAD_BYTES` and `dif._MIN_ROWS` hold at tier 3). (2026-12-24:
      `PATTERN_MAY_BE_PEAK_LIST`; the 8 at tier 3, `checked`.)
- [x] Yue's date on `CIF_STATED_MULTIPLICITY_SNAP_TOL` and `DUPLICATE_U_TOLERANCE` as they stand
      (§ Rulings 15). "Approve", 2026-12-24.
- [x] `LINE_DISPERSION_TOL` is replaced by one |F|² per line past 0.5 % of Z (settled by Claude
      2026-12-23 in WP-2416 § The calls, PR #2535).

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
   default `rtol`. **Built 2026-12-12**, with its closing test.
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
   docstring rule, "a real partial occupancy is refused rather than rounded off". **Built
   2026-12-12**: two sites' ratios agree within their two printed roundings (half a unit in
   the last place of each `Occ`, scaled by M/m). **Ruled by Yue 2026-12-22, and built:** a file
   whose ratios differ by more than that and by less than 0.5 % is read, with a warning; 0.5 %
   or more is refused. "Off by" is the difference between two sites' ratios over the largest
   ratio, with ratio = `Occ` × M_general/M_site. The warning is `FULLPROF_OCCUPANCY_UNEQUAL`, and the 0.5 %
   is `_OCCUPANCY_REFUSED_FROM`, tested before the printing is read, so an `Occ` printed `1.`
   cannot hide a factor of two. `_OCCUPANCY_RTOL` keeps the magnetic match alone, and its row
   stays with Mike at `unaudited`.
8. `FULLPROF_OCCUPANCY_UNCHECKED`: fire only for a one-atom phase whose symbol has a second
   origin setting (clause 1 of *Attention is a cost*). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 1. **Built 2026-12-12**: it fires where the reader resolved a bare symbol to `:1` or `:2`.
9. The three writer notices that fire on every write (`GSAS2_CIF_FIELD_NOT_WRITTEN`,
   `GSAS2_INSTPRM_FIELD_NOT_WRITTEN`, `GSAS_PRM_FIELD_NOT_WRITTEN`): the fixed part moves to
   each writer's docstring and help entry, and a code stays only for a dropped item that
   varies with the model (clause 1). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 1. **Built 2026-12-12**: each code fires only on what this model loses, a geometry field compared against what reading back gives (`_unwritten_geometry`); the background, which no instrument file holds, is fixed text.
10. `RECIPE_FIELD_DROPPED`: split into one code per level (clause 2). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: *Attention is a cost*, clause 2. **Built 2026-12-12**: the warning site is `RECIPE_SOLVER_DROPPED`. **Re-settled by Claude 2026-12-12, checked blind:** every GSAS-II algorithm minimises the same weighted χ², so a converged answer does not depend on the dropped one and the reader owes no action: info, by clause 2. At info the split has no premise, so the site is one more `RECIPE_FIELD_DROPPED` and `RECIPE_SOLVER_DROPPED` is gone. The checker picked this on that ground.
11. The recipe hump's `0.0 if pos is None`: refuse a background peak with no position, under
    the 2026-11-02 ruling that made `HumpComponent.position` required. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: that ruling. **Built 2026-12-12.**
12. A symmetry-fixed angle within 1e-3° of its value (`cif.py:98`): snap it and record
    `CIF_CELL_ANGLE_CORRECTED`, as the reader already does from 1e-3° to 0.1°. **Settled by Claude 2026-11-22, checked blind:** NOT the proposal: leave a symmetry-fixed angle within 1e-3° as stored, with no record; the proposal (snap it and record `CIF_CELL_ANGLE_CORRECTED`) was the alternative. Grounds: nothing changes, so there is no repair to report, and a record would fire on rounding noise (*Attention is a cost*, clause 1). **Checked 2026-12-12: already the behaviour.** `cif._correct_symmetry_angles` skips an angle within `SYMMETRY_ANGLE_TOL_DEG` (1e-3°) with no record, so no code changed.
13. `gui.imports.WAVELENGTH_RTOL`: match a header to the rounding of its own printed digits,
    so 0.71 Å reads as Mo and 0.56 Å as Ag. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the printed-digit convention (`CIF_PRINTED_ROUNDING`). **Built 2026-12-12**: the band is the wider of the constant and the header's printed rounding; the row is tier 1 with the closing test `tiers.md` named. The text readers hand on the header's own token (`io.formats.base.stated_number`), since a `float` round trip turned `0.70000` into `0.7`. **Narrowed 2026-12-22, checked blind:** a header printed to one decimal gets the constant alone, since `0.7` is a synchrotron setting as readily as a Mo tube.
14. `ProjectFormat.refuses`: retire it. No member has set it since WP-2013 (Rule 5). It is a
    deletion, staged in the release notes. **Ruled by Yue 2026-11-22:** retire it, as proposed. `capabilities()` also exposes it as `ProjectFormatCapability.refuses` (`capabilities.py:248`), so the release note names that output change too. **Built 2026-12-12**: both fields gone, with a release note.
15. `CIF_STATED_MULTIPLICITY_SNAP_TOL`, `DUPLICATE_U_TOLERANCE`, `OCCUPANCY_TOLERANCE`: take
    `CIF_PRINTED_ROUNDING`'s per-file printed-digit rule and become tier 1 (Rule 5,
    convention). **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the printed-digit convention (`CIF_PRINTED_ROUNDING`). **Not built 2026-12-12: the premise fails for the snap.** The motivating case for `CIF_STATED_MULTIPLICITY_SNAP_TOL` is a site printed to four decimals sitting 2e-4 off its position (hematite's 6e on rhombohedral axes, x + y = 1.5002). That is four times the printed half-digit (5e-5), so the literal rule would stop moving that site and report it instead. The other two constants need each occupancy's and each U's printed token carried to the duplicate test, which `_site_statements` does not yet hold. Next session: re-settle the snap (half a printed digit, a stated multiple of it, or tier 3 as written) under the funnel with a blind check, since it changes reader output; then build all three. **Not built 2026-12-13**: with Ruling 18 reversed, hematite's four-decimal row still reaches its special position only through this snap, so the 2026-12-12 objection stands as it was; the occupancy and U tokens also still need carrying through `_site_statements` (handover entry, 2026-12-13). **Re-settled by Claude 2026-12-24, checked blind:** no printed-digit rule for any of the three, and no value moves. It would stop hematite's move, and it would refuse 0.523(1) + 0.481(1) = 1.004, which reads today. `OCCUPANCY_TOLERANCE` is tier 1, two roundings to the second decimal. The other two are not arithmetic all the way (the snap in files printed finer than three decimals, the U bar past 1.3e-4), and each sets an automatic action, so they went to Yue. **Ruled 2026-12-24:** "Approve". Both stand, tier 3.
16. Keep at tier 3 as written: `TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG` (the WP-1028 band
    in the root CLAUDE.md), `SYMMETRY_ANGLE_TOL_DEG`, `MAX_HKL_GRID_POINTS` (the shape of the
    approved memory caps), `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV` (an XAFS citation would move
    it to tier 2), `GSAS_EXP_REFINE_FLAG_MERGED` and `PATTERN_ROWS_DROPPED` sites 2 and 3. **Settled by Claude 2026-11-22, checked blind:** the six constants (`TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`, `MAX_HKL_GRID_POINTS`, `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV`) stay at tier 3. Each takes `approved_by="checked"` when its row is written and the
generality judge calls it `holds`; any other verdict sends it to the maintainer. **Ruled by Yue 2026-11-22:** `GSAS_EXP_REFINE_FLAG_MERGED` and `PATTERN_ROWS_DROPPED` sites 2 and 3: tier 3 approved, dated 2026-11-22 ("All as recommended").
    **Ruled by Yue 2026-12-22** ("go on all"): `SYMMETRY_ANGLE_TOL_DEG` (0.001°) and
    `CIF_ANGLE_CORRECT_MAX_DEG` (0.1°) approved at their values; `MAX_HKL_GRID_POINTS` (3×10⁷)
    approved as it stands, so its row takes his date in place of `checked`; `TWIN_DISTANCE` not
    approved, and a fractional bar is measured first, as `TWIN_COORD_TOL` is one. Whether a
    refusal threshold needs his date in general was not ruled. `LINE_DISPERSION_TOL` and
    `NEAR_EDGE_EV` were not asked. **Ruled by Yue 2026-12-22 (later)** ("go with your leans on
    everything"): the fractional bar is 0.005 of a cell edge on each coordinate.
    **2026-12-22, checked blind:** `NEAR_EDGE_EV` is removed,
    since nothing under `src` used it. `LINE_DISPERSION_TOL` has its census, the judge called it
    weak again (a Cu Kβ line, handover entry of the day). WP-2416 removed it with the refusal
    (2026-12-23).
17. Keep at tier 3 under the rare-feature clause, each naming its one family:
    `GSAS_BANK_COMMENTED`, `RECIPE_BACKGROUND_PEAK_DEGENERATE`,
    `RECIPE_ENGINE_DEFAULT_DECLINED`, `RECIPE_PLAN_STAGED`, `TOPAS_PHASE_TERM_READ`. **Ruled by Yue 2026-11-22:** tier 3 approved for the five, dated 2026-11-22 ("All as recommended").
18. `SITE_TOL`: widen to GSAS-II's reach (2e-4 per coordinate) at tier 2 if the 564-setting
    orbit sweep and the rigid-body tilt case pass at it, else keep it at tier 3 with the
    four-decimal case named. **Settled by Claude 2026-11-22, checked blind:** proposal as written: the measurement decides. Run the orbit sweep and the tilt case; widen to 2e-4 at tier 2 if they pass, else tier 3 naming the case. **Reversed by Yue, 2026-12-13:** "revert Ruling 18. SITE_TOL stays 1e-4." A runner had built it that day (2e-4 at tier 2, both conditions passed). Grounds he accepted: the widening rested on one synthetic hematite-shaped fixture sitting exactly on the new 2e-4 boundary, and its miss is larger than four-decimal rounding explains; no real site on disk (0 of 550) falls between 1e-4 and 2e-4; practice's fractional reaches are pymatgen 1e-4, GSAS-II 2e-4 and TOPAS exact equality; 1e-4 already covers a coordinate rounded to four decimals; the stated-multiplicity snap reads the hematite fixture correctly either way. The practice table is `docs/practice.md` § How close a site must be to count as on a special position. `SITE_TOL`, `CHILD_SITE_TOL` and `bodies._SNAP_REACH` keep their main values and tiers. **Tier settled by Claude 2026-12-22, checked blind:** tier 2 for the three at the ruled value, which lies between TOPAS's and GSAS-II's defaults. Main's `SITE_TOL` row was unaudited, so there was no tier to keep.
19. `HEAD_BYTES` and `gsas._GSAS_TIME_MAP_SCAN_BYTES`: one 64 kB sniff window, dropping the
    two escalations it makes redundant. The 2026-11-17 probe found no change in which reader
    claims any of the 210 files in `tests/data`. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: the 2026-11-17 probe. **Built 2026-12-12**: `HEAD_BYTES` = 65 536; `_GSAS_TIME_MAP_SCAN_BYTES` and `registry.INP_SNIFF_BYTES` (the `.inp` preamble budget, the second escalation) are gone. Re-probed: the pattern and project reader claiming each of the 230 files under `tests/data` is unchanged. Cost: dispatch on a file reaching the `xy` catch-all went from 1.0 to 8.5 ms (`qarr/corundum.prn`), and 0.36 to 0.98 ms on a GSAS file (`.venv [dev]`, darwin/arm64). `HEAD_BYTES` stays unaudited: the ruling set its value, not its tier. **2026-12-22, checked blind:** the opening alone decides three tests that read every line or byte of the window (the NUL test's 4 kB, a `.EXP`'s first 50 cards, a `.pks`'s first 200 rows), since the wider window refused files main reads.
20. The phase-scale start of 1e-3 (`GSAS2_GPX_SCALE_NOT_COMPARABLE`,
    `GSAS_EXP_SCALE_NOT_COMPARABLE`): a start-invariance test from 1e-3 and from a
    data-seeded scale. If both answers agree, the start is answer-invariant. If not, it
    stays at tier 3 with the case named. **Settled by Claude 2026-11-22, checked blind:** proposal as written: the measurement decides. **Measured 2026-12-12: answer-invariant.** FAP (GSAS's LabData tutorial through `to_structure`), from 1e-6, 1e-3, `seed_phase_scales`' 1.5e-3 and 1.0, under the GSAS protocol plan and the default plan: every answer agrees with the 1e-3 one to 4e-8 esd, and Rwp to six figures (`.venv [dev]`, darwin/arm64). Both codes now tier `invariant`; `tests/test_acceptance_fap.py::test_the_readers_scale_start_is_answer_invariant` pins it (slow). One family, one phase: a multi-phase file is the case not measured.
21. `RECIPE_BACKGROUND_RESEEDED`: compare GSAS-II 5.8.4's Chebyshev basis with rietx's. If
    they are equal, carry the coefficients (tier 1). If not, refuse a held background
    rather than zero it. **Settled by Claude 2026-11-22, checked blind:** proposal as written, with one addition: compare the bases first. If equal, carry (tier 1). If not, the refuse-or-reseed choice comes back to the maintainer before it is built, since a reader's refuse-versus-repair form is his (reversal of 2026-11-21). **Compared and built 2026-12-12**: equal. PowderLine writes GSAS-II's `chebyschev-1` (both `dummy.lst` files), T_n over x mapped from the first to the last fitted channel, which is `chebyshev_design_matrix`'s basis. The one difference is the range: GSAS-II keeps `x[searchsorted(x, lo) : searchsorted(x, hi) + 1]`, one channel past 15°, so the same coefficients differ by 0.033 counts on a 61-71 count background (5e-4 relative). An affine change of domain leaves a Chebyshev series the same polynomial, so `_carry_chebyshev` restates the coefficients exactly (`Chebyshev.convert`), and the carried curve matches GSAS-II's own `y_bkg` column to 0.0056 counts, the printed coefficients' rounding. `RECIPE_BACKGROUND_RESEEDED` now fires only for a recipe stating a count and no coefficients, tier 1. Settled by Claude that this is "equal": the basis is identical and the range difference is removed exactly, so no refuse-or-reseed choice arises. **The held shape, settled by Claude 2026-12-22** on a blind check's pick: a recipe stating a count, no coefficients and no refinement stays readable and warns `RECIPE_BACKGROUND_HELD_AT_ZERO` that the scale and Biso absorb any real background. Grounds: main reads such a file, zero is right for a background-subtracted pattern, and a level is Claude's to settle. The alternative was a refusal, which is Yue's to give for a file main reads.
22. `GSAS_PRM_GEOMETRY_ASSUMED`: adopt GSAS-II's rule (one wavelength is Debye-Scherrer, a
    doublet is Bragg-Brentano) at tier 2, keeping the warning. **Settled by Claude 2026-11-22, checked blind:** proposal as written. Grounds: GSAS-II's own rule (tier 2). **Built 2026-12-12**: GSAS-II 5.8.4 applies it to a `.prm` at `GSASIIfiles.py:252-261`; a doublet takes `BRAGG_BRENTANO_RADIUS_MM`, since the geometry needs a radius and the file states none. **Superseded by Yue, 2026-12-22** (§ Inherited): the geometry reads as `unstated` whatever the wavelength count, for a `.prm` and for a `.instprm` with no `Diff-type`. Built the same day: both readers' `…_GEOMETRY_ASSUMED` codes are gone, since the fit's `GEOMETRY_UNSTATED` says it and names the fix. The question of a 217.5 or a 200.0 mm radius is gone with the rule.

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

**Ruled by Mike, 2026-12-26** (#1059): the Scale × f² match of a `.pcr`'s magnetic phase takes the nuclear occupancy
check's rule, so it warns past the printed digits and refuses from 0.5 %. `_OCCUPANCY_RTOL` is gone.

**Mike's** (#1075): the nine other magnetic tier-3 candidates in `tiers.md`,
`_OCCUPANCY_RTOL`'s Scale × f² use, `_MAGNETIC_MATCH_ATOL`, the two-level
`CIF_MAGNETIC_SYMMFORM` and `GSAS2_GPX_PHASE_MAGNETIC`, and the judge's three magnetic
reading defaults.

## Handover log

### 2026-12-30 — a zero weight excludes its point whichever item gives σ (ghostshift runner, branch `trials-1230`)

A trial on COD 4001182 to 4001205 fitted the range below 12° that its authors had left out. GSAS writes `0.0` below its range and
inside an excluded region, and `.` above the range. One `.` drops the column to the Poisson σ, and the zeros went with it. An su on the
intensities did the same. The entry of 2026-12-27 left this open until the zeros were counted.

*Counted (404 deposits with the column).* 107 hold zeros beside nulls. On all 107 every zero stands on a point with no calculated
intensity, and the zeros stand in runs. In 17 files a run lies inside the scan, 13 to 651 points long, where a can, a cryostat or an
impurity diffracts. 62 of the 107 take σ from an su. Two more files hold one zero each beside an su and no null, again with no
calculated intensity (4001328, 4001329).

**Settled by Claude, checked blind.** A zero excludes its point whichever item gives σ, and σ is as before. The dictionary defines the zero
apart from σ, and says to mark an excluded region with it (`cif_pd.dic`, `_pd_proc.ls_weight` and `_pd_proc.info_excluded_regions`).
The other choice was to ask for an empty calculated intensity too, which the clean column never asked. A column with a negative
entry, or with no positive one, marks nothing. This is option (d) of § Inherited, whose call Yue left to Claude on
2026-12-27. It adds to the (f) settled that day. Practice runs the other way: GSAS-II and MAUD read no pdCIF weight, and Fox fits such
a point. A refiner who models the can or the impurity would want the points, and the message says how to put them back.

*Not built.* A column with zeros and a negative weight beside an su says nothing of either. No deposit on disk is like that.

*The checker found one more.* rietx writes a stated σ as an su and an excluded point as weight 0, so its own refinement CIF came back
with the excluded points in the fit. `test_an_excluded_region_beside_a_stated_sigma_reads_back` holds it.

*Two of them fitted both ways*, one recipe, as a record and not as the ground: 4000617 (neutron, 140 points) Rwp 0.084 to 0.039,
published 0.040; 4003259 (318 points) 0.059 to 0.052, published 0.041. Every cell stays within 2 esds.

*Also.* `CIF_ANISO_COLLAPSED` said "read as U_eq" of a site whose file states an isotropic 0 (COD 4004110, 1 of 1 360 CIFs with
tensors). It now says that the 0 was read. Whether U_eq should be read there is Yue's, since a reader would pick between two stated values.

### 2026-12-27 (last) — the possible-peak-list warning is taken out (ghostshift runner)

Settled by Claude through the decision funnel, checked blind.
`PATTERN_MAY_BE_PEAK_LIST` goes, with the even-step test behind it.
Grounds: nothing is built before a case needs it, and no real `.pks` or `.udi` file is known.
A `.pks` or `.udi` that does not read as plain columns is refused as before.
A bare list of eight or more reflections under one of those names opens as a scan, as in 1.14.

### 2026-12-27 (last) — the net column's warning becomes a number on its note (ghostshift runner)

Yue, 2026-12-27, of the list of judgements rietx could drop: "10-13: drop them." Item 13.
`PATTERN_NET_HAS_BACKGROUND` and its bar of 5σ are gone.
The number, the column's smallest y/σ, is the value of `PATTERN_INTENSITY_NET`, and a sentence of its message.
No intensity, σ or fitted number changes.

### 2026-12-27 (later) — the range the authors left out is excluded, and σ stays as it was (ghostshift runner, batch 30)

Yue left the call to Claude's judgement on 2026-12-27. **Settled by Claude, checked blind: option (f)** of the first item under
§ Inherited. It replaces the build of the entry below in two ways.

- *σ.* An empty weight still drops the column to the Poisson σ, and `PATTERN_WEIGHT_UNUSABLE` still says so. That is the
  ruling of 2026-10-26. A zero weight in such a column, or beside an su, excludes nothing, as before.
- *The message* now says how to fit the points again, and quotes `_pd_proc_info_excluded_regions` where the file has it.

*The blind check* picked (f) too. It called leaving the zeros unread a lean: if the zeros of the 107 files stand in
contiguous runs inside the scan, excluding them as well is the next step. That was not counted.

A run is excluded only where the weight and every calculated column are `.`, at an end of the scan, whichever item gave σ.
The entry's fits were run on (a) and were not repeated. The one file where the two σ differ, 2243204, has both numbers there. A project saved before keeps its points, and its note says how to leave them out.

### 2026-12-27 — a range the authors left out is excluded, built ahead of the answer (ghostshift runner, branch `ahead-1227`)

*(Changed the same day: the entry above.)* This is option (a) of the first item under § Inherited.

*Built.* A run of `.` weights at an end of the scan, on points whose calculated intensity is `.` too, becomes an ordinary
excluded region (`pdcif._left_out_ends`). `PATTERN_ZERO_WEIGHT_EXCLUDED` gives the number of points, their share and the 2θ
spans. Any other null still drops the column. The regions live in `PatternData.excluded_regions`, so a project, a series and a
plain pattern keep them, and no stored key is new.

*Two premises of the item were wrong.* 55 of the 97 files take σ from an su, so the reader never looked at their weight column
and said nothing at all. The marks are now read whichever item gave σ. And the choice between the file's weights (a) and Poisson
weights (f) matters in one file: of the 66 readable deposits with 20 or more excluded points and σ from the weights, only 2243204
has σ off √y by more than 1.2 times anywhere in the fitted range. The 47 files counted before are those with an su.

*Fitted both ways.* Six of the 97, chosen before any fit, with one recipe: `mccusker_structural`, 12 background terms, no
restraints. The seventh is the file where the weights differ. "Cell" is the largest difference of a, b and c from the published one.

| COD | Data | Points left out | Rwp all / excluded / authors | Cell, ppm, all / excluded |
|---|---|---|---|---|
| 2300655 | synchrotron, diamond cell | 41 % | 0.049 / 0.0063 / 0.0075 | 83 000 / 5 560 |
| 4002100 | synchrotron | 73 % (77 % with the zeros) | 0.122 / 0.053 / 0.043 | 776 / 233 |
| 2242861 | laboratory Mo | 24 % | 0.0350 / 0.0347 / 0.0214 | 1 290 / 503 |
| 4001054 | neutron | 40 % (44 % with the zeros) | 0.067 / 0.047 / 0.065 | 1 448 / 1 367 |
| 4000747 | laboratory Cu | 17 % | 0.0206 / 0.0201 / 0.0143 | 1 236 / 1 108 |
| 4003332 | synchrotron | 58 % | 0.049 / 0.034 / 0.047 | 109 / 121 |
| 2243204 | synchrotron | 65 % | 0.121 / 0.108 / 0.101 | 36 / 70 (Poisson σ: 37, Rwp 0.113) |

The two Rwp columns cover different points, so the cell is the comparison. It moves nearer the authors' by a factor of 2.6 to 15 in
2300655, 2242861 and 4002100, and is no better or worse than the esd in the other four (109 and 121 ppm in 4003332 are 1 and 2 esd).
The large gain is where the scan runs past the edge of the detector, in a diamond cell. Without restraints the atoms do not land on the published places: the worst is
1.8 Å off in 2242861, 3.5 Å in 2300655 and 5.0 Å in 4003332, and in the last two the exclusion made it worse (0.7 and 1.4 Å).
NiSi (2300558) does not converge to a good cell with this recipe; § Inherited has the earlier fits.

*Settled by Claude, checked by a second agent* (which could see the code): the marks are read whichever item gave σ; `.` marks a
point and `?` does not, by CIF's own definitions; the existing code carries it; a project saved before keeps its points and its σ,
and the note gives the call that leaves the points out. The check found that note wrong where the user had already excluded a wider
region, and it is fixed.

*Seen on the way, not fixed.* A report on a fit with many reflections can outlast the fit by far. `summary()` on 4002100 with every
point (49 499 points to 150°) had not finished after 14 minutes and held 7.9 GB, against 337 s for the fit. The time goes in
`report/texture.py` (`_Heights`, a dense solve over the reflections, and the search for r).

### 2026-12-26 (later) — a code of its own for missing points, and two rulings on readers

*Built.* `base.report_missing_points` reports `PATTERN_FEWER_POINTS_THAN_DECLARED`. It shared `PATTERN_ROWS_DROPPED`, whose rows
rietx leaves out, where these are points the file never held. Yue, on the new names: "looks reasonable but double check for agent ambiguity first". He was shown `PATTERN_POINTS_MISSING`.
Three fresh agents read the names alone, and Claude chose the longer one from what they misread. The code names a column in
`where`, so a series counts it under that path (`sequential.PLACED_IN_ITS_PATTERN`'s rule). `PATTERN_COUNT_TIME_APPLIED` is now
`PATTERN_COUNTS_DIVIDED_BY_TIME`.

*Ruled by Yue the same day.* "yes" to "May rietx refuse a file that it would misread?": (a) a text file or a `.chi` whose heading states Q,
d, radians or a distance, and (b) a `.rxt` document that gives one setting twice. Main reads both today, so the refusal was his to give.
"yes" to "May rietx divide raw counts by a counting time that varies along the scan?", and to the same for a CIF's beam
monitor (WP-2418).

### 2026-12-26 (ghostshift runner) — five reader faults and two wordings of the fifth hunt

Branch `hunt5-fixes-1225` on stack 20, no PR. Each item has a test that failed before.
*Done:*
- **A column heading that states Q, radians, d or a distance is refused by name.** pyFAI's text export is in
  Q unless told otherwise, and `.xy` read it as 2θ in silence. `base.axis_label` now serves `.xy` and `.chi`.
  An unknown heading warns (`PATTERN_X_AXIS_ASSUMED`).
- **A file holding fewer points than it declares says so.** `base.report_missing_points` serves GSAS, `.uxd`,
  `.chi` and pdCIF under `PATTERN_ROWS_DROPPED`. `.udf`, `.ras` and FullProf keep their refusal, since there the
  count fixes the axis. A cut `.chi` in Q had reached the two-column reader and read as 2θ.
- **A constant-step powder CIF reads**, `_pd_meas_` and `_pd_proc_`. The point count must fit the stated range.
  The dotted DDLm names (`_pd_meas.2theta_scan`) are still not read.
- **A CIF with no type symbols has its species read off the labels** (`cif._label_species`). The charge is taken
  only where the label writes digits and then a sign.
- **Two printed numbers.** Two species on one site were the arms of a 0.0° angle. A ratio under its bar was
  printed as the bar itself.

*Settled by Claude*, checked blind: refuse a stated non-2θ axis (the rule in `src/rietx/io/CLAUDE.md`), read a
file whose count alone is short, and the two rules above for the count and the charge.
*Waits on Yue:* the refusals of files that main reads today, and whether missing points get a code of their own.
The audit reviewer holds that the approval of 2026-11-22 on that code does not cover the missing points.
*Not done:* converting Q to 2θ with a wavelength, which no reader offers. A constant-step CIF whose range is not a
whole number of steps runs to the stated maximum without a note, by up to half a step at the end. COD 1550439 moves
by 0.0019°. A note needs a code of its own.

### 2026-12-24 (while batching, ghostshift runner) — a space-group warning is a warning for every purpose

The audit row for `SPACE_GROUP_SETTING_ASSUMED` turned the warning into `info` for seven of the
eight purposes a caller can name (`summary("qpa")` and the rest). The row itself says to act before
quoting a weight fraction. `schemas.results.level_under` reads a purpose's parameter patterns once a
code is audited, and a space group is a field that no pattern names. Such a path is now read as its
phase, and a species as its site. `CIF_PARENT_CONTRADICTED` and
`FULLPROF_RHOMBOHEDRAL_AXES_ASSUMED` had the same fault on main. Found by `test_suite_alarms.py` on
corundum: every warning still fired, but the count per purpose fell by one. The pin is unchanged.

**Yue approved the two open limits on the same day** (relayed by the shift lead; the word was "Approve"): 0.001 in
fractional coordinates for moving an atom onto the multiplicity its row states, and 0.0002 Å² in U for two copies of
one atom. Both rows are tier 3 with his date, and `UNAUDITED_BASELINE` is two shorter.

- **2026-12-24 (3rd session)** — Numbers inside dicts, lists and arrays are now in the audit's walk. A ghostshift
  runner, branch `constants-1224`, no PR.
  `_audit.constants()` takes every module-level value that holds a number at any depth. A container that chooses
  nothing is listed in `_audit.TABLES` under its reason, and `test_a_table_of_numbers_is_found_or_declared` holds that
  list to the tree. A new container must land in a row or in the list. The change is about 25 lines beside the list.
  The list has 113 names. Most are published tables, group theory or index maps, and 11 are built from numbers that have rows.
  Five numbers were choices with no row. `_NS_PER_ELEMENT` moves no answer. `RIDING_LENGTHS` is SHELXL's and
  International Tables'. `_DEBYE_NODES` and `_R_GRID_N` are tier 1 on new tests. `_R_GRID_LIMIT` is tier 3: a March r
  past 0.25-4 is reported as texture with no number, and corundum planted at 0.2 shows it.
  Seven more are choices in indexing, magnetic structures and distortion modes. They stand in
  `TABLES`' last group, which a test only lets shrink, for Mike to place: `_ASSUMED_ION_SLJ`, `_G_REQUIRED_Z`,
  `_TRIGONAL_POINTS`, `svd.CONTROL`, `order_parameter._SIMPLE`, `subgroups._GENERIC_METRIC` and `_PROBE_POINTS`.
  A default run reads the first four today.
  `PARAMETER_FAMILY_ORDER` is a choice too, tiered inside the `Refinement.fit:plan` row.
  No default or warning threshold came out of this.
  *The second reading (2026-12-25, on the stack).* The generality judge opened all 113 names, where the first reading took
  about half. It moved six out of the last group: four were not choices of their own, and `extinction._FORMS2` and
  `refine._FLAT_AXIS_TEST_DIRECTIONS` have rows on tests that existed. `extinction._AXES` and `_ZONES` were exempt and now have rows.
  It also found a defect. `solve.cluster` looked for the nearest image in one shell of cells, and in a long oblique cell
  missed it (11 % of pairs at 25 × 5 × 5 Å, β 130°, by up to 1.3 Å). It now searches as far as the first distance reaches.
  `_audit.AWAITING_APPROVAL` is new: a tier-3 row nobody has approved stands there, without a date.

- **2026-12-24 (2nd session)** — The last reader limits that had no source now have one, or a brief.
  Branch `wp2006-last-reader-limits`, with no PR of its own: it joins a batch.
  *What a user sees change*, each in the release note `wp2006-reader-limits.changed.md`:
  - A `.pks` or `.udi` file that opens as a scan warns `PATTERN_MAY_BE_PEAK_LIST` where its steps are
    uneven, inside a zip too. The bound is the printing's own error, so no number is chosen.
  - `CIF_SITE_MULTIPLICITY_DISAGREES` is silent on a column that holds the order of the site
    symmetry, as SHELXL-97 wrote it.
  - Two copies of a site at occupancies 1.00 and 0.99 read as one. They were refused on the last bits
    of the difference.
  - `split_site_tests` counts one rounding per image, so six images at 0.17 are one atom.
  *Rows*: `_USER_B_ATOL_FM` and `OCCUPANCY_TOLERANCE` to tier 1; `peaklist._MIN_ROWS` to tier 3,
  `checked`; `SPACE_GROUP_SETTING_ASSUMED` to tier 3 on Yue's rulings of 2026-11-21 and 2026-12-20.
  `UNAUDITED_BASELINE` goes from 183 to 179, `RESPONSE_BASELINE` from 132 to 131.
  *Measured* on 1 789 files drawn at random from the Crystallography Open Database (seed 2006;
  development data from today):
  - 578 state a multiplicity, and no site needed a move between 2e-4 and 0.05.
  - The multiplicity warning fired on 361 files and now fires on 21. In 340 every stated number times the
    computed multiplicity is the general one, and a general site states 1. In 13 more only special
    sites are stated, so the numbers could be either and the warning stays (since 2026-12-26 it goes
    where the file names SHELXL, WP-1933). Eight disagree otherwise.
  - 98 same-species pairs share a position: 97 sum to at most 1, one to 2.0, none in between.
  - 6 006 random special positions over the 564 tabulated settings, printed to three decimals: the
    worst is moved by exactly 1.000e-3.
  - No other code changed on any file, and every file still reads.
  *Not measured*: no `.pks` or `.udi` sample could be found, and this machine has no local data root.
  *Checked blind* (`decision-check`, seven calls): it agreed on every value. It found the occupancy float
  noise, the k-fold rounding in `split_site`, and a wrong derivation of the snap's 1e-3. It
  also put the order test before the snap and kept Wyckoff numbers out of it.
  *Judged* (`generality-review`, eight items):
  - `_USER_B_ATOL_FM`, `OCCUPANCY_TOLERANCE`, `PATTERN_MAY_BE_PEAK_LIST` with its suggestion,
    `CIF_SITE_MULTIPLICITY_DISAGREES` and `SPACE_GROUP_SETTING_ASSUMED` hold.
  - `_MIN_ROWS` was weak on one point: a member of a zip opened in silence. It said it would hold once
    that was closed with a test, which `test_reader_zip.py` now does. It was not asked again.
  - `CIF_STATED_MULTIPLICITY_SNAP_TOL` was weak at tier 1, where the blind check called it arithmetic.
    The judge is right for files printed finer than three decimals, so the row is unaudited again.
  - `DUPLICATE_U_TOLERANCE` is tier 3 and Yue's.
  Its wording points are taken in the rows.
  *Caught by the census, not by a test*: a first build of the occupancy fix took the size of the sum's
  distance from 1, so two half-empty sites read as a double listing and ten files were refused. The
  sum is signed now, and a pair at 0.30 + 0.45 is a test case.
  *Settled by Claude* (checked blind), most important first:
  (1) An uneven `.pks` opens with a warning. Refusing it would need no count, and `total_scattering` is
  a precedent, but it closes files and saved projects that open today, which is Yue's.
  (2) The multiplicity warning goes silent only where a general site states 1. Alternative: silence on
  all 353 files.
  (3) `SPACE_GROUP_SETTING_ASSUMED` takes Yue's date now. Whether a reader's default with a dissenting
  program is tier 2 or 3 in general stays his open question. Alternative: wait for it.
  (4) The k-fold rounding in `split_site` is fixed here, as the sibling of the reader's bar.
  *Tests* (win32, Python 3.12, `[dev]`, other runners on the machine): the touched and tree-wide fast
  files, 4 478 passed, 2 skipped, 3 xfailed. The delta lints ran against the branch point
  `c297c443c`. No fast or full suite was run whole. No file under `tests/data` reads differently.
  *What the WP's close still needs*: Mike's fifteen numbers in `io/` and
  `crystallography/`, which stay unaudited on his word; the general tier question above; and a full
  suite.

- **2026-12-24** — A CIF that carries its reflection list now opens in under a second.
  It took 6 s at 8 000 reflections, and four times as long for twice the list. No file is read
  differently. Branch `wp2006-cif-text-speed`, merged 2026-12-24 in PR #2612.
  *Done*: the five patterns take `magcif._INDENT`, `^[^\S\n]*`, which stays on its line. Two
  siblings of the same shape changed with them: `zip_collection._PDCIF_TAG` and
  `instrument_profile._TOF_TYPE_LINE`. The sweep below found one more that a real file can meet:
  `topas._BKG_SLOT` had two `\s*` side by side, so a `.inp` with 8 000 commented lines after its
  `bkg` list took 3.9 s. It takes 0.18 s. `refuse_draft_tags` blanks the text fields once and not once per tag.
  *Measured* (win32, Python 3.12, `[dev]`, other runners on the machine), seconds for one
  `structure_from_cif`, with SHELXL-style reflections appended to `cod_1000055.cif` and to the
  Cr2WO6 magCIF of `test_magcif`:

  | reflections | nuclear, before | after | magnetic, before | after |
  |---|---|---|---|---|
  | 0 | 0.008 | 0.008 | 0.07 | 0.04 |
  | 1 000 | 0.10 | 0.010 | 0.19 | 0.04 |
  | 2 000 | 0.41 | 0.012 | 0.38 | 0.05 |
  | 4 000 | 1.7 | 0.035 | 2.6 | 0.06 |
  | 8 000 | 6.1 | 0.05 | 9.2 | 0.08 |
  | 32 000 | not run | 0.15 | not run | 0.16 |
  | 168 000 | not run | 0.56 | not run | 0.80 |

  *Tests*: `tests/test_reader_text_speed.py`. Both indents find the same tags at the same places in
  every CIF, dictionary and `.instprm` in the tree, in `test_magcif`'s magCIFs, and after every run
  of up to three whitespace characters out of eleven kinds. The speed test reads 1 000 and 16 000
  reflections (or commented lines, for TOPAS) and holds the ratio under 64. Linear work gives 16 at most and quadratic work 256.
  With `^\s*` put back the two CIF ratios were 200 and 137, and it failed. A third test refuses the next multi-line
  pattern in `src` that opens with `^\s*`.
  *Swept, and left*: 387 of the 388 `re` calls in `src` were run on repeated text of 250 to 8 000
  characters. The 388th is built from a staged file's name. Nobody's file is known to hit what is left:
  - `magcif._KVEC_BLOCK`, `_DRAFT_KVEC_BLOCK` and `_K_ROWS_END` cross lines too. They are slow only
    where thousands of blank or comment lines stand between a k tag and its value, or after the
    file's last k with no tag following: 4.5 s and 2 s at 8 000 lines. Comment lines put at 40 other
    places in the same magCIF read in linear time. `\n\s*+` would close them.
  - TOPAS input: `_MACRO_DEF`, `_FOR_HEAD`, `_ANY_CALL`, `_ADP_WINDOW` and the three `_TAIL_*` need
    a run of blank text (a blanked comment) between a keyword or an `@` and what should follow it,
    with the wrong thing after the run. Commented lines put at up to 25 places in each of four
    `.inp` files read in linear time at every one. `_MACRO_DEF` is cubic, 2.7 s for a bare `macro` before 1 200 blank lines.
  - `xrdml._COMMENT` needs thousands of `<!--` never closed.
  - The rest see one token, one label or one line: `magcif._SU` and `_K_VALUE`, `pdcif._SU`,
    `xy._COMMA_IN_NUMBER`, `peaklist`'s row, `fullprof._FILES`, `fullprof_ins8`'s key list,
    `base._TEMP_K_RE`, the superspace symbols, the species and volume patterns, and one name search
    in `gui/session.py`. The `.rxt` parser uses no regular expression.
  *For whoever lands PR #2474*: it conflicts with the batch in `cif.py`, at the "no atom sites
  found" refusal, with or without this change. These lines merge clean, and #2474 adds no pattern
  of this shape.
- **2026-12-23 (3rd session)** — `MODE_ATOL`'s gap depends on the machine, and its audit row now says so.
  The slow test of PR #2554 failed on one GitHub runner (run 51400876094: 3.1e-12 against its bar of
  1e-12) and passed on the same base in run 51370918250.
  *Cause*: an irrep of dimension over 1 has a gauge the linear-algebra library picks, and the gauge
  sets how long each kept projector column is. `basis_vectors` divides by that length, so the
  orthonormality residual is round-off over it. In planted gauges it is 6e-15 to 5e-10 for a column
  of 4e-2 to 4e-7, and the product of the two stays under 2e-15. The runner's own column was not seen.
  Main's run 51412945224 gave the same 3.1e-12, so that runner gives it every time.
  *Done*: the test holds that product to 1e-12, and a second test plants the short column. The bar
  for irreps of dimension 1 is unchanged. No value and no tier moved.
  *Measured* (win32, Python 3.12, `[dev]`): the sweep over 23 groups in eight random gauges has a
  product of at most 6.7e-15; in WSL Ubuntu, over OpenBLAS's Haswell, Zen,
  Sandybridge and Prescott kernels, at most 1.1e-14 with a shortest column of 0.0078; `ISOTROPY_ATOL`'s algebraic uses stay under 5e-15 in all of them.
  *For Mike*: a gauge whose kept column is near 1e-7 or shorter makes `basis_vectors` refuse a correct
  irrep ("this is a bug, not a tolerance"): planted at 4e-8, four of five did. No library has been
  seen to pick one. Orthogonalising a second time, or taking the longest column left, would remove
  the dependence with the cut as it is. Whether tier 1 stands until then is his too.
- **2026-12-23 (2nd session)** — PR #2554. Seven of the small
  numbers in the magnetic and symmetry-mode code now each have a test that shows what the number
  separates, and by how much. Six more were expected to be as safe, and the measurement says
  otherwise. Each of those six can change what a user is told, in a case that is rare but real,
  so they stay on the list of numbers with no tier. Mike ruled on all of them the same day.
  *Done*: `tests/test_representation_tolerances.py`, with `tests/tolerance_recorder.py`: an object
  that stands in for a constant and keeps every value it is compared with. Closed at tier 1:
  `_CLOSURE_LIMIT`, `_RANK_TOL`, `K_FLOAT_TOL`, `MODE_ATOL`, `POSITION_ATOL`.
  Closed as answer-invariant: `DUAL_AFTER_RESTART`, `_SEEDS`. No value changed. `UNAUDITED_BASELINE`
  loses seven names. The docstring of `compatible_cell` said the scale decides nothing about
  intensities, and it now says what it decides.
  *Measured* (win32, Python 3.12, `[dev]`), for the six that stay, each pinned by a test:
  - `order_parameter.ISOTROPY_ATOL`: the leak a certificate reads as proof is 1.9e-6 and 7.9e-6 at
    (d, d, d) of `P m -3 m` for d = 0.007 and 0.01. With the cut at 1e-5, eighteen pairs read
    "unresolved" and not "proved-not". No class moves. Mike found it, and it reproduces here.
  - `isotropy.INTENSITY_RTOL`: 3e-4 off the origin of `P m -3 m`, two S8 families are one powder
    class at 1e-9 and two at 1e-8. The fit's dark-shell floor is absolute. 1e-4 off the origin
    they are two at 1e-13 as well, so a smaller number does not repair it.
  - `isotropy._SPAN_GAP`: nine pairs near a special position of `P 4/m m m` read
    "unresolved" as shipped, and "proved-not" with either edge moved by ten. No class moves.
  - `isotropy.DEFAULT_CELL_SCALE`: with no `cell=`, hematite's Fe site has S1(a) and S4(a) in one
    powder class. On hematite's own cell they are two.
  - `isotropy.TRANSFER_FLOAT_STACK`: a printed label on a continuous scale. The record already
    carries the margin, so dropping the label is the rule's own answer.
  - `scattering.METRIC_TOL`: a wrong monoclinic setting passes unsaid at γ = 90.03° and is refused
    at 90.1°.
  `distortion._PROBE_AMPLITUDE` and `_PROBE_SYMPREC` also stay. Their tests exist, and the window
  narrows as the child grows: 2e-3 Å reads the wrong group on a 40-atom child, against 1e-3 shipped.
  *Judged* (`generality-review`, two passes, before Mike's answer): all eight rows hold, `ISOTROPY_ATOL`
  among them, which Mike's cubic site refutes. The first pass called
  `INTENSITY_RTOL`, `_SPAN_GAP` and `ISOTROPY_ATOL` weak. The first two went back to `unaudited`, and
  the third gained tests at its `isotropy` seat. The second pass agrees that the seven stay. Its
  wording points are taken, and the hematite check was rerun at hematite's own z with the same answer.
  *Reviewed* (`/code-review medium`): no important findings.
  *Ruled by Mike*, 2026-12-23, [on #1075](https://github.com/yue-here/rietx/issues/1075#issuecomment-7984006339):
  the seven tiers stand, with a correction to the evidence of four, all made. `ISOTROPY_ATOL` stays
  `unaudited` beside the seven others. A constant of its own in `isotropy._certify` would let its
  algebraic uses take tier 1. The largest closure Mike met, 384, is also what this machine gives.
  *Replayed* on `main` at `95fc17323`, from a branch cut on a commit that never landed.
  *Tests* (win32, Python 3.12, `[dev]`): the new file with its slow arms and the audit-table tests
  give 69 passed. `tests.reader_output` exits 0.
  A local merge of this branch, PR #2535 and PR #2553 gave 20403 passed, 625 skipped and 31 xfailed on the fast suite (win32, Python 3.12, `[dev]`).
  Next, when Mike wants it: a scale-free floor in `_fit_residual` for `INTENSITY_RTOL`, which changes
  printed classes, and a separate constant in `_certify`.

- **2026-12-23** — A file too large for the window's upload limit (64 MB) is still refused, and the
  refusal now says how to open it: create the project by the file's path from Python, then open it.
  Two of the three refusal thresholds that waited on Yue no longer do.
  *Judged* (`generality-review`, a second reading, on new evidence): `gui.imports.MAX_UPLOAD_BYTES`
  and `dif._MIN_ROWS` hold at tier 3, approved by the judge (`checked`). The count of three in a
  `.dif` is the whole reflection table of Fe, V, W or Ni under Cr Kα. `peaklist._MIN_ROWS` is weak:
  a bare list of 8 or more rows named `.pks` opens as a scan and nothing says so, which Rule 1 asks
  to be surfaced. It stays `unaudited`, its value unchanged.
  *For Yue*: whether a refusal's threshold needs his date in general is still not ruled (§ Rulings
  16). The judge read CONTRIBUTING.md, which names warnings and automatic actions, as not asking for
  it on these two.
  *Merged*: PR #2524 now carries the pull requests queued ahead of it. In `dispersion.py`
  `OUT_OF_BAND_ESCAPE` (#1596) stays and `NEAR_EDGE_EV` stays removed.
  Next: a message when a `.pks` or `.udi` opens as a scan, then `LINE_DISPERSION_TOL` (PR #2535).

- **2026-12-22 (4th session)** — PR #2524, by a second ghostshift runner (shift c4aacd). Fifteen small
  numbers in the file readers, the GUI and the crystallography code now each have a test that
  says what the number protects, and the audit table says why it is the value it is. Two more
  numbers turned out to protect nothing and are gone. A project whose instrument has no stated
  geometry now exports to GSAS-II, with the gap named, where it was refused. The work found two
  faults. The TOPAS export wrote a specimen displacement for a capillary, against a goniometer
  radius nobody had given, so TOPAS would have moved peaks rietx does not. That is fixed. The
  other waits on Yue: a declared Cu Kβ line stops a fit for 67 of the 96 elements, most of them for a
  small error, because rietx uses one structure factor for all of a tube's lines.
  *Done*: (1) tests and tiers for `gui.imports.PREVIEW_POINTS`, `gui.symmetry.LETTER_CACHE`,
  `ORBIT_COLLISION_TOL`, `POSITION_TOL`, `io.formats.base.INTEGRAL_TOL`, `HEAD_BYTES`,
  `fullprof._DISPERSION_ATOL_E`, `_RHOMBOHEDRAL_*` (two), `topas_input.CALC_POINTS_PER_FWHM`,
  `DEFAULT_RADIUS_MM`, `spherical_harmonics._TOL`, `symmetry._SNAP_MESSAGE_SITES`, and
  `SITE_TOL` with `CHILD_SITE_TOL` (`bodies._SNAP_REACH` follows to tier 2). (2) Removed:
  `fullprof._CELL_TIE_MULTIPLIER_TOL`, since equal codewords decode to equal floats, and
  `dispersion.NEAR_EDGE_EV`. (3) `write_gsas2_instprm(strict=False)`, which the GUI's export
  and its echoed call pass. (4) `write_topas_inp` refuses `sample_displacement` off
  Bragg-Brentano, as it does the transparency. (5) The line refusal of `dispersion.resolve`
  names an edge only where one lies between the lines. (6) `theory/intensities.md` said rietx
  refuses within 50 eV of an edge; it refuses only inside the table interval that holds one.
  *Left at `unaudited`, each with its test and evidence in the row*: `dif._MIN_ROWS`,
  `peaklist._MIN_ROWS`, `gui.imports.MAX_UPLOAD_BYTES` and `LINE_DISPERSION_TOL`, for Yue
  (below). `fullprof._USER_B_ATOL_FM` needs a FullProf 8.20 run, and this machine has none.
  *Seen to fail*: each new test was run with its constant moved to both sides of its claim
  (`INTEGRAL_TOL` 1e-4 and 5e-2, `dif._MIN_ROWS` 2 and 4, `MAX_UPLOAD_BYTES` 32 MB,
  `ORBIT_COLLISION_TOL` 4e-4 and 3e-3, `POSITION_TOL` 1e-7 and 1e-5, `_DISPERSION_ATOL_E` 0.004
  and 0.03, the R-axis pair 4e-4 and 3e-3, 4e-3 and 3e-2, `CALC_POINTS_PER_FWHM` 8 and 1,
  `spherical_harmonics._TOL` 1e-15 and 0.1, `_SNAP_MESSAGE_SITES` 3 and 5, `LINE_DISPERSION_TOL`
  0.005 and 0.02), and `PREVIEW_POINTS`' peak test with plain thinning in place of the bucket
  extremes. `LETTER_CACHE`, `DEFAULT_RADIUS_MM` and `HEAD_BYTES` hold at every value their
  tests try, which is their claim; the `HEAD_BYTES` test also sees a 1 kB window fail.
  *Measured* (`.venv [dev]`, win32, Python 3.12): the fast selection gives 19637 passed,
  624 skipped, 31 xfailed, 0 failed, in 15 min beside other sessions. `main` was not run for a
  baseline. The 24 added fast tests cost 8.4 s, and the slowest is 2.1 s. One added test is
  slow (`test_the_sniff_window_decides_no_committed_file`, about 10 s) and passed alone. The
  full suite was not run here, since no fitted number should move.
  Line sharing over Z = 3-98 at six anodes: what passes moves a lone atom's Kα1 + Kα2 intensity
  by at most 2.4 %. For Cu Kβ (1.39222 Å) beside Kα1, 67 elements are refused and 2 more fall in
  an edge interval. Six of the 67 have an edge between the lines. The change in |f|² is 0.4 % for
  Ca, 1.5 % for Cd and U, and 36 % for Ni.
  *Settled by Claude 2026-12-22*, checked blind (`decision-check`):
  1. `SITE_TOL` at tier 2: 1e-4 lies between TOPAS's 1e-15 and GSAS-II's 2e-4, and a value
     between two programs' is inside the range (`generality.md`). Yue ruled the value and not
     the tier, so the tier is shown to him. Alternative: leave it for him.
  2. `near_edge`'s window has no default. Nothing under `src` calls it. Alternatives: keep the
     constant and correct the manual, or delete the function.
  3. A displacement off Bragg-Brentano is refused by the TOPAS writer. Alternative: write
     nothing and say nothing.
  4. `peaklist._MIN_ROWS` keeps 8. Alternatives: drop the count, which opens a five-row peak
     list as a scan, or 100.
  *Generality* (`generality-review`, on the tree before the fixes): 19 hold, five weak. Fixed as
  it asked: `INTEGRAL_TOL` (the 20 s limit of a four-decimal rate, a whole-number factor),
  `_DISPERSION_ATOL_E` (its bound held to 0.6 Å⁻¹ alone). Left for Yue as it asked:
  `LINE_DISPERSION_TOL`, whose Kβ case it found; `dif._MIN_ROWS`, assumed and not derived;
  `MAX_UPLOAD_BYTES`, a memory cap that tier 1's clause on a report's cap does not cover. It also
  corrected wording in `ORBIT_COLLISION_TOL`, `POSITION_TOL` and `HEAD_BYTES`.
  *Review* (`/code-review high --fix`): one finding, taken. The GUI's echoed Python call for the
  GSAS-II export lacked `strict=False`, so it failed on the projects this newly exports. The
  dist is not rebuilt (`gui/CLAUDE.md`). vitest 1255 passed, svelte-check clean.
  *Gotchas*: a 4-byte count rate above about 2e4 counts has its σ withheld, since `INTEGRAL_TOL`
  is absolute. It is said aloud. A relative term for 4-byte storage would keep that σ.
  Next: (1) Yue's four: tier 3 with his date for `MAX_UPLOAD_BYTES`, `dif._MIN_ROWS` and
  `peaklist._MIN_ROWS`, and what to do about `LINE_DISPERSION_TOL`. For the last the
  recommendation is one |F|² per line, which `dispersion.py` calls cheap: it removes the
  constant and the refusal together. (2) `_USER_B_ATOL_FM` on a machine with FullProf.
  (3) PRs #2502 and #2519 edit this file and the table; whichever lands second merges.

- **2026-12-22 (3rd session)** — A CIF that lists one atom twice, the second time with
  rounded coordinates, is now read as one atom in a cell of any size. Before, both copies were
  kept in a large cell and the atom scattered twice.

  *Done*: Yue's 0.005 (§ Rulings 16) on every fractional axis, both users together. The
  comparison rounds to 1e-9, so 0.335 against 0.33 is on the bar and inside it. The message
  says "of a cell edge, on every axis" where it said Å. `_cartesian_gap` had no other caller
  and is gone.

  *Settled by Claude*: the constant is renamed `DUPLICATE_COORD_TOL`, after `TWIN_COORD_TOL`
  and `DUPLICATE_U_TOLERANCE`, because a fraction is not a distance. The alternative was to
  keep the name with a new unit. No code outside the reader imported it.

  *Found while building*: the moment test took the first magnetic operation that brought the
  site within the bar. A site just off a mirror has two within 0.005, whose image moments
  differ in sign, so an exact copy could be refused, or a contradicting one dropped. It takes
  the closest now. `test_a_copys_moment_is_judged_under_the_closest_operation` fails both ways
  on the old rule.

  *Next*: the slow read of a CIF with embedded reflections, the open task.

- **2026-12-22 (later)** — A reflection list too large to build is still refused, and the
  refusal now says how to get past it: a larger d_min or a smaller cell. The three limits
  Yue approved carry the date. A duplicate atom typed to two decimals is still kept twice in a
  large cell. Measured on every CIF stored on this machine, a wider bar would catch it and
  touch no other atom. The measurement also found that a CIF with its reflections embedded can
  take minutes to hours to read, which is not fixed here.

  *Done*: `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG` and `MAX_HKL_GRID_POINTS` at
  tier 3, `approved="2026-12-22"`, the first two out of `UNAUDITED_BASELINE`. `HKL_GRID_FIX`
  (`symmetry.py`) closes all three refusals that quote the ceiling: `generate_reflections`,
  `lattice_two_theta` and `_parent_grid`. One test covers the three; a release note.

  *Measured: the bar for a site listed twice.* Windows x64, `[dev]` venv, numpy. 1 358 CIF
  files on disk, 23 of them the repository's, read with gemmi rather than `structure_from_cif`.
  They hold 958 structures, 686 distinct by cell and site count, 279 of the 958 with an edge of
  20 Å or more. Online-only files in cloud folders were not opened. An *eligible* pair is one
  the duplicate test looks at: same species, occupancies summing past 1.01. There are 2 255 170.
  The bar is on the largest of the three fractional differences, as `TWIN_COORD_TOL` is.

  | Bar | duplicates typed to 2 decimals caught | in cells of 20 Å or more | to 3 decimals | both copies to 2 decimals | eligible pairs reached beyond today's |
  |---|---|---|---|---|---|
  | 0.02 Å (today) | 5.6 % | 2.0 % | 91.3 % | 98.8 % | 0 |
  | 0.001 | 4.2 % | 2.2 % | 100 % | 98.8 % | 0 |
  | **0.005** | 100 % | 100 % | 100 % | 99.2 % | **0** |
  | 0.01 | 100 % | 100 % | 100 % | 100 % | 245, in 7 distinct structures |

  The duplicates are planted: a random symmetry image of each real site, typed to the stated
  number of decimals. 27 097 real pairs, in 102 distinct structures, are duplicates already, and
  every one agrees to 0.0005.

  *Harm.* The nearest eligible pair that is not a duplicate is 0.0057 apart (0.071 Å), in
  disorder left at full occupancy and not resolved. Between 0.0005 and 0.0057 there is none. A
  genuine split site never reaches the test, since its occupancies sum to 1 or less. Of 643
  split pairs 0.02-0.9 Å apart (76 distinct structures), five lie within 0.005, so a file that
  lost those occupancies would have the pair merged or refused. Two are 0.09 Å and 0.06 Å apart
  and three under 0.05 Å. At 0.01 it is 23.

  *Recommendation, for Yue: 0.005 on each fractional coordinate*, compared with the slack a
  float needs. It is half the last digit of a coordinate typed to two decimals, so it is
  arithmetic on what the file printed. 0.01 is refused by the measurement. The bar grows with
  the cell: 0.3 Å along a 60 Å edge, and it would meet a C-H bond (0.95 Å) only past 110 Å on the
  cell diagonal. One edge here is 163 Å, and no pair in that structure is reached. *Runner-up*: the
  rounding each file printed (`CIF_PRINTED_ROUNDING`), which is tighter for a file of four
  decimals and needs each site's digits carried to the test. *Would flip it*: a real file whose
  distinct full atoms lie within 0.005. A caller would see `CIF_SITE_LISTED_TWICE` for the
  duplicate, or a refusal where the two copies differ in occupancy or displacement.

  *Found, not fixed: a CIF with embedded reflections.* `refuse_draft_tags` takes 0.28, 1.14 and
  4.9 s at 2 000, 4 000 and 8 000 embedded reflections, and `refuse_modulation` 0.45, 1.87 and
  7.5 s, four times as long for twice the lines. 102 of the 1 358 files carry a field of over
  5 000 lines, 24 one of over 20 000, and the longest has 167 897. SHELXL writes them. Open task
  above.

  *Next*: Yue's word on the 0.005 bar, then the slow read.

- **2026-12-22** — PR #2192, by a ghostshift runner (shift c4aacd), carrying the two rulings
  of the day. A GSAS `.prm`, or a GSAS-II `.instprm` with no `Diff-type`, no longer comes
  back as a capillary or a flat plate that rietx guessed. It comes back saying that its
  geometry is not stated, and the fit says so and names the setting to change. A recipe that
  gives a number of background terms and nothing else still reads, and now warns that its
  zero background makes the scale and Biso wrong. A code review also found that this branch's
  wider file sniff refused files main reads, and that is undone.
  *Done*: main merged twice (ten conflicts the first time, none the second). Both readers
  return `geometry.kind = "unstated"` and keep the axial divergence and any stated radius;
  the two `…_GEOMETRY_ASSUMED` codes are gone with their audit, help and skill rows.
  `GEOMETRY_UNSTATED`'s suggestion says that setting the kind keeps what the file gave, and
  that Bragg-Brentano needs its radius first. The new code `RECIPE_BACKGROUND_HELD_AT_ZERO`
  is the held shape; `RECIPE_BACKGROUND_RESEEDED` keeps the refining one at info. The GUI's
  import form reads rietx's own profile file alone, so it changed in no code, and a test
  pins that a profile saved from a `.prm` imports as unstated. Two release notes.
  *Settled by Claude 2026-12-22*, each checked blind:
  1. The two readers' codes are deleted, since `geometry.kind` holds the fact and the fit
     warns. Alternative: keep each at info.
  2. A code of its own for the held recipe background (one response per code, *Attention is a
     cost*, clause 2). The checker leaned to dropping `RECIPE_BACKGROUND_RESEEDED` as well,
     because its reader owes nothing; it is kept because the shift's brief corrects its help
     entry. Alternative: one code whose level follows the flag.
  3. The `.prm` writer names a geometry only where GSAS-II's wavelength-count rule would pick
     another one. As first built it named the kind on every export, which Ruling 9 ended; the
     checker and the generality judge both found that. Alternatives: every write, or never.
  4. A neutron `.prm` reads as unstated too, since the ruling's words carry no histogram
     type. Alternative: the neutron preset's capillary.
  5. `write_gsas2_instprm` still refuses an unstated instrument and now names the fix.
     Alternative: write no `Diff-type` line. For the export dialog Yue's 2026-12-17 ruling
     asks for that, so it is a task.
  6. The NUL test looks at the opening 4 kB, as main does, and the sniffs keep 64 kB (a
     padded text scan was refused). Alternatives: 64 kB, or git's 8000 bytes.
  7. A header wavelength printed to one decimal names no anode: `0.7` was pre-filled as a Mo
     tube. Alternative: Ruling 13 as written.
  *Ruled by Yue 2026-12-22, and built*: the two refusals this branch made of files main reads.
  (a) Ruling 7: a FullProf file whose `Occ` is off by more than its own rounding and by less
  than 0.5 % is read, with a warning. One off by 0.5 % or more is refused, as on main.
  FullProf rewrites an `Occ` typed `0.0208` for 1/48 as `0.02080`, 0.16 % off, and that full
  phase reads again. None of the 60 nuclear phases that build from the `.pcr` files on this
  Mac warns.
  (b) A recipe whose `num_coefficients` differs from the length of its coefficient list is
  refused, naming the file, both numbers and the fix. Every other refusal of a recipe read
  from a path now names the file too, which `io/CLAUDE.md` asks of a reader. A list of nulls
  of another length is refused, and an empty list still states no coefficients.
  *Settled by Claude with them*:
  8. A code of its own for (a). `FULLPROF_OCCUPANCY_UNCHECKED` says that the check had nothing
     to compare, which is false of a file it compared and found off (WP-1076: a declared name
     is a claim). Alternative: a second site of that code.
  9. The 0.5 % is a constant apart from the magnetic match's equal number, since Yue ruled on
     one and Mike holds the other. Alternative: one shared constant.
  10. A site built in code, with no printed `Occ`, reads in silence below 0.5 %, as on main.
     Alternative: warn on any difference there, which needs a tolerance nobody has chosen.
  The checker picked the same on 8 to 10, but had read the tree's code first, so that is a
  reasoned check and not a blind one. It also found that a caller who edits a read `Occ` in
  place keeps the old token's rounding, so the warning is judged by digits the new value never
  had. That is left as it is: only the warning is touched, and no caller in the tree does it.
  `/code-review medium` on this commit found two, both fixed. A coarsely printed first site
  (`1.`) hid a difference between two others, so every pair is now compared. The FullProf
  writer said that rietx refuses any partial occupancy it wrote, and one under 0.5 % off reads
  as full.
  Each new test was seen to fail with the code broken once (eight breaks in a copy of the tree).
  *Not generalised*: a recipe with no background block at all also holds four zero terms and
  says nothing; `read_recipe` always builds a capillary, though a recipe states no geometry
  (carrying today's ruling to it is Yue's); a time-of-flight bank keeps its capillary
  (Mike's area, and that model refuses an unstated one).
  *Review*: `/code-review high --fix` reported seven findings. Three were fixed by it (null
  or empty recipe coefficients; one uneven card deep in a `.EXP`; a footer in a `.pks`
  scan), calls 6 and 7 answer two, and Yue's (a) and (b) above the last two.
  *Measured* (rietx 1.15.0.dev0, `.venv [dev]`, darwin/arm64): the reader claiming each of
  the 232 files under `tests/data` is the same on main and here. The fast suite on `9efa2fda5`, before
  the last merge of main: 19462 passed, 590 skipped, 31 xfailed and 1 failed. The failure,
  `test_gui_watching.py::test_the_window_follows_each_stage_of_another_process_and_adds_nothing`,
  passes alone. It lost a race to the process it watches, and main's `eee73b01b`, merged after
  the run, changes that test to hold the process at each step. The merged tree had targeted runs
  only, so CI on PR #2192 is its full check. An earlier CI run (50950434607) failed on one test in `tests/test_exponential_tail.py`,
  once per GSAS writer. It wanted a not-written row even with no peak tail declared, and Ruling 9 ended that
  row for an instrument that loses nothing. The test now wants no row there, and one naming the tail with one.
  `tests.reader_output` exits 0, unchanged against main. `tests/test_series_preset_ramp.py`
  (slow) passes with the capillary declared. The nightly's other slow rows were not run.
  Next: (1) The export dialog's `.instprm`, the open box in § Tasks. (2) Ruling 15, as the
  2026-12-13 entry leaves it. (3) The five constants that wait on Yue.
  *Generality* (the judge's sections, unedited). Its one `weak`, `GSAS_PRM_FIELD_NOT_WRITTEN`,
  is answered by call 3. Its citation fixes, the two help entries and the `tests/data/README.md`
  lines are in the tree. `WAVELENGTH_RTOL` still has no test at either end of its band.

  Judged after Yue's answers, in a second run: `FULLPROF_OCCUPANCY_UNEQUAL` and its suggestion
  **hold**; `_OCCUPANCY_REFUSED_FROM` was **weak** for a ground that claimed no difference passes
  in silence. The row now says when one does (no `diagnostics=` list, a site built in code)
  and that no file on disk lies between 0.002 % and 0.5 %. Its
  corrections to the help entry, the printed percentage and the skill copies are in the tree.

  *Judged by reading only: nothing was run. GSAS-II line numbers were checked in the 5.8.4 source. "WP" is `docs/wp/2006-readers-crystallography-gui-and-the-dead-surface.md`.*

  #### RECIPE_BACKGROUND_HELD_AT_ZERO (code, new, tier 1, `warning`)

  **holds.** Warning is the stronger side, because a fit with no background term is rarely what a recipe's author wants. One evidence sentence misstates GSAS-II and needs correcting.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires only for a recipe stating a Chebyshev term count, no coefficients and no refinement" (`_audit.py`, row) | Confirmed (`recipe.py:961-973`). The zeros are main's behaviour, so what is new is the warning. | holds |
  | 2. Ambiguity | 3 | Agrees. Only the caller knows whether the background was already subtracted. | holds |
  | 3. Case against | "The alternative, a refusal, would reject a file main read" | A refiner who thinks an incomplete recipe should stop would refuse. That choice is the maintainer's (`docs/rulings.md:68-73`), and the row leaves it open. Two smaller faults. (a) The help entry says "the fit has no background", which is false where the recipe also states a background peak. The test and silence fixture (LaB6) has one, and it refines. (b) A recipe with no `chebyshev` block gets rietx's four default terms, also held at zero (`schemas/instrument.py:1686-1688`), and raises nothing (`recipe.py:952`). | moderate |
  | 4. Case for | "A real background left out is taken up by the scale and the ADPs, the coupling WP-1055 measured from the other side" | The direction is sound. The row says honestly that WP-1055 measured the opposite fault (too flexible a background). A measurement of this case: none given. | holds |
  | 5. Tier and source | 1; "GSAS-II's scripting setter fills terms stated only by their count with 0.0 (GSASIIscriptable.py:4148-4156)" | Partly wrong. Those lines append 0.0 only for terms beyond the current count. A new histogram starts at `['chebyschev-1', False, 3, 1.0, 0.0, 0.0]` (`:712`), so c0 stays 1.0. GSAS-II therefore holds a flat background of 1 count, not zero. That is negligible on a 60-count background, but not on normalised data. WP § Inherited repeats the claim ("GSAS-II holds zero here too"). Tier 1 rests on "nothing supplies a background is exact", which stands. | holds; fix the citation |
  | 6. Families | tests named | Synthetic edits of one recipe. Both committed recipes state coefficients, so no real case is on disk. | n/a for tier 1 |
  | 7. Record | the code, `where=instrument.background.*` | It computes to `warning` under quantification, structure, magnetic and series purposes, and `info` under cell. It sits on `Recipe.diagnostics`, as every reader code does. | holds |

  Evidence that would change the verdict: a PowderLine (the recipe format's own program) rule that a count alone means something other than a held background.

  #### RECIPE_BACKGROUND_HELD_AT_ZERO.suggestion (suggestion, new, tier 1)

  **holds.** It names the two recipe fields that supply a background and the one case where zero is right.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1, 2. What it decides; ambiguity | "ranks neither"; 1 | Confirmed (`recipe.py:969-972`). | holds |
  | 3. Case against | none given | none found | none |
  | 4. Case for | "names the recipe's own two fields" | The caller can write the next call from it. | holds |
  | 5-7. Tier, families, record | 1 | Rides on the code. | holds |

  Evidence that would change the verdict: a third remedy the recipe format offers.

  #### RECIPE_BACKGROUND_RESEEDED (code, unaudited → tier 1, `info`; the refining shape only)

  **holds.** Splitting off the held shape removes the 2026-12-12 weakness. What remains cannot move a converged answer.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires only for a recipe stating a term count, its refinement and no coefficients" | Confirmed (`recipe.py:974-980`). | holds |
  | 2. Ambiguity | 1 | Agrees. | holds |
  | 3. Case against | none given | GSAS-II starts c0 at 1.0 (`GSASIIscriptable.py:712`), so zero is a choice and not "forced", as `grounds` says. The choice has no effect. | weak |
  | 4. Case for | "zero, the linear model's identity" | The coefficients are an unbounded linear block solved jointly, so the start cannot matter. That is the better ground to write. | holds |
  | 5. Tier and source | 1; "chebyschev-1 is the same T_n basis, its range ending at x[searchsorted(x, hi)]" | Confirmed: basis at `GSASIIpwd.py:1023-1025`, range at `GSASIIstrMath.py:4977-4979`. | holds |
  | 6. Families | tests named | n/a for tier 1 | n/a |
  | 7. Record | the code | Yes. The help title still says the coefficients "restart"; they start. | holds |

  **For the maintainer, from the same function:** a recipe whose count and coefficient list disagree is now refused (`_carry_chebyshev`, `test_a_background_stating_two_term_counts_is_refused`). Main reads that file, taking the count and starting at zero. Under today's narrowed ruling, refusing a file main reads is his. The refusal was built on 2026-12-12, before that ruling, and I found no record that it was put to him. *(Yue ruled for the refusal the same day.)*

  Evidence that would change the verdict: a refined background whose converged answer depends on its start.

  #### GSAS_PRM_GEOMETRY_ASSUMED and GSAS2_INSTPRM_GEOMETRY_ASSUMED (codes, deleted)

  **holds.** The case for removing the pick is stronger: a known instrument was read wrong, and the maintainer ruled on it today.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What the caller must now decide | the geometry: "Set `geometry.kind` in place" (`read_gsas2_instprm` docstring) | Both readers return `unstated` (`instrument_profile.py:819`, `:1711`). A flat plate read from a `.prm` needs two settings, radius first. | holds |
  | 2. Ambiguity | 3 (old `.instprm` row) | Agrees: the file cannot say. | holds |
  | 3. Case against acting (the old pick) | "reads a Kα1-only flat plate and a doublet capillary wrong" (`read_gsas_prm` docstring) | Both cases are real, and DESIGN-RULES Rule 1 says an open choice is never settled by which reading most files mean. Main also refuses a doublet `.instprm` with neither `Diff-type` nor radius, since Bragg-Brentano needs one. That file now reads. | strong |
  | 4. Case for acting (keeping it) | "GSAS-II picks one from the wavelength count" (GSASIIfiles.py:252-261, 418-420) | Confirmed; the `.instprm` code is at `:514-519`. Cost of removal: one more setting per file. A `.prm` capillary loses no correction it had: displacement is held for a capillary, the offsets need a radius, and absorption is off by default. A flat plate that ignores the warning keeps the displacement cell error. | moderate |
  | 5. Tier | was 2 and unaudited | Ruled by Yue 2026-12-22, option (c) (WP § Inherited). | holds |
  | 6. Families | tests with one and two wavelengths, both formats | Enough for a deletion. | holds |
  | 7. Record | the fit's `GEOMETRY_UNSTATED` | Yes, but the notice moves from the read to the fit. Neither reader says anything in `diagnostics=`. | holds |

  No live reference to either code is left in `src`, `tests`, the skill or the manual.

  Evidence that would change the verdict: a field in either format that does state the geometry.

  #### The two GEOMETRY_ASSUMED.suggestion rows (deleted)

  **holds.** Their one useful fact was that a fresh `Geometry` loses the axial divergence the file gave. It now sits in both docstrings, the manual, the skill and the `GEOMETRY_UNSTATED` help entry, and a test pins it (`test_stating_the_geometry_keeps_the_axial_terms_the_file_gave`).

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What is lost | nothing stated | The printed suggestion no longer carries the fact (next section). | minor |
  | 2-7 | n/a | The rows go with their codes. | holds |

  Evidence that would change the verdict: a caller who loses `axial_sl` by following the printed text.

  #### GEOMETRY_UNSTATED (code, tier 3, evidence changed)

  **holds.** The new evidence is accurate and rests on today's ruling. The printed suggestion now serves a second kind of caller less well.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | also fires for "what a .prm, or a .instprm with no Diff-type, reads as" | Confirmed (`refine.py:12003-12028`). | holds |
  | 2. Ambiguity | 3 | Agrees. | holds |
  | 3. Case against | none given | It now fires on every fit from a `.prm` until the caller sets the kind, including an 11-BM capillary that needs no correction. One setting silences it. | weak |
  | 4. Case for | "cell 70 ppm above its reference with the displacement held, 12 ppm below with it freed" | Existing measurement, not redone. It is the cost of silence. | holds |
  | 5. Tier and source | 3, approved 2026-10-19; GSASIIfiles.py:509-519, :252-261, :418-420 | All three GSAS-II citations are right. The TOPAS one was not checked. The approval predates the new sources, and the evidence cites the 2026-12-22 ruling that covers them. | holds |
  | 6. Families | one standard (SRM 660c) | Unchanged. | as approved |
  | 7. Record | the code, plus `instrument_at_defaults` | Yes. | holds |

  Two follow-ups, neither blocking:
  - **The suggestion text** offers "or build the instrument with Instrument.bragg_brentano…" as an equal choice. For an instrument read from a file, that discards the file's widths and axial divergence. It also omits that `kind = "bragg_brentano"` raises until `goniometer_radius_mm` is set, which every `.prm` flat plate will meet.
  - **A sibling reader still picks in silence.** `read_recipe` sets `Geometry(kind="debye_scherrer")` (`recipe.py:665`) with no diagnostic, and I found no geometry field in the LaB6 recipe. Today's ruling names only the two GSAS formats, so this is a question for the maintainer.

  Evidence that would change the verdict: a ruling that a file-read instrument should be told at the read.

  #### GSAS_PRM_FIELD_NOT_WRITTEN (code, tier 1, evidence changed)

  **weak.** Each loss it names is real. But the new comparison makes it fire for every instrument that states a geometry, which is the every-write notice Ruling 9 set out to end.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "a geometry field away from the unstated geometry read_gsas_prm gives back (_unwritten_geometry)" | Confirmed (`instrument_profile.py:1423`). All three geometry presets state a kind, so all of them fire. | accurate |
  | 2. Ambiguity | 1 | Agrees. | holds |
  | 3. Case against | none given | On 2026-12-12 a Bragg-Brentano doublet wrote in silence. Now the only silent case in the test is a preset whose geometry was replaced by `rx.Geometry()`. A caller who follows `GEOMETRY_UNSTATED` and sets the kind is warned on every export. That no `.prm` states the kind is true of every model, and Ruling 9 sends such facts to the docstring and help entry, which already hold it. `generality.md` § Attention, clause 1: a code must stay silent on some ordinary cases. | stronger |
  | 4. Case for | "only where the instrument loses something" | True: the kind and the radius do not come back. A radius, displacement or absorption varies with the model and earns its mention. | moderate |
  | 5. Tier | 1 | Format fact. | holds |
  | 6. Families | the test, with its silent case | The silent case is not one an ordinary user writes. | weak |
  | 7. Record | the code | Yes. The GUI export dialog's list (`_record_not_written`) does not name the kind or the radius, so the two surfaces disagree. | weak |

  The release note's "They used to be reported on every write" is still the case for a `.prm` from any instrument with a stated geometry.

  Evidence that would change the verdict: name the kind only beside another loss, or leave it to the fixed text, with a silent test on an ordinary capillary preset. Or a ruling that losing the kind is worth a warning on every write.

  #### GSAS2_INSTPRM_FIELD_NOT_WRITTEN (code, tier 1, evidence changed)

  **holds.** This format states the kind and the radius, so an ordinary preset does write in silence.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "a geometry field away from what reading back gives, a non-TCHZ shape, an extra component or a refine flag" | Confirmed (`instrument_profile.py:2133-2169`). The monochromator box and the peak tail are also named; the row omits both, and so does the `.prm` row. | holds |
  | 2. Ambiguity | 1 | Agrees. | holds |
  | 3. Case against | none given | The predicted read-back is still built separately from the reader, and I found no test comparing it with a real read-back. The reader change does not affect it: `Diff-type` is always written, and an unstated geometry is refused with the fix named (`:1963-1971`). | weak |
  | 4. Case for | the test, "which also writes the silent case" | Confirmed, and the manual's worked example no longer prints the code. | holds |
  | 5-7. Tier, families, record | 1; n/a; the code | Yes. | holds |

  Evidence that would change the verdict: a write-then-read test where the predicted geometry differs from the real one.

  #### The remaining rows: does the 2026-12-12 verdict still describe the code?

  - **FULLPROF_OCCUPANCY_UNCHECKED:** yes, `holds`. The condition is unchanged, now at `fullprof.py:3958`.
  - **GSAS2_CIF_FIELD_NOT_WRITTEN:** yes, `holds`. The code no longer names sample broadening, but the GUI export dialog lists it on every export (`gsas2.py:2283`), which softens the asymmetry noted then.
  - **GSAS2_GPX_SCALE_NOT_COMPARABLE and GSAS_EXP_SCALE_NOT_COMPARABLE:** yes, `holds` as `invariant`. The sites moved to `gsas2.py:1966` and `gsas.py:1663`. The slow test pins only the GSAS-protocol plan, as before.
  - **RECIPE_FIELD_DROPPED:** the verdict holds, but the section describes four sites and there are now five, all at `info`. The fifth is the dropped algorithm, at the level that judge asked for. The help entry is wrong for two of them: "Each is a value at which the model does nothing" is not true of the cycle count or the algorithm.
  - **rietx.gui.imports.WAVELENGTH_RTOL:** yes, still `weak`, for the same reason: no test asserts the margin at either end of the band. The list of readers has gained one, `gpx`, which hands on a float as `bruker_raw` does.
  - **rietx.io.formats.base.HEAD_BYTES:** the value and reasoning still hold, but the 230-file probe is dated 2026-12-12. The dispatch list now has at least one reader that run did not list (`gpx`), so repeat the probe on the merged tree. `tests/data/README.md:915-917` still describes the old 4 kB window and its escalation.
  - **_GSAS_TIME_MAP_SCAN_BYTES and INP_SNIFF_BYTES (deleted):** yes, `holds`. Neither name is left in `src/rietx/io`, and both sniffs read `head()` at its default 64 kB.
- **2026-12-14** — a repair of this log, by a maintainer session. The session-start scan
  flagged this WP because `d6df923dd` was committed at 00:16 UTC on 14 Dec, after the
  2026-12-13 entry's date. That commit only added the reverted tree's fast-selection
  counts to the 2026-12-13 entry below. That entry is complete, so nothing is
  reconstructed. PR #2205 merged it as `8857a8aeb`, and no other WP-2006 commit is dated
  14 Dec. This repair touched only this log. PR #2192 (the readers rulings) is still open
  on its own branch. *Next:* as the 2026-12-13 entry says.
- **2026-12-13** — the crystallography and project half, by four ghostshift runners in turn. PR #2205.
  The project-format capability's `refuses` field, which no format had set since WP-2013, is
  gone. Ruling 18, which widened the special-position reach from 1e-4 to 2e-4 per
  fractional coordinate, was built and then reverted the same day on Yue's ruling. The
  reach stays 1e-4, and no reading of any file changes from that half. Ruling 15's build is
  left for the next session.

  *Done*: Ruling 14 (`17fd03473`): `ProjectFormat.refuses` and
  `ProjectFormatCapability.refuses` retired, with a release note.
  Ruling 18 built (`c9058a75a`, `57753156f`, `e5ad6b7b4`), then reverted on Yue's ruling of
  2026-12-13 (§ Rulings 18 gives his grounds). The revert restores every file those commits
  touched to `origin/main`: `symmetry.py`, `cif.py`, `twins.py`, `help.py`, `_audit.py`
  (`SITE_TOL`, `CHILD_SITE_TOL` and `_SNAP_REACH` at their main values and tiers), the
  manual's structure-files page, the skill's reading rows, and every fixture moved for the
  wider reach. No fixture move was kept, since each one existed only to clear 2e-4. The
  branch's hematite test asserted the orbit snap at 2e-4 and is dropped. Main's
  `test_a_stated_multiplicity_puts_a_rounded_site_on_its_position` already reads hematite's
  own four-decimal row (x + y = 1.5002) through the stated-multiplicity snap, so that path
  stays asserted. The release note `wp2006c.numbers-that-move.md` is deleted. The survey
  behind the ruling is saved in `docs/practice.md` § How close a site must be to count as on
  a special position.
  *Ruling 15*: hematite's row still depends on the stated-multiplicity snap, so the
  2026-12-12 objection to Ruling 15 stands as it was. Not built in this PR: the occupancy and
  U tokens still need carrying through `_site_statements`, a change of its own.
  *Measured on the Ruling 18 build* (`.venv [dev]`, darwin/arm64), kept because the ruling
  rests on it: the orbit sweep over gemmi's 564 settings, 81 216 sites, 0 invariant
  failures at either reach. 25 CIF blocks (375 sites) and 8 project files (175 sites) under
  `tests/data`, `~/rietx-local-data` and the bench cases: 0 multiplicity changes between
  1e-4 and 2e-4.
  Fast selection on the reverted tree (`9f07393b9`, `origin/main` at `7438fbe6f` merged in; `.venv [dev]`, darwin/arm64, one run): 18 249 passed, 552 skipped, 31 xfailed, 0 failed, 550 s. `tests.reader_output` exits 0 against `7438fbe6f`; `tests.audit_delta` finds no row changed.
  *For Mike* (WP-1418 and WP-1918's Inherited): the two notes on the wider reach are marked
  moot. One observation stands, since it predates the widening: `isotropy._silent` is not
  invariant to an overall moment scale for a site 1.05e-4 to 4e-4 off the `P m -3 m` origin.
  Next: (1) Ruling 15, then the rest of 7-13 and 19-22. (2) The five constants wait on Yue
  (`TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`,
  `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV`).
- **2026-12-12 (second)** — PR #2192, by a second ghostshift runner (shift 9db21f), after the
  first filled its context. It took the first runner's review results and closed what they
  found. *Done* (one commit each): the `/code-review --fix` patch to the FullProf occupancy
  gate, judged and applied with a regression test: a printed slack is capped at
  `_OCCUPANCY_RTOL` × |reference|, so an `Occ` printed `1.` cannot hide a factor of two (the
  error a wrong origin gives). The generality judge's fail on Ruling 13: four text readers
  (uxd, ras, xrdml, FullProf Ins = 8) sent the header wavelength through `float`, so a
  synchrotron `0.70000` arrived as `0.7` and was pre-filled as Mo Kα; they now hand on the
  token (`io.formats.base.stated_number`), tested through each real reader. The closest anode
  pair is Co Kα2 and Fe Kα1, 8 % apart, not 13 %. The GSAS sniff text no longer describes the
  deleted `TIME_MAP` escalation. Ruling 10 re-settled: the dropped refinement algorithm is one
  more `RECIPE_FIELD_DROPPED` at info, and `RECIPE_SOLVER_DROPPED` is gone.
  *Settled by Claude*, checked blind (PR body): the occupancy cap; the wavelength token, with
  a binary header's shortest `repr` read as its printing; `WAVELENGTH_RTOL` at tier 1, since
  the `invariant` class is for efficiency settings; `GSAS_PRM_GEOMETRY_ASSUMED` with no
  response field, since a `.prm` never states a geometry and a silence pair has no silent
  fixture; `HEAD_BYTES` unaudited, the judge not having called it holds; Ruling 19 kept at one
  64 kB window on the 230-file probe; Ruling 10's fold-back (the checker's pick, adopted on
  its ground: the algorithm cannot move a converged answer). The § Dispatch clause in
  `src/rietx/io/CLAUDE.md` saying a format takes no window of its own is this WP's own rule,
  not an independent authority.
  *For Yue*: (1) a `.prm` with a Kα doublet reads Bragg-Brentano at the package preset's
  217.5 mm; GSAS-II's own default is 200.0 mm (`GSASIIobj.py:1185`). It moves only a
  displacement read in mm, by about 9 %. A new ambiguous-input case on a non-magnetic reader
  (docs/rulings.md, 2026-11-28). (2) `RECIPE_BACKGROUND_RESEEDED`: a recipe stating a count,
  no coefficients and its refine flag off holds a zero background for the whole fit, at info.
  Refuse, warn, or keep: a reader's refuse-or-repair form, Ruling 21's trigger.
  *Measured*: fast suite 17856 passed, 536 skipped, 31 xfailed (`.venv [dev]`, darwin/arm64, run through the shift's serial lock). The 13 added fast tests cost 0.67 s locally in all; none joins the slow tail. `tests.reader_output`: exit 0, unchanged. CI lint steps and Vale: clean.
  *Generality* (the judge's sections, unedited):

  #### RECIPE_SOLVER_DROPPED (code, added)

  **weak.** Dropping the solver name is forced. The case against the `warning` level is stronger than the case for it: a reader owes no action on any result number.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires exactly when refinement_controls.refinement_algorithm is set" (`_audit.py:2805`) | A PowderLine recipe (a JSON file describing a GSAS-II refinement) can name GSAS-II's solver. The reader ignores the name, runs rietx's own solver, and emits this code at `warning` under every purpose (`scope=("all",)`, and its `where` names no parameter). | n/a |
  | 2. Ambiguity | 1 | Kind 1 is right for the drop: rietx has no GSAS-II solver to run. | agrees |
  | 3. Case against acting (here, against the `warning` level) | recipe.md:198: "at `warning`, since its fit then runs a solver the recipe did not ask for" | A converged least-squares fit minimises the same χ² whichever algorithm gets there. GSAS-II's default, `'analytic Hessian'` (`GSASIIobj.py:19`), is a Marquardt method (`HessianLSQ`, `GSASIIstrMain.py:306-309`), and so is rietx's default. The `responds` sentence names no result number to act on, only how to read a gap between the two engines. The `warning` level means "act before quoting a cell, a fraction…" (generality.md, Attention clause 2). Two sibling codes cover cross-engine caveats at `info`: `RECIPE_ENGINE_DEFAULT_DECLINED` (the maintainer approved it at `info`) and `refinement_cycles` under `RECIPE_FIELD_DROPPED`. A cycle cap is the more likely of the two fields to change GSAS-II's answer. Ruling 10 decided the split, not the level. | case against stronger |
  | 4. Case for acting | the recipe.md line above | A caller using the recipe to compare engines may read a convergence gap as physics. That is the caller's purpose, and only a comparison purpose would owe a warning. none found for the other purposes. | weak |
  | 5. Tier | 1: "the drop is forced and reported" | Right for the drop. The level is the open question. | holds for the drop |
  | 6. Families / benchmark | none given | None needed for a forced drop. | n/a |
  | 7. Record | the code itself | Yes. | holds |

  Evidence that would change the verdict: a recipe where the named GSAS-II algorithm moves a cell, fraction or ADP once both fits have converged. Otherwise the code should be at `info`.

  *Author*: adopted. The site is `RECIPE_FIELD_DROPPED` at info again, and this code is gone (60d88e0ca).

  #### RECIPE_SOLVER_DROPPED.suggestion (suggestion, added)

  **fails.** The advice points away from what the recipe asked for, and nothing supports it.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "'Set solver=\"trf\" for scipy's Trust Region Reflective'; names the one argument that selects the other solver" (`_audit.py:10000-10002`) | It prints the same advice whatever algorithm the recipe names. | n/a |
  | 2. Ambiguity | 1 | Kind 1 would need every refiner to take this advice. | disagrees |
  | 3. Case against | none given | Every GSAS-II algorithm except `Hessian SVD` is Levenberg-Marquardt-type: `analytic Hessian` (the default), `analytic Jacobian` (scipy `leastsq`) and `analytic LM` (`GSASIIstrMain.py:298-333`, 5.8.4 in rietx-bench). rietx's default is Levenberg-Marquardt too. None is TRF (trust-region reflective). The branch's own test names `"LM"` (`tests/test_recipe.py::test_a_named_refinement_algorithm_is_dropped_at_warning`), and for that recipe the suggestion moves the fit away from the requested method. | case against strong |
  | 4. Case for | "names the one argument that selects the other solver" | Naming the switch tells the caller it exists. It gives no reason that TRF is closer to any GSAS-II algorithm. none found | none |
  | 5. Tier | 1 | Advice that is wrong in the default case is not arithmetic. | fails |
  | 6. Families | none given | n/a | n/a |
  | 7. Record | rides on the code | Yes. | holds |

  Evidence that would change the verdict: a suggestion conditioned on the named algorithm (say nothing for an LM-family name), or one that only says rietx's solver ran.

  *Author*: removed with the code; the site now carries no suggestion (60d88e0ca).

  #### RECIPE_FIELD_DROPPED.suggestion (suggestion, deleted)

  **holds.** The one `suggestion=` site moved to `RECIPE_SOLVER_DROPPED` when the code was split by level. No site is left under the old name.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What the removal leaves to the caller | the delta: "for refinement_algorithm only" | Nothing. The text now rides on the new code. | holds |
  | 2. Ambiguity | 1 | n/a for a move | n/a |
  | 3. Case against | n/a | n/a | n/a |
  | 4. Case for keeping | none found | The four remaining sites (`recipe.py:569, 867, 1038, 1440`) carry no `suggestion=`. | holds |
  | 5. Tier | 1 | The content is judged under the new name, above. | n/a |
  | 6. Families | n/a | n/a | n/a |
  | 7. Record | n/a | n/a | n/a |

  Evidence that would change the verdict: a remaining `RECIPE_FIELD_DROPPED` site with a `suggestion=`.

  #### RECIPE_FIELD_DROPPED (code, changed: response `info`, scope all)

  **holds.** Each of the four sites drops either a field with no counterpart in rietx or a value at its identity, and a live value is refused.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "Polariz. on PNC…, Z = 0 fixed…, a background-peak gamma under one 2-theta step…, and refinement_cycles" (`_audit.py:2711-2721`) | Confirmed at `recipe.py:569, 867, 1038, 1440`. A flagged Z goes to `RECIPE_FLAG_DROPPED` at `warning` (`recipe.py:857-864`), so a free parameter is never lost under this `info` code. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none given | `refinement_cycles` could stop GSAS-II short of convergence, so the two engines differ. That is a comparison caveat and does not bear on rietx's answer. none found otherwise | weak case |
  | 4. Case for (an `info` level costs the caller nothing to act on) | "read the dropped field from this message" | Agrees with Attention clause 2. | holds |
  | 5. Tier | 1 | Each value is an identity or has no counterpart. | holds |
  | 6. Families | tests named in the evidence | n/a for tier 1 | n/a |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: a dropped field that changes a converged rietx answer.

  #### FULLPROF_OCCUPANCY_UNCHECKED (code, changed: fires only where the reader chose an origin)

  **holds.** The narrowing removes only the cases where there was no origin choice to check.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires only where the reader chose an origin (:1 or :2 resolved from a bare symbol)" (`_audit.py:1210-1212`) | Background: a FullProf `.pcr` stores occupancy times a factor that is arbitrary but common to the phase (its `Occ` column). The reader checks the origin choice by requiring every site's ratio to agree, and one site cannot fail that check. The code now fires only for one-site phases whose bare symbol had two origin settings (`fullprof.py:3899-3902`). | holds |
  | 2. Ambiguity | 3 | Agrees: only the published structure settles the origin. The code reports and stops. | holds |
  | 3. Case against firing less | none given | A one-site phase also hides a partial occupancy (it is absorbed into the common factor). The message never claimed to catch that, and multi-site phases share the blind spot. none found for the origin claim | none |
  | 4. Case for the narrowing | Ruling 8; Attention clause 1 (a diagnostic must tell one fit from another) | With one origin setting the check licenses nothing, so the old firing told one fit from another not at all. Test: `test_a_single_site_phase_with_one_origin_setting_raises_nothing`. | holds |
  | 5. Tier | 1: "The arithmetic fact is exact" | One equation in two unknowns is arithmetic. | holds |
  | 6. Families | synthetic probe | n/a for tier 1 | n/a |
  | 7. Record | the code, `where=phases.N.atoms.0.occ` | Yes. | holds |

  Evidence that would change the verdict: a single-site case with one origin setting where the check still decides something.

  #### GSAS2_CIF_FIELD_NOT_WRITTEN (code, evidence changed)

  **holds.** Silence now means the model lost nothing the format could have carried. One asymmetry is worth the maintainer's eye.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires only where a phase carries a Stephens block, March-Dollase, texture, extinction or restraints" (`_audit.py:1321-1326`) | Confirmed (`gsas2.py` `_report_cif`). The refine flags, phase scale and sample broadening moved to the docstring and the help entry. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against the narrowing | none given | Isotropic size and strain broadening (refined, non-zero) is now silent, while Stephens anisotropic strain (an hkl-dependent strain model) is named. GSAS-II's own starts for size and strain are large: 1 µm and 1000e-6 (`RECIPE_ENGINE_DEFAULT_DECLINED`'s evidence). A caller comparing the two engines therefore loses a per-write prompt that the suggestion "Set these in GSAS-II before you compare results" served. | weak case |
  | 4. Case for | Ruling 9; Attention clause 1 | Every phase has a scale and flags, so naming them fired on every write. No phase CIF carries microstructure, as every refiner knows. | stronger |
  | 5. Tier | 1 | Format fact | holds |
  | 6. Families | the test, including the silent case | n/a | n/a |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: a ruling that "varies with the model" means a non-zero value. Then refined isotropic broadening would be named too.

  #### GSAS2_INSTPRM_FIELD_NOT_WRITTEN (code, evidence changed)

  **holds.** The writer now names a geometry field only where it differs from what reading the `.instprm` (GSAS-II's instrument-parameter file) back gives.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "a geometry field away from what reading back gives (_unwritten_geometry), a non-TCHZ shape, an extra component or a refine flag" (`_audit.py:1505-1511`) | Confirmed (`instrument_profile.py` `_instprm_write_reports`). The background is docstring text, since no instrument file holds one. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none given | The predicted readback (`Geometry(kind, radius)`) is built a second time in the writer, and no test reads the file back and compares. A drift between the two would silence a real loss. none found on disk | weak |
  | 4. Case for | Ruling 9 | Test: a 0.01 displacement is named and a quiet preset writes silently (`test_gsas2_instprm.py`). | holds |
  | 5. Tier | 1 | Format fact | holds |
  | 6. Families | n/a | n/a | n/a |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: a write-then-read test showing the predicted readback differs from the actual one.

  #### GSAS_PRM_FIELD_NOT_WRITTEN (code, evidence changed)

  **holds.** It follows the same rule as the `.instprm` writer, with the readback following GSAS-II's wavelength-count rule.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "a geometry field away from what read_gsas_prm gives back by wavelength count" (`_audit.py:1780-1786`) | Confirmed (`from_instrument`). A two-line source predicts Bragg-Brentano at 217.5 mm, one line predicts Debye-Scherrer. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none given | Same second-derivation risk as the `.instprm` writer, but here the writer's readback matches `_build_instrument`'s construction line for line. none found | none |
  | 4. Case for | Ruling 9 | A Debye-Scherrer doublet names `geometry.kind`, and a Bragg-Brentano preset writes silently (`test_gsas_prm.py::test_the_written_file_says_what_it_could_not_state`). | holds |
  | 5. Tier | 1 | Format fact | holds |
  | 6. Families | n/a | n/a | n/a |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: a write-then-read mismatch.

  #### GSAS2_GPX_SCALE_NOT_COMPARABLE (code, unaudited → invariant)

  **holds.** Starting the phase scale anywhere from 1e-6 to 1.0 gives the same answer, and a slow test pins that.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "the phase scale is seeded at 1e-3 (inline literal) and the file's own scale is quoted, never carried" (`_audit.py:1390-1397`) | Confirmed at `gsas2.py:1873`. The reader builds one phase (`phases.0`). | holds |
  | 2. Ambiguity | 1 | The scale is linear in the model, so the start cannot matter once the scale is free. agrees | holds |
  | 3. Case against | none given | A plan that holds the scale in its first stage would carry the 1e-3 start into the background. No default plan does that, and Le Bail and Pawley fix the scale anyway. none found on disk | none |
  | 4. Case for | "every answer agrees with the 1e-3 one to 4e-8 esd and Rwp to six figures" | Measured on FAP (the GSAS LabData fluorapatite tutorial) through the `.EXP` reader, not a `.gpx`. The fit machinery past the reader is shared. | holds |
  | 5. Class | invariant; `tests/test_acceptance_fap.py::test_the_readers_scale_start_is_answer_invariant` | The test starts at 1e-6 and at 1.0, three decades either side, and asserts agreement within 1e-3 esd. That is the margin the class needs. It pins the GSAS-protocol plan only; the default plan was measured but not pinned. | holds |
  | 6. Families | "One family, one phase" (WP Ruling 20) | Stated. | holds |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: a `.gpx` or a default-plan fit whose answer depends on the start.

  #### GSAS_EXP_SCALE_NOT_COMPARABLE (code, unaudited → invariant)

  **holds.** It rests on the same measurement and test as the `.gpx` code above, and here the measurement ran through this reader itself.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | identical evidence (`_audit.py:1630-1637`) | Confirmed at `gsas.py:1663`. One phase. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none given | As for the `.gpx` code. none found | none |
  | 4. Case for | 4e-8 esd | FAP read through `to_structure`, this reader. | holds |
  | 5. Class | invariant, same test | as above | holds |
  | 6. Families | one | stated | holds |
  | 7. Record | the code | Yes. | holds |

  Evidence that would change the verdict: as above.

  #### GSAS_PRM_GEOMETRY_ASSUMED (code, unaudited → tier 2)

  **weak.** GSAS-II does apply this rule by default, but a picked geometry still faces the unanimity test, and the row names no case the rule gets wrong.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "a PXCR doublet is Bragg-Brentano at BRAGG_BRENTANO_RADIUS_MM and one wavelength Debye-Scherrer" (`_audit.py:1789-1795`) | The geometry kind decides which peak-position and absorption corrections exist. Before this branch every `PXCR` file (a GSAS `.prm` instrument file for X-rays at constant wavelength) read as Debye-Scherrer. | n/a |
  | 2. Ambiguity | 3 | Right: the file cannot say. The reader picks and warns rather than stopping, which is the pick-and-warn form Rule 1's last paragraph allows for an input that leaves a choice open. | agrees |
  | 3. Case against | none given in the row | (i) The rule reads two common instruments wrong. A Kα1-only flat plate (a Johansson or Ge(111) monochromator) reads as a capillary. A capillary run with a Kα doublet (mirror optics) reads as a flat plate. `docs/practice.md:1318` names the first case for the `.instprm` sibling. (ii) The schema has `kind="unstated"`, the maintainer's B9 state for "nobody said which" (`schemas/instrument.py:1229-1237`). It applies no geometry-specific correction and the fit reports `GEOMETRY_UNSTATED`. The row does not weigh it. (iii) GSAS-II's rule is a guess at what most doublet instruments are, and Rule 1 says an open choice "is never settled by which reading most files mean". | moderate |
  | 4. Case for | "The program's own fallback for the same file is the one applied" | Checked in this session against GSAS-II 5.8.4's source (rietx-bench, outside the repository): `GSASIIfiles.py:252-261` sets `Debye-Scherrer` without `Lam2` and `Bragg-Brentano` with it. GSAS-II is the only one of the seven programs that reads a `.prm`. The `.instprm` sibling already follows the same rule at tier 2 (Rule 5, convention). Most lab doublet files land right on the first call. | moderate |
  | 5. Tier | 2, GSAS-II | The default is correct at tier 2. The radius departs from GSAS-II's default without its reason in the row (next section). | weak |
  | 6. Families | n/a for tier 2 | n/a | n/a |
  | 7. Record | the code, fires on every read, `where=instrument.geometry.kind` | Yes. The message names the rule and the radius. | holds |

  Evidence that would change the verdict: the row names the failure cases and says why GSAS-II's rule beats `unstated`, or the maintainer rules between the two forms. This is a code row, so it goes to him either way.

  #### RECIPE_BACKGROUND_RESEEDED (code, unaudited → tier 1)

  **weak.** For a refined background the zero start cannot change the answer. For a held background the reader fits with zero background and calls it a start.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "fires only for a recipe stating a term count and no coefficients" (`_audit.py:2644-2651`) | `vary = bool(cheb.get("refine_flag", False))` (`recipe.py`, `_read_background`). A recipe with a term count, no coefficients and no refine flag holds a zero background for the whole fit. The `info` message says "Their values start at zero." | n/a |
  | 2. Ambiguity | 1 | Kind 1 for the refined case. For the held case a refiner who would act otherwise is easy to name (below). | partly |
  | 3. Case against | none given | A zero background held fixed biases Biso and the scales (root CLAUDE.md, the background-flexibility invariant). Ruling 21's own fallback was "refuse a held background rather than zero it", and it was not applied to this case. GSAS-II starts a new Chebyshev background at c0 = 1.0, refined (`GSASIIdataGUI.py:2207`, 5.8.4), so zero is not "forced". The maintainer approved `RECIPE_ENGINE_DEFAULT_DECLINED`, the same decline-the-engine's-default shape, at tier 3 with ambiguity 3. | case against stronger for the held arm |
  | 4. Case for | "zero, the linear model's identity, is forced" | Holds for a refined background. Its coefficients form a linear block that the solver fits jointly, so the start cannot move the answer (root CLAUDE.md, the linear-block invariant). Both committed recipes state their coefficients, so neither reaches this case. | holds for the refined arm |
  | 5. Tier | 1 | Tier 1 for the refined arm. The held arm is a decision, not arithmetic. | weak |
  | 6. Families | tests named | n/a | n/a |
  | 7. Record | the code at `info` | It records the event, but "start" misdescribes a held zero. | weak |

  Evidence that would change the verdict: a refusal or a `warning` for a held background with no coefficients, or a showing that the PowderLine schema always writes coefficients.

  #### rietx.gui.imports.WAVELENGTH_RTOL (constant, 5e-4, unaudited → tier 1)

  **weak.** The value is safe anywhere in a wide band, but that is a claim of the `invariant` class (no tier, needs a test of the margin), not tier 1, and no test asserts the margin.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | "matches a header wavelength to an anode within the wider of this band and the header's own printed rounding" (`_audit.py:5193-5202`) | It decides which tube preset the GUI import wizard pre-fills, and the person confirms it. It sets no warning and no automatic action. | n/a |
  | 2. Ambiguity | not stated (constant row) | Kind 1 inside the band. | n/a |
  | 3. Case against | none given | A synchrotron or neutron λ within 5e-4 relative of a tube line would pre-fill a tube preset; NIST BT-1 at about 1.5401 Å is 3e-4 from Cu Kα1. The GSAS readers state no λ, so no such case is on disk. The function's own docstring says "a wrong pre-fill is worse than an empty form". | weak |
  | 4. Case for | "covers the measured ~3 ppm spread… the closest two anode lines (Co Ka2, Fe Ka1) differ by 8 %" | I checked 8.0 % against `_KA_DOUBLETS` (Co Kα2 1.79284, Fe Kα1 1.93604); the earlier "13 %" is corrected. A tie between anodes returns no suggestion. | holds |
  | 5. Tier | 1: "printed-digit convention… and a margin over a measured spread" | The printed reach is arithmetic. 5e-4 is a chosen margin justified by invariance ("any band from 3e-6 to several 1e-2 maps every spelling alike"), which makes it the `invariant` class. `test_every_common_header_spelling_names_its_anode` runs only at the current value. | weak |
  | 6. Families | two vendor values (1.540598, 1.540593) | Not counted by family. As an invariant row it needs only the margin test. | weak |
  | 7. Record | the hint's `why` string | "The header gives … the wavelength" | holds |

  Evidence that would change the verdict: retier to `invariant` with a test at both ends of the band (about 1e-5 and 4e-2), or a stated reason that it is tier 1.

  #### rietx.io.formats.base.HEAD_BYTES (constant, 4096 → 65536, stays unaudited)

  **holds** for the value change. Two real files needed a larger window, and the probe changed no reader's claim.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `base.py` comment: "two real files put their evidence past 4 kB… no file under tests/data changed reader (230 files)" | It sets how much of a file each format's sniff (the test "is this file mine?") reads. A larger window lets a format see evidence further in. | n/a |
  | 2. Ambiguity | n/a (unaudited) | n/a | n/a |
  | 3. Case against | none given | Two new behaviours, neither probed with a synthetic file. A text file with a NUL byte between 4 and 64 kB is now refused as binary. A `^BANK n` line past 4 kB now claims a file for GSAS without the old `TIME_MAP` gate. Cost: 1.0 → 8.5 ms per dispatch on a file reaching the `xy` catch-all (WP Ruling 19). none on disk | weak |
  | 4. Case for | `vnb5053.dat` (first bank at byte 6068); a TOPAS `.inp` macro preamble | One window replaces two escalations, and io/CLAUDE.md § Dispatch now sets that as the rule. | holds |
  | 5. Tier | unaudited, "the ruling set its value, not its tier" | It was already on the baseline, not a new entry. | holds |
  | 6. Families | 230 files probed | Enough for a no-change claim. | holds |
  | 7. Record | n/a | n/a | n/a |

  Evidence that would change the verdict: a real text pattern with a NUL or a `BANK` line between 4 and 64 kB.

  #### rietx.io.formats.gsas._GSAS_TIME_MAP_SCAN_BYTES (constant, deleted)

  **holds.** Its 64 kB reach is now the window for every file, and the window claims at least everything the old gate did.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What the caller must now decide | nothing | `looks_gsas` searches 64 kB directly. | holds |
  | 2-4. Cases | none found against | Same reach. The gate was removed (see `HEAD_BYTES`). | holds |
  | 5. Tier | was unaudited | Deleting it removes a baseline entry. | holds |
  | 6. Families | 230-file probe | n/a | n/a |
  | 7. Record | n/a | n/a | n/a |

  Evidence that would change the verdict: a file the gate kept out that the window now claims.

  #### rietx.io.projects.registry.INP_SNIFF_BYTES (constant, deleted)

  **holds.** The value is identical (65 536), so the TOPAS `.inp` sniff is unchanged.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What the caller must now decide | nothing | `_matches_topas_inp` now uses `head(path)` at the same size. | holds |
  | 2-4. Cases | none found against | The deleted comment said a `.inp` needs a larger window "in kind". It now follows `HEAD_BYTES` and would shrink with it; io/CLAUDE.md rules out per-format windows. | holds |
  | 5-7. | was unaudited | n/a | holds |

  Evidence that would change the verdict: a future narrowing of `HEAD_BYTES`.

  #### (a) FullProf occupancy band: `fullprof.occupancy_factor`, `_occ_rounding`, capped at `_OCCUPANCY_RTOL` × |reference|

  **holds.** The earlier "coarse Occ" weakness is fixed: a coarse printing can now only narrow the band.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `fullprof.py:2477-2482`: "The printing only ever narrows that band" | Two sites' ratios (Occ × general multiplicity / site multiplicity) must agree within the sum of their printed roundings, capped at 5e-3 relative, or the phase is refused. | holds |
  | 2. Ambiguity | 1 (refusal) | Disagreeing ratios are a contradiction, which a project reader refuses (io/CLAUDE.md). | holds |
  | 3. Case against | none given | A hand-typed Occ off by more than half its last digit would now be refused. The handover reports the FullProf and magnetic files at 1573 passed and 5 xfailed. It does not say whether any corpus file changed from read to refused. none found | weak case |
  | 4. Case for | Ruling 7 | A 0.4 % vacancy (0.49800) is now refused; under the old 5e-3 band it was built as a full site with no record. Occ printed "1." no longer hides a factor of two. Tests: `test_a_vacancy_of_four_parts_in_a_thousand_is_refused_not_built_full`, `test_a_coarse_occ_printing_cannot_hide_a_factor_of_two`. | holds |
  | 5. Tier | arithmetic of printed digits (`CIF_PRINTED_ROUNDING`) | Tier 1. The 5e-3 cap is `_OCCUPANCY_RTOL`, whose row is Mike's (the contributor who rules on magnetic rows). | holds |
  | 6. Families | synthetic `.pcr` | n/a | n/a |
  | 7. Record | the refusal names the ratios to six decimals | Yes. | holds |

  Evidence that would change the verdict: a corpus `.pcr` refused now that read before.

  #### (b) Header-wavelength printed reach: `gui.imports._printed_reach` fed by `io.formats.base.stated_number`

  **holds.** The earlier failure (a float round-trip turned "0.70000" into "0.7" and widened the reach a hundredfold) is fixed for the text readers and tested.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `_printed_reach` docstring: "A text reader hands on the file's own token… a binary header's number arrives as its shortest repr" | uxd, ras, xrdml and fullprof_ins8 now pass the token; brml, rasx and udf pass the raw string; bruker_raw and philips_rd pass a float. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none given | A header printed to one decimal ("1.5", "0.7") from a synchrotron or neutron source would pre-fill Cu or Mo (a reach of 0.05 Å). The same holds for a binary header storing 0.7. The PSI fixture prints `lambda=  1.88600` (`tests/data/README.md:1980`), which matches nothing. none on disk | weak |
  | 4. Case for | Ruling 13 | `test_a_header_wavelength_reaches_the_hint_with_its_printed_digits` covers uxd, ras and xrdml with "0.70000" and gets `debye_scherrer`. fullprof_ins8 is changed but not in that test. | holds |
  | 5. Tier | 1 | Arithmetic of printed digits. | holds |
  | 6. Families | three reader fixtures | n/a | n/a |
  | 7. Record | the hint's `why` | Yes. | holds |

  Evidence that would change the verdict: a real file whose coarse printing pre-fills the wrong anode, or an fullprof_ins8 case that loses its digits.

  #### (c) `_carry_chebyshev` in io/recipe.py

  **holds.** It restates the recipe's coefficients exactly on rietx's fitted range, and GSAS-II's own curve is the reference.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | docstring: "the curve is carried exactly (numpy.polynomial.Chebyshev.convert)" | A Chebyshev series (the polynomial background both programs use) rewritten for a shifted range is the same curve. rietx's range is the first to the last fitted channel (`forward.py:5808`, `tt_min`/`tt_max`), matching `kept`. | holds |
  | 2. Ambiguity | 1 | agrees | holds |
  | 3. Case against | none found | The fallback `kept.size < 2` returns the coefficients unconverted and says nothing, but a recipe that small is refused earlier for too few points. | none |
  | 4. Case for | "0.0056 counts against GSAS-II's y_bkg" | `test_a_carried_background_is_gsas_ii_s_own_curve` (DRX_33, the recipe's own GSAS-II output) passes within 0.01. A held background is now GSAS-II's curve rather than zero. | holds |
  | 5. Tier | 1 | Exact change of variable. | holds |
  | 6. Families | one recipe (DRX_33) | The check verifies against GSAS-II's own output. | holds |
  | 7. Record | none (`RECIPE_BACKGROUND_RESEEDED` is now silent) | A value the recipe states and that is carried exactly needs no record. | holds |

  Evidence that would change the verdict: a recipe whose GSAS-II range includes channels rietx's mask drops, and whose carried curve misses.

  #### (d) The `.prm` doublet → Bragg-Brentano rule and its radius (`BRAGG_BRENTANO_RADIUS_MM`, 217.5 mm)

  **weak.** The rule is judged under `GSAS_PRM_GEOMETRY_ASSUMED` above. The radius departs from GSAS-II's default, and the row gives no reason.

  | Question | Author's answer (where) | What I found | Verdict |
  |---|---|---|---|
  | 1. What it decides | `instrument_profile.py` `_build_instrument`: "A .prm states no radius… so it takes Instrument.bragg_brentano's default" | In Bragg-Brentano the radius only scales the reported specimen displacement in mm (Δ2θ = −2s·cosθ/R). Peak positions and Rwp do not move. | n/a |
  | 2. Ambiguity | 3 (code row) | The file states no radius. | agrees |
  | 3. Case against | none given | GSAS-II, whose rule this is, sets `'Gonio. radius':200.0` (`GSASIIobj.py:1185`, 5.8.4). rietx's 217.5 mm reports a displacement 8.75 % larger than GSAS-II does for the same file. The row names no reason for leaving the range of practice, which tier 2 requires. | moderate |
  | 4. Case for | `schemas/instrument.py:2392`: "the radius a lab diffractometer commonly has" | It matches rietx's own Bragg-Brentano preset (Rule 5, convention), and the warning prints it. | moderate |
  | 5. Tier | under the code's tier 2 | A value outside the range needs its reason in the row. | weak |
  | 6. Families | none given | n/a | n/a |
  | 7. Record | the `GSAS_PRM_GEOMETRY_ASSUMED` message quotes 217.5 mm | Yes. | holds |

  Evidence that would change the verdict: the row states the convention reason, or the reader takes GSAS-II's 200 mm because the rule is GSAS-II's.

- **2026-12-12** — PR #2192, by a ghostshift runner (shift 9db21f). The readers' half of the
  rulings Claude settled on 2026-11-22 is built. Readers now judge a printed number by how
  precisely the file printed it: a FullProf site at 0.996 of its expected occupancy is refused
  rather than built full, and a header wavelength of 0.71 Å names the Mo anode. A recipe's
  background curve now carries across exactly, since GSAS-II's basis turned out to be
  rietx's. The three writer notices stay silent when the model loses nothing. One sniff
  window of 64 kB replaces two per-format escalations. Ruling 15 is not built: its premise
  fails for the multiplicity snap, and the reason is in § Rulings 15.
  *Done* (one commit each): Ruling 5 (`.raw` drive at its start angle, absolute 1e-6°);
  11 (a background peak with no position is refused); 10 (`RECIPE_SOLVER_DROPPED`, new,
  warning, with a silence pair); 8 (`FULLPROF_OCCUPANCY_UNCHECKED` only where the reader chose
  an origin); 7 (FullProf occupancy ratios to the printed rounding of `Occ`, carried per atom
  in a private `_occ_rounding`; `_OCCUPANCY_RTOL` remains for the magnetic match and a
  code-built site); 13 (`WAVELENGTH_RTOL` tier 1, `_printed_reach`); 22 (a `.prm` doublet
  reads Bragg-Brentano at `BRAGG_BRENTANO_RADIUS_MM`; the writer's notice follows); 9
  (`_unwritten_geometry` compares each geometry field with what reading back gives); 19
  (`HEAD_BYTES` 65 536; `_GSAS_TIME_MAP_SCAN_BYTES` and `registry.INP_SNIFF_BYTES` deleted);
  21 (`_carry_chebyshev`; a count and list that disagree are refused); 20 (both scale codes
  tier `invariant`, a slow FAP test pins it). 12 already held. Each ruling's line in § Rulings
  carries what was built.
  *Measured*: § Rulings 19-21 carry the numbers (230 files' claims unchanged; dispatch on the
  catch-all 1.0 to 8.5 ms; the Chebyshev curve to 0.0056 counts; the scale start to 4e-8
  esd). `tests.reader_output`: exit 0, unchanged. The FullProf and magnetic files:
  1573 passed, 5 xfailed (`.venv [dev]`, darwin/arm64). Fast suite: in the PR body.
  *Settled by Claude*, checked blind by the decision-check agent (result in the PR body):
  the code name `RECIPE_SOLVER_DROPPED`; the doublet's radius; six-decimal ratios in the
  FullProf refusal; the code-built-site fallback; the origin condition for Ruling 8;
  `GSAS_PRM_GEOMETRY_ASSUMED` without a response field yet; geometry compared against
  readback; `HEAD_BYTES` left unaudited; Ruling 21 judged "equal" with an exact domain
  conversion; Ruling 20 at `invariant` on one family; Ruling 15 deferred.
  *Gotchas*: Bash refuses any command containing the letters g-i-t inside another word
  ("digit"), so text with that word goes through the Edit tool. FullProf's printed precision
  is lost once `Occ` is parsed to a float, which is why the token's rounding rides on the atom.
  Next: (1) re-settle Ruling 15's snap tolerance (half a printed digit, a stated multiple, or
  tier 3 as written) with a blind check, then carry occupancy and U tokens through
  `_site_statements` and build all three; (2) the crystallography and project half, Rulings
  14 (`ProjectFormat.refuses`) and 18 (`SITE_TOL`); (3) the five constants waiting on Yue
  (`TWIN_DISTANCE`, `CIF_ANGLE_CORRECT_MAX_DEG`, `SYMMETRY_ANGLE_TOL_DEG`,
  `LINE_DISPERSION_TOL`, `NEAR_EDGE_EV`) stay as they are until he rules.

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
