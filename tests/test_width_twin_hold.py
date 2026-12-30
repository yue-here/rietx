"""The width twin hold (WP-2002): an instrument width whose specimen twin is
free is held for the stage.

U and ``gauss_strain`` both multiply tan²θ in Γ_G², Y and ``lor_strain`` tanθ
in Γ_L, X and ``lor_size`` 1/cosθ in Γ_L, so a pattern sees each pair only as
a sum.  With both free the pair walks along a flat direction, which the U, V
and Y floors used to bound.  The test is a null space read off the table's
local Jacobian, **C** where no formula is declared
(``refine._width_twin_flats``), so the cases below are the ones where the
answer is not "both free, so hold": a second phase that pins the instrument, an
unseen phase that does not, a Stephens block, and a joint fit.
"""

from __future__ import annotations

import numpy as np
import pytest

from rietx import Instrument, Refinement
from rietx.joint import _hold_width_twins_multi
from rietx.model.forward import compile_model
from rietx.params.multi import MultiParameterTable
from rietx.params.vector import AffineTie, ParameterTable
from rietx.refine import _hold_width_twins, width_flat_basis
from rietx.schemas.pattern import PatternData
from rietx.schemas.structure import LinearRestraint, StephensStrain, Structure
from rietx.strategy.staged import RefinementPlan, Stage
from tests.test_refine_synthetic import WAVELENGTH, perturbed_models, synthesize
from tests.test_schemas import make_lab6


def _two_phases() -> Structure:
    structure = make_lab6()
    second = structure.phases[0].model_copy(deep=True)
    second.name = "LaB6 b"
    structure.phases.append(second)
    return structure


def _table(structure: Structure, free: list[str]) -> ParameterTable:
    table = ParameterTable(structure, Instrument.debye_scherrer(wavelength=WAVELENGTH))
    table.set_vary(free, True)
    return table


def test_each_instrument_width_is_held_against_its_own_twin():
    table = _table(make_lab6(), ["instrument.profile.*", "phases.*.gauss_strain",
                                 "phases.*.lor_strain", "phases.*.lor_size"])
    held, _, twins = _hold_width_twins(table, set())
    assert twins == {"instrument.profile.u": ["phases.0.gauss_strain"],
                     "instrument.profile.y": ["phases.0.lor_strain"],
                     "instrument.profile.x": ["phases.0.lor_size"]}
    assert set(held) == set(twins)
    # held means out of θ; V and W have no twin and stay free, and so does
    # every specimen width
    assert not set(held) & set(table.free_paths)
    for path in ("instrument.profile.v", "instrument.profile.w",
                 "phases.0.gauss_strain", "phases.0.lor_strain",
                 "phases.0.lor_size"):
        assert path in table.free_paths


@pytest.mark.parametrize("how", ["linear", "formula"])
def test_a_twin_a_variable_drives_is_still_a_twin(how):
    """``vars.s`` sets ``gauss_strain``, through a linear tie or a formula.

    Two ways to miss it, both found with issue #2511.  The variable's own
    entry moves with it, and was read as something the pattern sees, so it
    pinned the pair.  A formula's row is empty in C, so read there U had no
    twin.  Either way U and the strain both walked the flat direction."""
    table = _table(make_lab6(), ["instrument.profile.u"])
    table.add_parameter("vars.s", 0.2, vary=True)
    if how == "linear":
        table.set_tie("phases.0.gauss_strain", AffineTie(terms=(("vars.s", 0.5),)))
    else:
        table.add_expression("phases.0.gauss_strain", "s^2", variables={"s": "vars.s"})
    held, _, twins = _hold_width_twins(table, set())
    assert held == ["instrument.profile.u"]
    assert twins == {"instrument.profile.u": ["vars.s"]}


@pytest.mark.parametrize("target, twin", [
    ("phases.0.lor_size", "vars.s"),
    ("phases.0.atoms.La.biso", "phases.0.lor_size"),
])
def test_a_formula_with_no_finite_slope_at_the_start_does_not_stop_the_stage(target, twin):
    """``sqrt(s)`` at s = 0 has slope inf, and nan in every other column of its
    row, which stopped the fit in the SVD.  The row is read as what it reaches:
    a width it sets is still X's twin, and a Biso it sets pins nothing."""
    table = _table(make_lab6(), ["instrument.profile.x"]
                   + ([twin] if not twin.startswith("vars.") else []))
    table.add_parameter("vars.s", 0.0, vary=True, lo=0.0)
    table.add_expression(target, "sqrt(s)", variables={"s": "vars.s"})
    held, _, twins = _hold_width_twins(table, set())
    assert held == ["instrument.profile.x"]
    assert twins == {"instrument.profile.x": [twin]}


def test_an_instrument_width_alone_is_not_held():
    table = _table(make_lab6(), ["instrument.profile.u", "phases.*.lor_strain"])
    assert _hold_width_twins(table, set()) == ([], {}, {})
    assert "instrument.profile.u" in table.free_paths


def test_one_phase_with_its_twin_fixed_pins_the_instrument_for_both():
    """Phase 1's peaks see U alone, so U is measured, and phase 0's
    ``gauss_strain`` is then measured against it: no flat direction."""
    table = _table(_two_phases(), ["instrument.profile.u", "phases.0.gauss_strain"])
    assert _hold_width_twins(table, set()) == ([], {}, {})


def test_two_phases_with_both_twins_free_hold_the_instrument():
    table = _table(_two_phases(), ["instrument.profile.u", "phases.*.gauss_strain"])
    held, _, twins = _hold_width_twins(table, set())
    assert held == ["instrument.profile.u"]
    assert twins == {"instrument.profile.u": ["phases.0.gauss_strain",
                                              "phases.1.gauss_strain"]}


def test_an_unseen_phase_pins_nothing():
    """Phase 1 is under the support threshold, so its fixed twin is no
    evidence about U, and phase 0's pair is flat again."""
    table = _table(_two_phases(), ["instrument.profile.u", "phases.0.gauss_strain"])
    held, _, twins = _hold_width_twins(table, {1})
    assert twins == {"instrument.profile.u": ["phases.0.gauss_strain"]}


def test_a_twin_tied_to_a_visible_parameter_is_pinned_by_it():
    """A column driving ``gauss_strain`` and a cell moves the cell too, so the
    move that keeps U + ``gauss_strain`` still is not flat."""
    structure = make_lab6()
    ins = Instrument.debye_scherrer(wavelength=WAVELENGTH)
    table = ParameterTable(structure, ins)
    table.set_vary(["instrument.profile.u", "phases.0.cell.a"], True)
    table.set_tie("phases.0.gauss_strain",
                  AffineTie(terms=(("phases.0.cell.a", 1e-3),)))
    assert _hold_width_twins(table, set()) == ([], {}, {})


def test_a_free_stephens_block_is_ys_twin():
    """The block locks ``lor_strain`` and takes its place: its isotropic
    direction is Y's at the seed, and an isotropic fit and its Stephens rival
    must refine the same instrument parameters to be compared."""
    structure = make_lab6()
    structure.phases[0].microstrain = StephensStrain.from_values([0.0] * 15)
    table = _table(structure, ["instrument.profile.y", "phases.*.microstrain.dof.*"])
    assert "phases.0.lor_strain" not in table.free_paths
    held, _, twins = _hold_width_twins(table, set())
    assert held == ["instrument.profile.y"]
    assert twins["instrument.profile.y"] == sorted(
        p for p in table.free_paths if ".microstrain.dof." in p)


def test_a_gaussian_size_holds_u_and_never_w():
    """1/cos²θ = 1 + tan²θ, so with U and W free beside ``gauss_size``,
    (δU, δW, δsize) = (−1, −1, 1) is flat.  Holding U alone removes it, and W,
    the constant width every fit needs, stays free (the generality judge)."""
    table = _table(make_lab6(), ["instrument.profile.u", "instrument.profile.w",
                                 "phases.*.gauss_size"])
    held, _, twins = _hold_width_twins(table, set())
    assert held == ["instrument.profile.u"]
    assert twins == {"instrument.profile.u": ["phases.0.gauss_size"]}
    assert "instrument.profile.w" in table.free_paths


def test_a_held_w_pins_the_gaussian_size():
    """W's total is a row of the test: with W held the constant term pins the
    size, the tan²θ term then pins U, and nothing is held."""
    table = _table(make_lab6(), ["instrument.profile.u", "phases.*.gauss_size"])
    assert _hold_width_twins(table, set()) == ([], {}, {})


def test_a_held_stephens_block_pins_y():
    structure = make_lab6()
    structure.phases[0].microstrain = StephensStrain.from_values([0.0] * 15)
    table = _table(structure, ["instrument.profile.y"])
    assert _hold_width_twins(table, set()) == ([], {}, {})


def _joint(free: list[str]) -> MultiParameterTable:
    instruments = [Instrument.debye_scherrer(wavelength=lam)
                   for lam in (0.41390, 0.71070)]
    mt = MultiParameterTable(make_lab6(), instruments)
    mt.set_vary(free, True)
    return mt


def test_a_joint_size_is_flat_with_every_histograms_x_despite_the_lambda_factor():
    """``lor_size`` is shared and scaled by λ_h/λ₀ (WP-1131), so X₀, X₁ and the
    size are three columns behind two sums: still one flat direction."""
    mt = _joint(["instrument.profile.x", "phases.*.lor_size"])
    held, twins = _hold_width_twins_multi(mt, [set(), set()])
    assert sorted(held) == ["pattern.0.instrument.profile.x",
                            "pattern.1.instrument.profile.x"]
    assert all(t == ["phases.0.lor_size"] for t in twins.values())


def test_one_histograms_held_x_pins_the_other():
    mt = _joint(["pattern.0.instrument.profile.x", "phases.*.lor_size"])
    assert _hold_width_twins_multi(mt, [set(), set()]) == ([], {})


@pytest.fixture(scope="module")
def twin_fit():
    data = synthesize()
    structure, ins = perturbed_models()
    ins.profile.u.value = 2e-3
    plan = RefinementPlan(stages=[
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*", "instrument.zero_shift"]),
        Stage(name="widths", turn_on=["instrument.profile.u", "instrument.profile.w",
                                      "phases.*.gauss_strain"], seed=1e-4),
    ])
    ref = Refinement(structure, ins)
    return ref, ref.fit(data, plan=plan)


def test_the_stage_record_names_the_hold_and_the_value_stays(twin_fit):
    ref, result = twin_fit
    widths = result.stages[2]
    assert widths.width_twins_held == {
        "instrument.profile.u": ["phases.0.gauss_strain"]}
    assert "instrument.profile.u" in widths.held
    assert "instrument.profile.u" not in widths.freed
    assert ref.instrument.profile.u.value == 2e-3
    # the earlier stages freed no twin, and said so with an empty mapping
    assert result.stages[0].width_twins_held == {}
    # held for the stage, never for good: the declared free set keeps it
    assert "instrument.profile.u" in ref._free_paths
    assert np.isfinite(result.statistics.rwp)


def test_the_answer_says_which_widths_the_hold_kept_and_whose_values(twin_fit):
    """``INSTRUMENT_WIDTH_HELD`` (WP-2225, ruled 2026-11-20): read off the last
    stage's record, exactly, so it names U, the specimen width beside it and where U's value came
    from, which here is the start: no earlier stage freed U."""
    _, result = twin_fit
    (found,) = [d for d in result.diagnostics if d.code == "INSTRUMENT_WIDTH_HELD"]
    last = result.stages[-1]
    assert found.where == sorted(last.width_twins_held) + ["phases.0.gauss_strain"]
    assert found.where[0] == "instrument.profile.u"
    assert found.level == "warning" and found.value == 1.0
    assert f"The last stage, {last.name!r}" in found.message
    # ruled 2026-11-21: the message names the term, and says no "twin"
    assert "held the instrument width term U fixed" in found.message
    assert "U with phases.0.gauss_strain" in found.message
    assert "twin" not in (found.message + found.suggestion).lower()
    assert "the ones the fit started from" not in found.message
    assert "The held value is the one the fit started from" in found.message
    assert "instrument_calibrate" in found.suggestion


def test_a_width_seeded_then_held_names_the_seed_and_not_an_earlier_stage():
    """A stage seeds a floored width before the hold reads it, so a Y lifted
    off 0 and held keeps the seed: the stage that seeded it is the source,
    even where it is the last stage and an earlier one refined X."""
    from rietx.refine import _instrument_width_held_diagnostics
    from rietx.schemas.results import StageResult

    common = dict(status="converged", n_iterations=1, cost_initial=1.0, cost_final=1.0)
    first = StageResult(name="widths", freed=["instrument.profile.x"], **common)
    last = StageResult(name="sample", freed=[], seeded={"instrument.profile.y": 1e-4},
                       width_twins_held={"instrument.profile.x": ["phases.0.lor_size"],
                                         "instrument.profile.y": ["phases.0.lor_strain"]},
                       **common)
    (found,) = _instrument_width_held_diagnostics([first, last])
    assert ("the ones stage 'widths' left for X; "
            "the ones stage 'sample' seeded for Y") in found.message


def test_a_fit_whose_last_stage_held_no_instrument_width_says_nothing():
    data = synthesize()
    structure, ins = perturbed_models()
    ins.profile.u.value = 2e-3
    plan = RefinementPlan(stages=[  # twin_fit's, with no specimen width freed
        Stage(name="scale+bkg", turn_on=["phases.*.scale", "instrument.background.*"]),
        Stage(name="cell", turn_on=["phases.*.cell.*", "instrument.zero_shift"]),
        Stage(name="widths", turn_on=["instrument.profile.u", "instrument.profile.w"]),
    ])
    result = Refinement(structure, ins).fit(data, plan=plan, telemetry=False)
    from pathlib import Path

    from rietx.viz.plots import plot_result
    out = Path(__file__).parent / "output"
    out.mkdir(exist_ok=True)
    plot_result(result, path=str(out / "wp2225_no_width_held.png"))
    assert all(not s.width_twins_held for s in result.stages)
    assert result.statistics.rwp < 0.2
    assert "INSTRUMENT_WIDTH_HELD" not in {d.code for d in result.diagnostics}


# ---- what the hold leaves for the covariance (#2715) ----------------------

_TRIPLE = ["instrument.profile.w", "phases.*.gauss_size", "phases.*.gauss_strain"]


def _basis(structure, free, *, prepare=None, limits=(3.0, 24.0), **compile_kw):
    """``width_flat_basis`` of a compiled model, with its paths, as a dict per
    direction."""
    ins = Instrument.debye_scherrer(wavelength=WAVELENGTH)
    ins.profile.w.value = 2e-3
    tt = np.arange(*limits, 0.01)
    model = compile_model(structure, ins, PatternData(
        two_theta=tt.tolist(), intensity=np.ones_like(tt).tolist()), **compile_kw)
    table = ParameterTable(structure, ins)
    table.set_vary(free, True)
    if prepare is not None:
        prepare(table)
    x = table.x0()
    got = width_flat_basis([model], [table], [np.arange(len(x))], x)
    if got is None:
        return None, model, table
    return [dict(zip(table.free_paths, col, strict=True)) for col in got.T], model, table


def test_the_flat_direction_is_w_with_every_gaussian_width_and_moves_nothing():
    """A finite step along it leaves the pattern, and one in W alone does not."""
    structure = _two_phases()
    for ph in structure.phases:
        ph.gauss_size.value = ph.gauss_strain.value = 1e-3
    (d,), model, table = _basis(structure, [*_TRIPLE, "phases.*.scale"])
    scale = -d["instrument.profile.w"]
    want = {p: (0.0 if p.endswith("scale") else 1.0 if p.endswith("gauss_size") else -1.0)
            for p in d}
    assert {p: pytest.approx(v / scale, abs=1e-12) for p, v in d.items()} == want
    assert d["phases.0.scale"] == 0.0

    def y(step):
        x = table.x0() + 5e-4 * step
        return np.asarray(model.evaluate(table.decode(x)))

    base = y(np.zeros(len(d)))
    along = y(np.array([v / scale for v in d.values()]))
    alone = y(np.array([float(p == "instrument.profile.w") for p in d]))
    assert np.abs(along - base).max() < 1e-12 * base.max()
    assert np.abs(alone - base).max() > 1e-3 * base.max()


@pytest.mark.parametrize("free", [
    ["instrument.profile.w", "phases.*.gauss_size"],       # no strain to trade with
    ["instrument.profile.w", "phases.0.gauss_*"],          # phase 1 sees W alone
    ["phases.*.gauss_size", "phases.*.gauss_strain"],      # W held
])
def test_a_width_that_is_pinned_leaves_no_direction(free):
    assert _basis(_two_phases(), free)[0] is None


def test_a_phase_that_draws_nothing_pins_nothing():
    """A scale of exactly 0 empties phase 1's columns, so its fixed widths are
    no evidence about W."""
    structure = _two_phases()
    structure.phases[1].scale.value = 0.0
    (d,), _, _ = _basis(structure, ["instrument.profile.w", "phases.0.gauss_*"])
    assert set(d) == {"instrument.profile.w", "phases.0.gauss_size", "phases.0.gauss_strain"}


def test_a_restraint_pins_what_it_names_unless_the_direction_leaves_it_alone():
    def restrained(coefficients):
        structure = make_lab6()
        structure.restraints = [LinearRestraint(
            terms=list(zip(["phases.0.gauss_size", "phases.0.gauss_strain"],
                           coefficients, strict=True)), target=1e-3, sigma=1e-4)]
        return structure

    assert _basis(restrained([1.0, 0.5]), _TRIPLE)[0] is None
    # size + strain does not move along it, so the restraint adds nothing
    assert len(_basis(restrained([1.0, 1.0]), _TRIPLE)[0]) == 1
    # and a stage that silences the restraint has no row to pin with
    assert len(_basis(restrained([1.0, 0.5]), _TRIPLE, restraint_weight_scale=0.0)[0]) == 1


def test_a_stephens_block_is_not_an_exact_twin():
    """The hold takes Y beside a free block by rule; the covariance does not."""
    structure = make_lab6()
    structure.phases[0].microstrain = StephensStrain.from_values(
        [1e-3 * (i in (0, 10, 14)) + 2e-3 * (i in (3, 5, 12)) for i in range(15)])
    assert _basis(structure, ["instrument.profile.y",
                              "phases.*.microstrain.dof.*"])[0] is None


def test_a_formula_enters_by_its_slope():
    def drive(table):
        table.add_parameter("vars.s", 0.03, vary=True)
        table.add_expression("phases.0.gauss_strain", "s^2", variables={"s": "vars.s"})

    (d,), _, _ = _basis(make_lab6(), ["instrument.profile.w", "phases.*.gauss_size"],
                        prepare=drive)
    assert d["vars.s"] * 0.06 == pytest.approx(d["instrument.profile.w"], rel=1e-9)
    assert d["phases.0.gauss_size"] == pytest.approx(-d["instrument.profile.w"], rel=1e-9)
