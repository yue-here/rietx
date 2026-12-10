# 9c. Many fits as one job: deciding an answer across fits

Load it before you launch a screen of candidate models, a candidates ×
patterns grid or a pool of separate fits, because 9c.1, 9c.2 and 9c.35 decide
how the fits are set up. Load it again when the fits are in hand and the task
is to decide what they show together: ranking candidate models, differencing
two populations, auditing an aggregate, or judging whether an answer is
trustworthy at all.
One refinement is a unit of a larger job here: candidate models screened
against one pattern, or many patterns fitted independently rather than
chained (§9b is the chain, whose fits share an order and a path).
[`references/batch-operating.md`](batch-operating.md) is the companion file
for running the batch itself — budgeting, cost, logging, inventory — rather
than reading its answer.

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md); section numbers are the ones the body cites. Every
row carries its evidence: `(Measured: …)` names the run and its number,
`(Hypothesis: …)` names what would decide it. Where that run belongs to the
**archive screening campaign**, the tag names that corpus instead of a run a
reader can open — a screening campaign over a private diffraction archive of
laboratory, synchrotron and reactor-neutron patterns, refined against the
existing TOPAS, GSAS and XND answers for the same data wherever those survive.
The archive is unpublished and ships in no wheel, so those rows cannot be
reproduced from this repository; every number in them still comes from the log,
and no scientific magnitude of any specimen in it appears in any row.*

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

**9c.18 Read a code that fires on every fit as a statement about the model,
and reduce the volume before reading it at all.** Per-pattern diagnostics do
not scale and are not meant to: on 275 patterns `BOUND_HIT` fired **1289
times, 4.7 per pattern**, and `BACKGROUND_ABSORPTION` **841**.
`rx.diagnostics_summary(results)` is that rollup in one call: each code's count
of fits fired on, and the codes ranked by their share of the warnings
(signatures: [`api-batch.md`](api-batch.md)). A code with no
per-pattern variation carries no per-pattern information —
`PHASE_UNCONSTRAINED` on a fifth phase fired **275/275** and a
species-fallback code **36/36** — and the finding is one level up: a single
`BOUND_HIT` is a pattern that hit a bound, while a `BOUND_HIT` in most of them
is **a bound that is wrong**, including one you imposed yourself (a
`lor_strain` floor the operator had set, flagged in **178 of 215** patterns).
Change the model or the plan; refitting reproduces it. Read *which* parameter
`where` names rather than merely that the code fired — two draft conclusions
in this campaign were wrong because a `BOUND_HIT` was attributed to the wrong
parameter. *(Measured: archive screening campaign — the 275-pattern CuO/Cu₂O
reduction series for the volume and the rollup, and the 11-BM GeNi₂O₄ series
for the operator-set `lor_strain` floor at 178 of 215 patterns, 83 % of that
series.)*

**9c.19 Gate every summary statistic on determinacy, state the gate beside the
number, and report the screened n.** Reference and fitted rows alike carry
undetermined parameters, and differencing them silently is how a batch
publishes noise: real rows read a cell edge whose **esd was an order of
magnitude larger than the edge itself**, a microstrain esd of **78011**, and a
phase present at **6e-5 wt %**. Screen by a minimum weight fraction and by the
untrustworthy-value codes (`PHASE_UNCONSTRAINED`, `BOUND_HIT`, `FLOOR_HIT`) before
differencing anything, then say so with the result — a median screened to
patterns above 1 wt % that did not declare its screen could not be reproduced
from the saved rows by a later audit, which is a defect in the record even
where the value is right. The screen is not cosmetic: one unscreened draft
median read **0.329 pp where the screened one was 0.931 pp over 142 rows**.
*(Measured: archive screening campaign, the CuO/Cu₂O tranche's cross-code
agreement medians and their re-audit.)*

**9c.20 Sum each side's weight percents over the phases the comparison shares
before differencing them.** `weight_percent` normalises over the phases *in
the model*, so a model missing a real phase pushes every remaining fraction
toward 100 % — one five-against-six-phase comparison inflated four phases'
apparent disagreement **12–14×** through exactly that, and it was first
written up as a separate "normalisation basis" defect before review reduced it
to the omitted phase itself: one mechanism, not two. The tell sits on the
*reference* side, since a rietx model's own fractions always sum to 100:
exported columns summing **well short of 100 %** say the generating model
carried a phase the export does not. Difference like-for-like sums and print
the assertion rather than claiming it in prose. *(Measured: archive screening
campaign — the CuO/Cu₂O five-against-six-phase comparison, and the audit that
reclassified my first account of it.)*

**9c.34 Keep the best stage by reading the stage records, never the event log.**
Each `StageResult` carries its own `rwp` and `termination`, so a batch driver
keeping the best stage of a fit picks from `result.stages` alone. Compare `rwp`
only between stages that fit the same range and mode, and read a stage whose
`status` is `max_iter` as unfinished whatever its `rwp` says. A `converged`
stage whose `termination` is `slow_descent` stopped while still falling
slowly (`STAGE_SLOW_DESCENT`). *(Hypothesis: the fields are new in WP-1334,
and no batch has used them yet.)*

**9c.35 Read each candidate's cell against its template before ranking it:
a candidate that lowers Rwp from a walked cell, or from one resting on its
bound, is not identified.** 9c.2 is the candidate the data cannot see. This is
the other half: a candidate the data sees only through a moved cell. The moved
cell lets it take a present phase's peaks. On the CPD round-robin zincite pattern, absent
fluorite with its cell free shrank that cell by 10.8 %, under `CELL_RUNAWAY`'s
15 %, so no code named it. It lowered Rwp from 10.60 % to 10.23 % and took
14 ± 12 wt %. Bounded at ±1 %, the cell sat on its bound (`BOUND_HIT`), Rwp
fell to 10.07 % and fluorite took 66 ± 24 wt %, so a bound alone does not end
the imitation. In one in-situ screen of 204 cold fits, an absent candidate's
cell more than doubled along one axis in the first Le Bail stage and kept a
nonzero scale to the end. In the same session a minority candidate lowered χ²
while its cell left its template, and the chain's two directions disagreed on
that cell by 18σ. The protocol that agent ended with raised no
`SEQUENTIAL_PATH_DEPENDENT`: each candidate's cell bounded near its template,
and each candidate tested as a fit with its cell held at the template against
a fit without it. *(Measured: WP-1464, 12 CPD round-robin candidate pairs
fitted free and at ±1 %, and in-situ series 1's second agent session with this
WP's replay of its 204 jobs. Hypothesis: the bound's width. That session used
±1 % and then ±0.3 % for candidates whose cells differ by little, and a bound
tighter than the smallest metric difference between candidates is the general
form, undecided.)*
