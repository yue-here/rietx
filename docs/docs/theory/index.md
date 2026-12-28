# Theory

Theory states each equation rietx computes, the paper it comes from, and the code symbol that runs it.

Every displayed equation carries a source line naming that symbol, and the build fails when the name stops importing.

- [The forward model](forward-model.md) turns a structure, an instrument and a source into a calculated pattern.
- [Peak positions](peak-positions.md) places each reflection on the 2θ axis.
- [Peak profiles](profiles.md) gives the shape and width of one peak.
- [One-sided tail](tail.md) convolves each line with a truncated exponential whose length is an instrument equation.
- [Intensities](intensities.md) gives the area under each peak.
- [Intensity corrections](corrections.md) gives each factor that multiplies a reflection's intensity.
- [Microstructure](microstructure.md) reads the width coefficients as a size and a strain.
- [Background](background.md) gives the background models and the bias a flexible one causes.
- [Estimation](estimation.md) states what the fit minimises and how a plan stages and solves it.
- [Esds and intervals](esds.md) states how each esd is computed, and where the curvature behind one misleads.
- [Convergence](convergence.md) states when a fit counts as converged, and the shift test that stops a plan's last stage.
- [Parameterisation and constraints](parameterisation.md) builds the parameter vector and ties its entries.
- [A parameter as a function of each pattern's coordinates](parametric.md) holds one parameter of a joint fit to a declared function of where each pattern sits.
- [Restraints on a sum of parameters](restraints.md) states the row for a weighted sum, and the ratio of two element groups, across phases.
- [Representation analysis](representation-analysis.md) derives the magnetic structures a propagation vector allows.
- [Superspace groups](superspace.md) describes a crystal modulated along one direction.
- [Maximal subgroups and Wyckoff splittings](subgroups.md) builds every maximal subgroup of a space group, and how its Wyckoff positions split, from its operations.
- [Indexing](indexing.md) says what a list of line positions can tell about a lattice.
- [Search engines](engines.md) finds a cell from that list.
- [Propagation-vector search](propagation-vector-search.md) ranks the vectors that could explain the peaks a nuclear model leaves.
- [Fourier maps](fourier.md) gives the observed and difference maps of a converged fit, where a missing atom shows.
- [Reading a paper against its own numbers](method.md) shows how three misprinted equations were caught.
- [References](references.md) lists the works these pages cite, A to K, and [its second page](references-l-z.md) L to Z.

<!-- The old manual's root page includes the text between these two markers, so it is written once (WP-1986). -->
<!-- theory-conventions-start -->

## Conventions

Theory states every convention by its physics rather than by its letter, because
Rietveld codes disagree on the letters. They swap the size and strain terms X
and Y (GSAS and FullProf), sign March-Dollase $r$ differently, normalise
Stephens $S_{HKL}$ in three independent ways, and print either a transmission
$A$ or its reciprocal $A^*$. Wherever a number could be transferred from the
literature or from another code, the convention warning sits beside the
equation. Match the θ-law, the limit and the sign of the effect, not the symbol.

## Scope

Constant-wavelength X-ray and neutron powder data, and a single neutron
time-of-flight bank: its calibration ({ref}`sec-tof-positions`), its peak shape
({ref}`sec-tof-profiles`) and the corrections that follow the wavelength along
it ({ref}`sec-tof-spectrum`) are refined today. Several banks as one joint fit are
refined too. Fundamental-parameters profiles are not implemented today. They are
planned for v2, behind seams the forward model already carries.
Spherical-harmonics texture,
{eq}`corr-sh`, assumes cylindrical sample symmetry: one pattern cannot see a
pole figure.

(sec-units)=
## Symbols and units

A quantity in Theory is in the unit rietx stores it in, and that is one of these
unless the equation says otherwise. Anything else is written in brackets at the
right of the equation that introduces it (`[rad]` on a derivation done in
radians, `[barn]`, `[fm]`), or stated in the sentence beside it.

| quantity | unit |
|---|---|
| every angle | degrees; `2θ` is the scattering angle and `θ` half of it |
| a position on the pattern axis | deg 2θ |
| a peak width | deg 2θ, as FWHM (never a standard deviation, never an integral breadth) |
| a Gaussian width *coefficient* | deg² 2θ, because it is a variance |
| a length | Å: cell edges, d-spacings, wavelengths, crystallite sizes |
| a reciprocal length | Å⁻¹: $s = \sin\theta/\lambda = 1/(2d)$, the reciprocal lattice vector length $1/d = 2s$, and the scattering-chapter $Q = 4\pi\sin\theta/\lambda$ |
| a reciprocal length squared | Å⁻²: the indexing-chapter $Q = 1/d^2$, which is the `ObservedPeak.q` field. $Q$ is the one symbol these pages use for two quantities, so read it from the chapter and never across chapters |
| a displacement parameter | Å², with $B_{\mathrm{iso}} = 8\pi^2 U_{\mathrm{iso}}$ |
| an observed or calculated intensity | counts |
| a reflection intensity | counts·deg 2θ, an area, because every profile here is normalised to unit area |
| a linear attenuation coefficient | cm⁻¹ |
| a distance in the diffractometer | mm: goniometer radius, specimen displacement, capillary offsets |
| a magnetic moment | $\mu_B$ |

Ratios of two of these are dimensionless and are not marked: a transmission
coefficient, a mixing fraction, a weight fraction, a scale, an occupancy, a
Miller index, a multiplicity.

<!-- theory-conventions-end -->

Theory names quantities by their physics. The unit, default and typical range
of a named parameter (what `phases.0.cell.a` or `instrument.profile.w` holds) is
in [the parameter map](../reference/parameters.md) or
[the instrument parameter map](../reference/parameters-instrument.md), which are
generated from the package itself.

```{toctree}
:hidden:
:numbered:

forward-model
peak-positions
profiles
tail
intensities
corrections
microstructure
background
estimation
esds
convergence
parameterisation
parametric
restraints
representation-analysis
superspace
subgroups
indexing
engines
propagation-vector-search
fourier
method
```

```{toctree}
:hidden:

references
references-l-z
```
