"""A rigid body's pose read back from its atoms' rows (WP-2418).

A body's rotation and torsion rows read zero after every commit, so a result
says where the body points only through the coordinates of its atoms.
``JointRefinement.refit(result=)`` on a fresh object therefore started from the
orientation it was built with.  Started 10° off, its atoms jumped by up to
0.47 Å from the answer and the weighted misfit read 1.19 for the fit's 0.011.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx.crystallography.bodies import add_body, body_from_atoms, place_body_atoms
from rietx.joint import Declaration, JointRefinement
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.results import RefinementResult
from rietx.schemas.structure import Atom, BodyTorsion, Cell, Phase, Structure
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_body_torsions import ANCHORS, POSE_GLOBS, TORSIONS, TWIST, chain
from tests.test_body_torsions import _structure as biphenyl_structure
from tests.test_rigid_body import (
    BODY_GLOBS,
    INS,
    MO,
    Q_TRUE,
    ROT,
    _save_fit_png,
    _synthesize_on,
    _turned,
    _two_radiations,
    body_structure,
    linear_structure,
)
from tests.test_rigid_body_special import _mirror_triangle
from tests.test_zmatrix_body import zbody_structure

BODY = "phases.0.rigid_bodies.0"
PLAN = RefinementPlan(stages=[Stage("body", BODY_GLOBS, max_iter=200)])


def _chained() -> Structure:
    """Three torsions, the second about an axis the first carries."""
    host = body_structure(Q_TRUE).phases[0]
    labels = [f"T{i}" for i in range(6)]
    phase = add_body(host, "chain", labels, ["C"] * 6, chain(), (0.71, 0.12, 0.63),
                     orientation=(0.8, 0.3, -0.4, 0.2), torsions=[
                         BodyTorsion(name=f"t{k}", axis=(labels[a], labels[b]),
                                     moves=[labels[m] for m in moves], angle=float(phi))
                         for k, ((a, b, moves), phi) in enumerate(
                             zip(TORSIONS, ANCHORS, strict=True))])
    data = phase.model_dump()
    data["rigid_bodies"] = data["rigid_bodies"][1:]
    data["atoms"] = data["atoms"][-6:]
    return Structure(phases=[Phase.model_validate(data)])


def _one_arm() -> Structure:
    """S on -4 with one of its four O listed: two points on a line, yet the
    molecule turns about the axis, which the listed atoms alone do not say."""
    P = Parameter
    cell = Cell(a=P(value=6.1), b=P(value=6.1), c=P(value=7.3), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=90.0))
    phase = Phase(name="arm", space_group="P -4", cell=cell, atoms=[
        Atom(label="S", species="S", x=P(value=0.0), y=P(value=0.0), z=P(value=0.0)),
        Atom(label="O", species="O", x=P(value=0.16), y=P(value=0.1), z=P(value=0.12))])
    phase.rigid_bodies = [body_from_atoms(phase, ["S", "O"], "SO4", origin="S")]
    return Structure(phases=[phase])


def _methyl(group: str, y: float, origin: str) -> Structure:
    """C1–C2 with three half H twisted about it: the torsion leaves only its axis."""
    P = Parameter
    cell = Cell(a=P(value=8.0), b=P(value=7.0), c=P(value=6.0), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=90.0))
    points = {"C1": (0.0, 0.0, 0.0), "C2": (1.5, 0.0, 0.0)} | {
        f"H{k}": (1.86, 1.03 * np.cos(t), 1.03 * np.sin(t))
        for k, t in enumerate(np.radians([20.0, 140.0, 260.0]))}
    phase = Phase(name="me", space_group=group, cell=cell, atoms=[
        Atom(label=lab, species=lab[0], occ=P(value=1.0 if lab[0] == "C" else 0.5),
             disorder_group=None if lab[0] == "C" else "-1",
             x=P(value=0.2 + p[0] / 8.0), y=P(value=y + p[1] / 7.0), z=P(value=0.3 + p[2] / 6.0))
        for lab, p in points.items()])
    phase.rigid_bodies = [body_from_atoms(phase, list(points), "me", origin=origin)]
    phase.rigid_bodies[0].torsions = [
        BodyTorsion(name="t", axis=("C1", "C2"), moves=["H0", "H1", "H2"])]
    return Structure(phases=[phase])


SHAPES = {"free": (lambda: body_structure(Q_TRUE), 3, 0),
          "linear": (lambda: linear_structure(Q_TRUE), 2, 0),
          "on a mirror": (lambda: _mirror_triangle(0.25, 0.25), 1, 0),
          "on a -4 axis": (_one_arm, 1, 0),
          "chained torsions": (_chained, 3, 3),
          "a methyl on a mirror": (lambda: _methyl("P 1 m 1", 0.0, "C1"), 1, 1),
          "an origin off the one axis": (lambda: _methyl("P 1", 0.13, "H0"), 3, 1),
          "z-matrix": (zbody_structure, 3, 0)}


@pytest.mark.parametrize("shape", SHAPES)
def test_a_pose_is_read_back_from_the_atoms_it_placed(shape):
    """Turned by up to 2.6 rad and twisted by up to 170°, in a cell and at an
    origin that moved too: every atom comes back where it was."""
    build, n_rot, n_twist = SHAPES[shape]
    rng = np.random.default_rng(5)
    fitted = ParameterTable(build(), INS)
    fresh = ParameterTable(build(), INS)
    paths = fitted._bodies[0][2].inputs
    turns = [p for p in paths if ".rotation." in p]
    twists = [p for p in paths if p.endswith(".twist")]
    assert (len(turns), len(twists)) == (n_rot, n_twist)
    for path, value in {"phases.0.cell.a": fitted.entries[fitted._paths["phases.0.cell.a"]]
                        .value + 0.03, **{p: 0.02 for p in fitted._paths if p == f"{BODY}.origin.dof.0"},
                        **{p: rng.uniform(-1.5, 1.5) for p in turns},
                        **{p: rng.uniform(-170.0, 170.0) for p in twists}}.items():
        fitted.entries[fitted._paths[path]].value = float(value)
        if path not in (*turns, *twists):
            fresh.entries[fresh._paths[path]].value = float(value)
    for table in (fitted, fresh):
        table.refresh_ties()
    want = fitted.decode(fitted.x0())
    atoms = [q for q in want if ".atoms." in q and q[-2:] in (".x", ".y", ".z")]
    start = fresh.decode(fresh.x0())
    assert max(abs(start[q] - want[q]) for q in atoms) > 0.01
    assert set(fresh.turn_bodies_onto(want, lambda _: True)) == {*turns, *twists}
    got = fresh.decode(fresh.x0())
    np.testing.assert_allclose([got[q] for q in atoms], [want[q] for q in atoms],
                               atol=1e-12)


def _atoms(joint) -> list[np.ndarray]:
    return [np.array([[a.x.value, a.y.value, a.z.value] for a in s.phases[0].atoms])
            for s in joint.fitted_structures]


def _saved(result) -> RefinementResult:
    return RefinementResult.model_validate_json(result.model_dump_json())


def _joint(start, declare=None) -> JointRefinement:
    return JointRefinement(start, [INS, MO], declare=declare)


@pytest.mark.parametrize("own", [False, True], ids=["shared turn", "a turn per pattern"])
def test_a_saved_joint_fit_restarts_its_body_where_it_ended(own):
    """The body held here, so nothing can hide a wrong start: before, the
    refit converged at Rwp 0.74 with the atoms 0.05 (fractional) away.  With
    a turn per pattern the two bodies end 5° apart, and each is put back."""
    truth = [body_structure(Q_TRUE), body_structure(_turned(Q_TRUE, 5.0 if own else 0.0))]
    data = [_two_radiations(truth[0])[0], _two_radiations(truth[1])[1]]
    declare = Declaration(per_pattern=["phases.*.rigid_bodies.*.rotation.*"]) if own else None
    start = body_structure(_turned(Q_TRUE, 10.0), origin=(0.33, 0.41, 0.26))
    joint = _joint(start, declare)
    result = joint.fit(data, plan=PLAN, telemetry=False)
    assert result.statistics.rwp < 0.02
    if own:
        # each pattern's atoms are its own rows, not pattern 0's for both
        for h, xyz in enumerate(_atoms(joint)):
            assert result.parameter(f"pattern.{h}.phases.0.atoms.Br.x").value == xyz[-1, 0]
        assert np.abs(_atoms(joint)[0] - _atoms(joint)[1]).max() > 0.02

    again = _joint(start, declare)
    again.hold("phases.*.rigid_bodies.*")
    refit = again.refit(data, result=_saved(result), telemetry=False)
    assert refit.statistics.rwp == pytest.approx(result.statistics.rwp, rel=1e-9)
    for was, now in zip(_atoms(joint), _atoms(again), strict=True):
        np.testing.assert_allclose(now, was, atol=1e-12)
    for h in range(2):
        _save_fit_png(refit.for_pattern(h),
                      f"rigid_body_joint_refit_{'own' if own else 'shared'}_{h}")


def test_a_saved_joint_fit_restarts_its_torsion_where_it_ended():
    """A biphenyl fitted from 0° to its 30° twist, refitted on a fresh object
    with the twist held."""
    truth = biphenyl_structure(30.0)
    data = [_synthesize_on(truth, INS, np.arange(8.0, 70.0, 0.02), 3),
            _synthesize_on(truth, MO, np.arange(4.0, 33.0, 0.01), 4)]
    joint = _joint(biphenyl_structure(0.0))
    result = joint.fit(data, telemetry=False, plan=RefinementPlan(stages=[
        Stage("pose", POSE_GLOBS, max_iter=100), Stage("twist", [TWIST], max_iter=200)]))
    angle = joint.fitted_structures[0].phases[0].rigid_bodies[0].torsions[0].angle
    assert abs(angle - 30.0) < 1.0
    again = _joint(biphenyl_structure(0.0))
    again.hold(TWIST)
    refit = again.refit(data, result=_saved(result), telemetry=False)
    assert refit.statistics.rwp == pytest.approx(result.statistics.rwp, rel=1e-9)
    kept = again.fitted_structures[0].phases[0].rigid_bodies[0].torsions[0].angle
    assert kept == pytest.approx(angle, abs=1e-9)


def test_a_kept_result_goes_back_onto_the_object_that_made_it():
    """``refit(data, result=kept)`` after another fit has moved the body on."""
    data = _two_radiations(body_structure(Q_TRUE))
    other = _two_radiations(body_structure(_turned(Q_TRUE, 6.0)))
    joint = _joint(body_structure(_turned(Q_TRUE, 3.0)))
    kept = joint.fit(data, plan=PLAN, telemetry=False)
    was = _atoms(joint)[0]
    joint.fit(other, plan=PLAN, telemetry=False)
    assert np.abs(_atoms(joint)[0] - was).max() > 0.02
    joint.hold(f"{ROT}.*")
    joint.refit(data, result=kept, telemetry=False)
    np.testing.assert_allclose(_atoms(joint)[0], was, atol=1e-6)


def test_a_turn_set_and_held_here_stays_the_callers():
    """The rule every row follows: what you set and hold wins over the saved."""
    data = _two_radiations(body_structure(Q_TRUE))
    result = _joint(body_structure(_turned(Q_TRUE, 3.0))).fit(data, plan=PLAN,
                                                             telemetry=False)
    again = _joint(body_structure(_turned(Q_TRUE, 3.0)))
    start = again.fitted_structures[0].phases[0].rigid_bodies[0].orientation
    again.set_values({f"{ROT}.{k}": 0.0 for k in range(3)})
    again.hold(f"{ROT}.*")
    again.refit(data, result=result, telemetry=False)
    assert again.fitted_structures[0].phases[0].rigid_bodies[0].orientation == start


def test_a_result_of_another_template_is_refused():
    """Its rows are named alike, and no turn puts this body's atoms there."""
    data = _two_radiations(body_structure(Q_TRUE))
    result = _joint(body_structure(_turned(Q_TRUE, 3.0))).fit(data, plan=PLAN,
                                                             telemetry=False)
    phase = body_structure(Q_TRUE).phases[0].model_dump()
    body = phase["rigid_bodies"][0]
    body["template"] = [tuple(1.05 * v for v in t) for t in body["template"]]
    longer = Structure(phases=[place_body_atoms(Phase.model_validate(phase))])
    joint = _joint(longer)
    was = {r.path: r.value for r in joint.parameters()}
    with pytest.raises(ValueError, match="rigid body 'c6br' cannot stand where these rows"):
        joint.refit(data, result=result, telemetry=False)
    # refused whole: the scale, background and origin it wrote first are put back
    assert {r.path: r.value for r in joint.parameters()} == pytest.approx(was, abs=1e-12)


def test_a_result_that_lacks_the_cell_its_body_was_fitted_in_says_so():
    """The cell fitted, then held for the last fit: no row of the result has it."""
    data = _two_radiations(body_structure(Q_TRUE))
    start = body_structure(_turned(Q_TRUE, 3.0))
    start.phases[0].cell.a.value *= 1.0005
    start = Structure(phases=[place_body_atoms(start.phases[0])])
    joint = _joint(start)
    joint.fit(data, telemetry=False, plan=RefinementPlan(stages=[
        Stage("body", [*BODY_GLOBS, "phases.*.cell.a"], max_iter=200)]))
    joint.hold("phases.*.cell.*")
    result = _saved(joint.fit(data, plan=PLAN, telemetry=False))
    again = _joint(start)
    with pytest.raises(ValueError, match="other values of phases.0.cell.a"):
        again.refit(data, result=result, telemetry=False)
    again.set_values({"phases.0.cell.a": joint.fitted_structures[0].phases[0].cell.a.value})
    refit = again.refit(data, result=result, telemetry=False)
    assert refit.statistics.rwp == pytest.approx(result.statistics.rwp, rel=1e-6)
