# An equation fitted to a trajectory

This page gives `rietx.fit_trajectory`, which fits an equation to one parameter's trajectory after a series: what it takes, which chain it reads, the points it leaves out and the result it returns. A declaration refined across the patterns at once is on [Parametric refinement](parametric.md).

`rietx.fit_trajectory(series, path, expression, variables)` fits an equation to one parameter's trajectory, weighted by its esds, and returns a `TrajectoryFit`.
It is the kind of fit GSAS-II makes to its sequential table: the equation is fitted after the series, to the points the series kept ([the equation guide](../guides/equation.md#fit-the-equation-to-the-series-trajectory)).

`expression` is text in the [expression grammar](expressions.md) for the value of `path` at each pattern.
Its free names are the keys of `variables`, each an `rx.Parameter` whose `value` is the start and `min` and `max` its bounds, and the coordinates.
`vary=True` fits a variable. One whose `vary` is `False` or not set is held at its `value`. `refine_joint` with no plan does the same, but a plan there fits a variable that is not set, so set it before passing the same `variables` to both.
`coordinates=` takes the `rx.CoordinateTable` that `refine_joint` takes, one row per pattern of the series in the order passed. A table of another length is refused, unless it is longer and the chain was cancelled, where the rows of the patterns never reached are not read.
Without it the series axis, `SeriesResult.x`, is the one coordinate, and the expression calls it `x`.
`path` is any name `SeriesResult.resolve_trajectory` takes, `qpa.<phase>` included.
A step path (`SeriesResult.relative_paths`) is refused, since its values are displacements from where each fit began, and so is an angle path (`SeriesResult.angle_paths` and `SeriesResult.dihedral_paths`), whose values wrap at a turn.
The values of a `qpa.<phase>` trajectory run from 0 to 100, not 0 to 1, so an equation written for a fraction needs a factor of 100.
Where a phase in the model gets a fraction in some of the fitted points and none in others, those points are fractions of different sets of phases.
The fit is still made, and `TrajectoryFit.basis_changes` is `True` and `print(fit)` says so.
It is [`QPATrajectory.basis_changes`](series.md) read over the fitted points only, and `None` for a path that is no fraction.
Like it, it does not see a phase left out of a pattern's model altogether, as a `prepare=` hook can do.

Under `direction="both"` you name the chain: `chain="forward"`, or `chain="backward"` for `SeriesResult.backward`.
The gap between the two is path dependence, which `SeriesResult.direction_gaps` reports and nothing resolves, so the fit does not pick one.
A one-way series has only the chain it ran, and asking for the other raises.

Some points are left out, and `TrajectoryFit.skipped` names each as a `TrajectorySkip`, with `TrajectorySkip.position`, `TrajectorySkip.label` and `TrajectorySkip.reason`.
The reason `"quarantined"` is a pattern the chain [quarantined](series.md#quarantine), which joins no median either.
The reason `"background_only"` is a pattern the chain stepped over without calling it a failure, since no attempt fitted it better than its background alone (`SeriesEntry.carried` is `False`). A blank frame is one, and so is a frame whose only phase has gone, or whose start is too far off.
A pattern that has no value for the path is no point of the trajectory, so it is not listed. On a blank frame a Rietveld fit can hold the cell, which then has no row there.
The reason `"no_value"` is a point whose value is not finite, and `"no_esd"` a point with no positive, finite esd, which has no weight.
On `magnetic.<site>` the esd is withheld where the moment is not supported, so those points are left out as `"no_esd"`; the moment's own parameter path keeps each one that was refined.
A pattern whose fit stopped at its iteration limit is not quarantined, and its point is fitted like any other.
`TrajectoryFit.status` gives each fitted point's `SeriesEntry.status`, and `print(fit)` counts the points that did not converge.

An equation that is not finite at its start, or whose derivative stops being finite on the way, raises and names the pattern, its coordinates and the variable.
So does one that doesn't change with a free variable at its start, as `a*b*x` with both at 0, since the fit has no slope to follow there.
On the default axis the first index is 0, where `x^n` with `n` free has no finite derivative, so give such an equation a coordinate that starts above 0.

| Field | Meaning |
| --- | --- |
| `TrajectoryFit.path`, `TrajectoryFit.expression` | what was fitted, as given |
| `TrajectoryFit.chain` | the chain read, `"forward"` or `"backward"` |
| `TrajectoryFit.series_direction` | the series' own `direction` |
| `TrajectoryFit.variables` | one `TrajectoryVariable` per variable, in the order given |
| `TrajectoryFit.covariance` | over the varied variables, scaled as `TrajectoryVariable.esd` is; `None` with no degree of freedom, or where a direction is undetermined |
| `TrajectoryFit.chi2`, `TrajectoryFit.dof`, `TrajectoryFit.reduced_chi2` | Σ((value − fitted)/esd)², the points less the varied variables, and their ratio (`None` at no degree of freedom) |
| `TrajectoryFit.positions`, `TrajectoryFit.n_points` | which entries of the chain were fitted, by position, and how many |
| `TrajectoryFit.fitted` | the equation at each of those points |
| `TrajectoryFit.status` | each of those points' fit status |
| `TrajectoryFit.basis_changes` | for `qpa.<phase>`, whether those points are fractions of different sets of phases; `None` for any other path |
| `TrajectoryFit.converged`, `TrajectoryFit.message` | whether the solver converged, and why it stopped |

A `TrajectoryVariable` carries `TrajectoryVariable.name`, `TrajectoryVariable.value` and `TrajectoryVariable.vary`.
`TrajectoryVariable.esd` is √(χ²/ν · (JᵀWJ)⁻¹), scaled as a refined esd is, so a scatter wider than the points' own esds widens it.
Bérar and Lelann's factor, which each pattern's own esds carry for its correlated residuals, is not applied, since the points are separate fits.
`TrajectoryVariable.esd_unscaled` is √((JᵀWJ)⁻¹), the reading of someone who trusts each pattern's esd as it stands.
They differ by √(χ²/ν), and neither is chosen for you.
Both are `None` on a held variable, and on one the trajectory does not move, alone or only together with another, as `a` and `b` in `a + b + k*T`.
`TrajectoryVariable.at_bound` is `None` on every variable for now.
The package's bound test asks whether a limit carried load, not whether a value sits near one, and this fit does not make that test yet.
A variable that ends on its own `min` or `max` keeps marginal esds, as a refined parameter does.

The result is a fit to the trajectory, not to the patterns.
Each point's esd is conditional on the rest of its own pattern's fit, and a chain's values depend on the direction it walked, which is why the result names the chain.
`print(fit)` leads with both.
