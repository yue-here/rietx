"""WP-1327: the analytic moment Jacobian, held to exact oracles.

Almost everything here is **synthetic** — one or two Mn sites on a small
orthorhombic or tetragonal cell, neutron CW, patterns from rietx's own
forward model — so nothing about a real specimen is asserted.  The
exception is ``REAL_STATES``: the vendored LaMnO₃ 50 K pattern under its two
candidate groups, where the columns are asked against real counts and σ
(a derivative's correctness, still not a claim about the specimen).

**What is new.**  ``_make_jacobian`` used to send every ``…moment.dof<k>``
column to the peak-chain finite difference, which re-runs ``phase_peaks`` at
a perturbed θ.  ``_moment_column`` now builds a **modulus** column from
``scattering.d_magnetic_f2_d_dofs`` (∂|F_⊥|² = 2·Re[(P·F)ᴴ·∂F], with ∂F the
forward orbit sum of one atom at ∂m/∂d) chained through the same intensity
factors as the coordinate columns.  The derivation is in the WP-1327
PR #1206's description (and, once written, the WP-1327 handover).

**Angles are dispatched too, except on the symmetry floor** (issue #1404).
The derivative covers them (the same function returns their rows), and
``_make_jacobian`` claims every moment column, angles included;
``test_a_dispatched_angle_column_meets_the_exact_oracle`` pins the
dispatched column on synthetic and real data.  An exact angle column is
zero at a direction the symmetry fixes, and a solver cannot leave such a
direction where it is a maximum, so at a build where the angle column is at
most ``MOMENT_DIRECTION_SUPPORT`` of its site's modulus column it takes the
forward difference instead (``_moment_angle_on_floor``).
``test_an_angle_column_on_the_floor_takes_the_forward_difference`` pins
both halves of that rule at the frame fixture's symmetric start.

**Why the oracle is exact, not a forward difference.**  F is linear in every
moment, the moment is linear in the modulus and in (cos α, sin α) for each
angle α, and with extinction off y is linear in |F_⊥|².  So a residual
column is a quadratic in a modulus — whose *central* difference is exact at
any step — and a trigonometric polynomial of degree two in an angle, whose
central difference at step h is Σ_ν a_ν·sin(νh)/(νh), ν = 1, 2: two steps
solve for both harmonics exactly.  An FD comparison only bounds the
truncation it shares (root CLAUDE.md, the branch-oracle rule; WP-1121), so
the bars below sit at roundoff, measured, with the measured value beside
each.

**Positive arms.**  A doubled ∂m/∂μ, a sign-flipped ∂m/∂angle and a
projection taken along the wrong axis must each fail the oracle bar, and the
replaced peak-chain column must too — a bar that cannot fail would certify
anything.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import WINDOW_AREA_TOL, compile_model
from rietx.optimize import least_squares as lsq
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.vector import VAR_PREFIX, AffineTie, ParameterTable
from rietx.schemas.common import Parameter as P
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.structure import Atom, Cell, MagneticSymmetry, Moment, Phase
from tests.test_cross_backend import _central_fd_jacobian

LAMBDA = 2.4
PLANE = ("x,y,z,+1", "x,y,-z,-1")      # {1, m_z'}: the moment lies in ab, n = 2
ANY = ("x,y,z,+1",)                     # {1}: any direction, n = 3

#: the exact-oracle bar on a moment column, relative L2.  Measured
#: 2026-10-28 (darwin/arm64, [dev,jax]) at 2.6e-14 worst over the eleven
#: moment columns of the five exact states (roundoff of a residual
#: differenced at h = 0.05 and 0.1); ~10× margin.  The planted errors below
#: land at ≥ 7e-2, eleven decades above it.
ORACLE_BAR = 3e-13
#: the bar against the package's own central differences (the cross-backend
#: matrix's ``fd`` opinion, O(h²) truncation) on an **analytic** column.
#: Measured worst 1.4e-9 on the synthetic states (an angle of
#: ``extinction_live``), ~10× margin; 4.6e-9 on LaMnO₃ (2026-11-04,
#: darwin/arm64, the Pnma azimuth), only ~4× — that error is the central
#: difference's own O(h²) truncation, not the analytic column's, so a real
#: state failing here first asks whether the reference's step is too coarse.
CENTRAL_FD_BAR = 2e-8
#: the exact-oracle bar on the real LaMnO₃ states (``REAL_STATES``).  Measured
#: 2026-11-04 (darwin/arm64, [dev,jax]) at 1.1e-13 worst, the Pnma azimuth,
#: whose column is the smallest; ~10× margin.  The peak chain sits at ≥ 7e-8.
REAL_ORACLE_BAR = 1e-12


def _atom(label, species, xyz, biso, moment=None):
    return Atom(label=label, species=species, x=P(value=xyz[0]),
                y=P(value=xyz[1]), z=P(value=xyz[2]), occ=P(value=1.0),
                biso=P(value=biso, unit="A^2"), moment=moment)


def _ortho(moments, operations, *, extinction=0.0) -> Phase:
    """Pmmm with Mn on the origin and, given two moments, on (½, 0, 0).

    Both sites have site symmetry mmm, so one image each; the declared
    magnetic group decides the allowed subspace (``PLANE``: ab, ``ANY``: all).
    """
    sites = [(0.0, 0.0, 0.0), (0.5, 0.0, 0.0)]
    atoms = [_atom(f"Mn{i + 1}", "Mn", sites[i], 0.3,
                   Moment.from_values(m, "Mn2+", vary=True))
             for i, m in enumerate(moments)]
    atoms.append(_atom("O", "O", (0.5, 0.5, 0.5), 0.4))
    phase = Phase(name="ortho", space_group="P m m m",
                  cell=Cell(a=P(value=4.0), b=P(value=4.4), c=P(value=5.0),
                            alpha=P(value=90.0), beta=P(value=90.0),
                            gamma=P(value=90.0)),
                  scale=P(value=0.05, min=0.0),
                  atoms=atoms,
                  magnetic_symmetry=MagneticSymmetry(operations=list(operations)))
    if extinction:
        phase.extinction = extinction
    return phase


def _mnf2_width(*, extinction=0.0) -> Phase:
    """MnF₂ with both magnetic widths on: the split draw (WP-1343)."""
    from tests.test_magnetic_width import _mnf2

    phase = _mnf2(size=0.20, strain=0.08)
    phase.scale.value = 0.05
    if extinction:
        phase.extinction = extinction
    return phase


def _build(phase, free, *, ties=(), variables=()):
    structure = rx.Structure(phases=[phase])
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.profile.x.value = 0.04
    ins.background = BackgroundChebyshev.with_terms(2)
    ins.background.coefficients[0].value = 20.0
    grid = np.arange(8.0, 140.0, 0.05)
    empty = rx.PatternData(two_theta=grid.tolist(),
                           intensity=np.zeros_like(grid).tolist())
    sim = compile_model(structure, ins, empty, mode="rietveld",
                        window_area_tol=WINDOW_AREA_TOL)
    sim_table = ParameterTable(structure, ins)
    y = np.asarray(sim.evaluate(sim_table.decode(sim_table.x0())))
    # off the expansion point, so the residual is not zero and no column is
    # dead by construction
    pattern = rx.PatternData(two_theta=sim.tt.tolist(),
                             intensity=(y * 1.03 + 2.0).tolist())
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for name, value in variables:
        table.add_parameter(f"{VAR_PREFIX}{name}", value, vary=True)
    for path, tie in ties:
        table.set_tie(path, tie)
    table.refresh_ties()
    for path in free:
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, pattern, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          window_area_tol=WINDOW_AREA_TOL)
    return model, table


M0 = "phases.0.atoms.Mn1.moment"
M1 = "phases.0.atoms.Mn2.moment"


def _state(name):
    """The configurations, one per parameterisation and per reach shape."""
    if name == "n1_mnf2":
        from tests.test_magnetic import _mnf2

        phase = _mnf2(biso=0.4)
        phase.scale.value = 0.05
        return _build(phase, ["phases.0.atoms.Mn.moment.dof0", "phases.0.scale",
                              "instrument.background.c0"])
    if name == "n2_plane":
        return _build(_ortho([(2.0, 1.0, 0.0)], PLANE),
                      [f"{M0}.dof0", f"{M0}.dof1", "phases.0.scale"])
    if name == "n3_any":
        return _build(_ortho([(2.0, 1.0, 0.7)], ANY),
                      [f"{M0}.dof0", f"{M0}.dof1", f"{M0}.dof2",
                       "phases.0.cell.a"])
    if name == "two_sites_tied":
        # site 1's modulus follows site 0's (−0.8, + 0.3) **and** a named
        # variable MU (0.5), so a variable drives a modulus beside the own
        # column that reaches it; a second variable drives both azimuths at 1
        return _build(_ortho([(2.0, 1.0, 0.0), (-1.0, 1.5, 0.0)], PLANE),
                      [f"{M0}.dof0"],
                      ties=[(f"{M1}.dof0",
                             AffineTie(terms=((f"{M0}.dof0", -0.8),
                                              (f"{VAR_PREFIX}MU", 0.5)),
                                       const=0.3)),
                            (f"{M0}.dof1", AffineTie.identity(f"{VAR_PREFIX}PHI")),
                            (f"{M1}.dof1", AffineTie.identity(f"{VAR_PREFIX}PHI"))],
                      variables=[("PHI", 0.7), ("MU", 0.4)])
    if name == "extinction_live":
        return _build(_ortho([(2.0, 1.0, 0.7)], ANY, extinction=0.8),
                      [f"{M0}.dof0", f"{M0}.dof1", f"{M0}.dof2",
                       "phases.0.extinction"])
    if name == "split":
        return _build(_mnf2_width(), ["phases.0.atoms.Mn.moment.dof0", "phases.0.magnetic_lor_size",
                                      "phases.0.scale"])
    if name == "split_extinction_live":
        return _build(_mnf2_width(extinction=0.8),
                      ["phases.0.atoms.Mn.moment.dof0", "phases.0.extinction", "phases.0.scale"])
    if name.startswith("lamno3_"):
        return _lamno3(name.removeprefix("lamno3_"))
    raise KeyError(name)


#: the real-data states: LaMnO₃ at 50 K (BT-1, the GSAS-II tutorial
#: ``Magnetic-I``, vendored by WP-1327) under each group the tutorial
#: compares, with the Mn moment seeded off every direction either group fixes
#: so neither angle column is zero by symmetry
LAMNO3_SEEDS = {"62.448": (1.0, 0.4, 1.0), "62.441": (0.5, 0.4, 2.0)}


def _lamno3(bns):
    """The vendored pattern and CIF, the suite's instrument and limits, and
    Mn2's moment free in all three DOFs beside the scale and one background
    term.  Not fitted: the columns are asked at the tutorial's structure,
    against the real counts and their σ, which is what makes it a real
    fixture rather than a fourth synthetic one."""
    from rietx.crystallography.cif import structure_from_cif
    from tests.test_acceptance_magnetic_lamno3 import (
        CONTAMINANT,
        DATA,
        LIMITS,
        _instrument,
    )

    data = rx.read_pattern(DATA / "gsas2_bt1_lamno3_50K.gsas")
    data = data.model_copy(update={"excluded_regions": [CONTAMINANT]})
    structure = structure_from_cif(DATA / "gsas2_bt1_lamno3.cif")
    structure.phases[0].magnetic_symmetry = bns
    mn = structure.phases[0].atoms[1]
    assert mn.label == "Mn2"
    mn.moment = Moment.from_values(LAMNO3_SEEDS[bns], "Mn3+", vary=True)
    structure = rx.Structure.model_validate(structure.model_dump())
    ins = _instrument()
    table = ParameterTable(structure, ins)
    table.set_vary(["*"], False)
    for path in (f"{M1}.dof0", f"{M1}.dof1", f"{M1}.dof2", "phases.0.scale",
                 "instrument.background.c0"):
        assert table.set_vary([path], True), path
    table.apply_to_models(structure, ins)
    model = compile_model(structure, ins, data, mode="rietveld",
                          moving_paths=set(table.moving_paths),
                          two_theta_limits=LIMITS)
    return model, table


#: states where y is linear in |F_⊥|², so the oracle below is exact
EXACT_STATES = ["n1_mnf2", "n2_plane", "n3_any", "two_sites_tied", "split"]
ALL_STATES = [*EXACT_STATES, "extinction_live", "split_extinction_live"]
REAL_STATES = [f"lamno3_{bns}" for bns in LAMNO3_SEEDS]
#: every state with a free moment angle where the oracle is exact
ANGLE_EXACT_STATES = ["n2_plane", "n3_any", "two_sites_tied", *REAL_STATES]


def _moment_columns(table):
    """The free columns that move moment DOFs: ``(index, kind, reach)``, kind
    ``"modulus"`` or ``"angle"`` — read off what the column reaches."""
    out = []
    extras = lsq._column_extras(table)
    for c, path in enumerate(table.free_paths):
        doms = [q for q in [path, *extras[c]] if lsq._MOMENT_PATH.match(q)]
        if not doms:
            continue
        kind = "modulus" if all(q.endswith(".dof0") for q in doms) else "angle"
        out.append((c, kind, doms))
    return out


def _built_column(model, table, theta, c, reach):
    """The residual column ``_moment_column`` builds, bypassing the dispatch —
    how the angle columns, which the dispatch declines, are held to the
    oracle.  Zero below the data rows, which a moment cannot reach."""
    values = table.decode(theta)
    bases = model.derivative_bases(values, None, axial_derivs=False,
                                   profile_derivs=False)
    col = np.zeros(len(_make_residual(model, table)(theta)))
    col[:len(model.tt)] = -(1.0 / model.sigma) * lsq._moment_column(
        model, table, bases, values, c, 0, reach,
        model.moment_f2_grads(0, values), table.local_jacobian(theta).tocsc())
    return col


def _sinc(x):
    return np.sin(x) / x


def _oracle_column(residual, theta, c, kind, h=0.05):
    """The exact derivative of the residual along θ_c (module docstring)."""
    def central(step):
        tp, tm = theta.copy(), theta.copy()
        tp[c] += step
        tm[c] -= step
        return (residual(tp) - residual(tm)) / (2.0 * step)

    if kind == "modulus":
        return central(h)
    d1, d2 = central(h), central(2.0 * h)
    # D(h) = a·sinc(h) + b·sinc(2h);  D(2h) = a·sinc(2h) + b·sinc(4h)
    m = np.array([[_sinc(h), _sinc(2 * h)], [_sinc(2 * h), _sinc(4 * h)]])
    a, b = np.linalg.solve(m, np.vstack([d1, d2]))
    return a + b


def _rel(a, b):
    return float(np.linalg.norm(a - b) / max(np.linalg.norm(a), np.linalg.norm(b)))


_CACHE: dict[str, tuple] = {}


def _cached(name):
    if name not in _CACHE:
        _CACHE[name] = _state(name)
    return _CACHE[name]


def _oracle_errors(name):
    """``(path, kind, error)`` of every built moment column against the oracle."""
    model, table = _cached(name)
    theta = table.x0()
    residual = _make_residual(model, table)
    return [(table.free_paths[c], kind,
             _rel(_oracle_column(residual, theta, c, kind),
                  _built_column(model, table, theta, c, reach)))
            for c, kind, reach in _moment_columns(table)]


# ======================================================== the branch is taken

@pytest.mark.parametrize("name", [*ALL_STATES, *REAL_STATES])
def test_the_dispatch_takes_the_branch_exactly_where_it_claims(name, monkeypatch):
    """Which columns the analytic branch claims, asserted — not inferred
    from agreement, which a peak-chain column would also give: every moment
    column of a supported phase, angles included, and nothing on a split
    draw with live extinction.  And a claimed column *is* the built one:
    no state here starts an angle on the symmetry floor, which the spy on
    the floor test asserts rather than assumes."""
    model, table = _cached(name)
    floor = []
    real_floor = lsq._moment_angle_on_floor

    def floor_spy(column_norm, modulus_norm):
        hit = real_floor(column_norm, modulus_norm)
        floor.append(hit)
        return hit

    monkeypatch.setattr(lsq, "_moment_angle_on_floor", floor_spy)
    supported = model.moment_grad_supported(0)
    assert supported is (name != "split_extinction_live")
    if name.startswith("split"):
        assert model.mag_split(0)
    taken = []
    real = lsq._moment_column

    def spy(*args, **kwargs):
        taken.append(args[4])
        return real(*args, **kwargs)

    lsq._moment_column = spy
    try:
        J = _make_jacobian(model, table)(table.x0())
    finally:
        lsq._moment_column = real
    cols = _moment_columns(table)
    want = [c for c, _kind, _ in cols] if supported else []
    assert sorted(taken) == want, (taken, want)
    n_angles = sum(kind == "angle" for c, kind, _ in cols if c in want)
    assert floor == [False] * n_angles, floor
    for c, _kind, reach in cols:
        if c in want:
            np.testing.assert_array_equal(
                J[:, c], _built_column(model, table, table.x0(), c, reach))


# ======================================================== the exact oracle

@pytest.mark.parametrize("name", EXACT_STATES)
def test_every_moment_column_meets_the_exact_oracle(name):
    errs = _oracle_errors(name)
    assert errs, "no moment column in the state — the test would prove nothing"
    print(f"{name}: " + ", ".join(f"{p.rsplit('.', 1)[-1]} {e:.1e}" for p, _, e in errs))
    for path, kind, err in errs:
        assert err < ORACLE_BAR, (path, kind, err)


def test_the_replaced_peak_chain_column_fails_the_same_oracle():
    """The point of the branch, measured, and the oracle's positive arm: the
    forward-difference peak-chain column carries O(h) truncation the oracle
    sees, measured 5.0e-7 (modulus) and 7.5e-7 (azimuth)."""
    model, table = _cached("n2_plane")
    theta = table.x0()
    residual = _make_residual(model, table)
    model.moment_grad_supported = lambda ip: False      # the pre-branch dispatch
    try:
        old = _make_jacobian(model, table)(theta)
    finally:
        del model.moment_grad_supported
    for c, kind, reach in _moment_columns(table):
        truth = _oracle_column(residual, theta, c, kind)
        e_new = _rel(truth, _built_column(model, table, theta, c, reach))
        e_old = _rel(truth, old[:, c])
        print(f"{table.free_paths[c]}: built {e_new:.1e}, peak chain {e_old:.1e}")
        assert e_new < ORACLE_BAR
        assert e_old > 1e3 * ORACLE_BAR


# ======================================================== the dispatched angle

def _angle_columns(table):
    return [(c, reach) for c, kind, reach in _moment_columns(table)
            if kind == "angle"]


@pytest.mark.parametrize("name", ANGLE_EXACT_STATES)
def test_a_dispatched_angle_column_meets_the_exact_oracle(name):
    """The analytic angle branch, pinned where it is dispatched: every angle
    column of ``_make_jacobian`` meets the exact oracle, on the synthetic
    states and on the two real LaMnO₃ ones.

    The bar is the one the *peak chain* cannot meet, so this test fails the
    moment the branch stops claiming an angle (the pre-branch dispatch,
    ``moment_grad_supported`` forced off and asserted below as the positive
    arm, sits at ≥ 7e-8 on every column here).
    Measured worst (darwin/arm64, ``[dev,jax]``, 2026-11-04): 2.6e-14 on the
    synthetic states, 1.1e-13 on LaMnO₃ (the Pnma azimuth, the smallest
    column); the real-data bar is ``REAL_ORACLE_BAR``, ~10× that.
    """
    model, table = _cached(name)
    theta = table.x0()
    residual = _make_residual(model, table)
    cols = _angle_columns(table)
    assert cols, "no free moment angle in the state — the test would prove nothing"
    bar = REAL_ORACLE_BAR if name in REAL_STATES else ORACLE_BAR
    J_on = _make_jacobian(model, table)(theta)
    model.moment_grad_supported = lambda ip: False      # the pre-branch dispatch
    try:
        J_off = _make_jacobian(model, table)(theta)
    finally:
        del model.moment_grad_supported
    for c, _reach in cols:
        truth = _oracle_column(residual, theta, c, "angle")
        e_on, e_off = _rel(truth, J_on[:, c]), _rel(truth, J_off[:, c])
        print(f"{name} {table.free_paths[c]}: dispatched {e_on:.1e}, "
              f"pre-branch (peak chain) {e_off:.1e}")
        assert e_on < bar, (table.free_paths[c], e_on)
        assert e_off > 1e3 * bar, (table.free_paths[c], e_off)
    # the rows below the data, which a moment reaches nowhere, are untouched
    np.testing.assert_array_equal(J_on[len(model.tt):], J_off[len(model.tt):])


@pytest.mark.parametrize("name", ["extinction_live", *REAL_STATES])
def test_a_dispatched_angle_column_meets_central_differences(name):
    """The dispatched angle column against the cross-backend matrix's ``fd``
    opinion: the check where the exact oracle is not exact (live extinction)
    and a second, independent one on the real data.  Measured worst
    (darwin/arm64, ``[dev,jax]``, 2026-11-04): 1.4e-9 on ``extinction_live``,
    4.6e-9 on LaMnO₃ (the Pnma azimuth), under ``CENTRAL_FD_BAR``.  This is
    the matrix's O(h²) opinion, not the exact oracle above, so its bar is
    the looser one."""
    model, table = _cached(name)
    theta = table.x0()
    fd = _central_fd_jacobian(name, model, table)(theta)
    J_on = _make_jacobian(model, table)(theta)
    cols = _angle_columns(table)
    assert cols
    for c, _reach in cols:
        err = _rel(fd[:, c], J_on[:, c])
        print(f"{name} {table.free_paths[c]}: dispatched vs central {err:.1e}")
        assert err < CENTRAL_FD_BAR, (table.free_paths[c], err)


@pytest.mark.parametrize("name", ALL_STATES)
def test_every_built_column_meets_central_differences(name):
    """Against the cross-backend matrix's ``fd`` opinion — the check on the
    two extinction states, where the oracle is not exact.  On the split
    draw with live extinction the dispatch declines the branch, and the
    built column is still right: the declined case is a cross-component
    extinction term nobody needs, not an error."""
    model, table = _cached(name)
    theta = table.x0()
    fd = _central_fd_jacobian(name, model, table)(theta)
    if name == "split_extinction_live":
        pytest.skip("the built column omits the cross-component extinction "
                    "term on purpose; the dispatch declines this state")
    for c, kind, reach in _moment_columns(table):
        err = _rel(fd[:, c], _built_column(model, table, theta, c, reach))
        assert err < CENTRAL_FD_BAR, (table.free_paths[c], kind, err)


# ======================================================== positive arms

def _planted(kind):
    """A deliberately wrong ``d_moment_d_dofs``, by name."""
    from rietx.crystallography.magnetic import moments as mom

    real_dm = mom.d_moment_d_dofs

    def bad(frame, dofs):
        out = real_dm(frame, dofs).copy()
        if kind == "modulus_factor":
            out[0] *= 2.0
        else:
            out[1:] *= -1.0
        return out
    return mom, "d_moment_d_dofs", bad


@pytest.mark.parametrize("kind,name", [("modulus_factor", "n2_plane"),
                                       ("angle_sign", "n2_plane"),
                                       ("angle_sign", "n3_any"),
                                       ("modulus_factor", "two_sites_tied")])
def test_a_planted_error_fails_the_oracle(kind, name, monkeypatch):
    module, attr, bad = _planted(kind)
    monkeypatch.setattr(module, attr, bad)
    hit = [(p, e) for p, k, e in _oracle_errors(name)
           if (k == "modulus") == (kind == "modulus_factor")]
    assert hit
    for path, err in hit:
        print(f"planted {kind} on {path}: rel-L2 {err:.2e}")
        assert err > 1e3 * ORACLE_BAR, (path, err)


def test_a_wrong_projection_fails_the_oracle(monkeypatch):
    """The perpendicular projection is the step easiest to get subtly wrong
    (it is the only place Q enters the derivative).  Project along the Q̂ of a
    cell with its axes permuted — a plausible frame mix-up — in the
    derivative alone, leaving the forward model the oracle differentiates
    untouched, and the oracle must see it."""
    from rietx.crystallography.magnetic import scattering as sc

    real = sc.d_magnetic_f2_d_dofs
    orig = sc.reciprocal_cartesian_basis

    def misprojected(*args):
        sc.reciprocal_cartesian_basis = (
            lambda cell: orig((cell[1], cell[2], cell[0], *cell[3:])))
        try:
            return real(*args)
        finally:
            sc.reciprocal_cartesian_basis = orig

    monkeypatch.setattr("rietx.model.forward.d_magnetic_f2_d_dofs", misprojected)
    errs = [e for _p, _k, e in _oracle_errors("n3_any")]
    print("wrong projection:", [f"{e:.2e}" for e in errs])
    assert max(errs) > 1e3 * ORACLE_BAR, errs


# ======================================================== the symmetry floor

def _frame_azimuth_state():
    """``test_magnetic_moment_frame``'s fixture at its symmetric start."""
    import tests.test_magnetic_moment_frame as T

    instrument = rx.Instrument.constant_wavelength_neutron(2.4, fwhm_deg=0.25)
    data, scale = T._simulate(instrument, seed=7)
    structure = rx.Structure(phases=[T._phase(101.0, scale=scale)])
    table = ParameterTable(structure, instrument)
    table.set_vary(["*"], False)
    table.set_vary(T.BASE + T.MOMENT, True)
    model = compile_model(structure, instrument, data,
                          moving_paths=set(table.moving_paths))
    free = table.free_paths
    base = "phases.0.atoms.Mn.moment"
    return model, table, free.index(f"{base}.dof2"), free.index(f"{base}.dof0")


def test_an_angle_column_on_the_floor_takes_the_forward_difference(monkeypatch):
    """The rule ruled on issue #1404, both halves, at one fixture.

    ``test_magnetic_moment_frame``'s fixture (P 1 2/m 1, n = 3, the moment
    seeded at its truth (2.5, 0, 2.5), so the azimuth starts at exactly 0,
    a direction the b-axis mirror makes the pattern even about).  There the
    exact azimuth column is round-off, measured 2.3e-16 of the modulus
    column, so a solver handed it has nothing to move the azimuth with,
    while the forward difference reads ½·r″·h, measured 7.6e-7 of it, and
    walks off.  With the exact column dispatched there (measured 2026-10-28
    on darwin/arm64), that file's fits from β₀ = 101.1° and 103.0° stopped
    at φ = 0 with χ² 10.9 and 3.7 above the minima at φ = ±0.047; on
    linux/x86-64 the round-off column walked off unaided, so the stall is
    the platform's and the rule exists because it can happen.

    So at the symmetric start the dispatched column **is** the forward
    difference the pre-branch dispatch builds, bit for bit; with the
    fallback removed it is the exact zero column (the arm that fails).
    And 1e-4 rad off the direction the column is above the floor (measured
    1.5e-4 of the modulus column, 150× the floor; the column grows linearly
    off the direction, so the band it substitutes in is ±6.5e-7 rad here)
    and meets the exact oracle, so the substitution is confined to the point
    the symmetry fixes.  That error is taken against the modulus column, the
    scale the floor is defined on: against its own small column the oracle's
    round-off reads 6.6e-11 (2026-11-20, darwin/arm64), while against the
    modulus column it is 1.0e-14, constant from 1e-6 to 1e-2 rad off, and the
    forward difference there sits at 7.6e-7.
    """
    model, table, azimuth, modulus = _frame_azimuth_state()
    theta = table.x0()
    assert abs(theta[azimuth]) < 1e-15        # 0 up to the frame's rounding
    cols = {c: reach for c, _k, reach in _moment_columns(table)}
    built = _built_column(model, table, theta, azimuth, cols[azimuth])
    norm = np.linalg.norm(_built_column(model, table, theta, modulus,
                                        cols[modulus]))
    model.moment_grad_supported = lambda ip: False      # the pre-branch dispatch
    try:
        fd = _make_jacobian(model, table)(theta)[:, azimuth]
    finally:
        del model.moment_grad_supported
    dispatched = _make_jacobian(model, table)(theta)[:, azimuth]
    print(f"azimuth/modulus: exact {np.linalg.norm(built) / norm:.1e}, "
          f"forward difference {np.linalg.norm(fd) / norm:.1e}")
    assert np.linalg.norm(built) < 1e-13 * norm
    assert np.linalg.norm(fd) > 1e-9 * norm
    np.testing.assert_array_equal(dispatched, fd)
    # the fallback removed: the branch hands the solver the exact zero column
    monkeypatch.setattr(lsq, "_moment_angle_on_floor", lambda *a: False)
    bare = _make_jacobian(model, table)(theta)[:, azimuth]
    np.testing.assert_array_equal(bare[:len(model.tt)], built[:len(model.tt)])
    monkeypatch.undo()
    # 1e-4 rad off the direction: exact, far above the floor
    off = theta.copy()
    off[azimuth] += 1e-4
    truth = _oracle_column(_make_residual(model, table), off, azimuth, "angle")
    col = _make_jacobian(model, table)(off)[:, azimuth]
    model.moment_grad_supported = lambda ip: False
    try:
        fd_off = _make_jacobian(model, table)(off)[:, azimuth]
    finally:
        del model.moment_grad_supported
    err = np.linalg.norm(truth - col) / norm
    err_fd = np.linalg.norm(truth - fd_off) / norm
    ratio = np.linalg.norm(col) / norm
    print(f"1e-4 rad off: exact {err:.1e}, forward difference {err_fd:.1e} "
          f"of the modulus column; azimuth/modulus {ratio:.1e}")
    assert err < ORACLE_BAR, err
    assert err_fd > 1e3 * ORACLE_BAR, err_fd
    assert ratio > 1e2 * lsq.MOMENT_DIRECTION_SUPPORT, ratio


# ======================================================== a whole fit

def _fit_arm(analytic: bool):
    """A noisy synthetic fit of a determinable in-plane moment, two sites,
    with the moment columns built analytically or by the pre-branch peak
    chain (``moment_grad_supported`` forced off, the dispatch's only gate)."""
    from rietx.model.forward import CompiledModel

    truth = _ortho([(2.0, 1.0, 0.0), (-1.0, 1.5, 0.0)], PLANE)
    start = _ortho([(1.6, 1.3, 0.0), (-0.7, 1.8, 0.0)], PLANE)
    ins = rx.Instrument.constant_wavelength_neutron(LAMBDA)
    ins.profile.u.value, ins.profile.w.value = 0.05, 0.03
    ins.profile.x.value = 0.04
    tt = np.arange(8.0, 140.0, 0.05)
    s = rx.Structure(phases=[truth])
    sim = compile_model(s, ins, rx.PatternData(two_theta=tt.tolist(),
                                               intensity=np.zeros_like(tt).tolist()))
    t = ParameterTable(s, ins)
    y = np.asarray(sim.evaluate(t.decode(t.x0()))) + 50.0
    y = y + np.random.default_rng(1327).normal(size=y.size) * np.sqrt(y)
    real = CompiledModel.moment_grad_supported
    if not analytic:
        CompiledModel.moment_grad_supported = lambda self, ip: False
    try:
        ref = rx.Refinement(rx.Structure(phases=[start]), ins, history=False)
        result = ref.fit(
            rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist()),
            plan=rx.RefinementPlan(stages=[
                rx.Stage("scale", ["phases.*.scale", "instrument.background.c*"]),
                rx.Stage("moment", ["phases.*.scale", "instrument.background.c*",
                                    "phases.*.atoms.*.moment.dof*"])]))
    finally:
        CompiledModel.moment_grad_supported = real
    return result


def test_a_fit_reaches_the_same_minimum_and_esds_either_way():
    """Not bit-identical, and not expected to be: the peak chain's column
    carries its forward difference's O(h) truncation (5e-7 of the column,
    measured above), which moves the solver's steps and therefore where it
    stops inside its tolerance.  What must agree is what the data decides —
    χ², the values on the scale of their esds, and the esds.

    Since the angle columns joined the branch (issue #1404) the analytic arm
    builds all four moment columns exactly, the moduli and the angles.
    Measured on two platforms (Python 3.12), χ² / values / esds:

    * darwin/arm64, 2026-11-20: 4.3e-16 relative, 4.0e-9 esd, 2.3e-6 relative;
    * linux/x86-64 (numpy 2.5.3), 2026-11-20: 2.1e-16 relative, 1.5e-9 esd,
      2.3e-6 relative.

    The esds agree across platforms to the two digits printed, so the esd bar
    sits at 10× the larger; the values differ by 3× between platforms and both
    are four decades under their bar.  (With the moduli alone exact, before
    #1404: 1.0e-9 / 4.1e-9 esd and 5.9e-7 / 6.0e-7 relative.)  The χ²
    and value bars are wider on purpose: the difference between two
    converged fits senses where each solver stopped (tests/CLAUDE.md
    § Budgets in tests), so they are set at what "the same minimum" means —
    1e-9 of χ², 1e-4 of an esd — rather than at 10× a stopping accident.
    Where the normal matrix is near-singular the esds move by more (the
    near-flat measurement in PR #1206's description), which is the analytic column
    being exact where the forward difference is not — not a disagreement
    this test should absorb, so its fixture is a determinable two-site
    moment.
    """
    a, b = _fit_arm(True), _fit_arm(False)
    dchi2 = abs(a.statistics.chi2 - b.statistics.chi2) / a.statistics.chi2
    print(f"χ² {dchi2:.1e} relative")
    assert dchi2 < 1e-9
    ra = {p.path: p for p in a.parameters}
    rb = {p.path: p for p in b.parameters}
    assert ra.keys() == rb.keys()
    moments = [k for k in ra if ".moment.dof" in k]
    assert len(moments) == 4
    dv = de = 0.0
    for k, p in ra.items():
        q = rb[k]
        assert (p.stderr is None) == (q.stderr is None), k
        if p.stderr is None:
            continue
        dv = max(dv, abs(p.value - q.value) / p.stderr)
        de = max(de, abs(p.stderr - q.stderr) / p.stderr)
    print(f"max |dv|/esd {dv:.1e}, max rel d(esd) {de:.1e}")
    assert dv < 1e-4
    assert de < 2.5e-5


def test_a_generic_start_never_takes_the_forward_difference(monkeypatch):
    """The floor test's negative arm on a start no symmetry fixes: the
    two-site in-plane fit above never meets the floor (asserted on every
    angle column of every build, by a spy), and is bit-identical with the
    fallback removed — so on such a fit the rule is the exact columns and
    nothing else."""
    seen = []
    real = lsq._moment_angle_on_floor

    def spy(column_norm, modulus_norm):
        hit = real(column_norm, modulus_norm)
        seen.append((column_norm / modulus_norm, hit))
        return hit

    monkeypatch.setattr(lsq, "_moment_angle_on_floor", spy)
    a = _fit_arm(True)
    assert seen, "no angle column reached the floor test"
    assert not any(hit for _r, hit in seen), min(r for r, _h in seen)
    print(f"{len(seen)} angle columns tested, smallest ratio "
          f"{min(r for r, _h in seen):.1e}")
    monkeypatch.setattr(lsq, "_moment_angle_on_floor", lambda *args: False)
    b = _fit_arm(True)
    assert a.statistics.chi2 == b.statistics.chi2
    assert [(p.path, p.value, p.stderr) for p in a.parameters] == \
        [(p.path, p.value, p.stderr) for p in b.parameters]
