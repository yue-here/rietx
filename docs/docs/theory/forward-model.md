(ch-forward)=
# The forward model

This chapter states the equation that turns a structure, an instrument and a source into a calculated powder pattern.

A constant-wavelength powder pattern is modelled as a background plus a
triple sum over phases $p$, source emission lines $l$ and reflections $k$:

```{math}
:label: fm-ycalc

y_{\mathrm{calc}}(2\theta_i) \;=\; y_{\mathrm{bkg}}(2\theta_i)
\;+\; \sum_p \sum_l \sum_k I_{pk}\, w_l\, \Omega_{lk}(2\theta_i)
\qquad [\text{counts}]
```

{source}`rietx.model.forward`

Each emission line (Kα₁/Kα₂, …) diffracts at its own Bragg angle, so the
doublet splitting grows with $\tan\theta$, as in {eq}`pos-doublet`. It is not a
fixed $2\theta$ offset. The line weight $w_l$ is the intensity of line $l$
relative to line 0. Line 0 itself is locked at 1, because its weight is
degenerate with the phase scales.

The three factors carry the units of {ref}`sec-units`.
$\Omega_{lk}$ is a unit-area profile (chapter {ref}`ch-profiles`), so it is a
density on the angle axis, in deg⁻¹. $w_l$ is a ratio. The reflection intensity
$I_{pk}$ is therefore an area, in counts·deg 2θ: what the line integrates to,
and not the height it reaches. That is the conversion a reader coming from
another code needs most often.

## Three intensity models

### Rietveld mode

Intensities come from the structural model {cite}`rietveld1969`:

```{math}
:label: fm-rietveld

I_{pk} \;=\; S_p \cdot m_{pk} \cdot |F_{pk}|^2 \cdot \mathrm{Lp}(2\theta_{lk}),
```

{source}`rietx.model.forward`

with phase scale $S_p$, multiplicity $m_{pk}$ (chapter {ref}`ch-intensities`),
structure factor $|F|^2$ in e² and the Lorentz-polarisation factor Lp (chapter
{ref}`ch-corrections`). Everything but $S_p$ is fixed by the model, so the
scale is what turns e² into the counts·deg 2θ of $I_{pk}$. Its value carries no
meaning on its own. It is meaningful against the other phases' scales, and the
quantitative fractions of {eq}`corr-qpa` are therefore ratios. $|F|^2$ depends
only on $\sin\theta/\lambda = 1/2d$ and is shared across emission lines. Lp is
evaluated per line.

### Le Bail mode

Intensities are empirical per-$hkl$ values {cite}`lebail1988`, updated between
least-squares cycles by observed-intensity partitioning summed over lines:

```{math}
:label: fm-lebail

I_k \;\leftarrow\;
\frac{\sum_l \sum_i \bigl[I_k\, w_l\, \Omega_{lk,i} / y_{\mathrm{bragg},i}\bigr]
      \cdot \max(y_{\mathrm{obs},i} - y_{\mathrm{bkg},i},\, 0)}
     {\sum_l w_l \sum_i \Omega_{lk,i}},
```

{source}`rietx.model.forward.CompiledModel.lebail_update`

Here $y_{\mathrm{bragg},i}$ is the Bragg part of {eq}`fm-ycalc` at point $i$.
It sums over every phase and leaves out the background. The bracket is then
reflection $k$'s share of the calculated Bragg intensity at that point, and the
shares sum to 1 at each point. The update is a fixed point when $y_{\mathrm{obs}} = y_{\mathrm{calc}}$. The
extracted intensities live outside the parameter vector and are path-dependent,
so a history node serialises them beside the parameters it stores.

Equation {eq}`fm-lebail` is a Richardson-Lucy step
{cite}`richardson1972,lucy1974`, which is an expectation-maximisation step on a
Poisson likelihood {cite}`shepp1982`. With the profiles frozen, its fixed point
minimises

```{math}
:label: fm-lebail-objective

f(\mathbf I) = \sum_k A_k\, I_k - \sum_i n_i \ln y_{\mathrm{bragg},i},
\qquad A_k = \sum_l w_l \sum_i \Omega_{lk,i},
\qquad I_k \ge I_{\min},
```

{source}`rietx.model.forward._newton_partition`

with $n_i = \max(y_{\mathrm{obs},i} - y_{\mathrm{bkg},i}, 0)$. Here $A_k$ is the
counts a unit intensity lays on the pattern, and $I_{\min}$ is
`LEBAIL_INTENSITY_FLOOR`, $10^{-10}$. The problem is convex. Repeating the step
reaches its minimum at a linear rate. Where reflections overlap the rate slows
towards 1, so plain repetition needs thousands of cycles on a dense pattern.

rietx repeats the step until one cycle moves a share
{{ LEBAIL_NEWTON_START_SHARE }} of the Bragg counts, and then solves for the minimum by projected Newton
{cite}`bertsekas1982`. The gradient of {eq}`fm-lebail-objective` is
$A^\top(1 - n/y)$ and its Hessian is $A^\top \mathrm{diag}(n/y^2)\,A$, with
$A_{ik}$ reflection $k$'s curve per unit intensity at point $i$. A reflection
whose gradient would push it through the floor is held there for the step. An
Armijo search keeps $f$ falling {cite}`nocedal2006`, and where it fails a plain
cycle is taken instead. Reflections whose $d$ agree in every cell the setting
allows (equation {eq}`fm-pawley-lattice` below) have equal columns of $A$. No
data can split them, so each such group is one variable, and its members keep
the ratio they arrive with.

The partition stops when a full Newton step moves a small share of the Bragg
counts:

```{math}
:label: fm-lebail-stop

\frac{\sum_k A_k\,\lvert\Delta I_k\rvert}{\sum_k A_k\, I_k} \le \mathrm{tol}.
```

{source}`rietx.model.forward.CompiledModel.lebail_update`

Here $\mathrm{tol}$ is `Stage.lebail_tol`. The weight matters because a reflection
falling to its floor shrinks by a constant fraction of itself per cycle for as
long as it lives. An unweighted largest relative change would therefore never
end. Newton converges quadratically, so a step that moves $\mathrm{tol}$ leaves a
distance of order $\mathrm{tol}^2$. A cycle that moves $\mathrm{tol}$ can leave
much more. On three patterns the cycles stopped with reflections below one count
that the fixed point puts at 17 to 680 counts. The partition also stops when the Newton
decrement $g^\top H^{-1} g$ falls to {{ LEBAIL_NEWTON_DECREMENT }} times $v$, with
$v = \sum_i \sigma_i^2 / \sum_i y_{\mathrm{obs},i}$ the data's variance per unit of
intensity, 1 on counts. Where $y \approx n$, $H$ is the Poisson information of the
intensities in counts, so the decrement is the squared distance left in their esds. At $\mathrm{tol} = 0$ the cycles are plain
{eq}`fm-lebail` and their number is fixed.

The fit report's Le Bail gap reads the partition's $R_{wp}$ and no intensity, so its
partition can stop earlier. In counts the decrement is the fall in $\chi^2$ still
to come, and half of it over $\chi^2$ is the relative fall in $R_{wp}$. The gap stops
once that prediction is under {{ LEBAIL_GAP_TOL }} for {{ LEBAIL_MISFIT_STREAK }}
Newton iterations running. The prediction can read low while reflections are
still leaving the floor. On 504 partitions of up to 4 003
reflections the ratio stopped at most 0.44 % from its settled value.

Two reflections the data barely separate are two variables, and the solve takes
their split to the maximum of the likelihood. That split is the data's, and its
esd is large. On fluorapatite one such pair lies $10^{-4}$ Å apart. Plain cycles
moved intensity between its members for thousands of cycles after they met the
stop.

A reflection with no emission line centred on the fitted data is not the
partition's. Its window can reach the data, and then only its tail meets the
data. Next to the range end that tail can be the only Bragg curve left.
Equation {eq}`fm-lebail` then hands it every count that $n_i$ holds there,
including the tails of reflections further out that no window reaches. On a
synthetic fluorapatite ramp (issue #440), one such reflection, centred 0.05°
past the last channel, took the tail of the next one out, and the Le Bail cell
landed 6.8 esd from the truth. These intensities are Pawley's instead, fitted
with Pawley's ridge {eq}`fm-pawley-ridge` while the rest are held:

```{math}
:label: fm-lebail-off-data

\mathbf I_\text{off} = \arg\min_{\mathbf I_\text{off} \ge 0}
\sum_i \frac{\bigl(y_{\mathrm{obs},i} - y_{\mathrm{bkg},i}
  - \sum_{j\,\text{on}} A_{ij} I_j - \sum_{k\,\text{off}} A_{ik} I_k\bigr)^2}{\sigma_i^2}
+ \lambda_r \sum_{k\,\text{off}} \frac{I_k^2}{s^2}.
```

{source}`rietx.model.forward._off_data_step`

The residual is not clipped at zero, and the sum is solved by non-negative least
squares {cite}`lawson1974`. Here $\lambda_r$ and the floor on $s$ are Pawley's own.
The width $s$ is the pattern's largest on-data intensity, over every phase. A
phase's own largest is too narrow where its strongest line sits past the
range end. The step and the partition alternate for two rounds, and the step
runs once more. The partition holds these intensities fixed. From flat starting
intensities, one round can leave a tail in its neighbours.
A reflection whose window holds no channel lands at zero. On the ramp the cell is
then within 0.3 esd of the truth. The result names these reflections in one
`LEBAIL_OFF_DATA_RIDGED` diagnostic per phase (WP-2228).

A free intensity and a free position are nearly
the same thing to a tail that never reaches its maximum. A cell that follows
such a tail can go far wrong with an esd that hides it. So Le Bail and Pawley
fits both freeze the place of an off-data reflection $k$ when a stage starts, at
that stage's starting values $\boldsymbol\theta_0$:

```{math}
:label: fm-off-data-place

2\theta_{k\ell}(\boldsymbol\theta) \;=\; 2\theta_{k\ell}(\boldsymbol\theta_0),
\qquad d_k(\boldsymbol\theta) = d_k(\boldsymbol\theta_0)
\qquad \text{for every emission line } \ell .
```

{source}`rietx.model.forward.OffDataPositions`

Within a stage the tail has no derivative with respect to the cell, the wavelength,
the zero shift or a specimen offset, so it adds nothing to their values or esds. The
next stage's start brings the place up to date. The profile parameters still
read the tail's shape. On a synthetic mixture ending 0.15° below fluorite's
strongest line, a Pawley fit whose tail follows the cell puts fluorite 3728 ppm
from the truth, 42 of its own esd. With the place frozen it is 57 ppm off, within
0.3 esd.

The end of the data is the first or last fitted channel, so an excluded region that
reaches an end moves it. A peak centred in an excluded region inside the range
is not past an end, and it follows the cell. In a Rietveld phase the structure
ties the tail's height to the other peaks, and nothing is frozen. No program
surveyed freezes such a peak: TOPAS and FullProf let it follow the cell, and
GSAS-II and RIETAN-FP leave it out.

### Pawley mode

The per-$hkl$ intensities sit inside the least-squares problem
{cite}`pawley1981`, as an off-table parameter block appended to $\theta$.
Equation {eq}`fm-lebail` is then used for at most three cycles, to seed the block
before the first solve.

Some reflections share a d-spacing in every cell their space group allows:
cubic (3 3 3) and (5 1 1), or $(h\,k\,l)$ and $(k\,h\,l)$ under $4/m$, $\bar 3$ or
$6/m$. No powder pattern of the phase can separate their intensities, so they
are one column of the block, carrying the group's sum $I_G$. The test is exact.
The cells a setting allows are the reciprocal metrics $G^*$ with
$G^* = R\,G^*R^\top$ for each rotation $R$ of the group, and two reflections
$\mathbf h_1$, $\mathbf h_2$ have equal $d$ in all of them exactly when

```{math}
:label: fm-pawley-lattice

\sum_{R} \big(R^\top\mathbf h_1\big)\big(R^\top\mathbf h_1\big)^{\!\top}
 \;=\; \sum_{R} \big(R^\top\mathbf h_2\big)\big(R^\top\mathbf h_2\big)^{\!\top},
\qquad I_k = \frac{m_k}{\sum_{j\in G} m_j}\, I_G ,
```

{source}`rietx.crystallography.symmetry.lattice_coincidences`

an identity between integer matrices. It reproduces GSAS-II's per-Laue-class
rules in every class {cite}`toby2013`. Each member $k$ is drawn at its share by
multiplicity $m_k$, which is equal $F^2$, since a Pawley intensity is the whole
peak. The share is drawn, never measured: a member's esd is infinite, and the
group's sum and its esd are recorded as a `MergedGroup`. A phase whose model
reads $hkl$ rather than $d$ keeps one column per member, since its members'
peaks differ: a Stephens strain block, a peak equation, satellites or a magnetic
component.

Columns whose primary-line centres sit within
{{ PAWLEY_OVERLAP_FWHM_FRAC }} × their mean FWHM form an overlapped group. By
default nothing restrains a group's split, as in TOPAS and MAUD: the data alone
set it (weight $\lambda_g$ = {{ PAWLEY_OVERLAP_LAMBDA }}, WP-2062). Any
restraint toward equal $F^2$ pulls the cell toward the equal split. On a
pseudo-symmetric cell it also reports a monoclinic $\beta$ the data cannot
determine as determined. Where the data cannot split a group, the covariance
discards that direction, the members' esds are absent, and the group comes
back flagged `PAWLEY_OVERLAP_UNRESOLVED`. A weight $\lambda_g > 0$, passed to
the builder below, adds one soft row per member $k$ of a group $g$,

```{math}
:label: fm-pawley-split

r_{gk} \;=\; \frac{\sqrt{\lambda_g}}{s_g}
  \Big(I_k - \frac{m_k}{\sum_{j\in g} m_j}\textstyle\sum_{j\in g} I_j\Big),
\qquad s_g = \max\!\big(\bar I_g,\; \rho\, s_p\big),
```

{source}`rietx.model.forward.CompiledModel.build_pawley_restraint`

where $\bar I_g$ is the group's mean intensity when the stage starts, $s_p$ the
phase's largest on-data intensity then, and
$\rho$ = {{ PAWLEY_GROUP_SCALE_FLOOR_REL }}. The rows sum to zero, so they
leave the group's sum to the data and weigh only its split, whose esd is then of
order $s_g/\sqrt{\lambda_g}$. The floor $\rho\, s_p$ is relative to the phase, never a number of counts.
Every intensity starts flat at the pattern's median count, and a later stage
carries the last solve's (WP-2062). Until then a Le Bail seed partitioned
$\max(y_\text{obs} - y_\text{bkg}, 0)$, so a declared background above the
data emptied whole groups. With an absolute floor of $10^{-10}$ their rows
weighed $5\times10^{9}$. Column equilibration then put the group's sum out of
the trust region's reach, so the fit kept the seed's empty groups (WP-2311).
Where a phase's every on-data intensity sits on that floor, no
intensity is left to scale against. That phase gets no group rows for the stage: its splits are flat
directions the damped step leaves alone, and the next stage builds the rows
from what this one measured.

The reflection list runs 0.5° past each end of the fitted window, so that a
reflection a stage moves onto the data is modelled. A reflection with no
emission line centred on the data reaches it only through a tail, so its column
is nearly zero and its intensity is bounded below only. Each such reflection
gets one more row in the same block, a ridge toward zero,

```{math}
:label: fm-pawley-ridge

r_k \;=\; \frac{\sqrt{\lambda_r}}{s}\, I_k,
\qquad s = \max_{j\,\text{on the data}} I_j ,
```

{source}`rietx.model.forward.CompiledModel.build_pawley_restraint`

where $s$ is the pattern's largest on-data intensity when the stage starts,
over every phase fitted this way, and $\lambda_r$ = {{ PAWLEY_OFF_DATA_LAMBDA }}.
The peak's place is the stage's, as equation {eq}`fm-off-data-place` says.
An intensity the data do not determine then stays within $s$, with an esd of
that order. One the data do reach has a column far more precise than a prior
that wide. Without the ridge, a synthetic series refined one such intensity to
$10^{12}$, and TRF's step test, which is relative to $\lVert x\rVert$, ended
warm refits early (WP-1459). The result names these reflections in one
`PAWLEY_OFF_DATA_RIDGED` diagnostic per phase.

### A Pawley phase beside Rietveld phases

In a Rietveld fit, a phase with `Phase.intensities = "pawley"` takes its
intensities from the block above, and every other phase takes them from its
structure {cite}`pawley1981`. With $\mathcal R$ the phases fitted from a
structure and $\mathcal P$ the Pawley phases, the calculated pattern is

```{math}
:label: fm-pawley-mixed

y_i \;=\; b_i \;+\; \sum_{p \in \mathcal R} S_p \sum_{k} m_k \lvert F_k\rvert^2
 L_k\, \Omega_{ik} \;+\; \sum_{p \in \mathcal P} \sum_{k} I_k\, \Omega_{ik},
```

{source}`rietx.model.forward.CompiledModel.phase_peaks`

where $L_k$ collects the Lorentz-polarisation, absorption and extinction
factors and the line weight, and $\Omega_{ik}$ is the profile. The block holds
the Pawley phases' columns alone. A Pawley phase's atoms, scale and texture
are fixed, because its $I_k$ absorb them. Its intensities start flat, as a
Pawley fit's do. It has no weight fraction,
since no structure gives its $Z M V$, so the other fractions are relative
among the phases in $\mathcal R$ {cite}`hill1987`.

(sec-peak-equations)=
## Peak equations

A peak equation adds a term written by the user to reflection $k$ of phase $p$
at emission line $l$, evaluated at that reflection's indices, multiplicity,
d-spacing and Bragg angle {cite}`stinton2007`, and at the line's wavelength
$\lambda_l = 2d\sin\theta$. A size term written as $y\lambda_l/\cos\theta$ is
then Scherrer's {eq}`ms-scherrer` at every line and every wavelength with one
$y$. With $g$, $q$, $\ell$, $s$ and
$f$ the values of the `gauss_fwhm`, `gauss_fwhm_squared`, `lor_fwhm`, `shift`
and `intensity_factor` equations, each zero (or one, for $f$) where it is not
declared, the reflection's widths, position and intensity become

```{math}
:label: fm-peak-equation

\Gamma_{G,pkl}^2 = \Gamma_{G,\mathrm{built\text{-}in}}^2 + g^2 + q,\quad
\Gamma_{L,pkl} = \Gamma_{L,\mathrm{built\text{-}in}} + \ell,\quad
2\theta_{pkl} = 2\theta_{\mathrm{drawn}} + s,\quad
I_{pk} \to f \cdot I_{pk}.
```

{source}`rietx.model.forward.CompiledModel.phase_term`

Gaussian terms add in variance and Lorentzian ones in FWHM, the composition the
built-in terms already follow, and $f$ multiplies the intensity of
{eq}`fm-rietveld`. The
Gaussian sum is floored as the built-in one is, so a negative $q$ is legal while
the total stays above zero. An instrument-level `shift` reads the angle alone and
is added to every phase's position before the phase's own `shift`, whose
`two_theta` is that drawn position. An instrument-level `tail_extent` sets the
length of the one-sided tail each line is convolved with, read at the drawn
position ({ref}`the tail <sec-prof-tail>`). Each coefficient $c$ of an equation is a
parameter, and its Jacobian column is exact: the chain rule through the
equation's own derivative $\partial v/\partial c$ and the peak function's
partials in position, Γ and η, with the TCH partials
$\partial(\Gamma, \eta)/\partial(\Gamma_G, \Gamma_L)$ differentiated from
{cite}`thompson1987`. A reflection is one representative of its Laue orbit, so
an equation must give every image of the orbit one value; the compile refuses
one that does not.

An equation may read a table $G$ the user supplies, with nodes
$x_0 < x_1 < \dots < x_{n-1}$ and values $G_i$, as a function of any
expression $u$. Between two nodes it is the straight line through them, and
outside the nodes it holds the end value:

```{math}
:label: fm-peak-equation-table

G(u) = G_{i-1} + \frac{G_i - G_{i-1}}{x_i - x_{i-1}}\,(u - x_{i-1})
\quad (x_{i-1} \le u < x_i),\qquad
\frac{\partial G}{\partial c} = \frac{G_i - G_{i-1}}{x_i - x_{i-1}}\,
\frac{\partial u}{\partial c}.
```

{source}`rietx.params.expression.table_slope`

The slope is that of the segment $u$ falls in, and zero outside the nodes. It
jumps at each node, as the derivative of `abs` jumps at zero. No frozen
quantity depends on the segment, so the segment follows $u$ during a solve.

## The residual row layout

The residual carries four blocks of rows, and the data is the first. The
layout,

```{math}
:label: fm-rows

r \;=\; \bigl[\; \text{data} \;\big|\; \text{background penalty}
\;\big|\; \text{Pawley restraint} \;\big|\; \text{soft restraint} \;\bigr],
```

{source}`rietx.model.rows`

is defined once, in `rietx.model.rows`. Every builder consumes it: the numpy
residual, the numpy Jacobian's row offsets, and the traced jax/torch residuals.
The data rows are $\sqrt{w_i}\,(y_{\mathrm{obs},i} - y_{\mathrm{calc},i})$. The
remaining blocks are described with the background models
({ref}`ch-background`) and the restraints ({ref}`ch-parameterisation`).

## Discreteness frozen per stage

Four things are computed when a stage is compiled and never change during a
least-squares run: the reflection list, the per-atom symmetry-operator subsets,
the per-(line, reflection) evaluation windows, and the FCJ quadrature node
counts. A window extends ±(k(η) · estimated FWHM + a floor + the FCJ smear
extent), with k(η) sized so that the discarded pseudo-Voigt area stays at or
below {{ WINDOW_AREA_TOL }} (`rietx.model.forward.window_fwhm_mult`). That is
a declared stage's fraction. A plan's closing stage, a stage run by hand and
any model evaluated outside a fit use {{ CLOSING_WINDOW_TOL }}. Each phase's
reflections are generated 0.5° past either edge of the range
(`rietx.model.forward.REFLECTION_MARGIN_DEG`), so a peak centred outside
the range still adds its tail.

Node positions and weights follow the parameters, smoothly. Freezing everything
else keeps the residual smooth for finite-difference and autodiff Jacobians.
Regeneration happens between stages.
