# 9c. Many fits as one job: operating the run

Load it when a batch is running or about to run: budgeting, timing, naming and
logging its runs, and running fits side by side.
[`references/batch.md`](batch.md) is about reading what the fits show.

*A reference file of the `rietx` skill. The body it belongs to is
[`SKILL.md`](../SKILL.md); section numbers are the ones the body cites. Every
row carries its evidence: `(Measured: …)` names the run, `(Hypothesis: …)` what
is undecided. The **archive screening campaign** is a private, unpublished archive
of diffraction patterns, so its rows cannot be reproduced from this repository.*

## The rows

**9c.5 Budget a job from what a converged job costs on this batch, and read a
job past its budget as a diagnosis.** A job several times the median converged job is
a flat direction or a degeneracy (§8.13): read its trajectory, do not wait for it.
Time the jobs that raise too, in a `finally`. `rietx runs --label 'screen-1/*'`
(`rietx.runs.job_summary` in Python; 9c.32 names the runs) counts recorded runs by
state and sets the slowest, or the longest still running,
against the median of all timed runs, failed ones included. On a
chain, `first_rung_factor` sets a budget; it is off by default because cutting a fit
short can move its answer. *(Measured: WP-1464, a
slowest job 84× the median. It was a cell runaway, and its agent never saw it because
43 jobs that raised carried no time. Hypothesis: the factor for independent jobs.)*

**9c.11 Sum `fit_start`→`fit_end` for a fit's cost; never sum its stage
durations.** Stage spans leave out the work between stages. With
`stage_reports=True`, `fit_end` carries the reports' share as
`stage_report_seconds`. *(Measured: archive screening campaign, stage sums 20-27 %
low.)*

**9c.13 Read a re-used event log per run: `rietx events <log>`.** `EventStream`
appends, so a re-run into one path adds a second run, and `rietx events` (or
`rietx.history.aggregate.summarize_events`) reports each apart. A log older than
event schema 3 reads as one run and its durations mix the runs. For a reader of your
own, give each run its own path. *(Measured: archive screening campaign, a 10 s
calibration read as 459 s.)*

**9c.14 Pilot the model on a dozen patterns before multiplying it by N.** The
costly failure is a good fit to a wrong model, N times, and Rwp does not show it.
Look for a space-group setting taken from a bare symbol
(`SPACE_GROUP_SETTING_ASSUMED`), a wrong unit conversion in a shared calibration and a
misread axis. Pass a `diagnostics=` list to every `read_pattern` and act on what comes
back. Check a transcribed phase's cell mass against its source file's, which catches a
wrong composition but not every wrong origin. Check any reader of reference files
against values you did not derive. Time the pilot too (9c.31). *(Measured: archive
screening campaign, a misread GSAS axis and an ambiguous Cu₂O setting.)*

**9c.31 Pin the compute environment for the whole batch and check it on every
fit.** Thread count and package version change timings and version comparisons, and
nothing raises. Set the `*_NUM_THREADS` variables inside the driver, and save
`result.provenance` with each result. *(Measured: archive screening campaign, a pilot
42 % slower than planned under single-threaded BLAS.)*

**9c.32 Name every run with `label=`, after the thing that fit is about.**
Unnamed, a run takes its working directory's name, so a batch shows one name on every
row of `rietx watch`. Put the job first, `screen-1/zincite`, so
`rietx runs --label 'screen-1/*'` gathers it (9c.5). Every verb that records a run
takes `label=` (`fit`, `run_stage`, `refine`, `refine_sequential`, `Project.fit`), and
it changes no number. On a chain `label=` names the job and `labels=` the patterns.
*(Hypothesis: no campaign has yet run with labels on.)*

**9c.33 Run separate fits side by side in processes, never threads, and
leave each process's kernel pool at its default.** Threads queue on the GIL. Set the
`*_NUM_THREADS` variables in each process (9c.31), and do not set
`RIETX_COMPILED_THREADS=1`: the pool splits only a call large enough to repay it.
*(Measured: WP-1325, four threads ran a joint fit's Jacobians at 0.49× the speed of
one; WP-1464, a screen on 10 processes ran 1.9-2.8× slower with the pool pinned to one
thread, on a loaded machine. Hypothesis: whole fits on threads, not timed.)*

**9c.36 A screening batch runs without a closing stage, the default since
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
