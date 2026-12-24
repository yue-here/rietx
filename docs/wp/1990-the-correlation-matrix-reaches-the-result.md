# WP-1990 — the correlation matrix reaches the result

Milestone: unscheduled · Status: 🔄 2026-12-23 — a history step's covariance is computed again (PR #2590); PR #1475 builds every other task; no printed block and a joint fit carrying its matrix are the maintainer's rulings of 2026-11-17
Track: Render what the fit already knows
Depends on: 1318 soft (the strain-surface band only, issue #1624)
Priority: P3 2026-10-16 — a view over what the fit already computes; the one defect in it is a suggestion naming a field that does not exist, which misleads but changes no number

## Goal

A `RefinementResult` carries the full parameter correlation matrix with its
paths, a caller can export it in one call, and the `HIGH_CORRELATION_OMITTED`
suggestion points at a field that exists.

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
