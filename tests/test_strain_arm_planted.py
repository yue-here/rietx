"""The FitReport's strain arm on a planted anisotropy at many reflections (WP-2348).

Issue #2105: on a Pnma pattern of one to two thousand reflections the arm
reported r² 0 with a confident broadest/narrowest pair, the pair reversed at
50°, and a ratio at its old 10⁶ cap whenever the profile was free.  Two
mechanisms, each pinned here.

* **The extraction diverged.**  Its Gauss-Newton steps on Λ were unbounded,
  and a near-collinear group stepped 10⁴ FWHM; from a fit with no strain at
  all, per-reflection steps wandered before the isotropic part had landed.
  The steps now sit in a halve-or-double trust region, after one step shared
  by the whole phase.
* **The instrument's Y held the specimen's strain.**  ``mccusker_default``
  frees Y and never ``lor_strain``, and Y is the same tanθ column.  The
  phase-only widths then sat about zero and the fitted width reached zero
  along some direction.  That reading has no ratio, so the arm reads the
  whole tanθ width and says so in ``instrument_y_included``.

The fixture is the issue's synthesis on the LaMnO₃ structure the suite
already ships (``tests/data/README.md``): an isotropic Stephens block at
800 ppm with s400 × 4, so the h00 widths are twice the others and the truth's
ratio is 2.  The fitted model carries no Stephens block.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

import rietx as rx
from rietx.model.forward import compile_model
from rietx.params.vector import ParameterTable
from rietx.report import strain as strain_mod
from rietx.schemas.common import Parameter
from rietx.schemas.instrument import BackgroundChebyshev
from rietx.viz.plots import plot_result

DATA = Path(__file__).parent / "data"
OUT = Path(__file__).parent / "output"
CIF = DATA / "gsas2_bt1_lamno3.cif"


def _models(true: bool):
    structure = rx.Structure.from_cif(str(CIF))
    phase = structure.phases[0]
    phase.scale.value = 2e-5 if true else 3e-5
    for atom in phase.atoms:
        atom.biso.value = 0.5 if true else 0.8
    if true:
        phase.microstrain = rx.StephensStrain.isotropic(800, phase.cell)
        phase.microstrain.s400.value *= 4.0
    inst = rx.Instrument.debye_scherrer(0.4137)
    inst.profile.w.value = (0.6 * 0.009) ** 2
    inst.profile.x.value = 0.6 * 0.009
    inst.background = BackgroundChebyshev(
        coefficients=[Parameter(value=v) for v in (200.0, -30.0, 10.0)])
    return structure, inst


def _planted(hi: float, held: bool):
    """(refinement, result, truth Λ by hkl) for the planted pattern to ``hi``."""
    structure, inst = _models(True)
    grid = np.arange(1.5, hi, 0.001)
    blank = rx.PatternData(two_theta=grid.tolist(),
                           intensity=np.zeros_like(grid).tolist())
    model = compile_model(structure, inst, blank, mode="rietveld")
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    y = np.random.default_rng(7).poisson(
        np.maximum(model.evaluate(values), 1.0)).astype(float)
    data = rx.PatternData(two_theta=model.tt.tolist(), intensity=y.tolist())
    truth = dict(zip(map(tuple, model.phases[0].reflections.hkl.tolist()),
                     strain_mod._components(model, values, 0)[4], strict=True))
    ref = rx.Refinement(*_models(False), history=False)
    if held:
        ref.hold(["instrument.profile.*"])
    result = ref.fit(data, plan="mccusker_default")
    return ref, result, truth


CASES = [
    pytest.param(20.0, False, id="20deg-free"),
    pytest.param(20.0, True, id="20deg-held"),
    pytest.param(30.0, False, id="30deg-free"),
    pytest.param(30.0, True, id="30deg-held"),
    pytest.param(50.0, False, id="50deg-free", marks=pytest.mark.slow),
    pytest.param(50.0, True, id="50deg-held", marks=pytest.mark.slow),
]


@pytest.mark.parametrize(("hi", "held"), CASES)
def test_the_planted_direction_is_named_broadest_or_the_arm_abstains(hi, held):
    """The WP's acceptance: h00 broadest, or no pair at all, at every range
    the issue measured; never a pair beside a width of zero."""
    ref, result, truth = _planted(hi, held)
    OUT.mkdir(exist_ok=True)
    tag = f"strain_arm_planted_{hi:.0f}deg_{'held' if held else 'free'}"
    plot_result(result, path=str(OUT / f"{tag}_fit.png"))
    (strain,) = ref.report().strain
    # a free Y holds the specimen's strain, so those rows read the whole
    # tanθ width; a held Y is 0 here and was never folded
    assert strain.instrument_y_included is (not held), strain
    assert strain.instrument_y_refined is (not held), strain
    if strain.anisotropy is None:
        assert strain.broadest_hkl is None and strain.narrowest_hkl is None
        assert not strain.detected
        return
    def along_a(hkl):
        return hkl[0] != 0 and hkl[1:] == (0, 0)

    assert along_a(strain.broadest_hkl), strain      # the planted direction
    assert not along_a(strain.narrowest_hkl), strain
    # the ratio is read off the arm's own fit, so it is held to the truth's
    # ratio at the pair it named, within the spread measured over these six
    # rows (1.69 to 2.72 against 2.0)
    want = truth[strain.broadest_hkl] / truth[strain.narrowest_hkl]
    assert strain.anisotropy == pytest.approx(want, rel=0.45), (strain, want)


def test_twenty_degrees_with_a_free_profile_is_detected():
    """The issue's clearest row: the extracted widths tracked the truth at
    ρ 0.93 and the arm still said r² 0 at the 10⁶ cap.  Read with Y, the
    planted anisotropy is found."""
    ref, _result, _truth = _planted(20.0, held=False)
    (strain,) = ref.report().strain
    assert strain.detected, strain
    assert strain.r2 > 0.8
    assert strain.broadest_hkl == (2, 0, 0)


def _strained_brucite(*, along_c: float = 0.0, y_inst: float = 0.0):
    """(structure, instrument, data): brucite strained 0.05°, no noise.

    ``along_c`` replaces that isotropic strain by one of so many ppm along c
    and none in the basal plane."""
    from tests.test_stephens import brucite

    structure = rx.Structure(phases=[brucite()])
    phase = structure.phases[0]
    phase.scale.value = 3e-2
    if along_c:
        s004 = rx.StephensStrain.isotropic(along_c, phase.cell).s004.value
        phase.microstrain = rx.StephensStrain(s004=Parameter(value=s004))
    else:
        phase.lor_strain = Parameter(value=0.05)
    inst = rx.Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    inst.profile.y.value = y_inst
    grid = np.arange(15.0, 120.0, 0.02)
    blank = rx.PatternData(two_theta=grid.tolist(),
                           intensity=np.zeros_like(grid).tolist())
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    y = compile_model(structure, inst, blank, mode="rietveld").evaluate(values) + 40.0
    return structure, inst, rx.PatternData(two_theta=grid.tolist(),
                                           intensity=y.tolist())


def test_a_zero_width_has_no_ratio(monkeypatch):
    """The empty state WP-2004 carried: a fitted width of zero along a
    quotable direction leaves no ratio and no pair, where the arm used to
    quote 10⁶ beside a confident pair.  With a positive Y the arm reads the
    whole tanθ width instead, and says so."""
    structure, inst, data = _strained_brucite()
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    model = compile_model(structure, inst, data, mode="rietveld")
    hkl = model.phases[0].reflections.hkl
    current = strain_mod._components(model, values, 0)[4]
    # the extraction asks every hk0 reflection for no strain at all
    hk0 = hkl[:, 2] == 0
    d_lambda = np.where(hk0, -current, 0.0)
    monkeypatch.setattr(strain_mod, "_strain_errors",
                        lambda *a, **k: (d_lambda, np.ones(len(hkl))))
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.anisotropy is None, row
    assert row.broadest_hkl is None and row.narrowest_hkl is None
    assert not row.detected and row.instrument_y_included is False

    values = dict(values, **{"instrument.profile.y": 0.02})
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.instrument_y_included is True
    assert row.anisotropy is not None and row.anisotropy > 1.0
    assert row.narrowest_hkl[2] == 0          # an hk0 direction


# ---------------------------------------------------------------------------
# instrument_y_refined: where the Y came from (ruled by Yue, 2026-12-22)
# ---------------------------------------------------------------------------

Y = "instrument.profile.y"


def _start(y: float):
    """An unstrained start on the strained pattern, its Y at ``y``."""
    structure, inst, data = _strained_brucite()
    structure.phases[0].lor_strain = Parameter(value=0.0)
    inst.profile.y.value = y
    return rx.Refinement(structure, inst, history=False), data


def _plan(*stages) -> rx.RefinementPlan:
    return rx.RefinementPlan(stages=[
        rx.Stage(name=f"s{k}", turn_on=on, turn_off=off)
        for k, (on, off) in enumerate(stages)])


def _refined(ref) -> bool | None:
    (row,) = ref.report().strain
    return row.instrument_y_refined


def test_a_refined_y_is_the_specimens_and_a_held_one_the_fits_own():
    """The two cases the ruling separates, on one pattern.  A free Y takes
    the specimen's 0.05°; a held one keeps the value the fit was given,
    whatever plan ran."""
    ref, data = _start(0.0)
    result = ref.fit(data, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "strain_arm_y_refined_fit.png"))
    assert ref.instrument.profile.y.value == pytest.approx(0.05, rel=0.1)
    assert _refined(ref) is True

    ref, data = _start(0.02)
    ref.hold([Y])
    result = ref.fit(data, plan="mccusker_default")
    plot_result(result, path=str(OUT / "strain_arm_y_held_fit.png"))
    assert ref.instrument.profile.y.value == 0.02
    assert _refined(ref) is False


def test_a_ratio_read_with_a_standards_y_is_a_lower_bound():
    """A specimen strained along c alone, on an instrument whose Y a standard
    gave.  The basal widths are zero, so the truth's ratio is unbounded, and
    the arm reads (Λ + Y)/Y.  The two flags together say it is a bound."""
    y_inst = 0.05
    truth, inst, data = _strained_brucite(along_c=4000.0, y_inst=y_inst)
    model = compile_model(truth, inst, data, mode="rietveld")
    table = ParameterTable(truth, inst)
    widths = strain_mod._components(model, table.decode(table.x0()), 0)[4]
    assert widths.min() == 0.0

    fitted = truth.model_copy(deep=True)
    fitted.phases[0].microstrain = None
    ref = rx.Refinement(fitted, inst, history=False)
    ref.hold(["instrument.profile.*"])
    result = ref.fit(data, plan="mccusker_default")
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / "strain_arm_standard_y_fit.png"))
    (row,) = ref.report().strain
    assert row.instrument_y_included is True and row.instrument_y_refined is False
    assert row.broadest_hkl[:2] == (0, 0) and row.narrowest_hkl[2] == 0
    assert row.anisotropy == pytest.approx((widths.max() + y_inst) / y_inst, rel=0.1)


def test_a_later_stage_that_stops_y_does_not_unmake_the_refinement():
    """Read across the stages, not off the last one's free set: a stage that
    fixes Y, and the hold a free ``lor_strain`` puts on it
    (``StageResult.width_twins_held``), both keep the specimen's value."""
    ref, data = _start(0.0)
    ref.fit(data, plan=_plan((["phases.*.scale"], []), ([Y], []),
                             (["phases.*.cell.*"], [Y])))
    assert Y not in {p.path for p in ref.result_.parameters}
    assert _refined(ref) is True

    ref, data = _start(0.0)
    ref.fit(data, plan=_plan((["phases.*.scale", Y], []),
                             (["phases.*.lor_strain"], [])))
    assert Y in ref.result_.stages[-1].width_twins_held
    assert _refined(ref) is True


def test_a_stage_run_on_from_a_fit_keeps_the_record_and_a_written_y_drops_it():
    """``run_stage`` continues the fit whose Y it starts from, although its
    result lists its own stage alone.  A value written over Y afterwards is
    the caller's."""
    ref, data = _start(0.0)
    ref.fit(data, plan=_plan((["phases.*.scale", Y], [])))
    ref.run_stage(data, rx.Stage(name="on", turn_on=["phases.*.cell.*"],
                                 turn_off=[Y]))
    assert [s.name for s in ref.result_.stages] == ["on"]
    assert _refined(ref) is True

    ref.set_values({Y: 0.03})
    ref.run_stage(data, rx.Stage(name="given", turn_on=["phases.*.scale"]))
    assert ref.instrument.profile.y.value == 0.03
    assert _refined(ref) is False


def test_a_tied_y_moves_with_its_source():
    """A tied Y is no column of its own, and the fit refines it all the same."""
    ref, data = _start(0.02)
    ref.tie(Y, [("instrument.profile.x", 1.0)])
    ref.fit(data, plan=_plan((["phases.*.scale", "instrument.profile.x"], [])))
    assert Y not in ref.result_.stages[0].freed
    assert ref.instrument.profile.y.value != 0.02
    assert _refined(ref) is True


def test_a_report_built_without_the_record_says_so():
    ref, data = _start(0.02)
    ref.fit(data, plan=_plan((["phases.*.scale"], [])))
    answer = ref._answer
    report = rx.build_report(ref.result_, model=ref._model, values=answer["values"],
                             structure=answer["structure"],
                             instrument=answer["instrument"])
    assert report.strain[0].instrument_y_refined is None


def test_a_joint_fit_answers_for_each_patterns_own_y():
    """Each pattern has its own Y, so one can be refined and the other held."""
    structure, inst, data = _strained_brucite()
    structure.phases[0].lor_strain = Parameter(value=0.0)
    inst.profile.y.value = 0.02
    ref = rx.JointRefinement(structure, [inst.model_copy(deep=True) for _ in range(2)])
    ref.fit([data, data], plan=_plan((["phases.*.scale", f"pattern.1.{Y}"], []),
                                     (["phases.*.cell.*"], [f"pattern.1.{Y}"])))
    assert [ref.report(h).strain[0].instrument_y_refined for h in range(2)] == [False, True]


# ---------------------------------------------------------------------------
# the step limits: each reached by a case
# ---------------------------------------------------------------------------


def _full_height_solves(monkeypatch, model) -> list[int]:
    """The widths of the extraction's own solves, 2 for a shared step."""
    widths: list[int] = []
    real = strain_mod.lapack.lstsq

    def counted(a, b, rcond=None):
        if np.shape(a)[0] == len(model.tt):
            widths.append(np.shape(a)[1])
        return real(a, b, rcond=rcond)

    monkeypatch.setattr(strain_mod.lapack, "lstsq", counted)
    return widths


def test_one_step_is_held_at_each_limit_of_the_width():
    """Each side of ``_bounded`` on its own: up by ``_STEP_BROADEN_FWHM``
    reaches, down by ``_STEP_NARROW_FWHM``, and never below the floor."""
    current, reach = np.full(5, 0.2), np.full(5, 0.1)
    floor = np.array([-1.0, -1.0, 0.18, -1.0, -1.0])
    step = np.array([9.0, -9.0, -9.0, 0.03, -0.03])
    want = [0.2 + 0.1 * strain_mod._STEP_BROADEN_FWHM,
            0.2 - 0.1 * strain_mod._STEP_NARROW_FWHM, 0.18, 0.23, 0.17]
    assert strain_mod._bounded(current, step, reach, floor) == pytest.approx(want)


def test_without_its_trust_region_the_extraction_runs_away(monkeypatch):
    """The issue's clearest row again, with the three step limits lifted: a
    reflection's width runs to hundreds of times the widest planted one.  No
    verdict is asserted there, since a diverged extraction lands anywhere."""
    ref, _result, truth = _planted(20.0, held=False)
    model, values = ref._model, ref._answer["values"]
    kept = strain_mod._strain_errors(model, values, 0)[0]
    limits = ("_STEP_BROADEN_FWHM", "_STEP_NARROW_FWHM", "_STEP_AMPLITUDE")
    for name in limits:         # each holds a step here, so each does work
        with monkeypatch.context() as patch:
            patch.setattr(strain_mod, name, 1e12)
            alone = strain_mod._strain_errors(model, values, 0)[0]
        assert np.abs(alone).max() > 1.5 * np.abs(kept).max(), name
    for name in limits:
        monkeypatch.setattr(strain_mod, name, 1e12)
    lifted = strain_mod._strain_errors(model, values, 0)[0]
    widest = max(truth.values())
    # over eight other noise seeds: 3 to 15 times kept, 79 to 1 055 lifted
    assert np.abs(kept).max() < 30.0 * widest < np.abs(lifted).max()


def test_the_shared_steps_are_capped_where_none_can_land(monkeypatch):
    """An instrument width twice the pattern's own, and no Lorentzian width
    to give up: every shared step asks for less than zero and is held at the
    floor, so none lands.  The cap ends them, and more would change nothing."""
    from tests.test_stephens import brucite

    grid = np.arange(15.0, 120.0, 0.01)
    intensity = np.zeros_like(grid)
    for w, ppm in ((1e-4, 20.0), (4e-4, None)):      # the pattern, then the model
        structure = rx.Structure(phases=[brucite()])
        phase = structure.phases[0]
        phase.scale.value = 3e-2
        if ppm:
            phase.microstrain = rx.StephensStrain.isotropic(ppm, phase.cell)
            phase.microstrain.s004.value *= 4.0
        inst = rx.Instrument.debye_scherrer(wavelength=1.5406)
        inst.profile.w.value = w
        data = rx.PatternData(two_theta=grid.tolist(), intensity=intensity.tolist())
        model = compile_model(structure, inst, data, mode="rietveld")
        table = ParameterTable(structure, inst)
        values = table.decode(table.x0())
        intensity = model.evaluate(values) + 40.0
    rows = []
    for cap in (strain_mod._SHARED_STEPS_MAX, 16):
        monkeypatch.setattr(strain_mod, "_SHARED_STEPS_MAX", cap)
        with monkeypatch.context() as patch:
            widths = _full_height_solves(patch, model)
            rows += strain_mod.analyse_strain(model, values)
        assert widths.count(2) == cap
    assert all(row.anisotropy is None for row in rows), rows
    assert rows[0].r2 == pytest.approx(rows[1].r2, abs=1e-6)
