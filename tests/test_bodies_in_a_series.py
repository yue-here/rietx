"""Rigid bodies in a series (WP-1811): the orientation on every pattern.

A body's rotation DOFs are increments a commit zeroes, so before this WP every
``SeriesEntry`` read 0.0 for them and no orientation reached the result.
:attr:`SeriesEntry.bodies` now carries each body's quaternion, kept continuous
along the chain, the turn from the chain's first accepted pattern with its
esd, and each torsion's angle; ``direction_gaps`` gains an orientation row
that compares the two chains modulo the body's proper point group and names
the element it used, relabelling the body's atom rows by it.

The known answers are planted: three-pattern C₆Br ramps (WP-1803's body,
``tests/test_rigid_body.py``) turned by 0, s and 2s about one axis.  Each
chain starts near its own first pattern (WP-1811 § Acceptance (a)): the
forward chain from a model 2° off pattern 0, and at s = 3° pattern 2 is
within 8° of it.  The negative arms: the canonical stored sign jumps at
w = 0, a gap taken on raw components reads a turn of 3° as hundreds, and an
element can only relabel, never hide a real difference.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest

from rietx.crystallography import rotation
from rietx.crystallography.bodies import (
    add_body,
    body_line,
    body_rotations,
    place_body_atoms,
)
from rietx.crystallography.twins import renumber_entry
from rietx.refine import Refinement
from rietx.schemas.common import Parameter
from rietx.schemas.results import RefinedParameter
from rietx.schemas.sequential import (
    BodyOrientation,
    SeriesEntry,
    SeriesResult,
    TorsionAngle,
    _own_path,
)
from rietx.schemas.structure import (
    AnisoU,
    Atom,
    BodyTorsion,
    Cell,
    Phase,
    Structure,
    ValueRestraint,
    ZLine,
)
from rietx.sequential import (
    SequentialRefinement,
    _body_elements,
    _built,
    _carry_into,
    _increment_refined,
    _orient_along,
    _orientation_gaps,
    _SeriesNumbering,
    _turn_between,
    _where_in_series_numbering,
)
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_rigid_body import (
    BODY_GLOBS,
    INS,
    OUT,
    Q_TRUE,
    _angle_deg,
    _cell,
    _save_fit_png,
    _turned,
    body_structure,
    c6br,
    dibromoacetylene,
    linear_structure,
    synthesize,
    two_body_structure,
)

AXIS = (0.3, 0.8, -0.5)            # the ramp axis of WP-1811's rerun
BODY = "phases.0.rigid_bodies.0"
ROT = f"{BODY}.rotation"
PLAN = RefinementPlan(stages=[Stage("body", BODY_GLOBS, max_iter=200)])
#: the half turn about the C–Br line, C₆Br's one proper element besides E
C2_X = (0.0, 1.0, 0.0, 0.0)


def _ramp(step: float, base_q, n: int = 3, axis=AXIS, start_axis=(1, 0, 0),
          origin=(0.318, 0.42, 0.27)):
    truths = [_turned(base_q, k * step, axis) for k in range(n)]
    patterns = [synthesize(body_structure(q), seed=3 + k) for k, q in enumerate(truths)]
    start = body_structure(_turned(truths[0], 2.0, start_axis), origin=origin)
    return truths, patterns, start


def _fit(step, base_q, *, direction="both", **kw):
    truths, patterns, start = _ramp(step, base_q, **kw)
    seq = SequentialRefinement(start, INS)
    return truths, seq, seq.fit(patterns, plan=PLAN, direction=direction)


def _stored(seq) -> list[np.ndarray]:
    return [np.asarray(s.phases[0].rigid_bodies[0].orientation)
            for s in seq.fitted_structures.values()]


# ------------------------------------------------------- acceptance (a)
def test_the_record_reads_the_planted_turns_within_three_esd():
    """Acceptance (a) on WP-1811's 3° ramp, both chains: each pattern's turn
    from the chain's first pattern is k·3° within 3 esd, the reference's turn
    is 0 with no esd, and the record's covariance is the one the
    ``rotation.k`` rows were read from (its diagonal is their esd²)."""
    _, seq, result = _fit(3.0, Q_TRUE)
    for chain in (result, result.backward):
        assert [e.index for e in chain.entries] == [0, 1, 2]
        for e in chain.entries:
            row = e.body()
            assert row.path == BODY and row.name == "c6br" and row.reference == 0
            planted = 3.0 * e.index
            if e.index == 0:
                assert row.turn == 0.0 and row.turn_esd is None
                continue
            assert abs(row.turn - planted) < 3.0 * row.turn_esd, (e.index, row.turn)
            assert 0.0 < row.turn_esd < 0.1
            np.testing.assert_allclose(
                np.sqrt(np.diag(row.covariance)),
                [e.stderr(f"{ROT}.{k}") for k in range(3)], rtol=1e-12)
    # the trajectory copies the record
    traj = result.body_trajectory()
    assert traj.path == f"{BODY}.turn"
    assert traj.value == [e.body().turn for e in result.entries]
    assert traj.stderr == [e.body().turn_esd for e in result.entries]
    assert result.body_trajectory("c6br").value == traj.value
    # the obs/calc/diff of each pattern (WP-1811's task list)
    for k, res in enumerate(seq.results_):
        _save_fit_png(res, f"bodies_in_a_series_ramp3_p{k}")
        assert (OUT / f"bodies_in_a_series_ramp3_p{k}.png").stat().st_size > 0


def test_the_quaternion_stays_continuous_across_w_zero():
    """Acceptance (a) across w = 0: a body turned 178.5° about the ramp axis
    and stepped by 3°.  The stored canonical quaternion flips every
    component between patterns 0 and 1 (dot −0.9997, WP-1811's rerun); the
    record's does not.  The negative arms: a step read on the stored
    components is a vector of length ≈ 2 for a 3° turn, and one read on the
    rotation vectors' components is ≈ 357°."""
    _, seq, result = _fit(3.0, _turned((1.0, 0.0, 0.0, 0.0), 178.5, AXIS))
    stored = _stored(seq)
    record = [np.asarray(e.body().quaternion) for e in result.entries]
    assert float(stored[0] @ stored[1]) < -0.999          # the canonical jump
    assert max(abs(stored[0] - stored[1])) > 1.5
    for k in range(2):
        assert float(record[k] @ record[k + 1]) > 0.999
        # the record and the stored form are one rotation
        assert _angle_deg(record[k + 1], stored[k + 1]) < 1e-9
    for e in result.entries[1:]:
        row = e.body()
        assert abs(row.turn - 3.0 * e.index) < 3.0 * row.turn_esd
    # the raw-component readings of the 3° step between patterns 0 and 1
    step = _angle_deg(stored[1], stored[0])
    assert abs(step - 3.0) < 0.2
    w0, w1 = (np.asarray(rotation.vector_from_quaternion(q)) for q in stored[:2])
    assert math.degrees(float(np.linalg.norm(w1 - w0))) > 350.0
    assert float(np.linalg.norm(stored[1] - stored[0])) > 1.99
    # the backward chain's record is continuous too, walked the other way
    back = [np.asarray(e.body().quaternion) for e in result.backward.entries]
    assert all(float(back[k] @ back[k + 1]) > 0.999 for k in range(2))


def test_a_one_direction_body_ramp_reads_its_turns():
    """The carry into a body with one free turn direction composes before
    the stage (WP-1811 ``### Inherited``, 2026-12-13): a ramp about the
    Cartesian x axis with ``rotation.0`` alone free reads 3° and 6° within
    3 esd, and the record's covariance has the held directions at zero."""
    globs = BODY_GLOBS[:3] + [f"{ROT}.0"]
    _, patterns, start = _ramp(3.0, Q_TRUE, axis=(1, 0, 0))
    seq = SequentialRefinement(start, INS)
    result = seq.fit(patterns, plan=RefinementPlan(stages=[
        Stage("body", globs, max_iter=200)]))
    for e in result.entries[1:]:
        row = e.body()
        cov = np.asarray(row.covariance)
        assert cov[0, 0] > 0.0 and np.count_nonzero(cov) == 1
        assert abs(row.turn - 3.0 * e.index) < 3.0 * row.turn_esd


def test_the_turn_esd_matches_a_fresh_solve():
    """The series' turn esd against a fresh solve: pattern 2 fitted alone,
    started from the chain's pattern-0 answer, reaches the same orientation,
    and the turn esd built from its own covariance matches the chain's.  The
    carry, the commit's re-chart and the record reach the number a single fit
    gives.  Measured on darwin/arm64, 2026-12-22: the orientations 5.9e-5°
    apart (0.0017 of the turn's esd), the esds 3.6e-6 relative; the bars sit
    6× and 280× outside, and Linux met them the same day."""
    from rietx import Refinement
    from rietx.sequential import _body_orientations, _turn_esd

    _, patterns, start = _ramp(3.0, Q_TRUE)
    seq = SequentialRefinement(start, INS)
    result = seq.fit(patterns, plan=PLAN)
    ref_row, row = result.entries[0].body(), result.entries[2].body()
    fresh = Refinement(seq.fitted_structures[0], INS, history=False)
    fit = fresh.fit(patterns[2], plan=PLAN)
    (own,) = _body_orientations(fresh, fit)
    assert _angle_deg(own.quaternion, row.quaternion) < 0.01 * row.turn_esd
    phi = _turn_between(own.quaternion, ref_row.quaternion)
    esd = math.degrees(_turn_esd(phi, own.covariance, ref_row.covariance))
    assert esd == pytest.approx(row.turn_esd, rel=1e-3)


@pytest.mark.slow
def test_the_turn_esd_matches_the_scatter_over_noise():
    """The esd's meaning, measured: 100 Poisson realisations of the 3° ramp.
    The turns' scatter matches the esd propagated from each fit's
    covariance before the Bérar-Lelann factor every rietx esd carries
    (``RefinedParameter.stderr_uncorrected``), within the sampling band of
    a standard deviation from 100 draws (±0.14 at 95 %); the mean turn sits
    on the planted one.  Measured at N = 200 on 2026-12-22: 0.976 and 1.024;
    against the reported esd, 0.737 and 0.771."""
    from rietx.sequential import _turn_esd

    truths = [_turned(Q_TRUE, 3.0 * k, AXIS) for k in range(3)]
    turns, raw = [], []

    def inflation(e):
        p = next(p for p in e.parameters if p.path == f"{ROT}.0")
        return p.stderr / p.stderr_uncorrected

    for r in range(100):
        patterns = [synthesize(body_structure(q), seed=1000 + 3 * r + k)
                    for k, q in enumerate(truths)]
        start = body_structure(_turned(truths[0], 2.0, (1, 0, 0)),
                               origin=(0.318, 0.42, 0.27))
        result = SequentialRefinement(start, INS).fit(patterns, plan=PLAN)
        e0 = result.entries[0]
        turns.append([e.body().turn for e in result.entries[1:]])
        raw.append([math.degrees(_turn_esd(
            _turn_between(e.body().quaternion, e0.body().quaternion),
            np.asarray(e.body().covariance) / inflation(e) ** 2,
            np.asarray(e0.body().covariance) / inflation(e0) ** 2))
            for e in result.entries[1:]])
    turns, raw = np.asarray(turns), np.asarray(raw)
    for k in range(2):
        ratio = turns[:, k].std(ddof=1) / raw[:, k].mean()
        assert abs(ratio - 1.0) < 0.2, (k, ratio)
        sem = turns[:, k].std(ddof=1) / math.sqrt(len(turns))
        assert abs(turns[:, k].mean() - 3.0 * (k + 1)) < 3.0 * sem


# ------------------------------------------------------- acceptance (b)
def test_two_chains_that_agree_modulo_the_element_read_no_gap():
    """Acceptance (b): C₆Br spun 180° about its own C–Br line in 15° steps
    ends in its first arrangement of atoms, relabelled.  The forward chain
    follows the spin; the backward chain, started cold on the last pattern
    from the same model, finds the unspun labelling there, so at every
    pattern the two orientations differ by the half turn about the C–Br
    line.  The orientation row names that element and reads no gap, and the
    ring atoms' rows, relabelled by it, read none either.  The negative
    arms: by the identity the orientations are ≈ 180° apart and atom C1 of
    one chain is ångströms from atom C1 of the other."""
    line = (np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
            @ np.array([1.0, 0.0, 0.0]))
    _, patterns, start = _ramp(15.0, Q_TRUE, n=13, axis=line,
                                    start_axis=(0, 0, 1))
    seq = SequentialRefinement(start, INS)
    result = seq.fit(patterns, plan=PLAN, direction="both")
    rows = [g for g in result.direction_gaps if g.path == f"{BODY}.orientation"]
    assert len(rows) == 13
    for g in rows:
        np.testing.assert_allclose(g.element, C2_X, atol=1e-12)
        assert g.gap < 0.01 and abs(g.gap_esd) < 1.0
    atoms = [g for g in result.direction_gaps if g.backward_path is not None]
    assert atoms and all(g.element == rows[0].element for g in atoms)
    assert all(abs(g.gap_esd) < 1.0 for g in atoms if g.gap_esd is not None)
    # C1 ↔ C5 and C2 ↔ C4 under the half turn (``body_rotations``)
    assert {g.path.rsplit(".", 1)[0]: g.backward_path.rsplit(".", 1)[0]
            for g in atoms} == {"phases.0.atoms.C1": "phases.0.atoms.C5",
                                "phases.0.atoms.C5": "phases.0.atoms.C1",
                                "phases.0.atoms.C2": "phases.0.atoms.C4",
                                "phases.0.atoms.C4": "phases.0.atoms.C2"}
    # the negative arms, by the identity
    f, b = result.entries[6].body(), result.backward.entries[6].body()
    assert math.degrees(float(np.linalg.norm(
        _turn_between(f.quaternion, b.quaternion)))) > 179.0
    fa = seq.fitted_structures[6].phases[0].atoms[1]
    ba = seq.backward_fitted_structures[6].phases[0].atoms[1]
    assert max(abs(getattr(fa, c).value - getattr(ba, c).value) for c in "xyz") > 0.05


# ------------------------------------------------------- acceptance (c)
def test_a_backward_chain_in_a_false_minimum_keeps_its_gap():
    """Acceptance (c), from WP-1811's 2026-12-02 rerun: at s = 15° the
    backward chain starts cold on pattern 2, 32° from its truth, and
    converges into a false minimum.  The orientation row reports tens of
    degrees at many esd whatever element it takes, and the atom rows still
    catch it: the element cannot hide a real difference."""
    _, seq, result = _fit(15.0, Q_TRUE, origin=(0.31, 0.42, 0.27))
    back = {e.index: e for e in result.backward.entries}
    assert back[2].statistics.rwp > 10 * result.entries[2].statistics.rwp
    rows = {g.index: g for g in result.direction_gaps
            if g.path == f"{BODY}.orientation"}
    for k in (1, 2):
        assert rows[k].gap > 30.0 and rows[k].gap_esd > 5.0
        atoms = [abs(g.gap_esd) for g in result.direction_gaps
                 if g.index == k and ".atoms." in g.path and g.gap_esd is not None]
        assert max(atoms) > 5.0
    assert rows[0].gap < 0.01


#: a planted row is one its pattern measured, to 0.1° about every axis
COV = (np.eye(3) * math.radians(0.1) ** 2).tolist()


def _entry(index, q, cov=COV, torsions=()):
    return SeriesEntry(index=index, label=f"p{index}", bodies=[BodyOrientation(
        path=BODY, name="c6br", quaternion=tuple(q), covariance=cov,
        torsions=[TorsionAngle(name=n, angle=a, stderr=0.5) for n, a in torsions])])


def _elements():
    s = body_structure(Q_TRUE)
    ph = s.phases[0]
    body = ph.rigid_bodies[0]
    return {("phases.0", "c6br"): (body_line(body),
                   [(g, p, tuple(rotation.canonical_quaternion(
                       rotation.quaternion_from_matrix(g)))) for g, p in body_rotations(ph, body)],
                   [f"phases.0.atoms.{a.label}" for a in ph.atoms],
                   [{}] * 7, _built(body, ph.atoms))}


@pytest.mark.parametrize("relabel", [False, True])
def test_a_planted_difference_survives_the_element(relabel):
    """Acceptance (c) on planted orientations, no fit: the backward body is
    the forward one turned a further 5° about the body's normal, and, in the
    second case, relabelled by the half turn about the C–Br line as well.
    Both read a 5° gap: the element takes the relabelling away and never the
    real turn.  Turned 90° instead, the gap is 90° whichever element."""
    r = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
    for deg, want in ((5.0, 5.0), (90.0, 90.0)):
        g = np.asarray(rotation.matrix_from_vector(math.radians(deg) * np.array([0, 0, 1.0])))
        if relabel:
            g = g @ np.diag([1.0, -1.0, -1.0])
        qb = rotation.canonical_quaternion(rotation.quaternion_from_matrix(r @ g))
        fwd = SeriesResult(entries=[_entry(0, Q_TRUE)])
        bwd = SeriesResult(entries=[_entry(0, qb)])
        (row,), relabelled = _orientation_gaps(fwd, bwd, _elements())
        assert row.gap == pytest.approx(want, abs=1e-9)
        assert row.gap_esd == pytest.approx(want / (0.1 * math.sqrt(2.0)), rel=1e-9)
        np.testing.assert_allclose(row.element, C2_X if relabel else (1, 0, 0, 0),
                                   atol=1e-12)
        assert bool(relabelled) == relabel


# ------------------------------------------------------- the record's rules
@pytest.mark.parametrize("why", ["diverged", "explains nothing"])
def test_the_chain_sets_sign_reference_and_torsion_continuity_in_series_order(why):
    """``_orient_along`` on planted rows: the reference is the first
    accepted pattern in series order (a pattern 0 that diverged, or whose
    phases explain nothing of it, is not one), the
    sign follows the previous accepted pattern, and a torsion stored as 179°
    then −179° reads 179°, 181°."""
    qa = np.asarray(Q_TRUE)
    qb = -np.asarray(_turned(Q_TRUE, 3.0, AXIS))
    entries = [_entry(0, qa, torsions=[("t", 170.0)]),
               _entry(1, qa, torsions=[("t", 179.0)]),
               _entry(2, qb, torsions=[("t", -179.0)])]
    if why == "diverged":
        entries[0].status = "diverged"
    else:
        entries[0].carried = False
    _orient_along(entries, {("phases.0", "c6br"): None}, {})
    rows = [e.body() for e in entries]
    assert [r.reference for r in rows] == [1, 1, 1]
    assert float(np.asarray(rows[2].quaternion) @ qa) > 0.99
    assert rows[2].turn == pytest.approx(3.0, abs=1e-9)
    assert rows[1].turn == 0.0 and rows[1].turn_esd is None
    assert [r.torsions[0].angle for r in rows] == [170.0, 179.0, 181.0]


def test_a_torsion_absent_from_one_pattern_stays_continuous():
    """The body lacks the torsion on pattern 1; pattern 2's -178° is read
    against pattern 0's 178°, as the quaternion's sign is over such a gap."""
    entries = [_entry(0, Q_TRUE, torsions=[("t", 178.0)]), _entry(1, Q_TRUE),
               _entry(2, Q_TRUE, torsions=[("t", -178.0)])]
    _orient_along(entries, {("phases.0", "c6br"): None}, {})
    assert [[t.angle for t in e.body().torsions] for e in entries] == [[178.0], [], [182.0]]


def test_a_gap_of_zero_without_an_esd_has_no_size():
    """Two equal orientations and angles with no covariance: the gap is 0 and
    its size unmeasured, as on a parameter's row; it read 0 esd."""
    chains = [SeriesResult(entries=[_entry(0, Q_TRUE, cov=None, torsions=[("t", 30.0)])])
              for _ in range(2)]
    for chain in chains:
        chain.entries[0].bodies[0].torsions[0].stderr = None
    done = {0: {("phases.0", "c6br"), ("phases.0", "c6br", "t")}}
    rows, _ = _orientation_gaps(*chains, _elements(), None, (done, done))
    assert [g.gap for g in rows] == pytest.approx([0.0, 0.0], abs=1e-9)      # an angle's rounding
    assert [g.gap_esd for g in rows] == [None, None]


def test_a_torsion_row_is_compared_modulo_a_turn():
    fwd = SeriesResult(entries=[_entry(0, Q_TRUE, torsions=[("t", 179.0)])])
    bwd = SeriesResult(entries=[_entry(0, Q_TRUE, torsions=[("t", -179.0)])])
    rows, _ = _orientation_gaps(fwd, bwd, _elements())
    (tor,) = [g for g in rows if g.path == f"{BODY}.torsions.0.angle"]
    assert tor.gap == pytest.approx(-2.0)
    assert tor.gap_esd == pytest.approx(-2.0 / math.hypot(0.5, 0.5))


def test_a_torsion_refined_early_and_held_last_keeps_its_row():
    """Neither chain has an esd on the angle nor a measured orientation, and
    their fits did refine the twist: the 175° between them is reported.  With
    no stage that refined it, both hold the declared angle and there is no
    row."""
    fwd, bwd = (SeriesResult(entries=[_entry(0, Q_TRUE, cov=None, torsions=[("t", a)])])
                for a in (30.0, -145.0))
    for chain in (fwd, bwd):
        chain.entries[0].bodies[0].torsions[0].stderr = None
    twist = {0: {("phases.0", "c6br", "t")}}
    rows, _ = _orientation_gaps(fwd, bwd, _elements(), None, (twist, twist))
    assert [(g.path, g.gap, g.gap_esd) for g in rows] == [
        (f"{BODY}.torsions.0.angle", pytest.approx(175.0), None)]
    assert _orientation_gaps(fwd, bwd, _elements(), None, (twist, {}))[0] == []


@pytest.mark.parametrize("change", ["axis", "ring", "order", "one_chain"])
def test_a_body_a_hook_rebuilt_keeps_the_symmetry_it_was_fitted_with(change):
    """A hook that puts another species on the C2 axis or on the whole ring, or
    lists the atoms in another order, leaves the half turn a symmetry: two
    chains it relates agree, and the atoms are named by their own labels.
    Rebuilt in one chain alone, the bodies differ and only the identity
    compares them."""
    declared = body_structure(Q_TRUE)
    r = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
    models = []
    for side in (0, 1):
        s = body_structure(Q_TRUE)
        body, atoms = s.phases[0].rigid_bodies[0], s.phases[0].atoms
        if change == "ring":
            for a in atoms[:6]:
                a.species = "N"
        elif change == "order":
            for listed in (body.atoms, body.template):
                listed[0], listed[1] = listed[1], listed[0]
        elif change == "axis" or side == 0:
            atoms[6].species = "Cl"
        models.append({0: s})
    (row,), relabelled = _orientation_gaps(
        SeriesResult(entries=[_entry(0, Q_TRUE)]),
        SeriesResult(entries=[_entry(0, _turned(Q_TRUE, 180.0, r @ [1.0, 0.0, 0.0]))]),
        _body_elements(declared), tuple(models))
    if change == "one_chain":
        assert row.gap == pytest.approx(180.0, abs=1e-6) and not relabelled
        return
    assert row.gap < 1e-6
    pairs = {(1, 5), (5, 1), (2, 4), (4, 2)}
    assert {(a, b[0]) for a, b in relabelled[0].items()} == {
        (f"phases.0.atoms.C{j}", f"phases.0.atoms.C{k}") for j, k in pairs}


def test_the_record_round_trips_through_json():
    _, _, result = _fit(3.0, Q_TRUE, direction="forward")
    back = SeriesResult.model_validate_json(result.model_dump_json())
    assert back.entries[2].body() == result.entries[2].body()


def test_a_linear_body_turn_is_the_angle_between_its_lines():
    """A turn about a linear body's own line moves no atom, so its turn is
    the angle between the two lines: a 90° spin about the line reads 0°,
    a 4° tilt reads 4°."""
    s = linear_structure(Q_TRUE)
    line = body_line(s.phases[0].rigid_bodies[0])
    lab = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE))) @ line
    spun = _turned(Q_TRUE, 90.0, lab)
    tilted = _turned(spun, 4.0, np.cross(lab, (1.0, 0.0, 0.0)))
    assert np.linalg.norm(_turn_between(spun, Q_TRUE, line)) < 1e-12
    assert math.degrees(float(np.linalg.norm(_turn_between(tilted, Q_TRUE, line)))) \
        == pytest.approx(4.0, abs=1e-9)
    assert math.degrees(float(np.linalg.norm(_turn_between(spun, Q_TRUE)))) \
        == pytest.approx(90.0, abs=1e-9)


# ------------------------------------------------------- the point group
def _ring_phase(points, species, labels=None, **kw):
    seed = Atom(label="seed", species="C", x=Parameter(value=0.0),
                y=Parameter(value=0.0), z=Parameter(value=0.0))
    phase = Phase(name="b", space_group="P-1", cell=_cell(), atoms=[seed],
                  scale=Parameter(value=1e-2))
    labels = labels or [f"A{i}" for i in range(len(points))]
    return add_body(phase, "b", labels, species, np.asarray(points), (0.31, 0.42, 0.27),
                    orientation=Q_TRUE, **kw)


def test_body_rotations_finds_each_bodys_proper_point_group():
    """C₆Br: E and the half turn about C–Br (C₂ᵥ's proper part).  A
    six-carbon ring: D₆'s 12, also typed to three decimals.  Br–C≡C–Br: E
    and the half turn across the line; Br–C≡N: E alone.  A torsion off the
    C₂ axis, or a Z-matrix template, leaves E alone."""
    ph = body_structure(Q_TRUE).phases[0]
    got = body_rotations(ph, ph.rigid_bodies[0])
    assert len(got) == 2 and got[0][1] == tuple(range(7))
    assert got[1][1] == (0, 5, 4, 3, 2, 1, 6)
    ring = np.array([[1.39 * math.cos(k * math.pi / 3), 1.39 * math.sin(k * math.pi / 3), 0.0]
                     for k in range(6)])
    for pts in (ring, np.round(ring, 3)):
        ph = _ring_phase(pts, ["C"] * 6)
        assert len(body_rotations(ph, ph.rigid_bodies[0])) == 12
    ph = linear_structure(Q_TRUE).phases[0]
    assert len(body_rotations(ph, ph.rigid_bodies[0])) == 2
    ph = _ring_phase(dibromoacetylene()[:3], ["Br", "C", "N"])
    assert len(body_rotations(ph, ph.rigid_bodies[0])) == 1
    # a torsion turning C2 and C3 about C1–C4, whose axis no element fixes
    labels = [f"C{i}" for i in range(6)] + ["Br"]
    ph = _ring_phase(c6br(), ["C"] * 6 + ["Br"], labels=labels, torsions=[
        BodyTorsion(name="t", axis=("C1", "C4"), moves=["C2", "C3"])])
    assert len(body_rotations(ph, ph.rigid_bodies[0])) == 1
    # a torsion about the C₂ axis itself keeps the half turn
    ph = _ring_phase(c6br(), ["C"] * 6 + ["Br"], labels=labels, torsions=[
        BodyTorsion(name="t", axis=("C0", "Br"), moves=["C1", "C5"])])
    assert len(body_rotations(ph, ph.rigid_bodies[0])) == 2
    body = ph.rigid_bodies[0]
    zbody = body.model_copy(update={"zmatrix": [ZLine(atom=a) for a in body.atoms]})
    assert len(body_rotations(ph, zbody)) == 1


def test_bodies_are_joined_by_name_never_by_list_place():
    """A ``prepare`` hook that removes a body ahead of another moves its
    place in ``Phase.rigid_bodies``; the record joins rows by phase and body
    name, so each body's turn is its own (both turned 0° here), never one
    body's against the other's."""
    qa, qb = np.asarray(Q_TRUE), np.asarray(_turned(Q_TRUE, 90.0, AXIS))

    def row(b, name, q):
        return BodyOrientation(path=f"phases.0.rigid_bodies.{b}", name=name,
                               quaternion=tuple(q), covariance=COV)
    entries = [SeriesEntry(index=0, label="p0", bodies=[row(0, "a", qa), row(1, "b", qb)]),
               SeriesEntry(index=1, label="p1", bodies=[row(0, "b", qb), row(1, "a", qa)])]
    _orient_along(entries, {}, {})
    assert all(r.turn < 1e-9 for r in entries[1].bodies)
    assert [r.reference for r in entries[1].bodies] == [0, 0]


def test_an_end_to_end_flip_of_a_linear_body_reads_a_half_turn():
    """Exactly antiparallel lines are 180° apart, whichever perpendicular
    axis the half turn is taken about."""
    line = np.array([0.0, 0.0, 1.0])
    flip = (0.0, 1.0, 0.0, 0.0)            # a half turn about x
    phi = _turn_between(flip, (1.0, 0.0, 0.0, 0.0), line)
    assert math.degrees(float(np.linalg.norm(phi))) == pytest.approx(180.0, abs=1e-12)


# ------------------------------------------- what an element may take away
def _half_turned(**changed):
    """C₆Br, one ring atom changed, and the gap of two chains a half turn
    about the C–Br line apart: ``(gap, element, relabelled)``."""
    s = body_structure(Q_TRUE)
    atom = s.phases[0].atoms[1]
    for name, value in changed.items():
        setattr(atom, name, value)
    r = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
    (row,), relabelled = _orientation_gaps(
        SeriesResult(entries=[_entry(0, Q_TRUE)]),
        SeriesResult(entries=[_entry(0, _turned(Q_TRUE, 180.0, r @ [1.0, 0.0, 0.0]))]),
        _body_elements(s))
    return row.gap, row.element, relabelled


@pytest.mark.parametrize("changed", [
    {"occ": Parameter(value=0.1)}, {"biso": Parameter(value=5.0)},
    {"aniso": AnisoU.from_values((0.01, 0.02, 0.03, 0.0, 0.0, 0.0))}],
    ids=["occ", "biso", "aniso"])
def test_an_element_never_swaps_atoms_that_differ(changed):
    """Two atoms of one species with another occupancy or displacement are not
    one atom: the half turn that swaps them makes another crystal, and the two
    chains are 180° apart, not in agreement."""
    gap, element, relabelled = _half_turned(**changed)
    assert gap == pytest.approx(180.0, abs=1e-6)
    assert element == (1.0, 0.0, 0.0, 0.0) and not relabelled
    # the control: with nothing changed the half turn is taken away
    gap, element, relabelled = _half_turned()
    assert gap < 1e-6 and element != (1.0, 0.0, 0.0, 0.0) and relabelled


def test_a_refined_occupancy_is_compared_under_the_element():
    """Where both chains refined both occupancies, the relabelled atom rows
    compare them, so the declared values do not stop the element; where one of
    the pair was refined, no row compares it with the other and they do."""
    def entry(q, paths):
        e = _entry(0, q)
        e.parameters = [RefinedParameter(path=p, value=0.5, stderr=0.01) for p in paths]
        return SeriesResult(entries=[e])
    s = body_structure(Q_TRUE)
    s.phases[0].atoms[1].occ.value = 0.1
    r = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
    qb = _turned(Q_TRUE, 180.0, r @ [1.0, 0.0, 0.0])
    both = ["phases.0.atoms.C1.occ", "phases.0.atoms.C5.occ"]
    for paths, want in ((both, 0.0), (both[:1], 180.0)):
        (row,), _ = _orientation_gaps(entry(Q_TRUE, paths), entry(qb, paths),
                                      _body_elements(s))
        assert row.gap == pytest.approx(want, abs=1e-6)


# ------------------------------------------------- naming a body in a series
def _named(place, name, turn, phase=0):
    return BodyOrientation(path=f"phases.{phase}.rigid_bodies.{place}", name=name,
                           quaternion=(1.0, 0.0, 0.0, 0.0), turn=turn)


def test_a_body_name_two_phases_share_is_refused():
    """The first match gave one phase's turn on one pattern and the other
    phase's on the next; the refusal lists the paths that tell them apart."""
    series = SeriesResult(entries=[
        SeriesEntry(index=0, label="p0", bodies=[_named(0, "SO4", 10.0),
                                                 _named(0, "SO4", 20.0, phase=1)]),
        SeriesEntry(index=1, label="p1", bodies=[_named(0, "SO4", 21.0, phase=1)])])
    with pytest.raises(ValueError, match=r"phases\.0\.rigid_bodies\.0.*phases\.1"):
        series.body_trajectory("SO4")
    with pytest.raises(ValueError, match=r"phases\.0\.rigid_bodies\.0.*phases\.1"):
        series.entries[0].body("SO4")
    assert series.body_trajectory("phases.0.rigid_bodies.0").value == [10.0]
    assert series.body_trajectory("phases.1.rigid_bodies.0").value == [20.0, 21.0]


def test_a_body_is_followed_when_its_place_moves():
    """A ``prepare`` hook removes body a, and b takes its place: the name
    follows b, and the path two bodies held is refused."""
    series = SeriesResult(entries=[
        SeriesEntry(index=0, label="p0", bodies=[_named(0, "a", 1.0), _named(1, "b", 2.0)]),
        SeriesEntry(index=1, label="p1", bodies=[_named(0, "b", 40.0)])])
    assert series.body_trajectory("a").value == [1.0]
    b = series.body_trajectory("b")
    assert b.value == [2.0, 40.0] and b.path == f"{series.body_names()[1]}.turn"
    assert series.body_trajectory("phases.0.rigid_bodies.1").value == [2.0, 40.0]
    with pytest.raises(ValueError, match="'a'.*'b'"):
        series.body_trajectory("phases.0.rigid_bodies.0")
    with pytest.raises(ValueError, match="2 rigid bodies"):
        series.body_trajectory()
    # a name no body has read as a body nothing measured, and its table refuses it
    with pytest.raises(KeyError, match="no rigid body 'c' in this series.*'a' at.*'b' at"):
        series.body_trajectory("c")
    with pytest.raises(KeyError, match="no rigid body 'phases.0.rigid_bodies.7'"):
        series.resolve_trajectory("phases.0.rigid_bodies.7.turn")
    with pytest.raises(ValueError, match="no such rigid body"):
        series.to_table(paths=["phases.0.rigid_bodies.7.turn"])


def test_a_turn_path_resolves_to_its_trajectory():
    """``resolve_trajectory`` and so ``plot_trajectory`` take the path
    ``body_trajectory`` returns; it had no points.  A turn is measured from
    its own chain's reference, so it is a derived path, with no backward
    chain drawn over it."""
    series = SeriesResult(entries=[
        SeriesEntry(index=0, label="p0", bodies=[_named(0, "a", 0.0)]),
        SeriesEntry(index=1, label="p1", bodies=[_named(0, "a", 3.0)])])
    path = series.body_trajectory().path
    assert series.resolve_trajectory(path).value == [0.0, 3.0]
    assert series.is_derived_path(path)
    assert not series.is_derived_path("phases.0.rigid_bodies.0.rotation.0")


@pytest.mark.parametrize("row", ["orientation", "torsions.0.angle"])
def test_a_body_gap_path_is_refused_as_a_trajectory_with_its_reader(row):
    """``direction_gaps`` prints these paths, so the refusal names the records
    that hold the values rather than calling the path no parameter (WP-2422)."""
    series = SeriesResult(mode="rietveld", entries=[SeriesEntry(index=0, label="p0", bodies=[
        BodyOrientation(path=BODY, name="c6br", quaternion=(1.0, 0.0, 0.0, 0.0), turn=0.0)])])
    for read in (series.trajectory, series.resolve_trajectory):
        with pytest.raises(KeyError, match=r"SeriesEntry\.bodies.*body_trajectory"):
            read(f"{BODY}.{row}")


# ------------------------------------------- an orientation nothing measured
def _with_a_second_phase(q, *, body_scale=None, **kw):
    s = body_structure(q, **kw)
    s.phases.append(Phase(
        name="cubic", space_group="P m -3 m",
        cell=Cell(**{k: Parameter(value=v) for k, v in zip(
            ("a", "b", "c", "alpha", "beta", "gamma"), (4.1,) * 3 + (90.0,) * 3,
            strict=True)}),
        atoms=[Atom(label="Cs", species="Cs", x=Parameter(value=0.0),
                    y=Parameter(value=0.0), z=Parameter(value=0.0))],
        scale=Parameter(value=3e-3, min=0.0, transform="softplus")))
    if body_scale is not None:
        s.phases[0].scale.value = body_scale
    return s


def test_a_pattern_without_the_bodys_phase_measures_no_turn():
    """The body's phase appears on pattern 1 and never turns; the start model
    is 5° off.  Pattern 0 holds the start model's orientation, so measuring
    from it gave the body the start model's 5° as a turn on every later
    pattern.  The reference is pattern 1, pattern 0 has no turn and no gap
    row, and the turn after the onset is none within its esd."""
    patterns = [synthesize(_with_a_second_phase(Q_TRUE, body_scale=scale), seed=10 + k)
                for k, scale in enumerate((0.0, None, None))]
    start = _with_a_second_phase(_turned(Q_TRUE, 5.0, (1, 0, 0)), origin=(0.312, 0.42, 0.27))
    result = SequentialRefinement(start, INS).fit(patterns, plan=PLAN, direction="both")
    for chain in (result, result.backward):
        rows = [e.body() for e in chain.entries]
        assert rows[0].covariance is None and rows[1].covariance is not None
        assert [r.reference for r in rows] == [1, 1, 1]
        assert rows[0].turn is None and rows[0].turn_esd is None
        assert rows[1].turn == 0.0
        assert rows[2].turn < 3.0 * rows[2].turn_esd
        assert chain.body_trajectory().positions == [1, 2]
    assert [g.index for g in result.direction_gaps
            if g.path == f"{BODY}.orientation"].count(0) == 0
    assert {g.index for g in result.direction_gaps
            if g.path == f"{BODY}.orientation"} == {1, 2}


@pytest.mark.parametrize("fit", [
    {"plan": RefinementPlan(stages=[Stage("scale", ["phases.*.scale"])])},
    {"mode": "pawley", "plan": "pawley_default"}], ids=["scale", "pawley"])
def test_a_rotation_no_stage_refined_has_no_turn(fit):
    """Every pattern holds the declared orientation, which is 2° to 8° off the
    data's.  That is no measurement of a body standing still, so there is no
    turn, no reference and no orientation gap; it read a turn of 0 before."""
    _, patterns, start = _ramp(3.0, Q_TRUE)
    result = SequentialRefinement(start, INS).fit(patterns, direction="both", **fit)
    for chain in (result, result.backward):
        for e in chain.entries:
            row = e.body()
            assert _angle_deg(row.quaternion, _turned(Q_TRUE, 2.0, (1, 0, 0))) < 1e-9
            assert (row.reference, row.turn, row.turn_esd) == (None, None, None)
        assert chain.body_trajectory().value == []
        # the table's refusal says why, not that a phase is missing
        with pytest.raises(ValueError, match="rotation was never refined"):
            chain.to_table(paths=[f"{BODY}.turn"])
    assert not [g for g in result.direction_gaps if g.path.startswith(BODY)]


@pytest.mark.parametrize("absent", [False, True])
def test_a_rotation_refined_early_and_held_last_keeps_its_turn(absent):
    """The last stage holds the rotation, so no pattern has a covariance, and
    the turn an earlier stage refined is still read, without an esd.  With the
    phase absent on pattern 0 the fit refined no rotation there: pattern 1 is
    the reference and the body, which never turns, reads none.  Measured from
    pattern 0 it read the start model's 5°."""
    plan = RefinementPlan(stages=[
        Stage("body", BODY_GLOBS, max_iter=200),
        Stage("last", ["instrument.background.*"], turn_off=[f"{ROT}.*"], max_iter=200)])
    if absent:
        patterns = [synthesize(_with_a_second_phase(Q_TRUE, body_scale=scale), seed=10 + k)
                    for k, scale in enumerate((0.0, None, None))]
        start = _with_a_second_phase(_turned(Q_TRUE, 5.0, (1, 0, 0)),
                                     origin=(0.312, 0.42, 0.27))
        want = [None, 0.0, 0.0]
    else:
        _, patterns, start = _ramp(3.0, Q_TRUE)
        want = [0.0, 3.0, 6.0]
    result = SequentialRefinement(start, INS).fit(patterns, plan=plan)
    rows = [e.body() for e in result.entries]
    assert all(r.covariance is None and r.turn_esd is None for r in rows)
    assert {r.reference for r in rows} == {1 if absent else 0}
    for row, turn in zip(rows, want, strict=True):
        assert row.turn == (None if turn is None else pytest.approx(turn, abs=0.2))


def test_a_rotation_tied_to_another_bodys_is_refined_with_it():
    """A stage frees a tied rotation under the other body's path."""
    base = "phases.0.rigid_bodies.{}"
    ref = SimpleNamespace(_ties={
        f"{base.format(b)}.rotation.0": SimpleNamespace(
            terms=[(f"{base.format(b - 1)}.rotation.0", 1.0)]) for b in (1, 2)})
    for freed, want in ((f"{base.format(0)}.rotation.0", True), ("phases.0.scale", False)):
        result = SimpleNamespace(stages=[SimpleNamespace(freed=[freed])])
        assert [_increment_refined(ref, result, f"{base.format(b)}.rotation.")
                for b in (0, 1, 2)] == [want] * 3


@pytest.mark.parametrize("change", ["occ", "species", "order"])
def test_an_element_compares_the_atoms_a_hook_leaves(change):
    """The declared ring is all carbon at occupancy 1; ``prepare`` sets one
    ring atom to 0.3, which no fit refines, or makes it a chlorine, or lists
    the body's atoms in another order beside the 0.3.  The hook also starts the backward
    chain half a turn about the C–Br line away, in the false minimum with that
    atom on the wrong side.  Read off the declared values the half turn swapped
    the two atoms and the chains agreed; they are half a turn apart."""
    def emptied(s):
        if change == "species":
            s.phases[0].atoms[1].species = "Cl"
            return s
        s.phases[0].atoms[1].occ.value = 0.3
        if change == "order":
            body = s.phases[0].rigid_bodies[0]
            for listed in (body.atoms, body.template):
                listed[0], listed[1] = listed[1], listed[0]
        return s
    r = np.asarray(rotation.matrix_from_quaternion(np.asarray(Q_TRUE)))
    walked: list[int] = []

    def prepare(index, data, structure, instrument):
        emptied(structure)
        walked.append(index)
        if walked[-2:] == [1, 1]:           # the backward chain's first pattern
            structure.phases[0].rigid_bodies[0].orientation = tuple(
                float(v) for v in _turned(Q_TRUE, 180.0, r @ [1.0, 0.0, 0.0]))
            structure.phases[0] = place_body_atoms(structure.phases[0])
    patterns = [synthesize(emptied(body_structure(Q_TRUE)), seed=5 + k) for k in range(2)]
    result = SequentialRefinement(body_structure(_turned(Q_TRUE, 1.0, (1, 0, 0))), INS).fit(
        patterns, plan=PLAN, prepare=prepare, direction="both")
    assert result.backward.entries[1].statistics.rwp > 3 * result.entries[1].statistics.rwp
    gaps = [g for g in result.direction_gaps if g.path == f"{BODY}.orientation"]
    assert len(gaps) == 2, walked
    for g in gaps:
        assert g.gap > 170.0 and g.element == (1.0, 0.0, 0.0, 0.0), walked


def test_a_series_from_a_fit_starts_the_body_where_the_fit_left_it():
    """The model declared 2° off, fitted on pattern 0, then a series from the
    ``Refinement`` (WP-2430).  A plan that refines no rotation shows the start:
    every row holds the fit's orientation.  That fit measured it and this
    series did not, so there is no turn.  A series over the later patterns
    measures its turns from its own first one, not from the fit."""
    truths, patterns, start = _ramp(3.0, Q_TRUE)
    ref = Refinement(start, INS, history=False)
    ref.fit(patterns[0], plan=PLAN, telemetry=False)
    left = ref.structure.phases[0].rigid_bodies[0].orientation
    assert _angle_deg(left, truths[0]) < 0.2 < _angle_deg(
        start.phases[0].rigid_bodies[0].orientation, truths[0])

    scale = RefinementPlan(stages=[Stage("scale", ["phases.*.scale"])])
    for e in SequentialRefinement(ref).fit(patterns, plan=scale).entries:
        row = e.body()
        assert _angle_deg(row.quaternion, left) < 1e-9
        assert (row.reference, row.turn) == (None, None)

    rows = [e.body() for e in SequentialRefinement(ref).fit(patterns[1:], plan=PLAN).entries]
    assert [r.reference for r in rows] == [0, 0] and rows[0].turn == 0.0
    assert abs(rows[1].turn - 3.0) < 3.0 * rows[1].turn_esd
    assert ref.structure.phases[0].rigid_bodies[0].orientation == left


@pytest.mark.parametrize("direction, held_last", [
    ("forward", False), ("both", False), ("forward", True)])
def test_a_rotation_tied_in_the_starting_fit_turns_in_the_series(direction, held_last):
    """Two bodies turn together, the second's rotation tied to the first's on
    the ``Refinement`` and nowhere in its models.  The plan frees the first
    body's alone, so a series that lost the tie holds the second where the fit
    left it, reads no turn and calls its rotation never refined.  With the
    rotation held in the last stage there is no covariance, and the second
    body's turn is read off what the tie follows."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def model(turn):
        return two_body_structure(_turned(Q_TRUE, turn), _turned(other, turn))

    patterns = [synthesize(model(3.0 * k), seed=21 + k) for k in range(3)]
    bodies = "phases.0.rigid_bodies.{}.rotation.{}"
    ref = Refinement(model(-1.0), INS, history=False)
    for k in range(3):
        ref.tie(bodies.format(1, k), bodies.format(0, k))
    plan = RefinementPlan(stages=[Stage("bodies", [
        *BODY_GLOBS[:3], bodies.format(0, "*")], max_iter=200)])
    ref.fit(patterns[0], plan=plan, telemetry=False)
    if held_last:
        plan = RefinementPlan(stages=[*plan.stages, Stage(
            "last", ["instrument.background.*"], turn_off=[bodies.format(0, "*")],
            max_iter=200)])
    result = SequentialRefinement(ref).fit(patterns, plan=plan, direction=direction)
    chains = [result] + ([result.backward] if direction == "both" else [])
    for chain in chains:
        for e in chain.entries:
            lead, follower = e.bodies
            assert lead.reference == follower.reference == 0
            assert follower.turn == pytest.approx(lead.turn, abs=1e-6)
            if held_last:
                assert follower.turn_esd is None
                assert follower.turn == pytest.approx(3.0 * e.index, abs=0.2)
            elif e.index:
                assert abs(follower.turn - 3.0 * e.index) < 3.0 * follower.turn_esd


def _without(structure, *names):
    """``structure`` with the bodies ``names`` and their atoms gone, validated."""
    out = structure.model_copy(deep=True)
    dump = out.phases[0].model_dump()
    gone = {lab for b in dump["rigid_bodies"] if b["name"] in names for lab in b["atoms"]}
    dump["rigid_bodies"] = [b for b in dump["rigid_bodies"] if b["name"] not in names]
    dump["atoms"] = [a for a in dump["atoms"] if a["label"] not in gone]
    out.phases[0] = Phase.model_validate(dump)
    return out


@pytest.mark.parametrize("change", ["reordered", "one left", "a phase ahead"])
def test_a_pattern_takes_over_each_bodys_own_pose_whatever_its_place(change):
    """The last pattern's hook moved body B in the list, or its phase.  The next
    pattern starts from the declared order, and each body takes the pose, the
    origin and the torsion angle of the body of its own name.  Read by place,
    A took B's pose, and with A gone B kept the declared one."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))
    qa, qb = _turned(Q_TRUE, 5.0), _turned(other, 8.0)
    declared = two_body_structure(Q_TRUE, other)
    source = two_body_structure(qa, qb, oa=(0.32, 0.41, 0.26), ob=(0.70, 0.13, 0.62))
    for s, angles in ((declared, (0.0, 0.0)), (source, (2.0, -3.0))):
        for body, angle in zip(s.phases[0].rigid_bodies, angles, strict=True):
            body.torsions = [BodyTorsion(name="t", axis=(body.atoms[0], body.atoms[3]),
                                         moves=[body.atoms[1], body.atoms[2]], angle=angle)]
        s.phases[0] = place_body_atoms(s.phases[0])
    phase = source.phases[0]
    want = {b.name: (b.orientation, b.origin.values(), b.torsions[0].angle)
            for b in phase.rigid_bodies}
    if change == "reordered":
        phase.rigid_bodies = phase.rigid_bodies[::-1]
    elif change == "one left":
        source, want = _without(source, "A"), {"B": want["B"]}
    else:
        source.phases = [_with_a_second_phase(Q_TRUE).phases[1], phase]
    _carry_into(declared, INS.model_copy(deep=True), (source, INS), ["*"])
    for body in declared.phases[0].rigid_bodies:
        if body.name in want:
            q, origin, angle = want[body.name]
            assert _angle_deg(body.orientation, q) < 1e-9, body.name
            assert body.origin.values() == pytest.approx(origin, abs=1e-12)
            assert body.torsions[0].angle == pytest.approx(angle, abs=1e-9)


def test_a_body_turns_on_after_another_leaves():
    """Body A leaves at pattern 1 while B turns 12° a pattern.  B's pose crosses
    from every pattern to the next, so its turn follows the ramp.  Started from
    the declared pose instead, pattern 3 is 36° off its start and ended at Rwp
    0.70, reading a turn of 22.7° in both chains."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def truth(k):
        s = two_body_structure(Q_TRUE, _turned(other, 12.0 * k))
        return _without(s, "A") if k else s

    def leaves(index, data, structure, instrument):
        if index:
            structure.phases = _without(structure, "A").phases

    patterns = [synthesize(truth(k), seed=31 + k) for k in range(4)]
    start = two_body_structure(_turned(Q_TRUE, 1.0), _turned(other, -1.0))
    result = SequentialRefinement(start, INS).fit(patterns, plan=PLAN, prepare=leaves)
    for e in result.entries[1:]:
        (row,) = e.bodies
        assert row.name == "B" and row.reference == 0
        # the wrong turn had an esd of 5°, so the esd has a bar of its own
        assert row.turn_esd < 0.2, (e.index, row.turn, row.turn_esd)
        assert abs(row.turn - 12.0 * e.index) < 3.0 * row.turn_esd, (e.index, row.turn)


@pytest.mark.parametrize("change", ["one left", "reordered"])
def test_a_tie_from_the_starting_fit_follows_its_bodies(change):
    """The starting fit ties C's rotation to B's.  The hook removes A, ahead of
    both, or reverses the list: C still turns with B.  Read by place, the tie
    named two other bodies or none."""
    other, third = _turned(Q_TRUE, 70.0, (1, 0, 0)), _turned(Q_TRUE, 40.0, (0, 1, 0))

    def model(turn):
        s = two_body_structure(third, _turned(Q_TRUE, turn), oa=(0.15, 0.75, 0.8),
                               ob=(0.31, 0.42, 0.27))
        s.phases[0] = add_body(
            s.phases[0], "C", [f"E{i}" for i in range(6)] + ["Bz"], ["C"] * 6 + ["Br"],
            c6br(), (0.71, 0.12, 0.63), orientation=_turned(other, turn), biso=2.0)
        return s

    def edited(structure):
        if change == "one left":
            return _without(structure, "A")
        out = structure.model_copy(deep=True)
        out.phases[0].rigid_bodies = out.phases[0].rigid_bodies[::-1]
        return out

    def hook(index, data, structure, instrument):
        structure.phases = edited(structure).phases

    ref = Refinement(model(0.0), INS, history=False)
    for k in range(3):
        ref.tie(f"phases.0.rigid_bodies.2.rotation.{k}", f"phases.0.rigid_bodies.1.rotation.{k}")
    patterns = [synthesize(edited(model(3.0 * k)), seed=41 + k) for k in range(2)]
    seq = SequentialRefinement(ref)
    entry = seq.fit(patterns, plan=PLAN, prepare=hook).entries[1]
    b, c = entry.body("B"), entry.body("C")
    assert abs(b.turn - 3.0) < 3.0 * b.turn_esd
    assert c.turn == pytest.approx(b.turn, abs=1e-6)
    assert c.turn_esd == pytest.approx(b.turn_esd, rel=1e-6)


def test_an_origin_tied_to_a_variable_follows_its_body_past_one_the_hook_adds():
    """B's origin follows a named variable and the hook puts body A ahead of B.
    The variable reads the planted shift on every pattern.  With the carried
    origin named by the declared place, the origin kept what the variable had
    already moved it, and the variable restarted: 0.0036 and 0.0042 against
    0.008 and 0.012, at the same Rwp and with nothing said."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def model(k):
        return two_body_structure(Q_TRUE, other, ob=(0.71 + 0.004 * k, 0.12, 0.63))

    def add_a(index, data, structure, instrument):
        full, own = model(0).phases[0], structure.phases[0]
        held = {a.label for a in own.atoms}
        structure.phases[0] = Phase.model_validate({
            **own.model_dump(),
            "atoms": [a.model_dump() for a in full.atoms if a.label not in held]
            + [a.model_dump() for a in own.atoms],
            "rigid_bodies": [b.model_dump() for b in
                             (full.rigid_bodies[0], own.rigid_bodies[0])]})

    ref = Refinement(_without(model(0), "A"), INS, history=False)
    ref.add_variable("shift", 0.0)
    ref.tie(f"{BODY}.origin.dof.0", "vars.shift")
    patterns = [synthesize(model(k), seed=51 + k) for k in range(4)]
    plan = RefinementPlan(stages=[Stage("body", [*BODY_GLOBS, "vars.*"], max_iter=200)])
    result = SequentialRefinement(ref).fit(patterns, plan=plan, prepare=add_a)
    for e in result.entries:
        assert abs(e.value("vars.shift") - 0.004 * e.index) < 4.0 * e.stderr("vars.shift")
        assert e.stderr("vars.shift") < 5e-4
    # B is the body the caller declared first, so its rows keep that place
    assert [b.path[-1] for b in result.entries[1].bodies] == ["1", "0"]


@pytest.mark.parametrize("change", ["reordered", "one gone", "one added"])
def test_a_pattern_takes_over_each_torsion_by_its_name(change):
    """A body's torsions have names too.  Read by place, a reordered list gave
    each torsion the other's angle, and a list of another length raised."""
    declared, source = body_structure(Q_TRUE), body_structure(Q_TRUE)

    def twist(structure, **angles):
        body = structure.phases[0].rigid_bodies[0]
        moves = {"t": "C1", "u": "C2"}
        body.torsions = [BodyTorsion(name=n, axis=("C0", "C3"), moves=[moves[n]], angle=a)
                         for n, a in angles.items()]
        structure.phases[0] = place_body_atoms(structure.phases[0])

    twist(source, **{"reordered": {"u": -40.0, "t": 25.0}, "one gone": {"u": -40.0},
                     "one added": {"t": 25.0, "u": -40.0}}[change])
    twist(declared, **({"u": 0.0} if change == "one added" else {"t": 0.0, "u": 0.0}))
    _carry_into(declared, INS.model_copy(deep=True), (source, INS), ["*"])
    got = {t.name: t.angle for t in declared.phases[0].rigid_bodies[0].torsions}
    want = {"reordered": {"t": 25.0, "u": -40.0}, "one gone": {"t": 0.0, "u": -40.0},
            "one added": {"u": -40.0}}[change]
    assert got == pytest.approx(want, abs=1e-9)


def test_a_path_names_one_body_on_every_pattern():
    """The hook reverses the bodies on every other pattern, and the backward
    chain walks them the other way.  A path of the series is the declared
    body's, as a phase's is: read by place, the origin's trajectory ran 0.310,
    0.710, 0.314, 0.710, two bodies on one curve."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def model(k):
        return two_body_structure(Q_TRUE, other, oa=(0.31 + 0.002 * k, 0.42, 0.27))

    def alternate(index, data, structure, instrument):
        if index % 2:
            structure.phases[0].rigid_bodies = structure.phases[0].rigid_bodies[::-1]

    seq = SequentialRefinement(model(0), INS)
    result = seq.fit([synthesize(model(k), seed=71 + k) for k in range(4)], plan=PLAN,
                     prepare=alternate, direction="both")
    for chain in (result, result.backward):
        for path, x in ((BODY, lambda k: 0.31 + 0.002 * k),
                        ("phases.0.rigid_bodies.1", lambda k: 0.71)):
            curve = chain.trajectory(f"{path}.origin.x")
            assert curve.value == pytest.approx([x(k) for k in range(4)], abs=1e-3)
            # where the pattern's own model has it
            swapped = {"0": "1", "1": "0"}[path[-1]]
            assert curve.pattern_paths[1] == f"{path[:-1]}{swapped}.origin.x"
        assert chain.body_names() == [BODY, "phases.0.rigid_bodies.1"]
        assert chain.body_trajectory(BODY).value == chain.body_trajectory("A").value
    assert max(abs(s.size_esd) for s in result.steps if ".rigid_bodies.1.origin." in s.path) < 5.0
    # a finding of the pattern's own model is counted on the body it names
    entry = result.entries[1]
    assert _where_in_series_numbering(
        entry, f"{BODY}.origin.y") == "phases.0.rigid_bodies.1.origin.y"
    assert _own_path(entry, f"{BODY}.origin.y") == "phases.0.rigid_bodies.1.origin.y"


def test_a_series_numbers_bodies_within_their_phase():
    """Two phases with a body of one name each, the phases and the bodies of one
    reversed: each path goes to its own phase's body, and a body no earlier
    pattern held takes the next number."""
    def phase(name, *bodies):
        return SimpleNamespace(name=name, atoms=[], rigid_bodies=[
            SimpleNamespace(name=b, torsions=[]) for b in bodies])

    numbering = _SeriesNumbering(SimpleNamespace(phases=[phase("p", "A", "B"), phase("q", "A")]))
    moves = numbering.moves(SimpleNamespace(phases=[phase("q", "C", "A"), phase("p", "B", "A")]))
    assert {p: renumber_entry(f"{p}.origin.x", moves) for p in (
        "phases.0.rigid_bodies.0", "phases.0.rigid_bodies.1", "phases.1.rigid_bodies.0",
        "phases.1.rigid_bodies.1")} == {
        "phases.0.rigid_bodies.0": "phases.1.rigid_bodies.1.origin.x",
        "phases.0.rigid_bodies.1": "phases.1.rigid_bodies.0.origin.x",
        "phases.1.rigid_bodies.0": "phases.0.rigid_bodies.1.origin.x",
        "phases.1.rigid_bodies.1": "phases.0.rigid_bodies.0.origin.x"}
    assert renumber_entry("phases.1.scale", moves) == "phases.0.scale"


def test_a_body_the_hook_renames_adds_no_step_of_a_fit():
    """The hook renames the body from pattern 2 on, which is another body to
    the series.  Its origin and rotation DOFs are measured from where each fit
    began, so they are in no list that compares patterns or chains; with the
    declared structure's paths alone left out, the renamed body's
    ``origin.dof.0`` headed ``direction_gaps`` at 26 esd over two chains that
    agree."""
    def model(k):
        return body_structure(Q_TRUE, origin=(0.31 + 0.002 * k, 0.42, 0.27))

    def rename(index, data, structure, instrument):
        if index >= 2:
            structure.phases[0].rigid_bodies[0].name = "x"

    result = SequentialRefinement(model(0), INS).fit(
        [synthesize(model(k), seed=71 + k) for k in range(4)], plan=PLAN,
        prepare=rename, direction="both")
    assert result.body_names() == [BODY, "phases.0.rigid_bodies.1"]
    for chain in (result, result.backward):
        assert {f"{b}.origin.dof.0" for b in result.body_names()} <= set(chain.relative_paths)
        assert not [s for s in chain.steps if ".dof." in s.path or ".rotation." in s.path]
    rows = [g for g in result.direction_gaps if "rigid_bodies.1." in g.path]
    assert rows and not [g for g in rows if ".dof." in g.path or ".rotation." in g.path]


def test_a_body_put_in_anothers_place_is_not_that_body_renamed():
    """Pattern 1's hook takes body A out and puts D, on other atoms, in its
    place.  Read as A renamed, D handed A its pose, and pattern 2 ended with A
    120° off at Rwp 0.80, with nothing said.  An edit gave D a tie declared on
    A; it is refused, since it does not say where the tie belongs."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def model(turn=0.0):
        return two_body_structure(_turned(Q_TRUE, turn), _turned(other, turn))

    def swapped(structure, turn=0.0):
        phase = add_body(
            _without(structure, "A").phases[0], "D", [f"G{i}" for i in range(6)] + ["Bg"],
            ["C"] * 6 + ["Br"], c6br(), (0.33, 0.45, 0.22), biso=2.0,
            orientation=_turned(Q_TRUE, 95.0 + turn, (0.2, 0.9, 0.1)))
        phase.rigid_bodies = phase.rigid_bodies[::-1]
        return structure.model_copy(update={"phases": [phase]})

    def hook(index, data, structure, instrument):
        if index == 1:
            structure.phases = swapped(structure, 1.0).phases

    patterns = [synthesize(s, seed=1 + k)
                for k, s in enumerate((model(), swapped(model()), model()))]
    seq = SequentialRefinement(model(1.0), INS)
    entries = seq.fit(patterns, plan=PLAN, prepare=hook).entries
    assert [b.name for b in entries[1].bodies] == ["D", "B"]
    assert max(e.statistics.rwp for e in entries) < 0.03
    a = entries[2].body("A")
    assert _angle_deg(a.quaternion, Q_TRUE) < 0.2 and a.turn < 4.0 * a.turn_esd

    ref = Refinement(model(), INS, history=False)
    ref.tie(f"{BODY}.origin.dof.0", "phases.0.rigid_bodies.1.origin.dof.0")
    with pytest.raises(ValueError, match="cannot say whether"):
        ref.edit(structure=swapped(ref.structure))
    renamed = ref.structure.model_copy(deep=True)
    renamed.phases[0].rigid_bodies[0].name = "D"         # the same atoms: a rename
    ref.edit(structure=renamed)
    assert list(ref._ties) == [f"{BODY}.origin.dof.0"]


def _shuffle(structure):
    structure.phases.reverse()
    structure.phases[1].rigid_bodies.reverse()
    structure.phases[1].rigid_bodies[0].torsions.reverse()


def _rename(structure):
    body = structure.phases[0].rigid_bodies[1]
    body.name, body.torsions[0].name = "x", "v"
    body.origin.x.value, body.torsions[0].angle = 0.5, 40.0


def _replace(structure):
    body = structure.phases[0].rigid_bodies[1]
    body.torsions[0] = BodyTorsion(name="w", axis=body.torsions[0].axis, moves=[body.atoms[4]])
    structure.phases[0].rigid_bodies[0] = structure.phases[0].rigid_bodies[0].model_copy(
        update={"name": "D", "template": [[2 * x for x in row] for row in c6br()]}, deep=True)


@pytest.mark.parametrize("hook, a, b, t, u", [
    (_shuffle, (1, 1), (1, 0), 1, 0), (_rename, (0, 0), (0, 1), 0, 1),
    (_replace, None, (0, 1), None, 1)])
def test_a_value_follows_the_body_and_the_torsion_a_hook_was_given(hook, a, b, t, u):
    """What a hook did to the bodies, for the values they hold: the object it was
    given, then the same contents, then the name, and never the place.  A body or a
    torsion put where another stood takes nothing from it."""
    from rietx.crystallography.twins import handed_over, renumber_path, value_moves

    phase = two_body_structure(Q_TRUE, Q_TRUE).phases[0]
    body = phase.rigid_bodies[1]
    body.torsions = [BodyTorsion(name=n, axis=(body.atoms[0], body.atoms[3]),
                                 moves=[body.atoms[k]]) for n, k in (("t", 1), ("u", 2))]
    other = phase.model_copy(update={"name": "other"}, deep=True)
    structure = Structure(phases=[phase, other])
    was, handed = structure.model_copy(deep=True), handed_over(structure)
    hook(structure)
    there, back = value_moves(was, structure, handed)

    def at(place, rest=""):
        return None if place is None else (
            f"phases.{place[0]}.rigid_bodies.{place[1]}{rest}")

    assert renumber_path(at((0, 0), ".origin.x"), there) == at(a, ".origin.x")
    assert renumber_path(at((0, 1), ".rotation.0"), there) == at(b, ".rotation.0")
    for was_t, now_t in ((0, t), (1, u)):
        here = at((0, 1), f".torsions.{was_t}.twist")
        now = None if now_t is None else at(b, f".torsions.{now_t}.twist")
        assert renumber_path(here, there) == now
        assert now is None or renumber_path(now, back) == here
    if hook is _replace:
        assert back[at((0, 0))] is None and back[at((0, 1), ".torsions.0")] is None


@pytest.mark.parametrize("refined", [True, False])
def test_a_path_names_one_torsion_on_every_pattern(refined):
    """As a path names one body.  Read by place, ``torsions.0.angle`` ran
    20.1, -29.9, 21.9, -30.4 over patterns whose hook reverses the list."""
    def model(t, u):
        structure = body_structure(Q_TRUE)
        structure.phases[0].rigid_bodies[0].torsions = [
            BodyTorsion(name="t", axis=("C0", "C3"), moves=["C1"], angle=t),
            BodyTorsion(name="u", axis=("C0", "C3"), moves=["C2"], angle=u)]
        structure.phases[0] = place_body_atoms(structure.phases[0])
        return structure

    def alternate(index, data, structure, instrument):
        if index % 2:
            body = structure.phases[0].rigid_bodies[0]
            body.torsions = body.torsions[::-1]

    globs = [*BODY_GLOBS, *(["phases.*.rigid_bodies.*.torsions.*.twist"] if refined else [])]
    result = SequentialRefinement(model(18.0, -28.0) if refined else model(20.0, -30.0), INS).fit(
        [synthesize(model(20.0 + refined * k, -30.0), seed=71 + k) for k in range(4)],
        plan=RefinementPlan(stages=[Stage("body", globs, max_iter=200)]),
        prepare=alternate, direction="both")
    for t, want in ((0, [20.0 + refined * k for k in range(4)]), (1, [-30.0] * 4)):
        rows = sorted((g for g in result.direction_gaps
                       if g.path == f"{BODY}.torsions.{t}.angle"), key=lambda g: g.index)
        assert [g.forward for g in rows] == pytest.approx(want, abs=2.0)
    entry = result.entries[1]
    own, here = f"{BODY}.torsions.1.twist", f"{BODY}.torsions.0.twist"
    assert _own_path(entry, here) == own and _where_in_series_numbering(entry, own) == here


@pytest.mark.parametrize("twice", ["rigid-body name", "torsion name"])
def test_a_repeated_body_or_torsion_name_is_refused(twice):
    """Construction refuses both, and a name set in place reaches the series,
    which wrote two bodies on one path."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))
    structure = two_body_structure(Q_TRUE, other)
    pattern = synthesize(structure)
    first, second = structure.phases[0].rigid_bodies
    if twice == "torsion name":
        first.torsions = [BodyTorsion(name=m, axis=("C0", "C3"), moves=[m])
                          for m in ("C1", "C2")]
        first.torsions[1].name = "C1"
    else:
        second.name = first.name
    with pytest.raises(ValueError, match=f"uses the {twice}.* more than once"):
        SequentialRefinement(structure, INS).fit([pattern], plan=PLAN)


def test_a_value_restraint_follows_its_body():
    """The hook reverses the bodies, and the restraint holds B's origin at its
    own 0.71.  Left on its place it pulled A from 0.3098 to 0.3124."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))
    start = two_body_structure(Q_TRUE, other)
    start.phases[0].restraints = [ValueRestraint(
        path="phases.0.rigid_bodies.1.origin.x", target=0.71, sigma=0.001)]

    def reverse(index, data, structure, instrument):
        structure.phases[0].rigid_bodies = structure.phases[0].rigid_bodies[::-1]

    seq = SequentialRefinement(start, INS)
    result = seq.fit([synthesize(two_body_structure(Q_TRUE, other), seed=71)], plan=PLAN,
                     prepare=reverse)
    (kept,) = seq.fitted_structures[0].phases[0].restraints
    assert kept.path == "phases.0.rigid_bodies.0.origin.x"
    assert result.trajectory(f"{BODY}.origin.x").value == pytest.approx([0.31], abs=8e-4)


@pytest.mark.parametrize("renamed", [False, True])
def test_a_phase_out_of_sight_hands_on_its_bodies_in_their_own_order(renamed):
    """Pattern 1 does not see the phase and keeps its cold rung, so pattern 2
    starts it from pattern 0, whose hook left the two bodies in another order.
    Read in pattern 1's order, each body started and ended at the other's pose, 70°
    off, at the same Rwp.  Where the hook renames the phase as well, the finding names
    the pattern that last saw it."""
    other = _turned(Q_TRUE, 70.0, (1, 0, 0))

    def model(a, *, seen=True, off=0.0):
        structure = two_body_structure(_turned(Q_TRUE, off), _turned(other, off))
        structure.phases.append(Phase(
            name="cubic", space_group="P m -3 m", cell=Cell(
                **{k: Parameter(value=a) for k in "abc"},
                **{k: Parameter(value=90.0) for k in ("alpha", "beta", "gamma")}),
            atoms=[Atom(label="Cs", species="Cs", x=Parameter(value=0.0),
                        y=Parameter(value=0.0), z=Parameter(value=0.0))],
            scale=Parameter(value=3e-3, min=0.0, transform="softplus")))
        if not seen:
            structure.phases[0].scale.value = 0.0
        return structure

    def hook(index, data, structure, instrument):
        if index == 0:                # before the cubic phase's cell steps
            for c in "abc":
                getattr(structure.phases[1].cell, c).value = 4.20
        if index == 1:
            structure.phases[0].rigid_bodies.reverse()
            if renamed:
                structure.phases[0].name = "renamed"

    series = SequentialRefinement(model(4.101, off=2.0), INS)
    result = series.fit(
        [synthesize(model(4.20), seed=1), synthesize(model(4.10, seen=False), seed=2),
         synthesize(model(4.10), seed=3)], prepare=hook, reseed_factor=1.5,
        plan=RefinementPlan(stages=[
            Stage("body", [*BODY_GLOBS, "phases.1.cell.a"], max_iter=200)]))
    unseen = result.entries[1]
    assert unseen.rung == "cold"
    (said,) = [d.message for d in unseen.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert f"last seen in {result.entries[0].label}" in said
    series.results_[2].plot(path=str(OUT / f"bodies_series_out_of_sight_{renamed}.png"))
    for body, truth in zip(series.fitted_structures[2].phases[0].rigid_bodies,
                           (Q_TRUE, other), strict=True):
        assert _angle_deg(body.orientation, truth) < 0.5


def _swap_bodies(phases):
    a, b = phases[0].rigid_bodies
    a.name, b.name = b.name, a.name


def _swap_phases(phases):
    phases[0].name, phases[1].name = phases[1].name, phases[0].name


@pytest.mark.parametrize("swap", [_swap_bodies, _swap_phases])
def test_a_told_tie_follows_its_body_and_not_a_name(swap):
    """As one on an atom does.  The hook only swaps two names, and the tie that
    makes body 0 follow body 1 became one that makes body 1 follow body 0."""
    structure = two_body_structure(Q_TRUE, _turned(Q_TRUE, 70.0, (1, 0, 0)))
    other = structure.phases[0].model_copy(update={"name": "other"}, deep=True)
    other.rigid_bodies.reverse()
    structure.phases.append(other)
    ref = Refinement(structure, INS, history=False)
    ref.tie(f"{BODY}.origin.dof.0", "phases.0.rigid_bodies.1.origin.dof.0")
    told = {p: t.describe() for p, t in ref._ties.items()}
    seen = []

    class Seen(Exception):
        pass

    def read(index, member):
        seen.append({p: t.describe() for p, t in member._ties.items()})
        raise Seen

    with pytest.raises(Seen):
        SequentialRefinement(ref).fit(
            [synthesize(body_structure(Q_TRUE))], plan=PLAN, constrain=read,
            prepare=lambda index, data, structure, instrument: swap(structure.phases))
    assert seen == [told]


def test_a_z_matrix_value_follows_its_atom():
    """A hook that lists two lines of a body's Z-matrix in the other order left each
    at the other's bond length, as read by place."""
    from rietx.crystallography.twins import handed_over, value_moves
    from rietx.sequential import _Source, _values_onto

    def value(v):
        return Parameter(value=v)

    lines = [ZLine(atom="Z0"), ZLine(atom="Z1", b=0, r=value(1.5)),
             ZLine(atom="Z2", b=0, c=1, r=value(1.1), angle=value(110.0)),
             ZLine(atom="Z3", b=0, c=1, d=2, r=value(1.4), angle=value(100.0),
                   dihedral=value(120.0)),
             ZLine(atom="Z4", b=0, c=1, d=2, r=value(1.7), angle=value(105.0),
                   dihedral=value(-120.0))]
    structure = body_structure(Q_TRUE)
    structure.phases[0] = add_body(
        structure.phases[0], "Z", [z.atom for z in lines], ["C", "N", "O", "F", "S"], None,
        (0.6, 0.6, 0.2), orientation=(1.0, 0.0, 0.0, 0.0), zmatrix=lines)
    was, handed = structure.model_copy(deep=True), handed_over(structure)
    body = structure.phases[0].rigid_bodies[-1]
    for held in (body.atoms, body.template, body.zmatrix):
        held[3], held[4] = held[4], held[3]
    there, back = value_moves(was, structure, handed)
    base = "phases.0.rigid_bodies.1.zmatrix"
    for source, hooked in ((_Source(was, INS, {p: p for p in there}), there),
                           (_Source(was, INS), None)):
        values = _values_onto(source, structure, hooked)
        assert (values[f"{base}.3.r"], values[f"{base}.4.r"]) == (1.7, 1.4)
    assert back[f"{base}.3"] == f"{base}.4"


def test_a_dummy_z_matrix_line_keeps_its_fitted_value():
    """A dummy line names no atom.  Matched by atom alone it was no line of the next
    pattern's, which started it at its declared length."""
    from rietx.crystallography.twins import handed_over, value_moves
    from rietx.sequential import _Source, _values_onto

    def value(v):
        return Parameter(value=v)

    lines = [ZLine(atom="Z0"), ZLine(atom=None, b=0, r=value(1.0)),
             ZLine(atom=None, b=0, c=1, r=value(1.0), angle=value(90.0)),
             ZLine(atom="Z1", b=0, c=1, d=2, r=value(1.5), angle=value(100.0),
                   dihedral=value(40.0)),
             ZLine(atom="Z2", b=0, c=1, d=3, r=value(1.1), angle=value(110.0),
                   dihedral=value(120.0))]
    declared = body_structure(Q_TRUE)
    declared.phases[0] = add_body(
        declared.phases[0], "Z", ["Z0", "Z1", "Z2"], ["C", "N", "O"], None,
        (0.6, 0.6, 0.2), orientation=(1.0, 0.0, 0.0, 0.0), zmatrix=lines)
    fitted = declared.model_copy(deep=True)
    for k, r in ((1, 1.1), (2, 1.2)):
        fitted.phases[0].rigid_bodies[1].zmatrix[k].r.value = r
    fitted.phases[0] = place_body_atoms(fitted.phases[0])
    base = "phases.0.rigid_bodies.1.zmatrix"
    values = _values_onto(_Source(fitted, INS), declared)
    assert [values[f"{base}.{k}.r"] for k in (1, 2)] == [1.1, 1.2]
    # past a hook that hands back a re-validated copy with one more dummy, and past
    # one that puts a new dummy for the second: nothing goes by place
    dump = declared.model_dump()
    dump["phases"][0]["rigid_bodies"][1]["zmatrix"].append(
        ZLine(atom=None, b=0, c=1, d=2, r=value(0.9), angle=value(80.0),
              dihedral=value(60.0)).model_dump())
    there, _ = value_moves(declared, Structure.model_validate(dump), handed_over(declared))
    assert [there[f"{base}.{k}"] for k in (1, 2)] == [f"{base}.1", f"{base}.2"]
    was, handed = declared.model_copy(deep=True), handed_over(declared)
    declared.phases[0].rigid_bodies[1].zmatrix[2] = ZLine(
        atom=None, b=0, c=1, r=value(0.9), angle=value(80.0))
    there, _ = value_moves(was, declared, handed)
    assert there[f"{base}.1"] == f"{base}.1" and there[f"{base}.2"] is None
