"""H/L follows S/L where no receiving-slit height is declared (WP-2012, #1910).

The Finger-Cox-Jephcoat weight is symmetric in S/L and H/L, so the two lab
presets refine one number.  Where H/L is 0, nothing was declared and
``Stage.tie_axial_ratios`` ties the pair.  Where the caller said anything about either
ratio, that stands.  The truth here has S/L = H/L = 0.03, so a tied fit has the
right model and the hold at 0 does not.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import rietx as rx
from rietx.io.recipe import read_recipe
from rietx.model.forward import AXIAL_HL_START, AXIAL_SL_START, axial_start_scale
from rietx.model.profiles.fcj import fcj_extent_deg
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.refine import _guard_diagnostics
from rietx.report import predict_then_verify
from rietx.report.apply import stage_for
from rietx.report.schemas import SuggestedAction
from rietx.schemas.structure import lebail_scaffold
from rietx.strategy.refit import _collapse
from rietx.strategy.staged import (
    PLAN_PRESETS,
    GuardFinding,
    GuardReport,
    _correlation_findings,
)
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
    assert res.stages[-1].seeded == {SL: pytest.approx(0.015)}
    sl, hl = (res.parameter(p) for p in (SL, HL))
    assert hl.value == sl.value and hl.stderr == pytest.approx(sl.stderr)
    assert abs(sl.value - 0.03) < 4 * sl.stderr
    held = _run(_ref(), data, _stage(tie_axial_ratios=False))
    assert held.stages[-1].tied == {}
    assert held.parameter(SL).value / sl.value == pytest.approx(np.sqrt(2), abs=0.1)


def _powderline(name, plan):
    """The stage before the axial one, that one, and the fit, on a 0.1665 Å
    scan with lines from 2° 2θ and no axial divergence declared."""
    recipe = read_recipe(DATA / "powderline" / name / "input.json")
    geometry = recipe.instrument.geometry
    geometry.axial_sl.value = geometry.axial_hl.value = 0.0
    res = rx.Refinement(recipe.structure, recipe.instrument, history=False).fit(
        recipe.pattern, plan=plan, two_theta_limits=recipe.limits)
    index = [s.name for s in res.stages].index("lines_axial")
    return *res.stages[index - 1:index + 1], res


@pytest.mark.slow  # 49 iterations on 400 nodes a line
def test_a_start_with_a_tail_forty_widths_long_comes_back(monkeypatch):
    """S/L = H/L = 0.02 smears this scan's first lines over 40 FWHM, and its
    data want 0.  At 64 nodes a line the smear was a row of lumps, and the
    stage stopped where they met the peaks: S/L 0.0201, Rwp 0.241 over the
    0.073 it started from."""
    monkeypatch.setattr(refine_mod, "axial_lift_start", lambda *a: 0.02)
    before, axial, res = _powderline("example_DRX_33", "lab_bragg_brentano")
    assert axial.seeded == {SL: 0.02} and axial.rwp <= before.rwp
    assert res.statistics.rwp == pytest.approx(0.0723, abs=5e-4)
    assert res.parameter(SL).value < 1e-4


@pytest.mark.parametrize("name, plan, rwp, sl", [
    ("example_DRX_33", "lab_bragg_brentano", 0.0723, 0.0),
    ("example_LaB6", "instrument_calibrate", 0.0433, 0.00114)])
def test_a_pair_starts_no_wider_than_its_peaks(name, plan, rwp, sl):
    """The two lab starts sum to a 23 FWHM tail here.  Sized from the scan
    (``axial_start_scale``) the pair starts under half the lab number, and the
    stage ends no higher than it began."""
    before, axial, res = _powderline(name, plan)
    assert axial.tied == {HL: SL} and 0 < axial.seeded[SL] < AXIAL_HL_START / 2
    assert axial.rwp <= before.rwp
    assert res.statistics.rwp == pytest.approx(rwp, abs=5e-4)
    assert res.parameter(SL).value == pytest.approx(sl, abs=1e-4)


@pytest.mark.parametrize("plan", ["lab_bragg_brentano", "instrument_calibrate"])
def test_a_tied_pair_starts_past_the_false_minimum_at_zero(plan, monkeypatch):
    """CPD brucite has two minima along S/L = H/L, at 0 and at 0.030, with a
    rise between that tops out near 0.014.  The eleven other patterns of that
    diffractometer that read one S/L from every start read 0.029 to 0.033.
    A start at 0.01 ends on 0, ``converged``."""
    from rietx.viz.compare import STANDARD_BY_KEY

    built = STANDARD_BY_KEY["brucite"].build(DATA)

    def fit():
        structure = built.structure.model_copy(deep=True)
        cell = structure.phases[0].cell
        for axis, value in zip("abc", (3.1497, 3.1497, 4.7703), strict=True):
            getattr(cell, axis).value = value
        instrument = rx.Instrument.bragg_brentano(
            radiation="CuKa", monochromator_two_theta=26.6)
        return rx.Refinement(structure, instrument, history=False).fit(
            built.data, plan=plan, mode="pawley", telemetry=False)

    res = fit()
    axial = next(s for s in res.stages if s.name == "lines_axial")
    assert axial.seeded == {SL: pytest.approx(0.015)}
    assert res.parameter(SL).value == pytest.approx(0.0302, abs=5e-4)
    monkeypatch.setattr(refine_mod, "axial_lift_start", lambda *a: 0.01)
    low = fit()
    assert low.parameter(SL).value < 1e-4 and low.status == "converged"


def test_a_neutron_calibration_reaches_its_answer_from_the_tied_start():
    """ILL D1B Co3O4 at 2.52 Å, from a width near its lines' 0.6°."""
    instrument = rx.Instrument.constant_wavelength_neutron(2.52)
    instrument.profile.w.value = 0.09
    structure = lebail_scaffold("F d -3 m:2", (8.084,) * 3 + (90.0,) * 3)
    res = rx.Refinement(structure, instrument, history=False).fit(
        rx.read_pattern(DATA / "d1b_co3o4_quench" / "1173q-300K.dat"),
        plan="instrument_calibrate", mode="pawley", two_theta_limits=(15, 128),
        telemetry=False)
    assert res.statistics.rwp < 0.045


def _scaled(two_theta, area, fwhm=0.05):
    """``axial_start_scale`` of lines at these positions and areas, σ = 1."""
    pos, area = np.asarray(two_theta, float), np.asarray(area, float)
    model = SimpleNamespace(
        phases=[None], reflection_support=lambda ip, values: [area],
        phase_peaks=lambda ip, values: [(pos, np.full(len(pos), fwhm), None, area)],
        peak_gamma_eta=lambda w1, w2: (w1, None))
    return axial_start_scale(model, {})


@pytest.mark.parametrize("two_theta", [2.0, 5.0, 12.0, 170.0])
def test_the_lift_is_a_tail_one_width_long(two_theta):
    """FCJ's own extent at the scaled start, against the peak's width."""
    scale = _scaled([two_theta], [100.0])
    assert 0 < scale < 1
    extent = fcj_extent_deg(two_theta, AXIAL_SL_START * scale, AXIAL_HL_START * scale)
    assert extent == pytest.approx(0.05, rel=0.02)


def test_the_lift_is_sized_by_the_lines_the_data_see():
    strong = _scaled([4.0, 30.0], [100.0, 100.0])
    assert strong == pytest.approx(_scaled([4.0], [100.0]), rel=0.01)
    # one too weak to see, below the strong line, moves the start 2 %
    assert _scaled([2.0, 4.0], [0.5, 100.0]) == pytest.approx(
        _scaled([4.0], [100.0]), rel=0.02)
    # a laboratory standard's lines start at the full number, and so does a
    # pattern with no line in it
    assert _scaled([21.36, 30.38], [100.0, 160.0], fwhm=0.08) == 1.0
    assert _scaled([4.0], [0.0]) == 1.0


@pytest.mark.slow  # two axial solves on 0.1665 Å lines
def test_a_plan_read_off_the_flags_ends_on_the_sized_pair():
    """``plan_from_flags``' closing stage lifts S/L off zero again, by the
    preset stage's own rule.  Until WP-2012 it took S/L's lone 0.02 for a tied
    pair too, and this fit ended at Rwp 0.241."""
    recipe = read_recipe(DATA / "powderline" / "example_DRX_33" / "input.json")
    geometry = recipe.instrument.geometry
    geometry.axial_sl.value = geometry.axial_hl.value = 0.0
    ref = rx.Refinement(recipe.structure, recipe.instrument, history=False)
    ref.use_preset("lab_bragg_brentano")
    res = ref.fit(recipe.pattern, two_theta_limits=recipe.limits, telemetry=False)
    assert res.stages[-1].name == "final"
    assert 0 < res.stages[-1].seeded[SL] < AXIAL_HL_START / 2
    assert res.statistics.rwp == pytest.approx(0.0723, abs=5e-4)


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
    assert [s for s in starts if s[0] == "axial"] == [
        ("axial", pytest.approx(0.015), pytest.approx(0.015))] * 2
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
                             rationale="")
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
    for instrument, truth in zip(series.fitted_instruments.values(), (0.03, 0.02)):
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
    for instrument, truth in zip(series.fitted_instruments.values(), truths):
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
    first, second = (i.geometry for i in series.fitted_instruments.values())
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
                             rationale="")
    assert stage_for(action).tie_axial_ratios == "auto"
    other = SuggestedAction(kind="refine_zero_shift", rationale="",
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


def test_a_larger_flat_group_still_says_to_tie_the_axial_pair():
    """The tie names the two ratios alone, never the whole group (WP-1460)."""
    _, flat = _correlation_findings(np.ones((3, 3)), [SL, "vars.q", HL], 0.98)
    (d,) = _guard_diagnostics(GuardReport(flat_directions=flat))
    assert len(d.where) == 3
    assert f"tie_equal({[SL, HL]})" in d.suggestion
    assert d.suggestion.startswith("Fix one at an independently known value")


def test_a_joint_group_says_to_tie_each_patterns_axial_pair_in_order():
    """One tie per pattern, in the group's order and never a set's (WP-1460)."""
    pairs = [[f"pattern.{h}.{p}" for p in (SL, HL)] for h in range(3)]
    paths = [p for pair in pairs for p in pair]
    _, flat = _correlation_findings(np.ones((6, 6)), paths, 0.98)
    (d,) = _guard_diagnostics(GuardReport(flat_directions=flat))
    assert " and ".join(f"ref.tie_equal({pair})" for pair in pairs) in d.suggestion
