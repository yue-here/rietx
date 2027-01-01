# WP-1814 — refinable internal geometry: Z-matrix lengths, angles and dihedrals

Milestone: rigid-bodies · Status: ✅ 2026-12-08 — Z-matrix bodies refine their bond lengths, angles and dihedrals with esds; a freed C2–C3 on acridine IX lands where the free-atom control puts it (PR #2082); PointLine deferred with the TOPAS import
Depends on: 1815 (the derived-geometry table its esds are reported through); 1805

## Goal

A rigid body built from a Z-matrix can refine its bond lengths, bond
angles and dihedral angles as ordinary parameters, each with an esd.

## Context

Issue #759 (mustachefeeling, 2026-10-06), section 1, chunk "1814" in its
provisional numbering, kept here. A Z-matrix places each atom of a molecule
from three earlier ones by a bond length r, a bond angle θ and a dihedral
φ. TOPAS refines them (Coelho, *TOPAS-Academic V6 Technical Reference*,
2015, § 10.22.1).

Checked at `138d55dc`: `from_zmatrix` (`crystallography/fragments.py:252`)
takes constant lengths, angles and dihedrals.

The proposal (#759 § 1), taken as the plan on 2026-10-16:

- `RigidBody.zmatrix: list[ZLine]`, each line's `r`, `angle` and `dihedral`
  a `Parameter`; a `PointLine` for a Cartesian template point.
- The map x_i = o + M(cell)⁻¹·Exp(δω)·R₀·(T_i(ζ) − c₀), with **c₀ a constant
  body-frame point frozen at declaration**. Recomputing the centroid as a
  length changes would turn a bond stretch into a shift of every atom.
- ∂x/∂ζ by forward-mode tangent propagation through the placement
  recursion. The reporter checked it against central differences to 8e-11
  on a synthetic triclinic fragment.
- A Z-matrix dihedral is not WP-1808's named-bond torsion. The subtree rule
  is wrong for it in general (line 3's angle off by 0.065 Å per degree on
  the reporter's fragment). A body declaring both on one bond compares the
  two reaches and refuses on a difference.
- Restrained or refined, never both by accident: a restraint on a fixed
  template quantity is refused at compile; on a refined `r` it is that
  parameter's prior.

## Non-goals

- Named-bond torsions (WP-1808, shipped).
- TLS and the TOPAS rigid import (fenced 2026-10-16).
- `PointLine`, a Cartesian template point among the Z-matrix lines (TOPAS's
  `point_for_site`). Its one consumer is the TOPAS rigid import fenced above, and a
  free one duplicates the pose with no refusal designed (Mike's call 2 on #759,
  2026-11-12). Settled by Claude 2026-12-08 under Rule 5, Direction, and that fence;
  it reopens with the import.

## Tasks

- [x] `ZLine` on `RigidBody`, the frozen c₀, and the dot-paths (`PointLine` deferred: Non-goals).
- [x] The tangent-propagation Jacobian; the six placement partials checked against complex step.
- [x] The restrain-or-refine refusals and the torsion-reach refusal.
- [x] Tests: placement partials vs complex step < 1e-12; the map's Jacobian vs FD < 1e-9; a freed C–C on acridine IX (COD 2242872), judged against the free-atom control (the 2026-11-05 bar for this pattern), the published value recorded
- [x] WP-2330's riding-H pair on a Z body (inherited 2026-12-04): `test_a_torsion_that_parts_a_riding_h_from_its_lines_b_is_refused`
- [x] Skill: the routing row for refining a Z-matrix body (a paragraph in `references/numbers.md`, the cheapest place that holds it)
- [x] Theory tab: the section for the Z(ζ) − c₀ equation (parameterisation § Z-matrix bodies), deferred from the refine chunk to the acceptance chunk (a WP that adds physics adds its equation there)

## Acceptance

```sh
.venv/bin/python -m pytest tests/ -k "zmatrix or rigid_bod" -q
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_acceptance_acridine_ix.py -k freed_bond
.venv/bin/python -m ruff check src tests examples
```

## References

- Coelho (2015), *TOPAS-Academic V6 Technical Reference*, § 10.22 (papers-only fence).
- Von Dreele (2019), *Powder Diffr.* 34, S32.
- Issue #759.

## Handover log

### 2026-12-28 — two calls that worked on main and raised here (PR #2187)

Yue's second review of #2187 found two calls that `main` answers and the branch refused. Both work
again. A riding hydrogen in a flat ring, or beside a nitrile, can be given its neutron or X-ray
length where another atom is placed from it and does not move. `check_rigid_bodies` returns its row
after a fit that refined a torsion and a dihedral about one bond in turn.

*Done*
- `set_riding_lengths` places the Z-matrix at the old and the new length, one H at a time, and refuses
  where another line's point moves by more than `RIGID_BODY_DRIFT_TOL`, the 1e-6 Å within which a
  template and its Z-matrix are one geometry. `_moved_by` now only supplies the names for the message.
- `body_misfit._held_about_a_bond` keeps, of the torsions and the dihedrals about one bond, the side the
  fit freed last, or the side the caller's `free=` names. It reads each row with the rows that follow it,
  so a dihedral driven by a tie or a named variable counts.
- The manual and the skill say what to do where `deviations` are small and the fit held a torsion: refine
  it and run the check again. A torsion changes no template bond or angle, so `deviations` barely show it.

*Measured* (macOS arm64, Python 3.12)
- Yue's flat ring: H3 moves 0.153 Å and C4 2e-17 Å. Over 6000 random Z-matrices the placement and the
  reference rule agree on every one. Over 6000 flat ones, the reference rule refused 244 where nothing
  moves. Over these and 20 000 more, rounding moves a point that stays put by at most 3e-12 Å.
- A torsion held 10° from its true value (the chain body of `test_body_misfit.py`): p = 2.9e-176, ΔBIC
  +820, and the largest of `deviations` is 0.19 restraint widths.
- With H3 0.1° out of the ring's plane C4 moves by 2e-4 Å, so that length is still refused.

*Next*
- A dihedral at 180° whose write-back rounds up by one bit reads as −180° and is named as moved, as a
  torsion is on `main`. The fix is one wrapped comparison in both places.

### 2026-12-25 — #2235 merged: the follow-ups to #1665

A stage that frees a Z-matrix length or angle which moves no atom is now refused before it runs, in
one more case. The case is a dummy atom that later lines use only as a direction: its length does not
turn that direction. Such a stage used to run, then return the length with no esd and a
`RIGID_BODY_UNSUPPORTED` warning. The message now names what to hold, including a named variable that
drives the length.

*Landed* (Mike's PR, merge `18e87acbd`)
- `RIGID_BODY_INERT_INTERNAL` reads the exact tangent at the geometry the stage starts from. It judges
  each free column once, so ties, variables and joint fits are covered. In a flat group it also refuses
  an in-plane dummy's length or angle that is used only for dihedrals.
- `_series_paths` builds one `ParameterTable` for a series' three path sets. The GUI's summary uses it too.
- Tests: T1 asserts which lines it covered, and each recovery fit that runs writes its plot.
- The Z-matrix docstrings cite Coelho 2015 with sections. Three restraint docstrings now say 2015 too.

*Checked* (Windows, Python 3.12, `[dev,jax]`, merged onto main `5d53abe52`)
- 17 nearby files with slow rows: 744 passed, 12 skipped. Acridine acceptance: 10 passed.
- Fast suite: 24,499 passed, 391 skipped, 44 xfailed.
- Whole single, joint and series Z-matrix fits equal main's in all but provenance and timing.

*Open*: no work is owed here, and the WP stays closed. Mike's #2187 is still open. It holds the
riding-length refusal and the tests for ties and for a dihedral crossing ±180°. On 2026-12-30 `model/restraints.py` and
`refine.py` moved under it: Mike's #2734 gives the closing contact search the fit's own images. A trial merge of its head
`9e72b5d11c` conflicts in those two files alone, and his #2734 says he resolves them there.

### 2026-12-23 — the misfit check beside the three refine settings (#2187)

The branch now carries main's refine settings (#2464), under which a fit refuses a plan that
never frees a row set to refine. That took away the way three of its tests reached "marked to
refine, held by the fit", and it broke the check itself: on any model with such a row outside
the check's own refits, a cell for one, `check_rigid_bodies` raised. Yue's ruling of
2026-12-15 is unchanged and so is what the warning means.

*Done*
- The state the ruling is about still exists: `set_vary(path, True)` after the fit marks a
  row no fit has refined. The three tests reach it that way, and read the rows the body refit
  refined off its own result instead of its list of globs.
- `body_misfit._fit` holds (`Refinement._pin`) every row set to refine that the refit's globs
  do not name. Without it each of those tests, and a cell set to refine, raises.
- The caller's refined rows are the stages' `freed` lists and the rows the last stage left
  free. A `run_stage` result holds its own stage alone, so a torsion an earlier call of the
  ladder freed was missed and stayed fixed in the refit.
- `test_a_torsion_fixed_at_a_wrong_value_is_no_all_clear` pins what the ruling protects. A
  torsion fixed 10° off the truth: χ² 25 827 for the body against 3 404 released, and the
  check fires. With the torsion refined, 3 418 and silent.

### 2026-12-11 — follow-ups after closing (R2, R6, R8, R11, M23, M31)

The WP stays closed. Six things from the rigid-body audit that #1665 and #2082 left open are
now on a branch, each with a test. A Z-matrix body whose internals fold it onto itself now
gets the same warning as a body folded by a torsion. A riding length on an H that another
Z-matrix line is placed from is refused when that length would move the other atom. Ties,
joint fits and a series that crosses ±180° each have a test on a Z body, and none of them
exposed a bug. The misfit check's body refit now frees only the torsions and internals the
caller's fit refined, as Yue ruled on 2026-12-15 in review of #2187. This entry was written by
a headless runner and brought up to that ruling.

*Done*
- R2 (`4bfd2af3b`). `restraints.body_own_rows` lists a body with a Z-matrix as well as one
  with torsions. `RESTRAINT_BODY_CONTACTS_UNCHECKED` names each internal that moved, as
  "line k (atom) r 1.500 Å → 1.600 Å", and compares dihedrals modulo 360°. A torsion-only
  message is byte-identical to before. The help entry, both `_audit.py` rows, the skill row
  and one sentence in the Theory tab's parameterisation page now say the same.
  Tests: `tests/test_one_sided_restraints.py`, a Z chain folded from 6.204 Å to 0.228 Å
  fires, a moved length counts, and an unmoved Z body is silent. Both were red on
  `6d46fd584`.
- R6 (`c567b5001`). `set_riding_lengths` refuses before any rewrite, naming the H, the line
  and its role ("'H2' is the c of line 3 (C3)"), where the length moves another line's atom.
  The test is `riding._moved_by`: as b always; as c unless that line's b is the H's parent;
  as d unless the parent is that line's b or c. Tests: `tests/test_zmatrix_body.py`,
  three refusals (c, b, and d of a dummy), red on `6d46fd584` (3 failed, 3 passed), and a
  negative control where an H is referenced without its length mattering.
- R8 (`c1fdb0135`). `tests/test_body_misfit.py`: a plain body with one torsion held at 0°
  is silent at stretch 0 and fires naming C0–C6 at stretch 0.3, with the torsion still held.
- R8, the free-set rule (`59132ff0f`). `rigid_body_misfit` reads the body arm's torsions and
  internals off the fit's `StageResult.freed`, for a plain and a Z body alike, and no longer
  reads `vary`. Ruled by Yue (2026-12-15, #2187): a torsion the caller fixed at a wrong value,
  freed by the check, could fit the data and give a false all-clear. Three tests pin it, one on
  a plain body and two on a Z body; all three fail on the old rule.
- R11 (`67a78906c`). The joint refusal test was already on main (#1665,
  `test_the_joint_runner_refuses_a_free_internal_that_parts_a_stand_in`). New:
  `test_a_z_body_in_a_joint_fit_reaches_the_single_patterns_answer`, a dihedral and a
  length, each in a Cu + Mo joint fit and in each pattern alone.
- M23 (`353582ced`). Two internals tied equal, or one at the other + 2°; an internal driven
  by the cell length; a tie that would move a riding H's length, refused at stage start by
  name as a direct freeing is. M24 (an expression) was already pinned.
- M31 (`2ea9fcff7`, `204db687a`). `test_a_series_whose_dihedral_crosses_180_steps_by_the_short_arc`,
  a four-pattern warm series over 172°, 177°, −178°, −173°. Its arc spread is checked against
  the sum of the fit's own steps, not a pinned value: the pin (14.82° ± 0.05°) read 15.39° once
  in a Linux fast-suite run, with every other assertion holding, and passed alone there and in
  a full rerun.

*Settled by Claude*
- R6 refuses only a reference the length moves, not every reference. Grounds: Rule 1 (refuse
  a contradiction, not a shape) and a measurement. Over the ten builder molecules in
  `tests/data` (20 bodies, 146 H), 20 H are referenced 48 times and none of those
  references is moved by the H's length. A blanket refusal would refuse six of the ten
  molecules. The structural rule agrees with a numeric one (r + 0.1 Å, moved atoms at
  1e-9) on every reference.
- R11 judges each single fit by the nested difference, |Δ| < 3·√(σ_single² − σ_joint²), not
  by 1σ_single. Grounds: the joint fit contains each single fit's data, so the two are
  correlated and the difference's esd is the nested one. The length case's Cu fit sits
  0.96 σ_single from the joint, which a 1σ bar would have failed on noise.

*Measured* (macOS arm64, Python 3.12, this worktree's `[dev]` venv)
- R11, dihedral: joint 122.485(60)°, Cu alone 122.545(125)°, Mo alone 122.475(78)°, truth
  122.5°. Length: joint 1.42919(86) Å, Cu 1.43093(180) Å, Mo 1.42893(112) Å, truth 1.43 Å. No
  diagnostic on either joint fit.
- M23: a tied column matches central differences to 1.9e-9 (equal) and 1.8e-9 (affine); the
  fits land at 118.980(60)° and 117.967(60)°, each within 3σ of truth, the tie exact. The
  cell-driven column matches to 1.2e-6 at h = 1e-5 (falling as h², as the untied column
  does), against a 2.6e-3 share the tie adds. That column comes from the peak chain, which
  decodes through C, so blanking `_column_extras` leaves the test green: it checks
  exactness, not the gate.
- M31: 172.198(167)°, 176.850(164)°, −178.061(161)°, −172.981(158)°; steps 4.65°, 5.09°,
  5.08°; arc spread 14.82° (their sum). With the dihedral set withheld from the step builder,
  the middle step reads −354.9° and the test fails; with `_arc_spread` blind to the period it
  fails too.
- Per file: `test_zmatrix_body.py` 43 passed, `test_one_sided_restraints.py` 24,
  `test_body_misfit.py` 27, `test_riding_h.py` 8, `test_body_torsions.py` 18;
  `test_audit_table.py`, `test_help.py`, `test_docs_consistency.py` and `test_skill.py`
  325 passed, 1 skipped. Ruff clean; `tests.audit_delta` two rows changed, none added;
  `tests.reader_output` unchanged; Vale 0 errors and no warning on a line this branch wrote.
- A Linux machine (x86-64, Python 3.12.14, `[dev,jax]`), `-n 8 --dist loadgroup`. Slow at
  `a2edab6e9`: 1006 passed, 20 skipped, 20 xfailed, 1 xpassed, 0 failed (junit 1047 tests).
  Fast at `204db687a`: 17975 passed, 343 skipped, 31 xfailed, 0 failed (junit 18349 tests);
  at `a2edab6e9` the same total with M31's pin the one failure.

*Generality*: two `_audit.py` rows changed in their evidence and response, none added; the
`generality-review` agent judged them (report in the PR body).

*Next*
- The builder's d fallback over earlier atoms could in principle choose an H whose length
  moves the line it places; none did among 20 bodies. If one does, R6 now refuses it by name.

### 2026-12-08 — acceptance on acridine; closed (PR #2082)

A rigid body built as a Z-matrix now has its acceptance on real data. On acridine form IX,
the molecule as a Z-matrix with one bond length free reports that bond where a fit with
every atom free puts it: C2–C3 1.4154(113) Å against 1.4206(162) Å, 0.44 esds of the
difference. Started 0.3 Å long, the length comes back to the same value. The Theory tab now
carries the placement equation and the map, and the skill tells an agent how to quote a bond
inside a body. `PointLine` is deferred with the TOPAS rigid import it would serve, so the WP
closes. This entry was written by a ghostshift runner.

*Done*
- `### Inherited` emptied. The two 1813 entries were answered in the 2026-12-01 entries. The
  2330 entry landed as `test_a_torsion_that_parts_a_riding_h_from_its_lines_b_is_refused`
  (`tests/test_zmatrix_body.py`): a torsion turning C3 and not its riding H is refused
  naming both, and with the H in `moves` a 120° turn keeps each C3–H at the H line's `r`.
- The acceptance, two slow rows in `tests/test_acceptance_acridine_ix.py` (group
  `acridine-ix`), each with a matrix row in `tests/validation_matrix.py`. The body is
  `zmatrix_body_from_atoms` over `ZTREE`, which leaves out C3–C4, C6–C7 and C5–C12, so C3 is
  a leaf on C2 and the free length moves C3 and H3 alone. Asserted: the Hausman ratio against
  the module's `free_control` fixture (bar `CONTROL_BOUND`, 4); the C2–C3 geometry row equals
  the internal and its esd; the closure C3–C4 carries an esd and C5–C11 has none; the
  stretched start lands within `START_TOL_ANG` of the deposited one. `_fit` takes `free=`.
  Record table: `tests/output/acridine_ix_zmatrix_table.md`; plots
  `acridine_ix_real_zmatrix_c2c3_free*.png`, looked at (the fit matches the rigid body's).
- Theory tab: parameterisation § Z-matrix bodies, equations `par-zmatrix-place` (source
  `fragments.zmatrix_points`) and `par-zmatrix` (source `params.bodies.ZMatrixMap`). The
  bond angle is ϑ there, since bold θ is the body's rotation. The three Z-matrix help entries
  anchor at the section, and the `rigid_bodies` feature claims the heading.
- Skill: one paragraph in `references/numbers.md` ("A bond inside a rigid body has no esd
  until the body refines it"), copies re-synced.
- `/code-review high --fix` found five things and fixed them in one commit: a dot-path with
  index letters on the Theory tab that `test_parameter_dot_paths_resolve` refused;
  `RigidBody.zmatrix_origin` still in `tests/api_surface_deferred.txt`; two refusal clauses
  that read differently from the code (a dihedral on a line whose *angle* is 0° or 180°; a
  dihedral and a free torsion about one bond are refused whatever each moves); the acceptance
  command did not select the acridine rows (now added).

*Settled by Claude* (checked blind by the `decision-check` agent, which picked the same in all three)
- The acridine bar is the free-atom control, not the published esd the task line named.
  Grounds: Yue's 2026-11-05 ruling for this pattern (WP-1806) and Rule 2; the deposit is a
  TOPAS fit under 12 restraints the CIF does not list. The alternative, asserting
  |r − 1.41| ≤ 0.02, compares with another model's answer under an unknown protocol. The
  deposit's row is in the record table (0.27 of its esd).
- The skill guidance is a paragraph in `references/numbers.md`, not a routing row in
  `SKILL.md`. Grounds: CLAUDE.md's cheapest-place rule (WP-1338); the trap is keyed on a name
  the agent holds, a `None` esd on a geometry row, and the body is over its budget.
- `PointLine` is deferred to Non-goals and the WP closes. Grounds: Rule 5, Direction, and
  Yue's 2026-10-16 fence on the TOPAS rigid import, its only consumer. The alternative was to
  keep the WP open on Mike's unanswered call 2 on #759.

*Measured* (macOS arm64, Python 3.12, this worktree's `[dev]` venv)
- Fast suite (`-m "not slow"`, `-n auto --dist loadgroup`): 17 332 passed, 497 skipped,
  31 xfailed, 1 failed in 13:42. The one failure was `test_the_wp_index_is_the_generators_output`,
  from this entry's Status edit made before the index was regenerated; it passes on the
  committed tree. The fast selection gains one test (the 2330 Z case, 0.03 s); the two
  acridine rows are `slow`.
- The two acridine rows: 2 passed in 240 s, alone. The Z fits took 31 s and 44 s by probe;
  the control 9 s.
- Lint as CI runs it: ruff, the tutorials' format, Vale 0 errors (no warning in the new
  section), `skill_caps` +602 B on `numbers.md` (20 085 B left), `audit_delta` no change,
  `rulebook_limits` and `code_references` clean. `tests.reader_output` exits 0.
- `test_validation_matrix.py`, `test_help.py` and `test_docs_consistency.py`: 1382 passed,
  1 skipped. Sphinx `-W` built clean.
- The full suite did not run: the change adds tests, docs and two help anchors, and moves no
  measured number (`tests/CLAUDE.md` § Running).

*Generality*: no `_audit.py` change and no new heuristic, so the judge was not dispatched.

*Next*
- Nothing remains in this WP. Issue #759 stays open while WP-1816, which also cites it, is
  open; the PR carries no closing keyword. Mike's call 2 there (`PointLine`) is answered by
  the deferral above, and the reply on #759 goes out only in a batch Yue approves.

### 2026-12-07 — #1665 merged (C2b)

PR #1665 merged on 2026-12-06 as `84985fe12`, after six review rounds. Z-matrix bodies
now refine their bond lengths, angles and dihedrals on `main`, with every stage-start
refusal. The WP stays 🔄: acceptance on acridine, the skill row, the Theory-tab section and
task 1's `PointLine` remain. This entry was written by a ghostshift runner in the
close-only PR #2061.

*Done in rounds 5 and 6.* The joint fit's `refuse_free_internals(joint=True)` call moved
from `params/multi.py` into `joint.py`, beside `refuse_partial_turns`, with a call-site test.
The GUI dist was rebuilt and matched the committed one byte for byte.

*Open, not blocking.* The `dihedral_paths` row in `_audit.py` says "ruled" where Claude
settled it. The follow-up on `RIGID_BODY_INERT_INTERNAL` at the anchor line and round 1's five follow-ups stand.
Issue #759 stays open while the WP is.

*Next.* The Inherited item from WP-2330 is now unblocked, since `riding_parents` answers a
Z-matrix body by the H line's `b` on `main`: add its Z-matrix case to WP-2330's test pair.
Then the acceptance chunk: the acridine C–C within its published esd, the Theory-tab
section and the skill row.

### 2026-12-03 — review round 3 (Yue on #1665)

*Ruled by Yue, 2026-12-02: the stored form accepted as built.* Each Z-matrix
line names its atom by the atom's label. The fields are `RigidBody.zmatrix` and
`RigidBody.zmatrix_origin`. The refinable paths are
`phases.i.rigid_bodies.b.zmatrix.k.r`, `.angle` and `.dihedral`. Nothing in the
code changes.

Round 3's other items: the stand-in refusal reads **C**'s coefficients (it read
`_reach`'s 0/1 pattern, so a tie of slope 2 or 0.5 passed), with the slope cases
in the test; `SeriesResult.dihedral_paths` moved from `OTHER_RECORD_FIELDS` to a
tier-1 row beside `angle_paths`; the release fragment says schema 0.63 and
1.13.0; the skill-page copies were re-synced after the merge of `main`.
Follow-up, ours: `RIGID_BODY_INERT_INTERNAL` reads the tangent at the anchor, so
a direction dummy's `r` is refused at stage start (Yue's answer to question 1).

### 2026-12-01 — main merged; the two inherited entries answered

`origin/main` (08a259d3, with 1813's #1610) is merged. The one conflict was
`src/rietx/crystallography/fragments.py`, two constant blocks after
`COLLINEAR_TOL`: both stay (1813's `_DUMMY_ADVICE`, this WP's `ZMATRIX_R_FLOOR`
and `ZMATRIX_ANGLE_EDGE`). The answers to the two `### Inherited` entries, from
the code as it stands:

- *`refs=` in `to_zmatrix`*: **no, this WP never calls `to_zmatrix`.** Nothing
  in `src/` outside `fragments.py` does (`grep -rn to_zmatrix src`), so a
  caller's `refs=` has no path into a body. A body's references are its
  `ZLine.b`, `.c`, `.d` (`schemas/structure.py:799-828`), and they come from
  one of two places. `add_body(zmatrix=...)` takes them as the caller wrote
  them (`crystallography/bodies.py:299-304`; they are the `refs` of
  `zmatrix_points`, `ZLine.refs()`). `zmatrix_body_from_atoms` chooses them from
  the caller's bond `tree`, not by 1813's chooser: b is the atom's parent in the
  tree (`bodies.py:222`), c is b's parent (`bodies.py:228`), and d is the first
  earlier atom (parent of c, then b's neighbours, then the rest) whose b, c, d
  sine clears `COLLINEAR_TOL` (`bodies.py:235-238`). So a refined dihedral is a
  torsion about a bond whenever the tree and the geometry allow it, which is the
  second option of the inherited entry, kept in the body builder and not in
  `to_zmatrix`. The gap is narrow and is a design choice the code does not
  settle: `to_zmatrix`'s default lines (not a bond chain) are not accepted by
  `add_body` as they stand (it validates `ZLine` records, not 1813's tuples), so
  feeding an exported Z-matrix back as a refinable body is a manual step whose
  esds are about whichever refs the writer chose. Decided in the next entry.
- *An angle at 0° or 180° over a collinear triple*: **refused, never refined.**
  A free angle on a line whose reference triple is collinear raises
  `RIGID_BODY_COLLINEAR_ANGLE` at stage start (`params/vector.py:5016-5022`; the
  lines are found at the anchor by `ZMatrixMap.on_line`,
  `params/bodies.py:206-208`), and a free dihedral on a line at exactly 0° or
  180° raises `RIGID_BODY_INERT_DIHEDRAL` (`params/vector.py:5011-5015`). The
  test is `tests/test_zmatrix_body.py:446`
  (`test_an_inert_dihedral_and_a_pinned_angle_are_refused`: line 4 of `BENT`
  sits over the collinear C3, C0, C1 and both refusals fire). The inherited
  entry's alternative, taking d by the best-sine rule, is what
  `zmatrix_body_from_atoms` already does (`bodies.py:235-238`), so a body built
  from atoms has such a line only when no earlier atom opens the triple. The
  box (`params/vector.py:2131-2138`) is for the other case, an angle strictly
  inside (0, 180) at the anchor, which is kept `ZMATRIX_ANGLE_EDGE` from the
  ends.
- *Decided (Michael, 2026-12-01)*: `add_body` does not take `to_zmatrix`'s
  lines, and 1813's chooser stays as it is. The two choosers do two jobs.
  `to_zmatrix` writes geometry and picks references for conditioning, so its
  round trip is exact; a refinable internal is read as a bond length, bond
  angle or torsion with its esd (this WP's Priority line), so its references
  come from the bond tree the caller declares. Which ring bond the tree leaves
  out decides what a refined internal moves, and no data settles that, so it
  stays the caller's (Rule 1, third kind). `to_zmatrix`'s docstring now names
  the misuse (refining its lines) and points to `zmatrix_body_from_atoms`
  (Rule 4, a new API's likeliest misuse). Not built: a `Fragment` plus a tree
  giving `ZLine`s for `add_body(zmatrix=...)`, for a molecule the phase does
  not hold yet (XYZ, or SMILES once #1617's extra lands). That is the tree
  walk in `zmatrix_body_from_atoms` factored out, and it waits for a case
  that needs it (Rule 5, Direction); this WP's acceptance case, acridine from
  its CIF, has its atoms in the phase.

Checks: see the PR comment of this date.

### 2026-11-18 — a restraint on a Z-matrix body is not reported

C1 (#1510) merged with the maintainer's ruling, a warning that keeps the
row, so this chunk now meets it: `_fixed_body_findings` returns nothing for a
body with a Z-matrix, whose lines' lengths, angles and dihedrals can change
any quantity a restraint over its atoms measures (the design review's M20,
"Z bodies: no structural refusal"). The third task is complete with it.

- *Done*: the guard in `model.restraints._fixed_body_findings`; its
  docstring, the `help.py` entry, the audit row's evidence and the skill's
  diagnostics row say so; one line in the release-note fragment. C1's tests
  renamed from refuse to warn (the maintainer's #1510 round 2, follow-up 2):
  `tests/test_restraint_body_warning.py`, `_warned`,
  `test_the_rule_warns_on_exactly_what_the_body_holds_fixed`.
- *Measured*: a bond (line 1's r) and an angle (line 2's angle) restraint on
  #759's branched fragment as a Z body raise nothing; the same restraints on
  the same template with the Z-matrix dropped warn. With the guard removed
  both cases fail.
- *Next*: unchanged, the acceptance chunk (T7, T8) and the routing row.

### 2026-11-17 — Z-matrix bodies refine

A body built from a Z-matrix now refines its bond lengths, angles and
dihedrals as ordinary parameters with esds, and a stage refuses at its start
every free internal the construction cannot carry.

- *Done*: `ZLine` and `RigidBody.zmatrix`/`zmatrix_origin` (c₀, frozen at
  declaration; `template` is the record Z(ζ) − c₀, checked at construction);
  the paths `phases.i.rigid_bodies.b.zmatrix.k.{r,angle,dihedral}`, absolute
  entries boxed to r ≥ 0 and the angle in [0, 180]; the block reads the
  internals after the twists and seeds `zmatrix_points`' tangent into the
  torsion loop, with a traced twin; an unboxed dihedral wraps at commit; the
  write-back stores the internals, then the template.  Stage-start refusals
  (`ParameterTable.refuse_free_internals`, beside `refuse_partial_turns`):
  `RIGID_BODY_TORSION_REACH`, `RIGID_BODY_INERT_DIHEDRAL`,
  `RIGID_BODY_RIDING_INTERNAL`, `RIGID_BODY_LINEAR_BEND`,
  `RIGID_BODY_NOT_INVARIANT` for a site body, an angle over a collinear
  triple, and an internal that moves only dummies.  Builders:
  `add_body(zmatrix=)` and `zmatrix_body_from_atoms(..., tree=)`.  A riding
  H on a Z body rides on its line's b.  The misfit check's body arm frees the
  internals the model frees.  A series compares the dihedrals modulo 360°
  (`SeriesResult.dihedral_paths`).  Task 2's block half; task 1 lacks
  `PointLine`, which waits on the maintainer (the review asks to defer it).
- *Measured* (`tests/test_zmatrix_body.py`, numpy, arm64 macOS, a dev venv):
  σ of each line's own bond, angle and torsion equals σ of its internal to
  1e-9 relative through the real table; the composed block against central
  differences under 1e-9 at three states (two chained torsions, a turned
  anchor, triclinic), its reach covering every nonzero at 20; a planted
  r 1.51 → 1.56 Å and a dihedral across ±180° recovered on a simulated
  pattern.  An expression tie on an internal is refused by `add_derived`
  (declaration order).
- *Gotcha*: the numpy fit's columns come from `_peak_chain_column`, which
  decodes through the block, so a wrong Z tangent moves the esds and the
  geometry table, not the fit: test the esds, never only a recovery.
- *Next*: the acceptance chunk (T7 simulated acridine, T8 the real-data
  record against WP-1806 Part 2's free-atom control) and the skill's routing
  row; the restraint rule on bodies with no Z-matrix is #1510.

### 2026-11-19 — review round 1 (Yue on #1665)

- *Done*: the box of a refined internal stops short of what `zmatrix_points`
  refuses mid-solve (a length at 0 raises, and an angle at 0° or 180° makes a
  later line's reference triple collinear): `ZMATRIX_R_FLOOR` (1e-6 Å) and
  `ZMATRIX_ANGLE_EDGE` (the angle whose sine is twice `COLLINEAR_TOL`), an
  anchor already past one keeping its own value in the box; `zmatrix_body_from_atoms`
  reads 0° for the dihedral of an exactly linear group instead of 0/0; the
  misfit check's body arm frees a Z body's torsions only where `vary` is set,
  as it does the internals; the two stage-start refusals without a code
  now carry `RIGID_BODY_COLLINEAR_ANGLE` and `RIGID_BODY_INERT_INTERNAL`; the
  theory page's "a distance has no esd" qualified for a Z body.
- *Next*: unchanged, the acceptance chunk (T7, T8), the routing row and the
  Theory-tab section (Tasks).

- **2026-11-24** — repair, by a ghostshift runner, PR #1817. The session-start hook
  flagged this WP because a `WP-1814:` commit of 2026-11-13 was newer than the last entry
  (2026-11-09). The entry below reconstructs it from `git log` and the two merged PRs. No
  task is ticked, because each merge did half of a task. The Status line was left as it
  was. Its words "chunk C1 … is on branch `wp1814/c1-restrain-or-refine`" are stale:
  C1 merged on 2026-11-17. Mike's PR #1665 (C2b, Z-matrix bodies refine their internals)
  is open and in flight, so it is not recorded here. *Next*: #1665's review under
  `/pr-review`.

- **2026-11-13** (reconstructed post hoc) — Both 2026-11-09 chunks are on `main`. The
  placement and its exact tangent merged as PR #1509 on 2026-11-12. Chunk C1 merged as PR
  #1510 on 2026-11-17, carrying commit `1269d900` of 2026-11-13. That commit applies Yue's
  ruling of 2026-11-13 on #1510's two questions. (b): warn and keep the row, so
  `RESTRAINT_ON_FIXED_BODY_GEOMETRY` became a `level="warning"` diagnostic on
  `CompiledRestraints.findings`, carried to `result.diagnostics`, with no
  `RestraintRefused` raise. (a): the structural reading. The commit also updates the audit
  row (tier 1, ambiguity 3, response warning), the skill's diagnostics row in all three
  copies, `help.py` and the suggestion, which gains a fourth way out: keep the row. It
  rewrote the 2026-11-09 C1 entry below in place to say so, and added no dated entry,
  which is what the hook flagged. The commits do not record #1510's merge gate.

### 2026-11-09 — the placement and its exact tangent

A Z-matrix can now be differentiated exactly: `fragments.zmatrix_points`
places every line, dummies included, and returns ∂(positions)/∂(internals)
in closed form, per Å and per degree, so a later chunk can hand those
columns to the rigid-body block without a finite difference anywhere.
`from_zmatrix` places through it with its signature and results unchanged.
Nothing refines yet: no schema, table, block or reader change.

- *Done*: `zmatrix_points(refs, values, *, tangents=False, names=None)`, the
  six placement partials in closed form (`_place_partials`) chained forward
  line by line into an (m, n, 3) tangent in the twist tangents' layout
  (columns line by line, r, angle, dihedral); `zmatrix_reach(refs)`, the
  lines each line's internals can move, read off the references (a covering
  pattern). Task 2's placement half; its block half (seeding the columns
  into `body_tangents` after the twists) is the table chunk's.
- *Measured* (`tests/test_fragments.py`, numpy, arm64 macOS, a dev
  venv): the six partials against complex step, worst 3.6e-15 on
  100 draws; the whole-template tangent against complex step, worst
  7.8e-16, 4.7e-16 and 1.9e-15 of max|J| on a branched 8-atom fragment, a
  dummy with two 180° lines and acridine (COD 2242872, 23 atoms, 63
  internals), each at the anchor and 50 random states; the tangent takes
  about 2 ms on acridine. Old against new `from_zmatrix`: bit-identical
  positions on 241 random Z-matrices and identical refusal text on 62.
- *Gotcha*: at an angle of exactly 0° or 180° the position ignores the
  dihedral, but the angle's column is the one-sided derivative into
  [0, 180], which needs an open reference triple; over a collinear one no
  other angle is admissible and the column is zero. A free angle that
  reaches 180° in a fit therefore keeps a nonzero column when its triple
  is open, and has none over a collinear one.
- *Next*: the table chunk (schema, paths, block, write-back, every
  stage-start refusal), after #1388 merges; the restraint refusal on bodies
  with no Z-matrix is its own chunk.

- **2026-11-09** — A restraint can no longer sit on geometry a rigid body
  holds fixed without anyone noticing. A bond, angle, torsion or planarity
  restraint whose atoms all lie in one copy of one body, where no declared
  torsion turns some of those atoms and not the others, used to compile into a
  constant row that restrained nothing; the compile now warns with
  `RESTRAINT_ON_FIXED_BODY_GEOMETRY` (first built as a refusal, ruled a warning, see below), naming the restraint, its atoms and the
  body. This is the first half of the third task (chunk C1 of the adjudicated
  design); the half for Z-matrix bodies and the torsion-reach refusal come
  with the Z-matrix itself.
  *Done*: the set rule in `model.restraints._fixed_body_findings`,
  called from `resolve_phase_restraints` per restraint after its images are
  frozen, returned as a warning `Diagnostic` on `CompiledRestraints.findings`
  and carried to `result.diagnostics` (built first as a `RestraintRefused`
  error, changed on the ruling below); `help.py` entry; `_audit` rows for the
  code (tier 1, ambiguity 3, response warning), its suggestion and
  `_SAME_IMAGE_TOL`.
  The rule reads the declared torsions, never `vary`: read off `vary` it
  would report every restraint in a stage that holds the internals. One
  copy means one frozen image (R, t + n) shared by every entry. Tether and
  anti-bump rows are not checked. *Measured*: over all 546 bonds, angles and
  torsions of a generic seven-atom body with a chained torsion, the rule
  reports the 45 that stay put (within 1e-13, Å or degrees) when every
  torsion twists and the pose and cell move, and no other; the other 501
  moved by at least 0.021.
  `tests/test_restraint_body_refusal.py`, 18 tests; with the rule removed
  10 fail, and with the torsion test loosened to "turns any of them" 2 fail.
  *Ruled by Yue 2026-11-13*: warn, keep the row. The refusal became
  `level="warning"` (audit row tier 1, ambiguity 3, response `warning`), the
  row stays in the fit and the finding reaches `result.diagnostics`; the one
  dissenter, a refiner keeping a restraint set across a with-body and a
  without-body comparison, is why. The scope is the structural reading (the
  declared torsions decide, on bodies with no Z-matrix, none on a Z-matrix
  body), settled on the held-parameter precedent: rietx accepts a constant row
  of a held parameter everywhere else. *Next*: chunk C2a (placement and tangents), then
  C2b (Z-matrix bodies) after C2a and #1388.

- **2026-10-16** — created, from the 2026-10-16 issue triage (issue #759),
  behind WP-1815 as the maintainer decided. Checked against the tree at
  `138d55dc`: `from_zmatrix` takes constants. No open WP owns it: WP-1808
  names it as a non-goal and is closed. Next: wait for WP-1815.
