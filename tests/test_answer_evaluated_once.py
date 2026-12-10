"""A fit evaluates each compiled model at an answer once (WP-2354, C2).

A stage's Rwp, its history node's metrics and its window loss read one model
at one set of values, and so do the answer's ``FROZEN_COMPILE_STALE`` χ² and
the result's curves.  Each is now computed once and handed on.  Two claims are
tested.  The handed-on curves are the bits a fresh evaluation gives, which is
what each reader computed before the change.  And the readers that used to
evaluate again (the node, the frozen χ², the result, the frozen half of the
window loss) evaluate nothing.
"""

from __future__ import annotations

import importlib
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.model import compiled
from rietx.model.forward import CompiledModel
from tests.test_refine_synthetic import perturbed_models, synthesize

# the modules, not the ``rietx.refine`` function the package exports
refine = importlib.import_module("rietx.refine")
joint = importlib.import_module("rietx.joint")

pytestmark = pytest.mark.xdist_group("answer-evaluated-once")

SHORT = rx.RefinementPlan(stages=[
    rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"], max_iter=40),
    rx.Stage("cell", ["phases.*.cell.*"], max_iter=40),
])
#: the readers of an answer the change concerns, by function name
READERS = {"_record", "_final_compile", "_final_compiles", "_build_result",
           "window_loss", "_solve_stage", "_stage_end_rows", "_stage_report"}
EVALUATORS = ("evaluate", "evaluate_with_background", "background",
              "bragg_component")


OUT = Path(__file__).parent / "output"


@pytest.fixture(scope="module", autouse=True)
def _compiled_tier():
    """The bit-identity assertions below say which path produced the bytes
    (``tests/CLAUDE.md`` § Quoting numbers): the compiled tier, the default."""
    was = compiled.set_enabled(True)
    try:
        yield
    finally:
        compiled.set_enabled(was)


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


def _plot(result, stem: str) -> None:
    """obs/calc/diff to ``tests/output/`` (``tests/CLAUDE.md``)."""
    OUT.mkdir(exist_ok=True)
    # a joint result carries one row per pattern; a single fit's list is empty
    for h in range(len(result.patterns)):
        result.for_pattern(h).plot(OUT / f"{stem}_h{h}.png")
    if not result.patterns:
        result.plot(OUT / f"{stem}.png")
    import matplotlib.pyplot as plt
    plt.close("all")


#: frames a comprehension or generator runs in: Python 3.11 gives a list
#: comprehension its own ``<listcomp>`` frame, which 3.12 inlines (PEP 709),
#: and a generator expression keeps its frame on every version
_COMPREHENSIONS = {"<listcomp>", "<dictcomp>", "<setcomp>", "<genexpr>"}


def _reader(frame) -> str:
    """The function an evaluation was asked from, past any comprehension."""
    while frame.f_code.co_name in _COMPREHENSIONS and frame.f_back is not None:
        frame = frame.f_back
    return frame.f_code.co_name


def _count_evaluations(monkeypatch) -> Counter:
    """Count each forward evaluation by the reader that asked for it."""
    calls: Counter = Counter()
    for name in EVALUATORS:
        inner = getattr(CompiledModel, name)

        def counted(self, *a, _inner=inner, _name=name, **k):
            caller = _reader(sys._getframe(1))
            if caller in READERS:
                calls[(caller, _name)] += 1
            return _inner(self, *a, **k)

        monkeypatch.setattr(CompiledModel, name, counted)
    return calls


def _count_solves(monkeypatch, owner, name) -> Counter:
    solves: Counter = Counter()
    inner = getattr(owner, name)

    def counted(*a, **k):
        solves["n"] += 1
        return inner(*a, **k)

    monkeypatch.setattr(owner, name, counted)
    return solves


def _fit(pattern, mode, path, **kw):
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    if path == "fit":
        return ref, ref.fit(pattern, mode=mode, plan=SHORT, **kw)
    ref.run_stage(pattern, SHORT.stages[0], mode=mode)
    return ref, ref.run_stage(pattern, SHORT.stages[1], mode=mode)


CASES = [("rietveld", "fit"), ("lebail", "fit"), ("pawley", "fit"),
         ("rietveld", "run_stage")]


@pytest.mark.parametrize(("mode", "path"), CASES)
def test_the_answer_is_evaluated_once(pattern, monkeypatch, mode, path):
    """The node, the result and the frozen χ² evaluate nothing of their own,
    the window loss only its re-windowed model, the fresh compile once."""
    calls = _count_evaluations(monkeypatch)
    solves = _count_solves(monkeypatch, refine.Refinement, "_solve_stage")
    ref, result = _fit(pattern, mode, path, stage_reports=path == "fit")
    assert result.statistics.rwp > 0
    assert len(ref.history) > 1        # the nodes were recorded
    by_reader = Counter()
    for (reader, _), n in calls.items():
        by_reader[reader] += n
    assert by_reader["_record"] == 0
    assert by_reader["_build_result"] == 0
    assert by_reader["_stage_report"] == 0
    # a Pawley answer is reported on the frozen compile, which is not rebuilt
    fresh = 0 if mode == "pawley" else 1
    fits = 1 if path == "fit" else 2
    assert calls[("_final_compile", "evaluate_with_background")] == fresh * fits
    assert calls[("_final_compile", "evaluate")] == 0
    # the re-windowed model's Bragg sum, never the frozen one's again
    assert calls[("window_loss", "bragg_component")] == solves["n"]
    assert calls[("_solve_stage", "bragg_component")] == solves["n"]
    assert calls[("_solve_stage", "evaluate_with_background")] == solves["n"]
    _plot(result, f"answer_evaluated_once_{mode}_{path}")


@pytest.mark.parametrize(("mode", "path"), CASES)
def test_handed_on_curves_are_a_fresh_evaluations_bits(pattern, monkeypatch,
                                                        mode, path):
    """What each reader is handed equals what it used to compute, bit for bit."""
    checked: Counter = Counter()
    R = refine.Refinement
    record, final, build = R._record, R._final_compile, refine._build_result

    def same(a, b):
        return np.array_equal(np.asarray(a), np.asarray(b))

    def spy_record(self, tree, action, model, table, outcome, diagnostics,
                   **kw):
        values = table.decode(outcome.theta)
        y, b = model.evaluate_with_background(values)
        assert same(kw["curves"][0], y) and same(kw["curves"][1], b)
        checked["_record"] += 1
        return record(self, tree, action, model, table, outcome, diagnostics,
                      **kw)

    def spy_final(self, model, table, outcome, *a, frozen=None, **kw):
        values = table.decode(outcome.theta)
        assert same(frozen[0], model.evaluate(values))
        checked["_final_compile"] += 1
        return final(self, model, table, outcome, *a, frozen=frozen, **kw)

    def spy_build(model, table, theta, *, curves=None, **kw):
        values = table.decode(theta)
        assert same(curves[0], model.evaluate(values))
        assert same(curves[1], model.background(values))
        checked["_build_result"] += 1
        return build(model, table, theta, curves=curves, **kw)

    monkeypatch.setattr(R, "_record", spy_record)
    monkeypatch.setattr(R, "_final_compile", spy_final)
    monkeypatch.setattr(refine, "_build_result", spy_build)
    _fit(pattern, mode, path, stage_reports=path == "fit")
    fits = 1 if path == "fit" else 2
    assert checked["_record"] == (len(SHORT.stages) if path == "fit" else 2)
    assert checked["_final_compile"] == fits
    # the result, plus a transient one per stage report
    assert checked["_build_result"] == fits + (len(SHORT.stages) if path == "fit"
                                               else 0)


def test_joint_answer_is_evaluated_once_and_the_same(pattern, monkeypatch):
    """The joint fit's twin: each pattern's compile is evaluated at the last
    stage's answer once, and its fresh compile once, with the same bits."""
    calls = _count_evaluations(monkeypatch)
    J = joint.JointRefinement
    final, build = J._final_compiles, J._build_result
    checked: Counter = Counter()

    def spy_final(self, models, outcome, *a, frozen=None, **kw):
        for h, (m, v) in enumerate(zip(models, self.mtable.decode(outcome.theta),
                                       strict=True)):
            assert np.array_equal(frozen[h][0], m.evaluate(v))
        checked["final"] += 1
        return final(self, models, outcome, *a, frozen=frozen, **kw)

    def spy_build(self, models, outcome, *a, curves=None, **kw):
        for h, (m, v) in enumerate(zip(models, self.mtable.decode(outcome.theta),
                                       strict=True)):
            assert np.array_equal(curves[h][0], m.evaluate(v))
            assert np.array_equal(curves[h][1], m.background(v))
        checked["build"] += 1
        return build(self, models, outcome, *a, curves=curves, **kw)

    monkeypatch.setattr(J, "_final_compiles", spy_final)
    monkeypatch.setattr(J, "_build_result", spy_build)
    structure, ins = perturbed_models()
    ref = rx.JointRefinement(structure, [ins, ins.model_copy(deep=True)])
    result = ref.fit([pattern, pattern.model_copy(deep=True)], plan=SHORT)
    assert result.statistics.rwp > 0
    assert checked == {"final": 1, "build": 1}
    n_stages = len(SHORT.run_stages())
    # the spies' own evaluations run under ``spy_*``, never a reader's name
    assert calls[("_final_compiles", "evaluate")] == 0
    assert calls[("_final_compiles", "evaluate_with_background")] == 2
    assert calls[("_stage_end_rows", "evaluate_with_background")] == 2 * n_stages
    assert calls[("window_loss", "bragg_component")] == 2 * n_stages
    assert sum(n for (r, _), n in calls.items() if r == "_build_result") == 0
    _plot(result, "answer_evaluated_once_joint")
