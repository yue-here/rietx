# Patterns and structures

This page gives the fields of `PatternData`, which holds a measured pattern, of `Structure` and the phases, cells and atoms inside it, and of `Parameter`, which holds every number a fit can refine.

[The instrument](instrument.md) gives the third object a refinement needs.
The [parameter map](parameters.md) gives the name a plan uses for each refinable number, with its unit and typical range.

Every object on this page refuses a field it does not know, so a misspelled keyword raises when the object is built.
Bounds are checked when the object is built, too, and not when the fit starts.

## Parameter

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Parameter.value` | `float` | required | the current value, in `Parameter.unit` |
| `Parameter.vary` | `bool` or `None` | `None` | the refine setting: `True` refined in every fit, `False` fixed, `None` left to the plan |
| `Parameter.min` | `float` | `-inf` | inclusive lower bound |
| `Parameter.max` | `float` | `inf` | inclusive upper bound |
| `Parameter.unit` | `str` or `None` | `None` | a label; nothing converts by it |
| `Parameter.stderr` | `float` or `None` | `None` | the esd, written by the fit |

`value` must lie within the bounds, and `min` must not exceed `max`.
An infinite bound survives a JSON round trip as `"Infinity"`, so an unbounded parameter can be saved.

```python
from rietx import Parameter

a = Parameter(value=4.15689, min=4.0, max=4.3, vary=True, unit="A")
width = Parameter.positive(1e-3, vary=True, unit="deg^2")
assert width.min == 0.0   # positive() set the lower bound to 0.0
```

`Parameter.positive` builds a quantity with no meaning below zero, such as a peak width, a scale or an absorption coefficient.
It sets `min=0.0`.

Each field that holds a `Parameter` declares its own range and unit.
A `Parameter` you pass to that field inherits the `min`, `max` and `unit` you left out, and a bound you state yourself wins.
So `occ=Parameter(value=1.0, vary=True)` on an `Atom` keeps the occupancy's floor of 0 and no upper bound.

Each parameter refines in its own unit, and the fit holds `min` and `max` as a box.
A value the data push past a bound ends exactly on it.

:::{warning}
A `min=0.0` parameter can end at exactly `0.0`.
That is harmless where zero is the off state, as for a width or an extinction coefficient.
Where the physics divides by the value, the parameter carries a floor above zero instead.
`PreferredOrientation.r` stops at `MARCH_R_MIN` (1e-6), a hump's width at `HUMP_FWHM_MIN` (0.1°), and `ProfileTCHZ.w` at 1e-8 deg².
:::

`stderr` is the only field a fit writes back.
It is `None` on a parameter that was never free, and on a free one whose esd could not be estimated.
[About correlations and esds](../concepts/correlations.md) says when an esd is absent.

## Pattern

`PatternData` is the measurement: an abscissa, the intensity at each point, and what is known about its uncertainty.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `PatternData.two_theta` | `list[float]` or `None` | `None` | 2θ in degrees, strictly increasing |
| `PatternData.tof` | `list[float]` or `None` | `None` | neutron flight time in µs, strictly increasing |
| `PatternData.intensity` | `list[float]` | required | measured intensity, one value per point |
| `PatternData.intensity_basis` | `"counts"`, `"density"` or `None` | `None` | whether a channel holds counts or counts per µs; `None` means the file did not say, states a unit that settles neither basis (`Counts per microAmp.hour`) or contradicts itself, and a fit of a bank refuses it. Read on a flight-time axis only |
| `PatternData.sigma` | `list[float]` or `None` | `None` | per-point esd from the file; `None` selects the Poisson fallback |
| `PatternData.excluded_regions` | `list[tuple[float, float]]` | `[]` | intervals left out of the fit, on whichever axis is set |
| `PatternData.metadata` | `dict[str, str]` | `{}` | what the reader found in the file header |
| `PatternData.diagnostics` | `list[Diagnostic]` | `[]` | what the reader repaired or noticed in the file; every fit on the pattern repeats those that still bear on it in its own `diagnostics` |

Exactly one of `two_theta` and `tof` is set, and a pattern that sets both or neither is refused.
A pattern needs at least two points, and `sigma` needs one value per point.
An excluded region whose ends are reversed or equal is refused.

`PatternData.axis` says which abscissa a pattern carries, `"two_theta"` or `"tof"`.
It is read from the field the reader filled in and never from the values.
A flight-time range of 1000-10000 µs passes every check that a 10-100° scan passes.
`PatternData.axis_unit` names the unit, for a message or an axis label.

The abscissa must increase strictly, and nothing sorts it for you.
A reader reverses a file stored high to low, and reports that it did.
A 2θ column that is not monotonic is refused, because sorting it, concatenating it and splitting it are three different measurements.

### Arrays

Six methods return numpy arrays.

| Method | Returns |
|---|---|
| `PatternData.x` | whichever abscissa is set, for code that windows, masks or counts channels |
| `PatternData.tt` | 2θ in degrees; raises on a time-of-flight pattern |
| `PatternData.tof_us` | flight time in µs; raises on a 2θ pattern |
| `PatternData.y` | the intensity |
| `PatternData.sig` | the σ that every weighted quantity divides by |
| `PatternData.in_range_mask` | `True` at each point the excluded regions leave in the fit |

```python
from rietx import PatternData

data = PatternData(two_theta=[10.0, 10.02, 10.04], intensity=[120.0, 480.0, 0.0])
print(data.sig().round(4))
print(data)
```

```text
[10.9545 21.9089  1.    ]
PatternData of 3 points, 10–10.04° 2θ, median step 0.02°
  intensity:        [120, 480, 0]
  sigma:            None
  excluded_regions: none
  metadata:         none
```

`sig()` returns the file's `sigma` where the file had one, and √max(y, 1) where it did not.
The objective {eq}`est-obj`, every difference curve and both GUI windows divide by it.
The Poisson fallback is right for raw counts, and wrong by √t for intensities already divided by a counting time t.
A reader that cannot establish the intensity scale withholds σ and says so with [`PATTERN_INTENSITY_SCALED`](diagnostics-files.md#pattern_intensity_scaled).

An esd of zero or below in the file is raised to a floor, since a zero esd puts infinite weight on one channel.
The floor is a thousandth of the column's median positive esd.
It scales with the intensity's unit, so one pattern is weighted the same in counts as normalised to 1.

`PatternData.crop` returns a new pattern over an interval of the axis as measured, in degrees or in µs, and keeps the axis kind.
A cropped pattern has fewer points.
An excluded region leaves its points in the pattern and out of the residual, so a statistic's point count still describes the file.
A project keeps its excluded regions in its own document rather than in the pattern ([About the project](../concepts/project.md)).

Never subtract an estimated background from `intensity`.
Subtracting changes the counting statistics that `sigma` describes and leaves `sigma` as it was.
Hold the curve with `BackgroundFixedPlusChebyshev`, or refine it under the smoothness penalty of `BackgroundPSpline` ([Background models](background.md)).

### Plotting a pattern

`PatternData.plot` draws the pattern as read, before any model exists.
It forwards to `rietx.viz.plots.plot_pattern`, the data panel of `RefinementResult.plot` with nothing modelled in it.
It takes the same `two_theta_limits=`, `x_axis=`, `wavelength=`, `y_scale=`, `style=`, `figsize=`, `font_size=`, `dpi=` and `title=` keywords, so a peak reaches the same height in both figures.
`path=` writes the figure to a file.
An excluded region is shaded over channels that are still drawn.
σ is not drawn, even when the file carried it.

```python
from rietx import PatternData

data = PatternData(two_theta=[10.0, 10.02, 10.04, 10.06],
                   intensity=[120.0, 480.0, 200.0, 90.0],
                   excluded_regions=[(10.03, 10.05)])
fig = data.plot(title="as read")
assert fig.get_axes()[0].get_title() == "as read"
```

```{image} ../figures/nac-pattern-light.png
:class: only-light
:alt: The 11-BM NAC pattern as read: observed intensity as markers against 2θ, with the wavelength on the axis and no model
```

```{image} ../figures/nac-pattern-dark.png
:class: only-dark
:alt: The 11-BM NAC pattern as read: observed intensity as markers against 2θ, with the wavelength on the axis and no model
```

This is the 11-BM NAC pattern drawn with `data.plot(wavelength=0.4139090)`.
A `PatternData` carries no wavelength of its own.
The 2θ axis label names the radiation when something states it.
With `model=`, the instrument's source states it.
Without a model, the anode and wavelength the file recorded in `metadata` do.
The label then reads `2θ (degrees), Cu Kα, λ = 1.54059 Å`.
An anode is named only where the source or the file states one, so a neutron or synchrotron source shows λ alone.
With neither, the label stays `2θ (degrees)`.
`wavelength=` replaces both.
A Q or d axis always needs `wavelength=`.

`model=` takes a `Refinement` and draws one row of reflection ticks per phase under the data.
The ticks sit at the model's current positions, one set per emission line, and no fit runs.
They show whether a starting cell is close and the wavelength right.
A cell 1 % too large puts every fluorapatite tick visibly to the left of its peak.
`model=` also draws the background at its starting values, dashed, over the channels a fit would use.
Between the peaks it should run through the observed counts.
A background that is zero everywhere, as the default instrument's is, is not drawn.
The rows sit below the data, so `model=` needs the linear intensity axis and refuses any other `y_scale`.

```python
import rietx as rx
from rietx.examples import examples_dir

folder = examples_dir()
data = rx.read_pattern(folder / "FAP.XRA")
ref = rx.Refinement(rx.Structure.from_cif(folder / "fluorapatite.cif"),
                    rx.Instrument.bragg_brentano(radiation="CuKa"))
fig = data.plot(model=ref, two_theta_limits=(25, 40))
```

### Time-of-flight patterns

A time-of-flight pattern comes from a spallation neutron source such as ISIS, SNS or LANSCE.
The whole moderator spectrum reaches the specimen, and the reflections arrive in order of d-spacing.
`Refinement.fit` refines one bank, in Rietveld or Pawley mode, against a `neutron_tof` instrument carrying the bank's calibration ([Time-of-flight bank](instrument.md#time-of-flight-bank)).
Positions come from TOF = DIFC·d + DIFA·d² + TZERO + DIFB/d, the profile is a back-to-back exponential pair whose widths are polynomials in d, and the Lorentz factor is d⁴·sin θ ([Time-of-flight: the back-to-back exponentials](../theory/profiles.md#time-of-flight-the-back-to-back-exponentials)).
The result carries `RefinementResult.tof` in place of `RefinementResult.two_theta`, and `RefinementResult.axis` says which ([The result](result.md)).

The rest of the package is still angle-shaped, and says so.
`refine_sequential`, `index_pattern`, `pick_peaks`, `determine_extinction_symbol`, `auto_background`, `diagnose`, `PatternData.plot` and the project container raise on a flight-time axis or a `neutron_tof` instrument.
The message names the axis, its unit and the entry point.
Le Bail extraction, soft restraints, a magnetic moment and a propagation vector are refused on a bank by name.
So are March-Dollase preferred orientation and Stephens anisotropic strain, rather than dropped: both are written in degrees 2θ, and on a bank every reflection shares one angle, so each has a different form there and not a different value.
A spherical-harmonics texture is refused because only the constant-wavelength model computes it.
Specimen absorption and Sabine extinction are not refused.
They are applied per reflection at its own wavelength, λ = 2·d·sin θ of the bank.

What one channel holds is a declaration too.
`PatternData.intensity_basis` says whether the stored intensity is the number of neutrons the channel counted, or that number already divided by the channel's own width in µs.
On a bank the width rises with the flight time, so the two answers differ by a slope that a displacement parameter pays for, not the phase scale.
The readers set the field where the file says so and leave it `None` where nothing does ([What a channel holds](pattern-files.md#what-a-channel-holds)).
A bank at `None` is not refined: the fit raises a `ValueError` that names the field, its two values and what tells them apart, because a wrong guess returns a plausible but biased Biso.
The constant-wavelength arm ignores the field: a 2θ step is constant, or nearly so, and folds into the scale.

### Pawley on a bank

`Refinement.fit(data, mode="pawley")` gives every reflection of one bank a free intensity, refined with the cell, the calibration, the peak shape and the background.
Pass a plan that names the bank's parameters, because the presets' zero and profile stages name 2θ ones:

```python
import rietx as rx

shape = "instrument.source.profile_tof."
plan = rx.RefinementPlan(stages=[
    rx.Stage("background", ["instrument.background.c*"]),
    rx.Stage("cell", ["phases.*.cell.*"]),
    rx.Stage("shape", [shape + "sig1", shape + "beta0", "phases.*.lor_strain"]),
])  # pass it as fit(..., plan=plan)
```

An intensity is the area of the peak before the incident spectrum and the channel width multiply it, so it compares with a Rietveld fit's scale·m·|F|²·d⁴·sin θ, absorption and extinction included.
The intensities, their esds and the merged groups are in `RefinementState.reflections`.

A reflection centred outside the fitted flight times is fitted on the tail that reaches the data, so its esd does not cover an error in the peak shape.
It is listed with its value and esd, and [`PAWLEY_OFF_DATA_UNDETERMINED`](diagnostics-refinement.md#pawley_off_data_undetermined) names it.
With no tail on the data the value is no measurement and has no esd.

Where the lines leave no gap between them, usually at short d, nothing separates the background from the intensities: draw `RefinementResult.y_background` and raise the lower limit if it dives below the data.
A minor phase whose cell is close to another's can settle on a false cell, so start from a Rietveld answer and hold it with `Refinement.hold`.

Pawley holds the incident spectrum's coefficients, since each intensity takes up the spectrum at its own peak.
A Pawley phase beside Rietveld phases and `Refinement.extracted_phase` are refused on a bank.
`Refinement.suggest` in Pawley mode needs a stage already run on a bank.

### The Lorentzian window on a bank

On a time-of-flight bank whose profile has a Lorentzian part, a plan loosens one component of the peak windows in every declared stage but the last.
Each peak on a bank is evaluated inside a window fixed for the stage, sized so that each side leaves out at most 1e-4 of the peak's area (`rietx.model.forward_tof.TOF_WINDOW_AREA_TOL`).
The Lorentzian tail is the expensive part of that rule: its length is close to η/(π·tol) FWHM, which on a bank with γ ≠ 0 can be most of the pattern.
`RefinementPlan.intermediate_lorentz_window_tol` sets the tolerance for that one component:

```python
import rietx as rx

plan = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.c*"]),
    rx.Stage("cell", ["phases.*.cell.a"]),
    rx.Stage("displacement", ["phases.*.atoms.*.biso"]),
], closing_window_tol=1e-3)
assert plan.intermediate_lorentz_window_tol == 1e-2
assert len(plan.run_stages()) == 4
assert plan.stage_lorentz_window_tols() == [1e-2, 1e-2, None, None]
```

`RefinementPlan.stage_lorentz_window_tols` is parallel to `RefinementPlan.run_stages` and applies the rule `RefinementPlan.stage_ftols` applies ([Stage tolerances](stopping.md)).
`Stage.lorentz_window_tol` overrides the schedule for one stage.
The last declared stage, and the closing stage when the plan asks for one, take `None`, the one 1e-4 rule for every component, because they produce the answer.
The closing stage never takes a coarse value from the stage before it.
Those answer stages are also the ones that stop on the shift test, unless they declare their own `Stage.ftol` ([The shift test](stopping.md#the-shift-test)), so a bank's coarse windows never meet the test.
The exponential wings and the Gaussian part keep 1e-4 in every stage, so a bank whose profile is Gaussian compiles the same windows either way, to the bit.

`StageResult.lorentz_window_tol` reports the tolerance each stage ran at, so a coarse stage can be told apart from the answer.
It is `None` on a constant-wavelength stage and on a Gaussian bank, where no Lorentzian window was sized.
`NodeAction.lorentz_window_tol` records the value the schedule handed the stage, so `Refinement.cherry_pick` compiles the windows the stage compiled.
`PlanSpec.intermediate_lorentz_window_tol` and `StageSpec.lorentz_window_tol` carry both settings into a project file.
The GUI's text document has no line for the plan's setting, so applying a document keeps the project's own value, and a stage line takes `lorentz_window_tol` like any other stage field.

On synthetic Si banks the schedule moved no final parameter by more than 0.006 esd and cut the whole fit's cost by 1.2 to 3.6 times, measured before the closing stage existed.
The cut is not larger because the answer stage, which frees everything at 1e-4, is most of what remains.
The default is `rietx.schemas.plan.INTERMEDIATE_LORENTZ_WINDOW_TOL`, and `None` restores 1e-4 in every stage.

### Checking a pattern before a fit

`diagnose(data, wavelength=...)` reads the pattern before any model exists and returns a `PatternDiagnostics`.
It reports how finely the peaks are sampled, whether the background carries a hump or an air-scatter rise, and where the signal runs out at either end.
It also reports which channels are dead, and whether the beam leaks Kβ or tungsten Lα.
Read `PatternDiagnostics.signal_cutoffs` first, because every other field is computed over the range it leaves.
[How to check a pattern before fitting](../guides/check.md) is the procedure.
[Pattern diagnostics](pattern-diagnostics.md) gives every field.

## Structure

`Structure` is a list of phases and nothing else.
`Structure.phases` may be empty.
`Structure.schema_version` is the schema the structure was written under.
A stored structure without it, or older than 0.64, has every `vary` read as `None`, left to the plan, because a flag written before then was not the caller's setting.
A pattern whose phase is not yet known can still have its peaks picked and its cell indexed, under an instrument and a background.
A fit refuses an empty structure with `NoPhasesError`, because a background alone converges and would report `converged`.

`Structure.from_cif` reads a CIF or a magCIF, and `Structure.to_cif` writes one CIF block per phase.
A CIF states the crystal: the cell, the positions, occupancies and displacement parameters, and for a magnetic phase the moments and their group.
The phase scale and the broadening, extinction and preferred-orientation fields below are not CIF items.
`to_cif` does not write them, and `from_cif` returns them at their defaults.
`from_cif` reads an anisotropic displacement loop only when called with `aniso=True`, so reading a file never changes what a plan frees.

(certified-standards)=
### Certified standards

`Structure.from_standard` returns a NIST standard as one phase, with every lattice parameter fixed at the certificate's value.

```python
import rietx as rx

silicon = rx.Structure.from_standard("SRM 640c")
assert silicon.phases[0].cell.a.value == 5.4311946
assert silicon.phases[0].cell.a.vary is False
```

| Name | Powder | NIST's stated use |
|---|---|---|
| `SRM 640c`, `640d`, `640e`, `640f`, `640g` | silicon | line position and line shape |
| `SRM 660a`, `660c` | LaB₆ | line position and line shape |
| `SRM 674b ZnO`, `674b TiO2`, `674b Cr2O3`, `674b CeO2` | four oxides, one phase each | quantitative analysis |
| `SRM 676a` | corundum | quantitative analysis |

Write the name in full, as `"SRM 640f"`.
`Capabilities.standards` gives each certified cell, its uncertainty, the certificate's address and the source of the atomic coordinates.
The cell is certified at 22.5 °C, and nothing corrects it for the temperature of your scan.

A standard also brings its own peak width, so that a calibration does not give that width to the instrument.
`from_standard` fixes `lor_strain` at the strain the certificate states.
`lor_size` needs a wavelength, so it is fixed once the structure meets an instrument.
Every fit names both in the finding `STANDARD_WIDTH_HELD`.
`own_width=False` leaves them to the plan.

A copy written to JSON before the structure meets an instrument loses the size, and the call warns.
A new wavelength, as from `Refinement.edit`, writes the size again unless you have set or freed it.
`JointRefinement.set_values` does not, so after a new wavelength build the `JointRefinement` again.
A project reopened from disk keeps the size as written and no longer names it.

SRM 640g and 676a state neither size nor strain.
SRM 674b states crystallite sizes that its own list of intensities contradicts, so rietx does not apply them.

For a standard of your own, build a `Structure` and fix its cell with `vary=False`.

## Phase

`Phase` is one crystalline phase.
Its first five fields describe the crystal, and the rest describe what this specimen did to the peaks.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Phase.name` | `str` | required | a label, and the key an export writes |
| `Phase.space_group` | `str` | required | a Hermann-Mauguin symbol or a number as a string, resolved by gemmi; beside `symmetry_operations`, a label |
| `Phase.symmetry_operations` | `list[str]` or `None` | `None` | the operations as `x,y,z` triplets, for a group no symbol names in this cell |
| `Phase.cell` | `Cell` | required | the lattice parameters |
| `Phase.atoms` | `list[Atom]` | required | the asymmetric unit, at least one atom |
| `Phase.scale` | `Parameter` | 1.0, fixed, ≥ 0 | this phase's share of the intensity |
| `Phase.intensities` | `"structure"`, `"pawley"` or `"extracted"` | `"structure"` | where the phase's per-reflection intensities come from; `"pawley"` fits the phase by Pawley beside the phases a `fit(mode="rietveld")` fits from their structure, {eq}`fm-pawley-mixed`; `"extracted"` holds the |F|² of `Phase.extracted_intensities` while the scale refines, Rietveld fits only (PONKCS, [Phase fractions](qpa.md)) |
| `Phase.extracted_intensities` | `ExtractedIntensities` or `None` | `None` | the held table of an `"extracted"` phase, present exactly then: `ExtractedIntensities.hkl`, `ExtractedIntensities.f_squared`, and the calibrated `ExtractedIntensities.cell_mass` with `ExtractedIntensities.cell_mass_stderr` and `ExtractedIntensities.calibration`, its record |
| `Phase.lor_size` | `Parameter` | 0.0 deg, ≥ 0 | Lorentzian size broadening, as 1/cos θ |
| `Phase.lor_strain` | `Parameter` | 0.0 deg, ≥ 0 | Lorentzian strain broadening, as tan θ |
| `Phase.gauss_size` | `Parameter` | 0.0 deg², ≥ 0 | Gaussian size broadening, as 1/cos²θ |
| `Phase.gauss_strain` | `Parameter` | 0.0 deg², ≥ 0 | Gaussian strain broadening, as tan²θ |
| `Phase.magnetic_lor_size` | `Parameter` | 0.0 deg, ≥ 0 | extra Lorentzian size broadening of the magnetic intensity alone |
| `Phase.magnetic_lor_strain` | `Parameter` | 0.0 deg, ≥ 0 | extra Lorentzian strain broadening of the magnetic intensity alone |
| `Phase.extinction` | `Parameter` or `None` | `None`; a number declares it, in µm², ≥ 0 | primary extinction, the squared mosaic-block size D², {eq}`corr-sabine`; 0 is no correction, and a plan frees it only once declared |
| `Phase.preferred_orientation` | `PreferredOrientation` or `None` | `None` | March-Dollase preferred orientation, {eq}`corr-md` |
| `Phase.texture` | `SphericalHarmonicTexture` or `None` | `None` | spherical-harmonics texture, {eq}`corr-sh` |
| `Phase.microstrain` | `StephensStrain` or `None` | `None` | anisotropic strain, a width per hkl, {eq}`ms-sigma` |
| `Phase.particle_radius_um` | `float` or `None` | `None` | particle radius in µm for Brindley's microabsorption correction, {eq}`corr-brindley`; never refined |
| `Phase.formula_units` | `int` (≥ 1) or `None` | `None` | formula units per cell, declared for a solid solution whose occupancies do not reduce; read only by the mole fraction per formula unit ([Phase fractions](qpa.md)); never refined |
| `Phase.propagation_vector` | three rational strings, or None | `None` | a commensurate k on the conventional reciprocal cell, adding satellites at Q = H ± k, {eq}`sat-position` |
| `Phase.magnetic_symmetry` | `MagneticSymmetry` or `None` | `None` | the magnetic space group, as its magCIF operator and centring loops, {eq}`int-Fmag` |
| `Phase.restraints` | `list` | `[]` | soft restraints on bonds, angles and values, {eq}`par-restraint` |
| `Phase.peak_equations` | `list[PeakEquation]` | `[]` | terms you write on each reflection's width, position or intensity, {eq}`fm-peak-equation`; see [Peak equations](#peak-equations) |
| `Phase.tables` | `dict[str, Table1D]` | `{}` | tables of one variable the phase's peak equations call by name, {eq}`fm-peak-equation-table`; see [Tables](#tables) |
| `Phase.floating_origin` | `"hold"`, `"centroid"` or `None` | `None` | what fixes the origin of a polar space group |

A phase can also carry rigid bodies over its own atoms.
That field belongs to the rigid-body technique, which is provisional by declaration ({ref}`provisional-by-declaration`); [Rigid bodies](../theory/parameterisation.md#rigid-bodies) gives the model.

A phase refuses three pairs of fields declared together.
`preferred_orientation` and `texture` are two models of one effect.
`propagation_vector` and `magnetic_symmetry` state one magnetic structure two ways.
A `microstrain` block and a free `lor_strain` refine the same column.

### Broadening

The four broadening terms are the specimen's half of the peak width.
Gaussian variances add under convolution, and Lorentzian widths add, so the Gaussian pair is in deg² and the Lorentzian pair in deg.
Each term has the same angular shape as an instrument term, so one pattern cannot separate the two halves, and no built-in [plan](../concepts/plans.md) frees both.
`mccusker_default` frees the instrument widths and none of these four.
`sample_refine` frees these four and none of the instrument's.
[How to calibrate an instrument on a standard and reuse it](../guides/calibrate.md) gives the procedure.

`magnetic_lor_size` and `magnetic_lor_strain` broaden the magnetic component on top of the nuclear widths.
A non-zero value on a phase with no `magnetic_symmetry` is refused, and the parameter table lists the two only where `magnetic_symmetry` is declared.

`particle_radius_um` is a plain float, because the pattern cannot measure it.
Peak broadening measures the coherent domain.
That domain is smaller than the particle that Brindley's absorption path runs through, and unrelated to it.
Take the radius from a micrograph or a particle-size measurement, or leave it `None`.

### Propagation vector

`propagation_vector` adds reflections, where every other phase field changes existing ones.
Declaring `("0", "0", "1/2")` puts a satellite at Q = H ± k beside every reciprocal-lattice point H of the phase.
A Le Bail or Pawley stage extracts intensity on the satellites, and a Rietveld stage contributes zero there, because no moment is stated.
That tests whether unindexed intensity in a neutron pattern indexes as satellites of a k, before any moment is stated.

The field enforces three rules.

- Each component is an exact rational. `"1/2"`, `Fraction(1, 2)` and `0.5` are stored as the same string. A ratio such as `"1677/5000"` is exact at any denominator. A decimal, typed as a float or as a string, is read only where it equals a rational of denominator 64 or less. Any other is refused, and the message gives the ratio to write. An incommensurate k needs superspace, which this version does not model.
- A k that is a reciprocal-lattice vector of the phase is k = 0 and is refused, because every satellite would land on a nuclear reflection. The test accounts for centring.
- `None` is off, and a phase with no k compiles to the reflection list it always had.

On an X-ray pattern the same declaration describes a superstructure reflection rather than magnetism.
The positions are identical, and nothing in the package can tell the two apart.

`magnetic_symmetry` and `Atom.moment` state the magnetic structure that a k only tests for.
Both default to `None`, which is off.
A moment needs `magnetic_symmetry` on its phase.
A moment outside the subspace the site's magnetic symmetry allows is refused, and so is an atom carrying both a moment and an `aniso` block.
A free moment seeded at exactly zero is refused, because the magnetic intensity goes as m² and its derivative vanishes there.

### Symmetry operations

`symmetry_operations` states a space group that has no symbol in its cell.
A parent operation whose translation along a doubled axis is a half becomes a quarter in the child cell of a superstructure.
No Hermann-Mauguin symbol in any tabulated setting has a quarter in its operation list, but the group still has orbits, site multiplicities and systematic absences.
`None`, the default, resolves the operations from `space_group`.

With the list present, `space_group` is a label of one of two kinds.

- A bracketed label, such as `"Pm [unnamed in 2a,b,a+c]"`, names the nearest standard type, which does not generate this group. It requires the list, and no agreement between the two is checked.
- A plain symbol must generate exactly the listed operations. A disagreement is refused, because preferring either statement in silence is how a fit gets the wrong absences under a right-looking symbol.

A list that is not a group, with no identity or not closed under composition, is refused too.

Everything downstream reads the operations: site orbits and multiplicities, the Wyckoff constraint bases, systematic absences, the reflection list, the structure factor, the cell ties, the symmetry codes of bonds and angles, ZMV and weight fractions, and the GUI's symmetry display.
`Structure.to_cif` writes the list as a `_space_group_symop_operation_xyz` loop.
`Structure.from_cif` reads a bracketed label beside such a loop back as the same list.
The GSAS, GSAS-II, TOPAS and FullProf writers refuse such a phase by name, because each of those formats states a group only as a symbol.

The cell's metric constraints come from the tabulated group whose point group and lattice match the list, so they are exact.
Such a phase has no Wyckoff letters and never raises `SPACE_GROUP_SETTING_ASSUMED`.
`rietx.crystallography.magnetic.supercell.magnetic_supercell` builds such a phase and reports [`CHILD_GROUP_UNNAMED`](diagnostics-structures.md#child_group_unnamed) on the statement it returns.

### Floating origin

In a polar space group such as P 6₃ m c, P 4 m m, Cc or P 1, the whole structure can shift along the polar axis without changing any intensity.
`floating_origin` says what fixes the origin along each such direction.

- `"hold"` holds the first atom shift that moves along the direction, unless your own ties or holds already fix it. A tie to another phase can make the two phases slide together, and one hold then fixes both. `Refinement.hold_floating_origin` sets this value on every phase whose group lets the origin float, and `Refinement.unhold` on the held shift sets the field back to `None`.
- `"centroid"` holds nothing. Each stage that can slide the phase gets one restraint per direction on a weighted centroid of the sites (Flack & Schwarzenbach, 1988), so every coordinate keeps an esd. A joint fit builds the restraint once for a shared structure, with weights from every pattern's data. A tie to another phase that lets the two phases slide only together is refused, because the restraint covers one phase's sites; the error names the fixes: `"hold"` on one of the phases, a hold on one coordinate along the axis, or no tie. `Refinement.hold_floating_origin` leaves a `"centroid"` phase as declared and returns an `ORIGIN_FIXED_ON_POLAR_AXIS` finding that says so.
- `None` is off, and builds the table every earlier version built.

## Cell

`Cell` holds the six lattice parameters and applies no symmetry itself.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Cell.a`, `Cell.b`, `Cell.c` | `Parameter` | required | lengths in Å |
| `Cell.alpha`, `Cell.beta`, `Cell.gamma` | `Parameter` | required | angles in degrees |

The six carry no bounds of their own.
Store all six and let the space group decide which are independent.
The parameter table ties them by the space-group setting, which can differ from the crystal system.
An R lattice on rhombohedral axes needs a = b = c with the angles free, and monoclinic has three unique-axis choices.
A symmetry-fixed angle that disagrees with its symmetry is refused rather than snapped, because the table has no way to report a correction.
The CIF reader has one, so it corrects a small deviation and reports [`CIF_CELL_ANGLE_CORRECTED`](diagnostics-structures.md#cif_cell_angle_corrected).

`Cell.cubic` builds all six from one length, and `Cell.lengths_angles` returns the six values as a tuple.

### Parent cell

A child phase can state its cell as its parent's carried through the transform, instead of as six parameters of its own.
That is how a child whose group names no tabulated type in the child's axes, such as a C-centred type in a primitive doubled cell, gets a metric at all.
The phase's `parent_cell` field holds a `ParentCell`, and `None`, the default, leaves the cell as above.

| Field | Type | Meaning |
|---|---|---|
| `ParentCell.space_group` | `str` | the parent's space group, whose constraints the parent's cell refines under |
| `ParentCell.transform` | `str` | the parent → child transform (P, p) |
| `ParentCell.cell` | `Cell` | the parent's cell, the refined lengths and angles |
| `ParentCell.strain` | list of `Parameter` | one dimensionless amplitude per lattice strain the child's group allows and the parent's does not |

The child's metric is $G' = P^\mathsf{T}(G_\mathrm{p} + 2LEL)P$, with $G_\mathrm{p}$ the parent's, $L$ the parent's edge lengths on the diagonal and $E$ the Green–Lagrange strain the amplitudes build in the parent's axes (Campbell et al., 2006).
The child's own six cell parameters are then derived and locked.
A stored child cell that disagrees with the one its parent and strains give is refused, because the table cannot tell which side was edited.
Move the parent through `Refinement.set_values` on the parent's cell or a strain, which re-derives the child's cell.
A bound stated on the parent's cell carries over to the child's `parent_cell.cell`, and a freed strain is held where the child's metric stays positive definite (derivation in [Peak positions](../theory/peak-positions.md)).
`phases.*.cell.*` frees the parent's edges and never a strain, so a strain is freed only by naming its own path under the phase's `parent_cell`; a stage that frees the edges while a strain stays held reports [`PARENT_STRAIN_HELD`](diagnostics-refinement.md#parent_strain_held).
`rietx.crystallography.magnetic.supercell.magnetic_supercell` writes this field where the child needs it, or for every child with `parent_cell=True`.

## Atom

`Atom` is one site in the asymmetric unit.

| Field | Type | Default | Meaning |
|---|---|---|---|
| `Atom.label` | `str` | required | the site label, as a CIF spells it |
| `Atom.species` | `str` | required | the scattering species: `"La"`, `"B"`, `"Fe3+"` |
| `Atom.x`, `Atom.y`, `Atom.z` | `Parameter` | required | fractional coordinates |
| `Atom.occ` | `Parameter` | 1.0, at or above 0 | site occupancy; a refined value above 1 reports `OCCUPANCY_ABOVE_ONE` at `info` |
| `Atom.biso` | `Parameter` | 0.5 Å², unbounded | isotropic displacement, B = 8π²U |
| `Atom.aniso` | `AnisoU` or `None` | `None` | anisotropic displacement as the CIF's $U^{ij}$, {eq}`int-dw-aniso` |
| `Atom.moment` | `Moment` or `None` | `None` | a magnetic moment in crystal-axis components, in μ<sub>B</sub>, {eq}`int-Fmag`; needs `Phase.magnetic_symmetry` |
| `Atom.disorder_assembly` | `str` or `None` | `None` | the CIF's `_atom_site_disorder_assembly`: a cluster of disordered sites that is locally ordered |
| `Atom.disorder_group` | `str` or `None` | `None` | the CIF's `_atom_site_disorder_group`: the sites of one assembly occupied together |

`species` is checked when the model compiles, so an unknown symbol fails with a crystallographic message rather than a schema error.

Coordinates do not refine as x, y and z.
The parameter table refines one shift per direction the site symmetry allows, and ties x, y and z to those shifts.
A fully fixed special position therefore has no free entry, and `vary=True` on one of its coordinates raises `ValueError` when the fit starts or `Refinement.parameters` is called, with a message that names the atom and says it sits on a fully fixed special position.
The refusal names every such site at once, a rigid body's origin among them.
`Refinement.fix_special_positions` clears `vary` on every such coordinate and returns their names.
The [parameter map](parameters.md#atoms) gives the names of the shifts.

An atom has one displacement model.
With `aniso` set, `biso` is a record of the starting estimate, and asking to refine both raises.
`biso` has no bounds, as in FullProf, TOPAS and GSAS-II.
[`BISO_NEGATIVE`](diagnostics-refinement.md#biso_negative) and [`BISO_UNUSUALLY_LARGE`](diagnostics-refinement.md#biso_unusually_large) report a value outside the usual range.

The two disorder fields say which sites can be occupied at the same time.
Two sites in different groups of one assembly never are.
A group with a minus prefix marks a site disordered about a special position.
A site with no group is ordered and coexists with every other site.
`Structure.from_cif` reads both fields, and `Structure.to_cif` writes them back.
The fit does not read them, because the structure factor already weights each site by its occupancy.
The structure viewer reads them, to draw no bond between two alternatives.

```python
from rietx import Atom, Cell, Parameter, Phase, Structure

lab6 = Structure(phases=[Phase(
    name="LaB6",
    space_group="P m -3 m",
    cell=Cell.cubic(4.15689, vary=True),
    atoms=[
        Atom(label="La", species="La", x=Parameter(value=0.0),
             y=Parameter(value=0.0), z=Parameter(value=0.0)),
        Atom(label="B", species="B", x=Parameter(value=0.19964),
             y=Parameter(value=0.5), z=Parameter(value=0.5)),
    ],
)])
assert lab6.phases[0].cell.lengths_angles()[:3] == (4.15689, 4.15689, 4.15689)
```

### Peak equations

`PeakEquation` writes a term on each reflection's peak as an equation in its indices and angle.
[How to write a peak's width or position as an equation](../guides/peak_equation.md) runs one from start to finish.

| Field | Type | Meaning |
|---|---|---|
| `PeakEquation.target` | `"lor_fwhm"`, `"gauss_fwhm"`, `"gauss_fwhm_squared"`, `"shift"` or `"intensity_factor"` | what the value adds to or multiplies |
| `PeakEquation.expression` | `str` | the equation, in the grammar of [Expressions](expressions.md) |
| `PeakEquation.coefficients` | `dict[str, Parameter]` | each name the expression reads beyond the reflection |

| Target | Unit | Where the value goes |
|---|---|---|
| `lor_fwhm` | degrees 2θ | added to the Lorentzian FWHM, as `lor_size` and `lor_strain` are |
| `gauss_fwhm` | degrees 2θ | squared and added to Γ<sub>G</sub>², so it adds in quadrature |
| `gauss_fwhm_squared` | deg² | added to Γ<sub>G</sub>² as it stands, beside U, V and W, so it may be negative |
| `shift` | degrees 2θ | added to the peak position |
| `intensity_factor` | 1 | multiplies the reflection's intensity |

The expression reads the coefficients by name, and the reflection through eight names.
`h`, `k` and `l` are the Miller indices, `m` the multiplicity and `d` the d-spacing in Å.
`theta` is the Bragg angle in radians, so `tan(theta)` works.
`two_theta` is in degrees, where the peak sits before the phase's own equations act.
`wavelength` is the λ in Å of the emission line the peak is drawn at, so each line's image reads its own.
It follows a refined λ.
`orbit_mean(x)` and `harmonic(l, n)` read the reflection's orbit and direction ([Expressions](expressions.md)).

A phase holds at most one equation per target, so a sum goes in one expression.
`Instrument.peak_equations` takes `shift` and `tail_extent` and reads only `theta` and `two_theta`, because it acts on every phase's peaks; a phase's `tail_extent` is refused, as are a tail beside a monochromator box and a tail under `shape="voigt"`.
It cannot read `wavelength`, since it is also evaluated at angles no emission line owns, such as the window the reflections are generated over.
Each coefficient is a parameter under its equation's path, such as `phases.0.peak_equations.0.w` or `instrument.peak_equations.0.sq`.
The second index counts the equations in their list, and the last part is the coefficient's name.
A plan frees it only by naming that path, since no preset does.
Deleting an equation renumbers the later ones, and `Refinement.edit` moves each hold, tie and free path on them to the new number.

The constructor refuses five things.

- A name the expression reads that is neither a coefficient nor a reflection name.
- A coefficient the expression does not read, which would move nothing.
- A coefficient named after a reflection name, after the grammar's own names, after one of the phase's fields, or `scale`.
  A plan's `phases.*.lor_size` would match a coefficient called `lor_size`, and a joint fit shares paths ending in `.scale` its own way.
- A condition inside `if` that reads anything but `h`, `k`, `l` and `m`.
  Those four cannot change during a solve, so a reflection cannot switch branch mid-fit.
- `harmonic(l, n)` with an odd or zero `l`, or with |n| > l, and `orbit_mean` inside `orbit_mean`.

The compile refuses three more.
An equation that gives different values on two symmetry images of one reflection is refused, naming both.
It is tested at the stored coefficients and at random trial ones, since `if(l == 0, a, b)` with a equal to b agrees until the fit splits them.
An `intensity_factor` is refused under Le Bail and Pawley, whose extracted intensities would absorb it.
A phase with a propagation vector takes no peak equation.

```python
import rietx as rx

eq = rx.PeakEquation(target="lor_fwhm", expression="if(h*k*l == 0, w0, w1)*tan(theta)",
                     coefficients={"w0": rx.Parameter(value=0.05, min=0.0),
                                   "w1": rx.Parameter(value=0.03, min=0.0)})
assert eq.reads() == ("h", "k", "l", "theta")
```

`PeakEquation.reads` gives the reflection names the expression reads, in first-use order, and `PeakEquation.functions` the reflection functions it calls.
`PeakEquation.table_names` gives the tables it calls.

(tables)=
#### Tables

A peak equation calls a table of one variable by its name, as in `G(two_theta)`.
The table is an `rx.Table1D` in `Instrument.tables` or `Phase.tables`, whichever holds the equation, so two equations on one phase can read one table.
It is fixed data, and nothing in it refines.

| Field | Type | Meaning |
|---|---|---|
| `Table1D.nodes` | `list[float]` | the argument's values, each larger than the one before |
| `Table1D.values` | `list[float]` | the table's value at each node |

Between two nodes the table is the straight line through them, and outside the nodes it holds the end value, {eq}`fm-peak-equation-table`.
The derivative of a coefficient inside the argument is exact: the slope of the segment the argument falls in.
The nodes are in the unit of the argument, so a table called as `G(two_theta)` has its nodes in degrees 2θ.
A table is saved with the instrument by `save_instrument_profile`, and it enters the key a fit uses to tell a re-fit from a new one.

`Table1D` refuses a table with fewer than two nodes, a different number of nodes and values, a node or value that is not finite, and nodes that do not increase.
The holder refuses a call to a table it does not hold, a table named after a reflection name or one of the grammar's own names, and a name that is both a table and a coefficient.
With attribute assignment, set `tables` before the equation that calls it.

```python
import numpy as np

import rietx as rx

nodes = np.arange(14.0, 110.0, 1.0)
ins = rx.Instrument.bragg_brentano()
ins.tables = {"G": rx.Table1D(nodes=nodes.tolist(),
                              values=(1.0 + 0.3 * np.cos(np.radians(nodes)) ** 2).tolist())}
ins.peak_equations = [rx.PeakEquation(
    target="shift", expression="c*z*sin(2*theta)*G(two_theta + c*z*sin(2*theta)*G(two_theta))",
    coefficients={"c": rx.Parameter(value=0.054), "z": rx.Parameter(value=0.2)})]
assert ins.peak_equations[0].table_names() == ("G",)
```

This shift reads the table at the angle the shift itself has moved the peak to, one pass of the fixed point.
A coefficient may not be called `h` or `k`, which are Miller indices.

A fit checks the total width at the answer.
Where a phase's width equations take Γ<sub>G</sub>² or Γ<sub>L</sub> below zero at a fitted reflection, `GuardFinding.nonpositive_peak_width` reports it as `PEAK_WIDTH_NOT_POSITIVE`, with the worst value.

## Optional blocks

Four blocks are absent by default: `Atom.aniso`, and `Phase.microstrain`, `Phase.preferred_orientation` and `Phase.texture`.
Each is opt-in because declaring one changes which parameters a plan frees, and reading a file must not do that in silence.
Each block at its identity values gives the same pattern as no block.

### Anisotropic displacement

`AnisoU` stores the six $U^{ij}$ of a CIF's `_atom_site_aniso_U_ij` loop, in Å².
`AnisoU.u11`, `AnisoU.u22` and `AnisoU.u33` are required, and `AnisoU.u12`, `AnisoU.u13` and `AnisoU.u23` default to 0.
`AnisoU.from_values` takes the six numbers in that order, and `AnisoU.values` returns them.
`AnisoU.isotropic` builds the tensor equivalent to a given $U_\mathrm{iso}$ in a given cell.
It is $U_\mathrm{iso}$ on the diagonal only when the reciprocal axes are orthogonal.

The components refine through the patterns the site symmetry allows, never one at a time.
A pattern takes its setting from the components it moves: fixed if any is `False`, refined if any is `True` and none is `False`, and left to the plan otherwise.
`min` and `max` on a component have no effect.
A tensor outside the allowed subspace raises.
A tensor that stops being positive-definite raises [`ADP_NOT_POSITIVE_DEFINITE`](diagnostics-refinement.md#adp_not_positive_definite), because the Debye-Waller factor then diverges at high Q.

### Anisotropic strain

`StephensStrain` is Stephens' anisotropic strain broadening.
It has fifteen coefficients, each named for the monomial $h^H k^K l^L$ it multiplies, in units of 10⁻¹² Å⁻⁴.

| H + K + L = 4, by shape | Fields |
|---|---|
| one index | `StephensStrain.s400`, `StephensStrain.s040`, `StephensStrain.s004` |
| three and one | `StephensStrain.s310`, `StephensStrain.s301`, `StephensStrain.s130`, `StephensStrain.s031`, `StephensStrain.s103`, `StephensStrain.s013` |
| two and two | `StephensStrain.s220`, `StephensStrain.s202`, `StephensStrain.s022` |
| two, one and one | `StephensStrain.s211`, `StephensStrain.s121`, `StephensStrain.s112` |

The coefficients multiply the literal monomials.
Some other programs fold the symmetry multiplicities in, so match a coefficient copied from another program by the width it produces, not by its name.
The space group's operators decide which combinations are independent, and the coefficients refine through those.
`StephensStrain.from_values` and `StephensStrain.values` are the tuple interface.

`StephensStrain.isotropic` builds the block from one microstrain, in ppm of ΔM/M, and a cell.
It is the only legal starting point, because the width goes as a square root whose slope is unbounded at zero.
It leaves the block to the plan by default, and the plan's sample-broadening stage frees it.
Declaring the block locks `Phase.lor_strain`, whose column is the block's isotropic direction.
The block replaces it: the width reads zero for `lor_strain` while a block is declared, whatever value the path stores.

σ²(M) ≥ 0 couples all fifteen coefficients, so it cannot be a bound.
The default solver holds it as a linear inequality, from a start inside the cone.
A stage that frees a block starting outside first moves it onto the isotropic ray, recorded in `StageResult.strain_start_moved`.
Under `solver="trf"`, or for a block no stage frees, [`STEPHENS_STRAIN_NOT_POSITIVE`](diagnostics-corrections.md#stephens_strain_not_positive) reports where it fails.

### March-Dollase preferred orientation

`PreferredOrientation.axis` is the direction of preferred alignment as a fixed integer hkl, and `(0, 0, 0)` is refused.
`PreferredOrientation.r` is the one refinable number.
It defaults to 1.0, fixed, and r = 1 is no correction.
It is bounded below at `MARCH_R_MIN` (1e-6) and has no upper bound.
The March factor divides by r, so a stored lower bound at 0 is raised to `MARCH_R_MIN` when the object is built.
A stored upper bound is kept as written.

### Spherical-harmonics texture

`SphericalHarmonicTexture` is the general texture correction, for a texture with no single axis.
`SphericalHarmonicTexture.order` is the highest degree, even and at least 2.
`SphericalHarmonicTexture.coefficients` maps a term's name to its `Parameter`.
The names follow GSAS-II's C(l, n): `c4_0`, `c4_3`, `c4_neg3`.

Which terms exist depends on the Laue class.
A term you leave out is held at 0, and the parameter table makes an entry for every allowed term.
The table refuses a name the class does not allow, and an order with no allowed term, such as 2 for a cubic phase.
The coefficients have no bounds, because P ≥ 0 couples them all.
Every coefficient at 0 is no correction.

```python
from rietx.schemas.structure import SphericalHarmonicTexture

texture = SphericalHarmonicTexture(order=4)
assert texture.coefficients == {}   # every term starts held at 0
```
