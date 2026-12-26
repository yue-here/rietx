"""H/L follows S/L where no receiving-slit height is declared (WP-2012, #1910).

The Finger-Cox-Jephcoat weight is symmetric in S/L and H/L, so the two lab
presets refine one number.  Where H/L is 0, nothing was declared and
``Stage.tie_axial_ratios`` ties the pair.  Where the caller said anything about either
ratio, that stands.  The truth here has S/L = H/L = 0.03, so a tied fit has the
right model and the hold at 0 does not.
"""

import sys
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.io.recipe import read_recipe
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.refine import _guard_diagnostics
from rietx.report import predict_then_verify
from rietx.report.apply import stage_for
from rietx.report.schemas import SuggestedAction
from rietx.strategy.refit import _collapse
from rietx.strategy.staged import PLAN_PRESETS, GuardFinding, GuardReport
from tests.test_lab_instrument import _noisy_rutile_pair

refine_mod = sys.modules["rietx.refine"]

DATA = Path(__file__).parent / "data"
SL, HL = "instrument.geometry.axial_sl", "instrument.geometry.axial_hl"


@pytest.fixture(scope="module")
def data():
    return _noisy_rutile_pair((0.03, 0.03), 0)[1]


def _ref():
    return _noisy_rutile_pair((0.03, 0.03), 0)[0]


def _stage(**kw):
    kw = {"max_iter": 20, "tie_axial_ratios": "auto"} | kw
    return rx.Stage("axial", ["phases.*.scale", SL], **kw)


def _run(ref, data, stage=None):
    return ref.run_stage(data, stage or _stage(), telemetry=False)


def _rows(ref):
    rows = {r.path: r for r in ref.parameters()}
    return rows[SL], rows[HL]


def test_an_undeclared_slit_height_follows_s_over_l(data):
    ref = _ref()
    res = _run(ref, data)
    assert res.stages[-1].tied == {HL: SL}
    # lifted as one number: only the row that refines is a column
    assert res.stages[-1].seeded == {SL: 0.01}
    sl, hl = (res.parameter(p) for p in (SL, HL))
    assert hl.value == sl.value and hl.stderr == pytest.approx(sl.stderr)
    assert abs(sl.value - 0.03) < 4 * sl.stderr
    held = _run(_ref(), data, _stage(tie_axial_ratios=False))
    assert held.stages[-1].tied == {}
    assert held.parameter(SL).value / sl.value == pytest.approx(np.sqrt(2), abs=0.1)


def test_a_tied_pair_starts_near_enough_to_come_back_to_zero():
    """A 0.1665 Å capillary scan from 1° 2θ shows no axial divergence.  Both
    ratios at 0.02 reach four times as far below a peak as S/L alone does, and
    the stage stopped there at Rwp 0.241, over the 0.073 the stage before had
    reached (found upgrading from 1.14.0, which gave 0.072)."""
    recipe = read_recipe(DATA / "powderline" / "example_DRX_33" / "input.json")
    geometry = recipe.instrument.geometry
    geometry.axial_sl.value = geometry.axial_hl.value = 0.0
    res = rx.Refinement(recipe.structure, recipe.instrument, history=False).fit(
        recipe.pattern, plan="lab_bragg_brentano", two_theta_limits=recipe.limits)
    before, axial = res.stages[-3:-1]
    assert axial.name == "lines_axial" and axial.tied == {HL: SL}
    assert axial.rwp <= before.rwp
    assert res.statistics.rwp == pytest.approx(0.0723, abs=5e-4)


def _scan(name):
    """A PowderLine scan with no axial divergence declared."""
    recipe = read_recipe(DATA / "powderline" / name / "input.json")
    geometry = recipe.instrument.geometry
    geometry.axial_sl.value = geometry.axial_hl.value = 0.0
    return recipe


def _start_at(monkeypatch, value):
    for module in (refine_mod, sys.modules["rietx.joint"]):
        monkeypatch.setattr(module, "axial_lift_start", lambda path, table: value)


def _solves(monkeypatch, module, name):
    """(stage, cost at the start, cost at the answer) of each solve."""
    real, out = getattr(module, name), []

    def spy(*a, stage="", **k):
        outcome = real(*a, stage=stage, **k)
        out.append((stage, outcome.cost_initial, outcome.cost_final))
        return outcome

    monkeypatch.setattr(module, name, spy)
    return out


@pytest.mark.parametrize("mode", ["rietveld", "pawley", "lebail"])
def test_a_start_the_solve_cannot_get_back_from_is_taken_back(mode, monkeypatch):
    """The LaB6 scan's S/L is 0.0011.  From 0.01 the solve stops 63 to 700
    times above the cost the stage found.  The stage puts the ratio back where
    it stood and solves again, and the record says where that solve started."""
    recipe = _scan("example_LaB6")
    solves = _solves(monkeypatch, refine_mod, "run_least_squares")
    res = rx.Refinement(recipe.structure, recipe.instrument, history=False).fit(
        recipe.pattern, plan="instrument_calibrate", mode=mode,
        two_theta_limits=recipe.limits)
    index = [s.name for s in res.stages].index("lines_axial")
    before, axial = res.stages[index - 1:index + 1]
    assert axial.seeded == {SL: 0.0} and axial.rwp <= before.rwp
    mine = [s for s in solves if s[0] == "lines_axial"]
    assert len(mine) == 2 and mine[1][2] < mine[0][2] / 10
    assert res.parameter(SL).value == pytest.approx(0.00114, abs=2e-4)


def test_a_taken_back_start_leaves_the_scan_where_it_stood(monkeypatch):
    """The 0.1665 Å scan, whose answer from 0.02 stood at Rwp 0.241 and 80 wt %
    of one phase.  A plan read off the refine flags starts its closing stage at
    a tied pair's 0.01, and the preset started at 0.02 goes back."""
    recipe = _scan("example_DRX_33")
    ref = rx.Refinement(recipe.structure, recipe.instrument, history=False)
    ref.use_preset("lab_bragg_brentano")
    flags = ref.fit(recipe.pattern, two_theta_limits=recipe.limits)
    assert flags.stages[-1].name == "final" and SL in flags.stages[-1].seeded
    _start_at(monkeypatch, 0.02)
    recipe = _scan("example_DRX_33")
    preset = rx.Refinement(recipe.structure, recipe.instrument, history=False).fit(
        recipe.pattern, plan="lab_bragg_brentano", two_theta_limits=recipe.limits)
    assert preset.stages[-2].seeded == {SL: 0.0}
    for res in (flags, preset):
        assert res.statistics.rwp == pytest.approx(0.0723, abs=5e-4)


def test_a_joint_fit_takes_a_start_back_too(monkeypatch):
    joint_mod = sys.modules["rietx.joint"]
    _start_at(monkeypatch, 0.01)
    solves = _solves(monkeypatch, joint_mod, "run_multi_least_squares")
    a, b = _scan("example_LaB6"), _scan("example_LaB6")
    ref = rx.JointRefinement(a.structure, [a.instrument, b.instrument])
    res = ref.fit([a.pattern, b.pattern], plan="instrument_calibrate",
                  two_theta_limits=a.limits)
    axial = next(s for s in res.stages if s.name == "lines_axial")
    assert set(axial.seeded.values()) == {0.0}
    mine = [s for s in solves if s[0] == "lines_axial"]
    assert len(mine) == 2 and mine[1][2] < mine[0][2] / 10


def test_a_start_the_solve_uses_is_kept(data, monkeypatch):
    """The truth is 0.03 and the row stood at 0: one solve, from the lift."""
    solves = _solves(monkeypatch, refine_mod, "run_least_squares")
    res = _run(_ref(), data)
    assert len(solves) == 1 and res.stages[-1].seeded == {SL: 0.01}


def test_a_stage_that_starts_over_still_records_its_tie(data, monkeypatch):
    """A stage may go back to its start and solve again on wider windows
    (WP-2317).  The first solve's tie stands, so the second finds it made, and
    the record names it once."""
    monkeypatch.setattr(refine_mod, "window_loss", lambda model, values, **kw: 0.5)
    monkeypatch.setattr(refine_mod, "_improved_on_fresh_windows",
                        lambda model, found, answer: False)
    real, starts = refine_mod.run_least_squares, []

    def counting(model, table, *, stage="", **k):
        values = table.decode(table.x0())
        starts.append((stage, values[SL], values[HL]))
        return real(model, table, stage=stage, **k)

    monkeypatch.setattr(refine_mod, "run_least_squares", counting)
    ref = _ref()
    free = ["phases.*.scale", "phases.*.cell.*", SL]
    res = ref.fit(data, telemetry=False, plan=rx.RefinementPlan(stages=[
        rx.Stage("axial", free, max_iter=20, tie_axial_ratios="auto"),
        rx.Stage("again", free, max_iter=20)], closing_window_tol=None))
    assert [s for s in starts if s[0] == "axial"] == [("axial", 0.01, 0.01)] * 2
    assert res.stages[0].tied == {HL: SL} and res.stages[1].tied == {}
    assert res.parameter(HL).value == res.parameter(SL).value


def test_both_lab_presets_ask_for_it_and_no_other_does():
    asking = {name: [s.name for s in plan().stages if s.tie_axial_ratios]
              for name, plan in PLAN_PRESETS.items()}
    assert {n: names for n, names in asking.items() if names} == {
        "lab_bragg_brentano": ["lines_axial"], "instrument_calibrate": ["lines_axial"]}


def _declared(ref):
    ref.instrument.geometry.axial_hl.value = 0.015


def _equal(ref):
    g = ref.instrument.geometry
    g.axial_sl.value = g.axial_hl.value = 0.025


def _fix_hl(ref):
    ref.set_vary(HL, False)


def _hold_hl(ref):
    ref.hold(HL)


def _refine_hl(ref):
    ref.set_vary(HL, True)


def _cap_hl(ref):
    # the truth is 0.03, so the tied H/L could not be written back
    ref.instrument.geometry.axial_hl.max = 0.015


def _tie_hl(ref):
    ref.tie(HL, SL, scale=0.5)


@pytest.mark.parametrize("say, hl_over_sl", [
    (_declared, None), (_equal, None), (_fix_hl, 0.0), (_hold_hl, 0.0),
    (_refine_hl, None), (_cap_hl, 0.0), (_tie_hl, 0.5)])
def test_what_the_caller_said_about_h_over_l_stands(data, say, hl_over_sl):
    ref = _ref()
    say(ref)
    before = ref.instrument.geometry.axial_hl.value
    res = _run(ref, data)
    assert res.stages[-1].tied == {}
    g = ref.instrument.geometry
    if hl_over_sl is not None:
        assert g.axial_hl.value == pytest.approx(hl_over_sl * g.axial_sl.value)
    elif say is not _refine_hl:
        assert g.axial_hl.value == before
    assert g.axial_sl.value != 0.0


@pytest.mark.parametrize("say", [
    lambda r: r.set_vary(SL, False), lambda r: r.hold(SL), lambda r: r.tie(SL, HL)])
def test_what_the_caller_said_about_s_over_l_stands(data, say):
    ref = _ref()
    say(ref)
    res = _run(ref, data)
    assert res.stages[-1].tied == {}
    g = ref.instrument.geometry
    assert g.axial_sl.value == g.axial_hl.value == 0.0


def test_the_tie_stays_until_untied_and_a_checkout_removes_it(data):
    ref = _ref()
    _run(ref, data)
    start, tied = ref.history.order[0], ref.history.order[-1]
    again = _run(ref, data)
    assert again.stages[-1].tied == {}
    sl, hl = _rows(ref)
    assert hl.value == sl.value and hl.tie is not None
    assert ref.history.nodes[tied].action.tie_axial_ratios == "auto"
    assert "tie_axial_ratios='auto'" in ref.history.nodes[tied].action.api_call()
    ref.checkout(start)
    assert _rows(ref)[1].tie is None and _rows(ref)[1].value == 0.0
    ref.checkout(tied)
    assert _rows(ref)[1].tie is not None
    assert ref.untie(HL) == [HL]
    assert _rows(ref)[1].tie is None
    # a value the fit left is now the caller's declared height
    assert _run(ref, data).stages[-1].tied == {}


def test_a_cancelled_stage_takes_its_tie_back(data):
    ref = _ref()
    token = CancelToken()
    tied_then = []

    def stop(event):
        if event["kind"] == "eval":
            tied_then.append(HL in ref._ties)
            token.cancel()

    with pytest.raises(RefinementCancelled):
        ref.run_stage(data, _stage(), events=stop, cancel=token, telemetry=False)
    assert tied_then and all(tied_then)
    assert _rows(ref)[1].tie is None and ref.instrument.geometry.axial_hl.value == 0.0


@pytest.mark.parametrize("token", [None, CancelToken()])
def test_a_stage_that_raises_takes_its_tie_back(data, token):
    """No node records the tie, so left standing it would refuse a caller's H/L."""
    ref = _ref()
    with pytest.raises(ValueError, match="points remain"):
        ref.run_stage(data, _stage(), two_theta_limits=(15.0, 15.001),
                      cancel=token, telemetry=False)
    assert _rows(ref)[1].tie is None and _rows(ref)[1].value == 0.0
    ref.set_values({HL: 0.015})


def test_a_verify_trial_measures_the_stage_apply_runs(data):
    ref = _ref()
    before = ref.run_stage(data, rx.Stage("scale", ["phases.*.scale"]),
                           telemetry=False).statistics.chi2
    action = SuggestedAction(kind="refine_axial_asymmetry", parameter_paths=[SL],
                             rationale="", confidence=0.5)
    trial = predict_then_verify(ref, data, action)
    assert _rows(ref)[1].tie is None
    applied = ref.run_stage(data, stage_for(action).to_stage(), telemetry=False)
    assert trial.observed_delta_chi2 == pytest.approx(
        before - applied.statistics.chi2, rel=1e-6)


def test_use_preset_ties_the_pair_a_flag_cannot(data):
    ref = _ref()
    assert HL in ref.use_preset("lab_bragg_brentano")
    assert _rows(ref)[1].tie is not None
    declared = _ref()
    _declared(declared)
    assert HL not in declared.use_preset("lab_bragg_brentano")
    assert _rows(declared)[1].tie is None


def test_a_joint_use_preset_ties_the_patterns_with_no_height(data):
    a, b = _ref(), _ref()
    _declared(b)
    joint = rx.JointRefinement(a.structure, [a.instrument, b.instrument])
    changed = joint.use_preset("lab_bragg_brentano")
    assert f"pattern.0.{HL}" in changed and f"pattern.1.{HL}" not in changed
    joint.fit([data, data], telemetry=False)
    first, second = (i.geometry for i in joint.fitted_instruments)
    assert first.axial_hl.value == first.axial_sl.value != 0.0
    assert second.axial_hl.value == 0.015


@pytest.mark.parametrize("staged", [False, True])
def test_a_series_ties_every_pattern_and_reads_no_carried_height(data, staged):
    """Pattern 2 starts at pattern 1's H/L, which is its S/L and no slit."""
    ref = _ref()
    other = _noisy_rutile_pair((0.02, 0.02), 1)[1]
    plan = rx.RefinementPlan(stages=[_stage()], closing_window_tol=None)
    series = rx.SequentialRefinement(ref.structure, ref.instrument)
    series.fit([data, other], plan=plan, staged=staged)
    for instrument, truth in zip(series.fitted_instruments, (0.03, 0.02)):
        g = instrument.geometry
        assert g.axial_hl.value == g.axial_sl.value == pytest.approx(truth, abs=2e-3)


def test_a_series_reads_the_tie_a_kept_le_bail_pass_found_standing(data):
    """Pattern 2 keeps a pass after its first, whose stages record no tie."""
    truths = (0.03, 0.02, 0.035)
    patterns = [data] + [_noisy_rutile_pair((t, t), i)[1]
                         for i, t in enumerate(truths[1:], start=1)]
    ref = _ref()
    series = rx.SequentialRefinement(ref.structure, ref.instrument)
    series.fit(patterns, mode="lebail", plan=rx.RefinementPlan(
        stages=[rx.Stage("axial", ["instrument.background.*", SL], max_iter=20,
                         tie_axial_ratios="auto")],
        closing_window_tol=None, lebail_passes=6))
    for instrument, truth in zip(series.fitted_instruments, truths):
        g = instrument.geometry
        assert g.axial_hl.value == g.axial_sl.value == pytest.approx(truth, abs=2e-3)


def test_a_height_the_hook_declares_in_a_series_is_held(data):
    ref = _ref()

    def prepare(index, pattern, structure, instrument):
        if index == 1:
            instrument.geometry.axial_hl.value = 0.015

    series = rx.SequentialRefinement(ref.structure, ref.instrument)
    series.fit([data, data], prepare=prepare, plan=rx.RefinementPlan(
        stages=[_stage()], closing_window_tol=None))
    first, second = (i.geometry for i in series.fitted_instruments)
    assert first.axial_hl.value == first.axial_sl.value
    assert second.axial_hl.value == 0.015 != second.axial_sl.value


def test_a_joint_fit_asks_each_pattern(data):
    a, b = _ref(), _ref()
    _declared(b)
    joint = rx.JointRefinement(a.structure, [a.instrument, b.instrument])
    res = joint.fit([data, data], plan=rx.RefinementPlan(
        stages=[_stage()], closing_window_tol=None), telemetry=False)
    assert res.stages[0].tied == {f"pattern.0.{HL}": f"pattern.0.{SL}"}
    first, second = (i.geometry for i in joint.fitted_instruments)
    assert first.axial_hl.value == first.axial_sl.value
    assert second.axial_hl.value == 0.015


def test_leave_one_out_carries_the_plan_s_tie(data, monkeypatch):
    """Each refit is a fresh joint fit, which would leave H/L behind S/L, and
    the tie the first fit made must not refuse the second as the caller's."""
    a, b = _ref(), _ref()
    other = _noisy_rutile_pair((0.03, 0.03), 1)[1]
    joint = rx.JointRefinement(a.structure, [a.instrument, b.instrument])
    plan = rx.RefinementPlan(stages=[_stage()], closing_window_tol=None)
    fits, fit = [], rx.JointRefinement.fit

    def spy(self, *args, **kw):
        out = fit(self, *args, **kw)
        fits.append([i.geometry for i in self.fitted_instruments])
        return out

    monkeypatch.setattr(rx.JointRefinement, "fit", spy)
    for _ in range(2):
        fits.clear()
        joint.fit([data, other], plan=plan, telemetry=False, leave_one_out=True)
        assert [len(g) for g in fits] == [1, 1, 2]
        assert all(g.axial_hl.value == g.axial_sl.value for f in fits for g in f)
    joint.untie(f"pattern.0.{HL}")
    joint.tie(f"pattern.0.{HL}", f"pattern.0.{SL}", scale=0.5)
    with pytest.raises(NotImplementedError, match="ties or variables"):
        joint.fit([data, other], plan=plan, telemetry=False, leave_one_out=True)


def test_a_magnetic_solve_ties_its_nuclear_reference_as_its_trials(monkeypatch):
    """ΔBIC compares the two χ², so both state one axial model.

    The pattern has no moment.  With the reference's H/L left at 0, the trials'
    better axial shape read as evidence for one: ΔBIC 4.1 for each class, where
    the tied reference gives -7.9."""
    import rietx.strategy.magnetic as magnetic
    from tests.test_magnetic_solve import neutron, nuclear_fit, simulate, tetragonal

    truth = neutron()
    truth.geometry.axial_sl.value = truth.geometry.axial_hl.value = 0.03
    pattern = simulate(tetragonal(), truth)
    fits, fit = [], magnetic._fit

    def spy(structure, instrument, data, plan, *args, **kw):
        out = fit(structure, instrument, data, plan, *args, **kw)
        nuclear = all(a.moment is None for a in structure.phases[0].atoms)
        fits.append((nuclear, len(plan.stages), out[0].instrument.geometry))
        return out

    monkeypatch.setattr(magnetic, "_fit", spy)
    free = ["phases.*.scale", "instrument.background.c*", SL]
    solution = rx.solve_magnetic(
        nuclear_fit(tetragonal(), pattern, neutron()), pattern, sites=["Mn1"],
        ion="Mn3+", k=(0, 0, 0), plan=rx.RefinementPlan(stages=[
            rx.Stage("moduli", ["phases.*.atoms.*.moment.dof0", *free],
                     tie_axial_ratios="auto"),
            rx.Stage("moment", ["phases.*.atoms.*.moment.dof*", *free])],
            closing_window_tol=None))
    # one reference, whose two stages differ by moments alone and so are one
    assert [n for nuclear, n, _g in fits if nuclear] == [1]
    assert len(fits) > 1
    for _nuclear, _n, g in fits:
        assert g.axial_hl.value == g.axial_sl.value == pytest.approx(0.03, abs=2e-3)
    assert all(t.delta_bic < 0 for t in solution.trials)


def test_the_one_stage_refit_and_the_report_action_carry_it():
    assert _collapse(PLAN_PRESETS["instrument_calibrate"]()).stages[0].tie_axial_ratios == "auto"
    assert _collapse(PLAN_PRESETS["mccusker_default"]()).stages[0].tie_axial_ratios is False
    action = SuggestedAction(kind="refine_axial_asymmetry", parameter_paths=[SL],
                             rationale="", confidence=0.5)
    assert stage_for(action).tie_axial_ratios == "auto"
    other = SuggestedAction(kind="refine_zero_shift", rationale="", confidence=0.5,
                            parameter_paths=["instrument.zero_shift"])
    assert stage_for(other).tie_axial_ratios is False


@pytest.mark.parametrize("value", [True, "always", 1, None])
def test_only_the_two_values_are_taken(value):
    with pytest.raises(ValueError, match="tie_axial_ratios"):
        rx.Stage("axial", [SL], tie_axial_ratios=value)


@pytest.mark.parametrize("paths, tie", [
    ([SL, HL], True), ([f"pattern.1.{HL}", f"pattern.1.{SL}"], True),
    ([f"pattern.0.{SL}", f"pattern.1.{HL}"], False),
    ([SL, "instrument.profile.x"], False)])
def test_the_flat_pair_is_told_to_tie_and_not_to_stage(paths, tie):
    """Staging the two ratios apart separates nothing: the model is symmetric
    in them (#2229)."""
    guard = GuardReport(flat_directions=[
        GuardFinding.flat_direction(paths[0], paths[1], -1.0)])
    said = next(d for d in _guard_diagnostics(guard)
                if d.code == "FLAT_DIRECTION").suggestion
    assert ("tie_equal" in said, "unequal values" in said) == (tie, tie)
    assert ("Fix one at an independently known value" in said) is not tie
