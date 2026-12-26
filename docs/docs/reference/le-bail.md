# Le Bail fits

This page gives the passes a `mode="lebail"` fit makes, what stops them, and how the fit compares with a Pawley fit of the same pattern.
The modes themselves are on [The refinement](refinement.md#modes).

## Le Bail passes

Le Bail mode extracts the intensities before and after each stage's solve and holds them fixed during it.
One run of the plan therefore alternates between the intensities and the profile a fixed number of times, and running the plan again continues the alternation.
The alternation does not descend one objective.
From a good start Rwp falls to a fixed point, and from a poor one it can rise for as many passes as you allow.

`RefinementPlan.lebail_passes`, mirrored by `PlanSpec.lebail_passes`, caps the passes.
The default is 10.
The established programs extract in every least-squares cycle until χ² settles, and one pass is a few such cycles.
Under `mode="lebail"`, `fit` runs the plan again from where it ended and stops at the first pass that does not lower Rwp.
Most fits stop at the second pass.
At 1, `fit` runs the plan once, which was the default through 1.14.
A pass that lowers Rwp by less than 1e-4 of its value counts as a fixed point.
The fit then restores the pass with the lowest Rwp, and `LEBAIL_ALTERNATION_STOPPED` in `RefinementResult.diagnostics` gives the stop reason, the Rwp of every pass and the pass kept.
The passes also stop at one that fits worse than the background alone (`Statistics.rwp_without_phases`).
The message then gives both numbers.
Most fits that end there started with peaks too narrow or too far off, and a further pass recovered none of those measured.
A phase too weak to see can end there too.

<!-- api-doc: no-exec — it refines the reader's own pattern -->
```python
result = ref.fit(data, mode="lebail", plan="profile_only")
stop = next(d for d in result.diagnostics if d.code == "LEBAIL_ALTERNATION_STOPPED")
print(stop.message)
```

On the 11-BM LaB<sub>6</sub> + cBN pattern, fitted from 5.1° to 25° 2θ with `profile_only` and a cap of 8, the cell start decides the shape:

| Lattice parameters at start | Rwp per pass (%) | Kept |
|---|---|---|
| exact | 13.952, 13.936, 13.937 | pass 2, a fixed point |
| 0.15 % short | 19.206, 14.214, 13.958, 13.938, 13.937 | pass 5, a fixed point |
| 0.36 % long | 13.918, 13.932 | pass 1 |
| 2 % long | 807.219 | pass 1, above the background alone |

The answer depends on the start, so check the lattice parameters and the background before you read a kept pass.
Measured on macOS arm64 with the `[dev]` install, 2026-10-20.

A background that starts too low can stall the alternation as well.
The first extraction hands the reflections the counts the background lacks.
Broad Lorentzian tails can hold those counts, so the background rises a little each pass and can stop short.
The fit then comes back with `RefinementResult.usable` True.
On a synthetic LaB<sub>6</sub> pattern with such tails, Cu Kα and a held blank, Le Bail with eight passes and Pawley gave these fits:

| Start | Le Bail Rwp | Pawley Rwp |
|---|---|---|
| Gaussian, W = (0.6H)² | the reference | the reference |
| half Gaussian, half Lorentzian: W = (0.6H)², X = 0.6H | 34 × | 0.99 × |
| the reference widths, held | 7.2 × | 1.00 × |

H is the median FWHM of the strongest picked peaks, and each mode is compared with its own Gaussian start.
A measured lab pattern of NIST SRM 660c stalled from the same two starts, at 6 and 9 times.
Pawley refines the intensities and the background in one solve, so it has no alternation to stall.
For a structure-free fit of lab data with Lorentzian peaks, use `mode="pawley"`.
Measured on macOS arm64 with the `[dev]` install, 2026-12-13.

## Le Bail against Pawley

The two modes were fitted to 26 patterns: laboratory X-ray, 11-BM synchrotron and reactor neutron data, and three calculated patterns with a planted cell.
There were five starts.
In four of them the cell is 0.1 % long, and the widths are the preset's, a third of them or three times them, or the background starts at zero.
In the fifth the cell is 0.3 % long.
Not every pattern was fitted from every start.
The lowest Pawley Rwp of a pattern is its reference.

| Start | Patterns | Pawley | Le Bail, one pass | Le Bail, ten passes |
|---|---|---|---|---|
| preset widths | 26 | 0 lost, 0 off | 4 lost, 5 off | 4 lost, 2 off |
| widths three times too broad | 25 | 0 lost, 0 off | 0 lost, 5 off | 0 lost, 4 off |
| background from zero | 25 | 1 lost, 1 off | 3 lost, 6 off | 3 lost, 2 off |
| widths three times too sharp | 25 | 1 lost, 0 off | 10 lost, 3 off | 10 lost, 2 off |
| cell 0.3 % long | 11 | 0 lost, 0 off | 0 lost, 1 off | 0 lost, 1 off |

A fit is lost when its Rwp is over three times the reference.
It is off when it is not lost and its a differs from the reference's by more than two of the reference's esds.
Measured on Windows x86-64 with the `[dev]` install, 2026-12-26.

The start that fails most often has peaks a third of their true width with the cell 0.1 % long.
The calculated peaks then stand beside the measured ones, and the extraction gives each reflection the counts it finds there.
Further passes do not recover it.
Give Le Bail a cell and widths from a Pawley fit or a calibration.

A Le Bail fit that converges still ends higher than Pawley.
The excess is under a tenth of the Pawley Rwp on most of these patterns, and a fifth to a third of it on 11-BM patterns of CuCr<sub>2</sub>O<sub>4</sub>, which have few counts between the peaks.
The extraction shares the observed counts in the ratio of the calculated ones, which is not the least-squares solution, and it cannot use a count below the background.
Pawley's intensities are the least-squares solution.
So a Le Bail Rwp above Pawley's does not show that the cell or the space group is wrong.
