"""WP-2314: a rigid body's columns from the structure-factor cache.

A body's origin, turn, twist and Z-matrix columns move only its atoms'
coordinates, through the body's derived block.  Until this change they went to
the peak chain, which re-runs ``phase_peaks`` at a perturbed θ, one whole
structure factor per column.  They are now ``_site_df2``'s: the cached
∂|F|²/∂x of each body atom, summed with the block's ∂x/∂θ_c from the table's
local Jacobian, as angle 4 does for a tie across atoms.

That needed one change to the block first.  An atom at a turn's centre, or on
a torsion's axis line, has a zero partial in truth, and the block computed it
at rounding size.  An analytic sum turns that into a live column where the
truth is zero (``RigidBodyBlock._zero_still_atoms`` has the measurement), so
the block now writes those partials as exact zeros.

The oracles are angle 4's: the chain rule over single-atom kernels, which is
exact, and a Richardson-extrapolated central difference of the residual.
"""
from __future__ import annotations

import numpy as np
import pytest

from rietx.optimize import least_squares as LS
from rietx.optimize.least_squares import _make_jacobian, _make_residual
from rietx.params.bodies import TORSION_STILL_TOL, RigidBodyBlock
from tests.test_cross_atom_columns import (  # noqa: F401  (the autouse fixture)
    _chain_rule,
    _claimed,
    _numpy_path,
    _richardson,
)
from tests.test_structural_hoist import count_site_expansions

BODY_STATES = ["bodies", "toy_body", "bodies_site", "bodies_zmatrix",
               "bodies_site_fixed"]


def _state(name):
    from tests.test_cross_backend import CONFIGS

    model, table, _ = CONFIGS[name]()
    return model, table


@pytest.mark.parametrize("name", BODY_STATES)
def test_a_body_column_is_the_chain_rule_over_the_cache(name, monkeypatch):
    """Every body column is ``_site_df2``'s, and equals the chain rule over
    single-atom kernels to 1e-12 of its norm (rounding; 1.2e-15 the largest
    measured on darwin/arm64).  The five states cover a general origin with
    two torsions, a free origin with a restraint on a body atom, an origin on
    a special position with one turn and with none, and a Z-matrix body's
    internals."""
    model, table = _state(name)
    seen = _claimed(monkeypatch)
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    body = [c for c, p in enumerate(table.free_paths) if ".rigid_bodies." in p]
    assert body and set(body) <= set(seen)
    n = len(model.tt)
    for c in body:
        want = _chain_rule(model, table, theta, c)
        assert np.linalg.norm(want) > 0.0, table.free_paths[c]
        assert (np.linalg.norm(J[:n, c] - want)
                <= 1e-12 * np.linalg.norm(want)), table.free_paths[c]


@pytest.mark.parametrize("name", BODY_STATES)
def test_a_body_column_meets_the_converged_difference(name):
    """The whole column, restraint rows included, against a
    Richardson-extrapolated central difference of the residual at
    h = 1e-4 (radians, degrees, Å or fractional, as each input is kept).
    The bar, 1e-6 of the column's norm, is 89 times the 1.1e-8 measured
    on darwin/arm64 over these states' 43 body columns.  The peak chain's
    forward difference they replace sat 1e-7 to 4e-5 off the same
    reference."""
    model, table = _state(name)
    theta = table.x0()
    J = _make_jacobian(model, table)(theta)
    residual = _make_residual(model, table)
    for c, path in enumerate(table.free_paths):
        if ".rigid_bodies." not in path:
            continue
        want = _richardson(residual, theta, c, 1e-4)
        assert np.linalg.norm(J[:, c] - want) <= 1e-6 * np.linalg.norm(want), path


def _block(template, torsions=()):
    return RigidBodyBlock(
        phase_base="phases.0", body_base="phases.0.rigid_bodies.0",
        atom_bases=[f"phases.0.atoms.{i}" for i in range(len(template))],
        template=np.asarray(template, dtype=np.float64), q0=np.array([1.0, 0, 0, 0]),
        torsions=torsions, angles=[0.0] * len(torsions))


def _inputs(block, cell=(9.1, 10.3, 11.7, 88.0, 97.0, 101.0)):
    x = np.zeros(len(block.inputs))
    x[:6] = cell
    x[6:9] = (0.31, 0.42, 0.27)
    return x


def _unzeroed(block, x, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(RigidBodyBlock, "_zero_still_atoms", lambda self, jac, cell: None)
        return block.jacobian(x)


def test_an_atom_at_the_turn_centre_gets_exact_zeros(monkeypatch):
    """A template point at rounding distance from the centroid, as
    ``body_from_atoms`` leaves one, has turn partials of rounding size
    computed (the raw block, asserted nonzero, so the test can fail) and
    exact zeros written.  Every other entry is the raw block's, bit for
    bit."""
    template = [[0.8, 0.1, 0.0], [5.5e-16, -2.8e-17, 1.1e-16], [-0.8, -0.1, 0.0],
                [0.0, 0.9, 0.3]]
    block = _block(template)
    x = _inputs(block)
    raw, jac = _unzeroed(block, x, monkeypatch), block.jacobian(x)
    turn = slice(9, 9 + block.n_rot)
    assert np.abs(raw[3:6, turn]).max() > 0.0
    assert not jac[3:6, turn].any()
    keep = np.ones_like(jac, dtype=bool)
    keep[3:6, turn] = False
    assert np.array_equal(jac[keep], raw[keep])


def test_an_atom_on_a_torsion_axis_line_gets_exact_zeros(monkeypatch):
    """A moved atom on its torsion's axis line (a C≡N beyond the axis, its
    line off by rounding) does not turn with the twist: its twist column is
    exact zeros, while the moved atom off the line keeps its partials."""
    u = np.array([0.6, 0.0, 0.8])
    template = [[0.0, 0.0, 0.0], 1.5 * u, 2.7 * u + [1e-16, -2e-16, 0.0],
                1.5 * u + [0.0, 1.0, 0.0]]
    block = _block(template, torsions=[(0, 1, [2, 3])])
    x = _inputs(block)
    raw, jac = _unzeroed(block, x, monkeypatch), block.jacobian(x)
    twist = 9 + block.n_rot
    assert np.abs(raw[6:9, twist]).max() > 0.0
    assert not jac[6:9, twist].any()
    assert np.array_equal(jac[9:12, twist], raw[9:12, twist])
    assert np.linalg.norm(jac[9:12, twist]) > 1e3 * TORSION_STILL_TOL


def _expansions(monkeypatch, decline: bool) -> tuple[int, int, int, int]:
    """Site expansions in one Jacobian of the Z-matrix state, with its free
    cell and body column counts and its site count."""
    calls = count_site_expansions(monkeypatch)
    if decline:
        real = LS._site_reach_ok
        monkeypatch.setattr(LS, "_site_reach_ok", lambda ip, path, extra: (
            real(ip, path, extra) and ".rigid_bodies." not in path))
    model, table = _state("bodies_zmatrix")
    jacobian = _make_jacobian(model, table)
    theta = table.x0()
    calls[0] = 0
    jacobian(theta)
    n_cell = sum(".cell." in p for p in table.free_paths)
    n_body = sum(".rigid_bodies." in p for p in table.free_paths)
    return calls[0], n_cell, n_body, model.phases[0].sites.n_asym


def test_one_expansion_serves_every_body_column(monkeypatch):
    """WP-2314's runaway guard for the body columns, a count and never a
    timer (``tests/CLAUDE.md`` § Budgets in tests).  On the Z-matrix state the
    25 body columns cost one expansion of each site between them: the count
    is the residual's one, the cache's one and one per cell column, which
    the peak chain still builds.  Its negative control declines the body
    columns, and the peak chain then expands the whole phase once per
    column."""
    on, n_cell, n_body, n_sites = _expansions(monkeypatch, decline=False)
    assert n_body == 25
    assert on <= (n_cell + 2) * n_sites, (on, n_cell, n_sites)
    off, *_ = _expansions(monkeypatch, decline=True)
    assert off >= (n_cell + n_body) * n_sites, (off, n_cell, n_body, n_sites)


# ------------------------------------------------ a phase that floats whole
def _p1_body(turn=0.0):
    from tests.test_rigid_body import Q_TRUE, _turned, body_structure

    return body_structure(_turned(Q_TRUE, turn, (1, 0, 0)) if turn else Q_TRUE,
                          sg="P1")


def _solve_columns(structure, globs, backend="numpy", prepare=None):
    """Each free column's data-row norm, from the Jacobian the solver gets."""
    from rietx.model.forward import compile_model
    from rietx.optimize.least_squares import _jacobian_for
    from rietx.params.vector import ParameterTable
    from tests.test_rigid_body import INS, synthesize

    model = compile_model(structure, INS, synthesize(structure), mode="rietveld")
    table = ParameterTable(structure, INS)
    if prepare is not None:
        prepare(table)
    table.set_vary(globs, True)
    J = np.asarray(_jacobian_for(model, table, backend)(table.x0()))
    return dict(zip(table.free_paths, np.linalg.norm(J[:len(model.tt)], axis=0),
                    strict=True))


@pytest.mark.parametrize("backend", ["numpy", "jax"])
def test_the_only_body_of_a_p1_phase_has_a_still_origin(backend):
    """Moving a P 1 phase's only body slides the whole phase, which changes no
    |F|²: its origin columns are exact zeros, where the sum over its atoms
    left 2e-12 beside turn columns of 2e3.  In P -1 the same three columns are
    3e4 and stay."""
    if backend == "jax":
        pytest.importorskip("jax")
    from tests.test_rigid_body import BODY_GLOBS, Q_TRUE, body_structure

    norms = _solve_columns(_p1_body(), BODY_GLOBS, backend)
    fixed = _solve_columns(body_structure(Q_TRUE), BODY_GLOBS, backend)
    origin = [p for p in norms if ".origin." in p]
    assert len(origin) == 3
    assert all(norms[p] == 0.0 for p in origin)
    assert all(fixed[p] > 1e3 for p in origin)
    assert all(norms[p] > 1e2 for p in norms if ".rotation." in p)


def test_a_polar_axis_stills_the_origin_along_it_alone():
    """P 2₁ floats along b: the only body's shift along b is still, and its
    shifts along a and c move it against its own screw image."""
    from rietx.crystallography.bodies import place_body_atoms
    from rietx.schemas.structure import Phase, Structure
    from tests.test_rigid_body import BODY_GLOBS

    phase = _p1_body().phases[0].model_dump()
    phase["space_group"] = "P 1 21 1"
    phase["cell"]["alpha"]["value"] = phase["cell"]["gamma"]["value"] = 90.0
    norms = _solve_columns(
        Structure(phases=[place_body_atoms(Phase.model_validate(phase))]), BODY_GLOBS)
    x, y, z = (norms[f"phases.0.rigid_bodies.0.origin.dof.{k}"] for k in range(3))
    assert y == 0.0
    assert x > 1.0 and z > 1.0


def _p1_atoms(shift=0.0):
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Phase, Structure
    from tests.test_rigid_body import _cell

    atoms = [Atom(label=s, species=s, x=P(value=x + shift), y=P(value=y), z=P(value=z))
             for s, x, y, z in (("Fe", 0.10, 0.20, 0.30), ("Br", 0.35, 0.61, 0.47),
                                ("Na", 0.72, 0.44, 0.83))]
    return Structure(phases=[Phase(
        name="t", space_group="P1", cell=_cell(), atoms=atoms,
        scale=P(value=1e-2, min=0.0, transform="softplus"))])


def test_only_a_shift_of_the_whole_phase_is_still():
    """One column carrying every atom's x in P 1 slides the phase, so it is
    still.  The same column leaving one atom behind, or carrying one of them at
    half the rate, moves atoms against each other and is not."""
    from rietx.params.vector import AffineTie

    master = "phases.0.atoms.0.dof.0"

    def norm(rates):
        def tie(table):
            for j, rate in rates.items():
                table.set_tie(f"phases.0.atoms.{j}.dof.0",
                              AffineTie(terms=((master, rate),)))
        return _solve_columns(_p1_atoms(), [master], prepare=tie)[master]

    assert norm({1: 1.0, 2: 1.0}) == 0.0
    assert norm({1: 1.0}) > 1.0
    assert norm({1: 1.0, 2: 0.5}) > 1.0


def test_an_atom_at_zero_occupancy_does_not_hold_the_origin():
    """A dummy atom held at occupancy 0 scatters nothing, so the body beside
    it still slides the whole pattern-forming phase.  With its occupancy free
    the atom can appear, and the origin is measured against it."""
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Phase, Structure
    from tests.test_rigid_body import BODY_GLOBS

    phase = _p1_body().phases[0].model_dump()
    phase["atoms"].append(Atom(label="Du", species="C", x=P(value=0.5), y=P(value=0.5),
                               z=P(value=0.5), occ=P(value=0.0)).model_dump())
    structure = Structure(phases=[Phase.model_validate(phase)])
    norms = _solve_columns(structure, BODY_GLOBS)
    assert [norms[p] for p in norms if ".origin." in p] == [0.0, 0.0, 0.0]
    phase["atoms"][-1]["occ"]["value"] = 0.3
    norms = _solve_columns(Structure(phases=[Phase.model_validate(phase)]), BODY_GLOBS)
    assert all(norms[p] > 1.0 for p in norms if ".origin." in p)


def test_a_distance_from_a_leading_dummy_is_measured_once_the_body_turns():
    """The question is asked at each θ.  In P 2₁ (c unique) a Z-matrix body
    whose first line is a dummy slides along c with line 1's ``r`` while its z
    axis lies on c, and off c once it turns; in P 1 it slides at every pose."""
    from rietx.crystallography.bodies import place_body_atoms
    from rietx.model.forward import compile_model
    from rietx.optimize.least_squares import _jacobian_for
    from rietx.params.vector import ParameterTable
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import (
        Atom,
        BodyOrigin,
        Cell,
        Phase,
        RigidBody,
        Structure,
        ZLine,
        zmatrix_template,
    )
    from tests.test_rigid_body import INS, synthesize

    lines = [ZLine(atom=None), ZLine(atom="A0", b=0, r=P(value=1.5)),
             ZLine(atom="A1", b=1, c=0, r=P(value=1.4), angle=P(value=120.0)),
             ZLine(atom="A2", b=2, c=1, d=0, r=P(value=1.3), angle=P(value=110.0),
                   dihedral=P(value=40.0))]
    origin = BodyOrigin(x=P(value=0.1), y=P(value=0.2), z=P(value=0.3))
    template = zmatrix_template(lines, (0, 0, 0))
    body = RigidBody(name="b", atoms=["A0", "A1", "A2"], template=template,
                     origin=origin, zmatrix=lines)
    cell = Cell(a=P(value=6.1), b=P(value=7.2), c=P(value=8.3), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=101.0))
    atoms = [Atom(label=f"A{i}", species=e, x=P(value=0.1 * i), y=P(value=0.2 * i),
                  z=P(value=0.3 * i)) for i, e in enumerate(("Br", "C", "O"))]
    norms = {}
    for group in ("P 1 1 21", "P 1"):
        bare = Phase(name="z", space_group=group, cell=cell, atoms=atoms,
                     scale=P(value=1e-2, min=0.0))
        s = Structure(phases=[place_body_atoms(
            bare.model_copy(update={"rigid_bodies": [body]}))])
        table = ParameterTable(s, INS)
        table.set_vary(["phases.*.rigid_bodies.*.rotation.*",
                        "phases.*.rigid_bodies.*.zmatrix.1.r"], True)
        model = compile_model(s, INS, synthesize(s), mode="rietveld")
        jacobian = _jacobian_for(model, table, "numpy")
        r = table.free_paths.index("phases.0.rigid_bodies.0.zmatrix.1.r")
        turned = table.x0()
        turned[table.free_paths.index("phases.0.rigid_bodies.0.rotation.0")] = 0.1
        norms[group] = [np.linalg.norm(np.asarray(jacobian(x))[:len(model.tt), r])
                        for x in (table.x0(), turned)]
    assert norms["P 1 1 21"][0] == 0.0 and norms["P 1 1 21"][1] > 1.0
    assert norms["P 1"] == [0.0, 0.0]


def test_a_variable_that_slides_a_p1_phase_leaves_it_in_place():
    """No body, so no commit guard: before the column was an exact zero this
    fit read converged with every x at 2e11 and nothing said."""
    from rietx import Refinement
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_rigid_body import INS, _save_fit_png, synthesize

    ref = Refinement(_p1_atoms(0.004), INS, history=False)
    ref.add_variable("shift", 0.0, vary=True)
    for j in range(3):
        ref.tie(f"phases.0.atoms.{j}.dof.0", "vars.shift")
    result = ref.fit(synthesize(_p1_atoms()), plan=RefinementPlan(stages=[
        Stage("s", ["phases.*.scale", "instrument.background.*", "vars.shift"])]))
    _save_fit_png(result, "p1_atoms_one_shift_variable")
    assert result.status == "converged"
    xs = [a.x.value for a in ref.fitted_structure.phases[0].atoms]
    assert xs == pytest.approx([0.104, 0.354, 0.724], abs=1e-12)


def test_a_p1_body_refines_its_turn_and_stays_where_it_was_put():
    """``RIGID_BODY_TEMPLATE_DRIFT`` at commit, raised by a sound model: the
    solver read the origin columns' rounding noise as a gradient and moved the
    body 4e11 cells, where a double holds the body's shape to 6e-4 Å.  The body
    stays in its cell, turns back onto the truth, and the report names the
    three DOFs the pattern cannot measure."""
    from rietx import Refinement
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_rigid_body import (
        BODY_GLOBS,
        INS,
        Q_TRUE,
        _angle_deg,
        _save_fit_png,
        synthesize,
    )

    start = _p1_body(1.0)
    ref = Refinement(start, INS, history=False)
    result = ref.fit(synthesize(_p1_body()), plan=RefinementPlan(
        stages=[Stage("body", BODY_GLOBS, max_iter=200)]))
    _save_fit_png(result, "p1_only_body")
    assert result.status == "converged"
    body = ref.fitted_structure.phases[0].rigid_bodies[0]
    assert body.origin.values() == start.phases[0].rigid_bodies[0].origin.values()
    assert _angle_deg(body.orientation, Q_TRUE) < 0.1
    found = [d for d in result.diagnostics if d.code == "RIGID_BODY_UNSUPPORTED"]
    assert [d.where for d in found] == [
        [f"phases.0.rigid_bodies.0.origin.dof.{k}" for k in range(3)]]
