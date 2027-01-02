"""A history step's covariance, computed again at its stored values (WP-1990).

The reference value of every test here is the esd the fit itself reported, so
this verifies.  A step that cannot reproduce it must answer with nothing.
"""

from __future__ import annotations

import numpy as np
import pytest

import rietx as rx
from rietx.optimize.cancel import CancelToken
from rietx.optimize.step_covariance import RECORD_AGREEMENT
from tests.test_absent_phase import _absent_phase_inputs
from tests.test_refine_synthetic import perturbed_models, synthesize
from tests.test_schemas import make_lab6

pytestmark = pytest.mark.xdist_group("step-covariance")

#: every kind of parameter whose correlations a derived number needs
STAGES = [
    ("scales", ["phases.*.scale", "instrument.background.*"]),
    ("cells", ["phases.*.cell.*", "instrument.zero_shift"]),
    ("widths", ["instrument.profile.w", "phases.1.lor_size"]),
    ("sites", ["phases.0.atoms.*.dof.*", "phases.0.atoms.*.biso"]),
]


def _plan(stages=STAGES) -> rx.PlanSpec:
    return rx.PlanSpec(stages=[rx.StageSpec(name=n, turn_on=t) for n, t in stages])


def _second_phase():
    other = make_lab6().phases[0]
    other.name = "larger cell"
    for edge in (other.cell.a, other.cell.b, other.cell.c):
        edge.value = 4.72
    other.scale.value = 4e-4
    other.lor_size.value = 0.02
    return other


def _derived(result) -> dict[str, float]:
    """Every esd of ``result`` that needs two parameters, or states one again."""
    out = {f"row {r.path}": r.stderr for r in result.parameters}
    if result.qpa is not None:
        out |= {f"wt {q.name}": q.weight_fraction_stderr for q in result.qpa.phases}
    out |= {f"V {v.phase_index}": v.stderr for v in result.cell_volumes or []}
    if result.geometry is not None:
        out |= {f"{kind} {i}": r.stderr
                for kind in ("bonds", "angles", "contacts")
                for i, r in enumerate(getattr(result.geometry, kind, None) or [])}
    for m in result.microstructure or []:
        out |= {f"size {m.phase_index} {t.path}": t.esd for t in m.terms}
    return {k: v for k, v in out.items() if v}


def _screens(result) -> dict[str, float]:
    """Every number of ``result.identifiability``, under the paths it is about."""
    found = result.identifiability
    out = {f"{table} {path}": r2
           for table in ("background_absorption", "extra_peak_absorption",
                         "roughness_absorption")
           for path, r2 in getattr(found, table).items()}
    out |= {f"rho {c.path_a} {c.path_b}": c.rho for c in found.top_correlations}
    out |= {f"mode {i}": m.eigenvalue for i, m in enumerate(found.soft_modes)}
    return out | {f"exchange {r.held}": r.r2 for r in found.exchangeability}


def _same_screens(again, fit) -> None:
    """To 1e-3 of an R², a ρ or an eigenvalue, each of which is at most of
    order 1: the windows of a step and of its fit differ, and nothing else."""
    assert _screens(again) == pytest.approx(_screens(fit), abs=1e-3)


def _redrawn(ref, data, node_id):
    ref.checkout(node_id)
    assert ref.result_ is None
    ref._recompute_answer(data)
    return ref.result_


def _same(again: dict, fit: dict) -> None:
    assert again.keys() == fit.keys()
    for name, esd in fit.items():
        assert again[name] == pytest.approx(esd, rel=RECORD_AGREEMENT), name


@pytest.fixture(scope="module")
def fitted_in_stages():
    """Two phases, fitted in four stages, with each stage's own result."""
    data = synthesize(extra_phases=[_second_phase()])
    structure, ins = perturbed_models()
    structure.phases.append(_second_phase())
    ref = rx.Refinement(structure, ins)
    fits = {}
    for name, turn_on in STAGES:
        fits[ref._head_id] = ref.run_stage(data, rx.StageSpec(name=name, turn_on=turn_on))
    return ref, data, fits


@pytest.fixture(scope="module")
def mixture(fitted_in_stages):
    """:func:`fitted_in_stages` with each stage's derived esds."""
    ref, data, fits = fitted_in_stages
    return ref, data, {node_id: _derived(fit) for node_id, fit in fits.items()}


def test_a_move_gives_every_step_the_esds_its_fit_had(mixture):
    ref, data, fits = mixture
    for node_id, fit in fits.items():
        _same(_derived(_redrawn(ref, data, node_id)), fit)
    last = list(fits.values())[-1]
    # the fixture reaches each kind of derived number the page or a file shows
    for kind in ("wt", "V", "bonds", "size"):
        assert any(k.startswith(kind) for k in last), kind


def test_a_move_gives_every_step_the_screens_its_fit_had(fitted_in_stages):
    """The background's share of each scale and Biso among them (WP-2005)."""
    ref, data, fits = fitted_in_stages
    for node_id, fit in fits.items():
        free = _redrawn(ref, data, node_id)
        _same_screens(free, fit)
        assert free.statistics == ref.history[node_id].metrics.statistics
    names = _screens(fit)
    for kind in ("background_absorption phases.0.atoms", "rho", "mode 2", "exchange"):
        assert any(k.startswith(kind) for k in names), kind
    evidence = ref.report().background
    assert evidence.worst_absorption == max(
        ref.result_.identifiability.background_absorption.values())


def _without_esds(doc):
    if isinstance(doc, dict):
        return {k: _without_esds(v) for k, v in doc.items() if k != "stderr"}
    return [_without_esds(v) for v in doc] if isinstance(doc, list) else doc


def test_a_move_writes_no_step_and_changes_no_value(mixture):
    ref, data, fits = mixture
    node_id = list(fits)[-1]
    ref.checkout(node_id)

    def state():
        return (list(ref.history.order), _without_esds(ref.structure.model_dump()),
                _without_esds(ref.instrument.model_dump()))
    before = state()
    ref._recompute_answer(data)
    assert state() == before
    # the working models take the step's esds, as a fit leaves them there: an
    # instrument profile is written from them
    recorded = ref.history[node_id].metrics.stderr
    assert ref.structure.phases[0].scale.stderr == recorded["phases.0.scale"]


def test_an_esd_the_step_does_not_confirm_is_absent(mixture):
    """One column's record is moved 5 %.  What it reaches goes, and only that."""
    ref, data, fits = mixture
    node_id = list(fits)[-1]
    recorded = ref.history[node_id].metrics.stderr
    kept = recorded["phases.1.scale"]
    recorded["phases.1.scale"] = 1.05 * kept
    try:
        result = _redrawn(ref, data, node_id)
        assert all(q.weight_fraction_stderr is None for q in result.qpa.phases)
        assert result._derived_esds_lost
        # and the files say so of the esds they leave out
        assert "is not known" in result.qpa.esd_basis
        # nor is what the background could take of that scale, and what reads
        # every column is not measured
        found = result.identifiability
        assert set(found.background_absorption) == {
            p for p in fits[node_id] if p.startswith("row phases.") for p in [p[4:]]
            if p.endswith((".scale", ".biso"))} - {"phases.1.scale"}
        assert not (found.top_correlations or found.soft_modes or found.exchangeability)
        volumes = {f"V {v.phase_index}": v.stderr for v in result.cell_volumes}
        _same(volumes, {k: v for k, v in fits[node_id].items() if k.startswith("V ")})
    finally:
        recorded["phases.1.scale"] = kept


def test_a_lost_esd_elsewhere_does_not_call_a_definition_unknown():
    """A lone phase is 100 % by definition (#1600).  Its absent esd was not lost
    with the esd the step could not confirm."""
    data = synthesize()
    ref = rx.Refinement(*perturbed_models())
    ref.fit(data, plan=_plan(STAGES[:2]))
    node_id = ref._head_id
    ref.history[node_id].metrics.stderr["phases.0.cell.a"] *= 1.05
    result = _redrawn(ref, data, node_id)
    assert result._derived_esds_lost
    assert result.cell_volumes[0].stderr is None
    assert result.qpa.scale_cov is not None
    assert result.qpa.phases[0].weight_fraction_stderr is None
    assert result.qpa.esd_basis is None


def test_a_step_that_held_a_phase_it_could_not_see():
    """``free_paths`` lists the held cell; the covariance is taken without it."""
    structure, ins = _absent_phase_inputs()
    data = synthesize()
    ref = rx.Refinement(structure, ins)
    fit = ref.fit(data, plan=_plan(STAGES[:2]))
    assert any(p.startswith("phases.1.cell") for s in fit.stages for p in s.held)
    again = _redrawn(ref, data, ref._head_id)
    _same(_derived(again), _derived(fit))


def test_a_step_on_a_bound():
    data = synthesize()
    structure, ins = perturbed_models()
    ins.profile.x.value = 1e-3
    ins.profile.x.max = 2e-3  # the truth is wider
    ref = rx.Refinement(structure, ins)
    fit = ref.fit(data, plan=_plan([*STAGES[:2], ("lorentz", ["instrument.profile.x"])]))
    assert next(r for r in fit.parameters if r.path == "instrument.profile.x").at_bound
    _same(_derived(_redrawn(ref, data, ref._head_id)), _derived(fit))


def test_a_background_the_step_does_not_confirm_is_no_measure_of_absorption(mixture):
    """One coefficient off, and the span every share is read on is in doubt."""
    ref, data, fits = mixture
    node_id = list(fits)[-1]
    recorded = ref.history[node_id].metrics.stderr
    kept = recorded["instrument.background.c0"]
    recorded["instrument.background.c0"] = 1.05 * kept
    try:
        assert _redrawn(ref, data, node_id).identifiability is None
        assert ref.report().background.worst_absorption is None
    finally:
        recorded["instrument.background.c0"] = kept


def test_pawley_intensities_keep_their_esds():
    data = synthesize()
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    fit = ref.fit(data, mode="pawley", plan="pawley_default")
    own = np.array(ref._model.pawley.stderr)
    # the step records no esd for a reflection centred off the data
    own[ref._model.pawley.off_data] = np.inf
    again = _redrawn(ref, data, ref._head_id)
    np.testing.assert_allclose(ref._model.pawley.stderr, own, rtol=1e-12)
    _same(_derived(again), _derived(fit))
    _same_screens(again, fit)
    band = np.array(fit.y_background_esd, dtype=float)
    np.testing.assert_allclose(np.array(again.y_background_esd, dtype=float), band, rtol=0.01)


def test_a_cancelled_fit_leaves_the_last_finished_step_with_its_esds():
    data = synthesize()
    structure, ins = perturbed_models()
    ref = rx.Refinement(structure, ins)
    token = CancelToken()

    def stop(event):
        if event["kind"] == "stage_start" and event["data"]["index"] == 3:
            token.cancel()

    with pytest.raises(rx.RefinementCancelled) as stopped:
        ref.fit(data, plan=_plan(), events=stop, cancel=token)
    node_id = stopped.value.node_id
    result = _redrawn(ref, data, node_id)
    recorded = ref.history[node_id].metrics.stderr
    assert {r.path: r.stderr for r in result.parameters if r.stderr} == {
        p: e for p, e in recorded.items() if e}
    assert result.cell_volumes[0].stderr > 0.0 and not result._derived_esds_lost


def test_a_python_checkout_and_replay_answer_as_before(mixture):
    """A script pays for no Jacobian it did not ask for: a checkout leaves no
    result, and ``replay`` gives the curve with no esd."""
    ref, data, fits = mixture
    node_id = list(fits)[-1]
    ref.checkout(node_id)
    assert ref.result_ is None
    result = rx.replay(ref.history, node_id, data)
    assert not _derived(result) and result.identifiability is None
