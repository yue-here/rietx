# Sequential refinement from another program

This page takes a user of GSAS-II's sequential refinement, a TOPAS batch run or FullProf's cyclic mode to a first series in rietx.
[How to fit a temperature series](../guides/series.md) runs the whole route on a synthetic ramp, and [Sequential refinement](../reference/series.md) documents every argument.

## The route

The typical temperature series runs on an unchanged instrument.
Each of the three programs runs it the same way: calibrate the instrument, fix its parameters, and refine the specimen on each pattern in turn.
rietx runs it in three steps:

1. Calibrate the instrument on a standard with `plan="instrument_calibrate"`, its certified cell held, or on the pattern of the series with the sharpest peaks.
2. Pass the calibrated instrument to `rx.refine_sequential` with `plan="series_sample_refine"`.
   The plan refines each pattern's scale, background, lattice parameters and specimen broadening, and on a flat plate the specimen displacement.
   It refines no other instrument parameter, so the zero shift and the profile terms keep the calibrated values on every pattern.
3. Read each parameter across the series with `SeriesResult.trajectory`.

Pass `plan="mccusker_default"` instead when the setup may have changed during the series.
It refines the profile terms on every pattern too, with the specimen displacement on a flat plate and the zero shift otherwise.
Give an instrument read from a file back to the plan first, because its calibration loads fixed ([When the instrument cannot be held](../guides/series.md#when-the-instrument-cannot-be-held)).

## What is different

### A fixed parameter stays fixed

In the three programs a parameter's own flag or codeword fixes it, and the series honours that flag on every pattern.
rietx does the same with the refine setting: `vary=False` on the models you pass in keeps a parameter fixed on every pattern, whatever the plan frees.
`series_sample_refine` frees no instrument parameter but the background and the specimen displacement, so the calibration needs no setting under it.
A declaration holds a parameter on every pattern too: `declare=rx.Declaration(held=["instrument.zero_shift"])`.

### Each pattern starts from the one before

The first pattern runs the whole plan from your starting models.
Each later pattern starts from its neighbour's answer and runs the plan as one stage.
A fit that diverges is refitted from the neighbour's answer with the whole plan, and then from your starting models.
A held parameter keeps your value on every one of these attempts.

### One value shared by every pattern is a joint fit

A series fits each pattern alone, so it cannot refine one zero shift for all the patterns.
`rx.refine_joint` fits the patterns together and takes the same `Declaration`, with `shared=` for a common value and `parametric=` for an equation in temperature.
The series call refuses both and names the joint call.
A term that is fixed on your models stays fixed under `shared=`, and an instrument read from a file loads that way.

### The esds are conditional on what is held

Each pattern's esds count that pattern's noise.
They leave out the calibration's error, as any least-squares esd leaves out a parameter the fit holds.
A calibration error moves every pattern's lattice parameters by the same fraction.

## GSAS-II

GSAS-II refines the histograms a sequential refinement selects one after another, with one set of refinement flags for all of them.
Each GSAS-II control has a rietx argument:

| GSAS-II | rietx |
| --- | --- |
| the histograms selected for the sequential refinement, in order | `rx.refine_sequential(patterns, structure, instrument, x=temperatures, x_label="T (K)")`, in the order of `patterns` |
| the refinement flags, the same for every histogram | `plan=`, run whole on the first pattern |
| instrument parameters read from an `.instprm` or `.prm` file, with no refinement flag set | the file read with `rx.read_gsas2_instprm` or `rx.read_gsas_prm`, or a calibration, passed as `instrument` with `plan="series_sample_refine"` |
| Copy results to next histogram? | the default, `carry=["*"]`: each pattern starts from the one before |
| the same box cleared, each histogram from the project's values | `carry=[]` with `staged=True`: each pattern starts from the starting models and walks the whole plan. GSAS-II starts a histogram's phase parameters from its own earlier sequential result when one is stored, and rietx keeps none between runs |
| Reverse order? | `direction="backward"`. `direction="both"` runs both orders and lists each parameter's gap between them in `SeriesResult.direction_gaps` |
| the sequential results table | `series.to_table(paths=[...])` and `series.write_csv(path)`; `series.trajectory("phases.0.cell.a")` for one column |
| a pseudo-variable over the table's columns | a derived path such as `qpa.<phase>` in `to_table`; other expressions have no rietx counterpart with an esd |

After the first pattern, rietx collapses the plan into one stage by default, since a converged neighbour is a good start.
GSAS-II refines every histogram with its whole set of flags at once.
`staged=True` walks the whole plan on every pattern.
On three patterns of a synthetic LaB₆ ramp, `carry=[]` with `staged=True` took 107 iterations against 68 for the default, and both gave the same lattice parameters to 10⁻⁶ Å.

## TOPAS

TOPAS has no series mode of its own.
A series is a batch file, or `num_runs` passing values between runs through `out` and `#include`.
Marking the instrument's parameters with `!` in the include file keeps them fixed in every run.

| TOPAS | rietx |
| --- | --- |
| a batch file over the data files, or `num_runs` | `rx.refine_sequential(patterns, ...)` over the patterns in order |
| `out` and `#include` passing the refined values to the next run | the default `carry=["*"]` |
| the instrument's `prm` values with `!` | the calibrated instrument passed in, with `plan="series_sample_refine"` |
| refined values written to a results file per run | `series.write_csv(path)` |

One input refining several files with a shared `prm` is a joint fit in rietx, as [A parametric equation is a formula](topas.md#a-parametric-equation-is-a-formula) describes.

## FullProf

FullProf's cyclic mode (`CYC`) runs one PCR over the files and rewrites it after each one, so every file uses the same codewords.

| FullProf | rietx |
| --- | --- |
| cyclic mode over the files | `rx.refine_sequential(patterns, ...)` over the patterns in order |
| the PCR rewritten after each file, the next file starting from it | the default `carry=["*"]` |
| codeword 0 on the zero and the profile parameters, or a resolution file (`Res` ≠ 0) | the calibrated instrument passed in, with `plan="series_sample_refine"` |
| a multi-pattern PCR (`NPATT`) refining several patterns at once | `rx.refine_joint`, with the arguments [`fullprof.to_joint_refinement`](../reference/foreign-files.md#a-fullprof-joint-refinement) reads from the PCR |
