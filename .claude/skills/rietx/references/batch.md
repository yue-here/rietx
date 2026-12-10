# 9c. Many fits as one job: deciding an answer across fits

Load it before you launch a screen of candidate models, a candidates × patterns
grid or a pool of separate fits, because 9c.1, 9c.2 and 9c.35 decide how the fits
are set up. Load it again to decide what the fits show together.
§9b is the chain, whose fits share an order.
[`references/batch-operating.md`](batch-operating.md) is about running the batch.

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md); section numbers are the ones the body cites. Every
row carries its evidence: `(Measured: …)` names the run, `(Hypothesis: …)` what
is undecided. The **archive screening campaign** is a private, unpublished archive
of diffraction patterns, so its rows cannot be reproduced from this repository.*

## Comparing fits fairly

- **Fit the simpler model as hard as the candidate.** Against an underfitted
  baseline, any extra freedom wins. Then check that the gain lies where the physics
  puts it (`rx.report.split_localisation` for a lower symmetry).
- **Run a negative control through the same steps, and a case known to be real.**
  Set a threshold from the control's scatter.
- **Hold the configuration constant before you read a trend along the batch.** A
  trend that survives can still be an artefact.
- **Compare the fits a diagnostic fired on with the rest, as two groups.** An effect
  that switches on shows no slope.
- **Quote an agreement with the number of fits that had a reference value.**
- **Check that several starts began at different physical values** before you read
  their agreement as evidence.
- **Change one thing between two rounds you compare.**
- **Recompute each number you publish from the saved per-fit rows.**

## The rows

**9c.1 Declare each job's deliverable and stop rule before the batch starts,
and read the stop on the report, never on Rwp.** §4b's *Stop when* column is
the stop rule per job and it differs by deliverable; a batch launched without
one stops on whatever its author reached for — in the campaign's six refining
runs an external comparison, a script exit, an instruction, and for three of
them nothing: they ended waiting. *(Measured: WP-1307 round 1.1, R11 — three
of four ramp cells stopped on a §4b deliverable row, against 0 of 6 in the
86-run campaign and 0 in round 1.0, when §4b had no such row to reach for.)*

**9c.2 A candidate the data cannot see is unseen, not refuted.**
`PHASE_UNCONSTRAINED` says the phase was held for the stage because nothing of
it moved the residual (§6, rule 21): its scale at the floor is not a
measurement of 0 wt %, and its cell is the one you handed in. Screening
candidates, sort such a fit into "not testable on this pattern", never into
the rejects — and never let the batch walk it: before the hold existed, one
absent phase cost 27 % of a 35-minute session, and its chain, reproduced on 13
sub-onset patterns, took 6.7 s with cell bounds and was killed unfinished at
13 minutes without them. A candidate the data sees only through a walked cell
is the other half, and 9c.35 has it. *(Measured: WP-1301, and WP-1307's baseline ramp run
— the flat direction's share of wall.)*

**9c.3 Rank candidates only on fits of the same channels, the same excluded
regions and the same background flexibility.** §4 makes Rwp a relative number
between fits *of the same data over the same channels*, and §4 step 16 makes
R_B flatter whichever model partitioned the intensities, so neither ranks
across protocols. A batch that varies the background order or the excluded
regions per candidate has ranked protocols, not models: on one fit, the
over-flexible background won on every agreement index while being wrong, and
`worst_absorption` (0.46 against 0.08, with the guard at 0.25) was the only row
that separated the two. Compare `rwp_background_subtracted` pairs, the Le Bail
gap ratio and ΔBIC for nested models, each on an identical protocol. *(Hypothesis: follows from
§4's same-channels rule and WP-1055's single-fit measurement; no batch has
measured the ranking itself.)*

**9c.18 Read a code that fires on most fits as a statement about the model or the
plan.** Roll the batch up first: `rx.diagnostics_summary(results)` counts the fits
each code fired on and ranks the codes by their share of the warnings (signatures:
[`api-batch.md`](api-batch.md)). One `BOUND_HIT` is a pattern that hit a bound. A
`BOUND_HIT` in most of them is a wrong bound, one you imposed included. Change the
model or the plan, since refitting reproduces it. Read which parameter `where`
names. *(Measured: archive screening campaign, a bound the operator had set, hit in
178 of 215 patterns.)*

**9c.19 Drop undetermined values before you compute a summary statistic, and state
the screen and the number left beside it.** Reference rows carry them too. Screen by
a minimum weight fraction and by `PHASE_UNCONSTRAINED`, `BOUND_HIT` and `FLOOR_HIT`.
*(Measured: archive screening campaign, a median disagreement of 0.329 pp unscreened
and 0.931 pp screened.)*

**9c.20 Put both sides' weight fractions on the phases they share before
differencing them.** Fractions are normalised over the phases in the model, so a
model missing a real phase pushes every other fraction up. A reference whose exported
columns sum well short of 100 % had a phase the export does not show.
*(Measured: archive screening campaign, one missing phase inflated four phases'
disagreement 12-14×.)*

**9c.34 Keep the best stage by reading `result.stages`, never the event log.**
Compare `rwp` only between stages that fit the same range and mode. A stage whose
`status` is `max_iter` is unfinished whatever its `rwp`. One whose `termination` is
`slow_descent` stopped while still falling (`STAGE_SLOW_DESCENT`). *(Hypothesis: no
batch has used these fields yet.)*

**9c.35 Read each candidate's cell against its template before ranking it:
a candidate that lowers Rwp from a walked cell, or from one resting on its
bound, is not identified.** 9c.2 is the candidate the data cannot see. This one
moves its cell to take a present phase's peaks, and a move under `CELL_RUNAWAY`'s
15 % raises no code. A bound alone does not end the imitation: the cell rests on it
(`BOUND_HIT`) and Rwp still falls. Bound each cell near its template. Then compare a
fit with the candidate's cell held at the template against a fit without the
candidate. *(Measured: WP-1464, absent fluorite on a zincite pattern. Free, its cell
shrank 10.8 % and it took 14 ± 12 wt %. Bounded at ±1 %, it took 66 ± 24 wt %.
Hypothesis: the bound's width; tighter than the smallest difference between the
candidates' cells is the general form.)*
