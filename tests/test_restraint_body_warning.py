"""Restrained or refined, never both by accident (WP-1814, chunk C1).

A bond, angle, torsion or planarity restraint whose atoms all sit in one copy
of one rigid body, with no declared torsion of the body able to change the
quantity, is a constant row: the body places those atoms from its template,
so no parameter moves it.  ``model.restraints.resolve_phase_restraints``
warns at compile with ``RESTRAINT_ON_FIXED_BODY_GEOMETRY`` and keeps the row
(the maintainer's ruling, 2026-11-13).

The rule is a set rule per torsion: the quantity changes unless the
restraint's atoms other than the torsion's two axis atoms all lie in
``moves`` or all lie outside it.  The first test is its verification against
the geometry itself: on a generic body with a chained torsion, for every bond,
bond angle and torsion of its atoms, the rule reports exactly the quantities
that stay put when every torsion twists and the pose and cell move.  The rest
check the seat (compile, before any fit) and each accepting arm.
"""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from rietx import Instrument, PatternData, Refinement
from rietx.crystallography.bodies import add_body, body_fractional
from rietx.crystallography.structure_factor import compile_phase_sites
from rietx.model.forward import compile_model
from rietx.model.restraints import _fixed_body_findings
from rietx.params.derived import cartesian_frame
from rietx.schemas.common import Parameter
from rietx.schemas.structure import (
    AngleRestraint,
    Atom,
    BodyTorsion,
    BondRestraint,
    Cell,
    Phase,
    PlanarityRestraint,
    Structure,
    TetherRestraint,
    TorsionRestraint,
)

CODE = "RESTRAINT_ON_FIXED_BODY_GEOMETRY"
INS = Instrument.debye_scherrer(wavelength=1.5406)
CELL = (8.1, 9.3, 10.2, 86.0, 95.0, 101.0)

#: a bent chain with a side atom and a branch: generic, no symmetry, no atom
#: on any torsion axis
CHAIN = np.array([[0.0, 0.0, 0.0], [1.5, 0.1, 0.0], [2.1, 1.4, 0.2],
                  [3.6, 1.5, 0.6], [4.2, 2.8, 0.4], [2.0, 2.0, -1.2],
                  [-0.6, -1.1, 0.7]])
CHAIN_LABELS = [f"K{i}" for i in range(7)]
#: (axis_a, axis_b, moves); the second torsion's axis atom K3 is moved by the
#: first, so the chain-of-isometries argument is exercised
CHAIN_TORSIONS = [("K1", "K2", ["K3", "K4"]), ("K2", "K3", ["K4"]),
                  ("K0", "K1", ["K5"])]

#: a second body: a bent three-atom unit with no torsion
TRIAD = np.array([[0.0, 0.0, 0.0], [1.2, 0.0, 0.0], [1.6, 1.1, 0.0]])
TRIAD_LABELS = ["T0", "T1", "T2"]


def _phase(restraints=(), *, torsions=CHAIN_TORSIONS) -> Phase:
    """One free atom (index 0), the chain body (1-7), the triad body (8-10)."""
    P = Parameter
    phase = Phase(name="p", space_group="P-1", atoms=[
        Atom(label="Li", species="Li", x=P(value=0.71), y=P(value=0.12), z=P(value=0.63))],
        cell=Cell(**{k: P(value=v) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), CELL, strict=True)}),
        scale=P(value=1e-2, min=0.0, transform="softplus"))
    phase = add_body(phase, "chain", CHAIN_LABELS, ["C"] * 7, CHAIN, (0.3, 0.4, 0.25),
                     orientation=(0.9, 0.1, 0.2, 0.3),
                     torsions=[BodyTorsion(name=f"t{i}", axis=(a, b), moves=m)
                               for i, (a, b, m) in enumerate(torsions)])
    phase = add_body(phase, "triad", TRIAD_LABELS, ["O", "C", "O"], TRIAD,
                     (0.7, 0.2, 0.8))
    return phase.model_copy(update={"restraints": list(restraints)})


def _compile(phase: Phase):
    tt = np.arange(10.0, 40.0, 0.05)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())
    return compile_model(Structure(phases=[phase]), INS, blank, mode="rietveld")


def _index(label: str) -> int:
    return ["Li", *CHAIN_LABELS, *TRIAD_LABELS].index(label)


# ------------------------------------------------ the rule against the geometry
def _cartesian(phase: Phase, *, angles, orientation, origin, cell) -> np.ndarray:
    """The chain body's atoms (Å) with its torsions, pose and cell replaced."""
    body = phase.rigid_bodies[0]
    body = body.model_copy(update={
        "torsions": [t.model_copy(update={"angle": a})
                     for t, a in zip(body.torsions, angles, strict=True)],
        "orientation": orientation,
        "origin": body.origin.model_copy(update={
            c: Parameter(value=v) for c, v in zip("xyz", origin, strict=True)})})
    frac = body_fractional(body, cell)
    return frac @ np.asarray(cartesian_frame(cell), dtype=np.float64).T


def _quantity(x: np.ndarray, idx: tuple[int, ...]) -> float:
    if len(idx) == 2:
        return float(np.linalg.norm(x[idx[1]] - x[idx[0]]))
    if len(idx) == 3:
        u, v = x[idx[0]] - x[idx[1]], x[idx[2]] - x[idx[1]]
        return math.degrees(math.acos(u @ v / (np.linalg.norm(u) * np.linalg.norm(v))))
    a, b, c, d = (x[i] for i in idx)
    b1, b2, b3 = b - a, c - b, d - c
    n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
    return math.degrees(math.atan2(np.linalg.norm(b2) * (b1 @ n2), n1 @ n2))


def _warned(phase: Phase, idx: tuple[int, ...]) -> bool:
    images = [(np.eye(3), np.zeros(3))] * len(idx)
    found = _fixed_body_findings(phase, 0, "test", [i + 1 for i in idx], images)
    assert all(d.code == CODE for d in found) and len(found) <= 1
    return bool(found)


def test_the_rule_warns_on_exactly_what_the_body_holds_fixed():
    """Every bond, angle and torsion over the chain body's atoms: reported if and
    only if it stays put while every torsion twists and the pose and cell move.

    This is the positive control: with the rule removed nothing is reported, and
    each of the 45 fixed quantities fails the assertion (501 change)."""
    phase = _phase()
    rng = np.random.default_rng(1814)
    base = _cartesian(phase, angles=[0.0, 0.0, 0.0],
                      orientation=phase.rigid_bodies[0].orientation,
                      origin=phase.rigid_bodies[0].origin.values(), cell=CELL)
    q = rng.normal(size=4)
    q = q / np.linalg.norm(q) * (1 if q[0] >= 0 else -1)
    moved = _cartesian(phase, angles=rng.uniform(20.0, 70.0, size=3).tolist(),
                       orientation=tuple(q), origin=(0.11, 0.62, 0.43),
                       cell=(8.4, 9.0, 10.7, 88.0, 97.0, 99.0))
    counts = {"warned": 0, "accepted": 0}
    for n in (2, 3, 4):
        for idx in itertools.permutations(range(7), n):
            if n > 2 and idx[0] > idx[-1]:
                continue   # a reversed angle or torsion is the same quantity
            if n == 2 and idx[0] > idx[1]:
                continue
            delta = abs(_quantity(moved, idx) - _quantity(base, idx))
            if n == 4:
                delta = min(delta, 360.0 - delta)
            fixed = delta < 1e-9
            assert fixed or delta > 1e-3, (idx, delta)   # nothing in between
            assert _warned(phase, idx) == fixed, (idx, delta)
            counts["warned" if fixed else "accepted"] += 1
    # both arms are populated, or the check above certifies nothing
    assert counts == {"warned": 45, "accepted": 501}, counts


# ------------------------------------------------------- the seat: compile
@pytest.mark.parametrize("restraint, kind", [
    # K0 off every torsion's moved set but t2's axis; K1 an axis atom
    (BondRestraint(atom_i=_index("K0"), atom_j=_index("K1"), target=1.5, sigma=0.01),
     "bond"),
    # both moved by t0, neither by t1 (K3 is t1's axis) nor t2
    (BondRestraint(atom_i=_index("K3"), atom_j=_index("K4"), target=1.5, sigma=0.01),
     "bond"),
    (AngleRestraint(atom_i=_index("K0"), atom_j=_index("K1"), atom_k=_index("K2"),
                    target_deg=110.0, sigma=1.0), "angle"),
    (TorsionRestraint(atoms=[_index("K6"), _index("K0"), _index("K1"), _index("K2")],
                      target_deg=0.0, sigma=5.0), "torsion"),
    (PlanarityRestraint(atoms=[_index(k) for k in ("K0", "K1", "K2", "K6")],
                        sigma=0.02), "planarity"),
    # a body with no torsion
    (BondRestraint(atom_i=_index("T0"), atom_j=_index("T1"), target=1.2, sigma=0.01),
     "bond"),
])
def test_a_restraint_on_fixed_body_geometry_warns_at_compile_and_keeps_its_row(
        restraint, kind):
    model = _compile(_phase([restraint]))
    (d,) = model.restraints.findings
    assert d.code == CODE and d.level == "warning"
    assert f"The {kind} restraint 0 of phase 'p'" in d.message
    assert d.where and all(w.startswith("p ") for w in d.where)
    assert "keep the row" in d.suggestion
    # the row is in the fit, a constant: the maintainer's ruling is warn, keep it
    assert model.restraints.n_rows >= 1


def test_one_shared_non_identity_image_is_still_one_copy():
    """Every entry at the inversion image: the same copy turned over, reported;
    one entry moved to another image is a contact between two copies, accepted."""
    phase = _phase()
    ops_r, _ = compile_phase_sites(phase).ops[_index("K0")]
    inv = next(k for k, r in enumerate(ops_r) if np.allclose(r, -np.eye(3)))
    chain = [_index(k) for k in ("K6", "K0", "K1", "K2")]
    same = TorsionRestraint(atoms=chain, target_deg=0.0, sigma=5.0,
                            op_indices=[inv] * 4, translations=[(1, 0, 0)] * 4)
    assert [d.code for d in _compile(_phase([same])).restraints.findings] == [CODE]
    split = TorsionRestraint(atoms=chain, target_deg=0.0, sigma=5.0,
                             op_indices=[inv] * 3 + [0], translations=[(1, 0, 0)] * 4)
    assert _compile(_phase([split])).restraints.findings == []


@pytest.mark.parametrize("restraint", [
    # t0 turns K3 and not K0
    BondRestraint(atom_i=_index("K0"), atom_j=_index("K3"), target=3.0, sigma=0.01),
    AngleRestraint(atom_i=_index("K0"), atom_j=_index("K1"), atom_k=_index("K3"),
                   target_deg=100.0, sigma=1.0),
    TorsionRestraint(atoms=[_index(k) for k in ("K0", "K1", "K2", "K3")],
                     target_deg=0.0, sigma=5.0),
    PlanarityRestraint(atoms=[_index(k) for k in ("K0", "K1", "K2", "K3")], sigma=0.02),
    # a free atom, and two bodies
    BondRestraint(atom_i=_index("Li"), atom_j=_index("K0"), target=3.0, sigma=0.1),
    BondRestraint(atom_i=_index("K0"), atom_j=_index("T0"), target=3.0, sigma=0.1),
    # two copies of the body: the second atom a cell along a
    BondRestraint(atom_i=_index("K0"), atom_j=_index("K1"), target=8.0, sigma=0.1,
                  op_index=0, translation=(1, 0, 0)),
    # one-sided rows are not checked
    TetherRestraint(atom_i=_index("K0"), atom_j=_index("K1"), max_distance=2.0, sigma=0.1),
], ids=["bond", "angle", "torsion", "planarity", "free-atom", "two-bodies",
        "two-copies", "tether"])
def test_a_restraint_something_can_move_is_accepted(restraint):
    model = _compile(_phase([restraint]))
    assert model.restraints is not None and model.restraints.n_rows >= 1
    assert model.restraints.findings == []


def test_the_declaration_decides_not_vary():
    """A held torsion still lets its restraint through: the rule reads what the
    body declares, so a stage that holds the twist keeps a constant row, as it
    keeps any row of a held parameter (the scope the maintainer settled on that
    precedent, 2026-11-13).  Without the torsion the same restraint is
    reported."""
    bond = BondRestraint(atom_i=_index("K0"), atom_j=_index("K3"), target=3.0, sigma=0.01)
    phase = _phase([bond])
    assert not any(t.vary for t in phase.rigid_bodies[0].torsions)
    assert _compile(phase).restraints.findings == []
    fewer = _compile(_phase([bond], torsions=CHAIN_TORSIONS[1:]))
    assert [d.code for d in fewer.restraints.findings] == [CODE]


def test_a_fit_runs_and_the_warning_reaches_the_result():
    bond = BondRestraint(atom_i=_index("K0"), atom_j=_index("K1"), target=1.5, sigma=0.01)
    tt = np.arange(10.0, 40.0, 0.05)
    pattern = PatternData(two_theta=tt.tolist(), intensity=(100.0 + 0.0 * tt).tolist())
    ref = Refinement(Structure(phases=[_phase([bond])]), INS, history=False)
    result = ref.fit(pattern, plan="mccusker_default")
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) == 1 and found[0].level == "warning"
    assert "Drop the restraint" in found[0].suggestion


def test_a_joint_fit_tells_the_warning_once_at_the_top_level():
    """The joint twin of the test above (WP-1995): every pattern compiles the
    one declaration and finds the same, so the warning is told once, on
    ``RefinementResult.diagnostics``, and on no pattern's list."""
    from rietx.joint import JointRefinement

    bond = BondRestraint(atom_i=_index("K0"), atom_j=_index("K1"), target=1.5, sigma=0.01)
    tt = np.arange(10.0, 40.0, 0.05)
    pattern = PatternData(two_theta=tt.tolist(), intensity=(100.0 + 0.0 * tt).tolist())
    joint = JointRefinement(Structure(phases=[_phase([bond])]),
                                     [INS, INS.model_copy(deep=True)])
    result = joint.fit([pattern, pattern], plan="mccusker_default")
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) == 1 and found[0].level == "warning"
    assert "Drop the restraint" in found[0].suggestion
    assert not [d for h in result.patterns for d in h.diagnostics if d.code == CODE]



# ------------------------------------------------------- a Z-matrix body
@pytest.mark.parametrize("labels, kind", [
    (("C0", "C1"), "bond"),          # line 1's r
    (("O2", "C1", "C0"), "angle"),   # line 2's angle
], ids=["bond", "angle"])
def test_a_z_body_is_not_reported_and_the_same_template_without_its_zmatrix_is(
        labels, kind):
    """A restraint on a Z-matrix body's freed internal raises no finding: the
    line's length or angle changes it, as a declared torsion would (the design
    review's M20: no structural finding on a Z body).  The same restraint on
    the same template with the Z-matrix dropped, a body with no Z-matrix and
    no torsion, still warns."""
    from rietx.schemas.structure import RigidBody
    from tests.test_zmatrix_body import zbody_structure

    zphase = zbody_structure(vary=True).phases[0]
    zbody = zphase.rigid_bodies[0]
    assert zbody.zmatrix and not zbody.torsions
    plain = RigidBody.model_validate(
        {**zbody.model_dump(), "zmatrix": [], "zmatrix_origin": (0.0, 0.0, 0.0)})
    assert plain.template == zbody.template
    idx = [[a.label for a in zphase.atoms].index(lab) for lab in labels]
    restraint = (BondRestraint(atom_i=idx[0], atom_j=idx[1], target=1.51, sigma=0.01)
                 if kind == "bond" else
                 AngleRestraint(atom_i=idx[0], atom_j=idx[1], atom_k=idx[2],
                                target_deg=109.5, sigma=1.0))
    tt = np.arange(10.0, 40.0, 0.05)
    blank = PatternData(two_theta=tt.tolist(), intensity=np.zeros_like(tt).tolist())

    def findings(body):
        phase = zphase.model_copy(update={"rigid_bodies": [body],
                                          "restraints": [restraint]})
        model = compile_model(Structure(phases=[phase]), INS, blank, mode="rietveld")
        assert model.restraints.n_rows >= 1
        return [d.code for d in model.restraints.findings]

    assert findings(zbody) == []
    assert findings(plain) == [CODE]


def test_a_restraint_across_a_site_body_and_its_image_is_one_copy():
    """#1987, the fixed-geometry reading of one molecule (WP-1816): on the
    half chain about the P-1 centre, the bond C1x–C1x′ through the centre and
    the angle C2x–C1x–C1x′ join the stored atoms to their own inverted image,
    so the body holds both fixed and they are reported.  The same bond to the
    image a cell along a is a contact between two molecules, accepted, and so
    is the bond through the centre of a body with a torsion, which this
    reading leaves alone."""
    import tests.test_one_sided_restraints as tos

    def codes(phase, restraint):
        phase = phase.model_copy(update={"restraints": [restraint]})
        return [d.code for d in _compile(phase).restraints.findings]
    phase = tos._half_chain()
    labels = [a.label for a in phase.atoms]
    c1, c2 = labels.index("C1x"), labels.index("C2x")
    inv = next(k for k, r in enumerate(compile_phase_sites(phase).ops[c1][0])
               if np.allclose(r, -np.eye(3)))
    bond = BondRestraint(atom_i=c1, atom_j=c1, target=1.5, sigma=0.01, op_index=inv)
    angle = AngleRestraint(atom_i=c2, atom_j=c1, atom_k=c1, target_deg=112.0,
                           sigma=1.0, op_index_i=0, op_index_k=inv)
    assert codes(phase, bond) == [CODE]
    assert codes(phase, angle) == [CODE]
    far = bond.model_copy(update={"translation": (1, 0, 0), "target": 9.0})
    assert codes(phase, far) == []
    assert codes(tos._half_chain(torsion=True), bond) == []
