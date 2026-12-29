# WP-2029 — Whether the centroid fixes a polar origin by default

Milestone: unscheduled · Status: 🔄 2026-12-15 — task 3's centroid question ruled and built; the default on #727 waits on the maintainer
Track: What fires, and what stays silent
Depends on: — (1912 soft, closed 2026-10-23: it built both modes and measured the default)
Priority: P3 2026-10-23 — a workaround covers it: an unfixed origin is flagged by `FLAT_DIRECTION` on the result, and both fixes exist opt-in (`Refinement.hold_floating_origin()`, `Phase.floating_origin = "centroid"`)

## Goal

The maintainer decides on #727 whether `Phase.floating_origin` defaults to
`"centroid"`. Before that call, the centroid works in a joint fit, costs a
polar fit no extra forward evaluations, and has no open review finding. If the
default flips, documents written before it replay unchanged and the release
notes say what moved.

## Context

**What WP-1912 shipped** (closed 2026-10-23, issue #727). In a polar space
group (P 6₃ m c, P 4 m m, Cc, P 1, …) the whole structure can shift along the
polar axis without changing any intensity. A fit that frees every coordinate
along it has a flat direction. Unfixed, TRF walks the pair to z ≈ 21 000, and
each z is quoted at half the honest esd.
- `crystallography.wyckoff.floating_origin_basis(space_group)` returns the
  translations that commute with every rotation of the group (ITA Part 15).
  A physics oracle holds it on all 564 gemmi settings.
- `Phase.floating_origin: Literal["hold", "centroid"] | None = None`
  (`schemas/structure.py`; schema 0.52 added `"hold"`, 0.54 added
  `"centroid"`, and the current schema is 0.59). `None` builds the table every
  earlier version built.
- `"hold"`: for each floating direction, `ParameterTable` holds the first atom
  DOF that a shift along the direction moves, through `Entry.held`. It skips a
  direction where the caller's own ties or holds already fix the origin
  (`_origin_floats`, an exact solve on the affine block).
  `ParameterRow.origin_axis` gives the row its `held_because`, and
  `ParameterTable.held_by(path)` answers `"caller"`, `"origin"` or `None` for
  every verb. `Refinement.hold_floating_origin()` sets the field, and `unhold`
  on the held DOF sets it back to `None`. A joint fit's per-histogram tables
  hold the same atom (`multi._joint_origin_findings`).
- `"centroid"`: Flack & Schwarzenbach (1988). It adds one restraint row per
  floating direction, Z_p = Σₙ aₙ·Δ_pᵀ(xₙ − xₙ⁰) = 0 (eq 9), with x⁰ the
  stage's start. The solve meets the row exactly at any weight (eq 11). The
  weights aₙ change only the covariance. They solve aₘ·Σ_{n≠m} aₙ = bₘ (eq 21)
  by the (A6) iteration, with a Brent solve on S = Σa as a fallback. bₘ is the
  unrestrained normal matrix's diagonal block for site m,
  Σ_p ‖J·αₘ,ₚ‖²/P. *(Superseded in part 2026-12-09: it was a central
  difference; since this WP's task 2 `model/origin.site_curvatures` builds it
  from the analytic coordinate columns, and the difference,
  `site_curvatures_fd`, is kept for a phase with a moment on a site.)* The rows are a block of their own,
  `origin_restraint`, last in `model/rows.BLOCK_ORDER`. They are never
  `soft_restraint`, whose c_w = 0 would silence them and free the origin. They
  are added only where the stage's free set realises the slide
  (`ParameterTable.origin_slides`), since on a fixed origin the same row would
  bias the structure. A direction only one site can move along is held as
  `"hold"` holds it. An (A5) failure clips toward a hold (`A5_CLIP`).
- Diagnostics: `ORIGIN_FIXED_ON_POLAR_AXIS` (info) names the phase, the
  group, the direction, and the held atom or each site's aₙ/Σa.
  `ORIGIN_NOT_FIXED` (warning) fires where a freed column reaches a phase
  whose direction nothing fixes. Both carry a `suggestion`.

**Measured** (1912, 2026-10-13, `[dev,jax]`, Linux): the IUCr round-robin
`qarr/zincite.prn`, `compare.py`'s zincite standard, `mccusker_structural`:

| solver | `None` | `"hold"` | `"centroid"` |
|---|---|---|---|
| LM | Zn −0.00011(76), O 0.38271(76); `FLAT_DIRECTION`, `HIGH_CORRELATION`; 20 free | Zn 0, O 0.38283(152); 19 free | Zn −0.00011(105), O 0.38271(105); 20 free |
| TRF | Zn 21102.46729(76), O 21102.85011(76) | as LM | as LM |

Rwp is 0.114703 in all six fits, and the difference is 0.38283 in all six.
The centroid's ±0.00105 is the hold's ±0.00152 over 1.44 (√2 is 1.41). The
synthetic Cc (two rows) and P 1 (three rows) fixtures converge with no flat
direction (`test_one_row_per_floating_direction`). A default changes the
reported origin and the spread of esds. It never changes the structure, Rwp
or any interatomic distance. The centroid also keeps the free count, where
`"hold"` drops one per direction, so N − P, GoF and ΔBIC move only under the
hold.

**What a flip moves** (1912 flipped `"hold"` in a snapshot of `cc7ad7fc` and
ran the fast selection): four tests moved. They were the `toy_anomalous`
golden (zincite with `phases.0.atoms.*.dof.*` free;
`tests/test_backend_shim.py::_state_toy_anomalous`), two tests in
`tests/test_floating_origin.py` that pin the default, and the generated
`api.md`. No slow test frees a coordinate on a polar phase, and no shipped CIF
is in a polar group. A centroid flip has not been run.

*(Superseded 2026-12-09 by task 1: the refusal is gone, and a joint fit
builds the rows once per shared structure,
`model/origin.compile_joint_origin`. The paragraph below is the state it
replaced.)* **The joint fit refused the centroid** (`joint._refuse_centroid_origin`). A
shared structure is compiled once per histogram, so stacked origin rows would
count N times. WP-1995 (⬜) builds the once-per-structure placement for soft
restraints in a joint fit and names this refusal as the same problem. Its
Non-goals lift the refusal only if that falls out for free. A default that
makes every polar joint fit raise is not a default, so either the rows go in
once per structure or a joint fit falls back to `"hold"` and says so.

**The read-time pin.** No writer under `src/` uses `exclude_defaults` or
`exclude_unset`, so every document since 0.52 carries the field and one
older than 0.52 lacks it. A `Phase(...)` built in Python lacks it too, so a
`mode="before"` validator that reads a missing key as `None` would undo the
flip for every caller. The pin has to know the document's schema version, for
example through pydantic's validation `context` passed in at the read points.
`schemas/migrate.py`'s `READ_POINTS` lists every place a stored document is
read.

**Cost** *(superseded 2026-12-09 by task 2; the handover entry has the new
figures)*. `site_curvatures` ran 2·N·P full forward evaluations per compile
(N sites, P directions; a 60-site P 1 is 360). It runs once per stage that
slides a phase, again on a release re-solve, and in `suggest`'s probe. bₘ needs
only J·αₘ,ₚ, a fixed combination of the coordinate-DOF columns the analytic
Jacobian already builds (`CompiledModel.derivative_bases()`).

**Tier** ([generality § The rule](../milestones/generality.md#the-rule)). The
statistic, `floating_origin_basis`, is tier 1: a translation that commutes
with every rotation changes no intensity, and the oracle shows it. The action,
fixing the origin by default, is
[DESIGN § Rules](../DESIGN.md#rules) 1's first kind only if it passes the
unanimity gate. The tier-2 evidence is a citation: Flack & Schwarzenbach (1988),
and SHELXL restrains the centroid by default. Of the seven rietx-bench
programs, only GSAS-II was checked (1912, 2026-10-06). It computes polar axes
(`GSASIIspc.SGpolar`) but uses them in no refinement, and its solver drops a
parameter when the normal matrix goes singular. TOPAS and FullProf were not
confirmed, and the other four were not looked at. *(Superseded in part
2026-12-14 by task 5: all seven, Jana2020 and SHELXL are now surveyed in
[practice.md § A floating origin along a polar axis](../practice.md#a-floating-origin-along-a-polar-axis).
Among the Rietveld programs only Jana2020 says it fixes the origin unasked.)* So the default rests on tier
3's judgement ground. Fixing a flat direction looks unanimous. The dissent to
look for is about the convention: a caller who quotes a structure against a
published origin with one atom held is served by `"hold"`, and a caller's own
hold or tie already turns the derivation off. Which convention is chosen moves
no structure, Rwp or distance. The record is the field and
`ORIGIN_FIXED_ON_POLAR_AXIS`. `Phase` is not among `_audit.DEFAULT_SEATS`, so a
flipped default needs its row in `rietx._audit` (root CLAUDE.md, every
heuristic has a row). `/wp-handover` then sends the change to the
`generality-review` agent.

Licensing: SHELXL, TOPAS and FullProf are closed (papers and user
documentation only). BGMN is GPL, so concepts only.

**The maintainer's rulings of 2026-12-15 on task 3's centroid question**
(given in a session on the brief of the 2026-12-14 entry below; he accepted
Claude's picks for both cases).
- (a) *No reflection in range depends on the coordinate along the axis.* Do
  nothing. z never enters the fit, and its esd is already `None`, which says
  it was not measured. Evidence: zincite at 2θ 20-33.5° (only hk0 reflections)
  gives the same fit undeclared and under `"centroid"`, every z at its start
  with no esd, and no restraint row
  (`test_a_centroid_phase_no_reflection_can_place_along_the_axis_needs_nothing`).
- (b) *A `"centroid"` phase that a tie lets slide only with another phase.*
  Refuse it before any work, naming the fix: `"hold"` on one of the phases, a
  hold on one coordinate along the axis, or no tie. Without it no row is
  built and the pair walks: a research run on two tied ZnO phases ended with
  z at −12.1(3.6) under LM and 146.8(3) under TRF. The refusal mirrors the
  joint fit's refusal of a centroid shared in part across patterns
  (`check_joint_origin_sharing`). One centroid row built across the tied
  phases is deferred until a user needs it.

### Inherited

- **2026-12-17, from [2374](2374-the-agent-written-tests-measured.md) (the planted-error
  measurement of the agent-written tests): three results of the origin-hold code no fast
  test checks, and one message (PR #2218, PR #2251).** WP-2374 planted small errors, one at
  a time, in the lines PR #2218 and PR #2251 wrote and ran every fast test that executes
  each line. Each error below changes a result or a message, and no test fails. These are
  missing tests: no defect was found in the code. The judge's reading of each, and the test
  that would catch it, are in `2374-measure/rulings/rulings-*.json` under the fault id. Line
  numbers are those of `4e4e190eb`. Checked on main at `28b7054f2` (2026-12-17): every
  faulted line is still there and none is caught by a test changed since (how: WP-2374's
  handover entry of that date).
  - `_origin_held_now` (`refine.py`, 2218-02). No test has one edit both withdraw a phase's
    `floating_origin` and insert or remove an atom ahead of the held atom. The held paths
    are then released under their old numbers: the atom that was held comes back free, and
    another atom's DOF may leave the free set. Missing:
    `test_an_edit_that_moves_the_origin_hold_gives_the_old_atom_back` with
    `floating_origin=None` in the same edit.
  - `_run_stage`'s merged `lebail_settled` (`refine.py`, 2218-03). On a stage solved twice
    (stale windows, or a Pawley regroup) the flag should be `None` when no Le Bail partition
    ran. Negated, a Rietveld or Pawley refit stage reports `True`, and an unsettled Le Bail
    refit loses `LEBAIL_CYCLES_AT_CAP`. No test reads the flag on a refitted stage. PR #2218
    wrote the line; the flag is WP-1542's, which is closed. Missing: a Rietveld fit whose
    stage triggers the window refit, asserting every `StageResult.lebail_settled is None`.
  - `unhold` (`refine.py`, 2251-03, medium confidence). No test releases, in one call, a
    caller's coordinate hold and the partner's origin hold of a tied `centroid` pair. The
    early refusal is then missed, the hold leaves `_user_holds`, and `edit()` refuses
    afterwards in its own wording. Missing: a variant of
    `test_an_unhold_ending_a_partners_fix_is_refused_whole` whose hold is a phase-1
    coordinate DOF along the polar axis, asserting `_user_holds` is unchanged.
  - Message text (2251-01, -02). `check_origin_ties` (`model/origin.py`) writes "phase 1"
    for one partner and "phases 1, 2" for several, and `_refused_fix` checks other
    fragments.

- **2026-12-15, from [1986](1986-guides-and-theory-move-over-and-the-old-tree-retires.md)
  (closed): no polar-origin guide exists, and WP-1986 can no longer be told.** The manual
  task's "tell WP-1986" has no reader now. The polar-origin guide was a candidate outside
  WP-1986's 25 guides and was never written. If the default changes, the manual task updates
  `reference/data.md` § Floating origin and `theory/parameterisation.md` as written; a new
  guide would be a new WP.

## Non-goals

- What either mode computes: 1912 shipped both. This WP finishes them and
  decides the default.
- Soft restraints in a joint fit in general (WP-1995). This WP takes only the
  origin rows, and reuses 1995's placement if it has landed.
- Changing `FLAT_DIRECTION` or `HIGH_CORRELATION` (WP-1460 owns their dedup).
- Discrete origin choices of non-polar groups (`:1`/`:2`), and choosing an
  origin for a structure-solution search (WP-1515).

## Tasks

- [x] A joint fit takes the centroid. Either one origin row block per shared
      structure (not per histogram, unweighted by √w_h, below every
      histogram's data and background rows), or a fallback to `"hold"` in a
      joint fit, named in `ORIGIN_FIXED_ON_POLAR_AXIS`. Drop the polar arm of
      `multi._refuse_centroid_origin`. Test: a joint fit of two identical
      zincite patterns gives the single fit's z(O) − z(Zn) and one row per
      direction. Add a joint config to `test_cross_backend.py`.
- [x] Analytic curvatures. bₘ comes from the derivative bases instead of
      2·N·P forward evaluations. Check it against today's central difference
      on zincite, three P 4 m m sites and P 1 (eq 21 to 1e-3, eq 20 to 1e-6
      on the fit's Jacobian, as `test_three_sites_solve_eq_21_and_diagonalise_the_z_block`
      asserts now). Quote the compile time before and after on a 60-site P 1.
      `ORIGIN_FD_STEP`'s `_audit` row goes with the difference.
- [x] The other review findings left open on 2026-10-13, each with a test:
      - a stage whose second solve cannot slide the phase records only that
        solve, so the first solve's restraint goes unreported;
      - `hold_floating_origin()` on a phase declaring `"centroid"` returns
        `[]` and leaves the field (re-measured 2026-10-23). Decide whether it
        switches the mode or says why it did not;
      - a centroid phase whose sites scatter nothing gets no row and no
        `ORIGIN_NOT_FIXED`;
      - a cross-phase tie between two declaring phases makes `_origin_floats`
        report "fixed" while the joint shift is flat (no shipped fixture has
        one);
      - after `unhold` of the origin DOF, Zn's row reads `vary=False`, while
        after `edit(floating_origin=None)` it reads `vary=True` (re-measured
        2026-10-23). Make the two verbs agree;
      - one `unhold` matching both a caller's hold and the origin hold
        recorded two history nodes (2026-10-13; not re-checked since #929's
        item 4 changed what `unhold` lifts);
      - #929 item 1's GUI path: a literal `set_vary` on the origin-held DOF
        is refused, but the parameter checkbox route was not re-tested.
      2026-12-14 (#2218): all but the third fixed or tested; the third, with a
      centroid phase tied to another, waits on the maintainer (handover log).
      2026-12-15: ruled (Context, the rulings of 2026-12-15). Case (a) needs
      nothing and is pinned by a test; case (b) is refused
      (`model.origin.check_origin_ties`).
- [x] The rigid-body site path has no test. `site_curvatures` moves a body's
      origin as one site; test it on a polar phase with a rigid body.
- [x] The program check the tier needs: what each of the seven rietx-bench
      programs does by default with a floating origin, from papers and user
      documentation. 2026-12-14 (#2220):
      [practice.md § A floating origin along a polar axis](../practice.md#a-floating-origin-along-a-polar-axis).
- [ ] Decide the default with the maintainer on #727: `"centroid"`, `"hold"`
      or off. 1912's conditions for a flip are: (a) the joint fit takes it
      (task 1); (b) its cost is paid analytically (task 2); (c) a read-time pin
      keeps older documents and histories replaying unchanged; (d) the release
      notes say the reported origin and the esd spread move, never the
      structure, Rwp or a distance. Record the decision here.
- [ ] If it flips: change the default in `schemas/structure.Phase` and bump
      the schema. Add the `mode="before"` pin, so a document older than 0.52
      reads as `None`, keyed on the document's version and never on the
      missing key. `toy_anomalous` declares `floating_origin=None` in its
      state. Update the two default-pinning tests in `test_floating_origin.py`
      and regenerate `api.md`. Every test that pins a number on a polar phase
      freeing coordinates declares the field rather than inheriting it (the
      dispersion rule, root CLAUDE.md). Add `rietx.schemas.structure.Phase` to `_audit.DEFAULT_SEATS` and its
      `Phase:floating_origin` default row and a release
      note.
- [ ] Manual: `docs/docs/reference/data.md` § Floating origin ("`None` is
      off") and `theory/parameterisation.md`'s `par-origin-*` prose say what
      the default is. If the default changed, tell WP-1986, or update the
      polar-origin guide if it has been written
      (`docs/docs/guides/<page>.md`, its script in `examples/guides/`).
- [ ] Tests + obs/calc/diff PNGs to `tests/output/`: the joint zincite fit
      beside the three single fits `test_floating_origin.py` already draws.
- [ ] Skill: `references/numbers.md`'s floating-origin paragraph names the
      default. `references/diagnostics.md` had 7 B left at 1912, so the two
      codes' `suggestion`s carry the rest.

## Acceptance

Under `mccusker_structural` on the round-robin zincite, the decided default
reproduces 1912's row for its mode (Rwp 0.114703, difference 0.38283). A joint
fit of two zincite histograms with a centroid phase converges with
z(O) − z(Zn) within 2σ of the single fit and one origin row per direction.
Computing the origin weights costs no forward evaluation beyond the stage's
own Jacobian. If the default flipped, a document written at schema 0.51 replays
bit-identically. The fast suite is green, with each moved number named.

```sh
.venv/bin/python -m pytest tests/test_floating_origin.py tests/test_multi_histogram.py tests/test_cross_backend.py
.venv/bin/python -m pytest -n auto --dist loadgroup -m "not slow"
.venv/bin/python -m ruff check src tests examples
```

## References

- Issue #727.
- Flack, H. D. & Schwarzenbach, D. (1988). *Acta Cryst.* A**44**, 499–506.
  On the use of least-squares restraints for origin fixing in polar space
  groups. Eqs 9, 11, 20, 21, A1, A5, A6 (the maintainer's copy).
- Hahn, T., ed. (2005). *International Tables for Crystallography, Vol. A*,
  Part 15 (normalizers; the continuous translations).
- WP-1912 (closed; its 2026-10-13 entries hold the review lists and the
  decision menu), WP-1995 (once-per-structure rows), WP-1986 (the Guides tab),
  WP-1435 (holds), WP-1432 (anchored DOFs), WP-1342 (`column_reach`), WP-2001
  (`rietx._audit`).
- Code: `crystallography/wyckoff.floating_origin_basis`; `params/vector.py`
  (`_origin_floats`, `origin_slides`, `origin_holds`, `held_by`);
  `model/origin.py` (`site_curvatures`, `compile_origin`);
  `model/rows.BLOCK_ORDER`; `multi._refuse_centroid_origin`,
  `multi._joint_origin_findings`; `refine._origin_diagnostics`;
  `tests/test_floating_origin.py`.

## Handover log

- **2026-12-29** — the advice for a flat direction that is a sliding origin names the hold (ghostshift runner,
  branch `night-1228-trials`). The default on #727 is untouched and still waits on the maintainer.
  On COD 4001054 (P m n 2₁, neutron) nothing fixed the origin along z, and `FLAT_DIRECTION` and
  `COVARIANCE_DIRECTION_DISCARDED` advised holding one of a long list of parameters. They now say which phase slides, and
  to declare `floating_origin` or hold one coordinate (`ParameterTable.undeclared_slides`, `staged.name_floating_origins`; the
  joint fit too). Two tests in `tests/test_floating_origin.py` fail on main. No code, level or trigger changed.
  Second round (draft PR #2703): the advice names both values, `'hold'` and `'centroid'`, and picks neither, since practice is
  split (`docs/practice.md` § A floating origin along a polar axis). It names the field alone, which a joint fit has too. *Settled by Claude* on that survey.

- **2026-12-15** — task 3's centroid question, ruled by the maintainer and built by a ghostshift
  runner (PR #2251).
  A polar phase declaring the centroid fix can no longer be tied to another phase in a way that
  leaves both free to slide together along the polar axis. Before, no restraint was built for
  such a pair and the coordinates walked tens of cells away with nothing said. Now the tie, or
  any later call that would recreate the state, is refused before it is recorded, and the error
  names the three fixes: declare `"hold"` on one of the phases, hold one coordinate along the
  axis, or untie. The other case, where no reflection in range depends on the coordinate, needed
  nothing, and a test now pins that. The default on #727 (task 6) is still open.

  *Done.*
  - `ParameterTable.origin_tied` records, after every hold is placed, each direction a
    `"centroid"` phase slides along only together with a tied phase (`_float_partners`, the
    existing exact solve, now saying which phases it needed). `model.origin.check_origin_ties`
    refuses it, naming the phase, its partners and a holdable DOF.
  - Where it is asked: the verbs that can create the state (`tie`, `tie_equal`, formula ties,
    `untie`, `unhold`, `edit`), each before it records and with its registers put back; the
    start of `fit` and `run_stage`, for a state restored from history; the joint run's start,
    before any stage writes; and both origin compiles as a backstop.
  - Tests in `tests/test_floating_origin.py`: the refused tie under three declarations, the
    three fixes accepted and their take-backs refused, an unhold refused whole, the joint fit
    refused before it solves, and case (a). Every test but case (a)'s fails on main's `src/`
    (run through `PYTHONPATH` on a `git archive` snapshot); case (a)'s passes on both, as a pin
    of "do nothing" should.
  - The manual's reference and Theory pages and the skill's numbers file say what is refused.
    The skill line also said "a joint fit refuses it", stale since task 1, and now does not.

  *Not generalised.* `JointRefinement`'s tie verbs still accept the tie; its run refuses before
  any stage writes. They record no history node, so nothing is kept in the meantime. One
  centroid row built across tied phases is deferred until a user needs it (the ruling).

  *Settled* (a blind `decision-check` agreed with each):
  - Refuse at the verbs, the fit's start and the compile, never inside the table build. Grounds:
    the joint refusal's precedent asks where the state first exists, and a build that raised
    would stop opening or listing a stored state. Alternative: raise on every table build.
  - What counts as fixed is the exact solve's answer, so a `"hold"` partner or a caller's hold
    along the axis is accepted. Grounds: the ruling's own named fixes. Alternative: refuse every
    cross-phase coordinate tie on a centroid phase.
  - Refuse in every mode. Grounds: a verb cannot see the mode of a later fit, and the joint
    refusal is mode-blind. Alternative: Rietveld only, since Le Bail and Pawley fix every
    coordinate.
  - The joint verbs accept and the run refuses. Grounds: no history node is recorded before the
    run. Alternative: refuse at the joint verbs. The checker noted that `MultiParameterTable.tie`
    already rolls back on a raise, though `untie` and `unhold` do not.

  *Review.* `/code-review high --fix` found six, all applied: an unhold that also ends a
  partner's `"hold"` was refused only after committing the caller's release (now checked whole
  first, tested); the joint run and a restored single fit refused only after the first stage
  wrote seeds (now checked at their starts); a refused edit printed its "dropped" warnings
  (now replayed only once accepted); both refusal messages spelled the package name; a test
  comment called the question open.

  *Generality.* Not dispatched: the branch leaves `_audit.py` alone, and a refusal from an
  exact solve adds no threshold, fallback or always-on correction.

  *Measured* (`[dev]` venv, darwin/arm64, on the branch with main merged at a85c47a79): fast
  selection 18318 passed, 564 skipped, 31 xfailed. The branch adds 7 test cases in 5 tests, all
  passing, 0.48 s together on this machine. The acceptance files (`test_floating_origin.py`,
  `test_multi_histogram.py`, `test_cross_backend.py`, before the review fixes) gave 331 passed,
  264 skipped (no jax), 2 xfailed. Ruff clean; Vale 0 errors and no warning on an edited line;
  `test_docs_consistency.py` 64 passed, 1 skipped; `tests.reader_output` exit 0, unchanged.

  Next: the default on #727 (task 6), with the program survey as the tier-2 evidence.

- **2026-12-14** — task 5, the program survey, by a ghostshift runner (PR #2220; the day's second entry).
  We now know what the established programs do when every coordinate along a polar axis is
  refined. Among the Rietveld programs, only Jana2020 says it fixes the origin unasked, and how
  it does so was not found. GSAS-II detects the axis, warns on screen and in the listing, and
  its help tells the user to hold one atom. RIETAN-FP's manual says the run aborts and tells the
  user to fix one coordinate. TOPAS, FullProf, BGMN, MAUD and EasyDiffraction say nothing.
  SHELXL restrains the origin automatically and tells users not to fix a coordinate. No program
  found does anything special for a phase tied to another phase. The survey decides nothing:
  it is evidence for the default on #727 and for the centroid question below.

  *Done.* [practice.md § A floating origin along a polar axis](../practice.md#a-floating-origin-along-a-polar-axis),
  a row per program with source lines, manual sections or paper pages, and a "Practice adds up
  to". The Context's tier paragraph carries a dated superseded note pointing there.

  *Not checked.* GSAS-I and CRYSTALS. Jana2020's mechanism (its manual was not reached; only
  the change log for build 1.3.24 says "automatic fixing of the origin"). Which weights SHELXL
  uses (the part of its manual read says only that it generates the restraints). Whether
  RIETAN-FP's default Marquardt solver really aborts, as § 17.3.14 says, since § 4.1.2 says the
  damping can make the matrix positive definite.

  *Gotcha.* A FullProf run was tried on PbSO₄ rewritten in P n 2₁ a with every y free. It
  diverged at cycle 4, and so did the control with one y held. The Pnma pseudo-symmetry makes
  that fit singular by itself, so the run says nothing about the polar direction and is
  recorded as not run. A clean FullProf test needs a structure that is genuinely polar, such as
  the round-robin zincite, written as a `.pcr`.

  *Measured.* Docs only. `tests/test_docs_consistency.py` and the WP index check are quoted in
  the PR.

  Next: the maintainer's answer to task 3's centroid question (the 2026-12-14 entry below), then
  the default on #727 (task 6), with this survey as the tier-2 evidence.

- **2026-12-14** — task 3's seven review findings, worked by a ghostshift runner (PR #2218).
  Five were live defects and are fixed. One was a gap in testing and is now tested. One is left
  as a question for the maintainer, with a second case of the same kind that the generality
  review turned up. A declared floating-origin fix now survives four things that used to undo
  or hide it: a stage's second solve, a tie between two phases, an edit that takes the
  declaration back, and an unhold that also lifts a caller's hold. No default changed, and
  `tests.reader_output` reports no change.

  *Done*, one commit per finding. Each test fails on the tree before its fix (run against a
  `git archive` snapshot of `src/` through `PYTHONPATH`), except finding 7's, which is a test
  only.
  1. *First solve unreported.* `_StageHold.origins` and the joint runner's `stage_origins` keep
     every solve's restraint, a window refit included, and `_origin_diagnostics` names a stage
     once. Tests `test_a_first_solve_s_restraint_is_reported_when_the_second_cannot_slide` and
     its `joint_` twin force the collapse by monkeypatching.
  2. *`hold_floating_origin()` on a centroid phase returned `[]`.* It now returns an
     `ORIGIN_FIXED_ON_POLAR_AXIS` (info) finding that names the declaration, for the directions
     a stage would restrain, and changes and records nothing (`_centroid_declared_finding`).
     Settled under Rule 4, as the runner's brief directed. The `_audit` row for the code's
     suggestions counts the third site (2 → 3).
  3. *Centroid phase whose sites scatter nothing.* Not fixed; see the question below.
  4. *Cross-phase tie.* `_origin_floats(..., phase=)` lets each phase a tie couples to this one
     move by its own floating shift (`_shift_solves`, `_phase_floats`). The partners grow
     along a chain of ties. A declared `"hold"` pair now gets one hold. On a synthetic tied ZnO
     pair, before the fix both z walked to 74.5 cells with `FLAT_DIRECTION`; after it every z
     stays in the cell. A `"centroid"` phase is not held for a joint shift (the question below).
  5. *`unhold` and `edit(floating_origin=None)` disagreed.* Reproduced only where a glob freed
     the DOF before the declaration. A sibling: where the model's own flag said `vary=True`,
     both verbs freed it. `edit` now releases fixed every origin hold of a phase whose
     declaration it sets to `None` (`_release_origin_fixed`), and `unhold` goes through it. A
     fix an edit only moves, to another atom or from `"hold"` to `"centroid"`, gives the old
     atom back what its caller's glob asked for, the table's rule for a moved fix. Released
     fixed under `"centroid"`, the atom would keep the phase from sliding, and no centroid row
     would be built.
  6. *One unhold, two nodes.* The caller's release now rides in the edit's node, whose label
     names it.
  7. *GUI route.* `GuiSession.params_patch` refuses a literal `vary` on the held DOF with the
     verb's sentence, a bulk glob skips it, and the padlock's `hold: False` takes the
     declaration back. The panel draws no checkbox on a held row, so these are its routes.
  The manual's reference and Theory pages say what a cross-phase tie and the verb now do.

  *Question for the maintainer* (finding 3, and the centroid half of finding 4). A phase
  declaring `"centroid"` gets a restraint row only where a stage can slide it and a site's
  coordinate along the axis changes the pattern. Two cases fall outside, and both are silent.
  (a) No reflection in range depends on the coordinate along the axis. Measured: zincite at
  2θ 20-33.5°, only hk0 reflections; every z keeps its start and has no esd, as an undeclared
  phase's would. (b) The phase slides only together with a phase it is tied to, which one
  phase's centroid cannot fix. Two tied centroid ZnO phases behave as the undeclared pair does.
  Options: warn with `ORIGIN_NOT_FIXED` worded for each case; hold as `"hold"` would and name
  the override (the generality judge called this weak, since it replaces a declared
  convention); refuse a centroid cross-phase tie before any work, as a centroid shared in part
  is refused; build one centroid row over both phases (case b only); or leave both silent,
  since in (a) every z already reads unmeasured. Each but the last changes what a reader
  receives, which the runner's brief sends to the maintainer.

  *Settled* (a blind `decision-check` agreed with each):
  - One `unhold` over both kinds of hold records one `edit_model` node, not a `set_hold` node.
    Grounds: every verb that changes the model records `edit_model`, and WP-2341's ruled design
    stops writing `set_hold`. Its script line is a comment, not a runnable `ref.unhold(...)`.
  - An edit releases fixed only a declaration set to `None`; `"hold"` → `"centroid"` counts as
    a moved fix. Grounds: `unhold`'s rule for a withdrawal, the table's rule for a moved fix.
    Alternative: release every hold the new table drops, which fixed a real coordinate in the
    moved case. When WP-2341's A7 lands and `unhold` retires, the `freed_by="model"` arm of
    `test_every_take_back_of_the_origin_hold_leaves_the_dof_fixed` pins what its clause 9
    reverses; A7 re-decides it.
  - Any polar partner counts in the joint solve, declared or not. Grounds: a shift along a
    phase's floating basis changes none of its intensities whatever was declared. Alternative:
    declared partners only, which reads "fixed" on a flat direction.

  *Generality* (the `generality-review` judge; each verdict's opening paragraph pasted unedited,
  then what the branch did):
  1. Partner widening in `_origin_floats`. "**holds.** The case for acting is stronger. A shift
     of two tied polar phases, each along its own floating direction, changes no intensity. The
     solve finds that shift exactly. When it errs, it errs toward "fixed" and never holds a real
     degree of freedom. One gap is left open (row 6)." Row 6 was a chain of three phases. The
     partner set now grows until no new phase is reached, with a test that fails without it.
  2. Holding a `"centroid"` phase for a joint shift. "**weak.** The case for fixing the flat
     direction is sound. The case against fixing it with a hold is stronger than the grounds
     admit. The precedent cited does not carry, and in a mixed declaration the hold can land in
     the wrong phase. The finding also never says that it overrode the caller's `"centroid"`."
     Reverted. A `"hold"` partner now takes the hold (tested both phase orders), and two
     centroid phases are the question below.
  3. `edit` releasing origin holds fixed. "**weak.** For a withdrawn declaration the case for
     acting is stronger: `unhold`'s rule and the review finding both ask for it. But the
     condition also catches holds that an edit merely moves to another atom." Narrowed to a
     declaration set to `None`; a moved hold gives the old atom back its glob's `vary`, tested.
  The judge also caught the audit row for `ORIGIN_FIXED_ON_POLAR_AXIS`'s suggestions still
  counting two sites; it now counts three.

  *Measured* (`[dev]` venv, darwin/arm64): fast selection 18278 passed, 552 skipped, 31 xfailed, 1 failed (a scope table missing the new helper's row); after that one-row fix `tests/test_multi_diagnostics.py` 179 passed. `tests/test_floating_origin.py` 106 passed. Ruff clean; vale 0 errors, the edited pages' 14 warnings equal to main's; `test_docs_consistency.py` 64 passed, 1 skipped.

  *Review.* `/code-review high --fix` found nine; five applied (a window refit dropping the
  first solve's rows, the centroid finding promising a row a caller's tie had made
  unnecessary, a probe table repeating warnings, two docstrings). The `"hold"` →
  `"centroid"` finding is settled above. Left: a joint finding quotes the first pattern's
  weights where a release moved the rows to another pattern, and two consecutive stages that
  share a name are named once. Both need the solve's index carried through `origins`.

  Next: the maintainer's answer to the question above, then task 5 (the program check), then
  the default on #727 (task 6).

- **2026-12-10** — the decision funnel checked the four calls PR #2128 settled without a blind
  check (a ghostshift runner, no code). A blind `decision-check` agreed with each.
  (1) One centroid restraint per structure, its curvature summed with each pattern's weight:
  clear, since the Goal and Acceptance ask for it and Σ w_h·bₘ is eq 21's arithmetic.
  (2) The rows ride in the owner pattern's `origin_restraint` block, scaled by 1/√w_h: a
  lean, on the convention that `model/rows.py` holds the one row layout. This departs from
  the task text, whose wording was Claude's, not a ruling. (3) A phase shared by only some
  patterns is refused before any work: clear, under Rule 4. (4) A phase with a magnetic
  moment keeps the central-difference curvature: clear, since nothing on the magnetic path
  moves. An analytic magnetic term would be Mike's, on #1075.
  The Acceptance's "costs no forward evaluation beyond the stage's own Jacobian" is narrowed
  here: it holds except for a phase with a magnetic moment on a site.
  Follow-ups the checker asks for: a test with a pattern weight other than 1, if none exists;
  and the partial-sharing refusal naming `floating_origin="hold"` beside
  `Declaration(per_pattern=...)`.

- **2026-12-09** — tasks 1 and 2 landed, and task 4 fell out of task 2's
  test (PR #2128). A joint fit now takes `floating_origin="centroid"`. It
  builds one restraint per shared structure, with weights from every
  pattern's data, where it used to raise. The centroid weights no longer cost
  forward evaluations: a 60-site P 1 compile went from about 7 s to about
  0.2 s, so the centroid is as cheap as `"hold"` to run. Two of 1912's four
  conditions for a default flip, (a) and (b), are now met. (c), the read-time
  pin, and (d), the release note, belong to the flip itself. No default
  changed.

  *Done.* Task 2: `model/origin.site_curvatures` builds bₘ from the
  Jacobian's analytic coordinate columns. A site's atoms (one, or a rigid
  body's) moving by Δ change only |F_N|², by Σⱼ ∂|F_N|²/∂xⱼ·Δ, and that goes
  onto the pattern through `optimize.least_squares._site_columns`. A phase
  whose coordinate columns are not analytic (a moment on a site,
  `CompiledModel.structural_grad_supported`) keeps the central difference,
  now `site_curvatures_fd`, as its Jacobian keeps the peak-chain column.
  `ORIGIN_FD_STEP` and its `_audit` row stay for that path. The row's
  truncation figure was corrected from ~1e-10 to ~1e-8 by the measurement
  below. Task 1: `model/origin.compile_joint_origin` sums each pattern's
  bₘ times its weight w_h (the joint normal matrix is Σ w_h·A_h). The rows
  ride on the first pattern that slides the phase, as aₙ/√w_h, so the
  stacked row is aₙ·Δ. A phase whose coordinate DOFs are a pattern's own
  gets that pattern's rows from its data alone. A phase shared only in part
  is refused at `JointRefinement.__init__` (`check_joint_origin_sharing`),
  naming `Declaration(per_pattern=...)`. `joint._refuse_centroid_origin` is
  gone. `ORIGIN_FIXED_ON_POLAR_AXIS` is worded from the rows each joint
  stage ran with. Tests: `test_the_analytic_curvatures_are_the_central_difference_s_limit`
  (zincite, P 4 m m, P 1, P 1 with a C₆Br rigid body, which is task 4),
  `test_a_phase_without_analytic_coordinate_columns_keeps_the_difference`,
  `test_a_joint_fit_restrains_the_centroid_once_per_structure` (with its PNG
  `tests/output/floating_origin_centroid_joint.png`, GoF 1.03, flat
  difference curve), `test_a_joint_origin_row_is_unweighted_by_the_pattern_weight`,
  two refusal tests, the review's `test_per_pattern_coordinate_dofs_get_one_row_set_per_pattern`,
  and a `centroid` mode in `test_cross_backend.MULTI_MODES` (numpy, FD and
  jax rows pass; weights 2 and 0.5). The manual's reference and Theory pages
  say what changed.

  *Measured* (`[dev]` then `[dev,jax]` venv, darwin/arm64, other runners'
  suites possibly running, so times are ranges). bₘ by central difference at
  h = 1e-5 against the analytic value, max relative difference: zincite
  6.9e-9, P 4 m m 1.1e-8, P 1 (3 sites) 1.4e-8, P 1 (60 sites) 5.5e-8. The
  error falls by 100 per decade of h, the O(h²) of a central difference, so
  the analytic value is its limit. `site_curvatures` alone, analytic against
  FD: zincite 1.1 against 1.0 ms, P 4 m m 1.0 against 1.7 ms, P 1 (3 sites)
  4 against 20 ms, P 1 (60 sites, 3 directions) 154 ms against 6.7 s. The
  whole `compile_origin` on the 60-site P 1: 0.16-0.22 s analytic,
  7.2-7.6 s FD, the aₙ agreeing to 3e-8. Joint zincite under
  `mccusker_structural`, two copies of the module's synthetic pattern,
  against the single fit: z(O) − z(Zn) is 0.3822864 against 0.3822853, and
  the z esd is 0.000270 against 0.000382 (ratio 1.414, √2 for twice the
  data). The joint `"hold"` quotes O at ±0.000383, 1.417 times the joint
  centroid's.

  *For the default decision.* The acceptance line "costs no forward
  evaluation beyond the stage's own Jacobian" now holds except on a phase
  with a moment on a site, where the fallback still pays 2·N·P forward
  evaluations. No test runs the fallback on a real magnetic polar phase: no
  fixture declares `"centroid"` on one. The generality judge derived that the
  O(h²) figure should carry over (relative truncation about
  (2π·l_max·h)²/6, 2.6e-7 at l_max = 20). The joint unit-weight Jacobian
  (`joint._joint_unit_jacobian`, read for scale significance) carries the
  owner's row as aₙ/√w_h. A phase scale does not move under an origin
  shift, so its esd does not depend on the restraint's weight.

  *Settled by Claude* (blind check not run; each is listed in the PR body).
  (1) The real once-per-structure rows over the WP's alternative, a fallback
  to `"hold"`, on the Acceptance's "one origin row per direction" and
  Flack & Schwarzenbach's eq 9 being per structure. (2) The rows ride in the
  owner pattern's own `origin_restraint` block, scaled by 1/√w_h, rather
  than in a new block below every pattern's rows as the task text words it.
  Row order changes neither the solve nor the covariance, and the existing
  block reaches every backend and the blocked Jacobian unchanged. (3) A
  phase shared in part is refused, on Rule 4's "refuse before any work,
  naming the fix". The generality judge noted a single row on one pattern
  would fix that origin too, at the cost of the eq 21 weighting. (4) A
  magnetic phase keeps the central difference rather than gaining a
  magnetic analytic term, mirroring the Jacobian's declared exclusion.

  *Generality* (judge, unedited verdicts): `ORIGIN_FD_STEP` **holds**, tier 1
  right, but the test covers non-magnetic phases while the step now runs
  only on magnetic ones. The analytic/FD fallback **holds**, the gate a
  term-for-term mirror of the Jacobian's. The partial-sharing refusal
  **holds** on the action. Its message overclaimed and it fired mid-fit.
  Author: both fixed in `4b76bfb26` (construction-time refusal, reworded).

  *Review.* `/code-review high --fix` found one bug and fixed it: sharing was
  read off the x/y/z row names, which a tie leaves bare, so per-pattern DOFs
  read as shared and pattern 1's origin went unrestrained. It is now read
  off the DOFs (`a6b05c2dc`). Three nits were fixed too.

  *Gates* (`[dev,jax]`, darwin/arm64, main merged at `b1bafa363`). The
  fast selection: 17617 passed, 298 skipped, 31 xfailed, 1 failed, in about
  12 minutes after 24 minutes queued behind other runners' suites. The
  failure was `test_code_references.py::test_a_stale_dotted_literal_fails`,
  whose example of a dead name was `_attach_origin`, the name this branch
  first gave its joint helper. Renamed `_attach_joint_origin`; that file and
  `test_floating_origin.py` then gave 106 passed. The run carried no junit
  file, so the added tests' seconds are not quoted. The full suite was not
  run: the change moves no acceptance number (no slow test frees a polar
  coordinate). `tests.reader_output` exit 0, unchanged against the
  merge-base. Ruff and Vale clean on the touched lines.

  *Gotchas.* A joint fit's fitted structures carry values without esds. Read
  a coordinate's esd from `result.parameters`. `PatternResult` does not
  plot through `plot_result`: use `result.for_pattern(h)`.

  Next: task 3 (the seven open review findings, each with a test), then the
  program check (task 5), then the decision on #727 (task 6). A magnetic
  polar fixture with `"centroid"` would test the fallback's step where it
  now runs. It belongs with task 3's tests.

- **2026-10-23** — created by WP-1912's close. The work comes from 1912's
  two 2026-10-13 entries (their `*Next.*` lists and the review findings they
  left open) and from the maintainer's decision of 2026-10-23: both
  floating-origin modes stay opt-in and off, and the default is a follow-up.
  No open WP owned the default. WP-1995 names the centroid's joint-fit refusal
  only as a Non-goal, and WP-1986 waits on the default for a guide. Two
  findings were re-measured that day (`[dev]`, Linux), and both hold (Tasks).
  Next: tasks 1 and 2, which are independent. The decision waits on both.
