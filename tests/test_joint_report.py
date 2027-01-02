"""What a joint fit reports about itself (WP-1341, issue #252).

A joint refinement used to converge and leave nothing to inspect: no event
log, no convergence figure, no report.  These tests hold each piece the WP
added.  The fixture is test_multi_histogram's synthetic LaB6 pair at two
wavelengths, so no number here is a claim about a specimen.
"""
from __future__ import annotations

import dataclasses
import io
from pathlib import Path

import numpy as np
import pytest

from rietx import Declaration, JointRefinement, Refinement, Stage, runs
from rietx.history.events import as_event_stream, read_events
from rietx.joint import _joint_fixed_literals, _joint_site_globs
from rietx.model.forward import WINDOW_MIN_DEG
from rietx.optimize.cancel import CancelToken, RefinementCancelled
from rietx.optimize.statistics import MAX_SHIFT_CONVERGED
from rietx.params.multi import SharingMap
from rietx.schemas.common import Diagnostic
from rietx.schemas.plan import PREDICTED_CHI2_REDUCTION_TOL
from rietx.strategy.staged import RefinementPlan
from tests.test_multi_histogram import (
    _broadened,
    _width_plan,
    _width_start,
    perturbed_inputs,
    synthesize,
)

OUT = Path(__file__).parent / "output"
LAMS = (0.41390, 0.71070)

# the module fixtures below are shared, so the module stays on one worker
# (tests/CLAUDE.md § Shared fixtures and xdist groups)
pytestmark = pytest.mark.xdist_group("joint-report")

TURN_ON = ["phases.*.scale", "instrument.background.*", "phases.*.cell.*",
           "instrument.zero_shift"]


@pytest.fixture(scope="module")
def two_patterns():
    return [
        synthesize(0.41390, 3.0, 24.0, scale=5e-4, zero=0.006,
                   bkg=[40.0, -6.0, 1.5], seed=1),
        synthesize(0.71070, 6.0, 46.0, scale=9e-4, zero=-0.010,
                   bkg=[70.0, 5.0, -2.0], seed=2),
    ]


def _plot(result, stem: str) -> None:
    OUT.mkdir(exist_ok=True)
    for h in range(len(result.patterns)):
        result.for_pattern(h).plot(OUT / f"{stem}_h{h}.png")


# ---------------------------------------------------- the convergence figure --
@pytest.mark.parametrize("solver", ["lm", "trf"])
def test_a_joint_fit_measures_how_far_it_was_still_moving(two_patterns, solver):
    """McCusker §7's quantity on both branches, now on the joint θ.

    Measured 2026-10-12 on this fixture: converged 5e-7 to 2.2e-3 across both
    drivers, unit and 1:4 weights; starved to one iteration, 4.0 (LM) and 17.9
    (TRF).  Both sides clear the 0.1 band by 40× or more, so neither assertion
    senses where a solver happened to stop.
    """
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments, solver=solver)
    done = ref.fit(two_patterns, plan="mccusker_default", weights=[1.0, 4.0])
    assert done.status == "converged"
    shift = done.statistics.max_shift_over_esd
    assert shift is not None and shift < MAX_SHIFT_CONVERGED
    # the joint runner records the shift test's own reading too (WP-2317),
    # and a trf stage, which runs no test, records none
    last = done.stages[-1]
    if solver == "lm":
        assert last.shift_over_esd is not None
        assert (last.shift_over_esd < last.shift_over_esd_tol) == (
            last.termination == "shift_over_esd")
        assert 0.0 <= last.predicted_chi2_reduction <= PREDICTED_CHI2_REDUCTION_TOL
    else:
        assert all(s.shift_over_esd is None for s in done.stages)
        assert all(s.predicted_chi2_reduction is None for s in done.stages)
    _plot(done, f"joint_report_shift_{solver}")

    # whole-fit: the per-pattern statistics have no writer for it, and the
    # view that keeps the joint stages carries the joint figure beside them
    for h, hist in enumerate(done.patterns):
        assert hist.statistics.max_shift_over_esd is None
        assert done.for_pattern(h).statistics.max_shift_over_esd == shift
    assert f"max|Δθ|/esd={shift:.3f}" in str(done)

    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments, solver=solver)
    starved = ref.fit(two_patterns, plan=RefinementPlan(
        stages=[Stage("starved", turn_on=TURN_ON, max_iter=1)]))
    assert starved.status == "max_iter"
    assert starved.statistics.max_shift_over_esd > MAX_SHIFT_CONVERGED


# ------------------------------------------------------------- the event log --
def test_a_joint_event_log_partitions_by_histogram(two_patterns, tmp_path):
    """Issue #252's first ask: an event log a reader can split by pattern.

    The joint solve is one solve, so each kind is emitted once per fit, stage
    or evaluation, and a per-pattern fact rides in a ``patterns`` row
    stamped with its ``pattern_index``.
    """
    progress = io.StringIO()
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    result = ref.fit(two_patterns, plan="mccusker_default",
                     events=tmp_path / "joint.jsonl", progress=progress)
    _plot(result, "joint_report_events")
    log = [(e.kind, e.data) for e in read_events(tmp_path / "joint.jsonl")]
    kinds = [k for k, _ in log]
    n_stages = len(result.stages)
    assert kinds[0] == "fit_start" and kinds[-1] == "fit_end"
    assert kinds.count("stage_start") == kinds.count("stage_end") == n_stages
    assert kinds.count("eval") > n_stages

    by_hist: dict[int, list[dict]] = {0: [], 1: []}
    for kind, data in log:
        if kind == "eval":
            continue
        assert data["n_patterns"] == 2, kind
        rows = data["patterns"]
        assert [r["pattern_index"] for r in rows] == [0, 1], kind
        if kind == "stage_end":
            for r in rows:
                by_hist[r["pattern_index"]].append(r)
    for h, rows in by_hist.items():
        assert len(rows) == n_stages
        # the last stage's reading is the as-optimised one, on that stage's
        # compile; the result's is a compile at the answer (WP-1421), so the
        # two differ by the frozen windows alone
        assert rows[-1]["rwp"] == pytest.approx(
            result.patterns[h].statistics.rwp, rel=5e-3)

    start = log[0][1]
    assert start["n_points"] == sum(r["n_points"] for r in start["patterns"])
    ends = [d for k, d in log if k == "stage_end"]
    assert log[-1][1]["rwp"] == result.statistics.rwp
    # the record carries the pooled number each stage_end emitted (WP-1334)
    assert [s.rwp for s in result.stages] == [e["rwp"] for e in ends]
    assert ends[-1]["rwp"] == pytest.approx(result.statistics.rwp,
                                            rel=5e-3)

    # an eval's values align with the most recent stage_start's free paths,
    # and those split by pattern on their ``pattern.<h>.`` scope
    free, last = None, None
    for kind, data in log:
        if kind == "stage_start":
            free = data["free_paths"]
        elif kind == "eval":
            assert len(data["values"]) == len(free)
            last = data
    owned = {h: [p for p in free if p.startswith(f"pattern.{h}.")] for h in (0, 1)}
    assert "pattern.0.instrument.zero_shift" in owned[0]
    assert "pattern.1.instrument.zero_shift" in owned[1]
    assert "phases.0.cell.a" in free            # shared, so bare
    values = dict(zip(free, last["values"], strict=True))
    assert values["phases.0.cell.a"] == pytest.approx(
        result.parameter("phases.0.cell.a").value, rel=1e-6)

    # ``progress=`` reads the same stream: one line per stage
    assert len(progress.getvalue().splitlines()) == n_stages


def test_a_monitoring_hook_that_raises_is_the_callers_to_see(two_patterns):
    """``history/events.py``'s rule: a callback's exception propagates."""
    def hook(event):
        if event["kind"] == "stage_end":
            raise RuntimeError("the caller's own bug")

    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    with pytest.raises(RuntimeError, match="the caller's own bug"):
        ref.fit(two_patterns, plan="mccusker_default", events=hook)


def test_a_raised_joint_fit_closes_the_stream_it_built(two_patterns, tmp_path,
                                                       monkeypatch):
    """A stream built from a path is the fit's to close, on every exit."""
    import rietx.joint as multi_mod

    built = []

    def capture(events):
        stream = as_event_stream(events)
        built.append(stream)
        return stream

    def fail(*_args, **_kw):
        raise RuntimeError("after the last stage")

    monkeypatch.setattr(multi_mod, "as_event_stream", capture)
    monkeypatch.setattr(JointRefinement, "_build_result", fail)
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    with pytest.raises(RuntimeError, match="after the last stage"):
        ref.fit(two_patterns, plan=RefinementPlan(stages=[
            Stage("scale+bkg", ["phases.*.scale", "instrument.background.*"])]),
            events=tmp_path / "joint.jsonl")
    (stream,) = built
    assert stream._fh is None


def test_a_cancelled_joint_stage_is_abandoned(two_patterns):
    """The cooperative cancel, one rank out: the stage in flight leaves no
    trace, and the working state is the last completed stage's."""
    # one tolerance for every stage, so the two-stage prefix below solves its
    # stages exactly as the three-stage plan does (WP-1123's schedule would
    # run "zero" at 1e-6 here and at 1e-9 there)
    plan = RefinementPlan(stages=[
        Stage("scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage("zero", turn_on=["instrument.zero_shift"]),
        Stage("cell", turn_on=["phases.*.cell.*"]),
    ], intermediate_ftol=None,
        shift_over_esd_tol=None)  # a precision check: the 1e-9 stop (WP-2317 R6)
    token = CancelToken()
    log: list[dict] = []

    def hook(event):
        log.append(event)
        data = event["data"]
        if event["kind"] == "eval" and data["stage"] == "cell" and data["n_eval"] == 3:
            token.cancel()

    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    with pytest.raises(RefinementCancelled) as info:
        ref.fit(two_patterns, plan=plan, events=hook, cancel=token)
    exc = info.value
    assert exc.stage == "cell"
    assert [s.name for s in exc.completed_stages] == ["scale+bkg", "zero"]
    assert exc.node_id is None
    assert ref.result_ is None
    tail = [(e["kind"], e["data"].get("status")) for e in log[-2:]]
    assert tail == [("stage_end", "cancelled"), ("fit_end", "cancelled")]

    # the same two stages run to completion land exactly where the cancel left
    structure, instruments = perturbed_inputs()
    done = JointRefinement(structure, instruments)
    # the declared stages' working state; the closing stage is tests/test_closing_stage.py's
    done.fit(two_patterns, plan=RefinementPlan(stages=plan.stages[:2],
                                               intermediate_ftol=None,
                                               closing_window_tol=None,
                                               shift_over_esd_tol=None))
    for h in (0, 1):
        assert (ref.fitted_structures[h].model_dump()
                == done.fitted_structures[h].model_dump())
        assert (ref.fitted_instruments[h].model_dump()
                == done.fitted_instruments[h].model_dump())


def test_a_recorded_joint_fit_is_one_run(two_patterns, tmp_path):
    """Every fit records itself, and a joint fit is one job (WP-1403)."""
    was = runs.set_enabled(True)
    try:
        structure, instruments = perturbed_inputs()
        ref = JointRefinement(structure, instruments)
        result = ref.fit(two_patterns, plan="mccusker_default",
                         telemetry=tmp_path, label="joint LaB6")
    finally:
        runs.set_enabled(was)
    (run,) = runs.discover(tmp_path)
    assert run.status is not None and run.status.state == "done"
    assert run.status.rwp == pytest.approx(result.statistics.rwp)
    assert run.meta is not None and run.meta.label == "joint LaB6"
    summary = (run.path / runs.SUMMARY_FILE).read_text(encoding="utf-8")
    assert summary == str(result)
    # the live view draws one pattern, so a joint run writes no picture
    assert not (run.path / runs.SNAPSHOT_FILE).exists()


# ---------------------------------------------------------------- the report --
def test_each_histogram_gets_its_own_report(two_patterns):
    """Layers 0-2 per pattern, off that pattern's model and curves."""
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    with pytest.raises(RuntimeError, match="fit"):
        ref.report(0)
    result = ref.fit(two_patterns, plan="mccusker_default")
    _plot(result, "joint_report_layers")
    with pytest.raises(IndexError):
        ref.report(2)
    for h in (0, 1):
        report = ref.report(h, plan="mccusker_default")
        assert report.layer1_available
        # one phase, every peak drawn: nothing stands off a reflection
        assert [p for p in report.residual_peaks if p.height_over_sigma > 0
                and abs(p.two_theta - p.reflection_two_theta) > 0.08] == []
        assert report.rwp == result.patterns[h].statistics.rwp
        # the background section reads this pattern's own screen, which
        # the joint result carries ``pattern.<h>.``-scoped
        mine = {k.split(".", 2)[2]: v for k, v in
                result.identifiability.background_absorption.items()
                if k.startswith(f"pattern.{h}.")}
        assert mine
        assert (result.for_pattern(h).identifiability.background_absorption
                == mine)
        assert report.background.worst_absorption == max(mine.values())
    # the joint solve's matrix, over the joint free paths with a unit
    # diagonal (ruled on #1475, 2026-11-17)
    corr = result.identifiability.correlation
    assert corr is not None and corr.paths == list(ref.mtable.free_paths)
    full = corr.matrix()
    assert full.shape == (len(corr.paths),) * 2
    assert np.allclose(np.diag(full), 1.0)
    # no HIGH_CORRELATION fires on this fixture, so the row-for-entry check
    # is the brucite joint fit's (tests/test_suite_alarms.py)
    for h in (0, 1):
        # a view's block, spelled as its parameters are (WP-1341): every free
        # row it lists is in its matrix, no other histogram's row is, and
        # each entry is the joint one
        view = result.for_pattern(h)
        mine = view.identifiability.correlation
        own = f"pattern.{h}."
        joint_of = {p.removeprefix(own): p for p in corr.paths
                    if p.startswith(own) or not p.startswith("pattern.")}
        assert mine.paths == list(joint_of)
        assert {p.path for p in view.parameters if p.vary} <= set(mine.paths)
        assert not any(p.startswith("pattern.") for p in mine.paths)
        for a in mine.paths:
            for b in mine.paths:
                assert mine.rho(a, b) == corr.rho(joint_of[a], joint_of[b])
        # another pattern's own row is not in the view's matrix: the lookup
        # says so, and the joint result's matrix answers it (review of #1475)
        other = f"pattern.{1 - h}.instrument.zero_shift"
        assert other in corr.paths
        with pytest.raises(KeyError, match="is not one of this matrix's paths"):
            mine.rho(mine.paths[0], other)
        corr.rho(joint_of[mine.paths[0]], other)   # the joint matrix has it


def test_a_cancelled_second_fit_leaves_the_first_report_alone(two_patterns):
    """The report reads what its own fit left, never the working table.

    A cancelled fit puts the table back where its stage found it and keeps
    the previous result, so a report reading the live table paired the
    second fit's values with the first fit's models.
    """
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    ref.fit(two_patterns, plan="mccusker_default")
    before = ref.report(0).model_dump()

    token = CancelToken()

    def hook(event):
        data = event["data"]
        if event["kind"] == "stage_start" and data["stage"] == "zero":
            token.cancel()       # read at the second stage's first evaluation

    with pytest.raises(RefinementCancelled):
        ref.fit(two_patterns, plan="mccusker_default", weights=[1.0, 4.0],
                events=hook, cancel=token)
    assert ref.report(0).model_dump() == before


def test_a_view_spells_its_own_rows_as_a_single_fit_does(two_patterns):
    """A per-pattern structural row reaches the report under its bare name.

    ``build_report`` looks parameters up by bare path (the moment arm's esds,
    Layer 2's freed-parameter rows), so a view carrying ``pattern.1.…`` missed
    them, and carried pattern 0's rows beside its own.
    """
    biso = "phases.0.atoms.La.biso"
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(
        structure, instruments,
        declare=Declaration(per_pattern=["phases.*.atoms.*.biso"]))
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("scale+bkg", ["phases.*.scale", "instrument.background.*"]),
        Stage("zero", ["instrument.zero_shift"]),
        Stage("cell", ["phases.*.cell.*"]),
        Stage("width", ["instrument.profile.w"]),
        Stage("b", [biso])]))
    assert result.status == "converged"
    assert all(hr.statistics.rwp < 0.12 for hr in result.patterns)
    _plot(result, "joint_report_view_rows")
    rows = {p.path: p for p in result.parameters}
    assert {f"pattern.0.{biso}", f"pattern.1.{biso}"} <= set(rows)
    for h in (0, 1):
        view = {p.path: p for p in result.for_pattern(h).parameters}
        assert view[biso] == rows[f"pattern.{h}.{biso}"].model_copy(
            update={"path": biso})
        assert not [p for p in view if p.startswith("pattern.")]
        assert "phases.0.cell.b" in view          # a shared (tied) row stays bare
    # a negative index counts from the end, and past either end is refused
    assert result.for_pattern(-1).parameters == result.for_pattern(1).parameters
    for bad in (2, -3):
        with pytest.raises(IndexError):
            result.for_pattern(bad)


def test_a_mode_a_view_leaves_out_holds_little_of_its_paths(two_patterns, monkeypatch):
    """``SOFT_MODE_MIN_LOADING`` lists a mode's paths, and a view keeps a mode by
    its listed paths.  So a mode left out of a view can hold a path of that
    view, or a shared one, at under 1 % of the mode each, and no more.  The
    joint result keeps every mode."""
    from rietx.optimize import identifiability

    def fitted():
        structure, instruments = perturbed_inputs()
        return JointRefinement(structure, instruments).fit(
            two_patterns, plan="mccusker_default")

    result = fitted()
    k, floor = identifiability.soft_modes.__defaults__
    assert floor == identifiability.SOFT_MODE_MIN_LOADING
    monkeypatch.setattr(identifiability.soft_modes, "__defaults__", (k, 0.0))
    whole = fitted().identifiability.soft_modes      # every loading listed
    listed = result.identifiability.soft_modes
    assert [m.eigenvalue for m in whole] == pytest.approx([m.eigenvalue for m in listed])
    left_out = 0
    for h in (0, 1):
        kept = {m.eigenvalue for m in result.for_pattern(h).identifiability.soft_modes}
        assert kept
        for mode, full in zip(listed, whole, strict=True):
            if mode.eigenvalue in kept:
                continue
            left_out += 1
            mine = [v for p, v in full.loadings.items()
                    if p.startswith(f"pattern.{h}.") or not p.startswith("pattern.")]
            assert mine and max(v * v for v in mine) < 0.01
    assert left_out


@pytest.fixture(scope="module")
def size_patterns():
    """test_multi_histogram's WP-1131 pair: one 400 Å specimen, two λ."""
    return [_broadened("lor_size", LAMS[0], 3.0, 24.0, seed=1)[0],
            _broadened("lor_size", LAMS[1], 5.0, 42.0, seed=2)[0]]


def _size(block) -> float:
    (term,) = [t for t in block.terms if t.path.endswith("lor_size")]
    return term.value


def test_the_specimen_size_is_reported_once(size_patterns):
    """One specimen, one size: the same block in every pattern's report.

    Measured 2026-10-12: the joint fit reads 408.82(4.86) Å; the two solo
    arms read 408.71(8.05) and 409.20(6.43) Å.  The joint block is read off
    the shared column at pattern 0's λ, so both reports quote its
    coefficient, never pattern 1's λ-scaled copy.

    The solo arms run the joint fit's window protocol: every stage declares
    the uniform 0.3° slack, so none re-solves.  Since WP-2317 (R7) a solo
    ``width`` stage re-solves on fresh windows (its first windows drop
    3.8 % and 7.5 % of the widened peaks) and reads 400.35 and 401.91 Å
    against the synthesis's 400, where the joint runner does not re-solve
    yet (WP-2317 § Tasks).
    """
    structure, _ = _width_start(LAMS[0])
    instruments = [_width_start(lam)[1] for lam in LAMS]
    ref = JointRefinement(structure, instruments)
    result = ref.fit(size_patterns, plan=_width_plan("lor_size"))
    _plot(result, "joint_report_size")
    joint = result.microstructure[0]
    reports = [ref.report(h) for h in (0, 1)]
    for report in reports:
        (block,) = report.microstructure
        assert [t.coefficient for t in block.terms] == [
            t.coefficient for t in joint.terms]
        assert _size(block) == _size(joint)

    for h, (pattern, lam) in enumerate(zip(size_patterns, LAMS, strict=True)):
        s, ins = _width_start(lam)
        plan = _width_plan("lor_size")
        plan.stages = [dataclasses.replace(st, window_slack_deg=WINDOW_MIN_DEG)
                       for st in plan.stages]
        solo = Refinement(s, ins, history=False).fit(pattern, plan=plan)
        solo.plot(OUT / f"joint_report_size_solo_h{h}.png")
        assert _size(joint) == pytest.approx(_size(solo.microstructure[0]),
                                             rel=0.005)


# ---------------------------------------- INSTRUMENT_WIDTH_HELD, jointly --
def test_a_joint_fit_names_the_instrument_widths_it_held(size_patterns):
    """WP-2028: the joint path reports the instrument width hold (WP-2225).

    The last stage frees the shared ``lor_size`` beside each pattern's X, so
    ``_hold_width_twins_multi`` holds both X and the fit's one finding names
    them as one term with its patterns, as the joint fit lists patterns.  It
    is a fit-level finding, so every pattern's view carries it once.
    """
    structure, _ = _width_start(LAMS[0])
    instruments = [_width_start(lam)[1] for lam in LAMS]
    for ins in instruments:
        ins.profile.x.value = 0.01
    plan = _width_plan("lor_size")
    plan.stages[-1] = dataclasses.replace(
        plan.stages[-1], turn_on=["phases.*.lor_size", "instrument.profile.x"])
    ref = JointRefinement(structure, instruments)
    result = ref.fit(size_patterns, plan=plan, telemetry=False)
    _plot(result, "joint_report_width_held")
    xs = ["pattern.0.instrument.profile.x", "pattern.1.instrument.profile.x"]
    assert result.stages[-1].width_twins_held == {x: ["phases.0.lor_size"] for x in xs}
    (found,) = _codes(result, "INSTRUMENT_WIDTH_HELD")
    assert found.where == [*xs, "phases.0.lor_size"] and found.value == 2.0
    assert ("held the instrument width terms X in every pattern fixed because a "
            "specimen width with the same angular shape was free beside each: "
            "X in every pattern with phases.0.lor_size.") in found.message
    assert "The held values are the ones the fit started from" in found.message
    assert "pattern.0.instrument" not in found.message
    for h in (0, 1):
        assert _codes(result.for_pattern(h), "INSTRUMENT_WIDTH_HELD") == [found]


def test_a_width_held_in_many_patterns_is_one_name_with_a_capped_list():
    """The blind check of WP-2028: a default joint fit holds one copy of a
    width per pattern, so the message grows with the series unless it groups
    them.  Twelve of 33 patterns read as one name, ten listed."""
    from rietx.refine import _instrument_width_held_diagnostics
    from rietx.schemas.results import StageResult

    held = {f"pattern.{h}.instrument.profile.y":
            [f"pattern.{h}.phases.0.lor_strain"] for h in range(12)}
    last = StageResult(name="sample", freed=[], status="converged",
                       n_iterations=1, cost_initial=1.0, cost_final=1.0,
                       width_twins_held=held)
    (found,) = _instrument_width_held_diagnostics([last], n_patterns=33)
    assert ("held the instrument width terms Y in patterns 0, 1, 2, 3, 4, 5, 6, "
            "7, 8, 9 and 2 more fixed") in found.message
    assert (": Y in patterns 0, 1, 2, 3, 4, 5, 6, 7, 8, 9 and 2 more with "
            "phases.0.lor_strain.") in found.message
    assert len(found.where) == 24 and found.value == 12.0


# ------------------------------------------- STAGE_PATH_NOT_FREE, jointly --
def _codes(result, code):
    return [d for d in result.diagnostics if d.code == code]


def _one_stage(patterns, turn_on, *, declare=None):
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments, declare=declare)
    return ref.fit(patterns, plan=RefinementPlan(stages=[
        Stage("only", ["phases.*.scale", *turn_on], max_iter=5)]))


@pytest.mark.parametrize("path, says", [
    # test_params_surface's four, on the same LaB6: B on 6f, La on 1a
    ("phases.0.atoms.B.x", "follows phases.0.atoms.B.dof.0"),
    ("phases.0.atoms.B.y", "is fixed by symmetry or by the model"),
    ("phases.0.atoms.La.z", "is fixed by symmetry or by the model"),
    ("phases.0.cell.b", "follows phases.0.cell.a"),
])
def test_a_joint_plan_naming_a_fixed_literal_says_so(two_patterns, path, says):
    """Issue #803: one finding per path, naming its stage and its patterns.

    The rows are shared, so both tables hold them fixed and the finding is
    one.  ``STAGE_FREED_NOTHING`` stays silent: the literal matched a row in
    both patterns, which is that check's "reached".
    """
    result = _one_stage(two_patterns, [path])
    assert path not in result.stages[0].freed
    (found,) = _codes(result, "STAGE_PATH_NOT_FREE")
    assert found.level == "warning" and found.where == [path]
    assert found.message == (f"Stage 'only' asked for {path}, which {says}, so "
                             "nothing was freed for it in every pattern.")
    if path == "phases.0.cell.b":
        assert found.suggestion.startswith("Free phases.0.cell.a instead")
    assert not _codes(result, "STAGE_PATH_UNKNOWN")
    assert not _codes(result, "STAGE_FREED_NOTHING")


@pytest.mark.parametrize("turn_on", [
    ["phases.0.atoms.B.dof.*"],
    ["phases.*.atoms.*.x"],
    ["instrument.geometry.sample_displacement"],
    ["phases.0.cell.a", "phases.0.cell.b"],
], ids=["dof-glob", "pattern", "instrument-literal", "tie-beside-source"])
def test_a_joint_plan_that_frees_what_it_names_stays_silent(two_patterns, turn_on):
    """#789's silence cases, jointly.  The fifth, a user's own tie, cannot
    arise: a joint fit has no tie verb."""
    result = _one_stage(two_patterns, turn_on)
    assert not _codes(result, "STAGE_PATH_NOT_FREE")


def test_a_per_histogram_row_is_reported_on_its_own_histogram(two_patterns):
    """A cell made per-pattern is one row per table.  A scoped literal
    addresses one of them, and a bare one both, as ``set_vary`` reads them."""
    declare = Declaration(per_pattern=["phases.0.cell.*"])
    scoped = _one_stage(two_patterns, ["pattern.1.phases.0.cell.b"], declare=declare)
    (found,) = _codes(scoped, "STAGE_PATH_NOT_FREE")
    assert found.where == ["pattern.1.phases.0.cell.b"]
    assert found.message.endswith("in pattern 1.")
    assert found.suggestion.startswith("Free pattern.1.phases.0.cell.a instead")

    bare = _one_stage(two_patterns, ["phases.0.cell.b"], declare=declare)
    assert sorted(d.where[0] for d in _codes(bare, "STAGE_PATH_NOT_FREE")) == [
        "pattern.0.phases.0.cell.b", "pattern.1.phases.0.cell.b"]


def test_a_joint_site_glob_that_frees_nothing_says_so(two_patterns):
    """Issue #896's glob on a joint fit (WP-2028): La sits on 1a, every
    coordinate fixed, so ``…atoms.La.dof.*`` matches nothing in any pattern.
    The glob matched no row anywhere, so ``STAGE_FREED_NOTHING`` stays silent
    and this is the one finding."""
    result = _one_stage(two_patterns, ["phases.0.atoms.La.dof.*"])
    (found,) = _codes(result, "STAGE_PATH_NOT_FREE")
    assert found.where == ["phases.0.atoms.La.dof.*"]
    assert found.message == (
        "Stage 'only' asked for phases.0.atoms.La.dof.*, which matches no "
        "parameter, so nothing was freed for it in every pattern. Every "
        "coordinate of phases.0.atoms.La is fixed by its site symmetry, so the "
        "site has no dof rows.")
    assert not _codes(result, "STAGE_FREED_NOTHING")


def test_a_scoped_site_glob_is_answered_as_the_glob_addresses_it(two_patterns):
    """A per-pattern site is a row set per table, so a scoped glob is asked of
    its pattern and the fix keeps its scope.  A scoped glob on a *shared*
    site matches no row, since a shared row goes by its bare name alone, and
    the fix names that bare glob."""
    declare = Declaration(per_pattern=["phases.0.atoms.*"])
    scoped = _one_stage(two_patterns, ["pattern.1.phases.0.atoms.B.?"],
                        declare=declare)
    (found,) = _codes(scoped, "STAGE_PATH_NOT_FREE")
    assert found.message.endswith("so nothing was freed for it in pattern 1.")
    assert "(pattern.1.phases.0.atoms.B.x, " in found.message
    assert found.suggestion == ("Free pattern.1.phases.0.atoms.B.dof.* "
                                "(pattern.1.phases.0.atoms.B.dof.0) instead.")

    shared = _one_stage(two_patterns, ["pattern.1.phases.0.atoms.B.dof.*"])
    (found,) = _codes(shared, "STAGE_PATH_NOT_FREE")
    assert "matches no parameter" in found.message
    assert found.suggestion == ("Free phases.0.atoms.B.dof.* "
                                "(phases.0.atoms.B.dof.0) instead.")


def test_a_scoped_fix_follows_the_rows_it_frees(two_patterns):
    """The site's own path is shared, its ``dof`` rows per pattern: the fix
    keeps the glob's scope, since a bare one would free every pattern's."""
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments, declare=Declaration(
        per_pattern=["phases.*.atoms.*.dof.*"]))
    (found,) = _joint_site_globs(
        [Stage("only", ["pattern.1.phases.0.atoms.B.?"])], ref.mtable)
    assert found.suggestion == ("Free pattern.1.phases.0.atoms.B.dof.* "
                                "(pattern.1.phases.0.atoms.B.dof.0) instead.")


def test_a_caller_tie_is_spared_by_the_joint_plan_reads():
    """A row the caller tied onto a variable moves when a stage names it
    (``set_vary`` frees the variable), so neither plan read reports it, as a
    single fit spares ``Refinement._ties``."""
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    ref.add_variable("b", 0.5)
    ref.tie("phases.0.atoms.B.biso", "vars.b")
    for glob in ("phases.0.atoms.B.bis?", "phases.0.atoms.B.biso"):
        stages = [Stage("only", [glob])]
        assert not (_joint_site_globs(stages, ref.mtable)
                    + _joint_fixed_literals(stages, ref.mtable))


def test_a_joint_site_glob_that_frees_its_site_stays_silent(two_patterns):
    declare = Declaration(per_pattern=["phases.0.atoms.*"])
    for turn_on, dec in ((["phases.0.atoms.B.dof.*"], None),
                         (["pattern.1.phases.0.atoms.B.dof.*"], declare)):
        assert not _codes(_one_stage(two_patterns, turn_on, declare=dec),
                          "STAGE_PATH_NOT_FREE")


# ------------------------------------------------------------ WP-2028 -----
# A joint fit's guards and findings read every pattern.  Each test below
# was run on main 12f459e5 first and failed there; the controls pass on both.

def _biso_fit(patterns, b0, b1, *, per_histogram=True):
    """A one-stage joint fit with La's B set to ``b0`` in pattern 0's start
    and ``b1`` in pattern 1's, per pattern unless ``per_histogram`` is
    off (then both must agree).  B is never freed, so the value the guard
    reads is the one set here."""
    structure, instruments = perturbed_inputs()
    other = structure.model_copy(deep=True)
    structure.phases[0].atoms[0].biso.value = b0
    other.phases[0].atoms[0].biso.value = b1
    declare = (Declaration(per_pattern=["phases.0.atoms.*.biso"])
               if per_histogram else None)
    ref = JointRefinement([structure, other], instruments, declare=declare)
    return ref.fit(patterns, plan=RefinementPlan(stages=[
        Stage("only", ["phases.*.scale", "instrument.background.*"],
              max_iter=5)]))


@pytest.mark.parametrize("b0, b1, code, where", [
    # the WP's test: the bad value in pattern 1 alone
    (0.5, -0.5, "BISO_NEGATIVE", ["pattern.1.phases.0.atoms.La.biso"]),
    (0.5, 60.0, "BISO_UNUSUALLY_LARGE", ["pattern.1.phases.0.atoms.La.biso"]),
    # the positive arm: pattern 0 alone, which main already read
    (-0.5, 0.5, "BISO_NEGATIVE", ["pattern.0.phases.0.atoms.La.biso"]),
    # both: one finding per path, so two here
    (-0.5, -0.4, "BISO_NEGATIVE", ["pattern.0.phases.0.atoms.La.biso",
                                   "pattern.1.phases.0.atoms.La.biso"]),
], ids=["negative-in-1", "large-in-1", "negative-in-0", "negative-in-both"])
def test_a_specimen_guard_fires_on_the_histogram_that_holds_the_value(
        two_patterns, b0, b1, code, where):
    result = _biso_fit(two_patterns, b0, b1)
    assert sorted(p for d in _codes(result, code) for p in d.where) == where
    for d in _codes(result, code):
        assert d.where[0] in d.message


def test_a_shared_biso_is_named_once_and_a_clean_pair_names_nothing(two_patterns):
    shared = _biso_fit(two_patterns, -0.5, -0.5, per_histogram=False)
    (found,) = _codes(shared, "BISO_NEGATIVE")
    assert found.where == ["phases.0.atoms.La.biso"]
    clean = _biso_fit(two_patterns, 0.5, 0.5)
    assert not _codes(clean, "BISO_NEGATIVE")
    assert not _codes(clean, "BISO_UNUSUALLY_LARGE")


def _shared_biso_two_cells(patterns, biso, cell1_scale):
    """A joint fit whose B is shared and whose cell is per pattern:
    pattern 1's cell is ``cell1_scale`` times pattern 0's along a, so its
    volume per atom, and with it the Lindemann bound, is larger."""
    structure, instruments = perturbed_inputs()
    other = structure.model_copy(deep=True)
    structure.phases[0].atoms[0].biso.value = biso
    other.phases[0].atoms[0].biso.value = biso
    other.phases[0].cell.a.value *= cell1_scale
    other.phases[0].cell.b.value = other.phases[0].cell.c.value = other.phases[0].cell.a.value  # the cell's ties follow a
    ref = JointRefinement(
        [structure, other], instruments,
        declare=Declaration(per_pattern=["phases.0.cell.*"]))
    return ref.fit(patterns, plan=RefinementPlan(stages=[
        Stage("only", ["phases.*.scale", "instrument.background.*"],
              max_iter=5)]))


def test_a_shared_biso_is_tested_against_the_loosest_cell(two_patterns):
    """#1205 ruling: a B read against several cells fires only past the
    loosest bound, naming that pattern.  Pattern 0's cell alone would
    flag B = 20 here; pattern 1's larger cell admits it."""
    admitted = _shared_biso_two_cells(two_patterns, 20.0, 3.0)
    far = _shared_biso_two_cells(two_patterns, 20.0, 1.0)
    # the control: equal cells, pattern 0's bound is the bound, B is flagged
    assert _codes(far, "BISO_UNUSUALLY_LARGE")
    # a cell large enough that its bound admits the B: nothing fires
    assert not _codes(admitted, "BISO_UNUSUALLY_LARGE")
    past = _shared_biso_two_cells(two_patterns, 400.0, 1.5)
    (found,) = _codes(past, "BISO_UNUSUALLY_LARGE")
    assert found.where == ["phases.0.atoms.La.biso"]
    assert "loosest of 2" in found.message
    assert "pattern 1" in found.message


def test_a_joint_cell_driven_out_of_its_window_names_its_coefficient(
        two_patterns, monkeypatch):
    """The joint twin of ``refine._vars_driven_cell_escapes`` (review of #385
    finding 1).  A parametric cell is a dependent of its ``vars.`` columns,
    so the joint reset, which reads free cell columns, cannot see it walk.
    The walk is forced here: the solve's answer is moved 30 % along
    ``vars.a_0`` before the stage commits it, outside the ±15 % window."""
    import dataclasses

    import numpy as np

    from rietx import joint
    from rietx.schemas.parametric import CoordinateTable, ParametricEquation

    real = joint.run_multi_least_squares
    calls = []

    def walked(models, mtable, **kw):
        out = real(models, mtable, **kw)
        calls.append(kw.get("stage"))
        if len(calls) > 1:      # the first solve walks, nothing after it
            return out
        theta = np.array(out.theta, dtype=float)
        theta[mtable.free_paths.index("vars.a_0")] *= 1.3
        return dataclasses.replace(out, theta=theta)

    monkeypatch.setattr(joint, "run_multi_least_squares", walked)
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(
        structure, instruments,
        coordinates=CoordinateTable(columns={"T": [300.0, 500.0]},
                                    units={"T": "K"}),
        declare=Declaration(parametric=[
            ParametricEquation(name="a", target="phases.0.cell.a",
                               basis="polynomial", terms=[[], ["T"]])]))
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("only", ["phases.*.scale", "vars.*"], max_iter=3)]))
    (found,) = _codes(result, "CELL_RUNAWAY")
    assert "vars.a_0" in found.where
    assert {"pattern.0.phases.0.cell.a", "pattern.1.phases.0.cell.a"} <= set(found.where)
    assert "vars.a_0 drives" in found.message
    assert "not put back" in found.message


def test_a_joint_cell_inside_its_window_names_nothing(two_patterns):
    """The control: the same parametric fit, unwalked."""
    from rietx.schemas.parametric import CoordinateTable, ParametricEquation

    structure, instruments = perturbed_inputs()
    ref = JointRefinement(
        structure, instruments,
        coordinates=CoordinateTable(columns={"T": [300.0, 500.0]},
                                    units={"T": "K"}),
        declare=Declaration(parametric=[
            ParametricEquation(name="a", target="phases.0.cell.a",
                               basis="polynomial", terms=[[], ["T"]])]))
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("only", ["phases.*.scale", "vars.*"], max_iter=3)]))
    assert not _codes(result, "CELL_RUNAWAY")


def _vanished_phase_fit():
    """test_held_phase's series shape: pattern 0 lacks the second phase,
    pattern 1 has it, every phase path per pattern."""
    import rietx as rx
    from tests.test_held_phase import _absent_phase_inputs, _pattern_with_both_phases
    from tests.test_held_phase import synthesize as one_phase

    blind, ins = _absent_phase_inputs()
    seen = blind.model_copy(deep=True)
    seen.phases[1].scale.value = blind.phases[0].scale.value
    ref = rx.JointRefinement(
        [blind, seen], [ins, ins.model_copy(deep=True)],
        declare=Declaration(per_pattern=["phases.*"]))
    result = ref.fit([one_phase(), _pattern_with_both_phases()],
                     plan=rx.RefinementPlan(stages=[
                         rx.Stage("scale_bkg", ["phases.*.scale",
                                                "instrument.background.*"]),
                         rx.Stage("cell", ["phases.*.cell.*"])]))
    return ref, result


@pytest.fixture(scope="module")
def vanished_phase_fit():
    return _vanished_phase_fit()


def test_a_hold_made_in_some_patterns_is_named_with_its_count(vanished_phase_fit):
    _, result = vanished_phase_fit
    assert result.stages[-1].held == ["pattern.0.phases.1.cell.a"]
    (found,) = _codes(result, "PHASE_HELD_IN_PATTERNS")
    assert found.level == "info"
    assert found.where == ["pattern.0.phases.1.cell.a"]
    assert found.value == 1.0
    assert "held in 1 of 2 patterns (pattern 0)" in found.message
    # the phase is seen by the joint fit, so the joint code stays silent
    assert not _codes(result, "PHASE_UNCONSTRAINED")


def test_a_fit_that_held_nothing_per_pattern_names_nothing(two_patterns):
    result = _one_stage(two_patterns, ["phases.*.cell.*"],
                        declare=Declaration(per_pattern=["phases.*"]))
    assert not _codes(result, "PHASE_HELD_IN_PATTERNS")


def test_a_histogram_view_keeps_its_reflections_and_structure_r(two_patterns):
    """WP-1986's gap: ``for_pattern`` copied ``ticks`` alone."""
    result = _one_stage(two_patterns, [])
    for h, hr in enumerate(result.patterns):
        view = result.for_pattern(h)
        assert hr.tick_hkl and view.tick_hkl == hr.tick_hkl
        assert hr.phase_agreement
        assert view.phase_agreement == hr.phase_agreement
    # the top level mirrors pattern 0, its ticks and their labels together
    assert result.ticks == result.patterns[0].ticks
    assert result.tick_hkl == result.patterns[0].tick_hkl


def test_a_histogram_view_carries_the_fit_findings_that_name_it(vanished_phase_fit):
    """A finding scoped to pattern h sits beside h's own; pattern 1's
    view does not carry pattern 0's hold."""
    _, result = vanished_phase_fit
    zero = [d.code for d in result.for_pattern(0).diagnostics]
    one = [d.code for d in result.for_pattern(1).diagnostics]
    assert zero.count("PHASE_HELD_IN_PATTERNS") == 1
    assert "PHASE_HELD_IN_PATTERNS" not in one


def test_a_stage_that_freed_nothing_in_a_histogram_reaches_its_view(two_patterns):
    """``STAGE_FREED_NOTHING``'s ``value`` is the pattern's index."""
    from rietx.schemas.instrument import BackgroundChebyshev

    structure, instruments = perturbed_inputs()
    # a fourth term on pattern 0 alone, so the literal reaches only it
    instruments[0].background = BackgroundChebyshev.with_terms(4)
    ref = JointRefinement(structure, instruments)
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("only", ["instrument.background.c3"], max_iter=3)]))
    (top,) = _codes(result, "STAGE_FREED_NOTHING")
    assert top.value == 1.0
    assert not [d for d in result.for_pattern(0).diagnostics
                if d.code == "STAGE_FREED_NOTHING"]
    assert [d for d in result.for_pattern(1).diagnostics
            if d.code == "STAGE_FREED_NOTHING"] == [top]


def test_a_stage_that_freed_nothing_lists_the_histogram_through_parameters(two_patterns):
    """#1270's follow-up: the suggestion's listing is the public read-only one.

    It names ``ref.parameters()``, not the internal ``ref.mtable``, and the
    expression it prints runs as written on the fit it came from, listing the
    passed-over pattern's own rows under the names a stage accepts.
    """
    from rietx.schemas.instrument import BackgroundChebyshev

    structure, instruments = perturbed_inputs()
    instruments[0].background = BackgroundChebyshev.with_terms(4)
    ref = JointRefinement(structure, instruments)
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("only", ["instrument.background.c3"], max_iter=3)]))
    (top,) = _codes(result, "STAGE_FREED_NOTHING")
    assert "mtable" not in top.suggestion
    expression = top.suggestion.split(" with ", 1)[1].split(" and add", 1)[0]
    assert expression.startswith("[r.path for r in ref.parameters()")
    listed = eval(expression, {"ref": ref})  # noqa: S307 — the package's own text
    assert listed and all(p.startswith("pattern.1.") for p in listed)
    assert "pattern.1.instrument.background.c0" in listed
    assert "pattern.1.instrument.background.c3" not in listed


def test_a_fit_level_finding_appears_once_in_every_view(two_patterns):
    """The FIT findings a reader of one pattern must see
    (``SCALE_B_INSEPARABLE``, ``PARAMETRIC_OUT_OF_RANGE``,
    ``PARAMETRIC_FORM_REJECTED``, ``STAGE_PATH_UNKNOWN``) are copied once
    into each view, never once per pattern."""
    result = _one_stage(two_patterns, ["phases.0.no_such_path"])
    (top,) = _codes(result, "STAGE_PATH_UNKNOWN")
    for h in range(2):
        mine = [d for d in result.for_pattern(h).diagnostics
                if d.code == "STAGE_PATH_UNKNOWN"]
        assert mine == [top]


# ------------------------------------------- WP-2028, review round 1 -----

def test_a_phase_held_in_every_pattern_is_unconstrained_not_held_in_patterns():
    """Two patterns, neither showing phase 1, its structure per pattern:
    ``PHASE_UNCONSTRAINED`` says it, and ``PHASE_HELD_IN_PATTERNS`` (a hold
    in *some* patterns) does not repeat it (review of #1128, item 1)."""
    import rietx as rx
    from tests.test_held_phase import _absent_phase_inputs
    from tests.test_held_phase import synthesize as one_phase

    blind, ins = _absent_phase_inputs()
    ref = rx.JointRefinement(
        [blind, blind.model_copy(deep=True)], [ins, ins.model_copy(deep=True)],
        declare=Declaration(per_pattern=["phases.*"]))
    result = ref.fit([one_phase(), one_phase()], plan=rx.RefinementPlan(stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("cell", ["phases.*.cell.*"])]))
    assert result.stages[-1].held        # the control: something was held
    assert _codes(result, "PHASE_UNCONSTRAINED")
    assert not _codes(result, "PHASE_HELD_IN_PATTERNS")
    for h in range(2):
        assert not [d for d in result.for_pattern(h).diagnostics
                    if d.code == "PHASE_HELD_IN_PATTERNS"]


def _hold_stub(held, ridge, n):
    from types import SimpleNamespace as NS
    last = NS(held=held, scale_b_held=ridge, name="cell", held_reach={},
              width_twins_held={})
    table = NS(parametric=[], n_patterns=n,
               _owner=lambda p: int(p.split(".")[1]) if p.startswith("pattern.")
               else None)
    structure = NS(phases=[NS(name="A"), NS(name="B")])
    return [last], table, structure


@pytest.mark.parametrize("leaf, ridge_phases, fires", [
    ("adp.1", {0}, False),      # an anisotropic column the ridge took
    ("biso", {0}, False),       # the isotropic one, as before
    ("u12", {0}, False),
    ("adp.1", set(), True),     # control: not a ridge hold
    ("cell.a", {0}, True),      # control: a ridge hold takes displacements only
])
def test_the_ridge_exclusion_reads_the_displacement_columns_refine_does(
        leaf, ridge_phases, fires):
    from rietx.joint import _per_pattern_hold_diagnostics

    held = [f"pattern.0.phases.0.atoms.La.{leaf}"]
    stages, table, structure = _hold_stub(held, ridge_phases, 3)
    assert bool(_per_pattern_hold_diagnostics(stages, table, structure)) is fires


def test_an_adp_site_is_scoped_by_the_columns_that_move_it():
    """``adp.k`` is what a joint fit frees; ``u11`` merely follows it (review
    of #1128, item 3)."""
    from types import SimpleNamespace as NS

    from rietx.joint import _row_shared, _specimen_path

    per_adp = NS(sharing=SharingMap(per_histogram=["phases.*.atoms.*.adp.*"]))
    assert _specimen_path(per_adp, 1, "phases.0.atoms.La") == "pattern.1.phases.0.atoms.La"
    plain = NS(sharing=SharingMap())
    assert _specimen_path(plain, 1, "phases.0.atoms.La") == "phases.0.atoms.La"
    # a follower row is its source's, not its own name's
    u11 = NS(path="phases.0.atoms.La.u11",
             tie=NS(terms=(("phases.0.atoms.La.adp.0", 1.0),)))
    assert not _row_shared(per_adp, u11)
    assert _row_shared(plain, u11)
    assert _row_shared(plain, NS(path="phases.0.cell.a", tie=None))


def test_an_occupancy_above_one_in_one_histograms_copy_is_named(two_patterns):
    """Review of #1128, item 4: ``OCCUPANCY_ABOVE_ONE`` read pattern 0."""
    structure, instruments = perturbed_inputs()
    other = structure.model_copy(deep=True)
    structure.phases[0].atoms[0].occ.value = 0.5
    other.phases[0].atoms[0].occ.value = 1.4

    def fit(declare):
        ref = JointRefinement(
            [structure.model_copy(deep=True), other.model_copy(deep=True)],
            instruments, declare=declare)
        return ref.fit(two_patterns, plan=RefinementPlan(stages=[
            Stage("occ", ["phases.*.scale", "instrument.background.*",
                          "phases.0.atoms.La.occ"], max_iter=2)]))

    own = fit(Declaration(per_pattern=["phases.0.atoms.*.occ"]))
    (found,) = _codes(own, "OCCUPANCY_ABOVE_ONE")
    assert found.where == ["pattern.1.phases.0.atoms.La.occ"]
    assert "pattern 1" in found.message


# --------------------------------------- WP-2028, review round 2 (item 7) --

def _blind_pattern_fit(*, free_cell: bool):
    """The vanished-phase pair with pattern 0 cut to 3-4°, where no line of
    either phase lies, so pattern 0 holds both scales (WP-1958, #1103) while
    pattern 1 sees both: the joint fit sees every phase."""
    import rietx as rx
    from tests.test_held_phase import (
        _absent_phase_inputs,
        _pattern_with_both_phases,
    )
    from tests.test_held_phase import synthesize as one_phase

    blind, ins = _absent_phase_inputs()
    seen = blind.model_copy(deep=True)
    seen.phases[1].scale.value = blind.phases[0].scale.value
    ref = rx.JointRefinement(
        [blind, seen], [ins, ins.model_copy(deep=True)],
        declare=Declaration(per_pattern=["phases.*"]))
    stages = [rx.Stage("scale_bkg", ["phases.*.scale",
                                     "instrument.background.*"])]
    if free_cell:
        stages.append(rx.Stage("cell", ["phases.*.cell.*"]))
    return ref.fit([one_phase(), _pattern_with_both_phases()],
                   plan=rx.RefinementPlan(stages=stages),
                   two_theta_limits=[(3.0, 4.0), None])


@pytest.fixture(scope="module")
def scale_only_hold():
    return _blind_pattern_fit(free_cell=False)


def test_a_scale_held_in_one_pattern_is_named_once_with_its_pattern(
        scale_only_hold):
    """Review of #1128, round 2, item 7: #1103's ``PHASE_UNCONSTRAINED`` is
    silent while another pattern sees the phase, and this record dropped
    ``.scale`` rows, so nothing said pattern 0 held only a scale."""
    result = scale_only_hold
    assert result.stages[-1].held == ["pattern.0.phases.0.scale",
                                      "pattern.0.phases.1.scale"]
    assert not _codes(result, "PHASE_UNCONSTRAINED")
    found = _codes(result, "PHASE_HELD_IN_PATTERNS")
    assert [d.where for d in found] == [["pattern.0.phases.0.scale"],
                                        ["pattern.0.phases.1.scale"]]
    for d in found:
        assert d.value == 1.0
        assert "held in 1 of 2 patterns (pattern 0)" in d.message
        assert "own scale keeps the value handed in" in d.message
        assert "structure" not in d.message
    # the pattern that holds it is the one whose fraction is absent
    assert all(x.weight_fraction is None
               for x in result.for_pattern(0).qpa.phases)
    assert all(x.weight_fraction is not None
               for x in result.for_pattern(1).qpa.phases)


def test_a_scale_and_its_structure_held_together_are_one_finding_per_phase():
    result = _blind_pattern_fit(free_cell=True)
    found = _codes(result, "PHASE_HELD_IN_PATTERNS")
    assert [d.where for d in found] == [
        ["pattern.0.phases.0.cell.a", "pattern.0.phases.0.scale"],
        ["pattern.0.phases.1.cell.a", "pattern.0.phases.1.scale"]]
    for d in found:
        assert "structure (1 row)" in d.message
        assert "own scale keeps the value handed in" in d.message


def test_a_blank_patterns_instrument_hold_is_named(two_patterns):
    """WP-2049's hold, named (WP-2028).  Pattern 1 holds no LaB6 at all, so its
    own zero shift and Caglioti terms are held; the structure is shared and
    pattern 0 sees it, so neither PHASE_UNCONSTRAINED nor a phase's own
    PHASE_HELD_IN_PATTERNS fires, and before this nothing named the rows."""
    blank = synthesize(0.71070, 6.0, 46.0, scale=1e-12, zero=-0.010,
                       bkg=[70.0, 5.0, -2.0], seed=2)
    structure, instruments = perturbed_inputs()
    result = JointRefinement(structure, instruments).fit(
        [two_patterns[0], blank], plan=RefinementPlan(stages=[
            Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
            Stage("cell", ["phases.*.cell.*", "instrument.zero_shift"]),
            Stage("widths", ["instrument.profile.u", "instrument.profile.v",
                             "instrument.profile.w"])]), telemetry=False)
    _plot(result, "joint_report_blank_pattern")
    rows = ["pattern.1.instrument.zero_shift", "pattern.1.instrument.profile.u",
            "pattern.1.instrument.profile.v", "pattern.1.instrument.profile.w"]
    assert result.stages[-1].held == rows
    assert not _codes(result, "PHASE_UNCONSTRAINED")
    (found,) = _codes(result, "PHASE_HELD_IN_PATTERNS")
    assert found.where == rows and found.value == 1.0 and found.level == "info"
    assert found.message == (
        "No phase was seen in 1 of 2 patterns (pattern 1), so stage 'widths' "
        "held its own instrument parameters reaching a pattern only through "
        "phase peaks: instrument.zero_shift, instrument.profile.u, "
        "instrument.profile.v, instrument.profile.w.  They keep the values the "
        "stage started from and carry no esd there.")
    assert _codes(result.for_pattern(1), "PHASE_HELD_IN_PATTERNS") == [found]
    assert not _codes(result.for_pattern(0), "PHASE_HELD_IN_PATTERNS")


@pytest.mark.parametrize("held, n, fires", [
    (["pattern.0.phases.0.scale"], 2, True),
    (["pattern.0.phases.0.scale", "pattern.1.phases.0.scale"], 2, False),  # every pattern
    (["phases.0.scale"], 2, False),                  # shared: PHASE_UNCONSTRAINED's
    (["pattern.0.phases.0.scale", "pattern.1.phases.0.cell.a"], 3, True),  # union of patterns
])
def test_the_scale_rows_count_toward_the_patterns_a_phase_was_held_in(
        held, n, fires):
    from rietx.joint import _per_pattern_hold_diagnostics

    stages, table, structure = _hold_stub(held, set(), n)
    found = _per_pattern_hold_diagnostics(stages, table, structure)
    assert bool(found) is fires
    if fires and held[-1].startswith("pattern.1"):
        assert found[0].value == 2.0 and len(found) == 1


# ----------------------------- WP-2028, a joint parameters() (#1205, 3) -----
# The maintainer's ruling: read-only, the single fit's ``ParameterRow``, paths
# as the joint table spells them.  The per-pattern cell ``a`` makes ``b``
# and ``c`` tied rows whose source is per pattern, the one case where the
# result's spelling (``row_path``) and ``_canonical`` part.

PER_A = Declaration(per_pattern=["phases.0.cell.a"])


def _joint(declare=None):
    structure, instruments = perturbed_inputs()
    return JointRefinement(structure, instruments, declare=declare)


@pytest.mark.parametrize("declare", [None, PER_A], ids=["default", "per-a"])
def test_every_joint_parameter_row_round_trips_through_the_joint_names(declare):
    ref = _joint(declare)
    mt = ref.mtable
    rows = ref.parameters()
    paths = [r.path for r in rows]
    assert len(paths) == len(set(paths))
    # one row per name the joint result gives a table entry, none missing
    assert set(paths) == {mt.row_path(h, e) for h, t in enumerate(mt.tables)
                          for e in t.entries}
    known = mt.known_paths()
    for r in rows:
        assert r.path in known and not mt.unknown_paths([r.path]), r.path
        owner = mt._owner(r.path)
        if owner is None:   # shared: every table's copy answers to it
            for h, t in enumerate(mt.tables):
                (e,) = [e for e in t.entries if e.path == r.path]
                assert mt.row_path(h, e) == r.path
        else:               # one pattern's: its own table, and no other
            bare = mt._unscope(owner, r.path)
            (e,) = [e for e in mt.tables[owner].entries if e.path == bare]
            assert mt.row_path(owner, e) == r.path
            assert all(mt._unscope(h, r.path) is None
                       for h in range(mt.n_patterns) if h != owner)
        if r.tie is not None:
            assert set(r.tie.sources) <= set(paths), r.path
        assert r.esd is None            # no fit yet
    # shared once, per-pattern once per pattern
    assert paths.count("phases.0.atoms.La.biso") == 1
    assert "instrument.zero_shift" not in paths
    assert {"pattern.0.instrument.zero_shift", "pattern.1.instrument.zero_shift"} <= set(paths)
    if declare is PER_A:
        assert "phases.0.cell.b" not in paths
        (b1,) = [r for r in rows if r.path == "pattern.1.phases.0.cell.b"]
        assert b1.tie.sources == ["pattern.1.phases.0.cell.a"]
        assert b1.held_because == "tied: = 1·pattern.1.phases.0.cell.a"
    else:
        assert paths.count("phases.0.cell.b") == 1


@pytest.mark.parametrize("declare", [None, PER_A], ids=["default", "per-a"])
def test_joint_parameters_carry_the_fits_values_and_esds(two_patterns, declare):
    ref = _joint(declare)
    result = ref.fit(two_patterns, plan=RefinementPlan(stages=[
        Stage("only", TURN_ON, max_iter=8)]))
    rows = {r.path: r for r in ref.parameters()}
    assert result.parameters
    for p in result.parameters:
        assert rows[p.path].value == p.value, p.path
        assert rows[p.path].esd == p.stderr, p.path
    measured = {p.path for p in result.parameters if p.stderr is not None}
    assert measured and {p for p, r in rows.items() if r.esd is not None} == measured
    # the per-pattern rows hold each pattern's own value
    if declare is PER_A:
        a = [rows[f"pattern.{h}.phases.0.cell.{x}"].value
             for h in (0, 1) for x in "ab"]
        assert a[0] == a[1] and a[2] == a[3]


def test_a_shared_row_reports_the_window_the_solver_enforces():
    """Two patterns that disagree about a shared bound: the row is the tighter.

    Per-pattern starts may declare different windows for one shared path, and
    the solver holds their intersection (``params/multi.py``'s column build),
    so reading pattern 0's ``lo``/``hi`` would show a window the fit never
    allows (Yue's review of #1270, item 1).  The wavelengths differ too, so
    the case also runs through ``size_value_scales``, which scales a stored cap
    with its pattern's value: the row must be in the shared column's units.
    Pinned against the solver's own column: free the size, and the row equals
    ``mtable.bounds()`` at it.
    """
    path = "phases.0.lor_size"
    structures = [_width_start(lam)[0] for lam in LAMS]
    structures[0].phases[0].lor_size.max = 10.0
    structures[1].phases[0].lor_size.max = 7.0
    instruments = [_width_start(lam)[1] for lam in LAMS]
    ref = JointRefinement(structures, instruments)
    mt = ref.mtable
    assert mt.value_scales[1][path] != 1.0       # two wavelengths, as in WP-1131
    (row,) = [r for r in ref.parameters() if r.path == path]
    assert row.hi == pytest.approx(7.0)          # pattern 0's 10.0 is not the answer
    mt.set_vary([path], True)
    lo, hi = mt.bounds()
    k = mt.free_paths.index(path)
    assert (row.lo, row.hi) == (lo[k], hi[k])


def test_both_parameters_listings_build_a_row_in_one_place(monkeypatch):
    """``Refinement`` and the joint fit make every row through ``_parameter_row``.

    Yue's review of #1270, item 2: a second copy of the field list is where the
    next ``Entry`` field gets wired in one fit and left at its default in the
    other.  The builder copies ``dataclasses.fields(Entry)`` by name, so a row
    built there cannot miss one; this pins that no listing builds a row beside it.
    """
    import sys
    multi_mod = sys.modules["rietx.joint"]
    refine_mod = sys.modules["rietx.refine"]   # ``rietx.refine`` the name is the function
    built: list[str] = []
    real = refine_mod._parameter_row

    def spy(e, **kw):
        built.append(e.path)
        return real(e, **kw)

    monkeypatch.setattr(refine_mod, "_parameter_row", spy)
    monkeypatch.setattr(multi_mod, "_parameter_row", spy)
    structure, ins = perturbed_inputs()[0], perturbed_inputs()[1][0]
    single = Refinement(structure, ins).parameters()
    assert len(built) == len(single) > 0
    built.clear()
    joint = _joint().parameters()
    assert len(built) == len(joint) > 0


def test_stage_path_unknown_names_the_joint_parameters(two_patterns):
    result = _one_stage(two_patterns, ["phases.0.cell.aa"])
    (found,) = _codes(result, "STAGE_PATH_UNKNOWN")
    assert "ref.parameters() lists every path" in found.suggestion
    assert "mtable" not in found.suggestion


def test_a_tied_row_copied_from_the_listing_is_answered(two_patterns):
    """``pattern.1.phases.0.cell.b`` is a row ``parameters()`` prints.  Named in
    a stage it is a tied row, so ``STAGE_PATH_NOT_FREE`` answers it with its
    pattern's source.  On main it was ``STAGE_PATH_UNKNOWN``, a typo report
    for a path the result itself spells."""
    result = _one_stage(two_patterns, ["pattern.1.phases.0.cell.b"], declare=PER_A)
    assert not _codes(result, "STAGE_PATH_UNKNOWN")
    (found,) = _codes(result, "STAGE_PATH_NOT_FREE")
    assert found.where == ["pattern.1.phases.0.cell.b"]
    assert found.message.endswith("in pattern 1.")
    assert found.suggestion.startswith("Free pattern.1.phases.0.cell.a instead")


def test_a_locked_joint_literal_points_at_held_because(two_patterns):
    """The joint branch of ``STAGE_PATH_NOT_FREE`` had no listing to name."""
    result = _one_stage(two_patterns, ["phases.0.cell.alpha"])
    (found,) = _codes(result, "STAGE_PATH_NOT_FREE")
    assert found.suggestion == "Read held_because for this row in ref.parameters()."
    (row,) = [r for r in _joint().parameters() if r.path == "phases.0.cell.alpha"]
    assert row.held_because


# ------------------------- WP-2028, the joint screens (#1205, ruling 2) -----
# The tables ``check_guards`` builds after its loop run on the joint matrix,
# since that is what was solved; the declared-peak screen runs per pattern,
# since a declared peak is one instrument's.

def _screened_fit(patterns, *, peak_in=None):
    """The LaB6 pair, cell, scales, backgrounds and zeros free, with a declared
    peak at 30° in pattern ``peak_in``'s instrument alone (both ranges hold
    30°), freed by a glob that reaches only that pattern."""
    from tests.test_extra_components import make_peak

    structure, instruments = perturbed_inputs()
    turn_on = list(TURN_ON)
    if peak_in is not None:
        instruments[peak_in].extra_components = [make_peak(center=30.0, area=50.0)]
        turn_on.append("instrument.extra_components.*")
    ref = JointRefinement(structure, instruments)
    result = ref.fit(patterns, plan=RefinementPlan(stages=[
        Stage("only", turn_on, max_iter=10)]))
    return ref, result


@pytest.fixture(scope="module")
def screened(two_patterns):
    return _screened_fit(two_patterns, peak_in=1)


def test_the_joint_matrix_tables_reach_the_result_and_every_report(screened):
    ref, result = screened
    free = set(ref.mtable.free_paths)
    ident = result.identifiability
    assert ident.top_correlations and ident.soft_modes
    # named by the joint columns: a shared row bare, a pattern's own scoped
    for c in ident.top_correlations:
        assert {c.path_a, c.path_b} <= free
    rhos = [abs(c.rho) for c in ident.top_correlations]
    assert rhos == sorted(rhos, reverse=True) and rhos[0] <= 1.0
    eig = [m.eigenvalue for m in ident.soft_modes]
    assert eig == sorted(eig)
    for m in ident.soft_modes:
        assert set(m.loadings) <= free
    # the joint matrix shows what no pattern's own rows can: one mode
    # joining a shared column to both patterns' own
    assert any(any(not p.startswith("pattern.") for p in m.loadings)
               and {p.split(".")[1] for p in m.loadings
                    if p.startswith("pattern.")} == {"0", "1"}
               for m in ident.soft_modes)

    for h in (0, 1):
        view = result.for_pattern(h).identifiability
        own = f"pattern.{h}."

        def spelt(p, own=own):
            return p[len(own):] if p.startswith(own) else p

        # a view keeps each entry touching its own rows or a shared one, its
        # own rows unscoped; an entry of another pattern's own rows alone goes
        def other(p, h=h):
            return p.startswith("pattern.") and not p.startswith(f"pattern.{h}.")

        assert [(c.path_a, c.path_b, c.rho) for c in view.top_correlations] == [
            (spelt(c.path_a), spelt(c.path_b), c.rho)
            for c in ident.top_correlations
            if not (other(c.path_a) and other(c.path_b))]
        assert [m.loadings for m in view.soft_modes] == [
            {spelt(k): v for k, v in m.loadings.items()}
            for m in ident.soft_modes if not all(other(k) for k in m.loadings)]
        assert not any(p.startswith(own) for c in view.top_correlations
                       for p in (c.path_a, c.path_b))
        evidence = ref.report(h).identifiability
        assert evidence.top_correlations == view.top_correlations
        assert evidence.soft_modes == view.soft_modes


def test_a_view_drops_another_patterns_own_modes_and_pairs(screened):
    """Yue's round 2 on #1272: pattern 1's report quoted the Caglioti
    degeneracy of pattern 0's instrument.  A pair or mode whose every row is
    another pattern's own is dropped; one that joins a shared row to a
    pattern's own is kept in that pattern's view."""
    _, result = screened
    ident = result.identifiability
    pair, mode = ident.top_correlations[0], ident.soft_modes[0]
    crafted = ident.model_copy(update={
        "top_correlations": [
            pair.model_copy(update={"path_a": "pattern.0.instrument.profile.u",
                                    "path_b": "pattern.0.instrument.profile.v"}),
            pair.model_copy(update={"path_a": "phases.0.cell.a",
                                    "path_b": "pattern.0.instrument.zero"}),
            pair.model_copy(update={"path_a": "pattern.0.instrument.zero",
                                    "path_b": "pattern.1.instrument.zero"})],
        "soft_modes": [
            mode.model_copy(update={"loadings": {
                "pattern.0.instrument.profile.u": 0.8,
                "pattern.0.instrument.profile.v": 0.6}}),
            mode.model_copy(update={"loadings": {
                "phases.0.cell.a": 0.7, "pattern.0.instrument.zero": 0.7}}),
            mode.model_copy(update={"loadings": {
                "pattern.0.instrument.profile.u": 0.8,
                "pattern.1.instrument.profile.u": 0.6}})]})
    joint = result.model_copy(update={"identifiability": crafted})
    v0, v1 = (joint.for_pattern(h).identifiability for h in (0, 1))
    assert [(c.path_a, c.path_b) for c in v0.top_correlations] == [
        ("instrument.profile.u", "instrument.profile.v"),
        ("phases.0.cell.a", "instrument.zero"),
        ("instrument.zero", "pattern.1.instrument.zero")]
    assert [list(m.loadings) for m in v0.soft_modes] == [
        ["instrument.profile.u", "instrument.profile.v"],
        ["phases.0.cell.a", "instrument.zero"],
        ["instrument.profile.u", "pattern.1.instrument.profile.u"]]
    # pattern 1 sees the shared-and-pattern-0 pair (the shared row is its own
    # concern) and the cross-pattern one, but not pattern 0's Caglioti pair
    assert [(c.path_a, c.path_b) for c in v1.top_correlations] == [
        ("phases.0.cell.a", "pattern.0.instrument.zero"),
        ("pattern.0.instrument.zero", "instrument.zero")]
    assert [list(m.loadings) for m in v1.soft_modes] == [
        ["phases.0.cell.a", "pattern.0.instrument.zero"],
        ["pattern.0.instrument.profile.u", "instrument.profile.u"]]


def test_a_declared_peak_is_screened_on_its_own_histogram_only(screened):
    _, result = screened
    peaks = result.identifiability.extra_peak_absorption
    assert peaks and all(k.startswith("pattern.1.") for k in peaks)
    assert result.for_pattern(0).identifiability.extra_peak_absorption == {}
    assert result.for_pattern(1).identifiability.extra_peak_absorption == {
        k[len("pattern.1."):]: v for k, v in peaks.items()}


def test_a_fit_with_no_declared_peak_screens_none(two_patterns):
    """The control: the tables arrive, the peak screen stays empty."""
    _, result = _screened_fit(two_patterns)
    assert result.identifiability.extra_peak_absorption == {}
    assert result.identifiability.top_correlations


def test_the_soft_modes_of_a_block_jacobian_are_the_dense_matrixs():
    """A WP-1325 joint fit keeps its Jacobian in blocks; the soft-mode screen
    reads it there and gets what the dense matrix gives."""
    import numpy as np

    from rietx.optimize.blocked import BlockJacobian
    from rietx.optimize.identifiability import soft_modes

    rng = np.random.default_rng(7)
    n_cols = 5
    maps = [np.array([0, 1, 2]), np.array([0, 3, 4])]   # column 0 shared
    blocks = [rng.normal(size=(40, 3)), rng.normal(size=(30, 3))]
    blocks[1][:, 2] = 0.98 * blocks[1][:, 1] + 0.02 * rng.normal(size=30)
    bj = BlockJacobian(blocks, maps, [40, 30], [0, 0], n_cols)
    paths = [f"p{i}" for i in range(n_cols)]
    blocked, dense = soft_modes(bj, paths), soft_modes(bj.toarray(), paths)
    assert len(blocked) == len(dense) == 3
    for b, d in zip(blocked, dense, strict=True):
        assert b.eigenvalue == pytest.approx(d.eigenvalue, rel=1e-9, abs=1e-12)
        assert b.loadings.keys() == d.loadings.keys()
        for k in d.loadings:
            assert b.loadings[k] == pytest.approx(d.loadings[k], abs=1e-9)


# --------------------------------- one pattern's readers, and the printed form --
def _one_pattern_readers() -> dict:
    """Every exported function that reads one pattern's curves or statistics,
    as a call on ``(result, structure, instrument, path)``."""
    from rietx import report
    from rietx.io import exporters
    from rietx.viz import html, plots

    return {
        "refinement_cif_doc": lambda r, s, i, p: exporters.refinement_cif_doc(r, s, i),
        "write_refinement_cif": lambda r, s, i, p: exporters.write_refinement_cif(
            r, s, i, p / "a.cif"),
        "plot": lambda r, s, i, p: r.plot(p / "a.png"),
        "plot_result": lambda r, s, i, p: plots.plot_result(r),
        "plot_for_vlm": lambda r, s, i, p: plots.plot_for_vlm(r),
        "html.page": lambda r, s, i, p: html.page(r),
        "write_html": lambda r, s, i, p: html.write_html(r, p / "a.html"),
        "build_report": lambda r, s, i, p: report.build_report(r),
        "build_layer0": lambda r, s, i, p: report.build_layer0(r),
        "assess_background": lambda r, s, i, p: report.assess_background(r, []),
        "assess_identifiability": lambda r, s, i, p: report.assess_identifiability(r),
        "estimate_delta_chi2": lambda r, s, i, p: report.estimate_delta_chi2(r, []),
        "weighted_residual": lambda r, s, i, p: report.weighted_residual(r),
        "cumulative_chi2": lambda r, s, i, p: report.cumulative_chi2(r),
        "cumulative_delta_chi2": lambda r, s, i, p: report.cumulative_delta_chi2(r, r),
        "split_localisation": lambda r, s, i, p: report.split_localisation(r, r),
        "structured_residual": lambda r, s, i, p: report.structured_residual(r),
        "background_bulge": lambda r, s, i, p: report.background_bulge(r),
        "replica_scan": lambda r, s, i, p: report.replica_scan(r),
    }


@pytest.fixture(scope="module")
def printed_fit(two_patterns):
    structure, instruments = perturbed_inputs()
    ref = JointRefinement(structure, instruments)
    plan = RefinementPlan(stages=[Stage("all", TURN_ON)])
    return ref, ref.fit(two_patterns, plan=plan, telemetry=False)


@pytest.mark.parametrize("name", sorted(_one_pattern_readers()))
def test_a_reader_of_one_pattern_refuses_a_joint_result(printed_fit, tmp_path, name):
    """A joint result's curves are pattern 0's and its Rwp is pooled, so a file
    or figure of it would state one pattern's curve under another number.  The
    refusal comes before anything is written and names the view to pass."""
    ref, result = printed_fit
    call = _one_pattern_readers()[name]
    models = ref.fitted_structures[1], ref.fitted_instruments[1], tmp_path
    with pytest.raises(ValueError, match=r"joint fit of 2.*result\.for_pattern\(h\)"):
        call(result, *models)
    assert not list(tmp_path.iterdir())
    if name == "split_localisation":     # one phase tells itself apart from nothing
        return
    call(result.for_pattern(1), *models)
    # one pattern fitted jointly is that pattern, whichever way it is passed
    alone = result.model_copy(update={"patterns": result.patterns[:1]})
    call(alone, *models)


def test_the_reader_list_holds_every_function_annotated_for_a_result():
    """``rietx.report`` and the two figure modules: a new function that takes a
    result is added above, or named here with the reason it reads a joint one."""
    import inspect

    from rietx import report
    from rietx.io import exporters
    from rietx.viz import html, plots

    #: the first counts every pattern's rows; the other two write the joint
    #: solve's own matrix, which spans the patterns; each view carries its own block of it
    joint_too = {"diagnostics_summary", "correlation_table_csv",
                 "write_correlation_table"}
    found = set()
    for module in (report, exporters, html, plots):
        for name, f in vars(module).items():
            if (name.startswith("_") or not inspect.isfunction(f)
                    or not f.__module__.startswith(module.__name__)):
                continue
            if any("RefinementResult" in str(p.annotation) or p.name == "result"
                   for p in inspect.signature(f).parameters.values()):
                found.add("html.page" if name == "page" else name)
    assert found - joint_too <= set(_one_pattern_readers())


def test_a_printed_joint_result_gives_each_patterns_rwp_and_codes(printed_fit):
    """The pooled Rwp describes no pattern, and the findings about one pattern
    are on that pattern, so the printed form lists both."""
    _ref, result = printed_fit
    note = Diagnostic(level="warning", code="PATTERN_UNDERSAMPLED", where=[], message="m")
    second = result.patterns[1].model_copy(update={"diagnostics": [note, note]})
    noted = result.model_copy(update={"diagnostics": [],
                                      "patterns": [result.patterns[0], second]})
    text = str(noted)
    assert "fit diagnostics: none; each pattern's own are listed below" in text
    rows = [line for line in text.splitlines() if line.startswith("    [")]
    assert len(rows) == 2
    for h, (row, p) in enumerate(zip(rows, noted.patterns, strict=True)):
        assert row.startswith(f"    [{h}] {p.label} Rwp={p.statistics.rwp:.4f}")
    assert rows[1].endswith("diagnostics: PATTERN_UNDERSAMPLED (warning) ×2")
    # the caller's own level reaches the pattern rows
    assert "PATTERN_UNDERSAMPLED (error)" in noted.summary(
        levels={"PATTERN_UNDERSAMPLED": "deny"})
    assert noted.usable and not noted.usable_under({"PATTERN_UNDERSAMPLED": "deny"})
    # a single fit prints as it did
    assert "    [0]" not in str(result.for_pattern(0))


def test_a_long_joint_result_elides_its_middle_and_still_counts_its_codes(printed_fit):
    _ref, result = printed_fit
    note = Diagnostic(level="warning", code="PATTERN_UNDERSAMPLED", where=[], message="m")
    p = result.patterns[0].model_copy(update={"diagnostics": []})
    noted = p.model_copy(update={"diagnostics": [note, note]})
    many = result.model_copy(update={"patterns": [p] * 6 + [noted] + [p] * 23})
    text = str(many)
    assert "… 20 more …" in text and "[29]" in text and "[6]" not in text
    assert "PATTERN_UNDERSAMPLED (warning) 1 of 30" in text


def test_a_batch_count_reads_a_joint_results_patterns(printed_fit):
    from rietx.report.batch import diagnostics_summary

    _ref, result = printed_fit
    note = Diagnostic(level="warning", code="PATTERN_UNDERSAMPLED", where=[], message="m")
    noted = result.model_copy(update={
        "diagnostics": [],
        "patterns": [p.model_copy(update={"diagnostics": [note]}) for p in result.patterns]})
    [tally] = diagnostics_summary([noted]).codes
    assert (tally.n_results, tally.n_rows) == (1, 2)


def test_the_html_command_takes_the_pattern_to_draw(printed_fit, tmp_path, capsys):
    from rietx.cli import main

    _ref, result = printed_fit
    joint, out = tmp_path / "joint.json", tmp_path / "a.html"
    joint.write_text(result.model_dump_json(), encoding="utf-8")
    for argv, said in ([], "--pattern 1"), (["--pattern", "2"], "counted from 0"):
        with pytest.raises(SystemExit) as stop:
            main(["html", str(joint), str(out), *argv])
        assert stop.value.code == 2
        assert said in capsys.readouterr().err
        assert not out.exists()
    assert main(["html", str(joint), str(out), "--pattern", "1"]) == 0
    assert f"Rwp={result.patterns[1].statistics.rwp:.4f}" in out.read_text(encoding="utf-8")
