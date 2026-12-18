(sec-prof-tail)=
# One-sided tail

A tail is the second line shape rietx draws by convolving the pseudo-Voigt
{eq}`prof-pv` with an instrument kernel; the first is the monochromator box
{eq}`prof-box-sharp`.

## The kernel and its extent


A flat specimen spreads each line to one side. X-rays that enter the specimen
are diffracted below its surface and reach the detector displaced, and the
beam's footprint on a tilted plate lights a strip whose ends lie at different
distances from the focusing circle. Each effect moves part of a line's
intensity by an amount of one sign, so the line acquires a tail on one side
only. Transparency decays as an exponential in the depth, which gives the
exponential profile of Cheary and Coelho {cite}`cheary1992`. rietx convolves
the line with that exponential, truncated where it has fallen to
{{ TAIL_TRUNCATION }} of its value at the line:

```{math}
:label: prof-tail-kernel

K_m(s) = \frac{\kappa\,e^{-\kappa |s|}}{1 - e^{-\kappa|m|}}
\quad\text{for } s \text{ between } 0 \text{ and } m,\ \text{else } 0,
\qquad \kappa = \frac{\ln 1000}{|m|},
```

{source}`rietx.model.profiles.tail`

in degrees $2\theta$. The extent $m$ is signed: $m < 0$ puts the tail on the
low-angle side, which is where transparency and a footprint put it. At
$s = m$ the kernel has fallen to {{ TAIL_TRUNCATION }} of its value at
$s = 0$, so its normalisation is the same for every $m$ and its area is one.
Its vertex, $s = 0$, sits at the reflection's position, so the tail moves the
line's centroid by {{ TAIL_MEAN_FRACTION }}$\,m$.

The extent is an instrument peak equation with the target `tail_extent`
({ref}`sec-peak-equations`), read at the angle each line
is drawn at:

```{math}
:label: prof-tail-extent

m = f(\theta, 2\theta;\ c_1, c_2, \dots),
```

{source}`rietx.model.forward.CompiledModel.tail_extents`

where $2\theta$ is the drawn position and $\theta$ half of it in radians, so
each emission line reads its own angle and a zero shift or a cell change moves
the tail with its line. The coefficients $c_k$ refine like any other, and
each column is exact: $\partial y/\partial c_k$ is the line's intensity times
$\partial m/\partial c_k$, the expression's own gradient, times
$\partial\Omega_m/\partial m$.

## The convolved line

The line is the pseudo-Voigt $P$ of {eq}`prof-pv` convolved with the kernel,
$\Omega_m(x) = \int K_m(s)\,P(x - s)\,ds$. Since $P$ is even, a mirror takes
$m < 0$ onto $m > 0$: $\Omega_m(x) = \Omega_{|m|}(-x)$. The untruncated
one-sided exponential convolved with each component of $P$ has a closed form,
and the truncation at $|m|$ is the same convolution started again from $|m|$
with weight {{ TAIL_TRUNCATION }}:

```{math}
:label: prof-tail-closed

\Omega_{|m|}(y) = \frac{E(y) - 0.001\,E(y - |m|)}{0.999},
\qquad E = \eta\,E_L + (1 - \eta)\,E_G,
```

```{math}
:label: prof-tail-halves

E_G(y) = \frac{\kappa}{2}\,e^{-y^2/2\sigma^2}\operatorname{erfcx}\!\left(\frac{\kappa\sigma^2 - y}{\sigma\sqrt 2}\right),
\qquad
E_L(y) = -\frac{\kappa}{\pi}\operatorname{Im}\bigl[e^{Q}E_1(Q)\bigr],
\quad Q = -\kappa y + \tfrac{i}{2}\kappa\Gamma,
```

{source}`rietx.model.profiles.tail.pv_tail`

with $\sigma = \Gamma/\sqrt{8\ln 2}$, so one $\Gamma$ serves both halves as it
does in {eq}`prof-pv`. These are the decay halves of the back-to-back
exponentials of {cite}`vondreele1982`, in the limit of an instantaneous rise,
evaluated with the same scaled $\operatorname{erfcx}$ and $E_1$ as the
time-of-flight profile ({ref}`sec-tof-profiles`). The partials take the same
pieces; with $f$ the component's own profile, $\partial E/\partial y =
\kappa\,(f - E)$, and $\partial\Omega_m/\partial m$ chains
$\partial\kappa/\partial|m| = -\kappa/|m|$ through both evaluations
{source}`rietx.model.profiles.tail.pv_tail_derivs`.

## Near zero extent

As $|m| \to 0$ the rate $\kappa$ grows without bound, and the closed form's
partial in $m$ becomes a difference of terms that cancel. Below
{{ TAIL_SERIES_RATIO }} of the FWHM the line is instead the
{{ TAIL_GAUSS_ORDER }}-point Gauss rule of the kernel's own weight,
$e^{-t\ln 1000}$ on $t \in [0, 1]$ {cite}`golub1969`:

```{math}
:label: prof-tail-rule

\Omega_m(x) = P(x) + \sum_k W_k\,\bigl[P(x - m\,t_k) - P(x)\bigr],
\qquad \sum_k W_k = 1,
```

{source}`rietx.model.profiles.tail.pv_tail`

which reads $m$ with its sign and gives the pseudo-Voigt exactly at $m = 0$.
At the switch the two branches agree with 40-digit numerical convolution to a
few parts in $10^{11}$ of the slope's peak (`tests/test_exponential_tail.py`).
Unlike the box's, the tail's column does not vanish at $m = 0$: there
$\partial\Omega_m/\partial m = -\langle t\rangle\,\partial P/\partial x$, a
shift's column. A tail first moves its line and only then changes its shape,
so an extent freed from zero has a gradient, and a shift with the same angle
law is told apart from it only by the shape, at second order.

## What a tail changes beside the line

The term is opt-in and off when no `tail_extent` equation is declared. Off,
the model compiles the earlier code path, so every earlier number is
reproduced bit for bit. A declared tail is drawn whatever its value. Its
windows widen by $|m|$ each way, as the axial-divergence smear's do, and by the stage's movement slack
when a coefficient is free. The Pawley overlap grouping, the observation
count's interval and the width check against the data's measured widths read
the tailed line's own FWHM, found numerically on
$\Omega_m$; it grows far more slowly than $\Gamma + |m|$, reaching about
$2\Gamma$ to $2.5\Gamma$ at $|m| = 10\,\Gamma$.

{source}`rietx.model.profiles.tail.tailed_fwhm`

The axial-divergence quadrature of {eq}`prof-fcj-integral` sums shifted $\Omega_m$ in place of shifted $\Omega$.
A tail beside a live monochromator box, `shape = "voigt"`, a phase-level
`tail_extent` and a flight-time bank are each refused. A tail is an instrument
term: refine it on a standard and carry it with
`rietx.save_instrument_profile`, which writes it.

TOPAS offers the same kernel as its `exp_conv_const` convolution with an
equation for its length, and the {{ TAIL_TRUNCATION }} truncation is its
convention (Technical Reference, the convolution keywords). GSAS-II models
only the shift transparency causes on a monochromatic line. The term is *not
yet validated*: rietx holds no independent measurement of an instrument's
line shape to compare it with.
