"""``Stage.one_phase_first`` (WP-2426): the cells of a mixture, one phase first.

The mixture is planted: 98 wt% monoclinic ZrO2 and 2 wt% rutile, with the ZrO2
cell started 0.5 % short.  Freed together, the rutile cell walks 3 % onto lines
the ZrO2 cell has not reached yet, and stays.
"""

import dataclasses
import importlib

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.plan import PlanSpec
from rietx.strategy.staged import PLAN_PRESETS, resolve_plan

TT = np.arange(18.0, 110.0, 0.02)


def _p(value, **kw):
    return rx.Parameter(value=value, **kw)


def _phase(name, group, cell, atoms):
    names = ("a", "b", "c", "alpha", "beta", "gamma")
    return rx.Phase(
        name=name, space_group=group, scale=_p(1.0, min=0.0),
        cell=rx.Cell(**{n: _p(v) for n, v in zip(names, cell, strict=True)}),
        atoms=[rx.Atom(label=label, species=label[:-1], x=_p(x), y=_p(y), z=_p(z),
                       biso=_p(b)) for label, x, y, z, b in atoms])


def _zirconia():
    return _phase("ZrO2", "P 1 21/c 1", (5.1505, 5.2116, 5.3173, 90, 99.23, 90),
                  [("Zr1", .2754, .0395, .2083, .4), ("O1", .0700, .3317, .3447, .6),
                   ("O2", .4496, .7569, .4792, .6)])


def _rutile():
    return _phase("Rutile", "P 42/m n m", (4.5937, 4.5937, 2.9587, 90, 90, 90),
                  [("Ti1", 0, 0, 0, .4), ("O1", .3053, .3053, 0, .6)])


#: Z·M·V of each cell, which turns a weight into a scale
ZMV = {"ZrO2": 492.9 * 140.9, "Rutile": 159.7 * 62.4}


def _instrument():
    ins = rx.Instrument.bragg_brentano(radiation="CuKa")
    ins.profile.w.value, ins.profile.x.value = 0.004, 0.04
    ins.background = rx.BackgroundChebyshev(
        coefficients=[_p(v) for v in (200.0, -40.0, 16.0, 0.0)])
    return ins


def _planted(weights=(0.98, 0.02), seed=1):
    phases = [_zirconia(), _rutile()]
    for phase, w in zip(phases, weights, strict=True):
        phase.scale.value = 1e4 * w / ZMV[phase.name]
    truth, ins = rx.Structure(phases=phases), _instrument()
    peak = np.max(np.asarray(rx.Refinement(truth, ins, history=False).predict(TT)) - 200)
    for phase in phases:
        phase.scale.value *= 2e4 / peak
    y = np.asarray(rx.Refinement(truth, ins, history=False).predict(TT))
    counts = np.random.default_rng(seed).poisson(y).astype(float)
    return truth, rx.PatternData(two_theta=TT.tolist(), intensity=counts.tolist())


@pytest.fixture(scope="module")
def planted():
    return _planted()


def _off(truth, percent):
    start = truth.model_copy(deep=True)
    for axis in "abc":
        getattr(start.phases[0].cell, axis).value *= 1 + percent / 100
    return start


def _plan(on, mode="rietveld", name="mccusker_default"):
    plan = resolve_plan(name, mode, "bragg_brentano")
    return dataclasses.replace(plan, stages=[
        dataclasses.replace(s, one_phase_first=on and s.one_phase_first)
        for s in plan.stages])


def _cell_error(fitted, truth, ip):
    a, b = fitted.phases[ip].cell, truth.phases[ip].cell
    return max(abs(getattr(a, x).value / getattr(b, x).value - 1) for x in "abc")


def _first(result):
    return {s.name: s.first_phase for s in result.stages}["cell"]


@pytest.mark.xdist_group("one_phase_first")
@pytest.mark.parametrize("on, first", [(True, 0), (False, None)])
def test_the_weak_phase_keeps_its_cell(planted, on, first):
    truth, data = planted
    ref = rx.Refinement(_off(truth, -0.5), _instrument(), history=False)
    result = ref.fit(data, plan=_plan(on))
    assert _first(result) == first
    assert _cell_error(ref.fitted_structure, truth, 0) < 1e-4
    rutile = {p.name: p for p in result.qpa.phases}["Rutile"].weight_fraction
    if on:
        assert _cell_error(ref.fitted_structure, truth, 1) < 1e-3
        assert rutile == pytest.approx(0.02, abs=0.002)
    else:
        assert _cell_error(ref.fitted_structure, truth, 1) > 0.01


@pytest.mark.xdist_group("one_phase_first")
def test_the_phase_is_picked_by_what_it_explains():
    """The rutile's cell is the one that is off, so it goes first."""
    truth, data = _planted((0.7, 0.3), seed=3)
    start = truth.model_copy(deep=True)
    for axis in "abc":
        getattr(start.phases[1].cell, axis).value *= 1.003
    ref = rx.Refinement(start, _instrument(), history=False)
    assert _first(ref.fit(data, plan=_plan(True))) == 1
    assert _cell_error(ref.fitted_structure, truth, 1) < 1e-3


@pytest.mark.xdist_group("one_phase_first")
def test_one_phase_to_choose_from_is_the_stage_without_it(planted):
    """Bit for bit, on one phase and on a mixture with one cell held."""
    truth, data = planted
    alone = rx.Structure(phases=[_off(truth, -0.3).phases[0]])
    for start, hold in ((alone, []), (_off(truth, -0.3), ["phases.1.cell.*"])):
        answers = []
        for on in (True, False):
            ref = rx.Refinement(start, _instrument(), history=False)
            if hold:
                ref.hold(hold)
            result = ref.fit(data, plan=_plan(on))
            assert _first(result) is None
            answers.append([(p.path, p.value, p.stderr) for p in result.parameters])
        assert answers[0] == answers[1]


@pytest.mark.xdist_group("one_phase_first")
@pytest.mark.parametrize("weak", [0.02, 1e-9])
def test_a_joint_fit_tries_each_phase_over_every_pattern(planted, weak):
    """The second pattern holds the weak phase, or none of it."""
    truth, data = planted
    _, second = _planted((1 - weak, weak), seed=2)
    ref = rx.JointRefinement(_off(truth, -0.5), [_instrument(), _instrument()])
    result = ref.fit([data, second], plan=_plan(True), telemetry=False)
    assert _first(result) == 0
    assert _cell_error(ref.fitted_structures[0], truth, 1) < 1e-3


@pytest.mark.xdist_group("one_phase_first")
def test_a_stage_run_alone_records_the_phase_and_the_option(planted, monkeypatch):
    truth, data = planted
    monkeypatch.setattr(importlib.import_module("rietx.refine"), "_ends_lower",
                        lambda way, plain: True)
    ref = rx.Refinement(_off(truth, -0.5), _instrument())
    ref.run_stage(data, rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]))
    ref.run_stage(data, rx.Stage("cell", ["phases.*.cell.*"], one_phase_first=True))
    assert ref.result_.stages[-1].first_phase == 0
    assert ref.history.nodes[ref.history.head].action.one_phase_first is True


@pytest.mark.xdist_group("one_phase_first")
def test_a_result_says_how_far_each_cell_moved(planted):
    """The number that shows the walk where χ² and the codes do not (WP-2426)."""
    truth, data = planted
    ref = rx.Refinement(_off(truth, -0.5), _instrument(), history=False)
    result = ref.fit(data, plan=_plan(False))
    rows = {p.path: p for p in result.parameters}
    walked = max(abs(rows[f"phases.1.cell.{x}"].value / rows[f"phases.1.cell.{x}"].start
                     - 1) for x in "ac")
    assert rows["phases.0.cell.a"].start == pytest.approx(5.1505 * 0.995)
    assert rows["phases.1.cell.a"].start == 4.5937
    assert walked > 0.01
    again = ref.fit(data, plan=_plan(False))
    assert {p.path: p.start for p in again.parameters}["phases.1.cell.a"] == \
        rows["phases.1.cell.a"].value


def _rows(result):
    return [(p.path, p.value, p.stderr) for p in result.parameters]


@pytest.mark.xdist_group("one_phase_first")
def test_a_right_start_runs_the_stage_once(planted, monkeypatch):
    """No line leaves its peak, so there is nothing to choose between."""
    truth, data = planted
    tried = []
    lead = rx.Refinement._lead_with_one_phase
    monkeypatch.setattr(rx.Refinement, "_lead_with_one_phase",
                        lambda *a, **k: tried.append(1) or lead(*a, **k))
    fits = [rx.Refinement(truth, _instrument(), history=False).fit(
        data, plan=_plan(on)) for on in (True, False)]
    assert not tried and _first(fits[0]) is None
    assert _rows(fits[0]) == _rows(fits[1])


def _lead_loses(monkeypatch):
    asked = []
    for module in ("rietx.refine", "rietx.joint"):
        monkeypatch.setattr(importlib.import_module(module), "_ends_lower",
                            lambda way, plain: bool(asked.append(1)))
    return asked


@pytest.mark.xdist_group("one_phase_first")
def test_the_stage_without_the_option_stands_where_it_ends_lower(planted, monkeypatch):
    """Bit for bit: a run that lost leaves nothing behind it."""
    truth, data = planted
    _, second = _planted(seed=2)
    asked = _lead_loses(monkeypatch)
    single, joint = [], []
    for on in (True, False):
        ref = rx.Refinement(_off(truth, -0.5), _instrument())
        result = ref.fit(data, plan=_plan(on))
        assert _first(result) is None
        single.append((_rows(result), [s.n_iterations for s in result.stages],
                       ref.fitted_structure.model_dump_json()))
        both = rx.JointRefinement(_off(truth, -0.5), [_instrument(), _instrument()])
        joint.append(_rows(both.fit([data, second], plan=_plan(on), telemetry=False)))
    assert len(asked) == 2
    assert single[0] == single[1] and joint[0] == joint[1]


@pytest.mark.xdist_group("one_phase_first")
def test_two_answers_are_read_on_the_same_channels(planted):
    """Each peak's window holds it at both answers, whichever is drawn."""
    from rietx.model.forward import compile_model, rewindow, windows_over
    from rietx.params.vector import ParameterTable

    truth, data = planted
    tables = [ParameterTable(s, _instrument()) for s in (truth, _off(truth, 0.3))]
    values = [t.decode(t.x0()) for t in tables]
    model = compile_model(truth, _instrument(), data)
    at = [windows_over(model, v, values) for v in values]
    for ip in range(2):
        a, b = (m.phases[ip].win for m in at)
        assert np.array_equal(a, b)
        for v in values:
            own = rewindow(model, v).phases[ip].win
            drawn = own[..., 1] > own[..., 0]
            assert (a[drawn][:, 0] <= own[drawn][:, 0]).all()
            assert (a[drawn][:, 1] >= own[drawn][:, 1]).all()


def test_every_preset_that_frees_the_cells_but_pawley_asks_for_it():
    for name, build in PLAN_PRESETS.items():
        for stage in build().stages:
            frees = ("phases.*.cell.*" in stage.turn_on
                     and name != "pawley_default")
            assert stage.one_phase_first == frees, (name, stage.name)
    spec = PlanSpec.from_plan(PLAN_PRESETS["mccusker_default"]())
    assert any(s.one_phase_first for s in spec.to_plan().stages)


def _round_robin(name, percent, on):
    """The mixture's fitted wt% by phase, corundum's cell started off."""
    from . import test_acceptance_qpa_roundrobin as q

    q._require_data()
    weighed = q.WEIGHED[name]
    make = {"corundum": q.corundum_phase, "zincite": q.zincite_phase,
            "fluorite": q.fluorite_phase, "magnetite": q.magnetite_phase,
            "zircon": q.zircon_phase}
    names = sorted(weighed, key=lambda n: -weighed[n])
    structure = rx.Structure(phases=[make[n]() for n in names])
    ins = q.qarr_instrument()
    ins.source.dispersion = rx.Dispersion()
    data = rx.read_pattern(q.DATA / f"{name}.prn")
    q.seed_scales(structure, ins, data)
    for axis in "abc":
        getattr(structure.phases[0].cell, axis).value *= 1 + percent / 100
    result = rx.Refinement(structure, ins, history=False).fit(data, plan=_plan(on))
    found = [100 * p.weight_fraction for p in result.qpa.phases]
    return result, dict(zip(names, found, strict=True)), weighed


@pytest.mark.xdist_group("one_phase_first")
@pytest.mark.parametrize("on, near", [(True, True), (False, False)])
def test_a_real_mixture_keeps_its_weak_phase(on, near):
    """CPD-1c, the corundum cell started 0.6 % long: 1.36 wt% fluorite was
    weighed in, and the plain stage ends at 0.17 with its cell 1.1 % off."""
    _, found, weighed = _round_robin("cpd-1c", 0.6, on)
    assert (abs(found["fluorite"] - weighed["fluorite"]) < 0.2) == near


@pytest.mark.xdist_group("one_phase_first")
def test_a_real_mixture_keeps_the_answer_the_plain_stage_finds():
    """CPD-4, the corundum cell started 1 % short.  It cannot move alone, the
    magnetite leads, and that run ends at 17 wt% corundum.  A right start gives
    75 for 50 weighed: this is the round robin's microabsorption mixture."""
    (_, plain, _), (result, found, _) = (
        _round_robin("cpd-4", -1.0, on) for on in (False, True))
    assert _first(result) is None and found == plain
    _, right, _ = _round_robin("cpd-4", 0.0, False)
    assert found["corundum"] == pytest.approx(right["corundum"], abs=1.0)
