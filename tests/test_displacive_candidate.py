"""A displacive statement from a candidate, with the derived cell (WP-1419 C3b).

``displacive_statement(parent, candidate=…)`` states a
``distortion_candidates`` entry as its parent plus absolute mode amplitudes,
seeded in the driving irrep, and every displacive statement now carries
``Phase.parent_cell``: the parent's cell plus the Γ strains the child's group
allows, held.  What is pinned, and against what:

* **Six cubic-perovskite children** (#996's test set): the R4+ tilts
  (a,0,0) I4/mcm, (a,a,a) R-3c, (a,a,0) Imma of Howard & Stokes 1998
  (*Acta Cryst.* B54, 782, Table 1), and the Γ4− polar children (a,0,0)
  P4mm, (a,a,a) R3m, (a,a,0) Amm2, which that tilt paper does not list.  Each seed's
  stabiliser in the parent group is the candidate's group, and the block
  reaches every free coordinate of the child (a span test both ways).
* **NaTaO₃ P4/mbm at 843 K** through the candidate route (Kennedy,
  Prodjosantoso & Howard 1999, *J. Phys.: Condens. Matter* 11, 6319,
  doi:10.1088/0953-8984/11/33/302, Table 1: a = 5.5503, c = 3.9335 Å, O2 at
  (¼+u, ¾+u, 0), u = 0.0241, Wyckoff 4g): the amplitude and the tetragonal
  strain both come back from the parent.
* **The five Pnma children C2 unblocked** (``test_parent_cell.REFUSED_FIVE``):
  each builds with modes, and with every amplitude zero draws |det P|² times
  the parent's pattern.
* **Strains at the parent**: zero is stationary for every strain, and the
  pattern is even only in a strain a parent operation flips; the all-zero
  refusal covers a freed strain-only block, and a held strain narrows it.
  A phase carrying moments is refused too: the refusal is a statement about
  the start, and the caller states the sign by seeding.
* **Row D over candidates**: every stated candidate's statement passes its
  per-mode check.

The patterns are rietx's own with Poisson noise: the question is whether the
statement recovers a planted structure, not whether the forward model is right.
"""

from __future__ import annotations

import dataclasses
import functools
import inspect
import math
import re
from fractions import Fraction

import gemmi
import numpy as np
import pytest
from pydantic import ValidationError

import rietx as rx
from rietx.crystallography import metric
from rietx.crystallography.magnetic import isotropy as I
from rietx.crystallography.magnetic.operators import parse_transform
from rietx.crystallography.representation import distortion as D
from rietx.crystallography.symmetry import cell_constraints, get_spacegroup, resolve_group
from rietx.crystallography.wyckoff import (
    coordinate_basis,
    floating_origin_basis,
    stabilizer_rotations,
)
from rietx.params.vector import ParameterTable
from rietx.schemas.structure import Structure
from tests.test_displacive_statement import (
    NATAO3_A_TAU,
    NATAO3_T,
    natao3_child,
    natao3_parent,
    neutron,
    simulate,
)
from tests.test_distortion_candidates import K_GAMMA, K_R
from tests.test_distortion_candidates import _perovskite as perovskite
from tests.test_parent_cell import REFUSED_FIVE, _lamno3
from tests.test_parent_cell import _child as supercell_child

pytestmark = pytest.mark.xdist_group("displacive-candidate")  # module fixtures built once

P_ = rx.Parameter
K_M = (Fraction(1, 2), Fraction(1, 2), Fraction(0))
AMPS = "phases.0.distortion_modes.modes.*.amplitude"
STRAINS = "phases.0.parent_cell.strain.*"
TT = np.arange(10.0, 120.0, 0.02)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

@functools.cache
def _candidates(name):
    """The perovskite candidates #996 pins, built once per process."""
    if name == "r":
        return perovskite(3.9), I.distortion_candidates(perovskite(3.9), K_R, sites=["O"])
    if name == "gamma":
        return perovskite(3.9), I.distortion_candidates(perovskite(3.9), K_GAMMA, sites="Mn")
    if name == "m":
        return perovskite(3.9), I.distortion_candidates(perovskite(3.9), K_M)
    if name == "natao3":
        return natao3_parent(), I.distortion_candidates(natao3_parent(), K_M)
    raise KeyError(name)


#: (candidate set, irrep, the child, its IT number); the R4+ three are Howard &
#: Stokes's (1998, Table 1), the Γ4− three are not in that paper
HOWARD_STOKES = (("r", "S10", "I4/mcm", 140), ("r", "S10", "R-3c", 167),
                 ("r", "S10", "Imma", 74), ("gamma", "S9", "P4mm", 99),
                 ("gamma", "S9", "R3m", 160), ("gamma", "S9", "Amm2", 38))


def _howard_stokes(name, irrep, number):
    parent, cands = _candidates(name)
    (hit,) = [c for c in cands if c.irrep == irrep and "rank 1" in c.direction
              and get_spacegroup(c.child_group).number == number]
    return parent, hit


def _fields(parent, statement, driving):
    """The statement's mode fields over the child cell, in its record's order.

    Rebuilt from the basis the way the statement orders them (the candidate's
    driving irrep first, then the primary irreps), independently of its own
    seed check, with the parent group's actions on the child cell.
    """
    basis = statement.basis
    big, small = basis.transform
    ref = D._reference(parent, big, small)
    labels = [a.label for a in parent.atoms]
    lead = next(i for i, c in enumerate(basis.components) if c is driving)
    order = sorted(range(len(basis.components)),
                   key=lambda i: (i != lead, basis.components[i].primary is not True))
    fields = np.array([v for i in order for _, v in D._site_modes(
        basis.components[i], ref, labels, D._whitener(basis))])
    assert len(fields) == len(statement.phase.distortion_modes.modes)
    return fields, D._parent_actions(parent, ref, big, small)


def _reaches_every_free_coordinate(phase, drop: int | None = None) -> bool:
    """Do the modes, with the floating origin, span exactly the child's free coordinates?

    Both ways, never a count: the mode vectors on the listed atoms (child
    fractions), plus one uniform shift per floating direction of the group,
    span the same space as every atom's site-symmetry coordinate basis.
    ``drop`` leaves one mode out, the positive arm.
    """
    group = resolve_group(phase.space_group, phase.symmetry_operations)
    record = phase.distortion_modes
    n = len(phase.atoms)
    modes = [np.asarray(m.vectors, dtype=float).reshape(-1)
             for i, m in enumerate(record.modes) if i != drop]
    sites = []
    for j, base in enumerate(record.base):
        for v in coordinate_basis(stabilizer_rotations(group, np.asarray(base, dtype=float))):
            col = np.zeros(3 * n)
            col[3 * j:3 * j + 3] = np.asarray(v, dtype=float)
            sites.append(col)
    origin = [np.tile(np.asarray(f, dtype=float), n) for f in floating_origin_basis(group)]

    def rank(cols) -> int:
        return int(np.linalg.matrix_rank(np.array(cols).T, tol=1e-9)) if cols else 0

    reached = modes + origin
    return (rank(modes) == len(modes)
            and rank(reached) == rank(sites) == rank(reached + sites))


def _floats(transform: str):
    big, small = parse_transform(transform)
    return (np.array([[float(v) for v in row] for row in big]),
            np.array([float(v) for v in small]))


def _predict(phase, instrument=None) -> np.ndarray:
    ref = rx.Refinement(Structure(phases=[phase]), instrument or neutron(), history=False)
    return np.asarray(ref.predict(TT))


# --------------------------------------------------------------------------
# B1: the candidate route
# --------------------------------------------------------------------------

@pytest.mark.parametrize("case", HOWARD_STOKES, ids=[c[2] for c in HOWARD_STOKES])
def test_each_howard_stokes_child_states_from_its_candidate(case):
    """The seed's stabiliser is the candidate's group, and the block is complete.

    The seed lies in the driving irrep alone (its isotropy group is the child's
    by definition), so the secondary modes Imma and Amm2 carry start at zero;
    every mode of the record is keyed to the candidate's basis, the driving
    irrep first.  The cell is the parent's, every strain zero and held, and the
    site map is the basis's ``parent_atoms``.
    """
    name, irrep, _, number = case
    parent, cand = _howard_stokes(name, irrep, number)
    statement = D.displacive_statement(parent, candidate=cand)
    phase = statement.phase
    record = phase.distortion_modes
    n_driving = cand.driving.n_modes
    assert all(m.irrep == irrep for m in record.modes[:n_driving])
    assert all(m.irrep != irrep for m in record.modes[n_driving:])
    assert set(statement.seed) == {f"phases.0.distortion_modes.modes.{i}.amplitude"
                                   for i in range(n_driving)}
    amps = [m.amplitude.value for m in record.modes]
    assert math.hypot(*amps[:n_driving]) == pytest.approx(D.DISTORTION_SEED, rel=1e-12)
    assert amps[0] > 0.0 and amps[n_driving:] == [0.0] * (len(amps) - n_driving)

    fields, actions = _fields(parent, statement, cand.driving)
    n_h = len(D._operations(D._group(cand.child))[0])
    assert D._stabiliser_order(np.tensordot(amps, fields, axes=1), actions) == n_h

    assert _reaches_every_free_coordinate(phase)
    assert not _reaches_every_free_coordinate(phase, drop=len(record.modes) - 1)

    pc = phase.parent_cell
    assert pc is not None and pc.space_group == parent.space_group
    assert pc.transform == record.transform
    assert all(s.value == 0.0 and not s.vary for s in pc.strain)
    assert statement.biso_ties == D.parent_site_ties(statement.site_map, phase.atoms)
    assert set(statement.site_map) <= {int(i) for i in cand.basis.parent_atoms}
    for atom, s in zip(phase.atoms, statement.site_map, strict=True):
        assert atom.species == parent.atoms[s].species
    ParameterTable(Structure(phases=[phase]), neutron())


def test_a_seed_along_one_mode_of_a_rank_two_direction_keeps_more_than_the_child():
    """The stabiliser check's positive arm on the candidate route.

    At M the (a,b) direction of the O site's polar irrep has a P 1 2/m 1 child
    and six driving modes; a field along any one of them sits on a
    higher-symmetry sub-direction for at least one of them, so the comparison
    with the child's order can fail, and the generic seed is what passes it.
    """
    parent, cands = _candidates("m")
    (cand,) = [c for c in cands if c.label == "S9(a,b)"]
    statement = D.displacive_statement(parent, candidate=cand)
    fields, actions = _fields(parent, statement, cand.driving)
    n_h = len(D._operations(D._group(cand.child))[0])
    singles = [D._stabiliser_order(f, actions) for f in fields[:cand.driving.n_modes]]
    assert max(singles) > n_h
    seed = [m.amplitude.value for m in statement.phase.distortion_modes.modes]
    assert D._stabiliser_order(np.tensordot(seed, fields, axes=1), actions) == n_h


def test_a_refused_or_unverified_candidate_is_refused_by_name():
    """A candidate with no child, or one that failed verification, states nothing.

    Positive arm: the same candidate, unmodified, states, under either
    reference to one record (its child sits at the parent's metric, so the
    parent's cell is its Γ-average).  The two spellings cannot be mixed, an
    unknown reference is refused, and a candidate built from another parent
    is refused.
    """
    parent, cand = _howard_stokes("r", "S10", 140)
    stated = D.displacive_statement(parent, candidate=cand).phase.distortion_modes
    average = D.displacive_statement(parent, candidate=cand,
                                     reference="average").phase.distortion_modes
    assert stated.reference_cell == pytest.approx(average.reference_cell, rel=1e-12)
    assert [m.amplitude.value for m in stated.modes] == pytest.approx(
        [m.amplitude.value for m in average.modes], abs=1e-12)
    refused = dataclasses.replace(cand, child=None, transform=None, basis=None,
                                  refusal=I.DistortionRefusal(
                                      code="DISTORTION_CHILD_LARGER",
                                      message="DISTORTION_CHILD_LARGER: the draws", draws=(8,),
                                      operations=4))
    with pytest.raises(ValueError, match="has no child to state: DISTORTION_CHILD_LARGER"):
        D.displacive_statement(parent, candidate=refused)
    unverified = dataclasses.replace(cand, candidate=dataclasses.replace(
        cand.candidate, verified=False, verification_reason="outside the allowed span"))
    with pytest.raises(ValueError, match=r"failed verification \(outside the allowed span\)"):
        D.displacive_statement(parent, candidate=unverified)
    with pytest.raises(ValueError, match="not both"):
        D.displacive_statement(parent, cand.child, cand.transform, candidate=cand)
    with pytest.raises(ValueError, match="needs child and transform"):
        D.displacive_statement(parent)
    with pytest.raises(ValueError, match="reference must be one of"):
        D.displacive_statement(parent, candidate=cand, reference="child")
    other = parent.model_copy(update={"atoms": [
        a.model_copy(update={"species": "Ti" if a.species == "Mn" else a.species})
        for a in parent.atoms]})
    with pytest.raises(ValueError, match="was not built from this parent"):
        D.displacive_statement(other, candidate=cand)


def test_a_parent_whose_cell_moved_since_the_candidate_was_built_is_refused():
    """Yue's review of #1533, item 1: the old cell was taken silently.

    NaTaO₃'s cubic parent with its edge scaled by 1.01 passes the atoms check
    (the same sites, species and fractional positions) but is not the parent
    the candidate was built on; the statement used to return the old parent's
    edge.  Positive arm: the unmoved parent states, and a shift of the order of
    round-off (1e-9) is not a move.  The refusal's fix works: rerun on the moved
    parent, the candidate states (#2024 item 2: a parent ``distortion_candidates``
    accepts builds its children at the cell the statement reads, so this refusal
    is reached only by a parent whose cell moved after the call).
    """
    parent, cand, _, _ = _natao3_route()
    D.displacive_statement(parent, candidate=cand)
    nudged = natao3_parent(parent.cell.a.value * (1.0 + 1e-9))
    D.displacive_statement(nudged, candidate=cand)
    moved = natao3_parent(parent.cell.a.value * 1.01)
    with pytest.raises(ValueError, match=r"another parent cell.*rerun distortion_candidates"):
        D.displacive_statement(moved, candidate=cand)
    # the message's fix works: rerun on the moved parent, its candidate states
    (rerun,) = [c for c in I.distortion_candidates(moved, K_M, sites=list(cand.sites))
                if c.label == cand.label]
    D.displacive_statement(moved, candidate=rerun)


def test_a_tied_edge_is_refused_as_the_parameter_table_refuses_it():
    """Yue's review of #1533, round 2, item 1, second half: ``check_cell_ties``.

    The P4/mbm child's ``b`` is tied to ``a``.  The table accepts a ``b``
    within ``SYMMETRY_LENGTH_RTOL`` (1e-5, relative) of ``a`` and refuses one
    beyond it (#1698); the statement agrees arm for arm, so a cell the table
    refuses is not silently stated with ``b`` replaced by ``a``.  Positive arm:
    1e-9 to 5e-6 (inside, clear of the tolerance's edge) state, and equal the
    exact tie's statement (round 1, item 2).  The candidate route reads the
    parent through the same check, so a cubic parent whose ``b`` is 1e-3 off
    its ``a`` is refused there too, and a 1e-9 one states.
    """
    from rietx.crystallography.symmetry import SYMMETRY_LENGTH_RTOL

    cell = natao3_child().cell
    exact = D.displacive_statement(natao3_parent(), natao3_child(), NATAO3_T).phase
    for rel in (1e-9, 1e-7, 5e-6, 2e-5, 1e-3, 1e-2):
        child = natao3_child(cell=cell.model_copy(update={
            "b": cell.b.model_copy(update={"value": cell.a.value * (1.0 + rel)})}))
        if rel <= SYMMETRY_LENGTH_RTOL:
            ParameterTable(Structure(phases=[child]), neutron())
            got = D.displacive_statement(natao3_parent(), child, NATAO3_T).phase
            assert got.parent_cell == exact.parent_cell, rel
            assert [got.cell.model_dump()[n]["value"] for n in ("a", "b", "c", "gamma")] == \
                [exact.cell.model_dump()[n]["value"] for n in ("a", "b", "c", "gamma")], rel
        else:
            with pytest.raises(ValueError, match="ties phases.0.cell.b to a"):
                ParameterTable(Structure(phases=[child]), neutron())
            with pytest.raises(ValueError, match="ties child.cell.b to a"):
                D.displacive_statement(natao3_parent(), child, NATAO3_T)

    parent, cand, _, _ = _natao3_route()
    exact = D.displacive_statement(parent, candidate=cand).phase
    for rel, refused in ((1e-9, False), (5e-6, False), (1e-3, True)):
        skewed = parent.model_copy(update={"cell": parent.cell.model_copy(update={
            "b": parent.cell.b.model_copy(update={"value": parent.cell.a.value * (1.0 + rel)})})})
        if refused:
            with pytest.raises(ValueError, match="ties parent.cell.b to a"):
                D.displacive_statement(skewed, candidate=cand)
            with pytest.raises(ValueError, match="ties parent.cell.b to a"):
                I.distortion_candidates(skewed, K_M, sites=list(cand.sites))
        else:
            # the parent skewed after the candidate was built, and before (#2024
            # item 2: built on the skewed parent, the 5e-6 one did not state)
            D.displacive_statement(skewed, candidate=cand)
            (again,) = [c for c in I.distortion_candidates(skewed, K_M, sites=list(cand.sites))
                        if c.label == cand.label]
            got = D.displacive_statement(skewed, candidate=again).phase
            assert got.model_dump() == exact.model_dump(), rel


def test_distortion_candidates_reads_the_parent_cell_as_its_table_reads_it():
    """#2024, round 1, item 2: one reading of the parent's cell, from candidate to statement.

    A cubic 3.9475 Å parent at R (Yue's case), c stored off a by 0, 5e-6, 5e-5
    and 1e-3.  Inside ``SYMMETRY_LENGTH_RTOL`` (1e-5) the parent's table imposes
    c = a, and so does ``distortion_candidates``: all 22 candidates state through
    ``candidate=``, each record equal to the exact parent's.  Before, the child's
    cell was built at the point-group average of the raw cell and the basis at the
    tied cell, 3.3e-6 apart at 5e-6, so 0 of 22 stated, each refused with "rerun
    distortion_candidates on this parent", which returned the same candidates.
    Past the tolerance the call is refused before any work, with the table's own
    fix and no argument the call lacks (it named ``reference='average'``, which
    ``distortion_candidates`` does not take).
    """
    from rietx.crystallography.symmetry import SYMMETRY_LENGTH_RTOL

    exact = perovskite(3.9475)
    expected = I.distortion_candidates(exact, K_R)
    assert len(expected) == 22 and all(c.refusal is None for c in expected)
    records = [D.displacive_statement(exact, candidate=c).phase.model_dump() for c in expected]
    takes = set(inspect.signature(I.distortion_candidates).parameters)
    for rel in (0.0, 5e-6, 5e-5, 1e-3):
        parent = perovskite(3.9475)
        parent.cell.c.value = 3.9475 * (1.0 + rel)
        if rel <= SYMMETRY_LENGTH_RTOL:
            got = I.distortion_candidates(parent, K_R)
            assert [c.label for c in got] == [c.label for c in expected], rel
            for c, record in zip(got, records, strict=True):
                stated = D.displacive_statement(parent, candidate=c).phase.model_dump()
                assert stated == record, (rel, c.label)
            continue
        with pytest.raises(ValueError) as info:
            I.distortion_candidates(parent, K_R)
        message = str(info.value)
        assert message.startswith("REFERENCE_CELL_NOT_PARENT_SYMMETRIC: "), message
        assert "ties parent.cell.c to a" in message and "Set c to 3.9475" in message, message
        assert "reference" not in message, message
        assert set(re.findall(r"\b(\w+)=", message)) <= takes, message


def test_an_operator_list_parent_is_read_as_its_symbol_is_and_refused_past_the_band():
    """A parent stated by an operator list: one reading of its cell.

    Inside the parameter table's band its cell takes the Reynolds average over
    its operations and every candidate states through ``candidate=``; past the
    band it is refused at the drift its symbol is refused at, with
    ``check_cell_ties``' own fix and no ``reference=`` from
    ``distortion_candidates``, while the routes that take ``reference=`` still
    offer ``reference='average'``.  Before, the list was refused past 1e-9
    (relative) by every route, its symbol accepted to 1e-5, and nothing said so.
    Positive arm: the exact parent is read unchanged.
    """
    ops = [op.triplet() for op in gemmi.SpaceGroup("P m -3 m").operations()]
    exact = perovskite(3.9475).model_copy(update={"symmetry_operations": ops})
    cands = I.distortion_candidates(exact, K_R, sites=["O"])
    assert cands and all(c.refusal is None for c in cands)
    assert {c.parent_cell_reading.how for c in cands} == {"unchanged"}
    records = {c.label: D.displacive_statement(exact, candidate=c).phase.model_dump()
               for c in cands}
    for rel in (5e-9, 5e-6):
        parent = perovskite(3.9475).model_copy(update={"symmetry_operations": ops})
        parent.cell.c.value = 3.9475 * (1.0 + rel)
        got = I.distortion_candidates(parent, K_R, sites=["O"])
        assert [c.label for c in got] == list(records), rel
        for c in got:
            assert c.parent_cell_reading.how == "projection", rel
            assert c.parent_cell_reading.moves["c"] == pytest.approx(-2 * rel / 3, rel=1e-3)
            stated = D.displacive_statement(parent, candidate=c).phase
            # the child is built at the projected cubic edge, 3.9475·(1 + rel/3)
            before = records[c.label]["cell"]["a"]["value"]
            assert stated.cell.a.value / before == pytest.approx(1 + rel / 3, rel=1e-9)
    parent = perovskite(3.9475).model_copy(update={"symmetry_operations": ops})
    parent.cell.c.value = 3.9475 * (1.0 + 5e-5)
    with pytest.raises(ValueError) as info:
        I.distortion_candidates(parent, K_R, sites=["O"])
    message = str(info.value)
    assert message.startswith("REFERENCE_CELL_NOT_PARENT_SYMMETRIC: "), message
    assert "ties parent.cell.c to a" in message and "reference" not in message, message
    with pytest.raises(ValueError, match=r"pass reference='average'"):
        D.distortion_basis(parent, cands[0].child, cands[0].transform)
    # a candidate's statement takes either reference, so its refusal offers neither
    with pytest.raises(ValueError) as info:
        D.displacive_statement(parent, candidate=cands[0], reference="average")
    assert "ties parent.cell.c to a" in str(info.value) and "pass reference" not in str(info.value)
    symbol = perovskite(3.9475)
    symbol.cell.c.value = 3.9475 * (1.0 + 5e-5)
    with pytest.raises(ValueError, match="ties parent.cell.c to a"):
        I.distortion_candidates(symbol, K_R, sites=["O"])


def test_a_symmetry_fixed_angle_is_refused_as_the_parameter_table_refuses_it():
    """Yue's review of #1533, round 2, item 1: "refused, not normalised".

    ``gamma`` of the P4/mbm child is fixed at 90°.  The table accepts one within
    ``SYMMETRY_ANGLE_TOL_DEG`` and refuses one beyond it; the statement agrees
    arm for arm, so a cell the table refuses is not silently rewritten to 90°
    and refined.  Positive arm: 0.0005° (inside) states, and equals the exact
    cell's statement.
    """
    from rietx.crystallography.symmetry import SYMMETRY_ANGLE_TOL_DEG

    cell = natao3_child().cell
    exact = D.displacive_statement(natao3_parent(), natao3_child(), NATAO3_T).phase
    for delta in (0.0005, 0.002, 0.1, 1.0):
        child = natao3_child(cell=cell.model_copy(update={
            "gamma": cell.gamma.model_copy(update={"value": 90.0 + delta})}))
        if delta <= SYMMETRY_ANGLE_TOL_DEG:
            ParameterTable(Structure(phases=[child]), neutron())
            got = D.displacive_statement(natao3_parent(), child, NATAO3_T).phase
            assert got.parent_cell == exact.parent_cell, delta
        else:
            with pytest.raises(ValueError, match="fixes gamma"):
                ParameterTable(Structure(phases=[child]), neutron())
            with pytest.raises(ValueError, match="fixes gamma"):
                D.displacive_statement(natao3_parent(), child, NATAO3_T)


# --------------------------------------------------------------------------
# B2: the derived cell on every statement
# --------------------------------------------------------------------------

def test_a_stated_child_keeps_its_own_cell_as_the_parents_plus_held_strain():
    """Kennedy's tetragonal cell: the cubic parent's edge plus one held strain.

    The parent's cell is the parent-symmetric part of the child's metric and
    the strain the rest, so the stated cell comes back to round-off.  Positive
    arm: a child cell its group forbids (a ≠ b under P4/mbm) is not a parent
    metric plus an allowed strain, and is refused.
    """
    statement = D.displacive_statement(natao3_parent(), natao3_child(0.0), NATAO3_T)
    phase = statement.phase
    want = natao3_child(0.0).cell.lengths_angles()
    assert phase.cell.lengths_angles() == pytest.approx(want, abs=1e-12)
    pc = phase.parent_cell
    assert pc.cell.a.value == pc.cell.b.value == pc.cell.c.value
    a_avg = math.sqrt((2 * (5.5503 / math.sqrt(2)) ** 2 + 3.9335 ** 2) / 3)
    assert pc.cell.a.value == pytest.approx(a_avg, rel=1e-14)
    (strain,) = pc.strain
    assert strain.value < 0.0 and not strain.vary  # c longer: E = diag(1, 1, -2)/√6
    table = ParameterTable(Structure(phases=[phase]), neutron())
    assert table.derived_paths() == {f"phases.0.cell.{n}" for n in
                                     ("a", "b", "c", "alpha", "beta", "gamma")}

    skewed = natao3_child(0.0).model_copy(update={"cell": rx.Cell(
        a=P_(value=5.5503), b=P_(value=5.56), c=P_(value=3.9335), alpha=P_(value=90.0),
        beta=P_(value=90.0), gamma=P_(value=90.0))})
    # b is 1.7e-3 (relative) off the a its group ties it to: refused as the
    # child's own table refuses it (``check_cell_ties``, Yue's review of #1533,
    # round 2, item 1) ...
    with pytest.raises(ValueError, match="ties child.cell.b to a"):
        D.displacive_statement(natao3_parent(), skewed, NATAO3_T)
    # ... and a child stated by an operator list has no symbol to tie from, so
    # a cell its operations forbid is refused by the decomposition instead
    import gemmi

    ops = [op.triplet() for op in gemmi.SpaceGroup("P 4/m b m").operations()]
    listed = skewed.model_copy(update={"symmetry_operations": ops})
    with pytest.raises(ValueError, match="does not have the symmetry its group states"):
        D.displacive_statement(natao3_parent(), listed, NATAO3_T)


def test_a_parent_stated_by_its_operations_leaves_the_child_its_own_cell():
    """``ParentCell`` names its parent by symbol, so an operator-list parent has none."""
    import gemmi

    parent = natao3_parent()
    ops = [op.triplet() for op in gemmi.SpaceGroup("P m -3 m").operations()]
    listed = parent.model_copy(update={"symmetry_operations": ops})
    statement = D.displacive_statement(listed, natao3_child(0.0), NATAO3_T)
    assert statement.phase.parent_cell is None
    assert statement.phase.cell == natao3_child(0.0).cell
    assert D.displacive_statement(parent, natao3_child(0.0), NATAO3_T).phase.parent_cell


CELL = ("a", "b", "c", "alpha", "beta", "gamma")
CARRIERS = ("phases.0.parent_cell.cell.*", "phases.0.parent_cell.strain.*")


def _stated_free(child, moved=(3,)):
    """``child`` as the GSAS and GSAS-II importers state a refined one: every
    cell flag free (``111111``), and the coordinates of the atoms in ``moved``
    free too (NaTaO₃'s O2; the other three sit on fully fixed positions)."""
    def free(p):
        return p.model_copy(update={"vary": True})
    return child.model_copy(update={
        "cell": child.cell.model_copy(update={n: free(getattr(child.cell, n)) for n in CELL}),
        "atoms": [a.model_copy(update={c: free(getattr(a, c)) for c in "xyz"})
                  if j in moved else a for j, a in enumerate(child.atoms)]})


def test_an_imported_childs_free_flags_come_back_held_and_recorded():
    """Michael's ruling of 2026-11-24 (WP-1419 C3b, round 4 of #1533): the importer shape states with no raise and no warning.

    The child's six cell rows come back held, each recorded in
    ``DisplaciveStatement.held`` with the parent's paths that carry it, and
    the moved O2's x, y with the amplitude that moves them (its z is fixed by
    the child's group, so nothing carries it).  One ``info`` row,
    ``CHILD_VARY_RESET``, names every reset path.  Control: the same child
    stated with every flag held resets nothing and says nothing.
    """
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        statement = D.displacive_statement(
            natao3_parent(), _stated_free(natao3_child()), NATAO3_T)
    phase = statement.phase
    assert not any(getattr(phase.cell, n).vary for n in CELL)
    assert not any(getattr(phase.atoms[3], c).vary for c in "xyz")
    amp = "phases.0.distortion_modes.modes.0.amplitude"
    # the P4/mbm child's three angles are 90 degrees by its group: neither the
    # parent's cell nor a strain moves them, so nothing carries them (round 5)
    assert statement.held == (
        *(D.HeldVary(f"phases.0.cell.{n}", CARRIERS) for n in ("a", "b", "c")),
        *(D.HeldVary(f"phases.0.cell.{n}", ()) for n in ("alpha", "beta", "gamma")),
        D.HeldVary("phases.0.atoms.O2.x", (amp,)), D.HeldVary("phases.0.atoms.O2.y", (amp,)),
        D.HeldVary("phases.0.atoms.O2.z", ()))
    (note,) = statement.diagnostics
    assert (note.level, note.code) == ("info", "CHILD_VARY_RESET")
    assert note.where == [h.path for h in statement.held] and note.value == 9.0
    for h in statement.held:
        assert h.path in note.message
    assert all(c in note.message for c in (*CARRIERS, amp))
    # one reason per kind of row (Yue, round 6): a mode never moves a cell row, so the
    # angles read "nothing moves it"; O2's z is the one a mode would move but the group fixes
    assert ("phases.0.cell.alpha, phases.0.cell.beta, phases.0.cell.gamma "
            "(fixed by the child's group: nothing moves it); "
            "phases.0.atoms.O2.z (fixed by the child's group: no mode moves it)") in note.message
    assert note.message.count("fixed by the child's group") == 2
    # the suggestion says "each row that has a carrier", since three reset rows have none
    assert "Free what carries each row that has a carrier instead" in note.suggestion
    assert "derived by the statement" in note.message

    quiet = D.displacive_statement(natao3_parent(), natao3_child(), NATAO3_T)
    assert quiet.held == () and quiet.diagnostics == ()


def test_the_reset_note_reads_true_for_one_row_and_for_rows_that_all_have_a_carrier():
    """The suggestion's wording follows the rows reset (Yue, round 6 of #1533, follow-ups 3 to 5).

    One reset row with no carrier reads "this row", "it"; reset rows that
    all have a carrier keep "each row"; a cell row nothing moves reads
    "nothing moves it", where an atom row the group fixes says "no mode moves it".
    """
    child = natao3_child()
    only_z = child.model_copy(update={"atoms": [
        a.model_copy(update={"z": a.z.model_copy(update={"vary": True})}) if j == 3 else a
        for j, a in enumerate(child.atoms)]})
    (note,) = D.displacive_statement(natao3_parent(), only_z, NATAO3_T).diagnostics
    assert note.suggestion == (
        "Nothing carries this row: the child's group fixes it, so there is nothing to free.")
    assert "phases.0.atoms.O2.z (fixed by the child's group: no mode moves it)" in note.message
    only_abc = child.model_copy(update={"cell": child.cell.model_copy(update={
        n: getattr(child.cell, n).model_copy(update={"vary": True}) for n in ("a", "b", "c")})})
    (note,) = D.displacive_statement(natao3_parent(), only_abc, NATAO3_T).diagnostics
    assert note.suggestion.startswith("Free what carries each row instead")
    only_angle = child.model_copy(update={"cell": child.cell.model_copy(update={
        "alpha": child.cell.alpha.model_copy(update={"vary": True})})})
    (note,) = D.displacive_statement(natao3_parent(), only_angle, NATAO3_T).diagnostics
    assert "phases.0.cell.alpha (fixed by the child's group: nothing moves it)" in note.message
    assert note.suggestion == (
        "Nothing carries this row: the child's group fixes it, so there is nothing to free.")


def test_held_because_names_what_carries_a_reset_cell_row_and_a_moved_coordinate():
    """``ParameterRow.held_because`` on ``cell.a`` names the parent's paths (WP-1419 C3b, round 4 of #1533).

    It used to read "structurally fixed by symmetry or by the model", which
    sends a caller looking for a symmetry; a moved atom's x reads as its tie
    onto the amplitude.  Control: the child stated on its own keeps a
    refinable ``cell.a`` with no ``carried_by``.
    """
    statement = D.displacive_statement(natao3_parent(), _stated_free(natao3_child()), NATAO3_T)
    ref = rx.Refinement(Structure(phases=[statement.phase]), neutron(), history=False)
    rows = {r.path: r for r in ref.parameters()}
    a = rows["phases.0.cell.a"]
    assert not a.refinable and a.carried_by == CARRIERS
    assert a.held_because == (
        "derived from the parent's cell (Phase.parent_cell): free "
        "phases.0.parent_cell.cell.*, which phases.*.cell.* reaches, and a strain "
        "only by naming phases.0.parent_cell.strain.*")
    # an angle the child's group fixes at 90 deg is moved by nothing: it keeps
    # the symmetry reason, where a carrier would send the caller to free what
    # leaves it where it is (Yue, round 5)
    for name in ("alpha", "beta", "gamma"):
        angle = rows[f"phases.0.cell.{name}"]
        assert not angle.refinable and angle.carried_by == ()
        assert angle.held_because == "structurally fixed by symmetry or by the model"
    x = rows["phases.0.atoms.O2.x"]
    assert not x.refinable and x.carried_by is None
    assert "phases.0.distortion_modes.modes.0.amplitude" in x.held_because
    assert rows["phases.0.parent_cell.cell.a"].carried_by is None

    own = rx.Refinement(Structure(phases=[natao3_child()]), neutron(), history=False)
    row = {r.path: r for r in own.parameters()}["phases.0.cell.a"]
    assert row.refinable and row.carried_by is None and row.held_because == ""


def test_a_parent_stated_by_its_operations_keeps_the_childs_cell_flags():
    """An operator-list parent has no ``ParentCell``, so the child's own cell
    refines under its own group, flags and all (WP-1419 C3b, round 4 of #1533).  Its moved atoms are
    still derived, so their coordinates are reset and said."""
    import gemmi

    parent = natao3_parent()
    ops = [op.triplet() for op in gemmi.SpaceGroup("P m -3 m").operations()]
    listed = parent.model_copy(update={"symmetry_operations": ops})
    child = _stated_free(natao3_child())
    statement = D.displacive_statement(listed, child, NATAO3_T)
    assert statement.phase.parent_cell is None
    assert statement.phase.cell == child.cell
    assert all(h.path.startswith("phases.0.atoms.O2.") for h in statement.held)
    (note,) = statement.diagnostics
    assert "phases.0.cell" not in note.message
    rows = {r.path: r for r in rx.Refinement(
        Structure(phases=[statement.phase]), neutron(), history=False).parameters()}
    assert rows["phases.0.cell.a"].vary and rows["phases.0.cell.a"].carried_by is None


def test_the_cell_glob_frees_the_parents_edge_and_no_strain():
    """``phases.*.cell.*`` on a stated child frees ``parent_cell.cell.a`` alone (WP-1419 C3b, round 4 of #1533).

    The child's rows are derived and the strain is freed only by naming it,
    which is what ``held`` and the info row tell a caller who stated the
    child's cell free.  Positive arm: naming the strain frees it.
    """
    statement = D.displacive_statement(natao3_parent(), _stated_free(natao3_child()), NATAO3_T)
    ref = rx.Refinement(Structure(phases=[statement.phase]), neutron(), history=False)
    freed = ref.set_vary(["phases.*.cell.*"])
    assert freed == ["phases.0.parent_cell.cell.a"]
    assert ref.set_vary([STRAINS]) == ["phases.0.parent_cell.strain.0"]


def test_the_suggestion_names_only_what_carries_a_reset_row():
    """Round 5, item 2: the suggestion is built from ``held``'s carriers.

    An operator-list parent has no ``parent_cell``, so only O2's x and y are
    reset and the suggestion names the amplitude, not the parent's edges.  A
    child whose group allows no strain (Cmc21 in the Pnma parent) is carried
    by the parent's cell alone, and naming the strain would return ``[]``.
    Only O2's z stated free, which nothing carries, says there is nothing to
    free.  Control: the NaTaO3 import names all three ways.
    """
    import gemmi

    parent = natao3_parent()
    ops = [op.triplet() for op in gemmi.SpaceGroup("P m -3 m").operations()]
    listed = parent.model_copy(update={"symmetry_operations": ops})
    (note,) = D.displacive_statement(listed, _stated_free(natao3_child()), NATAO3_T).diagnostics
    assert "distortion_modes.modes.*.amplitude" in note.suggestion
    assert "cell" not in note.suggestion and "strain" not in note.suggestion

    case, _, n_strain = REFUSED_FIVE[1]
    assert n_strain == 0
    supercell = supercell_child(*case)
    child = _stated_free(supercell.phase, moved=())
    statement = D.displacive_statement(_lamno3(), child, _floats(supercell.transform))
    (note,) = statement.diagnostics
    assert statement.phase.parent_cell.strain == []
    assert "phases.*.cell.* reaches the parent's cell edges" in note.suggestion
    assert "strain" not in note.suggestion

    own = natao3_child()
    z_only = own.model_copy(update={"atoms": [
        a.model_copy(update={"z": a.z.model_copy(update={"vary": True})}) if j == 3 else a
        for j, a in enumerate(own.atoms)]})
    statement = D.displacive_statement(natao3_parent(), z_only, NATAO3_T)
    assert statement.held == (D.HeldVary("phases.0.atoms.O2.z", ()),)
    (note,) = statement.diagnostics
    assert "nothing to free" in note.suggestion and "phases.*" not in note.suggestion
    assert "fixed by the child's group" in note.message
    assert "derived by the statement" not in note.message

    (full,) = D.displacive_statement(
        natao3_parent(), _stated_free(natao3_child()), NATAO3_T).diagnostics
    for way in ("phases.*.cell.*", "phases.*.parent_cell.strain.*",
                "phases.*.distortion_modes.modes.*.amplitude"):
        assert way in full.suggestion


def _moves(table, block, step=1e-3):
    """Per child cell row, whether the parent's cell and the strains move it:
    a finite step through ``evaluate``, the table's own entries, with a tied
    parent entry stepped with its source.  No Jacobian."""
    by_path = {e.path: e for e in table.entries}
    x = np.array([by_path[q].value for q in block.inputs])
    base = np.asarray(block.evaluate(x))
    out = np.zeros((6, 2), dtype=bool)
    free = [i for i, q in enumerate(block.inputs[:6])
            if by_path[q].tie is None and not by_path[q].locked]
    edge = x.copy()
    for i, q in enumerate(block.inputs[:6]):
        tie = by_path[q].tie
        if i in free:
            edge[i] += step
        elif tie is not None:
            edge[i] += step if block.inputs.index(tie.terms[0][0]) in free else 0.0
    out[:, 0] = np.abs(np.asarray(block.evaluate(edge)) - base) > 1e-7
    for j in range(6, len(x)):
        y = x.copy()
        y[j] += step
        out[:, 1] |= np.abs(np.asarray(block.evaluate(y)) - base) > 1e-7
    return out


def _stated_cases():
    for name, irrep, label, number in HOWARD_STOKES:
        parent, cand = _howard_stokes(name, irrep, number)
        yield f"{label}", D.displacive_statement(parent, candidate=cand).phase
    parent = _lamno3()
    for case, label, _ in REFUSED_FIVE:
        sc = supercell_child(*case)
        yield label, D.displacive_statement(parent, sc.phase, _floats(sc.transform)).phase


def test_a_cell_row_lists_only_the_paths_that_move_it():
    """Round 5, item 1: ``carried_by`` and ``held`` name what moves a row.

    Over every candidate child and the five Pnma children, a row's carriers
    are the parent's-cell and strain globs whose finite step (through
    ``ParentCellBlock.evaluate``, no Jacobian) moves that row.  Positive arm:
    the sweep finds rows moved by both globs, by the strain alone (a monoclinic
    angle), by the edges alone, and by neither (a right angle the child's group
    keeps), or the check cannot fail the way the old fixed list did.
    """
    from rietx.params.parent_cell import _MOVES_TOL, ParentCellBlock

    seen = set()
    zeros, live = [], []
    for label, phase in _stated_cases():
        table = ParameterTable(Structure(phases=[phase]), neutron())
        (block,) = [b for b in table._cell_blocks if isinstance(b, ParentCellBlock)]
        rows = table.parent_cell_rows()
        by_path = {e.path: e.value for e in table.entries}
        mag = np.abs(block.jacobian(np.array([by_path[q] for q in block.inputs])))
        zeros.extend(mag[mag <= _MOVES_TOL])
        live.extend(mag[mag > _MOVES_TOL])
        moves = _moves(table, block)
        for i, q in enumerate(block.outputs):
            want = tuple(g for g, m in zip(CARRIERS, moves[i], strict=True) if m)
            assert rows[q] == want, (label, q)
            seen.add(want)
    assert seen == {CARRIERS, (CARRIERS[1],), (CARRIERS[0],), ()}, seen
    # the margin ``_MOVES_TOL``'s audit row rests on: a structural zero is round-off
    # and a live entry is far above the floor, so the cut is not a coin toss
    assert max(zeros) < _MOVES_TOL * 1e-3 and min(live) > _MOVES_TOL * 1e3, (
        max(zeros), min(live))


def test_a_tied_parent_edge_carries_only_through_its_source():
    """``ParentCellBlock.carriers`` steps a tied edge with its source (round 5).

    P takes the child's c axis to b + c, so an orthogonal child's alpha is
    cos = b / sqrt(b^2 + c^2): either edge moves it alone, and c tied to b
    (a parent group that equates them) leaves it where it was.  Control: the
    same map with c free moves alpha.
    """
    from rietx.params.parent_cell import ParentCellBlock

    p = [[1, 0, 0], [0, 1, 1], [0, 0, 1]]
    block = ParentCellBlock("p.cell", "c.cell", [], p, np.zeros((0, 3, 3)))
    x = np.array([4.0, 5.0, 5.0, 90.0, 90.0, 90.0])
    alpha = 3
    assert not block.carriers(x, ties={2: 1}, held=(3, 4, 5))[alpha, 0]
    assert block.carriers(x, ties={}, held=(3, 4, 5))[alpha, 0]
    # a cell edge outside the tie still moves its own lengths
    assert block.carriers(x, ties={2: 1}, held=(3, 4, 5))[0, 0]


@pytest.mark.parametrize("kw", [{}, {"scale": 2.0, "offset": 0.5}], ids=["equal", "affine"])
def test_a_parent_edge_tied_outside_its_block_lists_and_names_no_false_carrier(kw):
    """Round 6: ``parameters()`` survives a parent edge tied to a path outside its block.

    The parent and its stated child side by side with one parent cell:
    ``phases.1.parent_cell.cell.a`` follows ``phases.0.cell.a``.  The table
    once looked every tied entry's source up among the block's own six inputs
    and raised ``KeyError``, so the project stopped listing its rows.  An edge
    tied outside is no column of the block's edge glob (``set_vary`` on it
    leaves it tied), so no row names that glob for it; the rows it moves name
    the tie's source instead (Michael's ruling of 2026-12-02, WP-1419 C3b, round 6 of #1533).  Control: the same
    project untied keeps both carriers.
    """
    statement = D.displacive_statement(natao3_parent(), _stated_free(natao3_child()), NATAO3_T)
    ref = rx.Refinement(Structure(phases=[natao3_parent(), statement.phase]), neutron(),
                        history=False)
    both = ("phases.1.parent_cell.cell.*", "phases.1.parent_cell.strain.*")

    def carried():
        rows = {r.path: r for r in ref.parameters()}
        return rows, {n: rows[f"phases.1.cell.{n}"].carried_by for n in ("a", "b", "c", "alpha")}

    _, before = carried()
    assert before == {"a": both, "b": both, "c": both, "alpha": ()}
    ref.tie("phases.1.parent_cell.cell.a", "phases.0.cell.a", **kw)
    rows, after = carried()
    assert rows["phases.1.parent_cell.cell.a"].tie is not None
    # the cubic parent's b and c already follow a, so the block's three edges
    # are all tied: only the strain frees anything on the child
    # Michael's ruling of 2026-12-02 (round 6 of #1533): the strain still frees them, and so does the
    # tie's source, which the edge follows; the block's own edge glob does not
    src = ("phases.0.cell.a",)
    assert after == {"a": (*both[1:], *src), "b": (*both[1:], *src),
                     "c": (*both[1:], *src), "alpha": ()}, after
    for n in ("a", "b", "c"):
        assert rows[f"phases.1.cell.{n}"].held_because == (
            "derived from the parent's cell (Phase.parent_cell): free phases.0.cell.a, "
            "which the tied parent edge follows, and a strain only by naming "
            "phases.1.parent_cell.strain.*")
    ref.untie("phases.1.parent_cell.cell.a")
    assert carried()[1] == before


def test_a_strain_free_childs_only_carrier_is_the_outside_tied_edges_source():
    """Michael's ruling of 2026-12-02: a row only an outside-tied parent edge moves names that edge's source.

    The Cmc21 child of the Pnma parent has no strain carrier, and its parent's
    three edges follow another phase's cell (one parent cell, two statements).
    Each cell row then names exactly the sources whose edge a finite step of
    ``ParentCellBlock.evaluate`` says moves it, never the block's edge glob
    (which frees nothing now), and never the symmetry reason; a row nothing
    moves keeps it.  Every named source frees something (``set_vary``) and
    moves the row (``set_values``).  Control: untied, the glob is named.
    """
    from rietx.params.parent_cell import ParentCellBlock

    (label, phase), = [c for c in _stated_cases() if c[0].startswith("Cmc21")][:1]
    parent = _lamno3()
    ref = rx.Refinement(Structure(phases=[parent, phase]), neutron(), history=False)
    edges = "phases.1.parent_cell.cell.*"
    names = ("a", "b", "c")

    def rows():
        return {r.path: r for r in ref.parameters()}

    assert rows()["phases.1.cell.a"].carried_by == (edges,)
    for n in names:
        ref.tie(f"phases.1.parent_cell.cell.{n}", f"phases.0.cell.{n}")
    table = ref._working_table()
    (block,) = [b for b in table._cell_blocks if isinstance(b, ParentCellBlock)]
    values = {e.path: e.value for e in table.entries}
    x = np.array([values[q] for q in block.inputs])
    base = np.asarray(block.evaluate(x))
    moved = {}
    for i, n in enumerate(names):
        y = x.copy()
        y[i] += 1e-3
        moved[n] = np.abs(np.asarray(block.evaluate(y)) - base) > 1e-7
    got = rows()
    seen = set()
    for r, q in enumerate(block.outputs):
        want = tuple(f"phases.0.cell.{n}" for n in names if moved[n][r])
        row = got[q]
        assert row.carried_by == want, (q, row.carried_by, want)
        if want:
            assert not row.refinable and "symmetry" not in row.held_because, row.held_because
            assert row.held_because.startswith("derived from the parent's cell")
            assert all(w in row.held_because for w in want)
            assert edges not in row.held_because
            seen.add(want)
        else:
            assert row.held_because == "structurally fixed by symmetry or by the model"
    assert seen and any(len(w) > 0 for w in seen)
    # every named source frees something and moves the child's row
    q0 = block.outputs[0]
    for src in got[q0].carried_by:
        assert ref.set_vary([src]) == [src]
        before = rows()[q0].value
        ref.set_values({src: rows()[src].value * 1.01})
        assert rows()[q0].value != before, src
        ref.set_values({src: rows()[src].value / 1.01})


def test_the_two_records_name_one_parent_and_one_transform():
    """``distortion_modes`` and ``parent_cell`` agree, or the phase is refused by name.

    By the ``Phase`` validator, and by the table for a copy that skipped it.
    Positive arm: another spelling of the parent's symbol and an origin one
    parent lattice vector away are the same statement, and are accepted.
    """
    phase = D.displacive_statement(natao3_parent(), natao3_child(0.0), NATAO3_T).phase
    data = phase.model_dump()
    pc = data["parent_cell"]
    assert pc["transform"] == data["distortion_modes"]["transform"] == "a-b,a+b,c;0,0,0"
    with pytest.raises(ValidationError, match=r"different \(P, p\)"):
        rx.Phase.model_validate({**data, "parent_cell": {**pc, "transform": "a,b,c;0,0,0"}})
    with pytest.raises(ValidationError, match="name different parents"):
        rx.Phase.model_validate({**data, "parent_cell": {**pc, "space_group": "P 4/m m m"}})
    rx.Phase.model_validate({**data, "parent_cell": {
        **pc, "space_group": "Pm-3m", "transform": "a-b,a+b,c;1,0,-1"}})

    copied = phase.model_copy(update={"parent_cell": phase.parent_cell.model_copy(
        update={"transform": "a,b,2c;0,0,0"})})
    with pytest.raises(ValueError, match=r"phases\.0: .*different \(P, p\)"):
        ParameterTable(Structure.model_construct(phases=[copied]), neutron())


@functools.cache
def _natao3_route():
    """The P4/mbm candidate that carries Kennedy's distortion, and the planted values.

    Two candidates at M have the group P4/mbm (the octahedral tilt and the
    in-plane O shift both do), so the group alone does not name it: the one
    taken is the candidate whose irrep carries the published structure's
    decomposition.  The planted strain is the statement of Kennedy's own cell.
    """
    parent, cands = _candidates("natao3")
    tetragonal = [c for c in cands if c.refusal is None
                  and get_spacegroup(c.child_group).number == 127]
    (row,) = [r for r in D.mode_amplitudes(parent, natao3_child(), NATAO3_T).rows
              if r.amplitude > 0.0]
    (cand,) = [c for c in tetragonal if c.irrep == row.irrep]
    kennedy = D.displacive_statement(parent, natao3_child(), NATAO3_T).phase.parent_cell
    return parent, cand, len(tetragonal), kennedy.strain[0].value


@functools.cache
def _natao3_fits():
    parent, cand, _, _ = _natao3_route()
    data = simulate(natao3_child(), seed=7)
    plan = rx.RefinementPlan.mccusker_structural()
    plan = dataclasses.replace(plan, stages=[
        dataclasses.replace(s, turn_on=[*s.turn_on, STRAINS]) if s.name == "cell" else s
        for s in plan.stages])
    out = {}
    for start in (0.0, 1e-3, -1e-3):
        statement = D.displacive_statement(parent, candidate=cand)
        ref = rx.Refinement(Structure(phases=[statement.phase]), neutron(), history=False)
        if start:
            ref.set_values({"phases.0.parent_cell.strain.0": start})
        result = ref.fit(data, plan=plan, telemetry=False)
        out[start] = (statement, ref, result)
    return out


def test_natao3_through_its_candidate_returns_the_amplitude_and_the_strain():
    """The M-point candidate, seeded by the statement, with its tetragonal strain freed.

    Measured 2026-11-02 (macOS arm64): |A| = 0.378713(1447) Å for the
    planted 0.378621, s = −0.0018404(90) for the planted −0.0018395
    (−0.10 esd), c/a_p − 1 = 0.002255 for Kennedy's 0.002254, Rwp equal to 12
    digits from the strain freed at exactly zero beside the seeded amplitude
    and from either sign of a 1e-3 seed.  The strain's sign is not a domain
    here (no parent operation maps a tetragonal strain to its negative), so it
    is compared signed: from +1e-3 it crosses to the planted negative value.
    """
    _, _, n_tetragonal, planted = _natao3_route()
    assert n_tetragonal == 2
    fits = _natao3_fits()
    _, ref0, result0 = fits[0.0]
    for _start, (statement, ref, result) in fits.items():
        assert statement.seed == {"phases.0.distortion_modes.modes.0.amplitude":
                                  D.DISTORTION_SEED}
        assert result.status == "converged"
        rows = {p.path: p for p in result.parameters}
        amp = rows["phases.0.distortion_modes.modes.0.amplitude"]
        strain = rows["phases.0.parent_cell.strain.0"]
        assert abs(abs(amp.value) - NATAO3_A_TAU) < min(amp.stderr, 0.01)
        assert abs(strain.value - planted) < 2.0 * strain.stderr
        assert result.statistics.rwp == pytest.approx(result0.statistics.rwp, rel=1e-8)
        a, _, c, *_ = ref.structure.phases[0].cell.lengths_angles()
        assert c / (a / math.sqrt(2.0)) - 1.0 == pytest.approx(
            3.9335 / (5.5503 / math.sqrt(2.0)) - 1.0, abs=1e-4)


@pytest.mark.parametrize("case,label,n_strain", REFUSED_FIVE,
                         ids=[f"{c[0]}{c[1]}{c[2]}".replace(" ", "") for c, _, _ in REFUSED_FIVE])
def test_the_five_pnma_children_build_with_modes(case, label, n_strain):
    """Each statement builds, predicts, and at A = 0 is |det P|² × the parent.

    The children ``magnetic_supercell`` states through the parent's cell (a
    C-centred type in a primitive doubled cell), now refined on their modes:
    the parent is the shipped Pnma LaMnO₃ itself, so seven of the modes are
    its own free coordinates (identity irrep) and the rest break its symmetry.
    """
    parent = _lamno3()
    supercell = supercell_child(*case)
    transform = _floats(supercell.transform)
    statement = D.displacive_statement(parent, supercell.phase, transform)
    phase = statement.phase
    assert phase.space_group == label
    assert len(phase.parent_cell.strain) == n_strain
    assert all(s.value == 0.0 for s in phase.parent_cell.strain)
    assert sum(m.parent_invariant for m in phase.distortion_modes.modes) == 7
    assert statement.seed and _reaches_every_free_coordinate(phase)
    ParameterTable(Structure(phases=[phase]), neutron())
    assert np.isfinite(_predict(phase)).all()

    at_zero = D.displacive_statement(parent, supercell.phase, transform, seed=0.0).phase
    biso = [parent.atoms[s].biso.value for s in statement.site_map]
    # at the parent's own scale (``magnetic_supercell`` divides it by |det P|²)
    at_zero = at_zero.model_copy(update={"scale": parent.scale, "atoms": [
        a.model_copy(update={"biso": P_(value=b)})
        for a, b in zip(at_zero.atoms, biso, strict=True)]})
    y_child, y_parent = _predict(at_zero), _predict(parent)
    det = round(abs(np.linalg.det(transform[0])))
    assert np.max(np.abs(y_child - det ** 2 * y_parent)) <= 1e-10 * np.max(y_child)


# --------------------------------------------------------------------------
# strains at the parent
# --------------------------------------------------------------------------

def _strain_flipped(parent, phase) -> list[bool]:
    """Per strain, whether some parent rotation maps it to its negative (Rᵀ·E·R = −E)."""
    sg = get_spacegroup(parent.space_group)
    big, _ = parse_transform(phase.parent_cell.transform)
    basis = metric.strain_basis(
        metric.rotations_of(sg), metric.in_parent_basis(big, metric.rotations_of(D._group(phase))),
        cell_constraints(sg).fixed_angles)
    return [any(np.allclose(r.T @ e @ r, -e) for r in metric.rotations_of(sg)) for e in basis]


def _y(phase, strain: float) -> np.ndarray:
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]), neutron(), history=False)
    ref.set_values({"phases.0.parent_cell.strain.0": strain})
    return np.asarray(ref.predict(TT))


def test_zero_strain_is_stationary_and_even_only_where_an_operation_flips_it():
    """y(+s) = y(−s) at A = 0 for the Cm child's shear; a tetragonal strain is only stationary.

    The shear of C2's Cm child (2a, a+b, c) of Pnma LaMnO₃ is mapped to its
    negative by a parent rotation, so ±s are orientation domains: measured
    2026-11-02, 1.5e-14 to 2.9e-14 of the top at |s| = 1e-3 to 4e-3.  The
    positive arm is NaTaO₃'s tetragonal strain of its cubic parent, which no
    parent rotation flips: the pattern is not even (1.3e-2 of the top at
    1e-3), but its odd part falls as s³ (×7.2 from 1e-3 to 5e-4), so the
    gradient at zero vanishes all the same, which is the all-zero refusal's
    ground for strains.
    """
    supercell = supercell_child((0.5, 0.5, 0), "S1", "(rank 2)#3")
    shear = D.displacive_statement(_lamno3(), supercell.phase, _floats(supercell.transform),
                                   seed=0.0).phase
    assert _strain_flipped(_lamno3(), shear) == [True]
    y0 = _y(shear, 0.0)
    for s in (1e-3, 4e-3):
        assert np.max(np.abs(_y(shear, s) - _y(shear, -s))) <= 1e-12 * y0.max()
        assert np.max(np.abs(_y(shear, s) - y0)) > 1e-2 * y0.max()

    parent, cand, _, _ = _natao3_route()
    tetragonal = D.displacive_statement(parent, candidate=cand, seed=0.0).phase
    assert _strain_flipped(parent, tetragonal) == [False]
    y0 = _y(tetragonal, 0.0)

    def odd(s: float) -> float:
        return float(np.max(np.abs(_y(tetragonal, s) - _y(tetragonal, -s))) / y0.max())

    assert odd(1e-3) > 1e-3
    assert odd(1e-3) / odd(5e-4) > 6.0  # s³; a first-order term would halve it


def _free(phase, globs, values=None, instrument=None):
    inst = neutron() if instrument is None else instrument
    ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]), inst, history=False)
    if values:
        ref.set_values(values)
    return ParameterTable(ref.structure, inst).set_vary(globs, True)


def test_the_all_zero_refusal_covers_the_strains_and_a_held_strain_narrows_it():
    """A stage freeing the block at the parent is refused; off it, it runs.

    At A = 0 and every strain zero, a freed strain alone or a freed amplitude
    alone is refused.  Positive arms: the strain set off zero, or the
    statement's own seed on the amplitude, lets the strain free.  With a held
    non-zero strain (Kennedy's cell stated at its parent positions), an
    M-point amplitude is still refused (a lost parent translation flips it,
    whatever the metric) and the strain itself frees; a Γ amplitude beside a
    held strain is let through (the strain can couple to a Γ mode of its own
    irrep), and refused once the strain is zero.
    """
    parent, cand, _, _ = _natao3_route()
    at_zero = D.displacive_statement(parent, candidate=cand, seed=0.0).phase
    with pytest.raises(ValueError, match="and every strain is exactly zero"):
        _free(at_zero, [STRAINS])
    with pytest.raises(ValueError, match="and every strain is exactly zero"):
        _free(at_zero, [AMPS])
    assert _free(at_zero, [STRAINS], {"phases.0.parent_cell.strain.0": 1e-3}) == [
        "phases.0.parent_cell.strain.0"]
    seeded = D.displacive_statement(parent, candidate=cand).phase
    assert _free(seeded, [STRAINS]) == ["phases.0.parent_cell.strain.0"]

    strained = D.displacive_statement(natao3_parent(), natao3_child(0.0), NATAO3_T,
                                      seed=0.0).phase
    assert strained.parent_cell.strain[0].value != 0.0
    with pytest.raises(ValueError, match=r"the freed ones at k ≠ Γ"):
        _free(strained, [AMPS])
    assert _free(strained, [STRAINS]) == ["phases.0.parent_cell.strain.0"]

    gamma_parent, polar = _howard_stokes("gamma", "S9", 99)
    p4mm = D.displacive_statement(gamma_parent, candidate=polar, seed=0.0).phase
    with pytest.raises(ValueError, match="exactly zero"):
        _free(p4mm, [AMPS])
    assert len(_free(p4mm, [AMPS], {"phases.0.parent_cell.strain.0": 1e-3})) == 3


STRAIN0 = "phases.0.parent_cell.strain.0"


@functools.cache
def _lamno3_magnetic_child_at_zero():
    """LaMnO₃'s Pm child at k = (½, ½, 0), Mn moments on, stated at A = 0."""
    from rietx.crystallography.magnetic import supercell as sc

    parent = _lamno3()
    mn = next(a for a in parent.atoms if a.species.startswith("Mn"))
    (cand,) = [c for c in I.candidates(parent.space_group, (mn.x.value, mn.y.value, mn.z.value),
                                       (0.5, 0.5, 0)).candidates
               if c.irrep_label == "S1" and c.direction.label == "(rank 2)#3"]
    st = sc.magnetic_supercell(parent, cand, nuclear_group="magnetic",
                               magnetic_species=["Mn"], ion="Mn3+")
    phase = D.displacive_statement(parent, st.phase, _floats(st.transform), seed=0.0).phase
    assert phase.parent_cell.strain and phase.parent_cell.strain[0].value == 0.0
    assert all(m.amplitude.value == 0.0 for m in phase.distortion_modes.modes)
    return phase


def test_the_all_zero_refusal_fires_on_a_phase_carrying_moments():
    """The likeliest misuse: freeing the block at the parent of a magnetic phase.

    Mn moments break the parent's symmetry, so the refusal is a statement
    about the start and not about the gradient (#1533): the
    block at the parent is not freed, and the caller states the sign by
    seeding.  Freeing the amplitudes or the strain is refused as on a phase
    without moments, and the message names the remedy.
    """
    phase = _lamno3_magnetic_child_at_zero()
    table = ParameterTable(Structure(phases=[phase.model_copy(deep=True)]), neutron())
    assert any(e.path.endswith(".moment.dof0") and e.value != 0.0 for e in table.entries)
    for globs in ([AMPS], [STRAINS]):
        with pytest.raises(ValueError, match="and every strain is exactly zero") as err:
            _free(phase, globs)
        assert "has not been shown to choose the sign reliably" in str(err.value)
        assert "displacive_statement, which seeds it" in str(err.value)


def test_moments_give_the_strain_a_term_at_zero_and_leave_an_oxygen_mode_dead():
    """Characterisation: what the moments do to the block at the parent.

    With Mn moments on, the strain's odd term max|y(+s) − y(−s)|/max y is
    first order (about 2e-5 of the top at s = 1e-3, half that at 5e-4).  An
    oxygen mode stays exactly zero: unpolarised neutrons add nuclear and
    magnetic intensity with no cross term, and the magnetic intensity does not
    see the O atoms.  Neither number is a reason to free the block (the term
    has not been shown to choose the sign reliably); it pins why the refusal's message conditions
    its "exactly zero".
    """
    phase = _lamno3_magnetic_child_at_zero()

    def y(path, v):
        ref = rx.Refinement(Structure(phases=[phase.model_copy(deep=True)]), neutron(),
                            history=False)
        ref.set_values({path: v})
        return np.asarray(ref.predict(TT))

    top = y(STRAIN0, 0.0).max()

    def odd(path, s):
        return float(np.max(np.abs(y(path, s) - y(path, -s))) / top)

    big, small = odd(STRAIN0, 1e-3), odd(STRAIN0, 5e-4)
    assert big > 1e-6 and small == pytest.approx(big / 2.0, rel=0.05)
    oxygen = next(i for i, m in enumerate(phase.distortion_modes.modes)
                  if not m.parent_invariant and m.site == "O3")
    assert odd(f"phases.0.distortion_modes.modes.{oxygen}.amplitude", 1e-3) < 1e-12


def test_a_hand_seeded_strain_frees_on_a_phase_carrying_moments():
    """The remedy the refusal names works: a strain of ±1e-4 set by hand frees."""
    phase = _lamno3_magnetic_child_at_zero()
    for v in (1e-4, -1e-4):
        assert _free(phase, [STRAINS], {STRAIN0: v}) == [STRAIN0]


def test_the_all_zero_refusal_fires_on_a_phase_carrying_moments_under_x_rays():
    """Under X-rays the moments scatter nothing, and the block is refused alike."""
    phase = _lamno3_magnetic_child_at_zero()
    for globs in ([AMPS], [STRAINS]):
        with pytest.raises(ValueError, match="and every strain is exactly zero"):
            _free(phase, globs, instrument=rx.Instrument.bragg_brentano())


# --------------------------------------------------------------------------
# B3: row D over candidates
# --------------------------------------------------------------------------

#: C3a's row-D sweep rows (``test_distortion_row_d``), one atom on each of its
#: two sites; the fast three, then all fifteen under ``slow``
def _sweep_rows(settings=None):
    from tests.test_distortion_row_d import SITES, SWEEP_ROWS

    names = ("a", "b", "c", "alpha", "beta", "gamma")
    for setting, k, values in SWEEP_ROWS:
        if settings is not None and setting not in settings:
            continue
        cell = rx.Cell(**{n: P_(value=v) for n, v in zip(names, values, strict=True)})
        for site in SITES:
            x, y, z = (float(c) for c in site)
            parent = rx.Phase(name=setting, space_group=setting, cell=cell, atoms=[rx.Atom(
                label="A", species="Fe", x=P_(value=x), y=P_(value=y), z=P_(value=z))])
            yield parent, tuple(Fraction(c) for c in k)


def _sweep(rows) -> dict[str, int]:
    counts = {"candidates": 0, "refused": 0, "stated": 0, "modes": 0}
    for parent, k in rows:
        for cand in I.distortion_candidates(parent, k):
            counts["candidates"] += 1
            if cand.refusal is not None:
                counts["refused"] += 1
                continue
            # the statement checks row D per mode (every operation of the
            # child's group carries the mode onto itself) and raises if not
            phase = D.displacive_statement(parent, candidate=cand).phase
            ParameterTable(Structure(phases=[phase]), neutron())
            counts["stated"] += 1
            counts["modes"] += len(phase.distortion_modes.modes)
    return counts


def test_every_stated_candidate_passes_row_d_on_three_sweep_rows():
    """Three of C3a's sweep settings, both sites: every stated child's statement builds.

    Measured 2026-11-02: 47 candidates, 7 refused by the probe (the atoms
    cannot realise the direction's group), 40 statements, 486 modes.
    """
    counts = _sweep(_sweep_rows({"P c c n", "P 42/m c m", "P 6 m m"}))
    assert counts == {"candidates": 47, "refused": 7, "stated": 40, "modes": 486}


@pytest.mark.slow
def test_every_stated_candidate_passes_row_d_over_the_sweep():
    """All fifteen settings × two sites, and the cubic perovskite at Γ, X, M and R.

    Measured 2026-11-02 and 2026-11-17 (50-70 s on macOS arm64; whether another
    session ran beside it was not recorded): 270 candidates, 41 refused by the
    probe, 229 statements, 2421 modes; no statement failed its row-D check.
    """
    rows = list(_sweep_rows()) + [(perovskite(3.9), k) for k in (
        K_GAMMA, (Fraction(0), Fraction(0), Fraction(1, 2)), K_M, K_R)]
    assert _sweep(rows) == {"candidates": 270, "refused": 41, "stated": 229, "modes": 2421}
