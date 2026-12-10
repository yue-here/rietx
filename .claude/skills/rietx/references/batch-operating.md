# 9c. Many fits as one job: operating the run

Load it when a batch is running or about to run and the question is how to
run it well — budgeting a job's cost, timing stages, keeping the event log
honest, scoping the inventory, recovering from a per-unit failure. One
refinement is a unit of a larger job here: candidate models screened against
one pattern, or many patterns fitted independently rather than chained (§9b
is the chain, whose fits share an order and a path).
[`references/batch.md`](batch.md) is the companion file for reading what the
fits, once run, show — ranking, differencing, trusting an answer.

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

## The rows

**9c.5 Budget a job from what a converged job costs on this batch, and read a
job past its budget as a diagnosis.** §8.13: a stage that takes minutes is
telling you it is degenerate. On a chain `first_rung_factor` (yours, off by
default) is a factor times the dearest *converged* first rung, never a fixed
wall (WP-1127); a job several times the median converged job is a flat
direction or a degeneracy to read in its trajectory, not a fit to wait for.
Time the jobs that raise as well, in a `finally`, and count them beside the
ones that returned. For runs the package recorded, `rietx runs --label
'screen-1/*'` prints that count by state, the wall from first start to last
end, and the slowest run against the median of every timed run, failed ones
included rather than converged ones alone
(`rietx.runs.job_summary` in Python; 9c.32 names the runs). Run mid-screen,
it adds the longest a live run has gone against that median, so a runaway
shows before it ends. One screen of 204 independent cold fits on 10 worker
processes had a median job of 54 s and a slowest of 4559 s, 84× the median,
and that job was a cell runaway. 43 jobs raised and carried no time, so the
agent's summary printed a `nan` median, it never saw the 4559 s job, and it
reported the 89-minute screen as about 15 minutes. *(Measured: WP-1464, that
screen's timeline, one point for independent jobs; WP-1127 and the ramp run's
27 % measured the chain. Hypothesis: the factor for independent jobs, which
one screen does not set.)*

**9c.11 Sum `fit_start`→`fit_end` for a fit's cost; never sum its stage
durations.** Inter-stage bookkeeping belongs to no stage, so stage-level
totals are **systematically** low: fit-level agreed with an independent wall
clock to **0.62 %** while stage-level undercounted by **19.9 %** on one batch
and **~27 %** on another. Anyone budgeting a batch from summed stage durations
is 20–27 % low before any other error. A fit run with `stage_reports=True`
also carries `stage_report_seconds` on its `fit_end`, the rungs' share, which
no stage span holds. *(Measured: archive screening campaign
R3 — YBaCo₄O₇ at −19.9 % and the CuO/Cu₂O tranche at ~27 %, both audited
against an external clock, fit-level agreeing to 0.62 %.)*

**9c.13 Read a re-used event log per run: `rietx events <log>`.** `EventStream`
opens its file in **append mode**, so re-running a batch into the same path adds
a second run to the file. Since event schema 3 each opened stream writes a run
header first and `rietx events` (or `rietx.history.aggregate.summarize_events`)
reports every run apart. A log written before that has no header: it reads as
one run, and any duration derived from it mixes the runs. That once reported a
**10.276 s calibration as 458.995 s — 44.67×**. For such a log, or a reader of
your own, re-path per run, and note concurrent load on the machine as a
confound to state rather than to absorb. *(Measured: archive screening campaign
R3, the (La,Sr)FeO₃ series among two affected batches.)*

**9c.14 Pilot the model on a dozen patterns before multiplying it by N.** The
dominant failure at scale is not a bad fit but a *good* fit to a wrong model,
N times, and the errors that do it are invisible in the residual: a
space-group setting resolved from a bare Hermann-Mauguin symbol (**40 symbols
in gemmi's own table carry more than one setting**, and origin-2 coordinates
under an origin-1 setting converge at an ordinary Rwp with a whole reflection
class silently zeroed: read `SPACE_GROUP_SETTING_ASSUMED`), a unit conversion made
once in a shared calibration and therefore wrong in every pattern that uses
it, and a mis-parsed axis (**a GSAS FXYE with its `BANK` line commented out
returned `[50.0, 4399.6]°` instead of `[0.5, 43.996]°`** — same point count,
no exception, `provenance` `None`; the reader now reads such a file as GSAS and says so, `GSAS_BANK_COMMENTED`). Total cost is near-linear in length, so a
dozen patterns is a few per cent of a long run and tests all of it;
per-pattern cost is *sub*-linear in model size (**1.489 s → 4.170 s, 2.80× for
a 5.35× increase in reflections**), so the pilot's per-pattern time is an
upper bound — time it as well as reading it (9c.31). Pass `diagnostics=[]` to
every `read_pattern` and act on what comes back (it refuses an axis past 180° and
reports one at or below 0°), check a transcribed phase's cell mass against the source
file's own (**286.182 against 286.184, 7 ppm**, settled an ambiguous Cu₂O
setting whose origin-1 alternative was a 1:2 Cu:O compound — though mass
balance cannot catch the origin error above, so the two checks complement
rather than substitute), and validate any reference-file reader against check
values you did not derive. *(Measured: archive screening campaign — the Cu₂O
transcription against its own TOPAS `.inp`, the FXYE reader fallback on a
ZnCr₂O₄ pattern, and the CuO/Cu₂O tranche's five-to-six-phase cost scaling and
12-pattern timing pilot.)*

**9c.31 Pin the compute environment for the whole batch and assert it per
unit, not once at the start.** Thread count and package version are covariates
of every timing and every regression claim you will make: a 12-pattern timing
pilot ran **5.92 s per pattern against the same tranche's 4.17 s in the
previous round**, a **42 % miss** traced to single-threaded BLAS and caught
only because the pilot was timed before a chunk size was committed to. Version
drift is worse because it is silent — one machine's three separately-frozen
baseline environments had all become the *same* release, which unreproduces
every version-difference claim measured against them without any of them
erroring. Set the `*_NUM_THREADS` variables inside the driver rather than in
the shell that launched it, and record `result.provenance` per unit so a later
reader can tell which build produced which number. *(Measured: archive
screening campaign — the CuO/Cu₂O timing pilot's BLAS miss, and the campaign's
collapsed version baselines.)*

**9c.32 Name every run with `label=`, after the thing that fit is about.**
Unnamed, a run takes the name of the working directory it ran in, so a batch
driven from one directory writes one name down every row of `rietx watch`'s
list, and the reader tells the runs apart by start time alone. `label=` is on
every verb that records a run (`fit`, `run_stage`, `refine`,
`refine_sequential`, `Project.fit`) and costs one keyword at the call. Pass the
candidate, the phase, the specimen: the fact that makes this fit the one you
will want to reopen. Put the job first, `screen-1/zincite`, so
`rietx runs --label 'screen-1/*'` gathers the job (9c.5). It is telemetry, so it changes no number the fit produces
and appears in no result. On a chain `label=` names the job while `labels=`
names the patterns, and the list shows the pattern. *(Hypothesis: the limit it
removes is measured, WP-1424 having made the rows tell apart by start second
and reported that the record still names no run after its science. No campaign
has yet run with labels on, so whether a named list is read faster than a
timestamped one is undecided. What would decide it: a batch operator asked to
reopen a named candidate from the watcher list, against the same task on a
timestamped one.)*

**9c.33 Run separate fits side by side in processes, never threads, and
leave each process's kernel pool at its default.** A fit's per-pattern work is
short python stretches between short numpy and kernel calls, so threads queue
on the GIL rather than sharing the cores: four threads ran a joint fit's
per-pattern Jacobians at **0.49×** the speed of one, and holding BLAS and the
kernel pool to one thread each left that unchanged. One process per fit is the
parallel unit. Set the `*_NUM_THREADS` variables in each process (9c.31), and do not set
`RIETX_COMPILED_THREADS=1`: the kernel pool, `min(8, cores)` threads by
default, splits only a call large enough to repay it. A screen of 26 cold
fits on 10 worker processes and 10 cores ran
**1.9-2.8×** slower with the pool pinned to one thread, in all four interleaved
pairs, and 104 such fits ran 2.0× slower in both of two pairs. The screen took six
patterns (four CPD round-robin single-phase patterns, the GSAS-II fluorapatite
and 11-BM NAC) and fitted each alone and with each other CPD phase added, every
cell free. Every fit did the same
iterations to the same Rwp either way. Most of the gap is the slowest job, which
the default pool spreads over the cores the finished workers leave idle.
*(Measured: WP-1325, the per-pattern closures of a 60-pattern joint fit on 4
CPUs; WP-1464, the screen above on an arm64 Mac at load 9-84 from other work.
Hypothesis: whole fits behave the same on threads, not timed; and on a machine
the screen has to itself, the summed job time, 1.17× in the one pair run at
load 9-13, bounds the gap when every worker stays busy.)*

**9c.34 A screening batch runs without a closing stage, the default since
1.13; ask for one on the fits you report, with `plan.closing_window_tol =
CLOSING_WINDOW_TOL` (1e-3, from `rietx.schemas.plan`).** It refines
everything again on windows dropping 1e-3 of each peak, at **1.2-1.9×** the
fit. Without it, answers land 0.16-2.0 esd from the closing one and can
depend on the start values. Refit with it on the units a screen keeps and
those near its cut, which a shift that size can carry across it, and say
which setting each number came from: `result.stages[-1].name == "closing"`
when it ran. *(Measured: WP-2222 on 11-BM NAC, CPD cpd-1a and cpd-2 and the
bench's simulated trigger case, one fit each; WP-2002 on SRM 660c LaB6 and the
GSAS-II fluorapatite; no batch has timed it.)*
