"""One structure-solution search scored against several patterns (WP-2345, #2085).

Four things are held.  One pattern through the joint path is that pattern's own
search, bit for bit.  Several patterns' χ² is the weighted sum of the χ² each
cost gives apart.  The joint search uses what each probe sees: on a simulated
Pb-H cell whose X-ray pattern cannot see hydrogen, and on Hill's (1992) PbSO₄
round-robin pair (``tests/data/gsas2_pbso4.gpx``), X-ray Cu Kα and neutron at
1.909 Å.  And lists that do not belong together are refused by name before any
unit runs.

PbSO₄ is judged against the single-crystal coordinates of Miyake et al. (1978)
as Hill's Table 7 prints them, a measurement no powder refinement of these
patterns fed.  The lead and sulfur are held there, so what it measures is the
three oxygens.
"""

from __future__ import annotations

import dataclasses
import sys
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.site_classes import site_classes
from rietx.crystallography.symmetry import resolve_group
from rietx.model import compiled
from rietx.solve import cluster as cl
from rietx.solve import tempering as tp
from rietx.solve import workflow as wf
from rietx.solve.cost import SolveCost
from rietx.solve.moves import Clash, FreeSite, Radiation, Scattering, SearchSpace
from rietx.solve.patterns import JointCost, JointScattering, disagreement, mispaired

sys.path.insert(0, str(Path(__file__).parent))
from test_acceptance_pbso4_round_robin import (  # noqa: E402
    ATOMS,
    GPX,
    NEUTRON_LIMITS,
    XRAY_LIMITS,
    _neutron,
    _single_crystal_structure,
    _xray,
)
from test_solve_engine import _KEYS, PATHS, _p, _priors, _simulate  # noqa: E402
from test_solve_entry import _spec  # noqa: E402

pytestmark = pytest.mark.xdist_group("solve-patterns")

GROUP = "P 1 21/n 1"
CELL = (5.2, 6.4, 7.9, 90.0, 101.0, 90.0)
PB, H = (0.21, 0.13, 0.08), (0.62, 0.31, 0.40)
#: The X-ray pattern's strongest point, in counts.  At 300 the H atom's whole
#: effect on χ² is under :data:`UNSEEN` wherever it sits (measured: 8.1 at most
#: over 200 random positions; 21 at 1 000 counts, 115 at 10 000).
XRAY_COUNTS = 300
#: Δχ² below which one more pattern of the same counts could not tell two
#: positions apart: 3σ of one parameter.
UNSEEN = 9.0
RECOVERY_ANG = 0.10


def _phase(group=GROUP, cell=CELL):
    return rx.Phase(
        name="PbH", space_group=group,
        cell=rx.Cell(**{k: _p(v) for k, v in zip(_KEYS, cell, strict=True)}),
        atoms=[rx.Atom(label=s, species=s, x=_p(x[0]), y=_p(x[1]), z=_p(x[2]), biso=_p(1.0))
               for s, x in (("Pb", PB), ("H", H))], scale=_p(1.0))


def _held(site_class, xyz):
    """``site_class`` with no free direction, at ``xyz``: an atom that scatters
    and does not move."""
    return dataclasses.replace(site_class, point=np.array(xyz, dtype=float),
                               basis=np.zeros((0, 3), dtype=np.int64))


def _instrument(probe: str, wavelength=1.909):
    if probe == "neutron":
        ins = rx.Instrument.constant_wavelength_neutron(wavelength)
    else:
        ins = rx.Instrument.bragg_brentano(radiation=probe)
        ins.source.dispersion = None
    ins.profile.w.value = 0.02
    return ins


def _cost(ins, counts, phase=None, tt=(10.0, 90.0, 0.05)):
    model, v = _simulate(phase or _phase(), ins, tt=tt, counts=counts)
    return SolveCost.from_model(model, v)


class PbH:
    """A heavy atom held and a hydrogen searched, X-ray and neutron patterns
    simulated with one Poisson draw each."""

    def __init__(self):
        self.phase = _phase()
        general = max(site_classes(resolve_group(GROUP, None)), key=lambda c: c.multiplicity)
        self.units = [FreeSite("Pb", _held(general, PB), "Pb", 1.0, 1.0),
                      FreeSite("H", general, "H", 1.0, 1.0)]
        self.space = SearchSpace(self.units, self.phase)
        self.ins = {"xray": _instrument("CuKa"), "neutron": _instrument("neutron")}
        self.cost = {"xray": _cost(self.ins["xray"], XRAY_COUNTS),
                     "neutron": _cost(self.ins["neutron"], 1e4)}

    def scattering(self, probe):
        c = self.cost[probe]
        return Scattering(self.space, c.hkl, c.d,
                          Radiation.from_instrument(self.ins[probe], self.space.species))

    def solve(self, *probes, bare=False, spec=None, **kw):
        cost, ins = [self.cost[p] for p in probes], [self.ins[p] for p in probes]
        if bare:
            (cost,), (ins,) = cost, ins
        return wf.solve_structure(
            cost, self.phase, instrument=ins, priors=_priors(), units=self.units,
            spec=spec or _spec(seeds=(0, 1), control_seeds=(0,), sweeps=1000),
            telemetry=False, **kw)

    def h_distance(self, record):
        """The distance (Å) of the seed's lowest state's H from the true one."""
        best = min(record.polished, key=lambda p: p.j)
        eq = wf._equivalence(self.phase, GROUP)
        got = cl.align(eq, np.array([PB, H]), np.array(best.xyz), ["Pb", "H"])
        return got.rmsd * np.sqrt(2.0)      # one of the two atoms is held


@pytest.fixture(scope="module")
def pbh():
    return PbH()


# ===================================================================================
# the sum
# ===================================================================================
@pytest.mark.parametrize("on", PATHS)
def test_the_joint_chi2_is_the_weighted_sum_of_the_costs_apart(pbh, on):
    was = compiled.set_enabled(on)
    try:
        probes, weights = ("xray", "neutron"), (1.0, 2.5)
        costs = [pbh.cost[p] for p in probes]
        joint = JointCost(tuple(costs), weights)
        sc = JointScattering(pbh.space, costs, [
            Radiation.from_instrument(pbh.ins[p], pbh.space.species) for p in probes])
        xyz = pbh.space.xyz(pbh.space.random(np.random.default_rng(3), 64))
        apart = np.array([pbh.cost[p].chi2_batch(pbh.scattering(p).f2(xyz)) for p in probes])
        f2 = sc.f2(xyz)
        np.testing.assert_allclose(joint.chi2_patterns(f2), apart, rtol=1e-11)
        np.testing.assert_allclose(joint.chi2_batch(f2), apart[0] + 2.5 * apart[1], rtol=1e-11)
        assert joint.chi2_floor == costs[0].chi2_floor + 2.5 * costs[1].chi2_floor
        # the two probes' lists differ, so the cut between them is tested
        assert len(costs[0].d) != len(costs[1].d)
        # and the running sums a move updates stay on a rebuild, as a single list's do
        problem = tp.SearchProblem(pbh.space, sc, joint, Clash.build(pbh.space, _priors()))
        t_top, _ = tp.random_spread(problem, np.random.default_rng(0), n=16)
        ladder = tp.Ladder.planned(t_top, 3, 3, span=30.0, step=(0.05, 1.0))
        run = tp.temper(problem, ladder, seed=0, sweeps=300, swap_every=10, exchange=0.0,
                        refresh_every=100)
        assert run.drift < 1e-9
    finally:
        compiled.set_enabled(was)


def test_dispersion_stays_with_its_own_pattern(pbh):
    """f″ enters the X-ray stretch of the joint list and is 0 over the neutron one."""
    from rietx.schemas.instrument import Dispersion

    xray = pbh.ins["xray"].model_copy(deep=True)
    xray.source.dispersion = Dispersion()
    costs = [pbh.cost["xray"], pbh.cost["neutron"]]
    rads = [Radiation.from_instrument(i, pbh.space.species) for i in (xray, pbh.ins["neutron"])]
    xyz = pbh.space.xyz(pbh.space.random(np.random.default_rng(5), 8))
    joint = JointScattering(pbh.space, costs, rads)
    apart = [Scattering(pbh.space, c.hkl, c.d, r).f2(xyz)
             for c, r in zip(costs, rads, strict=True)]
    assert joint.amp_b is not None
    np.testing.assert_allclose(joint.f2(xyz), np.hstack(apart), rtol=1e-11)


# ===================================================================================
# one pattern is today's search
# ===================================================================================
def test_one_pattern_through_the_joint_path_is_its_own_search_bit_for_bit(pbh):
    c, ins = pbh.cost["neutron"], pbh.ins["neutron"]
    rad = Radiation.from_instrument(ins, pbh.space.species)
    xyz = pbh.space.xyz(pbh.space.random(np.random.default_rng(1), 64))
    one = c.chi2_batch(Scattering(pbh.space, c.hkl, c.d, rad).f2(xyz))
    joint = JointCost((c,), (1.0,))
    assert np.array_equal(joint.chi2_batch(JointScattering(pbh.space, [c], [rad]).f2(xyz)), one)

    bare, listed = pbh.solve("neutron", bare=True), pbh.solve("neutron")
    assert listed.comparable_json() == bare.comparable_json()
    best = bare.candidates[0]
    assert best.pattern_chi2_ratio == [best.chi2_ratio]
    (row,) = bare.patterns
    assert row.weight == 1.0 and row.chi2_floor == bare.chi2_floor == c.chi2_floor


# ===================================================================================
# each probe gives what it sees
# ===================================================================================
def test_the_joint_search_places_an_atom_one_probe_cannot_see(pbh):
    truth = np.array([[PB, H]])
    xyz = pbh.space.xyz(pbh.space.random(np.random.default_rng(0), 200))

    def change(probe):
        sc, c = pbh.scattering(probe), pbh.cost[probe]
        return c.chi2_batch(sc.f2(xyz)) - c.chi2_batch(sc.f2(truth))[0]

    assert np.abs(change("xray")).max() < UNSEEN
    assert change("neutron").min() > 1000.0 * UNSEEN

    spec = _spec(seeds=(0, 1, 2, 3), control_seeds=(), sweeps=1000)
    both = pbh.solve("xray", "neutron", spec=spec)
    assert max(pbh.h_distance(r) for r in both.records) < RECOVERY_ANG
    # the positive arm, and the arm that shows the case is a case
    assert max(pbh.h_distance(r) for r in pbh.solve("neutron", spec=spec).records) < RECOVERY_ANG
    assert min(pbh.h_distance(r) for r in pbh.solve("xray", spec=spec).records) > 1.0


def test_the_answer_reports_each_pattern_beside_the_total(pbh):
    weights = [1.0, 2.5]
    got = pbh.solve("xray", "neutron", weights=weights)
    floors = [pbh.cost["xray"].chi2_floor, pbh.cost["neutron"].chi2_floor]
    assert [p.chi2_floor for p in got.patterns] == floors
    assert [p.weight for p in got.patterns] == weights
    # which ratio is which pattern's is in the answer, not in the caller's memory
    assert [p.radiation.kind for p in got.patterns] == ["xray_cw", "neutron_cw"]
    assert got.patterns[1].radiation.wavelengths == [1.909]
    assert [p.n_reflections for p in got.patterns] == [
        len(pbh.cost[p].d) for p in ("xray", "neutron")]
    assert got.chi2_floor == floors[0] + 2.5 * floors[1]
    for c, e in zip(got.candidates, got.evidence(), strict=True):
        assert e.pattern_chi2_ratio == c.pattern_chi2_ratio and len(c.pattern_chi2_ratio) == 2
        total = sum(w * f * r for w, f, r in zip(weights, floors, c.pattern_chi2_ratio,
                                                 strict=True))
        assert total == pytest.approx(c.chi2_data, rel=1e-12)
    # seeds run as processes give the same answer, each pattern's part included
    parts = [pbh.solve("xray", "neutron", weights=weights,
                       spec=_spec(seeds=s, control_seeds=k, sweeps=1000))
             for s, k in (((0,), ()), ((1,), ()), ((), (0,)))]
    assert wf.merge_seed_results(parts).comparable_json() == got.comparable_json()


def test_a_checkpoint_belongs_to_its_weights(pbh, tmp_path):
    path = tmp_path / "solve.json"
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    first = pbh.solve("xray", "neutron", spec=spec, checkpoint=path)
    again = pbh.solve("xray", "neutron", spec=spec, checkpoint=path)
    assert again.resumed and again.comparable_json() == first.comparable_json()
    with pytest.raises(wf.CheckpointMismatch) as err:
        pbh.solve("xray", "neutron", spec=spec, checkpoint=path, weights=[1.0, 2.0])
    assert err.value.field == "cost" and "weights" in str(err.value)


# ===================================================================================
# what the one-pattern solver checks, over every pattern (WP-1997, #2076 and #2077)
# ===================================================================================
def test_a_structure_with_nothing_to_search_is_scored_over_every_pattern(pbh):
    """Both atoms held: one ``score`` unit, whose χ² is each cost's own at the
    declared weights, evaluated here apart from the solver (#2077)."""
    general = pbh.units[0].site_class
    units = [pbh.units[0], FreeSite("H", _held(general, H), "H", 1.0, 1.0)]
    got = wf.solve_structure(
        [pbh.cost["xray"], pbh.cost["neutron"]], pbh.phase,
        instrument=[pbh.ins["xray"], pbh.ins["neutron"]], priors=_priors(), units=units,
        weights=[1.0, 2.5], spec=_spec(seeds=(0,), control_seeds=(0,), sweeps=1000),
        telemetry=False)
    assert [r.kind for r in got.records] == ["score"]
    truth = np.array([[PB, H]])
    apart = [float(pbh.cost[p].chi2_batch(pbh.scattering(p).f2(truth))[0])
             for p in ("xray", "neutron")]
    (best,), (state,) = got.candidates, got.records[0].polished
    np.testing.assert_allclose(state.chi2_patterns, apart, rtol=1e-11)
    assert best.chi2_data == pytest.approx(apart[0] + 2.5 * apart[1], rel=1e-11)
    np.testing.assert_allclose(
        best.pattern_chi2_ratio,
        [x / pbh.cost[p].chi2_floor for x, p in zip(apart, ("xray", "neutron"), strict=True)],
        rtol=1e-11)
    # the record alone gives the answer back in a merge
    assert wf.merge_seed_results([got]).comparable_json() == got.comparable_json()


def test_a_candidate_group_is_checked_against_every_patterns_list(pbh, monkeypatch):
    """P 1 21 1 allows the h0l, h + l odd, reflections P 1 21/n 1 extinguishes.
    Over the neutron pattern's 22-26° there is none, so only the X-ray
    list shows it, and the refusal names that pattern wherever it stands
    (#2076).  On two lists extracted in P 1 21 1 both groups can be raced."""
    x, n = pbh.ins["xray"], pbh.ins["neutron"]
    pair, both = [_cost(n, 1e4, tt=(22.0, 26.0, 0.05)), pbh.cost["xray"]], [GROUP, "P 1 21 1"]
    assert wf._list_misfit(pair[0], pbh.phase, "P 1 21 1") is None
    monkeypatch.setattr(wf, "_searches", lambda *a, **k: pytest.fail("a search was built"))
    for costs, ins, at in ((pair, [n, x], 1), (pair[::-1], [x, n], 0)):
        with pytest.raises(wf.SolveRefused, match="lowest common list") as err:
            wf.solve_structure(costs, pbh.phase, instrument=ins, priors=_priors(),
                               composition={"Pb": 4, "H": 4}, biso=1.0, space_groups=both,
                               spec=_spec(seeds=(0,), control_seeds=(), sweeps=1000,
                                          race_sweeps=1000), telemetry=False)
        assert f"'P 1 21 1': in pattern {at}, it allows" in str(err.value)
    low = _phase(group="P 1 21 1")
    common = JointCost((_cost(x, XRAY_COUNTS, low), _cost(n, 1e4, low)), (1.0, 1.0))
    wf._refuse_list_misfits(common, low, both)


# ===================================================================================
# the refusals
# ===================================================================================
def _refused(pbh, cost, instrument, monkeypatch, **kw) -> str:
    def ran(*a, **k):                                        # pragma: no cover
        raise AssertionError("a unit ran")

    monkeypatch.setattr(wf, "_run_unit", ran)
    with pytest.raises(wf.SolveRefused) as err:
        wf.solve_structure(cost, pbh.phase, instrument=instrument, priors=_priors(),
                           units=pbh.units, spec=_spec(seeds=(0,), control_seeds=(),
                                                       sweeps=1000), telemetry=False, **kw)
    return str(err.value)


def test_costs_of_another_setting_or_group_are_refused_by_name(pbh, monkeypatch):
    x, n = pbh.ins["xray"], pbh.ins["neutron"]
    swapped = _cost(n, 1e4, _phase(cell=(CELL[2], CELL[1], CELL[0], 90.0, 101.0, 90.0)))
    msg = _refused(pbh, [pbh.cost["xray"], swapped], [x, n], monkeypatch)
    assert "pattern 1's cell (7.9000 6.4000 5.2000" in msg and "in the order c b a" in msg
    # the same cell in a group with fewer absences, or with other multiplicities
    other = _cost(n, 1e4, _phase(group="P 1 2/m 1"))
    msg = _refused(pbh, [pbh.cost["xray"], other], [x, n], monkeypatch)
    assert "different space groups" in msg and "pattern 1's cost holds" in msg
    other = _cost(n, 1e4, _phase(group="P -1"))
    assert "different space groups" in _refused(pbh, [other, pbh.cost["xray"]], [n, x], monkeypatch)


def test_a_permuted_cell_of_one_group_is_seen_where_the_lists_cannot(pbh):
    """In a group whose absences do not name an axis, two settings share one
    list; and any pair of the costs is enough to refuse all of them."""
    n = pbh.ins["neutron"]
    one = _cost(n, 1e4, _phase(group="P 21 21 21", cell=(5.2, 6.4, 7.9, 90.0, 90.0, 90.0)))
    two = _cost(n, 1e4, _phase(group="P 21 21 21", cell=(6.4, 5.2, 7.9, 90.0, 90.0, 90.0)))
    assert "in the order b a c" in disagreement([one, two])
    for costs in ([one, one, two], [two, one, one], [one, two, one]):
        assert "in the order b a c" in disagreement(costs)
    # P n m a names its axes, so one whose a and c cross on cooling is one setting
    warm, cold = (_cost(n, 1e4, _phase(group="P n m a", cell=(*abc, 90.0, 90.0, 90.0)))
                  for abc in ((5.440, 7.680, 5.450), (5.445, 7.660, 5.435)))
    assert disagreement([warm, cold]) is None
    # equal axes are no other order: a tetragonal cell measured twice
    tet = [_cost(n, 1e4, _phase(group="P 4 21 2", cell=(a, a, 7.9, 90.0, 90.0, 90.0)))
           for a in (5.2, 5.211)]
    assert disagreement(tet) is None


def test_two_determinations_of_one_cell_are_reported_and_not_judged(pbh):
    """One phase warm and cold is one structure, and how far apart its cells may
    lie is the caller's to say: both stand in the answer."""
    cold = _phase(cell=(0.98 * CELL[0], CELL[1], CELL[2], 90.0, 101.0, 90.0))
    costs = [pbh.cost["xray"], _cost(pbh.ins["neutron"], 1e4, cold)]
    assert disagreement(costs) is None
    rows = wf._pattern_rows(JointCost(tuple(costs), (1.0, 1.0)),
                            [pbh.ins["xray"], pbh.ins["neutron"]])
    np.testing.assert_allclose([r.cell for r in rows],
                               [CELL, (0.98 * CELL[0], *CELL[1:])], rtol=1e-12)


def test_a_cost_given_another_patterns_instrument_is_refused(pbh, monkeypatch):
    x, n = pbh.ins["xray"], pbh.ins["neutron"]
    costs = [pbh.cost["xray"], pbh.cost["neutron"]]
    msg = _refused(pbh, costs, [n, x], monkeypatch)
    assert "pattern 0's cost was extracted with an X-ray source" in msg and "same order" in msg
    # one pattern makes the same mistake
    assert "a neutron one" in _refused(pbh, costs[0], n, monkeypatch)
    # and two patterns of one probe in the wrong order are told apart by wavelength
    mo = _instrument("MoKa")
    pair = [costs[0], _cost(mo, 1e4)]
    assert mispaired(pair, [x, mo]) is None
    msg = _refused(pbh, pair, [mo, x], monkeypatch)
    assert "extracted at 1.5406 Å, which is instrument 1's wavelength" in msg


def test_the_two_lists_and_the_weights_must_match(pbh, monkeypatch):
    x, n = pbh.ins["xray"], pbh.ins["neutron"]
    costs = [pbh.cost["xray"], pbh.cost["neutron"]]
    assert "cost= is a list and instrument= is not" in _refused(pbh, costs, x, monkeypatch)
    assert "instrument= is a list and cost= is not" in _refused(pbh, costs[0], [x], monkeypatch)
    assert "2 cost(s) and 1 instrument(s)" in _refused(pbh, costs, [x], monkeypatch)
    assert "0 cost(s)" in _refused(pbh, [], [], monkeypatch)
    for bad in ([1.0], [1.0, 0.0], [1.0, -1.0], [1.0, float("nan")], [1.0, float("inf")], 2.0,
                ["a", "b"]):
        assert "one positive number per pattern" in _refused(pbh, costs, [x, n], monkeypatch,
                                                             weights=bad)
    flat = dataclasses.replace(costs[1], chi2_floor=0.0)
    assert "pattern 1's χ² floor is 0" in _refused(pbh, [costs[0], flat], [x, n], monkeypatch)


# ===================================================================================
# PbSO₄, measured
# ===================================================================================
@pytest.mark.slow
def test_pbso4_oxygens_from_xray_and_neutron_in_every_seed():
    costs, instruments, phase = [], [], None
    for scan, build, limits in ((1, _xray, XRAY_LIMITS), (0, _neutron, NEUTRON_LIMITS)):
        data = rx.read_pattern(GPX, scan=scan)
        ref = rx.Refinement(_single_crystal_structure(), build(data), history=False)
        res = ref.fit(data, mode="pawley", two_theta_limits=limits, telemetry=False,
                      plan="mccusker_default")
        assert res.status == "converged"
        costs.append(SolveCost.from_pawley(ref, data))
        instruments.append(ref.fitted_instrument)
        phase = phase or ref.fitted_structure.phases[0]
    truth = {a.label: np.array([a.x.value, a.y.value, a.z.value])
             for a in _single_crystal_structure().phases[0].atoms}
    classes = site_classes(resolve_group(phase.space_group, None))
    mirror = next(c for c in classes if c.dof == 2)
    general = max(classes, key=lambda c: c.multiplicity)
    units = [FreeSite(a.species, general if a.label == "O3" else mirror if a.label[0] == "O"
                      else _held(mirror, truth[a.label]), a.label, 1.0, 1.0)
             for a in phase.atoms]
    got = wf.solve_structure(
        costs, phase, instrument=instruments, priors=_priors(), units=units,
        spec=_spec(seeds=tuple(range(8)), control_seeds=(), sweeps=1000), telemetry=False)

    space = SearchSpace(units, phase)
    assert space.n_par == 7
    group = resolve_group(phase.space_group, None)
    frame = np.linalg.cholesky(space.g).T
    # Pb and S held fix the origin, so an oxygen is compared with the images of
    # the single crystal's, through the group alone and never the normaliser
    from rietx.crystallography.symmetry import site_orbit

    def nearest(xyz):
        out = []
        for i, label in enumerate(ATOMS):
            if label[0] != "O":
                continue
            per = []
            for want in ("O1", "O2", "O3"):
                images = np.asarray(site_orbit(group, truth[want]).images)
                d = images - np.asarray(xyz[i])
                per.append(np.linalg.norm((d - np.rint(d)) @ frame.T, axis=1).min())
            out.append(per)
        return np.array(out)

    worst = []
    for r in got.records:
        d = nearest(min(r.polished, key=lambda p: p.j).xyz)
        # O1 and O2 sit on one class and may come back exchanged
        worst.append(min(max(d[0, 0], d[1, 1]), max(d[0, 1], d[1, 0])))
        worst[-1] = max(worst[-1], d[2, 2])
    print("largest O distance per seed (Å):", np.round(worst, 4))
    print("pattern χ²/floor:", got.candidates[0].pattern_chi2_ratio)
    assert len(worst) == 8 and max(worst) < RECOVERY_ANG
    assert len(got.candidates[0].pattern_chi2_ratio) == 2
