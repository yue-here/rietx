"""``instrument_calibrate`` decides λ from what the caller fixed (WP-2358)."""

import sys
import warnings

import numpy as np
import pytest

import rietx as rx
from rietx.schemas.plan import PlanSpec
from rietx.schemas.structure import lebail_scaffold
from rietx.strategy.calibration import settle_joint_wavelengths, settle_wavelength
from rietx.strategy.staged import PLAN_PRESETS, PRIMARY_WAVELENGTH, resolve_plan
from tests.test_refine_synthetic import TRUE_A, WAVELENGTH, perturbed_models, synthesize, truth

PPM = 200.0


@pytest.fixture(scope="module")
def pattern():
    return synthesize()


def _models(*, cell_fixed=True, offset_ppm=PPM):
    """The truth's LaB6 with its cell stated, on a λ declared ``offset_ppm`` too long."""
    structure, _ = truth()
    _, instrument = perturbed_models()
    for name in "abc":
        getattr(structure.phases[0].cell, name).vary = False if cell_fixed else None
    line = instrument.source.lines[0].wavelength
    line.value = WAVELENGTH * (1 + 1e-6 * offset_ppm)
    return structure, instrument


def _fit(structure, instrument, pattern, **kw):
    kw = {"plan": "instrument_calibrate", **kw}
    return rx.Refinement(structure, instrument, history=False).fit(pattern, **kw)


def _note(result, code="WAVELENGTH_HELD"):
    return [d for d in result.diagnostics if d.code == code]


@pytest.mark.parametrize("mode", ["rietveld", "pawley"])
def test_a_typed_wavelength_refines_against_a_fixed_cell(pattern, mode):
    result = _fit(*_models(), pattern, mode=mode)
    lam = result.parameter(PRIMARY_WAVELENGTH)
    assert abs(lam.value - WAVELENGTH) < 4 * lam.stderr
    assert lam.stderr / WAVELENGTH < 0.3e-6 * PPM     # the 200 ppm is resolved
    assert _note(result, "WAVELENGTH_CALIBRATION") and not _note(result)


def test_a_cell_held_with_hold_counts_as_fixed():
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].cell.a.vary = None
    ref = rx.Refinement(structure, rx.Instrument.debye_scherrer(0.4124), history=False)
    ref.hold("phases.0.cell.*")
    plan = resolve_plan("instrument_calibrate", "rietveld")
    assert settle_wavelength(plan, ref._working_table()) == (plan, None)


def test_an_unfixed_cell_holds_the_wavelength_and_the_result_warns(pattern):
    structure, instrument = _models(cell_fixed=False)
    result = _fit(structure, instrument, pattern)
    [note] = _note(result)
    assert note.level == "warning"
    assert note.where == [PRIMARY_WAVELENGTH, "phases.0.cell.a"]
    assert note.value == instrument.source.lines[0].wavelength.value
    assert "phases.0.cell.a is not fixed" in note.message
    assert not _note(result, "HOLD_BLOCKED_PLAN")
    assert PRIMARY_WAVELENGTH not in {p.path for p in result.parameters if p.stderr}


def test_a_wavelength_the_caller_fixed_stays_and_the_result_says_so(pattern):
    """An anode's name fixes it (R3), and so does ``vary=False`` by hand."""
    structure, instrument = _models()
    instrument.source.lines[0].wavelength.vary = False
    result = _fit(structure, instrument, pattern)
    [note] = _note(result, "HOLD_BLOCKED_PLAN")
    assert note.where == [PRIMARY_WAVELENGTH]
    assert not _note(result) and not _note(result, "WAVELENGTH_CALIBRATION")


def _table(structure, instrument):
    return rx.Refinement(structure, instrument, history=False)._working_table()


def test_a_wavelength_the_caller_set_to_refine_is_left_alone():
    instrument = rx.Instrument.debye_scherrer(0.4124)
    instrument.source.lines[0].wavelength.vary = True
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].cell.a.vary = None
    plan = resolve_plan("instrument_calibrate", "rietveld")
    assert settle_wavelength(plan, _table(structure, instrument)) == (plan, None)


def test_every_phases_cell_is_asked():
    structure = rx.Structure(phases=[rx.Structure.from_standard("SRM 660c").phases[0],
                                     rx.Structure.from_standard("SRM 676a").phases[0]])
    structure.phases[1].cell.c.vary = None
    _, note = settle_wavelength(resolve_plan("instrument_calibrate", "rietveld"),
                                _table(structure, rx.Instrument.debye_scherrer(0.4124)))
    assert note.where == [PRIMARY_WAVELENGTH, "phases.1.cell.c"]


def test_a_neutron_wavelength_refines_and_a_bank_has_none():
    plan = resolve_plan("instrument_calibrate", "rietveld")
    standard = rx.Structure.from_standard("SRM 660c")
    neutron = rx.Instrument.constant_wavelength_neutron(1.54)
    assert settle_wavelength(plan, _table(standard, neutron)) == (plan, None)


def test_a_project_stores_the_plan_and_the_fit_still_decides():
    """A project keeps the expanded stages, so the decision cannot rest on the name."""
    stored = PlanSpec.model_validate_json(
        PlanSpec.from_plan(resolve_plan("instrument_calibrate", "rietveld")).model_dump_json())
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].cell.a.vary = None
    _, note = settle_wavelength(resolve_plan(stored, "rietveld"),
                                _table(structure, rx.Instrument.debye_scherrer(0.4124)))
    assert note is not None


def test_a_joint_fit_holds_every_wavelength_and_says_so(pattern):
    structure, instrument = _models()
    result = rx.JointRefinement(structure, [instrument, instrument]).fit(
        [pattern, pattern], plan="instrument_calibrate")
    [note] = _note(result)
    assert "joint fit" in note.message
    assert not any(p.stderr for p in result.parameters if p.path.endswith("wavelength"))


def test_a_joint_fit_asks_every_patterns_wavelength():
    """A tube first and a beamline second: the second is the open one."""
    joint = rx.JointRefinement(rx.Structure.from_standard("SRM 660c"), [
        rx.Instrument.bragg_brentano(radiation="CuKa"), rx.Instrument.debye_scherrer(0.4124)])
    plan, note = settle_joint_wavelengths(
        resolve_plan("instrument_calibrate", "rietveld"), joint.mtable.tables)
    assert note.value == 0.4124
    assert PRIMARY_WAVELENGTH not in {g for s in plan.stages for g in s.turn_on}


def test_a_cell_and_a_space_group_calibrate_by_pawley(pattern):
    """A user's own calibrant: no atoms."""
    _, instrument = _models()
    mine = lebail_scaffold("P m -3 m", (TRUE_A,) * 3 + (90, 90, 90), name="mine")
    for name in "abc":
        getattr(mine.phases[0].cell, name).vary = False
    result = _fit(mine, instrument, pattern, mode="pawley")
    lam = result.parameter(PRIMARY_WAVELENGTH)
    assert abs(lam.value - WAVELENGTH) < 4 * lam.stderr
    with pytest.raises(ValueError, match="phase 'mine' states a cell and no atoms.*pawley"):
        _fit(mine, instrument, pattern)


@pytest.mark.parametrize("symbol, cell, says", [
    ("P m 3x", (4, 4, 4, 90, 90, 90), "space group symbol: 'P m 3x'"),
    ("P m -3 m", (4, 4.2, 4, 90, 90, 90), "phases.0.cell.b"),
    ("P m -3 m", (4, 4, 4, 90, 93, 90), "fixes beta"),
])
def test_a_malformed_calibrant_is_refused_before_any_work(pattern, monkeypatch,
                                                          symbol, cell, says):
    monkeypatch.setattr(sys.modules["rietx.refine"], "compile_model",
                        lambda *a, **k: pytest.fail("compiled before the refusal"))
    with pytest.raises(ValueError, match=says):
        _fit(lebail_scaffold(symbol, cell), _models()[1], pattern, mode="pawley")


# ----------------------------------------------------------------------
# the names it replaces
# ----------------------------------------------------------------------
def test_on_a_tube_it_reproduces_the_plan_it_replaces_bit_for_bit():
    """``lab_calibrate`` as it stood, written out: the same stages with no λ."""
    from rietx.schemas.plan import CLOSING_WINDOW_TOL
    from rietx.strategy.staged import _DISPLACEMENT_GLOBS

    old = rx.RefinementPlan(closing_window_tol=CLOSING_WINDOW_TOL, shift_over_esd_tol=None, stages=[
        rx.Stage("scale_bkg", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("zero_disp", ["instrument.zero_shift",
                               "instrument.geometry.sample_displacement"]),
        rx.Stage("profile_w", ["instrument.profile.w"]),
        rx.Stage("profile", ["instrument.profile.u", "instrument.profile.v",
                             "instrument.profile.x", "instrument.profile.y"]),
        rx.Stage("lines_axial", ["instrument.source.lines.*.weight",
                                 "instrument.geometry.axial_sl"]),
        rx.Stage("biso", list(_DISPLACEMENT_GLOBS))])
    structure, _ = truth()
    structure.phases[0].cell.a.vary = False
    instrument = rx.Instrument.bragg_brentano(radiation="CuKa")
    instrument.background = rx.BackgroundChebyshev.with_terms(3)
    made = rx.Refinement(structure, instrument, history=False)
    tt = np.arange(18.0, 100.0, 0.04)
    y = np.random.default_rng(3).poisson(made.predict(tt) + 50.0).astype(float)
    data = rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())
    instrument.zero_shift.value = 0.01
    fits = [_fit(structure, instrument, data, plan=plan)
            for plan in (old, "instrument_calibrate")]
    was, now = ([(p.path, p.value, p.stderr) for p in r.parameters] for r in fits)
    assert was == now
    assert fits[0].statistics.rwp == fits[1].statistics.rwp


def test_the_old_calibration_name_runs_the_new_plan_and_warns():
    new = rx.RefinementPlan.instrument_calibrate()
    for call in (lambda: resolve_plan("lab_calibrate", "rietveld"),
                 rx.RefinementPlan.lab_calibrate):
        with pytest.warns(FutureWarning, match="instrument_calibrate") as said:
            assert call() == new
        assert len(said) == 1


def test_the_old_sample_name_is_refused_naming_the_new_one():
    ref = rx.Refinement(*_models(), history=False)
    for call in (lambda: resolve_plan("lab_sample_refine", "rietveld"),
                 rx.RefinementPlan.lab_sample_refine,
                 lambda: ref.use_preset("lab_sample_refine")):
        with pytest.raises(ValueError, match="'lab_sample_refine' is renamed: write 'sample_refine'"):
            call()
    assert not {"lab_calibrate", "lab_sample_refine"} & set(PLAN_PRESETS)


def test_naming_the_new_plans_warns_of_nothing():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        resolve_plan("instrument_calibrate", "pawley")
        resolve_plan("sample_refine", "rietveld")
