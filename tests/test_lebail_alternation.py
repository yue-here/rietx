"""WP-1323: the Le Bail alternation has a stop rule, and the package owns it.

The pattern is 11-BM LaB6 + cBN, Le Bail scaffolds, ``profile_only``, at
5.1-25° (``LIMITS``), under half the range the hand loop used, where a fit costs
a quarter to a fifth of one at 5.1-50° (WP-1547).  It is the in-tree stand-in for
issue #210's multi-phase lab pattern.

Since the partition divides the whole patterns (#1552, 2027-01-01), every cell
start tried from 0.55 % short to 1.2 % long gives one answer: pass 1 at 13.735 %,
pass 2 at 13.670 % and a pass 3 that comes back worse, at 13.672 %.  So
``WORSE_START`` is any of them.  The clipped partition before it gave 13.897 % from
the same starts and kept pass 1.  Pawley reads 13.37 % at the right cell.

**Starts about 1 % short are lost, and were not before** (the strict xfail
below).  From 1.05 to 0.65 % short cBN stops 0.45 % short at 54.2 %, except for the
start 0.8 % short.  The clipped partition reached the cell from 1 % short and
lost it from 1.25 %.  This one reaches it from 1.15 %, and also loses 1.25 %.

The run that converges is the neutron Co3O4 pattern's from widths three times
too broad, since no cell start of the LaB6 + cBN pattern takes more than four passes.

The tests that only read a fit share it through a module fixture, each pinned
to one worker by its ``xdist_group``.  A history, a run directory and an event
callback each leave the fit bit-identical: Rwp and every parameter were equal
with and without them at +0.3 % and +0.4 % (WP-1547).
"""

from __future__ import annotations

import dataclasses
import json
import re
from pathlib import Path

import pytest

import rietx as rx
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.schemas.plan import PlanSpec
from rietx.schemas.structure import lebail_scaffold
from rietx.strategy.staged import resolve_plan

DATA = Path(__file__).parent / "data"
PATTERN = DATA / "11BM_LaB6_cBN_mg2044.xye"
LIMITS = (5.1, 25.0)
NEUTRON_LIMITS = (15.0, 128.0)
CODE = "LEBAIL_ALTERNATION_STOPPED"
#: Rwp is quoted from a converged fit, whose stopping point moves with the
#: platform's libm.  The spread below was measured under TRF.  Before WP-1930 the exact-cell pass 1 at 5.1-50° read
#: 0.168210 on macOS arm64 and 0.168236-0.168238 on Linux x86-64 (CI,
#: py3.11/3.12 and jax), a spread of 2.8e-5.  The bar is 3.6 times that, and it
#: holds on every leg for each pass a test keeps.  A discarded pass is asserted
#: by order only, since +0.3 %'s pass 2 at 5.1-50° spread 1.5e-4 across
#: platforms.
RWP_PLATFORM_SPREAD = 1e-4
#: a cell start whose pass 3 comes back worse than pass 2 (module docstring)
WORSE_START = 1.0036
#: the Rwp of its kept pass 2, the same to six digits from every start that
#: reaches it, and with the compiled kernels off (Windows x86-64, 2027-01-01).
#: It was 0.138969, a kept pass 1, while the partition dropped the counts below
#: the background (#1552).  Pawley reads 0.1337 at the right cell
WORSE_KEPT_RWP = 0.136703
#: cBN's a in Å from every start that reaches it
CBN_A = 3.6163


@pytest.fixture(scope="module")
def pattern():
    if not PATTERN.exists():
        pytest.skip("11-BM LaB6+cBN dataset not present")
    return rx.read_pattern(PATTERN)


def _refinement(cell_scale: float, history: bool = False) -> rx.Refinement:
    lab6 = lebail_scaffold("P m -3 m", [4.1569 * cell_scale] * 3 + [90.0] * 3,
                           name="LaB6")
    cbn = lebail_scaffold("F -4 3 m", [3.6165 * cell_scale] * 3 + [90.0] * 3,
                          name="cBN")
    ins = rx.Instrument.debye_scherrer(wavelength=0.41368)
    ins.source.dispersion = None
    ins.profile.w.value = 2e-5
    ins.profile.x.value = 2e-3
    ins.background = BackgroundChebyshev.with_terms(8)
    return rx.Refinement(rx.Structure(phases=[lab6.phases[0], cbn.phases[0]]),
                         ins, history=history)


def _plan(passes: int, **fields):
    return dataclasses.replace(resolve_plan("profile_only", "lebail"),
                               lebail_passes=passes, **fields)


def _fit(ref, data, passes: int, limits=LIMITS, **fields):
    return ref.fit(data, mode="lebail", plan=_plan(passes, **fields),
                   two_theta_limits=limits, telemetry=False)


def _stop(result):
    found = [d for d in result.diagnostics if d.code == CODE]
    assert len(found) == 1
    return found[0]


def _plot(result, name):
    from rietx.viz.plots import plot_result
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(result, path=str(out / name))


@pytest.fixture(scope="module")
def exact(pattern):
    """Exact cells at a cap of 3 passes, with no history."""
    ref = _refinement(1.0)
    return ref, _fit(ref, pattern, 3)


@pytest.fixture(scope="module")
def worse(pattern):
    """``WORSE_START`` cells with a history: pass 2 kept, passes 1 and 3 discarded."""
    ref = _refinement(WORSE_START, history=True)
    # the declared stages' passes; the closing stage is tests/test_closing_stage.py's
    return ref, _fit(ref, pattern, 8, closing_window_tol=None)


def _broad_neutron():
    """Co3O4 on D1B from widths three times the preset's and a cell 0.1 % long."""
    path = DATA / "d1b_co3o4_quench" / "1173q-300K.dat"
    if not path.exists():
        pytest.skip("D1B Co3O4 dataset not present")
    data = rx.read_pattern(path)
    structure = lebail_scaffold("F d -3 m:2", [8.084 * 1.001] * 3 + [90.0] * 3)
    ins = rx.Instrument.constant_wavelength_neutron(2.52)
    _scale_widths(ins, 3.0)
    ins.background = rx.auto_background(data, kind="chebyshev",
                                        two_theta_limits=NEUTRON_LIMITS).background
    return data, rx.Refinement(structure, ins, history=False)


def _scale_widths(ins, factor):
    for name, power in (("u", 2), ("v", 2), ("w", 2), ("x", 1), ("y", 1)):
        getattr(ins.profile, name).value *= factor ** power


@pytest.fixture(scope="module")
def converging(tmp_path_factory):
    """:func:`_broad_neutron` recorded to a run directory.  The run state is read
    from ``status.json`` at each pass's ``fit_start`` and ``fit_end``."""
    from rietx import runs
    root = tmp_path_factory.mktemp("lebail-runs")
    states = []

    def on_event(e):
        if e["kind"] in ("fit_start", "fit_end"):
            status = [p / "status.json" for p in root.iterdir() if p.is_dir()]
            if status and status[0].exists():
                states.append(json.loads(status[0].read_text(encoding="utf-8"))["state"])

    was = runs.set_enabled(True)
    try:
        data, ref = _broad_neutron()
        result = ref.fit(data, mode="lebail", plan=_plan(20),
                         two_theta_limits=NEUTRON_LIMITS,
                         telemetry=str(root), events=on_event)
    finally:
        runs.set_enabled(was)
    return result, root, states


def test_the_default_repeats_the_plan_and_one_pass_says_nothing(pattern):
    """A preset by name alternates up to ten passes (WP-2062);
    ``lebail_passes=1`` is every fit made before that: no loop, no row."""
    from rietx.schemas.plan import LEBAIL_PASSES
    assert PlanSpec(stages=[]).lebail_passes == LEBAIL_PASSES == 10
    assert resolve_plan("profile_only", "lebail").lebail_passes == LEBAIL_PASSES
    named = _refinement(WORSE_START).fit(data=pattern, mode="lebail",
                                         plan="profile_only", two_theta_limits=LIMITS,
                                         telemetry=False)
    first = float(re.search(r"Rwp % per pass: ([\d.]+)", _stop(named).message).group(1))
    one = _fit(_refinement(WORSE_START), pattern, 1)
    assert 100 * one.statistics.rwp == pytest.approx(first, abs=1e-3)
    assert not [d for d in one.diagnostics if d.code == CODE]


def test_a_pass_above_the_background_alone_ends_the_run_and_gives_both_numbers():
    """Peaks a fifth of their width beside a cell 0.1 % long: the extraction
    fills reflections that stand where the pattern has none.  The fit converges
    and reads usable, and a further pass recovers none (WP-2062).  A third of the
    width was lost too until #1552, and now ends at 14.12 %, Pawley's being 13.23 %."""
    data = rx.read_pattern(DATA / "qarr" / "corundum.prn")
    a, c = 4.7588 * 1.001, 12.993 * 1.001
    structure = lebail_scaffold("R -3 c:H", (a, a, c, 90, 90, 120))
    ins = rx.Instrument.bragg_brentano(radiation="CuKa", monochromator_two_theta=26.6)
    _scale_widths(ins, 1 / 5)
    ins.background = rx.auto_background(data, kind="chebyshev").background
    result = rx.Refinement(structure, ins, history=False).fit(
        data, mode="lebail", plan="profile_only", telemetry=False)
    stats = result.statistics
    assert stats.rwp > stats.rwp_without_phases
    stop = _stop(result)
    assert "above the background alone's" in stop.message
    assert f"{100 * stats.rwp_without_phases:.3f} %" in stop.message
    assert stop.level == "info" and not stop.suggestion
    assert "Pass 1 of 1 was kept" in stop.message    # and no pass runs on from it
    _plot(result, "lebail_above_background.png")


@pytest.mark.xdist_group("lebail-worse")
def test_a_pass_that_comes_back_worse_stops_the_loop_and_the_best_is_kept(worse):
    """``WORSE_START`` cells: 13.735, 13.670, then a worse pass 3, and the loop sits at pass 2."""
    ref, result = worse
    stop = _stop(result)
    assert stop.level == "info"          # one record, no level split (WP-2005)
    assert "did not lower Rwp" in stop.message
    assert "Pass 2 of 3 was kept" in stop.message
    assert result.statistics.rwp == pytest.approx(WORSE_KEPT_RWP, abs=RWP_PLATFORM_SPREAD)
    assert stop.value == result.statistics.rwp
    # the per-pass table the message prints, read as numbers.  The kept pass is
    # pinned to RWP_PLATFORM_SPREAD, in per cent, and the others by order only
    table = [float(v) for v in re.search(
        r"Rwp % per pass: ([\d., ]+)\)", stop.message).group(1).split(",")]
    assert len(table) == 3
    assert table[1] == pytest.approx(100 * WORSE_KEPT_RWP, abs=100 * RWP_PLATFORM_SPREAD)
    assert table[1] < table[2] < table[0]
    assert CODE in str(result)              # the termination view carries it
    # the GUI's run record carries the verdict, since no panel shows a
    # result's diagnostics and a node cannot hold this one
    from rietx.gui.session import _summarize_refinement
    run = _summarize_refinement(result, None)
    assert run["lebail"]["stopped"] == stop.message
    assert run["lebail"]["level"] == "info"
    # the kept pass is the one the Refinement answers from afterwards
    assert ref.result_ is result
    assert ref.report() is not None
    _plot(result, "lebail_alternation_worse.png")


@pytest.mark.xdist_group("lebail-converging")
def test_a_converging_run_is_not_cut_short_and_ends_at_a_fixed_point(converging):
    """Each pass lower than the last until two are level.

    The shape is the claim, and the pass it stops on is not.  Windows read 6.213,
    3.403, 2.662, 2.544, 2.517, then six more down to 2.506.  It ends where Pawley does:
    Pawley reads 2.531 % and a 8.0789(5) Å from the same start.  The start was the LaB6 +
    cBN cells 1 % short until #1552 (the xfail below)."""
    from rietx.refine import LEBAIL_CONVERGED_REL
    result, _, _ = converging
    stop = _stop(result)
    assert stop.level == "info"
    assert "fixed point" in stop.message
    table = [float(v) for v in re.search(
        r"Rwp % per pass: ([\d., ]+)\)", stop.message).group(1).split(",")]
    assert len(table) >= 4                       # not cut short
    # no rise; two falling passes can print the same three decimals
    assert all(b <= a for a, b in zip(table[:-2], table[1:-1]))
    assert table[3] < table[2] < table[1] < table[0]
    assert table[-1] <= table[-2] * (1 + LEBAIL_CONVERGED_REL) + 1e-3  # level, in %
    kept = int(re.search(r"Pass (\d+) of", stop.message).group(1))
    assert kept in (len(table) - 1, len(table))
    assert result.statistics.rwp == pytest.approx(0.0251, abs=5e-4)
    a = next(p for p in result.parameters if p.path == "phases.0.cell.a")
    assert a.value == pytest.approx(8.0789, abs=0.0005)     # Pawley's, and its esd
    _plot(result, "lebail_alternation_converged.png")


@pytest.mark.xfail(strict=True, reason=(
    "WP-2062, #1552: the partition of the whole patterns loses the cells 1 % short, "
    "which the clipped one reached at 13.93 %; cBN stops at 3.600 Å and 54.2 %"))
def test_cells_one_per_cent_short_reach_the_right_cell(pattern):
    """A known start that no longer works.  Both partitions leave cBN 0.45 % short
    when the cell stage ends; the clipped one then widened its peaks far enough to slide in."""
    result = _fit(_refinement(0.99), pattern, 8)
    a = next(p for p in result.parameters if p.path == "phases.1.cell.a")
    print(result.statistics.rwp, a.value)
    assert a.value == pytest.approx(CBN_A, abs=1e-3)


def test_the_cap_is_a_cap_and_says_it_truncated():
    """Two passes of a run that was still falling: truncated, not finished."""
    data, ref = _broad_neutron()
    result = _fit(ref, data, 2, limits=NEUTRON_LIMITS)
    stop = _stop(result)
    assert stop.level == "info"          # one record, no level split (WP-2005)
    assert "cap of 2 passes" in stop.message
    assert "Pass 2 of 2 was kept" in stop.message


def test_the_state_the_loop_keeps_is_the_state_a_hand_loop_would_continue_from(pattern):
    """The loop puts back the pass it kept, so the next ``fit`` is the pass the
    loop ran after it, and its Rwp is that pass's, read off the stop message.

    This ran from a +2 % start at 5.1-50° until 2026-12-26 (WP-1323).  From
    there the widths run away until every window is the whole pattern, and the
    cells grow by a tenth a stage, so the list went from 124 reflections to
    past 800 and the platform's last bits decided where it stopped.  On the
    Linux nightly it took 500-1200 s, and on three runners with AVX-512 it took
    the machine's memory.  The invariant needs a pass that comes back worse,
    which this start gives in two."""
    ref = _refinement(WORSE_START)
    result = _fit(ref, pattern, 8)
    stop = _stop(result)
    kept, ran = (int(v) for v in re.search(
        r"Pass (\d+) of (\d+) was kept", stop.message).groups())
    assert kept < ran, stop.message      # a later pass exists to continue to
    per_pass = [float(v) / 100.0 for v in re.search(
        r"Rwp % per pass: ([\d., ]+)\)", stop.message).group(1).split(", ")]
    assert result.statistics.rwp == pytest.approx(per_pass[kept - 1], abs=1e-5)
    nxt = _fit(ref, pattern, 1)
    assert nxt.statistics.rwp == pytest.approx(per_pass[kept], abs=1e-5)


@pytest.mark.xdist_group("lebail-worse")
def test_the_passes_mark_their_history_nodes_and_the_head_stands_in_the_kept_one(worse):
    """Pass 2 kept, passes 1 and 3 discarded: the notes say which nodes are whose."""
    ref, _ = worse
    tree = ref.history
    notes = {i: tree.nodes[i].notes for i in tree.order}
    assert notes[tree.order[0]] == {}                    # the root is no pass's
    of = {k: [n for n in notes.values() if n.get("lebail_pass") == k] for k in "123"}
    assert all(of.values())
    assert all(n.get("lebail_kept") == "2 of 3" for n in of["2"])
    assert all(n.get("lebail_discarded") == "true" for n in of["1"] + of["3"])
    assert "lebail_discarded" not in tree.nodes[tree.head].notes
    assert tree.nodes[tree.head].notes["lebail_pass"] == "2"


@pytest.mark.xdist_group("lebail-exact")
def test_without_a_history_the_marking_writes_and_raises_nothing(exact):
    ref, _ = exact
    assert ref.history is None


def test_the_field_crosses_the_mirror_both_ways_and_refuses_zero():
    plan = _plan(5)
    spec = PlanSpec.from_plan(plan)
    assert spec.lebail_passes == 5
    assert spec.to_plan().lebail_passes == 5
    assert PlanSpec.model_validate(spec.model_dump(mode="json")).lebail_passes == 5
    with pytest.raises(ValueError):
        PlanSpec(stages=[], lebail_passes=0)


@pytest.mark.xdist_group("lebail-converging")
def test_an_alternation_is_one_run_directory_not_one_per_pass(converging):
    """``rietx watch`` lists a job once; a pass each drew N rows (WP-1403)."""
    result, root, _ = converging
    assert _stop(result).value == result.statistics.rwp
    # several passes before it settles, so a directory per pass would show
    dirs = [p for p in root.iterdir() if p.is_dir()]
    assert len(dirs) == 1
    assert (dirs[0] / "meta.json").exists()


def test_a_cancel_in_a_later_pass_leaves_the_best_pass_standing(pattern):
    """Pass 2 is the best at ``WORSE_START``; a cancel during pass 3 restores it."""
    from rietx.optimize.cancel import CancelToken, RefinementCancelled
    ref = _refinement(WORSE_START)
    token = CancelToken()
    seen = []

    def on_event(e):
        kind = getattr(e, "kind", None) or (e.get("kind") if isinstance(e, dict) else None)
        if kind == "fit_start":
            seen.append(kind)
            if len(seen) == 3:
                token.cancel()
    # the declared stages' passes; the closing stage is tests/test_closing_stage.py's
    with pytest.raises(RefinementCancelled):
        ref.fit(pattern, mode="lebail", plan=_plan(8, closing_window_tol=None),
                two_theta_limits=LIMITS, telemetry=False, events=on_event, cancel=token)
    assert ref.result_ is not None
    assert ref.result_.statistics.rwp == pytest.approx(WORSE_KEPT_RWP,
                                                       abs=RWP_PLATFORM_SPREAD)


@pytest.mark.xdist_group("lebail-exact")
def test_the_refinement_records_the_cap_it_was_asked_for(exact):
    ref, result = exact
    assert ref._last_plan.lebail_passes == 3
    assert result is ref.result_


@pytest.mark.xdist_group("lebail-converging")
def test_a_pass_ending_is_not_the_run_ending(converging):
    """Each pass emits a ``fit_end``; a recorder that read "done" off the first
    told ``rietx watch`` the job had finished while passes 2..N still ran."""
    _, root, states = converging
    assert len(states) >= 4 and set(states) == {"running"}
    final = json.loads(next(root.glob("*/status.json")).read_text(encoding="utf-8"))
    assert final["state"] == "done"


def test_a_cancel_part_way_through_a_later_pass_restores_the_best_pass(pattern):
    """The in-flight pass's completed stages stand after a cancel, so the state
    is neither pass 2's nor its own end unless the loop puts it back."""
    from rietx.optimize.cancel import CancelToken, RefinementCancelled
    ref = _refinement(WORSE_START)
    token = CancelToken()
    fits, ends = [], []

    def on_event(e):
        if e["kind"] == "fit_start":
            fits.append(1)
        elif e["kind"] == "stage_end" and len(fits) == 3:
            ends.append(1)
            if len(ends) == 4:          # the cell is free by then
                token.cancel()
    # the declared stages' passes; the closing stage is tests/test_closing_stage.py's
    with pytest.raises(RefinementCancelled):
        ref.fit(pattern, mode="lebail", plan=_plan(8, closing_window_tol=None),
                two_theta_limits=LIMITS, telemetry=False, events=on_event, cancel=token)
    kept = ref.result_
    assert kept.statistics.rwp == pytest.approx(WORSE_KEPT_RWP, abs=RWP_PLATFORM_SPREAD)
    cell = {p.path: p.value for p in kept.parameters}["phases.0.cell.a"]
    assert ref.structure.phases[0].cell.a.value == pytest.approx(cell, abs=1e-9)
