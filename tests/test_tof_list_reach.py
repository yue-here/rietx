"""A flight-time bank lists every line whose own width and tail reach the data.

The list used to stop a fixed margin past each end of the fitted window, 0.8 %
of its last flight time, whatever the peaks' width (#2531).  A line past that
margin was absent even where its tail lay on the data, and the fit charged the
missing tail to the scale and the displacement parameter.  The margin is now a
floor, and past it a line is listed when its window reaches a channel.

**Every fixture here is synthetic.**  The wide-peak bank's Gaussian and
Lorentzian coefficients and its rates are the public ones #2531 measured with.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter

import matplotlib.pyplot as plt
import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.symmetry import generate_reflections
from rietx.model import forward_tof as ftof
from rietx.model.forward_tof import compile_tof_model
from rietx.params.vector import ParameterTable
from rietx.refine import _list_values, _lists_lines
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.pattern import PatternData
from rietx.schemas.structure import Atom, Cell, Phase, Structure
from rietx.viz.plots import plot_result
from tests.test_rigid_body import OUT

P = rx.Parameter

A0 = 4.05
DIFC = 5100.0
#: #2531's worst bank: at (1 0 0) one FWHM is about the old margin
WIDE = dict(alpha1=0.08866, beta0=0.004957, beta1=0.019516, sig1=287.456, gam1=3.645)
#: fast rates and narrow Gaussians: every line that reaches is inside the margin
NARROW = dict(alpha1=2.0, beta0=0.5, beta1=0.1, sig1=4.0)

T100, T110 = DIFC * A0, DIFC * A0 / np.sqrt(2.0)


_DRAWN: Counter[str] = Counter()


def _png(result):
    """Draw ``result``'s obs/calc/diff to ``tests/output/`` (tests/CLAUDE.md
    § Running) and hand it back, one picture per pattern, named by the test."""
    test = os.environ["PYTEST_CURRENT_TEST"].split("::")[-1].split(" ")[0]
    stem = re.sub(r"[^\w.-]+", "_", f"tof_list_reach_{test}")
    _DRAWN[stem] += 1
    stem = f"{stem}_{_DRAWN[stem]}"
    views = ([result.for_pattern(h) for h in range(len(result.patterns))]
             if hasattr(result, "patterns") else [result])
    OUT.mkdir(exist_ok=True)
    for h, view in enumerate(views):
        plot_result(view, path=str(OUT / f"{stem}_{h}.png"))
    plt.close("all")
    return result


def cubic(scale: float = 1.0, a: float = A0, biso: float = 0.5, **broadening) -> Structure:
    cell = Cell(a=P(value=a), b=P(value=a), c=P(value=a), alpha=P(value=90.0),
                beta=P(value=90.0), gamma=P(value=90.0))
    return Structure(phases=[Phase(
        name="T", space_group="P m -3 m", cell=cell, scale=P(value=scale, min=0.0),
        atoms=[Atom(label="Fe", species="Fe", x=P(value=0.0), y=P(value=0.0),
                    z=P(value=0.0), biso=P(value=biso))],
        **{k: P(value=v, min=0.0) for k, v in broadening.items()})])


def bank(profile: dict, **calibration) -> rx.Instrument:
    inst = rx.Instrument.tof_neutron_bank(
        difc=DIFC, two_theta_bank_deg=63.0, **calibration,
        profile=rx.ProfileTOF(**{k: P(value=v) for k, v in profile.items()}))
    inst.background = BackgroundChebyshev(coefficients=[P(value=60.0), P(value=-5.0)])
    return inst


def pattern(lo: float, hi: float, y=None, step: float = 1e-3) -> PatternData:
    g = np.exp(np.arange(np.log(lo), np.log(hi), step))
    y = np.ones(len(g)) if y is None else y
    return PatternData(intensity_basis="counts", tof=g.tolist(), intensity=list(y),
                       sigma=np.sqrt(np.maximum(y, 1.0)).tolist())


def compiled(structure, instrument, data, solved_lines=None):
    table = ParameterTable(structure, instrument)
    model = compile_tof_model(structure, instrument, data,
                              moving_paths=set(table.moving_paths),
                              solved_lines=solved_lines)
    return model, table.decode(table.x0())


def listed(model) -> list[tuple[int, int, int]]:
    return [tuple(h) for h in model.phases[0].reflections.hkl.tolist()]


def margin_list(model) -> list[tuple[int, int, int]]:
    """The list of the fixed margin alone: every line in ``d_range``."""
    d_lo, d_hi = model.d_range
    refl = generate_reflections(
        "P m -3 m", (A0, A0, A0, 90.0, 90.0, 90.0), 2.0 * d_lo, 180.0,
        2.0 * np.degrees(np.arcsin(d_lo / d_hi)))
    return [tuple(h) for h in refl.hkl.tolist()]


# ------------------------------------------------------------ the list itself

@pytest.mark.parametrize(("lo", "hi"), [
    (3000.0, 24000.0), (6000.0, T100 / 1.0081), (T110 * 1.02, T100 * 0.95)])
def test_a_bank_the_margin_covers_keeps_its_list(lo, hi):
    """Same reflections, same order, same multiplicities: a bank whose peaks
    end inside the margin computes what it always computed."""
    model, _ = compiled(cubic(), bank(NARROW), pattern(lo, hi))
    assert listed(model) == margin_list(model)


def test_the_margins_own_lines_keep_their_place_when_others_join():
    model, _ = compiled(cubic(), bank(WIDE), pattern(6000.0, T100 / 1.0095))
    base = margin_list(model)
    assert (1, 0, 0) not in base
    assert [h for h in listed(model) if h in set(base)] == base


@pytest.mark.parametrize("end", ["long", "short"])
def test_a_line_past_the_margin_whose_tail_reaches_is_listed(end):
    """One line just past the margin at each end, with a window on the data."""
    lo, hi, line = ((6000.0, T100 / 1.0095, (1, 0, 0)) if end == "long"
                    else (T110 + 1.1 * 0.008 * 22000.0, 22000.0, (1, 1, 0)))
    model, _ = compiled(cubic(), bank(WIDE), pattern(lo, hi))
    assert line not in margin_list(model)
    k = listed(model).index(line)
    i0, i1 = model.phases[0].win[0, k]
    assert i1 > i0


@pytest.mark.parametrize(("path", "value"), [("lor_strain", 0.3), ("gauss_strain", 4.0)])
def test_the_specimens_own_width_carries_a_line_in(path, value):
    """The reach is the phase's, not the instrument's alone."""
    data = pattern(6000.0, T100 / 1.0095)
    sharp, _ = compiled(cubic(), bank(NARROW), data)
    broad, _ = compiled(cubic(**{path: value}), bank(NARROW), data)
    assert (1, 0, 0) not in listed(sharp)
    assert (1, 0, 0) in listed(broad)


def test_a_coarse_stage_and_the_answer_share_one_list():
    """The stage schedule sets windows; the lines are the same either way."""
    s, i, data = cubic(), bank(WIDE), pattern(6000.0, T100 / 1.0095)
    lists = [listed(compile_tof_model(s, i, data, lorentz_window_tol=tol))
             for tol in (None, 1e-2)]
    assert lists[0] == lists[1]


# ------------------------------------------- where the laws run past the data

def test_a_width_law_that_turns_negative_past_the_data_is_not_refused():
    """σ²(d) is positive over the data and negative at (1 0 0): that line makes
    no peak there, so it is left out and the bank still compiles."""
    prof = dict(alpha1=0.08866, beta0=0.004957, beta1=0.019516, sig1=300.0)
    inst = bank(prof)
    inst.source.profile_tof.sig2 = P(value=-20.0, min=-np.inf)
    model, _ = compiled(cubic(), inst, pattern(6000.0, T110 * 1.05))
    assert 300.0 - 20.0 * A0 ** 2 < 0.0 < 300.0 - 20.0 * model.d_range[1] ** 2
    assert (1, 0, 0) not in listed(model)


def test_a_calibration_that_turns_over_brings_no_line_back():
    """With DIFA < 0, T(d) falls again past its vertex, so a large d maps back
    onto the data.  No peak is there."""
    inst = bank(WIDE, difa=-861.0)
    model, _ = compiled(cubic(), inst, pattern(3000.0, 6500.0))
    # the vertex is at d = 2.96 Å, below (1 0 0), which it puts at 6.53 ms
    assert inst.source.tof_from_d(A0) < 6600.0
    assert (1, 0, 0) not in listed(model)


def test_a_decay_as_long_as_the_flight_time_still_ends_the_list():
    """9.2 decay lengths outlast the first channel, so a fixed fraction of each
    line's own area would list every line down to d = 0.  Each line counts for
    its d⁴ share instead, and the list ends."""
    slow = dict(alpha1=0.08866, beta0=0.002, sig1=4.0)
    assert ftof.TAIL_EFOLDS / slow["beta0"] > 3000.0
    model, _ = compiled(cubic(), bank(slow), pattern(3000.0, 9000.0))
    d, d_lo = model.phases[0].reflections.d, model.d_range[0]
    assert 0.1 * d_lo < d.min() < 0.9 * d_lo
    assert len(d) > len(margin_list(model))


# ------------------------------ what a line from outside does not take part in

def test_a_line_past_the_margin_does_not_bound_the_width_laws():
    """The σ²(d) ≥ 0 and γ(d) ≥ 0 rows are the fitted range's.  A row at a far
    line held a bank's sig1 and sig2 six esds off their true values."""
    from rietx.optimize.least_squares import tof_gamma_inequalities, tof_sigma_sq_inequalities

    s, inst = cubic(), bank(WIDE)
    table = ParameterTable(s, inst)
    table.set_vary(["instrument.source.profile_tof.sig*",
                    "instrument.source.profile_tof.gam*"], True)
    model = compile_tof_model(s, inst, pattern(6000.0, T100 / 1.0095),
                              moving_paths=set(table.moving_paths))
    assert model.past_margin[0].any()
    inside = np.unique(np.round(model.phases[0].reflections.d[~model.past_margin[0]], 9))
    for rows in (tof_sigma_sq_inequalities, tof_gamma_inequalities):
        (row,) = rows(model, table, table.x0())
        assert len(row.T) == len(inside) + 2                  # and the range's ends


def test_a_width_law_that_turns_negative_mid_stage_keeps_the_far_line_finite():
    model, v = compiled(cubic(), bank(WIDE), pattern(6000.0, T100 / 1.0095))
    v = dict(v)
    p = "instrument.source.profile_tof."
    v[p + "gam1"], v[p + "gam2"], v[p + "sig2"] = 10.0, -3.0, -30.0
    k = listed(model).index((1, 0, 0))
    _pos, _a, _b, sigma, gamma, _i = model.phase_peaks(0, v)[0]
    assert sigma[k] == gamma[k] == 0.0
    assert np.isfinite(model.evaluate(v)).all()
    # α positive to the data's end and negative at (1 0 0): no peak, not a
    # negative one
    v[p + "gam1"], v[p + "gam2"], v[p + "sig2"] = 3.645, 0.0, 0.0
    v[p + "alpha1"] = 0.08866
    v[p + "alpha0"] = -0.08866 / (0.999 * A0)
    assert model.phase_peaks(0, v)[0][5][k] == 0.0
    assert np.min(model.phase_component(0, v)) >= 0.0


def test_a_law_resting_on_zero_keeps_its_far_line():
    """A stage its γ(d) ≥ 0 rows held on zero returns a rounding below it."""
    inst = bank(dict(WIDE, sig1=2000.0, gam1=0.0))
    inst.source.profile_tof.gam1 = P(value=-1e-17, min=-np.inf)
    model, _ = compiled(cubic(), inst, pattern(6000.0, T100 / 1.0095))
    assert (1, 0, 0) in listed(model)


@pytest.mark.parametrize("law", ["gam", "sig"])
def test_a_width_law_the_solve_left_negative_keeps_its_far_line(law):
    """No row holds a law ≥ 0 past the margin, and the solve draws such a line
    at zero width.  The compile at the answer dropped it."""
    model, _ = compiled(cubic(), bank(WIDE), pattern(6000.0, T100 / 1.0095))
    assert (1, 0, 0) in listed(model)
    d0 = 0.9995 * A0                        # past the margin, short of (1 0 0)
    prof = (dict(WIDE, gam2=-WIDE["gam1"] / d0) if law == "gam"
            else dict(WIDE, sig2=0.0))
    answer = bank(prof)
    if law == "sig":        # the field's own floor is 0: a caller's wider one
        answer.source.profile_tof.sig2 = P(value=-WIDE["sig1"] / d0 ** 2, min=-np.inf)
    lines = ftof.solved_lines_of(model, cubic(), answer)
    again, v = compiled(cubic(), answer, pattern(6000.0, T100 / 1.0095), lines)
    assert listed(again) == listed(model)
    at_answer = np.asarray(model.evaluate(v))
    assert np.max(np.abs(np.asarray(again.evaluate(v)) - at_answer)) < 1e-3 * at_answer.max()


def test_a_wider_window_slack_does_not_change_the_list():
    s, i, data = cubic(), bank(WIDE), pattern(6000.0, T100 / 1.0095)
    lists = [listed(compile_tof_model(s, i, data, window_slack_us=us))
             for us in (None, 0.0, 500.0)]
    assert lists[0] == lists[1] == lists[2]


def test_a_phase_with_no_line_in_range_stays_unseen():
    """Both neighbours of an empty window reach it.  The phase still has no line
    in the fitted range, so it is held as before and draws nothing."""
    model, v = compiled(cubic(), bank(WIDE), pattern(T110 + 300.0, T100 - 300.0))
    refl, past = ftof._generate_bank_reflections(
        bank(WIDE).source, cubic().phases[0], 0, (A0, A0, A0, 90.0, 90.0, 90.0),
        *model.d_range, model.tof_min, model.tof_max)
    assert past.all() and len(refl) >= 2
    assert listed(model) == margin_list(model) == []
    assert model.phase_line_counts().tolist() == [0]
    assert not np.any(model.phase_component(0, v))


def test_the_topas_export_generates_as_far_as_the_list():
    from rietx.io.projects.topas_tof import _extra_x

    broad = cubic(lor_strain=0.5)
    inst = bank(dict(alpha1=0.3, beta0=0.03, beta1=0.02, sig1=4.0, gam1=1.0))
    data = pattern(1.5 * DIFC, T100 / 1.06)
    model, v = compiled(broad, inst, data)
    assert (1, 0, 0) in listed(model)
    x = (model.tof_min, model.tof_max)
    pos = np.asarray(model.reflection_positions(0, v)[0])
    left, right = _extra_x(inst.source, x, broad)
    assert pos.min() >= x[0] - left and pos.max() <= x[1] + right
    # a phase with no line of its own in range asks for nothing
    gap = (T110 + 300.0, T100 - 300.0)
    assert _extra_x(bank(WIDE).source, gap, cubic()) == _extra_x(bank(WIDE).source, gap)
    # and an export nothing lies outside of keeps the range it had
    sharp, ends = bank(NARROW).source, (3000.0, 24000.0)
    assert _extra_x(sharp, ends, cubic()) == _extra_x(sharp, ends)


def test_an_export_range_no_bank_could_fit_keeps_the_plain_extra():
    """Listing for ``extra_X`` refused a range the writer used to write: one
    whose list is past the grid, and two the calibration gives no d for."""
    from rietx.io.projects.topas_tof import _extra_x

    for source, x in ((bank(WIDE).source, (20.0, 20000.0)),
                      (bank(WIDE, tzero=50.0).source, (0.0, 20000.0)),
                      # a calibration that can be inverted to the end and not past it
                      (bank(WIDE, difa=-300.0).source, (6000.0, 18800.0))):
        assert _extra_x(source, x, cubic()) == _extra_x(source, x)


@pytest.mark.parametrize("moved", [1.0, 1.0 + 1e-6, 1.0005, 0.997])
def test_a_list_the_grid_limit_stops_still_reaches_the_answer(monkeypatch, moved):
    """A decay slow enough to list down to the enumerator's limit.  The compile
    at the answer asked for the slack below its last line again, crossed an
    index step and raised, after the solve."""
    from rietx.crystallography import symmetry

    for module in (ftof, symmetry):
        monkeypatch.setattr(module, "MAX_HKL_GRID_POINTS", 400_000)
    inst = bank(dict(alpha1=0.08866, beta0=0.0008, sig1=4.0))
    data = pattern(3000.0, 9000.0, step=4e-3)
    model, _ = compiled(cubic(), inst, data)
    d_min = float(model.phases[0].reflections.d.min())
    assert (2 * int(A0 / (0.98 * d_min)) + 3) ** 3 > 400_000    # it stopped there
    answer = cubic(1.0, A0 * moved)
    lines = ftof.solved_lines_of(model, answer, inst)
    again = compile_tof_model(answer, inst, data, solved_lines=lines)
    assert listed(again) == listed(model)


# ------------------------------------------------------------------- the fit

def cropped_truth(hi: float, peak: float = 3e4, lo: float = 6000.0):
    """``(pattern, scale)``: the wide bank's pattern computed with every line
    listed, cut at ``hi``, with no counting noise."""
    wide = pattern(3000.0, 1.3 * T100)
    model, v = compiled(cubic(), bank(WIDE), wide)
    x, y1, bkg = model.tof, np.asarray(model.evaluate(v)), np.asarray(model.background(v))
    cut = (x >= lo) & (x <= hi)
    scale = peak / (y1 - bkg)[cut].max()
    y = (bkg + scale * (y1 - bkg))[cut]
    return PatternData(intensity_basis="counts", tof=x[cut].tolist(),
                       intensity=y.tolist(),
                       sigma=np.sqrt(np.maximum(y, 1.0)).tolist()), scale


def chi_squared(data, result) -> float:
    r = np.asarray(data.intensity) - np.asarray(result.y_calc)
    return float(np.sum((r / np.asarray(data.sigma)) ** 2))


PLAN = rx.RefinementPlan(stages=[rx.Stage("all", [
    "phases.0.scale", "phases.0.cell.a", "phases.0.atoms.*.biso",
    "instrument.background.c*"])])


def test_a_line_past_the_end_no_longer_moves_the_answer():
    """#2531's worst cell, noise-free: χ² was 2.3e4 and scale and Biso came
    back about 6 esd (0.1 % and 0.03 Å²) off.  The truth is exact, so all three
    go to zero, bar what the windows drop."""
    data, scale = cropped_truth(T100 / 1.0089)
    result = _png(rx.Refinement(cubic(1.05 * scale, A0 * 1.0003, 0.7), bank(WIDE)).fit(
        data, plan=PLAN))
    assert chi_squared(data, result) < 1.0
    assert result.parameter("phases.0.scale").value == pytest.approx(scale, rel=2e-4)
    assert result.parameter("phases.0.atoms.Fe.biso").value == pytest.approx(0.5, abs=5e-3)


def test_a_width_that_grows_brings_its_line_in_at_the_next_compile():
    """The list is frozen with the windows, at the widths a stage starts from.
    Started too narrow, a stage solves without (1 0 0), and its result is of
    that list.  A second stage lists the line and fits with it."""
    data, scale = cropped_truth(T100 / 1.03)
    widths = ["instrument.source.profile_tof.sig1",
              "instrument.source.profile_tof.gam1", "phases.0.scale"]
    every = [*widths, "phases.0.cell.a", "phases.0.atoms.*.biso",
             "instrument.background.c*"]
    start = dict(WIDE, sig1=1.0, gam1=0.0)
    narrow, _ = compiled(cubic(scale), bank(start), data)
    assert (1, 0, 0) not in listed(narrow)

    chi2 = {}
    for stages in ([every], [widths, every]):
        ref = rx.Refinement(cubic(scale), bank(start))
        result = _png(ref.fit(data, plan=rx.RefinementPlan(stages=[
            rx.Stage(f"s{k}", on) for k, on in enumerate(stages)])))
        assert ((1, 0, 0) in listed(ref._model)) is (len(stages) == 2)
        chi2[len(stages)] = chi_squared(data, result)
    assert chi2[2] < 1.0 < 100.0 < chi2[1]


@pytest.mark.parametrize("joint", [False, True])
def test_a_result_is_measured_on_the_lines_its_solve_had(joint):
    """The bank ends where (1 0 0) is just short of its reach at the true
    widths, and the fit starts 10 % above them, so the stage solves with the
    line and refines its widths back across that edge.  Listed again at the
    answer, the line left the result: Rwp 9e-5 solved, 0.012 reported."""
    data, scale = cropped_truth(T100 / 1.0912)
    every = ["*phases.0.scale", "phases.0.cell.a", "phases.0.atoms.*.biso",
             "*instrument.background.c*", "*profile_tof.sig1", "*profile_tof.gam1"]
    start = bank(dict(WIDE, sig1=1.1 * WIDE["sig1"], gam1=1.1 * WIDE["gam1"]))
    plan = rx.RefinementPlan(stages=[rx.Stage("all", every)])
    model = cubic(1.03 * scale, A0 * 1.0001, 0.6)
    if joint:
        ref = rx.JointRefinement(model, [start, start.model_copy(deep=True)])
        result = _png(ref.fit([data, data], plan=plan))
        lists = [listed(m) for m in ref._models]
    else:
        ref = rx.Refinement(model, start)
        result = _png(ref.fit(data, plan=plan))
        lists = [listed(ref._model)]
    assert all((1, 0, 0) in rows for rows in lists)
    assert result.statistics.rwp == pytest.approx(result.stages[-1].rwp, abs=1e-4)


# ------------------------------------------ the solved list after the solve

#: where (1 0 0) stops reaching the data: 1.0902 at the true widths, 1.0973 at
#: widths 10 % above them and 1.0762 at 20 % below (:func:`ftof._line_reach`).
#: A bank ending at ``EDGE`` lists it from the wide start and not at the truth;
#: one ending at ``NARROW_EDGE`` not from the narrow start, and at the truth
EDGE = T100 / 1.0912
NARROW_EDGE = T100 / 1.0785
#: a curve on the other list is 2.75 σ (wide start) or 3.14 σ (narrow start)
#: from the fit's: what shows that a test here can fail
OFF_LIST = 2.0
EVERY = ["phases.0.scale", "phases.0.cell.a", "phases.0.atoms.*.biso",
         "instrument.background.c*", "instrument.source.profile_tof.sig1",
         "instrument.source.profile_tof.gam1"]


def solved_past_its_reach(history=None, *, width: float = 1.1, hi: float = EDGE):
    """``(ref, result, data)``: a fit that solved with (1 0 0) and refined its
    widths to where a fresh list drops it (``width`` below 1: the reverse)."""
    truth, scale = cropped_truth(hi)
    y = np.random.default_rng(1).poisson(truth.intensity).astype(float)
    data = truth.model_copy(update={
        "intensity": y.tolist(), "sigma": np.sqrt(np.maximum(y, 1.0)).tolist()})
    start = bank(dict(WIDE, sig1=width * WIDE["sig1"], gam1=width * WIDE["gam1"]))
    ref = rx.Refinement(cubic(1.03 * scale, A0 * 1.0001, 0.6), start,
                        **({} if history is None else {"history": history}))
    result = _png(ref.fit(data, plan=rx.RefinementPlan(stages=[rx.Stage("all", EVERY)])))
    return ref, result, data


def off(result, y) -> float:
    """The largest distance from the reported curve, in σ."""
    return float(np.max(np.abs(np.asarray(y) - np.asarray(result.y_calc))
                        / np.asarray(result.sigma)))


def own_list(ref, data) -> list[tuple[int, int, int]]:
    return listed(compile_tof_model(ref.structure, ref.instrument, data))


@pytest.mark.parametrize(("width", "history"), [(1.1, None), (1.1, False), (0.8, None)])
def test_predict_on_the_fitted_data_draws_the_fit(width, history):
    """And ``replay`` of the fit's own step does.  Both used to list the bank's
    lines again at the answer: 2.75 σ from ``y_calc``.  Started 20 % narrow the
    solve has no (1 0 0) and the answer's widths list it, the same fault the
    other way round."""
    ref, result, data = solved_past_its_reach(
        history, width=width, hi=EDGE if width > 1.0 else NARROW_EDGE)
    solve_had_it = (1, 0, 0) in listed(ref._model)
    assert solve_had_it is (width > 1.0)
    assert ((1, 0, 0) in own_list(ref, data)) is not solve_had_it
    assert off(result, ref.predict(data)) == 0.0
    assert off(result, ref.predict(data.x())) == 0.0
    if history is None:         # the step the GUI draws
        tree = ref.history
        assert off(result, rx.replay(tree, tree.head, data).y_calc) == 0.0

    # no width moved: freeing, holding, or writing another kind of value
    ref.set_vary("phases.0.atoms.Fe.biso", False)
    assert off(result, ref.predict(data)) == 0.0
    scale = ref.structure.phases[0].scale.value
    ref.set_values({"phases.0.scale": scale * (1.0 + 1e-9)})
    assert off(result, ref.predict(data)) < 1e-3
    # a width did, so the list is made from the widths, as before any fit
    gam1 = ref.instrument.source.profile_tof.gam1.value
    ref.set_values({"instrument.source.profile_tof.gam1": gam1 * (1.0 + 1e-9)})
    assert off(result, ref.predict(data)) > OFF_LIST


def test_a_grid_of_another_range_lists_its_own_lines():
    """The solve's list is of the flight times it covered.  A finer grid
    between the same ends takes it; one that ends elsewhere does not."""
    ref, _, data = solved_past_its_reach()
    x = np.asarray(data.x())

    def drawn(grid, lines):
        pat = PatternData(intensity_basis="counts", tof=grid.tolist(),
                          intensity=[0.0] * len(grid))
        model = compile_tof_model(ref.structure, ref.instrument, pat, solved_lines=lines)
        table = ParameterTable(ref.structure, ref.instrument)
        return np.array_equal(ref.predict(pat), model.evaluate(table.decode(table.x0())))

    kept = ftof.solved_lines_of(ref._model, ref.structure, ref.instrument)
    fine = np.linspace(x[0], x[-1], 2 * len(x))
    assert drawn(fine, kept) and not drawn(fine, None)
    for other in (x[:-5], x[5:]):
        assert drawn(other, None)


def test_a_reopened_history_keeps_the_solved_list(tmp_path):
    """``replay`` and a checkout in a new process draw the fit's own curve.  A
    log written before the field loads, and lists its lines afresh."""
    path = tmp_path / "history.jsonl"
    ref, result, data = solved_past_its_reach(path)
    tree = rx.RefinementTree.load(path)
    assert off(result, rx.replay(tree, tree.head, data).y_calc) == 0.0
    again = rx.Refinement(cubic(), bank(WIDE), history=tree).checkout(tree.head)
    assert off(result, again.predict(data)) == 0.0

    old = tmp_path / "old.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    states = [r["node"]["state"] for r in rows if r.get("node")]
    assert [1, 0, 0] in states[-1].pop("solved_lines")["hkl"][0]
    for state in states[:-1]:
        assert state.pop("solved_lines") is None    # before any fit
    old.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    tree = rx.RefinementTree.load(old)
    assert tree[tree.head].state.solved_lines is None
    assert off(result, rx.replay(tree, tree.head, data).y_calc) > OFF_LIST


def test_what_reads_a_fit_reads_it_on_its_own_lines():
    """A profile interval's refits and ``suggest``'s probe are measured against
    the fit, so they keep its far lines.  Each refit used to drop (1 0 0) and
    land about 60 above the fit's χ², so the interval had no ends."""
    ref, result, data = solved_past_its_reach()
    table = ref._probe_table("rietveld")
    _, resid, n_data, _, _ = ref._probe_state(table, data, "rietveld", None)
    assert float(resid[:n_data] @ resid[:n_data]) == pytest.approx(
        chi_squared(data, result), rel=1e-9)

    interval = ref.profile_interval(data, "phases.0.scale")
    row = result.parameter("phases.0.scale")
    half = 1.96 * row.stderr
    assert row.value - interval.lower == pytest.approx(half, rel=0.1)
    assert interval.upper - row.value == pytest.approx(half, rel=0.1)


def test_an_edit_that_moves_no_width_keeps_the_solved_list():
    ref, result, data = solved_past_its_reach()
    named = ref.structure.model_copy(deep=True)
    named.phases[0].atoms[0].label = "Fe1"
    ref.edit(structure=named)
    assert off(result, ref.predict(data)) == 0.0
    # another group reflects at other lines, whatever its cell
    ref.structure.phases[0].space_group = "P 4/m m m"
    assert ref._lines_now() is None


def test_a_value_that_moves_no_line_keeps_the_solved_list():
    """A width tied to a variable at its own value comes back a rounding away,
    and the incident spectrum lists nothing.  Each used to drop (1 0 0)."""
    ref, result, data = solved_past_its_reach()
    path = "instrument.source.profile_tof.gam1"
    fitted = ref.instrument.source.profile_tof.gam1.value
    # a scale that rounds is not the same one on every platform: find one
    scale = next(k / 7.0 for k in range(3, 400) if k / 7.0 * (fitted / (k / 7.0)) != fitted)
    ref.add_variable("w", fitted / scale, vary=False)
    ref.tie(path, "vars.w", scale=scale)
    assert ref.instrument.source.profile_tof.gam1.value != fitted
    assert off(result, ref.predict(data)) < 1e-6

    values = _list_values(ref.structure, ref.instrument)
    assert not any("incident" in name for name in values)
    assert not _lists_lines("instrument.source.incident_spectrum.p1")
    assert _lists_lines(path)


def three_banks():
    """``(ref, data)``: three banks of one specimen that differ only in noise,
    each solved with (1 0 0) and refined to where a fresh list drops it."""
    truth, scale = cropped_truth(EDGE)
    data = []
    for seed in (1, 2, 3):
        y = np.random.default_rng(seed).poisson(truth.intensity).astype(float)
        data.append(truth.model_copy(update={
            "intensity": y.tolist(), "sigma": np.sqrt(np.maximum(y, 1.0)).tolist()}))
    start = bank(dict(WIDE, sig1=1.1 * WIDE["sig1"], gam1=1.1 * WIDE["gam1"]))

    def fresh():
        return rx.JointRefinement(cubic(1.03 * scale, A0 * 1.0001, 0.6),
                                  [start.model_copy(deep=True) for _ in data])
    return fresh, data


JOINT = rx.RefinementPlan(stages=[rx.Stage("all", [
    "*phases.0.scale", "phases.0.cell.a", "phases.0.atoms.*.biso",
    "*instrument.background.c*", "*profile_tof.sig1", "*profile_tof.gam1"])])


def test_a_joint_restart_and_leave_one_out_keep_the_answers_lines():
    """``refit`` promises to move a converged answer by no more than 0.01 esd.
    It dropped (1 0 0) and took the reduced χ² from 1.03 to 1.08.  Leave-one-out
    dropped it too, and its shifts were 1.4 to 2.0 esds in place of 0.2 to 0.4."""
    fresh, data = three_banks()
    ref = fresh()
    first = _png(ref.fit(data, plan=JOINT, leave_one_out=True))
    pulls = [d.value for d in first.diagnostics if d.code == "BANK_LEAVE_ONE_OUT"]
    assert len(pulls) == 3 and max(pulls) < 1.0

    def moved(result):
        return max(abs(result.parameter(p.path).value - p.value) / p.stderr
                   for p in first.parameters if p.vary)

    saved = rx.RefinementResult.model_validate_json(first.model_dump_json())
    assert moved(_png(ref.refit(data))) < 0.01
    assert moved(_png(fresh().refit(data, result=saved))) < 0.01
    assert ref._refit_lines is None     # the next fit lists its own



@pytest.mark.parametrize(("before", "after"), [
    ("T U", "T U"), ("T U", "V W"), ("T T", "T T"), ("T T", "T U"),
    ("T", "T X"), ("T", "V X"), ("T U", "T")])
@pytest.mark.parametrize("width", [1.1, 0.8])
def test_a_saved_restart_keeps_each_phases_lines(before, after, width):
    """Read off the ticks, which are keyed by name, a phase renamed, added,
    removed or named like another lost or gained lines.  They
    are kept by phase number, as the refined rows are."""
    data, scale = cropped_truth(EDGE if width > 1.0 else NARROW_EDGE)
    start = bank(dict(WIDE, sig1=width * WIDE["sig1"], gam1=width * WIDE["gam1"]))

    def fresh(names, instrument):
        phases = [cubic(scale if i == 0 else 1e-9 * scale).phases[0].model_copy(
            update={"name": n}) for i, n in enumerate(names.split())]
        return rx.JointRefinement(Structure(phases=phases),
                                  [instrument, instrument.model_copy(deep=True)])

    first = _png(fresh(before, start).fit([data, data], plan=rx.RefinementPlan(stages=[
        rx.Stage("s", ["*instrument.background.c*"])])))
    saved = rx.RefinementResult.model_validate_json(first.model_dump_json())
    # restarted at widths that would list the opposite
    ref = fresh(after, bank(WIDE))
    _png(ref.refit([data, data], result=saved))
    for model in ref._models:
        assert ((1, 0, 0) in listed(model)) is (width > 1.0)

    for p in saved.patterns:    # written before the field: lists its own
        p.solved_lines = None
    _png(ref.refit([data, data], result=saved))
    for model in ref._models:
        assert ((1, 0, 0) in listed(model)) is (width < 1.0)


@pytest.mark.parametrize("path", ["phases.0.cell.a",
                                  "pattern.0.instrument.source.profile_tof.gam1"])
@pytest.mark.parametrize("saved", [False, True])
def test_a_joint_scan_of_what_lists_the_lines_is_one_curve(path, saved):
    """The guide's scan: hold a row, move it, ``refit``.  Each point keeps the
    answer's lines, so χ² rises by about the square of the shift in esds (1.2
    more at two esds: the curve is not quite a parabola).  The bar is ten times
    that; without the lines each point stood 130 to 190 too high."""
    fresh, data = three_banks()
    ref = fresh()
    best = _png(ref.fit(data, plan=JOINT))
    ref.set_vary(path, False)
    row, start = best.parameter(path), {"result": best} if saved else {}

    def chi2(result):
        return sum(np.sum(((np.asarray(p.y_obs) - np.asarray(p.y_calc))
                           / np.asarray(p.sigma)) ** 2) for p in result.patterns)

    for shift in (-2.0, 0.0, 2.0):
        ref.set_values({path: row.value + shift * row.stderr})
        at = _png(ref.refit(data, **start))
        assert all((1, 0, 0) in listed(m) for m in ref._models)
        assert chi2(at) - chi2(best) == pytest.approx(shift ** 2, abs=15.0)


@pytest.mark.parametrize("saved", [False, True])
def test_a_joint_restart_on_wider_peaks_lets_a_line_join(saved):
    """The restart keeps the answer's lines and adds the ones that now reach,
    here through a variable the widths of bank 0 follow.  A saved result never
    refined the variable and does not hold it, so there it counts as the fit's."""
    data, scale = cropped_truth(EDGE)
    path = "pattern.0.instrument.source.profile_tof."

    def fresh():
        ref = rx.JointRefinement(cubic(scale), [bank(WIDE), bank(NARROW)])
        ref.add_variable("w", 0.2, vary=False)
        for k in ("sig1", "gam1"):
            ref.tie(path + k, "vars.w", scale=WIDE[k])
        return ref

    ref = fresh()
    first = _png(ref.fit([data, data], plan=rx.RefinementPlan(stages=[
        rx.Stage("s", ["*instrument.background.c*"])])))
    assert not any((1, 0, 0) in listed(m) for m in ref._models)
    ref = fresh() if saved else ref
    ref.set_values({"vars.w": 1.5})
    _png(ref.refit([data, data], **({"result": first} if saved else {})))
    assert [(1, 0, 0) in listed(m) for m in ref._models] == [not saved, False]


@pytest.mark.parametrize("path", ["pattern.0.instrument.source.tzero",
                                  "phases.0.lor_strain"])
def test_a_saved_restart_with_a_value_set_and_held_moves_nothing(path):
    """The fit solved without (1 0 0) and its answer would list it.  Setting the
    same held value on the new object read as a change, and the answer moved."""
    truth, scale = cropped_truth(NARROW_EDGE)
    data = []
    for seed in (1, 2):
        y = np.random.default_rng(seed).poisson(truth.intensity).astype(float)
        data.append(truth.model_copy(update={
            "intensity": y.tolist(), "sigma": np.sqrt(np.maximum(y, 1.0)).tolist()}))
    start = bank(dict(WIDE, sig1=0.8 * WIDE["sig1"], gam1=0.8 * WIDE["gam1"]))

    def fresh():
        ref = rx.JointRefinement(cubic(1.03 * scale, A0 * 1.0001, 0.6),
                                 [start.model_copy(deep=True) for _ in data])
        ref.set_values({path: 0.0})
        ref.set_vary(path, False)
        return ref

    ref = fresh()
    first = _png(ref.fit(data, plan=JOINT))
    assert not any((1, 0, 0) in listed(m) for m in ref._models)
    assert any((1, 0, 0) in listed(compile_tof_model(s, i, d)) for s, i, d in zip(
        ref.mtable.structures, ref.mtable.instruments, data, strict=True))
    again = _png(fresh().refit(data, result=first))
    for p in first.parameters:
        if p.vary:
            assert abs(again.parameter(p.path).value - p.value) < 0.01 * p.stderr


def test_a_saved_restart_sees_a_width_a_new_tie_moved():
    """The tie writes no value of its own, so it was not seen as a change and
    the wider bank kept the narrow one's lines."""
    data, scale = cropped_truth(EDGE)
    path = "pattern.0.instrument.source.profile_tof."

    def fresh():
        return rx.JointRefinement(cubic(scale), [bank(WIDE), bank(WIDE)])

    saved = _png(fresh().fit([data, data], plan=rx.RefinementPlan(stages=[
        rx.Stage("s", ["*instrument.background.c*", "*profile_tof.gam1", "*profile_tof.sig1"])])))
    ref = fresh()
    ref.tie(path + "gam1", path + "sig1", scale=2.0 * WIDE["gam1"] / WIDE["sig1"])
    _png(ref.refit([data, data], result=saved))
    assert [(1, 0, 0) in listed(m) for m in ref._models] == [True, False]


def test_a_formula_past_a_cell_limit_still_ends_a_joint_bank_fit():
    """A formula takes b and c past the limit that holds the stored a, and a
    table refuses such a cell: what lists the lines is read without one.  The
    root keeps the formula from being linear in ``a_0``, which would be held
    at the limit instead (WP-2156)."""
    truth, scale = cropped_truth(EDGE)
    structure = cubic(1.03 * scale, A0 * 0.9995)
    structure.phases[0].cell.a.max = A0 * 0.9998
    ref = rx.JointRefinement(
        structure, [bank(WIDE), bank(WIDE)],
        coordinates=rx.CoordinateTable(columns={"T": [300.0, 400.0]}, units={"T": "K"}),
        variables={"a_0": P(value=A0 * 0.9995, vary=True, unit="Å")},
        declare=rx.Declaration(parametric=[rx.ParametricEquation(
            name="a", target="phases.0.cell.a", basis="expression",
            expression="sqrt(a_0*a_0) + 0*T")]))
    plan = rx.RefinementPlan(stages=[
        rx.Stage("all", [*JOINT.stages[0].turn_on[:4], "vars.a_0"])])
    first = _png(ref.fit([truth, truth], plan=plan))
    assert first.parameter("pattern.0.phases.0.cell.a").value == pytest.approx(A0, rel=1e-5)
    edge = first.parameter("vars.a_0")
    again = _png(ref.refit([truth, truth])).parameter("vars.a_0")
    assert abs(again.value - edge.value) < 0.01 * edge.stderr


def test_a_far_tail_does_not_free_a_scale_and_a_b_one_line_cannot_separate():
    """One line of the phase in range: its scale and B are one direction, held
    as they were.  Read with the far (1 0 0)'s tail the pair looked separable,
    and the freed scale came back 14 % off."""
    g = pattern(0.9 * DIFC, 4.6 * DIFC)
    wide, v = compiled(cubic(), bank(WIDE), g)
    x, y1, bkg = wide.tof, np.asarray(wide.evaluate(v)), np.asarray(wide.background(v))
    cut = (x > 1.95 * DIFC) & (x < 2.12 * DIFC)
    scale = 3e4 / (y1 - bkg)[cut].max()
    y = np.random.default_rng(0).poisson((bkg + scale * (y1 - bkg))[cut]).astype(float)
    data = PatternData(intensity_basis="counts", tof=x[cut].tolist(), intensity=y.tolist(),
                       sigma=np.sqrt(np.maximum(y, 1.0)).tolist())
    big = ["phases.*.scale", "instrument.background.c*"]
    ref = rx.Refinement(cubic(1.05 * scale), bank(WIDE))
    result = _png(ref.fit(data, plan=rx.RefinementPlan(stages=[
        rx.Stage("s", big), rx.Stage("b", [*big, "phases.*.atoms.*.biso"])])))
    assert ref._model.past_margin[0].any()
    assert "SCALE_B_INSEPARABLE" in {d.code for d in result.diagnostics}
    assert result.parameter("phases.0.scale").value == pytest.approx(scale, rel=0.02)
