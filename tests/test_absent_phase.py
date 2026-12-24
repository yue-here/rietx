"""WP-1110 item 13 — a phase the data cannot see, and what it does to a fit.

Two mechanisms for one failure, and neither substitutes for the other:

* ``params.vector.cell_window`` bounds the **symptom**.  A phase at zero scale
  contributes a flat direction, the trust region wanders along it, and the cell
  leaves the physical range entirely — silently, because a parameter that does
  not affect the calculated pattern does not affect Rwp either.
* ``refine._phase_support_diagnostics`` names the **cause**.  A windowed cell
  re-anchors at every stage, so it walks quietly rather than loudly and
  ``BOUND_HIT`` need never fire; without this the caller is left inferring an
  absent phase from a ρ≈1 correlation between its cell and its scale.

The episode behind both: two agents independently drove a real phase's cell to
a ≈ 39 293 Å and a ≈ 40 000 Å on a 68-pattern in-situ series, and the run died
hundreds of stages later inside ``generate_reflections``.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import Instrument, Refinement
from rietx.params.vector import (
    CELL_MIN_LENGTH_A,
    CELL_WINDOW_ANGLE_DEG,
    CELL_WINDOW_FRACTION,
    CELL_WINDOW_PAD_A,
    ParameterTable,
    cell_window,
)
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.structure import Structure
from tests.test_refine_synthetic import TRUE_A, synthesize
from tests.test_result_rows import _bound_hit_paths
from tests.test_schemas import make_lab6

pytestmark = pytest.mark.xdist_group("absent-phase")

OUT = __import__("pathlib").Path(__file__).parent / "output"


# ----------------------------------------------------------------------
# the window itself
# ----------------------------------------------------------------------
def test_the_window_is_relative_to_the_value_it_is_anchored_on():
    """±5 % + 0.05 Å either side of where the stage starts."""
    lo, hi = cell_window("a", 10.0, -np.inf, np.inf)
    assert (lo, hi) == pytest.approx((10.0 * 0.95 - 0.05, 10.0 * 1.05 + 0.05))
    # the fractional part scales with the cell; the pad does not, which is what
    # keeps a short cell from being held tighter than a long one in absolute Å
    lo2, hi2 = cell_window("a", 20.0, -np.inf, np.inf)
    assert (hi - lo) == pytest.approx(2 * (CELL_WINDOW_FRACTION * 10.0
                                           + CELL_WINDOW_PAD_A))
    assert (hi2 - lo2) == pytest.approx(2 * (CELL_WINDOW_FRACTION * 20.0
                                             + CELL_WINDOW_PAD_A))


def test_a_finite_stored_bound_is_the_callers_claim_and_is_kept_per_side():
    """TOPAS's rule: user limits override the defaults.

    Per **side**, because the two sides are separate claims — the failure this
    exists for is unbounded-above, and a caller who set only a floor has said
    nothing about a ceiling.
    """
    lo, hi = cell_window("a", 10.0, 0.1, np.inf)
    assert lo == 0.1                      # kept: the caller said so
    assert hi == pytest.approx(10.55)     # filled: nobody said anything

    lo, hi = cell_window("a", 10.0, -np.inf, 12.0)
    assert lo == pytest.approx(9.45)
    assert hi == 12.0

    # both claimed → wholly untouched
    assert cell_window("a", 10.0, 1.0, 99.0) == (1.0, 99.0)


def test_the_floor_is_absolute_and_never_excludes_where_the_cell_already_is():
    """A short cell gets the floor; an impossibly short one is not raised on.

    ``ParameterTable`` has no diagnostics channel, so a cell below the floor is
    a model to refuse where a message can be attached — not a bound to raise on
    here.  Proposing ``lo > value`` would make ``least_squares`` reject x0.
    """
    # 0.95·2.0 − 0.05 = 1.85 clears the floor, so the fraction still governs
    assert cell_window("a", 2.0, -np.inf, np.inf)[0] == pytest.approx(1.85)
    # 0.95·1.6 − 0.05 = 1.47 does not, so the floor takes over
    lo, _ = cell_window("a", 1.6, -np.inf, np.inf)
    assert lo == CELL_MIN_LENGTH_A
    lo, hi = cell_window("a", 0.8, -np.inf, np.inf)
    assert lo <= 0.8 <= hi, "the window must always contain the current value"


def test_angles_get_a_degree_window_clipped_inside_the_degenerate_ends():
    lo, hi = cell_window("beta", 93.2, -np.inf, np.inf)
    assert (lo, hi) == pytest.approx((93.2 - CELL_WINDOW_ANGLE_DEG,
                                      93.2 + CELL_WINDOW_ANGLE_DEG))
    # the metric tensor is singular at 0° and 180°, so the window stops short
    lo, hi = cell_window("gamma", 179.5, -np.inf, np.inf)
    assert hi < 180.0 and lo <= 179.5 <= hi


def test_a_value_no_cell_can_take_is_refused_by_name():
    """Not a short cell — not a cell.  WP-1130's bug.

    The clamp above keeps a *positive* short length (it is a model to refuse
    where there is a diagnostics channel).  At ``value <= -pad/f`` it instead
    snaps both ends of the window onto ``value``, and the degenerate pair goes
    to ``least_squares``, which raises "Each lower bound must be strictly less
    than each upper bound" — naming no parameter and nothing about cells.  A
    trigonal ``a`` reached −42.7 Å that way.
    """
    for name, value in [("a", -5.0), ("b", -42.7), ("c", 0.0)]:
        with pytest.raises(ValueError, match=r"phases\.1\.cell\." + name):
            cell_window(name, value, -np.inf, np.inf,
                        path=f"phases.1.cell.{name}")
    for name, value in [("alpha", 0.0), ("beta", 180.0), ("gamma", -1.0)]:
        with pytest.raises(ValueError, match="not a cell angle"):
            cell_window(name, value, -np.inf, np.inf,
                        path=f"phases.1.cell.{name}")

    # without a path it still says which parameter, since that is all it has
    with pytest.raises(ValueError, match="cell parameter 'a'"):
        cell_window("a", -5.0, -np.inf, np.inf)


def test_the_window_is_never_degenerate():
    """The postcondition, over every value the function accepts.

    ``lo == hi`` is the shape the caller cannot handle: it is passed straight
    to the solver's ``bounds``.  Sweeping both branches is cheap and is what
    would have caught this, since the failing value was outside the range
    anyone thought to write a case for.
    """
    for value in [1e-12, 1e-6, 0.8, 1.5, 2.0, 5.4312, 10.0, 42.7, 1e3, 1e6]:
        lo, hi = cell_window("a", value, -np.inf, np.inf)
        assert lo < hi and lo <= value <= hi
    for value in [1e-9, 0.5, 1.0, 60.0, 90.0, 120.0, 179.0, 179.999]:
        lo, hi = cell_window("beta", value, -np.inf, np.inf)
        assert lo < hi and lo <= value <= hi


def _lab6_table():
    s = make_lab6()
    s.phases[0].cell.a.vary = True
    return s, ParameterTable(s, Instrument.debye_scherrer(wavelength=1.5406))


def test_the_window_reaches_the_solver_and_not_the_parameter_surface():
    """The distinction the placement rests on.

    A window is a bound for the stage about to run, not a fact about the stored
    parameter — ``ParameterRow`` and the ``.rxt`` document both tell a reader
    that bounds come from the schema, so a window surfaced there would read as
    a claim the caller never made.
    """
    _, table = _lab6_table()
    table.freeze_cell_windows({0})

    entry = next(e for e in table.entries if e.path == "phases.0.cell.a")
    assert (entry.lo, entry.hi) == (-np.inf, np.inf), "the entry keeps the schema's bounds"

    lo, hi = table.bounds()
    i = table.free_paths.index("phases.0.cell.a")
    v = entry.value
    assert lo[i] == pytest.approx(v * (1 - CELL_WINDOW_FRACTION) - CELL_WINDOW_PAD_A)
    assert hi[i] == pytest.approx(v * (1 + CELL_WINDOW_FRACTION) + CELL_WINDOW_PAD_A)


def test_a_table_that_was_asked_nothing_windows_nothing():
    """``None`` is *no claim made*, and an empty set is the claim that no phase
    needs one — the ``moving_paths`` convention, one rank over."""
    _, table = _lab6_table()
    i = table.free_paths.index("phases.0.cell.a")

    for claim in (None, set()):
        table.freeze_cell_windows(claim)
        lo, hi = table.bounds()
        assert (lo[i], hi[i]) == (-np.inf, np.inf), f"claim={claim!r}"


def test_the_window_is_spent_only_on_the_phases_named():
    """Not free, so not universal.

    TRF derives its per-coordinate trust-region scale from the distance to the
    bounds, so a window changes the *step* taken in a cell even where the bound
    is never reached. Measured on the chained IUCr ``cpd-1c``, whose cell
    finishes 0.24 Å inside a ±5 % window and never touches it: windowing every
    phase took the collapsed warm refit from 82 iterations to its 400-iteration
    budget and left it at Rwp 0.1501 against 0.1079 — just inside the reseed
    fence, so the pattern was accepted rather than rescued. That is why the
    window is restricted rather than applied to everything.
    """
    s = make_lab6()
    s2 = make_lab6()
    s2.phases[0].name = "second"
    for n in "abc":
        getattr(s2.phases[0].cell, n).value = 5.2
    both = Structure(phases=[s.phases[0], s2.phases[0]])
    for ph in both.phases:
        ph.cell.a.vary = True
    table = ParameterTable(both, Instrument.debye_scherrer(wavelength=1.5406))
    table.freeze_cell_windows({1})

    lo, hi = table.bounds()
    healthy = table.free_paths.index("phases.0.cell.a")
    absent = table.free_paths.index("phases.1.cell.a")
    assert (lo[healthy], hi[healthy]) == (-np.inf, np.inf)
    assert np.isfinite(lo[absent]) and np.isfinite(hi[absent])


def test_the_bound_and_the_diagnostic_read_one_measurement():
    """One authority projected twice, never two opinions (WP-1076's rule).

    A second measurement here would pass its own test and still let the solver
    bound a phase the report calls visible.
    """
    from rietx.model.forward import PHASE_SUPPORT_SIGMA, compile_model
    from rietx.optimize.least_squares import _freeze_cell_windows

    structure, ins = _absent_phase_inputs()
    pattern = synthesize()
    model = compile_model(structure, ins, pattern, mode="rietveld")
    table = ParameterTable(structure, ins)
    table.set_vary(["phases.*.cell.a"], True)

    support = model.phase_support(table.decode(table.x0()))
    _freeze_cell_windows(model, table)
    assert table._cell_window_phases == {
        ip for ip, v in enumerate(support) if v < PHASE_SUPPORT_SIGMA}
    assert table._cell_window_phases == {1}, "only the absent phase"


# ----------------------------------------------------------------------
# the failure it exists for
# ----------------------------------------------------------------------
def _absent_phase_inputs():
    """LaB₆ that is really there, plus a copy of it that is not."""
    s1 = make_lab6()
    for n in "abc":
        getattr(s1.phases[0].cell, n).value = 4.1606
    s1.phases[0].scale.value = 5e-4 * 1.8

    s2 = make_lab6()
    absent = s2.phases[0]
    absent.name = "absent"
    for n in "abc":
        getattr(absent.cell, n).value = 5.2
    absent.scale.value = 1e-9

    ins = Instrument.debye_scherrer(wavelength=0.4139)
    ins.background = BackgroundChebyshev.with_terms(3)
    return Structure(phases=[s1.phases[0], absent]), ins


@pytest.fixture(scope="module")
def absent_phase_fit():
    structure, ins = _absent_phase_inputs()
    ref = Refinement(structure, ins, history=False)
    return ref, ref.fit(synthesize(), plan="mccusker_default")


def test_the_absent_phases_cell_stays_in_the_physical_range(absent_phase_fit):
    """Unbounded this walked 5.2 → 25.6 Å and still reported ``converged``.

    The bar is deliberately far looser than the measured result: the assertion
    is "did not leave the physical range", not a pin on the trajectory, which
    is a flat direction and therefore not reproducible to many figures.
    """
    ref, _ = absent_phase_fit
    a = ref.structure.phases[1].cell.a.value
    assert 4.0 < a < 7.0, f"absent phase cell ran to a = {a:.4g} Å"


def test_the_phase_that_is_really_there_is_untouched_by_the_window(absent_phase_fit):
    """The window must cost an honest phase nothing.

    Measured across 51 stage transitions of the 11-BM NAC and SRM 660c
    protocols the widest honest single-stage cell move was 2.8e-4 relative —
    two orders inside the window — so it is never reached by a fit that is
    working.
    """
    ref, result = absent_phase_fit
    assert result.statistics.rwp < 0.05
    a = ref.structure.phases[0].cell.a.value
    assert a == pytest.approx(TRUE_A, abs=2e-4), f"LaB6 a = {a}"


def test_the_diagnostic_names_the_cause_not_the_correlation(absent_phase_fit):
    """``HIGH_CORRELATION`` reports ρ≈1 between the cell and the scale.

    That is the symptom.  ``PHASE_UNCONSTRAINED`` says which phase the data
    cannot see and which of its parameters were refined against it anyway.
    """
    _, result = absent_phase_fit
    fired = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert len(fired) == 1, [d.code for d in result.diagnostics]
    finding = fired[0]
    assert finding.value < 1.0
    assert "absent" in finding.message
    # it carries the paths whose values are not measurements
    assert all(p.startswith("phases.1.") for p in finding.where)
    # the scale is how a phase legitimately climbs out of the noise, so it is
    # named only as the floor it stopped on: the FLOOR_HIT this finding
    # absorbed, which its row's ``at_bound`` projects
    assert ("phases.1.scale" in finding.where) \
        == (_row(result, "phases.1.scale").at_bound is True)
    assert any(".cell." in p for p in finding.where)


def test_a_trace_phase_that_is_really_there_does_not_fire_it(absent_phase_fit):
    """The false-positive side, on the same fit.

    Measured on the 11-BM NAC protocol, whose CaF₂ impurity is a genuine minor
    phase: 185σ of support there against a *noise-level* absent phase here.
    The claim is that ordering, and it is asserted as one — against this run's
    own ``support[0]``, never against a remembered figure.

    **The absent phase's support is the landing point of a flat direction and
    cannot be pinned to a number** (WP-1129); the cell assertion above already
    says so about the same fit's other coordinate. The phase reaches the
    pattern only through ``scale × |F|² × profile``, and its scale converges to
    *a* zero, not to *the* zero: measured 1.6e-14 under the shipped schedule
    and 7.1e-09 under ``intermediate_ftol=None``, one macOS box, one commit.
    The support that follows spans **six orders** across settings and
    platforms — 9.1e-07 and 0.548 here, 0.088 on WP-1110's machine, 1.64 on a
    Windows CI worker, which is what a fixed ``< 1.0`` bound turned into a red
    nightly. Every one of those is noise beside the ~386σ the real phase
    carries, which is the only thing the fit actually determines.
    """
    ref, _ = absent_phase_fit
    from rietx.model.forward import compile_model

    model = compile_model(ref.structure, ref.instrument, synthesize(),
                          mode="rietveld")
    table = ParameterTable(ref.structure, ref.instrument)
    values = table.decode(table.x0())
    support = [float(np.max(np.asarray(model.phase_component(ip, values))
                            / model.sigma))
               for ip in range(len(ref.structure.phases))]
    assert support[0] > 10.0, \
        f"the real phase is far above the noise: {support[0]:.3g}σ"
    assert support[1] < support[0] / 20.0, (
        f"the absent one is not far below it: {support[1]:.3g}σ against the "
        f"real phase's {support[0]:.3g}σ — a ratio of "
        f"{support[0] / max(support[1], 1e-300):.3g}, and the bar is 20")


@pytest.mark.slow
def test_the_absent_phase_fit_is_drawn_for_inspection(absent_phase_fit):
    """Rwp hides locally-bad fits; the picture is the check that does not."""
    from rietx.viz.plots import plot_result

    _, result = absent_phase_fit
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "absent_phase.png"))
    import matplotlib.pyplot as plt

    plt.close("all")
    assert (OUT / "absent_phase.png").exists()


# ----------------------------------------------------------------------
# the same finding, read across a series (item 8)
# ----------------------------------------------------------------------
def _series_with(n: int, fired_in: int, *, code: str = "BOUND_HIT",
                 path: str = "phases.3.cell.c", level: str = "warning"):
    """``fired_in`` of ``n`` patterns carry ``code`` on ``path``."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult

    return SeriesResult(entries=[
        SeriesEntry(index=i, label=f"p{i}", diagnostics=(
            [Diagnostic(level=level, code=code, where=[path], message="…")]
            if i < fired_in else []))
        for i in range(n)])


def test_a_finding_across_a_series_is_counted_once_with_its_count():
    """The sentence no per-pattern diagnostic can produce.

    The trigger episode's own numbers: ``phases.3.cell.c`` pinned in 42 of 68
    patterns, said 425 times per-pattern and never once as "42 of 68".
    """
    from rietx.sequential import _code_counts

    out = _code_counts(_series_with(68, 42))
    assert [(c.code, c.path, c.count, c.n_patterns, c.level) for c in out] == [
        ("BOUND_HIT", "phases.3.cell.c", 42, 68, "warning")]


def test_every_count_is_a_row_with_no_threshold():
    """WP-2003 C6, ruled by the maintainer 2026-11-03: the half cut and the
    five-pattern minimum went with ``SEQUENTIAL_PERSISTENT_FINDING``, so a
    code on one pattern of a long series and on every pattern of a short one
    are each a row."""
    from rietx.sequential import _code_counts

    assert [c.count for c in _code_counts(_series_with(68, 1))] == [1]
    assert [c.count for c in _code_counts(_series_with(68, 34))] == [34]
    assert [(c.count, c.n_patterns) for c in _code_counts(_series_with(2, 2))] == [(2, 2)]
    assert _code_counts(_series_with(5, 0)) == []


def test_the_rows_are_largest_count_first():
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    entries = [SeriesEntry(index=i, label=f"p{i}", diagnostics=[
        Diagnostic(level="warning", code="BOUND_HIT", where=["phases.0.cell.a"],
                   message="…"),
        *([Diagnostic(level="info", code="DISPERSION_NEGLECTED", message="…")]
          if i < 9 else [])]) for i in range(3, 13)]
    # one code with no `where`: its path is None, never ""
    out = _code_counts(SeriesResult(entries=entries))
    assert [(c.code, c.path, c.count) for c in out] == [
        ("BOUND_HIT", "phases.0.cell.a", 10), ("DISPERSION_NEGLECTED", None, 6)]


def test_it_counts_whatever_fired_rather_than_a_list_of_codes():
    """Diagnostic codes are an open vocabulary (root CLAUDE.md).

    A new code must be counted on the day it lands, with no edit here — so
    this asserts the *mechanism* is code-agnostic, using one that did not exist
    when the aggregation was written.
    """
    from rietx.sequential import _code_counts

    out = _code_counts(
        _series_with(10, 9, code="PHASE_UNCONSTRAINED", path="phases.3.cell.a"))
    assert [c.code for c in out] == ["PHASE_UNCONSTRAINED"]


def test_the_count_carries_the_worst_level_and_promotes_nothing():
    """It travels in both directions.

    Up, because a count must not report an error as a warning. Down, because
    a deliberate `dispersion=None` fires an **info** `DISPERSION_NEGLECTED` on
    every pattern of a series — "68 of 68" is worth saying, and calling a
    declared choice a warning is not.
    """
    from rietx.sequential import _code_counts

    assert _code_counts(_series_with(10, 9, level="error"))[0].level == "error"
    assert _code_counts(
        _series_with(10, 10, code="DISPERSION_NEGLECTED",
                     level="info"))[0].level == "info"


def test_a_finding_about_how_a_pattern_was_measured_is_never_counted():
    """``STAGE_WINDOWS_STALE`` (WP-2047) on every pattern is a chain whose every
    last stage outgrew its windows, not a model that is wrong, so it gains no
    count — while a model-level code beside it still does."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import NOT_A_SERIES_FINDING, _code_counts

    assert "STAGE_WINDOWS_STALE" in NOT_A_SERIES_FINDING
    assert _code_counts(
        _series_with(10, 10, code="STAGE_WINDOWS_STALE", path="",
                     level="warning")) == []
    entries = [SeriesEntry(index=i, label=f"p{i}", diagnostics=[
        Diagnostic(level="warning", code="STAGE_WINDOWS_STALE", message="…",
                   value=2e-3),
        Diagnostic(level="warning", code="BOUND_HIT",
                   where=["phases.0.cell.a"], message="…")])
        for i in range(10)]
    out = _code_counts(SeriesResult(entries=entries))
    assert [c.code for c in out] == ["BOUND_HIT"]


def test_a_code_placed_in_its_pattern_is_one_row_over_the_series(tmp_path):
    """WP-2003, from WP-2373: four background-subtracted exports go below zero
    at different 2θ, and ``where`` names those spans.  Keyed on them the series
    read "1 of 4" several times over for one property of every file."""
    import rietx as rx
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    entries = []
    for i in range(4):
        f = tmp_path / f"p{i}.xy"
        f.write_text("".join(
            f"{10 + 0.1 * k:.1f} {-3.5 if k in (5 + i, 20 + 2 * i) else 250.0}\n"
            for k in range(60)), encoding="utf-8")
        entries.append(SeriesEntry(index=i, label=f.name,
                                   diagnostics=rx.read_pattern(f).diagnostics))
    assert len({tuple(d.where) for e in entries for d in e.diagnostics}) == 4
    out = _code_counts(SeriesResult(entries=entries))
    assert [(c.code, c.path, c.count, c.n_patterns) for c in out] == [
        ("PATTERN_INTENSITY_NOT_COUNTS", None, 4, 4)]


def test_an_unusable_sigma_column_is_not_pooled_with_excluded_points():
    """One code says two things: ``where=["sigma"]`` is a column with no usable
    σ, and 2θ spans are points left out.  The tally keeps them apart."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    entries = [SeriesEntry(index=i, label=str(i), diagnostics=[Diagnostic(
                   level="warning", code="PATTERN_SIGMA_NONPOSITIVE", message="m", where=w)])
               for i, w in enumerate((["sigma"], ["10.000-10.100"], ["20.000-20.100"]))]
    out = _code_counts(SeriesResult(entries=entries))
    assert [(c.path, c.count) for c in out] == [(None, 2), ("sigma", 1)]


def test_the_codes_placed_in_a_pattern_are_the_ones_whose_where_is_a_position():
    """``PLACED_IN_ITS_PATTERN`` against the source, both ways: a new code whose
    ``where`` is a 2θ span or a file line joins it, and a member that comes to
    name a parameter leaves.  The peak-list and indexing codes never reach a
    series entry."""
    import ast
    import re
    from pathlib import Path

    import rietx
    from rietx.sequential import PLACED_IN_ITS_PATTERN

    # a span (lo-hi), a file line, or ``base._point_runs``' spans
    position = re.compile(r"\.3f\}-\{|f'line \{|\bnamed\b")
    root = Path(rietx.__file__).parent
    found = set()
    for path in root.rglob("*.py"):
        if "indexing" in path.relative_to(root).parts:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "id", None) == "Diagnostic"):
                continue
            kw = {k.arg: k.value for k in node.keywords}
            if "where" in kw and position.search(ast.unparse(kw["where"])):
                found.add(ast.literal_eval(kw["code"]))
    assert found == PLACED_IN_ITS_PATTERN


def test_one_error_among_warnings_sets_the_count_level():
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    entries = []
    for i in range(10):
        level = "error" if i == 3 else "warning"
        entries.append(SeriesEntry(index=i, label=f"p{i}", diagnostics=[
            Diagnostic(level=level, code="BOUND_HIT",
                       where=["phases.0.cell.a"], message="…")]))
    out = _code_counts(SeriesResult(entries=entries))
    assert out[0].level == "error"


def test_one_pattern_counts_once_however_many_stages_fired_it():
    """Otherwise the count measures stages, not patterns."""
    from rietx.schemas.common import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    repeated = [Diagnostic(level="warning", code="BOUND_HIT",
                           where=["phases.0.cell.a"], message=f"stage {s}")
                for s in range(6)]
    series = SeriesResult(entries=[
        SeriesEntry(index=i, label=f"p{i}", diagnostics=list(repeated))
        for i in range(8)])
    out = _code_counts(series)
    assert [(c.count, c.n_patterns) for c in out] == [(8, 8)]


def test_the_summary_names_the_largest_counts_and_the_field():
    """One line in the trajectory block, the shape of the steps line; a
    document written before the field reads ``None`` and prints none."""
    from rietx.schemas.sequential import SeriesResult
    from rietx.sequential import _code_counts

    series = _series_with(68, 42)
    assert series.code_counts is None
    assert "series.code_counts" not in series.summary()
    series.code_counts = _code_counts(series)
    line = [ln for ln in series.summary().splitlines() if "code_counts" in ln]
    assert line == ["    per-pattern codes, worst level first: BOUND_HIT on "
                    "phases.3.cell.c 42 of 68 (series.code_counts)"]
    # a stored series without the key reads None, "not recorded"
    old = series.model_dump(mode="json")
    del old["code_counts"]
    assert SeriesResult.model_validate(old).code_counts is None


def test_a_warning_in_one_pattern_is_not_hidden_behind_info_in_every_one():
    """A trial's four-pattern series hit a cell bound in the last pattern, where
    Rwp trebled.  The line sorted by count printed three codes of 4 of 4 and an
    ellipsis, under ``diagnostics: none`` (WP-2003)."""
    from rietx.schemas.results import Diagnostic
    from rietx.schemas.sequential import SeriesEntry, SeriesResult
    from rietx.sequential import _code_counts

    everywhere = [Diagnostic(level="info", code=code, message="m")
                  for code in ("CAPILLARY_OFFSET_UNAVAILABLE", "DISPERSION_NEGLECTED",
                               "SITE_SPLIT")]
    series = SeriesResult(entries=[
        SeriesEntry(index=i, label=f"p{i}", diagnostics=[
            *everywhere,
            *([Diagnostic(level="warning", code="BOUND_HIT",
                          where=["phases.0.cell.a"], message="m")] if i == 3 else [])])
        for i in range(4)])
    before = series.summary().splitlines()
    assert before[1] == "  series diagnostics: none"      # nothing counted, nothing to point at
    series.code_counts = _code_counts(series)
    # the field keeps the order it was ruled to have, largest count first
    assert [c.count for c in series.code_counts] == [4, 4, 4, 1]
    lines = series.summary().splitlines()
    assert lines[1] == "  series diagnostics: none; each pattern's own are counted below"
    [line] = [ln for ln in lines if "code_counts" in ln]
    assert line == ("    per-pattern codes, worst level first: BOUND_HIT on "
                    "phases.0.cell.a 1 of 4, CAPILLARY_OFFSET_UNAVAILABLE 4 of 4, "
                    "DISPERSION_NEGLECTED 4 of 4, … (series.code_counts)")


# ----------------------------------------------------------------------
# a scale on its floor, and the esds it keeps (WP-1463, WP-1938)
# ----------------------------------------------------------------------
# Every entry is refined in its own units since WP-1938, so the absent scale's
# column is the phase's own pattern at any value of the scale, 0.0 included.
# Under softplus its slope underflowed and the esds went (WP-1463).  The
# fixture lets the driver finish and then moves the scale to a chosen physical
# value, re-evaluating the residual and Jacobian there; every post-fit step
# then runs as in production.  A real 48-pattern series stopped its absent
# scale at 1e-179 and at 0.0.

def _scale_only_plan():
    from rietx.schemas.plan import PlanSpec, StageSpec

    return PlanSpec(stages=[
        StageSpec(name="scales",
                  turn_on=["phases.*.scale", "instrument.background.*"]),
        StageSpec(name="profile",
                  turn_on=["phases.0.cell.*", "instrument.zero_shift",
                           "instrument.profile.w", "phases.0.atoms.*.biso"]),
    ])


@pytest.fixture
def fit_absent_at(monkeypatch):
    """``fit(s)`` fits the absent-phase fixture with its scale moved to ``s``.

    Both drivers are wrapped, so the move happens whichever one the stage
    runs; ``s=None`` leaves the fit where the driver stopped it.
    """
    import importlib

    lsq = importlib.import_module("rietx.optimize.least_squares")
    refine_module = importlib.import_module("rietx.refine")
    trf, lm, run = (lsq.least_squares, lsq._lm_outcome,
                    refine_module.run_least_squares)
    where = {"k": None, "s": None}

    def run_recording_the_column(model, table, **kw):
        free = table.free_paths
        where["k"] = free.index("phases.1.scale") if "phases.1.scale" in free else None
        return run(model, table, **kw)

    def move(res, fun, jac):
        if where["k"] is not None and where["s"] is not None:
            x = res.x.copy()
            x[where["k"]] = where["s"]
            res.x, res.fun, res.jac = x, fun(x), jac(x)
            res.cost = 0.5 * float(res.fun @ res.fun)
        return res

    def trf_then_move(fun, x0, jac=None, **kw):
        return move(trf(fun, x0, jac=jac, **kw), fun, jac)

    def lm_then_move(fun, jac, x0, lo, hi, **kw):
        return move(lm(fun, jac, x0, lo, hi, **kw), fun, jac)

    monkeypatch.setattr(lsq, "least_squares", trf_then_move)
    monkeypatch.setattr(lsq, "_lm_outcome", lm_then_move)
    monkeypatch.setattr(refine_module, "run_least_squares", run_recording_the_column)

    def fit(s, plan="mccusker_default"):
        where["s"] = s
        structure, ins = _absent_phase_inputs()
        return Refinement(structure, ins, history=False).fit(synthesize(), plan=plan)

    fit.where = where
    return fit


def _empty_phase_inputs():
    """The absent-phase fixture with every site of the absent phase empty.

    Its pattern is zero at any scale, so its scale has no gradient anywhere.
    That is the one blind scale physical coordinates leave (WP-1938).
    """
    structure, ins = _absent_phase_inputs()
    for atom in structure.phases[1].atoms:
        atom.occ.value = 0.0
    return structure, ins


def _row(result, path):
    return next(p for p in result.parameters if p.path == path)


def _fraction_esds(result):
    return [q.weight_fraction_stderr for q in result.qpa.phases]


@pytest.mark.parametrize("s", [1e-135, 1e-166, 1e-304])
def test_where_on_its_floor_the_scale_stopped_moves_no_esd(fit_absent_at, s):
    """The answer does not depend on how far down the floor the driver went.

    The model is linear in a scale, so its column is the same at 1e-304 as at
    0.0.  Under softplus the internal variance overflowed at S ≈ 1e-166 and
    every weight-fraction esd went with it (WP-1463).  The reference is the
    fit as the driver left it, which on this fixture is exactly 0.0.
    """
    reference = fit_absent_at(None)
    moved = fit_absent_at(s)
    s_ref, s_moved = _row(reference, "phases.1.scale"), _row(moved, "phases.1.scale")
    assert s_moved.value == s
    assert s_ref.stderr is not None and s_ref.stderr > 0.0
    assert s_moved.stderr == pytest.approx(s_ref.stderr, rel=1e-9)
    assert _fraction_esds(moved) == pytest.approx(_fraction_esds(reference),
                                                  rel=1e-9)
    assert all(e is not None for e in _fraction_esds(moved))
    assert "QPA_ESD_UNAVAILABLE" not in {d.code for d in moved.diagnostics}


@pytest.mark.parametrize("plan", ["mccusker_default", "scale_only"])
def test_a_scale_at_zero_keeps_its_esd_and_every_fraction_esd(fit_absent_at, plan):
    """At exactly 0.0 the column is the phase's pattern, so nothing is withheld.

    Under softplus dS/du underflowed there and every fraction lost its esd
    (WP-1463).  The scale's marginal esd is WP-1929's decided rule for a row
    on its bound; it holds under a plan that frees the absent phase's cell
    and under one that frees only its scale.
    """
    result = fit_absent_at(0.0, plan=_scale_only_plan()
                           if plan == "scale_only" else plan)
    row = _row(result, "phases.1.scale")
    assert row.value == 0.0
    assert row.stderr is not None and np.isfinite(row.stderr) and row.stderr > 0.0
    assert all(e is not None and np.isfinite(e) for e in _fraction_esds(result))
    assert "QPA_ESD_UNAVAILABLE" not in {d.code for d in result.diagnostics}


@pytest.mark.parametrize("plan", ["mccusker_default", "scale_only"])
def test_a_scale_with_no_gradient_names_the_phase_that_withheld_every_esd(plan):
    """A phase whose pattern is zero at every scale still withholds the block.

    Every W_i divides by a sum that includes it, so one unmeasured scale
    leaves no fraction quotable (WP-1110 item 14).  The loss says which phase
    caused it, under a plan that frees the phase's cell and under one that
    frees only its scale.
    """
    structure, ins = _empty_phase_inputs()
    result = Refinement(structure, ins, history=False).fit(
        synthesize(),
        plan=_scale_only_plan() if plan == "scale_only" else plan)
    OUT.mkdir(exist_ok=True)
    result.plot(OUT / f"absent_phase_empty_{plan}.png")
    assert _row(result, "phases.1.scale").stderr is None
    assert _fraction_esds(result) == [None, None]
    fired = [d for d in result.diagnostics if d.code == "QPA_ESD_UNAVAILABLE"]
    assert len(fired) == 1
    assert fired[0].where == ["phases.1.scale"]
    assert fired[0].level == "warning"
    assert "phase 1 (absent)" in fired[0].message
    assert "profile_fraction(data, 1)" in fired[0].suggestion


def test_a_scale_only_plan_leaves_phase_unconstrained_nothing_to_say(fit_absent_at):
    """Why the QPA block's comment was wrong on 15 of the 16.

    ``PHASE_UNCONSTRAINED`` is about a phase's *other* free parameters, and a
    plan freeing only the scale gives it none.  What names the phase there is
    the floor its scale stopped on, ``FLOOR_HIT`` since WP-1929.
    """
    from rietx.refine import _ZERO_FLOOR_SUGGESTION

    result = fit_absent_at(0.0, plan=_scale_only_plan())
    codes = {d.code for d in result.diagnostics}
    assert "PHASE_UNCONSTRAINED" not in codes
    (hit,) = [d for d in result.diagnostics
              if d.code == "FLOOR_HIT" and "phases.1.scale" in d.where]
    assert hit.where == ["phases.1.scale"]
    assert hit.suggestion == _ZERO_FLOOR_SUGGESTION
    assert "widen" not in hit.suggestion


@pytest.mark.parametrize("s", [None, 0.0, 1e-166])
def test_a_scale_on_its_floor_is_at_its_bound_and_is_not_told_to_widen_it(
        fit_absent_at, s):
    """A floor of 0 is an ordinary bound (WP-1938), so the row says ``True``.

    The residual cosine is +0.030 there and pushes the scale outward, so the
    limit carried load.  The phase is one the data cannot see, so
    ``PHASE_UNCONSTRAINED`` says it, with the floor's own sentence, and no
    separate ``FLOOR_HIT`` repeats the cause
    (WP-2018 Q3, ruled by the maintainer 2026-11-17).  Nothing tells it to
    widen a bound.  The phase that is there sits far from its floor, and
    stays a tested ``False``.  The scale-only plan above is the case where
    ``FLOOR_HIT`` itself names it.
    """
    result = fit_absent_at(s)
    assert _row(result, "phases.1.scale").at_bound is True
    assert _row(result, "phases.0.scale").at_bound is False
    assert not [d for d in result.diagnostics
                if d.code in ("BOUND_HIT", "FLOOR_HIT") and "phases.1.scale" in d.where]
    (told,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert "phases.1.scale refined to its floor (ρ=+" in told.message
    # the absorbed finding's path stays named, so ``at_bound`` is still a
    # projection of what the findings name
    assert "phases.1.scale" in told.where
    assert "widen" not in told.suggestion
    # a start whose lines miss the peaks reads the same, so that check comes
    # before the act that would discard a phase that is there (WP-2005)
    assert (told.suggestion.index("result.ticks")
            < told.suggestion.index("take the phase out of the model"))


def test_one_cause_gives_one_finding_and_a_replay_reads_the_stage_record():
    """``PHASE_UNCONSTRAINED`` absorbs the phase's ``FLOOR_HIT`` (WP-2018 Q3).

    C10 measured the default plan firing both on one absent phase: the
    scale on its floor and the held cell, two findings for one cause.  The
    result now carries one, while the stage's own record keeps the guard's
    ``FLOOR_HIT``, because three readers depend on it: ``at_bound`` (the
    bound test's projection, WP-1076), the floors the microstructure block
    reads, and a replay, which has no guard and reads the node's record.
    So the replay of the answer's node gives the same single finding.
    ``where`` names the scale beside the cell, since every guard finding
    carries its paths and ``at_bound`` is their projection; a series summary
    tells the floored scale from a held path by that flag.
    """
    from rietx.refine import replay

    structure, ins = _absent_phase_inputs()
    ref = Refinement(structure, ins)
    data = synthesize()
    result = ref.fit(data, plan="mccusker_default")

    assert not [d for d in result.diagnostics if d.code == "FLOOR_HIT"]
    (told,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert told.where == ["phases.1.cell.a", "phases.1.scale"]
    assert "phases.1.scale refined to its floor" in told.message
    assert _row(result, "phases.1.scale").at_bound is True

    tree = ref.history
    node = tree["head"]
    assert [d.where for d in node.diagnostics if d.code == "FLOOR_HIT"] \
        == [["phases.1.scale"]]
    # the set-equality pin: what reads ``at_bound`` True is what the bound
    # findings name, the absorbed one included (``tests/test_result_rows.py``)
    flagged = {p.path for p in result.parameters if p.at_bound is True}
    assert flagged == _bound_hit_paths(result, node.diagnostics)
    assert "phases.1.scale" in flagged
    # with no FLOOR_HIT left on the result, the interval still reads the
    # floor the scale sits on as its lower end, one-sided
    interval = ref.profile_interval(data, "phases.1.scale", max_refits=1)
    assert interval.one_sided
    assert (interval.lower, interval.lower_stop) == (0.0, "bound")
    again = replay(tree, node.id, data)
    assert not [d for d in again.diagnostics if d.code == "FLOOR_HIT"]
    (told_again,) = [d for d in again.diagnostics
                     if d.code == "PHASE_UNCONSTRAINED"]
    assert told_again.where == ["phases.1.cell.a", "phases.1.scale"]
    assert "phases.1.scale refined to its floor" in told_again.message


def test_only_a_second_code_wholly_about_the_unseen_phase_is_absorbed():
    """``CELL_RUNAWAY`` is absorbed as ``FLOOR_HIT`` is, and only whole.

    C3's positive arm fired ``CELL_RUNAWAY`` on the absent phase's cell
    beside ``PHASE_UNCONSTRAINED``.  A finding that also names a
    ``vars.`` driver or another phase's path is about more than the one
    phase, and stays as it is; so does a code the ruling did not name.
    """
    from rietx.refine import _absorb_second_codes, _second_code_of
    from rietx.schemas.results import Diagnostic

    def finding(code, *where):
        return Diagnostic(level="warning", code=code, where=list(where),
                          message=f"{code} on {', '.join(where)}.")

    ran = finding("CELL_RUNAWAY", "phases.1.cell.a", "phases.1.cell.c")
    scoped = finding("FLOOR_HIT", "pattern.0.phases.1.scale")
    driven = finding("CELL_RUNAWAY", "vars.A", "phases.1.cell.a")
    other = finding("BOUND_HIT", "phases.1.cell.a")
    seen = finding("FLOOR_HIT", "phases.0.scale")
    assert _second_code_of(ran, 1) and not _second_code_of(ran, 0)
    assert _second_code_of(scoped, 1)
    assert not _second_code_of(driven, 1)
    assert not _second_code_of(other, 1)

    told = Diagnostic(level="warning", code="PHASE_UNCONSTRAINED",
                      where=["phases.1.cell.b"], message="m")
    found = [d for d in (ran, scoped, driven, other, seen) if _second_code_of(d, 1)]
    assert found == [ran, scoped]
    kept = _absorb_second_codes([ran, scoped, driven, other, seen], [told], found)
    assert [d.code for d in kept] == ["CELL_RUNAWAY", "BOUND_HIT", "FLOOR_HIT",
                                      "PHASE_UNCONSTRAINED"]
    assert kept[0] is driven and kept[2] is seen


def _tied_to_the_absent_cell():
    """C3a's fixture: the visible cell tied to the absent phase's, so the
    absent cell is the visible one's column (WP-2018)."""
    structure, ins = _absent_phase_inputs()
    ref = Refinement(structure, ins, history=False)
    ref.tie("phases.0.cell.a", "phases.1.cell.a", scale=4.1606 / 5.2)
    return ref


def test_a_tied_source_that_moves_a_seen_phase_is_not_called_unmeasured():
    """``PHASE_UNCONSTRAINED`` leaves out a column whose reach includes a
    seen phase (WP-2018 Q13a).

    The support hold reads what a column moves and never holds this one; the
    finding read its name alone and told a reader that ``phases.1.cell.a``
    "was refined without signal" while it carries the visible cell's esd.
    The absent phase is still reported: its scale on its floor.
    """
    ref = _tied_to_the_absent_cell()
    result = ref.fit(synthesize(), plan="mccusker_default")
    assert not [d for d in result.diagnostics
                if d.code == "PHASE_UNCONSTRAINED" and "phases.1.cell.a" in d.where]
    row = _row(result, "phases.1.cell.a")
    assert row.stderr is not None and 0.0 < row.stderr < 1e-4
    assert ["phases.1.scale"] in [d.where for d in result.diagnostics
                                  if d.code in ("FLOOR_HIT", "PHASE_UNCONSTRAINED")]


def test_a_support_window_that_binds_is_reported(monkeypatch):
    """The bound test reads the box the solver held (WP-2018 Q13b).

    C3a's positive arm: the window narrowed to ±0.01 % with no pad binds on
    the tied source in stage after stage, and the visible cell stops
    millångströms short of the truth.  The stage commits its answer before
    the guard runs, and the window is anchored at the value, so asked again
    the table answered for a window centred on the answer: ``at_bound``
    read False and no ``BOUND_HIT`` fired.
    """
    import functools
    import importlib

    vector = importlib.import_module("rietx.params.vector")
    monkeypatch.setattr(vector, "cell_window",
                        functools.partial(cell_window, fraction=1e-4))
    monkeypatch.setattr(vector, "CELL_WINDOW_PAD_A", 0.0)
    ref = _tied_to_the_absent_cell()
    result = ref.fit(synthesize(), plan="mccusker_default")
    # the positive arm's premise: the window held the visible cell off
    assert abs(ref.structure.phases[0].cell.a.value - TRUE_A) > 1e-3
    assert _row(result, "phases.1.cell.a").at_bound is True
    assert ["phases.1.cell.a"] in [d.where for d in result.diagnostics
                                   if d.code == "BOUND_HIT"]


def _joint_inputs(*, empty: bool, seed: int = 1):
    """``seed`` draws pattern 0's noise; pattern 1 keeps seed 2."""
    from tests import test_multi_histogram as tmh

    structure, instruments = tmh.perturbed_inputs()
    absent = make_lab6().phases[0]
    absent.name = "absent"
    for n in "abc":
        getattr(absent.cell, n).value = 5.2
    absent.scale.value = 1e-9
    if empty:
        for atom in absent.atoms:
            atom.occ.value = 0.0
    structure = Structure(phases=[structure.phases[0], absent])
    patterns = [
        tmh.synthesize(0.41390, 3.0, 24.0, scale=5e-4, zero=0.006,
                       bkg=[40.0, -6.0, 1.5], seed=seed),
        tmh.synthesize(0.71070, 6.0, 46.0, scale=9e-4, zero=-0.010,
                       bkg=[70.0, 5.0, -2.0], seed=2),
    ]
    return structure, instruments, patterns


def test_a_joint_fit_withholds_a_blind_scale_and_names_it():
    """``joint.py`` had its own QPA builder, and it skipped the blind-scale rule.

    So a joint fit with a blind scale propagated the other fractions as if
    that phase were known, which is the confident wrong number the single fit
    had been refusing since WP-1110.  Both now call one builder.  The row path
    is the joint surface's own: the absent scale is per pattern here, so
    ``pattern.h.`` prefixes it.
    """
    from rietx import JointRefinement

    structure, instruments, patterns = _joint_inputs(empty=True)
    result = JointRefinement(structure, instruments).fit(
        patterns, plan="mccusker_default")

    for h, hist in enumerate(result.patterns):
        assert [q.weight_fraction_stderr for q in hist.qpa.phases] == [None, None]
        fired = [d for d in hist.diagnostics if d.code == "QPA_ESD_UNAVAILABLE"]
        assert [d.where for d in fired] == [[f"pattern.{h}.phases.1.scale"]]


def test_a_joint_fit_tests_a_scale_on_its_floor_like_the_single_fit():
    """The joint runner's bound test has no floor exemption either (WP-1938).

    Pattern 0's absent scale stops on 0.0 and reads ``at_bound=True`` with
    its marginal esd.  The phase is one no pattern sees, so
    ``PHASE_UNCONSTRAINED`` tells the floor by its joint row path, and no
    separate ``FLOOR_HIT`` repeats it (WP-2018 Q3, as the single fit).
    Pattern 1's noise holds its own copy 0.1σ off the floor, so only the
    fractions are asserted there.

    Whether the absent scale lands on its floor is the noise's call, so the
    draw is chosen for it: drawn at the closing stage's windows (WP-2002),
    seed 1 holds pattern 0's copy 0.53σ off the floor, and seed 2 is the
    first that puts it on.
    """
    from rietx import JointRefinement
    from rietx.refine import _ZERO_FLOOR_SUGGESTION

    structure, instruments, patterns = _joint_inputs(empty=False, seed=2)
    result = JointRefinement(structure, instruments).fit(
        patterns, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)
    for h in range(len(patterns)):
        result.for_pattern(h).plot(OUT / f"absent_phase_joint_floor_h{h}.png")

    row = _row(result, "pattern.0.phases.1.scale")
    assert row.value == 0.0 and row.at_bound is True
    assert row.stderr is not None and row.stderr > 0.0
    assert not [d for d in result.diagnostics
                if d.code == "FLOOR_HIT" and "pattern.0.phases.1.scale" in d.where]
    (told,) = [d for d in result.diagnostics if d.code == "PHASE_UNCONSTRAINED"]
    assert "pattern.0.phases.1.scale refined to its floor (ρ=+" in told.message
    assert "pattern.0.phases.1.scale" in told.where
    assert _ZERO_FLOOR_SUGGESTION not in told.suggestion
    for hist in result.patterns:
        assert all(q.weight_fraction_stderr is not None for q in hist.qpa.phases)


def test_a_series_whose_phase_has_no_gradient_says_so_in_every_pattern():
    """Five patterns, the empty phase's scale blind in each.

    Each entry names the phase, and ``SeriesResult.code_counts`` counts it
    across the series with no edit of its own, its codes being an open
    vocabulary.
    """
    from rietx.sequential import refine_sequential

    structure, ins = _empty_phase_inputs()
    series = refine_sequential([synthesize(noise_seed=s) for s in range(5)],
                               structure, ins, plan="mccusker_default")
    for entry in series.entries:
        fired = [d for d in entry.diagnostics if d.code == "QPA_ESD_UNAVAILABLE"]
        assert [d.where for d in fired] == [["phases.1.scale"]], entry.label
    counted = [(c.path, c.count, c.n_patterns) for c in series.code_counts
               if c.code == "QPA_ESD_UNAVAILABLE"]
    assert counted == [("phases.1.scale", 5, 5)]
