"""Observed and difference Fourier maps of a converged Rietveld fit (WP-1901).

The first rung of structure solution a user sees: what the pattern says the
density is, against what the model says, on the model's own phases.  A free
function over a fitted :class:`~rietx.refine.Refinement`, not a method on it.

**The coefficients.**  The magnitudes are the McCusker et al. (1999), J. Appl.
Cryst. 32, 36, §6 "observed" intensities
:meth:`~rietx.model.forward.CompiledModel.structure_intensity_partition`
returns, I_obs = m·|F_obs|², and their calculated twins I_calc = m·⟨|F|²⟩, so

    |F_obs,k| = √(I_obs,k / m_k),      |F_calc,k| = √(I_calc,k / m_k).

The phases are the model's: φ(h) = arg A(h), A the real-amplitude sum of
:func:`~rietx.crystallography.structure_factor.structure_factors_ab`, computed
for **every member** of each reflection's Laue orbit, Friedel mates included
(:func:`~rietx.crystallography.symmetry.reflection_orbits`), rather than
derived from the representative's phase through the operations' translations.
The maps are the syntheses ρ(r) = (1/V) Σ_h F(h) exp(−2πi h·r) (Coppens, Su &
Becker 2006, *International Tables for Crystallography* Vol. C, ch. 8.7,
eq. 8.7.3.1 in its lattice-sum form; the difference map is their
Table 8.7.3.1's residual map)

    ρ_obs(x) = (1/V) Σ_h |F_obs(h)| e^{iφ(h)} e^{−2πi h·x},
    Δρ(x)    = (1/V) Σ_h (|F_obs(h)| − |F_calc(h)|) e^{iφ(h)} e^{−2πi h·x},

summed by one FFT over a grid fine enough that no index aliases.  F(000) is
left out of both, so each map has zero mean over the cell: the peaks and their
significance do not depend on it, and an absolute density needs a count of the
cell's electrons the fit does not refine.

**The phase convention when f″ ≠ 0.**  The powder pattern carries the Friedel
average ⟨|F|²⟩ = |A|² + |B|² (``structure_factor``'s module docstring), and a
Fourier coefficient needs one phase.  This module takes arg A, the phase of the
dispersion-free part including f′, and the magnitude √⟨|F|²⟩.  It is exact
when the source declares no dispersion (B is ``None``).  Otherwise A and B are
both complex, so arg A differs from arg (A + iB) by up to asin(|B|/|A|) while
|B| < |A|, and without bound past it; arg A is then the phase of
½(F(h) + F(−h)*), the Friedel-averaged coefficient a real map is built from.
:attr:`FourierMaps.phase_convention` states which held.

**Model bias.**  I_obs is I_calc times the reflection's own observed/calculated
count ratio, and the phases are the model's, so both maps lean towards the
model that made them.  A missing atom still shows, attenuated, because the
counts it scatters are in the data; a wrong atom is pulled towards looking
right.  Every map carries that caveat (:attr:`FourierMaps.caveats`), and a map
is never evidence for the fit that partitioned it: a peak is a place to look,
and the evidence for an atom placed there is the refit with it.

**Significance.**  Each peak's height over σ, the root-mean-square of the map
over the cell.  That σ is the map's own spread, signal and noise together, so
on a difference map with a large real peak it understates that peak's
significance.  It is not a counting-statistics esd, and it is not a bar: the
complete 11-BM NAC model leaves difference peaks to about 3σ of its own map,
and a lab fluorapatite fit to 4.6σ (WP-1901's handover), so what significance an atom needs is the reader's call.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import numpy as np

from .._display import fourier_maps_text, summarise
from ..crystallography.lattice import cell_volume, d_spacings, direct_metric_tensor
from ..crystallography.structure_factor import structure_factors_ab
from ..crystallography.symmetry import expand_positions, reflection_orbits, resolve_group
from ..optimize.statistics import primary_line_measured
from ..schemas.pattern import is_tof_model

if TYPE_CHECKING:
    from ..model.forward import CompiledModel
    from ..refine import Refinement
    from ..schemas.structure import Structure

_CELL_KEYS = ("a", "b", "c", "alpha", "beta", "gamma")

#: Grid points across d_min when the caller names no ``grid_step``: the
#: default step is d_min divided by this, so many samples across the shortest
#: fringe the data resolve.  The no-aliasing floor still applies on top of it.
#: Tier 3, ours: three real families (11-BM NAC, lab fluorapatite, the PbSO4
#: round robin) and calculated patterns (``rietx._audit``'s row, WP-1901).
GRID_SAMPLES_PER_D_MIN = 3

#: The radius, in grid spacings, within which an extremum is dropped as an
#: image of a stronger one already listed (``FourierMap.n_merged`` counts
#: them).  Tier 3, ours: four calculated patterns, never varied on a real one
#: (``rietx._audit``'s row, WP-1901).
MERGE_GRID_SPACINGS = 1.0


@dataclass(frozen=True)
class MapPeak:
    """One local extremum of a map, one per orbit under the space group.

    ``xyz`` is refined between grid points by a parabola through each axis's
    three points, and ``height`` is the parabola's.

    Attributes
    ----------
    xyz
        The position as fractions of the cell axes, each from 0 to 1. One position
        stands for all its symmetry copies.
    height
        The map's value there, in ``FourierMaps.units``. Negative for a hole.
    significance
        ``height`` over the map's ``sigma``. ``sigma`` holds the map's own peaks as
        well as its noise, so compare a peak with the others on the map and not with
        a fixed limit. ``None`` where ``sigma`` is zero, as on a flat map.
    nearest_atom
        The label of the closest atom in the model, over all symmetry and lattice
        copies.
    nearest_distance
        The distance to it, in Å.
    """

    xyz: tuple[float, float, float]
    height: float
    significance: float | None
    nearest_atom: str | None
    nearest_distance: float | None


@dataclass(frozen=True, repr=False)
class FourierMap:
    """One synthesis on the grid, with its σ and its extrema.

    Neither list of extrema is thresholded: a significance cut is the reader's
    (WP-1901).  ``n_merged`` counts within ``MERGE_GRID_SPACINGS``.

    Attributes
    ----------
    kind
        ``observed`` or ``difference``.
    grid
        The density at each grid point, in ``FourierMaps.units``. Point (i, j, k) of
        a grid of shape (n_a, n_b, n_c) is at i/n_a, j/n_b, k/n_c along the cell
        axes. The mean over the cell is zero, so the values are not absolute
        densities.
    sigma
        The root-mean-square of ``grid``, in the same unit.
    peaks
        Every maximum above zero, highest first. Symmetry copies are listed once.
    holes
        Every minimum below zero, deepest first. Symmetry copies are listed once.
    n_merged
        How many extremes were left out of the two lists because they lie within one
        grid spacing of a stronger one or of a symmetry copy of it.
    """

    kind: Literal["observed", "difference"]
    grid: np.ndarray
    sigma: float
    peaks: tuple[MapPeak, ...]
    holes: tuple[MapPeak, ...]
    n_merged: int

    def __repr__(self) -> str:
        fields = ", ".join(f"{name}={summarise(value)!r}"
                           for name, value in vars(self).items())
        return f"FourierMap({fields})"


@dataclass(frozen=True)
class FourierMaps:
    """The observed and difference maps of one phase, and what they rest on.

    ``n_off_data`` is :func:`~rietx.optimize.statistics.primary_line_measured`'s
    count, a reflection only a harmonic puts on the data among them.  Its share
    would be the counts under a tail
    over that tail's calculated ones, noise over almost nothing.
    A reflection has no share when its calculated
    counts W_k are zero, for either of two causes: no profile in the fitted
    range (a dead position, an empty frozen window), or a |F_calc|² that this
    model makes exactly zero.  The second is model bias at its strongest: a
    partial model that extinguishes a reflection class, say by lacking the
    only atom on a sublattice, drops those reflections from the difference
    map too, though the data carry the missing atom's intensity there
    (:meth:`~rietx.model.forward.CompiledModel.structure_intensity_partition`).

    Attributes
    ----------
    phase
        The name of the phase the maps are of.
    space_group
        The space group its reflections were generated in.
    cell
        The fitted a, b, c in Å and α, β, γ in degrees.
    observed
        The map of the observed structure factors, with the model's phases.
    difference
        The map of the observed minus the calculated structure factors, with the
        model's phases. Look here for an atom the model lacks.
    d_min
        The shortest d-spacing among the reflections mapped, in Å. It sets how fine
        a detail the maps show.
    grid_step
        The largest spacing between grid points along an axis, in Å. It can be finer
        than the step asked for.
    n_reflections
        How many unique reflections the maps were made from.
    n_unobserved
        How many were left out because the model gives them no counts in the fitted
        range: no fitted point is under their peak, or their calculated intensity is
        exactly zero. If the data have intensity at one of the second kind, the
        difference map does not show it.
    n_off_data
        How many were left out because no fitted point lies near the centre of their
        peak at the first emission line. They are past an end of the range or in an
        excluded region.
    units
        ``e/Å³``, electrons per cubic ångström, for X-rays. ``fm/Å³``, scattering
        length per cubic ångström, for neutrons.
    phase_convention
        A sentence that says which phase each reflection was given. It is exact
        where the source declares no f″, and approximate where it does.
    caveats
        Sentences to read before a peak: the maps lean towards the model, which
        reflections they hold, and that F(000) is left out. For neutrons, also that
        a negative density can be real.
    """

    phase: str
    space_group: str
    cell: tuple[float, float, float, float, float, float]
    observed: FourierMap
    difference: FourierMap
    d_min: float
    grid_step: float
    n_reflections: int
    n_unobserved: int
    n_off_data: int
    units: str
    phase_convention: str
    caveats: tuple[str, ...]

    def __str__(self) -> str:
        return fourier_maps_text(self)

    def _repr_pretty_(self, p, cycle) -> None:
        p.text(str(self))


def fourier_maps(refinement: Refinement, phase: int | None = None, *,
                 grid_step: float | None = None) -> FourierMaps:
    """Observed and difference Fourier maps of one phase at the last fit's answer.

    Parameters
    ----------
    refinement
        The :class:`~rietx.Refinement` that ran the fit, and not the result the
        fit returned. The fit must be a Rietveld one.
    phase
        The index of the phase to map. ``None`` maps the only phase, and is
        refused where the fit has several.
    grid_step
        The largest spacing between grid points along each axis, in Å. ``None``
        takes a third of the shortest d-spacing mapped. The spacing used can be
        finer, so that every reflection fits on the grid.

    Notes
    -----
    The observed magnitudes are the data partitioned by the structural model,
    which a Le Bail or Pawley fit has none of, so either raises.  A fit with
    several phases raises naming them rather than mapping the first.
    ``grid_step=None`` takes ``d_min / GRID_SAMPLES_PER_D_MIN``, that many
    samples across the shortest fringe the data resolve.  The grid is enlarged
    beyond that wherever needed so that no reflection index aliases.

    A difference peak is a place to look, never evidence for the fit that
    made the map: the observed magnitudes and the phases are this model's
    (``FourierMaps.caveats``).  The evidence for an atom placed on a peak is
    the refit with it.  Provisional (WP-1901): the fields may still change.
    """
    from ..refine import require_refinement

    require_refinement(refinement, "fourier_maps")
    refinement._have_answer()   # a step moved to since its fit is computed again
    model, answer = refinement._model, refinement._answer
    if model is None or answer is None:
        raise RuntimeError("fourier_maps needs a fitted Refinement: call fit() first")
    return fourier_maps_from_model(model, answer["values"], answer["structure"],
                                   phase, grid_step=grid_step)


def fourier_maps_from_model(model: CompiledModel, values: dict[str, float],
                            structure: Structure, phase: int | None = None, *,
                            grid_step: float | None = None) -> FourierMaps:
    """:func:`fourier_maps` over a compiled model and decoded values.

    ``structure`` supplies the phase's name and atom labels, and must be the
    structure ``values`` describe.
    """
    if model.mode != "rietveld":
        raise ValueError(
            "a Fourier map needs the structural model's partition of the data; "
            f"this model's mode is {model.mode!r}, which carries no phases")
    if is_tof_model(model):
        raise NotImplementedError(
            "a Fourier map of a time-of-flight bank is not built: its counts are "
            "not yet shared out among the reflections (yue-here/rietx issue #193)")
    phase = _phase_index(phase, len(model.phases), structure)
    cp = model.phases[phase]
    if cp.mode != "rietveld" or cp.f2_table is not None:
        how = ("holds extracted intensities" if cp.f2_table is not None
               else f"was fitted by {'Pawley' if cp.mode == 'pawley' else cp.mode}")
        raise ValueError(
            f"phase {phase} ({structure.phases[phase].name!r}) {how}, not from its "
            "structure, so nothing gives its reflections a phase; a Fourier map "
            "needs a phase fitted from its structure")
    refl = cp.reflections
    if refl.satellite_order is not None or cp.magnetic is not None \
            or cp.nuclear_mask is not None:
        raise NotImplementedError(
            "a Fourier map of a magnetic or modulated phase is not built: its "
            "intensities carry a magnetic or satellite term the nuclear phases "
            "do not describe")
    if grid_step is not None and not grid_step > 0.0:
        raise ValueError(f"grid_step must be positive, got {grid_step!r}")

    cell = tuple(float(values[f"phases.{phase}.cell.{k}"]) for k in _CELL_KEYS)
    i_obs, i_calc = model.structure_intensity_partition(values)[phase]
    mult = np.asarray(refl.multiplicity, dtype=np.float64)
    shared = np.isfinite(i_obs) & np.isfinite(i_calc)
    if not np.any(shared):
        raise ValueError("no reflection of this phase has an observed share")
    live = shared & primary_line_measured(model, values, phase)
    n_off_data = int((shared & ~live).sum())
    if not np.any(live):
        raise ValueError(
            f"the fitted data hold the top of none of this phase's {n_off_data} "
            "reflections, only their tails, so none has a measured magnitude to "
            "map; fit a range that holds its peaks")
    # the net counts are signed, so a weak line's I_obs can be negative (#1552):
    # its |F_obs| is 0, as ``structure_r_factors`` takes it
    f_obs = np.sqrt(np.maximum(i_obs[live], 0.0) / mult[live])
    f_calc = np.sqrt(np.maximum(i_calc[live], 0.0) / mult[live])
    hkl = np.asarray(refl.hkl, dtype=np.intp)[live]
    d = np.asarray(d_spacings(hkl, *cell), dtype=np.float64)
    d_min = float(d.min())

    group = resolve_group(refl.spacegroup, refl.operations)
    orbits = reflection_orbits(group, hkl)
    sizes = np.array([len(o) for o in orbits])
    members = np.concatenate(orbits)
    d_members = np.repeat(d, sizes)
    xyz, occ, biso, uaniso, astar = model._site_values(phase, values, cell)
    a_part, b_part = structure_factors_ab(members, d_members, cp.sites, xyz, occ,
                                          biso, uaniso, astar)
    unit_phase = np.exp(1j * np.angle(np.asarray(a_part)))
    coeff_obs = np.repeat(f_obs, sizes) * unit_phase
    coeff_diff = np.repeat(f_obs - f_calc, sizes) * unit_phase

    lengths = np.array(cell[:3])
    step = d_min / GRID_SAMPLES_PER_D_MIN if grid_step is None else float(grid_step)
    hmax = np.abs(members).max(axis=0)
    shape = tuple(_fft_size(max(int(np.ceil(lengths[i] / step)), 2 * int(hmax[i]) + 1))
                  for i in range(3))
    volume = float(cell_volume(*cell))
    rho_obs = _synthesis(members, coeff_obs, shape, volume)
    rho_diff = _synthesis(members, coeff_diff, shape, volume)

    atoms = structure.phases[phase].atoms
    sites = [(atoms[j].label, np.asarray(xyz[j], dtype=np.float64))
             for j in range(cp.sites.n_asym)]
    metric = direct_metric_tensor(*cell)
    spacing = float(max(lengths[i] / shape[i] for i in range(3)))
    merge = MERGE_GRID_SPACINGS * spacing
    images = _atom_images(group, sites)

    def _map(kind, grid):
        sigma = float(np.sqrt(np.mean(grid * grid)))
        peaks, n_peaks_merged = _extrema(grid, sigma, group, metric, images, merge,
                                         sign=1.0)
        holes, n_holes_merged = _extrema(grid, sigma, group, metric, images, merge,
                                         sign=-1.0)
        return FourierMap(kind=kind, grid=grid, sigma=sigma, peaks=peaks, holes=holes,
                          n_merged=n_peaks_merged + n_holes_merged)

    neutron = cp.sites.b_coh is not None
    dispersive = b_part is not None
    caveats = (
        "model bias: the observed magnitudes are the data partitioned by this "
        "model's calculated profiles, and the phases are this model's, so both "
        "maps lean towards it (McCusker et al. 1999, §6); a peak is a place to "
        "look, never evidence for the fit that partitioned it",
        f"resolution: reflections to d_min = {d_min:.3f} Å, "
        f"{int(live.sum())} with an observed share and "
        f"{int((~shared).sum())} without, which are left out of both maps "
        "(no profile in the fitted range, or a |F_calc|² this model makes "
        "exactly zero, which hides from the difference map what the model "
        f"lacks there), and {n_off_data} left out because the data hold only "
        "their tails",
        "F(000) is omitted: each map has zero mean over the cell",
    ) + (("negative nuclear density is real for a species with b < 0",)
         if neutron else ())
    return FourierMaps(
        phase=structure.phases[phase].name,
        space_group=str(refl.spacegroup),
        cell=cell,
        observed=_map("observed", rho_obs),
        difference=_map("difference", rho_diff),
        d_min=d_min,
        grid_step=spacing,
        n_reflections=int(live.sum()),
        n_unobserved=int((~shared).sum()),
        n_off_data=n_off_data,
        units="fm/Å³" if neutron else "e/Å³",
        phase_convention=(
            "phase of A (f0 + f'), magnitude sqrt(|A|^2 + |B|^2): f'' is declared"
            if dispersive else "phase of F = A: no f'' declared, so exact"),
        caveats=caveats,
    )


def _phase_index(phase: int | None, n: int, structure: Structure) -> int:
    """The phase to map: the one there is, or the one the caller named.

    A fit with several phases and none named leaves a choice open, so it
    raises listing them, the way ``read_pattern`` treats a file of several
    scans read with no ``scan=`` (DESIGN-RULES.md, Rule 1).
    """
    if phase is None:
        if n == 1:
            return 0
        names = ", ".join(f"{i} ({p.name!r})" for i, p in enumerate(structure.phases))
        raise ValueError(f"this fit has {n} phases, so name the one to map with "
                         f"phase=<index>: {names}")
    if isinstance(phase, bool) or not isinstance(phase, (int, np.integer)):
        raise TypeError(f"phase must be a phase index (an int), got {phase!r}")
    if not 0 <= phase < n:
        raise IndexError(f"phase {phase} is out of range: the model has {n}")
    return int(phase)


def _fft_size(n: int) -> int:
    """The smallest integer ≥ n with no prime factor above 5."""
    while True:
        m = n
        for p in (2, 3, 5):
            while m % p == 0:
                m //= p
        if m == 1:
            return n
        n += 1


def _synthesis(hkl: np.ndarray, coeff: np.ndarray, shape: tuple[int, int, int],
               volume: float) -> np.ndarray:
    """(1/V) Σ_h F(h) e^{−2πi h·x} on the grid, by one forward FFT.

    numpy's ``fftn`` is X[k] = Σ_n x[n] e^{−2πi k·n/N}, so the coefficient of
    index h goes at n = h mod N and the transform is the synthesis at
    x = k/N.  The orbits hold each Friedel pair, so the imaginary part is
    roundoff and is dropped.  The grid indices are ``intp``, numpy's index
    type, whatever integer type ``hkl`` arrives in (``reflection_orbits``
    returns int64), since the wasm32 build's ``intp`` is 32 bits.
    """
    grid = np.zeros(shape, dtype=np.complex128)
    idx = tuple(np.mod(hkl[:, i], shape[i]).astype(np.intp) for i in range(3))
    np.add.at(grid, idx, coeff)
    return np.fft.fftn(grid).real / volume


def _atom_images(group, sites) -> list[tuple[str, np.ndarray]]:
    """Every orbit image of every model atom, as (label, (m, 3) fractional)."""
    return [(label, np.array(expand_positions(group, x))) for label, x in sites]


def _min_distance(p: np.ndarray, others: np.ndarray, metric: np.ndarray) -> float:
    """Shortest distance (Å) from p to any lattice image of others.

    The fractional difference is wrapped to ±½, then shifted over a box sized
    from the metric.  The ±1 box of 27 shifts is complete only for a near-reduced
    cell; in an oblique one (monoclinic β = 150°) the nearest image can lie
    further out.  The 27-shift minimum R is an upper bound on the answer, and an
    image within R of p differs by at most R·|aᵢ*| along axis i (|aᵢ*|² the
    diagonal of the inverse metric), so the box runs to ⌈R·|aᵢ*| + ½⌉ and
    holds the minimum image exactly.
    """
    delta = p[None, :] - others
    delta -= np.round(delta)
    star = np.sqrt(np.diag(np.linalg.inv(metric)))

    def _best(n) -> float:
        rng = [np.arange(-m, m + 1, dtype=np.float64) for m in n]
        shifts = np.stack(np.meshgrid(*rng, indexing="ij"), axis=-1).reshape(-1, 3)
        trial = delta[:, None, :] + shifts[None, :, :]
        d2 = np.einsum("...i,ij,...j->...", trial, metric, trial)
        return float(np.sqrt(max(d2.min(), 0.0)))

    bound = _best((1, 1, 1))
    reach = tuple(int(np.ceil(bound * s + 0.5)) for s in star)
    return _best(reach) if max(reach) > 1 else bound


def _extrema(grid: np.ndarray, sigma: float, group, metric: np.ndarray,
             images, merge: float, *, sign: float) -> tuple[tuple[MapPeak, ...], int]:
    """Local maxima of ``sign·grid`` above zero, one per orbit, and how many merged.

    A grid point is an extremum when it is at least its 13 neighbours on the
    lexicographically positive side and exceeds the other 13.  The tie-break
    is not cosmetic: an atom on a mirror or an axis that falls midway between
    two grid points gives those two points the same value to the bit, and a
    strict test on all 26 keeps neither, dropping the atom from the list
    (LaMnO₃'s La1 at y = ¼ on a 54-point b axis, WP-1901's review).
    Each is refined by an axis-wise parabola; taken from the highest fitted
    value down, one is dropped if it lies within
    ``merge`` (Å, one grid spacing) of an image of a stronger one already
    kept: a map with the space group's symmetry repeats each peak over the
    orbit, and the list keeps one.

    The kept images are filed by their nearest grid point, and a candidate is
    measured against the images filed within ``reach`` points of its own, in
    one distance call.  That set holds every image that can merge it, so the
    lists are those of a test against all kept images, at a cost that does
    not grow with how many are kept: an image p within ``merge`` of c has
    |c_i − p_i| ≤ merge·|a*_i| on each axis, c lies within half a grid step
    of its point (|t*| ≤ ½ at a maximum, below), and p within half a step of
    its own.  Against every kept image, a 26 Å Fm-3m cell took minutes
    (PR #1613's review).
    """
    g = sign * grid
    is_max = g > 0.0
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            for dk in (-1, 0, 1):
                if di == dj == dk == 0:
                    continue
                other = np.roll(g, (di, dj, dk), axis=(0, 1, 2))
                is_max &= (g >= other) if (di, dj, dk) > (0, 0, 0) else (g > other)
    idx = np.argwhere(is_max)
    shape = np.array(grid.shape)
    # fitted before ranked: the merge keeps the strongest copy of a peak and the
    # list is ordered by ``height``, so both read the fitted value
    fitted = []
    for row in idx:
        # f(t) = f0 + ½(f₊ − f₋)t + ½(f₋ − 2f0 + f₊)t² per axis: the vertex
        # sits at t* = ½(f₋ − f₊)/(f₋ − 2f0 + f₊) and rises ¼(f₊ − f₋)t*
        frac = np.empty(3)
        height = float(g[tuple(row)])
        height_fit = height
        for axis in range(3):
            lo, hi = row.copy(), row.copy()
            lo[axis] = (lo[axis] - 1) % shape[axis]
            hi[axis] = (hi[axis] + 1) % shape[axis]
            fm, fp = float(g[tuple(lo)]), float(g[tuple(hi)])
            curv = fm - 2.0 * height + fp
            off = 0.5 * (fm - fp) / curv if curv < 0.0 else 0.0
            frac[axis] = (row[axis] + off) / shape[axis]
            height_fit += 0.25 * (fp - fm) * off
        fitted.append((height_fit, np.mod(frac, 1.0), row))
    fitted.sort(key=lambda entry: -entry[0])
    reach = np.ceil(merge * np.sqrt(np.diag(np.linalg.inv(metric))) * shape
                    + 1.0).astype(np.intp)
    windows = [np.arange(n) if 2 * r + 1 >= n else np.arange(-r, r + 1)
               for r, n in zip(reach, shape)]
    filed: dict[tuple[int, int, int], list[np.ndarray]] = {}
    occupied = np.zeros(grid.shape, dtype=bool)
    kept: list[MapPeak] = []
    n_merged = 0
    for height_fit, frac, row in fitted:
        box = [np.mod(row[a] + windows[a], shape[a]) for a in range(3)]
        near = [im for i, j, k in np.argwhere(occupied[np.ix_(*box)])
                for im in filed[(int(box[0][i]), int(box[1][j]), int(box[2][k]))]]
        if near and _min_distance(frac, np.array(near), metric) < merge:
            n_merged += 1
            continue
        own = np.array(expand_positions(group, frac))
        for im, point in zip(own, np.mod(np.rint(own * shape), shape).astype(np.intp)):
            filed.setdefault((int(point[0]), int(point[1]), int(point[2])), []).append(im)
            occupied[tuple(point)] = True
        label, dist = None, None
        for name, pos in images:
            r = _min_distance(frac, pos, metric)
            if dist is None or r < dist:
                label, dist = name, r
        value = sign * height_fit
        kept.append(MapPeak(xyz=(float(frac[0]), float(frac[1]), float(frac[2])),
                            height=value,
                            significance=value / sigma if sigma > 0.0 else None,
                            nearest_atom=label, nearest_distance=dist))
    return tuple(kept), n_merged
