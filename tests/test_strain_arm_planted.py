"""The FitReport's strain arm on a planted anisotropy at many reflections (WP-2348).

Issue #2105: on a Pnma pattern of one to two thousand reflections the arm
reported r² 0 with a confident broadest/narrowest pair, the pair reversed at
50°, and a ratio at its old 10⁶ cap whenever the profile was free.  Two
mechanisms, each pinned here.

* **The extraction diverged.**  Its Gauss-Newton steps on a Λ per reflection
  were unbounded, and a near-collinear group stepped 10⁴ FWHM.  WP-2348 bounded
  the steps; WP-2004 replaced the extraction with fits of three width models,
  each to its minimum.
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

import functools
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


def _compiled(structure, inst, data):
    table = ParameterTable(structure, inst)
    return (compile_model(structure, inst, data, mode="rietveld"),
            table.decode(table.x0()))


def test_a_zero_width_has_no_ratio():
    """The empty state WP-2004 carried: a fitted width of zero along a
    quotable direction leaves no ratio and no pair, where the arm used to
    quote 10⁶ beside a confident pair.  With a positive Y the arm reads the
    whole tanθ width instead, and says so.  Brucite strained along c alone
    has no strain at all on its hk0 lines."""
    # the synthesis stands on a background of 40
    level = {"instrument.background.c0": 40.0}
    model, values = _compiled(*_strained_brucite(along_c=4000.0))
    (row,) = strain_mod.analyse_strain(model, values | level)
    assert row.anisotropy is None, row
    assert row.broadest_hkl is None and row.narrowest_hkl is None
    # the widths are directional all the same, and the verdict says so
    assert row.detected and row.instrument_y_included is False

    model, values = _compiled(*_strained_brucite(along_c=4000.0, y_inst=0.02))
    (row,) = strain_mod.analyse_strain(model, values | level)
    assert row.instrument_y_included is True and row.settled
    along_c = strain_mod._components(model, values, 0)[4].max()
    assert row.anisotropy == pytest.approx((along_c + 0.02) / 0.02, rel=1e-3)
    assert row.broadest_hkl == (0, 0, 1)
    assert row.narrowest_hkl[2] == 0          # an hk0 direction


def test_reflections_at_one_position_have_one_width():
    """(1 0 1) and (1 0 -1) coincide in a trigonal class and are not
    equivalent.  Nothing in a pattern separates their widths, so the arm fits
    one width to both and can never name the two as a pair."""
    model, values = _compiled(*_strained_brucite())
    drawn = strain_mod._Drawn(model, values | {"instrument.background.c0": 40.0}, 0)
    from rietx.crystallography.stephens import monomial_matrix, stephens_basis
    from rietx.crystallography.symmetry import resolve_group

    refl = model.phases[0].reflections
    basis = stephens_basis(resolve_group(refl.spacegroup, refl.operations))
    fitted = strain_mod._directional(
        drawn, monomial_matrix(refl.index) @ basis.T.astype(float),
        strain_mod._isotropic(drawn, np.ones(drawn.n_group), 0.05))
    assert len(drawn.group) > drawn.n_group             # some do coincide
    first = np.unique(drawn.group, return_index=True)[1]
    assert np.array_equal(fitted.width, fitted.width[first][drawn.group])


# ---------------------------------------------------------------------------
# the verdict is the minimum's, not the solver's (WP-2004)
# ---------------------------------------------------------------------------


@functools.cache
def _standard(key: str):
    """(structure, instrument, data) of a measured round-robin standard,
    fitted as ``rietx compare`` fits it.  Development data."""
    from rietx.viz import compare

    inp = compare.STANDARD_BY_KEY[key].build(DATA)
    lo, hi = inp.two_theta_limits or (0.0, 180.0)
    keep = [i for i, t in enumerate(inp.data.two_theta) if lo <= t <= hi]
    data = rx.PatternData(**{
        name: [column[i] for i in keep]
        for name in ("two_theta", "intensity", "sigma")
        if (column := getattr(inp.data, name)) is not None})
    ref = rx.Refinement(inp.structure, inp.instrument, history=False)
    result = ref.fit(data, plan=inp.plan)
    OUT.mkdir(exist_ok=True)
    plot_result(result, path=str(OUT / f"strain_arm_{key}_fit.png"))
    return ref.structure, ref.instrument, data


def _tighter(monkeypatch, model, values):
    monkeypatch.setattr(strain_mod, "_GAIN_TOL", 1e-3)
    monkeypatch.setattr(strain_mod, "_GAIN_SHARE", 0.0)
    return strain_mod.analyse_strain(model, values)[0]


def test_the_verdict_does_not_depend_on_the_stop(monkeypatch):
    """CPD brucite, whose lines overlap and whose intensities are wrong by
    large factors (strong texture, not modelled here).  The arm used to take
    four Gauss-Newton steps toward a width per reflection: r² read 0.81 and
    detected at 4, 0.33 at 16, 0.22 at 128.  Now a stop 100 times tighter
    reads the same."""
    model, values = _compiled(*_standard("brucite"))
    (shipped,) = strain_mod.analyse_strain(model, values)
    assert shipped.settled and not shipped.detected, shipped
    tight = _tighter(monkeypatch, model, values)
    assert tight.settled
    assert (shipped.detected, shipped.broadest_hkl, shipped.narrowest_hkl) == (
        tight.detected, tight.broadest_hkl, tight.narrowest_hkl)
    assert shipped.r2 == pytest.approx(tight.r2, abs=0.005)
    assert shipped.anisotropy == pytest.approx(tight.anisotropy, rel=0.02)


def _with_strain(key: str, factors: tuple[float, ...], lam: float = 0.12,
                 *, clean: bool = False):
    """(model, values, truth Λ) with strain drawn into a standard's own
    pattern: ``factors`` multiply the Stephens coefficients of an isotropic
    strain of ``lam`` degrees, the pattern's misfit and noise stay, and the
    fit reads it with that isotropic strain.  ``clean`` draws it into the
    calculated pattern instead, with counting noise alone."""
    from rietx.crystallography.stephens import monomial_matrix, stephens_basis
    from rietx.crystallography.symmetry import resolve_group

    model, values = _compiled(*_standard(key))
    refl = model.phases[0].reflections
    basis = stephens_basis(resolve_group(refl.spacegroup, refl.operations))
    drawn = strain_mod._Drawn(model, values, 0)
    at_1 = (monomial_matrix(refl.index) @ basis.T.astype(float)
            * (strain_mod._C * drawn.d ** 2)[:, None] ** 2)
    iso = np.linalg.lstsq(at_1, np.ones(len(at_1)), rcond=None)[0]
    added = lam * np.sqrt(np.maximum(at_1 @ (iso * np.array(factors)), 0.0))
    omega, _ = drawn.planes(drawn.current + added)
    phase = (drawn.target - drawn.residual(omega, np.ones(drawn.n_group))) / drawn.sw
    if clean:
        noise = np.random.default_rng(3).standard_normal(len(model.y_obs))
        model.y_obs[:] = model.evaluate(values) + model.sigma * noise
    model.y_obs[:] = model.y_obs - model.phase_component(0, values) + phase
    path = "phases.0.lor_strain"
    return (model, dict(values, **{path: values[path] + lam}),
            dict(zip(map(tuple, refl.hkl.tolist()), drawn.current + added, strict=True)))


@pytest.mark.parametrize(("factors", "ratio"), [
    ((12.0, 1.0, 1.0, 1.0), 3.0), ((1.0, 1.0, 12.0, 1.0), 2.5)])
def test_a_direction_planted_in_a_measured_pattern_is_named(factors, ratio):
    """Corundum's own pattern with one coefficient raised 12 times.  The four
    steps read the second at 3.40 for 2.47, and 30 steps gave no ratio on
    either."""
    model, values, truth = _with_strain("corundum", factors)
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.settled and row.detected, row
    want = truth[row.broadest_hkl] / truth[row.narrowest_hkl]
    assert want == pytest.approx(ratio, rel=0.15), row    # the planted extremes
    # the isotropic start holds the scale, so the ratio reads up to 15 % high
    assert row.anisotropy == pytest.approx(want, rel=0.2), (row, want)


def test_an_isotropic_strain_planted_in_a_measured_pattern_is_not():
    model, values, _truth = _with_strain("corundum", (1.0, 1.0, 1.0, 1.0))
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.settled and not row.detected, row


def test_a_fit_cut_short_has_no_verdict(monkeypatch):
    model, values, _truth = _with_strain("corundum", (12.0, 1.0, 1.0, 1.0))
    monkeypatch.setattr(strain_mod, "_MAX_STEPS", 3)
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.settled is False and not row.detected
    # the numbers it stopped at would have passed
    assert row.delta_bic >= strain_mod.STRAIN_DELTA_BIC


@pytest.mark.parametrize("ratio", [1.0, 1.2])
def test_a_ratio_under_the_old_limit_is_read_from_the_evidence(ratio):
    """Zincite's calculated pattern with counting noise.  The arm used to ask a
    ratio of 1.3, so it said nothing of a clear 1.2 (WP-2004)."""
    from scipy.optimize import brentq

    if ratio > 1.0:
        def widest(factor):
            _m, _v, lam = _with_strain("zincite", (factor, 1.0, 1.0))
            return max(lam.values()) / min(lam.values())

        factor = brentq(lambda f: widest(f) - ratio, 1.0, 12.0, rtol=1e-3)
    else:
        factor = 1.0
    model, values, truth = _with_strain("zincite", (factor, 1.0, 1.0), clean=True)
    (row,) = strain_mod.analyse_strain(model, values)
    assert row.settled and row.detected is (ratio > 1.0), row
    if ratio > 1.0:
        want = truth[row.broadest_hkl] / truth[row.narrowest_hkl]
        assert row.anisotropy == pytest.approx(want, rel=0.05)
        assert row.anisotropy < 1.3


@pytest.mark.parametrize("floor", [0.003, 0.03])
def test_the_naming_floor_moves_no_verdict(monkeypatch, floor):
    """``_QUOTABLE_WEIGHT_FRAC`` picks which directions are named.  Three times
    either way leaves the verdict and the ratio of a planted strain."""
    model, values, _truth = _with_strain("zincite", (12.0, 1.0, 1.0))
    (at_default,) = strain_mod.analyse_strain(model, values)
    monkeypatch.setattr(strain_mod, "_QUOTABLE_WEIGHT_FRAC", floor)
    (row,) = strain_mod.analyse_strain(model, values)
    assert at_default.detected and row.detected
    assert row.anisotropy == pytest.approx(at_default.anisotropy, rel=0.1)


def test_few_lines_need_more_than_the_evidence():
    """One line more than the patterns: chance alone reaches ΔBIC 10 once in
    ten phases with two patterns, and Hamilton's test holds that to 1 in 20."""
    from rietx.report.layer2 import delta_bic, hamilton_justified

    rng = np.random.default_rng(5)
    share = rng.beta(0.5, 0.5, 4000)        # r² of one spare pattern, 3 widths
    bic = np.array([delta_bic(1.0, 1.0 - s, 3, 1) >= 10.0 for s in share])
    both = np.array([b and hamilton_justified(1.0, 1.0 - s, 3, 1, 1)
                     for b, s in zip(bic, share, strict=True)])
    assert 0.08 < bic.mean() < 0.12 and both.mean() < 0.06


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
