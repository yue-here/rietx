(guide-scan)=
# How to scan one parameter of a joint fit

Fix the parameter with `JointRefinement.set_vary`, set it to each grid value in turn with `JointRefinement.set_values`, and restart the rest from one answer with `JointRefinement.refit`.

A scan shows the shape of χ² along one parameter: where its minimum is, how fast it rises, and whether it rises the same on both sides.
It is worth its cost for a parameter that is poorly determined for a physical reason, such as an antisite fraction between two elements whose scattering lengths barely differ.
An esd comes from the curvature at the answer alone, and a scan checks that curvature against the data.
For the range alone, call `JointRefinement.profile_interval` ([How to quote a parameter that ended on its bound](interval.md#profile-a-joint-fit)).

## Fit, then refit

The data are the synthetic X-ray and neutron patterns of corundum from [the joint guide](joint.md).

```{literalinclude} ../../../examples/guides/scan.py
:language: python
:start-after: "# guide: start"
:end-before: "# guide: end"
```

<!-- output of examples/guides/scan.py -->
```text
B(O) = 0.333(17) Å²
```

Take the answer from a `refit`, so that it and every grid point are solved on the same peak windows.
The last stage of this fit moved the neutron peaks by 300 ppm of λ inside windows placed before the move.
The `refit` placed the windows again, and moved one peak-width parameter by 0.28 esd.

## Scan the row

```{literalinclude} ../../../examples/guides/scan.py
:language: python
:start-after: "# guide: scan start"
:end-before: "# guide: scan end"
```

`refit` with `result=best` puts every other parameter back to the answer, so one grid point never seeds the next.
It leaves alone a row you have both set and fixed.
It fits each scan over the 2θ range the result records.
Pass `tof_limits` to each `refit` if a time-of-flight bank was cut, because the result does not record a bank's range.

Name the row as `JointRefinement.parameters()` prints it.
A shared path moves in every pattern, and a `pattern.{h}.` path moves in one pattern only, a different experiment.
A row that follows another cannot be set, and the refusal names the row to scan instead: an atom's `phases.0.atoms.Al.z` follows `phases.0.atoms.Al.dof.0`.

## Read the curve

`Statistics.chi2` is the reduced χ², so multiply it back up before you compare two fits.
An esd is the distance over which χ² rises by χ²<sub>red</sub> × f², with f the fit's `Statistics.esd_inflation`, so this prints each rise in that unit:

```{literalinclude} ../../../examples/guides/scan.py
:language: python
:start-after: "# guide: read start"
:end-before: "# guide: read end"
```

<!-- output of examples/guides/scan.py -->
```text
B(O) = 0.2981 Å²  rise 3.86
B(O) = 0.3155 Å²  rise 1.00
B(O) = 0.3330 Å²  rise 0.00
B(O) = 0.3504 Å²  rise 0.97
B(O) = 0.3678 Å²  rise 3.99
```

The value is where the curve is lowest, and the 1σ range is where the rise is below 1.
On a parabola the rise is 1 at one esd and 4 at two.
This curve is close to one, so the esd of B(O) describes the data well.
If a curve rises faster on one side, quote the range from `JointRefinement.profile_interval` instead of the esd.

The pooled χ² counts every pattern at weight 1.
For a fit with `weights`, build the curve and its unit from `RefinementResult.patterns` instead: sum `PatternResult.weight` times each pattern's own whole χ².

A scan measures only the range it covered, and a coarse grid can step over a narrow minimum.
Use a finer grid near the minimum before you quote a number.

## Put the fit back

The scan leaves the joint fit at its last grid point with the row fixed.
Give the row back to the plan and restart from the answer:

```{literalinclude} ../../../examples/guides/scan.py
:language: python
:start-after: "# guide: back start"
:end-before: "# guide: back end"
```

Pass `True` instead of `None` if you had set the row to refine.

## On a single fit

`Refinement.profile_interval` runs refits like these and returns the interval ([How to quote a parameter that ended on its bound](interval.md)).
For a grid of your own, branch at the answer for each point ([How to branch a refinement, compare the branches and roll back](branch.md)), call `Refinement.set_values` and `Refinement.set_vary(path, False)`, then `Refinement.fit`.
Each step is a history node, so the whole scan is recoverable.
On a time-of-flight bank each `fit` lists its own lines past the end of the data ([Lines past the end of a bank](../reference/history.md#lines-past-the-end-of-a-bank)), so your curve and its minimum can differ from the fit's.
`Refinement.profile_interval` and `JointRefinement.refit` keep the fit's lines.

The full script is `examples/guides/scan.py`.

## See also

- [Steering a joint fit](../reference/joint.md#steering-a-joint-fit) lists the verbs of a joint fit.
- [How to fit an X-ray and a neutron pattern together](joint.md) explains this pair of patterns.
