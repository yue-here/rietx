(ch-fourier)=
# Fourier maps

This chapter gives the observed and difference Fourier maps a converged Rietveld fit yields, the coefficients they are summed from, and what their peaks can and cannot say.

A difference map is where an atom the model lacks shows up. It is computed from
quantities the fit already holds: the observed intensity each reflection is
given by the partition, the intensity the model calculates, and the phase the
model assigns. Because two of the three come from the model, the map leans
towards it, and that is the first thing to know about reading one.

## The coefficients

The powder pattern measures intensities, not structure-factor magnitudes, and
overlapping reflections share their counts. The observed intensity of each
reflection, $I_o$, is the observed profile partitioned in proportion to the
calculated one, the same quantity {eq}`est-structure-r` reads, evaluated once at
the fit's answer {cite}`mccusker1999`. The magnitudes follow by removing the
multiplicity $m$:

```{math}
:label: four-magnitudes

|F_o(\mathbf{h})| = \sqrt{I_o(\mathbf{h}) / m_{\mathbf{h}}},
\qquad
|F_c(\mathbf{h})| = \sqrt{I_c(\mathbf{h}) / m_{\mathbf{h}}},
```

{source}`rietx.model.forward.CompiledModel.structure_intensity_partition`

with $I_c = m\langle|F|^2\rangle$ the model's own intensity. A reflection whose
calculated counts are zero receives no observed share and is left out of both
maps. That happens where no profile reaches the fitted range, and where the
model makes $|F_c|^2$ exactly zero. The second case hides from the difference
map the density the model lacks there: a partial model that extinguishes a
class of reflections passes none of their intensity to the map.

A reflection the data barely hold is left out as well: one with less than
{{ FOURIER_MIN_SHARE }} of its calculated intensity on fitted channels, over all
its emission lines by their weights and at the shape the fit drew. That is a reflection past an
end of the fitted range or in an excluded region, one that only a weak harmonic
puts on the data, or a line so narrow that it falls between two channels. The
counts under its tail over the tail's calculated counts are mostly noise, so a
few such reflections can outweigh all the measured ones in a difference map. The
share is rietx's own choice.

{source}`rietx.solve.fourier.MIN_SHARE_ON_DATA`

The phase of each coefficient is the model's, $\varphi(\mathbf{h}) = \arg
A(\mathbf{h})$ with $A$ the real-amplitude sum of {eq}`int-AB`. It is computed
for every member of each reflection's Laue orbit, Friedel mates included, rather
than carried from the representative through the operations' translations.

{source}`rietx.crystallography.structure_factor.structure_factors_ab`

## The synthesis

The density at fractional position $\mathbf{x}$ is the Fourier sum over the
reflections, equation 8.7.3.1 of {cite}`coppens2006` in its lattice-sum form. The
observed map takes the observed magnitudes, and the difference map takes the
observed minus the calculated ones, the residual map of that chapter's
Table 8.7.3.1:

```{math}
:label: four-synthesis

\begin{aligned}
\rho_o(\mathbf{x}) &= \frac{1}{V} \sum_{\mathbf{h} \ne 0}
|F_o(\mathbf{h})|\, e^{i\varphi(\mathbf{h})}\, e^{-2\pi i\, \mathbf{h}\cdot\mathbf{x}}, \\
\Delta\rho(\mathbf{x}) &= \frac{1}{V} \sum_{\mathbf{h} \ne 0}
\bigl(|F_o(\mathbf{h})| - |F_c(\mathbf{h})|\bigr)\, e^{i\varphi(\mathbf{h})}\,
e^{-2\pi i\, \mathbf{h}\cdot\mathbf{x}},
\end{aligned}
```

{source}`rietx.solve.fourier.fourier_maps`

with $V$ the cell volume. The sum runs over the orbits, which hold each Friedel
pair, so the density is real and the imaginary part of the computed sum is
rounding. The units are e/Å³ for X-rays and fm/Å³ for neutrons, where a species
with a negative scattering length gives a real negative density.

$F(000)$ is left out, so each map has zero mean over the cell. Where its peaks lie,
and how significant each is, does not depend on it, and an absolute density would
need a count of the cell's electrons that the fit does not refine.

The sum is one fast Fourier transform on a grid. No index may alias, so each
axis carries at least $2|h_i|_{\max} + 1$ points. On top of that floor the
default spacing is $d_{\min}$ divided by {{ FOURIER_GRID_SAMPLES }}, with
$d_{\min}$ the shortest $d$ among the reflections used, and `grid_step` asks
for any other. That default is rietx's own, measured on one real dataset.

{source}`rietx.solve.fourier.GRID_SAMPLES_PER_D_MIN`

## The phase when f″ is declared

With anomalous dispersion on, the pattern carries the Friedel average
$\langle|F|^2\rangle = |A|^2 + |B|^2$ of {eq}`int-friedel`, while a Fourier
coefficient needs one phase. The maps take $\arg A$, the phase of the
dispersion-free part including $f'$, with the magnitude
$\sqrt{\langle|F|^2\rangle}$. Since $F(-\mathbf{h}) = \overline{A - iB}$,

```{math}
:label: four-friedel-phase

\tfrac{1}{2}\bigl(F(\mathbf{h}) + \overline{F(-\mathbf{h})}\bigr) = A(\mathbf{h}),
```

{source}`rietx.solve.fourier`

so $\arg A$ is the phase of the Friedel-averaged coefficient, the one a real
map is built from. It differs from $\arg(A + iB)$ by at most
$\arcsin(|B|/|A|)$ while $|B| < |A|$, and without bound past it. With no
dispersion declared, $B$ is absent and the phase is exact.

## Peaks and their significance

The local extremes of each map are listed, maxima as peaks and minima as holes, each
placed between grid points by a parabola through the three points along each
axis. A map with the space group's symmetry repeats every peak over its orbit,
so an extreme within {{ FOURIER_MERGE_SPACINGS }} grid spacing of an image of
a stronger one already listed is dropped as its copy, and the drops are
counted. That radius is rietx's own, measured on calculated patterns.

{source}`rietx.solve.fourier.MERGE_GRID_SPACINGS`

A peak's significance is its height over $\sigma$, the root-mean-square of the
map over the cell. That $\sigma$ is the map's own spread, signal and noise
together, so on a difference map with a large real peak it understates the
peak. It is not a counting-statistics esd, and no threshold is applied to it:
what significance an atom needs is the reader's judgement.

## Model bias

A powder map is biased towards its model twice over: the phases come from the
model, as in the single-crystal case, and so does the partition of the counts
among overlapping reflections {cite}`mccusker1999`. A missing atom still shows,
attenuated, because the counts it scatters are in the data. A wrong atom is
pulled towards looking right. Truncation of the series is milder in the
difference map than in the observed one, since a missing $\Delta F$ is close to
zero while a missing $F_o$ is not.

The scale matters as much as the phases: a refined scale can absorb part of a
missing atom's density. McCusker and colleagues set it on the reflections the
partial model already explains, the high-angle ones for a zeolite framework
whose pores are empty in the model, and hold it while the missing atoms are
found {cite}`mccusker1999`. A map is never evidence for the fit that made it. A peak is a place to look, and the evidence for an atom placed
there is the refit with it.
