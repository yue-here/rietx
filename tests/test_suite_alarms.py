"""The acceptance suites' diagnostics, pinned as alarm-management counts (WP-2037).

``tests/suite_alarms.py`` fits each standard of ``rietx.viz.compare.STANDARDS``
under its own protocol and reduces the fits through ``rx.diagnostics_summary``:
per standard, the codes that fired and their raised levels; over all of them,
each code's count of standards fired on and the warning rows a fit carries per
purpose.  ``tests/data/suite_alarms.json`` pins those numbers, so a change that
moves them is seen.

**The pin is a prompt, never a verdict.**  The standards are rietx's own data,
so a code firing on every standard may mean every standard has the fault.  A
high rate sends that code to the mechanical ground's test, a known truth where
it must fire and one where it must not.  It re-levels nothing by itself: a
rule whose only evidence is rietx's own test data is overfit in prose form
(DESIGN.md § Rules 3).  A mismatch is read, explained, and re-pinned with
``python -m tests.suite_alarms --write``.
"""

from __future__ import annotations

import itertools

import numpy as np
import pytest

from rietx.help import DIAGNOSTIC_HELP
from rietx.schemas.results import _NAMED_PURPOSES
from rietx.viz.compare import STANDARD_BY_KEY
from tests import suite_alarms

FLAT_TRIPLE = suite_alarms.FLAT_TRIPLE


def test_the_pin_parses_and_names_only_live_codes_standards_and_purposes():
    pin = suite_alarms.load_pin()
    assert suite_alarms.REPIN in pin["comment"]
    assert set(pin["standards"]) <= set(STANDARD_BY_KEY), sorted(pin["standards"])
    codes = set(pin["n_results"]) | {c for fired in pin["standards"].values() for c in fired}
    assert codes, "the pin names no code: re-pin it"
    assert codes <= set(DIAGNOSTIC_HELP), sorted(codes - set(DIAGNOSTIC_HELP))
    assert all(set(levels.split(", ")) <= {"error", "warning", "info"}
               for fired in pin["standards"].values() for levels in fired.values())
    assert tuple(pin["warnings_per_result"]) == _NAMED_PURPOSES
    # each standard a code fired on is counted once in the aggregate
    for code, n in pin["n_results"].items():
        assert n == sum(code in fired for fired in pin["standards"].values()), code


def test_the_instrument_width_code_is_pinned_on_exactly_the_standards_whose_plan_frees_a_pair():
    """WP-2225: ``INSTRUMENT_WIDTH_HELD`` reads ``StageResult.width_twins_held``
    exactly, so among the eight standards it fires on the four whose QPA plan
    frees an instrument width beside a specimen width of its shape, and on none of the
    others.  The slow row below holds the measurement to this pin."""
    pin = suite_alarms.load_pin()
    fired = {key for key, codes in pin["standards"].items() if "INSTRUMENT_WIDTH_HELD" in codes}
    assert fired == {"zincite", "fluorite", "corundum", "brucite"}, sorted(fired)
    assert {pin["standards"][key]["INSTRUMENT_WIDTH_HELD"] for key in fired} == {"warning"}
    assert len(pin["standards"]) == 8


def test_the_differences_name_the_code_and_the_standard_it_moved_on():
    pin = {"standards": {"fap": {"FLOOR_HIT": "warning"}},
           "n_results": {"FLOOR_HIT": 1}, "warnings_per_result": {"qpa": 1.0}}
    moved = {"standards": {"fap": {"FLOOR_HIT": "info", "BOUND_HIT": "error"}},
             "n_results": {"FLOOR_HIT": 1, "BOUND_HIT": 1},
             "warnings_per_result": {"qpa": 0.0}}
    assert suite_alarms.differences(pin, pin) == []
    assert suite_alarms.differences(pin, moved) == [
        "fap: BOUND_HIT absent -> error",
        "fap: FLOOR_HIT warning -> info",
        "all standards: BOUND_HIT fired on 0 -> 1",
        "all standards: warnings per result under qpa 1.0 -> 0.0",
    ]


def test_only_the_findings_rounding_decides_leave_the_table():
    """WP-2036: the floor and discarded-direction findings on the flat width
    triple depend on a 1e-14 nudge to the start, on fluorite and (since
    WP-2314) on zincite, so the pin leaves them out.  The same codes
    elsewhere, and other codes on the triple, stay in."""
    from types import SimpleNamespace

    from rietx.schemas.common import Diagnostic

    def diag(code, *where):
        return Diagnostic(level="warning", code=code, message=code, where=list(where))

    size, strain, w = FLAT_TRIPLE
    fluorite = [diag("FLOOR_HIT", strain), diag("COVARIANCE_DIRECTION_DISCARDED", size, strain, w),
                diag("FLOOR_HIT", "phases.0.atoms.La.biso"), diag("HIGH_CORRELATION", size, w)]
    zincite = [diag("FLOOR_HIT", strain), diag("COVARIANCE_DIRECTION_DISCARDED", size, strain, w),
               diag("FLAT_DIRECTION", size, w)]
    corundum = [diag("FLOOR_HIT", strain)]
    table = suite_alarms.firing_table({key: SimpleNamespace(diagnostics=d) for key, d in
                                       (("fluorite", fluorite), ("zincite", zincite),
                                        ("corundum", corundum))})
    assert table["standards"] == {
        "fluorite": {"FLOOR_HIT": "warning", "HIGH_CORRELATION": "warning"},
        "zincite": {"FLAT_DIRECTION": "warning"},
        "corundum": {"FLOOR_HIT": "warning"},
    }
    assert table["n_results"]["FLOOR_HIT"] == 2
    assert set(suite_alarms.ROUNDING) <= set(STANDARD_BY_KEY)


@pytest.mark.slow
@pytest.mark.xdist_group("brucite-nudge")
def test_brucites_correlation_findings_do_not_move_under_a_rounding_nudge():
    """WP-2050: a 1e-14 nudge to the start scale moved brucite between 35 and
    42 warnings, every extra one a ρ against its unresolved Gaussian-size,
    Gaussian-strain and W direction.  The guard now reads those ρ as not
    determined, so the findings are the same at every nudge."""
    import rietx as rx
    from rietx.viz import compare

    standard = STANDARD_BY_KEY["brucite"]
    if not standard.available(compare.default_data_dir()):
        pytest.skip("brucite's files are not here")
    seen = []
    for k in (0, 4, -4):  # +4 gave 42 warnings before WP-2050, -4 gave 35
        inputs = standard.build(compare.default_data_dir())
        inputs.structure.phases[0].scale.value *= 1 + k * 1e-14
        fit = rx.Refinement(inputs.structure, inputs.instrument, history=False).fit(
            inputs.data, plan=inputs.plan, telemetry=False,
            two_theta_limits=inputs.two_theta_limits)
        seen.append(sorted((d.code, tuple(d.where)) for d in fit.diagnostics
                           if d.level == "warning"))
    assert seen[0] == seen[1] == seen[2]


@pytest.mark.slow
@pytest.mark.xdist_group("brucite-nudge")
def test_a_pawley_fits_correlations_do_not_move_with_rounding():
    """WP-1990: the same flat width triple under Pawley, from two starts 1e-13
    apart in the cell.  The solver's own ρ of the Gaussian strain against
    ``lor_size`` read −0.61 and −0.48 from these two (0.28 from a third,
    Windows x86-64, 2026-12-28).  It is ``None`` here, and every pair that
    keeps a number keeps it: to 3.3e-4 over the three starts.  The zero shift
    and the sample displacement stay a reported pair."""
    import rietx as rx
    from rietx.viz import compare

    standard = STANDARD_BY_KEY["brucite"]
    if not standard.available(compare.default_data_dir()):
        pytest.skip("brucite's files are not here")
    matrices = []
    for nudge in (0.0, 1e-13):
        inputs = standard.build(compare.default_data_dir())
        inputs.structure.phases[0].cell.a.value *= 1 + nudge
        result = rx.Refinement(inputs.structure, inputs.instrument, history=False).fit(
            inputs.data, mode="pawley", plan=inputs.plan, telemetry=False,
            two_theta_limits=inputs.two_theta_limits)
        corr = result.identifiability.correlation
        others = [p for p in corr.paths if p not in FLAT_TRIPLE]
        assert len(others) > 10
        assert all(corr.rho(m, p) is None for m in FLAT_TRIPLE for p in others)
        matrices.append(np.array([[corr.rho(a, b) for b in others] for a in others],
                                 dtype=float))
        pair = ["instrument.zero_shift", "instrument.geometry.sample_displacement"]
        assert pair in [d.where for d in result.diagnostics if d.code == "HIGH_CORRELATION"]
    assert np.abs(matrices[0] - matrices[1]).max() < 0.01


@pytest.mark.slow
@pytest.mark.xdist_group("brucite-nudge")
@pytest.mark.parametrize("layout", ["dense", "blocked"])
def test_a_joint_fit_carries_no_number_for_a_pair_the_data_do_not_determine(layout):
    """WP-1990 on #1475: the joint result's correlation matrix is resolved as
    a single fit's is (WP-2050).  Brucite's pattern fitted twice, each copy on
    its own instrument, keeps the flat Gaussian-size, Gaussian-strain and W
    direction, now with both histograms' W.  Before the fix the joint result
    stored all 124 pairs of those four against the other 31 free columns as
    numbers (±0.0106 against the cell); each is ``None`` here, in either
    layout of the joint Jacobian."""
    import copy

    from rietx import JointRefinement
    from rietx.optimize import blocked
    from rietx.viz import compare

    standard = STANDARD_BY_KEY["brucite"]
    if not standard.available(compare.default_data_dir()):
        pytest.skip("brucite's files are not here")
    inputs = standard.build(compare.default_data_dir())
    was = blocked.set_layout(layout)
    try:
        result = JointRefinement(
            inputs.structure, [inputs.instrument, copy.deepcopy(inputs.instrument)]
        ).fit([inputs.data, copy.deepcopy(inputs.data)], plan=inputs.plan,
              two_theta_limits=inputs.two_theta_limits, telemetry=False)
    finally:
        blocked.set_layout(was)
    corr = result.identifiability.correlation
    size, strain, w = FLAT_TRIPLE
    members = {size, strain, f"pattern.0.{w}", f"pattern.1.{w}"}
    assert members <= set(corr.paths), sorted(corr.paths)
    others = [p for p in corr.paths if p not in members]
    assert len(others) > 1
    assert all(corr.rho(m, p) is None for m in members for p in others)
    # the resolved pairs stay numbers, and each HIGH_CORRELATION row quotes
    # its strongest pair's entry, never a blank one, except where the
    # covariance discarded the flat direction and its members have no esd
    assert all(corr.rho(a, b) is not None for a in others for b in others)
    high = [d for d in result.diagnostics if d.code == "HIGH_CORRELATION"]
    assert high
    no_esd = {p.path for p in result.parameters if p.stderr is None}
    for d in high:
        if no_esd & set(d.where):
            continue
        rho = [corr.rho(a, b) for a, b in itertools.combinations(d.where, 2)]
        assert max(rho, key=abs) == pytest.approx(d.value, abs=1e-12), d.where
    # a view's block keeps the blanks, under its own spelling
    view = result.for_pattern(1).identifiability.correlation
    assert view.rho(w, "phases.0.cell.a") is None


@pytest.mark.slow
@pytest.mark.xdist_group("brucite-nudge")
@pytest.mark.parametrize("key", [
    "brucite", "corundum", "fluorite",
    # not strict: no Linux run has read this protocol, and the row must not
    # turn the nightly red on a reading whose fix is WP-1990's open task
    pytest.param("zincite", marks=pytest.mark.xfail(
        raises=AssertionError,
        reason="W's difference step is too wide for one reflection (WP-1990)"))])
def test_the_closing_stage_names_the_flat_width_triple_unresolved(key, monkeypatch):
    """WP-2050, ruled 2026-11-01: no message says which correlations the guard
    withheld, so this is the developer's signal.  At each round-robin
    standard's closing stage ``resolved_correlation`` names the triple, whose
    eigenvalue sits at 0.001-0.37x the cut on brucite, corundum and fluorite
    (macOS arm64, 2026-11-23), and on brucite leaves the zero-shift
    and sample-displacement pair resolved (>= 31x the cut).

    Zincite is expected to fail: at its closing stage the triple's eigenvalue
    reads 105x the cut, against 0.07-0.14x at its declared stages (macOS
    arm64, 2026-11-23), so the cut's premise fails there.  W's column is off by
    7e-5: its difference step is wide against one reflection's Gaussian
    variance (WP-1990)."""
    import sys

    import rietx as rx
    from rietx.optimize.least_squares import covariance_jacobian
    from rietx.optimize.statistics import resolved_correlation
    from rietx.viz import compare

    standard = STANDARD_BY_KEY[key]
    if not standard.available(compare.default_data_dir()):
        pytest.skip(f"{key}'s files are not here")
    refine = sys.modules["rietx.refine"]
    closing = []

    def guard(table, outcome, *args, **kwargs):
        if kwargs.get("scan_exchangeability"):  # the plan's last stage
            closing.append((list(table.free_paths), outcome))
        return check_guards(table, outcome, *args, **kwargs)

    check_guards = refine.check_guards
    monkeypatch.setattr(refine, "check_guards", guard)
    inputs = standard.build(compare.default_data_dir())
    result = rx.Refinement(inputs.structure, inputs.instrument, history=False).fit(
        inputs.data, plan=inputs.plan, telemetry=False,
        two_theta_limits=inputs.two_theta_limits)
    from rietx.viz.plots import plot_result
    suite_alarms.OUTPUT.mkdir(exist_ok=True)
    plot_result(result, path=str(suite_alarms.OUTPUT / f"wp2050_closing_{key}.png"))
    free, outcome = closing[0]
    _, unresolved = resolved_correlation(outcome.correlation,
                                         covariance_jacobian(outcome, free))
    named = {p for p, u in zip(free, unresolved, strict=True) if u}
    assert set(FLAT_TRIPLE) <= named, sorted(named)
    if key == "brucite":
        pair = {"instrument.zero_shift", "instrument.geometry.sample_displacement"}
        assert pair <= set(free) and not pair & named, sorted(named)


@pytest.mark.slow
@pytest.mark.xdist_group("suite-alarms")
def test_the_standards_fire_what_the_pin_says():
    missing = suite_alarms.unavailable()
    if missing:
        pytest.skip(f"standards without their files: {missing}")
    measured = suite_alarms.firing_table(suite_alarms.collect())
    moved = suite_alarms.differences(suite_alarms.load_pin(), measured)
    assert not moved, (
        "the acceptance standards' diagnostics moved; read each change, say why in "
        f"the WP, then re-pin with {suite_alarms.REPIN}:\n  " + "\n  ".join(moved))
