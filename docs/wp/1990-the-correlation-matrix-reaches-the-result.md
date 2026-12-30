# WP-1990 — the correlation matrix reaches the result

Milestone: unscheduled · Status: 🔄 2026-12-30 — both of #1075's answers built, waiting for Mike (draft PR #2732): a series can skip its moment intervals, and two moments the data cannot separate have no ρ. The matrix is on the result and can be written to a file (PR #1475), and a history step gives its fit's esds, findings and files (PRs #2590 and #2615). The strain-surface band and zincite's width columns are left
Track: Render what the fit already knows
Depends on: 1318 soft (the strain-surface band only, issue #1624)
Priority: P3 2026-12-28 — the matrix has landed and gives no ρ where nothing measured it, bar one lab standard's three width parameters; that and a band on one figure are left

## Goal

A `RefinementResult` carries the full parameter correlation matrix with its
paths, a caller can export it in one call, and the `HIGH_CORRELATION_OMITTED`
suggestion points at a field that exists. (*2026-12-28:* WP-2004 has since
removed the `HIGH_CORRELATION_OMITTED` and `FLAT_DIRECTION_OMITTED` rows, so no
suggestion is left to correct.)

## Context

Issue #992 (mustachefeeling, 2026-10-15). TOPAS writes the normalised
correlation matrix on request (`C_matrix_normalized`); rietx computes the
full P×P matrix on every fit and keeps five pairs.

What the tree holds, checked at `138d55dc`:

- The solver forms ρ from the final undamped Jacobian:
  `LSQOutcome.correlation` (`optimize/least_squares.py`, field at line 212),
  sign-corrected for decreasing transforms at line 399, so it is already
  quoted against the user-facing paths.
- `Refinement` holds the covariance privately (`_answer_covariance`,
  `refine.py`).
- `Identifiability` (`schemas/results.py:292`) has `top_correlations`,
  `soft_modes` and `exchangeability`, and no matrix field.
  `top_correlations` is cut at `TOP_CORRELATIONS_K = 5`
  (`optimize/identifiability.py:51`).
- **The defect**: the `HIGH_CORRELATION_OMITTED` row's suggestion
  (`schemas/results.py`, built in the cap at line ~1219) reads
  "result.identifiability carries the full correlation matrix and
  top_correlations list". The first half names nothing. This is the root
  CLAUDE.md's "a message that names its discriminator makes the same claim"
  rule (WP-1076, WP-1118): either this WP makes the sentence true, or the
  sentence changes.
- A joint multi-histogram fit runs no parameter-space screens yet
  (`multi.py`), so the field stays `None` there and means "not measured".
- **Superseded in part, 2026-11-08 (checked at `63d7c120`):** since
  WP-2050 the `HIGH_CORRELATION` guard no longer reads
  `LSQOutcome.correlation` verbatim in a single fit. `check_guards`
  (`strategy/staged.py`) projects out every direction the Jacobian cannot
  resolve (`statistics.resolved_correlation`), so a pair with one
  unresolved member is `nan` and the resolved pairs can differ from the
  solver's. The field carries **that** matrix, the one the guard and
  `top_correlations` read, which is this WP's own reason for choosing ρ; it
  equals `LSQOutcome.correlation` wherever nothing is unresolved, and an
  undetermined pair is `None` rather than a number. Line numbers above have
  drifted (`LSQOutcome.correlation` at 216, `Identifiability` at 353, the
  suggestion in `_cap_one_code`), the facts not.
- The tier of each rule this WP adds: none. The field carries a statistic
  (ρ, arithmetic, tier 1) the fit already computes, and the export is a
  call the caller makes; no flag, threshold or automatic action is added or
  moved.

Why ρ and not the covariance or JᵀWJ, per the issue: ρ is unitless, χ²_red
and the Bérar–Lelann factor cancel in it, and it is the matrix the
`HIGH_CORRELATION` guard reads, so a view and the diagnostics cannot
disagree.

### Inherited

- **2026-11-21, issue triage (#1624 item 2): a second consumer, the strain surface's
  confidence band.** WP-1318 (PR #1620) draws the Stephens strain surface
  (`rx.viz.plot_strain_surface` over `crystallography.stephens.directional_sigma2`) with no
  band. ε²(u) is linear in the S_HKL coefficients, so its variance in direction u is
  mᵀ·Cov_S·m, with m the monomials at B⁻¹u and Cov_S = B_L·Cov_θ·B_Lᵀ over the Laue basis of
  the `phases.i.microstrain.dof.k` entries. That needs the off-diagonal block, which a result
  does not carry today (`top_correlations` keeps five pairs). A diagonal shortcut is wrong in
  both directions (root CLAUDE.md, WP-1072), and WP-1318 declined it. This WP's ρ with the
  rows' own esds gives Cov_θ = D·ρ·D, so the band can be built on this field once it exists.
  WP-1318 closes with #1620, so the band is folded here as this field's first consumer: a
  task drawing it on `plot_strain_surface`, after #1620 merges, with the out-of-cone region
  handled as the figure handles it today. Both functions landed with WP-1318's close on
  2026-12-23.

- **2026-12-22, WP-2406: the covariance of a fit drawn again from its node.** The GUI now draws the
  step that Make current, ⌘Z or Accept lands on. A node keeps each parameter's esd and no
  covariance, so `Refinement._recompute_answer` leaves `_answer_covariance` empty. The refined CIF,
  the phase fractions, the result JSON and the HTML report are refused there
  (`GuiSession._need_own_fit`) until the person refines from the step. That adds a step and may
  move values. No open WP owns the GUI's exports, and this one's first task weighs storing the
  matrix, so the alternative of rebuilding it is folded here.

## Non-goals

- The GUI Correlations view (heatmap, threshold filter, click-to-select in
  Params). #992 asks for it as a second WP on this one's field; it is filed
  when this lands, or folded here if the maintainer decides one WP.
  *2026-12-28:* the field has landed and no WP owns the view, so #992 stays open.
- Any change to what `HIGH_CORRELATION` fires on (WP-1460 owns its
  per-pair duplication).

## Tasks

- [x] Decide storage: on the final answer only, or on every history node.
  Measure first: the packed lower triangle of P = 300 is ~45k floats, and a
  history node is ~10 kB today (root CLAUDE.md § Conventions).
  **Decided 2026-11-08: the final answer only** (`RefinementResult`, never a
  `HistoryNode`). Measured on the five-stage LaB6 fit of
  `tests/test_high_correlation_dedup.py` (P = 15 at the answer, 4750
  points; `.venv` `[dev]`, macOS arm64): a node is 5.7-8.5 kB of JSON
  (median 7.8 kB), the result 481 kB. The packed triangle, diagonal
  included, is 2.3 kB at P = 15, 9.3 kB at P = 30, 102 kB at P = 100 and
  922 kB at P = 300 (45 150 floats). On a node that is +30 % at P = 15,
  ×2 at P = 30 and ×120 at P = 300, on every stage of every plan; on the
  result it is 0.5 % at P = 15 and comparable to the curves the result
  already carries at P = 300. A node stores state, not curves, and the
  matrix is evidence about one answer, which is what the result is.
- [x] Rebuild the covariance of a node from one Jacobian at its restored values, with no step taken
  and nothing stored, and lift the export refusal of WP-2406 for the files it makes true. Check
  that the rebuilt esds match the ones the fit recorded, with held parameters, parameters at a
  bound and tied ones included. The windows a stage started from differ from a replay's, so measure
  the gap first. The HTML report is refused for another reason: a node does not say which channels
  its Rwp counted. Done 2026-12-23 (§ Handover log).
- [x] `Identifiability.correlation` (paths in table order, packed lower
  triangle), `None` where not measured; `SCHEMA_VERSION` bump under WP-1117.
  Landed as a `CorrelationMatrix` (`paths`, `lower`; `matrix()`, `rho()`,
  `from_square()`), filled from `GuardReport.measured_correlation`; the
  schema version was unreleased, so it is an "Also in" entry, not a new
  number (under 0.64 in `docs/contracts/schema.md`; 1.14.0 shipped 0.63
  without the field).
- [x] An export: a labelled table and a CSV writer beside the existing
  exports. `rietx.io.exporters.correlation_table_csv` /
  `write_correlation_table` and `Refinement.write_correlation_table`; not
  re-exported at the top level, which would have grown the skill's `api.md`.
- [x] ~~The text FitReport's printed block, if the maintainer wants it on by
  default: rows with at least one off-diagonal |ρ| over the guard only.~~
  No block (Yue, 2026-11-17): it would restate the `HIGH_CORRELATION`
  findings beside it. Nothing to build.
- [x] Correct the `HIGH_CORRELATION_OMITTED` suggestion to name the new
  field, with a test that the named attribute exists.
  The suggestion (shared with `FLAT_DIRECTION_OMITTED`) now names
  `result.identifiability.correlation` and `.top_correlations`; the test
  resolves every `result.…` name it quotes through the declared fields, and
  failed on the old text. Its clause saying a joint fit carries neither went
  with the 2026-11-17 ruling (`9d32fe7e0`).
  *2026-12-28:* both rows are gone from `main`. WP-2004 replaced them with one plain
  line at the end of the printed list, which counts the rest and names
  `result.diagnostics` (`schemas.results._cap_pairs`). The test now checks that line
  (`test_the_line_counting_the_rest_names_a_field_that_exists`).
- [x] Tests (round-trip, the field equal to `LSQOutcome.correlation`, the
  joint fit's matrix)
  `tests/test_correlation_matrix.py` (11), plus the joint matrix and each
  view's block asserted on the fit `tests/test_joint_report.py` already runs,
  and the resolved joint matrix on brucite in `tests/test_suite_alarms.py`
  (slow).
- [x] Skill: the reference row for `HIGH_CORRELATION_OMITTED` names the
  field, or "none" if the package's own suggestion now carries it
  The row names the field and its `None`, since the suggestion prints only
  past ten pairs.
  *2026-12-28:* that row went with its code (WP-2004). The `HIGH_CORRELATION` row of
  `references/diagnostics.md` names the field and its `None` now.
- [x] **A Pawley fit's matrix, resolved.** It is the solver's own today: `measure_screens`
  (`strategy/staged.py`) skips `resolved_correlation` where `outcome.n_aux` is set. Resolve
  it on the full Jacobian with its intensity columns. In the same change, blank the pairs
  inside one discarded direction. Show brucite's `HIGH_CORRELATION` rows before and after,
  since some can go (round 4 of PR #1475). The limit: `_pair_degenerate_moments`
  (`report/magnetic.py`) finds a pair of moments by both esds being absent in
  `top_correlations`, and gives their determined quadrature sum. So that report has to keep
  its pair, and not every pair with two absent esds may be blanked. How is Mike's call.
  *Done 2026-12-28.* The solve reads it against its own whole matrix (`LSQOutcome.resolved`). A pair with
  no esd on one side is `None` on the result (`staged.quoted_correlation`). A pair holding a moment
  keeps its number until Mike rules.
- [x] **ρ is `None` where its parameter's esd is withheld**: a cell put back after the last
  solve (`StageResult.cell_reset`), and a Stephens coefficient whose esd a floor sets
  (`STEPHENS_ESD_UNAVAILABLE`). Both keep a number today, and `CorrelationMatrix`'s docstring
  and `reference/exports.md` say so. Settled in round 5 of PR #1475 under Design Rule 4: a
  person who reads the CSV never sees the manual's caveat. Show the `HIGH_CORRELATION` rows
  before and after.
  *Done 2026-12-28*, in single, joint and reopened fits (`staged.answer_correlation`).
- [x] **The export's refusal names every case.** `io.exporters._correlation_of` lists fewer than
  two free parameters, no correlation formed, and `rietx.replay`. A reopened step whose esds
  do not match the recorded ones has no matrix either. A clause such as "or a history step
  whose esds could not be computed again" covers it, there and in `reference/exports.md`.
  *Done 2026-12-28.*
- [x] **A comment in `tests/test_joint_report.py`**, above `joint_too`, says that each view
  carries the joint matrix "whole". It carries its own block.
  *Done 2026-12-28.*
- [ ] **The confidence band on the strain surface** (§ Inherited, issue #1624 item 2), on
  `rx.viz.plot_strain_surface`. Its two conditions are met: PR #1620 and the field have landed.

- [ ] **Zincite's flat width triple reads as resolved** (from WP-1460). The Gaussian size, the Gaussian strain
  and W are exactly degenerate (1/cos²θ = 1 + tan²θ). At zincite's closing stage their eigenvalue is 115 times
  the cut of `statistics.resolved_correlation`, so each one's ρ against the other 18 parameters prints as a
  number. `FLAT_DIRECTION` names the three all the same. The cause is W's difference step (§ Handover log,
  2026-12-28). Three ways to fix it: an exact width column, a smaller step for W, or a cut that reads each
  column's own error. The first two move fitted numbers. PR #2397 built the first, and Yue closed it unmerged.
  `test_the_closing_stage_names_the_flat_width_triple_unresolved[zincite]` is a non-strict xfail: remove
  the mark with the fix.
- [x] **Two moments that both have no esd keep a ρ.** Mike's side answered on #1075 (2026-12-29): `None`, like
  any other pair, and the report on moments finds the pair from the covariance. Built from Mike's prototype
  (§ Handover log, 2026-12-30).
- [x] **A series can skip its moment intervals** (`moment_intervals=False`, #1075's other answer of 2026-12-29).
  The interval is WP-2060's, which is closed, so it is built and recorded here.

## Acceptance

```sh
.venv/bin/python -m pytest tests/test_high_correlation_dedup.py -q   # plus the file this WP adds
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- TOPAS Technical Reference, `C_matrix_normalized` (the file's keyword
  list; papers-only fence for TOPAS).
- Issue #992.

## Handover log

- **2026-12-30** — Someone fitting a long temperature series of a magnet can now switch off the slowest part of it, the
  separate error interval on each moment, and get the same values and errors 7 to 13 times sooner. The result says on each
  pattern that the interval is missing and why. A pair of moments that the powder measures only as a sum no longer
  carries a correlation, because that number came from the solver and not from the data. The sum is still reported.
  Draft PR #2732, a ghostshift runner. Both come from the answer of 2026-12-29 on #1075, which rests on reviews that
  Mike asked for. Mike has not ruled on each point and can change them.
  *Done.* `moment_intervals=True` on `SequentialRefinement.fit`, passed on by `refine_sequential`; a value that is no
  bool raises. `quoted_correlation` has no moment exception. `analyse_moments` finds a pair with no esd from the live
  covariance. That half is Michael Gaultois's prototype, cherry-picked with its author kept (`64ee34e5be`, `9577814a44`).
  *Review* (`/code-review high --fix`), four findings. Three were fixed. `solve_magnetic` judges one phase, and the prototype
  let another phase's moment support its class. One pair note called an esd missing that was there. One docstring kept the
  old rule. The fourth was declined: under `False`, `MOMENT_UNSUPPORTED` still sends a shared position with no angle at a
  fixed direction to an interval that is not there, without naming the argument. The contract says that finding needs
  no change, so it is a question for Mike in the PR.
  *Measured* (Windows x86-64, Ryzen 3900X, Python 3.12, `[dev]`, one BLAS thread, four runs side by side on a loaded
  machine, one run each, three patterns). `main` against `False`: two sites 211 → 18 s forward and 418 → 33 s both
  ways; two ions on one position 99 → 13 s and 204 → 25 s. The JSON of each pair is identical outside the intervals,
  the stationary finding's text, the shared position's interval sentence and the time stamp.
  The fast suite ran on GitHub's Linux machines and not here, because this machine's suite queue was two hours long. The PR body links the run, and its result was not in when this was written.
  The slow magnetic rows (25 files, `-m slow`) gave 128 passed and 1 xfailed here, on `50b33a80cb`, before the review's fixes. The PR body links a slow run of the final branch.
  The seven touched test files gave 259 passed and 1 xfailed in the fast tier after the fixes.
  *Generality* (the `generality-review` judge, condensed; its verdicts and this session's answers).
  - `fit:moment_intervals`, filed as tier 1: **weak**, tier **fails**. "Running it unasked is an action", and the row left
    out the cost and a dissenter. Answer: now tier 3 with both, in `AWAITING_APPROVAL` for Mike. That list held one name and its
    test allows two.
  - `MOMENT_ANGLE_STATIONARY`: **holds**. Its suggestion's new opening: **holds**, and Mike has not seen that sentence.
  - `MOMENT_PAIR_DEGENERATE`: **weak**, no check of the sum against its own esd. Answer: the row now records the pair of no use
    that Mike's side measured. The check changes what a reader receives on the magnetic path, so it is Mike's.
  - `TOP_CORRELATIONS_K`: **holds** for the edit. The row now says that `solve_magnetic` does not read the list.
  - `MOMENT_ANGLE_FLAT_ROTATION.suggestion`: **weak**, the new opening came before the advice to free both angles. Answer: the
    opening is gone there. The message still names the argument.
  *The series page.* `reference/series.md` stood 6 characters under the manual's 50,000 cap on `main`, so the new section broke it
  on CI. It is at 47,346 now. The two field tables gave way to short ones that link to the generated field page, which says the same.
  *Gotchas.* A joint fit's report gets no covariance (#2710, Mike's to send), so it gives no sum for such a pair, before
  or after. The joint result's ρ for the pair is now `None` too. When #2710 passes the covariance, the pair is found with
  no further change.
  Next, in order: Mike reads PR #2732 and answers its three questions; then the PR is readied, after 1.15.0 is out. After that
  the strain-surface band (§ Inherited), then zincite's width columns.

- **2026-12-28 (third session)** — The browser tests no longer fail because a slow machine answers late. The race this
  file recorded on 2026-12-24 was already mended that evening (`d49a562cf3`), in the page and in the test, and no
  one had written it here. A search for its siblings found twelve more places where a test read the page once and
  too early. Nothing in the program changed. PR #2690, a ghostshift runner.
  *How they were found.* A plugin kept outside the repo made the GUI's server give every `GET /api/` answer 0.4 s late, and all 30
  `test_gui_*_browser.py` files ran against it. The series case passed. Five rows in four other sections of the
  inventory failed (56, 72, 85 with 233, 159, 251), and seven tests in six other files.
  *Done.* Each now waits for what the page shows once the answer is in (`_until` and `_saved` in
  `test_gui_layout_browser.py`). The inventory remembers that it ran its indexing search and its series. It used to
  ask the page, which says "Not run yet" while it is still reading the last record.
  *Measured* (Windows x86-64, a Ryzen 3900X shared with other sessions, Python 3.12, `[dev]` plus playwright 1.66.1, chromium).
  `test_gui_inventory_browser.py`, 16 tests: eleven runs of eleven pass. Five ran on their own (142 to
  182 s each) and six beside twenty busy processes on 24 threads (173 to 564 s). The load ended early in one of the six.
  With the answers 0.4 s late, its 16 tests and the seven others pass.
  *Gotchas.* CI runs no browser test on a pull request, so these runs are the only gate. A write such as a dragged width is
  lost if the page reloads before it is answered, so a test that reloads waits on `_saved`.
  *Filed.* The page's own "Not run yet." over a series that has run went to [2378](2378-the-gui-swap.md)'s mailbox.
  *Next:* the open boxes in § Tasks, as before.

- **2026-12-28 (second session)** — the correlation table now leaves a cell blank where nothing was measured.
  A Pawley fit was the main gap. Its table held numbers that rounding set: on brucite one of them read −0.61,
  −0.48 or +0.28, from starting cells that differ by one part in 10¹³. Those cells are blank now, and every number that stays agrees
  between the three starts. No refined value and no esd changes. One gap is left, on
  the zincite standard, and its cause is known.

  On branch `wp1990-matrix-follow-ups`, PR #2680 (ghostshift runner, unattended). It is built on PR #2676 (WP-1460).

  *Done.*
  - **A withheld esd takes its ρ with it.** `staged.answer_correlation` is the one reading for single, joint
    and reopened fits. It blanks a cell put back after the last solve and a Stephens coefficient whose
    esd a floor sets.
  - **A Pawley fit is resolved against its intensities.** The solve does it, because only the solve holds the
    intensity columns, and it reuses the covariance's eigendecomposition. A blocked joint fit takes the
    Schur form at the second cut (`blocked.resolved_inverse`), and a rigid body's turn carries it. The cut counts the parameters alone.
    An intensity's column is exact, so it carries no difference error.
  - **A parameter with no esd has no ρ** in the matrix and in `top_correlations`
    (`staged.quoted_correlation`). The guards still read the number, so `FLAT_DIRECTION` goes on naming an exact pair.
  - The export's refusal, `reference/exports.md` and the comment in `test_joint_report.py` say what is true.

  *Measured* (Windows x86-64, `[dev]`, Python 3.12, against `4559eaf39a`).

  | Fit | ρ before | ρ after |
  |---|---|---|
  | Stephens dof 3 at the floor, single / joint | 8 of 8 / 13 of 13 pairs a number, up to 0.060 | none |
  | cell put back after the last solve, single / joint | 2 of 2 / 4 of 4, up to 0.0045 | none |
  | brucite, Pawley, 3 starts | 0 of 153 pairs `None`; one pair moves by 0.89 | 45 `None`; none moves by over 3.3e-4 |
  | brucite twice, joint Pawley, dense against blocked layout | differ by up to 0.49 | by up to 2.1e-4; 104 `None` |
  | two identical phases' scales | +1.000, with no esd on either | `None` |

  - `HIGH_CORRELATION` and `FLAT_DIRECTION` name the same sets in every one of these. On brucite under Pawley
    the zero shift against the displacement moves from 0.99857 to 0.99858.
  - Every value, esd and Rwp is equal to the last digit on brucite, zincite, fluorite, corundum and both
    large-cell Pawley fits.
  - **Time.** The largest Pawley fit in the tests (H-Nb₂O₅, 528 intensities) takes 13 to 20 s on this loaded
    machine, and the new reading takes 0.001 s of it. In the blocked joint fit it is 0.05 s of 10 s.
    An extinction screen on PbSO4 forms 271 of them: 0.03 s, in 393 s against 386 s before, one run each.

  *Zincite, the cause.* W is 0.0065 deg², so its difference step is 6.5e-9 deg². The fitted U is negative, and
  the reflection at 139.3° keeps a Gaussian variance of only 2.4e-5 deg². The slope of √ changes over that
  step, so W's column is off by 7e-5 where the cut assumes 1e-6. The eigenvalue falls with W's step alone:
  115 times the cut as shipped, 25 at 3e-9, 2.8 at 1e-9, 0.31 at 3e-10. A different mechanism from the tasks
  here, and its two direct fixes move fitted numbers, so it is a task.

  *The margin of the cut under Pawley.* On the closing solve of the eight comparison standards the flat triple
  reads 0.09 times the cut on brucite, 0.40 on corundum, 0.11 on fluorite and 402 on zincite. The next
  direction of any standard is over 8e5 times. FAP, NAC, SRM 660c and the LaB6 capillary have no flat direction.

  *Review* (`/code-review high --fix`), three findings, all taken. The blocked layout judged a flat direction
  through a shared column by a larger eigenvalue than the dense layout, so it kept numbers the dense one
  blanked. A failed eigensolver handed back the unresolved matrix without a word, and it now raises. A rigid
  body beside a Pawley phase dropped the reading when its commit turned the body.

  *After the first CI run.* Linux read a turned ρ 6e-5 from the value the test expects. The turn used the solver's
  own esds, and those hold the unresolved direction, whose size rounding sets. A 1e-14 nudge to the Jacobian
  gives the same on Windows, in five cases of eleven. The solve now hands over the esds that go with its resolved
  matrix (`least_squares.ResolvedTable`, `statistics.resolved_table`), and the turn uses them. The test asserts 1e-9
  over five nudges, and fails on the old turn. No fit without both a turned rigid body and a Pawley phase is
  touched. `test_a_member_pair_keeps_the_full_matrix_value` had its flat direction at the covariance's own cut, so
  a nudge could turn it red. It now stands a hundred times clear. The other unparametrized tests of the file hold under twelve
  nudged runs. The files that read the matrix, on Python 3.11: 814 passed.

  *Calls settled by Claude*, each checked blind with the pick withheld; all four picks agree.
  - The cut counts the parameters alone, on the arithmetic above. The alternative counts the intensities too.
  - A pair that shares a discarded direction is `None` on the result while the guards keep the number, on this
    WP's non-goal of leaving what `HIGH_CORRELATION` fires on. The alternative blanks it for the guards too.
    `FLAT_DIRECTION` would then give way to `COVARIANCE_DIRECTION_DISCARDED` or not as rounding decides.
  - A pair holding a moment is left as it was, because the magnetic path is Mike's.
  - Zincite is filed and not fixed, on Rule 5. The alternative raises the cut for one standard.

  *Proposal, not built* (from the blind check). `FLAT_DIRECTION` and `HIGH_CORRELATION` still print a signed ρ
  for a pair with no esd, and for two identical phases' scales the sign is wrong (+1.000). The row could name
  the two and print no number.

  *Generality* (the `generality-review` judge). On its first reading it called two of three items weak, and both were reworked.
  - `FD_COLUMN_ERROR`, value unchanged, now used on Pawley fits: **holds**. "A Pawley intensity's column is written
    exactly, so it adds no difference error and n rightly leaves it out." No new reading by the maintainer:
    "the value is unchanged and carries his date".
  - `quoted_correlation`: **holds**, "for everything except pairs with a magnetic moment", on which it gives no verdict.
  - `answer_correlation`: **holds**. "ρ is built from the same variance the package already refuses to quote, and no
    new line is drawn." It notes that how far a Stephens ρ moves as the floor is lowered is not measured.

  *Tests* (Windows x86-64, `[dev]`, Python 3.12, other suites on the machine). Fast selection at `ea17a6ab07`: 28423
  passed, 655 skipped, 30 xfailed. Main then brought PR #2675 only, which touches CI files, planning files and
  `test_workflow_hooks.py`. The workflow, docs, manual, portability and audit files on that merge: 421 passed,
  2 skipped. Slow rows on it, 26 files and `eval_report_agent` that read the matrix, a Pawley fit or a covariance: 158 passed, 13 skipped,
  4 xfailed. The nine fast tests this branch adds take 0.5 s together, and one slow test is added.
  `tests.reader_output` exits 0.

  *Gotchas.* A cold read of `top_correlations` finds no pair of a parameter without an esd, bar one with a moment.
  A consumer that looks for a degenerate pair there reads `FLAT_DIRECTION` or the covariance instead.

  *Next.* 1. Mike's answer on moment pairs decides whether the exception goes. 2. Zincite's width column is best
  taken with WP-1955's record of PR #2397 open, since a fix there moves fitted numbers and needs Yue.
  3. The strain-surface band waits on Yue's eye.

- **2026-12-28** — the correlation matrix is on `main` (PR #1475 by mustachefeeling, merged as
  `6bf2962559`). A finished fit now carries how strongly each pair of its refined parameters moved
  together, where it kept only the five worst pairs. One call writes the table to a file. A blank
  cell marks a pair the data do not determine. In a few cases a number still stands where nothing
  was measured. The manual names them, and they are the work left here.

  This entry is bookkeeping, written by a ghostshift runner after the merge (PR #2669). It changes no code.

  *Done.* The tasks above are ticked for what merged. Two of them describe the
  `HIGH_CORRELATION_OMITTED` and `FLAT_DIRECTION_OMITTED` rows. WP-2004 removed both, and each task
  says what stands there now. The four points of the review's fifth round, and the Pawley matrix
  promised in the fourth, had no line here. Each is a task now, read against `main` `1f316a7802`:
  all of them still hold.

  *Measured at the merge check.*
  - The slow rows on `ca0ce48db2`: 59 passed, 2 xfailed.
  - The matrix's JSON is 2.7k characters at 15 free parameters and 112k at 100. It grows as the square.

  *Proposed, not built.* A blind reader of the merge check suggested that the `HIGH_CORRELATION` line of
  the skill's `references/diagnostics.md` say how large the matrix is, and how to leave it out:
  `result.model_dump(exclude={"identifiability": {"correlation"}})`. The reader it would help is an
  agent that dumps a whole result into its context. Today `reference/exports.md` gives the
  size at 1000 parameters alone.

  *Filed.* WP-1460's grouping of the pair rows waited for this PR and can start (its § Inherited).

  *Review.* `/code-review` and the test suites were skipped, since only prose changed.

  Next: the Pawley matrix, because it can remove `HIGH_CORRELATION` rows and WP-1460 will group what is
  left. The withheld esds fit the same pull request. The refusal's clause and the test comment are a few
  words each. The GUI view of #992 has no WP, and the issue stays open for it.

- **2026-12-28, the lost esd looked for again and not found on main** — on branch `night-1228-qpa-esd` (ghostshift
  runner, unattended). PR #2666. Tests only, so no release note.
  - **The report.** A weight fraction loses its esd after Accept and after any move in the History. It came from a note
    of 2026-12-23 on WP-2404's open branch, which measured the fault before PR #2590 mended it here. That note still
    says "found, not fixed", and its branch now holds the mend.
  - **Measured at `27c321a36`.** `/api/result/whole`, compared field by field with the fit's own result to 1 %, on a
    two-phase Rietveld, a Pawley and a Le Bail project. The moves were Accept, Go back, Restore, `⌘Z`, `⇧⌘Z`, a
    parameter fixed since, and Restore in a reopened project. Every esd is the fit's. An edited step has none: the
    route refuses it, and the table shows none.
  - **What still differs.** `at_bound` is `None` where the fit says `False`, as recorded below. A Le Bail step loses
    `LEBAIL_ALTERNATION_STOPPED`, an `info` row that says why the passes stopped. It is a fact of the run and carries
    no esd. It was not mended here.
  - **Added.** `test_every_move_of_the_head_gives_the_fits_esds_and_an_edit_none` covers the server's moves. The
    browser test exports the phase fractions by real clicks after Accept, `⌘Z`, `⇧⌘Z` and Go back. Both pass on
    main as it stood, and both fail when the window does not compute the covariance. The cases that must stay
    absent (a cancelled run, a held phase, a bound, Pawley) already have their tests in `test_step_covariance.py`.
  - **Python.** `Refinement.checkout` computes nothing, and `report`, `geometry` and the writers compute the step's
    answer when they are called (PR #2615), so a script pays only where it reads one.
  - **Gates**, Windows 11, Python 3.12, `[dev]` with playwright, `-n 3`, fast selection: the agent browser, agent modes,
    step covariance, audit, docs, reference, manual and portability files, 268 passed, 1 skipped. Ruff clean, and the
    printout is unchanged. Not run: the whole suite.

- **2026-12-25** (our own search for wrong results, PR #1475) — a step reopened
  from the history leaves the same pairs blank as its fit did.

  *Done.* (1) `StepCovariance.stderr` is now `stderr_internal`, the name
  `measure_screens` reads. Under the old name nothing was blanked, so after
  `checkout()` and `report()` a parameter the data never see had ρ = 0.0 where
  the fit had `None`. (2) `Refinement.write_correlation_table` forms the step's
  answer again after a `checkout()`, as the other writers do. (3) The texts say
  that only `rietx.replay` has no matrix, and the manual names two more cases
  where a ρ stands beside a missing esd.

  *Open.* Whether a ρ should be `None` wherever its parameter's esd is
  withheld: a cell put back, and a Stephens coefficient on the strain cone's
  face.

- **2026-12-25, a step keeps the two findings on a moment** — on branch `magnetic-notes-1225`, from the fifteenth
  stack (ghostshift runner, unattended). No PR yet: the shift lead merges it.
  - **Agreed by Mike's session** on #1075 (2026-12-25), after two reviews of its own. Mike has not ruled on it.
  - **Done.** `MAGNETIC_SITE_CHARGE_NOT_STATED` is one of `_model_diagnostics`, so `fit`, `run_stage` and a step drawn
    again state it, a step of an old project included. `PLAN_FREES_NO_MOMENT` is stored in the diagnostics of a fit's
    last step, as `VARIABLE_NOT_FREED` is. No field is new. A joint fit keeps no history, so nothing changed there.
  - An old step stays silent on `PLAN_FREES_NO_MOMENT`, since no step holds the plan.
  - **Settled by Claude, checked by a fresh subagent** (two picks, both agreed). It met the branch's code while it read,
    so the check was not blind. Mike's session did not name either, so both go to Mike on #1075 for a yes:
    - The fit's last step alone holds `PLAN_FREES_NO_MOMENT`, as it holds every finding about the whole plan. The
      alternative, every step of the fit, breaks that convention for one code. A cancelled fit has no last step, so its
      steps say nothing of the plan. `VARIABLE_NOT_FREED` has the same gap.
    - `run_stage` states `MAGNETIC_SITE_CHARGE_NOT_STATED`. With the alternative, a step would say what the stage's own
      result had not.
  - **Found, not fixed, for Mike:** `PLAN_FREES_NO_MOMENT` fires on an X-ray pattern too, and advises freeing a moment
    X-rays cannot see. The magnetic term is never built there (`model.forward.magnetic_wanted`). It did so before.
  - **Gates**, Windows 11, Python 3.12, `[dev]`, `-n 3`, slow rows included. The history, project, summary, audit, joint,
    manual, docs and skill files: 2974 passed, 1 skipped, 1 xfailed. The magnetic, extra-component, history and docs
    files: 736 passed, 1 skipped, 1 xfailed. Ruff clean, Vale 0 errors, no audit row changed, and the printout is
    unchanged against the fifteenth stack. Not run: the whole suite.

- **2026-12-24** (review round 4 of PR #1475) — a joint fit of many patterns
  keeps the correlations its data determine: the test for "the data cannot
  resolve this" no longer gets looser with every pattern added.

  *Done.* (1) `statistics.error_columns` gives the *n* of
  `resolved_correlation`'s cut: the shared columns plus the largest single
  pattern's own, from the joint table's column maps in both layouts. Two
  patterns' own columns never share a row (each pattern's data, penalty and
  restraint rows are written on its own map, and a shared restraint is held
  once, on shared columns), so that count bounds the error; the maintainer
  proposed it. A single fit is unchanged. (2) A joint fit's soft modes read
  every row, as a single fit's do. (3) `JointRefinement.report`'s docstring no
  longer says the report carries the matrix.

  *Measured* (macOS arm64). Brucite's closing Jacobian repeated as the blocks
  of a joint one, the three Biso shared: at 40 patterns (763 free) the old
  count blanked 89 082 of the 206 403 pairs outside the flat width triple, the
  new one none, and the triple of every pattern stays blank. This is a constructed Jacobian; no
  40-pattern fit was run. Restrained rutile, softest joint mode: 6.0e-13
  before, 3.43e-5 after, the single fit's value.

  *Open.* The Pawley matrix, as below: its own pull request, with the
  `HIGH_CORRELATION` rows before and after on brucite and the pairs inside one
  discarded direction blanked.

- **2026-12-24, going back to a step gives the fit's model and settings** — on branch `history-step-redraw`, on
  top of `history-step-findings` (ghostshift runner, unattended). No PR yet: the shift lead merges it.
  - **Ruled by Yue on 2026-12-24, for item 3 below:** "Go with your lean on excluded region history. Essentially it
    should behave as people expect with history (fully restoring the previous state)". The measure is "general
    software usage. I'm not 100% though, since this is new territory for xrd". **Settled by Claude on that principle:**
    option 3 of the brief, a stored field, and not option 2. It is in [rulings.md](../rulings.md).
  - **1. A step whose site multiplicity was kept is drawn as its fit.** The step the fit started from has the atom off
    the special position, so the count is read there (`refine._fitted_sites`). No field is stored. On the split pair of
    `test_site_multiplicity_kept.py` a return drew 24.1 % for a fit at 7e-8 %. The two are now equal, and the CIF is
    the fit's line for line. Where earlier steps give several counts and none gives back the recorded Rwp, the nearest
    is drawn and no file is written.
  - **2. The words for other channels.** The Report tab says `fitted over other channels` beside the Rwp. `replay`
    carries `HISTORY_OTHER_CHANNELS` (warning, new). Since item 3 both concern only steps from before the field.
  - **3. A step stores its excluded regions** (`RefinementState.excluded_regions`; `None` is not on record, `[]` is
    nothing excluded). `Make current`, `Branch from here…`, `checkout` and `branch` set the project's regions, 2θ range
    and mode to the step's. One line says what changed, a `UserWarning` in Python. `replay` and a step's curve use
    the step's own regions. `Project.run_stage` with no range set now fits the whole pattern, as `Project.fit` does.
    `⌘Z` leaves the settings alone, so after "exclude, then fit" the first undo takes back the fit.
  - **Siblings of item 1**, other choices of a fit that a return cannot know:

    | Choice | Measured | Now |
    |---|---|---|
    | free directions of a kept site | y came back with no esd | the fit's, same esds |
    | a full site 2e-4 off its mirror, merged by the return | 46.7 % for a fit at 2.6e-9 % | drawn at 1.6e-3 %, files refused |
    | excluded regions (fluorapatite with ice lines) | 11.05 % for a step recorded at 26.44 % | equal on new steps, said on old ones |
    | regions of a single stage in `summary()` | the line was missing | there |
    | an anisotropic tensor on the split pair | none found: a tensor the mirror allows closes and draws, one it forbids stops short at y = 0.2505 | nothing to do |
    | `fit` itself, a `vary=True` atom landing on a fully fixed position | raises at the end | not fixed, WP-2418 |

    Moment frames are Mike's.
  - **Known limits.** An edit's step holds the last fit's mode, since the mode also says how its stored intensities
    are read. So: fit in Rietveld, switch to Le Bail, tick a parameter, fit, go back to the tick, and Rietveld returns.
    A setting changed after the last step is on no record. `checkout` in Python reaches `project.json` at the next
    `Project.save`. An older rietx refuses a history with the field.
  - **Settled by Claude, checked blind** (ten calls, ten the same pick; the checker had met the code while searching,
    so it is weak evidence): the count read from an earlier step; the step's regions over the caller's in `replay`; the
    new code; the `UserWarning`; an edit's step holding the settings in force; no save inside `checkout`; Accept and Go
    back keeping the settings the person had. The checker added two things. A nearest start that matches nothing is
    a guess, so its files are refused. No ruling covers the merge of a site's own images, so that is existing behaviour.
  - **For Yue:** the place and words of the put-back line (the status bar for about 5 s, and the Console), and of
    `fitted over other channels` in the Report tab. Also the `Restore` button on a History row. It loads a step's
    values as pending edits and leaves the regions, range and mode alone, as before. Should it bring them too?
    *2026-12-25:* it goes back whole, the plan included, settled by Claude under the ruling of 2026-12-24 and asked of Yue (WP-2140). *2026-12-26:* he said "yes".
  - **Gates**, Windows 11, Python 3.12, `[dev]` and playwright, on a machine other sessions shared. The history,
    project, joint, series, server, session, manual, skill, report and tree-wide files, fast selection: 7409 passed,
    24 skipped, 7 xfailed, 4 failed. Three were caps and quotes in this branch's prose, now fixed. The fourth read
    `refine.py` while it was edited. All four files pass on rerun (480 passed, 1 skipped). The history, project,
    server, agent-panel and watching files after the last code change: 2429 passed, 3 xfailed. Slow rows that replay or
    move to a step, nine files: 41 passed, 2 xfailed. vitest: 1312 passed. Browser files for undo, inventory and agent:
    43 passed, 5 failed. Two of `test_gui_agent_browser.py` fail on the base too. Three inventory cases failed under
    load. Two pass alone.
  - **Found, not fixed: the inventory's series case has a race.** Its `loaded()` adds the three files again where the
    table has not filled yet, then waits for exactly three rows. Under load the base fails the same way, with 6 rows.

- **2026-12-24, a history step stores what its fit's run said** — on branch `history-step-findings`, from the
  eleventh stack of the shift (ghostshift runner, unattended). No PR yet: the shift lead merges it.
  - **The claim held, and one premise did not.** `fit` added three findings about the run to its result alone, and
    six more of the same kind. `run_stage` recorded some on its step. A joint fit keeps no history, so it has no step
    to write, and nothing changed there.
  - **Done.** `refine._stage_run_diagnostics`, `_stage_end_diagnostics` and `Refinement._plan_diagnostics` build the
    findings of a run. `fit`'s result, each step of a fit and `run_stage` call the same ones. Each step holds its own
    stage's. A fit's last step holds the whole fit's, since that is the step a person goes back to as the fit.

    | A finding `fit` added to the result alone | At a step returned to |
    |---|---|
    | `CONSTRAINT_ACTIVE`, `CELL_DEGENERATE_PROBE`, `HOLD_BLOCKED_PLAN`, `STAGE_PATH_UNKNOWN`, `STAGE_PATH_NOT_FREE`, `STAGE_MAX_ITER`, `STAGE_SLOW_DESCENT`, `LEBAIL_CYCLES_AT_CAP` | recorded, on its own step and on the fit's last |
    | `VARIABLE_NOT_FREED`, `WAVELENGTH_HELD`, `SITE_TWINS_MERGED`, `SITE_TWINS_KEPT` | recorded, on the last step |
    | `STAGE_WINDOWS_STALE`, the model's findings, `PHASE_UNCONSTRAINED`, the Pawley and width rows | recomputed, since PR #2615 |
    | guard, covariance, strain-surface and runaway-cell findings | on their own step already |
    | an earlier stage's findings about its values, such as `HIGH_CORRELATION` | left on that stage's step |
    | `LEBAIL_ALTERNATION_STOPPED`, a warm refit rejected | left out: the step's notes hold the first, and the second is about the call |
    | `SITE_MULTIPLICITY_KEPT` | left out, see the defect below |
    | `MAGNETIC_SITE_CHARGE_NOT_STATED`, `PLAN_FREES_NO_MOMENT` | left out, Mike's (#1075) |

  - `at_bound` of U, V and W reads `True` where the step's `CONSTRAINT_ACTIVE` names them. It stays `None` where the
    step names none.
  - **Measured** on the 40 files of the earlier surveys, fast selection, before and after:
    - Findings the last step could not give back: 16 in 281 results before, 2 in 282 after, both magnetic. No finding appears twice, and none
      is new.
    - Fitted values and χ²: equal to the bit in 279 of 280 results. The other,
      `test_rigid_body.py::test_replay_reproduces_the_body`, gives different data by the order the tests run in. Run
      alone it is equal to the bit.
    - History size: 806 steps, 6.478 MB before and 6.488 MB after (+0.15 %). 24 steps grew, by 387 bytes at the
      median and 640 at most. Every other step a stage wrote is within 25 bytes, so a clean fit stores nothing extra.
    - Time: under 1 ms over a whole fit of about 2 s (NAC and fluorapatite).
  - **Older projects.** The format is unchanged. A step written before this has no such findings, and is drawn as before.
  - **Settled by Claude, each checked blind by a fresh subagent** (three picks, three agreed), under the reader-output
    delegation:
    - A fit's last step holds the whole fit's findings about its run. Each message names its stage, so it stays true
      there. The alternative, each step its own alone, makes the last step say less than the fit did.
    - An earlier stage's findings about its values stay on its step. Copied to the last step, a runaway cell since
      cured would withhold esds that the fit gave. The cost: the last step shows fewer rows than `fit`'s result.
    - `at_bound` under a shared limit is `None` where the step names no width, on new steps too. The checker's reason
      replaced the runner's: silence does not show that the test ran.
    - This answers part of "whether a node stores how its stage ended" (below) with no new field. The solver's own
      numbers per stage are still not stored.
  - **Found, not fixed: a step whose site multiplicity was kept is drawn as another model.** `fit` keeps a site's
    multiplicity when an atom lands on a special position (WP-2052). The step does not say so. A return compiles the
    site at its new multiplicity. On the toy of `test_site_multiplicity_kept.py` the fit's Rwp is 7e-8 % and the
    curve drawn again has 24.1 %, beside the recorded 7e-8 %. The CIF is written, and no message says any of this.
    `_fits_the_step` compares the channels alone. A check of the redrawn Rwp against the step's would catch it and
    its siblings.
  - **For Yue, not built:** whether a step stores its excluded regions, and whether a return puts them back. The brief is
    with the shift lead. Measured for it: the Report tab prints a step's recorded Rwp over misfits taken on today's
    regions, and `replay` returns 11.05 % for a step recorded at 26.44 %, both without a word. Neither fix needs the
    format. `Project.run_stage` with no range set falls back on the step's `two_theta_limits`, where `Project.fit`
    uses the full range.
  - **Gates**, Windows 11, Python 3.12, `[dev]` and playwright, `-n 3`. The 40 surveyed files, fast selection, with the
    survey running inside: 2307 passed, 8 skipped, 25 xfailed. The step, schema, server, session, series, report,
    joint, manual and tree-wide files, fast selection: 3981 passed, 9 skipped, 3 failed. One was this branch's, the joint
    fit's table of finding builders. Its rows are added, and it passes with the joint, schema and manual files (832
    passed, 1 skipped). The other two say the committed GUI page is older than its sources, which this branch
    does not touch. The fluorapatite, NAC, LaB₆, Stephens, magnetic, round-robin, step-covariance, history, width-floor
    and Le Bail cycle files, slow rows included: 200 passed, 2 xfailed. Three browser files (undo, inventory, agent):
    45 passed, 2 failed. Those two, in `test_gui_agent_browser.py`, fail the same way on the base. Ruff clean, Vale
    0 errors, the printout unchanged against this branch's base. Not run: the whole suite.
  - **Next.** Mike's two magnetic findings (#1075). The redrawn Rwp check above. The Report tab and `replay` on changed
    regions. Yue's choice on the regions.

- **2026-12-23** (our own review before the merge, PR #1475) — a joint fit
  with a soft restraint now reports the correlations the restraint settles,
  and a parameter the data never see is left blank instead of reading as
  independent of everything.

  *Done.* (1) `run_multi_least_squares` hands its outcome the data rows only,
  so the joint matrix was resolved without the penalty and restraint rows its
  covariance holds; `LSQOutcome.jac_all_rows` keeps them and
  `covariance_jacobian` reads them (round 1's follow-up, which now has a
  case since WP-1995 brought soft restraints to joint fits). (2)
  `statistics.blank_unmeasured_pairs`: a zero column's ρ of 0 is `nan`, single
  and joint. (3) A refused export no longer empties an earlier file. (4)
  `for_pattern` cuts its block from the packed triangle and no longer copies
  the whole matrix for each view. (5) `GET /api/result` leaves the matrix to
  `/api/result/whole`. (6) The detail moved from `reference/result.md`, which
  is at its page cap on `main`, to `reference/exports.md`.

  *Measured.* Rutile twice at weight ½, size and strain restrained, W free:
  the single fit has no `None`; the joint one had 40, and has none now.

  *Open.* A Pawley fit's matrix is the solver's own (`n_aux`): on brucite,
  Gaussian strain against `lor_size` reads −0.54, 0.27, −0.08 and −0.69 as
  the start cell moves by 1e-13. The docstring and the manual say so;
  resolving it on the full Jacobian, intensities included, would also change
  what `HIGH_CORRELATION` fires on in a Pawley fit. Two parameters of one
  discarded direction keep the pseudo-inverse's ρ (−0.06, 0.85 and −0.58 on
  fluorite's size, strain and W).

- **2026-12-24, a history step's files** — on branch `history-step-export`, from `history-step-codes`
  (ghostshift runner, unattended; *2026-12-24:* merged in PR #2615). It takes the entry below's **Next**.
  - **The claim held, and the class was wider.** After a move in the history (`Make current`, `⌘Z`, Accept, a
    checkout), before this branch:

    | File or call | At a fitted step moved to | Why it was so |
    |---|---|---|
    | HTML report | refused | WP-2406 (`f856ca628`): a node does not say which channels its Rwp counted |
    | refined CIF, result JSON | refused after most Le Bail steps | an esd off by over 1 % withheld the covariance |
    | the same, and the fractions | written with the recorded Rwp beside a curve that gave a slightly different one | the gate asked about esds alone |
    | instrument profile, GSAS-II CIF | written without their esds, silently | the esds went on the frozen models only |
    | CIF of a project opened again | written without the unfitted points | the pattern was known only to a fit |
    | Python: `report`, `summary`, `write_cif`, `write_qpa_table`, `reflection_table`, `extracted_phase`, `calibrate_cell_mass`, `fourier_maps`, `predict` with no grid | `call fit() first` | `result_` is empty after a checkout |
    | Python: `geometry` | every esd `None`, silently | the same |

  - **Done.** One gate, `Refinement._cannot_write`, serves Python's writers and the window. `/api/result` gives its
    reason as `unwritable`, and the File menu prints that, so the page keeps no rule of its own. A Python verb
    computes the step's answer when it needs one (`_have_answer`), so a checkout costs what it did.
  - **The solve's own model** (`_solved_model`). A stage freezes its windows at the values it starts from, which its
    parent step holds. Compiled there, the model gives the fit's esds and a Pawley fit's own curve to the bit. A
    Le Bail stage also divides its intensities once before it solves, and that is repeated. The step's recorded
    Rwp and R_exp confirm it, and where they do not the answer's own compile stands in. This also gives a measured
    background's σ, which is widened at the scale the stage starts from.
  - **What stays refused.** A step no fit gave, as before. And a step whose excluded regions have changed
    since: its Rwp counts other points. The entry says to put the regions back or refine, and putting them back is
    enough, since the curve is then drawn again.
  - **What a file says it does not know.** `stages` is `null` in the result JSON, and `summary()` says neither the
    stages nor the plan is recorded at a step. Where an esd does not come back within 1 %, the CIF and the
    fractions say it is not known.
  - **Measured.** The reference value is the fit's own file, so these verify.

    | | steps | curve and Rwp as the fit's | files as the fit's |
    |---|---|---|---|
    | seven real patterns, three fitted steps each: Rietveld | 20 | 20, to the bit | CIF, fractions, reflections and HTML equal |
    | the same, Le Bail (six patterns) | 18 | 18, to the bit | the same |
    | the same, Pawley (six patterns) | 18 | 15 to the bit, 3 within 0.28σ | equal, bar the curve's own lines at those 3 |
    | the suite's fast selection, last step of each fit (40 files) | 265 | 265, to rounding | every esd back at the 257 that freed anything |

    The patterns are PbSO₄ by neutrons and by X-rays, fluorapatite, NAC, SRM 660c, a round-robin mixture, and
    fluorapatite with a made measured background; all are development data. The three are fits that solved their last stage
    twice, the second time from values between two steps. The file's Rwp is its own curve's there. Through the
    window on fluorapatite (Rietveld with a tied and a fixed parameter, with a region excluded after the fit and put
    back, Le Bail, and each project opened again) the CIF, the fractions and the HTML report are the fit's byte for
    byte. The result JSON differs in `stages`, the order of its findings, last digits and its date.
  - **Settled by Claude, each checked by a fresh subagent** (four picks agreed), under the reader-output delegation.
    It was not told the picks. It read the branch's code while checking a premise, so the check was not fully blind.
    - A file states the Rwp of the curve in it, as the fit's own file does. The screen and History keep the one the
      stage recorded. On an early stage the two can differ (4.84 and 4.49 % at worst). The alternative states an Rwp
      its own curve does not give.
    - **The checker's pick, adopted:** a step whose esds did not all come back is written, and says which are not
      known. The runner had refused it. The checker found the fact that decides it: the package's CIF already
      writes an su it does not know (WP-2219).
    - Python's verbs compute the answer on demand. The alternative, in `checkout`, charges every checkout for it.
    - One common factor is read off a Le Bail step's esds, since the division after its last solve changes χ² and no
      correlation. Each esd still meets 1 %. The alternative left most Le Bail CIFs with no esd of a volume.
    - Changed regions stay refused. The alternatives state an Rwp the step never had, or pair one with another curve.
  - **For Yue, not built:** whether a node also stores its excluded regions, a stored-format change. It would let such
    a step be drawn on its own channels, and nothing would be refused at a fitted step. It joins the question
    below, whether a node stores how its stage ended.
  - **Cost.** The curve is drawn as fast as before. The esds' part of a move, or of a Python verb after a checkout, takes
    7 to 14 % longer (Windows, median of nine): 225 ms on a synthetic two-phase pattern, 414 ms on fluorapatite,
    1.2 s on NAC (59 498 points). Nothing is stored, and a node's bytes are the same.
  - **Gates**, Windows 11, Python 3.12, `[dev]` and playwright, `-n 2`. The 40 surveyed files, fast selection, with
    the survey running inside: 2283 passed, 8 skipped, 25 xfailed, 3 failed. The three read the renamed private flag
    or compared the models' esds; their tests are changed and pass. The step, schema, server, manual, report, CIF,
    export, series and tree-wide files: 4414 passed, 9 skipped. The fluorapatite, NAC, SRM 660c, round-robin and
    history files, slow rows included: 101 passed, 1 xfailed. Five browser files: 54 passed, 2 failed. Both, in
    `test_gui_agent_browser.py`, wait for the page to lose focus, and fail the same way on the base. Vitest: all
    98 files, 1311 passed; svelte-check clean. Ruff clean, Vale 0 errors, the printout within its
    budget. Not run: the whole suite. The committed GUI page is not rebuilt: the bot does that after a merge, so
    the File menu's change shows only then.

- **2026-12-24, what a history step states of its answer** — on branch `history-step-codes`, from
  `history-step-identifiability` (ghostshift runner, unattended; *2026-12-24:* merged in PR #2615). It takes
  the class the entry below left open.
  - **Done.** A drawn step and a fit now pass one place: `_model_diagnostics` and `_answer_diagnostics`, called
    by `fit`, `run_stage` and `_replay_parts`. `_step_record` reads a partial stage record off the node, and
    recomputes the holds the state gives. A finding is recomputed only for a code the node does not carry.
    The stored format and `rx.replay` are unchanged.

    | Fact | Computed by the fit in | From the node | Without it a reader |
    |---|---|---|---|
    | findings on the model (dispersion, assumed setting, resonant absorber, species) | `_fit_pass` | recomputed | misses a neglected correction |
    | `PHASE_UNCONSTRAINED`, the phase's held cell | the stage's hold | recomputed | saw the held cell listed as refined |
    | `PAWLEY_OFF_DATA_RIDGED` | after the last node | recomputed | takes the restraint's intensities for data |
    | flat moment azimuth, width and scale–B holds | the stage's hold | recomputed | takes a held value for a measurement |
    | `at_bound` | the guard | its `BOUND_HIT`, `FLOOR_HIT` rows | cannot tell |
    | `conditional_on` | holds and bounds | both of the above | takes a fraction as free of a held cell |
    | `instrument_y_refined` | the free set | the tree's free sets | cannot weigh a strain |
    | `fit_range` | the pattern | given where the step's R_exp fits the present channels, else `None` | cannot see a cut |
    | `stages`, `CONSTRAINT_ACTIVE`, `STAGE_SLOW_DESCENT`, the Le Bail cap | the solver | nothing: `stages` is `None` | misses how the stage ended |
    | `HOLD_BLOCKED_PLAN`, `PLAN_FREES_NO_MOMENT`, unmatched globs | the plan | nothing | misses a plan's fault |

  - **Measured on** 265 fits of the suite's fast selection (40 files, development data), each fit's result
    against its last step drawn again:

    | | before | after |
    |---|---|---|
    | codes lost (18 kinds before, 4 after) | 75 | 11 |
    | codes the fit did not state | 12 | 0 |
    | `at_bound` as the fit's | 8 | 265 |
    | `fit_range` as the fit's | 2 | 265 |
    | `conditional_on` as the fit's | 41 | 255, and `None` on 10 |
    | results with a held row listed as refined | 14 | 0 |

    The 11 are `STAGE_SLOW_DESCENT` and `HOLD_BLOCKED_PLAN` (4 each), `CONSTRAINT_ACTIVE` (2) and
    `PLAN_FREES_NO_MOMENT` (1). `MAGNETIC_SITE_CHARGE_NOT_STATED` was in that run and was taken out after it,
    so one more is lost.
  - **In the built page**, NAC with an absent LaB₆ phase added, a Rietveld and then a Pawley fit, `Make current`
    away and back: the diagnostics, rows, bounds and conditions are the fit's. Before, the three edges of the absent
    phase came back as refined and `DISPERSION_NEGLECTED` was lost.
  - **Cost**, Windows, median of nine, two runs each, with other suites running. The machine moved the numbers
    more than the change did. By profile the new readings are under 10 ms on the two-phase pattern.

    | Redraw with esds, ms | before | after |
    |---|---|---|
    | synthetic two-phase, 4200 points | 230–282 | 203–246 |
    | fluorapatite, 5750 points | 438–441 | 397–460 |
    | NAC, 59 498 points | 1120–1239 | 964–1446 |
    | NAC with an absent phase | 1252–1495 | 1189–1726 |

    Nothing is stored, so a node's bytes are the same (10.9 to 17.2 kB on these four).
  - **Settled by Claude, each checked blind** (all five picks agreed), under the reader-output delegation:
    - `run_stage` states the model findings `fit` states. The findings are the model's, so the verb cannot matter.
      The alternative, silence, would make a step warn after a move and not before it.
    - A finding true of an intermediate step is stated there, though the fit's final result was silent. The result
      on hand is that step's. The alternative hides a true caveat. In the 265 fits this change adds one such row,
      a `MOMENT_ANGLE_FLAT_ROTATION` at a moment stage.
    - A step whose value was edited by hand states what `evaluate()` states of a model.
    - `stages` is `None`, by Rule 4. An empty list says no stage ran, and a partial record carries false zeros.
    - `fit_range` rests on R_exp = √((N−P)/Σwy²), equal to 1e-9. It cannot see a swap of as many channels that
      counted zero.
  - **For Mike (#1075), not built:** whether `run_stage`, and so a step, states
    `MAGNETIC_SITE_CHARGE_NOT_STATED`. `fit` alone does.
  - **For Yue, not built:** whether a node also stores how its stage ended. That changes the stored format. It is
    about 120 bytes for the three solver facts, or 0.9 kB (median) for the whole record.
  - **PR #1475** (head `8afe66e8`), trial merge: five files conflict, the same five as from this branch's base. The one
    in `refine.py` is a single block.
  - **Gates**, Windows 11, Python 3.12, `[dev]` and playwright, `-n 2`. Fast selection: the 40 surveyed files and
    the new one, 2295 passed, 8 skipped, 25 xfailed. The schema, server, manual, report, series and tree-wide
    files, 3577 passed, 9 skipped, 4 failed. Two were this branch's and are fixed, their files run again. The other
    two say the committed GUI page is older than its sources, which this branch does not touch. The fluorapatite,
    NAC, LaB₆, Stephens, magnetic and round-robin files, slow rows included, 116 passed, 1 xfailed. Two browser files,
    19 passed. Ruff clean, Vale 0 errors, the printout within its budget. Not run: the whole suite.
  - **Met #2268 in stack 10, 2026-12-24.** Since #2268 a fit reads `at_bound` True on the columns an inequality
    row holds (U, V and W under Γ_G² ≥ 0), from the solver's own multipliers, and no node keeps those. A drawn step
    therefore read False there, a wrong answer. It now reads `None` on every free column such a row reaches, held or
    not. That gives up the correct False on the other fits' free widths, so the 265 of the table above were
    counted before this. *Settled by Claude* under Rule 4 (unmeasured is `None`). The alternative, a row's distance
    from its face at the step's values, needs a tolerance, because the step's compile moves the reflections.
    Storing the solver's facts (the question for Yue) would give the answer back.
  - **Met #2606 in stack 10, 2026-12-24.** A phase hidden under Pawley lines can be held on the first solve's
    reading (0.3σ) and read 7σ at the values the second solve leaves. The fit quotes the first. The step had only
    the second, so `PHASE_UNCONSTRAINED` was lost there. A held cell or coordinate that only the unseen phase's
    hold takes now caps the step's reading at the threshold. The files of three such fits, and of one whose
    U, V and W a constraint held, equal the fit's bar the bound the reading is under. `compare_freed` refuses
    a refinement at a step, since it charges the columns a stage held off the stage's record.
  - **Next:** the fit report's export after a move is refused because a step does not say which points its Rwp
    counted. The R_exp check now answers that, so the refusal could be lifted.

- **2026-12-24, a history step's screens** — on branch `history-step-identifiability`, from the ninth
  stack (ghostshift runner, unattended; *2026-12-24:* merged in PR #2615). WP-2005 removed
  `BACKGROUND_ABSORPTION` and `ROUGHNESS_ABSORPTION`, whose rows a step kept, and left their numbers on
  `Identifiability`, which no step stores. So after a move the report gave no share at all.
  - **Done.** A move's result has `identifiability` again: `measure_screens`, split out of
    `check_guards`, reads the Jacobian `covariance_at` already takes. The stored format is unchanged.
  - **Settled by Claude: recompute, never store.** The grounds are the 2026-12-23 entry's: a node keeps
    state. The alternative adds about 2 kB (median; 8.5 kB at most) to a node of about 10 kB, changes the format,
    and leaves every older file without the number. An old file gives it now.
  - **Where an esd is not confirmed** (`RECORD_AGREEMENT`), an R² of that column, or on a block that holds
    it, is left out. The worst pairs, the soft modes and the exchange scan are then all empty, since each
    ranks or spans every column. None of them is ever a default.
  - **Measured on** 424 fitted steps of the suite's own fits, each against what its own stage had
    screened (development data). Of the 372 whose fit
    had shares, 361 have every one back, each within 0.0072 of the fit's R². The other 11 have none: an
    intermediate stage of a round-robin mixture or of brucite, a background coefficient of it unconfirmed. No
    last step lost its shares. ρ came back within 0.006, an exchange R² within 0.0012.
  - **Cost**, Windows, other suites running, median of nine: 31 ms on a synthetic two-phase pattern, 66 ms on
    fluorapatite and 366 ms on NAC (59 498 points), where the redraw takes 172, 448 and 1157 ms. The
    exchange scan's own Jacobian is most of it. Paid once per move, by the first report, file or script that states an esd.
  - **What the window shows.** The Report tab prints no number of `identifiability`, at the fit or after a
    move, so it reads the same as before, checked in the built page. The number is in what
    `/api/report` and `live.result()` return. Showing it in the tab would be a visual question.
  - **What a move still loses**, compared field by field on a Rietveld, a Pawley and a Le Bail fit. A joint
    fit keeps no history and has no move.
    - `stages`: they describe a run.
    - `fit_range`: a step does not record the excluded regions.
    - `at_bound`: `None`. The step's `BOUND_HIT` and `FLOOR_HIT` rows name the same parameters.
    - `qpa.phases[].conditional_on`: `None`. The step does not record every hold of the stage.
    - `StrainAnalysis.instrument_y_refined`: `None`.
    - The rows a fit adds after its last step is written, in the surveyed fits `PAWLEY_OFF_DATA_RIDGED`,
      `DISPERSION_NEGLECTED`, `PHASE_UNCONSTRAINED`, `CONSTRAINT_ACTIVE`, `STAGE_MAX_ITER`,
      `SPACE_GROUP_SETTING_ASSUMED` and `SITE_SNAPPED_TO_SPECIAL_POSITION`. The Pawley one matters most: it
      names the intensities the restraint set, and after a move nothing does. The model could give it again.
      The class wants one answer, so none was patched alone.
  - **Gates**, Windows 11, Python 3.12, `[dev]`, `-n 2`, fast selection: the guard, covariance, history and
    project files 961 passed, 2 skipped; the server, manual, skill and tree-wide files 1155 passed, 1 skipped.
    The round-robin, NAC, LaB₆, Stephens, fluorapatite and magnetic acceptance files, slow rows included, 56
    passed, 1 xfailed, before the pairs were emptied beside an unconfirmed esd; the brucite row again after it. Ruff clean, Vale 0
    errors. Not run: the whole suite and the browser files.
  - **Next:** that class, as a task of its own.

- **2026-12-23, a history step's covariance (PR #2590)** — the second task only. PR #1475 holds the
  others and says it leaves this one. After Accept, `Make current`, Go back or `⌘Z` the refined
  CIF, the phase fractions, the result, the report and a script's `live.result()` have every esd the
  fit had. No fit runs and the stored format is unchanged. The session was a ghostshift runner, on
  the lead's settlement: recompute at the move, on WP-2404's measurement.
  - **What a move lost.** Every esd built from more than one parameter: weight and mole fractions
    and their covariance, cell volumes, distances, angles, torsions, size and strain, distortion
    totals, a Pawley fit's background esd and a merged Pawley group's sum. The CIF also lost each
    single parameter's esd (cell, coordinates, Biso), since the models it reads carry none after a
    checkout. All come back through one path, `optimize/step_covariance.covariance_at`.
  - **How it checks itself.** The step stores each parameter's own esd. A recomputed one more than
    1 % off is marked unmeasured, and whatever is built on it is absent. The solve's own code
    computes it (`measure_uncertainties`, moved out of `run_least_squares` with no number changed).
    Four things of the stage are taken from the step: its windows, its restraint weight, its χ² and
    its serial-correlation factor. The χ² is needed because a stage solved on the windows its start
    gave it. Which columns the stage held is not stored, so both readings are tried.
  - **Measured on** 382 fitted steps of the suite's own fits (16 test files, each step compared
    with the esds its own fit had just reported): mixtures of three and four phases, Pawley,
    Le Bail, magnetic, time of flight, Stephens strain, restraints, phases held for want of
    signal. No derived esd that was kept is more than 1 % off.

    | Last step of the fit | Steps | Every esd back | Some withheld | None back |
    |---|---|---|---|---|
    | Rietveld | 59 | 57 | 2 | 0 |
    | Pawley | 4 | 4 | 0 | 0 |
    | Le Bail | 26 | 11 | 10 | 5 |

    Of 250 earlier Rietveld and Pawley steps, 235 have every esd back. The other 15 lost some to
    columns 1.0 to 13 % off, nearly all in the intermediate width stages of the round-robin mixtures, which stop
    before they converge. The bar is not a gap in these numbers: a few columns sit just past it. The
    two last steps lost size and strain readings, and kept their weight fractions. A covariance
    between two scales is not checked by the bar. On 61 steps an entry of the scale or fraction
    covariance moved by more than 1 % of itself, and where it is close to zero by many times. Read
    as a correlation it moved by at most 0.004 on the round-robin mixture 1a, the one fit measured
    that way. A Le Bail stage
    divides the intensities again after its last solve, so its esds differ by one common factor.
    A step on a bound and a cancelled fit are tests. On a copy of the lab project all twelve
    fitted steps have both fractions' esds. For three of them they were also read from the exported
    file, after `Make current` in the built page with real clicks.
  - **Cost** (loaded Mac, load 25 to 48, so the ratios are what count). With the
    covariance and the distances' esds a redraw takes 1.4 to 1.5 times as long: 446 to 665 ms on a two-phase lab project,
    432 to 591 ms on the NAC example, 1100 to 1684 ms on four phases (7251 points, 48 free). Scaled to the
    unloaded redraws WP-2404 measured (155 and 277 ms), the first two add about 75 and 100 ms. No panel of
    the window prints one of these esds. So a move draws as fast as before, and the first file,
    report or script that states one computes them, once per move.
  - **Left out, with the reason.** A moment angle's profile interval costs refits. The table of
    correlations, the soft modes, the exchange scan and `at_bound` are the guards', and the report
    says they are not measured. `stages` describes a run. After `Restore` and `Apply` the step is an
    edit, called `Current values`, with no fit behind it. The HTML report stays refused, since a step does not
    record which points its Rwp counted. A joint fit keeps no history, so it has no move.
  - **Python is unchanged.** `Refinement.checkout` leaves no result at all, and `rx.replay` returns
    one with no esd. Giving either the covariance would change what a default call costs and
    returns. Whether `replay` should take an `esds=` argument is a new API name, so it is the
    maintainer's.
  - **Settled by Claude, not blind-checked:** (1) the bar of 1 %, the lead's "about 1 %". Under the
    IUCr's rule of 19 an error under 2.6 % moves a quoted esd by less than half a unit in its last
    digit, so 2 % would serve too. The `generality-review` judge called the first grounds weak
    and asked for tier 3, or tier 1 with a test on the derived esds. The row stays at tier 1 and the
    four-phase round-robin fit now carries that test. Magnetic and Le Bail steps rest on the survey
    alone, and the judge has not read the answer. It also asked that a report name the parameters
    whose esds were withheld. That is not built: the esd reads `None` there. (2) An agreeing column
    shows the recorded esd and not the recomputed one, so one quantity has one esd everywhere. (3) The menu offers a file before its esds are known, and the
    export refuses in words where they did not come back.
  - **Next:** #1475's tasks. Once it merges, `Identifiability.correlation` can be filled at a step
    from the same matrix.

- **2026-11-23** (fix of the 2026-11-23 pre-review, PR #1475) — the
  maintainer's two answers of 2026-11-17 are both in: no printed block
  (task 4 struck), and the joint fit carries its matrix (`9d32fe7e0`,
  2026-11-18). The pre-review found that second answer built short twice,
  and this entry records the fix.

  *Done.* (1) `RefinementResult.for_pattern` copied the joint matrix whole
  onto each view, under joint paths, so `rho` on the view's own
  `phases.0.scale` raised "was not a free parameter". The view now carries
  the joint matrix's block over the rows its `parameters` keep, unscoped
  (WP-1341's rule, as the background screen already did); a pair with
  another pattern's own row stays on the joint result. (2) The joint
  matrix was the solver's raw one, while `CorrelationMatrix` promises the
  WP-2050-resolved one. `joint._resolved_joint_correlation` runs
  `resolved_correlation` under `check_guards`' guards, and both the field
  and `_top_diagnostics`' `HIGH_CORRELATION` loop read it, so they still
  agree. `resolved_correlation` returned a `BlockJacobian` unprojected; it
  now forms the same unit-column Gram block by block. Also: the exporter's
  refusal no longer lists a joint fit; release-note fragments
  `1475.new.md` and `1475.numbers-that-move.md`.

  *Measured.* Brucite fitted jointly as two copies of its pattern (P = 35):
  `resolved_correlation` names `gauss_size`, `gauss_strain` and both
  patterns' W unresolved, and the old head stored all 124 of their pairs
  with the other 31 columns as numbers (±0.0106 against the cell). None of
  the 42 joint `HIGH_CORRELATION` rows was on such a pair there, so that
  fit's findings do not move; the change is to what can fire.

  *Gotcha.* This touches what `HIGH_CORRELATION` fires on, for joint fits
  only, which § Non-goals sets aside for WP-1460's duplication question.
  It is WP-2050's existing rule reaching the joint path, so that the field
  and the guard cannot disagree; PR #1272's `_joint_identifiability` reads
  `outcome.correlation` for `top_correlations` and would need the resolved
  matrix too.

- **2026-11-09** — six of the seven tasks landed (PR #1475); the printed
  block waits on the maintainer. A finished fit now carries every pair's
  correlation, not only the five worst, so a reader can see the whole
  picture of which refined parameters moved together, and can save it as a
  labelled table in one call. The hint that appeared when too many
  correlated pairs were listed used to point at a matrix that did not
  exist; it now names the real field, and a test fails if it ever names
  one that is not declared. Nothing about what is flagged, or any number
  the fit reports, changed.

  *Done.* Storage decided by measurement (task 1's entry: the result only,
  never a history node). `CorrelationMatrix` (`schemas/results.py`: `paths`,
  `lower`, `matrix()`, `rho()`, `from_square()`) on
  `Identifiability.correlation`, filled from
  `GuardReport.measured_correlation`, which `check_guards` stores from the
  same resolved matrix it thresholds; packed from the upper half the guard
  reads, so a quoted pair is the entry bit for bit (the lower half differed
  in the last digit on LaB6). `SCHEMA_VERSION` stays 0.61 (unreleased) with
  an "Also in 0.61" entry. Export: `rietx.io.exporters.correlation_table_csv`
  / `write_correlation_table` (a result or the matrix; refuses a result
  with none) and `Refinement.write_correlation_table`, documented in the
  manual's result and exports pages; not re-exported at the top level,
  which would have grown the skill's `api.md`. Suggestion and help text;
  skill rows (−58 B).

  *Measured.* See task 1 (node 5.7-8.5 kB, result 481 kB, triangle 2.3 kB at
  P = 15 to 922 kB at P = 300). Fast selection (`-m "not slow"`, `-n 2`,
  `.venv` `[dev]`, macOS arm64, on the Mac because pearl did not answer
  a wake; main had not moved, so branch = merged tree): 14351 passed,
  415 skipped, 32 xfailed, 16:01 with another shift's suite queued
  beside it. passed+skipped includes the 11 added tests; no local
  baseline was run (CI's job). The added tests cost 0.12 s in the
  junit total (the shared fit sits in a module fixture). Full selection
  not run: no measured number can move (a field added, nothing
  computed differently). `tests.reader_output` exit 0.

  *Gotchas.* `import rietx.refine` binds the `refine` function, not the
  module (`importlib.import_module("rietx.refine")` in the test's spy). A
  joint fit **does** threshold its own correlation matrix
  (`joint._top_diagnostics`, since WP-2028), unprojected, so it can emit
  `HIGH_CORRELATION_OMITTED`; the field is `None` there as this WP rules,
  and the suggestion says so ("a joint multi-pattern fit carries neither
  yet").

  *Review.* `/code-review` could not be pointed at this worktree from the
  runner's session, so an Opus subagent reviewed `origin/main...HEAD`: no
  correctness finding; one low prose gap (`FLAT_DIRECTION_OMITTED`'s help
  lacked the joint-fit clause), fixed. It measured the WP-2050 margin on
  the LaB6 fixture (smallest unit-normal eigenvalue 5.8e-3 against a cut
  of 1.2e-11), so the exact-equality test has no unresolved pair to meet
  on another platform. *Generality*: not dispatched — `_audit.py` is
  untouched and nothing adds a heuristic (no inline literal, fallback or
  action).

  *Questions for the maintainer.* (1) The printed block in the text
  FitReport (task 4): on by default, rows with an off-diagonal |ρ| over the
  guard only, or not at all? Nothing was built. (2) Should a joint fit carry
  its matrix too? It already forms and thresholds one; carrying it is
  `CorrelationMatrix.from_square(free, outcome.correlation)` in
  `joint.py`, and would let the suggestion drop its joint-fit clause. The
  WP ruled `None`, so it stays `None` until you say otherwise. (3) The GUI
  Correlations view (non-goal; #992's second half) is yours to file as a WP
  when this lands; no issue was opened for it, since #992 already asks.

  Next: the maintainer's answers to (1) and (2); with (1) "no" and (2) "no",
  the WP closes as is.

- **2026-10-16** — created, from the 2026-10-16 issue triage (issue #992).
  Checked against the tree at `138d55dc`: `Identifiability` has no matrix
  field and the `HIGH_CORRELATION_OMITTED` suggestion claims one; the solver's
  `LSQOutcome.correlation` is the full matrix, sign-corrected. No open WP owns
  it: WP-1460 owns how often `HIGH_CORRELATION` fires, not what the result
  carries. Next: the storage measurement, then the field.
