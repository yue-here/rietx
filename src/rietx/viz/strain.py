"""The Stephens strain surface: a refined block drawn over every direction (WP-1318).

A Stephens block (:mod:`rietx.crystallography.stephens`, Stephens 1999,
J. Appl. Cryst. 32, 281) is fifteen numbers that nobody reads as numbers.  What
they say is a shape: how broad the ΔM/M distribution is along each direction of
reciprocal space.  This module draws that shape and computes none of it.  The
values are :func:`~rietx.crystallography.stephens.directional_sigma2`, the
module's own sum read at unit-M hkl along directions from
:func:`~rietx.crystallography.spherical_harmonics.sphere_points`, the sampler
the texture surface uses.

Four rules decide what is drawn.

* **The radius is the FWHM of ΔM/M in ppm**, √(σ²(M))/M, the module's
  convention and not a standard deviation (no √(8 ln 2) anywhere).  ΔM/M is
  2Δd/d, so the Δd/d strain along a direction is half the radius.  A block
  from ``StephensStrain.isotropic(ε, cell)`` is a sphere of radius ε.
* **A direction below zero is drawn, not clipped.**  σ²(M) < 0 is outside the
  physical cone.  Such a facet is drawn at √|σ²| in the ``--bad`` colour, so the
  region keeps its true extent; flooring it to zero would draw a dimple, which
  reads as a narrow direction rather than an impossible one.  "Below zero" takes
  the guard's relative tolerance, ``STEPHENS_CONE_TOL``, applied to σ²/M² over
  the sphere rather than to σ²(M) over the reflections, so rounding at the
  cone's face is not drawn as a region.  A region the sampled directions step
  over is found by descent from the lowest of them and drawn too.
* **The fit's findings go beside the picture.**  The guard tests the fitted
  reflections and this tests the sphere, so the two can differ: a fit the
  default LM driver held on the cone can still dip between measured directions.
  The text under the figure quotes the guard's finding, or says the guard
  reported nothing about this block, and names any other code that did.
* **A block that has no surface is refused**: none declared, all zero, not
  finite, or outside what the phase's symmetry allows.  A fit refuses the last
  one too, and it is what a published set typed in without its equivalent
  coefficients looks like.

**No esd is drawn, so the figure cannot say whether a region is significant.**
A red region says these coefficients are not quotable, never that the specimen
does something there.  The coefficients' esds exist, but a band needs
the S_HKL block of the covariance propagated direction by direction, which a
result does not carry, and a diagonal shortcut is wrong in both directions
(root CLAUDE.md, WP-1072).
"""

from __future__ import annotations

import operator
import textwrap

import numpy as np

from .plots import BASE, _figure_class, _handed_back, _palette, _pyplot, _style_context

#: The code whose findings the figure quotes.
_GUARD_CODE = "STEPHENS_STRAIN_NOT_POSITIVE"

#: The directions drawn by default, and the fewest the negative region is
#: searched and measured on, so a coarser drawing says the same about it.
#: *(Chosen: WP-1318, 2026-11-16 — 0.056 rad apart, a tenth of the
#: 0.62 rad between a cubic block's ⟨111⟩ and ⟨110⟩ extremes.)*
_N_DIRECTIONS = 4000


def _phase_of(structure, diagnostics, phase: int | None):
    """The phase to draw and its index in the fit, refusing what names neither.

    A ``Phase`` does not know its own index, and the findings are keyed by it.
    So a bare ``Phase`` beside ``diagnostics`` needs ``phase=``: assumed to be
    0, it would quote phase 0's findings under another phase's surface.
    """
    from ..schemas.results import Diagnostic
    from ..schemas.structure import Phase, Structure

    if not isinstance(structure, Phase | Structure):
        raise TypeError("structure= is a Structure or a Phase, not a "
                        f"{type(structure).__name__}; after a fit it is "
                        "Refinement.fitted_structure")
    if diagnostics is not None and not (
            isinstance(diagnostics, list | tuple)
            and all(isinstance(d, Diagnostic) for d in diagnostics)):
        raise TypeError("diagnostics= is the list RefinementResult.diagnostics, not a "
                        f"{type(diagnostics).__name__}")
    if phase is not None:
        try:
            if isinstance(phase, bool):
                raise TypeError
            phase = operator.index(phase)
        except TypeError:
            raise ValueError(f"phase= is the phase's index in the structure, counted "
                             f"from 0, not {phase!r}") from None
        if phase < 0:
            raise ValueError(f"phase= counts from 0, not {phase}: the findings of a fit "
                             "are keyed by that index")
    if isinstance(structure, Phase):
        if phase is None and diagnostics is not None:
            raise ValueError(
                "a Phase does not carry its index in the fit, so the diagnostics cannot "
                "be matched to it: pass phase=<index>, or the whole Structure")
        return structure, phase or 0
    index = phase or 0
    if index >= len(structure.phases):
        names = ", ".join(f"{i}: {p.name!r}" for i, p in enumerate(structure.phases))
        raise ValueError(f"phase={index} is out of range; the structure has {names}")
    return structure.phases[index], index


def _findings(diagnostics, phase: int) -> tuple[list[str], list[str]]:
    """The guard's messages about this phase's block among ``diagnostics``,
    and every other code about the block.

    A finding is about the block when its ``where`` reaches it.
    ``CONSTRAINT_ACTIVE``, the one a default LM fit held on the cone gives,
    has no ``where`` and names the block in its message.
    """
    block = f"phases.{phase}.microstrain"
    about = [d for d in diagnostics or []
             if (any(w == block or w.startswith(block + ".") for w in d.where)
                 if d.where else f"{block}: " in d.message)]
    return ([d.message for d in about if d.code == _GUARD_CODE],
            list(dict.fromkeys(d.code for d in about if d.code != _GUARD_CODE)))


def _coefficients(ph) -> np.ndarray:
    """The block's fifteen values, or a refusal naming why they have no surface.

    The symmetry test is ``ParameterTable``'s own for this block, to the same
    tolerance: a set it refuses to refine is one this refuses to draw.
    """
    from ..crystallography.stephens import S_NAMES, stephens_basis
    from ..crystallography.symmetry import resolve_group

    if ph.microstrain is None:
        raise ValueError(f"phase {ph.name!r} has no Stephens microstrain block to draw")
    s = np.array(ph.microstrain.values(), dtype=np.float64)
    if not np.isfinite(s).all():
        named = ", ".join(n for n, v in zip(S_NAMES, s, strict=True) if not np.isfinite(v))
        raise ValueError(f"phase {ph.name!r}: {named} is not finite, so the Stephens "
                         "block has no surface")
    if not np.any(s):
        raise ValueError(f"phase {ph.name!r} has an all-zero Stephens block: "
                         "it is the no-broadening identity and has no surface")
    basis = stephens_basis(resolve_group(ph.space_group, ph.symmetry_operations)
                           ).astype(np.float64)
    allowed = basis.T @ np.linalg.lstsq(basis.T, s, rcond=None)[0]
    if float(np.abs(allowed - s).max()) > 1e-6 * max(float(np.abs(s).max()), 1.0):
        patterns = "; ".join(
            " ".join(f"{int(row[i]):+d}·{S_NAMES[i]}" for i in np.flatnonzero(row))
            for row in basis)
        raise ValueError(
            f"phase {ph.name!r}: its S_HKL do not have the symmetry of "
            f"{ph.space_group!r}, so their surface is not one the phase can have. "
            f"The allowed patterns are {patterns}. A published set often lists one "
            "coefficient of each pattern; every one of them has to be given here")
    return s


def _hull(u: np.ndarray) -> np.ndarray:
    """The triangles joining the directions ``u``, as (faces, 3) indices."""
    from scipy.spatial import ConvexHull

    return ConvexHull(u).simplices


def _lowest(s: np.ndarray, cell, u: np.ndarray, sigma2: np.ndarray,
            floor: float) -> tuple[np.ndarray, np.ndarray]:
    """The minima of σ²/M² below ``floor``: directions (n, 3) and values.

    A region narrower than the sampling can sit between directions that are
    all physical.  σ²/M² is smooth, so its minimum there is downhill from a
    sampled direction no lower than its neighbours on the hull.  Each such
    direction is walked down by a pattern search.  Two ends closer than half
    the sampling's spacing are one region.

    *(Chosen: WP-1318, 2026-12-23 — eight trial directions and that half
    spacing.  They found all eight ⟨111⟩ lobes of a cubic block negative over
    0.003 % of the sphere, at the analytic depth.)*
    """
    from ..crystallography.stephens import directional_sigma2

    faces = _hull(u)
    a, b = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]).T
    start = np.ones(len(u), dtype=bool)
    start[a[sigma2[a] > sigma2[b]]] = False
    start[b[sigma2[b] > sigma2[a]]] = False
    v, value = u[start], sigma2[start]
    spacing = np.sqrt(4.0 * np.pi / len(u))
    step = np.full(len(v), spacing)
    angle = np.arange(8) * np.pi / 4.0
    # halving 24 times from the spacing puts an end within 1e-8 rad of the
    # minimum, where σ²/M² differs from it by rounding
    for _ in range(200):
        live = np.flatnonzero(step > spacing * 2.0**-24)
        if not len(live):
            break
        w = v[live]
        t1 = np.cross(w, np.eye(3)[np.abs(w).argmin(axis=1)])
        t1 /= np.linalg.norm(t1, axis=1)[:, None]
        t2 = np.cross(w, t1)
        trial = w[:, None] + step[live, None, None] * (
            np.cos(angle)[:, None] * t1[:, None] + np.sin(angle)[:, None] * t2[:, None])
        trial /= np.linalg.norm(trial, axis=2, keepdims=True)
        got = directional_sigma2(s, cell, trial.reshape(-1, 3)).reshape(len(live), 8)
        best = got.argmin(axis=1)
        k = np.arange(len(live))
        down = got[k, best] < value[live]
        v[live[down]], value[live[down]] = trial[k, best][down], got[k, best][down]
        step[live[~down]] *= 0.5
    ends: list[int] = []
    for i in np.argsort(value, kind="stable"):
        if value[i] >= floor:
            break
        if all(float(v[i] @ v[e]) < np.cos(0.5 * spacing) for e in ends):
            ends.append(int(i))
    return v[ends], value[ends]


def _surface(s: np.ndarray, cell, n_directions: int) -> dict:
    """The drawn geometry: triangles at radius √|σ²(M)|/M over the sphere.

    ``radius`` and ``bad`` are per direction, ``verts`` (faces, 3, 3),
    ``face_bad`` and ``face_r`` per triangle.  A triangle touching a direction
    below zero is unphysical, so the region is never drawn smaller than it is.
    ``bad_share`` of the sphere and ``bad_radius``, its largest √|σ²|/M, are
    read on at least ``_N_DIRECTIONS`` directions however few are drawn, and a
    region the drawn ones step over gains a vertex at its minimum.
    ``n_measured`` is the count the share is of.

    "Below zero" is the guard's relative tolerance, ``STEPHENS_CONE_TOL`` times
    the largest magnitude, applied to σ²/M².  The guard also floors that
    magnitude at 1.0 over the reflections and this does not; the two differ only
    for a block whose largest value is below 1, far below any physical strain.
    """
    from ..crystallography.spherical_harmonics import sphere_points
    from ..crystallography.stephens import directional_sigma2
    from ..strategy.staged import STEPHENS_CONE_TOL

    dense = sphere_points(max(n_directions, _N_DIRECTIONS))
    measured = directional_sigma2(s, cell, dense)
    floor = -STEPHENS_CONE_TOL * float(np.max(np.abs(measured)))
    ends, depth = _lowest(s, cell, dense, measured, floor)

    u = sphere_points(n_directions)
    if len(ends):
        nearest = directional_sigma2(s, cell, u[(ends @ u.T).argmax(axis=1)])
        u = np.vstack([u, ends[nearest >= floor]])
    sigma2 = directional_sigma2(s, cell, u)
    faces = _hull(u)
    bad = sigma2 < floor
    radius = np.sqrt(np.abs(sigma2))
    # the hull's simplices come in either winding; shading reads the normal,
    # so each is turned to face outward or the surface draws as a checkerboard
    p0, p1, p2 = u[faces[:, 0]], u[faces[:, 1]], u[faces[:, 2]]
    inward = np.einsum("ij,ij->i", np.cross(p1 - p0, p2 - p0), p0 + p1 + p2) < 0.0
    faces[inward] = faces[inward][:, ::-1]
    return {"radius": radius, "bad": bad,
            "bad_share": float((measured < floor).mean()), "n_measured": len(dense),
            "bad_radius": float(np.sqrt(-depth.min())) if len(depth) else 0.0,
            "verts": (u * radius[:, None])[faces],
            "face_bad": bad[faces].any(axis=1),
            "face_r": radius[faces].mean(axis=1)}


def _over_the_surface(ax, verts: np.ndarray, point: np.ndarray) -> bool:
    """Whether ``point`` projects onto the drawn surface in the current view."""
    from mpl_toolkits.mplot3d import proj3d

    m = ax.get_proj()
    x, y, _ = proj3d.proj_transform(*verts.reshape(-1, 3).T, m)
    tri = np.stack([x, y], axis=1).reshape(-1, 3, 2)
    px, py, _ = proj3d.proj_transform(*point, m)
    d = tri - np.array([float(px), float(py)])
    side = np.stack([d[:, i, 0] * d[:, j, 1] - d[:, i, 1] * d[:, j, 0]
                     for i, j in ((0, 1), (1, 2), (2, 0))])
    return bool(((side >= 0.0).all(axis=0) | (side <= 0.0).all(axis=0)).any())


def plot_strain_surface(structure, diagnostics=None, *, phase: int | None = None,
                        path: str | None = None, style: str = "light",
                        n_directions: int = _N_DIRECTIONS, elev: float = 22.0,
                        azim: float = -58.0, font_size: float = BASE,
                        dpi: int = 150, title: str | None = None):
    """Draw a phase's Stephens block as a surface over reciprocal-space directions.

    ``structure`` is a ``Structure``, ``phase`` the index of the phase to draw
    (the first when not given), or a single ``Phase``; after a fit pass
    ``Refinement.fitted_structure``.  ``diagnostics``, that fit's
    ``RefinementResult.diagnostics``, puts the guard's
    ``STEPHENS_STRAIN_NOT_POSITIVE`` finding for ``phases.<phase>.microstrain``
    under the figure, or says the guard stayed silent where the surface goes
    below zero, and names any other code the fit reported for the block.  A
    ``Phase`` passed with ``diagnostics`` needs ``phase``, its index in that fit.

    The distance from the origin along a reciprocal-space direction is the FWHM
    of the ΔM/M distribution there, in ppm, and the colour repeats it.  M is
    1/d², so ΔM/M is 2Δd/d and the Δd/d strain is half the number drawn.  Facets
    where σ²(M) is below zero are drawn at √|σ²| in the ``--bad`` colour, never
    clipped, and the text gives their share and largest radius, since a small
    region can be hidden or face away (``elev``, ``azim``).  No esd is drawn: a
    red region says the coefficients are not quotable.  The reciprocal axes a*,
    b*, c* are drawn from the origin, dotted over the surface where an axis ends
    in front of it or behind it.

    ``n_directions`` points of a Fibonacci lattice sample the sphere, at least
    as many as the quartic has coefficients; ``elev`` and ``azim`` are the view,
    in degrees.  Raises ``ValueError`` for a block that has no surface (absent,
    all zero, not finite, or outside the phase's symmetry).  Returns the
    matplotlib figure and writes it to ``path`` when one is given.
    """
    from ..crystallography.stephens import S_NAMES, reciprocal_frame

    hue = _palette(style)
    ph, phase = _phase_of(structure, diagnostics, phase)
    try:
        n_directions = operator.index(n_directions)
    except TypeError:
        raise ValueError(f"n_directions= is a whole number, not {n_directions!r}") from None
    if n_directions < len(S_NAMES):
        raise ValueError(f"n_directions={n_directions} cannot carry the shape of a "
                         f"quartic with {len(S_NAMES)} coefficients; the default is {_N_DIRECTIONS}")
    s = _coefficients(ph)
    cell = ph.cell.lengths_angles()
    surface = _surface(s, cell, n_directions)
    verts, face_bad, face_r, bad = (surface["verts"], surface["face_bad"],
                                    surface["face_r"], surface["bad"])
    radius = surface["radius"]
    top = float(radius.max())
    # the colour scale and its bar follow the facets drawn in it, not the
    # vertices: a facet touching one bad vertex is drawn red, so a band of good
    # vertices narrower than the sampling leaves no facet on the scale
    good = ~face_bad
    good_top = float(face_r[good].max()) if good.any() else top

    plt = _pyplot()
    from matplotlib import colormaps
    from matplotlib.cm import ScalarMappable
    from matplotlib.colors import LightSource, Normalize
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    # the --bad role, the colour the GUI and the trajectory give a verdict
    # that is not a measurement
    bad_colour = hue["reseeded"]
    cmap = colormaps["viridis"]
    norm = Normalize(vmin=0.0, vmax=good_top)
    colours = np.array([cmap(norm(r)) for r in face_r])
    if face_bad.any():
        from matplotlib.colors import to_rgba
        colours[face_bad] = to_rgba(bad_colour)

    lines = []
    if bad.any():
        # a region found between the measured directions has no share of them
        share, largest = surface["bad_share"], surface["bad_radius"]
        over = (f"{100.0 * share:.3g} %" if share
                else f"about {100.0 / surface['n_measured']:.2g} % or less")
        lines.append(f"σ²(M) < 0 over {over} of directions: outside the physical "
                     "cone, drawn red at √|σ²(M)|, at most "
                     f"{largest:.{0 if largest >= 100.0 else 2}f} ppm.")
    findings, others = _findings(diagnostics, phase)
    lines += [f"{_GUARD_CODE}: {m}" for m in findings]
    if diagnostics is not None and bad.any() and not findings:
        lines.append(f"{_GUARD_CODE} reported nothing for "
                     f"phases.{phase}.microstrain; it tests only the "
                     "fitted reflections.")
    if others:
        lines.append(f"The fit also reported {', '.join(others)} for this block.")

    with _style_context(plt, style, font_size):
        width, height = 6.4, 6.2
        fig = plt.figure(figsize=(width, height), dpi=dpi, FigureClass=_figure_class())
        # the note is measured first and the page grown to hold it, so a caller's
        # own ``savefig`` keeps every line; the drawing keeps its size in inches
        note_top, below = 0.8, 0.0
        if lines:
            wrap = max(20, int(74 * BASE / font_size))
            note = fig.text(0.02, 0.0, "\n".join(textwrap.fill(line, width=wrap)
                                                 for line in lines),
                            ha="left", va="top", fontsize=font_size)
            below = max(0.0, note.get_window_extent().height / fig.dpi + 0.1 - note_top)
            height += below
            fig.set_size_inches(width, height)
            note.set_y((note_top + below) / height)

        def place(x, y, w, h):
            """Axes in inches from the drawing's lower left corner, which stands
            ``below`` inches up a page of the current size."""
            return x / width, (y + below) / height, w / width, h / height

        ax = fig.add_axes(place(0.0, 0.74, 5.38, 5.33), projection="3d")
        ax.add_collection3d(Poly3DCollection(
            verts, facecolors=colours, edgecolors=colours, linewidths=0.0, shade=True,
            lightsource=LightSource(azdeg=225, altdeg=35)))

        reach = 1.2 * top
        ax.set_xlim(-reach, reach)
        ax.set_ylim(-reach, reach)
        ax.set_zlim(-reach, reach)
        ax.set_box_aspect((1, 1, 1), zoom=1.35)
        ax.set_axis_off()
        ax.view_init(elev=elev, azim=azim)

        frame = reciprocal_frame(cell)
        for k, name in enumerate(("a", "b", "c")):
            end = reach * frame[:, k] / np.linalg.norm(frame[:, k])
            line = {"color": hue["obs"], "lw": 1.0}
            if any(_over_the_surface(ax, verts, p * end) for p in (1.0, 1.08)):
                # the surface covers every line, so a label landing on it would
                # name the lobe under it and not its own axis
                line.update(ls=":", lw=1.4, zorder=1e3)
            ax.plot([0.0, end[0]], [0.0, end[1]], [0.0, end[2]], **line)
            ax.text(*(1.08 * end), f"${name}^*$", color=hue["obs"],
                    ha="center", va="center")

        if good.any():
            # a scale nothing is drawn in would be a legend for no facet
            cax = fig.add_axes(place(5.50, 1.86, 0.19, 3.22))
            bar = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), cax=cax)
            bar.set_label("FWHM of ΔM/M = 2Δd/d (ppm)")
            # the page is as wide as the ticks and the label come out, for the
            # note's reason
            needed = cax.get_tightbbox().x1 / fig.dpi + 0.1
            if needed > width:
                if lines:
                    note.set_x(note.get_position()[0] * width / needed)
                width = needed
                fig.set_size_inches(width, height)
                ax.set_position(place(0.0, 0.74, 5.38, 5.33))
                cax.set_position(place(5.50, 1.86, 0.19, 3.22))

        if title is not None:
            fig.suptitle(title, fontsize=font_size, y=1.0 - 0.12 / height)

        if path is not None:
            fig.savefig(path)
    return _handed_back(fig, style)
