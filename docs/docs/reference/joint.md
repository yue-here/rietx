# Joint refinement

This page gives `JointRefinement` and `refine_joint`, which refine one structure against several patterns at once: their arguments, which parameters the patterns share, how to steer a joint fit by hand, two radiations in one fit, a refinable wavelength, the joint result and its per-pattern half, the events and cancellation of a joint fit, and a report per pattern.

The patterns are stacked into one residual {cite}`vondreele1997`.
GSAS-II calls this a combined refinement, and calls each pattern a histogram, as rietx does.
Shared structural parameters draw information from every pattern, while each pattern keeps its own `Instrument` for its wavelength, geometry, resolution and background.
A series of patterns of a changing specimen is a chain instead ([Sequential refinement](series.md)), and a parameter that follows an equation of each pattern's coordinates is declared on a joint fit ([Parametric refinement](parametric.md)).
[How to fit an X-ray and a neutron pattern together](../guides/joint.md) runs a joint fit from start to finish.

## Entry points

<!-- api-doc: no-exec — it refines the reader's own patterns -->
```python
import rietx as rx

joint = rx.JointRefinement(structure, [instrument_a, instrument_b])
joint.use_preset("mccusker_default")                # or set_vary, row by row
result = joint.fit([pattern_a, pattern_b])

result = rx.refine_joint([pattern_a, pattern_b], structure, [instrument_a, instrument_b],
                         plan="mccusker_default")
```

`refine_joint` is the same run as one call, with the patterns first.
Both return an ordinary `RefinementResult`, with the per-pattern half on `RefinementResult.patterns` ([Joint result](#joint-result)).
`JointRefinement.fit` takes the patterns in the order of the instruments given to the constructor, and the two lists must be the same length.

| Argument | Taken by | Default | Does |
|---|---|---|---|
| `structure` | constructor, `refine_joint` | required | one `Structure`, or a list of one per pattern with different starting values ([Starting values per pattern](parametric.md#starting-values-per-pattern)) |
| `instruments` | constructor, `refine_joint` | required | one `Instrument` per pattern |
| `declare` | constructor, `refine_joint` | `None`, the empty `rietx.Declaration` | which parameters each pattern refines on its own, which they share, which are held, and which an equation computes ([Shared parameters](#shared-parameters)) |
| `coordinates`, `variables` | constructor, `refine_joint` | `None` | the coordinate table and the named quantities an equation reads ([Parametric refinement](parametric.md)); the equations themselves go in `declare=rx.Declaration(parametric=[...])` |
| `backend`, `solver` | constructor, `refine_joint` | `"numpy"`, `"lm"` | as for a single fit ([Entry points](refinement.md#entry-points)) |
| `plan` | `fit`, `refine_joint` | `None`: the parameters set to refine ([What refines](#what-refines)) | a preset name, a `RefinementPlan` or its `PlanSpec` |
| `mode` | `fit`, `refine_joint` | `"rietveld"` | `"rietveld"` or `"pawley"` ([Modes](#modes)); `"lebail"` raises `NotImplementedError` |
| `two_theta_limits` | `fit`, `refine_joint` | `None` | one `(low, high)` for every pattern, or one per pattern |
| `weights` | `fit`, `refine_joint` | `None`, 1.0 each | one positive relative weight per pattern's residual block |
| `staged` | `fit`, `refine_joint` | `None` | `False` frees everything the fit refines at once, in one stage named `all_at_once`; `None` and `True` free it in stages |
| `events`, `cancel`, `telemetry`, `label`, `progress` | `fit`, `refine_joint` | `None` | as on `Refinement.fit` ([Events and cancellation](#events-and-cancellation)) |

| Attribute | Holds |
|---|---|
| `JointRefinement.n_patterns` | how many patterns there are |
| `JointRefinement.mtable` | the joint parameter table: one ordinary table per pattern, threaded by a column map that folds the shared columns onto one |
| `JointRefinement.parameters()` | every parameter as `ParameterRow`s, held rows included, under the joint names ([Shared parameters](#shared-parameters)) |
| `JointRefinement.set_vary` and the other steering verbs | [Steering a joint fit](#steering-a-joint-fit) |
| `JointRefinement.parametric` | the parametric declarations as resolved at construction ([Reference and scale](parametric.md#reference-and-scale)) |
| `JointRefinement.fitted_structures`, `JointRefinement.fitted_instruments` | after a fit, each pattern's refined models; the shared parameters are identical across the structures |
| `JointRefinement.result_` | after a fit, the result; `None` again once a verb edits the table, as on `Refinement`, while `refit` still restarts from that fit |
| `JointRefinement.report` | the `FitReport` for one pattern ([Report per pattern](#report-per-pattern)) |
| `JointRefinement.check_rigid_bodies`, `JointRefinement.geometry` | the single fit's rigid-body check and bonding table, which a joint fit does not have: each raises `NotImplementedError` naming the single-pattern route ([Rigid bodies](#rigid-bodies)) |
| `JointRefinement.run_stage`, `JointRefinement.profile_interval`, `JointRefinement.remove_variable`, `JointRefinement.checkout` | four more of a single fit's verbs that a joint fit does not have: each raises `NotImplementedError` naming what to do instead |

## What refines

A joint fit with no `plan` refines the parameters set to refine, as a single fit does ([Entry points](refinement.md#entry-points)).
Set them with `JointRefinement.set_vary` and `JointRefinement.use_preset`, or on the models before you build the joint fit.
A parameter each pattern has its own copy of takes that pattern's setting.
A parameter the patterns share has one setting, so patterns whose models disagree on it are refused with a `ValueError` when the joint fit is built.
A setting on a parameter that an equation drives refines the equation's coefficients.

`fit` raises a `ValueError` before any work where nothing is set to refine, and where nobody has set the background or the scale of a phase in some pattern.
The message names each such row.
With a named plan, a parameter set to refine that no stage frees is refused too.

## Modes

A joint fit runs in Rietveld or Pawley mode.
`fit(mode="lebail")` raises `NotImplementedError`.
Le Bail's partition runs between solves, and the joint solve has no place for it.

In Pawley mode each pattern keeps its own block of per-reflection intensities, and no intensity is shared.
The patterns are coupled only through what else they share: the cell, an instrument parameter, or a parametric equation's coefficients.
A Pawley fit that shares none of these is N single fits, and `fit` refuses it with a `NotImplementedError` that says so.
A time-of-flight bank has no Pawley mode yet, so a joint Pawley fit holding one is refused by the bank's compile, which names the pattern.
A parametric equation on a parameter Pawley cannot refine, such as an atom's `biso`, is refused with a `ValueError`.

Every stage leaves out what a single Pawley fit leaves out: each atom parameter, each phase scale and each texture coefficient.
The test reads what each column moves in every pattern, so a coefficient that drives only `biso` is left out too.
`JointRefinement.parameters()` marks those rows `mode_fixed` after a Pawley fit, or when called with `mode="pawley"`.
The intensities count as free parameters in each pattern's statistics and in the pooled ones.
`PAWLEY_OVERLAP_UNRESOLVED` and `PAWLEY_OFF_DATA_RIDGED` go on the pattern they are about, in its `PatternResult.diagnostics`.
A Pawley result keeps the last stage's compile, as a single Pawley fit does, so it never carries `FROZEN_COMPILE_STALE`.

Each pattern's intensities are its own columns of the solve, so a large Pawley library takes the blocked layout ([Large libraries](parametric.md#large-libraries)).
On a synthetic LaB6 ramp of 4 200 points and 19 reflections a pattern, 100 patterns refined 2 208 columns in 1.05 GB, 1 900 of them intensities.

## Shared parameters

`rietx.Declaration` says which parameters each pattern refines on its own and which the patterns share, and `declare=` passes it to the constructor or to `refine_joint`.
Its four fields are lists of globs over the bare parameter paths, written without the `pattern.{h}.` scope.

| Field | Means |
|---|---|
| `Declaration.per_pattern` | one value per pattern, each refined on its own |
| `Declaration.shared` | one value for every pattern |
| `Declaration.held` | held on every pattern at the value the models carry, whatever a plan's stage frees |
| `Declaration.parametric` | `ParametricEquation`s that compute their targets from each pattern's coordinates ([Parametric refinement](parametric.md)) |

A parameter named by no list follows the default rule, instrument against sample: a path is per-pattern if it starts with `instrument.`, ends with `.scale` or is a phase's preferred orientation (`phases.*.preferred_orientation.*`, `phases.*.texture.*`), and shared otherwise, on the reading that there is one specimen and one crystal in several mounts.
Preferred orientation belongs to the mount, because the same powder sits differently in a flat plate and in a capillary.
`Declaration(shared=["phases.*.preferred_orientation.*", "phases.*.texture.*"])` pools it, for patterns taken on one mount, such as the banks of one time-of-flight run.
`per_pattern` is read before `shared`, so `shared=["phases.0.*"], per_pattern=["phases.0.scale"]` shares the whole phase but its scale.
`held` keeps a parameter at its starting value on every pattern.
`vary=False` on every model a parameter comes from fixes it the same way.
A path that is both held and named by `per_pattern` or `shared` raises `ValueError`, since a parameter is one kind.
Every glob is checked before the fit: a literal path the model does not have raises, and a glob that matches nothing warns.

```python
import rietx as rx

lab6 = rx.Structure(phases=[rx.Phase(
    name="LaB6", space_group="P m -3 m", cell=rx.Cell.cubic(4.15689),
    atoms=[rx.Atom(label="La", species="La", x=rx.Parameter(value=0.0),
                   y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0))],
)])
instruments = [rx.Instrument.debye_scherrer(wavelength=0.4139) for _ in range(2)]


def rows(declare=None):
    joint = rx.JointRefinement(lab6, instruments, declare=declare)
    return {row.path for row in joint.parameters()}


default = rows()
assert "phases.0.cell.a" in default
assert "pattern.0.phases.0.scale" in default and "pattern.1.phases.0.scale" in default
assert "pattern.0.instrument.zero_shift" in default

# each pattern its own cell edge, as two preparations would need
per_sample = rows(rx.Declaration(per_pattern=["phases.0.cell.a"]))
assert "phases.0.cell.a" not in per_sample
assert {"pattern.0.phases.0.cell.a", "pattern.1.phases.0.cell.a"} <= per_sample
```

A per-pattern parameter is named with a `pattern.{h}.` scope (`pattern.0.instrument.zero_shift`, `pattern.1.phases.0.scale`), and a shared one keeps its bare path.
A stage glob matches either form, so an existing single-pattern plan frees every pattern's copy unchanged, and a scoped glob frees one pattern's.
Before 1.14 the scope was `hist.{h}.`.
A path or glob that still starts with `hist.` raises naming its `pattern.` spelling, because such a glob would otherwise match nothing and free nothing.
A plan stage and `set_vary` raise `ValueError`, and `RefinementResult.parameter` raises `KeyError`.
A result saved before 1.14 opens with its paths in the `pattern.` spelling.
The joint call was `refine_multi` and `MultiHistogramRefinement`, and each old name raises naming its replacement, as an import of the old module does.
`JointRefinement.parameters()` lists every parameter under these names, before or after a fit, as `Refinement.parameters()` does for one pattern ([The parameter table](parameter-table.md)).
A shared parameter is one row and a per-pattern one is a row per pattern.
A row tied to a per-pattern source is that pattern's own and carries its scope too: with `Declaration(per_pattern=["phases.0.cell.a"])` on a cubic phase, `b` follows each pattern's `a` and lists as `pattern.1.phases.0.cell.b`.
After a fit, each row carries that fit's esd.
The verbs that edit a row are in [Steering a joint fit](#steering-a-joint-fit).

The cell is the one entry in that rule that is a judgement.
The structure is shared because it is one structure: space group, coordinates, ADPs and occupancies together.
The scale, background and peak widths are per-pattern, because they belong to the instrument.
Whether the cell is one number or several is a claim about the specimens: one number if the patterns are one material state, separate numbers if they differ.
That choice decides whether a wavelength can refine ([Wavelength refinement](#wavelength-refinement)).

## Steering a joint fit

A joint fit has the single fit's steering verbs ([Held rows](parameter-table.md#held-rows), [Ties](parameter-table.md#ties), [Editing the table](parameter-table.md#editing-the-table)), and each names a row as `JointRefinement.parameters()` prints it: a shared row bare, a per-pattern row `pattern.{h}.`-scoped.
A joint fit keeps no history, so a verb records no node; the rows of `parameters()` carry `held` and a `user` tie instead.

<!-- api-doc: no-exec — it refines the reader's own patterns -->
```python
import rietx as rx

joint = rx.JointRefinement(
    structure, instruments,
    declare=rx.Declaration(per_pattern=["phases.0.atoms.*.biso"]))
joint.hold("instrument.profile.*")                  # the calibrated setup, every pattern
joint.tie_equal("phases.0.atoms.*.biso")            # one B per pattern, every site
joint.set_values({"pattern.0.instrument.zero_shift": 0.004})
result = joint.fit(patterns, plan="mccusker_default")
result = joint.refit(patterns)                      # again from the answer, in one stage
```

| Verb | Does |
|---|---|
| `JointRefinement.hold`, `JointRefinement.unhold` | a held row stays fixed whatever a plan frees; a stage whose glob reached one lists it on `StageResult.blocked_by_hold`, and the result says so once in `HOLD_BLOCKED_PLAN`; a bare glob holds every pattern's copy, a scoped one that pattern's; an unknown literal raises, and a pattern that matches no row warns, naming `JointRefinement.parameters()`; `unhold` warns the same way, and not where rows match but none is held; holding a row that an equation or a tie onto a variable drives fixes the coefficients or variables it reads, which are the rows returned, and a shared one stops every row that reads it; a literal naming a row that follows another way, such as cubic `b`, raises and names what to hold |
| `JointRefinement.set_vary` | `True` refines a row in every fit, `False` fixes it and `None` leaves it to a named plan; a bare glob sets every pattern's copy, a scoped one that pattern's; returns the rows it changed |
| `JointRefinement.use_preset` | sets to refine every parameter a preset refines, in every pattern; a row already set keeps its setting |
| `JointRefinement.tie`, `JointRefinement.tie_equal`, `JointRefinement.untie` | `Refinement.tie`'s keywords and refusals, `expression=` included (`tie_equal` also raises on an unknown literal path, whatever else its globs match, and `untie` warns on a pattern that matches no row); a bare target is tied in every pattern, each to its own source where the source is a per-pattern row; a bare `tie_equal` glob that matches different rows in two patterns raises; a `pattern.{h}.` target is tied in that pattern alone; `untie` matches as `unhold` does, so a scoped pattern releases one copy of a tie declared bare |
| `JointRefinement.add_variable` | `vars.{name}`, one shared column (or one per pattern, where `declare=` says so) that a tie can name; a stage frees it through a glob naming it or reaching a row tied onto it, unless declared `vary=False` |
| `JointRefinement.set_values` | values by row name, refused before any write as `Refinement.set_values` refuses them; the next fit starts there |
| `JointRefinement.refit` | one stage, `"restart"`, freeing what the fit refined and starting from its answer: this object's last fit, or `result=` a saved one read back with `RefinementResult.model_validate_json` |

Three refusals are the joint fit's own.
One number across patterns is `declare=`, never a tie, so a tie whose source is in another pattern, or a bare target tied to one pattern's row, raises and says so.
A shared target cannot follow a per-pattern source, which would give it a value per pattern.
And `untie` refuses a formula tie, because a pattern's table cannot take a formula back: build the joint fit again without it.

`JointRefinement.refit` compiles its stage at the window fraction the answer was solved at, so a converged fit restarted stops after one iteration of that one stage and moves no parameter by more than 0.01 esd (measured on the two LaB6 patterns below: 0.0 esd, in process and from a result saved to JSON).
That is TOPAS's restart from stored values: a hold or a tie declared after the fit is honoured by the restart, so it is how a 100-pattern fit is rerun after one edit without starting again.
A row held since the fit is left out of the stage, so it stays put and no `HOLD_BLOCKED_PLAN` names the stage `restart`, which the caller did not write.
The restart runs under the fit's own `weights` and `two_theta_limits` unless they are passed, and at the `ftol` and restraint weight c<sub>w</sub> its closing stage ran at.
A result keeps each pattern's weight but not its limits, so `refit(result=)` raises for a pattern the result fitted on fewer channels than the pattern holds, until `two_theta_limits` is passed.
It raises too for a result of another pattern count, since a pattern the result lacks would restart with none of its rows freed.

## Two radiations

A joint fit may mix radiations.
An X-ray pattern and a constant-wavelength neutron pattern of one specimen refine one structure, the combined refinement {cite}`vondreele1997` was written for.
There is nothing extra to declare: each `Instrument` carries its own source, and every correction that depends on the radiation reads the source of the pattern it is computing.

```python
import rietx as rx

xray = rx.Instrument.debye_scherrer(wavelength=0.4132950)
neutron = rx.Instrument.constant_wavelength_neutron(1.54040, fwhm_deg=0.30)
assert (xray.source.kind, neutron.source.kind) == ("xray_cw", "neutron_cw")
assert xray.source.dispersion is not None and neutron.source.dispersion is None
```

The split between shared and per-pattern parameters has nothing radiation-specific in it.
The specimen's parameters are shared: the cell, the coordinates, the occupancies, the displacement parameters and a magnetic moment.
Each pattern keeps its own scale, preferred orientation, background, zero shift, peak width and wavelength.

What the second radiation adds is a different weighting of the same structure factor.
X-rays scatter from electrons, so the heavier atoms dominate the form factor f, while a nucleus's scattering length b follows no such order.
Corundum ranks its two sites oppositely: f(0) is 13 electrons for Al and 8 for O, while b is 3.449 fm for Al and 5.803 fm for O (Sears's table, which `b_Sears.dat` holds).
On synthetic corundum patterns with a known answer, the X-ray pattern alone determined z(Al) about 3 times better than the neutron pattern alone, and x(O) about as well.
Refined jointly, the esd of z(Al) stayed close to the X-ray pattern's own, and the esd of x(O) fell to about two thirds of it: 0.62-0.68 across the builds tested.
The neutron pattern added the oxygen and left the aluminium to the X-rays.
In the same fits the two scales, 3.5 times apart, and two zero shifts of opposite sign each came back on their own pattern's value.

| Correction | On an X-ray pattern (`xray_cw`) | On a neutron pattern (`neutron_cw`) |
|---|---|---|
| Scattering amplitude | the form factor f₀ of the species, falling with s = sin θ/λ, plus f′ + i·f″ | b of the species, one number at every s |
| Anomalous dispersion | `Source.dispersion`, on by default | none: `NeutronSource.dispersion` is always `None` |
| Polarisation, `instrument.polarization` | refinable | pinned at K = 1 and locked |
| Magnetic structure factor | never built | built for a phase that declares a moment |
| µR estimated from composition | when the geometry declares a capillary radius, from X-ray attenuation | when the geometry declares a capillary radius, from neutron cross-sections (Sears 1992) |

A magnetic moment is shared like any other structural parameter, so the X-ray pattern carries its column and adds no gradient to it.
The magnetic term is never built there: `rietx.model.forward.magnetic_wanted` decides, from `rietx.crystallography.magnetic.scattering.MAGNETIC_SOURCE_KINDS`.
The moment is measured by the neutron pattern alone, against a structure both patterns constrain.
Three shared size coefficients, `lor_size`, `gauss_size` and `magnetic_lor_size`, are a different number per pattern.
That is a matter of wavelength rather than radiation ([Size in a joint fit](derived.md#size-in-a-joint-fit), `rietx.params.multi.SIZE_LAMBDA_POWER`).

The three diagnostics that key on the radiation, `DISPERSION_NEGLECTED`, `NEUTRON_RESONANT_ABSORBER` and `SPECIES_FALLBACK_NEUTRAL`, land on the pattern whose radiation raised them, never at the top level ([Diagnostic placement](#diagnostic-placement)).
`PatternResult.radiation` records each pattern's source `kind` and each line's λ at the answer.
`JointRefinement.fitted_instruments` holds each pattern's whole refined instrument.

The real-data joint fit this package is tested against is one Nd₂Ru₂O₇ specimen measured on the APS 11-BM synchrotron and the NCNR BT-1 constant-wavelength neutron diffractometer, with the neutron wavelength refined.

## Wavelength refinement

In a single fit a wavelength and the cell trade exactly.
Bragg's law {eq}`pos-bragg` gives the pattern access to λ/(2 sin θ), so only the product of λ with the reciprocal cell is measurable.
A free λ beside a free cell is therefore refused, and a free λ beside a held cell, a certified standard's, is how a wavelength is calibrated ([Wavelength refinement](instrument.md#wavelength-refinement)).

Several patterns of one specimen share one cell, and that breaks the degeneracy with the cell free.
Holding one wavelength pins the cell's scale.
The remaining N − 1 are then over-determined by the shared cell and measurable, each against the same lattice.
Holding all of them forces every monochromator's calibration error into the shared cell, and freeing all of them puts the flat direction back.
So a free wavelength requires its pattern's cell to be shared with at least one pattern whose wavelength is held.

"Exactly one held, at most N − 1 free" is that rule when every pattern shares one cell, which is the default rule.
Un-share the cell and the single-pattern degeneracy is back, per pattern, inside a joint fit where it looks solved, so that combination is refused too.
Each refusal names its cause and states the count: "2 of 2 wavelengths are free; hold one".

Hold the wavelength of the pattern that determines the cell.
On a synchrotron-plus-neutron pair that is the synchrotron.
Its wavelength calibration is the better known, and its angular resolution makes its cell the better determined.
What the neutron data supplies is the structural content, meaning oxygen positions, site occupancies and displacement parameters, through scattering-length contrast X-rays do not have.
The neutron wavelengths then refine against a cell the X-ray pattern has pinned, which is the only way their monochromator calibrations can be measured with the cell free.

A wavelength is per-pattern under the default sharing rule, so a scoped glob frees it.
The bare path would free every pattern's copy and be refused:

<!-- api-doc: no-exec — it refines the reader's own pair of patterns -->
```python
import rietx as rx
from rietx.strategy.staged import PLAN_PRESETS, Stage

plan = PLAN_PRESETS["mccusker_structural"]()
# pattern 0 is the synchrotron and keeps its declared λ; pattern 1's neutron λ
# refines against the cell pattern 0 has pinned.  The cell and the coordinates
# refine with it, because λ trades against both.
plan.stages.append(Stage("wavelength",
                         ["pattern.1.instrument.source.lines.0.wavelength",
                          "phases.*.cell.*", "phases.*.atoms.*.dof.*"]))
result = rx.refine_joint([xray, neutron], structure, [ins_x, ins_n], plan=plan)
```

The number to read is the [`WAVELENGTH_CALIBRATION`](diagnostics-refinement.md#wavelength_calibration) diagnostic on that pattern.
It reports how far λ moved from its declared value in ppm, the unit a calibration error is quoted in, and how that compares with its own esd.
A refined λ inside its own esd measured nothing, and the diagnostic says so.

Only line 0's wavelength refines, because the ratio between lines of one source is atomic physics.
A known ratio such as a λ/2 harmonic is a `Refinement.tie` with `scale=0.5` in a single fit, and a neutron `Harmonic` follows its fundamental.
The reflection list, evaluation windows and quadrature node counts are frozen from the declared λ at each stage compile.
So a free λ moves peaks inside their frozen windows, as a free cell does.
That holds while the motion is small against the window, and a few hundred ppm is: 250 ppm of λ moves a peak at 2θ = 150° by 0.11°, against a 0.30° FWHM.

All of this is constant wavelength.
Its time-of-flight form, for a bank's DIFC, is in the next section.

## Time-of-flight banks

A time-of-flight experiment is several detector banks of one sample, and a joint fit takes them as a list: one `Instrument` per bank (`rietx.read_gsas_tof_iparm` returns one per bank), one pattern per bank.
A bank may also sit beside a constant-wavelength scan of the same specimen.
Each (pattern, instrument) pair must match: a flight-time pattern on a `neutron_tof` source, a 2θ scan on a constant-wavelength one.
A crossed pair is refused, naming its pattern.

### What a bank shares

The default `SharingMap` keeps each bank's scale, background, calibration (DIFC, DIFA, TZERO, DIFB) and instrument profile (`instrument.source.profile_tof.*`) per bank, and shares the structure, the extinction and the sample widths.
One extinction column serves every bank: a bank's Sabine $x$ takes the neutron prefactor with no polarisation factor, so the extinction coefficient, D² in µm², is the same block size at every bank angle, and only the angular mixing of $E_B$ and $E_L$ differs between banks, as the physics says.
A bank holds a crystallite size as K/L in Å⁻¹, and a scan holds (180/π)·K·λ/L in degrees, so a shared size column carries the factor (180/π)·λ between them (its square for `gauss_size`).
With a bank in the list, the shared column is K/L in Å⁻¹ whatever the list order: state the start in `1/A`, and read `phases.0.lor_size` as K/L.
A list of scans alone keeps the first pattern's unit.
Absorption is computed from the composition and each bank's own angle and held, never refined: on HRPD banks 1 and 2, sin θ differs only 1.4× and the displacement parameters cannot be separated from it.

### Weights

Each point is weighted by 1/σ² from the file's propagated σ, and the banks' χ² are summed with unit weights, the default in GSAS-II and FullProf (`docs/practice.md`, "Several time-of-flight banks in one fit", gives each program's documented default).
So σ is what balances one bank against another, and a bank with no esd column is refused in a joint fit unless `weights=` states the balance.
`weights=` is recorded in provenance, and no automatic balancing by points or peaks is done: a bank's weight is not its number of points.

### Bank calibration

TOF = DIFC·d + …, so DIFC and the cell's scale trade exactly, as λ and the cell do.
With a shared cell free, at most N − 1 of the banks' DIFC values may be free, and the refusal counts them (`2 of 2 bank DIFCs are free beside a free cell; hold one`).
Hold the highest-angle bank's DIFC: a sample-position error moves the bank nearest 180° least (McCusker et al. 1999, p. 45).
Hold that bank's `profile_tof.alpha1` too while the other banks' DIFC values are free: α = α₀ + α₁/d moves each peak by about −d/α₁, in proportion to d as DIFC does, so a free α₁ on the held bank unpins the cell's scale again, and `FLAT_DIRECTION` names the cell against that α₁ (ρ = −1).
A scan with its λ held pins the scale too.
So does a phase whose cell is held, a certified standard, in every bank it is seen in: a standard and a sample fitted together may free each such bank's DIFC beside the sample's free cell.
A free DIFC is refused when no held DIFC, held cell or scan shares a phase with its bank, and the refusal names that DIFC.
Calibrations are held from a standard by default; free a bank's DIFC (or TZERO) with a scoped path such as `pattern.1.instrument.source.difc` when the banks disagree.

### What the result says about its banks

The pooled statistics cannot say which bank determined which number, so these codes do (the reference is [the time-of-flight diagnostics](diagnostics-tof.md)):

- `BANK_WEIGHT_SHARES` gives each bank's share of points, χ², Bragg weight and Fisher information per kind of shared parameter.
  On HRPD Si the 168.6° bank carried 83 % of the cell's information and 28 % of the Bragg weight.
- No code compares the cell or the d-scale between banks in this release.
  With every DIFC held the shared cell absorbs a calibration offset on one bank, so that offset is not flagged.
- `BANK_MISFIT_ABOVE_OTHERS` names a bank whose reduced χ² is more than twice the other banks' median, and prints its shares of the banks' excess χ² and of the Bragg weight.
  It ranks the time-of-flight banks only: a constant-wavelength or X-ray scan in the same list is left out.
  A sharper or better-counted bank legitimately shows a larger reduced χ² (Toby 2006, p. 69), so read it as where to look, not as a verdict.
- `BANK_SIGMA_SUSPECT` and `BANK_REFERENCE_NOT_HIGHEST_ANGLE` check the σ column and the choice of reference bank.
- `fit(leave_one_out=True)` refits without each bank in turn and reports `BANK_LEAVE_ONE_OUT`, how far each shared parameter moves in units of its joint esd.

### One bank on its own

One bank on its own is an ordinary single fit.
It gives the cell to that bank's calibration, the coordinates of a structure whose reflections it resolves, and peak positions.
It cannot tell a calibration or sample-position error from the cell, and it says nothing beyond its own d range.
Two banks hold more information about the displacement parameters than one, and neither separates them from absorption, so hold absorption.
The esd a fit reports also scales with its own reduced χ², so a joint esd need not come out smaller when one bank fits worse.
On HRPD the 90° bank, not the 168.6° one, carries most of the intensity weight.

## Profile scan

A joint fit often has one parameter that is weakly determined for a physical reason: an antisite fraction between two elements whose scattering lengths barely differ, a site occupancy, a small strain.
Freeing it with everything else has two failure modes.
The solver can land in a local minimum, and its esd comes from a linearised curvature the data does not have.

A profile scan holds the parameter on a grid, refines everything else at each point, and reads the value off the minimum of χ² and the interval off its width.
It measures the curvature from which `rietx.optimize.statistics.normal_covariance` builds an esd, and `ParameterTable.unmeasured_rows` names what a direction the data does not move reached.
There is no scan verb.
On a single `Refinement` the scan composes verbs that exist:

| Step | Verb |
|---|---|
| fork a fresh line of work per grid point | `Refinement.branch`, `Refinement.checkout` |
| pin the scanned parameter at the grid value | `Refinement.set_values`, then `Refinement.set_vary(path, False)` so no stage frees it |
| refine the rest | `Refinement.fit` or `Refinement.run_stage` |
| read the curve | `RefinementResult.statistics` for χ² and Rwp; `RefinementResult.phase_agreement` for that phase's R<sub>Bragg</sub> |

`set_values` and `set_vary` commit history nodes, so the whole scan is recoverable.
Branching per grid point keeps one point from seeding the next.

`JointRefinement` keeps no history, so a joint scan records no nodes.
Keep the answer instead, and restart every grid point from it.
This scan is the oxygen displacement parameter of the X-ray and neutron pair in [the joint guide](../guides/joint.md), over ±2 esd:

```{literalinclude} ../../../examples/guides/joint.py
:language: python
:start-after: "# guide: scan start"
:end-before: "# guide: scan end"
```

<!-- output of examples/guides/joint.py -->
```text
B(O) = 0.2981 Å²  rise / σ rise = 3.86
B(O) = 0.3155 Å²  rise / σ rise = 1.00
B(O) = 0.3330 Å²  rise / σ rise = 0.00
B(O) = 0.3504 Å²  rise / σ rise = 0.97
B(O) = 0.3678 Å²  rise / σ rise = 3.99
```

`JointRefinement.set_vary` with `False` keeps the row fixed in every later fit.
`JointRefinement.refit` with `result=best` puts every other row back to the answer, so one grid point never seeds the next, and it leaves alone a row you have both set and fixed.
Take `best` from a `refit`, as here, so that the answer and the grid points are solved on the same peak windows.
The last stage of this fit moved the neutron peaks by 300 ppm of λ inside windows placed before the move, and the `refit` that placed them again moved one peak-width parameter by 0.28 esd.
Pass `two_theta_limits` to each `refit` if the fit had them, because a result does not keep its limits.
Scan a path under the name `JointRefinement.parameters()` prints.
A shared path moves in every pattern, and scanning a `pattern.{h}.` path pins it in one pattern only, a different experiment.

The minimum gives the value, on a single fit's scan or a joint one.
The 1σ range is where χ² has risen above that minimum by the fit's reduced χ² times `Statistics.esd_inflation` squared, the scaling the reported esds and `Refinement.profile_interval` carry.
Read that rise on the whole χ², because `Statistics.chi2` is the reduced one: multiply it by `n_points - n_free_parameters`.
That pooled χ² counts every pattern at weight 1, so it is what the fit minimised only where `weights` was left out.
In the scan above, χ² is close to a parabola, so the rise is close to 1 at one esd and 4 at two, and the esd describes the data well.
A curve that rises faster on one side has no symmetric esd, and the range read off the curve is the one to quote.
A scan measures only the surface it searched.
A coarse grid can step over a narrow minimum, and the interval is only as good as the grid spacing, so refine the grid near the minimum before quoting a number.

## Joint result

`RefinementResult.patterns` is a list of `PatternResult`, one per pattern.
An empty list means an ordinary single-pattern fit.

| Field | Holds |
|---|---|
| `PatternResult.label` | that pattern's name |
| `PatternResult.weight` | the relative weight applied to its residual block |
| `PatternResult.statistics` | its own agreement indices |
| `PatternResult.two_theta`, `PatternResult.y_obs`, `PatternResult.y_calc`, `PatternResult.y_background` | its curves |
| `PatternResult.sigma` | its per-point σ |
| `PatternResult.ticks` | its reflection positions, by phase |
| `PatternResult.tick_hkl` | which reflection each of those is, paired by index |
| `PatternResult.radiation` | its source kind and line wavelengths, which its figure names |
| `PatternResult.qpa` | its phase quantities |
| `PatternResult.restraints` | its copy of the structure against every soft restraint ([Soft restraints](#soft-restraints)) |
| `PatternResult.phase_agreement` | its R<sub>Bragg</sub> and R<sub>F</sub>, per phase |
| `PatternResult.diagnostics` | what that pattern reported |

A pooled Rwp is never quoted alone.
A single pooled number can hide a badly fitting pattern, so each pattern reports its own.
On two synthetic LaB6 patterns of one crystal, at λ = 0.41390 Å (4200 points) and λ = 0.71070 Å (8000 points), the pooled Rwp was 0.0514 while the two patterns were at 0.0411 and 0.0613.
The pooled figure describes neither.

`PatternResult.weight` is 1.0 at unit weight, where each point's own esd governs.
`Provenance.notes` records the weighting under `pattern_weights`, as `unit (each point's esd governs)` or as each pattern's weight, so a non-unit weighting is never silent.
`RefinementResult.data_support` is `None` for a joint fit ([Diagnostic placement](#diagnostic-placement)).
`RefinementResult.geometry` is `None` for a joint fit, which builds no bonding table ([Rigid bodies](#rigid-bodies)).

`RefinementResult.for_pattern` returns a single-pattern view of one pattern.
Its curves, statistics, ticks, radiation, phase quantities and diagnostics move to the top level and `patterns` is cleared, so `result.for_pattern(0).plot()` and a report built from it work per pattern.
The view's `parameters` keep the shared rows and that pattern's own rows.
Its own rows lose their `pattern.<h>.` prefix, so they are spelled as a single fit spells them.
Every other pattern's rows are dropped.
`RefinementResult.instrument_at_defaults` follows the same rule: the joint result lists every pattern's held package defaults, a pattern's own under its `pattern.<h>.` path, and the view keeps its own and the shared ones.
The view carries that pattern's `tick_hkl` and `phase_agreement`, and the joint result's own `tick_hkl` mirrors pattern 0's beside its `ticks`.
The view's `diagnostics` are that pattern's own, followed by the top-level findings a reader of that pattern needs, each once.
These are a finding whose `where` names one of its `pattern.<h>.` rows, a `STAGE_FREED_NOTHING` whose `value` is its index, and the fit-wide `SCALE_B_INSEPARABLE`, `PARAMETRIC_OUT_OF_RANGE`, `PARAMETRIC_FORM_REJECTED`, `STAGE_PATH_UNKNOWN` and `VARIABLE_NOT_FREED`.
`RefinementResult.statistics` carries the joint solve's `Statistics.max_shift_over_esd`, one shift per column of the joint parameter vector against its esd, and every view carries the same figure.
On the two LaB6 patterns a converged fit reads between 5 × 10⁻⁷ and 2.2 × 10⁻³ across both solvers, and a stage starved to one iteration reads 4.0 under LM and 17.9 under TRF.

### Soft restraints

A structure's soft restraints ([Restrain the geometry](../guides/restrain.md)) hold in a joint fit too.
Each pattern compiles the one structure, so each carries every restraint's row.
The joint residual holds a restraint on the shared structure once, since counted once per pattern it would weigh N times against the data.
A restraint row on the shared structure carries no pattern weight, being a prior on the structure and no pattern's measurement.
It stays in the covariance and out of χ², Rwp and the Bérar-Lelann factor, as in a single fit.
`Stage.restraint_weight_scale` scales it stage by stage, as in a single fit.

A restraint that reads a per-pattern parameter restrains a different quantity in each pattern, so each pattern holds its own row.
That row is a prior on the pattern's own parameter and pulls against data scaled by the pattern's weight, so it carries `√w_h` like the background penalty: each pattern minimises `w_h·(S_y + S_G)`, whose minimum is the single fit's.
A `ValueRestraint` on `instrument.zero_shift` restrains every pattern's zero shift.
A bond under a per-pattern or parametric cell restrains the bond as each pattern's cell gives it.
A `ValueRestraint` path with a `pattern.<h>.` prefix is refused, because a restraint on one pattern alone is not built.

`PatternResult.restraints` reports each pattern's copy of the structure against every restraint, and `RefinementResult.restraints` mirrors pattern 0's.
A restraint the pattern holds of its own is read at that pattern's values, and a shared one at pattern 0's, the row the fit held.
The two readings differ for a shared size coefficient, which each pattern carries at its own wavelength ([Size in a joint fit](derived.md#size-in-a-joint-fit)), so the shared row's deviation is the one measured in pattern 0's units, where its target is.
Each pattern's report lists the shared restraints too, so its `RestraintReport.restraint_chi2` counts them, and a sum over patterns counts a shared restraint once per pattern.
`RESTRAINT_TENSION` follows the placement rule below.
A restraint on the shared structure raises it once at the top level, and a per-pattern one on its pattern's list.
`RESTRAINT_ON_FIXED_BODY_GEOMETRY` is about the declared restraints, which every pattern compiles alike, so it is raised once at the top level.

### Diagnostic placement

A joint fit reports each diagnostic in one of two places, and the place follows from what the diagnostic is about.
A finding about one pattern goes on that pattern's `PatternResult.diagnostics`, once per pattern: its radiation, its instrument, its counts, or how well the model fits it.
A finding about the shared structure, the joint solve or the plan goes once on `RefinementResult.diagnostics`.
So a mixed X-ray and neutron fit whose X-ray source declines anomalous dispersion raises `DISPERSION_NEGLECTED` on the X-ray pattern only.
The same holds for `SPECIES_FALLBACK_NEUTRAL`, and `NEUTRON_RESONANT_ABSORBER` goes on the neutron pattern only.
`STAGE_MAX_ITER` and `SPACE_GROUP_SETTING_ASSUMED` appear at the top level, once each.

A structural path can belong to one pattern (preferred orientation by default, `Declaration(per_pattern=...)`, or a parametric target).
So the structure's guards, `ADP_NOT_POSITIVE_DEFINITE`, `BISO_NEGATIVE`, `BISO_UNUSUALLY_LARGE`, `OCCUPANCY_ABOVE_ONE` and `TEXTURE_NOT_POSITIVE`, read every pattern's values.
`RIGID_BODY_UNSUPPORTED`, a free body DOF whose column measured nothing, reads every pattern's table the same way.
A shared path is named once, bare, and a per-pattern one by its `pattern.<h>.` path in each pattern that holds the value.
`CELL_RUNAWAY` names a cell that a free `vars.` coefficient drives out of its window, with the coefficient, as a single fit does.
`PHASE_HELD_IN_PATTERNS` (info) names a phase whose per-pattern structure or scale the last stage held in the patterns that cannot see it, with their count.
A scale held in one pattern is named here and nowhere else while another pattern sees the phase, because `PHASE_UNCONSTRAINED` is a joint statement that stays silent then.
A pattern that sees no phase also holds its own zero shift and profile widths, which reach it only through phase peaks, and one more `PHASE_HELD_IN_PATTERNS` finding names those rows and patterns.
`PHASE_UNCONSTRAINED` names a phase that no pattern sees, and `PHASE_HELD_IN_PATTERNS` is not raised for a phase held in every pattern.

`BACKGROUND_ABSORPTION` is the one finding on both lists.
It is raised on its pattern's list and repeated once on `RefinementResult.diagnostics`, where it keeps its `pattern.<h>.` path.
Each copy is the same finding about one pattern, so count it once.

The rule is written as data.
`rietx.joint.DIAGNOSTIC_SCOPES` places the output of each function that writes diagnostics, and `rietx.joint.GUARD_SCOPES` each field of a `GuardReport`, each row with its reason.
Rows marked absent are diagnostics a joint fit does not compute, each with its reason.
Among them are `LEBAIL_ALTERNATION_STOPPED` (Le Bail is refused) and `WARM_REFIT_REJECTED` (a joint fit has no one-stage collapse to fall back from).
`DATA_SUPPORT_LOW` is withheld on purpose.
Its ratio of observations to parameters has no agreed definition across patterns, and one pattern's reflections counted against the shared columns would warn about a fit the other patterns support.
Its two sibling checks, `PATTERN_UNDERSAMPLED` and `PATTERN_DEAD_CHANNELS`, are about one measurement, so each pattern gets them.

## Rigid bodies

A rigid body refines in a joint fit as it does in a single fit ([Rigid bodies](../theory/parameterisation.md#rigid-bodies)).
Its origin, rotation and torsions are shared by default, so every pattern's table holds the same body.
`hold` and `tie_equal` take a body's DOFs, and `RIGID_BODY_PARTIAL_TURN` refuses a turn freed in some of its directions only.
`RIGID_BODY_SHARED_TURN` refuses a turn shared across bodies in a form a commit cannot carry.
Two body verbs of a single fit are absent.
`check_rigid_bodies` refits each body against a released arm held near its template by bond and angle restraints ([Rigid bodies against the data](comparison.md#rigid-bodies-against-the-data)), and that refit is not built on the joint solve, though soft restraints do reach a joint fit.
`geometry` would carry the joint covariance through one pattern's table, which is not built, and a joint result has no bonding table.
Each raises `NotImplementedError` before any work.
For either, fit one pattern with `rx.Refinement(joint.fitted_structures[h], joint.fitted_instruments[h])` and call the verb there.

## Events and cancellation

`JointRefinement.fit` takes `events=`, `cancel=`, `telemetry=`, `label=` and `progress=`, and each means what it means on `Refinement.fit` ([Events](refinement.md#events), [Progress lines](result.md#progress-lines)).
The fit records itself into one run directory however many patterns it holds.

<!-- api-doc: no-exec — it refines the reader's own patterns -->
```python
joint = rx.JointRefinement(structure, [instrument_a, instrument_b])
result = joint.fit([pattern_a, pattern_b], plan="mccusker_default", events="joint.jsonl")
```

The joint solve is one solve, so each event kind is emitted once per fit, stage or evaluation.
On the two LaB6 patterns the log held one `fit_start`, five `stage_start`, 40 `eval`, five `stage_end` and one `fit_end`.
An `eval` measures the stacked residual.
Its `values` line up with the `free_paths` of the latest `stage_start`, where a row that belongs to one pattern is spelled `pattern.<h>.` and a shared row is bare.

A fact about one pattern rides in a `patterns` list on `fit_start`, `stage_start`, `stage_end` and `fit_end`, one row per pattern, each stamped with its `pattern_index`.
Every one of those events also carries `n_patterns`.
A `fit_start` row holds `n_points` and `n_fitted`, and a `stage_start` row holds `n_points`.
A `stage_end` row holds that pattern's Rwp at the end of the stage, beside the pooled `rwp`: on the last stage of that fit, 0.0411 and 0.0613 against 0.0514, the numbers the result reports.
A `stage_start` row holds `unreached`, the globs that matched rows of another pattern and none of this one.

A cancelled stage is abandoned.
The parameter table and every pattern's models go back to where the stage found them, and the stage still ends on a `stage_end` with `status="cancelled"`.
`RefinementCancelled.completed_stages` names the stages that finished, and its `node_id` is `None`, because a joint fit keeps no history ([Cancellation](refinement.md#cancellation)).

A joint run writes no `snapshot.json`, so `rietx watch` lists it and follows its status with no picture.
The live view draws one pattern, and a joint fit has several.

`JointRefinement.fit` takes no `stage_reports=`.
A report at each stage would be one report per pattern per stage.
A report's cost grows with the reflection count on a large cell (WP-2347), so a rung per pattern multiplies it by the pattern count; WP-1335 owns that cost.
Nothing is built until someone asks for a joint fit's stage trajectory (settled 2026-11-23).
Until that changes, a joint fit's stage trajectory is its event log, with each pattern's Rwp on every `stage_end`.

## Report per pattern

`JointRefinement.report` builds the `FitReport` for one pattern of the last fit, at Layers 0 to 2 ([The fit report](report.md)).
Its other keywords go to `build_report`.
It raises `RuntimeError` before a fit, and `IndexError` for a pattern that does not exist.

<!-- api-doc: no-exec — it reads a joint fit of the reader's patterns -->
```python
report = joint.report(1, plan="mccusker_default")
```

Each report reads that pattern's curves and statistics through `RefinementResult.for_pattern`, and that pattern's compiled model for Layers 1 and 2.
The background section reads that pattern's own absorption screen, which the joint result keeps in `Identifiability.background_absorption` under `pattern.<h>.` keys.
A declared peak is one instrument's, so its screen runs on that pattern's rows too, and `Identifiability.extra_peak_absorption` keeps it under the same keys.
The worst correlations (`Identifiability.top_correlations`) and the softest modes (`Identifiability.soft_modes`) are measured once, on the joint matrix that was solved, and named by the joint paths.
A soft mode can then join a shared parameter to each pattern's own: on the two-wavelength LaB6 pair in `tests/test_joint_report.py` the softest mode joins the shared cell with both patterns' zero shifts.
A pattern's view keeps each pair and mode that touches one of its own rows or a shared one, whole, with its own rows bare (no `pattern.<h>.` prefix), as in its `parameters`, and another pattern's rows still scoped. A pair or mode made only of other patterns' own rows is left out, so pattern 1's report does not quote a trade-off in pattern 0's instrument.
The joint path runs no screen for exchangeable parameters, so that table is empty.

The specimen has one crystallite size, so every pattern's report carries the joint result's microstructure block, read off the shared column at pattern 0's wavelength.
On a two-wavelength pair in `tests/test_joint_report.py` both reports quote 408.82(4.86) Å, and the two patterns refined alone give 408.71(8.05) Å and 409.20(6.43) Å.
The separability caveat beside the size is each report's own, from that pattern's 2θ range.

A joint result's curves come from a compile at its answer, as a single fit's do.
The last stage solved on windows sized at the values it started from.
If it broadened the peaks, their tails stop at those windows, and a report read off that compile counts the cut as unmatched peaks.
On that size pair with the closing stage switched off, that compile gives 38 and 28 unmatched peaks, and the compile at the answer gives none.
The two compiles' χ² are compared pattern by pattern. When any pattern's differ by more than 1 %, the result carries one [`FROZEN_COMPILE_STALE`](diagnostics-refinement.md#frozen_compile_stale) naming the pattern that moved most.

## Precision of a joint fit

On the two LaB6 patterns, the shared cell came back identical in both entries of `JointRefinement.fitted_structures`: a = 4.156597 Å, against the 4.15660 Å the patterns were built from, 0.6 ppm out.
The per-pattern zero shifts separated, at 0.005997° and −0.010008° against the 0.006° and −0.010° that went in.
The cell's esd was 2.43 × 10⁻⁶ Å, against 4.70 × 10⁻⁶ Å and 2.83 × 10⁻⁶ Å from the two patterns refined alone: 1.94 and 1.17 times smaller than either.

Those numbers come from synthetic patterns with known answers.
Real data has no truth to check against, so watch the per-pattern Rwp spread instead.
