"""A fit with a Pawley or Le Bail phase has the χ² ``evaluate`` reads (#2648).

A result is measured on a compile at its answer (#272).  Until #2648 a Pawley
fit skipped that compile, and a Le Bail fit carried intensities extracted on the
last stage's windows, so ``evaluate`` at the same values read another χ²: 0.003
to 0.1 of 4010 on the synthetic pair below, 11 and 31 of 4500 under Le Bail, 1
to 10 of 3050 on the SrTiO₃ child.  A comparison of a fit with a refit took that
gap for evidence.  The small case is the issue's own script.
"""

from __future__ import annotations

import sys

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import rewindow
from rietx.schemas.structure import Structure
from rietx.strategy.fraction_profile import data_chi2
from tests.test_pawley import _save

#: χ² units.  The two sides solve one linear problem from two starts, and the
#: largest difference measured was 2e-4 (Le Bail, SRM 660c)
SAME = 1e-3
W_STARTS = (1.0, 0.5, 0.2, 3.0)


def _phase(name, a, atoms, scale=2e-5, **kw):
    phase = rx.Phase(
        name=name, space_group="F m -3 m", cell=rx.Cell.cubic(a), **kw,
        atoms=[rx.Atom(label=el, species=el, biso=rx.Parameter(value=0.5),
                       **{c: rx.Parameter(value=x) for c in "xyz"}) for el, x in atoms])
    phase.scale.value = scale
    return phase


def _nacl(**kw):
    return _phase("NaCl", 5.64, [("Na", 0.0), ("Cl", 0.5)], **kw)


def _noisy(tt, y, seed):
    s = np.sqrt(np.maximum(y, 1.0))
    noise = np.random.default_rng(seed).normal(size=len(tt))
    return rx.PatternData(two_theta=tt.tolist(), intensity=(y + s * noise).tolist(),
                          sigma=s.tolist())


def _plan(free, **kw):
    return rx.RefinementPlan(stages=[rx.Stage("all", free, **kw)])


def _small(kind, w_start, seed=1, history=False, **stage):
    """``(refinement, data, fit keywords)`` for CeO₂ and NaCl.  ``kind`` is
    ``"beside"`` for a Pawley NaCl beside a Rietveld CeO₂, or the fit's mode."""
    ins = rx.Instrument.debye_scherrer(wavelength=1.5406)
    ins.source.dispersion = rx.Dispersion()
    ins.background.coefficients[0].value = 50.0
    pair = [_phase("CeO2", 5.411, [("Ce", 0.0), ("O", 0.25)]), _nacl()]
    tt = np.arange(20.0, 100.0, 0.02)
    y = rx.Refinement(Structure(phases=pair), ins.model_copy(deep=True),
                      history=False).predict(tt)
    data = _noisy(tt, np.asarray(y), seed)
    ins.profile.w.value *= w_start
    free = ["phases.*.cell.a", "instrument.background.*", "instrument.profile.w"]
    mode = "rietveld" if kind == "beside" else kind
    if mode == "rietveld":
        free.append("phases.0.scale")
    if kind == "beside":
        pair[1] = _nacl(intensities="pawley")
    elif kind == "rietveld":
        free.append("phases.1.scale")
    ref = rx.Refinement(Structure(phases=pair), ins, history=history)
    return ref, data, {"mode": mode, "plan": _plan(free, **stage), "telemetry": False}


def _chi2(result):
    return data_chi2(result.statistics)


@pytest.mark.parametrize("w_start", W_STARTS)
@pytest.mark.parametrize("kind", ["rietveld", "beside", "pawley", "lebail"])
def test_a_fit_has_the_chi2_evaluate_reads_at_its_answer(kind, w_start):
    ref, data, kw = _small(kind, w_start)
    result = ref.fit(data, **kw)
    _save(result, f"structure_free_answer_{kind}_{w_start}.png")
    chi2 = _chi2(result)
    assert _chi2(ref.evaluate(data)) == pytest.approx(chi2, abs=SAME)
    # on an object that never fitted, too: the models alone carry the answer
    fresh = rx.Refinement(ref.structure.model_copy(deep=True),
                          ref.instrument.model_copy(deep=True), history=False)
    assert _chi2(fresh.evaluate(data, mode=kw["mode"])) == pytest.approx(chi2, abs=SAME)
    # and a refit from there lands beside it.  Le Bail's own alternation of
    # solve and partition moves on, so it is not asked here
    if kind != "lebail":
        assert _chi2(ref.fit(data, **kw)) == pytest.approx(chi2, abs=0.03)


@pytest.mark.parametrize("kind", ["beside", "pawley", "lebail"])
def test_a_stage_run_alone_has_it_too(kind):
    ref, data, kw = _small(kind, 0.5)
    result = ref.run_stage(data, kw["plan"].stages[0], mode=kw["mode"], telemetry=False)
    assert _chi2(ref.evaluate(data)) == pytest.approx(_chi2(result), abs=SAME)
    # a stage naming nothing keeps the last one's flags, so it is a refit from
    # the answer, which Le Bail's alternation moves
    if kind != "lebail":
        again = ref.run_stage(data, rx.Stage("again", []), mode=kw["mode"], telemetry=False)
        assert _chi2(again) == pytest.approx(_chi2(result), abs=0.03)


def test_a_partition_that_stops_on_its_cap_at_the_answer_is_said_once():
    """The result's own partition can stop on the cap where the stage's did."""
    ref, data, kw = _small("lebail", 0.5, lebail_cycles=1, lebail_tol=1e-12)
    result = ref.fit(data, **kw)
    assert [d.code for d in result.diagnostics].count("LEBAIL_CYCLES_AT_CAP") == 1


def test_the_pawley_esds_stay_the_solves():
    """The intensities are extracted again and the esds are not: they are the
    full covariance's, wider than an extraction at a fixed model gives."""
    ref, data, kw = _small("pawley", 0.5, history=True)
    ref.fit(data, **kw)
    stored = next(s for s in ref.history[ref.history.head].state.reflections
                  if s.phase_index == 0)
    pb, cp = ref._model.pawley, ref._model.phases[0]
    esd = pb.stderr[pb.refl_col[slice(*pb.refl_slices[0])]]
    alone = np.isfinite(np.array(stored.stderr))
    assert alone.sum() > 5
    np.testing.assert_allclose(esd[alone], np.array(stored.stderr)[alone], rtol=1e-12)
    # the step holds the solve's intensities, and the result's are a small
    # part of an esd away
    moved = np.abs(cp.hkl_intensity - np.array(stored.intensity))[alone] / esd[alone]
    assert 0.0 < moved.max() < 0.1


@pytest.mark.parametrize("kind", ["beside", "lebail"])
def test_a_step_drawn_again_is_the_fits_result(kind):
    """A stored step is drawn with the intensities extracted as the fit's result
    had them, and the step itself is left as it was."""
    ref, data, kw = _small(kind, 0.5, history=True)
    result = ref.fit(data, **kw)
    node = ref.history[ref.history.head]
    before = node.model_dump_json()
    drawn = rx.replay(ref.history, node.id, data)
    np.testing.assert_allclose(drawn.y_calc, result.y_calc, rtol=1e-12)
    assert drawn.statistics.rwp == pytest.approx(result.statistics.rwp, rel=1e-12)
    assert node.model_dump_json() == before


def test_a_line_that_leaves_the_list_keeps_the_solves_columns(monkeypatch):
    """Where the answer's compile lists other reflections the solve's esds would
    have no column.  The solve's list is kept, on windows sized at the answer."""
    refine = sys.modules["rietx.refine"]
    ref, data, kw = _small("pawley", 0.5)
    inner, seen = refine._on_answer_windows, []

    def other_list(solved, fresh, values, **k):
        fresh.phases[0].reflections.hkl[-1] += 2      # one line is another line
        out, capped = inner(solved, fresh, values, **k)
        seen.append((solved, out, rewindow(solved, values)))
        return out, capped

    monkeypatch.setattr(refine, "_on_answer_windows", other_list)
    result = ref.fit(data, **kw)
    (solved, out, sized), = seen
    for cp, was in zip(out.phases, solved.phases, strict=True):
        np.testing.assert_array_equal(cp.reflections.hkl, was.reflections.hkl)
    assert out.n_points == sized.n_points
    assert out.pawley.stderr is solved.pawley.stderr
    monkeypatch.undo()
    # rewindow's widths are an estimate, so this agrees to an edge channel
    assert _chi2(ref.evaluate(data)) == pytest.approx(_chi2(result), abs=0.05)


def test_each_pattern_of_a_joint_pawley_fit_has_it():
    ref, first, kw = _small("pawley", 0.5)
    second = _small("pawley", 0.5, seed=2)[1]
    joint = rx.JointRefinement(ref.structure, [ref.instrument,
                                               ref.instrument.model_copy(deep=True)])
    result = joint.fit([first, second], mode="pawley", plan=kw["plan"], telemetry=False)
    _save(result.for_pattern(0), "structure_free_answer_joint_h0.png")
    for h, data in enumerate((first, second)):
        alone = rx.Refinement(joint.fitted_structures[h], joint.fitted_instruments[h],
                              history=False).evaluate(data, mode="pawley")
        assert _chi2(alone) == pytest.approx(
            data_chi2(result.patterns[h].statistics), abs=SAME)


@pytest.mark.slow
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_the_distorted_child_beside_a_pawley_phase(seed):
    """The issue's larger case: SrTiO₃'s I4/mcm child on neutron data with a
    weak Pawley NaCl.  One channel at a window's edge is worth up to 10 in χ²
    here, which the fit left out and ``evaluate`` did not."""
    from tests.test_distortion_block_machinery import FREE, family

    unseeded, seeded, ins, tt = family("S_R")

    def draw(phase):
        return np.asarray(rx.Refinement(
            Structure(phases=[phase]), ins.model_copy(deep=True),
            history=False).predict(tt))

    child, salt = draw(unseeded.phase), draw(_nacl(scale=1.0)) - 300.0
    share = 0.03 * (child.max() - 300.0) / salt.max()
    data = _noisy(tt, child + share * salt, seed)
    ref = rx.Refinement(
        Structure(phases=[seeded.phase, _nacl(scale=share, intensities="pawley")]),
        ins.model_copy(deep=True), history=False)
    for path, source, coeff, _ in seeded.biso_ties:
        ref.tie(path, {source: coeff})
    result = ref.fit(data, plan=_plan([*FREE, "phases.1.cell.a"]), telemetry=False)
    _save(result, f"structure_free_answer_child_{seed}.png")
    assert _chi2(ref.evaluate(data)) == pytest.approx(_chi2(result), abs=SAME)


def test_each_pattern_of_a_series_has_it():
    ref, first, kw = _small("beside", 0.5)
    second = _small("beside", 0.5, seed=2)[1]
    series = rx.SequentialRefinement(ref.structure, ref.instrument)
    refs = {}
    out = series.fit([first, second], plan=kw["plan"], telemetry=False,
                     constrain=refs.__setitem__)
    for i, data in enumerate((first, second)):
        chi2 = _chi2(series.results_[i])
        assert data_chi2(out.entries[i].statistics) == chi2
        assert _chi2(refs[i].evaluate(data)) == pytest.approx(chi2, abs=SAME)
