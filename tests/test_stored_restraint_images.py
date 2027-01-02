"""A restraint's symmetry image keeps its contact, and a history 1.14.0 saved opens on the same contacts (WP-2435).

Up to 1.14 a restraint named an image by ``op_index``, a place in the list of operations giving *its atom* separate
images, which is shorter on a special position than off it (issue #2719).  It is now a CIF symmetry code counted in the
group's own list.  ``tests/data/stored_1_14_0_restraint_images/`` was written by the source tree of tag ``v1.14.0``
(``tests/data/README.md`` says how): O1 starts beside the two-fold axis of C2/c and its first fit lands it there, O3
sits exactly on the axis from the start, and each restraint kind that takes an image names one.

Every length here is worked out by hand from the operations as ITA Vol. A lists them for no. 15 (unique axis b, cell
choice 1), never by the package.
"""
from __future__ import annotations

import json
import shutil
import warnings
from pathlib import Path
from typing import get_args

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.stored_images import _said_value as _said
from rietx.history.store import fingerprint
from rietx.history.tree import RefinementTree
from rietx.model.restraints import anti_bump_restraints
from rietx.schemas.common import SCHEMA_VERSION, STORED_DOCUMENT
from rietx.schemas.structure import (
    AngleRestraint,
    AntiBumpRestraint,
    BondRestraint,
    PlanarityRestraint,
    Restraint,
    TorsionRestraint,
    ValueRestraint,
    restraint_images,
    structure_as_it_ran,
)

P = rx.Parameter
FIXTURE = Path(__file__).parent / "data" / "stored_1_14_0_restraint_images"
EXPECTED = json.loads((FIXTURE / "expected.json").read_text(encoding="utf-8"))
STORED = {r["node"]["id"]: r["node"] for r in map(json.loads, (FIXTURE / "history.jsonl").read_text(
    encoding="utf-8").splitlines()) if r["record"] == "node"}

#: C2/c, (0,0,0)+ then (1/2,1/2,0)+: x,y,z; -x,y,-z+1/2; -x,-y,-z; x,-y,z+1/2.
_HALF = [((1, 1, 1), (0, 0, 0)), ((-1, 1, -1), (0, 0, .5)), ((-1, -1, -1), (0, 0, 0)), ((1, -1, 1), (0, 0, .5))]
GROUP = [(np.array(r), np.add(t, c)) for c in ((0, 0, 0), (.5, .5, 0)) for r, t in _HALF]
#: The places in GROUP of the operations giving an atom on the axis (0, y, 1/4) its four images.
ON_AXIS = [0, 2, 4, 6]
CELL = (9.0, 6.0, 7.0, 105.0)


def _place(x, code: str):
    if code == ".":
        return np.asarray(x)
    n, klm = code.split("_")
    r, t = GROUP[int(n) - 1]
    return r * np.asarray(x) + t + [int(c) - 5 for c in klm]


def _cart(x):
    a, b, c, beta = CELL
    beta = np.radians(beta)
    return np.array([a * x[0] + c * x[2] * np.cos(beta), b * x[1], c * x[2] * np.sin(beta)])


def _measure(points):
    """A distance, an angle or a torsion in Å or degrees, by the number of points; a scatter for more is not needed."""
    p = [_cart(x) for x in points]
    if len(p) == 2:
        return float(np.linalg.norm(p[0] - p[1]))
    if len(p) == 3:
        u, v = p[0] - p[1], p[2] - p[1]
        return float(np.degrees(np.arccos(u @ v / np.linalg.norm(u) / np.linalg.norm(v))))
    b1, b2, b3 = p[1] - p[0], p[2] - p[1], p[3] - p[2]
    m, n = np.cross(b1, b2), np.cross(b2, b3)
    return float(np.degrees(np.arctan2(np.linalg.norm(b2) * (b1 @ n), m @ n)))


def _contact(r, xyz):
    """What restraint ``r`` measures, by hand from its codes."""
    if isinstance(r, AngleRestraint):
        return _measure([_place(xyz[r.atom_i], r.symmetry_i), xyz[r.atom_j], _place(xyz[r.atom_k], r.symmetry_k)])
    if isinstance(r, TorsionRestraint):
        return _measure([_place(xyz[a], s or ".") for a, s in zip(r.atoms, r.symmetries, strict=True)])
    return _measure([xyz[r.atom_i], _place(xyz[r.atom_j], r.symmetry_j)])


def _xyz(structure):
    return {a.label: np.array([a.x.value, a.y.value, a.z.value]) for a in structure.phases[0].atoms}


def _codes(structure):
    return [[c for *_, c in restraint_images(r)] for r in structure.phases[0].restraints]


def _load(path=FIXTURE / "history.jsonl"):
    notes = []
    return RefinementTree.load(path, diagnostics=notes), [
        d for d in notes if d.code == "HISTORY_RESTRAINT_IMAGE_UNSTATED"]


#: 1.14.0's fit report lists a planarity's four atoms, and one row for every other kind.
PRINTED = {0: 0, 1: 1, 2: 2, 3: 3, 5: 8, 6: 9}


def test_the_fixture_holds_numbers_on_a_special_position():
    """Guard on the fixture: a number in each kind that takes one, with O1 beside the axis at first and landed later."""
    first, landed = (STORED[n]["state"]["structure"]["phases"][0] for n in ("n0000", "n0001"))
    fields = [set(r) for r in first["restraints"]]
    assert [next(k for k in ("max_distance", "min_distance", "target", "target_deg") if k in f) if "op_index" in f
            else sorted(f & {"op_index_i", "op_indices", "target_deg"}) for f in fields] == [
        "target", "max_distance", "min_distance", ["op_index_i", "target_deg"], ["op_indices"],
        ["op_indices", "target_deg"], "target"]
    assert first["restraints"][0]["op_index"] == 1 and "symmetry_j" not in json.dumps([first, landed])
    x = [p["atoms"][2]["x"]["value"] for p in (first, landed)]
    assert x[0] == 0.012 and 0 < abs(x[1]) < 1e-4


def test_every_stored_restraint_opens_on_its_old_contact():
    """Each code measures what 1.14.0 measured with the list its fit counted, at every step of the history."""
    tree, _ = _load()
    want = [["2_555"], ["4_565"], ["3_566"], ["2_555", "2_655"], ["2_555", "1_555", "3_666"],
            ["2_555", "5_545", "1_555"], ["3_565"]]
    for node in tree.nodes.values():
        assert _codes(node.state.structure)[:7] == want, node.id
    # against 1.14.0's own report of the fit that landed O1, still counting eight operations
    xyz, rows = _xyz(tree.nodes["n0001"].state.structure), tree.nodes["n0001"].state.structure.phases[0].restraints
    for k, at in PRINTED.items():
        assert _contact(rows[k], xyz) == pytest.approx(EXPECTED["n0001"]["computed"][at], abs=1e-9), k


def test_the_old_release_lost_the_contact_and_the_read_does_not():
    """The refit after the occupancy was restated counted four operations and pulled another Mn-O1 pair (#2719)."""
    tree, _ = _load()
    structure = tree.nodes["n0003"].state.structure
    r, xyz = structure.phases[0].restraints[0], _xyz(structure)
    assert EXPECTED["n0003"]["computed"][0] == pytest.approx(3.891, abs=1e-3)
    old = GROUP[ON_AXIS[1]]
    assert _measure([xyz["Mn"], old[0] * xyz["O1"] + old[1]]) == pytest.approx(3.891, abs=1e-3)
    # O1 slid along the axis in that fit; the pair the restraint was written for is the coded one
    assert _contact(r, xyz) == pytest.approx(_measure([xyz["Mn"], GROUP[1][0] * xyz["O1"] + GROUP[1][1]]), abs=1e-12)
    assert _contact(r, _xyz(tree.nodes["n0002"].state.structure)) == pytest.approx(2.122, abs=1e-3)


def test_a_number_with_two_readings_is_named_and_kept():
    """The rows ``anti_bump_restraints`` built after the landing count four operations.  The file cannot say so: a
    row written beside the axis would hold the same number.  The one place both lists agree on is read."""
    tree, notes = _load()
    held = _codes(tree.nodes["n0005"].state.structure)[7:]
    assert held == [["1_555"], ["3_555|5_555"]]
    note, = notes
    assert note.level == "warning" and note.where == ["phases.0.atoms.Mn", "phases.0.atoms.O1"]
    assert "restraint 8" in note.message and "'3_555' or '5_555'" in note.message
    assert "Refinement.geometry()" in note.suggestion
    # one of the two is the contact 1.14.0 reported
    xyz = _xyz(tree.nodes["n0005"].state.structure)
    lengths = [_measure([xyz["Mn"], _place(xyz["O1"], c)]) for c in ("3_555", "5_555")]
    assert EXPECTED["n0005"]["computed"][11] in [pytest.approx(d, abs=1e-9) for d in lengths]
    # no curve is drawn with a guess
    assert len(structure_as_it_ran(tree.nodes["n0005"].state.structure).phases[0].restraints) == 8


def _log_of(tmp_path, lists, *, landed_from=1, exact_from=None, parents=None, shift=(0, 0, 0)):
    """A log of an old release: Mn-O1 bonds numbered ``lists[n]`` at step n, O1 beside the axis, then landed beside it,
    and set exactly on it from step ``exact_from``.  An entry is a number, or a mapping of the row's fields that differ from the fixture's."""
    first = json.loads((FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()[0])
    lines = [first]
    for n, numbers in enumerate(lists):
        record = json.loads(json.dumps({"record": "node", "node": STORED["n0000"]}))
        node = record["node"]
        node.update(id=f"n{n:04d}", parents=(parents or {}).get(n, [f"n{n - 1:04d}"] if n else []))
        if n:
            node["action"] = STORED["n0004"]["action"]
        phase = node["state"]["structure"]["phases"][0]
        dx = 0.012 if n < landed_from else 3.7e-5 if exact_from is None or n < exact_from else 0.0
        phase["atoms"][2]["x"]["value"], phase["atoms"][2]["z"]["value"] = dx, 0.25 + dx
        row = phase["restraints"][0]
        phase["restraints"] = [{**row, "translation": list(shift), **(op if isinstance(op, dict) else {"op_index": op})}
                               for op in numbers]
        lines.append(record)
    path = tmp_path / "history.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    tree, notes = _load(path)
    return [[c for row in _codes(node.state.structure) for c in row] for node in tree.nodes.values()], notes


@pytest.mark.parametrize("after, codes", [
    ([0, 1, 2, 3], ["1_555", "2_555", "3_555", "4_555"]),                       # the list as it was
    ([0, 1, 2, 3, 1], ["1_555", "2_555", "3_555", "4_555", "2_555|3_555"]),     # a row added after it
    ([0, 1], ["1_555", "2_555|3_555"]),                                         # built again: each contact once
    ([1, 0, 2, 3], ["2_555|3_555", "1_555", "3_555|5_555", "4_555|7_555"]),
])
def test_only_a_list_kept_whole_is_the_same_restraints(tmp_path, after, codes):
    """Rows built again after a landing can repeat a number of the old rows and mean another image.  Such a build lists
    each contact once where the old list held an image and its twin, so it never keeps the old list whole."""
    (before, _, now), notes = _log_of(tmp_path, [[0, 1, 2, 3], [0, 1, 2, 3], after])
    assert before == ["1_555", "2_555", "3_555", "4_555"]
    assert now == codes and len(notes) == sum("|" in c for c in codes)


@pytest.mark.parametrize("name, read", [
    ("renamed", ["1_555", "2_555", "3_555", "4_555"]),
    ("another", ["1_555", "2_555|3_555", "3_555|5_555", "4_555|7_555"]),
])
def test_a_phase_is_followed_by_what_it_holds_and_never_by_its_place(tmp_path, name, read):
    """The phase takes a new name at the step after the landing.  With a phase put in front it is still the one the
    numbers were written for, and one of another cell in its place is not (WP-2429)."""
    _log_of(tmp_path, [[0, 1, 2, 3]] * 3)
    path = tmp_path / "history.jsonl"
    *lines, last = path.read_text(encoding="utf-8").splitlines()
    record = json.loads(last)
    phases = record["node"]["state"]["structure"]["phases"]
    phases[0]["name"] = name
    if name == "renamed":
        phases.insert(0, {**json.loads(json.dumps(phases[0])), "name": "in front", "restraints": []})
    else:
        phases[0]["cell"]["c"]["value"] += 0.5
    path.write_text("\n".join([*lines, json.dumps(record)]) + "\n", encoding="utf-8")
    tree, notes = _load(path)
    held = tree.nodes["n0002"].state.structure.phases[-1].restraints
    assert [r.symmetry_j for r in held] == read
    assert len(notes) == sum("|" in c for c in read)


def test_a_bond_typed_again_after_the_landing_is_not_the_old_one(tmp_path):
    """The bond to the pair at 2.12 Å is replaced by one for the pair at 4.63 Å, whose number in the shorter list is 1
    too.  Its target says it is another bond, so it keeps both readings and is named.  The bond beside it did not change
    and keeps its code.  A target set back later does not bring the old code back, since the step before has none."""
    far = {"op_index": 1, "target": 4.632}
    read, (note,) = _log_of(tmp_path, [[1, 3], [1, 3], [far, 3], [far, 3], [1, 3]])
    assert read == [["2_555", "4_555"]] * 2 + [["2_555|3_555", "4_555"]] * 3
    assert "restraint 0" in note.message and "'2_555' or '3_555'" in note.message
    tree, _ = _load(tmp_path / "history.jsonl")
    xyz = _xyz(tree.nodes["n0002"].state.structure)
    assert [_measure([xyz["Mn"], _place(xyz["O1"], c)]) for c in ("2_555", "3_555")] == pytest.approx(
        [2.123, 4.632], abs=1e-3)


@pytest.mark.parametrize("after", [
    [{"op_index": 1, "target": 2.1}, 3],     # its target changed
    [1],                                     # the other bond removed
    [3, 1],                                  # the two in another order
])
def test_an_atom_set_onto_the_axis_keeps_what_an_earlier_step_left_open(tmp_path, after):
    """The log starts with O1 beside the axis, where a fit may have put it, so its numbers have two readings.  Setting it
    exactly on the axis settles nothing, and neither does an edit of the list after that."""
    read, notes = _log_of(tmp_path, [[1, 3], [1, 3], after], landed_from=0, exact_from=1)
    both = {1: "2_555|3_555", 3: "4_555|7_555"}
    assert read == [[both[1], both[3]]] * 2 + [[both[r["op_index"] if isinstance(r, dict) else r] for r in after]]
    assert len(notes) == len(after)


#: What each field of a restraint that takes an image says of it.  A field here says which contact was meant, beside the
#: atoms and the image: a restraint typed again for another contact is given that contact's length or angle.
MEANT = {"target", "target_deg", "min_distance", "max_distance"}
#: These say how hard the contact is pulled, whichever it is.
HOW_HARD = {"sigma", "weight"}
#: The atoms and the image, which are compared as the old file wrote them.
COMPARED = {"atom_i", "atom_j", "atom_k", "atoms", "symmetry_i", "symmetry_j", "symmetry_k", "symmetries"}
IMAGED = [kind for kind in get_args(Restraint) if COMPARED & set(kind.model_fields)]


def test_every_field_of_a_restraint_is_sorted():
    """A field added to a restraint is sorted above before a stored history is read by it.  A value restraint names a
    dot-path and no atom, so it has no image."""
    assert set(get_args(Restraint)) - set(IMAGED) == {ValueRestraint}
    assert set().union(*(kind.model_fields for kind in IMAGED)) == MEANT | HOW_HARD | COMPARED


@pytest.mark.parametrize("kind, field", [(kind, f) for kind in IMAGED for f in kind.model_fields if f not in COMPARED],
                         ids=lambda v: v if isinstance(v, str) else v.__name__)
def test_a_change_after_the_landing_names_the_restraint_where_it_can_mean_another_contact(tmp_path, kind, field):
    """One field of one restraint changes after O1 landed, its number kept.  The other restraints keep their codes."""
    tree, _ = _load()
    before = tree.nodes["n0002"].state.structure
    k = next(k for k, r in enumerate(before.phases[0].restraints) if type(r) is kind)
    lines = [json.loads(x) for x in (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    for x in lines:
        if x["record"] == "node" and x["node"]["id"] >= "n0002":
            x["node"]["state"]["structure"]["phases"][0]["restraints"][k][field] *= 1.5
    log = tmp_path / "history.jsonl"
    log.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    tree, notes = _load(log)
    for n in ("n0002", "n0003"):
        now, was = _codes(tree.nodes[n].state.structure), _codes(before)
        assert [j for j, (a, b) in enumerate(zip(now, was, strict=True)) if a != b] == ([k] if field in MEANT else [])
        assert any("|" in code for code in now[k]) == (field in MEANT)
    assert any(f"restraint {k} of" in note.message for note in notes) == (field in MEANT)


def test_a_stored_shift_past_four_cells_opens_and_the_note_says_how_to_write_it(tmp_path):
    """No code holds five cells.  The note's way out is followed: the atom moves in by whole cells and takes a code."""
    (codes,), (note,) = _log_of(tmp_path, [[0]], shift=(5, 0, 0))
    assert codes == ["1_5,0,0"] and "add whole cells to the atom's coordinates" in note.message
    tree, _ = _load(tmp_path / "history.jsonl")
    ref = rx.Refinement.from_node(tree, tree.head)
    old = _xyz(ref.structure)
    meant = _measure([old["Mn"], np.add(old["O1"], (5, 0, 0))])
    new = ref.structure.model_copy(deep=True)
    with pytest.raises(ValueError, match="has no code"):
        ref.edit(structure=new)
    new.phases[0].atoms[2].x.value += 5
    new.phases[0].restraints[0].symmetry_j = "1_555"
    ref.edit(structure=new)
    assert _contact(ref.structure.phases[0].restraints[0], _xyz(ref.structure)) == pytest.approx(meant, abs=1e-9)


def test_two_parents_that_read_a_number_differently_leave_both(tmp_path):
    """n0002 kept n0000's row, n0003 is a new one whose number has two readings, and n0004 comes from both."""
    read, notes = _log_of(tmp_path, [[0, 1], [0], [0, 1], [0, 1], [0, 1]], landed_from=2,
                          parents={1: ["n0000"], 2: ["n0000"], 3: ["n0001"], 4: ["n0002", "n0003"]})
    assert read[2] == ["1_555", "2_555"] and read[3] == ["1_555", "2_555|3_555"]
    assert read[4] == ["1_555", "2_555|3_555"] and len(notes) == 1


def _pattern(**atoms):
    n = rx.Instrument.constant_wavelength_neutron(1.5, fwhm_deg=0.3)
    n.background = rx.BackgroundChebyshev(coefficients=[P(value=200.0), P(value=0.0)])
    tt = np.arange(8.0, 140.0, 0.05)
    truth = rx.Refinement(rx.Structure(phases=[_phase(0.0, 1.0, **atoms)]), n, history=False)
    return n, rx.PatternData(two_theta=tt.tolist(), intensity=truth.predict(tt).tolist())


def _phase(dx, occ, restraints=(), o3=False):
    def atom(label, x, y, z, occ=1.0):
        return rx.Atom(label=label, species=label.rstrip("123"), x=P(value=x), y=P(value=y), z=P(value=z),
                       occ=P(value=occ), biso=P(value=0.5))
    return rx.Phase(name="toy", space_group="C 1 2/c 1", scale=P(value=0.01),
                    cell={k: P(value=v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"),
                                                        (9, 6, 7, 90, 105, 90), strict=True)},
                    atoms=[atom("Mn", 0.21, 0.12, 0.31), atom("La", 0.38, 0.62, 0.05),
                           atom("O1", dx, 0.30, 0.25 + dx, occ), atom("O2", 0.30, 0.40, 0.42),
                           *([atom("O3", 0.0, 0.70, 0.25)] if o3 else [])],
                    restraints=list(restraints))


PLAN = rx.RefinementPlan(stages=[rx.Stage("all", ["phases.*.scale", "phases.*.atoms.O1.dof.*"])])


@pytest.mark.parametrize("shift, dy, r0, named", [
    ([0, 0, 0], -0.01, 3.25, None),               # 5_555, which the row can mean: 3.266 to 3.234 A
    ([0, 0, 0], 0.01, 4.45, "Mn–O1 4.429 Å"),     # 8_555, which it cannot: 4.467 to 4.429 A
    ([5, 0, 0], -0.01, 3.25, "Mn–O1 3.234 Å"),    # the row is five cells away
])
def test_a_step_that_moved_with_a_held_anti_bump_row_is_drawn_again(tmp_path, shift, dy, r0, named):
    """The closing search counts a held row at each image its text names, and names every other contact."""
    lines = [json.loads(x) for x in (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    before, after = (x["node"]["state"]["structure"]["phases"][0] for x in lines
                     if x["record"] == "node" and x["node"]["id"] in ("n0004", "n0005"))
    after["atoms"][2]["y"]["value"] += dy
    for phase in (before, after):
        phase["restraints"][7]["min_distance"] = phase["restraints"][8]["min_distance"] = r0
        phase["restraints"][8]["translation"] = shift
    _, data = _pattern(o3=True)
    # the simulated counts differ in their last bits from one platform to the next
    lines[0]["header"]["data_fingerprint"] = fingerprint(data.x(), data.intensity)
    log = tmp_path / "history.jsonl"
    log.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    tree, _ = _load(log)
    assert _codes(tree.nodes["n0005"].state.structure)[8] == ["3_5,0,0|5_5,0,0" if shift[0] else "3_555|5_555"]
    ref = rx.Refinement.from_node(tree, "n0005")
    ref._recompute_answer(data)
    stale = [d.message for d in ref.result_.diagnostics if d.code == "RESTRAINT_PAIRS_STALE"]
    assert len(stale) == (named is not None) and (named is None or stale[0].count("Å (") == 1 and named in stale[0])


def test_a_number_written_at_the_present_schema_is_read_too(tmp_path):
    """0.65 held numbers in the builds between 1.15.0 and the codes, so the old fields say which it is, not the version."""
    log = tmp_path / "history.jsonl"
    rows = [BondRestraint(atom_i="Mn", atom_j="O1", target=2.1, sigma=0.1, symmetry_j="2_555"),
            AntiBumpRestraint(atom_i="O2", atom_j="O1", min_distance=1.0, sigma=0.1, symmetry_j="7_566")]
    ref = rx.Refinement(rx.Structure(phases=[_phase(0.012, 0.5, rows)]), _pattern()[0], history=log)
    ref._ensure_history(_pattern()[1])
    landed = ref.structure.model_copy(deep=True)
    landed.phases[0].atoms[2].x.value, landed.phases[0].atoms[2].z.value = 3.7e-5, 0.25 + 3.7e-5
    ref.edit(structure=landed)
    lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    nodes = [x["node"] for x in lines if x["record"] == "node"]
    for node in nodes:
        assert node["schema_version"] == SCHEMA_VERSION
        for r, (op, shift) in zip(node["state"]["structure"]["phases"][0]["restraints"],
                                  [(1, [0, 0, 0]), (6, [0, 1, 1])], strict=True):
            del r["symmetry_j"]
            r.update(op_index=op, translation=shift)
    log.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    tree, notes = _load(log)
    assert len(tree.nodes) == len(nodes) == 2 and not notes
    assert all(_codes(node.state.structure) == [["2_555"], ["7_566"]] for node in tree.nodes.values())


def test_a_history_with_a_held_number_saves_refuses_and_takes_the_code(tmp_path):
    """The next fit and an unrelated edit name the restraint.  The code goes in by an edit, and once a fit has
    used it the log reloads without a note."""
    log = tmp_path / "history.jsonl"
    shutil.copy(FIXTURE / "history.jsonl", log)
    _, data = _pattern(o3=True)
    tree, _ = _load(log)
    ref = rx.Refinement.from_node(tree, tree.head)
    with pytest.raises(ValueError, match="'3_555' or '5_555'"):
        ref.fit(data, plan=PLAN)
    new = ref.structure.model_copy(deep=True)
    new.phases[0].atoms[1].biso.value = 0.6
    with pytest.raises(ValueError, match="'3_555' or '5_555'"):
        ref.edit(structure=new)
    new.phases[0].restraints[8].symmetry_j = "5_555"
    ref.edit(structure=new)
    tree, notes = _load(log)                 # the last fit still stands on the old number
    assert _codes(tree.nodes[tree.head].state.structure)[8] == ["5_555"] and len(notes) == 1
    ref.fit(data, plan=PLAN)
    tree, notes = _load(log)
    assert _codes(tree.nodes[tree.head].state.structure)[8] == ["5_555"] and notes == []
    assert _codes(tree.nodes["n0005"].state.structure)[8] == ["3_555|5_555"]


def test_a_refit_from_the_file_holds_the_old_contacts(tmp_path):
    """The step whose next fit 1.14.0 got wrong, fitted here: every restraint reads what it read before the landing."""
    tree, _ = _load()
    state = tree.nodes["n0002"].state
    _, data = _pattern(o3=True)
    result = rx.Refinement(state.structure, state.instrument, history=False).fit(data, plan=PLAN)
    _save_picture(result, "restraint_image_stored_refit.png")
    # the two stops differ by at most 0.005 (Å or °) here, and the wrong image is 1.8 Å off
    assert [r.computed for r in result.restraints.rows] == pytest.approx(EXPECTED["n0001"]["computed"], abs=0.1)
    assert result.statistics.rwp < 0.002 < EXPECTED["n0003"]["rwp"]


# ---- a saved fit that already held the wrong contact ----------------------------------------------------------------
def _saved(tmp_path, keep=("n0000", "n0001", "n0002", "n0003"), schema=None, change=None):
    """The fixture's log cut to the steps ``keep``, each on the one before, and the notes on what its fits restrained.

    ``schema`` restamps every step, and ``change(nodes)`` edits them first, or adds to them."""
    lines = [json.loads(x) for x in (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    nodes = {x["node"]["id"]: x["node"] for x in lines if x["record"] == "node" and x["node"]["id"] in keep}
    for was, node in zip([None, *keep], nodes.values(), strict=False):
        node["parents"] = [was] if was else []
        if schema:
            node["schema_version"] = schema
    if schema:
        lines[0]["header"]["schema_version"] = schema
    if change:
        change(nodes)
    log = tmp_path / "history.jsonl"
    log.write_text("".join(json.dumps(x) + "\n" for x in (
        lines[0], *({"record": "node", "node": node} for node in nodes.values()))), encoding="utf-8")
    notes = []
    return RefinementTree.load(log, diagnostics=notes), [d for d in notes if d.code == OTHER]


OTHER = "HISTORY_OTHER_IMAGE_RESTRAINED"


@pytest.mark.parametrize("keep, last", [
    (("n0000", "n0001", "n0002", "n0003"), "n0003"),
    (("n0000", "n0001", "n0002", "n0003", "n0004"), "n0003"),            # an edit since keeps the coordinates
    (("n0000", "n0001", "n0002", "n0003", "n0004", "n0005"), "n0003"),   # and so does a fit that then moved nothing
])
def test_a_saved_fit_that_restrained_another_contact_is_named(tmp_path, keep, last):
    """1.14.0's second fit pulled the pair at 3.891 Å to a target written for the pair at 2.122 Å.  The note gives both
    codes, both lengths at the saved coordinates, and the step whose coordinates came before the first such fit."""
    tree, notes = _saved(tmp_path, keep)
    note = next(d for d in notes if "restraint 0 of" in d.message)
    assert note.level == "warning" and note.where == ["phases.0.atoms.Mn", "phases.0.atoms.O1"]
    xyz = _xyz(tree.nodes[last].state.structure)
    meant, ran = (_measure([xyz["Mn"], _place(xyz["O1"], c)]) for c in ("2_555", "3_555"))
    assert ran == pytest.approx(EXPECTED[last]["computed"][0], abs=1e-9) and abs(meant - ran) > 0.1
    assert f"2_555, now {meant:.3f} Å" in note.message and f"{last} restrained 3_555, now {ran:.3f} Å" in note.message
    assert "target is 2.122 Å" in note.message and "may have" not in note.message
    assert "n0002" in note.suggestion and "n0003" not in note.suggestion


def test_every_row_the_saved_fit_counted_differently_is_named_and_no_other(tmp_path):
    """Held to 1.14.0's own report of that fit: a row is named where the contact it was written for has another value."""
    tree, notes = _saved(tmp_path)
    structure = tree.nodes["n0003"].state.structure
    xyz, rows = _xyz(structure), structure.phases[0].restraints
    moved = {k for k, at in PRINTED.items()
             if abs(_contact(rows[k], xyz) - EXPECTED["n0003"]["computed"][at]) > 1e-3}
    said = {k for k in range(len(rows)) if any(f"restraint {k} of" in d.message for d in notes)}
    # a tether and an anti-bump row pull only past their distance, and restraint 4 is the planarity
    def pulls(k):
        r, d = rows[k], (_contact(rows[k], xyz), EXPECTED["n0003"]["computed"][PRINTED[k]])
        if hasattr(r, "max_distance"):
            return max(d) > r.max_distance
        return min(d) < r.min_distance if hasattr(r, "min_distance") else True
    assert said - {4} == {k for k in moved if pulls(k)} and 0 in said


def test_going_back_to_the_step_named_puts_the_contact_right(tmp_path):
    """The way out is followed: a fit from that step lands on the pair the restraint was written for, and the log then
    opens with no note.  One from the saved coordinates stops in another minimum, so the note does not send there."""
    tree, notes = _saved(tmp_path)
    assert "n0002" in notes[0].suggestion
    _, data = _pattern(o3=True)
    there = rx.Refinement.from_node(tree, "n0002").fit(data, plan=PLAN)
    _save_picture(there, "restraint_image_back_from_the_step_named.png")
    assert there.restraints.rows[0].computed == pytest.approx(2.122, abs=5e-3) and there.statistics.rwp < 0.002
    again = []
    RefinementTree.load(tmp_path / "history.jsonl", diagnostics=again)
    assert not [d for d in again if d.code == OTHER]
    stayed = rx.Refinement.from_node(tree, "n0003").fit(data, plan=PLAN)
    _save_picture(stayed, "restraint_image_from_the_saved_coordinates.png")
    assert stayed.statistics.rwp > 0.4


def test_a_fit_that_counted_the_old_list_is_not_named(tmp_path):
    assert _saved(tmp_path, ("n0000", "n0001"))[1] == []           # the fit that landed O1
    assert _saved(tmp_path, ("n0000", "n0001", "n0002"))[1] == []  # and an edit after it


def _site_stands(nodes):
    """Step n0002 restates nothing, so O1 stands as the fit left it."""
    nodes["n0002"]["state"] = json.loads(json.dumps(nodes["n0001"]["state"]))


@pytest.mark.parametrize("schema, change, named", [
    ("0.63", _site_stands, True),      # each call counted its own list
    ("0.64", _site_stands, False),     # 1.15 kept the list while the site stood
    ("0.64", None, True),              # and counted afresh once the occupancy was restated
])
def test_the_list_a_fit_counted_is_its_releases(tmp_path, schema, change, named):
    _, notes = _saved(tmp_path, schema=schema, change=change)
    assert any("restraint 0 of" in d.message for d in notes) == named
    assert all("may have" not in d.message for d in notes)


def _notes_of(nodes, step, **notes):
    nodes[step]["notes"] = {**nodes[step].get("notes", {}), **notes}


def _accepted(nodes):
    _notes_of(nodes, "n0001", refit_key="0" * 32)


def _within_a_plan(nodes):
    nodes["n0001"]["action"]["ftol"] = 1e-6


def _then_the_closing_stage(nodes):
    nodes["n0003"]["action"].update(name="closing", window_area_tol=1e-3)


def _after_the_closing_stage(nodes):
    nodes["n0001"]["action"].update(name="closing", window_area_tol=1e-3)


def _each_run_alone(nodes):
    """As 1.12 recorded every ``run_stage``."""
    for step in ("n0001", "n0003"):
        nodes[step]["action"]["window_area_tol"] = 1e-3


def _to_its_own_tolerance(nodes):
    nodes["n0001"]["action"]["ftol"] = 1e-7


@pytest.mark.parametrize("change, schema, said", [
    (None, None, "may have restrained"),               # a ``run_stage``, or a fit that was not accepted
    (_accepted, None, "n0003 restrained"),             # the first call ended there, so the second counted its own list
    (_within_a_plan, None, None),                      # one call of two stages, which kept its list
    (_then_the_closing_stage, None, None),
    (_after_the_closing_stage, "0.61", "n0003 restrained"),   # nothing follows it in a plan
    (_each_run_alone, "0.61", "may have restrained"),
    (_to_its_own_tolerance, None, "may have restrained"),
    (_within_a_plan, "0.60", None),                    # 1.11.0 counted once a call (WP-2052)
    (_within_a_plan, "0.59", "n0003 restrained"),      # before 1.11 each stage counted
])
def test_whether_two_stages_on_end_were_one_call(tmp_path, change, schema, said):
    """Releases 1.11 to 1.14 counted once a call.  A stage with more of its plan to come records the plan's looser
    tolerance, and an accepted answer is noted on the step that holds it."""
    _, notes = _saved(tmp_path, ("n0000", "n0001", "n0003"), schema=schema, change=change)
    assert bool(notes) == (said is not None)
    assert all(said in d.message for d in notes)


def test_the_note_that_ends_a_call_is_read_from_an_annotation_too(tmp_path):
    """Where the release wrote it: a record of its own after the step."""
    _saved(tmp_path, ("n0000", "n0001", "n0003"))
    log = tmp_path / "history.jsonl"
    lines = log.read_text(encoding="utf-8").splitlines(keepends=True)
    lines.insert(3, json.dumps({"record": "annotation", "annotation": {
        "node_id": "n0001", "notes": {"refit_key": "0" * 32}}}) + "\n")
    log.write_text("".join(lines), encoding="utf-8")
    notes = []
    RefinementTree.load(log, diagnostics=notes)
    said = [d for d in notes if d.code == OTHER]
    assert said and all("n0003 restrained" in d.message for d in said)


def _lebail(nodes):
    nodes["n0003"]["state"]["mode"] = "lebail"


def _silenced(nodes):
    nodes["n0003"]["action"]["restraint_weight_scale"] = 0.0


def _weightless(nodes):
    for r in nodes["n0003"]["state"]["structure"]["phases"][0]["restraints"]:
        r["weight"] = 0.0


@pytest.mark.parametrize("change", [_lebail, _silenced, _weightless])
def test_a_fit_that_used_no_restraint_is_not_named(tmp_path, change):
    assert _saved(tmp_path, change=change)[1] == []


ALL = ("n0000", "n0001", "n0002", "n0003", "n0004", "n0005")


def _phase_of(nodes, step):
    return nodes[step]["state"]["structure"]["phases"][0]


def _put_back(nodes):
    old, new = _phase_of(nodes, "n0002"), _phase_of(nodes, "n0004")
    new["atoms"], new["cell"] = old["atoms"], old["cell"]


def test_coordinates_put_back_are_not_named(tmp_path):
    """The step after the fit restates the atoms and the cell the fit started from."""
    assert _saved(tmp_path, ALL[:5])[1] and not _saved(tmp_path, ALL[:5], change=_put_back)[1]


def test_a_contact_set_to_the_one_the_fit_held_is_not_named(tmp_path):
    """The note's other way out, followed: the restraint now asks for what the fit restrained."""
    tree, notes = _saved(tmp_path)
    ref = rx.Refinement.from_node(tree, "n0003")
    meant = ref.structure.model_copy(deep=True)
    rows = list(meant.phases[0].restraints)
    rows[0] = rows[0].model_copy(update={"symmetry_j": "3_555"})
    meant.phases[0].restraints = rows
    ref.edit(structure=meant)
    again = []
    RefinementTree.load(tmp_path / "history.jsonl", diagnostics=again)
    left = [d.message for d in again if d.code == OTHER]
    assert any("restraint 0 of" in d.message for d in notes) and len(left) == len(notes) - 1
    assert not any("restraint 0 of" in m for m in left)


def _nudged(nodes):
    atom = next(a for a in _phase_of(nodes, "n0004")["atoms"] if a["label"] == "O1")
    atom["y"]["value"] += 1e-3


def _cell_typed(nodes):
    _phase_of(nodes, "n0004")["cell"]["a"]["value"] += 1e-3


def _phase_renamed(nodes):
    for step in ALL[4:]:
        _phase_of(nodes, step)["name"] = "renamed"


@pytest.mark.parametrize("change, fit", [(_nudged, "n0005"), (_cell_typed, "n0005"), (_phase_renamed, "n0003")])
def test_a_small_edit_between_two_such_fits_keeps_the_way_back(tmp_path, change, fit):
    """The step between holds what the first of them left, so going back there would start from it."""
    _, notes = _saved(tmp_path, ALL, change=change)
    first = next(d for d in notes if "restraint 0 of" in d.message)
    assert f"{fit} restrained" in first.message and "checkout('n0002')" in first.suggestion


def test_an_edit_since_is_said_and_the_values_are_todays(tmp_path):
    tree, notes = _saved(tmp_path, ALL[:5], change=_nudged)
    note = next(d for d in notes if "restraint 0 of" in d.message)
    xyz = _xyz(tree.nodes["n0004"].state.structure)
    assert "as changed since" in note.message
    assert note.value == pytest.approx(_measure([xyz["Mn"], _place(xyz["O1"], "2_555")]), abs=1e-9)


def test_a_later_fit_that_moved_no_atom_leaves_the_note(tmp_path):
    """The coordinates still stand where the first fit put them, whichever release ran the second."""
    tree, before = _saved(tmp_path)
    _, data = _pattern(o3=True)
    scale = rx.RefinementPlan(stages=[rx.Stage("scale", ["phases.*.scale"])])
    _save_picture(rx.Refinement.from_node(tree, "n0003").fit(data, plan=scale), "restraint_image_later_scale.png")
    again = []
    after = RefinementTree.load(tmp_path / "history.jsonl", diagnostics=again)
    assert len(after.nodes) == 5 and after.nodes[after.head].action.kind == "stage"
    assert [d.message for d in again if d.code == OTHER] == [d.message for d in before]


def test_a_later_fit_that_moved_the_cell_alone_leaves_the_note(tmp_path):
    """The atoms still stand where the wrong contact pulled them, though that fit held every contact it was asked to."""
    tree, before = _saved(tmp_path)
    _, data = _pattern(o3=True)
    cell = rx.RefinementPlan(stages=[rx.Stage("cell", ["phases.*.scale", "phases.*.cell.a"])])
    _save_picture(rx.Refinement.from_node(tree, "n0003").fit(data, plan=cell), "restraint_image_later_cell.png")
    again = []
    after = RefinementTree.load(tmp_path / "history.jsonl", diagnostics=again)
    was, now = (after.nodes[n].state.structure.phases[0] for n in ("n0003", after.head))
    assert was.cell.a.value != now.cell.a.value and was.atoms[1].y.value == now.atoms[1].y.value
    said = [d for d in again if d.code == OTHER]
    assert [d.message.split(" was written")[0] for d in said] == [d.message.split(" was written")[0] for d in before]
    assert all("n0003 restrained" in d.message and "n0002" in d.suggestion for d in said)


def _merged(nodes):
    """A merge that takes its cell from one parent and its atoms from the fit that pulled the wrong contact."""
    good, bad = _phase_of(nodes, "n0002"), _phase_of(nodes, "n0003")
    left, both = _phase_of(nodes, "n0004"), _phase_of(nodes, "n0005")
    left.update(json.loads(json.dumps(good)))
    left["cell"]["a"]["value"] += 1e-3
    both.update(json.loads(json.dumps(bad)))
    both["cell"] = left["cell"]
    nodes["n0004"]["parents"] = ["n0002"]
    nodes["n0005"]["parents"] = ["n0004", "n0003"]
    nodes["n0005"]["action"]["kind"] = "merge"


def test_a_merge_is_followed_to_the_parent_its_atoms_came_from(tmp_path):
    _, notes = _saved(tmp_path, ALL, change=_merged)
    assert any("restraint 0 of" in d.message and "n0003 restrained" in d.message for d in notes)


def _step(nodes, step, parents, kind="edit_model"):
    """A new step holding a copy of its last parent's state."""
    nodes[step] = json.loads(json.dumps(nodes[parents[-1]]))
    nodes[step].update(id=step, parents=parents)
    nodes[step]["action"]["kind"] = kind
    return {a["label"]: a for a in _phase_of(nodes, step)["atoms"]}


def _first(notes):
    return next((d for d in notes if "restraint 0 of" in d.message), None)


@pytest.mark.parametrize("ours", [("Mn", "xyz"), ("O1", "x")])
def test_a_merge_is_followed_to_the_parent_each_coordinate_came_from(tmp_path, ours):
    """One side edited an atom, the other is the fit that pulled the wrong contact, and the merge holds some of each."""
    label, axes = ours

    def merged(nodes):
        left = _step(nodes, "a", ["n0002"])
        both = _step(nodes, "m", ["a", "n0003"], "merge")
        for axis in axes:
            left[label][axis]["value"] += 1e-3
            both[label][axis]["value"] = left[label][axis]["value"]
    named = _first(_saved(tmp_path, ALL[:4], change=merged)[1])
    assert "n0003 restrained" in named.message and "checkout('n0002')" in named.suggestion


def test_an_atom_put_back_before_a_merge_is_not_named(tmp_path):
    """O1 stands where it stood before the fit.  Mn is the other side's, so it says nothing of the fit."""
    def merged(nodes):
        left = _step(nodes, "a", ["n0002"])
        back = _step(nodes, "b", ["n0003"])
        for label, atom in back.items():
            atom.update(json.loads(json.dumps(left[label])))
        _phase_of(nodes, "b")["cell"] = _phase_of(nodes, "a")["cell"]
        left["Mn"]["x"]["value"] += 1e-3
        _step(nodes, "m", ["b", "a"], "merge")
    assert _saved(tmp_path, ALL[:4])[1] and _saved(tmp_path, ALL[:4], change=merged)[1] == []


def test_a_side_with_nothing_left_of_its_fit_does_not_hide_the_other(tmp_path):
    """Both sides fitted the wrong contact.  The first put Mn back afterwards, and the second's O1 still stands."""
    def merged(nodes):
        fit = _step(nodes, "f", ["n0003"], "stage")
        nodes["f"].update(parents=["n0002"], action=json.loads(json.dumps(nodes["n0003"]["action"])))
        fit["Mn"]["x"]["value"] += 1e-3
        back = _step(nodes, "b", ["f"])
        back["Mn"]["x"]["value"] -= 1e-3
        for axis in "xyz":
            back["O1"][axis]["value"] += 1e-3
        for name in ("a", "b", "c", "alpha", "beta", "gamma"):
            _phase_of(nodes, "b")["cell"][name]["value"] += 1e-3
        both = _step(nodes, "m", ["b", "n0003"], "merge")
        both["Mn"]["x"]["value"] = back["Mn"]["x"]["value"] = nodes["n0002"]["state"]["structure"]["phases"][0][
            "atoms"][0]["x"]["value"]
    named = _first(_saved(tmp_path, ALL[:4], change=merged)[1])
    assert "The fit saved as n0003 restrained" in named.message


def test_the_step_to_go_back_to_comes_before_every_fit_still_standing(tmp_path):
    """A wrong fit after a merge moved both atoms.  Behind O1 is an earlier one, so the merge is no step to go back to."""
    def merged(nodes):
        left = _step(nodes, "a", ["n0002"])
        left["Mn"]["x"]["value"] += 1e-3
        _step(nodes, "m", ["a", "n0003"], "merge")["Mn"]["x"]["value"] = left["Mn"]["x"]["value"]
        fit = _step(nodes, "f", ["m"], "stage")
        nodes["f"]["action"] = json.loads(json.dumps(nodes["n0003"]["action"]))
        for label in ("Mn", "O1"):
            fit[label]["y"]["value"] += 1e-4
    named = _first(_saved(tmp_path, ALL[:4], change=merged)[1])
    assert "saved as f " in named.message and "checkout('n0002')" in named.suggestion


def test_a_restraint_on_an_atom_the_phase_lacks_opens(tmp_path):
    tree, before = _saved(tmp_path, ALL[:5])

    def lacking(nodes):
        nodes["n0004"]["schema_version"] = SCHEMA_VERSION
        nodes["n0004"]["state"]["structure"] = tree.nodes["n0004"].state.structure.model_dump(mode="json")
        rows = _phase_of(nodes, "n0004")["restraints"]
        rows.append({key: "gone" if value == "O1" else value for key, value in rows[0].items()})
    opened, notes = _saved(tmp_path, ALL[:5], change=lacking)
    assert len(opened.nodes["n0004"].state.structure.phases[0].restraints) == len(
        tree.nodes["n0004"].state.structure.phases[0].restraints) + 1
    assert len(notes) == len(before) > 0


def test_a_coordinate_on_its_own_limit_opens(tmp_path):
    """O1 stopped beside its axis, on a limit that leaves the axis itself out."""
    def limited(nodes):
        for step in ("n0002", "n0003"):
            for atom in _phase_of(nodes, step)["atoms"]:
                for axis in "xyz":
                    atom[axis].update(min=atom[axis]["value"], max=atom[axis]["value"] + 1e-9)
    assert len(_saved(tmp_path, change=limited)[1]) == len(_saved(tmp_path)[1]) > 0


def test_a_history_of_many_merges_opens(tmp_path):
    def merged(nodes):
        last = "n0003"
        for k in range(400):
            _step(nodes, f"s{k}", [last])
            _step(nodes, f"m{k}", [last, f"s{k}"], "merge")
            last = f"m{k}"
    assert "n0003 restrained" in _first(_saved(tmp_path, ALL[:4], change=merged)[1]).message


def _taken_out(nodes):
    for step in ALL[4:]:
        if step in nodes:
            _phase_of(nodes, step)["restraints"] = []


def test_a_restraint_taken_out_since_is_named_while_its_atoms_stand(tmp_path):
    """Taking the restraint out leaves the atoms where it pulled them.  A fit that then moves them ends the note, as one
    that holds the restraint on the right contact does."""
    before = _saved(tmp_path, ALL[:4])[1]
    tree, notes = _saved(tmp_path, ALL[:5], change=_taken_out)
    assert not tree.nodes["n0004"].state.structure.phases[0].restraints and len(notes) == len(before) > 0
    first = next(d for d in notes if "restraint 0 of" in d.message)
    assert "in n0003 (" in first.message and "A later step took that restraint out or changed it" in first.message
    assert "checkout('n0002')" in first.suggestion and "Refinement.edit" not in first.suggestion
    assert first.where == ["phases.0.atoms.Mn", "phases.0.atoms.O1"]

    def refined(nodes):
        _taken_out(nodes)
        for atom in _phase_of(nodes, "n0005")["atoms"]:
            atom["y"]["value"] += 1e-3
    assert _saved(tmp_path, ALL, change=refined)[1] == []


def test_a_restraint_changed_since_is_not_said_to_be_gone(tmp_path):
    """A new target leaves the head's image unstated, so no row of the head is the fit's.  The atoms still stand."""
    def retargeted(nodes):
        _phase_of(nodes, "n0004")["restraints"][0]["target"] += 0.02
    _, notes = _saved(tmp_path, ALL[:5], change=retargeted)
    named = next(d for d in notes if "restraint 0 of" in d.message)
    assert "took that restraint out or changed it" in named.message


@pytest.mark.parametrize("set_since", [False, True])
def test_a_second_restraint_on_the_pulled_contact_hides_nothing(tmp_path, set_since):
    """The contact the fit wrongly pulled had a restraint of its own.  An edit by this release that takes the first one
    out leaves that one, which nobody set since.  One that sets the first to that contact has followed the note."""
    def beside(nodes, k):
        for step in nodes:
            rows = _phase_of(nodes, step)["restraints"]
            if rows:
                rows.append({**rows[0], "op_index": k, "target": 3.9})

    def codes(tree, step):
        return [r.model_dump(mode="json") for r in tree.nodes[step].state.structure.phases[0].restraints]
    keep = ALL[:5]
    for k in range(8):
        tree, _ = _saved(tmp_path, keep, change=lambda nodes, k=k: beside(nodes, k))
        rows = codes(tree, "n0003")
        if "3_555" in rows[-1].values():
            break
    else:
        pytest.fail("no place in the list is the contact 3_555")

    def first_out(nodes):
        beside(nodes, k)
        nodes["n0004"]["schema_version"] = SCHEMA_VERSION
        nodes["n0004"]["state"]["structure"] = tree.nodes["n0004"].state.structure.model_dump(mode="json")
        _phase_of(nodes, "n0004")["restraints"] = now
    set_to = {key: "3_555" if value == "2_555" else value for key, value in rows[0].items()}
    now = [set_to, rows[-1]] if set_since else rows[-1:]
    opened, notes = _saved(tmp_path, keep, change=first_out)
    assert codes(opened, "n0004") == now
    named = [d for d in notes if "restraint 0 of" in d.message and "in n0003 (" in d.message]
    assert [d.message.count("n0003 restrained 3_555") for d in named] == ([] if set_since else [1])


def test_a_restraint_switched_off_beside_its_twin_hides_nothing(tmp_path):
    """The same bond twice, the first at weight 0: the second pulled, and is the one named."""
    def twice(nodes):
        for step in nodes:
            rows = _phase_of(nodes, step)["restraints"]
            if rows:
                rows.insert(0, {**rows[0], "weight": 0.0})
    before = _saved(tmp_path)[1]
    notes = _saved(tmp_path, change=twice)[1]
    assert len(notes) == len(before) and any("restraint 1 of" in d.message for d in notes)
    assert not any("restraint 0 of" in d.message for d in notes)


def test_a_history_whose_group_resolves_to_none_opens(tmp_path):
    def unknown(nodes):
        for node in nodes.values():
            node["state"]["structure"]["phases"][0]["space_group"] = "Q 9 9 9"
    tree, notes = _saved(tmp_path, change=unknown)
    assert len(tree.nodes) == 4 and notes == []


def test_an_atom_read_at_its_special_position_stays_in_its_cell(tmp_path):
    """O1 is saved at y = -0.086, 4e-5 off its axis: a step onto the axis moves no contact by a cell."""
    from rietx.history.tree import _restraint_reader

    phase = _saved(tmp_path)[0].nodes["n0003"].state.structure.phases[0]
    for r in phase.restraints:
        raw, snapped = (_restraint_reader(phase, 0, snapped=on)(r) for on in (False, True))
        assert [x.computed for x in snapped] == pytest.approx([x.computed for x in raw], abs=0.05)


def test_a_plane_read_from_its_other_side_pulls_alike():
    from types import SimpleNamespace

    from rietx.history.tree import _pull_alike

    def rows(kind, *computed):
        return [SimpleNamespace(kind=kind, computed=c, deviation=c) for c in computed]
    up, down = (0.01, -0.017, 0.004), (-0.01, 0.017, -0.004)
    assert _pull_alike(rows("planarity", *up), rows("planarity", *down))
    assert not _pull_alike(rows("planarity", *up), rows("planarity", -0.01, 0.017, 0.004))
    assert not _pull_alike(rows("torsion", 60.0), rows("torsion", -60.0))
    assert _pull_alike(rows("torsion", 180.0), rows("torsion", -179.99999999999997))


def test_a_row_neither_contact_presses_on_is_not_named(tmp_path):
    """An anti-bump row met at both contacts pulled nothing, and says nothing about the coordinates."""
    def slack(nodes):
        for node in nodes.values():
            for r in node["state"]["structure"]["phases"][0]["restraints"]:
                if "min_distance" in r:
                    r["min_distance"] = 0.5
                if "max_distance" in r:
                    r["max_distance"] = 50.0
    tree, notes = _saved(tmp_path, change=slack)
    one_sided = {k for k, r in enumerate(tree.nodes["n0003"].state.structure.phases[0].restraints)
                 if hasattr(r, "min_distance") or hasattr(r, "max_distance")}
    assert one_sided and not any(f"restraint {k} of" in d.message for k in one_sided for d in notes)


@pytest.mark.parametrize("row, on, limit, named", [
    (1, 0, {"max_distance": 4.3}, True),      # Mn-O1: the contact restrained stood at 4.63 Å and was drawn in to 3.89 Å
    (2, 2, {"min_distance": 5.0}, False),     # O2-O1: it stood at 10.1 Å and was never pushed
])
def test_a_limit_met_at_the_end_is_named_where_it_pulled_at_the_start(tmp_path, row, on, limit, named):
    """Both contacts are within the limit where the fit ended, so only its start tells."""
    def change(nodes):
        for node in nodes.values():
            rows = node["state"]["structure"]["phases"][0]["restraints"]
            if rows:
                rows[row].update({k: rows[on][k] for k in ("atom_i", "atom_j", "op_index", "translation")}, **limit)
    notes = _saved(tmp_path, change=change)[1]
    assert any(f"restraint {row} of" in d.message for d in notes) == named


def test_coordinates_no_fit_moved_are_not_named(tmp_path):
    """The restraint had nothing to pull: the fit held the cell and both atoms."""
    def held(nodes):
        old, new = (nodes[n]["state"]["structure"]["phases"][0] for n in ("n0002", "n0003"))
        new["atoms"], new["cell"] = old["atoms"], old["cell"]
    assert _saved(tmp_path, change=held)[1] == []


# ---- the GUI, and the code of a shift of -5 -------------------------------------------------------------------------
@pytest.mark.parametrize("limits, restraints", [
    ({"phases.0.cell.a": [5.0, None]}, {}),
    ({}, {"phases.0.cell.a": {"target": 9.0, "sigma": 0.1}}),
])
def test_a_limit_or_a_value_restraint_set_in_the_gui_beside_a_named_row_says_which_code_to_set(limits, restraints):
    """Yue's follow-up to #2748: the panel answered with a list of validation errors for every kind of restraint."""
    from rietx.gui.session import GuiError, _apply_param_arms

    tree, (note,) = _load()
    ref = rx.Refinement.from_node(tree, tree.head)
    with pytest.raises(GuiError) as said:
        _apply_param_arms(ref, {}, {}, {}, limits, restraints, {})
    assert "'3_555' or '5_555'" in str(said.value) and "restraint 8" in str(said.value)
    assert "validation error" not in str(said.value)


@pytest.mark.parametrize("shift, code", [((-5, 0, 0), "1_055"), ((-5, 4, -5), "1_090"), ((4, 0, 0), "1_955"),
                                         ((-6, 0, 0), None), ((5, 0, 0), None)])
def test_what_a_code_can_hold_is_written_and_read_alike(shift, code):
    """cif_core gives each axis one digit, 5 plus the shift, so -5 to 4."""
    from rietx import _symcode

    assert _symcode.write(0, shift) == code
    if code:
        assert _symcode.read(code, 1) == (0, shift)


def test_a_stored_shift_of_five_cells_down_has_its_code(tmp_path):
    (codes,), notes = _log_of(tmp_path, [[0]], shift=(-5, 0, 0))
    assert codes == ["1_055"] and notes == []


@pytest.mark.parametrize("shift", [(5, 0, 0), (0, -6, 0)])
def test_the_note_on_a_shift_no_code_holds_gives_both_ends(tmp_path, shift):
    _, (note,) = _log_of(tmp_path, [[0]], shift=shift)
    assert "between -5 and 4" in note.message


# ---- the issue's two directions -------------------------------------------------------------------------------------
#: one worker builds ``world``
WORLD = pytest.mark.xdist_group("restraint-images")


@pytest.fixture(scope="module")
def world():
    return _pattern()


def _save_picture(result, name):
    import matplotlib
    matplotlib.use("Agg")
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    result.plot().savefig(out / name, dpi=110)


@WORLD
def test_a_coded_bond_keeps_its_contact_after_the_atom_lands(world):
    """Issue #2719's script: Mn-O1 at 2.122 Å on both fits, the second after the occupancy is restated and O1 is
    counted by four operations."""
    n, data = world
    bond = BondRestraint(atom_i="Mn", atom_j="O1", target=2.122, sigma=0.001, symmetry_j="2_555")
    ref = rx.Refinement(rx.Structure(phases=[_phase(0.012, 0.5, [bond])]), n, history=False)
    for k in range(2):
        result = ref.fit(data, plan=PLAN)
        assert result.restraints.rows[0].computed == pytest.approx(2.122, abs=5e-4)
        assert result.statistics.rwp == pytest.approx(0.0009, abs=1e-4)
        xyz = _xyz(ref.structure)
        assert _measure([xyz["Mn"], _place(xyz["O1"], "2_555")]) == pytest.approx(2.122, abs=5e-4)
        _save_picture(result, f"restraint_image_fit{k + 1}.png")
        ref.set_values({"phases.0.atoms.O1.occ": 1.0})


@WORLD
def test_anti_bump_rows_built_after_a_landing_measure_the_contacts_they_were_built_for(world):
    """The other direction: the rows are built from the landed structure, and the same refinement still counts O1 by
    eight operations."""
    n, data = world
    ref = rx.Refinement(rx.Structure(phases=[_phase(0.012, 0.5)]), n, history=False)
    ref.fit(data, plan=PLAN)
    phase, xyz = ref.structure.phases[0], _xyz(ref.structure)
    rows = [r for r in anti_bump_restraints(phase, {("Mn", "O"): 3.6}, margin=0.0, sigma=1000.0) if r.atom_j == "O1"]
    built = [_measure([xyz["Mn"], _place(xyz["O1"], r.symmetry_j)]) for r in rows]
    # by hand: every image of O1 on the axis within 3.6 Å of Mn, each once
    images = {tuple(np.round(_place(xyz["O1"], f"{m + 1}_{k}{j}{i}"), 6)) for m in ON_AXIS
              for k in range(4, 7) for j in range(4, 7) for i in range(4, 7)}
    near = sorted(d for d in (_measure([xyz["Mn"], x]) for x in images) if d < 3.6)
    assert sorted(built) == pytest.approx(near, abs=1e-5) and len(near) > 1
    phase.restraints = rows
    kept, fresh = (r.fit(data, plan=PLAN) for r in (
        ref, rx.Refinement(ref.structure.model_copy(deep=True), n, history=False)))
    _save_picture(kept, "restraint_image_antibump_kept.png")
    _save_picture(fresh, "restraint_image_antibump_fresh.png")
    kept, fresh = ([r.computed for r in fit.restraints.rows] for fit in (kept, fresh))
    assert kept == pytest.approx(built, abs=0.02) and fresh == pytest.approx(built, abs=0.02)


# ---- a structure read alone, and what the constructors refuse -------------------------------------------------------
def _old_document(dx, op, translation=(0, 0, 0)):
    doc = json.loads(_phase(dx, 0.5, [BondRestraint(atom_i="Mn", atom_j="O1", target=2.1, sigma=0.1)]).model_dump_json())
    del doc["restraints"][0]["symmetry_j"]
    doc["restraints"][0].update(op_index=op, translation=list(translation))
    return doc


@pytest.mark.parametrize("dx, op, shift, code", [
    (0.012, 1, (0, 0, 0), "2_555"),            # beside the axis: the group's list
    (0.012, 6, (1, -1, 0), "7_645"),
    (0.012, 1, (-5, 4, 0), "2_095"),           # the furthest either way that a code can write
    (0.0, 1, (0, 1, 0), "3_565"),              # exactly on it: the atom's own list
    (0.0, 6, (0, 0, 0), "7_555"),              # past its own list, so the group's
    (3.7e-5, 0, (0, 0, 1), "1_556"),           # landed, and both lists agree
])
def test_a_structure_document_with_numbers_is_read_onto_codes(dx, op, shift, code):
    phase = rx.Phase.model_validate(_old_document(dx, op, shift))
    assert phase.restraints[0].symmetry_j == code


@pytest.mark.parametrize("dx, op, shift, said", [
    (0.012, 1, (5, 0, 0), "has no code"),
    (0.012, 1, (-6, 0, 0), "has no code"),
    (3.7e-5, 1, (5, 0, 0), "has no code"),     # it also fits two images, and neither has a code
    (0.012, 8, (0, 0, 0), "names operation 9"),
])
def test_a_structure_document_that_does_not_name_one_image_is_refused(dx, op, shift, said):
    with pytest.raises(ValueError, match=said):
        rx.Phase.model_validate(_old_document(dx, op, shift))


@pytest.mark.parametrize("op, both, code", [
    (1, "'2_645' or '3_645'", "3_645"), (2, "'3_645' or '5_645'", "5_645"), (3, "'4_645' or '7_645'", "7_645")])
def test_a_structure_saved_alone_opens_on_the_image_release_1_15_fitted_and_warns(op, both, code):
    """O1 landed beside the axis and no history says when the number was written.  Release 1.15.0 run on these three
    files compiled operations 3, 5 and 7 (counted from 1), the atom's own list."""
    assert code == f"{ON_AXIS[op] + 1}_645"
    doc = {"phases": [_old_document(3.7e-5, op, (1, -1, 0))]}
    with pytest.warns(UserWarning) as said:
        structure = rx.Structure.model_validate_json(json.dumps(doc))
    (w,) = said
    first, other = (c.strip("'") for c in both.split(" or "))
    assert f"symmetry_j '{first}' " in str(w.message) and f" or '{other}' " in str(w.message)
    assert f", read as {code!r}" in str(w.message)
    assert Path(w.filename).name == Path(__file__).name
    assert _codes(structure) == [[code]]
    with warnings.catch_warnings():            # saved again, it states its image
        warnings.simplefilter("error")
        again = rx.Structure.model_validate_json(structure.model_dump_json())
    assert _codes(again) == [[code]]


@pytest.mark.parametrize("dx", [0.012, 3.7e-5, 0.0])
def test_a_shift_with_no_operation_saved_alone_opens_on_the_nearest_image_and_warns(dx):
    """Releases up to 1.14 ignored such a shift, so the saved fit held the nearest image; 1.15 refused the file."""
    with pytest.warns(UserWarning, match=r"nearest image [0-9.]+ Å or '1_556' [0-9.]+ Å.*shift of \(0,0,1\) cells names no operation") as said:
        phase = rx.Phase.model_validate(_old_document(dx, None, (0, 0, 1)))
    assert len(said) == 1 and phase.restraints[0].symmetry_j is None


def test_one_warning_names_every_restraint_and_atom_the_file_left_open():
    """The first atom of a torsion is where it is stored, plus its shift, so that one is stated."""
    doc = _old_document(3.7e-5, 1)
    doc["restraints"] += [
        {"atoms": ["Mn", "O1", "O2", "La"], "target_deg": 0.0, "sigma": 1.0, "op_indices": [None, 2, None, None],
         "translations": [[0, 1, 0], [0, 0, 0], [1, 0, 0], [0, 0, 0]]},
        {"atom_i": "Mn", "atom_j": "O2", "target": 2.1, "sigma": 0.1, "op_index": 1, "translation": [0, 0, 0]}]
    with pytest.warns(UserWarning) as said:
        phase = rx.Phase.model_validate(doc)
    (w,) = said
    for text in ("restraint 0 (bond on Mn, O1), target 2.100 Å: symmetry_j '",
                 "restraint 1 (torsion on Mn, O1, O2, La), target 0.0°, each image with the others as read: symmetries[1] '",
                 "symmetries[2] nearest image ", "a stored shift of (1,0,0) cells names no operation"):
        assert text in str(w.message)
    assert "symmetries[0]" not in str(w.message) and "restraint 2" not in str(w.message)
    assert [c for *_, c in restraint_images(phase.restraints[1])] == ["1_565", "5_555"]
    assert phase.restraints[2].symmetry_j == "2_555"


def _lines(document):
    """The warning a structure saved alone opens with, as its first line and one line a restraint."""
    with pytest.warns(UserWarning) as said:
        structure = rx.Structure.model_validate_json(json.dumps(document))
    (w,) = said
    head, *lines = str(w.message).split("\n")
    return structure, head, lines


def _off_plane(points):
    """The largest distance of a point from the plane of best fit, in A."""
    c = np.array([_cart(x) for x in points])
    c -= c.mean(axis=0)
    return float(np.abs(c @ np.linalg.svd(c)[2][-1]).max())


def test_the_warning_gives_the_value_with_each_copy_and_the_target():
    """Step n0002 of the fixture saved alone.  A bond, an angle and a torsion have a target; a tether, an anti-bump
    row and a plane have none, so their values stand alone."""
    structure, head, lines = _lines(STORED["n0002"]["state"]["structure"])
    assert head == ("phase 'toy': the file does not say which symmetry copy of an atom each restraint below means, so "
                    "each is read as shown. Check the values in each line, set another code where a different copy was "
                    "meant, and save the structure again to keep the choice.")
    xyz, rows = _xyz(structure), structure.phases[0].restraints
    bond = _measure([xyz["Mn"], _place(xyz["O1"], "2_555")]), _measure([xyz["Mn"], _place(xyz["O1"], "3_555")])
    assert lines[0] == (f"- restraint 0 (bond on Mn, O1), target 2.122 Å: symmetry_j '2_555' {bond[0]:.3f} Å or "
                        f"'3_555' {bond[1]:.3f} Å, read as '3_555'")
    tether = [_measure([xyz["La"], _place(xyz["O1"], c)]) for c in ("4_565", "7_565")]
    assert lines[1] == (f"- restraint 1 (tether on La, O1): symmetry_j '4_565' {tether[0]:.3f} Å or "
                        f"'7_565' {tether[1]:.3f} Å, read as '7_565'")
    bump = [_measure([xyz["O2"], _place(xyz["O1"], c)]) for c in ("3_566", "5_566")]
    assert lines[2] == (f"- restraint 2 (anti-bump on O2, O1): symmetry_j '3_566' {bump[0]:.3f} Å or "
                        f"'5_566' {bump[1]:.3f} Å, read as '5_566'")
    angle = [_measure([_place(xyz["O1"], c), xyz["Mn"], _place(xyz["O2"], rows[3].symmetry_k)])
             for c in ("2_555", "3_555")]
    assert lines[3] == (f"- restraint 3 (angle on O1, Mn, O2), target 90.0°: symmetry_i '2_555' {angle[0]:.1f}° or "
                        f"'3_555' {angle[1]:.1f}°, read as '3_555'")

    def entries(r, code):
        codes = [r.symmetries[0], code, *r.symmetries[2:]]
        return [_place(xyz[a], c or ".") for a, c in zip(r.atoms, codes, strict=True)]

    flat = [_off_plane(entries(rows[4], c)) for c in ("2_555", "3_555")]
    assert lines[4] == (f"- restraint 4 (planarity on Mn, O1, O2, La), largest distance of an atom from the plane: "
                        f"symmetries[1] '2_555' {flat[0]:.3f} Å or '3_555' {flat[1]:.3f} Å, read as '3_555'")
    turn = [_measure(entries(rows[5], c)) for c in ("2_555", "3_555")]
    assert lines[5] == (f"- restraint 5 (torsion on Mn, O1, La, O2), target 60.0°: symmetries[1] '2_555' "
                        f"{turn[0]:.1f}° or '3_555' {turn[1]:.1f}°, read as '3_555'")
    assert len(lines) == 6


def test_the_warning_keeps_one_line_for_each_of_many_restraints():
    doc = _old_document(3.7e-5, 1)
    doc["restraints"] = [dict(doc["restraints"][0], target=2.0 + k / 100) for k in range(60)]
    _, head, lines = _lines({"phases": [doc]})
    assert len(lines) == 60 and head.count(". ") == 1
    assert [line.split(" (")[0] for line in lines] == [f"- restraint {k}" for k in range(60)]
    assert all(f"target {2.0 + k / 100:.3f} Å" in line and "read as '3_555'" in line for k, line in enumerate(lines))


def test_the_warning_gives_the_value_at_the_nearest_image_and_at_the_moved_atom():
    structure, _, (line,) = _lines({"phases": [_old_document(0.012, None, (0, 0, 1))]})
    xyz = _xyz(structure)
    near = min(_measure([xyz["Mn"], _place(xyz["O1"], f"{n}_{k}{j}{i}")]) for n in range(1, 9)
               for k in range(4, 7) for j in range(4, 7) for i in range(4, 7))
    moved = _measure([xyz["Mn"], _place(xyz["O1"], "1_556")])
    assert line == (f"- restraint 0 (bond on Mn, O1), target 2.100 Å: symmetry_j nearest image {near:.3f} Å or '1_556' "
                    f"{moved:.3f} Å (a stored shift of (0,0,1) cells names no operation, and '1_556' is the atom moved "
                    "by it), read as the nearest image")


def test_a_value_that_is_not_defined_does_not_stop_the_structure_opening():
    """Mn, La and O2 on one line define no torsion, so the line says so and gives no number."""
    doc = _old_document(3.7e-5, 1)
    for a in doc["atoms"]:
        at = {"Mn": 0.1, "La": 0.2, "O2": 0.3}.get(a["label"])
        if at is not None:
            for c in "xyz":
                a[c]["value"] = at
    doc["restraints"] = [{"atoms": ["Mn", "La", "O2", "O1"], "target_deg": 0.0, "sigma": 1.0,
                          "op_indices": [None, None, None, 1], "translations": [[0, 0, 0]] * 4}]
    _, _, (line,) = _lines({"phases": [doc]})
    assert "symmetries[3] '2_555' not measured or '3_555' not measured, read as '3_555'" in line


@pytest.mark.parametrize("cell", [{"beta": 0.0}, {"beta": 180.0}, {"a": 1e5}])
def test_a_cell_too_extreme_to_search_does_not_stop_the_structure_opening(cell):
    """The nearest image of a cell with no volume, or with one axis of 10 um, lies among too many cells to list."""
    doc = _old_document(0.012, None, (0, 0, 1))
    for name, value in cell.items():
        doc["cell"][name]["value"] = value
    _, _, (line,) = _lines({"phases": [doc]})
    assert "symmetry_j nearest image not measured or '1_556' " in line


def test_an_angle_with_an_arm_of_no_length_is_not_measured():
    """O2 sits on the Mn vertex, so no copy of O1 makes an angle."""
    doc = _old_document(3.7e-5, 1)
    atoms = {a["label"]: a for a in doc["atoms"]}
    for c in "xyz":
        atoms["O2"][c]["value"] = atoms["Mn"][c]["value"]
    doc["restraints"] = [{"atom_i": "O1", "atom_j": "Mn", "atom_k": "O2", "target_deg": 90.0, "sigma": 1.0,
                          "op_index_i": 1, "translation_i": [0, 0, 0], "op_index_k": 0, "translation_k": [0, 0, 0]}]
    _, _, (line,) = _lines({"phases": [doc]})
    assert "symmetry_i '2_555' not measured or '3_555' not measured, read as '3_555'" in line


@pytest.mark.parametrize("value, said", [(-179.99, "180.0°"), (180.0, "180.0°"), (-0.01, "0.0°"), (-179.9, "-179.9°")])
def test_an_angle_in_the_warning_keeps_to_the_range_a_torsion_is_reported_in(value, said):
    assert _said(value, "°", 1) == said


def test_the_warning_says_why_nothing_is_measured_where_the_group_resolves_to_none():
    doc = _old_document(3.7e-5, None, (0, 0, 1))
    doc["space_group"] = "no such group"
    with pytest.warns(UserWarning) as said:
        rx.Phase.model_validate(doc)
    assert "nothing measured, since the space group does not resolve" in str(said[0].message)


def test_an_op_index_is_refused_with_the_code_to_write():
    with pytest.raises(ValueError, match="symmetry_j='2_655'"):
        BondRestraint(atom_i="Mn", atom_j="O1", target=2.1, sigma=0.1, op_index=1, translation=(1, 0, 0))
    with pytest.raises(ValueError, match="symmetry_i='4_555'"):
        AngleRestraint(atom_i="Mn", atom_j="O1", atom_k="O2", target_deg=90.0, sigma=1.0, op_index_i=3)
    with pytest.raises(ValueError, match=r"symmetries=\['1_555', '3_565', None, None\]"):
        TorsionRestraint(atoms=["Mn", "O1", "O2", "La"], target_deg=0.0, sigma=1.0,
                         op_indices=[0, 2, None, None], translations=[(0, 0, 0), (0, 1, 0), (0, 0, 0), (0, 0, 0)])


def test_a_code_beside_an_atom_is_told_where_it_goes():
    """The pair GeometryRequest takes.  Only the second atom of a bond and the arms of an angle carry an image, so a
    code on another atom is not sent to the wrong one."""
    bond = {"target": 2.1, "sigma": 0.1}
    with pytest.raises(ValueError, match="atom_j='O1' and symmetry_j='2_555'"):
        BondRestraint(atom_i="Mn", atom_j=("O1", "2_555"), **bond)
    with pytest.raises(ValueError, match="atom_i is taken where it is stored") as said:
        BondRestraint(atom_i=("Mn", "2_555"), atom_j="La", **bond)
    assert "atom_i='La', atom_j='Mn', symmetry_j='2_555'" in str(said.value)
    BondRestraint(atom_i="La", atom_j="Mn", symmetry_j="2_555", **bond)
    with pytest.raises(ValueError, match="atom_j is taken where it is stored") as said:
        AngleRestraint(atom_i="Mn", atom_j=("O1", "2_555"), atom_k="La", target_deg=90.0, sigma=1.0)
    assert "symmetry_j" not in str(said.value)
    with pytest.raises(ValueError, match=r"atoms\[1\]='O1' and symmetries\[1\]='2_555'"):
        TorsionRestraint(atoms=["Mn", ("O1", "2_555"), "O2", "La"], target_deg=0.0, sigma=1.0)


def test_one_edit_is_told_every_code_it_has_to_set(tmp_path):
    """Two unsettled rows: an edit that sets one is refused naming the other, and one that sets both is taken."""
    _log_of(tmp_path, [[0, 1, 2, 3], [0, 1, 2]])
    tree, notes = _load(tmp_path / "history.jsonl")
    assert len(notes) == 2 and all("in one edit" in d.suggestion for d in notes)
    ref = rx.Refinement.from_node(tree, tree.head)
    new = ref.structure.model_copy(deep=True)
    with pytest.raises(ValueError, match=r"(?s)restraint 1 .*'2_555' or '3_555'.*restraint 2 .*'3_555' or '5_555'"):
        ref.edit(structure=new)
    new.phases[0].restraints[1].symmetry_j = "2_555"
    with pytest.raises(ValueError, match="restraint 2 ") as said:
        ref.edit(structure=new)
    assert "names its atoms" not in str(said.value)
    new.phases[0].restraints[2].symmetry_j = "3_555"
    ref.edit(structure=new)
    assert _codes(ref.structure) == [["1_555"], ["2_555"], ["3_555"]]


@pytest.mark.parametrize("ip", [0, 1])
def test_the_note_names_the_call_that_measures_each_candidate(tmp_path, ip):
    """geometry() lists each contact once, so it need not print a candidate; the request form measures any code.  It
    is asked of the phase the note names: a phase with the same labels can stand in front of it."""
    lines = [json.loads(x) for x in (FIXTURE / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    for record in lines:
        if ip and record["record"] == "node":
            phases = record["node"]["state"]["structure"]["phases"]
            other = json.loads(json.dumps({**phases[0], "name": "other", "restraints": []}))
            other["atoms"][0]["x"]["value"] += 0.1
            phases.insert(0, other)
    path = tmp_path / "history.jsonl"
    path.write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    tree, (note,) = _load(path)
    assert note.where == [f"phases.{ip}.atoms.Mn", f"phases.{ip}.atoms.O1"]
    asked = f'geometry({{"phase_index": {ip}, "distances": [["Mn", ["O1", "3_555"]], ["Mn", ["O1", "5_555"]]]}})'
    assert asked in note.suggestion
    rows = rx.Refinement.from_node(tree, tree.head).geometry(json.loads(asked[9:-1])).distances
    assert [r.symmetry_2 for r in rows] == ["3_555", "5_555"]
    xyz = {a.label: np.array([a.x.value, a.y.value, a.z.value])
           for a in tree.nodes[tree.head].state.structure.phases[ip].atoms}
    assert [r.distance for r in rows] == pytest.approx(
        [_measure([xyz["Mn"], _place(xyz["O1"], c)]) for c in ("3_555", "5_555")], abs=1e-9)
    assert [r.distance for r in rows] == pytest.approx([3.891, 3.266], abs=1e-3)


def test_a_site_is_split_once_however_many_restraints_and_steps_name_it(monkeypatch):
    """The reader asks for a site's operations per restraint and per step, and the answer depends on the group and the
    coordinates alone: 100 steps of 288 anti-bump rows took 11-14 s to open where it was worked out each time."""
    from rietx.crystallography import stored_images

    asked = []
    orbit = stored_images.site_orbit
    monkeypatch.setattr(stored_images, "site_orbit", lambda group, x: asked.append(tuple(x)) or orbit(group, x))
    stored_images._split_at.cache_clear()
    _load()
    assert asked and len(asked) == len(set(asked))


@pytest.mark.parametrize("code", ["2", "0_555", "2_55", "x_555", "9_555", "2_555|3_555", "", "\u00b2_555"])
def test_a_code_that_names_no_image_is_refused(code):
    with pytest.raises(ValueError, match="symmetry code|could mean"):
        _phase(0.0, 1.0, [BondRestraint(atom_i="Mn", atom_j="O1", target=2.1, sigma=0.1, symmetry_j=code)])


@WORLD
def test_the_code_the_geometry_table_prints_goes_into_a_restraint(world):
    """Yue's ruling: a user copies it from the table.  The restraint then measures the distance in that row."""
    n, _ = world
    structure = rx.Structure(phases=[_phase(0.0, 1.0)])
    rows = rx.Refinement(structure, n, history=False).geometry().distances
    row = next(r for r in rows if r.symmetry_1 == "." != r.symmetry_2 and "O1" == r.atom_2)
    r = BondRestraint(atom_i=row.atom_1, atom_j=row.atom_2, target=2.0, sigma=0.1, symmetry_j=row.symmetry_2)
    assert _contact(r, _xyz(structure)) == pytest.approx(row.distance, abs=1e-9)


def test_dot_is_the_atom_as_stored_in_a_group_that_does_not_list_the_identity_first():
    from rietx.crystallography.symmetry import resolve_group
    from rietx.model.geometry import _symmetry_code, _symop_table, place_code

    symops = _symop_table(resolve_group("P -1", ["-x,-y,-z", "x,y,z"]))
    assert [_symmetry_code(symops, k, np.zeros(3)) for k in (0, 1)] == ["1_555", "."]
    x = np.array([0.1, 0.2, 0.3])
    for code, want in (("1_555", -x), ("2_555", x), (".", x)):
        r, t, m = place_code(code, symops, "P -1")
        assert r @ x + t + m == pytest.approx(want)


@pytest.mark.parametrize("row, said", [
    ({"atom_i": "Mn", "atom_j": "O1", "target": 2.1, "sigma": 0.1, "op_index_i": 2}, "op_index_i"),
    ({"atom_i": "Mn", "atom_j": "O1", "target": 2.1, "sigma": 0.1, "op_index_k": 2}, "op_index_k"),
    ({"atom_i": "Mn", "atom_j": "O1", "atom_k": "O2", "target_deg": 90.0, "sigma": 1.0, "op_index": 2}, "op_index"),
    ({"path": "atoms.O1.occ", "target": 1.0, "sigma": 0.1, "op_index": 3}, "op_index"),
])
def test_an_old_field_of_another_kind_of_restraint_is_refused(row, said):
    """No release wrote one, so a document that holds one is not read as though it named an image or none."""
    doc = _old_document(0.012, 1)
    doc["restraints"] = [row]
    with pytest.raises(ValueError, match=f"has no field {said!r}"):
        rx.Phase.model_validate(doc)


@pytest.mark.parametrize("kind, target", [(PlanarityRestraint, {}), (TorsionRestraint, {"target_deg": 0.0})])
@pytest.mark.parametrize("atoms", [{}, {"atoms": None}])
def test_old_images_on_no_atom_list_are_refused_as_the_rest_are(kind, target, atoms):
    with pytest.raises(ValueError, match="op_indices no longer names an image; give its CIF symmetry code as symm"):
        kind(sigma=0.1, op_indices=[0, 1, 2, 3], **atoms, **target)


def test_the_two_codes_of_an_unsettled_angle_are_set_one_after_the_other():
    doc = json.loads(_phase(3.7e-5, 0.5, [AngleRestraint(
        atom_i="O1", atom_j="Mn", atom_k="O1", target_deg=90.0, sigma=1.0)]).model_dump_json())
    doc["restraints"][0].update(symmetry_i="2_555|3_555", symmetry_k="3_555|5_555")
    phase = rx.Phase.model_validate(doc, context=STORED_DOCUMENT)
    row = phase.restraints[0]
    row.symmetry_i = "2_555"
    with pytest.raises(ValueError, match="symmetry_k: a stored number could mean"):
        row.symmetry_k = "3_555|5_555"
    row.symmetry_k = "3_555"
    assert (row.symmetry_i, row.symmetry_k) == ("2_555", "3_555")
