(ch-estimation)=
# Estimation

This chapter states what the least-squares fit minimises, how each agreement statistic is computed, and how a plan stages and solves the fit. It also states how the report reads the converged fit and ranks the next parameter to free.

## Objective and weights

```{math}
:label: est-obj

S(\theta) \;=\; \sum_i w_i \bigl(y_{\mathrm{obs},i}
- y_{\mathrm{calc},i}(\theta)\bigr)^2,
\qquad w_i = 1/\sigma_i^2,
```

{source}`rietx.optimize.least_squares`

minimised over the residual rows of {eq}`fm-rows` {cite}`rietveld1969`.
Weights come from the data file's esd column when it has one;
Poisson $\sigma = \sqrt{\max(y, 1)}$ is only the fallback for bare counts.

The Jacobian is assembled column by column, exact wherever it can be:
linear for the background; analytic for per-peak position, width, mixing
and intensity, for coordinates, anisotropic ADPs, Biso and occupancy over
the frozen operator subsets (ties across atoms and distortion modes
included), for magnetic moments and for the FCJ apertures; a forward
difference otherwise.
Under a differentiable backend the same residual is traced and columns
come from forward-mode autodiff, whose cost scales with the parameter
count {cite}`nocedal2006`; every backend is held to per-column agreement
with the analytic Jacobian.

## Agreement statistics

Defined per Toby {cite}`toby2006`:

```{math}
:label: est-indices

R_{wp} = \sqrt{\frac{\sum w (y_o - y_c)^2}{\sum w y_o^2}}, \qquad
R_{\exp} = \sqrt{\frac{N - P}{\sum w y_o^2}}, \qquad
\chi^2_{\mathrm{red}} = \frac{\sum w (y_o - y_c)^2}{N - P},
```

{source}`rietx.optimize.statistics`

Here $y_o$ and $y_c$ are the observed and calculated intensities at a channel,
and $w$ is its weight. $N$ is the number of fitted channels and $P$ the number
of refined parameters, so $N - P$ is the degrees of freedom. Also defined are
$\mathrm{GoF} = \sqrt{\chi^2_{\mathrm{red}}} = R_{wp}/R_{\exp}$ and
the background-subtracted $R_{wp}$ variant Toby recommends when the
background carries much of the raw intensity. The Durbin-Watson statistic
on weighted residuals {cite}`hillflack1987` flags serial correlation
($d \approx 2$ ⇒ uncorrelated). Hill and Flack test it against the 0.1 %
significance point $Q$:

```{math}
:label: est-dw-q

d = \frac{\sum_{i=2}^{N} (\Delta_i - \Delta_{i-1})^2}{\sum_{i=1}^{N} \Delta_i^2},
\qquad
Q = 2\left[\frac{N - 1}{N - P} - \frac{z}{(N + 2)^{1/2}}\right]
```

{source}`rietx.optimize.statistics.durbin_watson_q`

$\Delta_i$ is the weighted residual at fitted channel $i$ and $z =$
{{ HILL_FLACK_Z }} the normal 0.1 % point. Below $Q$, neighbours share a sign
more often than chance allows. rietx reads this once, as a decision, and
{doc}`../concepts/fit` says which.

Across the shipped corrections, $\Delta R_{wp}$ recurs as a poor judge of a
physical improvement ({ref}`ch-corrections`, {ref}`ch-method`). These indices
measure agreement, and correctness is a separate question.

## Structure agreement indices

Those indices compare profiles. The two that compare the *structure* are
unweighted sums over reflections {cite}`mccusker1999` (their equations 13 and 14):

```{math}
:label: est-structure-r

R_B = \frac{\sum_{hkl} \bigl| I_o - I_c \bigr|}{\sum_{hkl} \bigl| I_o \bigr|},
\qquad
R_F = \frac{\sum_{hkl} \bigl| |F_o| - |F_c| \bigr|}{\sum_{hkl} |F_o|},
\qquad I_{hkl} = m\,|F_{hkl}|^2,
```

{source}`rietx.optimize.statistics.structure_r_factors`

with $m$ the reflection multiplicity, so $|F| = \sqrt{I/m}$ and $R_F$ is the
index a single-crystal $R$ is comparable with. Powder data measure neither sum
directly. $I_o$ is the net observed profile, $y_{\mathrm{obs}} - y_{\mathrm{bkg}}$,
partitioned in proportion to $I_c$ {cite}`rietveld1969`, evaluated
once on the converged structural model. Points below the background count with
their sign, so a weak reflection's $I_o$ can be negative, and its $|F_o|$ is then 0. Dropping
those points, as rietx did before version 1.16 and GSAS-II does, makes every $I_o$ read
high at low counts. Two consequences follow from the
definition itself.

Both indices are biased towards the model being tested, because a wrong model
receives the intensity it predicted. The paper introduces them for monitoring a
structure's improvement, and not for judging one in isolation. Both are also
unweighted, so a reflection the weighted fit barely constrains counts as much as
one that dominates it. No weighted variant is computed here, and a trace phase's
$R_B$ does not compare with the major phase's.

A reflection enters both sums where a fitted point lies within half its FWHM of
the centre of its primary line. A reflection centred past the end of the range, or inside an excluded
region, leaves only a tail on the data. Its $I_o$ would be the counts under the
tail over the tail's calculated share, which is mostly noise.

## The effective observation count

$N$ in {eq}`est-indices` counts profile steps, and the steps across one peak
are repeated measurements of one number. Only the integrated intensities of
individual reflections are unique observations {cite}`mccusker1999`, and
overlap reduces even those: two reflections at one $2\theta$ are one
observation, and two that partly overlap lie between one and two, because the
profile shape still says how to split them. Altomare et al.
{cite}`altomare1995` make that a count,

```{math}
:label: est-mind

M_{\mathrm{ind}} = \sum_k \frac{I'_k}{I_k},
\qquad
I'_k = I_k - \int_{\chi_k} |F_k|^2\, G(\Delta 2\theta_k)\, \mathrm{d}(2\theta),
```

{source}`rietx.optimize.statistics.effective_observations`

where $G$ is the symmetric profile of {ref}`ch-profiles` and $\chi_k$ is the
part of reflection $k$'s own interval ($\pm${{ EFFECTIVE_OBS_ALPHA }} FWHM) on
which some overlapping reflection stands higher. An isolated line contributes 1
and the weaker of an exactly coincident pair contributes 0, so the pair is one
observation. The guideline built on it asks for at least
{{ OBS_PER_PARAMETER_MIN }} and preferably {{ OBS_PER_PARAMETER_PREFERRED }}
effective observations per structural parameter. Those are the ones that
move an atom, whatever their names: an atom's own coordinates, occupancy and
displacement, and a mode amplitude, a named variable or a rigid body's pose
that drives them. Peak positions rather than intensities pay for the cell,
profile and background terms.

The estimate is not a theorem, and both papers say so: the approach "may not
have a rigorous basis". Its own $\alpha$ is a case in point. The paper's check
at $\alpha = 4$ lands 6.5 % lower on average, so the value tabulated at
$\alpha = 2$, reported here for comparability with it, runs a little
generous.


## Staged strategy and series

Parameter groups are freed cumulatively in the IUCr-guideline order
{cite}`mccusker1999`: scale and background first, then peak positions, then
profile widths. The discrete model state is regenerated between stages and
frozen within them. A series of related patterns (an in-situ ramp, a parametric
sweep) is chained by warm starts, and the result is a parameter trajectory,
path-dependent by construction. The chain can be run in both directions, and
parameters the two runs disagree on are flagged. That is the one check
separating a measured trajectory from an ordering artefact. Parametric
refinement {cite}`stinton2007` is the other route: every pattern in one joint
residual, with a parameter held to a declared function of each pattern's
coordinates ({ref}`par-parametric-section`).

A plan's last declared stage converges at the solver's tolerance even though
the closing stage polishes its answer. A stage computes on peak windows frozen
at its start. A stage stopped at 1e-6 can stop where a parameter has widened
the peaks past those windows, and the intensity outside them drops out of the
model. On the hostile series' cpd-1b, the warm stage stopped that way with the
axial ratio S/L at 555, where real instruments sit near 0.01-0.05. At 1e-9 the
same stage reached 0.014. The closing stage at 555 recompiled about 1 600 times
the work and ran for tens of minutes. Converging the last declared stage costs
1.04-1.07 times the evaluations on the four acceptance protocols, and moves no
answer by 0.001 esd.

## Solvers

The default driver is a bounded Levenberg-Marquardt. scipy's Trust Region
Reflective, the previous default, stays available as `solver="trf"`. The
Levenberg-Marquardt driver implements Coelho's adaptive Marquardt
constant {cite}`coelho2018`, with the system diagonally pre-conditioned. That
pre-conditioning makes λ dimensionless and lets the published constants
transfer. Each damped step solves

```{math}
:label: est-lm-step

\begin{aligned}
\Delta \;=\; &\mathop{\mathrm{arg\,min}}_{\Delta}\;
  \tfrac12\,\Delta^\top \bigl(A + \lambda D^2\bigr)\,\Delta
  - b^\top\Delta \\
&\text{subject to}\quad \ell \le \theta + \Delta \le u
  \quad\text{and}\quad T(\theta + \Delta) + c \ge 0,
\end{aligned}
```

{source}`rietx.optimize.lm._solve_constrained_step`

with $\ell$ and $u$ the declared limits and the rows $T\theta + c \ge 0$
described below. $D$ is diagonal, and $D_{ii}$ is the largest norm column $i$
of $J$ has had in the stage, the scaling of MINPACK {cite}`more1978`, or the
square root of a curvature held for the parameter where that is larger (below).
Without
a row binding, the step is solved by bounded-variable least squares
{cite}`stark1995`, so a parameter the step puts on a bound lands on it. Above
128 parameters, a size only a Pawley block reaches, that solve grows too slow.
There the step is projected conjugate gradients from the Cauchy point
{cite}`more1991,lin1999`, every segment of which lowers the model. Where most
peaks overlap, those stop short of the minimum. The same bounded problem is
then solved by a primal-dual interior point
{cite}`mehrotra1992,portugal1994`, whose step count hardly grows with the
number of reflections ({source}`rietx.optimize.interior.solve_box`). The step
there until 1.9 was the bound-constrained conjugate gradient of
{cite}`coelho2005` (conjugate gradients per {cite}`hestenes1952,polak1971`).
On the Pawley fits measured, it raised the model at most damped steps and
stopped the fit on its evaluation cap. Conventions: $A = J^\top J$,
$b = -J^\top r$, and the paper's objective $S = r^\top r$ is $\chi^2$.

$D$ keeps each column's largest norm because a column can shrink towards a
point where it vanishes, as a moment angle does at a direction the symmetry
fixes. Scaled to unit norm there, that column took the longest step, and λ
rose to hold it until every parameter crawled. A column that is small from the
start of a stage has no larger norm to keep {cite}`transtrum2012`. Its
Gauss-Newton curvature $A_{ii}$ can lie orders of magnitude under the
curvature of $S$: $2.2\times10^{-5}$ against $3.4\times10^{5}$ for a moment
angle $3\times10^{-8}$ rad from such a direction. So once rejected steps have
raised λ to 100, the driver measures $\tfrac12\,\partial^2 S/\partial\theta_i^2$
by a central second difference along the parameter the last rejected step
moved furthest for its size. Where the central difference would leave the box,
as for a parameter on its bound, the difference is one-sided into the box, as
numerical differentiation does at a bound. A parameter on the face of a linear
inequality, such as the bound of a tied parameter, is measured the same way,
from the side the inequality allows. The Stephens strain cone is the exception.
Its face is a square-root kink, where no second difference reads a curvature,
so a parameter there is not measured. Where that curvature is positive and larger than
$A_{ii} + \lambda D_{ii}^2$, it replaces $A_{ii}$ for the rest of the stage, and
λ starts again. Each parameter is measured at most once a stage this way. A
held curvature is measured again before the stage may stop, and dropped if it
has turned negative. Held at a maximum, it would make the maximum read as a
minimum.

It is the default because it settles where TRF crawls. Every parameter refines
in its own units, with its declared limits as box bounds, and TRF's strictly
feasible iterates approach a bound slowly. On 14 acceptance fits each started
five ways, one fit's χ² spread by more than 1e-9 under this driver and four
under TRF. From a poor start TRF can also end in a different basin. Issue
#900's synthetic PbSO₄ frees every parameter in one stage, from a scale 2400
times too high. This driver reaches χ² 7111 with the Pb $B_{iso}$ at 1.48 Å²,
against a true 1.49. TRF stops on its iteration limit at χ² 4.5 × 10⁵, with
the Pb $B_{iso}$ at 133 Å². It reports `STAGE_MAX_ITER` and
`BISO_UNUSUALLY_LARGE`.

It also carries constraints TRF cannot. Linear inequalities on functionals of
θ are rows $T\theta + c \ge 0$, a shape no per-parameter box can express. Two
kinds exist. One is the Stephens positivity cone ({ref}`ch-microstructure`).
The other is the floor on the Gaussian width at every reflection,
{eq}`prof-caglioti-floor`. When the bounded step crosses a row, the step is
solved again over the bounds and the rows together. That is a least-squares
problem with linear inequality constraints. It is solved exactly by Lawson and
Hanson's reduction to a least-distance problem and then to non-negative least
squares {cite}`lawson1974`. A large Pawley fit first eliminates the
intensities no row reaches, each held on its floor or solved for. Where two
reflections coincide, that elimination has no unique solution, and the step is
reached through a sequence of slightly damped problems, whose damping vanishes at the
answer {cite}`rockafellar1976`. A step that crosses no row is the bounded step
unchanged. The rule before truncated the bounded step at the first row it
crossed, and that stalled wherever the optimum lay on a row's face. The
Stephens cone keeps its iterates off the face instead. A reflection's width there goes
as $\sqrt{\sigma^2(M)}$, whose slope is infinite on the face, so a column taken
on the face cannot see the way back. A step takes a cone row at most
{{ INTERIOR_FRACTION }} of the way to its face. It lands on the face only when the
step for the box alone goes past the face by at least the row's slack. This is the fraction-to-the-boundary
rule of the interior methods {cite}`coleman1996,nocedal2006`. Those methods go
almost to the face, because their residual is smooth there. Here the
tangent of the square root predicts the width after a step that halves the slack
to within 6 %, and after one that goes 99.5 % of the way it is 7 times off. An answer that
sits on a row says so. Per-stage counts of the held steps are recorded, and a
`CONSTRAINT_ACTIVE` diagnostic names the block where the last stage's answer is on it.
It is the one signal that a declared constraint was active.

Speed was measured with `examples/bench_solver.py` on four acceptance
protocols (macOS arm64, three runs). Where both drivers converge, on SRM 660c
and the 11-BM NAC pattern, this driver is 1.19–1.30× faster. It needs 78 and 35
residual evaluations there, against TRF's 83 and 51. The solve itself is a
minority of the runtime, so a faster solve alone would buy at most about
1.25×. On corundum and the four-phase cpd-2 protocol TRF stops on its
iteration limit after 906 and 3865 evaluations. This driver converges in 116
and 224, 11.6–35× faster. {ref}`ch-method` works through two places where
the Coelho papers disagree with their own text, and how measurement settled
them.


## The fp64 floor

The residual used for cost and statistics, and the parameter solve and
covariance, are always fp64 on host. A GPU backend may compute Jacobian columns
in fp32. Three properties set that asymmetry.

- The residual cancels. $\sqrt{w}(y_{\mathrm{obs}} - y_{\mathrm{calc}})$
  subtracts numbers of order 10⁵ counts to leave order 10², and fp32's ~7
  digits put an absolute error of order 10 counts into everything that reads it,
  which is ~10 % of that difference.
- The solve squares the conditioning {cite}`higham2002`:

```{math}
:label: est-cond

\operatorname{cond}(J^\top J) \;=\; \operatorname{cond}(J)^2,
```

{source}`rietx.backend.linalg64`

  so a routine Rietveld $\operatorname{cond}(J) \sim 10^4$ leaves
  $\operatorname{cond}(J^\top J) \sim 10^8$, which fp32 cannot invert at all.
  The bounded LM forms $J^\top J$ explicitly, and is the direct illustration.
- Columns are relative-accuracy tolerant. A column enters through a descent
  direction and a curvature estimate, and the trust region re-measures every
  step against a fresh fp64 cost. Measured on real hardware, an Apple-GPU
  refinement with every column in fp32 lands 3.5×10⁻⁸ Å from the numpy fp64
  cell.

## From fit to report

The FitReport reads the converged state in three layers. Layer 0 is model-free:
cumulative-χ² breakpoints localise where misfit lives {cite}`david2004`, and
unindexed peaks are listed against the tick positions of every emission line.
Layer 1 attributes per-region
misfit to profile shape derivatives. Each region passes four gates: local-χ²
significance, a local R² showing the shape basis explains the region's misfit,
resolvability on the scale-normalised Gram, and a validity radius. A global
maturity gate stands above them, so a collinear pair is declared non-separable
rather than resolved into a confident wrong singleton. Layer 2 turns attributions into actions. The
actions are advisory and carry no statistical test of their own. Whether a
freed parameter pays for itself is ΔBIC {cite}`schwarz1978`, predicted before
the fit by `Refinement.suggest` and measured after it by
`report.compare_freed` (next section). The report's thresholds are versioned
(currently {{ THRESHOLDS_VERSION }}).

## Which parameter to free next

`Refinement.suggest()` ranks every held-but-refinable parameter by the χ²
reduction one Gauss-Newton solve would obtain from freeing it, at the cost
of a single Jacobian evaluation and no solve. With $F$ the currently-free
columns, $P_F$ the orthogonal projector onto their span, $r$ the weighted
residual and $J_j$ a held parameter's column,

```{math}
:label: est-suggest

\tilde{\jmath} = (I - P_F)\, J_j, \qquad
\tilde{r} = (I - P_F)\, r, \qquad
\Delta\chi^2_j \;=\; \frac{(\tilde{\jmath}^{\top} \tilde{r})^2}
                          {\tilde{\jmath}^{\top} \tilde{\jmath}},
```

{source}`rietx.optimize.statistics.one_parameter_gains`

which is Rao's score statistic {cite}`rao1948` applied to the linearised model,
computed through the Frisch-Waugh-Lovell projection identity
{cite}`frisch1933,lovell1963`. It is exactly the drop in $\sum w\Delta^2$ that
a least-squares solve of $[F \mid J_j]$ achieves over $F$ alone. It is invariant
under any rescaling of the column, so no per-parameter step heuristics are
needed. At a converged minimum $J^\top r \approx 0$ makes every gain vanish.
GSAS-II answers the same recipe problem {cite}`toby2024` by ±δ finite
differences with per-type δ heuristics and a sign-consistency test, because its
analytic derivatives are locked inside Hessian assembly. Exact columns at the
current state make all three workarounds unnecessary.

Under the null hypothesis a gain is distributed as
$\chi^2_1 \cdot \chi^2_{\mathrm{red}}$, so a candidate is quotable only above
a noise floor of {{ SUGGEST_MIN_GAIN }} · max(χ²_red, 1). That is the 3σ point
of $\chi^2_1$, with the same floor-at-one convention as the covariance scale.
Two gates keep the ranking honest, the Layer-1 discipline one call over. The
free block absorbs some candidates' columns, and those are reported
non-separable instead of ranked, unless one is a ranked candidate's twin; the same projection caps the $1/(1-R^2)$
inflation of near-collinear gains. Indistinguishable columns form one
unresolved group with a joint gain, a tie. A bound caps a gain at
$\alpha(2-\alpha)\,\Delta\chi^2_j$, $\alpha=\min(1,d/|\delta^\ast|)$ for room $d$,
zero facing out. `best_or_none()` is `None` when evidence or ΔBIC does not choose.

A gain that clears the floor is then read as a model-selection answer, ΔBIC
{cite}`schwarz1978`, and that needs a premise the gain does not: Schwarz's
$N$ counts independent observations. A powder residual is serially
correlated, and at raw channel counts the reward term
$N\ln(\chi^2_r/\chi^2_f)$ outvotes the $\ln N$ penalty for almost any
improvement. The fit already measures the correlation, as the Bérar-Lelann
factor $f$ every esd is inflated by {cite}`berar1991`, and the penalty is
charged at

```{math}
:label: est-effective-n

N_{\mathrm{eff}} = N / f^{2}, \qquad
\Delta\mathrm{BIC} = N_{\mathrm{eff}} \ln\frac{\chi^2_r}{\chi^2_f}
                     - k \ln N_{\mathrm{eff}},
```

{source}`rietx.optimize.statistics.effective_sample_size`

the count at which, for one added parameter, the reward term is that
parameter's $t^2$ at its inflated esd, so ΔBIC is positive exactly when
$t^2 > \ln N_{\mathrm{eff}}$. It is a heuristic and not a theorem, and it is
conservative the way the esds are: white residuals still give $f \approx
1.13$. Hamilton's test {cite}`hamilton1965` takes the same $N_{\mathrm{eff}}$,
so the two verdicts are read off one count. Measured with the pre-1.6 factor on
four ~49 500-channel synchrotron fits of one occupancy, raw $N$ gave ΔBIC +36 to +211 to a
parameter each fit's own esd put within 0.76-1.89σ of zero, and
$N_{\mathrm{eff}}$ turned all four negative.

After the fit the same count prices the measured gain. `report.compare_freed`
takes the fit without a parameter and the fit with it, and returns
{eq}`est-effective-n` beside each freed parameter's $t$. The two agree for one
parameter, so their disagreement is information: a multi-parameter block whose
joint ΔBIC is positive while no member's $t$ clears 2, or an $f$ that moved
between the fits.

### A held parameter along a series

A series that holds a calibrated parameter quotes esds that assume the held
value is right. Each pattern then reports, for every held path, how far its
data would move that value if it were freed alone beside the fit's free
parameters. The same projection gives the Gauss-Newton step and the esd the
freed fit would quote, since $[(J^\top J)^{-1}]_{jj} = 1/\tilde{\jmath}^{\top}\tilde{\jmath}$,
so the step over its esd is

```{math}
:label: est-held-shift

\frac{\delta_j}{\sigma_j} \;=\;
-\,\frac{\tilde{\jmath}^{\top} \tilde{r}}
        {\sqrt{\bar\chi^2\, \tilde{\jmath}^{\top} \tilde{\jmath}}},
\qquad \bar\chi^2 = \min(\chi^2_{\mathrm{red}},\, 1),
```

{source}`rietx.optimize.statistics.one_parameter_shifts`

the signed square root of {eq}`est-suggest` over $\bar\chi^2$. It is the
shift/esd of the freed fit's first cycle {cite}`mccusker1999`, with the esd
read as the convergence test reads it: no Bérar-Lelann factor, and
$\chi^2_{\mathrm{red}}$ at no more than 1, so the misfit a wrong held value
causes cannot widen the esd and hide it. On a synthetic LaB₆ ramp with the
zero shift held 2×10⁻⁴° from the truth it read −15 to −19 on all seven
patterns, and a refit freeing it moved it by the predicted number of esds to
within 0.03 %. Held at the truth it read between −2.1 and +1.6.
`SeriesEntry.held_shift_over_esd` carries it with no threshold.
