"""WP-1320: a phase fraction the pattern cannot fix.

A trace phase's scale trades against its width.  Broadened far enough, its
peaks become a hump the background shares, and its scale can then grow at
almost no χ² cost, so the χ² surface along that ridge can hold separate basins
at one χ², each with ordinary curvature and a tight esd.  The fit reports
whichever it reached, and the esd — the curvature *there* — cannot see the
other.  Issue #203 measured it on a lab in-situ pattern (1.41 ± 0.65 wt%
against basins at 0 %, ~1.5 % and 98.7 % within 0.011 pp of Rwp); that data
is not in the repository, so the fixture here is synthetic.

**The fixture.**  LaB₆ with a trace of CaF₂ under lab Cu Kα, plus a 10-count
amorphous hump that the fitted six-term Chebyshev cannot follow.  A stiff
background is what recruits a phase smeared into a hump as extra background,
which is what puts the absurd basin at the same χ² as the true one.  The
**control** drops the hump and carries five times the CaF₂, the shape of
#203's 200 °C pattern: one minimum.

**Verified before anything asserts on it** — the width profile is first run by
hand, with public verbs only (``branch``, ``set_vary``, ``set_values``,
``run_stage``), at a sharp width, a barrier width and a hump-sized width, so
the fixture's two basins are established independently of the probe that the
second half of the module tests (``Refinement.profile_fraction``).  The
numbers the manual's QPA chapter quotes are this module's.
"""

import dataclasses
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx import Instrument, PatternData
from rietx.model.forward import compile_model
from rietx.model.profiles.caglioti import gaussian_fwhm, lorentzian_fwhm
from rietx.params.vector import ParameterTable
from rietx.schemas.common import Parameter
from rietx.schemas.fraction import FRACTION_PROFILE_N_FWHM, FractionProfile
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.plan import CLOSING_WINDOW_TOL
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from rietx.strategy.fraction_profile import (
    WIDTH_TERMS,
    _dip_can_reach,
    _solve_end,
    default_fwhm_grid,
    width_fwhm,
    width_value,
)
from rietx.strategy.staged import RefinementPlan, Stage

pytestmark = pytest.mark.xdist_group("qpa-multimodal")

OUT = Path(__file__).parent / "output"
TWO_THETA = np.arange(15.0, 100.0, 0.02)
TRUE_BACKGROUND = (200.0, -60.0, 20.0)
#: (height in counts, centre and FWHM in degrees 2θ) — an amorphous hump
HUMP = (10.0, 30.0, 15.0)
TRACE_SCALE = 2e-6          # CaF₂ at ~1 wt% of the crystalline content
CONTROL_SCALE = 1e-5        # five times more, and no hump: one basin
FITTED_BACKGROUND_TERMS = 6
AXIS = "phases.1.lor_strain"
#: the Δχ² for one parameter at 95 %, before the χ²_red·f² scaling
DCHI2_95 = 3.84
FREE = ["phases.*.scale", "phases.*.cell.*", "instrument.background.*",
        "instrument.zero_shift", "instrument.profile.w", "phases.*.lor_strain"]
PLAN = RefinementPlan(stages=[
    Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
    Stage("cell", ["phases.*.cell.*", "instrument.zero_shift"]),
    Stage("width", FREE),
], closing_window_tol=CLOSING_WINDOW_TOL)   # declared, not inherited: off by default since WP-2222


def _p(value: float) -> Parameter:
    return Parameter(value=value)


def _models(trace_scale: float, n_background: int) -> tuple[Structure, Instrument]:
    lab6 = Phase(name="LaB6", space_group="P m -3 m", cell=Cell.cubic(4.1566),
                 atoms=[Atom(label="La", species="La", x=_p(0.0), y=_p(0.0), z=_p(0.0)),
                        Atom(label="B", species="B", x=_p(0.1993), y=_p(0.5), z=_p(0.5))])
    caf2 = Phase(name="CaF2", space_group="F m -3 m", cell=Cell.cubic(5.4631),
                 atoms=[Atom(label="Ca", species="Ca2+", x=_p(0.0), y=_p(0.0), z=_p(0.0)),
                        Atom(label="F", species="F1-", x=_p(0.25), y=_p(0.25), z=_p(0.25))])
    structure = Structure(phases=[lab6, caf2])
    structure.phases[0].scale.value = 1e-3
    structure.phases[1].scale.value = trace_scale
    structure.phases[0].lor_strain.value = 0.02
    structure.phases[1].lor_strain.value = 0.05
    instrument = Instrument.bragg_brentano(radiation="CuKa")
    coefficients = list(TRUE_BACKGROUND) + [0.0] * (n_background - len(TRUE_BACKGROUND))
    instrument.background = BackgroundChebyshev(
        coefficients=[_p(v) for v in coefficients])
    return structure, instrument


def _synthesize(trace_scale: float, hump) -> PatternData:
    structure, instrument = _models(trace_scale, len(TRUE_BACKGROUND))
    blank = PatternData(two_theta=TWO_THETA.tolist(),
                        intensity=np.zeros_like(TWO_THETA).tolist())
    model = compile_model(structure, instrument, blank, mode="rietveld")
    table = ParameterTable(structure, instrument)
    y = model.evaluate(table.decode(table.x0()))
    tt = np.asarray(model.tt)
    if hump is not None:
        height, centre, fwhm = hump
        y = y + height * np.exp(-4.0 * np.log(2.0) * ((tt - centre) / fwhm) ** 2)
    y = np.random.default_rng(3).poisson(np.maximum(y, 1.0)).astype(float)
    return PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def _fitted(trace_scale: float, hump):
    data = _synthesize(trace_scale, hump)
    ref = rx.Refinement(*_models(trace_scale, FITTED_BACKGROUND_TERMS))
    result = ref.fit(data, plan=PLAN, telemetry=False)
    return ref, result, data


@pytest.fixture(scope="module")
def multimodal():
    return _fitted(TRACE_SCALE, HUMP)


@pytest.fixture(scope="module")
def control():
    return _fitted(CONTROL_SCALE, None)


def _data_chi2(result) -> float:
    """The data's own χ², Σ w·Δ² — ``statistics.chi2`` is reduced."""
    st = result.statistics
    return st.chi2 * (st.n_points - st.n_free_parameters)


def _cut(result) -> float:
    """95 % Δχ² scaled by the calibration every esd already carries."""
    st = result.statistics
    return DCHI2_95 * st.chi2 * st.esd_inflation ** 2


def _pinned(ref, data, values):
    """The docs' width profile, on a branch: (value, W, χ², result) per value."""
    trial = ref.branch()
    trial.set_vary([AXIS], False)
    rows = []
    for value in values:
        trial.set_values({AXIS: value})
        r = trial.run_stage(data, rx.Stage("width_pin", []), telemetry=False)
        rows.append((value, r.qpa.phases[1].weight_fraction, _data_chi2(r), r))
    return rows


def test_the_trace_fixture_has_two_basins_at_one_chi2(multimodal):
    """A sharp basin and a hump basin, both admissible, a barrier between."""
    ref, result, data = multimodal
    sharp, barrier, hump = _pinned(ref, data, [0.03, 10.0, 80.0])
    best = min(sharp[2], barrier[2], hump[2], _data_chi2(result))
    cut = _cut(result)
    assert sharp[2] - best <= cut
    assert hump[2] - best <= cut
    assert barrier[2] - best > cut, "no barrier: one ridge, not two basins"
    assert sharp[1] < 0.03 < 0.5 < hump[1], (sharp[1], hump[1])
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / "qpa_multimodal_fit.png"))
    hump[3].plot(path=str(OUT / "qpa_multimodal_hump_basin.png"))


def test_the_fit_reports_the_sharp_basin_with_a_tight_esd_and_no_finding(multimodal):
    """The premise: a confident point, and nothing that points at the phase."""
    _, result, _ = multimodal
    row = result.qpa.phases[1]
    # 0.0119 ± 0.0039 on data drawn at the declared stages' windows; drawn at the
    # closing stage's (WP-2002), nearer the 0.0069 the fixture holds
    assert row.weight_fraction == pytest.approx(0.0093, abs=0.0005)
    # 0.0053 before #674: the esd carries eqs (10)-(12)'s factor, 0.74× the run-sum's here
    assert row.weight_fraction_stderr == pytest.approx(0.0033, abs=0.0005)
    naming = [d.code for d in result.diagnostics
              if any("CaF2" in w or w.startswith("phases.1.") for w in d.where)]
    assert not naming, naming


def test_the_control_has_one_basin(control):
    """No hump and five times the trace: the hump-sized width is excluded."""
    ref, result, data = control
    # the sharp basin probed at the true width, 0.05: this trace's width is
    # measured, 0.070(22), and 0.03 sits 1.8 esd below it, at Δχ² 5.18 against
    # the cut's 5.12 (WP-2002)
    sharp, barrier, hump = _pinned(ref, data, [0.05, 10.0, 80.0])
    best = min(sharp[2], barrier[2], hump[2], _data_chi2(result))
    cut = _cut(result)
    assert sharp[2] - best <= cut
    assert barrier[2] - best > 10 * cut
    assert hump[2] - best > 10 * cut
    OUT.mkdir(exist_ok=True)
    result.plot(path=str(OUT / "qpa_multimodal_control_fit.png"))


# -- the probe: Refinement.profile_fraction ----------------------------------


def _basins(profile) -> int:
    """Runs of admissible grid points separated by inadmissible ones, per axis."""
    runs = 0
    for axis in profile.axes:
        flags = [p.admissible for p in profile.points if p.axis == axis]
        runs += sum(1 for i, a in enumerate(flags) if a and (i == 0 or not flags[i - 1]))
    return runs


@pytest.fixture(scope="module")
def multimodal_profile(multimodal):
    ref, _, data = multimodal
    before = {row.path: row.value for row in ref.parameters()}
    head = ref.history.head
    return ref.profile_fraction(data, "CaF2"), (before, head)


def test_the_profile_spans_both_basins_and_says_so(multimodal_profile):
    profile, _ = multimodal_profile
    assert profile.axes == [AXIS]
    assert _basins(profile) == 2
    assert profile.range_low < 0.02 and profile.range_high > 0.5
    assert profile.fit_admissible
    [finding] = profile.diagnostics
    assert finding.code == "QPA_FRACTION_RANGE"
    assert finding.level == "info"
    assert finding.where == ["phases.1.scale", AXIS]
    assert finding.value == profile.excess > 20
    assert f"{100 * profile.range_high:.3g} %" in finding.message


def test_the_control_profile_confirms_the_esd_and_states_it(control):
    """One basin, and every admissible fraction inside W ± 1.96 esd.

    The second half is the calibration claim: Δχ² scaled by χ²_red·f² is the
    esd's own scale, so a profile along a healthy minimum lands inside the
    interval the esd already quotes (0.72 of its half-width here).  The
    profile still states it, in the same info record the trace case gets:
    no threshold decides whether the record exists (WP-2002, B12).
    """
    ref, _, data = control
    profile = ref.profile_fraction(data, "CaF2")
    assert _basins(profile) == 1
    # both ends solved, so the range is the profile's and not the grid's
    ends = [p for p in profile.points if p.admissible]
    for end in (ends[0], ends[-1]):
        assert end.delta_chi2 >= 0.99 * profile.delta_chi2_cut, end
    assert profile.excess < 1.0
    [finding] = profile.diagnostics
    assert finding.code == "QPA_FRACTION_RANGE"
    assert finding.level == "info"
    assert finding.value == profile.excess
    assert f"{100 * profile.range_low:.3g} %" in finding.message


def _range_at(monkeypatch, ref, data, **grid) -> tuple[float, float]:
    from rietx.strategy import fraction_profile

    with monkeypatch.context() as m:
        for name, value in grid.items():
            m.setattr(fraction_profile, name, value)
        profile = ref.profile_fraction(data, "CaF2")
    assert profile.fit_admissible
    return profile.range_low, profile.range_high


#: (CaF₂ scale, hump): 3.7, 12 and 58 wt % with one basin, and the trace with two
GRID_CASES = [(CONTROL_SCALE, None), (4e-5, None), (4e-4, None), (TRACE_SCALE, HUMP)]


@pytest.mark.slow
@pytest.mark.parametrize(("scale", "hump"), GRID_CASES)
def test_the_grid_only_finds_the_basins(scale, hump, monkeypatch):
    """``FRACTION_PROFILE_N_FWHM`` and ``_FWHM_MIN``: each end of the range is
    solved, so neither moves one by a tenth of an esd (WP-2017 group O), nor
    does the χ² tolerance an end is solved to and a dip is followed at.  Run
    as given, the same default grid misses the ends by 0.3 to 1.4 esd."""
    ref, result, data = _fitted(scale, hump)
    bar = 0.1 * result.qpa.phases[1].weight_fraction_stderr
    shipped = _range_at(monkeypatch, ref, data)
    for grid in ({"FRACTION_PROFILE_N_FWHM": 7}, {"FRACTION_PROFILE_N_FWHM": 33},
                 {"FRACTION_PROFILE_FWHM_MIN": 0.003},
                 {"FRACTION_PROFILE_FWHM_MIN": 0.03},
                 {"PARAMETER_INTERVAL_CHI2_TOL": 0.003},
                 {"PARAMETER_INTERVAL_CHI2_TOL": 0.03}):
        assert _range_at(monkeypatch, ref, data, **grid) == pytest.approx(
            shipped, abs=bar), grid
    if hump is None:
        span = data.two_theta[-1] - data.two_theta[0]
        plain = ref.profile_fraction(data, "CaF2", fwhm=default_fwhm_grid(span))
        assert plain.range_high < shipped[1] - bar


@pytest.mark.slow
def test_the_reach_of_the_grid_decides_which_basins_are_seen(multimodal, monkeypatch):
    """``FRACTION_PROFILE_FWHM_MAX_SPAN`` is a choice: at 0.3 of the span the
    fixture's hump basin is past the grid, and the range reads as one basin's."""
    ref, _, data = multimodal
    assert _range_at(monkeypatch, ref, data)[1] > 0.5
    assert _range_at(monkeypatch, ref, data, FRACTION_PROFILE_FWHM_MAX_SPAN=0.3)[1] < 0.03


def test_an_end_where_chi2_jumps_is_pinned_and_the_search_stops():
    """χ² that jumps over the cut has no width on it.  The search closes on the
    jump and stops."""
    for height in (2.0, 1e3):
        seen = []

        def chi2(x, height=height):
            seen.append(x)
            return 0.1 if x < 0.7 else height
        _solve_end(chi2, (0.3, 0.1), (1.5, height), 0.0, 1.0)
        assert max(x for x in seen if x < 0.7) == pytest.approx(0.7, rel=2e-3)
        assert len(seen) < 30, (height, len(seen))


def test_an_end_that_cannot_widen_the_range_costs_no_refit(multimodal_profile):
    """The range ends at the lowest and the highest admissible fraction alone,
    so the ends either side of the barrier stay where the grid left them."""
    profile, _ = multimodal_profile
    cut = profile.delta_chi2_cut
    points = profile.points
    ends = [p for a, p, b in zip(points, points[1:], points[2:])
            if p.admissible and not (a.admissible and b.admissible)]
    inner = [p for p in ends
             if profile.range_low < p.weight_fraction < profile.range_high]
    assert inner and all(p.delta_chi2 < 0.99 * cut for p in inner)
    assert len(points) < 17                    # what solving all of them took


def test_the_end_search_stops_where_its_caller_has_enough():
    seen = []

    def chi2(x):
        seen.append(x)
        return x * x
    _solve_end(chi2, (0.0, 0.0), (4.0, 16.0), 0.0, 1.0, lambda x_in, x_out: True)
    assert not seen
    _solve_end(chi2, (0.0, 0.0), (4.0, 16.0), 0.0, 1.0,
               lambda x_in, x_out: x_in > 0.9)
    assert seen[-1] > 0.9 and all(x <= 0.9 for x in seen[:-1])


def test_a_jump_beside_zero_width_is_pinned_on_the_grids_own_scale():
    """No width above 0 is close to 0 in proportion, so the search would halve
    towards it until the floats ran out."""
    seen = []

    def chi2(x):
        seen.append(x)
        return 1e3
    _solve_end(chi2, (0.0, 0.1), (0.01, 1e3), 0.0, 1.0)
    assert len(seen) < 30, len(seen)


def test_a_dip_is_followed_only_where_it_could_reach_the_cut():
    """A curve as steep as its measured flanks bounds how deep a dip can go."""
    a, b, c = (1.0, 110.0), (2.0, 100.0), (3.0, 110.0)
    # 10 a unit each side: at best ½(110 + 100) − ½·10 = 100 between two of them
    assert _dip_can_reach(a, b, c, 100.0)
    assert not _dip_can_reach(a, b, c, 99.0)
    # one steep flank lets the other side go deeper
    assert _dip_can_reach((1.0, 200.0), b, c, 56.0)
    assert not _dip_can_reach((1.0, 200.0), b, c, 54.0)


def test_a_refit_keeps_what_the_fit_held():
    """The profile is over the fit's own model (WP-2017 Q30).

    With every phase's strain free, the fit holds the instrument's Y, its twin.
    Pinning CaF₂'s strain used to free Y again, and on cpd-1a Y went negative
    and undid the pin."""
    data = _synthesize(4e-5, None)
    ref = rx.Refinement(*_models(4e-5, FITTED_BACKGROUND_TERMS))
    result = ref.fit(data, telemetry=False, plan=RefinementPlan(
        stages=[*PLAN.stages[:2], Stage("width", [*FREE, "instrument.profile.y"])],
        closing_window_tol=CLOSING_WINDOW_TOL))
    assert result.stages[-1].held == ["instrument.profile.y"]
    before = set(ref.history.nodes)
    ref.profile_fraction(data, "CaF2", axes=[AXIS], fwhm=[0.0, 0.2, 1.0])
    refits = [ref.history[n] for n in ref.history.nodes if n not in before]
    held = {n.state.instrument.profile.y.value for n in refits}
    assert refits and held == {ref.instrument.profile.y.value}


def test_a_refit_that_did_not_finish_starts_no_other(control, monkeypatch):
    """A refit stopped far above the cut can have walked anywhere, so the next
    width starts from the last one that finished or came under the cut
    (WP-2017).  A window of three evaluations stops some here."""
    from rietx.optimize import lm

    monkeypatch.setattr(lm, "_SLOW_DESCENT_WINDOW", 3)
    ref, _, data = control
    profile = ref.profile_fraction(data, "CaF2", fwhm=[0.0, 0.05, 2.0, 8.0, 30.0])
    unfinished = {p.node_id for p in profile.points
                  if p.status == "chi2_out_of_reach" and not p.admissible}
    assert unfinished, [p.status for p in profile.points]
    for p in profile.points:
        node = ref.history[p.node_id]
        while node.parents:
            assert node.parents[0] not in unfinished, p.fwhm
            node = ref.history[node.parents[0]]


@pytest.mark.slow
@pytest.mark.parametrize(("scale", "hump"), GRID_CASES)
def test_where_a_refit_stops_moves_no_end(scale, hump, monkeypatch):
    """``FRACTION_PROFILE_STOP_ESD`` bounds what a refit leaves in a fraction
    (WP-2017): both ends hold against a stop a hundred times finer.  No refit
    here is given up, so these fits say nothing about that rule."""

    ref, result, data = _fitted(scale, hump)
    esd = result.qpa.phases[1].weight_fraction_stderr
    shipped = _range_at(monkeypatch, ref, data)
    assert _range_at(monkeypatch, ref, data,
                     FRACTION_PROFILE_STOP_ESD=1e-4) == pytest.approx(
        shipped, abs=0.02 * esd)


def test_every_refit_of_a_search_runs_as_the_fit_it_is_read_against(
        control, monkeypatch):
    """The refits between the grid's points start from earlier refits, and still
    run under the settings of the step the caller returned to, a peak window's
    slack among them (#2607), never those of the fit that came after it."""
    _, _, data = control
    ref = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS))
    stages = [*PLAN.stages[:-1],
              dataclasses.replace(PLAN.stages[-1], window_slack_deg=0.3)]
    fit = ref.fit(data, telemetry=False, plan=RefinementPlan(stages=stages))
    ref.fit(data, telemetry=False,
            plan=RefinementPlan(stages=[Stage("later", ["phases.0.scale"])]))
    ref.checkout(fit.node_id)
    ref.report()
    ran, run_stage = [], rx.Refinement.run_stage

    def spy(self, data, stage, **kw):
        ran.append((stage.window_slack_deg, kw["shift_over_esd_tol"]))
        return run_stage(self, data, stage, **kw)

    monkeypatch.setattr(rx.Refinement, "run_stage", spy)
    profile = ref.profile_fraction(data, "CaF2")
    assert len(ran) == len(profile.points) > FRACTION_PROFILE_N_FWHM + 1
    assert set(ran) == {(0.3, None)}
    assert profile.fit_admissible and profile.excess < 1.0


def test_the_profile_moves_nothing(multimodal, multimodal_profile):
    """No accepted value moves anywhere the probe merely reports."""
    ref, result, _ = multimodal
    _, (before, head) = multimodal_profile
    assert ref.result_ is result
    assert {row.path: row.value for row in ref.parameters()} == before
    # the branch shares the tree, and a project reopens at its HEAD
    assert ref.history.head == head


def test_a_trial_carries_the_callers_declarations_with_or_without_history():
    """``_trial`` is ``branch`` without a history too — ties, variables, holds."""
    for history in (True, False):
        ref = rx.Refinement(*_models(CONTROL_SCALE, 3), history=history)
        ref.add_variable("w", 0.05)
        ref.tie("phases.1.lor_size", "phases.0.lor_size")
        ref.hold(["phases.0.cell.a"])
        trial = ref._trial()
        assert trial is not ref and trial.structure is not ref.structure
        assert set(trial._ties) == set(ref._ties) == {"phases.1.lor_size"}
        assert set(trial._variables) == set(ref._variables) == {"w"}
        # beside the tube's two wavelengths, which its name fixes
        fixed = [[p for p in r._working_table().paths_with_setting(False)
                  if not p.startswith("instrument.source.")] for r in (ref, trial)]
        assert fixed[0] == fixed[1] == ["phases.0.cell.a"]


def test_without_history_the_profile_still_moves_nothing(control):
    _, _, data = control
    ref = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS),
                        history=False)
    result = ref.fit(data, plan=PLAN, telemetry=False)
    before = {row.path: row.value for row in ref.parameters()}
    profile = ref.profile_fraction(data, "CaF2", fwhm=[0.0, 40.0])
    assert [p.fwhm for p in profile.points] == [0.0, 40.0]
    assert ref.result_ is result
    assert {row.path: row.value for row in ref.parameters()} == before


def test_the_profile_refuses_what_it_cannot_answer(control):
    ref, _, data = control
    with pytest.raises(ValueError, match="no phase named"):
        ref.profile_fraction(data, "CaF3")
    with pytest.raises(ValueError, match="not a width term"):
        ref.profile_fraction(data, 1, axes=["phases.1.scale"])
    with pytest.raises(ValueError, match="not a width term"):
        ref.profile_fraction(data, 1, axes=["phases.0.lor_strain"])
    with pytest.raises(RuntimeError, match="run a fit"):
        rx.Refinement(*_models(CONTROL_SCALE, 3)).profile_fraction(data, 1)
    narrow = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS))
    narrow.fit(data, plan=RefinementPlan(stages=[PLAN.stages[0]]), telemetry=False)
    with pytest.raises(ValueError, match="no width term of 'CaF2' is free"):
        narrow.profile_fraction(data, "CaF2")
    structure, instrument = _models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS)
    pawley = structure.phases[1].model_copy(update={"name": "host",
                                                    "intensities": "pawley"})
    beside = rx.Refinement(Structure(phases=[structure.phases[0], pawley]), instrument)
    beside.fit(data, plan=RefinementPlan(stages=[Stage(
        "bkg", ["phases.0.scale", "instrument.background.*"])]), telemetry=False)
    # the reason is the phase's own, never "no reflection" for every cause
    with pytest.raises(ValueError, match="host.*fitted by Pawley"):
        beside.profile_fraction(data, "host")
    lebail = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS))
    lebail.fit(data, mode="lebail", telemetry=False, plan=RefinementPlan(
        stages=[Stage("bkg", ["instrument.background.*"])]))
    with pytest.raises(ValueError, match="'lebail' fit has none"):
        lebail.profile_fraction(data, "CaF2", axes=["phases.1.lor_strain"])
    with pytest.raises(ValueError, match="empty FWHM grid"):
        ref.profile_fraction(data, "CaF2", fwhm=[])
    with pytest.raises(ValueError, match="finite and non-negative"):
        ref.profile_fraction(data, "CaF2", fwhm=[0.0, float("inf")])
    tied = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS))
    tied.tie("phases.1.lor_size", "phases.0.lor_size")
    tied.fit(data, plan=RefinementPlan(stages=[PLAN.stages[0]]), telemetry=False)
    with pytest.raises(ValueError, match="tied to another parameter"):
        tied.profile_fraction(data, "CaF2", axes=["phases.1.lor_size"])


@pytest.mark.parametrize("how", ["hold", "vary", "plan"])
def test_the_profile_refuses_a_scale_the_fit_did_not_refine(control, how):
    """At a fixed scale each refit returns the fraction that value gives.

    Measured on anatase in rutile, 5 wt% true and held at 2 wt% (WP-2073): the
    range was 2.067-2.068 % with an excess of 0.013, which reads as a confirmed
    esd.  The refusal comes before any refit, with ``axes=`` given too.
    """
    _, _, data = control
    ref = rx.Refinement(*_models(CONTROL_SCALE / 2, FITTED_BACKGROUND_TERMS))
    stages = [Stage("bkg", ["phases.0.scale", "instrument.background.*", AXIS])]
    if how == "hold":
        stages[0].turn_on.append("phases.1.scale")
        ref.hold("phases.1.scale")
    elif how == "vary":
        stages[0].turn_on.append("phases.1.scale")
        ref.set_vary(["phases.1.scale"], False)
    ref.fit(data, plan=RefinementPlan(stages=stages), telemetry=False)
    head = ref.history.head
    for axes in (None, [AXIS]):
        with pytest.raises(ValueError, match=r"did not refine phases\.1\.scale"):
            ref.profile_fraction(data, "CaF2", axes=axes)
    assert ref.history.head == head
    # the other phase's scale was refined, so it still has its ridge
    profile = ref.profile_fraction(data, "LaB6", axes=["phases.0.lor_strain"],
                                   fwhm=[0.02])
    assert profile.points[0].weight_fraction is not None


def test_the_profile_takes_a_scale_tied_to_a_refined_one(control):
    """The fit moved it, so the refusal above does not reach it."""
    _, _, data = control
    ref = rx.Refinement(*_models(CONTROL_SCALE, FITTED_BACKGROUND_TERMS))
    ref.tie("phases.1.scale", "phases.0.scale", scale=CONTROL_SCALE / 1e-3)
    ref.fit(data, plan=RefinementPlan(stages=[PLAN.stages[0]]), telemetry=False)
    profile = ref.profile_fraction(data, "CaF2", axes=[AXIS], fwhm=[0.02])
    assert profile.points[0].weight_fraction is not None


@pytest.mark.parametrize("term", WIDTH_TERMS)
def test_a_grid_width_is_the_phases_own_fwhm_at_the_mid_angle(term):
    """``width_value`` inverts the width laws the forward model evaluates."""
    theta, fwhm = 28.75, 0.7
    value = width_value(term, fwhm, theta)
    if term.startswith("lor_"):
        got = lorentzian_fwhm(theta, value if term == "lor_size" else 0.0,
                              value if term == "lor_strain" else 0.0)
    else:
        got = gaussian_fwhm(theta, 0.0, 0.0, 0.0,
                            gauss_size=value if term == "gauss_size" else 0.0,
                            gauss_strain=value if term == "gauss_strain" else 0.0)
    assert float(got) == pytest.approx(fwhm, rel=1e-12)
    assert width_fwhm(term, value, theta) == pytest.approx(fwhm, rel=1e-12)


def test_the_profile_round_trips_through_json(multimodal_profile):
    profile, _ = multimodal_profile
    assert FractionProfile.model_validate_json(profile.model_dump_json()) == profile


def test_a_scale_interval_refits_only_what_the_fit_refined(multimodal, monkeypatch):
    """The profile interval's refits hold nothing the fit refined (WP-2018 Q8).

    A profile likelihood is over one model, the fit's.  On this trace the fit
    holds nothing, and CaF₂'s scale pinned above its value drops the phase
    under the support threshold.  Before the change each such refit re-decided
    the hold, froze CaF₂'s ``cell.a`` and ``lor_strain``, and read a Δχ² the
    free model does not have: 10 of 24 refits held, and the upper end landed at
    4.710e-6, 2.10 esd above the value, on the held profile.  Refitting the
    fit's own free set it is 5.146e-6, 2.56 esd, where the free profile crosses
    the cut; the lower end does not move (macOS arm64, ``[dev]``).
    """
    ref, result, data = multimodal
    path = "phases.1.scale"
    assert result.stages[-1].held == []
    seen = []
    run_stage = rx.Refinement.run_stage

    def spy(self, *args, **kwargs):
        out = run_stage(self, *args, **kwargs)
        stage = out.stages[-1]
        seen.append(list(stage.held) + list(stage.collapsed or []))
        return out

    monkeypatch.setattr(rx.Refinement, "run_stage", spy)
    interval = ref.profile_interval(data, path)
    assert len(seen) == interval.n_refits > 0
    assert all(held == [] for held in seen), seen
    row = next(p for p in result.parameters if p.path == path)
    assert interval.upper_stop == "threshold"
    assert (interval.upper - row.value) / row.stderr > 2.4
    end = next(p for p in interval.points if p.value == interval.upper)
    assert end.delta_chi2 == pytest.approx(interval.delta_chi2_cut, rel=1e-3)
