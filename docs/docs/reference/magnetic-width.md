(sec-magnetic-width)=
# Magnetic peak width

A phase's nuclear and magnetic contributions share one scale and one peak shape.
If the observed magnetic reflections are broader than the calculated ones, the fit has one way to lower the residual under them: shrink the moment until the narrow calculated peak's height matches the broad observed peak's.
Since |F<sub>m</sub>|² ∝ m², the moment comes back low by roughly the ratio of the two widths, the fit converges, and no number in the result says what happened.

`Phase.magnetic_lor_size` and `Phase.magnetic_lor_strain` remove that route.
Both are extra Lorentzian FWHM terms applied to the magnetic component alone, following the 1/cos θ and tan θ laws of `Phase.lor_size` and `Phase.lor_strain`.
The magnetic peak is then drawn broader than its nuclear neighbour at the same position, with the same scale and every other correction unchanged, {eq}`int-two-component`.
The size term is Scherrer's with the magnetic coherence length in place of the crystallite size.
Antiphase and domain boundaries, an order parameter not fully grown near T<sub>N</sub>, and disorder that couples to the exchange all cut that length below the structural one.
Both terms default to 0, which is off, and exist only on a phase with `Phase.magnetic_symmetry`.

The moment and the width both lower the calculated magnetic peak's height, so freed together from a cold start they trade against each other.
The `magnetic_width` preset, `RefinementPlan.magnetic_width`, frees them in order: the moment with the widths at zero, then the widths beside the converged moment, then both together as the last stage.
Staging is cumulative, so the moment keeps refining in the middle stage, and enters it at the value the first stage left it.
The preset continues from a converged nuclear fit and frees no cell, coordinate or instrument width.
It ends with [the closing stage](refinement.md#the-closing-stage).

<!-- api-doc: no-exec — it needs a converged magnetic structure -->
```python
result = ref.fit(data, plan="magnetic_width")
```

A plan that frees a magnetic width in the stage that first frees the moment is reported as [`STAGE_FREES_MAGNETIC_WIDTH_WITH_MOMENT`](diagnostics-stages.md#stage_frees_magnetic_width_with_moment) before the first stage runs, by `Refinement.fit` and `Refinement.run_stage` alike.

While the terms are held at zero, [`MAGNETIC_WIDTH_UNMODELLED`](diagnostics-structures.md#magnetic_width_unmodelled) says whether they are needed.
It reads the shape of the converged residual, since the package measures no observed width.
A calculated peak too narrow for a broad observed one leaves a residual that is negative at the centre and positive in both tails.
The diagnostic compares that centre-against-tails split at the magnetic-only reflections with the same statistic at the nuclear-only ones.
A wrong instrument profile, a wrong `Phase.lor_size` or a wrong background moves both sets together and cancels, so only a width belonging to the magnetic component survives.

On a synthetic MnF<sub>2</sub> pattern (λ = 2.4 Å) with a planted magnetic size width of 0.22° and a 4.60 μ<sub>B</sub> moment, three noise draws gave these results with the `magnetic_width` preset: widths of 0.211° to 0.224° with esds near 0.011°, and moments of 4.600 to 4.615 μ<sub>B</sub> with esds near 0.033 μ<sub>B</sub>.
With the widths held at zero, the same patterns gave moments of 3.34 to 3.41 μ<sub>B</sub> with esds near 0.13 μ<sub>B</sub>, about nine esds low, and `MAGNETIC_WIDTH_UNMODELLED` fired on all three.
The fixture is `tests/test_magnetic_width.py`.

The terms are identifiable only where the ratio of magnetic to nuclear intensity changes from one reflection to the next.
A k ≠ 0 structure with magnetic-only reflections measures them.
A k = 0 collinear structure, whose magnetic and nuclear intensities track each other, generally cannot, and a paramagnetic pattern has no magnetic component to broaden.
The preset frees both terms, because which one carries an excess is a property of the data, so expect one of them back unmeasured.
[`MAGNETIC_WIDTH_UNMEASURED`](diagnostics-structures.md#magnetic_width_unmeasured) names a freed width below three of its own esds, or one with no esd.

An unmeasured width is not necessarily one you can drop.
The preset fits the moment twice, with the widths at zero in the first stage and with them free in the last.
[`MAGNETIC_WIDTH_MOVED_MOMENT`](diagnostics-refinement.md#magnetic_width_moved_moment) fires when releasing the widths moved the moment by more than the tighter of the two esds.
Beside `MAGNETIC_WIDTH_UNMEASURED` on the same term, it means the width is correlated with the moment rather than absent, and holding it at zero puts the moment back where the first stage had it.
Quote the released moment, and give the width as an upper bound, value plus esd, not as a coherence length.

On the Cr<sub>2</sub>WO<sub>6</sub> tutorial pattern at 4 K, which has magnetic-only intensity on the parent's absences, the preset returned a size term of 0.034 ± 0.024°, 1.4 esds and so unmeasured, and a strain term on its floor at 0 ± 0.059°.
The moment moved from 2.125 ± 0.031 μ<sub>B</sub> with the widths at zero to 2.171 ± 0.035 μ<sub>B</sub> with them free, and `MAGNETIC_WIDTH_MOVED_MOMENT` fired.
On the 150 K pattern, which has no magnetic order, the size term stopped at 0.19° with an esd of 15° and the strain term at 0 with an esd of 45°.

There is no Gaussian partner, because magnetic coherence broadening is Lorentzian in shape.
There is no magnetic position offset either: magnetic peaks in the wrong place need two nuclear phases.
