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


def test_a_zero_width_has_no_ratio(monkeypatch):
    """The empty state WP-2004 carried: a fitted width of zero along a
    quotable direction leaves no ratio and no pair, where the arm used to
    quote 10⁶ beside a confident pair.  With a positive Y the arm reads the
    whole tanθ width instead, and says so."""
    from tests.test_stephens import brucite

    structure = rx.Structure(phases=[brucite()])
    structure.phases[0].scale.value = 3e-2
    structure.phases[0].lor_strain = Parameter(value=0.05)
    inst = rx.Instrument.debye_scherrer(wavelength=1.5406)
    inst.profile.w.value = 3e-3
    grid = np.arange(15.0, 120.0, 0.02)
    blank = rx.PatternData(two_theta=grid.tolist(),
                           intensity=np.zeros_like(grid).tolist())
    table = ParameterTable(structure, inst)
    values = table.decode(table.x0())
    y = compile_model(structure, inst, blank, mode="rietveld").evaluate(values) + 40.0
    data = rx.PatternData(two_theta=grid.tolist(), intensity=y.tolist())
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
