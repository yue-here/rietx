(ch-esds)=
# Esds and intervals

This chapter states how rietx computes the esd of a refined parameter and of a quantity derived from several. It also gives the interval rietx reports where the curvature behind an esd misleads.

## Esds and the Bérar-Lelann inflation

rietx reports two esds for each refined parameter.
`RefinedParameter.stderr` is the least-squares esd multiplied by the
Bérar-Lelann factor $f$ {cite}`berar1991`, which corrects for neighbouring
residuals that share a sign. `RefinedParameter.stderr_uncorrected` is the same
esd without $f$. It is the number GSAS-II and FullProf print, so compare theirs
with it. `Statistics.esd_inflation` reports $f$, to within 1 % on a
single-pattern fit.

```{math}
:label: est-cov

\begin{gathered}
\mathrm{Cov} \;=\; \chi^2_{\mathrm{red}} \cdot (J^\top J)^{-1},
\qquad \mathrm{esd}^{\mathrm{uncorr}}_i = \sqrt{\mathrm{Cov}_{ii}},
\\
\mathrm{esd}_i = f \cdot \mathrm{esd}^{\mathrm{uncorr}}_i,
\qquad f = \sqrt{S'' / S},
\end{gathered}
```

{source}`rietx.optimize.least_squares.covariance_estimates`

where $J$ is the Jacobian of the weighted residuals, $\mathrm{esd}_i$ is
`stderr` and $\mathrm{esd}^{\mathrm{uncorr}}_i$ is `stderr_uncorrected`.
{eq}`est-berar-lelann` defines $S$ and $S''$.

### Why the uncorrected esd is too small

The uncorrected esd treats the residual at each channel as independent of its
neighbours. A Rietveld residual rarely is. Where the model misses a peak's
shape, the misfit keeps one sign across many consecutive channels. Those
channels repeat one piece of information, and the uncorrected esd counts each
of them as new. So it comes out too small.

It also depends on the step width. Take a scan whose misfit is systematic, so
that $\chi^2_{\mathrm{red}}$ is well above 1. Measure the same specimen again
with the same total counts in steps half as wide. Each channel then holds half
the counts and half the misfit. The weighted misfit summed over a peak is
unchanged, and the number of channels doubles. So $\chi^2_{\mathrm{red}}$
halves, $J^\top J$ is unchanged, and every uncorrected esd shrinks by
$\sqrt 2$. The specimen and the information in the scan are the same. Where the
residual is counting noise alone, $\chi^2_{\mathrm{red}} \approx 1$ at either
step width and the uncorrected esd does not move.

### The factor

$f$ is the homogeneous correction of Bérar and Lelann's § IV. On the weighted
residuals $a_i$, with $S = \sum a_i^2$, each point carries the probability
$z_i$ that it is correlated with its predecessor. It enters the sum
quadratically with weight $1 - z_i^2$ and linearly with weight $z_i$:

```{math}
:label: est-berar-lelann

\begin{gathered}
S'' = \sum_i (1 - z_i^2)\, a_i^2 + \sum_{\mathrm{runs}}
      \Bigl(\sum_{i \in \mathrm{run}} z_i a_i\Bigr)^2,
\\
z_i = \frac{\sqrt{2\pi x_i}}{2 + \sqrt{2\pi x_i}},\;
x_i = a_i^2 + a_{i-1}^2 \quad (a_i a_{i-1} > 0),
\end{gathered}
```

{source}`rietx.optimize.statistics.berar_lelann_factor`

and $z_i = 0$ where the sign changes. A run is a stretch of consecutive
$z_i > 0$. Correlated neighbours do not carry independent information, so they
are added coherently, in proportion to how likely they are to be correlated.
The $z_i$ is the paper's stated derivation: the $\chi^2$ density for two
degrees of freedom over the sum of the densities for one and two,
$f_2/(f_1 + f_2)$ at $x_i$. That is the $2\pi$ of the paper's own Fortran and
of Andreev's restatement {cite}`andreev1994`. The typeset equation (12) prints
2 instead.

Two properties follow. White residuals do not give 1. Independent unit normals
give $E[S'']/E[S] = 1.269$, a factor of 1.13, so a value near 1.13 is no
evidence of correlation. And $z_i$ reads $a_i^2$ itself, so the factor is not
invariant to the residuals' scale. It grows with $\chi^2_{\mathrm{red}}$ at a
fixed correlation. The paper intends this, since normalised differences grow
with counting time. Before 1.6 the package summed every same-sign run with
weight 1 instead. That is the paper's rejected § III product test at level
zero, and it reads 1.51 on white residuals.

Two fits shipped with the package, measured on 2026-10-21, with the esd of
the lattice parameter $a$:

| Fit | $f$ | `stderr` of $a$ | `stderr_uncorrected` of $a$ |
|---|---|---|---|
| Fluorapatite, lab Cu Kα (`examples/guides/cell.py`) | 2.17 | 8.3×10<sup>−5</sup> Å | 3.8×10<sup>−5</sup> Å |
| NAC, APS 11-BM synchrotron (`examples/nac_11bm.py`) | 8.02 | 3.9×10<sup>−5</sup> Å | 4.9×10<sup>−6</sup> Å |

So on a fit with nothing left to model, `stderr` is 13 % above
`stderr_uncorrected`. On lab data it is about twice as large, and on a
fine-stepped synchrotron scan about eight times.

Neither esd includes systematic error. On NIST SRM 660c, a LaB<sub>6</sub>
standard measured on a lab instrument, the refined $a$ is 4.156882(21) Å
against 4.156780 Å recomputed from the certificate. That is 4.9 `stderr`
away, with $f$ applied.

The correlation matrix does not carry $f$. It is the true Pearson matrix, so a
genuinely degenerate pair reports $|\rho| \approx 1$ and the 0.98
high-correlation guard means what it says. The esd of a derived quantity, such
as a bond length or a weight fraction, carries $f$ through {eq}`est-derived`.
Divide it by $f$ for the uncorrected number. The exact $f$ is `stderr` over
`stderr_uncorrected` on any row of the same fit. `Statistics.esd_inflation`
measures $f$ again at the values the result reports, while the esds carry the
$f$ of the solve's last residual. The two agreed to 0.75 % or better on the
fits measured. A joint fit reads both on $\Delta/\sigma$, before the pattern
weights enter, so a common factor on the weights moves no esd. Values are quoted with two-significant-figure su's per
the IUCr convention {cite}`schwarzenbach1989`.

### What other programs report

| Program | Its esd | The rietx number to compare with |
|---|---|---|
| GSAS-II 5.8.4 | $\chi^2_{\mathrm{red}} \cdot (J^\top J)^{-1}$, with no correlation factor | `stderr_uncorrected` |
| FullProf 8.20 | the least-squares esd, with $f$ printed beside it as SCOR | `stderr_uncorrected`, or its esd × SCOR against `stderr` |
| TOPAS (Technical Reference, Version 9) | from the least-squares matrix, or by bootstrap, with no correlation factor described | `stderr_uncorrected` |
| XND 1.42 | multiplied by Bérar's factor | `stderr` |

GSAS-II multiplies the inverse normal matrix by GoF² (`GSASIIstrMain.py`,
line 397, in 5.8.4, read on 2026-10-20), and GoF² is $\chi^2_{\mathrm{red}}$.
It computes the Durbin-Watson statistic and applies no correlation factor.

FullProf computes Bérar and Lelann's correction and leaves its own esds as they
are. Its `.sum` file says why, and gives the factor beside two others. From
FullProf 8.20's refinement of the PbSO<sub>4</sub> round-robin pattern:

```text
 => Standard deviations concern the PRECISION of parameters and
    represent ACCURACY only if there is no systematic errors
    A better estimate of the accuracy of structural parameters
    is obtained multiplying sigmas by the parameter SCOR
 -> SCOR =   2.2790 { Berar'S FORMULA}
 -> SCOR =   2.6633 {Pawley'S FORMULA}
```

The `.out` file repeats it as "Standard deviations have to be multiplied by:
2.2790". A FullProf esd times SCOR is the counterpart of rietx's `stderr`, as
far as the two factors agree. rietx's {eq}`est-berar-lelann` applied to the
final residuals of that FullProf fit gives 2.37, 4 % above FullProf's 2.28.
The cause of that difference has not been traced.

The TOPAS Technical Reference, Version 9 (October 2026), computes esds
at the end of a refinement when `do_errors` is set (§ 5.9), by singular value
decomposition, and offers `bootstrap_errors` as the alternative (§ 5.10). It
lists the Durbin-Watson statistic among its criteria of fit (§ 5.19). It does
not mention Bérar and Lelann or any correction for serial correlation.

XND 1.42 applies Bérar's correction, so its esds compare with `stderr`. The
silicon comparison on the validation page relies on that.

## Esds of derived quantities

A bond length, an angle or a weight fraction is a function of the refined
parameters rather than one of them, and its esd is the quadratic form

```{math}
:label: est-derived

\sigma_f^2 \;=\; g^\top \mathrm{Cov}\, g,
\qquad g_i = \frac{\partial f}{\partial \theta_i},
```

{source}`rietx.model.geometry`

<!-- vale rietx.Banned = NO -->

over the whole covariance of {eq}`est-cov`: "the whole correlation matrix, not
just the diagonal elements, should be included in the calculation"
{cite}`mccusker1999`. Dropping the off-diagonal terms looks conservative and is
not. Measured across the 88 interatomic distances of an 11-BM NAC structural
refinement, the diagonal-only number runs from 0.86 to 1.41 times the full one,
so it is as often too small as too large. Both are reported, so the difference
is visible. It exists only where the coordinates refine,
since a quantity depending on one free parameter has no off-diagonal term to
drop.

<!-- vale rietx.Banned = YES -->

A derived esd is absent rather than zero whenever that form cannot be evaluated
honestly. Four cases qualify:

* no covariance at all (an evaluate-only pass, a history node replayed by
  `rietx.replay`; the GUI computes a node's covariance again when it moves there);
* no free parameter the quantity depends on;
* a $g^\top \mathrm{Cov}\, g$ that reaches zero by cancellation, detected as a
  variance below {{ VARIANCE_CANCELLATION_FLOOR }} of its own form's absolute
  terms. A symmetry-fixed 90° angle has exactly zero variance while its partials
  against $x$, $y$ and $z$ do not vanish, so the quadratic form lands on
  roundoff. A torsion held at 180° by an inversion centre cancels one step
  earlier, between the two images of one atom, so every net partial is
  roundoff; its absolute terms are taken from the partials before
  they are summed;
* an angle within {{ ANGLE_LINEARISATION_LIMIT_DEG }}° of 0° or 180°, where the
  angle is a stationary point of the coordinates and the linearisation the
  propagation rests on does not hold at all.

The quantity itself is exact in all four cases. Only its uncertainty is
withheld.

The partials are the restraint derivative chain of {eq}`par-restraint`
evaluated at $\sigma = w = 1$. A geometry row is a restraint row, so the two
cannot drift apart, and the weight scale of {eq}`par-restraint-weight` is kept
out of them for the same reason.

### A rigid body's turn along a series

A body's turn from a series' reference pattern, and the gap between two chains'
orientations of one pattern, are geodesic angles on SO(3) {cite}`sola2018`:

```{math}
:label: par-body-turn

\theta_k = \bigl|\operatorname{Log}(R_k R_{\mathrm{ref}}^{\mathsf T})\bigr|,
\qquad
\sigma^2(\theta_k) = \hat{\mathbf u}^{\mathsf T}\Sigma_k\hat{\mathbf u}
 + \hat{\mathbf u}^{\mathsf T}\Sigma_{\mathrm{ref}}\hat{\mathbf u},
\qquad
\Delta_{\mathrm{fb}} = \min_{g \in G^{+}}
 \bigl|\operatorname{Log}\bigl(R_{\mathrm f}\,(R_{\mathrm b}\,g)^{\mathsf T}\bigr)\bigr|,
```

{source}`rietx.sequential._turn_esd`

with $\hat{\mathbf u}$ the turn's axis, $\Sigma$ each fit's covariance of a left
turn, and $G^{+}$ the body's proper point group, $g\,\mathbf T_i = \mathbf T_{\pi(i)}$. The axis is
fixed by both Jacobians of Exp at the turn, so the variance is first order and
the same in any chart, and two patterns' fits are independent. $\theta_k$ is
unsigned; for a linear body it is the angle between the two lines. A rotation
refined in an earlier stage and held in the last has a turn without an esd. If
that stage held the phase's scale, a pattern without the phase can fit the turn to
noise and still report it, so free the scale first, or the rotation last too.

An element of $G^{+}$ that swaps two atoms is used only where their occupancies
and displacements agree to rounding in the two chains' fitted models, or where
both chains refined them in the last stage and the atom rows compare them. A value
refined in an earlier stage and then held agrees only to the fit's convergence,
so the element is refused; free it in the last stage too. A body with an anisotropic or a magnetic atom is compared by the
identity alone. $G^{+}$ is found from the listed atoms and about the body's own
origin, so a body on a special position, or one with its origin on an off-centre
atom, can lack an element its whole molecule has. A torsion is compared modulo
360°, whatever symmetry the group it turns has. In each of these cases two equal
arrangements can read as a turn apart, such as 180° at thousands of esds, and
never the reverse where the atom rows agree too.

(est-background-curve)=
### The background curve of a Pawley fit

The fitted background $y_b(2\theta)$ is a derived quantity too, one per channel.
A Pawley fit reports its esd from the data rows of the Jacobian alone,

```{math}
:label: est-background

\sigma_b(2\theta)^2 \;=\; f^2\, g^\top \mathrm{Cov}_d\, g,
\qquad g_k = \frac{\partial y_b(2\theta)}{\partial \theta_k},
\qquad \mathrm{Cov}_d = \chi^2_{\mathrm{red}} \left(J_d^\top J_d\right)^{-1},
```

{source}`rietx.optimize.background_band.background_esd`

where $J_d$ holds the data rows and every free column, the Pawley intensities
included, so the band is marginal over everything else that moves. $f$ and
$\chi^2_{\mathrm{red}}$ are those of {eq}`est-cov`. The rows below the data are left out:
the smoothness penalty of a P-spline background {cite}`eilers1996` and the
Pawley restraint rows. The penalty is a prior, and kept it makes a fallen
P-spline read as confident: on a simulated crowded pattern whose P-spline ended
85 % below the truth, the esd with the penalty kept was 3.6 % of the background.

The number is a precision: the spread the data allow the curve without the
smoothness prior, scaled by $f$ and $\chi^2_{\mathrm{red}}$ as every esd is.
Where those are near 1, for a Chebyshev background, it is how far the curve
would move over a refit to fresh counting noise. For a P-spline it is larger than a
refit's spread, since a refit keeps the prior. It is large where peak tails can
stand in for the background. It does not say that the curve is right, and two failures pass it.
A background the data fix in the wrong place reads small: on GSAS-II's PbSO₄
lab X-ray tutorial pattern every Pawley background ends 16-17 % below the one
two Rietveld codes agree on, at an esd of 4.5-6.3 % of the observed intensity
with a Chebyshev background, about what healthy fits read. A background too stiff to follow the data reads
small too, since the esd measures the freedom the curve was given. A channel
that a direction the data do not fix reaches has no esd, as
{eq}`est-derived`'s absent cases have none.

## A derived esd describes one basin

Every esd of {eq}`est-cov` and {eq}`est-derived` is built from the curvature of
χ² at the converged point, so it describes the basin the fit stopped in. A
trace phase's weight fraction is where that stops being enough. The phase's
scale trades against its width: broadened far enough, its peaks become a hump
the background shares, and the scale can then grow at almost no cost in χ².
That ridge can hold several basins at one χ², each with ordinary curvature and
a tight esd.

The width profile finds them. It pins one width parameter $p$ of the phase on a
grid, refits every other parameter at each value, and admits a point when

```{math}
:label: est-profile

\chi^2(p) - \chi^2_{\min} \;\le\; c \cdot \chi^2_{\mathrm{red}} \cdot
\chi'^2 / \chi^2,
```

{source}`rietx.strategy.fraction_profile.profile_fraction`

with $\chi^2$ the data's own weighted sum, $\chi^2_{\min}$ the lowest found
(the fit's included), and the reduced χ² and Bérar-Lelann factor those of the
fit. Each pinned refit is the constrained hypothesis of Hamilton's test with a
single constraint {cite}`hamilton1965`, whose statistic is asymptotically
$\chi^2_1$, and $c$ = {{ FRACTION_PROFILE_DCHI2 }} is its 95 % point. The two
factors put the cut on the
scale of the esds themselves, so on a single quadratic basin the admissible
fractions reproduce $W \pm 1.96\,\sigma_W$. Every admissible point's fraction
lies inside the 95 % profile interval for $W$, so the range the profile reports
is an inner bound. On the default grid each end of the range is solved until its
$\Delta\chi^2$ is within 1 % of the cut, or until a better value could widen the
range by no more than 0.25 % of itself. The two agree where the profile is a
parabola: 1 % of the cut is 0.5 % of the half-width. The profile reports how
far its farthest admissible fraction lies from the fit's, in units of
$1.96\,\sigma_W$, and no threshold turns that distance into a verdict.

A refit stops when its $\chi^2$ is known well enough for the question. At each
accepted point the undamped Gauss-Newton step $\Delta$ predicts how far $\chi^2$ can still fall, and
the refit ends once

```{math}
:label: est-profile-stop

2\,\Delta^\top b - \Delta^\top A \Delta \;<\; \epsilon^2 \cdot
\chi^2_{\mathrm{red}} \cdot \chi'^2 / \chi^2,
```

{source}`rietx.optimize.lm.ProfileStop`

with $A$ the normal matrix and $b$ the downhill gradient. MINUIT stops its fits on the
same quantity {cite}`james1975`. By the Cauchy-Schwarz inequality, what is left to
fall within its basin can then move no fraction by more than $\epsilon$ of its esd, and
$\epsilon$ = {{ FRACTION_PROFILE_STOP_ESD }}. A refit also ends when the rest of
its evaluations, at the rate $\chi^2$ fell over the last hundred, could not bring it under the cut.
Its status is then `chi2_out_of_reach`, and its $\chi^2$ is an upper bound.

Each refit holds what the fit held. Where the fit held the instrument's Y
because every phase's strain was free, pinning one phase's strain would
otherwise free Y, and Y could cancel the width that was pinned.

The pinned parameter is the width rather than the scale. At a pinned scale the
refit can reach the hump basin only by broadening the phase below the noise,
and there the stage holds the phase's structure (a phase the data cannot see
is held rather than bounded), so the scan would stop short of the basin it is
looking for. At a pinned width the rest of the problem is close to linear in
the scale, and each refit has one answer.

## An interval for a parameter on its bound

A parameter the fit leaves on a bound keeps its value and its esd from
{eq}`est-cov`, and is flagged. That esd is no interval. An estimate on the
boundary of the parameter space has no symmetric sampling distribution. When
the true value lies on the boundary, the likelihood-ratio statistic follows the
mixture $\tfrac12\chi^2_0 + \tfrac12\chi^2_1$ {cite}`self1987`. Half the time the
unconstrained optimum falls outside the range, and the constrained fit then
sits on the bound with a statistic of zero.

The profile interval {cite}`venzon1988` pins the parameter $p$ at a value,
refits every other free parameter, and keeps each value for which

```{math}
:label: est-interval

\chi^2(p) - \chi^2(\hat p) \;\le\; c \cdot \chi^2_{\mathrm{red}} \cdot S''/S,
\qquad
c = \begin{cases}
  F_1^{-1}(\gamma) & \hat p \text{ interior,} \\
  F_1^{-1}(2\gamma - 1) & \hat p \text{ on its bound,}
\end{cases}
```

{source}`rietx.strategy.parameter_interval.interval_quantile`

with $F_1$ the $\chi^2_1$ distribution function, $\gamma$ the confidence level,
$\hat p$ the fitted value, and $\chi^2_{\mathrm{red}}$ and $S''/S$ those of the
fit. Each pinned refit is Hamilton's constrained hypothesis with one constraint
{cite}`hamilton1965`, as in {eq}`est-profile`. In the interior the statistic is
asymptotically $\chi^2_1$, and $c$ = 3.84 at 95 %. On the bound the mixture
gives $P(T > c) = \tfrac12 P(\chi^2_1 > c)$, so $c$ = 2.71 at 95 %, and the
interval is one-sided with the bound as one end. The two scaling factors put a
two-sided interval on a quadratic profile at the value ± 1.96 esd. Each end is
bracketed by steps of 1, 2, 4, … esd and solved by Brent's method on the
refitted $\chi^2$. Every refit keeps the fit's own free set: a parameter the
fit held stays held, whatever the pinned value would have the stage decide.

A moment's modulus $m$ has no declared bound, but the magnetic intensity goes
as $m^2$. Where the sign of $m$ changes no intensity (one moment block in the
phase, or a block whose free angles reach $-m$ by turning), the profile is
even about 0, and the parameter the data measure is $u = m^2 \ge 0$, in which
the intensity is linear. A likelihood ratio does not depend on the
parameterisation, so the profile keeps $m \ge 0$, and a fit that ends on
$m = 0$ is on the boundary of $u$: its interval is one-sided at $c$ = 2.71,
with 0 as one end. Such a fit has a dead column, and its esd from
{eq}`est-cov` can exceed the end by six orders of magnitude. A first step of
one esd then overshoots the threshold. The walk steps back in to where a
parabola through that probe puts the end, halved, until a probe lands inside,
and solves the end in the logarithm of its distance from $\hat p$, where the
quartic profile of a dead column is a straight line.

A bound the data press against is not a stationary point of $\chi^2$. There
$\chi^2$ rises from the bound with a slope and a curvature, and the
one-sided end lies inside $\sqrt{c}$ esd. On the BT-1 neutron fit in the test
suite the Lorentzian $Y$ refines to 0 ± 0.0181. Its 95 % end lies at 0.0166,
0.56 of the $\sqrt{2.71}$ esd a stationary bound would give.

### An interval from a joint fit

A joint fit minimises $S = \sum_h w_h S_h$ over its patterns $h$, with $w_h$ the
pattern's weight and $S_h$ its own $\chi^2$. The profile is read on $S$, and
$\chi^2_{\mathrm{red}}$ in {eq}`est-interval` is that of $S$ too. $S''/S$ is read
over every pattern's $\Delta/\sigma$, without the weights.
They are the two factors the joint esd carries, so a two-sided interval on a
quadratic profile is again the value ± 1.96 esd.

One scale is exact for every parameter only where every pattern's points
scatter by the same factor against the weight they carry. With $J_h$ the rows of
pattern $h$ in the Jacobian of its unweighted residual, and $g_h^2$ the true
variance of its points over their stated one, the rise of $S$ at the true value
of parameter $p$ has the mean

```{math}
:label: est-joint-interval

\frac{[A^{-1} B A^{-1}]_{pp}}{[A^{-1}]_{pp}},
\qquad
A = \sum_h w_h J_h^{\mathsf T} J_h,
\quad
B = \sum_h w_h^2 g_h^2 J_h^{\mathsf T} J_h .
```

{source}`rietx.joint.JointRefinement.profile_interval`

The variance is the information sandwich of {cite}`white1982`, and
{cite}`kent1982` gives the statistic. Where $w_h g_h^2 = q$ in every pattern,
$B = qA$ and the mean is $q$, which $\chi^2_{\mathrm{red}}$ of $S$ estimates.
Elsewhere the ratio differs from parameter to parameter, and the
esd and the interval are off together. Where a
pattern's $\sigma$ is misstated by a known factor, the weight $w_h = 1/g_h^2$ restores the
condition. A $\chi^2_{\mathrm{red},h}$ above 1 measures $g_h^2$ only if the
model is right, because model error raises it too. The guide
[How to quote a parameter that ended on its bound](../guides/interval.md#profile-a-joint-fit)
gives the measured coverage of both cases.

## A moment angle at a direction the symmetry fixes

A moment refines as a modulus and one or two angles. At a direction the site
symmetry fixes, or one the powder average cannot tell from its mirror image (a
moment at 90° to a uniaxial structure's axis {cite}`shirane1959`), the pattern is even
in each angle, so the angle's Jacobian
column vanishes there while its curvature does not. The covariance of
{eq}`est-cov` scales every column to unit norm before the pseudo-inverse. Beside
such a direction the scaled column points wherever the solver happened to stop,
and so do the esds of everything correlated with it. On a simulated two-site
$Pnma$ pattern with both moments along $\mathbf{a}$, the two moduli read 0.031
and 0.159 μ_B with the angle columns in, and 0.0015 and 0.0011 μ_B with them
left out.

So after each solve the fit tests its free angles $S$. These are the $k$ free
columns that move only moment angles, where some free column also moves each of
those sites' moduli. A column is read by what it moves, so a named variable
driving two sites' azimuths is one angle of $S$. The fit moves them, with every
other parameter fixed, until each angle column is at most
{{ MOMENT_DIRECTION_SUPPORT }} of the largest of its sites' modulus columns.
The move is Gauss-Newton on the stacked columns, with first and second
derivatives by central differences, and it ends at $\theta_N$. With
$J_o$ the solve's Jacobian at the stop $\hat\theta$ without the columns of $S$,
the columns stay in the covariance when

```{math}
:label: est-stationary-angle

\begin{gathered}
\frac{\min_\beta \lVert r(\theta_N) + J_o \beta \rVert^2
      - \min_\beta \lVert r(\hat\theta) + J_o \beta \rVert^2}
     {\chi^2_{\mathrm{red}} \cdot S''/S} \;>\; c_k,
\\
\sum_{j=1}^{k} \binom{k}{j}\, 2^{-k} \bigl(1 - F_j(c_k)\bigr) = 1 - \gamma,
\end{gathered}
```

{source}`rietx.optimize.least_squares.stationary_angle_test`

with $r$ the weighted data residual, $F_j$ the $\chi^2_j$ distribution
function and $\gamma$ = {{ STATIONARY_ANGLE_LEVEL }}. The two minimisations
refit every other parameter by one linear step at each end. Measured on 96
simulated fits, that step gave the same verdict as refitting in full. The
pattern is even in each angle, so the direction is the boundary of the
parameter space in the squared distance from it. The statistic then follows
the $\bar\chi^2$ mixture of $k$ one-sided directions {cite}`shapiro1985`, and
for one angle that is the $\tfrac12\chi^2_0 + \tfrac12\chi^2_1$ of
{cite}`self1987`, so $c_1$ is the bound quantile of {eq}`est-interval`. At 95 %
$c_k$ is 2.71, 4.23 and 6.50 for one, two and four angles.

{source}`rietx.optimize.statistics.chi_bar_squared_quantile`

A set within its cut leaves the covariance. Its angles keep their values and
have no esd, and the fit says so with `MOMENT_ANGLE_STATIONARY`. A set that
fails drops one angle and is tested again, at most $k$ times. The angle dropped
is the one with the largest second-order change
$\tfrac12 \lVert \partial^2 r / \partial \alpha^2 \rVert\, \delta^2$, or the
one with the largest column where the move did not reach the floor. A moment
tilted 0.05 rad from $\mathbf{a}$ scores about 2500 with the four angles
together, so its polar angle keeps its column. The two azimuths beside it pass
on their own, and leaving them out gives the moduli 0.0015 and 0.0011 μ_B
again.

An angle left out has no esd, but the data still determine it through the
curvature. `Refinement.profile_interval` gives such an angle the two-sided
interval of {eq}`est-interval` when you call it. Its steps start from the
distance either side at which $\chi^2$, with every other parameter held, rises
by $\chi^2_{\mathrm{red}} \cdot S''/S$. On the one-site set both angles'
intervals include the direction, after 24 refits each.

A single fit computes the interval of each such site's modulus unasked, since
the modulus's esd assumes the angles sit on the direction. Where a refit finds $\chi^2$ a whole cut lower, the fit
missed its minimum and the interval is withheld.

{source}`rietx.strategy.parameter_interval.attach_stationary_intervals`

A uniaxial powder cannot see a rotation of the moment about the unique axis
$\mathbf{u}$ {cite}`shirane1959`. Where the caller leaves that rotation in the
span of the free angles, a free angle's column also vanishes where its path
touches the cone about $\mathbf{u}$, a point no symmetry fixes. So each passing
round is checked at its point $\mathbf{s}$, one `FlatRotationCheck` per site in
`MomentAngleTest.flat_rotation`: `FlatRotationCheck.axis` is $\mathbf{u}$ from
the flat-moment hold's own probe, `FlatRotationCheck.sin_psi` is
$\lvert \mathbf{u} \times \mathbf{s} \rvert$, and `FlatRotationCheck.overlap`
is the length of the unit tangent $\mathbf{u} \times \mathbf{s} / \lvert
\mathbf{u} \times \mathbf{s} \rvert$ projected on the span of the free
columns' own tangents, each column's coefficients on the two angles times their
tangents, so one column driving both angles adds one direction: 1 when both
angles are free, 0 once the hold has turned the moment and held the azimuth.
`FlatRotationCheck.fired` is the first above the stationary test's response
floor with the second 1 to roundoff, and then
`MOMENT_ANGLE_FLAT_ROTATION` replaces `MOMENT_ANGLE_STATIONARY`.
`FlatRotationCheck.site` names the site and `FlatRotationCheck.angles` each
angle's free column. No value, esd or interval moves.

{source}`rietx.refine._flat_rotation_checks`

## A scale and a B the range cannot separate

A uniform displacement parameter $B$ multiplies every reflection of a phase by
$\exp(-2Bs^2)$, beside its scale $S$ {cite}`itc-c`, so

```{math}
:label: est-scale-b

\ln I_{hkl} \;=\; \ln S \;-\; 2B\,s_{hkl}^2 \;+\; \ln K_{hkl},
```

{source}`rietx.refine._scale_b_separation`

where $K_{hkl}$ holds every term neither parameter touches. If all of a
phase's reflections in the fitted range sit at one $s^2$, the data measure only
$\ln S - 2Bs^2$. The two Jacobian columns are then one direction. The
covariance of {eq}`est-cov` does not report that direction as unmeasured. It
equilibrates the normal matrix and passes it to a pseudo-inverse, which
discards every eigenvalue below {{ PINV_RCOND }} of the largest. A discarded
direction comes back with zero variance. The scale therefore carries a tight
esd, conditional on a $B$ the data never saw. On a 25–50° Cu Kα scan of a
four-phase mixture, bcc Fe has one reflection in range, (110). It walked to
$B = -150$ Å² and was reported at 0.000 ± 0.000 wt%.

One $s^2$ is the smallest case of a wider one. A displacement parameter
changes peak heights and never peak shapes, so each displacement column lies in
the span of the phase's reflection profiles in range, and so does the scale's.
A phase with more displacement parameters beside its scale than it has
reflections in range has a combination of them that imitates the scale.
Fluorite on 25–33° Cu Kα has (111) and (200) against $B_\mathrm{Ca}$ and
$B_\mathrm{F}$. Unbounded, a fit walked them to +99 and −111 Å² and the phase to
0.0 wt% (weighed 1.36).

So at the values each stage starts from, the stage measures a separation:

```{math}
:label: est-scale-b-separation

r \;=\; \min_{b \in \operatorname{span}\{b_j\}}
\left\lVert \hat a - b \right\rVert
\;<\; 2\sqrt{\mathrm{rcond}},
```

{source}`rietx.refine.SCALE_B_SEPARATION_FLOOR`

Here $\hat a$ is the phase's weighted component $y_p/\sigma$ at unit length,
and the $b_j$ are its changes under a step in each free displacement column.
For one column, $r$ is the sine of the angle between the two. Where $r$ falls
under the floor, {{ SCALE_B_SEPARATION_FLOOR }}, the stage holds the phase's
displacement parameters. The floor is the cut itself, not a tuned number. The
scale's column and its projection onto the span, both at unit length, form the
block $[[1, c], [c, 1]]$ with $c = \cos\varphi$. Its small eigenvalue,
$1 - |c| \approx r^2/2$, is discarded against $\lambda_{\max} \approx 2$
exactly when $r < 2\sqrt{\mathrm{rcond}}$. A joint fit has one scale per
pattern and shares $B$, so it reads the smallest angle between the span of
the scales and the span of the $b_j$, stacked over patterns.

With $B$ held, the phase's weight fraction is conditional on it. At fixed
intensity, an error $\delta B$ moves the fraction by the factor
$\exp(2\,\delta B\,\bar{s}^2)$, which `SCALE_B_INSEPARABLE` quotes per Å². An
absorption left undeclared on a capillary is such a $\delta B$, the shift of
{eq}`corr-deltab`: with $B$ held, it lands on the phase's fraction rather than
on its $B$. A pair above the floor is not held, and its esd is honest, however
large.

An emission line with its own structure factor ([One structure factor per
emission line](#int-per-line)) gives each reflection a second intensity. The
ratio of the two moves a little with $B$, through $f'$ and $f''$. Two sites on
two reflections then read $r$ of 2e-4 to 5e-3, so $B$ refines. At 10 000 counts
in the strongest peak the scale's esd is a third of its value for NiO with a Cu
Kβ line, and larger than its value for most other compounds. `FLAT_DIRECTION`
reports the pair. `Refinement.hold` keeps such a $B$ at a value from elsewhere.

### A combination of three or more

The same cut discards a direction made of more than two columns, and then no
pairwise correlation shows it. Let $E = D\,J^{\mathsf T}J\,D$ be the
equilibrated normal matrix with eigenpairs $(\lambda_k, v_k)$, and let $G$ be
the discarded set, $|\lambda_k| \le \mathrm{rcond}\cdot\lambda_{\max}$. Column
$i$ is *touched* when the discarded subspace adds at least as much variance as
the solve reports:

```{math}
:label: est-discarded-touch

\frac{1}{\mathrm{rcond}\,\lambda_{\max}}\sum_{k \in G} v_{ik}^2
\;\ge\; \sum_{k \notin G} \frac{v_{ik}^2}{|\lambda_k|}.
```

{source}`rietx.optimize.statistics.discarded_directions`

A discarded eigenvalue is at most the cut, so the left side is a lower bound on
the variance the solve left out. Where it reaches the right side, the esd is at
least $\sqrt{2}$ short. The sums run over the subspace, never one eigenvector,
because two discarded directions are defined only up to a rotation inside it.
Jacobi scaling makes the test independent of a column's units.

The magnitude on the right is the one the solve itself inverts. A normal matrix
has no negative eigenvalue, but `eigh` returns an exactly flat direction at a
rounding-level eigenvalue of either sign. Inverted with its sign, a negative one
gives every column on that direction a negative variance, and the esd floors to
0. So the pseudo-inverse inverts each kept eigenvalue by its magnitude. On the
LaB₆ + cBN fit with six Lorentzian widths free, the two flat directions came
back between 1e-16 and 4e-15 of the largest. Before the change Linux raised no
`HIGH_CORRELATION` there. On macOS a 1e-14 change to one start value left six
widths at ± 0.

A touched parameter has no esd: a generalised inverse's variance for it
depends on the inverse taken {cite}`searle1971`. A tie or derived quantity
on one keeps its esd where the test, asked of its gradient, does not fire. Two starts of one synthetic
LaB₆ fit with W, `gauss_size` and `gauss_strain` free landed 140 esd apart in
W. `COVARIANCE_DIRECTION_DISCARDED` names the touched parameters, unless
`FLAT_DIRECTION` already reported them as a pair. The test runs on the matrix
the covariance inverted, a Pawley intensity block included.

That W, size and strain direction is known without the data. Since
$1/\cos^2\theta = 1 + \tan^2\theta$, lowering W and every `gauss_strain` by
$\delta$ and raising every `gauss_size` by $\delta$ changes no width. The
columns are difference derivatives, so along it they cancel only to their own
error, and the eigenvalue can land above the cut. So the direction is read
off the parameters and counted in $G$ whatever its eigenvalue:

{source}`rietx.refine.width_flat_basis`

It is there only while W, a size and a strain are free in every phase that
draws a peak. A phase with its size or its strain held fixes W for all of them.
