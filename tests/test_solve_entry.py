"""The solve entry point, its answer type, its events and #998's checkpoint (#562 S2b).

Two cases, both synthetic or public: the acridine-shaped rigid fragment of
``tests/test_solve_engine.py`` (P2₁/n, simulated Cu Kα₁,₂ pattern) for the
mechanics, and NAC (11-BM, public) from its Pawley intensities for the
assignment race, which places the composition on every site-class assignment
and never reads the deposited one.

The resume acceptance is #998's, as the issue accepted it on 2026-10-16: a run
stopped by its cancel token at a deterministic point (a ``solve_step`` of a
named unit, never the wall clock) and resumed from its checkpoint returns the
uninterrupted run's candidates and records, compared as the serialised
:class:`~rietx.solve.solution.SolutionResult` (``comparable_json``: all of it
but the wall clock and the provenance).
"""

from __future__ import annotations

import dataclasses
import inspect
import json
import sys
import types
import typing
import urllib.request
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import runs
from rietx.history.events import (
    EVENT_SCHEMA_VERSION,
    KIND_SINCE,
    EventKind,
    EventRecord,
    read_events,
)
from rietx.model import compiled
from rietx.optimize.cancel import CancelToken
from rietx.solve import cluster as cl
from rietx.solve import engines as en
from rietx.solve import workflow as wf
from rietx.solve.chemistry import PriorWeights, SolvePriors
from rietx.solve.cost import SolveCost
from rietx.solve.engines import SolveSpec
from rietx.solve.moves import FragmentUnit, SearchSpace
from rietx.solve.solution import SolutionResult, SolveSpecSpec

sys.path.insert(0, str(Path(__file__).parent))
from test_acceptance_nac import build_nac_inputs  # noqa: E402
from test_solve_engine import (  # noqa: E402
    CLUSTER_TOL,
    EXCHANGE,
    N_RANDOM,
    NAC_COMPOSITION,
    NAC_LIMITS,
    POLISH_ITER,
    REPLICAS,
    SPAN,
    STEP,
    SWAP_EVERY,
    _acr_phase,
    _acr_truth,
    _priors,
    _simulate,
    acridine,
)

pytestmark = pytest.mark.xdist_group("solve-entry")

#: Every search setting, stated: the engine chooses none (``solve.engines``'
#: docstring).  The ladder, move and clustering values are the ones S2a's tests
#: declare beside their measurements (``tests/test_solve_engine.py``).
SETTINGS = dict(engine="tempering", replicas=REPLICAS, race_sweeps=2000, span=SPAN, step=STEP,
                swap_every=SWAP_EVERY, exchange=EXCHANGE, n_random=N_RANDOM,
                cluster_tol=CLUSTER_TOL, polish_maxiter=POLISH_ITER, seed=0)
#: The NAC biso the composition's free sites are placed with (Å²).
NAC_BISO = 1.0


def _spec(**kw) -> SolveSpec:
    return SolveSpec(**{**SETTINGS, **kw})


#: The mechanics run: two seeds and one control seed of 2 000 sweeps, so every
#: unit crosses one rebuild boundary (tempering.REFRESH_EVERY = 1000) inside it.
ACR_SPEC = _spec(seeds=(0, 1), control_seeds=(0,), sweeps=2000, heartbeat_sweeps=250,
                 checkpoint_every_s=0.0)
GROUP = "P 1 21/n 1"


# ===================================================================================
# fixtures
# ===================================================================================
class Acr:
    def __init__(self):
        space = SearchSpace([FragmentUnit(acridine(), biso=3.0)], _acr_phase())
        u = _acr_truth(space)
        self.ins = rx.Instrument.bragg_brentano(radiation="CuKa")
        self.ins.source.dispersion = None
        model, v = _simulate(space.search_phase(space.xyz(u)[0]), self.ins)
        self.cost = SolveCost.from_model(model, v)
        self.phase = _acr_phase()
        self.truth = space.xyz(u)[0]

    def solve(self, spec=ACR_SPEC, **kw):
        kw.setdefault("telemetry", False)
        return wf.solve_structure(self.cost, self.phase, instrument=self.ins, priors=_priors(),
                                  units=[FragmentUnit(acridine(), biso=3.0)], spec=spec, **kw)


@pytest.fixture(scope="module", autouse=True)
def _declared_tier():
    """The compiled tier, declared rather than inherited: ``comparable_json``
    carries ``UnitRecord.compiled``, and a bit-identity assertion says which
    path produced its bytes (tests/CLAUDE.md § A test that pins a number
    declares which path produced it).  On, so ``RIETX_COMPILED=0`` runs the
    same bytes; where the wheel did not load the entry points decline and both
    sides are the numpy path.  Module-scoped so the recorded run below, a
    module fixture too, is built under it."""
    was = compiled.set_enabled(True)
    yield
    compiled.set_enabled(was)


@pytest.fixture(scope="module")
def acr():
    return Acr()


@pytest.fixture(scope="module")
def acr_run(acr, tmp_path_factory):
    """The uninterrupted run, recorded (``rietx watch``'s directory) and streamed."""
    root = tmp_path_factory.mktemp("acr_runs")
    events: list[dict] = []
    was = runs.set_enabled(True)
    try:
        res = acr.solve(events=events.append, telemetry=root, label="acr")
    finally:
        runs.set_enabled(was)
    return res, events, root


def _cancel_at(token, unit_prefix: str, sweep: int):
    def cb(event):
        d = event["data"]
        if (event["kind"] == "solve_step" and d["unit"].startswith(unit_prefix)
                and d["sweep"] == sweep):
            token.cancel()
    return cb


class Nac:
    def __init__(self):
        from rietx.crystallography.site_classes import site_assignments, site_classes
        from rietx.crystallography.symmetry import resolve_group, site_orbit

        data, st, ins = build_nac_inputs()
        ref = rx.Refinement(st, ins, history=False)
        res = ref.fit(data, mode="pawley", two_theta_limits=NAC_LIMITS, telemetry=False,
                      plan="mccusker_default")
        assert res.status == "converged"
        self.cost = SolveCost.from_pawley(ref, data)
        self.phase = ref.fitted_structure.phases[0]
        self.ins = ref.fitted_instrument
        group = resolve_group(self.phase.space_group, self.phase.symmetry_operations)
        classes = site_classes(group)
        truth = {a.label: np.array([a.x.value, a.y.value, a.z.value]) for a in self.phase.atoms}
        want = sorted((a.species, next(i for i, c in enumerate(classes) if c.multiplicity
                                       == site_orbit(group, truth[a.label]).multiplicity))
                      for a in self.phase.atoms)
        self.deposited = [i for i, s in enumerate(site_assignments(classes, NAC_COMPOSITION))
                          if sorted(s.sites) == want]
        self.truth = [(a.species, truth[a.label]) for a in self.phase.atoms]

    def solve(self, spec, priors=None, **kw):
        kw.setdefault("telemetry", False)
        return wf.solve_structure(self.cost, self.phase, instrument=self.ins,
                                  priors=_priors() if priors is None else priors,
                                  composition=NAC_COMPOSITION, spec=spec, biso=NAC_BISO, **kw)

    def rmsd(self, cand) -> float:
        pool: dict[str, list] = {}
        for s, x in self.truth:
            pool.setdefault(s, []).append(x)
        xt = np.array([pool[s].pop(0) for s in cand.species])
        eq = wf._equivalence(self.phase, self.phase.space_group)
        return cl.align(eq, xt, np.array(cand.xyz), list(cand.species)).rmsd


@pytest.fixture(scope="module")
def nac():
    return Nac()


# ===================================================================================
# the answer type
# ===================================================================================
def test_the_answer_carries_no_structure_and_no_grade(acr_run):
    res = acr_run[0]
    assert "structure" not in SolutionResult.model_fields
    assert not hasattr(res, "structure")
    assert res.candidates and all(c.structure.phases[0].atoms for c in res.candidates)
    # machinery only (yue-here/rietx#1224): no grade, no verdict, no singleton accessor
    fields = set(SolutionResult.model_fields) | set(type(res.candidates[0]).model_fields)
    assert not fields & {"confidence", "confidence_caveats", "grade", "caveats",
                         "thresholds_version", "preset"}
    assert not hasattr(res, "best_or_none")


def test_the_candidates_carry_the_engines_evidence(acr, acr_run):
    """The positive arm (two seeds reach the truth), then the same records
    with one seed's dropped: the evidence moves with them, nothing judges."""
    res = acr_run[0]
    lead = res.candidates[0]
    assert lead.n_finders == 2 and lead.seeds == [0, 1]
    assert cl.align(wf._equivalence(acr.phase, GROUP), acr.truth, np.array(lead.xyz),
                    lead.species).rmsd < 0.10
    assert lead.chi2_ratio == pytest.approx(lead.chi2_data / res.chi2_floor, rel=1e-15)
    # the control arm ran: its best reads within the clustering tolerance here
    assert lead.control_chi2_data is not None and lead.control_rmsd_ang is not None
    assert lead.control_rmsd_ang < SETTINGS["cluster_tol"]
    assert not lead.partial and not res.partial
    assert res.spec.to_spec() == ACR_SPEC                     # the result records the spec
    one = wf._assemble(
        phase=res.phase, spec=res.spec.to_spec(), n_reflections=res.n_reflections,
        floor=res.chi2_floor, groups=res.space_groups_searched, races=res.races,
        layouts=res.layouts, records=[r for r in res.records if r.seed_index == 0
                                      or r.kind == "control"], status="done",
        units_not_run=[], timings={}, resumed=False, provenance=res.provenance)
    assert one.candidates[0].n_finders == 1 and one.candidates[0].seeds == [0]


def test_a_run_with_no_control_seeds_reports_no_control_evidence(acr):
    res = acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=1000))
    assert res.candidates
    assert all(c.control_rmsd_ang is None and c.control_chi2_data is None
               for c in res.candidates)
    assert all(c.n_finders == 1 for c in res.candidates)


def _two_groups(res, factor=1.0005):
    """``res``'s records and layouts with a copy of each under a second group,
    every χ² of the copy × ``factor``, so the two groups' candidates interleave."""
    g1, g2 = res.space_groups_searched[0], "P 1 21/c 1"
    copy = [r.model_copy(update={"space_group": g2, "unit": r.unit.replace(g1, g2),
                                 "polished": [p.model_copy(update={"chi2": p.chi2 * factor,
                                                                   "j": p.j * factor})
                                              for p in r.polished]}) for r in res.records]
    return ([g1, g2], res.records + copy,
            res.layouts + [x.model_copy(update={"space_group": g2}) for x in res.layouts])


def test_the_margin_and_the_stream_are_the_answers_across_groups(acr_run):
    """With two groups searched, ``margin_to_next`` is measured to the next
    candidate of the answer whatever its group, and the ``consensus:<group>``
    rows streamed are the answer's evidence rows (pre-review of 2026-11-23,
    findings 1 and 12): the copy at χ² × 1.0005 sits 0.05 % behind each
    original."""
    res = acr_run[0]
    groups, records, layouts = _two_groups(res)
    events = []

    class Stream:
        def emit(self, kind, **data):
            events.append((kind, data))

    from rietx.indexing.engines import Progress
    out = wf._assemble(phase=res.phase, spec=res.spec.to_spec(),
                       n_reflections=res.n_reflections, floor=res.chi2_floor, groups=groups,
                       races=[], layouts=layouts, records=records, status="done",
                       units_not_run=[], timings={}, resumed=False, provenance=res.provenance,
                       progress=Progress(Stream(), total=2))
    c = out.candidates
    assert len(c) == 2 * len(res.candidates) >= 4
    assert [x.rank for x in c] == list(range(1, len(c) + 1))
    assert {x.space_group for x in c[:2]} == set(groups)
    for a, b in zip(c, c[1:]):
        assert a.margin_to_next == pytest.approx((b.chi2_data - a.chi2_data) / a.chi2_data,
                                                 rel=1e-12)
    assert c[0].margin_to_next == pytest.approx(5e-4, rel=1e-6)
    assert c[-1].margin_to_next is None
    streamed = [row for kind, d in events if kind == "stage_end" for row in d["candidates"]]
    assert sorted(streamed, key=lambda r: r["index"]) == [
        r.model_dump(mode="json") for r in out.evidence()]
    # one group: the answer's margin is cluster.rank's
    assert [x.margin_to_next for x in res.candidates][:-1] == [
        (b.chi2_data - a.chi2_data) / a.chi2_data
        for a, b in zip(res.candidates, res.candidates[1:])]


def test_a_candidate_carries_none_of_the_input_phases_atom_declarations(acr, acr_run):
    """The input phase's restraints and rigid bodies name its own atoms, which a
    candidate replaces, so none reaches the candidate's structure: in range
    they would restrain unrelated atoms, out of range they raised after every
    unit had run (pre-review of 2026-11-23, finding 2)."""
    from rietx.schemas.common import Parameter
    from rietx.schemas.structure import Atom, BondRestraint, Structure

    res = acr_run[0]
    atoms = [Atom(label=f"X{i}", species="C", x=Parameter(value=0.01 * i),
                  y=Parameter(value=0.0), z=Parameter(value=0.0)) for i in range(20)]
    n_placed = len(res.layouts[0].atoms)
    assert n_placed < 19
    for i, j in ((0, 1), (18, 19)):
        ph = type(acr.phase).model_validate({
            **acr.phase.model_dump(), "atoms": [a.model_dump() for a in atoms],
            "restraints": [BondRestraint(atom_i=f"X{i}", atom_j=f"X{j}", target=1.4,
                                         sigma=0.01).model_dump()]})
        out = wf._assemble(phase=ph, spec=res.spec.to_spec(), n_reflections=res.n_reflections,
                           floor=res.chi2_floor, groups=res.space_groups_searched, races=[],
                           layouts=res.layouts, records=res.records, status="done",
                           units_not_run=[], timings={}, resumed=False,
                           provenance=res.provenance)
        assert out.candidates
        for cand in out.candidates:
            p = cand.structure.phases[0]
            assert len(p.atoms) == n_placed
            assert p.restraints == [] and p.rigid_bodies == [] and p.distortion_modes is None
            Structure.model_validate(cand.structure.model_dump())


def test_the_control_seeds_run_prior_off_and_feed_the_rank(acr, acr_run, monkeypatch):
    """The control units run with every prior at zero weight, and their
    clusters reach ``rank(control=…)``: a planted control leader that is
    structurally different and better reads as such in the candidate's
    evidence, and nothing caps or grades it."""
    res = acr_run[0]
    ctrl = [r for r in res.records if r.kind == "control"]
    assert [r.seed_index for r in ctrl] == [0] and all(r.polished for r in ctrl)
    seen = {}
    real = cl.rank

    def spy(clusters, **kw):
        seen["control"] = kw.get("control")
        return real(clusters, **kw)

    monkeypatch.setattr(cl, "rank", spy)
    lead = res.candidates[0]
    moved = np.array(lead.xyz) + np.array([0.11, 0.0, 0.0])      # not an equivalent copy
    fake = [r.model_copy(update={"polished": [p.model_copy(update={
        "xyz": moved.tolist(), "chi2": 0.5 * lead.chi2_data, "j": 0.0}) for p in r.polished]})
        if r.kind == "control" else r for r in res.records]
    got = wf._assemble(
        phase=res.phase, spec=res.spec.to_spec(), n_reflections=res.n_reflections,
        floor=res.chi2_floor, groups=res.space_groups_searched, races=res.races,
        layouts=res.layouts, records=fake, status="done", units_not_run=[], timings={},
        resumed=False, provenance=res.provenance)
    assert seen["control"] and seen["control"][0].seeds == (0,)
    c0 = got.candidates[0]
    assert c0.control_chi2_data == pytest.approx(0.5 * lead.chi2_data, rel=1e-12)
    assert c0.control_rmsd_ang > SETTINGS["cluster_tol"]
    assert c0.xyz == lead.xyz and c0.rank == 1                # the evidence moved, nothing else
    # the control problem's clash term is weighted zero, the prior-on one's is not
    searches = wf._searches(acr.cost, acr.phase, acr.ins, _priors(), [GROUP], None,
                            [FragmentUnit(acridine(), biso=3.0)], ACR_SPEC, 1.0)
    assert searches[0].problem.clash.weight > 0.0 == searches[0].control.clash.weight


def test_the_entry_point_chooses_no_search_setting(acr):
    """Every search setting is required (no default anywhere: the spec, its
    request chair, the entry point), and an impossible one is refused by
    name before any unit runs."""
    required = {f.name for f in dataclasses.fields(SolveSpec)
                if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING}
    assert required == set(SETTINGS) | {"seeds", "control_seeds", "sweeps"}
    assert required >= {"span", "step", "swap_every", "exchange", "n_random", "cluster_tol",
                        "polish_maxiter"}
    full = {**SETTINGS, "seeds": (0,), "control_seeds": (), "sweeps": 1000}
    for name in sorted(required):
        with pytest.raises(TypeError, match=name):
            SolveSpec(**{k: v for k, v in full.items() if k != name})
        assert SolveSpecSpec.model_fields[name].is_required()
    # the three defaulted fields are the off state of something that computes nothing
    assert {f.name: f.default for f in dataclasses.fields(SolveSpec) if f.name not in required} \
        == {"heartbeat_sweeps": None, "checkpoint_every_s": 0.0, "total_budget_seconds": None}
    sig = inspect.signature(wf.solve_structure)
    assert sig.parameters["spec"].default is inspect.Parameter.empty
    with pytest.raises(TypeError, match="spec"):
        wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                           units=[FragmentUnit(acridine(), biso=3.0)])
    with pytest.raises(wf.SolveRefused, match="biso"):
        wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                           composition={"C": 4}, spec=SolveSpec(**full))
    bad = {"span": 1.0, "step": (0.0, 1.0), "swap_every": 0, "exchange": 1.5, "n_random": 1,
           "cluster_tol": 0.0, "polish_maxiter": 0, "replicas": 1, "sweeps": 0,
           "race_sweeps": 0}
    for name, value in bad.items():
        with pytest.raises(ValueError, match=name if name != "replicas" else "two replicas"):
            SolveSpec(**{**full, name: value})


def test_every_stated_setting_reaches_the_engine(acr, monkeypatch):
    """Odd values for every search setting, and each engine call receives the
    spec's own: the entry point substitutes none."""
    from rietx.solve import tempering as tp

    spec = _spec(seeds=(0,), control_seeds=(0,), sweeps=1000, replicas=4, span=17.0,
                 step=(0.07, 0.9), swap_every=7, exchange=0.25, n_random=11, cluster_tol=0.29,
                 polish_maxiter=13)
    seen: dict[str, set] = {}

    def spy(mod, name, keys):
        real = getattr(mod, name)

        def f(*a, **kw):
            for k in keys:
                seen.setdefault(f"{name}.{k}", set()).add(
                    tuple(kw[k]) if isinstance(kw[k], (tuple, list)) else kw[k])
            return real(*a, **kw)
        monkeypatch.setattr(mod, name, f)

    spy(tp, "random_spread", ["n"])
    spy(tp, "temper", ["swap_every", "exchange"])
    spy(tp, "polish", ["maxiter"])
    spy(cl, "cluster", ["tol"])
    real_planned = tp.Ladder.planned

    def planned(t_top, n_par, n_replicas, **kw):
        seen.setdefault("planned", set()).add((n_replicas, kw["span"], tuple(kw["step"])))
        return real_planned(t_top, n_par, n_replicas, **kw)
    monkeypatch.setattr(tp.Ladder, "planned", staticmethod(planned))
    acr.solve(spec)
    assert seen == {"random_spread.n": {11}, "temper.swap_every": {7}, "temper.exchange": {0.25},
                    "polish.maxiter": {13}, "cluster.tol": {0.29},
                    "planned": {(4, 17.0, (0.07, 0.9))}}


def test_a_seed_or_a_count_that_is_not_a_whole_number_is_refused_before_any_unit(acr):
    """A negative seed index or base seed, or a fractional replica or heartbeat
    count, is refused by ``SolveSpec`` by name, never by numpy's generator
    once the unit starts (pre-review of 2026-11-23, finding 7)."""
    full = {**SETTINGS, "seeds": (0,), "control_seeds": (), "sweeps": 1000}
    bad = {"seeds": (-1,), "control_seeds": (-2,), "seed": -1, "replicas": 2.5,
           "heartbeat_sweeps": 1.5}
    for name, value in bad.items():
        with pytest.raises(ValueError, match=name):
            SolveSpec(**{**full, name: value})
    # race_sweeps is the race's: a units= run never races, so it is not refused there
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000, race_sweeps=1500)
    assert acr.solve(spec).status == "done"
    with pytest.raises(wf.SolveRefused, match="race_sweeps"):
        wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                           composition={"C": 4}, biso=1.0, spec=spec)


def test_an_empty_space_group_list_is_refused_not_read_as_the_default(acr):
    """``space_groups=[]`` (a filter that matched nothing) is refused by name
    before any unit runs, where ``None`` searches the phase's own group; an
    empty generator is refused alike (round 3, item 1)."""
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    for empty in ([], (), iter(())):
        with pytest.raises(wf.SolveRefused, match="space_groups"):
            wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                               composition={"C": 4}, biso=1.0, spec=spec,
                               space_groups=empty)


def test_a_repeated_or_bare_space_group_is_refused_before_any_unit_runs(acr):
    """A group named twice would race against itself (a ``units=`` search then
    crashed in ``RaceRound`` after the race ran), so it is refused by name beside
    the empty list (Yue, round 4, item 1); a bare string, which reads character by
    character, is refused with the real mistake named.  Control: one group, named
    once, is not refused at this gate."""
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    own = acr.phase.space_group
    for groups, match in (([own, own], "more than once"),
                          (("P 1 21/n 1", "P 1 21/n 1"), "more than once"),
                          (own, "list of symbols")):
        with pytest.raises(wf.SolveRefused, match=match):
            wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                               units=[], biso=1.0, spec=spec, space_groups=groups)
        with pytest.raises(wf.SolveRefused, match=match):
            wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins, priors=_priors(),
                               composition={"C": 4}, biso=1.0, spec=spec, space_groups=groups)
    assert wf._repeated_groups(["P 1 21/n 1", "P 1 21/c 1"]) == []
    assert wf._repeated_groups(["P 1 21/n 1", "P 1 21/n 1"]) == ["P 1 21/n 1"]


def test_the_units_gate_reads_a_spelling_of_the_phases_own_group_as_that_group(acr, monkeypatch):
    """Round 5, item 1: ``space_groups=["P 21/n"]`` with ``units=`` is the phase's
    own ``P 1 21/n 1``, so it passes the gate (a sentinel raised by ``_searches``
    shows it did); ``P 1 21/c 1`` is another setting and is still refused.  The
    repeated-group message names the first spelling beside the second (round 5,
    follow-up 1)."""
    class Passed(Exception):
        pass

    def stop(*args, **kwargs):
        raise Passed

    monkeypatch.setattr(wf, "_searches", stop)
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    kw = dict(instrument=acr.ins, priors=_priors(), units=[], biso=1.0, spec=spec)
    assert acr.phase.space_group == "P 1 21/n 1"
    with pytest.raises(Passed):
        wf.solve_structure(acr.cost, acr.phase, space_groups=["P 21/n"], **kw)
    with pytest.raises(wf.SolveRefused, match="declared units sit on one group"):
        wf.solve_structure(acr.cost, acr.phase, space_groups=["P 1 21/c 1"], **kw)
    with pytest.raises(wf.SolveRefused,
                       match=r"'P 21/n' \(the same group as 'P 1 21/n 1'\)"):
        wf.solve_structure(acr.cost, acr.phase, space_groups=["P 1 21/n 1", "P 21/n"], **kw)


def test_a_spelling_of_the_phases_own_group_reuses_the_phase(acr, acr_run):
    """Round 6, follow-up 2: ``_group_phase`` compares through ``_setting``, the key
    the units gate reads, so ``"P 21/n"`` reuses the ``P 1 21/n 1`` phase instead of
    copying it; another setting is still a copy in that setting.  A candidate built
    under the short spelling carries it, as the records do, and is otherwise the
    candidate built under the phase's own."""
    assert acr.phase.space_group == GROUP
    assert wf._group_phase(acr.phase, "P 21/n") is acr.phase
    other = wf._group_phase(acr.phase, "P 1 21/c 1")
    assert other is not acr.phase and other.space_group == "P 1 21/c 1"
    res = acr_run[0]
    layout, xyz = res.layouts[0], res.candidates[0].xyz
    own = wf._candidate_structure(acr.phase, GROUP, layout, xyz).phases[0]
    short = wf._candidate_structure(acr.phase, "P 21/n", layout, xyz).phases[0]
    assert short.space_group == "P 21/n"
    assert short.model_copy(update={"space_group": GROUP}) == own


def test_equal_priors_fingerprint_alike(acr):
    """The spec fingerprint reads the priors by value: two equal priors whose
    ``cn`` was built in another order, or whose σ is a numpy float, resume
    each other's checkpoint; another ``cn`` does not (finding 9)."""
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)

    def fp(**kw):
        return wf.spec_fingerprint(spec, acr.phase, [], _priors(**kw))

    one = fp(cn={"C": 3, "N": 3})
    assert fp(cn={"N": 3, "C": 3}) == one
    assert wf.spec_fingerprint(spec, acr.phase, [], dataclasses.replace(
        _priors(cn={"C": 3, "N": 3}), sigma=np.float64(_priors().sigma))) == one
    assert fp(cn={"C": 4, "N": 3}) != one


def test_the_spec_and_its_request_chair_are_each_others_inverse():
    assert ACR_SPEC.to_spec_spec().to_spec() == ACR_SPEC
    assert SolveSpecSpec.model_validate_json(ACR_SPEC.to_spec_spec().model_dump_json()
                                             ).to_spec() == ACR_SPEC
    odd = _spec(seeds=(3, 1), control_seeds=(), sweeps=7, total_budget_seconds=9.0, seed=5)
    assert odd.to_spec_spec().to_spec() == odd
    assert odd.seeds == (1, 3)
    assert set(SolveSpecSpec.model_fields) == {f.name for f in dataclasses.fields(SolveSpec)}


def test_solve_field_defaults_are_the_schemas_own():
    from rietx.help import SOLVE_FIELD_HELP

    wrong = []
    for name, field in SolveSpecSpec.model_fields.items():
        value = None if field.is_required() else field.get_default(call_default_factory=True)
        quoted = None if value is None else json.dumps(value)
        if SOLVE_FIELD_HELP[name].default != quoted:
            wrong.append((name, SOLVE_FIELD_HELP[name].default, quoted))
    assert not wrong


def test_engines_and_capabilities_quote_the_live_registry():
    from rietx.capabilities import Capabilities, capabilities
    from rietx.help import SOLVE_FIELD_HELP

    caps = capabilities()
    assert [e.name for e in caps.solve_engines] == list(en.engine_names()) == ["tempering"]
    assert set(SOLVE_FIELD_HELP) == set(SolveSpecSpec.model_fields)
    # no preset and no grade contract: those are the heuristic's (#1224)
    assert not {n for n in Capabilities.model_fields if n.startswith("solve_")} - {"solve_engines"}


# ===================================================================================
# events
# ===================================================================================
def test_the_stream_carries_the_run_its_units_and_the_heartbeat(acr_run):
    res, events, _root = acr_run
    kinds = [e["kind"] for e in events]
    assert kinds[0] == "solve_start" and kinds[-1] == "solve_end"
    starts = [e["data"]["stage"] for e in events if e["kind"] == "stage_start"]
    ends = [e["data"]["stage"] for e in events if e["kind"] == "stage_end"]
    units = [r.unit for r in res.records]
    assert starts == ends == units + [f"consensus:{GROUP}"]
    for uid in units:
        sweeps = [e["data"]["sweep"] for e in events
                  if e["kind"] == "solve_step" and e["data"]["unit"] == uid]
        # at least every heartbeat_sweeps: no gap longer than that, from 0 to the end
        assert np.max(np.diff([0] + sweeps)) <= ACR_SPEC.heartbeat_sweeps
        assert sweeps[-1] == ACR_SPEC.sweeps
    cons = [e for e in events if e["kind"] == "stage_end"][-1]["data"]
    assert cons["candidates"] == [r.model_dump(mode="json") for r in res.evidence()]
    end = events[-1]["data"]
    assert end["status"] == "done" and end["n_candidates"] == len(res.candidates)
    # the ladder is indexed: index runs 1..n and n_stages is the run's unit count
    idx = [e["data"]["index"] for e in events if e["kind"] == "stage_end"]
    assert idx == list(range(1, len(idx) + 1))
    assert {e["data"]["n_stages"] for e in events if e["kind"] == "stage_end"} == {len(idx)}


def test_read_events_validates_the_version_against_the_kind(tmp_path, acr_run):
    assert set(KIND_SINCE) == set(typing.get_args(EventKind))
    root = acr_run[2]
    (run,) = runs.discover(root)
    got = read_events(run.path / runs.EVENTS_FILE)
    assert {e.kind for e in got} >= {"solve_start", "solve_step", "solve_end"}
    assert {e.v for e in got} == {EVENT_SCHEMA_VERSION}
    with pytest.raises(ValueError, match="arrived in version 4"):
        EventRecord.model_validate({"v": "3", "t": 1.0, "kind": "solve_step"})
    with pytest.raises(ValueError, match="whole number"):
        EventRecord.model_validate({"v": "four", "t": 1.0, "kind": "fit_start"})
    EventRecord.model_validate({"v": "2", "t": 1.0, "kind": "fit_start"})   # older logs read
    bad = tmp_path / "old.jsonl"
    bad.write_text(json.dumps({"record": "event", "v": "3", "t": 1.0, "kind": "solve_end",
                               "data": {}}) + "\n", encoding="utf-8")
    with pytest.raises(ValueError):
        read_events(bad)


def test_rietx_watch_renders_a_recorded_runs_ladder(acr_run):
    from rietx.watch import serve

    res, _events, root = acr_run
    server = serve(root, port=0, block=False)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        (row,) = json.loads(urllib.request.urlopen(base + "/api/runs", timeout=5).read())["runs"]
        tail = json.loads(urllib.request.urlopen(
            base + f"/api/run/{row['run_id']}/events", timeout=5).read())
    finally:
        server.shutdown()
        server.server_close()
    st = row["status"]
    n = len(res.records) + 1
    assert (st["state"], st["stage"], st["index"], st["n_stages"]) == (
        "done", f"consensus:{GROUP}", n, n)
    assert row["label"] == "acr"
    kinds = {e.get("kind") for e in tail["events"]}
    assert {"solve_start", "stage_start", "solve_step", "stage_end", "solve_end"} <= kinds


def test_rietx_events_names_a_solves_units(acr_run):
    """#1262 round 2, follow-up: ``rietx events`` on a solve log counts the solve,
    its units and its heartbeats from the log, and its line no longer reads
    ``fits 0 (0 ended)``; the table names each unit."""
    from rietx.history.aggregate import summarize_events

    res, events, root = acr_run
    (run,) = runs.discover(root)
    summary = summarize_events(run.path)
    (one,) = summary.runs
    units = [r.unit for r in res.records] + [f"consensus:{GROUP}"]
    assert (one.n_solves, one.n_solves_ended, one.solve_statuses) == (1, 1, {"done": 1})
    assert one.n_solve_steps == sum(e["kind"] == "solve_step" for e in events)
    assert one.n_fits == 0 and one.n_stage_ends == one.n_stage_starts == len(units)
    assert [s.stage for s in one.stages] == units
    text = str(summary)
    assert "fits 0" not in text
    assert (f"solves 1 (1 ended: done 1)   units {len(units)} ended ({len(units)} started)"
            f"   heartbeats {one.n_solve_steps}") in text
    assert "  unit " in text and "  stage " not in text
    # no column or line that a solve's units cannot fill
    assert "evals" not in text and "termination" not in text


def test_a_stop_from_watch_returns_what_the_run_has(acr, tmp_path):
    """The run directory's stop request reaches the solve through the token
    ``runs.attach_cancel`` hands it: the run returns its best-so-far."""
    asked = {}

    def cb(event):
        if event["kind"] == "solve_step" and not asked:
            (run,) = runs.discover(tmp_path)
            asked["dir"] = runs.request_cancel(run.path, who="test").parent
    was = runs.set_enabled(True)
    try:
        res = acr.solve(events=cb, telemetry=tmp_path)
    finally:
        runs.set_enabled(was)
    assert res.status == "cancelled" and res.partial
    assert res.records[0].stopped == "cancelled" and res.records[0].polished
    assert res.candidates and all(c.partial for c in res.candidates)
    assert res.units_not_run
    (run,) = runs.discover(tmp_path)
    assert run.status.state == "cancelled" and run.status.cancelled_by == "test"


# ===================================================================================
# #998: checkpoint, resume, partial
# ===================================================================================
@pytest.mark.parametrize("unit, sweep", [("seed:", 1500), ("control:", 1000)],
                         ids=["mid-period", "on-a-boundary"])
def test_an_interrupted_run_resumes_byte_identical(acr, acr_run, tmp_path, unit, sweep):
    """#998's acceptance: stopped by the cancel token at a named sweep of a
    named unit, resumed from the checkpoint, the same bytes as the
    uninterrupted run."""
    whole = acr_run[0]
    ck = tmp_path / "solve.ckpt"
    token = CancelToken()
    target = f"{unit}{GROUP}:s1" if unit == "seed:" else f"{unit}{GROUP}:s0"
    cut = acr.solve(checkpoint=ck, cancel=token, events=_cancel_at(token, target, sweep))
    assert cut.status == "cancelled" and cut.partial
    assert any(r.stopped == "cancelled" for r in cut.records)
    assert cut.candidates and all(c.partial for c in cut.candidates)
    saved = json.loads(ck.read_text(encoding="utf-8"))
    assert saved["current"]["unit"] == target
    assert saved["current"]["state"]["done"] == (sweep // 1000) * 1000
    events: list[dict] = []
    again = acr.solve(checkpoint=ck, events=events.append)
    assert again.resumed and again.status == "done"
    assert again.comparable_json() == whole.comparable_json()
    # the ladder counts the units the checkpoint held: the last pair is n of n
    last = [e["data"] for e in events if e["kind"] == "stage_end"][-1]
    assert last["index"] == last["n_stages"]


def test_a_throttled_checkpoint_resumes_to_the_same_answer(acr, acr_run, tmp_path):
    """``checkpoint_every_s`` throttles writes and decides nothing a unit computes:
    cut mid-seed at 3 600 s, resumed, every field but the spec (which holds the
    throttle) equals the uninterrupted run's.  The stop writes past the throttle,
    so the in-flight seed resumes from its last boundary (sweep 1 000), not from
    sweep 0 (#1262 round 2, follow-up)."""
    def answer(res):
        return res.model_dump_json(exclude={"timings", "provenance", "resumed", "spec"})
    spec = dataclasses.replace(ACR_SPEC, checkpoint_every_s=3600.0)
    assert spec.checkpoint_every_s != ACR_SPEC.checkpoint_every_s
    ck = tmp_path / "throttled.ckpt"
    token = CancelToken()
    target = f"seed:{GROUP}:s1"
    cut = acr.solve(spec, checkpoint=ck, cancel=token, events=_cancel_at(token, target, 1500))
    assert cut.status == "cancelled" and cut.partial
    saved = json.loads(ck.read_text(encoding="utf-8"))
    assert saved["current"] is not None and saved["current"]["unit"] == target
    assert saved["current"]["state"]["done"] == 1000
    events: list[dict] = []
    again = acr.solve(spec, checkpoint=ck, events=events.append)
    assert again.resumed and again.status == "done"
    assert answer(again) == answer(acr_run[0])
    # the resumed seed ran only its last 1 000 sweeps
    steps = [e["data"]["sweep"] for e in events
             if e["kind"] == "solve_step" and e["data"]["unit"] == target]
    assert steps and min(steps) > 1000


def test_a_finished_checkpoint_returns_the_run_without_running_it(acr, acr_run, tmp_path):
    ck = tmp_path / "done.ckpt"
    first = acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=1000, heartbeat_sweeps=250),
                      checkpoint=ck)
    events: list[dict] = []
    again = acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=1000, heartbeat_sweeps=250),
                      checkpoint=ck, events=events.append)
    assert again.comparable_json() == first.comparable_json()
    assert not [e for e in events if e["kind"] == "solve_step"]


def test_a_mismatched_checkpoint_is_refused_by_name(acr, tmp_path):
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    ck = tmp_path / "m.ckpt"
    acr.solve(spec, checkpoint=ck)
    # the cost: one reflection's b moved
    other = SolveCost(**{**acr.cost.__dict__, "b": acr.cost.b * (1 + 1e-9)})
    with pytest.raises(wf.CheckpointMismatch) as err:
        wf.solve_structure(other, acr.phase, instrument=acr.ins, priors=_priors(),
                           units=[FragmentUnit(acridine(), biso=3.0)], spec=spec,
                           checkpoint=ck, telemetry=False)
    assert err.value.field == "cost"
    # the spec: another sweep count, another search setting, and another prior
    with pytest.raises(wf.CheckpointMismatch) as err:
        acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=2000), checkpoint=ck)
    assert err.value.field == "spec"
    with pytest.raises(wf.CheckpointMismatch) as err:
        acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=1000, exchange=0.2), checkpoint=ck)
    assert err.value.field == "spec"
    with pytest.raises(wf.CheckpointMismatch) as err:
        wf.solve_structure(acr.cost, acr.phase, instrument=acr.ins,
                           priors=SolvePriors(weights=PriorWeights(coordination=0.0),
                                              sigma=0.2, fraction=0.8),
                           units=[FragmentUnit(acridine(), biso=3.0)], spec=spec,
                           checkpoint=ck, telemetry=False)
    assert err.value.field == "spec"
    # the version
    bumped = tmp_path / "v.ckpt"
    payload = json.loads(ck.read_text(encoding="utf-8"))
    payload["package_version"] = "0.0.0-other"
    bumped.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(wf.CheckpointMismatch) as err:
        acr.solve(spec, checkpoint=bumped)
    assert err.value.field == "version"
    # what decides only when the run writes, talks or stops may change
    acr.solve(_spec(seeds=(0,), control_seeds=(), sweeps=1000, heartbeat_sweeps=100,
                    checkpoint_every_s=5.0, total_budget_seconds=1e6), checkpoint=ck)


def test_a_checkpoint_of_the_old_format_is_refused(acr, tmp_path):
    """A ``/1`` file of this same package version, which a development install can
    hold: its records lack each pattern's chi2 (WP-2345)."""
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000)
    ck = tmp_path / "old.ckpt"
    acr.solve(spec, checkpoint=ck)
    payload = json.loads(ck.read_text(encoding="utf-8"))
    assert payload["format"] == "rietx-solve-checkpoint/2"
    payload["format"] = "rietx-solve-checkpoint/1"
    ck.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(wf.CheckpointMismatch) as err:
        acr.solve(spec, checkpoint=ck)
    assert err.value.field == "version"
    message = str(err.value)
    assert "written by 'rietx-solve-checkpoint/1'" in message
    assert "this run is 'rietx-solve-checkpoint/2'" in message
    assert "Delete it to start again" in message


def test_a_killed_checkpoint_write_leaves_the_last_one_whole(tmp_path, monkeypatch):
    ck = tmp_path / "a.ckpt"
    wf.write_checkpoint(ck, {"n": 1, "pad": "x" * 5000})
    before = ck.read_bytes()

    def torn(obj, fh):
        fh.write(json.dumps(obj)[:100])
        raise KeyboardInterrupt("killed mid-write")

    monkeypatch.setattr(wf.json, "dump", torn)
    with pytest.raises(KeyboardInterrupt):
        wf.write_checkpoint(ck, {"n": 2, "pad": "y" * 5000})
    assert ck.read_bytes() == before
    assert json.loads(before)["n"] == 1
    assert [p.name for p in tmp_path.iterdir()] == ["a.ckpt"]


def test_the_assignment_race_resumes_byte_identical(nac, tmp_path):
    """A stop inside the race's third round, which continues each chain from
    its second-round state, resumes to the same bytes.

    The clash term is weighted 0, so the race runs on the data term alone.
    Its numpy path is ~95 % of a NAC sweep (``chemistry.site_clash``) wherever
    the compiled ``solve_clash`` declines, as on CI's ``[dev]`` install; the
    three runs below took 683 s there (CI py3.11, 2026-10-31) and 9.6 s
    without it.  A resume with the clash term on is the acridine test's
    (``test_an_interrupted_run_resumes_byte_identical``, weight 1); what is
    the race's own, the round hand-over and the stop inside a round, does not
    read the term."""
    spec = _spec(seeds=(0,), control_seeds=(), sweeps=1000, race_sweeps=1000,
                 heartbeat_sweeps=500)
    data_only = _priors(PriorWeights(clash=0.0, coordination=0.0))
    events: list[dict] = []
    whole = nac.solve(spec, priors=data_only, events=events.append)
    assert len(whole.races[0].rounds) == 3
    third = whole.races[0].rounds[2]
    assert third.sweeps == 4000 and len(third.ran) == 2
    # a round continues each chain from where the last stopped, never from a new start
    for k, start in ((1, 1000), (2, 2000)):
        for a in whole.races[0].rounds[k].ran:
            uid = f"race:{nac.phase.space_group}:a{a}:r{k}"
            first = min(e["data"]["sweep"] for e in events
                        if e["kind"] == "solve_step" and e["data"]["unit"] == uid)
            assert first == start + spec.heartbeat_sweeps
    ck = tmp_path / "race.ckpt"
    token = CancelToken()
    target = f"race:{nac.phase.space_group}:a{third.ran[1]}:r2"
    cut = nac.solve(spec, priors=data_only, checkpoint=ck, cancel=token,
                    events=_cancel_at(token, target, 3500))
    assert cut.status == "cancelled" and cut.races[0].winner is None
    assert json.loads(ck.read_text(encoding="utf-8"))["current"]["state"]["done"] == 3000
    again = nac.solve(spec, priors=data_only, checkpoint=ck)
    assert again.comparable_json() == whole.comparable_json()


# ===================================================================================
# seeds as processes
# ===================================================================================
def test_merged_seed_results_equal_the_in_process_run(acr, acr_run, tmp_path):
    whole = acr_run[0]
    paths = []
    for seeds, controls in (((0,), ()), ((1,), ()), ((), (0,))):
        r = acr.solve(_spec(seeds=seeds, control_seeds=controls, sweeps=2000,
                            heartbeat_sweeps=250))
        p = tmp_path / f"part{len(paths)}.json"
        p.write_text(r.model_dump_json(), encoding="utf-8")
        paths.append(p)
    merged = wf.merge_seed_results(paths)
    assert merged.comparable_json() == whole.comparable_json()
    with pytest.raises(ValueError, match="not seeds of one run"):
        wf.merge_seed_results([paths[0], whole.model_copy(update={"chi2_floor": 1.0})])


def test_no_two_ladders_share_a_generator_however_many_assignments(acr, monkeypatch):
    """A ladder's generator is derived from its kind, its assignment index and its
    group index, each its own entry of the seed sequence, so a group of 1 584
    assignments (Ti4 O8 in P-1) or 5 280 (Cu2 S2 O18) cannot meet its control
    ladders or the next group's.  The old key, 1000·group + assignment and
    500 + that, put the 501st assignment's problem ladder on the 1st's
    control ladder."""
    from rietx.crystallography.site_classes import site_classes
    from rietx.crystallography.symmetry import resolve_group

    # a class with a free parameter: one with none is scored, never laddered (#2077)
    free = next(i for i, c in enumerate(site_classes(resolve_group(GROUP))) if c.dof > 0)
    one = types.SimpleNamespace(sites=[("C", free)])
    monkeypatch.setattr(wf, "site_assignments", lambda classes, comp: [one] * 1584)
    seen: list[tuple[str, int, int, int]] = []

    def spy(problem, spec, kind, index, group):
        seen.append((kind, index, group, en.unit_seed(spec, kind, index, group)))

    monkeypatch.setattr(wf, "_ladder", spy)
    out = wf._searches(acr.cost, acr.phase, acr.ins, _priors(), [GROUP, GROUP],
                       {"C": 1}, None, ACR_SPEC, 1.0)
    assert len(out) == 2 * 1584 and len(seen) == 2 * len(out)
    assert {k for k, *_ in seen} == {"ladder", "control_ladder"}
    assert len({(k, i, g) for k, i, g, _ in seen}) == len(seen)
    assert len({sd for *_, sd in seen}) == len(seen), "two ladders share a generator"


# ===================================================================================
# an assignment with no free parameter (#2077)
# ===================================================================================
class CsCl:
    """A CsCl-type SrO toy in P4/m, Sr on 1a and O on 1d: no free coordinate.
    Its random structures are all one structure, so the J spread a ladder is
    planned from is 0, and on main the run raised before any search."""

    def __init__(self):
        from rietx.model.forward import compile_model
        from rietx.params.vector import ParameterTable

        self.ins = rx.Instrument.bragg_brentano(radiation="CuKa1")
        self.ins.source.dispersion = None
        p = lambda v: rx.Parameter(value=float(v))  # noqa: E731
        cell = rx.Cell(a=p(3.6), b=p(3.6), c=p(3.9), alpha=p(90), beta=p(90), gamma=p(90))
        atoms = [rx.Atom(label="Sr1", species="Sr", x=p(0), y=p(0), z=p(0), biso=p(1.0)),
                 rx.Atom(label="O1", species="O", x=p(.5), y=p(.5), z=p(.5), biso=p(1.0))]
        self.phase = rx.Phase(name="t", space_group="P 4/m", cell=cell, atoms=atoms,
                              scale=p(1.0))
        st = rx.Structure(phases=[self.phase])
        tab = ParameterTable(st, self.ins)
        v = tab.decode(tab.x0())
        t = np.arange(15.0, 120.0, 0.02)
        flat = rx.PatternData(two_theta=list(t), intensity=list(np.ones_like(t)))
        y = np.asarray(compile_model(st, self.ins, flat, mode="rietveld").evaluate(v))
        y = y / y.max() * 1e4 + 300.0
        yo = np.random.default_rng(0).poisson(y).astype(float)
        data = rx.PatternData(two_theta=list(t), intensity=list(yo),
                              sigma=list(np.sqrt(np.maximum(yo, 1))))
        self.cost = SolveCost.from_model(compile_model(st, self.ins, data, mode="rietveld"), v)

    def solve(self, **kw):
        kw.setdefault("telemetry", False)
        return wf.solve_structure(self.cost, self.phase, instrument=self.ins, priors=_priors(),
                                  spec=_spec(seeds=(0,), control_seeds=(0,), sweeps=1000,
                                             race_sweeps=1000), **kw)

    def scored_once(self, xyz) -> float:
        """χ²/floor of the fixed truth, evaluated directly: the issue's number."""
        from rietx.crystallography.site_classes import site_classes
        from rietx.crystallography.symmetry import resolve_group
        from rietx.solve.moves import FreeSite, Radiation, Scattering

        gen = site_classes(resolve_group("P 1"))[0]
        p1 = self.phase.model_copy(update={"space_group": "P 1"}, deep=True)
        space = SearchSpace([FreeSite("Sr", gen, "Sr1", 1.0, 1.0),
                             FreeSite("O", gen, "O1", 1.0, 1.0)], p1)
        sc = Scattering(space, self.cost.hkl, self.cost.d,
                        Radiation.from_instrument(self.ins, space.species))
        chi2, _ = self.cost.chi2(sc.f2(space.xyz(np.array([np.ravel(xyz)])))[0])
        return chi2 / self.cost.chi2_floor


@pytest.fixture(scope="module")
def cscl():
    return CsCl()


def test_an_assignment_with_no_free_parameter_is_scored_once_and_listed(cscl):
    """All 12 assignments of SrO in P4/m are fixed: each is one ``score``
    unit, none is raced or tempered, and the truth leads at the χ²/floor it
    scores when evaluated directly (1.0057 in the issue)."""
    res = cscl.solve(composition={"Sr": 1, "O": 1}, biso=1.0)
    assert res.status == "done" and not res.races
    assert [r.kind for r in res.records] == ["score"] * 12
    assert all(r.t_top is None and r.rng_seed is None and r.temperatures == []
               for r in res.records)
    assert len(res.candidates) == 12 and res.seeds_run == [] == res.control_seeds_run
    lead = res.candidates[0]
    assert lead.chi2_ratio == pytest.approx(cscl.scored_once(lead.xyz), rel=1e-12)
    assert lead.chi2_ratio == pytest.approx(1.0057, abs=5e-5)
    assert lead.n_finders == 0 and lead.seeds == [] and lead.control_rmsd_ang is None
    assert sorted(lead.species) == ["O", "Sr"]
    assert [c.rank for c in res.candidates] == list(range(1, 13))


def test_a_mixed_composition_scores_the_fixed_and_races_the_rest(cscl, tmp_path):
    """SrO₂ in P4/m: 28 assignments, 20 fixed.  The 20 are scored once; the
    race and the seeds run on the 8 with a free parameter, as before.  A
    ``score`` unit is one evaluation and is not checkpointed, so the file holds
    the kinds of unit it held before, and a resume returns the same answer."""
    ck = tmp_path / "mixed.ckpt"
    res = cscl.solve(composition={"Sr": 1, "O": 2}, biso=1.0, checkpoint=ck)
    kinds = [r.kind for r in res.records]
    assert res.status == "done" and kinds.count("score") == 20
    assert res.races[0].n_assignments == 8 and len(res.races[0].rounds[0].ran) == 8
    scored = {r.assignment for r in res.records if r.kind == "score"}
    assert res.races[0].winner not in scored
    assert sum(c.n_finders == 0 for c in res.candidates) == 20
    assert {c.assignment for c in res.candidates if c.n_finders > 0} == {res.races[0].winner}
    payload = json.loads(ck.read_text(encoding="utf-8"))
    assert {u.split(":")[0] for u in payload["finished"]} == {"race", "seed", "control"}
    # as if stopped before its control seed
    payload["finished"] = {u: v for u, v in payload["finished"].items()
                           if not u.startswith("control")}
    ck.write_text(json.dumps(payload), encoding="utf-8")
    again = cscl.solve(composition={"Sr": 1, "O": 2}, biso=1.0, checkpoint=ck)
    assert again.resumed and again.comparable_json() == res.comparable_json()


def test_declared_units_with_no_free_parameter_are_scored_once(cscl):
    from rietx.crystallography.site_classes import site_classes
    from rietx.crystallography.symmetry import resolve_group
    from rietx.solve.moves import FreeSite

    classes = site_classes(resolve_group("P 4/m"))
    one_a = next(c for c in classes if c.dof == 0 and np.allclose(c.point, 0.0))
    one_d = next(c for c in classes if c.dof == 0 and np.allclose(c.point, 0.5))
    res = cscl.solve(units=[FreeSite("Sr", one_a, "Sr1", 1.0, 1.0),
                            FreeSite("O", one_d, "O1", 1.0, 1.0)])
    assert [r.unit for r in res.records] == ["score:P 4/m"]
    assert len(res.candidates) == 1
    assert res.candidates[0].chi2_ratio == pytest.approx(1.0057, abs=5e-5)


# ===================================================================================
# a candidate group the cost's reflection list cannot hold (#2076)
# ===================================================================================
def _toy_phase(group, cell, atoms):
    p = lambda v: rx.Parameter(value=float(v))  # noqa: E731
    a, b, c = cell
    return rx.Phase(name="t", space_group=group, scale=p(1.0),
                    cell=rx.Cell(a=p(a), b=p(b), c=p(c), alpha=p(90), beta=p(90), gamma=p(90)),
                    atoms=[rx.Atom(label=f"{s}{i}", species=s, x=p(x), y=p(y), z=p(z),
                                   biso=p(1.0)) for i, (s, x, y, z) in enumerate(atoms)])


def _toy_cost(group, cell, atoms, ins):
    """A cost extracted in ``group`` (its list and multiplicities) from data
    simulated by the same structure, with Poisson noise (seed 0)."""
    from rietx.model.forward import compile_model
    from rietx.params.vector import ParameterTable

    st = rx.Structure(phases=[_toy_phase(group, cell, atoms)])
    tab = ParameterTable(st, ins)
    v = tab.decode(tab.x0())
    t = np.arange(8.0, 100.0, 0.02)
    flat = rx.PatternData(two_theta=list(t), intensity=list(np.ones_like(t)))
    y = np.asarray(compile_model(st, ins, flat, mode="rietveld").evaluate(v))
    y = y / y.max() * 1e4 + 300.0
    yo = np.random.default_rng(0).poisson(y).astype(float)
    data = rx.PatternData(two_theta=list(t), intensity=list(yo),
                          sigma=list(np.sqrt(np.maximum(yo, 1))))
    return SolveCost.from_model(compile_model(st, ins, data, mode="rietveld"), v), st.phases[0]


@pytest.fixture(scope="module")
def cuka1():
    ins = rx.Instrument.bragg_brentano(radiation="CuKa1")
    ins.source.dispersion = None
    return ins


def test_a_candidate_below_the_costs_laue_class_is_refused(cuka1):
    """A P4/m candidate on a P4/mmm list: the list merges hk0 with -hk0, which
    P4/m does not relate, and a P4/m truth scored 1.44 × floor there against
    1.008 on a P1 list.  Refused by name before any unit.  Positive arm: a
    higher-symmetry candidate on a lower list is scored exactly, so P4/mmm on
    the P4/m list passes, and a P4/mmm-symmetric structure scores alike on both
    lists."""
    from rietx.crystallography.site_classes import site_classes
    from rietx.crystallography.symmetry import resolve_group
    from rietx.solve.moves import FreeSite, Radiation, Scattering

    cell = (5.2, 5.2, 4.1)
    atoms = [("Ba", 0, 0, 0), ("Ti", .5, .5, .5), ("O", .27, .27, 0)]
    hi, hi_phase = _toy_cost("P 4/m m m", cell, atoms, cuka1)
    lo, lo_phase = _toy_cost("P 4/m", cell, atoms, cuka1)
    with pytest.raises(wf.SolveRefused, match=r"'P 4/m'.*Laue group.*lowest common list"):
        wf.solve_structure(hi, hi_phase, instrument=cuka1, priors=_priors(),
                           composition={"Ba": 1, "Ti": 1}, biso=1.0, spec=_spec(
                               seeds=(0,), control_seeds=(), sweeps=1000),
                           space_groups=["P 4/m m m", "P 4/m"], telemetry=False)
    assert wf._list_misfit(lo, lo_phase, "P 4/m m m") is None
    gen = site_classes(resolve_group("P 1"))[0]
    p1 = _toy_phase("P 1", cell, atoms[:1])
    images = [("Ba", 0, 0, 0), ("Ti", .5, .5, .5)] + [
        ("O", x, y, 0) for x, y in ((.27, .27), (.73, .73), (.73, .27), (.27, .73))]
    space = SearchSpace([FreeSite(s, gen, f"{s}{i}", 1.0, 1.0)
                         for i, (s, *_) in enumerate(images)], p1)
    xyz = space.xyz(np.array([[c for _, *x in images for c in x]]))
    ratios = []
    for cost in (hi, lo):
        sc = Scattering(space, cost.hkl, cost.d, Radiation.from_instrument(cuka1, space.species))
        ratios.append(cost.chi2(sc.f2(xyz)[0])[0] / cost.chi2_floor)
    assert ratios[0] == pytest.approx(ratios[1], rel=1e-12)


def test_a_candidate_is_judged_by_its_operations_and_its_absences(cuka1):
    """A P112₁ candidate on a Pna2₁ list is refused (the list merges hk0 with
    -hk0), and on that list a race led with a structure better than the truth.
    On the P112₁ list, the race's lowest common list, Pna2₁ runs: its Laue
    class contains the list's and its absences are a superset.  P12₁1 is
    P112₁'s type with the screw along b of the same cell, and is refused by
    its operations.  P2₁ on a P2₁/c list shares the Laue class and allows the
    h0l, l odd reflections the list lacks."""
    cell = (7.1, 8.3, 9.2)
    atoms = [("Ca", .11, .21, .31), ("Ca", .66, .27, .74), ("O", .35, .05, .12),
             ("O", .83, .44, .58)]
    pna, pna_phase = _toy_cost("P n a 21", cell, atoms[:1] + atoms[2:3], cuka1)
    p112, p112_phase = _toy_cost("P 1 1 21", cell, atoms, cuka1)
    assert "Laue group" in wf._list_misfit(pna, pna_phase, "P 1 1 21")
    assert wf._list_misfit(p112, p112_phase, "P n a 21") is None
    assert "Laue group" in wf._list_misfit(p112, p112_phase, "P 1 21 1")
    p21c, p21c_phase = _toy_cost("P 1 21/c 1", cell, atoms[:1] + atoms[2:3], cuka1)
    why = wf._list_misfit(p21c, p21c_phase, "P 1 21 1")
    assert why.startswith("it allows") and "P 1 21/c 1" in why
    # the candidate's d are read at the cost's cell, never at phase.cell: a
    # phase 0.1 % off the fit's moved (7, 1, 1), absent from the list for
    # being just past its edge, into the d range and refused Pna2₁
    off = _toy_phase("P 1 1 21", tuple(1.001 * x for x in cell), atoms)
    assert wf._list_misfit(p112, off, "P n a 21") is None


def _listed(group, cell, tt_max, tt_min=8.0, lam=1.5406):
    """(the parts of a cost ``_list_misfit`` reads, the phase) for ``group``'s
    list over a 2θ range, with the compile's 0.5° margin at each end."""
    from rietx.crystallography.lattice import reciprocal_metric_tensor
    from rietx.crystallography.symmetry import generate_reflections

    refl = generate_reflections(group, cell, lam, tt_max + 0.5, tt_min - 0.5)
    d = [lam / (2.0 * np.sin(np.radians(t / 2.0))) for t in (tt_max, tt_min)]
    cost = types.SimpleNamespace(hkl=refl.index, d=refl.d, d_range=tuple(d),
                                 gstar=reciprocal_metric_tensor(*cell))
    p = lambda v: rx.Parameter(value=float(v))  # noqa: E731
    phase = rx.Phase(name="t", space_group=group, cell=rx.Cell(**{
        k: p(v) for k, v in zip(("a", "b", "c", "alpha", "beta", "gamma"), cell, strict=True)}),
        atoms=[rx.Atom(label="O", species="O", x=p(.1), y=p(.2), z=p(.3), biso=p(1))])
    return cost, phase


@pytest.mark.parametrize("low, high, cell", [
    ("P 1 2/m 1", "P m m m", (5.1, 7.3, 8.9, 90, 89.98, 90)),
    ("P m m m", "P 4/m m m", (5.21, 5.2, 8.9, 90, 90, 90)),
    ("P -1", "P 1 2/m 1", (5.1, 7.3, 8.9, 90.02, 95, 89.99))])
def test_a_cell_refined_in_the_lower_group_does_not_refuse_the_higher(low, high, cell):
    """The lowest common list's cell is refined in the lower group, so the
    higher group's orbits split in d and the range's edge can fall inside one.
    The member past it is absent for its d alone: 7 to 17 % of these ranges
    refused the higher group, and P -1 was said to extinguish a reflection."""
    for tt_max in np.linspace(60.0, 120.0, 60):
        assert wf._list_misfit(*_listed(low, cell, tt_max), high) is None


def test_an_extinguished_first_reflection_is_read_over_the_fitted_range():
    """P 6₃/m extinguishes (0, 0, 1), here the largest d in the pattern, and
    (0, 0, 3) lies past the other end, so the list's own d span held neither
    and P 6/m was accepted."""
    cost, phase = _listed("P 63/m", (3.0, 3.0, 2.9, 90, 90, 120), 90.0)
    assert "(0, 0, 1)" in wf._list_misfit(cost, phase, "P 6/m")
    cost.d_range = (cost.d_range[0], 2.7)        # the pattern starts past it
    assert wf._list_misfit(cost, phase, "P 6/m") is None


def test_a_cost_states_the_d_its_fitted_points_reach(cuka1):
    cost, _ = _toy_cost("P 4/m", (5.2, 5.2, 4.1), [("Ba", 0, 0, 0)], cuka1)
    lam = cost.wavelength
    want = [lam / (2.0 * np.sin(np.radians(t / 2.0))) for t in (100.0, 8.0)]
    assert cost.d_range == pytest.approx(want, rel=1e-3)


# ===================================================================================
# the assignment race on NAC: the composition alone
# ===================================================================================
@pytest.mark.slow
def test_nac_is_solved_from_its_composition_through_the_race(nac):
    """The race over NAC's six site-class assignments, with no deposited
    assignment, at settings stated here: its winner is the deposited
    assignment and the leader lies within 0.10 Å of the deposited structure.
    Measured at these settings (S2b's 2026-10-23 run, the settings then the
    module defaults): the deposited assignment won and the leader was 0.017 Å
    from it, found by all four seeds, in 8 of 8 spec seeds, against this
    test's one."""
    assert len(nac.deposited) == 1
    res = nac.solve(_spec(seeds=(0, 1, 2, 3), control_seeds=(0, 1), sweeps=20000,
                          race_sweeps=2000, heartbeat_sweeps=1000))
    race = res.races[0]
    assert race.n_assignments == 6 and [len(r.ran) for r in race.rounds] == [6, 3, 2]
    assert race.winner == nac.deposited[0]
    lead = res.candidates[0]
    assert nac.rmsd(lead) < 0.10


@pytest.mark.parametrize("seconds", [-5.0, 0.0, float("nan")])
def test_a_run_ceiling_that_would_mean_no_limit_is_refused(seconds):
    with pytest.raises(ValueError, match="total_budget_seconds .* must be above 0"):
        _spec(seeds=(0,), control_seeds=(), sweeps=7, total_budget_seconds=seconds)
