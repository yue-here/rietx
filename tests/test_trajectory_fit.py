"""An equation fitted to a series trajectory (WP-2106).

What is checked here, and on what:

* the fit's arithmetic on synthetic trajectories built as data, with no
  refinement: a line against the closed-form weighted least squares, both
  esds against (AᵀWA)⁻¹ and its χ²/ν scaling, a nonlinear equation recovering
  its own truth, a held variable, a bound, and the JSON round-trip;
* every refusal by its message, before any solve;
* which points are read: a quarantined pattern and a point with no esd left
  out and named, and which chain of a ``direction="both"`` series is read.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

import rietx as rx
from rietx.crystallography.cif import format_su
from rietx.schemas.common import Diagnostic
from rietx.schemas.results import PhaseQuantity, QuantitativePhaseAnalysis, RefinedParameter
from rietx.schemas.sequential import SeriesEntry, SeriesResult, TrajectoryFit

PATH = "phases.0.cell.a"
TEMPS = [300.0, 400.0, 500.0, 600.0, 700.0, 800.0, 900.0]
#: a trajectory that scatters about a line, with uneven esds
VALUES = [4.15660, 4.15871, 4.16074, 4.16290, 4.16488, 4.16702, 4.16905]
ESDS = [4e-5, 5e-5, 3e-5, 4e-5, 6e-5, 4e-5, 5e-5]


def _series(values=VALUES, esds=ESDS, x=TEMPS, *, status=None, direction="forward",
            backward=None) -> SeriesResult:
    status = status or {}
    return SeriesResult(direction=direction, backward=backward, entries=[
        SeriesEntry(index=k, label=f"p{k}", x=t, status=status.get(k, "converged"),
                    parameters=[RefinedParameter(path=PATH, value=v, stderr=s)])
        for k, (v, s, t) in enumerate(zip(values, esds, x, strict=True))])


def _free(value: float, **kw) -> rx.Parameter:
    return rx.Parameter(value=value, vary=True, **kw)


def _weighted_line(x, y, s):
    """The closed form: coefficients, (AᵀWA)⁻¹ and χ² for y = a0 + k·(x − 600)."""
    a = np.column_stack([np.ones(len(x)), np.asarray(x) - 600.0])
    w = 1.0 / np.asarray(s) ** 2
    n = a.T @ (a * w[:, None])
    cov = np.linalg.inv(n)
    coef = cov @ (a.T @ (w * np.asarray(y)))
    r = (np.asarray(y) - a @ coef) / np.asarray(s)
    return coef, cov, float(r @ r)


# ------------------------------------------------------------------ the fit

def test_a_line_is_the_closed_form_weighted_least_squares():
    """Coefficients, both esds and χ² equal the closed form to rounding."""
    fit = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)})
    coef, cov, chi2 = _weighted_line(TEMPS, VALUES, ESDS)
    a0, k = fit.variables
    assert (a0.name, k.name) == ("a0", "k")
    assert a0.value == pytest.approx(coef[0], rel=1e-12, abs=1e-12)
    assert k.value == pytest.approx(coef[1], rel=1e-8)
    assert fit.chi2 == pytest.approx(chi2, rel=1e-8)
    assert fit.dof == 5 and fit.reduced_chi2 == pytest.approx(chi2 / 5, rel=1e-8)
    for var, i in ((a0, 0), (k, 1)):
        assert var.esd_unscaled == pytest.approx(math.sqrt(cov[i, i]), rel=1e-8)
        assert var.esd == pytest.approx(math.sqrt(cov[i, i] * chi2 / 5), rel=1e-8)
        assert var.vary and var.at_bound is None
    assert np.allclose(fit.covariance, cov * chi2 / 5, rtol=1e-8, atol=0.0)
    assert fit.positions == list(range(7)) and fit.n_points == 7
    assert fit.fitted == pytest.approx([coef[0] + coef[1] * (t - 600) for t in TEMPS])
    assert fit.converged and fit.skipped == []
    assert (fit.chain, fit.series_direction) == ("forward", "forward")


def test_a_nonlinear_equation_recovers_its_own_truth():
    """An Einstein-like term, nonlinear in θ, from values it generated exactly."""
    truth = {"a0": 4.15, "g": 2e-3, "theta": 350.0}
    values = [truth["a0"] + truth["g"] / (math.exp(truth["theta"] / t) - 1) for t in TEMPS]
    fit = rx.fit_trajectory(
        _series(values=values), PATH, "a0 + g/(exp(theta/x) - 1)",
        {"a0": _free(4.16), "g": _free(1e-3), "theta": _free(300.0, min=1.0)})
    got = {v.name: v.value for v in fit.variables}
    for name, want in truth.items():
        assert got[name] == pytest.approx(want, rel=1e-6)
    assert fit.chi2 < 1e-12 and fit.converged


@pytest.mark.parametrize("vary", [None, False])
def test_a_held_variable_stays_and_carries_no_esd(vary):
    fit = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - x0)",
                            {"a0": _free(4.16), "k": _free(0.0),
                             "x0": rx.Parameter(value=600.0, vary=vary)})
    held = fit.variables[2]
    assert (held.name, held.value, held.vary) == ("x0", 600.0, False)
    assert held.esd is None and held.esd_unscaled is None and held.at_bound is None
    coef, _, _ = _weighted_line(TEMPS, VALUES, ESDS)
    assert fit.variables[0].value == pytest.approx(coef[0], rel=1e-12)
    assert fit.dof == 5


def test_a_coordinate_table_binds_by_name_in_series_order():
    coords = rx.CoordinateTable(columns={"T": TEMPS, "P": [1.0] * 7}, units={"T": "K"})
    fit = rx.fit_trajectory(_series(x=[float(k) for k in range(7)]), PATH,
                            "a0 + k*(T - 600)*P", {"a0": _free(4.16), "k": _free(0.0)},
                            coordinates=coords)
    coef, _, _ = _weighted_line(TEMPS, VALUES, ESDS)
    assert [v.value for v in fit.variables] == pytest.approx(list(coef), rel=1e-8)


def test_a_variable_on_its_bound_keeps_a_marginal_esd_and_claims_no_bound_test():
    """The slope's own optimum, 2.08e-5, is past its max, so the fit ends on
    the limit and the esds are the marginal ones.  ``at_bound`` stays ``None``:
    the solver's active set reads proximity, and the package's bound test asks
    whether the limit carried load (WP-1434), which this fit does not ask yet."""
    fit = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(1e-5, max=1e-5)})
    a0, k = fit.variables
    assert k.value == pytest.approx(1e-5) and k.esd_unscaled is not None
    assert k.at_bound is None and a0.at_bound is None
    assert "at its bound" not in str(fit)


def test_no_degree_of_freedom_leaves_the_unscaled_esd_alone():
    fit = rx.fit_trajectory(_series(VALUES[:2], ESDS[:2], TEMPS[:2]), PATH,
                            "a0 + k*(x - 600)", {"a0": _free(4.16), "k": _free(0.0)})
    assert fit.dof == 0 and fit.reduced_chi2 is None and fit.covariance is None
    assert all(v.esd is None and v.esd_unscaled > 0 for v in fit.variables)


def test_the_fit_round_trips_through_json_and_prints_its_chain():
    fit = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)})
    assert TrajectoryFit.model_validate_json(fit.model_dump_json()) == fit
    text = str(fit)
    assert "fitted to the forward chain's trajectory (7 points)" in text
    assert "unscaled ±" in text


def test_the_printed_value_stops_at_the_digits_its_esd_carries():
    """Every view prints a number to the digits that carry meaning (WP-2039): the
    value to its own esd (the parenthesis is that esd), the unscaled esd printed
    once beside it, a held value through ``_number``."""
    fit = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)})
    for v, line in zip(fit.variables, str(fit).splitlines()[2:]):
        shown = line.split(" = ")[1].split(" (unscaled")[0]
        assert shown == format_su(v.value, v.esd)
        assert line.count("unscaled") == 1 and line.count("±") == 1
        assert f"(unscaled ± {v.esd_unscaled:.1e})" in line
    held = rx.fit_trajectory(_series(), PATH, "a0 + k*(x - x0)",
                             {"a0": _free(4.16), "k": _free(0.0),
                              "x0": rx.Parameter(value=600.0)})
    assert "  x0 = 600 (held)" in str(held)


@pytest.mark.parametrize("expression, variables, kw, fragment", [
    ("a0 + k*T", {"a0": _free(4.0), "k": _free(0.0)}, {},
     "names 'T', which is neither a variable"),
    ("a0 + k*x", {"a0": _free(4.0), "k": _free(0.0), "c": _free(1.0)}, {},
     "'c' is declared but the expression does not name it"),
    ("a0 + x", {"a0": _free(4.0), "x": _free(0.0)}, {}, "also a coordinate column"),
    ("a0 + k*x", {"a0": rx.Parameter(value=4.0), "k": rx.Parameter(value=0.0)}, {},
     "no variable is free"),
    ("a0 + k*x", {"a0": _free(4.0), "k": 0.0}, {}, "declare it as rx.Parameter"),
    ("a0 + log(k*x)", {"a0": _free(4.0), "k": _free(-1.0)}, {}, "not finite at its start"),
    ("a0 + k*T", {"a0": _free(4.0), "k": _free(0.0)},
     {"coordinates": rx.CoordinateTable(columns={"T": TEMPS[:3]})},
     "3 rows for a series of 7 patterns"),
    ("a0 + k*T", {"a0": _free(4.0), "k": _free(0.0)},
     {"coordinates": rx.CoordinateTable(columns={"T": [*TEMPS[:6], None]})},
     "pattern 6 ('p6') has no value for coordinate 'T'"),
    ("a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)}, {"chain": "sideways"},
     "chain takes 'forward' or 'backward'"),
])
def test_each_refusal_names_its_cause(expression, variables, kw, fragment):
    with pytest.raises(ValueError, match=fragment.replace("(", r"\(").replace(")", r"\)")):
        rx.fit_trajectory(_series(), PATH, expression, variables, **kw)


def test_an_unknown_path_is_refused_with_the_near_miss():
    with pytest.raises(KeyError, match="did you mean 'phases.0.cell.a'"):
        rx.fit_trajectory(_series(), "phases.0.cell.aa", "a0 + k*x",
                          {"a0": _free(4.0), "k": _free(0.0)})


def test_more_free_variables_than_points_is_refused():
    with pytest.raises(ValueError, match="2 usable point"):
        rx.fit_trajectory(_series(VALUES[:2], ESDS[:2], TEMPS[:2]), PATH,
                          "a0 + k*x + c*x^2",
                          {"a0": _free(4.0), "k": _free(0.0), "c": _free(0.0)})


# ------------------------------------------------------- which points, which chain

def test_a_quarantined_pattern_and_a_point_with_no_esd_are_left_out_and_named():
    """Both stay out of the fit, as a quarantined pattern stays out of a median.

    Pattern 2 diverged; pattern 4 carries an ``error``-level code (the chain's
    other quarantine trigger); pattern 5 estimated no esd.  The fit equals the
    closed form over the other four.
    """
    series = _series(status={2: "diverged"})
    series.entries[4].diagnostics.append(
        Diagnostic(code="SOME_ERROR", level="error", message="unusable"))
    series.entries[5].parameters[0].stderr = None
    fit = rx.fit_trajectory(series, PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)})
    assert [(s.position, s.label, s.reason) for s in fit.skipped] == [
        (2, "p2", "quarantined"), (4, "p4", "quarantined"), (5, "p5", "no_esd")]
    keep = [0, 1, 3, 6]
    assert fit.positions == keep
    coef, _, chi2 = _weighted_line([TEMPS[i] for i in keep], [VALUES[i] for i in keep],
                                   [ESDS[i] for i in keep])
    assert [v.value for v in fit.variables] == pytest.approx(list(coef), rel=1e-8)
    assert fit.chi2 == pytest.approx(chi2, rel=1e-8) and fit.dof == 2
    assert "4 points, 3 left out (no_esd, quarantined)" in str(fit)


def test_a_two_way_series_reads_the_chain_it_is_told():
    """Which chain to read is the caller's: their gap is path dependence the
    package reports and never resolves, so no default picks one."""
    back = _series(values=[v + 1e-4 for v in VALUES], direction="backward")
    both = _series(direction="both", backward=back)
    expr, start = "a0 + k*(x - 600)", {"a0": _free(4.16), "k": _free(0.0)}
    with pytest.raises(ValueError, match="ran both ways: pass chain='forward' or"):
        rx.fit_trajectory(both, PATH, expr, start)
    forward = rx.fit_trajectory(both, PATH, expr, start, chain="forward")
    backward = rx.fit_trajectory(both, PATH, expr, start, chain="backward")
    assert (forward.chain, forward.series_direction) == ("forward", "both")
    assert (backward.chain, backward.series_direction) == ("backward", "both")
    assert backward.variables[0].value - forward.variables[0].value == pytest.approx(1e-4)
    assert "backward chain's trajectory" in str(backward)


def test_a_one_way_series_has_only_the_chain_it_ran():
    expr, start = "a0 + k*(x - 600)", {"a0": _free(4.16), "k": _free(0.0)}
    only_back = _series(direction="backward")
    assert rx.fit_trajectory(only_back, PATH, expr, start).chain == "backward"
    with pytest.raises(ValueError, match="ran forward only, so it has no backward chain"):
        rx.fit_trajectory(_series(), PATH, expr, start, chain="backward")
    with pytest.raises(ValueError, match="carries no backward chain"):
        rx.fit_trajectory(_series(direction="both"), PATH, expr, start, chain="backward")


def test_a_coordinate_row_is_the_patterns_index_not_its_position():
    """A pattern that failed on every rung has no entry, so positions and
    pattern indices part: the table's rows follow the patterns as passed."""
    from rietx.schemas.sequential import SeriesFailure

    series = _series()
    del series.entries[3]
    series.failures.append(SeriesFailure(index=3, label="p3", exception="raised"))
    coords = rx.CoordinateTable(columns={"T": TEMPS})
    fit = rx.fit_trajectory(series, PATH, "a0 + k*(T - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)}, coordinates=coords)
    keep = [0, 1, 2, 4, 5, 6]
    assert fit.positions == [0, 1, 2, 3, 4, 5]
    coef, _, _ = _weighted_line([TEMPS[i] for i in keep], [VALUES[i] for i in keep],
                                [ESDS[i] for i in keep])
    assert [v.value for v in fit.variables] == pytest.approx(list(coef), rel=1e-8)


def test_two_variables_the_trajectory_moves_only_together_have_no_esd():
    """``a + b`` is one number to the data: the pseudo-inverse discards the
    other direction, and an esd read through it would be small and wrong."""
    fit = rx.fit_trajectory(_series(), PATH, "a + b + k*(x - 600)",
                            {"a": _free(2.0), "b": _free(2.16), "k": _free(0.0)})
    a, b, k = fit.variables
    assert a.esd is None and b.esd is None and a.esd_unscaled is None
    assert k.esd is not None and fit.covariance is None
    coef, _, _ = _weighted_line(TEMPS, VALUES, ESDS)
    assert a.value + b.value == pytest.approx(coef[0], rel=1e-10)


def test_a_step_path_and_an_angle_path_are_refused():
    series = _series()
    series.relative_paths = [PATH]
    with pytest.raises(ValueError, match="a step from where each fit began"):
        rx.fit_trajectory(series, PATH, "a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)})
    series.relative_paths, series.angle_paths = [], [PATH]
    with pytest.raises(ValueError, match="an angle, whose values wrap"):
        rx.fit_trajectory(series, PATH, "a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)})
    # a Z-matrix dihedral wraps too, and the series lists it apart
    series.angle_paths, series.dihedral_paths = [], [PATH]
    with pytest.raises(ValueError, match="an angle, whose values wrap.*dihedral_paths"):
        rx.fit_trajectory(series, PATH, "a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)})


def test_a_point_with_no_finite_value_is_named_as_such():
    series = _series()
    series.entries[1].parameters[0].value = float("nan")
    fit = rx.fit_trajectory(series, PATH, "a0 + k*(x - 600)",
                            {"a0": _free(4.16), "k": _free(0.0)})
    assert [(s.position, s.reason) for s in fit.skipped] == [(1, "no_value")]


def test_no_usable_point_and_equal_bounds_are_refused_by_cause():
    series = _series(status={k: "diverged" for k in range(7)})
    with pytest.raises(ValueError, match="all 7 were left out \\(quarantined\\)"):
        rx.fit_trajectory(series, PATH, "a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)})
    with pytest.raises(ValueError, match="'k' is free but its min and max are equal"):
        rx.fit_trajectory(_series(), PATH, "a0 + k*x",
                          {"a0": _free(4.0), "k": _free(0.0, min=0.0, max=0.0)})


def test_a_cancelled_chain_takes_the_full_coordinate_table():
    """A chain cancelled after pattern 4 records neither an entry nor a failure
    for the rest, so the table of every pattern passed is longer than it."""
    series = _series()
    del series.entries[5:]
    start = {"a0": _free(4.16), "k": _free(0.0)}
    table = rx.CoordinateTable(columns={"T": TEMPS})
    # the same length on a chain that ran to its end is another list's table,
    # whose rows would pair with the wrong patterns
    with pytest.raises(ValueError, match="7 rows for a series of 5 patterns"):
        rx.fit_trajectory(series, PATH, "a0 + k*(T - 600)", start, coordinates=table)
    series.diagnostics.append(Diagnostic(code="SEQUENTIAL_CANCELLED", level="warning",
                                         message="cancelled after 5 of 7"))
    fit = rx.fit_trajectory(series, PATH, "a0 + k*(T - 600)", start, coordinates=table)
    coef, _, _ = _weighted_line(TEMPS[:5], VALUES[:5], ESDS[:5])
    assert [v.value for v in fit.variables] == pytest.approx(list(coef), rel=1e-8)


# ------------------------------------------- where the solver stops, and what it says

def _trajectory(x, y, s) -> SeriesResult:
    return _series(list(y), list(s), list(x))


@pytest.mark.parametrize("x, y, expression, variables, name, pattern, where", [
    # d(x^n)/dn is 0^n·log 0 on the default axis, whose first index is 0
    ([0.0, 1.0, 2.0, 3.0, 4.0], [4.0, 4.01, 4.03, 4.05, 4.08], "a0 + k*x^n",
     {"a0": (4.0, {}), "k": (0.01, {}), "n": (1.5, {})}, "n", 0, "x = 0"),
    # an order parameter with Tc started on the last temperature
    ([100.0, 200.0, 300.0, 400.0], [3.0, 2.5, 1.7, 0.1], "m0*(1 - x/Tc)^beta",
     {"m0": (3.0, {}), "Tc": (400.0, {}), "beta": (0.35, {})}, "Tc", 3, "x = 400"),
])
def test_a_derivative_that_is_not_finite_names_its_variable_and_pattern(
        x, y, expression, variables, name, pattern, where):
    """The value is finite, so the start test passes; the solver would stop on
    numpy's "array must not contain infs or NaNs", which names nothing."""
    series = _trajectory(x, y, [0.01] * len(x))
    with pytest.raises(ValueError) as caught, np.errstate(all="ignore"):
        rx.fit_trajectory(series, PATH, expression,
                          {k: _free(v, **kw) for k, (v, kw) in variables.items()})
    message = str(caught.value)
    assert f"no finite derivative in {name!r} at pattern {pattern}" in message
    assert where in message and expression in message


@pytest.mark.parametrize("start", [150.0, 157.0, 170.0])
def test_the_answer_does_not_depend_on_the_coordinates_unit(start):
    """scipy's gradient stop is an absolute number, so a bulk modulus in Pa
    stopped on its start, up to 10 esd off, and said it had converged."""
    gpa = np.linspace(0.0, 10.0, 11)
    y = 71.8 * (1.0 + 4.0 * gpa / 161.0) ** -0.25
    y = y + 2e-3 * np.array([0.4, -1.1, 0.8, 0.2, -0.6, 1.3, -0.9, 0.1, 0.7, -1.2, 0.5])
    expression = "V0*(1 + 4*x/K0)^(-0.25)"
    fits = [rx.fit_trajectory(_trajectory(gpa * unit, y, [2e-3] * 11), PATH, expression,
                              {"V0": rx.Parameter(value=71.8), "K0": _free(start * unit)})
            for unit in (1.0, 1e9)]
    here, there = (f.variables[1] for f in fits)
    assert all(f.converged for f in fits)
    # measured under 1e-7 esd on macOS arm64; the old stop was 0.7 to 10 esd off
    assert abs(there.value / 1e9 - here.value) < 1e-3 * here.esd_unscaled
    assert fits[1].chi2 == pytest.approx(fits[0].chi2, rel=1e-6)


@pytest.mark.parametrize("start", [0.5, 0.05, -0.5])
def test_a_start_far_steeper_than_its_esd_still_moves(start):
    """At k = 0.5 the start's own esd is 2e-26, under the rounding of k itself:
    a solve measured from the start took steps that changed nothing and said it
    had converged there."""
    x = np.linspace(0.0, 100.0, 11)
    fit = rx.fit_trajectory(_trajectory(x, np.exp(0.01 * x), [0.01] * 11), PATH, "exp(k*x)",
                            {"k": _free(start)})
    assert fit.converged and fit.variables[0].value == pytest.approx(0.01, rel=1e-9)


@pytest.mark.parametrize("expression, names, named", [
    ("1 + a*b*x", ("a", "b"), "a"), ("1 + a^2*x", ("a",), "a"),
    ("1 + a + b*(x - x)", ("a", "b"), "b")])
def test_a_start_the_equation_does_not_move_from_is_refused(expression, names, named):
    """Every derivative there is zero, which the solver's gradient stop reads as
    an answer, so the start came back as one."""
    with pytest.raises(ValueError, match=f"does not change with {named!r} at its start"):
        rx.fit_trajectory(_series(), PATH, expression, {n: _free(0.0) for n in names})


def test_a_variable_left_flat_at_the_answer_leaves_no_covariance():
    """Once E is under 5 the equation no longer moves with it, so its esd is
    ``None``; the matrix had an infinity there."""
    series = _trajectory([1.0, 2.0, 3.0, 4.0, 5.0], [4.0, 3.9, 3.8, 3.7, 3.6], [0.01] * 5)
    fit = rx.fit_trajectory(series, PATH, "a + max(E - 5, 0)*x",
                            {"a": _free(4.0), "E": _free(6.0)})
    a, flat = fit.variables
    assert flat.value < 5.0 and flat.esd is None and a.esd is not None
    assert fit.covariance is None


def test_a_coordinate_with_a_constants_name_is_refused():
    """The grammar reads ``pi`` as the number, so the column was ignored."""
    table = rx.CoordinateTable(columns={"pi": TEMPS})
    with pytest.raises(ValueError, match="coordinate 'pi' has the name of a constant"):
        rx.fit_trajectory(_series(), PATH, "a0 + k*pi",
                          {"a0": _free(4.0), "k": _free(0.0)}, coordinates=table)


def test_a_coordinate_that_is_the_cause_is_named():
    """No start of ``b`` makes ``b/x`` finite at x = 0, so the message shows the
    coordinate; a NaN on the series axis is named as one."""
    start = {"a0": _free(4.0), "b": _free(1.0)}
    with pytest.raises(ValueError, match="pattern 0 .*where x = 0.*another coordinate"), \
            np.errstate(all="ignore"):
        rx.fit_trajectory(_series(x=[0.0, *TEMPS[1:]]), PATH, "a0 + b/x", start)
    with pytest.raises(ValueError, match="pattern 1 .*'p1'.* has the value nan for coordinate 'x'"):
        rx.fit_trajectory(_series(x=[300.0, float("nan"), *TEMPS[2:]]), PATH, "a0 + b*x", start)


def test_a_message_counts_patterns_as_passed_after_one_failed():
    """Pattern 0 has no entry, so the entry at position 0 is pattern 1: every
    message names the row of the coordinate table to look at."""
    series = _series(x=[300.0, 0.0, *TEMPS[2:]])
    del series.entries[0]
    start = {"a0": _free(4.0), "b": _free(1.0)}
    for expression in ("a0 + b/x", "a0 + x^b"):
        with pytest.raises(ValueError, match=r"at pattern 1 \('p1'\), where x = 0"), \
                np.errstate(all="ignore"):
            rx.fit_trajectory(series, PATH, expression, start)


def test_a_path_the_series_does_not_carry_says_why():
    """A phase name is answered with phases, and a parameter the series held is
    called no refined parameter, not answered with another quantity."""
    two = {"a0": _free(4.0), "k": _free(0.0)}
    with pytest.raises(ValueError, match="no phase named 'CuOO' carries a weight fraction"):
        rx.fit_trajectory(_series(), "qpa.CuOO", "a0 + k*x", two)
    with pytest.raises(ValueError, match="not a refined parameter of any entry") as caught:
        rx.fit_trajectory(_series(), "phases.0.atoms.O1.biso", "a0 + k*x", two)
    assert "did you mean" not in str(caught.value)  # not another quantity's path


def test_too_few_points_names_the_reasons_that_applied():
    series = _series(VALUES[:3], ESDS[:3], TEMPS[:3])
    series.entries[1].parameters[0].value = float("nan")
    series.entries[2].parameters[0].stderr = None
    with pytest.raises(ValueError, match=r"1 usable point.*2 left out \(no_esd, no_value\)"):
        rx.fit_trajectory(series, PATH, "a0 + k*x", {"a0": _free(4.0), "k": _free(0.0)})


def _line(series):
    return rx.fit_trajectory(series, PATH, "a0 + k*(x - 600)",
                             {"a0": _free(4.16), "k": _free(0.0)})


def test_a_pattern_the_chain_stepped_over_is_left_out_with_its_own_reason():
    """A blank frame converges with no error, and the chain carries nothing on
    from it (``SeriesEntry.carried``).  It did not fail, so it is not called
    quarantined.  A document written before the field keeps every point."""
    series = _series(status={5: "diverged"})
    series.entries[3].carried = False
    series.entries[5].carried = False
    fit = _line(series)
    assert [(s.position, s.reason) for s in fit.skipped] == [
        (3, "background_only"), (5, "quarantined")]
    assert fit.positions == [0, 1, 2, 4, 6]
    assert _line(_series()).skipped == []


def _qpa_series(unmeasured: dict[int, list[str]], *, blank: int | None = None):
    series = _series()
    for k, entry in enumerate(series.entries):
        entry.qpa = QuantitativePhaseAnalysis(
            phases=[PhaseQuantity(name="A", weight_fraction=0.5 + 0.01 * k,
                                  weight_fraction_stderr=0.002, scale=1e-4,
                                  cell_mass=1.0, cell_volume=1.0, zmv=1.0)],
            unmeasured_phases=unmeasured.get(k, []))
        if k == blank:
            entry.carried = False
    return series


def test_a_fraction_fitted_over_a_changing_basis_says_so():
    def fit(series, path="qpa.A"):
        return rx.fit_trajectory(series, path, "c0 + k*x",
                                 {"c0": _free(50.0), "k": _free(0.0)})

    mixed = fit(_qpa_series({2: ["B"]}))
    assert mixed.basis_changes is True
    assert "different sets of phases" in str(mixed)
    one = fit(_qpa_series({}))
    assert one.basis_changes is False
    assert "different sets of phases" not in str(one)
    # only the fitted points count: a skipped one can carry the odd basis
    assert fit(_qpa_series({2: ["B"]}, blank=2)).basis_changes is False
    # a path that is no fraction has no basis to compare
    assert fit(_qpa_series({2: ["B"]}), PATH).basis_changes is None


def test_a_point_from_a_fit_that_stopped_at_its_limit_is_named():
    fit = _line(_series(status={2: "max_iter"}))
    assert fit.status == ["converged"] * 2 + ["max_iter"] + ["converged"] * 4
    assert fit.skipped == [] and fit.n_points == 7
    assert "1 of the points fitted is from a fit that did not converge" in str(fit)
    assert "did not converge" not in str(_line(_series()))
    back = TrajectoryFit.model_validate_json(fit.model_dump_json())
    assert back.status == fit.status


def test_the_docstring_names_the_errors_an_unfitted_path_raises():
    """A misspelt path raises ``KeyError``; a fraction of no phase, and a
    parameter no pattern refined, raise ``ValueError`` (the two tests above)."""
    doc = " ".join(rx.fit_trajectory.__doc__.split())
    assert ("A ``qpa.<phase>`` or ``magnetic.<site>`` that names none, and a "
            "parameter no pattern refined, raise ``ValueError``") in doc


def test_a_moment_site_that_does_not_exist_raises_valueerror():
    with pytest.raises(ValueError, match="magnetic site 'Fe9'"):
        rx.fit_trajectory(_series(), "magnetic.Fe9", "a0 + k*x",
                          {"a0": _free(1.0), "k": _free(0.0)})


def test_a_flat_start_is_not_called_a_fit_that_cannot_move_it():
    """``T0`` moves once ``A`` does, so only the start has no slope."""
    with pytest.raises(ValueError, match="does not change with 'T0' at its start") as e:
        rx.fit_trajectory(_series(), PATH, "a0 + A*exp(-x/T0)",
                          {"a0": _free(4.16), "A": _free(0.0), "T0": _free(300.0)})
    assert "cannot move it" not in str(e.value)
