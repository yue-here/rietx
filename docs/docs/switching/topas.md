# Coming from TOPAS

This page says how a TOPAS refinement maps onto a rietx one: what is the same, what works differently, and how to move a file across.

## What is the same

rietx fits the same model as TOPAS: a calculated pattern from the structure, the instrument and the background, refined by least squares against the observed counts.
A TOPAS `.inp` holds a structure, an instrument, a background and the refine flags.
rietx holds the same four things in a `Structure`, an `Instrument`, a background and the `vary` flag of each parameter.
The weights are the same too.
rietx uses the esd column of the pattern file when it has one, as `weighting = 1 / SigmaYobs^2;` does, and counting statistics (√y) when it does not.

The comparisons on [LaB6 and cBN](validation.md#lab6-and-cbn-against-topas) and on [two cathode phases](validation.md#two-phases-against-topas-and-gsas-ii) are against TOPAS.
The cBN cell agrees to 17 ppm, and the cathode's cells to within 96 ppm.
[Calculated patterns](validation.md#calculated-patterns-against-topas-6) compares rietx with the pattern TOPAS 6 calculated for seven inputs.

## Differences in concepts

### A name is the flag in TOPAS, and a stage is in rietx

TOPAS refines whatever carries a name or an `@`, all at once, until `chi2_convergence_criteria` is met.
rietx refines in stages.
A plan frees one group of parameters, converges, and then frees the next, in the order McCusker *et al.* (1999) recommend: background and scale, then cell and peak widths, then atoms.
`mccusker_structural` is one such plan.

A plan frees only the parameters left to it, those whose `vary` is `None`, the default.
`Refinement.set_vary(path, False)` is the equivalent of TOPAS's `!`.
It keeps a parameter at its value through every stage.
A parameter set to `vary = True` refines from the stage of the plan that frees it, and a plan that frees it at no stage is refused.

:::{admonition} Differs from TOPAS
:class: note
In TOPAS, `th2_offset ! 0` sets the zero shift and fixes it in one statement.
In rietx these are two calls: `set_values`, then `set_vary` with `False`.
:::

```text
th2_offset ! 0
```

<!-- api-doc: no-exec — a fragment of a refinement that examples/switching.py runs, with its HOLD_BLOCKED_PLAN asserted -->
```python
ref.set_values({"instrument.zero_shift": 0.0})
ref.set_vary(["instrument.zero_shift"], False)
```

A stage that tried to free a fixed parameter reports it as `HOLD_BLOCKED_PLAN`, and the fit goes on.

### Shared names are ties

TOPAS ties parameters by giving them one name, or by writing an equation.
rietx has three calls for the same jobs, `tie` taking either a source or an expression:

| TOPAS | rietx |
| --- | --- |
| one name on several sites: `beq O5_biso` | `Refinement.tie_equal` |
| an equation: `b = 2*a + 1;` | `Refinement.tie(path, source, scale=2, offset=1)` |
| a nonlinear equation in named parameters: `beq = B0 * Exp(-k/T);` | `Refinement.tie(path, expression="B0 * exp(-k/T)")`, with `B0` and `k` from `add_variable` and `T` a number |
| a named parameter: `prm w 0.1` | `Refinement.add_variable` |

The three oxygen sites of fluorapatite share one displacement parameter in TOPAS like this (lines from a file rietx wrote, with each number cut to six significant figures):

```text
site O5 x O5_x 0.324669 y O5_y 0.484848 z ! 0.25 occ O ! 1.0 beq O5_biso 0.382683
site O6 x O6_x 0.591017 y O6_y 0.468992 z ! 0.25 occ O ! 1.0 beq O5_biso 0.382683
site O7 x O7_x 0.33985 y O7_y 0.25771 z O7_z 0.0704388 occ O ! 1.0 beq O5_biso 0.382683
```

In rietx it is one call:

<!-- api-doc: no-exec — a fragment of a refinement that examples/switching.py runs and checks against the file it writes -->
```python
ref.tie_equal(["phases.0.atoms.O5.biso", "phases.0.atoms.O6.biso", "phases.0.atoms.O7.biso"])
```

The space group ties the lattice parameters in both programs.
A tie you declare never overrides a tie the symmetry sets.

### A parametric equation is a formula

TOPAS refines a series of files in one input by giving them a shared `prm` and writing each cell edge as an equation in it.
rietx writes the same thing as a joint fit with a formula equation ([Parametric refinement](../reference/parametric.md#formula-equations)).
The formula's text follows [Expressions](../reference/expressions.md), which takes python's lowercase function names.
Each line of a TOPAS parametric input has its rietx spelling:

| TOPAS | rietx |
| --- | --- |
| `#list Files T_val` and one `xdd` per file | one pattern per file, and `rx.CoordinateTable(columns={"T": [...]})` in the same order |
| `prm zero_a 4.1566` | `variables={"zero_a": rx.Parameter(value=4.1566, vary=True)}` |
| `prm !theta 125.37` | `rx.Parameter(value=125.37)`, which `vary=False` holds |
| `prm !theta_b = theta_a;` | the name `theta_a` in both formulas, which is one refined number |
| `a = zero_a + grad_a/(Exp(theta_a/T) - 1);` | `rx.ParametricEquation(name="a", target="phases.0.cell.a", basis="expression", expression="zero_a + grad_a/(exp(theta_a/T) - 1)")` |
| `Exp`, `Ln`, `Sqrt`, `ArcTan` | `exp`, `log`, `sqrt`, `atan` |
| `local dT 0` read by each phase's cell equation | `variables={"dT": rx.Parameter(value=0.0, vary=True)}` with `declare=rx.Declaration(per_pattern=["vars.dT"], parametric=...)` |
| `prm !calib = T + b*(T - 738)/369;` read by the cell equations | `rx.ParametricEquation(name="calib", target=None, basis="expression", expression="T + b*(T - 738)/369")`, declared before the formulas that name `calib` |
| `min` and `max` on a `prm` | `rx.Parameter(min=..., max=...)` |
| `for xdds { ... }`, with `existing_prm i += 1;` and `#T_val(i)` | a python loop over the files, with each file's `T` at the same row of the coordinate table |
| `#define`, `#ifdef` and `macro` | no equivalent: write out what they expand to, or a python function that builds the repeated part |
| `fn cell_fT(a0, grad, theta, te) = a0 + grad/(Exp(theta/te) - 1);` | no equivalent: write the body into each formula with the arguments substituted, or build the text with a python function |
| a phase's parameter under one name in every `xdd`, such as its `Strain_L` term or a coordinate | nothing: every pattern shares a phase's parameters unless `Declaration.per_pattern` names them, except its scale and preferred orientation, which `Declaration.shared` shares |
| `TCHZ_Peak_Type` on a phase | the phase's `gauss_strain` for the Gaussian tan²θ term U, `gauss_size` for the Gaussian 1/cos²θ term Z, `lor_strain` for the Lorentzian tanθ term X and `lor_size` for the Lorentzian 1/cosθ term Y. A phase's own V and W have no spelling, because rietx's V and W belong to the instrument. |
| `local height` and `th2_offset = -2 57.2957795 (height) Cos(Th) / Rs;` | `instrument.geometry.sample_displacement`, in mm with the same sign, one per pattern. This is TOPAS's `Specimen_Displacement` written out, and the instrument's `goniometer_radius_mm` takes the place of `Rs`. |
| `local` on a phase's parameter, such as each temperature's `beq` | `declare=rx.Declaration(per_pattern=["phases.0.atoms.La.biso"])` |
| `local` on a scale, a `bkg` term, `th2_offset` or a specimen height | nothing: each phase scale, and every parameter under `instrument.`, is one per pattern already |
| an instrument term under one name in every `xdd` | `declare=rx.Declaration(shared=["instrument.zero_shift"])` |
| `Specimen_Displacement(h_si, =h_zrp2o7;)`, one height for every phase of a pattern | nothing: every phase of a pattern reads its `instrument.geometry.sample_displacement` |
| `!` on a coordinate the site symmetry leaves free, such as `x !x_O1 0.3064` | a `PlanSpec` stage with `turn_off=["phases.2.atoms.O1.dof.*"]` (below) |
| one B per pattern for every site: `local b` and `scale_pks = Exp(-2*b/(2 D_spacing)^2);` | a formula on each site's `biso` adding a per-pattern variable `b` (below) |
| `be = b0*(1 + b1*1e-6*te + b2*1e-9*te^2);` on a monoclinic cell | a formula on `phases.0.cell.beta`, in degrees |
| `a0 (1 + ax1 (T - 273))`, a product written with a space | `a0*(1 + ax1*(T - 273))`: a name before a parenthesis reads as a function call, and the formula is refused as an unknown function |
| `range 3` of a multi-range RAW file | `rx.read_pattern(path, scan=2)`, since `scan` counts from 0 |
| `Get(r_wp)`, `Out(Get(a), ...)` and `MVW(...)` | `result.patterns[h].statistics`, the rows of `result.parameters` (a per-pattern row is `pattern.<h>.<path>`), and `result.patterns[h].qpa` |
| `val_on_continue = Val*Rand(0.99, 1.01);` | no equivalent: rietx refines once from its starting values, so a python loop over starting values repeats the fit |
| `load_save_locals` or `use_stored_values`, which start each value from the last run's | no equivalent: a joint fit starts from the values its models carry |

A formula is evaluated in radians, and `pi` is the constant.
`JointRefinement.preview_equations` evaluates every formula at its starting values before any fit.
Comparing that with the cells a TOPAS input stores checks a port line by line.

TOPAS's `scale_pks` factor exp(−2b/(2d)²) is the Debye-Waller factor on the intensity, exp(−2bs²) with s = 1/(2d).
Adding `b` to every site's B gives each reflection the same factor.
A joint fit has no `hold` yet, so a stage's `turn_off` keeps a parameter fixed.
A plan frees an equation's coefficients only where one of its stages reaches the target.
`mccusker_default` frees no coordinate and no B, so a port that refines them names them in its own stages:

```python
import rietx as rx
from rietx.schemas.plan import PlanSpec, StageSpec

lab6 = rx.Structure(phases=[rx.Phase(
    name="LaB6", space_group="P m -3 m", cell=rx.Cell.cubic(4.15689),
    atoms=[rx.Atom(label="La", species="La", x=rx.Parameter(value=0.0), y=rx.Parameter(value=0.0),
                   z=rx.Parameter(value=0.0), biso=rx.Parameter(value=0.25)),
           rx.Atom(label="B", species="B", x=rx.Parameter(value=0.1975), y=rx.Parameter(value=0.5),
                   z=rx.Parameter(value=0.5), biso=rx.Parameter(value=0.40))],
)])
temperatures = [300.0, 450.0, 600.0, 750.0, 900.0]
instruments = [rx.Instrument.debye_scherrer(wavelength=0.4139) for _ in temperatures]

overall_b = [
    rx.ParametricEquation(name="b_la", target="phases.0.atoms.La.biso", basis="expression",
                          expression="0.25 + b"),
    rx.ParametricEquation(name="b_b", target="phases.0.atoms.B.biso", basis="expression",
                          expression="0.40 + b"),
]
joint = rx.JointRefinement(
    lab6, instruments, coordinates=rx.CoordinateTable(columns={"T": temperatures}),
    variables={"b": rx.Parameter(value=0.0, vary=True, min=-1.0, max=10.0)},
    declare=rx.Declaration(parametric=overall_b, per_pattern=["vars.b"]))
plan = PlanSpec(stages=[
    StageSpec(name="scale_bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
    StageSpec(name="cell", turn_on=["phases.*.cell.*", "instrument.zero_shift"]),
    StageSpec(name="atoms", turn_on=["phases.*.atoms.*.dof.*", "phases.*.atoms.*.biso"],
              turn_off=["phases.0.atoms.B.dof.*"]),
])
print([row.path for row in joint.parameters() if row.path.endswith("vars.b")])
```

```text
['pattern.0.vars.b', 'pattern.1.vars.b', 'pattern.2.vars.b', 'pattern.3.vars.b', 'pattern.4.vars.b']
```

`joint.fit(patterns, plan=plan)` then refines one `b` per pattern and keeps the boron coordinate where it started.

A `penalty` is an `ExpressionRestraint` ([How to restrain a formula](../guides/restrain.md#restrain-a-formula)), in a single fit and in a joint one.
TOPAS adds the equation to χ² as written, and rietx squares its row.
So `penalty = ((a - 7.30)/0.002)^2;` becomes `expression="a"`, `target=7.30` and `sigma=0.002`, with `paths={"a": "phases.0.cell.a"}`.
A one-sided `penalty = If(a > 3.6215, ((a - 3.6215)/0.000001)^2, 0);` becomes `expression="max(0, a - 3.6215)"` and `sigma=0.000001`, with the same `paths`.
To limit one parameter, its own `max` is a hard limit and needs no `sigma` ([How to set limits on a parameter](../guides/limit.md#guide-limit)).
Take the square out: a formula that keeps it is squared a second time, and no warning says so.
TOPAS also scales its penalties against the data unless `pen_weight = 1;` fixes that, and rietx's `sigma` is never rescaled.

Two things a TOPAS input does have no rietx spelling yet:

- A command that holds, ties or sets a joint fit's parameters. `hold`, `tie` and `set_values` take a single refinement only. The `turn_off` stage above holds, and one formula variable read by several targets ties them.
- `fit_obj`, a term added to the calculated pattern.

An equation over a reflection, such as `th2_offset` written in `Xo` or `lor_fwhm` written in `H` and `Th`, is a peak equation (next section).

### Peak equations

TOPAS writes an equation on a peak with a keyword at the level it acts on.
rietx declares it as a `PeakEquation` on `Phase.peak_equations`, or on `Instrument.peak_equations` for a position term the whole pattern shares.
[How to write a peak's width or position as an equation](../guides/peak_equation.md) runs one.

| TOPAS | rietx target | Note |
|---|---|---|
| `lor_fwhm` | `lor_fwhm` | the same FWHM in degrees 2θ |
| `gauss_fwhm` | `gauss_fwhm` | added in quadrature, as two Gaussian widths combine |
| `th2_offset` in a `str` | `shift` on the phase | |
| `th2_offset` at the pattern level | `shift` on the instrument | reads `theta` and `two_theta` only |
| `scale_pks` | `intensity_factor` | |
| TCHZ `pv_fwhm`'s U, V and W per phase | `gauss_fwhm_squared` | `u*tan(theta)^2 + v*tan(theta) + w`, signed; Z below |

`TCHZ_Peak_Type`'s fourth value slot adds z/cos²θ to Γ<sub>G</sub>².
Since 1/cos²θ is 1 + tan²θ, that term repeats u and w exactly.
Hold z at the input's value, or u, w and z come back with no esd (`COVARIANCE_DIRECTION_DISCARDED`).
Check too that the stored values give a positive Γ<sub>G</sub>² across the fitted range.
A Gaussian term below the floor at every reflection has no gradient, so its coefficients never move (`PEAK_WIDTH_NOT_POSITIVE`).
Raise the seeded w until Γ<sub>G</sub>² is above zero across the range.
How TOPAS itself treats a negative Γ<sub>G</sub>² is not documented, so its refined values need not carry over.
The silicon phase of Durham TOPAS tutorial 9.5 stores such a set: its w is +0.016 deg², and its z of −0.022 takes Γ<sub>G</sub>² below zero.

The names differ as well.

| TOPAS | rietx |
|---|---|
| `H`, `K`, `L` | `h`, `k`, `l` |
| `M` | `m` |
| `D_spacing` | `d` |
| `Th` (radians) | `theta` (radians) |
| `Xo` | `two_theta` (degrees, before the phase's own shift) |
| `Lam` (Å) | `wavelength` (Å, the emission line the peak is drawn at), on a phase's equation only |
| `If(L==0, a, b)` | `if(l == 0, a, b)` |
| `Max(x, 0)` | `max(x, 0)` |

rietx refuses an equation that gives two symmetry images of one reflection different values, and TOPAS does not.
A port of `If(L==0, ...)` to a cubic phase meets that refusal, and `orbit_mean(...)` or a symmetric condition is the way through.
A condition reads `h`, `k`, `l` and `m` only, where TOPAS lets it read anything.
`spherical_harmonics_hkl` is a sum of `harmonic(l, n)` terms.
rietx's harmonics are the texture's symmetrised ones, normalised as in {eq}`corr-sh`, so a port converts TOPAS's coefficients to that normalisation.

### Coordinates are refined along the symmetry directions

TOPAS flags each of `x`, `y` and `z`.
rietx refines one `dof` for each direction the site symmetry allows, and the coordinates follow from them.
Fluorapatite's O7 is on a general position, so it has three, as `phases.0.atoms.O7.dof.0` to `phases.0.atoms.O7.dof.2`.
Flagging `z` on its own frees all three.
An atom on a mirror plane has two directions, and one on a three-fold axis has one.
The [parameterisation chapter](../theory/parameterisation.md#site-symmetry-degrees-of-freedom) derives the directions.

### A Z-matrix body refines its internals

TOPAS refines every `z_matrix` parameter of a rigid body.
In rietx a body built from a Z-matrix does too: `RigidBody.zmatrix` lists one `ZLine` per atom, and each line's `r` (Å), `angle` and `dihedral` (degrees) is a parameter with an esd.
Build one with `rietx.crystallography.bodies.add_body` and its `zmatrix` keyword, or over atoms already placed with `rietx.crystallography.bodies.zmatrix_body_from_atoms`, whose spanning tree you declare.
The template is measured from a point frozen when the body is declared, so a stretched bond moves only the atoms it reaches.
A dihedral is kept in (−180°, 180°], and a series compares the ones in `SeriesResult.dihedral_paths` modulo 360°.

### The peak shape is the instrument plus the sample

TOPAS offers many peak types and macros, and its fundamental-parameters approach builds the shape from the instrument's dimensions.
rietx offers a pseudo-Voigt (TCHZ) and a true Voigt, and it has neither a Pearson VII nor a fundamental-parameters shape.
On LaB6 at APS 11-BM, TOPAS's Pearson VII reached Rwp 0.0810 and rietx's pseudo-Voigt 0.1687.
The [validation page](validation.md#lab6-and-cbn-against-topas) gives the cause and what it did to the phase fractions.

rietx separates the instrument's width from the sample's.
The instrument carries Caglioti U, V and W and the Lorentzian X and Y.
Each phase carries its own size and strain terms, which add to the instrument's.
Calibrate the instrument on a standard with its certified cell held, save it, and load it for each sample.
The `instrument_calibrate` and `sample_refine` plans do the two halves.
[About parameters](../concepts/parameters.md#instrument-and-specimen) explains the split.

TOPAS's `CS_L` and `Strain_L` macros state a size and a strain.
rietx reads neither from a file, and says so when it meets one.
`gauss_size`, `lor_size`, `gauss_strain` and `lor_strain` are the terms to set by hand.
TOPAS's `Strain_L(e)` adds a Lorentzian FWHM e·tanθ, so `lor_strain` is e.
Its `Strain_G(e)` adds a Gaussian FWHM e·tanθ, and rietx states the Gaussian FWHM², so `gauss_strain` is e².

### The scale is not TOPAS's scale

A rietx phase scale and a TOPAS scale differ by a convention.
For X-rays TOPAS's value is rietx's times K, the polarisation constant, because `LP_Factor` states its own.
TOPAS also multiplies the pattern by the `la` of its emission lines, where rietx gives the first line weight 1.
For constant-wavelength neutrons it is 100 times rietx's, because TOPAS states |F|² in barn and rietx in fm².
The neutron constant was measured against TOPAS 6.
`write_topas_inp(..., scale="topas")` and `to_structure(scale="rietx")` convert, and a file that states neither radiation is refused rather than guessed.

### An esd carries a correlation factor

rietx multiplies every esd by the Bérar-Lelann factor for serially correlated residuals.
The TOPAS Technical Reference (Version 9) describes no such factor for `do_errors` or `bootstrap_errors`.
So compare a TOPAS esd with `RefinedParameter.stderr_uncorrected`, which is rietx's esd without the factor.
[Esds and intervals](../theory/esds.md#esds-and-the-bérar-lelann-inflation) says why rietx applies it and how large it gets.

### Rwp is for looking, and the report is for judging

TOPAS reports `r_wp` and `gof` as the figures of merit.
rietx reports them too, as `result.statistics.rwp` and `result.statistics.gof`.
It does not use an Rwp comparison as evidence for a correction, because some corrections cannot move it and one moves it the wrong way when it is right.
The [report](../concepts/report.md) says where the pattern is misfit and what the misfit looks like, and the diagnostics name a parameter on a bound or two the data cannot separate.

## Moving a file across

### Reading an `.inp`

`read_project_model` opens a TOPAS `.inp` by its content, whatever its extension.
The reader parses the file's refine flags and keeps them on `model.stated`, each phase's and each site's under `vary`.
The structure it builds leaves every parameter to the plan (`vary=None`).
`apply_ties` then sets each parameter the file refines to refine, and declares the file's ties:

<!-- api-doc: no-exec — needs a refined.inp on disk; examples/switching.py writes one, runs this and asserts the output -->
```python
import rietx as rx
from rietx.io.projects.topas_ties import TopasConstraints, apply_ties

model = rx.read_project_model("refined.inp")
cons = TopasConstraints()
structure = model.to_structure(scale="rietx", constraints=cons)
instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
ref = rx.Refinement(structure, instrument)
apply_ties(ref, cons)
```

```text
>>> model.format.name
'topas_inp'
>>> model.stated.data_files
['refined.xye']
>>> model.stated.background_terms, model.stated.background_refined
(6, True)
>>> model.stated.phases[0].vary
{'a': True, 'b': True, 'c': True, 'al': False, 'be': False, 'ga': False, 'scale': True}
>>> [r.path for r in ref.parameters() if r.free][:4]
['phases.0.cell.a', 'phases.0.cell.c', 'phases.0.scale', 'phases.0.atoms.Ca1.dof.0']
```

The reader builds a `Structure` alone.
The wavelength, the emission lines, the background terms and the data file it finds are on `model.stated`, so you can build the `Instrument` to match.
`model.stated.coverage` lists what the file states and the import does not carry:

```pycon
>>> model.stated.coverage.summary()
'peak profile (Finger_et_al, peak_type, pv_fwhm, pv_lor) [fluorapatite]; 2θ corrections (th2_offset); weighting (weighting)'
```

rietx fits its own peak shape and zero shift, and weights by the data file's esds, so nothing is owed here.
Both calls that read a file also take a `diagnostics=` list.
`TOPAS_FEATURES_NOT_IMPORTED` warns there of a construct whose loss changes a fraction, a displacement, an occupancy or a coordinate, such as a texture or an absorption correction.

A construct the reader cannot carry without misrepresenting the file is refused by name.
A rigid body, `occ_merge`, a stacking-fault phase and a time-of-flight dataset are refused, because the numbers read back fine and the model would be wrong.
An equation the reader cannot evaluate, such as one with an `If`, needs its value in the file.
Run the file in TOPAS with `: 0` after the equation and read the output file, or write the value in place of the equation.
A file that still holds the bare `: 0` is refused, naming the line and the equation ([Equations and `existing_prm`](../reference/foreign-files.md#equations-and-existing_prm)).
[Names in other programs](../reference/foreign-names.md) maps each rietx parameter to its TOPAS name and gives the unit conversions.

### Porting an input that does not read

A parametric input usually does not read.
`read_project_model` raises `rietx.io.projects.topas.TopasInpError`, a `ValueError`, naming the first construct it cannot place.
In the Durham TOPAS tutorials, both parametric inputs of the WO₃ ramp stop at their `for xdds` loop.
The ZrP₂O₇ ramp's input stops at a site whose coordinates are written as macro calls, `B1(!xAl1,0.0000,0.0000)`.
The error names one construct and stops there, so it does not list what else the file uses.

These steps port such an input:

1. Call `rx.read_project_model(path, diagnostics=[])`.
   If it returns, `model.stated.coverage` lists what the import left out, and `TOPAS_FEATURES_NOT_IMPORTED` names what of it changes the numbers.
   The ZrMo₂O₈ ramp's input reads this way, as the first of its 68 runs, and `TOPAS_FIRST_RUN_READ` says so.
2. If it raises, port from the input's text.
   Expand the macros and the loops first.
   `#list`, `#define`, `#ifdef` and `macro` act on the text, and `for xdds` repeats its body.
   TOPAS writes the input with every macro expanded to `TOPAS.LOG` when it runs, so read that file where TOPAS is at hand.
   By hand, each `#list` row is one pattern and one row of the `rx.CoordinateTable`.
   A `#define` decides which `#ifdef` branch is live, and a macro call is its body with the arguments substituted.
   `for xdds { ... }` is its body once per `xdd`.
3. Translate each line with the table in [A parametric equation is a formula](#a-parametric-equation-is-a-formula) and with [Names in other programs](../reference/foreign-names.md).
   A construct in the list under that table has no rietx spelling yet.
4. Call `JointRefinement.preview_equations` before fitting.
   It evaluates every formula at its starting values, so compare its cells with the ones the input states.
5. Fit, and compare a refined value the input states, such as a lattice parameter, with rietx's in ppm, with both esds beside it.
   Two programs can differ by more than either esd.
   Rwp is a weaker check, because the two programs' peak shapes differ ([The peak shape is the instrument plus the sample](#the-peak-shape-is-the-instrument-plus-the-sample)).

### Writing an `.inp`

`write_topas_inp` writes a file TOPAS runs as it stands.
After a fit, pass the refinement as `free=` so that the file states the refined set and the ties, since a plan leaves the structure's own flags as the input had them:

<!-- api-doc: no-exec — needs a fitted Refinement and writes a file; examples/switching.py runs it -->
```python
rx.write_topas_inp(ref.fitted_structure, "refined.inp", free=ref, scale="topas",
                   instrument=ref.fitted_instrument, pattern=data)
```

The file names each free parameter after its path, which in TOPAS is also its refine flag.
This file comes from the refinement above that held the zero shift at 0.
It holds the zero shift with `!`, and states the specimen displacement that took its place as an equation in `th2_offset`.
The held zero also moves the cell: the same fit with the zero free gives a = 9.37228 Å, 110 ppm lower.
These lines are an excerpt, with each number cut to six significant figures:

```text
prm geom_sample_displacement 0.0632315
xdd "refined.xye" xye_format
  weighting = 1 / SigmaYobs^2;
  bkg @ 154.768 -172.223 123.709 -71.999 35.2485 -15.3093
  th2_offset ! 0
  th2_offset = -2*Rad*(geom_sample_displacement)*Cos(Th)/217.5;
str
  scale p0_scale 0.000470091 min 0
  a p0_cell_a 9.37331
  b p0_cell_a 9.37331
```

The data go beside it as `refined.xye`, with the esd rietx weights by.
rietx's calculated pattern matched TOPAS 6's to within 0.26 % of the largest intensity on four whole inputs.
TOPAS integrates whole Lorentzian tails and rietx's windows keep 98 % of a peak's area.

## Where the two codes name the same thing differently

| TOPAS | rietx |
| --- | --- |
| `xdd` | `rx.read_pattern` |
| `lam`, `la`, `lo`, `lh` | `instrument.source.lines.*` |
| `bkg` with n terms | `BackgroundChebyshev` with n terms |
| `th2_offset` | `instrument.zero_shift`, `instrument.geometry.sample_displacement` |
| `Zero_Error` | `instrument.zero_shift`, with the same sign |
| `Specimen_Displacement`, `Radius(Rs)` | `instrument.geometry.sample_displacement` in mm with the same sign, and `goniometer_radius_mm` = `Rs` |
| `LP_Factor(c)` | `instrument.polarization` = 1/(1 + cos² c) |
| a capillary | `rx.Instrument.debye_scherrer` |
| `Finger_et_al` | `instrument.geometry.axial_sl`, `axial_hl` |
| `circles_conv` | `axial_hl` tied to `axial_sl` (below) |
| `exp_conv_const` | an instrument peak equation with target `tail_extent` ({ref}`sec-prof-tail`) |
| `scale` | `phases.*.scale` |
| `beq` | `phases.*.atoms.*.biso` |
| `r_wp`, `gof` | `RefinementResult.statistics` |

`read_project_model` builds no `Instrument`, so the instrument rows are where an input's instrument goes.
Where the input has a `TCHZ_Peak_Type`, [`topas.to_instrument`](../reference/instrument-files.md#a-topas-tchz-profile) reads its widths, radius, emission lines and `LP_Factor` into one.
The signs of `Zero_Error` and `Specimen_Displacement` and the `LP_Factor` relation were measured against TOPAS's output (issue #661).
The `bkg` basis was not compared with TOPAS's, so give `BackgroundChebyshev` the file's number of terms (its default is 4) and check the fit.

rietx has no `circles_conv` of its own, because the Finger-Cox-Jephcoat model with equal apertures draws the same shape.
Where the extent is written as −½·(180/π)·(A/R)²/tan 2θ, set S/L = H/L = A/(2R).
For A = 12 mm and R = 200 mm both are 0.03.
Start them there, and tie one to the other so that a single width refines:

<!-- api-doc: no-exec — one line on a Refinement the reader already has -->
```python
ref.tie("instrument.geometry.axial_hl", "instrument.geometry.axial_sl")
```

On calculated peaks between 25° and 140° 2θ, with both ratios at 0.036, the two shapes agree to 0.06 % of the peak height.
