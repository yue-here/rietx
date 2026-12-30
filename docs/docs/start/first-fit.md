# A first fit in Python

This tutorial runs a refinement from Python, from an example project included with the package to a two-phase Rietveld fit of synchrotron data.

A fit takes three objects and returns one. You supply a `PatternData` from
`read_pattern`, a `Structure` from a CIF, and an `Instrument` that describes the
diffractometer. The package returns a `RefinementResult`.

Throughout this manual, the `examples/` scripts, and the API calls the history
prints back at you, `rietx` is imported as `rx`.

## If you have no data yet

The package offers {{ N_EXAMPLES }} example projects. Each is a real specimen
with a published reference value.

```python
from rietx.examples import list_examples

for example in list_examples():
    print(f"{example.name:8} {example.title}")
```

```text
fap      GSAS-II LabData — fluorapatite (lab CuKα doublet)
nac      APS 11-BM — NAC + CaF₂ (synchrotron capillary)
cucr2o4  APS 11-BM — CuCr₂O₄ + CuO (17 temperatures, 6.8 to 288.7 K)
```

The first is an ordinary laboratory pattern and the second a synchrotron
pattern. Both come with the package, and each carries the refinement protocol
its acceptance suite measures. The third is a series of 17 synchrotron patterns
on a temperature ramp. Its files are downloaded when you first build it, about
7 MB, so that step needs a network. `ExampleInfo.description` says what each
teaches.

`rietx.examples.build_example` writes one out as a `.rex` project directory
([](../concepts/project.md)) at its starting values. Nothing is fitted. The
refinement is yours to run. The project stores no plan, as a new project does.

```python
import tempfile

from rietx.examples import build_example

with tempfile.TemporaryDirectory() as parent:
    project = build_example("fap", parent)
    print(project.path.name)
    print(project.doc.mode, len(project.refinement.structure.phases[0].atoms), "atoms")
    print(len(project.data.two_theta), "points")
```

```text
fap.rex
rietveld 7 atoms
5753 points
```

In the GUI the same examples are listed on the empty screen, and selecting one
opens it. The first open makes your own copy
([The GUI: a first fit](gui-quickstart.md#start-with-an-example)).

## The minimal call

The files here are the ones the worked example further down uses: an APS 11-BM
pattern of Na₂Ca₃Al₂F₁₄ and the COD structure of that phase.

<!-- api-doc: no-exec — the paths are the walkthrough's data files, which are not on the docs build's path -->
```python
import rietx as rx

data = rx.read_pattern("11BM_NAC.fxye")
structure = rx.Structure.from_cif("cod_1000236.cif")
instrument = rx.Instrument.debye_scherrer(wavelength=0.4139090)

result = rx.refine(data, structure, instrument, plan="mccusker_default")
print(result)
```

`print(result)`, which is `str(result)`, shows what a bare result can say
without the model that produced it. It lists each stage's status, every
diagnostic and the provenance, with the agreement indices last. An error prints
in full and every other diagnostic on one line, naming the purposes it is a
warning under, because `print` passes no deliverable.
`result.summary(deliverable="qpa")` takes one.

```text
RefinementResult: converged (rietveld)
  stage scale_bkg: converged (2 evals, ftol=1e-06)
  ...
  stage profile: converged (6 evals, ftol=solver default), max|Δθ|/esd=0.000
  diagnostics: 1 row, 0 errors; no deliverable given, so none is printed in full
    CAPILLARY_OFFSET_UNAVAILABLE at instrument.geometry.goniometer_radius_mm: info
    pass deliverable= to summary() for the rows that decide your purpose; every row is in result.diagnostics
  provenance: rietx ..., backend=numpy, solver=lm
  Rwp 0.1337 (background alone 0.7355) / Rexp 0.0357 (GoF 3.75), Rp 0.0723, χ² 14.1, DW 0.11
```

`RefinementResult.status` is a plain string, one of `converged`, `max_iter` and
`diverged`. The second of those means the solver ran out of iterations. It does
not mean the fit failed.

`Statistics.rwp` is a fraction rather than a percentage. 0.1337 is the Rwp of
13.4 % you would quote in a paper, and every R-factor in the package is stored
this way. On a `Refinement` session, `Refinement.summary()` prints more, because
the session holds the compiled model. It adds the report's account of where the
misfit lies to the same rows.
[Agreement statistics](../theory/estimation.md#agreement-statistics) defines
each statistic.

One more line draws the fit:

<!-- api-doc: no-exec — it needs a result from the reader's own data -->
```python
result.plot(path="nac_fit.png")
```

```{image} ../figures/nac-fit-light.png
:class: only-light
:alt: Observed points, calculated line, the obs minus calc difference below them and one row of reflection ticks per phase below that
```

```{image} ../figures/nac-fit-dark.png
:class: only-dark
:alt: Observed points, calculated line, the obs minus calc difference below them and one row of reflection ticks per phase below that
```

Reading down, the figure shows the observed points, the calculated line, the
`obs − calc` difference on the same axis at the same scale, then one row of
reflection ticks per phase. The residual sits directly under the peaks that
caused it, and nothing comes between them. Every series is named in the
right-hand margin rather than in a legend the eye has to look up. The fit
statistics sit in the corner, because a figure's title is its caption.

The result records the λ the fit used, and the 2θ axis states it. The other
arguments window the pattern, change the axes and move the residual into a panel
of its own. `RefinementResult.plot` passes them to `rietx.viz.plot_result`, whose
arguments [API: indexing and export](../reference/api-indexing-export.md#export-and-plots) lists.

## `refine` or a `Refinement` session

`refine` runs one fit and discards the session. It is the right call when one
fit is all you need. It keeps no history unless you pass a file path
(`history="fit.jsonl"`), because a history held in memory would go with the
session.

The object form keeps the session:

<!-- api-doc: no-exec — it refines the reader's own pattern -->
```python
ref = rx.Refinement(structure, instrument)
result = ref.fit(data, plan="mccusker_default")
result = ref.fit(data, plan="mccusker_structural")   # continues from the first
```

`Refinement` holds the models between calls, so the second `fit` starts where
the first stopped rather than from the CIF. Three things come with that:

- `Refinement.fitted_structure` and `Refinement.fitted_instrument` return the
  models as the last fit left them.
- `Refinement.history` records every stage as a node you can go back to, and it
  is on by default here. `Refinement.edit` puts a change to the model on the same record,
  so adding a phase is a recorded move rather than a fresh start.
  [How to branch a refinement](../guides/branch.md) goes back to a node and
  forks a new line from it.
- `Refinement.report` builds the `FitReport` with the compiled model attached.
  `build_report` on a bare result has no compiled model, so its report stops at
  Layer 0 ([](../concepts/report.md)).

Reach for the object form as soon as a fit needs a second attempt, which in
practice is most of the time.

## Pawley before Rietveld

Get the peaks into the right places before you ask a structure to explain their
intensities.

A Pawley fit (`mode="pawley"`) refines the cell, the zero shift and the profile
with one free intensity per reflection instead of intensities computed from the
structure. It therefore converges from a much worse start, and it tells you
whether the profile is right independently of whether the structure is. Only
then does a Rietveld fit (`mode="rietveld"`, the default) face a fair question.
This is the IUCr guidelines' own advice for a partial or uncertain model
{cite}`mccusker1999`. The profile it reaches can then be held for the Rietveld
fit. `mode="lebail"` is the other structure-free fit, with the intensities
extracted between solves instead of refined. It needs a cell and widths near
the answer, and from a poorer start it can stop far from the minimum and still
report itself usable
([Le Bail against Pawley](../reference/le-bail.md#le-bail-against-pawley)).

There is a second reason to run one. A Pawley report flags observed peaks the
model does not account for, so an impurity phase shows up as residual peaks at
positions you can identify, before it can distort a structural refinement by
being absorbed into a background or a width.

```{image} ../figures/impurity-peak-light.png
:class: only-light
:alt: Two zoomed panels near 7.5 degrees; the left has an observed peak with no calculated intensity, the right fits it
```

```{image} ../figures/impurity-peak-dark.png
:class: only-dark
:alt: Two zoomed panels near 7.5 degrees; the left has an observed peak with no calculated intensity, the right fits it
```

The Pawley fit knows nothing about CaF₂, so the line at 7.52° is observed
intensity the model cannot place, and the report says so. Adding the phase
accounts for it.

Only one of those directions carries evidence. A Pawley intensity is fitted to
the counts in the reflection's own window, so a reflection the pattern does
not show is assigned almost nothing, and nothing in the report reads the
absence. Reading it takes a count of predicted positions carrying no intensity
above the fitted background. An indexing run's validation reports that
count, as `PawleyValidation.predicted_but_absent`
([`INDEX_PREDICTED_BUT_ABSENT`](../reference/diagnostics-indexing.md#index_predicted_but_absent)).
Texture can empty a reflection the same way, so either one shows up in the
Rietveld fit that follows, where the intensity is computed from the structure.

The cell is on the same footing, and how far depends on how crowded the pattern
is. Where reflections are dense, extracted intensities can index one pattern
more than one way, so a structure-free cell that fits better than a structural
model does can still be the wrong cell {cite}`peterson2005`. Where they are
resolved a structure-free cell is as good as a structural one, and the check is
cheap to skip.
On the 11-BM LaB₆ pattern, at 0.014 reflections per FWHM, Le Bail, Pawley and Rietveld agree on
*a* to 0.4 ppm with the same esd to 3 %. Reflections per FWHM is the number to
look at, and crowding rather than low symmetry is what drives it.

### With no structure at all

A Pawley fit computes no structure factors, so it does not need a structure.
A space group and a unit cell are enough. In the GUI, the `Phases` row of the New
project dialog takes either a CIF or a typed cell, and choosing the second sets
the mode to `pawley`. Type the symbol first. The form then asks for the cell parameters
that symbol leaves free, which for `R -3 c` is `a` and `c`. The rest follow from
the symmetry.

From Python the same scaffold is `rietx.schemas.structure.lebail_scaffold`,
which takes the symbol and all six cell parameters:

```python
from rietx.schemas.structure import lebail_scaffold

structure = lebail_scaffold("R -3 c", (4.7591, 4.7591, 12.9918, 90, 90, 120))
print(structure.phases[0].space_group, len(structure.phases[0].atoms))
```

```text
R -3 c 1
```

The one atom is there because a `Phase` cannot have an empty atom list. It
contributes nothing, because `lebail` and `pawley` mode force-fix every atom
parameter. `Refinement.parameters()` marks each of them as
`ParameterRow.mode_fixed`, and
[Which parameters refine](../concepts/parameters.md#which-parameters-refine)
gives the other reasons a parameter stays fixed. When you later have a
structure, `ref.edit(structure=…)` replaces the scaffold, and the mode goes back
to `rietveld`. Indexing reaches the same scaffold from the other side, when the
cell comes from an indexing run rather than from you.

### Not even a cell

If you do not know the cell either, start from the pattern alone. In the
GUI, leave `Phases` empty in the New project dialog. In python, `Project.create`
takes no `structure=` at all:

<!-- api-doc: no-exec — it creates a directory from the reader's own files -->
```python
project = rx.Project.create("unknown.rex", pattern="unknown.xye",
                            instrument=instrument)
```

That project has zero phases. Peak picking and indexing work over it, which is
how you find the cell. Pick the peaks, index them and adopt a candidate, and the
project becomes a Pawley one with a scaffold structure.
[Tutorial notebook 03](tutorials/03_peaks_indexing_pawley.ipynb) walks that
loop, and [the indexing chapter](../theory/indexing.md) is its theory. Until the
project has a phase, refining it raises `NoPhasesError` and the GUI's `Refine ticked`
button is disabled. With no phase there is nothing but the background to fit, and a
plan run over one would converge on the background and report success.
`Refinement.predict` still works, because evaluating the background as it
stands is not a refinement.

## Worked example: a synchrotron pattern with an impurity

`examples/nac_11bm.py` refines Na₂Ca₃Al₂F₁₄ against APS 11-BM synchrotron data
in three moves. It runs a Pawley fit, adds the CaF₂ impurity that the fit's
report exposes, then runs Rietveld. The test suite runs it on every push.

```sh
python examples/nac_11bm.py
```

```text
pattern: 59498 points, 0.50-59.99 deg, sigma from file: True
phase: Na2Ca3Al2F14, I 21 3, a=10.257 A, 6 asymmetric atoms

Pawley:   status=converged  Rwp=0.1348  GoF=5.12  a=10.251213 A
Rietveld: status=converged  Rwp=0.0933  GoF=3.54
          a = 10.251216 +/- 0.000040 A (COD reference 10.257(1); high-accuracy powder ~10.2497-10.2506)
          warning[FLOOR_HIT]: phases.1.atoms.Ca.biso refined to its floor (ρ=+0.187).
            at: phases.1.atoms.Ca.biso
            help: ...
          info[CAPILLARY_OFFSET_UNAVAILABLE]: ...
```

It goes on to print the report summary, its five worst regions, and the history
tree.

The script is three blocks. First, read the pattern, the structure and the
instrument, and set the profile starting values in the right decade for 11-BM's
resolution:

```{literalinclude} ../../../examples/nac_11bm.py
:language: python
:dedent: 4
:start-at: data = rx.read_pattern
:end-before: "# --- Pawley first"
```

Then the Pawley fit, which refines the cell and the profile without the
structure, and tags the node it reached:

```{literalinclude} ../../../examples/nac_11bm.py
:language: python
:dedent: 4
:start-at: "# --- Pawley first"
:end-before: "# --- Rietveld seeded"
```

Then the impurity its report exposed, added as a recorded model edit, and the
Rietveld fit that follows with a displacement stage appended to the preset:

```{literalinclude} ../../../examples/nac_11bm.py
:language: python
:dedent: 4
:start-at: "# --- Rietveld seeded"
:end-before: return data, ref, pawley, result
```

The imports, and the `main` that builds the report and prints the history, are
in the file itself.

Six things in it are moves that any later refinement repeats:

- One `Refinement` is the session. `Refinement.fit` can be called again, and the
  models carry over.
- Every stage commits a node. `Refinement.history` holds both refinements and the
  model edit between them, and `RefinementTree.tag` names a node to come back
  to:

  ```text
  t5544a638  13 nodes  data=11BM_NAC.fxye
   n0000  root                   —
   n0001  stage:bkg              Rwp 0.7664
   n0002  stage:zero             Rwp 0.5130
   n0003  stage:cell             Rwp 0.1517
   n0004  stage:profile_w        Rwp 0.1502
   n0005  stage:profile          Rwp 0.1348  [pawley]
   n0006  edit_model:add CaF2 impurity phase —
   n0007  stage:scale_bkg        Rwp 0.1250
   n0008  stage:zero             Rwp 0.1229
   n0009  stage:cell             Rwp 0.0991
   n0010  stage:profile_w        Rwp 0.0991
   n0011  stage:profile          Rwp 0.0990
  *n0012  stage:biso             Rwp 0.0933
  ```

  [How to branch a refinement](../guides/branch.md) works with that record.
- A plan is editable. `plan.stages.append(rx.Stage("biso", [...]))` adds a
  displacement stage after the preset's. `Stage` takes parameter names in
  which `*` matches any run of characters (`phases.*.atoms.*.biso`).
  [How to add a stage](../guides/plan.md#name-the-parameters-a-stage-frees) says
  how such a name matches, and the [parameter map](../reference/parameters.md)
  and the [instrument parameter map](../reference/parameters-instrument.md)
  list every name.
- `RefinementResult.parameter` looks one parameter up by path, with its esd:
  `result.parameter("phases.0.cell.a").stderr`.
- `RefinementResult.diagnostics` is the channel for "your answer is wrong
  although Rwp is fine". Read it every time.
  [About the report](../concepts/report.md#getting-a-report) says what a
  diagnostic carries, and [Diagnostic codes](../reference/diagnostics.md) lists
  every code.
- `build_report` turns the result into a `FitReport`. The report says where the
  misfit is, what would fix it, and whether the package is confident enough to
  say so.

## The `RefinementResult` object

`RefinementResult.status` says whether the solver converged, and nothing
about whether the fit is any good. A model that matches nothing can converge.
Compare `Statistics.rwp` with `Statistics.rwp_without_phases`, the Rwp the
background reaches alone. If the two agree, the phases explain nothing of the
pattern. `RefinementResult.usable` is `status == "converged"` with no
diagnostic at level `"error"`. A refinement raises none at that level today, so
`usable` says no more than `status` does. `RefinementResult.diagnostics` holds
the findings, and each warning names a number you may not quote.
`RefinementResult.statistics` carries the agreement indices, of which
`Statistics.rwp` and `Statistics.gof` are the two usually quoted, and
`Statistics.n_points`, `Statistics.n_free_parameters` and
`Statistics.esd_inflation` are what you need to read them.

The curves are on the result as `RefinementResult.y_obs`,
`RefinementResult.y_calc` and `RefinementResult.y_background`, over
`RefinementResult.two_theta`. `RefinementResult.plot` writes an
observed/calculated/difference figure with matplotlib.
[The refinement result](../reference/result.md) gives the rest of the
object's fields. Among them are the structure R-factors
(`RefinementResult.phase_agreement`) and the counts that say whether the
pattern supported the model (`RefinementResult.data_support`).
[Derived quantities](../reference/derived.md) gives the bonding geometry
(`RefinementResult.geometry`).

Rwp is a fit statistic and not the answer. This package can show you a fit whose
Rwp improved while its displacement parameters and phase fractions moved away
from the truth. What it hands you instead is [the report](../concepts/report.md).

## Your own data

`examples/nac_11bm.py` builds its structure and instrument in code, which is the
shortest way to show a whole fit. For your own experiment,
[API: everyday calls](../reference/api.md#model-objects) lists the fields of
`PatternData`, `Structure` and `Instrument`, and
[Data rietx fits](../switching/at-a-glance.md#data-rietx-fits) says which
instrument preset matches your diffractometer.
[How to calibrate an instrument on a standard and reuse it](../guides/calibrate.md)
measures the instrument once and carries it to each sample.
[About the project](../concepts/project.md) says how a `.rex` project keeps your
pattern file, its settings and its history.
