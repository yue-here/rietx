# WP-2028 — a joint fit's guards see every histogram

Milestone: unscheduled · Status: ✅ 2026-12-10 — closed by PR #2154: the four folded tasks (a joint site-glob finding, a blank pattern's instrument hold named, a joint `INSTRUMENT_WIDTH_HELD` test, the Stephens and texture LM texts); earlier: tasks 4 and 8 recorded as decided (PR #2083), the joint identifiability screens (PR #1272), the W-esd fix (PR #1668), tasks 1-3, 5, 6 (PR #1128), 7's census (PR #1205), the joint `parameters()` (PR #1270), task 8's wording (PR #1277)
Track: What fires, and what stays silent
Depends on: — (1341 closed: it built the joint report this WP completes; 1325
soft: its parametric codes and per-pattern holds are what tasks 3 and 6
render; 1421 soft: the joint fit's compile at the answer, which decides whether
a report after a width stage can be trusted)

## Goal

A joint fit's guards and diagnostics read every histogram's values. A guard
that reads a table reads each histogram's, a hold made in some patterns says
which, the joint support test says whether it takes WP-1523's significance
reading, and each histogram's report shows the fit-level findings that name it.

## Context

**What exists.** WP-1341 (closed 2026-10-23) gave `MultiHistogramRefinement`
(`src/rietx/multi.py`) events, `cancel=`, `max_shift_over_esd` and
`report(h)`: Layers 0-2 built off `result_.for_histogram(h)` and histogram h's
compiled model and frozen answer (`_freeze_answer`). Two tables place every
check. `DIAGNOSTIC_SCOPES` (`multi.py:195`) puts each `_*_diagnostics` helper
at `HISTOGRAM`, `SPECIMEN`, `FIT` or `ABSENT`, and `GUARD_SCOPES`
(`multi.py:338`) does the same for each `GuardReport` field.
`tests/test_multi_diagnostics.py` holds both tables against `_build_result`.
What follows was left open by 1341, or arrived in its Inherited section after
its work landed. Line numbers are as of 2026-10-23.

**Why the tables are now wrong in places.** Both were written when the
structure was one object shared by every histogram. Since WP-1325 a structural
path can be per histogram: a `SharingMap(per_histogram=["phases.*"])` override,
or a parametric target whose `vars.` coefficients set a `hist.<h>.` row. The
joint support hold already follows that change (1325, 2026-10-14):
`_joint_unsupported_phases` (`multi.py:391`) and `_unseen` (`:424`) judge each
entry a column reaches in its own histogram, and joint stages write
`StageResult.held_reach`. The guards and the reports have not followed.

1. **The specimen guards read histogram 0's table only.** `_top_diagnostics`
   (`multi.py:2080`) runs `check_adp_positive_definite`,
   `check_biso_plausible` and `check_biso_negative` on `mt.tables[0]` and
   `models[0]`, and `GUARD_SCOPES` gives the reason "every histogram's gives
   the same". A per-histogram path is checked in histogram 0 alone, so a bad
   value in histogram 2 fires nothing. This predates 1325. `_stephens_once`
   and `_texture_once` already loop every histogram and keep one finding per
   path, which is the shape to copy.
2. **The joint `CELL_RUNAWAY` names no coefficient.** The single fit's
   `refine._vars_driven_cell_escapes` (`refine.py:1401`) names a cell that a
   `vars.` coefficient drives out of its window. The joint reset,
   `_reset_cell_runaway_multi` (`multi.py:871`), has no twin of it.
3. **A per-pattern hold is in no diagnostic.** The hold is on
   `StageResult.held`, but `PHASE_UNCONSTRAINED` names only a phase that no
   histogram sees (`DIAGNOSTIC_SCOPES`' row for `_phase_support_diagnostics`
   still says "a phase is unseen only when every histogram misses it"). So
   nothing says "held in 12 of 33 patterns". `PARAMETRIC_TARGET_UNSEEN`
   (`multi.py:2284`) says it per equation, for parametric targets only.
4. **The joint support test reads the screen alone.** A single fit calls a
   phase seen when its scale is 3σ from zero, conditional on the other
   phases' scales (`refine._answer_significance`, `refine.py:1757`, WP-1523).
   The joint path reads only `CompiledModel.phase_support`, and the docstring
   at `multi.py:408-411` leaves the choice to the joint report. Measured
   elsewhere: on issue #481's blank frame `phase_support` reached 3.1-4.4σ
   once a released cell chased the noise (WP-1523). On 1325's ZrMo₂O₈ ramp
   the chain held a fading phase in 2 of 33 patterns by the significance
   test, and the joint fit left the same 14 columns free. Open: whether the
   joint path takes the test, and how histograms combine (in quadrature, or
   the joint covariance's own marginal). The answer also changes which
   patterns `PARAMETRIC_FORM_REJECTED`'s score test sees, since it leaves out
   the patterns `_unseen` holds.
   *Superseded, 2026-12-08:* the choice was taken by WP-2003 C10 q2 (a),
   ruled by the maintainer 2026-11-03 and landed as `5ac0a8aff`. The joint
   hold reads `joint._joint_answer_significance` (`joint.py:652`), and
   `_joint_unsupported_phases`' docstring (`joint.py:563-569`) declares it.
   Histograms combine through the joint covariance's own marginal: each
   pattern keeps the smaller of its own screen and the scale's marginal z off
   the joint normal matrix at unit weights. Task 4's measurement records
   what it moves on the three datasets.
5. **A histogram view drops two fields** (found by WP-1986, 2026-10-20).
   `HistogramResult` carries `tick_hkl` and `phase_agreement`
   (`multi.py:1821`, `:1826`), but `RefinementResult.for_histogram`
   (`schemas/results.py:1780`) copies `ticks` alone (`:1821`), and the joint
   top level passes `ticks=histograms[0].ticks` with no `tick_hkl`
   (`multi.py:1962`). So a view's ticks name no reflection and its structure
   R-factors are empty. `docs/docs/reference/joint.md:251` documents the gap.
6. **Fit-level findings reach no histogram's report.** `report(h)` reads the
   view, whose `diagnostics` are histogram h's own (`schemas/results.py:1825`).
   The top-level ones are reported nowhere a reader of one histogram looks:
   `STAGE_FREED_NOTHING` (one per histogram, `value` the index,
   `multi.py:2438`), `STAGE_PATH_UNKNOWN`, `SCALE_B_INSEPARABLE` (WP-1534),
   and 1325's three, `PARAMETRIC_OUT_OF_RANGE`, `PARAMETRIC_FORM_REJECTED` and
   `PARAMETRIC_TARGET_UNSEEN`. The parametric data a report would quote beside
   a row is already on the result: `RefinedParameter.equations` on the view's
   rows, `RefinementResult.parametric`, `parametric_form` (each
   `ParametricFormTest` has `tied` and `others_freed` readings),
   `parametric_form_joint`, `parametric_equations`, and `parametric_value()`,
   which evaluates an equation at any coordinate.
7. **Nobody has listed what else `multi.py` re-derives.** WP-1344 placed every
   diagnostics helper but not the other members that re-derive something
   `Refinement` derives. `_ticks` (`multi.py:1604`) is the known case, left
   while WP-1908 edited the tick builders; 1908 closed 2026-10-15. WP-1103's
   rule holds: a declared peak belongs to every histogram that sees it. Root
   CLAUDE.md puts it as "a second builder of anything (`multi.py` keeps its
   own) is the miss". `MultiHistogramRefinement` also has no `parameters()`, so
   `STAGE_PATH_UNKNOWN`'s suggestion names the `mtable` listing instead. The
   joint path also runs neither the declared-peak screen nor the parameter-space
   screens (`schemas/results.py:391-395`), so `extra_peak_absorption` is always
   empty on a joint fit (1341's review).
8. **`DATA_SUPPORT_LOW`'s ratio half is not asked on a joint fit.**
   `DIAGNOSTIC_SCOPES['_data_support_diagnostics']` (`multi.py:230-237`) passes
   `support=None`, since McCusker's observations-per-parameter has no agreed joint
   definition, and calls it "WP-1341's territory". 1341 closed without a definition.
   Three more comments name WP-1341 as the owner of future work: `multi.py:411`,
   `:1920` and `:1923`.
   *Superseded, 2026-12-08:* decided. Task 8's measurement on #1124 found two
   candidate ratios warning on fits the other patterns support and the third
   over-counting repeats of one radiation, and the triage reply there
   (2026-10-31, a settlement by Claude) took none. PR #1277 wrote the reason into the scope
   row and re-pointed the comments. The module is now `joint.py`
   (`DIAGNOSTIC_SCOPES['_data_support_diagnostics']`, `joint.py:302`).

**Rules this WP may add, and their tier** (generality § The rule,
`docs/milestones/generality.md`). Tasks 1, 2 and 5 add no rule: each runs an
existing check on more tables, or copies a field. Task 3 reports a hold the
fit already made, which is an action recorded in a field (DESIGN.md § Rules,
1); its text is the number with its meaning, "held in k of n". Task 4 is new
judgement unless it reads WP-1523's test unchanged on the joint covariance.
How histograms combine is a choice, and it must be measured on #481's blank
frame, 1325's ZrMo₂O₈ ramp and `tests/test_multi_histogram.py`'s LaB6 pair
before it is written. From WP-2001/2004 (2026-10-18): a gate added to the
joint report is a tier-3 heuristic and will be asked for its evidence; its
output follows DESIGN.md § Rules, 1 (a verdict only where every competent
refiner would draw it, a ranking where the data rank the alternatives,
otherwise the number with its meaning); and a threshold added here bumps
`THRESHOLDS_VERSION` (history in `report/schemas.py`) in this WP. A new code
also needs its `_audit` row with a tier, a `help.py` entry, a
`DIAGNOSTIC_SCOPES` row, and a skill reference row.

**Constraints carried from 1341.** No joint-fit number moves except where a
task says it does. Task 4 can move holds, and so values; measure what moves.
The specimen has one crystallite size (WP-1131), and a report quotes it once.
The joint fit's curves come from the last stage's compile, not a compile at
the answer, which is WP-1421's; a Layer 0 reading after a width stage carries
that caveat until 1421 lands.

## Non-goals

- The joint fit's compile at the answer (the #272 sibling): WP-1421.
- `stage_reports=` on a joint fit (2026-11-23): not built, and nothing is filed for it.
  The cost of a report is WP-1335's, which is open. The option reopens when a user or an
  agent asks for a joint fit's stage trajectory. Ground: DESIGN-RULES Rule 5, Direction
  (nothing is built before a case needs it).
- Tiering the single fit's report gates: WP-2004, which touches no joint-fit
  code.
- Issue #442 (`unreached_histograms`), which the maintainer tied to the TOF
  design on 2026-09-24.
- New joint physics. This is guards and reporting over a fit that works.

## Tasks

- [x] Specimen guards over every histogram: `_top_diagnostics` runs the ADP
      and both Biso checks on each histogram's table and model, one finding
      per path, a per-histogram path named with its histogram; the three
      `GUARD_SCOPES` reasons say so. Test: a negative Biso set in histogram 1
      alone, through a `SharingMap(per_histogram=…)` override, fires.
- [x] The joint `CELL_RUNAWAY` names the coefficient: a twin of
      `refine._vars_driven_cell_escapes` in the joint reset. Test: a
      parametric cell driven out of its window is named with its `vars.`
      path.
- [x] A per-pattern hold is reported: a finding naming the phase and the
      patterns where its per-histogram structure was held, agreeing with
      `PARAMETRIC_TARGET_UNSEEN` rather than repeating it for parametric
      targets. Update the `_phase_support_diagnostics` scope reason.
- [x] Decide WP-1523's test on the joint path: measure the three datasets
      named in Context, then take it (and how histograms combine) or write
      why not where `_joint_unsupported_phases` declares the choice. Record
      what moves, including `PARAMETRIC_FORM_REJECTED`'s pattern set.
      *Taken by WP-2003 C10 q2 (a), ruled 2026-11-03; what it moves is in
      `2028-measure/joint_significance_results.txt` (handover 2026-12-08).*
- [x] The view keeps `tick_hkl` and `phase_agreement`: `for_histogram`
      copies both from `HistogramResult`, the joint top level passes
      histogram 0's `tick_hkl` beside its ticks, and the caveat at
      `docs/docs/reference/joint.md:251` goes.
- [x] Fit-level findings in each histogram's report: the findings that name
      histogram h (`STAGE_FREED_NOTHING` with `value == h`, the patterns
      `PARAMETRIC_TARGET_UNSEEN` lists) sit beside it, and the FIT ones
      (`SCALE_B_INSEPARABLE`, `PARAMETRIC_OUT_OF_RANGE`,
      `PARAMETRIC_FORM_REJECTED`) appear once. Decide whether a row with
      `equations` quotes `parametric_value()` beside it.
- [x] The `multi.py` census: list each member that re-derives something
      `Refinement` derives, `_ticks` first, compare it with the single path,
      and fold it or record why it stays, as `DIAGNOSTIC_SCOPES` does. Say
      whether a joint `parameters()` is owed. Include the declared-peak and
      parameter-space screens the joint path skips (Context item 7).
- [x] Joint identifiability screens (census, ruled 2026-10-31 on #1205): the
      tables `check_guards` builds after the loop (`measured_top_correlations`,
      `soft_modes`) run on the joint matrix, since that is what was solved; the
      declared-peak absorption screen runs per histogram, since a declared peak
      is one instrument's. This adds output, so it is its own change.
- [x] A joint `parameters()` (census, ruled 2026-10-31 on #1205): read-only
      first, returning the single fit's `ParameterRow` with paths spelled as
      the joint table spells them; `set_vary` and `set_values` on the joint
      follow when someone needs them. Re-point `STAGE_PATH_UNKNOWN`'s
      suggestion to it.
- [x] Decide a joint observations-per-parameter for `DATA_SUPPORT_LOW`, or write
      why there is none in that scope reason (Context item 8). Re-point the four
      comments naming WP-1341 as owner (`multi.py:237`, `:411`, `:1920`, `:1923`)
      to this WP or to the decision taken. *None taken: #1124's measurement,
      the reason and the re-pointing in PR #1277 (handover 2026-12-08).*
- [x] Tests in `tests/test_joint_report.py`, each landed with its feature.
      `tests/test_multi_diagnostics.py` is untouched: its scope-table tests
      pass unchanged, and the new code's scope row is held by them.
- [x] Skill: `surprises.md` 8.30 (1341's row) says what the joint report now
      shows, and the new code has its `diagnostics.md` row. `watching.md`
      9d.10 is unchanged: it says nothing the PR contradicts.

- [x] A site glob that frees nothing, on a joint fit (from WP-1951, issue
      #896). A single fit reports a stage glob naming one site
      (`phases.0.atoms.0.dof.*`) that frees nothing, through
      `refine._site_glob_diagnostics`. The joint fit does not:
      `DIAGNOSTIC_SCOPES` still files that helper `ABSENT`, waiting on PR #1270
      (`joint.py:431`). #1270 merged 2026-11-02, so this is unblocked. Give the
      site builder the literal one's `canonical` argument and call it per
      pattern beside `_joint_fixed_literals`. Check first that a site glob
      matching nothing anywhere cannot also draw `STAGE_FREED_NOTHING`. It adds
      a finding a reader receives, so its text is settled in its PR.
      *Done 2026-12-09: `joint._joint_site_globs`, three tests in
      `tests/test_joint_report.py`. A glob matching nothing anywhere draws no
      `STAGE_FREED_NOTHING` (`unreached_patterns` is silent on it); a
      pattern that check names is left out here. Text not yet blind-checked.*
- [x] A blank pattern's instrument hold, named (from WP-2049, PR #1305). A
      joint fit holds a pattern's own peak-only instrument rows
      (`pattern.k.instrument.zero_shift`, the profile terms) when that pattern
      sees no phase. `StageResult.held` records it and the rows leave
      `result.parameters`, but no code names it: `PHASE_UNCONSTRAINED` is
      silent because another pattern sees the phase, and
      `PHASE_HELD_IN_PATTERNS` skips every path that names no phase. Whether
      that code lists the instrument rows is reader output, settled in its PR
      with a blind check (ruled 2026-11-22).
      *Done 2026-12-10: one more `PHASE_HELD_IN_PATTERNS` finding names the
      blank patterns and their held instrument rows
      (`joint._blank_pattern_instrument_held`); settled by Claude, checked
      blind (handover 2026-12-10).*
- [x] A joint fit's `INSTRUMENT_WIDTH_HELD`, tested (from WP-2081's
      CuCr2O4 ramp, 2026-11-17). That entry said a held declared-common width
      term was named by no code. Stale since WP-2225 (PR #1722): the joint
      path calls `_instrument_width_held_diagnostics` (`joint.py:3321`). What
      remains is a test gap: `tests/test_width_twin_hold.py` exercises only
      `_hold_width_twins_multi`, never the code on a joint result.
      *Done 2026-12-09: `test_a_joint_fit_names_the_instrument_widths_it_held`
      in `tests/test_joint_report.py`. The test found the message naming a
      per-pattern width by its whole path; it now reads "X in pattern 0".*
- [x] Two texts beside the joint cone and texture holds (from WP-2239, PR
      #1781). Checked 2026-12-08. `help.py`'s `RefinementResult.texture` entry
      says the record is empty in a joint fit, and it is true: the joint
      result builds no `texture` record, and `_texture_once` runs the guard
      alone. The Stephens rows are incomplete: the default LM driver skips a
      cone block whose start is already outside
      (`least_squares.strain_cone_inequalities`), so
      `STEPHENS_STRAIN_NOT_POSITIVE` can fire under LM too, while the skill's
      `abstention.md` and `diagnostics.md` rows and `help.py`'s two Stephens
      entries name TRF alone.
      *Done 2026-12-10: the two `help.py` Stephens entries, the guard's
      suggestion, the `abstention.md` row, `reference/data.md` and the theory
      chapter now say LM holds the cone only from a start inside it. The
      `diagnostics.md` row names no solver and is unchanged. The texture
      sibling (`TEXTURE_NOT_POSITIVE`'s help, suggestion and skill row) took
      the same clause. Test: a block started outside the cone fires the guard
      under LM (`tests/test_stephens.py`).*

## Acceptance

On a joint fit with a per-histogram structural override, each specimen guard
fires on the histogram that holds the bad value. A coefficient-driven cell
escape is named. A hold made in some patterns is named with its count. The
joint support decision is written beside its measurements.
`for_histogram(h)` carries `tick_hkl` and `phase_agreement`, and `report(h)`
shows the findings that name histogram h.

```sh
.venv/bin/python -m pytest -n auto --dist loadgroup tests/test_joint_report.py tests/test_multi_diagnostics.py tests/test_multi_histogram.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- #1124: taken by @mustachefeeling, with the plan this WP's handover follows.
- Issues #252 and #803 (closed by WP-1341), #481 (WP-1523's blank frame).
- WP-1341 (the joint report), WP-1325 (parametric series, per-pattern holds),
  WP-1344 (`DIAGNOSTIC_SCOPES`), WP-1414 (`STAGE_FREED_NOTHING`), WP-1523 (the
  significance test), WP-1534 (the scale-B probe), WP-1986 (the view gap),
  WP-2001 and WP-2004 (the tier rule).

## Handover log

- **2026-12-23** — one non-goal reworded after the close. PR #1364 (Michael Gaultois, merged as
  `a4aae64d5`) gives the ground for a joint fit having no `stage_reports=` and points at WP-1335 for
  the report's cost. No work is owed here. Docs only, from the 2026-12-23 merge round.

- **2026-12-10** (ghostshift runner; PR #2154, closes the WP) — the last four gaps in what a joint fit tells its reader are closed, and the WP with them. A stage glob that names one atom site and frees nothing is now reported on a joint fit, as a single fit reports it, so a plan that froze a site by mistake no longer passes in silence. A pattern that sees no phase holds its own zero shift and profile widths, and a finding now names those rows and patterns; before, with the structure shared, nothing said it. A width held in many patterns is named once with its patterns, so the message no longer grows by a path per pattern. The Stephens and texture positivity texts now say that the default LM driver holds the constraint only from a start inside it, so an LM user who sees the finding is no longer told to switch to the driver they are on.

  *Done.* (1) `test_a_joint_fit_names_the_instrument_widths_it_held` (`tests/test_joint_report.py`) runs `INSTRUMENT_WIDTH_HELD` on a joint result. It found the message spelling `pattern.0.instrument.profile.x` whole. `refine._instrument_width_held_diagnostics` now groups a term's per-pattern copies under one name with the joint fit's pattern-list wording, capped at ten ("X in every pattern"; `n_patterns=` from the joint caller), and names the specimen width beside it bare; `where` keeps every row. (2) `joint._joint_site_globs` asks `refine._site_glob_diagnostics` (new `canonical=`) of each pattern's table under the joint matching rule, beside `_joint_fixed_literals`. A glob matching nothing anywhere draws no `STAGE_FREED_NOTHING` (checked: `unreached_patterns` is silent then), and a pattern that check names is left out. A fix is spelled in the scope the rows it frees answer to. `DIAGNOSTIC_SCOPES` files the helper `FIT`. (3) The Stephens texts in `help.py` (two entries), the guard's suggestion, the skill's `abstention.md` row, `reference/data.md` and the theory chapter; the texture sibling's help, suggestion and skill row took the same clause. (4) `joint._blank_pattern_instrument_held`: one more `PHASE_HELD_IN_PATTERNS` finding (info) naming the blank patterns and their held instrument rows, read off `refine._instrument_held`; the joint `PHASE_UNCONSTRAINED` call drops those rows from its stage records when only some patterns are blank, so the hold is named once. Help entry, audit evidence and `reference/joint.md` say so. Release note `docs/releases/unreleased/2154.changed.md`. The WP closes: its `### Inherited` and `Priority:` lines are gone and its narrative is in the v1.14 record.

  *Measured* (`[dev]` venv, macOS arm64, Python 3.12). Blank pattern, LaB6 pair with pattern 1 at scale 1e-12, plan scale+background / cell+zero shift / U,V,W: the last stage holds `pattern.1.instrument.zero_shift` and the three Caglioti terms; with the structure shared no finding named them before this, and with it per pattern `PHASE_HELD_IN_PATTERNS` named only the cell. Stephens: a brucite block started outside the cone fires the guard under LM when the stage leaves it fixed; freed, LM moved it back inside and nothing fired. Fast selection on the final code tree (`23d0ffb6f`): 17 607 passed, 497 skipped, 31 xfailed, 0 failed, in 22 min beside other suites (read it as a range). Nine tests added, 9.5 s in all locally; the slowest is the blank-pattern fit, 6.6 s, one fit on two synthetic patterns. The previous session's count (17 316 passed) was on an older `main`, so the two do not subtract. `tests.reader_output` exit 0 (unchanged against `bf3f21d2d`). Targeted runs on the way: the six joint, site and silence files 573 passed before the scope-row fix; the skill and help files 271 passed; `test_manual.py` and `test_manual_api.py` 84 passed. The full suite was not run, since no measured number can move.

  *Review* (`/code-review high --fix`): four findings, all fixed. A caller's tie onto a variable was reported as freeing nothing by both joint plan reads (the literal one since WP-2103, so pre-existing); both now spare `JointRefinement.tie` targets (`joint._caller_constraints`). A scoped fix took its scope from the site path rather than the rows it frees. The Stephens test's docstring claimed more than it pins. Two tests added.

  *Settled by Claude, checked blind by `decision-check`* (the 2026-11-22 delegation: reader text is settled in its PR). (1) The joint width names. I built "X in pattern 0 and X in pattern 1". The checker found that the list grows with the pattern count (17 and 33 patterns in the record), where the joint convention groups and caps, and I adopted its grouping. (2) The site glob: spell a fix in the glob's own scope, report a scoped glob on a shared site, keep the `STAGE_FREED_NOTHING` exclusion. The checker agreed on all three, the third a close call. (3) The Stephens texts, and the texture sibling under the siblings rule. The checker agreed. (4) The blank pattern. The options were a clause on the phase finding (silent in the default shared case), a new code (a new public name, which goes to the maintainer), the single fit's per-phase shape, or nothing. I brought no pick. The checker picked the per-phase shape, refined to one finding under `PHASE_HELD_IN_PATTERNS` with the rows in `where`, since the WP's Goal rules out silence and a new name meets the naming trigger. Adopted. The one-in-ten sample shown to the maintainer is call 3.

  *Generality* (`generality-review`). `PHASE_HELD_IN_PATTERNS` holds, `STAGE_PATH_NOT_FREE` holds, `INSTRUMENT_WIDTH_HELD` holds. Its weak points, with the answers: an overlap where `PHASE_UNCONSTRAINED`'s "No phase was seen" clause also named a blank pattern's rows (found by reading; fixed as above); the `STAGE_PATH_NOT_FREE` row's evidence did not name the joint branch (fixed); the `PHASE_HELD_IN_PATTERNS` row's `responds` did not name the instrument rows (fixed); the skill row (no change, since its column is what a reader must not do). Two test gaps stay. No fit has a site glob reaching one pattern and not another, and no measured case can, since per-pattern structures must share their parameter set. The all-patterns-blank silent branch is untested.

  *Next.* None for this WP. The `PHASE_UNCONSTRAINED` overlap fix rests on reading; a two-phase joint fit with one phase seen nowhere and one blank pattern would test it.

- **2026-12-08** (ghostshift runner; PR #2083) — tasks 4 and 8 had both been decided elsewhere, so this session recorded the decisions and measured what task 4's choice moves. Task 4 asked whether a joint fit calls a phase seen by the single fit's significance test or by the cheaper screen alone. WP-2003 took the single fit's test on 2026-11-03, under the maintainer's ruling of its batch. On the three datasets the task names, that choice moves nothing where the phases are plainly present (the LaB6 pair). It keeps a blank frame's cell held where the screen alone would report a = 4.1633 ± 0.0014 Å from a pattern with no LaB6 in it. On the ZrMo₂O₈ ramp it holds the fading LT phase in pattern 26 (938 K), the one pattern where the per-pattern chain also holds it. Task 8 asked for a joint observations-per-parameter ratio. #1124's measurement found each candidate wrong where it fires, and none is taken. Both boxes are ticked. The WP stays open on four tasks folded from its Inherited section.

  *Done.* (1) Premise check. Task 4's choice is in code since `5ac0a8aff` (WP-2003 C10 q2 (a)): `joint._joint_answer_significance` (`joint.py:652`) gives each pattern the smaller of its own screen and the scale's marginal z off the joint normal matrix at unit weights, and `_joint_unsupported_phases`' docstring declares it. Task 8's reason and comment re-pointing merged as PR #1277. Context items 4 and 8 now carry dated "superseded" notes. (2) The data-support scope reason said "no agreed joint definition" twice; it now says it once and describes the two failure modes as measured. The `_site_glob_diagnostics` reason no longer says it waits on #1270, which merged 2026-11-02. (3) `### Inherited` pruned. Three entries are still true and are now tasks: the joint site-glob finding (WP-1951), a blank pattern's instrument hold named by no code (WP-2049), and the Stephens rows naming TRF alone (WP-2239; its texture half was checked true as written and needs nothing). The WP-2081 entry was stale: since WP-2225 the joint path reports `INSTRUMENT_WIDTH_HELD` (`joint.py:3321`), so what remains is a test gap, and it is a task. (4) `docs/wp/2028-measure/joint_significance.py` and its results file: each dataset fitted twice on today's tree, the default against the significance patched back to the screen at both the answer and the next stage's start.

  *Measured* (`[dev]` venv, macOS arm64, Python 3.12, tree `a8fe1ff20`; wall clocks under a concurrent suite, so read them as ranges).
  - LaB6 pair (`tests/test_multi_histogram.py`), shared and per pattern, `mccusker_default` and `mccusker_structural`: the two arms agree in every row and every code. The smallest marginal z is 289σ.
  - #481's blank frame twice, shared and per pattern, `mccusker_default` as shipped: the arms agree. The cell is held from the `cell` stage on in both, and `PHASE_UNCONSTRAINED` reads 2.93σ. The screen never crosses 3σ under the shipped stop.
  - The same under the 1e-9 stop that `tests/test_joint_phase_significance.py` uses: the default holds every phase path and reports `PHASE_UNCONSTRAINED` at 1.68σ. The screen arm releases them at the last stage (screen 3.03σ, marginal 1.68σ), frees 23 columns against 10 (24 against 10 per pattern), and reports the cell at 4.1633 ± 0.0014 Å with no finding. χ² is 9049.47 against 9064.54. That is a number and is no evidence for either arm (Rule 4).
  - ZrMo₂O₈ ramp (WP-1325's setup, 33 patterns, every phase path per pattern), untied: the default holds the LT phase's 7 structural paths in pattern 26 at the sample-profile stage (screen 5.69σ, marginal 2.66σ) and reports `PHASE_HELD_IN_PATTERNS` with value 1. The screen arm holds nothing. No shared row moves by more than 0.1 esd. χ² is 255372.43 with 1115 free against 255372.13 with 1122. The chain over the same window (`SequentialRefinement`, single-fit test) holds the same phase in the same pattern at 2.64σ.
  - The ramp with linear equations in T on the cubic a and the trigonal a and c: the same hold in pattern 26. `PARAMETRIC_FORM_REJECTED`'s pattern set is 33 of 33 for all three equations in both arms, since the held phase carries no equation. Its statistics read 297.00, 127.22 and 112.57 against 296.96, 127.13 and 112.61.
  - Cost on the ramp: the default's untied fit took 155 s against 116 s in a lighter-loaded first run, and 290 s against 219 s beside the fast suite. The joint marginal adds about a third to the fit's time on 33 patterns. That is WP-2003's mechanism, recorded here and left alone.
  - Task 8's denominator: on the LaB6 pair under `mccusker_structural` each pattern's own ratio reads 5.0 and 6.0 (#1124's numbers). The sum over the joint columns reads 11.00 shared and 5.50 per pattern. Under `mccusker_default` and the ramp's plan no structural column is free, so every candidate is undefined.
  - Gates: `tests/test_joint_report.py`, `test_multi_diagnostics.py`, `test_multi_histogram.py` and `test_joint_phase_significance.py` 256 passed before the review fixes, `test_multi_diagnostics.py` 146 passed after. Fast selection 17 316 passed, 497 skipped, 31 xfailed, 0 failed (`[dev]`, macOS arm64), with the review's text fixes landing while it queued. No test added. `tests.reader_output` exit 0. `tests.audit_delta`: no change. The full suite was not run, since no measured number can move.

  *Review* (`/code-review high --fix`): seven findings, all fixed. The one that mattered: the screen arm first patched only the answer's reading, while C10 had also added the answer's reading as a prior at the next stage's start, so the arm did not reproduce the old behaviour. The arm now drops the prior too, and every dataset was re-run on the fixed script. The rest were text: the two scope reasons, line references taken before this branch's own edit, a `None` ratio in the printout, and a stage label. *Generality*: no audit row and no heuristic added; the judge was not dispatched.

  *Settled by Claude, checked blind by `decision-check`.* Task 8 ticked on the root CLAUDE.md invariant (the observation count gates nothing) and #1124's measurement. The 2026-10-31 reply on #1124 came from an approved triage batch, so it is a settlement and is cited as one. The 2026-11-01 note leaving the box for the maintainer gave no reason and predates his 2026-11-22 routing rule. Task 4 ticked on the C10 ruling once the ramp row was in. The checker agreed with both, and corrected the WP-2081 entry from "fold" to "stale, now a test gap", which this entry adopts.

  *Next.* The four folded tasks, in this order: the joint `INSTRUMENT_WIDTH_HELD` test (small and decides nothing); the site-glob finding, now unblocked; the Stephens texts; then the blank pattern's instrument hold, whose text a reader receives and is settled in its PR with a blind check.

- **2026-11-28** (`/pr-review`, post-merge bookkeeping; PR #1889) — the joint identifiability screens merged from outside as PR #1272 (`e079df9a4`) after four review rounds. A joint fit's result now carries the correlation pairs and soft modes measured on the joint matrix, and each histogram's declared-peak screen. A joint report can therefore print a soft-mode sentence that it never printed before. The contributor's 2026-10-31 entry and its tick of the identifiability-screens task stand as written, so this entry adds the merge record and the approval.
  *Approved by Yue, 2026-11-05.* On the LaB6 pair of `tests/test_joint_report.py` (`mccusker_default`, unit weights), report 1 is byte-identical to `main`. Report 0 gains one sentence, about its own Caglioti terms: "The combination 0.80·instrument.profile.v −0.48·instrument.profile.u −0.37·instrument.profile.w is unconstrained at the 3.0e-03 level. These parameters trade freely, so their individual esds are not independent." Yue approved that sentence on 2026-11-05, in the shift bundle's "post all, clear calls" answer ("#1272 keeps the one soft-mode sentence"). Round 3 recorded the approval on the PR the same day. Round 2's item, a view quoting another pattern's mode, was fixed before that: `for_histogram(h)` keeps a pair or mode only when it touches pattern h's rows or a shared one.
  *What ran* (review round 4, macOS arm64, Python 3.12, `[dev]` without jax). On the merged tree, the joint, multi-histogram, report, parametric-series and manual files gave 410 passed. Stacked with #1378 and #1285 on `main` `0f4894d58`: fast 15 975 passed, 467 skipped, 30 xfailed, 0 failed; `-m slow` 964 passed, 25 skipped, 20 xfailed, 1 xpassed, 0 failed. `ruff`, `tests.audit_delta` (no change) and `tests.reader_output` (exit 0; its standard fit is a single fit) were clean. The release note is `docs/releases/unreleased/1272.numbers-that-move.md`.
  *Not built:* the exchangeability scan on a joint fit, which the 2026-10-31 ruling did not name. Round 1's take-or-leave note stands: the `Identifiability` carrier is built twice, in `multi._joint_identifiability` and in `refine.py`. A field added to the single-fit carrier later would not reach the joint one.
  Next: the maintainer's WP-1535 question from the 2026-11-18 entry; then task 4 (WP-1523's test on the joint path) and task 8 (a joint observations-per-parameter for `DATA_SUPPORT_LOW`, or the written reason).

- **2026-11-18** — the 1e-12 esd on W in WP-2081's joint ramp was a defect in the joint fit's covariance, and it is fixed. When a combination of parameters is exactly flat, the covariance drops it and reports each parameter's spread along the directions the data did measure. The joint fit's block inverse put that entire dropped direction onto the shared parameter, so W read as measured to twelve decimal places while two starts disagreed on it by 6.5e-6. Now the joint fit gives the same esds as one dense inverse of the whole matrix: on the ramp W reads ± 5.6e-6, the size of the disagreement between starts. A narrower question stays open and goes to the maintainer. WP-1535 chose to keep a short esd beside a warning for such a direction, and a single fit's W is still ± 6.3e-7 while two starts land 9e-5 apart.

  *Done.* `optimize.blocked._Schur` (the joint covariance's Schur-complement inverse) now projects its generalised inverse off every discarded direction: E⁺ = P·G·P, exact for any generalised inverse of a symmetric matrix. A fit that discards nothing keeps its bits. `blocked.discarded_directions` reads the projector's diagonal for its touched test, as the dense test does; before, it read the unnormalised direction [u; −Y_h u]. Test `test_a_direction_the_schur_form_discards_is_the_dense_pseudo_inverses` (`tests/test_parametric_series.py`, three cases) fails on `main` at the esd assertion and passes here.

  *Measured* (`[dev]` venv, macOS arm64, Python 3.12; script `repro_w_esd.py` in the session scratchpad, not committed). The direction is exact: Γ_G² = W + `gauss_size`/cos²θ + `gauss_strain`·tan²θ, and 1/cos²θ = 1 + tan²θ, so (δW, δsize, δstrain) = (+1, −1, +1) moves nothing whether U is held or not. The three readings the brief named are each ruled out. It is not WP-1929's marginal esd at a bound: the second start's W is off its floor and read 3.7e-12 too. It is not the equilibration, since W's column is live. It is not `_cov_free`, which only drops gradient-free columns and is right to leave W. It is not `normal_covariance`, the multi-table mapping or Bérar-Lelann either: the dense path on the same Jacobian gives the min-norm number. Synthetic LaB6 at λ = 0.7107 Å, W, `gauss_size` and `gauss_strain` free:
  - Single fit: smallest equilibrated eigenvalue 2.2e-16 to 8.3e-16 of the largest, under the 1e-15 cut, so the direction is always discarded. W ± 6.3e-7 at both starts, which land at 3.94e-4 and 3.04e-4: 140 esd apart. `COVARIANCE_DIRECTION_DISCARDED` names all three.
  - Joint, 3 patterns, W and the zero shift shared, dense layout: start 1 discards (2.7e-16), W ± 3.9e-7; start 2 keeps (1.6e-15), every member ± 5.5. The starts land 9e-5 apart in W.
  - Same, blocked layout, before the fix: start 1 W ± 2.7e-17 against the per-pattern `gauss_size` ± 1.2e-6, and a rounding ρ fired `FLAT_DIRECTION` for zero shift ~ W. After: ± 3.924e-7, equal to dense in every digit printed, and that `FLAT_DIRECTION` is gone.
  - Synthetic arrow, shared column = a combination of two own columns in every block, six seeds: shared column 1e-21 to 1e-20 blocked against 9e-5 to 2.6e-4 dense before; 9e-16 to 1.4e-15 relative after.
  - WP-2081's ramp, arm B, rerun after the fix (redirected output, `joint_ramp.json` untouched): χ² 274072.4542606912, the same digits, so the solve did not move. W 1e-8 ± 5.57e-6, was ± 7.28e-12. The first pattern's `gauss_size` reads ± 3.18e-5, was ± 3.31e-5, and V ± 1.956e-4 is unchanged. The V ~ W `FLAT_DIRECTION` (ρ = −1.000) no longer fires. `FLOOR_HIT` and `COVARIANCE_DIRECTION_DISCARDED` still name W. It ran 63 min under load, against ~10 min alone.

  *Gate* (`[dev]` venv, macOS arm64, Python 3.12, branch on `main` `1b9d4f7cc`). The four joint-fit files, slow rows included, gave 314 passed. The fast selection gave 14 719 passed, 433 skipped, 32 xfailed, and 23 errors. All 23 errors were the manual-build fixture's Sphinx build hitting its 300 s timeout while five other sessions' suites ran, and the run took 48 min. That group alone (`tests/test_manual.py`, `tests/test_help.py`) then gave 102 passed. Added: one test, three cases, 0.01 s together. No baseline was run, so the delta is not checked here; CI's fast matrix is the count. The full suite was not run. The blocked layout is reached only past 256 MiB of dense Jacobian, or where a test forces it, and every such test is in `tests/test_parametric_series.py`, which ran whole. `tests.reader_output` reports no change, since its fixtures never reach the blocked layout.

  *Review* (`/code-review high --fix`): four findings. Fixed: W = [I; −Y] is now built once, and a case with an own block's discard beside the border's. No change needed: the touched set's normalisation is intended dense parity, and `_projection` reads g·G·g with g in the range of E, where the projection changes nothing past rounding. *Generality*: no rule, threshold or audit row added; judge not dispatched. *Skill*: the `COVARIANCE_DIRECTION_DISCARDED` row already says to quote none of the named esds; unchanged.

  *Not generalised, deliberately.* (1) The dense path's own choice (WP-1535: a discarded direction keeps a short esd beside a warning) is untouched. It is the maintainer's question below. (2) `statistics.resolved_correlation` (WP-2050) still returns a joint fit's correlations unprojected ("a joint fit's BlockJacobian is left as it is"). After this fix the rounding pair it was built for no longer comes from the block inverse, but a joint fit's near-cut direction can still give a rounding ρ. That is this WP's joint-identifiability task. (3) The cut itself still differs per block (module docstring), so near 1e-15 the two layouts can still discard different directions: start 2 above kept in both layouts.

  *Gotchas.* `refine.WIDTH_TERMS`' comment says holding U alone removes the size flat. That holds only while `gauss_strain` is held; with it free, (W, size, strain) stays flat. This is why the ramp kept the direction after `_hold_width_twins_multi` held U, X and Y, and it bears on this entry's second inherited finding, which is untouched.

  *Practice.* The survey for the open question is `docs/practice.md` § The esd of a parameter on a direction the data does not determine (written by the parent session; one sentence of this session's measurements added).

  *Next.* The maintainer rules on the brief: whether a parameter on an exactly flat discarded direction reports no esd instead of a short one (reopens WP-1535). If yes, that is its own WP, measured first on the acceptance fixtures' width esds. This WP's open tasks (4, 8, the identifiability screens, the second inherited finding) are as they were.

- **2026-11-02** (ghostshift close batch) — the read-only joint `parameters()` merged from outside as PR #1270 (`2d6e3e0b`, head `6c5abbfd`). A joint fit now lists every parameter with the single fit's row type, each path spelled as the joint table spells it. The contributor's 2026-10-31 entry, its tick and its `Status:` addendum stand as written, so this entry adds the merge record. Round 2 of the review found both round-1 items fixed. A shared row's bounds are the intersection over its histograms, and both listings build their rows through `refine._parameter_row`. Three texts a joint fit's reader receives changed, and the maintainer approved them on the PR. *Gate*: #1270 and #1271 stacked on `main` `b54c27b28`, `[dev]` venv, macOS arm64. Fast selection 13 318 passed, 310 skipped, 32 xfailed, 0 failed. Slow selection 912 passed, 21 skipped, 18 xfailed, 0 failed. `python -m tests.reader_output` exited 0. A targeted re-run on `main` `ed8c75808` gave 169 passed. Gap, not blocking: `STAGE_FREED_NOTHING`'s suggestion still names `ref.mtable.tables[h].entries` and not `ref.parameters()`. This entry is recorded by PR #1336. Next: PR #1272 (the joint identifiability screens) is the open follow-up. It adds a handover entry at the same place in this log, so its branch needs that hunk rebased before it merges. Task 4 (WP-1523's test on the joint path) is unbuilt, and task 8's box waits on the maintainer.

- **2026-11-01** (`/pr-review`) — task 8's two wording edits, asked on #1124, merged from outside as PR #1277 (`e0cb41ea`). The `_data_support_diagnostics` scope reason now says there is no agreed joint definition of observations per parameter, and points to task 8's measurement on #1124. Three comments in `multi.py` that named WP-1341 as owner of the joint report now name this WP. No number moves. This is the re-pointing and the written reason that task 8 asks for, so the PR looks to complete it. The box stays unticked for the maintainer. Gap, not blocking: the reason string now says "no agreed joint definition" twice. Open for this WP: PR #1270 (a read-only joint `parameters()`) and PR #1272 (the joint identifiability screens). Both were reviewed today with items to settle before merge. Both add a handover entry to this file, so the second to merge will conflict on this log. What ran: the PR was replayed in a stack of nine with the other round's merges onto `main` `276fe91d` and run at `635d25e3` (Mac arm64, Python 3.12, `[dev,jax]`). Full suite 14 161 passed, 235 skipped, 50 xfailed, 0 failed. The manual `-W` build was green.

- **2026-10-31** (`/pr-review`) — task 7's census merged from outside as PR #1205 (`d0d4831d`) after two rounds. The contributor's 2026-10-28 and 2026-10-31 entries, ticks and `Status:` edit stand as written, as WP-2030's did (ruled 2026-10-29), so this entry adds the merge record. Round 2 built the three rulings: a shared B is tested against the loosest bound among the histograms that hold it and the message names that histogram (`_large_biso_once`), a per-histogram B keeps its own cell's bound, and the identifiability screens and a read-only joint `parameters()` became their own tasks. Gated in a stack of seven on `main` `d87c8cc9` (tree `21beeca9`, Mac arm64, Python 3.12, `[dev,jax]`): full suite 13 427 passed, 230 skipped, 48 xfailed, 0 failed; GUI, ruff and the `-W` manual build clean. #1257 stayed out on a hung CI job, and `main` after the six merges equals the checked six-PR tree `86997f50`. Gap, not blocking: `docs/releases/1.11.0.md` does not say that a shared B over per-histogram cells now fires only past the loosest bound, where 1.10.0 read histogram 0 alone.

- **2026-10-31** — the joint `parameters()`, from outside (#1205's third
  ruling). `MultiHistogramRefinement.parameters()` returns the single fit's
  `ParameterRow` for every table entry, held rows included, before or after a
  fit: a shared row once, at its first histogram's place, and a per-histogram
  one per histogram, `hist.<h>.`-scoped. Each row is read off its own
  histogram's table by `Refinement.parameters()`'s rules (`mode_fixed` for
  `"rietveld"`, `needs_held_cell` from that histogram's cell, the esd from
  `result_.parameters` under the same path). The spelling is the joint
  result's, now `MultiParameterTable.row_path` (the `_row_shared` rule moved
  to `params.multi.row_shared`). It differs from `_canonical` for a tied row
  whose sources are per histogram: under `per_histogram=["phases.0.cell.a"]`
  a cubic `b` is `hist.1.phases.0.cell.b`. So that every listed path is one
  the joint fit accepts, `known_paths` adds that spelling, and
  `STAGE_PATH_NOT_FREE` matches it: on `main` the literal
  `hist.1.phases.0.cell.b` fired `STAGE_PATH_UNKNOWN` for a path the result
  itself prints, and here it is `STAGE_PATH_NOT_FREE` naming
  `hist.1.phases.0.cell.a`. `STAGE_PATH_UNKNOWN`'s suggestion names
  `ref.parameters()` on both paths, and a locked joint literal's
  `STAGE_PATH_NOT_FREE` suggestion points at `held_because` there, as a single
  fit's does. No other joint finding's text moves. `set_vary` and `set_values` on the
  joint are not built.

- **2026-10-31** — the joint identifiability screens, from outside (#1205's
  second ruling). `_joint_identifiability` fills the joint result's carrier:
  `top_correlations` from the joint correlation matrix, the one
  `HIGH_CORRELATION` thresholds, and `soft_modes` from the joint Jacobian,
  both named by the joint paths, beside each histogram's background screen
  and, new, its declared-peak screen (`extra_peak_absorption`, on that
  histogram's rows, keys `hist.<h>.`). `for_histogram(h)` hands a view its
  own screen rows unscoped and keeps the joint tables' entries that touch its
  own rows or a shared one (round 2: not another pattern's alone), its own rows
  unscoped and another histogram's still scoped, so `report(h)` quotes them.
  `soft_modes` reads a WP-1325 `BlockJacobian` block by block (it raised
  `TypeError` there before); on random blocks it matches the dense matrix to
  1e-9. The exchangeability scan is not run: the ruling named the two tables.
  No threshold, code or field is added: the report's existing
  `SOFT_MODE_NOTABLE_EIGENVALUE` now sees a joint fit's modes. *Measured* on
  `tests/test_joint_report.py`'s LaB6 pair (cell, scales, backgrounds, zeros
  free, a peak declared at 30° in pattern 1): on `main` both reports' tables
  are empty; here the worst pair is the shared `a` with pattern 1's zero
  (ρ = 0.879), the softest mode (eigenvalue 0.087) joins `a` with both
  patterns' zeros, and the peak is screened in pattern 1 alone. The four new
  tests fail on `main` `e4ddbcda` and pass here.

- **2026-10-31** — review round on #1205 (task 7's census closed). The
  maintainer ruled on the three open questions. (1) *Lindemann bound for a
  shared B*: tested against the **loosest** bound among the histograms that
  hold it, the message naming that histogram, since the case arises only with
  per-histogram cells and the tightest or histogram 0's bound would report one
  cell's reading as a fact about the B. Built here: `_large_biso_once`
  (`multi.py`) over `strategy.staged.biso_over_bound`, which
  `check_biso_plausible` now words; a per-histogram B keeps its own cell's
  bound, and a single fit's findings are unchanged.
  `test_a_shared_biso_is_tested_against_the_loosest_cell` fails on the
  histogram-0-first rule (B = 20 shared over cells 1x and 3x in a: flagged
  there, silent here). (2) *Per-histogram screens*: the identifiability tables
  on the joint matrix, the declared-peak screen per histogram; adds output, so
  its own change, listed above as a new item. (3) *Joint `parameters()`*: yes,
  under that name, read-only first; listed above. The two stale `_ticks`
  references (`model/forward.py`, `tests/test_tick_positions.py`) now name
  `_build_result` and `_tick_rows`. Task 8 stays open.

- **2026-10-28** — task 7's `_ticks` fold, from outside (claim #1124). The
  joint path's tick loop is gone: `refine._tick_rows` is the one builder, and
  `refine._build_result` and each histogram of
  `MultiHistogramRefinement._build_result` call it. A joint fit's magnetic
  phase now draws its `"<phase> (magnetic)"` row in each neutron pattern
  (issue #278); an X-ray pattern, which does not see the moment, keeps one row.
  *Measured*: `tests/test_magnetic_tick_row.py::test_a_joint_fit_draws_the_magnetic_row_in_each_neutron_histogram`
  fails on `main` `2cf63737` (`['MnF2']`, the four magnetic-only reflections
  on the nuclear row of the λ = 2.4 Å pattern) and passes here. A single fit's
  `ticks`, `tick_hkl`, `tick_support` and diagnostic codes are byte-identical
  to `main` on five fits (MnF₂ k = 0, a k = (0,0,½) supercell, a nuclear
  phase, MnF₂ under X-rays, LaB6 with a declared peak; one SHA-256 over all
  five). `tests/test_extra_components.py`'s joint test calls `_tick_rows`,
  since `_ticks` is gone. *Also folded*, each a move-and-call:
  `refine._merge_unresolved` (the merge by driver after a second solve, which
  `Refinement._run_stage` kept inline and `multi.py` copied);
  `MultiParameterTable._canonical` for `_specimen_path`'s non-ADP branch and
  the QPA `where_of` (an ADP site keeps its own rule); and
  `strategy.staged._correlation_findings`, `check_guards`' correlation and
  flat-direction loop, which `_top_diagnostics` copied. Every whole result
  (run-clock keys dropped) of six single fits and seven joint fits hashes the
  same before and after these three; a mutant of each shared function turns a
  test red (the merge rule is pinned directly in
  `test_cell_runaway_safety.py`, since no fit reaches a second-solve escape).
  *Open*: the Lindemann bound's histogram, the per-histogram screens and a
  joint `parameters()`, for the maintainer's ruling; task 8 (measured on
  #1124).

- **2026-10-26** — tasks 1-3, 5 and 6 merged from outside as PR #1128
  (`1ba6c216`), after four review rounds. A joint fit's structure guards now
  read every pattern, its `CELL_RUNAWAY` names a driving `vars.` coefficient,
  `PHASE_HELD_IN_PATTERNS` records a per-pattern hold of a phase's structure
  or scale, and `for_histogram(h)` keeps its ticks' hkl, the phase agreement
  and the findings that name pattern h. *Gated*: #1136 and #1128 stacked onto
  main `c0d701cd` as `669ab69a`; `[dev,jax]` venv, macOS arm64, Python 3.12,
  nothing else running; fast selection 11 914 passed, 199 skipped, 28 xfailed;
  the whole `-m slow` suite 419 passed, 12 skipped, 15 xfailed. #1128's head
  took one sync commit (`a4196dcb`, the WP index after #1136), and main after
  the merge is identical to the gated tree. *Gotchas*: a finding's path in a
  joint result now reads `hist.<h>.` for a per-pattern parameter, which the
  1.11.0 Upgrading list carries; the contributor's entries below are in
  oldest-first order, against the template. *Next*: task 4's choice (the joint
  support screen against WP-1523's z, measured above but not wired), task 7's
  census, task 8. The claim issue #1124 stays open for them.

- **2026-10-23** — created by WP-1341's close, on the maintainer's decision
  that day to close 1341 and forward its open items to one new WP. It holds
  1341's three open questions (WP-1523's test, the `multi.py` census,
  `STAGE_FREED_NOTHING` beside its histogram), the four open items and
  rendering notes 1325 forwarded on 2026-10-14, WP-1986's view gap and the
  `SCALE_B_INSEPARABLE` rendering. No open WP owned them: 1421 owns the fresh
  compile, 1335 the report's cost, 2004 fences joint-fit code out, and 1325
  had forwarded its joint items to 1341. Each line number in Context was
  checked against the `wp-closeouts` tree that day.

- **2026-10-23** — built tasks 1-3, 5 and 6 as planned on #1124 (taken by
  @mustachefeeling); task 4 measured and not wired; 7 and 8 left open with
  their findings below. Each built task has a test in
  `tests/test_joint_report.py` § WP-2028 that fails on `main` `12f459e5` and
  passes here: 10 of the 13 new items fail on `main`, and the other three are
  controls that pass on both. *Done*: (1) `_specimen_once` asks the ADP and
  both Biso guards of every histogram's table and model, one finding per path
  as the joint result spells it. On `main` a negative B set in histogram 1
  alone through `SharingMap(per_histogram=["phases.0.atoms.*.biso"])` fired
  nothing, and one in histogram 0 alone fired under the bare path. Here each
  fires as `hist.<h>.phases.0.atoms.0.biso` in the histogram that holds it; a
  shared negative B is one bare finding, as before. (2)
  `_vars_driven_cell_escapes_multi`, the joint twin of
  `refine._vars_driven_cell_escapes`, feeds the joint `CELL_RUNAWAY`: a
  parametric cell walked 30 % along `vars.a_0` is named with `vars.a_0` and
  both histograms' `hist.<h>.phases.0.cell.a`, "not put back". On `main` no
  `CELL_RUNAWAY` fired. (3) `PHASE_HELD_IN_PATTERNS` (info, tier 1): one
  finding per phase whose `hist.<h>.` structure the answer's support hold
  kept, `value` the pattern count, read off `StageResult.held`; parametric
  targets, the ridge and moment holds left to their own codes. (5)
  `for_histogram` copies `tick_hkl` and `phase_agreement`, and the joint top
  level passes histogram 0's `tick_hkl`. (6) `for_histogram(h).diagnostics`
  adds the top-level findings whose `where` names a `hist.<h>.` row,
  `STAGE_FREED_NOTHING` with `value == h`, and once each the fit-wide
  `SCALE_B_INSEPARABLE`, `PARAMETRIC_OUT_OF_RANGE`, `PARAMETRIC_FORM_REJECTED`
  and `STAGE_PATH_UNKNOWN` (`schemas.results.FINDINGS_IN_EVERY_VIEW`).
  `FitReport` carries no diagnostics on either path, so the view `report(h)`
  reads is where they sit. Whether a row with `equations` quotes
  `parametric_value()` beside it is not decided here. *Measured, task 4*
  (`.venv` `[dev]`, macOS arm64, readings at each fit's answer; screen /
  WP-1523's z on histogram h alone / WP-1523's z on the joint covariance's
  marginal): the LaB6 pair 1026.8 / 1024.7 / 1024.7 and 867.5 / 866.0 / 866.0;
  #481's seen frame 0 beside the blank seed-107 frame, per-histogram phase,
  blank histogram 3.73 / 1.60 / 1.60, so the screen refines the blank
  pattern's own cell where either WP-1523 reading would hold it; two blank
  frames (7 and seed 107) sharing a cell, 2.60 / 1.33 / 1.33 and 3.71 / 1.58 /
  1.58, so the joint fit refines the shared cell against noise with no
  `PHASE_UNCONSTRAINED` (max screen 3.71), where quadrature of the singles
  reads 2.06 and the max joint marginal 1.58, both unseen. The ZrMo₂O₈ ramp
  is not held on the Mac that measured this and was not fetched, so what
  moves in `PARAMETRIC_FORM_REJECTED`'s pattern set is not measured.
  *Open*: task 4's choice, task 7's census (listed in the PR; `_ticks` lacks
  the single path's magnetic tick row, issue #278, and was not folded since
  that moves a joint result's ticks), task 8.

- **2026-10-24** — review round 1 on #1128 (items 1-6): a phase held in every
  pattern is left to `PHASE_UNCONSTRAINED`; the ridge exclusion reuses
  `refine._DISPLACEMENT_PATH` (so `adp.k` columns count); an ADP site is
  scoped by the columns that move it (`adp.k` and `u11`..`u23`), and
  `_parameters` reads a tied row's shared-ness off its tie sources
  (`_row_shared`); `OCCUPANCY_ABOVE_ONE` is asked of every histogram
  (`_occupancy_once`); the Upgrading sentence names the `hist.<h>.` path
  change; the audit row's ambiguity is 1 with the `phase_support_sigma`
  evidence. Item 7 (rebase onto #1103, and who names the patterns where only a
  scale was held) waits for #1103 to merge. Follow-ups left: shared helpers
  for `_merge_unresolved` and `_specimen_path`, a test crossing
  `FINDINGS_IN_EVERY_VIEW` with `DIAGNOSTIC_HELP`, and the Lindemann bound's
  histogram.

- **2026-10-25** — review round 2 on #1128 (item 7): rebased onto main after
  #1103 merged (one conflict class: `docs/releases/1.10.0.md`, whose Upgrading
  section is now a list, so the `hist.<h>.` sentence is an entry there).
  Checked the scale-only hold: with a pattern holding a phase's scale under
  #1103 and another pattern seeing the phase, `PHASE_UNCONSTRAINED` is silent
  and `_per_pattern_hold_diagnostics` dropped `.scale` rows, so nothing named
  the pattern. It now counts a `hist.h.phases.i.scale` row as a hold in
  pattern h, one finding per phase with its structure rows, its message
  saying the scale is the value handed in; a phase held in every pattern, and
  a shared scale, stay `PHASE_UNCONSTRAINED`'s, which names its histograms.
