(ch-corrections)=
# Intensity corrections

Each correction in this chapter multiplies the reflection intensity of
{eq}`fm-rietveld`. None of the corrections in this chapter is well judged by
$\Delta R_{wp}$. One provably cannot move it (capillary absorption, an exact
reparameterisation). One moves it the wrong way when it is right (a declared
flat-plate thickness on a thick specimen). The largest accuracy wins are
invisible in it: dispersion on quantitative fractions, absorption on ADPs. Every
correction therefore reports what it changed through a record field or a
diagnostic, as {ref}`ch-method` describes.

## Lorentz-polarisation

```{math}
:label: corr-lp

\mathrm{Lp}(\theta) \;=\;
\frac{K + (1 - K)\cos^2 2\theta}{\sin^2\theta\, \cos\theta}.
```

{source}`rietx.model.corrections.lorentz_polarization`

The $1/(\sin^2\theta \cos\theta)$ Lorentz part is the standard
constant-wavelength powder factor (single-crystal rotation Lorentz × powder
ring statistics; {cite}`itc-c` §6.2, {cite}`klug1974`). $K$ is the fraction of
the beam polarised perpendicular to the diffraction plane ($\sigma$-polarised).
$K = 0.5$ reproduces the unpolarised $(1 + \cos^2 2\theta)/2$, and a synchrotron
beam diffracting in the vertical plane has $K \approx 0.99$. A diffracted-beam
monochromator sets $K = 1/(1 + \cos^2 2\theta_m)$ {cite}`itc-c,azaroff1955`, and so
does one before the specimen. That is a mosaic crystal; a perfect one gives
$1/(1 + |\cos 2\theta_m|)$. The
familiar 26.6° there is a Cu number and not a property of the graphite
crystal.

### The time-of-flight Lorentz factor

A bank that separates reflections by arrival time rather than by angle has a
different Lorentz factor, and it is not {eq}`corr-lp` with a substitution
{cite}`larson2004`:

```{math}
:label: corr-lorentz-tof

L_{\text{TOF}} \;=\; d^{4} \sin\theta_{\text{bank}} .
```

{source}`rietx.model.forward_tof.CompiledTOFModel.lorentz`

Two things about it are commonly got wrong. The angle is the bank's, fixed,
the same for every reflection in the histogram, not a per-reflection $\theta$,
so on a single bank $\sin\theta_{\text{bank}}$ is exactly degenerate with
the phase scale, and it earns its place only across the banks of one
instrument, where the ratio is what lets one set of scales fit all of them.
And the $d^4$ is steep: over the decade in $d$ a bank typically covers it
spans four orders of magnitude, which is why an error of one in the exponent
shows up as a wrong $B_{\text{iso}}$ long before it shows up as a wrong cell.
$K = 1$ on this arm as on every neutron source, so no polarisation factor
multiplies it.

(sec-tof-spectrum)=
## The incident spectrum of a time-of-flight bank

A white beam delivers a different number of neutrons at every flight time, so
a histogram that has not been divided by a vanadium measurement carries the
moderator's own output as a smooth envelope over its Bragg peaks. GSAS records
that envelope in an instrument-parameter file: the `ITYP` record says which of
five functions was fitted to it, the `ICOFF` block carries the coefficients
{cite}`larson2004`. Type 1 (the one two of the three real files reached here
declare) is a sum of exponentials of the flight time $T$ in
milliseconds:

```{math}
:label: corr-ityp1

I_i(T) \;=\; P_1 \;+\; \sum_{k=1}^{5} P_{2k}\,
              \exp\!\left(-P_{2k+1}\,T^{k}\right)
```

{source}`rietx.model.tof_spectrum.incident_spectrum`

with type 2 replacing the $k=1$ term by a Maxwellian
$P_2\exp(-P_3/T^2)/T^5$, and types 3–5 twelve-term Chebyshev polynomials of
the first kind in $X = 2/T - 1$ (or $X = T/10$ for type 5). The millisecond is
the trap: everything else on this arm is microseconds, and in µs the
Chebyshev argument leaves its orthogonal range by three orders.

The first four powers are Von Dreele, Jorgensen and Windsor's original series
{cite}`vondreele1982`. The manual states eleven coefficients, but its printed
ladder of exponents stops before the fifth pair. That exponent, 5, was
established by conformance, not read: GSAS-II 5.8.2 was run as a black box on
synthetic coefficient sets, and the exponent fitted to its computed spectrum
is 5.000000, with the root-mean-square residual doubling at a shift of
about $10^{-15}$. The strict file reader still refuses a non-zero
$P_{10}$ or $P_{11}$, because it holds to the documented layout. The legacy
LANSCE reader in [](../reference/instrument-files.md#legacy-lansce-layout) passes
the pair through.

Whether a file carries one is a fact about the file and not about the
technique. ISIS GEM writes `ITYP 0` on all six banks (no spectrum, because
its reduction already divided by vanadium), and so do the Mantid reductions
POWGEN and NOMAD use; a LANSCE-style file writes `ITYP 1` with a full `ICOFF`
block, and its data still carries the envelope. `ITYP 0` is the default, and a
bank that declares it multiplies by nothing at all.

Where the factor goes differs from GSAS deliberately. GSAS divides the
observed counts by $I_i$ and the channel width; `rietx` leaves the data as
the file gave it and multiplies the calculated Bragg intensity instead, per
channel, so every weight stays the data's own $\sigma$ and $R_{wp}$ is
computed against counts a person can go and look at. The background takes no
factor: it is fitted in the observed space, so whatever the spectrum does to it
is already in the coefficients the background refines.

Leave the coefficients held. A smooth envelope in $\lambda$ and an isotropic
displacement parameter are the same shape (that degeneracy is exactly why the
correction has to be *right* rather than merely flexible), so freeing them
against an unknown structure moves $B_{\text{iso}}$ rather than measuring the
spectrum. Freeing them on a standard, where $B_{\text{iso}}$ is known, is how
the file's own calibration gets checked.

(sec-tof-channel-width)=
### The channel width

The second factor of the same relation is the width of the channel. GSAS
writes the observed intensity as $I_o = I'_o/(W\,I_i)$, where $I'_o$ is the
number of counts in a channel of width $W$ {cite}`larson2004`. A calculated
Bragg sum is a unit-area profile times a reflection intensity, an intensity
*density*, so a histogram whose channels hold counts owes it a factor of $W$:

```{math}
:label: corr-tof-channel-width

y_{\text{calc}}(T_i) \;=\; W_i\, I_i(T_i) \sum_{hkl} I_{hkl}\,
    \Omega(T_i - T_{hkl}) \;+\; y_{\text{b}}(T_i),
\qquad
W_i \;=\; \tfrac{1}{2}\,(T_{i+1} - T_{i-1}),
```

{source}`rietx.model.forward_tof.CompiledTOFModel.channel_width_factor`

with each channel's edges at the midpoints of its neighbours, so that the
edges of adjacent channels agree, and the two end channels taking the one
difference they have ($W_0 = T_1 - T_0$). $W$ is measured from the pattern's
own flight times over the whole histogram, before the fit window is cut, and
never taken from the instrument: a `TIME_MAP` bank tabulates its widths in the
data file. It is applied only where `PatternData.intensity_basis` is
`"counts"`; a `"density"` bank, one already divided by its widths, takes no
factor, and an undeclared one is refused before the fit starts
([](../reference/pattern-files.md#what-a-channel-holds)). The factor carries a
microsecond and is not normalised, so no hidden reference flight time enters
the phase scale.

On a flight-time bank $W$ is not a constant. An ISIS GEM `RALF` bank is
$\Delta t/t = 0.004$ throughout, so $W$ rises in proportion to $T$, and with
it to $d$ on a fixed-angle bank. Leaving it out is therefore a slope in $d$
and not a scale: the model under-predicts the long-$d$ end, and the only
smooth parameter that lifts it is a larger $B_{\text{iso}}$. As with the
spectrum, the background takes no factor.

## Attenuation coefficients

Specimen absorption needs $\mu$, computed from the refined cell contents
and the McMaster total cross sections {cite}`mcmaster1969`:

```{math}
:label: corr-mu

\mu\ [\mathrm{cm}^{-1}] \;=\;
\sum_{\mathrm{atoms}} \mathrm{occ}\cdot m \cdot
\frac{\sigma_{\mathrm{tot}}\ [\mathrm{barn}]}{V\ [\text{Å}^3]}
```

{source}`rietx.crystallography.attenuation.linear_attenuation`

The sum runs over the asymmetric-unit sites. A site has occupancy
$\mathrm{occ}$ and the multiplicity $m$ of {eq}`par-multiplicity`, so
$\mathrm{occ}\cdot m$ counts its atoms per cell. $\sigma_{\mathrm{tot}}$ is the
species' total cross section at the working wavelength, and $V$ is the cell
volume. One barn is 10⁻²⁴ cm² and one Å³ is 10⁻²⁴ cm³, so the exponents cancel.
Attenuation means beam removal, so the total cross section is the one used,
coherent and incoherent scattering included. That is the NIST convention
{cite}`hubbell1995`. The tabulation is a ~2 %-spaced logarithmic grid that
cannot represent an absorption edge, so an interval containing an edge raises an
error instead of being interpolated. A wavelength that close above an edge also
means strong fluorescence, and a refusal is more honest than any number.

On a constant-wavelength neutron source the same sum runs over the Sears
cross-sections {cite}`sears1992` instead, since X-ray and neutron attenuation
are different quantities and not two precisions of one:

```{math}
:label: corr-mu-neutron

\mu\ [\mathrm{cm}^{-1}] \;=\;
\sum_{\mathrm{atoms}} \mathrm{occ}\cdot m \cdot
\frac{\sigma_{\mathrm{abs}}\,\lambda/\lambda_0
      + \sigma_{\mathrm{coh}} + \sigma_{\mathrm{inc}}\ [\mathrm{barn}]}
     {V\ [\text{Å}^3]},
\qquad \lambda_0 = 1.798\ \text{Å}.
```

{source}`rietx.crystallography.neutron.linear_attenuation_neutron`

$\sigma_{\mathrm{abs}}$ is tabulated for 2200 m/s neutrons, $\lambda_0$, and
away from a resonance it follows the $1/v$ law, so it grows linearly in
$\lambda$ where an X-ray $\mu/\rho$ rises roughly as $\lambda^{3}$ (falls as
$E^{-3}$). The scattering terms are the bound (Sears) values, taken as
$\lambda$-independent; for hydrogen the bound value approximates an effective
cross-section that in a real solid depends on $\lambda$ and on the proton's
dynamics. In a polycrystal the coherent part is Bragg scattering, and how much
of the beam that removes depends on $\lambda$ against the largest $d$-spacing,
which is not modelled. Hydrogen is where the two radiations part most: its
incoherent 80.26 barn makes it about 93 % of brucite's neutron $\mu$ and
under 1 % of its X-ray one. A resonant absorber (Cd, Sm, Eu, Gd, Yb) is
refused. Near a resonance the $1/v$ scaling of the thermal value is wrong in
principle. The lowest resonance of each sits at a tabulated energy
(`rietx.crystallography.neutron.resonance_wavelengths`), but how near a given
$\lambda$ must be to matter is not modelled. That is the neutron twin of the edge refusal above.

## Capillary (cylindrical) absorption

The transmission coefficient is the volume average of the attenuation
({cite}`itc-c` equation 6.3.3.1),

```{math}
:label: corr-itc

A \;=\; \frac{1}{V} \int_V e^{-\mu T}\, dV,
```

{source}`rietx.model.absorption`

with $T$ the total (incident + diffracted) path length. For a cylinder it
depends only on $\mu R$ and $\theta$. Rouse et al. {cite}`rouse1970` fit that
integral over $0 \le \mu R \le$ {{ CYLINDER_MU_R_MAX }} to better than 0.0035
with

```{math}
:label: corr-rouse

A(\mu R, \theta) \;=\;
\exp\!\bigl\{ -(a_1 + b_1 \sin^2\theta)\,\mu R
              - (a_2 + b_2 \sin^2\theta)\,\mu R^2 \bigr\},
```

```{math}
:label: corr-rouse-coeff

a_1 = 1.7133, \quad b_1 = -0.0368, \quad a_2 = -0.0927, \quad b_2 = -0.3750.
```

{source}`rietx.model.absorption`

```{warning}
$A$ here is the transmission coefficient, ≤ 1, and the forward model multiplies
it into the intensity. Most tabulations print the absorption correction
$A^* = 1/A \ge 1$ instead, {cite}`itc-c` Table 6.3.3.2 among them. Getting this
backwards inverts the θ-dependence. An identity test cannot detect the mistake,
since $A(0) = A^*(0) = 1$, and the direction of the θ-dependence can: $A$
increases with $2\theta$, because the mean path through a cylinder shortens
toward backscatter. One more digit to watch: $b_2 = -0.3750$, against the
$-0.0375$ a scan of the paper prints. {ref}`ch-method` records how that was
settled.
```

The expression factors exactly into $A = K(\mu R)\cdot\exp(+c(\mu R)
\sin^2\theta)$, a constant times a Debye-Waller shape. Applying it to a model
with free scale and displacement parameters is therefore an exact
reparameterisation, and $R_{wp}$ cannot move. Its whole physical content is the
Biso shift

```{math}
:label: corr-deltab

\Delta B \;=\; \frac{c(\mu R)\, \lambda^2}{2},
```

{source}`rietx.model.absorption.equivalent_delta_biso`

0.13 Å² at $\mu R = 0.5$ and 0.49 Å² at $\mu R = 1.0$ for Cu Kα. Neglecting
capillary absorption biases Biso low by that much. It is also why $\mu R$ is a
plain float and never refinable: a free $\mu R$ is an exactly singular direction
in the normal equations, rather than a merely correlated one.

### Absorption across a time-of-flight bank

$\mu$ is a function of $\lambda$ for a neutron, because absorption follows the
$1/v$ law while scattering does not {cite}`sears1992`:

```{math}
:label: corr-mu-neutron-tof

\mu(\lambda)\ [\mathrm{cm}^{-1}] \;=\; \sum_i n_i
   \left[\sigma_{\mathrm{abs},i}\frac{\lambda}{1.798\,\text{Å}}
   + \sigma_{\mathrm{coh},i} + \sigma_{\mathrm{inc},i}\right] \Big/ V
```

{source}`rietx.model.tof_spectrum.neutron_attenuation_terms`

so $\mu$ is exactly affine in $\lambda$, and on a fixed-angle bank
$\lambda = 2d\sin\theta_{\text{bank}}$, one wavelength per reflection. The
cylinder transmission factor {eq}`corr-rouse` is then evaluated per reflection at
its own $\mu R$, which is where GSAS evaluates it too. The manual writes the
absorption parameter for a flight-time histogram as $A_B = \mu R/\lambda$
{cite}`larson2004`, which is constant across a bank only when every
component's absorption follows $1/v$; rietx's $\mu$ above is affine, with a
$\lambda$-free scattering part, so it carries the two constants rather than
one.

Three consequences worth stating, because none of them has a
constant-wavelength counterpart:

* It is computed from the composition and the declared radius, and is not a
  refinable parameter in this build. The manual's warning that the correction
  should not be refined is its constant-wavelength sentence; for a flight-time
  histogram it expects the absorption factor to be refined, because that is
  what compensates an incident spectrum measured on vanadium without an
  absorption correction {cite}`larson2004`. A scalar `Geometry.mu_r` is
  refused on a bank because it is a claim at one wavelength. Declare
  `capillary_radius_mm` and let the composition supply $\mu$.
* The correction does not disappear into the scale. On a
  constant-wavelength capillary {eq}`corr-rouse` factors exactly into a constant
  times $\exp(c\sin^2\theta)$, so omitting it moves $B_{\text{iso}}$ and
  leaves $R_{wp}$ untouched. Here $\theta$ is fixed and $\mu R$ varies, so the
  correction has a shape in $d$ that neither the scale nor $B_{\text{iso}}$
  reproduces: measured on a synthetic Co capillary, $\mu R$ 0.13 to 0.63,
  refining with it off cost $R_{wp}$ 0.0123 → 0.0452 and moved
  $B_{\text{iso}}$ from 0.498(1) to 0.058(11) Å² against a generating 0.5.
* The Rouse domain has two ends. $\mu R \le 1$ can hold at the short-$\lambda$
  end of a bank and fail at the long one; the result reports the pair.

## An automatic divergence slit

A beam of divergence $\alpha$ from a source at distance $R$ covers a length
$L = \alpha R/\sin\theta$ of a flat specimen
({cite}`cheary2004` equation 8a). A fixed slit holds $\alpha$. The power on the
specimen is then constant, and case (1a) below has no θ-dependence. An automatic
slit (also called variable, programmable or θ-compensating, {cite}`itc-c`
§2.3.1) opens with angle to hold $L$, so $\alpha = L\sin\theta/R$ and the
intensity follows it:

```{math}
:label: corr-auto-slit

I_{\text{automatic}}(\theta) \;\propto\; I_{\text{fixed}}(\theta)\,\sin\theta.
```

{source}`rietx.model.divergence_slit.automatic_slit_intensity`

`Geometry.divergence_slit = "automatic"` multiplies every calculated Bragg
intensity by $\sin\theta$. `"fixed"`, the default, multiplies nothing. The slit
is stated and never refined. The constant $L/R$ is the same for every phase, so it
joins the scale. The background is refined as it is and takes no factor. A Le Bail
or Pawley fit has free intensities and takes none.

Three things stay outside the factor.

* The flat-specimen error of a constant length is
  $\varepsilon_M = (L^2/4R^2)\sin 2\theta$ ({cite}`cheary2004` equation 9 with
  $\alpha = L\sin\theta/R$). Its mean shift has the angular form of
  `sample_transparency` and is absorbed there. Its asymmetry is not modelled.
* A slit can open only so far. $L = 20$ mm at $R = 240$ mm needs $\alpha = 4.1°$ at
  $2\theta = 120°$. Past its stop the slit is a fixed one, and the scan should be
  cut there.
* At low angle the beam stays on the specimen by construction, provided the
  specimen is longer than $L$.

Dividing the data by $\sin\theta$ instead is what a conversion to a fixed slit
does. It gives the same weighted residual only if σ is divided too, which
$\sqrt{y}$ of the converted intensities is not.

## A beam longer than the specimen

The beam of a fixed slit covers $L = \alpha R/\sin\theta$, which grows as the
angle falls. Below the angle $\theta_0$ where $L$ equals the specimen's length $S$
along the beam, part of the beam misses the specimen. The loss is called overspill
({cite}`dinnebier2023` §7.4, after {cite}`fischer1996`). The part that lands is
$S/L$, so the peaks are weakened by

```{math}
:label: corr-overspill

\frac{I(\theta)}{I_{\text{whole beam}}(\theta)} =
\begin{cases}
\dfrac{\sin\theta}{\sin\theta_0} & \theta < \theta_0,\\[1ex]
1 & \theta \ge \theta_0,
\end{cases}
\qquad \sin\theta_0 = \frac{\alpha R}{S}.
```

{source}`rietx.model.divergence_slit.overspill_intensity`

`Geometry.divergence_slit_deg` states $\alpha$ and `Geometry.specimen_length_mm`
states $S$. With both, every calculated Bragg intensity is multiplied by
{eq}`corr-overspill` at its Bragg angle. With no length nothing is multiplied.
Neither is refined. FullProf states $\theta_0$ itself, as `Sent0`
({cite}`fullprof2001`).

The factor has a kink at $\theta_0$, and a refined zero shift or displacement never
crosses it, since neither moves a Bragg angle. The background takes no factor. In a
Le Bail or Pawley fit the intensities are free, so they come out as measured, too
weak below $\theta_0$.

Three things stay outside the factor.

* The two ends of a divergent beam leave the specimen at two angles, one each side
  of $\theta_0$. For a 1° slit at $R = 240$ mm on 20 mm, {eq}`corr-overspill` is up
  to 2 % high within 0.7° 2θ of $2\theta_0$, and within 0.2 % below $0.8 \times
  2\theta_0$.
* A round specimen loses the edges of the beam first. Take $S$ as the specimen's
  mean length across the beam's width $w$. For a disc of diameter $D$ that is
  $\tfrac12\big[\sqrt{D^2 - w^2} + (D^2/w)\arcsin(w/D)\big]$, or 24.3 mm for
  $D = 25$ mm and $w = 10$ mm. The factor is then right far below $\theta_0$ and up
  to 1.1 % high near it. Typing the diameter makes it 2.8 % high.
* The beam that misses may light up the holder, whose own lines and scattering are
  not modelled.

## Flat-plate absorption

The three flat-specimen cases of {cite}`itc-c` Table 6.3.3.1 follow from the
same volume average {eq}`corr-itc`, each in closed form. Nothing is a fit, so
there are no coefficients to transcribe wrongly. The thick reflection specimen,
case (1a), gives $A = 1/2\mu$ with no θ-dependence, because the $\sin\theta$ of
the beam footprint cancels against the $\sin\theta$ of the penetration depth. It
is identical to the phase scale, and it is what every Bragg-Brentano fit
implicitly assumes. The two implemented cases, both normalised:

```{math}
:label: corr-fp2

\text{reflection, finite thickness } t:\quad
A = 1 - e^{-2\mu t / \sin\theta} \;\longrightarrow\; 1
\text{ as } \mu t \to \infty,
```

{source}`rietx.model.absorption.flat_plate_reflection_absorption`

```{math}
:label: corr-fp3a

\text{symmetric transmission}:\quad
A = \sec\theta\, e^{-\mu t(\sec\theta - 1)}.
```

{source}`rietx.model.absorption.flat_plate_transmission_absorption`

```{warning}
The two cases take opposite answers about what "off" means. For reflection the
identity is an infinitely thick specimen. $\mu t$ absent means thick, and
$\mu t = 0$ is a specimen of no thickness, which diffracts nothing and raises.
Every other correction here has 0 as its identity. For transmission, $\mu t = 0$
leaves $\sec\theta$, and that factor is physics: the beam footprint on the tilted
plate grows as $\sec\theta$.
```

The bias directions differ. Finite-thickness reflection depresses high-angle
intensity, so a Biso refined without it comes back too large, the opposite sign
to the capillary. Transmission flips sign with thickness. Neither expression is
exactly absorbed by {scale, Biso} as the cylinder's is: the fraction
of $\ln A$ they leave over is 0.2–1.3 % for transmission and a few per cent for
finite-thickness reflection, measured at the reflection positions. $\mu t$ is
computed from the specimen and never refined, as $\mu R$ is, for the different
reason that it is ill-conditioned rather than exactly singular. That leftover
fraction is reported, so a caller can disagree.

## Surface roughness

A rough or loosely packed flat specimen has a packing-density deficit in its
top layer. At low θ the beam crosses that layer at grazing incidence over a long
path, and the intensity is depressed. Suortti's form {cite}`suortti1972`:

```{math}
:label: corr-suortti

R(\theta) \;=\;
\frac{a + (1 - a)\, e^{-b/\sin\theta}}{a + (1 - a)\, e^{-b}},
```

{source}`rietx.model.corrections.surface_roughness_suortti`

normalised so $R(90°) = 1$. Read the two parameters by their physics. $a$ is
the intensity fraction surviving at grazing incidence, so $1 - a$ bounds the
depression. $b$ is the depleted layer's dimensionless optical depth, and it sets
where in angle the transition falls rather than how deep it goes. For
$b \ge 0$ the result is bounded, $0 < R \le 1$, so the correction only ever
depresses.

The Pitschke et al. form {cite}`pitschke1993`:

```{math}
:label: corr-pitschke

R(\theta) \;=\; 1 - c\, u (1 - u), \qquad u = \tau / \sin\theta.
```

{source}`rietx.model.corrections.surface_roughness_pitschke`

The paper's angle-independent term is exactly degenerate with the phase scale,
so it is factored out. What remains is the identifiable strength $c$ and the
roughness parameter τ. This model has a validity range and does not police it.
$R$ is monotone in θ only while $\sin\theta \ge 2\tau$, and beyond
$\sin\theta = \tau$ (its equation 18) it would amplify intensity. The
`ROUGHNESS_OUTSIDE_REGIME` diagnostic owns that fence, evaluated at the
reflection positions, while the function itself stays smooth and is never clamped, so
the Jacobian keeps no kink. Uncorrected roughness
biases ADPs severely: Biso refines to −1.9 … −2.5 Å² where the corrected value
is +0.3.

## Primary extinction

Extinction removes intensity from the strongest reflections, because the
diffracted beam re-diffracts inside a coherent domain, a mosaic block. That is
primary extinction, and it is the only extinction a powder has: secondary
extinction is the attenuation of the beam by other, similarly oriented blocks
upstream, and in a powder the corresponding effect is multiple scattering
{cite}`sabine1988b`. Left uncorrected, the
refinement compensates with a small scale and a small Biso
{cite}`sabine1988b`, and a strong extinction drives Biso below zero.
On a fine powder the coefficient trades against the scale and the Biso instead,
so it is opt-in per phase, and no plan frees it unasked.
`phase.extinction = 0.0` declares it, and `mccusker_structural` then frees it
after the displacement parameters. Declare it on a phase whose strongest
low-angle reflections stay calculated above observed once the scale and Biso
have refined.
Sabine's polycrystalline model {cite}`sabine1985,sabine1988,sabine1988b`
interpolates between the two-beam limits with $\sin^2\theta$ and
$\cos^2\theta$ weights:

```{math}
:label: corr-sabine

E(hkl) \;=\; E_B \sin^2\theta + E_L \cos^2\theta,
\qquad E_B = \frac{1}{\sqrt{1 + x}},
```

```{math}
:label: corr-sabine-x

x \;=\; \mathrm{ext} \cdot |F|^2 \cdot \left(\frac{\lambda}{V}\right)^2
\cdot X_{\mathrm{pol}},
```

```{math}
:label: corr-sabine-xpol

X_{\mathrm{pol}} = 0.079411\cdot\frac{1 + \cos^2 2\theta}{2}\ \text{(X-ray)},
\qquad X_{\mathrm{pol}} = 0.01\ \text{(neutron)},
```

{source}`rietx.model.extinction.sabine_extinction`

with $|F|^2$ entering without multiplicity or Lp. The Laue component is the
Laue-case diffracted fraction $\tfrac12[1 - e^{-2\sigma D}]$ integrated over a
Lorentzian coupling $\sigma(k)$ and divided by the kinematic intensity
{cite}`itc-c`. That integral has a closed form:

```{math}
:label: corr-sabine-laue

E_L \;=\; \frac{1}{\pi x}\int_{-\infty}^{\infty}
\tfrac12\left[1 - e^{-2x/(1+u^2)}\right] du
\;=\; e^{-x}\left[I_0(x) + I_1(x)\right],
\qquad x \ge 0,
```

{source}`rietx.model.extinction._laue_and_deriv`

with $I_0$ and $I_1$ the modified Bessel functions, and $E_L = 1$ at $x < 0$.
The papers print two truncated expansions of $E_L$ instead
{cite}`sabine1988b,itc-c`: the series $1 - x/2 + x^2/4 - 5x^3/48 + 7x^4/192$
for $x \le 1$ and an asymptote above. The closed form is derived from their
stated construction and is printed in neither. It is continuous, with
$E_L(1) = 0.67367$, where the printed pair steps by 2.2 % at $x = 1$ and
GSAS-II's six-term series and two-term asymptote step by 3.6 %.
$\mathrm{ext}$ is the squared mosaic-block size $D^2$ in µm², for either
radiation. Sabine's variable is $x = (K N_c \lambda F D)^2$, with $N_c = 1/V$
cells per unit volume and $F$ the structure factor per cell as a length
{cite}`sabine1988,sabine1988b`; the papers work in neutron units throughout.
$X_{\mathrm{pol}}$ converts rietx's $|F|^2$ to that length with λ in Å and V in
Å³. A neutron $|F|$ is in fm, from the scattering lengths {cite}`sears1992`, so
$X_{\mathrm{pol}} = (10^{-5}\,\text{Å})^2 \cdot 10^8$ Å² per µm² $= 0.01$, and
an unpolarised neutron beam has no polarisation factor. An X-ray $|F|$ is in
electrons, each scattering with amplitude $r_e K$: 0.079411 is $r_e^2$ in Å²
times $10^8$ Å² per µm², to four figures, and $(1 + \cos^2 2\theta)/2$ is $K^2$
averaged over an unpolarised beam. So one $D$ gives one $x$ for an X-ray and
a neutron phase of equal scattering-length density. Until 1.14 rietx applied
the X-ray prefactor to neutron data too, which made a neutron $x$
$7.94\cdot(1 + \cos^2 2\theta)/2$ times Sabine's.
$\mathrm{ext} = 0$ gives $E \equiv \sin^2\theta + \cos^2\theta = 1$ exactly.

```{warning}
Documented by physics rather than by letter: the Bragg component weights
$\sin^2\theta$ and the Laue component $\cos^2\theta$. That is the opposite of
the naive reading, because backscattering ($2\theta \to 180°$) is the Bragg-case
limit and forward scattering the Laue-case limit.
```

Real powder data reach $x > 1$. On the [QPA guide](../guides/qpa.md)'s first fit,
CaF₂'s reflections run to $x = 6.5$ at the answer. Until 1.10, rietx used
GSAS-II's stepped pair, and that fit stopped with one reflection on the step.
CaF₂'s esd then depended on whether the solver's last Jacobian straddled it:
0.21 wt % on one platform and 2.24 on another.

### Extinction across a time-of-flight bank

{eq}`corr-sabine` and {eq}`corr-sabine-x` are used unchanged on a
flight-time bank: this is the one λ-dependent correction that needed no new
physics at all. λ enters only through $(\lambda/V)^2$, so the same function
takes an array of per-reflection wavelengths where the constant-wavelength
model passes one scalar per emission line, and $2\theta$ is the bank's, fixed.
A bank is always neutron, so $X_{\mathrm{pol}}$ is the neutron 0.01 of
{eq}`corr-sabine-xpol`, with no polarisation factor.

What changes is that the correction now has a *trend across the histogram*
where a scan sees one wavelength. $x \propto |F|^2\lambda^2$, so at fixed
$|F|^2$ the deficit $1 - E$ goes as $\lambda^2$ (measured as a log-log slope
of 1.99 over a whole reflection list), and worth stating because the $\lambda^4$
one might expect belongs to the *Lorentz* factor {eq}`corr-lorentz-tof`, which
multiplies beside it. On a fixed-angle bank long λ means long $d$, so
extinction takes intensity out of the same end absorption does and the opposite
end the Debye-Waller factor does.

Measured on a synthetic Si bank at $2\theta = 90°$ generated with
$\mathrm{ext} = 400$, a 20 µm block ($E$ from 0.59 to 1.00 across the window),
and refined both ways: with the coefficient free, $R_{wp} = 0.0021$,
$\mathrm{ext} = 399.3(4)$ and $B_{\text{iso}} = 0.4989(5)$ against a
generating 0.5; with it held at zero, $R_{wp} = 0.0955$ and
$B_{\text{iso}} = -0.166(28)$, negative, which is the classic signature this
section opens with.

## Preferred orientation (March-Dollase)

A non-random crystallite orientation distribution biases intensities. The
March distribution {cite}`march1932` as folded into Rietveld refinement by
Dollase {cite}`dollase1986` is a per-reflection multiplier averaged over
the symmetry orbit (multiplicity $M$):

```{math}
:label: corr-md

P_{hkl} \;=\; \frac{1}{M} \sum_{m \in \mathrm{orbit}}
\left[ r^2 \cos^2\alpha_m + \frac{\sin^2\alpha_m}{r} \right]^{-3/2},
```

{source}`rietx.model.preferred_orientation.march_dollase_factors`

where $\alpha_m$ is the angle between the preferred-orientation axis and
the scattering vector of equivalent $m$. Both are reciprocal-lattice
directions (integer $hkl$), so the angle uses the reciprocal metric:

```{math}
:label: corr-md-angle

\cos\alpha \;=\;
\frac{\mathbf{h}_m \cdot G^* \cdot \mathbf{a}}
     {\sqrt{(\mathbf{h}_m \cdot G^* \cdot \mathbf{h}_m)
            (\mathbf{a} \cdot G^* \cdot \mathbf{a})}}.
```

{source}`rietx.model.preferred_orientation.cos2_alpha`

At $r = 1$ every bracket is 1, so $P \equiv 1$ exactly. Off is the identity,
for every reflection and every cell. Friedel mates give identical brackets, so
orbit merging is unaffected.

```{warning}
Codes disagree on the sign convention of $r$, so the physics is the contract
and the letter is not. For a reflection parallel to the axis, $P = r^{-3}$, so
$r < 1$ enhances axial reflections. In Bragg-Brentano reflection geometry with
axis = plate normal, $r < 1$ means a platy habit and $r > 1$ an acicular one. In
transmission (capillary) geometry the sense reverses for the same axis choice.
The correction is geometry-agnostic. The interpretation of $r$ is not.
```

## Preferred orientation (spherical harmonics)

March-Dollase describes one fibre axis with one number. A texture with no
single axis needs the general description, a series of symmetrised spherical
harmonics {cite}`vondreele1997`. Under cylindrical sample symmetry the
multiplier on a reflection's intensity is

```{math}
:label: corr-sh

\begin{gathered}
P_{h} \;=\; 1 + \sum_{l = 2, 4, \ldots}^{L} \frac{4\pi}{2l+1}
\sum_{n} C_l^{\,n}\, k_l(\psi)\, K_l^{\,n}(\mathbf{h}),
\\
k_l(\psi) = \sqrt{\frac{2l+1}{4\pi}}\, P_l(\cos\psi).
\end{gathered}
```

{source}`rietx.crystallography.spherical_harmonics.texture_basis`

$L$ is the declared order. Only even $l$ appear, because a powder pattern
obeys Friedel's law, and $l = 0$ is the phase scale. Each $K_l^n$ is a real
harmonic of the reflection's direction, orthonormal over the sphere and
invariant under the Laue group. The harmonics follow Bunge {cite}`bunge1982`,
with no Condon-Shortley phase. The crystal frame puts $z$ on the principal
axis and $x$ on the next cell edge {cite}`popa1992`. Which $(l, n)$ the
class allows is read off the operators. Every $C = 0$ gives $P \equiv 1$
exactly.

$\psi$ is the angle between the scattering vector and the specimen's
symmetry axis. In symmetric reflection the scattering vector lies along the
plate normal, so $\psi = 0$. In symmetric transmission and in a spinning
capillary it is perpendicular to the axis, so $\psi = 90°$
{cite}`jarvinen1993`. The size of the texture is the texture index
$J = 1 + \sum C^2/(2l+1)$, which is 1 for a random powder.

```{warning}
GSAS-II puts the Bragg-Brentano $\psi$ at 90°. For the same pattern, this
package's coefficient is GSAS-II's times $P_l(0)$, which is $-1/2$ at
$l = 2$. In the five Laue classes without mirrors ($\bar 1$, $2/m$, $4/m$,
$\bar 3$, $6/m$), GSAS-II's $n \ne 0$ functions also have norm $\sqrt 2$, so
those coefficients take a further factor $\sqrt 2$.

GSAS-II 5.8.4's functions are not invariant under the Laue group in three
places: the $n \ne 0$ terms of $\bar 1$ and $2/m$, every term on rhombohedral
axes, and the $n = 3$ terms of $\bar 3 1m$. Each takes two values on one set of
equivalent reflections, so those coefficients have no counterpart here. GSAS-II
also gives $m\bar 3$ one function fewer at $l = 6$ than the group allows.
```

## Quantitative phase analysis and microabsorption

Weight fractions follow the Hill-Howard scale-factor relation
{cite}`hill1987` (see also {cite}`bish1988`):

```{math}
:label: corr-qpa

W_p \;=\; \frac{S_p\, (Z M V)_p}{\sum_q S_q\, (Z M V)_q},
```

{source}`rietx.optimize.qpa.weight_fractions`

with $Z$ formula units per cell, $M$ the formula mass and $V$ the cell volume,
all derived from the refined model. Occupancies enter the mass, so the
load-bearing quantity is the cell mass $ZM = \sum \mathrm{occ}\cdot m\cdot A$,
and the $Z/M$ split is display-only. Here $m$ is the site multiplicity and $A$
the atomic weight: the IUPAC standard weight for an element, and for a nuclide
(`D`, `2H`, `7Li`) its own mass, 2.0141 for ²H and the mass number otherwise,
within 0.26 % of the nuclide's mass above A = 4. These are fractions of the modelled
crystalline content, so they still sum to 1 when an amorphous fraction is
present.

Mole fractions come from the same scales. Dividing the weight by the cell mass
leaves the number of unit cells, $n_p \propto S_p V_p$, and multiplying by $Z$
counts formula units:

```{math}
:label: corr-qpa-mole

x_p \;=\; \frac{S_p\, V_p}{\sum_q S_q\, V_q}
\quad\text{(per unit cell)},
\qquad
x_p \;=\; \frac{Z_p\, S_p\, V_p}{\sum_q Z_q\, S_q\, V_q}
\quad\text{(per formula unit)},
```

{source}`rietx.optimize.qpa.mole_fractions`

with the same Jacobian and correlated scale block as {eq}`corr-qpa`. The two
bases agree only where every phase's cell holds the same number of formula
units.

A phase that indexes but has no structure has no $ZM$ to sum. PONKCS
{cite}`scarlett2006` holds its extracted intensities as an $\lvert F\rvert^2$
table, scales them as one entity, and calibrates the missing cell mass on one
mixture of weighed amounts $W_\alpha$ of the unknown and $W_s$ of a standard of
known structure. Eq. {eq}`corr-qpa` for the pair, solved for the unknown's cell
mass with $V_\alpha$ from its refined cell, is

```{math}
:label: corr-ponkcs

(Z M)_\alpha \;=\; \frac{W_\alpha}{W_s}\cdot\frac{S_s}{S_\alpha}\cdot
\frac{(Z M V)_s}{V_\alpha},
```

{source}`rietx.optimize.qpa.calibrated_cell_mass`

the paper's equation 9. The table is the extracting fit's per-reflection intensity
divided by the phase's scale and by $m L$ on the primary line, so the held phase
enters {eq}`fm-pawley-mixed` as a phase of $\mathcal R$ whose
$\lvert F_k\rvert^2$ is the table. The constant is on the table's scale and
has no physical meaning. Its esd is propagated through the calibration fit's
covariance of both scales, both cells and the standard's occupancies. In any
other mixture the phase then takes its place in {eq}`corr-qpa` with
$(ZMV)_\alpha = (ZM)_\alpha V_\alpha$.

A fraction's esd from the scales is conditional on the constant, which every
mixture measured with it shares. The constant's own esd reaches each fraction
through the sum in {eq}`corr-qpa`. Writing $c_\alpha = (ZM)_\alpha$ and
$r_\alpha = \sigma(c_\alpha)/c_\alpha$, the share it gives phase $p$ is

```{math}
:label: corr-ponkcs-share

\sigma_c(W_p) \;=\; \Bigl[\sum_\alpha \bigl(W_\alpha\,(\delta_{p\alpha} - W_p)\,
r_\alpha\bigr)^2\Bigr]^{1/2},
```

{source}`rietx.optimize.qpa.calibration_shares`

from $\partial W_p/\partial c_\alpha = (W_\alpha/c_\alpha)(\delta_{p\alpha} - W_p)$,
with constants from separate calibration fits independent. Two phases calibrated
in one fit share its esds, so for them the sum is an approximation. It is reported
beside the scales' esd and is not added to it.

When phases differ in absorption, coarse particles of an absorbing phase shadow
their own interiors. That is the Brindley microabsorption effect
{cite}`brindley1945`. In the parallel-path approximation for a sphere of radius
$R$:

```{math}
:label: corr-brindley

\tau(x) \;=\; \frac{3\,[\,2 - e^{-u}(u^2 + 2u + 2)\,]}{u^3},
\qquad u = 2x, \quad x = (\mu_p - \bar\mu)\, R,
```

{source}`rietx.optimize.qpa.brindley_tau`

exact at $\tau(0) = 1$, and $\tau > 1$ for a phase less absorbing than the
matrix. Inside the validity domain this agrees to <1 % with Brindley's own
geometry-averaged table, as represented by the two independently published fits
used by FullProf and MAUD {cite}`taylor1991`, which themselves scatter by ~1 %.
The validity fence is $\mu R \le$ {{ BRINDLEY_MU_R_FENCE }}, derived from
Brindley's $\mu D \le 0.1$ with $D = 2R$ the particle diameter. Conflating the
two conventions is a real and recorded mistake. The corrected fractions are
reported alongside the uncorrected Hill-Howard numbers, and never silently
substituted.
