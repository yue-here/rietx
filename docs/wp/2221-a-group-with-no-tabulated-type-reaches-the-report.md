# WP-2221 — A phase whose group has no tabulated type still gets its report and its CIF

Milestone: unscheduled · Status: 🔄 2026-12-27 — (a), (b) and (c) are on `main`; Mike answered the two wording questions on #1688 on 2026-12-24, and the second asks for one text change, (d), which he plans to build
Track: What fires, and what stays silent
Depends on: — (1918 soft: its I-d reads phases of this kind)
Priority: P4 2026-12-27 — was P3: one sentence of a printed summary is left, for a magnetic phase in a cell of its own

## Goal

`Refinement.report()` and the nuclear CIF writer return for a phase whose space group is an
operation list that gemmi's table cannot name. Where a consumer needs the crystal system, it
takes it from the operators, or skips that one item and says so.

## Context

Issue #1688 (mustachefeeling, 2026-11-18).

**What fails.** `magnetic_supercell` can return a child whose `space_group` is an unnamed
operation list, for NiO on `R -3 m:R` at k = (½ ½ ½), BNS 2.7:
`R-3m [unnamed in 2a,a+b,a+c]`, 24 operations. The fit runs. `report()` raises in the
satellite analysis, which runs for every phase. Path at 7a4a6cd20:
`report/satellites.py:491` (`analyse_satellites`) → `crystallography/satellites.py:729`
(`zone_boundary_candidates`) → `:746` (`_zone_boundary_candidates` asks
`sg.crystal_system_str()` to decide whether to add the trigonal points) →
`crystallography/symmetry.py:443` → `:421` (`OperatorGroup.closest_type` finds no symmorphic
group in gemmi's table and raises `ValueError`).

**Reproduced on 7a4a6cd20** (macOS arm64, this worktree's venv) with the issue's script: the
child prints `R-3m [unnamed in 2a,a+b,a+c]`, the fit completes, and `report()` raises the
issue's message.

**One sibling found, one cleared.** Same child, same tree:
`io/cif/blocks.py:217` (`write_structure_block`, the nuclear CIF block) raises the same
`ValueError`, because `_space_group_crystal_system` is written from `sg.crystal_system_str()`.
`gui/symmetry.phase_summary` returns. Other callers of `crystal_system_str()` or
`closest_type` not probed: `io/projects/gsas2.py:1537`, `crystallography/superspace/*`,
`indexing/priors.py:140`, `indexing/extinction.py:272`, `gui/symmetry.py:106/161`
(the last two through other routes than `phase_summary`). Each is checked before ticking.

**Why the raise is wrong.** The crystal system is a property of the point group, which the
rotation parts of the operators determine in any setting. What gemmi's table lacks is a named
type in this setting. So "neither its crystal system nor its cell constraints are defined"
overstates it. The fit already works, so the cell ties came by another route (the #614 fix,
reached through `compile_model`). Whether `closest_type` itself changes, or each consumer reads
a crystal system derived from the operators, is the implementer's call. A raise inside a report
section that drops every other section is the defect either way.

**Which phases reach it.** The magnetic children of `magnetic_supercell` (WP-1327's builder;
NiO and MnO on rhombohedral axes, the only rock-salt k = (½ ½ ½) statement rietx can build
today, #757). WP-1918's I-d is to read magCIFs in untabulated orientations and set
`parent_cell` where `_closest_type` is `None`, so its phases are this kind by construction.
WP-1419's displacive children are labelled the same way (`Pm [unnamed in 2a,b,a+c]`) and are
nuclear phases. A test covers one of each kind the tree can build.

**Who decides what.** Making the report return is a defect fix. What a magnetic report then
says about such a phase (for example `MomentEvidence.note`, which the issue names as the
place D24's ruled action writes) is a magnetic-path decision, and those are Mike's
(mustachefeeling) under #1075.

## Non-goals

- Naming the group. The bracketed label is the honest one (WP-1419's ruling).
- The child-cell route that would state these children in an unmixed cell (WP-1418's
  Inherited, #1690; WP-1918 I-c).

## Tasks

- [x] A crystal system read from the operators for an `OperatorGroup` with no closest type, or
      each consumer skipping its one item with a recorded reason. Pin the NiO child.
      Landed as `symmetry.crystal_system_of`, which reads the traces of the rotations'
      proper parts. It agrees with gemmi on all 564 tabulated settings.
      `OperatorGroup.crystal_system_str` always reads it. `cell_constraints` still reads an
      operation list through `closest_type`, so a list in unconventional axes still refuses
      rather than taking conventional ties.
- [x] `report()` returns on the NiO child; the satellite section either runs or says why it
      did not, and every other section is present. The satellite section runs.
- [x] `write_structure_block` writes the NiO child's block, with
      `_space_group_crystal_system trigonal` and no IT number.
- [x] Probe the unprobed callers listed in Context on the NiO child and on a WP-1419 child.
      Five cleared by reading, because no operation list reaches them: `gsas2.py:1537` (its
      group is `gemmi.SpaceGroup(symbol)`), `crystallography/superspace/*` (gemmi groups
      from a superspace group's basic part), `indexing/priors.py:140` and
      `indexing/extinction.py:272` (symbols and gemmi's table). Probed on both children:
      `gui/symmetry.phase_facts` returns its designed error row, whose text now names the
      crystal system; `setting_phrase` raises inside it and is reached nowhere else for these
      phases; `held_causes` raised `AttributeError` on any operation-list phase carrying a
      Stephens block (`OperatorGroup` has no `laue_str`), now fixed.
- [x] Tests (unit, synthetic, no data file) + obs/calc/diff PNGs to `tests/output/`
      (`tests/test_unnamed_group_report.py`; `wp2221_nio_child.png`, `wp2221_pnma_child.png`).
- [x] Skill: none. No section is skipped, so nothing new reaches a reader.

**Ruled by Mike, 2026-11-20 on #1688** (issuecomment-7038491624; the magnetic path is his
under #1075). PR #1721 merged without these, as the ruling allowed ("this PR or a
follow-up"). The ruling's measurements are on the issue.

- [x] (b) Satellite k-points by lattice. (⅓, ⅓, 0) and (⅓, ⅓, ½) are the K and H points of
      the hexagonal P lattice only (Bradley & Cracknell 1972, Table 3.6; Hinuma et al. 2017,
      Tables 84–86). Drop them from every R group in both settings, so `:H`, `:R` and the NiO
      child list T, L and F alone and agree as sets of stars. Keep them on a hexagonal P
      group, and carry them through (P, p) to a child whose `parent_cell` names a hexagonal P
      parent. The gate is the lattice read from the tabulated setting (the parent's when
      `parent_cell` is set), never the crystal system. The code comment "(⅓, ⅓, ·) is K/H only
      on a tabulated setting's axes" becomes "on a hexagonal P lattice". Tests: `R -3 m:H`
      gets exactly (0, 0, 3/2), (½, 0, ½), (½, ½, 0) and `R -3 m:R` exactly (0, 0, ½),
      (0, ½, ½), (½, ½, ½), which changes the `R -3 m:H` row of `CENTRED_SETS` and the
      primitive-setting identity test's literal in `tests/test_satellites.py`; setting
      invariance as stars on all seven R groups (146, 148, 155, 160, 161, 166, 167), and the
      NiO child's set equal to the `:R` set mapped by (2a,a+b,a+c;0,0,0); `P 6/m m m` and
      `P -3 m 1` keep both points, and a hexagonal P child with `parent_cell` gets them mapped.
      Landed: `zone_boundary_candidates` reads the lattice letter of the tabulated setting
      (`hm[0]`, since gemmi calls `:R` centring P) and takes a `parent=(symbol, transform)`
      keyword; the report arm passes `Phase.parent_cell` to the default generator only, as a
      caller's generator takes the group alone (#257 A1). `test_satellite_positions`' case
      count falls 133 → 132 (`R -3 c:H` loses (⅓, ⅓, ½)). The manual's sentence in
      `reference/magnetic.md` says the same.
- [x] (a) The magnetic sections state a `parent_cell` phase in the parent's frame. The phase
      is named by the parent's setting, the transform and its BNS number ("child of
      `R -3 m:R` by (2a,a+b,a+c;0,0,0), magnetic group BNS 2.7"), saying which crystal system
      belongs to which. Every direction a magnetic note names is a lattice direction [uvw] of
      the parent first, with this cell's beside it. One rule covers `MomentEvidence.note`,
      the direction in `MOMENT_ANGLE_STATIONARY` and #1576's warning when it lands. A phase
      without `parent_cell` keeps its own cell. Tests on the NiO `R -3 m:R` child with
      moments: the note names [1, 1, 1] of the parent and [-0.5, 1, 1] in this cell; the
      printed child vector, taken through the direct-lattice matrix, lies on the stage's
      recorded flat axis to < 1e-6°; `MomentEvidence.phase` names the parent setting, the
      transform and BNS 2.7; #599's named control keeps its own-cell wording and numbers. This
      changes what a fit prints, so the texts go to the maintainer before merge.
      *Landed in part, 2026-12-19.* `report/magnetic._phase_label` names a `parent_cell`
      phase "NiO (2a,a+b,a+c;0,0,0): child of R -3 m:R (trigonal) by (2a,a+b,a+c;0,0,0),
      magnetic group BNS 2.7 (triclinic)": its own name, then the ruling's sentence, each
      group with its crystal system (the magnetic group's read from the space-group type its
      BNS number leads with). The flat-axis note reads "about [1, 1, 1] of the R -3 m:R
      parent ([-0.5, 1, 1] in this cell)"; the child's [uvw] is the unit-axis vector divided
      by the edges, and the parent's is P·[uvw]. Mike's tests 1-3 are
      `test_a_parent_cell_moment_is_stated_in_the_parents_frame`; test 4 is the #599 control
      in `tests/test_magnetic.py`, which now also pins its own name. *Not done:* the
      direction in `MOMENT_ANGLE_STATIONARY`. That message names an angle's value ("the
      direction at 1.5708"), never a [uvw], and stating one needs each site's moment frame at
      its three call sites (`refine.py`, `joint.py`, `strategy/parameter_interval.py`); it
      did not fire on the NiO child's fit. #1576's warning has not landed. *Open for Mike:*
      the printed texts above, whose form (the phase's own name kept in front, the systems
      in parentheses, no backticks) is this runner's reading of his examples. A drafted
      comment is in the handover entry.
      *Finished, 2026-12-23.* #1576's warning landed as `MOMENT_ANGLE_FLAT_ROTATION` (#2271,
      2026-12-22). It and the moment note beside it now name the flat axis as the parent's
      [1, 1, 1] first. `MOMENT_ANGLE_STATIONARY` keeps each angle's value and adds one sentence
      per site: "On phases.0.atoms.0 that direction is [-0.5, -0.5, 1] of the R -3 m:R parent
      ([-0.5, -0.5, 1] in this cell), the other angle held and not measured." It fires on the
      NiO child with the moment along [111] and at 90° to it. The frame is rebuilt from the
      fitted structure, so the three call sites pass only `structure=`. The sentence is left out
      where the round moved a variable or the site's other angle is tied.

**Ruled by the maintainer, 2026-11-21** (a GUI panel question, which #1075 leaves with the maintainer).

- [x] (c) The Model panel's symmetry line for an unnamed group is a short line of facts the
      operators give. Today `gui/symmetry.phase_facts` returns an `error` row for these
      phases, and the panel prints its whole text, about 450 characters with the start of the
      operation list, in the one-line slot under the space-group field. Return the facts that
      need no tabulated setting instead: the crystal system, the number of operations, the
      centring and the centre of symmetry, all read from the list. The setting-bound fields
      (`hm`, `ext`, `number`, the setting phrase, the cell ties) come back empty with the
      reason in one field. `symmetryLine` then reads, on the NiO child, "unnamed group ·
      trigonal · 24 operations · centrosymmetric · no tabulated setting". The full
      explanation stays reachable from the line (on hover or in an expandable note). Laue
      class and point group stay out: deriving them from the rotations would be a new rule,
      and a later task can add it. Tests: the NiO and Pnma children give that line in
      vitest, and `phase_facts` returns no `error` key for them; an unresolvable symbol still
      returns its error row. Rebuild the committed dist. How the full text is reached is a
      visual detail, so a screenshot goes to the maintainer before merge.
      *Server half landed, 2026-12-19.* `gui/symmetry.group_facts` returns
      `_unnamed_facts` for a list with no closest type: crystal system, operation count,
      centring (`""` where the list names no conventional letter, as on the NiO child) and
      centre of symmetry; `xhm`, `ext`, `number`, `setting`, the ties and `constraints`
      empty; the reason once, in `setting_error`; Laue class and point group `None`. No
      `error` key. Two siblings follow it: the `.rxt` phase comment read "unresolvable
      symbol" and now reads "<label>: 24 operations, trigonal, no tabulated setting", and
      the preview's centring note is skipped where either side names no letter.
      *Client half not built: its panel is gone.* WP-2378's swap (43b320649, merged
      2026-12-19) deleted `gui/src/panels/Model.svelte`, the one-line slot under the
      space-group field and the only caller of `lib/symmetry.symmetryLine`. On the new page a
      phase's section header shows the symbol and `crystal_system`, so the NiO child's
      header gains "trigonal" from the server half (read from `Params.svelte`, not looked
      at). Whether the new page shows the ruled line anywhere, and how its full reason is
      reached, is a visual call on a surface the ruling was not given for: it waits on the
      maintainer. `symmetryLine` and its vitest now have no caller.
      *Settled, 2026-12-24: the line is left out.* Settled by Claude under Yue's delegation
      of 2026-12-24 ("Your call on the magnetic"). Grounds, checked in a browser on the NiO
      child: the phase header carries "trigonal"; the Text tab's phase line holds "24
      operations, trigonal, no tabulated setting"; few fits have such a phase. The Text tab
      cuts that line at the pane's edge, after "trigona" at 1440 and at 1920 px, so
      "no tabulated setting" is read by scrolling sideways. That is how the tab treats every
      long line. Alternatives: the line on hover, or under the header. `symmetryLine`, its
      type `PhaseSymmetry` and their vitest are deleted.
      *The same look found the label garbled, and it is fixed here.* The header drew
      `R-3m [unnamed in 2a,a+b,a+c]` as one italic run, "R-3m[unnamedin2a,a+b,a+c]".
      `lib/spacegroup.ts:typesetSpaceGroup` now typesets the part before the bracket, with
      its overbar, and prints the bracket upright with its spaces. Settled by Claude (the
      shift lead) on 2026-12-24, and the picture goes to Yue before the merge. Alternatives:
      leave it, or fix it in a WP of its own.

**Ruled by Mike on #1688, 2026-12-24.**

- [ ] (d) The summary's azimuth line follows the note's rule. It names the lattice direction of the parent, with the note's
      sign, for example "azimuth held about [1, 1, 1] of the R -3 m:R parent ([-0.5, 1, 1] in this cell)". A phase without
      a `parent_cell` gets the direction in its own cell, and the line says so. Text only. Today
      `refine._magnetic_lines` prints the raw components of the unit axis. The other question, whether
      the phase's name stays in front of the note, is answered yes, as built.

## Acceptance

The issue's script runs to the end, and `report()` returns a FitReport whose sections are all
present.

```sh
.venv/bin/python -m pytest tests/test_magnetic_supercell.py tests/test_satellites.py -q
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #1688; related #614, #612 (both closed), #757.

## Handover log

- **2026-12-27** (PR #2658, docs only, by a ghostshift runner) — the WP looked finished and is not. Mike's answers came on
  2026-12-24, on issue #1688, which is closed. One asks for a change to the printed summary, now task (d).
  - *Checked* at `c00d000f8d`: `refine._magnetic_lines` still prints the unit axis's raw components.
  - *Who builds it.* Mike wrote that they will, once their open pull requests are through, unless it is already in hand here. It is not.
  - *Next.* Task (d), then close.

- **2026-12-24 (second entry)** — A phase whose magnetic group has no standard name now has a
  readable label in the GUI. The header used to run its words together, as
  "R-3m[unnamedin2a,a+b,a+c]". It now shows the symbol typeset, with the bar over the 3, and then
  "[unnamed in 2a,a+b,a+c]" in upright type. The extra line of facts the old page had is not
  brought back, because the header already gives the crystal system. By a ghostshift runner
  (PR #2625), a draft until Yue has seen the picture.

  *Done.* Task (c), both decisions recorded there. `typesetSpaceGroup` reads three label forms no
  table spells. (1) A bracketed label: `split_group_label`'s form, which `magnetic_supercell`, the
  magCIF reader and the change of setting all write, with its symbol spaced or not, and with none
  (`[unnamed in …]`). (2) A symbol without spaces inside such a label. `spaced` puts the spaces
  back, and a table of 14 digit runs covers what a left-to-right reading gets wrong (`432` is
  4 3 2, never 4_3 2). (3) A group stored as its number, which `Phase` accepts: `62` was drawn as
  the screw axis 6_2, and is now upright digits. The Inherited note in WP-2378 is consumed and
  removed.

  *Siblings checked.* The component's callers are the Parameters header, the space-group dialog's
  list, the start screen, the New project dialog and the Judge step. All draw through the one
  function, and the start screen was looked at too. A satellite or k-vector phase carries its
  parent's plain symbol. A named magnetic child carries gemmi's spaced symbol. `Phase` has no
  superspace label, and nothing under `src/rietx/gui` or `gui/src` serves one.

  *Left.* A plain symbol stored without spaces (`Fm-3m`, from a Python call) is still one
  italic run with a hyphen. Reading it as the spaced form is one line, but it changes 407 of the
  531 unspaced spellings in the corpus, and this change was to move no tabulated symbol.
  `lib/symmetry.ts:wyckoffLabel` also has no caller but its vitest, from the same swap.

  *What still reads `_unnamed_facts`.* `crystal_system` (the header and the text line),
  `n_operations` and `setting_error` (the text line), `centring`, `xhm` and `number` (the
  space-group preview's notes), `ties` and `fixed_angles`, both empty (the header's fold line).
  Nothing in the package reads `centrosymmetric` for these phases now; the route still serves it.

  *Measured.* Windows 11, Python 3.12, this worktree's `[dev]` venv with playwright added. Over
  the committed corpus, 1135 spellings of tabulated symbols and 272 extinction symbols, the
  tokens before and after are the same for every one. Written without spaces inside a bracket, 597
  of the 604 spaced symbols read as their spaced form. The other seven are gemmi's shifted-origin
  names such as `C 2 2 2a`, named in the vitest. In the browser at 1440 and 1920 px "trigonal" and
  the right-hand controls are whole, with 144 px free between them at 1440. At
  1000 px and below "trigonal" is cut first, which is the header's rule.
  Vitest 1317 passed and svelte-check 0 errors, on the final sources. On a local build, not
  committed, seven browser files (layout, inventory, shell marks, phase name, start, panel width,
  tooltip): 101 passed, 10 skipped. They ran before the review's two fixes, which reach no label
  those files draw. `test_gui_server`, `test_textdoc` and five sibling files: 397 passed, 2 failed.
  The two are the stale-dist checks, since main's bot rebuilds the dist; under CI's
  `RIETX_STALE_DIST=skip` that file gives 11 passed, 6 skipped. `tests.reader_output` is
  unchanged (exit 0). The fast suite was not run: the diff touches `gui/src` and `docs/` only.

  *Review (step 6).* `/code-review high --fix` found two and fixed both. A number before a bracket
  (`62 [unnamed in this cell]`) still drew the screw axis, and `H32`, the PDB's name for R 3 2, drew
  a 3_2 axis it does not have.

  *Generality.* Not dispatched. No `_audit` row changed, and the added table shapes text only.

  *Next:* Yue looks at the header's picture, then the PR merges. Then Mike's two answers on #1688,
  which change text only, and the file closes.

- **2026-12-24** — A magnetic phase stated through its parent now has its moment directions named
  in the parent's axes on `main`. PR #2404 merged on 2026-12-24 through #2598. Entry from that
  merge round, docs only (PR #2600).
  - *Asked of Mike,* on [#1688](https://github.com/yue-here/rietx/issues/1688#issuecomment-8019018042):
    whether the phase's own name stays in front of the ruled sentence, and whether the azimuth line of
    `Refinement.summary(deliverable="magnetic")` follows the same rule. This replaces the draft in
    the entry below. Each text it quotes was printed from the NiO `R -3 m:R` fits in
    `tests/test_unnamed_group_report.py`. On that fit the summary's line reads "azimuth held about
    [0.408, -0.707, -0.707]", where the note names [1, 1, 1] of the parent.
  - *Next:* the maintainer's answer on the GUI's line for an unnamed group (the entry below), then
    tick (c). Mike's answers change text only. Close the file once both are in.

- **2026-12-23** — Mike's ruling on a child stated through its parent is now built on every
  surface it names, by a ghostshift runner (PR #2404, second session). When a magnetic fit stops
  at a direction its pattern is even about, or along a rotation the powder cannot see, the
  message now gives that direction in the parent's axes, with this cell's beside it. On NiO a
  reader sees [1, 1, 1] of the parent, the [111] of the literature. The branch is on current
  main. The package stays open for one question: where the rebuilt GUI should show the facts of a
  group no table names.

  *Done.* Main merged (05b436ec1), one conflict in `reference/magnetic.md`. #1576's warning
  had landed since (#2271), so ruling (a) 3 applied to it and to the note beside it.
  `report/magnetic._axis_phrase` is the one writer of a direction in the note,
  `MOMENT_ANGLE_FLAT_ROTATION` and `MOMENT_ANGLE_STATIONARY`. It keeps the two vectors in one
  sense. `_stationary_direction` rebuilds the round's point from the fitted structure and the
  round's own step, in whichever image of the angles the table holds. The release note
  `2404.magnetic-structures.md` covers (a) and (b), which had none.

  *Measured.* The 71 test files the branch touches, slow rows included, on Windows (Python 3.12,
  `[dev]`) at d68161b87: 3794 passed, 289 skipped, 8 xfailed, 1 failed. The failure was a count in
  `test_satellite_rows.py`, and it moved for ruling (b). Its cases are built from
  `zone_boundary_candidates`. `R -3 c:H` at (⅓, ⅓, ½) left the set, since an R lattice has no H
  point, so 133 cases became 132. That case held 31 rows, none of them respelled, so 41 709 rows
  became 41 678 and the 1061 respelled rows stayed. A comparison of the case lists on main and
  here shows no other change. With the count corrected and main 3567b5ee9 merged, the
  satellite-row, satellite-position and k-vector files give 157 passed and no failure. The fast
  and slow suites run on the tree of the combined PR that carries this one.

  *Review (step 6).* `/code-review high --fix` on the new commit found five. Four are fixed: a
  site whose two angles are tied printed a direction the round never reached, an azimuth held
  through a variable read as fitted, an angle the plan never freed read as fitted, and a manual
  sentence had lost its neighbour. Declined: a variable in the round removes the direction line
  for every site, because `MomentAngleTest` does not record which angles a variable drives.

  *Generality.* Not dispatched. No `_audit` row changed and no condition added decides an action.
  The two literals added (four printed decimals, a 1e-6 tie between equal entries) shape text
  only.

  *Settled by Claude* (one checker, given the options without the picks, though it could read the
  built code; it picked the same on C7 to C9). (C7) `MOMENT_ANGLE_STATIONARY` prints the [uvw],
  since ruling (a) 3 names it. The last entry's second question to Mike is withdrawn.
  Alternative: ask him first. (C8) One added sentence per site, and the angle's value stays.
  Alternative: the vector inside each angle's line. (C9) A round that moved a caller's variable
  prints no direction, and the manual says so. Alternative: a new field on the stored record. The
  wording of C8 and the exception in C9 are in the draft below, since magnetic texts are Mike's.

  *Left for a ruling.* `Refinement.summary()` prints "azimuth held about [x, y, z]" in unit-axis
  components and names no frame. Ruling (a) 2 says every note or message, and 3 does not list
  this line. The checker sent it to Mike rather than widening his ruling. The code is unchanged.

  *For Mike (magnetic path, #1688), replacing the last entry's draft. For the maintainer to
  approve before posting:*

  > **WP-2221 (a) and (b) on #1688: built in PR #2404, with the printed texts for your check.**
  > On the NiO `R -3 m:R` child the moment row's phase reads
  > "NiO (2a,a+b,a+c;0,0,0): child of R -3 m:R (trigonal) by (2a,a+b,a+c;0,0,0), magnetic group
  > BNS 2.7 (triclinic)". There is no UNI symbol, because `magnetic_supercell` stores none.
  > The note and `MOMENT_ANGLE_FLAT_ROTATION` read "the rotation of the moment about [1, 1, 1] of
  > the R -3 m:R parent ([-0.5, 1, 1] in this cell)". `MOMENT_ANGLE_STATIONARY` keeps the angle's
  > value and adds "On phases.0.atoms.0 that direction is [-0.5, -0.5, 1] of the R -3 m:R parent
  > ([-0.5, -0.5, 1] in this cell), the other angle held and not measured." The ending can also
  > read "at its fitted value" or "not refined by this stage". The sentence is left out where the
  > test moved a caller's variable, or the site's other angle is tied, because the stored record
  > does not give the driven angle.
  > Two questions. (1) Keep the phase's own name in front of your sentence, or print your
  > sentence alone? (2) `Refinement.summary()` prints the same flat axis as "azimuth held about
  > [x, y, z]", in unit-axis components with no frame named. Should it follow the rule too?
  >
  > *Drafted with Claude Code on behalf of yue-here.*

  *For the maintainer (visual).* His ruling of 2026-11-21 put one line under the space-group
  field of the old Model panel: "unnamed group · trigonal · 24 operations · centrosymmetric · no
  tabulated setting". The swap deleted that panel. The new page's phase header takes the symbol
  and the crystal system from the same route, so it gets "trigonal" from the server half (read
  from `Params.svelte`, not looked at). The options are to drop the line and delete
  `symmetryLine`, or to show it in that header with the full reason on hover. Lean: drop it. The
  header carries the fact a reader uses, and few fits have such a phase.

  Next: the maintainer's answer on that line, then delete or re-home `symmetryLine` and tick (c).
  Mike's answers to the draft change text only. Close the WP once both are in.

- **2026-12-20** — Mike's two rulings built, the maintainer's in part, by a ghostshift runner
  (PR #2404). A rhombohedral phase no longer lists two satellite k-vectors that are not points
  of symmetry of its lattice, so the report's candidate list for every R group, in either
  setting, is T, L and F. A child of a hexagonal P parent now gets that parent's K and H points
  carried into its own axes. A magnetic child stated through its parent names its moment's flat
  axis as the parent's lattice direction, [1, 1, 1] for NiO, where it used to print a vector
  that sat 2.19° off the axis when read as a lattice direction. The GUI route now serves an
  unnamed group's facts instead of a 450-character error. Three things remain: the exact
  printed texts and one diagnostic's wording wait on Mike, and the maintainer's GUI line has no
  panel left to live in.

  *Done.* (b) whole: `zone_boundary_candidates` gates K and H on the tabulated setting's
  lattice letter, takes `parent=(symbol, transform)`, carries the points by k′ = k·P and drops
  a carried point that lands on the child's lattice (k ≡ 0). The report arm passes
  `Phase.parent_cell` to the default generator only. (a) in part: the moment row's `phase` and
  the flat-axis note, Mike's tests 1-4 (`test_a_parent_cell_moment_is_stated_in_the_parents_frame`,
  and the #599 control in `test_magnetic.py`). (c) server half: `gui/symmetry._unnamed_facts`,
  the `.rxt` phase comment and the preview's centring note. The manual's two sentences in
  `reference/magnetic.md`. A note on the orphaned `symmetryLine` went to WP-2378's Inherited.

  *Measured.* Windows 11, this worktree's `[dev]` venv (no jax), on the branch merged with
  origin/main at 6abdb0468. Fast selection: 1 failed, 18918 passed, 608 skipped, 31 xfailed, one run of 14 min 20 s beside other runners' suites (queued through serial.py). The failure was `test_the_wp_index_is_the_generators_output`, stale because this handover edited the WP header while the suite ran; on the final tree it passes. No base run, so the delta is not measured. The branch adds 21 cases in 8 tests, 1.61 s together in that run (`tests.added_test_times`); none joins the slow tail. Touched files along the way: the
  satellite and magnetic files 681 passed before the case-count fix, then 566 passed on the
  magnetic files after (a); `test_gui_server.py` and `test_textdoc.py` 292 passed.
  `tests.reader_output`: unchanged (exit 0). Vale: 0 errors. Full selection not run: no slow
  test fits an R group or a `parent_cell` phase through the changed paths (checked blind, C6
  below). The PNGs `tests/output/wp2221_*.png` were not reopened: no fit's data changed.

  *Review (step 6).* `/code-review high --fix` found two and fixed both (b947567ca): a carried
  K that lands on a √3 × √3 child's reciprocal lattice was a k ≡ 0 candidate, and a BNS number
  that leads with no IT number raised inside `report()`.

  *Generality.* Not dispatched. No `_audit` row changed. The three conditions added are
  definedness tests (a lattice letter Mike ruled, k ≡ 0, an IT number in 1-230). Settled by
  Claude under step 7's trigger list; a literal reader could take the K/H gate for a fallback
  chain and dispatch it.

  *Settled by Claude* (each checked blind; the checker picked the same on all six). (C1) The
  parent goes to the default generator only; a caller's generator keeps the #257 A1 contract.
  Alternative: pass it to any generator whose signature takes `parent`. (C2) The `.rxt` comment
  reads "<label>: 24 operations, trigonal, no tabulated setting", in that document's own
  operation-list form. Alternative: the ruled panel line's words, which would widen the ruling.
  (C3) The preview's centring note is skipped where a side names no centring letter, as it was
  for the error row. Alternative: a new word for an unconventional centring. (C4) The new
  page's phase header shows the unnamed child's crystal system, as for every phase. Alternative:
  blank it until the maintainer rules. (C5) Generality judge not dispatched (above). (C6) Fast
  suite only. Also: Priority P2 → P3, the wrong output being fixed.

  *Not done.* `MOMENT_ANGLE_STATIONARY` states its direction as an angle's value and never as a
  [uvw]. Giving a `parent_cell` phase the [uvw] in both frames needs each site's moment frame at
  the diagnostic's three call sites (`refine.py`, `joint.py`, `strategy/parameter_interval.py`),
  and it did not fire on the NiO fit. #1576's warning has not landed. The client half of (c).

  *For Mike (magnetic path, #1688), a draft for the maintainer to approve before posting:*

  > **WP-2221 (a) on #1688: the printed texts, for your check.** PR #2404 builds (b) and (a) 1-2.
  > On the NiO `R -3 m:R` child the moment row's phase reads
  > "NiO (2a,a+b,a+c;0,0,0): child of R -3 m:R (trigonal) by (2a,a+b,a+c;0,0,0), magnetic group
  > BNS 2.7 (triclinic)". The phase's own name stays in front, each group's crystal system is in
  > parentheses (the magnetic group's from the space-group type its BNS number leads with), and
  > there is no UNI symbol, because `magnetic_supercell` stores none. The note reads "the
  > rotation of the moment about [1, 1, 1] of the R -3 m:R parent ([-0.5, 1, 1] in this cell)".
  > Two questions. (1) Keep the phase's own name in front, or print your sentence alone?
  > (2) `MOMENT_ANGLE_STATIONARY` names its direction only as an angle's value ("the direction
  > at 1.5708"). Should a `parent_cell` phase also get that direction as a [uvw] in both frames?
  > It needs the moment frame at the diagnostic's three call sites.
  >
  > *Drafted with Claude Code on behalf of yue-here.*

  *For the maintainer.* Task (c)'s line was ruled for the old Model panel, which the GUI swap
  deleted. Whether the new page shows it, and where, is in the runner's report.

  Next: post the draft for Mike once approved, then build his answers here. The (c) line waits
  on the maintainer's answer. Close the WP once both are in.

- **2026-11-21** — the merge recorded, by a ghostshift runner (PR #1735). The defect this
  WP was filed for is fixed on `main`. PR #1721 merged at 2026-11-20 18:45Z as merge commit
  21b328f49 and closed #1688. A phase whose group no tabulated setting names now gets its
  report and its nuclear CIF block. The WP stays in flight for Mike's ruling. He answered
  the question the last entry left for him at 11:33Z the same day, before the merge, and
  ruled on two points. On an R lattice the two ⅓ k-points are not points of symmetry in
  either setting, so they leave every R group's candidate list. A child with `parent_cell`
  states its magnetic group and its directions in the parent's frame. Nothing in the package
  changed in this session.

  *Done.* Status and `Priority:` rewritten. The ruling's two parts are now the WP's two open
  tasks, each with the tests Mike named. WP-1418's Inherited note on the NiO route now
  records that the report-side raise is fixed.

  *Settled by Claude.* (1) The ruling's work stays in this WP rather than a new one. Grounds:
  the fold-first rule in `docs/wp/TEMPLATE.md`, and the ruling answers this WP's own open
  question on its own issue. Alternative: a new WP for the parent-frame wording, which
  reaches `MomentEvidence` beyond this WP's report fix. (2) The WP stays P2 with its reason
  rewritten. Grounds: the rubric's P2 row for a defect that fires wrongly; a candidate list
  that names two non-special points is one. Alternative: P3, since a reader can discard the
  two candidates by hand.

  Next: task (b) first. It is self-contained in `crystallography/satellites.py` with pinned
  test changes. Task (a) changes reader output, so its texts go to Yue before merge.

- **2026-11-20** — implemented, by a ghostshift runner (PR #1721). A phase whose space group
  is an operation list that no tabulated setting names can now be reported and written to a
  CIF. The crystal system is a property of the point group, so the package now reads it from
  the rotations of the operations, in any cell. The fix checks that rule against gemmi on all
  564 tabulated settings, and the two agree on every one. What still needs a tabulated
  setting still raises: a symbol, an IT number, `ext`, a monoclinic unique axis, and the cell
  ties read from the table. The children of this kind state their cell through the parent's,
  so none of them needs those.

  *Done.* `symmetry.crystal_system_of` reads the traces of the proper parts of the distinct
  rotations (1 + 2cos φ is basis-free). `OperatorGroup.crystal_system_str` always uses it.
  `cell_constraints` now reads an operation list through `closest_type` explicitly, so a
  list in unconventional axes still refuses, rather than taking conventional ties from the
  newly answerable system. The `closest_type` refusal no longer says the crystal system is
  undefined; it names it. `gui/symmetry._strain_causes` asked an `OperatorGroup` for
  `laue_str`, which it lacks, so any operation-list phase with a Stephens block crashed
  `held_causes`. It now reads the Laue class off the closest type, or names the operators.

  *Measured.* macOS arm64, this worktree's `[dev]` venv (no jax), on the branch tree before
  the WP-1918 note. Fast selection: 14951 passed, 433 skipped, 32 xfailed. No base run was
  made, so the delta is not measured. The new file adds 11 cases in 7 tests, which ran 3.87 s
  in total on one local run; the slowest is the two report fits, 2.75 s together. The
  related files (`test_magnetic_supercell`, `test_satellites`, `test_operator_list_phase`,
  `test_parent_cell`, `test_magcif`, `test_wyckoff`, `test_magnetic_p1`,
  `test_distortion_candidates` and the new file): 582 passed, before the step-6 review
  fixes. `tests.reader_output`: unchanged. The PNGs `tests/output/wp2221_nio_child.png` and
  `wp2221_pnma_child.png` were looked at: GoF 1.00 on both, and the NiO child's magnetic
  (½ ½ ½) line sits at 22.6° as d = 4.82 Å predicts.

  *Review (step 6).* `/code-review high --fix` found six items. Two were applied: the
  hexagonal k points read off the setting, and one shared proper-rotation helper. Declined:
  filling the GUI symmetry row (a panel change, Yue's call, see below); the refusal
  message's wording for a list that is not a group (only reachable past the schema's
  closure check); the pre-existing `:R` k points (named-group output, a question for
  Mike); and a note that the `laue_str` fix also covers a listed group whose closest type
  resolves, which it does.

  *Generality.* Not dispatched. No `_audit` row was added or changed, and the two
  fallbacks added are definedness conditions, not tuned choices: a setting exists or it
  does not. Settled by Claude under the judge's trigger list in `/wp-handover` step 7; a
  reviewer could read the satellite gate as a fallback chain and dispatch it.

  *Not generalised, deliberately.* `gui/symmetry.group_facts` still returns its error row
  for these children, because its Laue class, point group and Sohncke flag come from the
  closest type. A point-group symbol in unconventional axes has no tabulated spelling, so
  filling those fields would mean a new rule. The error row is the panel's designed state
  for a group it cannot describe, and its text is now accurate. The setting-bound members
  (`hm`, `ext`, `number`, `monoclinic_unique_axis`) still raise; deriving them would mean
  choosing a setting, which is #1330's standardisation route (Mike's PR #1332).

  *Settled by Claude.* (1) The crystal system comes from the operators for every operation
  list, not only as a fallback. Grounds: the trace rule equals gemmi's answer on all 564
  settings, and the closest type has the same point group by construction, so the two
  routes cannot disagree where both exist. One rule beats a rule with an exception
  (DESIGN Rule 5). The alternative was a fallback used only where `closest_type` is `None`.
  (2) The satellite generator decides on its hexagonal points, (⅓, ⅓, 0) and (⅓, ⅓, ½), from
  the tabulated setting, not from the basis-free crystal system. An operation list with no
  tabulated setting in its axes gets none. Grounds: accuracy. In the NiO child's
  2a,a+b,a+c axes, (⅓, ⅓, 0) is no special point, so listing it would rank a k-vector that
  WP-1326's rule never meant. Named groups and lists that resolve are unchanged, and these
  children listed no candidates before, because the report raised. The alternative was the
  rule keyed on the crystal system alone, which would add the two points in the child's own
  axes. This came from the step-6 review; the first draft had taken the alternative.

  *Question for Mike (magnetic path, #1075), not settled here.* On such a child, should the
  generator carry the hexagonal points through the cell transform rather than leave them
  out? A related case predates this WP: a named `:R` setting such as `R -3 m:R` also gets
  (⅓, ⅓, 0) in rhombohedral axes, where it is no special point either.

  *Overlap.* `crystallography/symmetry.py` is also touched by Mike's open PR #1332, in
  `refuse_distortion_modes` (line ~119); this branch edits lines ~330-460 and
  `cell_constraints`. No other open PR of Mike's touches these files.

  Next: none in this WP once the PR merges, apart from the question for Mike, which belongs
  to WP-1326's successor if he wants a change.
- **2026-11-19** — created, from the 2026-11-19 issue triage (PR #1697; issue #1688). A magnetic child
  that rietx itself builds can be fitted and then cannot be reported or written to a CIF.
  Checked against the tree at 7a4a6cd20: the issue's script reproduces, and the nuclear CIF
  writer raises the same error on the same child. No open WP owns it: WP-1326 built the
  satellite analysis and is closed; WP-1327 owns the builder, whose output is a valid group; WP-1918 I-d will
  produce such phases and is pointed here. Next: task 1.
