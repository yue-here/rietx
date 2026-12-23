"""H/L follows S/L where no receiving-slit height is declared (WP-2012, #1910).

The Finger-Cox-Jephcoat weight is symmetric in S/L and H/L, so the two lab
presets refine one number.  Where H/L is 0, nothing was declared and
``Stage.tie_axial`` ties the pair.  Where the caller said anything about either
ratio, that stands.  The truth here has S/L = H/L = 0.03, so a tied fit has the
right model and the hold at 0 does not.
"""

import numpy as np
import pytest

import rietx as rx
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.refine import _guard_diagnostics
from rietx.report.apply import stage_for
from rietx.report.schemas import SuggestedAction
from rietx.strategy.refit import _collapse
from rietx.strategy.staged import PLAN_PRESETS, GuardFinding, GuardReport
from tests.test_lab_instrument import _noisy_rutile_pair

SL, HL = "instrument.geometry.axial_sl", "instrument.geometry.axial_hl"


@pytest.fixture(scope="module")
def data():
    return _noisy_rutile_pair((0.03, 0.03), 0)[1]


def _ref():
    return _noisy_rutile_pair((0.03, 0.03), 0)[0]


def _stage(**kw):
    kw = {"max_iter": 20, "tie_axial": "auto"} | kw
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
    assert res.stages[-1].seeded == {SL: 0.02}
    sl, hl = (res.parameter(p) for p in (SL, HL))
    assert hl.value == sl.value and hl.stderr == pytest.approx(sl.stderr)
    assert abs(sl.value - 0.03) < 4 * sl.stderr
    held = _run(_ref(), data, _stage(tie_axial=False))
    assert held.stages[-1].tied == {}
    assert held.parameter(SL).value / sl.value == pytest.approx(np.sqrt(2), abs=0.1)


def test_both_lab_presets_ask_for_it_and_no_other_does():
    asking = {name: [s.name for s in plan().stages if s.tie_axial]
              for name, plan in PLAN_PRESETS.items()}
    assert {n: names for n, names in asking.items() if names} == {
        "lab_bragg_brentano": ["lines_axial"], "lab_calibrate": ["lines_axial"]}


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


def _tie_hl(ref):
    ref.tie(HL, SL, scale=0.5)


@pytest.mark.parametrize("say, hl_over_sl", [
    (_declared, None), (_equal, None), (_fix_hl, 0.0), (_hold_hl, 0.0),
    (_refine_hl, None), (_tie_hl, 0.5)])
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
    assert ref.history.nodes[tied].action.tie_axial == "auto"
    assert "tie_axial='auto'" in ref.history.nodes[tied].action.api_call()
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


def test_use_preset_ties_the_pair_a_flag_cannot(data):
    ref = _ref()
    assert HL in ref.use_preset("lab_bragg_brentano")
    assert _rows(ref)[1].tie is not None
    declared = _ref()
    _declared(declared)
    assert HL not in declared.use_preset("lab_bragg_brentano")
    assert _rows(declared)[1].tie is None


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


def test_the_one_stage_refit_and_the_report_action_carry_it():
    assert _collapse(PLAN_PRESETS["lab_calibrate"]()).stages[0].tie_axial == "auto"
    assert _collapse(PLAN_PRESETS["mccusker_default"]()).stages[0].tie_axial is False
    action = SuggestedAction(kind="refine_axial_asymmetry", parameter_paths=[SL],
                             rationale="", confidence=0.5)
    assert stage_for(action).tie_axial == "auto"
    other = SuggestedAction(kind="refine_zero_shift", rationale="", confidence=0.5,
                            parameter_paths=["instrument.zero_shift"])
    assert stage_for(other).tie_axial is False


@pytest.mark.parametrize("value", [True, "always", 1, None])
def test_only_the_two_values_are_taken(value):
    with pytest.raises(ValueError, match="tie_axial"):
        rx.Stage("axial", [SL], tie_axial=value)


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
    assert ("tie_equal" in said, "different stages" in said) == (tie, not tie)
