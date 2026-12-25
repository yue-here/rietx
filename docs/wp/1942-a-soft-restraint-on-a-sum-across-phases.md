# WP-1942 — a soft restraint on a sum of parameters across phases

Milestone: unscheduled · Status: ✅ 2026-12-23 — closed: a soft restraint on a linear sum of parameters across phases, and one call that builds it for a conserved element ratio (PR #1642)
Track: Coming from another code
Depends on: —

## Goal

A refinement can carry a soft restraint on a linear sum of parameters,
√w·(Σ c_k·p_k − target)/σ, where the paths may belong to different phases.
A helper builds the coefficients for a conserved elemental ratio from the
phases' element counts and cell volumes, so issue #212's
Cu/(Ca+Al) = 1.935 is one call.

## Context

**The use case (issue #212).** A supported-catalyst reduction series loses
only oxygen, so the elemental ratio Cu/(Ca+Al) keeps its as-prepared value of
1.935 throughout. Diffraction alone cannot split the unaccounted mass
between two phases: moving one of them 17 wt % costs 0.2–0.5 pp of Rwp. The
stoichiometry separates them decisively, since the two candidate partitions
imply 2.115 and 1.266.

**Why it is linear.** Moles of element E are proportional to
Σ_p S_p·V_p·n_{E,p}, and the (ZM)_p cancels. So the ratio r = Cu/(Ca+Al) is
the row Σ_p a_p·S_p = 0, with a_p = V_p·(n_{Cu,p} − r·(n_{Ca,p} + n_{Al,p})).
The partials are constant, and no expression language is needed.

**The seams, checked at `f11e22d3`.**
- `Structure` (`schemas/structure.py`) has one field, `phases`.
- `Phase.restraints` holds `BondRestraint`, `AngleRestraint` and
  `ValueRestraint`. A `ValueRestraint.path` is already any dot-path in the
  model tree, so a single-path row may name another phase today. A
  multi-path row has no type.
- `model/restraints.py`: `resolve_phase_restraints` compiles a phase's list
  to items, and `_Value.phase` is already `int | None`. A structure-level
  item can therefore carry `phase=None`. `restraint_residual`,
  `restraint_partials` and `summarise_restraints` read the items.
- `model/rows.py`: `BLOCK_ORDER` ends in `soft_restraint`. WP-1119's seam note
  said a new block. A new item kind inside `soft_restraint` may be enough,
  and it inherits the statistics exclusion (restraint rows stay in the
  covariance and out of Rwp, Durbin-Watson and Bérar-Lelann) and the stage's
  c_w (`Stage.restraint_weight_scale`). Task 1 decides.
- `model/geometry.py` calls `restraint_partials` at σ = weight = 1 for every
  reported geometry esd. A new item kind must be handled there, or excluded
  there by name.
- `optimize/qpa.py`: `phase_zmv(...)` computes `element_counts`, the
  occupancy-weighted atom count per element per cell.
  `PhaseQuantity` (`schemas/results.py`) does not carry it.
- `refine.py`: `RESTRAINT_TENSION_SIGMA = 3.0` and
  `_restraint_tension_diagnostics` flag a row the data pulls more than 3σ
  from its target, per pattern. `sequential.py`'s
  `SEQUENTIAL_PERSISTENT_FINDING` aggregates any code fired in over half a
  series' patterns, counted per (code, path). A multi-path row needs one
  stable `where` key, or the series count splits across its paths.

**What runs today, measured at `f11e22d3`.** Two synthetic cubic phases
(rock salt and Si, Cu Kα1, 20–110°, step 0.02°, true scale ratio 1/0.6). The
spelling: `add_variable("excess", ..., vary=True)`, then
`tie("phases.0.scale", {"vars.excess": 1/a0, "phases.1.scale": -a1/a0})`,
then a `ValueRestraint(path="vars.excess", target=0, sigma=...)`.
- With `"vars.*"` added to the first stage of `mccusker_default`, the fit
  converges. The scale ratio is 1.675 against 1.667 true, and `vars.excess`
  has an esd.
- With the preset unchanged, the plan replaces the vary flags (WP-1208), so
  the variable stays at its start value. Phase 1's scale went to its floor,
  and `MODEL_FAR_FROM_DATA` and `RESTRAINT_TENSION` fired.
- Three costs stay with the workaround. One scale becomes a dependent of
  two sources, so its bound reaches the solver only as an enclosing box,
  and a corner outside it raises on write-back after the solve (skill
  `references/surprises.md` § 8.22). The σ is in scale units, where the
  user means a σ on the ratio. And the caller must know to free `vars.*`.

The probe script is `scratchpad/t212/probe.py` in the 2026-10-11 triage
session. It is 50 lines and is restated by the first test this WP writes.

**The issue's fences, adopted.**
- **Soft, with an honest σ, and self-reporting.** Real phase weights do
  change. A mixed intermediate can form and disappear, and a hard constraint
  would hide it.
- **Coefficients from occupancies are frozen at declaration.** Chaining
  derivatives through refined occupancies is out of scope. A stage that
  frees an occupancy of a phase in the row makes the coefficient stale, and
  that must be reported, never silent.
- **No series-level pool or tie.** It cannot express a ratio, and it blurs
  the line between `sequential` (chained fits) and `multi` (one joint
  residual).

**Prior art, concepts only.** TOPAS states a constraint as a `prm` and an
equation over named parameters. GSAS-II carries linear constraints and
equivalences as (coefficient, parameter) lists. The (path, coefficient) pair
form here follows WP-1119's decision 4, which kept strings out of storage.

**Issue #349's three exports come with this WP** (from the 2026-10-11 issue
triage; WP-1325's mailbox, 2026-09-21): `rietx.navigate` (#349, fenced at
v2+) reads the same quantity. The three: `PhaseQuantity.element_counts:
dict[str, float]`; a weight-fraction covariance beside the existing
`weight_fraction_stderr` diagonal; and `FitReport.unidentified_phase`
(`present`, `n_foreign`, `n_shift_matched`, `strongest_two_theta`), which a
program today recovers by parsing `layer0_actions` for
`add_impurity_phase`. Rechecked at `6f704aaa5` (2026-11-17): none of the
three exists; `optimize/qpa.py`'s `ZMV.element_counts` is still internal.
The third shares no code with the row and may split off if it grows.
**Decided 2026-09-21** (posted on #349): when `navigate` is cut, the nominal
composition is an argument to `sample_from_result`, never a field on a
result, which records measurements only. The same rule binds the ratio
helper here: the declared ratio is an input, and no result field stores it
as if measured.

**The reporter's answers to task 1's two questions** (from the 2026-10-13
triage, #212; posted 2026-10-12). (1) The row lives on
`Structure.restraints`: a row over several phases has no single owner, and
in one phase's list it dangles when phases are removed or reordered or the
phase is copied into a structure where its paths do not resolve; the
per-phase union stays for rows inside one phase. (2) It is an item inside
the `soft_restraint` block, not a new `BLOCK_ORDER` entry:
r = (Σ aᵢ·pᵢ − t)/σ is `ValueRestraint`'s form generalised to (path,
coefficient) pairs, with the same χ² term and `RESTRAINT_TENSION`
reporting. Checked against the tree at c3d0367: `_Value`
(`model/restraints.py:100`) holds one `path` and the block makes one row
per item (`CompiledRestraints.n_rows`), so the item shape fits without a
new block. Task 1 records the maintainer's decision.

**What WP-1912 left to reuse** (from the 2026-10-13 triage, #727). The
floating-origin centroid landed without this item, as a row block of its own
(`origin_restraint`, `model/origin.py`), because its restraint has no σ and
the soft-restraint block's √c_w would free the origin at c_w = 0. What this
item reuses is the shape: a linear row whose partials are a constant matrix
over entry paths, chained through C (`origin.origin_partials`, beside
`restraints.restraint_partials`).

**The tier of each rule this WP adds** ([generality § The rule](../milestones/generality.md#the-rule)).
The row is arithmetic on the caller's own prior (tier 1, Waser 1963), and
the helper's coefficients are physics (tier 1, Hill & Howard 1987's
W ∝ S·ZMV). `RESTRAINT_TENSION` reuses its existing 3σ threshold. The
stale-coefficient report is arithmetic (a coefficient is a function of the
occupancies it was computed from), reports and acts on nothing, so it has no
kind of ambiguity. No published reference exists for the worked case: it
ships verified on synthetic known answers and not yet validated.

**2026-11-22, from the issue triage (#212): this WP is in PR #1642.** The
PR is mustachefeeling's, open at `4a8b86278`, mergeable, with checks green
on 2026-11-22. Its claim matches the issue and the 2026-10-13 decisions:
`LinearRestraint` on `Structure.restraints`, (path, coefficient) pairs in
the `soft_restraint` block, and `elemental_ratio_restraint` for a
conserved ratio. The issue's hard-constraint form is served apart, by
WP-2118's `Refinement.tie(path, expression=...)` (✅ 2026-11-07). The PR
carries no closing keyword by design, so #212 is closed by hand once
#1642 merges, naming both.

## Non-goals

- Nonlinear expressions over parameters. That is the formula tie
  (`Refinement.tie(path, expression=...)`, WP-2118; *superseded in part
  2026-11-17*: `Parameter.expr` left the schema at 0.61 and the DSL landed
  as ties over named variables, not as restraints).
- A hard linear constraint. `Refinement.tie` with several sources is one
  already (WP-1119).
- A parametric function of the series axis. That is WP-1325.
- A trigger on a consecutive run of tension across a series. The majority
  rollup exists. Measure a case it misses before building another.

## Tasks

- [x] Decide where the row lives: `Structure.restraints` (the issue's
      proposal and 1119's seam note) or a `LinearRestraint` kind in the
      existing per-phase union. Decide whether it is a new `BLOCK_ORDER`
      block or an item kind in `soft_restraint`. Record both in this file.
      *Decided 2026-10-13 (the maintainer, through the issue triage; #212):*
      the row lives on `Structure.restraints`, and it is an item kind inside
      the `soft_restraint` block, not a new `BLOCK_ORDER` entry: the
      reporter's answers in § Context, taken as written.
- [x] The schema type, (path, coefficient) pairs plus target, σ and weight,
      with its JSON round-trip and the `SCHEMA_VERSION` or project-format
      bump it needs. *Done 2026-11-17:* `LinearRestraint` (`terms` as
      `TieSpec.terms` stores them) on `Structure.restraints`, additive under
      the open 0.62 (no bump; its note is `docs/contracts/schema.md`'s
      "Also in 0.62 (WP-1942)"); carried and
      renumbered through `carry_restraints` like a phase's own list.
      *Note 2026-12-06:* 1.13.0 shipped 0.62 on 2026-11-29, so the note is now
      `docs/contracts/schema.md`'s "Also in 0.63 (WP-1942)", beside the others
      added after the cut. *Corrected 2026-12-23:* 1.14.0 shipped 0.63 without it, so the
      note is under 0.64.
- [x] Compile, residual and analytic partials; the geometry-esd path
      handles or excludes it; `summarise_restraints` and
      `RESTRAINT_TENSION` report it under one stable `where`. *Done
      2026-11-17:* `_Linear` in the soft-restraint block, key
      `restraints.<index>`; geometry builds its own items and never sees it.
- [x] The elemental-ratio helper: coefficients from `element_counts` and
      cell volumes, σ stated on the ratio, and a report when a stage frees
      an occupancy of a phase in the row.
- [x] The three #349 exports from § Context. *Done
      2026-11-17 (a lane):* `PhaseQuantity.element_counts`,
      `QuantitativePhaseAnalysis.weight_fraction_covariance` (phase order,
      `None` where an esd is, rows summing to zero) and
      `FitReport.unidentified_phase`, a projection of the evidence
      `layer0_actions` words its `add_impurity_phase` from
      (`layer2._impurity_evidence`). *2026-12-24:* removed before any release,
      with that suggestion (WP-2004).
- [x] Tests: the probe above as a regression, a synthetic two-phase series
      where the ratio decides the partition, cross-backend agreement for the
      new partials (`tests/test_cross_backend.py`); obs/calc/diff PNGs to
      `tests/output/`.
- [x] Manual: Part 1 `using/constraints.md` (restraint vs constraint, the
      worked ratio); Part 2 the row's equation with its *Source* line.
      *Done 2026-11-17:* the manual has moved, so Part 1 is
      `guides/restrain.md` § Restrain a sum across phases and Part 2
      `theory/restraints.md`'s `par-linear-restraint` and
      `par-ratio-restraint` (their own page since ffdb353e9, when
      `theory/parameterisation.md` crossed its size cap on the merged tree).
- [x] Skill: a reference row for the new restraint kind and the ratio
      helper, keyed by their names. *Done 2026-11-17:* one
      `references/diagnostics.md` row, keyed by `LINEAR_RESTRAINT_STALE`,
      naming `LinearRestraint`, `elemental_ratio_restraint` and the
      flat-partition trap; the API rows are the regenerated `api.md`.

## Acceptance

The issue's worked case, reduced to a synthetic two-phase pattern where
diffraction alone leaves the partition flat: the restrained fit recovers the
true weight fractions within their esds, and `RESTRAINT_TENSION` fires when
the declared ratio is wrong by 5σ.

*Met 2026-12-23, with the last clause read as the physics allows.* Where the pattern cannot see
the partition, nothing pulls against the restraint, so it sits on its target whatever ratio was
declared, and no check on its residual can fire. `RESTRAINT_TENSION` fires where the data measure
the partition (−3.6σ for a ratio declared 5σ off). The tests pin both halves, and the review of
2026-11-24 on PR #1642 accepted that as the acceptance.

```sh
.venv/bin/python -m pytest tests/test_restraints.py tests/test_cross_backend.py tests/test_qpa.py
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #212 (the use case, the linearity argument and the fences); issue
  #349 (the three exports).
- WP-1119 (named variables and multi-source ties; decisions 3 and 4);
  WP-1325 (parametric series, which names #212 as one instance).
- Hill, R. J. & Howard, C. J. (1987). *J. Appl. Cryst.* 20, 467-474 — the
  weight-fraction relation W_p ∝ S_p·(ZMV)_p the coefficients rest on.

## Handover log

- **2026-12-23** — closed. A refinement can hold a sum of parameters from several phases near a
  value, and one call builds that sum for an element ratio that a reaction conserves. PR #1642
  (Michael Gaultois) merged on 2026-12-23 through #2561. Entry from that merge round, docs only (PR #2567).
  - *Measured, by the review on the merged tree* (Windows, Python 3.12): 2250 passed, 164 skipped,
    2 xfailed and 1 failed. The failure was the size cap on the skill's `api.md`, which PR #2559
    fixed in the same merge. The row's residual agrees with the closed form to 1e-13 of an esd.
    Re-run here on the merged tree: the row's own tests, the restraint and the
    phase-fraction files, 174 passed; the backend agreement file, 195 passed, 287 skipped (no jax or
    torch in this environment) and 2 xfailed.
  - *Follow-ups, each with an open owner.* Two on the diagnostics are in
    [2005](2005-refine-py-codes-and-literals.md)'s `### Inherited`: a declared restraint is dropped
    in Le Bail and Pawley without a word, and what `LINEAR_RESTRAINT_STALE` prints. The exported
    phase-fraction table and the series trajectory do not carry the two new fields (#1653), which is
    [2073](2073-the-qpa-record-says-what-its-fraction-rests-on.md)'s. PR #2136 (open) retires
    `RESTRAINT_TENSION`, so it takes this WP's tests and pages with it.
  - *Issue #212 is still open.* The PR carries no closing keyword by design. It is closed by hand,
    naming PR #1642 for the soft form and WP-2118 for the exact one. The comment is drafted and
    waits for approval.
  - *Next:* nothing here.

- **2026-11-22** — #1653 item 3 closed here, as the maintainer asked there:
  `gui/session._as_structure` refuses a list member carrying
  structure-level `restraints` (`where` `structure.<i>.restraints`), naming
  the member and its phases, rather than dropping the rows. Carrying them,
  re-keyed to the joined phase indices, waits for the GUI form that first
  produces them. An empty or absent list joins as before; a single
  structure keeps its rows.
  - *Measured* ([dev], darwin arm64, on 2cf3f9b34's tree, the workstation
    unreachable): the new test fails on the PR head (200, the silent drop)
    and passes with the change; fast suite `-n 4 --dist loadgroup -m "not
    slow"` 15162 passed, 447 skipped, 32 xfailed, 0 failed;
    `tests.reader_output` exit 0; `tests.rulebook_limits`,
    `tests.release_notes --check` and ruff clean.
  - *Next:* review of #1642.

- **2026-11-17 (later)** — gates run on the final tree, follow-ups filed,
  PR #1642 marked ready. Current main (13 commits) merged in cleanly first,
  so the counts below are the merged tree's.
  - *Measured:* fast suite on the workstation (Linux x86_64, `-n 8 --dist
    loadgroup -m "not slow"`, after a 4-file canary of 436 passed, 0 failed):
    3 failed, 14893 passed, 283 skipped, 32 xfailed on cf1ae813b. All three
    were rows the new code owed: `LINEAR_RESTRAINT_STALE` had no silence
    pair (`tests/silence.py`) and no joint-fit scope (`multi.DIAGNOSTIC_SCOPES`,
    absent: a joint fit refuses soft restraints), and the GUI help-key
    fixture lacked its key; fixed in 8ee692b02, after which those three files
    pass (5, 129 and 37) and `test_audit_table` 23 ([dev,jax], darwin arm64).
    `rietx_vale.sh` (the CI Vale step) 0 errors; `tests.reader_output` exit 0
    (unchanged against the merge-base); `test_docs_consistency` 26 passed;
    ruff clean.
  - *Filed:* #1653, the small follow-ups named below (the QPA table export
    and the series trajectory do not carry `element_counts` or
    `weight_fraction_covariance`; the GUI list join drops structure-level
    rows).
  - *For the maintainer:* the Acceptance asks `RESTRAINT_TENSION` to fire on
    the flat-partition pair when the ratio is wrong by 5σ; measured, it
    cannot there (no data pull on the partition), and fires only where the
    data measure it. The tests pin both halves; whether that is the
    acceptance wanted is his call. The tier of `LINEAR_RESTRAINT_STALE`
    (tier 1, arithmetic) is for his read.
  - *Next:* review of #1642.

- **2026-11-17** — every task built, review fixes in; PR #1642 (draft), its
  fast suite and handover steps still owed. A refinement can now hold a sum of
  parameters across phases near a target as a soft observation, and one call
  turns a conserved elemental ratio (issue #212's Cu/(Ca+Al)) into that row.
  On a synthetic pair whose partition the pattern cannot measure (Cu and Ni
  on one fcc cell, unrestrained W_Cu ± 0.97) the ratio row recovers the
  weight fraction to 0.643426 ± 0.0032 against 0.643425 true. The flip side,
  measured and pinned: where the data cannot see the partition, a wrong ratio
  is met silently and `RESTRAINT_TENSION` cannot fire; it fires (−3.6σ) only
  where the data measure the partition (Cu, Ni on their own cells). The three
  #349 exports landed too.
  - *Done:* `LinearRestraint` on `Structure.restraints` (open schema 0.61, no
    bump; *0.62 once main's WP-2107 bump merged in, its note in
    `docs/contracts/schema.md`*); `_Linear` in the soft-restraint block
    keyed `restraints.<k>`, with the cross-backend row `toy_linear` (numpy
    and jax agree); carried through edits by the phase list's place rule; `elemental_ratio_restraint`
    (`model/restraints.py`) and `LINEAR_RESTRAINT_STALE` (read off the values
    against the row's declared `occupancies`, so an earlier stage or a series
    carry is seen); `PhaseQuantity.element_counts`,
    `QuantitativePhaseAnalysis.weight_fraction_covariance`,
    `FitReport.unidentified_phase` (a lane); manual `guides/restrain.md` and
    `theory/parameterisation.md` (`par-linear-restraint`,
    `par-ratio-restraint`; *moved to `theory/restraints.md` in ffdb353e9*);
    skill row in `references/diagnostics.md`.
  - *Review:* a read-only reviewer found four bugs (a row deleted in an edit
    that renumbers phases was silently re-read; a trailing phase removed
    refused the edit; the stale check saw only the last stage; a misspelt
    element built a row) and an inverted σ statement (it is σ·D₀/D away from
    the declared scales); all fixed in fb126f579 with tests. Generality:
    `LINEAR_RESTRAINT_STALE` judged *weak* because it reports no size of the
    change; the message now quotes each occupancy's declared and current value.
    A refined cell volume also moves a coefficient and is not reported (stated
    in the docstring and the theory page).
  - *Measured* ([dev,jax], darwin arm64): `tests/test_linear_restraint.py` 24
    passed; a touched-area selection (restraints, qpa, cross_backend,
    schemas, manual_api, help, audit, planarity) 670 passed, 115 skipped
    before the review fixes; `tests.reader_output` exit 0 (unchanged); Vale
    over the manual 0 errors before the review-fix prose edit.
  - *Not done:* the fast suite on the final tree; Vale re-run after fb126f579;
    the PR body. `io/exporters.py` and `schemas/sequential.py` do not carry the
    new QPA fields; the GUI's list-payload join (`gui/session.py` near 4170)
    would drop structure-level rows (the GUI cannot author them).
  - *Next:* run the fast suite (on the workstation, canary first), re-run
    `rietx_vale.sh`, rewrite the PR body from this entry, mark #1642 ready.

- **2026-10-11** — created, from the 2026-10-11 issue triage (issue #212).
  Checked against the tree at `f11e22d3`: every seam the issue names exists
  as described, `Structure` holds no cross-phase list, and a variable plus a
  multi-source tie plus a `ValueRestraint` already expresses the row when
  the plan frees `vars.*`. No open WP owns it: WP-1119 (✅) decided on
  2026-09-04 that the row is a WP of its own, and WP-1325's mailbox and
  ROADMAP both recorded that nobody had cut it. WP-1340 touches
  `PhaseQuantity` for mole fractions and takes none of the three exports.
  *Next:* task 1.
