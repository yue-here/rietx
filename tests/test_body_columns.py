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
        atom_bases=[f"phases.0.atoms.A{i}" for i in range(len(template))],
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


#: the atoms of :func:`_p1_atoms`, and the one :func:`_p1_four_atoms` adds
P1_LABELS = ("Fe", "Br", "Na", "Zn")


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

    master = "phases.0.atoms.Fe.dof.0"

    def norm(rates):
        def tie(table):
            for j, rate in rates.items():
                table.set_tie(f"phases.0.atoms.{P1_LABELS[j]}.dof.0",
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
        ref.tie(f"phases.0.atoms.{P1_LABELS[j]}.dof.0", "vars.shift")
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


# --------------------------------------------- the same question at each θ
def _shift_ties(ref, atoms=range(3)):
    ref.add_variable("shift", 0.0, vary=True)
    for j in atoms:
        ref.tie(f"phases.0.atoms.{P1_LABELS[j]}.dof.0", "vars.shift")


def _p1_four_atoms(shift, occ0, occ3):
    """:func:`_p1_atoms` with a fourth atom the shift leaves behind."""
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Phase, Structure

    phase = _p1_atoms(shift).phases[0].model_dump()
    phase["atoms"][0]["occ"]["value"] = occ0
    phase["atoms"].append(Atom(label="Zn", species="Zn", x=P(value=0.5), y=P(value=0.52),
                               z=P(value=0.55), occ=P(value=occ3)).model_dump())
    return Structure(phases=[Phase.model_validate(phase)])


def test_a_shift_measured_against_a_tied_occupancy_is_refined():
    """The atom left behind has occupancy 1 - occ(Fe), stored as 0 while Fe is
    full.  ``edit()`` sets Fe to 0.4, so the pattern sees 0.6 of it before the
    table's stored value says so, and the shift of the others is measured."""
    from rietx import Refinement
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_rigid_body import INS, _save_fit_png, synthesize

    ref = Refinement(_p1_four_atoms(0.004, 1.0, 0.0), INS, history=False)
    _shift_ties(ref)
    ref.tie("phases.0.atoms.Zn.occ", "phases.0.atoms.Fe.occ", scale=-1.0, offset=1.0)
    edited = ref.structure.model_copy(deep=True)
    edited.phases[0].atoms[0].occ.value = 0.4
    ref.edit(structure=edited)
    result = ref.fit(synthesize(_p1_four_atoms(0.0, 0.4, 0.6)), plan=RefinementPlan(stages=[
        Stage("s", ["phases.*.scale", "instrument.background.*", "vars.shift"], max_iter=60)]))
    _save_fit_png(result, "p1_shift_beside_a_tied_occupancy")
    shift = next(p for p in result.parameters if p.path == "vars.shift")
    assert ref.fitted_structure.phases[0].atoms[0].x.value == pytest.approx(0.1, abs=2e-3)
    assert shift.stderr is not None and shift.value == pytest.approx(-0.004, abs=2e-3)


def test_a_free_occupancy_holds_the_origin_only_while_it_is_not_zero():
    """One Jacobian, two θ: beside an atom whose free occupancy sits at 0 the
    body slides all that scatters, and at 0.3 its place is measured."""
    from rietx.model.forward import compile_model
    from rietx.optimize.least_squares import _jacobian_for
    from rietx.params.vector import ParameterTable
    from rietx.schemas.common import Parameter as P
    from rietx.schemas.structure import Atom, Phase, Structure
    from tests.test_rigid_body import BODY_GLOBS, INS, synthesize

    phase = _p1_body().phases[0].model_dump()
    phase["atoms"].append(Atom(label="Fe", species="Fe", x=P(value=0.8), y=P(value=0.9),
                               z=P(value=0.75), occ=P(value=0.0, min=0.0)).model_dump())
    structure = Structure(phases=[Phase.model_validate(phase)])
    model = compile_model(structure, INS, synthesize(structure), mode="rietveld")
    table = ParameterTable(structure, INS)
    occ = "phases.0.atoms.Fe.occ"
    table.set_vary([*BODY_GLOBS, occ], True)
    jacobian = _jacobian_for(model, table, "numpy")
    origin = [c for c, p in enumerate(table.free_paths) if ".origin." in p]

    def norms(value):
        theta = table.x0()
        theta[table.free_paths.index(occ)] = value
        return np.linalg.norm(np.asarray(jacobian(theta))[:len(model.tt), origin], axis=0)

    assert norms(0.0).tolist() == [0.0, 0.0, 0.0]
    assert norms(0.3).min() > 1.0


def _chain_body(n, seed=0, sg="P 1", quaternion=(1.0, 0.0, 0.0, 0.0), dummies=1,
                cell=(8.1, 9.2, 10.3, 82.0, 97.0, 101.0)):
    """An ``n``-atom Z-matrix chain hung on ``dummies`` leading dummies, so
    that the first atom's ``r`` carries every atom along one direction."""
    from rietx.crystallography.bodies import place_body_atoms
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

    rng = np.random.default_rng(seed)
    lines = []
    for i in range(n + dummies):
        line = {"atom": None if i < dummies else f"A{i - dummies}"}
        if i >= 1:
            line |= {"b": i - 1, "r": P(value=1.45)}
        if i >= 2:
            line |= {"c": i - 2, "angle": P(value=float(rng.uniform(100, 125)))}
        if i >= 3:
            line |= {"d": i - 3, "dihedral": P(value=float(rng.uniform(-180, 180)))}
        lines.append(ZLine(**line))
    names = [z.atom for z in lines if z.atom]
    body = RigidBody(name="b", atoms=names, template=zmatrix_template(lines, (0, 0, 0)),
                     zmatrix=lines, orientation=[float(q) for q in quaternion],
                     origin=BodyOrigin(x=P(value=0.1), y=P(value=0.2), z=P(value=0.3)))
    atoms = [Atom(label=a, species=("Br", "C", "O", "C", "N")[i % 5], x=P(value=0.01 * i),
                  y=P(value=0.013 * i), z=P(value=0.017 * i)) for i, a in enumerate(names)]
    bare = Phase(name="z", space_group=sg, atoms=atoms, scale=P(value=1e-2, min=0.0),
                 cell=Cell(**{k: P(value=float(v)) for k, v in zip(
                     ("a", "b", "c", "alpha", "beta", "gamma"), cell, strict=True)}))
    return Structure(phases=[place_body_atoms(
        bare.model_copy(update={"rigid_bodies": [body]}))])


def _still(structure, globs, thetas):
    """Per θ, the names of the free columns the wrapper would zero."""
    from rietx.params.vector import ParameterTable
    from tests.test_rigid_body import INS

    table = ParameterTable(structure, INS)
    table.set_vary(globs, True)
    candidates = LS._origin_shift_candidates(table)
    turns = [c for c, p in enumerate(table.free_paths) if ".rotation." in p]
    out = []
    for turn in thetas:
        theta = table.x0()
        theta[turns] = turn
        out.append({table.free_paths[c] for c in LS._still_columns(table, theta, candidates)})
    return out


TURN = "phases.*.rigid_bodies.*.rotation.*"


@pytest.mark.parametrize("dummies", [1, 2, 3])
@pytest.mark.parametrize("n", [4, 20, 100])
def test_a_length_that_slides_a_body_is_still_at_every_size_and_pose(n, dummies):
    """The first atom's ``r`` from its leading dummies carries the whole body in
    P 1 at every pose and in every cell, however long the chain behind it; the
    next atom's ``r`` leaves the first behind and is never still."""
    rng = np.random.default_rng(n)
    r = f"phases.0.rigid_bodies.0.zmatrix.{dummies}.r"
    after = f"phases.0.rigid_bodies.0.zmatrix.{dummies + 1}.r"
    for seed in range(3):
        cell = ((*rng.uniform(5, 40, 3), *rng.uniform(75, 110, 3)) if seed
                else (9.5, 15.9, 14.6, 77.5, 85.5, 80.9))
        q = rng.normal(size=4)
        structure = _chain_body(n, seed, quaternion=q / np.linalg.norm(q), dummies=dummies,
                                cell=cell)
        for still in _still(structure, [TURN, r, after], rng.uniform(-0.5, 0.5, (8, 3))):
            assert still == {r}


@pytest.mark.parametrize("seed", [1, 2])
def test_a_twenty_atom_body_in_p1_keeps_the_distance_that_slides_it(seed):
    """While the chain's rounding hid the slide, seed 1 read converged with the
    1.45 Å distance at 2.7e6 Å and seed 2 raised ``RIGID_BODY_TEMPLATE_DRIFT``."""
    from rietx import Refinement
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_rigid_body import INS, _angle_deg, _save_fit_png, _turned, synthesize

    q = np.random.default_rng(seed).normal(size=4)
    q /= np.linalg.norm(q)
    ref = Refinement(_chain_body(20, seed, quaternion=_turned(q, 1.0, (1, 0, 0))), INS,
                     history=False)
    result = ref.fit(synthesize(_chain_body(20, seed, quaternion=q)), plan=RefinementPlan(
        stages=[Stage("s", ["phases.*.scale", "instrument.background.*", TURN,
                            "phases.*.rigid_bodies.*.zmatrix.1.r"], max_iter=100)]))
    _save_fit_png(result, f"p1_twenty_atom_body_{seed}")
    assert result.status == "converged"
    body = ref.fitted_structure.phases[0].rigid_bodies[0]
    assert body.zmatrix[1].r.value == 1.45
    assert _angle_deg(body.orientation, q) < 0.1


@pytest.mark.parametrize("n", [4, 40])
def test_a_distance_off_a_polar_axis_is_never_still_however_small_the_tilt(n):
    """In P 1 1 2₁ the leading distance slides the body along c only while the
    body's z lies on c.  Tilted off it by 1e-14 rad the column is real, 1e-14
    of its full size, and it is not taken for a slide."""
    structure = _chain_body(n, sg="P 1 1 21", cell=(97.0, 88.0, 141.0, 90.0, 90.0, 101.0))
    r = "phases.0.rigid_bodies.0.zmatrix.1.r"
    tilts = [0.0, *(10.0 ** -k for k in range(1, 15))]
    stills = _still(structure, [TURN, r], [(t, 0.0, 0.0) for t in tilts])
    assert stills == [{r}] + [set()] * (len(tilts) - 1)


@pytest.mark.parametrize("dummies", [1, 2, 3])
@pytest.mark.parametrize(("sg", "cell", "axes"), [
    ("P 1 21 1", (61.0, 93.0, 47.0, 90.0, 131.0, 90.0), [(0, 1, 0)]),
    ("P 1 c 1", (61.0, 93.0, 47.0, 90.0, 131.0, 90.0), [(1, 0, 0), (0, 0, 1)]),
    ("R 3 :R", (103.0, 103.0, 103.0, 41.0, 41.0, 41.0), [(1, 1, 1)]),
])
def test_a_body_turned_onto_a_polar_direction_is_still_in_a_skewed_cell(sg, cell, axes,
                                                                        dummies):
    """The turn that lays the sliding distance on a floating direction is
    itself rounded, as are the cell's frame and the bond's own direction behind
    several dummies: from any orientation the column is still there, and live
    once the body is 1e-12 rad off it."""
    from rietx.params.derived import cartesian_frame
    from rietx.params.vector import ParameterTable
    from tests.test_rigid_body import INS

    rng = np.random.default_rng(dummies)
    r = f"phases.0.rigid_bodies.0.zmatrix.{dummies}.r"
    frame = np.asarray(cartesian_frame(cell))
    for seed in range(20):
        q = rng.normal(size=4)
        structure = _chain_body(4, seed, sg=sg, quaternion=q / np.linalg.norm(q),
                                dummies=dummies, cell=cell)
        table = ParameterTable(structure, INS)
        table.set_vary([r], True)
        column = table.local_jacobian(table.x0()).toarray()[:, table.free_paths.index(r)]
        now = frame @ [column[table._paths[f"phases.0.atoms.A0.{x}"]] for x in "xyz"]
        onto = frame @ (np.array(axes).T @ rng.normal(size=len(axes)))
        off = np.cross(onto, [0.3, 0.5, 0.8]) if len(axes) == 1 else np.array([0.0, 1.0, 0.0])

        def turn(to, start=now / np.linalg.norm(now)):
            w = np.cross(start, to / np.linalg.norm(to))
            return w * np.arctan2(np.linalg.norm(w), start @ to / np.linalg.norm(to)
                                  ) / np.linalg.norm(w)

        tilted = onto / np.linalg.norm(onto) + 1e-12 * off / np.linalg.norm(off)
        assert _still(structure, [TURN, r], [turn(onto), turn(tilted)]) == [{r}, set()]


def test_a_phase_with_a_fixed_origin_asks_nothing_per_jacobian():
    """P -1 has no floating direction, so no column of it is ever a candidate."""
    from rietx.params.vector import ParameterTable
    from tests.test_rigid_body import BODY_GLOBS, INS, Q_TRUE, body_structure

    for sg, expected in (("P-1", 0), ("P1", 3)):
        table = ParameterTable(body_structure(Q_TRUE, sg=sg), INS)
        table.set_vary([g for g in BODY_GLOBS if "rotation" not in g], True)
        assert len(LS._origin_shift_candidates(table)) == expected


# ------------------------------------------- the restraints beside a slide
#: each kind that reads differences of positions alone, over a chain's first
#: atoms, the last of them at an image ``(op_index, translation)``
_RELATIVE = {
    "BondRestraint": lambda op, tr: dict(atom_i="A0", atom_j="A2", target=1.0, op_index=op,
                                         translation=tr),
    "TetherRestraint": lambda op, tr: dict(atom_i="A0", atom_j="A2", max_distance=0.1, op_index=op,
                                           translation=tr),
    "AntiBumpRestraint": lambda op, tr: dict(atom_i="A0", atom_j="A2", min_distance=900.0,
                                             op_index=op, translation=tr),
    "AngleRestraint": lambda op, tr: dict(atom_i="A0", atom_j="A1", atom_k="A3", target_deg=80.0,
                                          op_index_i=0, op_index_k=op, translation_k=tr),
    "TorsionRestraint": lambda op, tr: dict(atoms=["A0", "A1", "A2", "A4"], target_deg=20.0,
                                            op_indices=[0, 0, 0, op],
                                            translations=[(0, 0, 0)] * 3 + [tr]),
    "PlanarityRestraint": lambda op, tr: dict(atoms=["A0", "A1", "A2", "A3", "A4"], op_indices=[0] * 4 + [op],
                                              translations=[(0, 0, 0)] * 4 + [tr]),
}


def _restrained(structure, *restraints):
    phase = structure.phases[0]
    return structure.model_copy(update={"phases": [
        phase.model_copy(update={"restraints": list(restraints)})]})


def _whole_columns(structure, globs, prepare=None):
    """``(table, model, J, data rows)``: the solver's Jacobian, every row of it,
    over a short flat pattern."""
    from rietx.model.forward import compile_model
    from rietx.optimize.least_squares import _jacobian_for
    from rietx.params.vector import ParameterTable
    from rietx.schemas.pattern import PatternData
    from tests.test_rigid_body import INS

    tt = np.arange(8.0, 25.0, 0.05)
    data = PatternData(two_theta=tt.tolist(), intensity=np.full_like(tt, 50.0).tolist())
    model = compile_model(structure, INS, data, mode="rietveld")
    table = ParameterTable(structure, INS)
    if prepare is not None:
        prepare(table)
    table.set_vary(globs, True)
    return table, model, np.asarray(_jacobian_for(model, table, "numpy")(table.x0())), len(
        model.tt)


@pytest.mark.parametrize("kind", list(_RELATIVE))
def test_a_restraint_on_differences_of_positions_leaves_a_slide_still(kind):
    """A distance, an angle, a torsion or a plane reads differences of
    positions, which a slide keeps: also to a glide image and across a cell
    edge, since a floating direction is unchanged by every rotation part.  So
    its rows are zero in a sliding column, as the data's are, where they were
    rounding noise the solver walked on; they stay in the columns that bend
    the body."""
    import rietx.schemas.structure as schemas
    from rietx.model.restraints import restraint_residual

    poses = {"P 1": ((8.1, 9.2, 10.3, 82.0, 97.0, 101.0), (0.8, 0.36, 0.48, 0.0)),
             "P 1 c 1": ((97.0, 88.0, 141.0, 90.0, 101.0, 90.0), (1.0, 0.0, 0.0, 0.0))}
    for sg, op, translation in (("P 1", 0, (0, 0, 0)), ("P 1", 0, (1, 0, -1)),
                                ("P 1 c 1", 1, (0, 1, 0)), ("P 1 c 1", 0, (0, 0, 1))):
        cell, q = poses[sg]
        structure = _restrained(
            _chain_body(6, 4, sg=sg, quaternion=q, cell=cell),
            getattr(schemas, kind)(sigma=0.5, **_RELATIVE[kind](op, translation)))
        table, model, J, n = _whole_columns(structure, ["phases.*.rigid_bodies.*.zmatrix.*"])
        c = table.free_paths.index("phases.0.rigid_bodies.0.zmatrix.1.r")
        slid = table.x0()
        slid[c] += 0.4
        before, after = (np.asarray(restraint_residual(model.restraints, table.decode(x)),
                                    dtype=float) for x in (table.x0(), slid))
        assert np.abs(before).max() > 0.01
        np.testing.assert_allclose(after, before, rtol=0, atol=1e-9)
        assert not J[:, c].any(), (sg, op, translation)
        assert np.abs(np.delete(J[n:], c, axis=1)).max() > 1e-3


def test_a_restraint_to_an_atom_the_slide_does_not_carry_is_a_real_gradient():
    """The fourth atom scatters nothing, so the shift slides the pattern; an
    angle to it changes unless the shift carries it along at the full rate."""
    from rietx.params.vector import AffineTie
    from rietx.schemas.structure import AngleRestraint

    master = "phases.0.atoms.Fe.dof.0"
    structure = _restrained(
        _p1_four_atoms(0.0, 1.0, 0.0),
        AngleRestraint(atom_i="Fe", atom_j="Br", atom_k="Zn", target_deg=80.0, sigma=0.5),
        AngleRestraint(atom_i="Fe", atom_j="Br", atom_k="Na", target_deg=80.0, sigma=0.5))

    def column(rate):
        def tie(table):
            for j, k in ((1, 1.0), (2, 1.0), *(((3, rate),) if rate else ())):
                table.set_tie(f"phases.0.atoms.{P1_LABELS[j]}.dof.0", AffineTie(terms=((master, k),)))
        _table, _model, J, n = _whole_columns(structure, [master], tie)
        assert not J[:n].any()
        return np.abs(J[n:, 0])

    for rate in (0.0, 0.5):
        left, carried = column(rate)
        assert left > 1.0 and carried == 0.0
    assert column(1.0).tolist() == [0.0, 0.0]


def test_a_restraint_of_any_other_kind_keeps_its_gradient():
    """A value, a linear and a formula row read coordinates as they are, and
    a kind this test does not know is never taken for a relative one."""
    from rietx.model.restraints import relative_atoms
    from rietx.schemas.structure import (
        ExpressionRestraint,
        LinearRestraint,
        ValueRestraint,
    )

    x = "phases.0.atoms.Fe.x"
    structure = _restrained(_p1_atoms(), ValueRestraint(path=x, target=0.2, sigma=0.01))
    structure.restraints = [
        LinearRestraint(terms=[(x, 1.0)], target=0.2, sigma=0.01),
        ExpressionRestraint(expression="u*u", paths={"u": x}, target=0.04, sigma=0.01)]
    _table, model, J, n = _whole_columns(structure, ["vars.none", "phases.0.atoms.Fe.dof.0"],
                                         _shift_all)
    assert not J[:n].any()
    assert np.abs(J[n:, 0]).tolist() == pytest.approx([100.0, 100.0, 20.0])
    assert [relative_atoms(it) for it in model.restraints.items] == [None] * 3
    assert relative_atoms(object()) is None


def _shift_all(table):
    from rietx.params.vector import AffineTie

    for j in (1, 2):
        table.set_tie(f"phases.0.atoms.{P1_LABELS[j]}.dof.0",
                      AffineTie(terms=(("phases.0.atoms.Fe.dof.0", 1.0),)))


@pytest.mark.parametrize("pull", [False, True])
def test_a_shift_beside_an_angle_restraint_goes_only_where_something_pulls_it(pull):
    """Three atoms on one variable read converged at x = -7e13 on the angle
    row's rounding.  The angle alone leaves them; a target on x moves them to
    it, since the pattern does not mind."""
    from rietx import Refinement
    from rietx.schemas.structure import AngleRestraint, ValueRestraint
    from rietx.strategy.staged import RefinementPlan, Stage
    from tests.test_rigid_body import INS, _save_fit_png, synthesize

    rows = [AngleRestraint(atom_i="Fe", atom_j="Br", atom_k="Na", target_deg=100.0, sigma=1.0)]
    if pull:
        rows.append(ValueRestraint(path="phases.0.atoms.Fe.x", target=0.25, sigma=0.01))
    ref = Refinement(_restrained(_p1_atoms(0.004), *rows), INS, history=False)
    _shift_ties(ref)
    result = ref.fit(synthesize(_p1_atoms()), plan=RefinementPlan(stages=[
        Stage("s", ["phases.*.scale", "instrument.background.*", "vars.shift"])]))
    _save_fit_png(result, f"p1_shift_beside_an_angle_{'pulled' if pull else 'free'}")
    assert result.status == "converged"
    x = ref.fitted_structure.phases[0].atoms[0].x.value
    assert x == pytest.approx(0.25 if pull else 0.104, abs=1e-6 if pull else 1e-12)


@pytest.mark.parametrize("kind", ["AngleRestraint", "TorsionRestraint", "PlanarityRestraint"])
def test_a_p1_body_beside_a_restraint_stays_where_it_was_put(kind):
    """The angle and the torsion raised ``RIGID_BODY_TEMPLATE_DRIFT`` and the
    plane moved the body 1400 cells, each on its row's rounding."""
    import rietx.schemas.structure as schemas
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

    values = {"AngleRestraint": dict(atom_i="C0", atom_j="C1", atom_k="C2", target_deg=100.0),
              "TorsionRestraint": dict(atoms=["C0", "C1", "C2", "C3"], target_deg=10.0),
              "PlanarityRestraint": dict(atoms=["C0", "C1", "C2", "C3"])}[kind]
    start = _restrained(_p1_body(1.0), getattr(schemas, kind)(sigma=1.0, **values))
    ref = Refinement(start, INS, history=False)
    result = ref.fit(synthesize(_p1_body()), plan=RefinementPlan(
        stages=[Stage("body", BODY_GLOBS, max_iter=200)]))
    _save_fit_png(result, f"p1_body_beside_{kind}")
    assert result.status == "converged"
    body = ref.fitted_structure.phases[0].rigid_bodies[0]
    assert body.origin.values() == start.phases[0].rigid_bodies[0].origin.values()
    assert _angle_deg(body.orientation, Q_TRUE) < 0.1
    (found,) = [d for d in result.diagnostics if d.code == "RIGID_BODY_UNSUPPORTED"]
    assert found.where == [f"phases.0.rigid_bodies.0.origin.dof.{k}" for k in range(3)]
