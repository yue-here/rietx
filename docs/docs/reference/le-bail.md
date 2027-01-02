# Le Bail fits

This page gives the passes a `mode="lebail"` fit makes, what stops them, how the fit compares with a Pawley fit of the same pattern, and how Pawley fits a time-of-flight bank, where Le Bail is refused.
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
Half of 130 fits stopped at the third pass, and seven reached the cap.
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

On the 11-BM LaB<sub>6</sub> + cBN pattern, fitted from 5.1° to 25° 2θ with `profile_only` and a cap of 8, the cell start decides where the fit ends:

| Lattice parameters at start | Rwp per pass (%) | Kept |
|---|---|---|
| exact | 13.735, 13.670, 13.672 | pass 2 |
| 0.15 % short | 13.735, 13.670, 13.672 | pass 2 |
| 0.36 % long | 13.735, 13.670, 13.672 | pass 2 |
| 1 % short | 54.169, 55.300 | pass 1, with cBN's a at 3.600 Å |
| 1.5 % long | 170.2 | pass 1, above the background alone |

Every other start that reached 13.67 % gives cBN an a of 3.6163 Å.
The fit from 1 % short comes back with `RefinementResult.usable` True.
Releases before 1.16 reached the right cell from that start, and from 0.5 % short to 0.36 % long they ended at a higher Rwp, 13.90 %.
The answer depends on the start, so check the lattice parameters and the background before you read a kept pass.
Measured on Windows x86-64 with the `[dev]` install, 2027-01-01.

A background that starts too low recovers within a few passes.
The extraction divides the whole observed pattern by the whole calculated one, so after one pass the reflections have taken little of what the background lacks.
Releases before 1.16 gave those counts to the reflections, and the fit could stall far above its minimum.
On a synthetic LaB<sub>6</sub> pattern with broad Lorentzian tails, Cu Kα and a held blank, Le Bail with eight passes and Pawley gave these fits:

| Start | Le Bail Rwp | Pawley Rwp |
|---|---|---|
| Gaussian, W = (0.6H)² | the reference | the reference |
| half Gaussian, half Lorentzian: W = (0.6H)², X = 0.6H | 0.94 × | 1.01 × |
| the reference widths, held | 1.00 × | 1.00 × |

H is the median FWHM of the strongest picked peaks, and each mode is compared with its own Gaussian start.
Le Bail's Gaussian start was still falling at the eighth pass, 6 % above Pawley's.
Pawley refines the intensities and the background in one solve, so it needs no passes.
For a structure-free fit of lab data with Lorentzian peaks, use `mode="pawley"`.
Measured on Windows x86-64 with the `[dev]` install, 2027-01-01.

## Le Bail against Pawley

The two modes were fitted to 26 patterns: laboratory X-ray, 11-BM synchrotron and reactor neutron data, and three calculated patterns with a planted cell.
There were five starts.
In four of them the cell is 0.1 % long, and the widths are the preset's, a third of them or three times them, or the background starts at zero.
In the fifth the cell is 0.3 % long.
The plan is `pawley_default` with a last stage that refines the axial divergence.
The lowest Pawley Rwp of a pattern is its reference.

| Start | Pawley | Le Bail, one pass | Le Bail, ten passes |
|---|---|---|---|
| preset widths | 2 lost, 0 off | 2 lost, 6 off | 2 lost, 1 off |
| widths three times too broad | 0 lost, 0 off | 1 lost, 4 off | 1 lost, 2 off |
| background from zero | 3 lost, 0 off | 2 lost, 5 off | 2 lost, 2 off |
| widths three times too sharp | 4 lost, 0 off | 11 lost, 3 off | 11 lost, 1 off |
| cell 0.3 % long | 3 lost, 0 off | 2 lost, 5 off | 2 lost, 1 off |

A fit is lost when its Rwp is over three times the reference.
It is off when it is not lost and its a differs from the reference's by more than two of the reference's esds.
Six of the patterns are orthorhombic cells that start with a equal to b, so a fit may exchange the two axes, and they are matched before the comparison.
Measured on Windows x86-64 with the `[dev]` install, 2027-01-01.

The start that fails most often has peaks a third of their true width with the cell 0.1 % long.
The calculated peaks then stand beside the measured ones, and the extraction gives each reflection the counts it finds there.
Further passes do not recover it.
Give Le Bail a cell and widths from a Pawley fit or a calibration.

A Le Bail fit that is not lost ends close to Pawley.
Its Rwp is above the reference by 0.35 % of it at the median, by over 1 % in 33 of 112 fits and by over 10 % in 5.
Four of those five started with the background at zero.
The extraction finds the intensities most likely under counting statistics, which is not the weighted least-squares solution Pawley takes, and a few Le Bail fits end slightly below it.
So a small difference between the two does not show that the cell or the space group is wrong.

## Pawley on a bank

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
It is listed with its value and esd, and [`PAWLEY_OFF_DATA_UNDETERMINED`](diagnostics-tof.md#pawley_off_data_undetermined) names it.
With no tail on the data its intensity is blank in the reflection table and its esd in the history is infinite.

Where the lines leave no gap between them, usually at short d, nothing separates the background from the intensities: draw `RefinementResult.y_background` and raise the lower limit if it dives below the data.
A minor phase whose cell is close to another's can settle on a false cell, so start from a Rietveld answer and hold it with `Refinement.hold`.

Pawley holds the incident spectrum's coefficients, since each intensity takes up the spectrum at its own peak.
A Pawley phase beside Rietveld phases and `Refinement.extracted_phase` are refused on a bank.
`Refinement.suggest` in Pawley mode needs a stage already run on a bank.
