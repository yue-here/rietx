"""Z-matrix bodies: refinable bond lengths, angles and dihedrals (WP-1814).

A ``RigidBody`` with a ``zmatrix`` builds its template as Z(ζ) − c₀, and each
line's ``r``, ``angle`` and ``dihedral`` refines as an absolute entry
``phases.i.rigid_bodies.b.zmatrix.k.{r,angle,dihedral}``.  The tests are the
design review's (``wp1814d``, § Acceptance): T1 the identity σ(geometry) =
σ(internal) through the real table, T3 the composed block against central
differences, T5 the round trip, T6 every stage-start refusal with its negative
control, T6b the propagated esd against Monte Carlo, T6c a synthetic recovery
with the three breaks it must catch.  T4 is ``test_cross_backend``'s
``bodies_zmatrix`` row; T2 is C2a's, in ``test_fragments``.
"""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from rietx import Refinement
from rietx.crystallography.bodies import add_body, body_fractional, zmatrix_body_from_atoms
from rietx.crystallography.fragments import (
    ZMATRIX_ANGLE_EDGE,
    ZMATRIX_R_FLOOR,
    zmatrix_points,
)
from rietx.crystallography.riding import riding_length, riding_parents, set_riding_lengths
from rietx.crystallography.structure_factor import compile_phase_sites
from rietx.model.forward import compile_model
from rietx.model.geometry import geometry_from_sites
from rietx.params import bodies as pbodies
from rietx.params import vector as pvector
from rietx.params.derived import cartesian_frame
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.structure import (
    Atom,
    BodyTorsion,
    Cell,
    Phase,
    RigidBody,
    Structure,
    ZLine,
    zmatrix_template,
)
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_rigid_body import INS, OUT, _cell, _save_fit_png, synthesize

P = Parameter
B0 = "phases.0.rigid_bodies.0"

# #759's 8-atom fragment (C2a's ``test_fragments._BRANCHED``): references that
# are not a chain, a 180° dihedral on an open angle, and a methyl pair
BRANCHED = [("C",), ("C", 0, 1.51), ("O", 1, 1.43, 0, 109.5),
            ("C", 1, 1.50, 0, 112.7, 2, 122.5), ("O", 0, 1.27, 1, 117.4, 2, 10.0),
            ("O", 0, 1.27, 1, 117.4, 4, 180.0), ("H", 3, 0.96, 1, 109.5, 0, 180.0),
            ("H", 3, 0.96, 1, 109.5, 0, -60.0)]


def zlines(lines, vary: bool | None = None, dummies=()) -> list[ZLine]:
    """Z-matrix tuples → ``ZLine``s labelled species + line index."""
    out = []
    for i, ln in enumerate(lines):
        refs = dict(zip("bcd", (int(k) for k in ln[1::2]), strict=False))
        vals = {n: P(value=float(v), vary=vary)
                for n, v in zip(("r", "angle", "dihedral"), ln[2::2], strict=False)}
        out.append(ZLine(atom=None if i in dummies else f"{ln[0]}{i}", **refs, **vals))
    return out


def zbody_structure(lines=BRANCHED, *, vary=None, torsions=(), dummies=(),
                    origin=(0.31, 0.42, 0.27), q=(0.9, 0.1, 0.2, 0.3),
                    sg="P-1") -> Structure:
    zm = zlines(lines, vary, dummies)
    keep = [i for i in range(len(lines)) if i not in dummies]
    seed = Atom(label="seed", species="C", x=P(value=0.0), y=P(value=0.0), z=P(value=0.0))
    phase = Phase(name="zb", space_group=sg, cell=_cell(), atoms=[seed],
                  scale=P(value=1e-2, min=0.0))
    phase = add_body(phase, "zb", [zm[i].atom for i in keep], [lines[i][0] for i in keep],
                     None, origin, orientation=q, biso=2.0, zmatrix=zm,
                     torsions=list(torsions))
    return Structure(phases=[Phase.model_validate(
        {**phase.model_dump(), "atoms": phase.model_dump()["atoms"][1:]})])


def _table(structure, globs) -> ParameterTable:
    table = ParameterTable(structure, INS)
    table.set_vary(["*"], False)
    for g in globs:
        assert table.set_vary([g], True), g
    return table


# ------------------------------------------------------------ schema, builders
def test_the_template_is_the_zmatrix_record_and_a_stale_one_is_refused():
    body = zbody_structure().phases[0].rigid_bodies[0]
    assert np.allclose(body.template, zmatrix_template(body.zmatrix, body.zmatrix_origin),
                       atol=1e-15)
    doc = body.model_dump()
    doc["zmatrix"][3]["r"]["value"] = 1.55
    with pytest.raises(ValueError, match="RIGID_BODY_TEMPLATE_DRIFT: rigid body 'zb'"):
        RigidBody.model_validate(doc)
    doc = body.model_dump()
    doc["zmatrix"][2]["d"] = 0
    with pytest.raises(ValueError, match="line 2 takes b, c and r, angle, and nothing else"):
        RigidBody.model_validate(doc)
    doc = body.model_dump()
    doc["zmatrix"][1]["atom"] = "elsewhere"
    with pytest.raises(ValueError, match="must be the body's atoms"):
        RigidBody.model_validate(doc)


def test_the_tree_builder_reproduces_the_atoms_and_roots_at_its_origin():
    """M32: placed atoms → a Z body whose map puts them back; with ``origin``
    the Z-matrix is rooted at that atom, which no internal moves (M3)."""
    s = zbody_structure()
    phase = s.phases[0]
    labels = [a.label for a in phase.atoms]
    tree = [("C0", "C1"), ("C1", "O2"), ("C1", "C3"), ("C0", "O4"), ("C0", "O5"),
            ("C3", "H6"), ("C3", "H7")]
    for origin in (None, "C1"):
        body = zmatrix_body_from_atoms(phase, labels, "tree", tree=tree, origin=origin)
        assert body.atoms[0] == (origin or "C0")
        new = Phase.model_validate({**phase.model_dump(),
                                    "rigid_bodies": [body.model_dump()]})
        table = ParameterTable(Structure(phases=[new]), INS)   # drift-checked
        values = table.decode(table.x0())
        by_label = {a.label: a for a in new.atoms}
        frac = np.array([[values[f"phases.0.atoms.{lab}.{c}"] for c in "xyz"]
                         for lab in body.atoms])
        want = np.array([[a.x.value, a.y.value, a.z.value]
                         for a in (by_label[lab] for lab in body.atoms)])
        assert np.abs(frac - want).max() < 1e-12
        if origin is not None:
            # the origin atom sits at line 0, so no internal reaches it
            block = table._bodies[0][2]
            assert all(0 not in r for r in block.zmatrix.reach())
    with pytest.raises(ValueError, match="spanning tree"):
        zmatrix_body_from_atoms(phase, labels, "tree", tree=tree[:-1])


def test_the_tree_builder_refuses_a_triple_that_misplaces_an_atom():
    """C3 sits 0.9e-6 of a radian off the line C0-C1 and is written on it, which
    moves it 2.5e-6 Å.  C4's first non-collinear reference is then C3, C1, C2,
    2.3e-6 of a radian off a line, so the body turned C4 about that line and
    moved it against C5, the other atom off it, by 0.14 Å."""
    x = np.array([[0, 0, -1.4], [0, 0, 0], [0, 3e-6, 1.4], [2.5e-6, 0, -2.8],
                  [1.1, 0.4, -3.3], [1.0, -0.8, 0.5]]) / 10.0 + 0.5
    atoms = [Atom(label=f"C{i}", species="C", x=P(value=float(r[0])),
                  y=P(value=float(r[1])), z=P(value=float(r[2])))
             for i, r in enumerate(x)]
    cubic = Cell(a=P(value=10.0), b=P(value=10.0), c=P(value=10.0),
                 alpha=P(value=90.0), beta=P(value=90.0), gamma=P(value=90.0))
    phase = Phase(name="near", space_group="P1", cell=cubic, atoms=atoms,
                  scale=P(value=1e-2, min=0.0))
    labels = [a.label for a in atoms]
    tree = [("C0", "C1"), ("C1", "C2"), ("C1", "C5"), ("C1", "C3"), ("C3", "C4")]
    with pytest.raises(ValueError, match=r"zmatrix_body_from_atoms 'n': the lines up to 5 "
                                         r"\(C4\) put an atom .* list the bond to an atom off"):
        zmatrix_body_from_atoms(phase, labels, "n", tree=tree)
    # with C5 ahead of C2 in the tree, C4 takes C5, which is off the line
    body = zmatrix_body_from_atoms(phase, labels, "n",
                                   tree=[tree[0], tree[2], tree[1], *tree[3:]])
    got = np.array(body.template)
    want = 10.0 * x[[labels.index(lab) for lab in body.atoms]]
    assert np.abs(np.linalg.norm(got[:, None] - got[None], axis=-1)
                  - np.linalg.norm(want[:, None] - want[None], axis=-1)).max() < 1e-5


def test_the_tree_builder_reads_a_linear_group_without_nan():
    """An exactly linear group (acetylene on an axis): the reference half-plane
    is undefined, so the dihedral reads 0 as ``zmatrix_points`` takes it,
    instead of the 0/0 that refused the body as "dihedral is not finite"."""
    x = [-1.66, -0.60, 0.60, 1.66]
    atoms = [Atom(label=f"{el}{i}", species=el, x=P(value=0.05 + v / 10.0),
                  y=P(value=0.2), z=P(value=0.3))
             for i, (el, v) in enumerate(zip("HCCH", x, strict=True))]
    phase = Phase(name="ac", space_group="P1", cell=_cell(), atoms=atoms,
                  scale=P(value=1e-2, min=0.0))
    with np.errstate(all="raise"):
        body = zmatrix_body_from_atoms(
            phase, [a.label for a in atoms], "ac",
            tree=[("H0", "C1"), ("C1", "C2"), ("C2", "H3")])
    assert all(math.isfinite(p.value) for z in body.zmatrix for _, p in z.internals())
    assert body.zmatrix[3].dihedral.value == 0.0
    assert abs(body.zmatrix[3].angle.value - 180.0) < 1e-6


@pytest.mark.parametrize("direction", [(1.0, 1.0, 1.0), (0.3, -0.7, 0.4)])
@pytest.mark.parametrize("run", [(-1.66, -0.60, 0.60, 1.66),            # H–C≡C–H
                                 (-2.72, -1.66, -0.60, 0.60, 1.76)])   # H–C≡C–C≡N
def test_the_tree_builder_reads_a_linear_group_in_any_direction(direction, run):
    """Yue's item 5, past a Cartesian axis (#1665): a collinear run of four or
    more atoms along a general direction reads its angles as exactly 180°, so
    each later line over the collinear triple is placed on the line rather
    than refused; the body then reproduces the atoms."""
    from rietx.params.derived import cartesian_frame

    m = np.asarray(cartesian_frame(_cell().lengths_angles()))
    u = np.asarray(direction) / np.linalg.norm(direction)
    labels = [f"{el}{i}" for i, el in enumerate("HCCH" if len(run) == 4 else "HCCCN")]
    atoms = [Atom(label=lab, species=lab[0],
                  **{c: P(value=float(v)) for c, v in
                     zip("xyz", np.linalg.solve(m, t * u + np.array([1.0, 2.0, 1.5])),
                         strict=True)})
             for lab, t in zip(labels, run, strict=True)]
    phase = Phase(name="ln", space_group="P1", cell=_cell(), atoms=atoms,
                  scale=P(value=1e-2, min=0.0))
    body = zmatrix_body_from_atoms(phase, labels, "ln",
                                   tree=list(zip(labels, labels[1:], strict=False)))
    assert [z.angle.value for z in body.zmatrix[2:]] == [180.0] * (len(run) - 2)
    new = Phase.model_validate({**phase.model_dump(), "rigid_bodies": [body.model_dump()]})
    ParameterTable(Structure(phases=[new]), INS)   # drift-checked to 1e-6 Å


def test_a_riding_h_rides_on_its_lines_b():
    """M13: on a Z body the parent is the H line's b, and the length is its r."""
    body = zbody_structure().phases[0].rigid_bodies[0]
    rode = set_riding_lengths(body, {"H6": "CH3", "H7": "CH3"}, "neutron")
    assert riding_parents(rode) == {"H6": "C3", "H7": "C3"}
    assert rode.zmatrix[6].r.value == rode.zmatrix[7].r.value == 1.059
    assert rode.zmatrix[6].angle.value == body.zmatrix[6].angle.value
    doc = rode.model_dump()
    doc["zmatrix"][3]["atom"] = None           # the parent line made a dummy
    doc["atoms"].remove("C3")
    doc["template"] = zmatrix_template([ZLine.model_validate(z) for z in doc["zmatrix"]],
                                       rode.zmatrix_origin)
    with pytest.raises(ValueError, match="riding H 'H6' is placed from line 3 \\(a dummy\\)"):
        RigidBody.model_validate(doc)


# the rigid-body audit's probe 3 (2026-12-03): C3 is placed from O1's H as c
REF_H = [("C",), ("O", 0, 1.43), ("H", 1, 0.90, 0, 109.0),
         ("C", 0, 1.52, 2, 100.0, 1, 60.0)]


def _zpos(body) -> dict[str, np.ndarray]:
    return dict(zip(body.atoms, np.asarray(zmatrix_template(body.zmatrix, (0.0, 0.0, 0.0))),
                    strict=True))


@pytest.mark.parametrize("lines, refs", [
    (REF_H, "'H2' is the c of line 3 (C3)"),
    # as b, the line's length is measured from the H
    ([*REF_H[:3], ("C", 2, 1.52, 1, 100.0, 0, 60.0)], "'H2' is the b of line 3 (C3)"),
    # as d with its parent O1 neither the line's b nor its c, and a dummy so placed
    ([*REF_H[:3], ("C", 0, 1.52, 1, 100.0, 2, 60.0), ("X", 3, 1.0, 0, 90.0, 2, 30.0),
      ("C", 4, 1.2, 3, 110.0, 0, 120.0)],
     "'H2' is the d of line 4 (a dummy)"),
])
def test_a_riding_length_on_an_h_another_line_is_placed_from_is_refused(lines, refs):
    """R6 (rigid-body audit, probe 3): a riding length on an H that another
    line is placed from would move that line's atom (C3 by 0.0188 Å on
    probe 3, neutron OH), so it is refused before any line is rewritten,
    naming the H and the line, with the way out."""
    body = zbody_structure(lines, dummies=(4,) if len(lines) == 6 else ()
                           ).phases[0].rigid_bodies[0]
    with pytest.raises(ValueError) as err:
        set_riding_lengths(body, {"H2": "OH"}, "neutron")
    assert refs in str(err.value)
    assert "a riding length on it would move that point too" in str(err.value)
    assert "Place each such line from heavy atoms (its b, c and d)" in str(err.value)


#: a flat ring's four carbons and an H: C4 is placed from H3 as its d, and H3's
#: parent C0 is neither C4's b nor its c
FLAT = [("C",), ("C", 0, 1.39), ("C", 1, 1.39, 0, 120.0), ("H", 0, 0.93, 1, 120.0, 2, 180.0),
        ("C", 2, 1.39, 1, 120.0, 3, 180.0)]
#: a nitrile whose N, on the line C1–C4, is placed from H3 the same way
NITRILE = [("C",), ("C", 0, 1.50), ("O", 0, 1.36, 1, 120.0), ("H", 0, 0.93, 1, 100.0, 2, 120.0),
           ("C", 1, 1.45, 2, 130.0, 0, 180.0), ("N", 4, 1.15, 1, 180.0, 3, 0.0)]


@pytest.mark.parametrize("lines", [FLAT, NITRILE], ids=["flat", "nitrile"])
def test_a_riding_length_that_moves_nothing_in_a_plane_or_on_a_line_is_set(lines):
    """R6 refuses what a length moves, not what its references could move: the
    H stays in the plane its line's dihedral is read from, or the line's angle
    is 180° and no dihedral counts, so the H moves alone."""
    body = zbody_structure(lines).phases[0].rigid_bodies[0]
    rode = set_riding_lengths(body, {"H3": "aromatic_CH"}, "neutron")
    before, after = _zpos(body), _zpos(rode)
    assert np.linalg.norm(after["H3"] - before["H3"]) == pytest.approx(0.153, abs=1e-9)
    for lab in set(before) - {"H3"}:
        assert np.abs(after[lab] - before[lab]).max() < 1e-12, lab
    assert rode.riding == ["H3"]
    # the same references out of the plane: C4 would move, and it is named
    if lines is FLAT:
        bent = [*FLAT[:3], ("H", 0, 0.93, 1, 120.0, 2, 150.0), FLAT[4]]
        with pytest.raises(ValueError, match=r"'H3' is the d of line 4 \(C4\), so"):
            set_riding_lengths(zbody_structure(bent).phases[0].rigid_bodies[0],
                               {"H3": "aromatic_CH"}, "neutron")


def test_a_refused_riding_length_names_the_h_that_moves_a_line_and_no_other():
    """Two H at once: H3 moves alone, H5 moves the line placed from it, so H5
    is named and H3, whose reference in the plane holds, is not."""
    lines = [*FLAT, ("H", 2, 0.93, 1, 118.0, 0, 5.0), ("O", 5, 1.80, 2, 170.0, 1, 0.0)]
    body = zbody_structure(lines).phases[0].rigid_bodies[0]
    with pytest.raises(ValueError) as err:
        set_riding_lengths(body, {"H3": "aromatic_CH", "H5": "aromatic_CH"}, "neutron")
    assert "'H5' is the b of line 6 (O6)" in str(err.value) and "H3" not in str(err.value)


def test_a_riding_length_that_lands_on_a_line_it_places_names_the_h():
    """H3 at 1.083 Å from C0 lies on the line C1–C2, so C4's three references
    are collinear and place no point: the refusal says which H did it."""
    x, z = 1.083 * math.sin(math.radians(60)), 1.083 * math.cos(math.radians(60)) - 1.39
    lines = [("C",), ("C", 0, 1.39), ("C", 1, 2.6, 0, math.degrees(math.atan2(x, -z))),
             ("H", 0, 0.93, 1, 60.0, 2, 0.0), ("C", 2, 1.39, 1, 120.0, 3, 180.0)]
    body = zbody_structure(lines).phases[0].rigid_bodies[0]
    with pytest.raises(ValueError, match=r"'H3' cannot ride at 1\.083 Å: .*collinear"):
        set_riding_lengths(body, {"H3": "aromatic_CH"}, "neutron")


def test_an_h_that_starts_the_zmatrix_is_refused_for_having_no_parent():
    """The first line has no length to set, whatever else is placed from it."""
    body = zbody_structure([("H",), ("O", 0, 0.90), ("C", 1, 1.43, 0, 109.0)]
                           ).phases[0].rigid_bodies[0]
    with pytest.raises(ValueError, match="first atom and has no parent to ride on"):
        set_riding_lengths(body, {"H0": "OH"}, "neutron")


def test_a_riding_h_already_at_its_length_moves_nothing_and_is_accepted():
    """R6 refuses a length that would move another line's point; this one is set."""
    lines = [REF_H[0], REF_H[1], ("H", 1, riding_length("OH", "neutron"), 0, 109.0),
             REF_H[3]]
    body = zbody_structure(lines).phases[0].rigid_bodies[0]
    rode = set_riding_lengths(body, {"H2": "OH"}, "neutron")
    assert rode.riding == ["H2"]
    assert _zpos(rode)["C3"] == pytest.approx(_zpos(body)["C3"], abs=0.0)


def test_an_h_placed_from_without_its_length_mattering_still_rides():
    """R6's negative control.  As c with the line's b its own parent, or as d
    with its parent the line's b or c, an H's length moves no other atom (the
    builder makes both: 48 such references over 6 of 10 molecules of the held
    structures, none of the moving kind), so its riding length is set and
    every other atom stays where it was."""
    lines = [("C",), ("H", 0, 1.00), ("C", 0, 1.50, 1, 109.5),
             ("C", 2, 1.50, 0, 112.0, 1, 60.0), ("O", 0, 1.43, 2, 109.5, 1, 120.0),
             ("H", 4, 0.90, 0, 109.0, 2, 180.0)]
    body = zbody_structure(lines).phases[0].rigid_bodies[0]
    rode = set_riding_lengths(body, {"H1": "CH", "H5": "OH"}, "neutron")
    before, after = _zpos(body), _zpos(rode)
    for lab in ("C0", "C2", "C3", "O4"):
        assert np.abs(after[lab] - before[lab]).max() < 1e-12, lab
    assert np.linalg.norm(after["H1"] - after["C0"]) == pytest.approx(
        rode.zmatrix[1].r.value, abs=1e-12)
    assert rode.riding == ["H1", "H5"]


def test_a_torsion_that_parts_a_riding_h_from_its_lines_b_is_refused():
    """WP-2330's pair on a Z body: H6 and H7 ride on C3, their lines' b.  A
    torsion about C0–C1 turning C3 and not its H is refused, naming both; with
    the H in ``moves``, a 120° turn keeps each C3–H at the H line's ``r``."""
    rode = set_riding_lengths(zbody_structure().phases[0].rigid_bodies[0],
                              {"H6": "CH3", "H7": "CH3"}, "xray")
    assert riding_parents(rode) == {"H6": "C3", "H7": "C3"}
    doc = rode.model_dump()
    with pytest.raises(ValueError) as err:
        RigidBody.model_validate({**doc, "torsions": [
            {"name": "c0c1", "axis": ("C0", "C1"), "moves": ["C3"]}]})
    assert "torsion 'c0c1': moves 'C3' but not 'H6'" in str(err.value)
    assert "Add 'H6', 'H7' to the torsion's moves, or take 'C3' out of them" in str(err.value)

    def cart(body):
        cell = _cell().lengths_angles()
        frac = body_fractional(body, cell)
        m = np.asarray(cartesian_frame(cell))
        return {lab: m @ frac[i] for i, lab in enumerate(body.atoms)}

    moves = ["C3", "H6", "H7"]
    before = cart(RigidBody.model_validate({**doc, "torsions": [
        {"name": "c0c1", "axis": ("C0", "C1"), "moves": moves}]}))
    after = cart(RigidBody.model_validate({**doc, "torsions": [
        {"name": "c0c1", "axis": ("C0", "C1"), "moves": moves, "angle": 120.0}]}))
    for h, k in (("H6", 6), ("H7", 7)):
        assert np.linalg.norm(after[h] - after["C3"]) == pytest.approx(
            rode.zmatrix[k].r.value, abs=1e-12)
        assert np.linalg.norm(after[h] - before[h]) > 0.5


def test_the_internals_are_absolute_boxed_entries():
    """M7, M8: one entry per internal at its own path, r above 0 and the angle
    inside (0, 180) whatever the parameter declared, each stopping a floor and
    an edge short of what ``zmatrix_points`` refuses; the dihedral keeps its
    own box."""
    zm = zlines(BRANCHED)
    zm[3] = zm[3].model_copy(update={"angle": P(value=112.7, min=-5.0, max=200.0),
                                     "dihedral": P(value=122.5, min=100.0, max=140.0)})
    s = zbody_structure()
    body = s.phases[0].rigid_bodies[0].model_copy(update={"zmatrix": zm})
    s.phases[0].rigid_bodies[0] = body
    table = ParameterTable(s, INS)
    paths = [e.path for e in table.entries if ".zmatrix." in e.path]
    assert len(paths) == 18 and paths[:3] == [f"{B0}.zmatrix.1.r", f"{B0}.zmatrix.2.r",
                                              f"{B0}.zmatrix.2.angle"]
    e = {x.path: x for x in table.entries}
    assert (e[f"{B0}.zmatrix.1.r"].lo, e[f"{B0}.zmatrix.1.r"].hi) == (ZMATRIX_R_FLOOR, math.inf)
    assert (e[f"{B0}.zmatrix.3.angle"].lo, e[f"{B0}.zmatrix.3.angle"].hi) == (
        ZMATRIX_ANGLE_EDGE, 180.0 - ZMATRIX_ANGLE_EDGE)
    assert (e[f"{B0}.zmatrix.3.dihedral"].lo, e[f"{B0}.zmatrix.3.dihedral"].hi) == (100.0, 140.0)
    assert (e[f"{B0}.zmatrix.4.dihedral"].lo, e[f"{B0}.zmatrix.4.dihedral"].hi) == (-math.inf,
                                                                                   math.inf)
    assert set(paths) <= set(table.body_dofs())


def _place_at(lines, k, name, value, *, tangents=False):
    """``zmatrix_points`` with line ``k``'s ``name`` set to ``value`` (numpy)."""
    zm = zlines(lines)
    vals = [tuple(p.value for _, p in z.internals()) for z in zm]
    col = ("r", "angle", "dihedral").index(name)
    vals[k] = tuple(value if j == col else v for j, v in enumerate(vals[k]))
    return zmatrix_points([z.refs() for z in zm], vals, tangents=tangents)


CHAIN = [("C",), ("C", 0, 1.5), ("C", 1, 1.5, 0, 110.0), ("C", 2, 1.5, 1, 110.0, 0, 60.0),
         ("C", 3, 1.5, 2, 110.0, 1, 60.0), ("C", 4, 1.5, 3, 110.0, 2, 60.0)]


def test_an_internal_on_the_edge_of_its_box_still_places_every_line():
    """The box stops short of what ``zmatrix_points`` refuses, because the
    default LM driver lands a value exactly on its bound (WP-1938): a length at
    0 raises "not positive", and an angle at 180° makes a later line's
    reference triple collinear.  Every internal on either edge of its box
    places every line, tangents included; the old edge (the control) raises."""
    s = zbody_structure(CHAIN)
    table = ParameterTable(s, INS)
    entries = {e.path: e for e in table.entries if ".zmatrix." in e.path}
    n_edges = 0
    for k in range(1, len(CHAIN)):
        for name in ("r", "angle", "dihedral")[:min(k, 3)]:
            if name == "dihedral":
                continue                    # the dihedral places at any value
            e = entries[f"{B0}.zmatrix.{k}.{name}"]
            for edge in (e.lo, e.hi):
                if not math.isfinite(edge):
                    continue
                pts, tan = _place_at(CHAIN, k, name, edge, tangents=True)
                assert np.isfinite(pts).all() and np.isfinite(tan).all(), (k, name, edge)
                n_edges += 1
    assert n_edges == 5 + 4 * 2             # five lengths, four angles at both edges
    # positive arm: the values the box used to allow are refused mid-solve
    with pytest.raises(ValueError, match="not positive"):
        _place_at(CHAIN, 1, "r", 0.0)
    with pytest.raises(ValueError, match="collinear"):
        _place_at(CHAIN, 2, "angle", 180.0)


def test_a_pattern_computes_with_an_angle_and_a_length_on_their_bounds():
    """The solve's own path (``table.decode`` into the compiled model) with
    line 2's angle on the box's far edge, where line 3 takes its triple: the
    pattern is finite.  Before the box stopped short, 180° raised here."""
    s = zbody_structure(CHAIN)
    pattern = synthesize(s)
    model = compile_model(s, INS, pattern, mode="rietveld")
    for name, k, edge in (("angle", 2, "hi"), ("angle", 3, "lo"), ("r", 1, "lo")):
        path = f"{B0}.zmatrix.{k}.{name}"
        table = _table(s, [path])
        e = table.entries[[x.path for x in table.entries].index(path)]
        theta = np.array([e.hi if edge == "hi" else e.lo], dtype=float)
        assert theta.shape == np.asarray(table.x0()).shape, path
        assert np.isfinite(model.evaluate(table.decode(theta))).all(), path


# ------------------------------------------------------------------- T1, T3
def _proxy_covariance(n, seed=7):
    a = np.random.default_rng(seed).normal(size=(n, n))
    cov = a @ a.T / n + 0.1 * np.eye(n)
    sd = np.sqrt(np.diag(cov))
    return sd * 1e-2, cov / np.outer(sd, sd)


def test_an_internal_and_its_own_geometry_carry_one_esd():
    """T1: for every line, the bond, angle and torsion it sets equal its
    internal in value (1e-12) and in esd (1e-9 relative) through the real
    table's covariance, with the pose free beside the internals."""
    s = zbody_structure(vary=True)
    table = _table(s, [f"{B0}.origin.dof.*", f"{B0}.rotation.*", f"{B0}.zmatrix.*",
                       "phases.0.scale"])
    theta = table.x0()
    s_int, corr = _proxy_covariance(len(theta))
    esd = table.stderr_physical(theta, s_int, corr)
    geo = geometry_from_sites([compile_phase_sites(s.phases[0])], table, theta, s,
                              stderr_internal=s_int, correlation=corr)
    body = s.phases[0].rigid_bodies[0]
    lab = [z.atom for z in body.zmatrix]
    seen: dict[str, set] = {"r": set(), "angle": set(), "dihedral": set()}
    for k, z in enumerate(body.zmatrix):
        for name, p in z.internals():
            want_v, want_s = p.value, esd[f"{B0}.zmatrix.{k}.{name}"]
            ends = (lab[k], *(lab[i] for i in z.refs()[:("r", "angle", "dihedral")
                                                       .index(name) + 1]))
            if name == "r":
                rows = [(g.distance, g.stderr) for g in geo.distances
                        if {g.atom_1, g.atom_2} == set(ends) and g.symmetry_2 == "."]
            elif name == "angle":
                rows = [(g.angle, g.stderr) for g in geo.angles
                        if g.atom_2 == ends[1] and {g.atom_1, g.atom_3} == {ends[0], ends[2]}
                        and g.symmetry_1 == g.symmetry_3 == "."]
            else:
                rows = [(g.angle, g.stderr) for g in geo.torsions
                        if (g.atom_1, g.atom_2, g.atom_3, g.atom_4) in (ends, ends[::-1])
                        and {g.symmetry_1, g.symmetry_2, g.symmetry_3, g.symmetry_4} == {"."}]
            for value, sigma in rows:
                assert abs(pbodies.wrap_degrees(value - want_v)) < 1e-12 or \
                    abs(value - want_v) < 1e-12, (k, name, value, want_v)
                assert sigma == pytest.approx(want_s, rel=1e-9), (k, name)
                seen[name].add(k)
    # every line's bond and angle is a bonded row; dihedrals where the chain is:
    # lines 3 and 5 take as d an atom placed from their b, not their c, so no
    # bonded chain runs A–b–c–d
    assert seen == {"r": set(range(1, 8)), "angle": set(range(2, 8)),
                    "dihedral": {4, 6, 7}}, seen


def test_the_composed_block_matches_central_differences_and_its_reach():
    """T3: anchor turned, twist and ζ off zero, two chained torsions (the
    second's axis on an atom the first moves and internals move), triclinic:
    every column against central differences, and the reach pattern covers
    every nonzero at 20 states."""
    tors = [BodyTorsion(name="t0", axis=("C1", "C3"), moves=["H6", "H7"], angle=12.0),
            BodyTorsion(name="t1", axis=("C3", "H6"), moves=["H7"], angle=-7.0)]
    s = zbody_structure(vary=True, torsions=tors)
    table = ParameterTable(s, INS)
    block = table._bodies[0][2]
    x0 = np.array([table.entries[table._paths[q]].value for q in block.inputs])
    rng = np.random.default_rng(11)
    pattern = block.reach_pattern()
    n_tail = len(x0) - 9
    for state in range(20):
        x = x0.copy()
        x[9:12] = rng.normal(scale=0.1, size=3)
        tail = rng.normal(scale=1.0, size=n_tail - 3)
        tail[:2] *= 6.0                                   # twists, degrees
        x[12:] += tail * np.where(np.char.endswith(np.array(block.inputs[12:]), ".r"),
                                  0.03, 1.0)
        jac = block.jacobian(x)
        assert not (np.abs(jac) > 0.0)[~pattern].any(), state
        if state < 3:
            h, fd = 1e-5, np.zeros_like(jac)
            for c in range(len(x)):
                xp, xm = x.copy(), x.copy()
                xp[c] += h
                xm[c] -= h
                fd[:, c] = (block.evaluate(xp) - block.evaluate(xm)) / (2 * h)
            assert np.abs(jac - fd).max() < 1e-9, (state, np.abs(jac - fd).max())


# ------------------------------------------------------------------------ T5
def test_the_round_trip_keeps_the_body_and_wraps_only_an_unboxed_dihedral():
    """T5: a commit past ±180° wraps an unboxed dihedral and leaves a boxed
    one as written; the write-back stores the internals, their esds and
    template = Z − c₀; JSON and a rebuild put every atom back to 1e-12 Å."""
    zm = zlines(BRANCHED, vary=True)
    zm[5] = zm[5].model_copy(update={"dihedral": P(value=180.0, vary=True,
                                                   min=-200.0, max=200.0)})
    s = zbody_structure()
    s.phases[0].rigid_bodies[0] = s.phases[0].rigid_bodies[0].model_copy(
        update={"zmatrix": zm})
    table = _table(s, [f"{B0}.zmatrix.*"])
    theta = table.x0()
    free = table.free_paths
    theta[free.index(f"{B0}.zmatrix.4.dihedral")] = 190.0      # unboxed
    theta[free.index(f"{B0}.zmatrix.5.dihedral")] = 190.0      # boxed to ±200
    theta[free.index(f"{B0}.zmatrix.3.r")] = 1.56
    placed = table.decode(theta)
    chart = table.commit(theta)
    assert chart is not None and np.all(chart == 1.0)           # a translation
    values = table.decode(table.x0())
    assert values[f"{B0}.zmatrix.4.dihedral"] == pytest.approx(-170.0, abs=1e-12)
    assert values[f"{B0}.zmatrix.5.dihedral"] == 190.0
    esd = {q: 1e-3 for q in table.free_paths}
    out = s.model_copy(deep=True)
    table.apply_to_models(out, INS.model_copy(deep=True), esd)
    body = out.phases[0].rigid_bodies[0]
    assert body.zmatrix[3].r.value == 1.56 and body.zmatrix[3].r.stderr == 1e-3
    assert np.allclose(body.template, zmatrix_template(body.zmatrix, body.zmatrix_origin),
                       atol=0.0)
    back = Structure.model_validate(json.loads(out.model_dump_json()))
    rebuilt = ParameterTable(back, INS).decode(ParameterTable(back, INS).x0())
    atoms = [q for q in placed if q.startswith("phases.0.atoms.") and q[-1] in "xyz"]
    from rietx.params.derived import cartesian_frame
    m = np.asarray(cartesian_frame(back.phases[0].cell.lengths_angles()))
    gap = (np.array([rebuilt[q] for q in atoms]) - np.array([placed[q] for q in atoms]))
    assert np.abs(gap.reshape(-1, 3) @ m.T).max() < 1e-12


# ------------------------------------------------------------------------ T6
def _refusal(structure, globs):
    table = _table(structure, globs)
    table.refuse_free_internals()


def test_a_free_dihedral_beside_a_free_torsion_on_its_bond_is_refused():
    """M12: refused whatever the reaches, equal included (the adjudicator's
    case: |cos| 0.9939 for the same moved set); one of the two held is fine."""
    same = BodyTorsion(name="t", axis=("C1", "C3"), moves=["H6", "H7"])
    s = zbody_structure(torsions=[same])
    tw = f"{B0}.torsions.0.twist"
    with pytest.raises(ValueError, match=r"^RIGID_BODY_TORSION_REACH: rigid body 'zb': "
                       r"Z-matrix line 6 \(H6\)'s dihedral .* They reach different atoms"):
        _refusal(s, [f"{B0}.zmatrix.6.dihedral", tw])
    # equal reach: line 7's dihedral moves H7 alone, as a torsion moving H7 does
    s = zbody_structure(torsions=[same.model_copy(update={"moves": ["H7"]})])
    with pytest.raises(ValueError, match="They reach the same atoms, but a dihedral"):
        _refusal(s, [f"{B0}.zmatrix.7.dihedral", tw])
    _refusal(s, [f"{B0}.zmatrix.7.dihedral"])                # torsion held
    _refusal(s, [tw, f"{B0}.zmatrix.7.r"])                   # dihedral held


def test_an_internal_of_a_riding_h_is_refused_and_its_parents_is_not():
    s = zbody_structure()
    s.phases[0].rigid_bodies[0] = set_riding_lengths(
        s.phases[0].rigid_bodies[0], {"H6": "CH3"}, "xray")
    with pytest.raises(ValueError, match=r"^RIGID_BODY_RIDING_INTERNAL: .* line 6 \(H6\)"
                       r"'s angle .* riding H 'H6'"):
        _refusal(s, [f"{B0}.zmatrix.6.angle"])
    _refusal(s, [f"{B0}.zmatrix.3.r", f"{B0}.zmatrix.7.angle"])


# a bent body with a collinear stretch: line 4 sits on the C3–C0 line (its
# reference triple C3, C0, C1 is collinear, so its angle is 180° for good)
BENT = [("C",), ("C", 0, 1.4), ("O", 1, 1.3, 0, 120.0), ("C", 0, 1.2, 1, 180.0, 2, 0.0),
        ("H", 3, 1.06, 0, 180.0, 1, 0.0), ("O", 1, 1.25, 0, 118.0, 2, 180.0)]


def test_an_inert_dihedral_and_a_pinned_angle_are_refused():
    """M16: a free dihedral on a line at exactly 180°; and a free angle over a
    collinear reference triple, which no other angle places.  Line 5's
    dihedral (angle 118°) is fine."""
    s = zbody_structure(BENT)
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_DIHEDRAL: .* line 4 \(H4\)"
                       r"'s dihedral .* exactly 180°"):
        _refusal(s, [f"{B0}.zmatrix.4.dihedral"])
    with pytest.raises(ValueError, match=r"^RIGID_BODY_COLLINEAR_ANGLE: .* line 4 \(H4\)'s "
                       r"angle .* are collinear"):
        _refusal(s, [f"{B0}.zmatrix.4.angle"])
    _refusal(s, [f"{B0}.zmatrix.5.dihedral", f"{B0}.zmatrix.4.r", f"{B0}.zmatrix.3.angle"])


def test_a_linear_body_refines_its_lengths_and_refuses_a_bend():
    """M15: CO₂ (inertia rank 2)."""
    s = zbody_structure([("O",), ("C", 0, 1.16), ("O", 1, 1.16, 0, 180.0)])
    with pytest.raises(ValueError, match=r"^RIGID_BODY_LINEAR_BEND: .* line 2 \(O2\)'s angle"):
        _refusal(s, [f"{B0}.zmatrix.2.angle"])
    _refusal(s, [f"{B0}.zmatrix.*.r"])


def test_an_internal_that_moves_only_dummies_is_refused():
    """M17: a last dummy line, which no later line refers to."""
    s = zbody_structure([*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0)], dummies=(8,))
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .* line 8 \(dummy\)'s r .* "
                       r"moves nothing"):
        _refusal(s, [f"{B0}.zmatrix.8.r"])
    _refusal(s, [f"{B0}.zmatrix.7.*"])


def test_a_direction_dummys_length_is_refused_though_its_reach_is_not_empty():
    """#1665 round 3: dummy line 8 sits off C0, and line 9 (H9) is placed from
    C0 with the dummy as its angle and dihedral reference only.  The dummy's
    ``r`` slides it along the ray from C0, so H9's direction never changes and
    the column is zero, though the reach pattern says it reaches H9.  The
    dummy's angle turns that ray, so it moves H9 and stays free."""
    s = zbody_structure([*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0),
                         ("H", 0, 1.0, 8, 109.5, 1, 60.0)], dummies=(8,))
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .* line 8 \(dummy\)'s r .* "
                       r"moves nothing: the atoms it reaches \(H9\) take the dummy"):
        _refusal(s, [f"{B0}.zmatrix.8.r"])
    _refusal(s, [f"{B0}.zmatrix.8.angle", f"{B0}.zmatrix.8.dihedral", f"{B0}.zmatrix.9.*"])
    # in a flat group an in-plane dummy used only as a d turns nothing by its
    # angle either, until the group leaves the plane
    for turn, inert in ((180.0, True), (160.0, False)):
        s = zbody_structure([("C",), ("C", 0, 1.4), ("C", 1, 1.4, 0, 120.0),
                             ("X", 0, 1.0, 1, 90.0, 2, turn), ("C", 2, 1.4, 1, 120.0, 3, 0.0)],
                            dummies=(3,))
        if inert:
            with pytest.raises(ValueError, match="does not turn at this geometry"):
                _refusal(s, [f"{B0}.zmatrix.3.angle"])
        else:
            _refusal(s, [f"{B0}.zmatrix.3.angle"])


def test_an_inert_length_tied_to_a_variable_is_refused():
    """#2235 round 1: a tied internal has no column of its own, and its
    variable's row in **C** is not something the model reads.  Both kinds of
    inert length are refused through the variable, and the fix names it:
    holding the tied row would leave the variable free."""
    for dummies, lines, why in (
            ((8,), [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0)], "every line it places"),
            ((8,), [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0),
                    ("H", 0, 1.0, 8, 109.5, 1, 60.0)], "only as a direction")):
        ref = _tied_to_a_variable(lines, dummies)
        with pytest.raises(ValueError, match=rf"^RIGID_BODY_INERT_INTERNAL: .*{why}.* "
                           r"hold it \(Refinement\.hold\('vars\.L'\)\)$"):
            _fit_the_variable(ref)


def test_a_variable_that_also_moves_something_is_not_inert():
    """The dead length is one row of the column.  An atom's length in the same
    body, or an expression tie reading the variable, gives the column a
    gradient, so neither is refused."""
    lines = [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0)]
    ref = _tied_to_a_variable(lines, (8,))
    ref.tie(f"{B0}.zmatrix.7.r", "vars.L")
    _save_fit_png(_fit_the_variable(ref), "zmatrix_inert_tied_to_live")
    for n, dummies_lines in enumerate(
            (lines, [*lines, ("H", 0, 1.0, 8, 109.5, 1, 60.0)])):
        ref = _tied_to_a_variable(dummies_lines, (8,))
        ref.tie("phases.0.atoms.C0.biso", expression="2 * L")
        _save_fit_png(_fit_the_variable(ref), f"zmatrix_inert_read_{n}")


def test_a_column_that_moves_nothing_is_refused_whatever_shares_its_internals():
    """Judged per column: two bodies' dead lengths on one variable, and a
    dead variable beside a live one on the same internal."""
    lines = [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0)]
    ref = Refinement(_two_bodies(lines, (8,)), INS, history=False)
    ref.add_variable("L", 1.0, vary=True)
    for b in (0, 1):
        ref.tie(f"phases.0.rigid_bodies.{b}.zmatrix.8.r", "vars.L")
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .* hold it "
                       r"\(Refinement\.hold\('vars\.L'\)\)$"):
        _fit_the_variable(ref)

    ref = Refinement(zbody_structure(lines, dummies=(8,)), INS, history=False)
    ref.add_variable("L", 0.5, vary=True)
    ref.add_variable("M", 0.5, vary=True)
    ref.tie(f"{B0}.zmatrix.8.r", {"vars.L": 1.0, "vars.M": 1.0})
    ref.tie(f"{B0}.zmatrix.7.r", "vars.M")
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .* vars\.L, which drives "
                       r"it, moves nothing.* hold it \(Refinement\.hold\('vars\.L'\)\)$"):
        ref.fit(synthesize(ref.structure), plan=RefinementPlan(stages=[
            Stage("LM", ["vars.L", "vars.M"], max_iter=2)]))


def test_a_joint_fit_judges_a_variable_over_every_pattern():
    """The variable also drives a background row only pattern 1 has, so
    pattern 0's table alone sees a dead column."""
    from rietx.joint import JointRefinement

    lines = [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0), ("H", 0, 1.0, 8, 109.5, 1, 60.0)]
    s = zbody_structure(lines, dummies=(8,))
    joint = JointRefinement(s, [INS, INS.model_copy(deep=True)])
    joint.add_variable("L", 1.0, vary=True)
    joint.tie(f"{B0}.zmatrix.8.r", "vars.L")
    data = [synthesize(s), synthesize(s, seed=4)]
    plan = RefinementPlan(stages=[Stage("L", ["vars.L"], max_iter=2)])
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .*JointRefinement\.hold"):
        joint.fit(data, plan=plan)
    joint.tie("pattern.1.instrument.background.c0", "vars.L", scale=50.0)
    result = joint.fit(data, plan=plan)
    for h in (0, 1):
        _save_fit_png(result.for_pattern(h), f"zmatrix_joint_variable_{h}")


def test_a_joint_fit_keeps_a_length_that_moves_an_atom_in_one_pattern():
    """``vars.L`` drives the dummy's shared length, inert by itself, and an
    atom's length that pattern 1 declares its own."""
    from rietx import Declaration
    from rietx.joint import JointRefinement

    s = zbody_structure([*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0),
                         ("H", 0, 1.0, 8, 109.5, 1, 60.0)], dummies=(8,))
    joint = JointRefinement(s, [INS, INS.model_copy(deep=True)],
                            declare=Declaration(per_pattern=[f"{B0}.zmatrix.7.r"]))
    joint.add_variable("L", 0.96, vary=True)
    joint.tie(f"{B0}.zmatrix.8.r", "vars.L")
    joint.tie(f"pattern.1.{B0}.zmatrix.7.r", "vars.L")
    result = joint.fit([synthesize(s), synthesize(s, seed=4)],
              plan=RefinementPlan(stages=[Stage("L", ["phases.*.scale", "vars.L"],
                                                max_iter=2)]))
    for h in (0, 1):
        _save_fit_png(result.for_pattern(h), f"zmatrix_joint_one_pattern_{h}")
    esd = {r.path: r.esd for r in joint.parameters()}["vars.L"]
    assert esd is not None and esd > 0.0


def test_a_joint_fit_refuses_one_patterns_dead_length():
    """Two per-pattern columns share a bare path; pattern 1's drives its
    background and pattern 0's moves nothing."""
    from rietx import Declaration
    from rietx.joint import JointRefinement

    s = zbody_structure([*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0),
                         ("H", 0, 1.0, 8, 109.5, 1, 60.0)], dummies=(8,))
    joint = JointRefinement(s, [INS, INS.model_copy(deep=True)],
                            declare=Declaration(per_pattern=[f"{B0}.zmatrix.8.r"]))
    joint.tie("pattern.1.instrument.background.c0", f"pattern.1.{B0}.zmatrix.8.r",
              scale=50.0)
    plan = RefinementPlan(stages=[Stage("r", ["phases.*.scale", f"{B0}.zmatrix.8.r"],
                                        max_iter=2)])
    data = [synthesize(s), synthesize(s, seed=4)]
    with pytest.raises(ValueError, match=r"^RIGID_BODY_INERT_INTERNAL: .*"
                       r"hold it \(JointRefinement\.hold\('pattern\.0\.phases"):
        joint.fit(data, plan=plan)
    joint.hold(f"pattern.0.{B0}.zmatrix.8.r")
    result = joint.fit(data, plan=plan)
    for h in (0, 1):
        _save_fit_png(result.for_pattern(h), f"zmatrix_joint_held_{h}")


def test_a_joint_fit_asks_a_pattern_with_no_body_what_a_variable_moves():
    """Pattern 1 declares its own atoms and has no rigid body; the variable
    drives its background."""
    from rietx import Declaration
    from rietx.joint import JointRefinement

    lines = [*BRANCHED, ("X", 0, 1.0, 1, 90.0, 2, 30.0), ("H", 0, 1.0, 8, 109.5, 1, 60.0)]
    s = zbody_structure(lines, dummies=(8,))
    bare = s.phases[0].model_dump()
    bare["rigid_bodies"] = []
    both = [s, Structure(phases=[Phase.model_validate(bare)])]
    joint = JointRefinement(both, [INS, INS.model_copy(deep=True)], declare=Declaration(
        per_pattern=["phases.0.rigid_bodies.*", "phases.0.atoms.*"]))
    joint.add_variable("L", 1.0, vary=True)
    joint.tie(f"pattern.0.{B0}.zmatrix.8.r", "vars.L")
    joint.tie("pattern.1.instrument.background.c0", "vars.L", scale=50.0)
    result = joint.fit([synthesize(both[0]), synthesize(both[1], seed=4)],
                       plan=RefinementPlan(stages=[Stage("L", ["phases.*.scale", "vars.L"],
                                                         max_iter=2)]))
    for h in (0, 1):
        _save_fit_png(result.for_pattern(h), f"zmatrix_joint_no_body_{h}")
    esd = {r.path: r.esd for r in joint.parameters()}["vars.L"]
    assert esd is not None and esd > 0.0


def _two_bodies(lines, dummies) -> Structure:
    phase = zbody_structure(lines, dummies=dummies).phases[0].model_dump()
    other = zbody_structure(lines, dummies=dummies,
                            origin=(0.8, 0.1, 0.75)).phases[0].model_dump()
    body = other["rigid_bodies"][0]
    for atom in other["atoms"]:
        atom["label"] += "b"
    body["name"] = "zb2"
    body["atoms"] = [a + "b" for a in body["atoms"]]
    for line in body["zmatrix"]:
        if line["atom"]:
            line["atom"] += "b"
    phase["atoms"] += other["atoms"]
    phase["rigid_bodies"].append(body)
    return Structure(phases=[Phase.model_validate(phase)])


def _tied_to_a_variable(lines, dummies):
    ref = Refinement(zbody_structure(lines, dummies=dummies), INS, history=False)
    ref.add_variable("L", 1.0, vary=True)
    ref.tie(f"{B0}.zmatrix.8.r", "vars.L")
    return ref


def _fit_the_variable(ref):
    return ref.fit(synthesize(ref.structure),
                   plan=RefinementPlan(stages=[Stage("L", ["vars.L"], max_iter=2)]))


def test_a_site_body_may_not_move_an_atom_on_its_site():
    """M14 (1807's torsion rule): PbSO₄'s SO₄ on the Pnma mirror, rooted at S2.
    O3 is on the mirror; O5 is general and its image is the space group's."""
    from tests.test_rigid_body_special import _pbso4, _with_body

    phase = _pbso4()
    body = zmatrix_body_from_atoms(phase, ["S2", "O3", "O4", "O5"], "SO4", origin="S2",
                                   tree=[("S2", "O3"), ("S2", "O4"), ("S2", "O5")])
    s = _with_body(phase, body)
    line = {z.atom: k for k, z in enumerate(body.zmatrix)}
    with pytest.raises(ValueError, match=r"^RIGID_BODY_NOT_INVARIANT: .* moves 'O3'"):
        _refusal(s, [f"{B0}.zmatrix.{line['O3']}.r"])
    _refusal(s, [f"{B0}.zmatrix.{line['O5']}.r", f"{B0}.zmatrix.{line['O5']}.angle"])


# a molecule on the P-1 centre, rooted at a dummy on it: A1's image is line 3
# (dropped by add_body, so a dummy that stands in for it), and the kept atom N4
# is placed from that stand-in (b = 3, r = 1.4 Å); O5 and N6 are the images of
# O2 and N4.  Internals read off Cartesian points to 1e-6
SITE = [("X",), ("C", 0, 0.707107), ("O", 1, 1.303840, 0, 140.363150),
        ("C", 0, 0.707107, 1, 180.0, 2, 0.0), ("N", 3, 1.4, 0, 99.301195, 2, 11.212430),
        ("O", 3, 1.303840, 0, 140.363150, 2, -180.0),
        ("N", 1, 1.4, 0, 99.301195, 2, 168.787570)]


def test_a_free_internal_may_not_part_an_image_standin_from_its_image():
    """#1665: a free internal that moves A1 and not its stand-in (line 3), or
    the reverse, leaves N4 placed from a point that is no longer A1's image,
    so its held 1.4 Å bond stops describing the crystal.  A tie that moves the
    two together keeps the stand-in on the image and is accepted."""
    from rietx.crystallography.bodies import place_body_atoms
    from rietx.params.derived import cartesian_frame
    from rietx.params.vector import AffineTie

    with pytest.warns(UserWarning, match="special position"):
        s = zbody_structure(SITE, dummies=(0,), origin=(0.0, 0.0, 0.0))
    body = s.phases[0].rigid_bodies[0]
    assert body.atoms == ["C1", "O2", "N4"]
    assert [k for k, z in enumerate(body.zmatrix) if z.atom is None] == [0, 3, 5, 6]

    def bond(*steps):
        # N4 to the crystal's image of C1, after the given steps of r
        doc = s.phases[0].model_dump()
        for k in steps:
            doc["rigid_bodies"][0]["zmatrix"][k]["r"]["value"] += 0.05
        doc["rigid_bodies"][0]["template"] = zmatrix_template(
            [ZLine.model_validate(z) for z in doc["rigid_bodies"][0]["zmatrix"]],
            body.zmatrix_origin)
        phase = place_body_atoms(Phase.model_validate(doc))
        m = np.asarray(cartesian_frame(phase.cell.lengths_angles()))
        at = {a.label: m @ np.array([a.x.value, a.y.value, a.z.value]) for a in phase.atoms}
        return float(np.linalg.norm(at["N4"] + at["C1"]))   # the image of C1 is −C1

    assert abs(bond() - 1.4) < 1e-5
    assert abs(bond(1) - 1.4) > 5e-3          # the drift the refusal prevents
    assert abs(bond(1, 3) - bond()) < 1e-9    # the stand-in follows the image
    for q in (f"{B0}.zmatrix.1.r", f"{B0}.zmatrix.3.r"):
        with pytest.raises(ValueError, match=r"^RIGID_BODY_NOT_INVARIANT: .* line 3 \(dummy\), "
                           r"which stands in for the site image of line 1 \(C1\).* Line 4 \(N4\)"):
            _refusal(s, [q])
    _refusal(s, [f"{B0}.zmatrix.2.r", f"{B0}.zmatrix.4.r", f"{B0}.zmatrix.4.angle",
                 f"{B0}.zmatrix.4.dihedral"])
    table = _table(s, [f"{B0}.zmatrix.1.r"])
    table.set_tie(f"{B0}.zmatrix.3.r", AffineTie.identity(f"{B0}.zmatrix.1.r"))
    table.refuse_free_internals()
    # the tie's slope counts (Yue, round 3, item 1): the stand-in must move as far as
    # the image, so a slope of 2 or 0.5 parts them and is refused, 1.0 is the identity
    for slope in (2.0, 0.5):
        table = _table(s, [f"{B0}.zmatrix.1.r"])
        table.set_tie(f"{B0}.zmatrix.3.r",
                      AffineTie(terms=((f"{B0}.zmatrix.1.r", slope),)))
        with pytest.raises(ValueError, match=r"^RIGID_BODY_NOT_INVARIANT: .* line 3 \(dummy\)"):
            table.refuse_free_internals()
    table = _table(s, [f"{B0}.zmatrix.1.r"])
    table.set_tie(f"{B0}.zmatrix.3.r", AffineTie(terms=((f"{B0}.zmatrix.1.r", 1.0),)))
    table.refuse_free_internals()


def test_a_stand_in_taken_only_as_a_direction_may_be_tied_to_its_image():
    """The stand-in's own length moves no atom when N4 takes it only as ``c``,
    but the tie the drift refusal asks for makes it one column with C1's, and
    that column moves C1.  Judged alone the length would be refused as inert,
    and C1's length could not be refined at all: free alone it parts the
    stand-in from the image."""
    from rietx.params.vector import AffineTie

    site = [*SITE[:4], ("N", 0, 1.9, 3, 60.0, 2, 40.0), SITE[5],
            ("N", 0, 1.9, 1, 60.0, 5, -40.0)]
    with pytest.warns(UserWarning, match="special position"):
        s = zbody_structure(site, dummies=(0,), origin=(0.0, 0.0, 0.0))
    kept, standin = f"{B0}.zmatrix.1.r", f"{B0}.zmatrix.3.r"
    with pytest.raises(ValueError, match=r"^RIGID_BODY_NOT_INVARIANT: .* tie the internals"):
        _refusal(s, [kept])
    table = _table(s, [kept])
    table.set_tie(standin, AffineTie.identity(kept))
    table.refuse_free_internals()
    with pytest.raises(ValueError, match="^RIGID_BODY_INERT_INTERNAL: "):
        _refusal(s, [standin])                              # untied, it is inert


def test_the_joint_runner_refuses_a_free_internal_that_parts_a_stand_in():
    """Round 5, follow-up 1: ``JointRefinement`` has its own stage loop, so the
    refusal must be called there too.  Freeing line 1's length without its
    stand-in's (line 3) is the shape the single runner refuses; a joint fit
    that drops the call would run it."""
    from rietx.joint import JointRefinement

    with pytest.warns(UserWarning, match="special position"):
        s = zbody_structure(SITE, dummies=(0,), origin=(0.0, 0.0, 0.0))
    data = [synthesize(s), synthesize(s, seed=4)]
    joint = JointRefinement(s, [INS, INS.model_copy(deep=True)])
    plan = RefinementPlan(stages=[Stage("z", [f"{B0}.zmatrix.1.r"])])
    with pytest.raises(ValueError, match=r"^RIGID_BODY_NOT_INVARIANT: .* line 3 \(dummy\).* "
                       r"hold it \(JointRefinement\.hold\('phases"):
        joint.fit(data, plan=plan)


def _branched_with(k: int, slot: int, value: float):
    """``BRANCHED`` with line ``k``'s tuple entry ``slot`` set to ``value``."""
    out = [list(ln) for ln in BRANCHED]
    out[k][slot] = value
    return [tuple(ln) for ln in out]


POSE = ["phases.*.scale", "instrument.background.*", "phases.*.rigid_bodies.*.origin.dof.*",
        "phases.*.rigid_bodies.*.rotation.*"]


@pytest.mark.parametrize("k, name, slot, truth, start", [
    (3, "dihedral", 6, 122.5, 112.5),      # turns C3, H6 and H7
    (2, "r", 2, 1.43, 1.38),               # moves O2 alone
])
def test_a_z_body_in_a_joint_fit_reaches_the_single_patterns_answer(k, name, slot, truth,
                                                                    start):
    """R11 (rigid-body audit, F8): a Z body seen by Cu Kα1 and Mo Kα1, one
    internal started off its truth.  The joint fit lands within 3σ of the
    truth and of each single pattern's own answer, its esd below either single
    fit's.  The joint estimate holds that pattern's data, so the two are not
    independent: for efficient estimates the joint one's error is uncorrelated
    with the difference, whose variance is then σ_single² − σ_joint² (0.0016 Å
    on the length's Cu fit, where Δ = 0.0017 Å is 0.96 σ_single: a bar of one
    single esd would sit at the noise).  Every pattern's structure holds the same
    body and every table the same anchor (``test_rigid_body``'s plain-body
    case, WP-2332, with an internal beside the pose)."""
    from rietx.joint import JointRefinement
    from tests.test_rigid_body import MO, _body_anchors_agree, _two_radiations

    path = f"{B0}.zmatrix.{k}.{name}"
    data = _two_radiations(zbody_structure(_branched_with(k, slot, truth)))

    def begin():
        s = zbody_structure(_branched_with(k, slot, start), origin=(0.32, 0.41, 0.28))
        getattr(s.phases[0].rigid_bodies[0].zmatrix[k], name).vary = True
        return s
    plan = RefinementPlan(stages=[Stage("body", [*POSE, path], max_iter=200)])
    joint = JointRefinement(begin(), [INS, MO])
    rj = joint.fit(data, plan=plan, telemetry=False)
    assert rj.status == "converged"
    pj = rj.parameter(path)
    assert pj.stderr is not None and abs(pj.value - truth) < 3 * pj.stderr
    bodies = [s.phases[0].rigid_bodies[0].model_dump() for s in joint.fitted_structures]
    assert bodies[0] == bodies[1]
    assert _body_anchors_agree(joint.mtable)
    for pattern, ins in zip(data, (INS, MO), strict=True):
        single = Refinement(begin(), ins, history=False).fit(pattern, plan=plan,
                                                            telemetry=False)
        ps = single.parameter(path)
        assert single.status == "converged"
        assert pj.stderr < ps.stderr
        assert abs(pj.value - ps.value) < 3 * math.sqrt(ps.stderr**2 - pj.stderr**2), (pj, ps)


def test_the_refusals_run_at_stage_start_for_a_glob():
    """M18: a plan glob frees the internals by name only inside ``_run_stage``,
    so a build-time check of ``vary`` would never see it."""
    s = zbody_structure()
    s.phases[0].rigid_bodies[0] = set_riding_lengths(
        s.phases[0].rigid_bodies[0], {"H7": "CH3"}, "xray")
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    with pytest.raises(ValueError, match="RIGID_BODY_RIDING_INTERNAL"):
        ref.fit(pattern, plan=RefinementPlan(stages=[
            Stage("z", ["phases.*.scale", f"{B0}.zmatrix.*"], max_iter=5)]))


def test_a_series_takes_its_three_path_sets_from_one_table(monkeypatch):
    """#1665 follow-up: ``_series_paths`` builds one ``ParameterTable`` where the
    three single-set functions built one each, and returns what they do."""
    from rietx import sequential

    s = zbody_structure()
    want = (sequential._relative_paths(s, INS), sequential._angle_paths(s, INS),
            sequential._dihedral_paths(s, INS))
    assert want[0] and want[2], want  # the body's rotations; its dihedrals
    builds = []

    class Counted(ParameterTable):
        def __init__(self, *a, **k):
            builds.append(1)
            super().__init__(*a, **k)
    monkeypatch.setattr(sequential, "ParameterTable", Counted)
    assert sequential._series_paths(s, INS) == want
    assert len(builds) == 1


# ----------------------------------------------------------- T6b, M24, M30
def test_the_propagated_esd_matches_monte_carlo():
    """T6b: J·Cov·Jᵀ against 4000 draws (5 %) for an intra-body distance two
    internals move and for a torsion (its difference taken on the circle);
    a bond no free internal moves has su None, the pose being free."""
    s = zbody_structure(vary=True)
    table = _table(s, [f"{B0}.origin.dof.*", f"{B0}.rotation.*",
                       f"{B0}.zmatrix.3.*", f"{B0}.zmatrix.6.*"])
    theta = table.x0()
    s_int, corr = _proxy_covariance(len(theta), seed=3)
    geo = geometry_from_sites([compile_phase_sites(s.phases[0])], table, theta, s,
                              stderr_internal=s_int, correlation=corr)
    pick = {(g.atom_1, g.atom_2): g for g in geo.distances if g.symmetry_2 == "."}
    d_h6 = pick.get(("C1", "H6")) or pick[("H6", "C1")]
    fixed = pick.get(("C0", "C1")) or pick[("C1", "C0")]
    assert fixed.stderr is None                                # nothing moves it
    tor = next(g for g in geo.torsions if {g.atom_1, g.atom_4} == {"H6", "O2"}
               and {g.symmetry_1, g.symmetry_2, g.symmetry_3, g.symmetry_4} == {"."})
    cov = corr * np.outer(s_int, s_int)
    draws = np.random.default_rng(5).multivariate_normal(theta, cov, size=4000)
    from rietx.params.derived import cartesian_frame
    m = np.asarray(cartesian_frame(s.phases[0].cell.lengths_angles()))

    def xyz(v, lab):
        return m @ np.array([v[f"phases.0.atoms.{lab}.{c}"] for c in "xyz"])

    def dihedral(a, b, c, d):
        b0, b1, b2 = b - a, c - b, d - c
        n1, n2 = np.cross(b0, b1), np.cross(b1, b2)
        return math.degrees(math.atan2(np.dot(np.cross(n1, n2), b1 / np.linalg.norm(b1)),
                                       np.dot(n1, n2)))

    dist, tors = [], []
    for th in draws:
        v = table.decode(th)
        dist.append(np.linalg.norm(xyz(v, d_h6.atom_1) - xyz(v, d_h6.atom_2)))
        tors.append(dihedral(*(xyz(v, x) for x in (tor.atom_1, tor.atom_2,
                                                     tor.atom_3, tor.atom_4))))
    tors = np.array(tors)
    circ = pbodies.wrap_degrees  # the circular difference about the mean
    spread = np.array([circ(t - tor.angle) for t in tors])
    assert np.std(dist) == pytest.approx(d_h6.stderr, rel=0.05)
    assert np.std(spread) == pytest.approx(tor.stderr, rel=0.05)


def _tied_table(ref, free) -> ParameterTable:
    """``ref``'s working table with its ties, ``free`` the free globs."""
    table = ParameterTable(ref.structure, ref.instrument)
    table.set_vary(["*"], False)
    ref._apply_ties(table)
    for g in free:
        assert table.set_vary([g], True), g
    return table


def _column_error(ref, table, path, h=1e-5) -> tuple[float, np.ndarray]:
    """The analytic column of ``path`` against central differences of the
    residual (relative L2), and the column."""
    from rietx.optimize.least_squares import _make_jacobian, _make_residual

    model = compile_model(ref.structure, INS, synthesize(ref.structure), mode="rietveld",
                          moving_paths=set(table.moving_paths))
    theta = table.x0()
    c = table.free_paths.index(path)
    col = _make_jacobian(model, table)(theta)[:, c]
    res = _make_residual(model, table)
    tp, tm = theta.copy(), theta.copy()
    tp[c] += h
    tm[c] -= h
    fd = (res(tp) - res(tm)) / (2 * h)
    return float(np.linalg.norm(col - fd) / np.linalg.norm(fd)), col


@pytest.mark.parametrize("kind", ["equal", "affine"])
def test_tied_internals_refine_as_one_column(kind):
    """M23 (C2b: built by construction, never tested): O4's and O5's angles
    tied equal, or O5's at O4's + 2°.  The source's column, which moves both
    lines, matches central differences, and a fit from 4° off lands both on
    the truth with the tie kept exactly (measured: 118.980(60)° and the pair
    equal to the bit; 117.967(60)° and +2° to the bit)."""
    a4, a5 = (119.0, 119.0) if kind == "equal" else (118.0, 120.0)
    a = f"{B0}.zmatrix.4.angle"
    b = f"{B0}.zmatrix.5.angle"

    def at(v4, v5):
        return zbody_structure(_branched_with(5, 4, v5)[:4] + [
            tuple(v4 if j == 4 else x for j, x in enumerate(BRANCHED[4])),
            _branched_with(5, 4, v5)[5], *BRANCHED[6:]])
    ref = Refinement(at(a4 - 4.0, a5 - 4.0), INS, history=False)
    if kind == "equal":
        ref.tie_equal([a, b])
    else:
        ref.tie(b, a, offset=2.0)
    err, _ = _column_error(ref, _tied_table(ref, [*POSE, a]), a)
    assert err < 1e-6, err
    result = ref.fit(synthesize(at(a4, a5)), plan=RefinementPlan(stages=[
        Stage("body", [*POSE, a], max_iter=200)]), telemetry=False)
    assert result.status == "converged"
    z = ref.structure.phases[0].rigid_bodies[0].zmatrix
    pa = result.parameter(a)
    assert abs(pa.value - a4) < 3 * pa.stderr
    assert z[5].angle.value == z[4].angle.value + (a5 - a4)
    assert {p.path for p in result.parameters} >= {a, b}


def test_an_internal_tied_to_the_cell_takes_its_column_through_the_tie():
    """M23: an internal driven by a cell length (C2b: passed by
    ``_refuse_body_increment_tie``, never tested).  The cell's column is the
    peak chain's, which perturbs θ and decodes, so the body's rows the tie
    adds must ride with it (blanking ``_column_extras`` leaves this green:
    the decode carries them, not the gate).  The column matches central
    differences (error falling as h², 1.2e-6 at h = 1e-5, as the untied
    cell's does), far below the share the tie adds to it (the untied column
    at the same geometry differs by 2.6e-3)."""
    path = f"{B0}.zmatrix.3.r"
    ref = Refinement(zbody_structure(), INS, history=False)
    ref.tie(path, "phases.0.cell.a", scale=0.15)
    err, col = _column_error(ref, _tied_table(ref, [*POSE, "phases.0.cell.a"]),
                             "phases.0.cell.a")
    untied = Refinement(ref.structure, INS, history=False)
    _, alone = _column_error(untied, _tied_table(untied, [*POSE, "phases.0.cell.a"]),
                             "phases.0.cell.a")
    share = np.linalg.norm(col - alone) / np.linalg.norm(alone)   # measured 2.6e-3
    assert share > 1e-3
    assert err < 0.02 * share, (err, share)    # a column short of the tie's rows fails


def test_a_tie_that_would_move_a_riding_internal_is_refused_at_stage_start():
    """M23: H6 rides on C3, so its line's length adds no parameter.  Tied to
    C3's free length, it moves with a column (``moving_paths``), and the
    stage refuses it by name, as it refuses the length freed directly; the
    same tie with the source held is no refusal."""
    s = zbody_structure()
    s.phases[0].rigid_bodies[0] = set_riding_lengths(
        s.phases[0].rigid_bodies[0], {"H6": "CH3", "H7": "CH3"}, "xray")
    ref = Refinement(s, INS, history=False)
    ref.tie(f"{B0}.zmatrix.6.r", f"{B0}.zmatrix.3.r", scale=0.64)
    with pytest.raises(ValueError, match=r"RIGID_BODY_RIDING_INTERNAL: rigid body 'zb': "
                       r"Z-matrix line 6 \(H6\)'s r"):
        _tied_table(ref, [*POSE, f"{B0}.zmatrix.3.r"]).refuse_free_internals()
    _tied_table(ref, POSE).refuse_free_internals()


def test_an_expression_on_an_internal_is_refused_by_name():
    """M24: a tie by expression on an internal is a derived block writing an
    input of the body's block, declared after it, so ``add_derived`` refuses it
    by name (measured: refused, not applied)."""
    s = zbody_structure(vary=True)
    ref = Refinement(s, INS, history=False)
    ref.add_variable("rch", 0.97, vary=True)
    with pytest.raises(ValueError, match=r"zmatrix\.7\.r' is an input of an earlier "
                       r"derived block.*declaration order"):
        ref.tie(f"{B0}.zmatrix.7.r", expression="rch")
        ref.parameters()


class _BodyArm(Exception):
    """Carries the body arm's result out of the check, before the released arm."""


def _body_arm(ref, pattern, **kw):
    """The rows the misfit check's body arm refined, from its own result."""
    def stop(_body, arm, result):
        raise _BodyArm(arm, result)

    with pytest.raises(_BodyArm) as caught:
        ref.check_rigid_bodies(pattern, on_arm=stop, **kw)
    arm, result = caught.value.args
    assert arm == "body"
    return {p.path for p in result.parameters if p.vary}


def test_the_misfit_body_arm_frees_the_internals_the_fit_refined():
    """M30 (R8, ruled by Yue 2026-12-15): the body arm frees each internal the
    caller's fit refined and no other.  ``zmatrix.4.r`` is set to refine after
    the fit, the one way a row can read ``vary=True`` with no fit behind it
    (WP-2341), and stays where it stood."""
    s = zbody_structure()
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage(
        "scale", ["phases.*.scale", f"{B0}.zmatrix.3.r"], max_iter=3)]))
    ref.set_vary(f"{B0}.zmatrix.4.r", True)
    refined = _body_arm(ref, pattern)
    assert f"{B0}.zmatrix.3.r" in refined and f"{B0}.zmatrix.4.r" not in refined


@pytest.mark.parametrize("fit_frees", ["dihedral", "torsion"])
def test_the_misfit_body_arm_frees_a_torsion_only_where_the_fit_did(fit_frees):
    """R8 on a Z body's torsion beside the dihedral about the same bond.  The
    fit refines one of the two and the other is set to refine after it; the arm
    frees the refined one alone.  Freeing both refuses the stage
    (RIGID_BODY_TORSION_REACH) in a model that fits."""
    rows = {"torsion": f"{B0}.torsions.0.twist", "dihedral": f"{B0}.zmatrix.7.dihedral"}
    other = rows["torsion" if fit_frees == "dihedral" else "dihedral"]
    s = zbody_structure(torsions=[
        BodyTorsion(name="t", axis=("C1", "C3"), moves=["H7"], vary=None)])
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[Stage(
        "scale", ["phases.*.scale", rows[fit_frees]], max_iter=3)]))
    ref.set_vary(other, True)
    refined = _body_arm(ref, pattern)
    assert rows[fit_frees] in refined and other not in refined


TWIST, DIHEDRAL = f"{B0}.torsions.0.twist", f"{B0}.zmatrix.7.dihedral"


@pytest.mark.parametrize("stages, kept, tied", [
    ([[TWIST], [DIHEDRAL]], DIHEDRAL, None),
    ([[DIHEDRAL], [TWIST]], TWIST, None),
    # nothing about the bond is free at the end: the one freed last
    ([[TWIST], [DIHEDRAL], []], DIHEDRAL, None),
    # line 7's dihedral moves by its tie to line 4's, on another bond
    ([[TWIST], [f"{B0}.zmatrix.4.dihedral"]], f"{B0}.zmatrix.4.dihedral", DIHEDRAL),
    ([[f"{B0}.zmatrix.4.dihedral"], [TWIST]], TWIST, DIHEDRAL),
])
def test_a_torsion_and_a_dihedral_refined_in_turn_leave_the_last_in_the_body_arm(
        stages, kept, tied):
    """A plan may refine the two in different stages, each with the other off.
    The fit refined both, and the arm frees them in one stage, which refuses
    the pair (RIGID_BODY_TORSION_REACH): it keeps the one freed last."""
    s = zbody_structure(torsions=[BodyTorsion(name="t", axis=("C1", "C3"),
                                              moves=["H6", "H7"])])
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    if tied:
        ref.tie(tied, stages[0][0] if stages[1] == [TWIST] else stages[1][0], offset=-70.0)
    rows = [p for globs in stages for p in globs]
    _save_fit_png(ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage(f"s{k}", ["phases.*.scale", *globs], max_iter=3,
              turn_off=[p for p in rows if p not in globs])
        for k, globs in enumerate(stages)])), "zmatrix_in_turn_fit")
    refined = _body_arm(ref, pattern)
    assert {p for p in refined if p in rows} == {kept}


@pytest.mark.parametrize("last", ["variable", "torsion"])
@pytest.mark.parametrize("named", [False, True])
def test_a_dihedral_refined_through_a_variable_is_the_torsions_rival_too(last, named):
    """The same pair with the dihedral driven by ``vars.phi``.  The arm frees a
    variable only where ``free=`` names it, and then the torsion is held
    whichever of the two came last."""
    s = zbody_structure(torsions=[BodyTorsion(name="t", axis=("C1", "C3"),
                                              moves=["H6", "H7"])])
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    ref.add_variable("phi", value=-60.0)
    ref.tie(DIHEDRAL, "vars.phi")
    turn = [TWIST, "vars.phi"] if last == "variable" else ["vars.phi", TWIST]
    _save_fit_png(ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("a", ["phases.*.scale", turn[0]], max_iter=3),
        Stage("b", [turn[1]], turn_off=[turn[0]], max_iter=3)])), "zmatrix_in_turn_variable")
    refined = _body_arm(ref, pattern, **(
        {"free": ("phases.*.scale", "instrument.background.*", "vars.*")} if named else {}))
    assert ("vars.phi" in refined) is named
    assert (TWIST in refined) is (last == "torsion" and not named)


@pytest.mark.parametrize("order", [("H6", "H7"), ("H7", "H6")])
def test_what_the_body_arm_holds_about_a_bond_does_not_hang_on_the_torsions_order(order):
    """Two torsions about one bond and a dihedral between them in the plan: the
    torsions were freed last, so both stay and the dihedral is held."""
    s = zbody_structure(torsions=[BodyTorsion(name=h, axis=("C1", "C3"), moves=[h])
                                  for h in order])
    pattern = synthesize(s)
    twist = {h: f"{B0}.torsions.{t}.twist" for t, h in enumerate(order)}
    turn = [twist["H6"], DIHEDRAL, twist["H7"]]
    ref = Refinement(s, INS, history=False)
    _save_fit_png(ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage(f"s{k}", ["phases.*.scale", p], turn_off=[q for q in turn if q != p], max_iter=3)
        for k, p in enumerate(turn)])), "zmatrix_in_turn_two_torsions")
    assert _body_arm(ref, pattern) & set(turn) == set(twist.values())


def test_the_misfit_check_returns_a_row_after_a_torsion_and_a_dihedral_in_turn():
    """The whole check on Yue's two-stage plan, which raised in its body refit."""
    s = zbody_structure(torsions=[BodyTorsion(name="t", axis=("C1", "C3"),
                                              moves=["H6", "H7"])])
    pattern = synthesize(s)
    ref = Refinement(s, INS, history=False)
    ref.fit(pattern, plan=RefinementPlan(stages=[
        Stage("a", ["phases.*.scale", TWIST]), Stage("b", [DIHEDRAL], turn_off=[TWIST])]))
    (row,) = ref.check_rigid_bodies(
        pattern, on_arm=lambda body, arm, res: _save_fit_png(res, f"zmatrix_in_turn_{arm}")).rows
    # the right body, so the released atoms gain no more than their parameters
    assert row.p_value > 0.01 and row.delta_bic < 0


# ----------------------------------------------------------------------- T6c
def _recovery(monkeypatch, brk: str | None) -> list[str]:
    """Plant r(C1–C3) 1.51 → 1.56 and dihedral(line 4) 178 → −178 (across the
    cut) on the 8-atom fragment, start at the template, fit: returns the
    checks that failed (empty when the recovery holds)."""
    truth_lines = [list(ln) for ln in BRANCHED]
    truth_lines[3][2] = 1.56
    truth_lines[4][6] = -178.0
    start_lines = [list(ln) for ln in BRANCHED]
    start_lines[3][2] = 1.51
    start_lines[4][6] = 178.0
    truth = zbody_structure([tuple(x) for x in truth_lines])
    pattern = synthesize(truth)
    start = zbody_structure([tuple(x) for x in start_lines])
    if brk == "tangents":
        real = pbodies.ZMatrixMap.points

        def flat(self, zeta, *, tangents=False):
            out = real(self, zeta, tangents=tangents)
            return (out[0], 0.0 * out[1]) if tangents else out
        monkeypatch.setattr(pbodies.ZMatrixMap, "points", flat)
    elif brk == "template":
        monkeypatch.setattr(pvector, "zmatrix_template",
                            lambda zm, c0: list(start.phases[0].rigid_bodies[0].template))
    elif brk == "wrap":
        monkeypatch.setattr(pvector.ParameterTable, "_wrap_dihedrals", lambda self: False)
    ref = Refinement(start, INS, history=False)
    failed = []
    try:
        res = ref.fit(pattern, plan=RefinementPlan(stages=[Stage(
            "z", ["phases.*.scale", f"{B0}.zmatrix.3.r", f"{B0}.zmatrix.4.dihedral"],
            max_iter=60)], closing_window_tol=None))
        # obs/calc/diff to tests/output/, as every test refinement does
        _save_fit_png(res, f"zmatrix_recovery_{brk or 'clean'}")
        body = ref.fitted_structure.phases[0].rigid_bodies[0]
    except ValueError as exc:
        return [f"raised: {str(exc)[:80]}"]
    r = res.parameter(f"{B0}.zmatrix.3.r")
    # the planted offset is 0.05 Å; the data put it back within a fifth of it
    if not abs(r.value - 1.56) < 0.01:
        failed.append(f"r {r.value}")
    # the body's atoms carry esds only through the internals' tangents here
    # (the pose is held), so a zeroed tangent leaves them without one
    c3 = ref.fitted_structure.phases[0].atoms[3]
    if not (c3.x.stderr or 0.0) > 0.0:
        failed.append("C3 esd")
    phi = body.zmatrix[4].dihedral.value
    if not (-180.0 < phi <= 180.0 and abs(phi + 178.0) < 0.5):
        failed.append(f"dihedral {phi}")
    if np.abs(np.array(body.template) - np.array(
            zmatrix_template(body.zmatrix, body.zmatrix_origin))).max() > 1e-9:
        failed.append("template")
    return failed


@pytest.mark.parametrize("brk", [None, "tangents", "template", "wrap"])
def test_a_planted_length_and_dihedral_are_recovered_and_each_break_is_caught(
        monkeypatch, brk):
    """T6c: the recovery holds, and fails with the tangents zeroed, the
    template write-back skipped, or the commit's wrap skipped.  Each fit
    leaves its obs/calc/diff PNG in ``tests/output/``."""
    png = OUT / f"zmatrix_recovery_{brk or 'clean'}.png"
    png.unlink(missing_ok=True)
    failed = _recovery(monkeypatch, brk)
    # a fit that raised drew nothing; every other one drew its PNG
    assert png.is_file() != any(f.startswith("raised") for f in failed), failed
    assert (not failed) if brk is None else bool(failed), failed


def test_a_series_whose_dihedral_crosses_180_steps_by_the_short_arc():
    """M31 (C2b: ``SeriesResult.dihedral_paths`` never exercised by a run): a
    four-pattern warm-started series whose line-3 dihedral walks 172°, 177°,
    −178°, −173°.  Each fit lands within 3σ of its truth modulo 360°, the
    stored values do cross the cut, every step is the short arc (about 5°,
    never 355°), and ``moved_paths`` spreads it over the sum of those
    steps (about 15°), not 345°."""
    from rietx.schemas.sequential import _arc_spread
    from rietx.sequential import refine_sequential

    path = f"{B0}.zmatrix.3.dihedral"
    truths = [172.0, 177.0, -178.0, -173.0]
    patterns = [synthesize(zbody_structure(_branched_with(3, 6, t)), seed=3 + i)
                for i, t in enumerate(truths)]
    start = zbody_structure(_branched_with(3, 6, 170.0))
    start.phases[0].rigid_bodies[0].zmatrix[3].dihedral.vary = True
    series = refine_sequential(patterns, start, INS, plan=RefinementPlan(stages=[
        Stage("body", [*POSE, path], max_iter=200)]), telemetry=False)
    assert path in series.dihedral_paths
    assert all(e.status == "converged" for e in series.entries)
    traj = series.resolve_trajectory(path)
    for v, s, t in zip(traj.value, traj.stderr, truths, strict=True):
        assert abs(pbodies.wrap_degrees(v - t)) < 3 * s, (v, s, t)
    assert max(traj.value) > 170.0 and min(traj.value) < -170.0     # the cut is crossed
    steps = {s.indices: s.step for s in series.steps if s.path == path}
    assert set(steps) == {(0, 1), (1, 2), (2, 3)}
    assert all(3.0 < st < 7.0 for st in steps.values()), steps
    # The walk is monotone (truths 5° apart, esds 0.16°), so the arc spread is
    # exactly the sum of its short-arc steps -- checked against the fit's own
    # values rather than a pinned converged number, which moved from 14.82° to
    # 15.39° in one Linux suite run and not in a rerun (a termination sensor).
    spread = _arc_spread(list(traj.value), 360.0)
    assert spread == pytest.approx(sum(steps.values()), abs=1e-9)
    assert 9.0 < spread < 21.0, spread
    esd = float(np.median(traj.stderr))       # measured 0.162°: 91 esds wrapped, 2130 not
    assert path in series.moved_paths(n=100, min_sigma=spread / esd - 10.0)
    assert path not in series.moved_paths(n=100, min_sigma=300.0 / esd)
