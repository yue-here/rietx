# Coming from GSAS-II

This page says how a GSAS-II refinement maps onto a rietx one, and how to move instrument files, phases and the older GSAS experiment files across.

## What is the same

GSAS-II and rietx fit the same model by least squares: a calculated pattern from the phases, the instrument and the background, weighted by the esds of the observed counts.
Both can run a Le Bail fit before the Rietveld fit.

The comparisons with GSAS-II are on [two cathode phases](validation.md#two-phases-against-topas-and-gsas-ii), where GSAS-II is one of two reference codes, and on [spherical-harmonic texture](validation.md#spherical-harmonic-texture-against-gsas-ii), where rietx's functions match GSAS-II 5.8.4's within 2×10<sup>−6</sup>.
The fluorapatite comparison uses `FAP.EXP`, which is GSAS's converged fit of the data from the GSAS-II `LabData` tutorial.
It is on the [validation page](validation.md#fluorapatite-against-gsas).

## Differences in concepts

### Flags, and the order they join in

In GSAS-II a refine flag stays as you set it, and a recipe such as `do_refinements` sets some and runs a refinement.
In rietx `Refinement.set_vary(path, True)` sets a flag, `set_vary(path, False)` clears it, and `Refinement.fit` refines the ones that are set.
One rietx fit frees the set parameters group by group, where GSAS-II refines every flagged parameter from the first cycle.
A refinement plan writes that order out, and may also choose the parameters.

This GSAS-II recipe frees the background and scale, then the cell and zero, then the profile, then the atoms.
It uses the keys of the `GSASIIscriptable` module in GSAS-II 5.8.4, and it has not been run for this page:

<!-- api-doc: no-exec — GSAS-II's own scripting API, which this build does not import -->
```python
gpx.do_refinements([
    {"set": {"Background": {"no. coeffs": 6, "refine": True},
             "Sample Parameters": ["Scale"]}},
    {"set": {"Cell": True, "Instrument Parameters": ["Zero"]}},
    {"set": {"Instrument Parameters": ["U", "V", "W", "X", "Y"]}},
    {"set": {"Atoms": {"all": "XU"}}},
])
```

The same four steps in rietx are a `RefinementPlan` of four `Stage` objects:

<!-- api-doc: no-exec — fits fluorapatite, so examples/switching.py runs it and asserts the output below -->
```python
import rietx as rx
from rietx.examples import examples_dir

data = rx.read_pattern(examples_dir() / "FAP.XRA")
structure = rx.Structure.from_cif(examples_dir() / "fluorapatite.cif")
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
instrument.geometry.axial_sl.value = 0.02
instrument.geometry.axial_hl.value = 0.02
instrument.background = rx.BackgroundChebyshev.with_terms(6)
ref = rx.Refinement(structure, instrument)

plan = rx.RefinementPlan(stages=[
    rx.Stage("background", turn_on=["instrument.background.*", "phases.*.scale"]),
    rx.Stage("cell", turn_on=["instrument.zero_shift", "phases.*.cell.*"]),
    rx.Stage("profile", turn_on=["instrument.profile.*"]),
    rx.Stage("atoms", turn_on=["phases.*.atoms.*.dof.*", "phases.*.atoms.*.biso"]),
])
result = ref.fit(data, plan=plan, two_theta_limits=(15, 130))
```

```text
>>> result.status, round(result.statistics.rwp, 4)
('converged', 0.0893)
>>> [(s.name, len(s.freed)) for s in result.stages]
[('background', 7), ('cell', 3), ('profile', 5), ('atoms', 19)]
```

The two axial-divergence terms are set by hand, where an `.instprm` would supply `SH/L`.
This plan frees U, V and W, which the [validation protocol](validation.md#fluorapatite-against-gsas) holds at GSAS's values, so its Rwp differs from the one quoted there.

A name in `turn_on` is a parameter path, and `*` stands for any text at that place.
`phases.*.cell.*` is every lattice parameter of every phase.
Staging is cumulative, so the cell stays free in the profile and atom stages.
The fit ends with the last stage, `atoms`.
A plan can add a closing stage that frees all 34 parameters again on tighter peak windows, and this one does not ([The closing stage](../reference/refinement.md#the-closing-stage)).
[About a fit](../concepts/fit.md#the-plan) describes the stages, and the [plan presets](../reference/plans.md) draw the ones rietx ships.

### A sequential refinement is a chain

GSAS-II refines the histograms a sequential refinement selects one after another, with one set of refinement flags for all of them.
rietx does the same with `rx.refine_sequential` ([Sequential refinement](../reference/series.md)).
[Sequential refinement from another program](series.md#gsas-ii) maps each GSAS-II control to its rietx argument, and gives the route for a series on a calibrated instrument held fixed.

### A parametric equation is fitted with the patterns

GSAS-II fits an equation to the sequential results table after a sequential refinement.
The equation is a python-syntax string over the table's columns, and the fit sees the per-pattern values and their esds (`SeqParFitEqList`).
rietx has two places for the same equation.

- Fitted to a trajectory, as GSAS-II does: a chain gives each parameter's trajectory ([Sequential refinement](../reference/series.md)), and `rx.fit_trajectory` fits the equation to it, weighted by the esds ([An equation fitted to a trajectory](../reference/trajectory.md)).
- Refined jointly, the equation is a formula on the target, and every pattern enters one residual ([Parametric refinement](../reference/parametric.md#formula-equations)).

The second has no GSAS-II counterpart.
It fits the equation's variables against the patterns themselves, so a pattern that cannot pin the parameter alone still contributes.
Where every pattern measures the parameter well, the two agree: on a synthetic seven-pattern ramp the two lines differed by at most 0.07 of their combined esds ([the equation guide](../guides/equation.md#fit-the-equation-to-the-series-trajectory)).

A project's stored equations come across.
`rx.read_gsas2_gpx` reads each one in `SeqParFitEqList` onto `model.sequential_equations`, its text rewritten in rietx's grammar, its free labels as `rx.Parameter`s with their stored values and refine flags, and the table column each other label reads ([Equations stored with a sequential fit](../reference/foreign-models.md#equations-stored-with-a-sequential-fit)):

<!-- api-doc: no-exec — reads a project of your own, and needs the series fitted from its patterns -->
```python
model = rx.read_gsas2_gpx("ramp.gpx")
eq = model.sequential_equations[0]
coordinates = rx.CoordinateTable(columns={"T": temperatures})  # the label eq.bindings maps to the column
fit = rx.fit_trajectory(series, "phases.0.cell.a", eq.expression, eq.variables,
                        coordinates=coordinates)
```

An equation the grammar cannot carry, such as one calling `np.exp` or one of GSAS-II's external functions, stays on the model with `refused` naming why.
GSAS-II fits all of one item's equations at once, so two of them that name one variable share it there; here each is read on its own, `shared` names that label, and the read says so.
The formula's text follows [Expressions](../reference/expressions.md), which is close to GSAS-II's python syntax:

| GSAS-II | rietx |
| --- | --- |
| a free name in the equation, such as `a0` | `variables={"a0": rx.Parameter(value=..., vary=True)}` |
| a sequential table column, such as the temperature | a `rx.CoordinateTable` column, one value per pattern |
| `a0 + k*T` as the equation for a cell edge | `rx.ParametricEquation(name="a", target="phases.0.cell.a", basis="expression", expression="a0 + k*T")` |
| one label in two equations | one variable named in both formulas |
| `exp`, `log`, `sqrt` | `exp`, `log`, `sqrt` |
| `pi()` | `pi` |
| `sind`, `cosd`, `tand` in degrees | `sin(pi*x/180)`: rietx's trigonometry is in radians |
| `sin`, `cos`, `tan`, which GSAS-II's expressions also read in degrees | `sin(pi*x/180)` as well: copied unchanged, the formula gives a different value with no error |

### A project is a directory

A GSAS-II project is one `.gpx` file, a Python pickle.
A rietx project is a `.rex` directory holding a settings file, the pattern as it was read, and a log of every stage as a node.
The log is appended to and never rewritten, so a crash leaves the history up to the last stage.
[About the project](../concepts/project.md) says what each file is for.

GSAS-II keeps phases, histograms and the pairing of each phase with each histogram in one tree.
rietx's `Refinement` holds the phases and one instrument, and fits one pattern at a time.
Several patterns of one specimen go in `JointRefinement`, with the structure shared and each pattern keeping its own instrument, wavelength and background.
A joint fit shares the crystallite size and scales each pattern's width in degrees by its wavelength.
The [joint fit](validation.md#one-specimen-two-radiations) of a synchrotron and a neutron pattern agrees with the published refinement of the same data.

### The width coefficients have other units

GSAS-II states U, V and W as a Gaussian variance in centidegrees², and X and Y in centidegrees.
rietx states U, V and W as the Gaussian FWHM² in degrees², and X and Y in degrees.
rietx's U is GSAS-II's times 8 ln 2 × 10<sup>−4</sup>, and its X and Y are GSAS-II's divided by 100.
Writing the instrument from the four-stage fit above shows the conversion.
These are lines of the file, without its comment line and the lines after `Y`, with each number cut to six significant figures:

<!-- api-doc: no-exec — needs a fitted Refinement and writes a file; examples/switching.py runs it and asserts these lines -->
```python
rx.write_gsas2_instprm(ref.fitted_instrument, "refined.instprm")
```

```text
Type:PXC
Lam1:1.54059
Lam2:1.54443
Zero:-0.0365507
I(L2)/I(L1):0.5
Polariz.:0.5
U:-1.59458
V:2.96895
W:2.27659
X:2.75011
Y:3.98437
```

The `.instprm` states U = −1.59458 centidegrees², and rietx's own value is −0.000884223 degrees².
`rx.read_gsas2_instprm` reads the file back and converts.

GSAS-II states one axial divergence, `SH/L`, as the sum of the specimen and detector terms.
rietx has two, `axial_sl` and `axial_hl`.
Reading a file splits `SH/L` evenly between them, and writing sums them.
With both left at 0, the `lab_bragg_brentano` and `instrument_calibrate` plans tie the two and refine one number, as GSAS-II does.
[Names in other programs](../reference/foreign-names.md) lists the rest, among them Uiso against B = 8π²·Uiso, and the GSAS-II polarisation against rietx's K.

### A hump is a declared component

GSAS-II calls a hump a background peak.
rietx keeps a hump in `Instrument.extra_components`, apart from the background curve, so that a stage freeing the background does not free the hump.
It never adds one on its own.
[About parameters](../concepts/parameters.md#humps) says how wide a hump may refine before it is a peak with no cell behind it.

### Le Bail is a mode

GSAS-II's `LeBail` flag on a phase and rietx's `fit(mode="lebail")` do the same job.
`mode="pawley"` refines each reflection's intensity as a parameter and fixes the atoms.
The atoms and the phase scale are fixed in both modes, and no other code was compared with these two.

### An esd carries a correlation factor

rietx multiplies every esd by the Bérar-Lelann factor for serially correlated residuals, and GSAS-II does not.
`RefinedParameter.stderr_uncorrected` is rietx's esd without the factor, so compare a GSAS-II esd with it.
On the fluorapatite pattern of the `LabData` tutorial the factor is 2.17, so `stderr` is about twice `stderr_uncorrected` there.
[Esds and intervals](../theory/esds.md#esds-and-the-bérar-lelann-inflation) says why rietx applies the factor and what each program reports.

## Moving files across

### An instrument file

`rx.read_gsas2_instprm` and `rx.write_gsas2_instprm` read and write a GSAS-II `.instprm`.
`rx.read_gsas_prm` and `rx.write_gsas_prm` do the same for the older GSAS `.prm`.

GSAS-II picks a geometry by wavelength count when the file states none.
rietx picks none: a `.prm`, and a `.instprm` with no `Diff-type`, comes back with `geometry.kind` at `"unstated"`.
Set `geometry.kind` on the instrument before you fit ([Instrument files](../reference/instrument-files.md#gsas-i-prm)).

### A phase

`rx.read_project_model` opens a `.gpx` by its content, and `to_structure` builds the structure from the cell, the atoms and their displacement parameters.
It also carries a size and a microstrain, a March-Dollase ratio, an extinction and a texture, where every histogram states the same one ([what is converted](../reference/foreign-models.md#size-strain-march-dollase-and-extinction)).
`gsas2.to_instrument` builds the instrument of one constant-wavelength histogram ([A GSAS-II project](../reference/instrument-files.md#a-gsas-ii-project)).
For a time-of-flight bank, the instrument comes from the `.instprm`.
The reader refuses any name in the pickle that it does not recognise, and never runs one.
There is no writer for a `.gpx`.
`rx.write_gsas2_phase_cif` writes a phase as a CIF that GSAS-II's import reads, and refuses a phase with a magnetic moment or a propagation vector, because GSAS-II would drop it without a warning.

### A GSAS experiment file

GSAS's `.EXP` states a whole experiment, including which parameters the run freed.
`read_project_model` opens one.
The reader parses each atom's refine flags and keeps them on `model.stated`, and the structure it builds leaves every parameter to the plan (`vary=None`):

<!-- api-doc: no-exec — reads FAP.EXP from the working directory; examples/switching.py reads the shipped copy and asserts the output -->
```python
model = rx.read_project_model("FAP.EXP")
ref = rx.Refinement(model.to_structure(), rx.Instrument.bragg_brentano(radiation="CuKa"))
```

```text
>>> model.format.name, model.stated.rwp, model.stated.rp
('gsas_exp', 0.1005, 0.0766)
>>> model.stated.n_variables, model.stated.n_observations
(28, 5750)
>>> model.stated.profile().refined_names
('LX', 'LY', 'shft')
>>> atom = model.stated.phases[0].atoms[0]
>>> atom.refine_xyz, atom.refine_u, atom.refine_occupancy
(True, True, False)
>>> [row.path for row in ref.parameters() if row.vary is not None]
['instrument.source.lines.0.wavelength', 'instrument.source.lines.1.wavelength']
>>> for d in model.diagnostics: print(d.code, "|", d.message)
GSAS_EXP_BACKGROUND_NOT_CARRIED | FAP.EXP: histogram 1 fitted GSAS background function 5 (reciprocal expansion in Q², for low-angle air scatter) with 3 terms. The coefficients are on model.histograms[...].background.
```

Both rows are the tube's Kα1 and Kα2 wavelengths, which naming the anode fixes.
Seven of the 28 variables belong to the instrument and the pattern: the histogram's scale, three background terms and three profile terms.
The rest are on the structure, and a plan decides which of them a rietx fit refines.
The read reports the background function it did not carry, with its terms, so that you can set an equivalent background.

GSAS's profile coefficients are in centidegrees, and `GsasProfileTerm.degrees` gives them in degrees.
Which names a profile has depends on its function, and a function the build cannot name is refused rather than read by position.
