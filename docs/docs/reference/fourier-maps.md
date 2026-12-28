# Fourier maps

This page gives `fourier_maps`, which draws the observed and difference Fourier maps of one phase from a converged Rietveld fit: what it takes and refuses, the fields of the `FourierMaps` it returns and of each `FourierMap` and `MapPeak` in it, and how to read a peak.

A difference map shows density the data hold and the model does not, so an atom missing from the model, or placed in the wrong site, shows as a peak.
The equations, the phase convention and the model bias behind every map are in [Fourier maps](../theory/fourier.md).

:::{admonition} Provisional
:class: warning
Structure solution is still being built, so `fourier_maps`, `FourierMaps`, `FourierMap` and `MapPeak` (`rietx.solve`) may change in a 1.x release.
The default grid was measured on three families of real data, and the radius that merges symmetry copies on calculated patterns only, and the viewer and solver still to come read these fields.
A change is announced in the release notes.
{ref}`provisional-by-declaration` gives the promise in full.
:::

## Drawing the maps

`fourier_maps` reads the answer of the last fit a `Refinement` ran.
That fit must be a Rietveld fit, because the observed magnitudes are the data partitioned by the structural model.

<!-- api-doc: no-exec — it needs a converged Rietveld fit of a pattern on disk -->
```python
import rietx as rx

ref = rx.Refinement(structure, instrument)
ref.fit(data, plan="mccusker_default")
maps = rx.fourier_maps(ref, phase=0)
for peak in maps.difference.peaks[:5]:
    print(peak.xyz, peak.height, peak.significance, peak.nearest_atom, peak.nearest_distance)
```

| Argument | Default | Does |
|---|---|---|
| `refinement` | | a `Refinement` whose last fit was in Rietveld mode |
| `phase` | `None` | the index of the phase to map; it may be left out only when the fit has one phase |
| `grid_step` | `None` | the largest spacing between grid points along each axis, in Å; `None` takes $d_{\min}$ divided by `rietx.solve.fourier.GRID_SAMPLES_PER_D_MIN` |

The grid is made finer wherever that is needed for no reflection index to alias, so `FourierMaps.grid_step` can be smaller than the step asked for.
Each axis is then rounded up to a length with no prime factor above 5, which is what the fast Fourier transform needs.

It refuses, before computing anything:

- a `Refinement` that has not been fitted (`RuntimeError`), or any other object, such as the result `fit` returned or a `JointRefinement` (`TypeError`);
- a model in Le Bail or Pawley mode, which has no structural partition (`ValueError`);
- a time-of-flight bank, whose counts are not yet shared out among the reflections (`NotImplementedError`);
- in a Rietveld fit, a phase whose intensities are not computed from its atoms: a Pawley phase, or one with extracted intensities held (`ValueError`);
- a fit with several phases and no `phase` (`ValueError`, listing the phases), rather than mapping the first;
- a `phase` out of range (`IndexError`), or one that is not an integer (`TypeError`);
- a magnetic or modulated phase, whose intensities carry a term the nuclear phase does not describe (`NotImplementedError`);
- a `grid_step` that is not positive (`ValueError`).

It also raises `ValueError` once the counts are shared out, where no reflection of the phase has an observed share, as for a phase whose scale is zero, or where the fitted range holds none of the phase's peaks.

## The maps and what they rest on

| Field | Holds |
|---|---|
| `FourierMaps.phase` | the phase's name |
| `FourierMaps.space_group` | the space group the reflections were generated in |
| `FourierMaps.cell` | a, b, c in Å and α, β, γ in degrees, at the fit's answer |
| `FourierMaps.observed` | the observed map, a `FourierMap` |
| `FourierMaps.difference` | the difference map, a `FourierMap` |
| `FourierMaps.d_min` | the shortest d among the reflections used, in Å; it sets the maps' resolution |
| `FourierMaps.grid_step` | the largest spacing of the grid the maps were drawn on, in Å |
| `FourierMaps.n_reflections` | the unique reflections with an observed share |
| `FourierMaps.n_unobserved` | the reflections the partition gave no share, left out of both maps: no profile in the fitted range, or a calculated intensity this model makes exactly zero |
| `FourierMaps.n_off_data` | the reflections left out of both maps because no fitted channel lies within half a FWHM of their primary line's centre: past an end of the range, in an excluded region, or there only through a harmonic. A Kα1 centre inside an excluded region leaves the reflection out even where its Kα2 is fitted |
| `FourierMaps.units` | `"e/Å³"` for X-rays, `"fm/Å³"` for neutrons |
| `FourierMaps.phase_convention` | which phase the coefficients carry, and whether it is exact (exact when the source declares no f″) |
| `FourierMaps.caveats` | the model bias, the resolution and the omitted F(000), each as a sentence; for neutrons also that negative density is real for a species with a negative scattering length |

Each map is a `FourierMap`:

| Field | Holds |
|---|---|
| `FourierMap.kind` | `"observed"` or `"difference"` |
| `FourierMap.grid` | the density as a numpy array of shape $(n_a, n_b, n_c)$; point $(i, j, k)$ sits at fractional $(i/n_a, j/n_b, k/n_c)$ |
| `FourierMap.sigma` | the root-mean-square of the map over the cell, the unit of every significance |
| `FourierMap.peaks` | the maxima above zero, one per orbit, highest first |
| `FourierMap.holes` | the minima below zero, one per orbit, deepest first |
| `FourierMap.n_merged` | the local extremes left out of both lists as lying closer to an image of a stronger one kept than `rietx.solve.fourier.MERGE_GRID_SPACINGS` times the grid spacing |

Neither list is cut at a significance: every local extreme is there.
`print(maps)` shows the resolution, and for each map its σ and the first five peaks and holes.
Each entry is a `MapPeak`:

| Field | Holds |
|---|---|
| `MapPeak.xyz` | the fractional position, placed between grid points by a parabola along each axis |
| `MapPeak.height` | the map's value there, in `FourierMaps.units`; negative for a hole |
| `MapPeak.significance` | the height over `FourierMap.sigma`; `None` when that σ is not positive |
| `MapPeak.nearest_atom` | the label of the model atom whose nearest image, over every symmetry and lattice translation, is closest |
| `MapPeak.nearest_distance` | that distance, in Å |

## Reading a peak

A difference peak far from every model atom, well above the map's other peaks, is where to try an atom.
When the missing atom scatters a large share of the cell's electrons, such as La in LaMnO₃, the top difference peak can sit on an atom already placed instead, because the coefficients then carry the partial model's own phases; look further down the list.

`MapPeak.significance` is a height over the map's own spread, signal included, and not a counting-statistics esd.
Because σ includes the signal, even a complete model can leave difference peaks several σ high, so compare a peak with the others on the same map rather than with a fixed bar.

A map is never evidence for the fit that made it: its phases and its observed magnitudes both come from that model.
Place the atom, refit, and judge the new fit.
A refined scale absorbs part of a missing atom's density, so a partial model's map is clearest when its scale is set on the reflections the model already explains; [Fourier maps](../theory/fourier.md) gives the source.
The calls that hold the scale that way are in [Disordered content in the pores of a framework](../concepts/parameters.md#disordered-content-in-the-pores-of-a-framework).
