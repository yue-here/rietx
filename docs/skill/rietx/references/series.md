# 9b. Series: refine a ramp as a chain, and check it both ways

Load it for an in-situ ramp, a parametric sweep or a tray of related specimens.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites.*

An in-situ ramp, a parametric sweep or a tray of related specimens is
`rx.SequentialRefinement` / `rx.refine_sequential`: N separate refinements,
each warm-started from its predecessor.  (One *joint* residual is
`rx.refine_joint`, below.)
What comes back is a `SeriesResult` — per-pattern summaries plus
`trajectory(path)`, `qpa_trajectory(phase)`, `to_table()`, `write_csv()`.

```python
series = rx.refine_sequential(patterns, structure, calibrated_instrument,
                              x=temperatures, x_label="T (K)",
                              plan="series_sample_refine")
a_of_T = series.trajectory("phases.0.cell.a")     # x, value, stderr
```

`series_sample_refine` frees no instrument path but background and displacement: calibrate
first (`lab_calibrate`).  Uncalibrated or moved setup: leave `plan=` out.

`to_table`/`write_csv` take the **derived** paths too, resolved the same way
the plots are: `paths=["qpa.Rutile"]` exports the weight-fraction curve and
`r_bragg.<phase>`/`r_f.<phase>` the agreement indices, beside any ordinary
dot-path. Two things to expect. A path **no pattern carries raises**, naming
it and listing what does exist: the phases carrying that kind of curve for a
derived path, the series' own parameter paths for an ordinary one. And an
agreement index gets **no `_esd` column at all**, because it is a residual and
has no esd in any series — where a column *is* present and a cell is empty,
that pattern did not estimate one, which is a different fact. (Measured:
WP-1310.)

`x` is the series coordinate, and where it comes from is the file: a reader
puts a scan's own temperature in `data.metadata["temperature_k"]`, and
`rx.io.readers.list_scans(path)` reports the same number per scan before any of
them is read.  Today only the Bruker `.raw` v3 range header has such a field,
and none is guessed from an axis named for something else.  A missing key is a
file that recorded nothing: **refuse rather than substitute an ambient value**,
or the trajectory is a fiction made of good fits.

What an operator must know:

- **Chain only patterns with physical continuity.**  A chain saves iterations,
  never accuracy.  On a tray of unrelated specimens it can manufacture differences: fit those cold.
- **An equation across the patterns is a joint fit, not a line through a
  chain**:
  `rx.refine_joint(..., coordinates=, variables=,
  declare=rx.Declaration(parametric=[...]))`,
  read on `result.parametric`, never the scaled `vars.` rows.  No structure:
  `mode="pawley"`.  It pays only where a pattern cannot see the parameter
  alone (slope esd 0.72-0.76× the line's, minor phase); elsewhere it equals
  the line, and a shared instrument cut the esd 2.6×.  `result.parametric_form`
  tests the form its esd assumes.  A minor phase stalls a quadratic at
  `max_iter`. **A coefficient no stage frees keeps its start,
  `vary` False, no code**: `mccusker_default` frees scales, background,
  zero, cell, U-Y. *(Measured: WP-1325, synthetic, ZrMo₂O₈; WP-2104;
  WP-2101.)*
  Steer it like a single fit: `hold`, `tie`/`tie_equal`, `set_values`;
  `refit()` reruns it in one stage.  *(Measured: WP-2103.)*
- **The default `refit="single"` collapses the plan into one stage** for every
  pattern after the first.  The staged turn-on order exists to keep early
  stages conditioned from a *poor* starting model; a converged neighbour is not
  one.  A warm fit that diverged, raised or carries an `error` code
  **escalates one rung at a time** — the full staged plan from the
  warm state, then the full staged plan cold — and keeps the best attempt
  (not rejected, then not cut by the bound, then the lower full cost).
  `entry.rung` says which one produced the values and `entry.rungs_tried` says
  what else was tried; `entry.reseeded` still means only the cold rung won, so
  a `"warm_staged"` point is one whose chain is unbroken.  **A collapse every
  pattern shares is not caught.**  With a plan that frees U, V and W, `"single"` can
  settle above `"stages"` on every pattern.  Read `RESOLUTION_UNCONSTRAINED` in
  `series.code_counts`, and refit two or three patterns cold.
- **A pattern that no rung recovers is quarantined, not merely flagged**
  (`SEQUENTIAL_UNRECOVERED`): diverged, or converged under an `error` code.  It
  seeds no successor and its Rwp is left out of the median, so one failure
  cannot propagate down the chain, but reading its parameters is on you.
- **Hold a parameter on every pattern with `declare=rx.Declaration(held=[...])`.**
  `vary=False` on the models does not fix it, since the plan frees it again.
  The hold keeps the value your models carry on every rung, the cold one too,
  and `entry.held_values` records it.  `entry.held_shift_over_esd` says how
  many esds that pattern's data would move each held value if freed, with no
  threshold; its help entry says how to read it.  `shared=` and `parametric=` raise and
  name `rx.refine_joint`, which takes the same object: one value across the
  patterns is a joint fit.
- **A tie, a named variable or a hold from some patterns on reaches a chain only
  through `constrain=`.**  The chain builds its own `Refinement` per pattern,
  so a constraint you declare on one you built yourself fits one pattern and
  nothing after it.  Pass `constrain=lambda index, ref: ...` to
  `fit`/`refine_sequential` and call `ref.add_variable(...)` / `ref.tie(...)`
  inside it, against that pattern's own table.  It fires once per **fit** and
  not once per pattern — every escalation rung and the `verify_steps` refit
  get it — so a hook that counts its own calls counts fits.  The variable's
  *value* then
  rides the `carry` globs like any other path (`vars.<name>`) and warm-starts
  from the last **accepted** pattern, a quarantined one seeding no successor
  here either.  *(Measured: WP-1441, issue #376 — before it, the tie holding
  pattern 1 together left `ref._ties` empty on pattern 2.)*
- **Chart a chained coordinate by its `x`/`y`/`z` rows, never by its `dof`.**
  `carry` moves a refined coordinate into the next pattern a whole site at a
  time, but the `phases.*.atoms.*.dof.*` value a fit reports is measured from
  where *that fit* began, which in a chain is the previous pattern's answer: its
  trajectory is a step per pattern, not a position.  The coordinate rows carry
  the same esd and are what `series.steps` and `series.direction_gaps` list.
  A DOF your `constrain` hook ties to a variable follows the variable, so
  leaving `vars.*` out of `carry` restarts the coordinate too.  *(Measured:
  WP-1333 — before it the chain restarted a synthetic LaB6 ramp's boron `x` at
  0.19 on every pattern, and once it carried, the DOF's steps fired both
  then-checks on a clean both-way run until they skipped it.)*
- **A Pawley chain carries its per-hkl intensities too.** No `carry` glob
  reaches them. Keep the default; `carry_hkl_intensities=False` starts every
  pattern afresh. A Pawley reflection centred past the end of the data comes
  back near zero, with an esd of the order of the strongest reflection. Read
  that as "not measured", never as an intensity.
  *(Measured: WP-1459, issue #440. Before the ridge that one reflection grew to 1.1e12 along the
  carried chain, and warm refits stopped on `xtol`, still `converged`, at up
  to 769× the re-seeded chain's Rwp.)*
- **A sequential trajectory is path-dependent by construction**, so a smooth
  curve is exactly what a poisoned chain produces.  `direction="both"` runs the
  series each way: `series.direction_gaps` lists every path's gap per pattern
  in combined esds, `series.direction_costs` each pattern's two least-squares
  costs.  Where they split, quote at each pattern the chain `lower`
  names, unless the two `*_n_free` differ.  Run it on any trajectory you
  publish: it alone separates a measurement from an ordering artefact.
- **Agreement between the two directions is not correctness.**  Both chains can
  sit in one wrong basin, and a polymorph swap converges, so `SEQUENTIAL_RESEED`
  does not fire on it either.  A huge gap can also be a relabelled axis or a held
  cell.  Refit a sample of patterns cold: of the checks here, only that catches a wrong
  basin at equal Rwp.
- **The `SEQUENTIAL_*` codes are on `SeriesResult.diagnostics`, never on
  `entry.diagnostics`.**
- **One pattern that cannot be fitted costs that pattern, not the chain.**  A
  rung whose fit raises escalates like a diverged one, so a neighbour that
  converged into a runaway cell (every warm rung inherits it and the
  enumerator refuses it) is rescued by the cold rung and comes back
  `reseeded` with `rungs_raised` saying what the warm rungs hit.  Only a
  pattern on which every rung raised is a `SeriesFailure` — absent from
  `entries`, named by `SERIES_PATTERN_FAILED` — and the default
  `on_error="carry"` continues from the last accepted pattern.  Read a
  failed pattern as a gap, never as a datum, and check `result.n_failed`
  before quoting a trajectory as complete.  What a *restarted* chain is not:
  a new `fit` over the remaining patterns warm-starts from the **initial**
  models, since a `RefinementResult` does not carry the warm state, so a
  resumed chain has a cold seam an uninterrupted one does not.  *(Measured:
  issue #224, 20 of 24 patterns lost to one raise before WP-1333; the ladder
  rescue is WP-1333's fixture test, not a re-run of that series.)*
- **A step can check itself.**  `verify_steps=k` refits the two patterns of
  each of the *k* pattern pairs with the largest `series.steps` **cold and
  independently** and writes the cold step over the chain's to each row's
  `cold_ratio`, signed:
  near 1.0 the step is in the data, near 0 the chain made it, negative a cold
  pair that moved the other way.  Off by default because
  a cold fit is the full staged plan from the initial models; measured on a
  68-pattern ramp flagging four steps over four patterns it costs 5 % of the
  chain, and the cost scales with the patterns flagged rather than with the
  series length.  Nothing else moves: the refits are separate `Refinement` runs
  writing to their own `<label>.verify` histories.  **An abstaining
  verification is a finding, not a pass:** on a polymorph-swap exhibit the refit
  fired and then reported *"an independent cold refit of both patterns does not
  determine this parameter, so the step could not be re-measured"* — the check
  needs the parameter determined and the pathology is that it is not.  Read that
  message as `PHASE_UNCONSTRAINED` about the step, and go to a cold refit sample
  rather than concluding the step was real.

- **Pass `events=EventStream(path)` when you need a run record**: one log for
  the chain, its `stage_end` events carrying Rwp and `termination`.
  `rietx events <path>` reads it per run, re-runs into one path included
  ([`references/batch-operating.md`](batch-operating.md) § 9c.13).
  A phase switching fully in and out along the ramp is this file's *Is the
  transition first order?* section, not a batch row.
- **Check the background at every quoted point of a fraction trajectory.**  One too
  flexible for the specimen gives a smooth, self-consistent, false curve, and no
  `SEQUENTIAL_*` code can see it.  `SeriesResult` carries summaries only, so use
  `sr = rx.SequentialRefinement(structure, instrument)`,
  `series = sr.fit(patterns, ...)`, then
  `rx.build_report(sr.results_[i]).background.worst_absorption`.
- **A step in a `qpa_trajectory` curve may be a change of basis, not of the
  specimen: check `basis_changes` before reading it.**  A phase with no line in
  a pattern's range quotes no fraction there, so the other phases' points in
  that pattern are fractions of fewer phases.  `qpa_trajectory(phase).unmeasured`
  lists, per point, the phases left out, and `basis_changes` says whether the
  points differ in that set.  *(Measured: WP-1958, synthetic four-phase series
  of 25-50°, 25-33°, 25-33° and 25-50° scans with iron out of range in the
  middle two: corundum read 71.55, 72.94, 72.94, 71.55 % with no change in the
  specimen.)*

**Wire `on_result=(index, result)` before starting anything long, and persist each
result there.**

**`on_result` fires on the forward pass only, and so does `results_`.**  With
`direction="both"` the backward chain is passed `None` for the callback, so
backward-pass patterns have event-log timings and **no `RefinementResult`** — 53
of them on one run.  The backward `SeriesResult` is on `.backward_` and on
`series.backward`; any per-pattern instrumentation you plan is half-populated by
design, which matters most for exactly the check above, since
`background.worst_absorption` is unreachable for the backward pass.

**Pass `history=` explicitly.**  `Refinement` defaults to `True` and
`SequentialRefinement` to `False`.  The path is a directory with more files than
patterns, since retries write their own.

When the deliverable *is* the trajectory, print its deciding rows:
`series.summary(deliverable="series")` — §4b's trajectory row, and the two
statements no diagnostic can make for you.

```python
print(series.summary(deliverable="series"))
```

`carry` (dot-path globs) restricts what crosses a pattern boundary.  Reach for
it when a parameter must provably not be chained; do **not** reach for it
because a parameter jumps.  That hypothesis was tested on a series whose
composition swings 1 → 94 wt % and it is false: carrying everything is cheaper
there than excluding the scales.

`prepare=(index, data, structure, instrument)` is the other half of that, and
the case above is what forces it: excluding a parameter from `carry` only falls
back to the **first** pattern's guess, which is not the same as re-estimating
it.  `prepare` runs on the *warmed* models just before each fit, so a scale
that must be estimated from *this* pattern rather than carried or left at an
initial value has somewhere to be set.  Two smaller hooks worth passing on any
long run: `progress=` (a stream or path) emits one line per stage boundary per
pattern and is the cheap way to know a run is alive, and `labels=` names the
entries — without it every downstream table is keyed by integer. One letter
away, `label=` names the whole chain in `rietx watch`'s list, and a sequence
passed to it raises `TypeError` rather than being recorded.  A cancelled
series **returns** what completed, with `SEQUENTIAL_CANCELLED`.  Note that
`stage_reports=True` does *not* exist here; it is a `Refinement.fit()` argument
and raises `TypeError`, and per-stage Rwp lives on the `stage_end` events of the
shared `EventStream` instead (present on **637 of 637** payloads in one run).
`SeriesEntry` carries no `stages`; `SequentialRefinement.results_` holds each
fit's `StageResult.rwp`.

`stage_reports=True` on a single `fit()` costs several times the fit, outside the
stage spans (§ 9c.11).  Sample it.

## Leave the sample's widths free along a chain

Hold the **instrument** profile after calibrating it once, and let the per-phase
widths refine per pattern (`series_sample_refine`).  Microstrain and domain size
genuinely change along a ramp, and a width held fixed pushes that change into what is free, usually the scales
and so the fractions.  A width that grows while GoF rises may stand in for a
missing component.  Derive any floor on a width from this instrument's own
peaks, never from another's.

## A symmetry test that has not been run against a null is not yet a test

A trajectory that ends in "the symmetry changes at T\*" needs the claim checked against a
compound, or a sub-series, where the symmetry is reported **not** to change — and the check
has to be able to fail.  The reason is specific and it defeated two candidate methods on one
tranche: a lower-symmetry model carries freedom that a naive parameter count does not see —
more resolved reflections, and more atoms once sites split — so a bare ΔBIC comparison tilts
toward the lower symmetry regardless of the physics.  Applied to a cubic control it "found" a
distortion below 235 K in a compound reported cubic throughout.

What survived that control was a two-part criterion: a jump in Rwp(T) against its own
baseline scatter, **confirmed by the shape of the ΔBIC curve** — a step followed by a new
plateau, rather than a smooth decay.  Write the threshold down before running it, report the
null arm's result next to the positive one, and if the null fires too, say that the detector
measured flexibility rather than physics.  A shuffled-coordinate run on the same patterns is
the cheapest null available when no second compound is to hand: on one series it gave ~12×
the β scatter and ~3× the Rwp scatter of the true ordering.

## Is the transition first order? The order decides whether a phase fraction is an observable at all

**Establish the order before reading any phase fraction across the transition.** A first-order transition genuinely coexists, so a
parent-plus-distorted two-phase model is correct and its fraction *is* the
measurement: ZnCr₂O₄ and MgCr₂O₄ hold *both* low-temperature phases in
near-equal amounts down to base temperature, and Mn₃O₄ does the same below its
T_N — all explicit in the papers cited below, whose figures are the ones to
quote. A continuous transition never coexists, and a parent whose distortion
is undetectable never has a second phase at all — in either case the child's
metric approaches the parent's, the two become one phase, and the weight split
is unidentifiable **by construction**, which is exactly what
`HIGH_CORRELATION` on the two scales reports (ρ ≈ −0.98 on **87 of 182**
patterns, all of them above T_N). Read the symptom correctly: a candidate that
is fully in (**ΔBIC ≈ +10⁴**) at the coldest scan, out (**−9.5, weight exactly
0**) at the next, back at a third and gone at a fourth is a profile-shaping
device switched on wherever the peak shape is imperfect, so **ΔBIC across a
batch is not by itself a discriminator** even at +8 700 to +41 300 — only a
**distortion magnitude against a published value** separated them, and it
agreed with the paper to ~1 %. The observable across a continuous transition
is the order parameter, never the fraction. *(Measured: archive screening
campaign, 11-BM variable-temperature series — a compound published as showing
no detected structural transition, modelled as two phases; the first-order
coexistence figures are Kemei et al., J. Phys.: Condens. Matter 25, 326001
(2013) and Phys. Rev. B 90, 064418 (2014).)*

## A moment through an ordering transition

Each entry carries `SeriesEntry.magnetic` (`MomentEvidence` rows);
`series.magnetic_trajectory()` is |m| against the axis, **esd withheld on every
unsupported point**, onset bracketed on `MagneticOnset`.  Never build "|m| vs
T" from the raw `…moment.dof0` rows: signed, verdict-free, and smoothed through
the transition by the warm start.  A pattern with no modulus esd, or quarantined,
gives no verdict (`MagneticTrajectory.measured` False), outside the bracket.

## The series codes: what each one means you must not do

These nine arrive on a `SeriesResult` — the series' own `diagnostics`, or a
pattern's entry — and a single `fit()` never emits one, so their rows live
here rather than in §7's table, which carries what a fit is likely to say.
Branch on the code, as §7 says; the manual's *Refining many patterns* chapter explains each.
The two moment codes, `SEQUENTIAL_MOMENT_HOLD` and `SEQUENTIAL_MOMENT_ONSET`, are the magnetic family's, so their rows are in §7j, [magnetic](magnetic.md) (maintainer ruling, issue #286: one order-parameter question, one file).

| Code | What it means you must not do |
|---|---|
| `SEQUENTIAL_RESEED` | Read this point of a series as evidence that the trajectory is continuous. With `SEQUENTIAL_UNRECOVERED` on the same pattern the cold rung was only the least bad attempt, not a good fit |
| `entry.rwp_over_median` | Read a high ratio as a measurement before opening its fit, or a low one on the first patterns as clean (a median of one or two). No threshold reads it unless you pass `reseed_factor`. Compare GoF and Rexp with an accepted neighbour: GoF up is a model the pattern outgrew, GoF level with Rexp up is fewer counts. (Measured: #481, a blank frame fitted perfectly, GoF 1.00 against 1.06, Rexp 0.159 against 0.040.) Not quarantined (WP-1469) |
| `series.code_counts` | Read a per-pattern code as one pattern's problem before reading its count here: each `SeriesCodeCount` gives `code`, `path`, `count` of `n_patterns` and the worst `level`, largest first. On most of the series it is the model or the plan, and refitting single patterns reproduces it. No threshold reads it. (Measured: WP-1110, 425 unread `BOUND_HIT`s were one cell edge pinned in 42 of 68 patterns.) |
| `series.steps` | Report a large step as physics without opening that pattern's own fit; it is equally the signature of a chain failure, and no threshold says which. `fit(verify_steps=k)` opens the *k* largest pairs for you: both patterns refitted cold and independently, and `cold_ratio` is what that pair reproduces (1.0 in the data, 0 the chain's own); measured cost 5 % of a 68-pattern chain. Each `SeriesStep` carries `path`, `indices` and `size_esd`. Steps into or out of an unrecovered pattern are not listed |
| `series.direction_gaps` | Read a top row as "the per-pattern esd is enough"; where the gap is large against its esds, quote the between-chain spread, which is the honest uncertainty |
| `SEQUENTIAL_CANCELLED` | Read the shortened `entries` list as the series |
| `SEQUENTIAL_UNRECOVERED` | Read that point's values as a measurement, or its failure as evidence about its neighbours: nothing was chained through it. A converged pattern at a high Rwp with no `error` code is chained through |
| `SERIES_PATTERN_FAILED` | Read a missing index in `SeriesResult.entries` as a pattern nobody asked to fit: it is one on which **every** rung of the ladder raised rather than returned (`SeriesResult.failures`/`.n_failed` name it, `SeriesFailure.exception` carries the last rung's `repr(exc)`), not a converged-but-rejected `"diverged"` entry. A rung that raises is a rung that lost and the ladder escalates past it. A pattern a later rung rescued has an entry whose `rungs_raised` says what the earlier rungs raised. With `direction="both"` a failure in the backward chain costs only the comparison (`SEQUENTIAL_PATH_CHECK_NOT_RUN`); the forward entry stands. The default `on_error="carry"` warm-starts the successor from the last accepted pattern; `"skip"` starts it cold; under `"raise"` the chain ends in the exception instead, so read `SequentialRefinement.results_`/`.failures_`, or the exception's own `series_results`/`series_failures` (and `series_result`, the forward `SeriesResult`, when the backward pass is what raised) for what completed. A chain that fitted **no** pattern raises under every policy, so an empty `SeriesResult` never comes back as an answer |
| `SEQUENTIAL_PATH_CHECK_NOT_RUN` | Read an empty or missing gap list as agreement. The comparison **did not run** (the forward chain was cancelled, so the backward one never started; the backward chain was cancelled; or it raised under `on_error="raise"`), the message names the chain and the pattern it stopped on, and `direction_gaps` is `None` |
| `SEQUENTIAL_PATH_CHECK_INCOMPLETE` | Read the gap list as covering the whole series. At `info` it ran on less: `where` lists **patterns** one chain has no entry for (every rung raised there; `value` is the number compared), or **paths** some chain measured that no pattern could judge because no pattern has an esd for them in both chains (issue #269, a path held throughout one direction). Those rows carry `gap_esd=None`; read `result.trajectory(path)` against `result.backward.trajectory(path)` yourself |
