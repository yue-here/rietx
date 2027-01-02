# 9b. Series: refine a ramp as a chain, and check it both ways

Load it for an in-situ ramp or a parametric sweep, or for several patterns in one
joint fit.

*A reference file of the `rietx` skill. The body it belongs to is [`SKILL.md`](../SKILL.md); section numbers are the ones the body cites. The signatures are in [`api-series.md`](api-series.md).*

An in-situ ramp or a parametric sweep is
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
first (`instrument_calibrate` on a standard, else `mccusker_default` on the sharpest
pattern).  Setup moved, or nothing to calibrate on: `plan="mccusker_default"`.
An instrument read from a file loads fixed, so that plan needs
`ref.set_vary(["instrument.zero_shift", "instrument.profile.*"], None)` first; pass `ref`.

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
them is read.  Bruker `.raw` v3, FullProf, HDF5 and APS 11-BM headers can state one;
none is guessed from an axis named for something else.  A missing key is a
file that recorded nothing: **refuse rather than substitute an ambient value**,
or the trajectory is a fiction made of good fits.

What an operator must know:

- **Chain only patterns with physical continuity.**  A chain saves iterations,
  never accuracy.  Separate specimens, a tray included, have none, and a chain can manufacture
  differences between them: fit them cold (§9c).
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
- **The default (`staged=None`) collapses the plan into one stage** for every
  pattern after the first.  The staged turn-on order exists to keep early
  stages conditioned from a *poor* starting model; a converged neighbour is not
  one.  A warm fit that diverged, raised, carries an `error` code or fits no
  better than the background alone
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
  A frame no rung fits better than the background alone (a blank, a beam dump,
  a start too far off) is stepped over the same way with no code:
  `entry.carried` is `False`.
- **Hold a parameter on every pattern with `declare=rx.Declaration(held=[...])`.**
  `vary=False` on the models you pass in fixes it the same way.
  The hold keeps the value your models carry on every rung, the cold one too,
  and `entry.held_values` records it.  `entry.held_shift_over_esd` says how
  many esds that pattern's data would move each held value if freed, with no
  threshold; its help entry says how to read it.  `shared=` and `parametric=` raise and
  name `rx.refine_joint`, which takes the same object: one value across the
  patterns is a joint fit.
- **To keep a fit's ties and named variables, start the series from its
  `Refinement`: `rx.refine_sequential(patterns, ref, ...)`, with no instrument.**
  Started from `ref.structure` and `ref.instrument` it refines a tied parameter
  freely.  For a constraint on some patterns only, pass
  `constrain=lambda index, ref: ...` and call `ref.add_variable(...)` /
  `ref.tie(...)` inside it.  It fires once per **fit** and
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
- **One pattern that cannot be fitted costs that pattern, not the chain.**  A rung
  that raises escalates like a diverged one, and `entry.rungs_raised` says what it
  raised.  A pattern on which every rung raised is a `SeriesFailure`, absent from
  `entries` (`SERIES_PATTERN_FAILED`).  The default `on_error="carry"` continues from
  the last accepted pattern; `"skip"` starts the next one cold.  Check
  `result.n_failed` before you quote a trajectory as complete.  A new `fit` over the
  remaining patterns starts from the **initial** models, so a resumed chain has a cold
  seam.
- **A step can check itself.**  `verify_steps=k` refits both patterns of each of the
  *k* pairs with the largest `series.steps`, **cold and independently**.  Each row's
  `cold_ratio` is the cold step over the chain's: near 1 the step is in the data, near
  0 the chain made it, negative the cold pair moved the other way.  Each refit is the
  full staged plan.  **`cold_ratio` `None` on
  a checked pair is a finding, not a pass:** usually a refit raised or did not
  determine the parameter.  Refit a sample of patterns cold.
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

`stage_reports=True` on a single `fit()` costs several times the fit, more on a
large cell, outside the stage spans (§ 9c.11).  Sample it.

## When to stop

Stop when the trajectory answers the question the experiment was designed to ask
(§4b): **each number you quote names the one thing that would make it wrong, and
you have checked that thing.** `series.summary(deliverable="series")` prints the rows
that decide it: `series.direction_gaps`, `series.code_counts`, `series.steps` and
`PHASE_UNCONSTRAINED`. Check two things no row can: what anchors the 2θ scale, and
whether a quoted esd is precision or accuracy. For fractions, read §4b's QPA row at
every quoted point.

## Leave the sample's widths free along a chain

Hold the **instrument** profile after calibrating it once, and let the per-phase
widths refine per pattern (`series_sample_refine`).  Microstrain and domain size
genuinely change along a ramp, and a width held fixed pushes that change into what is free, usually the scales
and so the fractions.  A width that grows while GoF rises may stand in for a
missing component.  Derive any floor on a width from this instrument's own
peaks, never from another's.

## A symmetry test needs a null

A lower symmetry has more freedom, so a ΔBIC that prefers it shows flexibility
until the same test says no on a compound, or a sub-series, known not to distort.

## Is the transition first order?

**Establish the order before you read a phase fraction across the transition.** A
first-order transition coexists, so its fraction is the measurement. A continuous
one never does: the two models become one phase, `HIGH_CORRELATION` joins their
scales, and the observable is the order parameter.

## A moment through an ordering transition

Each entry carries `SeriesEntry.magnetic` (`MomentEvidence` rows);
`series.magnetic_trajectory()` is |m| against the axis, **esd withheld on every
unsupported point**, onset bracketed on `MagneticOnset`.  Never build "|m| vs
T" from the raw `…moment.dof0` rows: signed, verdict-free, and smoothed through
the transition by the warm start.  A pattern with no modulus esd, or quarantined,
gives no verdict (`MagneticTrajectory.measured` False), outside the bracket.

## The series codes: what each one means you must not do

These arrive only on a `SeriesResult` or its entries.  The moment codes (`SEQUENTIAL_MOMENT_*`) are in §7j, [magnetic](magnetic.md).

| Code | What it means you must not do |
|---|---|
| `SEQUENTIAL_RESEED` | Read this point of a series as evidence that the trajectory is continuous. Silent where `entry.carried` is `False` |
| `entry.rwp_over_median` | Read a high ratio as a measurement before opening its fit, or a low one on the first patterns as clean (a median of one or two). Compare GoF and Rexp with an accepted neighbour: GoF up is a model the pattern outgrew, GoF level with Rexp up is fewer counts. No threshold reads it unless you pass `reseed_factor` |
| `series.code_counts` | Read a per-pattern code as one pattern's problem before reading its count here (`count` of `n_patterns`, per `code` and `path`). On most of the series it is the model or the plan, and refitting single patterns reproduces it |
| `series.steps` | Report a large step as physics without opening that pattern's own fit: a chain failure looks the same, and no threshold says which. `verify_steps=k` checks the largest (above). Steps into or out of a pattern with `carried` `False` are not listed |
| `series.direction_gaps` | Read a top row as "the per-pattern esd is enough", or small gaps as clearance. A large gap says the data alone do not fix that parameter: hold it, restrain it, or quote the forward/backward spread as its uncertainty. A row has a size only where both chains measured an esd for that pattern (`gap_esd` is `None` otherwise), so count the sized rows for the path against the series length. No sized row means never examined |
| `entry.bodies` | Read a body's `rotation.k` row (0 on every pattern) as its orientation, or compare `quaternion` components across patterns: q and −q are one turn. Read `entry.body().turn` with `turn_esd`, or `series.body_trajectory()` |
| `SEQUENTIAL_CANCELLED` | Read the shortened `entries` list as the series |
| `SEQUENTIAL_UNRECOVERED` | Read that point's values as a measurement, or its failure as evidence about its neighbours: nothing was chained through it. A converged pattern at a high Rwp with no `error` code is chained through if it beats the background alone (`entry.carried`) |
| `SERIES_PATTERN_FAILED` | Read a missing index in `SeriesResult.entries` as a pattern nobody asked to fit: every rung raised on it (`SeriesResult.failures`, `SeriesFailure.exception`). In the backward chain it costs only the comparison. Under `on_error="raise"` the chain ends in the exception: read what completed on its `series_results`/`series_failures` |
| `SEQUENTIAL_PATH_CHECK_NOT_RUN` | Read an empty or missing gap list as agreement. The comparison **did not run**, and `direction_gaps` is `None` |
| `SEQUENTIAL_PATH_CHECK_INCOMPLETE` | Read the gap list as covering the whole series. `where` names the patterns or paths left out. For a path, read `result.trajectory(path)` against `result.backward.trajectory(path)` yourself |
