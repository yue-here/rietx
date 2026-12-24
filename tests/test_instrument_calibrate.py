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
    assert _settle(ref.structure, ref.instrument, table=ref._working_table()) == (PLAN, None, set())


def test_an_unfixed_cell_holds_the_wavelength_and_the_result_warns(pattern):
    structure, instrument = _models(cell_fixed=False)
    result = _fit(structure, instrument, pattern)
    [note] = _note(result)
    assert note.level == "warning"
    assert note.where == [PRIMARY_WAVELENGTH, "phases.0.cell.a"]
    assert note.value == instrument.source.lines[0].wavelength.value
    assert note.message == (
        f"The calibration kept the wavelength at {note.value:.6f} A and did not refine it, "
        "because phases.0.cell.a is not fixed. An error in the wavelength moves every cell "
        "refined with this instrument by the same fraction.")
    assert note.suggestion == (
        "To refine it, set the standard's cell to its certified value and fix it (vary=False), "
        "or build the standard with rx.Structure.from_standard. If the wavelength is already "
        "known, fix it: ref.set_vary('instrument.source.lines.*.wavelength', False).")
    assert not _note(result, "HOLD_BLOCKED_PLAN")
    assert PRIMARY_WAVELENGTH not in {p.path for p in result.parameters if p.stderr}


def test_a_wavelength_the_caller_fixed_stays_and_the_result_says_so(pattern):
    """A typed wavelength fixed by hand: this fit's own fact, so it is named."""
    structure, instrument = _models()
    instrument.source.lines[0].wavelength.vary = False
    result = _fit(structure, instrument, pattern)
    [note] = _note(result, "HOLD_BLOCKED_PLAN")
    assert note.where == [PRIMARY_WAVELENGTH]
    assert not _note(result) and not _note(result, "WAVELENGTH_CALIBRATION")


PLAN = rx.RefinementPlan.instrument_calibrate()


def _settle(structure, instrument, plan=PLAN, table=None):
    if table is None:
        table = rx.Refinement(structure, instrument, history=False)._working_table()
    return settle_wavelength(plan, table, instrument)


def _open_standard():
    structure = rx.Structure.from_standard("SRM 660c")
    structure.phases[0].cell.a.vary = None
    return structure


def _lists_wavelength(plan):
    return PRIMARY_WAVELENGTH in {g for s in plan.stages for g in s.turn_on}


def test_a_tubes_wavelength_is_passed_over_in_silence():
    """Fixed by its name, or left open in a file saved before the name fixed it."""
    named = rx.Instrument.bragg_brentano(radiation="CuKa")
    stored = named.model_copy(deep=True)
    for line in stored.source.lines:
        line.wavelength.vary = None
    data = _tube_pattern(named)
    for instrument, held in ((named, [PRIMARY_WAVELENGTH]), (stored, [])):
        ref = rx.Refinement(rx.Structure.from_standard("SRM 660c"), instrument, history=False)
        for result in (ref.fit(data, plan="instrument_calibrate"),
                       ref.run_stage(data, PLAN.stages[1])):
            assert not {d.code for d in result.diagnostics} & {
                "HOLD_BLOCKED_PLAN", "WAVELENGTH_HELD", "WAVELENGTH_CALIBRATION"}
            # the record keeps what the finding leaves out
            stage = next(s for s in result.stages if s.name == "zero_disp")
            assert stage.blocked_by_hold == held
        assert ref.instrument.source.primary_wavelength == named.source.primary_wavelength


def _tube_pattern(instrument):
    made = rx.Refinement(rx.Structure.from_standard("SRM 660c"), instrument, history=False)
    tt = np.arange(18.0, 100.0, 0.04)
    y = np.random.default_rng(3).poisson(made.predict(tt) + 50.0).astype(float)
    return rx.PatternData(two_theta=tt.tolist(), intensity=y.tolist())


def test_a_series_on_a_tube_says_nothing_of_its_wavelength():
    named = rx.Instrument.bragg_brentano(radiation="CuKa")
    data = _tube_pattern(named)
    series = rx.SequentialRefinement(rx.Structure.from_standard("SRM 660c"), named, history=False)
    result = series.fit([data, data], plan="instrument_calibrate")
    assert "HOLD_BLOCKED_PLAN" not in {c.code for c in result.code_counts}


def test_the_callers_own_plan_on_a_tube_still_reports_the_block():
    named = rx.Instrument.bragg_brentano(radiation="CuKa")
    ref = rx.Refinement(rx.Structure.from_standard("SRM 660c"), named, history=False)
    own = rx.RefinementPlan(stages=[
        rx.Stage("scale", ["phases.*.scale", "instrument.background.*"]),
        rx.Stage("zero", ["instrument.zero_shift", PRIMARY_WAVELENGTH])])
    assert _note(ref.fit(_tube_pattern(named), plan=own), "HOLD_BLOCKED_PLAN")


def test_a_wavelength_the_caller_set_to_refine_is_left_alone():
    instrument = rx.Instrument.debye_scherrer(0.4124)
    instrument.source.lines[0].wavelength.vary = True
    assert _settle(_open_standard(), instrument) == (PLAN, None, set())


def test_a_new_budget_leaves_it_the_preset_and_a_new_turn_on_does_not():
    ins = rx.Instrument.debye_scherrer(0.4124)
    budget = rx.RefinementPlan.instrument_calibrate()
    budget.stages[2].max_iter = 7
    settled = _settle(_open_standard(), ins, budget)
    assert settled.note and not _lists_wavelength(settled.plan)
    assert settled.plan.stages[2].max_iter == 7
    own = rx.RefinementPlan.instrument_calibrate()
    own.stages[2].turn_on.append("instrument.profile.y")
    assert _settle(_open_standard(), ins, own) == (own, None, set())


def test_the_presets_wavelength_stage_run_by_hand_decides_too(pattern):
    structure, instrument = _models(cell_fixed=False)
    ref = rx.Refinement(structure, instrument, history=False)
    ref.run_stage(pattern, PLAN.stages[0])
    result = ref.run_stage(pattern, PLAN.stages[1])
    assert len(_note(result)) == 1
    assert ref.instrument.source.primary_wavelength == instrument.source.primary_wavelength
    # a stage of the caller's own is theirs, and the next one says nothing of it
    assert not _note(ref.run_stage(pattern, PLAN.stages[2]))
    own = rx.Stage("zero", ["instrument.zero_shift", PRIMARY_WAVELENGTH])
    ref.run_stage(pattern, own)
    assert ref.instrument.source.primary_wavelength != instrument.source.primary_wavelength


def test_a_mixture_is_told_to_calibrate_on_the_standard_alone():
    """Every phase's cell is asked, and nothing tells the reader to fix the sample's."""
    structure = rx.Structure(phases=[rx.Structure.from_standard("SRM 660c").phases[0],
                                     rx.Structure.from_standard("SRM 676a").phases[0]])
    structure.phases[1].cell.c.vary = None
    note = _settle(structure, rx.Instrument.debye_scherrer(0.4124)).note
    assert note.where == [PRIMARY_WAVELENGTH, "phases.1.cell.c"]
    assert "because phases.1.cell.c is not fixed" in note.message
    assert note.suggestion.startswith("To refine it, calibrate on the standard alone")
    assert "phases.*" not in note.suggestion


def test_a_neutron_wavelength_refines_and_a_bank_has_none():
    from tests.test_tof_refine import bank

    standard = rx.Structure.from_standard("SRM 660c")
    assert _settle(standard, rx.Instrument.constant_wavelength_neutron(1.54)) == (PLAN, None, set())
    settled = _settle(standard, bank())
    assert settled.note is None and not _lists_wavelength(settled.plan)


def test_a_project_stores_the_plan_and_the_fit_still_decides():
    """A project keeps the expanded stages, so the decision cannot rest on the name."""
    stored = PlanSpec.model_validate_json(PlanSpec.from_plan(PLAN).model_dump_json())
    assert _settle(_open_standard(), rx.Instrument.debye_scherrer(0.4124),
                   resolve_plan(stored, "rietveld")).note is not None


def _scoped(h):
    return f"pattern.{h}.{PRIMARY_WAVELENGTH}"


def test_a_joint_fit_holds_every_wavelength_and_names_each(pattern):
    structure, instrument = _models()
    result = rx.JointRefinement(structure, [instrument, instrument]).fit(
        [pattern, pattern], plan="instrument_calibrate")
    [note] = _note(result)
    assert note.where == [_scoped(0), _scoped(1)] and note.value is None
    assert "joint fit" in note.message
    assert not any(p.stderr for p in result.parameters if p.path.endswith("wavelength"))


def test_a_joint_fit_keeps_the_wavelength_the_caller_set_to_refine(pattern):
    structure, instrument = _models()
    known = instrument.model_copy(deep=True)
    known.source.lines[0].wavelength.value = WAVELENGTH
    instrument.source.lines[0].wavelength.vary = True
    joint = rx.JointRefinement(structure, [known, instrument])
    result = joint.fit([pattern, pattern], plan="instrument_calibrate")
    [note] = _note(result)
    assert (note.where, note.value) == ([_scoped(0)], WAVELENGTH)
    # the advice, followed, fixes that one alone and ends the warning
    assert note.suggestion.endswith(f"joint.set_vary(['{_scoped(0)}'], False).")
    joint.set_vary([_scoped(0)], False)
    settled = settle_joint_wavelengths(PLAN, joint.mtable)
    assert settled.note is None and _scoped(1) in settled.plan.stages[1].turn_on
    lam = result.parameter(_scoped(1))
    assert abs(lam.value - WAVELENGTH) < 4 * lam.stderr


def test_a_joint_fit_refines_every_wavelength_set_to_refine_against_a_fixed_cell(pattern):
    """The standard's fixed cell pins each pattern, so none has to stay (WP-2148).

    The preset still refines no undecided one in a joint fit: these are the caller's.
    """
    structure, instrument = _models()
    instrument.source.lines[0].wavelength.vary = True
    result = rx.JointRefinement(structure, [instrument, instrument]).fit(
        [pattern, pattern], plan="instrument_calibrate")
    assert not _note(result)
    for h in (0, 1):
        lam = result.parameter(_scoped(h))
        assert abs(lam.value - WAVELENGTH) < 4 * lam.stderr


def test_a_joint_fit_asks_every_patterns_wavelength():
    """A tube beside a beamline: the beamline's is the open one."""
    joint = rx.JointRefinement(rx.Structure.from_standard("SRM 660c"), [
        rx.Instrument.bragg_brentano(radiation="CuKa"), rx.Instrument.debye_scherrer(0.4124)])
    settled = settle_joint_wavelengths(PLAN, joint.mtable)
    assert (settled.note.where, settled.note.value) == ([_scoped(1)], 0.4124)
    assert settled.tube == {_scoped(0)}
    assert _scoped(0) in settled.plan.stages[1].turn_on
    assert not _lists_wavelength(settled.plan)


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
    """``lab_calibrate`` as it stood, written out: the same stages with no λ.

    The axial tie is WP-2012's, and both plans ask for it."""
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
                                 "instrument.geometry.axial_sl"],
                 tie_axial_ratios="auto"),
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
