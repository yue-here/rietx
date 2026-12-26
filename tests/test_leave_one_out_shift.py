"""WP-2418: a joint fit's leave-one-out shift is how far the parameter moved.

A site DOF, and a rigid body's origin, count from where their own fit began.  A
leave-one-out refit begins at the joint answer, so its value is the shift
itself, and the joint fit's whole step was subtracted from it: a coordinate
three patterns agree on read 26 to 28 joint esds.  A body's turn and a torsion's
twist are zeroed at every commit, so both fits read 0 and no pattern could be
seen to pull on them.

**The oracle** is a plain :class:`~rietx.Refinement` of the one pattern each
refit keeps, from the first start.  It shares no code with the shift, and the
two are compared by coordinate, orientation and torsion angle, never by DOF.
The two patterns are simulated from models that differ, so each shift is many
esds and its sign is tested too.
"""

from __future__ import annotations

import math
import re

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography import rotation
from rietx.crystallography.bodies import place_body_atoms
from rietx.joint import _shift_from_answer
from rietx.params.vector import ParameterTable
from rietx.report.layer2 import compare_freed
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.strategy.staged import RefinementPlan, Stage
from tests import test_body_torsions as twist
from tests import test_refit_settings as lab6
from tests import test_rigid_body as rigid
from tests import test_site_multiplicity_kept as mirror

pytestmark = pytest.mark.xdist_group("leave-one-out-shift")

BX, CELL = "phases.0.atoms.1.dof.0", "phases.0.cell.a"
BODY = "phases.0.rigid_bodies.0"


def _plan(*globs):
    # closing windows declared: both fits then sum the same peak tails
    return RefinementPlan(stages=[Stage("all", list(globs), max_iter=60)],
                          closing_window_tol=CLOSING_WINDOW_TOL)


def _noisy(structure, instrument, grid, seed):
    y = np.asarray(rx.Refinement(structure, instrument, history=False).predict(grid))
    y = np.random.default_rng(seed).poisson(np.maximum(y, 1.0)).astype(float)
    return rx.PatternData(two_theta=grid.tolist(), intensity=y.tolist())


def _joint(structure, instrument, patterns, plan):
    """The joint fit, its shared esds, and each dropped pattern's row."""
    joint = rx.JointRefinement(structure, [instrument.model_copy(deep=True)
                                           for _ in patterns])
    res = joint.fit(patterns, plan=plan, telemetry=False, leave_one_out=True)
    assert res.status == "converged"
    rows = [d for d in res.diagnostics if d.code == "BANK_LEAVE_ONE_OUT"]
    assert all(d.value is not None for d in rows), [d.message for d in rows]
    esd = {p.path: p.stderr for p in res.parameters}
    return joint.fitted_structures[0], esd, rows


def _printed(row) -> dict[str, float]:
    return {p: float(z) for p, z in re.findall(r"(phases\.\S+) ([+-]\S+)σ", row.message)}


def _check(row, truth: dict[str, float]):
    """Every shift the row prints (two figures), and its value in full."""
    printed = _printed(row)
    assert printed and set(printed) <= set(truth), (row.message, truth)
    for path, z in printed.items():
        assert z == pytest.approx(truth[path], abs=0.1 + 0.06 * abs(truth[path])), \
            (path, row.message, truth)
    assert row.value == pytest.approx(max(abs(z) for z in truth.values()),
                                      abs=0.1, rel=0.01)


def test_a_coordinate_and_a_cell_edge_shift_as_the_values_themselves():
    """B's x and the cell edge, 0.0017 and 1e-4 Å apart in the two patterns."""
    def models(x, a):
        s, ins = lab6._models()
        s.phases[0].atoms[1].x.value, s.phases[0].cell = x, rx.Cell.cubic(a)
        return s, ins

    patterns = [_noisy(*models(x, a), lab6.TT, seed)
                for x, a, seed in ((0.1993, 4.1569, 1), (0.2010, 4.1570, 2))]
    start, ins = models(0.205, 4.1569)
    plan = _plan("phases.*.scale", CELL, BX, "instrument.background.*")
    answer, esd, rows = _joint(start, ins, patterns, plan)
    for drop, row in enumerate(rows):
        alone = rx.Refinement(start.model_copy(deep=True), ins.model_copy(deep=True),
                              history=False)
        alone.fit(patterns[1 - drop], plan=plan, telemetry=False)
        ph, ref = alone.structure.phases[0], answer.phases[0]
        truth = {BX: (ph.atoms[1].x.value - ref.atoms[1].x.value) / esd[BX],
                 CELL: (ph.cell.a.value - ref.cell.a.value) / esd[CELL]}
        assert min(abs(z) for z in truth.values()) > 1.0     # a pull to read
        _check(row, truth)


@pytest.mark.parametrize("what", ["origin", "rotation", "twist"])
def test_a_body_shifts_by_its_own_origin_turn_and_torsion(what):
    """Biphenyl moved, turned or twisted between the two patterns."""
    def models(shift, turn, angle):
        s = twist._structure(angle)
        body = s.phases[0].rigid_bodies[0]
        body.origin.x.value += shift
        r = (np.asarray(rotation.matrix_from_vector(np.array([0.0, turn, 0.0])))
             @ np.asarray(rotation.matrix_from_quaternion(np.asarray(body.orientation))))
        q = np.asarray(rotation.canonical_quaternion(rotation.quaternion_from_matrix(r)))
        body.orientation = tuple(float(v) for v in q)
        s.phases[0] = place_body_atoms(s.phases[0])
        return rx.Refinement(s, twist.INS.model_copy(deep=True), history=False)

    away = {"origin": (0.004, 0.0, 30.0), "rotation": (0.0, 0.02, 30.0),
            "twist": (0.0, 0.0, 33.0)}[what]
    begin = {"origin": (-0.01, 0.0, 30.0), "rotation": (0.0, -0.04, 30.0),
             "twist": (0.0, 0.0, 20.0)}[what]
    grid = np.arange(6.0, 60.0, 0.02)
    patterns = []
    for seed, at in enumerate(((0.0, 0.0, 30.0), away)):
        y = np.asarray(models(*at).predict(grid)) + 30.0
        patterns.append(rx.PatternData(
            two_theta=grid.tolist(),
            intensity=np.random.default_rng(seed).poisson(y).astype(float).tolist()))
    glob = {"origin": f"{BODY}.origin.dof.*", "rotation": f"{BODY}.rotation.*",
            "twist": f"{BODY}.torsions.*.twist"}[what]
    plan = _plan("phases.*.scale", "instrument.background.*", glob)
    start = models(*begin).structure
    answer, esd, rows = _joint(start, twist.INS, patterns, plan)
    was = answer.phases[0].rigid_bodies[0]
    for drop, row in enumerate(rows):
        alone = models(*begin)
        alone.fit(patterns[1 - drop], plan=plan, telemetry=False)
        now = alone.structure.phases[0].rigid_bodies[0]
        if what == "origin":
            moved = {f"{BODY}.origin.dof.{k}": getattr(now.origin, c).value
                     - getattr(was.origin, c).value for k, c in enumerate("xyz")}
        elif what == "rotation":
            r = [np.asarray(rotation.matrix_from_quaternion(np.asarray(b.orientation)))
                 for b in (now, was)]
            # small-angle form of the turn, from the matrix's skew part
            m = (r[0] @ r[1].T - r[1] @ r[0].T) / 2.0
            moved = {f"{BODY}.rotation.{k}": v
                     for k, v in enumerate((m[2, 1], m[0, 2], m[1, 0]))}
        else:
            moved = {twist.TWIST: now.torsions[0].angle - was.torsions[0].angle}
        truth = {p: v / esd[p] for p, v in moved.items()}
        assert max(abs(z) for z in truth.values()) > 3.0
        _check(row, truth)


@pytest.mark.parametrize("occ", [0.5, 0.50004])
def test_a_site_that_landed_on_a_mirror_keeps_its_directions_in_the_refits(occ):
    """x and y freed by name, z held; O1 lands on the mirror, where ``dof.1`` is
    z.  Each refit frees x alone, reads x's shift, and says y has none.

    On noise-free data at occupancy 0.50004 the answer stops 3e-4 off the
    mirror, outside the site tolerance, and each refit's constructor merges the
    site onto it.
    """
    s = rx.Structure(phases=[mirror._toy(0.25)])
    patterns = [_noisy(s, mirror._instrument(), mirror.GRID, seed) for seed in (1, 2)]
    if occ != 0.5:
        y = rx.Refinement(s, mirror._instrument(), history=False).predict(mirror.GRID)
        patterns = [rx.PatternData(two_theta=mirror.GRID.tolist(),
                                   intensity=np.asarray(y).tolist())] * 2
    start = rx.Structure(phases=[mirror._toy(0.27, occ=occ)])
    o1 = start.phases[0].atoms[mirror.O1]
    o1.x.value = 0.485
    # the toy holds every row; None leaves the choice to the stage's names
    o1.x.vary = o1.y.vary = o1.z.vary = None
    site = f"phases.0.atoms.{mirror.O1}"
    plan = _plan("phases.*.scale", f"{site}.dof.0", f"{site}.dof.1")
    answer, esd, rows = _joint(start, mirror._instrument(), patterns, plan)
    off = abs(answer.phases[0].atoms[mirror.O1].y.value - 0.25)
    assert (off < 5e-5) if occ == 0.5 else (5e-5 < off < 5e-4)  # the premise
    for row in rows:
        assert set(_printed(row)) == {f"{site}.dof.0"}, row.message
        # two draws of one specimen: the start was 0.005 off, tens of esds
        assert row.value < 3.0, row.message
        assert f"no shift is read: {site}.dof.1." in row.message


def test_a_freed_torsion_is_judged_by_the_angle_it_turned():
    """``compare_freed``, the same reading across two fits: the twist freed
    from 27° lands at 30°, and its t-ratio read 0.0 beside a ΔBIC of +635."""
    pattern = twist._synthesize(twist._structure(30.0))
    fits = []
    for globs in ([], [twist.TWIST]):
        ref = rx.Refinement(twist._structure(27.0), twist.INS.model_copy(deep=True),
                            history=False)
        ref.fit(pattern, plan=_plan("phases.*.scale", "instrument.background.*", *globs),
                telemetry=False)
        fits.append(ref)
    (row,) = compare_freed(*fits).freed
    turned = fits[1].structure.phases[0].rigid_bodies[0].torsions[0].angle - 27.0
    assert turned == pytest.approx(3.0, abs=0.2)
    assert row.value - row.held_at == pytest.approx(turned)
    assert row.t_ratio == pytest.approx(turned / row.esd)


@pytest.mark.parametrize("spin", [0.0, 1.0, 2.5])
def test_a_linear_body_turns_by_its_axis_alone(spin):
    """A turn of Br-C≡C-Br about its own axis moves no atom, so two records of
    one pose may differ by it: 0.03 rad reads the same from each."""
    table = ParameterTable(rigid.linear_structure(rigid.Q_TRUE), twist.INS)
    _, _, now = table._bodies[0]
    along = now.r0 @ np.cross(now.body_axes[:, 0], now.body_axes[:, 1])
    start = ParameterTable(rigid.linear_structure(rigid.Q_TRUE), twist.INS)
    _, _, was = start._bodies[0]
    turn = np.asarray(rotation.matrix_from_vector(-0.03 * now.axes[:, 0]))
    was.r0 = turn @ np.asarray(rotation.matrix_from_vector(spin * along)) @ was.r0
    assert [*table.turns_since(start).values()] == pytest.approx([0.03, 0.0], abs=1e-12)


def test_an_angle_is_compared_modulo_its_turn():
    """A dihedral at 179.9° in the joint fit and -179.9° in the refit moved 0.2°."""
    class Answer:
        anchored_dof_paths = frozenset({"d"})
        dihedral_paths = frozenset({"z"})
        angle_dof_paths = frozenset({"m"})

    assert _shift_from_answer(Answer, {}, "z", -179.9, 179.9) == pytest.approx(0.2)
    assert _shift_from_answer(Answer, {}, "m", -3.1, 3.1) == \
        pytest.approx(2.0 * math.pi - 6.2)
    assert _shift_from_answer(Answer, {}, "a", 400.0, 10.0) == 390.0
    assert _shift_from_answer(Answer, {}, "d", 0.1, 5.0) == 0.1
    assert _shift_from_answer(Answer, {"r": 0.3}, "r", 0.0, 0.0) == 0.3
