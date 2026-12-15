(ch-profiles)=
# Peak profiles

This chapter gives the shape and width of one peak, and how the instrument's width and the sample's combine.

(sec-width-split)=
## The instrument ⊕ sample width split

⊗ is convolution. A measured line is the specimen's line convolved with the
instrument's, so the shape to approximate is a Voigt, a Gaussian ⊗ Lorentzian.
That convolution is never evaluated as an integral. The default profile
approximates it by the linear blend of {eq}`prof-pv`. The opt-in exact shape is
the closed form of {eq}`prof-voigt`. The one convolution this chapter does
integrate is the axial divergence of {eq}`prof-fcj-integral`.

⊕ is shorthand for the rule convolution imposes on the widths. The Gaussian and
Lorentzian component widths each carry an instrument part and a sample part.
Gaussian variances add, and Lorentzian FWHMs add. So "instrument ⊕ sample"
means a specimen contribution combined with an instrument contribution by that
rule, and never two numbers of degrees added together.

The two widths below are full widths at half maximum, in deg 2θ. The Gaussian
one is written as a law for its square, because the variance is what adds, and
that is where its deg² come from.

```{math}
:label: prof-caglioti-g

\Gamma_G^2(\theta) \;=\; (U + U_s)\tan^2\theta + V\tan\theta + W
+ \frac{P}{\cos^2\theta}
\qquad [\deg^2 2\theta]
```

{source}`rietx.model.profiles.caglioti.gaussian_fwhm`

$U, V, W$ are the instrument resolution function {cite}`caglioti1958`. The
sample adds a Gaussian microstrain term $U_s\tan^2\theta$ and a Gaussian size
term $P/\cos^2\theta$ {cite}`larson2004,thompson1987`.

$\Gamma_G^2$ is a variance, so the physical constraint is on the sum and not on
its coefficients:

```{math}
:label: prof-caglioti-positive

\Gamma_G^2(\theta) \;>\; 0
\qquad \text{for every } \theta \text{ in the fitted range}
```

{source}`rietx.strategy.staged.check_resolution_positive`

Each coefficient separately may be negative. A negative $V$ is the ordinary
sign of a focusing geometry, and the schema bounds allow it. What the sum
cannot do is go below zero where a peak is being fitted, because the width
there would be the square root of a negative variance.

Nothing raises when it does. `gaussian_fwhm` clamps $\Gamma_G^2$ to a small
floor to keep the root real, so the model reports a resolution some four orders
finer than any goniometer and the fit goes on converging. The condition above
is therefore checked as a guard rather than enforced as a bound, and a fit that
trips it reports `RESOLUTION_NOT_POSITIVE`. Read that as "these resolution
parameters are not quotable", the same reading
`STEPHENS_STRAIN_NOT_POSITIVE` has and for the same reason: a variance left its
physical set, and the widths built on it are not measurements.

$W$ has a floor of its own. Its lower bound is the clamp itself, $\varepsilon$ =
{{ MIN_GAMMA_G2 }} deg², and not 0. Under the clamp every Gaussian width column
is exactly zero. The default Levenberg-Marquardt driver puts a parameter
exactly on its bound when the data push it there ({ref}`ch-estimation`,
§ Solvers). With a floor of 0, a stage freeing $W$ while $U$ and $V$ were near
0 put $\Gamma_G^2$ under the clamp at every point, and the stage stopped there.
With $U$ and $V$ at 0, $W$ on its floor holds $\Gamma_G^2$ at $\varepsilon$,
and a step up in $W$ still widens every peak. A stored or passed
lower bound under the floor is raised to it when the profile is built, and a
value under it is raised with it. GSAS-II clamps the same way, but its solver
takes no bounds, so no step lands on a floor there. The floor holds $W$ and
not the sum. A negative $U$ or $V$ can still take $\Gamma_G^2$ under the
clamp.

So the driver also holds the sum on a single-pattern fit. Each reflection on
the data adds one row to its linear inequalities ({ref}`ch-estimation`,
§ Solvers):

```{math}
:label: prof-caglioti-floor

\Gamma_G^2(\theta_{hkl}) \;\ge\; \varepsilon
\qquad \text{for every reflection } hkl \text{ on the data}
```

{source}`rietx.optimize.least_squares.gaussian_width_inequalities`

$\Gamma_G^2$ here includes the phase's Gaussian size and strain terms, and the
angles are those of the cell at the start of the stage. It includes a peak
equation's Gaussian term wherever that term is exact at those angles: an
equation whose coefficients are held, or one affine in its free coefficients.
Any other equation term is left out of the row. A joint fit builds
each pattern's rows. TRF builds no rows, and neither does a reflection that
starts under the clamp. The guard above stays the check for those.

```{math}
:label: prof-caglioti-l

\Gamma_L(\theta) \;=\; \frac{X + X_s}{\cos\theta} + (Y + Y_s)\tan\theta
\qquad [\deg 2\theta]
```

{source}`rietx.model.profiles.caglioti.lorentzian_fwhm`

$\Gamma_L$ is a width, so it must not go below zero. $X$ has a floor of 0,
because as $\theta \to 0$ the $\tan\theta$ term vanishes and the
instrument's $\Gamma_L$ is $X$ itself. $Y$ has no floor of its own. A
negative $Y$ is legitimate wherever $X$ carries the width. The default driver
holds the sum on a single-pattern fit, one more row per reflection on the
data:

```{math}
:label: prof-lorentzian-floor

\Gamma_L(\theta_{hkl}) \;\ge\; 0
\qquad \text{for every reflection } hkl \text{ on the data}
```

{source}`rietx.optimize.least_squares.lorentzian_width_inequalities`

$\Gamma_L$ here includes the phase's Lorentzian size and strain terms, and a
`lor_fwhm` peak equation's term under the same rule as the Gaussian row. An
anisotropic strain block adds a term its own cone keeps at or above zero, so
the row leaves it out. TRF builds no rows. Below zero the pseudo-Voigt mixing
parameter turns negative and the line is no longer a peak shape, so
`RESOLUTION_NOT_POSITIVE` reports where the instrument's $\Gamma_L$ falls below
zero in the fitted range.

```{warning}
Conventions here are documented by physics and not by letters. The
$1/\cos\theta$ terms (and the $1/\cos^2\theta$ variance term) carry Scherrer
crystallite-size broadening, and the $\tan\theta$ terms (and $\tan^2\theta$)
carry microstrain. The letter assignments differ between codes. GSAS uses
X = size and Y = strain, and FullProf swaps them. Transfer a value by matching
the $\theta$-law, never the letter.
```

{ref}`sec-width-as-size` reads either $1/\cos\theta$ coefficient back as a
crystallite size, and says why $U$ and $W$ have no size to read. Anisotropic
(hkl-dependent) sample broadening is in {ref}`ch-microstructure`.

(sec-resolution-determined)=
### When $U$, $V$ and $W$ are determined at all

The two laws above are fitted together, so how well each is determined depends
on how much of the peak it carries. On high-resolution data the peaks are
predominantly Lorentzian, and there the Gaussian parameters are poorly
constrained: "unconstrained refinement of the Gaussian parameters $U$, $V$ and
$W$ may lead to nonphysical results, or at worst, complete failure of the
refinement" {cite}`mccusker1999`. The same source gives the remedy, and it is
not a limit on the width. Apply a constraint, or hold the parameters at the
instrumental values.

The converse holds for constant-wavelength neutron data, where the instrument
dominates the profile and the same paper finds the same three parameters
well determined by refinement. So the question is about the character
of the pattern rather than the size of the widths, and any single bound on
width would have to be wrong for one technique or the other.

rietx therefore reports rather than bounds. A fit that frees $U$, $V$ or $W$ on
a pattern where $\Gamma_L$ exceeds $\Gamma_G$ at more than half the fitted
points gets a `RESOLUTION_UNCONSTRAINED` diagnostic. "Predominantly" is a
comparison between two computed widths, so no calibrated constant enters. The
workflow that implements the paper's remedy is in Part 1: calibrate on a
standard with its certified cell held fixed, save the profile, and load it
before the sample fit.

(sec-strain-cap)=
## The strain width bound

Nothing in $Y_s\tan\theta$ stops at a physical strain. Past some width the
phase's lines are flat across the whole scan. They are then degenerate with the
background, they starve whatever they overlap, and the covariance loses
conditioning. Measured on a 248-pattern in-situ reduction series, $Y_s$ reached
$1.1\times10^{5}$ where the reference protocol for the same data used 0.3.

$Y_s$ therefore carries a default upper bound derived from the pattern itself
rather than from any material, and so does $U_s$, the same width squared:

```{math}
:label: prof-strain-cap

Y_s \;\le\; Y_{\max}, \qquad U_s \;\le\; Y_{\max}^2,
\qquad
Y_{\max} \;=\; \frac{f\,(2\theta_{\max} - 2\theta_{\min})}{\tan\theta_{\max}}
\quad [\deg 2\theta]
```

{source}`rietx.params.vector.strain_cap`

with $2\theta_{\min}, 2\theta_{\max}$ the ends of the fitted range (excluded
regions removed, since an excluded interval was not measured). $f$ is the
fraction of that range one term is allowed to spend, and rietx sets it to
{{ STRAIN_CAP_RANGE_FRACTION }}. $U_s$ takes the square because it is a
variance. At $f = 1$ the strain term alone would contribute one whole range's
worth of FWHM at the pattern's highest $\theta$, so the bound says that a line
wider than the interval it was measured over is not a line. The rule is
dimensional and self-scaling. A 15–80° lab scan and a 0.5–50° low-angle scan get
different bounds out of it, and no calibrated constant enters.

```{warning}
This bounds the numerics and not the strain. It sits two orders of magnitude
above anything a specimen produces (≈ 83 deg on a 10–80° scan), so it makes no
judgement about whether a width is believable. That judgement is the
`STRAIN_UNUSUALLY_LARGE` diagnostic, which fires above
{{ STRAIN_FLAG_WIDTH }} deg, the top of a corpus of 606 solved refinements, and
bounds nothing. Nanocrystalline and heavily defective specimens refine into that
tail legitimately. Treat a flag there as a number to check.
```

The bound is applied at the optimiser interface for one stage, and never on the
stored parameter. Two properties follow.

* It is armed only on a term that has already reached it. A finite bound changes
  the trust-region step in a coordinate even where nothing approaches it, so a
  fit whose strain stays inside {eq}`prof-strain-cap` gets no bound at all and
  is bit-identical to an unbounded build.
* A finite stored `max` is the caller's claim and outranks it, by the rule the
  per-stage cell window follows. Declaring any ceiling switches the default off,
  a deliberately enormous one included.

Enforcement is per stage rather than per iteration. A stage that starts below
the bound may cross it, and the next stage pulls it back and reports `BOUND_HIT`
on the path (`RefinedParameter.at_bound` carries the same finding on the row).

(sec-tof-strain-cap)=
### The same rule on a flight-time bank

A bank's strain broadening is a flight time and not an angle: it is
$\Delta T = \mathrm{DIFC}\,\varepsilon\,d$ with $\varepsilon = \Delta d/d$ as a
FWHM ({ref}`sec-tof-profiles`), so the arithmetic changes while the rule does
not, and the term is largest at the longest fitted $d$ exactly as
$\tan\theta$ is largest at the highest $\theta$:

```{math}
:label: prof-tof-strain-cap

\varepsilon \;\le\; \frac{f\,(T_{\max} - T_{\min})}{\mathrm{DIFC}\cdot d_{\max}}
```

{source}`rietx.params.vector.tof_strain_cap`

$f$ is the same range-fraction constant as {eq}`prof-strain-cap` above
({{ STRAIN_CAP_RANGE_FRACTION }}), not a second one: one cap, spent as a
fraction of whichever axis the bank measures in.

With $\mathrm{DIFA} = \mathrm{DIFB} = \mathrm{TZERO} = 0$ {eq}`prof-tof-strain-cap`
reads as the fitted $d$ range's own fractional width,
$\varepsilon \le f\,(d_{\max}-d_{\min})/d_{\max}$, since $T = \mathrm{DIFC}\,d$;
taking it off the flight-time window instead is what keeps it right on a bank
whose DIFA is not zero. The stored coefficient is $\varepsilon$ divided by
$\pi/360$. Generous by the same construction: a bank spanning
$d = 1.24$–$7.79$ Å caps $\varepsilon$ at 84 %, against the $10^{-3}$ a real
specimen shows.

(sec-size-cap)=
## The size coefficient bound

The size terms $X_s/\cos\theta$ and $P/\cos^2\theta$ have the same runaway
geometry as the strain terms and take the same fix. A line whose size
contribution alone is wider than the interval it was measured over carries no
information the fit could have got from the data. So the strain rule applies
with $1/\cos\theta$ in place of $\tan\theta$, evaluated where $1/\cos\theta$ is
largest:

```{math}
:label: prof-size-cap

X_s \;\le\; f\,(2\theta_{\max}-2\theta_{\min})\cos\theta_{\max}
\quad [\deg 2\theta]
```

{source}`rietx.params.vector.size_cap`

with $f$ = {{ SIZE_CAP_RANGE_FRACTION }} the range fraction. $P$ is a variance
and takes the square of the same width. On a Cu Kα 10–80° scan the bound is
≈ 54 deg. Scherrer's relation, {eq}`ms-size-coefficient` in
{ref}`sec-width-as-size`, reads that coefficient as a crystallite of
≈ 0.15 nm, so the bound limits a runaway and not a size.

```{warning}
No default bound limits the crystallite size itself. A floor of 2 nm sat
beside this bound until 1.10. It was removed because a small crystallite is
still a physical quantity, and a limit on one is yours to state with a finite
`Parameter.max`. Below about 2 nm a crystallite is a few unit cells, and
broadened Bragg peaks may not describe its pattern. The Debye scattering
equation does. The `SIZE_UNUSUALLY_SMALL` diagnostic fires below
{{ SIZE_FLAG_SIZE_NM }} nm, says so, and bounds nothing. TOPAS's `CS_L` macro
limits size to 0.3-10 000 nm, and GSAS-II clamps it to 0.001-10 µm after each
refinement. FullProf sets no limit.
```

The bound behaves as the {ref}`strain cap <sec-strain-cap>` does. It is armed only on a term that
has already reached it, a finite stored `max` outranks it, and it reports
`BOUND_HIT` when the next stage pulls a crossing back. Any fit that stays below
the bound is bit-identical to an unbounded build.

(sec-tof-size-cap)=
### The same bound on a flight-time bank

On a bank the size coefficient *is* $K/L$ in Å$^{-1}$ rather than a width in
degrees ({ref}`sec-tof-profiles`), so the bound needs no wavelength at all (the
one thing a white beam cannot supply). It is {eq}`prof-tof-strain-cap` with
$d^2$ for $d$, because a size broadening is
$\Delta T = \mathrm{DIFC}\,(K/L)\,d^2$ and is largest at the longest fitted $d$:

```{math}
:label: prof-tof-size-cap

\frac{K}{L} \;\le\; \frac{f\,(T_{\max}-T_{\min})}{\mathrm{DIFC}\cdot d_{\max}^{2}}
```

{source}`rietx.params.vector.tof_size_cap`

There is no floor on a bank either, for the reason the warning above gives on a
scan. The bound limits a runaway and not a size: a line at the bound is as
wide as the whole fitted window, far wider than any real crystallite gives. The
Gaussian term takes the square of the same width, as it does on the angular
arm.

## Thompson-Cox-Hastings pseudo-Voigt

TCH is Thompson, Cox and Hastings, whose 1987 paper {cite}`thompson1987`
supplies the two polynomials below. The trailing Z of the class name
`ProfileTCHZ` is not theirs. That paper's own width model is one parameter per
component, $\Gamma_G = V\tan\theta$ and $\Gamma_L = X/\cos\theta$, with no $U$,
$W$ or $Y$ and nothing called $Z$. Every further letter came from the codes that
adopted the profile afterwards, the label included, and those codes disagree on
which term wears which. rietx's class holds the five coefficients
$U, V, W, X, Y$ of {eq}`prof-caglioti-g` and {eq}`prof-caglioti-l`, so read the
$\theta$-law and not the label, as the chapter's first warning already says for
X and Y. TCH's own two letters do survive it. Their $V$ is this chapter's
Gaussian $\tan\theta$ term, and their $X$ this chapter's Lorentzian
$1/\cos\theta$ one.

The default profile approximates the Voigt (Gaussian ⊗ Lorentzian) as a
linear blend with a single FWHM $\Gamma$ [deg 2θ] and a mixing fraction
$\eta$. Its argument is the offset $x = 2\theta - 2\theta_k$ from reflection
$k$'s Bragg position:

```{math}
:label: prof-pv

\mathrm{pV}(x) \;=\; \eta\, L(x; \Gamma) + (1 - \eta)\, G(x; \Gamma),
```

```{math}
:label: prof-tch-gamma

\begin{aligned}
\Gamma^5 = \Gamma_G^5
&+ 2.69269\, \Gamma_G^4 \Gamma_L + 2.42843\, \Gamma_G^3 \Gamma_L^2 \\
&+ 4.47163\, \Gamma_G^2 \Gamma_L^3 + 0.07842\, \Gamma_G \Gamma_L^4
+ \Gamma_L^5,
\end{aligned}
```

```{math}
:label: prof-tch-eta

\eta = 1.36603\, q - 0.47719\, q^2 + 0.11116\, q^3,
\qquad q = \Gamma_L / \Gamma.
```

{source}`rietx.model.profiles.pseudovoigt.tch_gamma_eta`

### Origin and accuracy of the coefficients

The coefficients are fitted rather than derived, because a Voigt has no
closed-form width and no exact pseudo-Voigt equivalent. The two equations do not
have the same author.

{eq}`prof-tch-gamma` is TCH's, and the paper gives its origin in one clause:
"another simple series expansion derived from a set of computer-generated
convolutions" {cite}`thompson1987`. {eq}`prof-tch-eta` is older. The
pseudo-Voigt as a way of reading a line's Gaussian and Lorentzian content is
Wertheim, Butler, West and Buchanan's {cite}`wertheim1974`, and the mixing
expansion is Hastings, Thomlinson and Cox's {cite}`hastings1984`. TCH
renormalised that expansion's coefficients for the unit-area form of
{eq}`prof-pv`, and say so in the paper. The digits are transcribed from two
papers. None of them carries physics on its own, and none is a rietx constant
to tune.

Neither paper quotes an accuracy for its expansion, so the accuracy of the pair
is measured here against the exact convolution rietx ships as {eq}`prof-voigt`.
Across the whole range $0 \le q \le 1$, with the true FWHM found by bisecting
the Faddeeva Voigt (`tests/test_voigt.py`):

* {eq}`prof-tch-gamma` reproduces the true Voigt FWHM to within 0.43 %, worst
  near $\Gamma_L \approx \Gamma_G/2$, and is exact in both pure limits;
* the pseudo-Voigt built from the pair departs from the exact Voigt by at most
  1.3 % of the peak height, worst at $q \approx 0.56$.

Where that 1.3 % sits matters more than its size. At the peak centre the
departure stays under 0.25 % across the whole range. The worst of it is on the
flanks, at $x \approx \pm0.28\,\Gamma$, where a peak's position and width
derivatives live. The choice between `"tchz_pv"` and `"voigt"` is therefore not
a choice about peak heights. The exact shape has something to offer on a pattern
whose lines are neither nearly Gaussian nor nearly Lorentzian.

### What the approximation costs a refinement

The flank error moves the refined parameters that read peak shape. It was
measured on a synthetic pattern (`tests/test_voigt.py`). LaB6 under Cu Kα at
18-140° 2θ was drawn with the exact Voigt over a flat background of 100
counts, with Poisson noise. Its $\Gamma_L/\Gamma_G$ runs from 0.64 to 0.88
across the lines, near the worst case for the shape error. The pattern was
refined twice under one plan, once with each shape. Each bias below is the
pseudo-Voigt answer minus the Voigt answer, with the pseudo-Voigt fit's esd
beside it.

With 10⁴ counts in the strongest line and the instrument profile held, as in
a sample refinement:

* the Lorentzian size width `lor_size` comes out 1.4 % low (2.1 esd);
* the phase scale comes out 0.54 % high (1.6 esd);
* the cell and both Biso move by less than half an esd.

With U, V, W, X and Y refined and the cell held, as in a calibration on a
standard:

* X comes out 5.8 % low (2.5 esd);
* Y rises from zero by 0.0032° (1.7 esd);
* W comes out 5.8 % high and the La Biso 0.0090 Å² low, each inside one esd.

At 10⁶ counts the widths are still about 2.5 esd off: `lor_size` 2.8 % low and
X 7.9 % low. The bias grows with the counts. The esd does not shrink as one
over their square root, because the shape misfit enters every esd through the
fit's χ². The scale's bias falls inside one esd. A width or a calibrated
profile is the quantity to check against `"voigt"`. The cell is not.

Both component shapes are unit-area normalised, so $\int \mathrm{pV}\,dx =
1$ and the reflection intensity of {eq}`fm-rietveld` enters purely through
the prefactor:

```{math}
:label: prof-components

G(x) = \frac{2}{\Gamma}\sqrt{\frac{\ln 2}{\pi}}
\exp\!\left(-\frac{4 \ln 2\, x^2}{\Gamma^2}\right),
\qquad
L(x) = \frac{2/(\pi\Gamma)}{1 + 4x^2/\Gamma^2}.
```

{source}`rietx.model.profiles.pseudovoigt.pseudo_voigt`

## Declared extra peaks

A sample holder, a mount or an unidentified impurity may diffract the same
source as the specimen and put a sharp line where no phase in the model has one.
Such a line has no cell behind it, so it is declared rather than derived. It is
evaluated as a single unit-area pseudo-Voigt of {eq}`prof-pv`, one image per
emission line:

```{math}
:label: prof-extra-peak

y_{\mathrm{peak}}(2\theta) = A \sum_{l} g_l\,
\mathrm{pV}\!\left(2\theta - 2\theta_l;\ \Gamma,\ \eta\right),
\qquad
g_l = w_l\, \frac{\mathrm{Lp}(2\theta_l)}{\mathrm{Lp}(2\theta_0)},
```

with $2\theta_l$ the Bragg image of the declared apparent centre $2\theta_0$,

```{math}
:label: prof-extra-peak-image

\sin\theta_l = \frac{\lambda_l}{\lambda_0}\,\sin\theta_0 .
```

{source}`rietx.model.forward.CompiledModel.extra_peak_curve`

The intensity enters as an area $A$, in counts·deg. That is what a reflection
intensity is, and what the unit-area normalisation of {eq}`prof-components`
makes the prefactor mean. The line gain $g_l$ carries the line's weight and the
two lines' Lorentz-polarisation ratio. Each image diffracts at its own Bragg
angle and so carries its own Lp, and holding the bare weight instead biases the
fitted primary position by a measured amount. Line 0 is the primary, with
$w_0 \equiv 1$ and $g_0 = 1$, so $A$ is the primary line's area.

The profile deliberately carries three things less than a reflection does.

* No position correction of the specimen's reaches $2\theta_0$. Zero shift,
  displacement and transparency all describe where the specimen sits, and a
  holder at its own distance has aberrations of its own. The free centre absorbs
  them.
* No axial asymmetry. The Finger-Cox-Jephcoat convolution
  {eq}`prof-fcj-integral` describes the specimen's axial geometry, so a
  symmetric pseudo-Voigt is the honest model for an intruder.
* No structure factor, multiplicity or Lorentz factor beyond the line ratio,
  because there is no cell to compute them from.

{eq}`prof-extra-peak` therefore describes a feature and does not predict one.

The evaluation window is frozen per stage, as every window in {ref}`ch-method`
is, and it is sized from the declared bounds rather than from the current
values. Its half-width is $k(\eta_{\max})\,\Gamma_{\max} + \Delta$, with $k$
the area-tolerance multiplier of {ref}`ch-forward` and $\Delta$ the same
absolute movement slack a reflection window carries. A centre free anywhere
inside its bounds is therefore inside its frozen window by construction.


## The true Voigt, via the Faddeeva function

An opt-in shape (`Instrument.profile.shape = "voigt"`; TCHZ stays the
default) evaluates the exact convolution {cite}`armstrong1967`:

```{math}
:label: prof-voigt

V(x; \sigma, \gamma) \;=\; \frac{\operatorname{Re}[w(z)]}{\sigma\sqrt{2\pi}},
\qquad z = \frac{x + i\gamma}{\sigma\sqrt{2}},
```

{source}`rietx.model.profiles.voigt.voigt`

where $\sigma$ is the Gaussian standard deviation and $\gamma$ the Lorentzian
half-width at half maximum, both in deg 2θ. Both are recovered from the
component FWHMs of {eq}`prof-caglioti-g`-{eq}`prof-caglioti-l`. This is the one
place in the manual where a width is something other than an FWHM, and the
conversion is the equation:

```{math}
:label: prof-voigt-widths

\sigma = \frac{\Gamma_G}{2\sqrt{2\ln 2}}, \qquad \gamma = \frac{\Gamma_L}{2}.
```

{source}`rietx.model.profiles.voigt.fwhm_to_voigt_params`

Both limits are exact and recovered without a branch: $\gamma \to 0$ makes $z$
real and $\operatorname{Re}[w] = e^{-z^2}$ (the unit Gaussian); $\sigma \to
0$ sends $|z| \to \infty$ where $w(z) \to i/(\sqrt{\pi} z)$ (the unit
Lorentzian).

The width a Voigt *model* peak reports (`rietx.model.forward.CompiledModel.peak_fwhm`, read by the low-angle
and width diagnostics, the observation count, the satellite and magnetic
reports and the magnetic-only region candidates are scored on) is Olivero and Longbothum's {cite}`olivero1977`:

```{math}
:label: prof-voigt-fwhm

\Gamma_V \approx 0.5346\,\Gamma_L + \sqrt{0.2166\,\Gamma_L^2 + \Gamma_G^2}.
```

{source}`rietx.model.profiles.voigt.voigt_fwhm`

Against the bisected Faddeeva FWHM it is within 0.024 % across the whole
mixing range, worst near $\Gamma_L \approx 0.28\,\Gamma_G$, exact in the
Gaussian limit and $3 \times 10^{-6}$ high in the Lorentzian one
(`tests/test_voigt.py`). That is eighteen times tighter than
{eq}`prof-tch-gamma`. The window sizes and FCJ node counts still read
{eq}`prof-tch-gamma` under either shape: they are frozen per stage, and one
sizing rule keeps a `"voigt"` fit's windows those of the same `"tchz_pv"` fit.
The indexing peak list (`rietx.indexing.peakfit`) keeps reporting
{eq}`prof-tch-gamma` under `"voigt"` too, on purpose: one width summary keeps a
peak list comparable across instruments that differ only in the shape.

The Faddeeva function $w(z) = e^{-z^2}\operatorname{erfc}(-iz)$
($\operatorname{Im} z \ge 0$) is computed by the Weideman rational
approximation {cite}`weideman1994`: the conformal map of the upper
half-plane onto the unit disc,

```{math}
:label: prof-weideman

Z = \frac{L + iz}{L - iz}, \qquad L = \sqrt[4]{1/2}\cdot\sqrt{N},
\qquad
w(z) = \frac{2\, p(Z)}{(L - iz)^2} + \frac{1/\sqrt{\pi}}{L - iz},
```

{source}`rietx.model.profiles.faddeeva.faddeeva_w`

with $p$ an $N$-term polynomial whose real coefficients come from a single FFT
at import time. $N = 32$ reaches ≈1e-13. The algorithm is branchless over the
whole upper half-plane, with no region partition (Humlíček's w4
{cite}`humlicek1982`) and no series switching {cite}`zaghloul2011`. A
branchless form keeps the residual smooth for finite-difference and autodiff
Jacobians, and that is what this one was chosen for. The Voigt argument always
has $\operatorname{Im} z = \gamma_L/(\sigma\sqrt{2}) \ge 0$, so the reflection
formula for the lower half-plane never arises. Derivatives reuse the same
$w$ call through the identity $w'(z) = -2z\,w(z) + 2i/\sqrt{\pi}$
{cite}`abramowitz1964`.

## Finger-Cox-Jephcoat axial divergence

With a sample of axial half-length $S$ and a receiving slit of axial
half-length $H$ at goniometer radius $L$, rays leaving the diffraction plane
are detected at an *apparent* angle $2\varphi$ related to the true Bragg
angle by {cite}`finger1994`

```{math}
:label: prof-fcj-apparent

\cos 2\varphi \;=\; \cos 2\theta \cdot \sqrt{1 + \xi^2},
\qquad \xi = u/L,
```

{source}`rietx.model.profiles.fcj.fcj_offsets_weights`

where $u$ is the signed axial offset of the ray. For $2\theta < 90°$ intensity
smears from $2\theta$ down to $2\varphi_{\min}$, the classic low-angle tail of
laboratory data. Above 90° the smear is toward high angle. The weight of a given
offset is the axial overlap of sample and slit, a trapezoid in $\xi$ (with
$s = S/L$, $h = H/L$):

```{math}
:label: prof-fcj-weight

W(\xi) \;=\; \operatorname{clip}\bigl(s + h - \xi,\; 0,\; 2\min(s, h)\bigr),
\qquad \xi \ge 0.
```

{source}`rietx.model.profiles.fcj`

$W$ is unchanged when $s$ and $h$ swap values, so no pattern can tell the two
ratios apart. The lab plans refine $s$ and hold $h$ at the value you set.

As a density in $2\varphi$, the aberration diverges like
$1/\sqrt{2\theta - 2\varphi}$ at the Bragg position. Naive sampling fails on
that divergence. Substituting $\xi$ as the integration variable removes the
singularity exactly:

```{math}
:label: prof-fcj-integral

y(2\theta_i) \;=\;
\frac{\int_0^{\xi_{\max}} W(\xi)\, \Omega\bigl(2\theta_i - 2\varphi(\xi)\bigr)\, d\xi}
     {\int_0^{\xi_{\max}} W(\xi)\, d\xi},
\qquad
\xi_{\max} = \min\bigl(s + h,\; |\tan 2\theta|\bigr),
```

{source}`rietx.model.profiles.fcj`

The integrand is smooth, and fixed-node Gauss-Legendre quadrature in
$\tau = \xi/\xi_{\max}$ evaluates it. The $|\tan 2\theta|$ cap removes the
unphysical $\cos 2\varphi > 1$ branch at very low angle. The weights are
renormalised to $\sum\omega = 1$, so the composite peak keeps unit area and
reflection intensities stay areas. Node counts are frozen per stage, and node
positions follow $s$, $h$ and $2\theta$ smoothly. A declared stage takes
{{ NODES_PER_FWHM }} nodes per FWHM of smear where the map moves fastest,
clamped to [8, 64]. When the asymmetric extent falls below
{{ SKIP_EXTENT_FWHM_RATIO }} of the peak FWHM, it treats the peak as symmetric.
A compile at windows finer than the declared stages' takes
{{ CLOSING_NODES_PER_FWHM }} nodes per FWHM, clamped to [10, 1024], and treats
a peak as symmetric below {{ CLOSING_SKIP_EXTENT_FWHM_RATIO }}. The closing
stage and any model evaluated outside a fit are such compiles. That rule keeps
the composite peak within a tenth of the counting noise of a 512-node
reference on lab and synchrotron peaks. The declared stages' rule misses it by
up to eight times on a lab Lorentzian, and those stages only steer.

With one aperture at zero the trapezoid {eq}`prof-fcj-weight` has no height,
and {eq}`prof-fcj-integral` is a ratio of two zeros. Its limit as $h \to 0^+$
with $s > 0$ is a uniform weight over $[0, \xi_{\max}]$, because $W/2h \to 1$
there and the falling edge shrinks to nothing. rietx evaluates that limit, so
the profile is continuous over the whole range of apertures. Only
$s = h = 0$ gives the symmetric peak. A refinement can therefore land an
aperture exactly on its lower bound of zero.

The quadrature is split at the kink of the trapezoid {eq}`prof-fcj-weight`,
which keeps the response $C^1$ everywhere *except* the inherent FCJ corner
at $s = h$, a genuine non-differentiability with measured consequences for
refinement when both apertures are equal, worked through in
{ref}`ch-method`.

## Monochromator box (flat-topped lines)

A constant-wavelength diffractometer with no collimator between monochromator
and specimen sees the monochromator as an extended source. Each incident
direction at the specimen, a deviation $\varepsilon$ from the nominal beam,
comes from a different point of the crystal, so over a uniformly lit crystal
$\varepsilon$ is uniform over a width $w$. The monochromator also couples
direction to wavelength. For a reflecting plane of fixed orientation, turning
the incoming ray by $\varepsilon$ changes the monochromator's Bragg angle by
$\Delta\theta_M = -\varepsilon$, and Bragg's law at that angle gives
$\Delta\lambda/\lambda = \cot\theta_M\,\Delta\theta_M$. At the specimen a line
then lands $\Delta(2\theta) = \pm\varepsilon + 2\tan\theta\,\Delta\lambda/\lambda$
from its position. Where the two terms oppose,

```{math}
:label: prof-box-sharp

\Delta(2\theta) = \varepsilon\left(1 - \frac{2\tan\theta}{\tan\theta_M}\right),
```

{source}`rietx.model.profiles.box`

so a uniform $\varepsilon$ convolves every line with a centred box of full
width $w\,|1 - 2\tan\theta/\tan\theta_M|$. The width is zero at the focusing
angle, $\tan\theta = \tan\theta_M/2$, and grows on both sides of it. A mosaic
crystal fed a collimated beam turns the factor 2 into 1, which moves the
zero to $2\theta = 2\theta_M$. A pure wavelength band has no constant term
at all. rietx refines the general linear form, of which these are special
values:

```{math}
:label: prof-box-width

b(\theta) = \bigl|\,a_{\rm box} + b_{\rm box}\tan\theta\,\bigr|
\qquad (\text{deg } 2\theta),
```

{source}`rietx.model.profiles.box.box_width`

with $a_{\rm box}$ = `instrument.profile.box_a` and $b_{\rm box}$ =
`instrument.profile.box_b`, the fields `ProfileTCHZ.box_a` and
`ProfileTCHZ.box_b`. Both are `None` until declared, and a declared
`Parameter` takes the unit deg and the bounds [−180, 180] where it leaves them
unset; its default value is 0. When the two have opposite signs the width
vanishes at $\tan\theta = -a_{\rm box}/b_{\rm box}$. The pairs $(a, b)$ and
$(-a, -b)$ give the same width, so a fit may end on either; neither sign is
floored during a stage, because a floor at $a_{\rm box} = 0$ can stop a fit
between the two:
seeded with $b_{\rm box} = 0$, the first step widens the high-angle lines by
raising $|b_{\rm box}|$ with the sign of $a_{\rm box}$, and the law with a
focusing zero then lies on the far side of the floor. The stored box takes the
sign of the derivation, in which $a_{\rm box} = w$ is the monochromator's
full angular width: when a stage that frees $a_{\rm box}$ ends with
$a_{\rm box} < 0$, the commit flips both coefficients, so a saved
instrument profile and a series trajectory carry one sign. A negative
$a_{\rm box}$ that you declared and held is left as you set it. $\theta$ is half the position the line is drawn at, so a zero
shift or a cell change moves the box with its line.

The line is the pseudo-Voigt of {eq}`prof-pv` convolved with that box, which
is the difference of the pseudo-Voigt's cumulative function across it:

```{math}
:label: prof-box-omega

\Omega_b(x) = \frac{1}{b}\int_{-b/2}^{b/2}\Omega(x - s)\,ds
= \frac{C(x + b/2) - C(x - b/2)}{b},
\qquad C = \eta\,C_L + (1 - \eta)\,C_G,
```

{source}`rietx.model.profiles.box.pv_box`

with $C_L(x) = \tfrac12 + \arctan(2x/\Gamma)/\pi$ and
$C_G(x) = \tfrac12\bigl[1 + \operatorname{erf}(2\sqrt{\ln 2}\,x/\Gamma)\bigr]$.
Each difference is taken without cancellation. The Lorentzian one is
$\arctan p - \arctan q$ with $p - q = 2b/\Gamma > 0$, which equals
$\operatorname{atan2}\bigl(2b/\Gamma,\ 1 + (4x^2 - b^2)/\Gamma^2\bigr)$ on every
branch. The Gaussian one is a difference of $\operatorname{erf}$ across the
centre and of $\operatorname{erfc}$ in either tail. The area stays one, so a
reflection's intensity is still its area. The partials share the same pieces,
with $P = \Omega$ the pseudo-Voigt:

```{math}
:label: prof-box-partials

\frac{\partial\Omega_b}{\partial x} = \frac{P(x + \tfrac b2) - P(x - \tfrac b2)}{b},
\qquad
\frac{\partial\Omega_b}{\partial b} = \frac{\tfrac12\bigl[P(x + \tfrac b2) + P(x - \tfrac b2)\bigr] - \Omega_b}{b}.
```

{source}`rietx.model.profiles.box.pv_box_derivs`

A centred box is even in its width, $\Omega_b = \Omega + b^2\,\Omega''/24 + \dots$,
so $\partial\Omega_b/\partial b$ vanishes at $b = 0$. Two consequences follow.
The kink of $|\cdot|$ at the focusing angle makes no kink in the residual.
And a fit cannot leave $a_{\rm box} = b_{\rm box} = 0$, because every box column
is exactly zero there, so a stage that frees the box from zero is refused and
names a start. Below {{ BOX_SERIES_RATIO }} of the FWHM the quotients
{eq}`prof-box-omega` and {eq}`prof-box-partials` lose digits, and the box mean
is a {{ BOX_GL_ORDER }}-point Gauss-Legendre sum of the pseudo-Voigt instead.
That sum is written as the pseudo-Voigt plus weighted node differences, so
$b = 0$ gives the plain line exactly. At the switch both forms agree with
40-digit arithmetic to a few parts in $10^{12}$ of the slope's peak
(`tests/test_monochromator_box.py`).

The term is opt-in and off when neither coefficient is declared. Off, the
model compiles the earlier code path, so every earlier number is reproduced
bit for bit. It is live when a coefficient is nonzero or free. Its windows
widen by $b/2$, and by the stage's movement slack for each coefficient a
stage frees. The axial-divergence quadrature of {eq}`prof-fcj-integral` sums
shifted $\Omega_b$ in place of shifted $\Omega$, since convolutions commute.
`shape = "voigt"` beside a live box is refused, because the Voigt's
cumulative function has no closed form here. A box is an instrument term:
refine it on a standard and carry it with
`rietx.save_instrument_profile`, which writes it.

TOPAS offers the same shape as its `hat` convolution with an equation for its
width (Technical Reference, Table 2-3). The derivation above is rietx's own,
from Bragg's law. Its coupling of the specimen's angle to the monochromator's
through $\tan\theta/\tan\theta_M$ is that of {cite}`caglioti1958`, whose
resolution law assumes Gaussian transmissions; the flat-topped case is not
stated there as far as we know. The term is *not yet validated*: rietx holds no independent
measurement of an instrument's line shape to compare it with.

(sec-prof-tail)=
## One-sided tail (transparency and footprint)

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

The term is opt-in and off when no `tail_extent` equation is declared. Off,
the model compiles the earlier code path, so every earlier number is
reproduced bit for bit. A declared tail is drawn whatever its value. Its
windows widen by $|m|$ on the tail's side, and by the stage's movement slack
when a coefficient is free. The axial-divergence quadrature of
{eq}`prof-fcj-integral` sums shifted $\Omega_m$ in place of shifted $\Omega$.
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

(sec-tof-profiles)=
## Time-of-flight: the back-to-back exponentials

```{note}
The shapes below are **evaluated**, and this note says by what and against
what.

A flight time is a `PatternData` abscissa of its own (`PatternData.tof`, µs);
`read_pattern` opens a GSAS `TIME_MAP`/`RALF`/`SLOG` bank and a Mantid-exported
`.xye` that states its unit, taking `bank=` where a file holds several; and
`read_gsas_tof_iparm` / `read_gsas2_instprm` supply the calibration a data file
never carries. `Instrument.tof_neutron_bank` is the preset,
`model/forward_tof.py` the forward model — eqs. {eq}`tof-type1` to
{eq}`tof-widths` here on the calibration {eq}`pos-tof`, plus the bank's own $d^4\sin\theta$ Lorentz factor, the
incident spectrum, the channel width and cylindrical absorption per channel —
and `Refinement.fit` refines a bank against it in Rietveld mode.
The ten `ProfileTOF` coefficients are refinable parameters (`instrument.source.profile_tof.*`), and
a phase's size and microstrain broaden a bank's peaks through
$\gamma$ and $\sigma^2$ ({ref}`ch-microstructure`).

What is **not** written: several banks (or a bank beside a scan) as one joint
residual, which `JointRefinement` refuses by name; Le Bail and Pawley
intensity extraction on a bank (both refused by name); and the Ikeda-Carpenter pulse itself (last paragraph
of this section).
```

On a spallation source the pattern is collected in flight time and the peak
shape is set by the moderator, not by the goniometer: neutrons of one
wavelength start to leak out quickly and stop slowly. Von Dreele, Jorgensen &
Windsor {cite}`vondreele1982` model that pulse as two back-to-back
exponentials with rise α and decay β (physically the moderator's fast and
slow emission constants {cite}`ikeda1985`), whose convolution with the
resolution function is the peak. Flight time and d-spacing are related by the bank's
calibration, {eq}`pos-tof` in {ref}`sec-tof-positions`, with the inverse taken
on the branch that tends to $(T - \mathrm{TZERO})/\mathrm{DIFC}$ as
$\mathrm{DIFA} \to 0$, and refused where $\mathrm{DIFA}$ turns {eq}`pos-tof`
inside the requested range: a non-monotonic map has no inverse to choose.

Writing $N = \alpha\beta/2(\alpha+\beta)$ and $\Delta T$ for channel minus
peak, the pulse convoluted with a Gaussian of variance $\sigma^2$ is

```{math}
:label: tof-type1

\Omega(\Delta T) = N\bigl[e^{u}\operatorname{erfc}(y)
+ e^{v}\operatorname{erfc}(z)\bigr],
\quad
\begin{aligned}
u &= \tfrac{\alpha}{2}(\alpha\sigma^2 + 2\Delta T), &
y &= \frac{\alpha\sigma^2 + \Delta T}{\sqrt{2\sigma^2}},\\
v &= \tfrac{\beta}{2}(\beta\sigma^2 - 2\Delta T), &
z &= \frac{\beta\sigma^2 - \Delta T}{\sqrt{2\sigma^2}}.
\end{aligned}
```

{source}`rietx.model.profiles.tof.back_to_back_gaussian`

```{warning}
The sign of $\Delta T$ is the whole asymmetry. With channel minus peak, α is
the rise on the **short**-TOF side and β the decay on the **long**-TOF side,
so the usual β < α puts the tail at long flight time — where a moderator puts
it. The GSAS manual's prose reads the other way round ("the difference in TOF
between the reflection position and the profile point") while its own
formulae use channel minus peak.
```

Because $u - y^2 = v - z^2 = -\Delta T^2/2\sigma^2$ identically, the enormous
$e^{u}$ and the vanishing $\operatorname{erfc}(y)$ are never formed
separately: {eq}`tof-type1` evaluates as one Gaussian factor times two
*scaled* complementary error functions, and those come from the same Faddeeva
$w(z)$ as {eq}`prof-voigt`, since $\operatorname{erfcx}(t) = w(it)$ for
$t \ge 0$.

The same pulse convolved with the pseudo-Voigt of {eq}`prof-pv` instead
gives the shape that carries sample Lorentzian broadening. Its Gaussian half
is {eq}`tof-type1` evaluated at the combined Thompson-Cox-Hastings width
{eq}`prof-tch-gamma`, and its Lorentzian half is an exponential integral:

```{math}
:label: tof-type3-lorentzian

\Omega_L(\Delta T) = -\frac{2N}{\pi}
\Bigl(\operatorname{Im}\bigl[e^{p}E_1(p)\bigr]
+ \operatorname{Im}\bigl[e^{q}E_1(q)\bigr]\Bigr),
\qquad
\begin{aligned}
p &= \alpha(\Delta T + i\Gamma/2),\\
q &= \beta(-\Delta T + i\Gamma/2).
\end{aligned}
```

{source}`rietx.model.profiles.tof.back_to_back_pseudovoigt`

```{warning}
The GSAS manual {cite}`larson2004` defines $p$ for this function by reference
to its Ikeda-Carpenter function, giving $p = -\alpha\Delta T + i\alpha\Gamma/2$.
Both exponentials of the
Ikeda-Carpenter pulse decay *forward* in time and take that sign; the
back-to-back rise wing runs backwards and does not. As published the term is
invariant under exchanging α and β, which the convolution of an asymmetric
pulse cannot be, and it departs from the integral it is the closed form of by
0.81 % of the peak at a mixed shape. rietx uses the sign the convolution
requires, so a γ coefficient refined against the function as printed is not
directly transferable.
```

At $\gamma = 0$ the mixing $\eta$ of {eq}`prof-tch-eta` is exactly zero and
{eq}`tof-type3-lorentzian` drops out, recovering {eq}`tof-type1` bit for bit.
Both shapes are unit-area in $\Delta T$, and the first moment of
{eq}`tof-type1` is $1/\beta - 1/\alpha$, the pulse asymmetry, unmoved by a
symmetric resolution function. The pseudo-Voigt shape has no finite first
moment at all, its Lorentzian half being a Cauchy distribution.

The three shape parameters and the Lorentzian width follow the reflection
d-spacing as {cite}`larson2004`

```{math}
:label: tof-widths

\alpha = \alpha_0 + \frac{\alpha_1}{d},
\qquad
\beta = \beta_0 + \frac{\beta_1}{d^4},
\qquad
\sigma^2 = \sigma_0^2 + \sigma_1^2 d^2 + \sigma_2^2 d^4,
\qquad
\gamma = \gamma_0 + \gamma_1 d + \gamma_2 d^2 .
```

{source}`rietx.model.profiles.tof.tof_sigma_sq`

```{warning}
The three σ symbols carry their squares as part of the name: each *is* a
variance, and the coefficients an instrument file supplies enter
{eq}`tof-widths` unsquared. Squaring them inflates every width by the value
of the coefficient. As always the conventions are physics, not letters: here
the d-linear $\gamma$ term is microstrain (constant $\Delta d/d$ gives
$\Delta T \propto d$) and the $d^2$ term is crystallite size (constant
$\Delta Q$ gives $\Delta d \propto d^2$). GSAS-II renames these three to X,
Y, Z, and its X is the *size* coefficient in {eq}`prof-caglioti-l` and the
*strain* one here — one code, one pair of letters, two opposite meanings.
Transfer a number by matching the power of d.
```

The Ikeda-Carpenter pulse-shape function itself {cite}`ikeda1985`, which
replaces the exponential pair for cryogenic moderators, is not implemented.
