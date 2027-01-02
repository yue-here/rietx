"""WP-0404 — cross-backend Jacobian agreement.

DESIGN.md's mitigation for *backend drift* (small op vocabulary + mandatory
cross-backend tests), made executable: every way rietx can produce a Jacobian
is compared against the analytic one on the same compiled state, so a backend
that starts computing a different derivative is caught here rather than in an
esd three milestones later.

The matrix
----------
**Methods** (all compared against the analytic assembly, ``backend="numpy"``
under the default fp64 policy):

* ``fd`` — central differences of the numpy residual, the reference that is
  independent of *both* the analytic chain and autodiff;
* ``jax`` — chunked jacfwd (WP-0402), ``importorskip``-gated;
* ``torch`` — fp64 CPU ``torch.func.jvp`` (WP-0408), ``importorskip``-gated;
* ``numpy+fp32`` / ``jax+fp32`` / ``torch+fp32`` — the WP-0403 mixed-precision
  *policy*, which is not a backend but a layer over whichever one built the
  columns, so it composes with all three and needs no optional dependency.

The Apple-GPU backend (``torch-mps``) is deliberately **not** a row here: its
fp32 is the device's, not a policy's, so it is compared against the *torch fp64*
Jacobian under WP-0403's reduced-precision bars in
``tests/test_backend_torch.py`` rather than against the analytic one under the
fp64 bars used below.

**Configs**: the 18 ``ANALYTIC_FAMILIES`` on the v0.2 lab state, plus the five
WP-0401 golden states — ``toy_lebail`` (Le Bail snapshot + P-spline penalty
rows), ``toy_pawley`` (aux intensity block + overlap-restraint rows),
``toy_rich`` (aniso ADPs + March-Dollase + *nonzero* extinction + displacement/
transparency), and the real-data ``srm660c`` / ``nac`` (marked ``slow``).
Joint (stacked ``run_multi_least_squares`` layout) and the
stage-boundary recompiles get their own tests below, the stacked layout in
Rietveld and in Pawley mode (WP-2104: each pattern's intensity block rides
after the table's columns).  Le Bail is single-pattern only.

**Every compile declares its windows** (WP-2002), as ``test_backend_shim``'s
do.  ``compile_model``'s default is the closing stage's ``CLOSING_WINDOW_TOL``,
which also takes the closing FCJ node rule, and the matrix was sized and
measured at ``WINDOW_AREA_TOL``.  Inherited, the closing windows made
``satellites`` 14.6x the window points (5 870 to 85 704), and its jax row
held 17 GB and ran 273 s on an M-series Mac, past the CI runner's memory.  They
also took the one-sided ``axial_hl`` column at H/L = 0 from 4.7e-2 to 7.1e-5,
because the profile's first-order response to H/L there is the coarser
quadrature's and vanishes as the nodes converge, so the WP-1953 test below
compared two columns of noise.  Both rules run the same derivative code.

Tolerances
----------
The fp32 bars are **imported** from ``backend.linalg64`` (WP-0403 owns them);
restating the numbers here would be the exact drift this file exists to catch.
The fp64 bars are declared here, in the v0.2 style: per-column relative L2
< 5e-3 and cosine > 0.99999.

Two documented exceptions, neither of them drift:

* **The FCJ S/L == H/L kink.**  The quadrature split point ξ_kink = |S/L − H/L|
  sits at its own non-differentiable zero when the two axial ratios are equal
  (``srm660c`` starts exactly there), so the analytic node-FD (right-sided),
  jacfwd (sign(0) = 0 subgradient) and central FD legitimately disagree at the
  few-1e-3 level — measured jax-vs-analytic 6.1e-3 on ``axial_hl``.  Those two
  columns get WP-0402's loose bar, and only when the state actually sits on the
  kink.  ``_lab_state``/``toy_rich`` use unequal ratios on purpose.
* **Axial columns routed to FD** (``DerivativeBases.axial_ok`` False, i.e.
  both axial ratios zero with FCJ nodes allocated): autodiff correctness *at* that
  discontinuity was declared out of scope in WP-0401, so those columns are
  excluded explicitly rather than quietly tolerated.  No config here triggers
  it; the check asserts that, so the exclusion cannot go silent.

Why central differences
-----------------------
Forward differences carry O(h) truncation error, and on real data with sharp
peaks that is not small: measured against the analytic column, forward FD sits
6.2e-3 away on ``srm660c``'s ``phases.0.cell.a`` and 4.7e-3 on ``nac``'s — at or
past the 5e-3 bar, for reasons that have nothing to do with any backend.  The
same two columns with central differences (O(h²)) land at 4.3e-5 and 2.2e-5.  A
bar loose enough to accommodate forward FD would be too loose to catch drift, so
the FD *reference* here is central; the forward-difference variant remains
under test where it belongs, as the v0.2 harness
(``test_v02_core.test_analytic_jacobian_matches_fd``).
"""

from __future__ import annotations

import copy

import numpy as np
import pytest

from rietx import Instrument, Parameter, PatternData
from rietx.backend.linalg64 import (
    COLUMN_COSINE_MIN,
    COLUMN_REL_L2_MAX,
    FP32_JACOBIAN,
    precision_policy,
)
from rietx.model.forward import WINDOW_AREA_TOL, compile_model
from rietx.optimize.least_squares import (
    _fd_typicals,
    _jacobian_for,
    _make_jacobian,
    _make_residual,
    _multi_closures,
    fd_step,
    run_least_squares,
)
from rietx.params.vector import VAR_PREFIX, AffineTie, ParameterTable
from rietx.strategy.staged import Stage
from tests.test_backend_shim import STATES
from tests.test_schemas import make_lab6
from tests.test_v02_core import ANALYTIC_FAMILIES, _lab_state

#: fp64 agreement bars — declared here (the v0.2 harness's numbers).  The fp32
#: pair is imported above: WP-0403 owns COLUMN_REL_L2_MAX / COLUMN_COSINE_MIN.
REL_L2_MAX = 5e-3
COSINE_MIN = 0.99999

#: the loose bar for a column sitting on a documented kink of the
#: parameterisation (WP-0402's convention, reused verbatim)
KINK_REL_L2_MAX = 2e-2
KINK_COSINE_MIN = 0.9995
KINK_PATHS = frozenset({"instrument.geometry.axial_sl",
                        "instrument.geometry.axial_hl"})

#: the FD-step oracle's cut (:func:`_column_errors`): a column under this
#: fraction of the largest is left out of *that* test.  The agreement matrix no
#: longer uses it (WP-1955).  Every column under it in the matrix was live: the
#: aperture at zero (2.6e-8 of the largest) and nac's two Biso and six
#: background columns (1.3e-9 to 1.3e-7).  Every backend met nac's at its own
#: scale, within 2.4e-7.
DEAD_COL_FRAC = 1e-6

#: the joint reference's FD step, the v0.2 harness's rule (applied
#: ±h, centrally); the single-pattern reference takes the package's own
#: ``fd_step`` (WP-1936)
FD_STEP = 1e-6


# ----------------------------------------------------------------------
# configs: (model, table) at a compiled expansion point
# ----------------------------------------------------------------------
def _families_state(*, shape: str = "tchz_pv", axial_hl: float | None = None,
                    axial_sl: float | None = None):
    """The 18 analytic column families on the v0.2 lab Bragg-Brentano state.

    ``shape="voigt"`` swaps in WP-0405's true Gaussian⊗Lorentzian peak, which is
    a *different derivative path* for the same parameters: the width columns then
    come from ``voigt_derivs``' ∂V/∂(σ,γ) via the Faddeeva w(z) rather than from
    the TCHZ polynomial forms.  Built here rather than added to
    ``test_backend_shim.STATES`` on purpose — that registry is guarded by
    bit-identity goldens which are WP-0401's artefact, while this file only needs
    a compiled expansion point.
    """
    structure, ins, pattern = _lab_state()
    ins.profile.shape = shape
    if axial_hl is not None:
        ins.geometry.axial_hl.value = axial_hl
    if axial_sl is not None:
        ins.geometry.axial_sl.value = axial_sl
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ANALYTIC_FAMILIES:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.shape == shape
    return model, table, {}


def _state_families():
    return _families_state()


def _state_manual_background():
    """A manual background's heights free beside the analytic families
    (WP-2382).  Its cardinal rows are design rows, the same branch as a
    Chebyshev coefficient's, so the traced backends must build the identical
    linear block from the cubic spline's rows."""
    from rietx.schemas.instrument import BackgroundManual

    structure, ins, pattern = _lab_state()
    ins.background = BackgroundManual.from_points(
        [18.0, 30.0, 47.5, 71.0, 96.0, 119.98], [52.0, 58.0, 55.0, 61.0, 54.0, 50.0])
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in [*ANALYTIC_FAMILIES, "instrument.background.h*"]:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.bkg_points is not None
    return model, table, {}


def _state_families_voigt():
    return _families_state(shape="voigt")


def _state_families_box():
    """The analytic families with the monochromator box live and free (WP-2324).

    The box width b = |box_a + box_b·tanθ| is a fifth per-reflection scalar the
    peak chain differences against a ∂Ω/∂b plane, so its two columns, and its
    coupling into the zero, cell, displacement and transparency columns through
    the drawn position, are a derivative path no other row evaluates.  The
    coefficients put the box's zero at tanθ = 0.5 (2θ ≈ 53°), inside the
    pattern, so reflections near it take the small-box quadrature and the rest
    the closed form, under the FCJ quadrature the lab state carries.
    """
    structure, ins, pattern = _lab_state()
    ins.profile.box_a = Parameter(value=0.2)
    ins.profile.box_b = Parameter(value=-0.4)
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in [*ANALYTIC_FAMILIES, "instrument.profile.box_a",
                 "instrument.profile.box_b"]:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.box
    return model, table, {}


def _state_families_tail():
    """The analytic families with an instrument tail live and free (WP-2351).

    The tail extent m = m0 + m1·tanθ, read at each line's drawn 2θ, is a
    fifth per-reflection scalar in the box's slot: its two coefficients take
    the exact column (``least_squares._tail_equation_column``), and every
    column that moves a drawn position moves m too, through the chain.  The
    coefficients put m's sign change at tanθ = 0.12/0.42 (2θ ≈ 31.9°), inside
    the pattern, so each branch has a reflection under the FCJ quadrature the
    lab state carries: (100) at 21.4° takes the high-angle tail (m ≈ +0.69Γ),
    (110) at 30.4° the small-extent rule (+0.098Γ, under
    ``TAIL_SERIES_RATIO``), and (111) at 37.4° the low-angle tail (−0.36Γ).

    The pattern stops at 40°, and that is the jax row's size.  The traced
    backends evaluate the tail per reflection, and jax compiles each call
    site's scaled E₁ (two ``fori_loop`` bodies) and erfcx separately, so its
    cost goes with the reflection count: one measurement each, Linux x86-64,
    2026-12-15, put the jax Jacobian at about 60 s and 2.7 GB peak RSS cut at
    60°, 45 s and 1.9 GB at 45°, and 30 s and 1.6 GB at 40° (torch 17 s and
    0.8 GB).  Every analytic family stays free.
    """
    from rietx.schemas.peak_equation import PeakEquation

    structure, ins, pattern = _lab_state()
    ins.peak_equations = [PeakEquation(
        target="tail_extent", expression="m0 + m1*tan(theta)",
        coefficients={"m0": Parameter(value=0.12), "m1": Parameter(value=-0.42)})]
    keep = np.asarray(pattern.two_theta) < 40.0
    pattern = PatternData(two_theta=np.asarray(pattern.two_theta)[keep].tolist(),
                          intensity=np.asarray(pattern.intensity)[keep].tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in [*ANALYTIC_FAMILIES, "instrument.peak_equations.0.m0",
                 "instrument.peak_equations.0.m1"]:
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.inst_tail is not None and model.phases[0].fcj_n.any()
    return model, table, {}


def _state_axial_one_zero():
    """H/L on its bound of zero beside a positive S/L (WP-1953): a live
    aberration whose axial columns take the node-FD path, and where a traced
    backend differentiates the uniform-limit branch of the FCJ weights."""
    return _families_state(axial_hl=0.0)


def _state_sharp_widths(*, uv: float = 1e-5, w_floor: float = 0.0):
    """11-BM's resolution with ``w`` an identity row on its floor (WP-1936).

    The peak chain differences each reflection's width, and a width is curved
    on the scale of its own variance, here Γ² ≈ 1e-6-1e-5 deg².  The step that
    held for every lab state, 1e-6 absolute below 1, is then a tenth of that
    scale: against jax it put 9.3e-2 into ``w``'s column, 9.5e-3 into ``v``'s
    and 1.8e-3 into ``u``'s.  :func:`~rietx.optimize.least_squares.fd_step`
    sizes a width's step by its unit, and every column lands within 1.1e-7.
    ``w`` sits on its floor, so the reference differences it from above
    (:func:`_central_fd_jacobian`).

    ``uv`` and ``w_floor`` build the Caglioti tie instead (WP-1955): U = V = 0
    beside W on the Γ_G² floor, where every reflection's g2 *is* the floor.
    """
    structure = make_lab6()
    structure.phases[0].scale.value = 2e-4
    ins = Instrument.debye_scherrer(wavelength=0.41368)
    ins.source.dispersion = None
    profile = ins.profile
    profile.u.value, profile.v.value = uv, uv
    profile.w = Parameter(value=w_floor, min=w_floor, max=1.0, unit="deg^2")
    profile.x.value, profile.y.value = 2e-3, 1e-3
    tt = np.arange(5.0, 30.0, 0.001)
    rng = np.random.default_rng(3)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "phases.0.atoms.La.biso",
                 "instrument.zero_shift", "instrument.profile.*"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_families_tied():
    """``families`` with user constraints declared (WP-1070).

    A tie is a *new derivative path*, and an asymmetric one.  The traced
    backends get it for free — ``decode`` is a constant matmul and autodiff
    walks straight through C — while the numpy Jacobian has to *choose* a branch
    from the rows C touches, because each analytic branch computes only what it
    was written for.  So this row is where the choice is checked against three
    independent opinions.

    Four shapes, one per outcome of that choice: an identity tie and a general
    affine one (scale ≠ 1 **and** a constant) on the site branch, which
    reads its coefficients off C (WP-2314); a general affine tie between two
    width scalars on the peak chain, which finite-differences θ through
    ``decode``; and a background tie the gate sends to the whole-model FD
    fallback instead — so the one column numpy finite-differences is compared
    against exact ones.
    """
    structure, ins, pattern = _lab_state()
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    table.set_tie("phases.0.atoms.B.occ",
                  AffineTie.identity("phases.0.atoms.La.occ"))
    table.set_tie("phases.0.atoms.B.biso",
                  AffineTie(terms=(("phases.0.atoms.La.biso", 2.0),), const=0.1))
    table.set_tie("phases.0.gauss_strain",
                  AffineTie(terms=(("phases.0.lor_size", 2.0),), const=0.001))
    table.set_tie("instrument.background.c1",
                  AffineTie.identity("instrument.background.c0"))
    table.refresh_ties()
    for path in [*ANALYTIC_FAMILIES, "instrument.background.c0"]:
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_toy_body():
    """A rigid body's atoms as a **derived block** (WP-1804): the toy C6Br body.

    A derived row is a new derivative path with no row of C behind it, so the
    asymmetry ``families_tied`` guards shows up one rank up.  The traced
    backends differentiate ``decode`` through the block's ``xp`` twin, while
    the numpy Jacobian has to *decide* a branch for the origin, rotation and
    cell columns from the declared reach (``_column_extras`` →
    ``reach_block``), and its restraint block chains ``R_phys`` through
    ``local_jacobian``.  A bond restraint joins a body atom to the free Li, so
    the restraint rows reach every body column; the fd, jax and torch rows
    are three independent opinions on all of it.
    """
    from tests.test_derived_block import _build_block, _theta_at, _toy_pattern

    table, _, structure = _build_block(restraint=True)
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    # a pose off the identity, so the rotation columns are not at their
    # symmetric point; the origin and increment are free entries of the table
    theta = _theta_at(table)
    table.commit(theta)
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, _toy_pattern(), mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.restraints is not None
    return model, table, {}


def _state_toy_planarity():
    """A planarity restraint's rows (WP-1809): an eigenvector, per atom.

    The rows are signed distances to a least-squares plane, so their numpy
    Jacobian is the closed-form eigenvector derivative while the traced
    backends differentiate ``xp.linalg.eigh`` itself, and the fd row
    differences the residual: three opinions on a path no other config has.
    A buckled ring in a triclinic cell, one atom entering twice through a
    lattice image, every coordinate and the whole cell free.
    """
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Atom, Cell, Phase, PlanarityRestraint, Structure

    xyz = [(0.10, 0.20, 0.30), (0.25, 0.22, 0.31), (0.30, 0.35, 0.28),
           (0.20, 0.45, 0.33), (0.07, 0.38, 0.27)]
    cell = Cell(**{k: P(value=v, vary=True) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"),
        (7.1, 8.3, 9.2, 81.0, 97.0, 104.0), strict=True)})
    structure = Structure(phases=[Phase(
        name="ring", space_group="P1", cell=cell, scale=P(value=1e-3),
        atoms=[Atom(label=f"C{k}", species="C", x=P(value=x, vary=True),
                    y=P(value=y, vary=True), z=P(value=z, vary=True))
               for k, (x, y, z) in enumerate(xyz)],
        restraints=[PlanarityRestraint(
            atoms=["C0", "C1", "C2", "C3", "C4", "C0"], sigma=0.02,
            symmetries=[None] * 5 + ["1_556"])])])
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    tt = np.arange(20.0, 40.0, 0.1)
    pattern = PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert model.restraints is not None and model.restraints.n_rows == 6
    return model, table, {}


def _state_toy_torsion():
    """Two torsion restraints' rows (WP-1815): a circular difference via atan2.

    The numpy Jacobian is the closed-form torsion gradient chained through
    ``cartesian_frame`` and the metric, the traced backends differentiate
    ``xp.arctan2`` of the same two arguments, and the fd row differences the
    residual.  One chain sits 2.6° short of its 180° target, so the row is
    read beside the cut the angle has and the difference does not; the other
    is at 99° against a target of 60°, its fourth atom named through an
    explicit image.  Every coordinate and the whole cell are free, in a
    triclinic cell.
    """
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Atom, Cell, Phase, Structure, TorsionRestraint

    xyz = [(0.10, 0.20, 0.30), (0.25, 0.22, 0.31), (0.30, 0.35, 0.28),
           (0.45, 0.37, 0.295), (0.36, 0.43, 0.44)]
    cell = Cell(**{k: P(value=v, vary=True) for k, v in zip(
        ("a", "b", "c", "alpha", "beta", "gamma"),
        (7.1, 8.3, 9.2, 81.0, 97.0, 104.0), strict=True)})
    structure = Structure(phases=[Phase(
        name="chain", space_group="P1", cell=cell, scale=P(value=1e-3),
        atoms=[Atom(label=f"C{k}", species="C", x=P(value=x, vary=True),
                    y=P(value=y, vary=True), z=P(value=z, vary=True))
               for k, (x, y, z) in enumerate(xyz)],
        restraints=[
            TorsionRestraint(atoms=["C0", "C1", "C2", "C3"], target_deg=180.0, sigma=2.0),
            TorsionRestraint(atoms=["C0", "C1", "C2", "C4"], target_deg=60.0, sigma=3.0,
                             symmetries=[None, None, None, "."])])])
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    tt = np.arange(20.0, 40.0, 0.1)
    pattern = PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert model.restraints is not None and model.restraints.n_rows == 2
    return model, table, {}


def _toy_linear_inputs():
    """Two fcc phases with one linear row, their instrument and a flat pattern."""
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Atom, Cell, LinearRestraint, Phase, Structure

    def fcc(name, species, a, scale):
        return Phase(name=name, space_group="F m -3 m",
                     cell=Cell(a=P(value=a, vary=True), b=P(value=a), c=P(value=a),
                               alpha=P(value=90.0), beta=P(value=90.0),
                               gamma=P(value=90.0)),
                     scale=P(value=scale, vary=True, min=0.0),
                     atoms=[Atom(label=species, species=species, x=P(value=0.0),
                                 y=P(value=0.0), z=P(value=0.0))])

    structure = Structure(
        phases=[fcc("cu", "Cu", 3.615, 1e-3), fcc("ni", "Ni", 3.524, 6e-4)],
        restraints=[LinearRestraint(
            terms=[("phases.0.scale", 2.0), ("phases.1.scale", -3.0),
                   ("phases.1.cell.a", 0.25)],
            target=0.5, sigma=0.01, weight=2.0)])
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    tt = np.arange(40.0, 80.0, 0.1)
    pattern = PatternData(two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist())
    return structure, ins, pattern


def _state_toy_linear():
    """A structure-level linear restraint across two phases (WP-1942).

    One row Σ cₖ·pₖ over both phases' scales and one phase's cell edge: its
    numpy Jacobian is the constant coefficient row chained through C (the cubic
    cell ties b and c to a, so the edge's column carries one term), the traced
    backends differentiate the python-float-times-value sum, and the fd row
    differences the residual.  Every scale and cell free.
    """
    structure, ins, pattern = _toy_linear_inputs()
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert model.restraints is not None and model.restraints.n_rows == 1
    return model, table, {}


def _state_toy_formula():
    """Soft restraints on a formula (WP-1995): the linear state's two phases.

    Three rows.  A smooth nonlinear one over both scales and one edge, naming
    an edge twice; a hinge on its sloping side; and a hinge on its flat side,
    whose columns are exactly 0 on every backend.  The numpy column is
    ``Expression.gradient`` chained through C, and the traced backends
    differentiate the residual.
    """
    from rietx.schemas.structure import ExpressionRestraint

    structure, ins, pattern = _toy_linear_inputs()
    cu, ni = "phases.0.cell.a", "phases.1.cell.a"
    structure.restraints = [
        ExpressionRestraint(
            expression="s*exp(-a/b) + log(a*c)*t", target=0.1, sigma=0.01, weight=2.0,
            paths={"s": "phases.0.scale", "t": "phases.1.scale", "a": cu, "b": ni,
                   "c": cu}),
        ExpressionRestraint(expression="max(0, a^3 - 47)", sigma=0.5, paths={"a": cu}),
        ExpressionRestraint(expression="max(0, a - 3.7)", sigma=1e-3, paths={"a": ni})]
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    assert model.restraints is not None and model.restraints.n_rows == 3
    return model, table, {}


def _state_families_variable():
    """A **named variable** carrying the columns instead of a model path (WP-1119).

    The row ``families_tied`` is one rank up: there, a model parameter is the
    master and its name is what ``_make_jacobian`` dispatches on.  Here nothing
    in the model is the master — ``vars.B`` is a synthetic entry with no field
    behind it — so the free path's name matches **no** analytic branch, and the
    numpy Jacobian has to decide the branch from what the column *reaches*
    instead (``_column_identities``).  That is a new way to widen C, which is
    what obliges this file to grow a row (root CLAUDE.md § Backends).

    It is also the row that would have caught the defect WP-1119 found by
    measuring instead: un-gated, a variable's column falls to the whole-model FD
    fallback while the same constraint spelled with a model master takes the
    peak chain, and the two disagree by ~1e-6.  The traced backends walk
    straight through C either way and so are the independent opinion.

    Three shapes, one per branch the reach can name: Biso rows on the
    site branch, the peak chain before WP-2314 (several reached paths,
    all direct), a phase scale at coefficient 1
    on the closed-form ``_scale_column`` (one reached path, the case that is
    licensed to keep the linear branches), and a Wyckoff DOF, where the reach is
    ``[…x, …dof.0]`` and only the *directly* driven ``dof.0`` may name the
    column — otherwise a coordinate DOF is dispatched as a coordinate and takes
    the wrong branch.
    """
    structure, ins, pattern = _lab_state()
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for name, value, lo, hi in (("B", 0.5, 0.0, 25.0),
                                ("S", float(structure.phases[0].scale.value),
                                 0.0, np.inf),
                                ("D", 0.1993, -1.0, 1.0)):
        table.add_parameter(f"{VAR_PREFIX}{name}", value, vary=True,
                            lo=lo, hi=hi)
    table.set_tie("phases.0.atoms.La.biso", AffineTie.identity(f"{VAR_PREFIX}B"))
    table.set_tie("phases.0.atoms.B.biso",
                  AffineTie(terms=((f"{VAR_PREFIX}B", 2.0),), const=0.1))
    table.set_tie("phases.0.scale", AffineTie.identity(f"{VAR_PREFIX}S"))
    table.set_tie("phases.0.atoms.B.dof.0", AffineTie.identity(f"{VAR_PREFIX}D"))
    table.refresh_ties()
    for path in ("phases.0.cell.a", "instrument.background.c0"):
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_expression():
    """Two targets set by **expressions the user wrote** (WP-1964).

    An expression block is a derived block whose map is a parsed tree, so it is
    a new derivative path: the numpy column comes from the tree's own
    forward-mode rules chained through ``local_jacobian``, and the traced
    backends differentiate the same tree's evaluation.  Two shapes: the
    Einstein cell edge, whose block also writes the cubic ``b`` and ``c``
    (the followers it takes over from C), and a Debye Biso inside an ``if``,
    whose dead branch carries a guarded logarithm.  Three variables are shared
    between them, so a column reaches both blocks.
    """
    structure, ins, pattern = _lab_state()
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for name, value in (("zero_a", 4.155), ("grad", 0.02), ("theta", 150.0),
                        ("b1", 0.6)):
        table.add_parameter(f"{VAR_PREFIX}{name}", value, vary=True)
    table.add_expression("phases.0.cell.a", "zero_a + grad/(exp(theta/T) - 1)",
                         variables={n: f"{VAR_PREFIX}{n}"
                                    for n in ("zero_a", "grad", "theta")},
                         constants={"T": 300.0})
    table.add_expression("phases.0.atoms.La.biso",
                         "if(T > 0, b1*debye(theta/T), log(T))",
                         variables={n: f"{VAR_PREFIX}{n}" for n in ("b1", "theta")},
                         constants={"T": 300.0})
    assert table.set_vary(["instrument.background.c0"], True)
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_tie_expression():
    """A formula tie declared on a **single refinement** (WP-2118).

    ``expression`` builds its blocks on a bare table; this row builds them the
    way a caller does, through ``Refinement.tie(path, expression=...)``, so the
    table is the one ``_apply_ties`` rebuilds: the linear ties first, then the
    formula.  One variable is the source of a linear tie *and* an input of the
    formula, as the maintainer's ruling of 2026-11-07 has a model parameter
    read (tie it to a variable, name the variable), so its column reaches an
    affine row and a derived row at once.  The second variable reaches the
    formula alone, through a Debye function.  The third sets a background
    coefficient through a formula, whose column read off C was zero (found
    with issue #2511).
    """
    from rietx.refine import Refinement

    structure, ins, pattern = _lab_state()
    ref = Refinement(structure, ins)
    ref.add_variable("B_La", 0.4, vary=True, min=0.0, max=25.0)
    ref.add_variable("thD", 900.0, vary=True, min=100.0, max=3000.0)
    ref.tie("phases.0.atoms.La.biso", "vars.B_La")
    ref.tie("phases.0.atoms.B.biso",
            expression="B_La * debye(thD / 300) + 1062.9 * 300 / thD^2")
    ref.add_variable("bk", 1.2, vary=True)
    ref.tie("instrument.background.c1", expression="0.5 * bk^2 - bk")
    table = ref._working_table()
    table.set_vary(["*"], False)
    for path in ("vars.*", "phases.0.cell.a", "instrument.background.c0"):
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_centroid_origin():
    """The origin restraint of a ``"centroid"`` polar phase (WP-1912).

    A new **row block** rather than a new column: Flack & Schwarzenbach's
    (1988) eq 9 below every other row, whose numpy rows are a frozen
    aₙ·Δ_p matrix chained through C while the traced backends differentiate
    ``origin_residual`` through ``rows.assemble``.  Synthetic zincite with
    both z DOFs free, so the shift the rows fix is live, beside the scale, the
    cell and the two Biso the coordinates trade against.
    """
    from rietx import Refinement
    from rietx.model.origin import compile_origin
    from rietx.schemas.structure import Structure
    from tests.test_floating_origin import Z_O, _zincite, _zincite_instrument

    ins = _zincite_instrument()
    grid = np.arange(20.0, 100.0, 0.03)
    truth = Refinement(Structure(phases=[_zincite(Z_O)]), ins, history=False)
    y = np.asarray(truth.predict(grid)) + 50.0
    pattern = PatternData(two_theta=grid.tolist(), intensity=y.tolist())
    structure = Structure(phases=[_zincite(Z_O + 0.01, "centroid")])
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.cell.a", "phases.0.cell.c",
                 "phases.0.atoms.*.dof.*", "phases.0.atoms.*.biso"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    model.origin = compile_origin(model, table)
    assert model.origin is not None and model.origin.n_rows == 1
    return model, table, {}


def _state_capillary_offsets():
    """The eq (4) capillary displacement pair, both free (WP-1073).

    A new derivative path with no row of its own until now: the two offsets
    move the peak *position* through a shape (sin 2θ, cos 2θ) that no other
    state carries, and the numpy Jacobian claims them on the peak-chain branch
    via ``scalar_chain_supported``.  ``instrument.zero_shift`` is freed beside
    them deliberately — {1, sin2θ, cos2θ} is exactly the collinear trio a
    capillary fit has to separate, so this is also the state where three
    backends have to agree about three near-parallel columns rather than one.

    A local config rather than a ninth entry in ``test_backend_shim.STATES``:
    that registry is guarded by bit-identity goldens, and this file needs only
    a compiled expansion point (the ``families_voigt`` precedent above).
    """
    from rietx.schemas.instrument import Instrument
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_coordinates import make_rutile

    structure = make_rutile()
    structure.phases[0].scale.value = 8.0e-3
    ins = Instrument.debye_scherrer(wavelength=1.5406,
                                    goniometer_radius_mm=200.0)
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 8e-3
    ins.zero_shift.value = 0.01
    # off the origin on both axes: at 0 the columns would still be exact, but
    # the *state* would not carry the shift they produce inside the windows
    ins.geometry.capillary_offset_along_beam.value = 0.15
    ins.geometry.capillary_offset_across_beam.value = -0.10

    grid = np.arange(15.0, 90.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0())) + 20.0
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "phases.0.cell.a", "instrument.zero_shift",
                  "instrument.geometry.capillary_offset_along_beam",
                  "instrument.geometry.capillary_offset_across_beam"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_automatic_slit():
    """A Bragg-Brentano specimen behind an automatic divergence slit (WP-2424).

    sin θ rides on ``_absorption``, which each analytic column applies for
    itself, so a structural column that left it out would be wrong by a factor
    of 6 across the pattern.  A finite µt sits beside it, since the two multiply.
    """
    from rietx.schemas.instrument import Instrument
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_coordinates import make_rutile

    structure = make_rutile()
    structure.phases[0].scale.value = 8.0e-3
    ins = Instrument.bragg_brentano(radiation="CuKa", goniometer_radius_mm=240.0,
                                    mu_t=0.4)
    ins.geometry.divergence_slit = "automatic"
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 8e-3
    grid = np.arange(20.0, 100.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0())) + 20.0
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "phases.0.cell.a", "instrument.zero_shift",
                  "instrument.geometry.sample_displacement",
                  "phases.0.atoms.*.biso", "phases.0.atoms.*.dof.*"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_extra_components():
    """An additive background peak, all three parameters free.

    The peak is a term *added* to the pattern rather than a factor inside the
    peak chain, so its columns are their own branch: the closed form of
    ``background.models.hump_partials``, read off the hump alone (WP-2116).
    Until WP-2116 the numpy reference here was the whole-model FD.  Every
    column of this state is now exact, which ``NO_FD_CONFIGS`` asserts, and
    the fd, jax and torch rows are the independent opinions on the closed
    form.

    Freed **beside** the background coefficients on purpose: the peak and the
    low-order Chebyshev terms both raise the same region of the curve, so this
    is also the state where the backends have to agree about a nonlinear column
    sitting next to the exact linear ones it is nearly parallel to.
    """
    from rietx.schemas.common import Parameter
    from rietx.schemas.instrument import (
        HUMP_FWHM_MIN,
        BackgroundChebyshev,
        HumpComponent,
        Instrument,
    )
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_coordinates import make_rutile

    structure = make_rutile()
    structure.phases[0].scale.value = 8.0e-3
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 8e-3
    ins.background = BackgroundChebyshev.with_terms(3)
    ins.background.coefficients[0].value = 20.0
    # off every identity: a zero height would make the position and width
    # columns identically zero, so the state would carry no information about
    # the two nonlinear paths it exists to cover
    ins.extra_components = [HumpComponent(
        label="hump",
        position=Parameter(value=34.0, unit="deg"),
        height=Parameter(value=120.0, min=0.0, unit="counts"),
        fwhm=Parameter(value=9.0, min=HUMP_FWHM_MIN, unit="deg"))]

    grid = np.arange(15.0, 90.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "instrument.background.c0",
                  "instrument.background.c1",
                  "instrument.extra_components.0.position",
                  "instrument.extra_components.0.height",
                  "instrument.extra_components.0.fwhm"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}



def _state_extra_components_tied():
    """Two humps whose columns reach past one field (WP-2116).

    The hump's columns are a closed form read off the hump alone, gated on the
    column's whole reach.  So this row holds the three shapes the gate has to
    tell apart, each against the fd, jax and torch opinions:

    * a hump width tied to the other hump's, at 1.5 and a constant, so one
      column sums two humps' partials at two coefficients;
    * a named variable driving both positions, so the column is named by what
      it reaches rather than by a hump path;
    * one hump's height driving the zero shift and a P-spline coefficient,
      a reach outside every component, which must keep the whole-model FD
      column and still write that coefficient's penalty rows;
    * a third hump's height set by an expression of a variable, so its
      coefficient is a derived row's and moves with θ.
    """
    from rietx.schemas.instrument import (
        HUMP_FWHM_MIN,
        BackgroundPSpline,
        HumpComponent,
    )
    from tests.test_coordinates import make_rutile

    structure = make_rutile()
    structure.phases[0].scale.value = 8.0e-3
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 8e-3
    ins.background = BackgroundPSpline.for_range(15.0, 90.0, knot_step_deg=8.0)
    for k, coef in enumerate(ins.background.coefficients):
        coef.value = 20.0 + 0.5 * k
    ins.extra_components = [
        HumpComponent(label=f"hump{k}",
                      position=Parameter(value=pos, unit="deg"),
                      height=Parameter(value=height, min=0.0, unit="counts"),
                      fwhm=Parameter(value=fwhm, min=HUMP_FWHM_MIN, unit="deg"))
        for k, (pos, height, fwhm) in enumerate(((34.0, 120.0, 9.0),
                                                (54.0, 80.0, 14.0),
                                                (74.0, 60.0, 10.0)))]

    grid = np.arange(15.0, 90.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    h0, h1 = "instrument.extra_components.0", "instrument.extra_components.1"
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    table.add_parameter(f"{VAR_PREFIX}P", 34.0, vary=True)
    table.set_tie(f"{h0}.position", AffineTie.identity(f"{VAR_PREFIX}P"))
    table.set_tie(f"{h1}.position",
                  AffineTie(terms=((f"{VAR_PREFIX}P", 1.0),), const=20.0))
    table.set_tie(f"{h1}.fwhm",
                  AffineTie(terms=((f"{h0}.fwhm", 1.5),), const=0.5))
    table.set_tie("instrument.zero_shift",
                  AffineTie(terms=((f"{h1}.height", 1e-4),), const=-0.008))
    table.set_tie("instrument.background.c2",
                  AffineTie(terms=((f"{h1}.height", 0.05),), const=17.0))
    table.refresh_ties()
    table.add_parameter(f"{VAR_PREFIX}W", 60.0 ** 0.5, vary=True, lo=0.0)
    table.add_expression("instrument.extra_components.2.height", "W^2",
                         variables={"W": f"{VAR_PREFIX}W"})
    for path in ("phases.0.scale", "instrument.background.c0",
                 f"{h0}.height", f"{h0}.fwhm", f"{h1}.height"):
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}



def _state_extra_peak():
    """A declared sharp peak, the component seam's tick-landing member (1103).

    A separate row from ``extra_components`` rather than a peak added to it,
    because the two members reach the residual by different routes and a shared
    state would let one cover for the other: a hump goes through
    ``CompiledModel.background``, which every backend already differentiates as
    part of the background block, while a peak goes through
    ``extra_peak_curve`` — a *windowed* term, scattered with ``window_add``, and
    the only place in the package where ``xp.arcsin`` sits on the derivative
    path (the emission-line Bragg image).

    Two lines, so the Kα2 image and its Lorentz-polarisation gain are both in
    the columns; ``eta`` freed as well as the other three, since the mixing is
    bounded on both sides and no other row in this matrix has such a parameter.

    Off every identity, for the reason the hump row states: a zero area would
    make the centre, width and mixing columns identically zero and the state
    would carry no information about the paths it exists to cover.
    """
    from rietx.schemas.common import Parameter
    from rietx.schemas.instrument import (
        EXTRA_PEAK_FWHM_MIN,
        BackgroundChebyshev,
        Instrument,
        PeakComponent,
    )
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_coordinates import make_rutile

    structure = make_rutile()
    structure.phases[0].scale.value = 8.0e-3
    ins = Instrument.bragg_brentano(radiation="CuKa")
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 8e-3
    ins.background = BackgroundChebyshev.with_terms(3)
    ins.background.coefficients[0].value = 20.0
    ins.extra_components = [PeakComponent(
        label="holder",
        center=Parameter(value=41.0, min=40.5, max=41.5, unit="deg"),
        area=Parameter(value=260.0, min=0.0, unit="counts*deg"),
        fwhm=Parameter(value=0.22, min=EXTRA_PEAK_FWHM_MIN, max=0.5, unit="deg"),
        eta=Parameter(value=0.45, min=0.0, max=1.0))]

    grid = np.arange(15.0, 90.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "instrument.background.c0",
                  "instrument.extra_components.0.center",
                  "instrument.extra_components.0.area",
                  "instrument.extra_components.0.fwhm",
                  "instrument.extra_components.0.eta"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_magnetic():
    """WP-1327: a moment DOF and the structural columns of a magnetic phase.

    The first config here whose model is magnetic, and it exists because
    two derivative paths are new: the moment modulus (the analytic
    ``_moment_column`` since WP-1327's last task; the peak chain before), and a
    coordinate DOF on a phase carrying a moment, which
    ``CompiledModel.structural_grad_supported`` drops from the analytic
    structural branch because ``d_f2_d_xyz`` carries no magnetic term — a
    column built from that kernel would come back short rather than wrong,
    exactly the failure the matrix is for.

    The autodiff rows **decline** on it rather than agreeing, and they say so
    by name: the traced twin refuses any model carrying a moment (the
    Cholesky behind the Cartesian moment frame is not in the ``xp`` protocol),
    so the comparison this config actually makes is the analytic assembly
    against central differences.  ``test_the_magnetic_config_declines_the_traced_
    backends_by_name`` asserts the decline, so the skip below cannot go silent.
    The moment column is also held to an exact oracle, which central
    differences are not, in ``test_moment_jacobian.py``.
    """
    import rietx as rx
    from rietx.schemas.instrument import BackgroundChebyshev
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_magnetic import _mnf2

    structure = rx.Structure(phases=[_mnf2(biso=0.4)])
    structure.phases[0].scale.value = 0.05
    ins = rx.Instrument.constant_wavelength_neutron(2.4)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.profile.x.value = 0.04
    ins.background = BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0

    grid = np.arange(8.0, 140.0, 0.05)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    # off the expansion point, so no column is dead by construction
    pattern = PatternData(two_theta=sim.tt.tolist(),
                          intensity=(np.asarray(y) * 1.03 + 2.0).tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "phases.0.lor_size",
                  "phases.0.atoms.Mn.moment.dof0",
                  "phases.0.atoms.F.dof.*", "phases.0.atoms.F.biso",
                  "instrument.background.c0", "instrument.zero_shift"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_magnetic_width():
    """WP-1343: the two magnetic broadening paths, on a phase with a moment.

    The second magnetic config beside WP-1327's, and it exists because the
    two new width terms are derivative paths no other row covers: they
    move w₁ on the magnetic component's own frozen family and nothing at all
    on the nuclear one, so a column built from the nuclear planes alone would
    come back short rather than wrong — exactly the failure the matrix is for.

    The autodiff rows **decline** on it rather than agreeing, and they say so
    by name, as on ``magnetic``: the traced twin refuses any model carrying a
    moment, so the comparison this config actually makes is the analytic
    assembly against central differences.
    ``test_the_magnetic_config_declines_the_traced_backends_by_name`` asserts
    the decline for both configs, so the skip cannot go silent.
    """
    import rietx as rx
    from rietx.schemas.instrument import BackgroundChebyshev
    from rietx.schemas.pattern import PatternData
    from tests.test_backend_shim import _free
    from tests.test_magnetic_width import _mnf2

    structure = rx.Structure(phases=[_mnf2(size=0.20, strain=0.08)])
    structure.phases[0].scale.value = 0.05
    ins = rx.Instrument.constant_wavelength_neutron(2.4)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.profile.x.value = 0.04
    # FCJ on, off the S/L == H/L kink: the neutron default is 0/0, which built
    # no FCJ row on either family and left the ``planes_mag`` half of the axial
    # column loop and the ``fcj_n_mag`` sizing without a row (review round 2)
    ins.geometry.axial_sl.value = 0.03
    ins.geometry.axial_hl.value = 0.02
    ins.background = BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0

    grid = np.arange(8.0, 140.0, 0.05)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    # off the expansion point, so no column is dead by construction
    pattern = PatternData(two_theta=sim.tt.tolist(),
                          intensity=(np.asarray(y) * 1.03 + 2.0).tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.magnetic_lor_size", "phases.0.magnetic_lor_strain",
                  "phases.0.scale", "phases.0.lor_size",
                  "phases.0.atoms.Mn.moment.dof0",
                  "instrument.background.c0", "instrument.zero_shift",
                  "instrument.geometry.axial_sl", "instrument.geometry.axial_hl"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_magnetic_angles_tied():
    """WP-1327's analytic moment branch on the shapes ``magnetic`` lacks.

    ``magnetic`` frees one modulus on a one-dimensional subspace.  The branch
    claims any column whose reach is moment **moduli** of one phase, so an
    affine tie between two sites' moduli, and a named variable driving one of
    them, are new ways to widen C onto it, which is what obliges a row here
    (root CLAUDE.md § Backends).  The angles
    beside it are a site's own azimuth, which the branch claims, and a named
    variable driving the other site's, a column the dispatch declines by its
    name (``vars.PHI`` is no moment path) and builds on the peak chain, so
    this row also holds that the decline leaves it right.
    ``test_moment_jacobian`` holds every column of the
    same state to an exact oracle; here the ``fd`` opinion meets the
    assembled Jacobian, and the traced rows decline by name as on
    ``magnetic``.
    """
    from tests.test_moment_jacobian import M0, M1, PLANE, _build, _ortho

    return (*_build(_ortho([(2.0, 1.0, 0.0), (-1.0, 1.5, 0.0)], PLANE),
                    # the zero shift is the row's peak-chain column, which
                    # ``test_every_fd_column_meets_a_converged_oracle`` needs
                    [f"{M0}.dof0", f"{M0}.dof1", "phases.0.scale",
                     "instrument.background.c0", "instrument.zero_shift"],
                    ties=[(f"{M1}.dof0",
                           AffineTie(terms=((f"{M0}.dof0", -0.8),
                                            (f"{VAR_PREFIX}MU", 0.5)),
                                     const=0.3)),
                          (f"{M1}.dof1", AffineTie.identity(f"{VAR_PREFIX}PHI"))],
                    variables=[("PHI", 0.7), ("MU", 0.4)]), {})


def _state_magnetic_angles_analytic():
    """WP-1327's analytic moment branch with the angle columns claimed.

    The reference claims every moment column here, angles included, and no
    angle starts on the symmetry floor (issue #1404), so the angle columns
    every row meets are the analytic ones, including an angle column reaching
    two sites, which ``magnetic_angles_tied`` lacks.  The shapes: site 0 free in
    all three DOFs (modulus, polar, azimuth, n = 3); site 1's polar angle
    following site 0's by an affine tie (−1, + 0.4), so one angle column
    reaches two sites; the scale, a background term and the zero shift beside
    them, the last the row's peak-chain column.  The traced rows decline by
    name, as on every magnetic config.  ``test_moment_jacobian`` pins the
    dispatched angle column to the exact oracle, which this row's central
    differences are not.
    """
    from tests.test_moment_jacobian import ANY, M0, M1, _build, _ortho

    return (*_build(_ortho([(2.0, 1.0, 0.7), (-1.0, 1.5, 0.4)], ANY),
                    [f"{M0}.dof0", f"{M0}.dof1", f"{M0}.dof2",
                     "phases.0.scale", "instrument.background.c0",
                     "instrument.zero_shift"],
                    ties=[(f"{M1}.dof1",
                           AffineTie(terms=((f"{M0}.dof1", -1.0),),
                                     const=0.4))]), {})


def _state_satellites():
    """WP-1326: coordinate and ADP columns of a phase carrying a propagation vector.

    The new derivative path is the **masked** ``df2`` branch in
    ``CompiledModel``'s analytic structural columns: a satellite row has no
    nuclear structure factor, so its derivative is multiplied by the same
    ``_nuclear_mask`` the forward model applies.  No other config has a mask
    and no moment, and a moment would route the coordinate columns away from
    that branch (``structural_grad_supported``), so this is the only row that
    reaches it — a column that forgot the mask would carry intensity
    derivatives on rows the residual draws at exactly zero.

    One general-position atom (three coordinate DOFs, a free Biso) and one
    anisotropic atom on a special position (its Uᵢⱼ DOFs), under k = (0, 0, ½)
    on ``P m m m``, which puts a satellite between every pair of nuclear
    lines along c*.
    """
    import rietx as rx
    from rietx.schemas.instrument import BackgroundChebyshev
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import AnisoU
    from tests.test_backend_shim import _free

    P = rx.Parameter
    cell = rx.Cell(a=P(value=4.0), b=P(value=5.0), c=P(value=6.0),
                   alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0))
    structure = rx.Structure(phases=[rx.Phase(
        name="sat", space_group="P m m m", cell=cell,
        atoms=[rx.Atom(label="Fe", species="Fe", x=P(value=0.13),
                       y=P(value=0.27), z=P(value=0.31), biso=P(value=0.5)),
               rx.Atom(label="O", species="O", x=P(value=0.5),
                       y=P(value=0.5), z=P(value=0.5), biso=P(value=0.6),
                       aniso=AnisoU.isotropic(0.008, cell))],
        scale=P(value=0.05), propagation_vector=(0, 0, "1/2"))])
    ins = rx.Instrument.constant_wavelength_neutron(2.4)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.profile.x.value = 0.04
    ins.background = BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0

    grid = np.arange(8.0, 140.0, 0.05)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    assert sim.phases[0].reflections.is_satellite.any()
    sim_table = ParameterTable(structure, ins)
    y = sim.evaluate(sim_table.decode(sim_table.x0()))
    # off the expansion point, so no column is dead by construction
    pattern = PatternData(two_theta=sim.tt.tolist(),
                          intensity=(np.asarray(y) * 1.03 + 2.0).tolist())

    table = ParameterTable(structure, ins)
    _free(table, ["phases.0.scale", "phases.0.atoms.Fe.dof.*",
                  "phases.0.atoms.Fe.biso", "phases.0.atoms.O.adp.*",
                  "instrument.background.c0", "instrument.zero_shift"])
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.structural_grad_supported(0)
    return model, table, {}


def _state_bodies():
    """A rigid body (WP-1805): its atoms are a derived block's rows (WP-1804).

    The new derivative path: a body DOF's column reaches every body atom
    through a nonlinear map applied after the affine matmul, so numpy takes
    ``_peak_chain_column`` (which decodes through the block) and the traced
    backends differentiate the block's ``evaluate_traced``.  WP-1803's C₆Br in
    its triclinic cell, the rotation off zero and the cell free, so the frame's
    cell partials and the rotation's left Jacobian are both away from their
    trivial points; a bond restraint from a body atom to a free Li puts a
    restraint row across the block (the analytic block's local Jacobian).
    Two torsions (WP-1808), the second's axis riding on the first's moved
    atom, so the chained tangent is checked; unphysical in a ring, which no
    derivative minds.  Anchors and twists both off zero, like the rotation.
    """
    from rietx.crystallography.bodies import add_body
    from rietx.schemas.common import Parameter
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import (
        Atom,
        BodyTorsion,
        BondRestraint,
        Cell,
        Phase,
        Structure,
    )
    from tests.test_rigid_body import c6br

    P = Parameter
    cell = Cell(a=P(value=7.21), b=P(value=8.13), c=P(value=9.47),
                alpha=P(value=84.3), beta=P(value=97.6), gamma=P(value=104.2))
    phase = Phase(name="body", space_group="P-1", cell=cell, atoms=[
        Atom(label="Li", species="Li", x=P(value=0.71), y=P(value=0.12),
             z=P(value=0.63))], scale=P(value=1e-2, min=0.0))
    phase = add_body(phase, "c6br", [f"C{i}" for i in range(6)] + ["Br"],
                     ["C"] * 6 + ["Br"], c6br(), (0.31, 0.42, 0.27),
                     orientation=(0.9, 0.1, 0.2, 0.3), biso=2.0,
                     torsions=[BodyTorsion(name="t0", axis=("C0", "C1"),
                                           moves=["C5", "Br"], angle=12.0),
                               BodyTorsion(name="t1", axis=("C0", "C5"),
                                           moves=["Br"], angle=-7.0)])
    phase = phase.model_copy(update={"restraints": [
        BondRestraint(atom_i="Br", atom_j="Li", target=3.0, sigma=0.05, symmetry_j="1_555")]})
    structure = Structure(phases=[Phase.model_validate(phase.model_dump())])
    # the lab instrument, over 10-30° only: the traced backends unroll the
    # per-reflection loop, and a triclinic cell to 120° is thousands of
    # reflections — a compile, not a check
    _, ins, _ = _lab_state()
    tt = np.arange(10.0, 30.0, 0.02)
    rng = np.random.default_rng(3)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.rigid_bodies.0.origin.dof.*",
                 "phases.0.rigid_bodies.0.rotation.*", "phases.0.cell.*",
                 "phases.0.atoms.Li.dof.*", "phases.0.scale",
                 "phases.0.rigid_bodies.0.torsions.*.twist"):
        assert table.set_vary([glob], True), glob
    theta = table.x0()
    for k, v in enumerate((0.07, -0.04, 0.05)):
        theta[table.free_paths.index(f"phases.0.rigid_bodies.0.rotation.{k}")] = v
    for t, v in enumerate((9.0, -6.0)):
        theta[table.free_paths.index(f"phases.0.rigid_bodies.0.torsions.{t}.twist")] = v
    # the commit composes the rotation into R₀ and zeroes it (WP-1805), so the
    # anchor is off the identity and the increment is set off zero again by
    # value, where the left Jacobian is away from its trivial point too
    table.commit(theta)
    for k, v in enumerate((0.03, 0.02, -0.06)):
        table.entries[table._paths[f"phases.0.rigid_bodies.0.rotation.{k}"]].value = v
    for t, v in enumerate((4.0, -3.0)):
        table.entries[table._paths[f"phases.0.rigid_bodies.0.torsions.{t}.twist"]].value = v
    table.refresh_ties()
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_bodies_zmatrix():
    """A Z-matrix body (WP-1814): its internals are block inputs after the twists.

    The new derivative path: each internal's column is the closed-form
    Z-matrix tangent (``fragments.zmatrix_points``) carried through a torsion
    and the pose, and the traced backends differentiate
    ``ZMatrixMap.points_traced``.  #759's branched 8-atom fragment in WP-1803's
    triclinic cell, every r, angle and dihedral free and moved off its anchor,
    beside a torsion whose axis an internal moves, the rotation and the cell
    free too.  A 180° dihedral sits on line 5 (its angle is open, so the
    general formula holds there); no refusal is asked for here, only columns.
    """
    from rietx.crystallography.bodies import add_body
    from rietx.schemas.common import Parameter
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Atom, BodyTorsion, Cell, Phase, Structure
    from tests.test_zmatrix_body import BRANCHED, zlines

    P = Parameter
    cell = Cell(a=P(value=7.21), b=P(value=8.13), c=P(value=9.47),
                alpha=P(value=84.3), beta=P(value=97.6), gamma=P(value=104.2))
    phase = Phase(name="zbody", space_group="P-1", cell=cell, atoms=[
        Atom(label="Li", species="Li", x=P(value=0.71), y=P(value=0.12),
             z=P(value=0.63))], scale=P(value=1e-2, min=0.0))
    zm = zlines(BRANCHED, vary=True)
    phase = add_body(phase, "zb", [z.atom for z in zm], [ln[0] for ln in BRANCHED],
                     None, (0.31, 0.42, 0.27), orientation=(0.9, 0.1, 0.2, 0.3),
                     biso=2.0, zmatrix=zm,
                     torsions=[BodyTorsion(name="t0", axis=("C1", "C3"),
                                           moves=["H6", "H7"], angle=12.0)])
    structure = Structure(phases=[Phase.model_validate(phase.model_dump())])
    _, ins, _ = _lab_state()
    tt = np.arange(10.0, 30.0, 0.02)
    rng = np.random.default_rng(5)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.rigid_bodies.0.origin.dof.*",
                 "phases.0.rigid_bodies.0.rotation.*", "phases.0.cell.*",
                 "phases.0.scale", "phases.0.rigid_bodies.0.torsions.*.twist",
                 "phases.0.rigid_bodies.0.zmatrix.*"):
        assert table.set_vary([glob], True), glob
    theta = table.x0()
    for k, v in enumerate((0.07, -0.04, 0.05)):
        theta[table.free_paths.index(f"phases.0.rigid_bodies.0.rotation.{k}")] = v
    theta[table.free_paths.index("phases.0.rigid_bodies.0.torsions.0.twist")] = 9.0
    off = {"r": 0.03, "angle": 2.5, "dihedral": -4.0}
    for path in table.free_paths:
        if ".zmatrix." in path:
            theta[table.free_paths.index(path)] += off[path.rsplit(".", 1)[1]]
    table.commit(theta)
    for k, v in enumerate((0.03, 0.02, -0.06)):
        table.entries[table._paths[f"phases.0.rigid_bodies.0.rotation.{k}"]].value = v
    table.entries[table._paths["phases.0.rigid_bodies.0.torsions.0.twist"]].value = 4.0
    table.refresh_ties()
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_bodies_site():
    """A rigid body on a special position (WP-1807): k = 1 rotation DOF.

    Hill's SO₄ on the PbSO₄ Pnma mirror with its origin on S, so E is the one
    axial direction the mirror allows (b) and the block's rotation column is
    E's single column rather than the identity's three — the derivative path
    WP-1807 adds.  The rotation off zero after a commit, the cell and the
    origin's two site DOFs free, Pb's site DOFs beside them.
    """
    from rietx.crystallography.bodies import body_from_atoms
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Phase, Structure
    from tests.test_rigid_body import _sulfate_on_the_pnma_mirror

    phase = _sulfate_on_the_pnma_mirror().phases[0]
    body = body_from_atoms(phase, ["S", "O1", "O2", "O3"], "SO4", origin="S",
                           rotation_vary=True, origin_vary=True)
    structure = Structure(phases=[Phase.model_validate(
        {**phase.model_dump(), "rigid_bodies": [body.model_dump()]})])
    for p in ("a", "b", "c"):
        getattr(structure.phases[0].cell, p).vary = True
    _, ins, _ = _lab_state()
    tt = np.arange(10.0, 40.0, 0.02)
    rng = np.random.default_rng(1807)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.rigid_bodies.0.origin.dof.*",
                 "phases.0.rigid_bodies.0.rotation.*", "phases.0.cell.*",
                 "phases.0.atoms.Pb.dof.*", "phases.0.scale"):
        assert table.set_vary([glob], True), glob
    assert [p for p in table.free_paths if ".rotation." in p] == [
        "phases.0.rigid_bodies.0.rotation.0"]
    theta = table.x0()
    theta[table.free_paths.index("phases.0.rigid_bodies.0.rotation.0")] = 0.07
    table.commit(theta)
    table.entries[table._paths["phases.0.rigid_bodies.0.rotation.0"]].value = -0.04
    table.refresh_ties()
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table, {}


def _state_parent_cell():
    """A child's cell derived from its parent's and a Γ strain (WP-1419).

    The new derivative path: the parent's edges and the strain reach the
    child's six cell rows through ``ParentCellBlock``, a derived block, so
    numpy takes ``_peak_chain_column`` through ``decode`` and the traced
    backends differentiate ``evaluate_traced``.  The Cm child of the shipped
    Pnma LaMnO₃ in 2a, a+b, c, whose one shear moves α′ and β′; the strain sits
    off zero, where the pattern's dependence on it is not stationary.
    """
    import rietx as rx
    from rietx.schemas.structure import Structure
    from tests.test_parent_cell import _child

    phase = _child((0.5, 0.5, 0), "S1", "(rank 2)#3").phase.model_copy(deep=True)
    _, ins, _ = _lab_state()
    ref = rx.Refinement(Structure(phases=[phase]), ins.model_copy(deep=True))
    ref.set_values({"phases.0.parent_cell.strain.0": 0.003})
    structure = ref.structure
    tt = np.arange(10.0, 30.0, 0.02)
    rng = np.random.default_rng(1419)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.parent_cell.cell.*", "phases.0.parent_cell.strain.*",
                 "phases.0.scale"):
        assert table.set_vary([glob], True), glob
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table, {}


def _state_bodies_site_fixed():
    """A rigid body on a site that fixes every direction (WP-1807): k = 0.

    HKUST-1's BTC linker (COD 4002052) with its origin on the .3m site of
    Fm-3m: the 3-fold and its mirrors leave no turn, so the block has no
    rotation input and the traced ``evaluate_traced`` takes its no-rotation
    branch (``bodies_site`` covers k = 1).  The origin's one site DOF along
    [1, −1, 1], the cell and Cu's site DOF free; 10-22° keeps the 26 Å cell
    to 33 reflections, so the traced compile stays a check.
    """
    from rietx.crystallography.bodies import body_from_atoms
    from rietx.crystallography.cif import structure_from_cif
    from rietx.schemas.pattern import PatternData
    from rietx.schemas.structure import Phase, Structure
    from tests.test_rigid_body_special import DATA, _fixed

    phase = _fixed(structure_from_cif(str(DATA / "cod_4002052.cif")).phases[0])
    body = body_from_atoms(phase, ["C1", "C2", "C3", "O1", "H3"], "BTC",
                           origin=(0.156915, 0.343085, 0.156915), origin_vary=True)
    structure = Structure(phases=[Phase.model_validate(
        {**phase.model_dump(), "rigid_bodies": [body.model_dump()]})])
    structure.phases[0].cell.a.vary = True
    _, ins, _ = _lab_state()
    tt = np.arange(10.0, 22.0, 0.02)
    rng = np.random.default_rng(1807)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.rigid_bodies.0.origin.dof.*", "phases.0.cell.*",
                 "phases.0.atoms.Cu1.dof.*", "phases.0.scale"):
        assert table.set_vary([glob], True), glob
    assert not [e.path for e in table.entries if ".rotation." in e.path]
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table, {}


def _state_texture():
    """Spherical-harmonics texture with the cell free beside it (WP-1960).

    ``P -3`` because a mirror-free class carries the (cos nβ ± sin nβ)/√2
    terms, ``c4_neg3`` among them, beside the n = 0 ones.  The coefficients
    sit off zero, so the cell columns chain through a texture multiplier
    that is not 1, and Bragg-Brentano makes every weight P_l(1).
    """
    from rietx.schemas.structure import (
        Atom,
        Cell,
        Phase,
        SphericalHarmonicTexture,
        Structure,
    )

    p = Parameter
    cell = Cell(a=p(value=3.147), b=p(value=3.147), c=p(value=4.769),
                alpha=p(value=90.0), beta=p(value=90.0), gamma=p(value=120.0))
    coefficients = {"c2_0": 0.6, "c4_neg3": 0.12, "c4_0": 0.25, "c4_3": -0.1}
    structure = Structure(phases=[Phase(
        name="textured", space_group="P -3", cell=cell, scale=p(value=1e-3),
        atoms=[Atom(label="Mg", species="Mg", x=p(value=0.0), y=p(value=0.0),
                    z=p(value=0.0), biso=p(value=0.5)),
               Atom(label="O", species="O", x=p(value=1 / 3), y=p(value=2 / 3),
                    z=p(value=0.22), biso=p(value=0.8))],
        texture=SphericalHarmonicTexture(order=4, coefficients={
            k: p(value=v) for k, v in coefficients.items()}))])
    ins = Instrument.bragg_brentano()
    ins.source.dispersion = None
    tt = np.arange(15.0, 95.0, 0.02)
    rng = np.random.default_rng(1960)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.cell.a", "phases.0.cell.c",
                 "phases.0.atoms.O.dof.0", "phases.0.texture.*"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_stephens_over_lor_strain():
    """``toy_stephens`` with the block declared over ``lor_strain = 0.3``
    (WP-1467).  The block replaces the path it locks, so every backend must
    read zero for it through ``CompiledModel.lor_strain_term``; a traced width
    that read the stored value would put a 0.3·tanθ floor under every peak
    and fail each width-reaching column here."""
    from rietx.crystallography.stephens import stephens_basis
    from rietx.schemas.instrument import BackgroundChebyshev
    from rietx.schemas.structure import StephensStrain
    from tests.test_backend_shim import _free, _toy_base

    structure, instrument, pattern = _toy_base()
    phase = structure.phases[0]
    basis = stephens_basis(phase.space_group).astype(np.float64)
    coef, *_ = np.linalg.lstsq(
        basis.T,
        np.array(StephensStrain.isotropic(900.0, phase.cell).values()), rcond=None)
    coef[0] *= 1.7
    phase.microstrain = StephensStrain.from_values(basis.T @ coef, vary=True)
    phase.lor_strain = Parameter(value=0.3, min=0.0)
    instrument.background = BackgroundChebyshev.with_terms(4)
    table = ParameterTable(structure, instrument)
    _free(table, [
        "phases.0.cell.a", "phases.0.cell.c", "phases.0.scale",
        "phases.0.microstrain.dof.*", "phases.0.lor_size",
        "instrument.profile.y", "instrument.zero_shift",
        "instrument.background.*",
    ])
    model = compile_model(structure, instrument, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_extinction_strong():
    """Sabine extinction strong enough that reflections sit either side of
    x = 1 (WP-2044).

    ``toy_rich`` carries extinction at 3e-4, where every x is far below 1 and
    the Laue factor never leaves its first few series terms.  Here x reaches
    1.8, three reflections lie above 1 and the nearest below sits at 0.86, so
    the extinction column, and the G = E + x·dE/dx factor the analytic
    coordinate and ADP columns carry, are measured on the closed form's whole
    working range.  The traced backends differentiate e^(−x)·[I₀ + I₁] through
    their own ``i0e``/``i1e`` rules, an opinion independent of the numpy
    column.  Before WP-2044 no row could cross x = 1, where GSAS-II's two
    branches stepped and a central difference straddling the step was
    meaningless.
    """
    from rietx.crystallography.lattice import cell_volume, d_spacings
    from rietx.crystallography.structure_factor import structure_factors_squared
    from rietx.model.extinction import sabine_extinction_and_dx
    from tests.test_aniso_adp import make_aniso_rutile

    structure = make_aniso_rutile()
    structure.phases[0].scale.value = 1e-3
    structure.phases[0].extinction = 30.0
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None    # declined, not inherited
    ins.profile.w.value = 1e-2
    grid = np.arange(20.0, 90.0, 0.02)
    empty = PatternData(two_theta=grid.tolist(),
                        intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    values = sim_table.decode(sim_table.x0())
    y = sim.evaluate(values) + 20.0
    pattern = PatternData(two_theta=sim.tt.tolist(), intensity=y.tolist())

    # the state is only worth its row while reflections straddle x = 1
    cp = sim.phases[0]
    cell = tuple(values[f"phases.0.cell.{k}"]
                 for k in ("a", "b", "c", "alpha", "beta", "gamma"))
    d = d_spacings(cp.reflections.hkl, *cell)
    f2 = structure_factors_squared(cp.reflections.hkl, d, cp.sites,
                                   *sim._site_values(0, values, cell))
    lam = sim.line_wavelengths[0]
    _, _, x = sabine_extinction_and_dx(f2, lam, cell_volume(*cell),
                                       cp.reflections.two_theta(cell, lam),
                                       values["phases.0.extinction"], neutron=cp.sites.b_coh is not None)
    assert (x > 1.0).sum() >= 2 and (x[x < 1.0] > 0.5).any(), np.sort(x)[-6:]

    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.extinction", "phases.0.cell.a",
                 "phases.0.cell.c", "phases.0.atoms.*.dof.*",
                 "phases.0.atoms.*.adp.*"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_site_scalars():
    """Biso and occupancy columns from the structure-factor cache (WP-2314).

    The analytic branch ``_site_df2`` sums ∂|F|²/∂B_j and
    ∂|F|²/∂occ_j through C over every Biso and occupancy row one column
    moves, so its reach is new: N's Biso following C's, N's occupancy the
    remainder of C's (coefficient −1), and a named variable driving two
    occupancies at coefficients 1 and 0.5.  Dispersion is on, so each
    gradient carries its B term, and extinction at 30 puts the chain's
    G = E + x·dE/dx factor in every column.  The phase scale and a cell
    length ride along on their own branches.  The exact oracles are
    ``tests/test_biso_occ_columns.py``'s; this row is the traced backends'
    opinion.
    """
    from tests.test_biso_occ_columns import ISO_BISO, OCC, site_scalar_state

    model, table = site_scalar_state(
        extinction=30.0, free=(*ISO_BISO, *OCC),
        extra_free=("phases.0.scale", "phases.0.cell.a"),
        window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_site_cross_atom():
    """Columns reaching across atoms, from the structure-factor cache
    (WP-2314 angle 4).

    ``_site_df2`` sums the cached ∂|F|² of every site row a column moves,
    weighted by the row's ∂p/∂θ_c, so its reach is new: three coordinate
    DOFs carried onto a second atom (the co-sited tie), a named variable
    driving one atom's coordinate DOF and ADP DOF, and a second driving one
    atom's Biso and another's occupancy.  Dispersion is on and extinction at
    30, so every column carries the B term and the chain's G factor.  The
    exact oracle is ``tests/test_cross_atom_columns.py``'s chain rule; this
    row is the traced backends' opinion.
    """
    from tests.test_cross_atom_columns import cross_atom_state

    model, table = cross_atom_state(extinction=30.0,
                                    window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_line_dispersion():
    """A Kβ line with an |F|² of its own beside the Kα doublet's (WP-2416).

    The new derivative path: every intensity column takes the |F|² and the
    ∂|F|² of its own emission line, so a column that reads line 0's on every
    line is wrong on Kβ alone.  Zincite is polar, so the f″ half of ⟨|F|²⟩ is
    live, and Zn's f′ moves by 6 % of Z between the lines.  Extinction and a
    March factor are on, since both chain through the line's own |F|².
    """
    from rietx.crystallography.dispersion import dispersion
    from rietx.schemas.structure import PreferredOrientation, Structure
    from tests.test_line_dispersion import KA1, KB, P, instrument, zincite

    assert dispersion("Zn", KB) != dispersion("Zn", KA1)
    phase = zincite(preferred_orientation=PreferredOrientation(
        axis=(0, 0, 1), r=P(value=0.8)))
    phase.extinction = P(value=2.0, min=0.0)
    structure, ins = Structure(phases=[phase]), instrument()
    tt = np.arange(28.0, 60.0, 0.03)
    rng = np.random.default_rng(2416)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.scale", "phases.0.cell.a", "phases.0.cell.c",
                 "phases.0.atoms.*.biso", "phases.0.atoms.O.occ",
                 "phases.0.atoms.*.dof.*", "phases.0.extinction",
                 "phases.0.preferred_orientation.r", "phases.0.lor_size",
                 "instrument.source.lines.2.weight"):
        assert table.set_vary([glob], True), glob
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.phases[0].line_sites is not None
    return model, table, {}


def _state_distortion_modes():
    """WP-1419: a child refined on its mode amplitudes, the coordinates derived.

    NaTaO₃'s P4/mbm child of the cubic perovskite (one M-point mode on O2),
    stated by ``displacive_statement`` and set off its seed to 0.2 Å: an
    amplitude column reaches O2's x and y through C, and numpy takes
    ``_site_df2`` for it (WP-2314 angle 4; the peak chain before).  The
    traced backends differentiate the same affine rows.
    The statement's cell is derived (C3b), so the parent's edge and the held
    tetragonal strain free beside it through the ``ParentCellBlock``, with the
    scale and Biso.  The glob names the parent's cell: ``phases.0.cell.*``
    reaches only the child's six, which the block writes.
    """
    from rietx.crystallography.representation.distortion import displacive_statement
    from rietx.schemas.structure import Atom, Cell, Phase, Structure

    P = Parameter

    def atom(label, sp, x, y, z):
        return Atom(label=label, species=sp, x=P(value=x), y=P(value=y), z=P(value=z))

    a, c = 5.5503, 3.9335
    parent = Phase(name="cubic", space_group="P m -3 m", cell=Cell.cubic(a / 2 ** 0.5),
                   atoms=[atom("Ta", "Ta", 0, 0, 0), atom("Na", "Na", 0.5, 0.5, 0.5),
                          atom("O", "O", 0.5, 0, 0)])
    child = Phase(name="NaTaO3", space_group="P 4/m b m",
                  cell=Cell(a=P(value=a), b=P(value=a), c=P(value=c), alpha=P(value=90.0),
                            beta=P(value=90.0), gamma=P(value=90.0)),
                  atoms=[atom("Ta", "Ta", 0, 0, 0), atom("Na", "Na", 0, 0.5, 0.5),
                         atom("O1", "O", 0, 0, 0.5), atom("O2", "O", 0.25, 0.75, 0)],
                  scale=P(value=1e-2, min=0.0))
    phase = displacive_statement(parent, child, ([[1, 1, 0], [-1, 1, 0], [0, 0, 1]],
                                                 [0, 0, 0])).phase
    structure = Structure(phases=[phase])
    _, ins, _ = _lab_state()
    tt = np.arange(15.0, 60.0, 0.02)
    rng = np.random.default_rng(5)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for glob in ("phases.0.distortion_modes.modes.*.amplitude",
                 "phases.0.parent_cell.cell.*", "phases.0.parent_cell.strain.*",
                 "phases.0.scale", "phases.0.atoms.*.biso"):
        assert table.set_vary([glob], True), glob
    amp = table.free_paths.index("phases.0.distortion_modes.modes.0.amplitude")
    theta = table.x0()
    theta[amp] = 0.2
    table.commit(theta)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths))
    return model, table, {}


def _state_peak_equations():
    """A peak equation of every target, with the cell and a coordinate free
    beside them (WP-2107).

    Each phase coefficient takes the exact branch
    (``least_squares._peak_equation_column``), the instrument's the scalar
    chain.  The coordinate sits under the intensity factor, so the two
    hand-folded intensity builders must apply it; the cell moves every
    equation's ``d``, θ and harmonic.  ``P -3`` lets ``harmonic(2, 0)`` and an
    ``l``-conditioned branch through the orbit check.
    """
    from rietx.schemas.peak_equation import PeakEquation
    from rietx.schemas.structure import Atom, Cell, Phase, Structure

    p = Parameter

    def eq(target, expression, **coefficients):
        return PeakEquation(target=target, expression=expression,
                            coefficients={k: p(value=v)
                                          for k, v in coefficients.items()})

    cell = Cell(a=p(value=3.147), b=p(value=3.147), c=p(value=4.769),
                alpha=p(value=90.0), beta=p(value=90.0), gamma=p(value=120.0))
    structure = Structure(phases=[Phase(
        name="equations", space_group="P -3", cell=cell, scale=p(value=1e-3),
        atoms=[Atom(label="Mg", species="Mg", x=p(value=0.0), y=p(value=0.0),
                    z=p(value=0.0), biso=p(value=0.5)),
               Atom(label="O", species="O", x=p(value=1 / 3), y=p(value=2 / 3),
                    z=p(value=0.22), biso=p(value=0.8))],
        peak_equations=[
            eq("shift", "s0*cos(theta) + s1*harmonic(2, 0)", s0=0.02, s1=0.01),
            eq("lor_fwhm", "if(l == 0, la, lb)*tan(theta)", la=0.05, lb=0.03),
            eq("gauss_fwhm", "g*d", g=0.02),
            eq("gauss_fwhm_squared", "q/cos(theta)^2", q=4e-4),
            eq("intensity_factor", "exp(-f*(1/(2*d))^2)*(1 + e*orbit_mean(l^2)/10)",
               f=0.3, e=0.2),
        ])])
    ins = Instrument.bragg_brentano()
    ins.source.dispersion = None
    ins.peak_equations = [eq("shift", "z1*(two_theta - 50)/100", z1=0.01)]
    tt = np.arange(15.0, 95.0, 0.02)
    rng = np.random.default_rng(2107)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.cell.a", "phases.0.cell.c",
                 "phases.0.atoms.O.dof.0", "phases.0.peak_equations.*",
                 "instrument.peak_equations.*"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_peak_equations_wavelength():
    """A phase's size and shift terms reading ``wavelength``, with λ free
    beside their coefficients (WP-2152).

    The λ column takes the scalar chain, which finite-differences the peak
    scalars through ``decode``.  The equations read λ off the Bragg angle
    (``ReflectionFrame.bindings``), so the column carries their share of the
    width and position, and this row holds it to the whole-model difference
    and to autodiff.  That the equation reads the moved λ at all is
    ``test_peak_equations``' free-λ twin, since every method here would agree
    on a residual that froze it.  The cell is held, since a free λ beside a
    free cell is refused.
    """
    from rietx.schemas.peak_equation import PeakEquation

    p = Parameter
    structure = make_lab6()
    structure.phases[0].peak_equations = [
        PeakEquation(target="lor_fwhm", expression="y*wavelength/cos(theta)",
                     coefficients={"y": p(value=0.03)}),
        PeakEquation(target="shift", expression="z*wavelength*tan(theta)",
                     coefficients={"z": p(value=0.01)}),
    ]
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = None
    tt = np.arange(15.0, 95.0, 0.02)
    rng = np.random.default_rng(2152)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "instrument.source.lines.0.wavelength",
                 "phases.0.peak_equations.*"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_peak_equation_tables():
    """Tables in peak equations (WP-2155): the instrument's shift in the
    one-pass form, which reads its table at the displaced angle, and a phase
    width reading a second table in d.

    The instrument's coefficient takes the exact branch
    (``least_squares._instrument_equation_column``), since no phase equation
    reads ``two_theta``; the phase's takes ``_peak_equation_column``.  Both
    carry the segment slope.  The tables are synthetic: a smooth factor on
    190 nodes at 0.5°, and a width factor on 40 nodes in d.
    """
    from rietx.schemas.peak_equation import PeakEquation, Table1D

    p = Parameter
    nodes = np.arange(10.0, 105.0, 0.5)
    structure = make_lab6()
    phase = structure.phases[0]
    d_nodes = np.linspace(0.5, 4.5, 40)
    phase.tables = {"W": Table1D(nodes=d_nodes.tolist(),
                                 values=(1.0 + 0.2 * d_nodes ** 0.5).tolist())}
    phase.peak_equations = [PeakEquation(target="lor_fwhm", expression="w*W(d)",
                                         coefficients={"w": p(value=0.02)})]
    ins = Instrument.bragg_brentano()
    ins.source.dispersion = None
    ins.tables = {"G": Table1D(
        nodes=nodes.tolist(),
        values=(1.0 + 0.3 * np.cos(np.radians(nodes)) ** 2).tolist())}
    ins.peak_equations = [PeakEquation(
        target="shift",
        expression="c*z*sin(2*theta)*G(two_theta + c*z*sin(2*theta)*G(two_theta))",
        coefficients={"c": p(value=0.054), "z": p(value=2.0)})]
    tt = np.arange(15.0, 95.0, 0.02)
    rng = np.random.default_rng(2155)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.cell.a", "phases.0.peak_equations.0.w",
                 "instrument.peak_equations.0.z"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table, {}


def _state_pawley_merged():
    """WP-2315: a Pawley block with lattice-merged columns, whose traced
    residual spreads a column over its members through a frozen dense map,
    where numpy gathers.  Cubic LaB6 to 110° (Cu): (2 2 1)/(3 0 0) and two
    more pairs are one column each."""
    from tests.test_pawley import _overlapped_lab6

    structure, instrument = _overlapped_lab6()
    instrument.source.dispersion = None
    grid = np.arange(15.0, 110.0, 0.03)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "instrument.profile.w",
                 "instrument.background.c0"):
        table.set_vary([path], True)
    model = compile_model(structure, instrument, pattern, mode="pawley",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.pawley.merged, "the state must carry a merged column"
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    model.build_pawley_restraint()
    return model, table, {}


def _state_pawley_penalty():
    """WP-2368: Wright's intensity penalty, a diagonal of rows below the
    restraint matrix.  ``pawley_merged``'s state ending at 107.2°, where one
    reflection lies just past the data and carries the off-data ridge, so the
    two kinds of row stack, and a merged column's weight √q_c is in the rows.
    A traced backend reaches the diagonal through a frozen dense map, where
    numpy gathers."""
    from tests.test_pawley import _overlapped_lab6

    structure, instrument = _overlapped_lab6()
    instrument.source.dispersion = None
    grid = np.arange(15.0, 107.2, 0.03)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "instrument.profile.w",
                 "instrument.background.c0"):
        table.set_vary([path], True)
    model = compile_model(structure, instrument, pattern, mode="pawley",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    model.build_pawley_restraint(intensity_penalty=4.0e3)
    pb = model.pawley
    assert pb.penalty_cols is not None and pb.restraint is not None
    assert len(set(pb.penalty_scale.round(15))) > 1, "a merged column must weigh apart"
    return model, table, {}


def _state_pawley_bank():
    """A Pawley block on a time-of-flight bank (#1982): the intensity columns
    carry the incident spectrum and the channel width, on type-3 peaks.

    The free set is the background and the block, the columns numpy writes in
    closed form; a bank's other columns are finite differences there.  Cut to
    d > 3.2 Å, since a traced backend compiles each reflection's window."""
    from rietx.model.forward_tof import compile_tof_model
    from tests.test_tof_pawley import GRID, bank, pattern, perovskite

    structure, instrument = perovskite(), bank()
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    table.set_vary(["instrument.background.c*"], True)
    model = compile_tof_model(structure, instrument, pattern(50.0 + 0.0 * GRID),
                              mode="pawley", tof_limits=(38000.0, 52000.0),
                              moving_paths=set(table.moving_paths))
    assert model.profile_kind == "pseudovoigt"
    assert model.incident_spectrum(table.decode(table.x0())) is not None
    assert model.channel_width is not None
    model.build_pawley_restraint()
    return model, table, {}


def _state_pawley_mixed():
    """WP-2321: a Pawley phase beside a Rietveld phase.  The block owns the
    Pawley phase's columns alone (the Rietveld phase's slices are empty), the
    Rietveld phase keeps its scale, displacement and cell columns, and the
    structure-free phase's Le Bail seed partitions the data net of the
    structural phase's curve."""
    from rietx.schemas.structure import Atom, Cell, Phase
    from tests.test_pawley import _overlapped_lab6

    structure, instrument = _overlapped_lab6(w=8e-3)
    instrument.source.dispersion = None
    structure.phases[0].intensities = "pawley"
    structure.phases.append(Phase(
        name="Si", space_group="F d -3 m", cell=Cell.cubic(5.4311, vary=True),
        atoms=[Atom(label="Si", species="Si", x=Parameter(value=0.125),
                    y=Parameter(value=0.125), z=Parameter(value=0.125))],
        scale=Parameter(value=6e-4, min=0.0)))
    grid = np.arange(20.0, 90.0, 0.05)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    for path in ("phases.0.cell.a", "phases.1.cell.a", "phases.1.scale",
                 "phases.1.atoms.Si.biso", "instrument.profile.w",
                 "instrument.background.c0"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, instrument, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    assert model.pawley.phase_slices[1][0] == model.pawley.phase_slices[1][1]
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    model.build_pawley_restraint()
    return model, table, {}


def _state_pawley_modulated():
    """WP-2420: a modulation vector's free components beside the cell.

    ``qx`` is a new parameter for the derivative path: it moves a row's index
    H + m·q before the cell turns the index into d, and it moves no main
    reflection.  No other row here frees one.  The line ``(α,0,γ)`` on a
    C-centred monoclinic cell gives two components, each with a column of its
    own, and the oblique cell couples both to β.
    """
    import rietx as rx

    P = rx.Parameter
    structure = rx.Structure(phases=[rx.Phase(
        name="mod", space_group="C 1 2/m 1",
        cell=rx.Cell(a=P(value=7.0), b=P(value=5.0), c=P(value=6.0),
                     alpha=P(value=90.0), beta=P(value=105.0), gamma=P(value=90.0)),
        atoms=[rx.Atom(label="Ti", species="Ti", x=P(value=0.0), y=P(value=0.0),
                       z=P(value=0.0), biso=P(value=0.4))],
        scale=P(value=1.0),
        modulation=rx.Modulation(
            vectors=[rx.ModulationVector(
                line="(α,0,γ)", qx=P(value=0.23), qz=P(value=0.31))],
            satellite_orders=(1,)))])
    instrument = rx.Instrument.constant_wavelength_neutron(2.4, fwhm_deg=0.3)
    grid = np.arange(10.0, 80.0, 0.05)
    pattern = PatternData(two_theta=grid.tolist(),
                          intensity=(50.0 + 0.0 * grid).tolist())
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    vector = "phases.0.modulation.vectors.0."
    for path in ("phases.0.cell.a", "phases.0.cell.b", "phases.0.cell.c",
                 "phases.0.cell.beta", vector + "qx", vector + "qz",
                 "instrument.zero_shift", "instrument.profile.w"):
        assert table.set_vary([path], True), path
    model = compile_model(structure, instrument, pattern, mode="pawley",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    satellite = model.phases[0].reflections.is_satellite
    assert satellite.any() and not satellite.all()
    model.lebail_update(table.decode(table.x0()), n_cycles=3)
    model.build_pawley_restraint()
    return model, table, {}


CONFIGS = {"families": _state_families,
           "manual_background": _state_manual_background,
           "pawley_merged": _state_pawley_merged,
           "pawley_mixed": _state_pawley_mixed,
           "pawley_bank": _state_pawley_bank,
           "pawley_modulated": _state_pawley_modulated,
           "pawley_penalty": _state_pawley_penalty,
           "peak_equations": _state_peak_equations,
           "peak_equations_wavelength": _state_peak_equations_wavelength,
           "peak_equation_tables": _state_peak_equation_tables,
           "distortion_modes": _state_distortion_modes,
           "site_scalars": _state_site_scalars,
           "site_cross_atom": _state_site_cross_atom,
           "line_dispersion": _state_line_dispersion,
           "texture": _state_texture,
           "bodies": _state_bodies,
           "bodies_site": _state_bodies_site,
           "bodies_zmatrix": _state_bodies_zmatrix,
           "parent_cell": _state_parent_cell,
           "bodies_site_fixed": _state_bodies_site_fixed,
           "families_voigt": _state_families_voigt,
           "families_box": _state_families_box,
           "families_tail": _state_families_tail,
           "axial_one_zero": _state_axial_one_zero,
           "sharp_widths": _state_sharp_widths,
           "families_tied": _state_families_tied,
           "families_variable": _state_families_variable,
           "expression": _state_expression,
           "tie_expression": _state_tie_expression,
           "centroid_origin": _state_centroid_origin,
           "toy_body": _state_toy_body,
           "toy_planarity": _state_toy_planarity,
           "toy_torsion": _state_toy_torsion,
           "toy_linear": _state_toy_linear,
           "toy_formula": _state_toy_formula,
           "capillary_offsets": _state_capillary_offsets,
           "automatic_slit": _state_automatic_slit,
           "extra_components": _state_extra_components,
           "extra_components_tied": _state_extra_components_tied,
           "extra_peak": _state_extra_peak,
           "magnetic": _state_magnetic,
           "magnetic_width": _state_magnetic_width,
           "magnetic_angles_tied": _state_magnetic_angles_tied,
           "magnetic_angles_analytic": _state_magnetic_angles_analytic,
           "satellites": _state_satellites,
           "extinction_strong": _state_extinction_strong,
           "stephens_over_lor_strain": _state_stephens_over_lor_strain, **STATES}

#: the fast configs run everywhere; the two real-data ones are `slow`.
#: ``families_voigt`` (WP-0405's shape) and ``toy_restraints`` (WP-0406's extra
#: residual rows) are here because a *new derivative path* that no matrix row
#: evaluates is a path no backend agreement covers — both landed in parallel with
#: WP-0408 and were wired in when the branches were reconciled.
#: ``toy_capillary`` (WP-0501) adds no column of its own — µR is not refinable —
#: but it is the only state where the cell/coordinate/ADP/scale columns chain
#: through a θ-dependent intensity factor that is neither Lp nor extinction.
#: Each config is its own xdist group.  ``_STATE_CACHE`` and ``_JACOBIAN_CACHE``
#: are per-process, so under ``-n auto`` they rebuild once per worker: pinning a
#: config to one worker means its state and its six method Jacobians are built
#: once (jax pays a 1-4 s jit compile per state), while the nine configs still
#: spread across nine workers.  No matrix row is cut.
def _config(name: str, *marks, group: str | None = None):
    return pytest.param(name, marks=[*marks, pytest.mark.xdist_group(group or f"xb-{name}")])


CONFIG_PARAMS = [
    _config("families"),
    _config("manual_background"),
    _config("families_voigt"),
    _config("families_box"),
    _config("families_tail"),
    _config("texture"),
    _config("peak_equations"),
    _config("peak_equations_wavelength"),
    _config("peak_equation_tables"),
    _config("axial_one_zero"),
    _config("sharp_widths"),
    _config("families_tied"),
    _config("families_variable"),
    _config("expression"),
    _config("tie_expression"),
    _config("centroid_origin"),
    _config("toy_body"),
    _config("toy_planarity"),
    _config("toy_linear"),
    _config("toy_formula"),
    _config("toy_torsion"),
    _config("capillary_offsets"),
    _config("automatic_slit"),
    _config("extra_components"),
    _config("extra_components_tied"),
    _config("extra_peak"),
    _config("magnetic"),
    _config("magnetic_width"),
    _config("magnetic_angles_tied"),
    _config("magnetic_angles_analytic"),
    _config("satellites"),
    _config("bodies"),
    _config("extinction_strong"),
    _config("stephens_over_lor_strain"),
    _config("distortion_modes"),
    _config("site_scalars"),
    _config("site_cross_atom"),
    _config("line_dispersion"),
    _config("bodies_site"),
    _config("bodies_zmatrix"),
    # the state imports test_parent_cell's LaMnO₃ child, whose candidate search
    # is cached per process: sharing that module's group pays it once
    # (tests/CLAUDE.md § Shared fixtures)
    _config("parent_cell", group="parent-cell"),
    _config("bodies_site_fixed"),
    _config("toy_lebail"),
    _config("toy_pawley"),
    _config("pawley_merged"),
    _config("pawley_mixed"),
    _config("pawley_bank"),
    _config("pawley_modulated"),
    _config("pawley_penalty"),
    _config("toy_rich"),
    _config("toy_restraints"),
    _config("toy_capillary"),
    _config("srm660c", pytest.mark.slow),
    _config("nac", pytest.mark.slow),
]

_STATE_CACHE: dict[str, tuple | None] = {}


def _state(name: str):
    """The config's (model, table), built once per session and shared, so a
    test that changes the table copies it first."""
    if name not in _STATE_CACHE:
        _STATE_CACHE[name] = CONFIGS[name]()
    built = _STATE_CACHE[name]
    if built is None:
        pytest.skip(f"dataset for config {name!r} not present")
    model, table, _extras = built
    return model, table


def _theta(model, table) -> np.ndarray:
    """The full free vector: table θ, plus the Pawley intensity block."""
    theta = table.x0()
    if model.pawley is not None:
        theta = np.concatenate([theta, model.pawley_x0()])
    return theta


def _labels(model, table) -> list[str]:
    labels = list(table.free_paths)
    if model.pawley is not None:
        labels += [f"pawley.I{k}" for k in range(model.pawley.n)]
    return labels


def _kink_paths(model, table) -> frozenset[str]:
    """The axial columns, when this state sits exactly on the FCJ S/L == H/L
    kink; empty otherwise (see the module docstring)."""
    values = table.decode(table.x0())
    on_kink = (values["instrument.geometry.axial_sl"]
               == values["instrument.geometry.axial_hl"])
    return KINK_PATHS if on_kink else frozenset()


# ----------------------------------------------------------------------
# methods
# ----------------------------------------------------------------------
#: one built Jacobian callable per (config, backend): jax pays a 1-4 s jit
#: compile per state, and the fp32 row is the *same* callable under a policy
#: read per call — so it must not trigger a second compile.  Keyed by config
#: name, whose state ``_STATE_CACHE`` keeps alive for the session.  conftest's
#: note 7 drops jax's executable after each case, so jax's callable also
#: remembers its columns (:func:`_remembering`).
_JACOBIAN_CACHE: dict[tuple[str, str], object] = {}


def _remembering(make):
    """``make`` with each callable it builds answering a θ it has seen from
    memory.  It sits under ``_jacobian_for``'s host boundary, so the fp32
    policy still acts on every call."""
    def factory(model, table):
        inner, seen = make(model, table), {}

        def jacobian(theta: np.ndarray) -> np.ndarray:
            key = np.asarray(theta, dtype=np.float64).tobytes()
            if key not in seen:
                seen[key] = inner(theta)
            return seen[key].copy()    # the caller zeroes columns in place

        return jacobian

    return factory


def _for_backend(config: str, model, table, name: str):
    key = (config, name)
    if key not in _JACOBIAN_CACHE:
        with pytest.MonkeyPatch.context() as mp:
            if name == "jax":
                from rietx.backend import jax_backend
                mp.setattr(jax_backend, "make_jax_jacobian",
                           _remembering(jax_backend.make_jax_jacobian))
            _JACOBIAN_CACHE[key] = _jacobian_for(model, table, name)
    return _JACOBIAN_CACHE[key]


def _analytic_jacobian(config, model, table):
    """The reference: the mixed analytic/FD assembly on the numpy backend."""
    return _for_backend(config, model, table, "numpy")


def _central_fd_jacobian(config, model, table, scale=1.0):
    """Central differences of the (augmented) numpy residual — the reference
    independent of both the analytic chain and autodiff.  ``scale`` multiplies
    every column's step, for the Richardson oracle of the FD_STEP test."""
    residual = _make_residual(model, table)
    # the package's own typical sizes (WP-1936): at 1 a width on its floor
    # would be differenced across zero, where the Gaussian clamps
    typicals = np.ones(len(_theta(model, table)))
    typicals[:len(table.free_paths)] = _fd_typicals(table)
    # A column sitting on a bound is differenced on the feasible side only,
    # at the same O(h²) order.  Since WP-1938 a row on its floor is a live
    # physical column, and the model past a bound is another branch: srm660c's
    # extinction at 0 differs by 0.78 rel-L2 differenced from below, and the
    # central quotient averaged the two (0.389) while the analytic column met
    # the one-sided one to 6.2e-6.
    entries = [table.entries[table._paths[p]] for p in table.free_paths]
    lo = np.full(len(typicals), -np.inf)
    hi = np.full(len(typicals), np.inf)
    lo[:len(entries)] = [e.lo for e in entries]
    hi[:len(entries)] = [e.hi for e in entries]

    def jacobian(theta: np.ndarray) -> np.ndarray:
        cols = []
        for c in range(len(theta)):
            h = scale * fd_step(theta[c], typicals[c])
            side = 1.0 if theta[c] <= lo[c] else -1.0 if theta[c] >= hi[c] else 0.0
            if side:
                t1, t2 = theta.copy(), theta.copy()
                t1[c] += side * h
                t2[c] += side * 2.0 * h
                cols.append(side * (-3.0 * residual(theta) + 4.0 * residual(t1)
                                    - residual(t2)) / (2.0 * h))
                continue
            tp, tm = theta.copy(), theta.copy()
            tp[c] += h
            tm[c] -= h
            cols.append((residual(tp) - residual(tm)) / (2.0 * h))
        return np.column_stack(cols)

    return jacobian


def _backend_jacobian(name: str):
    """A row for an optional backend: skipped when it is not installed, so the
    same command is green on a numpy-only checkout."""

    def build(config, model, table):
        pytest.importorskip(name)
        if any(getattr(cp, "magnetic", None) is not None
               for cp in model.phases):
            # WP-1327's twin refuses a moment by name, so there is no traced
            # Jacobian to compare; the decline itself is asserted below
            pytest.skip("the magnetic structure factor has no traced twin")
        return _for_backend(config, model, table, name)

    return build


def _fp32_over(name: str):
    """The WP-0403 policy layered over backend ``name`` — not a backend of its
    own, so it composes with every row above and needs no optional install."""
    inner = _backend_jacobian(name) if name != "numpy" else _analytic_jacobian

    def build(config, model, table):
        jac = inner(config, model, table)

        def jacobian(theta: np.ndarray) -> np.ndarray:
            with precision_policy(FP32_JACOBIAN):
                return jac(theta)

        return jacobian

    return build


#: method → (Jacobian builder, rel-L2 bar, cosine bar)
METHODS = {
    "fd": (_central_fd_jacobian, REL_L2_MAX, COSINE_MIN),
    "jax": (_backend_jacobian("jax"), REL_L2_MAX, COSINE_MIN),
    "torch": (_backend_jacobian("torch"), REL_L2_MAX, COSINE_MIN),
    "numpy+fp32": (_fp32_over("numpy"), COLUMN_REL_L2_MAX, COLUMN_COSINE_MIN),
    "jax+fp32": (_fp32_over("jax"), COLUMN_REL_L2_MAX, COLUMN_COSINE_MIN),
    "torch+fp32": (_fp32_over("torch"), COLUMN_REL_L2_MAX, COLUMN_COSINE_MIN),
}


def _assert_columns(J_ref, J_test, labels, *, rel_max, cos_min,
                    kink=frozenset(), what=""):
    """Per-column rel-L2 + cosine agreement, each column at its own scale.

    Only a column that is exactly zero on both sides is skipped.  Until
    WP-1955 a column under ``DEAD_COL_FRAC`` of the largest was skipped too,
    and a column small beside the largest escaped every row that way: the
    numpy aperture column at zero sat 0.232 off its reference unseen.  Size
    beside another column says nothing about whether a column is right.
    """
    assert J_ref.shape == J_test.shape, f"{what}: {J_ref.shape} vs {J_test.shape}"
    n_live = 0
    for c in range(J_ref.shape[1]):
        a, b = J_ref[:, c], J_test[:, c]
        na, nb = np.linalg.norm(a), np.linalg.norm(b)
        if max(na, nb) == 0.0:
            continue
        n_live += 1
        bar, cbar = ((KINK_REL_L2_MAX, KINK_COSINE_MIN) if labels[c] in kink
                     else (rel_max, cos_min))
        err = np.linalg.norm(a - b) / max(na, nb)
        assert err < bar, f"{what}{labels[c]}: rel-L2 {err:.3e} (bar {bar:g})"
        cos = float(a @ b) / (na * nb)
        assert cos > cbar, f"{what}{labels[c]}: cosine {cos:.8f} (bar {cbar:g})"
    assert n_live > 0, f"{what}every column was dead — the comparison proved nothing"


# ----------------------------------------------------------------------
# the matrix
# ----------------------------------------------------------------------
def test_every_config_defined_here_is_actually_parametrised():
    """A config registered and never run is a matrix row that is not there.

    ``CONFIGS`` builds the states and ``CONFIG_PARAMS`` is what the rows
    iterate, and nothing joined them: a state added to the first alone
    collects zero tests, passes, and reports nothing — the "guard that goes
    quiet instead of red" shape (`tests/CLAUDE.md`).  Measured while adding
    ``families_variable`` (WP-1119), which sat inert through a green run and
    was noticed only because its collection count was checked by hand.

    Scoped to the configs **this file defines**, and that scope is deliberate.
    ``CONFIGS`` also merges ``**STATES`` from ``test_backend_shim``, and three
    of those — ``toy_anomalous``, ``toy_roughness``, ``toy_stephens`` — have no
    row *here*.  That is not the same as untested, and asserting them in would
    say it was: all three carry a numpy bit-identity golden in
    ``test_backend_shim``, and two of them (``toy_stephens``, ``toy_anomalous``)
    also get jax ``jacfwd``-against-analytic agreement in ``test_backend_jax``.
    ``toy_roughness`` is the one with no Jacobian second opinion anywhere, which
    is a question for whoever owns surface roughness rather than for this
    assertion.  Asserted both ways, so a deleted local state whose param
    survives fails too.

    **The local set is derived, not listed** (WP-1103).  It was a literal set
    until a config added to ``CONFIGS`` and to neither this list nor
    ``CONFIG_PARAMS`` collected zero tests and passed — which is precisely the
    failure this test exists to catch, one rank up, and is how ``extra_peak``
    first landed.  A hand-kept list of what to check is the same shape of guard
    as the thing it guards, so it is read off the builders this module defines
    (``fn.__module__``), which no edit can forget to update.
    """
    local = {name for name, fn in CONFIGS.items()
             if getattr(fn, "__module__", None) == __name__}
    assert local <= set(CONFIGS), sorted(local - set(CONFIGS))
    parametrised = {p.values[0] for p in CONFIG_PARAMS}
    assert local <= parametrised, (
        "defined here but never run: "
        f"{sorted(local - parametrised)}")
    assert parametrised <= set(CONFIGS), (
        f"parametrised with no state: {sorted(parametrised - set(CONFIGS))}")


@pytest.mark.parametrize("config", CONFIG_PARAMS)
@pytest.mark.parametrize("method", list(METHODS))
def test_jacobian_matches_analytic(method, config):
    model, table = _state(config)
    build, rel_max, cos_min = METHODS[method]
    theta = _theta(model, table)

    J_ref = _analytic_jacobian(config, model, table)(theta)
    J_test = build(config, model, table)(theta)   # may skip (optional backend)
    _assert_columns(J_ref, J_test, _labels(model, table),
                    rel_max=rel_max, cos_min=cos_min,
                    kink=_kink_paths(model, table),
                    what=f"{config}/{method} ")


@pytest.mark.parametrize("config, path", [
    ("magnetic", "phases.0.atoms.Mn.moment.dof0"),
    ("families", "phases.0.atoms.La.biso"),
    ("extra_components_tied", "instrument.background.c1")])
def test_a_formula_with_no_finite_slope_takes_the_forward_difference(config, path):
    """``v + sqrt(s)`` at s = 0.  Its slope is inf there, which a closed form
    writes into the column, and the stage ends ``STAGE_NOT_FINITE``."""
    model, table = _state(config)
    table = copy.deepcopy(table)             # the cached one is every test's
    value = table.entries[table._paths[path]].value
    table.set_vary(["*"], False)
    table.add_parameter("vars.s", 0.0, vary=True, lo=0.0)
    table.add_expression(path, f"{value!r} + sqrt(s)", variables={"s": "vars.s"})
    residual = _make_residual(model, table)
    theta = _theta(model, table)
    got = _make_jacobian(model, table)(theta)[:, 0]
    fd = residual(theta + 1e-8) - residual(theta)
    assert np.isfinite(got).all() and np.linalg.norm(got) > 0
    cos = got @ fd / (np.linalg.norm(got) * np.linalg.norm(fd))
    assert cos > 0.999, f"{path}: {cos}"


@pytest.mark.parametrize("config", CONFIG_PARAMS)
def test_a_column_a_formula_drives_matches_central_differences(config):
    """Every parameter these configs free, set by a formula of a variable.

    A row a formula sets is written after C, so it has none there.  A closed
    form that reads its coefficient off C is then identically zero: the
    variable keeps its start value and gets no esd, and nothing is reported
    (issue #2511, a moment; the same hole held every background coefficient).
    The formula is nonlinear, so a slope frozen at the stage's start fails
    here too: the column is asked away from where the closure was built.
    """
    if config in ("nac", "srm660c"):
        pytest.skip("real patterns: the same families as the synthetic states")
    model, table = _state(config)
    kink = _kink_paths(model, table)
    asked = 0
    for path in table.free_paths:
        if path in kink or path.startswith("vars."):
            continue
        t = copy.deepcopy(table)
        value = t.entries[t._paths[path]].value
        k = (value or 1e-3) / 1.056          # 0.8 + 0.4·0.8²: value at b = 0.8
        t.set_vary(["*"], False)
        t.add_parameter("vars.formula_b", 0.8, vary=True)
        try:
            t.add_expression(path, f"({k!r}) * (b + 0.4 * b^2)",
                             variables={"b": "vars.formula_b"})
        except ValueError:                   # another formula reads this row
            continue
        jacobian = _make_jacobian(model, t)
        residual = _make_residual(model, t)
        theta = _theta(model, t)
        theta[0] += 1e-3
        up, down = theta.copy(), theta.copy()
        up[0] += 1e-6
        down[0] -= 1e-6
        fd = (residual(up) - residual(down)) / 2e-6
        got = jacobian(theta)[:, 0]
        err = np.linalg.norm(got - fd) / max(np.linalg.norm(fd), 1e-300)
        print(config, path, err)
        assert err < 1e-3, f"{config} {path}: rel-L2 {err:.2e}"
        asked += 1
    assert asked, "no free path could take a formula: the config asks nothing"


@pytest.mark.parametrize("config", ["magnetic", "magnetic_width",
                                    "magnetic_angles_tied",
                                    "magnetic_angles_analytic"])
def test_the_magnetic_config_declines_the_traced_backends_by_name(config):
    """The skip in ``_backend_jacobian`` above, made a measured fact.

    WP-1327's config and WP-1343's are the magnetic models in this file, and
    their autodiff rows are skipped rather than compared.  That is only honest
    if the twin really refuses — a twin that silently dropped the magnetic term
    would produce a Jacobian, agree with nothing, and the skip would be hiding
    it.  ``magnetic_width`` also asserts it is the split draw it claims to be.
    """
    model, table = _state(config)
    assert any(cp.magnetic is not None for cp in model.phases)
    assert not model.structural_grad_supported(0)
    if config == "magnetic_width":
        assert model.mag_split(0)
    asked = 0
    for name in ("jax", "torch"):
        try:
            __import__(name)
        except ImportError:                  # a numpy-only checkout
            continue
        asked += 1
        with pytest.raises(NotImplementedError, match="magnetic"):
            _jacobian_for(model, table, name)
    if not asked:
        pytest.skip("no autodiff backend installed")


@pytest.mark.xdist_group("xb-magnetic_angles_analytic")
def test_the_angle_config_s_reference_claims_every_moment_column(monkeypatch):
    """``magnetic_angles_analytic``'s reference is the analytic angle branch,
    asserted rather than assumed: every column moving a moment DOF goes
    through ``_moment_column``, the angles and the tied angle included.  A
    reference that silently fell back to the pre-branch dispatch would hand the
    matrix the peak chain's angle columns and still agree with the ``fd`` row
    at its bar, which is the guard going quiet this test exists against — so
    the spy is asked of the matrix's own reference (``_analytic_jacobian``),
    never of a ``_make_jacobian`` built here.

    The floor's fallback is a second way the reference can go quiet: a column
    on ``MOMENT_DIRECTION_SUPPORT``'s floor takes the forward difference, and
    the matrix would still agree with the ``fd`` row at its bar (forcing
    ``_moment_angle_on_floor`` to ``True`` leaves every other assert here
    green; the two references then differ by 3.5e-5 and 1.9e-5 in the angle
    columns).  So the floor test is spied too, and each answer must be
    ``False``: the matrix meets the exact columns."""
    from rietx.optimize import least_squares as lsq

    config = "magnetic_angles_analytic"
    model, table = _state(config)
    taken: list[int] = []
    on_floor: list[bool] = []
    real = lsq._moment_column
    real_floor = lsq._moment_angle_on_floor

    def spy(*args, **kwargs):
        taken.append(args[4])
        return real(*args, **kwargs)

    def floor_spy(*args, **kwargs):
        on_floor.append(real_floor(*args, **kwargs))
        return on_floor[-1]

    monkeypatch.setattr(lsq, "_moment_column", spy)
    monkeypatch.setattr(lsq, "_moment_angle_on_floor", floor_spy)
    _analytic_jacobian(config, model, table)(_theta(model, table))
    assert on_floor, "the reference never asked whether an angle column is on the floor"
    assert not any(on_floor), on_floor
    extras = lsq._column_extras(table)
    moment = [c for c, p in enumerate(table.free_paths)
              if any(lsq._MOMENT_PATH.match(q) for q in [p, *extras[c]])]
    assert len(moment) == 3, table.free_paths
    assert sorted(taken) == moment, (taken, moment)


#: S/L on its bound of zero beside a positive H/L: the mirror of
#: ``axial_one_zero``, built only for the zero-aperture test below
_AXIAL_SL_ZERO = "axial_sl_zero"


def _zero_aperture_state(path: str):
    if path.endswith("axial_hl"):
        return "axial_one_zero", *_state("axial_one_zero")
    if _AXIAL_SL_ZERO not in _STATE_CACHE:
        _STATE_CACHE[_AXIAL_SL_ZERO] = _families_state(axial_sl=0.0,
                                                       axial_hl=0.03)
    model, table, _extras = _STATE_CACHE[_AXIAL_SL_ZERO]
    return _AXIAL_SL_ZERO, model, table


@pytest.mark.xdist_group("xb-axial_one_zero")
@pytest.mark.parametrize("path", ["instrument.geometry.axial_hl",
                                  "instrument.geometry.axial_sl"])
@pytest.mark.parametrize("name", ["numpy", "jax", "torch"])
def test_a_zero_aperture_column_meets_its_one_sided_difference(name, path):
    """WP-1953, WP-1955: an aperture's column at its bound of zero is the
    feasible side's, measured at its own scale, on every backend.

    The column's norm is 0.047 against a largest column of 1.8e6, and until
    WP-1955 the matrix skipped any column under ``DEAD_COL_FRAC`` of the
    largest, so this test held it alone.  The matrix now checks small columns,
    this one included.
    Wrong, it was 3360 on jax, because the FCJ kink was capped by ξ_max and the
    two tie at one zero aperture, where jax gives each side half the
    derivative.  Fixed, jax and torch meet the one-sided central difference to
    1.5e-3; the bar leaves 13× room for that difference's own truncation.

    The numpy column was 0.232 rel-L2 off, on both apertures.  The column is
    the small residue of node terms some 1e5 times larger that cancel, and a
    first-order forward difference of the nodes put its O(h) error, 0.013 in
    norm, into that residue.  The second-order difference at 3e-6 meets the
    reference to 1.8e-3.  The exact column strands a fit at a zero aperture,
    so it landed with the lift off zero (``forward.apertures_to_lift``,
    WP-1955 task 5, ruled by Yue 2026-11-02).
    """
    config, model, table = _zero_aperture_state(path)
    theta = _theta(model, table)
    c = _labels(model, table).index(path)
    assert table.decode(table.x0())[path] == 0.0
    ref = _central_fd_jacobian(config, model, table)(theta)[:, [c]]
    jac = (_analytic_jacobian if name == "numpy" else _backend_jacobian(name))
    col = jac(config, model, table)(theta)[:, [c]]
    # alone in its own slice, the column is the largest, so it is live
    _assert_columns(ref, col, [path], rel_max=KINK_REL_L2_MAX,
                    cos_min=KINK_COSINE_MIN, what=f"{name} at 0: ")


@pytest.mark.parametrize("gap", [1e-6, 5e-6])
def test_an_aperture_just_under_the_other_is_differenced_on_its_own_side(gap):
    """WP-1955: the numpy node derivatives stay off the S/L = H/L kink.

    The second-order stencil steps 2h = 6e-6, so an aperture lying under the
    other by less than that would difference across the kink.  Forward, the
    H/L column sat 7.7e-5 to 2.2e-3 rel-L2 off jax's at gaps of 1e-6 to
    5.9e-6; mirrored it sits at 6e-9 to 1.3e-8, as interior apertures do.
    The bar sits between the two.
    """
    pytest.importorskip("jax")
    model, table, _extras = _families_state(axial_hl=0.02, axial_sl=0.02 + gap)
    theta = table.x0()
    path = "instrument.geometry.axial_hl"
    c = list(table.free_paths).index(path)
    exact = _jacobian_for(model, table, "jax")(theta)[:, [c]]
    col = _jacobian_for(model, table, "numpy")(theta)[:, [c]]
    _assert_columns(exact, col, [path], rel_max=1e-5, cos_min=COSINE_MIN,
                    what=f"numpy at a gap of {gap:g}: ")


def _synchrotron_axial_state(sl: float, hl: float, two_theta=(5.0, 30.0)):
    """LaB6 at 11-BM's wavelength and resolution with both FCJ apertures free
    (WP-1955 task 6).  LaB6 (100) sits at 5.706° 2θ, where |tan 2θ| is 0.0999,
    so a range holding it (the default from 5°, or 4°) puts that reflection
    under the ξ cap once S/L + H/L passes 0.0999."""
    structure = make_lab6()
    structure.phases[0].scale.value = 2e-4
    ins = Instrument.debye_scherrer(wavelength=0.41368)
    ins.source.dispersion = None
    profile = ins.profile
    profile.u.value, profile.v.value, profile.w.value = 1e-5, 1e-5, 2e-6
    profile.x.value, profile.y.value = 2e-3, 1e-3
    ins.geometry.axial_sl.value, ins.geometry.axial_hl.value = sl, hl
    tt = np.arange(*two_theta, 0.001)
    rng = np.random.default_rng(3)
    pattern = PatternData(two_theta=tt.tolist(),
                          intensity=(50.0 + 10.0 * rng.random(len(tt))).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in ("phases.0.scale", "phases.0.cell.a", "phases.0.atoms.La.biso",
                 "instrument.zero_shift", "instrument.profile.w", *KINK_PATHS):
        assert table.set_vary([path], True), path
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table


#: numpy's aperture columns against jax's away from a zero aperture and the
#: S/L = H/L kink: the node difference's own truncation reads 1.4e-8 to 2.4e-6
#: at synchrotron-scale apertures and under 4e-9 under the ξ cap, the
#: first-order rule WP-1955 replaced read 0.23 and a stencil straddling the
#: kink 2.2e-3 *(Chosen: WP-1955, 2026-12-14 — 1e-4, between the truncation's
#: 2.4e-6 and the straddling stencil's 2.2e-3)*
APERTURE_JAX_REL_MAX = 1e-4


@pytest.mark.parametrize(("sl", "hl", "two_theta"), [
    (0.001, 0.005, (5.0, 30.0)),
    (0.002, 0.004, (5.0, 30.0)),
    (0.003, 0.002, (5.0, 30.0)),
    (0.08, 0.04, (4.0, 12.0)),
    (0.06, 0.05, (4.0, 12.0)),
    (0.12, 0.001, (4.0, 12.0)),
])
def test_the_aperture_columns_meet_jax_at_synchrotron_scale_and_under_the_cap(
        sl, hl, two_theta):
    """WP-1955 task 6: numpy's aperture columns where the lift is weakest.

    A synchrotron's apertures are 0.001 to 0.005, a tenth of the lift's
    0.02, so the node step of 3e-6 is a larger fraction of them than at any
    lab state the matrix holds.  The first three rows are at that scale on
    11-BM LaB6, measured worst 2.4e-6 rel-L2 on the larger aperture (S/L, H/L
    0.001/0.002, not a row).  The next two put LaB6 (100) under the ξ cap,
    S/L + H/L above its |tan 2θ| of 0.0999, the kink the 2026-11-02 handover
    named as not handled: under 4e-9.  The last sets the trapezoid's own kink
    past the cap, where jax returned NaN in every column until WP-1955 task 11
    (the node routine's test below).

    Not a row: one aperture on zero beside a partner of 0.001 to 0.005.  That
    column is 1e-10 of the largest, jax and numpy disagree on it by 0.2 to
    300 rel-L2, and a whole-model difference changes by more than its size
    between steps of 1e-6 and 1e-5, so nothing here resolves which is right.
    Beside a partner of 0.02 all three agree to 4e-3, and the lift starts a
    freed aperture there.

    jax takes one column a call here.  A row under the cap has 1024 FCJ nodes
    a point, so 22 to 27 million profile images, 0.2 GB for each array of
    them.  The default block of 32 tangents, seven of them real, took the
    process to 8.7 GB; one tangent takes it to 3.2 GB (WP-2319).
    """
    pytest.importorskip("jax")
    from rietx.backend.jax_backend import make_jax_jacobian

    model, table = _synchrotron_axial_state(sl, hl, two_theta)
    theta = table.x0()
    cols = [list(table.free_paths).index(p) for p in sorted(KINK_PATHS)]
    exact = make_jax_jacobian(model, table, chunk_size=1)(theta)[:, cols]
    assert np.all(np.isfinite(exact)), "jax's aperture columns are not finite"
    col = _jacobian_for(model, table, "numpy")(theta)[:, cols]
    _assert_columns(exact, col, sorted(KINK_PATHS), rel_max=APERTURE_JAX_REL_MAX,
                    cos_min=COSINE_MIN, what=f"numpy at S/L {sl}, H/L {hl}: ")


@pytest.mark.parametrize("name", ["jax", "torch"])
@pytest.mark.parametrize("two_theta", [5.706, 178.0])
def test_the_fcj_nodes_past_the_cap_have_a_finite_derivative(name, two_theta):
    """WP-1955 task 11: the quadrature's nodes once |S/L − H/L| passes |tan 2θ|.

    The second segment then has zero length at ξ = |tan 2θ|, where
    cos 2φ = ±1 and arccos's slope is infinite.  Those nodes do not move, so
    their images' derivative is 0·∞, and jax returned NaN there and in every
    aperture column after it.  Both sides of 90° are rows, since the image
    there is 0° on one and 180° on the other.  The traced values must still
    be numpy's.
    """
    from rietx.backend.api import resolve_backend
    from rietx.backend.traced import active
    from rietx.model.profiles.fcj import fcj_offsets_weights

    mod = pytest.importorskip(name)
    xp = resolve_backend(name)
    sl, hl, n = 0.12, 0.001, 16
    assert abs(sl - hl) > abs(np.tan(np.radians(two_theta)))
    phi_np, w_np = fcj_offsets_weights(two_theta, sl, hl, n)
    m = n // 2
    assert np.all(phi_np[m:] == (0.0 if two_theta < 90.0 else 180.0))

    def nodes(p):
        with active(xp):
            phi, w = fcj_offsets_weights(two_theta, p[0], p[1], n)
            return xp.concatenate([phi, w])

    if name == "jax":
        with active(xp):           # fp64 is scoped on jax: lift θ inside it
            p0 = mod.numpy.asarray([sl, hl], dtype=np.float64)
            vals = np.asarray(nodes(p0))
            jac = np.asarray(mod.jacfwd(nodes)(p0))
    else:
        p0 = mod.tensor([sl, hl], dtype=mod.float64)
        vals = nodes(p0).detach().numpy()
        jac = mod.autograd.functional.jacobian(nodes, p0).numpy()
    np.testing.assert_allclose(vals, np.concatenate([phi_np, w_np]),
                               rtol=0.0, atol=1e-12)
    assert np.all(np.isfinite(jac)), f"{name}: a node's derivative is not finite"
    assert np.all(jac[m:n] == 0.0), "the nodes on the cap moved"


@pytest.mark.parametrize("name", ["numpy", "jax", "torch"])
def test_a_width_on_its_floor_takes_the_feasible_side(name):
    """WP-1955: at U = V = 0 with W on the Γ_G² floor, every width column is
    the derivative from above the floor, the side LM keeps a step on.

    ``gaussian_fwhm`` clamps g2 at the floor, and here g2 equals it at every
    reflection.  As ``maximum`` the clamp gave jax and torch exactly half of
    each of the three columns (rel-L2 0.500), the tie's split; numpy took the
    feasible side.  As a select every backend meets the one-sided difference
    from above to 3e-4, the difference's own truncation on ``w``.  The matrix
    cannot hold U and V here, because its reference differences them
    centrally, across the clamp.
    """
    from rietx.model.profiles.caglioti import _MIN_GAMMA_G2

    if name != "numpy":
        pytest.importorskip(name)
    model, table, _extras = _state_sharp_widths(uv=0.0, w_floor=_MIN_GAMMA_G2)
    theta = table.x0()
    labels = list(table.free_paths)
    residual = _make_residual(model, table)
    r0 = residual(theta)
    jac = _jacobian_for(model, table, name)(theta)
    for path in ("instrument.profile.u", "instrument.profile.v",
                 "instrument.profile.w"):
        c = labels.index(path)
        h = 1e-9                     # under every reflection's g2 scale
        t1, t2 = theta.copy(), theta.copy()
        t1[c] += h
        t2[c] += 2.0 * h
        up = (-3.0 * r0 + 4.0 * residual(t1) - residual(t2)) / (2.0 * h)
        _assert_columns(up[:, None], jac[:, [c]], [path], rel_max=REL_L2_MAX,
                        cos_min=COSINE_MIN, what=f"{name} on the floor: ")


@pytest.mark.parametrize("config", CONFIG_PARAMS)
def test_axial_columns_are_not_silently_fd_routed(config):
    """``axial_ok`` False sends the axial columns to plain FD, and autodiff *at*
    that discontinuity is out of scope (WP-0401).  No config here triggers it —
    asserted, so the exclusion can never become a silent pass."""
    model, table = _state(config)
    values = table.decode(table.x0())
    if not any(p in table.free_paths for p in KINK_PATHS):
        pytest.skip("no axial columns in this config")
    bases = model.derivative_bases(
        values, None if model.mode == "rietveld" else
        [cp.hkl_intensity for cp in model.phases])
    assert bases.axial_ok, (
        f"{config}: axial columns fell back to FD — exclude them explicitly "
        "rather than comparing autodiff at the FCJ discontinuity")


# ----------------------------------------------------------------------
# joint: the stacked layout
# ----------------------------------------------------------------------
#: the free set for the joint state — one shared structural column (the cubic
#: cell) plus per-pattern scale, background, zero, width and **wavelength**.
#:
#: The wavelength can only live here.  A single-pattern table refuses a free λ
#: by construction (exactly degenerate with the cell —
#: ``params.vector.check_wavelength_freedom``), so the joint state is the only
#: config in this file able to free one, and it has to: λ is a derivative path
#: like any other and this file's rule is that its configs grow whenever one
#: does.  Scoped to pattern 1, because freeing both copies is the degeneracy
#: back again.
MULTI_GLOBS = ["phases.*.scale", "instrument.background.*", "phases.*.cell.*",
               "instrument.zero_shift", "instrument.profile.w",
               "pattern.1.instrument.source.lines.0.wavelength"]

_MULTI_CACHE: dict[str, tuple] = {}

#: the joint modes, each its own state: Pawley's free set is the Rietveld one
#: less the scales it force-fixes, and its θ carries each pattern's
#: intensity block after the table's columns (WP-2104); ``centroid`` is a
#: Rietveld state whose shared polar structure carries its origin rows once,
#: on the first pattern (WP-2029)
MULTI_MODES = ("rietveld", "pawley", "centroid")


def _multi_centroid_state(kind: str = "plain"):
    """Two zincite patterns of one ``"centroid"`` structure over two
    ranges, weighted unequally: the origin rows ride on pattern 0 as
    aₙ/√w₀, so every backend's stacked row is aₙ·Δ (WP-2029).  Both z DOFs,
    the shared cell and Biso and each pattern's scale are free.

    ``restrained`` adds soft restraints beside the origin (WP-1995): a Zn–O
    bond on the shared structure, held once, and a value restraint on each
    pattern's zero shift, held once per histogram, with the zero shifts
    freed, so the restraint stripe holds both kinds of row with the origin's
    (Yue's round-4 review of #1492)."""
    from rietx import Refinement
    from rietx.model.origin import compile_joint_origin
    from rietx.params.multi import MultiParameterTable
    from rietx.schemas.structure import BondRestraint, Structure, ValueRestraint
    from tests.test_floating_origin import Z_O, _zincite, _zincite_instrument

    instruments, data = [], []
    for lo, hi, step in ((20.0, 100.0, 0.03), (30.0, 110.0, 0.04)):
        ins = _zincite_instrument()
        grid = np.arange(lo, hi, step)
        truth = Refinement(Structure(phases=[_zincite(Z_O)]), ins, history=False)
        y = np.asarray(truth.predict(grid)) + 50.0
        data.append(PatternData(two_theta=grid.tolist(), intensity=y.tolist()))
        instruments.append(ins)
    phase = _zincite(Z_O + 0.01, "centroid")
    globs = ["phases.0.scale", "phases.0.cell.a", "phases.0.cell.c",
             "phases.0.atoms.*.dof.*", "phases.0.atoms.*.biso"]
    if kind == "restrained":
        phase.restraints = [
            BondRestraint(atom_i="Zn", atom_j="O", target=1.99, sigma=0.01),
            ValueRestraint(path="instrument.zero_shift", target=0.0, sigma=0.005)]
        globs.append("instrument.zero_shift")
    mtable = MultiParameterTable(Structure(phases=[phase]), instruments)
    mtable.set_vary(["*"], False)
    assert mtable.set_vary(globs, True)
    mtable.apply_to_models()
    models = [compile_model(s, ins, d, mode="rietveld",
                            moving_paths=set(t.moving_paths),
                            window_area_tol=WINDOW_AREA_TOL)
              for s, ins, d, t in zip(mtable.structures, mtable.instruments,
                                      data, mtable.tables, strict=True)]
    origins = compile_joint_origin(models, mtable.tables, mtable._canonical,
                                   MULTI_CENTROID_WEIGHTS)
    assert origins[0].n_rows == 1 and origins[1] is None
    for model, origin in zip(models, origins, strict=True):
        model.origin = origin
    return models, mtable, mtable.x0(), list(mtable.free_paths)


#: the centroid state's pattern weights: unequal, so a row the stacking
#: weighted twice, or not at all, shows
MULTI_CENTROID_WEIGHTS = [2.0, 0.5]

#: The joint states the stacked matrix is checked on.  ``restrained`` adds the
#: soft-restraint rows a joint fit stacks below the data (WP-1995): a La–B bond
#: on the shared structure, held once, and a value restraint on each pattern's
#: zero shift, held once per histogram, with the B coordinate freed so the
#: bond's row reaches a coordinate column as well as the shared cell.  Under
#: Pawley the atoms are force-fixed, so the bond's row reaches the cell alone.
#: The centroid state's ``restrained`` is zincite's own (``_multi_centroid_state``).
MULTI_STATES = ("plain", "restrained")


def _multi_state(mode: str = "rietveld", kind: str = "plain"):
    """Two LaB6 patterns of one crystal at two wavelengths (the WP-0308 state),
    compiled per pattern and wired through a ``MultiParameterTable``:
    ``(models, mtable, theta, labels)``."""
    key = f"state:{mode}:{kind}"
    if key not in _MULTI_CACHE and mode == "centroid":
        _MULTI_CACHE[key] = _multi_centroid_state(kind)
    if key not in _MULTI_CACHE:
        from rietx.optimize.least_squares import _joint_aux_paths
        from rietx.params.multi import MultiParameterTable
        from rietx.schemas.structure import (
            BondRestraint,
            ExpressionRestraint,
            ValueRestraint,
        )
        from tests.test_multi_histogram import perturbed_inputs, synthesize

        data = [synthesize(0.41390, 3.0, 24.0, scale=5e-4, zero=0.006,
                           bkg=[40.0, -6.0, 1.5], seed=1),
                synthesize(0.71070, 6.0, 46.0, scale=9e-4, zero=-0.010,
                           bkg=[70.0, 5.0, -2.0], seed=2)]
        structure, instruments = perturbed_inputs()
        if kind == "restrained":
            structure.phases[0].restraints = [
                BondRestraint(atom_i="La", atom_j="B", target=3.06, sigma=0.01),
                ValueRestraint(path="instrument.zero_shift", target=0.0, sigma=0.005)]
        if kind == "formula":
            cell = {"a": "phases.0.cell.a"}
            structure.restraints = [
                ExpressionRestraint(expression="a^3", target=71.8, sigma=0.05, paths=cell),
                ExpressionRestraint(expression="max(0, 1 + z*a)", sigma=0.5,
                                    paths={**cell, "z": "instrument.zero_shift"})]
        mtable = MultiParameterTable(structure, instruments)
        mtable.set_vary(["*"], False)
        globs = (list(MULTI_GLOBS) if mode == "rietveld"
                 else [g for g in MULTI_GLOBS if not g.endswith(".scale")])
        if kind == "restrained":
            globs.append("phases.*.atoms.*.dof.*")
        assert mtable.set_vary(globs, True)
        mtable.apply_to_models()
        models = [compile_model(s, ins, d, mode=mode,
                                moving_paths=set(t.moving_paths),
                                window_area_tol=WINDOW_AREA_TOL)
                  for s, ins, d, t in zip(mtable.structures, mtable.instruments,
                                          data, mtable.tables, strict=True)]
        theta = mtable.x0()
        if mode == "pawley":
            # the joint runner's first stage (``joint._seed_joint_pawley``)
            for m in models:
                m.build_pawley_restraint()
            theta = np.concatenate([theta, *[m.pawley_x0() for m in models]])
        labels = list(mtable.free_paths) + _joint_aux_paths(models)
        _MULTI_CACHE[key] = (models, mtable, theta, labels)
    return _MULTI_CACHE[key]


def _multi_weights(mode: str) -> list[float] | None:
    return MULTI_CENTROID_WEIGHTS if mode == "centroid" else None


def _multi_jacobian(backend: str, mode: str = "rietveld", kind: str = "plain"):
    key = f"jac:{backend}:{mode}:{kind}"
    if key not in _MULTI_CACHE:
        models, mtable, _theta, _labels = _multi_state(mode, kind)
        _MULTI_CACHE[key] = _multi_closures(models, mtable, backend=backend,
                                            weights=_multi_weights(mode))[1]
    return _MULTI_CACHE[key]


@pytest.mark.parametrize("mode", MULTI_MODES)
@pytest.mark.parametrize("kind", MULTI_STATES)
def test_stacked_row_count_bounds_the_joint_residual(mode, kind):
    """``_stacked_rows`` sizes the joint Jacobian for ``blocked.choose_layout``,
    so it counts every block ``rows.block_sizes`` holds, Pawley's restraint rows
    and a centroid origin's rows included (WP-1995, WP-2029), so the count is every
    model's ``n_rows``.  It is a bound: the
    residual holds a shared soft restraint once, and with none it is exact."""
    from rietx.model import rows as row_layout
    from rietx.optimize.least_squares import _stacked_rows

    models, mtable, theta, _labels = _multi_state(mode, kind)
    n_resid = _multi_closures(models, mtable,
                              weights=_multi_weights(mode))[0](theta).size
    n_data, n_rows = _stacked_rows(models)
    assert n_data == sum(m.tt.size for m in models)
    assert n_rows == sum(row_layout.n_rows(m) for m in models) >= n_resid
    if not any(m.restraints is not None and m.restraints.n_rows for m in models):
        assert n_rows == n_resid


@pytest.mark.parametrize("mode", MULTI_MODES)
@pytest.mark.parametrize("kind", MULTI_STATES)
@pytest.mark.parametrize("method", list(METHODS))
def test_multi_histogram_stacked_jacobian_matches_analytic(method, mode, kind):
    """The same matrix over the stacked ``run_multi_least_squares`` layout.

    Rietveld and Pawley (WP-2104), and a centroid origin's rows on one
    pattern (WP-2029).  Le Bail is not a joint mode:
    ``joint.py`` refuses it, its partition having no seam in the joint solve.
    """
    models, mtable, theta, labels = _multi_state(mode, kind)
    J_ref = _multi_jacobian("numpy", mode, kind)(theta)
    _build, rel_max, cos_min = METHODS[method]

    if method == "fd":
        residual = _multi_closures(models, mtable, weights=_multi_weights(mode))[0]
        cols = []
        for c in range(len(theta)):
            h = FD_STEP * max(1.0, abs(theta[c]))
            tp, tm = theta.copy(), theta.copy()
            tp[c] += h
            tm[c] -= h
            cols.append((residual(tp) - residual(tm)) / (2.0 * h))
        J_test = np.column_stack(cols)
    else:
        backend = method.split("+")[0]
        if backend != "numpy":
            pytest.importorskip(backend)
        jac = _multi_jacobian(backend, mode, kind)
        if method.endswith("+fp32"):
            with precision_policy(FP32_JACOBIAN):
                J_test = jac(theta)
        else:
            J_test = jac(theta)

    _assert_columns(J_ref, J_test, labels,
                    rel_max=rel_max, cos_min=cos_min,
                    what=f"multi/{mode}/{kind}/{method} ")


@pytest.mark.parametrize("method", list(METHODS))
def test_a_formula_row_in_the_stacked_jacobian(method):
    """The matrix over a joint fit's formula rows (WP-1995): one on the shared
    cell, held once with no pattern weight, and one that also reads each
    pattern's zero shift, held by each pattern at ``√w_h``."""
    test_multi_histogram_stacked_jacobian_matches_analytic(method, "rietveld", "formula")

    models, mtable, theta, _labels = _multi_state("rietveld", "formula")
    res_1 = _multi_closures(models, mtable)[0](theta)
    res_w = _multi_closures(models, mtable, weights=[4.0, 9.0])[0](theta)
    np.testing.assert_allclose(res_w[-3:], np.array([1.0, 2.0, 3.0]) * res_1[-3:],
                               rtol=1e-12)
    a, *zeros = (mtable.decode(theta)[0]["phases.0.cell.a"],
                 *(v["instrument.zero_shift"] for v in mtable.decode(theta)))
    np.testing.assert_allclose(
        res_1[-3:], [(a ** 3 - 71.8) / 0.05, *((1 + z * a) / 0.5 for z in zeros)],
        rtol=1e-12)


def test_multi_histogram_stacked_layout():
    """The layout the agreement above is measured on: one shared column fed by
    *every* pattern's rows, per-pattern columns confined to their own."""
    models, mtable, _theta, _labels = _multi_state()
    J = _multi_jacobian("numpy")(mtable.x0())
    n_data = [len(m.tt) for m in models]
    blocks = [slice(0, n_data[0]), slice(n_data[0], n_data[0] + n_data[1])]

    paths = list(mtable.free_paths)
    shared = paths.index("phases.0.cell.a")
    assert all(np.linalg.norm(J[b, shared]) > 0 for b in blocks), (
        "the shared cell column must receive contributions from every "
        "pattern — that is what refines it better than one pattern can")

    own = paths.index("pattern.1.phases.0.scale")
    assert np.linalg.norm(J[blocks[0], own]) == 0.0
    assert np.linalg.norm(J[blocks[1], own]) > 0.0


def test_multi_histogram_restraint_rows_sit_below_every_pattern():
    """The restrained state's rows past the data and background: the bond on
    the shared structure once, then each pattern's own zero-shift row, which
    reaches its own zero column and nothing of the other pattern's (WP-1995)."""
    models, mtable, _theta, _labels = _multi_state(kind="restrained")
    J = _multi_jacobian("numpy", kind="restrained")(mtable.x0())
    below = sum(len(m.tt) + m.bkg_penalty.shape[0] if m.bkg_penalty is not None
                else len(m.tt) for m in models)
    assert J.shape[0] == below + 3, "bond once, a zero-shift row per pattern"
    paths = list(mtable.free_paths)
    bond, zero0, zero1 = J[below], J[below + 1], J[below + 2]
    assert bond[paths.index("phases.0.cell.a")] != 0.0
    assert bond[paths.index("phases.0.atoms.B.dof.0")] != 0.0
    for row, h in ((zero0, 0), (zero1, 1)):
        hit = np.flatnonzero(row)
        assert [paths[c] for c in hit] == [f"pattern.{h}.instrument.zero_shift"]


@pytest.mark.parametrize("mode", ("rietveld", "pawley"))
def test_multi_histogram_restraint_rows_carry_the_weight_only_per_pattern(mode):
    """The rows below the data carry ``√w_h`` wherever they are a pattern's own.
    Rietveld: the last three rows are the bond (held once, from pattern 0, no
    weight) and each pattern's zero-shift row (``√w_h``).  Pawley (WP-2104):
    soft restraints are compiled in Rietveld mode only, so the restrained state
    has none, and the rows below the data are each pattern's Pawley-restraint
    stripe, ``√w_h`` as the data are: a joint Pawley fit meets no soft-restraint
    row (Yue's review of #1492, 2026-11-13, item 2)."""
    from rietx.model import rows as row_layout

    models, mtable, theta, _labels = _multi_state(mode, "restrained")
    res_1, jac_1, _ = _multi_closures(models, mtable)
    res_w, jac_w, _ = _multi_closures(models, mtable, weights=[4.0, 9.0])
    if mode == "rietveld":
        scale = np.array([1.0, 2.0, 3.0])
    else:
        sizes = [row_layout.block_sizes(m) for m in models]
        assert all(sz["soft_restraint"] == 0 and sz["pawley_restraint"] > 0
                   for sz in sizes), "Pawley compiles no soft restraint"
        scale = np.concatenate([np.full(sz["pawley_restraint"], w)
                                for sz, w in zip(sizes, (2.0, 3.0), strict=True)])
    n = len(scale)
    np.testing.assert_allclose(res_w(theta)[-n:], scale * res_1(theta)[-n:], rtol=1e-12)
    np.testing.assert_allclose(jac_w(theta)[-n:], scale[:, None] * jac_1(theta)[-n:],
                               rtol=1e-12, atol=1e-300)


def test_the_table_part_of_a_blocked_jacobian_keeps_its_restraint_rows():
    """``_table_part`` drops each pattern's auxiliary (Pawley) columns and
    keeps every row stripe, the restraint stripe included: a blocked Jacobian
    with both an auxiliary block and restraint rows comes back as the dense
    matrix's table columns, entry for entry.  No joint mode has both today
    (soft restraints compile in Rietveld mode only); without ``n_restr`` the
    rebuild refused the block shapes (Yue's round-2 review of #1492, follow-up 3)."""
    from rietx.optimize.blocked import BlockJacobian
    from rietx.optimize.least_squares import _table_part

    rng = np.random.default_rng(11)
    n_table = 4
    # pattern 0: table columns [0, 1, 2] then aux [4, 5]; pattern 1: [0, 3] then aux [6]
    maps = [np.array([0, 1, 2, 4, 5]), np.array([0, 3, 6])]
    n_maps = [3, 2]
    n_data, n_pen, n_restr = [12, 9], [2, 0], [3, 1]
    blocks = [rng.normal(size=(nd + npen + nr, len(cm)))
              for nd, npen, nr, cm in zip(n_data, n_pen, n_restr, maps, strict=True)]
    bj = BlockJacobian(blocks, maps, n_data, n_pen, 7, n_restr=n_restr)

    table = _table_part(bj, n_table, n_maps)
    assert table.n_restr == n_restr
    assert table.shape == (bj.shape[0], n_table)
    np.testing.assert_array_equal(table.toarray(), bj.toarray()[:, :n_table])
    np.testing.assert_array_equal(table.toarray(), _table_part(bj.toarray(), n_table, n_maps))


def test_a_centroid_origin_rides_after_the_soft_restraints_in_one_stripe():
    """A joint fit with a centroid origin and soft restraints (WP-2029 with
    WP-1995): pattern 0's restraint stripe is the shared bond (held once, no
    weight), its own zero-shift row (√w₀) and the origin row, then pattern
    1's zero-shift row (√w₁).  The dense Jacobian is the blocked layout's
    dense twin entry for entry, and those four rows agree with a central
    difference of the residual (Yue's round-4 review of #1492)."""
    from rietx.model import rows as row_layout

    models, mtable, theta, labels = _multi_state("centroid", "restrained")
    weights = _multi_weights("centroid")
    residual, dense, n_data = _multi_closures(models, mtable, weights=weights)
    _, blocked, _ = _multi_closures(models, mtable, weights=weights, layout="blocked")
    r, J, bj = residual(theta), dense(theta), blocked(theta)

    sizes = [row_layout.block_sizes(m) for m in models]
    below = sum(sz["data"] + sz["background_penalty"] for sz in sizes)
    assert [sz["soft_restraint"] for sz in sizes] == [2, 2]
    assert [sz["origin_restraint"] for sz in sizes] == [1, 0]
    assert r.size == J.shape[0] == below + 4, "bond once, a zero row each, one origin row"
    assert bj.n_restr == [3, 1]
    np.testing.assert_array_equal(bj.toarray(), J)

    def reach(row):
        return [labels[c] for c in np.flatnonzero(row)]

    bond, zero0, origin, zero1 = J[below:]
    assert "phases.0.cell.c" in reach(bond)
    assert any(".dof." in p for p in reach(bond))
    assert not any(p.startswith("pattern.") for p in reach(bond))
    assert reach(zero0) == ["pattern.0.instrument.zero_shift"]
    assert reach(zero1) == ["pattern.1.instrument.zero_shift"]
    assert reach(origin) and all(".dof." in p and not p.startswith("pattern.")
                                 for p in reach(origin))
    z0, z1 = (labels.index(f"pattern.{h}.instrument.zero_shift") for h in (0, 1))
    assert zero0[z0] == pytest.approx(np.sqrt(weights[0]) / 0.005, rel=1e-12)
    assert zero1[z1] == pytest.approx(np.sqrt(weights[1]) / 0.005, rel=1e-12)

    fd = np.empty((4, len(theta)))
    for c in range(len(theta)):
        h = FD_STEP * max(1.0, abs(theta[c]))
        tp, tm = theta.copy(), theta.copy()
        tp[c] += h
        tm[c] -= h
        fd[:, c] = (residual(tp)[below:] - residual(tm)[below:]) / (2.0 * h)
    for k, row in enumerate(J[below:]):
        scale = np.max(np.abs(row))
        assert np.max(np.abs(fd[k] - row)) <= 1e-6 * scale, (k, reach(row))


# ----------------------------------------------------------------------
# stage boundaries: the frozen state, regenerated
# ----------------------------------------------------------------------
#: recompile gap at a stage boundary — whole-matrix Frobenius and worst single
#: column, both relative, the Frobenius taken over columns each scaled to unit
#: norm so that no parameter's units weight it (WP-1938: unscaled, the scale's
#: physical column took srm660c's from 4.4e-4 to 2.6e-3 with no column's gap
#: moving).  Scaled, it is srm660c's cell stage 9.4e-4 / 2.6e-3 and the toy
#: Le Bail and Pawley cells 6.0e-5 and 1.8e-4, the last two 1.3e-4 and 3.6e-4
#: unscaled.  Measured at the WP-1112 area-criterion windows
#: (at the pre-1112 ±30·FWHM margins the unscaled gaps read
#: 5.9e-6 / 6.9e-5 — window edges then sat in deep tail, so re-freezing them
#: after a stage's parameter move shifted almost no weight; an edge now
#: carries its share of the stated ≤2 % discarded area, and the recompile
#: gap is honestly larger).  The bars sit ~2×/3× above the worst measured
#: gap and ~5×/1.3× below the gross-discreteness scale (a dropped
#: reflection or a stale window at a moved cell changes columns by 1e-2 and
#: up) — narrower headroom than the fat-window era's 15×, which is the
#: price of windows that no longer bury their edges.
BOUNDARY_FROBENIUS_MAX = 2e-3
BOUNDARY_COLUMN_MAX = 8e-3


def _frozen_signature(model) -> list[tuple]:
    """What a stage freezes: the hkl list, the per-(line, reflection) window
    index ranges, the FCJ quadrature node counts and the March-Dollase orbit
    members.  Nothing in here may move during a least-squares run."""
    return [(cp.reflections.hkl.copy(), cp.win.copy(), cp.fcj_n.copy(),
             None if cp.po_members is None else cp.po_members.copy())
            for cp in model.phases]


def _same_signature(a: list[tuple], b: list[tuple]) -> bool:
    if len(a) != len(b):
        return False
    return all(all((x is None and y is None) or
                   (x is not None and y is not None and np.array_equal(x, y))
                   for x, y in zip(pa, pb, strict=True))
               for pa, pb in zip(a, b, strict=True))


def _stage_boundaries(data, structure, instrument, stages, *, mode="rietveld",
                      table=None):
    """Run a staged plan, reporting what each recompile did to the Jacobian.

    Mirrors ``Refinement._run_stage`` (free the stage's globs, drop structural
    parameters in the whole-pattern modes, recompile with the new free set,
    carry Le Bail/Pawley intensities) and adds one measurement at each stage
    boundary: the previous stage's *frozen* model and the freshly compiled one,
    both differentiated at the same parameter values with the same table, over
    the columns the two stages share.

    The measurement is taken **before** ``lebail_update``: re-partitioning the
    extracted intensities is a deliberately path-dependent step that changes the
    model itself (measured 8.2e-2 on the toy Le Bail cell boundary, 3.2e-1 for
    Pawley), so including it would swamp the quantity under test — the
    regeneration of the frozen discreteness.
    """
    from rietx.refine import _carry_lebail, mode_fixed_path

    if table is None:
        table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    model = None
    prev_free: list[str] = []
    records = []

    for stage in stages:
        table.set_vary(stage.turn_on, True)
        if mode in ("lebail", "pawley"):
            for path in list(table.free_paths):
                if mode_fixed_path(path, mode):
                    table.set_vary([path], False)
        table.apply_to_models(structure, instrument)
        fresh = compile_model(structure, instrument, data, mode=mode,
                              moving_paths=set(table.moving_paths),
                              window_area_tol=WINDOW_AREA_TOL)
        if model is not None and mode in ("lebail", "pawley"):
            _carry_lebail(model, fresh)
        if mode == "pawley":
            fresh.build_pawley_restraint()

        if model is not None:
            J_before = _make_jacobian(model, table)(_theta(model, table))
            J_after = _make_jacobian(fresh, table)(_theta(fresh, table))
            idx = [table.free_paths.index(p) for p in prev_free]
            assert J_before.shape[0] == J_after.shape[0], (
                f"{stage.name}: row count changed across the recompile "
                f"({J_before.shape[0]} → {J_after.shape[0]})")
            B, A = J_before[:, idx], J_after[:, idx]
            per_column = [float(np.linalg.norm(A[:, k] - B[:, k])
                                / np.linalg.norm(A[:, k]))
                          for k in range(len(idx))]
            # each column against its own norm before the whole-matrix one:
            # unscaled, the norm weights columns by their units, and in
            # physical units (WP-1938) a scale's column outweighs the rest
            # 1500-fold, so the matrix gap became that one column's
            norms = np.linalg.norm(A, axis=0)
            live = norms > 0.0
            records.append({
                "stage": stage.name,
                "frobenius": float(np.linalg.norm((A - B)[:, live] / norms[live])
                                   / np.sqrt(np.count_nonzero(live))),
                "worst_column": max(per_column),
                "worst_path": prev_free[int(np.argmax(per_column))],
                # did the recompile actually produce a different frozen state?
                # if not, "continuity" would be a comparison of identical models
                "frozen_state_moved": not _same_signature(
                    _frozen_signature(model), _frozen_signature(fresh)),
            })

        model = fresh
        if mode == "lebail":
            model.lebail_update(table.decode(table.x0()),
                                n_cycles=stage.lebail_cycles, tol=stage.lebail_tol)

        before = _frozen_signature(model)
        outcome = run_least_squares(model, table, max_iter=stage.max_iter)
        assert _same_signature(before, _frozen_signature(model)), (
            f"{stage.name}: the frozen state moved *during* the least-squares "
            "run — the differentiability invariant is broken")
        table.commit(outcome.theta)
        if mode == "lebail":
            model.lebail_update(table.decode(outcome.theta),
                                n_cycles=stage.lebail_cycles, tol=stage.lebail_tol)
        prev_free = list(table.free_paths)
        table.apply_to_models(structure, instrument)

    return records


def _assert_boundaries(records, *, what: str):
    for rec in records:
        assert rec["frobenius"] < BOUNDARY_FROBENIUS_MAX, (
            f"{what} → {rec['stage']}: recompile moved the Jacobian by "
            f"{rec['frobenius']:.3e} (Frobenius, relative)")
        assert rec["worst_column"] < BOUNDARY_COLUMN_MAX, (
            f"{what} → {rec['stage']}: {rec['worst_path']} moved "
            f"{rec['worst_column']:.3e} across the recompile")


def test_stage_boundary_continuity_rietveld():
    """The headline case: three stages of the NIST SRM 660c protocol on real
    lab data.  Freeing scale + background cannot move the frozen state at all,
    so that recompile must be bit-identical; the displacement stage moves the
    specimen 0.08 mm, which does shift windows — and the Jacobian follows
    continuously rather than jumping."""
    from tests.test_acceptance_srm660c import build_srm_inputs

    data, structure, instrument = build_srm_inputs()
    records = _stage_boundaries(data, structure, instrument, [
        Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("disp", ["instrument.geometry.sample_displacement"]),
        Stage("cell", ["phases.*.cell.*"]),
    ])
    assert len(records) == 2
    # scale and background enter neither the reflection list nor the windows:
    # the recompile is the same pure function of the same values
    assert records[0]["frobenius"] == 0.0
    assert not records[0]["frozen_state_moved"]
    # …and the boundary that *did* regenerate the discreteness is the one the
    # bars are about (without this the assertion below would be vacuous)
    assert records[1]["frozen_state_moved"]
    _assert_boundaries(records, what="srm660c/rietveld")


def test_stage_boundary_continuity_with_a_derived_block():
    """The regeneration at a stage boundary, with a rigid body declared (WP-1804).

    The body's atoms are derived rows: the pose stage moves them through the
    block, so the window index ranges the next stage compiles are regenerated
    from positions no row of C carries.  Same bars as the Rietveld case above.
    ``frozen_state_moved`` asserts the last boundary did regenerate something,
    or the continuity bars would compare a model with itself.
    """
    from tests.test_derived_block import _build_block, _toy_pattern

    table, _, structure = _build_block(restraint=True)
    ins = Instrument.debye_scherrer(wavelength=1.5406)
    records = _stage_boundaries(_toy_pattern(), structure, ins, [
        Stage("scale", ["phases.*.scale"], max_iter=2),
        Stage("pose", ["phases.*.rigid_bodies.*.origin.*",
                       "phases.*.rigid_bodies.*.rotation.*"], max_iter=3),
        Stage("cell", ["phases.*.cell.*"], max_iter=3),
        Stage("pose_again", ["phases.*.rigid_bodies.*.origin.*"], max_iter=3),
    ], table=table)
    assert len(records) == 3
    # a scale-only recompile is a pure function of the same values
    assert records[0]["frobenius"] == 0.0
    # the cell stage moved the cell, so the boundary after it regenerates the
    # windows around body atoms whose rows come from the block
    assert records[2]["frozen_state_moved"]
    _assert_boundaries(records, what="toy_body/rietveld")


@pytest.mark.parametrize("mode", ["lebail", "pawley"])
def test_stage_boundary_continuity_whole_pattern(mode):
    """Le Bail and Pawley: same claim, with the extracted intensities carried
    across the boundary so what is measured is the frozen-state regeneration
    and not the re-extraction (see :func:`_stage_boundaries`)."""
    from tests.test_backend_shim import _toy_base

    structure, instrument, pattern = _toy_base(c_near_a=(mode == "pawley"))
    records = _stage_boundaries(pattern, structure, instrument, [
        Stage("bkg", ["instrument.background.*"]),
        Stage("zero", ["instrument.zero_shift"]),
        Stage("cell", ["phases.*.cell.*"]),
    ], mode=mode)
    assert len(records) == 2
    assert records[0]["frobenius"] == 0.0
    assert records[1]["frozen_state_moved"]
    _assert_boundaries(records, what=f"toy/{mode}")


def test_pawley_intensity_columns_are_exact_across_backends():
    """The Pawley aux block is exactly linear in the intensities (−√w·Σ_l w_l·Ω)
    and never finite-differenced, so every fp64 method must agree to round-off
    there — a loose bar on those columns would be hiding something."""
    model, table = _state("toy_pawley")
    assert model.pawley is not None
    theta = _theta(model, table)
    n_table = len(table.free_paths)
    aux_ref = _analytic_jacobian("toy_pawley", model, table)(theta)[:, n_table:]
    assert np.linalg.norm(aux_ref) > 0

    for method in ("fd", "jax", "torch"):
        build, _rel, _cos = METHODS[method]
        aux = build("toy_pawley", model, table)(theta)[:, n_table:]
        err = np.linalg.norm(aux - aux_ref) / np.linalg.norm(aux_ref)
        # central FD of a linear function is exact to round-off scaled by 1/h
        assert err < (1e-6 if method == "fd" else 1e-9), f"{method}: {err:.3e}"

    # the overlap-restraint rows are the constant matrix R itself, in every row
    n_res = model.pawley.restraint.shape[0]
    np.testing.assert_allclose(aux_ref[-n_res:], model.pawley.restraint,
                               rtol=0, atol=1e-12)


# ----------------------------------------------------------------------
# FD_STEP over the columns that take it (WP-2002, B10)
# ----------------------------------------------------------------------
#: a finite-difference column's rel-L2 error against the truth may reach this.
#: A weakly correlated column's esd goes as 1/‖J_c‖, so an error ε moves that
#: esd by about ε, and with a noise-like residual the stopping point by about ε
#: esd: 1e-3 keeps both near a thousandth.
FD_COLUMN_BAR = 1e-3
#: the answer-level bars at a protocol answer: the first-order shift of the
#: stopping point, (JᵀJ)⁻¹·Eᵀr, in esd, and the esd ratio
FD_ANSWER_ESD_BAR = 0.01
FD_ESD_RATIO_BAR = 0.01
#: configs whose every column is exact, so no column takes a finite difference.
#: ``extra_components`` joined when the hump's columns became the closed form
#: (WP-2116): its other columns are a phase scale and background coefficients.
#: ``site_cross_atom`` frees only site columns, every one ``_site_df2``'s
#: since WP-2314 angle 4.  ``pawley_bank`` frees the background and the
#: intensity block.
#: Listed rather than skipped, so a column that falls back to FD here fails.
NO_FD_CONFIGS = frozenset({"extra_components", "site_cross_atom", "pawley_bank"})


def _fd_taken(model, table, theta, monkeypatch):
    """The package's Jacobian, and the columns that take a finite difference:
    those that change when ``FD_STEP`` doubles, which no analytic column can."""
    import rietx.optimize.least_squares as ls

    jac = _jacobian_for(model, table, "numpy")(theta)
    with monkeypatch.context() as mp:
        mp.setattr(ls, "FD_STEP", 2.0 * ls.FD_STEP)
        doubled = _jacobian_for(model, table, "numpy")(theta)
    return jac, [c for c in range(jac.shape[1])
                 if not np.array_equal(jac[:, c], doubled[:, c])]


def _richardson(config, model, table, theta):
    """Central differences at h/2 and h, combined to O(h⁴): (4·D(h/2) − D(h))/3,
    one-sided at a bound as :func:`_central_fd_jacobian` is.  Returns it with
    the same combination at h and 2h, the oracle's own error; D(h) serves both."""
    d = {s: _central_fd_jacobian(config, model, table, scale=s)(theta)
         for s in (0.5, 1.0, 2.0)}
    return (4.0 * d[0.5] - d[1.0]) / 3.0, (4.0 * d[1.0] - d[2.0]) / 3.0


def _column_errors(jac, ref, ref_2h, fd, labels):
    """(error, the oracle's own error there, label) for the worst live FD column;
    the oracle's own error is its value at h against its value at 2h."""
    scale = np.linalg.norm(jac, axis=0).max()
    worst = (0.0, 0.0, None)
    for c in fd:
        n = np.linalg.norm(ref[:, c])
        if n < DEAD_COL_FRAC * scale:
            continue
        err = np.linalg.norm(jac[:, c] - ref[:, c]) / n
        own = np.linalg.norm(ref_2h[:, c] - ref[:, c]) / n
        worst = max(worst, (err + own, own, labels[c]), key=lambda t: t[0])
    return worst


@pytest.mark.parametrize("config", CONFIG_PARAMS)
def test_every_fd_column_meets_a_converged_oracle(config, monkeypatch):
    """``FD_STEP`` = 1e-6 over the domain it claims: every column that takes a
    finite difference (B10, ruled 2026-10-19).

    The peak chain differences per-reflection scalars and the fallback
    differences the whole model, both forward and at
    :func:`~rietx.optimize.least_squares.fd_step`.  Which columns do is read
    off the build, never off a list: a column that changes when ``FD_STEP``
    doubles takes one.  The oracle is Richardson's O(h⁴) combination of the
    central differences at h/2 and h, and its own error (h against 2h) is
    added to the measured one, so the bound holds against the truth.  A
    smaller forward step would not be an oracle: its rounding grows as it
    shrinks (``fd_step``'s docstring).

    Measured on 2026-10-21 (macOS arm64, ``[dev]``): every column but two
    within 2.0e-5 of the oracle, most within 1.3e-6 (the cell).  The two are
    ``extra_peak``'s background-peak centre, 2.3e-4 (the oracle agrees with
    itself to 2.4e-10), and the SRM 660c state's extinction, 2.5e-4 against an
    oracle good to 2.6e-4.  The centre was then the whole-model fallback.
    Since WP-2116 it differences the peak curve alone, at the same step.

    Made to fail on 2026-10-21: ``FD_STEP`` patched to 1e-4 failed 13 of the
    23 configs, ``extra_peak`` among them.
    """
    model, table = _state(config)
    theta = _theta(model, table)
    jac, fd = _fd_taken(model, table, theta, monkeypatch)
    if config in NO_FD_CONFIGS:
        labels = _labels(model, table)
        assert not fd, f"{config}: {[labels[c] for c in fd]} take a finite difference"
        return
    assert fd, f"{config}: no column takes a finite difference"
    ref, ref_2h = _richardson(config, model, table, theta)
    bound, own, label = _column_errors(jac, ref, ref_2h, fd, _labels(model, table))
    assert label is not None, f"{config}: every FD column was dead"
    assert bound <= FD_COLUMN_BAR, (
        f"{config}: {label} within {bound:.2e} of the truth (oracle's own {own:.1e}; "
        f"bar {FD_COLUMN_BAR})")


_PROTOCOLS: dict = {}


def _protocol(family):
    """A family's protocol fit (``tests/test_window_domain.py``'s builders),
    compiled tier on, with its obs/calc/diff figure in ``tests/output/``."""
    if family not in _PROTOCOLS:
        from pathlib import Path

        import matplotlib.pyplot as plt

        import rietx as rx
        from rietx.model import compiled
        from tests.test_window_domain import _build

        was = compiled.set_enabled(True)
        try:
            data, st, ins, plan, kw = _build(family)
            assert ins.source.dispersion is None
            ref = rx.Refinement(st, ins, history=False)
            res = ref.fit(data, plan=plan, telemetry=False, **kw)
        finally:
            compiled.set_enabled(was)
        out = Path(__file__).parent / "output"
        out.mkdir(exist_ok=True)
        res.plot(path=str(out / f"fd_step_{family}.png"))
        plt.close("all")
        _PROTOCOLS[family] = (ref, res)
    return _PROTOCOLS[family]


def _forward_richardson(model, table, theta):
    """The right derivative, the side the package differences on: one-sided
    second-order quotients at h/2 and h, combined to O(h³).  Returns it with
    the same combination at h and 2h, the oracle's own error; the quotient at
    h serves both."""
    from rietx.optimize.least_squares import _fd_typicals as typicals_of

    residual = _make_residual(model, table)
    r0 = residual(theta)
    typ = typicals_of(table)

    def one_sided(c, h):
        t1, t2 = theta.copy(), theta.copy()
        t1[c] += h
        t2[c] += 2.0 * h
        return (-3.0 * r0 + 4.0 * residual(t1) - residual(t2)) / (2.0 * h)

    cols, cols_2h = [], []
    for c in range(len(theta)):
        h = fd_step(theta[c], typ[c])
        q = {s: one_sided(c, s * h) for s in (0.5, 1.0, 2.0)}
        cols.append((4.0 * q[0.5] - q[1.0]) / 3.0)
        cols_2h.append((4.0 * q[1.0] - q[2.0]) / 3.0)
    return np.column_stack(cols), np.column_stack(cols_2h)


#: measured where the protocol answer fails, 2026-10-21 (macOS arm64, [dev])
_FD_ANSWER_FAILS = {
    "lab6": ("the answer holds Gamma_G^2 on the 1e-8 deg^2 floor at the Ka2 line "
             "near 149.7 deg (CONSTRAINT_ACTIVE), where the Gaussian FWHM is curved "
             "on the scale of the floor itself and a step of FD_STEP*|u| moves "
             "Gamma_G^2 by about 0.7 of it: profile.u's column is 2.2e-2 off the "
             "right derivative (oracle's own 4.9e-4), the answer shift 0.018 esd on "
             "profile.y, the esd ratio 0.38 %; left so by WP-1955 task 7, since an "
             "exact column cost a series its restarts"),
    "cpd1a": ("corundum's gauss_size and gauss_strain sit on their bound of 0, where "
              "the package steps by 1e-12 and rounding fills the column: gauss_strain's is "
              "1.5e-2 off the oracle and the oracle 1.6e-2 off itself, while the flat "
              "gauss_size/w direction turns that into 100 esd and an esd ratio of 2 "
              "(no reflection is near the Gamma_G^2 floor: WP-1955, 2026-12-19)"),
}


@pytest.mark.slow
@pytest.mark.parametrize("family", [
    pytest.param(f, marks=([pytest.mark.xfail(strict=True, reason=_FD_ANSWER_FAILS[f])]
                           if f in _FD_ANSWER_FAILS else []))
    for f in ("lab6", "fap", "cpd1a", "nac")])
def test_fd_columns_hold_at_every_protocol_answer(family, monkeypatch):
    """The same bound at four families' protocol answers, and what it does to
    the answer.

    The families are SRM 660c (LaB₆, lab), the GSAS-II FAP tutorial (lab),
    the CPD round robin's cpd-1a (lab, three phases) and 11-BM NAC
    (synchrotron), each under its acceptance protocol with dispersion
    declined.  The oracle is the right derivative, the side the package
    differences on.  At the answer the error E moves the solver's stopping
    point by (JᵀJ)⁻¹·Eᵀr to first order; that is held to 0.01 esd, and each
    esd to 1 % of the oracle's.  FAP and NAC meet all three bars by orders:
    1.8e-6 and 1.0e-6 on the worst column, 3.3e-5 and 8.2e-6 esd, esd ratios
    2.8e-6 and 1.1e-6.

    SRM 660c fails where a reflection sits near the Γ_G² floor
    (``caglioti._MIN_GAMMA_G2``), which its answer reaches at the high-angle
    end, and cpd-1a where two widths sit on their bound of 0.  WP-1955 task 7
    built the exact column and did not ship it (Yue, 2026-12-22).  No step
    fixes SRM 660c's: at 1e-8 its column error falls
    to 2.1e-4, but a polish from its answer at 1e-8 or at 5e-7 stops 1.2
    plain esd away on ``profile.u`` with χ² 0.25 % higher, as a floor of
    1e-10 does, while ×2 on the step moves it 0.2 esd and ×1.01 on the
    floor 2e-4 esd.  The answer at that face is not set by the step.

    Made to fail on 2026-10-21: ``FD_STEP`` patched to 1e-4 failed FAP and
    NAC.
    """
    from rietx.optimize.statistics import normal_covariance

    ref, _res = _protocol(family)
    model = ref._model
    _result, table, theta, _se, _corr = ref._answer_covariance[:5]
    theta = np.asarray(theta, dtype=np.float64)
    jac, fd = _fd_taken(model, table, theta, monkeypatch)
    oracle, oracle_2h = _forward_richardson(model, table, theta)
    bound, own, label = _column_errors(jac, oracle, oracle_2h, fd,
                                       list(table.free_paths))
    r = _make_residual(model, table)(theta)
    cov_o, chi2 = normal_covariance(oracle, r, len(theta))
    cov_p, _ = normal_covariance(jac, r, len(theta))
    measured = np.diag(cov_o) > 0.0
    esd = np.sqrt(np.diag(cov_o)[measured])
    shift = ((cov_o / chi2) @ ((jac - oracle).T @ r))[measured] / esd
    ratio = np.sqrt(np.diag(cov_p)[measured] / np.diag(cov_o)[measured]) - 1.0
    paths = [p for p, m in zip(table.free_paths, measured, strict=True) if m]
    k, j = int(np.argmax(np.abs(shift))), int(np.argmax(np.abs(ratio)))
    assert (bound <= FD_COLUMN_BAR and abs(shift[k]) <= FD_ANSWER_ESD_BAR
            and abs(ratio[j]) <= FD_ESD_RATIO_BAR), (
        f"{family}: {label} within {bound:.2e} of the right derivative (oracle's own "
        f"{own:.1e}); answer shift {abs(shift[k]):.2e} esd on {paths[k]}; esd ratio "
        f"{abs(ratio[j]):.2e} on {paths[j]}")
