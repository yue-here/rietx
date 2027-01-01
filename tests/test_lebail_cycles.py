"""WP-1542 task 7: a Le Bail partition repeats until the intensities stop moving.

The ruling is B11 of WP-2002 (``docs/wp/2002-batch/rulings.md``, 2026-10-19).
The fixture is issue #740's pattern as filed: synthetic Pnma LaMnO₃, CW neutron
2.4 Å, FWHM 0.5°, so its reflections overlap densely above 90° and its true cell
and true structure are known.  The ruling's yardstick is the true structure's
Rwp on the pattern, never a run of many cycles.

The domain test over real families is ``test_the_tolerance_meets_its_bar``.
"""

from __future__ import annotations

import dataclasses
import sys
import tracemalloc
from pathlib import Path

import numpy as np
import pytest
import scipy.sparse as sp

import rietx as rx
from rietx.help import STAGE_FIELD_HELP
from rietx.model.forward import (
    LEBAIL_INTENSITY_FLOOR,
    LEBAIL_NEWTON_START_SHARE,
    CompiledModel,
    _newton_partition,
    compile_model,
)
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.optimize.least_squares import _cancel_check
from rietx.params.vector import ParameterTable
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.plan import CLOSING_WINDOW_TOL, StageSpec
from rietx.schemas.structure import lebail_scaffold
from rietx.sequential import _collapse
from rietx.strategy.staged import Stage, resolve_plan
from tests.test_auto_background_seed import _neutron, _phase

GRID = np.arange(10.0, 150.0, 0.1)
LIMITS = (10.0, 150.0)
TRUE_CELL = {"a": 5.74, "b": 7.69, "c": 5.54}
CODE = "LEBAIL_CYCLES_AT_CAP"
TOL, CAP = Stage("x", []).lebail_tol, Stage("x", []).lebail_cycles
REFERENCE_CAP = 100_000
#: a share no Newton step meets, so the reference stops on rounding
REFERENCE_TOL = 1e-30

pytestmark = pytest.mark.xdist_group("lebail-cycles")


@pytest.fixture(scope="module")
def pattern() -> rx.PatternData:
    truth = rx.Refinement(rx.Structure(phases=[_phase(1.0)]), _neutron())
    y = np.asarray(truth.predict(GRID)) + 300.0 + 2.0 * GRID
    y = np.maximum(y + np.random.default_rng(1).normal(
        scale=np.sqrt(np.maximum(y, 1.0))), 0)
    return rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())


def _refinement(data: rx.PatternData) -> rx.Refinement:
    ins = _neutron()
    ins.background = rx.auto_background(data, two_theta_limits=LIMITS, seed=True).background
    return rx.Refinement(rx.Structure(phases=[_phase(1.0)]), ins)


def _plan(**fields):
    plan = resolve_plan("profile_only", "lebail")
    return dataclasses.replace(plan, stages=[dataclasses.replace(s, **fields)
                                             for s in plan.stages])


def _fit(data, **fields):
    ref = _refinement(data)
    return ref, ref.fit(data, mode="lebail", plan=_plan(**fields), telemetry=False)


def _cell_ppm(result) -> dict[str, float]:
    values = {p.path: p.value for p in result.parameters}
    return {axis: (values[f"phases.0.cell.{axis}"] - true) / true * 1e6
            for axis, true in TRUE_CELL.items()}


def _model(data, *, mode="lebail"):
    ref = _refinement(data)
    table = ParameterTable(ref.structure, ref.instrument)
    model = compile_model(ref.structure, ref.instrument, data, mode=mode,
                          moving_paths=set(table.moving_paths))
    return model, table.decode(table.x0())


def _plot(result, name):
    from rietx.viz.plots import plot_result
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(result, path=str(out / name))


@pytest.fixture(scope="module")
def fixed_three(pattern):
    return _fit(pattern, lebail_cycles=3, lebail_tol=0.0)


@pytest.fixture(scope="module")
def settled(pattern):
    return _fit(pattern)


def test_the_cell_of_a_settled_fit_is_the_true_one_and_three_cycles_miss_it(
        fixed_three, settled):
    """The evidence the ruling asked for is a known answer, never more cycles."""
    three, now = _cell_ppm(fixed_three[1]), _cell_ppm(settled[1])
    assert max(abs(v) for v in three.values()) > 30.0
    assert max(abs(v) for v in now.values()) < 8.0
    _plot(fixed_three[1], "lebail_cycles_three.png")
    _plot(settled[1], "lebail_cycles_settled.png")


def test_a_settled_fit_reaches_the_true_structure_and_three_cycles_do_not(
        pattern, fixed_three, settled):
    true = _refinement(pattern).fit(
        pattern, plan=rx.RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"])]),
        telemetry=False)
    assert fixed_three[1].statistics.rwp > 1.3 * true.statistics.rwp
    assert settled[1].statistics.rwp < 1.01 * true.statistics.rwp


def test_the_loop_stops_once_a_plain_cycle_moves_no_more_than_the_tolerance(pattern):
    """The share is rebuilt here from the intensities, on one more plain cycle."""
    tol = 1e-3
    model, values = _model(pattern)
    run, _ = model.lebail_update(values, n_cycles=10_000, tol=tol)
    area = sum(np.bincount(line.first, weights=line.w_line * line.mass,
                           minlength=model.phases[0].hkl_intensity.size)
               for line in model._partition_terms(values)[0])
    before = model.phases[0].hkl_intensity.copy()
    after = _plain_cycle(model, values)
    assert 1 < run < 10_000
    assert (area * np.abs(after - before)).sum() <= tol * (area * after).sum()


def _richardson_lucy(n=30, spacing=1.2):
    """Gaussians closer than their width, so plain repetition slows to a crawl.
    Returns the cycle, a flat start, the counts per unit intensity, A and the data."""
    grid = np.linspace(-3.0, n * spacing + 3.0, 400)
    shape = np.exp(-0.5 * (grid[:, None] - spacing * np.arange(n)) ** 2)
    data = shape @ (1.0 + 50.0 * np.random.default_rng(3).random(n))
    mass = shape.sum(axis=0)

    def cycle(x):
        curve = shape @ x
        new = np.maximum(x * (shape.T @ (data / curve)) / mass, LEBAIL_INTENSITY_FLOOR)
        share = float((mass * np.abs(new - x)).sum() / (mass * new).sum())
        return new, share

    return cycle, np.full(n, float(data.mean())), mass, sp.csr_matrix(shape), data


def _solve(cap, tol, *, check=None, groups=()):
    cycle, start, mass, a, data = _richardson_lucy()
    return _newton_partition(cycle, start, cap, tol, mass, a, data, list(groups), check)


def _objective(x):
    _, _, mass, a, data = _richardson_lucy()
    return float(mass @ x - data @ np.log(a @ x))


def test_newton_reaches_the_cycles_fixed_point_in_far_fewer_passes():
    """The fixed point is the problem's, so a Newton answer is the plain cycles'
    answer at a likelihood no lower, and the curves agree."""
    cycle, start, mass, a, _ = _richardson_lucy()
    plain, moved, n_plain = start, 1.0, 0
    while moved > 1e-10:
        plain, moved = cycle(plain)
        n_plain += 1
    fast, n_fast, met = _solve(100_000, 1e-7)
    assert met
    assert n_fast * 20 < n_plain
    assert _objective(fast) <= _objective(plain) + 1e-14 * abs(_objective(plain))
    assert np.abs(a @ (fast - plain)).max() <= 1e-6 * (a @ plain).max()


@pytest.mark.parametrize("cap", [1, 2, 3, 4, 5, 6, 7])
def test_the_loop_never_runs_past_its_cap(cap):
    """A pass is one cycle or one Newton iteration, and the cancel is read before
    each.  A tolerance no step can meet runs to the cap."""
    cycle, start, mass, a, data = _richardson_lucy()
    calls, reads = [], []

    def counted(x):
        calls.append(1)
        return cycle(x)

    _, run, met = _newton_partition(counted, start, cap, 1e-30, mass, a, data, [],
                                    lambda: reads.append(1))
    assert run == cap
    assert len(calls) + len(reads) == cap
    assert not met


def test_a_settled_misfit_stops_the_partition_after_a_streak(pattern, monkeypatch):
    """``misfit_tol`` is met on ``LEBAIL_MISFIT_STREAK`` Newton iterations
    running, never on one, whose prediction can dip.  At a tolerance every
    iteration meets, each one more asked for is one more run."""
    forward = sys.modules["rietx.model.forward"]
    runs = []
    for streak in (1, 2, 3):
        monkeypatch.setattr(forward, "LEBAIL_MISFIT_STREAK", streak)
        model, values = _model(pattern)
        run, settled = model.lebail_update(values, n_cycles=CAP, tol=TOL, misfit_tol=1e9)
        assert settled
        runs.append(run)
    assert runs == [runs[0], runs[0] + 1, runs[0] + 2]
    model, values = _model(pattern)
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[0] > runs[-1]


@pytest.mark.parametrize("cap", [1, 2])
def test_a_cycle_on_the_cap_that_meets_the_tolerance_is_settled(pattern, cap):
    """The count alone cannot say this: a run at the cap may have met the test."""
    model, values = _model(pattern)
    assert model.lebail_update(values, n_cycles=cap, tol=1e6) == (1, True)
    model, values = _model(pattern)
    assert model.lebail_update(values, n_cycles=cap, tol=1e-30) == (cap, False)
    _, start, mass, a, data = _richardson_lucy()
    shares = iter([1.0, 0.0])

    def last_meets(x):
        return x, next(shares)

    assert _newton_partition(last_meets, start, 2, 1e-3, mass, a, data, [], None)[1:] == (2, True)


def test_the_partitions_hessian_is_the_same_in_blocks(monkeypatch):
    """The block of points it is summed over regroups one sum (WP-2004)."""
    forward = sys.modules["rietx.model.forward"]
    whole, run, _ = _solve(100_000, 1e-7)
    for block in (7, 10**9):
        monkeypatch.setattr(forward, "_PARTITION_BLOCK", block)
        x, again, _ = _solve(100_000, 1e-7)
        assert again == run
        np.testing.assert_allclose(x, whole, rtol=1e-9)


@pytest.mark.parametrize("block", [7, 64, 100, 10**9])
def test_the_partitions_hessian_is_the_sum_it_states_to_rounding(monkeypatch, block):
    """Against the whole dense product, element by element, to its docstring's bound.
    The first phase's reflections reach a block as one run; a second phase's, a held
    reflection between free ones and a point no curve reaches break the run (WP-1335)."""
    forward = sys.modules["rietx.model.forward"]
    monkeypatch.setattr(forward, "_PARTITION_BLOCK", block)
    curves = _richardson_lucy()[3].toarray()
    curves[curves < 1e-3] = 0.0         # windows, so a block misses some columns
    b = np.hstack([curves, curves[:, ::3]])
    weight = np.random.default_rng(5).random(len(b))
    weight[40:60] = 0.0
    n = b.shape[1]
    some = np.arange(n) % 5 != 2
    for free in (np.ones(n, bool), np.arange(n) < 30, some, np.arange(n) == 4,
                 np.zeros(n, bool)):
        got = forward._partition_hessian(
            forward._partition_blocks(sp.csr_matrix(b)), weight, free)
        whole = (b[:, free].T * weight) @ b[:, free]
        assert got.shape == whole.shape
        assert np.all(np.abs(got - whole) <= (len(b) + 4) * np.finfo(float).eps * whole)


def _windowed(case):
    """60 peaks on 1 000 points, zero outside their windows as a compiled model's
    are, and data to partition: the arguments :func:`_newton_partition` takes."""
    grid = np.arange(1000.0)
    centres, half = np.linspace(20.0, 980.0, 60), np.full(60, 40.0)
    if case == "two phases":            # listed one after the other, each across the pattern
        centres = np.concatenate([centres[::2], centres[1::2]])
    if case == "a wide phase":          # its windows reach every sharp peak
        half[40:] = 1000.0
    shape = np.exp(-0.5 * ((grid[:, None] - centres) / (half / 4.0)) ** 2)
    if case == "a doublet":             # one curve in two pieces, a gap between them
        shape += 0.5 * np.exp(-0.5 * ((grid[:, None] - centres - 90.0) / 5.0) ** 2)
    shape[shape < 3e-4] = 0.0
    data = shape @ (1.0 + 50.0 * np.random.default_rng(3).random(60))
    mass = shape.sum(axis=0)

    def cycle(x):
        y = shape @ x
        r = np.divide(data, y, out=np.zeros_like(y), where=y > 1e-12)
        new = np.maximum(x * (shape.T @ r) / mass, LEBAIL_INTENSITY_FLOOR)
        return new, float((mass * np.abs(new - x)).sum() / (mass * new).sum())

    return cycle, np.full(60, 20.0), 1000, 1e-9, mass, sp.csc_matrix(shape), data, [], None


@pytest.mark.parametrize("case, banded", [
    ("one phase", True), ("two phases", True), ("a doublet", True), ("a wide phase", False)])
def test_a_banded_step_reaches_the_full_factors_answer(monkeypatch, case, banded):
    """The band is a matter of cost.  A pattern whose windows reach every peak has
    none, and takes the full factor (WP-1335)."""
    forward = sys.modules["rietx.model.forward"]
    solves, solve = [], forward.sla.solveh_banded
    monkeypatch.setattr(forward.sla, "solveh_banded",
                        lambda *a, **k: solves.append(1) or solve(*a, **k))
    x, run, met = _newton_partition(*_windowed(case))
    assert met
    assert bool(solves) == banded
    monkeypatch.setattr(forward, "_PARTITION_BAND", 0.0)
    solves.clear()
    full, again, _ = _newton_partition(*_windowed(case))
    assert not solves
    assert again == run
    np.testing.assert_allclose(x, full, rtol=1e-9)


def test_the_partitions_reach_is_never_short_of_its_hessian():
    """An entry past it would leave the step without a word.  Over curves of every
    width, some held.  In order of their centres it is exact."""
    forward = sys.modules["rietx.model.forward"]
    rng = np.random.default_rng(7)
    for ordered in (True, False):
        for _ in range(50):
            mid = rng.uniform(0.0, 200.0, 40)
            mid = np.sort(mid) if ordered else mid
            half = rng.choice([1.0, 5.0, 30.0], 40) * rng.random(40)
            first = np.clip(mid - half, 0, 199).astype(int)
            last = np.maximum(np.clip(mid + half, 0, 199).astype(int), first)
            points = np.arange(200)[:, None]
            curves = ((points >= first) & (points <= last)).astype(float)
            free = rng.random(40) < 0.8
            i, j = np.nonzero(curves[:, free].T @ curves[:, free])
            reach = forward._partition_reach(first[free], last[free])
            assert reach >= (i - j).max()
            assert reach == (i - j).max() or not ordered


def test_the_likelihood_never_falls_across_a_pass():
    """Each pass from one start is the previous answer and one more step."""
    seen = [_objective(_solve(cap, 1e-30)[0]) for cap in range(1, 40)]
    assert np.all(np.diff(seen) <= 1e-9 * abs(seen[0]))


def test_a_step_that_crosses_zero_stays_on_the_floor():
    assert min(_solve(cap, 1e-30)[0].min() for cap in range(1, 40)) >= LEBAIL_INTENSITY_FLOOR


def test_a_newton_decrement_at_rounding_is_the_fixed_point_whatever_the_tolerance():
    """The decrement is the distance left in units of the intensities' σ, since the
    Hessian is the Poisson Fisher information there."""
    x, run, met = _solve(100_000, 1e-30)
    assert met and run < 100
    assert np.array_equal(x, _solve(100_000, 1e-7)[0]) or (
        _objective(x) <= _objective(_solve(100_000, 1e-7)[0]))


@pytest.mark.parametrize("grouped", [True, False])
def test_equal_columns_keep_the_ratio_they_arrived_with(grouped):
    """Two equal columns: no data can split them, so the solve must not start to.
    A lattice coincidence is one variable; equal columns nothing groups (a
    phase declining the merge, two phases on one peak) keep it through the
    ridge, which is EM's own metric (WP-2316)."""
    cycle, start, mass, a, data = _richardson_lucy()
    shape = a.toarray()
    shape = np.column_stack([shape, shape[:, 4]])
    mass = shape.sum(axis=0)
    start = np.append(start, 3.7 * start[4])

    def twin(x):
        curve = shape @ x
        new = np.maximum(x * (shape.T @ (data / curve)) / mass, LEBAIL_INTENSITY_FLOOR)
        return new, float((mass * np.abs(new - x)).sum() / (mass * new).sum())

    last = shape.shape[1] - 1
    x, _, met = _newton_partition(twin, start, 1000, 1e-7, mass, sp.csr_matrix(shape), data,
                                  [[4, last]] if grouped else [], None)
    assert met
    assert x[last] / x[4] == pytest.approx(3.7, rel=1e-12 if grouped else 1e-6)


def test_an_exact_overlap_keeps_the_ratio_it_started_with():
    """In a cubic cell 333 and 511 sit at one 2θ, so no data can split them.
    Extrapolating must not start to."""
    phase = rx.Phase(name="c", space_group="P m -3 m", scale=rx.Parameter(value=1.0),
                     cell=rx.Cell(a=rx.Parameter(value=14.0), b=rx.Parameter(value=14.0),
                                  c=rx.Parameter(value=14.0), alpha=rx.Parameter(value=90.0),
                                  beta=rx.Parameter(value=90.0), gamma=rx.Parameter(value=90.0)),
                     atoms=[rx.Atom(label="Fe", species="Fe", x=rx.Parameter(value=0.0),
                                    y=rx.Parameter(value=0.0), z=rx.Parameter(value=0.0))])
    structure, ins = rx.Structure(phases=[phase]), _neutron()
    truth = rx.Refinement(structure, ins)
    grid = np.arange(10.0, 150.0, 0.1)
    data = rx.PatternData(two_theta=grid.tolist(),
                          intensity=(np.asarray(truth.predict(grid)) + 100.0).tolist())
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, data, mode="lebail",
                          moving_paths=set(table.moving_paths))
    cp = model.phases[0]
    hkl = [tuple(sorted(np.abs(row))) for row in cp.reflections.hkl.tolist()]
    i333, i511 = hkl.index((3, 3, 3)), hkl.index((1, 1, 5))
    cp.hkl_intensity = np.full(len(hkl), 10.0)
    cp.hkl_intensity[i511] = 37.0
    run, _ = model.lebail_update(table.decode(table.x0()), n_cycles=2000, tol=1e-9)
    assert run > 3
    assert cp.hkl_intensity[i511] / cp.hkl_intensity[i333] == pytest.approx(3.7, rel=1e-10)


def _poisson_objective(model, values):
    """The f the partition minimises, at the model's at-rest intensities:
    Σ_k A_k·I_k − Σ_i n_i·log(y_i/n_i), y the whole calculated pattern and n the
    whole observed one (``forward._newton_partition``)."""
    a, area = model._partition_system(values, list(range(len(model.phases))))
    counts = np.asarray(model.y_obs, dtype=np.float64)
    x = np.concatenate([cp.hkl_intensity for cp in model.phases])
    y = np.asarray(model.background(values)) + a @ x
    live = counts > 0.0
    return float(area @ x - counts[live] @ np.log(y[live] / counts[live]))


def _plain_cycle(model, values):
    """One cycle of the partition with a stop, and its intensities."""
    assert model.lebail_update(values, n_cycles=1, tol=1e-30) == (1, False)
    return np.concatenate([cp.hkl_intensity for cp in model.phases])


def _cycles_to(model, values, tol):
    """Plain cycles until one moves a share ``tol``: the stop as it was before
    WP-2316, without the acceleration, which changed the path and not the stop."""
    terms = model._partition_terms(values)[0]
    area = sum(np.bincount(line.first, weights=line.w_line * line.mass,
                           minlength=model.phases[0].hkl_intensity.size) for line in terms)
    for run in range(1, CAP + 1):
        before = model.phases[0].hkl_intensity.copy()
        after = _plain_cycle(model, values)
        if (area * np.abs(after - before)).sum() <= tol * (area * after).sum():
            return run
    return CAP


def test_the_solve_lands_no_lower_than_cycles_stopped_at_the_tolerance(pattern):
    """One problem, so the solve's answer is at least as likely as the cycles'.
    Where they differ the cycles stopped short of the fixed point."""
    model, values = _model(pattern)
    run_plain = _cycles_to(model, values, TOL)
    f_plain = _poisson_objective(model, values)
    y_plain = np.asarray(model.evaluate(values))
    model, values = _model(pattern)
    run, settled = model.lebail_update(values, n_cycles=CAP, tol=TOL)
    assert settled and run * 10 < run_plain
    assert _poisson_objective(model, values) <= f_plain + 1e-12 * abs(f_plain)
    assert (np.abs(np.asarray(model.evaluate(values)) - y_plain) / model.sigma).max() <= 0.1


def _family_model(family):
    data, structure, ins, limits = FAMILIES[family]()
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, data, mode="lebail", two_theta_limits=limits,
                          moving_paths=set(table.moving_paths))
    return model, table.decode(table.x0())


@pytest.mark.parametrize("family", [
    "issue-740", pytest.param("lamno3", marks=pytest.mark.slow)])
@pytest.mark.parametrize("start", [1e-2, 1e-4])
def test_the_hand_over_to_newton_decides_no_answer(monkeypatch, family, start):
    """The problem is convex, so where the plain cycles hand over sets the cost
    alone, as long as the stop is met under the cap.  LaMnO₃ holds 60-84
    reflections on the floor, so its active set is tested too."""
    model, values = _family_model(family)
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    shipped, f_shipped = np.asarray(model.evaluate(values)), _poisson_objective(model, values)
    monkeypatch.setattr(sys.modules["rietx.model.forward"], "LEBAIL_NEWTON_START_SHARE", start)
    model, values = _family_model(family)
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    assert _poisson_objective(model, values) == pytest.approx(f_shipped, rel=1e-13)
    assert (np.abs(np.asarray(model.evaluate(values)) - shipped) / model.sigma).max() <= 1e-3


def test_the_answer_does_not_read_the_datas_units():
    """A plain cycle is homogeneous in the data, and so is the share stop.  The
    decrement scales with them, so its stop reads the data's own variance:
    unscaled it left #740's pattern 0.023 σ short at 1e-9 (WP-2316)."""
    model, values = _family_model("issue-740")
    start = [cp.hkl_intensity.copy() for cp in model.phases]
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    shipped = np.asarray(model.evaluate(values))
    c = 1e-9
    model, values = _family_model("issue-740")
    model.y_obs, model.sigma = np.asarray(model.y_obs) * c, np.asarray(model.sigma) * c
    values = {k: v * c if k.startswith("instrument.background.") else v
              for k, v in values.items()}
    for cp, vec in zip(model.phases, start, strict=True):
        cp.hkl_intensity = vec * c
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    scaled = np.asarray(model.evaluate(values)) / c
    assert (np.abs(scaled - shipped) * c / model.sigma).max() <= 1e-6


def test_the_help_quotes_the_hand_over_share():
    """``help.py`` imports nothing from the package, so its copy is pinned."""
    text = STAGE_FIELD_HELP["lebail_tol"].description
    assert "until one moves 1e-3," in text and LEBAIL_NEWTON_START_SHARE == 1e-3


def test_a_plain_cycle_from_the_answer_moves_less_than_the_tolerance(pattern):
    """Each cycle the stop under plain cycles read moved a share ``tol``, and
    thousands more could follow.  From the solve's answer one moves less."""
    model, values = _model(pattern)
    run, settled = model.lebail_update(values, n_cycles=CAP, tol=TOL)
    assert settled and 3 < run < 100
    before = model.phases[0].hkl_intensity.copy()
    after = _plain_cycle(model, values)
    area = sum(np.bincount(line.first, weights=line.w_line * line.mass, minlength=after.size)
               for line in model._partition_terms(values)[0])
    assert (area * np.abs(after - before)).sum() <= TOL * (area * after).sum()


@pytest.mark.parametrize("compiled_on", [False, True])
@pytest.mark.parametrize("family", ["issue-740", "fap"])
def test_the_batched_profiles_are_the_per_reflection_loops(monkeypatch, family, compiled_on):
    """WP-2316: ``_partition_terms`` builds its profiles batched, a regrouping
    verified at fixed parameters against the loop it replaced.  ``issue-740``'s
    rows are all symmetric and ``fap``'s nearly all FCJ.  The indices agree
    exactly.  A profile and its sum agree to the compiled ``exp``'s 1e-13
    relative bound (``model/compiled.py`` rule 3), and bit for bit on a
    symmetric row with the kernels off.  On macOS arm64 the FCJ rows measured
    7e-17 of the row's sum for a profile point and 3e-16 for a sum, and the
    symmetric rows bit for bit with the kernels on as well."""
    from rietx.model import compiled

    monkeypatch.setattr(compiled, "_ENABLED", compiled_on)
    model, values = _family_model(family)
    batched = model._partition_terms(values)
    monkeypatch.setattr(model, "_partition_profiles", model._partition_profiles_scalar)
    looped = model._partition_terms(values)
    assert [len(lines) for lines in batched] == [len(lines) for lines in looped]
    for new, old in zip(sum(batched, []), sum(looped, []), strict=True):
        for field in ("weight", "channel", "owner", "start", "first"):
            assert np.array_equal(getattr(new, field), getattr(old, field)), field
        assert (new.spans, new.w_line) == (old.spans, old.w_line)
        assert (np.abs(new.mass - old.mass) <= 1e-13 * old.mass).all()
        row_mass = np.repeat(old.mass, [b - a for a, b in old.spans])
        assert (np.abs(new.omega - old.omega) <= 1e-13 * row_mass).all()
        if family == "issue-740" and not compiled_on:
            assert np.array_equal(new.omega, old.omega)
            assert np.array_equal(new.mass, old.mass)


@pytest.mark.parametrize("cycles", [0, 1, 3, 7])
def test_tolerance_zero_runs_exactly_the_count(pattern, cycles):
    model, values = _model(pattern)
    assert model.lebail_update(values, n_cycles=cycles, tol=0.0) == (cycles, None)


def test_a_cancel_stops_a_partition_between_cycles_and_changes_nothing(pattern):
    model, values = _model(pattern)
    before = model.phases[0].hkl_intensity.copy()
    token = CancelToken()
    reads = []

    def check():
        reads.append(1)
        if len(reads) == 5:
            token.cancel()
        _cancel_check(token, "s")()

    with pytest.raises(RefinementCancelled):
        model.lebail_update(values, n_cycles=CAP, tol=TOL, check=check)
    assert len(reads) == 5
    assert np.array_equal(model.phases[0].hkl_intensity, before)


def test_a_fit_hands_its_cancel_to_the_partition(pattern, monkeypatch):
    """The partition runs before the solve, so it is the first thing to read it."""
    def no_solve(*args, **kwargs):
        raise AssertionError("the partition ran through a set token")

    monkeypatch.setattr(sys.modules["rietx.refine"], "run_least_squares", no_solve)
    token = CancelToken()
    token.cancel()
    with pytest.raises(RefinementCancelled):
        _refinement(pattern).fit(pattern, mode="lebail", plan=_plan(), cancel=token,
                                 telemetry=False)


def test_the_stage_records_each_partition_it_ran(settled):
    for stage in settled[1].stages:
        assert len(stage.lebail_cycles_run) == 2
        assert all(1 <= n < CAP for n in stage.lebail_cycles_run)
    first = settled[1].stages[0]
    assert first.lebail_cycles_run[0] > settled[1].stages[-1].lebail_cycles_run[-1]


def test_neither_a_rietveld_nor_a_pawley_stage_runs_a_partition(pattern):
    """A Pawley fit starts its intensities flat and solves them, so no stage of
    it partitions (WP-2062 removed the Le Bail seed)."""
    plan = rx.RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"])])
    for mode in ("rietveld", "pawley"):
        result = _refinement(pattern).fit(pattern, mode=mode, plan=plan, telemetry=False)
        assert all(s.lebail_cycles_run == [] for s in result.stages), mode
        assert all(s.lebail_settled is None for s in result.stages), mode


def test_a_cap_that_cut_the_last_partition_short_says_so(pattern):
    ref, result = _fit(pattern, lebail_cycles=2)
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) == 1
    assert found[0].level == "warning"
    assert "2 cycles" in found[0].message
    assert found[0].suggestion
    assert result.stages[-1].lebail_settled is False
    # and so does its step, drawn again (WP-1990)
    ref.checkout(result.node_id)
    ref._recompute_answer(pattern)
    assert [d for d in ref.result_.diagnostics if d.code == CODE] == found


def test_a_settled_second_partition_does_not_undo_a_cut_first_one(pattern, monkeypatch):
    """The solve fitted against the first partition of the stage."""
    update = CompiledModel.lebail_update
    calls = []

    def cut_first(self, *args, **kwargs):
        run, settled = update(self, *args, **kwargs)
        calls.append(run)
        return run, settled and len(calls) != 3    # the closing stage's first

    monkeypatch.setattr(CompiledModel, "lebail_update", cut_first)
    # declared, not inherited: off by default since WP-2222, and the cut lands
    # on the closing stage's first partition, of the one pass
    plan = rx.RefinementPlan(stages=[Stage("bkg", ["instrument.background.*"])],
                             closing_window_tol=CLOSING_WINDOW_TOL, lebail_passes=1)
    result = _refinement(pattern).fit(pattern, mode="lebail", plan=plan, telemetry=False)
    assert len(result.stages[-1].lebail_cycles_run) == 2
    assert result.stages[-1].lebail_settled is False
    assert [d.code for d in result.diagnostics].count(CODE) == 1


def test_a_count_the_caller_fixed_says_nothing(fixed_three, settled):
    assert not [d for d in fixed_three[1].diagnostics if d.code == CODE]
    assert not [d for d in settled[1].diagnostics if d.code == CODE]
    assert fixed_three[1].stages[-1].lebail_settled is None
    assert settled[1].stages[-1].lebail_settled is True


def test_an_old_node_replays_its_fixed_three_cycles(pattern):
    """A node written before the field carries neither number, so the frozen
    defaults are what it ran."""
    assert (rx.NodeAction(kind="stage").lebail_cycles,
            rx.NodeAction(kind="stage").lebail_tol) == (3, 0.0)
    ref = _refinement(pattern)
    ref.fit(pattern, mode="lebail", plan=rx.RefinementPlan(stages=[
        Stage("bkg", ["instrument.background.*"], max_iter=10, lebail_cycles=4,
              lebail_tol=0.0)]), telemetry=False)
    picked = ref.history.order[-1]
    assert ref.history[picked].action.lebail_tol == 0.0
    result = ref.cherry_pick(picked, pattern)
    assert result.stages[-1].lebail_cycles_run == [4, 4]


@pytest.mark.parametrize("schema, drawn_as_stored", [("0.64", True), ("0.65", False)])
def test_a_step_from_before_the_whole_pattern_rule_draws_what_it_stored(
        pattern, schema, drawn_as_stored):
    """1.12 to 1.15 ran a stop on the net counts, and that rule is gone (#1552), so
    a replay may not extract such a step again.  Intensities 10 % high stand for
    what the old rule gave."""
    ref = _refinement(pattern)
    ref.fit(pattern, mode="lebail", plan=rx.RefinementPlan(stages=[
        Stage("bkg", ["instrument.background.*"], max_iter=10)]), telemetry=False)
    name = ref.history.order[-1]
    node = ref.history[name]
    asked = rx.replay(ref.history, name, pattern).statistics.rwp
    node.schema_version = schema
    for phase in node.state.reflections:
        phase.intensity = [1.1 * v for v in phase.intensity]
    drawn = rx.replay(ref.history, name, pattern).statistics.rwp
    assert (drawn > 1.5 * asked) is drawn_as_stored


def test_a_step_drawn_as_stored_draws_no_line_it_did_not_store():
    """The cell brings a seventh line within reach of the range's end after the stage's
    compile listed six.  Left at the compile's flat start, its tail stood 700 counts
    high at the last channel and the replay read Rwp 1.70 % for a recorded 1.42 %."""
    def start(a):
        ins = rx.Instrument.bragg_brentano()
        ins.profile.w.value, ins.profile.x.value = 0.02, 0.2
        ins.background = BackgroundChebyshev.with_terms(1)
        ins.background.coefficients[0].value = 5000.0
        return lebail_scaffold("P m -3 m", [a] * 3 + [90.0] * 3), ins

    grid = np.arange(20.0, 80.0, 0.02)
    flat = rx.PatternData(two_theta=grid.tolist(), intensity=[5000.0] * grid.size)
    structure, ins = start(4.1569)
    model = compile_model(structure, ins, flat, mode="lebail")
    table = ParameterTable(structure, ins)
    model.phases[0].hkl_intensity[:] = 900.0
    y = np.random.default_rng(0).poisson(model.evaluate(table.decode(table.x0())))
    data = rx.PatternData(two_theta=grid.tolist(), intensity=y.astype(float).tolist())
    ref = rx.Refinement(*start(4.1569 * 0.998))
    ref.fit(data, mode="lebail", two_theta_limits=(20.0, 62.7), telemetry=False,
            plan=rx.RefinementPlan(stages=[Stage("cell", [
                "phases.*.cell.*", "instrument.background.*"])],
                lebail_passes=1, closing_window_tol=None))
    node = ref.history[ref.history.order[-1]]
    now = compile_model(node.state.structure, node.state.instrument, data, mode="lebail",
                        two_theta_limits=(20.0, 62.7))
    assert len(now.phases[0].reflections) == len(node.state.reflections[0].intensity) + 1
    node.schema_version = "0.64"
    drawn = rx.replay(ref.history, node.id, data).statistics.rwp
    assert drawn == pytest.approx(node.metrics.statistics.rwp, rel=5e-3)


def test_the_settings_cross_every_copy_of_a_stage():
    stage = Stage("s", ["phases.*.cell.*"], lebail_cycles=11, lebail_tol=2e-3)
    assert (StageSpec.from_stage(stage).lebail_cycles,
            StageSpec.from_stage(stage).lebail_tol) == (11, 2e-3)
    back = StageSpec.from_stage(stage).to_stage()
    assert (back.lebail_cycles, back.lebail_tol) == (11, 2e-3)
    plan = rx.RefinementPlan(stages=[stage])
    closing = plan.run_stages()[-1]
    assert (closing.lebail_cycles, closing.lebail_tol) == (11, 2e-3)
    warm = _collapse(plan).stages[0]
    assert (warm.lebail_cycles, warm.lebail_tol) == (11, 2e-3)


def test_a_collapsed_plan_keeps_a_stop_whichever_stage_held_it():
    """The collapsed cap is the plan's largest.  Taking the tolerance of a last
    stage that fixed its count would run that whole cap in plain cycles."""
    fixed = Stage("fixed", [], lebail_cycles=3, lebail_tol=0.0)
    warm = _collapse(rx.RefinementPlan(stages=[Stage("a", []), fixed])).stages[0]
    assert (warm.lebail_cycles, warm.lebail_tol) == (CAP, TOL)
    warm = _collapse(rx.RefinementPlan(stages=[fixed, fixed])).stages[0]
    assert (warm.lebail_cycles, warm.lebail_tol) == (3, 0.0)


def test_the_two_mirrors_of_a_stage_default_agree():
    spec, stage = StageSpec(name="x", turn_on=[]), Stage("x", [])
    assert (spec.lebail_cycles, spec.lebail_tol) == (stage.lebail_cycles, stage.lebail_tol)


def _issue_740(scale):
    truth = rx.Refinement(rx.Structure(phases=[_phase(scale)]), _neutron())
    y = np.asarray(truth.predict(GRID)) + 300.0 + 2.0 * GRID
    y = np.maximum(y + np.random.default_rng(1).normal(scale=np.sqrt(np.maximum(y, 1.0))), 0)
    data = rx.PatternData(two_theta=GRID.tolist(), intensity=y.tolist())
    ins = _neutron()
    ins.background = rx.auto_background(data, two_theta_limits=LIMITS, seed=True).background
    return data, rx.Structure(phases=[_phase(scale)]), ins, None


def _corundum():
    from tests.test_acceptance_srm676a import DATA, qarr_instrument
    p = rx.Parameter
    ins = qarr_instrument()
    ins.profile.w.value = 0.01
    phase = rx.Phase(
        name="corundum", space_group="R -3 c:H",
        cell=rx.Cell(a=p(value=4.7588, min=1.0), b=p(value=4.7588, min=1.0),
                     c=p(value=12.992, min=1.0), alpha=p(value=90.0), beta=p(value=90.0),
                     gamma=p(value=120.0)),
        atoms=[rx.Atom(label="X", species="Al", x=p(value=0.0), y=p(value=0.0), z=p(value=0.0))],
        lor_size=p(value=0.02, min=0.0))
    return rx.read_pattern(DATA / "corundum.prn"), rx.Structure(phases=[phase]), ins, None


def _nac():
    from tests.test_acceptance_nac import LIMITS as nac_limits
    from tests.test_acceptance_nac import build_nac_inputs
    data, structure, ins = build_nac_inputs()
    return data, structure, ins, nac_limits


def _fap():
    from tests.test_acceptance_fap import build_fap_inputs
    return (*build_fap_inputs()[:3], None)


def _lamno3():
    from rietx.schemas.instrument import BackgroundChebyshev
    root = Path(__file__).parent / "data"
    ins = rx.Instrument.constant_wavelength_neutron(1.5403, fwhm_deg=0.5)
    ins.background = BackgroundChebyshev.with_terms(6)
    return (rx.read_pattern(root / "gsas2_bt1_lamno3_50K.gsas"),
            rx.Structure.from_cif(str(root / "gsas2_bt1_lamno3.cif")), ins, None)


FAMILIES = {
    "issue-740": lambda: _issue_740(1.0),           # peaks 1100 times the pedestal
    "issue-740-weak": lambda: _issue_740(0.02),     # peaks 22 times it
    "corundum": _corundum,                          # lab, Cu Kα doublet
    "fap": _fap,                                    # lab, 329 reflections
    "nac": _nac,                                    # synchrotron
    "lamno3": _lamno3,                              # real neutron, 296 reflections
}


def _domain_fit(family, tol):
    data, structure, ins, limits = FAMILIES[family]()
    ref = rx.Refinement(structure, ins)
    plan = resolve_plan("profile_only", "lebail")
    # the bars were measured behind the closing stage, declared since WP-2222:
    # at the declared stages' 2 % windows LaMnO3's partition misses bar 1 by 0.30σ
    plan = dataclasses.replace(plan, closing_window_tol=CLOSING_WINDOW_TOL, stages=[
        dataclasses.replace(s, lebail_cycles=REFERENCE_CAP if tol < TOL else CAP, lebail_tol=tol)
        for s in plan.stages])
    fitted = ref.fit(data, mode="lebail", plan=plan, two_theta_limits=limits, telemetry=False)
    return ref, fitted, data, limits


@pytest.mark.slow
@pytest.mark.parametrize("family", list(FAMILIES))
def test_the_tolerance_meets_its_bar(family, monkeypatch):
    """Bar 1 of ``tests/test_window_domain.py``: at the fit's own answer, a partition
    stopped at the tolerance against the fixed point, in units of each point's σ.
    The cap holds twice the dearest partition.  Before WP-2316 the reference was a
    partition carried on to a tenth of the tolerance, and it shared the cycles'
    blindness: a reflection growing from under one count moves a tiny share a cycle.

    The first partition here is not a formality.  ``ref._model`` is the result's
    fresh compile, and ``_final_compile`` carries the intensities onto its windows
    unpartitioned, so a one-channel window change splits a near-overlap differently
    (1.6 σ on #740's pattern, 2 cycles on the frozen compile and 611 on this one).
    That gap is the compile's and no tolerance closes it."""
    ref, result, _, _ = _domain_fit(family, TOL)
    _plot(result, f"lebail_cycles_{family}.png")
    model = ref._model
    table = ParameterTable(ref.structure, ref.instrument)
    values = table.decode(table.x0())
    fresh, _ = model.lebail_update(values, n_cycles=CAP, tol=TOL)
    assert max(fresh, *(n for stage in result.stages for n in stage.lebail_cycles_run)) * 2 <= CAP
    assert all(stage.lebail_settled for stage in result.stages)
    shipped, f_shipped = np.asarray(model.evaluate(values)), _poisson_objective(model, values)
    # the reference is the fixed point itself: the solve carried on until its
    # Newton decrement is at rounding, where no step can raise the likelihood
    monkeypatch.setattr(sys.modules["rietx.model.forward"], "LEBAIL_NEWTON_DECREMENT", 0.0)
    _, at_rest = model.lebail_update(values, n_cycles=REFERENCE_CAP, tol=REFERENCE_TOL)
    assert at_rest
    assert _poisson_objective(model, values) <= f_shipped + 1e-12 * abs(f_shipped)
    assert (np.abs(shipped - np.asarray(model.evaluate(values))) / model.sigma).max() <= 0.1


@pytest.mark.slow
@pytest.mark.parametrize("family", [f for f in FAMILIES if f != "lamno3"])
def test_the_answer_does_not_read_the_tolerance(family):
    """Bar 2 of ``tests/test_window_domain.py``: 0.1 plain esd off the background,
    each arm polished by the same all-free fits, because on the weak #740 pattern
    the plan alone ends 0.4 esd apart at two settled tolerances.  LaMnO₃ takes
    minutes a fit here, so its arm is the WP's measurement and not a test row."""
    arms = []
    for tol in (TOL, TOL * 1e-1):
        ref, result, data, limits = _domain_fit(family, tol)
        for _ in range(3):
            stage = Stage("all", [p.path for p in result.parameters],
                          lebail_cycles=REFERENCE_CAP, lebail_tol=tol)
            result = ref.fit(data, mode="lebail", plan=rx.RefinementPlan(stages=[stage]),
                             two_theta_limits=limits, telemetry=False)
        arms.append({p.path: (p.value, p.stderr_uncorrected) for p in result.parameters})
    shipped, tight = arms
    for path, (value, esd) in shipped.items():
        if ".background." not in path and esd:
            assert abs(value - tight[path][0]) <= 0.1 * esd, path


#: the bench case's runaway guard (WP-2316): its dearest partition and the fit's
#: total, about ten times what Newton ran when the guard was written (149 and
#: 305 on darwin/arm64, 2026-12-09) and well under what plain cycles ran before
#: WP-2316's angle 5 (5 657 and 22 910).  Counts, never seconds, since a clock
#: in a test is a load sensor (tests/CLAUDE.md § Budgets in tests).
#: *(Chosen: WP-2316, 2026-12-09 — about 10× Newton's counts over a tighter
#: margin that compiled-off or Linux runs could cross)*
BENCH_PARTITION_CYCLES = 1_500
BENCH_FIT_CYCLES = 3_000


@pytest.mark.slow
def test_the_bench_case_partitions_in_newton_steps_not_thousands_of_cycles():
    """``bigcell-lebail`` from ``examples/bench_refinement.py``: 886 reflections
    at 2θ ≤ 90°, where plain cycles ran up to 5 657 in one partition and
    22 910 in the fit.  A partition that falls back to cycles, or a Newton stop
    that is never met, runs past these bounds long before the 25 000 cap
    reports it."""
    import importlib.util

    path = Path(__file__).resolve().parent.parent / "examples" / "bench_refinement.py"
    spec = importlib.util.spec_from_file_location("bench_refinement", path)
    bench = importlib.util.module_from_spec(spec)
    sys.modules["bench_refinement"] = bench
    spec.loader.exec_module(bench)
    setup = {case.key: case for case in bench.CASES}["bigcell-lebail"].build()
    ref = rx.Refinement(setup.structure, setup.instrument, history=False)
    result = ref.fit(setup.data, mode="lebail", plan=setup.plan,
                     two_theta_limits=setup.limits, telemetry=False)
    _plot(result, "lebail_cycles_bigcell.png")
    runs = [n for stage in result.stages for n in stage.lebail_cycles_run]
    assert all(stage.lebail_settled for stage in result.stages), runs
    assert max(runs) <= BENCH_PARTITION_CYCLES, runs
    assert sum(runs) <= BENCH_FIT_CYCLES, runs


@pytest.mark.parametrize("scalar", [False, True])
@pytest.mark.parametrize("family", ["issue-740", "fap"])
def test_the_partitions_matrix_is_the_fixed_counts_terms(monkeypatch, family, scalar):
    """A partition with a stop reads one matrix, a fixed count flat lists
    (WP-2036).  Both are the same curves on the same windows."""
    model, values = _family_model(family)
    terms = model._partition_terms(values)
    if scalar:
        monkeypatch.setattr(model, "_partition_columns", model._partition_columns_scalar)
    a, mine = model._partition_system(values, list(range(len(model.phases))))
    lists = np.zeros(a.shape)
    area, off = np.zeros(a.shape[1]), 0
    for cp, lines in zip(model.phases, terms, strict=True):
        for line in lines:
            np.add.at(lists, (line.channel, off + line.owner),
                      line.weight[line.owner] * line.omega)
            area[off + line.first] += line.w_line * line.mass
        off += len(cp.reflections)
    assert (np.abs(a.toarray() - lists) <= 1e-13 * lists.max(axis=0)).all()
    np.testing.assert_allclose(mine, area, rtol=1e-13)


def test_the_partitions_matrix_is_the_same_at_any_chunk(monkeypatch):
    """``_BASES_CHUNK_ROWS`` splits the writing of the matrix and no number in it:
    each profile is weighted and copied on its own."""
    model, values = _family_model("fap")
    owners = list(range(len(model.phases)))
    want, area = model._partition_system(values, owners)
    assert max(len(cp.batch.k) for cp in model.phases) > 128, "one chunk holds it all"
    for rows in (1, 7, 4096):
        monkeypatch.setattr("rietx.model.forward._BASES_CHUNK_ROWS", rows)
        got, mass = model._partition_system(values, owners)
        assert (got != want).nnz == 0 and got.nnz == want.nnz
        assert np.array_equal(mass, area)


def test_a_partitions_plain_cycle_divides_the_whole_patterns():
    """One cycle of a partition with a stop multiplies each intensity by its
    profile's mean of y_obs/y_calc, the background in both (issue #1552), a
    reflection whose curve is under the cut included."""
    model, values = _family_model("issue-740")
    model.phases[0].hkl_intensity = model.phases[0].hkl_intensity.copy()
    model.phases[0].hkl_intensity[-3:] = 1e-30
    start = model.phases[0].hkl_intensity.copy()
    a, area = model._partition_system(values, [0])
    ratio = np.asarray(model.y_obs) / (np.asarray(model.background(values)) + a @ start)
    want = np.maximum(start * (a.T @ ratio) / area, LEBAIL_INTENSITY_FLOOR)
    np.testing.assert_allclose(_plain_cycle(model, values), want, rtol=1e-12)


def _low_count_model(shift=0.0, seed=0):
    """Peaks of 30 counts on a background of 200, every parameter at its truth, and
    the true intensities; ``shift`` counts are taken off the data and the background."""
    structure = lebail_scaffold("P m -3 m", [4.1569] * 3 + [90.0] * 3)
    ins = rx.Instrument.bragg_brentano()
    ins.profile.w.value = 0.02
    ins.background = BackgroundChebyshev.with_terms(1)
    ins.background.coefficients[0].value = 200.0 - shift
    grid = np.arange(20.0, 120.0, 0.02)

    def build(y):
        data = rx.PatternData(two_theta=grid.tolist(), intensity=y.tolist(),
                              sigma=np.full(grid.size, 200.0 ** 0.5).tolist())
        table = ParameterTable(structure, ins)
        model = compile_model(structure, ins, data, mode="lebail",
                              moving_paths=set(table.moving_paths))
        return model, table.decode(table.x0())

    model, values = build(np.full(grid.size, 200.0 - shift))
    a, _ = model._partition_system(values, [0])
    a = a.toarray()
    truth = 30.0 / a.max(axis=0)
    y = np.random.default_rng(seed).poisson(200.0 + a @ truth) - shift
    return (*build(y.astype(float)), truth)


def test_the_partition_is_unbiased_where_the_noise_reaches_the_peaks():
    """Issue #1552.  Dropping the counts below the background, as the fixed count
    does, reads every line high: the mean is biased, over and above its scatter."""
    settled, fixed = [], []
    for seed in range(8):
        model, values, truth = _low_count_model(seed=seed)
        assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
        settled.append(model.phases[0].hkl_intensity / truth)
        model, values, truth = _low_count_model(seed=seed)
        model.lebail_update(values, n_cycles=3)
        fixed.append(model.phases[0].hkl_intensity / truth)
    assert abs(np.mean(settled) - 1.0) < 0.05
    assert np.mean(fixed) > 1.2


def test_a_background_taken_out_of_the_data_moves_no_intensity_by_its_esd():
    """Data that scatter about zero are lifted with the curve beneath the peaks
    by one constant (the shifted Poisson model)."""
    model, values, truth = _low_count_model()
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    whole = model.phases[0].hkl_intensity.copy()
    model, values, _ = _low_count_model(shift=200.0)
    assert min(model.y_obs) < 0.0
    assert model.lebail_update(values, n_cycles=CAP, tol=TOL)[1]
    a, _ = model._partition_system(values, [0])
    esd = (200.0 / np.asarray(a.power(2).sum(axis=0)).ravel()) ** 0.5
    assert (np.abs(model.phases[0].hkl_intensity - whole) < esd).all()


def test_a_partition_on_broad_windows_holds_little_beside_the_model():
    """A Lorentzian's window covers much of a pattern, so a partition's memory
    is a number of bytes for each window point.  The flat lists held 92 bytes a
    point here and the one matrix holds 32; on a broad lab pattern of 2 709
    reflections that was 2.4 GB and 0.7 GB (WP-2036)."""
    structure = lebail_scaffold("P 1 21/c 1", [9.0, 7.0, 8.0, 90.0, 103.0, 90.0])
    ins = rx.Instrument.bragg_brentano()
    ins.profile.x.value = 0.3
    grid = np.arange(5.0, 90.0, 0.04)
    data = rx.PatternData(two_theta=grid.tolist(),
                          intensity=(200.0 + 50.0 * np.sin(grid)).tolist())
    table = ParameterTable(structure, ins)
    model = compile_model(structure, ins, data, mode="lebail",
                          moving_paths=set(table.moving_paths))
    values = table.decode(table.x0())
    points = int(model.phases[0].batch.width.sum())
    assert points > 1e6
    model.evaluate(values)
    tracemalloc.start()
    try:
        model.lebail_update(values, n_cycles=40, tol=1e-7)
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    assert peak < 60 * points, peak / points
