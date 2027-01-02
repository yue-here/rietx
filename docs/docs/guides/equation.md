(guide-equation)=
# How to refine a cell edge as a function of temperature

Declare the equation with `rietx.ParametricEquation`, give each pattern's temperature in a `rietx.CoordinateTable`, and pass both to `rietx.refine_joint`, which refines the equation's coefficients against every pattern at once.

This is parametric refinement {cite}`stinton2007`.
All the patterns share one residual, as in a joint fit, and the refined parameters are the coefficients of the equation.

## Declare the equation and fit

This fits a straight line a(T) = a₀ + a₁(T − T<sub>ref</sub>) to the seven synthetic LaB6 patterns of [How to fit a temperature series](series.md), whose true cell edge grows by 0.05 % per 100 K:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/equation.py -->
```text
[1] 4.1628327014 +/- 1.6e-06 Å
[T] 0.0000207819 +/- 8.2e-09 Å/K
form rejected: False (statistic 9.3, cut 11.1)
```

Each term in `terms` is a list of coordinate names: `[]` is the intercept, `["T"]` is linear in T, and `["T", "T"]` would add T².
rietx centres each coordinate on the middle of its range, here 600 K.
So `[1]` is a at 600 K, and the correlation between the intercept and the slope is 0.001.
The true slope is 2.0783 × 10⁻⁵ Å/K, 0.1 esd from the fitted one.

Read the coefficients from `result.parametric`.
The coefficient rows in `result.parameters` are per unit of the centred and scaled temperature, so their numbers differ.
Each pattern's own value of the cell edge is in `result.parameters` as `pattern.<k>.phases.0.cell.a`, with an esd propagated from the coefficients.

`refine_joint` takes one instrument per pattern.
By default each pattern keeps its own zero shift, peak widths, background and scale.
If nothing about the mount changed between patterns, share those parameters by passing `declare=rx.Declaration(shared=[...], parametric=[...])`.
On a ten-pattern synthetic ramp, sharing the zero shift and the profile reduced the slope's esd 2.6 times.

## Check the declared form

The esds assume the equation is the right shape.
After the fit, rietx tests the declared form against freeing the cell edge in every pattern, which costs one Jacobian evaluation and no refit.
`statistic` is the fall in χ² the freed lattice parameters would give, in units of χ²/ν, and `cut` is the 95 % point of χ² for that many extra parameters.
With one equation the test has one reading, `form.tied`.
With several, `form.others_freed` frees the other equations' targets too, and `form.rejected` is that reading's verdict.

To show a rejection, the script fits a second ramp whose true cell edge bows 9.4 × 10⁻⁵ Å below the line at 600 K:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: bowed start"
:end-before: "# guide: bowed end"
```

<!-- output of examples/guides/equation.py -->
```text
form rejected: True (statistic 498.3, cut 11.1)
['PARAMETRIC_FORM_REJECTED']
```

When the form is rejected, do not quote the coefficients or their esds.
Add the next term (`["T", "T"]`) and fit again, or narrow the equation to the patterns where it holds with `patterns=`.
Fit the same patterns as a series too, and plot the declared line over its trajectory, because the series shows where the data bend.
If each added term is rejected as well, the range may cross a transition, or the setup may have drifted between patterns by more than their esds.
Then quote the series' trajectory.

The test sees the form only where each pattern measures the target.
A pattern that cannot see the phase adds nothing to the statistic, and `PARAMETRIC_TARGET_UNSEEN` names it.

## Evaluate the equation at any temperature

`result.parametric_value` evaluates the equation at any coordinate, with an esd from the coefficients' covariance:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: value start"
:end-before: "# guide: value end"
```

<!-- output of examples/guides/equation.py -->
```text
a: phases.0.cell.a at T=293 = 4.1564526(30) Å (extrapolating in T; form not rejected)
```

293 K lies below the fitted range of 300-900 K, so the line says it is extrapolating.

## Check that every coefficient refined

A coefficient refines only where a stage frees it.
A row of `result.parametric` with `vary` False did not refine, so its esd is `None` and its value is the one it started from.
An esd of `None` alone does not say this, because a freed coefficient the data cannot see has none either.
Two declarations leave a coefficient at its start.

A formula equation's variable stays fixed when it is declared with `vary=False`.
This writes the same line as a formula and fixes the slope at 0:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: held start"
:end-before: "# guide: held end"
```

<!-- output of examples/guides/equation.py -->
```text
Rwp 0.568 against 0.041 with the slope free
slope 0.0 +/- None
['PARAMETRIC_FORM_REJECTED']
```

With the slope fixed at 0, every pattern has the same lattice parameter.
The form test then rejects the line.
The row of `vars.a1` has `vary` False, so check that before changing the formula.
[Formula equations](../reference/parametric.md#formula-equations) says which stage frees a variable.

A plan also frees an equation's coefficients only where one of its stages reaches the target.
`mccusker_default` reaches the scales, the background, the zero shift or specimen displacement, the cell and the peak widths.
This adds a line on La's B to the cell line and fits under that plan:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: reach start"
:end-before: "# guide: reach end"
```

<!-- output of examples/guides/equation.py -->
```text
a [1] 4.16283 +/- 1.6e-06
a [T] 2.07819e-05 +/- 8.2e-09
b [1] 0.4 +/- None
b [T] 0 +/- None
['VARIABLE_NOT_FREED']
```

The cell line refines and the B line keeps its starting values.
[`VARIABLE_NOT_FREED`](../reference/diagnostics-series.md#variable_not_freed) names the equation `b` and its two coefficients, and `result.parameters` has no row for them.
`mccusker_structural` adds the coordinates and B.
An equation on any other kind of target needs a `PlanSpec` stage that names it ([Targets](../reference/parametric.md#targets)).

## Fit the equation to the series trajectory

The other route is GSAS-II's: run the patterns as a series, then fit the equation to the trajectory it gives, weighted by each point's esd.
`rx.fit_trajectory` takes the series, the path, the equation as [text](../reference/expressions.md), its variables, and the same coordinate table:

```{literalinclude} ../../../examples/guides/equation.py
:language: python
:start-after: "# guide: trajectory start"
:end-before: "# guide: trajectory end"
```

<!-- output of examples/guides/equation.py -->
```text
phases.0.cell.a = a0 + k*(T - 600), fitted to the forward chain's trajectory (7 points)
  χ² 7.241 on 5 dof, χ²/ν 1.45
  a0 = 4.1628329(20) (unscaled ± 1.6e-06)
  k = 0.0000207816(99) (unscaled ± 8.2e-09)
```

`a0` is the lattice parameter a at 600 K and `k` the slope, the two numbers the declared line gave above.
They lie 0.11 and 0.04 of the declared line's esds from its values.

Each variable carries two esds, and rietx does not choose between them: the printout's parenthesis is the scaled one and the unscaled one follows it.
`esd` is scaled by χ²/ν, as every esd rietx refines is, so it widens when the points scatter more than their esds say.
`esd_unscaled` trusts each pattern's esd as it stands, and here it is the declared line's esd to two figures.
With seven points χ²/ν has five degrees of freedom, so the scaled esd moves with the noise: over twenty noise seeds of this ramp it ran from 0.35 to 1.28 times the declared line's, while the unscaled one stayed within 1 % of it, and the two lines never differed by more than 0.07 of their combined esds.

The result says which chain it read, because a chain's values depend on the direction it walked.
A series run with `direction="both"` takes `chain="forward"` or `chain="backward"`, since the gap between the two is the path dependence the series measures.
A pattern the series quarantined is left out, as is one it stepped over because the fit was no better than the background alone (a blank frame), and a point with no esd. `fit.skipped` names each one and why. A pattern with no value for the path, such as a blank frame whose cell was held, is no point and is not listed.

A GSAS-II project's stored equations read straight into this call.
`rx.read_gsas2_gpx` puts each on `model.sequential_equations`, with its text rewritten in rietx's grammar and its variables as `rx.Parameter`s ([Switching from GSAS-II](../switching/gsas2.md#a-parametric-equation-is-fitted-with-the-patterns)).

## When to declare an equation instead of fitting a series

The figures in this section come from synthetic LaB6 ramps of ten patterns at 300-1200 K, each fitted over twenty noise seeds.

- When every pattern measures the parameter well on its own, the declared line and a straight line through the series' trajectory agree to 0.0012 esd, with esds within 2 %.
  The declaration then gives the coefficients and their esds from one fit, and no extra precision.
- When a phase fades out and the series holds its cell on the faint patterns, the declared line still uses what those patterns carry.
  Its slope scattered 0.72 times as much over the seeds as a line through the points the series kept, about two standard errors from no gain at twenty seeds.
- When the true form is not the declared one, the esds are wrong.
  Fitted as a line to a cell that in truth curved, the truth lay within two esds of the line in 3 % of cases at the faint patterns.

The full script is `examples/guides/equation.py`.

## See also

- [How to fit a temperature series](series.md) gives the trajectory to plot the equation over.
- {ref}`par-parametric-section` in the Theory tab gives the equation and the form test's statistic.
