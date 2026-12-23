"""WP-1318: the Stephens strain surface, drawn from the coefficients.

The surface is :func:`rietx.crystallography.stephens.directional_sigma2`, which
reads the module's one sum (:func:`~rietx.crystallography.stephens.sigma2_m`)
at the hkl along a unit direction with M = 1 Å⁻².  So the bar is identity, not
tolerance-shopping: along any reflection h the surface equals
``sigma2_m(h)·d⁴``, an isotropic block is a sphere of radius ε, and a block
outside the physical cone draws its region and says so in one line.  The
refined-block half of the bar runs on the brucite acceptance fit, in
``tests/test_acceptance_stephens.py``, where that fit already lives.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from rietx.crystallography.lattice import d_spacings, reciprocal_metric_tensor
from rietx.crystallography.spherical_harmonics import sphere_points
from rietx.crystallography.stephens import (
    S_NAMES,
    directional_sigma2,
    isotropic_coefficients,
    monomial_matrix,
    reciprocal_frame,
    sigma2_m,
    stephens_basis,
)
from rietx.schemas.structure import StephensStrain, Structure
from rietx.viz.plots import PALETTES
from tests.test_stephens import (
    _L4_ROW,
    CELLS,
    _brucite_coef,
    _strain_from_coef,
    brucite,
)

OUT = Path(__file__).parent / "output"

#: (space group, cell): the hexagonal acceptance material, corundum's
#: rhombohedral class on hexagonal axes, and the two low-symmetry cells, whose
#: oblique reciprocal frames are where a wrong B⁻¹ would show
GROUPS = [
    ("P -3 m 1", CELLS[1]),
    ("R -3 c", (4.759, 4.759, 12.992, 90.0, 90.0, 120.0)),
    ("P 1 21/c 1", CELLS[3]),
    ("P -1", CELLS[4]),
]

HKL = np.array([(h, k, ll) for h in range(-3, 4) for k in range(-3, 4)
                for ll in range(-4, 5) if (h, k, ll) != (0, 0, 0)], dtype=float)


def _unit(cell, hkl):
    q = (reciprocal_frame(cell) @ hkl.T).T
    return q / np.linalg.norm(q, axis=1)[:, None]


def _random_block(symbol, cell, seed=7):
    """An in-subspace block near the isotropic ray, anisotropic in every pattern."""
    basis = stephens_basis(symbol).astype(np.float64)
    iso = isotropic_coefficients(cell, 800.0)
    rng = np.random.default_rng(seed)
    return iso + 0.3 * np.abs(iso).max() * (rng.normal(size=basis.shape[0]) @ basis)


def test_the_frame_is_the_reciprocal_metric():
    for cell in CELLS:
        b = reciprocal_frame(cell)
        assert np.allclose(b.T @ b, reciprocal_metric_tensor(*cell), rtol=0, atol=1e-15)
        assert b[1, 0] == 0.0 and b[2, 0] == 0.0 and b[2, 1] == 0.0


@pytest.mark.parametrize("symbol,cell", GROUPS)
def test_the_surface_is_the_module_sum_along_every_reflection(symbol, cell):
    s = _random_block(symbol, cell)
    d = d_spacings(HKL, *cell)
    expected = np.asarray(sigma2_m(monomial_matrix(HKL), s)) * d**4
    got = directional_sigma2(s, cell, _unit(cell, HKL))
    # a block near the cone has directions where the sum cancels toward zero,
    # so the bar is relative to the largest value, not to each one (measured:
    # Linux x86-64 libm missed a per-value 1e-12 on P-3m1, darwin/arm64 did not)
    assert np.allclose(got, expected, rtol=1e-12, atol=1e-12 * np.abs(expected).max())


@pytest.mark.parametrize("cell", CELLS)
def test_an_isotropic_block_is_a_sphere_of_its_microstrain(cell):
    s = isotropic_coefficients(cell, 1250.0)
    got = directional_sigma2(s, cell, sphere_points(2000))
    assert np.allclose(np.sqrt(got), 1250.0, rtol=1e-12, atol=0.0)


def _bad_faces(fig, style) -> int:
    """How many drawn facets carry the --bad hue.  Shading scales a facet's
    rgb by one factor, so the hue is its rgb normalised; the count is
    independent of the depth order the renderer sorts the facets into."""
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    (coll,) = [c for c in fig.axes[0].collections if isinstance(c, Poly3DCollection)]
    rgb = np.asarray(coll.get_facecolor())[:, :3]
    hue = rgb / rgb.sum(axis=1, keepdims=True)
    bad = _bad_rgb(style) / _bad_rgb(style).sum()
    return int(np.all(np.abs(hue - bad) < 1e-6, axis=1).sum())


def _text(fig) -> str:
    return "\n".join(t.get_text() for t in fig.texts)


def _bad_rgb(style="light"):
    from matplotlib.colors import to_rgb

    return np.array(to_rgb(PALETTES[style]["reseeded"]))


def test_an_isotropic_figure_has_no_unphysical_region_and_no_note():
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface

    phase = brucite(_strain_from_coef(_brucite_coef(600.0), vary=False))
    OUT.mkdir(exist_ok=True)
    fig = plot_strain_surface(phase, path=str(OUT / "strain_surface_isotropic.png"))
    assert _text(fig) == ""
    assert _bad_faces(fig, "light") == 0
    plt.close(fig)

    from rietx.viz.strain import _surface

    surface = _surface(np.array(phase.microstrain.values()),
                       phase.cell.lengths_angles(), 1000)
    assert not surface["face_bad"].any()
    radii = np.linalg.norm(surface["verts"].reshape(-1, 3), axis=1)
    assert np.allclose(radii, 600.0, rtol=1e-9)


@pytest.fixture(scope="module")
def outside_the_cone():
    """The guard test's block: the l⁴ pattern driven far negative, so 00l is
    outside the cone."""
    coef = _brucite_coef(600.0)
    coef[_L4_ROW] = -50.0 * abs(coef[_L4_ROW])
    return brucite(_strain_from_coef(coef, vary=False))


@pytest.mark.xdist_group("strain-surface")
@pytest.mark.parametrize("style", ["light", "dark"])
def test_a_block_outside_the_cone_draws_its_region_and_says_so_in_one_line(
        outside_the_cone, style):
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface
    from rietx.viz.strain import _surface

    phase = outside_the_cone
    OUT.mkdir(exist_ok=True)
    fig = plot_strain_surface(phase, style=style,
                              path=str(OUT / f"strain_surface_outside_{style}.png"))
    s = np.array(phase.microstrain.values())
    cell = phase.cell.lengths_angles()
    surface = _surface(s, cell, 4000)
    assert _text(fig) == (f"σ²(M) < 0 over {100.0 * surface['bad_share']:.3g} % of "
                          "directions (red): outside the physical cone.")

    # every facet the geometry calls unphysical is drawn in the --bad colour,
    # and no other is
    assert 0 < _bad_faces(fig, style) == int(surface["face_bad"].sum())
    plt.close(fig)

    # …at its true extent, never clipped to zero: c* lies inside the region,
    # and the vertex nearest it sits at √|σ²| there, not at the origin
    c_star = reciprocal_frame(cell)[:, 2]
    c_star = c_star / np.linalg.norm(c_star)
    sigma2_c = directional_sigma2(s, cell, c_star[None, :])[0]
    assert sigma2_c < 0.0
    tops = surface["verts"].reshape(-1, 3)
    unit = tops / np.linalg.norm(tops, axis=1)[:, None]
    top = tops[np.argmax(unit @ c_star)]
    assert np.linalg.norm(top) == pytest.approx(np.sqrt(-sigma2_c), rel=1e-3)


def test_a_phase_without_a_drawable_block_is_refused():
    from rietx.viz import plot_strain_surface

    with pytest.raises(ValueError, match="no Stephens microstrain block"):
        plot_strain_surface(brucite())
    with pytest.raises(ValueError, match="all-zero"):
        plot_strain_surface(brucite(StephensStrain.from_values([0.0] * 15)))


def _l4_block(scale: float) -> np.ndarray:
    """The P-3m1 pure l⁴ pattern at ``scale``, every other pattern zero."""
    coef = np.zeros(stephens_basis("P -3 m 1").shape[0])
    coef[_L4_ROW] = scale
    return coef


def test_the_colourbar_follows_the_drawn_facets():
    """The bar is drawn when some facet is in its scale, and only then.  The
    l⁴ block driven negative is below zero everywhere but the basal plane: a
    band of vertices there is inside the tolerance, yet every facet touches a
    vertex outside it, so the whole surface is red and a bar would be a legend
    for nothing (review of PR #1620: 22 such vertices, 0 such facets)."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface
    from rietx.viz.strain import _surface

    phase = brucite(_strain_from_coef(_l4_block(-1e6), vary=False))
    surface = _surface(np.array(phase.microstrain.values()),
                       phase.cell.lengths_angles(), 4000)
    # the case the check must tell apart: good vertices, no good facet
    assert (~surface["bad"]).any() and surface["face_bad"].all()
    fig = plot_strain_surface(phase)
    assert len(fig.axes) == 1
    plt.close(fig)

    # the positive arm: a block with facets on the scale gets its bar
    fig = plot_strain_surface(brucite(_strain_from_coef(_brucite_coef(600.0),
                                                        vary=False)))
    assert len(fig.axes) == 2
    plt.close(fig)


def test_rounding_at_the_cone_face_is_not_drawn_as_a_region(monkeypatch):
    """A block on the cone's face, below zero by a round-off-sized amount: the
    positive l⁴ pattern, zero on the basal plane, less an in-plane quartic at
    1e-10 of the largest value, under the guard's 1e-9.  The tolerance keeps it
    off the red; without it the basal band turns red."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface
    from rietx.viz.strain import _surface

    cell = CELLS[1]
    u = sphere_points(4000)
    basis = stephens_basis("P -3 m 1").astype(np.float64)
    in_plane = next(k for k, row in enumerate(basis) if row[S_NAMES.index("s400")])
    coef = _l4_block(1e6)
    top = directional_sigma2(basis.T @ coef, cell, u).max()
    unit = np.zeros_like(coef)
    unit[in_plane] = 1.0
    coef[in_plane] = -1e-10 * top / directional_sigma2(basis.T @ unit, cell, u).max()
    s = basis.T @ coef
    sigma2 = directional_sigma2(s, cell, u)
    # the block does dip below zero on the sampled sphere, inside the tolerance
    assert (sigma2 < 0.0).any()
    assert sigma2.min() > -1e-9 * np.abs(sigma2).max()

    phase = brucite(_strain_from_coef(coef, vary=False))
    assert not _surface(s, cell, 4000)["face_bad"].any()
    fig = plot_strain_surface(phase)
    assert _bad_faces(fig, "light") == 0
    assert "σ²(M) < 0" not in _text(fig)
    plt.close(fig)

    # the positive arm: with no tolerance the same block draws a red band
    monkeypatch.setattr("rietx.strategy.staged.STEPHENS_CONE_TOL", 0.0)
    assert _surface(s, cell, 4000)["face_bad"].any()


def _cubic(s400: float, s220: float):
    """A cubic phase carrying Stephens' two-coefficient block."""
    from tests.test_stephens import make_cell

    values = [s400 if n in ("s400", "s040", "s004")
              else s220 if n in ("s220", "s202", "s022") else 0.0 for n in S_NAMES]
    return brucite().model_copy(update={
        "name": "cubic", "space_group": "P m -3 m", "cell": make_cell(CELLS[0]),
        "microstrain": StephensStrain.from_values(values)})


@pytest.mark.parametrize("phase", [-1, 2, "brucite", 1.0, True])
def test_a_phase_index_the_structure_has_not_is_refused(phase):
    from rietx.viz import plot_strain_surface

    two = Structure(phases=[_cubic(1e6, 1e6), _cubic(1e6, 1e6)])
    with pytest.raises(ValueError, match="phase="):
        plot_strain_surface(two, phase=phase)


def test_a_phase_index_beside_a_bare_phase_is_refused():
    """A Phase is already the one to draw, so an index could only be ignored."""
    from rietx.viz import plot_strain_surface

    with pytest.raises(ValueError, match="drop phase="):
        plot_strain_surface(_cubic(1e6, 1e6), phase=1)


def test_the_diagnostics_are_not_an_argument():
    """The likeliest wrong call passes the fit's findings beside the structure;
    the figure takes none, and says so before drawing."""
    from rietx.viz import plot_strain_surface

    with pytest.raises(TypeError, match="positional argument"):
        plot_strain_surface(_cubic(1e6, 1e6), [])


def test_a_coarse_drawing_says_the_same_about_the_region():
    """The share and the depth are read on the default lattice at least: from 20
    directions of its own the figure gave under 5 % where 7.3 % is negative."""
    from rietx.viz.strain import _surface

    phase = _cubic(1e6, -1.223e6)
    s, cell = np.array(phase.microstrain.values()), phase.cell.lengths_angles()
    coarse, fine = _surface(s, cell, 20), _surface(s, cell, 4000)
    assert coarse["bad_share"] == fine["bad_share"] == pytest.approx(0.073, abs=0.002)
    assert coarse["bad"].sum() >= 8


@pytest.mark.parametrize("n", [-5, 0, 3, 4, 14, 4.7, None])
def test_a_sampling_that_cannot_carry_the_quartic_is_refused(n):
    from rietx.viz import plot_strain_surface

    with pytest.raises(ValueError, match="n_directions="):
        plot_strain_surface(_cubic(1e6, 1e6), n_directions=n)


def test_a_block_that_is_not_finite_is_refused():
    from rietx.viz import plot_strain_surface

    with pytest.raises(ValueError, match="s220, s202, s022 is not finite"):
        plot_strain_surface(_cubic(1e6, np.inf))


@pytest.mark.parametrize("off,refused", [(0.0, False), (0.5e-6, False), (3e-6, True), (1.0, True)])
def test_the_figure_refuses_the_blocks_the_table_refuses(off, refused):
    """A published cubic set typed in as S400 and S220 alone is not cubic, and
    its surface looks like a real one.  The bar is the parameter table's."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface
    from tests.test_stephens import table_for

    phase = _cubic(1e6, 1e6)
    phase.microstrain.s004.value *= 1.0 - off
    if refused:
        with pytest.raises(ValueError, match="not compatible with the lattice symmetry"):
            table_for(phase)
        with pytest.raises(ValueError, match=r"\+1·s400 \+1·s040 \+1·s004"):
            plot_strain_surface(phase)
    else:
        table_for(phase)
        plt.close(plot_strain_surface(phase, n_directions=100))


@pytest.mark.parametrize("n", [15, 100, 4000])
def test_a_region_the_sampling_steps_over_is_drawn(n):
    """Cubic, S220 just under -S400: σ²/M² = a⁴[S400 + (S220 - 2 S400) H²]
    (Stephens 1999, eq. 8) is negative only about ⟨111⟩, H² = 1/3, over 0.003 %
    of the sphere.  No sampled direction meets it at either n, and the figure
    drew all eight lobes as physical and said nothing."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface
    from rietx.viz.strain import _surface

    s400, s220 = 1e6, -1.0001e6
    phase = _cubic(s400, s220)
    cell = phase.cell.lengths_angles()
    depth = np.sqrt(-cell[0] ** 4 * (s400 + (s220 - 2.0 * s400) / 3.0))
    surface = _surface(np.array(phase.microstrain.values()), cell, n)
    assert not surface["bad"][:n].any()
    assert surface["radius"][n:] == pytest.approx([depth] * 8, rel=1e-6)

    fig = plot_strain_surface(phase, n_directions=n)
    assert _bad_faces(fig, "light") > 0
    assert _text(fig).startswith("σ²(M) < 0 over ≲ 0.025 % of directions (red)")
    plt.close(fig)


def test_a_block_on_the_cone_face_gains_no_region():
    """The positive arm of the search: at S220 = -S400 the minimum is zero."""
    from rietx.viz.strain import _surface

    phase = _cubic(1e6, -1e6)
    surface = _surface(np.array(phase.microstrain.values()),
                       phase.cell.lengths_angles(), 1000)
    assert len(surface["bad"]) == 1000 and not surface["bad"].any()


@pytest.mark.xdist_group("strain-surface")
@pytest.mark.parametrize("font_size", [11.0, 16.0])
def test_the_line_under_the_figure_is_one_line_and_on_the_page(outside_the_cone,
                                                              font_size):
    """``path=`` saves with a tight box, which would hide a line that a
    caller's own ``savefig`` cuts off."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface

    fig = plot_strain_surface(outside_the_cone, font_size=font_size)
    (line,) = fig.texts
    assert "\n" not in line.get_text()
    box = line.get_window_extent()
    assert box.y0 >= 0.0 and box.x0 >= 0.0 and box.x1 <= fig.bbox.width
    plt.close(fig)


@pytest.mark.xdist_group("strain-surface")
def test_annotate_false_leaves_the_line_out_and_changes_nothing_else(outside_the_cone):
    """The line goes and so does its strip of page.  The red region, the axis
    labels, the scale and the size of the drawing are what they were."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface

    OUT.mkdir(exist_ok=True)
    noted = plot_strain_surface(outside_the_cone)
    bare = plot_strain_surface(outside_the_cone, annotate=False,
                               path=str(OUT / "strain_surface_unannotated.png"))
    assert _text(noted) and _text(bare) == ""
    assert _bad_faces(bare, "light") == _bad_faces(noted, "light") > 0
    assert bare.get_figheight() < noted.get_figheight() - 0.5

    def kept(fig):
        """What must not move: labels, scale, and the axes' sizes in inches."""
        ax, bar = fig.axes
        inches = [ax_.get_position(original=True).size * fig.get_size_inches()
                  for ax_ in (ax, bar)]
        return [t.get_text() for t in ax.texts], bar.get_ylabel(), np.round(inches, 9).tolist()

    assert kept(bare) == kept(noted)
    assert bare.axes[1].get_tightbbox().x1 <= bare.bbox.width
    assert min(a.get_position(original=True).y0 for a in bare.axes) >= 0.0
    plt.close(noted)
    plt.close(bare)


def test_annotate_takes_no_words():
    """The likeliest misuse hands it the caller's own caption."""
    from rietx.viz import plot_strain_surface

    with pytest.raises(ValueError, match="annotate=.*title="):
        plot_strain_surface(_cubic(1e6, 1e6), annotate="brucite, TRF")


@pytest.mark.parametrize("font_size", [11.0, 16.0, 20.0])
def test_the_scale_is_on_the_page(font_size):
    """Five-digit ticks push the label past a page of fixed width, and it is
    the one place the figure says what it draws and in what unit."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface

    fig = plot_strain_surface(_cubic(1e6, 1e6), font_size=font_size)
    assert fig.axes[1].get_tightbbox().x1 <= fig.bbox.width
    # the drawing itself keeps its size
    box = fig.axes[0].get_position(original=True)
    assert box.width * fig.get_figwidth() == pytest.approx(5.38)
    plt.close(fig)


def test_the_scale_says_it_is_twice_the_d_spacing_strain():
    """ε is ΔM/M, so half of it is what the package reports as Δd/d."""
    import matplotlib.pyplot as plt

    from rietx.model.profiles.caglioti import microstrain_from_strain_coefficient
    from rietx.viz import plot_strain_surface

    phase = brucite(StephensStrain.isotropic(1000.0, brucite().cell))
    radius = float(np.sqrt(directional_sigma2(
        np.array(phase.microstrain.values()), phase.cell.lengths_angles(),
        np.array([[0.0, 0.0, 1.0]])))[0])
    assert 1e6 * microstrain_from_strain_coefficient(
        np.degrees(radius * 1e-6)) == pytest.approx(radius / 2.0, rel=1e-12)
    fig = plot_strain_surface(phase)
    assert "ΔM/M = 2Δd/d (ppm)" in fig.axes[1].get_ylabel()
    plt.close(fig)


def test_an_axis_ending_over_the_surface_is_drawn_across_it():
    """The surface covers the axis lines and no label.  Seen along a*, its label
    lies on the surface with no line to it, so it named the lobe beneath."""
    import matplotlib.pyplot as plt

    from rietx.viz import plot_strain_surface

    def dotted(**view):
        fig = plot_strain_surface(_cubic(1e6, 1e6), n_directions=200, **view)
        styles = [line.get_linestyle() for line in fig.axes[0].lines]
        plt.close(fig)
        return styles

    assert dotted(elev=0.0, azim=0.0) == [":", "-", "-"]
    assert dotted(elev=90.0, azim=-90.0) == ["-", "-", ":"]


def test_the_result_and_the_refinement_are_refused_by_name():
    """The likeliest wrong first call hands over the object one step up."""
    from rietx import Instrument, Refinement
    from rietx.schemas.results import RefinementResult
    from rietx.viz import plot_strain_surface

    phase = _cubic(1e6, 1e6)
    structure = Structure(phases=[phase])
    with pytest.raises(TypeError, match="fitted_structure"):
        plot_strain_surface(RefinementResult.model_construct())
    with pytest.raises(TypeError, match="fitted_structure"):
        plot_strain_surface(Refinement(structure, Instrument.bragg_brentano()))
