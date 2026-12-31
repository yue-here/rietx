"""WP-2052 — a fit keeps each site's multiplicity from start to answer (#1088).

The toy is the issue's: Pnma, CW neutrons at 1.5 Å, 10-150° 2θ, noise-free.
The truth has O1 on the mirror at y = 1/4 (4c, 4 positions).  The model writes
it as a split pair, a general atom (8 positions) at occupancy 1/2, the same
density.  The data cannot resolve the split, so the cost is even in the
distance off the mirror and the solver stops on it, far inside the site
tolerance.  Before WP-2052 the next compile counted the site at 4 positions
with the occupancy unchanged: 10 O per cell in place of 12, χ²_red 23 and
O1 Biso -1.6 on noise-free data.
"""
import dataclasses
import shutil
import warnings
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.gui.session import GuiSession
from rietx.history.tree import RefinementTree
from rietx.model.forward import WINDOW_MIN_DEG, compile_model, orbit_split_of
from rietx.params.vector import ParameterTable
from rietx.refine import _multiplicity_kept_diagnostics, replay
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import AnisoU
from rietx.sequential import SequentialRefinement
from rietx.strategy.parameter_interval import _named_here
from rietx.viz.plots import plot_result

P = rx.Parameter
O1 = 2                                    # O1's index in the toy's atom list


def _toy(o1_y: float, occ: float = 1.0, free: bool = False) -> rx.Phase:
    def atom(lab, sp, x, y, z, b, o=1.0, v=False):
        return rx.Atom(label=lab, species=sp, x=P(value=x, vary=v),
                       y=P(value=y, vary=v), z=P(value=z, vary=v),
                       occ=P(value=o), biso=P(value=b))
    return rx.Phase(
        name="toy", space_group="P n m a", scale=P(value=0.016023),
        cell=rx.Cell(a=P(value=5.74), b=P(value=7.69), c=P(value=5.54),
                     alpha=P(value=90.0), beta=P(value=90.0),
                     gamma=P(value=90.0)),
        atoms=[atom("A", "La", 0.05, 0.25, 0.99, 0.4),
               atom("Bs", "Mn", 0.0, 0.0, 0.5, 0.3),
               atom("O1", "O", 0.49, o1_y, 0.07, 0.6, occ, free),
               atom("O2", "O", 0.28, 0.04, 0.72, 0.6)])


def _instrument() -> rx.Instrument:
    instr = rx.Instrument.constant_wavelength_neutron(1.5, fwhm_deg=0.3)
    return instr.model_copy(update={"background": rx.BackgroundChebyshev(
        coefficients=[P(value=200.0)] + [P(value=0.0)] * 3)})


GRID = np.arange(10.0, 150.0, 0.05)
ALL = rx.Stage("all", ["phases.*.scale", "phases.*.atoms.*.dof.*",
                       "phases.*.atoms.*.biso"])


@pytest.fixture(scope="module")
def truth() -> rx.PatternData:
    y = rx.Refinement(rx.Structure(phases=[_toy(0.25)]), _instrument(),
                      history=False).predict(GRID)
    return rx.PatternData(two_theta=GRID.tolist(),
                          intensity=np.asarray(y).tolist())


def _fitted_oxygen(ref: rx.Refinement) -> float:
    """O per cell as the fit's own model counts it: occupancy × images."""
    split = orbit_split_of(ref._model)[0]
    return sum(a.occ.value * len(split[j][0])
               for j, a in enumerate(ref.structure.phases[0].atoms)
               if a.species == "O")


def _split_pair_fit(data, stages):
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=True)]),
                        _instrument(), history=False)
    # declared, not inherited: off by default since WP-2222.  The truth is
    # drawn by ``predict`` on the closing windows, so χ² ≈ 0 needs them too.
    res = ref.fit(data, plan=rx.RefinementPlan(
        stages=stages, closing_window_tol=CLOSING_WINDOW_TOL), telemetry=False)
    return ref, res


def test_a_split_pair_that_lands_on_its_mirror_keeps_its_atoms(truth):
    """One stage, then the closing stage, returns 12 O.

    Reverting the freeze returns 10 O at χ²_red 23 and Biso -1.6 here, so this
    is the test that fails on a revert.
    """
    ref, res = _split_pair_fit(truth, [ALL])
    o1 = ref.structure.phases[0].atoms[O1]
    # the premise: the solver stopped on the mirror, inside the site tolerance
    assert abs(o1.y.value - 0.25) < 5e-5
    assert res.statistics.chi2 < 1e-6
    assert o1.biso.value == pytest.approx(0.6, abs=1e-4)
    assert _fitted_oxygen(ref) == pytest.approx(12.0)
    kept = [d for d in res.diagnostics if d.code == "SITE_MULTIPLICITY_KEPT"]
    assert [d.where for d in kept] == [["phases.0.atoms.O1"]]
    assert kept[0].value == pytest.approx(2.0)      # 0.5 × (8 - 4) atoms
    assert "8 × 0.5 = 4 atoms per cell" in kept[0].message
    assert "4 × 0.5 = 2 atoms per cell" in kept[0].message
    assert "occupancy 1," in kept[0].suggestion

    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(res, path=str(out / "site_multiplicity_kept_fit.png"))
    plot_result(res, path=str(out / "site_multiplicity_kept_low.png"),
                two_theta_limits=(10.0, 40.0))


def test_stage_boundaries_keep_the_split_too(truth):
    """Three declared stages and an occupancy stage: every compile keeps it.

    Before WP-2052 the occupancy stage walked O1's y to -818.75, a coordinate
    whose column the snapped compile had zeroed, and the result read 10 O at
    χ²_red 44.5.
    """
    # one declared slack on every stage: since WP-2317 (R7) a stage a later
    # one refits sizes its windows from what it frees, so each boundary would
    # change the windows and the cost with them (1 382 -> 22 here)
    stages = [dataclasses.replace(s, window_slack_deg=WINDOW_MIN_DEG) for s in (
        rx.Stage("scale", ["phases.*.scale"]),
        rx.Stage("xyz", ["phases.*.scale", "phases.*.atoms.*.dof.*"]),
        ALL,
        rx.Stage("occ", [*ALL.turn_on, "phases.*.atoms.O1.occ"]))]
    ref, res = _split_pair_fit(truth, stages)
    o1 = ref.structure.phases[0].atoms[O1]
    assert abs(o1.y.value - 0.25) < 1e-3          # no walk
    assert o1.occ.value == pytest.approx(0.5, abs=1e-4)
    assert res.statistics.chi2 < 1e-6
    assert _fitted_oxygen(ref) == pytest.approx(12.0, abs=1e-3)
    # each stage starts at the cost the previous one ended at: no compile
    # between them changed the model
    for before, after in zip(res.stages, res.stages[1:]):
        assert after.cost_initial == pytest.approx(before.cost_final,
                                                   rel=1e-3, abs=1.0)


def test_a_joint_fit_keeps_the_split_too(truth):
    """The joint runner decides the split once per pattern, as ``fit`` does."""
    from rietx import JointRefinement

    multi = JointRefinement(
        rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
        [_instrument(), _instrument()])
    # declared, not inherited: off by default since WP-2222
    res = multi.fit([truth, truth], plan=rx.RefinementPlan(
        stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL), telemetry=False)
    o1 = multi.fitted_structures[0].phases[0].atoms[O1]
    assert abs(o1.y.value - 0.25) < 5e-5
    assert res.statistics.chi2 < 1e-6
    kept = [d for d in res.diagnostics if d.code == "SITE_MULTIPLICITY_KEPT"]
    assert [d.where for d in kept] == [["phases.0.atoms.O1"]]
    assert "a later fit of this JointRefinement" in kept[0].message
    # and it does: 0.24 where the pair was counted afresh (WP-2418)
    again = multi.fit([truth, truth], telemetry=False, plan=rx.RefinementPlan(
        stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL))
    assert again.statistics.rwp == pytest.approx(res.statistics.rwp, abs=1e-6)
    # an occupancy stated since is another site
    multi.set_values({"phases.0.atoms.O1.occ": 1.0})
    after = multi.fit([truth, truth], telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("scale", ["phases.*.scale"])],
        closing_window_tol=CLOSING_WINDOW_TOL))
    assert "SITE_MULTIPLICITY_KEPT" not in {d.code for d in after.diagnostics}
    assert after.statistics.rwp < 1e-3


@pytest.mark.parametrize("call", ["fit", "run_stage", "joint"])
def test_an_atom_that_lands_leaves_its_anti_bump_rows_readable(truth, call):
    """The rows name images of the general position, and the closing search for a
    contact no row holds once read them in the mirror's shorter list and raised, with
    the answer in hand.  A code counts the group's list, whatever the position."""
    from rietx import JointRefinement
    from rietx.model.restraints import anti_bump_restraints

    phase = _toy(0.262, occ=0.5, free=None)
    phase.restraints = anti_bump_restraints(phase, {("Mn", "O"): 1.7}, margin=1.0)
    assert max(int(r.symmetry_j.split("_")[0]) for r in phase.restraints
               if r.atom_j == "O1" and r.symmetry_j != ".") > 4
    structure, plan = rx.Structure(phases=[phase]), rx.RefinementPlan(stages=[ALL])
    if call == "joint":
        multi = JointRefinement(structure, [_instrument(), _instrument()])
        results = [multi.fit([truth, truth], plan=plan, telemetry=False)]
    else:
        ref = rx.Refinement(structure, _instrument())
        run = (lambda: ref.fit(truth, plan=plan, telemetry=False)) if call == "fit" else (
            lambda: ref.run_stage(truth, ALL, telemetry=False))
        results = [run()]
        results += [replay(ref.history, results[0].node_id, truth), run()]
    for res in results:
        codes = {d.code for d in res.diagnostics}
        assert "SITE_MULTIPLICITY_KEPT" in codes             # the premise: it landed
        assert "RESTRAINT_PAIRS_STALE" not in codes


def test_a_limit_beside_the_position_does_not_stop_the_closing_search(truth):
    """The search measures the atom on the mirror, past a limit that lies between them."""
    from rietx.model.restraints import anti_bump_restraints

    place = rx.Stage("place", ["phases.*.scale", "phases.*.atoms.O1.dof.*"])
    phase = _toy(0.262, occ=0.5, free=None)
    phase.atoms[2].y.min = 0.25001
    phase.restraints = anti_bump_restraints(phase, {("Mn", "O"): 1.7}, margin=1.0)
    ref = rx.Refinement(rx.Structure(phases=[phase]), _instrument(), history=False)
    res = ref.fit(truth, plan=rx.RefinementPlan(stages=[place]), telemetry=False)
    assert "SITE_MULTIPLICITY_KEPT" in {d.code for d in res.diagnostics}


@pytest.mark.parametrize("call", ["fit", "run_stage", "joint"])
def test_a_body_whose_atom_lands_still_gets_its_contacts_warning(call):
    """The rows inside a turned body are read by their codes, so an atom that lands
    does not hide the warning."""
    from rietx import JointRefinement
    from rietx.crystallography.bodies import add_body
    from rietx.model.restraints import anti_bump_restraints
    from rietx.schemas.structure import BodyTorsion

    def phase(off, twist):
        """A half-occupied chain Z-Y-X-O1, its origin X off the mirror and O1 ``off`` it."""
        host = _toy(0.25)
        host.atoms = [a for a in host.atoms if a.label != "O1"]
        chain = np.array([[1.7, 1.2, 1.0], [1.3, 0.1, 0.4], [0.0, 0.0, 0.0], [-0.6, -1.1, -0.6]])
        origin = np.array([0.49, 0.25 + off, 0.07]) - chain[3] / [5.74, 7.69, 5.54]
        placed = add_body(
            host, "b", ["Z", "Y", "X", "O1"], ["N", "C", "C", "O"], chain, tuple(origin),
            centre=False, occ=0.5,
            torsions=[BodyTorsion(name="t", axis=("X", "Y"), moves=["Z"], angle=twist)])
        for atom in placed.atoms:
            if atom.label in ("Z", "Y", "X", "O1"):
                atom.disorder_group = "-1"
        return rx.Phase.model_validate(placed.model_dump())

    # the data: the same atoms with O1 on the mirror, whole, and no body
    whole = phase(0.0, 25.0)
    whole.rigid_bodies = []
    for atom in whole.atoms:
        atom.disorder_group = None
        if atom.label == "O1":
            atom.occ.value = 1.0
    seen = rx.Refinement(rx.Structure(phases=[whole]), _instrument(), history=False).predict(GRID)
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=np.asarray(seen).tolist())
    start = phase(0.012, 10.0)
    start.restraints = anti_bump_restraints(
        start, {("N", "O"): 3.2, ("C", "O"): 2.0}, margin=2.0, sigma=0.5)
    pose = rx.Stage("pose", ["phases.*.scale", "phases.*.rigid_bodies.*.origin.dof.*",
                             "phases.*.rigid_bodies.*.rotation.*",
                             "phases.*.rigid_bodies.*.torsions.*"], max_iter=300)
    structure, plan = rx.Structure(phases=[start]), rx.RefinementPlan(stages=[pose])
    if call == "joint":
        res = JointRefinement(structure, [_instrument(), _instrument()]).fit(
            [data, data], plan=plan, telemetry=False)
    else:
        ref = rx.Refinement(structure, _instrument(), history=False)
        res = (ref.fit(data, plan=plan, telemetry=False) if call == "fit" else
               ref.run_stage(data, pose, telemetry=False))
    codes = {d.code for d in res.diagnostics}
    assert {"SITE_MULTIPLICITY_KEPT", "RESTRAINT_BODY_CONTACTS_UNCHECKED"} <= codes


def test_rows_rebuilt_as_the_stale_finding_says_hold_the_contacts_they_were_built_for():
    """O1 lands on the axis and keeps its count of 8, and rows rebuilt there are read in
    the group's list by the refit.  As places in the atom's own list of 4 they were read
    in the kept 8, and the contact at 3.353 Å was held at 9.365 Å."""
    from rietx.model.restraints import _metric_g, _phase_symops, anti_bump_restraints

    def phase(dx, y, occ):
        def atom(lab, sp, x, y, z, o=1.0):
            return rx.Atom(label=lab, species=sp, x=P(value=x), y=P(value=y), z=P(value=z),
                           occ=P(value=o), biso=P(value=0.5))
        cell = zip(("a", "b", "c", "alpha", "beta", "gamma"), (9, 6, 7, 90, 105, 90), strict=True)
        return rx.Phase(
            name="toy", space_group="C 1 2/c 1", scale=P(value=0.01),
            cell={k: P(value=v) for k, v in cell},
            atoms=[atom("Mn", "Mn", 0.21, 0.12, 0.31), atom("La", "La", 0.38, 0.62, 0.05),
                   atom("O1", "O", dx, y, 0.25 + dx, occ), atom("O2", "O", 0.30, 0.40, 0.42)])

    seen = rx.Refinement(rx.Structure(phases=[phase(0.0, 0.30, 1.0)]), _instrument(),
                         history=False).predict(GRID)
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=np.asarray(seen).tolist())
    plan = rx.RefinementPlan(stages=[rx.Stage("all", ["phases.*.scale",
                                                      "phases.*.atoms.O1.dof.*"])])
    start, rule = phase(0.012, 0.27, 0.5), {("Mn", "O"): 3.5}
    start.restraints = [r for r in anti_bump_restraints(start, rule, margin=0.0)
                        if r.atom_j == "O1"][-1:]
    ref = rx.Refinement(rx.Structure(phases=[start]), _instrument(), history=False)
    [stale] = [d for d in ref.fit(data, plan=plan, telemetry=False).diagnostics
               if d.code == "RESTRAINT_PAIRS_STALE"]
    assert "rebuild" in stale.suggestion

    at = ref.structure.phases[0]
    at.restraints = [r for r in anti_bump_restraints(at, rule, margin=0.0) if r.atom_j == "O1"]
    symops, g = _phase_symops(at), _metric_g(at.cell.lengths_angles())
    mn, o1 = (np.array([a.x.value, a.y.value, a.z.value]) for a in (at.atoms[0], at.atoms[2]))
    away = []
    for r in at.restraints:
        n, _, klm = r.symmetry_j.replace(".", "1_555").partition("_")
        rot, tran = symops[int(n) - 1]
        away.append(rot @ o1 + tran + [int(c) - 5 for c in klm] - mn)
    meant = [float(np.sqrt(d @ g @ d)) for d in away]
    assert max(meant) == pytest.approx(3.353, abs=1e-3)
    again = ref.fit(data, plan=plan, telemetry=False)
    assert [r.computed for r in again.restraints.rows] == pytest.approx(meant, abs=1e-3)


@pytest.mark.parametrize(("occ", "delta", "o_per_cell"), [
    (0.5, 4e-5, 10), (0.5, 6e-5, 12), (1.0, 4e-5, 12), (1.0, 6e-5, 12)])
def test_a_fresh_compile_decides_from_the_coordinates(truth, occ, delta,
                                                      o_per_cell):
    """``predict()`` outside a fit: the split follows y across the tolerance.

    On a mirror the image moves 2δ, so the effective radius is 5e-5.  At
    occupancy 1/2 the general split is the truth's density, and the split
    jumps there: this is the discontinuity a fit no longer crosses.  At
    occupancy 1 the site would put two atoms at one place, so ``Refinement``
    construction merges it onto the mirror (WP-1991, ``SITE_TWINS_MERGED``,
    within 5e-4) and both offsets read the truth.  Before WP-1991 the 6e-5
    offset counted 16 O.
    """
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.25 + delta, occ=occ)]),
                        _instrument(), history=False)
    y = np.asarray(ref.predict(GRID))
    obs = np.asarray(truth.intensity)
    rwp = float(np.sqrt(np.sum((obs - y) ** 2 / obs) / np.sum(obs)))
    assert (rwp < 1e-4) == (o_per_cell == 12)
    model = compile_model(ref.structure, ref.instrument, truth)
    split = orbit_split_of(model)[0]
    assert sum(a.occ.value * len(split[j][0])
               for j, a in enumerate(ref.structure.phases[0].atoms)
               if a.species == "O") == pytest.approx(o_per_cell)


def test_the_finding_is_silent_when_no_split_changed():
    structure = rx.Structure(phases=[_toy(0.27, occ=0.5)])
    model = compile_model(structure, _instrument(),
                          rx.PatternData(two_theta=GRID.tolist(),
                                         intensity=[1.0] * len(GRID)))
    assert _multiplicity_kept_diagnostics(structure, orbit_split_of(model)) == []


def test_a_split_for_another_structure_is_refused():
    structure = rx.Structure(phases=[_toy(0.27)])
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=[1.0] * len(GRID))
    split = orbit_split_of(compile_model(structure, _instrument(), data))
    with pytest.raises(ValueError, match="orbit split for 2 phases"):
        compile_model(structure, _instrument(), data, orbit_split=split * 2)
    with pytest.raises(ValueError, match="orbit split for 3 atoms"):
        compile_model(structure, _instrument(), data,
                      orbit_split=[split[0][:3]])


def test_a_trial_made_inside_a_call_refits_at_its_split():
    """A profile-interval refit is a trial: it inherits the call's split."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5)]),
                        _instrument(), history=False)
    assert ref._trial(record=False)._orbit_split is None
    assert ref._decide_orbit_split()
    trial = ref._trial(record=False)
    assert [[len(r) for r, _ in p] for p in trial._orbit_split] == \
        [[len(r) for r, _ in p] for p in ref._orbit_split]
    assert not trial._decide_orbit_split()        # it reuses, never re-decides


def test_a_site_that_leaves_its_special_position_gets_its_full_orbit():
    """Kept images are never dropped, and missing ones are never withheld.

    A rigid body's pose can carry an atom off a mirror.  Four images of a
    general position are no structure, so the compile takes the eight the
    coordinates need, as it did before WP-2052, and nothing is reported.
    """
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=[1.0] * len(GRID))
    on = rx.Structure(phases=[_toy(0.25, occ=0.5)])
    off = rx.Structure(phases=[_toy(0.27, occ=0.5)])
    special = orbit_split_of(compile_model(on, _instrument(), data))
    assert len(special[0][O1][0]) == 4
    model = compile_model(off, _instrument(), data, orbit_split=special)
    assert len(orbit_split_of(model)[0][O1][0]) == 8
    assert _multiplicity_kept_diagnostics(off, orbit_split_of(model)) == []


def test_the_one_atom_reading_is_offered_only_where_it_fits():
    """A full general atom stopped on a mirror is 2 atoms at one place.

    Its fitted content is 8 × 1 = 8, and one atom on the 4c position holds 4,
    so the suggestion names that and offers only the split reading.
    """
    split = [[*[(r, t) for r, t in
                orbit_split_of(compile_model(
                    rx.Structure(phases=[_toy(0.27)]), _instrument(),
                    rx.PatternData(two_theta=GRID.tolist(),
                                   intensity=[1.0] * len(GRID))))[0]]]]
    phase = _toy(0.27)
    phase.atoms[O1].y.value = 0.25 + 1e-6      # past the construction gate
    found = _multiplicity_kept_diagnostics(rx.Structure.model_construct(
        phases=[phase]), split)
    assert [d.where for d in found] == [["phases.0.atoms.O1"]]
    assert "occupancy 2" not in found[0].suggestion
    assert "8 atoms per cell" in found[0].suggestion


# ------------------------------------------------ the step in the history
#
# A step stores no orbit split.  The step its fit started from has the atom
# off the mirror, and that is where the count is read (WP-1990).


def _refined_split_pair(data, history=True, occ=0.5, y=0.27,
                        closing=CLOSING_WINDOW_TOL):
    ref = rx.Refinement(rx.Structure(phases=[_toy(y, occ=occ, free=True)]),
                        _instrument(), history=history)
    return ref, ref.fit(data, telemetry=False, plan=rx.RefinementPlan(
        stages=[ALL], closing_window_tol=closing))


def _said(result) -> list[tuple]:
    return [(d.code, d.level, tuple(d.where)) for d in result.diagnostics
            if d.code.startswith("SITE_")]


def _undated(path: Path) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines()
            if "creation_date" not in line and "datetime" not in line]


@pytest.mark.parametrize("closing", [CLOSING_WINDOW_TOL, None])
def test_a_step_that_kept_its_split_is_drawn_and_written_as_its_fit(
        truth, tmp_path, closing):
    """Before, a return drew 24.1 % beside a recorded 7e-8 %, and the CIF was written."""
    log = tmp_path / "h.jsonl"
    ref, fit = _refined_split_pair(truth, log, closing=closing)
    assert "SITE_MULTIPLICITY_KEPT" in [d.code for d in fit.diagnostics]
    ref.write_cif(tmp_path / "fit.cif")
    node = fit.node_id

    def is_the_fit(result):
        assert result.statistics.rwp == fit.statistics.rwp
        assert result.y_calc == fit.y_calc
        assert _said(result) == _said(fit)

    is_the_fit(replay(ref.history, node, truth))
    is_the_fit(replay(RefinementTree.load(log), node, truth))
    branch = ref.branch(node)
    branch._fit_pattern = truth
    for at in (ref, branch):
        at.checkout(node)
        assert at.result_ is None
        at.write_cif(tmp_path / "step.cif")
        is_the_fit(at.result_)
        assert _fitted_oxygen(at) == pytest.approx(12.0)
        # the direction off the mirror is free as it was, so its esd is there
        assert {p.path: p.stderr for p in at.result_.parameters} == {
            p.path: p.stderr for p in fit.parameters}
        assert _undated(tmp_path / "step.cif") == _undated(tmp_path / "fit.cif")


@pytest.mark.parametrize("edited, later", [
    (None, 12.0), ("renamed", 12.0), ("restated", 11.0)])
def test_each_step_of_separate_calls_keeps_its_own_count(truth, edited, later):
    """The calls after the collapse keep 12 O (WP-2418), over a step that only
    ticks a row and an edit that leaves the site where it was.  Where an edit
    restates the occupancy the atom counts 4 images, and so do its steps."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    ran = {}
    for stage in (rx.Stage("scale", ["phases.*.scale"]), ALL,
                  rx.Stage("biso", ["phases.*.atoms.*.biso"]), ALL):
        if stage.name == "biso":
            if edited:
                new = ref.structure.model_copy(deep=True)
                if edited == "renamed":
                    new.phases[0].atoms[O1].label = "O9"
                else:
                    new.phases[0].atoms[O1].occ.value = 0.75
                ref.edit(structure=new)
            else:
                ref.set_vary("phases.0.scale", True)
        res = ref.run_stage(truth, stage, telemetry=False)
        ran[res.node_id] = (res.statistics.rwp, _fitted_oxygen(ref))
    assert [round(o, 6) for _, o in ran.values()] == [12.0, 12.0, later, later]
    for node, (rwp, oxygen) in ran.items():
        assert replay(ref.history, node, truth).statistics.rwp == pytest.approx(
            rwp, rel=1e-9)
        ref.checkout(node)
        ref.report()
        assert _fitted_oxygen(ref) == pytest.approx(oxygen)


def test_a_step_whose_site_a_return_merges_is_drawn_as_fitted_and_writes_no_file(
        tmp_path):
    """A full atom fitted 2e-4 off the mirror counts 16 O.  A return moves it there."""
    twin = rx.Structure(phases=[_toy(0.27)])
    twin.phases[0].atoms[O1].y.value = 0.2502       # past the construction gate
    grid = rx.PatternData(two_theta=GRID.tolist(), intensity=[1.0] * len(GRID))
    table = ParameterTable(twin, _instrument())
    y = compile_model(twin, _instrument(), grid).evaluate(table.decode(table.x0()))
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=np.asarray(y).tolist())
    log = tmp_path / "h.jsonl"
    ref, fit = _refined_split_pair(data, log, occ=1.0, y=0.255)
    assert fit.statistics.rwp < 1e-8 and _fitted_oxygen(ref) == pytest.approx(16.0)
    assert 5e-5 < abs(ref.structure.phases[0].atoms[O1].y.value - 0.25) < 5e-4
    for tree in (ref.history, RefinementTree.load(log)):
        # 47 % at 12 O; what is left is the 2e-4 the merge moved the atom by
        assert replay(tree, fit.node_id, data).statistics.rwp < 1e-4
    ref.checkout(fit.node_id)
    with pytest.raises(RuntimeError, match="fitted with O1 a little off"):
        ref.write_cif(tmp_path / "step.cif")
    ref._recompute_answer(data)
    assert {"SITE_TWINS_MERGED", "SITE_MULTIPLICITY_KEPT"} <= {
        d.code for d in ref.result_.diagnostics}
    # its directions are numbered again, so no esd of an old one is quoted
    assert [p.stderr for p in ref.result_.parameters
            if p.path.startswith("phases.0.atoms.O1.dof.")] == [None, None]


def test_a_count_no_earlier_step_reproduces_is_never_written(truth, tmp_path):
    """Two starts give two counts and the recorded Rwp is neither's: a guess."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    for stage in (ALL, ALL):
        node = ref.run_stage(truth, stage, telemetry=False).node_id
    ref.checkout(node)
    ref.write_cif(tmp_path / "known.cif")
    ref.history[node].metrics.statistics.rwp *= 1.5
    ref.checkout(node)
    with pytest.raises(RuntimeError, match="does not say how many images"):
        ref.write_cif(tmp_path / "guess.cif")


# ---------------------------------------------------------------------------
# WP-2418: the count holds between the calls on one Refinement
# ---------------------------------------------------------------------------
def _rwp(res):
    return res.statistics.rwp


@pytest.fixture
def collapsed(truth):
    ref, res = _split_pair_fit(truth, [ALL])
    assert abs(ref.structure.phases[0].atoms[O1].y.value - 0.25) < 5e-5
    return ref, res


def test_a_stage_after_a_collapse_starts_at_the_fits_answer(truth, collapsed):
    """The WP's acceptance: a second stage that frees nothing returns the Rwp.

    Before, the pair was read as one half-occupied atom on the mirror: 10 O per
    cell in place of 12, and an Rwp of 0.175 in place of 7e-10.
    """
    ref, res = collapsed
    again = ref.run_stage(truth, rx.Stage("again", []), telemetry=False,
                          window_area_tol=CLOSING_WINDOW_TOL)
    assert _fitted_oxygen(ref) == pytest.approx(12.0)
    assert _rwp(again) == pytest.approx(_rwp(res), abs=1e-8)
    # a second fit, and a stage after that one, keep it as well
    refit = ref.fit(truth, plan=rx.RefinementPlan(
        stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL), telemetry=False)
    assert _fitted_oxygen(ref) == pytest.approx(12.0)
    assert _rwp(refit) < 1e-6


@pytest.mark.parametrize("names", [{"O1": "O9"}, {"O1": "O2", "O2": "O1"}])
def test_an_atom_renamed_where_it_stands_keeps_its_count(truth, names):
    """#2723: the count was looked up by the old name alone, and the refit read
    10 O per cell.  A rename through ``edit`` kept it already."""
    ref, first = _refined_split_pair(truth)
    for atom in ref.structure.phases[0].atoms:
        atom.label = names.get(atom.label, atom.label)
    plan = rx.RefinementPlan(stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL)
    again = ref.fit(truth, plan=plan, telemetry=False)
    assert _fitted_oxygen(ref) == pytest.approx(12.0)
    assert _rwp(again) < 1e-6
    drawn = replay(ref.history, again.node_id, truth)
    assert _rwp(drawn) == pytest.approx(_rwp(again), abs=1e-9)
    ref.checkout(again.node_id)
    assert _rwp(ref.fit(truth, plan=plan, telemetry=False)) < 1e-6


def _spare(label: str) -> rx.Atom:
    return rx.Atom(label=label, species="H", x=P(value=0.13), y=P(value=0.11),
                   z=P(value=0.21), occ=P(value=0.0), biso=P(value=0.5))


def _empty_phase() -> rx.Phase:
    lengths = dict.fromkeys(("a", "b", "c"), 3.52) | dict.fromkeys(
        ("alpha", "beta", "gamma"), 90.0)
    return rx.Phase(name="ni", space_group="F m -3 m", scale=P(value=0.0, vary=False),
                    cell=rx.Cell(**{n: P(value=v) for n, v in lengths.items()}),
                    atoms=[rx.Atom(label="Ni1", species="Ni", x=P(value=0.0),
                                   y=P(value=0.0), z=P(value=0.0), biso=P(value=0.4))])


def _renamed_and_reversed(structure) -> None:
    structure.phases[0].atoms.reverse()
    next(a for a in structure.phases[0].atoms if a.label == "O1").label = "O9"


LISTS = {
    "atoms reversed": lambda s: s.phases[0].atoms.reverse(),
    "atom added": lambda s: s.phases[0].atoms.append(_spare("X2")),
    "atom removed": lambda s: s.phases[0].atoms.pop(0),
    "renamed and reversed": _renamed_and_reversed,
    "phase added": lambda s: s.phases.insert(0, _empty_phase()),
}


@pytest.mark.filterwarnings("ignore:.*no longer exist and were dropped")
@pytest.mark.parametrize("how, change", [
    *(("in place", c) for c in LISTS), ("edit", "renamed and reversed")])
def test_a_step_is_read_by_its_atoms_and_not_their_places(truth, how, change):
    """The steps before a changed list were read at the same place in it.

    A replay of the next fit then read O1's count off its neighbour, at an Rwp
    of 0.24 for the recorded 7e-10, and a refit after a return ended at 0.18.
    With a phase added the report after a return raised.
    """
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    ref.structure.phases[0].atoms.insert(0, _spare("X1"))
    plan = rx.RefinementPlan(stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL)
    ref.fit(truth, plan=plan, telemetry=False)
    if how == "edit":
        structure = ref.structure.model_copy(deep=True)
        LISTS[change](structure)
        ref.edit(structure=structure)
    else:
        LISTS[change](ref.structure)
    again = ref.fit(truth, plan=plan, telemetry=False)
    assert _rwp(again) < 1e-6
    drawn = replay(ref.history, again.node_id, truth)
    assert _rwp(drawn) == pytest.approx(_rwp(again), abs=1e-9)
    ref.checkout(again.node_id)
    ref.report()
    assert _rwp(ref.fit(truth, plan=plan, telemetry=False)) < 1e-6


def test_an_atom_put_on_its_position_in_place_is_counted_there(truth):
    """The step before has O1 off the mirror, and no step says it was moved:
    the replay counted the whole atom twice, at an Rwp of 0.67 for 0.0009."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    ref.run_stage(truth, rx.Stage("scale", ["phases.*.scale"]), telemetry=False)
    o1 = ref.structure.phases[0].atoms[O1]
    o1.y.value, o1.occ.value = 0.25, 1.0
    res = ref.run_stage(truth, ALL, telemetry=False)
    assert _rwp(res) < 2e-3
    drawn = replay(ref.history, res.node_id, truth)
    assert _rwp(drawn) == pytest.approx(_rwp(res), rel=1e-9)
    ref.checkout(res.node_id)
    held = ref.run_stage(truth, rx.Stage("again", []), telemetry=False)
    assert _rwp(held) == pytest.approx(_rwp(res), rel=1e-3)


def test_a_renamed_atom_with_another_occupancy_is_another_site(truth, collapsed):
    ref, _ = collapsed
    atom = ref.structure.phases[0].atoms[O1]
    atom.label, atom.occ.value = "O9", 1.0
    ref.fit(truth, plan=rx.RefinementPlan(stages=[ALL]), telemetry=False)
    assert len(orbit_split_of(ref._model)[0][O1][0]) == 4


def test_what_reads_the_fitted_model_reads_its_count(truth, collapsed):
    ref, res = collapsed
    np.testing.assert_array_equal(ref.predict(GRID), np.asarray(res.y_calc))
    assert _rwp(ref.evaluate(truth)) == pytest.approx(_rwp(res), abs=1e-12)
    # the atoms a weight fraction counts, and the |F|² a reflection list gives
    assert ref.qpa(truth).phases[0].zmv == pytest.approx(
        res.qpa.phases[0].zmv, rel=1e-12)
    fitted, listed = (max(r.f_squared for r in rows) for rows in (
        ref.reflection_table(), ref.reflection_table(two_theta_limits=(10.0, 150.0))))
    assert listed == pytest.approx(fitted, rel=1e-6)
    *_, model = ref._probe_state(ref._probe_table("rietveld"), truth,
                                 "rietveld", None)
    assert len(orbit_split_of(model)[0][O1][0]) == 8


@pytest.mark.parametrize("path", ["phases.0.atoms.O1.biso",
                                  "phases.0.atoms.O1.dof.0"])
def test_an_interval_after_a_collapse_has_two_ends(truth, path):
    """The reviewer's case (WP-2354): no refit came back to the fit's χ², so
    both sides stopped on ``"error"``.  The second path is a coordinate, which
    each probe moves, and the count holds there too.  The coordinate off the
    mirror is not asked: the data are flat in it (an esd of ten cell edges).

    The reference is the same site written as one atom on the mirror, whose
    esd has no flat split direction in it.  The refits stay on the mirror, so
    on the low side of B, where splitting would take up some of the misfit,
    the end is that atom's too (-1.41 of the pair's esd; a refit started off
    the mirror puts it near -1.7).
    """
    y = np.asarray(truth.intensity)
    noisy = rx.PatternData(
        two_theta=GRID.tolist(),
        intensity=np.random.default_rng(3).poisson(y).astype(float).tolist())
    ref, res = _split_pair_fit(noisy, [ALL])
    assert _fitted_oxygen(ref) == pytest.approx(12.0)
    one = rx.Refinement(rx.Structure(phases=[_toy(0.25, free=True)]), _instrument(),
                        history=False)
    esd = one.fit(noisy, plan=rx.RefinementPlan(
        stages=[ALL], closing_window_tol=CLOSING_WINDOW_TOL),
        telemetry=False).parameter(path).stderr
    row = res.parameter(path)
    iv = ref.profile_interval(noisy, path)
    assert (iv.lower_stop, iv.upper_stop) == ("threshold", "threshold")
    assert (iv.lower - row.value) / esd == pytest.approx(-1.96, rel=0.04)
    assert (iv.upper - row.value) / esd == pytest.approx(1.96, rel=0.04)


def test_the_callers_statement_of_a_site_is_read_afresh(truth, collapsed):
    """The suggestion's own remedy: one atom on the mirror at occupancy 1.

    Kept at the fitted eight positions it would hold 8 O there.
    """
    ref, _ = collapsed
    ref.set_values({"phases.0.atoms.O1.occ": 1.0})
    assert [len(r) for r, _ in ref._split_now()[0]][O1] == 4
    ref.evaluate(truth)
    model = ref._evaluated(truth, None, None)._model
    assert len(orbit_split_of(model)[0][O1][0]) == 4


def _edited(kind: str, phase: rx.Phase) -> rx.Phase:
    """``phase`` after one edit; O1 may end elsewhere in the list."""
    atoms, o1 = phase.atoms, phase.atoms[O1]
    if kind == "a cell edge":
        phase.cell.a.value += 0.01
    elif kind == "a B":
        o1.biso.value = 0.9
    elif kind == "an element":
        o1.species = "S"
    elif kind == "its label":
        o1.label = "O9"
    elif kind == "the order":
        atoms.append(atoms.pop(0))
    elif kind == "an atom added":
        atoms.insert(0, atoms[0].model_copy(deep=True, update={
            "label": "N", "x": P(value=0.3), "z": P(value=0.3)}))
    elif kind == "an atom removed":
        atoms.pop(0)
    elif kind == "its occupancy":
        o1.occ.value = 0.75
    elif kind == "its position":
        o1.x.value += 1e-4
    elif kind == "its group":
        phase.space_group = "P n 21 a"
    return phase


@pytest.mark.parametrize("kind, images", [
    ("nothing", 8), ("a cell edge", 8), ("a B", 8), ("an element", 8),
    ("its label", 8), ("the order", 8), ("an atom added", 8), ("an atom removed", 8),
    ("its occupancy", 4), ("its position", 4), ("its group", 4)])
def test_an_edit_that_leaves_a_site_keeps_its_count(truth, tmp_path, kind, images):
    """A count can change with the site's coordinates, occupancy and group alone.

    Before, an edit of anything halved the pair.  A return to the edit's step
    gives the same count, from the live tree and from its file, and so does a
    replay of it.
    """
    log = tmp_path / "h.jsonl"
    ref, fit = _refined_split_pair(truth, log)

    def count(at) -> int:
        at = getattr(at, "structure", at)
        return next(j for j, a in enumerate(at.phases[0].atoms)
                    if a.label in ("O1", "O9"))

    assert len(ref._split_now()[0][O1][0]) == 8
    new = ref.structure.model_copy(deep=True)
    _edited(kind, new.phases[0])
    ref.edit(structure=new)
    j, node = count(ref), ref.history.head
    assert len(ref._split_now()[0][j][0]) == images
    instrument = ref.instrument.model_copy(deep=True)
    instrument.background.coefficients.append(P(value=0.0))
    ref.edit(instrument=instrument)                 # nothing about the atoms
    assert len(ref._split_now()[0][j][0]) == images
    for tree in (ref.history, _loaded(log)):
        for step in (node, tree.head):
            drawn = _replay_model(tree, step, truth)
            assert len(orbit_split_of(drawn)[0][j][0]) == images
            at = rx.Refinement.from_node(_loaded(log), step)
            at._fit_pattern = truth
            assert len(at._split_now()[0][j][0]) == images
    # and the fit's own step has its fit's count
    ref.checkout(fit.node_id)
    assert len(ref._split_now()[0][O1][0]) == 8


def _loaded(log: Path) -> RefinementTree:
    """The history read back from a copy: going to a step is a write."""
    copy = log.with_name(f"copy{len(list(log.parent.iterdir()))}.jsonl")
    shutil.copy(log, copy)
    return RefinementTree.load(copy)


def _replay_model(tree, node, data):
    from rietx.refine import _replay_parts

    return _replay_parts(tree, node, data)[1]


# ------------------------------------------------ a return, and then a refit
#
# A return draws the step at its fit's counts (WP-1990), so what follows it
# must count alike (WP-2418).  Before the two met, a return dropped the counts:
# no refit came back to the step's χ² (1.2e5 for 2918), and the interval had no
# end.


@pytest.fixture(scope="module")
def noisy(truth):
    return truth.model_copy(update={"intensity": np.random.default_rng(3).poisson(
        np.asarray(truth.intensity)).astype(float).tolist()})


def test_a_refit_after_a_return_counts_as_the_step_did(noisy, tmp_path):
    log = tmp_path / "h.jsonl"
    ref, fit = _refined_split_pair(noisy, log)
    path = "phases.0.atoms.O1.biso"
    live = ref.profile_interval(noisy, path)
    assert (live.lower_stop, live.upper_stop) == ("threshold", "threshold")
    ref.edit(structure=ref.structure.model_copy(deep=True))

    ref.checkout(fit.node_id)
    ref.report()
    np.testing.assert_array_equal(ref.predict(GRID), np.asarray(fit.y_calc))
    assert _rwp(ref.evaluate(noisy)) == pytest.approx(_rwp(fit), abs=1e-12)
    back = ref.profile_interval(noisy, path)
    assert (back.lower_stop, back.upper_stop) == ("threshold", "threshold")
    assert (back.lower, back.upper) == pytest.approx((live.lower, live.upper),
                                                     rel=1e-3)

    # whether or not the step was drawn first, on a branch and from the file
    again = rx.Stage("again", [])
    for tree in ("own", "branch", "file"):
        at = (ref if tree == "own" else ref.branch(fit.node_id)
              if tree == "branch" else
              rx.Refinement.from_node(RefinementTree.load(log), fit.node_id))
        at.checkout(fit.node_id)
        res = at.run_stage(noisy, again, telemetry=False,
                           window_area_tol=CLOSING_WINDOW_TOL)
        assert _rwp(res) == pytest.approx(_rwp(fit), abs=1e-8)
        assert _fitted_oxygen(at) == pytest.approx(12.0)
    # two starts give two counts here, and the pattern tells which was fitted
    at.checkout(res.node_id)
    assert isinstance(at._answer_split, str)
    at._fit_pattern = None
    assert len(at._split_now()[0][O1][0]) == 4          # not known without it
    at.run_stage(noisy, again, telemetry=False)
    assert _fitted_oxygen(at) == pytest.approx(12.0)


def test_a_refit_after_a_return_takes_the_callers_site(truth):
    """One atom on the mirror at occupancy 1, stated after the return."""
    ref, fit = _refined_split_pair(truth)
    ref.checkout(fit.node_id)
    ref.set_values({"phases.0.atoms.O1.occ": 1.0})
    assert len(ref._split_now()[0][O1][0]) == 4


def test_rows_over_a_range_and_weight_fractions_read_the_fits_count(
        truth, collapsed):
    """Both compile the current model.  Counted afresh, |F|² of (101) read
    1381.68 where the fit's own row says 717.63."""
    ref, res = collapsed
    fitted = {(r.h, r.k, r.l): r.f_squared for r in ref.reflection_table()}
    rows = ref.reflection_table(two_theta_limits=(20.0, 60.0))
    assert rows
    for r in rows:
        assert r.f_squared == pytest.approx(fitted[r.h, r.k, r.l], rel=1e-9)
    assert ref.qpa(truth).phases[0].zmv == pytest.approx(
        res.qpa.phases[0].zmv, rel=1e-9)


def test_the_window_s_preview_draws_the_fit_s_count(truth, collapsed):
    """The curve under a slider starts from the drawn fit, not at 10 O."""
    from types import SimpleNamespace

    from rietx.gui import preview

    class Project(SimpleNamespace):
        __hash__ = object.__hash__          # the preview's cache is keyed on it

    ref, _ = collapsed
    base = preview._base(Project(refinement=ref, data=truth, doc=SimpleNamespace(
        mode="rietveld", two_theta_limits=None)))
    assert len(orbit_split_of(base.model)[0][O1][0]) == 8


def test_a_kept_le_bail_pass_keeps_the_count(truth, collapsed):
    """Keep-best restores the better pass's state, which is no checkout.
    Before, the next call read the pair as one atom at 10 O."""
    ref, _ = collapsed
    noisy = truth.model_copy(update={"intensity": np.random.default_rng(3).poisson(
        np.asarray(truth.intensity)).astype(float).tolist()})
    res = ref.fit(noisy, mode="lebail", telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("w", ["instrument.profile.w", "instrument.background.*"])],
        lebail_passes=6))
    stop = next(d for d in res.diagnostics
                if d.code == "LEBAIL_ALTERNATION_STOPPED")
    assert "Pass 1 of 2 was kept" in stop.message      # the premise: a restore
    assert len(ref._split_now()[0][O1][0]) == 8


def test_a_rejected_warm_refit_keeps_the_count(truth, collapsed, monkeypatch):
    """A refit thrown away goes back to the answer's state and its counts, also
    where the staged run after it is cancelled before its first stage."""
    import sys

    ref, _ = collapsed
    token = rx.CancelToken()

    def reject(result):
        token.cancel()
        return True

    monkeypatch.setattr(sys.modules["rietx.refine"], "_passed_over", reject)
    with pytest.raises(rx.RefinementCancelled):
        ref.fit(truth, plan=ref._last_plan, telemetry=False, cancel=token)
    assert len(ref._split_now()[0][O1][0]) == 8


def test_a_count_the_history_cannot_tell_is_said_once(truth):
    """The next call counts 4 images, and a replay of the same step draws 8."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    for stage in (ALL, ALL):
        node = ref.run_stage(truth, stage, telemetry=False).node_id
    again = rx.Stage("again", [])

    def said(act):
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            act()
        return [str(w.message) for w in caught if "does not say" in str(w.message)]

    def stage():
        ref.run_stage(truth, again, telemetry=False)

    # two starts, two counts, and the recorded Rwp tells which: nothing to say
    ref.checkout(node)
    assert said(stage) == [] and _fitted_oxygen(ref) == pytest.approx(12.0)

    ref.history[node].metrics.statistics.rwp *= 1.5          # neither start's
    drawn = replay(ref.history, node, truth)
    assert "fitted at 8 positions" in next(
        d.message for d in drawn.diagnostics if d.code == "SITE_MULTIPLICITY_KEPT")
    ref.checkout(node)
    (message,) = said(stage)
    assert _fitted_oxygen(ref) == pytest.approx(10.0)
    assert node in message and "'O1' of phase 'toy'" in message
    assert "at 4 positions in the cell (2 atoms)" in message
    assert "draws it at 8 (4 atoms)" in message
    assert said(stage) == []                                 # once per return

    # the caller's own statement of the site is no guess
    ref.checkout(node)
    ref.set_values({"phases.0.atoms.O1.occ": 1.0})
    assert said(stage) == []


# -- the names of a collapsed site's freedoms ------------------------------
#
# The toy's O1 has x, y, z as ``dof.0-2`` off the mirror and x, z as
# ``dof.0-1`` on it, so a name kept across the collapse can be another
# direction's.  Freed by name here: ``dof.*`` frees the same rows either way.

DOF = "phases.0.atoms.O1.dof."


def _named_fit(data, *stages, noise=False):
    if noise:
        data = rx.PatternData(
            two_theta=GRID.tolist(),
            intensity=np.random.default_rng(3).poisson(
                np.asarray(data.intensity)).astype(float).tolist())
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    res = ref.fit(data, plan=rx.RefinementPlan(stages=list(stages)),
                  telemetry=False)
    assert abs(ref.structure.phases[0].atoms[O1].y.value - 0.25) < 5e-5
    return ref, res, data


def _dofs(paths):
    return [p[len(DOF):] for p in paths if p.startswith(DOF)]


@pytest.mark.parametrize("freed, kept", [
    ("1", []),              # y alone: one name before and after, z on the mirror
    ("01", ["0"]),          # x and y, z held: the review's case
    ("12", ["1"]),          # y and z: z is the direction that stays
    ("012", ["0", "1"])])
def test_a_collapse_leaves_the_same_directions_free(truth, freed, kept):
    """Before, ``dof.1`` was kept for the next call, which freed z for it."""
    ref, _, _ = _named_fit(truth, rx.Stage(
        "named", ["phases.*.scale", *(DOF + k for k in freed)]))
    fitted, z = ref.history.head, ref.structure.phases[0].atoms[O1].z.value
    assert _dofs(ref._free_paths) == kept
    assert _dofs(ref.history[fitted].state.free_paths) == kept
    # a refit the package runs, the caller's next stage, and one from a checkout
    assert _dofs(ref._trial(record=False)._working_table().free_paths) == kept
    for _ in range(2):
        again = ref.run_stage(truth, rx.Stage("again", []), telemetry=False)
        assert _dofs(p.path for p in again.parameters) == kept
        if "1" not in kept:
            assert ref.structure.phases[0].atoms[O1].z.value == z
        ref.checkout(fitted)
        assert _dofs(ref._free_paths) == kept


def test_a_support_hold_is_kept_under_the_models_names(truth, monkeypatch):
    """The next call lifts the last stage's hold on a table of its own.  A
    profile's refits keep it held, by the hold's rule."""
    run = rx.Refinement._run_stage

    def holding(self, *args, **kw):
        out = run(self, *args, **kw)
        self._held = [DOF + "2"]
        return out

    monkeypatch.setattr(rx.Refinement, "_run_stage", holding)
    ref, res, _ = _named_fit(truth, rx.Stage("y", ["phases.*.scale", DOF + "1"]))
    assert ref._held == [DOF + "1"]                 # z, on the mirror
    assert _dofs(ref._free_paths) == ["1"]
    res.stages[-1].held = [DOF + "2"]
    assert _named_here(ref, res, "phases.0.scale") == ("phases.0.scale", [DOF + "1"])


def test_a_recorded_stage_names_what_its_parent_names(truth):
    """A stage's node reads the numbering of the state it acted on, and a
    cherry-pick reads it into the numbering of the state it runs from."""
    ref, _, _ = _named_fit(
        truth, rx.Stage("y", ["phases.*.scale", DOF + "1"]),
        rx.Stage("z", [DOF + "2"]), rx.Stage("y again", [DOF + "1"]))
    root, y, z, y_again = ref.history.order
    assert [_dofs(ref.history[n].action.turn_on) for n in (y, z, y_again)] == [
        ["1"], ["1"], []]
    ref.checkout(y)
    held = ref.structure.phases[0].atoms[O1].z.value
    res = ref.cherry_pick(y, truth)                 # y, onto the mirror
    assert _dofs(p.path for p in res.parameters) == []
    assert ref.structure.phases[0].atoms[O1].z.value == held
    (said,) = [d for d in res.diagnostics if d.code == "SITE_DOFS_RENUMBERED"]
    assert "turn_on on phases.0.atoms.O1.dof.1 was dropped" in said.message
    ref.checkout(root)
    res = ref.cherry_pick(z, truth)                 # z, onto the general site
    assert _dofs(p.path for p in res.parameters) == ["2"]


def test_a_cherry_pick_reads_the_atoms_numbers_first(truth):
    """An atom added ahead of the site leaves every path on it alone, and an atom
    removed takes its paths with it."""
    ref, _, _ = _named_fit(truth, rx.Stage(
        "xy", ["phases.*.scale", DOF + "0", DOF + "1", "phases.0.atoms.A.biso"]))
    node, (phase,) = ref.history.head, ref.structure.phases
    a, bs, o1, o2 = phase.atoms

    def atoms(*kept):
        ref.checkout(node)
        ref.edit(structure=rx.Structure(phases=[phase.model_copy(
            update={"atoms": [x.model_copy(deep=True) for x in kept]})]))
        with warnings.catch_warnings(record=True) as said:
            warnings.simplefilter("always")
            ref.cherry_pick(node, truth)
        return ref.history[ref.history.head].action.turn_on, [
            str(w.message) for w in said if "does not have" in str(w.message)]

    new = a.model_copy(update={"label": "New"})
    assert atoms(new, a, bs, o1, o2) == (
        ["phases.*.scale", "phases.0.atoms.O1.dof.0", "phases.0.atoms.A.biso"], [])
    turn_on, (said,) = atoms(bs, o1, o2)
    assert turn_on == ["phases.*.scale", "phases.0.atoms.O1.dof.0"]
    assert "phases.0.atoms.A.biso" in said


def test_the_plan_panel_reads_a_stage_after_a_collapse(truth):
    """The window matches a node to its plan stage by the paths both name."""
    stages = [rx.Stage("y", ["phases.*.scale", DOF + "1"]), rx.Stage("z", [DOF + "2"])]
    ref, _, _ = _named_fit(truth, *stages)
    tree = ref.history
    assert None not in GuiSession._aligned_rwp(tree, tree.head, stages)
    other = [stages[0], rx.Stage("z", [DOF + "0"])]
    assert GuiSession._aligned_rwp(tree, tree.head, other)[1] is None


def test_an_interval_is_the_named_directions(truth):
    """z's row is ``dof.2`` in the result and ``dof.1`` in each refit.  Before,
    it was refused as gone, and y's row was answered from z's refits."""
    ref, res, data = _named_fit(truth, rx.Stage(
        "all", ["phases.*.scale", DOF + "*", "phases.*.atoms.*.biso"]), noise=True)
    row = res.parameter(DOF + "2")
    iv = ref.profile_interval(data, DOF + "2")
    assert iv.path == DOF + "2"
    assert (iv.lower - row.value) / row.stderr == pytest.approx(-1.96, rel=0.04)
    assert (iv.upper - row.value) / row.stderr == pytest.approx(1.96, rel=0.04)
    with pytest.raises(ValueError, match="moved its site onto a special position"):
        ref.profile_interval(data, DOF + "1")


# ------------------------------------------------ a return across a collapse
#
# A step keeps its free set under its own coordinates' names (WP-2418), and a
# step drawn again has its fit's rows (WP-1990).  Each fix read the other's
# names as its own: the drawn step freed z where its fit freed y.


@pytest.mark.parametrize("freed", ["01", "12"])
def test_a_step_across_a_collapse_is_the_fit_s(noisy, freed):
    """x and y freed by name with z held, then y and z.  Back at the general
    site, the same step is taken again; back on the mirror, everything that
    reads the step answers as it did after the fit."""
    held = "2" if freed == "01" else "0"
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    ref.hold(DOF + held)
    fit = ref.fit(noisy, telemetry=False, plan=rx.RefinementPlan(
        stages=[rx.Stage("named", ["phases.*.scale", "phases.*.atoms.*.biso",
                                   *(DOF + k for k in freed)])],
        closing_window_tol=None))
    root, node = ref.history.order[0], fit.node_id
    kept = {"01": "0", "12": "2"}[freed]            # the direction that stays
    now = {"01": "0", "12": "1"}[freed]             # and its name on the mirror
    live = ref.profile_interval(noisy, DOF + kept)
    ref.edit(structure=ref.structure.model_copy(deep=True))

    def rows(result):
        return {p.path: p.stderr for p in result.parameters}

    # the far side of the move: the step taken again from the general site
    ref.checkout(root)
    again = ref.cherry_pick(node, noisy)
    assert rows(again).keys() == rows(fit).keys()
    assert _rwp(again) == pytest.approx(_rwp(fit), abs=1e-8)
    assert _dofs(ref._free_paths) == [now]

    ref.checkout(node)
    assert _rwp(replay(ref.history, node, noisy)) == pytest.approx(_rwp(fit), abs=1e-12)
    assert _rwp(ref.evaluate(noisy)) == pytest.approx(_rwp(fit), abs=1e-12)
    ref.report()
    assert rows(ref.result_) == rows(fit)
    assert (ref.result_.statistics.n_free_parameters
            == fit.statistics.n_free_parameters)
    # its rows are counted from the coordinate the step holds, so from 0
    back = ref.profile_interval(noisy, DOF + kept)
    value = fit.parameter(DOF + kept).value
    assert (back.lower, back.upper) == pytest.approx(
        (live.lower - value, live.upper - value), rel=2e-2)
    with pytest.raises(ValueError):
        ref.profile_interval(noisy, DOF + "1")      # y, which the mirror fixes

    for run in (lambda: ref.run_stage(noisy, rx.Stage("again", []), telemetry=False,
                                      window_area_tol=None),
                lambda: ref.cherry_pick(node, noisy)):
        ref.checkout(node)
        fixed = ref.structure.phases[0].atoms[O1]
        fixed = (fixed.z if held == "2" else fixed.x).value
        res = run()
        assert _dofs(rows(res)) == [now]
        assert _fitted_oxygen(ref) == pytest.approx(12.0)
        atom = ref.structure.phases[0].atoms[O1]
        assert (atom.z if held == "2" else atom.x).value == fixed


def test_a_tie_across_a_collapse_is_drawn_as_the_fit_had_it(noisy):
    """O1's z follows its x: ``dof.2`` in the fit, ``dof.1`` on the mirror."""
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
                        _instrument())
    ref.tie(DOF + "2", DOF + "0", scale=0.5)
    fit = ref.fit(noisy, telemetry=False, plan=rx.RefinementPlan(stages=[rx.Stage(
        "named", ["phases.*.scale", "phases.*.atoms.*.biso", DOF + "0", DOF + "1"])]))
    assert list(ref._ties) == [DOF + "1"]
    ref.checkout(fit.node_id)
    ref._recompute_answer(noisy)
    assert {p.path: p.stderr for p in ref.result_.parameters} == {
        p.path: p.stderr for p in fit.parameters}


def test_an_interval_after_a_return_holds_what_the_fit_held(noisy):
    """An absent phase's cell, which the fit held.  Free in the refits of a
    step returned to, it took χ² below the fit's and moved the end by half."""
    absent = rx.Phase(
        name="absent", space_group="F m -3 m", scale=P(value=1e-6),
        cell=rx.Cell(**{k: P(value=v) for k, v in dict(
            a=5.0, b=5.0, c=5.0, alpha=90.0, beta=90.0, gamma=90.0).items()}),
        atoms=[rx.Atom(label="Ni", species="Ni", x=P(value=0.0), y=P(value=0.0),
                       z=P(value=0.0), occ=P(value=1.0), biso=P(value=0.4))])
    ref = rx.Refinement(rx.Structure(phases=[_toy(0.25), absent]), _instrument())
    fit = ref.fit(noisy, telemetry=False, plan=rx.RefinementPlan(stages=[
        rx.Stage("all", ["phases.*.scale", "phases.*.cell.*"])]))
    assert fit.stages[-1].held == ["phases.1.cell.a"]
    live = ref.profile_interval(noisy, "phases.1.scale")
    ref.checkout(fit.node_id)
    ref.report()
    back = ref.profile_interval(noisy, "phases.1.scale")
    assert back.fit_is_minimum
    assert back.upper == pytest.approx(live.upper, rel=1e-3)


# ------------------------------------- a site carried onto a fixed position
#
# The fit's table keeps the freedoms a site began with, and every table built
# from the models afterwards refused what the solve had done: ``fit`` raised
# with its answer in hand, and ``run_stage`` returned a result whose report,
# summary and next call raised (the eighth hunt's F3).

BS = "phases.0.atoms.Bs"
FREE_BS = rx.Stage("bs", [f"{BS}.dof.*"], ftol=1e-15)


def _inversion_pair(x: float, occ: float = 0.5, free: bool = True) -> rx.Structure:
    """The toy with Bs beside its inversion centre, (0, 0, 1/2), the truth's place."""
    phase = _toy(0.25)
    bs = phase.atoms[1]
    for axis, value in zip("xyz", (x, x, 0.5 + x), strict=True):
        setattr(bs, axis, P(value=value, vary=free))
    bs.occ = P(value=occ)
    return rx.Structure(phases=[phase])


@pytest.fixture(scope="module")
def on_the_centre() -> rx.PatternData:
    truth = rx.Refinement(_inversion_pair(0.0, 1.0, free=False), _instrument())
    return rx.PatternData(two_theta=GRID, intensity=truth.predict(GRID))


@pytest.mark.parametrize("call", ["fit", "run_stage"])
def test_a_fit_that_lands_on_a_fixed_position_keeps_its_answer(on_the_centre, call):
    ref = rx.Refinement(_inversion_pair(0.012), _instrument())
    res = (ref.fit(on_the_centre, plan=rx.RefinementPlan([FREE_BS])) if call == "fit"
           else ref.run_stage(on_the_centre, FREE_BS))
    bs = ref.structure.phases[0].atoms[1]
    assert abs(bs.x.value) < 1e-5 and res.statistics.rwp < 0.002
    assert [bs.x.vary, bs.y.vary, bs.z.vary] == [None] * 3
    (said,) = [d for d in res.diagnostics if d.code == "SITE_DOFS_RENUMBERED"]
    assert said.where == [BS] and "vary=True on x, y, z was dropped" in said.message
    ref.report()
    ref.summary()
    ref.parameters()
    again = ref.fit(on_the_centre, plan=rx.RefinementPlan(
        [rx.Stage("scale", ["phases.*.scale"])]))
    assert again.statistics.rwp == pytest.approx(res.statistics.rwp, rel=0.05)
    assert "SITE_DOFS_RENUMBERED" not in {d.code for d in again.diagnostics}


def test_a_stated_fixed_site_is_still_refused(on_the_centre):
    """What a caller declares is refused before any work, as it was."""
    ref = rx.Refinement(_inversion_pair(0.0, 1.0), _instrument())
    with pytest.raises(ValueError, match="fully fixed special position"):
        ref.fit(on_the_centre, plan=rx.RefinementPlan([FREE_BS]))


def test_a_later_stage_that_leaves_the_position_gets_the_flag_back():
    ref = rx.Refinement(_inversion_pair(0.012), _instrument())
    bs = ref.structure.phases[0].atoms[1]
    for value, vary in ((0.0, None), (0.0, None), (0.02, True)):
        for axis, base in zip("xyz", (0.0, 0.0, 0.5), strict=True):
            getattr(bs, axis).value = base + value
        ref._settle_landed_sites()
        assert [bs.x.vary, bs.y.vary, bs.z.vary] == [vary] * 3


def test_a_joint_fit_that_lands_there_reports(on_the_centre):
    joint = rx.JointRefinement(_inversion_pair(0.012), [_instrument(), _instrument()])
    res = joint.fit([on_the_centre] * 2, plan=rx.RefinementPlan([FREE_BS]))
    assert "SITE_DOFS_RENUMBERED" in {d.code for d in res.diagnostics}
    joint.report(0)
    joint.report(1)


# ------------------------------------- a tensor the landed position forbids
#
# A split pair's atoms are each other's mirror images, their tensors too, so a
# U12 the mirror forbids to one atom is part of the pair's model.  ``fit`` raised
# with its answer in hand where the pair collapsed with one (WP-2418).

U12 = 1e-4                                # Å², small enough for the pair to land
LAND = rx.Stage("land", ["phases.*.scale", DOF + "*", "phases.*.atoms.*.biso"],
                ftol=1e-15)
HOLD = rx.Stage("hold", [])


def _tensor_pair(y: float = 0.262, occ: float = 0.5, u12: float = U12) -> rx.Structure:
    phase = _toy(y, occ=occ, free=None)
    phase.atoms[O1].aniso = AnisoU.from_values((0.008, 0.007, 0.009, u12, 5e-4, 0.0))
    return rx.Structure(phases=[phase])


def _tensor(structure) -> tuple:
    return next(a for a in structure.phases[0].atoms if a.aniso is not None).aniso.values()


@pytest.fixture(scope="module")
def on_the_mirror() -> rx.PatternData:
    truth = rx.Refinement(_tensor_pair(0.25, 1.0, 0.0), _instrument())
    return rx.PatternData(two_theta=GRID, intensity=truth.predict(GRID))


@pytest.mark.parametrize("call", ["fit", "run_stage"])
def test_a_tensor_the_position_forbids_is_kept_as_fitted(on_the_mirror, tmp_path, call):
    data, log = on_the_mirror, tmp_path / "h.jsonl"
    start = _tensor_pair()
    ref = rx.Refinement(start, _instrument(), history=log)
    res = (ref.fit(data, plan=rx.RefinementPlan([LAND])) if call == "fit"
           else ref.run_stage(data, LAND))
    assert abs(ref.structure.phases[0].atoms[O1].y.value - 0.25) < 5e-5     # it landed
    assert _tensor(ref.structure) == _tensor(start)
    (said,) = [d for d in res.diagnostics if d.code == "SITE_MULTIPLICITY_KEPT"]
    assert "U12 0.0001, U13 0.0005, U23 0) Å² is kept as fitted" in said.message
    assert "One atom there takes (U11 0.008, U22 0.007, U33 0.009, U12 0," in said.message
    ref.report()
    rows = {r.path: r for r in ref.parameters()}
    assert rows["phases.0.atoms.O1.u12"].value == U12
    # what follows starts at the fit's answer: a stage that frees the tensor's
    # own four directions, a return, the file, and an edit through a document
    at = _rwp(res)
    free = ref.run_stage(data, rx.Stage("u", ["phases.0.atoms.O1.adp.*"]))
    assert _rwp(free) <= at * (1 + 1e-9) and _tensor(ref.structure)[3] == U12
    assert ref.history.diff(res.node_id, free.node_id) is not None
    for tree in (ref.history, RefinementTree.load(log)):
        assert _rwp(replay(tree, res.node_id, data)) == pytest.approx(at, rel=1e-12)
    ref.checkout(res.node_id)
    ref.edit(structure=rx.Structure.model_validate_json(ref.structure.model_dump_json()))
    for back in (ref, rx.Refinement.from_node(_loaded(log), res.node_id)):
        assert _tensor(back.structure) == _tensor(start)
        back.parameters()
        assert _rwp(back.run_stage(data, HOLD)) == pytest.approx(at, rel=1e-9)


def test_a_stated_tensor_the_position_forbids_is_still_refused(on_the_mirror):
    """A new object reads the fit's models as its caller's statement."""
    ref = rx.Refinement(_tensor_pair(), _instrument())
    ref.run_stage(on_the_mirror, LAND)
    for stated in (_tensor_pair(0.25), ref.fitted_structure):
        with pytest.raises(ValueError, match="not compatible with the site symmetry"):
            rx.Refinement(stated, _instrument()).parameters()
    # and an edit that states another tensor there
    new = ref.structure.model_copy(deep=True)
    new.phases[0].atoms[O1].aniso.u12.value = 2e-4
    with pytest.raises(ValueError, match="not compatible with the site symmetry"):
        ref.edit(structure=new)


@pytest.mark.parametrize("verb", ["set_values", "edit"])
def test_one_atom_stated_where_the_pair_landed_takes_the_mirrors_tensor(
        on_the_mirror, verb):
    """The finding's own remedy.  The tensor is made the mirror's, and said."""
    ref = rx.Refinement(_tensor_pair(), _instrument())
    res = ref.run_stage(on_the_mirror, LAND)
    with pytest.warns(UserWarning, match=r"U12 0\.0001.*is now .*U12 0,"):
        if verb == "edit":
            new = ref.structure.model_copy(deep=True)
            new.phases[0].atoms[O1].occ.value = 1.0
            ref.edit(structure=new)
            assert _tensor(new)[3] == U12           # the caller's object is its own
        else:
            ref.set_values({"phases.0.atoms.O1.occ": 1.0})
    assert _tensor(ref.structure) == pytest.approx((0.008, 0.007, 0.009, 0, 5e-4, 0))
    # U12 enters a collapsed pair's curve in second order alone
    assert _rwp(ref.evaluate(on_the_mirror)) == pytest.approx(_rwp(res), rel=1e-3)


def test_a_joint_fit_and_its_next_call_keep_the_tensor(on_the_mirror):
    joint = rx.JointRefinement(_tensor_pair(), [_instrument(), _instrument()])
    res = joint.fit([on_the_mirror] * 2, plan=rx.RefinementPlan([LAND]))
    joint.report(0)
    assert _tensor(joint.fitted_structures[1])[3] == U12
    again = joint.fit([on_the_mirror] * 2, plan=rx.RefinementPlan([LAND]))
    assert _rwp(again) == pytest.approx(_rwp(res), rel=1e-6)


@pytest.mark.parametrize("tensor", [True, False])
def test_a_series_carries_a_collapsed_pair(on_the_mirror, truth, tensor):
    """The next pattern counts the pair as the last fit did, and so does its history.

    Before, a pair with no tensor was halved (Rwp 0.175 for 0.0046, B negative),
    and one with a tensor lost its warm start: U13, the mirror's ``adp.3``, was
    written to U12, the general position's.
    """
    data = on_the_mirror if tensor else truth
    series = SequentialRefinement(
        _tensor_pair() if tensor else rx.Structure(phases=[_toy(0.27, occ=0.5, free=None)]),
        _instrument(), history=True)
    res = series.fit([data] * 3, plan=rx.RefinementPlan([LAND]))
    first = _rwp(res.entries[0])
    assert [e.rung for e in res.entries] == ["cold", "warm", "warm"]
    for entry, tree in zip(res.entries, series.trees_, strict=True):
        assert _rwp(entry) == pytest.approx(first, rel=1e-3)
        assert _rwp(replay(tree, entry.node_id, data)) == pytest.approx(
            _rwp(entry), rel=1e-9)
        back = rx.Refinement.from_node(tree, entry.node_id)
        assert _rwp(back.run_stage(data, HOLD)) == pytest.approx(first, rel=1e-3)
    if tensor:
        assert _tensor(series.fitted_structures[-1])[3:5] == (U12, 5e-4)
