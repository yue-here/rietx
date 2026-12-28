"""WP-2418: a disordered rigid body that a fit lands on a symmetry element.

The toy is ``test_site_multiplicity_kept``'s (Pnma, neutrons at 1.5 Å), its O1
replaced by a half-occupied two-atom body near the mirror at y = 1/4.  Either
one atom ends on the mirror with the body's origin off it, or the origin, the
midpoint, ends there with the atoms off it.  ``fit`` raised in the first case
with its answer in hand.  In the second the next call gave the body the
mirror's freedoms, 4 free parameters for the fit's 6.
"""
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.bodies import body_from_atoms
from rietx.crystallography.structure_factor import phase_orbit_split
from rietx.crystallography.twins import body_sites_kept, keep_body_sites, recount_bodies
from rietx.history.tree import RefinementTree
from rietx.params.vector import ParameterTable
from rietx.refine import replay
from rietx.schemas.structure import Phase, RigidBody
from rietx.sequential import SequentialRefinement
from tests.test_rigid_body import _save_fit_png
from tests.test_site_multiplicity_kept import GRID, HOLD, P, _instrument, _loaded, _toy

BODY = "phases.0.rigid_bodies.0"
POSE = ["phases.*.scale", "phases.*.rigid_bodies.*.origin.dof.*",
        "phases.*.rigid_bodies.*.rotation.*"]
PLAN = rx.RefinementPlan([rx.Stage("pose", POSE, max_iter=200)])
AGAIN = rx.Stage("again", POSE, max_iter=200)


def _structure(o1, x, occ=0.5, origin=None, body=True, group="P n m a") -> rx.Structure:
    phase = _toy(0.25)
    phase.atoms = [a for a in phase.atoms if a.label != "O1"] + [
        rx.Atom(label=lab, species=sp, x=P(value=at[0]), y=P(value=at[1]), z=P(value=at[2]),
                occ=P(value=w), biso=P(value=0.6), disorder_group="-1" if body else None)
        for lab, sp, at, w in (("O1", "O", o1, occ), ("X", "C", x, 0.5))]
    phase = Phase.model_validate(phase.model_dump())
    if body:
        phase.rigid_bodies = [body_from_atoms(phase, ["O1", "X"], "pair", origin=origin)]
    return rx.Structure(phases=[phase])


def _on_atom(d=0.012, **kw):
    """The atom O1 ``d`` off the mirror, and the origin on X, 0.1 further."""
    return _structure((0.49, 0.25 + d, 0.07), (0.60, 0.35 + d, 0.20), origin="X", **kw)


def _on_origin(d=0.012, tilt=0.05, **kw):
    """The midpoint ``d`` off the mirror, and an atom ``tilt`` either side of it."""
    return _structure((0.44, 0.25 + d + tilt, 0.02), (0.56, 0.25 + d - tilt, 0.14), **kw)


def _pattern(structure) -> rx.PatternData:
    y = rx.Refinement(structure, _instrument(), history=False).predict(GRID)
    return rx.PatternData(two_theta=GRID.tolist(), intensity=np.asarray(y).tolist())


CASES = {"atom": (_on_atom, lambda: _on_atom(0.0, occ=1.0, body=False),
                  lambda: _on_atom(0.003, body=False)),
         "origin": (_on_origin, lambda: _on_origin(0.0, body=False),
                    lambda: _on_origin(0.002, 0.055, body=False))}


@pytest.fixture(scope="module", params=CASES)
def case(request):
    """(start, pattern it lands on, pattern whose body has moved on, which)."""
    start, landed, moved = CASES[request.param]
    return start, _pattern(landed()), _pattern(moved()), request.param


def _off_mirror(structure, which) -> float:
    phase = structure.phases[0]
    site = phase.rigid_bodies[0].origin if which == "origin" else next(
        a for a in phase.atoms if a.label == "O1")
    return abs(site.y.value - 0.25)


def _rwp(res) -> float:
    return res.statistics.rwp


@pytest.mark.parametrize("call", ["fit", "run_stage"])
def test_a_landed_body_goes_on_as_its_fit_built_it(case, tmp_path, call):
    start, data, moved, which = case
    log = tmp_path / "h.jsonl"
    ref = rx.Refinement(start(), _instrument(), history=log)
    res = ref.fit(data, plan=PLAN) if call == "fit" else ref.run_stage(data, AGAIN)
    assert _off_mirror(ref.structure, which) < 5e-5              # the premise
    assert _rwp(res) < 2e-3
    _save_fit_png(res, f"landed_body_{which}_{call}")
    said = [d for d in res.diagnostics if d.code == "SITE_MULTIPLICITY_KEPT"]
    assert [d.where for d in said] == ([["phases.0.atoms.O1"]] if which == "atom" else [])
    if said:
        assert "Rigid body 'pair' places this atom" in said[0].message
        assert "a new Refinement refuses it there" in said[0].message
        assert "body_from_atoms(..., origin='O1')" in said[0].suggestion
    ref.report()
    dofs = {r.path for r in ref.parameters() if r.path.startswith(BODY) and (
        ".dof." in r.path or ".rotation." in r.path)}
    assert len(dofs) == 5
    # every call after it starts at the answer, with the fit's freedoms
    at, node = _rwp(res), res.node_id
    free = res.statistics.n_free_parameters
    assert free == 6
    held = ref.run_stage(data, HOLD)
    assert (_rwp(held), held.statistics.n_free_parameters) == (
        pytest.approx(at, rel=1e-9), free)
    for tree in (ref.history, RefinementTree.load(log)):
        drawn = replay(tree, node, data)
        assert _rwp(drawn) == pytest.approx(at, rel=1e-12)
        assert drawn.statistics.n_free_parameters == free
    ref.checkout(node)
    ref.edit(structure=rx.Structure.model_validate_json(ref.structure.model_dump_json()))
    for back in (ref, rx.Refinement.from_node(_loaded(log), node)):
        again = back.run_stage(data, HOLD)
        assert _rwp(again) == pytest.approx(at, rel=1e-9)
        assert again.statistics.n_free_parameters == free
        # and the body can leave: a body stated 1.5e-4 off the mirror agrees
        near = rx.Refinement(start(1.5e-4), _instrument(), history=False)
        assert _rwp(back.run_stage(moved, AGAIN)) == pytest.approx(
            _rwp(near.run_stage(moved, AGAIN)), rel=2e-2)
        assert _off_mirror(back.structure, which) > 1e-4


def test_a_body_stated_there_is_read_as_before(case):
    """The refusal and the mirror's freedoms are what a caller's statement gets."""
    start, data, _, which = case
    ref = rx.Refinement(start(), _instrument())
    ref.fit(data, plan=PLAN)
    for stated in (ref.fitted_structure,
                   rx.Structure.model_validate_json(ref.structure.model_dump_json())):
        new = rx.Refinement(stated, _instrument())
        if which == "atom":
            with pytest.raises(ValueError, match="RIGID_BODY_NOT_INVARIANT"):
                new.parameters()
        else:
            assert sum(r.path.startswith(BODY) and (".dof." in r.path or ".rotation." in r.path)
                       for r in new.parameters()) == 3
    if which == "atom":     # one whole atom there would be counted again after a turn
        restated = ref.structure.model_copy(deep=True)
        next(a for a in restated.phases[0].atoms if a.label == "O1").occ.value = 1.0
        with pytest.raises(ValueError, match="RIGID_BODY_NOT_INVARIANT"):
            ref.edit(structure=restated)


def test_a_joint_fit_and_its_next_call_keep_the_body(case):
    start, data, _, which = case
    joint = rx.JointRefinement(start(), [_instrument(), _instrument()])
    res = joint.fit([data] * 2, plan=PLAN)
    joint.report(0)
    assert _off_mirror(joint.fitted_structures[0], which) < 5e-5
    again = joint.fit([data] * 2, plan=PLAN)
    assert _rwp(again) == pytest.approx(_rwp(res), rel=1e-6)
    assert again.statistics.n_free_parameters == res.statistics.n_free_parameters


def test_a_new_joint_fit_reads_a_landed_body_as_stated(case):
    """``fitted_structures`` hold the fit's marks, and a new object counts the
    sites afresh: with the atom on the mirror it took half its scattering, and
    converged at Rwp 0.065 for the fit's 0.00095."""
    start, data, _, which = case
    pair = [_instrument(), _instrument()]
    joint = rx.JointRefinement(start(), pair)
    joint.fit([data] * 2, plan=PLAN)
    fitted = joint.fitted_structures[0]
    if which == "atom":
        with pytest.raises(ValueError, match="RIGID_BODY_NOT_INVARIANT"):
            rx.JointRefinement(fitted, pair)
    else:
        assert sum(r.path.startswith(BODY) and (".dof." in r.path or ".rotation." in r.path)
                   for r in rx.JointRefinement(fitted, pair).parameters()) == 3
    assert body_sites_kept(fitted)      # the caller's object keeps its own


@pytest.mark.parametrize("own", [("origin.dof.1",), ("origin.dof.1", "rotation.*")],
                         ids=["y", "y and the turn"])
def test_a_saved_fit_of_some_freedoms_keeps_them_all(tmp_path, own):
    """y alone lands the origin: no esd names ``dof.2``, and on the mirror
    ``dof.1`` would be z."""
    data = _pattern(_on_origin(0.0, body=False))
    log = tmp_path / "h.jsonl"
    ref = rx.Refinement(_on_origin(), _instrument(), history=log)
    res = ref.fit(data, plan=rx.RefinementPlan([rx.Stage(
        "y", ["phases.*.scale", *(f"phases.*.rigid_bodies.*.{g}" for g in own)],
        max_iter=200)]))
    assert _off_mirror(ref.structure, "origin") < 5e-5
    free = res.statistics.n_free_parameters
    assert replay(RefinementTree.load(log), res.node_id, data
                  ).statistics.n_free_parameters == free
    back = rx.Refinement.from_node(_loaded(log), res.node_id)
    assert len(body_sites_kept(back.structure)) == 1
    assert sum(r.path.startswith(BODY) and (".dof." in r.path or ".rotation." in r.path)
               for r in back.parameters()) == 5
    assert back.run_stage(data, HOLD).statistics.n_free_parameters == free


def test_an_edit_that_brings_in_a_landed_body_states_it(case):
    """From another fit's structure, onto a refinement that has no body."""
    start, data, _, which = case
    ref = rx.Refinement(start(), _instrument())
    ref.fit(data, plan=PLAN)
    other = rx.Refinement(start(body=False), _instrument())
    if which == "atom":
        with pytest.raises(ValueError, match="RIGID_BODY_NOT_INVARIANT"):
            other.edit(structure=ref.fitted_structure)
    else:
        other.edit(structure=ref.fitted_structure)
        assert not body_sites_kept(other.structure)


def test_a_body_whose_atoms_are_counted_afresh_takes_the_elements_freedoms():
    """Origin and atoms all on the mirror, counted as one body there: a tilt
    would take the atoms off, and the next call would count them twice."""
    flat = _on_origin(0.0, 0.0)
    began = ParameterTable(_on_origin(0.012, 0.0), _instrument())
    keep_body_sites(flat, began.body_sites)
    split = [phase_orbit_split(p) for p in _on_origin(0.012, 0.0).phases]
    recount_bodies(flat, split)
    assert body_sites_kept(flat)        # the fit's own count: kept
    recount_bodies(flat, [phase_orbit_split(p) for p in flat.phases])
    assert not body_sites_kept(flat)


def test_a_series_carries_a_landed_body(case):
    """The next pattern moves the body off again, and its own history replays it."""
    start, data, moved, which = case
    patterns = [data, data, moved]
    series = SequentialRefinement(start(), _instrument(), history=True)
    res = series.fit(patterns, plan=PLAN)
    assert [e.rung for e in res.entries] == ["cold", "warm", "warm"]
    assert _rwp(res.entries[1]) == pytest.approx(_rwp(res.entries[0]), rel=1e-6)
    near = rx.Refinement(start(1.5e-4), _instrument(), history=False)
    assert _rwp(res.entries[2]) == pytest.approx(
        _rwp(near.fit(moved, plan=PLAN)), rel=2e-2)
    for entry, tree, d in zip(res.entries, series.trees_, patterns, strict=True):
        drawn = replay(tree, entry.node_id, d)
        assert _rwp(drawn) == pytest.approx(_rwp(entry), rel=1e-9)
        assert drawn.statistics.n_free_parameters == 6
        back = rx.Refinement.from_node(tree, entry.node_id).run_stage(d, HOLD)
        assert _rwp(back) == pytest.approx(_rwp(entry), rel=1e-9)
        assert back.statistics.n_free_parameters == 6


def test_a_body_begun_on_a_mirror_keeps_the_mirrors_freedoms():
    """The start is what is kept, not a general position: an origin declared on
    the mirror that ends on the centre-and-mirror site of C2/m still moves in
    the mirror, x and z, and turns about its normal."""
    def build(x):
        cell = rx.Cell(a=P(value=8.0), b=P(value=7.0), c=P(value=6.0), alpha=P(value=90.0),
                       beta=P(value=105.0), gamma=P(value=90.0))
        phase = rx.Phase(name="m", space_group="C 1 2/m 1", cell=cell, atoms=[
            rx.Atom(label=lab, species="O", occ=P(value=0.5), disorder_group="-1",
                    x=P(value=x + dx), y=P(value=dy), z=P(value=dz))
            for lab, dx, dy, dz in (("A", 0.11, 0.09, 0.05), ("B", -0.07, 0.12, 0.13))])
        phase.rigid_bodies = [RigidBody(name="m", atoms=["A", "B"], template=[(0, 0, 0)] * 2,
                                        origin=dict(x=P(value=x), y=P(value=0.0),
                                                    z=P(value=0.0)))]
        from rietx.crystallography.bodies import _frames
        m = _frames(cell.lengths_angles())[0]
        phase.rigid_bodies[0].template = [tuple(m @ np.array(v)) for v in (
            (0.11, 0.09, 0.05), (-0.07, 0.12, 0.13))]
        return rx.Structure(phases=[phase])

    def dofs(table):
        return [p for p in table._paths if p.startswith(BODY) and (
            ".dof." in p or ".rotation." in p)]

    begun = ParameterTable(build(0.02), _instrument())
    assert len(dofs(begun)) == 3
    landed = build(0.0)
    assert len(dofs(ParameterTable(landed, _instrument()))) == 1
    keep_body_sites(landed, begun.body_sites)
    assert dofs(ParameterTable(landed, _instrument())) == dofs(begun)


@pytest.fixture(scope="module")
def on_a_centre(tmp_path_factory):
    """A fit that ends with a body's origin on a centre, its origin set to vary."""
    def body(d):
        middle, half = np.array([d, d, 0.5 + d]), np.array([0.07, 0.06, 0.05])
        return _structure(tuple(middle + half), tuple(middle - half))

    start = body(0.004)
    origin = start.phases[0].rigid_bodies[0].origin
    for param in (origin.x, origin.y, origin.z):
        param.vary = True
    data = _pattern(body(0.0))
    log = tmp_path_factory.mktemp("centre") / "history.jsonl"
    ref = rx.Refinement(start, _instrument(), history=log)
    res = ref.fit(data, plan=PLAN)
    assert res.statistics.n_free_parameters == 6
    assert ref.structure.phases[0].rigid_bodies[0].origin.x.vary is True
    return ref, res, data, log


def test_a_loaded_history_reads_an_origin_set_to_vary_on_a_centre(on_a_centre):
    ref, res, _, log = on_a_centre
    loaded = RefinementTree.load(log)
    root = loaded.order[0]
    # the file holds no mark, so its step lacks the three DOF rows, which read zero
    said = {p: v for p, v in loaded.diff(root, res.node_id).items() if v[1] is not None}
    assert said == ref.history.diff(root, res.node_id)


def test_the_answer_with_an_origin_set_to_vary_on_a_centre_starts_a_new_fit(on_a_centre):
    """The fit set the flag down there, so the new object is not refused for it."""
    ref, _, data, _ = on_a_centre
    single = rx.Refinement(ref.fitted_structure, _instrument(), history=False)
    assert single.fit(data, plan=PLAN).statistics.n_free_parameters == 3
    joint = rx.JointRefinement(ref.fitted_structure, [_instrument()] * 2)
    joint.fit([data] * 2, plan=PLAN)
    # an occupancy set after the fit states the body there, and is taken too
    ref.set_values({"phases.0.atoms.O1.occ": 0.51})
    assert ref.parameters()
