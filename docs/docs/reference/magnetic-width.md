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
The `magnetic_width` preset, `RefinementPlan.magnetic_width`, frees them in order: the moment with the widths held, then the widths beside the converged moment, then both together as the last stage.
Staging is cumulative, so the moment keeps refining in the middle stage, and enters it at the value the first stage left it.
The preset continues from a converged nuclear fit and frees no cell, coordinate or instrument width.
It ends with [the closing stage](refinement.md#the-closing-stage).

<!-- api-doc: no-exec — it needs a converged magnetic structure -->
```python
result = ref.fit(data, plan="magnetic_width")
```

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

An unmeasured width can still move the moment, so `RefinementResult.magnetic_width_rungs` keeps the preset's fit with the widths held at their start values beside the one with them free, one `MagneticWidthRungs` per moment (tied moments share one), with no verdict.
The shift measures their correlation, not whether the width is real ([theory](../theory/intensities.md)).
Compare the lowest magnetic line's shape in the two; if that does not decide, quote both moments, with the difference as a systematic.
The field is `None` when no stage fitted the moment with every width held.

| field | holds |
|---|---|
| `MagneticWidthRungs.path` | the moment's modulus path |
| `MagneticWidthRungs.held_stage`, `MagneticWidthRungs.held_moment`, `MagneticWidthRungs.held_esd` | its first fit with every width held (μ<sub>B</sub>) |
| `MagneticWidthRungs.free_stage`, `MagneticWidthRungs.free_moment`, `MagneticWidthRungs.free_esd`, `MagneticWidthRungs.delta_moment` | its last with a width free, and free − held |
| `MagneticWidthRungs.widths`, `MagneticWidthRungs.width_esds` | the free widths by path (°) |
| `MagneticWidthRungs.freed_between` | other paths free since and not in the held fit |

On the Cr<sub>2</sub>WO<sub>6</sub> tutorial pattern at 4 K, which has magnetic-only intensity on the parent's absences, the preset returned a size term of 0.034 ± 0.024°, 1.4 esds and so unmeasured, and a strain term on its floor at 0 ± 0.059°.
The moment was 2.125 ± 0.031 μ<sub>B</sub> with the widths at zero and 2.171 ± 0.035 μ<sub>B</sub> with them free.
On the 150 K pattern, which has no magnetic order, the size term stopped at 0.19° with an esd of 15° and the strain term at 0 with an esd of 45°.

There is no Gaussian partner, because magnetic coherence broadening is Lorentzian in shape.
There is no magnetic position offset either: magnetic peaks in the wrong place need two nuclear phases.
